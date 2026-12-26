"""Task-relative execution and verification of structure-information classifications."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from .eag_ps import digest
from .structure_information_taxonomy import (
    StructureInformationAxisStatus, StructureInformationClassification,
    StructureInformationMetaClass, StructureInformationTaxonomyRegistry,
    StructureInformationType, StructuralElement, StructuralElementStatus,
)


class StructureInformationEvaluationStatus(str, Enum):
    DETERMINATE = "DETERMINATE"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"
    INVALID = "INVALID"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


@dataclass(frozen=True)
class StructureInformationTaskContract:
    contract_ref: str
    task_ref: str
    structure_ref: str
    scope_id: str
    scope_digest: str
    required_axes: tuple[StructureInformationMetaClass, ...] = ()
    required_elements: tuple[StructuralElement, ...] = (StructuralElement.BOUNDARY,)
    required_type_refs: tuple[StructureInformationType, ...] = ()
    forbidden_type_refs: tuple[StructureInformationType, ...] = ()
    evidence_required: bool = True
    element_necessity_required: bool = True
    type_selection_required: bool = True
    proof_obligations_required: bool = True
    evidence_verifier_ref: str = "checker:structure-information-evidence:v1"
    element_necessity_verifier_ref: str = "checker:structure-information-element-necessity:v1"
    type_selection_verifier_ref: str = "checker:structure-information-selection:v1"
    proof_obligation_verifier_ref: str = "checker:structure-information-proof:v1"
    version: str = "LCSE-STRUCTURE-INFORMATION-TASK-CONTRACT/1.0.0"

    def body(self) -> dict[str, Any]:
        def values(items: Any) -> Any:
            if not isinstance(items, tuple):
                return repr(items)
            return tuple(item.value if isinstance(item, Enum) else repr(item) for item in items)
        return {
            "task_ref": self.task_ref, "structure_ref": self.structure_ref,
            "scope_id": self.scope_id, "scope_digest": self.scope_digest,
            "required_axes": values(self.required_axes),
            "required_elements": values(self.required_elements),
            "required_type_refs": values(self.required_type_refs),
            "forbidden_type_refs": values(self.forbidden_type_refs),
            "evidence_required": self.evidence_required,
            "element_necessity_required": self.element_necessity_required,
            "type_selection_required": self.type_selection_required,
            "proof_obligations_required": self.proof_obligations_required,
            "evidence_verifier_ref": self.evidence_verifier_ref,
            "element_necessity_verifier_ref": self.element_necessity_verifier_ref,
            "type_selection_verifier_ref": self.type_selection_verifier_ref,
            "proof_obligation_verifier_ref": self.proof_obligation_verifier_ref,
            "version": self.version,
        }

    @property
    def contract_digest(self) -> str:
        return digest(self.body())

    @classmethod
    def create(
        cls, *, task_ref: str, structure_ref: str, scope_id: str, scope_digest: str,
        required_axes: tuple[StructureInformationMetaClass, ...] = (),
        required_elements: tuple[StructuralElement, ...] = (StructuralElement.BOUNDARY,),
        required_type_refs: tuple[StructureInformationType, ...] = (),
        forbidden_type_refs: tuple[StructureInformationType, ...] = (),
        evidence_required: bool = True, element_necessity_required: bool = True,
        type_selection_required: bool = True, proof_obligations_required: bool = True,
        evidence_verifier_ref: str = "checker:structure-information-evidence:v1",
        element_necessity_verifier_ref: str = "checker:structure-information-element-necessity:v1",
        type_selection_verifier_ref: str = "checker:structure-information-selection:v1",
        proof_obligation_verifier_ref: str = "checker:structure-information-proof:v1",
    ) -> "StructureInformationTaskContract":
        axes = tuple(sorted(required_axes, key=lambda x: x.value))
        elements = tuple(sorted(required_elements, key=lambda x: x.value))
        required_types = tuple(sorted(required_type_refs, key=lambda x: x.value))
        forbidden_types = tuple(sorted(forbidden_type_refs, key=lambda x: x.value))
        refs = (
            evidence_verifier_ref if evidence_required else "",
            element_necessity_verifier_ref if element_necessity_required else "",
            type_selection_verifier_ref if type_selection_required else "",
            proof_obligation_verifier_ref if proof_obligations_required else "",
        )
        draft = cls(
            "pending", task_ref, structure_ref, scope_id, scope_digest,
            axes, elements, required_types, forbidden_types,
            evidence_required, element_necessity_required, type_selection_required,
            proof_obligations_required, *refs,
        )
        return cls(
            "structure-information-task-contract-sha256:" + draft.contract_digest,
            task_ref, structure_ref, scope_id, scope_digest,
            axes, elements, required_types, forbidden_types,
            evidence_required, element_necessity_required, type_selection_required,
            proof_obligations_required, *refs,
        )

    def validate(self, registry: StructureInformationTaxonomyRegistry) -> tuple[str, ...]:
        issues = []
        valid_ref = lambda value: isinstance(value, str) and bool(value.strip()) and not any(
            ch.isspace() or ord(ch) < 32 for ch in value
        )
        if not all(valid_ref(x) for x in (self.contract_ref, self.task_ref, self.structure_ref, self.scope_id)):
            issues.append("STRUCTURE_INFORMATION_TASK_BINDING_INVALID")
        if not isinstance(self.scope_digest, str) or len(self.scope_digest) != 64 or any(
            ch not in "0123456789abcdef" for ch in self.scope_digest
        ):
            issues.append("STRUCTURE_INFORMATION_TASK_SCOPE_DIGEST_INVALID")
        if self.contract_ref != "structure-information-task-contract-sha256:" + self.contract_digest:
            issues.append("STRUCTURE_INFORMATION_TASK_CONTRACT_DIGEST_MISMATCH")
        for name, values, enum_type in (
            ("AXES", self.required_axes, StructureInformationMetaClass),
            ("ELEMENTS", self.required_elements, StructuralElement),
            ("REQUIRED_TYPES", self.required_type_refs, StructureInformationType),
            ("FORBIDDEN_TYPES", self.forbidden_type_refs, StructureInformationType),
        ):
            if not isinstance(values, tuple) or any(not isinstance(x, enum_type) for x in values):
                issues.append("STRUCTURE_INFORMATION_REQUIRED_" + name + "_INVALID")
            elif values != tuple(sorted(set(values), key=lambda x: x.value)):
                issues.append("STRUCTURE_INFORMATION_REQUIRED_" + name + "_NOT_CANONICAL")
        if isinstance(self.required_elements, tuple) and StructuralElement.BOUNDARY not in self.required_elements:
            issues.append("STRUCTURE_INFORMATION_REQUIRED_BOUNDARY_MISSING")
        if isinstance(self.required_type_refs, tuple) and isinstance(self.forbidden_type_refs, tuple):
            if set(self.required_type_refs).intersection(self.forbidden_type_refs):
                issues.append("STRUCTURE_INFORMATION_REQUIRED_FORBIDDEN_TYPE_OVERLAP")
        if isinstance(self.required_type_refs, tuple) and isinstance(self.required_axes, tuple):
            for type_ref in self.required_type_refs:
                definition = registry.resolve(type_ref)
                if definition is None:
                    issues.append("STRUCTURE_INFORMATION_REQUIRED_TYPE_UNKNOWN")
                elif definition.meta_class not in self.required_axes:
                    issues.append("STRUCTURE_INFORMATION_REQUIRED_TYPE_AXIS_NOT_REQUIRED")
        for flag in (
            self.evidence_required, self.element_necessity_required,
            self.type_selection_required, self.proof_obligations_required,
        ):
            if not isinstance(flag, bool):
                issues.append("STRUCTURE_INFORMATION_TASK_POLICY_INVALID")
        for required, ref, code in (
            (self.evidence_required, self.evidence_verifier_ref, "EVIDENCE"),
            (self.element_necessity_required, self.element_necessity_verifier_ref, "ELEMENT_NECESSITY"),
            (self.type_selection_required, self.type_selection_verifier_ref, "TYPE_SELECTION"),
            (self.proof_obligations_required, self.proof_obligation_verifier_ref, "PROOF"),
        ):
            if required and not valid_ref(ref):
                issues.append("STRUCTURE_INFORMATION_" + code + "_VERIFIER_REF_REQUIRED")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class StructureInformationEvaluationResult:
    status: StructureInformationEvaluationStatus
    contract_digest: str
    classification_digest: str
    registry_digest: str
    verified_evidence_refs: tuple[str, ...] = ()
    verified_element_necessity_refs: tuple[str, ...] = ()
    verified_type_selection_refs: tuple[str, ...] = ()
    verified_proof_obligation_refs: tuple[str, ...] = ()
    unknown_refs: tuple[str, ...] = ()
    conflict_refs: tuple[str, ...] = ()
    invalid_refs: tuple[str, ...] = ()
    issues: tuple[str, ...] = ()

    @property
    def application_closed(self) -> bool:
        return self.status is not StructureInformationEvaluationStatus.INVALID

    @property
    def deterministic_closed(self) -> bool:
        return self.status is StructureInformationEvaluationStatus.DETERMINATE

    @property
    def result_digest(self) -> str:
        return digest({
            "status": self.status.value, "contract_digest": self.contract_digest,
            "classification_digest": self.classification_digest, "registry_digest": self.registry_digest,
            "verified_evidence_refs": self.verified_evidence_refs,
            "verified_element_necessity_refs": self.verified_element_necessity_refs,
            "verified_type_selection_refs": self.verified_type_selection_refs,
            "verified_proof_obligation_refs": self.verified_proof_obligation_refs,
            "unknown_refs": self.unknown_refs, "conflict_refs": self.conflict_refs,
            "invalid_refs": self.invalid_refs, "issues": self.issues,
        })


def _verdict(verifier: Any, reference: str, **context: Any) -> str:
    callback = verifier if callable(verifier) else getattr(verifier, "verify", None)
    if not callable(callback):
        return "UNKNOWN"
    try:
        value = callback(reference, **context)
    except Exception:
        return "UNKNOWN"
    if value is True:
        return "TRUE"
    if value is False:
        return "FALSE"
    return "CONFLICT" if value == "CONFLICT" else "UNKNOWN"


def evaluate_structure_information_task(
    contract: StructureInformationTaskContract,
    classification: StructureInformationClassification,
    *,
    evidence_verifier: Any = None,
    element_necessity_verifier: Any = None,
    type_selection_verifier: Any = None,
    proof_obligation_verifier: Any = None,
    registry: StructureInformationTaxonomyRegistry | None = None,
) -> StructureInformationEvaluationResult:
    registry = registry or StructureInformationTaxonomyRegistry()
    contract_issues = contract.validate(registry)
    classification_issues = classification.validate(registry)
    registry_digest = registry.registry_digest
    if contract_issues or classification_issues:
        return StructureInformationEvaluationResult(
            StructureInformationEvaluationStatus.INVALID, contract.contract_digest, "",
            registry_digest, invalid_refs=("task-contract" if contract_issues else "classification",),
            issues=tuple(sorted(set((*contract_issues, *classification_issues)))),
        )
    if (
        classification.task_ref != contract.task_ref
        or classification.structure_ref != contract.structure_ref
        or classification.scope_digest != contract.scope_digest
    ):
        return StructureInformationEvaluationResult(
            StructureInformationEvaluationStatus.OUT_OF_SCOPE, contract.contract_digest,
            classification.classification_digest, registry_digest,
            unknown_refs=("classification-task-structure-scope-binding",),
            issues=("STRUCTURE_INFORMATION_CLASSIFICATION_OUTSIDE_TASK_SCOPE",),
        )

    axes = {item.meta_class: item for item in classification.axis_assessments}
    elements = {item.element: item for item in classification.element_assessments}
    unknown: set[str] = set()
    conflicts: set[str] = set()
    invalid: set[str] = set()
    verified_evidence: set[str] = set()
    verified_necessity: set[str] = set()
    verified_selection: set[str] = set()
    verified_proofs: set[str] = set()

    def record(verdict: str, ref: str, bucket: str, verified: set[str]) -> None:
        if verdict == "TRUE":
            verified.add(ref)
        elif verdict == "FALSE":
            invalid.add(bucket + ref)
        elif verdict == "CONFLICT":
            conflicts.add(bucket + ref)
        else:
            unknown.add(bucket + ref)

    for meta in contract.required_axes:
        assessment = axes[meta]
        if assessment.status is StructureInformationAxisStatus.UNKNOWN:
            unknown.add("axis:" + meta.value)
        elif assessment.status is StructureInformationAxisStatus.CONFLICT:
            conflicts.add("axis:" + meta.value)
        elif assessment.status is StructureInformationAxisStatus.NOT_APPLICABLE:
            invalid.add("axis:" + meta.value)
        if contract.evidence_required:
            if not assessment.evidence_refs:
                unknown.add("evidence:axis:" + meta.value)
            for ref in assessment.evidence_refs:
                verdict = _verdict(
                    evidence_verifier, ref, task_ref=contract.task_ref,
                    structure_ref=contract.structure_ref, scope_id=contract.scope_id,
                    scope_digest=contract.scope_digest, axis=meta.value,
                    verifier_ref=contract.evidence_verifier_ref,
                )
                record(verdict, ref, "evidence:", verified_evidence)

    for element in contract.required_elements:
        assessment = elements[element]
        if assessment.status is StructuralElementStatus.UNKNOWN:
            unknown.add("element:" + element.value)
        elif assessment.status is StructuralElementStatus.CONFLICT:
            conflicts.add("element:" + element.value)
        elif assessment.status is not StructuralElementStatus.REQUIRED:
            invalid.add("element:" + element.value)
        if contract.evidence_required:
            if not assessment.evidence_refs:
                unknown.add("evidence:element:" + element.value)
            for ref in assessment.evidence_refs:
                verdict = _verdict(
                    evidence_verifier, ref, task_ref=contract.task_ref,
                    structure_ref=contract.structure_ref, scope_id=contract.scope_id,
                    scope_digest=contract.scope_digest, element=element.value,
                    verifier_ref=contract.evidence_verifier_ref,
                )
                record(verdict, ref, "evidence:", verified_evidence)
        if contract.element_necessity_required:
            necessity_ref = "element-necessity:" + element.value
            verdict = _verdict(
                element_necessity_verifier, necessity_ref,
                task_ref=contract.task_ref, structure_ref=contract.structure_ref,
                scope_id=contract.scope_id, scope_digest=contract.scope_digest,
                element=element.value, reason_code=assessment.reason_code,
                verifier_ref=contract.element_necessity_verifier_ref,
            )
            record(verdict, necessity_ref, "necessity:", verified_necessity)

    selected = set(classification.type_refs)
    for type_ref in contract.required_type_refs:
        if type_ref in selected:
            continue
        definition = registry.resolve(type_ref)
        axis = axes[definition.meta_class]
        if axis.status is StructureInformationAxisStatus.UNKNOWN:
            unknown.add("type:" + type_ref.value)
        elif axis.status is StructureInformationAxisStatus.CONFLICT:
            conflicts.add("type:" + type_ref.value)
        else:
            invalid.add("type:" + type_ref.value)
    for type_ref in contract.forbidden_type_refs:
        if type_ref in selected:
            invalid.add("forbidden-type:" + type_ref.value)

    relevant_axes = set(contract.required_axes)
    relevant_types = {
        item for item in classification.type_refs
        if registry.resolve(item) is not None and registry.resolve(item).meta_class in relevant_axes
    }.union(contract.required_type_refs)
    for type_ref in sorted(relevant_types, key=lambda item: item.value):
        definition = registry.resolve(type_ref)
        if contract.type_selection_required:
            verdict = _verdict(
                type_selection_verifier, definition.selection_rule_ref,
                task_ref=contract.task_ref, structure_ref=contract.structure_ref,
                scope_id=contract.scope_id, scope_digest=contract.scope_digest,
                type_ref=type_ref.value, applicability_boundary=definition.boundary,
                verifier_ref=contract.type_selection_verifier_ref,
            )
            record(verdict, definition.selection_rule_ref, "selection:", verified_selection)
        if contract.proof_obligations_required:
            for proof_ref in definition.proof_obligation_refs:
                verdict = _verdict(
                    proof_obligation_verifier, proof_ref, task_ref=contract.task_ref,
                    structure_ref=contract.structure_ref, scope_id=contract.scope_id,
                    scope_digest=contract.scope_digest, type_ref=type_ref.value,
                    verifier_ref=contract.proof_obligation_verifier_ref,
                )
                record(verdict, proof_ref, "proof:", verified_proofs)

    status = (
        StructureInformationEvaluationStatus.INVALID if invalid else
        StructureInformationEvaluationStatus.CONFLICT if conflicts else
        StructureInformationEvaluationStatus.UNKNOWN if unknown else
        StructureInformationEvaluationStatus.DETERMINATE
    )
    return StructureInformationEvaluationResult(
        status, contract.contract_digest, classification.classification_digest, registry_digest,
        tuple(sorted(verified_evidence)), tuple(sorted(verified_necessity)),
        tuple(sorted(verified_selection)), tuple(sorted(verified_proofs)),
        tuple(sorted(unknown)), tuple(sorted(conflicts)), tuple(sorted(invalid)), (),
    )


def verify_structure_information_task_evaluation(
    contract: StructureInformationTaskContract,
    classification: StructureInformationClassification,
    result: StructureInformationEvaluationResult,
    *,
    evidence_verifier: Any = None,
    element_necessity_verifier: Any = None,
    type_selection_verifier: Any = None,
    proof_obligation_verifier: Any = None,
    registry: StructureInformationTaxonomyRegistry | None = None,
) -> bool:
    expected = evaluate_structure_information_task(
        contract, classification, evidence_verifier=evidence_verifier,
        element_necessity_verifier=element_necessity_verifier,
        type_selection_verifier=type_selection_verifier,
        proof_obligation_verifier=proof_obligation_verifier, registry=registry,
    )
    return expected == result and expected.result_digest == result.result_digest
