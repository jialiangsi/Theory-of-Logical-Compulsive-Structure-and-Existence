# Alpha API deployment runbook

This runbook covers the API-serving Alpha host in this directory. It is separate from
`deploy/alpha/compose.yaml`, which is only the PostgreSQL acceptance harness.

## 1. Deployment boundary

The container intentionally has no built-in or demo provider bundle. Startup fails unless
`LCSE_ALPHA_PROVIDER_FACTORY` points to an operator-reviewed Python factory returning
`lcse_nextgen.alpha_server.AlphaProviderBundle`.

The provider bundle must contain:

- A PostgreSQL-backed OpenDomain application whose service exposes `execute` and whose
  application exposes `verify_schema()`.
- A readiness probe that verifies every required external trust and domain provider.
- If protocol handoff is enabled, a protocol application bound to the same application
  service, plus a separate protocol readiness probe.
- A shutdown callback for provider-owned pools/workers when needed.

The factory and every dependency it imports are trusted deployment code. Never mount an
unreviewed generator, evidence provider, checker, protocol executor, or credential verifier.

## 2. Required operator inputs

Create `provider/` and `secrets/` locally; neither directory's contents may be committed.
The provider package must configure, rather than invent:

1. PostgreSQL endpoint, database, TLS policy, least-privilege runtime role and migration
   ownership boundary.
2. OIDC issuer and audience, pinned HTTPS JWKS endpoint/host, allowed signing algorithms,
   key-rotation/cache policy, token revocation source and credential-binding verifier.
3. Tenant authorization, rate/quota policy and authenticated tenant context.
4. Signed scope/target-contract resolution, task-obligation manifest trust verifier,
   five-axis preflight evaluator and structure-information evaluator.
5. Domain-specific candidate generator, evidence provider and independent formal checker,
   with source trust, expiry and revocation handling.
6. If protocol handoff is enabled: idempotent execution provider, reconciliation provider,
   independent readback verifier and compensation provider.
7. Production signing/trust roots through KMS/HSM or an equivalent managed key service.
   Test keys and development HMAC secrets are not acceptable deployment trust roots.

Provider readiness must return literal `True` only after all dependencies required by the
enabled routes are reachable and their trust configuration is valid. A health response is
not evidence that the domain semantics are correct; acceptance tests must exercise the
real provider composition.

## 3. Local Alpha launch

1. Build and review the provider package. Its factory must be importable as
   `provider_bundle:build` from the read-only `provider/` mount.
2. Place secret material in the local `secrets/` mount and ensure it is readable only by
   the deployment identity. Do not put secret values in the compose file, shell history,
   logs, image layers or Git.
3. Copy `.env.example` to a local `.env`, set the reviewed factory and a loopback port,
   then run:

   ```sh
   docker compose --env-file .env -f deploy/alpha-api/compose.yaml config
   docker compose --env-file .env -f deploy/alpha-api/compose.yaml build
   docker compose --env-file .env -f deploy/alpha-api/compose.yaml up -d
   docker compose --env-file .env -f deploy/alpha-api/compose.yaml ps
   ```

4. Check liveness and readiness:

   ```sh
   curl --fail http://127.0.0.1:8080/health/live
   curl --fail http://127.0.0.1:8080/health/ready
   ```

5. If protocol handoff is enabled, readiness must include both application and protocol
   readiness. Do not expose that route until execution, reconciliation, readback and
   compensation providers are operational and independently tested.
6. Stop with `docker compose --env-file .env -f deploy/alpha-api/compose.yaml down`.

## 4. Security and operational gates before shared Alpha

The current compose file binds to loopback, uses a non-root image, read-only root filesystem,
read-only provider/secret mounts, drops Linux capabilities, sets no-new-privileges and
applies CPU/memory limits. These controls do not replace:

- TLS termination with a narrow trusted-proxy policy before any non-loopback exposure;
- explicit network egress policy and database-only connectivity where possible;
- seccomp/AppArmor (or equivalent) and a real filesystem/network sandbox for subprocess
  candidate/checker workers; POSIX resource limits alone are not a complete sandbox;
- workload identity/secret manager, key rotation, revocation and external trust anchoring;
- backup/restore and migration recovery drills;
- structured audit, metrics, traces, SLOs, alerting, load/soak/failure-injection tests;
- immutable image and provider-package digests, vulnerability scanning and rollback plan.

## 5. Release status

A successful CI image build proves that the API image and compose configuration build. It
does not prove an operator provider bundle exists, that the service has been deployed, or
that production trust, external execution, readback, resilience and operations are accepted.

Release gates remain ALPHA-02 (real provider bundle/trust root), ALPHA-03 (operational
hardening) and ALPHA-04 (Production GA). Never mark Production GA from the acceptance
harness or image-build result alone.
