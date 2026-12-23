"""Tenant-isolated PostgreSQL evidence store with immutable records and audit chain."""
from __future__ import annotations

from dataclasses import asdict, replace
from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .evidence import (
    ClaimRecord, EvidenceGraph, EvidenceRecord, EvidenceVerification,
    EvidenceVerificationReceipt, EvidenceRevocationReceipt,
    EvidenceVerifier, EvidenceRevocationVerifier,
)
from .evidence_store import (
    EvidenceStoreSnapshot, _claim_from_json, _record_from_json,
    _receipt_from_json, _revocation_from_json, _canonical,
)
from .postgres_schema import verify_tenant_rls_schema


class PostgresEvidenceStore:
    """PostgreSQL evidence adapter. The authenticated tenant is never request/model supplied."""

    def __init__(
        self, connection_factory: Callable[[], Any] | None = None, *,
        dsn: str | None = None, tenant_context: Callable[[], str] | None = None,
        verifier: EvidenceVerifier | None = None,
        revocation_verifier: EvidenceRevocationVerifier | None = None,
        initialize_schema: bool = False,
    ):
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_EVIDENCE_STORE_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        if not callable(tenant_context):
            raise ValueError("POSTGRES_EVIDENCE_TENANT_CONTEXT_REQUIRED")
        if type(initialize_schema) is not bool:
            raise ValueError("POSTGRES_EVIDENCE_INITIALIZE_SCHEMA_FLAG_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.verifier = verifier
        self.revocation_verifier = revocation_verifier
        if initialize_schema:
            self.initialize()
        elif not self.verify_schema():
            raise RuntimeError("POSTGRES_EVIDENCE_SCHEMA_NOT_READY")

    def _connect(self):
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        return connection

    def _tenant_id(self) -> str:
        tenant_id = self.tenant_context()
        if (not isinstance(tenant_id, str) or not tenant_id
            or tenant_id != tenant_id.strip() or len(tenant_id) > 256
            or "\x00" in tenant_id):
            raise ValueError("POSTGRES_EVIDENCE_TENANT_CONTEXT_INVALID")
        return tenant_id

    @staticmethod
    def _set_tenant(cursor, tenant_id: str) -> None:
        cursor.execute("SELECT set_config('lcse.tenant_id', %s, true)", (tenant_id,))

    @staticmethod
    def _row_dict(cursor, row) -> dict[str, Any]:
        if isinstance(row, Mapping):
            return dict(row)
        names = [item.name if hasattr(item, "name") else item[0] for item in cursor.description]
        return dict(zip(names, row))

    @staticmethod
    def _json_object(value: Any) -> dict[str, Any]:
        parsed = json.loads(value) if isinstance(value, str) else value
        if not isinstance(parsed, dict):
            raise ValueError("POSTGRES_EVIDENCE_JSON_OBJECT_INVALID")
        return parsed

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_evidence_claim": "lcse_evidence_claim_tenant_policy",
            "lcse_evidence_record": "lcse_evidence_record_tenant_policy",
            "lcse_evidence_verification_receipt": "lcse_evidence_receipt_tenant_policy",
            "lcse_evidence_revocation": "lcse_evidence_revocation_tenant_policy",
            "lcse_evidence_event_head": "lcse_evidence_event_head_tenant_policy",
            "lcse_evidence_event": "lcse_evidence_event_tenant_policy",
        })

    def initialize(self) -> None:
        statements = (
            """CREATE TABLE IF NOT EXISTS lcse_evidence_claim (
                tenant_id TEXT NOT NULL, claim_id TEXT NOT NULL, scope_id TEXT NOT NULL,
                record_json JSONB NOT NULL, record_digest TEXT NOT NULL, created_at TEXT NOT NULL,
                PRIMARY KEY (tenant_id, claim_id)
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_evidence_record (
                tenant_id TEXT NOT NULL, evidence_id TEXT NOT NULL, claim_id TEXT NOT NULL,
                scope_id TEXT NOT NULL, record_json JSONB NOT NULL, record_digest TEXT NOT NULL,
                created_at TEXT NOT NULL, PRIMARY KEY (tenant_id, evidence_id),
                FOREIGN KEY (tenant_id, claim_id)
                    REFERENCES lcse_evidence_claim(tenant_id, claim_id) ON DELETE RESTRICT
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_evidence_verification_receipt (
                tenant_id TEXT NOT NULL, evidence_id TEXT NOT NULL, receipt_json JSONB NOT NULL,
                receipt_digest TEXT NOT NULL, created_at TEXT NOT NULL,
                PRIMARY KEY (tenant_id, evidence_id),
                FOREIGN KEY (tenant_id, evidence_id)
                    REFERENCES lcse_evidence_record(tenant_id, evidence_id) ON DELETE RESTRICT
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_evidence_revocation (
                tenant_id TEXT NOT NULL, evidence_id TEXT NOT NULL, reason_code TEXT NOT NULL,
                revoker_ref TEXT NOT NULL, revoked_at TEXT NOT NULL, receipt_json JSONB NOT NULL,
                revocation_digest TEXT NOT NULL, PRIMARY KEY (tenant_id, evidence_id),
                FOREIGN KEY (tenant_id, evidence_id)
                    REFERENCES lcse_evidence_record(tenant_id, evidence_id) ON DELETE RESTRICT
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_evidence_event_head (
                tenant_id TEXT PRIMARY KEY, last_sequence BIGINT NOT NULL DEFAULT 0,
                last_hash TEXT NOT NULL DEFAULT ''
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_evidence_event (
                tenant_id TEXT NOT NULL, sequence BIGINT NOT NULL CHECK (sequence >= 1),
                action TEXT NOT NULL CHECK (action IN ('CLAIM_REGISTERED','EVIDENCE_APPENDED','EVIDENCE_REVOKED')),
                entity_id TEXT NOT NULL, previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL,
                payload_json JSONB NOT NULL, occurred_at TEXT NOT NULL,
                PRIMARY KEY (tenant_id, sequence)
            )""",
            "CREATE INDEX IF NOT EXISTS ix_lcse_evidence_claim ON lcse_evidence_record(tenant_id,claim_id,evidence_id)",
            "ALTER TABLE lcse_evidence_claim ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_evidence_claim FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_evidence_record ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_evidence_record FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_evidence_verification_receipt ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_evidence_verification_receipt FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_evidence_revocation ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_evidence_revocation FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_evidence_event_head ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_evidence_event_head FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_evidence_event ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_evidence_event FORCE ROW LEVEL SECURITY",
            "DROP POLICY IF EXISTS lcse_evidence_claim_tenant_policy ON lcse_evidence_claim",
            """CREATE POLICY lcse_evidence_claim_tenant_policy ON lcse_evidence_claim
                USING (tenant_id = current_setting('lcse.tenant_id', true))
                WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))""",
            "DROP POLICY IF EXISTS lcse_evidence_record_tenant_policy ON lcse_evidence_record",
            """CREATE POLICY lcse_evidence_record_tenant_policy ON lcse_evidence_record
                USING (tenant_id = current_setting('lcse.tenant_id', true))
                WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))""",
            "DROP POLICY IF EXISTS lcse_evidence_receipt_tenant_policy ON lcse_evidence_verification_receipt",
            """CREATE POLICY lcse_evidence_receipt_tenant_policy ON lcse_evidence_verification_receipt
                USING (tenant_id = current_setting('lcse.tenant_id', true))
                WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))""",
            "DROP POLICY IF EXISTS lcse_evidence_revocation_tenant_policy ON lcse_evidence_revocation",
            """CREATE POLICY lcse_evidence_revocation_tenant_policy ON lcse_evidence_revocation
                USING (tenant_id = current_setting('lcse.tenant_id', true))
                WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))""",
            "DROP POLICY IF EXISTS lcse_evidence_event_head_tenant_policy ON lcse_evidence_event_head",
            """CREATE POLICY lcse_evidence_event_head_tenant_policy ON lcse_evidence_event_head
                USING (tenant_id = current_setting('lcse.tenant_id', true))
                WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))""",
            "DROP POLICY IF EXISTS lcse_evidence_event_tenant_policy ON lcse_evidence_event",
            """CREATE POLICY lcse_evidence_event_tenant_policy ON lcse_evidence_event
                USING (tenant_id = current_setting('lcse.tenant_id', true))
                WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))""",
        )
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, self._tenant_id())
                for statement in statements:
                    cursor.execute(statement)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _append_event(self, cursor, tenant_id: str, action: str, entity_id: str,
                      payload: dict[str, Any], occurred_at: str) -> None:
        cursor.execute(
            "INSERT INTO lcse_evidence_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_evidence_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        body = {
            "tenant_id": tenant_id, "sequence": sequence, "action": action,
            "entity_id": entity_id, "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_evidence_event(tenant_id,sequence,action,entity_id,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, action, entity_id, previous_hash, event_hash,
             _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_evidence_event_head SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def register_claim(self, claim: ClaimRecord) -> bool:
        if not isinstance(claim, ClaimRecord) or not all(
            isinstance(x, str) and x.strip() for x in (
                claim.claim_id, claim.subject_ref, claim.predicate_ref,
                claim.object_ref, claim.scope_id, claim.semantics_version,
            )
        ):
            raise ValueError("EVIDENCE_CLAIM_FIELDS_REQUIRED")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_EVIDENCE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        value = asdict(claim)
        record_json = _canonical(value)
        record_digest = digest(value)
        created_at = datetime.now(timezone.utc).isoformat()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "INSERT INTO lcse_evidence_claim(tenant_id,claim_id,scope_id,record_json,record_digest,created_at) "
                    "VALUES(%s,%s,%s,%s::jsonb,%s,%s) ON CONFLICT(tenant_id,claim_id) DO NOTHING RETURNING claim_id",
                    (tenant_id, claim.claim_id, claim.scope_id, record_json, record_digest, created_at),
                )
                inserted = cursor.fetchone()
                if inserted is None:
                    cursor.execute(
                        "SELECT record_digest,record_json,scope_id FROM lcse_evidence_claim "
                        "WHERE tenant_id=%s AND claim_id=%s", (tenant_id, claim.claim_id),
                    )
                    row = self._row_dict(cursor, cursor.fetchone())
                    if (row["record_digest"] != record_digest or row["scope_id"] != claim.scope_id
                        or _canonical(self._json_object(row["record_json"])) != record_json):
                        raise ValueError("EVIDENCE_CLAIM_IMMUTABLE_CONFLICT")
                    connection.rollback()
                    return False
                self._append_event(cursor, tenant_id, "CLAIM_REGISTERED", claim.claim_id,
                    {"record_digest": record_digest}, created_at)
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def append_evidence(
        self, record: EvidenceRecord, *,
        receipt: EvidenceVerificationReceipt | None = None,
        now: datetime | None = None,
    ) -> bool:
        if not isinstance(record, EvidenceRecord) or not all(
            isinstance(x, str) and x.strip() for x in (
                record.evidence_id, record.claim_id, record.source_ref,
                record.source_family, record.scope_id, record.observed_at,
                record.payload_digest,
            )
        ):
            raise ValueError("EVIDENCE_RECORD_FIELDS_REQUIRED")
        try:
            actual_payload_digest = digest(dict(record.payload))
        except (TypeError, ValueError):
            raise ValueError("EVIDENCE_PAYLOAD_INVALID") from None
        if actual_payload_digest != record.payload_digest:
            raise ValueError("EVIDENCE_PAYLOAD_DIGEST_MISMATCH")
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("EVIDENCE_NOW_MUST_BE_TIMEZONE_AWARE")
        if receipt is not None:
            if self.verifier is None or not self.verifier.verify(receipt, record, now=now):
                raise ValueError("EVIDENCE_VERIFICATION_RECEIPT_INVALID")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_EVIDENCE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        record_value = asdict(record)
        record_json = _canonical(record_value)
        record_digest = digest(record_value)
        receipt_value = asdict(receipt) if receipt is not None else None
        receipt_json = _canonical(receipt_value) if receipt_value is not None else None
        receipt_digest = digest(receipt_value) if receipt_value is not None else ""
        created_at = now.astimezone(timezone.utc).isoformat()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT scope_id FROM lcse_evidence_claim WHERE tenant_id=%s AND claim_id=%s",
                    (tenant_id, record.claim_id),
                )
                claim_row = cursor.fetchone()
                if claim_row is None:
                    raise ValueError("EVIDENCE_CLAIM_NOT_REGISTERED")
                if self._row_dict(cursor, claim_row)["scope_id"] != record.scope_id:
                    raise ValueError("EVIDENCE_SCOPE_MISMATCH")
                cursor.execute(
                    "INSERT INTO lcse_evidence_record(tenant_id,evidence_id,claim_id,scope_id,record_json,record_digest,created_at) "
                    "VALUES(%s,%s,%s,%s,%s::jsonb,%s,%s) ON CONFLICT(tenant_id,evidence_id) DO NOTHING RETURNING evidence_id",
                    (tenant_id, record.evidence_id, record.claim_id, record.scope_id,
                     record_json, record_digest, created_at),
                )
                inserted = cursor.fetchone()
                if inserted is None:
                    cursor.execute(
                        "SELECT record_json,record_digest FROM lcse_evidence_record "
                        "WHERE tenant_id=%s AND evidence_id=%s", (tenant_id, record.evidence_id),
                    )
                    old = self._row_dict(cursor, cursor.fetchone())
                    if (old["record_digest"] != record_digest
                        or _canonical(self._json_object(old["record_json"])) != record_json):
                        raise ValueError("EVIDENCE_RECORD_IMMUTABLE_CONFLICT")
                    cursor.execute(
                        "SELECT receipt_digest FROM lcse_evidence_verification_receipt "
                        "WHERE tenant_id=%s AND evidence_id=%s", (tenant_id, record.evidence_id),
                    )
                    old_receipt = cursor.fetchone()
                    if receipt_digest and (
                        old_receipt is None or self._row_dict(cursor, old_receipt)["receipt_digest"] != receipt_digest
                    ):
                        raise ValueError("EVIDENCE_RECEIPT_IMMUTABLE_CONFLICT")
                    connection.rollback()
                    return False
                if receipt_value is not None:
                    cursor.execute(
                        "INSERT INTO lcse_evidence_verification_receipt(tenant_id,evidence_id,receipt_json,receipt_digest,created_at) "
                        "VALUES(%s,%s,%s::jsonb,%s,%s)",
                        (tenant_id, record.evidence_id, receipt_json, receipt_digest, created_at),
                    )
                self._append_event(cursor, tenant_id, "EVIDENCE_APPENDED", record.evidence_id,
                    {"record_digest": record_digest, "receipt_digest": receipt_digest}, created_at)
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def revoke_evidence(self, evidence_id: str, *, receipt: EvidenceRevocationReceipt) -> bool:
        if (not isinstance(receipt, EvidenceRevocationReceipt) or receipt.evidence_id != evidence_id
            or self.revocation_verifier is None
            or not self.revocation_verifier.verify(receipt, now=datetime.now(timezone.utc))
            or not all(isinstance(x, str) and x.strip() for x in
                (receipt.reason_code, receipt.revoker_ref))):
            raise ValueError("EVIDENCE_REVOCATION_RECEIPT_INVALID")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_EVIDENCE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        receipt_value = asdict(receipt)
        receipt_json = _canonical(receipt_value)
        revocation_digest = digest(receipt_value)
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT 1 FROM lcse_evidence_record WHERE tenant_id=%s AND evidence_id=%s",
                    (tenant_id, evidence_id),
                )
                if cursor.fetchone() is None:
                    raise KeyError("EVIDENCE_NOT_FOUND")
                cursor.execute(
                    "INSERT INTO lcse_evidence_revocation(tenant_id,evidence_id,reason_code,revoker_ref,revoked_at,receipt_json,revocation_digest) "
                    "VALUES(%s,%s,%s,%s,%s,%s::jsonb,%s) ON CONFLICT(tenant_id,evidence_id) DO NOTHING RETURNING evidence_id",
                    (tenant_id, evidence_id, receipt.reason_code, receipt.revoker_ref,
                     receipt.revoked_at, receipt_json, revocation_digest),
                )
                inserted = cursor.fetchone()
                if inserted is None:
                    cursor.execute(
                        "SELECT revocation_digest FROM lcse_evidence_revocation "
                        "WHERE tenant_id=%s AND evidence_id=%s", (tenant_id, evidence_id),
                    )
                    old = self._row_dict(cursor, cursor.fetchone())
                    if old["revocation_digest"] != revocation_digest:
                        raise ValueError("EVIDENCE_REVOCATION_IMMUTABLE_CONFLICT")
                    connection.rollback()
                    return False
                self._append_event(cursor, tenant_id, "EVIDENCE_REVOKED", evidence_id,
                    {"revocation_digest": revocation_digest}, receipt.revoked_at)
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def snapshot(self, *, now: datetime | None = None) -> EvidenceStoreSnapshot:
        instant = now or datetime.now(timezone.utc)
        if not isinstance(instant, datetime) or instant.tzinfo is None:
            raise ValueError("POSTGRES_EVIDENCE_SNAPSHOT_NOW_INVALID")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_EVIDENCE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute("SELECT record_json FROM lcse_evidence_claim WHERE tenant_id=%s ORDER BY claim_id",
                    (tenant_id,))
                claim_rows = cursor.fetchall()
                claims = tuple(
                    _claim_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["record_json"])))
                    for row in claim_rows
                )
                cursor.execute("SELECT evidence_id,record_json FROM lcse_evidence_record WHERE tenant_id=%s ORDER BY evidence_id",
                    (tenant_id,))
                evidence_rows = cursor.fetchall()
                records = tuple(
                    _record_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["record_json"])))
                    for row in evidence_rows
                )
                cursor.execute("SELECT receipt_json FROM lcse_evidence_verification_receipt WHERE tenant_id=%s ORDER BY evidence_id",
                    (tenant_id,))
                receipt_rows = cursor.fetchall()
                receipts = tuple(
                    _receipt_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["receipt_json"])))
                    for row in receipt_rows
                )
                cursor.execute(
                    "SELECT evidence_id,receipt_json FROM lcse_evidence_revocation "
                    "WHERE tenant_id=%s ORDER BY evidence_id", (tenant_id,),
                )
                revocation_rows = cursor.fetchall()
                revocation_receipts = tuple(
                    _revocation_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["receipt_json"])))
                    for row in revocation_rows
                )
                revoked = {self._row_dict(cursor, row)["evidence_id"] for row in revocation_rows}
                records = tuple(
                    replace(record, verification=EvidenceVerification.REVOKED)
                    if record.evidence_id in revoked else record for record in records
                )
                body = {
                    "claims": [asdict(item) for item in claims],
                    "records": [asdict(item) for item in records],
                    "verification_receipts": [asdict(item) for item in receipts],
                }
                if revocation_receipts:
                    body["revocation_receipts"] = [asdict(item) for item in revocation_receipts]
                body["tenant_ref"] = tenant_id
                snapshot_digest = digest(body)
                created_at = instant.isoformat()
            connection.commit()
            return EvidenceStoreSnapshot(
                claims, records, receipts, snapshot_digest, created_at, tenant_id,
                revocation_receipts,
            )
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def snapshot_for_scope(
        self, claim_id: str, scope_id: str, *, now: datetime | None = None,
    ) -> EvidenceStoreSnapshot:
        """Return a verified, tenant-scoped claim/scope slice without materializing all tenant evidence."""
        instant = now or datetime.now(timezone.utc)
        if not isinstance(instant, datetime) or instant.tzinfo is None:
            raise ValueError("POSTGRES_EVIDENCE_SNAPSHOT_NOW_INVALID")
        if (
            not isinstance(claim_id, str) or not claim_id.startswith("claim:")
            or not isinstance(scope_id, str) or not scope_id.strip() or len(scope_id) > 256
        ):
            raise ValueError("POSTGRES_EVIDENCE_SCOPE_SNAPSHOT_ARGUMENT_INVALID")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_EVIDENCE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT record_json FROM lcse_evidence_claim "
                    "WHERE tenant_id=%s AND claim_id=%s ORDER BY claim_id",
                    (tenant_id, claim_id),
                )
                claims = tuple(
                    _claim_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["record_json"])))
                    for row in cursor.fetchall()
                )
                cursor.execute(
                    "SELECT evidence_id,record_json FROM lcse_evidence_record "
                    "WHERE tenant_id=%s AND claim_id=%s AND scope_id=%s ORDER BY evidence_id",
                    (tenant_id, claim_id, scope_id),
                )
                evidence_rows = cursor.fetchall()
                records = tuple(
                    _record_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["record_json"])))
                    for row in evidence_rows
                )
                cursor.execute(
                    "SELECT receipt_json FROM lcse_evidence_verification_receipt "
                    "WHERE tenant_id=%s AND evidence_id IN ("
                    "SELECT evidence_id FROM lcse_evidence_record "
                    "WHERE tenant_id=%s AND claim_id=%s AND scope_id=%s) ORDER BY evidence_id",
                    (tenant_id, tenant_id, claim_id, scope_id),
                )
                receipts = tuple(
                    _receipt_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["receipt_json"])))
                    for row in cursor.fetchall()
                )
                cursor.execute(
                    "SELECT evidence_id,receipt_json FROM lcse_evidence_revocation "
                    "WHERE tenant_id=%s AND evidence_id IN ("
                    "SELECT evidence_id FROM lcse_evidence_record "
                    "WHERE tenant_id=%s AND claim_id=%s AND scope_id=%s) ORDER BY evidence_id",
                    (tenant_id, tenant_id, claim_id, scope_id),
                )
                revocation_rows = cursor.fetchall()
                revocation_receipts = tuple(
                    _revocation_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["receipt_json"])))
                    for row in revocation_rows
                )
                revoked = {self._row_dict(cursor, row)["evidence_id"] for row in revocation_rows}
                records = tuple(
                    replace(record, verification=EvidenceVerification.REVOKED)
                    if record.evidence_id in revoked else record for record in records
                )
                body = {
                    "claims": [asdict(item) for item in claims],
                    "records": [asdict(item) for item in records],
                    "verification_receipts": [asdict(item) for item in receipts],
                }
                if revocation_receipts:
                    body["revocation_receipts"] = [asdict(item) for item in revocation_receipts]
                body["tenant_ref"] = tenant_id
                snapshot_digest = digest(body)
                created_at = instant.isoformat()
            connection.commit()
            return EvidenceStoreSnapshot(
                claims, records, receipts, snapshot_digest, created_at, tenant_id,
                revocation_receipts,
            )
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def snapshot_for_claims(
        self, claim_ids: tuple[str, ...], scope_id: str, *,
        now: datetime | None = None,
    ) -> EvidenceStoreSnapshot:
        """Return an immutable evidence slice for an explicit multi-claim scope."""
        instant = now or datetime.now(timezone.utc)
        if not isinstance(instant, datetime) or instant.tzinfo is None:
            raise ValueError("POSTGRES_EVIDENCE_SNAPSHOT_NOW_INVALID")
        if (
            not isinstance(claim_ids, tuple) or not claim_ids
            or claim_ids != tuple(sorted(set(claim_ids)))
            or len(claim_ids) > 1024
            or any(not isinstance(ref, str) or not ref.startswith("claim:") for ref in claim_ids)
            or not isinstance(scope_id, str) or not scope_id.strip() or len(scope_id) > 256
        ):
            raise ValueError("POSTGRES_EVIDENCE_MULTI_CLAIM_SNAPSHOT_ARGUMENT_INVALID")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_EVIDENCE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        placeholders = ",".join(["%s"] * len(claim_ids))
        claim_params = (tenant_id, *claim_ids)
        scope_params = (tenant_id, *claim_ids, scope_id)
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT record_json FROM lcse_evidence_claim "
                    f"WHERE tenant_id=%s AND claim_id IN ({placeholders}) ORDER BY claim_id",
                    claim_params,
                )
                claims = tuple(
                    _claim_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["record_json"])))
                    for row in cursor.fetchall()
                )
                if (
                    {claim.claim_id for claim in claims} != set(claim_ids)
                    or any(claim.scope_id != scope_id for claim in claims)
                ):
                    raise ValueError("POSTGRES_EVIDENCE_MULTI_CLAIM_SCOPE_MISMATCH")
                cursor.execute(
                    "SELECT evidence_id,record_json FROM lcse_evidence_record "
                    f"WHERE tenant_id=%s AND claim_id IN ({placeholders}) AND scope_id=%s "
                    "ORDER BY evidence_id",
                    scope_params,
                )
                records = tuple(
                    _record_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["record_json"])))
                    for row in cursor.fetchall()
                )
                cursor.execute(
                    "SELECT receipt_json FROM lcse_evidence_verification_receipt "
                    "WHERE tenant_id=%s AND evidence_id IN ("
                    "SELECT evidence_id FROM lcse_evidence_record "
                    f"WHERE tenant_id=%s AND claim_id IN ({placeholders}) AND scope_id=%s"
                    ") ORDER BY evidence_id",
                    (tenant_id, tenant_id, *claim_ids, scope_id),
                )
                receipts = tuple(
                    _receipt_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["receipt_json"])))
                    for row in cursor.fetchall()
                )
                cursor.execute(
                    "SELECT evidence_id,receipt_json FROM lcse_evidence_revocation "
                    "WHERE tenant_id=%s AND evidence_id IN ("
                    "SELECT evidence_id FROM lcse_evidence_record "
                    f"WHERE tenant_id=%s AND claim_id IN ({placeholders}) AND scope_id=%s) "
                    "ORDER BY evidence_id",
                    (tenant_id, tenant_id, *claim_ids, scope_id),
                )
                revocation_rows = cursor.fetchall()
                revocation_receipts = tuple(
                    _revocation_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["receipt_json"])))
                    for row in revocation_rows
                )
                revoked = {self._row_dict(cursor, row)["evidence_id"] for row in revocation_rows}
                records = tuple(
                    replace(record, verification=EvidenceVerification.REVOKED)
                    if record.evidence_id in revoked else record for record in records
                )
                body = {
                    "claims": [asdict(item) for item in claims],
                    "records": [asdict(item) for item in records],
                    "verification_receipts": [asdict(item) for item in receipts],
                }
                if revocation_receipts:
                    body["revocation_receipts"] = [asdict(item) for item in revocation_receipts]
                body["tenant_ref"] = tenant_id
                snapshot_digest = digest(body)
                created_at = instant.isoformat()
            connection.commit()
            return EvidenceStoreSnapshot(
                claims, records, receipts, snapshot_digest, created_at, tenant_id,
                revocation_receipts,
            )
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def graph(self) -> EvidenceGraph:
        snapshot = self.snapshot()
        return EvidenceGraph(
            snapshot.claims, snapshot.records,
            verification_receipts=snapshot.verification_receipts,
            revocation_receipts=snapshot.revocation_receipts,
            verifier=self.verifier,
            revocation_verifier=self.revocation_verifier,
            source_snapshot_digest=snapshot.snapshot_digest,
            source_tenant_ref=snapshot.tenant_ref,
        )

    def verify_integrity(self) -> bool:
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute("SELECT claim_id,scope_id,record_json,record_digest FROM lcse_evidence_claim WHERE tenant_id=%s ORDER BY claim_id",
                    (tenant_id,))
                claims = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    value = self._json_object(row["record_json"])
                    claim = _claim_from_json(_canonical(value))
                    if (_canonical(asdict(claim)) != _canonical(value)
                        or digest(asdict(claim)) != row["record_digest"]
                        or claim.claim_id != row["claim_id"] or claim.scope_id != row["scope_id"]):
                        return False
                    claims[row["claim_id"]] = row["record_digest"]

                cursor.execute("SELECT evidence_id,claim_id,scope_id,record_json,record_digest FROM lcse_evidence_record WHERE tenant_id=%s ORDER BY evidence_id",
                    (tenant_id,))
                evidence = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    value = self._json_object(row["record_json"])
                    record = _record_from_json(_canonical(value))
                    if (_canonical(asdict(record)) != _canonical(value)
                        or digest(asdict(record)) != row["record_digest"]
                        or record.evidence_id != row["evidence_id"]
                        or record.claim_id != row["claim_id"] or record.scope_id != row["scope_id"]
                        or row["claim_id"] not in claims):
                        return False
                    evidence[row["evidence_id"]] = row["record_digest"]

                cursor.execute("SELECT evidence_id,receipt_json,receipt_digest FROM lcse_evidence_verification_receipt WHERE tenant_id=%s ORDER BY evidence_id",
                    (tenant_id,))
                receipts = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    value = self._json_object(row["receipt_json"])
                    receipt = _receipt_from_json(_canonical(value))
                    if (_canonical(asdict(receipt)) != _canonical(value)
                        or digest(asdict(receipt)) != row["receipt_digest"]
                        or receipt.evidence_id != row["evidence_id"]
                        or row["evidence_id"] not in evidence):
                        return False
                    receipts[row["evidence_id"]] = row["receipt_digest"]

                cursor.execute("SELECT evidence_id,reason_code,revoker_ref,revoked_at,receipt_json,revocation_digest FROM lcse_evidence_revocation WHERE tenant_id=%s ORDER BY evidence_id",
                    (tenant_id,))
                revocations = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    value = self._json_object(row["receipt_json"])
                    receipt = EvidenceRevocationReceipt(**value)
                    if (_canonical(asdict(receipt)) != _canonical(value)
                        or digest(asdict(receipt)) != row["revocation_digest"]
                        or receipt.evidence_id != row["evidence_id"]
                        or receipt.reason_code != row["reason_code"]
                        or receipt.revoker_ref != row["revoker_ref"]
                        or receipt.revoked_at != row["revoked_at"]
                        or self.revocation_verifier is None
                        or not self.revocation_verifier.verify(receipt, now=datetime.now(timezone.utc))):
                        return False
                    revocations[row["evidence_id"]] = row["revocation_digest"]

                cursor.execute("SELECT sequence,action,entity_id,previous_hash,event_hash,payload_json,occurred_at FROM lcse_evidence_event WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,))
                events = cursor.fetchall()
                previous_hash = ""
                seen_claims, seen_evidence, seen_revocations = set(), set(), set()
                for expected, raw in enumerate(events, start=1):
                    row = self._row_dict(cursor, raw)
                    payload = self._json_object(row["payload_json"])
                    if row["sequence"] != expected or row["previous_hash"] != previous_hash:
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": row["sequence"],
                        "action": row["action"], "entity_id": row["entity_id"],
                        "previous_hash": row["previous_hash"], "payload": payload,
                        "occurred_at": row["occurred_at"],
                    }
                    if digest(body) != row["event_hash"]:
                        return False
                    action, entity_id = row["action"], row["entity_id"]
                    if action == "CLAIM_REGISTERED":
                        if entity_id in seen_claims or claims.get(entity_id) != payload.get("record_digest"):
                            return False
                        seen_claims.add(entity_id)
                    elif action == "EVIDENCE_APPENDED":
                        if entity_id in seen_evidence or evidence.get(entity_id) != payload.get("record_digest"):
                            return False
                        if receipts.get(entity_id, "") != payload.get("receipt_digest", ""):
                            return False
                        seen_evidence.add(entity_id)
                    elif action == "EVIDENCE_REVOKED":
                        if entity_id in seen_revocations or revocations.get(entity_id) != payload.get("revocation_digest"):
                            return False
                        seen_revocations.add(entity_id)
                    else:
                        return False
                    previous_hash = row["event_hash"]

                cursor.execute("SELECT last_sequence,last_hash FROM lcse_evidence_event_head WHERE tenant_id=%s",
                    (tenant_id,))
                head_raw = cursor.fetchone()
                if head_raw is None:
                    if events:
                        return False
                    last_sequence, last_hash = 0, ""
                else:
                    head = self._row_dict(cursor, head_raw)
                    last_sequence, last_hash = head["last_sequence"], head["last_hash"]
                if (last_sequence != len(events) or last_hash != previous_hash
                    or seen_claims != set(claims) or seen_evidence != set(evidence)
                    or seen_revocations != set(revocations)):
                    return False
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            return False
        finally:
            connection.close()
