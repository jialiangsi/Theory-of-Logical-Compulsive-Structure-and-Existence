"""Durable orchestration for ecological proof revalidation before admission.

This service never treats a precondition manifest or artifact as a proof. It
registers historical proofs against a changed scope, runs the configured
lease-aware independent checker worker, and persists only checker-attested
new-scope proof records into an already committed local-scope head.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping

from .locality import LocalProofRecord, ScopeExpansionDelta
from .proof_revalidation import (
    ProofRevalidationOutcome, ProofRevalidationStatus,
    build_proof_revalidation_plan,
)


@dataclass(frozen=True)
class EcologicalRelationReplayResult:
    plan_id: str
    status: ProofRevalidationStatus
    new_proofs: tuple[LocalProofRecord, ...]
    task_statuses: tuple[tuple[str, str], ...]
    issues: tuple[str, ...] = ()

    @property
    def replay_passed(self) -> bool:
        return (
            self.status is ProofRevalidationStatus.PASS
            and bool(self.new_proofs)
            and not self.issues
        )


class EcologicalRelationProofReplayService:
    """Coordinate a durable independent replay of historical proofs in a new scope.

    The new LocalScope must already be committed. A successful result means
    every revalidation task returned a trusted PASS receipt and each generated
    new-scope proof was read back from the local proof store. The caller must
    still evaluate the relation gate against the exact signed target/artifact;
    this service is not itself an admission decision.
    """

    def __init__(
        self,
        revalidation_store: Any,
        worker: Any,
        local_scope_store: Any,
        *,
        max_tasks: int = 100,
    ):
        for value, method, code in (
            (revalidation_store, "register_plan", "REVALIDATION_STORE_REQUIRED"),
            (revalidation_store, "get_task_record", "REVALIDATION_TASK_READBACK_REQUIRED"),
            (revalidation_store, "get_receipt", "REVALIDATION_RECEIPT_READBACK_REQUIRED"),
            (revalidation_store, "verify_integrity", "REVALIDATION_STORE_INTEGRITY_REQUIRED"),
            (worker, "run_once", "WORKER_REQUIRED"),
            (local_scope_store, "get_scope", "LOCAL_SCOPE_READBACK_REQUIRED"),
            (local_scope_store, "record_proof", "LOCAL_PROOF_WRITE_REQUIRED"),
            (local_scope_store, "get_proof", "LOCAL_PROOF_READBACK_REQUIRED"),
            (local_scope_store, "verify_integrity", "LOCAL_SCOPE_STORE_INTEGRITY_REQUIRED"),
        ):
            if not callable(getattr(value, method, None)):
                raise ValueError("ECOLOGICAL_REPLAY_" + code)
        if getattr(worker, "store", None) is not revalidation_store:
            raise ValueError("ECOLOGICAL_REPLAY_WORKER_STORE_MISMATCH")
        receipt_verifier = getattr(worker, "verifier", None)
        if not callable(getattr(receipt_verifier, "verify", None)):
            raise ValueError("ECOLOGICAL_REPLAY_RECEIPT_VERIFIER_REQUIRED")
        if type(max_tasks) is not int or not 1 <= max_tasks <= 100:
            raise ValueError("ECOLOGICAL_REPLAY_TASK_LIMIT_INVALID")
        self.revalidation_store = revalidation_store
        self.worker = worker
        self.local_scope_store = local_scope_store
        self.max_tasks = max_tasks

    @staticmethod
    def _tenant(value: Any) -> str:
        resolver = getattr(value, "tenant_context", None)
        if not callable(resolver):
            raise ValueError("ECOLOGICAL_REPLAY_TENANT_CONTEXT_REQUIRED")
        tenant = resolver()
        if not isinstance(tenant, str) or not tenant:
            raise ValueError("ECOLOGICAL_REPLAY_TENANT_CONTEXT_INVALID")
        return tenant

    def replay(
        self,
        delta: ScopeExpansionDelta,
        historical_proofs: tuple[LocalProofRecord, ...],
        *,
        required_proof_refs: tuple[str, ...] = (),
        now: datetime | None = None,
        plan_created_at: datetime | None = None,
        task_dependencies: Mapping[str, tuple[str, ...]] | None = None,
    ) -> EcologicalRelationReplayResult:
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("ECOLOGICAL_REPLAY_NOW_MUST_BE_TIMEZONE_AWARE")
        plan_created_at = now if plan_created_at is None else plan_created_at
        if not isinstance(plan_created_at, datetime) or plan_created_at.tzinfo is None:
            raise ValueError("ECOLOGICAL_REPLAY_PLAN_CREATED_AT_MUST_BE_TIMEZONE_AWARE")
        plan_created_at = plan_created_at.astimezone(timezone.utc)
        if not isinstance(delta, ScopeExpansionDelta) or delta.validate():
            raise ValueError("ECOLOGICAL_REPLAY_SCOPE_DELTA_INVALID")
        new_scope = delta.new_scope
        if (
            not new_scope.relation_constraints_digest
            or not new_scope.target_contract_ref
            or not new_scope.tenant_ref
        ):
            raise ValueError("ECOLOGICAL_REPLAY_TARGET_SCOPE_NOT_RELATION_BOUND")
        tenant = new_scope.tenant_ref
        if any(self._tenant(store) != tenant for store in (
            self.revalidation_store, self.local_scope_store,
        )):
            raise ValueError("ECOLOGICAL_REPLAY_TENANT_MISMATCH")
        if (
            not self.revalidation_store.verify_integrity(self.worker.verifier)
            or not self.local_scope_store.verify_integrity()
        ):
            raise ValueError("ECOLOGICAL_REPLAY_SOURCE_STORE_INTEGRITY_FAILED")
        committed = self.local_scope_store.get_scope(new_scope.scope_id)
        if committed is None or committed.scope.scope_digest != new_scope.scope_digest:
            raise ValueError("ECOLOGICAL_REPLAY_NEW_SCOPE_NOT_COMMITTED")

        if (
            not isinstance(required_proof_refs, tuple)
            or any(not isinstance(ref, str) or not ref.strip() for ref in required_proof_refs)
            or required_proof_refs != tuple(sorted(set(required_proof_refs)))
        ):
            raise ValueError("ECOLOGICAL_REPLAY_REQUIRED_PROOF_REFS_INVALID")
        historical_by_ref = {proof.proof_ref: proof for proof in historical_proofs}
        if len(historical_by_ref) != len(historical_proofs):
            raise ValueError("ECOLOGICAL_REPLAY_HISTORICAL_PROOF_REFS_DUPLICATE")
        missing_required = set(required_proof_refs) - set(historical_by_ref)
        if missing_required:
            return EcologicalRelationReplayResult(
                "", ProofRevalidationStatus.INCONCLUSIVE, (), (),
                ("ECOLOGICAL_REPLAY_REQUIRED_PROOF_MISSING",),
            )
        # The caller may supply the durable OpenDomain run's immutable
        # created_at timestamp. This keeps plan_id/task_id stable across process
        # restarts while receipt issuance and persistence still use the live clock.
        plan = build_proof_revalidation_plan(
            historical_proofs, delta, now=plan_created_at,
            force_revalidate_refs=required_proof_refs,
            task_dependencies=task_dependencies,
        )
        if not plan.tasks:
            return EcologicalRelationReplayResult(
                plan.plan_id, ProofRevalidationStatus.INCONCLUSIVE, (),
                (), ("ECOLOGICAL_REPLAY_NO_REVALIDATION_TASKS",),
            )
        if len(plan.tasks) > self.max_tasks:
            return EcologicalRelationReplayResult(
                plan.plan_id, ProofRevalidationStatus.INCONCLUSIVE, (),
                (), ("ECOLOGICAL_REPLAY_TASK_LIMIT_EXCEEDED",),
            )

        task_proof_refs = {task.proof_ref for task in plan.tasks}
        if not set(required_proof_refs).issubset(task_proof_refs):
            raise ValueError("ECOLOGICAL_REPLAY_REQUIRED_PROOF_TASKS_INCOMPLETE")
        self.revalidation_store.register_plan(plan, historical_proofs, now=now)
        worker_issues = []
        try:
            # A proof-source DAG is replayed from leaves toward its consumers.
            # The durable store only leases tasks whose in-plan dependencies have
            # already reached PASS; repeated bounded batches advance one layer.
            for _ in range(len(plan.tasks)):
                worker_results = self.worker.run_once(limit=len(plan.tasks))
                if not worker_results:
                    break
                for worker_result in worker_results:
                    disposition = getattr(
                        getattr(worker_result, "disposition", None), "value",
                        getattr(worker_result, "disposition", ""),
                    )
                    if disposition == "RETRYABLE_FAILURE":
                        error_code = getattr(
                            worker_result, "error_code",
                            getattr(worker_result, "error_type", "UNKNOWN"),
                        )
                        worker_issues.append(
                            "ECOLOGICAL_REPLAY_WORKER_RETRYABLE_FAILURE:"
                            + str(getattr(worker_result, "task_id", ""))
                            + ":" + str(error_code).upper()
                        )
        except Exception as exc:
            return EcologicalRelationReplayResult(
                plan.plan_id, ProofRevalidationStatus.INCONCLUSIVE, (),
                (), ("ECOLOGICAL_REPLAY_WORKER_ERROR:" + type(exc).__name__,),
            )

        new_proofs = []
        task_statuses = []
        issues = list(worker_issues)
        statuses = []
        for task in plan.tasks:
            record = self.revalidation_store.get_task_record(task.task_id)
            if record is None:
                task_statuses.append((task.task_id, "MISSING"))
                statuses.append(ProofRevalidationStatus.INCONCLUSIVE)
                issues.append("ECOLOGICAL_REPLAY_TASK_READBACK_MISSING")
                continue
            raw_status = getattr(record.status, "value", record.status)
            try:
                status = ProofRevalidationStatus(raw_status)
            except (TypeError, ValueError):
                status = ProofRevalidationStatus.INCONCLUSIVE
            statuses.append(status)
            # Preserve the durable store's actual state (including PENDING)
            # for diagnostics; aggregate status remains INCONCLUSIVE for nonterminal rows.
            task_statuses.append((task.task_id, str(raw_status)))
            outcome = record.outcome
            if status is not ProofRevalidationStatus.PASS:
                continue
            if (
                not isinstance(outcome, ProofRevalidationOutcome)
                or outcome.validate()
                or outcome.plan_id != plan.plan_id
                or outcome.task_id != task.task_id
                or outcome.historical_proof_ref != task.proof_ref
                or outcome.status is not ProofRevalidationStatus.PASS
            ):
                statuses[-1] = ProofRevalidationStatus.INCONCLUSIVE
                task_statuses[-1] = (task.task_id, ProofRevalidationStatus.INCONCLUSIVE.value)
                issues.append("ECOLOGICAL_REPLAY_PASS_OUTCOME_BINDING_INVALID")
                continue
            receipt = self.revalidation_store.get_receipt(record.receipt_digest)
            proof = outcome.new_proof
            if (
                receipt is None
                or receipt.validate()
                or receipt.task_id != task.task_id
                or receipt.proof_ref != task.proof_ref
                or receipt.new_scope_digest != new_scope.scope_digest
                or receipt.status is not ProofRevalidationStatus.PASS
                or not receipt.input_bundle_digest
                or outcome.receipt_digest != receipt.receipt_digest
                or not isinstance(proof, LocalProofRecord)
                or proof.validate()
                or proof.scope.scope_digest != new_scope.scope_digest
                or proof.proof_ref == task.proof_ref
                or proof.certificate_digest != receipt.certificate_digest
                or proof.dependency_refs != receipt.dependency_refs
                or proof.evidence_refs != receipt.evidence_refs
                or proof.assumption_refs != receipt.assumption_refs
                or proof.checker_version != receipt.checker_version
            ):
                statuses[-1] = ProofRevalidationStatus.INCONCLUSIVE
                task_statuses[-1] = (task.task_id, ProofRevalidationStatus.INCONCLUSIVE.value)
                issues.append("ECOLOGICAL_REPLAY_NEW_PROOF_BINDING_INVALID")
                continue
            try:
                self.local_scope_store.record_proof(proof, now=now)
                stored = self.local_scope_store.get_proof(proof.proof_ref)
            except Exception as exc:
                statuses[-1] = ProofRevalidationStatus.INCONCLUSIVE
                task_statuses[-1] = (task.task_id, ProofRevalidationStatus.INCONCLUSIVE.value)
                issues.append("ECOLOGICAL_REPLAY_NEW_PROOF_PERSIST_FAILED:" + type(exc).__name__)
                continue
            if stored is None or stored.proof != proof:
                statuses[-1] = ProofRevalidationStatus.INCONCLUSIVE
                task_statuses[-1] = (task.task_id, ProofRevalidationStatus.INCONCLUSIVE.value)
                issues.append("ECOLOGICAL_REPLAY_NEW_PROOF_READBACK_MISMATCH")
                continue
            new_proofs.append(proof)

        if (
            not self.revalidation_store.verify_integrity(self.worker.verifier)
            or not self.local_scope_store.verify_integrity()
        ):
            issues.append("ECOLOGICAL_REPLAY_LOCAL_SCOPE_INTEGRITY_FAILED")
            overall = ProofRevalidationStatus.INCONCLUSIVE
        elif any(status is ProofRevalidationStatus.FAIL for status in statuses):
            overall = ProofRevalidationStatus.FAIL
        elif (
            len(new_proofs) == len(plan.tasks)
            and all(status is ProofRevalidationStatus.PASS for status in statuses)
            and not issues
        ):
            overall = ProofRevalidationStatus.PASS
        else:
            overall = ProofRevalidationStatus.INCONCLUSIVE

        return EcologicalRelationReplayResult(
            plan.plan_id, overall,
            tuple(sorted(new_proofs, key=lambda item: item.proof_ref)),
            tuple(task_statuses), tuple(sorted(set(issues))),
        )
