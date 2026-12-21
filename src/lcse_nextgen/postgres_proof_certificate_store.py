"""Tenant-isolated immutable PostgreSQL proof certificate artifact store."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .postgres_schema import verify_tenant_rls_schema
from .proof_certificate import ProofCertificate, proof_certificate_from_payload
from .proof_certificate_v2 import ProofCertificateV2

Certificate = ProofCertificate | ProofCertificateV2


def _canonical(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    )


def _aware_text(value: datetime | None) -> str:
    value = value or datetime.now(timezone.utc)
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("PROOF_CERTIFICATE_NOW_MUST_BE_TIMEZONE_AWARE")
    return value.astimezone(timezone.utc).isoformat()


class PostgresProofCertificateStore:
    """Append-only content-addressed store; tenant comes only from server context."""

    def __init__(
        self,
        connection_factory: Callable[[], Any] | None = None,
        *,
        dsn: str | None = None,
        tenant_context: Callable[[], str],
        verify_on_startup: bool = True,
        max_certificate_bytes: int = 16 * 1024 * 1024,
    ):
        if connection_factory is not None and dsn is not None:
            raise ValueError("POSTGRES_PROOF_CERTIFICATE_CONNECTION_CONFIGURATION_AMBIGUOUS")
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_PROOF_CERTIFICATE_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        elif not callable(connection_factory):
            raise ValueError("POSTGRES_PROOF_CERTIFICATE_CONNECTION_FACTORY_INVALID")
        if not callable(tenant_context):
            raise ValueError("POSTGRES_PROOF_CERTIFICATE_TENANT_CONTEXT_REQUIRED")
        if type(max_certificate_bytes) is not int or not 1024 <= max_certificate_bytes <= 16 * 1024 * 1024:
            raise ValueError("POSTGRES_PROOF_CERTIFICATE_SIZE_LIMIT_INVALID")
        if type(verify_on_startup) is not bool:
            raise ValueError("POSTGRES_PROOF_CERTIFICATE_STARTUP_AUDIT_FLAG_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.max_certificate_bytes = max_certificate_bytes
        if not self.verify_schema():
            raise RuntimeError("POSTGRES_PROOF_CERTIFICATE_SCHEMA_NOT_READY")
        if verify_on_startup and not self.verify_integrity():
            raise RuntimeError("POSTGRES_PROOF_CERTIFICATE_INTEGRITY_CHECK_FAILED")

    def _connect(self):
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        return connection

    def _tenant_id(self) -> str:
        tenant_id = self.tenant_context()
        if not isinstance(tenant_id, str) or not tenant_id.strip() or "\x00" in tenant_id:
            raise ValueError("POSTGRES_PROOF_CERTIFICATE_TENANT_CONTEXT_INVALID")
        return tenant_id

    @staticmethod
    def _set_tenant(cursor, tenant_id: str) -> None:
        cursor.execute("SELECT set_config('lcse.tenant_id', %s, true)", (tenant_id,))

    @staticmethod
    def _row_dict(cursor, row) -> dict[str, Any]:
        if isinstance(row, Mapping):
            return dict(row)
        return {column.name: value for column, value in zip(cursor.description, row)}

    @staticmethod
    def _json_object(value: Any) -> dict[str, Any]:
        if isinstance(value, str):
            value = json.loads(value)
        if not isinstance(value, Mapping):
            raise ValueError("POSTGRES_PROOF_CERTIFICATE_JSON_INVALID")
        return dict(value)

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_proof_certificate": "lcse_proof_certificate_tenant_policy",
            "lcse_proof_certificate_event_head": "lcse_proof_certificate_event_head_tenant_policy",
            "lcse_proof_certificate_event": "lcse_proof_certificate_event_tenant_policy",
        })

    def _append_event(self, cursor, *, tenant_id: str, certificate: Certificate, occurred_at: str) -> None:
        cursor.execute(
            "INSERT INTO lcse_proof_certificate_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_proof_certificate_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        payload = {
            "certificate_digest": certificate.certificate_digest,
            "certificate_ref": certificate.certificate_ref,
            "proof_ref": certificate.proof_ref,
            "scope_digest": certificate.scope_digest,
            "rule_protocol_digest": certificate.rule_protocol_digest,
            "schema_version": certificate.schema_version,
        }
        body = {
            "tenant_id": tenant_id, "sequence": sequence,
            "certificate_digest": certificate.certificate_digest,
            "action": "CERTIFICATE_STORED", "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_proof_certificate_event "
            "(tenant_id,sequence,certificate_digest,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,'CERTIFICATE_STORED',%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, certificate.certificate_digest, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_proof_certificate_event_head SET last_sequence=%s,last_hash=%s "
            "WHERE tenant_id=%s", (sequence, event_hash, tenant_id),
        )

    def put(self, certificate: Certificate, *, now: datetime | None = None) -> Certificate:
        if not isinstance(certificate, (ProofCertificate, ProofCertificateV2)):
            raise ValueError("PROOF_CERTIFICATE_TYPE_INVALID")
        payload = certificate.to_payload()
        canonical = _canonical(payload)
        if len(canonical.encode("utf-8")) > self.max_certificate_bytes:
            raise ValueError("PROOF_CERTIFICATE_PAYLOAD_TOO_LARGE")
        occurred_at = _aware_text(now)
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "INSERT INTO lcse_proof_certificate "
                    "(tenant_id,certificate_digest,certificate_ref,proof_ref,scope_digest,rule_protocol_digest,schema_version,certificate_json,created_at) "
                    "VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s) "
                    "ON CONFLICT DO NOTHING",
                    (
                        tenant_id, certificate.certificate_digest, certificate.certificate_ref,
                        certificate.proof_ref, certificate.scope_digest, certificate.rule_protocol_digest,
                        certificate.schema_version, canonical, occurred_at,
                    ),
                )
                inserted = cursor.rowcount == 1
                if inserted:
                    self._append_event(
                        cursor, tenant_id=tenant_id, certificate=certificate,
                        occurred_at=occurred_at,
                    )
                cursor.execute(
                    "SELECT certificate_ref,proof_ref,scope_digest,rule_protocol_digest,schema_version,certificate_json "
                    "FROM lcse_proof_certificate WHERE tenant_id=%s AND certificate_digest=%s",
                    (tenant_id, certificate.certificate_digest),
                )
                row = cursor.fetchone()
                if row is None:
                    raise RuntimeError("POSTGRES_PROOF_CERTIFICATE_WRITE_READBACK_MISSING")
                stored = self._row_dict(cursor, row)
                stored_payload = self._json_object(stored["certificate_json"])
                if len(_canonical(stored_payload).encode("utf-8")) > self.max_certificate_bytes:
                    raise ValueError("POSTGRES_PROOF_CERTIFICATE_READBACK_TOO_LARGE")
                if (
                    stored["certificate_ref"] != certificate.certificate_ref
                    or stored["proof_ref"] != certificate.proof_ref
                    or stored["scope_digest"] != certificate.scope_digest
                    or stored["rule_protocol_digest"] != certificate.rule_protocol_digest
                    or stored["schema_version"] != certificate.schema_version
                    or _canonical(stored_payload) != canonical
                ):
                    raise ValueError("POSTGRES_PROOF_CERTIFICATE_IMMUTABLE_CONFLICT")
            connection.commit()
            return certificate
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get(self, certificate_digest: str) -> ProofCertificate | None:
        if (
            not isinstance(certificate_digest, str) or len(certificate_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in certificate_digest)
        ):
            raise ValueError("PROOF_CERTIFICATE_DIGEST_INVALID")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT certificate_ref,proof_ref,scope_digest,rule_protocol_digest,schema_version,certificate_json "
                    "FROM lcse_proof_certificate WHERE tenant_id=%s AND certificate_digest=%s",
                    (tenant_id, certificate_digest),
                )
                row = cursor.fetchone()
                if row is None:
                    connection.commit()
                    return None
                stored = self._row_dict(cursor, row)
                payload = self._json_object(stored["certificate_json"])
                if len(_canonical(payload).encode("utf-8")) > self.max_certificate_bytes:
                    raise ValueError("POSTGRES_PROOF_CERTIFICATE_READBACK_TOO_LARGE")
                certificate = proof_certificate_from_payload(payload)
                if (
                    certificate.certificate_digest != certificate_digest
                    or certificate.certificate_ref != stored["certificate_ref"]
                    or certificate.proof_ref != stored["proof_ref"]
                    or certificate.scope_digest != stored["scope_digest"]
                    or certificate.rule_protocol_digest != stored["rule_protocol_digest"]
                    or certificate.schema_version != stored["schema_version"]
                ):
                    raise ValueError("POSTGRES_PROOF_CERTIFICATE_READBACK_BINDING_MISMATCH")
            connection.commit()
            return certificate
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def verify_integrity(self) -> bool:
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                tenant_id = self._tenant_id()
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT certificate_digest,certificate_ref,proof_ref,scope_digest,rule_protocol_digest,schema_version,certificate_json "
                    "FROM lcse_proof_certificate WHERE tenant_id=%s ORDER BY certificate_digest",
                    (tenant_id,),
                )
                cert_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                certificates = {}
                for row in cert_rows:
                    payload = self._json_object(row["certificate_json"])
                    if len(_canonical(payload).encode("utf-8")) > self.max_certificate_bytes:
                        return False
                    certificate = proof_certificate_from_payload(payload)
                    if (
                        certificate.certificate_digest != row["certificate_digest"]
                        or certificate.certificate_ref != row["certificate_ref"]
                        or certificate.proof_ref != row["proof_ref"]
                        or certificate.scope_digest != row["scope_digest"]
                        or certificate.rule_protocol_digest != row["rule_protocol_digest"]
                        or certificate.schema_version != row["schema_version"]
                    ):
                        return False
                    certificates[certificate.certificate_digest] = certificate
                cursor.execute(
                    "SELECT sequence,certificate_digest,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_proof_certificate_event WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,),
                )
                events = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_proof_certificate_event_head WHERE tenant_id=%s",
                    (tenant_id,),
                )
                head = cursor.fetchone()
                previous_hash = ""
                seen = set()
                for sequence, event in enumerate(events, start=1):
                    payload = self._json_object(event["payload_json"])
                    if (
                        event["sequence"] != sequence or event["previous_hash"] != previous_hash
                        or event["action"] != "CERTIFICATE_STORED"
                        or event["certificate_digest"] not in certificates
                        or event["certificate_digest"] in seen
                    ):
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": sequence,
                        "certificate_digest": event["certificate_digest"],
                        "action": event["action"], "previous_hash": event["previous_hash"],
                        "payload": payload, "occurred_at": event["occurred_at"],
                    }
                    event_hash = digest(body)
                    if event_hash != event["event_hash"]:
                        return False
                    certificate = certificates[event["certificate_digest"]]
                    if payload != {
                        "certificate_digest": certificate.certificate_digest,
                        "certificate_ref": certificate.certificate_ref,
                        "proof_ref": certificate.proof_ref,
                        "scope_digest": certificate.scope_digest,
                        "rule_protocol_digest": certificate.rule_protocol_digest,
                        "schema_version": certificate.schema_version,
                    }:
                        return False
                    seen.add(event["certificate_digest"])
                    previous_hash = event_hash
                if set(certificates) != seen:
                    return False
                if events:
                    if head is None or head[0] != len(events) or head[1] != previous_hash:
                        return False
                elif head is not None and (head[0] != 0 or head[1] != ""):
                    return False
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
