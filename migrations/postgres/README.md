# PostgreSQL migration and runtime-role runbook

This runbook covers PostgreSQL RuleProtocol, proof-revalidation, evidence, candidate-admission, L0-L4 rule, structural operation, PlanContext and LocalScope stores.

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
10. `010_operation_store.sql`: signed structural operation definitions and tenant event journal.
11. `011_operation_runtime_grants.sql`: append-only operation definition permissions.
12. `012_plan_context_store.sql`: signed ThinkGraph budget/termination/merge context.
13. `013_plan_context_runtime_grants.sql`: append-only planning context permissions.
14. `014_local_scope_store.sql`: tenant-bound scope versions, proof lineage, proof impacts and audit journal.
15. `015_local_scope_runtime_grants.sql`: CAS-only scope head and append-only proof/scope grants.
16. `016_proof_worker_leases.sql`: SKIP LOCKED worker leases, monotonic fencing tokens and lease audit chain.
17. `017_proof_worker_lease_runtime_grants.sql`: least-privilege worker lease/renewal permissions.
18. `018_backend_registry_store.sql`: signed backend capability profiles and tenant audit chain.
19. `019_backend_registry_runtime_grants.sql`: append-only backend registry permissions.
20. `020_rule_expression_store.sql`: immutable finite rule expression documents and tenant audit chain.
21. `021_rule_expression_runtime_grants.sql`: append-only rule expression permissions.
22. `022_proof_worker_lease_runtime_shape.sql`: database-enforced non-empty owner and lease-expiry-after-heartbeat constraints, including INSERT.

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

The application login must not own the schema or tables and must not inherit migration-owner privileges. The role receives no DELETE, TRUNCATE, DDL, table ownership, or broad update permission. Updates are column-scoped to protocol/task/candidate/scope-head/worker-lease state fields and per-tenant event-head counters. Audit event tables, evidence records, candidate identity, proof history, plans and receipts are append-only from the runtime role; database triggers enforce immutable bindings and monotonic versions/counters.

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
operation_store = PostgresOperationStore(
    dsn=os.environ["LCSE_DATABASE_URL"],
    tenant_context=authenticated_tenant_ref,
    authority_verifier=operation_authority_verifier,
)
plan_context_store = PostgresPlanContextStore(
    dsn=os.environ["LCSE_DATABASE_URL"],
    tenant_context=authenticated_tenant_ref,
    authority_verifier=plan_context_authority_verifier,
)
local_scope_store = PostgresLocalScopeStore(
    dsn=os.environ["LCSE_DATABASE_URL"],
    tenant_context=authenticated_tenant_ref,
)
backend_registry = PostgresBackendRegistryStore(
    dsn=os.environ["LCSE_DATABASE_URL"],
    tenant_context=authenticated_tenant_ref,
    authority_verifier=backend_authority_verifier,
)
rule_expression_store = PostgresRuleExpressionStore(
    dsn=os.environ["LCSE_DATABASE_URL"],
    tenant_context=authenticated_tenant_ref,
)
proof_store = PostgresProofRevalidationStore(
    dsn=os.environ["LCSE_DATABASE_URL"],
    tenant_context=authenticated_tenant_ref,
    require_worker_lease=True,
)
```

All PostgreSQL stores (RuleProtocol, proof revalidation, evidence, candidate registry, rules, operations, PlanContext, LocalScope, backend profiles and finite rule expressions) default to `initialize_schema=False`: startup performs a read-only check for all required tables, ENABLE/FORCE RLS and the expected PUBLIC tenant policy. It does not run DDL. The tenant context must come from authenticated server state, never from model output or an untrusted request field.

`initialize_schema=True` is an explicit development/test-only escape hatch. Do not enable it in production.

## Operational requirements not covered by these migrations

- Configure TLS, network allowlists, connection pooling, statement/idle-transaction timeouts and secret rotation.
- Set up backups, point-in-time recovery and restore drills.
- Anchor audit-chain heads externally (signed KMS/PKI checkpoints or immutable audit storage); database hash chains alone are not WORM.
- Configure monitoring for RLS/schema readiness, transaction conflicts, task queue age and audit-integrity failures.
- P_id identity records/contracts and the resumable authority-renewal journal state are now present (migrations 039–042 and 050); multiple immutable same-scope contract versions are supported (051). Remaining gaps are production KMS/HSM custody, external execution/readback/compensation provider reconciliation, multi-node failure-injection, external audit-chain anchoring, backup/restore/DR, and a production API deployment factory.
- Complete real checker execution, production signer authority, provider execution/readback, load/chaos/security tests and production acceptance.

No migration or CI test in this repository is evidence of a production deployment or customer-data readiness.


## Additional migrations

23. `023_open_domain_run_ledger.sql`: tenant-scoped durable OpenDomain saga state, monotonic state/version transitions, append-only per-tenant event chain, immutable request identity and append-only payload fields.
24. `024_open_domain_run_runtime_grants.sql`: least-privilege runtime grants for run creation, state/payload CAS advancement and append-only event journaling.
25. `025_proof_certificate_store.sql`: tenant-scoped immutable content-addressed proof certificates, RLS and append-only certificate event chain.
26. `026_proof_certificate_runtime_grants.sql`: least-privilege certificate read/insert and event-chain permissions.
27. `035_proof_certificate_v2_schema.sql`: extend the immutable certificate store's accepted schema versions to v1 and v2 without rewriting existing artifacts.

The OpenDomain run ledger uses server-derived tenant context. `OpenDomainPipeline` persists generated candidates, exact signed evidence bundles, evidence snapshots, admission results, scope plans and completion when a run store is injected. Production composition should use `create_postgres_open_domain_runtime()`, which constructs all four PostgreSQL stores and sets `require_durable_journal=True`. The factory does not execute migrations; migrations remain the responsibility of the separate migration identity.

The proof certificate store is content-addressed by canonical digest and immutable from the runtime role. It stores P(S)/RuleProtocol-aligned certificate DAG artifacts and an append-only audit chain. `ProofRevalidationCheckerExecutor` can be configured with this store to fetch and bind a certificate to the proof record and frozen scope before independent checking. The subprocess adapter receives the verified certificate body over stdin.

Certificate/run payloads may contain sensitive structural, evidence and proof artifacts. Apply encryption at rest, strict tenant isolation, retention/archival, audit-head external anchoring, access logging and data-governance policy. The certificate store does not implement RuleProtocol semantics; unsupported or unavailable rule verification must remain INCONCLUSIVE rather than PASS.


The proof-certificate store is migration 025/026 and is included in `create_postgres_open_domain_runtime()`. The runtime bundle now contains evidence, candidate, local-scope, OpenDomain run-ledger and proof-certificate stores. It still requires the deployment to apply migrations separately and supply a server-derived tenant context plus trusted verifier/signer implementations.


`PostgresEvidenceStore.snapshot_for_scope(claim_id, scope_id)` verifies store integrity and retrieves only the requested claim/scope records and receipts. The bounded finite-rule checker uses this to avoid materializing the entire tenant evidence store, while preserving the same scope projection as the full snapshot.


27. `027_tenant_rate_limit_bucket.sql`: tenant/subject/operation token-bucket state, RLS, immutable bucket identity and monotonic refill timestamp trigger.
28. `028_tenant_rate_limit_runtime_grants.sql`: least-privilege runtime SELECT/INSERT and column-limited UPDATE for token buckets; no DELETE.
29. `029_claim_access_grants.sql`: immutable tenant-scoped claim/scope access grants and append-only revocations, with RLS and lookup index.
30. `030_claim_access_runtime_grants.sql`: read-only runtime access to claim grants and revocations; grant provisioning remains an administrative operation.

The authenticated application composition factory `create_postgres_open_domain_application()` wires the durable NGM runtime, `PostgresClaimAuthorizer`, `PostgresTenantRateLimiter` and `OpenDomainApplicationService` to one ContextVar-backed tenant provider. The application service binds the authenticated tenant before authorization, quota consumption and pipeline execution; it overrides the body request ID with the authenticated idempotency key.

The identity provider verifier is intentionally injected. Production must supply OIDC/JWT signature, issuer, audience, expiry, revocation and token-binding verification. Claim grants are trusted as database-administrator-provisioned immutable records; the runtime role cannot create, modify or revoke grants.


31. `031_global_token_revocation.sql`: immutable global issuer/JTI revocation registry. Runtime has SELECT only; issuer/security administration provisions append-only revocations. The table is global rather than tenant-RLS scoped because issuer + JWT ID is the token's revocation identity and verification occurs before the authenticated tenant is trusted.


32. `032_protocol_request_snapshot.sql`: immutable tenant-scoped RuleProtocol request and SIR JSONB snapshots, canonical request/SIR hashes, unique idempotency key and nonce, RLS, runtime SELECT/INSERT only, and an immutability trigger.


33. `033_proof_target_contract_store.sql`: immutable tenant-scoped signed proof target contracts and append-only event chain.
34. `034_proof_target_contract_runtime_grants.sql`: least-privilege runtime access to target contracts.
35. `035_proof_certificate_v2_schema.sql`: allow certificate v2 payloads while retaining immutable v1 artifacts.
36. `036_ecological_relation_proof_artifact_store.sql`: immutable content-addressed ecological relation proof artifacts, tenant RLS, immutable audit events and monotonic event head.
37. `037_ecological_relation_proof_artifact_runtime_grants.sql`: least-privilege artifact SELECT/INSERT and event-chain grants; no artifact UPDATE/DELETE.

The PostgreSQL proof-revalidation runtime now constructs `PostgresEcologicalRelationProofArtifactStore` by default and injects it into `ProofReplayInputBundleBuilder`. A signed target contract that references an ecological artifact digest must resolve that exact tenant-scoped artifact before a bundle can be constructed. The artifact store is append-only and verifies its event chain at startup; it does not by itself prove the ecological relation. The independent checker still replays the certificate DAG and validates the artifact against the frozen scope/evidence/rule snapshots.

38. `038_ecological_artifact_policy_name.sql`: rename the PostgreSQL-truncated event-head policy identifier to a stable identifier within PostgreSQL's 63-byte limit.


39. 039_ps_identity_record_store.sql: immutable tenant-scoped P_id identity records, participant identity-contract binding, RLS/FORCE RLS, immutable records/events and monotonic per-tenant event-chain head.
40. 040_ps_identity_record_runtime_grants.sql: least-privilege P_id record SELECT/INSERT and event-head column-limited UPDATE; no record UPDATE/DELETE.

The P_id identity-lock service persists the independently checked finite P(S) certificate and Ed25519-signed scope/participant/evidence/rule/language-bound receipt in this store. The runtime can require one identity proof for every declared participant before candidate generation. The PostgreSQL store verifies content-addressed readback and its append-only hash chain; signature verification, trusted evidence projection, authoritative closure-certificate validation and KMS/HSM key custody remain separate requirements.


41. 041_ps_identity_target_contract_store.sql: immutable tenant/scope/participant-keyed identity contracts, content-addressed contract references, RLS/FORCE RLS, append-only event chain and immutable triggers.
42. 042_ps_identity_target_contract_runtime_grants.sql: least-privilege runtime SELECT/INSERT and column-limited event-head updates for identity contracts.

The PostgreSQL open-domain composition root now requires both the P_id result store and the signed identity-contract store when an identity reducer is configured. The deterministic evidence-backed source resolver reads participant contracts from this store, validates their Ed25519 signatures and binds their target extension, semantic language, candidate generator, evidence snapshot, rule snapshot and structural parameters before constructing four-valued finite P(S) inputs.


43. `043_ecological_proof_reference_bindings_v3.sql`: requires artifact-v3 payloads to carry an explicit typed `proof_reference_bindings` array and canonical `required_proof_refs` array. Existing immutable v2 artifacts remain readable for audit but cannot satisfy the v3 admission gate.

Artifact v3 no longer treats required proof references as generic assumptions. Every required proof ref maps to one unique typed node in the relation-root ProofCertificateV2 DAG; each obligation node must consume the mapped proof-reference nodes through actual `input_node_refs`. The relation-root certificate retains the V2 invariant of an empty external `dependency_refs` set. This database constraint validates payload shape only; cryptographic source verification, independent certificate replay and relation semantic formalization remain separate mandatory gates.


44. `044_ecological_proof_reference_scope_binding.sql`: requires artifact-v3 payloads to include a valid exact `scope_snapshot_digest`; typed proof-reference, obligation and root DAG nodes bind that digest separately from the relation-basis digest.


## 045 — P_id identity target-contract scope versions

Adds a generated `scope_digest` column to `lcse_ps_identity_target_contract` and changes its primary key to `(tenant_id, scope_id, target_structure_ref, scope_digest)`. This preserves immutable append-only contract history while allowing a new signed identity-target contract for a changed evidence/object/semantic scope. The globally unique `contract_ref` and content digest remain unchanged; tenant RLS policies are preserved.


## 046 — Durable P_id blocked outcomes

`046_open_domain_identity_blocked_outcome.sql` extends the tenant-scoped OpenDomain run ledger with terminal state `IDENTITY_BLOCKED` and permits only the fail-closed transition `PREPARED → IDENTITY_BLOCKED`. This records a typed P_id non-lock outcome, exact frozen identity evidence snapshot and result digest without generating or admitting candidates. The state remains terminal; RLS, immutable payload guards and the append-only run event chain remain in force.


47. `047_open_domain_revalidation_enqueue_state.sql`: extends the OpenDomain run ledger with `REVALIDATION_ENQUEUED` and the only allowed durable handoff transitions `SCOPE_COMMITTED → REVALIDATION_ENQUEUED → COMPLETED`. The trigger continues to enforce immutable request identity/payload history and monotonic versions; this is the journal acknowledgement for idempotent proof-plan registration in the separate proof-revalidation store.

`create_postgres_open_domain_runtime()` now wires a `PostgresProofRevalidationStore` alongside the run, scope, evidence, candidate and certificate stores. When the scope saga commits, it records the deterministic proof-plan ID/digest in the run journal, idempotently registers the exact plan and immutable proof set in the proof-revalidation store, advances the journal to `REVALIDATION_ENQUEUED`, then marks the run `COMPLETED`. Recovery from `SCOPE_COMMITTED` or `REVALIDATION_ENQUEUED` rebuilds the plan from the frozen scope-plan timestamp and immutable proof history, replays `register_plan()` idempotently, and completes the journal. The worker runtime can be composed separately over the same PostgreSQL database and authenticated tenant context; migrations remain a separate deployment step.


## 048–049 — V6 proof replay input bundle store

48. `048_proof_replay_input_bundle_store.sql`: creates immutable tenant/task-keyed storage for canonical `lcse-proof-replay-input/6` bundles, unique content digests, strict JSON/task/plan/proof/tenant binding checks, FORCE RLS, immutable-row guards and an append-only per-tenant hash-chained audit log.
49. `049_proof_replay_input_bundle_runtime_grants.sql`: grants the runtime role SELECT/INSERT only, plus column-limited event-head updates; bundle and event rows cannot be updated or deleted.

`PostgresProofReplayInputBundleStore` reads bundles back by task ID or exact digest and rehydrates the full typed V6 object before returning it. Its integrity audit verifies bundle digests, tenant/task bindings, event ordering and the audit-chain head. The in-memory store is only a reference/Alpha adapter; durable environments should use the PostgreSQL store or an equivalently protected immutable object store.


## 050 — Resumable P_id identity-contract renewal

`050_open_domain_identity_renewal_pending.sql` adds the durable `IDENTITY_RENEWAL_PENDING` state and the constrained transitions for a P_id authority-approval wait. The journal retains the frozen input scope, renewal request/result digests and versioned payload. The OpenDomain application can resume the same run after the exact target contract becomes available, returning the journal to `PREPARED` before continuing uncovered identity targets. `IDENTITY_BLOCKED` remains a distinct terminal fail-closed outcome.

## 051 — Multiple immutable P_id contracts for the same scope digest

`051_ps_identity_contract_same_scope_versions.sql` changes the P_id target-contract uniqueness key to permit multiple immutable versions for the same tenant/scope/participant/scope-digest tuple. Each contract retains a globally unique immutable `contract_ref` and content digest; exact historical contract lookup remains possible for proof replay. The migration does not update or replace prior contract rows.

## 052–053 — Tenant-scoped EAG-PS predicate proposal batch store

52. `052_ps_predicate_proposal_batch_store.sql`: immutable tenant-scoped content-addressed predicate-card batches, full anchor payload, exact object-universe digest, indexed anchor lookup, FORCE RLS, immutable batch/event guards, monotonic event-head guard and append-only per-tenant hash chain.
53. `053_ps_predicate_proposal_batch_runtime_grants.sql`: runtime SELECT/INSERT only for batch/event rows and column-limited event-head updates; no batch/event UPDATE or DELETE.

`PostgresPSPredicateProposalBatchStore` stores and rehydrates the full typed Anchor→Proposal→Card batch by exact digest, verifies content digests and the event chain, and rejects tenant mismatch. Anchor lookup returns one exact batch or fails closed on ambiguity; it never silently chooses between different proposal batches for the same anchor. `EvidenceBackedPSReductionSourceResolver` can use an injected `PredicateProposalProvider`, but provider proposals must match the signed target contract's generator/version and pass the frozen EAG-PS grammar, schema/constants, anchor, evidence and universe checks. The batch is persisted before P_id projection and reloaded during verification; a subset remains GENERATION_INCOMPLETE and cannot issue a locked identity proof. `create_postgres_open_domain_runtime()` validates that this store shares the same PostgreSQL connection factory and authenticated tenant context as the P_id record/contract stores.

## Current migration audit

The complete numbered chain 001–053 is mapped in [POSTGRES_MIGRATION_AUDIT_2026-12-26.md](../../00_PROJECT_CONTROL/POSTGRES_MIGRATION_AUDIT_2026-12-26.md). The current green evidence is CI run 51830942600: PostgreSQL 16 integration 82 passed and the Alpha Compose container independently passed the same 82 tests. This is integration evidence, not a substitute for production DBA sign-off, forward-upgrade rehearsal, backup/restore, external audit anchoring or KMS/HSM validation.



## 054 — EAG-PS predicate proposal batch attempt history

`054_ps_predicate_proposal_batch_attempt_history.sql` adjusts the anchor lookup index to support multiple immutable proposal attempts for the same tenant/scope/precision/evidence/rule/generator anchor. The store retains each batch by its exact content digest; anchor resolution can select the newest complete attempt, otherwise the best partial attempt under the bounded retry policy. Exact digest lookup remains deterministic, while ambiguous generic anchor lookup remains fail-closed. The PostgreSQL 16 integration suite executes migrations 052, 053 and 054 and covers same-anchor multi-attempt history.

The migration runner discovers numbered SQL migrations from the active branch. Migration 054 is present and included in the current test chain; the older 001–053 audit reference below is superseded by the live audit addendum.

## Current migration audit — live branch correction

The current active-branch inventory is 001–054. See the 2026-12-27 live audit addendum in `00_PROJECT_CONTROL/POSTGRES_MIGRATION_AUDIT_2026-12-26.md`. Current CI evidence: [52025288999](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52025288999), PostgreSQL 16 integration 82 passed and Alpha Compose 82 passed. This is CI integration evidence, not production DBA sign-off or proof of backup/restore and DR readiness.
