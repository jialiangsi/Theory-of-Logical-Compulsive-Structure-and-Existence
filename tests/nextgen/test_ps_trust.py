from datetime import datetime, timedelta, timezone
from dataclasses import replace

from lcse_nextgen.eag_ps import (
    digest, evaluate_candidate_table, generate_finite_candidates, mark_generation_incomplete, solve_ps,
)
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceGraph, EvidenceRecord, EvidenceVerification,
    EvidenceVerificationReceipt, HMACEvidenceVerifier,
)
from lcse_nextgen.model import FourValue
from lcse_nextgen.ps_trust import HMACPSTrustVerifier, verify_ps_trust_admission


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
EVIDENCE_VERIFIER = HMACEvidenceVerifier(
    b"ps-trust-evidence-verifier-key-32-bytes-minimum!!", "evidence-verifier:v1",
)
TRUST_VERIFIER = HMACPSTrustVerifier(
    b"ps-trust-attestation-key-32-bytes-minimum!!", "ps-trust-verifier:v1",
)


def build_context(*, evidence_claim_id="claim:1", evidence_valid_until=""):
    claim = ClaimRecord(
        "claim:1", "structure:target", "contract:identity", "identity:stable",
        "scope:1", "sem:1",
    )
    payload = {"kind": "A", "source": "registry:1"}
    record = EvidenceRecord(
        "evidence:1", evidence_claim_id, "SUPPORTS", "source:registry:1",
        "registry", "scope:1", (NOW - timedelta(minutes=5)).isoformat(),
        payload, digest(payload), EvidenceVerification.VERIFIED, evidence_valid_until,
    )
    evidence_receipt = EVIDENCE_VERIFIER.sign(
        record, verified_at=(NOW - timedelta(minutes=4)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    claims = (claim,) if evidence_claim_id == "claim:1" else (
        claim,
        ClaimRecord(
            "claim:other", "structure:other", "contract:other", "identity:other",
            "scope:1", "sem:1",
        ),
    )
    graph = EvidenceGraph(
        claims, (record,), verification_receipts=(evidence_receipt,),
        verifier=EVIDENCE_VERIFIER,
    )
    generation = generate_finite_candidates(
        {"kind": "String"}, {"kind": ["A"]},
    )
    universe = ("object:other", "object:target")
    target = ("object:target",)
    truth_table = evaluate_candidate_table(generation, [
        {"id": "object:target", "kind": "A"},
        {"id": "object:other", "kind": "B"},
    ])
    result = solve_ps(
        generation, universe=universe, target=target, truth_table=truth_table,
        anchor_ref="structure:target", scope_ref="scope:1",
        evidence_refs=("evidence:1",), precision="DECLARED",
    )
    receipt = TRUST_VERIFIER.sign(
        receipt_id="trust-receipt:1", certificate_ref="certificate:1",
        certificate_digest=digest(dict(result.certificate)),
        target_structure_ref="structure:target",
        identity_contract_ref="contract:identity", scope_id="scope:1",
        semantic_version="sem:1", evidence_snapshot_ref="snapshot:1",
        evidence_snapshot_digest=graph.snapshot_digest,
        checker_ref="independent-ps-checker:v1", issuer_ref="issuer:1",
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    return graph, generation, universe, target, truth_table, result, receipt


def verify(graph, generation, universe, target, truth_table, result, receipt):
    return verify_ps_trust_admission(
        receipt, certificate=result.certificate, generation=generation,
        universe=universe, target=target, truth_table=truth_table,
        evidence_graph=graph, verifier=TRUST_VERIFIER,
        certificate_ref="certificate:1", target_structure_ref="structure:target",
        identity_contract_ref="contract:identity", scope_id="scope:1",
        semantic_version="sem:1", evidence_snapshot_ref="snapshot:1",
        anchor_ref="structure:target", precision="DECLARED",
        claim_id="claim:1", checker_ref="independent-ps-checker:v1",
        issuer_ref="issuer:1", now=NOW,
    )


def test_ps_trust_admission_checks_certificate_evidence_and_signature():
    graph, generation, universe, target, truth_table, result, receipt = build_context()
    assert result.status.value == "CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE"
    assert verify(graph, generation, universe, target, truth_table, result, receipt)


def test_ps_trust_admission_rejects_tampered_certificate_and_cross_claim_evidence():
    graph, generation, universe, target, truth_table, result, receipt = build_context()
    forged = replace(result, certificate={**result.certificate, "selected": []})
    assert not verify(graph, generation, universe, target, truth_table, forged, receipt)

    other_claim_graph, generation, universe, target, truth_table, result, receipt = build_context(
        evidence_claim_id="claim:other",
    )
    assert not verify(other_claim_graph, generation, universe, target, truth_table, result, receipt)


def test_ps_trust_admission_rejects_incomplete_candidate_language():
    graph, generation, universe, target, truth_table, result, receipt = build_context()
    incomplete = mark_generation_incomplete(generation, reason="external-candidate-source-incomplete")
    assert not verify(graph, incomplete, universe, target, truth_table, result, receipt)


def test_ps_trust_admission_rejects_expired_evidence_even_with_valid_attestation():
    graph, generation, universe, target, truth_table, result, receipt = build_context(
        evidence_valid_until="2026-12-20T00:00:00Z",
    )
    assert not verify(graph, generation, universe, target, truth_table, result, receipt)
