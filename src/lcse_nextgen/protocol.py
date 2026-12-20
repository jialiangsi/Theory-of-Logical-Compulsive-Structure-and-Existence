"""RuleProtocol lifecycle state machine; validation, authorization and commit are distinct."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
from .eag_ps import digest
from .sir import RuleProtocolRequest, validate_rule_protocol_request

class ProtocolState(str, Enum):
 DRAFT="DRAFT"; VALIDATING="VALIDATING"; REJECTED="REJECTED"
 NEEDS_EVIDENCE="NEEDS_EVIDENCE"; NEEDS_HUMAN="NEEDS_HUMAN"; VALIDATED="VALIDATED"
 AUTH_PENDING="AUTH_PENDING"; DENIED="DENIED"; AUTHORIZED="AUTHORIZED"
 EXECUTION_PENDING="EXECUTION_PENDING"; EXECUTING="EXECUTING"
 EXECUTION_FAILED="EXECUTION_FAILED"; EXECUTED_UNVERIFIED="EXECUTED_UNVERIFIED"
 EXECUTION_OUTCOME_UNKNOWN="EXECUTION_OUTCOME_UNKNOWN"
 RECONCILIATION_PENDING="RECONCILIATION_PENDING"
 READBACK_PENDING="READBACK_PENDING"; VERIFIED_COMMITTED="VERIFIED_COMMITTED"
 VERIFICATION_FAILED="VERIFICATION_FAILED"; COMPENSATION_PENDING="COMPENSATION_PENDING"
 COMPENSATED="COMPENSATED"; MANUAL_RECOVERY="MANUAL_RECOVERY"

@dataclass(frozen=True)
class ProtocolLifecycle:
 protocol_id:str; state:ProtocolState=ProtocolState.DRAFT; version:int=1
 request_hash:str=""; sir_hash:str=""; idempotency_key:str=""; nonce:str=""; issued_at:str=""
 validation_ref:str=""; evidence_request_ref:str=""; authorization_ref:str=""; execution_ref:str=""
 readback_ref:str=""; compensation_ref:str=""; error_code:str=""; human_review_ref:str=""; expires_at:str=""
 reconciliation_ref:str=""

_ALLOWED={
 ProtocolState.DRAFT:{ProtocolState.VALIDATING},
 ProtocolState.VALIDATING:{ProtocolState.REJECTED,ProtocolState.NEEDS_EVIDENCE,ProtocolState.NEEDS_HUMAN,ProtocolState.VALIDATED},
 ProtocolState.NEEDS_EVIDENCE:{ProtocolState.VALIDATING,ProtocolState.REJECTED},
 ProtocolState.NEEDS_HUMAN:{ProtocolState.VALIDATING,ProtocolState.REJECTED},
 ProtocolState.VALIDATED:{ProtocolState.AUTH_PENDING},
 ProtocolState.AUTH_PENDING:{ProtocolState.DENIED,ProtocolState.AUTHORIZED},
 ProtocolState.AUTHORIZED:{ProtocolState.EXECUTION_PENDING},
 ProtocolState.EXECUTION_PENDING:{ProtocolState.EXECUTING},
 ProtocolState.EXECUTING:{ProtocolState.EXECUTION_FAILED,ProtocolState.EXECUTED_UNVERIFIED,ProtocolState.EXECUTION_OUTCOME_UNKNOWN},
 ProtocolState.EXECUTION_OUTCOME_UNKNOWN:{ProtocolState.RECONCILIATION_PENDING},
 ProtocolState.RECONCILIATION_PENDING:{ProtocolState.EXECUTION_FAILED,ProtocolState.EXECUTED_UNVERIFIED,ProtocolState.MANUAL_RECOVERY},
 ProtocolState.EXECUTED_UNVERIFIED:{ProtocolState.READBACK_PENDING},
 ProtocolState.READBACK_PENDING:{ProtocolState.VERIFIED_COMMITTED,ProtocolState.VERIFICATION_FAILED},
 ProtocolState.VERIFICATION_FAILED:{ProtocolState.COMPENSATION_PENDING},
 ProtocolState.COMPENSATION_PENDING:{ProtocolState.COMPENSATED,ProtocolState.MANUAL_RECOVERY},
 ProtocolState.REJECTED:set(),ProtocolState.DENIED:set(),ProtocolState.EXECUTION_FAILED:set(),
 ProtocolState.VERIFIED_COMMITTED:set(),ProtocolState.COMPENSATED:set(),ProtocolState.MANUAL_RECOVERY:set()
}

def create_protocol_lifecycle(request:RuleProtocolRequest)->ProtocolLifecycle:
 issues=validate_rule_protocol_request(request)
 if issues:raise ValueError("RULE_PROTOCOL_REQUEST_INVALID:"+",".join(issues))
 return ProtocolLifecycle(request.protocol_id,request_hash=digest(asdict(request)),sir_hash=request.sir_hash,
  idempotency_key=request.idempotency_key,nonce=request.nonce,issued_at=request.issued_at,expires_at=request.expires_at)

def transition_protocol(record:ProtocolLifecycle,next_state:ProtocolState,*,now:datetime|None=None,
 expected_version:int|None=None,validation_ref:str="",evidence_request_ref:str="",authorization_ref:str="",
 execution_ref:str="",readback_ref:str="",compensation_ref:str="",reconciliation_ref:str="",
 error_code:str="",human_review_ref:str="")->ProtocolLifecycle:
 if (not isinstance(record,ProtocolLifecycle) or not isinstance(record.state,ProtocolState)
     or not isinstance(next_state,ProtocolState) or type(record.version) is not int or record.version<1):
  raise ValueError("PROTOCOL_STATE_INVALID")
 if not isinstance(record.protocol_id,str) or not record.protocol_id.strip():
  raise ValueError("PROTOCOL_ID_OR_VERSION_INVALID")
 text_fields=(record.request_hash,record.sir_hash,record.idempotency_key,record.nonce,record.issued_at,
  record.validation_ref,record.evidence_request_ref,record.authorization_ref,record.execution_ref,
  record.readback_ref,record.compensation_ref,record.error_code,record.human_review_ref,
  record.expires_at,record.reconciliation_ref)
 if any(not isinstance(x,str) for x in text_fields):
  raise ValueError("PROTOCOL_LIFECYCLE_FIELD_TYPE_INVALID")
 for value in (record.request_hash,record.sir_hash):
  if value and (len(value)!=64 or any(ch not in "0123456789abcdef" for ch in value)):
   raise ValueError("PROTOCOL_HASH_INVALID")
 if expected_version is not None and (type(expected_version) is not int or expected_version!=record.version):
  raise ValueError("PROTOCOL_STALE_VERSION")
 if next_state not in _ALLOWED[record.state]:
  raise ValueError(f"PROTOCOL_TRANSITION_NOT_ALLOWED:{record.state.value}->{next_state.value}")
 if next_state is ProtocolState.VALIDATING:
  if (not all((record.request_hash,record.sir_hash,record.idempotency_key,record.nonce,record.issued_at,record.expires_at))
      or len(record.nonce)<16):
   raise ValueError("PROTOCOL_IDEMPOTENCY_CONTEXT_REQUIRED")
  try:
   issued=datetime.fromisoformat(record.issued_at.replace("Z","+00:00")); expiry=datetime.fromisoformat(record.expires_at.replace("Z","+00:00"))
   if issued.tzinfo is None or expiry.tzinfo is None or expiry<=issued: raise ValueError
  except (ValueError,TypeError,AttributeError): raise ValueError("PROTOCOL_TIME_WINDOW_INVALID")
 active_states={ProtocolState.VALIDATING,ProtocolState.NEEDS_EVIDENCE,ProtocolState.NEEDS_HUMAN,
  ProtocolState.VALIDATED,ProtocolState.AUTH_PENDING,ProtocolState.AUTHORIZED,
  ProtocolState.EXECUTION_PENDING,ProtocolState.EXECUTING}
 if now is not None and not isinstance(now,datetime):
  raise ValueError("PROTOCOL_TIME_WINDOW_INVALID")
 if next_state in active_states:
  if not record.expires_at or not record.issued_at: raise ValueError("PROTOCOL_EXPIRY_REQUIRED")
  current=now or datetime.now(timezone.utc)
  try:
   issued=datetime.fromisoformat(record.issued_at.replace("Z","+00:00"))
   expiry=datetime.fromisoformat(record.expires_at.replace("Z","+00:00"))
   if issued.tzinfo is None or expiry.tzinfo is None or current.tzinfo is None or expiry<=issued:
    raise ValueError
   if current.astimezone(timezone.utc)>=expiry.astimezone(timezone.utc):
    raise ValueError("PROTOCOL_EXPIRED")
  except ValueError as exc:
   if str(exc)=="PROTOCOL_EXPIRED": raise
   raise ValueError("PROTOCOL_TIME_WINDOW_INVALID") from None
 if next_state is ProtocolState.NEEDS_EVIDENCE and not evidence_request_ref: raise ValueError("EVIDENCE_REQUEST_REFERENCE_REQUIRED")
 if next_state is ProtocolState.NEEDS_HUMAN and not human_review_ref: raise ValueError("HUMAN_REVIEW_REFERENCE_REQUIRED")
 if next_state is ProtocolState.VALIDATED and not validation_ref: raise ValueError("VALIDATION_CERTIFICATE_REQUIRED")
 if next_state in {ProtocolState.REJECTED,ProtocolState.DENIED,ProtocolState.EXECUTION_FAILED,ProtocolState.VERIFICATION_FAILED} and not error_code:
  raise ValueError("PROTOCOL_ERROR_CODE_REQUIRED")
 if next_state is ProtocolState.AUTHORIZED and not authorization_ref: raise ValueError("AUTHORIZATION_REFERENCE_REQUIRED")
 if next_state is ProtocolState.EXECUTING and (not record.authorization_ref or not execution_ref):
  raise ValueError("AUTHORIZED_EXECUTION_REFERENCE_REQUIRED")
 if next_state is ProtocolState.READBACK_PENDING and not record.execution_ref:
  raise ValueError("READBACK_REQUIRES_EXECUTION_REFERENCE")
 if next_state is ProtocolState.VERIFIED_COMMITTED and (not record.authorization_ref or not record.execution_ref or not readback_ref):
  raise ValueError("VERIFIED_COMMIT_REQUIRES_AUTH_EXECUTION_AND_READBACK")
 if next_state is ProtocolState.COMPENSATED and not compensation_ref: raise ValueError("COMPENSATION_REFERENCE_REQUIRED")
 if next_state is ProtocolState.MANUAL_RECOVERY and not human_review_ref:
  raise ValueError("MANUAL_RECOVERY_REFERENCE_REQUIRED")
 if next_state is ProtocolState.MANUAL_RECOVERY and record.state is ProtocolState.RECONCILIATION_PENDING and not (reconciliation_ref or record.reconciliation_ref):
  raise ValueError("MANUAL_RECOVERY_REQUIRES_RECONCILIATION_EVIDENCE")
 if next_state is ProtocolState.EXECUTED_UNVERIFIED and record.state is ProtocolState.RECONCILIATION_PENDING:
  if not (reconciliation_ref or record.reconciliation_ref):
   raise ValueError("RECONCILIATION_EVIDENCE_REQUIRED")
 if next_state is ProtocolState.EXECUTION_FAILED and record.state is ProtocolState.RECONCILIATION_PENDING:
  if not (reconciliation_ref or record.reconciliation_ref):
   raise ValueError("RECONCILIATION_EVIDENCE_REQUIRED")
 return ProtocolLifecycle(record.protocol_id,next_state,record.version+1,record.request_hash,record.sir_hash,
  record.idempotency_key,record.nonce,record.issued_at,validation_ref or record.validation_ref,
  evidence_request_ref or record.evidence_request_ref,authorization_ref or record.authorization_ref,
  execution_ref or record.execution_ref,readback_ref or record.readback_ref,
  compensation_ref or record.compensation_ref,error_code or record.error_code,
  human_review_ref or record.human_review_ref,record.expires_at,
  reconciliation_ref or record.reconciliation_ref)
