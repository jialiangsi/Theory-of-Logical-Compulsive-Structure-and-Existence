> **SUPERSEDED 2026-12-26:** Current engineering facts are recorded in [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md). Do not reuse this file's HEAD, CI counts, migration range or feature-gap statements as current.

# NGM engineering fact baseline — 2026-12-25

**Authority:** branch/commit/CI evidence recorded below. This file supersedes older branch, SHA, test-count, migration-number and feature-gap statements where they conflict. It is a dated evidence snapshot, not a claim that the full source tree has been line-by-line audited.

## 1. Repository and live continuation point

- Sole authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`.
- Active NGM branch: `research/ngm-handoff-adversarial-2026-12-24`.
- Latest code/test HEAD at this baseline: `ab3ceb1a2aa516d35bc3f899319cd7898ca06bf17f96003bf4f2116b120b3311`.
- Immediately preceding regression-repair commit: `ec47f97e70fca4200ef356a4cc4a90ae2b47c12ab3e828f0098d75ef7ab02a79`.
- Parent code checkpoint before the regression repair: `20856d275ed3636e08ae98fb5ceece8ae3141176d9b9d5348b4942e2492f565d`.
- Latest CI for HEAD: [run 51787396433](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51787396433), completed successfully. Python 3.11, 3.12 and 3.13 each report **825 passed / 5 skipped**; compileall and JSON syntax validation passed. PostgreSQL 16 tenant/RLS/store integration reports **75 passed**. The five skips are PostgreSQL-specific tests intentionally skipped in the non-PostgreSQL Python matrix because psycopg is not installed there; they are exercised by the dedicated PostgreSQL job.
- The preceding failing HEAD `20856d2` had 814 passed / 11 failed / 5 skipped on each Python version. The 11 failures were all in `test_ecological_environment_derivation.py`; the current green run verifies the regression correction.
- GitHub repository metadata reported `pushed_at=2026-12-24T23:36:52Z`, while the active branch's later commits and CI run are timestamped 2026-12-25T12:32Z UTC. Treat that repository-level timestamp as stale/inconsistent for this snapshot. Resolve current state from the active branch ref, commit parent chain and Actions run head SHA together; never use README or `pushed_at` alone.
- `main` remains at `7af0a14e22f110d2ef49800db4b28fdeefcee743a8ecf1e810d51c77d22ff92a`; NGM research work is not merged to main.
- The research branch tree at parent `20856d2` contained 364 paths: 118 source-tree entries, 83 test-tree entries, and migrations 001–049. Recount on a later tree before using these counts as current.
- The old `LCSE_Middleware_V5.0_GA_BASELINE_CANDIDATE_DEV_0.17.0` is a historical Middleware Engineering V2.0 reference, not the active NGM mainline.

## 2. Theory and architectural invariants

The engineering implementation must retain the hierarchy:

1. 《逻辑迫使性结构存在论》 — ontological/theoretical basis.
2. 《逻辑迫使性结构还原体系》 — unified underlying meta-logical reduction and admissibility basis.
3. 《逻辑结构运算体系》 — full structural computation: identity, relations, constraints, operations, transformation, evolution, target correspondence and verification.
4. NGM middleware — a software realization of selected mechanisms, not the whole theory.

The seven-part core deconstruction is the controlling theory outline. Part 1 contains deconstructions 1–8; Part 7 is the further argument for uniqueness, completeness, determinacy and minimality, not a seventh numbered deconstruction. Structural reduction is a mechanism within full structural computation. P(S) is not the whole reduction system.

Keep `P_id(S)`, `P_task(S, Goal, C)`, `P_exec(S, O, C)` and `R(S_n)` distinct. SIR is the structural/operation semantic representation; RuleProtocol governs a concrete request and execution lifecycle and is not a substitute for SIR. A relation precondition resolver or witness does not prove relation semantics. UNKNOWN, CONFLICT, OUT_OF_SCOPE and RESOURCE_LIMIT remain non-PASS states.

The current software Alpha does not depend on topology-photonic hardware or virtual-consciousness realization. Do not claim photonic-native computation, global open-world completeness, universal P(S), or Production GA from bounded finite proofs or synthetic tests.

## 3. Verified implemented capabilities at the parent code checkpoint

The following are implemented in the research kernel, with their limits preserved:

- Structural model: Nmind/ThinkGraph/Event, structural snapshots, relation assertions, operation/target contracts, primary and independent checker paths, and fail-closed runtime behavior.
- SIR/0.1 and SIR/0.2 candidate validation/lowering/backend and protocol projections; RuleProtocol request compilation and state machine; L0–L4 rule governance and finite-rule checking.
- Evidence graph with four-valued status, signed receipts, revocation-aware trust separation, SQLite reference stores and PostgreSQL tenant-scoped stores.
- OpenDomain object/semantic/evidence three-axis immutable scope snapshots, scope expansion deltas, evidence projection, run journal/recovery, candidate admission and proof revalidation scheduling.
- Evidence-backed P(S) finite reduction with EAG-PS independent checking, signed P_id receipts and identity records/contracts. P_id is a typed `ProofCertificateV2` leaf and has an independent verifier. It remains bounded by declared universe, candidate language, scope, evidence/rule snapshot and resource budget.
- Durable PostgreSQL OpenDomain run, candidate, evidence, LocalScope, certificate, revalidation, P_id identity and P_id target-contract stores. Migrations 001–049 include RLS/FORCE RLS, least-privilege grants, immutable records/event chains and checksum-pinned migration execution.
- Ecological relation artifacts, proof-reference attestations, source proof DAG traversal, replay dependency DAG, subprocess checker and V6 replay input bundles. V6 bundle persistence is implemented by `PostgresProofReplayInputBundleStore` with migrations 048/049, immutable content-addressed records, tenant RLS and an append-only hash-chained event ledger.
- Source-task versus relation-root target-contract separation is implemented in `ProofReplayInputBundle`, builder, validator, compositional checker and worker. The optional source contract preserves legacy V6 canonical payload/digest compatibility when absent.
- The A/B/C V6 integration test uses real Ed25519 P_id receipts, nested baseline P_id, source proof DAG, individual source V6 bundles and independent subprocess workers. Source tasks C/B/A require PASS and exact bundle-digest echo; the root worker is expected to remain INCONCLUSIVE while environment-derivation semantics are not formalized. Tamper/omission/trust-profile negatives are covered. This is a meaningful cryptographic V6 subprocess closure test, not yet a single PostgreSQL-backed OpenDomain→coordinator→root-readback end-to-end acceptance path.
- Environment-derivation semantic witness obligations are implemented as a research checker and adversarial fixtures. Public relation availability still returns INCONCLUSIVE while the relation family is not FORMALIZED; internal unit-test PROVEN status must not be upgraded into public admission.

## 4. Regression repair verified by CI

The `20856d2` scalar relation-node witness refactor introduced 11 test failures. The exact issues were:

1. The source non-alienation fixture still emitted `preserved_extension`, while the checker required `preserved_extension_digest`.
2. The adversarial mutation helper flattened witness fields out of the assignment before invoking callbacks, while callbacks still attempted to mutate the removed scalar keys or old nested key.

Commits `661b7ac` and `ec47f97` corrected the non-alienation fixture, changed mutations to operate on the extracted witness mapping, and made missing-witness cases clear that mapping before scalar serialization. The checker and expected negative outcomes were not weakened. CI run 51787396433 confirms 825 passed / 5 skipped on all three Python versions, compileall/JSON checks passed, and 75 PostgreSQL 16 integration tests passed.

## 5. P_id renewal branch distinction

- Main NGM branch `research/ngm-handoff-adversarial-2026-12-24` has signed P_id target-contract renewal requests, scoped authorization, durable contract storage/readback and an OpenDomain identity-blocked outcome. It does not yet contain the full recoverable `IDENTITY_RENEWAL_PENDING` lifecycle.
- Separate branch `research/ngm-pid-contract-renewal-2026-12-24` at `69621f1b21f0c4e97b5d18bf27c29d7a4d7079b073766e17045abf3401176428` contains a more advanced approval/pending/resume design and migration 048, but it diverges from the current branch. Current mainline already uses 048/049 for V6 bundle storage/grants. Do not cherry-pick or copy its migration number unchanged. Re-audit its full source diff and tests, then port the lifecycle onto the current schema with a new migration number (next available after 049) and migration inventory/test updates. Its CI status is not established by this baseline.
- Other research branches are independent experiments, not automatically mergeable extensions. Compare their actual commit graph and code diff against the active branch before reuse.

## 6. PostgreSQL OpenDomain composition: store/worker wiring implemented; full execution E2E remains

Focused code review and implementation touched `postgres_open_domain_runtime.py`, `postgres_open_domain_application.py`, `ecological_relation_admission_coordinator.py`, `ecological_relation_replay_service.py` and the V6 bundle store.

**Implemented and PostgreSQL-CI verified:**

- `PostgresOpenDomainRuntime` now exposes first-class `proof_replay_bundle_store`, `proof_target_contract_store`, `ecological_relation_artifact_store` and the shared `proof_revalidation_runtime`.
- The runtime accepts the prebuilt `PostgresProofRevalidationRuntime` and reuses its exact Evidence, OpenDomain Run, Proof Certificate, Proof Revalidation, Target Contract, Ecological Artifact, V6 Bundle, Rule and Rule Expression stores instead of creating shadow instances.
- A typed `PostgresOpenDomainCoordinatorDependencies` is passed to the coordinator factory. It contains the exact runtime-created stores, P_id record/contract stores and identity reducer, plus the worker/builder runtime.
- `create_postgres_open_domain_application()` exposes and forwards both the proof runtime and coordinator factory. Its ScopeResolver must use the exact same proof-runtime OpenDomain Run and Target Contract stores.
- Runtime wiring checks pin all proof-runtime stores to the same tenant-context provider and exact PostgreSQL connection factory; verify Evidence/revocation verifier identity; verify bundle-builder → executor → worker chain identity; and verify coordinator/replay-service/admission-gate exact store and worker identities, including P_id trust verifiers.
- Application schema and tenant-integrity checks include the proof runtime, V6 bundle store and ecological artifact store.
- `tests/nextgen/test_postgres_migrations.py` now constructs a real `EcologicalRelationProofReplayService`, `EcologicalRelationAdmissionGate` and `EcologicalRelationAdmissionCoordinator` through the ordinary PostgreSQL application composition and asserts shared store/worker identities. CI run 51787396433 confirms **75 PostgreSQL 16 tests passed**.

**Still not an end-to-end execution acceptance:** the new PostgreSQL test verifies real composition and durable store identity but does not yet execute a relation-bearing OpenDomain request through A/B/C dependency replay, subprocess source tasks, root V6 worker, exact root bundle receipt readback and final gate decision. The coordinator's root readback path exists in code, but the entire app-to-root path still needs one PostgreSQL 16 integration test, including crash/recovery, duplicate delivery, wrong tenant, stale digest, missing bundle, tampered receipt and source omission. Root must remain INCONCLUSIVE until environment-derivation semantics are FORMALIZED.

## 7. Remaining audit and delivery gates

The current work has not completed a line-by-line audit of all 118 source paths. The following remain to be audited against actual code and tests before broad changes or Alpha claims:

1. PostgreSQL migrations 001–049 as a whole: dependency ordering, RLS policy/role assumptions, grants, trigger semantics, transactionality, upgrade compatibility and rollback strategy.
2. Durable OpenDomain Run/Scope/Revalidation stores and cross-store recovery: atomicity boundaries, saga transitions, idempotency, fencing and reconciliation after partial writes.
3. RuleProtocol full lifecycle: approval, authorization, execution, readback, compensation, retry and crash recovery.
4. SIR/0.2 schemas, compiler/lowering pass sequence, semantic-preservation certificates, backend registry and protocol projection.
5. OIDC/JWKS, key custody/rotation/revocation, worker process isolation, resource limits, tenant authorization and network boundaries.
6. Runtime/API service lifecycle, dependency injection, throttling, error propagation and graceful shutdown.
7. ThinkGraph DAG scheduling, resource budgets, termination contracts, parallel/iterative behavior and deterministic replay.
8. Packaging, deployment, CI release workflow, migration/upgrade/rollback and operational runbooks.

Alpha remains NOT_RELEASED. Production-grade reference release remains NOT_STARTED. The current package is a research kernel / engineering candidate, not a production service. No real external provider execution, production KMS/HSM, production trust root custody, live readback, load/chaos/DR or target-environment security acceptance is established.

## 8. Continuation discipline

- Resume from the latest active branch ref and its Actions head SHA, not from README or a historic checkpoint SHA.
- Preserve all verified implementation above; do not rebuild or repeat it without a concrete defect.
- Before any source change, inspect the exact current source and tests, define the failure/acceptance contract, make the smallest change, run focused tests and full CI, then update this baseline and affected docs in the same work sequence.
- Do not merge divergent experimental branches wholesale.
- Update this document whenever code progress materially changes, including commit SHA, migration inventory, CI evidence, feature status and unresolved gaps.
