from dataclasses import replace

import pytest

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.proof_certificate import proof_certificate_from_payload
from lcse_nextgen.proof_certificate_store import InMemoryProofCertificateStore
from lcse_nextgen.proof_certificate_v2 import (
    ProofCertificateNodeV2,
    ProofCertificateV2,
    rule_protocol_digest_v2,
)


def make_certificate_v2():
    leaf_output = {
        "structure_ref": "structure:source",
        "assignment": {"amount": 100},
        "effect": "ALLOW",
    }
    root_output = {
        "structure_ref": "structure:result",
        "assignment": {"amount": 100},
        "effect": "ALLOW",
    }
    leaf = ProofCertificateNodeV2(
        node_ref="proof-node:leaf",
        rule_ref="rule:leaf",
        rule_version="1.0.0",
        rule_digest="a" * 64,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref="claim:leaf",
        evidence_refs=("evidence:leaf",),
        assumption_refs=("assumption:shared",),
        output_structure=leaf_output,
        output_digest=digest(leaf_output),
    )
    root = ProofCertificateNodeV2(
        node_ref="proof-node:root",
        rule_ref="rule:root",
        rule_version="2.0.0",
        rule_digest="b" * 64,
        input_node_refs=("proof-node:leaf",),
        input_slot_refs=("slot:source",),
        claim_ref="claim:root",
        evidence_refs=("evidence:root",),
        assumption_refs=("assumption:shared",),
        output_structure=root_output,
        output_digest=digest(root_output),
    )
    nodes = (leaf, root)
    return ProofCertificateV2(
        proof_ref="proof:compositional",
        scope_digest="c" * 64,
        root_node_ref=root.node_ref,
        nodes=nodes,
        evidence_refs=("evidence:leaf", "evidence:root"),
        assumption_refs=("assumption:shared",),
        created_at="2026-12-21T12:00:00+00:00",
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )


def test_v2_certificate_validates_topological_typed_slot_dag_and_round_trips():
    certificate = make_certificate_v2()
    assert certificate.validate() == ()
    payload = certificate.to_payload()
    restored = ProofCertificateV2.from_payload(payload)
    assert restored == certificate
    assert restored.certificate_digest == certificate.certificate_digest
    assert proof_certificate_from_payload(payload) == certificate


def test_v2_certificate_store_preserves_schema_version_and_immutable_content():
    certificate = make_certificate_v2()
    store = InMemoryProofCertificateStore()
    stored = store.put(certificate)
    assert isinstance(stored, ProofCertificateV2)
    assert store.get(certificate.certificate_digest) == certificate
    assert store.verify_integrity()


def test_v2_certificate_rejects_slot_arity_parent_substitution_and_unbound_claims():
    certificate = make_certificate_v2()
    root = certificate.nodes[-1]
    bad_arity = replace(root, input_slot_refs=())
    bad_nodes = (certificate.nodes[0], bad_arity)
    bad = replace(certificate, nodes=bad_nodes)
    assert "PROOF_CERTIFICATE_V2_INPUT_SLOT_ARITY_MISMATCH" in bad.validate()

    substituted = replace(root, input_node_refs=("proof-node:missing",))
    substituted_nodes = (certificate.nodes[0], substituted)
    bad_parent = replace(
        certificate,
        nodes=substituted_nodes,
        rule_protocol_digest=rule_protocol_digest_v2(substituted_nodes),
    )
    assert "PROOF_CERTIFICATE_V2_DAG_NOT_TOPOLOGICAL" in bad_parent.validate()


def test_v2_certificate_rejects_disconnected_and_external_dependency_graphs():
    certificate = make_certificate_v2()
    leaf, root = certificate.nodes
    disconnected_root = replace(root, input_node_refs=(), input_slot_refs=())
    nodes = (leaf, disconnected_root)
    disconnected = replace(
        certificate,
        nodes=nodes,
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )
    assert "PROOF_CERTIFICATE_V2_DAG_DISCONNECTED" in disconnected.validate()

    external = replace(certificate, dependency_refs=("proof:external",))
    assert "PROOF_CERTIFICATE_V2_EXTERNAL_DEPENDENCIES_UNSUPPORTED" in external.validate()


def test_v2_certificate_enforces_node_depth_and_fan_in_budgets():
    nodes = []
    previous = None
    for index in range(65):
        output = {
            "structure_ref": f"structure:{index}",
            "assignment": {"index": index},
            "effect": "ALLOW",
        }
        node = ProofCertificateNodeV2(
            node_ref=f"proof-node:{index:03d}",
            rule_ref="rule:chain",
            rule_version="1.0.0",
            rule_digest="d" * 64,
            input_node_refs=() if previous is None else (previous,),
            input_slot_refs=() if previous is None else (f"slot:{index:03d}",),
            claim_ref="claim:chain",
            evidence_refs=(),
            assumption_refs=(),
            output_structure=output,
            output_digest=digest(output),
        )
        nodes.append(node)
        previous = node.node_ref
    chain = tuple(nodes)
    too_deep = ProofCertificateV2(
        proof_ref="proof:deep",
        scope_digest="e" * 64,
        root_node_ref=chain[-1].node_ref,
        nodes=chain,
        evidence_refs=(),
        assumption_refs=(),
        created_at="2026-12-21T12:00:00+00:00",
        rule_protocol_digest=rule_protocol_digest_v2(chain),
    )
    assert "PROOF_CERTIFICATE_V2_DEPTH_EXCEEDED" in too_deep.validate()

    root = chain[-1]
    fan_in = replace(
        root,
        input_node_refs=tuple(node.node_ref for node in chain[:17]),
        input_slot_refs=tuple(f"slot:{index:03d}" for index in range(17)),
    )
    # The root's predecessors are topologically ordered and the final root remains last.
    nodes_with_fan_in = (*chain[:17], fan_in)
    too_wide = ProofCertificateV2(
        proof_ref="proof:wide",
        scope_digest="f" * 64,
        root_node_ref=fan_in.node_ref,
        nodes=nodes_with_fan_in,
        evidence_refs=(),
        assumption_refs=(),
        created_at="2026-12-21T12:00:00+00:00",
        rule_protocol_digest=rule_protocol_digest_v2(nodes_with_fan_in),
    )
    assert "PROOF_CERTIFICATE_V2_FAN_IN_EXCEEDED" in too_wide.validate()


def test_v2_certificate_payload_rejects_unknown_fields_and_digest_tampering():
    payload = make_certificate_v2().to_payload()
    payload["unrecognized"] = "ignored?"
    with pytest.raises(ValueError, match="PAYLOAD_FIELDS_INVALID"):
        ProofCertificateV2.from_payload(payload)

    payload = make_certificate_v2().to_payload()
    payload["nodes"][0]["claim_ref"] = "claim:tampered"
    with pytest.raises(ValueError, match="CONTENT_ADDRESS_MISMATCH|INVALID"):
        ProofCertificateV2.from_payload(payload)


def test_v2_certificate_rejects_oversized_output_scalars():
    certificate = make_certificate_v2()
    root = certificate.nodes[-1]
    output = {
        "structure_ref": "structure:root",
        "assignment": {"amount": 1 << 5000},
        "effect": "ALLOW",
    }
    bad_root = replace(root, output_structure=output, output_digest=digest(output))
    nodes = (certificate.nodes[0], bad_root)
    bad = replace(certificate, nodes=nodes)
    assert "PROOF_CERTIFICATE_V2_OUTPUT_ASSIGNMENT_INVALID" in bad.validate()
