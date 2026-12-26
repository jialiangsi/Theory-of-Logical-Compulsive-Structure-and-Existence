# Alpha deployment engineering units

This ledger separates the existing PostgreSQL acceptance harness from the API-serving deployment host and from a real production deployment. A green Compose acceptance run is not an API deployment and does not prove external provider readiness.

## ALPHA-00 — PostgreSQL acceptance harness

**Status: IMPLEMENTED + CI-VERIFIED**

- deploy/alpha/compose.yaml starts PostgreSQL 16 and runs the PostgreSQL migration/RLS/store/OpenDomain acceptance suite.
- Latest CI run 51962578166 passed the acceptance deployment.
- It uses test-only credentials and test adapters. It is not an API service.

## ALPHA-01 — API-serving container and fail-closed provider injection

**Status: IMPLEMENTED + TESTED + IMAGE-BUILD-VERIFIED**

- src/lcse_nextgen/alpha_server.py is the Uvicorn entrypoint.
- AlphaProviderBundle is a typed deployment composition contract for the PostgreSQL OpenDomain application, readiness probes, optional protocol application, and shutdown callback. It rejects non-PostgreSQL applications; /health/ready requires verify_schema() and provider readiness to both return literal True, and protocol readiness composes both application and protocol probes.
- LCSE_ALPHA_PROVIDER_FACTORY=module:function loads only operator-supplied trusted provider code. Missing or invalid factory prevents startup; there are no default test providers or fabricated trust roots.
- deploy/alpha-api/Dockerfile builds the non-root API image with FastAPI, PyJWT and PostgreSQL dependencies.
- deploy/alpha-api/compose.yaml requires LCSE_ALPHA_PROVIDER_FACTORY at configuration time, binds to loopback by default, mounts provider code and secrets read-only, ignores local secrets in git, applies read-only root FS, dropped capabilities, no-new-privileges, CPU/memory limits and bounded failure restart.
- tests/nextgen/test_alpha_server.py covers fail-closed factory behavior, routes, protocol readiness and typed provider bundle loading.
- CI run 51962578166 SUCCESS includes Python 3.11/3.12/3.13, PostgreSQL 16, Alpha PostgreSQL acceptance, Alpha API Compose validation and API image build.

## ALPHA-02 — Real provider bundle and trust root

**Status: PARTIALLY IMPLEMENTED IN REPOSITORY; OPERATOR CONFIGURATION AND SOME PROVIDERS STILL REQUIRED**

Already implemented and tested; reuse these components rather than rebuilding them:
- OIDC: PyJWTPrincipalVerifier checks signature, issuer, audience, algorithm allowlist, principal/tenant/capability bindings, expiry/not-before, revocation and a credential-binding verifier. Focused tests: 5.
- JWKS: SafeJwksHttpFetcher pins HTTPS issuer/host, rejects redirects and unsafe content, and bounds/parses the response; CachingJwksKeyResolver caches by issuer/kid/algorithm and throttles unknown-kid refresh. Focused tests: 7 HTTP + 5 resolver.
- PostgreSQL token revocation: PostgresTokenRevocationChecker uses a read-only connection against an immutable revocation registry.
- Durable evidence/candidate stores: PostgresEvidenceStore and PostgresCandidateStore are implemented and covered by the PostgreSQL integration suite.
- Candidate/checker process adapters: SubprocessCandidateGenerator and SubprocessIndependentProofChecker apply strict JSON protocols, process-group deadlines, resource limits and pinned checker identity. Focused tests: 8 generator + 10 checker. IndependentStructuralChecker is the second structural checking path.

Still required for a real deployment:
- operator-configured issuer, audience, allowlisted JWKS endpoint, cache/rotation policy, revocation DB and a real credential-binding verifier;
- domain-specific trusted candidate-generation and evidence-provider composition, plus production formal-checker configuration;
- container/filesystem/network isolation, seccomp/AppArmor and no-egress policy for subprocess workers. The subprocess adapters explicitly state that POSIX resource limits alone are not a complete sandbox;
- production KMS/HSM signing, trust distribution, key rotation and revocation for application/protocol receipts;
- if protocol handoff is enabled: real idempotent execution, reconciliation, independent readback and compensation providers.

No fake providers or fixture signing keys are acceptable for a shared Alpha environment.

## ALPHA-03 — Operational hardening and acceptance

**Status: NOT STARTED**

- TLS ingress/reverse proxy with explicit trusted-proxy policy.
- Secret manager / workload identity, network policy, seccomp and independent checker isolation.
- Backup/restore and migration rollback/forward-compatibility drills.
- Metrics, structured audit logs, tracing, SLOs, alerting, rate/load/soak/failure-injection tests.
- Deployment manifest with immutable image/provider digests and rollback procedure.

## ALPHA-04 — Production GA

**Status: NOT STARTED**

Requires ALPHA-02 and ALPHA-03 acceptance plus cross-domain ODC adversarial acceptance and end-to-end closure/readback evidence. Do not label the API host or acceptance harness Production GA.

## ALPHA-01 readiness hardening — 2026-12-26 15:03 UTC

- AlphaProviderBundle now requires a PostgreSQL-backed application exposing verify_schema(). The /health/ready route composes verify_schema() and the operator provider readiness probe; a failed schema check returns not-ready. Protocol readiness also requires application readiness plus the protocol provider readiness probe.
- Focused Alpha server tests cover PostgreSQL application requirement and schema readiness. CI run 51964880566 SUCCESS includes all language versions, PostgreSQL acceptance and API image build.


## ALPHA-01 CI checkpoint — 2026-12-26 15:04 UTC

- Commit 54d9b7d added PostgreSQL application type/schema readiness enforcement in AlphaProviderBundle. Readiness is fail-closed and composes PostgreSQL verify_schema() with the operator provider readiness probe; protocol readiness composes both application and protocol probes.
- CI run 51964880566 SUCCESS includes all Python versions, PostgreSQL 16 acceptance, Alpha Compose configuration, PostgreSQL Alpha acceptance and Alpha API image build.
- The latest docs-only HEAD is 6dc9cdf...; its CI run 51965284861 was in progress at checkpoint time.


## Live CI after ALPHA-01 and SCO-02 work

- ALPHA-01 image and Compose configuration were included in successful run `51967159958` for commit `ddda2d1...`.
- The subsequent SCO-02 independent-verifier-replay hardening is being validated in run `51971377667`; its Alpha/PostgreSQL jobs must pass before this run is treated as a complete green baseline.
- No operator-specific production issuer, audience, JWKS endpoint, credential-binding verifier, domain provider bundle, KMS/HSM or protocol execution/readback providers are available from repository code alone. Do not deploy using fake values or fabricate secrets.


## Operator deployment runbook added

- `deploy/alpha-api/README.md` documents the operator-owned provider bundle contract, required trust/domain dependencies, safe local launch, health checks and the remaining shared-Alpha/Production GA security gates.
- `.env.example` contains only non-secret compose variables and is explicitly allowlisted by `.gitignore`; `.env` and `secrets/` remain ignored.
- This prepares a reproducible operator handoff. It does not invent issuer credentials, provider code, signing keys or an actual deployed environment.
- CI run `51971559972` SUCCESS includes the current Alpha compose validation, PostgreSQL acceptance and API image build.
