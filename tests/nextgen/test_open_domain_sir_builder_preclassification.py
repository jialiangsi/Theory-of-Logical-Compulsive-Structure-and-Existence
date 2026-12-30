from types import SimpleNamespace

import pytest

from lcse_nextgen.open_domain_sir_builder import OpenDomainSIRBuilder


def _binding_context(*, with_trace=True):
    event = {
        "event": "STRUCTURE_REDUCTION_BRANCH_BINDING",
        "preclassification_digest": "a" * 64,
        "plan_digest": "b" * 64,
        "binding_digest": "c" * 64,
        "scope_id": "scope:alpha",
        "primary_branch": "STANDARD",
        "branch_decisions": ("STANDARD",),
    }
    node = SimpleNamespace(
        target_contract=SimpleNamespace(target_ref="structure:alpha"),
        trace=(event,) if with_trace else (),
        meta_logic=SimpleNamespace(
            protocol_mode=SimpleNamespace(value="CLASSICAL_BIVALENT"),
            special_branch_ref="",
            target_identity_only=False,
            requires_complement_exhaustiveness=True,
            protocol_switch_anchored=False,
            protocol_switch_scope_ref="",
            m1_identity=SimpleNamespace(value="PASS"),
            m2_noncontradiction=SimpleNamespace(value="PASS"),
            m3_identity_check=SimpleNamespace(value="PASS"),
            m3_complement_exhaustiveness=SimpleNamespace(value="PASS"),
        ),
    )
    context = SimpleNamespace(think_graph=SimpleNamespace(nodes=(node,)))
    plan = SimpleNamespace(
        preclassification_digest="a" * 64,
        plan_digest="b" * 64,
        structure_refs=("structure:alpha",),
        branches=(SimpleNamespace(value="STANDARD_SEVEN_STEP"),),
        logic_protocol_mode=SimpleNamespace(value="CLASSICAL_BINARY"),
    )
    build_input = SimpleNamespace(
        scope_snapshot=SimpleNamespace(target_ref="structure:alpha"),
        result=SimpleNamespace(scope_id="scope:alpha"),
        structure_reduction_plan=plan,
    )
    return context, build_input


def test_sir_builder_requires_plan_bound_to_target_nmind_trace():
    context, build_input = _binding_context()
    OpenDomainSIRBuilder._validate_reduction_plan_binding(context, build_input)


def test_sir_builder_rejects_unbound_or_missing_nmind_branch_trace():
    context, build_input = _binding_context(with_trace=False)
    with pytest.raises(
        ValueError,
        match="OPEN_DOMAIN_SIR_REDUCTION_PLAN_BINDING_TRACE_MISSING_OR_DUPLICATE",
    ):
        OpenDomainSIRBuilder._validate_reduction_plan_binding(context, build_input)


def test_sir_builder_rejects_branch_binding_for_another_target():
    context, build_input = _binding_context()
    build_input.scope_snapshot.target_ref = "structure:other"
    with pytest.raises(
        ValueError,
        match="OPEN_DOMAIN_SIR_REDUCTION_PLAN_TARGET_NOT_PARTICIPANT",
    ):
        OpenDomainSIRBuilder._validate_reduction_plan_binding(context, build_input)



def test_sir_builder_accepts_only_matching_non_decisional_meta_logic():
    context, build_input = _binding_context()
    node = context.think_graph.nodes[0]
    event = dict(node.trace[0])
    event.update(
        primary_branch="NON_DECISIONAL",
        branch_decisions=("NON_DECISIONAL",),
    )
    node.trace = (event,)
    node.meta_logic = SimpleNamespace(
        protocol_mode=SimpleNamespace(value="NON_JUDGMENTAL_SINGLE_STRUCTURE"),
        special_branch_ref="NON_DECISIONAL_SINGLE_STRUCTURE_ADAPTATION:scope:alpha",
        target_identity_only=True,
        requires_complement_exhaustiveness=False,
        protocol_switch_anchored=True,
        protocol_switch_scope_ref="scope:alpha",
        m1_identity=SimpleNamespace(value="PASS"),
        m2_noncontradiction=SimpleNamespace(value="PASS"),
        m3_identity_check=SimpleNamespace(value="PASS"),
        m3_complement_exhaustiveness=SimpleNamespace(value="UNKNOWN"),
    )
    build_input.structure_reduction_plan.branches = (
        SimpleNamespace(value="NON_DECISIONAL_M1_M2"),
    )
    build_input.structure_reduction_plan.logic_protocol_mode = SimpleNamespace(value="NON_DECISIONAL")
    OpenDomainSIRBuilder._validate_reduction_plan_binding(context, build_input)


def test_sir_builder_maps_orthogonal_temporary_and_multi_branches():
    context, build_input = _binding_context()
    node = context.think_graph.nodes[0]
    event = dict(node.trace[0])
    event.update(
        primary_branch="TEMPORARY_LOCAL_ONTOLOGY",
        branch_decisions=("TEMPORARY_LOCAL_ONTOLOGY", "MULTI_STRUCTURE"),
    )
    node.trace = (event,)
    build_input.structure_reduction_plan.branches = (
        SimpleNamespace(value="TEMPORARY_LOCAL_ONTOLOGY"),
        SimpleNamespace(value="MULTI_STRUCTURE_SERIAL"),
    )
    OpenDomainSIRBuilder._validate_reduction_plan_binding(context, build_input)


def test_sir_builder_rejects_unimplemented_paradox_branch():
    context, build_input = _binding_context()
    build_input.structure_reduction_plan.branches = (
        SimpleNamespace(value="PARADOX_CONFLICT"),
    )
    with pytest.raises(
        ValueError,
        match="OPEN_DOMAIN_SIR_REDUCTION_PLAN_BRANCH_UNSUPPORTED",
    ):
        OpenDomainSIRBuilder._validate_reduction_plan_binding(context, build_input)

def test_sir_handoff_requires_a_satisfied_relation_gate():
    scope = SimpleNamespace(relation_constraints=(object(),))
    result = SimpleNamespace(
        relation_value="TRUE",
        relation_graph_digest="a" * 64,
        relation_evaluation_digest="b" * 64,
    )
    OpenDomainSIRBuilder._validate_relation_gate_binding(scope, result)


def test_sir_handoff_rejects_unknown_or_conflicting_relation_gate():
    scope = SimpleNamespace(relation_constraints=(object(),))
    for value in ("UNKNOWN", "CONFLICT", "FALSE", "NOT_REQUIRED"):
        result = SimpleNamespace(
            relation_value=value,
            relation_graph_digest="a" * 64,
            relation_evaluation_digest="b" * 64,
        )
        with pytest.raises(
            ValueError, match="OPEN_DOMAIN_SIR_RELATION_GATE_NOT_SATISFIED",
        ):
            OpenDomainSIRBuilder._validate_relation_gate_binding(scope, result)


def test_sir_handoff_rejects_missing_relation_gate_digest():
    scope = SimpleNamespace(relation_constraints=(object(),))
    result = SimpleNamespace(
        relation_value="TRUE",
        relation_graph_digest="a" * 64,
        relation_evaluation_digest="",
    )
    with pytest.raises(
        ValueError, match="OPEN_DOMAIN_SIR_RELATION_GATE_BINDING_INVALID",
    ):
        OpenDomainSIRBuilder._validate_relation_gate_binding(scope, result)


def test_sir_handoff_does_not_require_relation_gate_when_scope_has_none():
    scope = SimpleNamespace(relation_constraints=())
    result = SimpleNamespace(
        relation_value="NOT_REQUIRED",
        relation_graph_digest="",
        relation_evaluation_digest="",
    )
    OpenDomainSIRBuilder._validate_relation_gate_binding(scope, result)
