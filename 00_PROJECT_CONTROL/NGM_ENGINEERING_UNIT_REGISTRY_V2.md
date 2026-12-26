# NGM Engineering Unit Registry V2

**Authority snapshot:** 2026-12-26 (UTC+8)
**Repository:** `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`
**Active branch:** `research/ngm-handoff-adversarial-2026-12-24`
**Last green code/test HEAD:** `330b5e7fed96f0105329dbed81b6c381105d17b33b698c4c0456bf34e0d3d3eb`
**Last green CI:** [run 51841866906](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51840185292) — Python 3.11/3.12/3.13 each **863 passed / 6 skipped**, PostgreSQL 16 **82 passed**, compileall and JSON syntax checks passed, Alpha Compose PostgreSQL acceptance container passed 82 tests; compileall and JSON syntax checks passed.
**Current continuation authority:** [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md). The 863-test Python matrix includes the relation-gate fail-closed guard, no-candidate gate ordering, retryable SEARCH_INCOMPLETE handling, EAG-PS compiler/proposal adapter tests, and actual PostgreSQL OpenDomainPipeline relation closure; the PostgreSQL suite and full Compose acceptance each pass 82 tests.

This registry is the unit-level source for engineering continuation and final assembly. Unit completion means implementation + test evidence + acceptance boundary, not merely a design document.

## 1. Theory and engineering invariants

Keep these layers distinct:

1. 《逻辑迫使性结构存在论》 — ontological/theoretical basis.
2. 《逻辑迫使性结构还原体系》 — unified underlying meta-logical reduction and admissibility basis.
3. 《逻辑结构运算体系》 — full structural computation: identity, relation, constraints, operation, transformation, evolution, target correspondence and verification.
4. NGM middleware — a software realization of selected mechanisms, not the whole theory.

The seven-part core deconstruction remains the theory outline; Part 1 contains deconstructions 1–8, and Part 7 is the further argument for uniqueness/completeness/determinacy/minimality, not a seventh numbered deconstruction.

Engineering invariants:
- Keep (P(S)), (P_{id}(S)), (P_{task}(S,Goal,C)), (P_{exec}(S,O,C)), and (R(S_n)) distinct. (P_{id}) is not the whole of (P(S)), and RuleProtocol is not the whole SIR.
- A P_id witness does not establish P_task or P_exec. A relation precondition/witness does not establish relation semantics.
- UNKNOWN, CONFLICT, OUT_OF_SCOPE, INCONCLUSIVE, SEARCH_INCOMPLETE and RESOURCE_LIMIT are not PASS.
- Local completeness is completeness only within the declared object/semantic/evidence boundary; never claim global open-world completeness from a finite snapshot.
- Environment-derivation relation semantics remain NOT FORMALIZED. Public root admission must remain INCONCLUSIVE until the semantics are independently formalized and adversarially verified.
- The simulation Alpha and test providers do not establish real-world external execution, production KMS/HSM trust or Production GA.

## 2. Unit status matrix

| Unit | Engineering unit | Current status | Acceptance boundary / dependency |
|---|---|---|---|
| U00 | Theory/source baseline | RESTORED; SEMANTIC AUTHORITY | The theory documents govern meanings and distinctions; they are not executable proof or production evidence. |
| U01 | General P(S) structural identity operator | PARTIAL / BOUNDED REALIZATION | P_id is implemented as a bounded identity layer, not the general P(S) operator. EAG-PS v0.2 candidate enumeration remains a finite typed grammar (EXISTS/EQ/NE) over declared schema/constants, with completeness only inside the frozen grammar/budget. U21 proposal batches now persist and replay through the P_id source/projector path, but generalized P(S), broader atom grammar, production semantic discovery and verified composition with task/operation/relation constraints remain incomplete. Depends on U02–U05, U08–U10, U13–U15 and U21. |
| U02 | P_id evidence-backed identity reduction | IMPLEMENTED BOUNDED PATH; CI VERIFIED | Finite candidate projection, source evidence snapshot, typed certificate/receipt, target contract, approval request/approval and exact historical contract lookup. Bounded by declared scope, candidate language, evidence/rule snapshot and resource budget. |
| U03 | P_task task-goal constraint | TYPED AND BOUND IN OPEN-DOMAIN SIR | OpenDomain SIR requires P_TASK and binds its owner to the claim/goal reference. Broader task/relation semantics remain distinct from this typed protocol binding. |
| U04 | P_exec operation/environment constraint | TYPED AND OPERATION-BOUND; REAL PROVIDER OPEN | OpenDomain SIR and SIR→RuleProtocol projection require P_EXEC and bind it to a ThinkGraph operation. Actual production evaluation/execution must be supplied by trusted external providers. |
| U05 | Three-axis OpenDomain scope and local closure | IMPLEMENTED BOUNDED PATH; THREE AXES REPROVED | Object, semantic and evidence projections; immutable snapshots; ScopeExpansionDelta; each axis independently changes its digest and triggers P_id reproof. This is local closure, not global closure. |
| U06 | Durable OpenDomain run journal and P_id renewal recovery | IMPLEMENTED BOUNDED PATH; CI VERIFIED | Frozen input scope is durably journaled before admission; P_id renewal uses IDENTITY_RENEWAL_PENDING, preserves the request/result/scope and resumes to PREPARED after exact contract availability/approval. Migration 050. |
| U07 | Evidence store, projection and revocation | CORE STORES IMPLEMENTED; LIFECYCLE HARDENING OPEN | Signed evidence receipts, evidence-domain projection, PostgreSQL persistence/RLS and revocation-aware checks exist. Revocation races, retention, key rotation and long-term recovery still need operational testing. |
| U08 | Candidate generation, admission and selection | IMPLEMENTED BOUNDED PATH; CI VERIFIED | OpenDomain app path covers candidate generation, identity gate, admission, trusted SIR construction and protocol handoff. The P_id source resolver can now consume persisted EAG-PS proposal batches; candidate validation and EAG-PS finite confirmation remain separate. EAG-PS v0.2 only proves completeness/minimum within its frozen EXISTS/EQ/NE grammar, schema/constants, evidence projection and resource bounds. A production semantic provider, arbitrary semantic coverage and search completeness remain open. |
| U09 | Ecological relation artifacts and semantic status | STRUCTURAL ARTIFACTS IMPLEMENTED; SEMANTICS NOT FORMALIZED | Typed relation artifacts, proof references, witness obligations and transitive source closure exist. Public relation conclusion stays INCONCLUSIVE until formalization. |
| U10 | V6 replay bundle and source/root contract separation | IMPLEMENTED; CI VERIFIED | Source historical target contract and relation-root expanded target contract are distinct. Local-proof attestation schema v3 binds the exact source-task revalidation scope. Legacy P_id attestation hydration remains compatible. |
| U11 | PostgreSQL durable stores, migrations and RLS | IMPLEMENTED CORE; CI VERIFIED | Migrations 001–053, tenant RLS/FORCE RLS, constrained grants, immutable stores/event ledgers and 82 PostgreSQL integration tests. Upgrade/rollback and disaster-recovery drills remain open. |
| U12 | Ecological admission coordinator and root readback | ACTUAL POSTGRES OPEN DOMAIN PIPELINE + A/B/C V6 ROOT + AUTHENTICATED HANDOFF GATE INTEGRATED; CI VERIFIED | A single relation-bearing PostgreSQL request uses `create_postgres_open_domain_runtime` and the actual `OpenDomainPipeline`; the authenticated OpenDomainApplicationService runs P_id identity reduction, the real ecological coordinator, A/B/C V6 source replay, root subprocess/readback and final handoff gate. Coordinator status remains INCONCLUSIVE (OpenDomain relation_value UNKNOWN); OpenDomainProtocolApplicationService rejects before candidate selection/SIR/RuleProtocol. Candidate/evidence/formal adapters are deterministic test fixtures, not production providers. |
| U13 | SIR/DSL/backend and protocol projection | IMPLEMENTED BOUNDED PATH; CI VERIFIED | SIR compiler includes distinct P_ID/P_TASK/P_EXEC; OpenDomain builder enforces all three and owner bindings; protocol projection independently requires P_ID/P_TASK/P_EXEC and validates P_ID target/P_EXEC operation binding. Backend/semantic preservation is bounded to declared profiles. |
| U14 | RuleProtocol governance and execution lifecycle | REFERENCE LIFECYCLE IMPLEMENTED; PRODUCTION PROVIDERS OPEN | Durable protocol request/state/readback/compensation interfaces and PostgreSQL persistence exist. Current acceptance uses simulated/test providers; no real domain execution/readback/compensation adapter is accepted. |
| U15 | ThinkGraph planning and resource budgets | IMPLEMENTED CORE; END-TO-END DEADLINE AUDIT OPEN | DAG planning, operation contracts, iteration/node/cost/parallelism budgets and termination contracts exist. Dedicated proof that plan-level wall-clock budget is enforced across all execution stages remains open. |
| U16 | OIDC/JWKS, authorization and tenant security | IMPLEMENTED RESEARCH PATH; PRODUCTION KEY OPS OPEN | Signature/issuer/audience/expiry/tenant checks, constrained JWKS retrieval, PostgreSQL authorization and rate limiting exist. Production issuer governance, key rotation, incident revocation and independent security review remain open. |
| U17 | Independent proof worker isolation | RESOURCE-BOUNDED SUBPROCESS IMPLEMENTED; OS SANDBOX OPEN | Proof checker and EAG-PS proposal adapters apply CPU/memory/file/process/output/time limits, clean environment and process-group termination. These remain POSIX process limits, not OS/container sandboxing. Network namespace, seccomp and filesystem policy must be supplied/validated at deployment. |
| U18 | API and application lifecycle | API COMPONENTS IMPLEMENTED; SERVICE DEPLOYMENT OPEN | FastAPI factory, auth handoff, body-size limits, rate limiting and application services exist. No production ASGI factory/configuration, graceful shutdown, observability or real provider wiring is accepted. |
| U19 | Alpha deployment unit | POSTGRES ACCEPTANCE HARNESS IMPLEMENTED; API DEPLOYMENT NOT YET | `deploy/alpha` contains Dockerfile + Compose stack. CI run 51840185292 built and executed the stack; all 82 PostgreSQL tests passed inside the non-root, read-only acceptance container. It is a test-adapter harness, not a user-facing API service. |
| U20 | Production operations/release | NOT ACCEPTED | Real KMS/HSM, provider implementations, TLS ingress, secrets, observability/SLOs, load/soak/security tests, backup/restore, DR, signed release provenance and support runbooks remain open. |
| U21 | EAG-PS semantic predicate proposal bridge | BOUNDED COMPILER + P_id SOURCE/PROJECTOR + POSTGRES DURABLE STORE + RESOURCE-BOUNDED SUBPROCESS ADAPTER + E2E VERIFIED; PRODUCTION PROVIDER/REFRESH POLICY OPEN | Tenant/scope/precision/evidence/universe-bound Anchor and full PredicateCardBatch are persisted by migration 052/053 in an immutable RLS-protected content-addressed store with unique anchor key and hash-chained events. EvidenceBackedPSReductionSourceResolver validates proposal generator/version against the signed P_id target contract, persists the batch, and replays it without the original provider. SnapshotPSReductionProjector and PSIdentityReductionService reconstruct the same generation for independent receipt verification. PostgreSQL OpenDomain runtime validates and exposes the store; a deterministic-provider PG E2E covers persistence, providerless revalidation and recovery. Still limited to EXISTS/EQ/NE; a POSIX subprocess proposal adapter enforces CPU, address-space, file, process, input/output and wall-clock limits, strict JSON and clean allowlisted environment, but is not yet wired behind an approved production provider configuration. Partial batch refresh/supersession is open. No generalized P(S). Formalization is not truth/necessity proof. |
| U22 | P_id semantic-search incomplete outcomes and OpenDomain retry | IMPLEMENTED; CI VERIFIED | Subprocess worker failures before a proposal batch is persisted map to P_id INCONCLUSIVE/SEARCH_INCOMPLETE. OpenDomain returns IDENTITY_SEARCH_INCOMPLETE_RETRYABLE and leaves the exact durable journal PREPARED, allowing same frozen request/scope retry. A partial persisted batch remains BOUNDED_ONLY/SEARCH_INCOMPLETE and is not auto-overwritten. Explicit partial-batch refresh/supersession is open. |
| U23 | Authenticated protocol handoff API | IMPLEMENTED + CI VERIFIED; NOT DEPLOYED | Optional `/v1/open-domain/protocol-handoffs` route requires the same underlying OpenDomain application service and a mandatory separate protocol readiness probe. Maps relation-gate non-PASS to HTTP 409 and retryable SEARCH_INCOMPLETE to HTTP 503 with Retry-After. |

## 3. Verified integration paths

### 3.1 OpenDomain application → P_id → SIR → RuleProtocol → readback

The PostgreSQL integration test `test_postgres_open_domain_executes_three_predicate_deployment_p_id_and_recovers` covers the authenticated OpenDomain application path, P_id reduction/approval renewal, SIR P_ID/P_TASK/P_EXEC, PostgreSQL RuleProtocol persistence, simulated execution/readback, recovery and tenant isolation. It independently expands/reproves the object, semantic and evidence axes.

### 3.2 A/B/C V6 source DAG → relation root → exact root readback

The PostgreSQL integration test `test_postgres_ecological_v6_source_dag_root_readback_end_to_end` covers the durable V6 bundle store, A/B/C source task replay, relation-root bundle, subprocess checker and exact root readback. Source tasks can PASS; the root relation remains INCONCLUSIVE while environment-derivation semantics are not formalized.

U12 now joins the real PostgreSQL A/B/C/root coordinator output to the authenticated application/handoff boundary through the actual `create_postgres_open_domain_runtime` and `OpenDomainPipeline`, not a thin pipeline adapter. P_id identity reduction, relation coordinator, root subprocess/readback and final gate run in one request. The coordinator remains INCONCLUSIVE and the OpenDomain relation value UNKNOWN; the protocol handoff rejects before candidate selection, SIR and RuleProtocol. Test candidate/evidence/formal providers remain deterministic adapters. The handoff guard enforces relation_value NOT_REQUIRED or SATISFIED before SIR build.

### 3.3 EAG-PS semantic proposal → finite formal confirmation boundary

`eag_ps_discovery.py` implements tenant-bound Anchor, untrusted PredicateProposal, typed PredicateCard, full-anchor content-addressed batch and frozen-grammar compilation. `PostgresPSPredicateProposalBatchStore` persists and rehydrates the exact batch with FORCE RLS, a unique tenant/anchor/scope/universe key, immutable batch/event rows, least-privilege runtime grants and a per-tenant hash chain (migrations 052/053). `EvidenceBackedPSReductionSourceResolver` checks proposal generator/version against the signed P_id target contract, stores the batch and retrieves it by exact digest/unique anchor; a providerless replay uses the stored batch. `SnapshotPSReductionProjector` and `PSIdentityReductionService` reproduce the exact generation and bind batch digest/precision into the projection. `PostgresOpenDomainRuntime` verifies the store shares the P_id database and tenant context. Seven compiler tests, two resolver/replay tests, five PostgreSQL store tests and the PostgreSQL three-predicate P_id E2E cover the path. The E2E provider is deterministic test infrastructure, not a production AI semantic provider; grammar remains EXISTS/EQ/NE and U21 is still partial.

## 4. Final assembly manifest

The final release must be assembled by unit ID, not by recollection of modules.

### Alpha acceptance harness
Required: U00–U22, with U09 explicitly INCONCLUSIVE where relation semantics are unformalized, U14 explicitly using simulated providers, and U21 using the deterministic test proposal provider. U19 supplies the reproducible PostgreSQL acceptance environment. The harness must not be described as a deployed production API.

### Production release
Required: U00–U22 with no unresolved correctness/security-critical status, and U21 with a trusted resource-bounded production semantic proposal provider, explicit partial-batch refresh/supersession and formally versioned/independently checked grammar. The P_id source/projector integration and durable PostgreSQL batch replay are already implemented. In addition:
- Real validation, authorization, execution, reconciliation, readback and compensation providers.
- Production KMS/HSM, public-key trust distribution, rotation and revocation.
- Network/seccomp/filesystem worker sandbox.
- TLS ingress, secret management, API lifecycle and tenant quotas.
- Upgrade/rollback, backup/restore and disaster-recovery rehearsal.
- Metrics/traces/logs, SLOs, alerting, incident response and runbooks.
- Concurrency/load/soak/failure-injection and independent security review.
- Reproducible signed package/release provenance.

## 5. Change protocol

Every engineering change records:
- Unit ID(s) changed.
- Exact files and public interfaces changed.
- Schema/migration/protocol compatibility impact.
- Positive, negative, adversarial and recovery tests.
- Exact commit SHA and green CI run.
- Documentation and dependency registry updates.

Cross-unit changes list all affected units. Never port an entire research branch when only one unit is required; resolve migration numbering against the active branch and preserve unrelated current-line behavior.



## Authoritative continuation addendum — 2026-12-27

This V2 registry is retained for history. Its active-branch/HEAD snapshot and several unit statuses are stale. The authoritative plan and fact baseline from the 2026-12-27 continuation are in `NGM_PRODUCTION_RELEASE_MASTER_PLAN_V1.md`. Re-query live GitHub API on every resume; never use the snapshot below as current branch truth.
