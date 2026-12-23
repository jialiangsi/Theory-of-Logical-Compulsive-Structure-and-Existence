"""RuleProtocol lifecycle state machine; validation, authorization and commit are distinct."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
import hashlib
import hmac
import json
from typing import Any, Mapping, Protocol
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
class AuthorizationReceipt:
 receipt_id:str;protocol_id:str;request_hash:str;sir_hash:str;idempotency_key:str
 actor_ref:str;decision:str;capability_refs:tuple[str,...];issued_at:str;expires_at:str
 verifier_id:str;signature:str


class AuthorizationVerifier(Protocol):
 def verify(self,receipt:AuthorizationReceipt,record:"ProtocolLifecycle",*,now:datetime)->bool:...


class HMACAuthorizationVerifier:
 """Reference verifier only; production signing keys belong in an external KMS/HSM."""
 def __init__(self,key:bytes,verifier_id:str):
  if not isinstance(key,bytes) or len(key)<32 or not verifier_id:
   raise ValueError("AUTHORIZATION_VERIFIER_KEY_OR_ID_INVALID")
  self._key=key;self.verifier_id=verifier_id
 @staticmethod
 def _body(receipt_id,protocol_id,request_hash,sir_hash,idempotency_key,actor_ref,
           decision,capability_refs,issued_at,expires_at,verifier_id):
  return {"receipt_id":receipt_id,"protocol_id":protocol_id,"request_hash":request_hash,
   "sir_hash":sir_hash,"idempotency_key":idempotency_key,"actor_ref":actor_ref,
   "decision":decision,"capability_refs":list(capability_refs),"issued_at":issued_at,
   "expires_at":expires_at,"verifier_id":verifier_id}
 def sign(self,record:"ProtocolLifecycle",*,actor_ref:str,decision:str="ALLOW",
          capability_refs:tuple[str,...]=(),issued_at:str,expires_at:str,receipt_id:str)->AuthorizationReceipt:
  if decision not in {"ALLOW","DENY"} or not all(isinstance(x,str) and x.strip() for x in
      (actor_ref,issued_at,expires_at,receipt_id)) or not isinstance(capability_refs,tuple) or any(
      not isinstance(x,str) or not x.strip() for x in capability_refs) or len(set(capability_refs))!=len(capability_refs):
   raise ValueError("AUTHORIZATION_RECEIPT_FIELDS_INVALID")
  body=self._body(receipt_id,record.protocol_id,record.request_hash,record.sir_hash,
   record.idempotency_key,actor_ref,decision,capability_refs,issued_at,expires_at,self.verifier_id)
  signature=hmac.new(self._key,json.dumps(body,sort_keys=True,separators=(",",":"),
   ensure_ascii=False,allow_nan=False).encode("utf-8"),hashlib.sha256).hexdigest()
  return AuthorizationReceipt(receipt_id,record.protocol_id,record.request_hash,record.sir_hash,
   record.idempotency_key,actor_ref,decision,capability_refs,issued_at,expires_at,self.verifier_id,signature)
 def verify(self,receipt:AuthorizationReceipt,record:"ProtocolLifecycle",*,now:datetime)->bool:
  if not isinstance(receipt,AuthorizationReceipt) or not isinstance(record,ProtocolLifecycle) or now.tzinfo is None:
   return False
  if receipt.verifier_id!=self.verifier_id or receipt.decision not in {"ALLOW","DENY"}:
   return False
  if (receipt.protocol_id,receipt.request_hash,receipt.sir_hash,receipt.idempotency_key)!=(
      record.protocol_id,record.request_hash,record.sir_hash,record.idempotency_key):
   return False
  if (not receipt.receipt_id or not receipt.actor_ref or not isinstance(receipt.capability_refs,tuple)
      or any(not isinstance(x,str) or not x.strip() for x in receipt.capability_refs)):
   return False
  if len(receipt.capability_refs)!=len(set(receipt.capability_refs)):
   return False
  try:
   issued=datetime.fromisoformat(receipt.issued_at.replace("Z","+00:00"))
   expiry=datetime.fromisoformat(receipt.expires_at.replace("Z","+00:00"))
   current=now.astimezone(timezone.utc)
   protocol_expiry=datetime.fromisoformat(record.expires_at.replace("Z","+00:00"))
   if (issued.tzinfo is None or expiry.tzinfo is None or protocol_expiry.tzinfo is None
       or issued>current or expiry<=current or expiry<=issued or expiry>protocol_expiry):
    return False
   body=self._body(receipt.receipt_id,receipt.protocol_id,receipt.request_hash,receipt.sir_hash,
    receipt.idempotency_key,receipt.actor_ref,receipt.decision,receipt.capability_refs,
    receipt.issued_at,receipt.expires_at,receipt.verifier_id)
   expected=hmac.new(self._key,json.dumps(body,sort_keys=True,separators=(",",":"),
    ensure_ascii=False,allow_nan=False).encode("utf-8"),hashlib.sha256).hexdigest()
   return hmac.compare_digest(expected,receipt.signature)
  except (TypeError,ValueError,AttributeError):
   return False


@dataclass(frozen=True)
class ExecutionReceipt:
 receipt_id:str;protocol_id:str;request_hash:str;sir_hash:str;idempotency_key:str
 execution_ref:str;provider_ref:str;provider_request_id:str;outcome:str
 started_at:str;completed_at:str;reconciliation_ref:str;verifier_id:str;signature:str


class ExecutionVerifier(Protocol):
 def verify(self,receipt:ExecutionReceipt,record:"ProtocolLifecycle",*,expected_execution_ref:str,now:datetime)->bool:...


class HMACExecutionVerifier:
 """Reference execution receipt verifier; production provider signatures must be independently trusted."""
 def __init__(self,key:bytes,verifier_id:str):
  if not isinstance(key,bytes) or len(key)<32 or not verifier_id:
   raise ValueError("EXECUTION_VERIFIER_KEY_OR_ID_INVALID")
  self._key=key;self.verifier_id=verifier_id
 @staticmethod
 def _body(receipt_id,protocol_id,request_hash,sir_hash,idempotency_key,execution_ref,
           provider_ref,provider_request_id,outcome,started_at,completed_at,reconciliation_ref,verifier_id):
  return {"receipt_id":receipt_id,"protocol_id":protocol_id,"request_hash":request_hash,
   "sir_hash":sir_hash,"idempotency_key":idempotency_key,"execution_ref":execution_ref,
   "provider_ref":provider_ref,"provider_request_id":provider_request_id,"outcome":outcome,
   "started_at":started_at,"completed_at":completed_at,"reconciliation_ref":reconciliation_ref,
   "verifier_id":verifier_id}
 def sign(self,record:"ProtocolLifecycle",*,execution_ref:str,provider_ref:str,provider_request_id:str,
          outcome:str,started_at:str,completed_at:str="",reconciliation_ref:str="",
          receipt_id:str)->ExecutionReceipt:
  if (not all(isinstance(x,str) and x.strip() for x in
      (execution_ref,provider_ref,provider_request_id,started_at,receipt_id))
      or not isinstance(completed_at,str) or not isinstance(reconciliation_ref,str)
      or outcome not in {"STARTED","SUCCESS","FAILED","UNKNOWN"}):
   raise ValueError("EXECUTION_RECEIPT_FIELDS_INVALID")
  body=self._body(receipt_id,record.protocol_id,record.request_hash,record.sir_hash,
   record.idempotency_key,execution_ref,provider_ref,provider_request_id,outcome,
   started_at,completed_at,reconciliation_ref,self.verifier_id)
  signature=hmac.new(self._key,json.dumps(body,sort_keys=True,separators=(",",":"),
   ensure_ascii=False,allow_nan=False).encode("utf-8"),hashlib.sha256).hexdigest()
  return ExecutionReceipt(receipt_id,record.protocol_id,record.request_hash,record.sir_hash,
   record.idempotency_key,execution_ref,provider_ref,provider_request_id,outcome,
   started_at,completed_at,reconciliation_ref,self.verifier_id,signature)
 def verify(self,receipt:ExecutionReceipt,record:"ProtocolLifecycle",*,expected_execution_ref:str,now:datetime)->bool:
  if not isinstance(receipt,ExecutionReceipt) or not isinstance(record,ProtocolLifecycle) or now.tzinfo is None:
   return False
  if receipt.verifier_id!=self.verifier_id or receipt.outcome not in {"STARTED","SUCCESS","FAILED","UNKNOWN"}:
   return False
  if (receipt.protocol_id,receipt.request_hash,receipt.sir_hash,receipt.idempotency_key,receipt.execution_ref)!=(
      record.protocol_id,record.request_hash,record.sir_hash,record.idempotency_key,expected_execution_ref):
   return False
  if not all(isinstance(x,str) and x.strip() for x in
      (receipt.receipt_id,receipt.provider_ref,receipt.provider_request_id,receipt.started_at)):
   return False
  if record.state is ProtocolState.RECONCILIATION_PENDING:
   expected_reconciliation=record.reconciliation_ref
   if not receipt.reconciliation_ref or receipt.reconciliation_ref!=expected_reconciliation:
    return False
  elif receipt.reconciliation_ref:
   return False
  try:
   started=datetime.fromisoformat(receipt.started_at.replace("Z","+00:00"))
   current=now.astimezone(timezone.utc)
   if started.tzinfo is None or started>current:
    return False
   if receipt.outcome=="STARTED":
    if receipt.completed_at:
     return False
   else:
    if not receipt.completed_at:
     return False
    completed=datetime.fromisoformat(receipt.completed_at.replace("Z","+00:00"))
    if completed.tzinfo is None or completed<started or completed>current:
     return False
   body=self._body(receipt.receipt_id,receipt.protocol_id,receipt.request_hash,receipt.sir_hash,
    receipt.idempotency_key,receipt.execution_ref,receipt.provider_ref,receipt.provider_request_id,
    receipt.outcome,receipt.started_at,receipt.completed_at,receipt.reconciliation_ref,receipt.verifier_id)
   expected=hmac.new(self._key,json.dumps(body,sort_keys=True,separators=(",",":"),
    ensure_ascii=False,allow_nan=False).encode("utf-8"),hashlib.sha256).hexdigest()
   return hmac.compare_digest(expected,receipt.signature)
  except (TypeError,ValueError,AttributeError):
   return False


@dataclass(frozen=True)
class CompensationReceipt:
 receipt_id:str;protocol_id:str;request_hash:str;sir_hash:str;execution_ref:str
 compensation_ref:str;provider_ref:str;provider_request_id:str;outcome:str
 completed_at:str;verifier_id:str;signature:str


class CompensationVerifier(Protocol):
 def verify(self,receipt:CompensationReceipt,record:"ProtocolLifecycle",*,now:datetime)->bool:...


class HMACCompensationVerifier:
 """Reference compensation receipt verifier; compensation remains an external backend action."""
 def __init__(self,key:bytes,verifier_id:str):
  if not isinstance(key,bytes) or len(key)<32 or not verifier_id:
   raise ValueError("COMPENSATION_VERIFIER_KEY_OR_ID_INVALID")
  self._key=key;self.verifier_id=verifier_id
 @staticmethod
 def _body(receipt_id,protocol_id,request_hash,sir_hash,execution_ref,compensation_ref,
           provider_ref,provider_request_id,outcome,completed_at,verifier_id):
  return {"receipt_id":receipt_id,"protocol_id":protocol_id,"request_hash":request_hash,
   "sir_hash":sir_hash,"execution_ref":execution_ref,"compensation_ref":compensation_ref,
   "provider_ref":provider_ref,"provider_request_id":provider_request_id,"outcome":outcome,
   "completed_at":completed_at,"verifier_id":verifier_id}
 def sign(self,record:"ProtocolLifecycle",*,compensation_ref:str,provider_ref:str,
          provider_request_id:str,outcome:str,completed_at:str,receipt_id:str)->CompensationReceipt:
  if (not all(isinstance(x,str) and x.strip() for x in
      (compensation_ref,provider_ref,provider_request_id,completed_at,receipt_id))
      or outcome not in {"SUCCESS","FAILED"}):
   raise ValueError("COMPENSATION_RECEIPT_FIELDS_INVALID")
  body=self._body(receipt_id,record.protocol_id,record.request_hash,record.sir_hash,
   record.execution_ref,compensation_ref,provider_ref,provider_request_id,outcome,
   completed_at,self.verifier_id)
  signature=hmac.new(self._key,json.dumps(body,sort_keys=True,separators=(",",":"),
   ensure_ascii=False,allow_nan=False).encode("utf-8"),hashlib.sha256).hexdigest()
  return CompensationReceipt(receipt_id,record.protocol_id,record.request_hash,record.sir_hash,
   record.execution_ref,compensation_ref,provider_ref,provider_request_id,outcome,
   completed_at,self.verifier_id,signature)
 def verify(self,receipt:CompensationReceipt,record:"ProtocolLifecycle",*,now:datetime)->bool:
  if not isinstance(receipt,CompensationReceipt) or not isinstance(record,ProtocolLifecycle) or now.tzinfo is None:
   return False
  if receipt.verifier_id!=self.verifier_id or receipt.outcome not in {"SUCCESS","FAILED"}:
   return False
  if (receipt.protocol_id,receipt.request_hash,receipt.sir_hash,receipt.execution_ref)!=(
      record.protocol_id,record.request_hash,record.sir_hash,record.execution_ref):
   return False
  if not all(isinstance(x,str) and x.strip() for x in
      (receipt.receipt_id,receipt.compensation_ref,receipt.provider_ref,receipt.provider_request_id)):
   return False
  try:
   completed=datetime.fromisoformat(receipt.completed_at.replace("Z","+00:00"))
   if completed.tzinfo is None or completed>now.astimezone(timezone.utc):
    return False
   body=self._body(receipt.receipt_id,receipt.protocol_id,receipt.request_hash,receipt.sir_hash,
    receipt.execution_ref,receipt.compensation_ref,receipt.provider_ref,receipt.provider_request_id,
    receipt.outcome,receipt.completed_at,receipt.verifier_id)
   expected=hmac.new(self._key,json.dumps(body,sort_keys=True,separators=(",",":"),
    ensure_ascii=False,allow_nan=False).encode("utf-8"),hashlib.sha256).hexdigest()
   return hmac.compare_digest(expected,receipt.signature)
  except (TypeError,ValueError,AttributeError):
   return False


@dataclass(frozen=True)
class ReadbackReceipt:
 receipt_id:str;protocol_id:str;request_hash:str;sir_hash:str;execution_ref:str
 readback_contract_ref:str;target_structure_ref:str;observed_version:int;observed_state_hash:str
 outcome:str;observed_at:str;verifier_id:str;signature:str
 provider_ref:str="";observation_evidence_snapshot_digest:str=""


class ReadbackVerifier(Protocol):
 def verify(self,receipt:ReadbackReceipt,record:"ProtocolLifecycle",*,now:datetime)->bool:...


class HMACReadbackVerifier:
 """Reference readback receipt verifier; production observation keys are external."""
 def __init__(self,key:bytes,verifier_id:str,*,evidence_resolver:Any=None):
  if not isinstance(key,bytes) or len(key)<32 or not verifier_id:
   raise ValueError("READBACK_VERIFIER_KEY_OR_ID_INVALID")
  if evidence_resolver is not None and not callable(getattr(evidence_resolver,"verify",None)):
   raise ValueError("READBACK_EVIDENCE_RESOLVER_INVALID")
  self._key=key;self.verifier_id=verifier_id;self.evidence_resolver=evidence_resolver
 @staticmethod
 def _body(receipt_id,protocol_id,request_hash,sir_hash,execution_ref,readback_contract_ref,
           target_structure_ref,observed_version,observed_state_hash,outcome,observed_at,verifier_id,
           provider_ref="",observation_evidence_snapshot_digest=""):
  body={"receipt_id":receipt_id,"protocol_id":protocol_id,"request_hash":request_hash,
   "sir_hash":sir_hash,"execution_ref":execution_ref,"readback_contract_ref":readback_contract_ref,
   "target_structure_ref":target_structure_ref,"observed_version":observed_version,
   "observed_state_hash":observed_state_hash,"outcome":outcome,"observed_at":observed_at,
   "verifier_id":verifier_id}
  if provider_ref or observation_evidence_snapshot_digest:
   body["provider_ref"]=provider_ref
   body["observation_evidence_snapshot_digest"]=observation_evidence_snapshot_digest
  return body
 def sign(self,record:"ProtocolLifecycle",*,readback_contract_ref:str,target_structure_ref:str,
          observed_version:int,observed_state_hash:str,outcome:str,observed_at:str,
          receipt_id:str,provider_ref:str="",observation_evidence_snapshot_digest:str="")->ReadbackReceipt:
  if (not all(isinstance(x,str) and x.strip() for x in
      (readback_contract_ref,target_structure_ref,observed_state_hash,observed_at,receipt_id))
      or type(observed_version) is not int or observed_version<1
      or len(observed_state_hash)!=64 or any(ch not in "0123456789abcdef" for ch in observed_state_hash)
      or outcome not in {"MATCH","MISMATCH"}
      or not isinstance(provider_ref,str) or not isinstance(observation_evidence_snapshot_digest,str)
      or bool(provider_ref)!=bool(observation_evidence_snapshot_digest)
      or (observation_evidence_snapshot_digest and (
          len(observation_evidence_snapshot_digest)!=64
          or any(ch not in "0123456789abcdef" for ch in observation_evidence_snapshot_digest)
      ))):
   raise ValueError("READBACK_RECEIPT_FIELDS_INVALID")
  matching=[item for item in record.readback_contracts if item[0]==readback_contract_ref]
  if len(matching)==1 and len(matching[0]) in {6,7,8}:
   if provider_ref!=matching[0][5] or not observation_evidence_snapshot_digest:
    raise ValueError("READBACK_RECEIPT_PROVIDER_OR_EVIDENCE_BINDING_REQUIRED")
  elif provider_ref or observation_evidence_snapshot_digest:
   raise ValueError("READBACK_RECEIPT_TYPED_BINDING_UNEXPECTED")
  body=self._body(receipt_id,record.protocol_id,record.request_hash,record.sir_hash,
   record.execution_ref,readback_contract_ref,target_structure_ref,observed_version,
   observed_state_hash,outcome,observed_at,self.verifier_id,provider_ref,
   observation_evidence_snapshot_digest)
  signature=hmac.new(self._key,json.dumps(body,sort_keys=True,separators=(",",":"),
   ensure_ascii=False,allow_nan=False).encode("utf-8"),hashlib.sha256).hexdigest()
  return ReadbackReceipt(receipt_id,record.protocol_id,record.request_hash,record.sir_hash,
   record.execution_ref,readback_contract_ref,target_structure_ref,observed_version,
   observed_state_hash,outcome,observed_at,self.verifier_id,signature,
   provider_ref,observation_evidence_snapshot_digest)
 def verify(self,receipt:ReadbackReceipt,record:"ProtocolLifecycle",*,now:datetime)->bool:
  if not isinstance(receipt,ReadbackReceipt) or not isinstance(record,ProtocolLifecycle) or now.tzinfo is None:
   return False
  if receipt.verifier_id!=self.verifier_id or receipt.outcome not in {"MATCH","MISMATCH"}:
   return False
  if (receipt.protocol_id,receipt.request_hash,receipt.sir_hash,receipt.execution_ref)!=(
      record.protocol_id,record.request_hash,record.sir_hash,record.execution_ref):
   return False
  if (not all(isinstance(x,str) and x.strip() for x in
      (receipt.receipt_id,receipt.readback_contract_ref,receipt.target_structure_ref,receipt.observed_at))
      or not isinstance(receipt.provider_ref,str)
      or not isinstance(receipt.observation_evidence_snapshot_digest,str)
      or type(receipt.observed_version) is not int or receipt.observed_version<1
      or len(receipt.observed_state_hash)!=64
      or any(ch not in "0123456789abcdef" for ch in receipt.observed_state_hash)):
   return False
  if record.target_structure_ref and receipt.target_structure_ref != record.target_structure_ref:
   return False
  matched_contract=None
  if record.readback_contracts:
   matching=[item for item in record.readback_contracts if item[0]==receipt.readback_contract_ref]
   if len(matching)!=1:
    return False
   contract=matching[0]
   matched_contract=contract
   if receipt.target_structure_ref!=contract[1] or receipt.observed_version!=contract[2]:
    return False
   if len(contract) in {6,7,8}:
    if (
     receipt.provider_ref!=contract[5]
     or not receipt.observation_evidence_snapshot_digest
     or len(receipt.observation_evidence_snapshot_digest)!=64
     or any(ch not in "0123456789abcdef" for ch in receipt.observation_evidence_snapshot_digest)
    ):
     return False
   elif receipt.provider_ref or receipt.observation_evidence_snapshot_digest:
    return False
  elif receipt.provider_ref or receipt.observation_evidence_snapshot_digest:
   return False
  try:
   observed=datetime.fromisoformat(receipt.observed_at.replace("Z","+00:00"))
   if observed.tzinfo is None or observed>now.astimezone(timezone.utc):
    return False
   body=self._body(receipt.receipt_id,receipt.protocol_id,receipt.request_hash,receipt.sir_hash,
    receipt.execution_ref,receipt.readback_contract_ref,receipt.target_structure_ref,
    receipt.observed_version,receipt.observed_state_hash,receipt.outcome,receipt.observed_at,
    receipt.verifier_id,receipt.provider_ref,receipt.observation_evidence_snapshot_digest)
   expected=hmac.new(self._key,json.dumps(body,sort_keys=True,separators=(",",":"),
    ensure_ascii=False,allow_nan=False).encode("utf-8"),hashlib.sha256).hexdigest()
   if not hmac.compare_digest(expected,receipt.signature):
    return False
   if matched_contract is not None and len(matched_contract)==8:
    resolver=self.evidence_resolver
    if resolver is None:
     return False
    return bool(resolver.verify(receipt,matched_contract,now=now))
   return True
  except (TypeError,ValueError,AttributeError):
   return False


@dataclass(frozen=True)
class ProtocolLifecycle:
 protocol_id:str; state:ProtocolState=ProtocolState.DRAFT; version:int=1
 request_hash:str=""; sir_hash:str=""; idempotency_key:str=""; nonce:str=""; issued_at:str=""
 validation_ref:str=""; evidence_request_ref:str=""; authorization_ref:str=""; execution_ref:str=""
 readback_ref:str=""; compensation_ref:str=""; error_code:str=""; human_review_ref:str=""; expires_at:str=""
 reconciliation_ref:str=""
 authorization_receipt_digest:str=""
 readback_receipt_digest:str=""
 execution_receipt_digest:str=""
 compensation_receipt_digest:str=""
 target_structure_ref:str=""
 readback_contracts:tuple[tuple[Any,...],...]=()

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
 output_contract=request.output_contract
 readback_contracts=()
 if "sir_readback_contracts" in output_contract:
  raw_contracts=output_contract.get("sir_readback_contracts")
  refs=output_contract.get("sir_readback_contract_refs")
  if not isinstance(raw_contracts,(list,tuple)) or not isinstance(refs,(list,tuple)):
   raise ValueError("PROTOCOL_READBACK_CONTRACT_BINDING_INVALID")
  if (
   output_contract.get("sir_readback_contracts_digest")!=digest(list(raw_contracts))
   or output_contract.get("sir_readback_target_structure_ref")!=request.target_structure_ref
   or output_contract.get("sir_readback_identity_contract_ref")!=request.identity_contract_ref
   or output_contract.get("sir_readback_scope_id")!=request.semantic_scope
   or output_contract.get("sir_readback_semantic_version")!=request.semantic_version
  ):
   raise ValueError("PROTOCOL_READBACK_CONTRACT_CONTEXT_MISMATCH")
  parsed=[]
  for item in raw_contracts:
   if not isinstance(item,Mapping):
    raise ValueError("PROTOCOL_READBACK_CONTRACT_ITEM_INVALID")
   contract_id=item.get("contract_id")
   target_ref=item.get("target_structure_ref")
   expected_version=item.get("expected_structure_version")
   identity_ref=item.get("identity_contract_ref")
   scope=item.get("scope_id")
   provider_ref=item.get("observation_method_ref","")
   raw_postcondition_refs=item.get("postcondition_refs",())
   if (
    not all(isinstance(x,str) and x.strip() for x in (contract_id,target_ref,identity_ref,scope))
    or not isinstance(provider_ref,str)
    or not isinstance(raw_postcondition_refs,(list,tuple))
    or type(expected_version) is not int or expected_version<1
    or target_ref!=request.target_structure_ref
    or identity_ref!=request.identity_contract_ref
    or scope!=request.semantic_scope
   ):
    raise ValueError("PROTOCOL_READBACK_CONTRACT_ITEM_INVALID")
   postcondition_refs=tuple(raw_postcondition_refs)
   if (
    any(not isinstance(ref,str) or not ref.strip() for ref in postcondition_refs)
    or postcondition_refs!=tuple(sorted(set(postcondition_refs)))
    or (postcondition_refs and not provider_ref.strip())
   ):
    raise ValueError("PROTOCOL_READBACK_CONTRACT_POSTCONDITION_BINDING_INVALID")
   raw_specs=item.get("postcondition_specs",())
   if not isinstance(raw_specs,(list,tuple)):
    raise ValueError("PROTOCOL_READBACK_POSTCONDITION_SPECS_INVALID")
   postcondition_specs=tuple(dict(spec) for spec in raw_specs if isinstance(spec,Mapping))
   if len(postcondition_specs)!=len(raw_specs):
    raise ValueError("PROTOCOL_READBACK_POSTCONDITION_SPECS_INVALID")
   if postcondition_specs:
    spec_refs=tuple(sorted(spec.get("condition_ref","") for spec in postcondition_specs))
    if (
     not provider_ref.strip() or not postcondition_refs
     or spec_refs!=postcondition_refs
     or any(spec.get("output_structure_ref")!=target_ref for spec in postcondition_specs)
     or any(spec.get("scope_id")!=scope for spec in postcondition_specs)
    ):
     raise ValueError("PROTOCOL_READBACK_POSTCONDITION_SPECS_BINDING_INVALID")
    parsed.append((contract_id,target_ref,expected_version,identity_ref,scope,
                   provider_ref,postcondition_refs,postcondition_specs))
   elif provider_ref and postcondition_refs:
    parsed.append((contract_id,target_ref,expected_version,identity_ref,scope,provider_ref,postcondition_refs))
   elif provider_ref:
    parsed.append((contract_id,target_ref,expected_version,identity_ref,scope,provider_ref))
   else:
    parsed.append((contract_id,target_ref,expected_version,identity_ref,scope))
  parsed.sort(key=lambda item:item[0])
  expected_refs=[item[0] for item in parsed]
  if len(expected_refs)!=len(set(expected_refs)) or list(refs)!=expected_refs:
   raise ValueError("PROTOCOL_READBACK_CONTRACT_REFERENCE_MISMATCH")
  readback_contracts=tuple(parsed)
 return ProtocolLifecycle(
  request.protocol_id,request_hash=digest(asdict(request)),sir_hash=request.sir_hash,
  idempotency_key=request.idempotency_key,nonce=request.nonce,issued_at=request.issued_at,
  expires_at=request.expires_at,target_structure_ref=request.target_structure_ref,
  readback_contracts=readback_contracts,
 )

def transition_protocol(record:ProtocolLifecycle,next_state:ProtocolState,*,now:datetime|None=None,
 expected_version:int|None=None,validation_ref:str="",evidence_request_ref:str="",authorization_ref:str="",
 execution_ref:str="",readback_ref:str="",compensation_ref:str="",reconciliation_ref:str="",
 error_code:str="",human_review_ref:str="",authorization_receipt:AuthorizationReceipt|None=None,
 authorization_verifier:AuthorizationVerifier|None=None,readback_receipt:ReadbackReceipt|None=None,
 readback_verifier:ReadbackVerifier|None=None,execution_receipt:ExecutionReceipt|None=None,
 execution_verifier:ExecutionVerifier|None=None,compensation_receipt:CompensationReceipt|None=None,
 compensation_verifier:CompensationVerifier|None=None)->ProtocolLifecycle:
 if (not isinstance(record,ProtocolLifecycle) or not isinstance(record.state,ProtocolState)
     or not isinstance(next_state,ProtocolState) or type(record.version) is not int or record.version<1):
  raise ValueError("PROTOCOL_STATE_INVALID")
 if not isinstance(record.protocol_id,str) or not record.protocol_id.strip():
  raise ValueError("PROTOCOL_ID_OR_VERSION_INVALID")
 text_fields=(record.request_hash,record.sir_hash,record.idempotency_key,record.nonce,record.issued_at,
  record.validation_ref,record.evidence_request_ref,record.authorization_ref,record.execution_ref,
  record.readback_ref,record.compensation_ref,record.error_code,record.human_review_ref,
  record.expires_at,record.reconciliation_ref,record.authorization_receipt_digest,record.readback_receipt_digest,record.execution_receipt_digest,record.compensation_receipt_digest,record.target_structure_ref)
 if any(not isinstance(x,str) for x in text_fields):
  raise ValueError("PROTOCOL_LIFECYCLE_FIELD_TYPE_INVALID")
 if not isinstance(record.readback_contracts,tuple):
  raise ValueError("PROTOCOL_READBACK_CONTRACTS_INVALID")
 for item in record.readback_contracts:
  if (
   not isinstance(item,tuple) or len(item) not in {5,6,7,8}
   or not all(isinstance(x,str) and x.strip() for x in (item[0],item[1],item[3],item[4]))
   or type(item[2]) is not int or item[2]<1
   or (len(item)>=6 and (not isinstance(item[5],str) or not item[5].strip()))
   or (len(item)>=7 and (
    not isinstance(item[6],tuple) or not item[6]
    or any(not isinstance(ref,str) or not ref.strip() for ref in item[6])
    or item[6]!=tuple(sorted(set(item[6])))
   ))
   or (len(item)==8 and (
    not isinstance(item[7],tuple) or not item[7]
    or any(not isinstance(spec,Mapping) for spec in item[7])
   ))
  ):
   raise ValueError("PROTOCOL_READBACK_CONTRACTS_INVALID")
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

 authorization_receipt_digest=record.authorization_receipt_digest
 if next_state in {ProtocolState.AUTHORIZED,ProtocolState.DENIED}:
  if not all((record.request_hash,record.sir_hash,record.idempotency_key,record.nonce)):
   raise ValueError("PROTOCOL_AUTHORIZATION_BINDING_REQUIRED")
  if authorization_receipt is None or authorization_verifier is None:
   raise ValueError("PROTOCOL_AUTHORIZATION_RECEIPT_REQUIRED")
  if not authorization_verifier.verify(authorization_receipt,record,now=now or datetime.now(timezone.utc)):
   raise ValueError("PROTOCOL_AUTHORIZATION_RECEIPT_INVALID")
  expected_decision="ALLOW" if next_state is ProtocolState.AUTHORIZED else "DENY"
  if authorization_receipt.decision!=expected_decision:
   raise ValueError("PROTOCOL_AUTHORIZATION_DECISION_MISMATCH")
  if authorization_ref and authorization_ref!=authorization_receipt.receipt_id:
   raise ValueError("PROTOCOL_AUTHORIZATION_REFERENCE_MISMATCH")
  authorization_ref=authorization_receipt.receipt_id
  authorization_receipt_digest=digest(asdict(authorization_receipt))

 compensation_receipt_digest=record.compensation_receipt_digest
 if next_state is ProtocolState.COMPENSATED or (
     next_state is ProtocolState.MANUAL_RECOVERY and record.state is ProtocolState.COMPENSATION_PENDING):
  if compensation_receipt is None or compensation_verifier is None:
   raise ValueError("PROTOCOL_COMPENSATION_RECEIPT_REQUIRED")
  if not compensation_verifier.verify(compensation_receipt,record,now=now or datetime.now(timezone.utc)):
   raise ValueError("PROTOCOL_COMPENSATION_RECEIPT_INVALID")
  expected_outcome="SUCCESS" if next_state is ProtocolState.COMPENSATED else "FAILED"
  if compensation_receipt.outcome!=expected_outcome:
   raise ValueError("PROTOCOL_COMPENSATION_OUTCOME_MISMATCH")
  if compensation_ref and compensation_ref!=compensation_receipt.compensation_ref:
   raise ValueError("PROTOCOL_COMPENSATION_REFERENCE_MISMATCH")
  compensation_ref=compensation_receipt.compensation_ref
  compensation_receipt_digest=digest(asdict(compensation_receipt))
 if next_state is ProtocolState.RECONCILIATION_PENDING and not reconciliation_ref:
  raise ValueError("RECONCILIATION_REFERENCE_REQUIRED")
 if next_state is ProtocolState.NEEDS_EVIDENCE and not evidence_request_ref: raise ValueError("EVIDENCE_REQUEST_REFERENCE_REQUIRED")
 if next_state is ProtocolState.NEEDS_HUMAN and not human_review_ref: raise ValueError("HUMAN_REVIEW_REFERENCE_REQUIRED")
 if next_state is ProtocolState.VALIDATED and not validation_ref: raise ValueError("VALIDATION_CERTIFICATE_REQUIRED")
 if next_state in {ProtocolState.REJECTED,ProtocolState.DENIED,ProtocolState.EXECUTION_FAILED,ProtocolState.VERIFICATION_FAILED} and not error_code:
  raise ValueError("PROTOCOL_ERROR_CODE_REQUIRED")
 execution_receipt_digest=record.execution_receipt_digest
 if record.state is ProtocolState.RECONCILIATION_PENDING and reconciliation_ref and reconciliation_ref!=record.reconciliation_ref:
  raise ValueError("PROTOCOL_RECONCILIATION_REFERENCE_MISMATCH")
 if next_state in {ProtocolState.EXECUTING,ProtocolState.EXECUTED_UNVERIFIED,
                   ProtocolState.EXECUTION_FAILED,ProtocolState.EXECUTION_OUTCOME_UNKNOWN}:
  if execution_receipt is None or execution_verifier is None:
   raise ValueError("PROTOCOL_EXECUTION_RECEIPT_REQUIRED")
  expected_execution_ref=execution_ref or record.execution_ref or execution_receipt.execution_ref
  if not execution_verifier.verify(execution_receipt,record,
      expected_execution_ref=expected_execution_ref,now=now or datetime.now(timezone.utc)):
   raise ValueError("PROTOCOL_EXECUTION_RECEIPT_INVALID")
  expected_outcome={ProtocolState.EXECUTING:"STARTED",ProtocolState.EXECUTED_UNVERIFIED:"SUCCESS",
   ProtocolState.EXECUTION_FAILED:"FAILED",ProtocolState.EXECUTION_OUTCOME_UNKNOWN:"UNKNOWN"}[next_state]
  if execution_receipt.outcome!=expected_outcome:
   raise ValueError("PROTOCOL_EXECUTION_OUTCOME_MISMATCH")
  if next_state is ProtocolState.EXECUTING:
   execution_ref=execution_receipt.execution_ref
  elif execution_receipt.execution_ref!=record.execution_ref:
   raise ValueError("PROTOCOL_EXECUTION_REFERENCE_MISMATCH")
  execution_receipt_digest=digest(asdict(execution_receipt))
 if next_state is ProtocolState.MANUAL_RECOVERY and record.state is ProtocolState.RECONCILIATION_PENDING:
  if execution_receipt is None or execution_verifier is None:
   raise ValueError("PROTOCOL_RECONCILIATION_RECEIPT_REQUIRED")
  if not execution_verifier.verify(
      execution_receipt,record,expected_execution_ref=record.execution_ref,
      now=now or datetime.now(timezone.utc)):
   raise ValueError("PROTOCOL_RECONCILIATION_RECEIPT_INVALID")
  if execution_receipt.outcome!="UNKNOWN":
   raise ValueError("PROTOCOL_RECONCILIATION_OUTCOME_MISMATCH")
  if execution_receipt.reconciliation_ref!=record.reconciliation_ref:
   raise ValueError("PROTOCOL_RECONCILIATION_REFERENCE_MISMATCH")
  execution_receipt_digest=digest(asdict(execution_receipt))
 if next_state is ProtocolState.EXECUTING and not record.authorization_ref:
  raise ValueError("AUTHORIZED_EXECUTION_REFERENCE_REQUIRED")
 if next_state is ProtocolState.READBACK_PENDING and not record.execution_ref:
  raise ValueError("READBACK_REQUIRES_EXECUTION_REFERENCE")

 readback_receipt_digest=record.readback_receipt_digest
 if next_state in {ProtocolState.VERIFIED_COMMITTED,ProtocolState.VERIFICATION_FAILED}:
  if readback_receipt is None or readback_verifier is None:
   raise ValueError("PROTOCOL_READBACK_RECEIPT_REQUIRED")
  if not readback_verifier.verify(readback_receipt,record,now=now or datetime.now(timezone.utc)):
   raise ValueError("PROTOCOL_READBACK_RECEIPT_INVALID")
  expected_outcome="MATCH" if next_state is ProtocolState.VERIFIED_COMMITTED else "MISMATCH"
  if readback_receipt.outcome!=expected_outcome:
   raise ValueError("PROTOCOL_READBACK_OUTCOME_MISMATCH")
  if readback_ref and readback_ref!=readback_receipt.receipt_id:
   raise ValueError("PROTOCOL_READBACK_REFERENCE_MISMATCH")
  readback_ref=readback_receipt.receipt_id
  readback_receipt_digest=digest(asdict(readback_receipt))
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
  reconciliation_ref or record.reconciliation_ref,authorization_receipt_digest,
  readback_receipt_digest,execution_receipt_digest,compensation_receipt_digest,
  record.target_structure_ref,record.readback_contracts)
