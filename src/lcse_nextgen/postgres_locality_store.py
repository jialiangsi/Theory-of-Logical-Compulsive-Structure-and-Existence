"""Tenant-isolated PostgreSQL local-scope versions and proof-lineage ledger.

Recorded proofs remain RECORDED_UNVERIFIED. This store never upgrades proof status.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .locality import (
    LocalScope, LocalProofRecord, ScopeExpansionDelta, ProofImpact,
    ProofKind, ProofImpactKind, assess_proof_impact,
)
from .locality_store import LocalScopeVersion, LocalProofRecordStatus
from .postgres_schema import verify_tenant_rls_schema


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def _scope_payload(scope: LocalScope) -> dict[str, Any]:
    payload = asdict(scope)
    if not scope.related_claim_refs:
        payload.pop("related_claim_refs", None)
    return payload


def _delta_digest(delta: ScopeExpansionDelta) -> str:
    payload = asdict(delta)
    payload["new_scope"] = _scope_payload(delta.new_scope)
    return digest(payload)


def _scope_from_payload(value: dict[str, Any]) -> LocalScope:
    raw = dict(value)
    raw["assumptions"] = tuple(raw.get("assumptions", ()))
    raw["related_claim_refs"] = tuple(raw.get("related_claim_refs", ()))
    return LocalScope(**raw)


def _proof_payload(proof: LocalProofRecord) -> dict[str, Any]:
    value = asdict(proof)
    value["proof_kind"] = proof.proof_kind.value
    value["scope"] = _scope_payload(proof.scope)
    return value


def _proof_from_payload(value: dict[str, Any]) -> LocalProofRecord:
    raw = dict(value)
    raw["scope"] = _scope_from_payload(raw["scope"])
    raw["proof_kind"] = ProofKind(raw["proof_kind"])
    for name in ("dependency_refs", "evidence_refs", "assumption_refs"):
        raw[name] = tuple(raw.get(name, ()))
    return LocalProofRecord(**raw)


def _delta_from_payload(value: dict[str, Any]) -> ScopeExpansionDelta:
    raw = dict(value)
    raw["new_scope"] = _scope_from_payload(raw["new_scope"])
    for name in ("added_object_refs", "changed_object_refs", "removed_object_refs",
                 "changed_dependency_refs", "added_evidence_refs", "changed_evidence_refs",
                 "revoked_evidence_refs", "changed_assumption_refs"):
        raw[name] = tuple(raw.get(name, ()))
    return ScopeExpansionDelta(**raw)


def _impact_payload(impact: ProofImpact) -> dict[str, Any]:
    value = asdict(impact)
    value["impact"] = impact.impact.value
    return value


def _impact_from_payload(value: dict[str, Any]) -> ProofImpact:
    raw = dict(value)
    raw["impact"] = ProofImpactKind(raw["impact"])
    raw["invalidation_reasons"] = tuple(raw.get("invalidation_reasons", ()))
    return ProofImpact(**raw)


def _aware(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("LOCAL_SCOPE_STORE_TIME_MUST_BE_AWARE")
    return value.astimezone(timezone.utc)


class PostgresLocalScopeStore:
    def __init__(
        self, connection_factory: Callable[[], Any] | None = None, *,
        dsn: str | None = None, tenant_context: Callable[[], str] | None = None,
        initialize_schema: bool = False,
    ):
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_LOCAL_SCOPE_STORE_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        if not callable(tenant_context):
            raise ValueError("POSTGRES_LOCAL_SCOPE_TENANT_CONTEXT_REQUIRED")
        if type(initialize_schema) is not bool:
            raise ValueError("POSTGRES_LOCAL_SCOPE_INITIALIZE_SCHEMA_FLAG_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        if initialize_schema:
            self.initialize()
        elif not self.verify_schema():
            raise RuntimeError("POSTGRES_LOCAL_SCOPE_SCHEMA_NOT_READY")

    def _connect(self):
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        return connection

    def _tenant_id(self) -> str:
        value = self.tenant_context()
        if (not isinstance(value, str) or not value or value != value.strip()
            or len(value) > 256 or "\x00" in value):
            raise ValueError("POSTGRES_LOCAL_SCOPE_TENANT_CONTEXT_INVALID")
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
            raise ValueError("POSTGRES_LOCAL_SCOPE_JSON_OBJECT_INVALID")
        return parsed

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_local_scope_head": "lcse_local_scope_head_tenant_policy",
            "lcse_local_scope_version": "lcse_local_scope_version_tenant_policy",
            "lcse_local_proof_record": "lcse_local_proof_record_tenant_policy",
            "lcse_local_proof_impact": "lcse_local_proof_impact_tenant_policy",
            "lcse_local_scope_event_head": "lcse_local_scope_event_head_tenant_policy",
            "lcse_local_scope_event": "lcse_local_scope_event_tenant_policy",
        })

    def initialize(self) -> None:
        statements = (
            """CREATE TABLE IF NOT EXISTS lcse_local_scope_version (
                tenant_id TEXT NOT NULL, scope_id TEXT NOT NULL, version INTEGER NOT NULL CHECK(version >= 1),
                scope_digest TEXT NOT NULL, parent_scope_digest TEXT NOT NULL,
                payload_json JSONB NOT NULL, created_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id,scope_id,version), UNIQUE(tenant_id,scope_id,scope_digest)
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_local_scope_head (
                tenant_id TEXT NOT NULL, scope_id TEXT NOT NULL, current_version INTEGER NOT NULL,
                current_scope_digest TEXT NOT NULL, PRIMARY KEY(tenant_id,scope_id),
                FOREIGN KEY(tenant_id,scope_id,current_scope_digest)
                    REFERENCES lcse_local_scope_version(tenant_id,scope_id,scope_digest) ON DELETE RESTRICT
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_local_proof_record (
                tenant_id TEXT NOT NULL, proof_ref TEXT NOT NULL, scope_id TEXT NOT NULL,
                scope_digest TEXT NOT NULL, payload_json JSONB NOT NULL, recorded_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id,proof_ref),
                FOREIGN KEY(tenant_id,scope_id,scope_digest)
                    REFERENCES lcse_local_scope_version(tenant_id,scope_id,scope_digest) ON DELETE RESTRICT
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_local_proof_impact (
                tenant_id TEXT NOT NULL, proof_ref TEXT NOT NULL, scope_id TEXT NOT NULL,
                new_scope_digest TEXT NOT NULL, payload_json JSONB NOT NULL, recorded_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id,proof_ref,new_scope_digest),
                FOREIGN KEY(tenant_id,proof_ref)
                    REFERENCES lcse_local_proof_record(tenant_id,proof_ref) ON DELETE RESTRICT,
                FOREIGN KEY(tenant_id,scope_id,new_scope_digest)
                    REFERENCES lcse_local_scope_version(tenant_id,scope_id,scope_digest) ON DELETE RESTRICT
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_local_scope_event_head (
                tenant_id TEXT PRIMARY KEY, last_sequence BIGINT NOT NULL DEFAULT 0,
                last_hash TEXT NOT NULL DEFAULT ''
            )""",
            """CREATE TABLE IF NOT EXISTS lcse_local_scope_event (
                tenant_id TEXT NOT NULL, sequence BIGINT NOT NULL CHECK(sequence >= 1),
                scope_id TEXT NOT NULL, version INTEGER NOT NULL, action TEXT NOT NULL,
                previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL,
                payload_json JSONB NOT NULL, occurred_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id,sequence),
                FOREIGN KEY(tenant_id,scope_id)
                    REFERENCES lcse_local_scope_head(tenant_id,scope_id) ON DELETE RESTRICT
            )""",
            "ALTER TABLE lcse_local_scope_version ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_local_scope_version FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_local_scope_head ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_local_scope_head FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_local_proof_record ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_local_proof_record FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_local_proof_impact ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_local_proof_impact FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_local_scope_event_head ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_local_scope_event_head FORCE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_local_scope_event ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE lcse_local_scope_event FORCE ROW LEVEL SECURITY",
            "DROP POLICY IF EXISTS lcse_local_scope_version_tenant_policy ON lcse_local_scope_version",
            """CREATE POLICY lcse_local_scope_version_tenant_policy ON lcse_local_scope_version
                USING(tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK(tenant_id=current_setting('lcse.tenant_id',true))""",
            "DROP POLICY IF EXISTS lcse_local_scope_head_tenant_policy ON lcse_local_scope_head",
            """CREATE POLICY lcse_local_scope_head_tenant_policy ON lcse_local_scope_head
                USING(tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK(tenant_id=current_setting('lcse.tenant_id',true))""",
            "DROP POLICY IF EXISTS lcse_local_proof_record_tenant_policy ON lcse_local_proof_record",
            """CREATE POLICY lcse_local_proof_record_tenant_policy ON lcse_local_proof_record
                USING(tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK(tenant_id=current_setting('lcse.tenant_id',true))""",
            "DROP POLICY IF EXISTS lcse_local_proof_impact_tenant_policy ON lcse_local_proof_impact",
            """CREATE POLICY lcse_local_proof_impact_tenant_policy ON lcse_local_proof_impact
                USING(tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK(tenant_id=current_setting('lcse.tenant_id',true))""",
            "DROP POLICY IF EXISTS lcse_local_scope_event_head_tenant_policy ON lcse_local_scope_event_head",
            """CREATE POLICY lcse_local_scope_event_head_tenant_policy ON lcse_local_scope_event_head
                USING(tenant_id=current_setting('lcse.tenant_id',true))
                WITH CHECK(tenant_id=current_setting('lcse.tenant_id',true))""",
            "DROP POLICY IF EXISTS lcse_local_scope_event_tenant_policy ON lcse_local_scope_event",
            """CREATE POLICY lcse_local_scope_event_tenant_policy ON lcse_local_scope_event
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

    def _append_event(self, cursor, tenant_id: str, *, scope_id: str,
                      version: int, action: str, payload: dict[str, Any],
                      occurred_at: str) -> None:
        cursor.execute(
            "INSERT INTO lcse_local_scope_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_local_scope_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        body = {
            "tenant_id": tenant_id, "sequence": sequence, "scope_id": scope_id,
            "version": version, "action": action, "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_local_scope_event(tenant_id,sequence,scope_id,version,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, scope_id, version, action, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_local_scope_event_head SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def create_scope(self, scope: LocalScope, *, now: datetime | None = None) -> LocalScopeVersion:
        tenant_id = self._tenant_id()
        if (not isinstance(scope, LocalScope) or scope.validate()
            or scope.tenant_ref != tenant_id):
            raise ValueError("LOCAL_SCOPE_INVALID_OR_TENANT_MISMATCH")
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        occurred_at = _aware(now or datetime.now(timezone.utc)).isoformat()
        payload = _scope_payload(scope)
        scope_digest = scope.scope_digest
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                    (tenant_id + ":scope:" + scope.scope_id,),
                )
                cursor.execute(
                    "SELECT current_version,current_scope_digest FROM lcse_local_scope_head "
                    "WHERE tenant_id=%s AND scope_id=%s FOR UPDATE",
                    (tenant_id, scope.scope_id),
                )
                raw_head = cursor.fetchone()
                if raw_head is not None:
                    head = self._row_dict(cursor, raw_head)
                    if head["current_scope_digest"] == scope_digest:
                        cursor.execute(
                            "SELECT parent_scope_digest,created_at FROM lcse_local_scope_version "
                            "WHERE tenant_id=%s AND scope_id=%s AND version=%s",
                            (tenant_id, scope.scope_id, head["current_version"]),
                        )
                        row = self._row_dict(cursor, cursor.fetchone())
                        connection.rollback()
                        return LocalScopeVersion(scope, head["current_version"],
                            row["parent_scope_digest"], row["created_at"])
                    raise ValueError("LOCAL_SCOPE_ALREADY_EXISTS_USE_EXPANSION")
                cursor.execute(
                    "INSERT INTO lcse_local_scope_version(tenant_id,scope_id,version,scope_digest,parent_scope_digest,payload_json,created_at) "
                    "VALUES(%s,%s,1,%s,'',%s::jsonb,%s)",
                    (tenant_id, scope.scope_id, scope_digest, _canonical(payload), occurred_at),
                )
                cursor.execute(
                    "INSERT INTO lcse_local_scope_head(tenant_id,scope_id,current_version,current_scope_digest) "
                    "VALUES(%s,%s,1,%s)",
                    (tenant_id, scope.scope_id, scope_digest),
                )
                self._append_event(cursor, tenant_id, scope_id=scope.scope_id, version=1,
                    action="SCOPE_CREATED", payload={"scope_digest": scope_digest,
                    "payload_digest": digest(payload)}, occurred_at=occurred_at)
            connection.commit()
            return LocalScopeVersion(scope, 1, "", occurred_at)
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_scope(self, scope_id: str, *, version: int | None = None) -> LocalScopeVersion | None:
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                if version is None:
                    cursor.execute(
                        "SELECT v.* FROM lcse_local_scope_head h JOIN lcse_local_scope_version v "
                        "ON v.tenant_id=h.tenant_id AND v.scope_id=h.scope_id AND v.version=h.current_version "
                        "WHERE h.tenant_id=%s AND h.scope_id=%s",
                        (tenant_id, scope_id),
                    )
                else:
                    cursor.execute(
                        "SELECT * FROM lcse_local_scope_version WHERE tenant_id=%s AND scope_id=%s AND version=%s",
                        (tenant_id, scope_id, version),
                    )
                raw = cursor.fetchone()
                if raw is None:
                    return None
                row = self._row_dict(cursor, raw)
                return LocalScopeVersion(
                    _scope_from_payload(self._json_object(row["payload_json"])),
                    row["version"], row["parent_scope_digest"], row["created_at"],
                )
        finally:
            connection.close()

    def record_proof(self, proof: LocalProofRecord, *, now: datetime | None = None) -> LocalProofRecordStatus:
        tenant_id = self._tenant_id()
        if (not isinstance(proof, LocalProofRecord) or proof.validate()
            or proof.scope.tenant_ref != tenant_id):
            raise ValueError("LOCAL_PROOF_RECORD_INVALID_OR_TENANT_MISMATCH")
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        occurred_at = _aware(now or datetime.now(timezone.utc)).isoformat()
        payload = _proof_payload(proof)
        proof_json = _canonical(payload)
        proof_digest = digest(payload)
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT current_scope_digest FROM lcse_local_scope_head "
                    "WHERE tenant_id=%s AND scope_id=%s FOR SHARE",
                    (tenant_id, proof.scope.scope_id),
                )
                head_raw = cursor.fetchone()
                if head_raw is None:
                    raise ValueError("LOCAL_PROOF_SCOPE_VERSION_NOT_FOUND")
                head = self._row_dict(cursor, head_raw)
                if head["current_scope_digest"] != proof.scope.scope_digest:
                    raise ValueError("LOCAL_PROOF_SCOPE_VERSION_NOT_CURRENT")
                cursor.execute(
                    "INSERT INTO lcse_local_proof_record(tenant_id,proof_ref,scope_id,scope_digest,payload_json,recorded_at) "
                    "VALUES(%s,%s,%s,%s,%s::jsonb,%s) ON CONFLICT(tenant_id,proof_ref) DO NOTHING RETURNING proof_ref",
                    (tenant_id, proof.proof_ref, proof.scope.scope_id, proof.scope.scope_digest,
                     proof_json, occurred_at),
                )
                inserted = cursor.fetchone()
                if inserted is None:
                    cursor.execute(
                        "SELECT payload_json,recorded_at FROM lcse_local_proof_record "
                        "WHERE tenant_id=%s AND proof_ref=%s", (tenant_id, proof.proof_ref),
                    )
                    old = self._row_dict(cursor, cursor.fetchone())
                    if _canonical(self._json_object(old["payload_json"])) != proof_json:
                        raise ValueError("LOCAL_PROOF_RECORD_IMMUTABLE_CONFLICT")
                    connection.rollback()
                    return LocalProofRecordStatus(proof, old["recorded_at"])
                self._append_event(cursor, tenant_id, scope_id=proof.scope.scope_id,
                    version=0, action="PROOF_RECORDED",
                    payload={"proof_ref": proof.proof_ref, "scope_digest": proof.scope.scope_digest,
                        "proof_digest": proof_digest, "verification_status": "RECORDED_UNVERIFIED"},
                    occurred_at=occurred_at)
            connection.commit()
            return LocalProofRecordStatus(proof, occurred_at)
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_proof(self, proof_ref: str) -> LocalProofRecordStatus | None:
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT payload_json,recorded_at FROM lcse_local_proof_record "
                    "WHERE tenant_id=%s AND proof_ref=%s", (tenant_id, proof_ref),
                )
                raw = cursor.fetchone()
                if raw is None:
                    return None
                row = self._row_dict(cursor, raw)
                return LocalProofRecordStatus(
                    _proof_from_payload(self._json_object(row["payload_json"])), row["recorded_at"],
                )
        finally:
            connection.close()

    def list_proofs(
        self, scope_id: str, *, scope_digest: str | None = None,
    ) -> tuple[LocalProofRecordStatus, ...]:
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                if scope_digest is None:
                    cursor.execute(
                        "SELECT payload_json,recorded_at FROM lcse_local_proof_record "
                        "WHERE tenant_id=%s AND scope_id=%s ORDER BY proof_ref",
                        (tenant_id, scope_id),
                    )
                else:
                    cursor.execute(
                        "SELECT payload_json,recorded_at FROM lcse_local_proof_record "
                        "WHERE tenant_id=%s AND scope_id=%s AND scope_digest=%s ORDER BY proof_ref",
                        (tenant_id, scope_id, scope_digest),
                    )
                rows = cursor.fetchall()
                return tuple(
                    LocalProofRecordStatus(
                        _proof_from_payload(self._json_object(self._row_dict(cursor, row)["payload_json"])),
                        self._row_dict(cursor, row)["recorded_at"],
                    )
                    for row in rows
                )
        finally:
            connection.close()

    def expand_scope(
        self, delta: ScopeExpansionDelta, *, expected_version: int,
        now: datetime | None = None,
    ) -> LocalScopeVersion:
        tenant_id = self._tenant_id()
        if (not isinstance(delta, ScopeExpansionDelta) or delta.validate()
            or delta.new_scope.tenant_ref != tenant_id):
            raise ValueError("LOCAL_SCOPE_DELTA_INVALID_OR_TENANT_MISMATCH")
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("LOCAL_SCOPE_EXPECTED_VERSION_INVALID")
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        occurred_at = _aware(now or datetime.now(timezone.utc)).isoformat()
        scope = delta.new_scope
        new_digest = scope.scope_digest
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT current_version,current_scope_digest FROM lcse_local_scope_head "
                    "WHERE tenant_id=%s AND scope_id=%s FOR UPDATE",
                    (tenant_id, scope.scope_id),
                )
                raw_head = cursor.fetchone()
                if raw_head is None:
                    raise ValueError("LOCAL_SCOPE_NOT_FOUND")
                head = self._row_dict(cursor, raw_head)
                if head["current_version"] != expected_version:
                    raise ValueError("LOCAL_SCOPE_VERSION_CONFLICT")
                if head["current_scope_digest"] == new_digest:
                    raise ValueError("LOCAL_SCOPE_EXPANSION_NO_CHANGE")
                cursor.execute(
                    "SELECT payload_json FROM lcse_local_scope_version "
                    "WHERE tenant_id=%s AND scope_id=%s AND version=%s",
                    (tenant_id, scope.scope_id, expected_version),
                )
                old_row = self._row_dict(cursor, cursor.fetchone())
                old_scope = _scope_from_payload(self._json_object(old_row["payload_json"]))
                if old_scope.scope_digest != head["current_scope_digest"]:
                    raise ValueError("LOCAL_SCOPE_HEAD_DIGEST_MISMATCH")
                cursor.execute(
                    "SELECT payload_json FROM lcse_local_proof_record "
                    "WHERE tenant_id=%s AND scope_id=%s ORDER BY proof_ref",
                    (tenant_id, scope.scope_id),
                )
                proof_rows = cursor.fetchall()
                impacts = []
                for raw in proof_rows:
                    proof = _proof_from_payload(self._json_object(self._row_dict(cursor, raw)["payload_json"]))
                    impact = assess_proof_impact(proof, delta)
                    impacts.append((proof.proof_ref, _impact_payload(impact)))
                next_version = expected_version + 1
                cursor.execute(
                    "INSERT INTO lcse_local_scope_version(tenant_id,scope_id,version,scope_digest,parent_scope_digest,payload_json,created_at) "
                    "VALUES(%s,%s,%s,%s,%s,%s::jsonb,%s)",
                    (tenant_id, scope.scope_id, next_version, new_digest, head["current_scope_digest"],
                     _canonical(_scope_payload(scope)), occurred_at),
                )
                cursor.execute(
                    "UPDATE lcse_local_scope_head SET current_version=%s,current_scope_digest=%s "
                    "WHERE tenant_id=%s AND scope_id=%s AND current_version=%s",
                    (next_version, new_digest, tenant_id, scope.scope_id, expected_version),
                )
                if cursor.rowcount != 1:
                    raise ValueError("LOCAL_SCOPE_VERSION_CONFLICT")
                for proof_ref, impact_payload in impacts:
                    cursor.execute(
                        "INSERT INTO lcse_local_proof_impact(tenant_id,proof_ref,scope_id,new_scope_digest,payload_json,recorded_at) "
                        "VALUES(%s,%s,%s,%s,%s::jsonb,%s)",
                        (tenant_id, proof_ref, scope.scope_id, new_digest, _canonical(impact_payload), occurred_at),
                    )
                    self._append_event(cursor, tenant_id, scope_id=scope.scope_id,
                        version=next_version, action="PROOF_IMPACT_ASSESSED",
                        payload={"proof_ref": proof_ref, "new_scope_digest": new_digest,
                            "impact_digest": digest(impact_payload)}, occurred_at=occurred_at)
                delta_payload = {
                    "new_scope_digest": new_digest,
                    "parent_scope_digest": head["current_scope_digest"],
                    "delta_digest": _delta_digest(delta),
                    "delta": asdict(delta),
                    "proof_impacts": [{"proof_ref": proof_ref,
                        "impact_digest": digest(impact_payload)} for proof_ref, impact_payload in impacts],
                }
                self._append_event(cursor, tenant_id, scope_id=scope.scope_id,
                    version=next_version, action="SCOPE_EXPANDED",
                    payload=delta_payload, occurred_at=occurred_at)
            connection.commit()
            return LocalScopeVersion(scope, next_version, head["current_scope_digest"], occurred_at)
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_proof_impact(self, proof_ref: str, new_scope_digest: str) -> ProofImpact | None:
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT payload_json FROM lcse_local_proof_impact "
                    "WHERE tenant_id=%s AND proof_ref=%s AND new_scope_digest=%s",
                    (tenant_id, proof_ref, new_scope_digest),
                )
                raw = cursor.fetchone()
                if raw is None:
                    return None
                return _impact_from_payload(self._json_object(self._row_dict(cursor, raw)["payload_json"]))
        finally:
            connection.close()

    def events(self, scope_id: str) -> tuple[dict[str, Any], ...]:
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT sequence,version,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_local_scope_event WHERE tenant_id=%s AND scope_id=%s ORDER BY sequence",
                    (tenant_id, scope_id),
                )
                return tuple(
                    {
                        "sequence": row["sequence"], "version": row["version"],
                        "action": row["action"], "previous_hash": row["previous_hash"],
                        "event_hash": row["event_hash"],
                        "payload": self._json_object(row["payload_json"]),
                        "occurred_at": row["occurred_at"],
                    }
                    for row in (self._row_dict(cursor, raw) for raw in cursor.fetchall())
                )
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
                    "SELECT * FROM lcse_local_scope_version WHERE tenant_id=%s ORDER BY scope_id,version",
                    (tenant_id,),
                )
                versions = cursor.fetchall()
                by_scope: dict[str, list[dict[str, Any]]] = {}
                scope_digests = set()
                for raw in versions:
                    row = self._row_dict(cursor, raw)
                    scope = _scope_from_payload(self._json_object(row["payload_json"]))
                    payload = _scope_payload(scope)
                    if (scope.validate() or scope.tenant_ref != tenant_id
                        or scope.scope_id != row["scope_id"] or scope.scope_digest != row["scope_digest"]
                        or _canonical(payload) != _canonical(self._json_object(row["payload_json"]))):
                        return False
                    by_scope.setdefault(row["scope_id"], []).append(row)
                    scope_digests.add((row["scope_id"], row["scope_digest"]))

                cursor.execute("SELECT * FROM lcse_local_scope_head WHERE tenant_id=%s", (tenant_id,))
                heads = [self._row_dict(cursor, raw) for raw in cursor.fetchall()]
                if {row["scope_id"] for row in heads} != set(by_scope):
                    return False
                for scope_id, rows in by_scope.items():
                    previous = ""
                    for expected, row in enumerate(rows, start=1):
                        if row["version"] != expected or row["parent_scope_digest"] != previous:
                            return False
                        previous = row["scope_digest"]
                    head = next((item for item in heads if item["scope_id"] == scope_id), None)
                    if head is None or (head["current_version"], head["current_scope_digest"]) != (
                        rows[-1]["version"], rows[-1]["scope_digest"],
                    ):
                        return False

                cursor.execute("SELECT * FROM lcse_local_proof_record WHERE tenant_id=%s", (tenant_id,))
                proof_rows = cursor.fetchall()
                proof_map = {}
                for raw in proof_rows:
                    row = self._row_dict(cursor, raw)
                    proof = _proof_from_payload(self._json_object(row["payload_json"]))
                    payload = _proof_payload(proof)
                    if (proof.validate() or proof.scope.tenant_ref != tenant_id
                        or proof.proof_ref != row["proof_ref"] or proof.scope.scope_id != row["scope_id"]
                        or proof.scope.scope_digest != row["scope_digest"]
                        or (row["scope_id"], row["scope_digest"]) not in scope_digests
                        or _canonical(payload) != _canonical(self._json_object(row["payload_json"]))):
                        return False
                    proof_map[row["proof_ref"]] = proof

                cursor.execute("SELECT * FROM lcse_local_proof_impact WHERE tenant_id=%s", (tenant_id,))
                impact_rows = cursor.fetchall()
                impact_map = {}
                for raw in impact_rows:
                    row = self._row_dict(cursor, raw)
                    impact = _impact_from_payload(self._json_object(row["payload_json"]))
                    payload = _impact_payload(impact)
                    proof = proof_map.get(row["proof_ref"])
                    if (impact.proof_ref != row["proof_ref"] or proof is None
                        or proof.scope.scope_id != row["scope_id"]
                        or impact.new_scope_digest != row["new_scope_digest"]
                        or _canonical(payload) != _canonical(self._json_object(row["payload_json"]))
                        or (proof.scope.scope_id, row["new_scope_digest"]) not in scope_digests):
                        return False
                    impact_map[(row["proof_ref"], row["new_scope_digest"])] = digest(payload)

                cursor.execute(
                    "SELECT * FROM lcse_local_scope_event WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,),
                )
                events = cursor.fetchall()
                previous_hash = ""
                seen_scope_versions = set()
                seen_proofs = set()
                seen_impacts = set()
                for expected_sequence, raw in enumerate(events, start=1):
                    row = self._row_dict(cursor, raw)
                    if row["sequence"] != expected_sequence or row["previous_hash"] != previous_hash:
                        return False
                    payload = self._json_object(row["payload_json"])
                    body = {
                        "tenant_id": tenant_id, "sequence": row["sequence"],
                        "scope_id": row["scope_id"], "version": row["version"],
                        "action": row["action"], "previous_hash": row["previous_hash"],
                        "payload": payload, "occurred_at": row["occurred_at"],
                    }
                    if digest(body) != row["event_hash"]:
                        return False
                    action = row["action"]
                    if action == "SCOPE_CREATED":
                        key = (row["scope_id"], row["version"])
                        version_row = next((item for item in by_scope.get(row["scope_id"], ())
                            if item["version"] == row["version"]), None)
                        if (key in seen_scope_versions or version_row is None or row["version"] != 1
                            or payload.get("scope_digest") != version_row["scope_digest"]
                            or payload.get("payload_digest") != digest(
                                self._json_object(version_row["payload_json"])
                            )):
                            return False
                        seen_scope_versions.add(key)
                    elif action == "SCOPE_EXPANDED":
                        key = (row["scope_id"], row["version"])
                        version_row = next((item for item in by_scope.get(row["scope_id"], ())
                            if item["version"] == row["version"]), None)
                        if (key in seen_scope_versions or version_row is None or row["version"] <= 1
                            or payload.get("new_scope_digest") != version_row["scope_digest"]
                            or payload.get("parent_scope_digest") != version_row["parent_scope_digest"]):
                            return False
                        try:
                            delta = _delta_from_payload(payload["delta"])
                        except (TypeError, ValueError, KeyError, AttributeError):
                            return False
                        if (delta.validate() or delta.new_scope.tenant_ref != tenant_id
                            or _delta_digest(delta) != payload.get("delta_digest")
                            or delta.new_scope.scope_digest != version_row["scope_digest"]
                            or _canonical(_scope_payload(delta.new_scope)) != _canonical(
                                self._json_object(version_row["payload_json"])
                            )):
                            return False
                        expected_impacts = set()
                        for proof_ref in seen_proofs:
                            proof = proof_map.get(proof_ref)
                            if proof is None or proof.scope.scope_id != row["scope_id"]:
                                continue
                            expected_impact = assess_proof_impact(proof, delta)
                            expected_payload = _impact_payload(expected_impact)
                            expected_digest = digest(expected_payload)
                            expected_impacts.add((proof_ref, expected_digest))
                            if impact_map.get((proof_ref, version_row["scope_digest"])) != expected_digest:
                                return False
                        declared = {
                            (item["proof_ref"], item["impact_digest"])
                            for item in payload.get("proof_impacts", ())
                        }
                        if declared != expected_impacts:
                            return False
                        seen_scope_versions.add(key)
                    elif action == "PROOF_RECORDED":
                        proof_ref = payload.get("proof_ref")
                        proof = proof_map.get(proof_ref)
                        if (proof_ref in seen_proofs or proof is None or row["version"] != 0
                            or row["scope_id"] != proof.scope.scope_id
                            or payload.get("scope_digest") != proof.scope.scope_digest
                            or payload.get("proof_digest") != digest(_proof_payload(proof))
                            or payload.get("verification_status") != "RECORDED_UNVERIFIED"):
                            return False
                        seen_proofs.add(proof_ref)
                    elif action == "PROOF_IMPACT_ASSESSED":
                        proof_ref = payload.get("proof_ref")
                        new_digest = payload.get("new_scope_digest")
                        proof = proof_map.get(proof_ref)
                        target_scope = next((item for item in by_scope.get(row["scope_id"], ())
                            if item["scope_digest"] == new_digest), None)
                        if ((proof_ref, new_digest) in seen_impacts
                            or proof is None or proof.scope.scope_id != row["scope_id"]
                            or target_scope is None or row["version"] != target_scope["version"]
                            or row["version"] < 2 or (proof_ref, new_digest) not in impact_map
                            or payload.get("impact_digest") != impact_map[(proof_ref, new_digest)]):
                            return False
                        seen_impacts.add((proof_ref, new_digest))
                    else:
                        return False
                    previous_hash = row["event_hash"]

                expected_scope_versions = {
                    (scope_id, row["version"])
                    for scope_id, rows in by_scope.items() for row in rows
                }
                if (seen_scope_versions != expected_scope_versions
                    or seen_proofs != set(proof_map) or seen_impacts != set(impact_map)):
                    return False
                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_local_scope_event_head WHERE tenant_id=%s",
                    (tenant_id,),
                )
                raw_event_head = cursor.fetchone()
                if raw_event_head is None:
                    if events:
                        return False
                    last_sequence, last_hash = 0, ""
                else:
                    event_head = self._row_dict(cursor, raw_event_head)
                    last_sequence, last_hash = event_head["last_sequence"], event_head["last_hash"]
                if last_sequence != len(events) or last_hash != previous_hash:
                    return False
            connection.commit()
            return True
        except (TypeError, ValueError, KeyError, AttributeError, json.JSONDecodeError, RecursionError):
            connection.rollback()
            return False
        except Exception:
            connection.rollback()
            return False
        finally:
            connection.close()
