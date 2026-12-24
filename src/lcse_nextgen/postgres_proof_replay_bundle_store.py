"""Tenant-isolated immutable PostgreSQL store for canonical V6 replay bundles."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .postgres_schema import verify_tenant_rls_schema, verify_named_check_constraints
from .proof_replay_bundle import ProofReplayInputBundle, MAX_PROOF_REPLAY_BUNDLE_BYTES


def _canonical(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
    )


def _aware_text(value: datetime | None) -> str:
    value = value or datetime.now(timezone.utc)
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_NOW_MUST_BE_AWARE")
    return value.astimezone(timezone.utc).isoformat()


class PostgresProofReplayInputBundleStore:
    """Append-only, content-addressed V6 bundle store with tenant RLS and audit chain."""

    def __init__(
        self,
        connection_factory: Callable[[], Any] | None = None,
        *,
        dsn: str | None = None,
        tenant_context: Callable[[], str],
        verify_on_startup: bool = True,
        max_bundle_bytes: int = MAX_PROOF_REPLAY_BUNDLE_BYTES,
    ):
        if connection_factory is not None and dsn is not None:
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_CONNECTION_AMBIGUOUS")
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        elif not callable(connection_factory):
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_CONNECTION_FACTORY_INVALID")
        if not callable(tenant_context):
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_TENANT_CONTEXT_REQUIRED")
        if type(verify_on_startup) is not bool:
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_STARTUP_AUDIT_FLAG_INVALID")
        if (
            type(max_bundle_bytes) is not int
            or not 1024 <= max_bundle_bytes <= MAX_PROOF_REPLAY_BUNDLE_BYTES
        ):
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_SIZE_LIMIT_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.verify_on_startup = verify_on_startup
        self.max_bundle_bytes = max_bundle_bytes
        if not self.verify_schema():
            raise RuntimeError("POSTGRES_PROOF_REPLAY_BUNDLE_SCHEMA_NOT_READY")
        if verify_on_startup and not self.verify_integrity():
            raise RuntimeError("POSTGRES_PROOF_REPLAY_BUNDLE_INTEGRITY_CHECK_FAILED")

    def _connect(self):
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        return connection

    def _tenant_id(self) -> str:
        value = self.tenant_context()
        if (
            not isinstance(value, str) or not value or value != value.strip()
            or len(value) > 256 or "\x00" in value
        ):
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_TENANT_CONTEXT_INVALID")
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
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_JSON_INVALID")
        return dict(parsed)

    def verify_schema(self) -> bool:
        return (
            verify_tenant_rls_schema(self.connection_factory, {
                "lcse_proof_replay_input_bundle": "lcse_proof_replay_input_bundle_tenant_policy",
                "lcse_proof_replay_input_bundle_event_head": "lcse_proof_replay_input_bundle_event_head_tenant_policy",
                "lcse_proof_replay_input_bundle_event": "lcse_proof_replay_input_bundle_event_tenant_policy",
            })
            and verify_named_check_constraints(
                self.connection_factory,
                "lcse_proof_replay_input_bundle",
                {
                    "lcse_proof_replay_input_bundle_payload_check": (
                        "bundle_json", "lcse-proof-replay-input/6", "bundle_digest",
                    ),
                    "lcse_proof_replay_input_bundle_task_check": (
                        "task_id", "plan_id", "proof_ref",
                    ),
                },
            )
        )

    def _append_event(
        self, cursor, *, tenant_id: str, bundle: ProofReplayInputBundle, occurred_at: str,
    ) -> None:
        cursor.execute(
            "INSERT INTO lcse_proof_replay_input_bundle_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_proof_replay_input_bundle_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        payload = {
            "task_id": bundle.task.task_id,
            "plan_id": bundle.plan.plan_id,
            "proof_ref": bundle.proof.proof_ref,
            "bundle_digest": bundle.bundle_digest,
        }
        body = {
            "tenant_id": tenant_id, "sequence": sequence,
            "task_id": bundle.task.task_id, "action": "PROOF_REPLAY_BUNDLE_STORED",
            "previous_hash": previous_hash, "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_proof_replay_input_bundle_event "
            "(tenant_id,sequence,task_id,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,'PROOF_REPLAY_BUNDLE_STORED',%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, bundle.task.task_id, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_proof_replay_input_bundle_event_head "
            "SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def put(self, bundle: ProofReplayInputBundle, *, now: datetime | None = None) -> bool:
        if not isinstance(bundle, ProofReplayInputBundle) or bundle.validate():
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_INPUT_INVALID")
        tenant_id = self._tenant_id()
        if bundle.plan.new_scope.tenant_ref != tenant_id:
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_TENANT_BINDING_MISMATCH")
        payload = bundle.to_payload()
        canonical = _canonical(payload)
        if len(canonical.encode("utf-8")) > self.max_bundle_bytes:
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_PAYLOAD_TOO_LARGE")
        occurred_at = _aware_text(now)
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                    (tenant_id + ":proof-replay-bundle:" + bundle.task.task_id,),
                )
                cursor.execute(
                    "INSERT INTO lcse_proof_replay_input_bundle "
                    "(tenant_id,task_id,plan_id,proof_ref,bundle_digest,bundle_json,created_at) "
                    "VALUES(%s,%s,%s,%s,%s,%s::jsonb,%s) ON CONFLICT DO NOTHING",
                    (tenant_id, bundle.task.task_id, bundle.plan.plan_id, bundle.proof.proof_ref,
                     bundle.bundle_digest, canonical, occurred_at),
                )
                inserted = cursor.rowcount == 1
                if inserted:
                    self._append_event(
                        cursor, tenant_id=tenant_id, bundle=bundle, occurred_at=occurred_at,
                    )
                cursor.execute(
                    "SELECT plan_id,proof_ref,bundle_digest,bundle_json "
                    "FROM lcse_proof_replay_input_bundle "
                    "WHERE tenant_id=%s AND task_id=%s",
                    (tenant_id, bundle.task.task_id),
                )
                row = cursor.fetchone()
                if row is None:
                    raise RuntimeError("POSTGRES_PROOF_REPLAY_BUNDLE_WRITE_READBACK_MISSING")
                stored = self._row_dict(cursor, row)
                if (
                    stored["plan_id"] != bundle.plan.plan_id
                    or stored["proof_ref"] != bundle.proof.proof_ref
                    or stored["bundle_digest"] != bundle.bundle_digest
                    or _canonical(self._json_object(stored["bundle_json"])) != canonical
                ):
                    raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_IMMUTABLE_CONFLICT")
            connection.commit()
            return inserted
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _get(self, *, task_id: str | None = None, bundle_digest: str | None = None):
        if task_id is not None and (
            not isinstance(task_id, str) or not task_id.strip() or len(task_id) > 512
        ):
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_TASK_ID_INVALID")
        if bundle_digest is not None and (
            not isinstance(bundle_digest, str) or len(bundle_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in bundle_digest)
        ):
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_DIGEST_INVALID")
        if (task_id is None) == (bundle_digest is None):
            raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_LOOKUP_INVALID")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                if task_id is not None:
                    cursor.execute(
                        "SELECT task_id,plan_id,proof_ref,bundle_digest,bundle_json "
                        "FROM lcse_proof_replay_input_bundle WHERE tenant_id=%s AND task_id=%s",
                        (tenant_id, task_id),
                    )
                else:
                    cursor.execute(
                        "SELECT task_id,plan_id,proof_ref,bundle_digest,bundle_json "
                        "FROM lcse_proof_replay_input_bundle WHERE tenant_id=%s AND bundle_digest=%s",
                        (tenant_id, bundle_digest),
                    )
                row = cursor.fetchone()
                if row is None:
                    connection.commit()
                    return None
                stored = self._row_dict(cursor, row)
                payload = self._json_object(stored["bundle_json"])
                if len(_canonical(payload).encode("utf-8")) > self.max_bundle_bytes:
                    raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_READBACK_TOO_LARGE")
                bundle = ProofReplayInputBundle.from_payload(payload)
                if (
                    bundle.validate()
                    or bundle.task.task_id != stored["task_id"]
                    or bundle.plan.plan_id != stored["plan_id"]
                    or bundle.proof.proof_ref != stored["proof_ref"]
                    or bundle.bundle_digest != stored["bundle_digest"]
                    or bundle.plan.new_scope.tenant_ref != tenant_id
                    or (task_id is not None and bundle.task.task_id != task_id)
                    or (bundle_digest is not None and bundle.bundle_digest != bundle_digest)
                ):
                    raise ValueError("POSTGRES_PROOF_REPLAY_BUNDLE_READBACK_BINDING_MISMATCH")
            connection.commit()
            return bundle
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_by_task_id(self, task_id: str) -> ProofReplayInputBundle | None:
        return self._get(task_id=task_id)

    def get_by_digest(self, bundle_digest: str) -> ProofReplayInputBundle | None:
        return self._get(bundle_digest=bundle_digest)

    def verify_integrity(self) -> bool:
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT task_id,plan_id,proof_ref,bundle_digest,bundle_json "
                    "FROM lcse_proof_replay_input_bundle WHERE tenant_id=%s ORDER BY task_id",
                    (tenant_id,),
                )
                bundles = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    payload = self._json_object(row["bundle_json"])
                    if len(_canonical(payload).encode("utf-8")) > self.max_bundle_bytes:
                        return False
                    bundle = ProofReplayInputBundle.from_payload(payload)
                    if (
                        bundle.validate()
                        or bundle.task.task_id != row["task_id"]
                        or bundle.plan.plan_id != row["plan_id"]
                        or bundle.proof.proof_ref != row["proof_ref"]
                        or bundle.bundle_digest != row["bundle_digest"]
                        or bundle.plan.new_scope.tenant_ref != tenant_id
                    ):
                        return False
                    bundles[bundle.task.task_id] = bundle
                cursor.execute(
                    "SELECT sequence,task_id,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_proof_replay_input_bundle_event WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,),
                )
                events = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_proof_replay_input_bundle_event_head "
                    "WHERE tenant_id=%s", (tenant_id,),
                )
                head = cursor.fetchone()
                previous_hash = ""
                seen: set[str] = set()
                for sequence, event in enumerate(events, start=1):
                    payload = self._json_object(event["payload_json"])
                    task_id = event["task_id"]
                    bundle = bundles.get(task_id)
                    if (
                        event["sequence"] != sequence
                        or event["previous_hash"] != previous_hash
                        or event["action"] != "PROOF_REPLAY_BUNDLE_STORED"
                        or bundle is None or task_id in seen
                    ):
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": sequence,
                        "task_id": task_id, "action": event["action"],
                        "previous_hash": event["previous_hash"],
                        "payload": payload, "occurred_at": event["occurred_at"],
                    }
                    event_hash = digest(body)
                    if (
                        event_hash != event["event_hash"]
                        or payload != {
                            "task_id": bundle.task.task_id,
                            "plan_id": bundle.plan.plan_id,
                            "proof_ref": bundle.proof.proof_ref,
                            "bundle_digest": bundle.bundle_digest,
                        }
                    ):
                        return False
                    seen.add(task_id)
                    previous_hash = event_hash
                if set(bundles) != seen:
                    return False
                if events:
                    if head is None:
                        return False
                    head_row = self._row_dict(cursor, head) if not isinstance(head, Mapping) else dict(head)
                    if (
                        head_row["last_sequence"] != len(events)
                        or head_row["last_hash"] != previous_hash
                    ):
                        return False
                elif head is not None:
                    head_row = self._row_dict(cursor, head) if not isinstance(head, Mapping) else dict(head)
                    if head_row["last_sequence"] != 0 or head_row["last_hash"] != "":
                        return False
                connection.commit()
                return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
