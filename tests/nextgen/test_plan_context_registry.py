from dataclasses import replace
from datetime import datetime,timedelta,timezone

import pytest

from lcse_nextgen.model import OperationFootprint,OperationLawProfile,ThinkGraph
from lcse_nextgen.operations import HMACOperationAuthorityVerifier,OperationDefinitionRecord,OperationRegistry
from lcse_nextgen.planning_contracts import PlanContextStatus,ResourceBudgetSnapshot,TerminationSnapshot
from lcse_nextgen.plan_context_registry import (
    HMACPlanContextAuthorityVerifier,PlanContextDefinitionRecord,PlanContextRegistry,
)
from lcse_nextgen.thinkgraph import PlanStatus,ThinkGraphPlanner
from test_kernel import sample

NOW=datetime.now(timezone.utc)
VERIFIER=HMACPlanContextAuthorityVerifier(b"plan-context-authority-key-at-least-32-bytes!!","plan-context:v1")
OP_VERIFIER=HMACOperationAuthorityVerifier(b"plan-context-operation-key-at-least-32-bytes!!","plan-context-op:v1")

def make_node(node_id="node:1",resource_cost_ref="resource:plan"):
    node=replace(sample(),nmind_id=node_id)
    operation=replace(node.operation,operation_id="operation:"+node_id,
        resource_cost_ref=resource_cost_ref,
        law_profile=OperationLawProfile(),
        footprint=OperationFootprint())
    return replace(node,operation=operation)

def make_graph(nodes,*,merge=()):
    return ThinkGraph("graph:plan-context",tuple(nodes),(),tuple(merge),0,"budget:plan","termination:plan")

def make_record(*,effective=None,expires=None,merge=("merge:union",),costs=(("resource:plan",2),)):
    budget=ResourceBudgetSnapshot("budget:plan","tenant-a",10,4,10,60000,20,"budget:1.0")
    termination=TerminationSnapshot("termination:plan","tenant-a",10,"proof:termination","termination:1.0")
    return PlanContextDefinitionRecord(budget,termination,merge,costs,"issuer:plan","role:planner",
        "approval:plan","source:plan","a"*64,(NOW-timedelta(minutes=2)).isoformat(),
        effective or (NOW-timedelta(minutes=1)).isoformat(),
        expires or (NOW+timedelta(hours=1)).isoformat())

def sign(record,expires=None):
    return VERIFIER.sign(record,issued_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=expires or (NOW+timedelta(hours=1)).isoformat())

def registry(record=None):
    r=PlanContextRegistry(VERIFIER);item=record or make_record()
    r.register(item,sign(item),now=NOW)
    return r

def operation_registry(nodes):
    r=OperationRegistry(OP_VERIFIER)
    for node in nodes:
        now=NOW
        record=OperationDefinitionRecord(node.operation,"issuer:operation","role:operations",
            "approval:"+node.nmind_id,"source:"+node.nmind_id,"b"*64,
            (now-timedelta(minutes=2)).isoformat(),(now-timedelta(minutes=1)).isoformat(),
            (now+timedelta(hours=1)).isoformat())
        receipt=OP_VERIFIER.sign(record,action="PUBLISH",
            issued_at=(now-timedelta(minutes=1)).isoformat(),
            expires_at=(now+timedelta(hours=1)).isoformat())
        r.register(record,receipt,now=now)
    return r

def test_signed_plan_context_registry_resolves_budget_merge_termination_and_costs():
    node=make_node()
    context=registry()
    result=context.resolve(make_graph((node,),merge=("merge:union",)),"tenant-a",now=NOW)
    assert result.status is PlanContextStatus.ACCEPTED
    assert result.snapshot.operation_costs==(("node:1",2),)
    assert len(result.snapshot.snapshot_digest)==64

def test_plan_context_registry_rejects_forged_publication_and_scope_mismatch():
    item=make_record();r=PlanContextRegistry(VERIFIER)
    with pytest.raises(ValueError,match="PUBLICATION_ATTESTATION_INVALID"):
        r.register(item,replace(sign(item),signature="0"*64),now=NOW)
    context=registry()
    result=context.resolve(make_graph((make_node(),)),"tenant-b",now=NOW)
    assert result.status is PlanContextStatus.REJECTED
    assert "PLAN_CONTEXT_NOT_FOUND" in result.issues

def test_plan_context_registry_rejects_unregistered_merge_policy_and_unknown_cost():
    context=registry(make_record(merge=("merge:union",)))
    result=context.resolve(make_graph((make_node(),),merge=("merge:custom",)),"tenant-a",now=NOW)
    assert result.status is PlanContextStatus.REJECTED
    assert "PLAN_CONTEXT_MERGE_POLICY_NOT_REGISTERED" in result.issues
    result=context.resolve(make_graph((make_node(resource_cost_ref="resource:unknown"),)),"tenant-a",now=NOW)
    assert result.status is PlanContextStatus.UNRESOLVED
    assert any(x.startswith("PLAN_CONTEXT_OPERATION_COST_UNRESOLVED:") for x in result.unresolved)

def test_plan_context_registry_respects_future_and_expired_effective_windows():
    future=make_record(effective=(NOW+timedelta(hours=1)).isoformat(),
        expires=(NOW+timedelta(hours=2)).isoformat())
    r=PlanContextRegistry(VERIFIER);r.register(future,sign(future),now=NOW)
    assert r.resolve(make_graph((make_node(),)),"tenant-a",now=NOW).status is PlanContextStatus.UNRESOLVED
    expired=make_record(expires=(NOW+timedelta(minutes=1)).isoformat())
    r2=PlanContextRegistry(VERIFIER);r2.register(expired,sign(expired),now=NOW)
    result=r2.resolve(make_graph((make_node(),)),"tenant-a",now=NOW+timedelta(minutes=2))
    assert result.status is PlanContextStatus.REJECTED
    assert "PLAN_CONTEXT_EXPIRED" in result.issues

def test_thinkgraph_planner_integrates_signed_plan_context_registry():
    node=make_node()
    context=registry(make_record(merge=(),costs=(("resource:plan",2),)))
    planner=ThinkGraphPlanner(operation_registry=operation_registry((node,)),context_resolver=context)
    result=planner.plan(make_graph((node,)),now=NOW)
    assert result.status is PlanStatus.ACCEPTED
    assert result.plan.operation_costs==(("node:1",2),)
    assert result.plan.resource_budget.max_cost_units==20
