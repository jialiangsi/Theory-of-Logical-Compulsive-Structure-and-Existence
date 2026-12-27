# PostgreSQL migration audit — 2026-12-26

**Repository:** `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`
**Audited branch snapshot:** `research/ngm-handoff-adversarial-2026-12-24`
**Code/test snapshot:** `330b5e7fed96f0105329dbed81b6c381105d17b33b698c4c0456bf34e0d3d3eb`
**Migration range:** `001`–`053` (53 numbered SQL migrations)
**CI evidence:** [run 51841866906](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51840185292) — PostgreSQL 16 integration **82 passed**; Python 3.11/3.12/3.13 each **863 passed / 6 skipped**; Alpha Compose PostgreSQL acceptance **82 passed**; compileall and JSON syntax checks passed.

This is a structural and high-risk-path audit of the complete numbered migration chain, migration runbook, PostgreSQL store implementations and PostgreSQL integration suite. It is not a claim of formal verification of every SQL statement or a production DBA sign-off.

## 1. Migration inventory

| Range | Migrations | Responsibility |
|---|---|---|
| 001–003 | protocol store; proof revalidation store; runtime-role grants | Tenant-scoped RuleProtocol lifecycle/events, proof plans/tasks/receipts, initial least-privilege runtime role. |
| 004–007 | evidence store/grants; candidate store/grants | Claims, evidence, signed verification receipts, revocations, append-only evidence journal, candidate registry/CAS and immutable candidate identity. |
| 008–013 | rule store/grants; operation store/grants; plan-context store/grants | Signed L0–L4 rules, signed structural operations, ThinkGraph budget/termination/merge context and append-only authority journals. |
| 014–017 | LocalScope store/grants; proof-worker leases/grants | Tenant-bound scope versions, proof lineage/impact, CAS scope head, SKIP LOCKED worker leases, fencing tokens and lease audit. |
| 018–022 | backend registry/grants; rule-expression store/grants; worker lease runtime shape | Signed backend profiles, immutable finite rule expressions, and database constraints on lease owner/expiry/heartbeat shape. |
| 023–026 | OpenDomain run ledger/grants; proof-certificate store/grants | Durable OpenDomain saga state/version/event chain and immutable content-addressed ProofCertificate storage. |
| 027–030 | tenant rate-limit bucket/grants; claim access grants/grants | Atomic tenant/subject/operation rate-limit state and immutable tenant-scoped claim/scope grants with administrative revocation. |
| 031–034 | global token revocation; protocol request snapshot; proof target contract store/grants | Global issuer/JTI revocation registry, immutable SIR/RuleProtocol request snapshots, and signed proof target contracts. |
| 035–038 | ProofCertificate V2; ecological relation artifact store/grants; policy-name correction | V2 certificate compatibility, immutable ecological relation artifacts and tenant audit chain, PostgreSQL policy-name length correction. |
| 039–042 | P_id identity record store/grants; P_id target-contract store/grants | Immutable P_id identity records, signed target contracts and append-only audit events. |
| 043–045 | ecological proof-reference binding V3; exact scope binding; P_id contract scope versions | Typed proof-reference DAG nodes, exact scope digest binding, and immutable target-contract versions across changed scope digests. |
| 046–047 | identity-blocked outcome; proof-revalidation enqueue state | Durable fail-closed P_id outcome and idempotent OpenDomain→proof-revalidation journal handoff. |
| 048–049 | V6 replay input bundle store/grants | Immutable content-addressed V6 replay bundles, tenant RLS, exact digest readback and append-only hash-chained event log. |
| 050 | OpenDomain identity renewal pending | Resumable P_id authority approval lifecycle with `IDENTITY_RENEWAL_PENDING` and controlled return to `PREPARED`. |
| 051 | P_id contract same-scope versions | Allows multiple immutable contracts for the same tenant/scope/participant/scope-digest key while preserving unique immutable `contract_ref` and content digest. |
| 052–053 | EAG-PS proposal batch store and runtime grants | Tenant-bound full Anchor/PredicateCardBatch content-addressed store, unique anchor/scope/universe key, FORCE RLS, immutable batch/event rows and per-tenant hash chain; runtime SELECT/INSERT and column-limited event-head update only. |

## 2. Cross-migration security and integrity observations

### Tenant isolation and runtime privileges

- Tenant-owned stores use row-level security and FORCE RLS; access is evaluated using server-derived tenant context.
- The runtime group role is `NOLOGIN`, `NOSUPERUSER`, `NOBYPASSRLS`; the application login is separate from the migration owner.
- Runtime grants are intentionally narrow: SELECT/INSERT for immutable records, append-only event insertion, and column-limited updates for CAS heads, state/version fields, lease heartbeats and event-head counters.
- Runtime roles are not granted DDL, table ownership, DELETE or TRUNCATE on the durable proof/evidence/identity artifacts.
- Migration 031 is an intentional global exception: issuer/JWT-ID revocation is checked before tenant identity is trusted. Runtime access is read-only; security administration provisions revocations.

### Append-only and replay integrity

- Durable records are protected by immutable-row triggers and content digests.
- Event journals use per-tenant ordering and hash-chain/head checks; database triggers prevent non-monotonic head changes.
- CAS state transitions protect run, candidate, scope, proof task and worker lease state.
- V6 bundles are content-addressed and retrieved by exact task/digest; the bundle store checks tenant/task binding and event-chain integrity.
- P_id target contracts are immutable and exact `contract_ref` lookup is preserved across multiple versions for the same scope digest.

### Migration runner

The migration runbook specifies PostgreSQL 16+, a separate migration-owner login, transaction advisory locking, SHA-256 migration checksums, one transaction for pending migrations, idempotent re-run, and rejection of checksum/history drift. Application startup is read-only and must not apply DDL.

## 3. P_id and OpenDomain lifecycle audit

- Migration 045 permits new signed target contracts when the evidence/object/semantic scope digest changes.
- Migration 046 persists terminal `IDENTITY_BLOCKED` outcomes without candidate generation.
- Migration 050 adds the resumable `IDENTITY_RENEWAL_PENDING` state for authority approval. The application journal preserves the frozen input scope, request/result digests and renewal payload; a newly available exact contract allows recovery to `PREPARED`.
- Migration 051 changes the same-scope contract uniqueness model so multiple immutable contracts can coexist for one scope digest. This is required for renewal/version history and exact historical proof replay; it does not permit mutation of prior contracts.

The current `open_domain.py` path uses `begin_with_scope_snapshot` where available, persisting the immutable input scope snapshot before replay admission. Recovery rejects a mismatched or missing frozen input snapshot for non-terminal runs. This is separate from the later committed result-scope snapshot.

### EAG-PS proposal batch persistence and P_id replay

Migrations 052/053 add the tenant-scoped immutable `lcse_ps_predicate_proposal_batch` store, full Anchor payload, scope/universe digests, a unique (tenant, anchor, scope, universe) index, append-only event/head tables, FORCE RLS, immutability guards and least-privilege runtime grants. The exact batch is content-addressed and the per-tenant event chain is verified on integrity checks.

`PostgresPSPredicateProposalBatchStore` persists/reloads the full Anchor→Proposal→Card batch. The source resolver checks proposal generator/version against the signed P_id target contract, replays by exact digest or unique anchor and fails closed if a conflicting batch is attempted. The PostgreSQL runtime factory verifies that this store shares the same connection factory and tenant context as the P_id record/contract stores. The PostgreSQL integration test `test_postgres_open_domain_executes_three_predicate_deployment_p_id_and_recovers` now exercises a deterministic test proposal provider, batch persistence, independent receipt revalidation with the provider disabled, and durable recovery.

## 4. PostgreSQL integration evidence

The green PostgreSQL 16 job at run 51830942600 reports 82 passing tests across the `tests/nextgen/test_postgres_*.py` suite; the Alpha Compose container independently executes the same 82-test suite. The integration suite includes:
- migration ordering, checksums and idempotent application;
- RLS and cross-tenant access denial;
- append-only/immutability and event-chain integrity;
- P_id identity/contract persistence and renewal, including EAG-PS proposal-batch persistence and providerless independent receipt replay;
- OpenDomain durable run/scope/evidence/candidate/proof stores;
- three-axis object/semantic/evidence reproof;
- SIR P_ID/P_TASK/P_EXEC handoff and PostgreSQL RuleProtocol persistence;
- signed readback, recovery and tenant isolation;
- V6 A/B/C source-task replay, relation-root bundle and exact root readback.

The root relation test intentionally expects INCONCLUSIVE while environment-derivation semantics remain not formalized.

## 5. Explicit limitations and production gates

1. The migration chain is forward-only; no per-migration down scripts or automated rollback protocol are supplied. Production upgrade strategy must be backup/restore or forward-fix, with rehearsed recovery.
2. PostgreSQL hash chains are not WORM by themselves. External signed anchoring (KMS/PKI checkpoint or immutable audit storage) is required.
3. The repository does not prove multi-store atomicity across OpenDomain run journal, proof-revalidation store, V6 bundle store, ecological artifact store and external provider systems. The design relies on idempotent sagas, exact digests, durable state and recovery; crash/failure injection must continue.
4. TLS, connection pooling, network allowlists, statement/idle-transaction timeouts, secret rotation, PITR, backup/restore and DR are deployment responsibilities and are not established by the SQL migrations.
5. Real KMS/HSM custody, production signer authority, a resource-bounded AI semantic proposal provider (the E2E currently uses a deterministic test provider), external provider execution/readback/compensation, load/soak testing and independent security review remain open.
6. The Alpha Compose harness is a test-adapter acceptance environment. It is not a production API service or customer-data deployment.

## 6. Continuation rule

Any migration change must update this audit, `migrations/postgres/README.md`, the engineering unit registry, and the Alpha acceptance suite in the same unit change. Migration numbers must be allocated against the active branch only; do not copy a migration number from an older or side branch.



## 7. Live active-branch migration correction — 2026-12-27 (HEAD 614cfa8)

The prior inventory and migration run evidence above are historical and stop at 053. Rechecking the active research branch tree shows migration files 001–054. The additional file is:

- `054_ps_predicate_proposal_batch_attempt_history.sql`: adjusts the anchor lookup index to permit multiple immutable EAG-PS proposal attempts for one exact anchor while preserving content-addressed batch history. The store resolves a unique anchor by bounded attempt history, prefers the latest complete batch, otherwise retains the best partial, and keeps exact digest lookup deterministic. Ambiguous `get_for_anchor` remains fail-closed.

The current PostgreSQL 16 CI job at run [52025288999](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52025288999) reports 82 passed; Alpha Compose independently reports 82 passed. The active migration runner discovers numbered SQL files, and the integration test applies 052/053/054. This addendum supersedes the older 001–053 inventory for the active branch.

No production migration rollback, backup/restore rehearsal, external WORM audit anchoring, KMS/HSM custody, production TLS or DR sign-off is implied by this test evidence.
