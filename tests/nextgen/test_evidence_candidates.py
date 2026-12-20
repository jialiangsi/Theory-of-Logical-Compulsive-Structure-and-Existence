from datetime import datetime,timedelta,timezone
from dataclasses import replace
import pytest
from lcse_nextgen.candidates import CandidateRegistry,CandidateState,HMACCandidateFormalVerifier
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import ClaimRecord,EvidenceGraph,EvidenceRecord,EvidenceVerification,EvidenceVerificationReceipt,HMACEvidenceVerifier
from lcse_nextgen.model import CheckStatus,FourValue,SemanticCandidate
NOW=datetime.now(timezone.utc)
CLAIM=ClaimRecord("claim:1","entity:1","predicate:active","true","tenant-a","sem:1")
VERIFIER=HMACEvidenceVerifier(b"test-evidence-verifier-key-32-bytes-minimum!!","test-verifier:v1")
FORMAL_VERIFIER=HMACCandidateFormalVerifier(b"test-formal-verifier-key-32-bytes-minimum!!","test-formal-checker:v1")
def mark_well_formed(registry,candidate_id,candidate,status=CheckStatus.PASS):
 receipt=FORMAL_VERIFIER.sign(candidate,scope_id=candidate.scope_id,status=status,
  checked_at=(NOW-timedelta(minutes=1)).isoformat(),expires_at=(NOW+timedelta(hours=1)).isoformat())
 return registry.mark_well_formed(candidate_id,receipt=receipt)
def graph(records):
 receipts=tuple(VERIFIER.sign(r,verified_at=(NOW-timedelta(minutes=5)).isoformat(),expires_at=(NOW+timedelta(hours=1)).isoformat())
  for r in records if r.verification is EvidenceVerification.VERIFIED)
 return EvidenceGraph((CLAIM,),records,verification_receipts=receipts,verifier=VERIFIER)
def ev(eid,polarity,family,verification=EvidenceVerification.VERIFIED,valid_until="",payload=None):
 payload=payload or {"source":eid,"value":polarity}
 return EvidenceRecord(eid,"claim:1",polarity,"source:"+eid,family,"tenant-a",(NOW-timedelta(hours=1)).isoformat(),payload,digest(payload),verification,valid_until)
def test_four_value_evidence_and_family_deduplication():
 g=graph((ev("e1","SUPPORTS","a"),ev("e2","SUPPORTS","a"),ev("e3","REFUTES","b")))
 a=g.assess("claim:1","tenant-a",now=NOW)
 assert a.value is FourValue.CONFLICT and len(a.supporting_refs)==1 and len(a.refuting_refs)==1
def test_unverified_source_does_not_count_as_fact():
 a=graph((ev("e1","SUPPORTS","a",EvidenceVerification.UNVERIFIED),)).assess("claim:1","tenant-a",now=NOW)
 assert a.value is FourValue.UNKNOWN and a.excluded[0][1]=="UNVERIFIED_SOURCE"
def test_expired_and_tampered_evidence_excluded():
 old=ev("e1","SUPPORTS","a",valid_until="2026-12-01T00:00:00Z")
 tampered=ev("e2","SUPPORTS","b");tampered=EvidenceRecord(**{**tampered.__dict__,"payload":{"bad":True}})
 a=graph((old,tampered)).assess("claim:1","tenant-a",now=NOW)
 assert a.value is FourValue.UNKNOWN and {x[1] for x in a.excluded}=={"EXPIRED","PAYLOAD_DIGEST_MISMATCH"}
def test_scope_mismatch_rejected():
 with pytest.raises(ValueError,match="SCOPE_MISMATCH"):EvidenceGraph((CLAIM,),()).assess("claim:1","tenant-b",now=NOW)
def test_candidate_must_pass_formal_and_evidence_checks():
 c=SemanticCandidate("c1","RELATION",{"predicate":"owns"},("e1",),"llm","1","tenant-a",status="VALIDATED")
 r=CandidateRegistry(verifier=VERIFIER,formal_verifier=FORMAL_VERIFIER);assert r.register(c,scope_id="tenant-a",claim_id=CLAIM.claim_id).state is CandidateState.PROPOSED_UNVERIFIED
 assert mark_well_formed(r,"c1",c).state is CandidateState.WELL_FORMED
 a=graph((ev("e1","SUPPORTS","a"),)).assess("claim:1","tenant-a",now=NOW,evidence_ids=("e1",),subject_ref="c1")
 admitted=r.assess("c1",a)
 assert admitted.state is CandidateState.VALIDATED_WITHIN_SCOPE and admitted.version==3
 assert admitted.formal_receipt is not None and admitted.evidence_assessment is a
 assert r.is_admissible("c1",now=NOW)
 assert not r.is_admissible("c1",now=NOW+timedelta(minutes=6))
def test_conflict_never_promotes_candidate():
 r=CandidateRegistry(verifier=VERIFIER,formal_verifier=FORMAL_VERIFIER);c=SemanticCandidate("c2","STRUCTURE",{},("e1","e2"),"llm","1","tenant-a")
 r.register(c,scope_id="tenant-a",claim_id=CLAIM.claim_id);mark_well_formed(r,"c2",c)
 a=graph((ev("e1","SUPPORTS","a"),ev("e2","REFUTES","b"))).assess("claim:1","tenant-a",now=NOW,evidence_ids=("e1","e2"),subject_ref="c2")
 assert r.assess("c2",a).state is CandidateState.EVIDENCE_CONFLICT

def test_verified_flag_without_external_attestation_is_not_trusted():
 record=ev("e-unattested","SUPPORTS","family")
 result=EvidenceGraph((CLAIM,),(record,),verifier=VERIFIER).assess("claim:1","tenant-a",now=NOW)
 assert result.value is FourValue.UNKNOWN
 assert result.excluded[0][1]=="VERIFICATION_ATTESTATION_REQUIRED"

def test_tampered_or_expired_verification_receipt_is_rejected():
 record=ev("e-receipt","SUPPORTS","family")
 receipt=VERIFIER.sign(record,verified_at="2026-12-20T01:00:00Z",expires_at="2026-12-22T00:00:00Z")
 bad=replace(receipt,signature="0"*64)
 result=EvidenceGraph((CLAIM,),(record,),verification_receipts=(bad,),verifier=VERIFIER).assess("claim:1","tenant-a",now=NOW)
 assert result.value is FourValue.UNKNOWN and result.excluded[0][1]=="VERIFICATION_ATTESTATION_INVALID"
 expired=VERIFIER.sign(record,verified_at="2026-12-19T01:00:00Z",expires_at="2026-12-20T00:00:00Z")
 result=EvidenceGraph((CLAIM,),(record,),verification_receipts=(expired,),verifier=VERIFIER).assess("claim:1","tenant-a",now=NOW)
 assert result.value is FourValue.UNKNOWN and result.excluded[0][1]=="VERIFICATION_ATTESTATION_INVALID"

def test_receipt_binding_prevents_cross_record_replay():
 first=ev("e-first","SUPPORTS","family")
 second=ev("e-second","SUPPORTS","family")
 receipt=VERIFIER.sign(first,verified_at="2026-12-20T01:00:00Z",expires_at="2026-12-22T00:00:00Z")
 result=EvidenceGraph((CLAIM,),(second,),verification_receipts=(replace(receipt,evidence_id="e-second"),),verifier=VERIFIER).assess("claim:1","tenant-a",now=NOW)
 assert result.value is FourValue.UNKNOWN and result.excluded[0][1]=="VERIFICATION_ATTESTATION_INVALID"

def test_verification_receipt_binds_claim_polarity_and_provenance():
 record=ev("e-bound","SUPPORTS","family")
 receipt=VERIFIER.sign(record,verified_at="2026-12-20T01:00:00Z",expires_at="2026-12-22T00:00:00Z")
 changed=replace(record,polarity="REFUTES")
 result=EvidenceGraph((CLAIM,),(changed,),verification_receipts=(receipt,),verifier=VERIFIER).assess("claim:1","tenant-a",now=NOW)
 assert result.value is FourValue.UNKNOWN
 assert result.excluded[0][1]=="VERIFICATION_ATTESTATION_INVALID"

def test_candidate_registry_rejects_forged_or_unattested_assessment():
 candidate=SemanticCandidate("c-forged","RELATION",{"predicate":"owns"},("e1",),"llm","1","tenant-a")
 registry=CandidateRegistry(verifier=VERIFIER,formal_verifier=FORMAL_VERIFIER)
 registry.register(candidate,scope_id="tenant-a",claim_id=CLAIM.claim_id)
 mark_well_formed(registry,"c-forged",candidate)
 assessment=graph((ev("e1","SUPPORTS","a"),)).assess("claim:1","tenant-a",now=NOW,evidence_ids=("e1",),subject_ref=candidate.candidate_id)
 forged=replace(assessment,value=FourValue.TRUE,excluded=(("e1","IGNORED"),))
 with pytest.raises(ValueError,match="ASSESSMENT_UNTRUSTED"):
  registry.assess("c-forged",forged)

def test_candidate_registry_binds_assessment_to_registered_claim_and_scope():
 candidate=SemanticCandidate("c-scope","RELATION",{"predicate":"owns"},("e1",),"llm","1","tenant-a")
 registry=CandidateRegistry(verifier=VERIFIER,formal_verifier=FORMAL_VERIFIER)
 registry.register(candidate,scope_id="tenant-a",claim_id="claim:other")
 mark_well_formed(registry,"c-scope",candidate)
 assessment=graph((ev("e1","SUPPORTS","a"),)).assess("claim:1","tenant-a",now=NOW,evidence_ids=("e1",),subject_ref=candidate.candidate_id)
 with pytest.raises(ValueError,match="CLAIM_MISMATCH"):
  registry.assess("c-scope",assessment)

def test_candidate_registry_rejects_expired_assessment_receipt_and_missing_verifier():
 candidate=SemanticCandidate("c-expired","RELATION",{"predicate":"owns"},("e1",),"llm","1","tenant-a")
 registry=CandidateRegistry(verifier=VERIFIER,formal_verifier=FORMAL_VERIFIER)
 registry.register(candidate,scope_id="tenant-a",claim_id=CLAIM.claim_id)
 mark_well_formed(registry,"c-expired",candidate)
 assessment=graph((ev("e1","SUPPORTS","a"),)).assess("claim:1","tenant-a",now=NOW,evidence_ids=("e1",),subject_ref="c-expired")
 expired_receipt=replace(assessment.receipt,expires_at="2020-01-01T00:00:00+00:00")
 with pytest.raises(ValueError,match="ASSESSMENT_UNTRUSTED"):
  registry.assess("c-expired",replace(assessment,receipt=expired_receipt))
 no_trust=CandidateRegistry(formal_verifier=FORMAL_VERIFIER)
 no_trust.register(candidate,scope_id="tenant-a",claim_id=CLAIM.claim_id)
 mark_well_formed(no_trust,"c-expired",candidate)
 with pytest.raises(ValueError,match="ASSESSMENT_UNTRUSTED"):
  no_trust.assess("c-expired",assessment)

def test_candidate_registry_rejects_forged_formal_check_receipt():
 candidate=SemanticCandidate("c-formal","RELATION",{"predicate":"owns"},("e1",),"llm","1","tenant-a")
 registry=CandidateRegistry(verifier=VERIFIER,formal_verifier=FORMAL_VERIFIER)
 registry.register(candidate,scope_id="tenant-a",claim_id=CLAIM.claim_id)
 receipt=FORMAL_VERIFIER.sign(candidate,scope_id="tenant-a",status=CheckStatus.PASS,
  checked_at=(NOW-timedelta(minutes=1)).isoformat(),expires_at=(NOW+timedelta(hours=1)).isoformat())
 with pytest.raises(ValueError,match="FORMAL_ASSESSMENT_UNTRUSTED"):
  registry.mark_well_formed("c-formal",receipt=replace(receipt,candidate_digest="0"*64))

def test_unknown_formal_check_cannot_be_promoted_by_positive_evidence():
 candidate=SemanticCandidate("c-unknown","RELATION",{"predicate":"owns"},("e1",),"llm","1","tenant-a")
 registry=CandidateRegistry(verifier=VERIFIER,formal_verifier=FORMAL_VERIFIER)
 registry.register(candidate,scope_id="tenant-a",claim_id=CLAIM.claim_id)
 assert mark_well_formed(registry,"c-unknown",candidate,CheckStatus.UNKNOWN).state is CandidateState.UNRESOLVED
 assessment=graph((ev("e1","SUPPORTS","a"),)).assess("claim:1","tenant-a",now=NOW,evidence_ids=("e1",),subject_ref="c-unknown")
 assert registry.assess("c-unknown",assessment).state is CandidateState.UNRESOLVED

def test_evidence_graph_snapshot_is_immutable_after_digest_binding():
 record=ev("e-immutable","SUPPORTS","family",payload={"nested":{"value":1}})
 g=graph((record,))
 with pytest.raises(TypeError,match="mappingproxy|IMMUTABLE"):
  g.records["e-other"]=record
 with pytest.raises(TypeError,match="IMMUTABLE"):
  g.records["e-immutable"].payload["nested"]["value"]=2
 assert g.assess("claim:1","tenant-a",now=NOW).value is FourValue.TRUE
