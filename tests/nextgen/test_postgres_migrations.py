from concurrent.futures import ThreadPoolExecutor
import os
import hashlib
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

psycopg = pytest.importorskip("psycopg")

from lcse_nextgen.eag_ps import digest, generate_finite_candidates
from lcse_nextgen.eag_ps_discovery import PredicateProposalV1

from lcse_nextgen.postgres_migrations import apply_migrations
from lcse_nextgen.postgres_protocol_store import PostgresProtocolStore
from lcse_nextgen.postgres_proof_revalidation_store import PostgresProofRevalidationStore
from lcse_nextgen.postgres_evidence_store import PostgresEvidenceStore
from lcse_nextgen.postgres_candidate_store import PostgresCandidateStore
from lcse_nextgen.postgres_rule_store import PostgresRuleStore
from lcse_nextgen.postgres_operation_store import PostgresOperationStore
from lcse_nextgen.postgres_plan_context_store import PostgresPlanContextStore
from lcse_nextgen.postgres_locality_store import PostgresLocalScopeStore
from lcse_nextgen.postgres_backend_registry_store import PostgresBackendRegistryStore
from lcse_nextgen.postgres_rule_expression_store import PostgresRuleExpressionStore
from lcse_nextgen.postgres_open_domain_run_store import PostgresOpenDomainRunStore
from lcse_nextgen.postgres_tenant_rate_limiter import (
    PostgresTenantRateLimiter, TenantRateLimitPolicy,
)
from lcse_nextgen.postgres_claim_authorizer import PostgresClaimAuthorizer
from lcse_nextgen.postgres_token_revocation_checker import PostgresTokenRevocationChecker
from lcse_nextgen.postgres_protocol_request_store import PostgresProtocolRequestStore
from lcse_nextgen.postgres_proof_target_contract_store import PostgresProofTargetContractStore
from lcse_nextgen.postgres_ecological_relation_proof_artifact_store import (
    PostgresEcologicalRelationProofArtifactStore,
)
from lcse_nextgen.postgres_ps_identity_store import PostgresPSIdentityRecordStore
from lcse_nextgen.postgres_ps_identity_contract_store import PostgresPSIdentityTargetContractStore
from lcse_nextgen.postgres_ps_predicate_proposal_batch_store import PostgresPSPredicateProposalBatchStore
from lcse_nextgen.ps_identity_sources import (
    Ed25519PSIdentityTargetContractSigner, Ed25519PSIdentityTargetContractVerifier,
    PSIdentityTargetContractRenewalService, PSIdentityTargetContractV1,
    PSIdentityTargetContractTerms, PSIdentityTargetContractApprovalRequestV1,
    PSIdentityTargetContractApprovalSigner, Ed25519PSIdentityTargetContractApprovalVerifier,
    PSIdentityTargetContractApprovalRenewalServiceV1, EvidenceBackedPSReductionSourceResolver,
)
from lcse_nextgen.ps_identity import (
    Ed25519PSIdentityReceiptSigner, PSIdentityRecord,
    PSIdentityTargetContractRenewalRequest,
)
from lcse_nextgen.ecological_relation_replay import (
    EcologicalProofObligationBinding, EcologicalParticipantIdentityProofBinding,
    EcologicalProofReferenceBinding,
    EcologicalRelationProofArtifact,
    seal_ecological_relation_proof_artifact,
)
from lcse_nextgen.relation_semantics import EcologicalRelationKind
from lcse_nextgen.proof_target_contract import HMACProofTargetContractAuthority
from lcse_nextgen.proof_revalidation import HMACProofRevalidationVerifier
from lcse_nextgen.rules import HMACRuleAuthorityVerifier
from lcse_nextgen.postgres_proof_revalidation_runtime import (
    create_postgres_proof_revalidation_runtime,
)
from test_protocol_coordinator import (
    make_request_and_sir, Validation, Authorization, Execution, Readback,
    Compensation, PROVIDER_REF, VERIFIER_ID, populate_readback_evidence_store,
)
from lcse_nextgen.postgres_open_domain_application import create_postgres_open_domain_application
from lcse_nextgen.postgres_protocol_runtime import create_postgres_protocol_runtime
from lcse_nextgen import (
    Ed25519AuthorizationVerifier, Ed25519ExecutionVerifier,
    Ed25519ReadbackVerifier, Ed25519CompensationVerifier,
    Ed25519ProtocolReceiptSigner, EvidenceStoreReadbackResolver,
)
from lcse_nextgen.open_domain_application import TenantContextProvider
from lcse_nextgen.backend_registry import (
    BackendProfileRecord, BackendResolutionStatus, HMACBackendAuthorityVerifier,
)
from lcse_nextgen.compiler import BackendCapabilityProfile
from lcse_nextgen.candidates import HMACCandidateFormalVerifier, CandidateState
from lcse_nextgen.evidence import HMACEvidenceVerifier, HMACEvidenceRevocationVerifier
from lcse_nextgen.model import CheckStatus, SemanticCandidate
from lcse_nextgen.evidence import EvidenceGraph
from lcse_nextgen.open_domain import OpenDomainPipeline, OpenDomainRequest, EvidenceBundle
from lcse_nextgen.open_domain_scope import (
    EvidenceDomainSnapshot, ObjectDomainEntry, ObjectDomainSnapshot,
    OpenDomainScopeSnapshot, SemanticBinding, SemanticDomainSnapshot,
)
from lcse_nextgen.protocol import ProtocolLifecycle, ProtocolState
from lcse_nextgen.locality import LocalScope, LocalProofRecord, ProofKind, ScopeExpansionDelta
from lcse_nextgen.proof_revalidation import (
    build_proof_revalidation_plan, HMACProofRevalidationVerifier, ProofRevalidationStatus,
)
from lcse_nextgen.locality import LocalScope, LocalProofRecord, ProofKind, ScopeExpansionDelta, ProofImpactKind
from lcse_nextgen.rules import (
    HMACRuleAuthorityVerifier, RuleConflictPolicy, RuleLevel, RuleRecord, RuleStatus,
    RuleResolutionStatus,
)
from lcse_nextgen.model import (
    IdentityChangePolicy, OperationCategory, OperationContract, OperationFootprint,
    OperationLawProfile,
)
from lcse_nextgen.operations import (
    HMACOperationAuthorityVerifier, OperationDefinitionRecord, OperationResolutionStatus,
)
from lcse_nextgen.plan_context_registry import (
    HMACPlanContextAuthorityVerifier, PlanContextDefinitionRecord,
)
from lcse_nextgen.planning_contracts import (
    ResourceBudgetSnapshot, TerminationSnapshot, PlanContextStatus,
)
from lcse_nextgen.model import ThinkGraph
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceRecord, EvidenceVerification, HMACEvidenceVerifier,
    HMACEvidenceRevocationVerifier,
)
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.model import FourValue, SideEffectClass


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
    app_factory.admin_factory = migration_factory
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
    assert applied == tuple(f"{version:03d}" for version in range(1, 55))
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
    evidence_store = PostgresEvidenceStore(
        app_factory, tenant_context=lambda: "tenant:migrated-a",
        verifier=HMACEvidenceVerifier(
            b"migrated-evidence-verifier-key-at-least-32-bytes", "evidence:migrated:v1",
        ),
        revocation_verifier=HMACEvidenceRevocationVerifier(
            b"migrated-evidence-revocation-key-at-least-32", "revocation:migrated:v1",
        ),
    )
    assert evidence_store.verify_schema()

    proof_now = datetime.now(timezone.utc)
    old_scope = LocalScope(
        "tenant:migrated-a", "target:proof-migration", "anchor:proof-migration",
        "universe:proof-migration:1", "goal:proof-migration", "sem:proof-migration",
        "rules:proof-migration", "evidence:proof-migration:1", "precision:exact",
        ("assumption:bounded",), tenant_ref="tenant:migrated-a",
    )
    historical_proof = LocalProofRecord(
        "proof:migration", old_scope, ProofKind.INSTANCE,
        ("dep:identity",), ("evidence:proof-migration:1",),
        ("assumption:bounded",), "a" * 64, "checker:1",
    )
    from dataclasses import replace as dataclass_replace
    new_scope = dataclass_replace(
        old_scope, evidence_snapshot_digest="evidence:proof-migration:2",
    )
    proof_plan = build_proof_revalidation_plan(
        (historical_proof,),
        ScopeExpansionDelta(new_scope, revoked_evidence_refs=("evidence:proof-migration:1",)),
        now=proof_now,
    )
    proof_store.register_plan(proof_plan, (historical_proof,), now=proof_now)
    assert len(proof_plan.tasks) == 1
    assert proof_store.verify_integrity()
    with app_factory() as connection:
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:migrated-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_proof_revalidation_task SET version=version+2 WHERE task_id=%s",
                (proof_plan.tasks[0].task_id,),
            )
        connection.rollback()
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:migrated-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_proof_revalidation_event_head SET last_sequence=999,last_hash='forged'"
            )
        connection.rollback()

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

        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:migrated-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_protocol_lifecycle "
                "SET payload_json=jsonb_set(payload_json,'{request_hash}',to_jsonb(%s::text)) "
                "WHERE protocol_id=%s",
                ("f" * 64, record_a.protocol_id),
            )
        connection.rollback()


def test_migration_checksum_drift_is_rejected(tmp_path):
    from lcse_nextgen.postgres_migrations import load_migrations

    first = tmp_path / "001_first.sql"
    first.write_text("SELECT 1;", encoding="utf-8")
    migration = load_migrations(tmp_path)[0]
    assert migration.version == "001"
    assert len(migration.checksum) == 64
    first.write_text("SELECT 2;", encoding="utf-8")
    assert load_migrations(tmp_path)[0].checksum != migration.checksum


def test_postgres_evidence_store_is_tenant_isolated_and_revocations_are_signed(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    evidence_verifier = HMACEvidenceVerifier(
        b"postgres-evidence-store-verifier-key-at-least-32", "evidence:pg:v1",
    )
    revocation_verifier = HMACEvidenceRevocationVerifier(
        b"postgres-evidence-store-revocation-key-at-least-32", "revocation:pg:v1",
    )
    tenant_a = PostgresEvidenceStore(
        app_factory, tenant_context=lambda: "tenant:evidence-a",
        verifier=evidence_verifier, revocation_verifier=revocation_verifier,
    )
    tenant_b = PostgresEvidenceStore(
        app_factory, tenant_context=lambda: "tenant:evidence-b",
        verifier=evidence_verifier, revocation_verifier=revocation_verifier,
    )
    claim_a = ClaimRecord(
        "claim:shared", "subject:a", "predicate:active", "true", "scope:a", "sem:1",
    )
    claim_b = ClaimRecord(
        "claim:shared", "subject:b", "predicate:active", "true", "scope:b", "sem:1",
    )
    assert tenant_a.register_claim(claim_a)
    assert tenant_b.register_claim(claim_b)
    assert not tenant_a.register_claim(claim_a)

    def make_record(claim, evidence_id, source):
        payload = {"source": source, "active": True}
        return EvidenceRecord(
            evidence_id, claim.claim_id, "SUPPORTS", "source:" + source, "family:registry",
            claim.scope_id, (now - timedelta(minutes=1)).isoformat(), payload,
            digest(payload), EvidenceVerification.VERIFIED,
            (now + timedelta(hours=1)).isoformat(), ("source-doc:" + source,),
        )
    record_a = make_record(claim_a, "evidence:shared", "a")
    record_b = make_record(claim_b, "evidence:shared", "b")
    receipt_a = evidence_verifier.sign(
        record_a, verified_at=now.isoformat(), expires_at=(now + timedelta(minutes=30)).isoformat(),
    )
    receipt_b = evidence_verifier.sign(
        record_b, verified_at=now.isoformat(), expires_at=(now + timedelta(minutes=30)).isoformat(),
    )
    assert tenant_a.append_evidence(record_a, receipt=receipt_a, now=now)
    assert tenant_b.append_evidence(record_b, receipt=receipt_b, now=now)
    assert not tenant_a.append_evidence(record_a, receipt=receipt_a, now=now)
    graph_a = tenant_a.graph()
    graph_b = tenant_b.graph()
    assert graph_a.assess(
        claim_a.claim_id, claim_a.scope_id, now=now,
    ).value is FourValue.TRUE
    assert graph_b.assess(
        claim_b.claim_id, claim_b.scope_id, now=now,
    ).value is FourValue.TRUE
    assert graph_a.source_snapshot_digest == tenant_a.snapshot().snapshot_digest
    assert graph_b.source_snapshot_digest == tenant_b.snapshot().snapshot_digest
    assert graph_a.source_tenant_ref == "tenant:evidence-a"
    assert graph_b.source_tenant_ref == "tenant:evidence-b"

    revocation = revocation_verifier.sign(
        record_a.evidence_id, "WITHDRAWN", "revoker:tenant-a", now.isoformat(),
    )
    assert tenant_a.revoke_evidence(record_a.evidence_id, receipt=revocation)
    revoked_snapshot = tenant_a.snapshot()
    assert revoked_snapshot.records[0].verification is EvidenceVerification.REVOKED
    assert revoked_snapshot.revocation_receipts == (revocation,)
    assert tenant_a.graph().verify_revocation(record_a.evidence_id, now=now)
    revoked_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        revoked_snapshot, claim_id=claim_a.claim_id, scope_id=claim_a.scope_id,
    )
    assert revoked_domain.entries[0].status == "REVOKED"
    assert tenant_b.snapshot().records[0].verification is EvidenceVerification.VERIFIED
    scoped_snapshot = tenant_b.snapshot_for_scope(claim_b.claim_id, claim_b.scope_id)
    scoped_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        scoped_snapshot, claim_id=claim_b.claim_id, scope_id=claim_b.scope_id,
    )
    full_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        tenant_b.snapshot(), claim_id=claim_b.claim_id, scope_id=claim_b.scope_id,
    )
    assert scoped_domain.snapshot_ref == full_domain.snapshot_ref
    assert scoped_snapshot.records == (record_b,)

    related_claim = ClaimRecord(
        "claim:related", "subject:b", "predicate:related", "object:x", "scope:b", "sem:1",
    )
    assert tenant_b.register_claim(related_claim)
    related_record = make_record(related_claim, "evidence:z-related", "b-related")
    related_receipt = evidence_verifier.sign(
        related_record, verified_at=now.isoformat(),
        expires_at=(now + timedelta(minutes=30)).isoformat(),
    )
    assert tenant_b.append_evidence(related_record, receipt=related_receipt, now=now)
    multi_claim_snapshot = tenant_b.snapshot_for_claims(
        ("claim:related", "claim:shared"), "scope:b",
    )
    assert multi_claim_snapshot.tenant_ref == "tenant:evidence-b"
    assert tuple(item.claim_id for item in multi_claim_snapshot.claims) == (
        "claim:related", "claim:shared",
    )
    assert {item.evidence_id for item in multi_claim_snapshot.records} == {
        "evidence:shared", "evidence:z-related",
    }
    multi_claim_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        multi_claim_snapshot,
        claim_ids=("claim:related", "claim:shared"),
        scope_id="scope:b",
    )
    assert {item.claim_ref for item in multi_claim_domain.entries} == {
        "claim:related", "claim:shared",
    }
    assert tenant_a.verify_integrity() and tenant_b.verify_integrity()

    with app_factory() as connection:
        assert connection.execute(
            "SELECT count(*) FROM lcse_evidence_claim"
        ).fetchone()[0] == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_evidence_record SET record_digest='tampered'"
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_evidence_event SET event_hash='tampered'"
            )
        connection.rollback()
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:evidence-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_evidence_event_head SET last_sequence=999,last_hash='forged'"
            )
        connection.rollback()


def test_postgres_evidence_store_rejects_invalid_receipt_without_mutation(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    verifier = HMACEvidenceVerifier(
        b"postgres-evidence-invalid-receipt-key-at-least-32", "evidence:invalid:v1",
    )
    store = PostgresEvidenceStore(
        app_factory, tenant_context=lambda: "tenant:evidence-invalid", verifier=verifier,
    )
    claim = ClaimRecord("claim:invalid", "subject:invalid", "predicate:p", "object:o", "scope:invalid", "sem:1")
    store.register_claim(claim)
    payload = {"source": "invalid"}
    record = EvidenceRecord(
        "evidence:invalid", claim.claim_id, "SUPPORTS", "source:invalid", "family:test",
        claim.scope_id, now.isoformat(), payload, digest(payload), EvidenceVerification.VERIFIED,
    )
    receipt = verifier.sign(
        record, verified_at=now.isoformat(), expires_at=(now + timedelta(minutes=5)).isoformat(),
    )
    from dataclasses import replace
    forged = replace(receipt, signature="0" * 64)
    with pytest.raises(ValueError, match="EVIDENCE_VERIFICATION_RECEIPT_INVALID"):
        store.append_evidence(record, receipt=forged, now=now)
    assert store.snapshot().records == ()
    assert store.verify_integrity()


def test_postgres_candidate_store_persists_cas_receipts_and_tenant_identity(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    evidence_verifier = HMACEvidenceVerifier(
        b"postgres-candidate-evidence-key-at-least-32-bytes", "candidate:evidence:v1",
    )
    formal_verifier = HMACCandidateFormalVerifier(
        b"postgres-candidate-formal-key-at-least-32-bytes", "candidate:formal:v1",
    )
    tenant_a = PostgresCandidateStore(
        app_factory, tenant_context=lambda: "tenant:candidate-a",
        verifier=evidence_verifier, formal_verifier=formal_verifier,
    )
    tenant_b = PostgresCandidateStore(
        app_factory, tenant_context=lambda: "tenant:candidate-b",
        verifier=evidence_verifier, formal_verifier=formal_verifier,
    )
    candidate_a = SemanticCandidate(
        "candidate:shared", "RELATION", {"predicate": "active"},
        ("evidence:candidate-a",), "generator:test", "1.0", "scope:a",
        scope_digest="a" * 64,
    )
    candidate_b = SemanticCandidate(
        "candidate:shared", "RELATION", {"predicate": "inactive"},
        ("evidence:candidate-b",), "generator:test", "1.0", "scope:b",
        scope_digest="b" * 64,
    )
    claim_a = ClaimRecord("claim:candidate-a", "subject:a", "predicate:active", "true", "scope:a", "sem:1")
    claim_b = ClaimRecord("claim:candidate-b", "subject:b", "predicate:active", "true", "scope:b", "sem:1")
    record_a, created = tenant_a.register(candidate_a, scope_id="scope:a", claim_id=claim_a.claim_id)
    assert created and record_a.version == 1
    assert tenant_b.register(candidate_b, scope_id="scope:b", claim_id=claim_b.claim_id)[1]
    assert not tenant_a.register(candidate_a, scope_id="scope:a", claim_id=claim_a.claim_id)[1]

    formal_receipt = formal_verifier.sign(
        candidate_a, scope_id="scope:a", status=CheckStatus.PASS,
        checked_at=now.isoformat(), expires_at=(now + timedelta(hours=1)).isoformat(),
    )
    second = tenant_a.mark_well_formed(
        candidate_a.candidate_id, expected_version=1, receipt=formal_receipt, now=now,
    )
    assert second.state is CandidateState.WELL_FORMED and second.version == 2

    payload = {"assertion": "active"}
    evidence_record = EvidenceRecord(
        "evidence:candidate-a", claim_a.claim_id, "SUPPORTS", "source:candidate-a",
        "family:registry", "scope:a", now.isoformat(), payload, digest(payload),
        EvidenceVerification.VERIFIED, (now + timedelta(hours=1)).isoformat(),
    )
    evidence_receipt = evidence_verifier.sign(
        evidence_record, verified_at=now.isoformat(),
        expires_at=(now + timedelta(minutes=30)).isoformat(),
    )
    graph = EvidenceGraph(
        (claim_a,), (evidence_record,), verification_receipts=(evidence_receipt,),
        verifier=evidence_verifier,
    )
    assessment = graph.assess(
        claim_a.claim_id, "scope:a", now=now,
        evidence_ids=("evidence:candidate-a",), subject_ref=candidate_a.candidate_id,
    )
    third = tenant_a.assess(
        candidate_a.candidate_id, expected_version=2, assessment=assessment, now=now,
    )
    assert third.state is CandidateState.VALIDATED_WITHIN_SCOPE and third.version == 3
    assert tenant_a.is_admissible(candidate_a.candidate_id, now=now)
    assert tenant_a.get(candidate_a.candidate_id) == third
    assert tenant_b.get(candidate_b.candidate_id).candidate == candidate_b
    assert tenant_a.snapshot().snapshot_digest
    assert tenant_a.verify_integrity() and tenant_b.verify_integrity()

    with app_factory() as connection:
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:candidate-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_candidate SET record_json=jsonb_set(record_json,'{candidate,kind}','\"FORGED\"') "
                "WHERE candidate_id=%s", (candidate_a.candidate_id,),
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_candidate_event SET event_hash='tampered'"
            )
        connection.rollback()
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:candidate-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_candidate_event_head SET last_sequence=999,last_hash='forged'"
            )
        connection.rollback()


def test_postgres_candidate_store_rejects_stale_versions_without_mutation(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    verifier = HMACCandidateFormalVerifier(
        b"postgres-candidate-cas-formal-key-at-least-32-bytes", "candidate:cas:v1",
    )
    evidence_verifier = HMACEvidenceVerifier(
        b"postgres-candidate-cas-evidence-key-at-least-32", "candidate:cas-evidence:v1",
    )
    store = PostgresCandidateStore(
        app_factory, tenant_context=lambda: "tenant:candidate-cas",
        verifier=evidence_verifier, formal_verifier=verifier,
    )
    candidate = SemanticCandidate(
        "candidate:cas", "OBJECT", {}, (), "generator:test", "1", "scope:cas",
    )
    store.register(candidate, scope_id="scope:cas", claim_id="claim:cas")
    receipt = verifier.sign(
        candidate, scope_id="scope:cas", status=CheckStatus.PASS,
        checked_at=datetime.now(timezone.utc).isoformat(),
        expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
    )
    with pytest.raises(ValueError, match="STALE_VERSION"):
        store.mark_well_formed(
            candidate.candidate_id, expected_version=2, receipt=receipt,
        )
    assert store.get(candidate.candidate_id).version == 1
    assert store.verify_integrity()


def test_open_domain_pipeline_runs_on_postgres_evidence_and_candidate_ports(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    evidence_verifier = HMACEvidenceVerifier(
        b"postgres-open-domain-evidence-key-at-least-32", "open-domain:evidence:v1",
    )
    formal_verifier = HMACCandidateFormalVerifier(
        b"postgres-open-domain-formal-key-at-least-32", "open-domain:formal:v1",
    )
    claim = ClaimRecord(
        "claim:postgres-open-domain", "subject:postgres", "predicate:active",
        "true", "scope:postgres-open-domain", "sem:1",
    )
    payload = {"assertion": "active", "source": "postgres"}
    record = EvidenceRecord(
        "evidence:postgres-open-domain", claim.claim_id, "SUPPORTS",
        "source:postgres", "family:registry", claim.scope_id,
        now.isoformat(), payload, digest(payload), EvidenceVerification.VERIFIED,
        (now + timedelta(hours=1)).isoformat(), ("source-doc:postgres",),
    )
    receipt = evidence_verifier.sign(
        record, verified_at=now.isoformat(),
        expires_at=(now + timedelta(minutes=30)).isoformat(),
    )
    candidate = SemanticCandidate(
        "candidate:postgres-open-domain", "RELATION", {"predicate": "active"},
        (), "generator:postgres", "1.0", claim.scope_id,
    )
    class Generator:
        calls = 0
        def generate(self, request):
            self.calls += 1
            return (candidate,)

    class Provider:
        calls = 0
        def collect(self, candidate, claim, *, now):
            self.calls += 1
            return (EvidenceBundle(record, receipt),)

    class Checker:
        def assess(self, candidate, *, scope_id, now):
            return formal_verifier.sign(
                candidate, scope_id=scope_id, status=CheckStatus.PASS,
                checked_at=now.isoformat(), expires_at=(now + timedelta(minutes=20)).isoformat(),
            )

    from lcse_nextgen.postgres_open_domain_runtime import create_postgres_open_domain_runtime
    runtime = create_postgres_open_domain_runtime(
        generator=Generator(), evidence_provider=Provider(), formal_checker=Checker(),
        connection_factory=app_factory, tenant_context=lambda: "tenant:open-domain",
        evidence_verifier=evidence_verifier, formal_verifier=formal_verifier,
    )
    pipeline = runtime.pipeline
    evidence_store = runtime.evidence_store
    candidate_store = runtime.candidate_store
    run_store = runtime.run_store
    certificate_store = runtime.proof_certificate_store
    assert pipeline.require_durable_journal
    request = OpenDomainRequest(
        "request:postgres-open-domain", claim, claim.scope_id,
        "validate the candidate against the frozen evidence graph",
    )
    result = pipeline.run(request, now=now)
    assert len(result.candidates) == 1
    assert result.candidates[0].admissible
    assert result.candidates[0].state is CandidateState.VALIDATED_WITHIN_SCOPE
    assert candidate_store.is_admissible(candidate.candidate_id, now=now)
    assert run_store.get(request.request_id).state == "COMPLETED"
    assert run_store.verify_integrity()
    assert certificate_store.verify_integrity()
    replay = pipeline.run(request, now=now + timedelta(minutes=1))
    assert replay == result
    assert pipeline.generator.calls == 1
    assert pipeline.evidence_provider.calls == 1
    assert evidence_store.verify_integrity() and candidate_store.verify_integrity()


def test_postgres_rule_store_persists_signed_l0_l2_rules_and_resolves_tenant_locally(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    authority = HMACRuleAuthorityVerifier(
        b"postgres-rule-authority-key-at-least-32-bytes!!", "rule:postgres:v1",
    )

    class Refinement:
        def proves_tightening(self, lower_rule, higher_rule, *, now):
            return CheckStatus.PASS

    class Conflict:
        def compatible(self, left, right, *, now):
            return CheckStatus.PASS

    tenant_a = PostgresRuleStore(
        app_factory, tenant_context=lambda: "tenant:rules-a",
        authority_verifier=authority, refinement_checker=Refinement(), conflict_checker=Conflict(),
    )
    tenant_b = PostgresRuleStore(
        app_factory, tenant_context=lambda: "tenant:rules-b",
        authority_verifier=authority, refinement_checker=Refinement(), conflict_checker=Conflict(),
    )

    def make_rule(rule_id, level, tenant):
        return RuleRecord(
            rule_id, level, "rule " + rule_id, {"tenant": tenant},
            "issuer:" + level.value, "role:" + level.value, "approval:" + rule_id,
            "source:" + rule_id, "a" * 64, "1.0.0",
            (now - timedelta(minutes=1)).isoformat(), "",
            RuleConflictPolicy.DENY, (), ("source-attestation",), RuleStatus.ACTIVE,
            "dsl:" + rule_id, "b" * 64, "sem:1",
            (now - timedelta(minutes=2)).isoformat(),
        )

    for level in (RuleLevel.L0, RuleLevel.L1, RuleLevel.L2):
        rule = make_rule("core:" + level.value, level, "tenant:rules-a")
        receipt = authority.sign(
            rule, action="PUBLISH", issued_at=(now - timedelta(seconds=30)).isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
        )
        assert tenant_a.register(rule, receipt, now=now)
        assert not tenant_a.register(rule, receipt, now=now)
    rule_b = make_rule("core:L0", RuleLevel.L0, "tenant:rules-b")
    receipt_b = authority.sign(
        rule_b, action="PUBLISH", issued_at=(now - timedelta(seconds=30)).isoformat(),
        expires_at=(now + timedelta(hours=1)).isoformat(),
    )
    assert tenant_b.register(rule_b, receipt_b, now=now)

    resolved = tenant_a.resolve({"tenant": "tenant:rules-a"}, now=now)
    assert resolved.status is RuleResolutionStatus.ACCEPTED
    assert resolved.selected_rule_ids == ("core:L0", "core:L1", "core:L2")
    exact_rule = tenant_a.get_rule("rule:core:L0", "1.0.0", now=now)
    assert exact_rule is not None and exact_rule.rule_id == "core:L0"
    assert tenant_a.get_rule("rule:missing", "1.0.0", now=now) is None
    assert tenant_a.snapshot().snapshot_digest
    assert tenant_a.verify_integrity() and tenant_b.verify_integrity()
    assert tenant_b.snapshot().rules[0].scope["tenant"] == "tenant:rules-b"

    with app_factory() as connection:
        assert connection.execute("SELECT count(*) FROM lcse_rule_record").fetchone()[0] == 0
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:rules-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_rule_event_head SET last_sequence=999,last_hash='forged'"
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute("UPDATE lcse_rule_record SET rule_digest='forged'")
        connection.rollback()


def test_postgres_operation_store_persists_signed_definitions_per_tenant(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    authority = HMACOperationAuthorityVerifier(
        b"postgres-operation-authority-key-at-least-32-bytes", "operation:postgres:v1",
    )
    tenant_a = PostgresOperationStore(
        app_factory, tenant_context=lambda: "tenant:operations-a", authority_verifier=authority,
    )
    tenant_b = PostgresOperationStore(
        app_factory, tenant_context=lambda: "tenant:operations-b", authority_verifier=authority,
    )

    def make_record(operation_id, scope_id):
        operation = OperationContract(
            operation_id, "1.0.0", ("Account",), "Account",
            (IdentityChangePolicy.PRESERVE,), ("pre:account",), ("post:account",),
            "domain:account", scope_id, "effect:account", "error:account", "resource:account",
            False, OperationLawProfile(), OperationFootprint(), OperationCategory.TRANSFORM,
        )
        return OperationDefinitionRecord(
            operation, "issuer:postgres", "role:operations", "approval:" + scope_id,
            "source:operation", "a" * 64, (now - timedelta(minutes=2)).isoformat(),
            (now - timedelta(minutes=1)).isoformat(), (now + timedelta(hours=1)).isoformat(),
        )

    record_a = make_record("operation:shared", "scope:operations-a")
    record_b = make_record("operation:shared", "scope:operations-b")
    def sign(record):
        return authority.sign(
            record, action="PUBLISH", issued_at=(now - timedelta(seconds=30)).isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
        )
    receipt_a, receipt_b = sign(record_a), sign(record_b)
    assert tenant_a.register(record_a, receipt_a, now=now)
    assert not tenant_a.register(record_a, receipt_a, now=now)
    assert tenant_b.register(record_b, receipt_b, now=now)
    resolved = tenant_a.resolve(
        "operation:shared", "1.0.0", "scope:operations-a", now=now,
    )
    assert resolved.status is OperationResolutionStatus.ACCEPTED
    assert resolved.record.operation == record_a.operation
    assert tenant_a.snapshot().records == (record_a,)
    assert tenant_b.snapshot().records == (record_b,)
    assert tenant_a.verify_integrity() and tenant_b.verify_integrity()

    with app_factory() as connection:
        assert connection.execute("SELECT count(*) FROM lcse_operation_definition").fetchone()[0] == 0
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:operations-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_operation_event_head SET last_sequence=999,last_hash='forged'"
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute("UPDATE lcse_operation_definition SET definition_digest='forged'")
        connection.rollback()


def test_postgres_plan_context_store_resolves_signed_thinkgraph_contracts_per_tenant(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    authority = HMACPlanContextAuthorityVerifier(
        b"postgres-plan-context-authority-key-at-least-32", "plan-context:postgres:v1",
    )
    tenant_a = PostgresPlanContextStore(
        app_factory, tenant_context=lambda: "tenant:plan-context-a", authority_verifier=authority,
    )
    tenant_b = PostgresPlanContextStore(
        app_factory, tenant_context=lambda: "tenant:plan-context-b", authority_verifier=authority,
    )

    def make_record(scope_id):
        budget = ResourceBudgetSnapshot(
            "budget:shared", scope_id, 10, 4, 10, 60000, 20, "1.0",
        )
        termination = TerminationSnapshot(
            "termination:shared", scope_id, 10, "proof:termination", "1.0",
        )
        return PlanContextDefinitionRecord(
            budget, termination, ("merge:union",), (("resource:one", 2),),
            "issuer:plan", "role:planner", "approval:" + scope_id,
            "source:plan-context", "a" * 64,
            (now - timedelta(minutes=2)).isoformat(),
            (now - timedelta(minutes=1)).isoformat(),
            (now + timedelta(hours=1)).isoformat(),
        )

    record_a = make_record("scope:plan-a")
    record_b = make_record("scope:plan-b")
    def sign(record):
        return authority.sign(
            record, issued_at=(now - timedelta(minutes=1)).isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
        )
    assert tenant_a.register(record_a, sign(record_a), now=now)
    assert not tenant_a.register(record_a, sign(record_a), now=now)
    assert tenant_b.register(record_b, sign(record_b), now=now)

    graph = ThinkGraph("graph:plan", (), (), (), 0, "budget:shared", "termination:shared")
    result_a = tenant_a.resolve(graph, "scope:plan-a", now=now)
    result_b = tenant_b.resolve(graph, "scope:plan-b", now=now)
    assert result_a.status is PlanContextStatus.ACCEPTED
    assert result_b.status is PlanContextStatus.ACCEPTED
    assert result_a.snapshot.resource_budget == record_a.resource_budget
    assert tenant_a.snapshot().records == (record_a,)
    assert tenant_b.snapshot().records == (record_b,)
    assert tenant_a.verify_integrity() and tenant_b.verify_integrity()

    with app_factory() as connection:
        assert connection.execute(
            "SELECT count(*) FROM lcse_plan_context_definition"
        ).fetchone()[0] == 0
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:plan-context-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_plan_context_event_head SET last_sequence=999,last_hash='forged'"
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_plan_context_definition SET definition_digest='forged'"
            )
        connection.rollback()


def test_postgres_local_scope_store_preserves_tenant_bound_proof_lineage(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    tenant_a = PostgresLocalScopeStore(
        app_factory, tenant_context=lambda: "tenant:local-a",
    )
    tenant_b = PostgresLocalScopeStore(
        app_factory, tenant_context=lambda: "tenant:local-b",
    )

    def make_scope(tenant_ref, *, universe="universe:v1", related_claim_refs=()):
        return LocalScope(
            "scope:shared", "target:1", "anchor:1", universe,
            "target-contract:v1", "semantic:v1", "rules:v1",
            "evidence:snapshot:v1", "precision:exact", ("assumption:bounded",),
            tenant_ref=tenant_ref, related_claim_refs=tuple(related_claim_refs),
        )

    def make_proof(scope):
        return LocalProofRecord(
            "proof:shared", scope, ProofKind.INSTANCE,
            ("dependency:identity",), ("evidence:1",), ("assumption:bounded",),
            "a" * 64, "checker:reference:1",
        )

    scope_a = make_scope("tenant:local-a", related_claim_refs=("claim:relation:a",))
    scope_b = make_scope("tenant:local-b")
    first_a = tenant_a.create_scope(scope_a, now=now)
    first_b = tenant_b.create_scope(scope_b, now=now)
    assert first_a.version == first_b.version == 1
    assert tenant_a.create_scope(scope_a, now=now) == first_a
    proof_status = tenant_a.record_proof(make_proof(scope_a), now=now)
    assert proof_status.verification_status == "RECORDED_UNVERIFIED"
    assert tenant_a.get_proof("proof:shared") == proof_status

    expanded_scope = make_scope(
        "tenant:local-a", universe="universe:v2",
        related_claim_refs=("claim:relation:a", "claim:relation:b"),
    )
    expanded = tenant_a.expand_scope(
        ScopeExpansionDelta(
            expanded_scope, added_object_refs=("object:new",),
            changed_dependency_refs=("claim:relation:b",),
        ),
        expected_version=1, now=now,
    )
    impact = tenant_a.get_proof_impact("proof:shared", expanded.scope_digest)
    assert expanded.version == 2
    assert impact is not None and impact.impact is ProofImpactKind.PRESERVED_OLD_SCOPE_ONLY
    assert tenant_a.get_scope("scope:shared").scope == expanded_scope
    assert tenant_a.get_scope("scope:shared").scope.related_claim_refs == (
        "claim:relation:a", "claim:relation:b",
    )
    assert tenant_b.get_scope("scope:shared").scope == scope_b
    late_proof = replace(make_proof(scope_a), proof_ref="proof:late-old-scope")
    with pytest.raises(ValueError, match="SCOPE_VERSION_NOT_CURRENT"):
        tenant_a.record_proof(late_proof, now=now)
    assert tenant_a.verify_integrity() and tenant_b.verify_integrity()
    assert any(event["action"] == "PROOF_IMPACT_ASSESSED" for event in tenant_a.events("scope:shared"))

    with app_factory() as connection:
        assert connection.execute("SELECT count(*) FROM lcse_local_scope_version").fetchone()[0] == 0
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:local-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_local_scope_head SET current_version=999 WHERE scope_id='scope:shared'"
            )
        connection.rollback()
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:local-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_local_scope_event_head SET last_sequence=999,last_hash='forged'"
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_local_scope_version SET scope_digest='forged'"
            )
        connection.rollback()


def test_postgres_local_scope_store_rejects_stale_expansion_and_cross_tenant_proof(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    store = PostgresLocalScopeStore(app_factory, tenant_context=lambda: "tenant:local-cas")
    scope = LocalScope(
        "scope:cas", "target:cas", "anchor:cas", "universe:cas:v1",
        "target-contract:cas", "semantic:cas", "rules:cas", "evidence:cas",
        "precision:exact", ("assumption:bounded",), tenant_ref="tenant:local-cas",
    )
    store.create_scope(scope, now=now)
    foreign = LocalProofRecord(
        "proof:foreign", replace(scope, tenant_ref="tenant:foreign"),
        ProofKind.INSTANCE, (), (), (), "a" * 64, "checker:1",
    )
    with pytest.raises(ValueError, match="TENANT_MISMATCH"):
        store.record_proof(foreign, now=now)
    with pytest.raises(ValueError, match="VERSION_CONFLICT"):
        store.expand_scope(
            ScopeExpansionDelta(replace(scope, universe_ref="universe:cas:v2"),
                added_object_refs=("object:cas",)),
            expected_version=2, now=now,
        )
    assert store.get_scope("scope:cas").version == 1
    assert store.verify_integrity()


def test_scoped_open_domain_pipeline_persists_scope_and_proof_impact_in_postgres(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    evidence_verifier = HMACEvidenceVerifier(
        b"postgres-scoped-open-domain-evidence-key-32", "scoped-open-domain:evidence:v1",
    )
    formal_verifier = HMACCandidateFormalVerifier(
        b"postgres-scoped-open-domain-formal-key-32", "scoped-open-domain:formal:v1",
    )
    evidence_store = PostgresEvidenceStore(
        app_factory, tenant_context=lambda: "tenant:scoped-open-domain",
        verifier=evidence_verifier,
    )
    candidate_store = PostgresCandidateStore(
        app_factory, tenant_context=lambda: "tenant:scoped-open-domain",
        verifier=evidence_verifier, formal_verifier=formal_verifier,
    )
    local_scope_store = PostgresLocalScopeStore(
        app_factory, tenant_context=lambda: "tenant:scoped-open-domain",
    )
    claim = ClaimRecord(
        "claim:scoped-postgres", "entity:scoped-postgres", "predicate:active",
        "true", "scope:scoped-postgres", "sem:1",
    )
    evidence_store.register_claim(claim)
    input_snapshot = evidence_store.snapshot()
    evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        input_snapshot, claim_id=claim.claim_id, scope_id=claim.scope_id,
    )
    object_domain = ObjectDomainSnapshot(
        "objects:scoped-postgres",
        (ObjectDomainEntry(
            claim.subject_ref, "v1", "type:entity", digest({"entity": claim.subject_ref}),
        ),),
        "objects:all", source_scope_id=claim.scope_id,
    )
    semantic_domain = SemanticDomainSnapshot(
        "semantics:scoped-postgres", claim.semantics_version, "dsl:1", "types:1", "precision:1",
        (SemanticBinding(
            claim.predicate_ref, "PREDICATE", "v1", digest({"predicate": claim.predicate_ref}),
        ),),
    )
    scope_refs = {
        "anchor": "anchor:scoped-postgres", "target": claim.subject_ref,
        "target_contract": "contract:scoped-postgres",
        "rule_snapshot": "rules:scoped-postgres", "precision": "precision:1",
        "observation_limit": "observation:local", "maximum_converged_boundary": "boundary:local",
        "resource_budget": "budget:scoped-postgres",
    }
    parameter_digests = tuple(sorted(
        (key, digest({"parameter": key, "ref": value}))
        for key, value in scope_refs.items()
    ))
    scope = OpenDomainScopeSnapshot(
        tenant_ref="tenant:scoped-open-domain", scope_id=claim.scope_id,
        anchor_ref=scope_refs["anchor"], target_ref=claim.subject_ref,
        target_contract_ref=scope_refs["target_contract"], claim_ref=claim.claim_id,
        object_domain=object_domain, semantic_domain=semantic_domain,
        evidence_domain=evidence_domain, rule_snapshot_ref=scope_refs["rule_snapshot"],
        rule_version="1", assumptions=("assumption:bounded",),
        observation_limit_ref=scope_refs["observation_limit"],
        maximum_converged_boundary_ref=scope_refs["maximum_converged_boundary"],
        resource_budget_ref=scope_refs["resource_budget"], parameter_digests=parameter_digests,
    )
    payload = {"assertion": "active"}
    evidence_record = EvidenceRecord(
        "evidence:scoped-postgres", claim.claim_id, "SUPPORTS", "source:scoped-postgres",
        "family:registry", claim.scope_id, now.isoformat(), payload, digest(payload),
        EvidenceVerification.VERIFIED, (now + timedelta(hours=1)).isoformat(),
    )
    evidence_receipt = evidence_verifier.sign(
        evidence_record, verified_at=now.isoformat(),
        expires_at=(now + timedelta(minutes=30)).isoformat(),
    )
    candidate = SemanticCandidate(
        "candidate:scoped-postgres", "RELATION", {"predicate": "active"},
        (), "generator:scoped-postgres", "1.0", claim.scope_id,
    )

    class Generator:
        def generate(self, request):
            return (candidate,)

    class Provider:
        def collect(self, candidate, claim, *, now):
            return (EvidenceBundle(evidence_record, evidence_receipt),)

    class Checker:
        def assess(self, candidate, *, scope_id, now):
            return formal_verifier.sign(
                candidate, scope_id=scope_id, status=CheckStatus.PASS,
                checked_at=now.isoformat(), expires_at=(now + timedelta(minutes=20)).isoformat(),
            )

    pipeline = OpenDomainPipeline(
        generator=Generator(), evidence_provider=Provider(), formal_checker=Checker(),
        evidence_store=evidence_store, candidate_store=candidate_store,
        local_scope_store=local_scope_store,
    )
    proof = LocalProofRecord(
        "proof:scoped-postgres", scope.to_local_scope(), ProofKind.INSTANCE,
        (), (), (), "a" * 64, "checker:reference:1",
    )
    result = pipeline.run_scoped(
        OpenDomainRequest(
            "request:scoped-postgres", claim, claim.scope_id,
            "admit candidate only within the frozen structural scope",
        ),
        scope, tenant_ref="tenant:scoped-open-domain", proofs=(proof,), now=now,
    )
    assert result.candidates[0].admissible
    assert result.input_scope_digest == scope.scope_digest
    assert result.result_scope_digest != result.input_scope_digest
    assert result.proof_revalidation_plan is not None
    persisted_scope = local_scope_store.get_scope(claim.scope_id)
    assert result.scope_expansion_delta is not None
    expected_result_scope = result.scope_expansion_delta.new_scope
    assert expected_result_scope.scope_digest == result.result_scope_digest
    assert persisted_scope is not None
    assert persisted_scope.scope == expected_result_scope.to_local_scope()
    impact = local_scope_store.get_proof_impact(
        proof.proof_ref, persisted_scope.scope.scope_digest,
    )
    assert impact is not None and impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    admitted = candidate_store.get(candidate.candidate_id)
    assert admitted.formal_receipt.scope_digest == scope.scope_digest
    assert (evidence_store.verify_integrity() and candidate_store.verify_integrity()
            and local_scope_store.verify_integrity())


def test_postgres_proof_worker_leases_fence_expired_workers(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    store = PostgresProofRevalidationStore(
        app_factory, tenant_context=lambda: "tenant:proof-workers",
        require_worker_lease=True,
    )
    old_scope = LocalScope(
        "scope:proof-workers", "target:workers", "anchor:workers", "universe:workers:v1",
        "goal:workers", "sem:workers", "rules:workers", "evidence:workers:v1",
        "precision:exact", ("assumption:bounded",), tenant_ref="tenant:proof-workers",
    )
    proof = LocalProofRecord(
        "proof:worker-task", old_scope, ProofKind.INSTANCE,
        ("dep:identity",), ("evidence:workers:v1",), ("assumption:bounded",),
        "a" * 64, "checker:1",
    )
    new_scope = replace(old_scope, evidence_snapshot_digest="evidence:workers:v2")
    plan = build_proof_revalidation_plan(
        (proof,), ScopeExpansionDelta(new_scope, revoked_evidence_refs=("evidence:workers:v1",)),
        now=now,
    )
    task = plan.tasks[0]
    store.register_plan(plan, (proof,), now=now)
    with app_factory() as connection:
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:proof-workers",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "INSERT INTO lcse_proof_revalidation_lease "
                "(tenant_id,task_id,owner_id,fencing_token,lease_token_digest,lease_expires_at,heartbeat_at) "
                "VALUES(%s,%s,%s,%s,%s,%s,%s)",
                (
                    "tenant:proof-workers", task.task_id, "worker:invalid", 1, "a" * 64,
                    (now - timedelta(seconds=1)).isoformat(), now.isoformat(),
                ),
            )
        connection.rollback()
    verifier = HMACProofRevalidationVerifier(
        b"postgres-proof-worker-revalidation-key-at-least-32-bytes", "worker-checker:v1",
    )
    first_receipt = verifier.sign(
        task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
        issued_at=(now + timedelta(seconds=1)).isoformat(),
        expires_at=(now + timedelta(hours=1)).isoformat(), certificate_digest="b" * 64,
        dependency_refs=("dep:identity",), evidence_refs=("evidence:workers:v2",),
        assumption_refs=("assumption:bounded",),
    )
    with pytest.raises(ValueError, match="WORKER_LEASE_REQUIRED"):
        store.apply_receipt(
            plan.plan_id, task.task_id, first_receipt, verifier,
            expected_version=1, now=now + timedelta(seconds=1),
        )

    first_claim = store.claim_tasks(
        "worker:a", limit=1, lease_seconds=30, now=now + timedelta(seconds=2),
    )
    assert len(first_claim) == 1
    lease_a = first_claim[0].lease
    assert lease_a.fencing_token == 1
    assert store.claim_tasks(
        "worker:b", limit=1, lease_seconds=30, now=now + timedelta(seconds=3),
    ) == ()
    renewed_a = store.renew_lease(
        lease_a, lease_seconds=30, now=now + timedelta(seconds=4),
    )
    assert renewed_a.fencing_token == 1
    reclaim_time = datetime.fromisoformat(renewed_a.lease_expires_at) + timedelta(seconds=1)
    second_claim = store.claim_tasks(
        "worker:b", limit=1, lease_seconds=30, now=reclaim_time,
    )
    assert len(second_claim) == 1
    lease_b = second_claim[0].lease
    assert lease_b.fencing_token == 2 and lease_b.owner_id == "worker:b"
    forged_lease_b = replace(lease_b, lease_token="x" * 64)
    with pytest.raises(ValueError, match="LEASE_FENCED"):
        store.apply_receipt(
            plan.plan_id, task.task_id, first_receipt, verifier,
            expected_version=1, lease=forged_lease_b, now=reclaim_time,
        )

    with pytest.raises(ValueError, match="LEASE_FENCED"):
        store.apply_receipt(
            plan.plan_id, task.task_id, first_receipt, verifier,
            expected_version=1, lease=lease_a, now=reclaim_time,
        )
    receipt_b = verifier.sign(
        task, status=ProofRevalidationStatus.PASS, checker_version="checker:2",
        issued_at=(reclaim_time + timedelta(seconds=1)).isoformat(),
        expires_at=(reclaim_time + timedelta(hours=1)).isoformat(), certificate_digest="c" * 64,
        dependency_refs=("dep:identity",), evidence_refs=("evidence:workers:v2",),
        assumption_refs=("assumption:bounded",),
    )
    outcome = store.apply_receipt(
        plan.plan_id, task.task_id, receipt_b, verifier,
        expected_version=1, lease=lease_b, now=reclaim_time + timedelta(seconds=1),
    )
    assert outcome.status is ProofRevalidationStatus.PASS
    assert store.get_task_record(task.task_id).status == "PASS"
    assert store.verify_integrity(verifier)
    assert store.claim_tasks(
        "worker:c", limit=1, lease_seconds=30, now=reclaim_time + timedelta(seconds=2),
    ) == ()


def test_postgres_backend_registry_is_signed_immutable_and_tenant_isolated(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    authority = HMACBackendAuthorityVerifier(
        b"postgres-backend-authority-key-at-least-32-bytes!!", "postgres-backend:v1",
    )
    tenant_a = PostgresBackendRegistryStore(
        app_factory, tenant_context=lambda: "tenant:backend-a", authority_verifier=authority,
    )
    tenant_b = PostgresBackendRegistryStore(
        app_factory, tenant_context=lambda: "tenant:backend-b", authority_verifier=authority,
    )

    def make_record(scope_id):
        profile = BackendCapabilityProfile(
            "backend:shared", "python", "1.0.0", scope_id,
            ("cap:structural",), ("operation:one",), ("Account",), ("budget:one",),
            (SideEffectClass.PURE,), True, True,
        )
        return BackendProfileRecord(
            profile, "issuer:backend", "role:backend-authority", "approval:" + scope_id,
            "source:backend", "a" * 64, (now - timedelta(minutes=2)).isoformat(),
            (now - timedelta(minutes=1)).isoformat(), (now + timedelta(hours=1)).isoformat(),
        )

    record_a, record_b = make_record("tenant:backend-a"), make_record("tenant:backend-b")
    def sign(record):
        return authority.sign(
            record, issued_at=(now - timedelta(minutes=1)).isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
        )
    receipt_a, receipt_b = sign(record_a), sign(record_b)
    assert tenant_a.register(record_a, receipt_a, now=now)
    assert not tenant_a.register(record_a, receipt_a, now=now)
    assert tenant_b.register(record_b, receipt_b, now=now)
    result = tenant_a.resolve("tenant:backend-a", now=now)
    assert result.status is BackendResolutionStatus.ACCEPTED
    assert result.profiles == (record_a.profile,)
    assert tenant_a.snapshot().records == (record_a,)
    assert tenant_b.snapshot().records == (record_b,)
    assert tenant_a.verify_integrity() and tenant_b.verify_integrity()

    with app_factory() as connection:
        assert connection.execute("SELECT count(*) FROM lcse_backend_profile").fetchone()[0] == 0
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:backend-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_backend_profile_event_head SET last_sequence=999,last_hash='forged'"
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_backend_profile SET profile_digest='forged'"
            )
        connection.rollback()


def test_postgres_rule_expression_store_is_immutable_and_usable_by_finite_checker(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    from lcse_nextgen.finite_rule_logic import (
        FiniteDomainRuleLogicChecker, RuleExpressionDocument, rule_expression_digest,
    )
    from lcse_nextgen.rules import RuleLevel, RuleRecord, RuleConflictPolicy, RuleStatus

    tenant_a = PostgresRuleExpressionStore(
        app_factory, tenant_context=lambda: "tenant:expressions-a",
    )
    tenant_b = PostgresRuleExpressionStore(
        app_factory, tenant_context=lambda: "tenant:expressions-b",
    )
    domains = (("amount", (0, 50, 100, 200)),)
    higher = RuleExpressionDocument(
        "finite-rule/1", domains, {"op": "gt", "field": "amount", "value": 50}, "ALLOW",
    )
    lower = RuleExpressionDocument(
        "finite-rule/1", domains, {"op": "gt", "field": "amount", "value": 100}, "ALLOW",
    )
    assert tenant_a.register("expr:higher", higher)
    assert tenant_a.register("expr:lower", lower)
    assert not tenant_a.register("expr:higher", higher)
    assert tenant_a.resolve("expr:higher") == higher
    assert tenant_b.resolve("expr:higher") is None
    assert tenant_a.snapshot().expression_refs == ("expr:higher", "expr:lower")
    assert tenant_a.verify_integrity() and tenant_b.verify_integrity()

    def rule(document, ref):
        return RuleRecord(
            "rule:" + ref, RuleLevel.L3, "finite expression rule", {"tenant": "tenant:expressions-a"},
            "issuer", "role", "approval", "source", "a" * 64, "1.0.0",
            "2026-01-01T00:00:00+00:00", "", RuleConflictPolicy.DENY, (),
            ("source",), RuleStatus.ACTIVE, ref, rule_expression_digest(document),
            "finite-rule/1", "2025-12-31T00:00:00+00:00",
        )
    checker = FiniteDomainRuleLogicChecker(tenant_a)
    assert checker.proves_tightening(
        rule(lower, "expr:lower"), rule(higher, "expr:higher"),
    ) is CheckStatus.PASS

    from lcse_nextgen.finite_rule_v2 import (
        FiniteRuleExpressionV2, FiniteRuleInputSlotV2,
        FiniteRuleOutputBindingV2,
    )
    compositional = FiniteRuleExpressionV2(
        "finite-rule/2",
        (FiniteRuleInputSlotV2("slot:source", "ALLOW"),),
        (("amount", (0, 100)),),
        {"op": "input", "slot_ref": "slot:source", "path": "structure_ref"},
        (FiniteRuleOutputBindingV2(
            "amount", {"op": "input", "slot_ref": "slot:source", "path": "assignment.amount"},
        ),),
        {"op": "gt", "field": "amount", "value": 0},
        "ALLOW",
    )
    assert tenant_a.register("expr:compositional-v2", compositional)
    assert tenant_a.resolve("expr:compositional-v2") == compositional
    assert tenant_b.resolve("expr:compositional-v2") is None
    assert tenant_a.verify_integrity()

    with app_factory() as connection:
        assert connection.execute("SELECT count(*) FROM lcse_rule_expression").fetchone()[0] == 0
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:expressions-a",),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_rule_expression_event_head SET last_sequence=999,last_hash='forged'"
            )
        connection.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_rule_expression SET content_digest='forged'"
            )
        connection.rollback()


def test_postgres_open_domain_run_ledger_is_idempotent_monotonic_and_tenant_isolated(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    tenant_a = PostgresOpenDomainRunStore(
        app_factory, tenant_context=lambda: "tenant:open-domain-a",
    )
    request_digest = digest({"request": "same logical request", "scope": "scope:1"})
    record = tenant_a.begin("run:1", "scope:1", request_digest, now=now)
    assert (record.state, record.version, dict(record.payload)) == ("PREPARED", 1, {})
    assert tenant_a.begin("run:1", "scope:1", request_digest, now=now) == record
    with pytest.raises(ValueError, match="OPEN_DOMAIN_RUN_IDEMPOTENCY_CONFLICT"):
        tenant_a.begin("run:1", "scope:other", request_digest, now=now)
    with pytest.raises(ValueError, match="OPEN_DOMAIN_RUN_IDEMPOTENCY_CONFLICT"):
        tenant_a.begin(
            "run:1", "scope:1", digest({"request": "different logical request"}),
            now=now,
        )

    generated = tenant_a.advance(
        "run:1", expected_version=1, new_state="GENERATED",
        payload_delta={"generated_candidates": [{"candidate_id": "candidate:1"}]},
        now=now + timedelta(seconds=1),
    )
    assert (generated.state, generated.version) == ("GENERATED", 2)
    assert tenant_a.advance(
        "run:1", expected_version=1, new_state="GENERATED",
        payload_delta={"generated_candidates": [{"candidate_id": "candidate:1"}]},
        now=now + timedelta(seconds=2),
    ) == generated
    with pytest.raises(ValueError, match="OPEN_DOMAIN_RUN_STATE_PAYLOAD_CONFLICT"):
        tenant_a.advance(
            "run:1", expected_version=2, new_state="GENERATED",
            payload_delta={"generated_candidates": [{"candidate_id": "candidate:tampered"}]},
            now=now + timedelta(seconds=2),
        )
    with pytest.raises(ValueError, match="OPEN_DOMAIN_RUN_TRANSITION_INVALID"):
        tenant_a.advance(
            "run:1", expected_version=2, new_state="SCOPE_PLANNED",
            payload_delta={}, now=now + timedelta(seconds=2),
        )
    with pytest.raises(ValueError, match="OPEN_DOMAIN_RUN_STALE_VERSION"):
        tenant_a.advance(
            "run:1", expected_version=1, new_state="EVIDENCE_APPENDED",
            payload_delta={"evidence_snapshot_digest": "a" * 64},
            now=now + timedelta(seconds=2),
        )

    current = generated
    for next_state, delta in (
        ("EVIDENCE_PREPARED", {"prepared_evidence_digest": "9" * 64}),
        ("EVIDENCE_APPENDED", {"evidence_snapshot_digest": "a" * 64}),
        ("ADMISSION_COMPLETE", {"admission_result_digest": "b" * 64}),
        ("SCOPE_PLANNED", {"scope_transition_digest": "c" * 64}),
        ("SCOPE_COMMITTED", {"committed_scope_digest": "d" * 64}),
        ("COMPLETED", {"result_digest": "e" * 64}),
    ):
        current = tenant_a.advance(
            "run:1", expected_version=current.version, new_state=next_state,
            payload_delta=delta, now=now + timedelta(seconds=current.version + 1),
        )
    assert current.state == "COMPLETED" and current.version == 8
    assert tenant_a.verify_integrity()
    assert tenant_a.get("run:1") == current

    tamper = tenant_a.begin(
        "run:tamper", "scope:1", digest({"run": "tamper"}), now=now,
    )
    tamper = tenant_a.advance(
        "run:tamper", expected_version=tamper.version, new_state="GENERATED",
        payload_delta={"sealed": {"value": "original"}},
        now=now + timedelta(seconds=1),
    )
    with app_factory() as connection:
        connection.execute("SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:open-domain-a",))
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_open_domain_run SET state='EVIDENCE_PREPARED',version=3,"
                "payload_json='{\"sealed\":{\"value\":\"tampered\"}}'::jsonb,"
                "payload_digest=%s,updated_at=%s WHERE run_id='run:tamper'",
                (digest({"sealed": {"value": "tampered"}}), (now + timedelta(seconds=2)).isoformat()),
            )
        connection.rollback()
    assert tenant_a.verify_integrity()

    tenant_b = PostgresOpenDomainRunStore(
        app_factory, tenant_context=lambda: "tenant:open-domain-b",
    )
    assert tenant_b.get("run:1") is None
    tenant_b.begin("run:1", "scope:b", digest({"tenant": "b"}), now=now)
    assert tenant_b.get("run:1") is not None
    assert tenant_b.verify_integrity()
    assert tenant_a.get("run:1") == current

    blocked = tenant_a.begin(
        "run:identity-blocked", "scope:1",
        digest({"run": "identity-blocked"}), now=now,
    )
    blocked = tenant_a.advance(
        "run:identity-blocked", expected_version=blocked.version,
        new_state="IDENTITY_BLOCKED",
        payload_delta={
            "identity_status": "INCONCLUSIVE",
            "result_digest": "f" * 64,
        },
        now=now + timedelta(seconds=1),
    )
    assert blocked.state == "IDENTITY_BLOCKED"
    with pytest.raises(ValueError, match="OPEN_DOMAIN_RUN_TRANSITION_INVALID"):
        tenant_a.advance(
            "run:identity-blocked", expected_version=blocked.version,
            new_state="GENERATED", payload_delta={},
            now=now + timedelta(seconds=2),
        )
    renewal = tenant_a.begin(
        "run:identity-renewal", "scope:1",
        digest({"run": "identity-renewal"}), now=now,
    )
    renewal = tenant_a.advance(
        "run:identity-renewal", expected_version=renewal.version,
        new_state="IDENTITY_RENEWAL_PENDING",
        payload_delta={
            "identity_renewal_request_ref": "ps-identity-contract-approval-request-sha256:" + "a" * 64,
            "identity_renewal_request_digest": "a" * 64,
        },
        now=now + timedelta(seconds=1),
    )
    assert renewal.state == "IDENTITY_RENEWAL_PENDING"
    renewal = tenant_a.advance(
        "run:identity-renewal", expected_version=renewal.version,
        new_state="PREPARED",
        payload_delta={"identity_reduction_started_at_v3": (now + timedelta(minutes=1)).isoformat()},
        now=now + timedelta(minutes=1),
    )
    assert renewal.state == "PREPARED"
    renewal = tenant_a.advance(
        "run:identity-renewal", expected_version=renewal.version,
        new_state="GENERATED", payload_delta={"generated_candidates": []},
        now=now + timedelta(minutes=1, seconds=1),
    )
    assert renewal.state == "GENERATED"
    assert tenant_a.verify_integrity()

    with app_factory() as connection:
        connection.execute("SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:open-domain-a",))
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE lcse_open_domain_run_event SET payload_json='{}' WHERE run_id='run:1'"
            )
        connection.rollback()


def test_postgres_open_domain_run_concurrent_begin_is_idempotent(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    store = PostgresOpenDomainRunStore(
        app_factory, tenant_context=lambda: "tenant:open-domain-race",
    )
    now = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    request_digest = digest({"run": "concurrent"})
    def begin():
        return store.begin("run:race", "scope:race", request_digest, now=now)
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = [future.result() for future in [pool.submit(begin) for _ in range(4)]]
    assert all(record == records[0] for record in records)
    assert records[0].state == "PREPARED" and records[0].version == 1
    assert store.verify_integrity()


def test_postgres_open_domain_run_concurrent_begin_rejects_request_digest_conflict(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    store = PostgresOpenDomainRunStore(
        app_factory, tenant_context=lambda: "tenant:open-domain-conflict-race",
    )
    now = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    digests = (
        digest({"request": "first"}),
        digest({"request": "second"}),
    )

    def begin(request_digest):
        try:
            return ("accepted", store.begin(
                "run:conflict-race", "scope:conflict-race",
                request_digest, now=now,
            ))
        except ValueError as exc:
            return ("conflict", str(exc))

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(begin, digests))
    accepted = [value for status, value in outcomes if status == "accepted"]
    conflicts = [value for status, value in outcomes if status == "conflict"]
    assert len(accepted) == 1
    assert len(conflicts) == 1
    assert conflicts[0] == "OPEN_DOMAIN_RUN_IDEMPOTENCY_CONFLICT"
    persisted = store.get("run:conflict-race")
    assert persisted is not None
    assert persisted.request_digest in digests
    assert persisted.version == 1 and persisted.state == "PREPARED"
    assert store.verify_integrity()


def test_postgres_scoped_open_domain_recovers_after_scope_commit_before_journal_commit(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    tenant = "tenant:scoped-open-domain-recovery"
    evidence_verifier = HMACEvidenceVerifier(
        b"postgres-scoped-recovery-evidence-key-at-least-32", "scoped-recovery:evidence:v1",
    )
    formal_verifier = HMACCandidateFormalVerifier(
        b"postgres-scoped-recovery-formal-key-at-least-32", "scoped-recovery:formal:v1",
    )
    evidence_store = PostgresEvidenceStore(
        app_factory, tenant_context=lambda: tenant, verifier=evidence_verifier,
    )
    candidate_store = PostgresCandidateStore(
        app_factory, tenant_context=lambda: tenant,
        verifier=evidence_verifier, formal_verifier=formal_verifier,
    )
    local_scope_store = PostgresLocalScopeStore(
        app_factory, tenant_context=lambda: tenant,
    )
    run_store = PostgresOpenDomainRunStore(
        app_factory, tenant_context=lambda: tenant,
    )
    claim = ClaimRecord(
        "claim:scoped-recovery", "subject:scoped-recovery", "predicate:active",
        "true", "scope:scoped-recovery", "sem:1",
    )
    evidence_store.register_claim(claim)
    payload = {"assertion": "active", "origin": "scoped-recovery"}
    evidence_record = EvidenceRecord(
        "evidence:scoped-recovery", claim.claim_id, "SUPPORTS",
        "source:scoped-recovery", "family:registry", claim.scope_id,
        now.isoformat(), payload, digest(payload), EvidenceVerification.VERIFIED,
        (now + timedelta(hours=1)).isoformat(), ("source-doc:scoped-recovery",),
    )
    evidence_receipt = evidence_verifier.sign(
        evidence_record, verified_at=now.isoformat(),
        expires_at=(now + timedelta(minutes=30)).isoformat(),
    )
    candidate = SemanticCandidate(
        "candidate:scoped-recovery", "RELATION", {"predicate": "active"},
        (), "generator:scoped-recovery", "1", claim.scope_id,
    )

    refs = {
        "anchor": "anchor:scoped-recovery",
        "target": claim.subject_ref,
        "target_contract": "contract:scoped-recovery",
        "rule_snapshot": "rules:scoped-recovery",
        "precision": "precision:exact",
        "observation_limit": "observation:local",
        "maximum_converged_boundary": "boundary:local",
        "resource_budget": "budget:1000",
    }
    object_domain = ObjectDomainSnapshot(
        "objects:scoped-recovery",
        (ObjectDomainEntry(
            claim.subject_ref, "v1", "type:entity",
            digest({"subject": claim.subject_ref}),
        ),),
        "objects:all", source_scope_id=claim.scope_id,
    )
    semantic_domain = SemanticDomainSnapshot(
        "semantics:scoped-recovery", claim.semantics_version,
        "dsl:1", "types:1", "precision:exact",
        (SemanticBinding(
            claim.predicate_ref, "PREDICATE", "v1",
            digest({"predicate": claim.predicate_ref}),
        ),),
    )
    evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        evidence_store.snapshot(), claim_id=claim.claim_id, scope_id=claim.scope_id,
    )
    scope = OpenDomainScopeSnapshot(
        tenant_ref=tenant, scope_id=claim.scope_id,
        anchor_ref=refs["anchor"], target_ref=claim.subject_ref,
        target_contract_ref=refs["target_contract"], claim_ref=claim.claim_id,
        object_domain=object_domain, semantic_domain=semantic_domain,
        evidence_domain=evidence_domain,
        rule_snapshot_ref=refs["rule_snapshot"], rule_version="1",
        assumptions=("assumption:bounded",),
        observation_limit_ref=refs["observation_limit"],
        maximum_converged_boundary_ref=refs["maximum_converged_boundary"],
        resource_budget_ref=refs["resource_budget"],
        parameter_digests=tuple(sorted(
            (key, digest({"parameter": key, "ref": value}))
            for key, value in refs.items()
        )),
    )
    historical_proof = LocalProofRecord(
        "proof:scoped-recovery", scope.to_local_scope(), ProofKind.INSTANCE,
        (), (), (), "a" * 64, "checker:1",
    )

    class Generator:
        calls = 0
        def generate(self, request):
            self.calls += 1
            return (candidate,)

    class Provider:
        calls = 0
        def collect(self, candidate, claim, *, now):
            self.calls += 1
            return (EvidenceBundle(evidence_record, evidence_receipt),)

    class Checker:
        def assess(self, candidate, *, scope_id, now):
            return formal_verifier.sign(
                candidate, scope_id=scope_id, status=CheckStatus.PASS,
                checked_at=now.isoformat(), expires_at=(now + timedelta(minutes=20)).isoformat(),
            )

    generator = Generator()
    provider = Provider()
    pipeline = OpenDomainPipeline(
        generator=generator, evidence_provider=provider, formal_checker=Checker(),
        evidence_store=evidence_store, candidate_store=candidate_store,
        local_scope_store=local_scope_store, run_store=run_store,
    )
    request = OpenDomainRequest(
        "request:scoped-recovery", claim, claim.scope_id,
        "recover the scope transition after the local scope commit",
    )

    class CrashAfterScopeCommit:
        def __init__(self, delegate):
            self.delegate = delegate
        def __getattr__(self, name):
            return getattr(self.delegate, name)
        def expand_scope(self, delta, *, expected_version, now=None):
            result = self.delegate.expand_scope(
                delta, expected_version=expected_version, now=now,
            )
            raise SystemExit("simulated process death after PostgreSQL scope commit")

    pipeline.local_scope_store = CrashAfterScopeCommit(local_scope_store)
    with pytest.raises(SystemExit):
        pipeline.run_scoped(
            request, scope, tenant_ref=tenant, proofs=(historical_proof,), now=now,
        )
    journal = run_store.get(request.request_id)
    assert journal is not None and journal.state == "SCOPE_PLANNED"
    assert journal.payload["input_scope_snapshot_digest"] == scope.scope_digest
    assert run_store.get_scope_snapshot_by_ref(
        scope.to_local_scope().open_domain_scope_snapshot_ref
    ) == scope
    committed = local_scope_store.get_scope(scope.scope_id)
    assert committed is not None and committed.version == 2

    pipeline.local_scope_store = local_scope_store
    recovered = pipeline.run_scoped(
        request, scope, tenant_ref=tenant, proofs=(historical_proof,),
        now=now + timedelta(minutes=1),
    )
    assert recovered.candidates[0].admissible
    assert recovered.proof_revalidation_plan is not None
    assert recovered.proof_revalidation_plan.validate() == ()
    assert run_store.get(request.request_id).state == "COMPLETED"
    assert local_scope_store.get_scope(scope.scope_id).version == 2
    assert generator.calls == 1 and provider.calls == 1
    assert run_store.verify_integrity()
    assert local_scope_store.verify_integrity()
    assert evidence_store.verify_integrity() and candidate_store.verify_integrity()


def test_postgres_proof_certificate_store_is_tenant_scoped_immutable_and_idempotent(migrated_postgres_runtime):
    from concurrent.futures import ThreadPoolExecutor
    from psycopg.errors import InsufficientPrivilege
    from lcse_nextgen.proof_certificate import ProofCertificate, ProofCertificateNode, rule_protocol_digest_for_nodes
    from lcse_nextgen.postgres_proof_certificate_store import PostgresProofCertificateStore

    app_factory, _, _ = migrated_postgres_runtime
    now = datetime.now(timezone.utc)
    output = {"structure_ref": "structure:postgres-cert", "value": "valid"}
    node = ProofCertificateNode(
        "proof-node:postgres-cert", "rule:verified-premise", "v1", (),
        ("evidence:postgres-cert",), (), output, digest(output), digest({"rule": "verified-premise"}),
    )
    certificate = ProofCertificate(
        proof_ref="proof:postgres-cert",
        scope_digest="b" * 64,
        root_node_ref=node.node_ref,
        nodes=(node,),
        evidence_refs=("evidence:postgres-cert",),
        assumption_refs=(),
        created_at=now.isoformat(),
        rule_protocol_digest=rule_protocol_digest_for_nodes((node,)),
    )
    store_a = PostgresProofCertificateStore(
        app_factory, tenant_context=lambda: "tenant:proof-cert-a",
    )
    store_b = PostgresProofCertificateStore(
        app_factory, tenant_context=lambda: "tenant:proof-cert-b",
    )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = tuple(pool.map(lambda _index: store_a.put(certificate, now=now), range(8)))
    assert all(item == certificate for item in results)
    assert store_a.get(certificate.certificate_digest) == certificate
    assert store_b.get(certificate.certificate_digest) is None
    assert store_a.verify_integrity()
    assert store_b.verify_integrity()

    from lcse_nextgen.proof_certificate_v2 import (
        ProofCertificateNodeV2, ProofCertificateV2, rule_protocol_digest_v2,
    )
    leaf_output = {
        "structure_ref": "structure:postgres-cert-leaf",
        "assignment": {"value": 1}, "effect": "ALLOW",
    }
    root_output = {
        "structure_ref": "structure:postgres-cert-root",
        "assignment": {"value": 1}, "effect": "ALLOW",
    }
    leaf = ProofCertificateNodeV2(
        "proof-node:postgres-cert-leaf", "rule:postgres-leaf", "1.0.0",
        digest({"rule": "postgres-leaf"}), (), (), "claim:postgres-leaf",
        ("evidence:postgres-leaf",), (), leaf_output, digest(leaf_output),
    )
    root = ProofCertificateNodeV2(
        "proof-node:postgres-cert-root", "rule:postgres-root", "1.0.0",
        digest({"rule": "postgres-root"}), (leaf.node_ref,), ("slot:leaf",),
        "claim:postgres-root", ("evidence:postgres-root",), (),
        root_output, digest(root_output),
    )
    v2_nodes = (leaf, root)
    v2_certificate = ProofCertificateV2(
        proof_ref="proof:postgres-cert-v2",
        scope_digest="c" * 64,
        root_node_ref=root.node_ref,
        nodes=v2_nodes,
        evidence_refs=("evidence:postgres-leaf", "evidence:postgres-root"),
        assumption_refs=(),
        created_at=now.isoformat(),
        rule_protocol_digest=rule_protocol_digest_v2(v2_nodes),
    )
    assert store_a.put(v2_certificate, now=now) == v2_certificate
    assert store_a.get(v2_certificate.certificate_digest) == v2_certificate
    assert store_b.get(v2_certificate.certificate_digest) is None
    assert store_a.verify_integrity()

    with app_factory() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:proof-cert-a",))
            with pytest.raises(InsufficientPrivilege):
                cursor.execute(
                    "UPDATE lcse_proof_certificate SET proof_ref='proof:tampered' "
                    "WHERE certificate_digest=%s", (certificate.certificate_digest,),
                )
        connection.rollback()

    with app_factory() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('lcse.tenant_id', %s, true)", ("tenant:proof-cert-a",))
            with pytest.raises(Exception):
                cursor.execute(
                    "DELETE FROM lcse_proof_certificate WHERE certificate_digest=%s",
                    (certificate.certificate_digest,),
                )
        connection.rollback()

    assert store_a.verify_integrity()


def test_postgres_tenant_rate_limiter_is_atomic_tenant_scoped_and_clock_monotonic(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    tenant_context = TenantContextProvider()
    limiter = PostgresTenantRateLimiter(
        app_factory,
        tenant_context=tenant_context.current,
        policies={
            "open_domain:execute": TenantRateLimitPolicy(
                capacity=5, refill_per_second="0.5", max_cost=5, version="v1",
            ),
        },
    )
    now = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    with tenant_context.bind("tenant:rate-a"):
        assert limiter.allow(
            tenant_ref="tenant:rate-a", subject_ref="subject:alice",
            operation="open_domain:execute", cost=3, now=now,
        )
        assert not limiter.allow(
            tenant_ref="tenant:rate-a", subject_ref="subject:alice",
            operation="open_domain:execute", cost=3, now=now,
        )
        assert limiter.allow(
            tenant_ref="tenant:rate-a", subject_ref="subject:alice",
            operation="open_domain:execute", cost=2, now=now,
        )
        assert not limiter.allow(
            tenant_ref="tenant:rate-a", subject_ref="subject:alice",
            operation="open_domain:execute", cost=1, now=now,
        )
        assert limiter.allow(
            tenant_ref="tenant:rate-a", subject_ref="subject:alice",
            operation="open_domain:execute", cost=2,
            now=now + timedelta(seconds=4),
        )
        with pytest.raises(ValueError, match="TENANT_RATE_LIMIT_TENANT_BINDING_MISMATCH"):
            limiter.allow(
                tenant_ref="tenant:rate-b", subject_ref="subject:alice",
                operation="open_domain:execute", cost=1, now=now,
            )
    with tenant_context.bind("tenant:rate-b"):
        assert limiter.allow(
            tenant_ref="tenant:rate-b", subject_ref="subject:alice",
            operation="open_domain:execute", cost=5, now=now,
        )

    def consume_once():
        with tenant_context.bind("tenant:rate-concurrent"):
            return limiter.allow(
                tenant_ref="tenant:rate-concurrent", subject_ref="subject:parallel",
                operation="open_domain:execute", cost=1, now=now,
            )
    with ThreadPoolExecutor(max_workers=10) as pool:
        outcomes = list(pool.map(lambda _: consume_once(), range(10)))
    assert sum(outcomes) == 5


def test_postgres_claim_authorizer_is_tenant_scoped_immutable_and_time_aware(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    tenant_context = TenantContextProvider()
    authorizer = PostgresClaimAuthorizer(
        app_factory, tenant_context=tenant_context.current,
    )
    now = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    with app_factory.admin_factory() as admin:
        admin.execute(
            "INSERT INTO lcse_claim_access_grant "
            "(tenant_id,grant_id,claim_id,scope_id,subject_ref,action,valid_from,valid_until,issuer_ref,created_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                "tenant:auth-a", "claim-grant:active", "claim:auth-a", "scope:auth-a",
                "subject:alice", "open_domain:execute", now - timedelta(hours=1),
                now + timedelta(hours=2), "issuer:admin", now - timedelta(hours=1),
            ),
        )
        admin.execute(
            "INSERT INTO lcse_claim_access_grant "
            "(tenant_id,grant_id,claim_id,scope_id,subject_ref,action,valid_from,valid_until,issuer_ref,created_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                "tenant:auth-a", "claim-grant:expired", "claim:auth-a", "scope:auth-a",
                "subject:alice", "open_domain:execute", now - timedelta(hours=2),
                now - timedelta(seconds=1), "issuer:admin", now - timedelta(hours=2),
            ),
        )
        admin.execute(
            "INSERT INTO lcse_claim_access_revocation "
            "(tenant_id,grant_id,revoked_at,revoked_by,reason_ref,created_at) "
            "VALUES(%s,%s,%s,%s,%s,%s)",
            (
                "tenant:auth-a", "claim-grant:active", now + timedelta(hours=1),
                "issuer:admin", "reason:scheduled-revocation", now,
            ),
        )
    alice = SimpleNamespace(tenant_ref="tenant:auth-a", subject_ref="subject:alice")
    with tenant_context.bind("tenant:auth-a"):
        assert authorizer.authorize(
            alice, claim_id="claim:auth-a", scope_id="scope:auth-a",
            action="open_domain:execute", now=now,
        )
        assert not authorizer.authorize(
            alice, claim_id="claim:auth-a", scope_id="scope:other",
            action="open_domain:execute", now=now,
        )
        assert not authorizer.authorize(
            alice, claim_id="claim:auth-a", scope_id="scope:auth-a",
            action="other:action", now=now,
        )
        assert not authorizer.authorize(
            alice, claim_id="claim:auth-a", scope_id="scope:auth-a",
            action="open_domain:execute", now=now + timedelta(hours=3),
        )
        with pytest.raises(ValueError, match="CLAIM_AUTH_PRINCIPAL_TENANT_MISMATCH"):
            authorizer.authorize(
                SimpleNamespace(tenant_ref="tenant:auth-b", subject_ref="subject:alice"),
                claim_id="claim:auth-a", scope_id="scope:auth-a",
                action="open_domain:execute", now=now,
            )
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with app_factory() as runtime:
                runtime.execute(
                    "INSERT INTO lcse_claim_access_grant "
                    "(tenant_id,grant_id,claim_id,scope_id,subject_ref,action,valid_from,issuer_ref,created_at) "
                    "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (
                        "tenant:auth-a", "claim-grant:forbidden", "claim:auth-a",
                        "scope:auth-a", "subject:alice", "open_domain:execute",
                        now, "issuer:admin", now,
                    ),
                )
    with tenant_context.bind("tenant:auth-b"):
        bob = SimpleNamespace(tenant_ref="tenant:auth-b", subject_ref="subject:alice")
        assert not authorizer.authorize(
            bob, claim_id="claim:auth-a", scope_id="scope:auth-a",
            action="open_domain:execute", now=now,
        )


def test_postgres_open_domain_application_factory_wires_one_tenant_context(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    revocation_verifier = SimpleNamespace(verify=lambda receipt, *, now: True)
    bundle = create_postgres_open_domain_application(
        SimpleNamespace(verify=lambda principal, *, now: True),
        {
            "open_domain:execute": TenantRateLimitPolicy(
                capacity=10, refill_per_second="1", max_cost=10, version="v1",
            ),
        },
        connection_factory=app_factory,
        generator=SimpleNamespace(generate=lambda request: ()),
        evidence_provider=SimpleNamespace(collect=lambda candidate, claim, *, now: ()),
        formal_checker=SimpleNamespace(assess=lambda candidate, *, scope_id, now: None),
        evidence_verifier=HMACEvidenceVerifier(
            b"application-evidence-verifier-key-32bytes",
            "evidence:application-test:v1",
        ),
        formal_verifier=HMACCandidateFormalVerifier(
            b"application-formal-verifier-key-32bytes",
            "formal:application-test:v1",
        ),
        revocation_verifier=revocation_verifier,
        scope_resolver=SimpleNamespace(
            resolve=lambda principal, request, *, now: None,
            verify=lambda snapshot, principal, *, now: True,
            verify_schema=lambda: True,
            verify_integrity=lambda: True,
        ),
    )
    assert bundle.runtime.pipeline.require_durable_journal is True
    assert bundle.runtime.evidence_store.revocation_verifier is revocation_verifier
    assert bundle.verify_schema() is True
    assert bundle.service.tenant_context is bundle.tenant_context
    assert bundle.claim_authorizer.tenant_context == bundle.tenant_context.current
    assert bundle.rate_limiter.tenant_context == bundle.tenant_context.current
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        bundle.tenant_context.current()
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        bundle.verify_tenant_integrity()
    with bundle.tenant_context.bind("tenant:composition-health"):
        assert bundle.verify_tenant_integrity()


def test_postgres_token_revocation_checker_is_read_only_global_and_time_aware(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    checker = PostgresTokenRevocationChecker(app_factory)
    assert checker.verify_schema() is True
    now = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    revoked_at = now + timedelta(hours=1)
    with app_factory.admin_factory() as admin:
        admin.execute(
            "INSERT INTO lcse_token_revocation "
            "(issuer_ref,token_id,revoked_at,revoked_by,reason_ref,created_at) "
            "VALUES(%s,%s,%s,%s,%s,%s)",
            (
                "issuer:oidc", "token:revoked-1", revoked_at,
                "issuer:security", "reason:compromised", now,
            ),
        )
    assert not checker.is_revoked(
        issuer_ref="issuer:oidc", token_id="token:revoked-1", now=now,
    )
    assert checker.is_revoked(
        issuer_ref="issuer:oidc", token_id="token:revoked-1",
        now=revoked_at + timedelta(seconds=1),
    )
    assert not checker.is_revoked(
        issuer_ref="issuer:other", token_id="token:revoked-1",
        now=revoked_at + timedelta(seconds=1),
    )
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with app_factory() as runtime:
            runtime.execute(
                "INSERT INTO lcse_token_revocation "
                "(issuer_ref,token_id,revoked_at,revoked_by,reason_ref,created_at) "
                "VALUES(%s,%s,%s,%s,%s,%s)",
                (
                    "issuer:oidc", "token:forbidden", now,
                    "issuer:security", "reason:forbidden", now,
                ),
            )
    with pytest.raises(psycopg.errors.CheckViolation):
        with app_factory.admin_factory() as admin:
            admin.execute(
                "UPDATE lcse_token_revocation SET reason_ref=%s "
                "WHERE issuer_ref=%s AND token_id=%s",
                ("reason:mutated", "issuer:oidc", "token:revoked-1"),
            )


def test_postgres_protocol_request_store_is_immutable_tenant_scoped_and_hash_bound(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    tenant_context = TenantContextProvider()
    request, sir = make_request_and_sir()
    store = PostgresProtocolRequestStore(
        app_factory,
        tenant_context=tenant_context.current,
        request_decoder=lambda payload: request if payload["protocol_id"] == request.protocol_id else None,
        sir_decoder=lambda payload: sir if payload["target_structure_ref"] == sir.target_structure_ref else None,
    )
    assert store.verify_schema() is True
    with tenant_context.bind("tenant:protocol-store-a"):
        assert store.put(request, sir) is True
        assert store.put(request, sir) is False
        loaded_request, loaded_sir = store.load_pair(request.protocol_id)
        assert loaded_request.protocol_id == request.protocol_id
        assert loaded_request.sir_hash == request.sir_hash
        assert loaded_sir.target_structure_ref == sir.target_structure_ref
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with app_factory() as runtime:
                runtime.execute(
                    "UPDATE lcse_protocol_request_snapshot SET request_hash=%s "
                    "WHERE tenant_id=%s AND protocol_id=%s",
                    ("0" * 64, "tenant:protocol-store-a", request.protocol_id),
                )
        with pytest.raises(psycopg.errors.CheckViolation):
            with app_factory.admin_factory() as admin:
                admin.execute(
                    "UPDATE lcse_protocol_request_snapshot SET request_hash=%s "
                    "WHERE tenant_id=%s AND protocol_id=%s",
                    ("0" * 64, "tenant:protocol-store-a", request.protocol_id),
                )
    with tenant_context.bind("tenant:protocol-store-b"):
        with pytest.raises(KeyError):
            store.load_request(request.protocol_id)

    conflicting = replace(
        request,
        protocol_id="rp:coordinator:conflict",
        request_id="request:coordinator:conflict",
        task_id="task:coordinator:conflict",
        nonce="nonce:coordinator:conflict:long",
    )
    with tenant_context.bind("tenant:protocol-store-a"):
        with pytest.raises(ValueError, match="IDEMPOTENCY_OR_NONCE_CONFLICT"):
            store.put(conflicting, sir)



def test_postgres_proof_target_contract_store_is_immutable_tenant_scoped_and_hash_bound(
    migrated_postgres_runtime,
):
    app_factory, _, _ = migrated_postgres_runtime
    tenant_a = "tenant:target-contract-a"
    tenant_b = "tenant:target-contract-b"
    store_a = PostgresProofTargetContractStore(
        app_factory, tenant_context=lambda: tenant_a,
    )
    authority = HMACProofTargetContractAuthority(
        b"postgres-proof-target-contract-authority-key-32",
        "issuer:postgres-target-contract-test",
    )
    now = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    contract = authority.sign(
        tenant_ref=tenant_a,
        scope_id="scope:target-contract",
        target_ref="target:target-contract",
        semantic_version="sem:target-contract:1",
        expected_structure_ref="structure:target-contract",
        expected_effect="ALLOW",
        expected_assignment_digest=digest({"decision": "allow"}),
        required_assumption_refs=("assumption:target-contract",),
        required_identity_target_refs=("target:target-contract",),
        issued_at=(now - timedelta(minutes=1)).isoformat(),
        expires_at=(now + timedelta(hours=1)).isoformat(),
    )
    assert store_a.verify_schema() is True
    assert store_a.put(contract, now=now) is True
    assert store_a.put(contract, now=now) is False
    assert store_a.get(contract.contract_ref) == contract
    assert store_a.get(contract.contract_ref).required_identity_target_refs == (
        "target:target-contract",
    )
    with app_factory() as runtime:
        runtime.execute("SELECT set_config('lcse.tenant_id', %s, true)", (tenant_a,))
        contract_row = runtime.execute(
            "SELECT contract_ref,content_digest,contract_json FROM lcse_proof_target_contract "
            "WHERE tenant_id=%s AND contract_ref=%s",
            (tenant_a, contract.contract_ref),
        ).fetchone()
        event_row = runtime.execute(
            "SELECT sequence,contract_ref,action,previous_hash,event_hash,payload_json,occurred_at "
            "FROM lcse_proof_target_contract_event WHERE tenant_id=%s ORDER BY sequence",
            (tenant_a,),
        ).fetchone()
        head_row = runtime.execute(
            "SELECT last_sequence,last_hash FROM lcse_proof_target_contract_event_head WHERE tenant_id=%s",
            (tenant_a,),
        ).fetchone()
    assert contract_row is not None
    assert event_row is not None
    event_payload = event_row[5]
    event_body = {
        "tenant_id": tenant_a, "sequence": event_row[0],
        "contract_ref": event_row[1], "action": event_row[2],
        "previous_hash": event_row[3], "payload": event_payload,
        "occurred_at": event_row[6],
    }
    assert event_row[4] == digest(event_body), (event_row[4], digest(event_body), event_body)
    assert head_row == (1, event_row[4])
    assert store_a.verify_integrity() is True
    assert store_a.snapshot().snapshot_digest

    store_b = PostgresProofTargetContractStore(
        app_factory, tenant_context=lambda: tenant_b,
    )
    assert store_b.get(contract.contract_ref) is None
    with pytest.raises(ValueError, match="TENANT_BINDING_MISMATCH"):
        store_b.put(contract, now=now)

    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with app_factory() as runtime:
            runtime.execute(
                "UPDATE lcse_proof_target_contract SET contract_json='{}'::jsonb "
                "WHERE tenant_id=%s AND contract_ref=%s",
                (tenant_a, contract.contract_ref),
            )
    with pytest.raises(psycopg.errors.CheckViolation):
        with app_factory.admin_factory() as admin:
            admin.execute(
                "UPDATE lcse_proof_target_contract SET contract_json='{}'::jsonb "
                "WHERE tenant_id=%s AND contract_ref=%s",
                (tenant_a, contract.contract_ref),
            )



def test_postgres_proof_revalidation_runtime_wires_all_tenant_stores_and_trust_roles(
    migrated_postgres_runtime,
):
    app_factory, _, _ = migrated_postgres_runtime
    tenant_id = "tenant:proof-revalidation-runtime"
    evidence_verifier = HMACEvidenceVerifier(
        b"runtime-evidence-verifier-key-at-least-32-bytes",
        "verifier:runtime-evidence",
    )
    revocation_verifier = HMACEvidenceRevocationVerifier(
        b"runtime-evidence-revocation-key-32-bytes-min",
        "verifier:runtime-revocation",
    )
    rule_authority = HMACRuleAuthorityVerifier(
        b"runtime-rule-authority-key-at-least-32-bytes",
        "verifier:runtime-rules",
    )
    target_authority = HMACProofTargetContractAuthority(
        b"runtime-target-contract-authority-key-32-bytes",
        "issuer:runtime-target-contract",
    )
    receipt_authority = HMACProofRevalidationVerifier(
        b"runtime-proof-revalidation-receipt-key-32-bytes",
        "signer:runtime-proof-revalidation",
        checker_ref="checker:runtime",
    )
    runtime = create_postgres_proof_revalidation_runtime(
        app_factory,
        tenant_context=lambda: tenant_id,
        evidence_verifier=evidence_verifier,
        evidence_revocation_verifier=revocation_verifier,
        rule_authority_verifier=rule_authority,
        target_contract_verifier=target_authority,
        receipt_signer=receipt_authority,
        receipt_verifier=receipt_authority,
        checker_ref="checker:runtime",
        checker_version="2.0.0",
        worker_id="worker:runtime",
        clock=lambda: datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc),
    )
    assert runtime.verify_schema() is True
    assert runtime.verify_integrity() == {
        "evidence": True,
        "rules": True,
        "rule_expressions": True,
        "certificates": True,
        "target_contracts": True,
        "ecological_relation_artifacts": True,
        "open_domain_runs": True,
        "revalidation": True,
        "input_bundles": True,
    }
    assert runtime.worker.worker_id == "worker:runtime"
    assert runtime.executor.require_certificate_artifact is True

    compositional_runtime = create_postgres_proof_revalidation_runtime(
        app_factory,
        tenant_context=lambda: tenant_id,
        evidence_verifier=evidence_verifier,
        evidence_revocation_verifier=revocation_verifier,
        rule_authority_verifier=rule_authority,
        target_contract_verifier=target_authority,
        receipt_signer=receipt_authority,
        receipt_verifier=receipt_authority,
        checker_ref="checker:runtime",
        checker_version="2.0.0",
        worker_id="worker:runtime-v2",
        clock=lambda: datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc),
        checker_profile="finite-rule/2",
    )
    from lcse_nextgen.finite_rule_compositional_checker import (
        FiniteRuleCompositionalCertificateChecker,
    )
    assert isinstance(
        compositional_runtime.semantic_checker,
        FiniteRuleCompositionalCertificateChecker,
    )
    assert (
        compositional_runtime.semantic_checker.scope_snapshot_provider
        is compositional_runtime.open_domain_run_store
    )
    assert compositional_runtime.verify_schema() is True

    class IndependentChecker:
        checker_ref = "checker:isolated-runtime"
        checker_version = "2.1.0"
        def check(self, *args, **kwargs):
            raise AssertionError("bundle-aware checker path required")
        def check_with_certificate(self, *args, **kwargs):
            raise AssertionError("bundle-aware checker path required")
        def check_with_bundle(self, *args, **kwargs):
            raise AssertionError("test only validates runtime wiring")

    external_receipt_authority = HMACProofRevalidationVerifier(
        b"runtime-independent-receipt-key-32-bytes-min",
        "signer:runtime-independent",
        checker_ref="checker:isolated-runtime",
    )
    independent_checker = IndependentChecker()
    independent_runtime = create_postgres_proof_revalidation_runtime(
        app_factory,
        tenant_context=lambda: tenant_id,
        evidence_verifier=evidence_verifier,
        evidence_revocation_verifier=revocation_verifier,
        rule_authority_verifier=rule_authority,
        target_contract_verifier=target_authority,
        receipt_signer=external_receipt_authority,
        receipt_verifier=external_receipt_authority,
        checker_ref=independent_checker.checker_ref,
        checker_version=independent_checker.checker_version,
        worker_id="worker:independent-runtime",
        clock=lambda: datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc),
        checker_profile="finite-rule/2",
        independent_checker=independent_checker,
        trust_profile_ref="checker-trust-profile:runtime-v1",
    )
    from lcse_nextgen.proof_replay_bundle import ProofReplayInputBundleBuilder
    assert independent_runtime.independent_checker is independent_checker
    assert independent_runtime.executor.checker is independent_checker
    assert isinstance(independent_runtime.input_bundle_builder, ProofReplayInputBundleBuilder)
    assert independent_runtime.executor.input_bundle_provider is independent_runtime.input_bundle_builder
    assert independent_runtime.verify_schema() is True


def test_postgres_protocol_runtime_persists_request_pair_and_resumes_after_restart(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    tenant_context = TenantContextProvider()
    request, sir = make_request_and_sir()
    private_key = Ed25519PrivateKey.generate()
    signer = Ed25519ProtocolReceiptSigner(private_key, VERIFIER_ID)
    authorization_verifier = Ed25519AuthorizationVerifier(private_key.public_key(), VERIFIER_ID)
    execution_verifier = Ed25519ExecutionVerifier(
        private_key.public_key(), VERIFIER_ID, provider_ref=PROVIDER_REF,
    )
    readback_evidence_verifier = HMACEvidenceVerifier(
        b"postgres-readback-evidence-key-at-least-32-bytes",
        "evidence:postgres-readback:v1",
    )
    readback_evidence_store = PostgresEvidenceStore(
        app_factory, tenant_context=tenant_context.current,
        verifier=readback_evidence_verifier,
    )
    with tenant_context.bind("tenant:postgres-protocol-runtime"):
        observation_digest, observed_state_hash = populate_readback_evidence_store(
            readback_evidence_store, request,
        )
    readback_verifier = Ed25519ReadbackVerifier(
        private_key.public_key(), VERIFIER_ID,
        evidence_resolver=EvidenceStoreReadbackResolver(readback_evidence_store),
    )
    compensation_verifier = Ed25519CompensationVerifier(
        private_key.public_key(), VERIFIER_ID, provider_ref=PROVIDER_REF,
    )
    execution = Execution(signer, crash_once=True)
    runtime_args = dict(
        connection_factory=app_factory,
        tenant_context=tenant_context.current,
        authorization_verifier=authorization_verifier,
        execution_verifier=execution_verifier,
        readback_verifier=readback_verifier,
        compensation_verifier=compensation_verifier,
        validation_provider=Validation(),
        authorization_provider=Authorization(signer),
        execution_provider=execution,
        readback_provider=Readback(
            signer, observation_evidence_snapshot_digest=observation_digest,
            observed_state_hash=observed_state_hash,
        ),
        compensation_provider=Compensation(signer),
    )
    with tenant_context.bind("tenant:postgres-protocol-runtime"):
        runtime = create_postgres_protocol_runtime(**runtime_args)
        assert runtime.verify_schema()
        with pytest.raises(TimeoutError):
            runtime.create_and_run(request, sir)
        pending = runtime.protocol_store.get(request.protocol_id)
        assert pending.state is ProtocolState.EXECUTING

        # Simulate a coordinator process restart: reconstruct all runtime objects
        # and load the exact request/SIR pair from PostgreSQL, not caller memory.
        restarted = create_postgres_protocol_runtime(**runtime_args)
        loaded_request, loaded_sir = restarted.load_pair(request.protocol_id)
        # JSONB canonicalization normalizes tuple-valued JSON arrays to lists;
        # the persisted canonical digest, not Python container identity, is the contract.
        assert digest(asdict(loaded_request)) == digest(asdict(request))
        assert loaded_sir == sir
        result = restarted.resume(request.protocol_id)
        assert result.state is ProtocolState.VERIFIED_COMMITTED
        assert restarted.verify_protocol_integrity(request.protocol_id)



def test_postgres_ecological_relation_proof_artifact_store_is_immutable_and_tenant_scoped(
    migrated_postgres_runtime,
):
    app_factory, _, _ = migrated_postgres_runtime
    tenant_id = "tenant:ecological-artifact-" + uuid.uuid4().hex
    store = PostgresEcologicalRelationProofArtifactStore(
        app_factory, tenant_context=lambda: tenant_id,
    )
    binding = EcologicalProofObligationBinding(
        obligation_kind="SOURCE_CORE_PRESERVED",
        certificate_node_refs=("proof-node:source-core",),
        rule_refs=("rule:lcse.ecological.environment_derivation.source_core_preserved",),
        rule_versions=("1.0.0",),
        rule_digests=("2" * 64,),
        required_proof_refs=("proof:source-core-preserved",),
        expected_effect="ECOLOGICAL_OBLIGATION:SOURCE_CORE_PRESERVED:PROVEN",
        expected_output_digests=("a" * 64,),
    )
    participant_identity_bindings = tuple(
        EcologicalParticipantIdentityProofBinding(
            participant_ref=participant,
            proof_ref="proof:p-id:" + hashlib.sha256(participant.encode()).hexdigest(),
            receipt_ref="p-id-receipt-sha256:" + hashlib.sha256(participant.encode()).hexdigest(),
            identity_contract_ref="ps-identity-contract-sha256:" + hashlib.sha256((participant + ":contract").encode()).hexdigest(),
            identity_scope_digest=hashlib.sha256((participant + ":scope").encode()).hexdigest(),
            certificate_digest=hashlib.sha256((participant + ":certificate").encode()).hexdigest(),
            checker_version="eag-ps-checker:0.2.0",
            candidate_language_digest=hashlib.sha256((participant + ":language").encode()).hexdigest(),
            candidate_language_complete="true",
        )
        for participant in ("structure:A", "structure:B")
    )
    proof_reference_bindings = []
    for identity in participant_identity_bindings:
        proof_reference_bindings.append(EcologicalProofReferenceBinding(
            proof_ref=identity.proof_ref, source_kind="P_ID_RECEIPT",
            participant_ref=identity.participant_ref,
            source_scope_digest=identity.identity_scope_digest,
            source_certificate_digest=identity.certificate_digest,
            source_contract_ref=identity.identity_contract_ref,
            source_receipt_ref=identity.receipt_ref,
            certificate_node_ref="proof-node:p-id:" + identity.participant_ref.rsplit(":", 1)[-1],
            rule_ref="rule:lcse.ecological.proof_reference.p_id",
            rule_version="1.0.0", rule_digest="6" * 64,
            expected_output_digest="c" * 64,
        ))
    proof_reference_bindings.append(EcologicalProofReferenceBinding(
        proof_ref="proof:source-core-preserved", source_kind="LOCAL_PROOF_CERTIFICATE",
        participant_ref="", source_scope_digest="9" * 64,
        source_certificate_digest="8" * 64,
        source_contract_ref="proof-target-contract:" + "7" * 64,
        source_receipt_ref="", certificate_node_ref="proof-node:source-core-ref",
        rule_ref="rule:lcse.ecological.proof_reference.local",
        rule_version="1.0.0", rule_digest="5" * 64,
        expected_output_digest="b" * 64,
    ))
    proof_reference_bindings = tuple(sorted(proof_reference_bindings, key=lambda item: item.proof_ref))
    required_refs = ("proof:source-core-preserved",)
    binding = replace(binding, required_proof_refs=required_refs)
    artifact = seal_ecological_relation_proof_artifact(EcologicalRelationProofArtifact(
        tenant_ref=tenant_id,
        scope_id="scope:ecological",
        relation_ref="relation:derivation:A:B",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=("structure:A", "structure:B"),
        relation_constraint_basis_digest="b" * 64,
        proof_target_assignment_digest="c" * 64,
        proof_obligation_kinds=("SOURCE_CORE_PRESERVED",),
        required_proof_refs=required_refs,
        scope_basis_digest="d" * 64,
        evidence_snapshot_digest="e" * 64,
        rule_snapshot_digest="f" * 64,
        certificate_digest="1" * 64,
        obligation_bindings=(binding,),
        participant_identity_bindings=participant_identity_bindings,
        proof_reference_bindings=proof_reference_bindings,
        scope_snapshot_digest="9" * 64,
    ))
    assert store.verify_schema() is True
    assert store.put(artifact) is True
    assert store.put(artifact) is False
    assert store.get_by_digest(artifact.content_digest) == artifact
    snapshot = store.snapshot()
    assert snapshot.artifacts == (artifact,)
    assert store.verify_integrity() is True

    other_tenant = "tenant:other-" + uuid.uuid4().hex
    other = PostgresEcologicalRelationProofArtifactStore(
        app_factory, tenant_context=lambda: other_tenant,
    )
    assert other.get_by_digest(artifact.content_digest) is None
    with pytest.raises(ValueError, match="TENANT_BINDING_MISMATCH"):
        other.put(artifact)

    with app_factory.admin_factory() as admin:
        with pytest.raises(psycopg.Error):
            admin.execute(
                "UPDATE lcse_ecological_relation_proof_artifact "
                "SET artifact_json='{}'::jsonb WHERE tenant_id=%s AND content_digest=%s",
                (tenant_id, artifact.content_digest),
            )
    with app_factory.admin_factory() as admin:
        with pytest.raises(psycopg.Error):
            admin.execute(
                "DELETE FROM lcse_ecological_relation_proof_artifact "
                "WHERE tenant_id=%s AND content_digest=%s",
                (tenant_id, artifact.content_digest),
            )


def _make_p_id_record(tenant_ref: str, private_key, *, scope_digest="a" * 64):
    from lcse_nextgen.ps_identity import Ed25519PSIdentityReceiptSigner

    now = datetime.now(timezone.utc)
    certificate = {"schema": "finite-ps-certificate/0.1", "proof": "bounded"}
    certificate_digest = digest(certificate)
    signer = Ed25519PSIdentityReceiptSigner(
        private_key, "ed25519:p-id-test:key-1",
        issuer_ref="issuer:p-id-test", checker_ref="checker:p-id-test",
    )
    body = {
        "tenant_ref": tenant_ref,
        "target_structure_ref": "structure:postgres-test",
        "identity_contract_ref": "identity-contract:postgres-test",
        "scope_id": "scope:postgres-test",
        "scope_digest": scope_digest,
        "anchor_ref": "anchor:postgres-test",
        "semantic_version": "sem:postgres-test",
        "logic_layer_ref": "logic:structure-computation",
        "precision_ref": "precision:local",
        "limiting_standard_ref": "limit:local",
        "application_range_ref": "range:postgres-test",
        "time_window_ref": "time-window:postgres-test",
        "rank_ref": "rank:local",
        "candidate_language_ref": "language:eag-ps",
        "candidate_language_version": "0.2.0",
        "candidate_language_digest": "b" * 64,
        "candidate_language_complete": "true",
        "generation_manifest_digest": "c" * 64,
        "projection_digest": "d" * 64,
        "source_evidence_snapshot_digest": "e" * 64,
        "scope_evidence_snapshot_digest": "f" * 64,
        "rule_snapshot_ref": "rules:postgres-test",
        "rule_version": "v1",
        "rule_snapshot_digest": "1" * 64,
        "certificate_ref": "ps-certificate-sha256:" + certificate_digest,
        "certificate_digest": certificate_digest,
        "checker_version": "checker:v1",
        "issued_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=1)).isoformat(),
    }
    receipt = signer.sign(body)
    return PSIdentityRecord(
        tenant_ref, receipt, certificate, "d" * 64, now.isoformat(),
    )


def test_postgres_p_id_store_persists_readbacks_and_isolates_tenants(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    private = Ed25519PrivateKey.generate()
    tenant_a = PostgresPSIdentityRecordStore(
        app_factory, tenant_context=lambda: "tenant:migrated-a",
        verify_on_startup=False,
    )
    tenant_b = PostgresPSIdentityRecordStore(
        app_factory, tenant_context=lambda: "tenant:migrated-b",
        verify_on_startup=False,
    )
    record_a = _make_p_id_record("tenant:migrated-a", private)
    record_b = _make_p_id_record("tenant:migrated-b", private)
    assert record_a.validate() == ()
    assert record_b.validate() == ()
    assert tenant_a.put(record_a) == record_a
    assert tenant_b.put(record_b) == record_b
    assert tenant_a.get(record_a.receipt.receipt_ref) == record_a
    assert tenant_b.get(record_b.receipt.receipt_ref) == record_b
    assert tenant_a.get(record_b.receipt.receipt_ref) is None
    assert tenant_b.get(record_a.receipt.receipt_ref) is None
    assert tenant_a.verify_integrity()
    assert tenant_b.verify_integrity()


def test_postgres_p_id_store_rejects_tenant_substitution_and_immutable_conflict(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    private = Ed25519PrivateKey.generate()
    tenant_a = PostgresPSIdentityRecordStore(
        app_factory, tenant_context=lambda: "tenant:migrated-a",
        verify_on_startup=False,
    )
    tenant_b = PostgresPSIdentityRecordStore(
        app_factory, tenant_context=lambda: "tenant:migrated-b",
        verify_on_startup=False,
    )
    record_a = _make_p_id_record("tenant:migrated-a", private)
    import pytest
    with pytest.raises(ValueError, match="POSTGRES_P_ID_TENANT_BINDING_MISMATCH"):
        tenant_b.put(record_a)
    assert tenant_a.put(record_a) == record_a
    tampered = replace(record_a, projection_digest="9" * 64)
    with pytest.raises(ValueError, match="POSTGRES_P_ID_RECORD_INVALID"):
        tenant_a.put(tampered)
    assert tenant_a.verify_integrity()


def _make_ps_identity_target_contract(
    tenant_ref: str, private_key, *,
    scope_id="scope:postgres-identity-contract",
    target_ref="object:postgres-identity-contract",
    scope_digest="a" * 64,
    source_evidence_digest="c" * 64,
    scope_evidence_digest="d" * 64,
):
    now = datetime.now(timezone.utc)
    signer = Ed25519PSIdentityTargetContractSigner(
        private_key, "ed25519:ps-identity-contract:postgres-test",
        issuer_ref="issuer:ps-identity-contract:postgres-test",
    )
    return signer.sign({
        "tenant_ref": tenant_ref,
        "scope_id": scope_id,
        "scope_digest": scope_digest,
        "target_structure_ref": target_ref,
        "object_domain_digest": "b" * 64,
        "semantic_version": "semantics:v1",
        "precision_ref": "precision:exact",
        "logic_layer_ref": "logic:structure-computation",
        "limiting_standard_ref": "limit:local",
        "application_range_ref": "range:local",
        "time_window_ref": "time:current",
        "rank_ref": "rank:local",
        "target_extension": (target_ref,),
        "candidate_language_ref": "language:eag-ps",
        "candidate_language_version": "0.2.0",
        "candidate_generator_ref": "eag-ps-finite-enumerator",
        "candidate_generator_version": "0.2.0",
        "schema": (("active", "Bool"),),
        "constants": (("active", (False, True)),),
        "candidate_language_complete": True,
        "source_evidence_snapshot_digest": source_evidence_digest,
        "scope_evidence_snapshot_digest": scope_evidence_digest,
        "rule_snapshot_ref": "rules:postgres-identity-contract",
        "rule_version": "v1",
        "rule_snapshot_digest": "e" * 64,
        "issued_at": (now - timedelta(minutes=1)).isoformat(),
        "expires_at": (now + timedelta(hours=1)).isoformat(),
    })


def test_postgres_p_id_identity_contract_store_persists_and_isolates_tenants(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    private = Ed25519PrivateKey.generate()
    tenant_a = PostgresPSIdentityTargetContractStore(
        app_factory, tenant_context=lambda: "tenant:contract-a",
        verify_on_startup=False,
    )
    tenant_b = PostgresPSIdentityTargetContractStore(
        app_factory, tenant_context=lambda: "tenant:contract-b",
        verify_on_startup=False,
    )
    contract_a = _make_ps_identity_target_contract("tenant:contract-a", private)
    contract_b = _make_ps_identity_target_contract(
        "tenant:contract-b", private, scope_id="scope:contract-b",
        target_ref="object:postgres-identity-contract-b",
    )
    assert contract_a.validate() == ()
    assert contract_b.validate() == ()
    assert tenant_a.put(contract_a)
    assert tenant_b.put(contract_b)
    assert tenant_a.get("tenant:contract-a", contract_a.scope_id, contract_a.target_structure_ref) == contract_a
    assert tenant_b.get("tenant:contract-b", contract_b.scope_id, contract_b.target_structure_ref) == contract_b
    assert tenant_a.get("tenant:contract-a", contract_b.scope_id, contract_b.target_structure_ref) is None
    assert tenant_a.verify_integrity()
    assert tenant_b.verify_integrity()


def test_postgres_p_id_identity_contract_store_keeps_multiple_immutable_scope_versions(migrated_postgres_runtime):
    import pytest
    app_factory, _, _ = migrated_postgres_runtime
    private = Ed25519PrivateKey.generate()
    store = PostgresPSIdentityTargetContractStore(
        app_factory, tenant_context=lambda: "tenant:contract-versions",
        verify_on_startup=False,
    )
    first = _make_ps_identity_target_contract(
        "tenant:contract-versions", private,
        scope_digest="a" * 64,
        source_evidence_digest="c" * 64,
        scope_evidence_digest="d" * 64,
    )
    second = _make_ps_identity_target_contract(
        "tenant:contract-versions", private,
        scope_digest="f" * 64,
        source_evidence_digest="1" * 64,
        scope_evidence_digest="2" * 64,
    )
    third = _make_ps_identity_target_contract(
        "tenant:contract-versions", private,
        scope_digest=first.scope_digest,
        source_evidence_digest="9" * 64,
        scope_evidence_digest="8" * 64,
    )
    assert store.put(first)
    assert store.put(second)
    # The same local identity scope may have multiple immutable source-snapshot
    # versions. Replay resolves the exact historical contract_ref; current
    # scope lookup selects the newest version.
    assert store.put(third)
    assert store.get(
        "tenant:contract-versions", first.scope_id, first.target_structure_ref,
        first.scope_digest, contract_ref=first.contract_ref,
    ) == first
    assert store.get(
        "tenant:contract-versions", third.scope_id, third.target_structure_ref,
        third.scope_digest, contract_ref=third.contract_ref,
    ) == third
    assert store.get(
        "tenant:contract-versions", third.scope_id, third.target_structure_ref,
        third.scope_digest,
    ) == third
    assert store.get(
        "tenant:contract-versions", second.scope_id, second.target_structure_ref,
        second.scope_digest,
    ) == second
    with pytest.raises(ValueError, match="SCOPE_DIGEST_REQUIRED"):
        store.get(
            "tenant:contract-versions", first.scope_id, first.target_structure_ref,
        )
    assert store.verify_integrity()



def test_postgres_p_id_contract_renewal_persists_signed_approval_and_reduces_new_scope(migrated_postgres_runtime):
    from test_ps_identity import _evidence_backed_fixture, make_service, NOW as P_ID_NOW
    from lcse_nextgen.ps_identity import PSIdentityLockStatus, SnapshotPSReductionProjector
    app_factory, _, _ = migrated_postgres_runtime
    scope, snapshot, old_resolver, old_contract, contract_verifier, contract_signer = _evidence_backed_fixture()
    tenant = scope.tenant_ref
    store = PostgresPSIdentityTargetContractStore(
        app_factory, tenant_context=lambda: tenant, verify_on_startup=False,
    )
    assert store.put(old_contract)

    expanded_scope = replace(
        scope,
        object_domain=replace(
            scope.object_domain,
            snapshot_ref="objects:postgres-authority-renewal",
            closure_certificate_ref="proof:closed-object-universe:postgres-authority-renewal",
        ),
    )
    terms = PSIdentityTargetContractTerms(
        target_extension=old_contract.target_extension,
        candidate_language_ref=old_contract.candidate_language_ref,
        candidate_language_version=old_contract.candidate_language_version,
        candidate_generator_ref=old_contract.candidate_generator_ref,
        candidate_generator_version=old_contract.candidate_generator_version,
        schema=old_contract.schema,
        constants=old_contract.constants,
        candidate_language_complete=old_contract.candidate_language_complete,
    )
    approval_request = PSIdentityTargetContractApprovalRequestV1.create(
        expanded_scope, snapshot, target_structure_ref="object:a",
        requester_ref="service:postgres-open-domain-renewal",
        now=P_ID_NOW - timedelta(minutes=1),
    )
    approval_private = Ed25519PrivateKey.generate()
    approval_signer = PSIdentityTargetContractApprovalSigner(
        approval_private, "ed25519:ps-identity-contract-approval:postgres",
        issuer_ref="issuer:postgres-identity-governance",
    )
    approval_verifier = Ed25519PSIdentityTargetContractApprovalVerifier(
        approval_private.public_key(), "ed25519:ps-identity-contract-approval:postgres",
        issuer_ref="issuer:postgres-identity-governance",
    )
    identity_scope = expanded_scope.to_identity_local_scope("object:a")
    approval_body = {
        "tenant_ref": tenant,
        "scope_id": expanded_scope.scope_id,
        "target_structure_ref": "object:a",
        "request_ref": approval_request.request_ref,
        "scope_digest": identity_scope.scope_digest,
        "object_domain_digest": expanded_scope.object_domain.snapshot_digest,
        "semantic_version": expanded_scope.semantic_domain.semantic_version,
        "precision_ref": expanded_scope.semantic_domain.precision_ref,
        "logic_layer_ref": expanded_scope.logic_layer_ref,
        "limiting_standard_ref": expanded_scope.limiting_standard_ref,
        "application_range_ref": expanded_scope.application_range_ref,
        "time_window_ref": expanded_scope.time_window_ref,
        "rank_ref": expanded_scope.rank_ref,
        "source_evidence_snapshot_digest": snapshot.snapshot_digest,
        "scope_evidence_snapshot_digest": expanded_scope.evidence_domain.snapshot_digest,
        "rule_snapshot_ref": expanded_scope.rule_snapshot_ref,
        "rule_version": expanded_scope.rule_version,
        "rule_snapshot_digest": dict(expanded_scope.parameter_digests)["rule_snapshot"],
        "terms_digest": digest(terms.body()),
        "approver_ref": "approver:postgres-identity-governance",
        "issued_at": (P_ID_NOW - timedelta(minutes=1)).isoformat(),
        "expires_at": (P_ID_NOW + timedelta(hours=1)).isoformat(),
    }
    approval = approval_signer.sign(approval_body)
    renewal = PSIdentityTargetContractApprovalRenewalServiceV1(
        contract_store=store,
        contract_signer=contract_signer,
        contract_verifier=contract_verifier,
        approval_verifier=approval_verifier,
    )
    renewed = renewal.issue(
        expanded_scope, snapshot, target_structure_ref="object:a",
        terms=terms, approval_request=approval_request, approval=approval, now=P_ID_NOW,
    )
    assert renewed.scope_digest == identity_scope.scope_digest
    assert store.get(tenant, expanded_scope.scope_id, "object:a", identity_scope.scope_digest) == renewed
    assert store.verify_integrity()

    # The approval record is retained in the same append-only event as the
    # contract issuance, so the audit chain binds approval to contract.
    with app_factory.admin_factory() as connection:
        row = connection.execute(
            "SELECT payload_json FROM lcse_ps_identity_target_contract_event "
            "WHERE tenant_id=%s AND contract_ref=%s",
            (tenant, renewed.contract_ref),
        ).fetchone()
    assert row is not None
    payload = row[0] if not isinstance(row, dict) else row["payload_json"]
    if isinstance(payload, str):
        import json
        payload = json.loads(payload)
    assert payload["approval_ref"] == approval.approval_ref
    assert payload["approval_digest"] == approval.approval_digest
    assert payload["approval_record"]["signature"] == approval.signature

    with app_factory.admin_factory() as connection:
        with pytest.raises(psycopg.errors.CheckViolation):
            connection.execute(
                "UPDATE lcse_ps_identity_target_contract_event SET payload_json='{}'::jsonb "
                "WHERE tenant_id=%s AND contract_ref=%s",
                (tenant, renewed.contract_ref),
            )
        connection.rollback()
    assert store.verify_integrity()

    tampered_approval = replace(approval, signature="A" * 86)
    with pytest.raises(
        ValueError, match="PS_IDENTITY_CONTRACT_RENEWAL_APPROVAL_VERIFICATION_FAILED",
    ):
        renewal.issue(
            expanded_scope, snapshot, target_structure_ref="object:a",
            terms=terms, approval_request=approval_request,
            approval=tampered_approval, now=P_ID_NOW,
        )
    assert store.verify_integrity()

    source_resolver = EvidenceBackedPSReductionSourceResolver(
        contract_store=store,
        contract_verifier=contract_verifier,
        evidence_verifier=old_resolver.evidence_verifier,
        revocation_verifier=old_resolver.revocation_verifier,
    )
    reducer, _ = make_service(projector=SnapshotPSReductionProjector(source_resolver))
    result = reducer.reduce(expanded_scope, snapshot, now=P_ID_NOW)
    assert result.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE
    assert result.receipt is not None
    assert result.receipt.scope_digest == identity_scope.scope_digest

    other_tenant = PostgresPSIdentityTargetContractStore(
        app_factory, tenant_context=lambda: "tenant:contract-renewal-other",
        verify_on_startup=False,
    )
    assert other_tenant.get(
        "tenant:contract-renewal-other", expanded_scope.scope_id,
        "object:a", identity_scope.scope_digest,
    ) is None
    assert store.verify_integrity()



def test_postgres_p_id_identity_contract_store_rejects_tenant_and_immutable_substitution(migrated_postgres_runtime):
    app_factory, _, _ = migrated_postgres_runtime
    private = Ed25519PrivateKey.generate()
    tenant_a = PostgresPSIdentityTargetContractStore(
        app_factory, tenant_context=lambda: "tenant:contract-a",
        verify_on_startup=False,
    )
    tenant_b = PostgresPSIdentityTargetContractStore(
        app_factory, tenant_context=lambda: "tenant:contract-b",
        verify_on_startup=False,
    )
    # Use a distinct immutable scope-version key: the earlier persistence
    # test intentionally populated the helper's default tenant/scope/digest.
    contract = _make_ps_identity_target_contract(
        "tenant:contract-a", private,
        scope_id="scope:postgres-identity-contract-immutable",
        target_ref="object:postgres-identity-contract-immutable",
        scope_digest="9" * 64,
    )
    import pytest
    with pytest.raises(ValueError, match="TENANT_BINDING_MISMATCH"):
        tenant_b.put(contract)
    assert tenant_a.put(contract)
    invalid = replace(contract, signature="")
    with pytest.raises(ValueError, match="RECORD_INVALID"):
        tenant_a.put(invalid)
    import base64
    # Same immutable content address but a different well-formed signature
    # payload must not overwrite the originally persisted contract.
    altered = replace(
        contract,
        signature=base64.urlsafe_b64encode(b"\x00" * 64).rstrip(b"=").decode("ascii"),
    )
    assert altered.contract_ref == contract.contract_ref
    with pytest.raises(ValueError, match="IMMUTABLE_CONFLICT"):
        tenant_a.put(altered)
    assert tenant_a.verify_integrity()




def test_postgres_p_id_contract_renewal_requires_approval_and_durable_readback(
    migrated_postgres_runtime,
):
    app_factory, _, _ = migrated_postgres_runtime
    tenant = "tenant:postgres-contract-renewal"
    private = Ed25519PrivateKey.generate()
    verifier_id = "ed25519:postgres-contract-renewal:v1"
    issuer_ref = "issuer:postgres-independent-authority"
    signer = Ed25519PSIdentityTargetContractSigner(
        private, verifier_id, issuer_ref=issuer_ref,
    )
    contract_verifier = Ed25519PSIdentityTargetContractVerifier(
        private.public_key(), verifier_id, issuer_ref=issuer_ref,
    )
    store = PostgresPSIdentityTargetContractStore(
        app_factory, tenant_context=lambda: tenant, verify_on_startup=False,
    )
    request = PSIdentityTargetContractRenewalRequest(
        tenant_ref=tenant,
        scope_id="scope:postgres-renewal",
        scope_digest="a" * 64,
        target_structure_ref="structure:postgres-renewal",
        object_domain_digest="b" * 64,
        semantic_version="sem:postgres-renewal:v2",
        precision_ref="precision:postgres-renewal",
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:postgres-renewal",
        application_range_ref="range:postgres-renewal",
        time_window_ref="time:postgres-renewal",
        rank_ref="rank:postgres-renewal",
        source_evidence_snapshot_digest="c" * 64,
        scope_evidence_snapshot_digest="d" * 64,
        rule_snapshot_ref="rules:postgres-renewal",
        rule_version="v2",
        rule_snapshot_digest="e" * 64,
    )
    assert request.validate() == ()
    terms = {
        "target_extension": ("structure:postgres-renewal",),
        "candidate_language_ref": "language:eag-ps",
        "candidate_language_version": "0.2.0",
        "candidate_generator_ref": "eag-ps-finite-enumerator",
        "candidate_generator_version": "0.2.0",
        "schema": (("active", "Bool"),),
        "constants": (("active", (False, True)),),
        "candidate_language_complete": True,
    }

    class ApprovalVerifier:
        def verify(self, approval, renewal_request, contract_terms, *, now):
            expected = digest({
                "request_ref": renewal_request.request_ref,
                "contract_terms": dict(contract_terms),
            })
            return approval == expected

    issuer = PSIdentityTargetContractRenewalService(
        signer=signer,
        contract_verifier=contract_verifier,
        approval_verifier=ApprovalVerifier(),
        contract_store=store,
    )
    now = datetime.now(timezone.utc)
    with pytest.raises(PermissionError, match="P_ID_CONTRACT_RENEWAL_AUTHORITY_APPROVAL_REQUIRED"):
        issuer.issue(request, "unapproved", contract_terms=terms, now=now)
    assert store.get(
        tenant, request.scope_id, request.target_structure_ref, request.scope_digest,
    ) is None

    approval = digest({
        "request_ref": request.request_ref,
        "contract_terms": terms,
    })
    contract = issuer.issue(
        request, approval, contract_terms=terms, now=now,
    )
    assert contract.validate() == ()
    assert contract.scope_digest == request.scope_digest
    assert store.get(
        tenant, request.scope_id, request.target_structure_ref, request.scope_digest,
    ) == contract
    altered_terms = {**terms, "candidate_language_version": "0.9.9"}
    with pytest.raises(PermissionError, match="P_ID_CONTRACT_RENEWAL_AUTHORITY_APPROVAL_REQUIRED"):
        issuer.issue(request, approval, contract_terms=altered_terms, now=now)
    assert store.verify_integrity()

def test_postgres_runtime_requires_both_durable_p_id_stores(migrated_postgres_runtime):
    from types import SimpleNamespace
    from lcse_nextgen.postgres_open_domain_runtime import create_postgres_open_domain_runtime
    from lcse_nextgen.ps_identity_sources import InMemoryPSIdentityTargetContractStore

    app_factory, evidence_verifier, formal_verifier = migrated_postgres_runtime
    tenant = "tenant:runtime-p-id"
    identity_record_store = PostgresPSIdentityRecordStore(
        app_factory, tenant_context=lambda: tenant, verify_on_startup=False,
    )
    identity_contract_store = PostgresPSIdentityTargetContractStore(
        app_factory, tenant_context=lambda: tenant, verify_on_startup=False,
    )

    class Generator:
        def generate(self, request):
            return ()

    class Provider:
        def collect(self, candidate, claim, *, now):
            return ()

    class Checker:
        def assess(self, candidate, *, scope_id, now):
            raise AssertionError("unused in composition test")

    from lcse_nextgen.ps_identity import PSIdentityReductionService

    class Projector:
        def __init__(self, contract_store):
            self.resolver = SimpleNamespace(contract_store=contract_store)
        def tenant_context(self):
            return tenant
        def verify_integrity(self):
            return True
        def project(self, *args, **kwargs):
            raise AssertionError("unused in composition test")
        def verify(self, *args, **kwargs):
            return False

    class Signer:
        def sign(self, body):
            raise AssertionError("unused in composition test")

    class ReceiptVerifier:
        def verify(self, receipt, expected, *, now):
            return False

    def identity_reducer(contract_store):
        return PSIdentityReductionService(
            projector=Projector(contract_store), signer=Signer(),
            receipt_verifier=ReceiptVerifier(), record_store=identity_record_store,
            checker_version="eag-ps-checker:composition-test",
        )

    runtime = create_postgres_open_domain_runtime(
        generator=Generator(), evidence_provider=Provider(), formal_checker=Checker(),
        connection_factory=app_factory, tenant_context=lambda: tenant,
        evidence_verifier=evidence_verifier, formal_verifier=formal_verifier,
        identity_reducer=identity_reducer(identity_contract_store),
    )
    assert runtime.identity_record_store is identity_record_store
    assert runtime.identity_contract_store is identity_contract_store

    import pytest
    with pytest.raises(ValueError, match="P_ID_CONTRACT_POSTGRES_STORE_REQUIRED"):
        create_postgres_open_domain_runtime(
            generator=Generator(), evidence_provider=Provider(), formal_checker=Checker(),
            connection_factory=app_factory, tenant_context=lambda: tenant,
            evidence_verifier=evidence_verifier, formal_verifier=formal_verifier,
            identity_reducer=identity_reducer(
                InMemoryPSIdentityTargetContractStore(tenant),
            ),
        )



def test_postgres_open_domain_executes_three_predicate_deployment_p_id_and_recovers(migrated_postgres_runtime):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from test_open_domain_pipeline import CLAIM, request
    from lcse_nextgen.evidence import HMACEvidenceRevocationVerifier
    from lcse_nextgen.open_domain_scope import ObjectDomainClosureStatus
    from lcse_nextgen.ps_identity import (
        Ed25519PSIdentityReceiptSigner, Ed25519PSIdentityReceiptVerifier,
        PSIdentityReductionService, SnapshotPSReductionProjector,
    )
    from lcse_nextgen.ps_identity_sources import (
        Ed25519PSIdentityTargetContractSigner,
        Ed25519PSIdentityTargetContractVerifier,
        EvidenceBackedPSReductionSourceResolver,
        PSIdentityTargetContractTerms,
        PSIdentityTargetContractApprovalSigner,
        Ed25519PSIdentityTargetContractApprovalVerifier,
        PSIdentityTargetContractApprovalRenewalServiceV1,
    )
    from lcse_nextgen.postgres_open_domain_runtime import create_postgres_open_domain_runtime

    app_factory, _, _ = migrated_postgres_runtime
    evidence_verifier = HMACEvidenceVerifier(
        b"postgres-pid-evidence-verifier-key-at-least-32-bytes!!",
        "evidence:postgres:p-id:deployment",
    )
    formal_verifier = HMACCandidateFormalVerifier(
        b"postgres-pid-formal-verifier-key-at-least-32-bytes!!",
        "formal:postgres:p-id:deployment",
    )
    tenant = "tenant:p"
    now = datetime.now(timezone.utc)
    revocation_verifier = HMACEvidenceRevocationVerifier(
        b"postgres-pid-revocation-key-at-least-32-bytes!!",
        "revocation:postgres:p-id:deployment",
    )
    seed_evidence_store = PostgresEvidenceStore(
        app_factory, tenant_context=lambda: tenant,
        verifier=evidence_verifier, revocation_verifier=revocation_verifier,
    )

    # The frozen witness universe contains one valid deployment and three
    # independent counterexamples, with one evidence-backed claim per predicate.
    valid_ref = CLAIM.subject_ref
    witness_values = {
        valid_ref: {
            "predicate:active": True,
            "predicate:no-unapproved-service": True,
            "predicate:unique-service-identity": True,
        },
        "deployment:missing-api": {
            "predicate:active": False,
            "predicate:no-unapproved-service": True,
            "predicate:unique-service-identity": True,
        },
        "deployment:unapproved-metrics": {
            "predicate:active": True,
            "predicate:no-unapproved-service": False,
            "predicate:unique-service-identity": True,
        },
        "deployment:duplicate-auth": {
            "predicate:active": True,
            "predicate:no-unapproved-service": True,
            "predicate:unique-service-identity": False,
        },
    }
    predicate_labels = {
        "predicate:active": "required-service-coverage",
        "predicate:no-unapproved-service": "no-unapproved-service",
        "predicate:unique-service-identity": "unique-service-identity",
    }
    claims = [CLAIM]
    for object_ref, values in witness_values.items():
        for predicate_ref, value in values.items():
            if object_ref == valid_ref and predicate_ref == CLAIM.predicate_ref:
                continue
            claims.append(ClaimRecord(
                "claim:zz-deployment:" + predicate_labels[predicate_ref] + ":" + object_ref,
                object_ref, predicate_ref, "true" if value else "false",
                CLAIM.scope_id, CLAIM.semantics_version,
            ))
    claims = tuple(sorted(claims, key=lambda item: item.claim_id))
    evidence_bundles = {}
    for index, claim in enumerate(claims):
        assert seed_evidence_store.register_claim(claim)
        value = claim.object_ref
        payload = {
            "claim_id": claim.claim_id,
            "tenant_ref": tenant,
            "scope_id": claim.scope_id,
            "subject_ref": claim.subject_ref,
            "predicate_ref": claim.predicate_ref,
            "object_ref": claim.object_ref,
            "semantics_version": claim.semantics_version,
        }
        record = EvidenceRecord(
            "evidence:postgres:deployment:" + str(index),
            claim.claim_id, "SUPPORTS",
            "source:postgres:deployment:" + str(index),
            "family:postgres:deployment:" + str(index),
            claim.scope_id, (now - timedelta(minutes=2)).isoformat(),
            payload, digest(payload), EvidenceVerification.VERIFIED,
            (now + timedelta(hours=1)).isoformat(),
            ("source-doc:postgres:deployment:" + str(index),),
        )
        receipt = evidence_verifier.sign(
            record, verified_at=(now - timedelta(minutes=1)).isoformat(),
            expires_at=(now + timedelta(minutes=30)).isoformat(),
        )
        assert seed_evidence_store.append_evidence(record, receipt=receipt, now=now)
        if claim.claim_id == CLAIM.claim_id:
            evidence_bundles[claim.claim_id] = EvidenceBundle(record, receipt)

    source_snapshot = seed_evidence_store.snapshot()
    all_claim_refs = tuple(sorted(claim.claim_id for claim in claims))
    evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        source_snapshot, claim_ids=all_claim_refs, scope_id=CLAIM.scope_id,
    )
    from lcse_nextgen.open_domain_scope import OpenDomainScopeMode
    from lcse_nextgen.proof_target_contract import HMACProofTargetContractAuthority
    from lcse_nextgen.postgres_proof_target_contract_store import PostgresProofTargetContractStore

    proof_target_authority = HMACProofTargetContractAuthority(
        b"postgres-open-domain-scope-target-authority-key-32bytes",
        "issuer:postgres-open-domain-scope-authority",
    )
    proof_target_contract = proof_target_authority.sign(
        tenant_ref=tenant,
        scope_id=CLAIM.scope_id,
        target_ref=valid_ref,
        semantic_version=CLAIM.semantics_version,
        expected_structure_ref="structure:postgres-deployment",
        expected_effect="OPEN_DOMAIN_SCOPE",
        required_assumption_refs=("assumption:bounded-deployment-witnesses",),
        required_identity_target_refs=(valid_ref,),
        issued_at=(now - timedelta(minutes=1)).isoformat(),
        expires_at=(now + timedelta(hours=2)).isoformat(),
    )
    authority_contract_store = PostgresProofTargetContractStore(
        app_factory.admin_factory, tenant_context=lambda: tenant,
        verify_on_startup=False,
    )
    authority_contract_store.put(proof_target_contract, now=now)

    base_scope = OpenDomainScopeSnapshot(
        tenant_ref=tenant,
        scope_id=CLAIM.scope_id,
        anchor_ref="anchor:postgres-deployment",
        target_ref=valid_ref,
        target_contract_ref=proof_target_contract.contract_ref,
        claim_ref=CLAIM.claim_id,
        object_domain=ObjectDomainSnapshot(
            "objects:postgres-deployment",
            tuple(sorted((
                ObjectDomainEntry(
                    object_ref, "v1", "type:deployment",
                    digest({"deployment": object_ref}),
                )
                for object_ref in witness_values
            ), key=lambda item: item.object_ref)),
            "objects:postgres-deployment:closed",
            source_scope_id=CLAIM.scope_id,
            closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
            closure_certificate_ref="proof:postgres-deployment:closed-witness-universe",
        ),
        semantic_domain=SemanticDomainSnapshot(
            "semantics:postgres-deployment", CLAIM.semantics_version,
            "dsl:deployment", "types:deployment", "precision:deployment",
            tuple(sorted((
                SemanticBinding(
                    predicate_ref, "PREDICATE", "v1",
                    digest({"predicate": predicate_ref}),
                )
                for predicate_ref in predicate_labels
            ), key=lambda item: item.semantic_ref)),
        ),
        evidence_domain=evidence_domain,
        rule_snapshot_ref="rules:postgres-deployment",
        rule_version="1",
        assumptions=("assumption:bounded-deployment-witnesses",),
        observation_limit_ref="observation:deployment-local",
        maximum_converged_boundary_ref="boundary:deployment-local",
        resource_budget_ref="budget:deployment-100000",
        parameter_digests=tuple(sorted(
            (key, digest({"parameter": key, "ref": value}))
            for key, value in {
                "anchor": "anchor:postgres-deployment",
                "target": valid_ref,
                "target_contract": proof_target_contract.contract_ref,
                "rule_snapshot": "rules:postgres-deployment",
                "precision": "precision:deployment",
                "observation_limit": "observation:deployment-local",
                "maximum_converged_boundary": "boundary:deployment-local",
                "resource_budget": "budget:deployment-100000",
            }.items()
        )),
        related_claim_refs=tuple(sorted(
            claim.claim_id for claim in claims if claim.claim_id != CLAIM.claim_id
        )),
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:postgres-deployment-local",
        application_range_ref="range:microservice-deployment",
        time_window_ref="time-window:postgres-deployment-e2e",
        rank_ref="rank:deployment-identity",
        identity_lock_required=True,
        identity_target_refs=(valid_ref,),
        scope_mode=OpenDomainScopeMode.CLOSED_PROVEN,
    )
    assert base_scope.validate() == ()
    identity_source_snapshot = seed_evidence_store.snapshot_for_claims(
        base_scope.claim_refs, base_scope.scope_id,
    )

    contract_private = Ed25519PrivateKey.generate()
    contract_signer = Ed25519PSIdentityTargetContractSigner(
        contract_private, "ed25519:postgres-p-id-contract:deployment",
        issuer_ref="issuer:postgres-p-id-contract:deployment",
    )
    contract_verifier = Ed25519PSIdentityTargetContractVerifier(
        contract_private.public_key(), "ed25519:postgres-p-id-contract:deployment",
        issuer_ref="issuer:postgres-p-id-contract:deployment",
    )
    schema = tuple(sorted((
        (predicate_ref, "Bool") for predicate_ref in predicate_labels
    )))
    contract = contract_signer.sign({
        "tenant_ref": tenant,
        "scope_id": base_scope.scope_id,
        "scope_digest": base_scope.to_identity_local_scope(valid_ref).scope_digest,
        "target_structure_ref": valid_ref,
        "object_domain_digest": base_scope.object_domain.snapshot_digest,
        "semantic_version": base_scope.semantic_domain.semantic_version,
        "precision_ref": base_scope.semantic_domain.precision_ref,
        "logic_layer_ref": base_scope.logic_layer_ref,
        "limiting_standard_ref": base_scope.limiting_standard_ref,
        "application_range_ref": base_scope.application_range_ref,
        "time_window_ref": base_scope.time_window_ref,
        "rank_ref": base_scope.rank_ref,
        "target_extension": (valid_ref,),
        "candidate_language_ref": "language:eag-ps:deployment",
        "candidate_language_version": "0.2.0",
        "candidate_generator_ref": "eag-ps-finite-enumerator",
        "candidate_generator_version": "0.2.0",
        "schema": schema,
        "constants": tuple((field, (False, True)) for field, _ in schema),
        "candidate_language_complete": True,
        "source_evidence_snapshot_digest": identity_source_snapshot.snapshot_digest,
        "scope_evidence_snapshot_digest": base_scope.evidence_domain.snapshot_digest,
        "rule_snapshot_ref": base_scope.rule_snapshot_ref,
        "rule_version": base_scope.rule_version,
        "rule_snapshot_digest": dict(base_scope.parameter_digests)["rule_snapshot"],
        "issued_at": (now - timedelta(minutes=1)).isoformat(),
        "expires_at": (now + timedelta(hours=1)).isoformat(),
    })
    identity_contract_store = PostgresPSIdentityTargetContractStore(
        app_factory, tenant_context=lambda: tenant, verify_on_startup=False,
    )
    identity_contract_store.put(contract, now=now)
    proposal_batch_store = PostgresPSPredicateProposalBatchStore(
        app_factory, tenant_context=lambda: tenant, verify_on_startup=False,
    )

    class PredicateProposalProvider:
        calls = 0
        last_anchor = None
        last_universe_refs = ()

        def propose(self, anchor, *, schema, constants, universe_refs, rows, now):
            self.calls += 1
            self.last_anchor = anchor
            self.last_universe_refs = universe_refs
            generation = generate_finite_candidates(schema, constants)
            evidence_refs = tuple(sorted(
                set(anchor.positive_evidence_refs) | set(anchor.negative_evidence_refs)
            ))
            if not evidence_refs:
                raise AssertionError("P_id proposal generation requires verified evidence")
            counterexample_refs = (universe_refs[-1],) if universe_refs else ()
            return tuple(
                PredicateProposalV1(
                    proposal_ref="proposal:postgres:deployment:" + atom.candidate_id,
                    anchor_ref=anchor.anchor_ref,
                    scope_ref=anchor.scope_ref,
                    op=atom.op,
                    field=atom.field,
                    field_type=atom.field_type,
                    value=atom.value,
                    definition=f"Finite deployment predicate proposal for {atom.op} {atom.field}.",
                    evidence_refs=evidence_refs,
                    counterexample_refs=counterexample_refs,
                    generator_ref=contract.candidate_generator_ref,
                    generator_version=contract.candidate_generator_version,
                    semantics_version="EAG-PS/0.2.0",
                )
                for atom in generation.candidates
            )

    proposal_provider = PredicateProposalProvider()
    source_resolver = EvidenceBackedPSReductionSourceResolver(
        contract_store=identity_contract_store,
        contract_verifier=contract_verifier,
        evidence_verifier=evidence_verifier,
        revocation_verifier=revocation_verifier,
        predicate_proposal_provider=proposal_provider,
        proposal_batch_store=proposal_batch_store,
    )
    receipt_private = Ed25519PrivateKey.generate()
    receipt_signer = Ed25519PSIdentityReceiptSigner(
        receipt_private, "ed25519:postgres-p-id-receipt:deployment",
        issuer_ref="issuer:postgres-p-id-receipt:deployment",
        checker_ref="checker:eag-ps-independent:postgres-deployment",
    )
    receipt_verifier = Ed25519PSIdentityReceiptVerifier(
        receipt_private.public_key(), "ed25519:postgres-p-id-receipt:deployment",
        issuer_ref="issuer:postgres-p-id-receipt:deployment",
        checker_ref="checker:eag-ps-independent:postgres-deployment",
    )
    identity_record_store = PostgresPSIdentityRecordStore(
        app_factory, tenant_context=lambda: tenant, verify_on_startup=False,
    )
    identity_reducer = PSIdentityReductionService(
        projector=SnapshotPSReductionProjector(source_resolver),
        signer=receipt_signer, receipt_verifier=receipt_verifier,
        record_store=identity_record_store, checker_version="eag-ps-checker:0.2.0",
    )

    candidate = SemanticCandidate(
        "candidate:postgres:deployment:p-id", "RELATION",
        {"predicate": CLAIM.predicate_ref, "value": "true"},
        (), "generator:postgres:deployment", "1.0", CLAIM.scope_id,
    )
    class Generator:
        calls = 0
        def generate(self, run_request):
            self.calls += 1
            return (candidate,)

    class Provider:
        calls = 0
        def collect(self, generated, claim, *, now):
            self.calls += 1
            return (evidence_bundles[claim.claim_id],)

    class Checker:
        def assess(self, generated, *, scope_id, now):
            return formal_verifier.sign(
                generated, scope_id=scope_id, status=CheckStatus.PASS,
                checked_at=now.isoformat(),
                expires_at=(now + timedelta(minutes=20)).isoformat(),
            )

    generator, provider = Generator(), Provider()
    runtime = create_postgres_open_domain_runtime(
        generator=generator, evidence_provider=provider, formal_checker=Checker(),
        connection_factory=app_factory, tenant_context=lambda: tenant,
        evidence_verifier=evidence_verifier, formal_verifier=formal_verifier,
        revocation_verifier=revocation_verifier, identity_reducer=identity_reducer,
    )
    assert runtime.identity_record_store is identity_record_store
    assert runtime.identity_contract_store is identity_contract_store
    assert runtime.predicate_proposal_batch_store is proposal_batch_store
    assert runtime.pipeline.require_p_id_compositional_certificate
    result = runtime.pipeline.run_scoped(
        request(), base_scope, tenant_ref=tenant, now=now,
    )
    assert result.identity_lock_status == "LOCKED_WITHIN_SCOPE"
    assert len(result.identity_bindings) == 1
    binding = result.identity_bindings[0]
    assert binding.receipt_ref.startswith("p-id-receipt-sha256:")
    assert binding.compositional_certificate_ref.startswith("proof-certificate-sha256:")
    stored_record = identity_record_store.get(binding.receipt_ref)
    assert stored_record is not None and stored_record.validate() == ()
    assert stored_record.certificate_payload["minimum_cardinality"] == 3
    assert len(stored_record.certificate_payload["selected"]) == 3
    assert proposal_provider.calls == 1
    assert proposal_batch_store.get_for_anchor(
        proposal_provider.last_anchor.anchor_digest,
        scope_ref=proposal_provider.last_anchor.scope_ref,
        universe_digest=digest(proposal_provider.last_universe_refs),
    ) is not None
    assert set(stored_record.certificate_payload["negative_witnesses"]) == (
        set(witness_values) - {valid_ref}
    )
    certificate = runtime.proof_certificate_store.get(
        binding.compositional_certificate_digest,
    )
    assert certificate is not None and certificate.validate() == ()
    assert certificate.nodes[0].node_kind == "P_ID_IDENTITY"
    journal = runtime.run_store.get(request().request_id)
    assert journal is not None and journal.state == "COMPLETED"
    assert journal.payload["identity_bindings"][0]["compositional_certificate_digest"] == (
        binding.compositional_certificate_digest
    )
    assert runtime.run_store.verify_integrity()
    assert runtime.proof_certificate_store.verify_integrity()
    assert identity_record_store.verify_integrity()
    assert identity_contract_store.verify_integrity()
    assert proposal_batch_store.verify_integrity()

    # Independent receipt verification replays the durable proposal batch
    # without requiring the original semantic proposal provider to be online.
    source_resolver.predicate_proposal_provider = None
    assert identity_reducer.verify_record(
        scope=base_scope, evidence_snapshot=identity_source_snapshot,
        receipt_ref=binding.receipt_ref, now=now + timedelta(minutes=1),
    ) == ()
    assert proposal_provider.calls == 1

    recovered = runtime.pipeline.run_scoped(
        request(), base_scope, tenant_ref=tenant, now=now + timedelta(minutes=1),
    )
    assert recovered.identity_bindings == result.identity_bindings
    assert recovered.identity_lock_status == result.identity_lock_status
    assert generator.calls == 1
    assert provider.calls == 1

    # Compose the real PostgreSQL OpenDomain application boundary with the
    # trusted SIR orchestration seam. The bridge is a recording test double here;
    # its PostgreSQL protocol-runtime path is covered by the separate bridge E2E.
    from lcse_nextgen.open_domain_application import (
        AuthenticatedPrincipal, TenantContextProvider,
    )
    from lcse_nextgen.open_domain_protocol_application import (
        OpenDomainProtocolApplicationService,
    )
    from lcse_nextgen.open_domain_protocol_bridge import OpenDomainProtocolHandoffResult
    from lcse_nextgen.postgres_open_domain_application import (
        create_postgres_open_domain_application,
    )
    from lcse_nextgen.postgres_tenant_rate_limiter import TenantRateLimitPolicy
    from test_sir_v2_protocol import prepared_inputs

    app_context = TenantContextProvider()
    app_candidate = SemanticCandidate(
        "candidate:postgres:authenticated-handoff", "RELATION",
        {"predicate": CLAIM.predicate_ref, "value": "true"},
        (), "generator:postgres:authenticated-handoff", "1.0", CLAIM.scope_id,
    )

    class AppGenerator:
        def generate(self, run_request):
            if run_request.request_id.endswith(":renewed-scope-handoff"):
                return (replace(
                    app_candidate,
                    candidate_id="candidate:postgres:authenticated-handoff:renewed",
                    scope_id=run_request.scope_id,
                ),)
            return (app_candidate,)

    from lcse_nextgen.postgres_open_domain_scope_resolver import PostgresOpenDomainScopeResolver

    # Build the independent proof runtime first, then inject its exact durable
    # stores into the OpenDomain composition. The coordinator factory receives
    # these same instances rather than constructing shadow stores.
    app_checker_ref = "checker:postgres-open-domain-coordinator"
    app_receipt_authority = HMACProofRevalidationVerifier(
        b"postgres-app-coordinator-receipt-key-32-bytes",
        "signer:postgres-app-coordinator",
        checker_ref=app_checker_ref,
    )

    class AppIndependentChecker:
        checker_ref = app_checker_ref
        checker_version = "2.0.0"
        max_input_bytes = 8 * 1024 * 1024
        def check(self, *args, **kwargs):
            raise AssertionError("bundle-aware checker path required")
        def check_with_certificate(self, *args, **kwargs):
            raise AssertionError("bundle-aware checker path required")
        def check_with_bundle(self, *args, **kwargs):
            raise AssertionError("coordinator wiring test does not execute proof tasks")

    with app_context.bind(tenant):
        app_proof_runtime = create_postgres_proof_revalidation_runtime(
            app_factory,
            tenant_context=app_context.current,
            evidence_verifier=evidence_verifier,
            evidence_revocation_verifier=revocation_verifier,
            rule_authority_verifier=HMACRuleAuthorityVerifier(
                b"postgres-app-coordinator-rule-authority-key",
                "issuer:postgres-app-coordinator-rules",
            ),
            target_contract_verifier=proof_target_authority,
            receipt_signer=app_receipt_authority,
            receipt_verifier=app_receipt_authority,
            checker_ref=app_checker_ref,
            checker_version="2.0.0",
            worker_id="worker:postgres-app-coordinator",
            checker_profile="finite-rule/2",
            independent_checker=AppIndependentChecker(),
            trust_profile_ref="checker-trust-profile:postgres-app-coordinator",
        )
    
        scope_resolver = PostgresOpenDomainScopeResolver(
            run_store=app_proof_runtime.open_domain_run_store,
            target_contract_store=app_proof_runtime.target_contract_store,
            target_contract_verifier=proof_target_authority,
            tenant_context=app_context.current,
        )

    app_identity_contract_store = PostgresPSIdentityTargetContractStore(
        app_factory, tenant_context=app_context.current, verify_on_startup=False,
    )
    app_identity_record_store = PostgresPSIdentityRecordStore(
        app_factory, tenant_context=app_context.current, verify_on_startup=False,
    )
    app_source_resolver = EvidenceBackedPSReductionSourceResolver(
        contract_store=app_identity_contract_store,
        contract_verifier=contract_verifier,
        evidence_verifier=evidence_verifier,
        revocation_verifier=revocation_verifier,
    )
    app_identity_reducer = PSIdentityReductionService(
        projector=SnapshotPSReductionProjector(app_source_resolver),
        signer=receipt_signer,
        receipt_verifier=receipt_verifier,
        record_store=app_identity_record_store,
        checker_version="eag-ps-checker:0.2.0",
    )

    from lcse_nextgen.ecological_relation_admission import EcologicalRelationAdmissionGate
    from lcse_nextgen.ecological_relation_admission_coordinator import (
        EcologicalRelationAdmissionCoordinator,
    )
    from lcse_nextgen.ecological_relation_replay_service import (
        EcologicalRelationProofReplayService,
    )

    coordinator_dependencies = {}

    def coordinator_factory(dependencies):
        coordinator_dependencies["value"] = dependencies
        proof_runtime = dependencies.proof_revalidation_runtime
        replay_service = EcologicalRelationProofReplayService(
            dependencies.proof_revalidation_store,
            proof_runtime.worker,
            dependencies.local_scope_store,
        )
        checker = proof_runtime.semantic_checker
        admission_gate = EcologicalRelationAdmissionGate(
            target_contract_store=dependencies.proof_target_contract_store,
            target_contract_verifier=checker.target_contract_verifier,
            artifact_store=dependencies.ecological_relation_artifact_store,
            certificate_store=dependencies.proof_certificate_store,
            revalidation_store=dependencies.proof_revalidation_store,
            receipt_verifier=proof_runtime.receipt_verifier,
            local_scope_store=dependencies.local_scope_store,
            evidence_store=dependencies.evidence_store,
            rule_store=proof_runtime.rule_store,
            identity_record_store=dependencies.identity_record_store,
            identity_receipt_verifier=app_identity_reducer.receipt_verifier,
            identity_contract_store=dependencies.identity_contract_store,
            identity_contract_verifier=(
                app_identity_reducer.projector.resolver.contract_verifier
            ),
        )
        return EcologicalRelationAdmissionCoordinator(
            replay_service,
            admission_gate,
            proof_replay_bundle_store=dependencies.proof_replay_bundle_store,
        )

    app_bundle = create_postgres_open_domain_application(
        SimpleNamespace(verify=lambda principal_value, *, now: True),
        {
            "open_domain:execute": TenantRateLimitPolicy(
                capacity=20, refill_per_second="1", max_cost=20, version="v1",
            ),
        },
        connection_factory=app_factory,
        tenant_context=app_context,
        generator=AppGenerator(),
        evidence_provider=provider,
        formal_checker=Checker(),
        evidence_verifier=evidence_verifier,
        formal_verifier=formal_verifier,
        revocation_verifier=revocation_verifier,
        scope_resolver=scope_resolver,
        identity_reducer=app_identity_reducer,
        proof_revalidation_runtime=app_proof_runtime,
        ecological_relation_admission_coordinator_factory=coordinator_factory,
        # The approved contract is issued at now + 2 minutes by the renewal
        # workflow below. Pin this application clock beyond that instant so
        # the protocol request tests the valid-current-contract path rather
        # than racing wall-clock time against a future-dated contract.
        clock=lambda: now + timedelta(minutes=5),
    )
    dependencies = coordinator_dependencies["value"]
    assert dependencies.proof_revalidation_runtime is app_proof_runtime
    assert dependencies.local_scope_store is app_bundle.runtime.local_scope_store
    assert dependencies.proof_revalidation_store is app_proof_runtime.revalidation_store
    assert dependencies.proof_certificate_store is app_proof_runtime.certificate_store
    assert dependencies.proof_replay_bundle_store is app_proof_runtime.input_bundle_store
    assert dependencies.identity_record_store is app_bundle.runtime.identity_record_store
    assert dependencies.identity_contract_store is app_bundle.runtime.identity_contract_store
    assert dependencies.identity_reducer is app_bundle.runtime.pipeline.identity_reducer
    assert dependencies.identity_record_store.tenant_context == app_context.current
    assert dependencies.identity_contract_store.tenant_context == app_context.current
    assert app_bundle.runtime.proof_replay_bundle_store is app_proof_runtime.input_bundle_store
    assert isinstance(
        app_bundle.runtime.ecological_relation_admission_coordinator,
        EcologicalRelationAdmissionCoordinator,
    )
    assert (
        app_bundle.runtime.ecological_relation_admission_coordinator.replay_service.worker
        is app_proof_runtime.worker
    )
    assert app_bundle.verify_schema()
    app_now = datetime.now(timezone.utc)
    principal = AuthenticatedPrincipal(
        subject_ref="subject:postgres-app-operator",
        tenant_ref=tenant,
        issuer_ref="issuer:postgres-app-test",
        token_id="token:postgres-app-test",
        credential="postgres.app.test.credential",
        capabilities=("capability:open-domain:execute",),
        issued_at=(app_now - timedelta(minutes=1)).isoformat(),
        expires_at=(app_now + timedelta(hours=1)).isoformat(),
    )
    grant_connection = app_factory.admin_factory()
    try:
        with grant_connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO lcse_claim_access_grant "
                "(tenant_id,grant_id,claim_id,scope_id,subject_ref,action,valid_from,"
                "valid_until,issuer_ref,created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    tenant, "claim-grant:postgres-app-handoff", CLAIM.claim_id,
                    CLAIM.scope_id, principal.subject_ref, "open_domain:execute",
                    app_now - timedelta(minutes=1), app_now + timedelta(hours=1),
                    "issuer:postgres-app-test", app_now,
                ),
            )
        grant_connection.commit()
    except Exception:
        grant_connection.rollback()
        raise
    finally:
        grant_connection.close()

    app_request = replace(
        request(),
        request_id="request:postgres:authenticated-handoff",
        scope_snapshot_ref="open-domain-scope-sha256:" + base_scope.scope_digest,
    )
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from lcse_nextgen import ProtocolState
    from lcse_nextgen.backend_registry import (
        BackendProfileRecord, BackendRegistry, HMACBackendAuthorityVerifier,
    )
    from lcse_nextgen.compiler import BackendCapabilityProfile
    from lcse_nextgen.open_domain_protocol_bridge import OpenDomainProtocolHandoffService
    from lcse_nextgen.open_domain_sir_builder import OpenDomainSIRBuilder
    from lcse_nextgen.ps_identity_revocation import (
        Ed25519PSIdentityRevocationSnapshotSigner,
        Ed25519PSIdentityRevocationSnapshotVerifier,
    )
    from lcse_nextgen.rules import RuleRegistry
    from test_sir_protocol import CTX, RULE_AUTHORITY, RULE_REGISTRY
    from test_sir_v2_backend import admissible_context
    from open_domain_sir_test_support import PostgresOpenDomainSIRAssemblyProvider

    assembly_provider = PostgresOpenDomainSIRAssemblyProvider()
    sir_builder = OpenDomainSIRBuilder(
        candidate_store=app_bundle.runtime.candidate_store,
        identity_record_store=app_bundle.runtime.identity_record_store,
        evidence_store=app_bundle.runtime.evidence_store,
        tenant_context=app_context,
        scope_resolver=app_bundle.scope_resolver,
        evidence_verifier=evidence_verifier,
        revocation_verifier=revocation_verifier,
        assembly_provider=assembly_provider,
    )

    backend_context = admissible_context()
    backend_operation = backend_context.think_graph.nodes[0].operation
    backend_profile = BackendCapabilityProfile(
        "backend:postgres-open-domain-python", "python", "1.0.0",
        base_scope.scope_id, ("cap:structural",),
        (backend_operation.operation_id,), ("Account",), ("budget:1",),
        (backend_operation.footprint.side_effect_class,), True, True,
    )
    backend_authority = HMACBackendAuthorityVerifier(
        b"postgres-open-domain-backend-authority-key-32bytes",
        "backend:postgres-open-domain:v1",
    )
    backend_record = BackendProfileRecord(
        backend_profile, "issuer:postgres-open-domain-backend",
        "role:backend-authority", "approval:postgres-open-domain-backend",
        "source:postgres-open-domain-backend",
        digest(asdict(backend_profile)),
        (app_now - timedelta(minutes=2)).isoformat(),
        (app_now - timedelta(minutes=1)).isoformat(),
        (app_now + timedelta(hours=1)).isoformat(),
    )
    backend_registry = BackendRegistry(backend_authority)
    backend_registry.register(
        backend_record,
        backend_authority.sign(
            backend_record,
            issued_at=(app_now - timedelta(minutes=1)).isoformat(),
            expires_at=(app_now + timedelta(hours=1)).isoformat(),
        ),
        now=app_now,
    )

    revocation_private = Ed25519PrivateKey.generate()
    revocation_verifier_id = "ed25519:p-id-revocation:postgres-app"
    revocation_signer = Ed25519PSIdentityRevocationSnapshotSigner(
        revocation_private, revocation_verifier_id,
        issuer_ref="issuer:p-id-revocation:postgres-app",
    )
    p_id_revocation_verifier = Ed25519PSIdentityRevocationSnapshotVerifier(
        revocation_private.public_key(), revocation_verifier_id,
        issuer_ref="issuer:p-id-revocation:postgres-app",
        max_age=timedelta(minutes=30), max_ttl=timedelta(minutes=30),
        minimum_sequence=1,
    )

    signed_p_id_revocation_snapshot = revocation_signer.sign(
        tenant_ref=tenant, sequence=1,
        issued_at=app_now.isoformat(),
        expires_at=(app_now + timedelta(minutes=30)).isoformat(),
        revoked_receipt_refs=(),
    )

    class PIdRevocationProvider:
        def get_current(self, *, tenant_ref, issuer_ref):
            if (
                tenant_ref != signed_p_id_revocation_snapshot.tenant_ref
                or issuer_ref != revocation_signer.issuer_ref
            ):
                return None
            return signed_p_id_revocation_snapshot

    class EvidenceSnapshotVerifier:
        def verify_snapshot_ref(self, snapshot_ref, snapshot_digest, tenant_ref, *, now):
            if app_context.current() != tenant_ref:
                return False
            scope_snapshot = app_bundle.scope_resolver.resolve(
                principal, app_request, now=now,
            )
            if (
                not app_bundle.scope_resolver.verify(scope_snapshot, principal, now=now)
                or scope_snapshot.tenant_ref != tenant_ref
                or app_request.scope_snapshot_ref != (
                    "open-domain-scope-sha256:" + scope_snapshot.scope_digest
                )
                or scope_snapshot.scope_id != app_request.scope_id
            ):
                return False
            if snapshot_ref == (
                "open-domain-evidence-domain-by-scope-sha256:" + scope_snapshot.scope_digest
            ):
                return scope_snapshot.evidence_domain.snapshot_digest == snapshot_digest
            if snapshot_ref != "evidence-snapshot-sha256:" + snapshot_digest:
                return False
            snapshot = app_bundle.runtime.evidence_store.snapshot(now=now)
            return (
                snapshot.tenant_ref == tenant_ref
                and snapshot.snapshot_digest == snapshot_digest
            )

    rule_registry = RuleRegistry(
        authority_verifier=RULE_AUTHORITY,
        refinement_checker=RULE_REGISTRY.refinement_checker,
        conflict_checker=RULE_REGISTRY.conflict_checker,
        required_levels=RULE_REGISTRY.required_levels,
    )
    for rule, _receipt in RULE_REGISTRY._records.values():
        scoped_rule = replace(rule, scope={"tenant": tenant})
        rule_registry.register(
            scoped_rule,
            RULE_AUTHORITY.sign(
                scoped_rule, action="PUBLISH",
                issued_at=(app_now - timedelta(minutes=1)).isoformat(),
                expires_at=(app_now + timedelta(hours=1)).isoformat(),
            ),
            now=app_now,
        )

    # Use the real PostgreSQL protocol runtime in this same migration-runner
    # schema. Provider adapters remain deterministic test fixtures, but the
    # request/SIR snapshot, lifecycle, receipts, audit chain and readback evidence
    # all cross the actual least-privilege PostgreSQL stores.
    protocol_private = Ed25519PrivateKey.from_private_bytes(bytes([29]) * 32)
    protocol_signer = Ed25519ProtocolReceiptSigner(protocol_private, VERIFIER_ID)
    authorization_verifier = Ed25519AuthorizationVerifier(
        protocol_private.public_key(), VERIFIER_ID,
    )
    execution_verifier = Ed25519ExecutionVerifier(
        protocol_private.public_key(), VERIFIER_ID, provider_ref=PROVIDER_REF,
    )
    readback_verifier = Ed25519ReadbackVerifier(
        protocol_private.public_key(), VERIFIER_ID,
        evidence_resolver=EvidenceStoreReadbackResolver(
            app_bundle.runtime.evidence_store,
            expected_tenant_ref=app_context.current,
        ),
    )
    compensation_verifier = Ed25519CompensationVerifier(
        protocol_private.public_key(), VERIFIER_ID, provider_ref=PROVIDER_REF,
    )

    class DurableReadback:
        def readback(self, protocol_request, record, *, now):
            observation_digest, observed_state_hash = populate_readback_evidence_store(
                app_bundle.runtime.evidence_store, protocol_request, now=now,
                id_prefix=(
                    "open-domain-protocol-"
                    + digest({"protocol_id": protocol_request.protocol_id})[:20]
                ),
            )
            contract = record.readback_contracts[0]
            return protocol_signer.sign_readback(
                record,
                readback_contract_ref=contract[0],
                target_structure_ref=contract[1],
                observed_version=contract[2],
                observed_state_hash=observed_state_hash,
                outcome="MATCH",
                observed_at=now.isoformat(),
                receipt_id="readback:" + protocol_request.protocol_id,
                provider_ref=contract[5],
                observation_evidence_snapshot_digest=observation_digest,
            )

    execution_provider = Execution(protocol_signer)
    authorization_provider = Authorization(
        protocol_signer, actor=principal.subject_ref,
    )
    readback_provider = DurableReadback()
    compensation_provider = Compensation(protocol_signer)

    def make_protocol_runtime(tenant_context=app_context.current):
        return create_postgres_protocol_runtime(
            connection_factory=app_factory,
            tenant_context=tenant_context,
            authorization_verifier=authorization_verifier,
            execution_verifier=execution_verifier,
            readback_verifier=readback_verifier,
            compensation_verifier=compensation_verifier,
            validation_provider=Validation(),
            authorization_provider=authorization_provider,
            execution_provider=execution_provider,
            readback_provider=readback_provider,
            compensation_provider=compensation_provider,
            clock=lambda: datetime.now(timezone.utc),
        )

    protocol_runtime = make_protocol_runtime()
    assert protocol_runtime.verify_schema()

    def validation_context_provider(
        result_value, candidate_record, sir, identity_record, *, now,
    ):
        return sir_builder.validation_context_for(sir)

    def protocol_context_provider(
        result_value, candidate_record, sir, identity_record, *,
        backend_artifact, now,
    ):
        context = dict(CTX)
        context.update({
            "rule_resolver": rule_registry,
            "rule_scope_context": {"tenant": tenant},
            "now": now,
            "issued_at": (now - timedelta(seconds=1)).isoformat(),
            "expires_at": (now + timedelta(minutes=30)).isoformat(),
            "evidence_snapshot_digest": sir.evidence_snapshot_digest,
            "output_contract": {"target": sir.target_structure_ref},
            "actor_context": {"actor": principal.subject_ref},
            "nonce": "nonce:open-domain:" + digest({"request": result_value.request_id})[:24],
        })
        return context

    bridge = OpenDomainProtocolHandoffService(
        candidate_store=app_bundle.runtime.candidate_store,
        identity_record_store=app_bundle.runtime.identity_record_store,
        identity_receipt_verifier=receipt_verifier,
        revocation_snapshot_provider=PIdRevocationProvider(),
        revocation_snapshot_verifier=p_id_revocation_verifier,
        evidence_snapshot_verifier=EvidenceSnapshotVerifier(),
        backend_registry=backend_registry,
        validation_context_provider=validation_context_provider,
        protocol_context_provider=protocol_context_provider,
        protocol_runtime=protocol_runtime,
    )
    orchestration = OpenDomainProtocolApplicationService(
        app_bundle, bridge, sir_builder,
    )
    handoff_result = orchestration.execute_and_handoff(
        principal, app_request,
        idempotency_key="request:postgres:authenticated-handoff",
        candidate_id=app_candidate.candidate_id,
    )
    assert handoff_result.open_domain_result.request_id == "request:postgres:authenticated-handoff"
    assert handoff_result.open_domain_result.completed_at == (
        now + timedelta(minutes=5)
    ).isoformat()
    assert handoff_result.open_domain_result.identity_lock_status == "LOCKED_WITHIN_SCOPE"
    assert handoff_result.handoff.lifecycle_state == "VERIFIED_COMMITTED"
    protocol_id = handoff_result.handoff.protocol_id
    from lcse_nextgen.sir_v2 import sir_v2_hash
    with app_context.bind(tenant):
        assert protocol_runtime.verify_protocol_integrity(protocol_id)
        assert protocol_runtime.protocol_store.verify_audit_chain(protocol_id)
        persisted_request, persisted_sir = protocol_runtime.load_pair(protocol_id)
        assert persisted_request.protocol_id == protocol_id
        assert persisted_request.sir_hash == handoff_result.handoff.sir_hash
        assert persisted_request.core_constraints
        assert persisted_request.task_constraints
        assert "constraint:execution" in persisted_request.execution_scope
        assert sir_v2_hash(persisted_sir) == handoff_result.handoff.sir_hash
        assert protocol_runtime.protocol_store.get(protocol_id).state is ProtocolState.VERIFIED_COMMITTED
        assert execution_provider.execute_calls == 1

        # A fresh process composition must recover the committed lifecycle without
        # dispatching the simulated provider a second time.
        restarted_protocol_runtime = make_protocol_runtime()
        resumed = restarted_protocol_runtime.resume(protocol_id)
        assert resumed.state is ProtocolState.VERIFIED_COMMITTED
        assert execution_provider.execute_calls == 1
        assert restarted_protocol_runtime.verify_protocol_integrity(protocol_id)
        assert restarted_protocol_runtime.protocol_store.verify_audit_chain(protocol_id)

    other_tenant_runtime = make_protocol_runtime(lambda: "tenant:other")
    with pytest.raises(KeyError):
        other_tenant_runtime.load_pair(protocol_id)
    assert other_tenant_runtime.protocol_store.get(protocol_id) is None

    with app_context.bind(tenant):
        persisted_candidate = app_bundle.runtime.candidate_store.get(
            app_candidate.candidate_id,
        )
        assert persisted_candidate is not None
        assert app_bundle.verify_tenant_integrity()
    # Extend the same durable scope version with a new, fully evidenced object.
    # This forces a new P_id contract/certificate while preserving the old
    # identity proof as historical evidence for its original frozen scope.
    added_object_ref = "deployment:object-axis-reproof"
    added_values = {
        "predicate:active": False,
        "predicate:no-unapproved-service": True,
        "predicate:unique-service-identity": True,
    }
    added_claim_ids = []
    for predicate_ref, value in sorted(added_values.items()):
        claim_id = "claim:postgres:object-axis-reproof:" + predicate_ref
        claim = ClaimRecord(
            claim_id, added_object_ref, predicate_ref,
            "true" if value else "false", CLAIM.scope_id, CLAIM.semantics_version,
        )
        assert seed_evidence_store.register_claim(claim)
        payload = {
            "claim_id": claim.claim_id, "tenant_ref": tenant,
            "scope_id": claim.scope_id, "subject_ref": claim.subject_ref,
            "predicate_ref": claim.predicate_ref, "object_ref": claim.object_ref,
            "semantics_version": claim.semantics_version,
        }
        evidence_id = "evidence:postgres:object-axis-reproof:" + predicate_ref
        record = EvidenceRecord(
            evidence_id, claim.claim_id, "SUPPORTS",
            "source:postgres:object-axis-reproof:" + predicate_ref,
            "family:postgres:object-axis-reproof:" + predicate_ref,
            claim.scope_id, (now - timedelta(minutes=1)).isoformat(),
            payload, digest(payload), EvidenceVerification.VERIFIED,
            (now + timedelta(hours=1)).isoformat(),
            ("source-doc:postgres:object-axis-reproof:" + predicate_ref,),
        )
        receipt = evidence_verifier.sign(
            record, verified_at=now.isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
        )
        assert seed_evidence_store.append_evidence(record, receipt=receipt, now=now)
        added_claim_ids.append(claim_id)

    object_axis_claim_refs = tuple(sorted(base_scope.claim_refs + tuple(added_claim_ids)))
    object_axis_snapshot = seed_evidence_store.snapshot(now=now)
    object_axis_evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        object_axis_snapshot, claim_ids=object_axis_claim_refs, scope_id=base_scope.scope_id,
    )
    object_axis_scope = replace(
        base_scope,
        related_claim_refs=tuple(sorted(base_scope.related_claim_refs + tuple(added_claim_ids))),
        evidence_domain=object_axis_evidence_domain,
        object_domain=replace(
            base_scope.object_domain,
            snapshot_ref="objects:postgres-deployment:object-axis-reproof",
            entries=tuple(sorted(
                base_scope.object_domain.entries + (
                    ObjectDomainEntry(
                        added_object_ref, "v1", "type:deployment",
                        digest({"deployment": added_object_ref}),
                    ),
                ),
                key=lambda item: item.object_ref,
            )),
            closure_certificate_ref="proof:postgres-deployment:object-axis-reproof",
        ),
    )
    assert object_axis_scope.validate() == ()
    object_axis_delta = ScopeExpansionDelta(
        new_scope=object_axis_scope.to_local_scope(),
        added_object_refs=(added_object_ref,),
        added_evidence_refs=tuple(sorted(
            entry.evidence_ref for entry in object_axis_evidence_domain.entries
            if entry.evidence_ref not in {
                item.evidence_ref for item in base_scope.evidence_domain.entries
            }
        )),
    )
    expanded_object_head = runtime.local_scope_store.expand_scope(
        object_axis_delta, expected_version=1, now=now,
    )
    assert expanded_object_head.scope.scope_digest == object_axis_scope.to_local_scope().scope_digest

    def run_postgres_axis_reproof(axis_scope, suffix):
        nonlocal candidate
        identity_snapshot = seed_evidence_store.snapshot_for_claims(
            axis_scope.claim_refs, axis_scope.scope_id, now=now,
        )
        renewal_request_id = "request:postgres:deployment:" + suffix + ":renewal-pending"
        blocked_request = replace(request(), request_id=renewal_request_id)
        pending_result = runtime.pipeline.run_scoped(
            blocked_request, axis_scope, tenant_ref=tenant, now=now,
        )
        assert pending_result.identity_lock_status == "PENDING_AUTHORITY_APPROVAL"
        assert pending_result.overall_status == "IDENTITY_PENDING_AUTHORITY_APPROVAL"
        assert pending_result.identity_bindings == ()
        approval_request = pending_result.identity_renewal_request
        assert approval_request is not None and approval_request.validate() == ()
        assert approval_request.scope_digest == axis_scope.to_identity_local_scope(
            valid_ref,
        ).scope_digest
        assert approval_request.source_evidence_snapshot_digest == identity_snapshot.snapshot_digest
        pending_journal = runtime.run_store.get(renewal_request_id)
        assert pending_journal is not None and pending_journal.state == "IDENTITY_RENEWAL_PENDING"
        recovered_pending = runtime.pipeline.run_scoped(
            blocked_request, axis_scope, tenant_ref=tenant,
            now=now + timedelta(minutes=1),
        )
        assert recovered_pending == pending_result

        contract_terms = PSIdentityTargetContractTerms(
            target_extension=contract.target_extension,
            candidate_language_ref=contract.candidate_language_ref,
            candidate_language_version=contract.candidate_language_version,
            candidate_generator_ref=contract.candidate_generator_ref,
            candidate_generator_version=contract.candidate_generator_version,
            schema=contract.schema,
            constants=contract.constants,
            candidate_language_complete=contract.candidate_language_complete,
        )
        approval_private = Ed25519PrivateKey.generate()
        approval_verifier_id = "ed25519:postgres-p-id-approval:" + suffix
        approval_issuer_ref = "issuer:postgres-p-id-approval:" + suffix
        approval_signer = PSIdentityTargetContractApprovalSigner(
            approval_private, approval_verifier_id, issuer_ref=approval_issuer_ref,
        )
        approval_verifier = Ed25519PSIdentityTargetContractApprovalVerifier(
            approval_private.public_key(), approval_verifier_id,
            issuer_ref=approval_issuer_ref,
        )
        identity_local_scope = axis_scope.to_identity_local_scope(valid_ref)
        approval_body = {
            "tenant_ref": tenant,
            "scope_id": axis_scope.scope_id,
            "target_structure_ref": valid_ref,
            "request_ref": approval_request.request_ref,
            "scope_digest": identity_local_scope.scope_digest,
            "object_domain_digest": axis_scope.object_domain.snapshot_digest,
            "semantic_version": axis_scope.semantic_domain.semantic_version,
            "precision_ref": axis_scope.semantic_domain.precision_ref,
            "logic_layer_ref": axis_scope.logic_layer_ref,
            "limiting_standard_ref": axis_scope.limiting_standard_ref,
            "application_range_ref": axis_scope.application_range_ref,
            "time_window_ref": axis_scope.time_window_ref,
            "rank_ref": axis_scope.rank_ref,
            "source_evidence_snapshot_digest": identity_snapshot.snapshot_digest,
            "scope_evidence_snapshot_digest": axis_scope.evidence_domain.snapshot_digest,
            "rule_snapshot_ref": axis_scope.rule_snapshot_ref,
            "rule_version": axis_scope.rule_version,
            "rule_snapshot_digest": dict(axis_scope.parameter_digests)["rule_snapshot"],
            "terms_digest": digest(contract_terms.body()),
            "approver_ref": "approver:postgres-p-id-governance:" + suffix,
            "issued_at": (now + timedelta(minutes=1)).isoformat(),
            "expires_at": (now + timedelta(hours=1)).isoformat(),
        }
        approval = approval_signer.sign(approval_body)
        renewal_issuer = PSIdentityTargetContractApprovalRenewalServiceV1(
            contract_store=identity_contract_store,
            contract_signer=contract_signer,
            contract_verifier=contract_verifier,
            approval_verifier=approval_verifier,
        )
        fresh_contract = renewal_issuer.issue(
            axis_scope, identity_snapshot, target_structure_ref=valid_ref,
            terms=contract_terms, approval_request=approval_request,
            approval=approval, now=now + timedelta(minutes=2),
        )
        assert fresh_contract.scope_digest == approval_request.scope_digest
        assert identity_contract_store.get(
            tenant, axis_scope.scope_id, valid_ref, approval_request.scope_digest,
        ) == fresh_contract
        assert identity_contract_store.verify_integrity()

        candidate = SemanticCandidate(
            "candidate:postgres:deployment:" + suffix, "RELATION",
            {"predicate": CLAIM.predicate_ref, "value": "true"},
            (), "generator:postgres:deployment", "1.0", axis_scope.scope_id,
        )
        axis_result = runtime.pipeline.run_scoped(
            blocked_request, axis_scope, tenant_ref=tenant,
            now=now + timedelta(minutes=3),
        )
        assert axis_result.completed_at == (now + timedelta(minutes=3)).isoformat()
        assert axis_result.identity_lock_status == "LOCKED_WITHIN_SCOPE", (
            axis_result.identity_issues,
            axis_result.identity_ps_status,
            axis_result.identity_checker_status,
        )
        assert axis_result.identity_bindings[0].scope_digest == approval_request.scope_digest
        assert axis_result.identity_bindings[0].identity_contract_ref == fresh_contract.contract_ref
        assert axis_result.candidates[0].admissible
        assert identity_record_store.get(axis_result.identity_bindings[0].receipt_ref) is not None
        journal = runtime.run_store.get(renewal_request_id)
        assert journal is not None and journal.state == "COMPLETED"
        recovered_axis = runtime.pipeline.run_scoped(
            blocked_request, axis_scope, tenant_ref=tenant,
            now=now + timedelta(minutes=4),
        )
        assert recovered_axis.identity_bindings == axis_result.identity_bindings
        assert recovered_axis.identity_lock_status == axis_result.identity_lock_status
        assert recovered_axis.identity_renewal_request == approval_request
        return axis_result

    object_axis_result = run_postgres_axis_reproof(
        object_axis_scope, "object-axis-reproof",
    )
    assert object_axis_result.identity_bindings[0].scope_digest != binding.scope_digest

    # A second immutable version changes only the semantic domain. The local
    # scope store advances through its CAS expansion API before the new request.
    semantic_axis_scope = replace(
        object_axis_scope,
        semantic_domain=replace(
            object_axis_scope.semantic_domain,
            snapshot_ref="semantics:postgres-deployment:semantic-axis-reproof",
            bindings=tuple(sorted(
                object_axis_scope.semantic_domain.bindings + (
                    SemanticBinding(
                        "predicate:deployment-semantic-extension", "PREDICATE", "v1",
                        digest({"predicate": "predicate:deployment-semantic-extension"}),
                    ),
                ),
                key=lambda item: item.semantic_ref,
            )),
        ),
    )
    assert semantic_axis_scope.validate() == ()
    semantic_axis_delta = ScopeExpansionDelta(
        new_scope=semantic_axis_scope.to_local_scope(),
        semantic_version_changed=False,
    )
    expanded_semantic_head = runtime.local_scope_store.expand_scope(
        semantic_axis_delta, expected_version=2, now=now,
    )
    assert expanded_semantic_head.scope.scope_digest == semantic_axis_scope.to_local_scope().scope_digest
    semantic_axis_result = run_postgres_axis_reproof(
        semantic_axis_scope, "semantic-axis-reproof",
    )
    assert semantic_axis_result.identity_bindings[0].scope_digest != (
        object_axis_result.identity_bindings[0].scope_digest
    )

    # The third independent expansion changes only the evidence projection:
    # same object universe and semantic bindings, with one additional verified
    # evidence record for an already-declared claim.
    evidence_axis_evidence_id = "evidence:postgres:evidence-axis-reproof"
    evidence_axis_claim = next(
        item for item in claims if item.claim_id == CLAIM.claim_id
    )
    evidence_axis_payload = {
        "claim_id": evidence_axis_claim.claim_id,
        "tenant_ref": tenant,
        "scope_id": evidence_axis_claim.scope_id,
        "subject_ref": evidence_axis_claim.subject_ref,
        "predicate_ref": evidence_axis_claim.predicate_ref,
        "object_ref": evidence_axis_claim.object_ref,
        "semantics_version": evidence_axis_claim.semantics_version,
    }
    evidence_axis_record = EvidenceRecord(
        evidence_axis_evidence_id,
        evidence_axis_claim.claim_id,
        "SUPPORTS",
        "source:postgres:evidence-axis-reproof",
        "family:postgres:evidence-axis-reproof",
        evidence_axis_claim.scope_id,
        (now - timedelta(minutes=1)).isoformat(),
        evidence_axis_payload,
        digest(evidence_axis_payload),
        EvidenceVerification.VERIFIED,
        (now + timedelta(hours=1)).isoformat(),
        ("source-doc:postgres:evidence-axis-reproof",),
    )
    evidence_axis_receipt = evidence_verifier.sign(
        evidence_axis_record,
        verified_at=now.isoformat(),
        expires_at=(now + timedelta(hours=1)).isoformat(),
    )
    assert seed_evidence_store.append_evidence(
        evidence_axis_record, receipt=evidence_axis_receipt, now=now,
    )
    evidence_axis_snapshot = seed_evidence_store.snapshot(now=now)
    evidence_axis_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        evidence_axis_snapshot,
        claim_ids=semantic_axis_scope.claim_refs,
        scope_id=semantic_axis_scope.scope_id,
    )
    evidence_axis_scope = replace(
        semantic_axis_scope, evidence_domain=evidence_axis_domain,
    )
    assert evidence_axis_scope.validate() == ()
    assert (
        evidence_axis_scope.object_domain.snapshot_digest
        == semantic_axis_scope.object_domain.snapshot_digest
    )
    assert (
        evidence_axis_scope.semantic_domain.snapshot_digest
        == semantic_axis_scope.semantic_domain.snapshot_digest
    )
    assert (
        evidence_axis_scope.evidence_domain.snapshot_digest
        != semantic_axis_scope.evidence_domain.snapshot_digest
    )
    evidence_axis_delta = ScopeExpansionDelta(
        new_scope=evidence_axis_scope.to_local_scope(),
        added_evidence_refs=(evidence_axis_evidence_id,),
    )
    expanded_evidence_head = runtime.local_scope_store.expand_scope(
        evidence_axis_delta, expected_version=3, now=now,
    )
    assert (
        expanded_evidence_head.scope.scope_digest
        == evidence_axis_scope.to_local_scope().scope_digest
    )
    evidence_axis_result = run_postgres_axis_reproof(
        evidence_axis_scope, "evidence-axis-reproof",
    )
    assert evidence_axis_result.identity_bindings[0].scope_digest != (
        semantic_axis_result.identity_bindings[0].scope_digest
    )

    renewed_app_request = replace(
        request(),
        request_id="request:postgres:authenticated-handoff:renewed-scope-handoff",
        scope_snapshot_ref="open-domain-scope-sha256:" + evidence_axis_scope.scope_digest,
    )
    # The first protocol's readback evidence is now present in the full tenant
    # evidence-store snapshot but is not part of this scope's evidence-domain
    # projection. The SIR builder must bind both digests without leaking those
    # readback records into the scope-local EvidenceGraph.
    app_request = renewed_app_request
    renewed_candidate_id = "candidate:postgres:authenticated-handoff:renewed"
    with app_context.bind(tenant):
        renewed_handoff = orchestration.execute_and_handoff(
            principal, renewed_app_request,
            idempotency_key=renewed_app_request.request_id,
            candidate_id=renewed_candidate_id,
        )
    assert renewed_handoff.open_domain_result.overall_status == "COMPLETED"
    assert renewed_handoff.open_domain_result.identity_lock_status == "LOCKED_WITHIN_SCOPE"
    renewed_binding = renewed_handoff.open_domain_result.identity_bindings[0]
    assert renewed_binding.scope_digest == evidence_axis_result.identity_bindings[0].scope_digest
    assert renewed_binding.identity_contract_ref == evidence_axis_result.identity_bindings[0].identity_contract_ref
    assert renewed_handoff.handoff.lifecycle_state == "VERIFIED_COMMITTED"
    renewed_protocol_id = renewed_handoff.handoff.protocol_id
    assert renewed_protocol_id != protocol_id

    with app_context.bind(tenant):
        assert protocol_runtime.verify_protocol_integrity(renewed_protocol_id)
        assert protocol_runtime.protocol_store.verify_audit_chain(renewed_protocol_id)
        renewed_request_record, renewed_sir = protocol_runtime.load_pair(renewed_protocol_id)
        assert renewed_request_record.protocol_id == renewed_protocol_id
        assert renewed_request_record.sir_hash == renewed_handoff.handoff.sir_hash
        assert sir_v2_hash(renewed_sir) == renewed_handoff.handoff.sir_hash
        assert protocol_runtime.protocol_store.get(renewed_protocol_id).state is ProtocolState.VERIFIED_COMMITTED
        assert execution_provider.execute_calls == 2
        renewed_resume = restarted_protocol_runtime.resume(renewed_protocol_id)
        assert renewed_resume.state is ProtocolState.VERIFIED_COMMITTED
        assert execution_provider.execute_calls == 2
        assert restarted_protocol_runtime.verify_protocol_integrity(renewed_protocol_id)
        assert restarted_protocol_runtime.protocol_store.verify_audit_chain(renewed_protocol_id)

    with pytest.raises(KeyError):
        other_tenant_runtime.load_pair(renewed_protocol_id)
    assert other_tenant_runtime.protocol_store.get(renewed_protocol_id) is None



def test_postgres_ecological_v6_source_dag_root_readback_end_to_end(
    tmp_path, migrated_postgres_runtime,
):
    from test_ecological_local_proof_attestation import (
        _run_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding,
    )

    app_factory, _, _ = migrated_postgres_runtime

    def run_postgres_closure(context):
        from lcse_nextgen.eag_ps import digest
        from lcse_nextgen.ecological_proof_reference_provider import (
            EcologicalProofReferenceAttestationProvider,
        )
        from lcse_nextgen.ecological_relation_admission import EcologicalRelationAdmissionGate
        from lcse_nextgen.ecological_relation_admission_coordinator import (
            EcologicalRelationAdmissionCoordinator,
        )
        from lcse_nextgen.ecological_relation_replay_service import (
            EcologicalRelationProofReplayService,
        )
        from lcse_nextgen.locality import ScopeExpansionDelta
        from lcse_nextgen.ps_identity import (
            PSIdentityReductionService, SnapshotPSReductionProjector,
        )
        from lcse_nextgen.ps_identity_sources import EvidenceBackedPSReductionSourceResolver
        from lcse_nextgen.postgres_locality_store import PostgresLocalScopeStore
        from lcse_nextgen.postgres_ps_identity_contract_store import (
            PostgresPSIdentityTargetContractStore,
        )
        from lcse_nextgen.postgres_ps_identity_store import PostgresPSIdentityRecordStore
        from lcse_nextgen.postgres_proof_revalidation_runtime import (
            create_postgres_proof_revalidation_runtime,
        )

        tenant = context["scope"].tenant_ref
        tenant_context = lambda: tenant
        now = context["NOW"]
        # The PostgreSQL worker uses a monotonic test clock that advances a
        # few milliseconds while issuing source-task receipts. Verify those
        # receipts at a later instant, not at the pre-execution fixture time.
        context["profile"].now = lambda: now + timedelta(seconds=10)

        identity_contract_store = PostgresPSIdentityTargetContractStore(
            app_factory, tenant_context=tenant_context, verify_on_startup=False,
        )
        identity_record_store = PostgresPSIdentityRecordStore(
            app_factory, tenant_context=tenant_context, verify_on_startup=False,
        )
        for contract in context["contracts"].values():
            identity_contract_store.put(contract, now=now)
        # The baseline P_id receipt is a first-class source in the relation
        # artifact, not merely a historical identity record. Persist its exact
        # immutable contract alongside the participant contracts.
        identity_contract_store.put(context["baseline_contract"], now=now)
        for record in (*context["participant_records"].values(), context["baseline_record"]):
            identity_record_store.put(record, now=now)

        source_resolver = context["source_resolver"]
        identity_source_resolver = EvidenceBackedPSReductionSourceResolver(
            contract_store=identity_contract_store,
            contract_verifier=source_resolver.contract_verifier,
            evidence_verifier=source_resolver.evidence_verifier,
            revocation_verifier=source_resolver.revocation_verifier,
        )
        identity_reducer = PSIdentityReductionService(
            projector=SnapshotPSReductionProjector(identity_source_resolver),
            signer=context["identity_service"].signer,
            receipt_verifier=context["receipt_verifier"],
            record_store=identity_record_store,
            checker_version=context["identity_service"].checker_version,
        )

        from types import SimpleNamespace
        independent_checker = SimpleNamespace(
            checker_ref=context["source_checker_ref"],
            checker_version=context["source_checker_version"],
            check=lambda *args, **kwargs: context["worker"].check_with_certificate(
                *args, **kwargs,
            ),
            check_with_bundle=context["worker"].check_with_bundle,
            check_with_certificate=context["worker"].check_with_certificate,
        )
        runtime_clock_state = {"ticks": 0}

        def runtime_clock():
            # The durable worker renews its lease before an external checker call.
            # A deterministic advancing clock preserves that strict heartbeat rule.
            runtime_clock_state["ticks"] += 1
            return now + timedelta(milliseconds=runtime_clock_state["ticks"])

        proof_runtime = create_postgres_proof_revalidation_runtime(
            app_factory,
            tenant_context=tenant_context,
            evidence_verifier=source_resolver.evidence_verifier,
            evidence_revocation_verifier=source_resolver.revocation_verifier,
            rule_authority_verifier=context["rule_authority"],
            target_contract_verifier=context["local_authority"],
            receipt_signer=context["source_signer"],
            receipt_verifier=context["source_verifier"],
            checker_ref=context["source_checker_ref"],
            checker_version=context["source_checker_version"],
            worker_id="worker:postgres-two-pid-v6",
            checker_profile="finite-rule/2",
            independent_checker=independent_checker,
            trust_profile_ref="checker-trust-profile:two-pid-v6-e2e",
            clock=runtime_clock,
            lease_seconds=180,
            receipt_ttl_seconds=300,
        )

        debug_executor_errors = []
        original_executor_execute = proof_runtime.worker.executor.execute

        def capture_executor_error(*args, **kwargs):
            try:
                return original_executor_execute(*args, **kwargs)
            except Exception as exc:
                debug_executor_errors.append(
                    type(exc).__name__ + ": " + repr(exc)
                )
                raise

        proof_runtime.worker.executor.execute = capture_executor_error

        evidence_snapshot = context["bundle_evidence_snapshot"]
        for claim in evidence_snapshot.claims:
            proof_runtime.evidence_store.register_claim(claim)
        receipts_by_evidence = {
            item.evidence_id: item for item in evidence_snapshot.verification_receipts
        }
        for record in evidence_snapshot.records:
            proof_runtime.evidence_store.append_evidence(
                record,
                receipt=receipts_by_evidence.get(record.evidence_id),
                now=now,
            )
        for receipt in evidence_snapshot.revocation_receipts:
            proof_runtime.evidence_store.revoke_evidence(receipt.evidence_id, receipt=receipt)
        persisted_evidence = proof_runtime.evidence_store.snapshot_for_claims(
            context["scope"].claim_refs, context["scope"].scope_id, now=now,
        )
        assert persisted_evidence.snapshot_digest == evidence_snapshot.snapshot_digest

        for rule_ref, rule in zip(context["rule_refs"], context["rules"]):
            expression = context["published_expression_by_rule"].get(
                rule_ref,
                context["source_root_expressions"].get(
                    rule_ref, context["replay_expression"],
                ),
            )
            proof_runtime.rule_expression_store.register(
                rule.formal_expression_ref, expression,
            )
        for rule, receipt in zip(context["rules"], context["rule_receipts"]):
            proof_runtime.rule_store.register(rule, receipt, now=now)
        persisted_rule_snapshot = proof_runtime.rule_store.snapshot()
        assert persisted_rule_snapshot.tenant_ref == context["scope"].tenant_ref
        assert tuple(item.rule_id for item in persisted_rule_snapshot.rules) == tuple(
            item.rule_id for item in context["rules"]
        )
        assert tuple(asdict(item) for item in persisted_rule_snapshot.publication_receipts) == tuple(
            asdict(item) for item in context["rule_receipts"]
        )
        assert persisted_rule_snapshot.snapshot_digest == context["rule_snapshot_digest"]

        for source in (context["source_a"], context["source_b"], context["source_c"]):
            proof_runtime.target_contract_store.put(source["contract"], now=now)
        proof_runtime.target_contract_store.put(context["target_contract"], now=now)
        proof_runtime.ecological_relation_artifact_store.put(
            context["p_id_artifact"], now=now,
        )
        for certificate in (
            context["source_a"]["certificate"],
            context["source_b"]["certificate"],
            context["source_c"]["certificate"],
            context["relation_certificate"],
        ):
            proof_runtime.certificate_store.put(certificate, now=now)

        run_store = proof_runtime.open_domain_run_store
        scope_snapshots = (
            ("base", context["scope"]),
            ("source-c", context["source_c"]["scope_snapshot"]),
            ("source-b", context["source_b"]["scope_snapshot"]),
            ("source-a", context["source_a"]["scope_snapshot"]),
            ("relation", context["relation_scope"]),
        )
        for name, snapshot in scope_snapshots:
            run_id = "run:postgres-v6-scope:" + name
            run_store.begin_with_scope_snapshot(
                run_id,
                snapshot.scope_id,
                digest({"run_id": run_id, "scope_digest": snapshot.scope_digest}),
                input_scope_snapshot=snapshot,
                now=now,
            )

        local_scope_store = PostgresLocalScopeStore(
            app_factory, tenant_context=tenant_context,
        )
        current = local_scope_store.create_scope(
            context["scope"].to_local_scope(), now=now,
        )
        local_scope_store.record_proof(context["root_proof"], now=now)
        for source in (
            context["source_c"], context["source_b"], context["source_a"],
        ):
            proof = source["proof"]
            current = local_scope_store.get_scope(context["scope"].scope_id)
            if current.scope.scope_digest != proof.scope.scope_digest:
                current = local_scope_store.expand_scope(
                    ScopeExpansionDelta(proof.scope),
                    expected_version=current.version,
                    now=now,
                )
            local_scope_store.record_proof(proof, now=now)
        current = local_scope_store.get_scope(context["scope"].scope_id)
        relation_local_scope = context["relation_scope"].to_local_scope()
        if current.scope.scope_digest != relation_local_scope.scope_digest:
            current = local_scope_store.expand_scope(
                ScopeExpansionDelta(relation_local_scope),
                expected_version=current.version,
                now=now,
            )
        assert current.scope.scope_digest == relation_local_scope.scope_digest

        def resolve_baseline_scope(participant_ref, source_scope_digest, contract):
            candidate = context["scope"]
            if candidate.to_identity_local_scope(participant_ref).scope_digest != source_scope_digest:
                return None
            return candidate

        def resolve_baseline_evidence(snapshot_digest, tenant_ref):
            if (
                tenant_ref != tenant
                or snapshot_digest != evidence_snapshot.snapshot_digest
            ):
                return None
            return evidence_snapshot

        provider = EcologicalProofReferenceAttestationProvider.from_stores(
            artifact_store=proof_runtime.ecological_relation_artifact_store,
            target_contract_store=proof_runtime.target_contract_store,
            identity_contract_store=identity_contract_store,
            identity_record_store=identity_record_store,
            identity_revocation_snapshot_resolver=lambda contract, record: (
                context["active_revocation_snapshot"]
            ),
            baseline_scope_snapshot_resolver=resolve_baseline_scope,
            baseline_evidence_snapshot_resolver=resolve_baseline_evidence,
            revalidation_store=proof_runtime.revalidation_store,
            certificate_store=proof_runtime.certificate_store,
            scope_snapshot_store=run_store,
            bundle_store=proof_runtime.input_bundle_store,
            clock=lambda: now,
        )
        proof_runtime.input_bundle_builder.ecological_attestation_provider = provider

        replay_capture = {}
        decision_capture = {}

        from lcse_nextgen.postgres_open_domain_runtime import (
            create_postgres_open_domain_runtime,
        )
        from lcse_nextgen.open_domain import OpenDomainRequest
        from lcse_nextgen.open_domain_application import (
            AuthenticatedPrincipal, OpenDomainApplicationService, TenantContextProvider,
        )
        from lcse_nextgen.open_domain_protocol_application import (
            OpenDomainProtocolApplicationService,
        )
        from lcse_nextgen import (
            CheckStatus, HMACCandidateFormalVerifier, SemanticCandidate,
        )

        def build_ecological_coordinator(dependencies):
            replay_service = EcologicalRelationProofReplayService(
                dependencies.proof_revalidation_store,
                dependencies.proof_revalidation_runtime.worker,
                dependencies.local_scope_store,
            )
            original_replay = replay_service.replay

            def capture_replay(*args, **kwargs):
                replay_result = original_replay(*args, **kwargs)
                replay_capture["result"] = replay_result
                replay_capture["plan"] = dependencies.proof_revalidation_store.get_plan(
                    replay_result.plan_id,
                )
                return replay_result

            replay_service.replay = capture_replay
            admission_gate = EcologicalRelationAdmissionGate(
                target_contract_store=dependencies.proof_target_contract_store,
                target_contract_verifier=(
                    dependencies.proof_revalidation_runtime
                    .semantic_checker.target_contract_verifier
                ),
                artifact_store=dependencies.ecological_relation_artifact_store,
                certificate_store=dependencies.proof_certificate_store,
                revalidation_store=dependencies.proof_revalidation_store,
                receipt_verifier=dependencies.proof_revalidation_runtime.receipt_verifier,
                local_scope_store=dependencies.local_scope_store,
                evidence_store=dependencies.evidence_store,
                rule_store=dependencies.proof_revalidation_runtime.rule_store,
                identity_record_store=dependencies.identity_record_store,
                identity_receipt_verifier=dependencies.identity_reducer.receipt_verifier,
                identity_contract_store=dependencies.identity_contract_store,
                identity_contract_verifier=(
                    dependencies.identity_reducer.projector.resolver.contract_verifier
                ),
                proof_reference_trust_profile=context["profile"],
            )
            return EcologicalRelationAdmissionCoordinator(
                replay_service, admission_gate,
                proof_replay_bundle_store=dependencies.proof_replay_bundle_store,
            )

        formal_verifier = HMACCandidateFormalVerifier(
            b"postgres-relation-gate-formal-key-at-least-32-bytes",
            "formal-verifier:postgres-relation-gate",
        )
        app_claim = context["claim"]
        semantic_predicate_refs = tuple(sorted(
            binding.semantic_ref
            for binding in context["relation_scope"].semantic_domain.bindings
            if binding.kind == "PREDICATE"
        ))
        assert semantic_predicate_refs
        candidate_predicate_ref = semantic_predicate_refs[0]
        candidate_evidence_refs = tuple(sorted(
            record.evidence_id
            for record in evidence_snapshot.records
            if record.claim_id == app_claim.claim_id
        ))

        class RelationCandidateGenerator:
            def generate(self, request):
                return (SemanticCandidate(
                    "candidate:postgres:relation-gate",
                    "RELATION",
                    {
                        "claim_id": request.claim.claim_id,
                        "subject_ref": request.claim.subject_ref,
                        "predicate": candidate_predicate_ref,
                        "predicate_ref": candidate_predicate_ref,
                        "object_ref": request.claim.object_ref,
                    },
                    candidate_evidence_refs,
                    "generator:postgres:relation-gate",
                    "1.0",
                    request.scope_id,
                ),)

        class ExistingEvidenceProvider:
            def collect(self, candidate, claim, *, now):
                # The signed evidence snapshot is already durable in the shared
                # PostgreSQL EvidenceStore; this provider adds no duplicate facts.
                return ()

        class CandidateFormalChecker:
            def assess(self, candidate, *, scope_id, now):
                return formal_verifier.sign(
                    candidate,
                    scope_id=scope_id,
                    status=CheckStatus.PASS,
                    checked_at=now.isoformat(),
                    expires_at=(now + timedelta(minutes=5)).isoformat(),
                )

        postgres_open_domain = create_postgres_open_domain_runtime(
            generator=RelationCandidateGenerator(),
            evidence_provider=ExistingEvidenceProvider(),
            formal_checker=CandidateFormalChecker(),
            tenant_context=tenant_context,
            evidence_verifier=source_resolver.evidence_verifier,
            formal_verifier=formal_verifier,
            connection_factory=app_factory,
            identity_reducer=identity_reducer,
            proof_revalidation_runtime=proof_runtime,
            ecological_relation_admission_coordinator_factory=build_ecological_coordinator,
        )
        coordinator = postgres_open_domain.ecological_relation_admission_coordinator
        original_evaluate = coordinator.evaluate

        def capture_evaluate(*args, **kwargs):
            selected = original_evaluate(*args, **kwargs)
            decision_capture["decision"] = selected
            return selected

        coordinator.evaluate = capture_evaluate

        class PrincipalVerifier:
            def verify(self, principal, *, now):
                return True

        class ClaimAuthorizer:
            def authorize(self, principal, **kwargs):
                return True

        class RateLimiter:
            def allow(self, **kwargs):
                return True

        class ScopeResolver:
            def resolve(self, principal, request, *, now):
                return context["relation_scope"]
            def verify(self, snapshot, principal, *, now):
                return snapshot == context["relation_scope"]

        tenant_context = TenantContextProvider()
        application = OpenDomainApplicationService(
            postgres_open_domain.pipeline, tenant_context,
            PrincipalVerifier(), ClaimAuthorizer(), RateLimiter(),
            scope_resolver=ScopeResolver(), clock=lambda: now,
        )

        class NeverSIRBuilder:
            def __init__(self):
                self.calls = []
            def build(self, *args):
                self.calls.append("build")
                raise AssertionError("INCONCLUSIVE relation must not build SIR")
            def verify(self, *args):
                self.calls.append("verify")
                raise AssertionError("INCONCLUSIVE relation must not verify SIR")

        class NeverHandoff:
            def __init__(self):
                self.calls = []
            def handoff(self, *args, **kwargs):
                self.calls.append("handoff")
                raise AssertionError("INCONCLUSIVE relation must not hand off")

        sir_builder = NeverSIRBuilder()
        handoff_service = NeverHandoff()
        orchestration = OpenDomainProtocolApplicationService(
            application, handoff_service, sir_builder, clock=lambda: now,
        )
        app_claim = context["claim"]
        app_request = OpenDomainRequest(
            "untrusted-body-request-id",
            app_claim,
            context["relation_scope"].scope_id,
            "Evaluate the relation-bearing source closure",
            1,
            "open-domain-scope-sha256:" + context["relation_scope"].scope_digest,
        )
        app_principal = AuthenticatedPrincipal(
            "subject:postgres-relation-gate",
            tenant,
            "issuer:postgres-relation-gate",
            "token:postgres-relation-gate",
            "test-credential",
            ("capability:open-domain:execute",),
            (now - timedelta(minutes=1)).isoformat(),
            (now + timedelta(minutes=10)).isoformat(),
        )
        app_idempotency_key = "request:postgres:relation-gate-handoff"
        with pytest.raises(
            ValueError, match="OPEN_DOMAIN_PROTOCOL_RELATION_GATE_NOT_SATISFIED",
        ):
            orchestration.execute_and_handoff(
                app_principal, app_request,
                idempotency_key=app_idempotency_key,
                candidate_id="candidate:must-not-exist",
            )
        decision = decision_capture["decision"]
        assert sir_builder.calls == []
        assert handoff_service.calls == []
        captured_replay = replay_capture.get("result")
        captured_plan = replay_capture.get("plan")
        assert captured_replay is not None and captured_plan is not None, (
            decision.status, decision.issues, coordinator.last_failure_detail,
        )
        statuses_by_task = dict(captured_replay.task_statuses)
        statuses_by_proof = {
            task.proof_ref: statuses_by_task.get(task.task_id, "MISSING")
            for task in captured_plan.tasks
        }
        assert {
            context["source_a"]["proof"].proof_ref: "PASS",
            context["source_b"]["proof"].proof_ref: "PASS",
            context["source_c"]["proof"].proof_ref: "PASS",
        }.items() <= statuses_by_proof.items(), (
            statuses_by_proof, captured_replay.issues, debug_executor_errors,
        )
        assert statuses_by_proof[context["root_proof"].proof_ref] in {
            "PASS", "INCONCLUSIVE",
        }, (statuses_by_proof, captured_replay.issues, debug_executor_errors)
        assert decision.status == "INCONCLUSIVE", decision
        assert replay_capture["result"].plan_id == decision.replay_plan_id
        replay_plan = replay_capture["plan"]
        assert replay_plan is not None
        tasks_by_proof_ref = {item.proof_ref: item for item in replay_plan.tasks}
        root_task_record = proof_runtime.revalidation_store.get_task_record(
            tasks_by_proof_ref[context["root_proof"].proof_ref].task_id,
        )
        assert root_task_record is not None
        root_receipt = proof_runtime.revalidation_store.get_receipt(
            root_task_record.receipt_digest,
        )
        assert root_receipt is not None
        assert root_receipt.status.value == "INCONCLUSIVE"
        root_bundle = proof_runtime.input_bundle_store.get_by_digest(
            root_receipt.input_bundle_digest,
        )
        assert root_bundle is not None
        assert root_bundle.bundle_digest == root_receipt.input_bundle_digest
        assert root_bundle.proof.proof_ref == context["root_proof"].proof_ref
        assert root_bundle.new_scope_snapshot.scope_digest == context["relation_scope"].scope_digest
        attestation_issues = {
            item.binding.proof_ref: item.validate()
            for item in root_bundle.ecological_proof_reference_attestations
        }
        assert all(not issues for issues in attestation_issues.values()), attestation_issues
        source_verification = {}
        for item in root_bundle.ecological_proof_reference_attestations:
            key = (
                item.binding.source_kind,
                item.parent_proof_ref,
                item.binding.proof_ref,
            )
            if item.binding.source_kind == "P_ID_RECEIPT":
                source_verification[key] = context["profile"]._verify_p_id_attestation(
                    root_bundle, item, context["profile"].now(),
                )
            else:
                source_verification[key] = context["profile"]._verify_local_proof_attestation(
                    root_bundle, item, context["profile"].now(),
                )
                if source_verification[key] is not True:
                    source_verification[key] = (
                        source_verification[key],
                        context["profile"].last_local_proof_attestation_failure,
                    )
        source_verification_failures = {
            key: value for key, value in source_verification.items()
            if value is not True and not (
                isinstance(value, tuple) and value[0] is True
            )
        }
        assert not source_verification_failures, source_verification_failures
        assert context["profile"].verify_ecological_artifacts(root_bundle) is True
        # R01 is now formally registered. This fixture deliberately omits
        # the environment-parameter binding, so the semantic judgment must
        # remain INCONCLUSIVE and block SIR despite a valid source DAG closure.
        assert (
            "ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_PROVEN" in decision.issues
        ), decision
        root_local_attestations = tuple(
            item for item in root_bundle.ecological_proof_reference_attestations
            if item.binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
        )
        assert {
            item.binding.proof_ref for item in root_local_attestations
        } == {
            context["source_a"]["proof"].proof_ref,
            context["source_b"]["proof"].proof_ref,
            context["source_c"]["proof"].proof_ref,
        }

        for source in (context["source_c"], context["source_b"], context["source_a"]):
            task_record = proof_runtime.revalidation_store.get_task_record(
                tasks_by_proof_ref[source["proof"].proof_ref].task_id,
            )
            assert task_record is not None and task_record.status == "PASS"
            receipt = proof_runtime.revalidation_store.get_receipt(task_record.receipt_digest)
            assert receipt is not None and receipt.status.value == "PASS"
            source_bundle = proof_runtime.input_bundle_store.get_by_digest(
                receipt.input_bundle_digest,
            )
            assert source_bundle is not None
            assert source_bundle.bundle_digest == receipt.input_bundle_digest

        assert proof_runtime.input_bundle_store.verify_integrity() is True
        assert proof_runtime.revalidation_store.verify_integrity(
            proof_runtime.receipt_verifier,
        ) is True
        assert run_store.get_scope_snapshot_by_ref(
            context["relation_scope"].to_local_scope().open_domain_scope_snapshot_ref,
        ) == context["relation_scope"]
        assert local_scope_store.verify_integrity() is True
        assert identity_contract_store.verify_integrity() is True
        assert identity_record_store.verify_integrity() is True

    _run_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding(
        tmp_path,
        integration_callback=run_postgres_closure,
        include_claim_predicate_binding=True,
    )

def test_postgres_r01_schema8_artifact_roundtrip_uses_full_v6_root(
    tmp_path, monkeypatch, migrated_postgres_runtime,
):
    """Persist the exact schema/8 artifact used by the full-root V6 replay."""
    from datetime import datetime, timezone

    from lcse_nextgen.postgres_ecological_relation_proof_artifact_store import (
        PostgresEcologicalRelationProofArtifactStore,
    )
    from test_ecological_local_proof_attestation import (
        _run_v6_worker_replays_element_counterfactual_denial_from_bound_frame,
    )

    app_factory, _, _ = migrated_postgres_runtime
    persisted = {}
    original_hydrator = PostgresEcologicalRelationProofArtifactStore._artifact_from_payload

    def persist_schema8_payload(payload):
        artifact = original_hydrator(payload)
        if artifact.schema_version != "lcse-ecological-relation-proof/8":
            return artifact
        artifact_digest = artifact.content_digest
        if artifact_digest not in persisted:
            persisted[artifact_digest] = "persisting"
            store = PostgresEcologicalRelationProofArtifactStore(
                app_factory,
                tenant_context=lambda: artifact.tenant_ref,
                verify_on_startup=False,
            )
            inserted = store.put(artifact, now=datetime.now(timezone.utc))
            readback = store.get_by_digest(artifact_digest)
            assert readback is not None
            assert readback.content_digest == artifact.content_digest
            assert readback.artifact_ref == artifact.artifact_ref
            assert readback.certificate_digest == artifact.certificate_digest
            assert readback.body() == artifact.body()
            assert store.verify_integrity() is True
            persisted[artifact_digest] = {
                "inserted": inserted,
                "content_digest": readback.content_digest,
                "certificate_digest": readback.certificate_digest,
                "artifact_ref": readback.artifact_ref,
            }
        return artifact

    monkeypatch.setattr(
        PostgresEcologicalRelationProofArtifactStore,
        "_artifact_from_payload",
        staticmethod(persist_schema8_payload),
    )
    fixture_dir = tmp_path / "r01-schema8-full-root"
    fixture_dir.mkdir()
    observed = _run_v6_worker_replays_element_counterfactual_denial_from_bound_frame(
        fixture_dir,
    )
    artifact = observed["schema8_integrated_artifact"]
    assert persisted
    assert artifact.content_digest in persisted
    stored = persisted[artifact.content_digest]
    assert stored["content_digest"] == artifact.content_digest
    assert stored["certificate_digest"] == observed["schema8_root_certificate"].certificate_digest
    assert observed["schema8_full_root_v6"].status.value == "PASS"
    assert observed["schema8_full_root_v6"].input_bundle_digest == (
        observed["schema8_full_root_bundle_digest"]
    )
