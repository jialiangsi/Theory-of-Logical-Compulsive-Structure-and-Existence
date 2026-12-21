# Authenticated OpenDomain Application Boundary

Status: implemented framework-neutral application boundary and PostgreSQL adapters. External identity-provider verification and claim-grant administration remain deployment responsibilities.

## Request execution order

`OpenDomainApplicationService.execute()` performs the following steps in order:

1. Validate a server-clock timestamp and the authenticated principal's subject, tenant, issuer, token ID and validity interval.
2. Call the injected `PrincipalVerifier` to validate issuer signature, audience, revocation and token binding. A truthy non-boolean result is rejected.
3. Require the `capability:open-domain:execute` capability.
4. Validate claim/scope identity and candidate budget.
5. Replace the untrusted request-body request_id with the authenticated idempotency key.
6. Bind the verified tenant through a `ContextVar` tenant context.
7. Check claim/scope/action authorization.
8. Consume the tenant/subject/operation token bucket.
9. Invoke the durable OpenDomain pipeline while the same tenant context remains bound.
10. Reset tenant context even if authorization, quota or pipeline execution raises.

The tenant context is bound around authorization, quota and pipeline access, so all PostgreSQL adapters use the same server-derived tenant identity. It is not accepted from the request body. The composition factory performs schema checks at construction; tenant-specific journal integrity is verified explicitly after binding a real tenant.

## PostgreSQL adapters

- `PostgresClaimAuthorizer`: reads immutable, tenant-scoped grant rows and append-only revocations. The runtime role has SELECT only. Grants are provisioned by a separate administrative identity; runtime cannot grant or revoke access.
- `PostgresTenantRateLimiter`: atomic row-locked token bucket per tenant/subject/operation. Policy version changes reset the bucket; reuse of a policy version with different capacity/refill settings is rejected. The runtime has SELECT/INSERT and constrained UPDATE, no DELETE.
- `create_postgres_open_domain_application()`: composes the durable five-store NGM runtime, claim authorizer, rate limiter and application service against one `TenantContextProvider`. Tenant-scoped journal integrity checks are deferred until an authenticated tenant context is bound; call `bundle.verify_tenant_integrity()` within that context. This avoids inventing a synthetic tenant during process startup.

## Trust boundary

The application does not implement an OIDC/JWT provider. A deployment must supply a `PrincipalVerifier` backed by its trusted identity provider/JWKS or equivalent, validating signature, issuer, audience, expiry, not-before, token revocation and subject/tenant claims. It must not use a client-supplied tenant identifier as authority.

Claim grants are trusted because only the database administrative identity can insert them; runtime access is read-only. Production deployments should govern grant provisioning, dual control, issuer identity, audit and emergency revocation through their privileged control plane.

## Remaining production work

- OIDC/JWT verifier adapter for the selected identity provider;
- administrative grant provisioning/revocation workflow and operator audit;
- external durable audit sink for authorization/quota denials;
- API gateway, request size limits, per-route timeout and service SLO;
- load, failover and disaster-recovery validation.

The PostgreSQL adapters enforce tenant RLS and runtime least privilege; they do not by themselves provide a complete identity provider or operational control plane.
