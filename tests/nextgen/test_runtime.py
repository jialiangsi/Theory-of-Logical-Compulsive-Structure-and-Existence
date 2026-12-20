from dataclasses import replace
from lcse_nextgen import FourValue,Verdict,validate_nmind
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
