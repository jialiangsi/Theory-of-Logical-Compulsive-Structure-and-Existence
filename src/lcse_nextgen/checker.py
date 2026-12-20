"""Second-path structural operation checker.

This checker does not call validate_nmind or reuse its helper logic. It is
implementation-diverse within one repository, not a third-party audit.
"""
from __future__ import annotations
from .kernel import OperationValidation
from .model import CheckStatus,FourValue,IdentityChangePolicy,Nmind,Verdict

class IndependentStructuralChecker:
 def verify(self,node:Nmind)->OperationValidation:
  errors=set();unknown=set();conflicts=set()
  def add(label,value):
   if not isinstance(value,CheckStatus):errors.add(label+".invalid_status")
   elif value is CheckStatus.FAIL:errors.add(label)
   elif value is CheckStatus.UNKNOWN:unknown.add(label)
   elif value is CheckStatus.CONFLICT:conflicts.add(label)
  op=node.operation;inputs=node.inputs;outputs=node.candidate_outputs
  if not isinstance(node.identity_policy,IdentityChangePolicy):errors.add("identity_policy_type_valid")
  if not isinstance(node.evidence_value,FourValue):errors.add("evidence_value_type_valid")
  if len(inputs)==0:errors.add("input_structures_nonempty")
  if len(outputs)==0:errors.add("candidate_outputs_nonempty")
  if any(x.ref.scope_id!=op.scope_id for x in inputs):errors.add("input_scope_matches_operation")
  if any(x.ref.scope_id!=op.scope_id for x in outputs):errors.add("output_scope_matches_operation")
  if tuple(x.ref.structure_type for x in inputs)!=op.input_types:errors.add("operation_input_types_match")
  if any(x.ref.structure_type!=op.output_type for x in outputs):errors.add("operation_output_type_matches")
  all_records=inputs+outputs
  if any(x.ref.version<1 for x in all_records):errors.add("structure_versions_positive")
  if any(not all(isinstance(v,str) and v.strip() for v in (x.ref.structure_id,x.ref.structure_type,x.ref.scope_id,x.ref.identity_contract_ref)) for x in all_records):
   errors.add("structure_references_complete")
  if any(not x.information.boundary for x in all_records):errors.add("structural_information_boundary_required")
  if not all((op.operation_id,op.semantic_version,op.domain_rule_ref,op.effect_ref,op.error_model_ref)):errors.add("operation_semantics_versioned")
  goal=node.target_contract
  if not all((goal.target_ref,goal.intent_ref,goal.method_path_ref,goal.completion_contract_ref,goal.scope_id)) or not goal.required_conditions:
   errors.add("target_structure_contract_complete")
  if goal.scope_id!=op.scope_id:errors.add("target_contract_scope_matches")
  if any(not isinstance(x,str) or not x.strip() for x in goal.required_conditions):errors.add("target_conditions_well_formed")
  c=node.constraints
  if not c.identity_constraint_refs:errors.add("P_id_refs_required")
  if not c.task_constraint_refs:errors.add("P_task_refs_required")
  if c.execution_applicable and not c.execution_constraint_refs:errors.add("P_exec_refs_required_when_applicable")
  if not c.execution_applicable and c.execution_constraint_refs:errors.add("P_exec_not_applicable_but_refs_present")
  add("P_id",c.identity_status);add("P_task",c.task_status);add("P_exec",c.execution_status)
  for rel in node.relations:
   if not all((rel.relation_id,rel.relation_type,rel.scope_id)) or not rel.source_structure_refs or not rel.target_structure_refs:errors.add("relation_contract_well_formed")
   if rel.scope_id!=op.scope_id:errors.add("relation_scope_matches_operation")
   add("relation."+rel.relation_id,rel.validity)
  for key,value in node.meta_logic.as_mapping().items():add("meta_logic."+key,value)
  add("domain_rule.applicable_and_satisfied",node.domain_rule_status)
  add("relations.established",node.relation_status)
  add("operation.preconditions",node.precondition_status)
  add("operation.postconditions",node.postcondition_status)
  src={x.ref.structure_id for x in inputs};out_ids=[x.ref.structure_id for x in outputs];policy=node.identity_policy
  identity_ok=False
  if isinstance(policy,IdentityChangePolicy) and policy in op.allowed_identity_policies and outputs and len(out_ids)==len(set(out_ids)):
   if policy in (IdentityChangePolicy.PRESERVE,IdentityChangePolicy.TRANSFORM_CONTINUOUS):
    identity_ok=(len(src)==1 and len(outputs)==1 and out_ids[0] in src and outputs[0].ref.identity_contract_ref==inputs[0].ref.identity_contract_ref)
   elif policy is IdentityChangePolicy.CREATE_NEW:
    identity_ok=(len(outputs)==1 and not(set(out_ids)&src) and src.issubset(set(outputs[0].lineage)))
   elif policy is IdentityChangePolicy.SPLIT:
    identity_ok=(len(src)==1 and len(outputs)>=2 and all(x.ref.structure_id not in src and next(iter(src)) in x.lineage for x in outputs))
   elif policy is IdentityChangePolicy.MERGE:
    identity_ok=(len(src)>=2 and len(outputs)==1 and outputs[0].ref.structure_id not in src and src.issubset(set(outputs[0].lineage)))
  if not identity_ok:errors.add("identity.correspondence_policy")
  if isinstance(node.evidence_value,FourValue):
   if node.evidence_value is FourValue.FALSE:errors.add("evidence.supports_required_claims")
   elif node.evidence_value is FourValue.UNKNOWN:unknown.add("evidence.supports_required_claims")
   elif node.evidence_value is FourValue.CONFLICT:conflicts.add("evidence.supports_required_claims")
  if conflicts:verdict=Verdict.CONFLICT
  elif errors:verdict=Verdict.REJECTED
  elif unknown:verdict=Verdict.UNRESOLVED
  else:verdict=Verdict.ACCEPT_CANDIDATE
  return OperationValidation(verdict,tuple(sorted(errors)),tuple(sorted(unknown)),tuple(sorted(conflicts)),tuple(out_ids),op.scope_id,op.semantic_version)
