from datetime import datetime,timezone
import pytest
from lcse_nextgen.candidates import CandidateRegistry,CandidateState
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import ClaimRecord,EvidenceGraph,EvidenceRecord,EvidenceVerification
from lcse_nextgen.model import CheckStatus,FourValue,SemanticCandidate
NOW=datetime(2026,12,21,tzinfo=timezone.utc)
CLAIM=ClaimRecord("claim:1","entity:1","predicate:active","true","tenant-a","sem:1")
def ev(eid,polarity,family,verification=EvidenceVerification.VERIFIED,valid_until="",payload=None):
 payload=payload or {"source":eid,"value":polarity}
 return EvidenceRecord(eid,"claim:1",polarity,"source:"+eid,family,"tenant-a","2026-12-20T00:00:00Z",payload,digest(payload),verification,valid_until)
def test_four_value_evidence_and_family_deduplication():
 g=EvidenceGraph((CLAIM,),(ev("e1","SUPPORTS","a"),ev("e2","SUPPORTS","a"),ev("e3","REFUTES","b")))
 a=g.assess("claim:1","tenant-a",now=NOW)
 assert a.value is FourValue.CONFLICT and len(a.supporting_refs)==1 and len(a.refuting_refs)==1
def test_unverified_source_does_not_count_as_fact():
 a=EvidenceGraph((CLAIM,),(ev("e1","SUPPORTS","a",EvidenceVerification.UNVERIFIED),)).assess("claim:1","tenant-a",now=NOW)
 assert a.value is FourValue.UNKNOWN and a.excluded[0][1]=="UNVERIFIED_SOURCE"
def test_expired_and_tampered_evidence_excluded():
 old=ev("e1","SUPPORTS","a",valid_until="2026-12-01T00:00:00Z")
 tampered=ev("e2","SUPPORTS","b");tampered=EvidenceRecord(**{**tampered.__dict__,"payload":{"bad":True}})
 a=EvidenceGraph((CLAIM,),(old,tampered)).assess("claim:1","tenant-a",now=NOW)
 assert a.value is FourValue.UNKNOWN and {x[1] for x in a.excluded}=={"EXPIRED","PAYLOAD_DIGEST_MISMATCH"}
def test_scope_mismatch_rejected():
 with pytest.raises(ValueError,match="SCOPE_MISMATCH"):EvidenceGraph((CLAIM,),()).assess("claim:1","tenant-b",now=NOW)
def test_candidate_must_pass_formal_and_evidence_checks():
 c=SemanticCandidate("c1","RELATION",{"predicate":"owns"},("doc:1",),"llm","1","tenant-a",status="VALIDATED")
 r=CandidateRegistry();assert r.register(c,scope_id="tenant-a").state is CandidateState.PROPOSED_UNVERIFIED
 assert r.mark_well_formed("c1",formal_status=CheckStatus.PASS).state is CandidateState.WELL_FORMED
 a=EvidenceGraph((CLAIM,),(ev("e1","SUPPORTS","a"),)).assess("claim:1","tenant-a",now=NOW)
 assert r.assess("c1",a).state is CandidateState.VALIDATED_WITHIN_SCOPE
def test_conflict_never_promotes_candidate():
 r=CandidateRegistry();c=SemanticCandidate("c2","STRUCTURE",{},("doc:2",),"llm","1","tenant-a")
 r.register(c,scope_id="tenant-a");r.mark_well_formed("c2",formal_status=CheckStatus.PASS)
 a=EvidenceGraph((CLAIM,),(ev("e1","SUPPORTS","a"),ev("e2","REFUTES","b"))).assess("claim:1","tenant-a",now=NOW)
 assert r.assess("c2",a).state is CandidateState.EVIDENCE_CONFLICT
