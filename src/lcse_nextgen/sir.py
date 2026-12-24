"""Typed SIR module and non-authorizing RuleProtocol lowering."""
from __future__ import annotations
from dataclasses import asdict,dataclass,field
from datetime import datetime,timezone
from enum import Enum
import json
from typing import Any,Mapping
from .eag_ps import digest
from .dsl import DSL_VERSION,SEMANTIC_VERSION,NORMALIZER_VERSION,LCSEError,canonical_hash,normalize as normalize_dsl,typecheck as typecheck_dsl
from .checker import IndependentStructuralChecker
from .kernel import validate_nmind,validate_think_graph
from .rules import RuleResolutionStatus,validate_rule_snapshot
from .model import CheckStatus,Event,EventStatus,IdentityChangePolicy,RelationAssertion,SideEffectClass,StructureDynamics,TemporalBinding,StructureSnapshot,ThinkGraph,Verdict
from .ps_trust import PSTrustReceipt
SIR_VERSION="LCSE-SIR/0.1.0"
class ConstraintKind(str,Enum):
 P_ID="P_ID";P_TASK="P_TASK";P_EXEC="P_EXEC";DOMAIN="DOMAIN";RELATION="RELATION";RESOURCE="RESOURCE";POSTCONDITION="POSTCONDITION"
@dataclass(frozen=True)
class SIRConstraint:
 constraint_id:str;kind:ConstraintKind;owner_ref:str;rule_ref:str;scope_id:str;semantic_version:str;evidence_refs:tuple[str,...]=()
 formal_expression_ref:str="";formal_expression_ast:Mapping[str,Any]=field(default_factory=dict)
 formal_expression_hash:str="";schema_ref:str="";schema_hash:str="";formal_semantic_version:str=""
@dataclass(frozen=True)
class SIRSchemaSnapshot:
 schema_ref:str;schema_hash:str;semantic_version:str;schema_json:str
class SIRExternalRuleReferenceKind(str, Enum):
 PRECONDITION = "PRECONDITION"
 POSTCONDITION = "POSTCONDITION"
 DOMAIN_RULE = "DOMAIN_RULE"
 TARGET_CONDITION = "TARGET_CONDITION"
 READBACK_POSTCONDITION = "READBACK_POSTCONDITION"


@dataclass(frozen=True)
class SIRExternalRuleReference:
 ref: str
 kind: SIRExternalRuleReferenceKind
 source_ref: str
 scope_id: str
 semantic_version: str


@dataclass(frozen=True)
class SIRProofObligation:
 obligation_id:str;kind:str;subject_ref:str;checker_ref:str;scope_id:str;status:CheckStatus
@dataclass(frozen=True)
class SIRBackendRequirement:
 backend_family:str;capability_refs:tuple[str,...];supported_operation_refs:tuple[str,...]
 required_structure_types:tuple[str,...];resource_budget_ref:str;requires_readback:bool=True
@dataclass(frozen=True)
class SIRReadbackContract:
 contract_id:str;target_structure_ref:str;expected_structure_version:int
 observation_method_ref:str;postcondition_refs:tuple[str,...];identity_contract_ref:str;scope_id:str
@dataclass(frozen=True)
class SIRModule:
 sir_id:str;sir_version:str;semantic_version:str;scope_id:str;target_structure_ref:str
 target_structure_version:int;identity_contract_ref:str;structures:tuple[StructureSnapshot,...]
 relations:tuple[RelationAssertion,...];constraints:tuple[SIRConstraint,...];think_graph:ThinkGraph
 events:tuple[Event,...];evidence_snapshot_ref:str;proof_obligations:tuple[SIRProofObligation,...]
 backend_requirements:tuple[SIRBackendRequirement,...];readback_contracts:tuple[SIRReadbackContract,...]
 source_refs:tuple[str,...];schema_snapshots:tuple[SIRSchemaSnapshot,...]=()
@dataclass(frozen=True)
class SIRValidation:
 valid:bool;issues:tuple[str,...];sir_hash:str
@dataclass(frozen=True)
class RuleProtocolRequest:
 protocol_id:str;protocol_version:str;request_id:str;task_id:str;rule_refs:tuple[str,...]
 rule_snapshot_hash:str;target_structure_ref:str;structure_version:int;identity_contract_ref:str
 p_id_certificate_ref:str;p_id_certificate_digest:str;p_id_trust_receipt_ref:str;p_id_trust_receipt_digest:str
 sir_ref:str;sir_hash:str;operation_type:str;task_goal:str;semantic_scope:str;semantic_version:str
 execution_scope:tuple[str,...];required_structure:str;required_schema:tuple[str,...]
 core_constraints:tuple[str,...];task_constraints:tuple[str,...];formal_constraints:tuple[str,...]
 identity_policies:tuple[str,...];preconditions:tuple[str,...];postconditions:tuple[str,...]
 evidence_policy:Mapping[str,Any];evidence_snapshot_ref:str;process_steps:tuple[str,...]
 permission_policy:Mapping[str,Any];risk_policy:Mapping[str,Any];retry_policy:Mapping[str,Any]
 conflict_policy:Mapping[str,Any];fallback_policy:Mapping[str,Any];output_contract:Mapping[str,Any]
 audit_policy:Mapping[str,Any];actor_context:Mapping[str,Any];capability_request:Mapping[str,Any]
 nonce:str;issued_at:str;expires_at:str;idempotency_key:str
 external_rule_refs:tuple[SIRExternalRuleReference,...]=()

def lower_dsl_constraint(*,constraint_id:str,kind:ConstraintKind,owner_ref:str,rule_ref:str,scope_id:str,
 semantic_version:str,formal_expression_ref:str,program:Mapping[str,Any],schema:Mapping[str,Any],
 evidence_refs:tuple[str,...]=())->SIRConstraint:
 normalized=normalize_dsl(program,schema);typecheck_dsl(normalized,schema)
 return SIRConstraint(constraint_id,kind,owner_ref,rule_ref,scope_id,semantic_version,evidence_refs,
  formal_expression_ref,normalized["expr"],normalized["ast_hash"],normalized["schema_ref"],normalized["schema_hash"],
  normalized["semantic_version"])
def protocol_hash(protocol:RuleProtocolRequest)->str:return digest(asdict(protocol))
def sir_payload(sir:SIRModule)->dict[str,Any]:
 payload=asdict(sir)
 payload["structures"]=sorted(payload["structures"],key=lambda x:(x["ref"]["structure_id"],x["ref"]["version"]))
 payload["relations"]=sorted(payload["relations"],key=lambda x:x["relation_id"])
 payload["constraints"]=sorted(payload["constraints"],key=lambda x:x["constraint_id"])
 payload["events"]=sorted(payload["events"],key=lambda x:x["event_id"])
 payload["proof_obligations"]=sorted(payload["proof_obligations"],key=lambda x:x["obligation_id"])
 payload["backend_requirements"]=sorted(payload["backend_requirements"],key=lambda x:(x["backend_family"],tuple(x["supported_operation_refs"])))
 payload["readback_contracts"]=sorted(payload["readback_contracts"],key=lambda x:x["contract_id"])
 payload["source_refs"]=sorted(payload["source_refs"])
 payload["schema_snapshots"]=sorted(payload["schema_snapshots"],key=lambda x:x["schema_ref"])
 payload["think_graph"]["nodes"]=sorted(payload["think_graph"]["nodes"],key=lambda x:x["nmind_id"])
 payload["think_graph"]["edges"]=sorted(payload["think_graph"]["edges"])
 return payload
def validate_sir(sir:SIRModule,*,external_rule_refs:tuple[SIRExternalRuleReference,...]=())->SIRValidation:
 try:
  return _validate_sir(sir,external_rule_refs=external_rule_refs)
 except (TypeError,ValueError,KeyError,AttributeError,IndexError,OverflowError,RecursionError):
  return SIRValidation(False,("SIR_MALFORMED_INPUT",),"")


def sir_hash(sir:SIRModule)->str:return digest(sir_payload(sir))

def _unique_json_object(pairs):
 out={}
 for key,value in pairs:
  if key in out:raise ValueError("SIR_SCHEMA_DUPLICATE_JSON_KEY")
  out[key]=value
 return out

def _resolve_schema_snapshots(snapshots,issues):
 resolved={}
 if not snapshots:
  issues.append("SIR_SCHEMA_SNAPSHOT_REQUIRED")
  return resolved
 for snapshot in snapshots:
  if not isinstance(snapshot,SIRSchemaSnapshot) or not all((snapshot.schema_ref,snapshot.schema_hash,snapshot.semantic_version,snapshot.schema_json)):
   issues.append("SIR_SCHEMA_SNAPSHOT_INVALID")
   continue
  if snapshot.schema_ref in resolved:
   issues.append("SIR_SCHEMA_SNAPSHOT_DUPLICATE")
   continue
  try:
   schema=json.loads(snapshot.schema_json,object_pairs_hook=_unique_json_object,
    parse_constant=lambda value:(_ for _ in ()).throw(ValueError("NON_FINITE_JSON_NUMBER")))
   canonical=json.dumps(schema,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
  except (TypeError,ValueError,json.JSONDecodeError):
   issues.append("SIR_SCHEMA_SNAPSHOT_INVALID")
   continue
  if not isinstance(schema,dict) or canonical!=snapshot.schema_json:
   issues.append("SIR_SCHEMA_SNAPSHOT_NOT_CANONICAL")
   continue
  if schema.get("schema_ref")!=snapshot.schema_ref:
   issues.append("SIR_SCHEMA_SNAPSHOT_REF_MISMATCH")
   continue
  if canonical_hash(schema)!=snapshot.schema_hash:
   issues.append("SIR_SCHEMA_SNAPSHOT_HASH_MISMATCH")
   continue
  if snapshot.semantic_version!=SEMANTIC_VERSION:
   issues.append("SIR_SCHEMA_SEMANTIC_VERSION_UNSUPPORTED")
   continue
  resolved[snapshot.schema_ref]=(snapshot,schema)
 return resolved

def _validate_sir(sir:SIRModule,*,external_rule_refs:tuple[SIRExternalRuleReference,...]=())->SIRValidation:
 issues=[]
 if not isinstance(external_rule_refs,tuple):
  issues.append("SIR_EXTERNAL_RULE_REFERENCES_MUST_BE_TUPLE")
  external_rule_refs=()
 external_kinds=set()
 external_keys=set()
 for external in external_rule_refs:
  if (not isinstance(external,SIRExternalRuleReference)
      or not isinstance(external.kind,SIRExternalRuleReferenceKind)
      or not all(isinstance(x,str) and x.strip() for x in
       (external.ref,external.source_ref,external.scope_id,external.semantic_version))):
   issues.append("SIR_EXTERNAL_RULE_REFERENCE_INVALID")
   continue
  key=(external.ref,external.kind,external.source_ref)
  if key in external_keys:
   issues.append("SIR_EXTERNAL_RULE_REFERENCE_DUPLICATE")
  external_keys.add(key)
  if external.scope_id!=sir.scope_id or external.semantic_version!=sir.semantic_version:
   issues.append("SIR_EXTERNAL_RULE_REFERENCE_SCOPE_OR_SEMANTIC_VERSION_MISMATCH")
  external_kinds.add((external.ref,external.kind))
 if sir.sir_version!=SIR_VERSION:issues.append("SIR_VERSION_UNSUPPORTED")
 if not all((sir.sir_id,sir.semantic_version,sir.scope_id,sir.target_structure_ref,sir.identity_contract_ref,sir.evidence_snapshot_ref)):
  issues.append("SIR_REQUIRED_HEADER_FIELDS_MISSING")
 if sir.target_structure_version<1:issues.append("SIR_TARGET_VERSION_INVALID")
 keys=[(x.ref.structure_id,x.ref.version) for x in sir.structures]
 if not sir.structures or len(keys)!=len(set(keys)):issues.append("SIR_STRUCTURE_TABLE_INVALID")
 by_key={(x.ref.structure_id,x.ref.version):x for x in sir.structures};ids={x.ref.structure_id for x in sir.structures}
 if any(x.ref.scope_id!=sir.scope_id for x in sir.structures):issues.append("SIR_STRUCTURE_SCOPE_MISMATCH")
 if any(not isinstance(x.ref.static_dynamic,StructureDynamics) for x in sir.structures):issues.append("SIR_STRUCTURE_DYNAMICS_AXIS_INVALID")
 if any(not isinstance(x.ref.temporal_type,TemporalBinding) for x in sir.structures):issues.append("SIR_STRUCTURE_TEMPORAL_AXIS_INVALID")
 target=by_key.get((sir.target_structure_ref,sir.target_structure_version))
 if target is None:issues.append("SIR_TARGET_STRUCTURE_NOT_FOUND")
 elif target.ref.identity_contract_ref!=sir.identity_contract_ref:issues.append("SIR_TARGET_IDENTITY_CONTRACT_MISMATCH")
 try:
  order=validate_think_graph(sir.think_graph)
  if not order:issues.append("SIR_OPERATION_GRAPH_EMPTY")
 except (ValueError,TypeError):issues.append("SIR_OPERATION_GRAPH_INVALID")
 nodes={n.nmind_id:n for n in sir.think_graph.nodes}
 expected_external_refs=set()
 for node in nodes.values():
  for ref in node.operation.precondition_ids:
   expected_external_refs.add((ref,SIRExternalRuleReferenceKind.PRECONDITION,node.operation.operation_id))
  for ref in node.operation.postcondition_ids:
   expected_external_refs.add((ref,SIRExternalRuleReferenceKind.POSTCONDITION,node.operation.operation_id))
  expected_external_refs.add((node.operation.domain_rule_ref,SIRExternalRuleReferenceKind.DOMAIN_RULE,
   node.operation.operation_id))
  for ref in node.target_contract.required_conditions:
   expected_external_refs.add((ref,SIRExternalRuleReferenceKind.TARGET_CONDITION,node.target_contract.target_ref))
 for readback in sir.readback_contracts:
  for ref in readback.postcondition_refs:
   expected_external_refs.add((ref,SIRExternalRuleReferenceKind.READBACK_POSTCONDITION,readback.contract_id))
 for external in external_rule_refs:
  if isinstance(external,SIRExternalRuleReference) and (
      external.ref,external.kind,external.source_ref) not in expected_external_refs:
   issues.append("SIR_EXTERNAL_RULE_REFERENCE_UNUSED_OR_SOURCE_MISMATCH")
 independent_checker=IndependentStructuralChecker()
 for node in nodes.values():
  try:
   primary=validate_nmind(node)
   independent=independent_checker.verify(node)
  except (TypeError,ValueError,AttributeError,KeyError):
   issues.append("SIR_NMIND_VALIDATION_ERROR")
  else:
   if primary.verdict is not Verdict.ACCEPT_CANDIDATE:issues.append("SIR_NMIND_PRIMARY_NOT_ACCEPTED:"+node.nmind_id)
   if independent.verdict is not Verdict.ACCEPT_CANDIDATE:issues.append("SIR_NMIND_INDEPENDENT_NOT_ACCEPTED:"+node.nmind_id)
   if primary.verdict is not independent.verdict:issues.append("SIR_NMIND_CHECKER_DIVERGENCE:"+node.nmind_id)
  if node.operation.scope_id!=sir.scope_id:issues.append("SIR_OPERATION_SCOPE_MISMATCH")
  for snap in (*node.inputs,*node.candidate_outputs):
   if (snap.ref.structure_id,snap.ref.version) not in by_key:issues.append("SIR_OPERATION_STRUCTURE_REFERENCE_MISSING")
 relation_ids=set()
 for rel in sir.relations:
  if not isinstance(rel,RelationAssertion) or not rel.relation_id or rel.relation_id in relation_ids:issues.append("SIR_RELATION_ID_INVALID")
  relation_ids.add(getattr(rel,"relation_id",None))
  if getattr(rel,"scope_id",None)!=sir.scope_id:issues.append("SIR_RELATION_SCOPE_MISMATCH")
  endpoints=(*getattr(rel,"source_structure_refs",()),*getattr(rel,"target_structure_refs",()))
  if any(x not in ids for x in endpoints):issues.append("SIR_RELATION_ENDPOINT_MISSING")
 schema_snapshots=_resolve_schema_snapshots(sir.schema_snapshots,issues)
 constraint_ids=set();constraints_by_id={};kinds=set()
 for c in sir.constraints:
  if not c.constraint_id or c.constraint_id in constraint_ids:issues.append("SIR_CONSTRAINT_ID_INVALID")
  constraint_ids.add(c.constraint_id);constraints_by_id[c.constraint_id]=c
  if not isinstance(c.kind,ConstraintKind):issues.append("SIR_CONSTRAINT_KIND_INVALID")
  else:kinds.add(c.kind)
  if c.scope_id!=sir.scope_id:issues.append("SIR_CONSTRAINT_SCOPE_MISMATCH")
  if c.semantic_version!=sir.semantic_version:issues.append("SIR_CONSTRAINT_SEMANTIC_VERSION_MISMATCH")
  if any(not isinstance(x,str) or not x.strip() for x in c.evidence_refs):issues.append("SIR_CONSTRAINT_EVIDENCE_REFERENCE_INVALID")
  if not all((c.owner_ref,c.rule_ref,c.semantic_version,c.formal_expression_ref,c.formal_expression_hash,c.schema_ref,c.schema_hash,c.formal_semantic_version)):
   issues.append("SIR_CONSTRAINT_REFERENCE_MISSING")
  try:
   if canonical_hash(dict(c.formal_expression_ast))!=c.formal_expression_hash:issues.append("SIR_CONSTRAINT_AST_HASH_MISMATCH")
  except (TypeError,ValueError):issues.append("SIR_CONSTRAINT_AST_INVALID")
  snapshot_entry=schema_snapshots.get(c.schema_ref)
  if snapshot_entry is None or snapshot_entry[0].schema_hash!=c.schema_hash:
   issues.append("SIR_CONSTRAINT_SCHEMA_SNAPSHOT_MISMATCH")
  elif c.formal_semantic_version!=snapshot_entry[0].semantic_version:
   issues.append("SIR_CONSTRAINT_SEMANTIC_VERSION_MISMATCH")
  else:
   try:
    program={"dsl_version":DSL_VERSION,"semantic_version":c.formal_semantic_version,
     "schema_ref":c.schema_ref,"expr":dict(c.formal_expression_ast),"schema_hash":c.schema_hash,
     "ast_hash":c.formal_expression_hash,"normalizer_version":NORMALIZER_VERSION}
    typecheck_dsl(program,snapshot_entry[1])
   except (LCSEError,TypeError,ValueError,KeyError):
    issues.append("SIR_CONSTRAINT_TYPECHECK_FAILED:"+c.constraint_id)
 if ConstraintKind.P_ID not in kinds:issues.append("SIR_P_ID_CONSTRAINT_REQUIRED")
 if ConstraintKind.P_TASK not in kinds:issues.append("SIR_P_TASK_CONSTRAINT_REQUIRED")
 if any(n.constraints.execution_applicable for n in nodes.values()) and ConstraintKind.P_EXEC not in kinds:
  issues.append("SIR_P_EXEC_CONSTRAINT_REQUIRED")
 constraint_refs={x.constraint_id for x in sir.constraints};rule_refs={x.rule_ref for x in sir.constraints}
 for node in nodes.values():
  if any(x not in constraint_refs and (x,SIRExternalRuleReferenceKind.PRECONDITION) not in external_kinds
      for x in node.operation.precondition_ids):issues.append("SIR_OPERATION_PRECONDITION_REFERENCE_MISSING")
  if any(x not in constraint_refs and (x,SIRExternalRuleReferenceKind.POSTCONDITION) not in external_kinds
      for x in node.operation.postcondition_ids):issues.append("SIR_OPERATION_POSTCONDITION_REFERENCE_MISSING")
  if node.operation.domain_rule_ref not in rule_refs and (
      node.operation.domain_rule_ref,SIRExternalRuleReferenceKind.DOMAIN_RULE) not in external_kinds:
   issues.append("SIR_OPERATION_DOMAIN_RULE_REFERENCE_MISSING")
  if any(x not in constraint_refs and (x,SIRExternalRuleReferenceKind.TARGET_CONDITION) not in external_kinds
      for x in node.target_contract.required_conditions):issues.append("SIR_TARGET_CONDITION_REFERENCE_MISSING")
 proof_ids=set()
 for p in sir.proof_obligations:
  if not all((p.obligation_id,p.kind,p.subject_ref,p.checker_ref,p.scope_id)) or p.obligation_id in proof_ids:issues.append("SIR_PROOF_OBLIGATION_INVALID")
  proof_ids.add(p.obligation_id)
  if p.scope_id!=sir.scope_id or not isinstance(p.status,CheckStatus):issues.append("SIR_PROOF_OBLIGATION_SCOPE_OR_STATUS_INVALID")
  elif p.status is CheckStatus.FAIL:issues.append("SIR_PROOF_OBLIGATION_FAILED:"+p.obligation_id)
  elif p.status is CheckStatus.UNKNOWN:issues.append("SIR_PROOF_OBLIGATION_UNRESOLVED:"+p.obligation_id)
  elif p.status is CheckStatus.CONFLICT:issues.append("SIR_PROOF_OBLIGATION_CONFLICT:"+p.obligation_id)
 if not sir.proof_obligations:issues.append("SIR_PROOF_OBLIGATIONS_REQUIRED")
 if not sir.backend_requirements:issues.append("SIR_BACKEND_REQUIREMENTS_REQUIRED")
 operation_ids={n.operation.operation_id for n in nodes.values()}
 for b in sir.backend_requirements:
  if not all((b.backend_family,b.resource_budget_ref)) or not b.capability_refs or not b.supported_operation_refs:issues.append("SIR_BACKEND_REQUIREMENT_INVALID")
  if type(b.requires_readback) is not bool:issues.append("SIR_BACKEND_READBACK_FLAG_INVALID")
  if any(x not in operation_ids for x in b.supported_operation_refs):issues.append("SIR_BACKEND_OPERATION_REFERENCE_MISSING")
  if any(not isinstance(x,str) or not x for x in (*b.capability_refs,*b.required_structure_types)):issues.append("SIR_BACKEND_CAPABILITY_REFERENCE_INVALID")
 readback_ids=set();readback_contract_ids=set()
 for r in sir.readback_contracts:
  if r.contract_id in readback_contract_ids:issues.append("SIR_READBACK_CONTRACT_ID_DUPLICATE")
  readback_contract_ids.add(r.contract_id)
  if (not all((r.contract_id,r.target_structure_ref,r.observation_method_ref,r.identity_contract_ref,r.scope_id))
      or type(r.expected_structure_version) is not int or r.expected_structure_version<1 or not r.postcondition_refs):
   issues.append("SIR_READBACK_CONTRACT_INVALID")
  if r.scope_id!=sir.scope_id or r.target_structure_ref not in ids:issues.append("SIR_READBACK_SCOPE_OR_TARGET_INVALID")
  if any(x not in constraint_ids and (x,SIRExternalRuleReferenceKind.READBACK_POSTCONDITION) not in external_kinds
      for x in r.postcondition_refs):issues.append("SIR_READBACK_POSTCONDITION_REFERENCE_MISSING")
  matches=[x for x in sir.structures if x.ref.structure_id==r.target_structure_ref and x.ref.version==r.expected_structure_version]
  if not matches or matches[0].ref.identity_contract_ref!=r.identity_contract_ref:issues.append("SIR_READBACK_IDENTITY_OR_VERSION_MISMATCH")
  readback_ids.add((r.target_structure_ref,r.expected_structure_version))
 for node in nodes.values():
  if not getattr(node, "postcondition_contract_required", False):
   continue
  typed_contract=getattr(node, "readback_contract", None)
  if typed_contract is None:
   issues.append("SIR_TYPED_READBACK_CONTRACT_MISSING")
   continue
  matches=[item for item in sir.readback_contracts if item.contract_id==typed_contract.contract_ref]
  if len(matches)!=1:
   issues.append("SIR_TYPED_READBACK_CONTRACT_REFERENCE_MISMATCH")
   continue
  readback=matches[0]
  if len(typed_contract.output_structure_refs)!=1:
   issues.append("SIR_TYPED_READBACK_SINGLE_OUTPUT_REQUIRED")
   continue
  output_ref=typed_contract.output_structure_refs[0]
  output_matches=[item for item in node.candidate_outputs if item.ref.structure_id==output_ref]
  if len(output_matches)!=1:
   issues.append("SIR_TYPED_READBACK_OUTPUT_MISMATCH")
   continue
  output=output_matches[0]
  if (
      readback.target_structure_ref!=output_ref
      or readback.expected_structure_version!=output.ref.version
      or readback.observation_method_ref!=typed_contract.provider_ref
      or tuple(sorted(readback.postcondition_refs))!=tuple(sorted(typed_contract.postcondition_refs))
      or readback.identity_contract_ref!=output.ref.identity_contract_ref
      or readback.scope_id!=node.operation.scope_id
      or not typed_contract.result_contract_ref
      or typed_contract.result_contract_ref!=node.target_contract.result_contract_ref
  ):
   issues.append("SIR_TYPED_READBACK_CONTRACT_BINDING_MISMATCH")
  for condition_ref in typed_contract.postcondition_refs:
   constraint=constraints_by_id.get(condition_ref)
   if constraint is None or constraint.kind is not ConstraintKind.POSTCONDITION:
    issues.append("SIR_TYPED_POSTCONDITION_CONSTRAINT_MISSING:"+condition_ref)
   obligations=[item for item in sir.proof_obligations if item.obligation_id==condition_ref]
   if (
       len(obligations)!=1
       or obligations[0].kind!="POSTCONDITION"
       or obligations[0].subject_ref!=output_ref
       or obligations[0].checker_ref!=typed_contract.verifier_ref
       or obligations[0].scope_id!=node.operation.scope_id
       or obligations[0].status is not CheckStatus.PASS
   ):
    issues.append("SIR_TYPED_POSTCONDITION_PROOF_OBLIGATION_MISMATCH:"+condition_ref)
 for node in nodes.values():
  if node.operation.footprint.side_effect_class is not SideEffectClass.PURE:
   for output in node.candidate_outputs:
    if (output.ref.structure_id,output.ref.version) not in readback_ids:issues.append("SIR_SIDE_EFFECT_REQUIRES_READBACK")
 if len({e.event_id for e in sir.events})!=len(sir.events):issues.append("SIR_EVENT_ID_INVALID")
 if any(not e.event_id or not e.goal_ref or e.target_structure_ref not in ids
        or type(e.version) is not int or e.version<1 or not isinstance(e.status,EventStatus)
        or any(not isinstance(x,str) or not x.strip() for x in e.evidence_refs)
        for e in sir.events):issues.append("SIR_EVENT_CONTRACT_INVALID")
 if any(e.think_graph_ref and e.think_graph_ref!=sir.think_graph.graph_id for e in sir.events):
  issues.append("SIR_EVENT_THINK_GRAPH_REFERENCE_MISMATCH")
 if not sir.source_refs or any(not isinstance(x,str) or not x.strip() for x in sir.source_refs):issues.append("SIR_SOURCE_PROVENANCE_REQUIRED")
 if len(set(sir.source_refs))!=len(sir.source_refs):issues.append("SIR_SOURCE_PROVENANCE_DUPLICATE")
 try: current_hash=sir_hash(sir)
 except (TypeError,ValueError):current_hash="";issues.append("SIR_NON_CANONICAL_DATA")
 return SIRValidation(not issues,tuple(sorted(set(issues))),current_hash)


def _contains_sensitive_capability_material(value:Any)->bool:
 sensitive={"token","access_token","authorization_token","capability_token","secret","private_key",
  "client_secret","api_key","password","credential","authorization","bearer"}
 if isinstance(value,Mapping):
  for key,item in value.items():
   normalized=str(key).casefold().replace("-","_")
   if normalized in sensitive or normalized.endswith("_token") or "secret" in normalized:
    return True
   if _contains_sensitive_capability_material(item):return True
 elif isinstance(value,(tuple,list)):
  return any(_contains_sensitive_capability_material(item) for item in value)
 return False

def _validate_rule_protocol_request(request:RuleProtocolRequest)->tuple[str,...]:
 if not isinstance(request,RuleProtocolRequest):return ("RULE_PROTOCOL_REQUEST_TYPE_INVALID",)
 issues=[]
 try:_validate_protocol_context(asdict(request),require_rule_resolution=False)
 except ValueError as exc:issues.append(str(exc))
 required_strings=("target_structure_ref","identity_contract_ref","p_id_certificate_ref","p_id_certificate_digest",
  "p_id_trust_receipt_ref","p_id_trust_receipt_digest","sir_ref","sir_hash","semantic_scope",
  "required_structure","evidence_snapshot_ref")
 if any(not isinstance(getattr(request,k),str) or not getattr(request,k).strip() for k in required_strings):
  issues.append("RULE_PROTOCOL_REQUEST_REQUIRED_FIELD_INVALID")
 if type(request.structure_version)is not int or request.structure_version<1:
  issues.append("RULE_PROTOCOL_STRUCTURE_VERSION_INVALID")
 for label,value in (("sir_hash",request.sir_hash),("p_id_certificate_digest",request.p_id_certificate_digest),
  ("p_id_trust_receipt_digest",request.p_id_trust_receipt_digest)):
  if not isinstance(value,str) or len(value)!=64 or any(x not in "0123456789abcdef" for x in value):
   issues.append("RULE_PROTOCOL_"+label.upper()+"_INVALID")
 sequence_fields=("rule_refs","execution_scope","required_schema","core_constraints","task_constraints",
  "formal_constraints","identity_policies","preconditions","postconditions","process_steps")
 for name in sequence_fields:
  value=getattr(request,name)
  if not isinstance(value,(tuple,list)) or any(not isinstance(x,str) or not x.strip() for x in value):
   issues.append("RULE_PROTOCOL_SEQUENCE_INVALID:"+name)
  elif len(value)!=len(set(value)):
   issues.append("RULE_PROTOCOL_SEQUENCE_DUPLICATE:"+name)
 if not request.identity_policies or any(x not in {p.value for p in IdentityChangePolicy} for x in request.identity_policies):
  issues.append("RULE_PROTOCOL_IDENTITY_POLICY_INVALID")
 for key in ("typed_readback_contract_refs","typed_postcondition_witness_digests","result_contract_refs"):
  if key in request.output_contract:
   values=request.output_contract[key]
   if (
       not isinstance(values,(tuple,list))
       or any(not isinstance(value,str) or not value.strip() for value in values)
       or len(values)!=len(set(values))
       or tuple(values)!=tuple(sorted(values))
   ):
    issues.append("RULE_PROTOCOL_TYPED_POSTCONDITION_OUTPUT_BINDING_INVALID:"+key)
 if "typed_postcondition_witness_digests" in request.output_contract:
  for value in request.output_contract["typed_postcondition_witness_digests"]:
   if len(value)!=64 or any(ch not in "0123456789abcdef" for ch in value):
    issues.append("RULE_PROTOCOL_TYPED_POSTCONDITION_DIGEST_INVALID")
 if not isinstance(request.external_rule_refs,tuple):
  issues.append("RULE_PROTOCOL_EXTERNAL_RULE_REFS_MUST_BE_TUPLE")
 else:
  external_keys=[]
  for external in request.external_rule_refs:
   if (not isinstance(external,SIRExternalRuleReference)
       or not isinstance(external.kind,SIRExternalRuleReferenceKind)
       or not all(isinstance(x,str) and x.strip() for x in
        (external.ref,external.source_ref,external.scope_id,external.semantic_version))):
    issues.append("RULE_PROTOCOL_EXTERNAL_RULE_REF_INVALID")
    continue
   if external.scope_id!=request.semantic_scope:
    issues.append("RULE_PROTOCOL_EXTERNAL_RULE_REF_SCOPE_MISMATCH")
   if external.semantic_version!=request.semantic_version:
    issues.append("RULE_PROTOCOL_EXTERNAL_RULE_REF_SEMANTIC_VERSION_MISMATCH")
   external_keys.append((external.kind.value,external.ref,external.source_ref))
  if len(external_keys)!=len(set(external_keys)):
   issues.append("RULE_PROTOCOL_EXTERNAL_RULE_REF_DUPLICATE")
  if external_keys!=sorted(external_keys):
   issues.append("RULE_PROTOCOL_EXTERNAL_RULE_REFS_NONCANONICAL")
 return tuple(sorted(set(issues)))


def validate_rule_protocol_request(request:RuleProtocolRequest)->tuple[str,...]:
 try:
  return _validate_rule_protocol_request(request)
 except (TypeError,ValueError,KeyError,AttributeError,IndexError,OverflowError,RecursionError):
  return ("RULE_PROTOCOL_REQUEST_MALFORMED",)


def rule_protocol_request_to_mapping(request:RuleProtocolRequest)->dict[str,Any]:
 if not isinstance(request,RuleProtocolRequest):
  raise ValueError("RULE_PROTOCOL_REQUEST_TYPE_INVALID")
 issues=validate_rule_protocol_request(request)
 if issues:
  raise ValueError("RULE_PROTOCOL_REQUEST_INVALID:"+",".join(issues))
 try:
  return json.loads(json.dumps(asdict(request),sort_keys=True,separators=(",",":"),
   ensure_ascii=False,allow_nan=False))
 except (TypeError,ValueError,RecursionError):
  raise ValueError("RULE_PROTOCOL_REQUEST_NOT_JSON_SERIALIZABLE") from None


def rule_protocol_request_from_mapping(payload:Mapping[str,Any])->RuleProtocolRequest:
 if not isinstance(payload,Mapping):
  raise ValueError("RULE_PROTOCOL_PAYLOAD_MUST_BE_OBJECT")
 expected=set(RuleProtocolRequest.__dataclass_fields__)
 if set(payload)!=expected:
  raise ValueError("RULE_PROTOCOL_PAYLOAD_FIELDS_MISMATCH")
 raw=dict(payload)
 tuple_fields=("rule_refs","execution_scope","required_schema","core_constraints","task_constraints",
  "formal_constraints","identity_policies","preconditions","postconditions","process_steps")
 for name in tuple_fields:
  value=raw.get(name)
  if not isinstance(value,(tuple,list)):
   raise ValueError("RULE_PROTOCOL_PAYLOAD_SEQUENCE_INVALID:"+name)
  raw[name]=tuple(value)
 external=raw.get("external_rule_refs")
 if not isinstance(external,(tuple,list)):
  raise ValueError("RULE_PROTOCOL_PAYLOAD_EXTERNAL_REFS_INVALID")
 decoded=[]
 expected_external={"ref","kind","source_ref","scope_id","semantic_version"}
 for item in external:
  if not isinstance(item,Mapping) or set(item)!=expected_external:
   raise ValueError("RULE_PROTOCOL_PAYLOAD_EXTERNAL_REF_INVALID")
  try:
   decoded.append(SIRExternalRuleReference(item["ref"],
    SIRExternalRuleReferenceKind(item["kind"]),item["source_ref"],
    item["scope_id"],item["semantic_version"]))
  except (TypeError,ValueError):
   raise ValueError("RULE_PROTOCOL_PAYLOAD_EXTERNAL_REF_INVALID") from None
 raw["external_rule_refs"]=tuple(decoded)
 for name in ("evidence_policy","permission_policy","risk_policy","retry_policy",
  "conflict_policy","fallback_policy","output_contract","audit_policy",
  "actor_context","capability_request"):
  if not isinstance(raw.get(name),Mapping):
   raise ValueError("RULE_PROTOCOL_PAYLOAD_POLICY_INVALID:"+name)
  raw[name]=dict(raw[name])
 for name in ("typed_readback_contract_refs","typed_postcondition_witness_digests","result_contract_refs"):
  if name in raw["output_contract"]:
   value=raw["output_contract"][name]
   if not isinstance(value,(tuple,list)):
    raise ValueError("RULE_PROTOCOL_PAYLOAD_TYPED_OUTPUT_BINDING_INVALID:"+name)
   raw["output_contract"][name]=tuple(value)
 try:
  request=RuleProtocolRequest(**raw)
 except (TypeError,ValueError):
  raise ValueError("RULE_PROTOCOL_PAYLOAD_DECODE_FAILED") from None
 issues=validate_rule_protocol_request(request)
 if issues:
  raise ValueError("RULE_PROTOCOL_REQUEST_INVALID:"+",".join(issues))
 return request


def _validate_protocol_context(context:Mapping[str,Any],*,require_rule_resolution:bool=True)->None:
 strings=("protocol_id","protocol_version","request_id","task_id","p_id_certificate_ref","p_id_certificate_digest",
  "operation_type","task_goal","nonce","issued_at","expires_at","idempotency_key")
 if any(not isinstance(context.get(k),str) or not context[k].strip() for k in strings):raise ValueError("RULE_PROTOCOL_CONTEXT_INVALID_STRING_FIELD")
 if context["protocol_version"]!="2.2.0":raise ValueError("RULE_PROTOCOL_VERSION_UNSUPPORTED")
 if len(context["nonce"])<16:raise ValueError("RULE_PROTOCOL_NONCE_TOO_SHORT")
 if len(context["p_id_certificate_digest"])!=64 or any(x not in "0123456789abcdef" for x in context["p_id_certificate_digest"]):
  raise ValueError("RULE_PROTOCOL_P_ID_CERTIFICATE_DIGEST_INVALID")
 if require_rule_resolution:
  resolver=context.get("rule_resolver")
  if resolver is None or not callable(getattr(resolver,"resolve",None)):
   raise ValueError("RULE_PROTOCOL_TRUSTED_RULE_RESOLVER_REQUIRED")
  rule_scope=context.get("rule_scope_context")
  if not isinstance(rule_scope,Mapping) or not rule_scope or any(
      not isinstance(k,str) or not k.strip() or not isinstance(v,str) or not v.strip()
      for k,v in rule_scope.items()):
   raise ValueError("RULE_PROTOCOL_RULE_SCOPE_CONTEXT_INVALID")
 else:
  if not isinstance(context.get("rule_refs"),(tuple,list)) or not context["rule_refs"]:
   raise ValueError("RULE_PROTOCOL_RULE_REFS_INVALID")
 if "rule_snapshot_hash" in context:
  supplied=context["rule_snapshot_hash"]
  if not isinstance(supplied,str) or len(supplied)!=64 or any(x not in "0123456789abcdef" for x in supplied):
   raise ValueError("RULE_PROTOCOL_RULE_SNAPSHOT_HASH_INVALID")
 if "rule_refs" in context and (not isinstance(context["rule_refs"],(tuple,list))
     or any(not isinstance(x,str) or not x for x in context["rule_refs"])):
  raise ValueError("RULE_PROTOCOL_RULE_REFS_INVALID")
 maps=("evidence_policy","permission_policy","risk_policy","retry_policy","conflict_policy","fallback_policy",
  "output_contract","audit_policy","actor_context","capability_request")
 if any(not isinstance(context.get(k),Mapping) for k in maps):raise ValueError("RULE_PROTOCOL_POLICY_OBJECT_INVALID")
 if _contains_sensitive_capability_material(context["capability_request"]):
  raise ValueError("RULE_PROTOCOL_MUST_REQUEST_NOT_CARRY_CAPABILITY")
 try:
  issued=datetime.fromisoformat(context["issued_at"].replace("Z","+00:00"));expires=datetime.fromisoformat(context["expires_at"].replace("Z","+00:00"))
  if issued.tzinfo is None or expires.tzinfo is None or expires<=issued:raise ValueError
 except (ValueError,TypeError,AttributeError):raise ValueError("RULE_PROTOCOL_TIME_WINDOW_INVALID")

def _typed_postcondition_output_bindings(sir:SIRModule)->dict[str,tuple[str,...]]:
 nodes=tuple(n for n in sir.think_graph.nodes if getattr(n,"postcondition_contract_required",False))
 if not nodes:return {}
 try:
  return {
   "typed_readback_contract_refs":tuple(sorted(n.readback_contract.contract_ref for n in nodes)),
   "typed_postcondition_witness_digests":tuple(sorted(
    witness.witness_digest for n in nodes for witness in n.postcondition_witnesses)),
   "result_contract_refs":tuple(sorted(n.target_contract.result_contract_ref for n in nodes)),
  }
 except (TypeError,AttributeError):
  return {}


def compile_rule_protocol_request(sir:SIRModule,context:Mapping[str,Any])->RuleProtocolRequest:
 external_refs=context.get("external_rule_refs",()) if isinstance(context,Mapping) else ()
 validation=validate_sir(sir,external_rule_refs=external_refs)
 if not validation.valid:raise ValueError("SIR_INVALID:"+",".join(validation.issues))
 required={"protocol_id","protocol_version","request_id","task_id","rule_scope_context","p_id_certificate_ref","p_id_certificate_digest",
  "operation_type","task_goal","evidence_policy","permission_policy","risk_policy","retry_policy","conflict_policy",
  "fallback_policy","output_contract","audit_policy","actor_context","capability_request","nonce","issued_at","expires_at","idempotency_key",
  "p_id_trust_receipt","p_id_trust_verifier","evidence_snapshot_digest"}
 if not isinstance(context,Mapping):raise ValueError("RULE_PROTOCOL_CONTEXT_MUST_BE_OBJECT")
 missing=required-set(context)
 if missing:raise ValueError("RULE_PROTOCOL_CONTEXT_MISSING:"+",".join(sorted(missing)))
 try:_validate_protocol_context(context)
 except ValueError:
  raise
 except (TypeError,KeyError,AttributeError,IndexError,OverflowError,RecursionError):
  raise ValueError("RULE_PROTOCOL_CONTEXT_MALFORMED") from None
 resolution_time=context.get("now") or datetime.now(timezone.utc)
 if not isinstance(resolution_time,datetime) or resolution_time.tzinfo is None:
  raise ValueError("RULE_PROTOCOL_RULE_RESOLUTION_TIME_INVALID")
 receipt=context.get("p_id_trust_receipt");trust_verifier=context.get("p_id_trust_verifier")
 evidence_digest=context.get("evidence_snapshot_digest")
 if (not isinstance(receipt,PSTrustReceipt) or not callable(getattr(trust_verifier,"verify",None))
     or receipt.certificate_ref!=context["p_id_certificate_ref"]
     or receipt.certificate_digest!=context["p_id_certificate_digest"]
     or not isinstance(evidence_digest,str) or len(evidence_digest)!=64
     or any(x not in "0123456789abcdef" for x in evidence_digest)):
  raise ValueError("RULE_PROTOCOL_P_ID_TRUST_CONTEXT_INVALID")
 if not trust_verifier.verify(receipt,target_structure_ref=sir.target_structure_ref,
     identity_contract_ref=sir.identity_contract_ref,scope_id=sir.scope_id,
     semantic_version=sir.semantic_version,evidence_snapshot_ref=sir.evidence_snapshot_ref,
     evidence_snapshot_digest=evidence_digest,now=resolution_time):
  raise ValueError("RULE_PROTOCOL_P_ID_TRUST_RECEIPT_INVALID")
 try:
  rule_resolution=context["rule_resolver"].resolve(context["rule_scope_context"],now=resolution_time)
 except Exception:
  raise ValueError("RULE_PROTOCOL_RULE_RESOLUTION_FAILED") from None
 if (getattr(rule_resolution,"status",None) is not RuleResolutionStatus.ACCEPTED
     or getattr(rule_resolution,"snapshot",None) is None):
  raise ValueError("RULE_PROTOCOL_RULE_RESOLUTION_NOT_ACCEPTED")
 snapshot=rule_resolution.snapshot
 selected_rule_refs=tuple(rule_resolution.selected_rule_ids)
 if not selected_rule_refs:
  raise ValueError("RULE_PROTOCOL_RULE_SNAPSHOT_SELECTED_SET_EMPTY")
 if snapshot.selected_rule_ids!=selected_rule_refs:
  raise ValueError("RULE_PROTOCOL_RULE_SNAPSHOT_SELECTED_SET_MISMATCH")
 if snapshot.scope_context!=tuple(sorted((str(k),str(v)) for k,v in context["rule_scope_context"].items())):
  raise ValueError("RULE_PROTOCOL_RULE_SNAPSHOT_SCOPE_MISMATCH")
 if not validate_rule_snapshot(snapshot):
  raise ValueError("RULE_PROTOCOL_RULE_SNAPSHOT_DIGEST_INVALID")
 rule_snapshot_hash=snapshot.snapshot_digest
 if context.get("rule_snapshot_hash") and context["rule_snapshot_hash"]!=rule_snapshot_hash:
  raise ValueError("RULE_PROTOCOL_RULE_SNAPSHOT_HASH_MISMATCH")
 if "rule_refs" in context and tuple(sorted(context["rule_refs"]))!=tuple(sorted(selected_rule_refs)):
  raise ValueError("RULE_PROTOCOL_RULE_REFS_MISMATCH")
 target=next(x for x in sir.structures if x.ref.structure_id==sir.target_structure_ref and x.ref.version==sir.target_structure_version)
 output_contract=dict(context["output_contract"])
 for key,expected_refs in _typed_postcondition_output_bindings(sir).items():
  supplied=output_contract.get(key)
  if supplied is not None and tuple(supplied)!=expected_refs:
   raise ValueError("RULE_PROTOCOL_TYPED_POSTCONDITION_OUTPUT_BINDING_MISMATCH:"+key)
  output_contract[key]=expected_refs
 ordered=validate_think_graph(sir.think_graph)
 all_constraints=tuple(c.constraint_id for c in sir.constraints)
 core=tuple(c.constraint_id for c in sir.constraints if c.kind is ConstraintKind.P_ID)
 task=tuple(c.constraint_id for c in sir.constraints if c.kind is ConstraintKind.P_TASK)
 execution=tuple(c.constraint_id for c in sir.constraints if c.kind is ConstraintKind.P_EXEC)
 identities=tuple(sorted({n.identity_policy.value for n in sir.think_graph.nodes}))
 pre=tuple(sorted({x for n in sir.think_graph.nodes for x in n.operation.precondition_ids}))
 post=tuple(sorted({x for n in sir.think_graph.nodes for x in n.operation.postcondition_ids}))
 request=RuleProtocolRequest(context["protocol_id"],context["protocol_version"],context["request_id"],context["task_id"],
  selected_rule_refs,rule_snapshot_hash,sir.target_structure_ref,sir.target_structure_version,
  sir.identity_contract_ref,context["p_id_certificate_ref"],context["p_id_certificate_digest"],
  receipt.receipt_id,digest(asdict(receipt)),sir.sir_id,validation.sir_hash,context["operation_type"],
  context["task_goal"],sir.scope_id,sir.semantic_version,execution,sir.target_structure_ref,(target.ref.structure_type,),core,task,
  all_constraints,identities,pre,post,context["evidence_policy"],sir.evidence_snapshot_ref,ordered,
  context["permission_policy"],context["risk_policy"],context["retry_policy"],context["conflict_policy"],
  context["fallback_policy"],output_contract,context["audit_policy"],context["actor_context"],
  context["capability_request"],context["nonce"],context["issued_at"],context["expires_at"],context["idempotency_key"],
  tuple(external_refs))
 issues=validate_rule_protocol_request(request)
 if issues:raise ValueError("RULE_PROTOCOL_REQUEST_INVALID:"+",".join(issues))
 return request


def validate_protocol_p_id_trust_binding(sir:Any,protocol:RuleProtocolRequest,receipt:PSTrustReceipt,
                                           verifier:PSTrustVerifier,*,evidence_snapshot_digest:str,
                                           now:datetime)->tuple[str,...]:
 """Revalidate P(S) attestation and all four protocol bindings at the trust boundary."""
 issues=[]
 if not isinstance(protocol,RuleProtocolRequest):
  return ("PROTOCOL_REQUEST_TYPE_INVALID",)
 if not isinstance(receipt,PSTrustReceipt) or not callable(getattr(verifier,"verify",None)):
  return ("PROTOCOL_P_ID_TRUST_VERIFIER_REQUIRED",)
 if protocol.p_id_certificate_ref!=receipt.certificate_ref:
  issues.append("PROTOCOL_P_ID_CERTIFICATE_REFERENCE_MISMATCH")
 if protocol.p_id_certificate_digest!=receipt.certificate_digest:
  issues.append("PROTOCOL_P_ID_CERTIFICATE_DIGEST_MISMATCH")
 if protocol.p_id_trust_receipt_ref!=receipt.receipt_id:
  issues.append("PROTOCOL_P_ID_TRUST_RECEIPT_REFERENCE_MISMATCH")
 if protocol.p_id_trust_receipt_digest!=digest(asdict(receipt)):
  issues.append("PROTOCOL_P_ID_TRUST_RECEIPT_DIGEST_MISMATCH")
 # The protocol's SIR evidence snapshot and the P_id receipt's
 # identity-scope evidence snapshot are separate, independently bound objects.
 if not verifier.verify(receipt,target_structure_ref=sir.target_structure_ref,
     identity_contract_ref=sir.identity_contract_ref,scope_id=sir.scope_id,
     semantic_version=receipt.semantic_version,evidence_snapshot_ref=receipt.evidence_snapshot_ref,
     evidence_snapshot_digest=receipt.evidence_snapshot_digest,now=now):
  issues.append("PROTOCOL_P_ID_TRUST_RECEIPT_INVALID")
 return tuple(sorted(set(issues)))

def validate_protocol_sir_alignment(sir:SIRModule,protocol:RuleProtocolRequest)->tuple[str,...]:
 if not isinstance(protocol,RuleProtocolRequest):return ("PROTOCOL_REQUEST_TYPE_INVALID",)
 request_issues=validate_rule_protocol_request(protocol)
 if request_issues:return tuple(sorted(set(request_issues+("PROTOCOL_REQUEST_INVALID",))))
 issues=[];v=validate_sir(sir)
 if not v.valid:issues.append("SIR_INVALID")
 if protocol.sir_ref!=sir.sir_id or protocol.sir_hash!=v.sir_hash:issues.append("PROTOCOL_SIR_HASH_MISMATCH")
 if protocol.semantic_scope!=sir.scope_id:issues.append("PROTOCOL_SIR_SCOPE_MISMATCH")
 if protocol.semantic_version!=sir.semantic_version:issues.append("PROTOCOL_SIR_SEMANTIC_VERSION_MISMATCH")
 if protocol.target_structure_ref!=sir.target_structure_ref or protocol.structure_version!=sir.target_structure_version:issues.append("PROTOCOL_SIR_TARGET_MISMATCH")
 if protocol.identity_contract_ref!=sir.identity_contract_ref:issues.append("PROTOCOL_SIR_IDENTITY_MISMATCH")
 if protocol.evidence_snapshot_ref!=sir.evidence_snapshot_ref:issues.append("PROTOCOL_SIR_EVIDENCE_MISMATCH")
 if set(protocol.preconditions)!={x for n in sir.think_graph.nodes for x in n.operation.precondition_ids}:issues.append("PROTOCOL_SIR_PRECONDITION_MISMATCH")
 if set(protocol.postconditions)!={x for n in sir.think_graph.nodes for x in n.operation.postcondition_ids}:issues.append("PROTOCOL_SIR_POSTCONDITION_MISMATCH")
 if set(protocol.execution_scope)!={c.constraint_id for c in sir.constraints if c.kind is ConstraintKind.P_EXEC}:issues.append("PROTOCOL_SIR_EXECUTION_SCOPE_MISMATCH")
 if set(protocol.core_constraints)!={c.constraint_id for c in sir.constraints if c.kind is ConstraintKind.P_ID}:issues.append("PROTOCOL_SIR_CORE_CONSTRAINT_MISMATCH")
 if set(protocol.task_constraints)!={c.constraint_id for c in sir.constraints if c.kind is ConstraintKind.P_TASK}:issues.append("PROTOCOL_SIR_TASK_CONSTRAINT_MISMATCH")
 if set(protocol.identity_policies)!={n.identity_policy.value for n in sir.think_graph.nodes}:issues.append("PROTOCOL_SIR_IDENTITY_POLICY_MISMATCH")
 if set(protocol.formal_constraints)!={c.constraint_id for c in sir.constraints}:issues.append("PROTOCOL_SIR_FORMAL_CONSTRAINT_MISMATCH")
 if protocol.process_steps!=validate_think_graph(sir.think_graph):issues.append("PROTOCOL_SIR_PROCESS_STEPS_MISMATCH")
 expected_output_bindings=_typed_postcondition_output_bindings(sir)
 for key in ("typed_readback_contract_refs","typed_postcondition_witness_digests","result_contract_refs"):
  if key in expected_output_bindings:
   if tuple(protocol.output_contract.get(key,()))!=expected_output_bindings[key]:
    issues.append("PROTOCOL_SIR_TYPED_POSTCONDITION_BINDING_MISMATCH:"+key)
  elif key in protocol.output_contract:
   issues.append("PROTOCOL_SIR_UNEXPECTED_TYPED_POSTCONDITION_BINDING:"+key)
 target=next((x for x in sir.structures if x.ref.structure_id==sir.target_structure_ref and x.ref.version==sir.target_structure_version),None)
 if target is None or protocol.required_schema!=(target.ref.structure_type,):issues.append("PROTOCOL_SIR_REQUIRED_SCHEMA_MISMATCH")
 return tuple(sorted(set(issues)))
