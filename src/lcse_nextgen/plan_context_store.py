"""Append-only SQLite persistence for signed ThinkGraph planning contracts."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import json
import sqlite3
from pathlib import Path

from .eag_ps import digest
from .model import ThinkGraph
from .planning_contracts import (
    PlanContextResolution, PlanContextStatus, ResourceBudgetSnapshot, TerminationSnapshot,
)
from .plan_context_registry import (
    PlanContextAuthorityVerifier, PlanContextDefinitionRecord, PlanContextPublicationReceipt,
    PlanContextRegistry, plan_context_definition_body, _canonical, _aware,
)


def _record_from_json(raw: str) -> PlanContextDefinitionRecord:
    value = json.loads(raw)
    value["resource_budget"] = ResourceBudgetSnapshot(**value["resource_budget"])
    value["termination"] = TerminationSnapshot(**value["termination"])
    value["merge_policy_refs"] = tuple(value["merge_policy_refs"])
    value["resource_cost_catalog"] = tuple(tuple(x) for x in value["resource_cost_catalog"])
    return PlanContextDefinitionRecord(**value)


def _receipt_from_json(raw: str) -> PlanContextPublicationReceipt:
    return PlanContextPublicationReceipt(**json.loads(raw))


def _integrity_time(receipt: PlanContextPublicationReceipt) -> datetime:
    issued, expires = _aware(receipt.issued_at), _aware(receipt.expires_at)
    return issued + min(timedelta(seconds=1), (expires-issued)/2)


@dataclass(frozen=True)
class PlanContextStoreSnapshot:
    records: tuple[PlanContextDefinitionRecord, ...]
    snapshot_digest: str
    created_at: str


class SQLitePlanContextStore:
    """Single-node transactional ledger; hash chain is not WORM or a distributed log."""

    def __init__(self, path: str | Path, *, authority_verifier: PlanContextAuthorityVerifier):
        self.path = str(path)
        if self.path == ":memory:":
            raise ValueError("PLAN_CONTEXT_STORE_MEMORY_DATABASE_UNSUPPORTED")
        self.authority_verifier = authority_verifier
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=30000")
        c.execute("PRAGMA synchronous=FULL")
        return c

    def initialize(self) -> None:
        c = self._connect()
        try:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript("""
                CREATE TABLE IF NOT EXISTS lcse_plan_context_definition (
                    budget_ref TEXT NOT NULL,
                    termination_ref TEXT NOT NULL,
                    scope_id TEXT NOT NULL,
                    record_json TEXT NOT NULL,
                    definition_digest TEXT NOT NULL,
                    receipt_json TEXT NOT NULL,
                    receipt_digest TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(budget_ref,termination_ref,scope_id)
                );
                CREATE TABLE IF NOT EXISTS lcse_plan_context_event (
                    sequence INTEGER PRIMARY KEY,
                    budget_ref TEXT NOT NULL,
                    termination_ref TEXT NOT NULL,
                    scope_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    UNIQUE(budget_ref,termination_ref,scope_id,action)
                );
            """)
        finally:
            c.close()

    def _append_event(self,c,record,definition_digest,receipt_digest,occurred_at):
        previous=c.execute("SELECT sequence,event_hash FROM lcse_plan_context_event ORDER BY sequence DESC LIMIT 1").fetchone()
        sequence=previous["sequence"]+1 if previous else 1
        previous_hash=previous["event_hash"] if previous else ""
        payload={"definition_digest":definition_digest,"receipt_digest":receipt_digest}
        body={"sequence":sequence,"budget_ref":record.resource_budget.budget_ref,
            "termination_ref":record.termination.condition_ref,"scope_id":record.resource_budget.scope_id,
            "action":"PLAN_CONTEXT_PUBLISHED","previous_hash":previous_hash,
            "payload":payload,"occurred_at":occurred_at}
        c.execute("INSERT INTO lcse_plan_context_event(sequence,budget_ref,termination_ref,scope_id,action,previous_hash,event_hash,payload_json,occurred_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (sequence,record.resource_budget.budget_ref,record.termination.condition_ref,
             record.resource_budget.scope_id,"PLAN_CONTEXT_PUBLISHED",previous_hash,
             digest(body),_canonical(payload),occurred_at))

    def register(self,record:PlanContextDefinitionRecord,receipt:PlanContextPublicationReceipt,*,now:datetime)->bool:
        if not self.verify_integrity():
            raise ValueError("PLAN_CONTEXT_STORE_INTEGRITY_FAILED")
        validator=PlanContextRegistry(self.authority_verifier)
        validator.register(record,receipt,now=now)
        body=plan_context_definition_body(record)
        record_json=_canonical(body);definition_digest=digest(body)
        receipt_body=asdict(receipt);receipt_json=_canonical(receipt_body);receipt_digest=digest(receipt_body)
        created_at=datetime.now(timezone.utc).isoformat()
        c=self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            key=(record.resource_budget.budget_ref,record.termination.condition_ref,record.resource_budget.scope_id)
            old=c.execute("SELECT definition_digest,receipt_digest FROM lcse_plan_context_definition WHERE budget_ref=? AND termination_ref=? AND scope_id=?",key).fetchone()
            if old:
                if old["definition_digest"]!=definition_digest or old["receipt_digest"]!=receipt_digest:
                    raise ValueError("PLAN_CONTEXT_IMMUTABLE_VERSION_CONFLICT")
                c.rollback();return False
            c.execute("INSERT INTO lcse_plan_context_definition(budget_ref,termination_ref,scope_id,record_json,definition_digest,receipt_json,receipt_digest,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (*key,record_json,definition_digest,receipt_json,receipt_digest,created_at))
            self._append_event(c,record,definition_digest,receipt_digest,created_at)
            c.commit();return True
        except Exception:
            c.rollback();raise
        finally:
            c.close()

    def _load(self):
        c=self._connect()
        try:
            rows=c.execute("SELECT record_json,receipt_json FROM lcse_plan_context_definition ORDER BY budget_ref,termination_ref,scope_id").fetchall()
            return tuple((_record_from_json(x["record_json"]),_receipt_from_json(x["receipt_json"])) for x in rows)
        finally:
            c.close()

    def resolve(self,graph,scope_id,*,now:datetime)->PlanContextResolution:
        if not self.verify_integrity():
            return PlanContextResolution(PlanContextStatus.REJECTED,None,("PLAN_CONTEXT_STORE_INTEGRITY_FAILED",),())
        if not isinstance(graph,ThinkGraph) or not isinstance(scope_id,str) or not scope_id.strip():
            return PlanContextResolution(PlanContextStatus.REJECTED,None,("PLAN_CONTEXT_RESOLUTION_INPUT_INVALID",),())
        c=self._connect()
        try:
            row=c.execute("SELECT record_json,receipt_json FROM lcse_plan_context_definition WHERE budget_ref=? AND termination_ref=? AND scope_id=?",
                (graph.resource_budget_ref,graph.termination_condition_ref,scope_id)).fetchone()
        finally:
            c.close()
        if row is None:
            return PlanContextResolution(PlanContextStatus.REJECTED,None,("PLAN_CONTEXT_NOT_FOUND",),())
        record=_record_from_json(row["record_json"]);receipt=_receipt_from_json(row["receipt_json"])
        registry=PlanContextRegistry(self.authority_verifier)
        try:
            registry.register(record,receipt,now=_integrity_time(receipt))
        except ValueError:
            return PlanContextResolution(PlanContextStatus.REJECTED,None,("PLAN_CONTEXT_ATTESTATION_INVALID",),())
        return registry.resolve(graph,scope_id,now=now)

    def snapshot(self)->PlanContextStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("PLAN_CONTEXT_STORE_INTEGRITY_FAILED")
        records=tuple(x[0] for x in self._load())
        return PlanContextStoreSnapshot(records,digest([plan_context_definition_body(x) for x in records]),
            datetime.now(timezone.utc).isoformat())

    def verify_integrity(self)->bool:
        c=self._connect()
        try:
            rows=c.execute("SELECT budget_ref,termination_ref,scope_id,record_json,definition_digest,receipt_json,receipt_digest FROM lcse_plan_context_definition").fetchall()
            records={}
            for row in rows:
                record=_record_from_json(row["record_json"]);receipt=_receipt_from_json(row["receipt_json"])
                body=plan_context_definition_body(record);receipt_body=asdict(receipt)
                key=(row["budget_ref"],row["termination_ref"],row["scope_id"])
                if (_canonical(body)!=row["record_json"] or digest(body)!=row["definition_digest"]
                    or _canonical(receipt_body)!=row["receipt_json"] or digest(receipt_body)!=row["receipt_digest"]
                    or key!=(record.resource_budget.budget_ref,record.termination.condition_ref,record.resource_budget.scope_id)
                    or not self.authority_verifier.verify(receipt,record,now=_integrity_time(receipt))):
                    return False
                records[key]=(row["definition_digest"],row["receipt_digest"])
            events=c.execute("SELECT sequence,budget_ref,termination_ref,scope_id,action,previous_hash,event_hash,payload_json,occurred_at FROM lcse_plan_context_event ORDER BY sequence").fetchall()
            previous_hash="";seen=set()
            for expected,row in enumerate(events,start=1):
                key=(row["budget_ref"],row["termination_ref"],row["scope_id"])
                if row["sequence"]!=expected or row["previous_hash"]!=previous_hash or row["action"]!="PLAN_CONTEXT_PUBLISHED":
                    return False
                payload=json.loads(row["payload_json"])
                if _canonical(payload)!=row["payload_json"] or key not in records:
                    return False
                if records[key]!=(payload.get("definition_digest"),payload.get("receipt_digest")):
                    return False
                body={"sequence":row["sequence"],"budget_ref":row["budget_ref"],
                    "termination_ref":row["termination_ref"],"scope_id":row["scope_id"],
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
