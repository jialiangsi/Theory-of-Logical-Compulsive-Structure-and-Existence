from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from lcse_nextgen.locality import (
    LocalProofRecord, LocalScope, ProofImpact, ProofImpactKind, ProofKind, ScopeExpansionDelta,
)
from lcse_nextgen.proof_revalidation import (
    ProofRevalidationAction, build_proof_revalidation_plan,
    HMACProofRevalidationVerifier, ProofRevalidationCoordinator, ProofRevalidationStatus,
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
    later = build_proof_revalidation_plan(
        (parameterized,), delta, now=NOW + timedelta(days=1),
    )
    assert first == second
    assert first.plan_id == second.plan_id == later.plan_id
    assert first.created_at != later.created_at

    tampered_task = replace(first.tasks[0], task_id="proof-revalidation-task:" + "0" * 64)
    tampered_plan = replace(first, tasks=(tampered_task,))
    assert "PROOF_REVALIDATION_TASK_PLAN_BINDING_MISMATCH" in tampered_plan.validate()
    no_history_task = replace(first.tasks[0], historical_proof_retained=False)
    no_history_plan = replace(first, tasks=(no_history_task,))
    assert "PROOF_REVALIDATION_HISTORICAL_PROOF_MUST_BE_RETAINED" in no_history_plan.validate()


def test_revalidation_plan_carries_canonical_dependency_dag():
    leaf = proof(proof_ref="proof:leaf", dependency_refs=())
    parent = proof(proof_ref="proof:parent", dependency_refs=("proof:leaf",))
    expanded = scope(evidence_snapshot_digest="evidence:snapshot:2")
    plan = build_proof_revalidation_plan(
        (parent, leaf),
        ScopeExpansionDelta(expanded, revoked_evidence_refs=("evidence:1",)),
        now=NOW,
        force_revalidate_refs=("proof:leaf", "proof:parent"),
    )
    by_ref = {task.proof_ref: task for task in plan.tasks}
    assert by_ref["proof:leaf"].depends_on_proof_refs == ()
    assert by_ref["proof:parent"].depends_on_proof_refs == ("proof:leaf",)
    assert plan.validate() == ()


def test_revalidation_plan_rejects_dependency_cycles():
    first = proof(proof_ref="proof:first", dependency_refs=("proof:second",))
    second = proof(proof_ref="proof:second", dependency_refs=("proof:first",))
    expanded = scope(evidence_snapshot_digest="evidence:snapshot:2")
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_TASK_DEPENDENCY_CYCLE"):
        build_proof_revalidation_plan(
            (first, second),
            ScopeExpansionDelta(expanded, revoked_evidence_refs=("evidence:1",)),
            now=NOW,
            force_revalidate_refs=("proof:first", "proof:second"),
        )


def test_duplicate_proof_refs_and_naive_time_fail_closed():
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_DUPLICATE_PROOF_REF"):
        build_proof_revalidation_plan((proof(), proof()), ScopeExpansionDelta(scope()), now=NOW)
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_NOW_MUST_BE_TIMEZONE_AWARE"):
        build_proof_revalidation_plan((proof(),), ScopeExpansionDelta(scope()),
                                      now=datetime(2026, 12, 21, 12, 0))


def invalidated_plan():
    historical = proof()
    expanded = scope(evidence_snapshot_digest="evidence:snapshot:2")
    delta = ScopeExpansionDelta(expanded, revoked_evidence_refs=("evidence:1",))
    plan = build_proof_revalidation_plan((historical,), delta, now=NOW)
    return historical, plan, plan.tasks[0]


def test_signed_pass_receipt_creates_new_scope_proof_without_mutating_history():
    historical, plan, task = invalidated_plan()
    verifier = HMACProofRevalidationVerifier(
        b"proof-revalidation-test-key-with-32-bytes-minimum", "checker-authority:v1",
    )
    receipt = verifier.sign(
        task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
        issued_at=NOW.isoformat(), expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest="b" * 64, dependency_refs=("dep:new",),
        evidence_refs=("evidence:new",), assumption_refs=("assumption:bounded-observation",),
    )
    outcome = ProofRevalidationCoordinator.apply_receipt(
        plan, task, historical, receipt, verifier, now=NOW + timedelta(minutes=1),
    )
    assert outcome.validate() == ()
    assert outcome.historical_proof_retained
    assert outcome.historical_proof_ref == historical.proof_ref
    assert outcome.new_proof is not None
    assert outcome.new_proof.proof_ref != historical.proof_ref
    assert outcome.new_proof.scope.scope_digest == plan.new_scope.scope_digest
    assert outcome.new_proof.certificate_digest == "b" * 64
    replay = ProofRevalidationCoordinator.apply_receipt(
        plan, task, historical, receipt, verifier, now=NOW + timedelta(minutes=1),
    )
    assert replay.new_proof == outcome.new_proof


def test_parameterized_instance_check_requires_and_binds_instance_ref():
    parameterized = proof(
        proof_kind=ProofKind.PARAMETERIZED,
        parameter_domain_ref="domain:account",
    )
    expanded = scope(universe_ref="universe:snapshot:2")
    plan = build_proof_revalidation_plan(
        (parameterized,), ScopeExpansionDelta(expanded, added_object_refs=("object:2",)), now=NOW,
    )
    task = plan.tasks[0]
    verifier = HMACProofRevalidationVerifier(
        b"proof-revalidation-test-key-with-32-bytes-minimum", "checker-authority:v1",
    )
    receipt = verifier.sign(
        task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
        issued_at=NOW.isoformat(), expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest="c" * 64, instance_ref="instance:account:42",
    )
    outcome = ProofRevalidationCoordinator.apply_receipt(
        plan, task, parameterized, receipt, verifier, now=NOW + timedelta(minutes=1),
    )
    assert outcome.new_proof is not None
    assert outcome.new_proof.proof_kind is ProofKind.INSTANCE
    assert outcome.new_proof.instance_ref == "instance:account:42"
    assert outcome.new_proof.parameter_domain_ref == ""


def test_nonpass_receipt_never_creates_new_proof():
    historical, plan, task = invalidated_plan()
    verifier = HMACProofRevalidationVerifier(
        b"proof-revalidation-test-key-with-32-bytes-minimum", "checker-authority:v1",
    )
    receipt = verifier.sign(
        task, status=ProofRevalidationStatus.INCONCLUSIVE, checker_version="checker:2",
        issued_at=NOW.isoformat(), expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    outcome = ProofRevalidationCoordinator.apply_receipt(
        plan, task, historical, receipt, verifier, now=NOW + timedelta(minutes=1),
    )
    assert outcome.status is ProofRevalidationStatus.INCONCLUSIVE
    assert outcome.new_proof is None
    assert outcome.historical_proof_retained


def test_revalidation_receipt_wrong_signature_scope_and_expiry_fail_closed():
    historical, plan, task = invalidated_plan()
    verifier = HMACProofRevalidationVerifier(
        b"proof-revalidation-test-key-with-32-bytes-minimum", "checker-authority:v1",
    )
    receipt = verifier.sign(
        task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
        issued_at=NOW.isoformat(), expires_at=(NOW + timedelta(seconds=30)).isoformat(),
        certificate_digest="d" * 64,
    )
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_RECEIPT_REJECTED"):
        ProofRevalidationCoordinator.apply_receipt(
            plan, task, historical, replace(receipt, signature="0" * 64),
            verifier, now=NOW + timedelta(minutes=1),
        )
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_RECEIPT_REJECTED"):
        ProofRevalidationCoordinator.apply_receipt(
            plan, task, historical, receipt, verifier, now=NOW + timedelta(minutes=1),
        )


def test_instance_check_receipt_requires_instance_and_other_tasks_reject_it():
    parameterized = proof(
        proof_kind=ProofKind.PARAMETERIZED,
        parameter_domain_ref="domain:account",
    )
    expanded = scope(universe_ref="universe:snapshot:2")
    plan = build_proof_revalidation_plan(
        (parameterized,), ScopeExpansionDelta(expanded, added_object_refs=("object:2",)), now=NOW,
    )
    task = plan.tasks[0]
    verifier = HMACProofRevalidationVerifier(
        b"proof-revalidation-test-key-with-32-bytes-minimum", "checker-authority:v1",
    )
    missing_instance = verifier.sign(
        task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
        issued_at=NOW.isoformat(), expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest="e" * 64,
    )
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_RECEIPT_REJECTED"):
        ProofRevalidationCoordinator.apply_receipt(
            plan, task, parameterized, missing_instance, verifier, now=NOW + timedelta(minutes=1),
        )

    historical, normal_plan, normal_task = invalidated_plan()
    unexpected_instance = verifier.sign(
        normal_task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
        issued_at=NOW.isoformat(), expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest="f" * 64, instance_ref="instance:unexpected",
    )
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_RECEIPT_REJECTED"):
        ProofRevalidationCoordinator.apply_receipt(
            normal_plan, normal_task, historical, unexpected_instance, verifier,
            now=NOW + timedelta(minutes=1),
        )


def test_signed_receipt_pins_checker_identity_and_rejects_another_checker():
    historical, plan, task = invalidated_plan()
    verifier = HMACProofRevalidationVerifier(
        b"checker-identity-binding-key-at-least-32-bytes",
        "signer:proof",
        checker_ref="checker:trusted",
    )
    receipt = verifier.sign(
        task, status=ProofRevalidationStatus.PASS, checker_version="2",
        issued_at=NOW.isoformat(), expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest="f" * 64, dependency_refs=("dep:identity",),
        evidence_refs=("evidence:2",), assumption_refs=("assumption:bounded-observation",),
        checker_ref="checker:trusted",
    )
    assert receipt.checker_ref == "checker:trusted"
    assert verifier.verify(
        receipt, task, historical, plan.new_scope, now=NOW + timedelta(minutes=1),
    )
    wrong_checker = HMACProofRevalidationVerifier(
        b"checker-identity-binding-key-at-least-32-bytes",
        "signer:proof",
        checker_ref="checker:other",
    )
    assert not wrong_checker.verify(
        receipt, task, historical, plan.new_scope, now=NOW + timedelta(minutes=1),
    )


def test_explicit_ecological_dependencies_are_replayed_even_when_old_scope_only(monkeypatch):
    import lcse_nextgen.proof_revalidation as revalidation
    root = proof(proof_ref="proof:relation-root")
    dependency = proof(proof_ref="proof:identity-dependency")
    expanded = scope(relation_constraints_digest="f" * 64)
    delta = ScopeExpansionDelta(expanded)
    monkeypatch.setattr(
        revalidation, "assess_proof_impact",
        lambda old, change: ProofImpact(
            old.proof_ref, ProofImpactKind.PRESERVED_OLD_SCOPE_ONLY,
            old.scope.scope_digest, change.new_scope.scope_digest, (), False, True,
        ),
    )
    plan = build_proof_revalidation_plan(
        (root, dependency), delta,
        now=NOW,
        force_revalidate_refs=("proof:identity-dependency", "proof:relation-root"),
    )
    assert plan.validate() == ()
    assert plan.retained_old_scope_proof_refs == ()
    assert {task.proof_ref for task in plan.tasks} == {
        "proof:identity-dependency", "proof:relation-root",
    }
    assert all(
        task.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
        and task.action is ProofRevalidationAction.REVALIDATE
        and "ECOLOGICAL_RELATION_DEPENDENCY_REPLAY_REQUIRED" in task.invalidation_reasons
        for task in plan.tasks
    )


def test_forced_ecological_dependency_must_resolve_to_historical_proof():
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_FORCED_PROOF_MISSING"):
        build_proof_revalidation_plan(
            (proof(proof_ref="proof:relation-root"),),
            ScopeExpansionDelta(scope()),
            now=NOW,
            force_revalidate_refs=("proof:missing-dependency",),
        )
