"""Tenant-scoped immutable storage for canonical RuleProtocol and SIR snapshots."""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .postgres_schema import verify_tenant_rls_schema
from .sir import RuleProtocolRequest, rule_protocol_request_from_mapping
from .sir_v2 import SIRModuleV2, sir_v2_hash, sir_v2_from_mapping


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    )


class PostgresProtocolRequestStore:
    """Immutable request/SIR snapshots with tenant RLS and hash-checked decoders."""

    def __init__(
        self,
        connection_factory: Callable[[], Any] | None = None,
        *,
        dsn: str | None = None,
        tenant_context: Callable[[], str],
        request_decoder: Callable[[Mapping[str, Any]], RuleProtocolRequest] | None = None,
        sir_decoder: Callable[[Mapping[str, Any]], SIRModuleV2] | None = None,
    ):
        if connection_factory is not None and dsn is not None:
            raise ValueError("PROTOCOL_REQUEST_CONNECTION_CONFIGURATION_AMBIGUOUS")
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("PROTOCOL_REQUEST_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        elif not callable(connection_factory):
            raise ValueError("PROTOCOL_REQUEST_CONNECTION_FACTORY_INVALID")
        if not callable(tenant_context):
            raise ValueError("PROTOCOL_REQUEST_TENANT_CONTEXT_REQUIRED")
        if request_decoder is None:
            request_decoder = rule_protocol_request_from_mapping
        if sir_decoder is None:
            sir_decoder = sir_v2_from_mapping
        if not callable(request_decoder) or not callable(sir_decoder):
            raise ValueError("PROTOCOL_REQUEST_DECODERS_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.request_decoder = request_decoder
        self.sir_decoder = sir_decoder
        if not self.verify_schema():
            raise RuntimeError("PROTOCOL_REQUEST_SCHEMA_NOT_READY")

    def _tenant_id(self) -> str:
        value = self.tenant_context()
        if (
            not isinstance(value, str) or not value.startswith("tenant:")
            or len(value) > 512
            or any(ch.isspace() or ord(ch) < 32 for ch in value)
        ):
            raise ValueError("PROTOCOL_REQUEST_TENANT_CONTEXT_INVALID")
        return value

    @staticmethod
    def _set_tenant(cursor, tenant_id: str) -> None:
        cursor.execute("SELECT set_config('lcse.tenant_id', %s, true)", (tenant_id,))

    def verify_schema(self) -> bool:
        if not verify_tenant_rls_schema(
            self.connection_factory,
            {"lcse_protocol_request_snapshot": "lcse_protocol_request_snapshot_tenant_policy"},
        ):
            return False
        connection = self.connection_factory()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                cursor.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema=current_schema() AND table_name='lcse_protocol_request_snapshot'"
                )
                columns = {
                    row.get("column_name") if isinstance(row, Mapping) else row[0]
                    for row in cursor.fetchall()
                }
                if not {
                    "tenant_id", "protocol_id", "request_hash", "sir_hash",
                    "idempotency_key", "nonce", "request_json", "sir_json", "created_at",
                }.issubset(columns):
                    return False
                cursor.execute(
                    "SELECT tgname FROM pg_trigger "
                    "WHERE tgrelid=to_regclass('lcse_protocol_request_snapshot') AND NOT tgisinternal"
                )
                triggers = {
                    row.get("tgname") if isinstance(row, Mapping) else row[0]
                    for row in cursor.fetchall()
                }
                if "lcse_protocol_request_snapshot_immutable_guard" not in triggers:
                    return False
                cursor.execute(
                    "SELECT "
                    "has_table_privilege(current_user,'lcse_protocol_request_snapshot','SELECT') AS can_select, "
                    "has_table_privilege(current_user,'lcse_protocol_request_snapshot','INSERT') AS can_insert, "
                    "has_table_privilege(current_user,'lcse_protocol_request_snapshot','UPDATE') AS can_update, "
                    "has_table_privilege(current_user,'lcse_protocol_request_snapshot','DELETE') AS can_delete, "
                    "has_table_privilege(current_user,'lcse_protocol_request_snapshot','TRUNCATE') AS can_truncate"
                )
                row = cursor.fetchone()
                if isinstance(row, Mapping):
                    privileges = (
                        row.get("can_select"), row.get("can_insert"),
                        row.get("can_update"), row.get("can_delete"),
                        row.get("can_truncate"),
                    )
                else:
                    privileges = tuple(row)
                connection.rollback()
                return privileges == (True, True, False, False, False)
        except Exception:
            connection.rollback()
            return False
        finally:
            connection.close()

    def put(self, request: RuleProtocolRequest, sir: SIRModuleV2) -> bool:
        if (
            not isinstance(request, RuleProtocolRequest)
            or not isinstance(sir, SIRModuleV2)
            or not is_dataclass(request) or not is_dataclass(sir)
        ):
            raise ValueError("PROTOCOL_REQUEST_SNAPSHOT_TYPE_INVALID")
        tenant_id = self._tenant_id()
        request_data = asdict(request)
        sir_data = asdict(sir)
        request_hash = digest(request_data)
        sir_hash = sir_v2_hash(sir)
        protocol_id = request.protocol_id
        idempotency_key = request.idempotency_key
        nonce = request.nonce
        if (
            not isinstance(protocol_id, str) or not protocol_id.startswith("rp:")
            or not isinstance(idempotency_key, str) or not idempotency_key.strip()
            or len(idempotency_key) > 512 or any(ch.isspace() for ch in idempotency_key)
            or not isinstance(nonce, str) or len(nonce) < 16 or len(nonce) > 512
            or any(ch.isspace() for ch in nonce)
            or request.sir_hash != sir_hash
        ):
            raise ValueError("PROTOCOL_REQUEST_SNAPSHOT_BINDING_INVALID")
        request_json = _canonical_json(request_data)
        sir_json = _canonical_json(sir_data)
        connection = self.connection_factory()
        try:
            if getattr(connection, "autocommit", False):
                connection.autocommit = False
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "INSERT INTO lcse_protocol_request_snapshot "
                    "(tenant_id,protocol_id,request_hash,sir_hash,idempotency_key,nonce,"
                    "request_json,sir_json,created_at) "
                    "VALUES(%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,now()) "
                    "ON CONFLICT DO NOTHING RETURNING protocol_id",
                    (
                        tenant_id, protocol_id, request_hash, sir_hash,
                        idempotency_key, nonce, request_json, sir_json,
                    ),
                )
                inserted = cursor.fetchone()
                if inserted is not None:
                    connection.commit()
                    return True
                cursor.execute(
                    "SELECT request_hash,sir_hash,idempotency_key,nonce "
                    "FROM lcse_protocol_request_snapshot "
                    "WHERE tenant_id=%s AND protocol_id=%s",
                    (tenant_id, protocol_id),
                )
                existing = cursor.fetchone()
                if existing is None:
                    raise ValueError("PROTOCOL_REQUEST_IDEMPOTENCY_OR_NONCE_CONFLICT")
                if isinstance(existing, Mapping):
                    values = (
                        existing.get("request_hash"), existing.get("sir_hash"),
                        existing.get("idempotency_key"), existing.get("nonce"),
                    )
                else:
                    values = tuple(existing)
                expected = (request_hash, sir_hash, idempotency_key, nonce)
                if values != expected:
                    raise ValueError("PROTOCOL_REQUEST_SNAPSHOT_CONFLICT")
            connection.commit()
            return False
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _load_row(self, protocol_id: str):
        if not isinstance(protocol_id, str) or not protocol_id.startswith("rp:"):
            raise ValueError("PROTOCOL_ID_INVALID")
        tenant_id = self._tenant_id()
        connection = self.connection_factory()
        try:
            if getattr(connection, "autocommit", False):
                connection.autocommit = False
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT request_hash,sir_hash,idempotency_key,nonce,request_json,sir_json "
                    "FROM lcse_protocol_request_snapshot "
                    "WHERE tenant_id=%s AND protocol_id=%s",
                    (tenant_id, protocol_id),
                )
                row = cursor.fetchone()
                if row is None:
                    raise KeyError(protocol_id)
                if isinstance(row, Mapping):
                    value = dict(row)
                else:
                    names = [column.name for column in cursor.description]
                    value = dict(zip(names, row))
            connection.commit()
            return value
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _mapping(value: Any) -> Mapping[str, Any]:
        if isinstance(value, Mapping):
            return value
        if isinstance(value, str):
            parsed = json.loads(value)
            if isinstance(parsed, Mapping):
                return parsed
        raise ValueError("PROTOCOL_REQUEST_JSON_INVALID")

    def load_request(self, protocol_id: str) -> RuleProtocolRequest:
        row = self._load_row(protocol_id)
        request = self.request_decoder(self._mapping(row["request_json"]))
        if (
            not isinstance(request, RuleProtocolRequest)
            or request.protocol_id != protocol_id
            or request.idempotency_key != row["idempotency_key"]
            or request.nonce != row["nonce"]
            or request.sir_hash != row["sir_hash"]
            or digest(asdict(request)) != row["request_hash"]
        ):
            raise ValueError("PROTOCOL_REQUEST_SNAPSHOT_INTEGRITY_FAILED")
        return request

    def load_sir(self, protocol_id: str) -> SIRModuleV2:
        row = self._load_row(protocol_id)
        sir = self.sir_decoder(self._mapping(row["sir_json"]))
        if (
            not isinstance(sir, SIRModuleV2)
            or sir_v2_hash(sir) != row["sir_hash"]
        ):
            raise ValueError("PROTOCOL_SIR_SNAPSHOT_INTEGRITY_FAILED")
        return sir

    def load_pair(self, protocol_id: str) -> tuple[RuleProtocolRequest, SIRModuleV2]:
        request = self.load_request(protocol_id)
        sir = self.load_sir(protocol_id)
        if request.sir_hash != sir_v2_hash(sir):
            raise ValueError("PROTOCOL_REQUEST_SIR_BINDING_MISMATCH")
        return request, sir
