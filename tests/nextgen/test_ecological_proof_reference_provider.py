from types import SimpleNamespace

import pytest

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.ecological_proof_reference_provider import (
    EcologicalProofReferenceAttestationProvider,
)
from lcse_nextgen.proof_certificate_v2 import ProofCertificateNodeV2


def _reference_node(effect=None):
    assignment = {
        "proof_ref": "proof:child",
        "source_kind": "LOCAL_PROOF_CERTIFICATE",
        "participant_ref": "",
        "source_scope_digest": "a" * 64,
        "source_certificate_digest": "b" * 64,
        "source_contract_ref": "proof-target-contract:" + "c" * 64,
        "source_receipt_ref": "",
    }
    output = {
        "effect": effect or "ECOLOGICAL_PROOF_REFERENCE:proof:child:PROVEN",
        "assignment": assignment,
    }
    return ProofCertificateNodeV2(
        node_ref="proof-node:child-reference",
        rule_ref="rule:lcse.ecological.proof_reference.local",
        rule_version="1.0.0",
        rule_digest="d" * 64,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref="claim:child-reference",
        evidence_refs=(),
        assumption_refs=(),
        output_structure=output,
        output_digest=digest(output),
    )


def test_provider_extracts_exact_typed_reference_binding_from_source_certificate():
    node = _reference_node()
    bindings = EcologicalProofReferenceAttestationProvider.bindings_from_certificate(
        SimpleNamespace(nodes=(node,)),
    )
    assert len(bindings) == 1
    binding = bindings[0]
    assert binding.proof_ref == "proof:child"
    assert binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
    assert binding.certificate_node_ref == node.node_ref
    assert binding.expected_output_digest == node.output_digest
    assert binding.validate() == ()


def test_provider_rejects_reference_effect_that_does_not_match_assignment():
    node = _reference_node("ECOLOGICAL_PROOF_REFERENCE:proof:other:PROVEN")
    with pytest.raises(ValueError, match="ECOLOGICAL_ATTESTATION_SOURCE_REFERENCE_BINDING_INVALID"):
        EcologicalProofReferenceAttestationProvider.bindings_from_certificate(
            SimpleNamespace(nodes=(node,)),
        )


def test_provider_rejects_duplicate_source_proof_reference_nodes():
    node = _reference_node()
    second = ProofCertificateNodeV2(
        node_ref="proof-node:child-reference-2",
        rule_ref=node.rule_ref,
        rule_version=node.rule_version,
        rule_digest=node.rule_digest,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref="claim:child-reference-2",
        evidence_refs=(),
        assumption_refs=(),
        output_structure=node.output_structure,
        output_digest=node.output_digest,
    )
    with pytest.raises(ValueError, match="ECOLOGICAL_ATTESTATION_SOURCE_REFERENCE_DUPLICATE"):
        EcologicalProofReferenceAttestationProvider.bindings_from_certificate(
            SimpleNamespace(nodes=(node, second)),
        )
