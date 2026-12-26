from dataclasses import replace
import pytest
from lcse_nextgen.model import ProtocolMode, StructureDynamics, TemporalBinding
from lcse_nextgen import (
 CheckStatus,ConstraintContext,Event,EventStatus,FourValue,IdentityChangePolicy,
 MetaLogicContext,Nmind,OperationContract,RelationAssertion,SemanticCandidate,ReductionAnchor,ReductionBranch,LogicLayer,
 bind_reduction_branch_meta_logic,select_reduction_branch,
 StructuralInformation,StructureRef,StructureSnapshot,TargetStructureContract,
 ThinkGraph,Verdict,SideEffectClass,IndependentStructuralChecker,transition_event,validate_nmind,validate_think_graph,
)
def meta(status=CheckStatus.PASS):
 names=("reference","scope","well_formedness","identity","core_requirements","category_boundary","relation_validity","operation_validity","change_validity","target_requirements","correspondence","evidence_status","verification")
 return MetaLogicContext(**{n:status for n in names},m1_identity=status,m2_noncontradiction=status,
  m3_excluded_middle=status,m3_identity_check=status,m3_complement_exhaustiveness=status)
def sample(policy=IdentityChangePolicy.PRESERVE,evidence=FourValue.TRUE):
 info=StructuralInformation(boundary={"scope":"tenant-a"})
 src=StructureSnapshot(StructureRef("account-1","Account","tenant-a",3,"acct-id-v1"),information=info)
 out=StructureSnapshot(StructureRef("account-1","Account","tenant-a",4,"acct-id-v1"),information=info)
 op=OperationContract("set-balance","1.0.0",("Account",),"Account",(IdentityChangePolicy.PRESERVE,IdentityChangePolicy.CREATE_NEW),
 ("account-active",),("balance-updated",),"banking.balance-update.v1","tenant-a","effect:balance-update.v1","error:banking.v1")
 if policy is IdentityChangePolicy.CREATE_NEW:out=StructureSnapshot(StructureRef("account-2","Account","tenant-a",1,"acct-id-v1"),information=info,lineage=("account-1",))
 return Nmind("nmind-1",(src,),op,(out,),TargetStructureContract("target:account","intent:update-balance",("balance-updated",),"method:set-balance","completion:readback","tenant-a"),
 ConstraintContext(("P_id:account",),("P_task:update",),(),False,CheckStatus.PASS,CheckStatus.PASS,CheckStatus.PASS),
 (),meta(),CheckStatus.PASS,CheckStatus.PASS,CheckStatus.PASS,CheckStatus.PASS,evidence,policy)
def test_four_value_logic_preserves_unknown_and_conflict():
 assert FourValue.UNKNOWN.negate() is FourValue.UNKNOWN and FourValue.CONFLICT.negate() is FourValue.CONFLICT
 assert FourValue.TRUE.conjunction(FourValue.UNKNOWN) is FourValue.UNKNOWN
 assert FourValue.FALSE.disjunction(FourValue.CONFLICT) is FourValue.CONFLICT
def test_full_operation_contract_can_be_accepted_as_candidate():
 r=validate_nmind(sample());assert r.verdict is Verdict.ACCEPT_CANDIDATE and r.accepted
def test_meta_logic_is_applied_to_entire_operation_not_only_reduction():
 r=validate_nmind(replace(sample(),meta_logic=replace(meta(),operation_validity=CheckStatus.FAIL)))
 assert r.verdict is Verdict.REJECTED and "meta_logic.operation_validity" in r.failed_obligations
def test_relation_failure_rejects_even_if_identity_and_ps_pass():
 assert validate_nmind(replace(sample(),relation_status=CheckStatus.FAIL)).verdict is Verdict.REJECTED
def test_output_postcondition_failure_rejects():
 assert validate_nmind(replace(sample(),postcondition_status=CheckStatus.FAIL)).verdict is Verdict.REJECTED
def test_unknown_evidence_is_unresolved_not_false():
 assert validate_nmind(sample(evidence=FourValue.UNKNOWN)).verdict is Verdict.UNRESOLVED
def test_conflicting_evidence_is_conflict_not_false():
 assert validate_nmind(sample(evidence=FourValue.CONFLICT)).verdict is Verdict.CONFLICT
def test_create_new_requires_lineage():
 assert validate_nmind(sample(policy=IdentityChangePolicy.CREATE_NEW)).verdict is Verdict.ACCEPT_CANDIDATE
def test_split_requires_multiple_outputs_with_lineage():
 op=replace(sample().operation,allowed_identity_policies=(IdentityChangePolicy.SPLIT,))
 outs=tuple(StructureSnapshot(StructureRef(f"account-part-{i}","Account","tenant-a",1,"acct-id-v1"),information=StructuralInformation(boundary={"scope":"tenant-a"}),lineage=("account-1",)) for i in (1,2))
 assert validate_nmind(replace(sample(),operation=op,candidate_outputs=outs,identity_policy=IdentityChangePolicy.SPLIT)).verdict is Verdict.ACCEPT_CANDIDATE
def test_task_and_identity_constraints_remain_separate():
 c=replace(sample().constraints,task_status=CheckStatus.UNKNOWN);r=validate_nmind(replace(sample(),constraints=c))
 assert r.verdict is Verdict.UNRESOLVED and "P_task" in r.unresolved_obligations
def test_execution_constraints_required_only_when_applicable():
 c=replace(sample().constraints,execution_applicable=True,execution_constraint_refs=());r=validate_nmind(replace(sample(),constraints=c))
 assert r.verdict is Verdict.REJECTED and "P_exec_refs_required_when_applicable" in r.failed_obligations
def test_relation_assertions_are_independently_checked():
 rel=RelationAssertion("rel-1","OWNS",("account-1",),("asset-1",),"tenant-a",("ev:1",),CheckStatus.CONFLICT)
 r=validate_nmind(replace(sample(),relations=(rel,)));assert r.verdict is Verdict.CONFLICT
def test_structural_information_five_dimensions_are_explicit():
 info=StructuralInformation({"scope":"tenant-a"},{"rule":"r1"},{"currency":"JPY"},{"role":"ledger"},{"as_of":"2026-12-21"})
 snap=replace(sample().inputs[0],information=info)
 assert snap.information.boundary["scope"]=="tenant-a" and snap.information.facts_and_situations["as_of"]=="2026-12-21"
def test_independent_checker_matches_reference_kernel_on_base_case():
 n=sample();assert IndependentStructuralChecker().verify(n)==validate_nmind(n)
def test_invalid_enum_values_fail_closed():
 n=replace(sample(),evidence_value="TRUE")
 assert validate_nmind(n).verdict is Verdict.REJECTED and IndependentStructuralChecker().verify(n).verdict is Verdict.REJECTED
def test_semantic_candidate_is_untrusted_by_default():
 c=SemanticCandidate("c1","RELATION",{"relation":"owns"},("doc:1",),"llm","x","tenant-a")
 assert c.status=="PROPOSED_UNVERIFIED"
def test_think_graph_topological_order_and_cycle_rejection():
 n1,n2=sample(),replace(sample(),nmind_id="nmind-2")
 g=ThinkGraph("g1",(n1,n2),(("nmind-1","nmind-2"),),resource_budget_ref="budget:v1",termination_condition_ref="term:v1")
 assert validate_think_graph(g)==("nmind-1","nmind-2")
 with pytest.raises(ValueError,match="THINK_GRAPH_CYCLE"):validate_think_graph(replace(g,edges=(("nmind-1","nmind-2"),("nmind-2","nmind-1"))))
def test_event_lifecycle_requires_verification_before_completion():
 e=Event("e1","goal:1","target:1")
 for st in (EventStatus.INITIALIZED,EventStatus.REASONING,EventStatus.PLANNED,EventStatus.EXECUTING,EventStatus.VERIFYING):e=transition_event(e,st)
 e=transition_event(e,EventStatus.COMPLETED)
 with pytest.raises(ValueError,match="EVENT_TRANSITION_NOT_ALLOWED"):transition_event(e,EventStatus.EXECUTING)

def test_unproven_operation_laws_fail_closed():
 n=sample();law=replace(n.operation.law_profile,parallel_safe=True,deterministic=True,proof_refs=())
 node=replace(n,operation=replace(n.operation,law_profile=law,resource_cost_ref="cost:v1"))
 assert validate_nmind(node).verdict is Verdict.REJECTED
 assert IndependentStructuralChecker().verify(node).verdict is Verdict.REJECTED

def test_independent_checker_differential_matrix_covers_structural_obligations():
 n=sample()
 cases=[n]
 for field in meta().__dataclass_fields__:
  for status in CheckStatus:
   cases.append(replace(n,meta_logic=replace(n.meta_logic,**{field:status})))
 for field in ("identity_status","task_status","execution_status"):
  for status in CheckStatus:
   cases.append(replace(n,constraints=replace(n.constraints,**{field:status})))
 for field in ("domain_rule_status","relation_status","precondition_status","postcondition_status"):
  for status in CheckStatus:
   cases.append(replace(n,**{field:status}))
 for evidence in FourValue:
  cases.append(replace(n,evidence_value=evidence))
 for policy in IdentityChangePolicy:
  cases.append(replace(n,operation=replace(n.operation,allowed_identity_policies=tuple(IdentityChangePolicy)),identity_policy=policy))
 cases.extend([
  replace(n,inputs=()),
  replace(n,candidate_outputs=()),
  replace(n,inputs=(replace(n.inputs[0],ref=replace(n.inputs[0].ref,scope_id="tenant-b")),)),
  replace(n,candidate_outputs=(replace(n.candidate_outputs[0],ref=replace(n.candidate_outputs[0].ref,structure_type="Asset")),)),
  replace(n,candidate_outputs=(replace(n.candidate_outputs[0],information=StructuralInformation(boundary={})),)),
  replace(n,constraints=replace(n.constraints,identity_constraint_refs=())),
  replace(n,constraints=replace(n.constraints,task_constraint_refs=())),
  replace(n,target_contract=replace(n.target_contract,scope_id="tenant-b")),
  replace(n,operation=replace(n.operation,law_profile=replace(n.operation.law_profile,parallel_safe=True,deterministic=False))),
  replace(n,operation=replace(n.operation,footprint=replace(n.operation.footprint,side_effect_class=SideEffectClass.COMPENSATABLE))),
  replace(n,relations=(RelationAssertion("rel-diff","OWNS",("account-1",),("asset-1",),"tenant-a",("ev:1",),CheckStatus.UNKNOWN),)),
 ])
 checker=IndependentStructuralChecker()
 for case in cases:
  assert checker.verify(case)==validate_nmind(case), case.nmind_id

def test_malformed_untrusted_nmind_fails_closed_identically_in_both_checkers():
 bad=replace(sample(),operation=None)
 primary=validate_nmind(bad)
 secondary=IndependentStructuralChecker().verify(bad)
 assert primary==secondary
 assert primary.verdict is Verdict.REJECTED
 assert "NMIND_MALFORMED_INPUT" in primary.failed_obligations

def test_malformed_think_graph_fails_closed():
 with pytest.raises(ValueError,match="THINK_GRAPH_TYPE_INVALID"):
  validate_think_graph(None)

def test_structure_axes_are_independent_and_type_checked():
 from lcse_nextgen import StructureDynamics, TemporalBinding
 node=sample()
 static_temporal=replace(node.inputs[0],ref=replace(node.inputs[0].ref,static_dynamic=StructureDynamics.STATIC,temporal_type=TemporalBinding.TEMPORAL_BOUND))
 dynamic_nontemporal=replace(node.candidate_outputs[0],ref=replace(node.candidate_outputs[0].ref,static_dynamic=StructureDynamics.DYNAMIC,temporal_type=TemporalBinding.NON_TEMPORAL))
 assert validate_nmind(replace(node,inputs=(static_temporal,),candidate_outputs=(dynamic_nontemporal,))).verdict is Verdict.ACCEPT_CANDIDATE
 invalid=replace(node.inputs[0],ref=replace(node.inputs[0].ref,temporal_type="STATIC"))
 result=validate_nmind(replace(node,inputs=(invalid,)))
 assert result.verdict is Verdict.REJECTED
 assert "structure_temporal_binding_axis_valid" in result.failed_obligations

def test_m1_m2_m3_are_mandatory_operation_level_meta_logic_obligations():
    missing = MetaLogicContext(**{n: CheckStatus.PASS for n in (
        "reference","scope","well_formedness","identity","core_requirements","category_boundary",
        "relation_validity","operation_validity","change_validity","target_requirements",
        "correspondence","evidence_status","verification")})
    result = validate_nmind(replace(sample(), meta_logic=missing))
    assert result.verdict is Verdict.UNRESOLVED
    assert "meta_logic.M1_identity" in result.unresolved_obligations
    assert "meta_logic.M2_noncontradiction" in result.unresolved_obligations
    assert "meta_logic.M3_identity_check" in result.unresolved_obligations
    assert "meta_logic.M3_complement_exhaustiveness" in result.unresolved_obligations

def test_non_judgmental_single_structure_mode_only_scopes_m3_complement_check():
    meta_context = replace(meta(), protocol_mode=ProtocolMode.NON_JUDGMENTAL_SINGLE_STRUCTURE,
        protocol_switch_anchored=True, protocol_switch_scope_ref="tenant-a",
        target_identity_only=True, requires_complement_exhaustiveness=False,
        special_branch_ref="branch:non-decisional", m3_complement_exhaustiveness=CheckStatus.UNKNOWN)
    result = validate_nmind(replace(sample(), meta_logic=meta_context))
    assert result.verdict is Verdict.ACCEPT_CANDIDATE
    bad_scope = replace(meta_context, protocol_switch_scope_ref="tenant-b")
    assert validate_nmind(replace(sample(), meta_logic=bad_scope)).verdict is Verdict.REJECTED
    bad_m3 = replace(meta_context, m3_identity_check=CheckStatus.FAIL, m3_excluded_middle=CheckStatus.FAIL)
    assert validate_nmind(replace(sample(), meta_logic=bad_m3)).verdict is Verdict.REJECTED

def test_probabilistic_and_paradox_protocol_modes_fail_closed_until_typed_semantics_exist():
    for mode in (ProtocolMode.PROBABILISTIC_SINGLE_STRUCTURE, ProtocolMode.PARADOX_SPECIAL):
        result = validate_nmind(replace(sample(), meta_logic=replace(meta(), protocol_mode=mode)))
        assert result.verdict is Verdict.REJECTED
        assert "meta_logic.protocol_mode_not_implemented" in result.failed_obligations

def test_local_non_decisional_branch_decision_is_enforced_by_every_operation_node():
    anchor_ref = ReductionAnchor("target:account", "semantic-base:1", "tenant-a", "sem:1",
        LogicLayer.ONTOLOGICAL, requested_branch=ReductionBranch.NON_DECISIONAL,
        step1_complete=True, stable_reference=True, m1_status=CheckStatus.PASS,
        m2_status=CheckStatus.PASS, m3_status=CheckStatus.PASS,
        target_identity_only=True, requires_complement_exhaustiveness=False)
    decision = select_reduction_branch(anchor_ref)
    bound = bind_reduction_branch_meta_logic(meta(), anchor_ref, decision)
    result = validate_nmind(replace(sample(), meta_logic=bound))
    assert result.verdict is Verdict.ACCEPT_CANDIDATE



def _typed_postcondition_node(expected_value="UNKNOWN"):
 from lcse_nextgen.operation_postconditions import (
  build_postcondition_witness,build_readback_contract,
 )
 n=sample()
 output=n.candidate_outputs[0]
 target=replace(n.target_contract,result_contract_ref="result:balance-update")
 witness=build_postcondition_witness(
  condition_ref=n.operation.postcondition_ids[0],output=output,
  attribute_path=("identity_state",),expected_value=expected_value,
  evidence_refs=(),rule_snapshot_ref="rule:balance-update:v1",
  rule_snapshot_digest="a"*64,checker_ref="checker:postcondition:v1",checker_version="1.0.0")
 readback=build_readback_contract(
  result_contract_ref=target.result_contract_ref,scope_id=n.operation.scope_id,
  target_ref=target.target_ref,output_structure_refs=(output.ref.structure_id,),
  postcondition_refs=n.operation.postcondition_ids,
  provider_ref="provider:balance-readback",verifier_ref="verifier:balance-readback")
 return replace(n,target_contract=target,postcondition_witnesses=(witness,),readback_contract=readback,
  postcondition_contract_required=True)


def test_typed_postcondition_witness_and_readback_contract_are_independently_verified():
 from lcse_nextgen import IndependentStructuralChecker
 n=_typed_postcondition_node()
 assert validate_nmind(n).verdict is Verdict.ACCEPT_CANDIDATE
 assert IndependentStructuralChecker().verify(n).verdict is Verdict.ACCEPT_CANDIDATE
 wrong_value=_typed_postcondition_node("LOCKED")
 assert "OPERATION_POSTCONDITION_WITNESS_VALUE_MISMATCH" in validate_nmind(wrong_value).failed_obligations
 assert "OPERATION_POSTCONDITION_WITNESS_VALUE_MISMATCH" in IndependentStructuralChecker().verify(wrong_value).failed_obligations


def test_typed_postcondition_rejects_tampered_output_digest_and_readback_target():
 from lcse_nextgen import IndependentStructuralChecker
 n=_typed_postcondition_node()
 witness=replace(n.postcondition_witnesses[0],output_digest="0"*64)
 tampered=replace(n,postcondition_witnesses=(witness,))
 assert "OPERATION_POSTCONDITION_WITNESS_OUTPUT_DIGEST_MISMATCH" in validate_nmind(tampered).failed_obligations
 assert IndependentStructuralChecker().verify(tampered).verdict is Verdict.REJECTED
 readback=replace(n.readback_contract,target_ref="target:substituted")
 tampered_contract=replace(n,readback_contract=readback)
 assert "OPERATION_READBACK_CONTRACT_SCOPE_OR_TARGET_MISMATCH" in validate_nmind(tampered_contract).failed_obligations
 assert IndependentStructuralChecker().verify(tampered_contract).verdict is Verdict.REJECTED


def test_typed_postcondition_contract_cannot_be_omitted_for_result_contract_target():
 n=_typed_postcondition_node()
 missing=replace(n,postcondition_witnesses=(),readback_contract=None)
 result=validate_nmind(missing)
 assert result.verdict is Verdict.REJECTED
 assert "OPERATION_POSTCONDITION_WITNESS_COVERAGE_INVALID" in result.failed_obligations
 assert "OPERATION_READBACK_CONTRACT_REQUIRED" in result.failed_obligations



def test_verified_reduction_binding_is_applied_to_nmind_and_kernel_validates():
 from lcse_nextgen.structure_reduction_branch_adapter import (
  StructureReductionKernelBinding,StructureReductionKernelBindingStatus,
  apply_reduction_binding_to_nmind,
 )
 anchor=ReductionAnchor(
  target_ref="target:account",semantic_base_ref="semantic:base:v1",scope_id="tenant-a",
  semantic_version="sem:v1",logic_layer=LogicLayer.ONTOLOGICAL,step1_complete=True,
  stable_reference=True,m1_status=CheckStatus.PASS,m2_status=CheckStatus.PASS,
  m3_status=CheckStatus.PASS,dynamics=StructureDynamics.STATIC,
  temporal_binding=TemporalBinding.NON_TEMPORAL,
 )
 decision=select_reduction_branch(anchor)
 meta_context=bind_reduction_branch_meta_logic(meta(),anchor,decision)
 binding=StructureReductionKernelBinding(
  status=StructureReductionKernelBindingStatus.BOUND,
  preclassification_digest="a"*64,plan_digest="b"*64,scope_id="tenant-a",
  primary_branch=ReductionBranch.STANDARD,branch_decisions=(decision,),
  primary_anchor=anchor,meta_logic_context=meta_context,
 )
 bound=apply_reduction_binding_to_nmind(sample(),binding)
 assert bound.meta_logic==meta_context
 assert bound.trace[-1]["binding_digest"]==binding.binding_digest
 assert validate_nmind(bound).accepted
 assert apply_reduction_binding_to_nmind(bound,binding)==bound


def test_reduction_binding_cannot_be_applied_to_another_nmind_target():
 from lcse_nextgen.structure_reduction_branch_adapter import (
  StructureReductionKernelBinding,StructureReductionKernelBindingStatus,
  apply_reduction_binding_to_nmind,
 )
 anchor=ReductionAnchor(
  target_ref="different-target",semantic_base_ref="semantic:base:v1",scope_id="tenant-a",
  semantic_version="sem:v1",logic_layer=LogicLayer.ONTOLOGICAL,step1_complete=True,
  stable_reference=True,m1_status=CheckStatus.PASS,m2_status=CheckStatus.PASS,
  m3_status=CheckStatus.PASS,dynamics=StructureDynamics.STATIC,
  temporal_binding=TemporalBinding.NON_TEMPORAL,
 )
 decision=select_reduction_branch(anchor)
 binding=StructureReductionKernelBinding(
  status=StructureReductionKernelBindingStatus.BOUND,
  preclassification_digest="a"*64,plan_digest="b"*64,scope_id="tenant-a",
  primary_branch=ReductionBranch.STANDARD,branch_decisions=(decision,),
  primary_anchor=anchor,meta_logic_context=bind_reduction_branch_meta_logic(meta(),anchor,decision),
 )
 with pytest.raises(ValueError,match="TARGET_MISMATCH"):
  apply_reduction_binding_to_nmind(sample(),binding)
