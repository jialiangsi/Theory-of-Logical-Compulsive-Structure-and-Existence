# V6 source-task replay contract separation — implementation and acceptance record

**Status:** IMPLEMENTED AND TESTED IN THE NGM RESEARCH KERNEL; PostgreSQL OpenDomain/coordinator/root-readback composition remains an integration gap.  
**Current authority:** [NGM_ENGINEERING_FACT_BASELINE_2026-12-25.md](../00_PROJECT_CONTROL/NGM_ENGINEERING_FACT_BASELINE_2026-12-25.md).  
**Active branch:** `research/ngm-handoff-adversarial-2026-12-24`.  
**Verified code/test HEAD:** `ec47f97e70fca4200ef356a4cc4a90ae2b47c12ab3e828f0098d75ef7ab02a79`.  
**CI:** [51785644442](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51785644442) — Python 3.11/3.12/3.13 each 825 passed / 5 skipped; PostgreSQL 16 integration job passed.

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
- The PostgreSQL 16 CI job exercises migration/RLS/store integration and passed in CI run 51785644442.

## 5. Remaining end-to-end composition gap

The individual V6 bundle store, proof revalidation store, P_id stores, subprocess workers and ecological coordinator exist, but the ordinary PostgreSQL OpenDomain composition root does not yet wire them as one executable service:

- `create_postgres_open_domain_runtime()` accepts an optional ecological coordinator factory, but currently passes only the LocalScope store to that factory. The coordinator requires the exact same revalidation-store and LocalScope-store instances as the replay service and admission gate, and also needs target-contract, artifact and certificate stores.
- `create_postgres_open_domain_application()` does not expose or forward that coordinator factory.
- `PostgresOpenDomainRuntime` does not expose a first-class V6 bundle-store field; the V6 bundle store is composed in the proof-revalidation runtime/builder path and supplied separately.
- Therefore separate PostgreSQL store tests plus the A/B/C subprocess test do not yet prove one path from authenticated `PostgresOpenDomainApplication` entry through source replay, root V6 worker, exact durable root readback and OpenDomain admission.

### Required next implementation

1. Introduce a typed composition dependency object/factory that receives the exact runtime-created run, LocalScope, revalidation, certificate and P_id stores, and accepts caller-supplied target-contract/artifact/trust/worker dependencies plus the PostgreSQL V6 bundle store.
2. Expose and forward that composition through `create_postgres_open_domain_application()`; validate tenant-context identity and exact store-instance identity.
3. Add a PostgreSQL 16 end-to-end test from authenticated application entry through A/B/C dependency replay, source bundle/receipt readback, root V6 subprocess and exact root bundle readback.
4. Assert final INCONCLUSIVE while environment-derivation semantics remain not FORMALIZED. Add crash/recovery, duplicate delivery, wrong tenant, stale digest, missing bundle, tampered receipt and source omission negatives.
5. Only after this gate passes, proceed to bounded Alpha packaging. Production release still requires real KMS/HSM/PKI, provider adapters, authorization and independent live readback, security/load/chaos/DR and operational acceptance.

## 6. Non-negotiable semantic boundary

A source-task PASS only proves that the pinned independent checker accepted that source V6 replay input. It does not prove the relation. The relation-root result must remain INCONCLUSIVE until its semantic obligations have an independently specified, formalized and adversarially tested checker. Do not loosen this gate to make integration tests return SATISFIED.
