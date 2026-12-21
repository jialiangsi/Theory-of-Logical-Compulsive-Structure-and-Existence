from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from lcse_nextgen.checker_executor import (
    CheckerDecision,
    ProofRevalidationCheckerExecutor,
)
from lcse_nextgen.locality import LocalProofRecord, LocalScope, ProofKind, ScopeExpansionDelta
from lcse_nextgen.proof_revalidation import (
    HMACProofRevalidationVerifier,
    ProofRevalidationStatus,
    build_proof_revalidation_plan,
)


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
KEY = b"checker-executor-test-key-with-at-least-32-bytes"


def make_plan():
    old_scope = LocalScope(
        "tenant-checker:local", "target:checker", "anchor:checker",
        "universe:checker:1", "goal:checker", "sem:checker", "rules:checker",
        "evidence:checker:1", "precision:exact", ("assumption:bounded",),
    )
    proof = LocalProofRecord(
        "proof:checker", old_scope, ProofKind.INSTANCE,
        ("dep:identity",), ("evidence:checker:1",), ("assumption:bounded",),
        "a" * 64, "checker:1",
    )
    new_scope = replace(old_scope, evidence_snapshot_digest="evidence:checker:2")
    delta = ScopeExpansionDelta(new_scope, revoked_evidence_refs=("evidence:checker:1",))
    plan = build_proof_revalidation_plan((proof,), delta, now=NOW)
    return proof, plan, plan.tasks[0]


class FakeChecker:
    def __init__(self, decision):
        self.decision = decision
        self.calls = 0

    def check(self, plan, task, proof, *, idempotency_key, heartbeat):
        self.calls += 1
        assert idempotency_key == task.task_id
        assert plan.new_scope.scope_digest == task.new_scope_digest
        assert proof.proof_ref == task.proof_ref
        return self.decision


def valid_decision(**changes):
    values = dict(
        checker_ref="checker:isolated-service",
        checker_version="2.1.0",
        status=ProofRevalidationStatus.PASS,
        certificate_digest="b" * 64,
        dependency_refs=("dep:identity",),
        evidence_refs=("evidence:checker:2",),
        assumption_refs=("assumption:bounded",),
    )
    values.update(changes)
    return CheckerDecision(**values)


def make_executor(decision):
    checker = FakeChecker(decision)
    signer = HMACProofRevalidationVerifier(KEY, "signer:proof-revalidation")
    executor = ProofRevalidationCheckerExecutor(
        checker, signer,
        checker_ref="checker:isolated-service",
        checker_version="2.1.0",
        receipt_ttl_seconds=120,
        clock=lambda: NOW,
    )
    return executor, checker


def test_checker_executor_binds_independent_decision_and_signed_receipt():
    proof, plan, task = make_plan()
    executor, checker = make_executor(valid_decision())
    heartbeats = []
    receipt = executor.execute(
        plan, task, proof, idempotency_key=task.task_id,
        heartbeat=lambda: heartbeats.append("renewed"),
    )
    assert checker.calls == 1
    assert heartbeats == ["renewed"]
    assert receipt.status is ProofRevalidationStatus.PASS
    assert receipt.task_id == task.task_id
    assert receipt.proof_ref == proof.proof_ref
    assert receipt.new_scope_digest == plan.new_scope.scope_digest
    assert receipt.checker_version == "2.1.0"
    assert receipt.expires_at == (NOW + timedelta(seconds=120)).isoformat()


def test_checker_executor_rejects_wrong_idempotency_or_scope_binding():
    proof, plan, task = make_plan()
    executor, checker = make_executor(valid_decision())
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_INPUT_BINDING_INVALID"):
        executor.execute(
            plan, task, proof, idempotency_key="wrong-key", heartbeat=lambda: None,
        )
    assert checker.calls == 0


def test_checker_executor_rejects_unregistered_checker_identity():
    proof, plan, task = make_plan()
    executor, checker = make_executor(valid_decision(checker_ref="checker:attacker"))
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_UNTRUSTED_CHECKER_IDENTITY"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )
    assert checker.calls == 1


def test_checker_executor_rejects_noncanonical_or_incomplete_decision():
    proof, plan, task = make_plan()
    bad_refs = valid_decision(dependency_refs=("dep:z", "dep:a"))
    executor, _ = make_executor(bad_refs)
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_DECISION_INVALID"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )


def test_checker_executor_signer_must_preserve_exact_decision_binding():
    proof, plan, task = make_plan()

    class MutatingSigner:
        def sign(self, task, **kwargs):
            receipt = HMACProofRevalidationVerifier(KEY, "signer:proof-revalidation").sign(
                task, **kwargs,
            )
            return replace(receipt, evidence_refs=("evidence:forged",))

    checker = FakeChecker(valid_decision())
    executor = ProofRevalidationCheckerExecutor(
        checker, MutatingSigner(),
        checker_ref="checker:isolated-service", checker_version="2.1.0",
        clock=lambda: NOW,
    )
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_SIGNED_RECEIPT_BINDING_INVALID"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )


def test_checker_executor_rejects_naive_clock():
    proof, plan, task = make_plan()
    checker = FakeChecker(valid_decision())
    signer = HMACProofRevalidationVerifier(KEY, "signer:proof-revalidation")
    executor = ProofRevalidationCheckerExecutor(
        checker, signer,
        checker_ref="checker:isolated-service", checker_version="2.1.0",
        clock=lambda: datetime(2026, 12, 21, 12, 0),
    )
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_CLOCK_MUST_BE_AWARE"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )


def test_checker_executor_rejects_pass_without_evidence():
    proof, plan, task = make_plan()
    executor, _ = make_executor(valid_decision(evidence_refs=()))
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_DECISION_INVALID"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )
