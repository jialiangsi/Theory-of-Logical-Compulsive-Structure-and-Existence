"""Tenant-isolated PostgreSQL append-only store for signed L0-L4 rules."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .model import CheckStatus
from .postgres_schema import verify_tenant_rls_schema
from .rule_store import (
    RuleStoreSnapshot, _rule_from_json, _receipt_from_json, _integrity_time,
)
from .rules import (
    RuleAuthorityVerifier, RuleConflictChecker, RuleLevel, RuleRecord,
    RulePublicationReceipt, RuleRegistry, RuleRefinementChecker, RuleResolution, RuleStatus,
    _canonical, _rule_body, _aware, rule_ref_for_record,
)


class PostgresRuleStore:
    def __init__(
        self, connection_factory: Callable[[], Any] | None = None, *,
        dsn: str | None = None, tenant_context: Callable[[], str] | None = None,
        authority_verifier: RuleAuthorityVerifier,
        refinement_checker: RuleRefinementChecker | None = None,
        conflict_checker: RuleConflictChecker | None = None,
        initialize_schema: bool = False,
    ):
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_RULE_STORE_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        if not callable(tenant_context):
            raise ValueError("POSTGRES_RULE_TENANT_CONTEXT_REQUIRED")
        if authority_verifier is None:
            raise ValueError("POSTGRES_RULE_AUTHORITY_VERIFIER_REQUIRED")
        if type(initialize_schema) is not bool:
            raise ValueError("POSTGRES_RULE_INITIALIZE_SCHEMA_FLAG_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.authority_verifier = authority_verifier
        self.refinement_checker = refinement_checker
        self.conflict_checker = conflict_checker
        if initialize_schema:
            self.initialize()
        elif not self.verify_schema():
            raise RuntimeError("POSTGRES_RULE_SCHEMA_NOT_READY")

    def _connect(self):
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        return connection

    def _tenant_id(self) -> str:
        value = self.tenant_context()
        if (not isinstance(value, str) or not value or value != value.strip()
            or len(value) > 256 or "\x00" in value):
            raise ValueError("POSTGRES_RULE_TENANT_CONTEXT_INVALID")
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
            raise ValueError("POSTGRES_RULE_JSON_OBJECT_INVALID")
        return parsed

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_rule_record": "lcse_rule_record_tenant_policy",
            "lcse_rule_event_head": "lcse_rule_event_head_tenant_policy",
            "lcse_rule_event": "lcse_rule_event_tenant_policy",
        })

    def initialize(self) -> None:
        statements = (
            """CREATE TABLE IF NOT EXISTS lcse_rule_record (
                tenant_id TEXT NOT NULL, rule_id TEXT NOT NULL, version TEXT NOT NULL,
                rule_json JSONB NOT NULL, rule_digest TEXT NOT NULL,
                receipt_json JSONB NOT NULL, receipt_digest TEXT NOT NULL,
                created_at TEXT NOT NULL, PRIMARY KEY (tenant_id,rule_id,version)
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_rule_event_head (
                tenant_id TEXT PRIMARY KEY, last_sequence BIGINT NOT NULL DEFAULT 0,
                last_hash TEXT NOT NULL DEFAULT ''
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_rule_event (
                tenant_id TEXT NOT NULL, sequence BIGINT NOT NULL CHECK(sequence >= 1),
                rule_id TEXT NOT NULL, version TEXT NOT NULL, action TEXT NOT NULL,
                previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL,
                payload_json JSONB NOT NULL, occurred_at TEXT NOT NULL,
                PRIMARY KEY (tenant_id,sequence),
                UNIQUE (tenant_id,rule_id,version,action),
                FOREIGN KEY (tenant_id,rule_id,version)
                    REFERENCES lcse_rule_record(tenant_id,rule_id,version) ON DELETE RESTRICT
            )""",
            "ALTER TABLE lcse_rule_record ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_rule_record FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_rule_event_head ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_rule_event_head FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_rule_event ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_rule_event FORCE ROW LEVEL SECURITY",
            "DROP POLICY IF EXISTS lcse_rule_record_tenant_policy ON lcse_rule_record",
            """CREATE POLICY lcse_rule_record_tenant_policy ON lcse_rule_record
                USING (tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK (tenant_id=current_setting('lcse.tenant_id',true))""",
            "DROP POLICY IF EXISTS lcse_rule_event_head_tenant_policy ON lcse_rule_event_head",
            """CREATE POLICY lcse_rule_event_head_tenant_policy ON lcse_rule_event_head
                USING (tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK (tenant_id=current_setting('lcse.tenant_id',true))""",
            "DROP POLICY IF EXISTS lcse_rule_event_tenant_policy ON lcse_rule_event",
            """CREATE POLICY lcse_rule_event_tenant_policy ON lcse_rule_event
                USING (tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK (tenant_id=current_setting('lcse.tenant_id',true))""",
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

    def _append_event(self, cursor, tenant_id: str, rule: RuleRecord,
                      rule_digest: str, receipt_digest: str, occurred_at: str) -> None:
        cursor.execute(
            "INSERT INTO lcse_rule_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_rule_event_head WHERE tenant_id=%s FOR UPDATE",
            (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        payload = {"rule_digest": rule_digest, "receipt_digest": receipt_digest}
        body = {
            "tenant_id": tenant_id, "sequence": sequence, "rule_id": rule.rule_id,
            "version": rule.version, "action": "RULE_PUBLISHED",
            "previous_hash": previous_hash, "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_rule_event(tenant_id,sequence,rule_id,version,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, rule.rule_id, rule.version, "RULE_PUBLISHED",
             previous_hash, event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_rule_event_head SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def register(self, rule: RuleRecord, receipt: RulePublicationReceipt, *, now: datetime) -> bool:
        if not self.verify_integrity():
            raise ValueError("POSTGRES_RULE_STORE_INTEGRITY_FAILED")
        validator = RuleRegistry(
            authority_verifier=self.authority_verifier,
            refinement_checker=self.refinement_checker,
            conflict_checker=self.conflict_checker, required_levels=(),
        )
        validator.register(rule, receipt, now=now)
        body = _rule_body(rule)
        rule_json = _canonical(body)
        rule_digest = digest(body)
        receipt_body = asdict(receipt)
        receipt_json = _canonical(receipt_body)
        receipt_digest = digest(receipt_body)
        created_at = datetime.now(timezone.utc).isoformat()
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                    (tenant_id + ":rule:" + rule.rule_id,),
                )
                cursor.execute(
                    "SELECT rule_digest,receipt_digest FROM lcse_rule_record "
                    "WHERE tenant_id=%s AND rule_id=%s AND version=%s",
                    (tenant_id, rule.rule_id, rule.version),
                )
                old = cursor.fetchone()
                if old is not None:
                    row = self._row_dict(cursor, old)
                    if row["rule_digest"] != rule_digest or row["receipt_digest"] != receipt_digest:
                        raise ValueError("RULE_IMMUTABLE_VERSION_CONFLICT")
                    connection.rollback()
                    return False
                cursor.execute(
                    "SELECT rule_json FROM lcse_rule_record WHERE tenant_id=%s AND rule_id=%s",
                    (tenant_id, rule.rule_id),
                )
                for raw in cursor.fetchall():
                    old_rule = _rule_from_json(_canonical(self._json_object(self._row_dict(cursor, raw)["rule_json"])))
                    old_start = _aware(old_rule.effective_at)
                    old_end = _aware(old_rule.expires_at) if old_rule.expires_at else None
                    new_start = _aware(rule.effective_at)
                    new_end = _aware(rule.expires_at) if rule.expires_at else None
                    overlaps = (old_end is None or new_start < old_end) and (new_end is None or old_start < new_end)
                    if overlaps:
                        raise ValueError("RULE_ACTIVE_VERSION_WINDOW_OVERLAP")
                cursor.execute(
                    "INSERT INTO lcse_rule_record(tenant_id,rule_id,version,rule_json,rule_digest,receipt_json,receipt_digest,created_at) "
                    "VALUES(%s,%s,%s,%s::jsonb,%s,%s::jsonb,%s,%s)",
                    (tenant_id, rule.rule_id, rule.version, rule_json, rule_digest,
                     receipt_json, receipt_digest, created_at),
                )
                self._append_event(cursor, tenant_id, rule, rule_digest, receipt_digest, created_at)
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _load_rules(self) -> tuple[tuple[RuleRecord, RulePublicationReceipt], ...]:
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT rule_json,receipt_json FROM lcse_rule_record "
                    "WHERE tenant_id=%s ORDER BY rule_id,version", (tenant_id,),
                )
                rows = cursor.fetchall()
                pairs = tuple(
                    (
                        _rule_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["rule_json"]))),
                        _receipt_from_json(_canonical(self._json_object(self._row_dict(cursor, row)["receipt_json"]))),
                    )
                    for row in rows
                )
                # PostgreSQL's database collation is not guaranteed to match
                # Python's canonical string ordering (notably '_' vs letters).
                return tuple(sorted(
                    pairs, key=lambda item: (item[0].rule_id, item[0].version),
                ))
        finally:
            connection.close()

    def get_rule_with_receipt(
        self, rule_ref: str, rule_version: str, *, now: datetime,
    ) -> tuple[RuleRecord, RulePublicationReceipt] | None:
        """Return an active rule and its verified publication receipt for offline replay."""
        if (
            not isinstance(rule_ref, str) or not rule_ref.startswith("rule:")
            or not isinstance(rule_version, str) or not rule_version.strip()
            or not isinstance(now, datetime) or now.tzinfo is None
        ):
            raise ValueError("POSTGRES_RULE_STORE_LOOKUP_ARGUMENT_INVALID")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_RULE_STORE_INTEGRITY_FAILED")
        current = now.astimezone(timezone.utc)
        for rule, receipt in self._load_rules():
            if rule_ref_for_record(rule) != rule_ref or rule.version != rule_version:
                continue
            if rule.status is not RuleStatus.ACTIVE:
                return None
            if _aware(rule.effective_at) > current:
                return None
            if rule.expires_at and _aware(rule.expires_at) <= current:
                return None
            registry = RuleRegistry(
                authority_verifier=self.authority_verifier,
                refinement_checker=self.refinement_checker,
                conflict_checker=self.conflict_checker,
                required_levels=(),
            )
            registry.register(rule, receipt, now=_integrity_time(receipt))
            return rule, receipt
        return None

    def get_rule(
        self, rule_ref: str, rule_version: str, *, now: datetime,
    ) -> RuleRecord | None:
        """Resolve one immutable rule version by public reference and verify its authority."""
        if (
            not isinstance(rule_ref, str) or not rule_ref.startswith("rule:")
            or not isinstance(rule_version, str) or not rule_version.strip()
            or not isinstance(now, datetime) or now.tzinfo is None
        ):
            raise ValueError("POSTGRES_RULE_STORE_LOOKUP_ARGUMENT_INVALID")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_RULE_STORE_INTEGRITY_FAILED")
        current = now.astimezone(timezone.utc)
        for rule, receipt in self._load_rules():
            if rule_ref_for_record(rule) != rule_ref or rule.version != rule_version:
                continue
            if rule.status is not RuleStatus.ACTIVE:
                return None
            if _aware(rule.effective_at) > current:
                return None
            if rule.expires_at and _aware(rule.expires_at) <= current:
                return None
            registry = RuleRegistry(
                authority_verifier=self.authority_verifier,
                refinement_checker=self.refinement_checker,
                conflict_checker=self.conflict_checker,
                required_levels=(),
            )
            registry.register(rule, receipt, now=_integrity_time(receipt))
            return rule
        return None

    def resolve(self, context: dict[str, str], *, now: datetime,
                required_levels: tuple[RuleLevel, ...] = (RuleLevel.L0, RuleLevel.L1, RuleLevel.L2)) -> RuleResolution:
        if not self.verify_integrity():
            raise ValueError("POSTGRES_RULE_STORE_INTEGRITY_FAILED")
        registry = RuleRegistry(
            authority_verifier=self.authority_verifier,
            refinement_checker=self.refinement_checker,
            conflict_checker=self.conflict_checker, required_levels=required_levels,
        )
        current = now.astimezone(timezone.utc)
        for rule, receipt in self._load_rules():
            if rule.status is not RuleStatus.ACTIVE:
                continue
            if rule.expires_at and _aware(rule.expires_at) <= current:
                continue
            try:
                registry.register(rule, receipt, now=_integrity_time(receipt))
            except ValueError as exc:
                raise ValueError("RULE_STORE_RECORD_INVALID:" + str(exc)) from None
        return registry.resolve(context, now=now)

    def snapshot(self) -> RuleStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("POSTGRES_RULE_STORE_INTEGRITY_FAILED")
        pairs = self._load_rules()
        rules = tuple(item[0] for item in pairs)
        receipts = tuple(item[1] for item in pairs)
        body = {
            "rules": [_rule_body(rule) for rule in rules],
            "publication_receipts": [asdict(receipt) for receipt in receipts],
        }
        return RuleStoreSnapshot(
            rules, digest({**body, "tenant_ref": self._tenant_id()}),
            datetime.now(timezone.utc).isoformat(), receipts, self._tenant_id(),
        )

    def verify_integrity(self) -> bool:
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT rule_id,version,rule_json,rule_digest,receipt_json,receipt_digest "
                    "FROM lcse_rule_record WHERE tenant_id=%s ORDER BY rule_id,version",
                    (tenant_id,),
                )
                records = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    rule_value = self._json_object(row["rule_json"])
                    receipt_value = self._json_object(row["receipt_json"])
                    rule = _rule_from_json(_canonical(rule_value))
                    receipt = _receipt_from_json(_canonical(receipt_value))
                    body, receipt_body = _rule_body(rule), asdict(receipt)
                    if (_canonical(body) != _canonical(rule_value) or digest(body) != row["rule_digest"]
                        or _canonical(receipt_body) != _canonical(receipt_value)
                        or digest(receipt_body) != row["receipt_digest"]
                        or rule.rule_id != row["rule_id"] or rule.version != row["version"]
                        or not self.authority_verifier.verify(receipt, rule, now=_integrity_time(receipt))):
                        return False
                    records[(row["rule_id"], row["version"])] = (row["rule_digest"], row["receipt_digest"])

                cursor.execute(
                    "SELECT sequence,rule_id,version,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_rule_event WHERE tenant_id=%s ORDER BY sequence", (tenant_id,),
                )
                events = cursor.fetchall()
                previous_hash = ""
                seen = set()
                for expected, raw in enumerate(events, start=1):
                    row = self._row_dict(cursor, raw)
                    payload = self._json_object(row["payload_json"])
                    key = (row["rule_id"], row["version"])
                    if (row["sequence"] != expected or row["previous_hash"] != previous_hash
                        or row["action"] != "RULE_PUBLISHED" or key not in records
                        or records[key] != (payload.get("rule_digest"), payload.get("receipt_digest"))
                        or key in seen):
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": row["sequence"],
                        "rule_id": row["rule_id"], "version": row["version"],
                        "action": row["action"], "previous_hash": row["previous_hash"],
                        "payload": payload, "occurred_at": row["occurred_at"],
                    }
                    if digest(body) != row["event_hash"]:
                        return False
                    seen.add(key)
                    previous_hash = row["event_hash"]
                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_rule_event_head WHERE tenant_id=%s",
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
