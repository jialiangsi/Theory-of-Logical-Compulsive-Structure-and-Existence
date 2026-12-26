from types import SimpleNamespace

from lcse_nextgen.structure_information_taxonomy import (
    StructureInformationAxisAssessment, StructureInformationAxisStatus,
    StructureInformationClassification, StructureInformationMetaClass,
    StructureInformationType, StructuralElement, StructuralElementAssessment,
    StructuralElementStatus,
)
from lcse_nextgen.structure_preclassification import (
    CategoryLogicMode, CriterionMode, EcologicalMode, IdentityDynamicsMode,
    LogicProtocolMode, PreclassificationDimension, PreclassificationStatus,
    ReductionBranch, ReductionStep, StructurePreclassification,
    StructurePreclassificationAssessment, StructurePreclassificationEvaluationStatus,
    TemporalBindingMode, evaluate_structure_preclassification,
)


def _assessments(
    *, category=CategoryLogicMode.ORDINARY_A_NOT_A,
    identity=IdentityDynamicsMode.STATIC,
    temporal=TemporalBindingMode.NON_TEMPORAL,
    criterion=CriterionMode.CONVENTIONAL_STANDARD,
    ecology=EcologicalMode.SINGLE_STRUCTURE,
    unknown_dimension=None,
    conflict_dimension=None,
):
    values = {
        PreclassificationDimension.CATEGORY_LOGIC: category.value,
        PreclassificationDimension.IDENTITY_DYNAMICS: identity.value,
        PreclassificationDimension.TEMPORAL_BINDING: temporal.value,
        PreclassificationDimension.CRITERION_MODE: criterion.value,
        PreclassificationDimension.ECOLOGICAL_MODE: ecology.value,
    }
    result = []
    for dimension in PreclassificationDimension:
        if dimension is unknown_dimension:
            result.append(StructurePreclassificationAssessment(
                dimension, PreclassificationStatus.UNKNOWN, reason_code="not-yet-determined",
                evidence_refs=(f"evidence:{dimension.value}",),
            ))
        elif dimension is conflict_dimension:
            enum_type = {
                PreclassificationDimension.CATEGORY_LOGIC: CategoryLogicMode,
                PreclassificationDimension.IDENTITY_DYNAMICS: IdentityDynamicsMode,
                PreclassificationDimension.TEMPORAL_BINDING: TemporalBindingMode,
                PreclassificationDimension.CRITERION_MODE: CriterionMode,
                PreclassificationDimension.ECOLOGICAL_MODE: EcologicalMode,
            }[dimension]
            candidates = tuple(sorted(item.value for item in tuple(enum_type)[:2]))
            result.append(StructurePreclassificationAssessment(
                dimension, PreclassificationStatus.CONFLICT,
                candidate_values=candidates, reason_code="conflicting-evidence",
                evidence_refs=(f"evidence:{dimension.value}",),
            ))
        else:
            result.append(StructurePreclassificationAssessment(
                dimension, PreclassificationStatus.CLASSIFIED, values[dimension],
                reason_code=f"classified:{dimension.value}",
                evidence_refs=(f"evidence:{dimension.value}",),
            ))
    return tuple(result)


def _preclassification(
    structures=("structure:one",), *, assessments=None,
    category=CategoryLogicMode.ORDINARY_A_NOT_A,
    ecology=EcologicalMode.SINGLE_STRUCTURE,
    scope_id="scope:one", claim_ref="claim:one", **kwargs,
):
    return StructurePreclassification.create(
        task_ref="task:one", scope_id=scope_id, claim_ref=claim_ref,
        structure_refs=tuple(structures),
        assessments=assessments or _assessments(category=category, ecology=ecology),
        **kwargs,
    )


def _scope(structures=("structure:one",), *, relation_constraints=(), temporary_contract=None,
           scope_id="scope:one", claim_ref="claim:one"):
    return SimpleNamespace(
        scope_id=scope_id, claim_ref=claim_ref, scope_digest="d" * 64,
        object_domain=SimpleNamespace(entries=tuple(
            SimpleNamespace(object_ref=ref) for ref in structures
        )),
        identity_target_refs=tuple(structures), target_ref=structures[0],
        relation_constraints=tuple(relation_constraints),
        time_window_ref="time-window:one",
        limiting_standard_ref="standard:one", application_range_ref="application:one",
        temporary_local_contract=temporary_contract,
    )


def _classification(structure_ref, *, identity=IdentityDynamicsMode.STATIC,
                    temporal=TemporalBindingMode.NON_TEMPORAL,
                    criterion=CriterionMode.CONVENTIONAL_STANDARD,
                    scope_digest="d" * 64):
    type_map = {
        IdentityDynamicsMode.STATIC: StructureInformationType.STATIC_STRUCTURE,
        IdentityDynamicsMode.DYNAMIC: StructureInformationType.DYNAMIC_SYSTEM,
    }
    temporal_map = {
        TemporalBindingMode.NON_TEMPORAL: StructureInformationType.NON_TEMPORAL,
        TemporalBindingMode.TEMPORALLY_BOUND: StructureInformationType.TEMPORALLY_BOUND,
    }
    criterion_map = {
        CriterionMode.CONVENTIONAL_STANDARD: StructureInformationType.STANDARD,
        CriterionMode.EMBEDDED_LOCAL_LIMIT_SCALE: StructureInformationType.EMBEDDED_LOCAL_LIMIT_SCALE,
        CriterionMode.PARADOX_CONFLICT: StructureInformationType.PARADOX_CONFLICT,
    }
    types = tuple(sorted((
        type_map[identity], temporal_map[temporal], criterion_map[criterion],
    ), key=lambda item: item.value))
    selected_axes = {
        StructureInformationMetaClass.TEMPORAL_DYNAMIC,
        StructureInformationMetaClass.COMPUTATION_ADAPTATION,
    }
    axes = tuple(
        StructureInformationAxisAssessment(
            meta, StructureInformationAxisStatus.CLASSIFIED if meta in selected_axes
            else StructureInformationAxisStatus.NOT_APPLICABLE,
            f"axis:{meta.value}",
            (f"evidence:axis:{meta.value}",),
        )
        for meta in StructureInformationMetaClass
    )
    elements = tuple(
        StructuralElementAssessment(
            element,
            StructuralElementStatus.REQUIRED if element is StructuralElement.BOUNDARY
            else StructuralElementStatus.IRRELEVANT,
            f"element:{element.value}",
            (f"evidence:element:{element.value}",) if element is StructuralElement.BOUNDARY else (),
        )
        for element in StructuralElement
    )
    return StructureInformationClassification(
        structure_ref, "task:one", scope_digest, types, axes, elements,
    )


def _evaluate(preclassification, scope, classifications):
    return evaluate_structure_preclassification(
        preclassification, scope_snapshot=scope,
        structure_information_classifications=classifications,
        preclassification_verifier=lambda ref, **context: True,
        evidence_verifier=lambda ref, **context: True,
        branch_contract_verifier=lambda ref, **context: True,
        participant_proof_verifier=lambda ref, **context: True,
    )


def test_five_preclassification_dimensions_select_existing_seven_step_reducer():
    pre = _preclassification()
    scope = _scope()
    result = _evaluate(pre, scope, (_classification("structure:one"),))
    assert result.status is StructurePreclassificationEvaluationStatus.DETERMINATE
    assert result.plan is not None
    assert result.plan.required_steps == tuple(ReductionStep)[:7]
    assert result.plan.branches == (ReductionBranch.STANDARD_SEVEN_STEP,)
    assert not result.plan.optional_relation_ecology
    assert result.plan.logic_protocol_mode is LogicProtocolMode.CLASSICAL_BINARY


def test_static_dynamic_and_temporal_axes_are_independent_and_cross_checked():
    assessments = _assessments(
        identity=IdentityDynamicsMode.DYNAMIC,
        temporal=TemporalBindingMode.TEMPORALLY_BOUND,
    )
    pre = _preclassification(assessments=assessments)
    scope = _scope()
    classification = _classification(
        "structure:one", identity=IdentityDynamicsMode.DYNAMIC,
        temporal=TemporalBindingMode.TEMPORALLY_BOUND,
    )
    result = _evaluate(pre, scope, (classification,))
    assert result.status is StructurePreclassificationEvaluationStatus.DETERMINATE
    assert result.plan.identity_dynamics_mode is IdentityDynamicsMode.DYNAMIC
    assert result.plan.temporal_binding_mode is TemporalBindingMode.TEMPORALLY_BOUND


def test_closed_binary_opposition_requires_two_structures_and_opposition_relation():
    relation = SimpleNamespace(
        constraint_ref="relation:opposition",
        relation_kind=SimpleNamespace(value="BINARY_OPPOSITION"),
        participant_refs=("structure:one", "structure:two"),
    )
    pre = _preclassification(
        ("structure:one", "structure:two"),
        category=CategoryLogicMode.CLOSED_BINARY_OPPOSITION,
        ecology=EcologicalMode.MULTI_STRUCTURE_SERIAL,
        participant_reduction_proof_bindings=(
            ("structure:one", "proof:one"), ("structure:two", "proof:two"),
        ),
        opposition_contract_ref="opposition-contract:one",
        relation_constraint_refs=("relation:opposition",),
    )
    scope = _scope(("structure:one", "structure:two"), relation_constraints=(relation,))
    classifications = (
        _classification("structure:one"), _classification("structure:two"),
    )
    result = _evaluate(pre, scope, classifications)
    assert result.status is StructurePreclassificationEvaluationStatus.DETERMINATE
    assert ReductionBranch.CLOSED_BINARY_DUAL_CORE in result.plan.branches
    assert result.plan.opposition_contract_ref == "opposition-contract:one"
    assert result.plan.participant_reduction_proof_bindings == (("structure:one", "proof:one"), ("structure:two", "proof:two"))
    assert ReductionBranch.MULTI_STRUCTURE_SERIAL in result.plan.branches
    assert result.plan.optional_relation_ecology


def test_multi_structure_synchronous_branch_requires_joint_contract_and_reducer():
    relation = SimpleNamespace(
        constraint_ref="relation:sync",
        relation_kind=SimpleNamespace(value="INTERACTION"),
        participant_refs=("structure:one", "structure:two"),
    )
    pre = _preclassification(
        ("structure:one", "structure:two"),
        ecology=EcologicalMode.MULTI_STRUCTURE_SYNCHRONOUS,
        synchronization_contract_ref="sync-contract:one",
        shared_semantic_base_ref="semantic-base:one",
        synchronous_reducer_ref="executor:sync-reducer:v1",
        relation_constraint_refs=("relation:sync",),
    )
    scope = _scope(("structure:one", "structure:two"), relation_constraints=(relation,))
    classifications = (_classification("structure:one"), _classification("structure:two"))
    result = _evaluate(pre, scope, classifications)
    assert result.status is StructurePreclassificationEvaluationStatus.DETERMINATE
    assert ReductionBranch.MULTI_STRUCTURE_SYNCHRONOUS in result.plan.branches
    assert result.plan.synchronization_contract_ref == "sync-contract:one"
    assert result.plan.shared_semantic_base_ref == "semantic-base:one"
    assert result.plan.synchronous_reducer_ref == "executor:sync-reducer:v1"
    assert result.plan.optional_relation_ecology


def test_serial_multi_structure_requires_independent_participant_proofs():
    pre = _preclassification(
        ("structure:one", "structure:two"),
        ecology=EcologicalMode.MULTI_STRUCTURE_SERIAL,
        participant_reduction_proof_bindings=(("structure:one", "proof:one"),),
    )
    assert "STRUCTURE_PRECLASSIFICATION_SERIAL_PARTICIPANT_PROOFS_REQUIRED" in pre.validate()


def test_unknown_and_conflict_preclassification_never_emit_a_reduction_plan():
    unknown = _preclassification(
        assessments=_assessments(unknown_dimension=PreclassificationDimension.IDENTITY_DYNAMICS),
    )
    conflict = _preclassification(
        assessments=_assessments(conflict_dimension=PreclassificationDimension.CRITERION_MODE),
    )
    scope = _scope()
    classification = (_classification("structure:one"),)
    unknown_result = _evaluate(unknown, scope, classification)
    conflict_result = _evaluate(conflict, scope, classification)
    assert unknown_result.status is StructurePreclassificationEvaluationStatus.UNKNOWN
    assert unknown_result.plan is None
    assert conflict_result.status is StructurePreclassificationEvaluationStatus.CONFLICT
    assert conflict_result.plan is None


def test_preclassification_type_mismatch_is_invalid_not_silently_accepted():
    pre = _preclassification()
    scope = _scope()
    classification = (_classification("structure:one", identity=IdentityDynamicsMode.DYNAMIC),)
    result = _evaluate(pre, scope, classification)
    assert result.status is StructurePreclassificationEvaluationStatus.INVALID
    assert any("STATIC_STRUCTURE" in item for item in result.invalid_refs)


def test_non_decisional_protocol_requires_explicit_trigger_and_disables_m3():
    pre = _preclassification(
        logic_protocol_mode=LogicProtocolMode.NON_DECISIONAL,
        protocol_trigger_refs=("trigger:non-decisional",),
    )
    plan = pre.derive_plan()
    assert plan is not None
    assert ReductionBranch.NON_DECISIONAL_M1_M2 in plan.branches
    assert plan.protocol_trigger_refs == ("trigger:non-decisional",)
    assert plan.m3_identity_checks_enabled
    assert not plan.m3_complement_exhaustiveness_enabled
    assert not plan.m3_decision_enabled


def test_temporary_local_ontology_branch_is_explicitly_bound_to_contract():
    pre = _preclassification(temporary_local_contract_ref="temporary-contract:one")
    plan = pre.derive_plan()
    assert ReductionBranch.TEMPORARY_LOCAL_ONTOLOGY in plan.branches
    assert plan.temporary_local_contract_ref == "temporary-contract:one"
    scope = _scope(temporary_contract=SimpleNamespace(contract_ref="temporary-contract:one"))
    result = _evaluate(pre, scope, (_classification("structure:one"),))
    assert result.status is StructurePreclassificationEvaluationStatus.DETERMINATE



def test_branch_executor_and_trigger_refs_must_be_independently_verified():
    relation = SimpleNamespace(
        constraint_ref="relation:sync",
        relation_kind=SimpleNamespace(value="INTERACTION"),
        participant_refs=("structure:one", "structure:two"),
    )
    pre = _preclassification(
        ("structure:one", "structure:two"),
        ecology=EcologicalMode.MULTI_STRUCTURE_SYNCHRONOUS,
        synchronization_contract_ref="sync-contract:one",
        shared_semantic_base_ref="semantic-base:one",
        synchronous_reducer_ref="executor:sync-reducer:v1",
        relation_constraint_refs=("relation:sync",),
    )
    result = evaluate_structure_preclassification(
        pre, scope_snapshot=_scope(("structure:one", "structure:two"), relation_constraints=(relation,)),
        structure_information_classifications=(
            _classification("structure:one"), _classification("structure:two"),
        ),
        preclassification_verifier=lambda ref, **context: True,
        evidence_verifier=lambda ref, **context: True,
        branch_contract_verifier=lambda ref, **context: ref != "executor:sync-reducer:v1",
    )
    assert result.status is StructurePreclassificationEvaluationStatus.INVALID
    assert "trigger:executor:sync-reducer:v1" in result.invalid_refs



def test_serial_participant_reduction_proofs_use_their_own_verifier():
    pre = _preclassification(
        ("structure:one", "structure:two"),
        ecology=EcologicalMode.MULTI_STRUCTURE_SERIAL,
        participant_reduction_proof_bindings=(
            ("structure:one", "proof:one"), ("structure:two", "proof:two"),
        ),
    )
    result = evaluate_structure_preclassification(
        pre, scope_snapshot=_scope(("structure:one", "structure:two")),
        structure_information_classifications=(
            _classification("structure:one"), _classification("structure:two"),
        ),
        preclassification_verifier=lambda ref, **context: True,
        evidence_verifier=lambda ref, **context: True,
        branch_contract_verifier=lambda ref, **context: True,
        participant_proof_verifier=lambda ref, **context: ref in {"proof:one", "proof:two"},
    )
    assert result.status is StructurePreclassificationEvaluationStatus.DETERMINATE
    assert result.plan.participant_proof_refs == ("proof:one", "proof:two")
    assert not set(result.plan.participant_proof_refs).intersection(result.plan.trigger_refs)
    assert result.verified_participant_proof_refs == ("proof:one", "proof:two")



def test_paradox_branch_remains_unsupported_until_typed_protocol_exists():
    pre = _preclassification(
        assessments=_assessments(criterion=CriterionMode.PARADOX_CONFLICT),
        paradox_trigger_refs=("trigger:paradox:one",),
    )
    result = _evaluate(
        pre, _scope(),
        (_classification("structure:one", criterion=CriterionMode.PARADOX_CONFLICT),),
    )
    assert result.status is StructurePreclassificationEvaluationStatus.UNSUPPORTED
    assert result.plan is None
    assert result.unsupported_refs == ("branch:PARADOX_PROTOCOL_NOT_IMPLEMENTED",)



def test_verified_standard_plan_binds_to_existing_meta_logic_kernel():
    from lcse_nextgen.locality import LogicLayer, ReductionAnchor, ReductionBranch
    from lcse_nextgen.model import CheckStatus, MetaLogicContext, ProtocolMode, StructureDynamics, TemporalBinding
    from lcse_nextgen.structure_reduction_branch_adapter import (
        StructureReductionKernelBindingStatus, bind_structure_reduction_plan,
    )

    pre = _preclassification()
    evaluation = _evaluate(pre, _scope(), (_classification("structure:one"),))
    anchor = ReductionAnchor(
        target_ref="structure:one", semantic_base_ref="semantic:base:v1",
        scope_id=pre.scope_id, semantic_version="sem:v1", logic_layer=LogicLayer.ONTOLOGICAL,
        step1_complete=True, stable_reference=True,
        m1_status=CheckStatus.PASS, m2_status=CheckStatus.PASS, m3_status=CheckStatus.PASS,
        dynamics=StructureDynamics.STATIC, temporal_binding=TemporalBinding.NON_TEMPORAL,
    )
    binding = bind_structure_reduction_plan(pre, evaluation, anchor, MetaLogicContext(*([CheckStatus.UNKNOWN] * 13)))
    assert binding.status is StructureReductionKernelBindingStatus.BOUND
    assert binding.primary_branch is ReductionBranch.STANDARD
    assert binding.meta_logic_context.protocol_mode is ProtocolMode.CLASSICAL_BIVALENT
    assert len(binding.binding_digest) == 64


def test_non_decisional_plan_preserves_m3_identity_but_disables_complement_exhaustiveness():
    from lcse_nextgen.locality import LogicLayer, ReductionAnchor, ReductionBranch
    from lcse_nextgen.model import CheckStatus, MetaLogicContext, ProtocolMode, StructureDynamics, TemporalBinding
    from lcse_nextgen.structure_preclassification import LogicProtocolMode
    from lcse_nextgen.structure_reduction_branch_adapter import (
        StructureReductionKernelBindingStatus, bind_structure_reduction_plan,
    )

    pre = _preclassification(
        logic_protocol_mode=LogicProtocolMode.NON_DECISIONAL,
        protocol_trigger_refs=("trigger:non-decisional",),
    )
    evaluation = _evaluate(pre, _scope(), (_classification("structure:one"),))
    anchor = ReductionAnchor(
        target_ref="structure:one", semantic_base_ref="semantic:base:v1",
        scope_id=pre.scope_id, semantic_version="sem:v1", logic_layer=LogicLayer.ONTOLOGICAL,
        step1_complete=True, stable_reference=True, target_identity_only=True,
        requires_complement_exhaustiveness=False,
        m1_status=CheckStatus.PASS, m2_status=CheckStatus.PASS, m3_status=CheckStatus.PASS,
        dynamics=StructureDynamics.STATIC, temporal_binding=TemporalBinding.NON_TEMPORAL,
    )
    binding = bind_structure_reduction_plan(pre, evaluation, anchor, MetaLogicContext(*([CheckStatus.UNKNOWN] * 13)))
    assert binding.status is StructureReductionKernelBindingStatus.BOUND
    assert binding.primary_branch is ReductionBranch.NON_DECISIONAL
    assert binding.meta_logic_context.protocol_mode is ProtocolMode.NON_JUDGMENTAL_SINGLE_STRUCTURE
    assert binding.meta_logic_context.m3_identity_check is CheckStatus.PASS
    assert binding.meta_logic_context.m3_complement_exhaustiveness is CheckStatus.UNKNOWN


def test_temporary_local_and_multi_structure_branches_are_independently_checked():
    from lcse_nextgen.locality import LogicLayer, ReductionAnchor
    from lcse_nextgen.model import CheckStatus, MetaLogicContext, StructureDynamics, TemporalBinding
    from lcse_nextgen.structure_preclassification import EcologicalMode
    from lcse_nextgen.structure_reduction_branch_adapter import (
        StructureReductionKernelBindingStatus, bind_structure_reduction_plan,
    )

    pre = _preclassification(
        ("structure:one", "structure:two"),
        ecology=EcologicalMode.MULTI_STRUCTURE_SERIAL,
        temporary_local_contract_ref="temporary-contract:one",
        participant_reduction_proof_bindings=(
            ("structure:one", "proof:one"), ("structure:two", "proof:two"),
        ),
        relation_constraint_refs=("relation:one",),
    )
    relation = SimpleNamespace(
        constraint_ref="relation:one",
        relation_kind=SimpleNamespace(value="INTERACTION"),
        participant_refs=("structure:one", "structure:two"),
    )
    scope = _scope(
        ("structure:one", "structure:two"), relation_constraints=(relation,),
        temporary_contract=SimpleNamespace(contract_ref="temporary-contract:one"),
    )
    evaluation = _evaluate(
        pre, scope,
        (_classification("structure:one"), _classification("structure:two")),
    )
    anchor = ReductionAnchor(
        target_ref="structure:one", semantic_base_ref="semantic:base:v1",
        scope_id=pre.scope_id, semantic_version="sem:v1", logic_layer=LogicLayer.LOCAL_ONTOLOGY,
        step1_complete=True, steps1_to3_complete=True, stable_reference=True,
        m1_status=CheckStatus.PASS, m2_status=CheckStatus.PASS, m3_status=CheckStatus.PASS,
        objective_observation_limit_ref="limit:one",
        maximum_converged_boundary_ref="boundary:one",
        falsifiability_refs=("falsifiability:one",),
        update_policy_ref="update-policy:one",
        participant_structure_refs=("structure:one", "structure:two"),
        participants_independently_locked=True,
        necessary_relation_evidence_refs=("relation-evidence:one",),
        dynamics=StructureDynamics.STATIC, temporal_binding=TemporalBinding.NON_TEMPORAL,
    )
    binding = bind_structure_reduction_plan(pre, evaluation, anchor, MetaLogicContext(*([CheckStatus.UNKNOWN] * 13)))
    assert binding.status is StructureReductionKernelBindingStatus.BOUND
    assert len(binding.branch_decisions) == 2
    assert {item.branch.value for item in binding.branch_decisions} == {
        "TEMPORARY_LOCAL_ONTOLOGY", "MULTI_STRUCTURE",
    }


def test_non_decisional_plus_complement_branch_composition_is_not_assumed():
    from lcse_nextgen.locality import LogicLayer, ReductionAnchor
    from lcse_nextgen.model import CheckStatus, MetaLogicContext, StructureDynamics, TemporalBinding
    from lcse_nextgen.structure_preclassification import EcologicalMode, LogicProtocolMode
    from lcse_nextgen.structure_reduction_branch_adapter import (
        StructureReductionKernelBindingStatus, bind_structure_reduction_plan,
    )

    pre = _preclassification(
        ("structure:one", "structure:two"),
        ecology=EcologicalMode.MULTI_STRUCTURE_SERIAL,
        logic_protocol_mode=LogicProtocolMode.NON_DECISIONAL,
        protocol_trigger_refs=("trigger:non-decisional",),
        participant_reduction_proof_bindings=(
            ("structure:one", "proof:one"), ("structure:two", "proof:two"),
        ),
        relation_constraint_refs=("relation:one",),
    )
    relation = SimpleNamespace(
        constraint_ref="relation:one",
        relation_kind=SimpleNamespace(value="INTERACTION"),
        participant_refs=("structure:one", "structure:two"),
    )
    scope = _scope(("structure:one", "structure:two"), relation_constraints=(relation,))
    evaluation = _evaluate(
        pre, scope,
        (_classification("structure:one"), _classification("structure:two")),
    )
    anchor = ReductionAnchor(
        target_ref="structure:one", semantic_base_ref="semantic:base:v1",
        scope_id=pre.scope_id, semantic_version="sem:v1", logic_layer=LogicLayer.ONTOLOGICAL,
        step1_complete=True, stable_reference=True, target_identity_only=True,
        requires_complement_exhaustiveness=False,
        m1_status=CheckStatus.PASS, m2_status=CheckStatus.PASS, m3_status=CheckStatus.PASS,
        participant_structure_refs=("structure:one", "structure:two"),
        participants_independently_locked=True,
        necessary_relation_evidence_refs=("relation-evidence:one",),
        dynamics=StructureDynamics.STATIC, temporal_binding=TemporalBinding.NON_TEMPORAL,
    )
    binding = bind_structure_reduction_plan(pre, evaluation, anchor, MetaLogicContext(*([CheckStatus.UNKNOWN] * 13)))
    assert binding.status is StructureReductionKernelBindingStatus.UNSUPPORTED
    assert "NON_DECISIONAL_SPECIAL_BRANCH_COMPOSITION_NOT_FORMALIZED" in binding.issues



def test_branch_binding_never_overrides_base_meta_logic_failure():
    from lcse_nextgen.locality import LogicLayer, ReductionAnchor
    from lcse_nextgen.model import CheckStatus, MetaLogicContext, StructureDynamics, TemporalBinding
    from lcse_nextgen.structure_reduction_branch_adapter import (
        StructureReductionKernelBindingStatus, bind_structure_reduction_plan,
    )

    pre = _preclassification()
    evaluation = _evaluate(pre, _scope(), (_classification("structure:one"),))
    anchor = ReductionAnchor(
        target_ref="structure:one", semantic_base_ref="semantic:base:v1",
        scope_id=pre.scope_id, semantic_version="sem:v1", logic_layer=LogicLayer.ONTOLOGICAL,
        step1_complete=True, stable_reference=True,
        m1_status=CheckStatus.PASS, m2_status=CheckStatus.PASS, m3_status=CheckStatus.PASS,
        dynamics=StructureDynamics.STATIC, temporal_binding=TemporalBinding.NON_TEMPORAL,
    )
    base = MetaLogicContext(*([CheckStatus.PASS] * 13), m1_identity=CheckStatus.FAIL)
    binding = bind_structure_reduction_plan(pre, evaluation, anchor, base)
    assert binding.status is StructureReductionKernelBindingStatus.INVALID
    assert "BASE_META_LOGIC_M1_FAILURE_CANNOT_BE_OVERRIDDEN" in binding.issues
