# V6 source-task replay contract separation — implementation and acceptance record

**Status (2026-12-26):** V6 source/root contract separation, exact source revalidation-scope attestation, PostgreSQL A/B/C/root readback and the single relation-bearing authenticated OpenDomainPipeline integration are IMPLEMENTED AND CI VERIFIED.
**Current authority:** [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](../00_PROJECT_CONTROL/NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md).
**Active branch:** `research/ngm-handoff-adversarial-2026-12-24`.
**Last green code/test HEAD:** `39666b902f9f0271abe6c9fa22c7373900fd3fff003139a2128e902521b02f32`.
**CI:** [51840185292](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51840185292) — Python 3.11/3.12/3.13 each 858 passed / 6 skipped; PostgreSQL 16 integration 82 passed; Alpha Compose PostgreSQL acceptance 82 passed; compileall/JSON checks passed.

## 1. Why two contract roles are required

A relation-scoped replay has two different proof targets:

- **Relation target contract:** binds the expanded relation scope, relation artifact, root certificate, target assignment and expected relation conclusion.
- **Source proof target contract:** binds a non-root source certificate to its own historical `LocalScope`, target structure, effect, assignment and dependency set.

A local source proof cannot be validated by pretending its historical `LOCAL_PROOF:PROVEN` output is the relation root's `ECOLOGICAL_RELATION:...:PROVEN` output. Nor may either contract be skipped. The source contract establishes the source certificate's own target; the independent checker separately determines whether that source proof remains replay-compatible in the expanded scope.

## 2. Implemented contract separation

The active code implements the separation across:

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

## 3. A/B/C source subprocess integration

The test `test_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding` in `tests/nextgen/test_ecological_local_proof_attestation.py` exercises:

1. Two real Ed25519 participant P_id receipts and a nested historical baseline P_id attestation.
2. An A→B→C local source proof DAG with independent V6 source-task bundles.
3. Independent subprocess workers for source tasks in dependency order C, B, A.
4. PASS decisions for each source task and exact echo of its corresponding V6 bundle digest.
5. Durable source receipt binding to the exact V6 bundle digest.
6. Construction of the relation-root V6 bundle from source receipts/attestations.
7. A separate root subprocess invocation. It returns INCONCLUSIVE because environment-derivation relation semantics remain NOT FORMALIZED; this is the required fail-closed result, not a test failure.
8. Negative cases for altered source receipt, participant P_id receipt, baseline P_id receipt, root target contract, trust profile and missing source leaf.

## 4. PostgreSQL V6 bundle store and runtime composition

- Migration `048_proof_replay_input_bundle_store.sql` creates tenant-scoped immutable bundle storage, event head and append-only hash-chained audit events.
- Migration `049_proof_replay_input_bundle_runtime_grants.sql` applies least-privilege runtime permissions.
- `PostgresProofReplayInputBundleStore` performs typed V6 readback, content digest checks, tenant binding, immutable conflict detection and audit-chain integrity verification.
- `create_postgres_open_domain_runtime()` reuses the exact durable proof-runtime Evidence, Run, Certificate, Revalidation, Target Contract, Ecological Artifact, V6 Bundle, Rule and Rule Expression stores.
- `PostgresOpenDomainCoordinatorDependencies` supplies the exact LocalScope, revalidation, certificate, target-contract, artifact, bundle, P_id identity stores and identity reducer, plus the proof runtime/worker/builder.
- Runtime composition checks same tenant-context provider and PostgreSQL connection-factory identity, verifier identity, bundle-builder → executor → worker chain identity, and exact coordinator/replay-service/admission-gate store/worker/P_id verifier identities.

## 5. Actual relation-bearing OpenDomain application integration (U12)

The PostgreSQL integration test `test_postgres_ecological_v6_source_dag_root_readback_end_to_end` now uses the actual `create_postgres_open_domain_runtime` composition and `OpenDomainPipeline`, not a thin test pipeline adapter. A single authenticated request executes:

1. `OpenDomainApplicationService` authentication, tenant binding and frozen relation-bearing scope resolution.
2. P_id identity reduction and compositional proof binding.
3. The real `EcologicalRelationAdmissionCoordinator`.
4. A/B/C V6 source-task subprocess replay, relation-root bundle construction, root subprocess and exact PostgreSQL root readback.
5. `OpenDomainProtocolApplicationService` final relation gate.

The coordinator status is INCONCLUSIVE because environment-derivation semantics are not formalized. OpenDomain maps that to four-valued `relation_value=UNKNOWN`; protocol handoff rejects before candidate selection, SIR construction or RuleProtocol. The test asserts the SIR builder and handoff are never called.

Candidate generator, evidence provider and formal checker in this integration are deterministic test adapters. PostgreSQL stores, runtime composition, P_id service, relation coordinator, replay workers and handoff gate are the actual implementations. This closes the bounded runtime integration path, not production provider readiness or generalized P(S).

## 6. Local-proof attestation schema v3

Historical source proof scope and the scope under which the source task was independently revalidated are separate objects and both are bound:

- `source_scope_snapshot` remains the immutable historical OpenDomain scope snapshot projected to the local proof's original `LocalScope`.
- `source_revalidation_scope` is the exact `LocalScope` from the persisted source V6 bundle's revalidation plan. It is required by local-proof attestation schema `lcse-ecological-proof-reference-attestation/3`.
- The attestation validates that the revalidation scope digest equals `task.new_scope_digest`, and that its tenant/scope identity is bound to the source proof.
- `EcologicalProofReferenceAttestationProvider` resolves the exact source V6 bundle and includes `source_bundle.plan.new_scope` in the attestation digest.
- The worker verifies the source receipt against this attested source revalidation scope, not by substituting the relation-root bundle's plan scope.
- Older P_id attestations that omit the optional field hydrate compatibly; local-proof schema v3 requires the field.

## 7. Non-negotiable semantic boundary and remaining work

A source-task PASS only proves that the pinned independent checker accepted that source V6 replay input. It does not prove the relation. The relation-root result must remain INCONCLUSIVE/UNKNOWN until environment-derivation obligations have an independently specified, formalized and adversarially tested checker. Do not loosen this gate to make integration tests return SATISFIED.

Still open:
- Formalize and adversarially falsify environment-derivation relation semantics.
- Expand EAG-PS beyond EXISTS/EQ/NE only after typed atom semantics, normalization/equivalence, evidence truth behavior, cost and independent-check rules are specified.
- Wire trusted production semantic providers and implement partial-batch refresh/supersession without breaking exact historical replay.
- Add production KMS/HSM/PKI, real provider adapters, OS sandbox, Alpha API deployment and operational acceptance.
