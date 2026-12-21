"""Append-only local-scope and proof-lineage reference store.

This SQLite adapter records scope versions, unverified proof metadata and
proof-impact decisions. It never upgrades a recorded proof to verified.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import sqlite3
from pathlib import Path
from typing import Any

from .eag_ps import digest
from .locality import (
    LocalScope, LocalProofRecord, ScopeExpansionDelta, ProofImpact,
    ProofKind, ProofImpactKind, assess_proof_impact,
)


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


@dataclass(frozen=True)
class LocalScopeVersion:
    scope: LocalScope
    version: int
    parent_scope_digest: str
    created_at: str

    @property
    def scope_digest(self) -> str:
        return self.scope.scope_digest


@dataclass(frozen=True)
class LocalProofRecordStatus:
    proof: LocalProofRecord
    recorded_at: str
    verification_status: str = "RECORDED_UNVERIFIED"


class SQLiteLocalScopeStore:
    """Single-node CAS ledger with an append-only hash chain.

    Hash chaining is tamper-evident, not WORM, not a distributed log and not a
    production trust root. Proof metadata remains unverified until an external
    independent checker and trusted receipt system attest it.
    """

    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path == ":memory:":
            raise ValueError("LOCAL_SCOPE_STORE_MEMORY_DATABASE_UNSUPPORTED")
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=30000")
        connection.execute("PRAGMA synchronous=FULL")
        return connection

    def initialize(self) -> None:
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS lcse_local_scope_head (
                    scope_id TEXT PRIMARY KEY,
                    current_version INTEGER NOT NULL,
                    current_scope_digest TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_local_scope_version (
                    scope_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    scope_digest TEXT NOT NULL,
                    parent_scope_digest TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(scope_id, version),
                    UNIQUE(scope_id, scope_digest)
                );
                CREATE TABLE IF NOT EXISTS lcse_local_proof_record (
                    proof_ref TEXT PRIMARY KEY,
                    scope_id TEXT NOT NULL,
                    scope_digest TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    recorded_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_local_proof_impact (
                    proof_ref TEXT NOT NULL,
                    new_scope_digest TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    PRIMARY KEY(proof_ref, new_scope_digest)
                );
                CREATE TABLE IF NOT EXISTS lcse_local_scope_event (
                    sequence INTEGER PRIMARY KEY,
                    scope_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL
                );
            """)
        finally:
            connection.close()

    def _append_event(self, connection: sqlite3.Connection, *, scope_id: str,
                      version: int, action: str, payload: dict[str, Any],
                      occurred_at: str) -> None:
        previous = connection.execute(
            "SELECT sequence,event_hash FROM lcse_local_scope_event ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        sequence = previous["sequence"] + 1 if previous else 1
        previous_hash = previous["event_hash"] if previous else ""
        body = {
            "sequence": sequence, "scope_id": scope_id, "version": version,
            "action": action, "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        connection.execute(
            "INSERT INTO lcse_local_scope_event(sequence,scope_id,version,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (sequence, scope_id, version, action, previous_hash, digest(body),
             _canonical(payload), occurred_at),
        )

    def create_scope(self, scope: LocalScope, *, now: datetime | None = None) -> LocalScopeVersion:
        if not isinstance(scope, LocalScope) or scope.validate():
            raise ValueError("LOCAL_SCOPE_INVALID")
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        occurred_at = _aware(now or datetime.now(timezone.utc)).isoformat()
        payload = _scope_payload(scope)
        scope_digest = scope.scope_digest
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            head = connection.execute(
                "SELECT current_version,current_scope_digest FROM lcse_local_scope_head WHERE scope_id=?",
                (scope.scope_id,),
            ).fetchone()
            if head:
                if head["current_scope_digest"] == scope_digest:
                    row = connection.execute(
                        "SELECT parent_scope_digest,created_at FROM lcse_local_scope_version WHERE scope_id=? AND version=?",
                        (scope.scope_id, head["current_version"]),
                    ).fetchone()
                    connection.rollback()
                    return LocalScopeVersion(scope, head["current_version"],
                        row["parent_scope_digest"], row["created_at"])
                raise ValueError("LOCAL_SCOPE_ALREADY_EXISTS_USE_EXPANSION")
            connection.execute(
                "INSERT INTO lcse_local_scope_version(scope_id,version,scope_digest,parent_scope_digest,payload_json,created_at) VALUES(?,?,?,?,?,?)",
                (scope.scope_id, 1, scope_digest, "", _canonical(payload), occurred_at),
            )
            connection.execute(
                "INSERT INTO lcse_local_scope_head(scope_id,current_version,current_scope_digest) VALUES(?,?,?)",
                (scope.scope_id, 1, scope_digest),
            )
            self._append_event(connection, scope_id=scope.scope_id, version=1,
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
        connection = self._connect()
        try:
            if version is None:
                row = connection.execute(
                    "SELECT v.* FROM lcse_local_scope_head h JOIN lcse_local_scope_version v "
                    "ON v.scope_id=h.scope_id AND v.version=h.current_version WHERE h.scope_id=?",
                    (scope_id,),
                ).fetchone()
            else:
                row = connection.execute(
                    "SELECT * FROM lcse_local_scope_version WHERE scope_id=? AND version=?",
                    (scope_id, version),
                ).fetchone()
            if row is None:
                return None
            return LocalScopeVersion(_scope_from_payload(json.loads(row["payload_json"])),
                row["version"], row["parent_scope_digest"], row["created_at"])
        finally:
            connection.close()

    def record_proof(self, proof: LocalProofRecord, *, now: datetime | None = None) -> LocalProofRecordStatus:
        if not isinstance(proof, LocalProofRecord) or proof.validate():
            raise ValueError("LOCAL_PROOF_RECORD_INVALID")
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        occurred_at = _aware(now or datetime.now(timezone.utc)).isoformat()
        payload = _proof_payload(proof)
        proof_json = _canonical(payload)
        proof_digest = digest(payload)
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            scope_row = connection.execute(
                "SELECT current_scope_digest FROM lcse_local_scope_head WHERE scope_id=?",
                (proof.scope.scope_id,),
            ).fetchone()
            if scope_row is None:
                raise ValueError("LOCAL_PROOF_SCOPE_VERSION_NOT_FOUND")
            if scope_row["current_scope_digest"] != proof.scope.scope_digest:
                raise ValueError("LOCAL_PROOF_SCOPE_VERSION_NOT_CURRENT")
            old = connection.execute(
                "SELECT payload_json,recorded_at FROM lcse_local_proof_record WHERE proof_ref=?",
                (proof.proof_ref,),
            ).fetchone()
            if old:
                if old["payload_json"] != proof_json:
                    raise ValueError("LOCAL_PROOF_RECORD_IMMUTABLE_CONFLICT")
                connection.rollback()
                return LocalProofRecordStatus(proof, old["recorded_at"])
            connection.execute(
                "INSERT INTO lcse_local_proof_record(proof_ref,scope_id,scope_digest,payload_json,recorded_at) VALUES(?,?,?,?,?)",
                (proof.proof_ref, proof.scope.scope_id, proof.scope.scope_digest, proof_json, occurred_at),
            )
            self._append_event(connection, scope_id=proof.scope.scope_id,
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
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT payload_json,recorded_at FROM lcse_local_proof_record WHERE proof_ref=?",
                (proof_ref,),
            ).fetchone()
            if row is None:
                return None
            return LocalProofRecordStatus(_proof_from_payload(json.loads(row["payload_json"])),
                row["recorded_at"])
        finally:
            connection.close()

    def list_proofs(
        self, scope_id: str, *, scope_digest: str | None = None,
    ) -> tuple[LocalProofRecordStatus, ...]:
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            if scope_digest is None:
                rows = connection.execute(
                    "SELECT payload_json,recorded_at FROM lcse_local_proof_record "
                    "WHERE scope_id=? ORDER BY proof_ref", (scope_id,),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT payload_json,recorded_at FROM lcse_local_proof_record "
                    "WHERE scope_id=? AND scope_digest=? ORDER BY proof_ref",
                    (scope_id, scope_digest),
                ).fetchall()
            return tuple(
                LocalProofRecordStatus(_proof_from_payload(json.loads(row["payload_json"])), row["recorded_at"])
                for row in rows
            )
        finally:
            connection.close()

    def expand_scope(self, delta: ScopeExpansionDelta, *, expected_version: int,
                     now: datetime | None = None) -> LocalScopeVersion:
        if not isinstance(delta, ScopeExpansionDelta) or delta.validate():
            raise ValueError("LOCAL_SCOPE_DELTA_INVALID")
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("LOCAL_SCOPE_EXPECTED_VERSION_INVALID")
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        occurred_at = _aware(now or datetime.now(timezone.utc)).isoformat()
        scope = delta.new_scope
        new_digest = scope.scope_digest
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            head = connection.execute(
                "SELECT current_version,current_scope_digest FROM lcse_local_scope_head WHERE scope_id=?",
                (scope.scope_id,),
            ).fetchone()
            if head is None:
                raise ValueError("LOCAL_SCOPE_NOT_FOUND")
            if head["current_version"] != expected_version:
                raise ValueError("LOCAL_SCOPE_VERSION_CONFLICT")
            if head["current_scope_digest"] == new_digest:
                raise ValueError("LOCAL_SCOPE_EXPANSION_NO_CHANGE")
            old_row = connection.execute(
                "SELECT payload_json FROM lcse_local_scope_version WHERE scope_id=? AND version=?",
                (scope.scope_id, expected_version),
            ).fetchone()
            old_scope = _scope_from_payload(json.loads(old_row["payload_json"]))
            if old_scope.scope_digest != head["current_scope_digest"]:
                raise ValueError("LOCAL_SCOPE_HEAD_DIGEST_MISMATCH")
            proofs = connection.execute(
                "SELECT payload_json FROM lcse_local_proof_record WHERE scope_id=? ORDER BY proof_ref",
                (scope.scope_id,),
            ).fetchall()
            impacts = []
            for row in proofs:
                proof = _proof_from_payload(json.loads(row["payload_json"]))
                impact = assess_proof_impact(proof, delta)
                impact_payload = _impact_payload(impact)
                impacts.append({"proof_ref": proof.proof_ref, "impact": impact_payload})
            next_version = expected_version + 1
            connection.execute(
                "INSERT INTO lcse_local_scope_version(scope_id,version,scope_digest,parent_scope_digest,payload_json,created_at) VALUES(?,?,?,?,?,?)",
                (scope.scope_id, next_version, new_digest, head["current_scope_digest"],
                 _canonical(_scope_payload(scope)), occurred_at),
            )
            updated = connection.execute(
                "UPDATE lcse_local_scope_head SET current_version=?,current_scope_digest=? WHERE scope_id=? AND current_version=?",
                (next_version, new_digest, scope.scope_id, expected_version),
            )
            if updated.rowcount != 1:
                raise ValueError("LOCAL_SCOPE_VERSION_CONFLICT")
            for item in impacts:
                proof_ref = item["proof_ref"]
                impact_payload = item["impact"]
                connection.execute(
                    "INSERT INTO lcse_local_proof_impact(proof_ref,new_scope_digest,payload_json,recorded_at) VALUES(?,?,?,?)",
                    (proof_ref, new_digest, _canonical(impact_payload), occurred_at),
                )
                self._append_event(connection, scope_id=scope.scope_id,
                    version=next_version, action="PROOF_IMPACT_ASSESSED",
                    payload={"proof_ref": proof_ref, "new_scope_digest": new_digest,
                             "impact_digest": digest(impact_payload)}, occurred_at=occurred_at)
            delta_payload = {
                "new_scope_digest": new_digest,
                "parent_scope_digest": head["current_scope_digest"],
                "delta_digest": _delta_digest(delta),
                "delta": asdict(delta),
                "proof_impacts": [{"proof_ref": x["proof_ref"],
                    "impact_digest": digest(x["impact"])} for x in impacts],
            }
            self._append_event(connection, scope_id=scope.scope_id,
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
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT payload_json FROM lcse_local_proof_impact WHERE proof_ref=? AND new_scope_digest=?",
                (proof_ref, new_scope_digest),
            ).fetchone()
            return _impact_from_payload(json.loads(row["payload_json"])) if row else None
        finally:
            connection.close()

    def events(self, scope_id: str) -> tuple[dict[str, Any], ...]:
        if not self.verify_integrity():
            raise ValueError("LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            rows = connection.execute(
                "SELECT sequence,version,action,previous_hash,event_hash,payload_json,occurred_at "
                "FROM lcse_local_scope_event WHERE scope_id=? ORDER BY sequence", (scope_id,),
            ).fetchall()
            return tuple({"sequence": row["sequence"], "version": row["version"],
                "action": row["action"], "previous_hash": row["previous_hash"],
                "event_hash": row["event_hash"], "payload": json.loads(row["payload_json"]),
                "occurred_at": row["occurred_at"]} for row in rows)
        finally:
            connection.close()

    def verify_integrity(self) -> bool:
        connection = self._connect()
        try:
            versions = connection.execute(
                "SELECT * FROM lcse_local_scope_version ORDER BY scope_id,version"
            ).fetchall()
            by_scope: dict[str, list[sqlite3.Row]] = {}
            scope_digests = set()
            for row in versions:
                scope = _scope_from_payload(json.loads(row["payload_json"]))
                payload = _scope_payload(scope)
                if (scope.validate() or scope.scope_id != row["scope_id"]
                    or scope.scope_digest != row["scope_digest"]
                    or _canonical(payload) != row["payload_json"]):
                    return False
                by_scope.setdefault(row["scope_id"], []).append(row)
                scope_digests.add((row["scope_id"], row["scope_digest"]))
            heads = connection.execute("SELECT * FROM lcse_local_scope_head").fetchall()
            if {row["scope_id"] for row in heads} != set(by_scope):
                return False
            for scope_id, rows in by_scope.items():
                previous = ""
                for expected, row in enumerate(rows, start=1):
                    if row["version"] != expected or row["parent_scope_digest"] != previous:
                        return False
                    previous = row["scope_digest"]
                head = next((x for x in heads if x["scope_id"] == scope_id), None)
                if head is None or (head["current_version"], head["current_scope_digest"]) != (
                    rows[-1]["version"], rows[-1]["scope_digest"]
                ):
                    return False

            proofs = connection.execute("SELECT * FROM lcse_local_proof_record").fetchall()
            proof_map = {}
            for row in proofs:
                proof = _proof_from_payload(json.loads(row["payload_json"]))
                payload = _proof_payload(proof)
                if (proof.validate() or proof.proof_ref != row["proof_ref"]
                    or proof.scope.scope_id != row["scope_id"]
                    or proof.scope.scope_digest != row["scope_digest"]
                    or (row["scope_id"], row["scope_digest"]) not in scope_digests
                    or _canonical(payload) != row["payload_json"]):
                    return False
                proof_map[row["proof_ref"]] = proof

            impacts = connection.execute("SELECT * FROM lcse_local_proof_impact").fetchall()
            impact_map = {}
            for row in impacts:
                impact = _impact_from_payload(json.loads(row["payload_json"]))
                payload = _impact_payload(impact)
                proof = proof_map.get(row["proof_ref"])
                if (impact.proof_ref != row["proof_ref"] or proof is None
                    or impact.new_scope_digest != row["new_scope_digest"]
                    or _canonical(payload) != row["payload_json"]
                    or (proof.scope.scope_id, row["new_scope_digest"]) not in scope_digests):
                    return False
                impact_map[(row["proof_ref"], row["new_scope_digest"])] = digest(payload)

            events = connection.execute(
                "SELECT * FROM lcse_local_scope_event ORDER BY sequence"
            ).fetchall()
            previous_hash = ""
            seen_scope_versions = set()
            seen_proofs = set()
            seen_impacts = set()
            for expected, row in enumerate(events, start=1):
                if row["sequence"] != expected or row["previous_hash"] != previous_hash:
                    return False
                payload = json.loads(row["payload_json"])
                if _canonical(payload) != row["payload_json"]:
                    return False
                body = {"sequence": row["sequence"], "scope_id": row["scope_id"],
                    "version": row["version"], "action": row["action"],
                    "previous_hash": row["previous_hash"], "payload": payload,
                    "occurred_at": row["occurred_at"]}
                if digest(body) != row["event_hash"]:
                    return False
                action = row["action"]
                if action == "SCOPE_CREATED":
                    key = (row["scope_id"], row["version"])
                    version_row = next((x for x in by_scope.get(row["scope_id"], ())
                        if x["version"] == row["version"]), None)
                    if (version_row is None or row["version"] != 1
                        or payload.get("scope_digest") != version_row["scope_digest"]
                        or payload.get("payload_digest") != digest(json.loads(version_row["payload_json"]))):
                        return False
                    seen_scope_versions.add(key)
                elif action == "SCOPE_EXPANDED":
                    key = (row["scope_id"], row["version"])
                    version_row = next((x for x in by_scope.get(row["scope_id"], ())
                        if x["version"] == row["version"]), None)
                    if (version_row is None or row["version"] <= 1
                        or payload.get("new_scope_digest") != version_row["scope_digest"]
                        or payload.get("parent_scope_digest") != version_row["parent_scope_digest"]):
                        return False
                    try:
                        delta = _delta_from_payload(payload["delta"])
                    except (TypeError, ValueError, KeyError, AttributeError):
                        return False
                    if (delta.validate() or _delta_digest(delta) != payload.get("delta_digest")
                        or delta.new_scope.scope_digest != version_row["scope_digest"]
                        or _canonical(_scope_payload(delta.new_scope)) != version_row["payload_json"]):
                        return False
                    expected = set()
                    for proof_ref in seen_proofs:
                        proof = proof_map.get(proof_ref)
                        if proof is None or proof.scope.scope_id != row["scope_id"]:
                            continue
                        expected_impact = assess_proof_impact(proof, delta)
                        expected_payload = _impact_payload(expected_impact)
                        expected_digest = digest(expected_payload)
                        expected.add((proof_ref, expected_digest))
                        if impact_map.get((proof_ref, version_row["scope_digest"])) != expected_digest:
                            return False
                    declared = {(x["proof_ref"], x["impact_digest"]) for x in payload.get("proof_impacts", ())}
                    if declared != expected:
                        return False
                    seen_scope_versions.add(key)
                elif action == "PROOF_RECORDED":
                    proof_ref = payload.get("proof_ref")
                    proof = proof_map.get(proof_ref)
                    if (proof is None or row["version"] != 0 or row["scope_id"] != proof.scope.scope_id
                        or payload.get("scope_digest") != proof.scope.scope_digest
                        or payload.get("proof_digest") != digest(_proof_payload(proof))
                        or payload.get("verification_status") != "RECORDED_UNVERIFIED"):
                        return False
                    seen_proofs.add(proof_ref)
                elif action == "PROOF_IMPACT_ASSESSED":
                    proof_ref = payload.get("proof_ref")
                    new_digest = payload.get("new_scope_digest")
                    proof = proof_map.get(proof_ref)
                    target_scope = next((x for x in by_scope.get(row["scope_id"], ())
                        if x["scope_digest"] == new_digest), None)
                    if (proof is None or proof.scope.scope_id != row["scope_id"]
                        or target_scope is None or row["version"] != target_scope["version"]
                        or row["version"] < 2 or (proof_ref, new_digest) not in impact_map
                        or payload.get("impact_digest") != impact_map[(proof_ref, new_digest)]):
                        return False
                    seen_impacts.add((proof_ref, new_digest))
                else:
                    return False
                previous_hash = row["event_hash"]

            expected_scope_versions = {(scope_id, row["version"])
                for scope_id, rows in by_scope.items() for row in rows}
            if seen_scope_versions != expected_scope_versions:
                return False
            if seen_proofs != set(proof_map):
                return False
            if seen_impacts != set(impact_map):
                return False
            return True
        except (TypeError, ValueError, KeyError, AttributeError, json.JSONDecodeError,
                sqlite3.Error, RecursionError, StopIteration):
            return False
        finally:
            connection.close()
