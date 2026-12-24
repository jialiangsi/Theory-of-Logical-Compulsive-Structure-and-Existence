"""Append-only SQLite evidence store with immutable snapshots and an audit hash chain.

This is a local reference store. Production deployments still require a
PostgreSQL/RLS adapter, external WORM audit, and KMS/HSM-backed verification.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
import json
import sqlite3
from pathlib import Path
from typing import Any

from .eag_ps import digest
from .evidence import (
    ClaimRecord, EvidenceGraph, EvidenceRecord, EvidenceVerification,
    EvidenceVerificationReceipt, EvidenceRevocationReceipt, EvidenceVerifier, EvidenceRevocationVerifier,
)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False)


def _claim_from_json(raw: str) -> ClaimRecord:
    return ClaimRecord(**json.loads(raw))


def _record_from_json(raw: str) -> EvidenceRecord:
    value = json.loads(raw)
    value["verification"] = EvidenceVerification(value["verification"])
    value["provenance_refs"] = tuple(value.get("provenance_refs", ()))
    return EvidenceRecord(**value)


def _receipt_from_json(raw: str) -> EvidenceVerificationReceipt:
    value = json.loads(raw)
    value["provenance_refs"] = tuple(value.get("provenance_refs", ()))
    return EvidenceVerificationReceipt(**value)


def _revocation_from_json(raw: str) -> EvidenceRevocationReceipt:
    return EvidenceRevocationReceipt(**json.loads(raw))


@dataclass(frozen=True)
class EvidenceStoreSnapshot:
    claims: tuple[ClaimRecord, ...]
    records: tuple[EvidenceRecord, ...]
    verification_receipts: tuple[EvidenceVerificationReceipt, ...]
    snapshot_digest: str
    created_at: str
    tenant_ref: str = ""
    revocation_receipts: tuple[EvidenceRevocationReceipt, ...] = ()

    def computed_digest(self) -> str:
        body = {
            "claims": [asdict(item) for item in self.claims],
            "records": [asdict(item) for item in self.records],
            "verification_receipts": [asdict(item) for item in self.verification_receipts],
        }
        if self.revocation_receipts:
            body["revocation_receipts"] = [
                asdict(item) for item in self.revocation_receipts
            ]
        if self.tenant_ref:
            body["tenant_ref"] = self.tenant_ref
        return digest(body)

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if (
            not isinstance(self.claims, tuple)
            or any(not isinstance(item, ClaimRecord) for item in self.claims)
            or tuple(item.claim_id for item in self.claims)
                != tuple(sorted(set(item.claim_id for item in self.claims)))
        ):
            issues.append("EVIDENCE_STORE_SNAPSHOT_CLAIMS_INVALID")
        if (
            not isinstance(self.records, tuple)
            or any(not isinstance(item, EvidenceRecord) for item in self.records)
            or tuple(item.evidence_id for item in self.records)
                != tuple(sorted(set(item.evidence_id for item in self.records)))
        ):
            issues.append("EVIDENCE_STORE_SNAPSHOT_RECORDS_INVALID")
        if (
            not isinstance(self.verification_receipts, tuple)
            or any(not isinstance(item, EvidenceVerificationReceipt) for item in self.verification_receipts)
            or tuple(item.evidence_id for item in self.verification_receipts)
                != tuple(sorted(set(item.evidence_id for item in self.verification_receipts)))
        ):
            issues.append("EVIDENCE_STORE_SNAPSHOT_RECEIPTS_INVALID")
        if (
            not isinstance(self.revocation_receipts, tuple)
            or any(not isinstance(item, EvidenceRevocationReceipt) for item in self.revocation_receipts)
            or tuple(item.evidence_id for item in self.revocation_receipts)
                != tuple(sorted(set(item.evidence_id for item in self.revocation_receipts)))
        ):
            issues.append("EVIDENCE_STORE_SNAPSHOT_REVOCATIONS_INVALID")
        if not isinstance(self.tenant_ref, str):
            issues.append("EVIDENCE_STORE_SNAPSHOT_TENANT_INVALID")
        if not isinstance(self.created_at, str):
            issues.append("EVIDENCE_STORE_SNAPSHOT_CREATED_AT_INVALID")
        else:
            try:
                created = datetime.fromisoformat(self.created_at.replace("Z", "+00:00"))
                if created.tzinfo is None or created.utcoffset() is None:
                    raise ValueError
            except (AttributeError, TypeError, ValueError):
                issues.append("EVIDENCE_STORE_SNAPSHOT_CREATED_AT_INVALID")
        if (
            not isinstance(self.snapshot_digest, str)
            or len(self.snapshot_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in self.snapshot_digest)
        ):
            issues.append("EVIDENCE_STORE_SNAPSHOT_DIGEST_INVALID")
        elif not issues:
            try:
                if self.computed_digest() != self.snapshot_digest:
                    issues.append("EVIDENCE_STORE_SNAPSHOT_CONTENT_DIGEST_MISMATCH")
            except (TypeError, ValueError):
                issues.append("EVIDENCE_STORE_SNAPSHOT_CONTENT_INVALID")
        return tuple(sorted(set(issues)))


class SQLiteEvidenceStore:
    """Immutable claim/evidence/receipt storage with append-only revocation events."""

    def __init__(self, path: str | Path, *, verifier: EvidenceVerifier | None = None,
                 revocation_verifier: EvidenceRevocationVerifier | None = None,
                 tenant_ref: str = ""):
        self.path = str(path)
        if self.path == ":memory:":
            raise ValueError("EVIDENCE_STORE_MEMORY_DATABASE_UNSUPPORTED")
        if not isinstance(tenant_ref, str) or (
            tenant_ref and (
                not tenant_ref.startswith("tenant:")
                or any(ch.isspace() or ord(ch) < 32 for ch in tenant_ref)
            )
        ):
            raise ValueError("EVIDENCE_STORE_TENANT_REF_INVALID")
        self.tenant_ref = tenant_ref
        self.verifier = verifier
        self.revocation_verifier = revocation_verifier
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
                CREATE TABLE IF NOT EXISTS lcse_claim (
                    claim_id TEXT PRIMARY KEY,
                    record_json TEXT NOT NULL,
                    record_digest TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_evidence (
                    evidence_id TEXT PRIMARY KEY,
                    claim_id TEXT NOT NULL REFERENCES lcse_claim(claim_id),
                    record_json TEXT NOT NULL,
                    record_digest TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_evidence_verification_receipt (
                    evidence_id TEXT PRIMARY KEY REFERENCES lcse_evidence(evidence_id),
                    receipt_json TEXT NOT NULL,
                    receipt_digest TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_evidence_revocation (
                    evidence_id TEXT PRIMARY KEY REFERENCES lcse_evidence(evidence_id),
                    reason_code TEXT NOT NULL,
                    revoker_ref TEXT NOT NULL,
                    revoked_at TEXT NOT NULL,
                    receipt_json TEXT NOT NULL,
                    revocation_digest TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_evidence_event (
                    sequence INTEGER PRIMARY KEY,
                    action TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS ix_lcse_evidence_claim
                    ON lcse_evidence(claim_id, evidence_id);
            """)
        finally:
            c.close()

    def _append_event(self, c: sqlite3.Connection, action: str, entity_id: str,
                      payload: dict[str, Any], *, now: datetime | None = None) -> None:
        row = c.execute("SELECT sequence,event_hash FROM lcse_evidence_event ORDER BY sequence DESC LIMIT 1").fetchone()
        sequence = (row["sequence"] + 1) if row else 1
        previous_hash = row["event_hash"] if row else ""
        instant = now or datetime.now(timezone.utc)
        if not isinstance(instant, datetime) or instant.tzinfo is None:
            raise ValueError("EVIDENCE_EVENT_NOW_MUST_BE_TIMEZONE_AWARE")
        occurred_at = instant.isoformat()
        body = {"sequence": sequence, "action": action, "entity_id": entity_id,
            "previous_hash": previous_hash, "payload": payload, "occurred_at": occurred_at}
        c.execute(
            "INSERT INTO lcse_evidence_event(sequence,action,entity_id,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (sequence, action, entity_id, previous_hash, digest(body), _canonical(payload), occurred_at),
        )

    def register_claim(self, claim: ClaimRecord, *, now: datetime | None = None) -> bool:
        if not isinstance(claim, ClaimRecord) or not all((claim.claim_id, claim.subject_ref,
            claim.predicate_ref, claim.object_ref, claim.scope_id, claim.semantics_version)):
            raise ValueError("EVIDENCE_CLAIM_FIELDS_REQUIRED")
        instant = now or datetime.now(timezone.utc)
        if not isinstance(instant, datetime) or instant.tzinfo is None:
            raise ValueError("EVIDENCE_CLAIM_NOW_MUST_BE_TIMEZONE_AWARE")
        raw = _canonical(asdict(claim)); record_digest = digest(asdict(claim))
        created_at = instant.isoformat()
        c = self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            old = c.execute("SELECT record_digest FROM lcse_claim WHERE claim_id=?", (claim.claim_id,)).fetchone()
            if old:
                if old["record_digest"] != record_digest:
                    raise ValueError("EVIDENCE_CLAIM_IMMUTABLE_CONFLICT")
                c.rollback()
                return False
            c.execute("INSERT INTO lcse_claim(claim_id,record_json,record_digest,created_at) VALUES(?,?,?,?)",
                (claim.claim_id, raw, record_digest, created_at))
            self._append_event(
                c, "CLAIM_REGISTERED", claim.claim_id,
                {"record_digest": record_digest}, now=instant,
            )
            c.commit()
            return True
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def append_evidence(self, record: EvidenceRecord, *,
                        receipt: EvidenceVerificationReceipt | None = None,
                        now: datetime | None = None) -> bool:
        if not isinstance(record, EvidenceRecord) or not all((record.evidence_id, record.claim_id,
            record.source_ref, record.source_family, record.scope_id, record.observed_at, record.payload_digest)):
            raise ValueError("EVIDENCE_RECORD_FIELDS_REQUIRED")
        try:
            actual_payload_digest = digest(dict(record.payload))
        except (TypeError, ValueError):
            raise ValueError("EVIDENCE_PAYLOAD_INVALID")
        if actual_payload_digest != record.payload_digest:
            raise ValueError("EVIDENCE_PAYLOAD_DIGEST_MISMATCH")
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None:
            raise ValueError("EVIDENCE_NOW_MUST_BE_TIMEZONE_AWARE")
        if receipt is not None:
            if self.verifier is None:
                raise ValueError("EVIDENCE_VERIFIER_UNAVAILABLE")
            if not self.verifier.verify(receipt, record, now=now):
                raise ValueError("EVIDENCE_VERIFICATION_RECEIPT_INVALID")
        raw = _canonical(asdict(record)); record_digest = digest(asdict(record))
        receipt_raw = _canonical(asdict(receipt)) if receipt is not None else None
        receipt_digest = digest(asdict(receipt)) if receipt is not None else None
        created_at = now.isoformat()
        c = self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM lcse_claim WHERE claim_id=?", (record.claim_id,)).fetchone() is None:
                raise ValueError("EVIDENCE_CLAIM_NOT_REGISTERED")
            old = c.execute("SELECT record_digest FROM lcse_evidence WHERE evidence_id=?", (record.evidence_id,)).fetchone()
            if old:
                if old["record_digest"] != record_digest:
                    raise ValueError("EVIDENCE_RECORD_IMMUTABLE_CONFLICT")
                old_receipt = c.execute(
                    "SELECT receipt_digest FROM lcse_evidence_verification_receipt WHERE evidence_id=?",
                    (record.evidence_id,),
                ).fetchone()
                if receipt_digest and (old_receipt is None or old_receipt["receipt_digest"] != receipt_digest):
                    raise ValueError("EVIDENCE_RECEIPT_IMMUTABLE_CONFLICT")
                c.rollback()
                return False
            c.execute("INSERT INTO lcse_evidence(evidence_id,claim_id,record_json,record_digest,created_at) VALUES(?,?,?,?,?)",
                (record.evidence_id, record.claim_id, raw, record_digest, created_at))
            if receipt is not None:
                c.execute("INSERT INTO lcse_evidence_verification_receipt(evidence_id,receipt_json,receipt_digest,created_at) VALUES(?,?,?,?)",
                    (record.evidence_id, receipt_raw, receipt_digest, created_at))
            self._append_event(
                c, "EVIDENCE_APPENDED", record.evidence_id,
                {"record_digest": record_digest, "receipt_digest": receipt_digest}, now=now,
            )
            c.commit()
            return True
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def revoke_evidence(self, evidence_id: str, *, receipt: EvidenceRevocationReceipt) -> bool:
        if not isinstance(receipt, EvidenceRevocationReceipt) or receipt.evidence_id != evidence_id:
            raise ValueError("EVIDENCE_REVOCATION_RECEIPT_INVALID")
        if self.revocation_verifier is None or not self.revocation_verifier.verify(
            receipt, now=datetime.now(timezone.utc)
        ):
            raise ValueError("EVIDENCE_REVOCATION_RECEIPT_INVALID")
        if not all((receipt.reason_code, receipt.revoker_ref)):
            raise ValueError("EVIDENCE_REVOCATION_FIELDS_REQUIRED")
        timestamp = receipt.revoked_at
        revocation_raw = _canonical(asdict(receipt))
        revocation_digest = digest(asdict(receipt))
        c = self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM lcse_evidence WHERE evidence_id=?", (evidence_id,)).fetchone() is None:
                raise KeyError("EVIDENCE_NOT_FOUND")
            old = c.execute("SELECT revocation_digest FROM lcse_evidence_revocation WHERE evidence_id=?",
                (evidence_id,)).fetchone()
            if old:
                if old["revocation_digest"] != revocation_digest:
                    raise ValueError("EVIDENCE_REVOCATION_IMMUTABLE_CONFLICT")
                c.rollback()
                return False
            c.execute("INSERT INTO lcse_evidence_revocation(evidence_id,reason_code,revoker_ref,revoked_at,receipt_json,revocation_digest) VALUES(?,?,?,?,?,?)",
                (evidence_id, receipt.reason_code, receipt.revoker_ref, timestamp, revocation_raw, revocation_digest))
            self._append_event(c, "EVIDENCE_REVOKED", evidence_id, {"revocation_digest": revocation_digest})
            c.commit()
            return True
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def snapshot(self, *, now: datetime | None = None) -> EvidenceStoreSnapshot:
        instant = now or datetime.now(timezone.utc)
        if not isinstance(instant, datetime) or instant.tzinfo is None:
            raise ValueError("EVIDENCE_SNAPSHOT_NOW_MUST_BE_TIMEZONE_AWARE")
        c = self._connect()
        try:
            c.execute("BEGIN")
            claim_rows = c.execute("SELECT record_json,record_digest FROM lcse_claim ORDER BY claim_id").fetchall()
            evidence_rows = c.execute("SELECT evidence_id,record_json,record_digest FROM lcse_evidence ORDER BY evidence_id").fetchall()
            receipt_rows = c.execute("SELECT evidence_id,receipt_json,receipt_digest FROM lcse_evidence_verification_receipt ORDER BY evidence_id").fetchall()
            revoked_rows = c.execute(
                "SELECT evidence_id,receipt_json FROM lcse_evidence_revocation ORDER BY evidence_id"
            ).fetchall()
            claims = tuple(_claim_from_json(x["record_json"]) for x in claim_rows)
            records = tuple(_record_from_json(x["record_json"]) for x in evidence_rows)
            receipts = tuple(_receipt_from_json(x["receipt_json"]) for x in receipt_rows)
            revocation_receipts = tuple(_revocation_from_json(x["receipt_json"]) for x in revoked_rows)
            revoked = {x["evidence_id"] for x in revoked_rows}
            records = tuple(replace(x, verification=EvidenceVerification.REVOKED) if x.evidence_id in revoked else x for x in records)
            body = {"claims": [asdict(x) for x in claims], "records": [asdict(x) for x in records],
                "verification_receipts": [asdict(x) for x in receipts]}
            if revocation_receipts:
                body["revocation_receipts"] = [asdict(x) for x in revocation_receipts]
            if self.tenant_ref:
                body["tenant_ref"] = self.tenant_ref
            snapshot_digest = digest(body)
            created_at = instant.isoformat()
            c.commit()
            return EvidenceStoreSnapshot(
                claims, records, receipts, snapshot_digest, created_at, self.tenant_ref,
                revocation_receipts,
            )
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def snapshot_for_claims(
        self, claim_ids: tuple[str, ...], scope_id: str, *,
        now: datetime | None = None,
    ) -> EvidenceStoreSnapshot:
        """Return a verified immutable slice for an explicit multi-claim scope."""
        if (
            not isinstance(claim_ids, tuple) or not claim_ids
            or claim_ids != tuple(sorted(set(claim_ids)))
            or len(claim_ids) > 1024
            or any(not isinstance(ref, str) or not ref.startswith("claim:") for ref in claim_ids)
            or not isinstance(scope_id, str) or not scope_id.strip() or len(scope_id) > 256
        ):
            raise ValueError("EVIDENCE_MULTI_CLAIM_SNAPSHOT_ARGUMENT_INVALID")
        if not self.verify_integrity():
            raise ValueError("EVIDENCE_STORE_INTEGRITY_FAILED")
        source = self.snapshot(now=now)
        requested = set(claim_ids)
        claims = tuple(item for item in source.claims if item.claim_id in requested)
        if {item.claim_id for item in claims} != requested or any(
            item.scope_id != scope_id for item in claims
        ):
            raise ValueError("EVIDENCE_MULTI_CLAIM_SCOPE_MISMATCH")
        records = tuple(
            item for item in source.records
            if item.claim_id in requested and item.scope_id == scope_id
        )
        evidence_ids = {item.evidence_id for item in records}
        receipts = tuple(
            item for item in source.verification_receipts
            if item.evidence_id in evidence_ids
        )
        revocation_receipts = tuple(
            item for item in source.revocation_receipts if item.evidence_id in evidence_ids
        )
        body = {
            "claims": [asdict(item) for item in claims],
            "records": [asdict(item) for item in records],
            "verification_receipts": [asdict(item) for item in receipts],
        }
        if revocation_receipts:
            body["revocation_receipts"] = [asdict(item) for item in revocation_receipts]
        if source.tenant_ref:
            body["tenant_ref"] = source.tenant_ref
        return EvidenceStoreSnapshot(
            claims, records, receipts, digest(body), source.created_at, source.tenant_ref,
            revocation_receipts,
        )

    def graph(self) -> EvidenceGraph:
        if not self.verify_integrity():
            raise ValueError("EVIDENCE_STORE_INTEGRITY_FAILED")
        snap = self.snapshot()
        return EvidenceGraph(
            snap.claims, snap.records,
            verification_receipts=snap.verification_receipts,
            revocation_receipts=snap.revocation_receipts,
            verifier=self.verifier,
            revocation_verifier=self.revocation_verifier,
            source_snapshot_digest=snap.snapshot_digest,
            source_tenant_ref=snap.tenant_ref,
        )

    def verify_integrity(self) -> bool:
        c = self._connect()
        try:
            claims = c.execute("SELECT claim_id,record_json,record_digest FROM lcse_claim").fetchall()
            evidence = c.execute("SELECT evidence_id,record_json,record_digest FROM lcse_evidence").fetchall()
            receipts = c.execute("SELECT evidence_id,receipt_json,receipt_digest FROM lcse_evidence_verification_receipt").fetchall()
            revocations = c.execute("SELECT evidence_id,reason_code,revoker_ref,revoked_at,receipt_json,revocation_digest FROM lcse_evidence_revocation").fetchall()
            events = c.execute("SELECT sequence,action,entity_id,previous_hash,event_hash,payload_json,occurred_at FROM lcse_evidence_event ORDER BY sequence").fetchall()
            claim_digests = {}
            evidence_digests = {}
            receipt_digests = {}
            revocation_digests = {}
            for row in claims:
                value = _claim_from_json(row["record_json"])
                if _canonical(asdict(value)) != row["record_json"] or digest(asdict(value)) != row["record_digest"]:
                    return False
                claim_digests[row["claim_id"]] = row["record_digest"]
            for row in evidence:
                value = _record_from_json(row["record_json"])
                if _canonical(asdict(value)) != row["record_json"] or digest(asdict(value)) != row["record_digest"]:
                    return False
                evidence_digests[row["evidence_id"]] = row["record_digest"]
            for row in receipts:
                value = _receipt_from_json(row["receipt_json"])
                if _canonical(asdict(value)) != row["receipt_json"] or digest(asdict(value)) != row["receipt_digest"]:
                    return False
                receipt_digests[row["evidence_id"]] = row["receipt_digest"]
            for row in revocations:
                receipt = EvidenceRevocationReceipt(**json.loads(row["receipt_json"]))
                if (_canonical(asdict(receipt)) != row["receipt_json"]
                    or digest(asdict(receipt)) != row["revocation_digest"]
                    or receipt.evidence_id != row["evidence_id"]
                    or receipt.reason_code != row["reason_code"]
                    or receipt.revoker_ref != row["revoker_ref"]
                    or receipt.revoked_at != row["revoked_at"]
                    or self.revocation_verifier is None
                    or not self.revocation_verifier.verify(receipt, now=datetime.now(timezone.utc))):
                    return False
                revocation_digests[row["evidence_id"]] = row["revocation_digest"]
            previous_hash = ""
            seen_claims = set()
            seen_evidence = set()
            seen_revocations = set()
            for expected, row in enumerate(events, start=1):
                if row["sequence"] != expected or row["previous_hash"] != previous_hash:
                    return False
                payload = json.loads(row["payload_json"])
                if _canonical(payload) != row["payload_json"]:
                    return False
                body = {"sequence": row["sequence"], "action": row["action"], "entity_id": row["entity_id"],
                    "previous_hash": row["previous_hash"], "payload": payload, "occurred_at": row["occurred_at"]}
                if digest(body) != row["event_hash"]:
                    return False
                action = row["action"]
                entity_id = row["entity_id"]
                if action == "CLAIM_REGISTERED":
                    if claim_digests.get(entity_id) != payload.get("record_digest"):
                        return False
                    seen_claims.add(entity_id)
                elif action == "EVIDENCE_APPENDED":
                    if evidence_digests.get(entity_id) != payload.get("record_digest"):
                        return False
                    if receipt_digests.get(entity_id) != payload.get("receipt_digest"):
                        return False
                    seen_evidence.add(entity_id)
                elif action == "EVIDENCE_REVOKED":
                    if revocation_digests.get(entity_id) != payload.get("revocation_digest"):
                        return False
                    seen_revocations.add(entity_id)
                else:
                    return False
                previous_hash = row["event_hash"]
            return (seen_claims == set(claim_digests)
                and seen_evidence == set(evidence_digests)
                and seen_revocations == set(revocation_digests))
        except (TypeError, ValueError, KeyError, json.JSONDecodeError, sqlite3.Error):
            return False
        finally:
            c.close()
