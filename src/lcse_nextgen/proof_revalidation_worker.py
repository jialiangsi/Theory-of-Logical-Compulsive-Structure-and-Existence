"""Lease-aware orchestration for externally executed proof revalidation.

The worker never manufactures checker receipts or signs proof claims. A trusted
executor returns a signed receipt; the PostgreSQL store independently verifies
and atomically applies it. Failed executions leave tasks pending for lease expiry
and fenced retry.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from threading import Lock
from typing import Callable, Protocol

from .locality import LocalProofRecord
from .proof_revalidation import (
    ProofRevalidationOutcome,
    ProofRevalidationPlan,
    ProofRevalidationReceipt,
    ProofRevalidationTask,
    ProofRevalidationVerifier,
)
from .postgres_proof_revalidation_store import (
    LeasedProofRevalidationTask,
    ProofRevalidationLease,
)


class ProofRevalidationExecutor(Protocol):
    """Trusted checker boundary; idempotency key is stable across worker retries."""

    def execute(
        self,
        plan: ProofRevalidationPlan,
        task: ProofRevalidationTask,
        proof: LocalProofRecord,
        *,
        idempotency_key: str,
        heartbeat: Callable[[], ProofRevalidationLease],
    ) -> ProofRevalidationReceipt: ...


class ProofRevalidationWorkerStore(Protocol):
    def claim_tasks(
        self, worker_id: str, *, limit: int = 1, lease_seconds: int = 60,
        now: datetime | None = None,
    ) -> tuple[LeasedProofRevalidationTask, ...]: ...

    def renew_lease(
        self, lease: ProofRevalidationLease, *, lease_seconds: int = 60,
        now: datetime | None = None,
    ) -> ProofRevalidationLease: ...

    def get_plan(self, plan_id: str) -> ProofRevalidationPlan | None: ...

    def get_proof(self, proof_ref: str) -> LocalProofRecord | None: ...

    def get_task_record(self, task_id: str): ...

    def apply_receipt(
        self, plan_id: str, task_id: str, receipt: ProofRevalidationReceipt,
        verifier: ProofRevalidationVerifier, *, expected_version: int,
        lease: ProofRevalidationLease | None = None,
        now: datetime | None = None,
    ) -> ProofRevalidationOutcome: ...


class ProofRevalidationWorkerDisposition(str, Enum):
    APPLIED = "APPLIED"
    RETRYABLE_FAILURE = "RETRYABLE_FAILURE"


@dataclass(frozen=True)
class ProofRevalidationWorkerResult:
    task_id: str
    disposition: ProofRevalidationWorkerDisposition
    outcome: ProofRevalidationOutcome | None = None
    error_type: str = ""
    error_code: str = ""


class ProofRevalidationWorker:
    """Run leased tasks without weakening the store's signature/fencing boundary.

    The executor must be read-only with respect to proof state, must use the
    supplied idempotency key for external retries, and should call heartbeat
    during long-running checks. A crashed or failed worker does not terminalize
    a task: the lease expires and a later worker claims it with a higher fence.
    """

    def __init__(
        self,
        store: ProofRevalidationWorkerStore,
        executor: ProofRevalidationExecutor,
        verifier: ProofRevalidationVerifier,
        *,
        worker_id: str,
        lease_seconds: int = 60,
        clock: Callable[[], datetime] | None = None,
    ):
        if not isinstance(worker_id, str) or not worker_id.strip():
            raise ValueError("PROOF_REVALIDATION_WORKER_ID_REQUIRED")
        if type(lease_seconds) is not int or not 1 <= lease_seconds <= 86400:
            raise ValueError("PROOF_REVALIDATION_WORKER_LEASE_SECONDS_INVALID")
        if not callable(getattr(executor, "execute", None)):
            raise ValueError("PROOF_REVALIDATION_EXECUTOR_REQUIRED")
        if not callable(getattr(verifier, "verify", None)):
            raise ValueError("PROOF_REVALIDATION_VERIFIER_REQUIRED")
        required_store_methods = (
            "claim_tasks", "renew_lease", "get_plan", "get_proof", "get_task_record", "apply_receipt",
        )
        if any(not callable(getattr(store, name, None)) for name in required_store_methods):
            raise ValueError("PROOF_REVALIDATION_WORKER_STORE_INCOMPLETE")
        self.store = store
        self.executor = executor
        self.verifier = verifier
        self.worker_id = worker_id.strip()
        self.lease_seconds = lease_seconds
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def _now(self) -> datetime:
        value = self.clock()
        if not isinstance(value, datetime) or value.tzinfo is None:
            raise ValueError("PROOF_REVALIDATION_WORKER_CLOCK_MUST_BE_AWARE")
        return value.astimezone(timezone.utc)

    def run_once(self, *, limit: int = 1) -> tuple[ProofRevalidationWorkerResult, ...]:
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("PROOF_REVALIDATION_WORKER_LIMIT_INVALID")
        claim_time = self._now()
        claimed = self.store.claim_tasks(
            self.worker_id, limit=limit, lease_seconds=self.lease_seconds, now=claim_time,
        )
        results = []
        for leased in claimed:
            task_record = leased.task_record
            task = task_record.task
            current_lease = leased.lease
            lease_lock = Lock()
            execution_active = True

            def heartbeat() -> ProofRevalidationLease:
                nonlocal current_lease
                with lease_lock:
                    if not execution_active:
                        raise ValueError("PROOF_REVALIDATION_WORKER_HEARTBEAT_CLOSED")
                    renewed = self.store.renew_lease(
                        current_lease, lease_seconds=self.lease_seconds, now=self._now(),
                    )
                    if (
                        not isinstance(renewed, ProofRevalidationLease)
                        or renewed.task_id != current_lease.task_id
                        or renewed.owner_id != current_lease.owner_id
                        or renewed.fencing_token != current_lease.fencing_token
                        or renewed.lease_token != current_lease.lease_token
                    ):
                        raise ValueError("PROOF_REVALIDATION_WORKER_LEASE_RENEWAL_INVALID")
                    current_lease = renewed
                    return renewed

            receipt = None
            try:
                if (
                    task_record.status != "PENDING"
                    or type(task_record.version) is not int or task_record.version < 1
                    or not isinstance(task, ProofRevalidationTask)
                    or task.validate()
                ):
                    raise ValueError("PROOF_REVALIDATION_WORKER_TASK_NOT_PENDING_OR_INVALID")
                if not isinstance(leased.plan_id, str) or not leased.plan_id:
                    raise ValueError("PROOF_REVALIDATION_WORKER_PLAN_BINDING_MISSING")
                now = claim_time
                if (
                    not isinstance(current_lease, ProofRevalidationLease)
                    or current_lease.task_id != task.task_id
                    or current_lease.owner_id != self.worker_id
                    or type(current_lease.fencing_token) is not int
                    or current_lease.fencing_token < 1
                    or not isinstance(current_lease.lease_token, str)
                    or not current_lease.lease_token
                ):
                    raise ValueError("PROOF_REVALIDATION_WORKER_LEASE_BINDING_INVALID")
                try:
                    lease_expiry = datetime.fromisoformat(
                        current_lease.lease_expires_at.replace("Z", "+00:00")
                    )
                    heartbeat_at = datetime.fromisoformat(
                        current_lease.heartbeat_at.replace("Z", "+00:00")
                    )
                    if (
                        lease_expiry.tzinfo is None or heartbeat_at.tzinfo is None
                        or lease_expiry <= now or heartbeat_at > now
                    ):
                        raise ValueError("PROOF_REVALIDATION_WORKER_LEASE_TIME_INVALID")
                except (AttributeError, TypeError, ValueError):
                    raise ValueError("PROOF_REVALIDATION_WORKER_LEASE_TIME_INVALID") from None
                plan = self.store.get_plan(leased.plan_id)
                proof = self.store.get_proof(task.proof_ref)
                if (
                    not isinstance(plan, ProofRevalidationPlan)
                    or plan.plan_id != leased.plan_id or plan.validate()
                    or not any(
                        isinstance(item, ProofRevalidationTask)
                        and item.task_id == task.task_id
                        and item.task_digest == task.task_digest
                        for item in plan.tasks
                    )
                    or not isinstance(proof, LocalProofRecord)
                    or proof.proof_ref != task.proof_ref or proof.validate()
                ):
                    raise ValueError("PROOF_REVALIDATION_WORKER_REFERENCE_OR_PLAN_INVALID")
                try:
                    receipt = self.executor.execute(
                        plan, task, proof, idempotency_key=task.task_id, heartbeat=heartbeat,
                    )
                finally:
                    with lease_lock:
                        execution_active = False
                if (
                    not isinstance(receipt, ProofRevalidationReceipt)
                    or receipt.validate()
                    or receipt.task_id != task.task_id
                    or receipt.proof_ref != task.proof_ref
                    or receipt.new_scope_digest != plan.new_scope.scope_digest
                ):
                    raise ValueError("PROOF_REVALIDATION_WORKER_EXECUTOR_RECEIPT_INVALID")
                outcome = self.store.apply_receipt(
                    leased.plan_id, task.task_id, receipt, self.verifier,
                    expected_version=task_record.version, lease=current_lease, now=self._now(),
                )
                results.append(ProofRevalidationWorkerResult(
                    task.task_id, ProofRevalidationWorkerDisposition.APPLIED, outcome,
                ))
            except Exception as exc:
                with lease_lock:
                    execution_active = False
                # A connection can fail after PostgreSQL committed. Reconcile the
                # durable task before reporting a retryable failure.
                if receipt is not None and isinstance(leased.plan_id, str) and leased.plan_id:
                    try:
                        durable = self.store.get_task_record(task.task_id)
                        if (
                            durable is not None
                            and durable.status != "PENDING"
                            and durable.receipt_digest == receipt.receipt_digest
                        ):
                            outcome = self.store.apply_receipt(
                                leased.plan_id, task.task_id, receipt, self.verifier,
                                expected_version=task_record.version,
                                lease=current_lease, now=self._now(),
                            )
                            results.append(ProofRevalidationWorkerResult(
                                task.task_id, ProofRevalidationWorkerDisposition.APPLIED, outcome,
                            ))
                            continue
                    except Exception:
                        pass
                raw_error_parts = str(exc).split("|")
                safe_error_parts = [
                    part for part in raw_error_parts
                    if part and all(
                        ch.isupper() or ch.isdigit() or ch == "_"
                        for ch in part
                    )
                ]
                raw_error_code = "|".join(safe_error_parts) or type(exc).__name__.upper()
                results.append(ProofRevalidationWorkerResult(
                    task.task_id, ProofRevalidationWorkerDisposition.RETRYABLE_FAILURE,
                    error_type=type(exc).__name__,
                    error_code=raw_error_code,
                ))
        return tuple(results)
