"""Append-only SQLite persistence for signed backend capability profiles."""
from __future__ import annotations

from dataclasses import asdict,dataclass
from datetime import datetime,timedelta,timezone
import json
import sqlite3
from pathlib import Path

from .backend_registry import (
    BackendAuthorityVerifier,BackendProfilePublicationReceipt,BackendProfileRecord,
    BackendProfileResolver,BackendRegistry,BackendResolution,BackendResolutionStatus,
    backend_profile_body,backend_profile_record_body,_canonical,_aware,
)
from .compiler import BackendCapabilityProfile
from .eag_ps import digest
from .model import SideEffectClass


def _record_from_json(raw:str)->BackendProfileRecord:
    value=json.loads(raw)
    profile=value.pop("profile")
    for name in ("capability_refs","supported_operation_ids","supported_structure_types","resource_budget_refs"):
        profile[name]=tuple(profile[name])
    profile["side_effect_classes"]=tuple(SideEffectClass(x) for x in profile["side_effect_classes"])
    value["profile"]=BackendCapabilityProfile(**profile)
    return BackendProfileRecord(**value)


def _receipt_from_json(raw:str)->BackendProfilePublicationReceipt:
    return BackendProfilePublicationReceipt(**json.loads(raw))


def _integrity_time(receipt:BackendProfilePublicationReceipt)->datetime:
    issued,expires=_aware(receipt.issued_at),_aware(receipt.expires_at)
    return issued+min(timedelta(seconds=1),(expires-issued)/2)


@dataclass(frozen=True)
class BackendRegistryStoreSnapshot:
    records:tuple[BackendProfileRecord,...]
    snapshot_digest:str
    created_at:str


class SQLiteBackendRegistryStore(BackendProfileResolver):
    """Single-node immutable backend catalogue; external KMS/HSM remains mandatory for production."""

    def __init__(self,path:str|Path,*,authority_verifier:BackendAuthorityVerifier):
        self.path=str(path)
        if self.path==":memory:":
            raise ValueError("BACKEND_REGISTRY_MEMORY_DATABASE_UNSUPPORTED")
        self.authority_verifier=authority_verifier
        self.initialize()

    def _connect(self):
        c=sqlite3.connect(self.path,timeout=30,isolation_level=None)
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=30000")
        c.execute("PRAGMA synchronous=FULL")
        return c

    def initialize(self):
        c=self._connect()
        try:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript("""
                CREATE TABLE IF NOT EXISTS lcse_backend_profile (
                    backend_id TEXT NOT NULL,
                    backend_version TEXT NOT NULL,
                    scope_id TEXT NOT NULL,
                    record_json TEXT NOT NULL,
                    profile_digest TEXT NOT NULL,
                    receipt_json TEXT NOT NULL,
                    receipt_digest TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(backend_id,backend_version,scope_id)
                );
                CREATE TABLE IF NOT EXISTS lcse_backend_profile_event (
                    sequence INTEGER PRIMARY KEY,
                    backend_id TEXT NOT NULL,
                    backend_version TEXT NOT NULL,
                    scope_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    UNIQUE(backend_id,backend_version,scope_id,action)
                );
            """)
        finally:
            c.close()

    def register(self,record:BackendProfileRecord,receipt:BackendProfilePublicationReceipt,*,now:datetime)->bool:
        if not self.verify_integrity():
            raise ValueError("BACKEND_REGISTRY_STORE_INTEGRITY_FAILED")
        validator=BackendRegistry(self.authority_verifier)
        validator.register(record,receipt,now=now)
        body=backend_profile_record_body(record)
        record_json=_canonical(body);profile_digest=digest(backend_profile_body(record.profile))
        receipt_body=asdict(receipt);receipt_json=_canonical(receipt_body);receipt_digest=digest(receipt_body)
        created_at=datetime.now(timezone.utc).isoformat()
        key=(record.profile.backend_id,record.profile.version,record.profile.scope_id)
        c=self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            old=c.execute("SELECT profile_digest,receipt_digest FROM lcse_backend_profile WHERE backend_id=? AND backend_version=? AND scope_id=?",key).fetchone()
            if old:
                if old["profile_digest"]!=profile_digest or old["receipt_digest"]!=receipt_digest:
                    raise ValueError("BACKEND_PROFILE_IMMUTABLE_VERSION_CONFLICT")
                c.rollback();return False
            c.execute("INSERT INTO lcse_backend_profile(backend_id,backend_version,scope_id,record_json,profile_digest,receipt_json,receipt_digest,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (*key,record_json,profile_digest,receipt_json,receipt_digest,created_at))
            previous=c.execute("SELECT sequence,event_hash FROM lcse_backend_profile_event ORDER BY sequence DESC LIMIT 1").fetchone()
            sequence=previous["sequence"]+1 if previous else 1
            previous_hash=previous["event_hash"] if previous else ""
            payload={"profile_digest":profile_digest,"receipt_digest":receipt_digest}
            event_body={"sequence":sequence,"backend_id":key[0],"backend_version":key[1],
                "scope_id":key[2],"action":"BACKEND_PROFILE_PUBLISHED",
                "previous_hash":previous_hash,"payload":payload,"occurred_at":created_at}
            c.execute("INSERT INTO lcse_backend_profile_event(sequence,backend_id,backend_version,scope_id,action,previous_hash,event_hash,payload_json,occurred_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (sequence,*key,"BACKEND_PROFILE_PUBLISHED",previous_hash,digest(event_body),
                 _canonical(payload),created_at))
            c.commit();return True
        except Exception:
            c.rollback();raise
        finally:
            c.close()

    def _load(self,scope_id:str|None=None):
        c=self._connect()
        try:
            if scope_id is None:
                rows=c.execute("SELECT record_json,receipt_json FROM lcse_backend_profile ORDER BY backend_id,backend_version,scope_id").fetchall()
            else:
                rows=c.execute("SELECT record_json,receipt_json FROM lcse_backend_profile WHERE scope_id=? ORDER BY backend_id,backend_version",(scope_id,)).fetchall()
            return tuple((_record_from_json(x["record_json"]),_receipt_from_json(x["receipt_json"])) for x in rows)
        finally:
            c.close()

    def resolve(self,scope_id:str,*,now:datetime)->BackendResolution:
        if not self.verify_integrity():
            return BackendResolution(BackendResolutionStatus.REJECTED,issues=("BACKEND_REGISTRY_STORE_INTEGRITY_FAILED",))
        registry=BackendRegistry(self.authority_verifier)
        for record,receipt in self._load(scope_id):
            try:
                registry.register(record,receipt,now=_integrity_time(receipt))
            except ValueError:
                return BackendResolution(BackendResolutionStatus.REJECTED,issues=(
                    "BACKEND_PROFILE_RECORD_INVALID:"+record.profile.backend_id,))
        return registry.resolve(scope_id,now=now)

    def verify_integrity(self)->bool:
        c=self._connect()
        try:
            rows=c.execute("SELECT backend_id,backend_version,scope_id,record_json,profile_digest,receipt_json,receipt_digest FROM lcse_backend_profile").fetchall()
            records={}
            for row in rows:
                record=_record_from_json(row["record_json"]);receipt=_receipt_from_json(row["receipt_json"])
                body=backend_profile_record_body(record);receipt_body=asdict(receipt)
                key=(row["backend_id"],row["backend_version"],row["scope_id"])
                if (_canonical(body)!=row["record_json"] or digest(backend_profile_body(record.profile))!=row["profile_digest"]
                    or _canonical(receipt_body)!=row["receipt_json"] or digest(receipt_body)!=row["receipt_digest"]
                    or key!=(record.profile.backend_id,record.profile.version,record.profile.scope_id)
                    or not self.authority_verifier.verify(receipt,record,now=_integrity_time(receipt))):
                    return False
                records[key]=(row["profile_digest"],row["receipt_digest"])
            events=c.execute("SELECT sequence,backend_id,backend_version,scope_id,action,previous_hash,event_hash,payload_json,occurred_at FROM lcse_backend_profile_event ORDER BY sequence").fetchall()
            previous_hash="";seen=set()
            for expected,row in enumerate(events,start=1):
                key=(row["backend_id"],row["backend_version"],row["scope_id"])
                if row["sequence"]!=expected or row["previous_hash"]!=previous_hash or row["action"]!="BACKEND_PROFILE_PUBLISHED":
                    return False
                payload=json.loads(row["payload_json"])
                if _canonical(payload)!=row["payload_json"] or key not in records:
                    return False
                if records[key]!=(payload.get("profile_digest"),payload.get("receipt_digest")):
                    return False
                body={"sequence":row["sequence"],"backend_id":row["backend_id"],
                    "backend_version":row["backend_version"],"scope_id":row["scope_id"],
                    "action":row["action"],"previous_hash":row["previous_hash"],
                    "payload":payload,"occurred_at":row["occurred_at"]}
                if digest(body)!=row["event_hash"] or key in seen:
                    return False
                seen.add(key);previous_hash=row["event_hash"]
            return seen==set(records)
        except (TypeError,ValueError,KeyError,AttributeError,json.JSONDecodeError,sqlite3.Error):
            return False
        finally:
            c.close()

    def snapshot(self)->BackendRegistryStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("BACKEND_REGISTRY_STORE_INTEGRITY_FAILED")
        records=tuple(x[0] for x in self._load())
        return BackendRegistryStoreSnapshot(records,digest([backend_profile_record_body(x) for x in records]),
            datetime.now(timezone.utc).isoformat())
