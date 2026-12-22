from dataclasses import replace
from datetime import datetime,timedelta,timezone

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.kernel import validate_nmind
from lcse_nextgen.model import (
    OperationFootprint,OperationLawProfile,ThinkGraph,Verdict,
)
from lcse_nextgen.operations import (
    HMACOperationAuthorityVerifier,OperationDefinitionRecord,OperationRegistry,
    OperationLawVerificationReceipt,OperationLawVerificationStatus,operation_definition_body,
)
from lcse_nextgen.thinkgraph import PlanStatus,ThinkGraphPlanner
from lcse_nextgen.planning_contracts import (PlanContextResolution,PlanContextStatus,ResourceBudgetSnapshot,TerminationSnapshot,PlanContextSnapshot,plan_context_digest)
from test_kernel import sample

NOW=datetime.now(timezone.utc)
VERIFIER=HMACOperationAuthorityVerifier(b"thinkgraph-operation-authority-key-at-least-32!!","thinkgraph-operations:v1")

def operation_for(node,*,parallel=True,read=(),write=()):
    return replace(node.operation,
        operation_id=node.operation.operation_id+":"+node.nmind_id,
        resource_cost_ref="resource:graph",
        law_profile=OperationLawProfile(parallel_safe=parallel,deterministic=parallel,
            proof_refs=("proof:parallel-safe",) if parallel else ()),
        footprint=OperationFootprint(tuple(read),tuple(write)))

def make_node(node_id,*,parallel=True,read=(),write=()):
    node=replace(sample(),nmind_id=node_id)
    return replace(node,operation=operation_for(node,parallel=parallel,read=read,write=write))

class StaticOperationLawVerifier:
    def verify(self, record, *, now):
        from lcse_nextgen.eag_ps import digest
        law=record.operation.law_profile
        status=(OperationLawVerificationStatus.VERIFIED
            if bool(law.proof_refs) and law.deterministic and law.parallel_safe
            else OperationLawVerificationStatus.REJECTED)
        refs=tuple(sorted(set(law.proof_refs)))
        return OperationLawVerificationReceipt(
            record.operation.operation_id,record.operation.semantic_version,
            record.operation.scope_id,digest(operation_definition_body(record)),
            "checker:test-operation-law","1.0.0",refs,
            digest({"verified_proof_refs":list(refs)}),NOW.isoformat(),status,())


def registry_for(nodes):
    registry=OperationRegistry(VERIFIER,law_proof_verifier=StaticOperationLawVerifier())
    for node in nodes:
        now=NOW
        record=OperationDefinitionRecord(node.operation,"issuer:graph","role:operations",
            "approval:"+node.operation.operation_id,"source:"+node.operation.operation_id,
            "a"*64,(now-timedelta(minutes=2)).isoformat(),(now-timedelta(minutes=1)).isoformat(),
            (now+timedelta(hours=1)).isoformat())
        receipt=VERIFIER.sign(record,action="PUBLISH",
            issued_at=(now-timedelta(minutes=1)).isoformat(),
            expires_at=(now+timedelta(hours=1)).isoformat())
        registry.register(record,receipt,now=now)
    return registry


class StaticPlanContextResolver:
    def __init__(self,*,max_nodes=100,max_parallelism=4,max_iterations=100,max_cost_units=1000,status=PlanContextStatus.ACCEPTED,wrong_scope=False,corrupt=False):
        self.max_nodes=max_nodes;self.max_parallelism=max_parallelism;self.max_iterations=max_iterations;self.max_cost_units=max_cost_units
        self.status=status;self.wrong_scope=wrong_scope;self.corrupt=corrupt
    def resolve(self,graph,scope_id,*,now):
        bound_scope="other-scope" if self.wrong_scope else scope_id
        budget=ResourceBudgetSnapshot(graph.resource_budget_ref,bound_scope,self.max_nodes,
            self.max_parallelism,self.max_iterations,60000,self.max_cost_units,"budget:1.0")
        termination=TerminationSnapshot(graph.termination_condition_ref,bound_scope,
            self.max_iterations,"proof:termination","termination:1.0")
        refs=graph.merge_policy_refs
        costs=tuple((node.nmind_id,1) for node in graph.nodes)
        snapshot=PlanContextSnapshot(budget,termination,refs,
            plan_context_digest(budget,termination,refs,costs),costs)
        if self.corrupt:
            snapshot=replace(snapshot,snapshot_digest="0"*64)
        return PlanContextResolution(self.status,snapshot)

def planner(nodes,*,max_nodes=100,max_parallelism=4,max_cost_units=1000,status=PlanContextStatus.ACCEPTED,wrong_scope=False,corrupt=False,checker=None):
    return ThinkGraphPlanner(operation_registry=registry_for(nodes),
        context_resolver=StaticPlanContextResolver(max_nodes=max_nodes,max_parallelism=max_parallelism,
            max_cost_units=max_cost_units,status=status,wrong_scope=wrong_scope,corrupt=corrupt),independent_checker=checker)

def graph(nodes,edges=(),merge=()):
    return ThinkGraph("graph:test",tuple(nodes),tuple(edges),tuple(merge),0,"budget:1","termination:1")

def test_independent_proven_parallel_safe_nodes_share_one_batch():
    a=make_node("node:a",read=("account:1",),write=("account:balance:a",))
    b=make_node("node:b",read=("account:1",),write=("account:balance:b",))
    plan=planner((a,b)).plan(graph((a,b)),now=NOW)
    assert plan.status is PlanStatus.ACCEPTED
    assert plan.plan.waves[0].parallel_batches==( ("node:a","node:b"), )
    assert len(plan.plan.plan_digest)==64

def test_parallel_safe_claim_does_not_override_read_write_conflict():
    a=make_node("node:a",read=("account:1",),write=("account:balance",))
    b=make_node("node:b",read=("account:1",),write=("account:balance",))
    plan=planner((a,b)).plan(graph((a,b)),now=NOW)
    assert plan.status is PlanStatus.ACCEPTED
    assert plan.plan.waves[0].parallel_batches==( ("node:a",),("node:b",) )

def test_dependency_edges_create_distinct_topological_waves():
    a=make_node("node:a",parallel=False)
    b=make_node("node:b",parallel=False)
    plan=planner((a,b)).plan(
        graph((a,b),(("node:a","node:b"),)),now=NOW)
    assert plan.status is PlanStatus.ACCEPTED
    assert plan.plan.node_order==("node:a","node:b")
    assert tuple(w.depth for w in plan.plan.waves)==(0,1)

def test_join_requires_explicit_merge_policy_reference():
    a=make_node("node:a");b=make_node("node:b");c=make_node("node:c")
    plan=planner((a,b,c)).plan(
        graph((a,b,c),(("node:a","node:c"),("node:b","node:c"))),now=NOW)
    assert plan.status is PlanStatus.REJECTED
    assert "THINK_GRAPH_MERGE_POLICY_REQUIRED" in plan.issues

def test_unregistered_operation_definition_blocks_graph_plan():
    a=make_node("node:a");b=make_node("node:b")
    plan=planner((a,)).plan(graph((a,b)),now=NOW)
    assert plan.status is PlanStatus.REJECTED
    assert any(x.startswith("THINK_GRAPH_OPERATION_NOT_TRUSTED:node:b") for x in plan.issues)

def test_independent_checker_divergence_blocks_graph_plan():
    class Divergent:
        def verify(self,node):
            return replace(validate_nmind(node),verdict=Verdict.REJECTED)
    a=make_node("node:a")
    plan=planner((a,),checker=Divergent()).plan(graph((a,)),now=NOW)
    assert plan.status is PlanStatus.REJECTED
    assert "THINK_GRAPH_CHECKER_DIVERGENCE:node:a" in plan.issues

def test_missing_registry_and_malformed_graph_fail_closed():
    a=make_node("node:a")
    missing=ThinkGraphPlanner(operation_registry=None,context_resolver=StaticPlanContextResolver()).plan(graph((a,)),now=NOW)
    assert missing.status is PlanStatus.UNRESOLVED
    cycle=planner((a,)).plan(
        graph((a,),(("node:a","node:a"),)),now=NOW)
    assert cycle.status is PlanStatus.REJECTED

def test_trusted_plan_context_enforces_node_and_parallelism_budgets():
    a=make_node("node:a",read=("account:1",),write=("account:balance:a",))
    b=make_node("node:b",read=("account:1",),write=("account:balance:b",))
    limited=ThinkGraphPlanner(operation_registry=registry_for((a,b)),
        context_resolver=StaticPlanContextResolver(max_nodes=1)).plan(graph((a,b)),now=NOW)
    assert limited.status is PlanStatus.REJECTED
    assert "THINK_GRAPH_NODE_BUDGET_EXCEEDED" in limited.issues
    serial=ThinkGraphPlanner(operation_registry=registry_for((a,b)),
        context_resolver=StaticPlanContextResolver(max_parallelism=1)).plan(graph((a,b)),now=NOW)
    assert serial.status is PlanStatus.ACCEPTED
    assert serial.plan.waves[0].parallel_batches==( ("node:a",),("node:b",) )

def test_thinkgraph_requires_valid_scoped_plan_context_snapshot():
    a=make_node("node:a")
    wrong=ThinkGraphPlanner(operation_registry=registry_for((a,)),
        context_resolver=StaticPlanContextResolver(wrong_scope=True)).plan(graph((a,)),now=NOW)
    assert wrong.status is PlanStatus.REJECTED
    assert "THINK_GRAPH_CONTEXT_BINDING_MISMATCH" in wrong.issues
    corrupt=ThinkGraphPlanner(operation_registry=registry_for((a,)),
        context_resolver=StaticPlanContextResolver(corrupt=True)).plan(graph((a,)),now=NOW)
    assert corrupt.status is PlanStatus.REJECTED
    assert "THINK_GRAPH_CONTEXT_SNAPSHOT_INVALID" in corrupt.issues

def test_thinkgraph_unresolved_budget_or_termination_contract_is_not_promoted():
    a=make_node("node:a")
    result=ThinkGraphPlanner(operation_registry=registry_for((a,)),
        context_resolver=StaticPlanContextResolver(status=PlanContextStatus.UNRESOLVED)).plan(graph((a,)),now=NOW)
    assert result.status is PlanStatus.UNRESOLVED

def test_thinkgraph_rejects_boolean_iteration_limit_and_non_tuple_nodes():
    a=make_node("node:a")
    boolean_limit=ThinkGraph("graph:boolean",(a,),(),(),True,"budget:1","termination:1")
    result=planner((a,)).plan(boolean_limit,now=NOW)
    assert result.status is PlanStatus.REJECTED
    assert "THINK_GRAPH_ITERATION_LIMIT_INVALID" in result.issues
    mutable_nodes=ThinkGraph("graph:list",[a],(),(),0,"budget:1","termination:1")
    result=planner((a,)).plan(mutable_nodes,now=NOW)
    assert result.status is PlanStatus.REJECTED
    assert "THINK_GRAPH_NODES_INVALID" in result.issues

def test_thinkgraph_join_with_verified_merge_policy_and_budget_is_plannable():
    a=make_node("node:a");b=make_node("node:b");c=make_node("node:c")
    merge_graph=graph((a,b,c),(("node:a","node:c"),("node:b","node:c")),("merge:deterministic",))
    result=planner((a,b,c)).plan(merge_graph,now=NOW)
    assert result.status is PlanStatus.ACCEPTED
    assert result.plan.merge_policy_refs==("merge:deterministic",)
    assert result.plan.resource_budget.budget_ref=="budget:1"
    assert result.plan.termination.proof_ref=="proof:termination"

def test_thinkgraph_enforces_total_operation_cost_budget():
    a=make_node("node:a");b=make_node("node:b")
    result=ThinkGraphPlanner(operation_registry=registry_for((a,b)),
        context_resolver=StaticPlanContextResolver(max_cost_units=1)).plan(graph((a,b)),now=NOW)
    assert result.status is PlanStatus.REJECTED
    assert "THINK_GRAPH_COST_BUDGET_EXCEEDED" in result.issues
