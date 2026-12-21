import os
from pathlib import Path
import uuid
from datetime import datetime, timedelta, timezone

import pytest

psycopg = pytest.importorskip("psycopg")

from lcse_nextgen.postgres_migrations import apply_migrations
from lcse_nextgen.postgres_protocol_store import PostgresProtocolStore
from lcse_nextgen.postgres_proof_revalidation_store import PostgresProofRevalidationStore
from lcse_nextgen.protocol import ProtocolLifecycle, ProtocolState


@pytest.fixture
def migrated_postgres_runtime():
    dsn = os.environ.get("LCSE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("LCSE_TEST_POSTGRES_DSN is not configured")
    schema = "lcse_migrated_" + uuid.uuid4().hex
    role = "lcse_app_" + uuid.uuid4().hex
    password = uuid.uuid4().hex + uuid.uuid4().hex
    with psycopg.connect(dsn) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
    def migration_factory():
        return psycopg.connect(dsn, options=f"-c search_path={schema}")
    migration_dir = Path(__file__).resolve().parents[2] / "migrations" / "postgres"
    applied = apply_migrations(migration_factory, migration_dir)
    replay = apply_migrations(migration_factory, migration_dir)
    with psycopg.connect(dsn) as admin:
        admin.execute(
            f"CREATE ROLE {role} LOGIN PASSWORD '{password}' NOSUPERUSER NOBYPASSRLS"
        )
        admin.execute(f"GRANT lcse_runtime TO {role}")
    def app_factory():
        return psycopg.connect(
            dsn, user=role, password=password, options=f"-c search_path={schema}",
        )
    try:
        yield app_factory, applied, replay
    finally:
        with psycopg.connect(dsn) as admin:
            admin.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            admin.execute(f"DROP ROLE IF EXISTS {role}")


def make_record(protocol_id: str, request_hash: str, sir_hash: str):
    now = datetime.now(timezone.utc)
    return ProtocolLifecycle(
        protocol_id, state=ProtocolState.DRAFT, version=1,
        request_hash=request_hash * 64, sir_hash=sir_hash * 64,
        idempotency_key="idem:" + protocol_id,
        nonce=("nonce:" + protocol_id).ljust(20, "x"),
        issued_at=now.isoformat(), expires_at=(now + timedelta(hours=1)).isoformat(),
    )


def test_versioned_migrations_are_idempotent_and_runtime_is_non_owner(migrated_postgres_runtime):
    app_factory, applied, replay = migrated_postgres_runtime
    assert applied == ("001", "002", "003")
    assert replay == ()

    tenant_a = PostgresProtocolStore(
        app_factory, tenant_context=lambda: "tenant:migrated-a", initialize_schema=False,
    )
    tenant_b = PostgresProtocolStore(
        app_factory, tenant_context=lambda: "tenant:migrated-b", initialize_schema=False,
    )
    proof_store = PostgresProofRevalidationStore(
        app_factory, tenant_context=lambda: "tenant:migrated-a", initialize_schema=False,
    )
    default_mode = PostgresProtocolStore(
        app_factory, tenant_context=lambda: "tenant:migrated-default",
    )
    assert default_mode.verify_schema()
    assert tenant_a.verify_schema()
    assert tenant_b.verify_schema()
    assert proof_store.verify_schema()

    record_a = make_record("rp:shared-tenant-id", "a", "b")
    record_b = make_record("rp:shared-tenant-id", "c", "d")
    assert tenant_a.create(record_a)[1]
    assert tenant_b.create(record_b)[1]
    assert tenant_a.get(record_a.protocol_id) == record_a
    assert tenant_b.get(record_b.protocol_id) == record_b

    with app_factory() as connection:
        assert connection.execute(
            "SELECT count(*) FROM lcse_protocol_lifecycle"
        ).fetchone()[0] == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute("CREATE TABLE runtime_must_not_own_ddl(id INTEGER)")
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_protocol_transition_event SET event_hash='tampered'"
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_proof_revalidation_plan SET plan_digest='tampered'"
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_protocol_lifecycle SET protocol_id='forged-id'"
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_proof_revalidation_task SET task_json='{}'::jsonb"
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_proof_revalidation_event_head SET tenant_id='forged-tenant'"
            )
        connection.rollback()
        role_flags = connection.execute(
            "SELECT rolsuper,rolbypassrls,rolcreatedb,rolcreaterole "
            "FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        assert role_flags == (False, False, False, False)
        runtime_flags = connection.execute(
            "SELECT rolcanlogin,rolsuper,rolbypassrls,rolinherit "
            "FROM pg_roles WHERE rolname='lcse_runtime'"
        ).fetchone()
        assert runtime_flags == (False, False, False, False)


def test_migration_checksum_drift_is_rejected(tmp_path):
    from lcse_nextgen.postgres_migrations import load_migrations

    first = tmp_path / "001_first.sql"
    first.write_text("SELECT 1;", encoding="utf-8")
    migration = load_migrations(tmp_path)[0]
    assert migration.version == "001"
    assert len(migration.checksum) == 64
    first.write_text("SELECT 2;", encoding="utf-8")
    assert load_migrations(tmp_path)[0].checksum != migration.checksum
