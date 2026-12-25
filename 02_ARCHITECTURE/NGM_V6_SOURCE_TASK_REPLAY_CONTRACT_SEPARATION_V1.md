# V6 source-task replay contract separation — implementation and acceptance record

**Status:** V6 source-task/root contract separation, exact source revalidation-scope attestation and PostgreSQL A/B/C/root-readback path are IMPLEMENTED AND CI VERIFIED. The single top-level relation-bearing OpenDomain application → source DAG → root replay/readback → final gate path remains a separate acceptance gate.  
**Current authority:** [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](../00_PROJECT_CONTROL/NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md).  
**Active branch:** `research/ngm-handoff-adversarial-2026-12-24`.  
**Last green code/test HEAD:** `2441c67c68df149c92522d56cf565d74ba4881584136de7b2390bb2a05086b66`.  
**CI:** [51821297161](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51821297161) — Python 3.11/3.12/3.13 each 830 passed / 5 skipped; PostgreSQL 16 integration 77 passed; Alpha Compose config and image build passed.

> Historical design notes below have been replaced by the current implementation facts. Do not treat the former “single target_contract” blocker or synthetic source-receipt digest as current.

## 1. Why two contract roles are required

A relation-scoped replay has two different proof targets:

- **Relation target contract:** binds the expanded relation scope, relation artifact, root certificate, target assignment and expected relation conclusion.
- **Source proof target contract:** binds a non-root source certificate to its own historical `LocalScope`, target structure, effect, assignment and dependency set.

A local source proof cannot be validated by pretending its historical `LOCAL_PROOF:PROVEN` output is the relation root's `ECOLOGICAL_RELATION:...:PROVEN` output. Nor may either contract be skipped. The source contract establishes the source certificate's own target; the independent checker separately determines whether that source proof remains replay-compatible in the expanded scope.

## 2. Implemented contract separation

The active code now implements the separation across:

- `src/lcse_nextgen/proof_replay_bundle.py`
  - `ProofReplayInputBundle` has the optional typed `source_proof_target_contract` field.
  - Legacy V6 canonical payloads omit the field when absent, preserving prior canonical digest compatibility.
  - Builder resolves a non-root source contract using the source proof's historical `target_contract_ref`.
  - Root tasks retain the expanded relation target contract and relation attestation graph.
- `src/lcse_nextgen/finite_rule_compositional_checker.py`
  - Accepts `source_proof_target_contract` separately from the relation target.
  - Validates the source contract against historical proof scope and source certificate root output/dependencies.
  - Continues to use the relation target for expanded-scope and relation-constraint compatibility.
  - Checks typed proof-reference nodes and exact dependency coverage.
- `src/lcse_nextgen/proof_checker_worker.py`
  - Passes the source contract into the compositional checker.
  - Non-root source tasks replay their own source certificate without concluding the ecological relation.
  - Root relation semantics remain independently gated.
- `src/lcse_nextgen/ecological_proof_reference_provider.py`
  - Builds root source attestations from durable source-task PASS receipts and exact source-bundle readback.
- `src/lcse_nextgen/ecological_relation_admission_coordinator.py`
  - Traverses transitive local proof dependencies, creates dependency-ordered tasks, requires the durable V6 bundle store for environment derivation, reads the root bundle by the exact receipt `input_bundle_digest`, and supplies that bundle to the admission gate.

## 3. Verified A/B/C subprocess integration

The test `test_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding` in `tests/nextgen/test_ecological_local_proof_attestation.py` exercises:

1. Two real Ed25519 participant P_id receipts and a nested historical baseline P_id attestation.
2. An A→B→C local source proof DAG with independent V6 source-task bundles.
3. Independent subprocess workers for source tasks in dependency order C, B, A.
4. PASS decisions for each source task and exact echo of its corresponding V6 bundle digest.
5. Durable source receipt binding to the exact V6 bundle digest.
6. Construction of the relation-root V6 bundle from the source receipts/attestations.
7. A separate root subprocess invocation. It returns INCONCLUSIVE because environment-derivation relation semantics remain not FORMALIZED; this is the required fail-closed result, not a test failure.
8. Negative cases for altered source receipt, participant P_id receipt, baseline P_id receipt, root target contract, trust profile and missing source leaf.

This closes the prior contract-role and synthetic-source-receipt gaps for the cryptographic V6 subprocess test. It does not establish a public relation theorem or a production provider.

## 4. PostgreSQL V6 bundle store

- Migration `048_proof_replay_input_bundle_store.sql` creates tenant-scoped immutable bundle storage, event head and append-only hash-chained audit events.
- Migration `049_proof_replay_input_bundle_runtime_grants.sql` applies least-privilege runtime permissions.
- `PostgresProofReplayInputBundleStore` performs typed V6 readback, content digest checks, tenant binding, immutable conflict detection and audit-chain integrity verification.
- The PostgreSQL 16 CI job exercises migration/RLS/store integration and passed in CI run 51787396433.

## 5. PostgreSQL OpenDomain composition: wired and CI-verified; full execution E2E remains

The standard PostgreSQL application composition now reuses the exact durable proof-runtime stores and wires the ecological coordinator through a typed dependency context:

- `create_postgres_open_domain_runtime()` accepts a prebuilt `PostgresProofRevalidationRuntime` and reuses its exact Evidence, Run, Certificate, Revalidation, Target Contract, Ecological Artifact, V6 Bundle, Rule and Rule Expression stores. It exposes the V6 bundle store as a first-class `PostgresOpenDomainRuntime` field.
- `PostgresOpenDomainCoordinatorDependencies` gives the factory the exact LocalScope, revalidation, certificate, target-contract, artifact, bundle, P_id identity stores and identity reducer, plus the proof runtime/worker/builder.
- `create_postgres_open_domain_application()` exposes and forwards the proof runtime and coordinator factory; it requires the ScopeResolver to use the same proof-runtime Run and Target Contract stores.
- Runtime composition checks same tenant-context provider and PostgreSQL connection-factory identity, Evidence/revocation verifier identity, bundle-builder → executor → worker chain identity, and exact coordinator/replay-service/admission-gate store/worker/P_id verifier identities.
- Application schema and tenant-integrity verification includes the proof runtime, V6 bundle store and ecological artifact store.
- The PostgreSQL migration integration test now constructs a real `EcologicalRelationProofReplayService`, `EcologicalRelationAdmissionGate` and `EcologicalRelationAdmissionCoordinator` through the ordinary application factory and asserts shared store/worker identity. CI run 51787396433 reports 75 PostgreSQL tests passed.

### Remaining execution acceptance

The current PostgreSQL test proves actual composition and exact store/worker identity; it does not yet execute a relation-bearing request through the complete application pipeline. The next acceptance test must run source A/B/C V6 bundles in independent subprocesses, execute the root V6 subprocess, read back the exact root bundle by the durable receipt digest, and pass that result into the final admission gate. Add crash/recovery, duplicate delivery, wrong tenant, stale digest, missing bundle, tampered receipt and source omission negatives. Final relation status remains INCONCLUSIVE until environment-derivation semantics are FORMALIZED.

Only after this execution gate passes should bounded Alpha packaging begin. Production release still requires real KMS/HSM/PKI, provider adapters, authorization and independent live readback, security/load/chaos/DR and operational acceptance.

## 6. Non-negotiable semantic boundary

A source-task PASS only proves that the pinned independent checker accepted that source V6 replay input. It does not prove the relation. The relation-root result must remain INCONCLUSIVE until its semantic obligations have an independently specified, formalized and adversarially tested checker. Do not loosen this gate to make integration tests return SATISFIED.


## 5. Local-proof attestation schema v3: exact source revalidation scope

The historical source proof scope and the scope under which the source task was independently revalidated are separate objects and are both bound:

- `source_scope_snapshot` remains the immutable historical OpenDomain scope snapshot projected to the local proof's original `LocalScope`.
- `source_revalidation_scope` is the exact `LocalScope` from the persisted source V6 bundle's revalidation plan. It is required by local-proof attestation schema `lcse-ecological-proof-reference-attestation/3`.
- The attestation validates that the revalidation scope digest equals `task.new_scope_digest`, and that its tenant/scope identity is bound to the source proof.
- `EcologicalProofReferenceAttestationProvider` resolves the exact source V6 bundle and includes `source_bundle.plan.new_scope` in the attestation digest.
- `HMACReferenceTrustProfile`/the worker verifies the source receipt against this attested source revalidation scope, not by substituting the relation-root bundle's plan scope.
- `proof_replay_bundle.py` hydrates older P_id attestations that omit the optional field as `None`, preserving historical payload compatibility; local-proof schema v3 requires the field.

This corrects a false scope substitution: a source receipt must be verified against the exact scope for which its source task was executed. The relation-root expanded target contract remains a separate root-level obligation.

## 6. Current verified paths and remaining integration boundary

- In-process A/B/C tests use real Ed25519 participant P_id receipts, exact source bundles and independent source-task subprocess workers.
- PostgreSQL integration persists the V6 bundles, executes A/B/C source tasks, builds the relation-root bundle, invokes the root worker and reads the root result back by the exact receipt `input_bundle_digest`.
- The root relation remains INCONCLUSIVE while environment-derivation semantics are not FORMALIZED. This is the correct fail-closed outcome.
- The separate PostgreSQL OpenDomain application test covers P_id → SIR P_ID/P_TASK/P_EXEC → RuleProtocol → signed readback/recovery and independent object/semantic/evidence-axis reproof.
- Still open: a single relation-bearing top-level `OpenDomainProtocolApplicationService` request that drives the A/B/C source DAG, relation-root subprocess/readback and final gate decision through one complete invocation. Do not mark U12 complete for that combined path until its test is green.
