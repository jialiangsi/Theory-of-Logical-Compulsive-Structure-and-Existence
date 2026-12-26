"""Typed local-application closure contracts for open-domain computation.

Application closure is task-local obligation accounting, not global-universe
reconstruction. A closed result may truthfully report UNKNOWN, CONFLICT,
OUT_OF_SCOPE, RESOURCE_LIMIT or UNDECIDABLE.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Iterable

from .eag_ps import digest


class ClosureDimension(str, Enum):
    TARGET = "TARGET"
    SCOPE = "SCOPE"
    STRUCTURE_IDENTITY = "STRUCTURE_IDENTITY"
    STRUCTURAL_INFORMATION = "STRUCTURAL_INFORMATION"
    RELATION = "RELATION"
    OPERATION = "OPERATION"
    EVIDENCE = "EVIDENCE"
    PROOF = "PROOF"
    PRESENTATION = "PRESENTATION"
    CHANGE_POLICY = "CHANGE_POLICY"
    EXECUTION = "EXECUTION"


class ObligationStatus(str, Enum):
    SATISFIED = "SATISFIED"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"
    INVALID = "INVALID"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    RESOURCE_LIMIT = "RESOURCE_LIMIT"
    UNDECIDABLE = "UNDECIDABLE"
    NOT_REQUIRED = "NOT_REQUIRED"


class OutsideScopePolicy(str, Enum):
    REPORT_OUT_OF_SCOPE = "REPORT_OUT_OF_SCOPE"
    REQUEST_SCOPE_EXPANSION = "REQUEST_SCOPE_EXPANSION"
    REJECT_OUT_OF_SCOPE = "REJECT_OUT_OF_SCOPE"


class ApplicationClosureStatus(str, Enum):
    CLOSED_SUCCESS = "CLOSED_SUCCESS"
    CLOSED_WITH_UNKNOWN = "CLOSED_WITH_UNKNOWN"
    CLOSED_WITH_CONFLICT = "CLOSED_WITH_CONFLICT"
    CLOSED_OUT_OF_SCOPE = "CLOSED_OUT_OF_SCOPE"
    CLOSED_RESOURCE_LIMIT = "CLOSED_RESOURCE_LIMIT"
    CLOSED_UNDECIDABLE = "CLOSED_UNDECIDABLE"
    CLOSED_INVALID = "CLOSED_INVALID"
    NOT_CLOSED_MISSING_OBLIGATIONS = "NOT_CLOSED_MISSING_OBLIGATIONS"
    INVALID_CONTRACT = "INVALID_CONTRACT"


@dataclass(frozen=True)
class LocalApplicationClosureContract:
    contract_ref: str
    request_ref: str
    scope_id: str
    scope_digest: str
    target_contract_digest: str
    required_dimensions: tuple[ClosureDimension, ...]
    outside_scope_policy: OutsideScopePolicy = OutsideScopePolicy.REPORT_OUT_OF_SCOPE
    execution_required: bool = False
    version: str = "LCSE-LOCAL-APPLICATION-CLOSURE/1.0.0"

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        for name, value in (
            ("contract_ref", self.contract_ref),
            ("request_ref", self.request_ref),
            ("scope_id", self.scope_id),
            ("version", self.version),
        ):
            if not isinstance(value, str) or not value.strip():
                issues.append("APPLICATION_CLOSURE_" + name.upper() + "_REQUIRED")
        for name, value in (
            ("scope_digest", self.scope_digest),
            ("target_contract_digest", self.target_contract_digest),
        ):
            if (not isinstance(value, str) or len(value) != 64
                or any(ch not in "0123456789abcdef" for ch in value)):
                issues.append("APPLICATION_CLOSURE_" + name.upper() + "_INVALID")
        if not isinstance(self.required_dimensions, tuple) or not self.required_dimensions:
            issues.append("APPLICATION_CLOSURE_REQUIRED_DIMENSIONS_INVALID")
        else:
            if any(not isinstance(item, ClosureDimension) for item in self.required_dimensions):
                issues.append("APPLICATION_CLOSURE_REQUIRED_DIMENSION_TYPE_INVALID")
            elif len(set(self.required_dimensions)) != len(self.required_dimensions):
                issues.append("APPLICATION_CLOSURE_REQUIRED_DIMENSION_DUPLICATE")
            else:
                required = set(self.required_dimensions)
                for mandatory in (ClosureDimension.TARGET, ClosureDimension.SCOPE,
                                  ClosureDimension.PRESENTATION):
                    if mandatory not in required:
                        issues.append("APPLICATION_CLOSURE_MANDATORY_DIMENSION_MISSING:" + mandatory.value)
                if self.execution_required and ClosureDimension.EXECUTION not in required:
                    issues.append("APPLICATION_CLOSURE_EXECUTION_DIMENSION_REQUIRED")
        if not isinstance(self.outside_scope_policy, OutsideScopePolicy):
            issues.append("APPLICATION_CLOSURE_OUTSIDE_SCOPE_POLICY_INVALID")
        if type(self.execution_required) is not bool:
            issues.append("APPLICATION_CLOSURE_EXECUTION_REQUIRED_INVALID")
        return tuple(sorted(set(issues)))

    @property
    def contract_digest(self) -> str:
        issues = self.validate()
        if issues:
            raise ValueError("|".join(issues))
        body = asdict(self)
        body["required_dimensions"] = tuple(sorted(item.value for item in self.required_dimensions))
        body["outside_scope_policy"] = self.outside_scope_policy.value
        return digest(body)


@dataclass(frozen=True)
class ClosureObligation:
    obligation_ref: str
    dimension: ClosureDimension
    status: ObligationStatus
    required: bool = True
    depends_on: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()
    reason_code: str = ""

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if not isinstance(self.obligation_ref, str) or not self.obligation_ref.strip():
            issues.append("APPLICATION_CLOSURE_OBLIGATION_REF_REQUIRED")
        if not isinstance(self.dimension, ClosureDimension):
            issues.append("APPLICATION_CLOSURE_OBLIGATION_DIMENSION_INVALID")
        if not isinstance(self.status, ObligationStatus):
            issues.append("APPLICATION_CLOSURE_OBLIGATION_STATUS_INVALID")
        if type(self.required) is not bool:
            issues.append("APPLICATION_CLOSURE_OBLIGATION_REQUIRED_FLAG_INVALID")
        for name, values in (("depends_on", self.depends_on), ("evidence_refs", self.evidence_refs)):
            if not isinstance(values, tuple) or any(not isinstance(item, str) or not item.strip() for item in values):
                issues.append("APPLICATION_CLOSURE_" + name.upper() + "_INVALID")
            elif len(set(values)) != len(values):
                issues.append("APPLICATION_CLOSURE_" + name.upper() + "_DUPLICATE")
            elif tuple(sorted(values)) != values:
                issues.append("APPLICATION_CLOSURE_" + name.upper() + "_NOT_CANONICAL")
        if self.required and self.status is ObligationStatus.NOT_REQUIRED:
            issues.append("REQUIRED_APPLICATION_OBLIGATION_CANNOT_BE_NOT_REQUIRED")
        if not self.required and self.status is not ObligationStatus.NOT_REQUIRED:
            issues.append("OPTIONAL_APPLICATION_OBLIGATION_MUST_BE_NOT_REQUIRED")
        if not isinstance(self.reason_code, str):
            issues.append("APPLICATION_CLOSURE_REASON_CODE_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class LocalApplicationClosureResult:
    contract_ref: str
    contract_digest: str
    scope_digest: str
    status: ApplicationClosureStatus
    application_closed: bool
    deterministic_closed: bool
    required_obligation_count: int
    satisfied_refs: tuple[str, ...]
    unknown_refs: tuple[str, ...]
    conflict_refs: tuple[str, ...]
    invalid_refs: tuple[str, ...]
    out_of_scope_refs: tuple[str, ...]
    resource_limit_refs: tuple[str, ...]
    undecidable_refs: tuple[str, ...]
    missing_dimensions: tuple[str, ...]
    issues: tuple[str, ...]
    outcome_digest: str


def _has_cycle(obligations: dict[str, ClosureObligation]) -> bool:
    """Detect cycles iteratively so adversarially deep graphs cannot exhaust recursion."""
    indegree = {ref: 0 for ref in obligations}
    dependents: dict[str, list[str]] = {ref: [] for ref in obligations}
    for ref, item in obligations.items():
        for dependency_ref in item.depends_on:
            if dependency_ref in obligations:
                indegree[ref] += 1
                dependents[dependency_ref].append(ref)
    ready = sorted(ref for ref, degree in indegree.items() if degree == 0)
    visited = 0
    while ready:
        ref = ready.pop()
        visited += 1
        for dependent in dependents[ref]:
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                ready.append(dependent)
    return visited != len(obligations)


def _invalid_result(contract: LocalApplicationClosureContract, issues: tuple[str, ...]) -> LocalApplicationClosureResult:
    body = {"contract_ref": contract.contract_ref if isinstance(contract.contract_ref, str) else "",
            "issues": issues, "status": ApplicationClosureStatus.INVALID_CONTRACT.value}
    return LocalApplicationClosureResult(
        body["contract_ref"], "", contract.scope_digest if isinstance(contract.scope_digest, str) else "",
        ApplicationClosureStatus.INVALID_CONTRACT, False, False, 0, (), (), (), (), (), (), (),
        (), issues, digest(body),
    )


def evaluate_local_application_closure(
    contract: LocalApplicationClosureContract,
    obligations: Iterable[ClosureObligation],
) -> LocalApplicationClosureResult:
    """Evaluate whether all task-required local obligations have explicit outcomes.

    Unsupported obligations outside the task dependency closure are represented
    as optional NOT_REQUIRED records and do not block this task. Required
    UNKNOWN/CONFLICT/OUT_OF_SCOPE/RESOURCE_LIMIT/UNDECIDABLE records close the
    handling boundary but do not create deterministic success.
    """
    if not isinstance(contract, LocalApplicationClosureContract):
        raise TypeError("APPLICATION_CLOSURE_CONTRACT_TYPE_INVALID")
    issues = list(contract.validate())
    try:
        items = tuple(obligations)
    except TypeError:
        items = ()
        issues.append("APPLICATION_CLOSURE_OBLIGATION_COLLECTION_INVALID")
    if any(not isinstance(item, ClosureObligation) for item in items):
        issues.append("APPLICATION_CLOSURE_OBLIGATION_RECORD_TYPE_INVALID")
    for item in items:
        if isinstance(item, ClosureObligation):
            issues.extend(item.validate())
    refs = [item.obligation_ref for item in items if isinstance(item, ClosureObligation)]
    if len(refs) != len(set(refs)):
        issues.append("APPLICATION_CLOSURE_OBLIGATION_REF_DUPLICATE")
    if issues:
        return _invalid_result(contract, tuple(sorted(set(issues))))

    by_ref = {item.obligation_ref: item for item in items}
    required = {item.obligation_ref: item for item in items if item.required}
    required_dimensions = set(contract.required_dimensions)
    present_dimensions = {item.dimension for item in required.values()}
    missing_dimensions = tuple(sorted(item.value for item in required_dimensions - present_dimensions))

    # Only required obligations form the task dependency closure. Optional
    # NOT_REQUIRED records are metadata, not hidden global work to be closed.
    for item in required.values():
        for dependency_ref in item.depends_on:
            if dependency_ref not in by_ref:
                issues.append("APPLICATION_CLOSURE_DEPENDENCY_MISSING:" + item.obligation_ref + ":" + dependency_ref)
            elif not by_ref[dependency_ref].required:
                issues.append("APPLICATION_CLOSURE_REQUIRED_OBLIGATION_DEPENDS_ON_OPTIONAL:" + item.obligation_ref)
            elif by_ref[dependency_ref].status is ObligationStatus.NOT_REQUIRED:
                issues.append("APPLICATION_CLOSURE_DEPENDENCY_NOT_REQUIRED:" + dependency_ref)
    if not issues and _has_cycle(required):
        issues.append("APPLICATION_CLOSURE_DEPENDENCY_CYCLE")
    for item in required.values():
        if item.status is ObligationStatus.SATISFIED and all(
            ref in by_ref for ref in item.depends_on
        ) and any(
            by_ref[ref].status is not ObligationStatus.SATISFIED for ref in item.depends_on
        ):
            issues.append("SATISFIED_OBLIGATION_HAS_UNSATISFIED_DEPENDENCY:" + item.obligation_ref)
    if issues:
        return _invalid_result(contract, tuple(sorted(set(issues))))

    def refs_for(status: ObligationStatus) -> tuple[str, ...]:
        return tuple(sorted(ref for ref, item in required.items() if item.status is status))

    satisfied = refs_for(ObligationStatus.SATISFIED)
    unknown = refs_for(ObligationStatus.UNKNOWN)
    conflicts = refs_for(ObligationStatus.CONFLICT)
    invalid = refs_for(ObligationStatus.INVALID)
    out_of_scope = refs_for(ObligationStatus.OUT_OF_SCOPE)
    resource = refs_for(ObligationStatus.RESOURCE_LIMIT)
    undecidable = refs_for(ObligationStatus.UNDECIDABLE)

    application_closed = not missing_dimensions
    if not application_closed:
        status = ApplicationClosureStatus.NOT_CLOSED_MISSING_OBLIGATIONS
    elif invalid:
        status = ApplicationClosureStatus.CLOSED_INVALID
    elif conflicts:
        status = ApplicationClosureStatus.CLOSED_WITH_CONFLICT
    elif unknown:
        status = ApplicationClosureStatus.CLOSED_WITH_UNKNOWN
    elif out_of_scope:
        status = ApplicationClosureStatus.CLOSED_OUT_OF_SCOPE
    elif resource:
        status = ApplicationClosureStatus.CLOSED_RESOURCE_LIMIT
    elif undecidable:
        status = ApplicationClosureStatus.CLOSED_UNDECIDABLE
    else:
        status = ApplicationClosureStatus.CLOSED_SUCCESS

    deterministic = application_closed and status is ApplicationClosureStatus.CLOSED_SUCCESS
    body = {
        "contract_digest": contract.contract_digest,
        "status": status.value,
        "application_closed": application_closed,
        "deterministic_closed": deterministic,
        "required_obligations": sorted(required),
        "satisfied": satisfied, "unknown": unknown, "conflicts": conflicts,
        "invalid": invalid, "out_of_scope": out_of_scope,
        "resource_limit": resource, "undecidable": undecidable,
        "missing_dimensions": missing_dimensions,
        "outside_scope_policy": contract.outside_scope_policy.value,
    }
    return LocalApplicationClosureResult(
        contract.contract_ref, contract.contract_digest, contract.scope_digest, status,
        application_closed, deterministic, len(required), satisfied, unknown, conflicts,
        invalid, out_of_scope, resource, undecidable, missing_dimensions, (),
        digest(body),
    )
