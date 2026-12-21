"""SQLite persistence for scoped open-domain candidate admission.

The store provides local transactions and a hash-chained transition journal.
It is a reference adapter, not a distributed production registry.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import sqlite3
from pathlib import Path
from typing import Any

from .candidates import (
    CandidateFormalReceipt, CandidateRecord, CandidateRegistry, CandidateState,
    CandidateFormalVerifier,
)
from .eag_ps import digest
from .evidence import EvidenceAssessment, EvidenceAssessmentReceipt, EvidenceVerifier
from .model import CheckStatus, FourValue, SemanticCandidate


def _record_dict(record: CandidateRecord) -> dict[str, Any]:
    return {
        "candidate": asdict(record.candidate),
        "state": record.state.value,
        "scope_id": record.scope_id,
        "claim_id": record.claim_id,
        "evidence_value": record.evidence_value.value,
        "formal_status": record.formal_status.value,
        "reason": record.reason,
        "version": record.version,
        "formal_receipt": asdict(record.formal_receipt) if record.formal_receipt else None,
        "evidence_assessment": asdict(record.evidence_assessment) if record.evidence_assessment else None,
    }


def _record_from_dict(value: dict[str, Any]) -> CandidateRecord:
    candidate_data = dict(value["candidate"])
    candidate_data["source_refs"] = tuple(candidate_data.get("source_refs", ()))
    candidate = SemanticCandidate(**candidate_data)
    formal_data = value.get("formal_receipt")
    formal_receipt = None
    if formal_data:
        formal_data = dict(formal_data)
        formal_data["status"] = CheckStatus(formal_data["status"])
        formal_receipt = CandidateFormalReceipt(**formal_data)
    assessment_data = value.get("evidence_assessment")
    assessment = None
    if assessment_data:
        assessment_data = dict(assessment_data)
        assessment_data["value"] = FourValue(assessment_data["value"])
        for name in ("supporting_refs", "refuting_refs", "source_families"):
            assessment_data[name] = tuple(assessment_data.get(name, ()))
        assessment_data["excluded"] = tuple(tuple(x) for x in assessment_data.get("excluded", ()))
        receipt_data = assessment_data.get("receipt")
        if receipt_data:
            assessment_data["receipt"] = EvidenceAssessmentReceipt(**receipt_data)
        assessment = EvidenceAssessment(**assessment_data)
    return CandidateRecord(candidate, CandidateState(value["state"]), value["scope_id"],
        value["claim_id"], FourValue(value["evidence_value"]), CheckStatus(value["formal_status"]),
        value.get("reason", ""), int(value.get("version", 1)), formal_receipt, assessment)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False)


@dataclass(frozen=True)
class CandidateStoreSnapshot:
    records: tuple[CandidateRecord, ...]
    snapshot_digest: str
    created_at: str


class SQLiteCandidateStore:
    def __init__(self, path: str | Path, *, verifier: EvidenceVerifier | None,
                 formal_verifier: CandidateFormalVerifier | None):
        self.path = str(path)
        if self.path == ":memory:":
            raise ValueError("CANDIDATE_STORE_MEMORY_DATABASE_UNSUPPORTED")
        self.verifier = verifier
        self.formal_verifier = formal_verifier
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
                CREATE TABLE IF NOT EXISTS lcse_candidate (
                    candidate_id TEXT PRIMARY KEY,
                    version INTEGER NOT NULL CHECK(version >= 1),
                    state TEXT NOT NULL,
                    record_json TEXT NOT NULL,
                    record_digest TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_candidate_event (
                    sequence INTEGER PRIMARY KEY,
                    candidate_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    from_state TEXT,
                    to_state TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    UNIQUE(candidate_id, version)
                );
                CREATE INDEX IF NOT EXISTS ix_lcse_candidate_state
                    ON lcse_candidate(state, updated_at);
            """)
        finally:
            c.close()

    def _append_event(self, c: sqlite3.Connection, record: CandidateRecord,
                      from_state: str | None, action: str) -> None:
        previous = c.execute("SELECT sequence,event_hash FROM lcse_candidate_event ORDER BY sequence DESC LIMIT 1").fetchone()
        sequence = previous["sequence"] + 1 if previous else 1
        previous_hash = previous["event_hash"] if previous else ""
        occurred_at = datetime.now(timezone.utc).isoformat()
        payload = {"action": action, "record_digest": digest(_record_dict(record))}
        body = {"sequence": sequence, "candidate_id": record.candidate.candidate_id,
            "version": record.version, "from_state": from_state, "to_state": record.state.value,
            "previous_hash": previous_hash, "payload": payload, "occurred_at": occurred_at}
        c.execute("INSERT INTO lcse_candidate_event(sequence,candidate_id,version,from_state,to_state,previous_hash,event_hash,payload_json,occurred_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (sequence, record.candidate.candidate_id, record.version, from_state, record.state.value,
             previous_hash, digest(body), _canonical(payload), occurred_at))

    def register(self, candidate: SemanticCandidate, *, scope_id: str, claim_id: str) -> tuple[CandidateRecord, bool]:
        if not self.verify_integrity():
            raise ValueError("CANDIDATE_STORE_INTEGRITY_FAILED")
        registry = CandidateRegistry(verifier=self.verifier, formal_verifier=self.formal_verifier)
        record = registry.register(candidate, scope_id=scope_id, claim_id=claim_id)
        raw = _canonical(_record_dict(record))
        record_digest = digest(_record_dict(record))
        now = datetime.now(timezone.utc).isoformat()
        c = self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            old = c.execute("SELECT record_json FROM lcse_candidate WHERE candidate_id=?",
                (candidate.candidate_id,)).fetchone()
            if old:
                existing = _record_from_dict(json.loads(old["record_json"]))
                if (digest(asdict(existing.candidate)) != digest(asdict(candidate))
                    or existing.scope_id != scope_id or existing.claim_id != claim_id):
                    raise ValueError("CANDIDATE_ID_IMMUTABLE_CONFLICT")
                c.rollback()
                return existing, False
            c.execute("INSERT INTO lcse_candidate(candidate_id,version,state,record_json,record_digest,updated_at) VALUES(?,?,?,?,?,?)",
                (candidate.candidate_id, record.version, record.state.value, raw, record_digest, now))
            self._append_event(c, record, None, "REGISTERED")
            c.commit()
            return record, True
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def _transition(self, candidate_id: str, expected_version: int, action: str, *,
                    receipt: CandidateFormalReceipt | None = None,
                    assessment: EvidenceAssessment | None = None,
                    now: datetime | None = None) -> CandidateRecord:
        if not self.verify_integrity():
            raise ValueError("CANDIDATE_STORE_INTEGRITY_FAILED")
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("CANDIDATE_EXPECTED_VERSION_INVALID")
        c = self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT version,record_json FROM lcse_candidate WHERE candidate_id=?",
                (candidate_id,)).fetchone()
            if row is None:
                raise KeyError("CANDIDATE_NOT_FOUND")
            if row["version"] != expected_version:
                raise ValueError("CANDIDATE_STALE_VERSION")
            current = _record_from_dict(json.loads(row["record_json"]))
            registry = CandidateRegistry(verifier=self.verifier, formal_verifier=self.formal_verifier)
            registry._items[candidate_id] = current
            if action == "FORMAL_CHECKED":
                if receipt is None:
                    raise ValueError("CANDIDATE_FORMAL_RECEIPT_REQUIRED")
                updated = registry.mark_well_formed(candidate_id, receipt=receipt, now=now)
            elif action == "EVIDENCE_ASSESSED":
                if assessment is None:
                    raise ValueError("CANDIDATE_EVIDENCE_ASSESSMENT_REQUIRED")
                updated = registry.assess(candidate_id, assessment, now=now)
            else:
                raise ValueError("CANDIDATE_STORE_ACTION_INVALID")
            if updated.version == current.version:
                c.rollback()
                return current
            raw = _canonical(_record_dict(updated))
            record_digest = digest(_record_dict(updated))
            now = datetime.now(timezone.utc).isoformat()
            cursor = c.execute("UPDATE lcse_candidate SET version=?,state=?,record_json=?,record_digest=?,updated_at=? WHERE candidate_id=? AND version=?",
                (updated.version, updated.state.value, raw, record_digest, now, candidate_id, expected_version))
            if cursor.rowcount != 1:
                raise ValueError("CANDIDATE_STALE_VERSION")
            self._append_event(c, updated, current.state.value, action)
            c.commit()
            return updated
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def mark_well_formed(self, candidate_id: str, *, expected_version: int,
                         receipt: CandidateFormalReceipt, now: datetime | None = None) -> CandidateRecord:
        return self._transition(candidate_id, expected_version, "FORMAL_CHECKED", receipt=receipt, now=now)

    def assess(self, candidate_id: str, *, expected_version: int,
               assessment: EvidenceAssessment, now: datetime | None = None) -> CandidateRecord:
        return self._transition(candidate_id, expected_version, "EVIDENCE_ASSESSED", assessment=assessment, now=now)

    def get(self, candidate_id: str) -> CandidateRecord | None:
        if not self.verify_integrity():
            raise ValueError("CANDIDATE_STORE_INTEGRITY_FAILED")
        c = self._connect()
        try:
            row = c.execute("SELECT record_json FROM lcse_candidate WHERE candidate_id=?", (candidate_id,)).fetchone()
            return _record_from_dict(json.loads(row["record_json"])) if row else None
        finally:
            c.close()

    def is_formally_well_formed(self, candidate_id: str, *, now: datetime | None = None) -> bool:
        record = self.get(candidate_id)
        if record is None:
            return False
        registry = CandidateRegistry(verifier=self.verifier, formal_verifier=self.formal_verifier)
        registry._items[candidate_id] = record
        return registry.is_formally_well_formed(candidate_id, now=now)

    def is_admissible(self, candidate_id: str, *, now: datetime | None = None) -> bool:
        record = self.get(candidate_id)
        if record is None:
            return False
        registry = CandidateRegistry(verifier=self.verifier, formal_verifier=self.formal_verifier)
        registry._items[candidate_id] = record
        return registry.is_admissible(candidate_id, now=now)

    def snapshot(self) -> CandidateStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("CANDIDATE_STORE_INTEGRITY_FAILED")
        c = self._connect()
        try:
            c.execute("BEGIN")
            rows = c.execute("SELECT record_json FROM lcse_candidate ORDER BY candidate_id").fetchall()
            records = tuple(_record_from_dict(json.loads(row["record_json"])) for row in rows)
            body = [_record_dict(record) for record in records]
            snapshot_digest = digest(body)
            created_at = datetime.now(timezone.utc).isoformat()
            c.commit()
            return CandidateStoreSnapshot(records, snapshot_digest, created_at)
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def verify_integrity(self) -> bool:
        c = self._connect()
        try:
            rows = c.execute("SELECT candidate_id,version,state,record_json,record_digest FROM lcse_candidate").fetchall()
            current = {}
            for row in rows:
                value = json.loads(row["record_json"])
                record = _record_from_dict(value)
                if _canonical(_record_dict(record)) != row["record_json"]:
                    return False
                if digest(_record_dict(record)) != row["record_digest"]:
                    return False
                if record.candidate.candidate_id != row["candidate_id"] or record.version != row["version"] or record.state.value != row["state"]:
                    return False
                current[row["candidate_id"]] = (record.version, record.state.value, row["record_digest"])
            events = c.execute("SELECT sequence,candidate_id,version,from_state,to_state,previous_hash,event_hash,payload_json,occurred_at FROM lcse_candidate_event ORDER BY sequence").fetchall()
            previous_hash = ""
            latest = {}
            for expected, row in enumerate(events, start=1):
                if row["sequence"] != expected or row["previous_hash"] != previous_hash:
                    return False
                payload = json.loads(row["payload_json"])
                if _canonical(payload) != row["payload_json"]:
                    return False
                body = {"sequence": row["sequence"], "candidate_id": row["candidate_id"],
                    "version": row["version"], "from_state": row["from_state"], "to_state": row["to_state"],
                    "previous_hash": row["previous_hash"], "payload": payload, "occurred_at": row["occurred_at"]}
                if digest(body) != row["event_hash"]:
                    return False
                prior = latest.get(row["candidate_id"], (0, None, None))
                action = payload.get("action")
                if row["version"] != prior[0] + 1:
                    return False
                if prior[0] == 0:
                    if (row["from_state"] is not None or row["to_state"] != CandidateState.PROPOSED_UNVERIFIED.value
                        or action != "REGISTERED"):
                        return False
                else:
                    if row["from_state"] != prior[1] or action not in {"FORMAL_CHECKED", "EVIDENCE_ASSESSED"}:
                        return False
                try:
                    CandidateState(row["to_state"])
                except ValueError:
                    return False
                latest[row["candidate_id"]] = (row["version"], row["to_state"], payload.get("record_digest"))
                previous_hash = row["event_hash"]
            return set(latest) == set(current) and all(
                latest[candidate_id] == current[candidate_id] for candidate_id in current
            )
        except (TypeError, ValueError, KeyError, json.JSONDecodeError, sqlite3.Error):
            return False
        finally:
            c.close()
