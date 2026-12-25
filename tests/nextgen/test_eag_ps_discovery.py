from dataclasses import replace

import pytest

from lcse_nextgen.eag_ps import (
    GenerationStatus,
    PSStatus,
    check_ps_certificate,
    digest,
    evaluate_candidate_table,
    generate_finite_candidates,
    solve_ps,
)
from lcse_nextgen.eag_ps_discovery import (
    EAGPSAnchorV1,
    PredicateProposalV1,
    compile_predicate_cards,
    formalize_predicate_proposal,
)
from lcse_nextgen.model import FourValue


SCHEMA = {"active": "Bool"}
CONSTANTS = {"active": [True]}
UNIVERSE = ("object:other", "object:target")
TARGET = ("object:target",)


def anchor():
    return EAGPSAnchorV1(
        anchor_ref="anchor:deployment",
        tenant_ref="tenant:deployment",
        scope_ref="scope:deployment:local",
        precision_ref="precision:declared",
        positive_evidence_refs=("evidence:positive",),
        negative_evidence_refs=("evidence:negative",),
        norm_refs=("norm:deployment",),
        context_digest=digest({"context": "bounded deployment witness"}),
        version="1",
    )


def proposal(op, value=None, *, ref="proposal:active"):
    return PredicateProposalV1(
        proposal_ref=ref,
        anchor_ref="anchor:deployment",
        scope_ref="scope:deployment:local",
        op=op,
        field="active",
        field_type="Bool",
        value=value,
        definition="The declared active-state predicate for this local identity scope.",
        evidence_refs=("evidence:positive",),
        counterexample_refs=("object:other",),
        generator_ref="semantic-discovery:deployment",
        generator_version="1.0.0",
        semantics_version="semantics:deployment:v1",
    )


def formalize(item):
    return formalize_predicate_proposal(
        item, anchor(), schema=SCHEMA, constants=CONSTANTS,
        universe_refs=UNIVERSE,
    )


def test_semantic_proposal_compiles_to_incomplete_generation_and_never_claims_global_minimum():
    card = formalize(proposal("EQ", True))
    compiled = compile_predicate_cards(
        anchor(), (card,), schema=SCHEMA, constants=CONSTANTS, universe_refs=UNIVERSE,
    )
    assert compiled.validate() == ()
    assert compiled.generation.status is GenerationStatus.GENERATION_INCOMPLETE
    assert compiled.generation.manifest.complete_within_bounds is False
    assert compiled.generation.manifest.generator == (
        "predicate-proposal-batch:" + compiled.batch.batch_digest
    )

    rows = [
        {"id": "object:other", "active": False},
        {"id": "object:target", "active": True},
    ]
    table = evaluate_candidate_table(compiled.generation, rows)
    result = solve_ps(
        compiled.generation, universe=UNIVERSE, target=TARGET,
        truth_table=table, anchor_ref=anchor().anchor_ref,
        scope_ref=anchor().scope_ref, evidence_refs=("evidence:positive",),
    )
    assert result.status is PSStatus.MINIMAL_WITHIN_GENERATED_CANDIDATES
    assert result.certificate["property_semantics"]["minimality"]["status"] == (
        "MINIMUM_CARDINALITY_WITHIN_GENERATED_CANDIDATES_ONLY"
    )
    assert check_ps_certificate(
        result.certificate, generation=compiled.generation,
        universe=UNIVERSE, target=TARGET, truth_table=table,
        anchor_ref=anchor().anchor_ref, scope_ref=anchor().scope_ref,
        evidence_refs=("evidence:positive",),
    )


def test_exact_cover_of_frozen_grammar_can_be_marked_complete_and_independently_certified():
    exhaustive = generate_finite_candidates(SCHEMA, CONSTANTS)
    cards = []
    for atom in exhaustive.candidates:
        cards.append(formalize(proposal(
            atom.op, atom.value,
            ref="proposal:" + atom.op.lower() + ":" + atom.candidate_id,
        )))
    compiled = compile_predicate_cards(
        anchor(), tuple(cards), schema=SCHEMA, constants=CONSTANTS, universe_refs=UNIVERSE,
    )
    assert compiled.validate() == ()
    assert compiled.generation.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
    assert compiled.generation.manifest.candidate_count == (
        compiled.generation.manifest.expected_candidate_count
    )

    rows = [
        {"id": "object:other", "active": False},
        {"id": "object:target", "active": True},
    ]
    table = evaluate_candidate_table(compiled.generation, rows)
    result = solve_ps(
        compiled.generation, universe=UNIVERSE, target=TARGET,
        truth_table=table, anchor_ref=anchor().anchor_ref,
        scope_ref=anchor().scope_ref, evidence_refs=("evidence:positive",),
    )
    assert result.status is PSStatus.CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE
    assert check_ps_certificate(
        result.certificate, generation=compiled.generation,
        universe=UNIVERSE, target=TARGET, truth_table=table,
        anchor_ref=anchor().anchor_ref, scope_ref=anchor().scope_ref,
        evidence_refs=("evidence:positive",),
    )


def test_proposal_formalization_rejects_anchor_evidence_and_counterexample_scope_escape():
    valid = proposal("EQ", True)
    with pytest.raises(ValueError, match="ANCHOR_SCOPE_MISMATCH"):
        formalize_predicate_proposal(
            replace(valid, scope_ref="scope:other"), anchor(),
            schema=SCHEMA, constants=CONSTANTS, universe_refs=UNIVERSE,
        )
    with pytest.raises(ValueError, match="EVIDENCE_OUTSIDE_ANCHOR"):
        formalize_predicate_proposal(
            replace(valid, evidence_refs=("evidence:forged",)), anchor(),
            schema=SCHEMA, constants=CONSTANTS, universe_refs=UNIVERSE,
        )
    with pytest.raises(ValueError, match="COUNTEREXAMPLE_OUTSIDE_UNIVERSE"):
        formalize_predicate_proposal(
            replace(valid, counterexample_refs=("object:outside",)), anchor(),
            schema=SCHEMA, constants=CONSTANTS, universe_refs=UNIVERSE,
        )


def test_proposal_formalization_rejects_undeclared_constants_and_untyped_fields():
    with pytest.raises(ValueError, match="CONSTANT_NOT_DECLARED"):
        formalize(proposal("EQ", False))
    with pytest.raises(ValueError, match="FIELD_TYPE_MISMATCH"):
        formalize(replace(proposal("EQ", True), field_type="String"))


def test_proposal_batch_rejects_candidate_ast_substitution_after_rehash():
    card = formalize(proposal("EQ", True))
    forged_body = card.body()
    forged_body["op"] = "NE"
    forged = replace(card, op="NE", card_digest=digest(forged_body))
    assert "EAG_PS_PREDICATE_CARD_CANDIDATE_ID_INVALID" in forged.validate()
    with pytest.raises(ValueError, match="PREDICATE_CARD_BINDING_INVALID"):
        compile_predicate_cards(
            anchor(), (forged,), schema=SCHEMA, constants=CONSTANTS, universe_refs=UNIVERSE,
        )


def test_compiler_rechecks_anchor_evidence_and_universe_even_for_rehashed_cards():
    card = formalize(proposal("EQ", True))

    outside_evidence = replace(
        card.proposal, evidence_refs=("evidence:outside",),
    )
    evidence_body = card.body()
    evidence_body["proposal"] = outside_evidence.body()
    evidence_body["proposal_digest"] = outside_evidence.proposal_digest
    evidence_body["evidence_refs"] = outside_evidence.evidence_refs
    forged_evidence = replace(
        card, proposal=outside_evidence,
        proposal_digest=outside_evidence.proposal_digest,
        evidence_refs=outside_evidence.evidence_refs,
        card_digest=digest(evidence_body),
    )
    with pytest.raises(ValueError, match="PREDICATE_CARD_BINDING_INVALID"):
        compile_predicate_cards(
            anchor(), (forged_evidence,), schema=SCHEMA,
            constants=CONSTANTS, universe_refs=UNIVERSE,
        )

    outside_counterexample = replace(
        card.proposal, counterexample_refs=("object:outside",),
    )
    counterexample_body = card.body()
    counterexample_body["proposal"] = outside_counterexample.body()
    counterexample_body["proposal_digest"] = outside_counterexample.proposal_digest
    counterexample_body["counterexample_refs"] = outside_counterexample.counterexample_refs
    forged_counterexample = replace(
        card, proposal=outside_counterexample,
        proposal_digest=outside_counterexample.proposal_digest,
        counterexample_refs=outside_counterexample.counterexample_refs,
        card_digest=digest(counterexample_body),
    )
    with pytest.raises(ValueError, match="PREDICATE_CARD_BINDING_INVALID"):
        compile_predicate_cards(
            anchor(), (forged_counterexample,), schema=SCHEMA,
            constants=CONSTANTS, universe_refs=UNIVERSE,
        )


def test_unknown_or_conflicting_evidence_from_formalized_predicate_never_becomes_false():
    card = formalize(proposal("EQ", True))
    compiled = compile_predicate_cards(
        anchor(), (card,), schema=SCHEMA, constants=CONSTANTS, universe_refs=UNIVERSE,
    )
    rows = [
        {"id": "object:other", "active": FourValue.UNKNOWN},
        {"id": "object:target", "active": True},
    ]
    table = evaluate_candidate_table(compiled.generation, rows)
    result = solve_ps(
        compiled.generation, universe=UNIVERSE, target=TARGET,
        truth_table=table, anchor_ref=anchor().anchor_ref,
        scope_ref=anchor().scope_ref, evidence_refs=("evidence:positive",),
    )
    assert result.status is PSStatus.INSUFFICIENT_EVIDENCE

    rows[0]["active"] = FourValue.CONFLICT
    table = evaluate_candidate_table(compiled.generation, rows)
    result = solve_ps(
        compiled.generation, universe=UNIVERSE, target=TARGET,
        truth_table=table, anchor_ref=anchor().anchor_ref,
        scope_ref=anchor().scope_ref, evidence_refs=("evidence:positive",),
    )
    assert result.status is PSStatus.EVIDENCE_CONFLICT
