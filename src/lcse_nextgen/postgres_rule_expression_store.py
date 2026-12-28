"""Tenant-isolated PostgreSQL provider for immutable finite rule expressions."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .finite_rule_logic import (
    RuleExpressionDocument, RuleExpressionProvider, rule_expression_body, rule_expression_digest,
)
from .finite_rule_v2 import FiniteRuleExpressionV2, FiniteRuleExpressionV3
from .postgres_schema import verify_tenant_rls_schema
from .rule_expression_store import (
    RuleExpressionStoreSnapshot, _document_from_json, _document_body, _document_digest,
)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


class PostgresRuleExpressionStore(RuleExpressionProvider):
    def __init__(
        self, connection_factory: Callable[[], Any] | None = None, *,
        dsn: str | None = None, tenant_context: Callable[[], str] | None = None,
        initialize_schema: bool = False,
    ):
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_RULE_EXPRESSION_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        if not callable(tenant_context):
            raise ValueError("POSTGRES_RULE_EXPRESSION_TENANT_CONTEXT_REQUIRED")
        if type(initialize_schema) is not bool:
            raise ValueError("POSTGRES_RULE_EXPRESSION_INITIALIZE_SCHEMA_FLAG_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        if initialize_schema:
            self.initialize()
        elif not self.verify_schema():
            raise RuntimeError("POSTGRES_RULE_EXPRESSION_SCHEMA_NOT_READY")

    def _connect(self):
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        return connection

    def _tenant_id(self) -> str:
        value = self.tenant_context()
        if (not isinstance(value, str) or not value or value != value.strip()
            or len(value) > 256 or "\x00" in value):
            raise ValueError("POSTGRES_RULE_EXPRESSION_TENANT_CONTEXT_INVALID")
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
            raise ValueError("POSTGRES_RULE_EXPRESSION_JSON_INVALID")
        return parsed

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_rule_expression": "lcse_rule_expression_tenant_policy",
            "lcse_rule_expression_event_head": "lcse_rule_expression_event_head_tenant_policy",
            "lcse_rule_expression_event": "lcse_rule_expression_event_tenant_policy",
        })

    def initialize(self) -> None:
        statements = (
            """CREATE TABLE IF NOT EXISTS lcse_rule_expression (
                tenant_id TEXT NOT NULL, expression_ref TEXT NOT NULL,
                document_json JSONB NOT NULL, content_digest TEXT NOT NULL,
                created_at TEXT NOT NULL, PRIMARY KEY(tenant_id,expression_ref)
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_rule_expression_event_head (
                tenant_id TEXT PRIMARY KEY, last_sequence BIGINT NOT NULL DEFAULT 0,
                last_hash TEXT NOT NULL DEFAULT ''
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_rule_expression_event (
                tenant_id TEXT NOT NULL, sequence BIGINT NOT NULL CHECK(sequence >= 1),
                expression_ref TEXT NOT NULL,
                action TEXT NOT NULL CHECK(action='EXPRESSION_PUBLISHED'),
                previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL,
                payload_json JSONB NOT NULL, occurred_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id,sequence),
                UNIQUE(tenant_id,expression_ref,action),
                FOREIGN KEY(tenant_id,expression_ref)
                    REFERENCES lcse_rule_expression(tenant_id,expression_ref) ON DELETE RESTRICT
            )""",
            "ALTER TABLE lcse_rule_expression ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_rule_expression FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_rule_expression_event_head ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_rule_expression_event_head FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_rule_expression_event ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_rule_expression_event FORCE ROW LEVEL SECURITY",
            "DROP POLICY IF EXISTS lcse_rule_expression_tenant_policy ON lcse_rule_expression",
            """CREATE POLICY lcse_rule_expression_tenant_policy ON lcse_rule_expression
                USING(tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK(tenant_id=current_setting('lcse.tenant_id',true))""",
            "DROP POLICY IF EXISTS lcse_rule_expression_event_head_tenant_policy ON lcse_rule_expression_event_head",
            """CREATE POLICY lcse_rule_expression_event_head_tenant_policy ON lcse_rule_expression_event_head
                USING(tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK(tenant_id=current_setting('lcse.tenant_id',true))""",
            "DROP POLICY IF EXISTS lcse_rule_expression_event_tenant_policy ON lcse_rule_expression_event",
            """CREATE POLICY lcse_rule_expression_event_tenant_policy ON lcse_rule_expression_event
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

    def _append_event(self, cursor, tenant_id: str, expression_ref: str,
                      content_digest: str, occurred_at: str) -> None:
        cursor.execute(
            "INSERT INTO lcse_rule_expression_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_rule_expression_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        payload = {"content_digest": content_digest}
        body = {
            "tenant_id": tenant_id, "sequence": sequence, "expression_ref": expression_ref,
            "action": "EXPRESSION_PUBLISHED", "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_rule_expression_event(tenant_id,sequence,expression_ref,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, expression_ref, "EXPRESSION_PUBLISHED",
             previous_hash, event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_rule_expression_event_head SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def register(self, expression_ref: str, document) -> bool:
        if (not isinstance(expression_ref, str) or not expression_ref.strip()
            or len(expression_ref) > 512 or "\x00" in expression_ref
            or not isinstance(document, (
                RuleExpressionDocument, FiniteRuleExpressionV2, FiniteRuleExpressionV3,
            ))):
            raise ValueError("RULE_EXPRESSION_DOCUMENT_REQUIRED")
        body = _document_body(document)
        document_json = _canonical(body)
        content_digest = _document_digest(document)
        if not self.verify_integrity():
            raise ValueError("RULE_EXPRESSION_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        created_at = datetime.now(timezone.utc).isoformat()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                    (tenant_id + ":rule-expression:" + expression_ref,),
                )
                cursor.execute(
                    "SELECT content_digest FROM lcse_rule_expression "
                    "WHERE tenant_id=%s AND expression_ref=%s",
                    (tenant_id, expression_ref),
                )
                old = cursor.fetchone()
                if old is not None:
                    row = self._row_dict(cursor, old)
                    if row["content_digest"] != content_digest:
                        raise ValueError("RULE_EXPRESSION_REF_IMMUTABLE")
                    connection.rollback()
                    return False
                cursor.execute(
                    "INSERT INTO lcse_rule_expression(tenant_id,expression_ref,document_json,content_digest,created_at) "
                    "VALUES(%s,%s,%s::jsonb,%s,%s)",
                    (tenant_id, expression_ref, document_json, content_digest, created_at),
                )
                self._append_event(cursor, tenant_id, expression_ref, content_digest, created_at)
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def resolve(self, expression_ref: str):
        if not self.verify_integrity():
            return None
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT document_json,content_digest FROM lcse_rule_expression "
                    "WHERE tenant_id=%s AND expression_ref=%s",
                    (tenant_id, expression_ref),
                )
                raw = cursor.fetchone()
                if raw is None:
                    return None
                row = self._row_dict(cursor, raw)
                value = self._json_object(row["document_json"])
                document = _document_from_json(_canonical(value))
                if (_canonical(_document_body(document)) != _canonical(value)
                    or _document_digest(document) != row["content_digest"]):
                    return None
                return document
        except (TypeError, ValueError, KeyError, json.JSONDecodeError):
            return None
        finally:
            connection.close()

    def snapshot(self) -> RuleExpressionStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("RULE_EXPRESSION_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT expression_ref,content_digest FROM lcse_rule_expression "
                    "WHERE tenant_id=%s ORDER BY expression_ref", (tenant_id,),
                )
                rows = [self._row_dict(cursor, raw) for raw in cursor.fetchall()]
        finally:
            connection.close()
        # Make snapshot ordering independent of the database collation.
        rows.sort(key=lambda row: row["expression_ref"])
        refs = tuple(row["expression_ref"] for row in rows)
        return RuleExpressionStoreSnapshot(
            refs, digest([(row["expression_ref"], row["content_digest"]) for row in rows]),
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
                    "SELECT expression_ref,document_json,content_digest FROM lcse_rule_expression "
                    "WHERE tenant_id=%s ORDER BY expression_ref", (tenant_id,),
                )
                records = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    value = self._json_object(row["document_json"])
                    document = _document_from_json(_canonical(value))
                    body = _document_body(document)
                    if (_canonical(body) != _canonical(value)
                        or _document_digest(document) != row["content_digest"]):
                        return False
                    records[row["expression_ref"]] = row["content_digest"]

                cursor.execute(
                    "SELECT sequence,expression_ref,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_rule_expression_event WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,),
                )
                events = cursor.fetchall()
                previous_hash = ""
                seen = set()
                for expected, raw in enumerate(events, start=1):
                    row = self._row_dict(cursor, raw)
                    payload = self._json_object(row["payload_json"])
                    if (row["sequence"] != expected or row["previous_hash"] != previous_hash
                        or row["action"] != "EXPRESSION_PUBLISHED"
                        or row["expression_ref"] not in records
                        or row["expression_ref"] in seen
                        or payload.get("content_digest") != records[row["expression_ref"]]):
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": row["sequence"],
                        "expression_ref": row["expression_ref"], "action": row["action"],
                        "previous_hash": row["previous_hash"], "payload": payload,
                        "occurred_at": row["occurred_at"],
                    }
                    if digest(body) != row["event_hash"]:
                        return False
                    seen.add(row["expression_ref"])
                    previous_hash = row["event_hash"]

                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_rule_expression_event_head WHERE tenant_id=%s",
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
                if seen != set(records) or last_sequence != len(events) or last_hash != previous_hash:
                    return False
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            return False
        finally:
            connection.close()
