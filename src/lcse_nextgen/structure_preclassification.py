"""Task-local five-axis structural preclassification and seven-step reduction planning.

This module selects the already-existing reduction workflow and specialized branches.
It does not reimplement the seven reduction steps.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from .eag_ps import digest
from .structure_information_taxonomy import (
    StructureInformationAxisStatus, StructureInformationClassification,
    StructureInformationMetaClass, StructureInformationTaxonomyRegistry,
    StructureInformationType,
)


class PreclassificationDimension(str, Enum):
    CATEGORY_LOGIC = "CATEGORY_LOGIC"
    IDENTITY_DYNAMICS = "IDENTITY_DYNAMICS"
    TEMPORAL_BINDING = "TEMPORAL_BINDING"
    CRITERION_MODE = "CRITERION_MODE"
    ECOLOGICAL_MODE = "ECOLOGICAL_MODE"


class PreclassificationStatus(str, Enum):
    CLASSIFIED = "CLASSIFIED"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"


class CategoryLogicMode(str, Enum):
    ORDINARY_A_NOT_A = "ORDINARY_A_NOT_A"
    CLOSED_BINARY_OPPOSITION = "CLOSED_BINARY_OPPOSITION"


class IdentityDynamicsMode(str, Enum):
    STATIC = "STATIC"
    DYNAMIC = "DYNAMIC"


class TemporalBindingMode(str, Enum):
    NON_TEMPORAL = "NON_TEMPORAL"
    TEMPORALLY_BOUND = "TEMPORALLY_BOUND"


class CriterionMode(str, Enum):
    CONVENTIONAL_STANDARD = "CONVENTIONAL_STANDARD"
    EMBEDDED_LOCAL_LIMIT_SCALE = "EMBEDDED_LOCAL_LIMIT_SCALE"
    PARADOX_CONFLICT = "PARADOX_CONFLICT"


class EcologicalMode(str, Enum):
    SINGLE_STRUCTURE = "SINGLE_STRUCTURE"
    MULTI_STRUCTURE_SERIAL = "MULTI_STRUCTURE_SERIAL"
    MULTI_STRUCTURE_SYNCHRONOUS = "MULTI_STRUCTURE_SYNCHRONOUS"


class LogicProtocolMode(str, Enum):
    CLASSICAL_BINARY = "CLASSICAL_BINARY"
    NON_DECISIONAL = "NON_DECISIONAL"


class ReductionStep(str, Enum):
    SCOPE_AND_SEMANTIC_ANCHOR = "SCOPE_AND_SEMANTIC_ANCHOR"
    CANDIDATE_CORE_EXTRACTION = "CANDIDATE_CORE_EXTRACTION"
    NEGATIVE_FALSIFICATION = "NEGATIVE_FALSIFICATION"
    BIDIRECTIONAL_COMPLETENESS = "BIDIRECTIONAL_COMPLETENESS"
    MINIMALITY = "MINIMALITY"
    SEMANTIC_NAMING_AND_RELATIVE_DEFINITION = "SEMANTIC_NAMING_AND_RELATIVE_DEFINITION"
    SCOPE_RANK_ASSUMPTION_FREEZE = "SCOPE_RANK_ASSUMPTION_FREEZE"
    OPTIONAL_RELATION_ECOLOGY = "OPTIONAL_RELATION_ECOLOGY"


class ReductionBranch(str, Enum):
    STANDARD_SEVEN_STEP = "STANDARD_SEVEN_STEP"
    CLOSED_BINARY_DUAL_CORE = "CLOSED_BINARY_DUAL_CORE"
    TEMPORARY_LOCAL_ONTOLOGY = "TEMPORARY_LOCAL_ONTOLOGY"
    NON_DECISIONAL_M1_M2 = "NON_DECISIONAL_M1_M2"
    PARADOX_CONFLICT = "PARADOX_CONFLICT"
    MULTI_STRUCTURE_SERIAL = "MULTI_STRUCTURE_SERIAL"
    MULTI_STRUCTURE_SYNCHRONOUS = "MULTI_STRUCTURE_SYNCHRONOUS"


_DIMENSION_ORDER = tuple(PreclassificationDimension)
_BASE_STEPS = (
    ReductionStep.SCOPE_AND_SEMANTIC_ANCHOR,
    ReductionStep.CANDIDATE_CORE_EXTRACTION,
    ReductionStep.NEGATIVE_FALSIFICATION,
    ReductionStep.BIDIRECTIONAL_COMPLETENESS,
    ReductionStep.MINIMALITY,
    ReductionStep.SEMANTIC_NAMING_AND_RELATIVE_DEFINITION,
    ReductionStep.SCOPE_RANK_ASSUMPTION_FREEZE,
)


@dataclass(frozen=True)
class StructurePreclassificationAssessment:
    dimension: PreclassificationDimension
    status: PreclassificationStatus
    value: str = ""
    candidate_values: tuple[str, ...] = ()
    reason_code: str = ""
    evidence_refs: tuple[str, ...] = ()

    def validate(self) -> tuple[str, ...]:
        issues = []
        enum_by_dimension = {
            PreclassificationDimension.CATEGORY_LOGIC: CategoryLogicMode,
            PreclassificationDimension.IDENTITY_DYNAMICS: IdentityDynamicsMode,
            PreclassificationDimension.TEMPORAL_BINDING: TemporalBindingMode,
            PreclassificationDimension.CRITERION_MODE: CriterionMode,
            PreclassificationDimension.ECOLOGICAL_MODE: EcologicalMode,
        }
        if not isinstance(self.dimension, PreclassificationDimension):
            return ("STRUCTURE_PRECLASSIFICATION_DIMENSION_INVALID",)
        if not isinstance(self.status, PreclassificationStatus):
            issues.append("STRUCTURE_PRECLASSIFICATION_STATUS_INVALID")
        enum_type = enum_by_dimension[self.dimension]
        allowed = {item.value for item in enum_type}
        if self.status is PreclassificationStatus.CLASSIFIED:
            if self.value not in allowed or self.candidate_values:
                issues.append("STRUCTURE_PRECLASSIFICATION_CLASSIFIED_VALUE_INVALID")
        elif self.status is PreclassificationStatus.UNKNOWN:
            if self.value or self.candidate_values:
                issues.append("STRUCTURE_PRECLASSIFICATION_UNKNOWN_VALUE_MUST_BE_EMPTY")
        elif self.status is PreclassificationStatus.CONFLICT:
            if self.value or len(self.candidate_values) < 2:
                issues.append("STRUCTURE_PRECLASSIFICATION_CONFLICT_VALUES_REQUIRED")
            elif (
                self.candidate_values != tuple(sorted(set(self.candidate_values)))
                or any(value not in allowed for value in self.candidate_values)
            ):
                issues.append("STRUCTURE_PRECLASSIFICATION_CONFLICT_VALUES_INVALID")
        if not isinstance(self.reason_code, str) or not self.reason_code.strip():
            issues.append("STRUCTURE_PRECLASSIFICATION_REASON_REQUIRED")
        if (
            not isinstance(self.evidence_refs, tuple) or not self.evidence_refs
            or any(not isinstance(ref, str) or not ref.strip() for ref in self.evidence_refs)
            or self.evidence_refs != tuple(sorted(set(self.evidence_refs)))
        ):
            issues.append("STRUCTURE_PRECLASSIFICATION_EVIDENCE_REFS_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class StructurePreclassification:
    preclassification_ref: str
    task_ref: str
    scope_id: str
    claim_ref: str
    structure_refs: tuple[str, ...]
    assessments: tuple[StructurePreclassificationAssessment, ...]
    logic_protocol_mode: LogicProtocolMode = LogicProtocolMode.CLASSICAL_BINARY
    protocol_trigger_refs: tuple[str, ...] = ()
    opposition_contract_ref: str = ""
    temporary_local_contract_ref: str = ""
    paradox_trigger_refs: tuple[str, ...] = ()
    synchronization_contract_ref: str = ""
    shared_semantic_base_ref: str = ""
    synchronous_reducer_ref: str = ""
    participant_reduction_proof_bindings: tuple[tuple[str, str], ...] = ()
    relation_constraint_refs: tuple[str, ...] = ()
    preclassification_verifier_ref: str = "checker:lcse.structure-preclassification/1.0"
    evidence_verifier_ref: str = "checker:lcse.structure-preclassification-evidence/1.0"
    branch_contract_verifier_ref: str = "checker:lcse.structure-reduction-branch-contract/1.0"
    participant_proof_verifier_ref: str = "checker:lcse.participant-structure-reduction-proof/1.0"
    version: str = "LCSE-STRUCTURE-PRECLASSIFICATION/1.1.0"

    def body(self) -> dict[str, Any]:
        return {
            "task_ref": self.task_ref, "scope_id": self.scope_id, "claim_ref": self.claim_ref,
            "structure_refs": self.structure_refs,
            "assessments": [
                {
                    "dimension": item.dimension.value if isinstance(item.dimension, PreclassificationDimension) else str(item.dimension),
                    "status": item.status.value if isinstance(item.status, PreclassificationStatus) else str(item.status),
                    "value": item.value, "candidate_values": item.candidate_values,
                    "reason_code": item.reason_code, "evidence_refs": item.evidence_refs,
                } for item in self.assessments
            ],
            "logic_protocol_mode": self.logic_protocol_mode.value if isinstance(self.logic_protocol_mode, LogicProtocolMode) else str(self.logic_protocol_mode),
            "protocol_trigger_refs": self.protocol_trigger_refs,
            "opposition_contract_ref": self.opposition_contract_ref,
            "temporary_local_contract_ref": self.temporary_local_contract_ref,
            "paradox_trigger_refs": self.paradox_trigger_refs,
            "synchronization_contract_ref": self.synchronization_contract_ref,
            "shared_semantic_base_ref": self.shared_semantic_base_ref,
            "synchronous_reducer_ref": self.synchronous_reducer_ref,
            "participant_reduction_proof_bindings": self.participant_reduction_proof_bindings,
            "relation_constraint_refs": self.relation_constraint_refs,
            "preclassification_verifier_ref": self.preclassification_verifier_ref,
            "evidence_verifier_ref": self.evidence_verifier_ref,
            "branch_contract_verifier_ref": self.branch_contract_verifier_ref,
            "participant_proof_verifier_ref": self.participant_proof_verifier_ref,
            "version": self.version,
        }

    @property
    def preclassification_digest(self) -> str:
        return digest(self.body())

    @classmethod
    def create(
        cls, *, task_ref: str, scope_id: str, claim_ref: str,
        structure_refs: tuple[str, ...],
        assessments: tuple[StructurePreclassificationAssessment, ...],
        logic_protocol_mode: LogicProtocolMode = LogicProtocolMode.CLASSICAL_BINARY,
        protocol_trigger_refs: tuple[str, ...] = (), opposition_contract_ref: str = "",
        temporary_local_contract_ref: str = "", paradox_trigger_refs: tuple[str, ...] = (),
        synchronization_contract_ref: str = "", shared_semantic_base_ref: str = "",
        synchronous_reducer_ref: str = "",
        participant_reduction_proof_bindings: tuple[tuple[str, str], ...] = (),
        relation_constraint_refs: tuple[str, ...] = (),
        preclassification_verifier_ref: str = "checker:lcse.structure-preclassification/1.0",
        evidence_verifier_ref: str = "checker:lcse.structure-preclassification-evidence/1.0",
        branch_contract_verifier_ref: str = "checker:lcse.structure-reduction-branch-contract/1.0",
        participant_proof_verifier_ref: str = "checker:lcse.participant-structure-reduction-proof/1.0",
    ) -> "StructurePreclassification":
        draft = cls(
            "pending", task_ref, scope_id, claim_ref,
            tuple(sorted(structure_refs)), tuple(sorted(assessments, key=lambda x: _DIMENSION_ORDER.index(x.dimension))),
            logic_protocol_mode, tuple(sorted(protocol_trigger_refs)), opposition_contract_ref,
            temporary_local_contract_ref, tuple(sorted(paradox_trigger_refs)),
            synchronization_contract_ref, shared_semantic_base_ref, synchronous_reducer_ref,
            tuple(sorted(participant_reduction_proof_bindings)),
            tuple(sorted(relation_constraint_refs)), preclassification_verifier_ref,
            evidence_verifier_ref, branch_contract_verifier_ref, participant_proof_verifier_ref,
        )
        return cls(
            "structure-preclassification-sha256:" + draft.preclassification_digest,
            draft.task_ref, draft.scope_id, draft.claim_ref, draft.structure_refs,
            draft.assessments, draft.logic_protocol_mode, draft.protocol_trigger_refs,
            draft.opposition_contract_ref, draft.temporary_local_contract_ref,
            draft.paradox_trigger_refs, draft.synchronization_contract_ref,
            draft.shared_semantic_base_ref, draft.synchronous_reducer_ref,
            draft.participant_reduction_proof_bindings, draft.relation_constraint_refs,
            draft.preclassification_verifier_ref, draft.evidence_verifier_ref,
            draft.branch_contract_verifier_ref, draft.participant_proof_verifier_ref, draft.version,
        )

    def validate(self) -> tuple[str, ...]:
        issues = []
        valid_ref = lambda value: isinstance(value, str) and bool(value.strip()) and value == value.strip()
        if not all(valid_ref(x) for x in (self.preclassification_ref, self.task_ref, self.scope_id, self.claim_ref)):
            issues.append("STRUCTURE_PRECLASSIFICATION_BINDING_INVALID")
        if self.preclassification_ref != "structure-preclassification-sha256:" + self.preclassification_digest:
            issues.append("STRUCTURE_PRECLASSIFICATION_DIGEST_MISMATCH")
        if (
            not isinstance(self.structure_refs, tuple) or not self.structure_refs
            or any(not valid_ref(ref) for ref in self.structure_refs)
            or self.structure_refs != tuple(sorted(set(self.structure_refs)))
        ):
            issues.append("STRUCTURE_PRECLASSIFICATION_STRUCTURE_REFS_INVALID")
        if (
            not isinstance(self.assessments, tuple)
            or any(not isinstance(item, StructurePreclassificationAssessment) for item in self.assessments)
        ):
            issues.append("STRUCTURE_PRECLASSIFICATION_ASSESSMENTS_INVALID")
        else:
            for item in self.assessments:
                issues.extend(item.validate())
            dimensions = tuple(item.dimension for item in self.assessments)
            if dimensions != _DIMENSION_ORDER:
                issues.append("STRUCTURE_PRECLASSIFICATION_FIVE_DIMENSIONS_REQUIRED_IN_CANONICAL_ORDER")
        if not isinstance(self.logic_protocol_mode, LogicProtocolMode):
            issues.append("STRUCTURE_PRECLASSIFICATION_LOGIC_PROTOCOL_MODE_INVALID")
        for name, refs in (
            ("PROTOCOL_TRIGGER", self.protocol_trigger_refs),
            ("PARADOX_TRIGGER", self.paradox_trigger_refs),
            ("RELATION_CONSTRAINT", self.relation_constraint_refs),
        ):
            if (
                not isinstance(refs, tuple) or any(not valid_ref(ref) for ref in refs)
                or refs != tuple(sorted(set(refs)))
            ):
                issues.append("STRUCTURE_PRECLASSIFICATION_" + name + "_REFS_INVALID")
        if not all(valid_ref(x) for x in (
            self.preclassification_verifier_ref, self.evidence_verifier_ref,
            self.branch_contract_verifier_ref, self.participant_proof_verifier_ref,
        )):
            issues.append("STRUCTURE_PRECLASSIFICATION_VERIFIER_REFS_INVALID")
        values = {
            item.dimension: item.value for item in self.assessments
            if isinstance(item, StructurePreclassificationAssessment)
            and item.status is PreclassificationStatus.CLASSIFIED
        }
        if self.logic_protocol_mode is LogicProtocolMode.NON_DECISIONAL and not self.protocol_trigger_refs:
            issues.append("STRUCTURE_PRECLASSIFICATION_NON_DECISIONAL_TRIGGER_REQUIRED")
        if self.logic_protocol_mode is LogicProtocolMode.CLASSICAL_BINARY and self.protocol_trigger_refs:
            issues.append("STRUCTURE_PRECLASSIFICATION_UNEXPECTED_PROTOCOL_TRIGGERS")
        if values.get(PreclassificationDimension.CATEGORY_LOGIC) == CategoryLogicMode.CLOSED_BINARY_OPPOSITION.value:
            if len(self.structure_refs) != 2 or not valid_ref(self.opposition_contract_ref):
                issues.append("STRUCTURE_PRECLASSIFICATION_CLOSED_BINARY_OPPOSITION_CONTRACT_REQUIRED")
        elif self.opposition_contract_ref:
            issues.append("STRUCTURE_PRECLASSIFICATION_UNEXPECTED_OPPOSITION_CONTRACT")
        if values.get(PreclassificationDimension.CRITERION_MODE) == CriterionMode.PARADOX_CONFLICT.value:
            if not self.paradox_trigger_refs:
                issues.append("STRUCTURE_PRECLASSIFICATION_PARADOX_TRIGGER_REQUIRED")
        elif self.paradox_trigger_refs:
            issues.append("STRUCTURE_PRECLASSIFICATION_UNEXPECTED_PARADOX_TRIGGERS")
        ecology = values.get(PreclassificationDimension.ECOLOGICAL_MODE)
        if ecology == EcologicalMode.SINGLE_STRUCTURE.value and len(self.structure_refs) != 1:
            issues.append("STRUCTURE_PRECLASSIFICATION_SINGLE_STRUCTURE_CARDINALITY_INVALID")
        elif ecology in {EcologicalMode.MULTI_STRUCTURE_SERIAL.value, EcologicalMode.MULTI_STRUCTURE_SYNCHRONOUS.value}:
            if len(self.structure_refs) < 2:
                issues.append("STRUCTURE_PRECLASSIFICATION_MULTI_STRUCTURE_CARDINALITY_INVALID")
        if ecology == EcologicalMode.MULTI_STRUCTURE_SERIAL.value:
            bindings = self.participant_reduction_proof_bindings
            bound_refs = tuple(item[0] for item in bindings) if isinstance(bindings, tuple) and all(
                isinstance(item, tuple) and len(item) == 2 for item in bindings
            ) else ()
            if (
                bound_refs != self.structure_refs
                or any(not valid_ref(proof_ref) for _, proof_ref in bindings)
            ):
                issues.append("STRUCTURE_PRECLASSIFICATION_SERIAL_PARTICIPANT_PROOFS_REQUIRED")
        elif self.participant_reduction_proof_bindings:
            issues.append("STRUCTURE_PRECLASSIFICATION_UNEXPECTED_SERIAL_PROOFS")
        if ecology == EcologicalMode.MULTI_STRUCTURE_SYNCHRONOUS.value:
            if not self.relation_constraint_refs:
                issues.append("STRUCTURE_PRECLASSIFICATION_SYNCHRONOUS_RELATION_CONSTRAINT_REQUIRED")
            if not all(valid_ref(x) for x in (
                self.synchronization_contract_ref, self.shared_semantic_base_ref,
                self.synchronous_reducer_ref,
            )):
                issues.append("STRUCTURE_PRECLASSIFICATION_SYNCHRONOUS_CONTRACT_AND_REDUCER_REQUIRED")
        elif self.synchronization_contract_ref or self.shared_semantic_base_ref or self.synchronous_reducer_ref:
            issues.append("STRUCTURE_PRECLASSIFICATION_UNEXPECTED_SYNCHRONOUS_FIELDS")
        if self.temporary_local_contract_ref and not valid_ref(self.temporary_local_contract_ref):
            issues.append("STRUCTURE_PRECLASSIFICATION_TEMPORARY_CONTRACT_REF_INVALID")
        if (
            not isinstance(self.participant_reduction_proof_bindings, tuple)
            or tuple(sorted(self.participant_reduction_proof_bindings)) != self.participant_reduction_proof_bindings
            or len(self.participant_reduction_proof_bindings) != len(set(self.participant_reduction_proof_bindings))
        ):
            issues.append("STRUCTURE_PRECLASSIFICATION_SERIAL_PROOF_BINDINGS_NOT_CANONICAL")
        return tuple(sorted(set(issues)))

    def derive_plan(self) -> "StructureReductionPlan | None":
        if self.validate() or any(
            item.status is not PreclassificationStatus.CLASSIFIED for item in self.assessments
        ):
            return None
        values = {item.dimension: item.value for item in self.assessments}
        category = CategoryLogicMode(values[PreclassificationDimension.CATEGORY_LOGIC])
        identity = IdentityDynamicsMode(values[PreclassificationDimension.IDENTITY_DYNAMICS])
        temporal = TemporalBindingMode(values[PreclassificationDimension.TEMPORAL_BINDING])
        criterion = CriterionMode(values[PreclassificationDimension.CRITERION_MODE])
        ecology = EcologicalMode(values[PreclassificationDimension.ECOLOGICAL_MODE])
        branches = [ReductionBranch.STANDARD_SEVEN_STEP]
        if category is CategoryLogicMode.CLOSED_BINARY_OPPOSITION:
            branches.append(ReductionBranch.CLOSED_BINARY_DUAL_CORE)
        if self.temporary_local_contract_ref:
            branches.append(ReductionBranch.TEMPORARY_LOCAL_ONTOLOGY)
        if self.logic_protocol_mode is LogicProtocolMode.NON_DECISIONAL:
            branches.append(ReductionBranch.NON_DECISIONAL_M1_M2)
        if criterion is CriterionMode.PARADOX_CONFLICT:
            branches.append(ReductionBranch.PARADOX_CONFLICT)
        if ecology is EcologicalMode.MULTI_STRUCTURE_SERIAL:
            branches.append(ReductionBranch.MULTI_STRUCTURE_SERIAL)
        elif ecology is EcologicalMode.MULTI_STRUCTURE_SYNCHRONOUS:
            branches.append(ReductionBranch.MULTI_STRUCTURE_SYNCHRONOUS)
        optional_relation_ecology = ecology is not EcologicalMode.SINGLE_STRUCTURE and bool(
            self.relation_constraint_refs
        )
        return StructureReductionPlan.create(
            preclassification_digest=self.preclassification_digest,
            structure_refs=self.structure_refs, required_steps=_BASE_STEPS,
            branches=tuple(branches), category_logic_mode=category,
            identity_dynamics_mode=identity, temporal_binding_mode=temporal,
            criterion_mode=criterion, ecological_mode=ecology,
            logic_protocol_mode=self.logic_protocol_mode,
            optional_relation_ecology=optional_relation_ecology,
            relation_constraint_refs=self.relation_constraint_refs,
            opposition_contract_ref=self.opposition_contract_ref,
            temporary_local_contract_ref=self.temporary_local_contract_ref,
            protocol_trigger_refs=self.protocol_trigger_refs,
            paradox_trigger_refs=self.paradox_trigger_refs,
            participant_reduction_proof_bindings=self.participant_reduction_proof_bindings,
            participant_proof_refs=tuple(proof_ref for _, proof_ref in self.participant_reduction_proof_bindings),
            branch_contract_verifier_ref=self.branch_contract_verifier_ref,
            participant_proof_verifier_ref=self.participant_proof_verifier_ref,
            synchronization_contract_ref=self.synchronization_contract_ref,
            shared_semantic_base_ref=self.shared_semantic_base_ref,
            synchronous_reducer_ref=self.synchronous_reducer_ref,
            trigger_refs=tuple(sorted(set((
                *self.protocol_trigger_refs, *self.paradox_trigger_refs,
                *((self.opposition_contract_ref,) if self.opposition_contract_ref else ()),
                *((self.temporary_local_contract_ref,) if self.temporary_local_contract_ref else ()),
                *((self.synchronization_contract_ref,) if self.synchronization_contract_ref else ()),
                *((self.shared_semantic_base_ref,) if self.shared_semantic_base_ref else ()),
                *((self.synchronous_reducer_ref,) if self.synchronous_reducer_ref else ()),
            )))),
        )


@dataclass(frozen=True)
class StructureReductionPlan:
    plan_ref: str
    preclassification_digest: str
    structure_refs: tuple[str, ...]
    required_steps: tuple[ReductionStep, ...]
    branches: tuple[ReductionBranch, ...]
    category_logic_mode: CategoryLogicMode
    identity_dynamics_mode: IdentityDynamicsMode
    temporal_binding_mode: TemporalBindingMode
    criterion_mode: CriterionMode
    ecological_mode: EcologicalMode
    logic_protocol_mode: LogicProtocolMode
    optional_relation_ecology: bool
    relation_constraint_refs: tuple[str, ...]
    opposition_contract_ref: str
    temporary_local_contract_ref: str
    protocol_trigger_refs: tuple[str, ...]
    paradox_trigger_refs: tuple[str, ...]
    participant_reduction_proof_bindings: tuple[tuple[str, str], ...]
    participant_proof_refs: tuple[str, ...]
    branch_contract_verifier_ref: str
    participant_proof_verifier_ref: str
    synchronization_contract_ref: str
    shared_semantic_base_ref: str
    synchronous_reducer_ref: str
    trigger_refs: tuple[str, ...]

    def body(self) -> dict[str, Any]:
        return {
            "preclassification_digest": self.preclassification_digest,
            "structure_refs": self.structure_refs,
            "required_steps": tuple(x.value for x in self.required_steps),
            "branches": tuple(x.value for x in self.branches),
            "category_logic_mode": self.category_logic_mode.value,
            "identity_dynamics_mode": self.identity_dynamics_mode.value,
            "temporal_binding_mode": self.temporal_binding_mode.value,
            "criterion_mode": self.criterion_mode.value,
            "ecological_mode": self.ecological_mode.value,
            "logic_protocol_mode": self.logic_protocol_mode.value,
            "optional_relation_ecology": self.optional_relation_ecology,
            "relation_constraint_refs": self.relation_constraint_refs,
            "opposition_contract_ref": self.opposition_contract_ref,
            "temporary_local_contract_ref": self.temporary_local_contract_ref,
            "protocol_trigger_refs": self.protocol_trigger_refs,
            "paradox_trigger_refs": self.paradox_trigger_refs,
            "participant_reduction_proof_bindings": self.participant_reduction_proof_bindings,
            "participant_proof_refs": self.participant_proof_refs,
            "branch_contract_verifier_ref": self.branch_contract_verifier_ref,
            "participant_proof_verifier_ref": self.participant_proof_verifier_ref,
            "synchronization_contract_ref": self.synchronization_contract_ref,
            "shared_semantic_base_ref": self.shared_semantic_base_ref,
            "synchronous_reducer_ref": self.synchronous_reducer_ref,
            "trigger_refs": self.trigger_refs,
        }

    @property
    def m3_identity_checks_enabled(self) -> bool:
        # NON_DECISIONAL suppresses complement exhaustiveness, not core identity checks.
        return True

    @property
    def m3_complement_exhaustiveness_enabled(self) -> bool:
        return self.logic_protocol_mode is LogicProtocolMode.CLASSICAL_BINARY

    @property
    def m3_decision_enabled(self) -> bool:
        # Compatibility alias: this denotes complement-exhaustiveness decision only.
        return self.m3_complement_exhaustiveness_enabled

    @property
    def plan_digest(self) -> str:
        return digest(self.body())

    @classmethod
    def create(cls, **kwargs: Any) -> "StructureReductionPlan":
        draft = cls(plan_ref="pending", **kwargs)
        return cls(plan_ref="structure-reduction-plan-sha256:" + draft.plan_digest, **kwargs)


class StructurePreclassificationEvaluationStatus(str, Enum):
    DETERMINATE = "DETERMINATE"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"
    INVALID = "INVALID"
    UNSUPPORTED = "UNSUPPORTED"


@dataclass(frozen=True)
class StructurePreclassificationEvaluationResult:
    status: StructurePreclassificationEvaluationStatus
    preclassification_digest: str
    plan: StructureReductionPlan | None = None
    verified_assessment_refs: tuple[str, ...] = ()
    verified_evidence_refs: tuple[str, ...] = ()
    verified_trigger_refs: tuple[str, ...] = ()
    verified_participant_proof_refs: tuple[str, ...] = ()
    classification_digests: tuple[str, ...] = ()
    unknown_refs: tuple[str, ...] = ()
    conflict_refs: tuple[str, ...] = ()
    invalid_refs: tuple[str, ...] = ()
    unsupported_refs: tuple[str, ...] = ()
    issues: tuple[str, ...] = ()

    @property
    def deterministic_closed(self) -> bool:
        return self.status is StructurePreclassificationEvaluationStatus.DETERMINATE and self.plan is not None

    @property
    def result_digest(self) -> str:
        return digest({
            "status": self.status.value, "preclassification_digest": self.preclassification_digest,
            "plan_digest": self.plan.plan_digest if self.plan is not None else "",
            "verified_assessment_refs": self.verified_assessment_refs,
            "verified_evidence_refs": self.verified_evidence_refs,
            "verified_trigger_refs": self.verified_trigger_refs,
            "verified_participant_proof_refs": self.verified_participant_proof_refs,
            "classification_digests": self.classification_digests,
            "unknown_refs": self.unknown_refs, "conflict_refs": self.conflict_refs,
            "invalid_refs": self.invalid_refs, "unsupported_refs": self.unsupported_refs,
            "issues": self.issues,
        })


def evaluate_structure_preclassification(
    preclassification: StructurePreclassification,
    *,
    scope_snapshot: Any,
    structure_information_classifications: tuple[StructureInformationClassification, ...],
    preclassification_verifier: Any = None,
    evidence_verifier: Any = None,
    branch_contract_verifier: Any = None,
    participant_proof_verifier: Any = None,
    registry: StructureInformationTaxonomyRegistry | None = None,
) -> StructurePreclassificationEvaluationResult:
    registry = registry or StructureInformationTaxonomyRegistry()
    issues = list(preclassification.validate())
    if not hasattr(scope_snapshot, "scope_id") or not hasattr(scope_snapshot, "claim_ref"):
        issues.append("STRUCTURE_PRECLASSIFICATION_SCOPE_SNAPSHOT_INVALID")
    else:
        if preclassification.scope_id != scope_snapshot.scope_id or preclassification.claim_ref != scope_snapshot.claim_ref:
            issues.append("STRUCTURE_PRECLASSIFICATION_SCOPE_BINDING_MISMATCH")
        object_refs = {
            item.object_ref for item in getattr(getattr(scope_snapshot, "object_domain", None), "entries", ())
        }
        if not set(preclassification.structure_refs).issubset(object_refs):
            issues.append("STRUCTURE_PRECLASSIFICATION_STRUCTURE_OUTSIDE_OBJECT_DOMAIN")
        if preclassification.temporary_local_contract_ref:
            contract = getattr(scope_snapshot, "temporary_local_contract", None)
            if (
                contract is None or getattr(contract, "contract_ref", "")
                != preclassification.temporary_local_contract_ref
            ):
                issues.append("STRUCTURE_PRECLASSIFICATION_TEMPORARY_CONTRACT_MISMATCH")
        values = {
            item.dimension: item.value for item in preclassification.assessments
            if item.status is PreclassificationStatus.CLASSIFIED
        }
        if values.get(PreclassificationDimension.TEMPORAL_BINDING) == TemporalBindingMode.TEMPORALLY_BOUND.value:
            if not getattr(scope_snapshot, "time_window_ref", ""):
                issues.append("STRUCTURE_PRECLASSIFICATION_TIME_WINDOW_REQUIRED")
        if values.get(PreclassificationDimension.CRITERION_MODE) == CriterionMode.EMBEDDED_LOCAL_LIMIT_SCALE.value:
            if not getattr(scope_snapshot, "limiting_standard_ref", "") or not getattr(scope_snapshot, "application_range_ref", ""):
                issues.append("STRUCTURE_PRECLASSIFICATION_EMBEDDED_LIMIT_SCALE_BOUNDARY_REQUIRED")
        relation_constraints = tuple(getattr(scope_snapshot, "relation_constraints", ()))
        relation_refs = {getattr(item, "constraint_ref", "") for item in relation_constraints}
        if not set(preclassification.relation_constraint_refs).issubset(relation_refs):
            issues.append("STRUCTURE_PRECLASSIFICATION_RELATION_CONSTRAINT_BINDING_MISMATCH")
        if values.get(PreclassificationDimension.CATEGORY_LOGIC) == CategoryLogicMode.CLOSED_BINARY_OPPOSITION.value:
            binary = [
                item for item in relation_constraints
                if getattr(getattr(item, "relation_kind", None), "value", "")
                == "BINARY_OPPOSITION"
            ]
            if not binary or not any(
                set(getattr(item, "participant_refs", ())) == set(preclassification.structure_refs)
                for item in binary
            ):
                issues.append("STRUCTURE_PRECLASSIFICATION_BINARY_OPPOSITION_RELATION_REQUIRED")
        ecology = values.get(PreclassificationDimension.ECOLOGICAL_MODE)
        identity_targets = set(getattr(scope_snapshot, "identity_target_refs", ()) or (getattr(scope_snapshot, "target_ref", ""),))
        if ecology in {EcologicalMode.MULTI_STRUCTURE_SERIAL.value, EcologicalMode.MULTI_STRUCTURE_SYNCHRONOUS.value}:
            if not set(preclassification.structure_refs).issubset(identity_targets):
                issues.append("STRUCTURE_PRECLASSIFICATION_MULTI_STRUCTURE_IDENTITY_TARGETS_REQUIRED")
        if ecology == EcologicalMode.MULTI_STRUCTURE_SYNCHRONOUS.value:
            if not set(preclassification.relation_constraint_refs).issubset(relation_refs):
                issues.append("STRUCTURE_PRECLASSIFICATION_SYNCHRONOUS_RELATIONS_REQUIRED")

    if issues:
        return StructurePreclassificationEvaluationResult(
            StructurePreclassificationEvaluationStatus.INVALID,
            preclassification.preclassification_digest,
            invalid_refs=("preclassification",), issues=tuple(sorted(set(issues))),
        )

    classifications = {
        item.structure_ref: item for item in structure_information_classifications
        if isinstance(item, StructureInformationClassification)
    }
    unknown: set[str] = set()
    conflicts: set[str] = set()
    invalid: set[str] = set()
    verified_assessments: set[str] = set()
    verified_evidence: set[str] = set()
    verified_triggers: set[str] = set()
    verified_participant_proofs: set[str] = set()
    classification_digests: set[str] = set()
    unsupported: set[str] = set()

    def verdict(callback: Any, ref: str, **context: Any) -> str:
        fn = callback if callable(callback) else getattr(callback, "verify", None)
        if not callable(fn):
            return "UNKNOWN"
        try:
            value = fn(ref, **context)
        except Exception:
            return "UNKNOWN"
        return "TRUE" if value is True else ("FALSE" if value is False else ("CONFLICT" if value == "CONFLICT" else "UNKNOWN"))

    for structure_ref in preclassification.structure_refs:
        classification = classifications.get(structure_ref)
        if classification is None:
            unknown.add("classification:" + structure_ref)
            continue
        class_issues = classification.validate(registry)
        if class_issues:
            invalid.add("classification:" + structure_ref)
            continue
        if (
            classification.task_ref != preclassification.task_ref
            or classification.scope_digest != scope_snapshot.scope_digest
        ):
            invalid.add("classification-binding:" + structure_ref)
            continue
        classification_digests.add(classification.classification_digest)
        selected = set(classification.type_refs)
        axis_map = {item.meta_class: item.status for item in classification.axis_assessments}
        for dimension, mode, required_type in (
            (PreclassificationDimension.IDENTITY_DYNAMICS, IdentityDynamicsMode.STATIC.value, StructureInformationType.STATIC_STRUCTURE),
            (PreclassificationDimension.IDENTITY_DYNAMICS, IdentityDynamicsMode.DYNAMIC.value, StructureInformationType.DYNAMIC_SYSTEM),
            (PreclassificationDimension.TEMPORAL_BINDING, TemporalBindingMode.NON_TEMPORAL.value, StructureInformationType.NON_TEMPORAL),
            (PreclassificationDimension.TEMPORAL_BINDING, TemporalBindingMode.TEMPORALLY_BOUND.value, StructureInformationType.TEMPORALLY_BOUND),
            (PreclassificationDimension.CRITERION_MODE, CriterionMode.CONVENTIONAL_STANDARD.value, StructureInformationType.STANDARD),
            (PreclassificationDimension.CRITERION_MODE, CriterionMode.EMBEDDED_LOCAL_LIMIT_SCALE.value, StructureInformationType.EMBEDDED_LOCAL_LIMIT_SCALE),
            (PreclassificationDimension.CRITERION_MODE, CriterionMode.PARADOX_CONFLICT.value, StructureInformationType.PARADOX_CONFLICT),
        ):
            selected_mode = next(
                (item.value for item in preclassification.assessments
                 if item.dimension is dimension and item.status is PreclassificationStatus.CLASSIFIED),
                "",
            )
            if selected_mode != mode:
                continue
            if required_type not in selected:
                definition = registry.resolve(required_type)
                axis_status = axis_map.get(definition.meta_class)
                key = f"type:{structure_ref}:{required_type.value}"
                if axis_status is StructureInformationAxisStatus.UNKNOWN:
                    unknown.add(key)
                elif axis_status is StructureInformationAxisStatus.CONFLICT:
                    conflicts.add(key)
                else:
                    invalid.add(f"type:{structure_ref}:{required_type.name}")

    for assessment in preclassification.assessments:
        if assessment.status is PreclassificationStatus.UNKNOWN:
            unknown.add("dimension:" + assessment.dimension.value)
            continue
        if assessment.status is PreclassificationStatus.CONFLICT:
            conflicts.add("dimension:" + assessment.dimension.value)
            continue
        ref = "preclassification:" + assessment.dimension.value + ":" + assessment.value
        value = verdict(
            preclassification_verifier, ref, task_ref=preclassification.task_ref,
            scope_id=preclassification.scope_id, claim_ref=preclassification.claim_ref,
            structure_refs=preclassification.structure_refs, reason_code=assessment.reason_code,
            evidence_refs=assessment.evidence_refs,
            verifier_ref=preclassification.preclassification_verifier_ref,
        )
        if value == "TRUE":
            verified_assessments.add(ref)
        elif value == "FALSE":
            invalid.add(ref)
        elif value == "CONFLICT":
            conflicts.add(ref)
        else:
            unknown.add(ref)
        for evidence_ref in assessment.evidence_refs:
            value = verdict(
                evidence_verifier, evidence_ref, task_ref=preclassification.task_ref,
                scope_id=preclassification.scope_id, claim_ref=preclassification.claim_ref,
                structure_refs=preclassification.structure_refs,
                dimension=assessment.dimension.value,
                verifier_ref=preclassification.evidence_verifier_ref,
            )
            if value == "TRUE":
                verified_evidence.add(evidence_ref)
            elif value == "FALSE":
                invalid.add("evidence:" + evidence_ref)
            elif value == "CONFLICT":
                conflicts.add("evidence:" + evidence_ref)
            else:
                unknown.add("evidence:" + evidence_ref)

    candidate_plan = preclassification.derive_plan()
    if candidate_plan is not None:
        if ReductionBranch.PARADOX_CONFLICT in candidate_plan.branches:
            unsupported.add("branch:PARADOX_PROTOCOL_NOT_IMPLEMENTED")
        for trigger_ref in candidate_plan.trigger_refs:
            value = verdict(
                branch_contract_verifier, trigger_ref,
                task_ref=preclassification.task_ref, scope_id=preclassification.scope_id,
                claim_ref=preclassification.claim_ref, structure_refs=preclassification.structure_refs,
                role="REDUCTION_BRANCH_PRECONDITION",
                verifier_ref=preclassification.branch_contract_verifier_ref,
            )
            if value == "TRUE":
                verified_triggers.add(trigger_ref)
            elif value == "FALSE":
                invalid.add("trigger:" + trigger_ref)
            elif value == "CONFLICT":
                conflicts.add("trigger:" + trigger_ref)
            else:
                unknown.add("trigger:" + trigger_ref)

    for structure_ref, proof_ref in preclassification.participant_reduction_proof_bindings:
        value = verdict(
            participant_proof_verifier, proof_ref,
            task_ref=preclassification.task_ref, scope_id=preclassification.scope_id,
            claim_ref=preclassification.claim_ref, structure_ref=structure_ref,
            proof_ref=proof_ref, role="PARTICIPANT_STRUCTURE_REDUCTION_PROOF",
            verifier_ref=preclassification.participant_proof_verifier_ref,
        )
        if value == "TRUE":
            verified_participant_proofs.add(proof_ref)
        elif value == "FALSE":
            invalid.add("participant-proof:" + proof_ref)
        elif value == "CONFLICT":
            conflicts.add("participant-proof:" + proof_ref)
        else:
            unknown.add("participant-proof:" + proof_ref)

    status = (
        StructurePreclassificationEvaluationStatus.INVALID if invalid else
        StructurePreclassificationEvaluationStatus.CONFLICT if conflicts else
        StructurePreclassificationEvaluationStatus.UNKNOWN if unknown else
        StructurePreclassificationEvaluationStatus.UNSUPPORTED if unsupported else
        StructurePreclassificationEvaluationStatus.DETERMINATE
    )
    plan = candidate_plan if status is StructurePreclassificationEvaluationStatus.DETERMINATE else None
    return StructurePreclassificationEvaluationResult(
        status, preclassification.preclassification_digest, plan,
        tuple(sorted(verified_assessments)), tuple(sorted(verified_evidence)),
        tuple(sorted(verified_triggers)), tuple(sorted(verified_participant_proofs)),
        tuple(sorted(classification_digests)), tuple(sorted(unknown)),
        tuple(sorted(conflicts)), tuple(sorted(invalid)), tuple(sorted(unsupported)), (),
    )


def verify_structure_preclassification_evaluation(
    preclassification: StructurePreclassification,
    result: StructurePreclassificationEvaluationResult,
    *,
    scope_snapshot: Any,
    structure_information_classifications: tuple[StructureInformationClassification, ...],
    preclassification_verifier: Any = None,
    evidence_verifier: Any = None,
    branch_contract_verifier: Any = None,
    participant_proof_verifier: Any = None,
    registry: StructureInformationTaxonomyRegistry | None = None,
) -> bool:
    expected = evaluate_structure_preclassification(
        preclassification, scope_snapshot=scope_snapshot,
        structure_information_classifications=structure_information_classifications,
        preclassification_verifier=preclassification_verifier,
        evidence_verifier=evidence_verifier,
        branch_contract_verifier=branch_contract_verifier,
        participant_proof_verifier=participant_proof_verifier,
        registry=registry,
    )
    return expected == result and expected.result_digest == result.result_digest
