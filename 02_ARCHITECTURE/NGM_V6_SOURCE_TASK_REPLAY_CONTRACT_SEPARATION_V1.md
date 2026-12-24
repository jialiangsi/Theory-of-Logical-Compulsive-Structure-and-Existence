# V6 source-task replay contract separation — engineering decision

Status: design constraint identified from the 2026-12-25 branch audit. No production PASS is claimed by this note.

## 1. Current evidence

The active branch is `research/ngm-handoff-adversarial-2026-12-24`. The latest code checkpoint `ae457dba7b0d27e73d12ec3c11cd1c119d8abba294c4b3feb4cdca48537daae5` is CI-green: Python 3.11/3.12/3.13 each report 812 passed and 5 skipped; PostgreSQL 16 reports 75 passed. The following observations are from source inspection at that exact code checkpoint.

The test `test_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding` already constructs:
- two real Ed25519 P_id receipts and identity contracts;
- a signed revocation snapshot;
- a relation-root V6 bundle;
- a P_id baseline attestation and a local proof source chain A→B→C;
- an isolated subprocess invocation with a separately pinned trust-profile file;
- tampering cases for a local receipt, P_id receipt, baseline P_id receipt, target contract and trust root.

It is an important integration fixture, but it is not yet the complete acceptance test:
1. The A/B/C source-task receipts are currently signed over a synthetic digest derived from `proof_ref`, `certificate_digest`, `source_scope_digest`, `source_contract_ref` and `plan_id`; this is not the digest of an actual V6 source-task bundle.
2. The test's root subprocess decision is explicitly expected to be `INCONCLUSIVE`. This is appropriate while the relation family remains `DECLARED_NOT_FORMALIZED`; it is not evidence of an accepted ecological relation conclusion.
3. The source-task V6 bundles are not independently replayed to PASS and then read back by their exact bundle digest before their receipts are placed into the root bundle.

Do not remove the `INCONCLUSIVE` semantic gate to make the test green. A trust-profile allowlist and valid cryptographic source closure do not formalize a relation's domain semantics.

## 2. Contract-role mismatch blocking actual source-task PASS

A V6 bundle currently has one `target_contract`, obtained by the builder from `plan.new_scope.target_contract_ref`. For a relation-root task this is the correct relation target contract: it binds the expanded relation scope, relation artifact, target assignment and expected relation conclusion.

A local source proof has a different target contract:
- `EcologicalProofReferenceAttestation.source_target_contract` is bound to the historical source proof's own `LocalScope`;
- it validates the source certificate's root structure/effect/assignment and exact dependency set;
- its contract reference is not the expanded relation scope's root target contract reference.

The generic V6 replay checker currently resolves and uses the expanded scope's single target contract for the source certificate as well. This conflates two distinct obligations:
- relation target contract: authorizes/checks the relation-root target in the expanded scope;
- source proof target contract: validates the source certificate's own declared target in its historical scope, while the checker independently evaluates whether its rules/evidence remain replay-compatible in the expanded scope.

A source certificate whose root output is `LOCAL_PROOF:PROVEN` cannot be checked against a relation contract whose expected effect is `ECOLOGICAL_RELATION:...:PROVEN`. Returning PASS by bypassing either contract would be unsound.

There is a second control-flow issue: the worker's relation semantic availability gate is currently applied to non-root source-task bundles as well as the relation-root bundle. The source-task path should perform its own certificate replay, but must not attempt to conclude the ecological relation. The root task alone runs the full relation source-closure and relation semantic gate.

## 3. Required V6 semantics

Keep the following roles separate:

| Object | Binding | What it proves |
|---|---|---|
| Relation target contract | Expanded relation scope and root certificate | The exact relation target, assignment and relation artifact are authorized and bound |
| Source proof target contract | Historical source proof scope and source certificate | The source proof's own output and dependencies are bound to its original target |
| Source-task V6 bundle | Source task, source proof/certificate, old/new scope snapshots, evidence/rules, both contract roles | The independent checker can replay that source proof in the expanded context without treating it as the relation conclusion |
| Source-task receipt | Exact source task + source bundle digest + checker identity/version + PASS | The pinned checker actually accepted that source replay input |
| Root V6 bundle | Relation-root task/certificate + relation target contract + P_id and transitive source attestations | The independent checker can verify the complete cryptographic source closure |
| Root relation decision | Root V6 replay + separately formalized relation semantics | Only this layer can produce a relation conclusion |

A source-task PASS is not a relation PASS. The root relation result must remain `INCONCLUSIVE` until its independently specified semantic checker is formalized and returns `PROVEN`.

## 4. Implementation sequence

1. Add a typed, optional source-proof target-contract field/role to V6 while preserving canonical compatibility for existing V6 payloads that omit it.
2. In bundle construction, resolve the source proof contract by the historical proof's exact `target_contract_ref`; validate it against the historical proof scope and certificate root. Keep the relation target contract bound to the expanded scope.
3. In the isolated worker, verify both contract signatures against its pinned trust profile. Use the relation contract for expanded-scope and relation-constraint compatibility; use the source contract for the source certificate's root output and dependency binding.
4. Apply relation-family semantic availability only to the relation-root task. A non-root task must still run the full finite-rule/evidence/P_id checks for its own certificate; it must not produce a relation conclusion.
5. Treat typed `ECOLOGICAL_PROOF_REFERENCE:` nodes as typed references only after exact binding, output digest, node consumption and dependency coverage checks. Their cryptographic source attestations are verified by the dedicated source-closure verifier; do not let a generic LLM or a generic rule allowlist substitute for that verifier.
6. Run source tasks A, B and C through the independent subprocess worker. Only after each returns PASS, sign its receipt over the exact V6 source-bundle digest and read the bundle back from the immutable bundle store by that digest.
7. Build the root V6 bundle from the provider's durable readback of those exact source bundles/receipts, then run it through the independent subprocess worker.
8. Preserve negative tests for signature tampering, revocation, omitted/extra edges, dependency mismatch, target/scope/tenant substitution, stale receipt, wrong trust root and digest mismatch.
9. Exercise the same path through the admission coordinator and PostgreSQL bundle/revalidation stores. The root gate must read back every source task, receipt and bundle digest before any admission result.

## 5. Acceptance criteria

- Source A/B/C each have an actual V6 bundle and an isolated subprocess PASS decision.
- Each source receipt's `input_bundle_digest` equals the exact immutable V6 bundle digest and is independently verified.
- The root V6 bundle contains real P_id receipts, signed revocation snapshot, baseline P_id evidence, the A→B→C certificate DAG, and the exact source-task receipts/digests.
- The root subprocess verifies the entire cryptographic source closure and echoes the exact root bundle digest.
- Tampering or omission fails closed.
- With ecological semantics not yet formalized, the root result is `INCONCLUSIVE`, never PASS.
- Only after the relation semantics are independently formalized and tested can the root result progress to `PROVEN` and admission be considered.

## 6. Scope and release boundary

This is a research-kernel integration gap, not evidence that the P_id, V6 bundle store, dependency DAG, provider or subprocess checker should be rebuilt. Reuse those existing components. The next implementation must be a narrow contract-role and worker-flow correction, followed by a genuine source-task fixture. Alpha deployment remains gated on this acceptance path; production-grade release additionally requires real external PKI/KMS, provider fencing/readback, multi-tenant security, load/chaos/DR and operations evidence.
