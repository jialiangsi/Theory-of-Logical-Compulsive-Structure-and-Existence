from datetime import datetime, timedelta, timezone
from dataclasses import replace

from lcse_nextgen.eag_ps import (
    canonical_json, digest, generate_finite_candidates, mark_generation_incomplete, solve_ps,
)
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceGraph, EvidenceRecord, EvidenceVerification,
    HMACEvidenceVerifier,
)
from lcse_nextgen.ps_evidence import build_ps_evidence_bindings, derive_ps_truth_table
import lcse_nextgen.eag_ps as eag_ps
from lcse_nextgen.ps_trust import (
    HMACPSTrustVerifier, PSTrustAdmissionStatus, verify_ps_trust_admission,
    verify_ps_trust_admission_detailed,
)


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
EVIDENCE_VERIFIER = HMACEvidenceVerifier(
    b"ps-trust-evidence-verifier-key-32-bytes-minimum!!", "evidence-verifier:v1",
)
TRUST_VERIFIER = HMACPSTrustVerifier(
    b"ps-trust-attestation-key-32-bytes-minimum!!", "ps-trust-verifier:v1",
    checker_ref="independent-ps-checker:v1", issuer_ref="issuer:1",
)


def build_context(*, evidence_valid_until=""):
    universe = ("object:other", "object:target")
    target = ("object:target",)
    claims = (
        ClaimRecord(
            "claim:identity", "structure:target", "contract:identity",
            canonical_json({"universe": universe, "target": target}),
            "scope:1", "sem:1",
        ),
        ClaimRecord(
            "claim:exists:target", "object:target", "exists:kind", "true",
            "scope:1", "sem:1",
        ),
        ClaimRecord(
            "claim:value:target:A", "object:target", "kind", '"A"',
            "scope:1", "sem:1",
        ),
        ClaimRecord(
            "claim:exists:other", "object:other", "exists:kind", "true",
            "scope:1", "sem:1",
        ),
        ClaimRecord(
            "claim:value:other:A", "object:other", "kind", '"A"',
            "scope:1", "sem:1",
        ),
    )
    claim_by_id = {claim.claim_id: claim for claim in claims}
    specifications = (
        ("evidence:identity", "claim:identity", "SUPPORTS"),
        ("evidence:exists:target", "claim:exists:target", "SUPPORTS"),
        ("evidence:value:target:A", "claim:value:target:A", "SUPPORTS"),
        ("evidence:exists:other", "claim:exists:other", "SUPPORTS"),
        ("evidence:value:other:A", "claim:value:other:A", "REFUTES"),
    )
    records = []
    receipts = []
    for evidence_id, claim_id, polarity in specifications:
        payload = {"claim_id": claim_id, "evidence_id": evidence_id, "polarity": polarity}
        record = EvidenceRecord(
            evidence_id, claim_id, polarity, "source:" + evidence_id, "registry",
            "scope:1", (NOW - timedelta(minutes=5)).isoformat(), payload,
            digest(payload), EvidenceVerification.VERIFIED,
            evidence_valid_until if claim_id != "claim:identity" else "",
        )
        records.append(record)
        receipts.append(EVIDENCE_VERIFIER.sign(
            record, verified_at=(NOW - timedelta(minutes=4)).isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
        ))
    graph = EvidenceGraph(
        claims, tuple(records), verification_receipts=tuple(receipts),
        verifier=EVIDENCE_VERIFIER,
    )
    generation = generate_finite_candidates(
        {"kind": "String"}, {"kind": ["A"]},
    )
    bindings = build_ps_evidence_bindings(
        graph, universe=universe, schema={"kind": "String"},
        scope_id="scope:1", semantic_version="sem:1",
    )
    projection = derive_ps_truth_table(
        generation, universe=universe, evidence_graph=graph, bindings=bindings,
        scope_id="scope:1", semantic_version="sem:1", now=NOW,
        frame_claim_id="claim:identity", target_structure_ref="structure:target",
        identity_contract_ref="contract:identity", target=target,
    )
    result = solve_ps(
        generation, universe=universe, target=target,
        truth_table=projection.truth_table, anchor_ref="structure:target",
        scope_ref="scope:1", evidence_refs=projection.evidence_refs,
        precision="DECLARED",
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
    return graph, generation, universe, target, bindings, projection, result, receipt


def verify(graph, generation, universe, target, bindings, projection, result, receipt, verifier=TRUST_VERIFIER):
    return verify_ps_trust_admission(
        receipt, certificate=result.certificate, generation=generation,
        universe=universe, target=target, truth_table=projection.truth_table,
        evidence_graph=graph, evidence_bindings=bindings, verifier=verifier,
        certificate_ref="certificate:1", target_structure_ref="structure:target",
        identity_contract_ref="contract:identity", scope_id="scope:1",
        semantic_version="sem:1", evidence_snapshot_ref="snapshot:1",
        anchor_ref="structure:target", precision="DECLARED",
        claim_id="claim:identity", checker_ref="independent-ps-checker:v1",
        issuer_ref="issuer:1", now=NOW,
    )


def test_ps_trust_admission_checks_derived_truth_table_evidence_and_signature():
    graph, generation, universe, target, bindings, projection, result, receipt = build_context()
    assert result.status.value == "CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE"
    assert projection.evidence_refs == tuple(sorted({
        "evidence:identity", "evidence:exists:target", "evidence:value:target:A",
        "evidence:exists:other", "evidence:value:other:A",
    }))
    assert verify(graph, generation, universe, target, bindings, projection, result, receipt)


def test_ps_trust_admission_rejects_tampered_certificate_and_cross_claim_binding():
    graph, generation, universe, target, bindings, projection, result, receipt = build_context()
    forged = replace(result, certificate={**result.certificate, "selected": []})
    assert not verify(graph, generation, universe, target, bindings, projection, forged, receipt)

    target_binding = next(item for item in bindings if item.object_ref == "object:target")
    other_presence = next(item.presence_claim_id for item in bindings if item.object_ref == "object:other")
    forged_bindings = tuple(
        replace(item, presence_claim_id=other_presence) if item == target_binding else item
        for item in bindings
    )
    assert not verify(graph, generation, universe, target, forged_bindings, projection, result, receipt)


def test_ps_trust_verifier_can_pin_checker_and_issuer_identity():
    graph, generation, universe, target, bindings, projection, result, receipt = build_context()
    wrong_checker = HMACPSTrustVerifier(
        b"ps-trust-attestation-key-32-bytes-minimum!!", "ps-trust-verifier:v1",
        checker_ref="untrusted-checker:v1", issuer_ref="issuer:1",
    )
    assert not verify(
        graph, generation, universe, target, bindings, projection, result, receipt,
        verifier=wrong_checker,
    )


def test_ps_trust_admission_rejects_incomplete_candidate_language():
    graph, generation, universe, target, bindings, projection, result, receipt = build_context()
    incomplete = mark_generation_incomplete(generation, reason="external-candidate-source-incomplete")
    assert not verify(graph, incomplete, universe, target, bindings, projection, result, receipt)


def test_ps_trust_admission_rejects_expired_evidence_even_with_valid_checker_receipt():
    graph, generation, universe, target, bindings, projection, result, receipt = build_context(
        evidence_valid_until="2026-12-20T00:00:00Z",
    )
    assert projection.evidence_refs == ("evidence:identity",)
    assert result.status.value != "CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE"
    assert not verify(graph, generation, universe, target, bindings, projection, result, receipt)


def verify_detailed(graph, generation, universe, target, bindings, projection, result, receipt, verifier=TRUST_VERIFIER):
    return verify_ps_trust_admission_detailed(
        receipt, certificate=result.certificate, generation=generation,
        universe=universe, target=target, truth_table=projection.truth_table,
        evidence_graph=graph, evidence_bindings=bindings, verifier=verifier,
        certificate_ref="certificate:1", target_structure_ref="structure:target",
        identity_contract_ref="contract:identity", scope_id="scope:1",
        semantic_version="sem:1", evidence_snapshot_ref="snapshot:1",
        anchor_ref="structure:target", precision="DECLARED",
        claim_id="claim:identity", checker_ref="independent-ps-checker:v1",
        issuer_ref="issuer:1", now=NOW,
    )


def test_ps_trust_admission_detailed_preserves_pass_and_reject_statuses():
    graph, generation, universe, target, bindings, projection, result, receipt = build_context()
    assert verify_detailed(graph, generation, universe, target, bindings, projection, result, receipt).status is PSTrustAdmissionStatus.PASS
    forged = replace(receipt, signature="00" * 32)
    assert verify_detailed(graph, generation, universe, target, bindings, projection, result, forged).status is PSTrustAdmissionStatus.FAIL


def test_ps_trust_admission_detailed_preserves_incomplete_and_expired_evidence_as_inconclusive():
    graph, generation, universe, target, bindings, projection, result, receipt = build_context()
    incomplete = mark_generation_incomplete(generation, reason="candidate-source-incomplete")
    outcome = verify_detailed(graph, incomplete, universe, target, bindings, projection, result, receipt)
    assert outcome.status is PSTrustAdmissionStatus.INCONCLUSIVE
    assert outcome.issues == ("P_ID_CANDIDATE_LANGUAGE_OR_CERTIFICATE_INCOMPLETE",)

    expired_context = build_context(evidence_valid_until="2026-12-20T00:00:00Z")
    outcome = verify_detailed(*expired_context)
    assert outcome.status is PSTrustAdmissionStatus.INCONCLUSIVE


def test_ps_trust_admission_detailed_preserves_checker_resource_exhaustion(monkeypatch):
    graph, generation, universe, target, bindings, projection, result, receipt = build_context()
    monkeypatch.setattr(eag_ps, "MAX_DP_TRANSITIONS", 0)
    outcome = verify_detailed(graph, generation, universe, target, bindings, projection, result, receipt)
    assert outcome.status is PSTrustAdmissionStatus.INCONCLUSIVE
    assert outcome.issues[0].startswith("P_ID_CERTIFICATE_CHECKER_RESOURCE_LIMIT:")


def test_ps_trust_admission_marks_changed_evidence_snapshot_inconclusive():
    graph, generation, universe, target, bindings, projection, result, receipt = build_context()
    changed_graph = EvidenceGraph(
        tuple(graph.claims.values()) + (
            ClaimRecord("claim:extra", "object:extra", "kind", '"extra"', "scope:1", "sem:1"),
        ),
        tuple(graph.records.values()),
        verification_receipts=tuple(graph.receipts.values()),
        verifier=EVIDENCE_VERIFIER,
    )
    outcome = verify_detailed(
        changed_graph, generation, universe, target, bindings, projection, result, receipt,
    )
    assert outcome.status is PSTrustAdmissionStatus.INCONCLUSIVE
    assert outcome.issues == ("P_ID_EVIDENCE_SNAPSHOT_CHANGED_REVALIDATION_REQUIRED",)
