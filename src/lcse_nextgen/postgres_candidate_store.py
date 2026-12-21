"""Tenant-isolated PostgreSQL candidate admission registry with CAS and audit chain."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .candidate_store import (
    CandidateStoreSnapshot, _canonical, _record_dict, _record_from_dict,
)
from .candidates import (
    CandidateFormalReceipt, CandidateRecord, CandidateRegistry, CandidateState,
    CandidateFormalVerifier,
)
from .eag_ps import digest
from .evidence import EvidenceAssessment, EvidenceVerifier
from .postgres_schema import verify_tenant_rls_schema


class PostgresCandidateStore:
    def __init__(
        self, connection_factory: Callable[[], Any] | None = None, *,
        dsn: str | None = None, tenant_context: Callable[[], str] | None = None,
        verifier: EvidenceVerifier,
        formal_verifier: CandidateFormalVerifier,
        initialize_schema: bool = False,
    ):
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_CANDIDATE_STORE_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        if not callable(tenant_context):
            raise ValueError("POSTGRES_CANDIDATE_TENANT_CONTEXT_REQUIRED")
        if verifier is None or formal_verifier is None:
            raise ValueError("POSTGRES_CANDIDATE_VERIFIERS_REQUIRED")
        if type(initialize_schema) is not bool:
            raise ValueError("POSTGRES_CANDIDATE_INITIALIZE_SCHEMA_FLAG_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.verifier = verifier
        self.formal_verifier = formal_verifier
        if initialize_schema:
            self.initialize()
        elif not self.verify_schema():
            raise RuntimeError("POSTGRES_CANDIDATE_SCHEMA_NOT_READY")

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
            raise ValueError("POSTGRES_CANDIDATE_TENANT_CONTEXT_INVALID")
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
            raise ValueError("POSTGRES_CANDIDATE_JSON_OBJECT_INVALID")
        return parsed

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_candidate": "lcse_candidate_tenant_policy",
            "lcse_candidate_event_head": "lcse_candidate_event_head_tenant_policy",
            "lcse_candidate_event": "lcse_candidate_event_tenant_policy",
        })

    def initialize(self) -> None:
        statements = (
            """CREATE TABLE IF NOT EXISTS lcse_candidate (
                tenant_id TEXT NOT NULL, candidate_id TEXT NOT NULL,
                version INTEGER NOT NULL CHECK (version >= 1), state TEXT NOT NULL,
                record_json JSONB NOT NULL, record_digest TEXT NOT NULL, updated_at TEXT NOT NULL,
                PRIMARY KEY (tenant_id, candidate_id)
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_candidate_event_head (
                tenant_id TEXT PRIMARY KEY, last_sequence BIGINT NOT NULL DEFAULT 0,
                last_hash TEXT NOT NULL DEFAULT ''
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_candidate_event (
                tenant_id TEXT NOT NULL, sequence BIGINT NOT NULL CHECK (sequence >= 1),
                candidate_id TEXT NOT NULL, version INTEGER NOT NULL CHECK (version >= 1),
                from_state TEXT, to_state TEXT NOT NULL, previous_hash TEXT NOT NULL,
                event_hash TEXT NOT NULL, payload_json JSONB NOT NULL, occurred_at TEXT NOT NULL,
                PRIMARY KEY (tenant_id, sequence), UNIQUE (tenant_id, candidate_id, version),
                FOREIGN KEY (tenant_id, candidate_id)
                    REFERENCES lcse_candidate(tenant_id, candidate_id) ON DELETE RESTRICT
            )""",
            "CREATE INDEX IF NOT EXISTS ix_lcse_candidate_state ON lcse_candidate(tenant_id,state,updated_at)",
            "ALTER TABLE lcse_candidate ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_candidate FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_candidate_event_head ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_candidate_event_head FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_candidate_event ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_candidate_event FORCE ROW LEVEL SECURITY",
            "DROP POLICY IF EXISTS lcse_candidate_tenant_policy ON lcse_candidate",
            """CREATE POLICY lcse_candidate_tenant_policy ON lcse_candidate
                USING (tenant_id = current_setting('lcse.tenant_id', true))
                WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))""",
            "DROP POLICY IF EXISTS lcse_candidate_event_head_tenant_policy ON lcse_candidate_event_head",
            """CREATE POLICY lcse_candidate_event_head_tenant_policy ON lcse_candidate_event_head
                USING (tenant_id = current_setting('lcse.tenant_id', true))
                WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))""",
            "DROP POLICY IF EXISTS lcse_candidate_event_tenant_policy ON lcse_candidate_event",
            """CREATE POLICY lcse_candidate_event_tenant_policy ON lcse_candidate_event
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

    def _append_event(
        self, cursor, tenant_id: str, record: CandidateRecord,
        from_state: str | None, action: str, occurred_at: str,
    ) -> None:
        cursor.execute(
            "INSERT INTO lcse_candidate_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_candidate_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        payload = {"action": action, "record_digest": digest(_record_dict(record))}
        body = {
            "tenant_id": tenant_id, "sequence": sequence,
            "candidate_id": record.candidate.candidate_id, "version": record.version,
            "from_state": from_state, "to_state": record.state.value,
            "previous_hash": previous_hash, "payload": payload,
            "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_candidate_event(tenant_id,sequence,candidate_id,version,from_state,to_state,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, record.candidate.candidate_id, record.version,
             from_state, record.state.value, previous_hash, event_hash,
             _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_candidate_event_head SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def register(self, candidate, *, scope_id: str, claim_id: str) -> tuple[CandidateRecord, bool]:
        if not self.verify_integrity():
            raise ValueError("POSTGRES_CANDIDATE_STORE_INTEGRITY_FAILED")
        registry = CandidateRegistry(verifier=self.verifier, formal_verifier=self.formal_verifier)
        record = registry.register(candidate, scope_id=scope_id, claim_id=claim_id)
        value = _record_dict(record)
        raw = _canonical(value)
        record_digest = digest(value)
        now = datetime.now(timezone.utc).isoformat()
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "INSERT INTO lcse_candidate(tenant_id,candidate_id,version,state,record_json,record_digest,updated_at) "
                    "VALUES(%s,%s,%s,%s,%s::jsonb,%s,%s) ON CONFLICT(tenant_id,candidate_id) DO NOTHING RETURNING candidate_id",
                    (tenant_id, candidate.candidate_id, record.version, record.state.value, raw, record_digest, now),
                )
                inserted = cursor.fetchone()
                if inserted is None:
                    cursor.execute(
                        "SELECT record_json,record_digest FROM lcse_candidate "
                        "WHERE tenant_id=%s AND candidate_id=%s",
                        (tenant_id, candidate.candidate_id),
                    )
                    old = self._row_dict(cursor, cursor.fetchone())
                    existing = _record_from_dict(self._json_object(old["record_json"]))
                    if (old["record_digest"] != digest(_record_dict(existing))
                        or digest(_record_dict(existing)) != record_digest
                        or existing.scope_id != scope_id or existing.claim_id != claim_id):
                        raise ValueError("CANDIDATE_ID_IMMUTABLE_CONFLICT")
                    connection.rollback()
                    return existing, False
                self._append_event(cursor, tenant_id, record, None, "REGISTERED", now)
            connection.commit()
            return record, True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _transition(
        self, candidate_id: str, expected_version: int, action: str, *,
        receipt: CandidateFormalReceipt | None = None,
        assessment: EvidenceAssessment | None = None,
        now: datetime | None = None,
    ) -> CandidateRecord:
        if not self.verify_integrity():
            raise ValueError("POSTGRES_CANDIDATE_STORE_INTEGRITY_FAILED")
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("CANDIDATE_EXPECTED_VERSION_INVALID")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT version,record_json FROM lcse_candidate "
                    "WHERE tenant_id=%s AND candidate_id=%s FOR UPDATE",
                    (tenant_id, candidate_id),
                )
                raw = cursor.fetchone()
                if raw is None:
                    raise KeyError("CANDIDATE_NOT_FOUND")
                row = self._row_dict(cursor, raw)
                if row["version"] != expected_version:
                    raise ValueError("CANDIDATE_STALE_VERSION")
                current = _record_from_dict(self._json_object(row["record_json"]))
                registry = CandidateRegistry(verifier=self.verifier, formal_verifier=self.formal_verifier)
                registry._items[candidate_id] = current
                if action == "FORMAL_CHECKED":
                    if receipt is None:
                        raise ValueError("CANDIDATE_FORMAL_RECEIPT_REQUIRED")
                    updated = registry.mark_well_formed(
                        candidate_id, expected_version=expected_version, receipt=receipt, now=now,
                    )
                elif action == "EVIDENCE_ASSESSED":
                    if assessment is None:
                        raise ValueError("CANDIDATE_EVIDENCE_ASSESSMENT_REQUIRED")
                    updated = registry.assess(
                        candidate_id, expected_version=expected_version, assessment=assessment, now=now,
                    )
                else:
                    raise ValueError("CANDIDATE_STORE_ACTION_INVALID")
                if updated.version == current.version:
                    connection.rollback()
                    return current
                value = _record_dict(updated)
                raw_json = _canonical(value)
                record_digest = digest(value)
                updated_at = datetime.now(timezone.utc).isoformat()
                cursor.execute(
                    "UPDATE lcse_candidate SET version=%s,state=%s,record_json=%s::jsonb,record_digest=%s,updated_at=%s "
                    "WHERE tenant_id=%s AND candidate_id=%s AND version=%s",
                    (updated.version, updated.state.value, raw_json, record_digest, updated_at,
                     tenant_id, candidate_id, expected_version),
                )
                if cursor.rowcount != 1:
                    raise ValueError("CANDIDATE_STALE_VERSION")
                self._append_event(cursor, tenant_id, updated, current.state.value, action, updated_at)
            connection.commit()
            return updated
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def mark_well_formed(
        self, candidate_id: str, *, expected_version: int,
        receipt: CandidateFormalReceipt, now: datetime | None = None,
    ) -> CandidateRecord:
        return self._transition(
            candidate_id, expected_version, "FORMAL_CHECKED", receipt=receipt, now=now,
        )

    def assess(
        self, candidate_id: str, *, expected_version: int,
        assessment: EvidenceAssessment, now: datetime | None = None,
    ) -> CandidateRecord:
        return self._transition(
            candidate_id, expected_version, "EVIDENCE_ASSESSED", assessment=assessment, now=now,
        )

    def get(self, candidate_id: str) -> CandidateRecord | None:
        if not self.verify_integrity():
            raise ValueError("POSTGRES_CANDIDATE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT record_json FROM lcse_candidate WHERE tenant_id=%s AND candidate_id=%s",
                    (tenant_id, candidate_id),
                )
                raw = cursor.fetchone()
                if raw is None:
                    return None
                return _record_from_dict(self._json_object(self._row_dict(cursor, raw)["record_json"]))
        finally:
            connection.close()

    def is_formally_well_formed(self, candidate_id: str, *, now: datetime | None = None) -> bool:
        record = self.get(candidate_id)
        if record is None:
            return False
        registry = CandidateRegistry(verifier=self.verifier, formal_verifier=self.formal_verifier)
        registry._items[candidate_id] = record
        return registry.is_formally_well_formed(candidate_id, now=now)

    def is_admissible(self, candidate_id: str, *, now: datetime | None = None) -> bool:
        record = self.get(candidate_id)
        if record is None:
            return False
        registry = CandidateRegistry(verifier=self.verifier, formal_verifier=self.formal_verifier)
        registry._items[candidate_id] = record
        return registry.is_admissible(candidate_id, now=now)

    def snapshot(self) -> CandidateStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("POSTGRES_CANDIDATE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT record_json FROM lcse_candidate WHERE tenant_id=%s ORDER BY candidate_id",
                    (tenant_id,),
                )
                rows = cursor.fetchall()
                records = tuple(
                    _record_from_dict(self._json_object(self._row_dict(cursor, row)["record_json"]))
                    for row in rows
                )
                snapshot_digest = digest([_record_dict(record) for record in records])
                created_at = datetime.now(timezone.utc).isoformat()
            connection.commit()
            return CandidateStoreSnapshot(records, snapshot_digest, created_at)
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
                    "SELECT candidate_id,version,state,record_json,record_digest FROM lcse_candidate "
                    "WHERE tenant_id=%s ORDER BY candidate_id", (tenant_id,),
                )
                current = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    value = self._json_object(row["record_json"])
                    record = _record_from_dict(value)
                    record_value = _record_dict(record)
                    if (_canonical(record_value) != _canonical(value)
                        or digest(record_value) != row["record_digest"]
                        or record.candidate.candidate_id != row["candidate_id"]
                        or record.version != row["version"] or record.state.value != row["state"]):
                        return False
                    current[row["candidate_id"]] = (
                        record.version, record.state.value, row["record_digest"],
                    )

                cursor.execute(
                    "SELECT sequence,candidate_id,version,from_state,to_state,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_candidate_event WHERE tenant_id=%s ORDER BY sequence", (tenant_id,),
                )
                events = cursor.fetchall()
                previous_hash = ""
                latest = {}
                for expected, raw in enumerate(events, start=1):
                    row = self._row_dict(cursor, raw)
                    payload = self._json_object(row["payload_json"])
                    if row["sequence"] != expected or row["previous_hash"] != previous_hash:
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": row["sequence"],
                        "candidate_id": row["candidate_id"], "version": row["version"],
                        "from_state": row["from_state"], "to_state": row["to_state"],
                        "previous_hash": row["previous_hash"], "payload": payload,
                        "occurred_at": row["occurred_at"],
                    }
                    if digest(body) != row["event_hash"]:
                        return False
                    prior = latest.get(row["candidate_id"], (0, None, None))
                    action = payload.get("action")
                    if row["version"] != prior[0] + 1:
                        return False
                    if prior[0] == 0:
                        if (row["from_state"] is not None
                            or row["to_state"] != CandidateState.PROPOSED_UNVERIFIED.value
                            or action != "REGISTERED"):
                            return False
                    elif row["from_state"] != prior[1] or action not in {
                        "FORMAL_CHECKED", "EVIDENCE_ASSESSED",
                    }:
                        return False
                    try:
                        CandidateState(row["to_state"])
                    except ValueError:
                        return False
                    latest[row["candidate_id"]] = (
                        row["version"], row["to_state"], payload.get("record_digest"),
                    )
                    previous_hash = row["event_hash"]

                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_candidate_event_head WHERE tenant_id=%s",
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
                if (last_sequence != len(events) or last_hash != previous_hash
                    or set(latest) != set(current)
                    or any(latest[key] != current[key] for key in current)):
                    return False
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            return False
        finally:
            connection.close()
