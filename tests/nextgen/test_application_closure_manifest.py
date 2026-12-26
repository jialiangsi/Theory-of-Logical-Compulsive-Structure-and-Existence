from dataclasses import replace

import pytest

from lcse_nextgen.application_closure import (
    ClosureDimension,
    ClosureObligation,
    LocalApplicationClosureContract,
    ObligationStatus,
    OutsideScopePolicy,
)
from lcse_nextgen.application_closure_manifest import (
    OutsideScopeDisposition,
    TaskObligationManifest,
    TaskObligationDefinition,
    evaluate_manifest_bound_closure as _evaluate_manifest_bound_closure,
)


def make_contract(policy=OutsideScopePolicy.REPORT_OUT_OF_SCOPE):
    return LocalApplicationClosureContract(
        "closure:manifest-test", "request:manifest-test", "scope:manifest-test",
        "a" * 64, "b" * 64,
        (ClosureDimension.TARGET, ClosureDimension.SCOPE, ClosureDimension.PRESENTATION,
         ClosureDimension.RELATION),
        outside_scope_policy=policy,
    )


def make_obligations(status=ObligationStatus.SATISFIED):
    return (
        ClosureObligation("presentation", ClosureDimension.PRESENTATION,
                          ObligationStatus.SATISFIED, depends_on=("scope", "target")),
        ClosureObligation("relation", ClosureDimension.RELATION, status,
                          evidence_refs=("evidence:1",), reason_code="RELATION_CHECK"),
        ClosureObligation("scope", ClosureDimension.SCOPE, ObligationStatus.SATISFIED),
        ClosureObligation("target", ClosureDimension.TARGET, ObligationStatus.SATISFIED),
    )


def make_manifest(obligations):
    return TaskObligationManifest(
        "manifest:1", "request:manifest-test", "scope:manifest-test", "a" * 64, "b" * 64,
        tuple(TaskObligationDefinition(
            item.obligation_ref, item.dimension, item.required,
            item.depends_on, item.evidence_refs, item.reason_code,
        ) for item in sorted(obligations, key=lambda item: item.obligation_ref)),
        "planner:trusted-v1", ("source:task-contract",),
    )


def evaluate_manifest_bound_closure(contract, manifest, obligations, **kwargs):
    return _evaluate_manifest_bound_closure(
        contract, manifest, obligations,
        manifest_verifier=kwargs.get("manifest_verifier", lambda _: True),
    )


def test_manifest_bound_closure_accepts_exact_frozen_task_manifest():
    obligations = make_obligations()
    result = evaluate_manifest_bound_closure(
        make_contract(), make_manifest(obligations), obligations,
    )
    assert result.closure.application_closed
    assert result.closure.deterministic_closed
    assert result.manifest_digest
    assert result.obligations_digest
    assert result.result_digest
    assert result.disposition is OutsideScopeDisposition.NONE


@pytest.mark.parametrize("changed", [
    lambda items: tuple(replace(x, reason_code="changed") if x.obligation_ref == "relation" else x for x in items),
    lambda items: tuple(replace(x, evidence_refs=("evidence:other",)) if x.obligation_ref == "relation" else x for x in items),
    lambda items: tuple(replace(x, depends_on=("target",)) if x.obligation_ref == "presentation" else x for x in items),
])
def test_manifest_rejects_same_refs_with_changed_obligation_semantics(changed):
    expected = make_obligations()
    supplied = changed(expected)
    result = evaluate_manifest_bound_closure(
        make_contract(), make_manifest(expected), supplied,
    )
    assert not result.closure.application_closed
    assert "OBLIGATION_MANIFEST_EXACT_SET_MISMATCH" in result.closure.issues


def test_manifest_rejects_missing_or_extra_obligations():
    expected = make_obligations()
    manifest = make_manifest(expected)
    missing = evaluate_manifest_bound_closure(make_contract(), manifest, expected[:-1])
    extra = evaluate_manifest_bound_closure(
        make_contract(), manifest,
        expected + (ClosureObligation("extra", ClosureDimension.EVIDENCE,
                                      ObligationStatus.NOT_REQUIRED, required=False),),
    )
    assert "OBLIGATION_MANIFEST_EXACT_SET_MISMATCH" in missing.closure.issues
    assert "OBLIGATION_MANIFEST_EXACT_SET_MISMATCH" in extra.closure.issues


@pytest.mark.parametrize(
    ("policy", "expected"),
    [
        (OutsideScopePolicy.REPORT_OUT_OF_SCOPE, OutsideScopeDisposition.REPORTED_OUT_OF_SCOPE),
        (OutsideScopePolicy.REQUEST_SCOPE_EXPANSION, OutsideScopeDisposition.SCOPE_EXPANSION_REQUESTED),
        (OutsideScopePolicy.REJECT_OUT_OF_SCOPE, OutsideScopeDisposition.REJECTED_OUT_OF_SCOPE),
    ],
)
def test_outside_scope_policy_has_distinct_runtime_disposition(policy, expected):
    obligations = make_obligations(ObligationStatus.OUT_OF_SCOPE)
    result = evaluate_manifest_bound_closure(
        make_contract(policy), make_manifest(obligations), obligations,
    )
    assert result.closure.application_closed
    assert result.disposition is expected
    assert not result.closure.deterministic_closed


def test_manifest_must_match_frozen_scope_and_target():
    obligations = make_obligations()
    manifest = replace(make_manifest(obligations), scope_digest="c" * 64)
    result = evaluate_manifest_bound_closure(make_contract(), manifest, obligations)
    assert not result.closure.application_closed
    assert "OBLIGATION_MANIFEST_SCOPE_MISMATCH" in result.closure.issues


def test_dependency_cycle_detection_handles_deep_graph_iteratively():
    from lcse_nextgen.application_closure import _has_cycle

    chain = {}
    total = 2500
    for index in range(total):
        ref = f"node:{index:04d}"
        dependency = (f"node:{index - 1:04d}",) if index else ()
        chain[ref] = ClosureObligation(
            ref, ClosureDimension.RELATION, ObligationStatus.SATISFIED,
            depends_on=dependency,
        )
    assert _has_cycle(chain) is False
    chain["node:0000"] = replace(
        chain["node:0000"], depends_on=(f"node:{total - 1:04d}",)
    )
    assert _has_cycle(chain) is True


def test_manifest_rejects_untrusted_generator_signature():
    obligations = make_obligations()
    result = _evaluate_manifest_bound_closure(
        make_contract(), make_manifest(obligations), obligations,
        manifest_verifier=lambda _: False,
    )
    assert not result.closure.application_closed
    assert "OBLIGATION_MANIFEST_TRUST_VERIFICATION_FAILED" in result.closure.issues


def test_manifest_verifier_exception_fails_closed():
    obligations = make_obligations()
    def broken_verifier(_):
        raise RuntimeError("verification backend unavailable")
    result = _evaluate_manifest_bound_closure(
        make_contract(), make_manifest(obligations), obligations,
        manifest_verifier=broken_verifier,
    )
    assert not result.closure.application_closed
    assert "OBLIGATION_MANIFEST_TRUST_VERIFICATION_FAILED" in result.closure.issues


def test_manifest_plan_is_separate_from_runtime_obligation_outcomes():
    planned = make_obligations()
    manifest = make_manifest(planned)
    outcomes = tuple(
        replace(item, status=ObligationStatus.UNKNOWN)
        if item.obligation_ref == "relation" else item
        for item in planned
    )
    result = evaluate_manifest_bound_closure(make_contract(), manifest, outcomes)
    assert result.closure.application_closed
    assert not result.closure.deterministic_closed
    assert result.closure.unknown_refs == ("relation",)
    assert result.manifest_digest == manifest.manifest_digest
    successful = _evaluate_manifest_bound_closure(
        make_contract(), manifest, planned, manifest_verifier=lambda _: True,
    )
    assert result.obligations_digest != successful.obligations_digest


def test_invalid_runtime_status_returns_typed_invalid_result_without_digest_crash():
    planned = make_obligations()
    manifest = make_manifest(planned)
    invalid = tuple(
        replace(item, status="NOT_A_STATUS")
        if item.obligation_ref == "relation" else item
        for item in planned
    )
    result = evaluate_manifest_bound_closure(make_contract(), manifest, invalid)
    assert not result.closure.application_closed
    assert "APPLICATION_CLOSURE_OBLIGATION_STATUS_INVALID" in result.closure.issues
    assert result.result_digest
