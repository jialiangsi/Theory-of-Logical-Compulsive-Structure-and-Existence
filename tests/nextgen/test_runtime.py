from dataclasses import replace
from datetime import datetime,timedelta,timezone
from lcse_nextgen import FourValue,Verdict,IdentityChangePolicy,validate_nmind
from lcse_nextgen.runtime import DomainProposal,OperationRequest,StructuralRuntime
from lcse_nextgen.operations import (HMACOperationAuthorityVerifier,OperationDefinitionRecord,OperationRegistry)
from test_kernel import sample,_typed_postcondition_node
class Domain:
 def __init__(self,node):self.node=node
 def propose(self,request):
  n=self.node
  return DomainProposal(
   n.candidate_outputs,n.domain_rule_status,n.relation_status,n.precondition_status,
   n.postcondition_status,n.relations,n.postcondition_witnesses,n.readback_contract,
   n.postcondition_contract_required)
class Meta:
 def __init__(self,value):self.value=value
 def evaluate(self,request,proposal):return self.value
class Constraints:
 def __init__(self,value):self.value=value
 def evaluate(self,request):return self.value
class Evidence:
 def __init__(self,value):self.value=value
 def aggregate(self,refs,scope):return self.value
class Divergent:
 def verify(self,nmind):return replace(validate_nmind(nmind),verdict=Verdict.REJECTED)
def operation_for(node):
 return replace(node.operation,resource_cost_ref=node.operation.resource_cost_ref or "resource:basic")
def operation_registry_for(node):
 now=datetime.now(timezone.utc)
 verifier=HMACOperationAuthorityVerifier(b"runtime-operation-authority-key-at-least-32-bytes!!","runtime-operation:v1")
 operation=operation_for(node)
 record=OperationDefinitionRecord(operation,"issuer:runtime","role:operation-authority","approval:runtime",
  "source:operation-definition","a"*64,(now-timedelta(minutes=2)).isoformat(),
  (now-timedelta(minutes=1)).isoformat(),(now+timedelta(days=1)).isoformat())
 receipt=verifier.sign(record,action="PUBLISH",issued_at=(now-timedelta(minutes=1)).isoformat(),
  expires_at=(now+timedelta(days=1)).isoformat())
 registry=OperationRegistry(verifier);registry.register(record,receipt,now=now)
 return registry
def make_runtime(node,checker=None):
 return StructuralRuntime(domain=Domain(node),meta_logic=Meta(node.meta_logic),constraints=Constraints(node.constraints),
  evidence=Evidence(node.evidence_value),operation_registry=operation_registry_for(node),independent_checker=checker)
def request_for(node):
 return OperationRequest(node.nmind_id,node.inputs,operation_for(node),node.target_contract,node.identity_policy,("ev:1",))
def test_runtime_requires_primary_and_independent_agreement():
 n=sample();r=make_runtime(n).evaluate(request_for(n))
 assert r.accepted_candidate and r.executable is False and r.authorization=="NOT_GRANTED"
def test_runtime_unknown_evidence_remains_unresolved():
 n=sample(evidence=FourValue.UNKNOWN);r=make_runtime(n).evaluate(request_for(n))
 assert r.primary.verdict is Verdict.UNRESOLVED and not r.accepted_candidate
def test_runtime_checker_divergence_blocks_candidate():
 n=sample();r=make_runtime(n,Divergent()).evaluate(request_for(n))
 assert not r.checker_agreement and not r.accepted_candidate

def test_runtime_rejects_scope_and_input_type_mismatch_before_adapters():
 n=sample()
 request=request_for(n)
 bad_scope=replace(request,inputs=(replace(n.inputs[0],ref=replace(n.inputs[0].ref,scope_id="tenant-other")),))
 result=make_runtime(n).evaluate(bad_scope)
 assert result.primary.verdict is Verdict.REJECTED
 assert "RUNTIME_SCOPE_MISMATCH" in result.errors
 bad_type=replace(request,inputs=(replace(n.inputs[0],ref=replace(n.inputs[0].ref,structure_type="WrongType")),))
 result=make_runtime(n).evaluate(bad_type)
 assert "RUNTIME_INPUT_TYPE_CONTRACT_MISMATCH" in result.errors

def test_runtime_rejects_duplicate_evidence_refs_and_unauthorized_identity_policy():
 n=sample()
 duplicate=replace(request_for(n),evidence_refs=("ev:1","ev:1"))
 assert "RUNTIME_EVIDENCE_REFERENCES_INVALID" in make_runtime(n).evaluate(duplicate).errors
 unsupported=replace(request_for(n),requested_identity_policy=IdentityChangePolicy.CREATE_NEW)
 rejected=make_runtime(n).evaluate(unsupported)
 assert rejected.primary.verdict is Verdict.REJECTED
 assert "identity.correspondence_policy" in rejected.primary.failed_obligations

def test_runtime_adapter_failure_is_unresolved_and_never_executable():
 n=sample()
 class BrokenDomain:
  def propose(self,request):raise RuntimeError("provider offline")
 runtime=StructuralRuntime(domain=BrokenDomain(),meta_logic=Meta(n.meta_logic),
  constraints=Constraints(n.constraints),evidence=Evidence(n.evidence_value),
  operation_registry=operation_registry_for(n))
 result=runtime.evaluate(request_for(n))
 assert result.primary.verdict is Verdict.UNRESOLVED
 assert result.errors==("RUNTIME_ADAPTER_FAILURE:RuntimeError",)
 assert result.executable is False and result.authorization=="NOT_GRANTED"

def test_runtime_trace_and_result_digest_are_stable_for_identical_proposals():
 n=sample();runtime=make_runtime(n);request=request_for(n)
 first=runtime.evaluate(request);second=runtime.evaluate(request)
 assert first.result_digest==second.result_digest and len(first.result_digest)==64
 assert [x["stage"] for x in first.trace]==[
  "OPERATION_REGISTRY_RESOLUTION","DOMAIN_PROPOSAL","UNIFIED_META_LOGIC","CONSTRAINT_EVALUATION",
  "EVIDENCE_AGGREGATION","PRIMARY_STRUCTURAL_CHECK",
  "INDEPENDENT_STRUCTURAL_CHECK","CHECKER_COMPARISON"]
 assert first.executable is False

def test_runtime_rejects_malformed_domain_proposal_without_promoting_candidate():
 n=sample()
 class MalformedDomain:
  def propose(self,request):return {"candidate_outputs":n.candidate_outputs}
 runtime=StructuralRuntime(domain=MalformedDomain(),meta_logic=Meta(n.meta_logic),
  constraints=Constraints(n.constraints),evidence=Evidence(n.evidence_value),
  operation_registry=operation_registry_for(n))
 result=runtime.evaluate(request_for(n))
 assert result.primary.verdict is Verdict.UNRESOLVED
 assert "RUNTIME_DOMAIN_PROPOSAL_TYPE_INVALID" in result.errors
 assert not result.accepted_candidate and not result.executable

def test_runtime_malformed_nested_contracts_fail_closed_without_escaping():
 n=sample();request=request_for(n);runtime=make_runtime(n)
 bad_operation=replace(request.operation,allowed_identity_policies=None)
 result=runtime.evaluate(replace(request,operation=bad_operation))
 assert result.primary.verdict is Verdict.REJECTED
 assert "RUNTIME_OPERATION_CONTRACT_INVALID" in result.errors
 bad_input=replace(n.inputs[0],ref=replace(n.inputs[0].ref,version=True))
 result=runtime.evaluate(replace(request,inputs=(bad_input,)))
 assert "RUNTIME_INPUT_STRUCTURE_TYPE_INVALID" in result.errors
 result=runtime.evaluate(replace(request,trace=None))
 assert result.primary.verdict is Verdict.REJECTED
 assert result.errors==("RUNTIME_REQUEST_MALFORMED",)

def test_runtime_requires_signed_operation_definition_and_exact_contract():
 n=sample();request=request_for(n)
 missing=StructuralRuntime(domain=Domain(n),meta_logic=Meta(n.meta_logic),
  constraints=Constraints(n.constraints),evidence=Evidence(n.evidence_value))
 result=missing.evaluate(request)
 assert result.primary.verdict is Verdict.UNRESOLVED
 assert "RUNTIME_OPERATION_REGISTRY_REQUIRED" in result.errors
 tampered=replace(request,operation=replace(request.operation,output_type="UntrustedType"))
 result=make_runtime(n).evaluate(tampered)
 assert result.primary.verdict is Verdict.REJECTED
 assert "RUNTIME_OPERATION_CONTRACT_MISMATCH" in result.errors

def test_runtime_rejects_unregistered_operation_version():
 n=sample();request=request_for(n)
 unknown=replace(request,operation=replace(request.operation,semantic_version="9.9.9"))
 result=make_runtime(n).evaluate(unknown)
 assert result.primary.verdict is Verdict.REJECTED
 assert "OPERATION_DEFINITION_NOT_FOUND" in result.errors



def test_runtime_returns_candidate_with_pending_external_readback_contract():
 n=_typed_postcondition_node()
 result=make_runtime(n).evaluate(request_for(n))
 assert result.accepted_candidate
 assert result.readback_status=="PENDING_EXTERNAL_READBACK"
 assert result.readback_contract_ref.startswith("readback-contract-sha256:")
 assert result.executable is False and result.authorization=="NOT_GRANTED"
 assert result.trace[-1]["stage"]=="EXTERNAL_READBACK"
 assert result.trace[-1]["status"]=="PENDING_EXTERNAL_READBACK"


def test_runtime_rejects_postcondition_witness_that_does_not_match_output():
 n=_typed_postcondition_node("LOCKED")
 result=make_runtime(n).evaluate(request_for(n))
 assert result.primary.verdict is Verdict.REJECTED
 assert "OPERATION_POSTCONDITION_WITNESS_VALUE_MISMATCH" in result.primary.failed_obligations
 assert not result.accepted_candidate
 assert result.executable is False



def test_runtime_binds_verified_preclassification_into_nmind_before_independent_checkers():
 from lcse_nextgen.locality import LogicLayer,ReductionAnchor
 from lcse_nextgen.model import CheckStatus,StructureDynamics,TemporalBinding
 from test_structure_preclassification import _preclassification,_scope,_classification,_evaluate

 node=sample()
 pre=_preclassification(("target:account",),scope_id="tenant-a",claim_ref="claim:account")
 scope=_scope(("target:account",),scope_id="tenant-a",claim_ref="claim:account")
 evaluation=_evaluate(pre,scope,(_classification("target:account"),))
 anchor=ReductionAnchor(
  target_ref="target:account",semantic_base_ref="semantic:base:v1",
  scope_id="tenant-a",semantic_version="sem:v1",logic_layer=LogicLayer.ONTOLOGICAL,
  step1_complete=True,stable_reference=True,m1_status=CheckStatus.PASS,
  m2_status=CheckStatus.PASS,m3_status=CheckStatus.PASS,
  dynamics=StructureDynamics.STATIC,temporal_binding=TemporalBinding.NON_TEMPORAL,
 )
 request=replace(
  request_for(node),structure_preclassification=pre,
  structure_preclassification_evaluation=evaluation,reduction_anchor=anchor,
 )
 result=make_runtime(node).evaluate(request)
 assert result.accepted_candidate
 assert any(item["stage"]=="STRUCTURE_REDUCTION_BRANCH_BINDING" for item in result.trace)
 assert result.trace[-1]["stage"]=="CHECKER_COMPARISON"
 assert len(result.result_digest)==64


def test_runtime_blocks_unknown_preclassification_before_domain_proposal():
 from lcse_nextgen.locality import LogicLayer,ReductionAnchor
 from lcse_nextgen.model import CheckStatus,StructureDynamics,TemporalBinding
 from lcse_nextgen.structure_preclassification import (
  evaluate_structure_preclassification,PreclassificationDimension,
  PreclassificationStatus,StructurePreclassificationAssessment,
 )
 from test_structure_preclassification import _preclassification,_scope,_classification

 node=sample()
 pre=_preclassification(("target:account",),scope_id="tenant-a",claim_ref="claim:account")
 evaluation=evaluate_structure_preclassification(
  pre,scope_snapshot=_scope(("target:account",),scope_id="tenant-a",claim_ref="claim:account"),
  structure_information_classifications=(_classification("target:account"),),
  preclassification_verifier=lambda ref,**context: "UNKNOWN" if ref.endswith(":STATIC") else True,
  evidence_verifier=lambda ref,**context: True,
  branch_contract_verifier=lambda ref,**context: True,
  participant_proof_verifier=lambda ref,**context: True,
 )
 anchor=ReductionAnchor(
  target_ref="target:account",semantic_base_ref="semantic:base:v1",
  scope_id="tenant-a",semantic_version="sem:v1",logic_layer=LogicLayer.ONTOLOGICAL,
  step1_complete=True,stable_reference=True,m1_status=CheckStatus.PASS,
  m2_status=CheckStatus.PASS,m3_status=CheckStatus.PASS,
  dynamics=StructureDynamics.STATIC,temporal_binding=TemporalBinding.NON_TEMPORAL,
 )
 class NeverCalledDomain:
  def propose(self,request):
   raise AssertionError("domain proposal must not run before required preclassification is determinate")
 request=replace(
  request_for(node),structure_preclassification=pre,
  structure_preclassification_evaluation=evaluation,reduction_anchor=anchor,
 )
 runtime=StructuralRuntime(
  domain=NeverCalledDomain(),meta_logic=Meta(node.meta_logic),constraints=Constraints(node.constraints),
  evidence=Evidence(node.evidence_value),operation_registry=operation_registry_for(node),
 )
 result=runtime.evaluate(request)
 assert result.primary.verdict is Verdict.UNRESOLVED
 assert "RUNTIME_STRUCTURE_REDUCTION_PLAN_NOT_DETERMINATE" in result.errors
