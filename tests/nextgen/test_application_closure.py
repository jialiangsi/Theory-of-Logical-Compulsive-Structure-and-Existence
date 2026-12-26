from dataclasses import replace

import pytest

from lcse_nextgen.application_closure import (
    ApplicationClosureStatus,
    ClosureDimension,
    ClosureObligation,
    LocalApplicationClosureContract,
    ObligationStatus,
    OutsideScopePolicy,
    evaluate_local_application_closure,
)


def contract(**changes):
    base = LocalApplicationClosureContract(
        "closure:task-1", "request:1", "scope:1", "a" * 64, "b" * 64,
        (ClosureDimension.TARGET, ClosureDimension.SCOPE, ClosureDimension.PRESENTATION),
    )
    return replace(base, **changes)


def obligation(ref, dimension, status=ObligationStatus.SATISFIED, *, required=True, depends=()):
    return ClosureObligation(ref, dimension, status, required, tuple(sorted(depends)))


def minimum_obligations():
    return (
        obligation("target", ClosureDimension.TARGET),
        obligation("scope", ClosureDimension.SCOPE),
        obligation("presentation", ClosureDimension.PRESENTATION, depends=("target", "scope")),
    )


def test_local_application_closure_is_deterministic_for_frozen_satisfied_obligations():
    result = evaluate_local_application_closure(contract(), minimum_obligations())
    assert result.status is ApplicationClosureStatus.CLOSED_SUCCESS
    assert result.application_closed
    assert result.deterministic_closed
    assert result.required_obligation_count == 3
    assert result.outcome_digest == evaluate_local_application_closure(
        contract(), tuple(reversed(minimum_obligations()))
    ).outcome_digest


def test_required_unknown_closes_handling_boundary_without_claiming_deterministic_success():
    obligations = minimum_obligations() + (
        obligation("required-relation", ClosureDimension.RELATION, ObligationStatus.UNKNOWN),
    )
    c = contract(required_dimensions=(
        ClosureDimension.TARGET, ClosureDimension.SCOPE,
        ClosureDimension.RELATION, ClosureDimension.PRESENTATION,
    ))
    result = evaluate_local_application_closure(c, obligations)
    assert result.status is ApplicationClosureStatus.CLOSED_WITH_UNKNOWN
    assert result.application_closed
    assert not result.deterministic_closed
    assert result.unknown_refs == ("required-relation",)


def test_unrelated_unsupported_optional_relation_does_not_block_local_task():
    obligations = minimum_obligations() + (
        obligation("unneeded-relation", ClosureDimension.RELATION,
                   ObligationStatus.NOT_REQUIRED, required=False),
    )
    result = evaluate_local_application_closure(contract(), obligations)
    assert result.status is ApplicationClosureStatus.CLOSED_SUCCESS
    assert result.deterministic_closed
    assert result.required_obligation_count == 3


def test_missing_required_dimension_is_not_closed():
    result = evaluate_local_application_closure(contract(), (
        obligation("target", ClosureDimension.TARGET),
        obligation("scope", ClosureDimension.SCOPE),
    ))
    assert result.status is ApplicationClosureStatus.NOT_CLOSED_MISSING_OBLIGATIONS
    assert not result.application_closed
    assert result.missing_dimensions == ("PRESENTATION",)


@pytest.mark.parametrize(("obligation_status", "expected"), [
    (ObligationStatus.CONFLICT, ApplicationClosureStatus.CLOSED_WITH_CONFLICT),
    (ObligationStatus.OUT_OF_SCOPE, ApplicationClosureStatus.CLOSED_OUT_OF_SCOPE),
    (ObligationStatus.RESOURCE_LIMIT, ApplicationClosureStatus.CLOSED_RESOURCE_LIMIT),
    (ObligationStatus.UNDECIDABLE, ApplicationClosureStatus.CLOSED_UNDECIDABLE),
    (ObligationStatus.INVALID, ApplicationClosureStatus.CLOSED_INVALID),
])
def test_explicit_non_success_terminal_states_are_distinct(obligation_status, expected):
    obligations = minimum_obligations() + (
        obligation("relation", ClosureDimension.RELATION, obligation_status),
    )
    c = contract(required_dimensions=(
        ClosureDimension.TARGET, ClosureDimension.SCOPE,
        ClosureDimension.RELATION, ClosureDimension.PRESENTATION,
    ))
    result = evaluate_local_application_closure(c, obligations)
    assert result.status is expected
    assert result.application_closed
    assert not result.deterministic_closed


def test_satisfied_obligation_cannot_depend_on_unknown_obligation():
    obligations = (
        obligation("target", ClosureDimension.TARGET),
        obligation("scope", ClosureDimension.SCOPE),
        obligation("identity", ClosureDimension.STRUCTURE_IDENTITY, ObligationStatus.UNKNOWN),
        obligation("presentation", ClosureDimension.PRESENTATION,
                   depends=("identity", "scope", "target")),
    )
    c = contract(required_dimensions=(
        ClosureDimension.TARGET, ClosureDimension.SCOPE,
        ClosureDimension.STRUCTURE_IDENTITY, ClosureDimension.PRESENTATION,
    ))
    result = evaluate_local_application_closure(c, obligations)
    assert result.status is ApplicationClosureStatus.INVALID_CONTRACT
    assert any("SATISFIED_OBLIGATION_HAS_UNSATISFIED_DEPENDENCY" in item for item in result.issues)


def test_missing_dependency_and_dependency_cycle_are_rejected():
    missing = minimum_obligations() + (
        obligation("relation", ClosureDimension.RELATION, depends=("missing",)),
    )
    c = contract(required_dimensions=(
        ClosureDimension.TARGET, ClosureDimension.SCOPE,
        ClosureDimension.RELATION, ClosureDimension.PRESENTATION,
    ))
    assert "APPLICATION_CLOSURE_DEPENDENCY_MISSING:relation:missing" in (
        evaluate_local_application_closure(c, missing).issues
    )
    cyclic = (
        obligation("target", ClosureDimension.TARGET, depends=("presentation",)),
        obligation("scope", ClosureDimension.SCOPE),
        obligation("presentation", ClosureDimension.PRESENTATION, depends=("target", "scope")),
    )
    assert "APPLICATION_CLOSURE_DEPENDENCY_CYCLE" in (
        evaluate_local_application_closure(contract(), cyclic).issues
    )


def test_execution_requirement_must_be_explicit_in_dimensions():
    c = contract(execution_required=True)
    assert "APPLICATION_CLOSURE_EXECUTION_DIMENSION_REQUIRED" in c.validate()
    c = replace(c, required_dimensions=(
        ClosureDimension.TARGET, ClosureDimension.SCOPE,
        ClosureDimension.PRESENTATION, ClosureDimension.EXECUTION,
    ))
    assert c.validate() == ()


def test_invalid_scope_digest_is_rejected():
    result = evaluate_local_application_closure(
        contract(scope_digest="not-a-digest"), minimum_obligations()
    )
    assert result.status is ApplicationClosureStatus.INVALID_CONTRACT
    assert not result.application_closed


def test_outside_scope_policy_is_bound_into_contract_digest():
    report = contract(outside_scope_policy=OutsideScopePolicy.REPORT_OUT_OF_SCOPE)
    expand = contract(outside_scope_policy=OutsideScopePolicy.REQUEST_SCOPE_EXPANSION)
    assert report.contract_digest != expand.contract_digest


def test_optional_obligation_does_not_expand_task_dependency_closure():
    optional = obligation("optional", ClosureDimension.RELATION,
                          ObligationStatus.NOT_REQUIRED, required=False,
                          depends=("missing",))
    result = evaluate_local_application_closure(contract(), minimum_obligations() + (optional,))
    assert result.application_closed
    assert result.deterministic_closed
    assert result.issues == ()


def test_optional_dependency_cycle_does_not_block_required_local_task():
    left = obligation("optional-left", ClosureDimension.RELATION,
                      ObligationStatus.NOT_REQUIRED, required=False,
                      depends=("optional-right",))
    right = obligation("optional-right", ClosureDimension.RELATION,
                       ObligationStatus.NOT_REQUIRED, required=False,
                       depends=("optional-left",))
    result = evaluate_local_application_closure(
        contract(), minimum_obligations() + (left, right)
    )
    assert result.application_closed
    assert result.deterministic_closed
    assert result.issues == ()


def test_dimension_order_does_not_change_contract_digest():
    a = contract()
    b = replace(a, required_dimensions=tuple(reversed(a.required_dimensions)))
    assert a.contract_digest == b.contract_digest
