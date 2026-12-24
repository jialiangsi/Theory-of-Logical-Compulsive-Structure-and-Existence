import sqlite3
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from lcse_nextgen.locality import LocalProofRecord, LocalScope, ProofKind, ScopeExpansionDelta
from lcse_nextgen.proof_revalidation import (
    HMACProofRevalidationVerifier, ProofRevalidationStatus, build_proof_revalidation_plan,
)
from lcse_nextgen.proof_revalidation_store import SQLiteProofRevalidationStore


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
KEY = b"proof-revalidation-store-test-key-minimum-32-bytes"


def make_scope(**changes):
    base = LocalScope(
        "tenant-store:local", "target:store", "anchor:store", "universe:store:1",
        "goal:store", "sem:store", "rules:store", "evidence:store:1", "precision:exact",
        ("assumption:bounded",),
    )
    return replace(base, **changes)


def make_proof():
    return LocalProofRecord(
        "proof:store", make_scope(), ProofKind.INSTANCE,
        ("dep:identity",), ("evidence:store:1",), ("assumption:bounded",),
        "a" * 64, "checker:1",
    )


def make_plan():
    proof = make_proof()
    new_scope = make_scope(evidence_snapshot_digest="evidence:store:2")
    delta = ScopeExpansionDelta(new_scope, revoked_evidence_refs=("evidence:store:1",))
    plan = build_proof_revalidation_plan((proof,), delta, now=NOW)
    return proof, plan, plan.tasks[0]


def make_receipt(task, *, status=ProofRevalidationStatus.PASS):
    verifier = HMACProofRevalidationVerifier(KEY, "store-checker:v1")
    receipt = verifier.sign(
        task, status=status, checker_version="checker:2",
        issued_at=NOW.isoformat(), expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest=("b" * 64) if status is ProofRevalidationStatus.PASS else "",
        dependency_refs=("dep:identity",), evidence_refs=("evidence:store:2",),
        assumption_refs=("assumption:bounded",),
    )
    return verifier, receipt


def test_sqlite_store_registers_plan_and_applies_receipt_atomically(tmp_path):
    proof, plan, task = make_plan()
    store = SQLiteProofRevalidationStore(tmp_path / "proofs" / "revalidation.db")
    assert store.register_plan(plan, (proof,), now=NOW)
    assert not store.register_plan(plan, (proof,), now=NOW + timedelta(days=1))

    pending = store.get_task_record(task.task_id)
    assert pending is not None
    assert (pending.status, pending.version, pending.outcome) == ("PENDING", 1, None)

    verifier, receipt = make_receipt(task)
    outcome = store.apply_receipt(
        plan.plan_id, task.task_id, receipt, verifier,
        expected_version=1, now=NOW + timedelta(minutes=1),
    )
    assert outcome.new_proof is not None
    assert store.verify_integrity()
    assert store.verify_integrity(verifier)
    wrong_verifier = HMACProofRevalidationVerifier(
        b"wrong-proof-revalidation-store-key-minimum-32-bytes", "store-checker:v1",
    )
    assert not store.verify_integrity(wrong_verifier)

    terminal = store.get_task_record(task.task_id)
    assert terminal is not None
    assert (terminal.status, terminal.version) == ("PASS", 2)
    assert terminal.outcome == outcome
    assert store.get_proof(proof.proof_ref) == proof
    assert store.get_proof(outcome.new_proof.proof_ref) == outcome.new_proof

    snapshot = store.snapshot()
    assert len(snapshot.plans) == 1
    assert len(snapshot.task_records) == 1
    assert len(snapshot.proofs) == 2
    assert len(snapshot.receipts) == 1
    assert snapshot.snapshot_digest == store.snapshot().snapshot_digest


def test_sqlite_store_lists_scope_bound_revalidation_outcomes(tmp_path):
    proof, plan, task = make_plan()
    store = SQLiteProofRevalidationStore(tmp_path / "scope-outcomes.db")
    assert store.register_plan(plan, (proof,), now=NOW)
    verifier, receipt = make_receipt(task)
    outcome = store.apply_receipt(
        plan.plan_id, task.task_id, receipt, verifier,
        expected_version=1, now=NOW + timedelta(minutes=1),
    )
    assert store.list_outcomes_for_scope(
        plan.new_scope.scope_id, plan.new_scope.scope_digest,
    ) == (outcome,)
    assert store.list_outcomes_for_scope(
        plan.new_scope.scope_id, "f" * 64,
    ) == ()
    assert store.list_outcomes_for_scope(
        "other-scope", plan.new_scope.scope_digest,
    ) == ()


def test_sqlite_store_receipt_replay_is_idempotent_and_other_receipts_are_rejected(tmp_path):
    proof, plan, task = make_plan()
    store = SQLiteProofRevalidationStore(tmp_path / "replay.db")
    store.register_plan(plan, (proof,), now=NOW)
    verifier, receipt = make_receipt(task)
    outcome = store.apply_receipt(
        plan.plan_id, task.task_id, receipt, verifier,
        expected_version=1, now=NOW + timedelta(minutes=1),
    )
    replay = store.apply_receipt(
        plan.plan_id, task.task_id, receipt, verifier,
        expected_version=1, now=NOW + timedelta(minutes=2),
    )
    assert replay == outcome

    _, different_receipt = make_receipt(task, status=ProofRevalidationStatus.FAIL)
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_TASK_ALREADY_TERMINAL"):
        store.apply_receipt(
            plan.plan_id, task.task_id, different_receipt, verifier,
            expected_version=2, now=NOW + timedelta(minutes=2),
        )


def test_sqlite_store_cas_and_invalid_receipt_do_not_mutate_pending_task(tmp_path):
    proof, plan, task = make_plan()
    store = SQLiteProofRevalidationStore(tmp_path / "cas.db")
    store.register_plan(plan, (proof,), now=NOW)
    verifier, receipt = make_receipt(task)

    with pytest.raises(ValueError, match="PROOF_REVALIDATION_TASK_STALE_VERSION"):
        store.apply_receipt(
            plan.plan_id, task.task_id, receipt, verifier,
            expected_version=2, now=NOW + timedelta(minutes=1),
        )
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_RECEIPT_REJECTED"):
        store.apply_receipt(
            plan.plan_id, task.task_id, replace(receipt, signature="0" * 64), verifier,
            expected_version=1, now=NOW + timedelta(minutes=1),
        )
    pending = store.get_task_record(task.task_id)
    assert pending is not None
    assert (pending.status, pending.version, pending.receipt_digest) == ("PENDING", 1, "")
    assert store.verify_integrity()


def test_sqlite_store_requires_all_plan_proofs_and_detects_audit_tampering(tmp_path):
    proof, plan, _ = make_plan()
    store = SQLiteProofRevalidationStore(tmp_path / "integrity.db")
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_STORE_PROOFS_DO_NOT_MATCH_PLAN"):
        store.register_plan(plan, (), now=NOW)

    store.register_plan(plan, (proof,), now=NOW)
    assert store.verify_integrity()
    connection = sqlite3.connect(store.path)
    try:
        connection.execute(
            "UPDATE lcse_revalidation_event SET payload_json='{}' WHERE sequence=1"
        )
        connection.commit()
    finally:
        connection.close()
    assert not store.verify_integrity()


def test_sqlite_store_replay_reverifies_receipt_after_expiry(tmp_path):
    proof, plan, task = make_plan()
    store = SQLiteProofRevalidationStore(tmp_path / "expired-replay.db")
    store.register_plan(plan, (proof,), now=NOW)
    verifier, receipt = make_receipt(task)
    original = store.apply_receipt(
        plan.plan_id, task.task_id, receipt, verifier,
        expected_version=1, now=NOW + timedelta(minutes=1),
    )

    replay = store.apply_receipt(
        plan.plan_id, task.task_id, receipt, verifier,
        expected_version=1, now=NOW + timedelta(hours=2),
    )
    assert replay == original

    wrong_verifier = HMACProofRevalidationVerifier(
        b"wrong-proof-revalidation-store-key-minimum-32-bytes", "store-checker:v1",
    )
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_RECEIPT_REJECTED"):
        store.apply_receipt(
            plan.plan_id, task.task_id, receipt, wrong_verifier,
            expected_version=1, now=NOW + timedelta(hours=2),
        )


def test_sqlite_store_rejects_impossible_task_version_tampering(tmp_path):
    proof, plan, task = make_plan()
    store = SQLiteProofRevalidationStore(tmp_path / "version-tamper.db")
    store.register_plan(plan, (proof,), now=NOW)
    connection = sqlite3.connect(store.path)
    try:
        connection.execute(
            "UPDATE lcse_revalidation_task SET version=7 WHERE task_id=?",
            (task.task_id,),
        )
        connection.commit()
    finally:
        connection.close()
    assert not store.verify_integrity()
