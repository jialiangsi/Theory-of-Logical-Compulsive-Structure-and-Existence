from dataclasses import replace
from datetime import datetime, timezone

import pytest

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.proof_certificate import ProofCertificate, ProofCertificateNode, rule_protocol_digest_for_nodes
from lcse_nextgen.proof_certificate_store import InMemoryProofCertificateStore


def make_certificate():
    first_output = {"structure_ref": "structure:premise", "value": True}
    first = ProofCertificateNode(
        "proof-node:1", "rule:axiom", "v1", (), ("evidence:1",),
        ("assumption:1",), first_output, digest(first_output), digest({"rule": "axiom"}),
    )
    root_output = {"structure_ref": "structure:conclusion", "value": True}
    root = ProofCertificateNode(
        "proof-node:2", "rule:derive", "v3", ("proof-node:1",), (),
        (), root_output, digest(root_output), digest({"rule": "derive"}),
    )
    return ProofCertificate(
        proof_ref="proof:certificate-1",
        scope_digest="a" * 64,
        root_node_ref="proof-node:2",
        nodes=(first, root),
        evidence_refs=("evidence:1",),
        assumption_refs=("assumption:1",),
        created_at=datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc).isoformat(),
        rule_protocol_digest=rule_protocol_digest_for_nodes((first, root)),
    )


def test_proof_certificate_is_content_addressed_and_round_trips():
    certificate = make_certificate()
    assert certificate.validate() == ()
    payload = certificate.to_payload()
    restored = ProofCertificate.from_payload(payload)
    assert restored == certificate
    assert restored.certificate_digest == certificate.certificate_digest
    assert restored.certificate_ref == "proof-cert:" + restored.certificate_digest


def test_proof_certificate_rejects_dag_scope_and_reference_mutations():
    certificate = make_certificate()
    invalid_order = replace(
        certificate, nodes=(certificate.nodes[1], certificate.nodes[0]),
    )
    assert "PROOF_CERTIFICATE_DAG_NOT_TOPOLOGICAL" in invalid_order.validate()

    bad_evidence = replace(certificate, evidence_refs=())
    assert "PROOF_CERTIFICATE_EVIDENCE_SET_MISMATCH" in bad_evidence.validate()

    bad_scope = replace(certificate, scope_digest="not-a-digest")
    assert "PROOF_CERTIFICATE_SCOPE_DIGEST_INVALID" in bad_scope.validate()

    bad_root = replace(certificate, root_node_ref="proof-node:missing")
    assert "PROOF_CERTIFICATE_ROOT_NODE_INVALID" in bad_root.validate()

    extra_output = {"structure_ref": "structure:disconnected"}
    extra = ProofCertificateNode(
        "proof-node:disconnected", "rule:unused", "v1", (), (), (),
        extra_output, digest(extra_output), digest({"rule": "unused"}),
    )
    disconnected = replace(
        certificate, nodes=(certificate.nodes[0], extra, certificate.nodes[1]),
    )
    assert "PROOF_CERTIFICATE_DAG_HAS_DISCONNECTED_NODES" in disconnected.validate()


def test_proof_certificate_store_is_idempotent_and_immutable():
    store = InMemoryProofCertificateStore()
    certificate = make_certificate()
    first = store.put(certificate)
    second = store.put(certificate)
    assert first == second
    assert len(store) == 1
    assert store.get(certificate.certificate_digest) == certificate
    assert store.verify_integrity()

    changed = replace(certificate, created_at="2026-12-21T11:00:00+00:00")
    assert changed.certificate_digest != certificate.certificate_digest
    store.put(changed)
    assert len(store) == 2
