"""Second-path structural operation checker; implementation-diverse, not third-party."""
from __future__ import annotations
from .kernel import OperationValidation
from .operation_postconditions import independently_validate_nmind_postconditions
from .model import CheckStatus,FourValue,IdentityChangePolicy,Nmind,ProtocolMode,SideEffectClass,Verdict
class IndependentStructuralChecker:
 def _verify(self,node:Nmind)->OperationValidation:
  errors=set();unknown=set();conflicts=set()
  def add(k,v):
   if not isinstance(v,CheckStatus):errors.add(k+".invalid_status")
   elif v is CheckStatus.FAIL:errors.add(k)
   elif v is CheckStatus.UNKNOWN:unknown.add(k)
   elif v is CheckStatus.CONFLICT:conflicts.add(k)
  op=node.operation;ins=node.inputs;outs=node.candidate_outputs
  if not isinstance(node.identity_policy,IdentityChangePolicy):errors.add("identity_policy_type_valid")
  if not isinstance(node.evidence_value,FourValue):errors.add("evidence_value_type_valid")
  if len(ins)==0:errors.add("input_structures_nonempty")
  if len(outs)==0:errors.add("candidate_outputs_nonempty")
  if any(x.ref.scope_id!=op.scope_id for x in ins):errors.add("input_scope_matches_operation")
  if any(x.ref.scope_id!=op.scope_id for x in outs):errors.add("output_scope_matches_operation")
  if tuple(x.ref.structure_type for x in ins)!=op.input_types:errors.add("operation_input_types_match")
  if any(x.ref.structure_type!=op.output_type for x in outs):errors.add("operation_output_type_matches")
  all_records=ins+outs
  if any(x.ref.version<1 for x in all_records):errors.add("structure_versions_positive")
  if any(not all(isinstance(v,str) and v.strip() for v in (x.ref.structure_id,x.ref.structure_type,x.ref.scope_id,x.ref.identity_contract_ref)) for x in all_records):errors.add("structure_references_complete")
  if any(not x.information.boundary for x in all_records):errors.add("structural_information_boundary_required")
  if not all((op.operation_id,op.semantic_version,op.domain_rule_ref,op.effect_ref,op.error_model_ref)):errors.add("operation_semantics_versioned")
  if any(not isinstance(x,IdentityChangePolicy) for x in op.allowed_identity_policies):errors.add("operation_identity_policy_set_valid")
  law=op.law_profile;foot=op.footprint
  if not isinstance(foot.side_effect_class,SideEffectClass):errors.add("operation_side_effect_class_valid")
  if any(type(x)is not bool for x in (law.commutative,law.associative,law.idempotent,law.invertible,law.monotone,law.parallel_safe,law.deterministic)):errors.add("operation_law_flags_boolean")
  if any(not isinstance(x,str) or not x.strip() for x in (*foot.read_set,*foot.write_set)):errors.add("operation_footprint_well_formed")
  if any(not isinstance(x,str) or not x.strip() for x in law.proof_refs):errors.add("operation_law_proof_refs_well_formed")
  if any((law.commutative,law.associative,law.idempotent,law.invertible,law.monotone,law.parallel_safe,law.deterministic)) and not law.proof_refs:errors.add("operation_law_claims_require_proof_refs")
  if law.parallel_safe and not law.deterministic:errors.add("parallel_safe_requires_determinism")
  if law.parallel_safe and not op.resource_cost_ref:errors.add("parallel_safe_requires_resource_cost_model")
  if foot.side_effect_class is SideEffectClass.IDEMPOTENT and (not law.idempotent or not foot.idempotency_scope or not foot.idempotency_key_ref):errors.add("idempotent_side_effect_requires_idempotency_contract")
  if foot.side_effect_class is SideEffectClass.COMPENSATABLE and not foot.compensation_ref:errors.add("compensatable_side_effect_requires_compensation")
  if foot.side_effect_class is SideEffectClass.NON_COMPENSATABLE and law.parallel_safe:errors.add("noncompensatable_operation_cannot_claim_parallel_safe")
  goal=node.target_contract
  if not all((goal.target_ref,goal.intent_ref,goal.method_path_ref,goal.completion_contract_ref,goal.scope_id)) or not goal.required_conditions:errors.add("target_structure_contract_complete")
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
  for k,v in node.meta_logic.as_mapping().items():add("meta_logic."+k,v)
  meta=node.meta_logic
  if not isinstance(meta.protocol_mode,ProtocolMode):
   errors.add("meta_logic.protocol_mode_invalid")
  else:
   if type(meta.protocol_switch_anchored) is not bool or type(meta.target_identity_only) is not bool or type(meta.requires_complement_exhaustiveness) is not bool:
    errors.add("meta_logic.protocol_switch_flags_invalid")
   if not isinstance(meta.protocol_switch_scope_ref,str) or not isinstance(meta.special_branch_ref,str):
    errors.add("meta_logic.protocol_switch_references_invalid")
   m3_identity=meta.m3_identity_check
   if m3_identity is CheckStatus.UNKNOWN and meta.m3_excluded_middle is not CheckStatus.UNKNOWN:
    m3_identity=meta.m3_excluded_middle
   elif (meta.m3_identity_check is not CheckStatus.UNKNOWN and meta.m3_excluded_middle is not CheckStatus.UNKNOWN
         and meta.m3_identity_check is not meta.m3_excluded_middle):
    errors.add("meta_logic.m3_legacy_alias_mismatch")
   add("meta_logic.M1_identity",meta.m1_identity)
   add("meta_logic.M2_noncontradiction",meta.m2_noncontradiction)
   add("meta_logic.M3_identity_check",m3_identity)
   if not isinstance(meta.m3_complement_exhaustiveness,CheckStatus):
    errors.add("meta_logic.M3_complement_exhaustiveness.invalid_status")
   if meta.protocol_mode is ProtocolMode.CLASSICAL_BIVALENT:
    if meta.target_identity_only or not meta.requires_complement_exhaustiveness:
     errors.add("meta_logic.classical_mode_requires_complement_exhaustiveness")
    if meta.protocol_switch_anchored or meta.protocol_switch_scope_ref or meta.special_branch_ref:
     errors.add("meta_logic.classical_mode_forbids_special_branch_switch")
    add("meta_logic.M3_complement_exhaustiveness",meta.m3_complement_exhaustiveness)
   elif meta.protocol_mode is ProtocolMode.NON_JUDGMENTAL_SINGLE_STRUCTURE:
    if not meta.protocol_switch_anchored or meta.protocol_switch_scope_ref!=op.scope_id:
     errors.add("meta_logic.non_judgmental_switch_must_be_anchored_to_operation_scope")
    if not meta.target_identity_only or meta.requires_complement_exhaustiveness or not meta.special_branch_ref.strip():
     errors.add("meta_logic.non_judgmental_branch_contract_invalid")
    if meta.m3_complement_exhaustiveness in {CheckStatus.FAIL,CheckStatus.CONFLICT}:
     add("meta_logic.M3_complement_exhaustiveness",meta.m3_complement_exhaustiveness)
   else:
    errors.add("meta_logic.protocol_mode_not_implemented")
  add("domain_rule.applicable_and_satisfied",node.domain_rule_status);add("relations.established",node.relation_status)
  add("operation.preconditions",node.precondition_status);add("operation.postconditions",node.postcondition_status)
  errors.update(independently_validate_nmind_postconditions(node))
  src={x.ref.structure_id for x in ins};ids=[x.ref.structure_id for x in outs];p=node.identity_policy;ok=False
  if isinstance(p,IdentityChangePolicy) and p in op.allowed_identity_policies and outs and len(ids)==len(set(ids)):
   if p in (IdentityChangePolicy.PRESERVE,IdentityChangePolicy.TRANSFORM_CONTINUOUS):
    ok=len(src)==1 and len(outs)==1 and ids[0] in src and outs[0].ref.identity_contract_ref==ins[0].ref.identity_contract_ref
   elif p is IdentityChangePolicy.CREATE_NEW:ok=len(outs)==1 and not(set(ids)&src) and src.issubset(set(outs[0].lineage))
   elif p is IdentityChangePolicy.SPLIT:ok=len(src)==1 and len(outs)>=2 and all(x.ref.structure_id not in src and next(iter(src)) in x.lineage for x in outs)
   elif p is IdentityChangePolicy.MERGE:ok=len(src)>=2 and len(outs)==1 and ids[0] not in src and src.issubset(set(outs[0].lineage))
  if not ok:errors.add("identity.correspondence_policy")
  if isinstance(node.evidence_value,FourValue):
   if node.evidence_value is FourValue.FALSE:errors.add("evidence.supports_required_claims")
   elif node.evidence_value is FourValue.UNKNOWN:unknown.add("evidence.supports_required_claims")
   elif node.evidence_value is FourValue.CONFLICT:conflicts.add("evidence.supports_required_claims")
  verdict=Verdict.CONFLICT if conflicts else Verdict.REJECTED if errors else Verdict.UNRESOLVED if unknown else Verdict.ACCEPT_CANDIDATE
  return OperationValidation(verdict,tuple(sorted(errors)),tuple(sorted(unknown)),tuple(sorted(conflicts)),tuple(ids),op.scope_id,op.semantic_version)

 def verify(self,node:Nmind)->OperationValidation:
  try:
   return self._verify(node)
  except (TypeError,ValueError,KeyError,AttributeError,IndexError,OverflowError):
   op=getattr(node,"operation",None)
   return OperationValidation(Verdict.REJECTED,("NMIND_MALFORMED_INPUT",),(),(),(),
    getattr(op,"scope_id",""),getattr(op,"semantic_version",""))
