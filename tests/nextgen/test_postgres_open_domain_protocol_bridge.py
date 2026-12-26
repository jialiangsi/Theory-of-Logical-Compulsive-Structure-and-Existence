"""PostgreSQL E2E for the OpenDomain → SIR/RuleProtocol handoff."""
from dataclasses import asdict, replace
import uuid
from types import SimpleNamespace

import pytest

psycopg = pytest.importorskip("psycopg")

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen import (
    BackendCapabilityProfile,
    Ed25519AuthorizationVerifier,
    Ed25519CompensationVerifier,
    Ed25519ExecutionVerifier,
    Ed25519ProtocolReceiptSigner,
    Ed25519ReadbackVerifier,
    EvidenceStoreReadbackResolver,
    HMACEvidenceVerifier,
    PostgresEvidenceStore,
    ProtocolState,
)
from lcse_nextgen.candidates import CandidateRecord, CandidateState
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.model import CheckStatus, FourValue, SemanticCandidate
from lcse_nextgen.open_domain import (
    OpenDomainCandidateResult,
    OpenDomainRunResult,
    PIdIdentityProofBinding,
)
from lcse_nextgen.open_domain_protocol_bridge import OpenDomainProtocolHandoffService
from lcse_nextgen.postgres_protocol_runtime import create_postgres_protocol_runtime
from test_open_domain_protocol_bridge import (
    CandidateStore,
    IdentityRecordStore,
    RevocationProvider,
    EvidenceVerifier,
    build_receipt,
)
from test_postgres_protocol_store import postgres_store
from test_protocol_coordinator import (
    Authorization,
    Compensation,
    Execution,
    Readback,
    Validation,
    VERIFIER_ID,
    PROVIDER_REF,
    make_request_and_sir,
    populate_readback_evidence_store,
)
from test_sir_v2_backend import signed_backend_registry, validation_context
from test_sir_v2_protocol import prepared_inputs


def _bridge_inputs():
    sir, sir_context, _registry, _backend, _receipt, protocol_context = prepared_inputs()
    now = sir_context.now
    operation = sir_context.think_graph.nodes[0].operation
    profile = BackendCapabilityProfile(
        "backend:python", "python", "1.0.0", sir.scope_id,
        ("cap:structural",), (operation.operation_id,), ("Account",), ("budget:1",),
        (operation.footprint.side_effect_class,), True, True,
    )
    backend_registry = signed_backend_registry(profile, now)
    scope_digest = "a" * 64  # P_id identity-local scope digest
    open_domain_scope_digest = "d" * 64  # committed OpenDomain scope digest
    closure_digest = "c" * 64
    sir = replace(
        sir,
        application_closure_digest=closure_digest,
        anchor=replace(
            sir.anchor,
            context_ref="open-domain-scope-sha256:" + open_domain_scope_digest,
        ),
    )
    tenant_ref = protocol_context["rule_scope_context"]["tenant"]
    record, receipt_verifier, revocation_snapshot, revocation_verifier = build_receipt(
        target_structure_ref=sir.target_structure_ref,
        identity_contract_ref=sir.identity_contract_ref,
        scope_id=sir.scope_id,
        scope_digest=scope_digest,
        semantic_version=sir.semantic_version,
        tenant_ref=tenant_ref,
        evidence_snapshot_digest="e" * 64,
        now=now,
    )
    evidence_verifier = EvidenceVerifier(
        ref=sir.evidence_snapshot_ref,
        digest_value=sir.evidence_snapshot_digest,
        tenant_ref=tenant_ref,
        identity_scope_ref=(
            "open-domain-evidence-domain-by-scope-sha256:" + open_domain_scope_digest
        ),
        identity_scope_digest=record.receipt.scope_evidence_snapshot_digest,
    )
    candidate_id = "candidate:postgres-open-domain-sir-handoff:" + uuid.uuid4().hex
    candidate = SemanticCandidate(
        candidate_id=candidate_id,
        kind="STRUCTURE",
        payload={"target_structure_ref": sir.target_structure_ref},
        source_refs=("evidence:postgres-open-domain-handoff",),
        generator="test-semantic-service",
        generator_version="1.0.0",
        scope_id=sir.scope_id,
        status="PROPOSED_UNVERIFIED",
        scope_digest=open_domain_scope_digest,
    )
    candidate_digest = digest(asdict(candidate))
    sir = replace(
        sir,
        source_refs=(candidate_id,),
        source_map=tuple(
            replace(item, source_ref=candidate_id, content_hash=candidate_digest)
            for item in sir.source_map
        ),
    )
    candidate_record = CandidateRecord(
        candidate=candidate,
        state=CandidateState.VALIDATED_WITHIN_SCOPE,
        scope_id=sir.scope_id,
        claim_id="claim:postgres-open-domain-handoff",
        evidence_value=FourValue.TRUE,
        formal_status=CheckStatus.PASS,
    )
    candidate_result = OpenDomainCandidateResult(
        candidate_id=candidate_id,
        state=CandidateState.VALIDATED_WITHIN_SCOPE,
        version=1,
        admissible=True,
        evidence_value=FourValue.TRUE.value,
        evidence_snapshot_digest=sir.evidence_snapshot_digest,
        assessment_digest="f" * 64,
    )
    receipt = record.receipt
    suffix = receipt.receipt_ref.removeprefix("p-id-receipt-sha256:")
    binding = PIdIdentityProofBinding(
        target_structure_ref=receipt.target_structure_ref,
        proof_ref="proof:p-id:" + suffix,
        receipt_ref=receipt.receipt_ref,
        certificate_ref=receipt.certificate_ref,
        certificate_digest=receipt.certificate_digest,
        identity_contract_ref=receipt.identity_contract_ref,
        scope_digest=receipt.scope_digest,
        checker_version=receipt.checker_version,
    )
    result = OpenDomainRunResult(
        request_id="open-domain-request:postgres-handoff:" + uuid.uuid4().hex,
        claim_id="claim:postgres-open-domain-handoff",
        scope_id=sir.scope_id,
        candidates=(candidate_result,),
        completed_at=now.isoformat(),
        evidence_snapshot_digest=sir.evidence_snapshot_digest,
        input_scope_digest="b" * 64,
        result_scope_digest=open_domain_scope_digest,
        identity_lock_status="LOCKED_WITHIN_SCOPE",
        identity_bindings=(binding,),
        application_closure=SimpleNamespace(deterministic_closed=True, result_digest=closure_digest),
    )
    return {
        "sir": sir,
        "sir_context": sir_context,
        "now": now,
        "protocol_context": protocol_context,
        "backend_registry": backend_registry,
        "record": record,
        "receipt_verifier": receipt_verifier,
        "revocation_snapshot": revocation_snapshot,
        "revocation_verifier": revocation_verifier,
        "evidence_verifier": evidence_verifier,
        "candidate_id": candidate_id,
        "candidate_record": candidate_record,
        "result": result,
    }


def _create_request_snapshot_table(dsn, schema, factory):
    with factory() as connection:
        app_role = connection.execute("SELECT current_user").fetchone()[0]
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


def test_postgres_open_domain_bridge_persists_and_recovers_verified_commit(postgres_store):
    _store, dsn, schema, factory = postgres_store
    _create_request_snapshot_table(dsn, schema, factory)
    inputs = _bridge_inputs()
    now = inputs["now"]
    tenant_context = lambda: "tenant:pg-test"

    reference_request, _reference_sir = make_request_and_sir()
    readback_evidence_verifier = HMACEvidenceVerifier(
        b"pg-open-domain-readback-evidence-key-at-least-32-bytes",
        "evidence:pg-open-domain-readback:v1",
    )
    readback_evidence_store = PostgresEvidenceStore(
        factory,
        tenant_context=tenant_context,
        verifier=readback_evidence_verifier,
        initialize_schema=True,
    )
    observation_digest, observed_state_hash = populate_readback_evidence_store(
        readback_evidence_store, reference_request, now=now,
    )

    private = Ed25519PrivateKey.from_private_bytes(bytes([17]) * 32)
    signer = Ed25519ProtocolReceiptSigner(private, VERIFIER_ID)
    authorization_verifier = Ed25519AuthorizationVerifier(private.public_key(), VERIFIER_ID)
    execution_verifier = Ed25519ExecutionVerifier(
        private.public_key(), VERIFIER_ID, provider_ref=PROVIDER_REF,
    )
    readback_verifier = Ed25519ReadbackVerifier(
        private.public_key(),
        VERIFIER_ID,
        evidence_resolver=EvidenceStoreReadbackResolver(readback_evidence_store),
    )
    compensation_verifier = Ed25519CompensationVerifier(
        private.public_key(), VERIFIER_ID, provider_ref=PROVIDER_REF,
    )
    execution = Execution(signer)
    runtime = create_postgres_protocol_runtime(
        connection_factory=factory,
        tenant_context=tenant_context,
        authorization_verifier=authorization_verifier,
        execution_verifier=execution_verifier,
        readback_verifier=readback_verifier,
        compensation_verifier=compensation_verifier,
        validation_provider=Validation(),
        authorization_provider=Authorization(signer),
        execution_provider=execution,
        readback_provider=Readback(
            signer,
            observation_evidence_snapshot_digest=observation_digest,
            observed_state_hash=observed_state_hash,
        ),
        compensation_provider=Compensation(signer),
        clock=lambda: now,
    )
    assert runtime.verify_schema()

    service = OpenDomainProtocolHandoffService(
        candidate_store=CandidateStore(inputs["candidate_record"]),
        identity_record_store=IdentityRecordStore(inputs["record"]),
        identity_receipt_verifier=inputs["receipt_verifier"],
        revocation_snapshot_provider=RevocationProvider(inputs["revocation_snapshot"]),
        revocation_snapshot_verifier=inputs["revocation_verifier"],
        evidence_snapshot_verifier=inputs["evidence_verifier"],
        backend_registry=inputs["backend_registry"],
        protocol_runtime=runtime,
        validation_context_provider=lambda *_args, now, **_kwargs: validation_context(
            replace(inputs["sir_context"], now=now),
        ),
        protocol_context_provider=lambda *_args, **_kwargs: inputs["protocol_context"],
        clock=lambda: now,
    )
    handoff = service.handoff(
        inputs["result"], inputs["candidate_id"], inputs["sir"], now=now,
    )
    assert handoff.lifecycle_state == ProtocolState.VERIFIED_COMMITTED.value
    assert runtime.verify_protocol_integrity(handoff.protocol_id)
    assert runtime.protocol_store.verify_audit_chain(handoff.protocol_id)
    loaded_request, loaded_sir = runtime.load_pair(handoff.protocol_id)
    assert loaded_request.protocol_id == handoff.protocol_id
    assert loaded_request.sir_hash == handoff.sir_hash
    from lcse_nextgen.sir_v2 import sir_v2_hash
    assert sir_v2_hash(loaded_sir) == sir_v2_hash(inputs["sir"])

    # Recompose the runtime from durable stores to simulate a process restart.
    restarted_runtime = create_postgres_protocol_runtime(
        connection_factory=factory,
        tenant_context=tenant_context,
        authorization_verifier=authorization_verifier,
        execution_verifier=execution_verifier,
        readback_verifier=readback_verifier,
        compensation_verifier=compensation_verifier,
        validation_provider=Validation(),
        authorization_provider=Authorization(signer),
        execution_provider=execution,
        readback_provider=Readback(
            signer,
            observation_evidence_snapshot_digest=observation_digest,
            observed_state_hash=observed_state_hash,
        ),
        compensation_provider=Compensation(signer),
        clock=lambda: now,
    )
    resumed = restarted_runtime.resume(handoff.protocol_id)
    assert resumed.state is ProtocolState.VERIFIED_COMMITTED
    assert execution.execute_calls == 1
    assert restarted_runtime.verify_protocol_integrity(handoff.protocol_id)
    assert restarted_runtime.protocol_store.verify_audit_chain(handoff.protocol_id)

    # A different authenticated tenant cannot load either durable snapshot.
    other_tenant_runtime = create_postgres_protocol_runtime(
        connection_factory=factory,
        tenant_context=lambda: "tenant:other",
        authorization_verifier=authorization_verifier,
        execution_verifier=execution_verifier,
        readback_verifier=readback_verifier,
        compensation_verifier=compensation_verifier,
        validation_provider=Validation(),
        authorization_provider=Authorization(signer),
        execution_provider=execution,
        readback_provider=Readback(
            signer,
            observation_evidence_snapshot_digest=observation_digest,
            observed_state_hash=observed_state_hash,
        ),
        compensation_provider=Compensation(signer),
        clock=lambda: now,
    )
    with pytest.raises(KeyError):
        other_tenant_runtime.load_pair(handoff.protocol_id)
    assert other_tenant_runtime.protocol_store.get(handoff.protocol_id) is None
    assert execution.execute_calls == 1
