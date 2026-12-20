"""Evidence provenance graph with explicit four-valued assessment."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime,timezone
from enum import Enum
from typing import Any,Mapping
from .eag_ps import digest
from .model import FourValue
class EvidenceVerification(str,Enum):
 VERIFIED="VERIFIED";UNVERIFIED="UNVERIFIED";INVALID="INVALID";REVOKED="REVOKED"
@dataclass(frozen=True)
class ClaimRecord:
 claim_id:str;subject_ref:str;predicate_ref:str;object_ref:str;scope_id:str;semantics_version:str
@dataclass(frozen=True)
class EvidenceRecord:
 evidence_id:str;claim_id:str;polarity:str;source_ref:str;source_family:str;scope_id:str
 observed_at:str;payload:Mapping[str,Any];payload_digest:str;verification:EvidenceVerification
 valid_until:str="";provenance_refs:tuple[str,...]=()
@dataclass(frozen=True)
class EvidenceAssessment:
 value:FourValue;supporting_refs:tuple[str,...];refuting_refs:tuple[str,...]
 source_families:tuple[str,...];excluded:tuple[tuple[str,str],...]
def _dt(value:str)->datetime:
 dt=datetime.fromisoformat(value.replace("Z","+00:00"))
 if dt.tzinfo is None:raise ValueError("EVIDENCE_TIMESTAMP_MUST_BE_TIMEZONE_AWARE")
 return dt.astimezone(timezone.utc)
class EvidenceGraph:
 def __init__(self,claims:tuple[ClaimRecord,...],records:tuple[EvidenceRecord,...]):
  self.claims={c.claim_id:c for c in claims};self.records={r.evidence_id:r for r in records}
  if len(self.claims)!=len(claims) or len(self.records)!=len(records):raise ValueError("EVIDENCE_GRAPH_DUPLICATE_IDS")
  if any(not all((c.claim_id,c.subject_ref,c.predicate_ref,c.object_ref,c.scope_id,c.semantics_version)) for c in claims):
   raise ValueError("EVIDENCE_CLAIM_FIELDS_REQUIRED")
  if any(r.claim_id not in self.claims or not r.evidence_id for r in records):raise ValueError("EVIDENCE_RECORD_CLAIM_REFERENCE_INVALID")
 def assess(self,claim_id:str,scope_id:str,*,now:datetime)->EvidenceAssessment:
  if claim_id not in self.claims:raise KeyError("EVIDENCE_CLAIM_NOT_FOUND")
  if now.tzinfo is None:raise ValueError("EVIDENCE_ASSESSMENT_TIME_MUST_BE_AWARE")
  if self.claims[claim_id].scope_id!=scope_id:raise ValueError("EVIDENCE_CLAIM_SCOPE_MISMATCH")
  supports={};refutes={};excluded=[]
  for rec in sorted(self.records.values(),key=lambda x:x.evidence_id):
   if rec.claim_id!=claim_id:continue
   reason=""
   if rec.scope_id!=scope_id:reason="SCOPE_MISMATCH"
   elif rec.verification is EvidenceVerification.REVOKED:reason="REVOKED"
   elif rec.verification is EvidenceVerification.INVALID:reason="INVALID_VERIFICATION"
   elif rec.verification is not EvidenceVerification.VERIFIED:reason="UNVERIFIED_SOURCE"
   elif rec.polarity not in {"SUPPORTS","REFUTES"}:reason="INVALID_POLARITY"
   elif not all((rec.source_ref,rec.source_family,rec.payload_digest)):reason="SOURCE_PROVENANCE_MISSING"
   elif not isinstance(rec.payload,Mapping):reason="INVALID_PAYLOAD"
   else:
    try:
     if digest(dict(rec.payload))!=rec.payload_digest:reason="PAYLOAD_DIGEST_MISMATCH"
    except (TypeError,ValueError):reason="INVALID_PAYLOAD"
    if not reason:
     try:
      observed=_dt(rec.observed_at)
      if observed>now.astimezone(timezone.utc):reason="FUTURE_EVIDENCE"
      elif rec.valid_until and now.astimezone(timezone.utc)>_dt(rec.valid_until):reason="EXPIRED"
     except (ValueError,TypeError):reason="INVALID_TIMESTAMP"
   if reason:excluded.append((rec.evidence_id,reason));continue
   (supports if rec.polarity=="SUPPORTS" else refutes).setdefault(rec.source_family,rec.evidence_id)
  value=FourValue.from_bits(bool(supports),bool(refutes))
  return EvidenceAssessment(value,tuple(sorted(supports.values())),tuple(sorted(refutes.values())),
   tuple(sorted(set(supports)|set(refutes))),tuple(sorted(excluded)))
