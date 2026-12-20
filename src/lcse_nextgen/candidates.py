"""Untrusted open-domain candidate registry and scoped admission lifecycle."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime,timezone
from enum import Enum
from .evidence import EvidenceAssessment,EvidenceVerifier
from .model import CheckStatus,FourValue,SemanticCandidate
class CandidateState(str,Enum):
 PROPOSED_UNVERIFIED="PROPOSED_UNVERIFIED";WELL_FORMED="WELL_FORMED"
 VALIDATED_WITHIN_SCOPE="VALIDATED_WITHIN_SCOPE";UNRESOLVED="UNRESOLVED"
 EVIDENCE_CONFLICT="EVIDENCE_CONFLICT";REJECTED="REJECTED"
@dataclass(frozen=True)
class CandidateRecord:
 candidate:SemanticCandidate;state:CandidateState;scope_id:str;claim_id:str
 evidence_value:FourValue=FourValue.UNKNOWN;formal_status:CheckStatus=CheckStatus.UNKNOWN;reason:str=""
class CandidateRegistry:
 def __init__(self,*,verifier:EvidenceVerifier|None=None):
  self._items={};self.verifier=verifier
 def register(self,candidate:SemanticCandidate,*,scope_id:str,claim_id:str)->CandidateRecord:
  if not isinstance(candidate,SemanticCandidate):raise TypeError("SEMANTIC_CANDIDATE_REQUIRED")
  if not all((candidate.candidate_id,candidate.kind,candidate.generator,candidate.generator_version,candidate.scope_id,scope_id,claim_id)):
   raise ValueError("CANDIDATE_PROVENANCE_FIELDS_REQUIRED")
  if candidate.candidate_id in self._items:raise ValueError("CANDIDATE_ID_ALREADY_REGISTERED")
  if candidate.scope_id!=scope_id:raise ValueError("CANDIDATE_SCOPE_MISMATCH")
  if not isinstance(candidate.payload,dict):raise ValueError("CANDIDATE_PAYLOAD_MUST_BE_OBJECT")
  rec=CandidateRecord(candidate,CandidateState.PROPOSED_UNVERIFIED,scope_id,claim_id);self._items[candidate.candidate_id]=rec;return rec
 def mark_well_formed(self,candidate_id:str,*,formal_status:CheckStatus)->CandidateRecord:
  cur=self._get(candidate_id)
  retryable=cur.state is CandidateState.UNRESOLVED and cur.formal_status is CheckStatus.UNKNOWN
  if cur.state is not CandidateState.PROPOSED_UNVERIFIED and not retryable:raise ValueError("CANDIDATE_INVALID_STATE_TRANSITION")
  if formal_status is CheckStatus.PASS:rec=CandidateRecord(cur.candidate,CandidateState.WELL_FORMED,cur.scope_id,cur.claim_id,FourValue.UNKNOWN,formal_status)
  elif formal_status is CheckStatus.UNKNOWN:rec=CandidateRecord(cur.candidate,CandidateState.UNRESOLVED,cur.scope_id,cur.claim_id,FourValue.UNKNOWN,formal_status,"FORMAL_CHECK_UNKNOWN")
  elif formal_status is CheckStatus.CONFLICT:rec=CandidateRecord(cur.candidate,CandidateState.EVIDENCE_CONFLICT,cur.scope_id,cur.claim_id,FourValue.CONFLICT,formal_status,"FORMAL_CHECK_CONFLICT")
  else:rec=CandidateRecord(cur.candidate,CandidateState.REJECTED,cur.scope_id,cur.claim_id,FourValue.FALSE,formal_status,"FORMAL_CHECK_FAILED")
  self._items[candidate_id]=rec;return rec
 def assess(self,candidate_id:str,assessment:EvidenceAssessment)->CandidateRecord:
  cur=self._get(candidate_id)
  if not isinstance(assessment,EvidenceAssessment):raise TypeError("CANDIDATE_EVIDENCE_ASSESSMENT_REQUIRED")
  if assessment.claim_id!=cur.claim_id or assessment.scope_id!=cur.scope_id:
   raise ValueError("CANDIDATE_EVIDENCE_ASSESSMENT_SCOPE_OR_CLAIM_MISMATCH")
  if self.verifier is None or assessment.receipt is None:
   raise ValueError("CANDIDATE_EVIDENCE_ASSESSMENT_UNTRUSTED")
  if not self.verifier.verify_assessment(assessment.receipt,assessment,now=datetime.now(timezone.utc)):
   raise ValueError("CANDIDATE_EVIDENCE_ASSESSMENT_UNTRUSTED")
  evidence_refs=set(assessment.supporting_refs)|set(assessment.refuting_refs)
  if not evidence_refs.issubset(set(cur.candidate.evidence_refs)):
   raise ValueError("CANDIDATE_EVIDENCE_REFERENCE_MISMATCH")
  if cur.state not in {CandidateState.WELL_FORMED,CandidateState.UNRESOLVED,CandidateState.VALIDATED_WITHIN_SCOPE,CandidateState.EVIDENCE_CONFLICT}:
   raise ValueError("CANDIDATE_INVALID_STATE_TRANSITION")
  if cur.state is CandidateState.UNRESOLVED and cur.formal_status is not CheckStatus.PASS:return cur
  if assessment.value is FourValue.CONFLICT:state,reason=CandidateState.EVIDENCE_CONFLICT,"EVIDENCE_CONFLICT"
  elif assessment.value is FourValue.UNKNOWN:state,reason=CandidateState.UNRESOLVED,"EVIDENCE_INSUFFICIENT"
  elif assessment.value is FourValue.FALSE:state,reason=CandidateState.REJECTED,"EVIDENCE_REFUTES_CANDIDATE"
  else:state,reason=CandidateState.VALIDATED_WITHIN_SCOPE,"FORMALLY_WELL_FORMED_AND_EVIDENCE_SUPPORTED_WITHIN_SCOPE"
  rec=CandidateRecord(cur.candidate,state,cur.scope_id,cur.claim_id,assessment.value,cur.formal_status,reason)
  self._items[candidate_id]=rec;return rec
 def get(self,candidate_id:str)->CandidateRecord:return self._get(candidate_id)
 def _get(self,candidate_id:str)->CandidateRecord:
  if candidate_id not in self._items:raise KeyError("CANDIDATE_NOT_FOUND")
  return self._items[candidate_id]
