"""Tenant-isolated PostgreSQL store for signed ThinkGraph planning contracts."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .model import ThinkGraph
from .plan_context_registry import (
    PlanContextAuthorityVerifier, PlanContextDefinitionRecord, PlanContextPublicationReceipt,
    PlanContextRegistry, plan_context_definition_body, _canonical,
)
from .plan_context_store import (
    PlanContextStoreSnapshot, _record_from_json, _receipt_from_json, _integrity_time,
)
from .planning_contracts import PlanContextResolution, PlanContextStatus
from .postgres_schema import verify_tenant_rls_schema


class PostgresPlanContextStore:
    def __init__(
        self, connection_factory: Callable[[], Any] | None = None, *,
        dsn: str | None = None, tenant_context: Callable[[], str] | None = None,
        authority_verifier: PlanContextAuthorityVerifier,
        initialize_schema: bool = False,
    ):
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_PLAN_CONTEXT_STORE_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        if not callable(tenant_context):
            raise ValueError("POSTGRES_PLAN_CONTEXT_TENANT_CONTEXT_REQUIRED")
        if authority_verifier is None:
            raise ValueError("POSTGRES_PLAN_CONTEXT_AUTHORITY_VERIFIER_REQUIRED")
        if type(initialize_schema) is not bool:
            raise ValueError("POSTGRES_PLAN_CONTEXT_INITIALIZE_SCHEMA_FLAG_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.authority_verifier = authority_verifier
        if initialize_schema:
            self.initialize()
        elif not self.verify_schema():
            raise RuntimeError("POSTGRES_PLAN_CONTEXT_SCHEMA_NOT_READY")

    def _connect(self):
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        return connection

    def _tenant_id(self) -> str:
        value = self.tenant_context()
        if (not isinstance(value, str) or not value or value != value.strip()
            or len(value) > 256 or "\x00" in value):
            raise ValueError("POSTGRES_PLAN_CONTEXT_TENANT_CONTEXT_INVALID")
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
        if not isinstance(parsed, dict):
            raise ValueError("POSTGRES_PLAN_CONTEXT_JSON_OBJECT_INVALID")
        return parsed

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_plan_context_definition": "lcse_plan_context_definition_tenant_policy",
            "lcse_plan_context_event_head": "lcse_plan_context_event_head_tenant_policy",
            "lcse_plan_context_event": "lcse_plan_context_event_tenant_policy",
        })

    def initialize(self) -> None:
        statements = (
            """CREATE TABLE IF NOT EXISTS lcse_plan_context_definition (
                tenant_id TEXT NOT NULL, budget_ref TEXT NOT NULL, termination_ref TEXT NOT NULL,
                scope_id TEXT NOT NULL, record_json JSONB NOT NULL, definition_digest TEXT NOT NULL,
                receipt_json JSONB NOT NULL, receipt_digest TEXT NOT NULL, created_at TEXT NOT NULL,
                PRIMARY KEY (tenant_id,budget_ref,termination_ref,scope_id)
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_plan_context_event_head (
                tenant_id TEXT PRIMARY KEY, last_sequence BIGINT NOT NULL DEFAULT 0,
                last_hash TEXT NOT NULL DEFAULT ''
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_plan_context_event (
                tenant_id TEXT NOT NULL, sequence BIGINT NOT NULL CHECK(sequence >= 1),
                budget_ref TEXT NOT NULL, termination_ref TEXT NOT NULL, scope_id TEXT NOT NULL,
                action TEXT NOT NULL CHECK(action='PLAN_CONTEXT_PUBLISHED'),
                previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL,
                payload_json JSONB NOT NULL, occurred_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id,sequence),
                UNIQUE(tenant_id,budget_ref,termination_ref,scope_id,action),
                FOREIGN KEY(tenant_id,budget_ref,termination_ref,scope_id)
                    REFERENCES lcse_plan_context_definition(tenant_id,budget_ref,termination_ref,scope_id)
                    ON DELETE RESTRICT
            )""",
            "ALTER TABLE lcse_plan_context_definition ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_plan_context_definition FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_plan_context_event_head ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_plan_context_event_head FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_plan_context_event ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_plan_context_event FORCE ROW LEVEL SECURITY",
            "DROP POLICY IF EXISTS lcse_plan_context_definition_tenant_policy ON lcse_plan_context_definition",
            """CREATE POLICY lcse_plan_context_definition_tenant_policy ON lcse_plan_context_definition
                USING(tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK(tenant_id=current_setting('lcse.tenant_id',true))""",
            "DROP POLICY IF EXISTS lcse_plan_context_event_head_tenant_policy ON lcse_plan_context_event_head",
            """CREATE POLICY lcse_plan_context_event_head_tenant_policy ON lcse_plan_context_event_head
                USING(tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK(tenant_id=current_setting('lcse.tenant_id',true))""",
            "DROP POLICY IF EXISTS lcse_plan_context_event_tenant_policy ON lcse_plan_context_event",
            """CREATE POLICY lcse_plan_context_event_tenant_policy ON lcse_plan_context_event
                USING(tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK(tenant_id=current_setting('lcse.tenant_id',true))""",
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

    def _append_event(self, cursor, tenant_id: str, record: PlanContextDefinitionRecord,
                      definition_digest: str, receipt_digest: str, occurred_at: str) -> None:
        budget_ref = record.resource_budget.budget_ref
        termination_ref = record.termination.condition_ref
        scope_id = record.resource_budget.scope_id
        cursor.execute(
            "INSERT INTO lcse_plan_context_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_plan_context_event_head WHERE tenant_id=%s FOR UPDATE",
            (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        payload = {"definition_digest": definition_digest, "receipt_digest": receipt_digest}
        body = {
            "tenant_id": tenant_id, "sequence": sequence, "budget_ref": budget_ref,
            "termination_ref": termination_ref, "scope_id": scope_id,
            "action": "PLAN_CONTEXT_PUBLISHED", "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_plan_context_event(tenant_id,sequence,budget_ref,termination_ref,scope_id,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, budget_ref, termination_ref, scope_id,
             "PLAN_CONTEXT_PUBLISHED", previous_hash, event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_plan_context_event_head SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def register(
        self, record: PlanContextDefinitionRecord, receipt: PlanContextPublicationReceipt, *,
        now: datetime,
    ) -> bool:
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PLAN_CONTEXT_STORE_INTEGRITY_FAILED")
        PlanContextRegistry(self.authority_verifier).register(record, receipt, now=now)
        body = plan_context_definition_body(record)
        record_json = _canonical(body)
        definition_digest = digest(body)
        receipt_body = asdict(receipt)
        receipt_json = _canonical(receipt_body)
        receipt_digest = digest(receipt_body)
        created_at = datetime.now(timezone.utc).isoformat()
        tenant_id = self._tenant_id()
        key = (
            tenant_id, record.resource_budget.budget_ref,
            record.termination.condition_ref, record.resource_budget.scope_id,
        )
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                    (":".join(key),),
                )
                cursor.execute(
                    "SELECT definition_digest,receipt_digest FROM lcse_plan_context_definition "
                    "WHERE tenant_id=%s AND budget_ref=%s AND termination_ref=%s AND scope_id=%s",
                    key,
                )
                old = cursor.fetchone()
                if old is not None:
                    row = self._row_dict(cursor, old)
                    if row["definition_digest"] != definition_digest or row["receipt_digest"] != receipt_digest:
                        raise ValueError("PLAN_CONTEXT_IMMUTABLE_VERSION_CONFLICT")
                    connection.rollback()
                    return False
                cursor.execute(
                    "INSERT INTO lcse_plan_context_definition(tenant_id,budget_ref,termination_ref,scope_id,record_json,definition_digest,receipt_json,receipt_digest,created_at) "
                    "VALUES(%s,%s,%s,%s,%s::jsonb,%s,%s::jsonb,%s,%s)",
                    (*key, record_json, definition_digest, receipt_json, receipt_digest, created_at),
                )
                self._append_event(
                    cursor, tenant_id, record, definition_digest, receipt_digest, created_at,
                )
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _load(self):
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT record_json,receipt_json FROM lcse_plan_context_definition "
                    "WHERE tenant_id=%s ORDER BY budget_ref,termination_ref,scope_id",
                    (tenant_id,),
                )
                rows = cursor.fetchall()
                return tuple(
                    (
                        _record_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["record_json"]))),
                        _receipt_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["receipt_json"]))),
                    )
                    for row in rows
                )
        finally:
            connection.close()

    def resolve(self, graph: ThinkGraph, scope_id: str, *, now: datetime) -> PlanContextResolution:
        if not self.verify_integrity():
            return PlanContextResolution(
                PlanContextStatus.REJECTED, None, ("PLAN_CONTEXT_STORE_INTEGRITY_FAILED",), (),
            )
        if (not isinstance(graph, ThinkGraph) or not isinstance(scope_id, str)
            or not scope_id.strip()):
            return PlanContextResolution(
                PlanContextStatus.REJECTED, None, ("PLAN_CONTEXT_RESOLUTION_INPUT_INVALID",), (),
            )
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT record_json,receipt_json FROM lcse_plan_context_definition "
                    "WHERE tenant_id=%s AND budget_ref=%s AND termination_ref=%s AND scope_id=%s",
                    (tenant_id, graph.resource_budget_ref, graph.termination_condition_ref, scope_id),
                )
                raw = cursor.fetchone()
                if raw is None:
                    return PlanContextResolution(
                        PlanContextStatus.REJECTED, None, ("PLAN_CONTEXT_NOT_FOUND",), (),
                    )
                row = self._row_dict(cursor, raw)
                record = _record_from_json(_canonical(self._json_object(row["record_json"])))
                receipt = _receipt_from_json(_canonical(self._json_object(row["receipt_json"])))
        finally:
            connection.close()
        registry = PlanContextRegistry(self.authority_verifier)
        try:
            registry.register(record, receipt, now=_integrity_time(receipt))
        except ValueError:
            return PlanContextResolution(
                PlanContextStatus.REJECTED, None, ("PLAN_CONTEXT_ATTESTATION_INVALID",), (),
            )
        return registry.resolve(graph, scope_id, now=now)

    def snapshot(self) -> PlanContextStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PLAN_CONTEXT_STORE_INTEGRITY_FAILED")
        records = tuple(item[0] for item in self._load())
        return PlanContextStoreSnapshot(
            records, digest([plan_context_definition_body(item) for item in records]),
            datetime.now(timezone.utc).isoformat(),
        )

    def verify_integrity(self) -> bool:
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT budget_ref,termination_ref,scope_id,record_json,definition_digest,receipt_json,receipt_digest "
                    "FROM lcse_plan_context_definition WHERE tenant_id=%s ORDER BY budget_ref,termination_ref,scope_id",
                    (tenant_id,),
                )
                records = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    record_value = self._json_object(row["record_json"])
                    receipt_value = self._json_object(row["receipt_json"])
                    record = _record_from_json(_canonical(record_value))
                    receipt = _receipt_from_json(_canonical(receipt_value))
                    body, receipt_body = plan_context_definition_body(record), asdict(receipt)
                    key = (row["budget_ref"], row["termination_ref"], row["scope_id"])
                    if (_canonical(body) != _canonical(record_value)
                        or digest(body) != row["definition_digest"]
                        or _canonical(receipt_body) != _canonical(receipt_value)
                        or digest(receipt_body) != row["receipt_digest"]
                        or key != (
                            record.resource_budget.budget_ref,
                            record.termination.condition_ref,
                            record.resource_budget.scope_id,
                        )
                        or not self.authority_verifier.verify(
                            receipt, record, now=_integrity_time(receipt),
                        )):
                        return False
                    records[key] = (row["definition_digest"], row["receipt_digest"])

                cursor.execute(
                    "SELECT sequence,budget_ref,termination_ref,scope_id,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_plan_context_event WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,),
                )
                events = cursor.fetchall()
                previous_hash = ""
                seen = set()
                for expected, raw in enumerate(events, start=1):
                    row = self._row_dict(cursor, raw)
                    key = (row["budget_ref"], row["termination_ref"], row["scope_id"])
                    payload = self._json_object(row["payload_json"])
                    if (row["sequence"] != expected or row["previous_hash"] != previous_hash
                        or row["action"] != "PLAN_CONTEXT_PUBLISHED" or key not in records
                        or records[key] != (payload.get("definition_digest"), payload.get("receipt_digest"))
                        or key in seen):
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": row["sequence"],
                        "budget_ref": row["budget_ref"], "termination_ref": row["termination_ref"],
                        "scope_id": row["scope_id"], "action": row["action"],
                        "previous_hash": row["previous_hash"], "payload": payload,
                        "occurred_at": row["occurred_at"],
                    }
                    if digest(body) != row["event_hash"]:
                        return False
                    seen.add(key)
                    previous_hash = row["event_hash"]

                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_plan_context_event_head WHERE tenant_id=%s",
                    (tenant_id,),
                )
                raw_head = cursor.fetchone()
                if raw_head is None:
                    if events:
                        return False
                    last_sequence, last_hash = 0, ""
                else:
                    head = self._row_dict(cursor, raw_head)
                    last_sequence, last_hash = head["last_sequence"], head["last_hash"]
                if (seen != set(records) or last_sequence != len(events) or last_hash != previous_hash):
                    return False
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            return False
        finally:
            connection.close()
