"""ThinkGraph scheduler that never assumes unproven parallelism."""
from __future__ import annotations
from .kernel import validate_think_graph
from .model import SideEffectClass,ThinkGraph
def _parallel_eligible(node):
 law=node.operation.law_profile;foot=node.operation.footprint
 if not(law.parallel_safe and law.deterministic and law.proof_refs):return False
 if foot.side_effect_class is SideEffectClass.PURE:return True
 if foot.side_effect_class is SideEffectClass.IDEMPOTENT:return law.idempotent and bool(foot.idempotency_scope) and bool(foot.idempotency_key_ref)
 return False
def _footprints_disjoint(left,right):
 a=left.operation.footprint;b=right.operation.footprint
 return not(set(a.write_set)&(set(b.read_set)|set(b.write_set)) or set(b.write_set)&(set(a.read_set)|set(a.write_set)))
def schedule_think_graph(graph:ThinkGraph,*,max_parallelism:int=1,resource_costs:dict[str,int]|None=None,max_resource_units:int|None=None)->tuple[tuple[str,...],...]:
 """Return deterministic batches. Batches are proposals, not execution authorization."""
 if type(max_parallelism)is not int or max_parallelism<1:raise ValueError("SCHEDULER_INVALID_PARALLELISM")
 if max_parallelism>1 and (resource_costs is None or type(max_resource_units)is not int or max_resource_units<1):
  raise ValueError("SCHEDULER_RESOURCE_BUDGET_REQUIRED_FOR_PARALLELISM")
 order=validate_think_graph(graph);by_id={n.nmind_id:n for n in graph.nodes}
 preds={i:set() for i in order}
 for a,b in graph.edges:preds[b].add(a)
 completed=set();batches=[]
 while len(completed)<len(order):
  ready=[i for i in order if i not in completed and preds[i].issubset(completed)]
  if not ready:raise ValueError("SCHEDULER_NO_READY_NODE")
  first=ready[0];batch=[first]
  if max_parallelism>1 and _parallel_eligible(by_id[first]):
   cost=resource_costs.get(first)
   if type(cost)is int and cost>0 and cost<=max_resource_units:
    used=cost
    for candidate in ready[1:]:
     if len(batch)>=max_parallelism:break
     other=by_id[candidate];other_cost=resource_costs.get(candidate)
     if type(other_cost)is not int or other_cost<=0 or used+other_cost>max_resource_units:continue
     if not _parallel_eligible(other):continue
     if all(_footprints_disjoint(by_id[current],other) for current in batch):
      batch.append(candidate);used+=other_cost
  batches.append(tuple(batch));completed.update(batch)
 return tuple(batches)
