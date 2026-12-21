from dataclasses import replace
import json

import pytest

from lcse_nextgen.locality import (
    ComputationState, ClosureState, Dependency, DependencyState, LocalScope, LocalProofRecord,
    ParadoxTrigger, PresentationKind, ProofImpactKind, ProofKind, ReductionAnchor,
    ReductionBranch, LogicLayer, StructureDynamics, TemporalBinding,
    ScopeExpansionDelta, assess_proof_impact, present_local_result, select_reduction_branch,
    bind_reduction_branch_meta_logic,
)
from lcse_nextgen.model import CheckStatus, MetaLogicContext, ProtocolMode


def scope(**changes):
    base = LocalScope("tenant-a:local", "target:1", "anchor:1", "universe:snapshot:1",
        "goal:1", "sem:1", "rules:1", "evidence:snapshot:1", "precision:exact",
        ("assumption:bounded-observation",))
    return replace(base, **changes)


def dependency(ref, state=DependencyState.CONFIRMED, *, critical=True, evidence=()):
    return Dependency(ref, state, critical, tuple(evidence))


def proof(**changes):
    base = LocalProofRecord("proof:1", scope(), ProofKind.INSTANCE,
        ("dep:identity",), ("evidence:1",), ("assumption:bounded-observation",),
        "a"*64, "checker:1")
    return replace(base, **changes)


def anchor(branch, **changes):
    base = ReductionAnchor("target:1", "semantic-base:1", "tenant-a:scope", "sem:1",
        LogicLayer.ONTOLOGICAL, requested_branch=branch, step1_complete=True,
        steps1_to3_complete=True, stable_reference=True,
        m1_status=CheckStatus.PASS, m2_status=CheckStatus.PASS, m3_status=CheckStatus.PASS)
    return replace(base, **changes)


def test_local_presentation_is_deterministic_and_scope_bounded():
    s = scope()
    deps = (dependency("dep:identity"), dependency("dep:relation", evidence=("e:1",)))
    a = present_local_result(s, deps, payload={"result":"ok"})
    b = present_local_result(s, deps, payload={"result":"ok"})
    assert a == b
    assert a.kind is PresentationKind.LOCAL_STRUCTURE
    assert a.applicable_only_within_scope
    assert a.status == "RESULT_AVAILABLE_WITHIN_DECLARED_SCOPE"


def test_unknown_dependency_is_incomplete_not_false():
    result = present_local_result(scope(), (dependency("dep:unknown", DependencyState.UNKNOWN),))
    assert result.kind is PresentationKind.INCOMPLETE
    assert result.missing_dependencies == ("dep:unknown",)
    assert not result.invalid_dependencies


def test_conflicting_dependency_has_its_own_presentation():
    result = present_local_result(scope(), (dependency("dep:conflict", DependencyState.CONFLICT),))
    assert result.kind is PresentationKind.CONFLICT
    assert result.conflicting_dependencies == ("dep:conflict",)


def test_noncritical_unknown_does_not_block_local_result():
    result = present_local_result(scope(), (dependency("dep:noise", DependencyState.UNKNOWN, critical=False),))
    assert result.kind is PresentationKind.LOCAL_STRUCTURE


@pytest.mark.parametrize(("state","kind"), [
    (ComputationState.RESOURCE_LIMIT, PresentationKind.RESOURCE_LIMIT),
    (ComputationState.UNDECIDABLE, PresentationKind.UNDECIDABLE),
    (ComputationState.OUT_OF_SCOPE, PresentationKind.OUT_OF_SCOPE),
    (ComputationState.INVALID, PresentationKind.INVALID),
])
def test_non_success_computation_states_are_not_collapsed(state, kind):
    result = present_local_result(scope(), (dependency("dep:1"),), computation_state=state)
    assert result.kind is kind


def test_invalid_dependency_is_fail_closed():
    result = present_local_result(scope(), (dependency("dep:bad", DependencyState.INVALID),))
    assert result.kind is PresentationKind.INVALID
    assert result.invalid_dependencies == ("dep:bad",)


def test_invalid_scope_has_invalid_presentation():
    result = present_local_result(replace(scope(), target_ref=""), ())
    assert result.kind is PresentationKind.INVALID


def test_evidence_snapshot_and_semantic_version_change_scope_digest():
    first = scope()
    second = replace(first, evidence_snapshot_digest="evidence:snapshot:2")
    assert first.scope_digest != second.scope_digest


def test_new_object_preserves_old_instance_proof_only_within_old_scope():
    p = proof()
    delta = ScopeExpansionDelta(scope(universe_ref="universe:snapshot:2"),
        added_object_refs=("object:new",))
    impact = assess_proof_impact(p, delta)
    assert impact.impact is ProofImpactKind.PRESERVED_OLD_SCOPE_ONLY
    assert impact.new_instance_validation_required


def test_parameterized_proof_requires_new_instance_check_after_domain_expansion():
    p = proof(proof_kind=ProofKind.PARAMETERIZED, parameter_domain_ref="domain:bounded")
    delta = ScopeExpansionDelta(scope(universe_ref="universe:snapshot:2"),
        added_object_refs=("object:new",))
    impact = assess_proof_impact(p, delta)
    assert impact.impact is ProofImpactKind.PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK
    assert impact.new_instance_validation_required


def test_changed_rule_or_semantics_invalidates_proof():
    p = proof()
    rule_delta = ScopeExpansionDelta(scope(rule_version="rules:2"), rules_changed=True)
    sem_delta = ScopeExpansionDelta(scope(semantic_version="sem:2"), semantic_version_changed=True)
    rule_impact = assess_proof_impact(p, rule_delta)
    sem_impact = assess_proof_impact(p, sem_delta)
    assert rule_impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert sem_impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert rule_impact.historical_proof_retained and rule_impact.new_instance_validation_required


def test_changed_dependency_evidence_or_assumption_invalidates_proof():
    p = proof()
    assert assess_proof_impact(p, ScopeExpansionDelta(scope(),
        changed_dependency_refs=("dep:identity",))).impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert assess_proof_impact(p, ScopeExpansionDelta(scope(),
        revoked_evidence_refs=("evidence:1",))).impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert assess_proof_impact(p, ScopeExpansionDelta(scope(),
        changed_assumption_refs=("assumption:bounded-observation",))).impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE


def test_proof_cannot_be_silently_moved_to_another_scope_identity():
    with pytest.raises(ValueError, match="SCOPE_ID_CANNOT_CHANGE"):
        assess_proof_impact(proof(), ScopeExpansionDelta(scope(scope_id="tenant-b:local")))


def test_standard_branch_requires_all_three_axiom_checks():
    decision = select_reduction_branch(anchor(ReductionBranch.STANDARD))
    assert decision.allowed
    assert decision.m1_enforced and decision.m2_enforced
    assert decision.m3_identity_checks_enforced and decision.m3_complement_exhaustiveness_enforced
    denied = select_reduction_branch(anchor(ReductionBranch.STANDARD, m3_status=CheckStatus.UNKNOWN))
    assert not denied.allowed


def test_temporary_local_branch_requires_observable_limit_falsifiability_and_update_policy():
    valid = anchor(ReductionBranch.TEMPORARY_LOCAL_ONTOLOGY, logic_layer=LogicLayer.LOCAL_ONTOLOGY,
        objective_observation_limit_ref="limit:observable:1",
        maximum_converged_boundary_ref="boundary:max:1",
        falsifiability_refs=("falsifier:1",), update_policy_ref="update:mandatory:1")
    assert select_reduction_branch(valid).allowed
    denied = select_reduction_branch(replace(valid, falsifiability_refs=()))
    assert not denied.allowed
    assert "TEMPORARY_LOCAL_BRANCH_BOUNDARY_FALSIFIABILITY_AND_UPDATE_REQUIRED" in denied.issues


def test_non_decisional_branch_only_limits_m3_complement_exhaustiveness():
    valid = anchor(ReductionBranch.NON_DECISIONAL,
        target_identity_only=True, requires_complement_exhaustiveness=False)
    decision = select_reduction_branch(valid)
    assert decision.allowed
    assert decision.m1_enforced and decision.m2_enforced
    assert decision.m3_identity_checks_enforced
    assert not decision.m3_complement_exhaustiveness_enforced
    denied = select_reduction_branch(replace(valid, m3_status=CheckStatus.FAIL))
    assert not denied.allowed


def test_non_decisional_branch_cannot_be_used_for_complement_classification():
    valid = anchor(ReductionBranch.NON_DECISIONAL,
        target_identity_only=True, requires_complement_exhaustiveness=True)
    assert not select_reduction_branch(valid).allowed


def test_paradox_branch_preserves_truth_values_and_requires_objective_trigger():
    valid = anchor(ReductionBranch.PARADOX_CONFLICT,
        paradox_trigger=ParadoxTrigger.SELF_REFERENCE,
        paradox_structure_refs=("cycle:1", "claim:1"))
    assert select_reduction_branch(valid).allowed
    assert not select_reduction_branch(replace(valid, truth_repair_requested=True)).allowed
    assert not select_reduction_branch(replace(valid, paradox_trigger=None)).allowed


def test_multi_structure_branch_requires_independent_locks_and_relation_evidence():
    valid = anchor(ReductionBranch.MULTI_STRUCTURE,
        participant_structure_refs=("structure:1", "structure:2"),
        participants_independently_locked=True,
        necessary_relation_evidence_refs=("relation:evidence:1",))
    assert select_reduction_branch(valid).allowed
    assert not select_reduction_branch(replace(valid, participants_independently_locked=False)).allowed
    assert not select_reduction_branch(replace(valid, necessary_relation_evidence_refs=())).allowed


def test_static_dynamic_and_temporal_non_temporal_axes_are_orthogonal():
    static_temporal = anchor(ReductionBranch.STANDARD,
        dynamics=StructureDynamics.STATIC, temporal_binding=TemporalBinding.TEMPORAL_BOUND)
    dynamic_nontemporal = anchor(ReductionBranch.STANDARD,
        dynamics=StructureDynamics.DYNAMIC, temporal_binding=TemporalBinding.NON_TEMPORAL)
    assert select_reduction_branch(static_temporal).allowed
    assert select_reduction_branch(dynamic_nontemporal).allowed


def test_special_branch_never_silently_activates_when_trigger_is_missing():
    decision = select_reduction_branch(anchor(ReductionBranch.TEMPORARY_LOCAL_ONTOLOGY))
    assert not decision.allowed
    assert decision.branch is ReductionBranch.TEMPORARY_LOCAL_ONTOLOGY


def test_non_decisional_branch_label_and_invalidation_boundaries_are_explicit():
    decision = select_reduction_branch(anchor(ReductionBranch.NON_DECISIONAL,
        target_identity_only=True, requires_complement_exhaustiveness=False))
    assert decision.mandatory_label == "NON_DECISIONAL_SINGLE_STRUCTURE_ADAPTATION"
    assert "COMPLEMENT_EXHAUSTIVENESS_REQUIRED" in decision.invalidation_conditions

def test_changed_scope_anchor_target_and_precision_do_not_reuse_old_proof():
    p = proof()
    changed = replace(scope(), anchor_ref="anchor:2", target_contract_ref="goal:2",
        precision_ref="precision:coarse")
    impact = assess_proof_impact(p, ScopeExpansionDelta(changed))
    assert impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert {"SCOPE_ANCHOR_CHANGED","TARGET_CONTRACT_CHANGED","STRUCTURAL_PRECISION_CHANGED"}.issubset(
        set(impact.invalidation_reasons))
    assert impact.historical_proof_retained and impact.new_instance_validation_required


def test_scope_delta_rejects_duplicate_and_malformed_change_references():
    p = proof()
    delta = ScopeExpansionDelta(scope(), added_object_refs=("x","x"))
    with pytest.raises(ValueError, match="SCOPE_DELTA_OBJECT_REF_DUPLICATE"):
        assess_proof_impact(p, delta)
    delta = ScopeExpansionDelta(scope(), rules_changed="yes")
    with pytest.raises(ValueError, match="CHANGE_FLAGS_INVALID"):
        assess_proof_impact(p, delta)

def test_local_presentation_rejects_noncanonical_payload_and_malformed_dependency():
    payload_result = present_local_result(scope(), (dependency("dep:1"),), payload={"bad": object()})
    assert payload_result.kind is PresentationKind.INVALID
    assert payload_result.status == "RESULT_PAYLOAD_NOT_CANONICAL_JSON"
    dependency_result = present_local_result(scope(), (object(),))
    assert dependency_result.kind is PresentationKind.INVALID

def test_admitted_non_decisional_reduction_branch_binds_into_operation_meta_logic():
    valid = anchor(ReductionBranch.NON_DECISIONAL,
        target_identity_only=True, requires_complement_exhaustiveness=False)
    decision = select_reduction_branch(valid)
    base = MetaLogicContext(
        reference=CheckStatus.PASS, scope=CheckStatus.PASS, well_formedness=CheckStatus.PASS,
        identity=CheckStatus.PASS, core_requirements=CheckStatus.PASS,
        category_boundary=CheckStatus.PASS, relation_validity=CheckStatus.PASS,
        operation_validity=CheckStatus.PASS, change_validity=CheckStatus.PASS,
        target_requirements=CheckStatus.PASS, correspondence=CheckStatus.PASS,
        evidence_status=CheckStatus.PASS, verification=CheckStatus.PASS)
    bound = bind_reduction_branch_meta_logic(base, valid, decision)
    assert bound.protocol_mode is ProtocolMode.NON_JUDGMENTAL_SINGLE_STRUCTURE
    assert bound.protocol_switch_anchored and bound.protocol_switch_scope_ref == valid.scope_id
    assert bound.target_identity_only and not bound.requires_complement_exhaustiveness
    assert bound.m1_identity is CheckStatus.PASS and bound.m2_noncontradiction is CheckStatus.PASS
    assert bound.m3_identity_check is CheckStatus.PASS
    assert bound.m3_complement_exhaustiveness is CheckStatus.UNKNOWN
    assert bound.special_branch_ref

def test_unadmitted_or_paradox_branch_cannot_be_bound_to_generic_operation_meta_logic():
    base = MetaLogicContext(
        reference=CheckStatus.PASS, scope=CheckStatus.PASS, well_formedness=CheckStatus.PASS,
        identity=CheckStatus.PASS, core_requirements=CheckStatus.PASS,
        category_boundary=CheckStatus.PASS, relation_validity=CheckStatus.PASS,
        operation_validity=CheckStatus.PASS, change_validity=CheckStatus.PASS,
        target_requirements=CheckStatus.PASS, correspondence=CheckStatus.PASS,
        evidence_status=CheckStatus.PASS, verification=CheckStatus.PASS)
    denied = anchor(ReductionBranch.NON_DECISIONAL)
    with pytest.raises(ValueError, match="NOT_ADMITTED"):
        bind_reduction_branch_meta_logic(base, denied, select_reduction_branch(denied))
    forged = replace(select_reduction_branch(denied), allowed=True, issues=())
    with pytest.raises(ValueError, match="NOT_REPRODUCIBLE"):
        bind_reduction_branch_meta_logic(base, denied, forged)
    paradox = anchor(ReductionBranch.PARADOX_CONFLICT,
        paradox_trigger=ParadoxTrigger.SELF_REFERENCE, paradox_structure_refs=("cycle:1",))
    with pytest.raises(ValueError, match="PARADOX_PROTOCOL_NOT_IMPLEMENTED"):
        bind_reduction_branch_meta_logic(base, paradox, select_reduction_branch(paradox))

def test_reduction_branch_guard_fails_closed_on_malformed_anchor_metadata():
    malformed = replace(anchor(ReductionBranch.STANDARD), requested_branch=["STANDARD"])
    decision = select_reduction_branch(malformed)
    assert not decision.allowed
    assert "REDUCTION_BRANCH_INVALID" in decision.issues
    with pytest.raises(TypeError, match="ANCHOR_TYPE_INVALID"):
        select_reduction_branch(object())


def test_local_presentation_distinguishes_dependency_closure_from_deterministic_closure():
    unknown = present_local_result(scope(), (dependency("dep:unknown", DependencyState.UNKNOWN),))
    conflict = present_local_result(scope(), (dependency("dep:conflict", DependencyState.CONFLICT),))
    complete = present_local_result(scope(), (dependency("dep:known"),))
    assert unknown.closure_state is ClosureState.CLOSED_WITH_UNKNOWN
    assert not unknown.deterministic_closure
    assert conflict.closure_state is ClosureState.CLOSED_WITH_CONFLICT
    assert not conflict.deterministic_closure
    assert complete.closure_state is ClosureState.CLOSED_DETERMINATE
    assert complete.deterministic_closure
    assert complete.critical_dependency_count == 1

def test_critical_dependency_cannot_be_marked_irrelevant():
    result = present_local_result(scope(), (
        dependency("dep:irrelevant", DependencyState.IRRELEVANT, critical=True),
    ))
    assert result.kind is PresentationKind.INVALID
    assert "CRITICAL_DEPENDENCY_CANNOT_BE_IRRELEVANT" in result.status
    assert result.closure_state is ClosureState.NOT_CLOSED_INVALID

def test_resource_limit_keeps_its_own_closed_boundary_state():
    result = present_local_result(scope(), (dependency("dep:known"),),
        computation_state=ComputationState.RESOURCE_LIMIT)
    assert result.kind is PresentationKind.RESOURCE_LIMIT
    assert result.closure_state is ClosureState.CLOSED_RESOURCE_LIMIT
    assert not result.deterministic_closure

def test_evidence_snapshot_change_invalidates_proof_for_new_scope():
    p = proof()
    delta = ScopeExpansionDelta(scope(evidence_snapshot_digest="evidence:snapshot:2"))
    impact = assess_proof_impact(p, delta)
    assert impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert "EVIDENCE_SNAPSHOT_CHANGED" in impact.invalidation_reasons

def test_universe_snapshot_change_without_object_delta_fails_closed():
    p = proof()
    delta = ScopeExpansionDelta(scope(universe_ref="universe:snapshot:2"))
    impact = assess_proof_impact(p, delta)
    assert impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert "UNIVERSE_SNAPSHOT_CHANGED_WITHOUT_OBJECT_DELTA" in impact.invalidation_reasons

def test_object_delta_without_new_universe_snapshot_fails_closed():
    p = proof()
    delta = ScopeExpansionDelta(scope(), added_object_refs=("object:new",))
    impact = assess_proof_impact(p, delta)
    assert impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert "OBJECT_DELTA_WITHOUT_UNIVERSE_SNAPSHOT_CHANGE" in impact.invalidation_reasons

def test_changed_evidence_reference_invalidates_dependent_proof():
    p = proof()
    delta = ScopeExpansionDelta(scope(evidence_snapshot_digest="evidence:snapshot:2"),
        changed_evidence_refs=("evidence:1",))
    impact = assess_proof_impact(p, delta)
    assert impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert "PROOF_EVIDENCE_CHANGED" in impact.invalidation_reasons

def test_unclassified_scope_change_is_not_silently_reused():
    p = proof()
    changed = scope(precision_ref="precision:custom-v2")
    # Precision changes are already classified explicitly; an otherwise unclassified
    # future scope field must not silently widen a proof.
    impact = assess_proof_impact(p, ScopeExpansionDelta(changed))
    assert impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert "STRUCTURAL_PRECISION_CHANGED" in impact.invalidation_reasons


def test_local_presentation_returns_canonical_determinate_payload():
    result = present_local_result(scope(), (dependency("dep:known"),),
        payload={"answer": 42}, result_kind=PresentationKind.DETERMINATE)
    assert result.kind is PresentationKind.DETERMINATE
    assert json.loads(result.payload_json) == {"answer": 42}
    assert len(result.payload_digest) == 64 and result.deterministic_closure

def test_local_presentation_supports_category_sets_and_candidate_sets():
    categories = present_local_result(scope(), (dependency("dep:known"),),
        payload=["A", "B"], result_kind=PresentationKind.CATEGORY_SET)
    candidates = present_local_result(scope(), (dependency("dep:known"),),
        payload=[{"candidate_id": "c1"}, {"candidate_id": "c2"}],
        result_kind=PresentationKind.CANDIDATES)
    assert categories.kind is PresentationKind.CATEGORY_SET
    assert json.loads(categories.payload_json) == ["A", "B"]
    assert candidates.kind is PresentationKind.CANDIDATES
    assert len(json.loads(candidates.payload_json)) == 2

def test_local_presentation_rejects_determinate_promotion_when_dependencies_unknown():
    result = present_local_result(scope(),
        (dependency("dep:unknown", DependencyState.UNKNOWN),),
        payload={"answer": 42}, result_kind=PresentationKind.DETERMINATE)
    assert result.kind is PresentationKind.INCOMPLETE
    assert not result.deterministic_closure

def test_local_presentation_rejects_empty_or_duplicate_candidate_sets():
    empty = present_local_result(scope(), (dependency("dep:known"),),
        payload=[], result_kind=PresentationKind.CANDIDATES)
    duplicate = present_local_result(scope(), (dependency("dep:known"),),
        payload=["A", "A"], result_kind=PresentationKind.CATEGORY_SET)
    assert empty.kind is PresentationKind.INVALID
    assert duplicate.kind is PresentationKind.INVALID
    assert duplicate.closure_state is ClosureState.NOT_CLOSED_INVALID

def test_out_of_scope_does_not_hide_invalid_critical_dependencies():
    result = present_local_result(scope(),
        (dependency("dep:bad", DependencyState.INVALID),),
        computation_state=ComputationState.OUT_OF_SCOPE)
    assert result.kind is PresentationKind.INVALID
