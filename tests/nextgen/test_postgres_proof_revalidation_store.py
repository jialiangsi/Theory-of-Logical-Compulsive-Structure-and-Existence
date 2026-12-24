import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

psycopg = pytest.importorskip("psycopg")

from lcse_nextgen.checker_executor import CheckerDecision, ProofRevalidationCheckerExecutor
from lcse_nextgen.locality import LocalProofRecord, LocalScope, ProofKind, ScopeExpansionDelta
from lcse_nextgen.proof_revalidation import (
    HMACProofRevalidationVerifier, ProofRevalidationStatus, build_proof_revalidation_plan,
)
from lcse_nextgen.postgres_proof_revalidation_store import PostgresProofRevalidationStore
from lcse_nextgen.proof_revalidation_worker import (
    ProofRevalidationWorker, ProofRevalidationWorkerDisposition,
)


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
KEY = b"postgres-proof-revalidation-key-at-least-32-bytes"


@pytest.fixture
def postgres_revalidation_store():
    dsn = os.environ.get("LCSE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("LCSE_TEST_POSTGRES_DSN is not configured")
    schema = "lcse_proof_" + uuid.uuid4().hex
    role = "lcse_proof_app_" + uuid.uuid4().hex
    password = uuid.uuid4().hex + uuid.uuid4().hex
    with psycopg.connect(dsn) as connection:
        connection.execute(
            f"CREATE ROLE {role} LOGIN PASSWORD '{password}' NOSUPERUSER NOBYPASSRLS"
        )
        connection.execute(f"CREATE SCHEMA {schema} AUTHORIZATION {role}")

    def factory():
        return psycopg.connect(
            dsn, user=role, password=password, options=f"-c search_path={schema}",
        )

    store = PostgresProofRevalidationStore(
        factory, tenant_context=lambda: "tenant:proof-test", initialize_schema=True,
    )
    try:
        yield store, dsn, schema, factory
    finally:
        with psycopg.connect(dsn) as connection:
            connection.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            connection.execute(f"DROP ROLE IF EXISTS {role}")


def make_scope(tenant_ref="tenant:proof-test", **changes):
    base = LocalScope(
        "tenant-proof:local", "target:proof", "anchor:proof", "universe:proof:1",
        "goal:proof", "sem:proof", "rules:proof", "evidence:proof:1", "precision:exact",
        ("assumption:bounded",), tenant_ref=tenant_ref,
    )
    return replace(base, **changes)


def make_plan(tenant_ref="tenant:proof-test"):
    proof = LocalProofRecord(
        "proof:postgres", make_scope(tenant_ref), ProofKind.INSTANCE,
        ("dep:identity",), ("evidence:proof:1",), ("assumption:bounded",),
        "a" * 64, "checker:1",
    )
    new_scope = make_scope(tenant_ref, evidence_snapshot_digest="evidence:proof:2")
    delta = ScopeExpansionDelta(new_scope, revoked_evidence_refs=("evidence:proof:1",))
    plan = build_proof_revalidation_plan((proof,), delta, now=NOW)
    return proof, plan, plan.tasks[0]


def make_receipt(task):
    verifier = HMACProofRevalidationVerifier(KEY, "postgres-checker:v1")
    receipt = verifier.sign(
        task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
        issued_at=NOW.isoformat(), expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest="b" * 64, dependency_refs=("dep:identity",),
        evidence_refs=("evidence:proof:2",), assumption_refs=("assumption:bounded",),
    )
    return verifier, receipt


def test_postgres_proof_revalidation_store_persists_and_reverifies_receipts(postgres_revalidation_store):
    store, _, _, _ = postgres_revalidation_store
    proof, plan, task = make_plan()
    assert store.register_plan(plan, (proof,), now=NOW)
    assert not store.register_plan(plan, (proof,), now=NOW + timedelta(days=1))
    verifier, receipt = make_receipt(task)
    outcome = store.apply_receipt(
        plan.plan_id, task.task_id, receipt, verifier,
        expected_version=1, now=NOW + timedelta(minutes=1),
    )
    assert outcome.new_proof is not None
    assert store.verify_integrity(verifier)
    record = store.get_task_record(task.task_id)
    assert record is not None and record.status == "PASS" and record.version == 2
    assert store.get_proof(proof.proof_ref) == proof
    assert store.get_proof(outcome.new_proof.proof_ref) == outcome.new_proof


def test_postgres_proof_revalidation_store_row_lock_cas_is_idempotent(postgres_revalidation_store):
    store, _, _, _ = postgres_revalidation_store
    proof, plan, task = make_plan()
    store.register_plan(plan, (proof,), now=NOW)
    verifier, receipt = make_receipt(task)

    def apply():
        return store.apply_receipt(
            plan.plan_id, task.task_id, receipt, verifier,
            expected_version=1, now=NOW + timedelta(minutes=1),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [future.result() for future in [pool.submit(apply), pool.submit(apply)]]
    assert results[0] == results[1]
    record = store.get_task_record(task.task_id)
    assert record is not None and record.status == "PASS" and record.version == 2
    assert store.verify_integrity(verifier)


def test_postgres_proof_revalidation_store_enforces_tenant_rls(postgres_revalidation_store):
    _, _, _, app_factory = postgres_revalidation_store
    tenant_a = PostgresProofRevalidationStore(app_factory, tenant_context=lambda: "tenant:a", initialize_schema=False)
    tenant_b = PostgresProofRevalidationStore(app_factory, tenant_context=lambda: "tenant:b", initialize_schema=False)
    proof_a, plan_a, task_a = make_plan("tenant:a")
    proof_b, plan_b, task_b = make_plan("tenant:b")
    assert tenant_a.register_plan(plan_a, (proof_a,), now=NOW)
    assert tenant_b.register_plan(plan_b, (proof_b,), now=NOW)
    assert tenant_a.get_task_record(task_a.task_id) is not None
    assert tenant_a.get_task_record(task_b.task_id) is None
    assert tenant_b.get_task_record(task_b.task_id) is not None
    assert tenant_b.get_task_record(task_a.task_id) is None

    with app_factory() as connection:
        assert connection.execute(
            "SELECT count(*) FROM lcse_proof_revalidation_plan"
        ).fetchone()[0] == 0
        connection.execute("SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:a",))
        visible = connection.execute(
            "SELECT count(*) FROM lcse_proof_revalidation_plan WHERE plan_id=%s",
            (plan_b.plan_id,),
        ).fetchone()[0]
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_proof_revalidation_plan SET tenant_id=%s WHERE plan_id=%s",
                ("tenant:b", plan_a.plan_id),
            )
        connection.rollback()
    assert visible == 0
    migration_managed = PostgresProofRevalidationStore(
        app_factory, tenant_context=lambda: "tenant:a", initialize_schema=False,
    )
    assert migration_managed.verify_schema()


def test_postgres_proof_revalidation_store_rejects_scope_tenant_mismatch(postgres_revalidation_store):
    store, _, _, _ = postgres_revalidation_store
    proof, plan, _ = make_plan("tenant:other")
    with pytest.raises(ValueError, match="POSTGRES_PROOF_REVALIDATION_PLAN_TENANT_MISMATCH"):
        store.register_plan(plan, (proof,), now=NOW)


def test_postgres_proof_revalidation_store_concurrent_plan_registration_is_idempotent(postgres_revalidation_store):
    store, _, _, _ = postgres_revalidation_store
    proof, plan, _ = make_plan()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(store.register_plan, plan, (proof,), now=NOW)
            for _ in range(2)
        ]
    results = [future.result() for future in futures]
    assert sorted(results) == [False, True]
    assert store.verify_integrity()


def test_postgres_proof_revalidation_store_rejects_impossible_task_version(postgres_revalidation_store):
    store, _, _, app_factory = postgres_revalidation_store
    proof, plan, task = make_plan()
    store.register_plan(plan, (proof,), now=NOW)
    with app_factory() as connection:
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:proof-test",),
        )
        connection.execute(
            "UPDATE lcse_proof_revalidation_task SET version=7 WHERE task_id=%s",
            (task.task_id,),
        )
    assert not store.verify_integrity()


def test_postgres_proof_revalidation_replay_reverifies_expired_receipt(postgres_revalidation_store):
    store, _, _, _ = postgres_revalidation_store
    proof, plan, task = make_plan()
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
        b"wrong-postgres-proof-revalidation-key-32-bytes", "postgres-checker:v1",
    )
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_RECEIPT_REJECTED"):
        store.apply_receipt(
            plan.plan_id, task.task_id, receipt, wrong_verifier,
            expected_version=1, now=NOW + timedelta(hours=2),
        )


def test_postgres_proof_revalidation_worker_heartbeats_and_applies_signed_receipt(postgres_revalidation_store):
    _, _, _, app_factory = postgres_revalidation_store
    store = PostgresProofRevalidationStore(
        app_factory, tenant_context=lambda: "tenant:proof-test",
        initialize_schema=False, require_worker_lease=True,
    )
    proof, plan, task = make_plan()
    store.register_plan(plan, (proof,), now=NOW)
    verifier = HMACProofRevalidationVerifier(KEY, "postgres-checker:v1")
    heartbeat_at = NOW + timedelta(seconds=5)

    class Executor:
        renewed_lease = None

        def execute(self, received_plan, received_task, received_proof, *, idempotency_key, heartbeat):
            assert received_plan == plan
            assert received_task == task
            assert received_proof == proof
            assert idempotency_key == task.task_id
            self.renewed_lease = heartbeat()
            return verifier.sign(
                task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
                issued_at=heartbeat_at.isoformat(),
                expires_at=(heartbeat_at + timedelta(hours=1)).isoformat(),
                certificate_digest="c" * 64, dependency_refs=("dep:identity",),
                evidence_refs=("evidence:proof:2",), assumption_refs=("assumption:bounded",),
            )

    times = iter((NOW, heartbeat_at, heartbeat_at + timedelta(seconds=1)))
    executor = Executor()
    worker = ProofRevalidationWorker(
        store, executor, verifier, worker_id="proof-worker:1", lease_seconds=30,
        clock=lambda: next(times),
    )
    results = worker.run_once(limit=1)

    assert len(results) == 1
    assert results[0].disposition is ProofRevalidationWorkerDisposition.APPLIED
    assert results[0].outcome is not None
    assert results[0].outcome.status is ProofRevalidationStatus.PASS
    assert executor.renewed_lease is not None
    assert executor.renewed_lease.fencing_token == 1
    assert store.list_outcomes_for_scope(
        plan.new_scope.scope_id, plan.new_scope.scope_digest,
    ) == (results[0].outcome,)
    assert store.list_outcomes_for_scope(
        plan.new_scope.scope_id, "f" * 64,
    ) == ()
    assert store.verify_integrity(verifier)


def test_postgres_proof_revalidation_worker_recovers_ambiguous_commit(postgres_revalidation_store):
    _, _, _, app_factory = postgres_revalidation_store
    backing_store = PostgresProofRevalidationStore(
        app_factory, tenant_context=lambda: "tenant:proof-test",
        initialize_schema=False, require_worker_lease=True,
    )
    proof, plan, task = make_plan()
    backing_store.register_plan(plan, (proof,), now=NOW)
    verifier = HMACProofRevalidationVerifier(KEY, "postgres-checker:v1")
    heartbeat_at = NOW + timedelta(seconds=5)

    class AmbiguousCommitStore:
        def __init__(self):
            self.raised = False

        def __getattr__(self, name):
            return getattr(backing_store, name)

        def apply_receipt(self, *args, **kwargs):
            outcome = backing_store.apply_receipt(*args, **kwargs)
            if not self.raised:
                self.raised = True
                raise ConnectionError("simulated lost commit acknowledgement")
            return outcome

    class Executor:
        def execute(self, received_plan, received_task, received_proof, *, idempotency_key, heartbeat):
            heartbeat()
            return verifier.sign(
                task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
                issued_at=heartbeat_at.isoformat(),
                expires_at=(heartbeat_at + timedelta(hours=1)).isoformat(),
                certificate_digest="d" * 64, dependency_refs=("dep:identity",),
                evidence_refs=("evidence:proof:2",), assumption_refs=("assumption:bounded",),
            )

    times = iter((
        NOW, heartbeat_at, heartbeat_at + timedelta(seconds=1),
        heartbeat_at + timedelta(seconds=2),
    ))
    worker = ProofRevalidationWorker(
        AmbiguousCommitStore(), Executor(), verifier,
        worker_id="proof-worker:ambiguous", lease_seconds=30,
        clock=lambda: next(times),
    )
    results = worker.run_once(limit=1)

    assert len(results) == 1
    assert results[0].disposition is ProofRevalidationWorkerDisposition.APPLIED
    assert results[0].outcome is not None
    assert results[0].outcome.status is ProofRevalidationStatus.PASS
    assert backing_store.verify_integrity(verifier)


def test_postgres_proof_revalidation_worker_failure_leaves_task_retryable(postgres_revalidation_store):
    _, _, _, app_factory = postgres_revalidation_store
    store = PostgresProofRevalidationStore(
        app_factory, tenant_context=lambda: "tenant:proof-test",
        initialize_schema=False, require_worker_lease=True,
    )
    proof, plan, task = make_plan()
    store.register_plan(plan, (proof,), now=NOW)

    class FailingExecutor:
        def execute(self, plan, task, proof, *, idempotency_key, heartbeat):
            raise TimeoutError("checker deadline exceeded")

    worker = ProofRevalidationWorker(
        store, FailingExecutor(),
        HMACProofRevalidationVerifier(KEY, "postgres-checker:v1"),
        worker_id="proof-worker:crashed", lease_seconds=30, clock=lambda: NOW,
    )
    results = worker.run_once(limit=1)
    assert len(results) == 1
    assert results[0].disposition is ProofRevalidationWorkerDisposition.RETRYABLE_FAILURE
    assert results[0].error_type == "TimeoutError"

    pending = store.get_task_record(task.task_id)
    assert pending is not None and pending.status == "PENDING" and pending.version == 1
    reclaimed = store.claim_tasks(
        "proof-worker:recovery", now=NOW + timedelta(seconds=31), lease_seconds=30,
    )
    assert len(reclaimed) == 1
    assert reclaimed[0].lease.fencing_token == 2
    assert store.verify_integrity()



def test_postgres_proof_worker_rejects_executor_receipt_for_another_proof(postgres_revalidation_store):
    _, _, _, app_factory = postgres_revalidation_store
    store = PostgresProofRevalidationStore(
        app_factory, tenant_context=lambda: "tenant:proof-test",
        initialize_schema=False, require_worker_lease=True,
    )
    proof, plan, task = make_plan()
    store.register_plan(plan, (proof,), now=NOW)
    verifier = HMACProofRevalidationVerifier(KEY, "postgres-checker:v1")

    class MismatchedExecutor:
        def execute(self, received_plan, received_task, received_proof, *, idempotency_key, heartbeat):
            assert idempotency_key == task.task_id
            signed = verifier.sign(
                task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
                issued_at=NOW.isoformat(), expires_at=(NOW + timedelta(hours=1)).isoformat(),
                certificate_digest="e" * 64, dependency_refs=("dep:identity",),
                evidence_refs=("evidence:proof:2",), assumption_refs=("assumption:bounded",),
            )
            return replace(signed, proof_ref="proof:another")

    worker = ProofRevalidationWorker(
        store, MismatchedExecutor(), verifier,
        worker_id="proof-worker:mismatched-receipt", lease_seconds=30,
        clock=lambda: NOW,
    )
    results = worker.run_once(limit=1)
    assert len(results) == 1
    assert results[0].disposition is ProofRevalidationWorkerDisposition.RETRYABLE_FAILURE
    assert results[0].error_type == "ValueError"
    pending = store.get_task_record(task.task_id)
    assert pending is not None and pending.status == "PENDING" and pending.version == 1


def test_postgres_proof_worker_lease_fencing_rejects_stale_owner(postgres_revalidation_store):
    _, _, _, app_factory = postgres_revalidation_store
    store = PostgresProofRevalidationStore(
        app_factory, tenant_context=lambda: "tenant:proof-test",
        initialize_schema=False, require_worker_lease=True,
    )
    proof, plan, task = make_plan()
    store.register_plan(plan, (proof,), now=NOW)

    first = store.claim_tasks("worker-a", now=NOW, lease_seconds=30)
    assert len(first) == 1
    first_lease = first[0].lease
    assert first_lease.fencing_token == 1

    second_now = NOW + timedelta(seconds=31)
    second = store.claim_tasks("worker-b", now=second_now, lease_seconds=30)
    assert len(second) == 1
    second_lease = second[0].lease
    assert second_lease.fencing_token == 2
    assert store.verify_integrity()

    verifier, receipt = make_receipt(task)
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_LEASE_FENCED"):
        store.apply_receipt(
            plan.plan_id, task.task_id, receipt, verifier,
            expected_version=1, lease=first_lease,
            now=second_now + timedelta(seconds=1),
        )
    with pytest.raises(ValueError, match="PROOF_REVALIDATION_WORKER_LEASE_REQUIRED"):
        store.apply_receipt(
            plan.plan_id, task.task_id, receipt, verifier,
            expected_version=1, now=second_now + timedelta(seconds=1),
        )

    outcome = store.apply_receipt(
        plan.plan_id, task.task_id, receipt, verifier,
        expected_version=1, lease=second_lease,
        now=second_now + timedelta(seconds=1),
    )
    assert outcome.status is ProofRevalidationStatus.PASS
    assert store.verify_integrity(verifier)


def test_postgres_proof_worker_lease_renewal_preserves_fencing_and_rotates_expiry(postgres_revalidation_store):
    _, _, _, app_factory = postgres_revalidation_store
    store = PostgresProofRevalidationStore(
        app_factory, tenant_context=lambda: "tenant:proof-test",
        initialize_schema=False, require_worker_lease=True,
    )
    proof, plan, _ = make_plan()
    store.register_plan(plan, (proof,), now=NOW)

    claimed = store.claim_tasks("worker-renew", now=NOW, lease_seconds=30)
    assert len(claimed) == 1
    original = claimed[0].lease
    renewed = store.renew_lease(
        original, lease_seconds=60, now=NOW + timedelta(seconds=5),
    )
    assert renewed.fencing_token == original.fencing_token
    assert renewed.lease_token == original.lease_token
    assert renewed.heartbeat_at > original.heartbeat_at
    assert renewed.lease_expires_at > original.lease_expires_at
    assert store.verify_integrity()


def test_postgres_worker_rejects_metadata_only_pass_from_checker_executor(postgres_revalidation_store):
    _, _, _, app_factory = postgres_revalidation_store
    store = PostgresProofRevalidationStore(
        app_factory, tenant_context=lambda: "tenant:proof-test",
        initialize_schema=False, require_worker_lease=True,
    )
    proof, plan, task = make_plan()
    store.register_plan(plan, (proof,), now=NOW)
    signer_and_verifier = HMACProofRevalidationVerifier(
        KEY, "postgres-checker:v1", checker_ref="checker:isolated",
    )

    class IndependentChecker:
        def check(self, received_plan, received_task, received_proof, *, idempotency_key, heartbeat):
            assert received_plan == plan
            assert received_task == task
            assert received_proof == proof
            assert idempotency_key == task.task_id
            return CheckerDecision(
                checker_ref="checker:isolated",
                checker_version="checker:2",
                status=ProofRevalidationStatus.PASS,
                certificate_digest="e" * 64,
                dependency_refs=("dep:identity",),
                evidence_refs=("evidence:proof:2",),
                assumption_refs=("assumption:bounded",),
            )

    issued_at = NOW + timedelta(seconds=5)
    executor = ProofRevalidationCheckerExecutor(
        IndependentChecker(), signer_and_verifier,
        checker_ref="checker:isolated", checker_version="checker:2",
        receipt_ttl_seconds=300, clock=lambda: issued_at,
    )
    times = iter((NOW, issued_at, issued_at + timedelta(seconds=1)))
    worker = ProofRevalidationWorker(
        store, executor, signer_and_verifier,
        worker_id="proof-worker:strict-checker", lease_seconds=30,
        clock=lambda: next(times),
    )
    results = worker.run_once(limit=1)
    assert len(results) == 1
    assert results[0].disposition is ProofRevalidationWorkerDisposition.RETRYABLE_FAILURE
    assert results[0].outcome is None
    assert results[0].error_type == "ValueError"
    assert store.verify_integrity(signer_and_verifier)



def test_postgres_store_reads_back_signed_input_bundle_digest(postgres_revalidation_store):
    store, _, _, _ = postgres_revalidation_store
    proof, plan, task = make_plan()
    store.register_plan(plan, (proof,), now=NOW)
    verifier = HMACProofRevalidationVerifier(KEY, "postgres-checker:v1")
    receipt = verifier.sign(
        task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
        issued_at=NOW.isoformat(), expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest="b" * 64, dependency_refs=("dep:identity",),
        evidence_refs=("evidence:proof:2",), assumption_refs=("assumption:bounded",),
        input_bundle_digest="c" * 64,
    )
    store.apply_receipt(
        plan.plan_id, task.task_id, receipt, verifier,
        expected_version=1, now=NOW + timedelta(minutes=1),
    )
    assert store.verify_integrity(verifier)
    assert store.get_receipt(receipt.receipt_digest) == receipt
    assert store.get_receipt(receipt.receipt_digest).input_bundle_digest == "c" * 64



def test_postgres_worker_leases_only_dependency_ready_tasks(postgres_revalidation_store):
    store, _, _, _ = postgres_revalidation_store
    leaf = LocalProofRecord(
        "proof:leaf", make_scope(), ProofKind.INSTANCE,
        ("dep:identity",), ("evidence:proof:1",), ("assumption:bounded",),
        "a" * 64, "checker:1",
    )
    parent = LocalProofRecord(
        "proof:parent", make_scope(), ProofKind.INSTANCE,
        ("proof:leaf",), ("evidence:proof:1",), ("assumption:bounded",),
        "b" * 64, "checker:1",
    )
    new_scope = make_scope(evidence_snapshot_digest="evidence:proof:2")
    plan = build_proof_revalidation_plan(
        (parent, leaf),
        ScopeExpansionDelta(new_scope, revoked_evidence_refs=("evidence:proof:1",)),
        now=NOW,
        force_revalidate_refs=("proof:leaf", "proof:parent"),
    )
    store.register_plan(plan, (parent, leaf), now=NOW)

    first_batch = store.claim_tasks(
        "worker:dependency-dag", limit=10, lease_seconds=3600, now=NOW,
    )
    assert len(first_batch) == 1
    assert first_batch[0].task_record.task.proof_ref == "proof:leaf"

    verifier, receipt = make_receipt(first_batch[0].task_record.task)
    store.apply_receipt(
        plan.plan_id, first_batch[0].task_record.task.task_id, receipt, verifier,
        expected_version=1, lease=first_batch[0].lease,
        now=NOW + timedelta(minutes=1),
    )
    second_batch = store.claim_tasks(
        "worker:dependency-dag", limit=10, lease_seconds=3600,
        now=NOW + timedelta(minutes=2),
    )
    assert len(second_batch) == 1
    assert second_batch[0].task_record.task.proof_ref == "proof:parent"
    assert store.verify_integrity(verifier)
