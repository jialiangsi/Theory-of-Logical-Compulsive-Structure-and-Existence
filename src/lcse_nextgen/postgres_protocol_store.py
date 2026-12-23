"""Tenant-isolated PostgreSQL RuleProtocol store with row-lock CAS and verified audit events.

The connection factory is injected. psycopg 3 is an optional runtime dependency;
the adapter never silently falls back to SQLite.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .protocol import (
    ProtocolLifecycle, ProtocolState, transition_protocol,
    AuthorizationReceipt, AuthorizationVerifier, ExecutionReceipt, ExecutionVerifier,
    ReadbackReceipt, ReadbackVerifier, CompensationReceipt, CompensationVerifier,
)
from .protocol_store import _canonical, _decode, _encode
from .postgres_schema import verify_tenant_rls_schema


class PostgresProtocolStore:
    def __init__(self, connection_factory: Callable[[], Any] | None = None, *,
                 dsn: str | None = None,
                 tenant_context: Callable[[], str] | None = None,
                 authorization_verifier: AuthorizationVerifier | None = None,
                 execution_verifier: ExecutionVerifier | None = None,
                 readback_verifier: ReadbackVerifier | None = None,
                 compensation_verifier: CompensationVerifier | None = None,
                 initialize_schema: bool = False):
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_PROTOCOL_STORE_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        if not callable(tenant_context):
            raise ValueError("POSTGRES_TENANT_CONTEXT_REQUIRED")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.authorization_verifier = authorization_verifier
        self.execution_verifier = execution_verifier
        self.readback_verifier = readback_verifier
        self.compensation_verifier = compensation_verifier
        if type(initialize_schema) is not bool:
            raise ValueError("POSTGRES_PROTOCOL_STORE_INITIALIZE_SCHEMA_FLAG_INVALID")
        if initialize_schema:
            self.initialize()
        elif not self.verify_schema():
            raise RuntimeError("POSTGRES_PROTOCOL_STORE_SCHEMA_NOT_READY")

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
            raise ValueError("POSTGRES_TENANT_CONTEXT_INVALID")
        return tenant_id

    @staticmethod
    def _set_tenant(cursor, tenant_id: str) -> None:
        cursor.execute("SELECT set_config('lcse.tenant_id', %s, true)", (tenant_id,))

    @staticmethod
    def _row_dict(cursor, row) -> dict[str, Any]:
        if isinstance(row, Mapping):
            return dict(row)
        names = []
        for item in cursor.description:
            names.append(item.name if hasattr(item, "name") else item[0])
        return dict(zip(names, row))

    @staticmethod
    def _json_object(value: Any) -> dict[str, Any]:
        if isinstance(value, str):
            parsed = json.loads(value)
        else:
            parsed = value
        if not isinstance(parsed, dict):
            raise ValueError("POSTGRES_PROTOCOL_JSON_OBJECT_INVALID")
        return parsed

    @staticmethod
    def _json_text(value: Any) -> str:
        return _canonical(value) if isinstance(value, (dict, list)) else str(value)

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_protocol_lifecycle": "lcse_protocol_lifecycle_tenant_policy",
            "lcse_protocol_transition_event": "lcse_protocol_event_tenant_policy",
        })

    def initialize(self) -> None:
        statements = (
            """CREATE TABLE IF NOT EXISTS lcse_protocol_lifecycle (
                tenant_id TEXT NOT NULL,
                protocol_id TEXT NOT NULL,
                version INTEGER NOT NULL CHECK(version >= 1),
                state TEXT NOT NULL,
                request_hash TEXT NOT NULL,
                sir_hash TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                nonce TEXT NOT NULL,
                payload_json JSONB NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id, protocol_id),
                UNIQUE(tenant_id, idempotency_key),
                UNIQUE(tenant_id, nonce)
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_protocol_transition_event (
                tenant_id TEXT NOT NULL,
                protocol_id TEXT NOT NULL,
                version INTEGER NOT NULL CHECK(version >= 1),
                from_state TEXT,
                to_state TEXT NOT NULL,
                previous_hash TEXT NOT NULL,
                event_hash TEXT NOT NULL,
                payload_json JSONB NOT NULL,
                occurred_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id, protocol_id, version),
                FOREIGN KEY(tenant_id, protocol_id)
                    REFERENCES lcse_protocol_lifecycle(tenant_id, protocol_id) ON DELETE RESTRICT
            )""",
            """CREATE INDEX IF NOT EXISTS ix_lcse_protocol_state
                ON lcse_protocol_lifecycle(tenant_id, state, updated_at)""",
            "ALTER TABLE lcse_protocol_lifecycle ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_protocol_lifecycle FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_protocol_transition_event ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_protocol_transition_event FORCE ROW LEVEL SECURITY",
            "DROP POLICY IF EXISTS lcse_protocol_lifecycle_tenant_policy ON lcse_protocol_lifecycle",
            """CREATE POLICY lcse_protocol_lifecycle_tenant_policy ON lcse_protocol_lifecycle
                USING (tenant_id = current_setting('lcse.tenant_id', true))
                WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))""",
            "DROP POLICY IF EXISTS lcse_protocol_event_tenant_policy ON lcse_protocol_transition_event",
            """CREATE POLICY lcse_protocol_event_tenant_policy ON lcse_protocol_transition_event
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

    def _append_event(self, cursor, *, tenant_id: str, protocol_id: str, version: int,
                      from_state: str | None, to_state: str, payload: dict[str, Any],
                      occurred_at: str | None = None) -> None:
        cursor.execute(
            "SELECT event_hash FROM lcse_protocol_transition_event "
            "WHERE tenant_id=%s AND protocol_id=%s ORDER BY version DESC LIMIT 1",
            (tenant_id, protocol_id),
        )
        previous = cursor.fetchone()
        previous_hash = self._row_dict(cursor, previous)["event_hash"] if previous else ""
        occurred_at = occurred_at or datetime.now(timezone.utc).isoformat()
        body = {
            "tenant_id": tenant_id, "protocol_id": protocol_id,
            "version": version, "from_state": from_state,
            "to_state": to_state, "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        cursor.execute(
            "INSERT INTO lcse_protocol_transition_event "
            "(tenant_id,protocol_id,version,from_state,to_state,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, protocol_id, version, from_state, to_state, previous_hash, digest(body),
             _canonical(payload), occurred_at),
        )

    @staticmethod
    def _validate_initial(record: ProtocolLifecycle) -> None:
        if (not isinstance(record, ProtocolLifecycle) or record.state is not ProtocolState.DRAFT
            or type(record.version) is not int or record.version != 1):
            raise ValueError("PROTOCOL_INITIAL_RECORD_INVALID")
        if (not all(isinstance(x, str) and x.strip() for x in
            (record.protocol_id, record.request_hash, record.sir_hash, record.idempotency_key,
             record.nonce, record.issued_at, record.expires_at)) or len(record.nonce) < 16
            or any(len(x) != 64 or any(ch not in "0123456789abcdef" for ch in x)
                for x in (record.request_hash, record.sir_hash))
            or any(getattr(record, name) for name in
                ("validation_ref", "evidence_request_ref", "authorization_ref", "execution_ref",
                 "readback_ref", "compensation_ref", "error_code", "human_review_ref",
                 "reconciliation_ref", "authorization_receipt_digest", "readback_receipt_digest",
                 "execution_receipt_digest", "compensation_receipt_digest"))):
            raise ValueError("PROTOCOL_INITIAL_BINDING_REQUIRED")
        try:
            issued = datetime.fromisoformat(record.issued_at.replace("Z", "+00:00"))
            expiry = datetime.fromisoformat(record.expires_at.replace("Z", "+00:00"))
            if issued.tzinfo is None or expiry.tzinfo is None or expiry <= issued:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise ValueError("PROTOCOL_INITIAL_TIME_WINDOW_INVALID") from None

    def create(self, record: ProtocolLifecycle) -> tuple[ProtocolLifecycle, bool]:
        self._validate_initial(record)
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                payload = json.loads(_encode(record))
                cursor.execute(
                    "INSERT INTO lcse_protocol_lifecycle "
                    "(tenant_id,protocol_id,version,state,request_hash,sir_hash,idempotency_key,nonce,payload_json,created_at,updated_at) "
                    "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s) "
                    "ON CONFLICT DO NOTHING RETURNING protocol_id",
                    (tenant_id, record.protocol_id, record.version, record.state.value, record.request_hash,
                     record.sir_hash, record.idempotency_key, record.nonce, _canonical(payload),
                     datetime.now(timezone.utc).isoformat(), datetime.now(timezone.utc).isoformat()),
                )
                inserted = cursor.fetchone()
                if inserted is None:
                    cursor.execute(
                        "SELECT tenant_id,protocol_id,request_hash,sir_hash,idempotency_key,nonce,payload_json "
                        "FROM lcse_protocol_lifecycle WHERE tenant_id=%s AND "
                        "(protocol_id=%s OR idempotency_key=%s OR nonce=%s)",
                        (tenant_id, record.protocol_id, record.idempotency_key, record.nonce),
                    )
                    rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                    connection.rollback()
                    if (len(rows) == 1 and rows[0]["tenant_id"] == tenant_id
                        and rows[0]["protocol_id"] == record.protocol_id
                        and rows[0]["request_hash"] == record.request_hash
                        and rows[0]["sir_hash"] == record.sir_hash
                        and rows[0]["idempotency_key"] == record.idempotency_key
                        and rows[0]["nonce"] == record.nonce):
                        if not self.verify_audit_chain(record.protocol_id):
                            raise ValueError("PROTOCOL_STORE_INTEGRITY_FAILED")
                        return _decode(self._json_text(rows[0]["payload_json"])), False
                    raise ValueError("PROTOCOL_IDEMPOTENCY_OR_NONCE_CONFLICT")
                self._append_event(cursor, tenant_id=tenant_id, protocol_id=record.protocol_id, version=1,
                    from_state=None, to_state=record.state.value,
                    payload={"request_hash": record.request_hash, "sir_hash": record.sir_hash,
                        "idempotency_key": record.idempotency_key, "nonce_digest": digest(record.nonce)})
            connection.commit()
            return record, True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _events_on_connection(self, cursor, protocol_id: str, tenant_id: str) -> tuple[dict[str, Any], ...]:
        cursor.execute(
            "SELECT tenant_id,version,from_state,to_state,previous_hash,event_hash,payload_json,occurred_at "
            "FROM lcse_protocol_transition_event WHERE tenant_id=%s AND protocol_id=%s ORDER BY version",
            (tenant_id, protocol_id),
        )
        events = []
        for row in cursor.fetchall():
            item = self._row_dict(cursor, row)
            item["payload"] = self._json_object(item.pop("payload_json"))
            events.append(item)
        return tuple(events)

    def _verify_audit_chain_on_connection(self, cursor, protocol_id: str, tenant_id: str) -> bool:
        cursor.execute(
            "SELECT tenant_id,protocol_id,version,state,request_hash,sir_hash,idempotency_key,nonce,payload_json "
            "FROM lcse_protocol_lifecycle WHERE tenant_id=%s AND protocol_id=%s",
            (tenant_id, protocol_id),
        )
        raw_current = cursor.fetchone()
        if raw_current is None:
            return False
        row = self._row_dict(cursor, raw_current)
        events = self._events_on_connection(cursor, protocol_id, tenant_id)
        if not events:
            return False
        try:
            current = _decode(self._json_text(row["payload_json"]))
            if (row["tenant_id"] != tenant_id or current.protocol_id != row["protocol_id"]
                or current.version != row["version"]
                or current.state.value != row["state"] or current.request_hash != row["request_hash"]
                or current.sir_hash != row["sir_hash"] or current.idempotency_key != row["idempotency_key"]
                or current.nonce != row["nonce"]):
                return False
            if current.version != len(events) or current.state.value != events[-1]["to_state"]:
                return False
            first = events[0]
            first_payload = first["payload"]
            if (first["version"] != 1 or first["from_state"] is not None
                or first["to_state"] != ProtocolState.DRAFT.value
                or first_payload.get("request_hash") != current.request_hash
                or first_payload.get("sir_hash") != current.sir_hash
                or first_payload.get("idempotency_key") != current.idempotency_key
                or first_payload.get("nonce_digest") != digest(current.nonce)):
                return False
            previous_hash = ""
            previous_state = None
            for expected_version, event in enumerate(events, start=1):
                if event["version"] != expected_version or event["previous_hash"] != previous_hash:
                    return False
                if expected_version > 1 and event["from_state"] != previous_state:
                    return False
                if event["tenant_id"] != tenant_id:
                    return False
                body = {
                    "tenant_id": tenant_id, "protocol_id": protocol_id,
                    "version": event["version"],
                    "from_state": event["from_state"], "to_state": event["to_state"],
                    "previous_hash": event["previous_hash"], "payload": event["payload"],
                    "occurred_at": event["occurred_at"],
                }
                if digest(body) != event["event_hash"]:
                    return False
                previous_hash = event["event_hash"]
                previous_state = event["to_state"]
            receipt_fields = {
                "authorization_receipt": ("authorization_receipt_digest", "authorization_ref", "receipt_id"),
                "execution_receipt": ("execution_receipt_digest", "execution_ref", "execution_ref"),
                "readback_receipt": ("readback_receipt_digest", "readback_ref", "receipt_id"),
                "compensation_receipt": ("compensation_receipt_digest", "compensation_ref", "compensation_ref"),
            }
            receipt_types = {
                "authorization_receipt": AuthorizationReceipt,
                "execution_receipt": ExecutionReceipt,
                "readback_receipt": ReadbackReceipt,
                "compensation_receipt": CompensationReceipt,
            }
            verifiers = {
                "authorization_receipt": self.authorization_verifier,
                "execution_receipt": self.execution_verifier,
                "readback_receipt": self.readback_verifier,
                "compensation_receipt": self.compensation_verifier,
            }
            for event in events:
                payload = event["payload"]
                receipts = payload.get("receipt_evidence", {})
                if not isinstance(receipts, dict):
                    return False
                for key, raw in receipts.items():
                    if key not in receipt_fields or not isinstance(raw, dict):
                        return False
                    digest_field, ref_field, receipt_ref_field = receipt_fields[key]
                    if digest(raw) != payload.get(digest_field) or raw.get(receipt_ref_field) != payload.get(ref_field):
                        return False
                    verifier = verifiers[key]
                    if verifier is None:
                        return False
                    receipt_data = dict(raw)
                    if key == "authorization_receipt":
                        receipt_data["capability_refs"] = tuple(receipt_data.get("capability_refs", ()))
                    receipt = receipt_types[key](**receipt_data)
                    record_fields = {k: v for k, v in payload.items() if k != "receipt_evidence"}
                    record_fields.update(protocol_id=protocol_id,
                        state=ProtocolState(event["from_state"]), version=event["version"])
                    raw_contracts = record_fields.get("readback_contracts", ())
                    if not isinstance(raw_contracts, (list, tuple)):
                        return False
                    record_fields["readback_contracts"] = tuple(
                        (tuple(item[:6]) + (tuple(item[6]), tuple(item[7]))) if len(item) == 8 else
                        (tuple(item[:6]) + (tuple(item[6]),)) if len(item) == 7 else tuple(item)
                        for item in raw_contracts
                        if isinstance(item, (list, tuple)) and len(item) in {5, 6, 7, 8}
                    )
                    if len(record_fields["readback_contracts"]) != len(raw_contracts):
                        return False
                    prior_record = ProtocolLifecycle(**record_fields)
                    event_time = datetime.fromisoformat(event["occurred_at"].replace("Z", "+00:00"))
                    if key == "execution_receipt":
                        if not verifier.verify(receipt, prior_record,
                            expected_execution_ref=receipt.execution_ref, now=event_time):
                            return False
                    elif not verifier.verify(receipt, prior_record, now=event_time):
                        return False
            if current.version > 1:
                expected_payload = {k: v for k, v in asdict(current).items()
                    if k not in {"protocol_id", "state", "version"}}
                last_payload = dict(events[-1]["payload"])
                last_payload.pop("receipt_evidence", None)
                if _canonical(expected_payload) != _canonical(last_payload):
                    return False
            return True
        except (TypeError, ValueError, KeyError, AttributeError):
            return False

    def get(self, protocol_id: str) -> ProtocolLifecycle | None:
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                # Keep the lifecycle row and its transition events on one MVCC snapshot.
                # Under READ COMMITTED, a concurrent transition between these SELECTs
                # could otherwise validate a newer chain while returning an older payload.
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                tenant_id = self._tenant_id()
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT payload_json FROM lcse_protocol_lifecycle WHERE tenant_id=%s AND protocol_id=%s",
                    (tenant_id, protocol_id),
                )
                row = cursor.fetchone()
                if row is None:
                    return None
                data = self._row_dict(cursor, row)
                if not self._verify_audit_chain_on_connection(cursor, protocol_id, tenant_id):
                    raise ValueError("PROTOCOL_STORE_INTEGRITY_FAILED")
                return _decode(self._json_text(data["payload_json"]))
        finally:
            connection.close()

    def transition(self, protocol_id: str, next_state: ProtocolState, *,
                   expected_version: int, **transition_args: Any) -> ProtocolLifecycle:
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                tenant_id = self._tenant_id()
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT payload_json,version FROM lcse_protocol_lifecycle "
                    "WHERE tenant_id=%s AND protocol_id=%s FOR UPDATE", (tenant_id, protocol_id),
                )
                row = cursor.fetchone()
                if row is None:
                    raise ValueError("PROTOCOL_NOT_FOUND")
                data = self._row_dict(cursor, row)
                if not self._verify_audit_chain_on_connection(cursor, protocol_id, tenant_id):
                    raise ValueError("PROTOCOL_STORE_INTEGRITY_FAILED")
                current = _decode(self._json_text(data["payload_json"]))
                if current.version != expected_version:
                    raise ValueError("PROTOCOL_STALE_VERSION")
                args = dict(transition_args)
                args.setdefault("authorization_verifier", self.authorization_verifier)
                args.setdefault("execution_verifier", self.execution_verifier)
                args.setdefault("readback_verifier", self.readback_verifier)
                args.setdefault("compensation_verifier", self.compensation_verifier)
                updated = transition_protocol(current, next_state,
                    expected_version=expected_version, **args)
                now = datetime.now(timezone.utc).isoformat()
                cursor.execute(
                    "UPDATE lcse_protocol_lifecycle SET version=%s,state=%s,payload_json=%s::jsonb,updated_at=%s "
                    "WHERE tenant_id=%s AND protocol_id=%s AND version=%s",
                    (updated.version, updated.state.value, _encode(updated), now,
                     tenant_id, protocol_id, expected_version),
                )
                if cursor.rowcount != 1:
                    raise ValueError("PROTOCOL_STALE_VERSION")
                event_payload = {k: v for k, v in asdict(updated).items()
                    if k not in {"protocol_id", "state", "version"}}
                receipt_fields = ("authorization_receipt", "execution_receipt",
                    "readback_receipt", "compensation_receipt")
                receipt_evidence = {key: asdict(transition_args[key])
                    for key in receipt_fields if transition_args.get(key) is not None}
                if receipt_evidence:
                    event_payload["receipt_evidence"] = receipt_evidence
                event_time = transition_args.get("now")
                occurred_at = event_time.isoformat() if isinstance(event_time, datetime) else None
                self._append_event(cursor, tenant_id=tenant_id, protocol_id=protocol_id, version=updated.version,
                    from_state=current.state.value, to_state=updated.state.value,
                    payload=event_payload, occurred_at=occurred_at)
            connection.commit()
            return updated
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def events(self, protocol_id: str) -> tuple[dict[str, Any], ...]:
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                tenant_id = self._tenant_id()
                self._set_tenant(cursor, tenant_id)
                if not self._verify_audit_chain_on_connection(cursor, protocol_id, tenant_id):
                    raise ValueError("PROTOCOL_STORE_INTEGRITY_FAILED")
                return self._events_on_connection(cursor, protocol_id, tenant_id)
        finally:
            connection.close()

    def verify_audit_chain(self, protocol_id: str) -> bool:
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                tenant_id = self._tenant_id()
                self._set_tenant(cursor, tenant_id)
                return self._verify_audit_chain_on_connection(cursor, protocol_id, tenant_id)
        except (TypeError, ValueError, KeyError, AttributeError, IndexError,
                json.JSONDecodeError, RecursionError):
            return False
        finally:
            connection.close()
