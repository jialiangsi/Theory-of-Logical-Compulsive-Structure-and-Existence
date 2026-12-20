from dataclasses import replace
from datetime import datetime, timedelta, timezone

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceGraph, EvidenceRecord, EvidenceVerification,
    HMACEvidenceVerifier,
)
from lcse_nextgen.model import FourValue, ThinkGraph
from lcse_nextgen.sir_v2 import (
    AbstractionLayer, ComputationPrecision, SIRAnchor, SIRModuleV2,
    StructuralPrecision, SIR_V2_VERSION, validate_sir_v2,
)

NOW = datetime.now(timezone.utc)
VERIFIER = HMACEvidenceVerifier(b"sir-v2-evidence-key-at-least-32-bytes-long!!", "sir-v2-evidence:v1")
CLAIM = ClaimRecord("claim:sir-v2", "target:1", "predicate:active", "true", "tenant-sir", "sem:1")

def evidence_record():
    payload = {"assertion":"active"}
    return EvidenceRecord("evidence:sir-v2", CLAIM.claim_id, "SUPPORTS", "source:sir-v2",
        "family:sir-v2", CLAIM.scope_id, (NOW-timedelta(minutes=1)).isoformat(),
        payload, digest(payload), EvidenceVerification.VERIFIED,
        (NOW+timedelta(hours=1)).isoformat(), ("source-doc:sir-v2",))

def make_sir():
    anchor = SIRAnchor("anchor:1", "target:1", CLAIM.scope_id, 1,
        StructuralPrecision.EXISTENCE, ("evidence:sir-v2",), (), (), (), "context:1", FourValue.TRUE)
    return SIRModuleV2(
        "sir-v2:1", SIR_V2_VERSION, "sem:1", CLAIM.scope_id,
        AbstractionLayer.INTENT, StructuralPrecision.EXISTENCE,
        ComputationPrecision.DEFAULT_BASIC, anchor, (), (), (), (), (),
        "evidence-graph:1", "target:1", 1, "identity:1", (), (), (),
        ThinkGraph("graph:1", (), (), (), 1, "budget:1", "termination:1"),
        (), "evidence-snapshot:1", (), (), (), ("source-doc:sir-v2",)
    )

def context_for(graph):
    return {"evidence_graph":graph, "evidence_graph_ref":"evidence-graph:1",
        "evidence_snapshot_ref":"evidence-snapshot:1",
        "evidence_snapshot_digest":graph.snapshot_digest, "now":NOW}

def test_sir_v2_rejects_forged_plain_verified_evidence_index():
    sir = make_sir()
    result = validate_sir_v2(sir, context={"evidence_index":{
        "evidence:sir-v2":{"integrity":"VALID","verification":"VERIFIED","scope_id":CLAIM.scope_id}
    },"now":NOW})
    assert "SIR_V2_TRUSTED_EVIDENCE_GRAPH_REQUIRED" in result.issues

def test_sir_v2_rejects_invalid_evidence_attestation_even_if_record_says_verified():
    record = evidence_record()
    receipt = VERIFIER.sign(record, verified_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=(NOW+timedelta(hours=1)).isoformat())
    graph = EvidenceGraph((CLAIM,), (record,), verification_receipts=(replace(receipt,signature="0"*64),),
        verifier=VERIFIER)
    result = validate_sir_v2(make_sir(), context=context_for(graph))
    assert "SIR_V2_EVIDENCE_ATTESTATION_INVALID:evidence:sir-v2" in result.issues

def test_sir_v2_accepts_only_matching_signed_evidence_snapshot_reference():
    record = evidence_record()
    receipt = VERIFIER.sign(record, verified_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=(NOW+timedelta(hours=1)).isoformat())
    graph = EvidenceGraph((CLAIM,), (record,), verification_receipts=(receipt,), verifier=VERIFIER)
    context = context_for(graph)
    result = validate_sir_v2(make_sir(), context=context)
    assert "SIR_V2_EVIDENCE_ATTESTATION_INVALID:evidence:sir-v2" not in result.issues
    assert result.valid is False  # other intentionally empty SIR sections remain invalid
    bad_context = dict(context, evidence_snapshot_digest="0"*64)
    assert "SIR_V2_EVIDENCE_SNAPSHOT_DIGEST_MISMATCH" in validate_sir_v2(make_sir(), context=bad_context).issues
