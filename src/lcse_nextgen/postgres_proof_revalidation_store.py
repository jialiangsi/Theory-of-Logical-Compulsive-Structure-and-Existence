"""Tenant-isolated PostgreSQL proof revalidation store.

Uses transaction-local lcse.tenant_id, FORCE ROW LEVEL SECURITY, row-lock CAS,
immutable proof history, idempotent receipt application, and a per-tenant
hash-chained audit log. The connection factory is injected; psycopg 3 is optional.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import secrets
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .locality import LocalProofRecord
from .proof_revalidation import (
    ProofRevalidationCoordinator, ProofRevalidationOutcome, ProofRevalidationPlan,
    ProofRevalidationReceipt, ProofRevalidationStatus, ProofRevalidationTask,
    ProofRevalidationVerifier,
)
from .postgres_schema import verify_tenant_rls_schema
from .proof_revalidation_store import (
    ProofRevalidationTaskRecord, _canonical, _outcome_from_dict, _outcome_to_dict,
    _plan_from_dict, _plan_to_dict, _proof_from_dict, _proof_to_dict,
    _receipt_from_dict, _receipt_to_dict, _task_from_dict, _task_to_dict,
)


@dataclass(frozen=True)
class ProofRevalidationLease:
    task_id: str
    owner_id: str
    fencing_token: int
    lease_expires_at: str
    heartbeat_at: str
    lease_token: str = field(repr=False)


@dataclass(frozen=True)
class LeasedProofRevalidationTask:
    task_record: ProofRevalidationTaskRecord
    lease: ProofRevalidationLease
    plan_id: str = ""


class PostgresProofRevalidationStore:
    def __init__(
        self, connection_factory: Callable[[], Any] | None = None, *,
        dsn: str | None = None, tenant_context: Callable[[], str] | None = None,
        initialize_schema: bool = False, require_worker_lease: bool = False,
    ):
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_PROOF_REVALIDATION_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        if not callable(tenant_context):
            raise ValueError("POSTGRES_PROOF_REVALIDATION_TENANT_CONTEXT_REQUIRED")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        if type(initialize_schema) is not bool or type(require_worker_lease) is not bool:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_INITIALIZE_SCHEMA_FLAG_INVALID")
        self.require_worker_lease = require_worker_lease
        if initialize_schema:
            self.initialize()
        elif not self.verify_schema():
            raise RuntimeError("POSTGRES_PROOF_REVALIDATION_SCHEMA_NOT_READY")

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
            raise ValueError("POSTGRES_PROOF_REVALIDATION_TENANT_INVALID")
        return tenant_id

    @staticmethod
    def _set_tenant(cursor, tenant_id: str) -> None:
        cursor.execute("SELECT set_config('lcse.tenant_id', %s, true)", (tenant_id,))

    @staticmethod
    def _row_dict(cursor, row) -> dict[str, Any]:
        if isinstance(row, Mapping):
            return dict(row)
        names = [
            item.name if hasattr(item, "name") else item[0]
            for item in cursor.description
        ]
        return dict(zip(names, row))

    @staticmethod
    def _json_object(value: Any) -> dict[str, Any]:
        parsed = json.loads(value) if isinstance(value, str) else value
        if not isinstance(parsed, dict):
            raise ValueError("POSTGRES_PROOF_REVALIDATION_JSON_OBJECT_INVALID")
        return parsed

    def verify_schema(self) -> bool:
        if not verify_tenant_rls_schema(self.connection_factory, {
            "lcse_proof_revalidation_plan": "lcse_proof_revalidation_plan_tenant_policy",
            "lcse_proof_revalidation_proof": "lcse_proof_revalidation_proof_tenant_policy",
            "lcse_proof_revalidation_task": "lcse_proof_revalidation_task_tenant_policy",
            "lcse_proof_revalidation_receipt": "lcse_proof_revalidation_receipt_tenant_policy",
            "lcse_proof_revalidation_event_head": "lcse_proof_revalidation_event_head_tenant_policy",
            "lcse_proof_revalidation_event": "lcse_proof_revalidation_event_tenant_policy",
            "lcse_proof_revalidation_lease": "lcse_proof_revalidation_lease_tenant_policy",
            "lcse_proof_revalidation_lease_event_head": "lcse_proof_revalidation_lease_event_head_tenant_policy",
            "lcse_proof_revalidation_lease_event": "lcse_proof_revalidation_lease_event_tenant_policy",
        }):
            return False
        connection = self.connection_factory()
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT convalidated,pg_get_constraintdef(oid) "
                    "FROM pg_constraint WHERE conrelid=to_regclass(%s) AND conname=%s AND contype='c'",
                    ("lcse_proof_revalidation_lease", "lcse_proof_revalidation_lease_runtime_shape_ck"),
                )
                row = cursor.fetchone()
                if row is None:
                    return False
                definition = row[1]
                return bool(
                    row[0] and isinstance(definition, str)
                    and "owner_id" in definition
                    and "lease_expires_at" in definition
                    and "heartbeat_at" in definition
                )
        finally:
            connection.close()

    def initialize(self) -> None:
        tenant_id = self._tenant_id()
        statements = (
            """CREATE TABLE IF NOT EXISTS lcse_proof_revalidation_plan (
                tenant_id TEXT NOT NULL,
                plan_id TEXT NOT NULL,
                plan_digest TEXT NOT NULL,
                plan_json JSONB NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id, plan_id)
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_proof_revalidation_proof (
                tenant_id TEXT NOT NULL,
                proof_ref TEXT NOT NULL,
                proof_digest TEXT NOT NULL,
                proof_json JSONB NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id, proof_ref)
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_proof_revalidation_task (
                tenant_id TEXT NOT NULL,
                task_id TEXT NOT NULL,
                plan_id TEXT NOT NULL,
                proof_ref TEXT NOT NULL,
                version INTEGER NOT NULL CHECK(version >= 1),
                status TEXT NOT NULL,
                task_json JSONB NOT NULL,
                receipt_digest TEXT NOT NULL DEFAULT '',
                outcome_json JSONB,
                outcome_digest TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id, task_id),
                FOREIGN KEY(tenant_id, plan_id)
                    REFERENCES lcse_proof_revalidation_plan(tenant_id, plan_id) ON DELETE RESTRICT,
                FOREIGN KEY(tenant_id, proof_ref)
                    REFERENCES lcse_proof_revalidation_proof(tenant_id, proof_ref) ON DELETE RESTRICT
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_proof_revalidation_receipt (
                tenant_id TEXT NOT NULL,
                receipt_digest TEXT NOT NULL,
                task_id TEXT NOT NULL,
                receipt_json JSONB NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id, receipt_digest),
                FOREIGN KEY(tenant_id, task_id)
                    REFERENCES lcse_proof_revalidation_task(tenant_id, task_id) ON DELETE RESTRICT
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_proof_revalidation_event_head (
                tenant_id TEXT PRIMARY KEY,
                last_sequence BIGINT NOT NULL DEFAULT 0,
                last_hash TEXT NOT NULL DEFAULT ''
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_proof_revalidation_event (
                tenant_id TEXT NOT NULL,
                sequence BIGINT NOT NULL,
                event_type TEXT NOT NULL,
                plan_id TEXT NOT NULL,
                task_id TEXT NOT NULL DEFAULT '',
                previous_hash TEXT NOT NULL,
                event_hash TEXT NOT NULL,
                payload_json JSONB NOT NULL,
                occurred_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id, sequence),
                FOREIGN KEY(tenant_id, plan_id)
                    REFERENCES lcse_proof_revalidation_plan(tenant_id, plan_id) ON DELETE RESTRICT
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_proof_revalidation_lease (
                tenant_id TEXT NOT NULL, task_id TEXT NOT NULL, owner_id TEXT NOT NULL,
                fencing_token BIGINT NOT NULL CHECK(fencing_token >= 1),
                lease_token_digest TEXT NOT NULL CHECK (lease_token_digest ~ '^[0-9a-f]{64}$'),
                lease_expires_at TEXT NOT NULL, heartbeat_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id,task_id),
                CONSTRAINT lcse_proof_revalidation_lease_runtime_shape_ck CHECK (
                    length(btrim(owner_id)) > 0
                    AND lease_expires_at::timestamptz > heartbeat_at::timestamptz
                ),
                FOREIGN KEY(tenant_id,task_id)
                    REFERENCES lcse_proof_revalidation_task(tenant_id,task_id) ON DELETE RESTRICT
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_proof_revalidation_lease_event_head (
                tenant_id TEXT PRIMARY KEY, last_sequence BIGINT NOT NULL DEFAULT 0,
                last_hash TEXT NOT NULL DEFAULT ''
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_proof_revalidation_lease_event (
                tenant_id TEXT NOT NULL, sequence BIGINT NOT NULL CHECK(sequence >= 1),
                plan_id TEXT NOT NULL, task_id TEXT NOT NULL,
                event_type TEXT NOT NULL CHECK(event_type IN ('TASK_LEASED','TASK_LEASE_RENEWED')),
                previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL,
                payload_json JSONB NOT NULL, occurred_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id,sequence),
                FOREIGN KEY(tenant_id,plan_id)
                    REFERENCES lcse_proof_revalidation_plan(tenant_id,plan_id) ON DELETE RESTRICT,
                FOREIGN KEY(tenant_id,task_id)
                    REFERENCES lcse_proof_revalidation_task(tenant_id,task_id) ON DELETE RESTRICT
            )""",
            "CREATE INDEX IF NOT EXISTS ix_lcse_revalidation_task_status ON lcse_proof_revalidation_task(tenant_id,status,updated_at)",
            "ALTER TABLE lcse_proof_revalidation_plan ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_plan FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_proof ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_proof FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_task ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_task FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_receipt ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_receipt FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_event_head ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_event_head FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_event ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_event FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease_event_head ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease_event_head FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease_event ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease_event FORCE ROW LEVEL SECURITY",
        )
        tables = (
            "lcse_proof_revalidation_plan", "lcse_proof_revalidation_proof",
            "lcse_proof_revalidation_task", "lcse_proof_revalidation_receipt",
            "lcse_proof_revalidation_event_head", "lcse_proof_revalidation_event",
            "lcse_proof_revalidation_lease", "lcse_proof_revalidation_lease_event_head",
            "lcse_proof_revalidation_lease_event",
        )
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                for statement in statements:
                    cursor.execute(statement)
                for table in tables:
                    policy = table + "_tenant_policy"
                    cursor.execute(f"DROP POLICY IF EXISTS {policy} ON {table}")
                    cursor.execute(
                        f"CREATE POLICY {policy} ON {table} "
                        "USING (tenant_id = current_setting('lcse.tenant_id', true)) "
                        "WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))"
                    )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _append_event(
        self, cursor, *, tenant_id: str, event_type: str, plan_id: str,
        task_id: str = "", payload: dict[str, Any], occurred_at: str,
    ) -> None:
        cursor.execute(
            "INSERT INTO lcse_proof_revalidation_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING",
            (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_proof_revalidation_event_head "
            "WHERE tenant_id=%s FOR UPDATE",
            (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        body = {
            "tenant_id": tenant_id, "sequence": sequence, "event_type": event_type,
            "plan_id": plan_id, "task_id": task_id, "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_proof_revalidation_event "
            "(tenant_id,sequence,event_type,plan_id,task_id,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, event_type, plan_id, task_id, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_proof_revalidation_event_head SET last_sequence=%s,last_hash=%s "
            "WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def _append_lease_event(
        self, cursor, *, tenant_id: str, plan_id: str, task_id: str,
        event_type: str, payload: dict[str, Any], occurred_at: str,
    ) -> None:
        cursor.execute(
            "INSERT INTO lcse_proof_revalidation_lease_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_proof_revalidation_lease_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        body = {
            "tenant_id": tenant_id, "sequence": sequence, "plan_id": plan_id,
            "task_id": task_id, "event_type": event_type,
            "previous_hash": previous_hash, "payload": payload,
            "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_proof_revalidation_lease_event"
            "(tenant_id,sequence,plan_id,task_id,event_type,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, plan_id, task_id, event_type, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_proof_revalidation_lease_event_head "
            "SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    @staticmethod
    def _lease_parameters(worker_id: str, limit: int, lease_seconds: int) -> None:
        if (not isinstance(worker_id, str) or not worker_id or worker_id != worker_id.strip()
            or len(worker_id) > 256 or "\x00" in worker_id):
            raise ValueError("PROOF_REVALIDATION_WORKER_ID_INVALID")
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("PROOF_REVALIDATION_LEASE_LIMIT_INVALID")
        if type(lease_seconds) is not int or not 1 <= lease_seconds <= 86400:
            raise ValueError("PROOF_REVALIDATION_LEASE_DURATION_INVALID")

    def claim_tasks(
        self, worker_id: str, *, limit: int = 1, lease_seconds: int = 60,
        now: datetime | None = None,
    ) -> tuple[LeasedProofRevalidationTask, ...]:
        self._lease_parameters(worker_id, limit, lease_seconds)
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("PROOF_REVALIDATION_LEASE_NOW_MUST_BE_AWARE")
        now = now.astimezone(timezone.utc)
        now_text = now.isoformat()
        expires_text = (now + timedelta(seconds=lease_seconds)).isoformat()
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        claimed = []
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT t.task_id,t.plan_id,t.version,t.status,t.task_json,t.receipt_digest,"
                    "t.outcome_json,t.outcome_digest,t.created_at,t.updated_at,"
                    "l.owner_id AS lease_owner_id,l.fencing_token AS lease_fencing_token,"
                    "l.lease_expires_at AS old_lease_expires_at "
                    "FROM lcse_proof_revalidation_task t "
                    "LEFT JOIN lcse_proof_revalidation_lease l "
                    "ON l.tenant_id=t.tenant_id AND l.task_id=t.task_id "
                    "WHERE t.tenant_id=%s AND t.status='PENDING' "
                    "AND (l.task_id IS NULL OR l.lease_expires_at <= %s) "
                    "ORDER BY t.created_at,t.task_id LIMIT %s FOR UPDATE OF t SKIP LOCKED",
                    (tenant_id, now_text, limit),
                )
                rows = [self._row_dict(cursor, raw) for raw in cursor.fetchall()]
                for row in rows:
                    previous_expiry = row["old_lease_expires_at"] or ""
                    lease_token = secrets.token_urlsafe(32)
                    lease_token_digest = digest({"lease_token": lease_token})
                    if row["lease_fencing_token"] is None:
                        fencing_token = 1
                        cursor.execute(
                            "INSERT INTO lcse_proof_revalidation_lease"
                            "(tenant_id,task_id,owner_id,fencing_token,lease_token_digest,lease_expires_at,heartbeat_at) "
                            "VALUES(%s,%s,%s,%s,%s,%s,%s)",
                            (tenant_id, row["task_id"], worker_id, fencing_token,
                             lease_token_digest, expires_text, now_text),
                        )
                    else:
                        fencing_token = row["lease_fencing_token"] + 1
                        cursor.execute(
                            "UPDATE lcse_proof_revalidation_lease SET owner_id=%s,fencing_token=%s,"
                            "lease_token_digest=%s,lease_expires_at=%s,heartbeat_at=%s "
                            "WHERE tenant_id=%s AND task_id=%s AND lease_expires_at<=%s",
                            (worker_id, fencing_token, lease_token_digest, expires_text, now_text,
                             tenant_id, row["task_id"], now_text),
                        )
                        if cursor.rowcount != 1:
                            raise ValueError("PROOF_REVALIDATION_LEASE_CLAIM_RACE")
                    lease = ProofRevalidationLease(
                        row["task_id"], worker_id, fencing_token, expires_text, now_text, lease_token,
                    )
                    self._append_lease_event(
                        cursor, tenant_id=tenant_id, plan_id=row["plan_id"],
                        task_id=row["task_id"], event_type="TASK_LEASED",
                        payload={
                            "owner_id": worker_id, "fencing_token": fencing_token,
                            "lease_token_digest": lease_token_digest,
                            "lease_expires_at": expires_text, "heartbeat_at": now_text,
                            "previous_lease_expires_at": previous_expiry,
                        }, occurred_at=now_text,
                    )
                    task = _task_from_dict(self._json_object(row["task_json"]))
                    task_record = ProofRevalidationTaskRecord(
                        task, row["status"], row["version"], row["receipt_digest"], None,
                    )
                    claimed.append(LeasedProofRevalidationTask(task_record, lease, row["plan_id"]))
            connection.commit()
            return tuple(claimed)
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def renew_lease(
        self, lease: ProofRevalidationLease, *, lease_seconds: int = 60,
        now: datetime | None = None,
    ) -> ProofRevalidationLease:
        if not isinstance(lease, ProofRevalidationLease):
            raise ValueError("PROOF_REVALIDATION_LEASE_INVALID")
        self._lease_parameters(lease.owner_id, 1, lease_seconds)
        if (type(lease.fencing_token) is not int or lease.fencing_token < 1
            or not isinstance(lease.lease_token, str) or len(lease.lease_token) < 32):
            raise ValueError("PROOF_REVALIDATION_LEASE_FENCING_TOKEN_INVALID")
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("PROOF_REVALIDATION_LEASE_NOW_MUST_BE_AWARE")
        now = now.astimezone(timezone.utc)
        now_text = now.isoformat()
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT l.owner_id,l.fencing_token,l.lease_token_digest,l.lease_expires_at,l.heartbeat_at,t.plan_id,t.status "
                    "FROM lcse_proof_revalidation_lease l JOIN lcse_proof_revalidation_task t "
                    "ON t.tenant_id=l.tenant_id AND t.task_id=l.task_id "
                    "WHERE l.tenant_id=%s AND l.task_id=%s FOR UPDATE OF l",
                    (tenant_id, lease.task_id),
                )
                raw = cursor.fetchone()
                if raw is None:
                    raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")
                row = self._row_dict(cursor, raw)
                old_expiry = datetime.fromisoformat(row["lease_expires_at"].replace("Z", "+00:00"))
                old_heartbeat = datetime.fromisoformat(row["heartbeat_at"].replace("Z", "+00:00"))
                if (row["status"] != "PENDING" or row["owner_id"] != lease.owner_id
                    or row["fencing_token"] != lease.fencing_token
                    or row["lease_token_digest"] != digest({"lease_token": lease.lease_token})
                    or old_expiry <= now or old_heartbeat >= now):
                    raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")
                new_expiry = max(
                    now + timedelta(seconds=lease_seconds),
                    old_expiry + timedelta(seconds=1),
                ).isoformat()
                cursor.execute(
                    "UPDATE lcse_proof_revalidation_lease SET lease_expires_at=%s,heartbeat_at=%s "
                    "WHERE tenant_id=%s AND task_id=%s AND owner_id=%s AND fencing_token=%s "
                    "AND lease_expires_at>%s",
                    (new_expiry, now_text, tenant_id, lease.task_id,
                     lease.owner_id, lease.fencing_token, now_text),
                )
                if cursor.rowcount != 1:
                    raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")
                self._append_lease_event(
                    cursor, tenant_id=tenant_id, plan_id=row["plan_id"],
                    task_id=lease.task_id, event_type="TASK_LEASE_RENEWED",
                    payload={
                        "owner_id": lease.owner_id, "fencing_token": lease.fencing_token,
                        "lease_token_digest": row["lease_token_digest"],
                        "lease_expires_at": new_expiry, "heartbeat_at": now_text,
                        "previous_lease_expires_at": row["lease_expires_at"],
                    }, occurred_at=now_text,
                )
            connection.commit()
            return ProofRevalidationLease(
                lease.task_id, lease.owner_id, lease.fencing_token, new_expiry, now_text,
                lease.lease_token,
            )
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def register_plan(
        self, plan: ProofRevalidationPlan, proofs: tuple[LocalProofRecord, ...], *,
        now: datetime | None = None,
    ) -> bool:
        tenant_id = self._tenant_id()
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_NOW_MUST_BE_AWARE")
        if not isinstance(plan, ProofRevalidationPlan) or plan.validate():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_PLAN_INVALID")
        if plan.new_scope.tenant_ref != tenant_id:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_PLAN_TENANT_MISMATCH")
        if not isinstance(proofs, tuple) or any(not isinstance(proof, LocalProofRecord) for proof in proofs):
            raise ValueError("POSTGRES_PROOF_REVALIDATION_PROOFS_INVALID")
        proof_refs = [proof.proof_ref for proof in proofs]
        if len(proof_refs) != len(set(proof_refs)):
            raise ValueError("POSTGRES_PROOF_REVALIDATION_DUPLICATE_PROOF")
        for proof in proofs:
            if proof.validate() or proof.scope.tenant_ref != tenant_id:
                raise ValueError("POSTGRES_PROOF_REVALIDATION_PROOF_TENANT_OR_SCHEMA_INVALID")
        required_refs = {task.proof_ref for task in plan.tasks} | set(plan.retained_old_scope_proof_refs)
        if set(proof_refs) != required_refs:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_PROOFS_DO_NOT_MATCH_PLAN")
        proof_by_ref = {proof.proof_ref: proof for proof in proofs}
        for task in plan.tasks:
            if proof_by_ref[task.proof_ref].scope.scope_digest != task.old_scope_digest:
                raise ValueError("POSTGRES_PROOF_REVALIDATION_HISTORICAL_SCOPE_MISMATCH")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")

        created_at = now.astimezone(timezone.utc).isoformat()
        plan_value = _plan_to_dict(plan)
        plan_json = _canonical(plan_value)
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                    (tenant_id + ":" + plan.plan_id,),
                )
                cursor.execute(
                    "SELECT plan_digest,plan_json FROM lcse_proof_revalidation_plan "
                    "WHERE tenant_id=%s AND plan_id=%s",
                    (tenant_id, plan.plan_id),
                )
                existing = cursor.fetchone()
                if existing is not None:
                    row = self._row_dict(cursor, existing)
                    stored_plan = _plan_from_dict(self._json_object(row["plan_json"]))
                    if (row["plan_digest"] == plan.plan_digest
                        and _canonical(stored_plan.body()) == _canonical(plan.body())):
                        for proof in proofs:
                            cursor.execute(
                                "SELECT proof_digest,proof_json FROM lcse_proof_revalidation_proof "
                                "WHERE tenant_id=%s AND proof_ref=%s",
                                (tenant_id, proof.proof_ref),
                            )
                            stored = self._row_dict(cursor, cursor.fetchone())
                            proof_value = _proof_to_dict(proof)
                            if stored["proof_digest"] != digest(proof_value) or _canonical(self._json_object(stored["proof_json"])) != _canonical(proof_value):
                                raise ValueError("POSTGRES_PROOF_REVALIDATION_PROOF_IMMUTABLE_CONFLICT")
                        connection.rollback()
                        return False
                    raise ValueError("POSTGRES_PROOF_REVALIDATION_PLAN_IMMUTABLE_CONFLICT")

                for proof in proofs:
                    proof_value = _proof_to_dict(proof)
                    cursor.execute(
                        "INSERT INTO lcse_proof_revalidation_proof "
                        "(tenant_id,proof_ref,proof_digest,proof_json,created_at) "
                        "VALUES(%s,%s,%s,%s::jsonb,%s) ON CONFLICT(tenant_id,proof_ref) DO NOTHING",
                        (tenant_id, proof.proof_ref, digest(proof_value), _canonical(proof_value), created_at),
                    )
                    cursor.execute(
                        "SELECT proof_digest,proof_json FROM lcse_proof_revalidation_proof "
                        "WHERE tenant_id=%s AND proof_ref=%s",
                        (tenant_id, proof.proof_ref),
                    )
                    stored = self._row_dict(cursor, cursor.fetchone())
                    if stored["proof_digest"] != digest(proof_value) or _canonical(self._json_object(stored["proof_json"])) != _canonical(proof_value):
                        raise ValueError("POSTGRES_PROOF_REVALIDATION_PROOF_IMMUTABLE_CONFLICT")

                cursor.execute(
                    "INSERT INTO lcse_proof_revalidation_plan(tenant_id,plan_id,plan_digest,plan_json,created_at) "
                    "VALUES(%s,%s,%s,%s::jsonb,%s)",
                    (tenant_id, plan.plan_id, plan.plan_digest, plan_json, created_at),
                )
                for task in plan.tasks:
                    cursor.execute(
                        "INSERT INTO lcse_proof_revalidation_task "
                        "(tenant_id,task_id,plan_id,proof_ref,version,status,task_json,created_at,updated_at) "
                        "VALUES(%s,%s,%s,%s,1,'PENDING',%s::jsonb,%s,%s)",
                        (tenant_id, task.task_id, plan.plan_id, task.proof_ref,
                         _canonical(_task_to_dict(task)), created_at, created_at),
                    )
                self._append_event(
                    cursor, tenant_id=tenant_id, event_type="PLAN_REGISTERED", plan_id=plan.plan_id,
                    payload={
                        "plan_digest": plan.plan_digest,
                        "task_ids": [task.task_id for task in plan.tasks],
                        "proof_refs": sorted(proof_refs),
                    },
                    occurred_at=created_at,
                )
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def apply_receipt(
        self, plan_id: str, task_id: str, receipt: ProofRevalidationReceipt,
        verifier: ProofRevalidationVerifier, *, expected_version: int,
        lease: ProofRevalidationLease | None = None,
        now: datetime | None = None,
    ) -> ProofRevalidationOutcome:
        tenant_id = self._tenant_id()
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_NOW_MUST_BE_AWARE")
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_EXPECTED_VERSION_INVALID")
        if not isinstance(receipt, ProofRevalidationReceipt) or receipt.validate():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_RECEIPT_INVALID")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")

        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT * FROM lcse_proof_revalidation_task "
                    "WHERE tenant_id=%s AND plan_id=%s AND task_id=%s FOR UPDATE",
                    (tenant_id, plan_id, task_id),
                )
                raw_task = cursor.fetchone()
                if raw_task is None:
                    raise KeyError("POSTGRES_PROOF_REVALIDATION_TASK_NOT_FOUND")
                task_row = self._row_dict(cursor, raw_task)
                if task_row["status"] != "PENDING":
                    if task_row["receipt_digest"] == receipt.receipt_digest:
                        cursor.execute(
                            "SELECT task_id,receipt_json FROM lcse_proof_revalidation_receipt "
                            "WHERE tenant_id=%s AND receipt_digest=%s",
                            (tenant_id, receipt.receipt_digest),
                        )
                        raw_stored_receipt = cursor.fetchone()
                        if raw_stored_receipt is None:
                            raise ValueError("POSTGRES_PROOF_REVALIDATION_REPLAY_RECEIPT_MISSING")
                        stored_receipt = self._row_dict(cursor, raw_stored_receipt)
                        if (stored_receipt["task_id"] != task_id
                            or _canonical(self._json_object(stored_receipt["receipt_json"]))
                            != _canonical(_receipt_to_dict(receipt))):
                            raise ValueError("POSTGRES_PROOF_REVALIDATION_REPLAY_RECEIPT_MISMATCH")
                        cursor.execute(
                            "SELECT plan_json FROM lcse_proof_revalidation_plan "
                            "WHERE tenant_id=%s AND plan_id=%s",
                            (tenant_id, plan_id),
                        )
                        raw_plan = cursor.fetchone()
                        if raw_plan is None:
                            raise ValueError("POSTGRES_PROOF_REVALIDATION_REPLAY_REFERENCE_MISSING")
                        plan_row = self._row_dict(cursor, raw_plan)
                        cursor.execute(
                            "SELECT proof_json FROM lcse_proof_revalidation_proof "
                            "WHERE tenant_id=%s AND proof_ref=%s",
                            (tenant_id, task_row["proof_ref"]),
                        )
                        raw_proof = cursor.fetchone()
                        if raw_proof is None:
                            raise ValueError("POSTGRES_PROOF_REVALIDATION_REPLAY_REFERENCE_MISSING")
                        proof_row = self._row_dict(cursor, raw_proof)
                        plan = _plan_from_dict(self._json_object(plan_row["plan_json"]))
                        task = _task_from_dict(self._json_object(task_row["task_json"]))
                        proof = _proof_from_dict(self._json_object(proof_row["proof_json"]))
                        issued_at = datetime.fromisoformat(receipt.issued_at.replace("Z", "+00:00"))
                        verified_outcome = ProofRevalidationCoordinator.apply_receipt(
                            plan, task, proof, receipt, verifier, now=issued_at,
                        )
                        outcome = _outcome_from_dict(self._json_object(task_row["outcome_json"]))
                        if verified_outcome != outcome:
                            raise ValueError("POSTGRES_PROOF_REVALIDATION_REPLAY_OUTCOME_MISMATCH")
                        connection.rollback()
                        return outcome
                    raise ValueError("POSTGRES_PROOF_REVALIDATION_TASK_ALREADY_TERMINAL")
                if task_row["version"] != expected_version:
                    raise ValueError("POSTGRES_PROOF_REVALIDATION_TASK_STALE_VERSION")
                if self.require_worker_lease and lease is None:
                    raise ValueError("PROOF_REVALIDATION_WORKER_LEASE_REQUIRED")
                if lease is not None or self.require_worker_lease:
                    if (not isinstance(lease, ProofRevalidationLease)
                        or lease.task_id != task_id or type(lease.fencing_token) is not int
                        or lease.fencing_token < 1):
                        raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")
                    cursor.execute(
                        "SELECT owner_id,fencing_token,lease_token_digest,lease_expires_at FROM lcse_proof_revalidation_lease "
                        "WHERE tenant_id=%s AND task_id=%s FOR UPDATE",
                        (tenant_id, task_id),
                    )
                    raw_lease = cursor.fetchone()
                    if raw_lease is None:
                        raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")
                    lease_row = self._row_dict(cursor, raw_lease)
                    lease_expiry = datetime.fromisoformat(
                        lease_row["lease_expires_at"].replace("Z", "+00:00")
                    )
                    if (lease_row["owner_id"] != lease.owner_id
                        or lease_row["fencing_token"] != lease.fencing_token
                        or lease_row["lease_token_digest"] != digest({"lease_token": lease.lease_token})
                        or lease_expiry <= now.astimezone(timezone.utc)):
                        raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")

                cursor.execute(
                    "SELECT plan_json FROM lcse_proof_revalidation_plan WHERE tenant_id=%s AND plan_id=%s",
                    (tenant_id, plan_id),
                )
                plan_row = self._row_dict(cursor, cursor.fetchone())
                cursor.execute(
                    "SELECT proof_json FROM lcse_proof_revalidation_proof WHERE tenant_id=%s AND proof_ref=%s",
                    (tenant_id, task_row["proof_ref"]),
                )
                proof_row = self._row_dict(cursor, cursor.fetchone())
                plan = _plan_from_dict(self._json_object(plan_row["plan_json"]))
                task = _task_from_dict(self._json_object(task_row["task_json"]))
                proof = _proof_from_dict(self._json_object(proof_row["proof_json"]))
                outcome = ProofRevalidationCoordinator.apply_receipt(
                    plan, task, proof, receipt, verifier, now=now,
                )

                receipt_value = _receipt_to_dict(receipt)
                cursor.execute(
                    "INSERT INTO lcse_proof_revalidation_receipt "
                    "(tenant_id,receipt_digest,task_id,receipt_json,created_at) "
                    "VALUES(%s,%s,%s,%s::jsonb,%s) ON CONFLICT(tenant_id,receipt_digest) DO NOTHING",
                    (tenant_id, receipt.receipt_digest, task_id, _canonical(receipt_value),
                     now.astimezone(timezone.utc).isoformat()),
                )
                cursor.execute(
                    "SELECT task_id,receipt_json FROM lcse_proof_revalidation_receipt "
                    "WHERE tenant_id=%s AND receipt_digest=%s",
                    (tenant_id, receipt.receipt_digest),
                )
                stored_receipt = self._row_dict(cursor, cursor.fetchone())
                if stored_receipt["task_id"] != task_id or _canonical(self._json_object(stored_receipt["receipt_json"])) != _canonical(receipt_value):
                    raise ValueError("POSTGRES_PROOF_REVALIDATION_RECEIPT_IMMUTABLE_CONFLICT")

                if outcome.new_proof is not None:
                    new_proof = outcome.new_proof
                    proof_value = _proof_to_dict(new_proof)
                    cursor.execute(
                        "INSERT INTO lcse_proof_revalidation_proof "
                        "(tenant_id,proof_ref,proof_digest,proof_json,created_at) "
                        "VALUES(%s,%s,%s,%s::jsonb,%s) ON CONFLICT(tenant_id,proof_ref) DO NOTHING",
                        (tenant_id, new_proof.proof_ref, digest(proof_value), _canonical(proof_value),
                         now.astimezone(timezone.utc).isoformat()),
                    )
                    cursor.execute(
                        "SELECT proof_digest,proof_json FROM lcse_proof_revalidation_proof "
                        "WHERE tenant_id=%s AND proof_ref=%s",
                        (tenant_id, new_proof.proof_ref),
                    )
                    stored_proof = self._row_dict(cursor, cursor.fetchone())
                    if stored_proof["proof_digest"] != digest(proof_value) or _canonical(self._json_object(stored_proof["proof_json"])) != _canonical(proof_value):
                        raise ValueError("POSTGRES_PROOF_REVALIDATION_NEW_PROOF_IMMUTABLE_CONFLICT")

                outcome_value = _outcome_to_dict(outcome)
                outcome_digest = digest(outcome_value)
                updated_at = now.astimezone(timezone.utc).isoformat()
                cursor.execute(
                    "UPDATE lcse_proof_revalidation_task SET version=version+1,status=%s,receipt_digest=%s,"
                    "outcome_json=%s::jsonb,outcome_digest=%s,updated_at=%s "
                    "WHERE tenant_id=%s AND task_id=%s AND version=%s AND status='PENDING'",
                    (receipt.status.value, receipt.receipt_digest, _canonical(outcome_value),
                     outcome_digest, updated_at, tenant_id, task_id, expected_version),
                )
                if cursor.rowcount != 1:
                    raise ValueError("POSTGRES_PROOF_REVALIDATION_TASK_STALE_VERSION")
                self._append_event(
                    cursor, tenant_id=tenant_id, event_type="RECEIPT_APPLIED",
                    plan_id=plan_id, task_id=task_id,
                    payload={
                        "receipt_digest": receipt.receipt_digest,
                        "outcome_digest": outcome_digest,
                        "status": receipt.status.value,
                        "new_proof_ref": outcome.new_proof.proof_ref if outcome.new_proof else "",
                    },
                    occurred_at=updated_at,
                )
            connection.commit()
            return outcome
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_plan(self, plan_id: str) -> ProofRevalidationPlan | None:
        tenant_id = self._tenant_id()
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT plan_json FROM lcse_proof_revalidation_plan "
                    "WHERE tenant_id=%s AND plan_id=%s", (tenant_id, plan_id),
                )
                raw = cursor.fetchone()
                if raw is None:
                    return None
                return _plan_from_dict(self._json_object(self._row_dict(cursor, raw)["plan_json"]))
        finally:
            connection.close()

    def get_task_record(self, task_id: str) -> ProofRevalidationTaskRecord | None:
        tenant_id = self._tenant_id()
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT task_json,status,version,receipt_digest,outcome_json "
                    "FROM lcse_proof_revalidation_task WHERE tenant_id=%s AND task_id=%s",
                    (tenant_id, task_id),
                )
                row = cursor.fetchone()
                if row is None:
                    return None
                value = self._row_dict(cursor, row)
                outcome = _outcome_from_dict(self._json_object(value["outcome_json"])) if value["outcome_json"] else None
                return ProofRevalidationTaskRecord(
                    _task_from_dict(self._json_object(value["task_json"])), value["status"],
                    value["version"], value["receipt_digest"], outcome,
                )
        finally:
            connection.close()

    def get_proof(self, proof_ref: str) -> LocalProofRecord | None:
        tenant_id = self._tenant_id()
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT proof_json FROM lcse_proof_revalidation_proof "
                    "WHERE tenant_id=%s AND proof_ref=%s",
                    (tenant_id, proof_ref),
                )
                row = cursor.fetchone()
                if row is None:
                    return None
                return _proof_from_dict(self._json_object(self._row_dict(cursor, row)["proof_json"]))
        finally:
            connection.close()

    def verify_integrity(
        self, receipt_verifier: ProofRevalidationVerifier | None = None,
    ) -> bool:
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute("SELECT plan_id,plan_digest,plan_json FROM lcse_proof_revalidation_plan WHERE tenant_id=%s ORDER BY plan_id", (tenant_id,))
                plan_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                plans = {}
                for row in plan_rows:
                    plan = _plan_from_dict(self._json_object(row["plan_json"]))
                    if plan.validate() or plan.plan_id != row["plan_id"] or plan.plan_digest != row["plan_digest"] or plan.new_scope.tenant_ref != tenant_id:
                        return False
                    plans[plan.plan_id] = plan

                cursor.execute("SELECT proof_ref,proof_digest,proof_json FROM lcse_proof_revalidation_proof WHERE tenant_id=%s ORDER BY proof_ref", (tenant_id,))
                proof_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                proofs = {}
                for row in proof_rows:
                    value = self._json_object(row["proof_json"])
                    proof = _proof_from_dict(value)
                    if proof.validate() or proof.scope.tenant_ref != tenant_id or proof.proof_ref != row["proof_ref"] or digest(value) != row["proof_digest"]:
                        return False
                    proofs[proof.proof_ref] = proof

                cursor.execute("SELECT receipt_digest,task_id,receipt_json FROM lcse_proof_revalidation_receipt WHERE tenant_id=%s ORDER BY receipt_digest", (tenant_id,))
                receipt_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                receipts = {}
                for row in receipt_rows:
                    receipt = _receipt_from_dict(self._json_object(row["receipt_json"]))
                    if receipt.validate() or receipt.receipt_digest != row["receipt_digest"]:
                        return False
                    receipts[receipt.receipt_digest] = (row["task_id"], receipt)

                cursor.execute("SELECT * FROM lcse_proof_revalidation_task WHERE tenant_id=%s ORDER BY task_id", (tenant_id,))
                task_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                tasks = {}
                task_rows_by_id = {}
                referenced_proofs = set()
                referenced_receipts = set()
                expected_tasks = {
                    task.task_id: (plan.plan_id, task)
                    for plan in plans.values() for task in plan.tasks
                }
                if len(expected_tasks) != sum(len(plan.tasks) for plan in plans.values()):
                    return False
                for plan in plans.values():
                    referenced_proofs.update(plan.retained_old_scope_proof_refs)
                for row in task_rows:
                    task = _task_from_dict(self._json_object(row["task_json"]))
                    plan = plans.get(row["plan_id"])
                    proof = proofs.get(row["proof_ref"])
                    if (task.validate() or task.task_id != row["task_id"] or plan is None or proof is None
                        or task not in plan.tasks or task.task_id not in expected_tasks
                        or expected_tasks[task.task_id][0] != row["plan_id"]
                        or task.proof_ref != row["proof_ref"]
                        or task.old_scope_digest != proof.scope.scope_digest
                        or task.new_scope_digest != plan.new_scope.scope_digest
                        or row["version"] != (1 if row["status"] == "PENDING" else 2) or row["status"] not in ("PENDING", "PASS", "FAIL", "INCONCLUSIVE")):
                        return False
                    referenced_proofs.add(task.proof_ref)
                    if row["status"] == "PENDING":
                        if row["receipt_digest"] or row["outcome_json"] is not None or row["outcome_digest"]:
                            return False
                    else:
                        receipt_item = receipts.get(row["receipt_digest"])
                        if receipt_item is None or receipt_item[0] != task.task_id:
                            return False
                        receipt = receipt_item[1]
                        if (receipt.task_id != task.task_id or receipt.proof_ref != proof.proof_ref
                            or receipt.new_scope_digest != plan.new_scope.scope_digest or receipt.status.value != row["status"]):
                            return False
                        if receipt_verifier is not None:
                            applied_at = datetime.fromisoformat(row["updated_at"].replace("Z", "+00:00"))
                            if not receipt_verifier.verify(receipt, task, proof, plan.new_scope, now=applied_at):
                                return False
                        referenced_receipts.add(row["receipt_digest"])
                        outcome_value = self._json_object(row["outcome_json"])
                        outcome = _outcome_from_dict(outcome_value)
                        if (outcome.validate() or digest(outcome_value) != row["outcome_digest"]
                            or outcome.plan_id != plan.plan_id or outcome.task_id != task.task_id
                            or outcome.status.value != row["status"] or outcome.historical_proof_ref != proof.proof_ref
                            or outcome.receipt_digest != row["receipt_digest"]):
                            return False
                        if outcome.new_proof is not None:
                            if outcome.new_proof.proof_ref not in proofs:
                                return False
                            referenced_proofs.add(outcome.new_proof.proof_ref)
                    tasks[task.task_id] = task
                    task_rows_by_id[task.task_id] = row

                if set(tasks) != set(expected_tasks) or set(proofs) != referenced_proofs or set(receipts) != referenced_receipts:
                    return False

                cursor.execute("SELECT sequence,event_type,plan_id,task_id,previous_hash,event_hash,payload_json,occurred_at FROM lcse_proof_revalidation_event WHERE tenant_id=%s ORDER BY sequence", (tenant_id,))
                event_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                previous_hash = ""
                registered_plans = set()
                applied_tasks = set()
                for expected_sequence, row in enumerate(event_rows, 1):
                    payload = self._json_object(row["payload_json"])
                    body = {
                        "tenant_id": tenant_id, "sequence": row["sequence"],
                        "event_type": row["event_type"], "plan_id": row["plan_id"],
                        "task_id": row["task_id"], "previous_hash": row["previous_hash"],
                        "payload": payload, "occurred_at": row["occurred_at"],
                    }
                    if (row["sequence"] != expected_sequence or row["previous_hash"] != previous_hash
                        or digest(body) != row["event_hash"] or row["plan_id"] not in plans):
                        return False
                    if row["event_type"] == "PLAN_REGISTERED":
                        plan = plans[row["plan_id"]]
                        expected_payload = {
                            "plan_digest": plan.plan_digest,
                            "task_ids": [task.task_id for task in plan.tasks],
                            "proof_refs": sorted(
                                {task.proof_ref for task in plan.tasks}
                                | set(plan.retained_old_scope_proof_refs)
                            ),
                        }
                        if row["task_id"] or row["plan_id"] in registered_plans or payload != expected_payload:
                            return False
                        registered_plans.add(row["plan_id"])
                    elif row["event_type"] == "RECEIPT_APPLIED":
                        task_row = task_rows_by_id.get(row["task_id"])
                        if (not row["task_id"] or row["task_id"] in applied_tasks
                            or task_row is None or task_row["status"] == "PENDING"
                            or task_row["plan_id"] != row["plan_id"]
                            or row["occurred_at"] != task_row["updated_at"]):
                            return False
                        outcome = _outcome_from_dict(self._json_object(task_row["outcome_json"]))
                        expected_payload = {
                            "receipt_digest": task_row["receipt_digest"],
                            "outcome_digest": task_row["outcome_digest"],
                            "status": task_row["status"],
                            "new_proof_ref": outcome.new_proof.proof_ref if outcome.new_proof else "",
                        }
                        if payload != expected_payload:
                            return False
                        applied_tasks.add(row["task_id"])
                    else:
                        return False
                    previous_hash = row["event_hash"]
                terminal_tasks = {task_id for task_id, row in task_rows_by_id.items() if row["status"] != "PENDING"}
                if registered_plans != set(plans) or applied_tasks != terminal_tasks:
                    return False

                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_proof_revalidation_event_head WHERE tenant_id=%s",
                    (tenant_id,),
                )
                head_row = cursor.fetchone()
                head = self._row_dict(cursor, head_row) if head_row else {"last_sequence": 0, "last_hash": ""}
                if head["last_sequence"] != len(event_rows) or head["last_hash"] != previous_hash:
                    return False

                cursor.execute(
                    "SELECT task_id,owner_id,fencing_token,lease_token_digest,lease_expires_at,heartbeat_at "
                    "FROM lcse_proof_revalidation_lease WHERE tenant_id=%s ORDER BY task_id",
                    (tenant_id,),
                )
                lease_rows = [self._row_dict(cursor, raw) for raw in cursor.fetchall()]
                leases = {}
                for row in lease_rows:
                    if (row["task_id"] not in task_rows_by_id
                        or not isinstance(row["owner_id"], str) or not row["owner_id"]
                        or type(row["fencing_token"]) is not int or row["fencing_token"] < 1):
                        return False
                    expiry = datetime.fromisoformat(row["lease_expires_at"].replace("Z", "+00:00"))
                    heartbeat = datetime.fromisoformat(row["heartbeat_at"].replace("Z", "+00:00"))
                    if expiry <= heartbeat:
                        return False
                    leases[row["task_id"]] = {
                        "owner_id": row["owner_id"], "fencing_token": row["fencing_token"],
                        "lease_token_digest": row["lease_token_digest"],
                        "lease_expires_at": row["lease_expires_at"],
                        "heartbeat_at": row["heartbeat_at"],
                    }

                cursor.execute(
                    "SELECT sequence,plan_id,task_id,event_type,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_proof_revalidation_lease_event WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,),
                )
                lease_event_rows = [self._row_dict(cursor, raw) for raw in cursor.fetchall()]
                lease_previous_hash = ""
                lease_state = {}
                for expected_sequence, row in enumerate(lease_event_rows, 1):
                    payload = self._json_object(row["payload_json"])
                    task_row = task_rows_by_id.get(row["task_id"])
                    if (row["sequence"] != expected_sequence or row["previous_hash"] != lease_previous_hash
                        or task_row is None or task_row["plan_id"] != row["plan_id"]
                        or payload.get("heartbeat_at") != row["occurred_at"]):
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": row["sequence"],
                        "plan_id": row["plan_id"], "task_id": row["task_id"],
                        "event_type": row["event_type"], "previous_hash": row["previous_hash"],
                        "payload": payload, "occurred_at": row["occurred_at"],
                    }
                    if digest(body) != row["event_hash"]:
                        return False
                    owner = payload.get("owner_id")
                    token = payload.get("fencing_token")
                    token_digest = payload.get("lease_token_digest")
                    expires_text = payload.get("lease_expires_at")
                    heartbeat_text = payload.get("heartbeat_at")
                    previous_expiry = payload.get("previous_lease_expires_at")
                    if (not isinstance(owner, str) or not owner or type(token) is not int or token < 1
                        or not isinstance(token_digest, str) or len(token_digest) != 64
                        or any(ch not in "0123456789abcdef" for ch in token_digest)
                        or not isinstance(expires_text, str) or not isinstance(heartbeat_text, str)
                        or not isinstance(previous_expiry, str)):
                        return False
                    expires = datetime.fromisoformat(expires_text.replace("Z", "+00:00"))
                    heartbeat = datetime.fromisoformat(heartbeat_text.replace("Z", "+00:00"))
                    if expires <= heartbeat:
                        return False
                    prior = lease_state.get(row["task_id"])
                    if row["event_type"] == "TASK_LEASED":
                        if prior is None:
                            if token != 1 or previous_expiry != "":
                                return False
                        elif (token != prior["fencing_token"] + 1
                            or token_digest == prior["lease_token_digest"]
                            or previous_expiry != prior["lease_expires_at"]
                            or datetime.fromisoformat(previous_expiry.replace("Z", "+00:00")) > heartbeat):
                            return False
                    elif row["event_type"] == "TASK_LEASE_RENEWED":
                        if (prior is None or token != prior["fencing_token"]
                            or owner != prior["owner_id"]
                            or token_digest != prior["lease_token_digest"]
                            or previous_expiry != prior["lease_expires_at"]
                            or datetime.fromisoformat(prior["heartbeat_at"].replace("Z", "+00:00")) >= heartbeat
                            or datetime.fromisoformat(prior["lease_expires_at"].replace("Z", "+00:00")) <= heartbeat
                            or expires <= datetime.fromisoformat(previous_expiry.replace("Z", "+00:00"))):
                            return False
                    else:
                        return False
                    lease_state[row["task_id"]] = {
                        "owner_id": owner, "fencing_token": token,
                        "lease_token_digest": token_digest,
                        "lease_expires_at": expires_text, "heartbeat_at": heartbeat_text,
                    }
                    lease_previous_hash = row["event_hash"]

                if set(lease_state) != set(leases):
                    return False
                for task_id, lease_value in leases.items():
                    if lease_state.get(task_id) != lease_value:
                        return False
                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_proof_revalidation_lease_event_head "
                    "WHERE tenant_id=%s", (tenant_id,),
                )
                raw_lease_head = cursor.fetchone()
                lease_head = self._row_dict(cursor, raw_lease_head) if raw_lease_head else {
                    "last_sequence": 0, "last_hash": "",
                }
                if (lease_head["last_sequence"] != len(lease_event_rows)
                    or lease_head["last_hash"] != lease_previous_hash):
                    return False
                connection.commit()
                return True
        except Exception:
            connection.rollback()
            return False
        finally:
            connection.close()
),
                lease_expires_at TEXT NOT NULL, heartbeat_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id,task_id),
                CONSTRAINT lcse_proof_revalidation_lease_runtime_shape_ck CHECK (
                    length(btrim(owner_id)) > 0
                    AND lease_expires_at::timestamptz > heartbeat_at::timestamptz
                ),
                FOREIGN KEY(tenant_id,task_id)
                    REFERENCES lcse_proof_revalidation_task(tenant_id,task_id) ON DELETE RESTRICT
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_proof_revalidation_lease_event_head (
                tenant_id TEXT PRIMARY KEY, last_sequence BIGINT NOT NULL DEFAULT 0,
                last_hash TEXT NOT NULL DEFAULT ''
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_proof_revalidation_lease_event (
                tenant_id TEXT NOT NULL, sequence BIGINT NOT NULL CHECK(sequence >= 1),
                plan_id TEXT NOT NULL, task_id TEXT NOT NULL,
                event_type TEXT NOT NULL CHECK(event_type IN ('TASK_LEASED','TASK_LEASE_RENEWED')),
                previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL,
                payload_json JSONB NOT NULL, occurred_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id,sequence),
                FOREIGN KEY(tenant_id,plan_id)
                    REFERENCES lcse_proof_revalidation_plan(tenant_id,plan_id) ON DELETE RESTRICT,
                FOREIGN KEY(tenant_id,task_id)
                    REFERENCES lcse_proof_revalidation_task(tenant_id,task_id) ON DELETE RESTRICT
            )""",
            "CREATE INDEX IF NOT EXISTS ix_lcse_revalidation_task_status ON lcse_proof_revalidation_task(tenant_id,status,updated_at)",
            "ALTER TABLE lcse_proof_revalidation_plan ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_plan FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_proof ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_proof FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_task ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_task FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_receipt ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_receipt FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_event_head ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_event_head FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_event ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_event FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease_event_head ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease_event_head FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease_event ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_proof_revalidation_lease_event FORCE ROW LEVEL SECURITY",
        )
        tables = (
            "lcse_proof_revalidation_plan", "lcse_proof_revalidation_proof",
            "lcse_proof_revalidation_task", "lcse_proof_revalidation_receipt",
            "lcse_proof_revalidation_event_head", "lcse_proof_revalidation_event",
            "lcse_proof_revalidation_lease", "lcse_proof_revalidation_lease_event_head",
            "lcse_proof_revalidation_lease_event",
        )
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                for statement in statements:
                    cursor.execute(statement)
                for table in tables:
                    policy = table + "_tenant_policy"
                    cursor.execute(f"DROP POLICY IF EXISTS {policy} ON {table}")
                    cursor.execute(
                        f"CREATE POLICY {policy} ON {table} "
                        "USING (tenant_id = current_setting('lcse.tenant_id', true)) "
                        "WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))"
                    )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _append_event(
        self, cursor, *, tenant_id: str, event_type: str, plan_id: str,
        task_id: str = "", payload: dict[str, Any], occurred_at: str,
    ) -> None:
        cursor.execute(
            "INSERT INTO lcse_proof_revalidation_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING",
            (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_proof_revalidation_event_head "
            "WHERE tenant_id=%s FOR UPDATE",
            (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        body = {
            "tenant_id": tenant_id, "sequence": sequence, "event_type": event_type,
            "plan_id": plan_id, "task_id": task_id, "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_proof_revalidation_event "
            "(tenant_id,sequence,event_type,plan_id,task_id,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, event_type, plan_id, task_id, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_proof_revalidation_event_head SET last_sequence=%s,last_hash=%s "
            "WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def _append_lease_event(
        self, cursor, *, tenant_id: str, plan_id: str, task_id: str,
        event_type: str, payload: dict[str, Any], occurred_at: str,
    ) -> None:
        cursor.execute(
            "INSERT INTO lcse_proof_revalidation_lease_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_proof_revalidation_lease_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        body = {
            "tenant_id": tenant_id, "sequence": sequence, "plan_id": plan_id,
            "task_id": task_id, "event_type": event_type,
            "previous_hash": previous_hash, "payload": payload,
            "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_proof_revalidation_lease_event"
            "(tenant_id,sequence,plan_id,task_id,event_type,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, plan_id, task_id, event_type, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_proof_revalidation_lease_event_head "
            "SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    @staticmethod
    def _lease_parameters(worker_id: str, limit: int, lease_seconds: int) -> None:
        if (not isinstance(worker_id, str) or not worker_id or worker_id != worker_id.strip()
            or len(worker_id) > 256 or "\x00" in worker_id):
            raise ValueError("PROOF_REVALIDATION_WORKER_ID_INVALID")
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("PROOF_REVALIDATION_LEASE_LIMIT_INVALID")
        if type(lease_seconds) is not int or not 1 <= lease_seconds <= 86400:
            raise ValueError("PROOF_REVALIDATION_LEASE_DURATION_INVALID")

    def claim_tasks(
        self, worker_id: str, *, limit: int = 1, lease_seconds: int = 60,
        now: datetime | None = None,
    ) -> tuple[LeasedProofRevalidationTask, ...]:
        self._lease_parameters(worker_id, limit, lease_seconds)
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("PROOF_REVALIDATION_LEASE_NOW_MUST_BE_AWARE")
        now = now.astimezone(timezone.utc)
        now_text = now.isoformat()
        expires_text = (now + timedelta(seconds=lease_seconds)).isoformat()
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        claimed = []
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT t.task_id,t.plan_id,t.version,t.status,t.task_json,t.receipt_digest,"
                    "t.outcome_json,t.outcome_digest,t.created_at,t.updated_at,"
                    "l.owner_id AS lease_owner_id,l.fencing_token AS lease_fencing_token,"
                    "l.lease_expires_at AS old_lease_expires_at "
                    "FROM lcse_proof_revalidation_task t "
                    "LEFT JOIN lcse_proof_revalidation_lease l "
                    "ON l.tenant_id=t.tenant_id AND l.task_id=t.task_id "
                    "WHERE t.tenant_id=%s AND t.status='PENDING' "
                    "AND (l.task_id IS NULL OR l.lease_expires_at <= %s) "
                    "ORDER BY t.created_at,t.task_id LIMIT %s FOR UPDATE OF t SKIP LOCKED",
                    (tenant_id, now_text, limit),
                )
                rows = [self._row_dict(cursor, raw) for raw in cursor.fetchall()]
                for row in rows:
                    previous_expiry = row["old_lease_expires_at"] or ""
                    lease_token = secrets.token_urlsafe(32)
                    lease_token_digest = digest({"lease_token": lease_token})
                    if row["lease_fencing_token"] is None:
                        fencing_token = 1
                        cursor.execute(
                            "INSERT INTO lcse_proof_revalidation_lease"
                            "(tenant_id,task_id,owner_id,fencing_token,lease_token_digest,lease_expires_at,heartbeat_at) "
                            "VALUES(%s,%s,%s,%s,%s,%s,%s)",
                            (tenant_id, row["task_id"], worker_id, fencing_token,
                             lease_token_digest, expires_text, now_text),
                        )
                    else:
                        fencing_token = row["lease_fencing_token"] + 1
                        cursor.execute(
                            "UPDATE lcse_proof_revalidation_lease SET owner_id=%s,fencing_token=%s,"
                            "lease_token_digest=%s,lease_expires_at=%s,heartbeat_at=%s "
                            "WHERE tenant_id=%s AND task_id=%s AND lease_expires_at<=%s",
                            (worker_id, fencing_token, lease_token_digest, expires_text, now_text,
                             tenant_id, row["task_id"], now_text),
                        )
                        if cursor.rowcount != 1:
                            raise ValueError("PROOF_REVALIDATION_LEASE_CLAIM_RACE")
                    lease = ProofRevalidationLease(
                        row["task_id"], worker_id, fencing_token, expires_text, now_text, lease_token,
                    )
                    self._append_lease_event(
                        cursor, tenant_id=tenant_id, plan_id=row["plan_id"],
                        task_id=row["task_id"], event_type="TASK_LEASED",
                        payload={
                            "owner_id": worker_id, "fencing_token": fencing_token,
                            "lease_token_digest": lease_token_digest,
                            "lease_expires_at": expires_text, "heartbeat_at": now_text,
                            "previous_lease_expires_at": previous_expiry,
                        }, occurred_at=now_text,
                    )
                    task = _task_from_dict(self._json_object(row["task_json"]))
                    task_record = ProofRevalidationTaskRecord(
                        task, row["status"], row["version"], row["receipt_digest"], None,
                    )
                    claimed.append(LeasedProofRevalidationTask(task_record, lease, row["plan_id"]))
            connection.commit()
            return tuple(claimed)
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def renew_lease(
        self, lease: ProofRevalidationLease, *, lease_seconds: int = 60,
        now: datetime | None = None,
    ) -> ProofRevalidationLease:
        if not isinstance(lease, ProofRevalidationLease):
            raise ValueError("PROOF_REVALIDATION_LEASE_INVALID")
        self._lease_parameters(lease.owner_id, 1, lease_seconds)
        if (type(lease.fencing_token) is not int or lease.fencing_token < 1
            or not isinstance(lease.lease_token, str) or len(lease.lease_token) < 32):
            raise ValueError("PROOF_REVALIDATION_LEASE_FENCING_TOKEN_INVALID")
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("PROOF_REVALIDATION_LEASE_NOW_MUST_BE_AWARE")
        now = now.astimezone(timezone.utc)
        now_text = now.isoformat()
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT l.owner_id,l.fencing_token,l.lease_token_digest,l.lease_expires_at,l.heartbeat_at,t.plan_id,t.status "
                    "FROM lcse_proof_revalidation_lease l JOIN lcse_proof_revalidation_task t "
                    "ON t.tenant_id=l.tenant_id AND t.task_id=l.task_id "
                    "WHERE l.tenant_id=%s AND l.task_id=%s FOR UPDATE OF l",
                    (tenant_id, lease.task_id),
                )
                raw = cursor.fetchone()
                if raw is None:
                    raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")
                row = self._row_dict(cursor, raw)
                old_expiry = datetime.fromisoformat(row["lease_expires_at"].replace("Z", "+00:00"))
                old_heartbeat = datetime.fromisoformat(row["heartbeat_at"].replace("Z", "+00:00"))
                if (row["status"] != "PENDING" or row["owner_id"] != lease.owner_id
                    or row["fencing_token"] != lease.fencing_token
                    or row["lease_token_digest"] != digest({"lease_token": lease.lease_token})
                    or old_expiry <= now or old_heartbeat >= now):
                    raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")
                new_expiry = max(
                    now + timedelta(seconds=lease_seconds),
                    old_expiry + timedelta(seconds=1),
                ).isoformat()
                cursor.execute(
                    "UPDATE lcse_proof_revalidation_lease SET lease_expires_at=%s,heartbeat_at=%s "
                    "WHERE tenant_id=%s AND task_id=%s AND owner_id=%s AND fencing_token=%s "
                    "AND lease_expires_at>%s",
                    (new_expiry, now_text, tenant_id, lease.task_id,
                     lease.owner_id, lease.fencing_token, now_text),
                )
                if cursor.rowcount != 1:
                    raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")
                self._append_lease_event(
                    cursor, tenant_id=tenant_id, plan_id=row["plan_id"],
                    task_id=lease.task_id, event_type="TASK_LEASE_RENEWED",
                    payload={
                        "owner_id": lease.owner_id, "fencing_token": lease.fencing_token,
                        "lease_token_digest": row["lease_token_digest"],
                        "lease_expires_at": new_expiry, "heartbeat_at": now_text,
                        "previous_lease_expires_at": row["lease_expires_at"],
                    }, occurred_at=now_text,
                )
            connection.commit()
            return ProofRevalidationLease(
                lease.task_id, lease.owner_id, lease.fencing_token, new_expiry, now_text,
                lease.lease_token,
            )
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def register_plan(
        self, plan: ProofRevalidationPlan, proofs: tuple[LocalProofRecord, ...], *,
        now: datetime | None = None,
    ) -> bool:
        tenant_id = self._tenant_id()
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_NOW_MUST_BE_AWARE")
        if not isinstance(plan, ProofRevalidationPlan) or plan.validate():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_PLAN_INVALID")
        if plan.new_scope.tenant_ref != tenant_id:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_PLAN_TENANT_MISMATCH")
        if not isinstance(proofs, tuple) or any(not isinstance(proof, LocalProofRecord) for proof in proofs):
            raise ValueError("POSTGRES_PROOF_REVALIDATION_PROOFS_INVALID")
        proof_refs = [proof.proof_ref for proof in proofs]
        if len(proof_refs) != len(set(proof_refs)):
            raise ValueError("POSTGRES_PROOF_REVALIDATION_DUPLICATE_PROOF")
        for proof in proofs:
            if proof.validate() or proof.scope.tenant_ref != tenant_id:
                raise ValueError("POSTGRES_PROOF_REVALIDATION_PROOF_TENANT_OR_SCHEMA_INVALID")
        required_refs = {task.proof_ref for task in plan.tasks} | set(plan.retained_old_scope_proof_refs)
        if set(proof_refs) != required_refs:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_PROOFS_DO_NOT_MATCH_PLAN")
        proof_by_ref = {proof.proof_ref: proof for proof in proofs}
        for task in plan.tasks:
            if proof_by_ref[task.proof_ref].scope.scope_digest != task.old_scope_digest:
                raise ValueError("POSTGRES_PROOF_REVALIDATION_HISTORICAL_SCOPE_MISMATCH")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")

        created_at = now.astimezone(timezone.utc).isoformat()
        plan_value = _plan_to_dict(plan)
        plan_json = _canonical(plan_value)
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                    (tenant_id + ":" + plan.plan_id,),
                )
                cursor.execute(
                    "SELECT plan_digest,plan_json FROM lcse_proof_revalidation_plan "
                    "WHERE tenant_id=%s AND plan_id=%s",
                    (tenant_id, plan.plan_id),
                )
                existing = cursor.fetchone()
                if existing is not None:
                    row = self._row_dict(cursor, existing)
                    stored_plan = _plan_from_dict(self._json_object(row["plan_json"]))
                    if (row["plan_digest"] == plan.plan_digest
                        and _canonical(stored_plan.body()) == _canonical(plan.body())):
                        for proof in proofs:
                            cursor.execute(
                                "SELECT proof_digest,proof_json FROM lcse_proof_revalidation_proof "
                                "WHERE tenant_id=%s AND proof_ref=%s",
                                (tenant_id, proof.proof_ref),
                            )
                            stored = self._row_dict(cursor, cursor.fetchone())
                            proof_value = _proof_to_dict(proof)
                            if stored["proof_digest"] != digest(proof_value) or _canonical(self._json_object(stored["proof_json"])) != _canonical(proof_value):
                                raise ValueError("POSTGRES_PROOF_REVALIDATION_PROOF_IMMUTABLE_CONFLICT")
                        connection.rollback()
                        return False
                    raise ValueError("POSTGRES_PROOF_REVALIDATION_PLAN_IMMUTABLE_CONFLICT")

                for proof in proofs:
                    proof_value = _proof_to_dict(proof)
                    cursor.execute(
                        "INSERT INTO lcse_proof_revalidation_proof "
                        "(tenant_id,proof_ref,proof_digest,proof_json,created_at) "
                        "VALUES(%s,%s,%s,%s::jsonb,%s) ON CONFLICT(tenant_id,proof_ref) DO NOTHING",
                        (tenant_id, proof.proof_ref, digest(proof_value), _canonical(proof_value), created_at),
                    )
                    cursor.execute(
                        "SELECT proof_digest,proof_json FROM lcse_proof_revalidation_proof "
                        "WHERE tenant_id=%s AND proof_ref=%s",
                        (tenant_id, proof.proof_ref),
                    )
                    stored = self._row_dict(cursor, cursor.fetchone())
                    if stored["proof_digest"] != digest(proof_value) or _canonical(self._json_object(stored["proof_json"])) != _canonical(proof_value):
                        raise ValueError("POSTGRES_PROOF_REVALIDATION_PROOF_IMMUTABLE_CONFLICT")

                cursor.execute(
                    "INSERT INTO lcse_proof_revalidation_plan(tenant_id,plan_id,plan_digest,plan_json,created_at) "
                    "VALUES(%s,%s,%s,%s::jsonb,%s)",
                    (tenant_id, plan.plan_id, plan.plan_digest, plan_json, created_at),
                )
                for task in plan.tasks:
                    cursor.execute(
                        "INSERT INTO lcse_proof_revalidation_task "
                        "(tenant_id,task_id,plan_id,proof_ref,version,status,task_json,created_at,updated_at) "
                        "VALUES(%s,%s,%s,%s,1,'PENDING',%s::jsonb,%s,%s)",
                        (tenant_id, task.task_id, plan.plan_id, task.proof_ref,
                         _canonical(_task_to_dict(task)), created_at, created_at),
                    )
                self._append_event(
                    cursor, tenant_id=tenant_id, event_type="PLAN_REGISTERED", plan_id=plan.plan_id,
                    payload={
                        "plan_digest": plan.plan_digest,
                        "task_ids": [task.task_id for task in plan.tasks],
                        "proof_refs": sorted(proof_refs),
                    },
                    occurred_at=created_at,
                )
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def apply_receipt(
        self, plan_id: str, task_id: str, receipt: ProofRevalidationReceipt,
        verifier: ProofRevalidationVerifier, *, expected_version: int,
        lease: ProofRevalidationLease | None = None,
        now: datetime | None = None,
    ) -> ProofRevalidationOutcome:
        tenant_id = self._tenant_id()
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_NOW_MUST_BE_AWARE")
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_EXPECTED_VERSION_INVALID")
        if not isinstance(receipt, ProofRevalidationReceipt) or receipt.validate():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_RECEIPT_INVALID")
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")

        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT * FROM lcse_proof_revalidation_task "
                    "WHERE tenant_id=%s AND plan_id=%s AND task_id=%s FOR UPDATE",
                    (tenant_id, plan_id, task_id),
                )
                raw_task = cursor.fetchone()
                if raw_task is None:
                    raise KeyError("POSTGRES_PROOF_REVALIDATION_TASK_NOT_FOUND")
                task_row = self._row_dict(cursor, raw_task)
                if task_row["status"] != "PENDING":
                    if task_row["receipt_digest"] == receipt.receipt_digest:
                        cursor.execute(
                            "SELECT task_id,receipt_json FROM lcse_proof_revalidation_receipt "
                            "WHERE tenant_id=%s AND receipt_digest=%s",
                            (tenant_id, receipt.receipt_digest),
                        )
                        raw_stored_receipt = cursor.fetchone()
                        if raw_stored_receipt is None:
                            raise ValueError("POSTGRES_PROOF_REVALIDATION_REPLAY_RECEIPT_MISSING")
                        stored_receipt = self._row_dict(cursor, raw_stored_receipt)
                        if (stored_receipt["task_id"] != task_id
                            or _canonical(self._json_object(stored_receipt["receipt_json"]))
                            != _canonical(_receipt_to_dict(receipt))):
                            raise ValueError("POSTGRES_PROOF_REVALIDATION_REPLAY_RECEIPT_MISMATCH")
                        cursor.execute(
                            "SELECT plan_json FROM lcse_proof_revalidation_plan "
                            "WHERE tenant_id=%s AND plan_id=%s",
                            (tenant_id, plan_id),
                        )
                        raw_plan = cursor.fetchone()
                        if raw_plan is None:
                            raise ValueError("POSTGRES_PROOF_REVALIDATION_REPLAY_REFERENCE_MISSING")
                        plan_row = self._row_dict(cursor, raw_plan)
                        cursor.execute(
                            "SELECT proof_json FROM lcse_proof_revalidation_proof "
                            "WHERE tenant_id=%s AND proof_ref=%s",
                            (tenant_id, task_row["proof_ref"]),
                        )
                        raw_proof = cursor.fetchone()
                        if raw_proof is None:
                            raise ValueError("POSTGRES_PROOF_REVALIDATION_REPLAY_REFERENCE_MISSING")
                        proof_row = self._row_dict(cursor, raw_proof)
                        plan = _plan_from_dict(self._json_object(plan_row["plan_json"]))
                        task = _task_from_dict(self._json_object(task_row["task_json"]))
                        proof = _proof_from_dict(self._json_object(proof_row["proof_json"]))
                        issued_at = datetime.fromisoformat(receipt.issued_at.replace("Z", "+00:00"))
                        verified_outcome = ProofRevalidationCoordinator.apply_receipt(
                            plan, task, proof, receipt, verifier, now=issued_at,
                        )
                        outcome = _outcome_from_dict(self._json_object(task_row["outcome_json"]))
                        if verified_outcome != outcome:
                            raise ValueError("POSTGRES_PROOF_REVALIDATION_REPLAY_OUTCOME_MISMATCH")
                        connection.rollback()
                        return outcome
                    raise ValueError("POSTGRES_PROOF_REVALIDATION_TASK_ALREADY_TERMINAL")
                if task_row["version"] != expected_version:
                    raise ValueError("POSTGRES_PROOF_REVALIDATION_TASK_STALE_VERSION")
                if self.require_worker_lease and lease is None:
                    raise ValueError("PROOF_REVALIDATION_WORKER_LEASE_REQUIRED")
                if lease is not None or self.require_worker_lease:
                    if (not isinstance(lease, ProofRevalidationLease)
                        or lease.task_id != task_id or type(lease.fencing_token) is not int
                        or lease.fencing_token < 1):
                        raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")
                    cursor.execute(
                        "SELECT owner_id,fencing_token,lease_token_digest,lease_expires_at FROM lcse_proof_revalidation_lease "
                        "WHERE tenant_id=%s AND task_id=%s FOR UPDATE",
                        (tenant_id, task_id),
                    )
                    raw_lease = cursor.fetchone()
                    if raw_lease is None:
                        raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")
                    lease_row = self._row_dict(cursor, raw_lease)
                    lease_expiry = datetime.fromisoformat(
                        lease_row["lease_expires_at"].replace("Z", "+00:00")
                    )
                    if (lease_row["owner_id"] != lease.owner_id
                        or lease_row["fencing_token"] != lease.fencing_token
                        or lease_row["lease_token_digest"] != digest({"lease_token": lease.lease_token})
                        or lease_expiry <= now.astimezone(timezone.utc)):
                        raise ValueError("PROOF_REVALIDATION_LEASE_FENCED")

                cursor.execute(
                    "SELECT plan_json FROM lcse_proof_revalidation_plan WHERE tenant_id=%s AND plan_id=%s",
                    (tenant_id, plan_id),
                )
                plan_row = self._row_dict(cursor, cursor.fetchone())
                cursor.execute(
                    "SELECT proof_json FROM lcse_proof_revalidation_proof WHERE tenant_id=%s AND proof_ref=%s",
                    (tenant_id, task_row["proof_ref"]),
                )
                proof_row = self._row_dict(cursor, cursor.fetchone())
                plan = _plan_from_dict(self._json_object(plan_row["plan_json"]))
                task = _task_from_dict(self._json_object(task_row["task_json"]))
                proof = _proof_from_dict(self._json_object(proof_row["proof_json"]))
                outcome = ProofRevalidationCoordinator.apply_receipt(
                    plan, task, proof, receipt, verifier, now=now,
                )

                receipt_value = _receipt_to_dict(receipt)
                cursor.execute(
                    "INSERT INTO lcse_proof_revalidation_receipt "
                    "(tenant_id,receipt_digest,task_id,receipt_json,created_at) "
                    "VALUES(%s,%s,%s,%s::jsonb,%s) ON CONFLICT(tenant_id,receipt_digest) DO NOTHING",
                    (tenant_id, receipt.receipt_digest, task_id, _canonical(receipt_value),
                     now.astimezone(timezone.utc).isoformat()),
                )
                cursor.execute(
                    "SELECT task_id,receipt_json FROM lcse_proof_revalidation_receipt "
                    "WHERE tenant_id=%s AND receipt_digest=%s",
                    (tenant_id, receipt.receipt_digest),
                )
                stored_receipt = self._row_dict(cursor, cursor.fetchone())
                if stored_receipt["task_id"] != task_id or _canonical(self._json_object(stored_receipt["receipt_json"])) != _canonical(receipt_value):
                    raise ValueError("POSTGRES_PROOF_REVALIDATION_RECEIPT_IMMUTABLE_CONFLICT")

                if outcome.new_proof is not None:
                    new_proof = outcome.new_proof
                    proof_value = _proof_to_dict(new_proof)
                    cursor.execute(
                        "INSERT INTO lcse_proof_revalidation_proof "
                        "(tenant_id,proof_ref,proof_digest,proof_json,created_at) "
                        "VALUES(%s,%s,%s,%s::jsonb,%s) ON CONFLICT(tenant_id,proof_ref) DO NOTHING",
                        (tenant_id, new_proof.proof_ref, digest(proof_value), _canonical(proof_value),
                         now.astimezone(timezone.utc).isoformat()),
                    )
                    cursor.execute(
                        "SELECT proof_digest,proof_json FROM lcse_proof_revalidation_proof "
                        "WHERE tenant_id=%s AND proof_ref=%s",
                        (tenant_id, new_proof.proof_ref),
                    )
                    stored_proof = self._row_dict(cursor, cursor.fetchone())
                    if stored_proof["proof_digest"] != digest(proof_value) or _canonical(self._json_object(stored_proof["proof_json"])) != _canonical(proof_value):
                        raise ValueError("POSTGRES_PROOF_REVALIDATION_NEW_PROOF_IMMUTABLE_CONFLICT")

                outcome_value = _outcome_to_dict(outcome)
                outcome_digest = digest(outcome_value)
                updated_at = now.astimezone(timezone.utc).isoformat()
                cursor.execute(
                    "UPDATE lcse_proof_revalidation_task SET version=version+1,status=%s,receipt_digest=%s,"
                    "outcome_json=%s::jsonb,outcome_digest=%s,updated_at=%s "
                    "WHERE tenant_id=%s AND task_id=%s AND version=%s AND status='PENDING'",
                    (receipt.status.value, receipt.receipt_digest, _canonical(outcome_value),
                     outcome_digest, updated_at, tenant_id, task_id, expected_version),
                )
                if cursor.rowcount != 1:
                    raise ValueError("POSTGRES_PROOF_REVALIDATION_TASK_STALE_VERSION")
                self._append_event(
                    cursor, tenant_id=tenant_id, event_type="RECEIPT_APPLIED",
                    plan_id=plan_id, task_id=task_id,
                    payload={
                        "receipt_digest": receipt.receipt_digest,
                        "outcome_digest": outcome_digest,
                        "status": receipt.status.value,
                        "new_proof_ref": outcome.new_proof.proof_ref if outcome.new_proof else "",
                    },
                    occurred_at=updated_at,
                )
            connection.commit()
            return outcome
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_plan(self, plan_id: str) -> ProofRevalidationPlan | None:
        tenant_id = self._tenant_id()
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT plan_json FROM lcse_proof_revalidation_plan "
                    "WHERE tenant_id=%s AND plan_id=%s", (tenant_id, plan_id),
                )
                raw = cursor.fetchone()
                if raw is None:
                    return None
                return _plan_from_dict(self._json_object(self._row_dict(cursor, raw)["plan_json"]))
        finally:
            connection.close()

    def get_task_record(self, task_id: str) -> ProofRevalidationTaskRecord | None:
        tenant_id = self._tenant_id()
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT task_json,status,version,receipt_digest,outcome_json "
                    "FROM lcse_proof_revalidation_task WHERE tenant_id=%s AND task_id=%s",
                    (tenant_id, task_id),
                )
                row = cursor.fetchone()
                if row is None:
                    return None
                value = self._row_dict(cursor, row)
                outcome = _outcome_from_dict(self._json_object(value["outcome_json"])) if value["outcome_json"] else None
                return ProofRevalidationTaskRecord(
                    _task_from_dict(self._json_object(value["task_json"])), value["status"],
                    value["version"], value["receipt_digest"], outcome,
                )
        finally:
            connection.close()

    def get_proof(self, proof_ref: str) -> LocalProofRecord | None:
        tenant_id = self._tenant_id()
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT proof_json FROM lcse_proof_revalidation_proof "
                    "WHERE tenant_id=%s AND proof_ref=%s",
                    (tenant_id, proof_ref),
                )
                row = cursor.fetchone()
                if row is None:
                    return None
                return _proof_from_dict(self._json_object(self._row_dict(cursor, row)["proof_json"]))
        finally:
            connection.close()

    def verify_integrity(
        self, receipt_verifier: ProofRevalidationVerifier | None = None,
    ) -> bool:
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute("SELECT plan_id,plan_digest,plan_json FROM lcse_proof_revalidation_plan WHERE tenant_id=%s ORDER BY plan_id", (tenant_id,))
                plan_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                plans = {}
                for row in plan_rows:
                    plan = _plan_from_dict(self._json_object(row["plan_json"]))
                    if plan.validate() or plan.plan_id != row["plan_id"] or plan.plan_digest != row["plan_digest"] or plan.new_scope.tenant_ref != tenant_id:
                        return False
                    plans[plan.plan_id] = plan

                cursor.execute("SELECT proof_ref,proof_digest,proof_json FROM lcse_proof_revalidation_proof WHERE tenant_id=%s ORDER BY proof_ref", (tenant_id,))
                proof_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                proofs = {}
                for row in proof_rows:
                    value = self._json_object(row["proof_json"])
                    proof = _proof_from_dict(value)
                    if proof.validate() or proof.scope.tenant_ref != tenant_id or proof.proof_ref != row["proof_ref"] or digest(value) != row["proof_digest"]:
                        return False
                    proofs[proof.proof_ref] = proof

                cursor.execute("SELECT receipt_digest,task_id,receipt_json FROM lcse_proof_revalidation_receipt WHERE tenant_id=%s ORDER BY receipt_digest", (tenant_id,))
                receipt_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                receipts = {}
                for row in receipt_rows:
                    receipt = _receipt_from_dict(self._json_object(row["receipt_json"]))
                    if receipt.validate() or receipt.receipt_digest != row["receipt_digest"]:
                        return False
                    receipts[receipt.receipt_digest] = (row["task_id"], receipt)

                cursor.execute("SELECT * FROM lcse_proof_revalidation_task WHERE tenant_id=%s ORDER BY task_id", (tenant_id,))
                task_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                tasks = {}
                task_rows_by_id = {}
                referenced_proofs = set()
                referenced_receipts = set()
                expected_tasks = {
                    task.task_id: (plan.plan_id, task)
                    for plan in plans.values() for task in plan.tasks
                }
                if len(expected_tasks) != sum(len(plan.tasks) for plan in plans.values()):
                    return False
                for plan in plans.values():
                    referenced_proofs.update(plan.retained_old_scope_proof_refs)
                for row in task_rows:
                    task = _task_from_dict(self._json_object(row["task_json"]))
                    plan = plans.get(row["plan_id"])
                    proof = proofs.get(row["proof_ref"])
                    if (task.validate() or task.task_id != row["task_id"] or plan is None or proof is None
                        or task not in plan.tasks or task.task_id not in expected_tasks
                        or expected_tasks[task.task_id][0] != row["plan_id"]
                        or task.proof_ref != row["proof_ref"]
                        or task.old_scope_digest != proof.scope.scope_digest
                        or task.new_scope_digest != plan.new_scope.scope_digest
                        or row["version"] != (1 if row["status"] == "PENDING" else 2) or row["status"] not in ("PENDING", "PASS", "FAIL", "INCONCLUSIVE")):
                        return False
                    referenced_proofs.add(task.proof_ref)
                    if row["status"] == "PENDING":
                        if row["receipt_digest"] or row["outcome_json"] is not None or row["outcome_digest"]:
                            return False
                    else:
                        receipt_item = receipts.get(row["receipt_digest"])
                        if receipt_item is None or receipt_item[0] != task.task_id:
                            return False
                        receipt = receipt_item[1]
                        if (receipt.task_id != task.task_id or receipt.proof_ref != proof.proof_ref
                            or receipt.new_scope_digest != plan.new_scope.scope_digest or receipt.status.value != row["status"]):
                            return False
                        if receipt_verifier is not None:
                            applied_at = datetime.fromisoformat(row["updated_at"].replace("Z", "+00:00"))
                            if not receipt_verifier.verify(receipt, task, proof, plan.new_scope, now=applied_at):
                                return False
                        referenced_receipts.add(row["receipt_digest"])
                        outcome_value = self._json_object(row["outcome_json"])
                        outcome = _outcome_from_dict(outcome_value)
                        if (outcome.validate() or digest(outcome_value) != row["outcome_digest"]
                            or outcome.plan_id != plan.plan_id or outcome.task_id != task.task_id
                            or outcome.status.value != row["status"] or outcome.historical_proof_ref != proof.proof_ref
                            or outcome.receipt_digest != row["receipt_digest"]):
                            return False
                        if outcome.new_proof is not None:
                            if outcome.new_proof.proof_ref not in proofs:
                                return False
                            referenced_proofs.add(outcome.new_proof.proof_ref)
                    tasks[task.task_id] = task
                    task_rows_by_id[task.task_id] = row

                if set(tasks) != set(expected_tasks) or set(proofs) != referenced_proofs or set(receipts) != referenced_receipts:
                    return False

                cursor.execute("SELECT sequence,event_type,plan_id,task_id,previous_hash,event_hash,payload_json,occurred_at FROM lcse_proof_revalidation_event WHERE tenant_id=%s ORDER BY sequence", (tenant_id,))
                event_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                previous_hash = ""
                registered_plans = set()
                applied_tasks = set()
                for expected_sequence, row in enumerate(event_rows, 1):
                    payload = self._json_object(row["payload_json"])
                    body = {
                        "tenant_id": tenant_id, "sequence": row["sequence"],
                        "event_type": row["event_type"], "plan_id": row["plan_id"],
                        "task_id": row["task_id"], "previous_hash": row["previous_hash"],
                        "payload": payload, "occurred_at": row["occurred_at"],
                    }
                    if (row["sequence"] != expected_sequence or row["previous_hash"] != previous_hash
                        or digest(body) != row["event_hash"] or row["plan_id"] not in plans):
                        return False
                    if row["event_type"] == "PLAN_REGISTERED":
                        plan = plans[row["plan_id"]]
                        expected_payload = {
                            "plan_digest": plan.plan_digest,
                            "task_ids": [task.task_id for task in plan.tasks],
                            "proof_refs": sorted(
                                {task.proof_ref for task in plan.tasks}
                                | set(plan.retained_old_scope_proof_refs)
                            ),
                        }
                        if row["task_id"] or row["plan_id"] in registered_plans or payload != expected_payload:
                            return False
                        registered_plans.add(row["plan_id"])
                    elif row["event_type"] == "RECEIPT_APPLIED":
                        task_row = task_rows_by_id.get(row["task_id"])
                        if (not row["task_id"] or row["task_id"] in applied_tasks
                            or task_row is None or task_row["status"] == "PENDING"
                            or task_row["plan_id"] != row["plan_id"]
                            or row["occurred_at"] != task_row["updated_at"]):
                            return False
                        outcome = _outcome_from_dict(self._json_object(task_row["outcome_json"]))
                        expected_payload = {
                            "receipt_digest": task_row["receipt_digest"],
                            "outcome_digest": task_row["outcome_digest"],
                            "status": task_row["status"],
                            "new_proof_ref": outcome.new_proof.proof_ref if outcome.new_proof else "",
                        }
                        if payload != expected_payload:
                            return False
                        applied_tasks.add(row["task_id"])
                    else:
                        return False
                    previous_hash = row["event_hash"]
                terminal_tasks = {task_id for task_id, row in task_rows_by_id.items() if row["status"] != "PENDING"}
                if registered_plans != set(plans) or applied_tasks != terminal_tasks:
                    return False

                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_proof_revalidation_event_head WHERE tenant_id=%s",
                    (tenant_id,),
                )
                head_row = cursor.fetchone()
                head = self._row_dict(cursor, head_row) if head_row else {"last_sequence": 0, "last_hash": ""}
                if head["last_sequence"] != len(event_rows) or head["last_hash"] != previous_hash:
                    return False

                cursor.execute(
                    "SELECT task_id,owner_id,fencing_token,lease_token_digest,lease_expires_at,heartbeat_at "
                    "FROM lcse_proof_revalidation_lease WHERE tenant_id=%s ORDER BY task_id",
                    (tenant_id,),
                )
                lease_rows = [self._row_dict(cursor, raw) for raw in cursor.fetchall()]
                leases = {}
                for row in lease_rows:
                    if (row["task_id"] not in task_rows_by_id
                        or not isinstance(row["owner_id"], str) or not row["owner_id"]
                        or type(row["fencing_token"]) is not int or row["fencing_token"] < 1):
                        return False
                    expiry = datetime.fromisoformat(row["lease_expires_at"].replace("Z", "+00:00"))
                    heartbeat = datetime.fromisoformat(row["heartbeat_at"].replace("Z", "+00:00"))
                    if expiry <= heartbeat:
                        return False
                    leases[row["task_id"]] = {
                        "owner_id": row["owner_id"], "fencing_token": row["fencing_token"],
                        "lease_token_digest": row["lease_token_digest"],
                        "lease_expires_at": row["lease_expires_at"],
                        "heartbeat_at": row["heartbeat_at"],
                    }

                cursor.execute(
                    "SELECT sequence,plan_id,task_id,event_type,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_proof_revalidation_lease_event WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,),
                )
                lease_event_rows = [self._row_dict(cursor, raw) for raw in cursor.fetchall()]
                lease_previous_hash = ""
                lease_state = {}
                for expected_sequence, row in enumerate(lease_event_rows, 1):
                    payload = self._json_object(row["payload_json"])
                    task_row = task_rows_by_id.get(row["task_id"])
                    if (row["sequence"] != expected_sequence or row["previous_hash"] != lease_previous_hash
                        or task_row is None or task_row["plan_id"] != row["plan_id"]
                        or payload.get("heartbeat_at") != row["occurred_at"]):
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": row["sequence"],
                        "plan_id": row["plan_id"], "task_id": row["task_id"],
                        "event_type": row["event_type"], "previous_hash": row["previous_hash"],
                        "payload": payload, "occurred_at": row["occurred_at"],
                    }
                    if digest(body) != row["event_hash"]:
                        return False
                    owner = payload.get("owner_id")
                    token = payload.get("fencing_token")
                    token_digest = payload.get("lease_token_digest")
                    expires_text = payload.get("lease_expires_at")
                    heartbeat_text = payload.get("heartbeat_at")
                    previous_expiry = payload.get("previous_lease_expires_at")
                    if (not isinstance(owner, str) or not owner or type(token) is not int or token < 1
                        or not isinstance(token_digest, str) or len(token_digest) != 64
                        or any(ch not in "0123456789abcdef" for ch in token_digest)
                        or not isinstance(expires_text, str) or not isinstance(heartbeat_text, str)
                        or not isinstance(previous_expiry, str)):
                        return False
                    expires = datetime.fromisoformat(expires_text.replace("Z", "+00:00"))
                    heartbeat = datetime.fromisoformat(heartbeat_text.replace("Z", "+00:00"))
                    if expires <= heartbeat:
                        return False
                    prior = lease_state.get(row["task_id"])
                    if row["event_type"] == "TASK_LEASED":
                        if prior is None:
                            if token != 1 or previous_expiry != "":
                                return False
                        elif (token != prior["fencing_token"] + 1
                            or token_digest == prior["lease_token_digest"]
                            or previous_expiry != prior["lease_expires_at"]
                            or datetime.fromisoformat(previous_expiry.replace("Z", "+00:00")) > heartbeat):
                            return False
                    elif row["event_type"] == "TASK_LEASE_RENEWED":
                        if (prior is None or token != prior["fencing_token"]
                            or owner != prior["owner_id"]
                            or token_digest != prior["lease_token_digest"]
                            or previous_expiry != prior["lease_expires_at"]
                            or datetime.fromisoformat(prior["heartbeat_at"].replace("Z", "+00:00")) >= heartbeat
                            or datetime.fromisoformat(prior["lease_expires_at"].replace("Z", "+00:00")) <= heartbeat
                            or expires <= datetime.fromisoformat(previous_expiry.replace("Z", "+00:00"))):
                            return False
                    else:
                        return False
                    lease_state[row["task_id"]] = {
                        "owner_id": owner, "fencing_token": token,
                        "lease_token_digest": token_digest,
                        "lease_expires_at": expires_text, "heartbeat_at": heartbeat_text,
                    }
                    lease_previous_hash = row["event_hash"]

                if set(lease_state) != set(leases):
                    return False
                for task_id, lease_value in leases.items():
                    if lease_state.get(task_id) != lease_value:
                        return False
                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_proof_revalidation_lease_event_head "
                    "WHERE tenant_id=%s", (tenant_id,),
                )
                raw_lease_head = cursor.fetchone()
                lease_head = self._row_dict(cursor, raw_lease_head) if raw_lease_head else {
                    "last_sequence": 0, "last_hash": "",
                }
                if (lease_head["last_sequence"] != len(lease_event_rows)
                    or lease_head["last_hash"] != lease_previous_hash):
                    return False
                connection.commit()
                return True
        except Exception:
            connection.rollback()
            return False
        finally:
            connection.close()
