"""Typed bridge from verified task-relative reduction plans to the existing locality/meta-logic gate.

This module does not execute structural reduction. It composes existing ReductionBranchDecision
checks and binds the admitted primary branch to MetaLogicContext.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
from enum import Enum
from typing import Any

from .eag_ps import digest
from .locality import (
    LogicLayer,
    ReductionAnchor,
    ReductionBranch,
    ReductionBranchDecision,
    bind_reduction_branch_meta_logic,
    select_reduction_branch,
)
from .model import CheckStatus, MetaLogicContext, Nmind, StructureDynamics, TemporalBinding
from .structure_preclassification import (
    CriterionMode,
    EcologicalMode,
    LogicProtocolMode,
    ReductionBranch as PlanBranch,
    StructurePreclassification,
    StructurePreclassificationEvaluationResult,
    StructurePreclassificationEvaluationStatus,
    StructureReductionPlan,
)

VERSION = "LCSE-STRUCTURE-REDUCTION-KERNEL-BINDING/1.0.0"


class StructureReductionKernelBindingStatus(str, Enum):
    BOUND = "BOUND"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"
    INVALID = "INVALID"
    UNSUPPORTED = "UNSUPPORTED"


@dataclass(frozen=True)
class StructureReductionKernelBinding:
    status: StructureReductionKernelBindingStatus
    preclassification_digest: str
    plan_digest: str
    scope_id: str
    primary_branch: ReductionBranch | None
    branch_decisions: tuple[ReductionBranchDecision, ...]
    primary_anchor: ReductionAnchor | None
    meta_logic_context: MetaLogicContext | None
    issues: tuple[str, ...] = ()

    def body(self) -> dict[str, Any]:
        def enum_value(value: Any) -> Any:
            return value.value if isinstance(value, Enum) else value

        decisions = tuple({
            "branch": item.branch.value,
            "allowed": item.allowed,
            "issues": item.issues,
            "m1_enforced": item.m1_enforced,
            "m2_enforced": item.m2_enforced,
            "m3_identity_checks_enforced": item.m3_identity_checks_enforced,
            "m3_complement_exhaustiveness_enforced": item.m3_complement_exhaustiveness_enforced,
            "mandatory_label": item.mandatory_label,
            "scope_id": item.scope_id,
            "invalidation_conditions": item.invalidation_conditions,
        } for item in self.branch_decisions)
        logic = None
        if self.meta_logic_context is not None:
            logic = {
                field.name: enum_value(getattr(self.meta_logic_context, field.name))
                for field in fields(self.meta_logic_context)
            }
        anchor = None
        if self.primary_anchor is not None:
            anchor = {
                field.name: enum_value(getattr(self.primary_anchor, field.name))
                for field in fields(self.primary_anchor)
            }
        return {
            "version": VERSION,
            "status": self.status.value,
            "preclassification_digest": self.preclassification_digest,
            "plan_digest": self.plan_digest,
            "scope_id": self.scope_id,
            "primary_branch": self.primary_branch.value if self.primary_branch else "",
            "branch_decisions": decisions,
            "primary_anchor": anchor,
            "meta_logic_context": logic,
            "issues": self.issues,
        }

    @property
    def binding_digest(self) -> str:
        return digest(self.body())


def bind_structure_reduction_plan(
    preclassification: StructurePreclassification,
    evaluation: StructurePreclassificationEvaluationResult,
    anchor: ReductionAnchor,
    base_meta_logic: MetaLogicContext,
) -> StructureReductionKernelBinding:
    """Bind a verified five-axis plan to the existing locality branch gate and MetaLogicContext.

    Orthogonal temporary-local + multi-structure branches are independently checked and composed.
    Non-decisional + complement-requiring specialized branches remain unsupported until a
    composition proof exists. Paradox-special execution remains explicitly unsupported.
    """
    def result(
        status: StructureReductionKernelBindingStatus,
        plan: StructureReductionPlan | None = None,
        primary: ReductionBranch | None = None,
        decisions: tuple[ReductionBranchDecision, ...] = (),
        primary_anchor: ReductionAnchor | None = None,
        meta: MetaLogicContext | None = None,
        issues: tuple[str, ...] = (),
    ) -> StructureReductionKernelBinding:
        return StructureReductionKernelBinding(
            status=status,
            preclassification_digest=getattr(preclassification, "preclassification_digest", ""),
            plan_digest=getattr(plan, "plan_digest", "") if plan else "",
            scope_id=getattr(preclassification, "scope_id", ""),
            primary_branch=primary,
            branch_decisions=decisions,
            primary_anchor=primary_anchor,
            meta_logic_context=meta,
            issues=tuple(sorted(set(issues))),
        )

    if not isinstance(preclassification, StructurePreclassification):
        return result(StructureReductionKernelBindingStatus.INVALID, issues=("STRUCTURE_REDUCTION_PRECLASSIFICATION_TYPE_INVALID",))
    if not isinstance(evaluation, StructurePreclassificationEvaluationResult):
        return result(StructureReductionKernelBindingStatus.INVALID, issues=("STRUCTURE_REDUCTION_EVALUATION_TYPE_INVALID",))
    if not isinstance(anchor, ReductionAnchor) or not isinstance(base_meta_logic, MetaLogicContext):
        return result(StructureReductionKernelBindingStatus.INVALID, issues=("STRUCTURE_REDUCTION_KERNEL_BINDING_INPUT_INVALID",))

    status = evaluation.status
    if status is not StructurePreclassificationEvaluationStatus.DETERMINATE:
        mapped = {
            StructurePreclassificationEvaluationStatus.UNKNOWN: StructureReductionKernelBindingStatus.UNKNOWN,
            StructurePreclassificationEvaluationStatus.CONFLICT: StructureReductionKernelBindingStatus.CONFLICT,
            StructurePreclassificationEvaluationStatus.INVALID: StructureReductionKernelBindingStatus.INVALID,
            StructurePreclassificationEvaluationStatus.UNSUPPORTED: StructureReductionKernelBindingStatus.UNSUPPORTED,
        }.get(status, StructureReductionKernelBindingStatus.INVALID)
        return result(mapped, issues=("STRUCTURE_REDUCTION_PLAN_NOT_DETERMINATE",))

    plan = evaluation.plan
    if plan is None:
        return result(StructureReductionKernelBindingStatus.INVALID, issues=("STRUCTURE_REDUCTION_PLAN_MISSING",))
    if preclassification.validate():
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=preclassification.validate())
    if (
        evaluation.preclassification_digest != preclassification.preclassification_digest
        or plan.preclassification_digest != preclassification.preclassification_digest
        or plan.structure_refs != preclassification.structure_refs
        or len(evaluation.result_digest) != 64
        or len(plan.plan_digest) != 64
    ):
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("STRUCTURE_REDUCTION_PLAN_DIGEST_OR_SOURCE_BINDING_MISMATCH",))

    expected_assessments = {
        "preclassification:" + item.dimension.value + ":" + item.value
        for item in preclassification.assessments
        if item.status.value == "CLASSIFIED"
    }
    expected_evidence = {
        ref for item in preclassification.assessments for ref in item.evidence_refs
    }
    expected_participant_proofs = set(plan.participant_proof_refs)
    if not (
        expected_assessments.issubset(set(evaluation.verified_assessment_refs))
        and expected_evidence.issubset(set(evaluation.verified_evidence_refs))
        and set(plan.trigger_refs).issubset(set(evaluation.verified_trigger_refs))
        and expected_participant_proofs.issubset(set(evaluation.verified_participant_proof_refs))
    ):
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("STRUCTURE_REDUCTION_PLAN_VERIFIER_BINDINGS_INCOMPLETE",))

    if anchor.scope_id != preclassification.scope_id or anchor.target_ref not in plan.structure_refs:
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("STRUCTURE_REDUCTION_ANCHOR_SCOPE_OR_TARGET_MISMATCH",))
    base_status_pairs = (
        ("M1", base_meta_logic.m1_identity, anchor.m1_status),
        ("M2", base_meta_logic.m2_noncontradiction, anchor.m2_status),
        ("M3_IDENTITY", base_meta_logic.m3_identity_check, anchor.m3_status),
    )
    for label, base_status, anchor_status in base_status_pairs:
        if base_status in {CheckStatus.FAIL, CheckStatus.CONFLICT}:
            return result(
                StructureReductionKernelBindingStatus.INVALID, plan,
                issues=(f"BASE_META_LOGIC_{label}_FAILURE_CANNOT_BE_OVERRIDDEN",),
            )
        if base_status is CheckStatus.PASS and anchor_status is not CheckStatus.PASS:
            return result(
                StructureReductionKernelBindingStatus.INVALID, plan,
                issues=(f"BASE_META_LOGIC_{label}_PASS_ANCHOR_STATUS_MISMATCH",),
            )
    if (
        plan.logic_protocol_mode is LogicProtocolMode.CLASSICAL_BINARY
        and base_meta_logic.m3_complement_exhaustiveness in {CheckStatus.FAIL, CheckStatus.CONFLICT}
    ):
        return result(
            StructureReductionKernelBindingStatus.INVALID, plan,
            issues=("BASE_META_LOGIC_M3_COMPLEMENT_FAILURE_CANNOT_BE_OVERRIDDEN",),
        )
    if anchor.dynamics is not StructureDynamics(plan.identity_dynamics_mode.value):
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("STRUCTURE_REDUCTION_DYNAMICS_AXIS_MISMATCH",))
    if anchor.temporal_binding is not TemporalBinding(plan.temporal_binding_mode.value):
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("STRUCTURE_REDUCTION_TEMPORAL_AXIS_MISMATCH",))

    has_temporary = PlanBranch.TEMPORARY_LOCAL_ONTOLOGY in plan.branches
    has_non_decisional = PlanBranch.NON_DECISIONAL_M1_M2 in plan.branches
    has_serial = PlanBranch.MULTI_STRUCTURE_SERIAL in plan.branches
    has_synchronous = PlanBranch.MULTI_STRUCTURE_SYNCHRONOUS in plan.branches
    has_multi = has_serial or has_synchronous
    has_paradox = PlanBranch.PARADOX_CONFLICT in plan.branches
    has_binary_opposition = PlanBranch.CLOSED_BINARY_DUAL_CORE in plan.branches

    if has_paradox:
        return result(StructureReductionKernelBindingStatus.UNSUPPORTED, plan, issues=("PARADOX_PROTOCOL_NOT_IMPLEMENTED_IN_OPERATION_KERNEL",))
    if plan.logic_protocol_mode is LogicProtocolMode.NON_DECISIONAL and not has_non_decisional:
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("NON_DECISIONAL_PROTOCOL_BRANCH_MISSING",))
    if has_non_decisional and (has_temporary or has_multi or has_binary_opposition):
        return result(StructureReductionKernelBindingStatus.UNSUPPORTED, plan, issues=("NON_DECISIONAL_SPECIAL_BRANCH_COMPOSITION_NOT_FORMALIZED",))
    if has_binary_opposition and not (plan.opposition_contract_ref and plan.relation_constraint_refs):
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("BINARY_OPPOSITION_BRANCH_CONTRACT_OR_RELATION_MISSING",))
    if has_temporary and not plan.temporary_local_contract_ref:
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("TEMPORARY_LOCAL_BRANCH_CONTRACT_MISSING",))
    if has_multi and not plan.relation_constraint_refs:
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("MULTI_STRUCTURE_RELATION_CONSTRAINTS_MISSING",))
    if has_synchronous and not all((
        plan.synchronization_contract_ref, plan.shared_semantic_base_ref,
        plan.synchronous_reducer_ref,
    )):
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("SYNCHRONOUS_BRANCH_EXECUTION_CONTRACT_INCOMPLETE",))
    if plan.logic_protocol_mode is LogicProtocolMode.NON_DECISIONAL:
        if not anchor.target_identity_only or anchor.requires_complement_exhaustiveness:
            return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("NON_DECISIONAL_META_LOGIC_FLAGS_MISMATCH",))
    elif anchor.target_identity_only or not anchor.requires_complement_exhaustiveness:
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("CLASSICAL_META_LOGIC_FLAGS_MISMATCH",))
    if has_multi and (
        tuple(sorted(anchor.participant_structure_refs)) != plan.structure_refs
        or not anchor.participants_independently_locked
        or not anchor.necessary_relation_evidence_refs
    ):
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("MULTI_STRUCTURE_ANCHOR_PARTICIPANT_OR_RELATION_EVIDENCE_MISMATCH",))
    if has_temporary and anchor.logic_layer is not LogicLayer.LOCAL_ONTOLOGY:
        return result(StructureReductionKernelBindingStatus.INVALID, plan, issues=("TEMPORARY_LOCAL_BRANCH_LOGIC_LAYER_MISMATCH",))

    branches: list[ReductionBranch] = []
    if has_non_decisional:
        branches.append(ReductionBranch.NON_DECISIONAL)
    else:
        if has_temporary:
            branches.append(ReductionBranch.TEMPORARY_LOCAL_ONTOLOGY)
        if has_multi:
            branches.append(ReductionBranch.MULTI_STRUCTURE)
        if not branches:
            branches.append(ReductionBranch.STANDARD)

    decisions: list[ReductionBranchDecision] = []
    anchors: dict[ReductionBranch, ReductionAnchor] = {}
    for branch in branches:
        branch_anchor = replace(anchor, requested_branch=branch)
        decision = select_reduction_branch(branch_anchor)
        decisions.append(decision)
        anchors[branch] = branch_anchor
    denied = tuple(issue for decision in decisions if not decision.allowed for issue in decision.issues)
    if denied:
        return result(
            StructureReductionKernelBindingStatus.INVALID, plan,
            decisions=tuple(decisions), issues=denied,
        )

    primary = branches[0]
    primary_anchor = anchors[primary]
    try:
        meta_logic = bind_reduction_branch_meta_logic(
            base_meta_logic, primary_anchor, decisions[0],
        )
    except (TypeError, ValueError) as exc:
        return result(
            StructureReductionKernelBindingStatus.INVALID, plan,
            primary=primary, decisions=tuple(decisions), primary_anchor=primary_anchor,
            issues=(str(exc),),
        )
    return result(
        StructureReductionKernelBindingStatus.BOUND, plan,
        primary=primary, decisions=tuple(decisions), primary_anchor=primary_anchor,
        meta=meta_logic,
    )



def apply_reduction_binding_to_nmind(
    nmind: Nmind,
    binding: StructureReductionKernelBinding,
) -> Nmind:
    """Apply a verified branch binding to an Nmind and preserve its audit trace."""
    if not isinstance(nmind, Nmind):
        raise TypeError("STRUCTURE_REDUCTION_NMIND_TYPE_INVALID")
    if not isinstance(binding, StructureReductionKernelBinding):
        raise TypeError("STRUCTURE_REDUCTION_BINDING_TYPE_INVALID")
    if (
        binding.status is not StructureReductionKernelBindingStatus.BOUND
        or binding.meta_logic_context is None
        or binding.primary_anchor is None
        or binding.primary_branch is None
        or not binding.branch_decisions
        or any(not item.allowed for item in binding.branch_decisions)
    ):
        raise ValueError("STRUCTURE_REDUCTION_BINDING_NOT_APPLICABLE")
    if not (
        nmind.target_contract.scope_id == binding.scope_id
        and nmind.target_contract.target_ref == binding.primary_anchor.target_ref
        and binding.primary_anchor.scope_id == binding.scope_id
        and any(item.branch is binding.primary_branch for item in binding.branch_decisions)
    ):
        raise ValueError("STRUCTURE_REDUCTION_BINDING_NMIND_TARGET_MISMATCH")

    binding_digest = binding.binding_digest
    digests = (binding.preclassification_digest, binding.plan_digest, binding_digest)
    if any(len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value) for value in digests):
        raise ValueError("STRUCTURE_REDUCTION_BINDING_DIGEST_INVALID")
    for event in nmind.trace:
        if event.get("event") == "STRUCTURE_REDUCTION_BRANCH_BINDING":
            if event.get("plan_digest") == binding.plan_digest:
                if event.get("binding_digest") == binding_digest:
                    return nmind
                raise ValueError("STRUCTURE_REDUCTION_BINDING_REPLAY_CONFLICT")

    trace_event = {
        "event": "STRUCTURE_REDUCTION_BRANCH_BINDING",
        "binding_version": VERSION,
        "preclassification_digest": binding.preclassification_digest,
        "plan_digest": binding.plan_digest,
        "binding_digest": binding_digest,
        "scope_id": binding.scope_id,
        "primary_branch": binding.primary_branch.value,
        "branch_decisions": tuple(item.branch.value for item in binding.branch_decisions),
    }
    return replace(
        nmind,
        meta_logic=binding.meta_logic_context,
        trace=tuple(nmind.trace) + (trace_event,),
    )
