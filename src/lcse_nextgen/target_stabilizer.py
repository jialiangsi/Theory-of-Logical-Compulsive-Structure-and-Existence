"""Task-bound four-element S_target stability assessment and SI-22 lock certificate."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from enum import Enum
from typing import Any, Callable, Mapping
import re

from .eag_ps import digest
from .model import TargetStructureContract
from .structure_information_taxonomy import StructureInformationType


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,255}$")
_VERDICTS = {"TRUE", "FALSE", "UNKNOWN", "CONFLICT"}


class TargetElement(str, Enum):
    INTENT = "S_INTENT"
    CONDITIONS = "S_COND"
    PATH = "S_PATH"
    RESULT = "S_RESULT"


class TargetElementStatus(str, Enum):
    STABLE = "STABLE"
    PARTIALLY_STABLE = "PARTIALLY_STABLE"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"
    INVALID = "INVALID"


class TargetStabilityStatus(str, Enum):
    STABLE = "STABLE"
    PARTIALLY_STABLE = "PARTIALLY_STABLE"
    AMBIGUOUS = "AMBIGUOUS"
    CONFLICTED = "CONFLICTED"
    INVALID = "INVALID"


def _refs(values: Any) -> bool:
    return (
        isinstance(values, tuple)
        and all(isinstance(value, str) and _REF.fullmatch(value) for value in values)
        and tuple(sorted(set(values))) == values
    )


def _verdict(value: Any) -> str:
    if value is True:
        return "TRUE"
    if value is False:
        return "FALSE"
    raw = getattr(value, "value", value)
    return raw if isinstance(raw, str) and raw in _VERDICTS else "UNKNOWN"


@dataclass(frozen=True)
class TargetElementAssessment:
    element: TargetElement
    status: TargetElementStatus
    candidate_value_digests: tuple[str, ...]
    source_refs: tuple[str, ...]
    evidence_refs: tuple[str, ...] = ()
    proof_refs: tuple[str, ...] = ()
    clarification_refs: tuple[str, ...] = ()
    reason_code: str = ""

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not isinstance(self.element, TargetElement):
            issues.append("TARGET_ELEMENT_ASSESSMENT_ELEMENT_INVALID")
        if not isinstance(self.status, TargetElementStatus):
            issues.append("TARGET_ELEMENT_ASSESSMENT_STATUS_INVALID")
        if not isinstance(self.candidate_value_digests, tuple) or any(
            not isinstance(value, str) or not _SHA256.fullmatch(value)
            for value in self.candidate_value_digests
        ) or tuple(sorted(set(self.candidate_value_digests))) != self.candidate_value_digests:
            issues.append("TARGET_ELEMENT_ASSESSMENT_CANDIDATE_DIGESTS_INVALID")
        for name, values in (
            ("SOURCE", self.source_refs), ("EVIDENCE", self.evidence_refs),
            ("PROOF", self.proof_refs), ("CLARIFICATION", self.clarification_refs),
        ):
            if not _refs(values):
                issues.append("TARGET_ELEMENT_ASSESSMENT_" + name + "_REFS_INVALID")
        if self.status is TargetElementStatus.STABLE:
            if len(self.candidate_value_digests) != 1 or not self.source_refs:
                issues.append("TARGET_ELEMENT_ASSESSMENT_STABLE_SUPPORT_INCOMPLETE")
        elif self.status is TargetElementStatus.PARTIALLY_STABLE:
            if not self.candidate_value_digests or not self.reason_code:
                issues.append("TARGET_ELEMENT_ASSESSMENT_PARTIAL_SUPPORT_INCOMPLETE")
        elif self.status is TargetElementStatus.UNKNOWN:
            if self.candidate_value_digests or not self.reason_code:
                issues.append("TARGET_ELEMENT_ASSESSMENT_UNKNOWN_SHAPE_INVALID")
        elif self.status is TargetElementStatus.CONFLICT:
            if len(self.candidate_value_digests) < 2 or not self.reason_code:
                issues.append("TARGET_ELEMENT_ASSESSMENT_CONFLICT_SHAPE_INVALID")
        elif self.status is TargetElementStatus.INVALID and not self.reason_code:
            issues.append("TARGET_ELEMENT_ASSESSMENT_INVALID_REASON_REQUIRED")
        return tuple(issues)


@dataclass(frozen=True)
class TargetStabilityRequest:
    target_contract: TargetStructureContract
    task_ref: str
    scope_digest: str
    semantic_version: str
    rule_version: str
    precision_ref: str
    evidence_snapshot_digest: str
    assessments: tuple[TargetElementAssessment, ...]

    @property
    def target_contract_digest(self) -> str:
        return digest(asdict(self.target_contract))

    def value_digest(self, element: TargetElement) -> str:
        contract = self.target_contract
        if element is TargetElement.INTENT:
            body = {"element": element.value, "value_ref": contract.intent_ref}
        elif element is TargetElement.CONDITIONS:
            body = {"element": element.value, "value_refs": contract.required_conditions}
        elif element is TargetElement.PATH:
            body = {"element": element.value, "value_ref": contract.method_path_ref}
        else:
            body = {
                "element": element.value,
                "result_contract_ref": contract.result_contract_ref or contract.completion_contract_ref,
                "completion_contract_ref": contract.completion_contract_ref,
            }
        return digest(body)

    def validate(self) -> tuple[str, ...]:
        issues = []
        contract = self.target_contract
        if not isinstance(contract, TargetStructureContract):
            return ("TARGET_STABILITY_TARGET_CONTRACT_INVALID",)
        for name, value in (
            ("TARGET", contract.target_ref), ("INTENT", contract.intent_ref),
            ("PATH", contract.method_path_ref), ("COMPLETION", contract.completion_contract_ref),
            ("SCOPE", contract.scope_id), ("TASK", self.task_ref),
            ("SEMANTIC_VERSION", self.semantic_version), ("RULE_VERSION", self.rule_version),
            ("PRECISION", self.precision_ref),
        ):
            if not isinstance(value, str) or not _REF.fullmatch(value):
                issues.append("TARGET_STABILITY_" + name + "_REF_INVALID")
        if (
            not isinstance(contract.required_conditions, tuple)
            or not contract.required_conditions
            or any(not isinstance(value, str) or not _REF.fullmatch(value)
                   for value in contract.required_conditions)
            or len(set(contract.required_conditions)) != len(contract.required_conditions)
        ):
            issues.append("TARGET_STABILITY_CONDITIONS_INVALID")
        if contract.result_contract_ref and not _REF.fullmatch(contract.result_contract_ref):
            issues.append("TARGET_STABILITY_RESULT_CONTRACT_REF_INVALID")
        if not isinstance(self.scope_digest, str) or not _SHA256.fullmatch(self.scope_digest):
            issues.append("TARGET_STABILITY_SCOPE_DIGEST_INVALID")
        if not isinstance(self.evidence_snapshot_digest, str) or not _SHA256.fullmatch(
            self.evidence_snapshot_digest
        ):
            issues.append("TARGET_STABILITY_EVIDENCE_SNAPSHOT_DIGEST_INVALID")
        if (
            not isinstance(self.assessments, tuple)
            or len(self.assessments) != len(TargetElement)
            or any(not isinstance(item, TargetElementAssessment) for item in self.assessments)
            or tuple(getattr(item, "element", None) for item in self.assessments) != tuple(TargetElement)
        ):
            issues.append("TARGET_STABILITY_ASSESSMENT_SET_INCOMPLETE_OR_NONCANONICAL")
        else:
            for item in self.assessments:
                issues.extend(item.validate())
                if item.status is TargetElementStatus.STABLE and item.candidate_value_digests != (
                    self.value_digest(item.element),
                ):
                    issues.append("TARGET_STABILITY_STABLE_VALUE_DIGEST_MISMATCH")
        return tuple(issues)


@dataclass(frozen=True)
class TargetElementResult:
    element: TargetElement
    status: TargetElementStatus
    expected_value_digest: str
    candidate_value_digests: tuple[str, ...]
    verified_source_refs: tuple[str, ...] = ()
    verified_evidence_refs: tuple[str, ...] = ()
    verified_proof_refs: tuple[str, ...] = ()
    unknown_refs: tuple[str, ...] = ()
    conflict_refs: tuple[str, ...] = ()
    invalid_refs: tuple[str, ...] = ()
    clarification_refs: tuple[str, ...] = ()
    reason_code: str = ""


@dataclass(frozen=True)
class TargetStabilityResult:
    status: TargetStabilityStatus
    target_ref: str
    target_contract_digest: str
    task_ref: str
    scope_id: str
    scope_digest: str
    semantic_version: str
    rule_version: str
    precision_ref: str
    evidence_snapshot_digest: str
    elements: tuple[TargetElementResult, ...]
    lock_statuses: tuple[tuple[str, str], ...]
    stable_lock_digest: str = ""
    output_type_ref: str = ""
    issues: tuple[str, ...] = ()

    @property
    def fully_stable(self) -> bool:
        return self.status is TargetStabilityStatus.STABLE and bool(self.stable_lock_digest)

    def body(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "target_ref": self.target_ref,
            "target_contract_digest": self.target_contract_digest,
            "task_ref": self.task_ref,
            "scope_id": self.scope_id,
            "scope_digest": self.scope_digest,
            "semantic_version": self.semantic_version,
            "rule_version": self.rule_version,
            "precision_ref": self.precision_ref,
            "evidence_snapshot_digest": self.evidence_snapshot_digest,
            "elements": [asdict(item) for item in self.elements],
            "lock_statuses": self.lock_statuses,
            "stable_lock_digest": self.stable_lock_digest,
            "output_type_ref": self.output_type_ref,
            "issues": self.issues,
        }

    @property
    def result_digest(self) -> str:
        return digest(self.body())


def _aggregate_status(elements: tuple[TargetElementResult, ...]) -> TargetStabilityStatus:
    statuses = tuple(item.status for item in elements)
    if any(status is TargetElementStatus.INVALID for status in statuses):
        return TargetStabilityStatus.INVALID
    if any(status is TargetElementStatus.CONFLICT for status in statuses):
        return TargetStabilityStatus.CONFLICTED
    if any(status is TargetElementStatus.PARTIALLY_STABLE for status in statuses):
        return TargetStabilityStatus.AMBIGUOUS
    if all(status is TargetElementStatus.STABLE for status in statuses) and len(statuses) == 4:
        return TargetStabilityStatus.STABLE
    return TargetStabilityStatus.PARTIALLY_STABLE


def _stable_lock_digest(
    request: TargetStabilityRequest, elements: tuple[TargetElementResult, ...],
) -> str:
    return digest({
        "target_contract_digest": request.target_contract_digest,
        "task_ref": request.task_ref,
        "scope_id": request.target_contract.scope_id,
        "scope_digest": request.scope_digest,
        "semantic_version": request.semantic_version,
        "rule_version": request.rule_version,
        "precision_ref": request.precision_ref,
        "evidence_snapshot_digest": request.evidence_snapshot_digest,
        "elements": [
            {
                "element": item.element.value,
                "expected_value_digest": item.expected_value_digest,
                "status": item.status.value,
                "verified_source_refs": item.verified_source_refs,
                "verified_evidence_refs": item.verified_evidence_refs,
                "verified_proof_refs": item.verified_proof_refs,
            }
            for item in elements
        ],
    })


def evaluate_target_stability(
    request: TargetStabilityRequest,
    *,
    source_verifier: Callable[..., Any] | None,
    evidence_verifier: Callable[..., Any] | None = None,
    proof_verifier: Callable[..., Any] | None = None,
) -> TargetStabilityResult:
    if not isinstance(request, TargetStabilityRequest):
        raise TypeError("TARGET_STABILITY_REQUEST_TYPE_INVALID")
    issues = request.validate()
    if issues:
        return TargetStabilityResult(
            TargetStabilityStatus.INVALID,
            getattr(getattr(request, "target_contract", None), "target_ref", ""),
            request.target_contract_digest if isinstance(request.target_contract, TargetStructureContract) else "",
            request.task_ref, getattr(getattr(request, "target_contract", None), "scope_id", ""),
            request.scope_digest, request.semantic_version, request.rule_version,
            request.precision_ref, request.evidence_snapshot_digest, (), (), issues=issues,
        )

    element_results = []
    for assessment in request.assessments:
        expected_digest = request.value_digest(assessment.element)
        verified = {"source": [], "evidence": [], "proof": []}
        unknown, conflicts, invalid = [], [], []
        groups = (
            ("source", assessment.source_refs, source_verifier),
            ("evidence", assessment.evidence_refs, evidence_verifier),
            ("proof", assessment.proof_refs, proof_verifier),
        )
        for role, refs, verifier in groups:
            for ref in refs:
                verdict = "UNKNOWN"
                if verifier is not None:
                    try:
                        verdict = _verdict(verifier(
                            ref,
                            task_ref=request.task_ref,
                            target_ref=request.target_contract.target_ref,
                            target_contract_digest=request.target_contract_digest,
                            scope_id=request.target_contract.scope_id,
                            scope_digest=request.scope_digest,
                            semantic_version=request.semantic_version,
                            rule_version=request.rule_version,
                            precision_ref=request.precision_ref,
                            evidence_snapshot_digest=request.evidence_snapshot_digest,
                            element=assessment.element.value,
                            element_value_digest=expected_digest,
                            role=role.upper(),
                        ))
                    except Exception:
                        verdict = "UNKNOWN"
                if verdict == "TRUE":
                    verified[role].append(ref)
                elif verdict == "FALSE":
                    invalid.append(ref)
                elif verdict == "CONFLICT":
                    conflicts.append(ref)
                else:
                    unknown.append(ref)

        status = assessment.status
        reason = assessment.reason_code
        if invalid:
            status, reason = TargetElementStatus.INVALID, "TARGET_ELEMENT_VERIFIER_REJECTED_REFERENCE"
        elif conflicts:
            status, reason = TargetElementStatus.CONFLICT, "TARGET_ELEMENT_VERIFIER_CONFLICT"
        elif status is TargetElementStatus.STABLE and unknown:
            status, reason = TargetElementStatus.UNKNOWN, "TARGET_ELEMENT_STABILITY_EVIDENCE_UNRESOLVED"
        elif status is TargetElementStatus.STABLE and not assessment.source_refs:
            status, reason = TargetElementStatus.INVALID, "TARGET_ELEMENT_STABLE_SOURCE_REQUIRED"

        element_results.append(TargetElementResult(
            assessment.element, status, expected_digest,
            assessment.candidate_value_digests,
            tuple(sorted(verified["source"])),
            tuple(sorted(verified["evidence"])),
            tuple(sorted(verified["proof"])),
            tuple(sorted(unknown)), tuple(sorted(conflicts)), tuple(sorted(invalid)),
            assessment.clarification_refs, reason,
        ))

    elements = tuple(element_results)
    status = _aggregate_status(elements)
    lock_statuses = tuple(
        (item.element.value, item.status.value) for item in elements
    ) + (("AGGREGATE", status.value),)
    stable_lock_digest = _stable_lock_digest(request, elements) if status is TargetStabilityStatus.STABLE else ""
    output_type_ref = (
        StructureInformationType.FULLY_STABLE_TARGET_OUTPUT.value
        if status is TargetStabilityStatus.STABLE else ""
    )
    return TargetStabilityResult(
        status, request.target_contract.target_ref, request.target_contract_digest,
        request.task_ref, request.target_contract.scope_id, request.scope_digest,
        request.semantic_version, request.rule_version, request.precision_ref,
        request.evidence_snapshot_digest, elements, lock_statuses,
        stable_lock_digest, output_type_ref,
    )


def verify_target_stability_result(
    request: TargetStabilityRequest,
    result: TargetStabilityResult,
    *,
    source_verifier: Callable[..., Any] | None = None,
    evidence_verifier: Callable[..., Any] | None = None,
    proof_verifier: Callable[..., Any] | None = None,
) -> tuple[str, ...]:
    issues = list(request.validate())
    if not isinstance(result, TargetStabilityResult):
        return tuple(issues + ["TARGET_STABILITY_RESULT_TYPE_INVALID"])
    if issues:
        return tuple(issues)
    if (
        result.target_ref != request.target_contract.target_ref
        or result.target_contract_digest != request.target_contract_digest
        or result.task_ref != request.task_ref
        or result.scope_id != request.target_contract.scope_id
        or result.scope_digest != request.scope_digest
        or result.semantic_version != request.semantic_version
        or result.rule_version != request.rule_version
        or result.precision_ref != request.precision_ref
        or result.evidence_snapshot_digest != request.evidence_snapshot_digest
        or tuple(item.element for item in result.elements) != tuple(TargetElement)
    ):
        issues.append("TARGET_STABILITY_RESULT_BINDING_MISMATCH")
    expected_status = _aggregate_status(result.elements)
    if result.status is not expected_status:
        issues.append("TARGET_STABILITY_RESULT_STATUS_MISMATCH")
    expected_locks = tuple(
        (item.element.value, item.status.value) for item in result.elements
    ) + (("AGGREGATE", result.status.value),)
    if result.lock_statuses != expected_locks:
        issues.append("TARGET_STABILITY_RESULT_LOCK_STATUS_MISMATCH")
    if result.status is TargetStabilityStatus.STABLE:
        if any(item.status is not TargetElementStatus.STABLE for item in result.elements):
            issues.append("TARGET_STABILITY_STABLE_RESULT_HAS_UNSTABLE_ELEMENT")
        if result.stable_lock_digest != _stable_lock_digest(request, result.elements):
            issues.append("TARGET_STABILITY_LOCK_DIGEST_MISMATCH")
        if result.output_type_ref != StructureInformationType.FULLY_STABLE_TARGET_OUTPUT.value:
            issues.append("TARGET_STABILITY_SI22_OUTPUT_TYPE_REQUIRED")
    elif result.stable_lock_digest or result.output_type_ref:
        issues.append("TARGET_STABILITY_NONSTABLE_RESULT_MUST_NOT_LOCK")
    if result.result_digest != digest(result.body()):
        issues.append("TARGET_STABILITY_RESULT_DIGEST_MISMATCH")

    # A self-consistent digest is not proof that verifier callbacks actually
    # accepted the claimed source/evidence/proof references. Replay every
    # verifier decision independently before accepting a full stability lock.
    if result.status is TargetStabilityStatus.STABLE:
        if source_verifier is None:
            issues.append("TARGET_STABILITY_INDEPENDENT_SOURCE_REPLAY_REQUIRED")
        else:
            replayed = evaluate_target_stability(
                request,
                source_verifier=source_verifier,
                evidence_verifier=evidence_verifier,
                proof_verifier=proof_verifier,
            )
            if replayed != result:
                issues.append("TARGET_STABILITY_VERIFIER_REPLAY_MISMATCH")
    return tuple(sorted(set(issues)))


def apply_target_stability_lock(
    request: TargetStabilityRequest,
    result: TargetStabilityResult,
    *,
    source_verifier: Callable[..., Any] | None = None,
    evidence_verifier: Callable[..., Any] | None = None,
    proof_verifier: Callable[..., Any] | None = None,
) -> TargetStructureContract:
    issues = verify_target_stability_result(
        request, result, source_verifier=source_verifier,
        evidence_verifier=evidence_verifier, proof_verifier=proof_verifier,
    )
    if issues:
        raise ValueError("TARGET_STABILITY_CERTIFICATE_INVALID:" + "|".join(issues))
    if not result.fully_stable:
        raise ValueError("TARGET_STABILITY_FULL_LOCK_NOT_GRANTED")
    return replace(
        request.target_contract,
        lock_statuses={
            **dict(request.target_contract.lock_statuses),
            **{element.value: "STABLE" for element in TargetElement},
            "AGGREGATE": "STABLE",
            "CERTIFICATE_DIGEST": result.stable_lock_digest,
        },
    )
