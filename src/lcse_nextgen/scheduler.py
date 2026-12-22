"""ThinkGraph scheduler that requires externally verified operation laws."""
from __future__ import annotations

from .kernel import validate_think_graph
from .model import SideEffectClass, ThinkGraph


def _parallel_eligible(node, verified_parallel_operation_ids: frozenset[str]) -> bool:
    law = node.operation.law_profile
    footprint = node.operation.footprint
    if node.operation.operation_id not in verified_parallel_operation_ids:
        return False
    if not (law.parallel_safe and law.deterministic and law.proof_refs):
        return False
    if footprint.side_effect_class is SideEffectClass.PURE:
        return True
    if footprint.side_effect_class is SideEffectClass.IDEMPOTENT:
        return (
            law.idempotent
            and bool(footprint.idempotency_scope)
            and bool(footprint.idempotency_key_ref)
        )
    return False


def _footprints_disjoint(left, right) -> bool:
    a = left.operation.footprint
    b = right.operation.footprint
    return not (
        set(a.write_set) & (set(b.read_set) | set(b.write_set))
        or set(b.write_set) & (set(a.read_set) | set(a.write_set))
    )


def schedule_think_graph(
    graph: ThinkGraph,
    *,
    max_parallelism: int = 1,
    resource_costs: dict[str, int] | None = None,
    max_resource_units: int | None = None,
    verified_parallel_operation_ids: tuple[str, ...] = (),
) -> tuple[tuple[str, ...], ...]:
    """Return deterministic batches; parallel laws must be verified by a trusted caller."""
    if type(max_parallelism) is not int or max_parallelism < 1:
        raise ValueError("SCHEDULER_INVALID_PARALLELISM")
    if (
        not isinstance(verified_parallel_operation_ids, tuple)
        or any(not isinstance(item, str) or not item.strip() for item in verified_parallel_operation_ids)
        or len(set(verified_parallel_operation_ids)) != len(verified_parallel_operation_ids)
    ):
        raise ValueError("SCHEDULER_VERIFIED_OPERATION_SET_INVALID")
    verified = frozenset(verified_parallel_operation_ids)
    if max_parallelism > 1 and (
        resource_costs is None
        or type(max_resource_units) is not int
        or max_resource_units < 1
    ):
        raise ValueError("SCHEDULER_RESOURCE_BUDGET_REQUIRED_FOR_PARALLELISM")
    order = validate_think_graph(graph)
    by_id = {node.nmind_id: node for node in graph.nodes}
    predecessors = {node_id: set() for node_id in order}
    for source, target in graph.edges:
        predecessors[target].add(source)
    completed: set[str] = set()
    batches: list[tuple[str, ...]] = []
    while len(completed) < len(order):
        ready = [
            node_id for node_id in order
            if node_id not in completed and predecessors[node_id].issubset(completed)
        ]
        if not ready:
            raise ValueError("SCHEDULER_NO_READY_NODE")
        first = ready[0]
        batch = [first]
        if max_parallelism > 1 and _parallel_eligible(by_id[first], verified):
            cost = resource_costs.get(first)
            if type(cost) is int and 0 < cost <= max_resource_units:
                used = cost
                for candidate in ready[1:]:
                    if len(batch) >= max_parallelism:
                        break
                    other = by_id[candidate]
                    other_cost = resource_costs.get(candidate)
                    if type(other_cost) is not int or other_cost <= 0:
                        continue
                    if used + other_cost > max_resource_units:
                        continue
                    if not _parallel_eligible(other, verified):
                        continue
                    if all(_footprints_disjoint(by_id[current], other) for current in batch):
                        batch.append(candidate)
                        used += other_cost
        batches.append(tuple(batch))
        completed.update(batch)
    return tuple(batches)
