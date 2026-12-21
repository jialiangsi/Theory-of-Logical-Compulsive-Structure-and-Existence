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


@dataclass(frozen=True)
class PostgresOpenDomainRuntime:
    pipeline: OpenDomainPipeline
    evidence_store: PostgresEvidenceStore
    candidate_store: PostgresCandidateStore
    local_scope_store: PostgresLocalScopeStore
    run_store: PostgresOpenDomainRunStore
    proof_certificate_store: PostgresProofCertificateStore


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
) -> PostgresOpenDomainRuntime:
    """Build an OpenDomain pipeline with all four PostgreSQL stores.

    This function deliberately does not run migrations or create schema. The
    caller must use the separate migration identity, then provide a least-
    privilege runtime connection and authenticated tenant-context callback.
    """
    if not callable(tenant_context):
        raise ValueError("OPEN_DOMAIN_RUNTIME_TENANT_CONTEXT_REQUIRED")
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
    pipeline = OpenDomainPipeline(
        generator=generator, evidence_provider=evidence_provider,
        formal_checker=formal_checker, evidence_store=evidence_store,
        candidate_store=candidate_store, local_scope_store=local_scope_store,
        run_store=run_store, require_durable_journal=True,
    )
    return PostgresOpenDomainRuntime(
        pipeline, evidence_store, candidate_store, local_scope_store, run_store,
        proof_certificate_store,
    )
