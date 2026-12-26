"""Task-relative four-meta-class / 24-type structure-information registry.

The four information axes are orthogonal to the structural-type hierarchy and to
the static/dynamic × temporal/non-temporal classification. A classification
must explicitly account for all four axes and all five structural-information
elements; an element may be required, optional, irrelevant, unknown or conflicted.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .eag_ps import digest


class StructureInformationMetaClass(str, Enum):
    RANK = "RANK_DIMENSION"
    LOGIC_LEVEL = "LOGIC_LEVEL_DIMENSION"
    TEMPORAL_DYNAMIC = "TEMPORAL_DYNAMIC_DIMENSION"
    COMPUTATION_ADAPTATION = "COMPUTATION_ADAPTATION_DIMENSION"


class StructureInformationType(str, Enum):
    SAME_RANK = "SI-01"
    INDEPENDENT_RANK = "SI-02"
    ONTOLOGICAL_LOGICAL_STRUCTURE = "SI-03"
    APPLICATION_ADAPTATION_ANCHORED = "SI-04"
    SAME_RANK_ABSTRACT = "SI-05"
    LOCAL_MAPPING = "SI-06"
    SAME_RANK_LOCAL = "SI-07"
    NON_TEMPORARY_LOCAL_ONTOLOGY = "SI-08"
    TEMPORARY_LOCAL_ONTOLOGY = "SI-09"
    STATIC_STRUCTURE = "SI-10"
    DYNAMIC_SYSTEM = "SI-11"
    NON_TEMPORAL = "SI-12"
    TEMPORALLY_BOUND = "SI-13"
    STANDARD = "SI-14"
    EMBEDDED_LOCAL_LIMIT_SCALE = "SI-15"
    STABLY_LOCKED = "SI-16"
    NON_STABLY_LOCKED = "SI-17"
    PARADOX_CONFLICT = "SI-18"
    COMPOSITE_LOCKED = "SI-19"
    UNDECIDABLE_UNEXPRESSIBLE = "SI-20"
    COMPUTATIONALLY_SCARCE = "SI-21"
    FULLY_STABLE_TARGET_OUTPUT = "SI-22"
    CROSS_MODAL = "SI-23"
    MULTI_AGENT_COLLABORATIVE = "SI-24"


class StructureInformationAxisStatus(str, Enum):
    CLASSIFIED = "CLASSIFIED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"


class StructuralElement(str, Enum):
    BOUNDARY = "BOUNDARY"
    INTERNAL_RULES = "INTERNAL_RULES"
    INTRINSIC_PROPERTIES = "INTRINSIC_PROPERTIES"
    POSITION = "POSITION"
    FACTS_AND_SITUATIONS = "FACTS_AND_SITUATIONS"


class StructuralElementStatus(str, Enum):
    REQUIRED = "REQUIRED"
    OPTIONAL = "OPTIONAL"
    IRRELEVANT = "IRRELEVANT"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"


@dataclass(frozen=True)
class StructureInformationTypeDefinition:
    type: StructureInformationType
    meta_class: StructureInformationMetaClass
    name: str
    boundary: str
    source_page: str
    selection_rule_ref: str
    proof_obligation_refs: tuple[str, ...]
    exclusive_with: tuple[StructureInformationType, ...] = ()


_EXCLUSIVE = {
    StructureInformationType.SAME_RANK: (StructureInformationType.INDEPENDENT_RANK,),
    StructureInformationType.INDEPENDENT_RANK: (StructureInformationType.SAME_RANK,),
    StructureInformationType.NON_TEMPORARY_LOCAL_ONTOLOGY: (StructureInformationType.TEMPORARY_LOCAL_ONTOLOGY,),
    StructureInformationType.TEMPORARY_LOCAL_ONTOLOGY: (StructureInformationType.NON_TEMPORARY_LOCAL_ONTOLOGY,),
    StructureInformationType.STATIC_STRUCTURE: (StructureInformationType.DYNAMIC_SYSTEM,),
    StructureInformationType.DYNAMIC_SYSTEM: (StructureInformationType.STATIC_STRUCTURE,),
    StructureInformationType.NON_TEMPORAL: (StructureInformationType.TEMPORALLY_BOUND,),
    StructureInformationType.TEMPORALLY_BOUND: (StructureInformationType.NON_TEMPORAL,),
    StructureInformationType.STANDARD: (StructureInformationType.EMBEDDED_LOCAL_LIMIT_SCALE,),
    StructureInformationType.EMBEDDED_LOCAL_LIMIT_SCALE: (StructureInformationType.STANDARD,),
    StructureInformationType.STABLY_LOCKED: (StructureInformationType.NON_STABLY_LOCKED,),
    StructureInformationType.NON_STABLY_LOCKED: (StructureInformationType.STABLY_LOCKED,),
}


_NAMES = (
    ("同位阶结构信息", "处于同一逻辑层级、具备相同语义标尺的结构信息", "984-985", 0),
    ("独立位阶结构信息", "不随同位阶结构变化而改变的底层逻辑结构信息；当前独立位阶恒定标尺仍受自证证明边界约束", "984-985", 0),
    ("逻辑结构本体层结构信息", "构成逻辑规则本身的底层结构信息", "984-985", 1),
    ("应用适配锚定层结构信息", "绑定具体应用场景且不改变本体身份的应用适配信息", "985", 1),
    ("同位阶抽象结构信息", "去除具象属性并保留跨场景核心逻辑要件的抽象结构信息", "985", 1),
    ("局域映射结构信息", "抽象结构在特定局域范围内的应用映射子结构", "985", 1),
    ("同位阶局域结构信息", "无前置抽象本体时，限定逻辑或场景范围的局域结构", "985-986", 1),
    ("非暂时局域本体结构信息", "固定局域边界、在相应场景中长期有效的局域本体结构", "986", 1),
    ("暂时局域本体结构信息", "受认知或观测边界限制且必须可更新、可证伪、可失效的局域本体结构", "986", 1),
    ("静态结构信息", "核心要件组不随时序变化的结构信息", "986", 2),
    ("动态系统结构信息", "核心约束随环境变化而动态更新的系统结构信息", "986", 2),
    ("非时态结构信息", "逻辑有效性不与时间维度绑定的结构信息", "987", 2),
    ("时态绑定结构信息", "逻辑有效性与时间连续性或不可逆性绑定的结构信息", "987", 2),
    ("常规标准结构信息", "具备公共通用语义和标准化定义、无需额外内嵌局限标尺的结构信息", "987", 3),
    ("内嵌局限标尺结构信息", "将应用范围和局限标尺作为核心适配条件的结构信息", "987-988", 3),
    ("稳定锁定结构信息", "客观语义基底和逻辑边界可在当前精度下完整展开的结构信息", "988", 3),
    ("非稳定锁定结构信息", "仍需相关结构补充才能稳定同一性的结构信息", "988", 3),
    ("悖论冲突结构信息", "当前结构内含原生逻辑悖论或冲突的结构信息", "988", 3),
    ("复合锁定结构信息", "多个属性或多个子结构组合而成的结构信息", "988-989", 3),
    ("不可判定/表达结构信息", "因信息缺失、冲突或表达/能力边界而不可判定的结构信息", "989", 3),
    ("算力匮乏结构信息", "当前运算资源不足以完成所需结构运算的结构信息", "989", 3),
    ("全稳定锁定输出目标结构信息", "S_target 四项核心要件均达到稳定锁定的输出目标结构信息", "989", 3),
    ("跨模态结构信息", "多种模态共享同一核心语义基底的结构信息", "990", 3),
    ("多智能体协同结构信息", "多个智能体身份、权限、任务与协同规则组合的结构信息", "990", 3),
)


@dataclass(frozen=True)
class StructureInformationAxisAssessment:
    meta_class: StructureInformationMetaClass
    status: StructureInformationAxisStatus
    reason_code: str
    evidence_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class StructuralElementAssessment:
    element: StructuralElement
    status: StructuralElementStatus
    reason_code: str
    evidence_refs: tuple[str, ...] = ()


def _valid_ref(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 512 and not any(
        ch.isspace() or ord(ch) < 32 for ch in value
    )


def _valid_digest(value: object) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(
        ch in "0123456789abcdef" for ch in value
    )


def _canonical_refs(values: object) -> bool:
    return (
        isinstance(values, tuple)
        and all(_valid_ref(value) for value in values)
        and values == tuple(sorted(set(values)))
    )


class StructureInformationTaxonomyRegistry:
    VERSION = "LCSE-STRUCTURE-INFORMATION-TAXONOMY/1.1.0"

    def __init__(self):
        metas = tuple(StructureInformationMetaClass)
        items = []
        for index, (name, boundary, pages, meta_index) in enumerate(_NAMES, 1):
            type_ref = StructureInformationType(f"SI-{index:02d}")
            items.append(StructureInformationTypeDefinition(
                type_ref, metas[meta_index], name, boundary, f"SRC-001:{pages}",
                f"rule:lcse.structure-information.{type_ref.value.lower()}",
                (f"proof-obligation:structure-information:{type_ref.value.lower()}",),
                _EXCLUSIVE.get(type_ref, ()),
            ))
        self._items = tuple(items)
        self._by_type = {item.type: item for item in self._items}

    @property
    def definitions(self) -> tuple[StructureInformationTypeDefinition, ...]:
        return self._items

    def resolve(self, type_ref) -> StructureInformationTypeDefinition | None:
        return self._by_type.get(type_ref) if isinstance(type_ref, StructureInformationType) else None

    def types_for(self, meta_class: StructureInformationMetaClass) -> tuple[StructureInformationType, ...]:
        return tuple(item.type for item in self._items if item.meta_class is meta_class)

    def validate_type_combination(
        self,
        type_refs: tuple[StructureInformationType, ...],
        axis_assessments: tuple[StructureInformationAxisAssessment, ...],
    ) -> tuple[str, ...]:
        issues = []
        valid_types = tuple(
            item for item in type_refs if isinstance(item, StructureInformationType)
        ) if isinstance(type_refs, tuple) else ()
        by_axis = {
            item.meta_class: item for item in axis_assessments
            if isinstance(item, StructureInformationAxisAssessment)
            and isinstance(item.meta_class, StructureInformationMetaClass)
        } if isinstance(axis_assessments, tuple) else {}
        for type_ref in set(valid_types):
            definition = self.resolve(type_ref)
            if definition is None:
                issues.append("STRUCTURE_INFORMATION_TYPE_UNKNOWN")
                continue
            for other in definition.exclusive_with:
                if other in valid_types:
                    assessment = by_axis.get(definition.meta_class)
                    if assessment is None or assessment.status is not StructureInformationAxisStatus.CONFLICT:
                        issues.append("STRUCTURE_INFORMATION_MUTUALLY_EXCLUSIVE_TYPES_REQUIRE_CONFLICT")
        return tuple(sorted(set(issues)))

    @property
    def registry_digest(self) -> str:
        return digest({
            "version": self.VERSION,
            "items": [
                (item.type.value, item.meta_class.value, item.name, item.boundary,
                 item.source_page, item.selection_rule_ref, item.proof_obligation_refs,
                 tuple(x.value for x in item.exclusive_with))
                for item in self._items
            ],
        })


@dataclass(frozen=True)
class StructureInformationClassification:
    structure_ref: str
    task_ref: str
    scope_digest: str
    type_refs: tuple[StructureInformationType, ...]
    axis_assessments: tuple[StructureInformationAxisAssessment, ...]
    element_assessments: tuple[StructuralElementAssessment, ...]
    taxonomy_version: str = StructureInformationTaxonomyRegistry.VERSION

    def body(self) -> dict:
        return {
            "structure_ref": self.structure_ref,
            "task_ref": self.task_ref,
            "scope_digest": self.scope_digest,
            "type_refs": [x.value if isinstance(x, StructureInformationType) else str(x) for x in self.type_refs],
            "axis_assessments": [
                (x.meta_class.value, x.status.value, x.reason_code, list(x.evidence_refs))
                for x in self.axis_assessments
            ],
            "element_assessments": [
                (x.element.value, x.status.value, x.reason_code, list(x.evidence_refs))
                for x in self.element_assessments
            ],
            "taxonomy_version": self.taxonomy_version,
        }

    @property
    def classification_digest(self) -> str:
        return digest(self.body())

    def validate(self, registry: StructureInformationTaxonomyRegistry | None = None) -> tuple[str, ...]:
        registry = registry or StructureInformationTaxonomyRegistry()
        issues = []
        if not _valid_ref(self.structure_ref):
            issues.append("STRUCTURE_INFORMATION_STRUCTURE_REF_REQUIRED")
        if not _valid_ref(self.task_ref):
            issues.append("STRUCTURE_INFORMATION_TASK_REF_REQUIRED")
        if not _valid_digest(self.scope_digest):
            issues.append("STRUCTURE_INFORMATION_SCOPE_DIGEST_INVALID")

        if not isinstance(self.type_refs, tuple):
            issues.append("STRUCTURE_INFORMATION_TYPE_REFS_INVALID")
            type_refs = ()
        else:
            type_refs = self.type_refs
            valid_type_refs = tuple(x for x in type_refs if isinstance(x, StructureInformationType))
            if len(valid_type_refs) != len(type_refs) or any(registry.resolve(x) is None for x in valid_type_refs):
                issues.append("STRUCTURE_INFORMATION_TYPE_UNKNOWN")
            if len(set(valid_type_refs)) != len(valid_type_refs):
                issues.append("STRUCTURE_INFORMATION_TYPE_DUPLICATE")
            if tuple(sorted(valid_type_refs, key=lambda x: x.value)) != valid_type_refs:
                issues.append("STRUCTURE_INFORMATION_TYPE_REFS_NOT_CANONICAL")

        if not isinstance(self.axis_assessments, tuple):
            issues.append("STRUCTURE_INFORMATION_AXIS_ASSESSMENTS_INVALID")
            axes = ()
        else:
            axes = self.axis_assessments
            if any(not isinstance(x, StructureInformationAxisAssessment) for x in axes):
                issues.append("STRUCTURE_INFORMATION_AXIS_ASSESSMENT_INVALID")
            axis_refs = [
                x.meta_class for x in axes
                if isinstance(x, StructureInformationAxisAssessment)
                and isinstance(x.meta_class, StructureInformationMetaClass)
            ]
            if len(axis_refs) != len(set(axis_refs)):
                issues.append("STRUCTURE_INFORMATION_AXIS_DUPLICATE")
            if set(axis_refs) != set(StructureInformationMetaClass):
                issues.append("STRUCTURE_INFORMATION_ALL_FOUR_AXES_MUST_BE_ACCOUNTED_FOR")
            if tuple(axis_refs) != tuple(StructureInformationMetaClass):
                issues.append("STRUCTURE_INFORMATION_AXIS_ORDER_NOT_CANONICAL")
            for item in axes:
                if not isinstance(item, StructureInformationAxisAssessment):
                    continue
                if not isinstance(item.meta_class, StructureInformationMetaClass) or not isinstance(item.status, StructureInformationAxisStatus):
                    issues.append("STRUCTURE_INFORMATION_AXIS_STATUS_INVALID")
                if not _valid_ref(item.reason_code) or not _canonical_refs(item.evidence_refs):
                    issues.append("STRUCTURE_INFORMATION_AXIS_REASON_OR_EVIDENCE_INVALID")
                selected_for_axis = [
                    x for x in type_refs if registry.resolve(x) is not None
                    and registry.resolve(x).meta_class is item.meta_class
                ]
                if item.status is StructureInformationAxisStatus.CLASSIFIED and not selected_for_axis:
                    issues.append("STRUCTURE_INFORMATION_CLASSIFIED_AXIS_HAS_NO_TYPE")
                if item.status in {StructureInformationAxisStatus.NOT_APPLICABLE, StructureInformationAxisStatus.UNKNOWN} and selected_for_axis:
                    issues.append("STRUCTURE_INFORMATION_UNCLASSIFIED_AXIS_HAS_TYPES")

        if not isinstance(self.element_assessments, tuple):
            issues.append("STRUCTURE_INFORMATION_ELEMENT_ASSESSMENTS_INVALID")
            elements = ()
        else:
            elements = self.element_assessments
            element_refs = [
                x.element for x in elements
                if isinstance(x, StructuralElementAssessment) and isinstance(x.element, StructuralElement)
            ]
            if len(element_refs) != len(set(element_refs)):
                issues.append("STRUCTURE_INFORMATION_ELEMENT_DUPLICATE")
            if set(element_refs) != set(StructuralElement):
                issues.append("STRUCTURE_INFORMATION_ALL_FIVE_ELEMENTS_MUST_BE_ACCOUNTED_FOR")
            if tuple(element_refs) != tuple(StructuralElement):
                issues.append("STRUCTURE_INFORMATION_ELEMENT_ORDER_NOT_CANONICAL")
            for item in elements:
                if not isinstance(item, StructuralElementAssessment):
                    issues.append("STRUCTURE_INFORMATION_ELEMENT_ASSESSMENT_INVALID")
                    continue
                if not isinstance(item.element, StructuralElement) or not isinstance(item.status, StructuralElementStatus):
                    issues.append("STRUCTURE_INFORMATION_ELEMENT_STATUS_INVALID")
                if not _valid_ref(item.reason_code) or not _canonical_refs(item.evidence_refs):
                    issues.append("STRUCTURE_INFORMATION_ELEMENT_REASON_OR_EVIDENCE_INVALID")

        if self.taxonomy_version != registry.VERSION:
            issues.append("STRUCTURE_INFORMATION_TAXONOMY_VERSION_MISMATCH")
        if isinstance(self.type_refs, tuple) and isinstance(self.axis_assessments, tuple):
            issues.extend(registry.validate_type_combination(type_refs, axes))
        return tuple(sorted(set(issues)))
