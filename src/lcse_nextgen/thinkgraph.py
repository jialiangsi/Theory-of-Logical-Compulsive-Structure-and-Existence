"""ThinkGraph DAG planner with proof-gated parallel batching; never executes effects."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from datetime import datetime,timezone
from typing import Any

from .checker import IndependentStructuralChecker
from .eag_ps import digest
from .kernel import OperationValidation, validate_nmind, validate_think_graph
from .model import Nmind, OperationFootprint, ThinkGraph, Verdict
from .operations import OperationResolutionStatus
from .planning_contracts import (PlanContextStatus, PlanContextResolution, PlanContextResolver,
    ResourceBudgetSnapshot, TerminationSnapshot, validate_plan_context_snapshot)


class PlanStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True)
class PlanWave:
    depth: int
    parallel_batches: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class ExecutionPlan:
    graph_id: str
    node_order: tuple[str, ...]
    waves: tuple[PlanWave, ...]
    operation_snapshot_digests: tuple[tuple[str, str], ...]
    plan_context_digest: str
    resource_budget: ResourceBudgetSnapshot
    termination: TerminationSnapshot
    operation_costs: tuple[tuple[str, int], ...]
    merge_policy_refs: tuple[str, ...]
    resource_budget_ref: str
    termination_condition_ref: str
    iteration_limit: int
    plan_digest: str


@dataclass(frozen=True)
class PlanValidation:
    status: PlanStatus
    issues: tuple[str, ...]
    unresolved: tuple[str, ...]
    plan: ExecutionPlan | None

    @property
    def valid(self) -> bool:
        return self.status is PlanStatus.ACCEPTED and self.plan is not None


def _checker_equal(left: OperationValidation, right: OperationValidation) -> bool:
    return (
        left.verdict == right.verdict
        and left.failed_obligations == right.failed_obligations
        and left.unresolved_obligations == right.unresolved_obligations
        and left.conflict_obligations == right.conflict_obligations
        and left.output_structure_ids == right.output_structure_ids
        and left.scope_id == right.scope_id
        and left.semantic_version == right.semantic_version
    )


def _footprints_conflict(left: OperationFootprint, right: OperationFootprint) -> bool:
    left_reads, left_writes = set(left.read_set), set(left.write_set)
    right_reads, right_writes = set(right.read_set), set(right.write_set)
    return bool(
        left_writes.intersection(right_reads | right_writes)
        or right_writes.intersection(left_reads | left_writes)
    )


class ThinkGraphPlanner:
    def __init__(self, *, operation_registry: Any, context_resolver: PlanContextResolver | None,
                 independent_checker: Any | None = None):
        self.operation_registry = operation_registry
        self.context_resolver = context_resolver
        self.independent_checker = independent_checker or IndependentStructuralChecker()

    def plan(self, graph: ThinkGraph, *, now=None) -> PlanValidation:
        issues: list[str] = []
        unresolved: list[str] = []
        try:
            order = validate_think_graph(graph)
        except Exception as exc:
            return PlanValidation(PlanStatus.REJECTED,
                (str(exc) or "THINK_GRAPH_INVALID",), (), None)
        if self.operation_registry is None:
            return PlanValidation(PlanStatus.UNRESOLVED, (),
                ("THINK_GRAPH_OPERATION_REGISTRY_REQUIRED",), None)
        if self.context_resolver is None:
            return PlanValidation(PlanStatus.UNRESOLVED, (),
                ("THINK_GRAPH_CONTEXT_RESOLVER_REQUIRED",), None)
        timestamp = now or datetime.now(timezone.utc)
        if not isinstance(timestamp, datetime) or timestamp.tzinfo is None:
            return PlanValidation(PlanStatus.REJECTED, ("THINK_GRAPH_RESOLUTION_TIME_INVALID",), (), None)

        nodes = {node.nmind_id: node for node in graph.nodes}
        indegree = {node_id: 0 for node_id in nodes}
        successors = {node_id: [] for node_id in nodes}
        for source, target in graph.edges:
            indegree[target] += 1
            successors[source].append(target)
        if any(count > 1 for count in indegree.values()) and not graph.merge_policy_refs:
            issues.append("THINK_GRAPH_MERGE_POLICY_REQUIRED")
        scopes = {node.operation.scope_id for node in graph.nodes}
        if len(scopes) != 1:
            return PlanValidation(PlanStatus.REJECTED, ("THINK_GRAPH_SCOPE_MISMATCH",), (), None)
        scope_id = next(iter(scopes))
        try:
            context_resolution = self.context_resolver.resolve(graph, scope_id, now=timestamp)
        except Exception:
            return PlanValidation(PlanStatus.UNRESOLVED, (),
                ("THINK_GRAPH_CONTEXT_RESOLUTION_FAILURE",), None)
        if not isinstance(context_resolution, PlanContextResolution) or context_resolution.status is not PlanContextStatus.ACCEPTED:
            status = getattr(getattr(context_resolution, "status", None), "value", "INVALID")
            reason = tuple(getattr(context_resolution, "issues", ())) + tuple(getattr(context_resolution, "unresolved", ()))
            return PlanValidation(
                PlanStatus.REJECTED if getattr(context_resolution, "status", None) is PlanContextStatus.REJECTED else PlanStatus.UNRESOLVED,
                reason if getattr(context_resolution, "status", None) is PlanContextStatus.REJECTED else (),
                reason if getattr(context_resolution, "status", None) is not PlanContextStatus.REJECTED else (), None)
        context_snapshot = getattr(context_resolution, "snapshot", None)
        if not validate_plan_context_snapshot(context_snapshot):
            return PlanValidation(PlanStatus.REJECTED,
                ("THINK_GRAPH_CONTEXT_SNAPSHOT_INVALID",), (), None)
        budget = context_snapshot.resource_budget
        termination = context_snapshot.termination
        if (budget.scope_id != scope_id or termination.scope_id != scope_id
            or budget.budget_ref != graph.resource_budget_ref
            or termination.condition_ref != graph.termination_condition_ref
            or context_snapshot.merge_policy_refs != graph.merge_policy_refs):
            return PlanValidation(PlanStatus.REJECTED,
                ("THINK_GRAPH_CONTEXT_BINDING_MISMATCH",), (), None)
        if len(graph.nodes) > budget.max_nodes:
            return PlanValidation(PlanStatus.REJECTED,
                ("THINK_GRAPH_NODE_BUDGET_EXCEEDED",), (), None)
        if graph.iteration_limit > min(budget.max_iterations, termination.max_iterations):
            return PlanValidation(PlanStatus.REJECTED,
                ("THINK_GRAPH_ITERATION_BUDGET_EXCEEDED",), (), None)
        operation_costs = context_snapshot.operation_costs
        cost_map = dict(operation_costs)
        if set(cost_map) != set(nodes):
            return PlanValidation(PlanStatus.REJECTED,
                ("THINK_GRAPH_OPERATION_COST_COVERAGE_INVALID",), (), None)
        if sum(cost_map.values()) > budget.max_cost_units:
            return PlanValidation(PlanStatus.REJECTED,
                ("THINK_GRAPH_COST_BUDGET_EXCEEDED",), (), None)

        node_depth: dict[str, int] = {node_id: 0 for node_id in nodes}
        for node_id in order:
            for successor in successors[node_id]:
                node_depth[successor] = max(node_depth[successor], node_depth[node_id] + 1)

        snapshot_digests: list[tuple[str, str]] = []
        for node_id in order:
            node = nodes[node_id]
            primary = validate_nmind(node)
            try:
                independent = self.independent_checker.verify(node)
            except Exception:
                unresolved.append("THINK_GRAPH_INDEPENDENT_CHECKER_FAILURE:" + node_id)
                continue
            if not isinstance(independent, OperationValidation):
                unresolved.append("THINK_GRAPH_INDEPENDENT_CHECKER_RESULT_INVALID:" + node_id)
                continue
            if not _checker_equal(primary, independent):
                issues.append("THINK_GRAPH_CHECKER_DIVERGENCE:" + node_id)
            if primary.verdict is Verdict.REJECTED or independent.verdict is Verdict.REJECTED:
                issues.append("THINK_GRAPH_NODE_REJECTED:" + node_id)
            elif primary.verdict is not Verdict.ACCEPT_CANDIDATE or independent.verdict is not Verdict.ACCEPT_CANDIDATE:
                unresolved.append("THINK_GRAPH_NODE_NOT_ACCEPTED:" + node_id)

            try:
                resolution = self.operation_registry.resolve(
                    node.operation.operation_id, node.operation.semantic_version,
                    node.operation.scope_id, now=timestamp)
            except Exception:
                unresolved.append("THINK_GRAPH_OPERATION_RESOLUTION_FAILURE:" + node_id)
                continue
            if getattr(resolution, "status", None) is not OperationResolutionStatus.ACCEPTED:
                status = getattr(getattr(resolution, "status", None), "value", "INVALID")
                reason = getattr(resolution, "reason", "") or status
                code = "THINK_GRAPH_OPERATION_NOT_TRUSTED:" + node_id + ":" + reason
                if getattr(resolution, "status", None) is OperationResolutionStatus.UNRESOLVED:
                    unresolved.append(code)
                else:
                    issues.append(code)
                continue
            if resolution.record is None or resolution.record.operation != node.operation:
                issues.append("THINK_GRAPH_OPERATION_CONTRACT_MISMATCH:" + node_id)
                continue
            if not isinstance(resolution.snapshot_digest,str) or len(resolution.snapshot_digest)!=64 or any(
                ch not in "0123456789abcdef" for ch in resolution.snapshot_digest):
                issues.append("THINK_GRAPH_OPERATION_SNAPSHOT_DIGEST_INVALID:" + node_id)
                continue
            snapshot_digests.append((node_id, resolution.snapshot_digest))

        if issues or unresolved:
            status = PlanStatus.REJECTED if issues else PlanStatus.UNRESOLVED
            return PlanValidation(status, tuple(sorted(set(issues))),
                tuple(sorted(set(unresolved))), None)

        waves: list[PlanWave] = []
        for depth in sorted(set(node_depth.values())):
            level_nodes = sorted(node_id for node_id, value in node_depth.items() if value == depth)
            batches: list[list[str]] = []
            for node_id in level_nodes:
                node = nodes[node_id]
                if not node.operation.law_profile.parallel_safe:
                    batches.append([node_id])
                    continue
                placed = False
                for batch in batches:
                    if all(nodes[existing].operation.law_profile.parallel_safe
                        and not _footprints_conflict(node.operation.footprint,
                            nodes[existing].operation.footprint) for existing in batch):
                        batch.append(node_id)
                        placed = True
                        break
                if not placed:
                    batches.append([node_id])
            waves.append(PlanWave(depth, tuple(tuple(batch) for batch in batches)))

        max_parallelism = budget.max_parallelism
        bounded_waves = []
        for wave in waves:
            bounded_batches = []
            for batch in wave.parallel_batches:
                for offset in range(0, len(batch), max_parallelism):
                    bounded_batches.append(tuple(batch[offset:offset+max_parallelism]))
            bounded_waves.append(PlanWave(wave.depth, tuple(bounded_batches)))
        waves = bounded_waves
        plan_body = {
            "graph_id": graph.graph_id, "node_order": list(order),
            "plan_context_digest": context_snapshot.snapshot_digest,
            "resource_budget": asdict(context_snapshot.resource_budget),
            "termination": asdict(context_snapshot.termination),
            "operation_costs": [list(x) for x in operation_costs],
            "waves": [{"depth": wave.depth, "parallel_batches":[list(x) for x in wave.parallel_batches]} for wave in waves],
            "operation_snapshot_digests": [list(x) for x in sorted(snapshot_digests)],
            "merge_policy_refs": list(graph.merge_policy_refs),
            "resource_budget_ref": graph.resource_budget_ref,
            "termination_condition_ref": graph.termination_condition_ref,
            "iteration_limit": graph.iteration_limit,
        }
        plan = ExecutionPlan(graph.graph_id, order, tuple(waves), tuple(sorted(snapshot_digests)),
            context_snapshot.snapshot_digest, budget, termination, operation_costs,
            graph.merge_policy_refs, graph.resource_budget_ref, graph.termination_condition_ref,
            graph.iteration_limit, digest(plan_body))
        return PlanValidation(PlanStatus.ACCEPTED, (), (), plan)
