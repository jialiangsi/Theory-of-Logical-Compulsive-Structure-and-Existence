import os
from pathlib import Path
import uuid

import pytest

psycopg = pytest.importorskip("psycopg")

from lcse_nextgen.postgres_ecological_relation_proof_artifact_store import (
    PostgresEcologicalRelationProofArtifactStore,
)
from test_ecological_environment_derivation import (
    _build_typed_r01_artifact,
    _world,
)


@pytest.fixture
def postgres_ecological_artifact_store():
    dsn = os.environ.get("LCSE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("LCSE_TEST_POSTGRES_DSN is not configured")
    schema = "lcse_ecological_artifact_" + uuid.uuid4().hex
    role = "lcse_eco_artifact_app_" + uuid.uuid4().hex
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
        for number in range(36, 45):
            migration = next(migration_root.glob(f"{number:03d}_*.sql"))
            connection.execute(migration.read_text(encoding="utf-8"))

    tenant = {"value": "tenant:r01-postgres-artifact"}
    store = PostgresEcologicalRelationProofArtifactStore(
        factory, tenant_context=lambda: tenant["value"],
    )
    try:
        yield store, tenant
    finally:
        with psycopg.connect(dsn) as connection:
            connection.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            connection.execute(f"REVOKE lcse_runtime FROM {role}")
            connection.execute(f"DROP ROLE IF EXISTS {role}")


def test_postgres_schema5_r01_artifact_put_get_by_digest_roundtrip(
    postgres_ecological_artifact_store,
):
    store, tenant = postgres_ecological_artifact_store
    args = _world()
    artifact, certificate, target_contract, evidence_snapshot, rule_snapshot = (
        _build_typed_r01_artifact(args)
    )

    assert artifact.schema_version == "lcse-ecological-relation-proof/5"
    assert len(artifact.obligation_bindings) == 12
    assert artifact.validate() == ()
    assert certificate.validate() == ()
    assert artifact.validate_against(
        certificate=certificate,
        constraint=args["constraint"],
        scope_snapshot=args["scope_snapshot"],
        evidence_snapshot=evidence_snapshot,
        rule_snapshot=rule_snapshot,
        target_contract=target_contract,
    ) == ()

    assert store.put(artifact, now=__import__("datetime").datetime.fromisoformat(
        args["scope_snapshot"].created_at
    )) is True
    assert store.put(artifact) is False

    loaded = store.get_by_digest(artifact.content_digest)
    assert loaded == artifact
    assert loaded.content_digest == artifact.content_digest
    assert loaded.artifact_ref == artifact.artifact_ref
    assert loaded.environment_derivation_binding.body() == (
        artifact.environment_derivation_binding.body()
    )
    assert loaded.obligation_bindings == artifact.obligation_bindings
    assert loaded.proof_reference_bindings == artifact.proof_reference_bindings
    assert store.verify_integrity() is True

    tenant["value"] = "tenant:r01-postgres-artifact-other"
    assert store.get_by_digest(artifact.content_digest) is None
    assert store.verify_integrity() is True
