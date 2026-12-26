"""Source-grounded structural type and orthogonal-axis registry.

This is distinct from the 24-way structure-*information* taxonomy. It models
which ontological/application-layer structural kind is being reduced and binds
that choice to the independent static/dynamic × temporal/non-temporal axes.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from .eag_ps import digest
from .locality import StructureDynamics, TemporalBinding


class StructuralType(str, Enum):
    INDEPENDENT_RANK_CONSTANT = "ST-01"
    SAME_RANK_ABSTRACT = "ST-02"
    LOCAL_MAPPING = "ST-03"
    SAME_RANK_LOCAL = "ST-04"
    NON_TEMPORARY_LOCAL_ONTOLOGY = "ST-05"
    TEMPORARY_LOCAL_ONTOLOGY = "ST-06"


class StructuralOntologyLayer(str, Enum):
    ONTOLOGICAL = "ONTOLOGICAL"
    APPLICATION_ADAPTATION = "APPLICATION_ADAPTATION"
    RESERVED = "RESERVED"


@dataclass(frozen=True)
class StructureOrthogonalClassification:
    static_dynamic: StructureDynamics
    temporal_binding: TemporalBinding

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not isinstance(self.static_dynamic, StructureDynamics):
            issues.append("STRUCTURE_STATIC_DYNAMIC_AXIS_INVALID")
        if not isinstance(self.temporal_binding, TemporalBinding):
            issues.append("STRUCTURE_TEMPORAL_BINDING_AXIS_INVALID")
        return tuple(sorted(issues))

    @property
    def combination(self) -> str:
        if self.validate():
            raise ValueError("STRUCTURE_ORTHOGONAL_CLASSIFICATION_INVALID")
        return f"{self.static_dynamic.value}+{self.temporal_binding.value}"


@dataclass(frozen=True)
class StructuralTypeDefinition:
    type: StructuralType
    layer: StructuralOntologyLayer
    name: str
    definition: str
    parent_type: StructuralType | None
    assignable: bool
    operational: bool
    related_information_type_id: str
    source_page: str
    selection_rule_ref: str = ""
    proof_obligation_refs: tuple[str, ...] = ()
    applicability_boundary_ref: str = ""

    def __post_init__(self) -> None:
        slug = self.type.value.lower()
        if not self.selection_rule_ref:
            object.__setattr__(self, "selection_rule_ref", "rule:lcse.structural-type." + slug)
        if not self.applicability_boundary_ref:
            object.__setattr__(self, "applicability_boundary_ref", "boundary:lcse.structural-type." + slug)
        if self.assignable and self.operational and not self.proof_obligation_refs:
            object.__setattr__(
                self, "proof_obligation_refs",
                ("proof-obligation:lcse.structural-type." + slug,),
            )


_DEFINITIONS = (
    StructuralTypeDefinition(
        StructuralType.INDEPENDENT_RANK_CONSTANT, StructuralOntologyLayer.RESERVED,
        "独立位阶恒定结构", "自足成立、具有独立位阶恒定标尺的结构类型；当前仅保留逻辑占位，未完成结构性自证前不得参与常规判定。",
        None, False, False, "SI-02", "SRC-001:645-647,679-681",
    ),
    StructuralTypeDefinition(
        StructuralType.SAME_RANK_ABSTRACT, StructuralOntologyLayer.ONTOLOGICAL,
        "同位阶抽象结构", "具有跨场景有限自洽性的抽象逻辑结构本体；其应用场景由下位应用适配结构映射。",
        None, True, True, "SI-05", "SRC-001:645,679-680",
    ),
    StructuralTypeDefinition(
        StructuralType.LOCAL_MAPPING, StructuralOntologyLayer.APPLICATION_ADAPTATION,
        "局域映射结构", "同位阶抽象结构在具体应用场景中的局域适配映射；不得反向改写或僭越其抽象本体身份。",
        StructuralType.SAME_RANK_ABSTRACT, True, True, "SI-06", "SRC-001:645,680",
    ),
    StructuralTypeDefinition(
        StructuralType.SAME_RANK_LOCAL, StructuralOntologyLayer.ONTOLOGICAL,
        "同位阶局域结构", "在不存在前置抽象结构本体层时，以锚定场景、目的和语义边界形成的局域结构本体类别。",
        None, False, False, "SI-07", "SRC-001:645-646",
    ),
    StructuralTypeDefinition(
        StructuralType.NON_TEMPORARY_LOCAL_ONTOLOGY, StructuralOntologyLayer.ONTOLOGICAL,
        "非暂时局域本体结构", "局域边界可在相应场景中完整收敛、长期有效的局域本体结构。",
        StructuralType.SAME_RANK_LOCAL, True, True, "SI-08", "SRC-001:646,986",
    ),
    StructuralTypeDefinition(
        StructuralType.TEMPORARY_LOCAL_ONTOLOGY, StructuralOntologyLayer.ONTOLOGICAL,
        "暂时性局域本体结构", "受当前认知或观测边界限制、尚不能完全收敛的局域本体结构；必须绑定可更新条件、可证伪条件和失效边界。",
        StructuralType.SAME_RANK_LOCAL, True, True, "SI-09", "SRC-001:646,986",
    ),
)


def _valid_ref(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 512 and not any(
        ch.isspace() or ord(ch) < 32 for ch in value
    )


def _valid_digest(value: object) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(
        ch in "0123456789abcdef" for ch in value
    )


@dataclass(frozen=True)
class StructuralTypeAssignment:
    structure_ref: str
    task_ref: str
    scope_digest: str
    type_ref: StructuralType
    orthogonal_classification: StructureOrthogonalClassification
    rank_ref: str
    semantic_version: str
    precision_ref: str
    identity_proof_ref: str
    layer: StructuralOntologyLayer
    application_anchor_ref: str = ""
    parent_structure_ref: str = ""
    expires_at: str = ""
    information_classification_digest: str = ""
    parent_assignment_digest: str = ""
    objective_observation_limit_ref: str = ""
    maximum_converged_boundary_ref: str = ""
    update_policy_ref: str = ""
    selection_rule_verifier_ref: str = "checker:structural-type-selection:v1"
    proof_obligation_verifier_ref: str = "checker:structural-type-proof:v1"
    falsification_condition_refs: tuple[str, ...] = ()

    def body(self) -> dict:
        return {
            "structure_ref": self.structure_ref,
            "task_ref": self.task_ref,
            "scope_digest": self.scope_digest,
            "type_ref": self.type_ref.value if isinstance(self.type_ref, StructuralType) else str(self.type_ref),
            "orthogonal_classification": self.orthogonal_classification.combination
            if isinstance(self.orthogonal_classification, StructureOrthogonalClassification)
            and not self.orthogonal_classification.validate() else "INVALID",
            "rank_ref": self.rank_ref,
            "semantic_version": self.semantic_version,
            "precision_ref": self.precision_ref,
            "identity_proof_ref": self.identity_proof_ref,
            "layer": self.layer.value if isinstance(self.layer, StructuralOntologyLayer) else str(self.layer),
            "application_anchor_ref": self.application_anchor_ref,
            "parent_structure_ref": self.parent_structure_ref,
            "expires_at": self.expires_at,
            "information_classification_digest": self.information_classification_digest,
            "parent_assignment_digest": self.parent_assignment_digest,
            "objective_observation_limit_ref": self.objective_observation_limit_ref,
            "maximum_converged_boundary_ref": self.maximum_converged_boundary_ref,
            "update_policy_ref": self.update_policy_ref,
            "selection_rule_verifier_ref": self.selection_rule_verifier_ref,
            "proof_obligation_verifier_ref": self.proof_obligation_verifier_ref,
            "falsification_condition_refs": list(self.falsification_condition_refs)
            if isinstance(self.falsification_condition_refs, tuple) else [],
        }

    @property
    def assignment_digest(self) -> str:
        return digest(self.body())

    def validate(self, registry: "StructuralTypeRegistry | None" = None) -> tuple[str, ...]:
        registry = registry or StructuralTypeRegistry()
        issues = []
        definition = registry.resolve(self.type_ref)
        for field_name, value in (
            ("structure", self.structure_ref), ("task", self.task_ref),
            ("rank", self.rank_ref), ("semantic_version", self.semantic_version),
            ("precision", self.precision_ref), ("identity_proof", self.identity_proof_ref),
        ):
            if not _valid_ref(value):
                issues.append(f"STRUCTURAL_TYPE_{field_name.upper()}_REF_REQUIRED")
        if not _valid_digest(self.scope_digest):
            issues.append("STRUCTURAL_TYPE_SCOPE_DIGEST_INVALID")
        if definition is None:
            issues.append("STRUCTURAL_TYPE_UNKNOWN")
            return tuple(sorted(set(issues)))
        if not isinstance(self.orthogonal_classification, StructureOrthogonalClassification):
            issues.append("STRUCTURAL_TYPE_ORTHOGONAL_CLASSIFICATION_REQUIRED")
        else:
            issues.extend(self.orthogonal_classification.validate())
        if self.layer is not definition.layer:
            issues.append("STRUCTURAL_TYPE_LAYER_MISMATCH")
        if self.information_classification_digest and not _valid_digest(self.information_classification_digest):
            issues.append("STRUCTURAL_TYPE_INFORMATION_CLASSIFICATION_DIGEST_INVALID")
        if self.parent_assignment_digest and not _valid_digest(self.parent_assignment_digest):
            issues.append("STRUCTURAL_TYPE_PARENT_ASSIGNMENT_DIGEST_INVALID")
        if not _valid_ref(self.selection_rule_verifier_ref) or not _valid_ref(self.proof_obligation_verifier_ref):
            issues.append("STRUCTURAL_TYPE_VERIFIER_REFERENCE_INVALID")
        if not definition.assignable:
            issues.append("STRUCTURAL_TYPE_CATEGORY_NOT_ASSIGNABLE")
        if not definition.operational:
            issues.append("STRUCTURAL_TYPE_RESERVED_NON_OPERATIONAL")
        if definition.type is StructuralType.LOCAL_MAPPING:
            if not _valid_ref(self.parent_structure_ref):
                issues.append("STRUCTURAL_TYPE_LOCAL_MAPPING_PARENT_REQUIRED")
            if not _valid_digest(self.parent_assignment_digest):
                issues.append("STRUCTURAL_TYPE_LOCAL_MAPPING_PARENT_ASSIGNMENT_DIGEST_REQUIRED")
            if not _valid_ref(self.application_anchor_ref):
                issues.append("STRUCTURAL_TYPE_LOCAL_MAPPING_APPLICATION_ANCHOR_REQUIRED")
        elif self.parent_structure_ref or self.parent_assignment_digest:
            issues.append("STRUCTURAL_TYPE_UNEXPECTED_PARENT")
        if definition.type in {
            StructuralType.LOCAL_MAPPING,
            StructuralType.NON_TEMPORARY_LOCAL_ONTOLOGY,
            StructuralType.TEMPORARY_LOCAL_ONTOLOGY,
        } and not _valid_ref(self.application_anchor_ref):
            issues.append("STRUCTURAL_TYPE_LOCAL_APPLICATION_ANCHOR_REQUIRED")
        if definition.type is StructuralType.TEMPORARY_LOCAL_ONTOLOGY:
            if not isinstance(self.falsification_condition_refs, tuple) or not self.falsification_condition_refs or any(
                not _valid_ref(x) for x in self.falsification_condition_refs
            ):
                issues.append("STRUCTURAL_TYPE_TEMPORARY_FALSIFICATION_CONDITIONS_REQUIRED")
            for field_name, value in (
                ("OBJECTIVE_OBSERVATION_LIMIT", self.objective_observation_limit_ref),
                ("MAXIMUM_CONVERGED_BOUNDARY", self.maximum_converged_boundary_ref),
                ("UPDATE_POLICY", self.update_policy_ref),
            ):
                if not _valid_ref(value):
                    issues.append("STRUCTURAL_TYPE_TEMPORARY_" + field_name + "_REQUIRED")
            try:
                expiry = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
                if expiry.tzinfo is None:
                    issues.append("STRUCTURAL_TYPE_TEMPORARY_EXPIRY_MUST_BE_AWARE")
            except (AttributeError, TypeError, ValueError):
                issues.append("STRUCTURAL_TYPE_TEMPORARY_EXPIRY_REQUIRED")
        elif (
            self.expires_at or self.falsification_condition_refs
            or self.objective_observation_limit_ref or self.maximum_converged_boundary_ref
            or self.update_policy_ref
        ):
            issues.append("STRUCTURAL_TYPE_UNEXPECTED_TEMPORARY_BOUNDARY")
        if definition.type is StructuralType.SAME_RANK_ABSTRACT and self.application_anchor_ref:
            issues.append("STRUCTURAL_TYPE_ABSTRACT_MUST_NOT_BE_APPLICATION_MAPPING")
        return tuple(sorted(set(issues)))


class StructuralTypeRegistry:
    VERSION = "LCSE-STRUCTURAL-TYPE-REGISTRY/1.0.0"

    def __init__(self):
        self._items = _DEFINITIONS
        self._by_type = {item.type: item for item in self._items}

    @property
    def definitions(self) -> tuple[StructuralTypeDefinition, ...]:
        return self._items

    def resolve(self, type_ref: StructuralType) -> StructuralTypeDefinition | None:
        return self._by_type.get(type_ref) if isinstance(type_ref, StructuralType) else None

    def children_of(self, type_ref: StructuralType) -> tuple[StructuralType, ...]:
        return tuple(item.type for item in self._items if item.parent_type is type_ref)

    @property
    def registry_digest(self) -> str:
        return digest({
            "version": self.VERSION,
            "items": [
                (item.type.value, item.layer.value, item.name, item.definition,
                 item.parent_type.value if item.parent_type else None,
                 item.assignable, item.operational, item.related_information_type_id,
                 item.source_page, item.selection_rule_ref, item.proof_obligation_refs,
                 item.applicability_boundary_ref)
                for item in self._items
            ],
        })

    def validate_assignment(self, assignment: StructuralTypeAssignment) -> tuple[str, ...]:
        if not isinstance(assignment, StructuralTypeAssignment):
            return ("STRUCTURAL_TYPE_ASSIGNMENT_INVALID",)
        return assignment.validate(self)


    def validate_assignment_contextual(
        self,
        assignment: StructuralTypeAssignment,
        information_classification: Any,
        *,
        identity_proof_verifier: Any,
        selection_rule_verifier: Any = None,
        proof_obligation_verifier: Any = None,
        parent_assignment: StructuralTypeAssignment | None = None,
        parent_classification: Any = None,
        now: datetime | None = None,
    ) -> tuple[str, ...]:
        """Validate a type assignment against its task-local SI classification and identity proofs."""
        from .structure_information_taxonomy import (
            StructureInformationClassification, StructureInformationType,
        )

        issues = list(self.validate_assignment(assignment))
        if not isinstance(information_classification, StructureInformationClassification):
            issues.append("STRUCTURAL_TYPE_INFORMATION_CLASSIFICATION_REQUIRED")
        else:
            issues.extend(information_classification.validate())
            if information_classification.structure_ref != assignment.structure_ref:
                issues.append("STRUCTURAL_TYPE_INFORMATION_STRUCTURE_BINDING_MISMATCH")
            if information_classification.task_ref != assignment.task_ref:
                issues.append("STRUCTURAL_TYPE_INFORMATION_TASK_BINDING_MISMATCH")
            if information_classification.scope_digest != assignment.scope_digest:
                issues.append("STRUCTURAL_TYPE_INFORMATION_SCOPE_BINDING_MISMATCH")
            if assignment.information_classification_digest != information_classification.classification_digest:
                issues.append("STRUCTURAL_TYPE_INFORMATION_CLASSIFICATION_DIGEST_MISMATCH")
            definition = self.resolve(assignment.type_ref)
            if definition is not None and definition.related_information_type_id:
                required_info_type = StructureInformationType(definition.related_information_type_id)
                if required_info_type not in information_classification.type_refs:
                    issues.append("STRUCTURAL_TYPE_RELATED_INFORMATION_TYPE_REQUIRED")

        def verify_identity(candidate: StructuralTypeAssignment) -> bool:
            callback = identity_proof_verifier if callable(identity_proof_verifier) else getattr(
                identity_proof_verifier, "verify", None,
            )
            if not callable(callback):
                return False
            try:
                return callback(
                    candidate.identity_proof_ref, candidate.structure_ref,
                    candidate.task_ref, candidate.scope_digest,
                ) is True
            except Exception:
                return False

        if not verify_identity(assignment):
            issues.append("STRUCTURAL_TYPE_IDENTITY_PROOF_NOT_VERIFIED")

        def verify_semantics(candidate: StructuralTypeAssignment) -> None:
            candidate_definition = self.resolve(candidate.type_ref)
            if candidate_definition is None:
                return
            selection_callback = selection_rule_verifier if callable(selection_rule_verifier) else getattr(
                selection_rule_verifier, "verify", None,
            )
            if not callable(selection_callback):
                issues.append("STRUCTURAL_TYPE_SELECTION_RULE_NOT_VERIFIED")
            else:
                try:
                    selection_ok = selection_callback(
                        candidate_definition.selection_rule_ref,
                        task_ref=candidate.task_ref, structure_ref=candidate.structure_ref,
                        scope_digest=candidate.scope_digest, type_ref=candidate.type_ref.value,
                        verifier_ref=candidate.selection_rule_verifier_ref,
                    ) is True
                except Exception:
                    selection_ok = False
                if not selection_ok:
                    issues.append("STRUCTURAL_TYPE_SELECTION_RULE_NOT_VERIFIED")
            proof_callback = proof_obligation_verifier if callable(proof_obligation_verifier) else getattr(
                proof_obligation_verifier, "verify", None,
            )
            for proof_ref in candidate_definition.proof_obligation_refs:
                if not callable(proof_callback):
                    issues.append("STRUCTURAL_TYPE_PROOF_OBLIGATION_NOT_VERIFIED")
                    continue
                try:
                    proof_ok = proof_callback(
                        proof_ref, task_ref=candidate.task_ref, structure_ref=candidate.structure_ref,
                        scope_digest=candidate.scope_digest, type_ref=candidate.type_ref.value,
                        verifier_ref=candidate.proof_obligation_verifier_ref,
                    ) is True
                except Exception:
                    proof_ok = False
                if not proof_ok:
                    issues.append("STRUCTURAL_TYPE_PROOF_OBLIGATION_NOT_VERIFIED")

        verify_semantics(assignment)
        definition = self.resolve(assignment.type_ref)
        if assignment.type_ref is StructuralType.LOCAL_MAPPING:
            if parent_assignment is None:
                issues.append("STRUCTURAL_TYPE_PARENT_ASSIGNMENT_REQUIRED")
            else:
                if parent_assignment.type_ref is not definition.parent_type:
                    issues.append("STRUCTURAL_TYPE_PARENT_ASSIGNMENT_TYPE_MISMATCH")
                if parent_assignment.structure_ref != assignment.parent_structure_ref:
                    issues.append("STRUCTURAL_TYPE_PARENT_ASSIGNMENT_REF_MISMATCH")
                if parent_assignment.assignment_digest != assignment.parent_assignment_digest:
                    issues.append("STRUCTURAL_TYPE_PARENT_ASSIGNMENT_DIGEST_MISMATCH")
                if parent_assignment.task_ref != assignment.task_ref:
                    issues.append("STRUCTURAL_TYPE_PARENT_TASK_BINDING_MISMATCH")
                issues.extend(parent_assignment.validate(self))
                if not verify_identity(parent_assignment):
                    issues.append("STRUCTURAL_TYPE_PARENT_IDENTITY_PROOF_NOT_VERIFIED")
                verify_semantics(parent_assignment)
                if not isinstance(parent_classification, StructureInformationClassification):
                    issues.append("STRUCTURAL_TYPE_PARENT_INFORMATION_CLASSIFICATION_REQUIRED")
                else:
                    issues.extend(parent_classification.validate())
                    if parent_classification.structure_ref != parent_assignment.structure_ref:
                        issues.append("STRUCTURAL_TYPE_PARENT_INFORMATION_STRUCTURE_MISMATCH")
                    if parent_classification.task_ref != parent_assignment.task_ref:
                        issues.append("STRUCTURAL_TYPE_PARENT_INFORMATION_TASK_MISMATCH")
                    if parent_classification.scope_digest != parent_assignment.scope_digest:
                        issues.append("STRUCTURAL_TYPE_PARENT_INFORMATION_SCOPE_MISMATCH")
                    if parent_assignment.information_classification_digest != parent_classification.classification_digest:
                        issues.append("STRUCTURAL_TYPE_PARENT_INFORMATION_DIGEST_MISMATCH")
                    parent_definition = self.resolve(parent_assignment.type_ref)
                    if parent_definition is not None and parent_definition.related_information_type_id:
                        parent_info_type = StructureInformationType(parent_definition.related_information_type_id)
                        if parent_info_type not in parent_classification.type_refs:
                            issues.append("STRUCTURAL_TYPE_PARENT_RELATED_INFORMATION_TYPE_REQUIRED")
        elif parent_assignment is not None or parent_classification is not None:
            issues.append("STRUCTURAL_TYPE_PARENT_ASSIGNMENT_NOT_ALLOWED")

        if assignment.type_ref is StructuralType.TEMPORARY_LOCAL_ONTOLOGY:
            instant = now or datetime.now(timezone.utc)
            try:
                expiry = datetime.fromisoformat(assignment.expires_at.replace("Z", "+00:00"))
                if expiry.tzinfo is None or expiry <= instant:
                    issues.append("STRUCTURAL_TYPE_TEMPORARY_ASSIGNMENT_EXPIRED_OR_TIME_INVALID")
            except (TypeError, ValueError):
                issues.append("STRUCTURAL_TYPE_TEMPORARY_EXPIRY_INVALID")
        return tuple(sorted(set(issues)))
