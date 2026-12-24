# NGM continuation checkpoint — 2026-12-25

Status: research-kernel engineering candidate; not Alpha deployment, not Production GA, and not merged to main.

## 1. Authoritative repository and checkpoint

- Sole authorized repository: jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence.
- Active branch: research/ngm-handoff-adversarial-2026-12-24.
- Latest fully green code SHA: ae457dba7b0d27e73d12ec3c11cd1c119d8abba294c4b3feb4cdca48537daae5.
- CI run: 51654909111 — success.
  - Python 3.11: 812 passed / 5 skipped.
  - Python 3.12: 812 passed / 5 skipped.
  - Python 3.13: 812 passed / 5 skipped.
  - PostgreSQL 16 tenant-RLS/store integration: 75 passed.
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

The current code now contains the required structural pieces for a complete V6 closure path:

P_id identity records/contracts/revocation
→ source LocalProofRecord + ProofCertificateV2 DAG
→ dependency-ordered V6 source-task replay
→ durable source bundle + signed PASS receipt readback
→ root V6 attestation provider
→ isolated worker full source-closure verification
→ admission gate readback
→ OpenDomain result.

However, the single integrated cryptographic end-to-end acceptance test is still outstanding. Current evidence is split across:
- real Ed25519 P_id and multi-hop A→B→C source-closure tests using the in-process trust-profile path;
- generic subprocess checker tests (historical fixture schema and separate V6 bundle tests);
- V6 bundle store and PostgreSQL RLS tests;
- dependency-DAG scheduling tests.

These are meaningful separate validations, but they do not prove the complete chain above in one subprocess test. Do not report V6 proof closure, P(S)/OpenDomain runtime closure, or ecological relation admission as fully closed until the integrated test passes.

## 4.1 New audit finding after the checkpoint

A focused audit of the existing integrated V6 test found that it does construct a real V6 root bundle and invokes the isolated subprocess worker, but A/B/C source-task receipts are still signed over synthetic tuple digests rather than actual source V6 bundle digests. The test intentionally expects the root worker to return INCONCLUSIVE while the relation family remains DECLARED_NOT_FORMALIZED. This must remain fail-closed.

A further contract-role mismatch blocks genuine source-task PASS: the source task's historical proof target contract is distinct from the expanded relation-root target contract, but the V6 bundle/checker currently has only one target_contract role. The non-root worker path also reaches the relation semantic availability gate before source-certificate replay. See `02_ARCHITECTURE/NGM_V6_SOURCE_TASK_REPLAY_CONTRACT_SEPARATION_V1.md` for the exact evidence, role separation and acceptance sequence.

This supersedes any interpretation that the previous V6 integration fixture already satisfies the full source-task replay acceptance gate. The next work is to add the separate source-proof contract role to V6 in a backward-compatible way, let non-root source tasks replay independently, bind each signed PASS receipt to an actual immutable source-bundle digest, and only then assemble the root V6 closure. Root relation semantics remain INCONCLUSIVE until separately formalized.

## 5. Alpha and production status

| Stage | Status | Evidence / remaining work |
|---|---|---|
| Research kernel | Implemented, CI green | 812 Python tests per version; 75 PostgreSQL integration tests |
| P_id → OpenDomain bounded path | Implemented in research kernel | Existing evidence-backed P_id, scope binding, run journal and fail-closed tests |
| V6 bundle persistence | Implemented | Migrations 048/049, PostgreSQL store and RLS tests |
| V6 dependency ordering | Implemented structurally | Plan DAG, Postgres lease gating and bounded replay batches |
| V6 source attestation provider | Implemented as store-composition adapter | Historical baseline snapshot/revocation callbacks still require real deployment wiring |
| Complete V6 + real P_id + A→B→C + subprocess E2E | NOT YET ACCEPTED | One integrated test with real keys, receipts, bundles, digest echo and tamper/revocation/omission rejection |
| Alpha deployment | NOT DEPLOYED | Package/API/container config, external secrets/trust roots, PostgreSQL runtime wiring, operational smoke tests and deployment docs |
| Production-grade reference release | NOT STARTED | KMS/HSM, real PKI, external providers, fencing/readback in target systems, load/chaos/DR/security audits, SLOs and operations |

The repository has deterministic deployment demos, but they use local ephemeral SQLite/in-memory trust adapters and simulated execution. They are not an Alpha deployment or a real external side-effect integration.

## 6. Next execution order

1. Add a real V6 bundle fixture that includes Ed25519 P_id receipt(s), identity contracts, signed revocation snapshot, a real A→B→C local proof source DAG, exact source task receipts/bundle digests and the relation-root artifact.
2. Run the complete bundle through the independent subprocess worker; assert PASS, exact digest echo, and rejection of signature tampering, revocation, missing/extra edges, certificate/output substitution, wrong scope/tenant/target, stale source receipt and bundle digest mismatch.
3. Exercise the same fixture through EcologicalRelationAdmissionCoordinator and the gate, proving the root is not leased before dependencies pass and no SATISFIED result occurs without exact durable readback.
4. Add PostgreSQL-backed full-path integration using migrations 048/049 and the existing revalidation/identity stores; include crash/recovery and duplicate delivery.
5. Only after the integrated proof gate passes, package a bounded Alpha: explicit configuration, external trust roots, PostgreSQL runtime, health/readiness, deployment scripts/container image, operational runbook and smoke test. Keep external side effects disabled until real authorization and readback adapters exist.
6. Production reference release follows only after real KMS/HSM/PKI, provider adapters, fencing and readback tests, tenant isolation/security audit, load/chaos/DR, observability and operational acceptance.

Do not restart from the 2026-12-23 checkpoint or re-read all theory documents by default. Resume from this branch/SHA and inspect only changes after this checkpoint, current CI and any newly supplied source materials.
