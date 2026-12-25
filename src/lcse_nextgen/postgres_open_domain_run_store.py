"""Tenant-isolated durable OpenDomain run journal with monotonic saga transitions."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .postgres_schema import verify_tenant_rls_schema


RUN_STATES = (
    "PREPARED", "GENERATED", "EVIDENCE_PREPARED", "EVIDENCE_APPENDED", "ADMISSION_COMPLETE",
    "SCOPE_PLANNED", "SCOPE_COMMITTED", "REVALIDATION_ENQUEUED", "COMPLETED",
    "IDENTITY_BLOCKED", "IDENTITY_RENEWAL_PENDING",
)
_ALLOWED_TRANSITIONS = {
    "PREPARED": {"GENERATED", "IDENTITY_BLOCKED", "IDENTITY_RENEWAL_PENDING"},
    "IDENTITY_RENEWAL_PENDING": {"PREPARED"},
    "GENERATED": {"EVIDENCE_PREPARED"},
    "EVIDENCE_PREPARED": {"EVIDENCE_APPENDED"},
    "EVIDENCE_APPENDED": {"ADMISSION_COMPLETE"},
    "ADMISSION_COMPLETE": {"SCOPE_PLANNED", "COMPLETED"},
    "SCOPE_PLANNED": {"SCOPE_COMMITTED"},
    "SCOPE_COMMITTED": {"REVALIDATION_ENQUEUED", "COMPLETED"},
    "REVALIDATION_ENQUEUED": {"COMPLETED"},
    "COMPLETED": set(),
    "IDENTITY_BLOCKED": set(),
}


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def _aware_text(value: datetime | None) -> str:
    value = value or datetime.now(timezone.utc)
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("OPEN_DOMAIN_RUN_NOW_MUST_BE_TIMEZONE_AWARE")
    return value.astimezone(timezone.utc).isoformat()


def _valid_ref(value: object) -> bool:
    return (
        isinstance(value, str) and bool(value) and value == value.strip()
        and len(value) <= 256 and "\x00" not in value
    )


def _valid_digest(value: object) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


@dataclass(frozen=True)
class OpenDomainRunRecord:
    tenant_id: str
    run_id: str
    scope_id: str
    request_digest: str
    state: str
    version: int
    payload: Mapping[str, Any]
    payload_digest: str
    created_at: str
    updated_at: str

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not _valid_ref(self.tenant_id) or not _valid_ref(self.run_id) or not _valid_ref(self.scope_id):
            issues.append("OPEN_DOMAIN_RUN_IDENTITY_INVALID")
        if not _valid_digest(self.request_digest) or not _valid_digest(self.payload_digest):
            issues.append("OPEN_DOMAIN_RUN_DIGEST_INVALID")
        if self.state not in RUN_STATES:
            issues.append("OPEN_DOMAIN_RUN_STATE_INVALID")
        if type(self.version) is not int or self.version < 1:
            issues.append("OPEN_DOMAIN_RUN_VERSION_INVALID")
        if not isinstance(self.payload, Mapping):
            issues.append("OPEN_DOMAIN_RUN_PAYLOAD_INVALID")
        else:
            try:
                if digest(dict(self.payload)) != self.payload_digest:
                    issues.append("OPEN_DOMAIN_RUN_PAYLOAD_DIGEST_MISMATCH")
            except (TypeError, ValueError):
                issues.append("OPEN_DOMAIN_RUN_PAYLOAD_NOT_CANONICAL_JSON")
        for value in (self.created_at, self.updated_at):
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    issues.append("OPEN_DOMAIN_RUN_TIMESTAMP_MUST_BE_AWARE")
            except (AttributeError, TypeError, ValueError):
                issues.append("OPEN_DOMAIN_RUN_TIMESTAMP_INVALID")
        return tuple(sorted(set(issues)))


class PostgresOpenDomainRunStore:
    """Durable tenant-scoped saga ledger; request/model values never select tenant."""

    def __init__(
        self,
        connection_factory: Callable[[], Any] | None = None,
        *,
        dsn: str | None = None,
        tenant_context: Callable[[], str],
        verify_on_startup: bool = True,
    ):
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_OPEN_DOMAIN_RUN_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        if not callable(tenant_context):
            raise ValueError("POSTGRES_OPEN_DOMAIN_RUN_TENANT_CONTEXT_REQUIRED")
        if type(verify_on_startup) is not bool:
            raise ValueError("POSTGRES_OPEN_DOMAIN_RUN_STARTUP_AUDIT_FLAG_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        if not self.verify_schema():
            raise RuntimeError("POSTGRES_OPEN_DOMAIN_RUN_SCHEMA_NOT_READY")
        if verify_on_startup and not self.verify_integrity():
            raise RuntimeError("POSTGRES_OPEN_DOMAIN_RUN_INTEGRITY_CHECK_FAILED")

    def _connect(self):
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        return connection

    def _tenant_id(self) -> str:
        tenant_id = self.tenant_context()
        if not _valid_ref(tenant_id):
            raise ValueError("POSTGRES_OPEN_DOMAIN_RUN_TENANT_CONTEXT_INVALID")
        return tenant_id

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
            raise ValueError("POSTGRES_OPEN_DOMAIN_RUN_JSON_OBJECT_INVALID")
        return parsed

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_open_domain_run": "lcse_open_domain_run_tenant_policy",
            "lcse_open_domain_run_event_head": "lcse_open_domain_run_event_head_tenant_policy",
            "lcse_open_domain_run_event": "lcse_open_domain_run_event_tenant_policy",
        })

    @staticmethod
    def _record(row: Mapping[str, Any]) -> OpenDomainRunRecord:
        payload = PostgresOpenDomainRunStore._json_object(row["payload_json"])
        record = OpenDomainRunRecord(
            tenant_id=row["tenant_id"], run_id=row["run_id"], scope_id=row["scope_id"],
            request_digest=row["request_digest"], state=row["state"], version=row["version"],
            payload=payload, payload_digest=row["payload_digest"],
            created_at=row["created_at"], updated_at=row["updated_at"],
        )
        issues = record.validate()
        if issues:
            raise ValueError("OPEN_DOMAIN_RUN_RECORD_INVALID|" + "|".join(issues))
        return record

    def _append_event(
        self, cursor, *, tenant_id: str, run_id: str, version: int,
        action: str, payload: dict[str, Any], occurred_at: str,
    ) -> None:
        cursor.execute(
            "INSERT INTO lcse_open_domain_run_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_open_domain_run_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        body = {
            "tenant_id": tenant_id, "sequence": sequence, "run_id": run_id,
            "version": version, "action": action, "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_open_domain_run_event "
            "(tenant_id,sequence,run_id,version,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, run_id, version, action, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_open_domain_run_event_head SET last_sequence=%s,last_hash=%s "
            "WHERE tenant_id=%s", (sequence, event_hash, tenant_id),
        )

    def begin(
        self, run_id: str, scope_id: str, request_digest: str, *,
        input_scope_snapshot: Any | None = None,
        now: datetime | None = None,
    ) -> OpenDomainRunRecord:
        if not _valid_ref(run_id) or not _valid_ref(scope_id) or not _valid_digest(request_digest):
            raise ValueError("OPEN_DOMAIN_RUN_BEGIN_INPUT_INVALID")
        tenant_id = self._tenant_id()
        occurred_at = _aware_text(now)
        initial_payload: dict[str, Any] = {}
        if input_scope_snapshot is not None:
            from .open_domain import _to_jsonable
            from .open_domain_scope import OpenDomainScopeSnapshot
            if (
                not isinstance(input_scope_snapshot, OpenDomainScopeSnapshot)
                or input_scope_snapshot.validate()
                or input_scope_snapshot.tenant_ref != tenant_id
                or input_scope_snapshot.scope_id != scope_id
            ):
                raise ValueError("OPEN_DOMAIN_RUN_INPUT_SCOPE_SNAPSHOT_INVALID")
            initial_payload = {
                "input_scope_snapshot": _to_jsonable(input_scope_snapshot),
                "input_scope_snapshot_digest": input_scope_snapshot.scope_digest,
            }
        if len(_canonical(initial_payload).encode("utf-8")) > 16 * 1024 * 1024:
            raise ValueError("OPEN_DOMAIN_RUN_INPUT_SCOPE_SNAPSHOT_TOO_LARGE")
        payload_digest = digest(initial_payload)
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "INSERT INTO lcse_open_domain_run "
                    "(tenant_id,run_id,scope_id,request_digest,state,version,payload_json,payload_digest,created_at,updated_at) "
                    "VALUES(%s,%s,%s,%s,'PREPARED',1,%s::jsonb,%s,%s,%s) "
                    "ON CONFLICT(tenant_id,run_id) DO NOTHING",
                    (tenant_id, run_id, scope_id, request_digest, _canonical(initial_payload),
                     payload_digest, occurred_at, occurred_at),
                )
                inserted = cursor.rowcount == 1
                if inserted:
                    self._append_event(
                        cursor, tenant_id=tenant_id, run_id=run_id, version=1,
                        action="RUN_PREPARED",
                        payload={"state": "PREPARED", "scope_id": scope_id,
                                 "request_digest": request_digest, "payload_digest": payload_digest},
                        occurred_at=occurred_at,
                    )
                cursor.execute(
                    "SELECT tenant_id,run_id,scope_id,request_digest,state,version,payload_json,"
                    "payload_digest,created_at,updated_at FROM lcse_open_domain_run "
                    "WHERE tenant_id=%s AND run_id=%s FOR UPDATE",
                    (tenant_id, run_id),
                )
                row = cursor.fetchone()
                if row is None:
                    raise RuntimeError("OPEN_DOMAIN_RUN_INSERT_READBACK_MISSING")
                record = self._record(self._row_dict(cursor, row))
                if (
                    record.scope_id != scope_id
                    or record.request_digest != request_digest
                    or (
                        input_scope_snapshot is not None
                        and (
                            record.payload.get("input_scope_snapshot")
                                != initial_payload.get("input_scope_snapshot")
                            or record.payload.get("input_scope_snapshot_digest")
                                != initial_payload.get("input_scope_snapshot_digest")
                        )
                    )
                ):
                    raise ValueError("OPEN_DOMAIN_RUN_IDEMPOTENCY_CONFLICT")
            connection.commit()
            return record
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get(self, run_id: str) -> OpenDomainRunRecord | None:
        if not _valid_ref(run_id):
            raise ValueError("OPEN_DOMAIN_RUN_ID_INVALID")
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                tenant_id = self._tenant_id()
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT tenant_id,run_id,scope_id,request_digest,state,version,payload_json,"
                    "payload_digest,created_at,updated_at FROM lcse_open_domain_run "
                    "WHERE tenant_id=%s AND run_id=%s",
                    (tenant_id, run_id),
                )
                row = cursor.fetchone()
                record = self._record(self._row_dict(cursor, row)) if row is not None else None
            connection.commit()
            return record
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_scope_snapshot_by_ref(self, snapshot_ref: str):
        """Resolve an immutable input or committed result scope snapshot for this tenant."""
        prefix = "open-domain-scope-sha256:"
        if (
            not isinstance(snapshot_ref, str) or not snapshot_ref.startswith(prefix)
            or len(snapshot_ref) != len(prefix) + 64
            or any(ch not in "0123456789abcdef" for ch in snapshot_ref[len(prefix):])
        ):
            raise ValueError("OPEN_DOMAIN_SCOPE_SNAPSHOT_REF_INVALID")
        if not self.verify_integrity():
            raise ValueError("OPEN_DOMAIN_SCOPE_SNAPSHOT_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        scope_digest = snapshot_ref[len(prefix):]
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT tenant_id,run_id,scope_id,request_digest,state,version,payload_json,"
                    "payload_digest,created_at,updated_at FROM lcse_open_domain_run "
                    "WHERE tenant_id=%s AND ("
                    "(payload_json->>'input_scope_snapshot_digest'=%s) OR "
                    "(state IN ('SCOPE_COMMITTED','COMPLETED') "
                    "AND payload_json->>'result_scope_digest'=%s)) "
                    "ORDER BY updated_at DESC,run_id DESC LIMIT 1",
                    (tenant_id, scope_digest, scope_digest),
                )
                row = cursor.fetchone()
                record = self._record(self._row_dict(cursor, row)) if row is not None else None
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        if record is None:
            return None
        from .open_domain import _scope_snapshot_from_payload
        if record.payload.get("result_scope_digest") == scope_digest:
            raw_scope = record.payload.get("result_scope")
        elif record.payload.get("input_scope_snapshot_digest") == scope_digest:
            raw_scope = record.payload.get("input_scope_snapshot")
        else:
            raw_scope = None
        if not isinstance(raw_scope, Mapping):
            raise ValueError("OPEN_DOMAIN_SCOPE_SNAPSHOT_PAYLOAD_MISSING")
        scope = _scope_snapshot_from_payload(raw_scope)
        if (
            scope.validate()
            or scope.tenant_ref != tenant_id
            or scope.scope_digest != scope_digest
            or scope.to_local_scope().open_domain_scope_snapshot_ref != snapshot_ref
        ):
            raise ValueError("OPEN_DOMAIN_SCOPE_SNAPSHOT_BINDING_INVALID")
        return scope

    def begin_with_scope_snapshot(
        self, run_id: str, scope_id: str, request_digest: str, *,
        input_scope_snapshot: Any, now: datetime | None = None,
    ) -> OpenDomainRunRecord:
        """Begin a run with its immutable input scope available to proof replay."""
        return self.begin(
            run_id,
            scope_id,
            request_digest,
            input_scope_snapshot=input_scope_snapshot,
            now=now,
        )

    def advance(
        self, run_id: str, *, expected_version: int, new_state: str,
        payload_delta: Mapping[str, Any], now: datetime | None = None,
    ) -> OpenDomainRunRecord:
        if not _valid_ref(run_id) or type(expected_version) is not int or expected_version < 1:
            raise ValueError("OPEN_DOMAIN_RUN_ADVANCE_ID_OR_VERSION_INVALID")
        if not isinstance(new_state, str) or new_state not in RUN_STATES:
            raise ValueError("OPEN_DOMAIN_RUN_ADVANCE_STATE_INVALID")
        if not isinstance(payload_delta, Mapping):
            raise ValueError("OPEN_DOMAIN_RUN_ADVANCE_PAYLOAD_INVALID")
        try:
            delta = dict(payload_delta)
            if any(
                not isinstance(key, str) or not key or key != key.strip()
                or len(key) > 256 or "\x00" in key
                for key in delta
            ):
                raise ValueError("OPEN_DOMAIN_RUN_ADVANCE_PAYLOAD_KEY_INVALID")
            encoded_delta = _canonical(delta)
            if len(encoded_delta.encode("utf-8")) > 16 * 1024 * 1024:
                raise ValueError("OPEN_DOMAIN_RUN_ADVANCE_PAYLOAD_TOO_LARGE")
        except (TypeError, ValueError):
            raise ValueError("OPEN_DOMAIN_RUN_ADVANCE_PAYLOAD_NOT_CANONICAL_JSON") from None
        occurred_at = _aware_text(now)
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT tenant_id,run_id,scope_id,request_digest,state,version,payload_json,"
                    "payload_digest,created_at,updated_at FROM lcse_open_domain_run "
                    "WHERE tenant_id=%s AND run_id=%s FOR UPDATE",
                    (tenant_id, run_id),
                )
                row = cursor.fetchone()
                if row is None:
                    raise KeyError("OPEN_DOMAIN_RUN_NOT_FOUND")
                current = self._record(self._row_dict(cursor, row))
                if current.state == new_state:
                    if all(current.payload.get(key) == value for key, value in delta.items()):
                        connection.commit()
                        return current
                    raise ValueError("OPEN_DOMAIN_RUN_STATE_PAYLOAD_CONFLICT")
                if current.version != expected_version:
                    raise ValueError("OPEN_DOMAIN_RUN_STALE_VERSION")
                if new_state not in _ALLOWED_TRANSITIONS[current.state]:
                    raise ValueError("OPEN_DOMAIN_RUN_TRANSITION_INVALID")
                for key, value in delta.items():
                    if key in current.payload and current.payload[key] != value:
                        raise ValueError("OPEN_DOMAIN_RUN_PAYLOAD_IMMUTABLE_CONFLICT")
                merged = dict(current.payload)
                merged.update(delta)
                merged_digest = digest(merged)
                next_version = current.version + 1
                cursor.execute(
                    "UPDATE lcse_open_domain_run SET state=%s,version=%s,payload_json=%s::jsonb,"
                    "payload_digest=%s,updated_at=%s WHERE tenant_id=%s AND run_id=%s AND version=%s",
                    (new_state, next_version, _canonical(merged), merged_digest, occurred_at,
                     tenant_id, run_id, current.version),
                )
                if cursor.rowcount != 1:
                    raise ValueError("OPEN_DOMAIN_RUN_STALE_VERSION")
                event_payload = {
                    "state": new_state, "version": next_version,
                    "payload_digest": merged_digest, "payload_delta": delta,
                }
                self._append_event(
                    cursor, tenant_id=tenant_id, run_id=run_id, version=next_version,
                    action="RUN_ADVANCED", payload=event_payload, occurred_at=occurred_at,
                )
                cursor.execute(
                    "SELECT tenant_id,run_id,scope_id,request_digest,state,version,payload_json,"
                    "payload_digest,created_at,updated_at FROM lcse_open_domain_run "
                    "WHERE tenant_id=%s AND run_id=%s",
                    (tenant_id, run_id),
                )
                record = self._record(self._row_dict(cursor, cursor.fetchone()))
            connection.commit()
            return record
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
                    "SELECT tenant_id,run_id,scope_id,request_digest,state,version,payload_json,"
                    "payload_digest,created_at,updated_at FROM lcse_open_domain_run "
                    "WHERE tenant_id=%s ORDER BY run_id", (tenant_id,),
                )
                run_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                runs = {row["run_id"]: self._record(row) for row in run_rows}
                cursor.execute(
                    "SELECT sequence,run_id,version,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_open_domain_run_event WHERE tenant_id=%s ORDER BY sequence", (tenant_id,),
                )
                event_rows = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_open_domain_run_event_head WHERE tenant_id=%s",
                    (tenant_id,),
                )
                head_row = cursor.fetchone()
                previous_hash = ""
                versions: dict[str, list[int]] = {run_id: [] for run_id in runs}
                for expected_sequence, row in enumerate(event_rows, start=1):
                    payload = self._json_object(row["payload_json"])
                    if row["sequence"] != expected_sequence or row["previous_hash"] != previous_hash:
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": row["sequence"], "run_id": row["run_id"],
                        "version": row["version"], "action": row["action"],
                        "previous_hash": row["previous_hash"], "payload": payload,
                        "occurred_at": row["occurred_at"],
                    }
                    event_hash = digest(body)
                    if event_hash != row["event_hash"] or row["run_id"] not in runs:
                        return False
                    versions[row["run_id"]].append(row["version"])
                    previous_hash = event_hash
                if event_rows:
                    if head_row is None or head_row[0] != len(event_rows) or head_row[1] != previous_hash:
                        return False
                elif head_row is not None and (head_row[0] != 0 or head_row[1] != ""):
                    return False
                for run_id, record in runs.items():
                    if versions[run_id] != list(range(1, record.version + 1)):
                        return False
                    latest = next(
                        (row for row in reversed(event_rows) if row["run_id"] == run_id), None
                    )
                    if latest is None:
                        return False
                    latest_payload = self._json_object(latest["payload_json"])
                    if latest_payload.get("state") != record.state:
                        return False
                    if latest_payload.get("payload_digest") != record.payload_digest:
                        return False
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
