"""Deterministic planning for local proof revalidation after scope expansion.

This module creates reviewable work items only. It does not execute a proof checker
or promote a proof to the expanded scope; that requires a separately trusted
revalidation executor and receipt contract.
"""
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum
from typing import Mapping, Protocol

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey,
)

from .eag_ps import digest
from .locality import (
    LocalProofRecord,
    LocalScope,
    ProofImpactKind,
    ProofKind,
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
    depends_on_proof_refs: tuple[str, ...] = ()

    def body(self) -> dict:
        body = {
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
        # Omit the optional dependency field when empty to preserve the canonical
        # digest of historical plans created before the dependency-DAG extension.
        if self.depends_on_proof_refs:
            body["depends_on_proof_refs"] = list(self.depends_on_proof_refs)
        return body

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
        elif self.old_scope_digest == self.new_scope_digest:
            issues.append("PROOF_REVALIDATION_SCOPE_MUST_CHANGE")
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
        if (
            not isinstance(self.depends_on_proof_refs, tuple)
            or any(not _valid_ref(item) for item in self.depends_on_proof_refs)
            or self.proof_ref in self.depends_on_proof_refs
        ):
            issues.append("PROOF_REVALIDATION_TASK_DEPENDENCIES_INVALID")
        elif tuple(sorted(set(self.depends_on_proof_refs))) != self.depends_on_proof_refs:
            issues.append("PROOF_REVALIDATION_TASK_DEPENDENCIES_NOT_CANONICAL")
        if self.impact is ProofImpactKind.PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK:
            if self.action is not ProofRevalidationAction.INSTANCE_CHECK or not self.requires_instance_validation:
                issues.append("PARAMETERIZED_PROOF_INSTANCE_CHECK_REQUIRED")
        elif self.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE:
            if self.action is not ProofRevalidationAction.REVALIDATE or self.requires_instance_validation:
                issues.append("INVALIDATED_PROOF_REVALIDATION_ACTION_INVALID")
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
        task_digests = (
            [
                task.task_digest if isinstance(task, ProofRevalidationTask) else ""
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
            "task_digests": task_digests,
            "retained_old_scope_proof_refs": retained_refs,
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
            task_by_ref = {
                task.proof_ref: task for task in self.tasks
                if isinstance(task, ProofRevalidationTask)
            }
            for task in task_by_ref.values():
                if not set(task.depends_on_proof_refs).issubset(task_by_ref):
                    issues.append("PROOF_REVALIDATION_TASK_DEPENDENCY_MISSING")
            visiting: set[str] = set()
            visited: set[str] = set()
            def visit(proof_ref: str) -> None:
                if proof_ref in visiting:
                    issues.append("PROOF_REVALIDATION_TASK_DEPENDENCY_CYCLE")
                    return
                if proof_ref in visited:
                    return
                visiting.add(proof_ref)
                task = task_by_ref.get(proof_ref)
                if task is not None:
                    for dependency_ref in task.depends_on_proof_refs:
                        if dependency_ref in task_by_ref:
                            visit(dependency_ref)
                visiting.remove(proof_ref)
                visited.add(proof_ref)
            for proof_ref in sorted(task_by_ref):
                visit(proof_ref)
                expected_task_id = "proof-revalidation-task:" + digest({
                    "plan_id": self.plan_id, "task_body": task.body(),
                })
                if task.task_id != expected_task_id:
                    issues.append("PROOF_REVALIDATION_TASK_PLAN_BINDING_MISMATCH")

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
    force_revalidate_refs: tuple[str, ...] = (),
    task_dependencies: Mapping[str, tuple[str, ...]] | None = None,
) -> ProofRevalidationPlan:
    """Classify proof impact and force explicitly required dependencies into replay."""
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

    if (
        not isinstance(force_revalidate_refs, tuple)
        or any(not _valid_ref(ref) for ref in force_revalidate_refs)
        or force_revalidate_refs != tuple(sorted(set(force_revalidate_refs)))
    ):
        raise ValueError("PROOF_REVALIDATION_FORCED_REFS_NOT_CANONICAL")

    proof_refs = []
    for proof in proofs:
        issues = proof.validate()
        if issues:
            raise ValueError("|".join(sorted(set(issues))))
        proof_refs.append(proof.proof_ref)
    if len(proof_refs) != len(set(proof_refs)):
        raise ValueError("PROOF_REVALIDATION_DUPLICATE_PROOF_REF")
    missing_forced = set(force_revalidate_refs) - set(proof_refs)
    if missing_forced:
        raise ValueError("PROOF_REVALIDATION_FORCED_PROOF_MISSING")
    if task_dependencies is None:
        task_dependencies = {}
    if (
        not isinstance(task_dependencies, Mapping)
        or any(key not in set(proof_refs) for key in task_dependencies)
        or any(
            not isinstance(value, tuple)
            or value != tuple(sorted(set(value)))
            or any(not _valid_ref(ref) for ref in value)
            for value in task_dependencies.values()
        )
    ):
        raise ValueError("PROOF_REVALIDATION_TASK_DEPENDENCIES_INVALID")

    tasks = []
    retained = []
    for proof in sorted(proofs, key=lambda item: item.proof_ref):
        impact = assess_proof_impact(proof, delta)
        if (
            impact.impact is ProofImpactKind.PRESERVED_OLD_SCOPE_ONLY
            and proof.proof_ref not in force_revalidate_refs
        ):
            retained.append(proof.proof_ref)
            continue
        if proof.proof_ref in force_revalidate_refs and impact.impact is ProofImpactKind.PRESERVED_OLD_SCOPE_ONLY:
            action = ProofRevalidationAction.REVALIDATE
            requires_instance = False
            impact_kind = ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
            invalidation_reasons = ("ECOLOGICAL_RELATION_DEPENDENCY_REPLAY_REQUIRED",)
        elif impact.impact is ProofImpactKind.PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK:
            action = ProofRevalidationAction.INSTANCE_CHECK
            requires_instance = True
            impact_kind = impact.impact
            invalidation_reasons = impact.invalidation_reasons
        else:
            action = ProofRevalidationAction.REVALIDATE
            requires_instance = False
            impact_kind = impact.impact
            invalidation_reasons = impact.invalidation_reasons
        tasks.append(ProofRevalidationTask(
            task_id="proof-revalidation-task:pending",
            proof_ref=proof.proof_ref,
            old_scope_digest=impact.old_scope_digest,
            new_scope_digest=impact.new_scope_digest,
            impact=impact_kind,
            action=action,
            invalidation_reasons=tuple(sorted(set(invalidation_reasons))),
            requires_instance_validation=requires_instance,
            historical_proof_retained=True,
            depends_on_proof_refs=tuple(sorted(
                set(proof.dependency_refs).intersection(proof_refs)
                | set(task_dependencies.get(proof.proof_ref, ()))
            )),
        ))

    created_at = now.astimezone(timezone.utc).isoformat()
    provisional = ProofRevalidationPlan(
        plan_id="",
        new_scope=delta.new_scope,
        tasks=tuple(tasks),
        retained_old_scope_proof_refs=tuple(sorted(retained)),
        created_at=created_at,
    )
    plan_id = "proof-revalidation-plan:" + provisional.plan_digest
    bound_tasks = tuple(
        replace(
            task,
            task_id="proof-revalidation-task:" + digest({
                "plan_id": plan_id, "task_body": task.body(),
            }),
        )
        for task in provisional.tasks
    )
    plan = ProofRevalidationPlan(
        plan_id=plan_id,
        new_scope=provisional.new_scope,
        tasks=bound_tasks,
        retained_old_scope_proof_refs=provisional.retained_old_scope_proof_refs,
        created_at=provisional.created_at,
    )
    issues = plan.validate()
    if issues:
        raise ValueError("|".join(issues))
    return plan


class ProofRevalidationStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass(frozen=True)
class ProofRevalidationReceipt:
    task_id: str
    proof_ref: str
    new_scope_digest: str
    status: ProofRevalidationStatus
    checker_version: str
    certificate_digest: str
    dependency_refs: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    assumption_refs: tuple[str, ...]
    instance_ref: str
    issued_at: str
    expires_at: str
    signer_id: str
    signature: str
    checker_ref: str = ""
    input_bundle_digest: str = ""

    def body(self) -> dict:
        body = {
            "task_id": self.task_id,
            "proof_ref": self.proof_ref,
            "new_scope_digest": self.new_scope_digest,
            "status": self.status.value if isinstance(self.status, ProofRevalidationStatus) else str(self.status),
            "checker_version": self.checker_version,
            "certificate_digest": self.certificate_digest,
            "dependency_refs": list(self.dependency_refs) if isinstance(self.dependency_refs, tuple) else [],
            "evidence_refs": list(self.evidence_refs) if isinstance(self.evidence_refs, tuple) else [],
            "assumption_refs": list(self.assumption_refs) if isinstance(self.assumption_refs, tuple) else [],
            "instance_ref": self.instance_ref,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "signer_id": self.signer_id,
        }
        # Omit the additive field for legacy receipts so their signatures remain
        # verifiable during the compatibility window.
        if self.checker_ref:
            body["checker_ref"] = self.checker_ref
        if self.input_bundle_digest:
            body["input_bundle_digest"] = self.input_bundle_digest
        return body

    @property
    def receipt_digest(self) -> str:
        return digest({"body": self.body(), "signature": self.signature})

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not _valid_ref(self.task_id) or not self.task_id.startswith("proof-revalidation-task:"):
            issues.append("PROOF_REVALIDATION_RECEIPT_TASK_ID_INVALID")
        if not _valid_ref(self.proof_ref):
            issues.append("PROOF_REVALIDATION_RECEIPT_PROOF_REF_INVALID")
        if not _valid_digest(self.new_scope_digest):
            issues.append("PROOF_REVALIDATION_RECEIPT_SCOPE_DIGEST_INVALID")
        if not isinstance(self.status, ProofRevalidationStatus):
            issues.append("PROOF_REVALIDATION_RECEIPT_STATUS_INVALID")
        if not _valid_ref(self.checker_version) or not _valid_ref(self.signer_id):
            issues.append("PROOF_REVALIDATION_RECEIPT_AUTHORITY_INVALID")
        if self.checker_ref and not _valid_ref(self.checker_ref):
            issues.append("PROOF_REVALIDATION_RECEIPT_CHECKER_REF_INVALID")
        if self.input_bundle_digest and not _valid_digest(self.input_bundle_digest):
            issues.append("PROOF_REVALIDATION_RECEIPT_INPUT_BUNDLE_DIGEST_INVALID")
        if self.status is ProofRevalidationStatus.PASS:
            if not _valid_digest(self.certificate_digest):
                issues.append("PROOF_REVALIDATION_RECEIPT_CERTIFICATE_REQUIRED")
        elif self.certificate_digest and not _valid_digest(self.certificate_digest):
            issues.append("PROOF_REVALIDATION_RECEIPT_CERTIFICATE_INVALID")
        for name, values in (
            ("DEPENDENCY", self.dependency_refs),
            ("EVIDENCE", self.evidence_refs),
            ("ASSUMPTION", self.assumption_refs),
        ):
            if not isinstance(values, tuple) or any(not _valid_ref(item) for item in values):
                issues.append("PROOF_REVALIDATION_RECEIPT_" + name + "_REFS_INVALID")
            elif tuple(sorted(set(values))) != values:
                issues.append("PROOF_REVALIDATION_RECEIPT_" + name + "_REFS_NOT_CANONICAL")
        if not isinstance(self.instance_ref, str) or (self.instance_ref and not _valid_ref(self.instance_ref)):
            issues.append("PROOF_REVALIDATION_RECEIPT_INSTANCE_REF_INVALID")
        try:
            issued = datetime.fromisoformat(self.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            if issued.tzinfo is None or expires.tzinfo is None:
                issues.append("PROOF_REVALIDATION_RECEIPT_TIME_MUST_BE_AWARE")
            elif expires <= issued:
                issues.append("PROOF_REVALIDATION_RECEIPT_VALIDITY_INTERVAL_INVALID")
        except (AttributeError, TypeError, ValueError):
            issues.append("PROOF_REVALIDATION_RECEIPT_TIME_INVALID")
        if not isinstance(self.signature, str) or len(self.signature) not in {64, 128} or any(
            ch not in "0123456789abcdef" for ch in self.signature
        ):
            issues.append("PROOF_REVALIDATION_RECEIPT_SIGNATURE_INVALID")
        return tuple(sorted(set(issues)))


class ProofRevalidationVerifier(Protocol):
    def verify(
        self, receipt: ProofRevalidationReceipt, task: ProofRevalidationTask,
        proof: LocalProofRecord, new_scope: LocalScope, *, now: datetime,
    ) -> bool: ...


class HMACProofRevalidationVerifier:
    """Reference HMAC verifier; production deployments should use KMS/PKI-backed authority."""

    def __init__(self, key: bytes, signer_id: str, *, checker_ref: str | None = None):
        if not isinstance(key, bytes) or len(key) < 32 or not _valid_ref(signer_id):
            raise ValueError("PROOF_REVALIDATION_HMAC_AUTHORITY_INVALID")
        if checker_ref is not None and not _valid_ref(checker_ref):
            raise ValueError("PROOF_REVALIDATION_HMAC_CHECKER_REF_INVALID")
        self.key = key
        self.signer_id = signer_id
        self.checker_ref = checker_ref

    def sign(
        self, task: ProofRevalidationTask, *, status: ProofRevalidationStatus,
        checker_version: str, issued_at: str, expires_at: str,
        certificate_digest: str = "", dependency_refs: tuple[str, ...] = (),
        evidence_refs: tuple[str, ...] = (), assumption_refs: tuple[str, ...] = (),
        instance_ref: str = "", checker_ref: str = "", input_bundle_digest: str = "",
    ) -> ProofRevalidationReceipt:
        if task.validate():
            raise ValueError("PROOF_REVALIDATION_TASK_INVALID")
        resolved_checker_ref = checker_ref or self.checker_ref or ""
        if self.checker_ref is not None and resolved_checker_ref != self.checker_ref:
            raise ValueError("PROOF_REVALIDATION_HMAC_CHECKER_REF_NOT_TRUSTED")
        provisional = ProofRevalidationReceipt(
            task_id=task.task_id,
            proof_ref=task.proof_ref,
            new_scope_digest=task.new_scope_digest,
            status=status,
            checker_version=checker_version,
            certificate_digest=certificate_digest,
            dependency_refs=tuple(dependency_refs),
            evidence_refs=tuple(evidence_refs),
            assumption_refs=tuple(assumption_refs),
            instance_ref=instance_ref,
            issued_at=issued_at,
            expires_at=expires_at,
            signer_id=self.signer_id,
            signature="0" * 64,
            checker_ref=resolved_checker_ref,
            input_bundle_digest=input_bundle_digest,
        )
        unsigned_issues = tuple(
            issue for issue in provisional.validate()
            if issue != "PROOF_REVALIDATION_RECEIPT_SIGNATURE_INVALID"
        )
        if unsigned_issues:
            raise ValueError("|".join(unsigned_issues))
        signature = hmac.new(
            self.key, digest(provisional.body()).encode("ascii"), hashlib.sha256
        ).hexdigest()
        receipt = replace(provisional, signature=signature)
        issues = receipt.validate()
        if issues:
            raise ValueError("|".join(issues))
        return receipt

    def verify(
        self, receipt: ProofRevalidationReceipt, task: ProofRevalidationTask,
        proof: LocalProofRecord, new_scope: LocalScope, *, now: datetime,
    ) -> bool:
        if (not isinstance(receipt, ProofRevalidationReceipt)
            or not isinstance(receipt.signature, str)
            or len(receipt.signature) != 64
            or not isinstance(task, ProofRevalidationTask)
            or not isinstance(proof, LocalProofRecord)
            or not isinstance(new_scope, LocalScope)
            or not isinstance(now, datetime) or now.tzinfo is None):
            return False
        if receipt.validate() or task.validate() or proof.validate() or new_scope.validate():
            return False
        if (
            receipt.signer_id != self.signer_id
            or (self.checker_ref is not None and receipt.checker_ref != self.checker_ref)
            or receipt.task_id != task.task_id
            or receipt.proof_ref != proof.proof_ref
            or receipt.new_scope_digest != new_scope.scope_digest
            or task.new_scope_digest != new_scope.scope_digest
            or task.old_scope_digest != proof.scope.scope_digest
            or (task.requires_instance_validation and not receipt.instance_ref)
            or (not task.requires_instance_validation and bool(receipt.instance_ref))
        ):
            return False
        try:
            issued = datetime.fromisoformat(receipt.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(receipt.expires_at.replace("Z", "+00:00"))
        except (AttributeError, TypeError, ValueError):
            return False
        if not issued <= now.astimezone(timezone.utc) <= expires:
            return False
        expected = hmac.new(
            self.key, digest(receipt.body()).encode("ascii"), hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, receipt.signature)


@dataclass(frozen=True)
class ProofRevalidationOutcome:
    plan_id: str
    task_id: str
    status: ProofRevalidationStatus
    historical_proof_ref: str
    historical_proof_retained: bool
    new_proof: LocalProofRecord | None
    receipt_digest: str

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not _valid_ref(self.plan_id) or not self.plan_id.startswith("proof-revalidation-plan:"):
            issues.append("PROOF_REVALIDATION_OUTCOME_PLAN_ID_INVALID")
        if not _valid_ref(self.task_id) or not self.task_id.startswith("proof-revalidation-task:"):
            issues.append("PROOF_REVALIDATION_OUTCOME_TASK_ID_INVALID")
        if not isinstance(self.status, ProofRevalidationStatus):
            issues.append("PROOF_REVALIDATION_OUTCOME_STATUS_INVALID")
        if not _valid_ref(self.historical_proof_ref) or self.historical_proof_retained is not True:
            issues.append("PROOF_REVALIDATION_OUTCOME_HISTORY_NOT_RETAINED")
        if not _valid_digest(self.receipt_digest):
            issues.append("PROOF_REVALIDATION_OUTCOME_RECEIPT_DIGEST_INVALID")
        if self.status is ProofRevalidationStatus.PASS:
            if not isinstance(self.new_proof, LocalProofRecord):
                issues.append("PROOF_REVALIDATION_OUTCOME_NEW_PROOF_REQUIRED")
            elif self.new_proof.validate():
                issues.append("PROOF_REVALIDATION_OUTCOME_NEW_PROOF_INVALID")
            elif self.new_proof.proof_ref == self.historical_proof_ref:
                issues.append("PROOF_REVALIDATION_OUTCOME_MUST_CREATE_NEW_PROOF_REF")
        elif self.new_proof is not None:
            issues.append("PROOF_REVALIDATION_OUTCOME_NONPASS_MUST_NOT_CREATE_PROOF")
        return tuple(sorted(set(issues)))


class ProofRevalidationCoordinator:
    """Apply a trusted checker receipt without mutating or deleting the historical proof."""

    @staticmethod
    def apply_receipt(
        plan: ProofRevalidationPlan, task: ProofRevalidationTask,
        proof: LocalProofRecord, receipt: ProofRevalidationReceipt,
        verifier: ProofRevalidationVerifier, *, now: datetime,
    ) -> ProofRevalidationOutcome:
        if not isinstance(plan, ProofRevalidationPlan):
            raise ValueError("PROOF_REVALIDATION_PLAN_INVALID")
        if not isinstance(task, ProofRevalidationTask):
            raise ValueError("PROOF_REVALIDATION_TASK_INVALID")
        if not isinstance(proof, LocalProofRecord):
            raise ValueError("PROOF_REVALIDATION_PROOF_INVALID")
        if not isinstance(receipt, ProofRevalidationReceipt):
            raise ValueError("PROOF_REVALIDATION_RECEIPT_INVALID")
        receipt_issues = receipt.validate()
        if receipt_issues:
            raise ValueError("PROOF_REVALIDATION_RECEIPT_INVALID|" + "|".join(receipt_issues))
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("PROOF_REVALIDATION_NOW_MUST_BE_TIMEZONE_AWARE")
        plan_issues = plan.validate()
        if plan_issues:
            raise ValueError("PROOF_REVALIDATION_PLAN_INVALID|" + "|".join(plan_issues))
        if task not in plan.tasks:
            raise ValueError("PROOF_REVALIDATION_TASK_NOT_IN_PLAN")
        if proof.validate():
            raise ValueError("PROOF_REVALIDATION_PROOF_INVALID")
        if proof.proof_ref != task.proof_ref or proof.scope.scope_digest != task.old_scope_digest:
            raise ValueError("PROOF_REVALIDATION_HISTORICAL_PROOF_MISMATCH")
        if plan.new_scope.scope_digest != task.new_scope_digest:
            raise ValueError("PROOF_REVALIDATION_TARGET_SCOPE_MISMATCH")
        if not verifier.verify(receipt, task, proof, plan.new_scope, now=now):
            raise ValueError("PROOF_REVALIDATION_RECEIPT_REJECTED")

        new_proof = None
        if receipt.status is ProofRevalidationStatus.PASS:
            instance_check = task.requires_instance_validation
            new_proof = LocalProofRecord(
                proof_ref="proof:revalidated:" + digest({
                    "historical_proof_ref": proof.proof_ref,
                    "task_id": task.task_id,
                    "receipt_digest": receipt.receipt_digest,
                }),
                scope=plan.new_scope,
                proof_kind=ProofKind.INSTANCE if instance_check else proof.proof_kind,
                dependency_refs=receipt.dependency_refs,
                evidence_refs=receipt.evidence_refs,
                assumption_refs=receipt.assumption_refs,
                certificate_digest=receipt.certificate_digest,
                checker_version=receipt.checker_version,
                parameter_domain_ref="" if instance_check else proof.parameter_domain_ref,
                instance_ref=receipt.instance_ref if instance_check else proof.instance_ref,
            )
            new_issues = new_proof.validate()
            if new_issues:
                raise ValueError("PROOF_REVALIDATION_NEW_PROOF_INVALID|" + "|".join(new_issues))

        outcome = ProofRevalidationOutcome(
            plan_id=plan.plan_id,
            task_id=task.task_id,
            status=receipt.status,
            historical_proof_ref=proof.proof_ref,
            historical_proof_retained=True,
            new_proof=new_proof,
            receipt_digest=receipt.receipt_digest,
        )
        issues = outcome.validate()
        if issues:
            raise ValueError("|".join(issues))
        return outcome



class Ed25519ProofRevalidationSigner:
    """Asymmetric proof-revalidation signer; private key custody is deployment-owned."""

    def __init__(
        self, private_key: Ed25519PrivateKey, signer_id: str, *,
        checker_ref: str | None = None,
    ):
        if not isinstance(private_key, Ed25519PrivateKey) or not _valid_ref(signer_id):
            raise ValueError("ED25519_PROOF_REVALIDATION_SIGNER_INVALID")
        if checker_ref is not None and not _valid_ref(checker_ref):
            raise ValueError("ED25519_PROOF_REVALIDATION_CHECKER_REF_INVALID")
        self._private_key = private_key
        self.signer_id = signer_id
        self.checker_ref = checker_ref

    def sign(
        self, task: ProofRevalidationTask, *, status: ProofRevalidationStatus,
        checker_version: str, issued_at: str, expires_at: str,
        certificate_digest: str = "", dependency_refs: tuple[str, ...] = (),
        evidence_refs: tuple[str, ...] = (), assumption_refs: tuple[str, ...] = (),
        instance_ref: str = "", checker_ref: str = "", input_bundle_digest: str = "",
    ) -> ProofRevalidationReceipt:
        if task.validate():
            raise ValueError("PROOF_REVALIDATION_TASK_INVALID")
        resolved_checker_ref = checker_ref or self.checker_ref or ""
        if self.checker_ref is not None and resolved_checker_ref != self.checker_ref:
            raise ValueError("ED25519_PROOF_REVALIDATION_CHECKER_REF_NOT_TRUSTED")
        provisional = ProofRevalidationReceipt(
            task_id=task.task_id,
            proof_ref=task.proof_ref,
            new_scope_digest=task.new_scope_digest,
            status=status,
            checker_version=checker_version,
            certificate_digest=certificate_digest,
            dependency_refs=tuple(dependency_refs),
            evidence_refs=tuple(evidence_refs),
            assumption_refs=tuple(assumption_refs),
            instance_ref=instance_ref,
            issued_at=issued_at,
            expires_at=expires_at,
            signer_id=self.signer_id,
            signature="0" * 128,
            checker_ref=resolved_checker_ref,
            input_bundle_digest=input_bundle_digest,
        )
        unsigned_issues = tuple(
            issue for issue in provisional.validate()
            if issue != "PROOF_REVALIDATION_RECEIPT_SIGNATURE_INVALID"
        )
        if unsigned_issues:
            raise ValueError("|".join(unsigned_issues))
        signature = self._private_key.sign(
            digest(provisional.body()).encode("ascii"),
        ).hex()
        receipt = replace(provisional, signature=signature)
        issues = receipt.validate()
        if issues:
            raise ValueError("|".join(issues))
        return receipt


class Ed25519ProofRevalidationVerifier:
    """Public-key-only verifier; cannot mint checker receipts."""

    def __init__(
        self, public_key: Ed25519PublicKey, signer_id: str, *,
        checker_ref: str | None = None,
    ):
        if not isinstance(public_key, Ed25519PublicKey) or not _valid_ref(signer_id):
            raise ValueError("ED25519_PROOF_REVALIDATION_VERIFIER_INVALID")
        if checker_ref is not None and not _valid_ref(checker_ref):
            raise ValueError("ED25519_PROOF_REVALIDATION_CHECKER_REF_INVALID")
        self._public_key = public_key
        self.signer_id = signer_id
        self.checker_ref = checker_ref

    def verify(
        self, receipt: ProofRevalidationReceipt, task: ProofRevalidationTask,
        proof: LocalProofRecord, new_scope: LocalScope, *, now: datetime,
    ) -> bool:
        if (
            not isinstance(receipt, ProofRevalidationReceipt)
            or not isinstance(receipt.signature, str)
            or len(receipt.signature) != 128
            or not isinstance(task, ProofRevalidationTask)
            or not isinstance(proof, LocalProofRecord)
            or not isinstance(new_scope, LocalScope)
            or not isinstance(now, datetime)
            or now.tzinfo is None
        ):
            return False
        if receipt.validate() or task.validate() or proof.validate() or new_scope.validate():
            return False
        if (
            receipt.signer_id != self.signer_id
            or (self.checker_ref is not None and receipt.checker_ref != self.checker_ref)
            or receipt.task_id != task.task_id
            or receipt.proof_ref != proof.proof_ref
            or receipt.new_scope_digest != new_scope.scope_digest
            or task.new_scope_digest != new_scope.scope_digest
            or task.old_scope_digest != proof.scope.scope_digest
            or (task.requires_instance_validation and not receipt.instance_ref)
            or (not task.requires_instance_validation and bool(receipt.instance_ref))
        ):
            return False
        try:
            issued = datetime.fromisoformat(receipt.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(receipt.expires_at.replace("Z", "+00:00"))
            current = now.astimezone(timezone.utc)
            if not issued <= current <= expires:
                return False
            self._public_key.verify(
                bytes.fromhex(receipt.signature),
                digest(receipt.body()).encode("ascii"),
            )
            return True
        except (AttributeError, TypeError, ValueError, InvalidSignature):
            return False
