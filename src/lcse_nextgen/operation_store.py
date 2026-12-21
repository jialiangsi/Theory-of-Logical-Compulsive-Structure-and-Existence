"""Append-only SQLite store for signed versioned structural operation definitions."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import timedelta, datetime, timezone
import json
import sqlite3
from pathlib import Path

from .eag_ps import digest
from .model import (
    IdentityChangePolicy, OperationCategory, OperationContract, OperationFootprint,
    OperationLawProfile, SideEffectClass,
)
from .operations import (
    OperationAuthorityVerifier, OperationDefinitionRecord, OperationDefinitionStatus,
    OperationPublicationReceipt, OperationRegistry, operation_definition_body, _canonical, _aware,
)


def _record_from_json(raw: str) -> OperationDefinitionRecord:
    value = json.loads(raw)
    op = value["operation"]
    op["allowed_identity_policies"] = tuple(IdentityChangePolicy(x) for x in op["allowed_identity_policies"])
    op["precondition_ids"] = tuple(op["precondition_ids"])
    op["postcondition_ids"] = tuple(op["postcondition_ids"])
    op["category"] = OperationCategory(op["category"])
    op["law_profile"]["proof_refs"] = tuple(op["law_profile"].get("proof_refs", ()))
    op["law_profile"] = OperationLawProfile(**op["law_profile"])
    op["footprint"]["read_set"] = tuple(op["footprint"].get("read_set", ()))
    op["footprint"]["write_set"] = tuple(op["footprint"].get("write_set", ()))
    op["footprint"]["side_effect_class"] = SideEffectClass(op["footprint"]["side_effect_class"])
    op["footprint"] = OperationFootprint(**op["footprint"])
    op["input_types"] = tuple(op["input_types"])
    operation = OperationContract(**op)
    value["operation"] = operation
    value["status"] = OperationDefinitionStatus(value["status"])
    return OperationDefinitionRecord(**value)


def _receipt_from_json(raw: str) -> OperationPublicationReceipt:
    return OperationPublicationReceipt(**json.loads(raw))


def _integrity_time(receipt: OperationPublicationReceipt) -> datetime:
    issued = _aware(receipt.issued_at)
    expires = _aware(receipt.expires_at)
    return issued + min(timedelta(seconds=1), (expires-issued)/2)


@dataclass(frozen=True)
class OperationStoreSnapshot:
    records: tuple[OperationDefinitionRecord, ...]
    snapshot_digest: str
    created_at: str


class SQLiteOperationStore:
    """Single-node transactional persistence adapter; not a distributed production database."""

    def __init__(self, path: str | Path, *, authority_verifier: OperationAuthorityVerifier):
        self.path = str(path)
        if self.path == ":memory:":
            raise ValueError("OPERATION_STORE_MEMORY_DATABASE_UNSUPPORTED")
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
                CREATE TABLE IF NOT EXISTS lcse_operation_definition (
                    operation_id TEXT NOT NULL,
                    semantic_version TEXT NOT NULL,
                    record_json TEXT NOT NULL,
                    definition_digest TEXT NOT NULL,
                    receipt_json TEXT NOT NULL,
                    receipt_digest TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(operation_id, semantic_version)
                );
                CREATE TABLE IF NOT EXISTS lcse_operation_event (
                    sequence INTEGER PRIMARY KEY,
                    operation_id TEXT NOT NULL,
                    semantic_version TEXT NOT NULL,
                    action TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    UNIQUE(operation_id, semantic_version, action)
                );
            """)
        finally:
            c.close()

    def _append_event(self, c: sqlite3.Connection, record: OperationDefinitionRecord,
                      definition_digest: str, receipt_digest: str, occurred_at: str) -> None:
        previous = c.execute("SELECT sequence,event_hash FROM lcse_operation_event ORDER BY sequence DESC LIMIT 1").fetchone()
        sequence = previous["sequence"] + 1 if previous else 1
        previous_hash = previous["event_hash"] if previous else ""
        payload = {"definition_digest": definition_digest, "receipt_digest": receipt_digest}
        body = {"sequence": sequence, "operation_id": record.operation.operation_id,
            "semantic_version": record.operation.semantic_version, "action": "OPERATION_PUBLISHED",
            "previous_hash": previous_hash, "payload": payload, "occurred_at": occurred_at}
        c.execute("INSERT INTO lcse_operation_event(sequence,operation_id,semantic_version,action,previous_hash,event_hash,payload_json,occurred_at) VALUES(?,?,?,?,?,?,?,?)",
            (sequence, record.operation.operation_id, record.operation.semantic_version,
             "OPERATION_PUBLISHED", previous_hash, digest(body), _canonical(payload), occurred_at))

    def register(self, record: OperationDefinitionRecord, receipt: OperationPublicationReceipt,
                 *, now: datetime) -> bool:
        if not self.verify_integrity():
            raise ValueError("OPERATION_STORE_INTEGRITY_FAILED")
        registry = OperationRegistry(self.authority_verifier)
        registry.register(record, receipt, now=now)
        body = operation_definition_body(record)
        record_json = _canonical(body)
        definition_digest = digest(body)
        receipt_body = asdict(receipt)
        receipt_json = _canonical(receipt_body)
        receipt_digest = digest(receipt_body)
        created_at = datetime.now(timezone.utc).isoformat()
        c = self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            old = c.execute("SELECT definition_digest,receipt_digest FROM lcse_operation_definition WHERE operation_id=? AND semantic_version=?",
                (record.operation.operation_id, record.operation.semantic_version)).fetchone()
            if old:
                if old["definition_digest"] != definition_digest or old["receipt_digest"] != receipt_digest:
                    raise ValueError("OPERATION_IMMUTABLE_VERSION_CONFLICT")
                c.rollback()
                return False
            c.execute("INSERT INTO lcse_operation_definition(operation_id,semantic_version,record_json,definition_digest,receipt_json,receipt_digest,created_at) VALUES(?,?,?,?,?,?,?)",
                (record.operation.operation_id, record.operation.semantic_version, record_json,
                 definition_digest, receipt_json, receipt_digest, created_at))
            self._append_event(c, record, definition_digest, receipt_digest, created_at)
            c.commit()
            return True
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def _load(self) -> tuple[tuple[OperationDefinitionRecord, OperationPublicationReceipt], ...]:
        c = self._connect()
        try:
            rows = c.execute("SELECT record_json,receipt_json FROM lcse_operation_definition ORDER BY operation_id,semantic_version").fetchall()
            return tuple((_record_from_json(x["record_json"]), _receipt_from_json(x["receipt_json"])) for x in rows)
        finally:
            c.close()

    def resolve(self, operation_id: str, semantic_version: str, scope_id: str,
                *, now: datetime):
        if not self.verify_integrity():
            from .operations import OperationResolution
            from .operations import OperationResolutionStatus
            return OperationResolution(OperationResolutionStatus.DENIED, None, "", "OPERATION_STORE_INTEGRITY_FAILED")
        c = self._connect()
        try:
            row = c.execute("SELECT record_json,receipt_json FROM lcse_operation_definition WHERE operation_id=? AND semantic_version=?",
                (operation_id, semantic_version)).fetchone()
        finally:
            c.close()
        if row is None:
            from .operations import OperationResolution
            from .operations import OperationResolutionStatus
            return OperationResolution(OperationResolutionStatus.NOT_FOUND, None, "", "OPERATION_DEFINITION_NOT_FOUND")
        record = _record_from_json(row["record_json"])
        receipt = _receipt_from_json(row["receipt_json"])
        registry = OperationRegistry(self.authority_verifier)
        try:
            registry.register(record, receipt, now=_integrity_time(receipt))
        except ValueError:
            from .operations import OperationResolution
            from .operations import OperationResolutionStatus
            return OperationResolution(OperationResolutionStatus.DENIED, None, "", "OPERATION_DEFINITION_RECORD_INVALID")
        return registry.resolve(operation_id, semantic_version, scope_id, now=now)

    def snapshot(self) -> OperationStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("OPERATION_STORE_INTEGRITY_FAILED")
        records = tuple(x[0] for x in self._load())
        return OperationStoreSnapshot(records, digest([operation_definition_body(x) for x in records]),
            datetime.now(timezone.utc).isoformat())

    def verify_integrity(self) -> bool:
        c = self._connect()
        try:
            rows = c.execute("SELECT operation_id,semantic_version,record_json,definition_digest,receipt_json,receipt_digest FROM lcse_operation_definition").fetchall()
            records = {}
            for row in rows:
                record = _record_from_json(row["record_json"])
                receipt = _receipt_from_json(row["receipt_json"])
                body = operation_definition_body(record)
                receipt_body = asdict(receipt)
                if (_canonical(body) != row["record_json"] or digest(body) != row["definition_digest"]
                    or _canonical(receipt_body) != row["receipt_json"] or digest(receipt_body) != row["receipt_digest"]
                    or record.operation.operation_id != row["operation_id"]
                    or record.operation.semantic_version != row["semantic_version"]
                    or not self.authority_verifier.verify(receipt, record, now=_integrity_time(receipt))):
                    return False
                records[(row["operation_id"], row["semantic_version"])] = (row["definition_digest"], row["receipt_digest"])
            events = c.execute("SELECT sequence,operation_id,semantic_version,action,previous_hash,event_hash,payload_json,occurred_at FROM lcse_operation_event ORDER BY sequence").fetchall()
            previous_hash = ""
            seen = set()
            for expected, row in enumerate(events, start=1):
                key = (row["operation_id"], row["semantic_version"])
                if row["sequence"] != expected or row["previous_hash"] != previous_hash or row["action"] != "OPERATION_PUBLISHED":
                    return False
                payload = json.loads(row["payload_json"])
                if _canonical(payload) != row["payload_json"] or key not in records:
                    return False
                if records[key] != (payload.get("definition_digest"), payload.get("receipt_digest")):
                    return False
                body = {"sequence": row["sequence"], "operation_id": row["operation_id"],
                    "semantic_version": row["semantic_version"], "action": row["action"],
                    "previous_hash": row["previous_hash"], "payload": payload, "occurred_at": row["occurred_at"]}
                if digest(body) != row["event_hash"] or key in seen:
                    return False
                seen.add(key)
                previous_hash = row["event_hash"]
            return seen == set(records)
        except (TypeError, ValueError, KeyError, AttributeError, json.JSONDecodeError, sqlite3.Error):
            return False
        finally:
            c.close()
