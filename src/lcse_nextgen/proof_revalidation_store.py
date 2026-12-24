"""SQLite reference persistence for local proof revalidation plans and receipts.

This is a single-database transactional reference adapter. It provides CAS,
idempotent receipt application, immutable proof history, and a tamper-evident
event chain. It is not a distributed queue, PostgreSQL/RLS store, WORM audit
service, or production PKI/KMS integration.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import sqlite3
from pathlib import Path
from typing import Any

from .eag_ps import digest
from .locality import LocalProofRecord, LocalScope, ProofKind, ProofImpactKind
from .proof_revalidation import (
    ProofRevalidationAction, ProofRevalidationCoordinator, ProofRevalidationOutcome,
    ProofRevalidationPlan, ProofRevalidationReceipt, ProofRevalidationStatus,
    ProofRevalidationTask, ProofRevalidationVerifier,
)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _scope_to_dict(scope: LocalScope) -> dict[str, Any]:
    value = asdict(scope)
    if not scope.related_claim_refs:
        value.pop("related_claim_refs", None)
    return value


def _scope_from_dict(value: dict[str, Any]) -> LocalScope:
    data = dict(value)
    data["assumptions"] = tuple(data.get("assumptions", ()))
    data["related_claim_refs"] = tuple(data.get("related_claim_refs", ()))
    return LocalScope(**data)


def _proof_to_dict(proof: LocalProofRecord) -> dict[str, Any]:
    value = asdict(proof)
    value["scope"] = _scope_to_dict(proof.scope)
    value["proof_kind"] = proof.proof_kind.value
    return value


def _proof_from_dict(value: dict[str, Any]) -> LocalProofRecord:
    data = dict(value)
    data["scope"] = _scope_from_dict(data["scope"])
    data["proof_kind"] = ProofKind(data["proof_kind"])
    for name in ("dependency_refs", "evidence_refs", "assumption_refs"):
        data[name] = tuple(data.get(name, ()))
    return LocalProofRecord(**data)


def _task_to_dict(task: ProofRevalidationTask) -> dict[str, Any]:
    return {"task_id": task.task_id, **task.body()}


def _task_from_dict(value: dict[str, Any]) -> ProofRevalidationTask:
    data = dict(value)
    data["impact"] = ProofImpactKind(data["impact"])
    data["action"] = ProofRevalidationAction(data["action"])
    data["invalidation_reasons"] = tuple(data.get("invalidation_reasons", ()))
    data["depends_on_proof_refs"] = tuple(data.get("depends_on_proof_refs", ()))
    return ProofRevalidationTask(**data)


def _plan_to_dict(plan: ProofRevalidationPlan) -> dict[str, Any]:
    return {
        "plan_id": plan.plan_id,
        "new_scope": _scope_to_dict(plan.new_scope),
        "tasks": [_task_to_dict(task) for task in plan.tasks],
        "retained_old_scope_proof_refs": list(plan.retained_old_scope_proof_refs),
        "created_at": plan.created_at,
    }


def _plan_from_dict(value: dict[str, Any]) -> ProofRevalidationPlan:
    data = dict(value)
    data["new_scope"] = _scope_from_dict(data["new_scope"])
    data["tasks"] = tuple(_task_from_dict(item) for item in data.get("tasks", ()))
    data["retained_old_scope_proof_refs"] = tuple(data.get("retained_old_scope_proof_refs", ()))
    return ProofRevalidationPlan(**data)


def _receipt_to_dict(receipt: ProofRevalidationReceipt) -> dict[str, Any]:
    return {**receipt.body(), "signature": receipt.signature}


def _receipt_from_dict(value: dict[str, Any]) -> ProofRevalidationReceipt:
    data = dict(value)
    data["status"] = ProofRevalidationStatus(data["status"])
    for name in ("dependency_refs", "evidence_refs", "assumption_refs"):
        data[name] = tuple(data.get(name, ()))
    return ProofRevalidationReceipt(**data)


def _outcome_to_dict(outcome: ProofRevalidationOutcome) -> dict[str, Any]:
    return {
        "plan_id": outcome.plan_id,
        "task_id": outcome.task_id,
        "status": outcome.status.value,
        "historical_proof_ref": outcome.historical_proof_ref,
        "historical_proof_retained": outcome.historical_proof_retained,
        "new_proof": _proof_to_dict(outcome.new_proof) if outcome.new_proof else None,
        "receipt_digest": outcome.receipt_digest,
    }


def _outcome_from_dict(value: dict[str, Any]) -> ProofRevalidationOutcome:
    data = dict(value)
    data["status"] = ProofRevalidationStatus(data["status"])
    if data.get("new_proof"):
        data["new_proof"] = _proof_from_dict(data["new_proof"])
    return ProofRevalidationOutcome(**data)


@dataclass(frozen=True)
class ProofRevalidationTaskRecord:
    task: ProofRevalidationTask
    status: str
    version: int
    receipt_digest: str
    outcome: ProofRevalidationOutcome | None


@dataclass(frozen=True)
class ProofRevalidationStoreSnapshot:
    plans: tuple[ProofRevalidationPlan, ...]
    task_records: tuple[ProofRevalidationTaskRecord, ...]
    proofs: tuple[LocalProofRecord, ...]
    receipts: tuple[ProofRevalidationReceipt, ...]
    snapshot_digest: str
    created_at: str


class SQLiteProofRevalidationStore:
    """Local transactional proof revalidation store with immutable history and task CAS."""

    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path == ":memory:":
            raise ValueError("PROOF_REVALIDATION_STORE_MEMORY_DATABASE_UNSUPPORTED")
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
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
                CREATE TABLE IF NOT EXISTS lcse_revalidation_plan (
                    plan_id TEXT PRIMARY KEY,
                    plan_digest TEXT NOT NULL,
                    plan_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_revalidation_proof (
                    proof_ref TEXT PRIMARY KEY,
                    proof_digest TEXT NOT NULL,
                    proof_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_revalidation_task (
                    task_id TEXT PRIMARY KEY,
                    plan_id TEXT NOT NULL REFERENCES lcse_revalidation_plan(plan_id),
                    proof_ref TEXT NOT NULL REFERENCES lcse_revalidation_proof(proof_ref),
                    version INTEGER NOT NULL CHECK(version >= 1),
                    status TEXT NOT NULL,
                    task_json TEXT NOT NULL,
                    receipt_digest TEXT NOT NULL DEFAULT '',
                    outcome_json TEXT NOT NULL DEFAULT '',
                    outcome_digest TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_revalidation_receipt (
                    receipt_digest TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL REFERENCES lcse_revalidation_task(task_id),
                    receipt_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_revalidation_event (
                    sequence INTEGER PRIMARY KEY,
                    event_type TEXT NOT NULL,
                    plan_id TEXT NOT NULL,
                    task_id TEXT NOT NULL DEFAULT '',
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS ix_lcse_revalidation_task_status
                    ON lcse_revalidation_task(status, updated_at);
            """)
        finally:
            connection.close()

    def _append_event(
        self, connection: sqlite3.Connection, *, event_type: str, plan_id: str,
        task_id: str = "", payload: dict[str, Any], occurred_at: str,
    ) -> None:
        previous = connection.execute(
            "SELECT sequence,event_hash FROM lcse_revalidation_event ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        sequence = previous["sequence"] + 1 if previous else 1
        previous_hash = previous["event_hash"] if previous else ""
        body = {
            "sequence": sequence, "event_type": event_type, "plan_id": plan_id,
            "task_id": task_id, "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        connection.execute(
            "INSERT INTO lcse_revalidation_event "
            "(sequence,event_type,plan_id,task_id,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (sequence, event_type, plan_id, task_id, previous_hash, digest(body),
             _canonical(payload), occurred_at),
        )

    def register_plan(
        self, plan: ProofRevalidationPlan, proofs: tuple[LocalProofRecord, ...], *,
        now: datetime | None = None,
    ) -> bool:
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("PROOF_REVALIDATION_STORE_NOW_MUST_BE_AWARE")
        if not isinstance(plan, ProofRevalidationPlan) or plan.validate():
            raise ValueError("PROOF_REVALIDATION_STORE_PLAN_INVALID")
        if not isinstance(proofs, tuple) or any(not isinstance(proof, LocalProofRecord) for proof in proofs):
            raise ValueError("PROOF_REVALIDATION_STORE_PROOFS_INVALID")
        proof_refs = [proof.proof_ref for proof in proofs]
        if len(proof_refs) != len(set(proof_refs)):
            raise ValueError("PROOF_REVALIDATION_STORE_DUPLICATE_PROOF")
        for proof in proofs:
            issues = proof.validate()
            if issues:
                raise ValueError("PROOF_REVALIDATION_STORE_PROOF_INVALID|" + "|".join(issues))
        required_refs = {
            task.proof_ref for task in plan.tasks
        } | set(plan.retained_old_scope_proof_refs)
        if set(proof_refs) != required_refs:
            raise ValueError("PROOF_REVALIDATION_STORE_PROOFS_DO_NOT_MATCH_PLAN")
        proof_by_ref = {proof.proof_ref: proof for proof in proofs}
        for task in plan.tasks:
            if proof_by_ref[task.proof_ref].scope.scope_digest != task.old_scope_digest:
                raise ValueError("PROOF_REVALIDATION_STORE_HISTORICAL_SCOPE_MISMATCH")

        if not self.verify_integrity():
            raise ValueError("PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        plan_json = _canonical(_plan_to_dict(plan))
        plan_digest = plan.plan_digest
        created_at = now.astimezone(timezone.utc).isoformat()
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT plan_digest,plan_json FROM lcse_revalidation_plan WHERE plan_id=?",
                (plan.plan_id,),
            ).fetchone()
            if existing is not None:
                stored_plan = _plan_from_dict(json.loads(existing["plan_json"]))
                if (existing["plan_digest"] == plan_digest
                    and _canonical(stored_plan.body()) == _canonical(plan.body())):
                    for proof in proofs:
                        stored = connection.execute(
                            "SELECT proof_digest,proof_json FROM lcse_revalidation_proof WHERE proof_ref=?",
                            (proof.proof_ref,),
                        ).fetchone()
                        proof_value = _proof_to_dict(proof)
                        if (stored is None or stored["proof_digest"] != digest(proof_value)
                            or stored["proof_json"] != _canonical(proof_value)):
                            raise ValueError("PROOF_REVALIDATION_HISTORICAL_PROOF_IMMUTABLE_CONFLICT")
                    connection.rollback()
                    return False
                raise ValueError("PROOF_REVALIDATION_PLAN_ID_IMMUTABLE_CONFLICT")

            for proof in proofs:
                proof_value = _proof_to_dict(proof)
                proof_json = _canonical(proof_value)
                proof_digest = digest(proof_value)
                old = connection.execute(
                    "SELECT proof_digest,proof_json FROM lcse_revalidation_proof WHERE proof_ref=?",
                    (proof.proof_ref,),
                ).fetchone()
                if old is not None:
                    if old["proof_digest"] != proof_digest or old["proof_json"] != proof_json:
                        raise ValueError("PROOF_REVALIDATION_HISTORICAL_PROOF_IMMUTABLE_CONFLICT")
                else:
                    connection.execute(
                        "INSERT INTO lcse_revalidation_proof(proof_ref,proof_digest,proof_json,created_at) "
                        "VALUES(?,?,?,?)",
                        (proof.proof_ref, proof_digest, proof_json, created_at),
                    )

            connection.execute(
                "INSERT INTO lcse_revalidation_plan(plan_id,plan_digest,plan_json,created_at) VALUES(?,?,?,?)",
                (plan.plan_id, plan_digest, plan_json, created_at),
            )
            for task in plan.tasks:
                connection.execute(
                    "INSERT INTO lcse_revalidation_task "
                    "(task_id,plan_id,proof_ref,version,status,task_json,created_at,updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?)",
                    (task.task_id, plan.plan_id, task.proof_ref, 1, "PENDING",
                     _canonical(_task_to_dict(task)), created_at, created_at),
                )
            self._append_event(
                connection, event_type="PLAN_REGISTERED", plan_id=plan.plan_id,
                payload={
                    "plan_digest": plan_digest,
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
        now: datetime | None = None,
    ) -> ProofRevalidationOutcome:
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("PROOF_REVALIDATION_STORE_NOW_MUST_BE_AWARE")
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("PROOF_REVALIDATION_STORE_EXPECTED_VERSION_INVALID")
        if not isinstance(receipt, ProofRevalidationReceipt) or receipt.validate():
            raise ValueError("PROOF_REVALIDATION_STORE_RECEIPT_INVALID")
        if not self.verify_integrity():
            raise ValueError("PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")

        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM lcse_revalidation_task WHERE task_id=? AND plan_id=?",
                (task_id, plan_id),
            ).fetchone()
            if row is None:
                raise KeyError("PROOF_REVALIDATION_TASK_NOT_FOUND")
            if row["status"] != "PENDING":
                if row["receipt_digest"] == receipt.receipt_digest:
                    stored_receipt_row = connection.execute(
                        "SELECT task_id,receipt_json FROM lcse_revalidation_receipt WHERE receipt_digest=?",
                        (receipt.receipt_digest,),
                    ).fetchone()
                    if stored_receipt_row is None:
                        raise ValueError("PROOF_REVALIDATION_REPLAY_RECEIPT_MISSING")
                    if (stored_receipt_row["task_id"] != task_id
                        or json.loads(stored_receipt_row["receipt_json"]) != _receipt_to_dict(receipt)):
                        raise ValueError("PROOF_REVALIDATION_REPLAY_RECEIPT_MISMATCH")
                    plan_row = connection.execute(
                        "SELECT plan_json FROM lcse_revalidation_plan WHERE plan_id=?",
                        (plan_id,),
                    ).fetchone()
                    proof_row = connection.execute(
                        "SELECT proof_json FROM lcse_revalidation_proof WHERE proof_ref=?",
                        (row["proof_ref"],),
                    ).fetchone()
                    if plan_row is None or proof_row is None:
                        raise ValueError("PROOF_REVALIDATION_REPLAY_REFERENCE_MISSING")
                    plan = _plan_from_dict(json.loads(plan_row["plan_json"]))
                    task = _task_from_dict(json.loads(row["task_json"]))
                    proof = _proof_from_dict(json.loads(proof_row["proof_json"]))
                    issued_at = datetime.fromisoformat(receipt.issued_at.replace("Z", "+00:00"))
                    verified_outcome = ProofRevalidationCoordinator.apply_receipt(
                        plan, task, proof, receipt, verifier, now=issued_at,
                    )
                    outcome = _outcome_from_dict(json.loads(row["outcome_json"]))
                    if verified_outcome != outcome:
                        raise ValueError("PROOF_REVALIDATION_REPLAY_OUTCOME_MISMATCH")
                    connection.rollback()
                    return outcome
                raise ValueError("PROOF_REVALIDATION_TASK_ALREADY_TERMINAL")
            if row["version"] != expected_version:
                raise ValueError("PROOF_REVALIDATION_TASK_STALE_VERSION")

            plan_row = connection.execute(
                "SELECT plan_json FROM lcse_revalidation_plan WHERE plan_id=?", (plan_id,)
            ).fetchone()
            proof_row = connection.execute(
                "SELECT proof_json FROM lcse_revalidation_proof WHERE proof_ref=?",
                (row["proof_ref"],),
            ).fetchone()
            if plan_row is None or proof_row is None:
                raise ValueError("PROOF_REVALIDATION_STORE_REFERENCE_MISSING")
            plan = _plan_from_dict(json.loads(plan_row["plan_json"]))
            task = _task_from_dict(json.loads(row["task_json"]))
            proof = _proof_from_dict(json.loads(proof_row["proof_json"]))
            outcome = ProofRevalidationCoordinator.apply_receipt(
                plan, task, proof, receipt, verifier, now=now,
            )

            receipt_json = _canonical(_receipt_to_dict(receipt))
            existing_receipt = connection.execute(
                "SELECT task_id,receipt_json FROM lcse_revalidation_receipt WHERE receipt_digest=?",
                (receipt.receipt_digest,),
            ).fetchone()
            if existing_receipt is not None:
                if existing_receipt["task_id"] != task_id or existing_receipt["receipt_json"] != receipt_json:
                    raise ValueError("PROOF_REVALIDATION_RECEIPT_IMMUTABLE_CONFLICT")
            else:
                connection.execute(
                    "INSERT INTO lcse_revalidation_receipt(receipt_digest,task_id,receipt_json,created_at) "
                    "VALUES(?,?,?,?)",
                    (receipt.receipt_digest, task_id, receipt_json, now.astimezone(timezone.utc).isoformat()),
                )

            if outcome.new_proof is not None:
                new_proof = outcome.new_proof
                proof_value = _proof_to_dict(new_proof)
                proof_json = _canonical(proof_value)
                proof_digest = digest(proof_value)
                old_new_proof = connection.execute(
                    "SELECT proof_digest,proof_json FROM lcse_revalidation_proof WHERE proof_ref=?",
                    (new_proof.proof_ref,),
                ).fetchone()
                if old_new_proof is not None:
                    if old_new_proof["proof_digest"] != proof_digest or old_new_proof["proof_json"] != proof_json:
                        raise ValueError("PROOF_REVALIDATION_NEW_PROOF_IMMUTABLE_CONFLICT")
                else:
                    connection.execute(
                        "INSERT INTO lcse_revalidation_proof(proof_ref,proof_digest,proof_json,created_at) "
                        "VALUES(?,?,?,?)",
                        (new_proof.proof_ref, proof_digest, proof_json, now.astimezone(timezone.utc).isoformat()),
                    )

            outcome_value = _outcome_to_dict(outcome)
            outcome_json = _canonical(outcome_value)
            outcome_digest = digest(outcome_value)
            updated_at = now.astimezone(timezone.utc).isoformat()
            cursor = connection.execute(
                "UPDATE lcse_revalidation_task SET version=version+1,status=?,receipt_digest=?,"
                "outcome_json=?,outcome_digest=?,updated_at=? WHERE task_id=? AND version=? AND status='PENDING'",
                (receipt.status.value, receipt.receipt_digest, outcome_json, outcome_digest,
                 updated_at, task_id, expected_version),
            )
            if cursor.rowcount != 1:
                raise ValueError("PROOF_REVALIDATION_TASK_STALE_VERSION")
            self._append_event(
                connection, event_type="RECEIPT_APPLIED", plan_id=plan_id, task_id=task_id,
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

    def get_task_record(self, task_id: str) -> ProofRevalidationTaskRecord | None:
        if not self.verify_integrity():
            raise ValueError("PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT task_json,status,version,receipt_digest,outcome_json "
                "FROM lcse_revalidation_task WHERE task_id=?", (task_id,)
            ).fetchone()
        finally:
            connection.close()
        if row is None:
            return None
        outcome = _outcome_from_dict(json.loads(row["outcome_json"])) if row["outcome_json"] else None
        return ProofRevalidationTaskRecord(
            _task_from_dict(json.loads(row["task_json"])), row["status"],
            row["version"], row["receipt_digest"], outcome,
        )

    def get_plan(self, plan_id: str) -> ProofRevalidationPlan | None:
        if not self.verify_integrity():
            raise ValueError("PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT plan_json FROM lcse_revalidation_plan WHERE plan_id=?", (plan_id,),
            ).fetchone()
            return _plan_from_dict(json.loads(row["plan_json"])) if row is not None else None
        finally:
            connection.close()

    def list_outcomes_for_scope(
        self, scope_id: str, scope_digest: str,
    ) -> tuple[ProofRevalidationOutcome, ...]:
        if not isinstance(scope_id, str) or not scope_id or not isinstance(scope_digest, str) or not scope_digest:
            raise ValueError("PROOF_REVALIDATION_OUTCOME_SCOPE_BINDING_INVALID")
        snapshot = self.snapshot()
        plans_by_task = {
            task.task_id: plan
            for plan in snapshot.plans
            for task in plan.tasks
        }
        selected = []
        for record in snapshot.task_records:
            plan = plans_by_task.get(record.task.task_id)
            if (
                record.outcome is not None
                and plan is not None
                and plan.new_scope.scope_id == scope_id
                and plan.new_scope.scope_digest == scope_digest
            ):
                selected.append((plan.created_at, record.task.task_id, record.outcome))
        selected.sort(key=lambda item: (item[0], item[1]))
        return tuple(item[2] for item in selected)

    def get_proof(self, proof_ref: str) -> LocalProofRecord | None:
        if not self.verify_integrity():
            raise ValueError("PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT proof_json FROM lcse_revalidation_proof WHERE proof_ref=?", (proof_ref,)
            ).fetchone()
        finally:
            connection.close()
        return _proof_from_dict(json.loads(row["proof_json"])) if row else None

    def snapshot(self) -> ProofRevalidationStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("PROOF_REVALIDATION_STORE_INTEGRITY_FAILED")
        connection = self._connect()
        try:
            plan_rows = connection.execute(
                "SELECT plan_json FROM lcse_revalidation_plan ORDER BY plan_id"
            ).fetchall()
            task_rows = connection.execute(
                "SELECT task_json,status,version,receipt_digest,outcome_json "
                "FROM lcse_revalidation_task ORDER BY task_id"
            ).fetchall()
            proof_rows = connection.execute(
                "SELECT proof_json FROM lcse_revalidation_proof ORDER BY proof_ref"
            ).fetchall()
            receipt_rows = connection.execute(
                "SELECT receipt_json FROM lcse_revalidation_receipt ORDER BY receipt_digest"
            ).fetchall()
        finally:
            connection.close()
        plans = tuple(_plan_from_dict(json.loads(row["plan_json"])) for row in plan_rows)
        task_records = tuple(
            ProofRevalidationTaskRecord(
                _task_from_dict(json.loads(row["task_json"])), row["status"], row["version"],
                row["receipt_digest"],
                _outcome_from_dict(json.loads(row["outcome_json"])) if row["outcome_json"] else None,
            )
            for row in task_rows
        )
        proofs = tuple(_proof_from_dict(json.loads(row["proof_json"])) for row in proof_rows)
        receipts = tuple(_receipt_from_dict(json.loads(row["receipt_json"])) for row in receipt_rows)
        body = {
            "plan_digests": [plan.plan_digest for plan in plans],
            "tasks": [
                {"task_id": item.task.task_id, "status": item.status, "version": item.version,
                 "receipt_digest": item.receipt_digest,
                 "outcome_digest": digest(_outcome_to_dict(item.outcome)) if item.outcome else ""}
                for item in task_records
            ],
            "proof_digests": [digest(_proof_to_dict(proof)) for proof in proofs],
            "receipt_digests": [receipt.receipt_digest for receipt in receipts],
        }
        return ProofRevalidationStoreSnapshot(
            plans, task_records, proofs, receipts, digest(body), datetime.now(timezone.utc).isoformat(),
        )

    def verify_integrity(
        self, receipt_verifier: ProofRevalidationVerifier | None = None,
    ) -> bool:
        connection = self._connect()
        try:
            connection.execute("BEGIN")
            plans = {}
            for row in connection.execute("SELECT * FROM lcse_revalidation_plan ORDER BY plan_id"):
                value = json.loads(row["plan_json"])
                plan = _plan_from_dict(value)
                if plan.validate() or plan.plan_id != row["plan_id"] or plan.plan_digest != row["plan_digest"]:
                    return False
                plans[plan.plan_id] = plan

            proofs = {}
            for row in connection.execute("SELECT * FROM lcse_revalidation_proof ORDER BY proof_ref"):
                value = json.loads(row["proof_json"])
                proof = _proof_from_dict(value)
                if proof.validate() or proof.proof_ref != row["proof_ref"] or digest(value) != row["proof_digest"]:
                    return False
                proofs[proof.proof_ref] = proof

            receipts = {}
            for row in connection.execute("SELECT * FROM lcse_revalidation_receipt ORDER BY receipt_digest"):
                value = json.loads(row["receipt_json"])
                receipt = _receipt_from_dict(value)
                if receipt.validate() or receipt.receipt_digest != row["receipt_digest"]:
                    return False
                receipts[receipt.receipt_digest] = (row["task_id"], receipt)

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
            for row in connection.execute("SELECT * FROM lcse_revalidation_task ORDER BY task_id"):
                task = _task_from_dict(json.loads(row["task_json"]))
                plan = plans.get(row["plan_id"])
                proof = proofs.get(row["proof_ref"])
                if (task.validate() or task.task_id != row["task_id"] or plan is None or proof is None
                    or task not in plan.tasks or task.proof_ref != row["proof_ref"]
                    or task.task_id not in expected_tasks
                    or expected_tasks[task.task_id][0] != row["plan_id"]
                    or task.old_scope_digest != proof.scope.scope_digest
                    or task.new_scope_digest != plan.new_scope.scope_digest
                    or row["version"] != (1 if row["status"] == "PENDING" else 2) or row["status"] not in
                    ("PENDING", "PASS", "FAIL", "INCONCLUSIVE")):
                    return False
                referenced_proofs.add(task.proof_ref)
                if row["status"] == "PENDING":
                    if row["receipt_digest"] or row["outcome_json"] or row["outcome_digest"]:
                        return False
                else:
                    receipt_item = receipts.get(row["receipt_digest"])
                    if receipt_item is None or receipt_item[0] != task.task_id:
                        return False
                    receipt = receipt_item[1]
                    if (receipt.task_id != task.task_id or receipt.proof_ref != proof.proof_ref
                        or receipt.new_scope_digest != plan.new_scope.scope_digest
                        or receipt.status.value != row["status"]):
                        return False
                    if receipt_verifier is not None:
                        applied_at = datetime.fromisoformat(row["updated_at"].replace("Z", "+00:00"))
                        if not receipt_verifier.verify(
                            receipt, task, proof, plan.new_scope, now=applied_at,
                        ):
                            return False
                    referenced_receipts.add(row["receipt_digest"])
                    outcome_value = json.loads(row["outcome_json"])
                    outcome = _outcome_from_dict(outcome_value)
                    if (outcome.validate() or digest(outcome_value) != row["outcome_digest"]
                        or outcome.plan_id != plan.plan_id or outcome.task_id != task.task_id
                        or outcome.status.value != row["status"]
                        or outcome.historical_proof_ref != proof.proof_ref
                        or outcome.receipt_digest != row["receipt_digest"]):
                        return False
                    if outcome.new_proof is not None:
                        if outcome.new_proof.proof_ref not in proofs:
                            return False
                        referenced_proofs.add(outcome.new_proof.proof_ref)
                tasks[task.task_id] = task
                task_rows_by_id[task.task_id] = row

            if set(tasks) != set(expected_tasks):
                return False
            if set(proofs) != referenced_proofs:
                return False
            if set(receipts) != referenced_receipts:
                return False

            previous_hash = ""
            expected_sequence = 1
            registered_plan_ids = set()
            applied_task_ids = set()
            for row in connection.execute(
                "SELECT * FROM lcse_revalidation_event ORDER BY sequence"
            ):
                payload = json.loads(row["payload_json"])
                if _canonical(payload) != row["payload_json"]:
                    return False
                body = {
                    "sequence": row["sequence"], "event_type": row["event_type"],
                    "plan_id": row["plan_id"], "task_id": row["task_id"],
                    "previous_hash": row["previous_hash"], "payload": payload,
                    "occurred_at": row["occurred_at"],
                }
                if (row["sequence"] != expected_sequence or row["previous_hash"] != previous_hash
                    or digest(body) != row["event_hash"] or row["plan_id"] not in plans
                    or (row["task_id"] and row["task_id"] not in tasks)):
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
                    if row["task_id"] or row["plan_id"] in registered_plan_ids or payload != expected_payload:
                        return False
                    registered_plan_ids.add(row["plan_id"])
                elif row["event_type"] == "RECEIPT_APPLIED":
                    task_row = task_rows_by_id.get(row["task_id"])
                    if (not row["task_id"] or row["task_id"] in applied_task_ids
                        or task_row is None or task_row["status"] == "PENDING"
                        or task_row["plan_id"] != row["plan_id"]
                            or row["occurred_at"] != task_row["updated_at"]):
                        return False
                    outcome = _outcome_from_dict(json.loads(task_row["outcome_json"]))
                    expected_payload = {
                        "receipt_digest": task_row["receipt_digest"],
                        "outcome_digest": task_row["outcome_digest"],
                        "status": task_row["status"],
                        "new_proof_ref": outcome.new_proof.proof_ref if outcome.new_proof else "",
                    }
                    if payload != expected_payload:
                        return False
                    applied_task_ids.add(row["task_id"])
                else:
                    return False
                previous_hash = row["event_hash"]
                expected_sequence += 1
            terminal_task_ids = {
                task_id for task_id, row in task_rows_by_id.items()
                if row["status"] != "PENDING"
            }
            if registered_plan_ids != set(plans) or applied_task_ids != terminal_task_ids:
                return False
            connection.commit()
            return True
        except (TypeError, ValueError, KeyError, AttributeError, json.JSONDecodeError, sqlite3.Error):
            return False
        finally:
            connection.close()
