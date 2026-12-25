"""Immutable tenant-scoped PostgreSQL store for signed P_id identity contracts."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .postgres_schema import verify_tenant_rls_schema
from .ps_identity_sources import PSIdentityTargetContractV1


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def _aware_text(value: datetime | None) -> str:
    value = value or datetime.now(timezone.utc)
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_NOW_MUST_BE_AWARE")
    return value.astimezone(timezone.utc).isoformat()


@dataclass(frozen=True)
class PSIdentityTargetContractStoreSnapshot:
    contracts: tuple[PSIdentityTargetContractV1, ...]
    snapshot_digest: str
    created_at: str


class PostgresPSIdentityTargetContractStore:
    """Append-only, content-addressed identity contracts; tenant comes from server context."""

    def __init__(
        self, connection_factory: Callable[[], Any] | None = None, *,
        dsn: str | None = None, tenant_context: Callable[[], str],
        verify_on_startup: bool = True, max_contract_bytes: int = 128 * 1024,
    ):
        if connection_factory is not None and dsn is not None:
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_CONNECTION_AMBIGUOUS")
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        elif not callable(connection_factory):
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_CONNECTION_FACTORY_INVALID")
        if not callable(tenant_context):
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_TENANT_CONTEXT_REQUIRED")
        if type(verify_on_startup) is not bool:
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_STARTUP_FLAG_INVALID")
        if type(max_contract_bytes) is not int or not 1024 <= max_contract_bytes <= 128 * 1024:
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_SIZE_LIMIT_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.max_contract_bytes = max_contract_bytes
        if not self.verify_schema():
            raise RuntimeError("POSTGRES_PS_IDENTITY_CONTRACT_SCHEMA_NOT_READY")
        if verify_on_startup and not self.verify_integrity():
            raise RuntimeError("POSTGRES_PS_IDENTITY_CONTRACT_INTEGRITY_FAILED")

    def _connect(self):
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        return connection

    def _tenant_id(self) -> str:
        value = self.tenant_context()
        if (not isinstance(value, str) or not value or value != value.strip()
            or len(value) > 256 or "\x00" in value):
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_TENANT_CONTEXT_INVALID")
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
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_JSON_INVALID")
        return dict(parsed)

    @staticmethod
    def _contract_payload(contract: PSIdentityTargetContractV1) -> dict[str, Any]:
        payload = asdict(contract)
        payload["contract_ref"] = contract.contract_ref
        payload["content_digest"] = contract.content_digest
        return payload

    @classmethod
    def _contract_from_payload(cls, value: Any) -> PSIdentityTargetContractV1:
        payload = cls._json_object(value)
        expected_ref = payload.pop("contract_ref", None)
        expected_digest = payload.pop("content_digest", None)
        payload["target_extension"] = tuple(payload.get("target_extension", ()))
        payload["schema"] = tuple(tuple(item) for item in payload.get("schema", ()))
        payload["constants"] = tuple(
            (item[0], tuple(item[1])) for item in payload.get("constants", ())
        )
        contract = PSIdentityTargetContractV1(**payload)
        if (contract.validate() or contract.contract_ref != expected_ref
            or contract.content_digest != expected_digest):
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_CONTENT_ADDRESS_MISMATCH")
        return contract

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_ps_identity_target_contract": "lcse_ps_identity_target_contract_tenant_policy",
            "lcse_ps_identity_target_contract_event_head": "lcse_ps_identity_target_contract_event_head_tenant_policy",
            "lcse_ps_identity_target_contract_event": "lcse_ps_identity_target_contract_event_tenant_policy",
        })

    def _append_event(
        self, cursor, *, tenant_id: str,
        contract: PSIdentityTargetContractV1, occurred_at: str,
        approval_record: Mapping[str, Any] | None = None,
    ) -> None:
        cursor.execute(
            "INSERT INTO lcse_ps_identity_target_contract_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_ps_identity_target_contract_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        payload = {
            "contract_ref": contract.contract_ref,
            "content_digest": contract.content_digest,
            "issuer_ref": contract.issuer_ref,
        }
        if approval_record is not None:
            payload["approval_record"] = dict(approval_record)
            payload["approval_ref"] = approval_record["approval_ref"]
            payload["approval_digest"] = approval_record["approval_digest"]
        body = {
            "tenant_id": tenant_id, "sequence": sequence,
            "contract_ref": contract.contract_ref, "action": "P_ID_IDENTITY_CONTRACT_STORED",
            "previous_hash": previous_hash, "payload": payload,
            "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_ps_identity_target_contract_event "
            "(tenant_id,sequence,contract_ref,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,'P_ID_IDENTITY_CONTRACT_STORED',%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, contract.contract_ref, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_ps_identity_target_contract_event_head "
            "SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def put(
        self, contract: PSIdentityTargetContractV1, *,
        now: datetime | None = None,
        approval_record: Mapping[str, Any] | None = None,
    ) -> bool:
        if not isinstance(contract, PSIdentityTargetContractV1) or contract.validate():
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_RECORD_INVALID")
        tenant_id = self._tenant_id()
        if contract.tenant_ref != tenant_id:
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_TENANT_BINDING_MISMATCH")
        approval_payload = None
        if approval_record is not None:
            if not isinstance(approval_record, Mapping):
                raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_APPROVAL_RECORD_INVALID")
            approval_payload = dict(approval_record)
            approval_body = {
                key: value for key, value in approval_payload.items()
                if key not in {"approval_ref", "approval_digest", "signature"}
            }
            approval_digest = digest(approval_body)
            if (
                approval_payload.get("approval_digest") != approval_digest
                or approval_payload.get("approval_ref")
                    != "ps-identity-contract-approval-sha256:" + approval_digest
                or not isinstance(approval_payload.get("signature"), str)
                or not approval_payload.get("signature")
            ):
                raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_APPROVAL_CONTENT_ADDRESS_INVALID")
        payload = self._contract_payload(contract)
        canonical = _canonical(payload)
        if len(canonical.encode("utf-8")) > self.max_contract_bytes:
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_PAYLOAD_TOO_LARGE")
        occurred_at = _aware_text(now)
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                    (tenant_id + ":ps-identity-contract:" + contract.contract_ref,),
                )
                cursor.execute(
                    "INSERT INTO lcse_ps_identity_target_contract "
                    "(tenant_id,scope_id,target_structure_ref,contract_ref,content_digest,contract_json,created_at) "
                    "VALUES(%s,%s,%s,%s,%s,%s::jsonb,%s) ON CONFLICT DO NOTHING",
                    (tenant_id, contract.scope_id, contract.target_structure_ref,
                     contract.contract_ref, contract.content_digest, canonical, occurred_at),
                )
                inserted = cursor.rowcount == 1
                if inserted:
                    self._append_event(
                        cursor, tenant_id=tenant_id, contract=contract,
                        occurred_at=occurred_at, approval_record=approval_payload,
                    )
                cursor.execute(
                    "SELECT contract_ref,content_digest,scope_digest,contract_json "
                    "FROM lcse_ps_identity_target_contract "
                    "WHERE tenant_id=%s AND contract_ref=%s",
                    (tenant_id, contract.contract_ref),
                )
                row = cursor.fetchone()
                if row is None:
                    raise RuntimeError("POSTGRES_PS_IDENTITY_CONTRACT_WRITE_READBACK_MISSING")
                stored = self._row_dict(cursor, row)
                stored_payload = self._json_object(stored["contract_json"])
                if (stored["contract_ref"] != contract.contract_ref
                    or stored["content_digest"] != contract.content_digest
                    or stored["scope_digest"] != contract.scope_digest
                    or _canonical(stored_payload) != canonical):
                    raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_IMMUTABLE_CONFLICT")
                if approval_payload is not None:
                    cursor.execute(
                        "SELECT payload_json FROM lcse_ps_identity_target_contract_event "
                        "WHERE tenant_id=%s AND contract_ref=%s",
                        (tenant_id, contract.contract_ref),
                    )
                    event_row = cursor.fetchone()
                    if event_row is None:
                        raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_APPROVAL_AUDIT_MISSING")
                    event_payload = self._json_object(
                        event_row["payload_json"] if isinstance(event_row, Mapping) else event_row[0]
                    )
                    if event_payload.get("approval_record") != approval_payload:
                        raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_APPROVAL_AUDIT_MISMATCH")
            connection.commit()
            return inserted
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get(
        self, tenant_ref: str, scope_id: str, target_ref: str,
        scope_digest: str | None = None, *,
        contract_ref: str | None = None,
        now: datetime | None = None,
    ) -> PSIdentityTargetContractV1 | None:
        tenant_id = self._tenant_id()
        if tenant_ref != tenant_id:
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_TENANT_BINDING_MISMATCH")
        if (
            any(not isinstance(value, str) or not value.strip()
                for value in (scope_id, target_ref))
            or (
                scope_digest is not None
                and (not isinstance(scope_digest, str) or not scope_digest.strip())
            )
            or (
                contract_ref is not None
                and (not isinstance(contract_ref, str) or not contract_ref.strip())
            )
            or (now is not None and (not isinstance(now, datetime) or now.tzinfo is None))
        ):
            raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_LOOKUP_INVALID")
        clauses = [
            "tenant_id=%s", "scope_id=%s", "target_structure_ref=%s",
        ]
        params: list[Any] = [tenant_id, scope_id, target_ref]
        if scope_digest is not None:
            clauses.append("scope_digest=%s")
            params.append(scope_digest)
        if contract_ref is not None:
            clauses.append("contract_ref=%s")
            params.append(contract_ref)
        if now is not None:
            instant = now.astimezone(timezone.utc)
            clauses.extend([
                "(contract_json->>'issued_at')::timestamptz <= %s",
                "(contract_json->>'expires_at')::timestamptz > %s",
            ])
            params.extend([instant, instant])
        query = (
            "SELECT contract_ref,content_digest,scope_digest,contract_json "
            "FROM lcse_ps_identity_target_contract WHERE "
            + " AND ".join(clauses) + " ORDER BY created_at DESC"
        )
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(query, tuple(params))
                rows = cursor.fetchall()
                if not rows:
                    connection.commit()
                    return None
                if contract_ref is not None and len(rows) != 1:
                    raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_REF_NOT_UNIQUE")
                if scope_digest is None and contract_ref is None:
                    row_digests = {
                        self._row_dict(cursor, row)["scope_digest"] for row in rows
                    }
                    if len(row_digests) > 1:
                        raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_SCOPE_DIGEST_REQUIRED")
                stored = self._row_dict(cursor, rows[0])
                payload = self._json_object(stored["contract_json"])
                if len(_canonical(payload).encode("utf-8")) > self.max_contract_bytes:
                    raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_READBACK_TOO_LARGE")
                contract = self._contract_from_payload(payload)
                if (
                    contract.contract_ref != stored["contract_ref"]
                    or contract.content_digest != stored["content_digest"]
                    or contract.tenant_ref != tenant_id
                    or contract.scope_id != scope_id
                    or contract.target_structure_ref != target_ref
                    or contract.scope_digest != stored["scope_digest"]
                    or (scope_digest is not None and contract.scope_digest != scope_digest)
                    or (contract_ref is not None and contract.contract_ref != contract_ref)
                ):
                    raise ValueError("POSTGRES_PS_IDENTITY_CONTRACT_READBACK_BINDING_MISMATCH")
            connection.commit()
            return contract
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
                    "SELECT tenant_id,scope_id,target_structure_ref,scope_digest,contract_ref,content_digest,contract_json "
                    "FROM lcse_ps_identity_target_contract WHERE tenant_id=%s ORDER BY contract_ref",
                    (tenant_id,),
                )
                contracts: dict[str, PSIdentityTargetContractV1] = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    contract = self._contract_from_payload(row["contract_json"])
                    if (row["tenant_id"] != tenant_id
                        or contract.tenant_ref != tenant_id
                        or contract.scope_id != row["scope_id"]
                        or contract.target_structure_ref != row["target_structure_ref"]
                        or contract.scope_digest != row["scope_digest"]
                        or contract.contract_ref != row["contract_ref"]
                        or contract.content_digest != row["content_digest"]):
                        return False
                    contracts[contract.contract_ref] = contract
                cursor.execute(
                    "SELECT sequence,contract_ref,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_ps_identity_target_contract_event WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,),
                )
                events = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_ps_identity_target_contract_event_head "
                    "WHERE tenant_id=%s", (tenant_id,),
                )
                raw_head = cursor.fetchone()
                head = self._row_dict(cursor, raw_head) if raw_head is not None else None
                previous_hash = ""
                seen: set[str] = set()
                for sequence, event in enumerate(events, start=1):
                    payload = self._json_object(event["payload_json"])
                    contract_ref = event["contract_ref"]
                    if (event["sequence"] != sequence
                        or event["previous_hash"] != previous_hash
                        or event["action"] != "P_ID_IDENTITY_CONTRACT_STORED"
                        or contract_ref not in contracts or contract_ref in seen):
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": sequence,
                        "contract_ref": contract_ref, "action": event["action"],
                        "previous_hash": event["previous_hash"], "payload": payload,
                        "occurred_at": event["occurred_at"],
                    }
                    event_hash = digest(body)
                    contract = contracts[contract_ref]
                    expected_payload = {
                        "contract_ref": contract.contract_ref,
                        "content_digest": contract.content_digest,
                        "issuer_ref": contract.issuer_ref,
                    }
                    if "approval_record" in payload:
                        approval_payload = payload["approval_record"]
                        if not isinstance(approval_payload, Mapping):
                            return False
                        approval_body = {
                            key: value for key, value in approval_payload.items()
                            if key not in {"approval_ref", "approval_digest", "signature"}
                        }
                        approval_digest = digest(approval_body)
                        approval_ref = "ps-identity-contract-approval-sha256:" + approval_digest
                        if (
                            approval_payload.get("approval_digest") != approval_digest
                            or approval_payload.get("approval_ref") != approval_ref
                            or payload.get("approval_digest") != approval_digest
                            or payload.get("approval_ref") != approval_ref
                            or not isinstance(approval_payload.get("signature"), str)
                            or not approval_payload.get("signature")
                        ):
                            return False
                        expected_payload.update({
                            "approval_record": dict(approval_payload),
                            "approval_ref": approval_ref,
                            "approval_digest": approval_digest,
                        })
                    elif "approval_ref" in payload or "approval_digest" in payload:
                        return False
                    if event_hash != event["event_hash"] or payload != expected_payload:
                        return False
                    seen.add(contract_ref)
                    previous_hash = event_hash
                if set(contracts) != seen:
                    return False
                if events:
                    if head is None or head["last_sequence"] != len(events) or head["last_hash"] != previous_hash:
                        return False
                elif head is not None and (head["last_sequence"] != 0 or head["last_hash"] != ""):
                    return False
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
