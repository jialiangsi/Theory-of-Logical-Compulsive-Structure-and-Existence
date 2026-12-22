from dataclasses import replace

from lcse_nextgen.ecological_relation_replay import (
    EcologicalProofObligationBinding,
    EcologicalRelationProofArtifact,
    seal_ecological_relation_proof_artifact,
)
from lcse_nextgen.relation_semantics import EcologicalRelationKind


def _artifact():
    binding = EcologicalProofObligationBinding(
        obligation_kind="SOURCE_CORE_PRESERVED",
        certificate_node_refs=("proof-node:source-core",),
        rule_refs=("rule:lcse.ecological.environment_derivation.source_core_preserved",),
        rule_versions=("1.0.0",),
        rule_digests=("2" * 64,),
        required_proof_refs=("proof:source-core-preserved",),
        expected_effect="ECOLOGICAL_OBLIGATION:SOURCE_CORE_PRESERVED:PROVEN",
        expected_output_digests=("a" * 64,),
    )
    return EcologicalRelationProofArtifact(
        tenant_ref="tenant:ecology",
        scope_id="scope:ecology",
        relation_ref="relation:derivation:A:B",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=("structure:A", "structure:B"),
        relation_constraint_basis_digest="b" * 64,
        proof_target_assignment_digest="c" * 64,
        proof_obligation_kinds=("SOURCE_CORE_PRESERVED",),
        required_proof_refs=("proof:source-core-preserved",),
        scope_basis_digest="d" * 64,
        evidence_snapshot_digest="e" * 64,
        rule_snapshot_digest="f" * 64,
        certificate_digest="1" * 64,
        obligation_bindings=(binding,),
    )


def test_ecological_relation_artifact_is_content_addressed_and_covers_obligations():
    artifact = seal_ecological_relation_proof_artifact(_artifact())
    assert artifact.validate() == ()
    assert artifact.artifact_ref == artifact.expected_artifact_ref
    assert artifact.content_digest in artifact.artifact_ref


def test_ecological_relation_artifact_rejects_missing_obligation_proof_refs():
    artifact = seal_ecological_relation_proof_artifact(_artifact())
    tampered = replace(artifact, required_proof_refs=())
    issues = tampered.validate()
    assert "ECOLOGICAL_PROOF_ARTIFACT_PROOF_REF_COVERAGE_MISMATCH" in issues
    assert "ECOLOGICAL_PROOF_ARTIFACT_CONTENT_ADDRESS_MISMATCH" in issues


def test_ecological_relation_artifact_rejects_node_reuse_between_obligations():
    artifact = _artifact()
    second = EcologicalProofObligationBinding(
        obligation_kind="TARGET_INDEPENDENT_IDENTITY",
        certificate_node_refs=("proof-node:source-core",),
        rule_refs=("rule:lcse.ecological.environment_derivation.target_independent",),
        rule_versions=("1.0.0",),
        rule_digests=("3" * 64,),
        required_proof_refs=("proof:target-independent",),
        expected_effect="ECOLOGICAL_OBLIGATION:TARGET_INDEPENDENT_IDENTITY:PROVEN",
        expected_output_digests=("2" * 64,),
    )
    malformed = replace(
        artifact,
        proof_obligation_kinds=(
            "SOURCE_CORE_PRESERVED", "TARGET_INDEPENDENT_IDENTITY",
        ),
        required_proof_refs=(
            "proof:source-core-preserved", "proof:target-independent",
        ),
        obligation_bindings=(artifact.obligation_bindings[0], second),
    )
    try:
        seal_ecological_relation_proof_artifact(replace(malformed, artifact_ref=""))
    except ValueError as exc:
        assert "ECOLOGICAL_PROOF_ARTIFACT_NODE_REUSE_FORBIDDEN" in str(exc)
    else:
        raise AssertionError("reused proof node was accepted")


def test_ecological_relation_artifact_rejects_wrong_obligation_effect():
    binding = replace(
        _artifact().obligation_bindings[0],
        expected_effect="ALLOW",
    )
    malformed = replace(_artifact(), obligation_bindings=(binding,))
    try:
        seal_ecological_relation_proof_artifact(malformed)
    except ValueError as exc:
        assert "ECOLOGICAL_PROOF_BINDING_EFFECT_INVALID" in str(exc)
    else:
        raise AssertionError("invalid ecological proof effect was sealed")
