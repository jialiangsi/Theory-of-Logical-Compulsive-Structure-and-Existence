"""Trusted planning-contract interface for budgets, merge policies and termination."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from enum import Enum
from typing import Protocol

from .eag_ps import digest
from .model import ThinkGraph


class PlanContextStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True)
class ResourceBudgetSnapshot:
    budget_ref: str
    scope_id: str
    max_nodes: int
    max_parallelism: int
    max_iterations: int
    max_runtime_ms: int
    max_cost_units: int
    semantic_version: str


@dataclass(frozen=True)
class TerminationSnapshot:
    condition_ref: str
    scope_id: str
    max_iterations: int
    proof_ref: str
    semantic_version: str


@dataclass(frozen=True)
class PlanContextSnapshot:
    resource_budget: ResourceBudgetSnapshot
    termination: TerminationSnapshot
    merge_policy_refs: tuple[str, ...]
    snapshot_digest: str
    operation_costs: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True)
class PlanContextResolution:
    status: PlanContextStatus
    snapshot: PlanContextSnapshot | None
    issues: tuple[str, ...] = ()
    unresolved: tuple[str, ...] = ()


class PlanContextResolver(Protocol):
    def resolve(self, graph: ThinkGraph, scope_id: str, *, now: datetime) -> PlanContextResolution: ...


def plan_context_digest(resource_budget: ResourceBudgetSnapshot,
                        termination: TerminationSnapshot,
                        merge_policy_refs: tuple[str, ...],
                        operation_costs: tuple[tuple[str, int], ...] = ()) -> str:
    return digest({
        "resource_budget": asdict(resource_budget),
        "termination": asdict(termination),
        "merge_policy_refs": list(merge_policy_refs),
        "operation_costs": [list(x) for x in operation_costs],
    })


def validate_plan_context_snapshot(snapshot: PlanContextSnapshot) -> bool:
    if not isinstance(snapshot, PlanContextSnapshot):
        return False
    try:
        budget, termination = snapshot.resource_budget, snapshot.termination
        if not isinstance(budget, ResourceBudgetSnapshot) or not isinstance(termination, TerminationSnapshot):
            return False
        if any(not isinstance(x, str) or not x.strip() for x in (
            budget.budget_ref, budget.scope_id, budget.semantic_version,
            termination.condition_ref, termination.scope_id, termination.proof_ref,
            termination.semantic_version)):
            return False
        for value in (budget.max_nodes, budget.max_parallelism, budget.max_iterations,
            budget.max_runtime_ms, budget.max_cost_units, termination.max_iterations):
            if type(value) is not int or value < 0:
                return False
        if min(budget.max_nodes, budget.max_parallelism, budget.max_runtime_ms,
            budget.max_cost_units, termination.max_iterations) < 1:
            return False
        if not isinstance(snapshot.merge_policy_refs, tuple) or any(
            not isinstance(x, str) or not x.strip() for x in snapshot.merge_policy_refs
        ) or len(set(snapshot.merge_policy_refs)) != len(snapshot.merge_policy_refs):
            return False
        if not isinstance(snapshot.operation_costs, tuple) or any(
            not isinstance(x, tuple) or len(x)!=2 or not isinstance(x[0],str) or not x[0].strip()
            or type(x[1]) is not int or x[1] < 1 for x in snapshot.operation_costs
        ) or len({x[0] for x in snapshot.operation_costs}) != len(snapshot.operation_costs):
            return False
        expected = plan_context_digest(budget, termination, snapshot.merge_policy_refs, snapshot.operation_costs)
        return expected == snapshot.snapshot_digest
    except (TypeError, ValueError, AttributeError):
        return False
