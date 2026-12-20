from dataclasses import replace
from lcse_nextgen import CheckStatus, FourValue, Verdict, validate_nmind
from lcse_nextgen.runtime import DomainProposal, OperationRequest, StructuralRuntime
from test_kernel import sample

class Domain:
    def __init__(self,node): self.node=node
    def propose(self,request):
        n=self.node
        return DomainProposal(n.candidate_outputs,n.domain_rule_status,n.relation_status,
            n.precondition_status,n.postcondition_status,n.relations)
class Meta:
    def __init__(self,value): self.value=value
    def evaluate(self,request,proposal): return self.value
class Constraints:
    def __init__(self,value): self.value=value
    def evaluate(self,request): return self.value
class Evidence:
    def __init__(self,value): self.value=value
    def aggregate(self,refs,scope): return self.value
class Independent:
    def verify(self,nmind): return validate_nmind(nmind)
class Divergent:
    def verify(self,nmind): return replace(validate_nmind(nmind),verdict=Verdict.REJECTED)

def make_runtime(node,checker=None):
    return StructuralRuntime(domain=Domain(node),meta_logic=Meta(node.meta_logic),
        constraints=Constraints(node.constraints),evidence=Evidence(node.evidence_value),
        independent_checker=checker or Independent())
def request_for(node):
    return OperationRequest(node.nmind_id,node.inputs,node.operation,node.target_contract,
        node.identity_policy,("ev:1",))
def test_runtime_requires_primary_and_independent_agreement():
    node=sample(); result=make_runtime(node).evaluate(request_for(node))
    assert result.accepted_candidate and result.executable is False
    assert result.authorization=="NOT_GRANTED"
def test_runtime_unknown_evidence_remains_unresolved():
    node=sample(evidence=FourValue.UNKNOWN)
    result=make_runtime(node).evaluate(request_for(node))
    assert result.primary.verdict is Verdict.UNRESOLVED and not result.accepted_candidate
def test_runtime_checker_divergence_blocks_candidate():
    node=sample(); result=make_runtime(node,Divergent()).evaluate(request_for(node))
    assert not result.checker_agreement and not result.accepted_candidate
