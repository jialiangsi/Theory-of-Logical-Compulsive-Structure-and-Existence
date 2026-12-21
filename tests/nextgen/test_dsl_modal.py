from dataclasses import replace
from datetime import datetime, timezone
from itertools import product

import pytest

from lcse_nextgen.dsl import canonical_hash, _expr
from lcse_nextgen.dsl_modal import (
    MODAL_PROFILE_VERSION, ModalFrame, ModalStatus, ModalWorld,
    HMACModalFrameClosureVerifier, evaluate_modal_program,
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
NOW = datetime(2026, 12, 21, 3, 0, tzinfo=timezone.utc)
VERIFIER = HMACModalFrameClosureVerifier(
    b"modal-closure-test-key-at-least-32-bytes!!", "modal-closure:test:v1"
)


def attest(frame_value):
    receipt = VERIFIER.sign(frame_value, issued_at="2026-12-20T00:00:00Z",
        expires_at="2026-12-22T00:00:00Z", receipt_id="closure:" + frame_value.frame_id)
    return replace(frame_value, closure_receipt=receipt)


def evaluate(program_data, schema, frame_value, world_id, **kwargs):
    kwargs.setdefault("closure_verifier", VERIFIER)
    kwargs.setdefault("now", NOW)
    return evaluate_modal_program(program_data, schema, frame_value, world_id, **kwargs)


def world(ref, active, *, evidence=None):
    return ModalWorld(ref, {"active": active}, evidence=evidence or {})


def frame(*, active=(False, True), complete=True, closed=("w0", "w1"),
          edges=(("w0", "w1"),)):
    worlds = tuple(world("w" + str(i), value) for i, value in enumerate(active))
    result = ModalFrame("frame:test", MODAL_PROFILE_VERSION, worlds, edges, complete, closed)
    return attest(result) if complete and closed else result


def program(expr):
    return {**PROGRAM, "expr": expr}


def test_possible_is_true_with_a_witness_even_when_frame_is_open():
    result = evaluate(PROGRAM, SCHEMA,
        frame(complete=False, closed=()), "w0")
    assert result.value is FourValue.TRUE
    assert result.status is ModalStatus.EVALUATED_WITH_OPEN_FRAME
    assert result.open_modal_nodes == 1


def test_possible_is_false_only_with_complete_world_and_accessibility_sets():
    expr = {"op": "POSSIBLE", "arg": ATOM}
    result = evaluate(program(expr), SCHEMA,
        frame(active=(False, False), complete=True), "w0")
    assert result.value is FourValue.FALSE
    assert result.status is ModalStatus.EVALUATED


def test_possible_without_witness_in_open_frame_is_unknown_not_false():
    result = evaluate(program({"op": "POSSIBLE", "arg": ATOM}),
        SCHEMA, frame(active=(False, False), complete=False, closed=()), "w0")
    assert result.value is FourValue.UNKNOWN


def test_necessary_requires_closed_frame_for_positive_conclusion():
    expr = {"op": "NECESSARY", "arg": ATOM}
    open_frame = frame(active=(True, True), complete=False, closed=())
    closed_frame = frame(active=(True, True), complete=True)
    assert evaluate(program(expr), SCHEMA, open_frame, "w0").value is FourValue.UNKNOWN
    assert evaluate(program(expr), SCHEMA, closed_frame, "w0").value is FourValue.TRUE


def test_necessary_is_false_with_a_known_counterexample_even_in_open_frame():
    expr = {"op": "NECESSARY", "arg": ATOM}
    result = evaluate(program(expr), SCHEMA,
        frame(active=(False, False), complete=False, closed=()), "w0")
    assert result.value is FourValue.FALSE
    assert result.status is ModalStatus.EVALUATED_WITH_OPEN_FRAME


def test_modal_empty_successor_set_obeys_closed_kripke_semantics():
    f = attest(ModalFrame("empty", MODAL_PROFILE_VERSION, (world("w0", False),),
        (), True, ("w0",)))
    possible = evaluate(program({"op": "POSSIBLE", "arg": ATOM}),
        SCHEMA, f, "w0")
    necessary = evaluate(program({"op": "NECESSARY", "arg": ATOM}),
        SCHEMA, f, "w0")
    assert possible.value is FourValue.FALSE
    assert necessary.value is FourValue.TRUE


def test_modal_four_value_conflict_is_not_collapsed():
    atom_hash = canonical_hash(_expr(ATOM))
    conflict_world = world("w1", True, evidence={"facts": {
        atom_hash: {"supports": ["source:support"], "refutes": ["source:refute"]}
    }})
    f = attest(ModalFrame("conflict", MODAL_PROFILE_VERSION,
        (world("w0", False), conflict_world), (("w0", "w1"),), True, ("w0", "w1")))
    result = evaluate(PROGRAM, SCHEMA, f, "w0")
    assert result.value is FourValue.CONFLICT


def test_modal_nested_operators_evaluate_in_each_accessible_world():
    expr = {"op": "POSSIBLE", "arg": {"op": "NECESSARY", "arg": ATOM}}
    f = attest(ModalFrame("nested", MODAL_PROFILE_VERSION,
        (world("w0", False), world("w1", True), world("w2", True)),
        (("w0", "w1"), ("w1", "w2")), True, ("w0", "w1", "w2")))
    result = evaluate(program(expr), SCHEMA, f, "w0")
    assert result.value is FourValue.TRUE


def test_nonmodal_formula_does_not_require_complete_modal_frame():
    f = frame(complete=False, closed=())
    result = evaluate(program(ATOM), SCHEMA, f, "w0")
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
        evaluate(PROGRAM, SCHEMA,
            ModalFrame("bad", MODAL_PROFILE_VERSION,
                (world("w0", False), world("w0", True)), (), True, ("w0",)), "w0")
    with pytest.raises(ValueError, match="WORLD_UNKNOWN"):
        evaluate(PROGRAM, SCHEMA,
            ModalFrame("bad", MODAL_PROFILE_VERSION, (world("w0", False),),
                (("w0", "w9"),), True, ("w0",)), "w0")
    with pytest.raises(ValueError, match="CLOSED_ACCESSIBILITY_WORLD_INVALID"):
        evaluate(PROGRAM, SCHEMA,
            ModalFrame("bad", MODAL_PROFILE_VERSION, (world("w0", False),),
                (), True, ("w9",)), "w0")


def test_modal_rejects_unknown_evaluation_world_and_invalid_budgets():
    f = frame()
    with pytest.raises(ValueError, match="WORLD_NOT_FOUND"):
        evaluate(PROGRAM, SCHEMA, f, "w9")
    with pytest.raises(ValueError, match="MAX_STEPS_INVALID"):
        evaluate(PROGRAM, SCHEMA, f, "w0", max_steps=0)
    with pytest.raises(ValueError, match="MAX_DEPTH_INVALID"):
        evaluate(PROGRAM, SCHEMA, f, "w0", max_depth=0)


def test_modal_resource_budget_returns_unknown_not_a_false_result():
    result = evaluate(PROGRAM, SCHEMA, frame(), "w0", max_steps=1)
    assert result.status is ModalStatus.RESOURCE_LIMIT
    assert result.value is FourValue.UNKNOWN
    assert result.error == "MODAL_MAX_EVALUATION_STEPS_EXCEEDED"


def test_modal_frame_size_budget_is_explicit():
    result = evaluate(PROGRAM, SCHEMA, frame(), "w0", max_worlds=1)
    assert result.status is ModalStatus.RESOURCE_LIMIT
    assert result.value is FourValue.UNKNOWN
    assert result.error == "MODAL_FRAME_RESOURCE_BUDGET_EXCEEDED"


def test_modal_formula_rejects_malformed_modal_arity_and_schema_mismatch():
    with pytest.raises(Exception, match="POSSIBLE requires exactly one arg"):
        evaluate(program({"op": "POSSIBLE", "arg": ATOM, "extra": True}),
            SCHEMA, frame(), "w0")
    with pytest.raises(Exception, match="schema_ref mismatch"):
        evaluate({**PROGRAM, "schema_ref": "schema:other"},
            SCHEMA, frame(), "w0")


def test_modal_requires_aware_versioned_schema_and_type_correct_atoms():
    with pytest.raises(Exception, match="type mismatch"):
        evaluate(program({"op": "EQ", "args": [
            {"field": "active"}, {"const": "yes", "type": "String"}
        ]}), SCHEMA, frame(), "w0")


def test_unsigned_frame_closure_declaration_is_not_trusted_for_modal_negation():
    unsigned = ModalFrame("unsigned", MODAL_PROFILE_VERSION,
        (world("w0", False), world("w1", False)),
        (("w0", "w1"),), True, ("w0", "w1"))
    result = evaluate(program({"op": "POSSIBLE", "arg": ATOM}),
        SCHEMA, unsigned, "w0")
    assert result.value is FourValue.UNKNOWN
    assert not result.closure_attested
    assert result.status is ModalStatus.EVALUATED_WITH_OPEN_FRAME

def test_tampered_closure_receipt_downgrades_frame_to_open():
    signed = frame(active=(False, False), complete=True)
    forged = replace(signed, closure_receipt=replace(
        signed.closure_receipt, signature="0" * 64))
    result = evaluate(program({"op": "POSSIBLE", "arg": ATOM}),
        SCHEMA, forged, "w0")
    assert result.value is FourValue.UNKNOWN
    assert not result.closure_attested

def test_expired_closure_receipt_cannot_support_closed_frame_conclusion():
    signed = frame(active=(False, False), complete=True)
    result = evaluate(program({"op": "POSSIBLE", "arg": ATOM}),
        SCHEMA, signed, "w0", now=datetime(2026, 12, 23, tzinfo=timezone.utc))
    assert result.value is FourValue.UNKNOWN
    assert not result.closure_attested

def test_modal_closure_verifier_rejects_short_key():
    with pytest.raises(ValueError, match="CONFIGURATION_INVALID"):
        HMACModalFrameClosureVerifier(b"short", "bad")


def test_closed_frame_modal_duality_holds_for_all_four_value_successor_pairs():
    atom_hash = canonical_hash(_expr(ATOM))
    values = tuple(FourValue)
    for left, right in product(values, repeat=2):
        def evidence_for(value, label):
            support, refute = value.bits
            return {"facts": {atom_hash: {
                "supports": [label + ":support"] if support else [],
                "refutes": [label + ":refute"] if refute else [],
            }}}
        f = attest(ModalFrame(
            "duality:" + left.value + ":" + right.value, MODAL_PROFILE_VERSION,
            (world("w0", False), world("w1", False, evidence=evidence_for(left, "l")),
             world("w2", False, evidence=evidence_for(right, "r"))),
            (("w0", "w1"), ("w0", "w2")), True, ("w0", "w1", "w2"),
        ))
        necessary = evaluate(program({"op": "NECESSARY", "arg": ATOM}),
            SCHEMA, f, "w0").value
        not_possible_not = evaluate(program({"op": "NOT", "arg": {
            "op": "POSSIBLE", "arg": {"op": "NOT", "arg": ATOM}
        }}), SCHEMA, f, "w0").value
        assert necessary is not_possible_not

def test_modal_rejects_unregistered_semantic_profile_version():
    invalid = ModalFrame("bad-version", "LCSE-MODAL/9.9.9",
        (world("w0", False),), (), True, ("w0",))
    with pytest.raises(ValueError, match="SEMANTIC_VERSION_UNSUPPORTED"):
        evaluate(PROGRAM, SCHEMA, invalid, "w0")


def test_closure_receipt_cannot_be_reused_after_frame_content_changes():
    signed = frame(active=(False, False), complete=True)
    mutated_world = replace(signed.worlds[1], object_snapshot={"active": True})
    mutated = replace(signed, worlds=(signed.worlds[0], mutated_world))
    result = evaluate(program({"op": "POSSIBLE", "arg": ATOM}),
        SCHEMA, mutated, "w0")
    assert result.value is FourValue.TRUE
    assert not result.closure_attested
    assert result.status is ModalStatus.EVALUATED_WITH_OPEN_FRAME

def test_modal_evaluation_rejects_naive_clock_input():
    with pytest.raises(ValueError, match="TIME_MUST_BE_AWARE"):
        evaluate(PROGRAM, SCHEMA, frame(), "w0",
            now=datetime(2026, 12, 21, 3, 0))
