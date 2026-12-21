# PostgreSQL migration and runtime-role runbook

This runbook covers PostgreSQL RuleProtocol, proof-revalidation, evidence, candidate-admission and L0-L4 rule stores.

## Requirements and ordering

- PostgreSQL 16 or newer.
- Python 3.11+.
- Optional driver: `pip install "psycopg[binary]>=3.2,<4"`.
- A dedicated migration-owner login with schema DDL rights and CREATEROLE (migration 003 creates the NOLOGIN group role).
- A separate runtime login. Never use the migration-owner credentials in the application.

Migrations are forward-only and numbered:

1. `001_protocol_store.sql`: tenant-scoped RuleProtocol lifecycle and append-only transition events.
2. `002_proof_revalidation_store.sql`: plans, immutable proof records, CAS tasks, receipts, event head and append-only events.
3. `003_runtime_role_grants.sql`: creates `lcse_runtime` and grants RuleProtocol/proof-revalidation access.
4. `004_evidence_store.sql`: tenant-scoped claims, evidence, verification receipts, revocations and audit journal.
5. `005_evidence_runtime_grants.sql`: append-only evidence permissions for `lcse_runtime`.
6. `006_candidate_store.sql`: tenant-scoped candidate registry, CAS journal and database guards that prevent candidate identity/scope mutation.
7. `007_candidate_runtime_grants.sql`: column-scoped candidate state updates and append-only event permissions.
8. `008_rule_store.sql`: signed L0-L4 rule publications and tenant event journal.
9. `009_rule_runtime_grants.sql`: append-only rule publication permissions.

Run migrations as the owner against the target schema:

```bash
export LCSE_MIGRATION_DATABASE_URL='postgresql://migration-owner:…@db/lcse'
python -m lcse_nextgen.postgres_migrations --dsn-env LCSE_MIGRATION_DATABASE_URL
```

The migration runner:
- serializes concurrent runners with a PostgreSQL transaction advisory lock;
- applies all pending files in one transaction;
- stores SHA-256 checksums in `lcse_schema_migration`;
- is idempotent when rerun;
- rejects modified checksums and unknown history versions rather than silently drifting.

## Runtime role

Migration 003 creates `lcse_runtime` as a NOLOGIN, NOSUPERUSER, NOBYPASSRLS group role. Create the actual login through the secret manager/DBA process, then grant membership:

```sql
CREATE ROLE lcse_app LOGIN PASSWORD '<managed-secret>'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS INHERIT;
GRANT lcse_runtime TO lcse_app;
```

The application login must not own the schema or tables and must not inherit migration-owner privileges. The role receives no DELETE, TRUNCATE, DDL, table ownership, or broad update permission. Updates are column-scoped to protocol/task/candidate state fields and per-tenant event-head counters. Audit event tables, evidence records, candidate identity, proof history, plans and receipts are append-only from the runtime role; database triggers enforce immutable bindings and monotonic versions/counters.

## Application startup

Set the runtime DSN separately:

```bash
export LCSE_DATABASE_URL='postgresql://lcse_app:…@db/lcse'
```

Construct stores with the authenticated tenant context supplied by server-side authentication middleware:

```python
protocol_store = PostgresProtocolStore(
    dsn=os.environ["LCSE_DATABASE_URL"],
    tenant_context=authenticated_tenant_ref,
)
evidence_store = PostgresEvidenceStore(
    dsn=os.environ["LCSE_DATABASE_URL"],
    tenant_context=authenticated_tenant_ref,
    verifier=evidence_verifier,
    revocation_verifier=revocation_verifier,
)
candidate_store = PostgresCandidateStore(
    dsn=os.environ["LCSE_DATABASE_URL"],
    tenant_context=authenticated_tenant_ref,
    verifier=evidence_verifier,
    formal_verifier=formal_candidate_verifier,
)
rule_store = PostgresRuleStore(
    dsn=os.environ["LCSE_DATABASE_URL"],
    tenant_context=authenticated_tenant_ref,
    authority_verifier=rule_authority_verifier,
    refinement_checker=refinement_checker,
    conflict_checker=conflict_checker,
)
proof_store = PostgresProofRevalidationStore(
    dsn=os.environ["LCSE_DATABASE_URL"],
    tenant_context=authenticated_tenant_ref,
)
```

All PostgreSQL stores (RuleProtocol, proof revalidation, evidence, candidate registry and rules) default to `initialize_schema=False`: startup performs a read-only check for all required tables, ENABLE/FORCE RLS and the expected PUBLIC tenant policy. It does not run DDL. The tenant context must come from authenticated server state, never from model output or an untrusted request field.

`initialize_schema=True` is an explicit development/test-only escape hatch. Do not enable it in production.

## Operational requirements not covered by these migrations

- Configure TLS, network allowlists, connection pooling, statement/idle-transaction timeouts and secret rotation.
- Set up backups, point-in-time recovery and restore drills.
- Anchor audit-chain heads externally (signed KMS/PKI checkpoints or immutable audit storage); database hash chains alone are not WORM.
- Configure monitoring for RLS/schema readiness, transaction conflicts, task queue age and audit-integrity failures.
- Migrate the remaining Operation, PlanContext and LocalScope stores before claiming system-wide PostgreSQL persistence.
- Complete real checker execution, worker leases/fencing, production signer authority, provider execution/readback, load/chaos/security tests and production acceptance.

No migration or CI test in this repository is evidence of a production deployment or customer-data readiness.
