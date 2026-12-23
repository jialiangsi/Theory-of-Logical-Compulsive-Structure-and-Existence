"""Fail-closed structural operation validator for the NGM reference kernel."""
from __future__ import annotations
from dataclasses import dataclass
from .operation_postconditions import validate_nmind_postconditions
from .model import CheckStatus,Event,EventStatus,FourValue,IdentityChangePolicy,Nmind,OperationContract,ProtocolMode,SideEffectClass,StructureDynamics,TemporalBinding,ThinkGraph,Verdict
@dataclass(frozen=True)
class OperationValidation:
 verdict:Verdict;failed_obligations:tuple[str,...];unresolved_obligations:tuple[str,...]
 conflict_obligations:tuple[str,...];output_structure_ids:tuple[str,...];scope_id:str;semantic_version:str
 @property
 def accepted(self):return self.verdict is Verdict.ACCEPT_CANDIDATE
def _identity_correspondence(nmind:Nmind)->CheckStatus:
 src={x.ref.structure_id for x in nmind.inputs};outs=nmind.candidate_outputs;out_ids={x.ref.structure_id for x in outs};p=nmind.identity_policy
 if not outs or len(out_ids)!=len(outs) or not isinstance(p,IdentityChangePolicy) or p not in nmind.operation.allowed_identity_policies:return CheckStatus.FAIL
 if p in {IdentityChangePolicy.PRESERVE,IdentityChangePolicy.TRANSFORM_CONTINUOUS}:
  if len(src)!=1 or len(outs)!=1:return CheckStatus.FAIL
  return CheckStatus.PASS if outs[0].ref.structure_id in src and outs[0].ref.identity_contract_ref==nmind.inputs[0].ref.identity_contract_ref else CheckStatus.FAIL
 if p is IdentityChangePolicy.CREATE_NEW:return CheckStatus.PASS if len(outs)==1 and not(out_ids&src) and src.issubset(set(outs[0].lineage)) else CheckStatus.FAIL
 if p is IdentityChangePolicy.SPLIT:
  if len(src)!=1 or len(outs)<2:return CheckStatus.FAIL
  source=next(iter(src));return CheckStatus.PASS if all(x.ref.structure_id not in src and source in x.lineage for x in outs) else CheckStatus.FAIL
 if p is IdentityChangePolicy.MERGE:return CheckStatus.PASS if len(src)>=2 and len(outs)==1 and outs[0].ref.structure_id not in src and src.issubset(set(outs[0].lineage)) else CheckStatus.FAIL
 return CheckStatus.FAIL
def _validate_nmind(nmind:Nmind)->OperationValidation:
 failed=[];unknown=[];conflicts=[]
 if not isinstance(nmind.identity_policy,IdentityChangePolicy):failed.append("identity_policy_type_valid")
 if not isinstance(nmind.evidence_value,FourValue):failed.append("evidence_value_type_valid")
 def record(k,v):
  if not isinstance(v,CheckStatus):failed.append(k+".invalid_status")
  elif v is CheckStatus.FAIL:failed.append(k)
  elif v is CheckStatus.UNKNOWN:unknown.append(k)
  elif v is CheckStatus.CONFLICT:conflicts.append(k)
 op=nmind.operation;inputs=nmind.inputs;outs=nmind.candidate_outputs
 if not inputs:failed.append("input_structures_nonempty")
 if any(x.ref.scope_id!=op.scope_id for x in inputs):failed.append("input_scope_matches_operation")
 if not outs:failed.append("candidate_outputs_nonempty")
 if any(x.ref.scope_id!=op.scope_id for x in outs):failed.append("output_scope_matches_operation")
 if tuple(x.ref.structure_type for x in inputs)!=op.input_types:failed.append("operation_input_types_match")
 if any(x.ref.structure_type!=op.output_type for x in outs):failed.append("operation_output_type_matches")
 all_s=(*inputs,*outs)
 if any(x.ref.version<1 for x in all_s):failed.append("structure_versions_positive")
 if any(not isinstance(x.ref.static_dynamic,StructureDynamics) for x in all_s):failed.append("structure_dynamics_axis_valid")
 if any(not isinstance(x.ref.temporal_type,TemporalBinding) for x in all_s):failed.append("structure_temporal_binding_axis_valid")
 if any(not all(isinstance(v,str) and v.strip() for v in (x.ref.structure_id,x.ref.structure_type,x.ref.scope_id,x.ref.identity_contract_ref)) for x in all_s):failed.append("structure_references_complete")
 if any(not x.information.boundary for x in all_s):failed.append("structural_information_boundary_required")
 if not all((op.operation_id,op.semantic_version,op.domain_rule_ref,op.effect_ref,op.error_model_ref)):failed.append("operation_semantics_versioned")
 if any(not isinstance(x,IdentityChangePolicy) for x in op.allowed_identity_policies):failed.append("operation_identity_policy_set_valid")
 law=op.law_profile;foot=op.footprint
 if not isinstance(foot.side_effect_class,SideEffectClass):failed.append("operation_side_effect_class_valid")
 if any(type(x)is not bool for x in (law.commutative,law.associative,law.idempotent,law.invertible,law.monotone,law.parallel_safe,law.deterministic)):failed.append("operation_law_flags_boolean")
 if any(not isinstance(x,str) or not x.strip() for x in (*foot.read_set,*foot.write_set)):failed.append("operation_footprint_well_formed")
 if any(not isinstance(x,str) or not x.strip() for x in law.proof_refs):failed.append("operation_law_proof_refs_well_formed")
 if any((law.commutative,law.associative,law.idempotent,law.invertible,law.monotone,law.parallel_safe,law.deterministic)) and not law.proof_refs:failed.append("operation_law_claims_require_proof_refs")
 if law.parallel_safe and not law.deterministic:failed.append("parallel_safe_requires_determinism")
 if law.parallel_safe and not op.resource_cost_ref:failed.append("parallel_safe_requires_resource_cost_model")
 if foot.side_effect_class is SideEffectClass.IDEMPOTENT and (not law.idempotent or not foot.idempotency_scope or not foot.idempotency_key_ref):failed.append("idempotent_side_effect_requires_idempotency_contract")
 if foot.side_effect_class is SideEffectClass.COMPENSATABLE and not foot.compensation_ref:failed.append("compensatable_side_effect_requires_compensation")
 if foot.side_effect_class is SideEffectClass.NON_COMPENSATABLE and law.parallel_safe:failed.append("noncompensatable_operation_cannot_claim_parallel_safe")
 target=nmind.target_contract
 if not all((target.target_ref,target.intent_ref,target.method_path_ref,target.completion_contract_ref,target.scope_id)) or not target.required_conditions:failed.append("target_structure_contract_complete")
 if target.scope_id!=op.scope_id:failed.append("target_contract_scope_matches")
 if any(not isinstance(x,str) or not x.strip() for x in target.required_conditions):failed.append("target_conditions_well_formed")
 c=nmind.constraints
 if not c.identity_constraint_refs:failed.append("P_id_refs_required")
 if not c.task_constraint_refs:failed.append("P_task_refs_required")
 if c.execution_applicable and not c.execution_constraint_refs:failed.append("P_exec_refs_required_when_applicable")
 if not c.execution_applicable and c.execution_constraint_refs:failed.append("P_exec_not_applicable_but_refs_present")
 record("P_id",c.identity_status);record("P_task",c.task_status);record("P_exec",c.execution_status)
 for rel in nmind.relations:
  if not all((rel.relation_id,rel.relation_type,rel.scope_id)) or not rel.source_structure_refs or not rel.target_structure_refs:failed.append("relation_contract_well_formed")
  if rel.scope_id!=op.scope_id:failed.append("relation_scope_matches_operation")
  record("relation."+rel.relation_id,rel.validity)
 for k,v in nmind.meta_logic.as_mapping().items():record("meta_logic."+k,v)
 meta=nmind.meta_logic
 if not isinstance(meta.protocol_mode,ProtocolMode):
  failed.append("meta_logic.protocol_mode_invalid")
 else:
  if type(meta.protocol_switch_anchored) is not bool or type(meta.target_identity_only) is not bool or type(meta.requires_complement_exhaustiveness) is not bool:
   failed.append("meta_logic.protocol_switch_flags_invalid")
  if not isinstance(meta.protocol_switch_scope_ref,str) or not isinstance(meta.special_branch_ref,str):
   failed.append("meta_logic.protocol_switch_references_invalid")
  m3_identity=meta.m3_identity_check
  if m3_identity is CheckStatus.UNKNOWN and meta.m3_excluded_middle is not CheckStatus.UNKNOWN:
   m3_identity=meta.m3_excluded_middle
  elif (meta.m3_identity_check is not CheckStatus.UNKNOWN and meta.m3_excluded_middle is not CheckStatus.UNKNOWN
        and meta.m3_identity_check is not meta.m3_excluded_middle):
   failed.append("meta_logic.m3_legacy_alias_mismatch")
  record("meta_logic.M1_identity",meta.m1_identity)
  record("meta_logic.M2_noncontradiction",meta.m2_noncontradiction)
  record("meta_logic.M3_identity_check",m3_identity)
  if not isinstance(meta.m3_complement_exhaustiveness,CheckStatus):
   failed.append("meta_logic.M3_complement_exhaustiveness.invalid_status")
  if meta.protocol_mode is ProtocolMode.CLASSICAL_BIVALENT:
   if meta.target_identity_only or not meta.requires_complement_exhaustiveness:
    failed.append("meta_logic.classical_mode_requires_complement_exhaustiveness")
   if meta.protocol_switch_anchored or meta.protocol_switch_scope_ref or meta.special_branch_ref:
    failed.append("meta_logic.classical_mode_forbids_special_branch_switch")
   record("meta_logic.M3_complement_exhaustiveness",meta.m3_complement_exhaustiveness)
  elif meta.protocol_mode is ProtocolMode.NON_JUDGMENTAL_SINGLE_STRUCTURE:
   if not meta.protocol_switch_anchored or meta.protocol_switch_scope_ref!=op.scope_id:
    failed.append("meta_logic.non_judgmental_switch_must_be_anchored_to_operation_scope")
   if not meta.target_identity_only or meta.requires_complement_exhaustiveness or not meta.special_branch_ref.strip():
    failed.append("meta_logic.non_judgmental_branch_contract_invalid")
   if meta.m3_complement_exhaustiveness in {CheckStatus.FAIL,CheckStatus.CONFLICT}:
    record("meta_logic.M3_complement_exhaustiveness",meta.m3_complement_exhaustiveness)
  else:
   failed.append("meta_logic.protocol_mode_not_implemented")
 record("domain_rule.applicable_and_satisfied",nmind.domain_rule_status);record("relations.established",nmind.relation_status)
 record("operation.preconditions",nmind.precondition_status);record("operation.postconditions",nmind.postcondition_status)
 failed.extend(validate_nmind_postconditions(nmind))
 record("identity.correspondence_policy",_identity_correspondence(nmind))
 if isinstance(nmind.evidence_value,FourValue):
  if nmind.evidence_value is FourValue.FALSE:failed.append("evidence.supports_required_claims")
  elif nmind.evidence_value is FourValue.UNKNOWN:unknown.append("evidence.supports_required_claims")
  elif nmind.evidence_value is FourValue.CONFLICT:conflicts.append("evidence.supports_required_claims")
 verdict=Verdict.CONFLICT if conflicts else Verdict.REJECTED if failed else Verdict.UNRESOLVED if unknown else Verdict.ACCEPT_CANDIDATE
 return OperationValidation(verdict,tuple(sorted(set(failed))),tuple(sorted(set(unknown))),tuple(sorted(set(conflicts))),
  tuple(x.ref.structure_id for x in outs),op.scope_id,op.semantic_version)
def validate_nmind(nmind:Nmind)->OperationValidation:
 try:
  return _validate_nmind(nmind)
 except (TypeError,ValueError,KeyError,AttributeError,IndexError,OverflowError):
  op=getattr(nmind,"operation",None)
  return OperationValidation(Verdict.REJECTED,("NMIND_MALFORMED_INPUT",),(),(),(),
   getattr(op,"scope_id",""),getattr(op,"semantic_version",""))


def _validate_think_graph(graph:ThinkGraph)->tuple[str,...]:
 if not isinstance(graph,ThinkGraph):raise ValueError("THINK_GRAPH_TYPE_INVALID")
 if not isinstance(graph.graph_id,str) or not graph.graph_id.strip():raise ValueError("THINK_GRAPH_INVALID_NODE_IDENTITIES")
 if not isinstance(graph.nodes,tuple) or not graph.nodes or any(not isinstance(n,Nmind) for n in graph.nodes):
  raise ValueError("THINK_GRAPH_NODES_INVALID")
 if any(not isinstance(n.operation,OperationContract) for n in graph.nodes):
  raise ValueError("THINK_GRAPH_OPERATION_CONTRACT_INVALID")
 if any(not isinstance(n.operation.scope_id,str) or not n.operation.scope_id.strip() for n in graph.nodes):
  raise ValueError("THINK_GRAPH_SCOPE_INVALID")
 if not isinstance(graph.edges,tuple) or any(not isinstance(edge,tuple) or len(edge)!=2
     or any(not isinstance(x,str) or not x.strip() for x in edge) for edge in graph.edges):
  raise ValueError("THINK_GRAPH_EDGES_INVALID")
 if not isinstance(graph.merge_policy_refs,tuple) or any(not isinstance(x,str) or not x.strip()
     for x in graph.merge_policy_refs) or len(set(graph.merge_policy_refs))!=len(graph.merge_policy_refs):
  raise ValueError("THINK_GRAPH_MERGE_POLICY_REFS_INVALID")
 if type(graph.iteration_limit) is not int or graph.iteration_limit<0:
  raise ValueError("THINK_GRAPH_ITERATION_LIMIT_INVALID")
 if not isinstance(graph.resource_budget_ref,str) or not graph.resource_budget_ref.strip() or not isinstance(
     graph.termination_condition_ref,str) or not graph.termination_condition_ref.strip():
  raise ValueError("THINK_GRAPH_RESOURCE_AND_TERMINATION_CONTRACT_REQUIRED")
 ids=[n.nmind_id for n in graph.nodes]
 if not ids or len(ids)!=len(set(ids)) or any(not isinstance(x,str) or not x.strip() for x in ids):raise ValueError("THINK_GRAPH_INVALID_NODE_IDENTITIES")
 if len({n.operation.scope_id for n in graph.nodes})!=1:raise ValueError("THINK_GRAPH_SCOPE_MISMATCH")
 known=set(ids);out={x:set() for x in ids};degree={x:0 for x in ids};seen=set()
 for a,b in graph.edges:
  if a not in known or b not in known or a==b:raise ValueError("THINK_GRAPH_DANGLING_OR_SELF_EDGE")
  if (a,b) in seen:raise ValueError("THINK_GRAPH_DUPLICATE_EDGE")
  seen.add((a,b));out[a].add(b);degree[b]+=1
 ready=sorted(x for x in ids if degree[x]==0);order=[]
 while ready:
  cur=ready.pop(0);order.append(cur)
  for nxt in sorted(out[cur]):
   degree[nxt]-=1
   if degree[nxt]==0:ready.append(nxt);ready.sort()
 if len(order)!=len(ids):raise ValueError("THINK_GRAPH_CYCLE")
 return tuple(order)
_ALLOWED_EVENT_TRANSITIONS={
 EventStatus.CREATED:{EventStatus.INITIALIZED,EventStatus.CANCELLED},
 EventStatus.INITIALIZED:{EventStatus.REASONING,EventStatus.BLOCKED,EventStatus.CANCELLED},
 EventStatus.REASONING:{EventStatus.PLANNED,EventStatus.SUSPENDED,EventStatus.BLOCKED,EventStatus.REQUIRES_REPLAN,EventStatus.FAILED},
 EventStatus.PLANNED:{EventStatus.EXECUTING,EventStatus.SUSPENDED,EventStatus.CANCELLED,EventStatus.REQUIRES_REPLAN},
 EventStatus.EXECUTING:{EventStatus.VERIFYING,EventStatus.OUTCOME_UNKNOWN,EventStatus.FAILED,EventStatus.SUSPENDED},
 EventStatus.VERIFYING:{EventStatus.COMPLETED,EventStatus.REQUIRES_REPLAN,EventStatus.BLOCKED,EventStatus.FAILED,EventStatus.OUTCOME_UNKNOWN},
 EventStatus.OUTCOME_UNKNOWN:{EventStatus.VERIFYING,EventStatus.REQUIRES_REPLAN,EventStatus.BLOCKED},
 EventStatus.SUSPENDED:{EventStatus.REASONING,EventStatus.PLANNED,EventStatus.CANCELLED,EventStatus.BLOCKED},
 EventStatus.BLOCKED:{EventStatus.REASONING,EventStatus.PLANNED,EventStatus.CANCELLED},
 EventStatus.REQUIRES_REPLAN:{EventStatus.REASONING,EventStatus.CANCELLED},EventStatus.FAILED:{EventStatus.REQUIRES_REPLAN},
 EventStatus.COMPLETED:set(),EventStatus.CANCELLED:set(),
}
def transition_event(event:Event,next_status:EventStatus)->Event:
 if not isinstance(event.status,EventStatus) or not isinstance(next_status,EventStatus) or event.version<1:raise ValueError("EVENT_STATE_INVALID")
 if next_status not in _ALLOWED_EVENT_TRANSITIONS[event.status]:raise ValueError(f"EVENT_TRANSITION_NOT_ALLOWED:{event.status.value}->{next_status.value}")
 return Event(event.event_id,event.goal_ref,event.target_structure_ref,next_status,event.think_graph_ref,event.evidence_refs,event.result_ref,event.version+1)

def validate_think_graph(graph:ThinkGraph)->tuple[str,...]:
 try:
  return _validate_think_graph(graph)
 except (TypeError,AttributeError,KeyError,IndexError,OverflowError):
  raise ValueError("THINK_GRAPH_MALFORMED") from None


