> **SUPERSEDED 2026-12-26:** Resume from [NGM_CONTINUATION_CHECKPOINT_2026-12-26.md](NGM_CONTINUATION_CHECKPOINT_2026-12-26.md) and the [current engineering fact baseline](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md). This file is retained for historical context only.

> **Live-state supersession notice (2026-12-25):** The current authority is [NGM_ENGINEERING_FACT_BASELINE_2026-12-25.md](NGM_ENGINEERING_FACT_BASELINE_2026-12-25.md), active branch `research/ngm-handoff-adversarial-2026-12-24`, latest code/test HEAD `ab3ceb1a2aa516d35bc3f899319cd7898ca06bf17f96003bf4f2116b120b3311`, CI run [51787396433](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51787396433): Python 3.11/3.12/3.13 each 825 passed / 5 skipped, compileall/JSON checks passed, PostgreSQL 16 integration 75 passed. V6 source/root contract separation, A/B/C source-task subprocess closure and PostgreSQL OpenDomain runtime/application coordinator composition are implemented and tested. The remaining gate is execution-level PostgreSQL app → A/B/C replay → root subprocess → exact durable root readback → final gate decision. Root remains INCONCLUSIVE until relation semantics are FORMALIZED. Do not use old SHA/test counts or feature gaps below as current facts.

# NGM continuation checkpoint — 2026-12-25

Status: research-kernel engineering candidate; not Alpha deployment, not Production GA, and not merged to main.

## 1. Authoritative repository and checkpoint

- Sole authorized repository: jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence.
- Active branch: research/ngm-handoff-adversarial-2026-12-24.
- Latest fully green code/test HEAD at refresh: `ab3ceb1a2aa516d35bc3f899319cd7898ca06bf17f96003bf4f2116b120b3311`.
- CI run: 51787396433 — success.
  - Python 3.11: 825 passed / 5 skipped.
  - Python 3.12: 825 passed / 5 skipped.
  - Python 3.13: 825 passed / 5 skipped.
  - compileall and JSON syntax checks passed; PostgreSQL 16 tenant-RLS/store integration: 75 passed.
- Current main SHA: 7af0a14e22f110d2ef49800db4b28fdeefcee743a8ecf1e810d51c77d22ff92a. This research branch has not been merged.
- Previous continuation and audit documents dated 2026-12-23 remain historical context. Their branch/SHA/test/migration numbers are superseded wherever they differ from this checkpoint.

No changes were made to the two explicitly excluded repositories.

## 2. Theory and engineering boundary retained

The implementation continues to keep these levels separate:

1. 《逻辑迫使性结构存在论》 — ontological/theoretical basis.
2. 《逻辑迫使性结构还原体系》 — unified underlying meta-logical reduction and admissibility basis.
3. 《逻辑结构运算体系》 — structural computation model, including identity, relations, constraints, operations, transformation, evolution and verification.
4. LCSE NGM middleware — one software realization of selected structural-computation mechanisms, not the whole theory.

P_id(S), P_task(S, Goal, C), P_exec(S, O, C) and multi-structure relation constraints R(S_n) remain distinct. A relation precondition resolver does not prove relation semantics. UNKNOWN/CONFLICT/OUT_OF_SCOPE/RESOURCE_LIMIT remain explicit non-PASS outcomes. An in-process proof or a finite snapshot result is not a global open-domain theorem.

The seven-part structure of 《逻辑结构运算体系核心本质解构》 remains the controlling theory outline; Part 1 contains deconstructions 1–8. No need to re-read the source volume from the beginning unless a new source version or a specific unresolved textual point is identified.

## 3. What is now implemented on this branch

### 3.1 Durable V6 bundle storage

- Added PostgreSQL migrations:
  - 048_proof_replay_input_bundle_store.sql
  - 049_proof_replay_input_bundle_runtime_grants.sql
- Added PostgresProofReplayInputBundleStore:
  - tenant/task keyed immutable V6 bundle storage;
  - exact content digest lookup and typed V6 rehydration;
  - append-only per-tenant hash-chained audit events;
  - FORCE RLS and tenant context enforcement;
  - database guards against bundle/event mutation and non-monotonic audit-head changes;
  - runtime SELECT/INSERT permissions and column-limited audit-head updates.
- Added PostgreSQL integration coverage for schema, tenant isolation, store integrity and fail-closed lookups.
- Added the store to PostgresProofRevalidationRuntime; runtime schema/integrity checks include the V6 bundle store when an independent checker is configured.

### 3.2 Root-task versus source-task V6 bundle semantics

The same relation target contract/artifact is attached to all proof tasks in a relation-scoped plan, but only the relation-root certificate is bound to the ecological relation artifact's certificate_digest.

To avoid a circular source-closure dependency:

- Source/local proof tasks receive a valid V6 replay bundle containing their own certificate and the same target-bound relation artifact, but no relation-root attestation graph.
- The V6 validator performs the artifact's scope/evidence/rule/target-contract checks for these source tasks while not pretending their certificate is the relation-root certificate.
- The isolated worker skips root ecological source-closure verification for non-root source tasks; their certificate replay and V6 digest receipt are still required.
- The relation-root task is scheduled only after its direct source tasks pass. Its V6 bundle then carries the complete direct and transitive attestation graph, including the exact local-task receipts and source-bundle digests.
- The root worker performs the full ecological artifact/source-closure verification. The admission gate independently reads back the root and nested source task outcomes.

This split is a protocol/ordering requirement, not a relaxation of identity or scope validation.

### 3.3 Explicit proof-task dependency DAG

- ProofRevalidationTask now has optional canonical depends_on_proof_refs.
- ProofRevalidationPlan.validate() verifies dependency membership and rejects cycles.
- The optional field is omitted from task canonical bodies when empty, preserving legacy task digests for existing dependency-free plans.
- Checker CLI decoding accepts both the legacy task shape and the new dependency-aware shape.
- PostgreSQL claim_tasks leases only tasks whose in-plan dependencies are already PASS; missing dependency rows fail closed.
- EcologicalRelationProofReplayService runs bounded worker batches, advancing from ready leaves toward their consumers.
- The ecological admission coordinator traverses local proof certificates, resolves the transitive local proof closure, and creates explicit task dependencies:
  - each local proof task depends on its in-plan local proof children;
  - the relation-root task depends on its direct local proof sources.
- PostgreSQL tests prove that a parent task is not leased until its dependency task has a PASS receipt.

### 3.4 Attestation provider and store composition

Added EcologicalProofReferenceAttestationProvider and exported it from lcse_nextgen.

- Extracts typed proof-reference bindings from source ProofCertificateV2 nodes.
- Enforces exact effect/assignment/node/rule/output digest binding, duplicate rejection, bounded depth/node count and cycle rejection.
- Traverses the source certificate DAG and requires local child refs to equal the source LocalProofRecord.dependency_refs.
- from_stores(...) composes:
  - ecological relation artifact store;
  - target-contract store;
  - P_id identity contract and identity record stores;
  - signed revocation snapshot resolver;
  - exact baseline scope/evidence snapshot resolvers for nested P_id schema v2;
  - proof revalidation, certificate, scope snapshot and V6 bundle stores.
- Local attestations are assembled only after the source task is PASS and its exact V6 input bundle can be read back by digest.
- Nested P_id resolvers must supply exact historical baseline scope and evidence snapshots. These remain explicit callbacks because they must resolve immutable historical digests, not infer them from mutable current state.

### 3.5 Admission gate and runtime

- The coordinator requires a durable V6 bundle store for environment-derivation admission and fails before replay if it is absent.
- It reads the root task's V6 bundle by the exact receipt input digest and passes the bundle into the admission gate.
- The gate validates the root V6 bundle, incorporates nested local source proofs into its readback closure, and verifies every required replay task/receipt rather than only direct dependencies.
- PostgresProofRevalidationRuntime accepts an attestation provider and wires the durable V6 bundle store into ProofReplayInputBundleBuilder.
- Environment-derivation relation semantics remain a separately versioned, explicitly scoped semantic checker. The existence of these plumbing components does not mark any relation family FORMALIZED or SATISFIED.

## 4. Current proof-closure status — important qualification

The bounded cryptographic source-task/root-task subprocess integration test is now implemented and CI-green. It uses real Ed25519 P_id receipts, nested baseline P_id, an A→B→C source proof DAG, independent V6 bundles for source tasks, and separate subprocess workers. Source tasks C/B/A require PASS and exact echo of each V6 bundle digest. The root subprocess is expected to remain INCONCLUSIVE while environment-derivation semantics are not FORMALIZED.

This proves the bounded cryptographic source-task closure path; it does not prove a PostgreSQL-backed OpenDomain application/coordinator/root-readback end-to-end path, nor does it formalize relation semantics. Do not report P(S)/OpenDomain runtime closure or ecological relation admission as fully closed.

## 4.1 V6 source-task contract separation and PostgreSQL composition

**Implemented and tested:** source-proof target-contract separation is implemented in the V6 bundle/builder/validator, compositional checker and worker, with backward-compatible omission behavior for older V6 payloads. The A/B/C integration test builds independent source bundles, runs C/B/A subprocess workers, requires PASS and exact bundle-digest echo, and assembles the root bundle. The PostgreSQL OpenDomain runtime now reuses the proof runtime's exact durable stores, exposes the V6 bundle store, and passes a typed dependency context to the coordinator factory. The ordinary PostgreSQL application factory exposes/forwards this composition; the coordinator, admission gate and replay service are constructed with exact shared store and worker identities. CI run 51787396433 passed all 75 PostgreSQL integration tests.

**Remaining execution acceptance:** the PostgreSQL test currently proves real composition and store/worker identity, not a relation-bearing request through the complete pipeline. Add one end-to-end test that runs source A/B/C V6 bundles in independent subprocesses, executes the root V6 subprocess, reads back the exact root bundle by the durable receipt digest, and passes that result into the final admission gate. Include crash/recovery, duplicate delivery, wrong tenant, stale digest, missing bundle, tampered receipt and source omission. The root must remain INCONCLUSIVE until relation semantics are FORMALIZED.
## 5. Alpha and production status

| Stage | Status | Evidence / remaining work |
|---|---|---|
| Research kernel | Implemented, CI green | 825 Python tests per version (5 skips); PostgreSQL 16 integration job passed |
| P_id → OpenDomain bounded path | Implemented in research kernel | Existing evidence-backed P_id, scope binding, run journal and fail-closed tests |
| V6 bundle persistence | Implemented | Migrations 048/049, PostgreSQL store and RLS tests |
| V6 dependency ordering | Implemented structurally | Plan DAG, Postgres lease gating and bounded replay batches |
| PostgreSQL OpenDomain/coordinator composition | Implemented, PostgreSQL CI green | Shared proof runtime, V6 bundle, P_id stores, typed coordinator dependencies and exact worker/gate store identity; full execution E2E remains pending |
| V6 source attestation provider | Implemented as store-composition adapter | Historical baseline snapshot/revocation callbacks still require real deployment wiring |
| PostgreSQL OpenDomain app + V6 + P_id + A/B/C + root readback E2E | NOT YET ACCEPTED | Composition is CI-green; one execution test must cover real keys, receipts, source/root subprocesses, exact root readback, recovery, tenant isolation and tamper/omission rejection |
| Alpha deployment | NOT DEPLOYED | Package/API/container config, external secrets/trust roots, PostgreSQL runtime wiring, operational smoke tests and deployment docs |
| Production-grade reference release | NOT STARTED | KMS/HSM, real PKI, external providers, fencing/readback in target systems, load/chaos/DR/security audits, SLOs and operations |

The repository has deterministic deployment demos, but they use local ephemeral SQLite/in-memory trust adapters and simulated execution. They are not an Alpha deployment or a real external side-effect integration.

## 6. Next execution order

1. Connect the now-passing A/B/C source-task V6 subprocess path to the PostgreSQL OpenDomain application composition, the same durable revalidation/certificate/scope store instances, V6 bundle store, ecological coordinator and final root readback.
2. Add PostgreSQL 16 end-to-end tests for dependency ordering, source/root bundle digest binding, exact root readback, tenant isolation, crash/recovery, duplicate delivery and fail-closed missing/stale/tampered records.
3. Preserve the root INCONCLUSIVE result while environment-derivation semantics remain not FORMALIZED; separately continue formalization and counterexample testing before any relation status change.
4. Only after the integrated proof gate passes, package a bounded Alpha with explicit configuration, external trust roots, PostgreSQL runtime wiring, health/readiness, deployment scripts/container image, operational runbook and smoke test.
5. Production reference release follows only after real KMS/HSM/PKI, provider adapters, fencing/readback, tenant isolation/security audit, load/chaos/DR, observability and operational acceptance.

Do not restart from the 2026-12-23 checkpoint or re-read all theory documents by default. Resume from the active branch ref and current Actions head SHA, inspect only changes after this checkpoint, and update the engineering fact baseline with every material code/CI change.
