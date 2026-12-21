"""Fail-closed adapter from an independently operated checker to signed receipts.

This module is orchestration glue, not a proof checker. The checker implementation
must run behind an independently controlled process/service boundary. This adapter
validates its response contract, binds it to the exact plan/task/proof/scope, and
asks a separately configured signer to issue the receipt consumed by the store.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Protocol

from .eag_ps import digest
from .locality import LocalProofRecord
from .proof_revalidation import (
    ProofRevalidationPlan,
    ProofRevalidationReceipt,
    ProofRevalidationStatus,
    ProofRevalidationTask,
)
from .postgres_proof_revalidation_store import ProofRevalidationLease


def _ref(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _digest(value: object) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


def _canonical_refs(values: object) -> bool:
    return (
        isinstance(values, tuple)
        and all(_ref(value) for value in values)
        and values == tuple(sorted(set(values)))
    )


@dataclass(frozen=True)
class CheckerDecision:
    """Machine result returned by the independent checker, before attestation."""

    checker_ref: str
    checker_version: str
    status: ProofRevalidationStatus
    certificate_digest: str
    dependency_refs: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    assumption_refs: tuple[str, ...]
    instance_ref: str = ""

    def validate(self, task: ProofRevalidationTask) -> tuple[str, ...]:
        issues: list[str] = []
        if not _ref(self.checker_ref) or not _ref(self.checker_version):
            issues.append("CHECKER_DECISION_AUTHORITY_REQUIRED")
        if not isinstance(self.status, ProofRevalidationStatus):
            issues.append("CHECKER_DECISION_STATUS_INVALID")
        if self.status is ProofRevalidationStatus.PASS:
            if not _digest(self.certificate_digest):
                issues.append("CHECKER_DECISION_PASS_CERTIFICATE_REQUIRED")
            if not _canonical_refs(self.evidence_refs) or not self.evidence_refs:
                issues.append("CHECKER_DECISION_PASS_EVIDENCE_REQUIRED")
        elif self.certificate_digest and not _digest(self.certificate_digest):
            issues.append("CHECKER_DECISION_CERTIFICATE_INVALID")
        for name, refs in (
            ("DEPENDENCY", self.dependency_refs),
            ("EVIDENCE", self.evidence_refs),
            ("ASSUMPTION", self.assumption_refs),
        ):
            if not _canonical_refs(refs):
                issues.append("CHECKER_DECISION_" + name + "_REFS_NOT_CANONICAL")
        if not isinstance(self.instance_ref, str):
            issues.append("CHECKER_DECISION_INSTANCE_REF_INVALID")
        elif task.requires_instance_validation and not _ref(self.instance_ref):
            issues.append("CHECKER_DECISION_INSTANCE_REF_REQUIRED")
        elif not task.requires_instance_validation and self.instance_ref:
            issues.append("CHECKER_DECISION_UNEXPECTED_INSTANCE_REF")
        return tuple(sorted(set(issues)))


class IndependentProofChecker(Protocol):
    """Port implemented by a separately deployed checker, not by the worker."""

    def check(
        self,
        plan: ProofRevalidationPlan,
        task: ProofRevalidationTask,
        proof: LocalProofRecord,
        *,
        idempotency_key: str,
        heartbeat: Callable[[], ProofRevalidationLease],
    ) -> CheckerDecision: ...


class ProofRevalidationReceiptSigner(Protocol):
    """Signing port; production implementations should delegate to KMS/HSM/PKI."""

    def sign(
        self,
        task: ProofRevalidationTask,
        *,
        status: ProofRevalidationStatus,
        checker_version: str,
        issued_at: str,
        expires_at: str,
        certificate_digest: str = "",
        dependency_refs: tuple[str, ...] = (),
        evidence_refs: tuple[str, ...] = (),
        assumption_refs: tuple[str, ...] = (),
        instance_ref: str = "",
        checker_ref: str = "",
    ) -> ProofRevalidationReceipt: ...


class ProofRevalidationCheckerExecutor:
    """Strict adapter implementing the worker's executor port.

    The adapter does not infer proof validity from metadata. Only a configured
    checker can return a decision; only a configured signer can attest it. A
    malformed response, checker identity mismatch, plan mismatch, or signing
    mismatch raises and leaves the leased task retryable.
    """

    def __init__(
        self,
        checker: IndependentProofChecker,
        signer: ProofRevalidationReceiptSigner,
        *,
        checker_ref: str,
        checker_version: str,
        receipt_ttl_seconds: int = 300,
        clock: Callable[[], datetime] | None = None,
    ):
        if not callable(getattr(checker, "check", None)):
            raise ValueError("CHECKER_EXECUTOR_CHECKER_REQUIRED")
        if not callable(getattr(signer, "sign", None)):
            raise ValueError("CHECKER_EXECUTOR_SIGNER_REQUIRED")
        if not _ref(checker_ref) or not _ref(checker_version):
            raise ValueError("CHECKER_EXECUTOR_IDENTITY_REQUIRED")
        if type(receipt_ttl_seconds) is not int or not 1 <= receipt_ttl_seconds <= 86400:
            raise ValueError("CHECKER_EXECUTOR_RECEIPT_TTL_INVALID")
        self.checker = checker
        self.signer = signer
        self.checker_ref = checker_ref
        self.checker_version = checker_version
        self.receipt_ttl_seconds = receipt_ttl_seconds
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def execute(
        self,
        plan: ProofRevalidationPlan,
        task: ProofRevalidationTask,
        proof: LocalProofRecord,
        *,
        idempotency_key: str,
        heartbeat: Callable[[], ProofRevalidationLease],
    ) -> ProofRevalidationReceipt:
        if (
            not isinstance(plan, ProofRevalidationPlan) or plan.validate()
            or not isinstance(task, ProofRevalidationTask) or task.validate()
            or task not in plan.tasks
            or not isinstance(proof, LocalProofRecord) or proof.validate()
            or proof.proof_ref != task.proof_ref
            or proof.scope.scope_digest != task.old_scope_digest
            or plan.new_scope.scope_digest != task.new_scope_digest
            or idempotency_key != task.task_id
            or not callable(heartbeat)
        ):
            raise ValueError("CHECKER_EXECUTOR_INPUT_BINDING_INVALID")

        # Refresh the lease before handing control to a potentially long-running checker.
        heartbeat()
        decision = self.checker.check(
            plan, task, proof, idempotency_key=idempotency_key, heartbeat=heartbeat,
        )
        if not isinstance(decision, CheckerDecision):
            raise ValueError("CHECKER_EXECUTOR_DECISION_TYPE_INVALID")
        decision_issues = decision.validate(task)
        if decision_issues:
            raise ValueError("CHECKER_EXECUTOR_DECISION_INVALID|" + "|".join(decision_issues))
        if (
            decision.checker_ref != self.checker_ref
            or decision.checker_version != self.checker_version
        ):
            raise ValueError("CHECKER_EXECUTOR_UNTRUSTED_CHECKER_IDENTITY")

        issued = self.clock()
        if not isinstance(issued, datetime) or issued.tzinfo is None:
            raise ValueError("CHECKER_EXECUTOR_CLOCK_MUST_BE_AWARE")
        issued = issued.astimezone(timezone.utc)
        expires = issued + timedelta(seconds=self.receipt_ttl_seconds)
        receipt = self.signer.sign(
            task,
            status=decision.status,
            checker_version=decision.checker_version,
            issued_at=issued.isoformat(),
            expires_at=expires.isoformat(),
            certificate_digest=decision.certificate_digest,
            dependency_refs=decision.dependency_refs,
            evidence_refs=decision.evidence_refs,
            assumption_refs=decision.assumption_refs,
            instance_ref=decision.instance_ref,
            checker_ref=self.checker_ref,
        )
        if (
            not isinstance(receipt, ProofRevalidationReceipt)
            or receipt.validate()
            or receipt.task_id != task.task_id
            or receipt.proof_ref != proof.proof_ref
            or receipt.new_scope_digest != plan.new_scope.scope_digest
            or receipt.status is not decision.status
            or receipt.checker_version != decision.checker_version
            or receipt.checker_ref != self.checker_ref
            or receipt.certificate_digest != decision.certificate_digest
            or receipt.dependency_refs != decision.dependency_refs
            or receipt.evidence_refs != decision.evidence_refs
            or receipt.assumption_refs != decision.assumption_refs
            or receipt.instance_ref != decision.instance_ref
            or receipt.issued_at != issued.isoformat()
            or receipt.expires_at != expires.isoformat()
        ):
            raise ValueError("CHECKER_EXECUTOR_SIGNED_RECEIPT_BINDING_INVALID")
        return receipt
