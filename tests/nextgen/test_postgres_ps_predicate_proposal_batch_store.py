import os
from pathlib import Path
import uuid

import pytest

psycopg = pytest.importorskip("psycopg")

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.eag_ps_discovery import (
    EAGPSAnchorV1,
    PredicateProposalV1,
    compile_predicate_cards,
    formalize_predicate_proposal,
)
from lcse_nextgen.postgres_ps_predicate_proposal_batch_store import (
    PostgresPSPredicateProposalBatchStore,
)


@pytest.fixture
def postgres_predicate_proposal_store():
    dsn = os.environ.get("LCSE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("LCSE_TEST_POSTGRES_DSN is not configured")
    schema = "lcse_ps_proposal_" + uuid.uuid4().hex
    role = "lcse_ps_proposal_app_" + uuid.uuid4().hex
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
            (migration_root / "052_ps_predicate_proposal_batch_store.sql").read_text()
        )
        connection.execute(
            (migration_root / "053_ps_predicate_proposal_batch_runtime_grants.sql").read_text()
        )

    tenant = {"value": "tenant:ps-predicate-proposal-test"}
    store = PostgresPSPredicateProposalBatchStore(
        factory, tenant_context=lambda: tenant["value"],
    )
    try:
        yield store, tenant, factory
    finally:
        with psycopg.connect(dsn) as connection:
            connection.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            connection.execute(f"REVOKE lcse_runtime FROM {role}")
            connection.execute(f"DROP ROLE IF EXISTS {role}")


def proposal_batch(tenant_ref="tenant:ps-predicate-proposal-test"):
    anchor = EAGPSAnchorV1(
        anchor_ref="anchor:postgres-p-id",
        tenant_ref=tenant_ref,
        scope_ref="scope:postgres-p-id",
        precision_ref="precision:postgres",
        positive_evidence_refs=("evidence:positive",),
        negative_evidence_refs=("evidence:negative",),
        norm_refs=("norm:postgres",),
        context_digest=digest({"context": "postgres proposal batch"}),
        version="1",
    )
    proposal = PredicateProposalV1(
        proposal_ref="proposal:postgres:active",
        anchor_ref=anchor.anchor_ref,
        scope_ref=anchor.scope_ref,
        op="EQ",
        field="active",
        field_type="Bool",
        value=True,
        definition="The active-state predicate in this declared scope.",
        evidence_refs=("evidence:positive",),
        counterexample_refs=("object:other",),
        generator_ref="semantic-discovery:postgres",
        generator_version="1.0.0",
        semantics_version="semantics:postgres:v1",
    )
    card = formalize_predicate_proposal(
        proposal, anchor, schema={"active": "Bool"},
        constants={"active": [True]},
        universe_refs=("object:other", "object:target"),
    )
    return compile_predicate_cards(
        anchor, (card,), schema={"active": "Bool"},
        constants={"active": [True]},
        universe_refs=("object:other", "object:target"),
    ).batch


def test_postgres_ps_predicate_proposal_store_schema_and_empty_chain(
    postgres_predicate_proposal_store,
):
    store, _tenant, _factory = postgres_predicate_proposal_store
    assert store.verify_schema()
    assert store.verify_integrity()
    assert store.get_by_digest("a" * 64) is None


def test_postgres_ps_predicate_proposal_store_is_idempotent_and_content_addressed(
    postgres_predicate_proposal_store,
):
    store, _tenant, _factory = postgres_predicate_proposal_store
    batch = proposal_batch()
    assert store.put(batch)
    assert not store.put(batch)
    restored = store.get_by_digest(batch.batch_digest)
    assert restored == batch
    restored_by_anchor = store.get_for_anchor(
        batch.anchor_digest, scope_ref=batch.scope_ref,
        universe_digest=batch.universe_digest,
    )
    assert restored_by_anchor == batch
    assert store.verify_integrity()


def test_postgres_ps_predicate_proposal_store_rejects_second_batch_for_same_anchor(
    postgres_predicate_proposal_store,
):
    store, _tenant, _factory = postgres_predicate_proposal_store
    batch = proposal_batch()
    incomplete_batch = compile_predicate_cards(
        batch.anchor, (), schema={"active": "Bool"},
        constants={"active": [True]},
        universe_refs=("object:other", "object:target"),
    ).batch
    assert store.put(batch)
    with pytest.raises(
        RuntimeError, match="POSTGRES_PS_PREDICATE_PROPOSAL_WRITE_READBACK_MISSING",
    ):
        store.put(incomplete_batch)
    assert store.get_for_anchor(
        batch.anchor_digest, scope_ref=batch.scope_ref,
        universe_digest=batch.universe_digest,
    ) == batch
    assert store.verify_integrity()


def test_postgres_ps_predicate_proposal_store_enforces_tenant_binding_and_rls(
    postgres_predicate_proposal_store,
):
    store, tenant, _factory = postgres_predicate_proposal_store
    batch = proposal_batch()
    assert store.put(batch)
    tenant["value"] = "tenant:another-ps-proposal"
    assert store.get_by_digest(batch.batch_digest) is None
    assert store.verify_integrity()
    with pytest.raises(
        ValueError, match="POSTGRES_PS_PREDICATE_PROPOSAL_TENANT_BINDING_MISMATCH",
    ):
        store.put(batch)


def test_postgres_ps_predicate_proposal_store_rejects_bad_inputs_and_runtime_mutation(
    postgres_predicate_proposal_store,
):
    store, tenant, factory = postgres_predicate_proposal_store
    with pytest.raises(ValueError, match="POSTGRES_PS_PREDICATE_PROPOSAL_INPUT_INVALID"):
        store.put(object())
    with pytest.raises(ValueError, match="POSTGRES_PS_PREDICATE_PROPOSAL_DIGEST_INVALID"):
        store.get_by_digest("not-a-digest")

    batch = proposal_batch()
    assert store.put(batch)
    with factory() as connection:
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)",
            (tenant["value"],),
        )
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_ps_predicate_proposal_batch SET scope_ref='scope:mutated' "
                "WHERE batch_digest=%s",
                (batch.batch_digest,),
            )
        connection.rollback()
    with factory() as connection:
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)",
            (tenant["value"],),
        )
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "DELETE FROM lcse_ps_predicate_proposal_batch WHERE batch_digest=%s",
                (batch.batch_digest,),
            )
    assert store.get_by_digest(batch.batch_digest) == batch
    assert store.verify_integrity()
