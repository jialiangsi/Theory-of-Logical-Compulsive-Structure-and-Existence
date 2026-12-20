from dataclasses import replace
from datetime import datetime,timedelta,timezone

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.kernel import validate_nmind
from lcse_nextgen.model import (
    OperationFootprint,OperationLawProfile,ThinkGraph,Verdict,
)
from lcse_nextgen.operations import (
    HMACOperationAuthorityVerifier,OperationDefinitionRecord,OperationRegistry,
)
from lcse_nextgen.thinkgraph import PlanStatus,ThinkGraphPlanner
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

def registry_for(nodes):
    registry=OperationRegistry(VERIFIER)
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

def graph(nodes,edges=(),merge=()):
    return ThinkGraph("graph:test",tuple(nodes),tuple(edges),tuple(merge),0,"budget:1","termination:1")

def test_independent_proven_parallel_safe_nodes_share_one_batch():
    a=make_node("node:a",read=("account:1",),write=("account:balance:a",))
    b=make_node("node:b",read=("account:1",),write=("account:balance:b",))
    plan=ThinkGraphPlanner(operation_registry=registry_for((a,b))).plan(graph((a,b)),now=NOW)
    assert plan.status is PlanStatus.ACCEPTED
    assert plan.plan.waves[0].parallel_batches==( ("node:a","node:b"), )
    assert len(plan.plan.plan_digest)==64

def test_parallel_safe_claim_does_not_override_read_write_conflict():
    a=make_node("node:a",read=("account:1",),write=("account:balance",))
    b=make_node("node:b",read=("account:1",),write=("account:balance",))
    plan=ThinkGraphPlanner(operation_registry=registry_for((a,b))).plan(graph((a,b)),now=NOW)
    assert plan.status is PlanStatus.ACCEPTED
    assert plan.plan.waves[0].parallel_batches==( ("node:a",),("node:b",) )

def test_dependency_edges_create_distinct_topological_waves():
    a=make_node("node:a",parallel=False)
    b=make_node("node:b",parallel=False)
    plan=ThinkGraphPlanner(operation_registry=registry_for((a,b))).plan(
        graph((a,b),(("node:a","node:b"),)),now=NOW)
    assert plan.status is PlanStatus.ACCEPTED
    assert plan.plan.node_order==("node:a","node:b")
    assert tuple(w.depth for w in plan.plan.waves)==(0,1)

def test_join_requires_explicit_merge_policy_reference():
    a=make_node("node:a");b=make_node("node:b");c=make_node("node:c")
    plan=ThinkGraphPlanner(operation_registry=registry_for((a,b,c))).plan(
        graph((a,b,c),(("node:a","node:c"),("node:b","node:c"))),now=NOW)
    assert plan.status is PlanStatus.REJECTED
    assert "THINK_GRAPH_MERGE_POLICY_REQUIRED" in plan.issues

def test_unregistered_operation_definition_blocks_graph_plan():
    a=make_node("node:a");b=make_node("node:b")
    plan=ThinkGraphPlanner(operation_registry=registry_for((a,))).plan(graph((a,b)),now=NOW)
    assert plan.status is PlanStatus.REJECTED
    assert any(x.startswith("THINK_GRAPH_OPERATION_NOT_TRUSTED:node:b") for x in plan.issues)

def test_independent_checker_divergence_blocks_graph_plan():
    class Divergent:
        def verify(self,node):
            return replace(validate_nmind(node),verdict=Verdict.REJECTED)
    a=make_node("node:a")
    plan=ThinkGraphPlanner(operation_registry=registry_for((a,)),
        independent_checker=Divergent()).plan(graph((a,)),now=NOW)
    assert plan.status is PlanStatus.REJECTED
    assert "THINK_GRAPH_CHECKER_DIVERGENCE:node:a" in plan.issues

def test_missing_registry_and_malformed_graph_fail_closed():
    a=make_node("node:a")
    missing=ThinkGraphPlanner(operation_registry=None).plan(graph((a,)),now=NOW)
    assert missing.status is PlanStatus.UNRESOLVED
    cycle=ThinkGraphPlanner(operation_registry=registry_for((a,))).plan(
        graph((a,),(("node:a","node:a"),)),now=NOW)
    assert cycle.status is PlanStatus.REJECTED
