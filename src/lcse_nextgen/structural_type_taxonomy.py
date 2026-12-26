"""Source-grounded structural type and orthogonal-axis registry.

This is distinct from the 24-way structure-*information* taxonomy. It models
which ontological/application-layer structural kind is being reduced and binds
that choice to the independent static/dynamic × temporal/non-temporal axes.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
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
        if not definition.assignable:
            issues.append("STRUCTURAL_TYPE_CATEGORY_NOT_ASSIGNABLE")
        if not definition.operational:
            issues.append("STRUCTURAL_TYPE_RESERVED_NON_OPERATIONAL")
        if definition.type is StructuralType.LOCAL_MAPPING:
            if not _valid_ref(self.parent_structure_ref):
                issues.append("STRUCTURAL_TYPE_LOCAL_MAPPING_PARENT_REQUIRED")
            if not _valid_ref(self.application_anchor_ref):
                issues.append("STRUCTURAL_TYPE_LOCAL_MAPPING_APPLICATION_ANCHOR_REQUIRED")
        elif self.parent_structure_ref:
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
            try:
                expiry = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
                if expiry.tzinfo is None:
                    issues.append("STRUCTURAL_TYPE_TEMPORARY_EXPIRY_MUST_BE_AWARE")
            except (AttributeError, TypeError, ValueError):
                issues.append("STRUCTURAL_TYPE_TEMPORARY_EXPIRY_REQUIRED")
        elif self.expires_at or self.falsification_condition_refs:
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
                 item.source_page)
                for item in self._items
            ],
        })

    def validate_assignment(self, assignment: StructuralTypeAssignment) -> tuple[str, ...]:
        if not isinstance(assignment, StructuralTypeAssignment):
            return ("STRUCTURAL_TYPE_ASSIGNMENT_INVALID",)
        return assignment.validate(self)
