from dataclasses import replace
import pytest
from lcse_nextgen import OperationFootprint,OperationLawProfile,SideEffectClass,ThinkGraph,schedule_think_graph
from test_kernel import sample
def node(name,reads,writes,effect=SideEffectClass.PURE):
 n=sample();law=OperationLawProfile(parallel_safe=True,deterministic=True,proof_refs=("proof:parallel-safe",))
 foot=OperationFootprint(tuple(reads),tuple(writes),effect,idempotency_scope="tenant-a" if effect is SideEffectClass.IDEMPOTENT else "",idempotency_key_ref=f"key:{name}" if effect is SideEffectClass.IDEMPOTENT else "")
 return replace(n,nmind_id=name,operation=replace(n.operation,operation_id="operation:"+name,law_profile=law,footprint=foot,resource_cost_ref="cost-model:v1"))
def test_disjoint_parallel_safe_nodes_share_batch():
 a=node("a",("s1",),("s2",));b=node("b",("s3",),("s4",))
 g=ThinkGraph("g",(a,b),(),resource_budget_ref="budget",termination_condition_ref="term")
 assert schedule_think_graph(g,max_parallelism=2,resource_costs={"a":1,"b":1},max_resource_units=2,verified_parallel_operation_ids=(a.operation.operation_id,b.operation.operation_id))==(("a","b"),)
def test_read_write_conflict_forces_serial():
 a=node("a",("x",),("y",));b=node("b",("y",),("z",))
 g=ThinkGraph("g",(a,b),(),resource_budget_ref="budget",termination_condition_ref="term")
 assert schedule_think_graph(g,max_parallelism=2,resource_costs={"a":1,"b":1},max_resource_units=2,verified_parallel_operation_ids=(a.operation.operation_id,b.operation.operation_id))==(("a",),("b",))
def test_noncompensatable_effect_is_not_parallelized():
 a=node("a",("x",),("y",),SideEffectClass.NON_COMPENSATABLE);b=node("b",("p",),("q",))
 g=ThinkGraph("g",(a,b),(),resource_budget_ref="budget",termination_condition_ref="term")
 assert schedule_think_graph(g,max_parallelism=2,resource_costs={"a":1,"b":1},max_resource_units=2)==(("a",),("b",))
def test_dependencies_are_respected():
 a=node("a",("x",),("y",));b=node("b",("p",),("q",))
 g=ThinkGraph("g",(a,b),(("a","b"),),resource_budget_ref="budget",termination_condition_ref="term")
 assert schedule_think_graph(g,max_parallelism=2,resource_costs={"a":1,"b":1},max_resource_units=2)==(("a",),("b",))
def test_parallelism_requires_explicit_resource_budget():
 g=ThinkGraph("g",(node("a",(),()),),(),resource_budget_ref="budget",termination_condition_ref="term")
 with pytest.raises(ValueError,match="RESOURCE_BUDGET_REQUIRED"):schedule_think_graph(g,max_parallelism=2)


def test_think_graph_cannot_cross_tenant_scope_implicitly():
 a=node("a",(),()); b0=node("b",(),()); b=replace(b0,operation=replace(b0.operation,scope_id="tenant-b"))
 g=ThinkGraph("g",(a,b),(),resource_budget_ref="budget",termination_condition_ref="term")
 with pytest.raises(ValueError,match="THINK_GRAPH_SCOPE_MISMATCH"): schedule_think_graph(g)



def test_parallel_claims_are_serialized_without_verified_operation_ids():
 a=node("a",("s1",),("s2",));b=node("b",("s3",),("s4",))
 g=ThinkGraph("g",(a,b),(),resource_budget_ref="budget",termination_condition_ref="term")
 assert schedule_think_graph(g,max_parallelism=2,resource_costs={"a":1,"b":1},
     max_resource_units=2)==(("a",),("b",))
