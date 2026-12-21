from dataclasses import replace

import pytest

from lcse_nextgen.dsl import canonical_hash, normalize
from lcse_nextgen.dsl_modal import (
    MODAL_PROFILE_VERSION, ModalFrame, ModalStatus, ModalWorld,
    evaluate_modal_program,
)
from lcse_nextgen.model import FourValue


SCHEMA = {
    "schema_ref": "schema:modal-test",
    "fields": {"active": "Bool"},
    "types": [],
    "relations": {},
    "sets": {},
}
ATOM = {"op": "EQ", "args": [
    {"field": "active"}, {"const": True, "type": "Bool"},
]}
PROGRAM = {
    "dsl_version": "LCSE-DSL/0.1.0",
    "semantic_version": "LCSE-SEM/0.1.0",
    "schema_ref": "schema:modal-test",
    "expr": {"op": "POSSIBLE", "arg": ATOM},
}


def world(ref, active, *, evidence=None):
    return ModalWorld(ref, {"active": active}, evidence=evidence or {})


def frame(*, active=(False, True), complete=True, closed=("w0", "w1"),
          edges=(("w0", "w1"),)):
    worlds = tuple(world("w" + str(i), value) for i, value in enumerate(active))
    return ModalFrame("frame:test", MODAL_PROFILE_VERSION, worlds, edges, complete, closed)


def program(expr):
    return {**PROGRAM, "expr": expr}


def test_possible_is_true_with_a_witness_even_when_frame_is_open():
    result = evaluate_modal_program(PROGRAM, SCHEMA,
        frame(complete=False, closed=()), "w0")
    assert result.value is FourValue.TRUE
    assert result.status is ModalStatus.EVALUATED_WITH_OPEN_FRAME
    assert result.open_modal_nodes == 1


def test_possible_is_false_only_with_complete_world_and_accessibility_sets():
    expr = {"op": "POSSIBLE", "arg": ATOM}
    result = evaluate_modal_program(program(expr), SCHEMA,
        frame(active=(False, False), complete=True), "w0")
    assert result.value is FourValue.FALSE
    assert result.status is ModalStatus.EVALUATED


def test_possible_without_witness_in_open_frame_is_unknown_not_false():
    result = evaluate_modal_program(program({"op": "POSSIBLE", "arg": ATOM}),
        SCHEMA, frame(active=(False, False), complete=False, closed=()), "w0")
    assert result.value is FourValue.UNKNOWN


def test_necessary_requires_closed_frame_for_positive_conclusion():
    expr = {"op": "NECESSARY", "arg": ATOM}
    open_frame = frame(active=(True, True), complete=False, closed=())
    closed_frame = frame(active=(True, True), complete=True)
    assert evaluate_modal_program(program(expr), SCHEMA, open_frame, "w0").value is FourValue.UNKNOWN
    assert evaluate_modal_program(program(expr), SCHEMA, closed_frame, "w0").value is FourValue.TRUE


def test_necessary_is_false_with_a_known_counterexample_even_in_open_frame():
    expr = {"op": "NECESSARY", "arg": ATOM}
    result = evaluate_modal_program(program(expr), SCHEMA,
        frame(active=(False, False), complete=False, closed=()), "w0")
    assert result.value is FourValue.FALSE
    assert result.status is ModalStatus.EVALUATED_WITH_OPEN_FRAME


def test_modal_empty_successor_set_obeys_closed_kripke_semantics():
    f = ModalFrame("empty", MODAL_PROFILE_VERSION, (world("w0", False),),
        (), True, ("w0",))
    possible = evaluate_modal_program(program({"op": "POSSIBLE", "arg": ATOM}),
        SCHEMA, f, "w0")
    necessary = evaluate_modal_program(program({"op": "NECESSARY", "arg": ATOM}),
        SCHEMA, f, "w0")
    assert possible.value is FourValue.FALSE
    assert necessary.value is FourValue.TRUE


def test_modal_four_value_conflict_is_not_collapsed():
    atom_hash = canonical_hash(normalize(PROGRAM, SCHEMA)["expr"]["arg"])
    conflict_world = world("w1", True, evidence={"facts": {
        atom_hash: {"supports": ["source:support"], "refutes": ["source:refute"]}
    }})
    f = ModalFrame("conflict", MODAL_PROFILE_VERSION,
        (world("w0", False), conflict_world), (("w0", "w1"),), True, ("w0", "w1"))
    result = evaluate_modal_program(PROGRAM, SCHEMA, f, "w0")
    assert result.value is FourValue.CONFLICT


def test_modal_nested_operators_evaluate_in_each_accessible_world():
    expr = {"op": "POSSIBLE", "arg": {"op": "NECESSARY", "arg": ATOM}}
    f = ModalFrame("nested", MODAL_PROFILE_VERSION,
        (world("w0", False), world("w1", True), world("w2", True)),
        (("w0", "w1"), ("w1", "w2")), True, ("w0", "w1", "w2"))
    result = evaluate_modal_program(program(expr), SCHEMA, f, "w0")
    assert result.value is FourValue.TRUE


def test_nonmodal_formula_does_not_require_complete_modal_frame():
    f = frame(complete=False, closed=())
    result = evaluate_modal_program(program(ATOM), SCHEMA, f, "w0")
    assert result.value is FourValue.FALSE
    assert result.status is ModalStatus.EVALUATED
    assert result.open_modal_nodes == 0


def test_modal_frame_digest_is_independent_of_world_and_edge_order():
    a = ModalFrame("same", MODAL_PROFILE_VERSION,
        (world("w0", False), world("w1", True)), (("w0", "w1"),),
        True, ("w0", "w1"))
    b = ModalFrame("same", MODAL_PROFILE_VERSION,
        (world("w1", True), world("w0", False)), (("w0", "w1"),),
        True, ("w1", "w0"))
    assert a.frame_digest == b.frame_digest


def test_modal_rejects_duplicate_worlds_unknown_edges_and_bad_closure_refs():
    with pytest.raises(ValueError, match="WORLD_ID_DUPLICATE"):
        evaluate_modal_program(PROGRAM, SCHEMA,
            ModalFrame("bad", MODAL_PROFILE_VERSION,
                (world("w0", False), world("w0", True)), (), True, ("w0",)), "w0")
    with pytest.raises(ValueError, match="WORLD_UNKNOWN"):
        evaluate_modal_program(PROGRAM, SCHEMA,
            ModalFrame("bad", MODAL_PROFILE_VERSION, (world("w0", False),),
                (("w0", "w9"),), True, ("w0",)), "w0")
    with pytest.raises(ValueError, match="CLOSED_ACCESSIBILITY_WORLD_INVALID"):
        evaluate_modal_program(PROGRAM, SCHEMA,
            ModalFrame("bad", MODAL_PROFILE_VERSION, (world("w0", False),),
                (), True, ("w9",)), "w0")


def test_modal_rejects_unknown_evaluation_world_and_invalid_budgets():
    f = frame()
    with pytest.raises(ValueError, match="WORLD_NOT_FOUND"):
        evaluate_modal_program(PROGRAM, SCHEMA, f, "w9")
    with pytest.raises(ValueError, match="MAX_STEPS_INVALID"):
        evaluate_modal_program(PROGRAM, SCHEMA, f, "w0", max_steps=0)
    with pytest.raises(ValueError, match="MAX_DEPTH_INVALID"):
        evaluate_modal_program(PROGRAM, SCHEMA, f, "w0", max_depth=0)


def test_modal_resource_budget_returns_unknown_not_a_false_result():
    result = evaluate_modal_program(PROGRAM, SCHEMA, frame(), "w0", max_steps=1)
    assert result.status is ModalStatus.RESOURCE_LIMIT
    assert result.value is FourValue.UNKNOWN
    assert result.error == "MODAL_MAX_EVALUATION_STEPS_EXCEEDED"


def test_modal_frame_size_budget_is_explicit():
    result = evaluate_modal_program(PROGRAM, SCHEMA, frame(), "w0", max_worlds=1)
    assert result.status is ModalStatus.RESOURCE_LIMIT
    assert result.value is FourValue.UNKNOWN
    assert result.error == "MODAL_FRAME_RESOURCE_BUDGET_EXCEEDED"


def test_modal_formula_rejects_malformed_modal_arity_and_schema_mismatch():
    with pytest.raises(Exception, match="POSSIBLE requires exactly one arg"):
        evaluate_modal_program(program({"op": "POSSIBLE", "arg": ATOM, "extra": True}),
            SCHEMA, frame(), "w0")
    with pytest.raises(Exception, match="schema_ref mismatch"):
        evaluate_modal_program({**PROGRAM, "schema_ref": "schema:other"},
            SCHEMA, frame(), "w0")


def test_modal_requires_aware_versioned_schema_and_type_correct_atoms():
    with pytest.raises(Exception, match="type mismatch"):
        evaluate_modal_program(program({"op": "EQ", "args": [
            {"field": "active"}, {"const": "yes", "type": "String"}
        ]}), SCHEMA, frame(), "w0")
