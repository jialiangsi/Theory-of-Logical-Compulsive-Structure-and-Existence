# NGM engineering fact baseline — 2026-12-26

**Authority:** live active-branch code, commit ancestry, repository API metadata, and Actions runs. This baseline supersedes older README/status/checkpoint/registry statements wherever they conflict. It does not claim a line-by-line audit of every source file.

**Latest verified code/test checkpoint (2026-12-26):** HEAD `330b5e7fed96f0105329dbed81b6c381105d17b33b698c4c0456bf34e0d3d3eb`; CI [run 51841866906](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51840185292) fully green: Python 3.11/3.12/3.13 each **863 passed / 6 skipped**, PostgreSQL 16 **82 passed**, Alpha Compose acceptance container **82 passed**, compileall and JSON syntax checks passed. Repository API `pushed_at` observed with this HEAD: `2026-12-25T20:13:50Z` (refresh live API on resume). U12 now passes the actual PostgreSQL OpenDomainRuntime/OpenDomainPipeline integration: authenticated request → P_id identity reduction → A/B/C V6 source replay → relation root subprocess/readback → final handoff gate. Root remains INCONCLUSIVE/UNKNOWN and is rejected before SIR/RuleProtocol; candidate/evidence/formal adapters are deterministic test providers.

## 1. Repository and verified continuation point

- Sole authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`.
- Active NGM branch: `research/ngm-handoff-adversarial-2026-12-24`.
- Last green code/test HEAD: `39666b902f9f0271abe6c9fa22c7373900fd3fff003139a2128e902521b02f32`.
- Last green CI: [run 51840185292](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51840185292).
  - Python 3.11: 858 passed / 6 skipped.
  - Python 3.12: 858 passed / 6 skipped.
  - Python 3.13: 858 passed / 6 skipped.
  - PostgreSQL 16: 82 passed.
  - Alpha Compose acceptance container: 82 passed.
  - compileall and JSON syntax checks passed.
  - Alpha Compose PostgreSQL acceptance container: 82 passed.
- The six Python-matrix skips are PostgreSQL-specific tests not installed in that matrix; the dedicated PostgreSQL job and Alpha container execute them.
- Current `main` SHA at last refresh: `7af0a14e22f110d2ef49800db4b28fdeefcee743a8ecf1e810d51c77d22ff92a`. NGM research work remains on the active research branch and is not merged to main.
- Repository API `pushed_at` observed with the latest green code HEAD was `2026-12-25T19:59:58Z`; subsequent documentation commits update the repository timestamp. Always refresh the live branch ref and repository metadata before using this snapshot as a current SHA.
- The old `LCSE_Middleware_V5.0_GA_BASELINE_CANDIDATE_DEV_0.17.0` is a historical Middleware Engineering V2.0 reference, not the active NGM mainline.
- Only this authorized repository is used. The two excluded repositories remain untouched.

## 2. Theory and semantic constraints

The implementation hierarchy remains:

1. 《逻辑迫使性结构存在论》 — ontological/theoretical basis.
2. 《逻辑迫使性结构还原体系》 — unified underlying meta-logical reduction and admissibility basis.
3. 《逻辑结构运算体系》 — complete structural computation: identity, relations, constraints, operations, transformation, evolution, target correspondence, result verification and feedback.
4. NGM middleware — software realization of selected mechanisms, not the whole theory.

The seven-part core essence deconstruction remains the controlling theory outline. Part 1 contains deconstructions 1–8; Part 7 is the further argument for uniqueness, completeness, determinacy and minimality, not a seventh numbered deconstruction. Structural reduction is a mechanism within full structural computation. P(S) is not the entire structural-restoration system.

Preserve the following distinctions:
- (P(S)), (P_{id}(S)), (P_{task}(S,Goal,C)), (P_{exec}(S,O,C)), and multi-structure relation constraints (R(S_n)) are separate roles.
- P_id is an identity layer, not the whole P(S). A P_id receipt cannot establish P_task, P_exec or ecological relation semantics.
- SIR is the structural/operation semantic representation. RuleProtocol governs a concrete request and execution lifecycle; it is not a substitute for the whole SIR.
- UNKNOWN, CONFLICT, OUT_OF_SCOPE, INCONCLUSIVE, SEARCH_INCOMPLETE and RESOURCE_LIMIT are explicit non-PASS outcomes.
- Completeness is local to the declared object/semantic/evidence boundary. Never infer global open-world completeness from a finite snapshot.
- Environment-derivation relation semantics remain NOT FORMALIZED. Public relation/root admission must remain INCONCLUSIVE until independently formalized and adversarially verified.

## 3. Verified engineering progress at last green code HEAD

### 3.1 P_id and identity authority

Implemented and tested:
- Evidence-backed finite candidate projection and P_id reduction, with typed ProofCertificateV2 leaf, signed identity receipt and durable identity record.
- Signed target contracts bound to tenant, participant, scope, candidate language, evidence/rule snapshots and structural parameters.
- Versioned authority approval request/approval and resumable `IDENTITY_RENEWAL_PENDING → PREPARED` run lifecycle. `IDENTITY_BLOCKED` remains a distinct terminal fail-closed outcome.
- Exact historical contract reference resolution.
- Migration 051 allows multiple immutable target-contract versions for the same scope digest without mutating old contract rows.
- The reducer remains bounded by declared scope, candidate language, evidence/rule snapshot and resource budget. It does not prove unrestricted global P(S).
- The current `eag_ps.py` v0.2 finite enumerator generates only `EXISTS`, `EQ` and `NE` atoms over declared typed schema fields/constants. It can certify generation completeness and minimum only inside that frozen grammar/schema/constants/budget; it explicitly returns incomplete/budget/evidence outcomes otherwise.
- U21 is now integrated with `EvidenceBackedPSReductionSourceResolver`, `SnapshotPSReductionProjector`, P_id producer/verifier replay and `PostgresOpenDomainRuntime`. The optional `PredicateProposalProvider` output must match the signed target contract's generator/version and is formalized only inside the frozen grammar/schema/constants/evidence/universe. A tenant-bound `PredicateCardBatchV1` stores the full anchor and cards in `PostgresPSPredicateProposalBatchStore`; migration 052/053 provides FORCE RLS, immutable batch/event rows, a unique tenant+anchor+scope+universe key, least-privilege runtime grants and a per-tenant hash-chained event ledger. The exact batch is replayed by digest or unique anchor lookup, including when the original proposal provider is offline. The PostgreSQL P_id E2E test uses a deterministic test provider and verifies batch persistence, independent receipt revalidation and recovery. This is still a bounded proposal bridge: a resource-bounded POSIX subprocess proposal adapter now exists (`SubprocessPredicateProposalProvider`: CPU/address-space/file/process/output/input/time limits, strict JSON, clean allowlisted environment and process-group kill) with 9 adapter tests; it is not yet wired as an approved production semantic provider. Provider execution failures map to P_id INCONCLUSIVE/SEARCH_INCOMPLETE; OpenDomain preserves PREPARED and allows same frozen request/scope retry. Partial persisted batches remain BOUNDED_ONLY/SEARCH_INCOMPLETE and are not silently replaced. Explicit partial-batch refresh/supersession is still open. No expanded relational/temporal/state grammar or global open-world P(S) proof exists. See [EAG_PS_DISCOVERY_BRIDGE_AUDIT_2026-12-26.md](EAG_PS_DISCOVERY_BRIDGE_AUDIT_2026-12-26.md).
- `SubprocessCandidateGenerator` is a proposal adapter: its output remains `PROPOSED_UNVERIFIED` and is not promoted to a formal predicate without typed candidate, provenance, evidence, scope, and independent confirmation.
- Therefore the general P(S) operator, richer atomic grammar and composition, open-domain semantic discovery completeness, equivalence/alias handling, and the end-to-end bridge from discovery proposals to a certified expanded P(S) remain PARTIAL. P_id's three-axis runtime closure is a bounded local mechanism, not unrestricted ontology closure.

Primary code: `ps_identity.py`, `ps_identity_sources.py`, `eag_ps_discovery.py`, `subprocess_predicate_proposal_provider.py`, `postgres_ps_identity_contract_store.py`, `postgres_ps_predicate_proposal_batch_store.py`, `postgres_open_domain_runtime.py`, `open_domain.py`. Migrations 039–042, 045, 050–053.

### 3.2 OpenDomain three-axis closure and durable recovery

Implemented and PostgreSQL-tested:
- Immutable object, semantic and evidence projections.
- ScopeExpansionDelta and versioned scope-head CAS.
- Independent object-axis, semantic-axis and evidence-axis expansions each change only the intended projection digest and trigger P_id reproof.
- Frozen input scope snapshot is persisted in the run journal before replay admission; lookup by exact snapshot digest works before result-scope commit.
- Recovery validates the frozen scope and rejects mismatched/missing input snapshots for active runs.
- P_id renewal pending state preserves the request/result/scope and resumes only after exact contract availability/approval.

Primary code: `open_domain_scope.py`, `open_domain.py`, `postgres_open_domain_run_store.py`, `postgres_locality_store.py`. Migrations 014–015, 023–024, 046–047, 050.

### 3.3 P_id / P_task / P_exec typed SIR separation

Implemented and CI-verified:
- OpenDomain SIR assembly requires all three typed constraint kinds: P_ID, P_TASK and P_EXEC.
- P_ID owner is bound to the exact target structure.
- P_TASK owner is bound to the task/claim goal reference.
- P_EXEC owner is bound to a ThinkGraph operation reference.
- SIR→RuleProtocol projection independently requires P_ID/P_TASK/P_EXEC, checks P_ID target binding and P_EXEC operation binding, and preserves distinct core/task/execution scopes.
- The Alpha identity/protocol example binds all three roles.
- The P_EXEC formal constraint is now present and operation-bound. Its production evaluation and side-effect enforcement still depend on trusted external protocol providers.

Primary code: `open_domain_sir_builder.py`, `sir_v2_protocol.py`, `proof_checker_worker.py`, `open_domain_protocol_application.py`, `protocol_coordinator.py`. Tests include `test_sir_v2_compiler.py`, `test_sir_v2_protocol.py`, `test_postgres_migrations.py`, and the Alpha example tests.

### 3.4 V6 source/root replay closure

Implemented and PostgreSQL-tested:
- V6 source historical target contract and relation-root expanded target contract are separate.
- Local-proof ecological attestation schema v3 includes the exact source-task revalidation scope separately from the historical source scope snapshot.
- Source receipts are verified against the exact source bundle plan scope, not by substituting the root bundle scope.
- Legacy P_id attestations that omit the optional source revalidation scope remain hydratable.
- A/B/C source proof DAG uses real Ed25519 P_id receipts and independent subprocess source workers; source tasks require PASS and exact V6 bundle digest echo.
- PostgreSQL Bundle Store, admission coordinator, root subprocess and exact root bundle readback are tested.
- The root relation remains INCONCLUSIVE while environment-derivation semantics are unformalized. This is expected and correct.

Primary code: `proof_replay_bundle.py`, `ecological_proof_reference_attestations.py`, `ecological_proof_reference_provider.py`, `ecological_relation_admission_coordinator.py`, `ecological_relation_replay_service.py`, `proof_checker_worker.py`. Migrations 036–038, 043–044, 048–049.

### 3.5 PostgreSQL and RuleProtocol application path

The PostgreSQL OpenDomain integration test covers authenticated application execution, P_id reduction/renewal, trusted SIR construction, P_ID/P_TASK/P_EXEC RuleProtocol request persistence, simulated protocol execution/readback, recovery, tenant isolation and three-axis reproof. The separate PostgreSQL ecological V6 test covers A/B/C source DAG and root readback.

U12 now passes a single PostgreSQL relation-bearing request through the actual `create_postgres_open_domain_runtime` composition and `OpenDomainPipeline`, not a thin pipeline adapter. The authenticated OpenDomainApplicationService runs P_id identity reduction, invokes the real EcologicalRelationAdmissionCoordinator, replays A/B/C V6 source tasks, builds/replays the root bundle and performs exact root readback. The coordinator status remains INCONCLUSIVE while environment-derivation semantics are unformalized; OpenDomain projects this to relation_value UNKNOWN and OpenDomainProtocolApplicationService rejects it before candidate selection, SIR construction or RuleProtocol handoff. Candidate/evidence/formal providers in this test are deterministic test adapters, not production providers. The handoff permits only relation_value NOT_REQUIRED or SATISFIED; four-valued evidence TRUE is not a relation-gate success token, and FALSE, UNKNOWN, CONFLICT, INCONCLUSIVE and invalid values fail before SIR construction. Regression tests cover no-candidate blocked results, all four non-PASS outcomes, SEARCH_INCOMPLETE retry and the satisfied path. See [OPEN_DOMAIN_PROTOCOL_RELATION_GATE_AUDIT_2026-12-26.md](OPEN_DOMAIN_PROTOCOL_RELATION_GATE_AUDIT_2026-12-26.md).

### 3.6 Alpha acceptance harness

Added:
- `deploy/alpha/Dockerfile`
- `deploy/alpha/compose.yaml`
- `deploy/alpha/README.md`
- root `.dockerignore`
- CI Compose configuration and image-build validation; the newest workflow revision executes the complete PostgreSQL test suite inside the Compose acceptance container.

The harness uses PostgreSQL 16 and test/simulation adapters. CI run 51840185292 executed the complete Compose stack and passed all 82 PostgreSQL integration tests inside the container. It is not a deployed FastAPI service and does not provide production external providers, production key custody or customer-data readiness.

## 4. PostgreSQL migration and security baseline

- Numbered migrations: 001–053.
- The migration chain covers RuleProtocol, proof revalidation, evidence, candidates, rules, operations, PlanContext, LocalScope, worker leases, backend/rule registries, OpenDomain run ledger, certificates, tenant rate limiting, claim access, global token revocation, proof target contracts, ecological artifacts, P_id records/contracts, V6 bundle store, identity renewal and same-scope contract versions.
- Tenant-owned stores use RLS/FORCE RLS and least-privilege runtime grants. Migration 031 is intentionally global for issuer/JWT-ID revocation and is runtime read-only.
- Immutable records, CAS state transitions, per-tenant event chains and constrained event-head updates are present.
- Migration runner uses advisory locking, checksums and forward-only idempotent application. The application runtime does not run DDL.
- The detailed 001–053 mapping is in [POSTGRES_MIGRATION_AUDIT_2026-12-26.md](POSTGRES_MIGRATION_AUDIT_2026-12-26.md); operational details are in [migrations/postgres/README.md](../../migrations/postgres/README.md).

The PostgreSQL integration tests do not establish multi-store ACID atomicity, external WORM anchoring, production backup/restore, DR or DBA sign-off.

## 5. Security/runtime audit observations

Implemented research components:
- OIDC/JWKS signature/issuer/audience/expiry/tenant checks, constrained JWKS HTTP retrieval and token revocation.
- PostgreSQL claim authorization and tenant rate limiting.
- Request-body limits and fail-closed application service behavior.
- Independent checker subprocess and EAG-PS semantic proposal subprocess adapters with bounded CPU, memory, process/file descriptors, output, time, clean environment and process-group termination. The proposal adapter is not a container/OS sandbox; network namespace/seccomp/filesystem isolation remains deployment work.
- ThinkGraph DAG, operation contracts, cost/node/iteration/parallelism budgets and termination contracts.
- RuleProtocol durable lifecycle and interfaces for validation, authorization, execution, reconciliation, readback and compensation.

Still open for production:
- Real KMS/HSM key custody, rotation, trust distribution and external audit anchoring.
- Network namespace/seccomp/filesystem sandbox policy for checker workers.
- A dedicated end-to-end test of plan-level wall-clock deadline enforcement across every stage.
- Real provider implementations for P_EXEC validation, authorization, idempotent external execution, reconciliation, semantic readback and compensation.
- Production ASGI factory, ingress/TLS, graceful shutdown, observability, SLOs, load/soak/failure-injection and security review.

## 6. Audit coverage boundary

The 53 migration files and PostgreSQL runbook have been mapped and their high-risk RLS/grant/immutability/event-chain patterns reviewed. The audit has also read the critical P_id/OpenDomain/V6/SIR/RuleProtocol/PostgreSQL/Auth/JWKS/API/worker/ThinkGraph composition paths and the relevant integration tests.

At the audited code HEAD 39666b9, the recursive repository tree contains 387 paths (368 blobs), including 119 `src/lcse_nextgen` source files, 84 `tests/nextgen` test files and 53 PostgreSQL SQL migrations. This is not a claim that every source file has been reviewed line by line. Remaining source audit work is tracked in the engineering unit registry and must continue without repeating the already verified units.

## 7. Next continuation order

1. Continue U21/U22 by wiring the resource-bounded proposal adapter behind a trusted, versioned provider configuration and implementing explicit partial-batch refresh/version/supersession that preserves exact historical replay. Do not repeat the already green typed compiler, PostgreSQL batch store, P_id replay integration, subprocess limit tests or transient PREPARED retry test. Keep EXISTS/EQ/NE frozen until new atom semantics, typing, normalization/equivalence, cost, evidence and independent-check rules are specified.
2. Generalize P(S) from the theory's strict semantics: versioned typed atom/term grammar, normalization/equivalence, four-valued evidence semantics, cost/budget model, completeness contract and independent checker before adding new operators. Keep P_id/P_task/P_exec/R(S_n) separate.
3. Continue independent formalization and adversarial falsification of environment-derivation semantics; never upgrade public status from INCONCLUSIVE on the basis of internal witness unit tests.
4. Alpha API deployment: audit and complete a production composition root, real OIDC/JWKS configuration, trusted provider interfaces, graceful lifespan, concurrency/deadline controls, observability, TLS/secrets and rollback. The current Compose harness is acceptance-only.
5. Complete remaining source audit: RuleProtocol transition/compensation recovery, OIDC/JWKS key lifecycle, runtime deadline enforcement, API lifecycle/error/backpressure, ThinkGraph parallel conflict/termination, packaging and release.
6. Integrate real domain validation/authorization/execution/readback/compensation providers and production KMS/HSM trust roots.
7. Freeze Alpha API deployment only after provider wiring, deployment factory and operational safeguards are accepted; Production GA remains a separate later gate.



## Authoritative continuation addendum — 2026-12-27

This 2026-12-26 baseline is retained as historical evidence only. The live branch HEAD is `3f8dadbd42f5f8888cc210546c700b28c7b57d89f348ca712c7136136b854361`, repository API pushed_at is 2026-12-26T15:59:58Z, and latest CI is run 51971910503 SUCCESS. The 2026-12-27 master plan supersedes this document's unit statuses and roadmap. In particular, SCO-02 is now implemented and focused-test accepted; ODC-00..10 are accepted for task-local scope; ODC-05 still has eleven explicitly unformalized taxonomy entries; ODC-11/production remains open.
