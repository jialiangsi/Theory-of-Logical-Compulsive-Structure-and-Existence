"""Deterministic planning for local proof revalidation after scope expansion.

This module creates reviewable work items only. It does not execute a proof checker
or promote a proof to the expanded scope; that requires a separately trusted
revalidation executor and receipt contract.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from .eag_ps import digest
from .locality import (
    LocalProofRecord,
    LocalScope,
    ProofImpactKind,
    ScopeExpansionDelta,
    assess_proof_impact,
)


class ProofRevalidationAction(str, Enum):
    REVALIDATE = "REVALIDATE"
    INSTANCE_CHECK = "INSTANCE_CHECK"


def _valid_digest(value: str) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


def _valid_ref(value: str) -> bool:
    return isinstance(value, str) and bool(value.strip())


@dataclass(frozen=True)
class ProofRevalidationTask:
    task_id: str
    proof_ref: str
    old_scope_digest: str
    new_scope_digest: str
    impact: ProofImpactKind
    action: ProofRevalidationAction
    invalidation_reasons: tuple[str, ...]
    requires_instance_validation: bool
    historical_proof_retained: bool = True

    def body(self) -> dict:
        return {
            "proof_ref": self.proof_ref,
            "old_scope_digest": self.old_scope_digest,
            "new_scope_digest": self.new_scope_digest,
            "impact": self.impact.value if isinstance(self.impact, ProofImpactKind) else str(self.impact),
            "action": self.action.value if isinstance(self.action, ProofRevalidationAction) else str(self.action),
            "invalidation_reasons": list(self.invalidation_reasons)
            if isinstance(self.invalidation_reasons, tuple) else [],
            "requires_instance_validation": self.requires_instance_validation,
            "historical_proof_retained": self.historical_proof_retained,
        }

    @property
    def task_digest(self) -> str:
        return digest(self.body())

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not _valid_ref(self.task_id) or not self.task_id.startswith("proof-revalidation-task:"):
            issues.append("PROOF_REVALIDATION_TASK_ID_INVALID")
        if not _valid_ref(self.proof_ref):
            issues.append("PROOF_REVALIDATION_PROOF_REF_REQUIRED")
        if not _valid_digest(self.old_scope_digest) or not _valid_digest(self.new_scope_digest):
            issues.append("PROOF_REVALIDATION_SCOPE_DIGEST_INVALID")
        if (not isinstance(self.impact, ProofImpactKind)
            or self.impact is ProofImpactKind.PRESERVED_OLD_SCOPE_ONLY):
            issues.append("PROOF_REVALIDATION_IMPACT_INVALID")
        if not isinstance(self.action, ProofRevalidationAction):
            issues.append("PROOF_REVALIDATION_ACTION_INVALID")
        if not isinstance(self.invalidation_reasons, tuple) or any(
            not _valid_ref(item) for item in self.invalidation_reasons
        ):
            issues.append("PROOF_REVALIDATION_REASONS_INVALID")
        elif tuple(sorted(set(self.invalidation_reasons))) != self.invalidation_reasons:
            issues.append("PROOF_REVALIDATION_REASONS_NOT_CANONICAL")
        if type(self.requires_instance_validation) is not bool or type(self.historical_proof_retained) is not bool:
            issues.append("PROOF_REVALIDATION_FLAGS_INVALID")
        elif not self.historical_proof_retained:
            issues.append("PROOF_REVALIDATION_HISTORICAL_PROOF_MUST_BE_RETAINED")
        if self.impact is ProofImpactKind.PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK:
            if self.action is not ProofRevalidationAction.INSTANCE_CHECK or not self.requires_instance_validation:
                issues.append("PARAMETERIZED_PROOF_INSTANCE_CHECK_REQUIRED")
        elif self.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE:
            if self.action is not ProofRevalidationAction.REVALIDATE or self.requires_instance_validation:
                issues.append("INVALIDATED_PROOF_REVALIDATION_ACTION_INVALID")
        if _valid_ref(self.task_id) and self.task_id != "proof-revalidation-task:" + self.task_digest:
            issues.append("PROOF_REVALIDATION_TASK_DIGEST_MISMATCH")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class ProofRevalidationPlan:
    plan_id: str
    new_scope: LocalScope
    tasks: tuple[ProofRevalidationTask, ...]
    retained_old_scope_proof_refs: tuple[str, ...]
    created_at: str

    def body(self) -> dict:
        try:
            new_scope_digest = self.new_scope.scope_digest if isinstance(self.new_scope, LocalScope) else ""
        except (TypeError, ValueError):
            new_scope_digest = ""
        task_ids = (
            [
                task.task_id if isinstance(task, ProofRevalidationTask) and _valid_ref(task.task_id) else ""
                for task in self.tasks
            ]
            if isinstance(self.tasks, tuple) else []
        )
        retained_refs = (
            list(self.retained_old_scope_proof_refs)
            if isinstance(self.retained_old_scope_proof_refs, tuple) else []
        )
        return {
            "new_scope_digest": new_scope_digest,
            "task_ids": task_ids,
            "retained_old_scope_proof_refs": retained_refs,
            "created_at": self.created_at if isinstance(self.created_at, str) else "",
        }

    @property
    def plan_digest(self) -> str:
        return digest(self.body())

    def validate(self) -> tuple[str, ...]:
        issues = []
        if isinstance(self.new_scope, LocalScope):
            issues.extend(self.new_scope.validate())
            try:
                new_scope_digest = self.new_scope.scope_digest
            except (TypeError, ValueError):
                new_scope_digest = ""
                issues.append("PROOF_REVALIDATION_NEW_SCOPE_INVALID")
        else:
            new_scope_digest = ""
            issues.append("PROOF_REVALIDATION_NEW_SCOPE_INVALID")

        if not isinstance(self.tasks, tuple):
            issues.append("PROOF_REVALIDATION_TASKS_MUST_BE_TUPLE")
        else:
            task_refs = [
                task.proof_ref for task in self.tasks
                if isinstance(task, ProofRevalidationTask) and _valid_ref(task.proof_ref)
            ]
            task_ids = [
                task.task_id for task in self.tasks
                if isinstance(task, ProofRevalidationTask) and _valid_ref(task.task_id)
            ]
            if len(task_refs) != len(set(task_refs)) or len(task_ids) != len(set(task_ids)):
                issues.append("PROOF_REVALIDATION_TASKS_DUPLICATE")
            if task_refs != sorted(task_refs):
                issues.append("PROOF_REVALIDATION_TASKS_NOT_CANONICAL")
            for task in self.tasks:
                if not isinstance(task, ProofRevalidationTask):
                    issues.append("PROOF_REVALIDATION_TASK_INVALID")
                    continue
                issues.extend(task.validate())
                if new_scope_digest and task.new_scope_digest != new_scope_digest:
                    issues.append("PROOF_REVALIDATION_TASK_SCOPE_MISMATCH")

        if (not isinstance(self.retained_old_scope_proof_refs, tuple)
            or any(not _valid_ref(item) for item in self.retained_old_scope_proof_refs)):
            issues.append("PROOF_REVALIDATION_RETAINED_REFS_INVALID")
        elif (
            tuple(sorted(set(self.retained_old_scope_proof_refs))) != self.retained_old_scope_proof_refs
            or set(self.retained_old_scope_proof_refs) & {
                task.proof_ref for task in self.tasks if isinstance(task, ProofRevalidationTask)
            }
        ):
            issues.append("PROOF_REVALIDATION_RETAINED_REFS_NOT_CANONICAL")

        try:
            created = datetime.fromisoformat(self.created_at.replace("Z", "+00:00"))
            if created.tzinfo is None:
                issues.append("PROOF_REVALIDATION_CREATED_AT_MUST_BE_AWARE")
        except (AttributeError, TypeError, ValueError):
            issues.append("PROOF_REVALIDATION_CREATED_AT_INVALID")

        if not _valid_ref(self.plan_id) or not self.plan_id.startswith("proof-revalidation-plan:"):
            issues.append("PROOF_REVALIDATION_PLAN_ID_INVALID")
        elif self.plan_id != "proof-revalidation-plan:" + self.plan_digest:
            issues.append("PROOF_REVALIDATION_PLAN_DIGEST_MISMATCH")
        return tuple(sorted(set(issues)))


def build_proof_revalidation_plan(
    proofs: tuple[LocalProofRecord, ...],
    delta: ScopeExpansionDelta,
    *,
    now: datetime | None = None,
) -> ProofRevalidationPlan:
    """Classify historical proofs into retained-old-scope, revalidate, or instance-check work."""
    now = now or datetime.now(timezone.utc)
    if not isinstance(now, datetime) or now.tzinfo is None:
        raise ValueError("PROOF_REVALIDATION_NOW_MUST_BE_TIMEZONE_AWARE")
    if not isinstance(proofs, tuple) or any(not isinstance(proof, LocalProofRecord) for proof in proofs):
        raise ValueError("PROOF_REVALIDATION_PROOFS_INVALID")
    if not isinstance(delta, ScopeExpansionDelta):
        raise ValueError("PROOF_REVALIDATION_SCOPE_DELTA_INVALID")
    delta_issues = delta.validate()
    if isinstance(delta.new_scope, LocalScope):
        delta_issues += delta.new_scope.validate()
    if delta_issues:
        raise ValueError("|".join(sorted(set(delta_issues))))

    proof_refs = []
    for proof in proofs:
        issues = proof.validate()
        if issues:
            raise ValueError("|".join(sorted(set(issues))))
        proof_refs.append(proof.proof_ref)
    if len(proof_refs) != len(set(proof_refs)):
        raise ValueError("PROOF_REVALIDATION_DUPLICATE_PROOF_REF")

    tasks = []
    retained = []
    for proof in sorted(proofs, key=lambda item: item.proof_ref):
        impact = assess_proof_impact(proof, delta)
        if impact.impact is ProofImpactKind.PRESERVED_OLD_SCOPE_ONLY:
            retained.append(proof.proof_ref)
            continue
        if impact.impact is ProofImpactKind.PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK:
            action = ProofRevalidationAction.INSTANCE_CHECK
            requires_instance = True
        else:
            action = ProofRevalidationAction.REVALIDATE
            requires_instance = False
        task_body = {
            "proof_ref": proof.proof_ref,
            "old_scope_digest": impact.old_scope_digest,
            "new_scope_digest": impact.new_scope_digest,
            "impact": impact.impact.value,
            "action": action.value,
            "invalidation_reasons": list(impact.invalidation_reasons),
            "requires_instance_validation": requires_instance,
            "historical_proof_retained": True,
        }
        tasks.append(ProofRevalidationTask(
            task_id="proof-revalidation-task:" + digest(task_body),
            proof_ref=proof.proof_ref,
            old_scope_digest=impact.old_scope_digest,
            new_scope_digest=impact.new_scope_digest,
            impact=impact.impact,
            action=action,
            invalidation_reasons=impact.invalidation_reasons,
            requires_instance_validation=requires_instance,
            historical_proof_retained=True,
        ))

    created_at = now.astimezone(timezone.utc).isoformat()
    provisional = ProofRevalidationPlan(
        plan_id="",
        new_scope=delta.new_scope,
        tasks=tuple(tasks),
        retained_old_scope_proof_refs=tuple(sorted(retained)),
        created_at=created_at,
    )
    plan = ProofRevalidationPlan(
        plan_id="proof-revalidation-plan:" + provisional.plan_digest,
        new_scope=provisional.new_scope,
        tasks=provisional.tasks,
        retained_old_scope_proof_refs=provisional.retained_old_scope_proof_refs,
        created_at=provisional.created_at,
    )
    issues = plan.validate()
    if issues:
        raise ValueError("|".join(issues))
    return plan
