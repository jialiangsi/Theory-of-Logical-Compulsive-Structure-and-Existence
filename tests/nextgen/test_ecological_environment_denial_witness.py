"""Component-level validation for environment-derivation denial witnesses.

These tests deliberately do not claim ODC-05-R01 acceptance: the relation-level
proof graph, source-core CA replay and admission path still need end-to-end
positive/negative fixtures before the availability gate can be opened.
"""
from lcse_nextgen.ecological_relation_semantics import (
    EcologicalEnvironmentDenialWitnessV1,
)
from lcse_nextgen.model import FourValue


def _witness(*, source_value=FourValue.FALSE):
    return EcologicalEnvironmentDenialWitnessV1.create(
        source_ref="structure:source",
        target_ref="structure:derived",
        parameter_ref="parameter:environment",
        boundary_digest="a" * 64,
        counterfactual_scope_digest="b" * 64,
        counterfactual_evidence_snapshot_digest="c" * 64,
        counterfactual_contract_ref="ps-identity-contract:denial",
        counterfactual_projection_digest="e" * 64,
        candidate_language_digest="d" * 64,
        selected_predicate_refs=("predicate:source-core",),
        universe=("structure:source",),
        truth_table=((
            "predicate:source-core",
            (("structure:source", source_value),),
        ),),
        denial_evidence_refs=("evidence:denial",),
    )


def test_environment_denial_witness_roundtrips_and_validates():
    witness = _witness()
    assert witness.validate() == ()
    hydrated = EcologicalEnvironmentDenialWitnessV1.from_body(witness.body())
    assert hydrated == witness
    assert hydrated.validate() == ()


def test_environment_denial_witness_rejects_digest_tampering():
    witness = _witness()
    tampered = EcologicalEnvironmentDenialWitnessV1.from_body({
        **witness.body(),
        "target_ref": "structure:substituted",
    })
    assert tampered is not None
    assert "ECOLOGICAL_ENVIRONMENT_DENIAL_WITNESS_DIGEST_INVALID" in tampered.validate()


def test_environment_denial_witness_keeps_unknown_and_conflict_fail_closed():
    unknown = _witness(source_value=FourValue.UNKNOWN)
    conflict = _witness(source_value=FourValue.CONFLICT)
    assert "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_NOT_CLOSED" in unknown.validate()
    assert "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_NOT_CLOSED" in conflict.validate()


def test_environment_denial_witness_requires_counterfactual_source_core_failure():
    witness = _witness(source_value=FourValue.TRUE)
    assert "ECOLOGICAL_ENVIRONMENT_DENIAL_DOES_NOT_BREAK_SOURCE_P_ID" in witness.validate()
