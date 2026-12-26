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
- AlphaProviderBundle is a typed deployment composition contract for the PostgreSQL OpenDomain application, readiness probes, optional protocol application, and shutdown callback.
- LCSE_ALPHA_PROVIDER_FACTORY=module:function loads only operator-supplied trusted provider code. Missing or invalid factory prevents startup; there are no default test providers or fabricated trust roots.
- deploy/alpha-api/Dockerfile builds the non-root API image with FastAPI, PyJWT and PostgreSQL dependencies.
- deploy/alpha-api/compose.yaml binds to loopback by default and applies read-only root FS, read-only provider mount, dropped capabilities, no-new-privileges, CPU/memory limits and healthcheck.
- tests/nextgen/test_alpha_server.py covers fail-closed factory behavior, routes, protocol readiness and typed provider bundle loading.
- CI run 51962578166 SUCCESS includes Python 3.11/3.12/3.13, PostgreSQL 16, Alpha PostgreSQL acceptance, Alpha API Compose validation and API image build.

## ALPHA-02 — Real provider bundle and trust root

**Status: BLOCKED ON REAL DEPLOYMENT PROVIDERS; NOT CLAIMED COMPLETE**

The operator-controlled provider package must supply:
- approved OIDC issuer/JWKS verification and credential-to-principal policy;
- trusted claim authorization and quota policy;
- production candidate generator, evidence provider, formal checker and evidence/revocation verifiers;
- signed target/scope contract resolution and durable PostgreSQL store wiring;
- production KMS/HSM signing, trust distribution, key rotation and revocation;
- if protocol handoff is enabled: idempotent execution, reconciliation, independent readback and compensation providers.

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