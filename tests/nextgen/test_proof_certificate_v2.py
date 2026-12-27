from dataclasses import replace

import pytest

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.proof_certificate import proof_certificate_from_payload
from lcse_nextgen.proof_certificate_store import InMemoryProofCertificateStore
from lcse_nextgen.proof_certificate_v2 import (
    ProofCertificateNodeV2,
    ProofCertificateV2,
    P_ID_IDENTITY_NODE_KIND,
    P_ID_IDENTITY_RULE_DIGEST,
    P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
    P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
    build_p_id_identity_certificate_v2,
    build_p_id_counterfactual_denial_certificate_v2,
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


def make_p_id_identity_certificate_v2(selected_predicate_refs=None):
    return build_p_id_identity_certificate_v2(
        proof_ref="proof:p-id-composed:" + "a" * 64,
        identity_proof_ref="proof:p-id:" + "b" * 64,
        scope_digest="c" * 64,
        claim_ref="claim:deployment:valid",
        evidence_refs=(
            "evidence:deployment:coverage",
            "evidence:deployment:unique",
        ),
        target_structure_ref="deployment:valid",
        identity_contract_ref="ps-identity-contract-sha256:" + "d" * 64,
        receipt_ref="p-id-receipt-sha256:" + "e" * 64,
        certificate_ref="ps-certificate-sha256:" + "f" * 64,
        certificate_digest="f" * 64,
        projection_digest="1" * 64,
        source_evidence_snapshot_digest="2" * 64,
        scope_evidence_snapshot_digest="3" * 64,
        rule_snapshot_ref="rule-snapshot:deployment",
        rule_snapshot_digest="4" * 64,
        candidate_language_digest="5" * 64,
        checker_version="eag-ps-checker:0.2.0",
        created_at="2026-12-23T12:00:00+00:00",
        selected_predicate_refs=selected_predicate_refs,
    )


def test_v2_certificate_supports_typed_p_id_identity_leaf_and_round_trips():
    certificate = make_p_id_identity_certificate_v2()
    assert certificate.validate() == ()
    node = certificate.nodes[0]
    assert node.node_kind == P_ID_IDENTITY_NODE_KIND
    assert node.rule_digest == P_ID_IDENTITY_RULE_DIGEST
    assert node.evidence_refs == (
        "evidence:deployment:coverage",
        "evidence:deployment:unique",
    )
    assert certificate.evidence_refs == node.evidence_refs
    payload = certificate.to_payload()
    assert payload["nodes"][0]["node_kind"] == P_ID_IDENTITY_NODE_KIND
    restored = ProofCertificateV2.from_payload(payload)
    assert restored == certificate
    assert restored.certificate_digest == certificate.certificate_digest



def test_v2_certificate_supports_typed_p_id_counterfactual_denial_root():
    selected = ("predicate:source-core",)
    source_certificate = make_p_id_identity_certificate_v2(selected)
    witness_payload = {
        "schema": "lcse-ecological-environment-denial-witness/1",
        "source_ref": "deployment:valid",
        "target_ref": "deployment:derived",
        "parameter_ref": "parameter:environment",
        "boundary_digest": "a" * 64,
        "counterfactual_scope_digest": "b" * 64,
        "counterfactual_evidence_snapshot_digest": "c" * 64,
        "candidate_language_digest": "5" * 64,
        "selected_predicate_refs": list(selected),
        "universe": ["deployment:valid"],
        "truth_table": [["predicate:source-core", [["deployment:valid", "FALSE"]]]],
        "denial_evidence_refs": ["evidence:denial"],
        "counterfactual_contract_ref": "ps-identity-contract-sha256:" + "d" * 64,
        "counterfactual_contract_payload": {
            "contract_ref": "ps-identity-contract-sha256:" + "d" * 64,
            "signature": "test-signature",
        },
        "counterfactual_projection_digest": "e" * 64,
    }
    witness_body = {**witness_payload, "witness_digest": digest(witness_payload)}
    evidence_refs = (
        "evidence:denial",
        "evidence:deployment:coverage",
        "evidence:deployment:unique",
        "evidence:target:provenance",
    )
    certificate = build_p_id_counterfactual_denial_certificate_v2(
        proof_ref="proof:environment-denial:" + "f" * 64,
        scope_digest="9" * 64,
        source_identity_certificate=source_certificate,
        relation_ref="relation:environment-derivation",
        denied_target_ref="deployment:derived",
        counterfactual_contract_ref=witness_payload["counterfactual_contract_ref"],
        counterfactual_contract_payload=witness_payload["counterfactual_contract_payload"],
        counterfactual_scope_digest=witness_payload["counterfactual_scope_digest"],
        counterfactual_evidence_snapshot_digest=witness_payload[
            "counterfactual_evidence_snapshot_digest"
        ],
        counterfactual_projection_digest=witness_payload["counterfactual_projection_digest"],
        candidate_language_digest=witness_payload["candidate_language_digest"],
        selected_predicate_refs=selected,
        truth_table_digest=digest(witness_payload["truth_table"]),
        denial_evidence_refs=("evidence:denial",),
        evidence_refs=evidence_refs,
        witness_body=witness_body,
        checker_version="eag-ps-checker:0.2.0",
        p_id_reference_rule_digest="a" * 64,
        created_at="2026-12-23T12:00:00+00:00",
    )
    assert certificate.validate() == ()
    assert certificate.nodes[-1].node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
    assert certificate.nodes[-1].rule_digest == P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST
    assert certificate.nodes[0].output_structure["assignment"]["source_kind"] == "P_ID_RECEIPT"
    assert certificate.nodes[-1].input_node_refs == (certificate.nodes[0].node_ref,)
    # The referenced P_id identity proof keeps its own evidence on the source
    # attestation; the counterfactual denial node carries only denial-frame evidence.
    assert certificate.nodes[-1].evidence_refs == ("evidence:denial",)
    assert certificate.evidence_refs == ("evidence:denial",)
    assert certificate.nodes[0].evidence_refs == ()
    assert ProofCertificateV2.from_payload(certificate.to_payload()) == certificate

    parent = certificate.nodes[0]
    output = dict(parent.output_structure)
    assignment = dict(output["assignment"])
    assignment["proof_ref"] = "proof:p-id:" + "0" * 64
    output["effect"] = "ECOLOGICAL_PROOF_REFERENCE:" + assignment["proof_ref"] + ":PROVEN"
    output["assignment"] = assignment
    tampered_parent = replace(parent, output_structure=output, output_digest=digest(output))
    tampered_nodes = (tampered_parent, certificate.nodes[-1])
    tampered = replace(
        certificate, nodes=tampered_nodes,
        rule_protocol_digest=rule_protocol_digest_v2(tampered_nodes),
    )
    assert (
        "PROOF_CERTIFICATE_V2_P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_INPUT_INVALID"
        in tampered.validate()
    )


def test_v2_certificate_rejects_p_id_node_type_rule_and_identity_binding_tampering():
    certificate = make_p_id_identity_certificate_v2()
    node = certificate.nodes[0]

    bad_kind = replace(node, node_kind="UNKNOWN_NODE")
    assert "PROOF_CERTIFICATE_V2_NODE_KIND_UNSUPPORTED" in bad_kind.validate()

    bad_rule = replace(node, rule_digest="a" * 64)
    assert "PROOF_CERTIFICATE_V2_P_ID_NODE_RULE_BINDING_INVALID" in bad_rule.validate()

    output = dict(node.output_structure)
    assignment = dict(output["assignment"])
    assignment["certificate_digest"] = "0" * 64
    output["assignment"] = assignment
    bad_binding = replace(node, output_structure=output, output_digest=digest(output))
    assert "PROOF_CERTIFICATE_V2_P_ID_NODE_BINDING_INVALID" in bad_binding.validate()

    output = dict(node.output_structure)
    assignment = dict(output["assignment"])
    assignment["scope_digest"] = "not-a-sha256-digest"
    output["assignment"] = assignment
    bad_scope_binding = replace(node, output_structure=output, output_digest=digest(output))
    assert "PROOF_CERTIFICATE_V2_P_ID_NODE_BINDING_INVALID" in bad_scope_binding.validate()

    # The enclosing proof DAG scope is distinct from the participant P_id scope.
    enclosing_scope = replace(certificate, scope_digest="9" * 64)
    assert enclosing_scope.validate() == ()
