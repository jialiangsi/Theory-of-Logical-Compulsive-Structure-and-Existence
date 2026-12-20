from dataclasses import replace
from lcse_nextgen import FourValue,Verdict,IdentityChangePolicy,validate_nmind
from lcse_nextgen.runtime import DomainProposal,OperationRequest,StructuralRuntime
from test_kernel import sample
class Domain:
 def __init__(self,node):self.node=node
 def propose(self,request):
  n=self.node
  return DomainProposal(n.candidate_outputs,n.domain_rule_status,n.relation_status,n.precondition_status,n.postcondition_status,n.relations)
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
def make_runtime(node,checker=None):
 return StructuralRuntime(domain=Domain(node),meta_logic=Meta(node.meta_logic),constraints=Constraints(node.constraints),
  evidence=Evidence(node.evidence_value),independent_checker=checker)
def request_for(node):
 return OperationRequest(node.nmind_id,node.inputs,node.operation,node.target_contract,node.identity_policy,("ev:1",))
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
  constraints=Constraints(n.constraints),evidence=Evidence(n.evidence_value))
 result=runtime.evaluate(request_for(n))
 assert result.primary.verdict is Verdict.UNRESOLVED
 assert result.errors==("RUNTIME_ADAPTER_FAILURE:RuntimeError",)
 assert result.executable is False and result.authorization=="NOT_GRANTED"

def test_runtime_trace_and_result_digest_are_stable_for_identical_proposals():
 n=sample();runtime=make_runtime(n);request=request_for(n)
 first=runtime.evaluate(request);second=runtime.evaluate(request)
 assert first.result_digest==second.result_digest and len(first.result_digest)==64
 assert [x["stage"] for x in first.trace]==[
  "DOMAIN_PROPOSAL","UNIFIED_META_LOGIC","CONSTRAINT_EVALUATION",
  "EVIDENCE_AGGREGATION","PRIMARY_STRUCTURAL_CHECK",
  "INDEPENDENT_STRUCTURAL_CHECK","CHECKER_COMPARISON"]
 assert first.executable is False

def test_runtime_rejects_malformed_domain_proposal_without_promoting_candidate():
 n=sample()
 class MalformedDomain:
  def propose(self,request):return {"candidate_outputs":n.candidate_outputs}
 runtime=StructuralRuntime(domain=MalformedDomain(),meta_logic=Meta(n.meta_logic),
  constraints=Constraints(n.constraints),evidence=Evidence(n.evidence_value))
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
