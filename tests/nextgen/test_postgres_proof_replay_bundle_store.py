import os
from pathlib import Path
import uuid

import pytest

psycopg = pytest.importorskip("psycopg")

from lcse_nextgen.postgres_proof_replay_bundle_store import PostgresProofReplayInputBundleStore


@pytest.fixture
def postgres_bundle_store():
    dsn = os.environ.get("LCSE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("LCSE_TEST_POSTGRES_DSN is not configured")
    schema = "lcse_bundle_" + uuid.uuid4().hex
    role = "lcse_bundle_app_" + uuid.uuid4().hex
    password = uuid.uuid4().hex + uuid.uuid4().hex
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "DO $$ BEGIN IF NOT EXISTS "
            "(SELECT 1 FROM pg_roles WHERE rolname='lcse_runtime') "
            "THEN CREATE ROLE lcse_runtime NOLOGIN; END IF; END $$"
        )
        connection.execute(
            f"CREATE ROLE {role} LOGIN PASSWORD '{password}' NOSUPERUSER NOBYPASSRLS"
        )
        connection.execute(f"GRANT lcse_runtime TO {role}")
        connection.execute(f"CREATE SCHEMA {schema} AUTHORIZATION {role}")

    def factory():
        return psycopg.connect(
            dsn, user=role, password=password, options=f"-c search_path={schema}",
        )

    migration_root = Path(__file__).resolve().parents[2] / "migrations" / "postgres"
    with factory() as connection:
        connection.execute(
            (migration_root / "048_proof_replay_input_bundle_store.sql").read_text()
        )
        connection.execute(
            (migration_root / "049_proof_replay_input_bundle_runtime_grants.sql").read_text()
        )

    tenant = {"value": "tenant:bundle-store-test"}
    store = PostgresProofReplayInputBundleStore(
        factory, tenant_context=lambda: tenant["value"],
    )
    try:
        yield store, tenant
    finally:
        with psycopg.connect(dsn) as connection:
            connection.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            connection.execute(f"REVOKE lcse_runtime FROM {role}")
            connection.execute(f"DROP ROLE IF EXISTS {role}")


def test_postgres_v6_bundle_store_verifies_empty_audit_chain_and_schema(postgres_bundle_store):
    store, _ = postgres_bundle_store
    assert store.verify_schema()
    assert store.verify_integrity()
    assert store.get_by_task_id("task:not-present") is None
    assert store.get_by_digest("a" * 64) is None


def test_postgres_v6_bundle_store_enforces_tenant_context(postgres_bundle_store):
    store, tenant = postgres_bundle_store
    tenant["value"] = "tenant:another"
    assert store.verify_integrity()
    assert store.get_by_task_id("task:not-present") is None


def test_postgres_v6_bundle_store_rejects_non_bundle_and_bad_lookup(postgres_bundle_store):
    store, _ = postgres_bundle_store
    with pytest.raises(ValueError, match="POSTGRES_PROOF_REPLAY_BUNDLE_INPUT_INVALID"):
        store.put(object())
    with pytest.raises(ValueError, match="POSTGRES_PROOF_REPLAY_BUNDLE_DIGEST_INVALID"):
        store.get_by_digest("not-a-digest")
