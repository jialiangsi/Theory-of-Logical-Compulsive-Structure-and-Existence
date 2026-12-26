"""One-call PostgreSQL composition for authenticated OpenDomain execution."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Mapping

from .open_domain import CandidateGenerator, EvidenceProvider, FormalCandidateChecker, OpenDomainRequest, OpenDomainRunResult
from .open_domain_scope import OpenDomainScopeSnapshot

from .open_domain_application_closure import OpenDomainApplicationClosureAdapter
from .open_domain_application import (
    OpenDomainApplicationService, OpenDomainScopeResolver, PrincipalVerifier,
    TenantContextProvider,
)
from .postgres_claim_authorizer import PostgresClaimAuthorizer
from .postgres_open_domain_runtime import (
    PostgresOpenDomainCoordinatorDependencies,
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
    scope_resolver: OpenDomainScopeResolver
    service: OpenDomainApplicationService

    def verify_schema(self) -> bool:
        stores = (
            self.runtime.evidence_store,
            self.runtime.candidate_store,
            self.runtime.local_scope_store,
            self.runtime.run_store,
            self.runtime.proof_certificate_store,
            *((self.runtime.identity_record_store,) if self.runtime.identity_record_store is not None else ()),
            *((self.runtime.identity_contract_store,) if self.runtime.identity_contract_store is not None else ()),
        )
        return (
            all(store.verify_schema() for store in stores)
            and self.claim_authorizer.verify_schema()
            and self.rate_limiter.verify_schema()
            and self.scope_resolver.verify_schema()
            and (
                self.runtime.proof_revalidation_runtime is None
                or self.runtime.proof_revalidation_runtime.verify_schema()
            )
            and (
                self.runtime.proof_replay_bundle_store is None
                or self.runtime.proof_replay_bundle_store.verify_schema()
            )
            and (
                self.runtime.ecological_relation_artifact_store is None
                or self.runtime.ecological_relation_artifact_store.verify_schema()
            )
        )

    def verify_tenant_integrity(self) -> bool:
        """Verify append-only runtime journals for the currently bound tenant."""
        self.tenant_context.current()
        stores = (
            self.runtime.evidence_store,
            self.runtime.candidate_store,
            self.runtime.local_scope_store,
            self.runtime.run_store,
            self.runtime.proof_certificate_store,
            *((self.runtime.identity_record_store,) if self.runtime.identity_record_store is not None else ()),
            *((self.runtime.identity_contract_store,) if self.runtime.identity_contract_store is not None else ()),
        )
        return (
            all(store.verify_integrity() for store in stores)
            and self.scope_resolver.verify_integrity()
            and (
                self.runtime.proof_revalidation_runtime is None
                or all(self.runtime.proof_revalidation_runtime.verify_integrity().values())
            )
        )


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
    scope_resolver: OpenDomainScopeResolver,
    revocation_verifier: Any | None = None,
    dsn: str | None = None,
    tenant_context: TenantContextProvider | None = None,
    verify_run_integrity_on_startup: bool = False,
    verify_certificate_integrity_on_startup: bool = False,
    identity_reducer: Any | None = None,
    proof_revalidation_runtime: Any | None = None,
    ecological_relation_admission_coordinator_factory: Callable[
        [PostgresOpenDomainCoordinatorDependencies], Any
    ] | None = None,
    clock: Callable[[], datetime] | None = None,
    structure_information_evaluation_resolver: Callable[[OpenDomainRequest, OpenDomainScopeSnapshot, OpenDomainRunResult], Any | None] | None = None,
    structure_preclassification_preflight_resolver: Callable[[OpenDomainRequest, OpenDomainScopeSnapshot], Any] | None = None,
    manifest_verifier: Callable[[Any], bool] | None = None,
    manifest_verifier_ref: str = OpenDomainApplicationClosureAdapter.DEFAULT_MANIFEST_VERIFIER_REF,
) -> PostgresOpenDomainApplication:
    """Compose stores against one authenticated tenant context.

    Tenant-scoped journal integrity checks are deferred until a tenant is bound;
    call bundle.verify_tenant_integrity() from an authenticated tenant context.
    """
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
        revocation_verifier=revocation_verifier,
        verify_run_integrity_on_startup=verify_run_integrity_on_startup,
        verify_certificate_integrity_on_startup=verify_certificate_integrity_on_startup,
        identity_reducer=identity_reducer,
        proof_revalidation_runtime=proof_revalidation_runtime,
        ecological_relation_admission_coordinator_factory=(
            ecological_relation_admission_coordinator_factory
        ),
    )
    claim_authorizer = PostgresClaimAuthorizer(**common)
    rate_limiter = PostgresTenantRateLimiter(**common, policies=policies)
    if proof_revalidation_runtime is not None and (
        getattr(scope_resolver, "run_store", None)
            is not proof_revalidation_runtime.open_domain_run_store
        or getattr(scope_resolver, "target_contract_store", None)
            is not proof_revalidation_runtime.target_contract_store
    ):
        raise ValueError("POSTGRES_OPEN_DOMAIN_SCOPE_RESOLVER_STORE_WIRING_MISMATCH")
    if not callable(getattr(scope_resolver, "verify_schema", None)) or not callable(
        getattr(scope_resolver, "verify_integrity", None)
    ):
        raise ValueError("POSTGRES_OPEN_DOMAIN_SCOPE_RESOLVER_DURABLE_CHECKS_REQUIRED")
    service = OpenDomainApplicationService(
        runtime.pipeline, context, principal_verifier,
        claim_authorizer, rate_limiter,
        scope_resolver=scope_resolver,
        clock=clock,
        structure_information_evaluation_resolver=structure_information_evaluation_resolver,
        structure_preclassification_preflight_resolver=structure_preclassification_preflight_resolver,
        manifest_verifier=manifest_verifier,
        manifest_verifier_ref=manifest_verifier_ref,
    )
    return PostgresOpenDomainApplication(
        context, runtime, claim_authorizer, rate_limiter, scope_resolver, service,
    )
