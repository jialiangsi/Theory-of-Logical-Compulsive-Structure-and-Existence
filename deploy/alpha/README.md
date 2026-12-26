> **Deployment status (2026-12-26):** This directory is a PostgreSQL acceptance harness only. The separate API-serving host is documented at [deploy/alpha-api](../alpha-api/README.md) and still requires an operator-supplied trusted provider bundle. The codebase now has an optional authenticated `/v1/open-domain/protocol-handoffs` API route, but there is no API-serving Compose service, production composition root, real OIDC/JWKS configuration or trusted external provider deployment. Do not describe this harness as an Alpha API deployment. Current code/CI facts: [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](../../00_PROJECT_CONTROL/NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md).

# NGM Alpha PostgreSQL acceptance deployment

This is the first reproducible Alpha deployment unit: an isolated PostgreSQL 16 environment plus the complete PostgreSQL integration acceptance suite. It is deliberately a **simulation/test-adapter deployment**, not a production API service and not a claim that external execution providers are production-ready.

## Run

From the repository root:

```sh
docker compose -f deploy/alpha/compose.yaml up --build --abort-on-container-exit --exit-code-from alpha-acceptance alpha-acceptance
```

A successful run means the PostgreSQL migration, RLS, tenant-isolation, durable-store, OpenDomain/P_id, three-axis scope reproof, SIR P_ID/P_TASK/P_EXEC, RuleProtocol, signed readback/recovery, and V6 ecological source-DAG/root-readback tests all passed.

To remove the test database and its volume:

```sh
docker compose -f deploy/alpha/compose.yaml down -v
```

## Security and scope

- PostgreSQL is isolated to the Compose network; its credentials are test-only.
- The acceptance container runs as an unprivileged user, read-only root filesystem, dropped Linux capabilities, no-new-privileges, and bounded CPU/memory.
- The test adapters use generated or fixture signing keys and do not perform real external side effects.
- The ecological environment-derivation root is expected to remain **INCONCLUSIVE** while its semantics are not formally established. The suite verifies that it is not upgraded to SATISFIED.
- This harness validates the repository's PostgreSQL integration path. It does not expose the FastAPI service, configure a real OIDC issuer, provide a production KMS/HSM, or connect a real domain execution/readback/compensation provider.

## Production gates still open

1. A deployment-specific factory wiring the authenticated API to the PostgreSQL OpenDomain and RuleProtocol runtimes.
2. Real provider implementations for validation, authorization, idempotent execution, reconciliation, readback, and compensation.
3. Production KMS/HSM-backed signing and public-key trust distribution/rotation/revocation.
4. Network namespace/seccomp policy for the independent checker worker, plus measured CPU/memory/time budgets.
5. TLS ingress, secrets management, backups/restore drills, migration rollback/forward-compatibility policy, observability, SLOs, and load/security testing.

The Alpha acceptance harness is therefore an engineering integration milestone, not Production GA.
