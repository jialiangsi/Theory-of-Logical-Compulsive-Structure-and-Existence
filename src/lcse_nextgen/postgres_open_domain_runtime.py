"""Hardened PostgreSQL composition root for durable OpenDomain execution.

Database migrations must be applied by the deployment/migration identity before
constructing this runtime. Tenant identity is supplied by authenticated server
context and is never inferred from request/model data.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .open_domain import (
    CandidateGenerator, EvidenceProvider, FormalCandidateChecker, OpenDomainPipeline,
)
from .postgres_candidate_store import PostgresCandidateStore
from .postgres_evidence_store import PostgresEvidenceStore
from .postgres_locality_store import PostgresLocalScopeStore
from .postgres_open_domain_run_store import PostgresOpenDomainRunStore
from .postgres_proof_certificate_store import PostgresProofCertificateStore
from .postgres_proof_revalidation_store import PostgresProofRevalidationStore
from .postgres_ps_identity_store import PostgresPSIdentityRecordStore
from .postgres_ps_identity_contract_store import PostgresPSIdentityTargetContractStore


@dataclass(frozen=True)
class PostgresOpenDomainRuntime:
    pipeline: OpenDomainPipeline
    evidence_store: PostgresEvidenceStore
    candidate_store: PostgresCandidateStore
    local_scope_store: PostgresLocalScopeStore
    run_store: PostgresOpenDomainRunStore
    proof_certificate_store: PostgresProofCertificateStore
    proof_revalidation_store: PostgresProofRevalidationStore
    identity_record_store: PostgresPSIdentityRecordStore | None = None
    identity_contract_store: PostgresPSIdentityTargetContractStore | None = None
    ecological_relation_admission_coordinator: Any | None = None


def create_postgres_open_domain_runtime(
    *,
    generator: CandidateGenerator,
    evidence_provider: EvidenceProvider,
    formal_checker: FormalCandidateChecker,
    tenant_context: Callable[[], str],
    evidence_verifier: Any,
    formal_verifier: Any,
    connection_factory: Callable[[], Any] | None = None,
    dsn: str | None = None,
    revocation_verifier: Any = None,
    verify_run_integrity_on_startup: bool = True,
    verify_certificate_integrity_on_startup: bool = True,
    identity_reducer: Any | None = None,
    ecological_relation_admission_coordinator_factory: Callable[[PostgresLocalScopeStore], Any] | None = None,
) -> PostgresOpenDomainRuntime:
    """Build an OpenDomain pipeline with durable PostgreSQL stores.

    This function deliberately does not run migrations or create schema. The
    caller must use the separate migration identity, then provide a least-
    privilege runtime connection and authenticated tenant-context callback.
    """
    if not callable(tenant_context):
        raise ValueError("OPEN_DOMAIN_RUNTIME_TENANT_CONTEXT_REQUIRED")
    if (
        ecological_relation_admission_coordinator_factory is not None
        and not callable(ecological_relation_admission_coordinator_factory)
    ):
        raise ValueError("OPEN_DOMAIN_RUNTIME_ECOLOGICAL_COORDINATOR_FACTORY_INVALID")
    if connection_factory is not None and not callable(connection_factory):
        raise ValueError("OPEN_DOMAIN_RUNTIME_CONNECTION_FACTORY_INVALID")
    if connection_factory is not None and dsn is not None:
        raise ValueError("OPEN_DOMAIN_RUNTIME_CONNECTION_CONFIGURATION_AMBIGUOUS")
    if connection_factory is None and (not isinstance(dsn, str) or not dsn.strip()):
        raise ValueError("OPEN_DOMAIN_RUNTIME_POSTGRES_CONNECTION_REQUIRED")
    if evidence_verifier is None or formal_verifier is None:
        raise ValueError("OPEN_DOMAIN_RUNTIME_TRUST_VERIFIERS_REQUIRED")
    if (
        type(verify_run_integrity_on_startup) is not bool
        or type(verify_certificate_integrity_on_startup) is not bool
    ):
        raise ValueError("OPEN_DOMAIN_RUNTIME_STARTUP_AUDIT_FLAG_INVALID")

    connection_args = (
        {"connection_factory": connection_factory}
        if connection_factory is not None else {"dsn": dsn}
    )
    evidence_kwargs = {
        **connection_args, "tenant_context": tenant_context,
        "verifier": evidence_verifier,
    }
    if revocation_verifier is not None:
        evidence_kwargs["revocation_verifier"] = revocation_verifier
    evidence_store = PostgresEvidenceStore(**evidence_kwargs)
    candidate_store = PostgresCandidateStore(
        **connection_args, tenant_context=tenant_context,
        verifier=evidence_verifier, formal_verifier=formal_verifier,
    )
    local_scope_store = PostgresLocalScopeStore(
        **connection_args, tenant_context=tenant_context,
    )
    run_store = PostgresOpenDomainRunStore(
        **connection_args, tenant_context=tenant_context,
        verify_on_startup=verify_run_integrity_on_startup,
    )
    proof_certificate_store = PostgresProofCertificateStore(
        **connection_args, tenant_context=tenant_context,
        verify_on_startup=verify_certificate_integrity_on_startup,
    )
    proof_revalidation_store = PostgresProofRevalidationStore(
        **connection_args, tenant_context=tenant_context,
        require_worker_lease=True,
    )
    identity_record_store = None
    identity_contract_store = None
    if identity_reducer is not None:
        identity_record_store = getattr(identity_reducer, "record_store", None)
        if not isinstance(identity_record_store, PostgresPSIdentityRecordStore):
            raise ValueError("POSTGRES_OPEN_DOMAIN_P_ID_POSTGRES_STORE_REQUIRED")
        projector = getattr(identity_reducer, "projector", None)
        source_resolver = getattr(projector, "resolver", None)
        identity_contract_store = getattr(source_resolver, "contract_store", None)
        if not isinstance(identity_contract_store, PostgresPSIdentityTargetContractStore):
            raise ValueError("POSTGRES_OPEN_DOMAIN_P_ID_CONTRACT_POSTGRES_STORE_REQUIRED")
        if not identity_record_store.verify_schema() or not identity_contract_store.verify_schema():
            raise ValueError("POSTGRES_OPEN_DOMAIN_P_ID_SCHEMA_NOT_READY")
    ecological_coordinator = None
    if ecological_relation_admission_coordinator_factory is not None:
        ecological_coordinator = ecological_relation_admission_coordinator_factory(
            local_scope_store,
        )
        if (
            not callable(getattr(ecological_coordinator, "evaluate", None))
            or getattr(ecological_coordinator, "local_scope_store", None) is not local_scope_store
        ):
            raise ValueError("OPEN_DOMAIN_RUNTIME_ECOLOGICAL_COORDINATOR_WIRING_INVALID")
    pipeline = OpenDomainPipeline(
        generator=generator, evidence_provider=evidence_provider,
        formal_checker=formal_checker, evidence_store=evidence_store,
        candidate_store=candidate_store, local_scope_store=local_scope_store,
        run_store=run_store, require_durable_journal=True,
        identity_reducer=identity_reducer,
        ecological_relation_admission_coordinator=ecological_coordinator,
        proof_certificate_store=proof_certificate_store,
        proof_revalidation_store=proof_revalidation_store,
        require_p_id_compositional_certificate=identity_reducer is not None,
        require_durable_revalidation=True,
    )
    return PostgresOpenDomainRuntime(
        pipeline, evidence_store, candidate_store, local_scope_store, run_store,
        proof_certificate_store, proof_revalidation_store,
        identity_record_store, identity_contract_store, ecological_coordinator,
    )
