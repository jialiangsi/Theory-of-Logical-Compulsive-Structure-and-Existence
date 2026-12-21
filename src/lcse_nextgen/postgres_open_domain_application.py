"""One-call PostgreSQL composition for authenticated OpenDomain execution."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping

from .open_domain import CandidateGenerator, EvidenceProvider, FormalCandidateChecker

from .open_domain_application import (
    OpenDomainApplicationService, PrincipalVerifier, TenantContextProvider,
)
from .postgres_claim_authorizer import PostgresClaimAuthorizer
from .postgres_open_domain_runtime import (
    PostgresOpenDomainRuntime, create_postgres_open_domain_runtime,
)
from .postgres_tenant_rate_limiter import (
    PostgresTenantRateLimiter, TenantRateLimitPolicy,
)


@dataclass(frozen=True)
class PostgresOpenDomainApplication:
    tenant_context: TenantContextProvider
    runtime: PostgresOpenDomainRuntime
    claim_authorizer: PostgresClaimAuthorizer
    rate_limiter: PostgresTenantRateLimiter
    service: OpenDomainApplicationService


def create_postgres_open_domain_application(
    principal_verifier: PrincipalVerifier,
    policies: Mapping[str, TenantRateLimitPolicy],
    connection_factory: Callable[[], Any] | None = None,
    *,
    generator: CandidateGenerator,
    evidence_provider: EvidenceProvider,
    formal_checker: FormalCandidateChecker,
    evidence_verifier: Any,
    formal_verifier: Any,
    dsn: str | None = None,
    tenant_context: TenantContextProvider | None = None,
    verify_run_integrity_on_startup: bool = True,
    verify_certificate_integrity_on_startup: bool = True,
) -> PostgresOpenDomainApplication:
    """Compose every PostgreSQL store against one authenticated ContextVar tenant."""
    if (connection_factory is None) == (dsn is None):
        raise ValueError("POSTGRES_OPEN_DOMAIN_APPLICATION_CONNECTION_REQUIRED")
    context = tenant_context or TenantContextProvider()
    if not isinstance(context, TenantContextProvider):
        raise ValueError("POSTGRES_OPEN_DOMAIN_APPLICATION_TENANT_CONTEXT_INVALID")
    common = {"tenant_context": context.current}
    if connection_factory is not None:
        common["connection_factory"] = connection_factory
    else:
        common["dsn"] = dsn
    runtime = create_postgres_open_domain_runtime(
        **common,
        generator=generator,
        evidence_provider=evidence_provider,
        formal_checker=formal_checker,
        evidence_verifier=evidence_verifier,
        formal_verifier=formal_verifier,
        verify_run_integrity_on_startup=verify_run_integrity_on_startup,
        verify_certificate_integrity_on_startup=verify_certificate_integrity_on_startup,
    )
    claim_authorizer = PostgresClaimAuthorizer(**common)
    rate_limiter = PostgresTenantRateLimiter(**common, policies=policies)
    service = OpenDomainApplicationService(
        runtime.pipeline, context, principal_verifier,
        claim_authorizer, rate_limiter,
    )
    return PostgresOpenDomainApplication(
        context, runtime, claim_authorizer, rate_limiter, service,
    )
