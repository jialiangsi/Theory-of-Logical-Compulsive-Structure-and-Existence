"""Tenant-isolated immutable PostgreSQL store for P_id identity records."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .postgres_schema import verify_tenant_rls_schema
from .ps_identity import PSIdentityReceiptV2, PSIdentityRecord


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def _aware_text(value: datetime | None) -> str:
    value = value or datetime.now(timezone.utc)
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("POSTGRES_P_ID_NOW_MUST_BE_TIMEZONE_AWARE")
    return value.astimezone(timezone.utc).isoformat()


class PostgresPSIdentityRecordStore:
    """Append-only, content-addressed P_id records with tenant RLS and hash-chain audit."""

    def __init__(
        self, connection_factory: Callable[[], Any] | None = None, *,
        dsn: str | None = None, tenant_context: Callable[[], str],
        verify_on_startup: bool = True, max_record_bytes: int = 34 * 1024 * 1024,
    ):
        if connection_factory is not None and dsn is not None:
            raise ValueError("POSTGRES_P_ID_CONNECTION_CONFIGURATION_AMBIGUOUS")
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_P_ID_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        elif not callable(connection_factory):
            raise ValueError("POSTGRES_P_ID_CONNECTION_FACTORY_INVALID")
        if not callable(tenant_context):
            raise ValueError("POSTGRES_P_ID_TENANT_CONTEXT_REQUIRED")
        if type(verify_on_startup) is not bool:
            raise ValueError("POSTGRES_P_ID_STARTUP_AUDIT_FLAG_INVALID")
        if type(max_record_bytes) is not int or not 1024 <= max_record_bytes <= 34 * 1024 * 1024:
            raise ValueError("POSTGRES_P_ID_RECORD_SIZE_LIMIT_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.max_record_bytes = max_record_bytes
        if not self.verify_schema():
            raise RuntimeError("POSTGRES_P_ID_SCHEMA_NOT_READY")
        if verify_on_startup and not self.verify_integrity():
            raise RuntimeError("POSTGRES_P_ID_INTEGRITY_CHECK_FAILED")

    def _connect(self):
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        return connection

    def _tenant_id(self) -> str:
        value = self.tenant_context()
        if (not isinstance(value, str) or not value or value != value.strip()
            or len(value) > 256 or "\x00" in value):
            raise ValueError("POSTGRES_P_ID_TENANT_CONTEXT_INVALID")
        return value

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
        if not isinstance(parsed, Mapping):
            raise ValueError("POSTGRES_P_ID_JSON_INVALID")
        return dict(parsed)

    @classmethod
    def _record_from_payload(cls, value: Any) -> PSIdentityRecord:
        payload = cls._json_object(value)
        receipt_payload = cls._json_object(payload.get("receipt"))
        receipt = PSIdentityReceiptV2(**receipt_payload)
        certificate = cls._json_object(payload.get("certificate_payload"))
        return PSIdentityRecord(
            tenant_ref=payload["tenant_ref"], receipt=receipt,
            certificate_payload=certificate,
            projection_digest=payload["projection_digest"],
            created_at=payload["created_at"],
        )

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_ps_identity_record": "lcse_ps_identity_record_tenant_policy",
            "lcse_ps_identity_event_head": "lcse_ps_identity_event_head_tenant_policy",
            "lcse_ps_identity_event": "lcse_ps_identity_event_tenant_policy",
        })

    def _append_event(self, cursor, *, tenant_id: str, record: PSIdentityRecord,
                      record_digest: str, occurred_at: str) -> None:
        cursor.execute(
            "INSERT INTO lcse_ps_identity_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_ps_identity_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        payload = {
            "receipt_ref": record.receipt.receipt_ref,
            "record_digest": record_digest,
            "scope_digest": record.receipt.scope_digest,
            "target_structure_ref": record.receipt.target_structure_ref,
            "certificate_digest": record.receipt.certificate_digest,
            "projection_digest": record.projection_digest,
        }
        body = {
            "tenant_id": tenant_id, "sequence": sequence,
            "receipt_ref": record.receipt.receipt_ref,
            "action": "P_ID_IDENTITY_RECORD_STORED",
            "previous_hash": previous_hash, "payload": payload,
            "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_ps_identity_event "
            "(tenant_id,sequence,receipt_ref,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,'P_ID_IDENTITY_RECORD_STORED',%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, record.receipt.receipt_ref, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_ps_identity_event_head SET last_sequence=%s,last_hash=%s "
            "WHERE tenant_id=%s", (sequence, event_hash, tenant_id),
        )

    def put(self, record: PSIdentityRecord, *, now: datetime | None = None) -> PSIdentityRecord:
        if not isinstance(record, PSIdentityRecord) or record.validate():
            raise ValueError("POSTGRES_P_ID_RECORD_INVALID")
        tenant_id = self._tenant_id()
        if record.tenant_ref != tenant_id or record.receipt.tenant_ref != tenant_id:
            raise ValueError("POSTGRES_P_ID_TENANT_BINDING_MISMATCH")
        payload = asdict(record)
        canonical = _canonical(payload)
        if len(canonical.encode("utf-8")) > self.max_record_bytes:
            raise ValueError("POSTGRES_P_ID_RECORD_TOO_LARGE")
        record_digest = digest(payload)
        occurred_at = _aware_text(now)
        receipt_ref = record.receipt.receipt_ref
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                    (tenant_id + ":p-id-record:" + receipt_ref,),
                )
                cursor.execute(
                    "INSERT INTO lcse_ps_identity_record "
                    "(tenant_id,receipt_ref,scope_digest,target_structure_ref,certificate_digest,"
                    "record_digest,record_json,created_at) "
                    "VALUES(%s,%s,%s,%s,%s,%s,%s::jsonb,%s) ON CONFLICT DO NOTHING",
                    (tenant_id, receipt_ref, record.receipt.scope_digest,
                     record.receipt.target_structure_ref, record.receipt.certificate_digest,
                     record_digest, canonical, occurred_at),
                )
                inserted = cursor.rowcount == 1
                if inserted:
                    self._append_event(
                        cursor, tenant_id=tenant_id, record=record,
                        record_digest=record_digest, occurred_at=occurred_at,
                    )
                cursor.execute(
                    "SELECT scope_digest,target_structure_ref,certificate_digest,record_digest,record_json "
                    "FROM lcse_ps_identity_record WHERE tenant_id=%s AND receipt_ref=%s",
                    (tenant_id, receipt_ref),
                )
                row = cursor.fetchone()
                if row is None:
                    raise RuntimeError("POSTGRES_P_ID_WRITE_READBACK_MISSING")
                stored = self._row_dict(cursor, row)
                stored_payload = self._json_object(stored["record_json"])
                if len(_canonical(stored_payload).encode("utf-8")) > self.max_record_bytes:
                    raise ValueError("POSTGRES_P_ID_READBACK_TOO_LARGE")
                if (
                    stored["scope_digest"] != record.receipt.scope_digest
                    or stored["target_structure_ref"] != record.receipt.target_structure_ref
                    or stored["certificate_digest"] != record.receipt.certificate_digest
                    or stored["record_digest"] != record_digest
                    or _canonical(stored_payload) != canonical
                ):
                    raise ValueError("POSTGRES_P_ID_IMMUTABLE_CONFLICT")
            connection.commit()
            return record
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get(self, receipt_ref: str) -> PSIdentityRecord | None:
        if not (isinstance(receipt_ref, str) and receipt_ref.startswith("p-id-receipt-sha256:")
                and len(receipt_ref) == len("p-id-receipt-sha256:") + 64
                and all(ch in "0123456789abcdef" for ch in receipt_ref.split(":")[-1])):
            raise ValueError("POSTGRES_P_ID_RECEIPT_REF_INVALID")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT scope_digest,target_structure_ref,certificate_digest,record_digest,record_json "
                    "FROM lcse_ps_identity_record WHERE tenant_id=%s AND receipt_ref=%s",
                    (tenant_id, receipt_ref),
                )
                row = cursor.fetchone()
                if row is None:
                    connection.commit()
                    return None
                stored = self._row_dict(cursor, row)
                payload = self._json_object(stored["record_json"])
                if len(_canonical(payload).encode("utf-8")) > self.max_record_bytes:
                    raise ValueError("POSTGRES_P_ID_READBACK_TOO_LARGE")
                record = self._record_from_payload(payload)
                if (
                    record.validate() or record.tenant_ref != tenant_id
                    or record.receipt.receipt_ref != receipt_ref
                    or record.receipt.scope_digest != stored["scope_digest"]
                    or record.receipt.target_structure_ref != stored["target_structure_ref"]
                    or record.receipt.certificate_digest != stored["certificate_digest"]
                    or digest(payload) != stored["record_digest"]
                ):
                    raise ValueError("POSTGRES_P_ID_READBACK_BINDING_MISMATCH")
            connection.commit()
            return record
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def verify_integrity(self) -> bool:
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT receipt_ref,scope_digest,target_structure_ref,certificate_digest,record_digest,record_json "
                    "FROM lcse_ps_identity_record WHERE tenant_id=%s ORDER BY receipt_ref",
                    (tenant_id,),
                )
                records: dict[str, PSIdentityRecord] = {}
                record_digests: dict[str, str] = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    payload = self._json_object(row["record_json"])
                    if len(_canonical(payload).encode("utf-8")) > self.max_record_bytes:
                        return False
                    record = self._record_from_payload(payload)
                    if (
                        record.validate() or record.tenant_ref != tenant_id
                        or record.receipt.receipt_ref != row["receipt_ref"]
                        or record.receipt.scope_digest != row["scope_digest"]
                        or record.receipt.target_structure_ref != row["target_structure_ref"]
                        or record.receipt.certificate_digest != row["certificate_digest"]
                        or digest(payload) != row["record_digest"]
                    ):
                        return False
                    records[row["receipt_ref"]] = record
                    record_digests[row["receipt_ref"]] = row["record_digest"]
                cursor.execute(
                    "SELECT sequence,receipt_ref,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_ps_identity_event WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,),
                )
                events = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_ps_identity_event_head WHERE tenant_id=%s",
                    (tenant_id,),
                )
                head = cursor.fetchone()
                previous_hash = ""
                seen: set[str] = set()
                for sequence, event in enumerate(events, start=1):
                    receipt_ref = event["receipt_ref"]
                    record = records.get(receipt_ref)
                    payload = self._json_object(event["payload_json"])
                    if (
                        event["sequence"] != sequence
                        or event["previous_hash"] != previous_hash
                        or event["action"] != "P_ID_IDENTITY_RECORD_STORED"
                        or record is None or receipt_ref in seen
                    ):
                        return False
                    expected_payload = {
                        "receipt_ref": receipt_ref,
                        "record_digest": record_digests[receipt_ref],
                        "scope_digest": record.receipt.scope_digest,
                        "target_structure_ref": record.receipt.target_structure_ref,
                        "certificate_digest": record.receipt.certificate_digest,
                        "projection_digest": record.projection_digest,
                    }
                    body = {
                        "tenant_id": tenant_id, "sequence": sequence,
                        "receipt_ref": receipt_ref, "action": event["action"],
                        "previous_hash": event["previous_hash"],
                        "payload": payload, "occurred_at": event["occurred_at"],
                    }
                    event_hash = digest(body)
                    if payload != expected_payload or event_hash != event["event_hash"]:
                        return False
                    seen.add(receipt_ref)
                    previous_hash = event_hash
                if set(records) != seen:
                    return False
                if events:
                    if head is None:
                        return False
                    head_row = self._row_dict(cursor, head)
                    if (head_row["last_sequence"] != len(events)
                        or head_row["last_hash"] != previous_hash):
                        return False
                elif head is not None:
                    head_row = self._row_dict(cursor, head)
                    if head_row["last_sequence"] != 0 or head_row["last_hash"] != "":
                        return False
                connection.commit()
                return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
