import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

psycopg = pytest.importorskip("psycopg")

from lcse_nextgen.locality import LocalProofRecord, LocalScope, ProofKind, ScopeExpansionDelta
from lcse_nextgen.proof_revalidation import (
    HMACProofRevalidationVerifier, ProofRevalidationStatus, build_proof_revalidation_plan,
)
from lcse_nextgen.postgres_proof_revalidation_store import PostgresProofRevalidationStore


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
