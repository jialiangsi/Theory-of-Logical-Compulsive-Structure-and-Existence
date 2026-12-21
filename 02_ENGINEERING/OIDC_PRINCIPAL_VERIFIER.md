# OIDC Principal Verification Adapter

The NGM application boundary accepts an `AuthenticatedPrincipal` only after an injected `PrincipalVerifier` returns the literal boolean `True`. `PyJWTPrincipalVerifier` is the reference OIDC/JWT adapter.

## Enforced by the adapter

- JWT signature verification with an explicit asymmetric algorithm allowlist (`RS256/384/512`, `ES256/384/512`, `EdDSA`).
- Header `kid` and algorithm are passed to the trusted signing-key resolver; unknown keys and algorithms fail closed.
- Required `iss`, `sub`, `aud`, `iat`, `exp`, `jti`, `tenant_ref` and `capabilities` claims.
- Issuer and audience verification by PyJWT, plus time validation and bounded configurable leeway.
- Exact binding between verified JWT claims and the application principal's subject, tenant, issuer, token ID, capabilities and validity interval.
- Required revocation checker and credential/token-binding verifier; either non-boolean or negative result denies access.
- Any parse, resolver, signature, claim, revocation or binding error returns `False`; token contents are not exposed in exceptions.

## Required deployment trust services

The adapter intentionally does not fetch keys from an arbitrary URL. The repository also includes `CachingJwksKeyResolver`, which accepts a deployment-supplied JWKS fetch function, pins the issuer, validates asymmetric key type/use/algorithm metadata, rejects private key material and duplicate key IDs, caches keys with a bounded TTL, and rate-limits forced refreshes for unknown key IDs. Production must still supply the trusted fetch function and enforce TLS, issuer metadata pinning, redirect/DNS/egress policy, response-size limits and monitoring. It must also inject:
- a durable revocation/status service for `jti` or equivalent token identifiers;
- a credential-binding verifier for the deployment's bearer/mTLS/DPoP or other token-binding policy;
- protected configuration and operational monitoring.

The resolver, revocation service and binding verifier are trust roots. They must not be supplied by an LLM, request body or tenant-controlled data. Their production deployment and key custody remain release gates.

Install the optional dependency with `pip install .[auth]`; the test extra includes the same crypto support for RSA integration tests. The application service still performs its own principal shape/time validation and separately checks claim/scope authorization and tenant quotas. A valid JWT does not itself grant a claim-specific action.


## Built-in pinned HTTPS JWKS fetcher

The optional `SafeJwksHttpFetcher` can be installed with `pip install .[auth-http]` and passed as the `fetch_jwks` callback to `CachingJwksKeyResolver`.

It uses one statically configured JWKS URL for one configured issuer; it never derives a URL from the untrusted JWT issuer claim. It requires HTTPS, port 443, no user-info/query/fragment, an exact hostname allowlist, no redirects, certificate verification, no environment proxy inheritance, strict content types, a bounded timeout and a decompressed response byte limit. Duplicate JSON object keys and non-finite numbers are rejected.

The fetcher supports an injected httpx transport for tests or a deployment-managed certificate-pinned transport. Do not inject an untrusted transport in production. Host allowlisting is not a substitute for network egress policy: production must also enforce DNS/IP egress controls, approved issuer metadata, certificate/CA policy, monitoring and key rotation.


## Durable token revocation

The OIDC adapter no longer requires a wholly custom revocation data plane: `PostgresTokenRevocationChecker` implements the TokenRevocationChecker port using migration 031. It uses a global `(issuer_ref, token_id)` key because signature verification occurs before tenant trust and issuer/JTI is the token revocation identity. Runtime has read-only access; administrative provisioning is append-only and updates/deletes are blocked.

A production verifier can be composed with:
- `CachingJwksKeyResolver(fetch_jwks=SafeJwksHttpFetcher(...))`
- `PostgresTokenRevocationChecker(runtime_connection_factory)`
- a deployment-specific CredentialBindingVerifier

The credential/token-binding verifier remains a required external trust service. Revocation provisioning, emergency operations and external audit are also deployment control-plane responsibilities.
