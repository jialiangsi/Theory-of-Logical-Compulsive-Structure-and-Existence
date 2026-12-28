import json
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

psycopg = pytest.importorskip("psycopg")

from lcse_nextgen import (
    ProtocolLifecycle, ProtocolState, PostgresProtocolStore,
    HMACAuthorizationVerifier, HMACExecutionVerifier, HMACReadbackVerifier,
    AuthorizationReceipt, ExecutionReceipt, ReadbackReceipt,
    Ed25519AuthorizationVerifier, Ed25519CompensationVerifier,
    Ed25519ExecutionVerifier, Ed25519ProtocolReceiptSigner,
    Ed25519ReadbackVerifier, EvidenceStoreReadbackResolver,
)
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.postgres_protocol_runtime import create_postgres_protocol_runtime
from lcse_nextgen.sir_v2 import sir_v2_hash
from lcse_nextgen.evidence import HMACEvidenceVerifier
from lcse_nextgen.postgres_evidence_store import PostgresEvidenceStore
from test_protocol_coordinator import (
    Authorization, Compensation, Execution, Readback, Validation,
    VERIFIER_ID, PROVIDER_REF, make_request_and_sir,
    populate_readback_evidence_store,
)


@pytest.fixture
def postgres_store():
    dsn = os.environ.get("LCSE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("LCSE_TEST_POSTGRES_DSN is not configured")
    schema = "lcse_test_" + uuid.uuid4().hex
    role = "lcse_app_" + uuid.uuid4().hex
    password = uuid.uuid4().hex + uuid.uuid4().hex
    with psycopg.connect(dsn) as connection:
        connection.execute(
            f"CREATE ROLE {role} LOGIN PASSWORD '{password}' NOSUPERUSER NOBYPASSRLS"
        )
        connection.execute(f"CREATE SCHEMA {schema} AUTHORIZATION {role}")
    def factory():
        return psycopg.connect(dsn, user=role, password=password,
            options=f"-c search_path={schema}")
    store = PostgresProtocolStore(
        factory, tenant_context=lambda: "tenant:pg-test", initialize_schema=True,
    )
    try:
        yield store, dsn, schema, factory
    finally:
        with psycopg.connect(dsn) as connection:
            connection.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            connection.execute(f"DROP ROLE IF EXISTS {role}")


def new_record(protocol_id="rp:pg"):
    now = datetime.now(timezone.utc)
    return ProtocolLifecycle(protocol_id, state=ProtocolState.DRAFT, version=1,
        request_hash="a"*64, sir_hash="b"*64, idempotency_key="idem:"+protocol_id,
        nonce=("nonce:"+protocol_id).ljust(20, "x"),
        issued_at=now.isoformat(), expires_at=(now+timedelta(hours=2)).isoformat())


def test_postgres_protocol_store_idempotency_and_row_lock_cas(postgres_store):
    store, _, _, _ = postgres_store
    record = new_record("rp:pg-cas")
    created, inserted = store.create(record)
    assert inserted and created == record
    replay, inserted = store.create(record)
    assert not inserted and replay == record
    def advance():
        return store.transition(record.protocol_id, ProtocolState.VALIDATING,
            expected_version=1, now=datetime.now(timezone.utc))
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(advance) for _ in range(2)]
    results = []
    for future in futures:
        try:
            results.append(future.result())
        except ValueError as exc:
            results.append(str(exc))
    assert sum(isinstance(x, ProtocolLifecycle) for x in results) == 1
    assert sum(x == "PROTOCOL_STALE_VERSION" for x in results) == 1
    persisted = store.get(record.protocol_id)
    assert persisted is not None and persisted.version == 2
    assert store.verify_audit_chain(record.protocol_id)


def test_postgres_protocol_store_reverifies_signed_receipts_and_detects_tampering(postgres_store):
    store, dsn, schema, _ = postgres_store
    now = datetime.now(timezone.utc)
    record = new_record("rp:pg-receipts")
    store.create(record)
    record = store.transition(record.protocol_id, ProtocolState.VALIDATING, expected_version=1, now=now)
    record = store.transition(record.protocol_id, ProtocolState.VALIDATED, expected_version=2,
        validation_ref="validation:pg:1", now=now+timedelta(seconds=1))
    record = store.transition(record.protocol_id, ProtocolState.AUTH_PENDING, expected_version=3,
        now=now+timedelta(seconds=2))
    av = HMACAuthorizationVerifier(b"postgres-authorization-key-at-least-32-bytes!!", "auth:pg:v1")
    auth = av.sign(record, actor_ref="actor:pg", decision="ALLOW",
        capability_refs=("cap:read",), issued_at=(now+timedelta(seconds=3)).isoformat(),
        expires_at=(now+timedelta(minutes=20)).isoformat(), receipt_id="auth:pg:1")
    store.authorization_verifier = av
    record = store.transition(record.protocol_id, ProtocolState.AUTHORIZED, expected_version=4,
        authorization_receipt=auth, authorization_verifier=av, now=now+timedelta(seconds=3))
    record = store.transition(record.protocol_id, ProtocolState.EXECUTION_PENDING, expected_version=5,
        now=now+timedelta(seconds=4))
    ev = HMACExecutionVerifier(b"postgres-execution-key-at-least-32-bytes-long!!", "exec:pg:v1")
    store.execution_verifier = ev
    started = ev.sign(record, execution_ref="exec:pg:1", provider_ref="provider:pg",
        provider_request_id="request:pg:start", outcome="STARTED",
        started_at=(now+timedelta(seconds=5)).isoformat(), receipt_id="exec:pg:start")
    record = store.transition(record.protocol_id, ProtocolState.EXECUTING, expected_version=6,
        execution_receipt=started, execution_verifier=ev, now=now+timedelta(seconds=5))
    completed = ev.sign(record, execution_ref="exec:pg:1", provider_ref="provider:pg",
        provider_request_id="request:pg:done", outcome="SUCCESS",
        started_at=(now+timedelta(seconds=5)).isoformat(),
        completed_at=(now+timedelta(seconds=6)).isoformat(), receipt_id="exec:pg:done")
    record = store.transition(record.protocol_id, ProtocolState.EXECUTED_UNVERIFIED, expected_version=7,
        execution_receipt=completed, execution_verifier=ev, now=now+timedelta(seconds=6))
    record = store.transition(record.protocol_id, ProtocolState.READBACK_PENDING, expected_version=8,
        now=now+timedelta(seconds=7))
    rv = HMACReadbackVerifier(b"postgres-readback-key-at-least-32-bytes-long!!", "readback:pg:v1")
    store.readback_verifier = rv
    readback = rv.sign(record, readback_contract_ref="rb-contract:pg",
        target_structure_ref="account:pg", observed_version=2,
        observed_state_hash="c"*64, outcome="MATCH",
        observed_at=(now+timedelta(seconds=8)).isoformat(), receipt_id="readback:pg:1")
    record = store.transition(record.protocol_id, ProtocolState.VERIFIED_COMMITTED, expected_version=9,
        readback_receipt=readback, readback_verifier=rv, now=now+timedelta(seconds=8))
    assert record.state is ProtocolState.VERIFIED_COMMITTED
    assert store.verify_audit_chain(record.protocol_id)
    events = store.events(record.protocol_id)
    assert events[4]["payload"]["receipt_evidence"]["authorization_receipt"]["receipt_id"] == "auth:pg:1"
    with psycopg.connect(dsn, options=f"-c search_path={schema}") as connection:
        connection.execute("SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:pg-test",))
        connection.execute(
            "UPDATE lcse_protocol_transition_event SET payload_json = "
            "jsonb_set(payload_json, '{receipt_evidence,authorization_receipt,signature}', to_jsonb(%s::text)) "
            "WHERE protocol_id=%s AND version=5",
            ("0"*64, record.protocol_id),
        )
    assert not store.verify_audit_chain(record.protocol_id)
    with pytest.raises(ValueError, match="PROTOCOL_STORE_INTEGRITY_FAILED"):
        store.get(record.protocol_id)
    with pytest.raises(ValueError, match="PROTOCOL_STORE_INTEGRITY_FAILED"):
        store.events(record.protocol_id)


def test_postgres_protocol_store_requires_tenant_context():
    with pytest.raises(ValueError, match="POSTGRES_TENANT_CONTEXT_REQUIRED"):
        PostgresProtocolStore(connection_factory=lambda: None)


def test_postgres_protocol_store_row_level_security_isolates_tenants(postgres_store):
    _, _, _, app_factory = postgres_store

    tenant_a = PostgresProtocolStore(app_factory, tenant_context=lambda: "tenant:a", initialize_schema=False)
    tenant_b = PostgresProtocolStore(app_factory, tenant_context=lambda: "tenant:b", initialize_schema=False)
    record_a = new_record("rp:tenant-a")
    record_b = new_record("rp:tenant-b")

    assert tenant_a.create(record_a)[1]
    assert tenant_b.create(record_b)[1]
    assert tenant_a.get(record_a.protocol_id) == record_a
    assert tenant_b.get(record_b.protocol_id) == record_b
    assert tenant_a.get(record_b.protocol_id) is None
    assert tenant_b.get(record_a.protocol_id) is None

    with app_factory() as connection:
        # Missing transaction tenant context must expose no rows.
        assert connection.execute(
            "SELECT count(*) FROM lcse_protocol_lifecycle"
        ).fetchone()[0] == 0
        connection.execute("SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:a",))
        visible = connection.execute(
            "SELECT count(*) FROM lcse_protocol_lifecycle WHERE protocol_id=%s",
            (record_b.protocol_id,),
        ).fetchone()[0]
        event_visible = connection.execute(
            "SELECT count(*) FROM lcse_protocol_transition_event WHERE protocol_id=%s",
            (record_b.protocol_id,),
        ).fetchone()[0]
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_protocol_lifecycle SET tenant_id=%s WHERE protocol_id=%s",
                ("tenant:b", record_a.protocol_id),
            )
        connection.rollback()
    assert visible == 0
    assert event_visible == 0

    migration_managed = PostgresProtocolStore(
        app_factory, tenant_context=lambda: "tenant:a", initialize_schema=False,
    )
    assert migration_managed.verify_schema()


def test_postgres_protocol_store_namespaces_identifiers_per_tenant(postgres_store):
    _, _, _, app_factory = postgres_store
    tenant_a = PostgresProtocolStore(app_factory, tenant_context=lambda: "tenant:a")
    tenant_b = PostgresProtocolStore(app_factory, tenant_context=lambda: "tenant:b")
    shared_a = new_record("rp:shared-tenant-local-id")
    shared_b = new_record("rp:shared-tenant-local-id")
    assert shared_a.idempotency_key == shared_b.idempotency_key
    assert shared_a.nonce == shared_b.nonce
    assert tenant_a.create(shared_a)[1]
    assert tenant_b.create(shared_b)[1]
    assert tenant_a.get(shared_a.protocol_id) == shared_a
    assert tenant_b.get(shared_b.protocol_id) == shared_b


def test_postgres_protocol_runtime_persists_request_and_resumes_after_provider_timeout(postgres_store):
    _store, dsn, schema, factory = postgres_store
    with factory() as connection:
        app_role = connection.execute("SELECT current_user").fetchone()[0]

    # Apply the immutable request/SIR snapshot schema as a separate migration
    # owner, then grant the runtime role insert/read only.
    with psycopg.connect(dsn) as connection:
        connection.execute(f'SET search_path TO "{schema}"')
        connection.execute("""
            CREATE TABLE lcse_protocol_request_snapshot (
                tenant_id TEXT NOT NULL CHECK (tenant_id LIKE 'tenant:%'),
                protocol_id TEXT NOT NULL CHECK (protocol_id LIKE 'rp:%'),
                request_hash TEXT NOT NULL CHECK (request_hash ~ '^[0-9a-f]{64}$'),
                sir_hash TEXT NOT NULL CHECK (sir_hash ~ '^[0-9a-f]{64}$'),
                idempotency_key TEXT NOT NULL CHECK (length(btrim(idempotency_key)) BETWEEN 1 AND 512),
                nonce TEXT NOT NULL CHECK (length(btrim(nonce)) BETWEEN 16 AND 512),
                request_json JSONB NOT NULL,
                sir_json JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL,
                PRIMARY KEY (tenant_id, protocol_id),
                UNIQUE (tenant_id, idempotency_key),
                UNIQUE (tenant_id, nonce)
            )
        """)
        connection.execute("""
            CREATE FUNCTION lcse_guard_protocol_request_snapshot_immutable()
            RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'LCSE_PROTOCOL_REQUEST_SNAPSHOT_IMMUTABLE'
                    USING ERRCODE = '23514';
            END
            $$
        """)
        connection.execute("""
            CREATE TRIGGER lcse_protocol_request_snapshot_immutable_guard
            BEFORE UPDATE OR DELETE ON lcse_protocol_request_snapshot
            FOR EACH ROW EXECUTE FUNCTION lcse_guard_protocol_request_snapshot_immutable()
        """)
        connection.execute("ALTER TABLE lcse_protocol_request_snapshot ENABLE ROW LEVEL SECURITY")
        connection.execute("ALTER TABLE lcse_protocol_request_snapshot FORCE ROW LEVEL SECURITY")
        connection.execute("""
            CREATE POLICY lcse_protocol_request_snapshot_tenant_policy
            ON lcse_protocol_request_snapshot
            USING (tenant_id = current_setting('lcse.tenant_id', true))
            WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true))
        """)
        connection.execute(
            f'GRANT SELECT, INSERT ON lcse_protocol_request_snapshot TO "{app_role}"'
        )
        connection.execute(
            f'REVOKE UPDATE, DELETE, TRUNCATE ON lcse_protocol_request_snapshot FROM "{app_role}"'
        )

    request, sir = make_request_and_sir()
    private = Ed25519PrivateKey.from_private_bytes(bytes([11]) * 32)
    signer = Ed25519ProtocolReceiptSigner(private, VERIFIER_ID)
    authorization_verifier = Ed25519AuthorizationVerifier(private.public_key(), VERIFIER_ID)
    execution_verifier = Ed25519ExecutionVerifier(
        private.public_key(), VERIFIER_ID, provider_ref=PROVIDER_REF,
    )
    readback_evidence_verifier = HMACEvidenceVerifier(
        b"pg-store-readback-evidence-key-at-least-32-bytes",
        "evidence:pg-store-readback:v1",
    )
    readback_evidence_store = PostgresEvidenceStore(
        factory, tenant_context=lambda: "tenant:pg-test",
        verifier=readback_evidence_verifier, initialize_schema=True,
    )
    observation_digest, observed_state_hash = populate_readback_evidence_store(readback_evidence_store, request)
    readback_verifier = Ed25519ReadbackVerifier(
        private.public_key(), VERIFIER_ID,
        evidence_resolver=EvidenceStoreReadbackResolver(readback_evidence_store),
    )
    compensation_verifier = Ed25519CompensationVerifier(
        private.public_key(), VERIFIER_ID, provider_ref=PROVIDER_REF,
    )
    execution = Execution(signer, crash_once=True)
    providers = {
        "validation_provider": Validation(),
        "authorization_provider": Authorization(signer),
        "execution_provider": execution,
        "readback_provider": Readback(
            signer, observation_evidence_snapshot_digest=observation_digest,
            observed_state_hash=observed_state_hash,
        ),
        "compensation_provider": Compensation(signer),
    }
    runtime_args = {
        "connection_factory": factory,
        "tenant_context": lambda: "tenant:pg-test",
        "authorization_verifier": authorization_verifier,
        "execution_verifier": execution_verifier,
        "readback_verifier": readback_verifier,
        "compensation_verifier": compensation_verifier,
        **providers,
        "clock": lambda: datetime.now(timezone.utc),
    }
    runtime = create_postgres_protocol_runtime(**runtime_args)
    assert runtime.verify_schema()
    with pytest.raises(TimeoutError):
        runtime.create_and_run(request, sir)

    pending = runtime.protocol_store.get(request.protocol_id)
    assert pending is not None and pending.state is ProtocolState.EXECUTING
    runtime_after_restart = create_postgres_protocol_runtime(**runtime_args)
    completed = runtime_after_restart.resume(request.protocol_id)
    assert completed.state is ProtocolState.VERIFIED_COMMITTED
    assert execution.execute_calls == 2
    assert runtime_after_restart.verify_protocol_integrity(request.protocol_id)
    assert runtime_after_restart.protocol_store.verify_audit_chain(request.protocol_id)
    loaded_request, loaded_sir = runtime_after_restart.load_pair(request.protocol_id)
    # JSONB canonicalizes nested tuple values to JSON arrays (Python lists);
    # compare the persisted JSON meaning, not the original in-memory container types.
    assert digest(asdict(loaded_request)) == digest(asdict(request))
    assert sir_v2_hash(loaded_sir) == sir_v2_hash(sir)


def test_postgres_rule_expression_store_round_trips_finite_rule_v3(postgres_store):
    from lcse_nextgen import (
        FiniteRuleExpressionV3, FiniteRuleInputSlotV3, FiniteRuleOutputBindingV3,
    )
    from lcse_nextgen.postgres_rule_expression_store import PostgresRuleExpressionStore

    _, _, _, factory = postgres_store
    expression_store = PostgresRuleExpressionStore(
        factory, tenant_context=lambda: "tenant:pg-test", initialize_schema=True,
    )
    document = FiniteRuleExpressionV3(
        "finite-rule/3",
        (FiniteRuleInputSlotV3(
            "slot:proof",
            required_proof_reference_source_kinds=("P_ID_RECEIPT",),
            required_structure_refs=("structure:proof-reference",),
        ),),
        (("condition_gate", (True,)),),
        {"op": "const", "value": "structure:proof-group"},
        (
            FiniteRuleOutputBindingV3(
                "condition_gate", "boolean", {"op": "const", "value": True},
            ),
            FiniteRuleOutputBindingV3(
                "member_proof_refs", "string_list",
                {"op": "union", "path": "assignment.member_proof_refs"},
            ),
        ),
        {"op": "eq", "field": "condition_gate", "value": True},
        "ECOLOGICAL_PROOF_REFERENCE_GROUP:PROVEN",
    )
    assert expression_store.register("expr:pg:finite-rule-v3", document)
    assert expression_store.resolve("expr:pg:finite-rule-v3") == document
    assert expression_store.verify_integrity()
