from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import sqlite3
import pytest

from lcse_nextgen import (
    CandidateFormalReceipt, CandidateState, CheckStatus, FourValue,
    HMACCandidateFormalVerifier, HMACEvidenceVerifier, SemanticCandidate,
    ClaimRecord, EvidenceRecord, EvidenceVerification, SQLiteCandidateStore,
)
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import EvidenceGraph

NOW = datetime.now(timezone.utc)
CLAIM = ClaimRecord("claim:candidate-store", "entity:1", "predicate:active", "true", "tenant-a", "sem:1")
EVIDENCE_VERIFIER = HMACEvidenceVerifier(b"candidate-store-evidence-key-at-least-32-bytes!!", "ev:v1")
FORMAL_VERIFIER = HMACCandidateFormalVerifier(b"candidate-store-formal-key-at-least-32-bytes!!", "formal:v1")

def candidate():
    return SemanticCandidate("candidate:store", "RELATION", {"predicate": "active"},
        ("evidence:store",), "generator:test", "1.0", "tenant-a")

def evidence():
    payload = {"claim": CLAIM.claim_id, "result": True}
    return EvidenceRecord("evidence:store", CLAIM.claim_id, "SUPPORTS", "source:1",
        "family:1", "tenant-a", (NOW-timedelta(minutes=1)).isoformat(),
        payload, digest(payload), EvidenceVerification.VERIFIED,
        (NOW+timedelta(hours=1)).isoformat(), ("source-doc:1",))

def formal_receipt(c):
    return FORMAL_VERIFIER.sign(c, scope_id="tenant-a", status=CheckStatus.PASS,
        checked_at=(NOW-timedelta(minutes=1)).isoformat(), expires_at=(NOW+timedelta(hours=1)).isoformat())

def evidence_assessment():
    record = evidence()
    receipt = EVIDENCE_VERIFIER.sign(record, verified_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=(NOW+timedelta(hours=1)).isoformat())
    graph = EvidenceGraph((CLAIM,), (record,), verification_receipts=(receipt,), verifier=EVIDENCE_VERIFIER)
    return graph.assess(CLAIM.claim_id, "tenant-a", now=NOW, evidence_ids=("evidence:store",), subject_ref="candidate:store")

def store(path):
    return SQLiteCandidateStore(path, verifier=EVIDENCE_VERIFIER, formal_verifier=FORMAL_VERIFIER)

def test_sqlite_candidate_store_persists_receipts_versions_and_admissibility(tmp_path):
    path = tmp_path / "candidate.db"
    registry = store(path)
    c = candidate()
    first, created = registry.register(c, scope_id="tenant-a", claim_id=CLAIM.claim_id)
    assert created and first.version == 1
    replay, created_again = registry.register(c, scope_id="tenant-a", claim_id=CLAIM.claim_id)
    assert not created_again and replay == first
    second = registry.mark_well_formed(c.candidate_id, expected_version=1, receipt=formal_receipt(c))
    assert second.state is CandidateState.WELL_FORMED and second.version == 2
    third = registry.assess(c.candidate_id, expected_version=2, assessment=evidence_assessment())
    assert third.state is CandidateState.VALIDATED_WITHIN_SCOPE and third.version == 3
    assert third.formal_receipt is not None and third.evidence_assessment is not None
    assert registry.is_admissible(c.candidate_id, now=NOW)
    reopened = store(path)
    assert reopened.get(c.candidate_id) == third
    assert reopened.is_admissible(c.candidate_id, now=NOW)
    assert reopened.snapshot().snapshot_digest == registry.snapshot().snapshot_digest
    assert reopened.verify_integrity()

def test_sqlite_candidate_store_expected_version_is_atomic(tmp_path):
    registry = store(tmp_path / "candidate.db")
    c = candidate()
    registry.register(c, scope_id="tenant-a", claim_id=CLAIM.claim_id)
    registry.mark_well_formed(c.candidate_id, expected_version=1, receipt=formal_receipt(c))
    with pytest.raises(ValueError, match="STALE_VERSION"):
        registry.assess(c.candidate_id, expected_version=1, assessment=evidence_assessment())
    assert registry.get(c.candidate_id).version == 2
    assert registry.verify_integrity()

def test_sqlite_candidate_store_rejects_invalid_receipts_without_mutation(tmp_path):
    registry = store(tmp_path / "candidate.db")
    c = candidate()
    registry.register(c, scope_id="tenant-a", claim_id=CLAIM.claim_id)
    bad = replace(formal_receipt(c), candidate_digest="0" * 64)
    with pytest.raises(ValueError, match="FORMAL_ASSESSMENT_UNTRUSTED"):
        registry.mark_well_formed(c.candidate_id, expected_version=1, receipt=bad)
    assert registry.get(c.candidate_id).state is CandidateState.PROPOSED_UNVERIFIED
    assert registry.verify_integrity()

def test_sqlite_candidate_store_detects_record_and_event_tampering(tmp_path):
    path = tmp_path / "candidate.db"
    registry = store(path)
    c = candidate()
    registry.register(c, scope_id="tenant-a", claim_id=CLAIM.claim_id)
    assert registry.verify_integrity()
    with sqlite3.connect(path) as db:
        db.execute("UPDATE lcse_candidate SET record_json=? WHERE candidate_id=?",
            (json.dumps({"tampered": True}), c.candidate_id))
    assert not registry.verify_integrity()
    with pytest.raises(ValueError, match="STORE_INTEGRITY_FAILED"):
        registry.get(c.candidate_id)
