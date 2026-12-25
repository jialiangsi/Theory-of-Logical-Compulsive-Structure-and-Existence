"""Fail-closed adapter from an independently operated checker to signed receipts.

This module is orchestration glue, not a proof checker. The checker implementation
must run behind an independently controlled process/service boundary. This adapter
validates its response contract, binds it to the exact plan/task/proof/scope, and
asks a separately configured signer to issue the receipt consumed by the store.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from collections.abc import Mapping
from typing import Callable, Protocol

from .eag_ps import digest
from .locality import LocalProofRecord
from .proof_certificate import ProofCertificate
from .proof_certificate_v2 import ProofCertificateV2

Certificate = ProofCertificate | ProofCertificateV2
from .store_ports import ProofCertificateStorePort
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


def _certificate_dependency_refs(certificate: Certificate) -> tuple[str, ...] | None:
    """Resolve V2 proof dependencies from typed proof-reference DAG outputs.

    V2 certificates intentionally forbid the legacy external dependency_refs
    field. Their dependency closure is carried by LOCAL_PROOF_CERTIFICATE nodes.
    """
    if isinstance(certificate, ProofCertificate):
        return tuple(sorted(certificate.dependency_refs))
    if not isinstance(certificate, ProofCertificateV2) or certificate.dependency_refs:
        return None
    refs: list[str] = []
    for node in certificate.nodes:
        output = node.output_structure
        if not isinstance(output, Mapping):
            continue
        effect = output.get("effect")
        if not isinstance(effect, str) or not effect.startswith(
            "ECOLOGICAL_PROOF_REFERENCE:"
        ):
            continue
        assignment = output.get("assignment")
        if not isinstance(assignment, Mapping):
            return None
        source_kind = assignment.get("source_kind")
        proof_ref = assignment.get("proof_ref")
        if source_kind == "LOCAL_PROOF_CERTIFICATE":
            if (
                not _ref(proof_ref)
                or effect != "ECOLOGICAL_PROOF_REFERENCE:" + proof_ref + ":PROVEN"
            ):
                return None
            refs.append(proof_ref)
    result = tuple(sorted(refs))
    if len(result) != len(set(result)):
        return None
    return result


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
    input_bundle_digest: str = ""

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
        if self.input_bundle_digest and not _digest(self.input_bundle_digest):
            issues.append("CHECKER_DECISION_INPUT_BUNDLE_DIGEST_INVALID")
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


class CertificateAwareIndependentProofChecker(Protocol):
    """Checker port that receives the resolved, digest-verified certificate body."""

    def check_with_certificate(
        self,
        plan: ProofRevalidationPlan,
        task: ProofRevalidationTask,
        proof: LocalProofRecord,
        certificate: Certificate,
        *,
        idempotency_key: str,
        heartbeat: Callable[[], ProofRevalidationLease],
    ) -> CheckerDecision: ...


class BundleAwareIndependentProofChecker(Protocol):
    """Checker port that receives the complete canonical replay-input bundle."""

    def check_with_bundle(
        self, plan: ProofRevalidationPlan, task: ProofRevalidationTask,
        proof: LocalProofRecord, certificate: ProofCertificateV2, bundle: Any, *,
        idempotency_key: str, heartbeat: Callable[[], ProofRevalidationLease],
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
        certificate_store: ProofCertificateStorePort | None = None,
        require_certificate_artifact: bool = False,
        input_bundle_provider=None,
    ):
        if not callable(getattr(checker, "check", None)):
            raise ValueError("CHECKER_EXECUTOR_CHECKER_REQUIRED")
        if not callable(getattr(signer, "sign", None)):
            raise ValueError("CHECKER_EXECUTOR_SIGNER_REQUIRED")
        if not _ref(checker_ref) or not _ref(checker_version):
            raise ValueError("CHECKER_EXECUTOR_IDENTITY_REQUIRED")
        if type(receipt_ttl_seconds) is not int or not 1 <= receipt_ttl_seconds <= 86400:
            raise ValueError("CHECKER_EXECUTOR_RECEIPT_TTL_INVALID")
        if type(require_certificate_artifact) is not bool:
            raise ValueError("CHECKER_EXECUTOR_CERTIFICATE_REQUIREMENT_INVALID")
        if require_certificate_artifact and certificate_store is None:
            raise ValueError("CHECKER_EXECUTOR_CERTIFICATE_STORE_REQUIRED")
        if certificate_store is not None and not callable(
            getattr(checker, "check_with_certificate", None)
        ):
            raise ValueError("CHECKER_EXECUTOR_CERTIFICATE_AWARE_CHECKER_REQUIRED")
        if certificate_store is not None and not callable(getattr(certificate_store, "get", None)):
            raise ValueError("CHECKER_EXECUTOR_CERTIFICATE_STORE_INVALID")
        if input_bundle_provider is not None and (
            certificate_store is None
            or not callable(getattr(input_bundle_provider, "build", None))
            or not callable(getattr(checker, "check_with_bundle", None))
        ):
            raise ValueError("CHECKER_EXECUTOR_INPUT_BUNDLE_WIRING_INVALID")
        self.checker = checker
        self.signer = signer
        self.checker_ref = checker_ref
        self.checker_version = checker_version
        self.receipt_ttl_seconds = receipt_ttl_seconds
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.certificate_store = certificate_store
        self.require_certificate_artifact = require_certificate_artifact
        self.input_bundle_provider = input_bundle_provider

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
        if self.certificate_store is not None:
            certificate = self.certificate_store.get(proof.certificate_digest)
            certificate_issues = (
                certificate.validate()
                if isinstance(certificate, (ProofCertificate, ProofCertificateV2))
                else ("CHECKER_EXECUTOR_CERTIFICATE_TYPE_INVALID",)
            )
            binding_issues = []
            if isinstance(certificate, (ProofCertificate, ProofCertificateV2)):
                if certificate.certificate_digest != proof.certificate_digest:
                    binding_issues.append("DIGEST_MISMATCH")
                if certificate.proof_ref != proof.proof_ref:
                    binding_issues.append("PROOF_REF_MISMATCH")
                if certificate.scope_digest != proof.scope.scope_digest:
                    binding_issues.append("SCOPE_DIGEST_MISMATCH")
                # With a V6 bundle, typed dependency closure is verified by the
                # bundle validator and independent compositional checker. Root
                # relation proofs intentionally keep LocalProofRecord.dependencies
                # empty because the coordinator owns their task-dependency DAG.
                if (
                    isinstance(certificate, ProofCertificateV2)
                    and self.input_bundle_provider is None
                ):
                    encoded_dependencies = _certificate_dependency_refs(certificate)
                    if encoded_dependencies != tuple(sorted(proof.dependency_refs)):
                        binding_issues.append("DEPENDENCY_REFS_MISMATCH")
                elif isinstance(certificate, ProofCertificate) and (
                    certificate.dependency_refs != tuple(sorted(proof.dependency_refs))
                ):
                    binding_issues.append("DEPENDENCY_REFS_MISMATCH")
                if certificate.evidence_refs != tuple(sorted(proof.evidence_refs)):
                    binding_issues.append("EVIDENCE_REFS_MISMATCH")
                if certificate.assumption_refs != tuple(sorted(proof.assumption_refs)):
                    binding_issues.append("ASSUMPTION_REFS_MISMATCH")
            if certificate_issues or binding_issues:
                raise ValueError("CHECKER_EXECUTOR_CERTIFICATE_BINDING_INVALID|" + "|".join((*certificate_issues, *binding_issues)))
            if self.input_bundle_provider is not None:
                if not isinstance(certificate, ProofCertificateV2):
                    raise ValueError("CHECKER_EXECUTOR_V2_CERTIFICATE_REQUIRED_FOR_BUNDLE")
                bundle = self.input_bundle_provider.build(plan, task, proof, certificate)
                if (
                    not callable(getattr(bundle, "validate", None))
                    or bundle.validate()
                    or not callable(getattr(bundle, "to_payload", None))
                    or not _digest(getattr(bundle, "bundle_digest", None))
                ):
                    raise ValueError("CHECKER_EXECUTOR_INPUT_BUNDLE_INVALID")
                decision = self.checker.check_with_bundle(
                    plan, task, proof, certificate, bundle,
                    idempotency_key=idempotency_key, heartbeat=heartbeat,
                )
            else:
                bundle = None
                decision = self.checker.check_with_certificate(
                    plan, task, proof, certificate,
                    idempotency_key=idempotency_key, heartbeat=heartbeat,
                )
        else:
            if self.require_certificate_artifact:
                raise ValueError("CHECKER_EXECUTOR_CERTIFICATE_ARTIFACT_REQUIRED")
            decision = self.checker.check(
                plan, task, proof, idempotency_key=idempotency_key, heartbeat=heartbeat,
            )
        if not isinstance(decision, CheckerDecision):
            raise ValueError("CHECKER_EXECUTOR_DECISION_TYPE_INVALID")
        decision_issues = decision.validate(task)
        if decision_issues:
            raise ValueError("CHECKER_EXECUTOR_DECISION_INVALID|" + "|".join(decision_issues))
        if self.input_bundle_provider is None and decision.input_bundle_digest:
            raise ValueError("CHECKER_EXECUTOR_UNEXPECTED_INPUT_BUNDLE_DIGEST")
        if self.input_bundle_provider is not None and decision.input_bundle_digest != bundle.bundle_digest:
            raise ValueError("CHECKER_EXECUTOR_INPUT_BUNDLE_BINDING_MISMATCH")
        if (
            decision.checker_ref != self.checker_ref
            or decision.checker_version != self.checker_version
        ):
            raise ValueError("CHECKER_EXECUTOR_UNTRUSTED_CHECKER_IDENTITY")
        # The checker may not narrow, omit, or substitute the proof's dependency
        # closure when asking the signer to attest its result.
        if (
            decision.dependency_refs != tuple(sorted(proof.dependency_refs))
            or decision.assumption_refs != tuple(sorted(proof.assumption_refs))
        ):
            raise ValueError("CHECKER_EXECUTOR_DECISION_PROOF_BINDING_MISMATCH")
        if self.certificate_store is not None:
            if decision.certificate_digest != certificate.certificate_digest:
                raise ValueError("CHECKER_EXECUTOR_CERTIFICATE_DECISION_BINDING_MISMATCH")
            # A PASS must be backed by the exact artifact that was loaded. A
            # non-PASS may report newly observed evidence references for the
            # new scope, but it cannot replace the historical proof artifact.
            if (
                decision.status is ProofRevalidationStatus.PASS
                and (
                    (
                        not isinstance(certificate, ProofCertificateV2)
                        or self.input_bundle_provider is None
                    )
                    and decision.dependency_refs != _certificate_dependency_refs(certificate)
                    or decision.evidence_refs != certificate.evidence_refs
                    or decision.assumption_refs != certificate.assumption_refs
                )
            ):
                raise ValueError("CHECKER_EXECUTOR_CERTIFICATE_DECISION_BINDING_MISMATCH")
        elif decision.status is ProofRevalidationStatus.PASS:
            # A metadata-only legacy checker may report a negative or unresolved
            # result, but can never produce an attested PASS without the artifact.
            raise ValueError("CHECKER_EXECUTOR_PASS_CERTIFICATE_REQUIRED")

        issued = self.clock()
        if not isinstance(issued, datetime) or issued.tzinfo is None:
            raise ValueError("CHECKER_EXECUTOR_CLOCK_MUST_BE_AWARE")
        issued = issued.astimezone(timezone.utc)
        expires = issued + timedelta(seconds=self.receipt_ttl_seconds)
        receipt_args = {
            "status": decision.status,
            "checker_version": decision.checker_version,
            "issued_at": issued.isoformat(),
            "expires_at": expires.isoformat(),
            "certificate_digest": decision.certificate_digest,
            "dependency_refs": decision.dependency_refs,
            "evidence_refs": decision.evidence_refs,
            "assumption_refs": decision.assumption_refs,
            "instance_ref": decision.instance_ref,
            "checker_ref": self.checker_ref,
        }
        if decision.input_bundle_digest:
            receipt_args["input_bundle_digest"] = decision.input_bundle_digest
        receipt = self.signer.sign(task, **receipt_args)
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
            or receipt.input_bundle_digest != decision.input_bundle_digest
            or receipt.issued_at != issued.isoformat()
            or receipt.expires_at != expires.isoformat()
        ):
            raise ValueError("CHECKER_EXECUTOR_SIGNED_RECEIPT_BINDING_INVALID")
        return receipt
