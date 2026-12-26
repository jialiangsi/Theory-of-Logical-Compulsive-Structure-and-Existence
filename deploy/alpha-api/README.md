# LCSE Alpha API deployment host

This is the API-serving container and deployment boundary. It is intentionally **not self-configuring**: it refuses to start until a trusted provider bundle is installed and explicitly selected.

## Build and configure

Copy the operator-controlled provider package into `provider/` (mounted read-only) and set:

- `LCSE_ALPHA_PROVIDER_FACTORY=module_name:function_name`
- `LCSE_ALPHA_PUBLISHED_PORT` (default 8080; bound to loopback)
- `LCSE_ALPHA_MAX_BODY_BYTES` (default 1 MiB)

The factory must return `lcse_nextgen.alpha_server.AlphaProviderBundle` with:

- a PostgreSQL-composed authenticated OpenDomain application;
- a readiness probe that checks database schema, tenant-scoped integrity and required trust/provider dependencies;
- optionally, an OpenDomain-to-RuleProtocol application and its separate readiness probe;
- an optional shutdown callback.

The provider package is trusted executable code. Pin/review it, mount it read-only, and do not accept provider module names from API requests. The Compose file requires LCSE_ALPHA_PROVIDER_FACTORY at configuration time; it will not start with an empty provider setting. Mount secret files read-only at /run/secrets (the secrets/ directory is git-ignored) or use the deployment secret manager; do not commit secrets or put them in the image.

Reusable security components already in the repository include PyJWTPrincipalVerifier, SafeJwksHttpFetcher, CachingJwksKeyResolver and PostgresTokenRevocationChecker. The provider bundle must configure these with the actual issuer, audience, JWKS host, revocation source and a real credential-binding verifier. The candidate and independent proof-checker subprocess adapters have POSIX resource limits, but their own module documentation explicitly requires external filesystem/network/seccomp isolation before production use.

## Run

```sh
docker compose -f deploy/alpha-api/compose.yaml build
docker compose -f deploy/alpha-api/compose.yaml up -d
docker compose -f deploy/alpha-api/compose.yaml logs -f alpha-api
```

The service binds only to host loopback by default. Put a separately managed TLS ingress/reverse proxy in front of it. It runs as UID 10001, with a read-only root filesystem, dropped Linux capabilities, no-new-privileges, bounded memory/CPU, and one Uvicorn worker.

## Readiness and fail-closed behavior

- Missing or invalid provider factory prevents startup.
- The live probe reports process liveness only.
- The ready probe requires the injected readiness checks to return literal `True`.
- Protocol handoff routes are exposed only when a protocol application and its readiness probe are both supplied.
- No demo/test adapters, local HMAC trust roots, fabricated OIDC/JWKS keys, or fake external execution providers are installed by default.

This is deployment infrastructure, not evidence that an Alpha provider bundle has been deployed. A real bundle still requires an approved OIDC/JWKS verifier, trusted evidence/formal providers, signed target/scope resolution, production key custody, and (if protocol execution is enabled) idempotent execution, reconciliation, readback and compensation providers.
