from dataclasses import replace
from datetime import datetime, timezone

import pytest

from lcse_nextgen.locality import (
    LocalProofRecord, LocalScope, ProofImpactKind, ProofKind, ScopeExpansionDelta,
)
from lcse_nextgen.proof_revalidation import (
    ProofRevalidationAction, build_proof_revalidation_plan,
)


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)


def scope(**changes):
    base = LocalScope(
        "tenant-a:local", "target:1", "anchor:1", "universe:snapshot:1",
        "goal:1", "sem:1", "rules:1", "evidence:snapshot:1", "precision:exact",
        ("assumption:bounded-observation",),
    )
    return replace(base, **changes)


def proof(**changes):
    base = LocalProofRecord(
        "proof:1", scope(), ProofKind.INSTANCE,
        ("dep:identity",), ("evidence:1",), ("assumption:bounded-observation",),
        "a" * 64, "checker:1",
    )
    return replace(base, **changes)


def test_plan_retains_proof_only_for_its_original_scope():
    plan = build_proof_revalidation_plan(
        (proof(),), ScopeExpansionDelta(scope()), now=NOW,
    )
    assert plan.validate() == ()
    assert plan.tasks == ()
    assert plan.retained_old_scope_proof_refs == ("proof:1",)


def test_parameterized_proof_creates_instance_check_task():
    parameterized = proof(
        proof_kind=ProofKind.PARAMETERIZED,
        parameter_domain_ref="domain:account",
    )
    expanded_scope = scope(universe_ref="universe:snapshot:2")
    delta = ScopeExpansionDelta(expanded_scope, added_object_refs=("object:2",))
    plan = build_proof_revalidation_plan((parameterized,), delta, now=NOW)

    assert plan.validate() == ()
    assert len(plan.tasks) == 1
    task = plan.tasks[0]
    assert task.impact is ProofImpactKind.PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK
    assert task.action is ProofRevalidationAction.INSTANCE_CHECK
    assert task.requires_instance_validation
    assert task.historical_proof_retained
    assert task.new_scope_digest == expanded_scope.scope_digest


def test_invalidated_instance_proof_creates_revalidation_task_and_keeps_history():
    old_proof = proof()
    expanded_scope = scope(evidence_snapshot_digest="evidence:snapshot:2")
    delta = ScopeExpansionDelta(
        expanded_scope, revoked_evidence_refs=("evidence:1",),
    )
    plan = build_proof_revalidation_plan((old_proof,), delta, now=NOW)

    assert plan.validate() == ()
    task = plan.tasks[0]
    assert task.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert task.action is ProofRevalidationAction.REVALIDATE
    assert not task.requires_instance_validation
    assert task.historical_proof_retained
    assert "PROOF_EVIDENCE_CHANGED" in task.invalidation_reasons


def test_revalidation_plan_and_task_ids_are_deterministic_and_tamper_evident():
    parameterized = proof(
        proof_kind=ProofKind.PARAMETERIZED,
        parameter_domain_ref="domain:account",
    )
    delta = ScopeExpansionDelta(
        scope(universe_ref="universe:snapshot:2"),
        added_object_refs=("object:2",),
    )
    first = build_proof_revalidation_plan((parameterized,), delta, now=NOW)
    second = build_proof_revalidation_plan((parameterized,), delta, now=NOW)
    assert first == second
    assert first.plan_id == second.plan_id

    tampered_task = replace(first.tasks[0], task_id="proof-revalidation-task:" + "0" * 64)
    tampered_plan = replace(first, tasks=(tampered_task,))
    assert "PROOF_REVALIDATION_TASK_DIGEST_MISMATCH" in tampered_plan.validate()
    no_history_task = replace(first.tasks[0], historical_proof_retained=False)
    no_history_plan = replace(first, tasks=(no_history_task,))
    assert "PROOF_REVALIDATION_HISTORICAL_PROOF_MUST_BE_RETAINED" in no_history_plan.validate()


def test_duplicate_proof_refs_and_naive_time_fail_closed():
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_DUPLICATE_PROOF_REF"):
        build_proof_revalidation_plan((proof(), proof()), ScopeExpansionDelta(scope()), now=NOW)
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_NOW_MUST_BE_TIMEZONE_AWARE"):
        build_proof_revalidation_plan((proof(),), ScopeExpansionDelta(scope()),
                                      now=datetime(2026, 12, 21, 12, 0))
