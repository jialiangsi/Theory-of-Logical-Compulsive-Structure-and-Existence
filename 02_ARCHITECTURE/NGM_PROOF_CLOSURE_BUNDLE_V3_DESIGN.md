# Ecological proof-closure bundle v3 — typed proof-reference DAG design

Status: V3 ARTIFACT STRUCTURE IMPLEMENTED; V4 REPLAY SOURCE-ATTESTATION PATH PARTIALLY IMPLEMENTED. This document remains the design rationale. See `NGM_PROOF_CLOSURE_BUNDLE_V4_IMPLEMENTATION.md` for the current code/test state and explicit blockers. Transitive local-proof closure, P_id revocation, approved relation semantics and the two-phase pipeline gate remain incomplete. No ecological relation may be marked SATISFIED.

## 1. Why v2 is not a complete proof closure

The current v2 artifact has typed participant P_id receipt bindings and obligation-to-certificate-node bindings. However, its `required_proof_refs` are still required to appear in certificate/node `assumption_refs`. That proves only that opaque strings were declared as assumptions; it does not prove that the referenced structures were independently established or consumed by the relation derivation.

A second mismatch remains: `ProofCertificateV2` deliberately rejects non-empty external `dependency_refs`, while the v1 admission gate traverses `LocalProofRecord.dependency_refs` and expects the relation-root proof to expose the constraint's required refs there. These two models cannot be composed by simply filling the external dependency list.

The fix must preserve the V2 certificate invariant: **the relation certificate is one bounded internal DAG; all dependencies are represented by typed internal proof-reference nodes and actual DAG input edges.** The external sources of those nodes are separately authenticated and replayed.

## 2. V3 typed proof-reference binding

Introduce an immutable `EcologicalProofReferenceBinding` for every member of the canonical `required_proof_refs` set. At minimum it binds:

- `proof_ref`: canonical obligation reference;
- `source_kind`: `P_ID_RECEIPT` or `LOCAL_PROOF_CERTIFICATE`;
- `participant_ref`: exact structure participant, when applicable;
- `source_certificate_digest`: source P_id or local proof certificate digest;
- `source_scope_digest`: exact scope in which the source proof was established;
- `identity_contract_ref` and `identity_receipt_ref` for P_id sources;
- `source_proof_ref` and `source_target_contract_ref` for local proof sources;
- `certificate_node_ref`: the unique internal node in the relation-root ProofCertificateV2 DAG;
- `rule_ref`, `rule_version`, `rule_digest`, and `expected_output_digest` for that node;
- the exact current relation `scope_snapshot_digest`, kept distinct from the relation-basis digest, plus evidence/rule snapshot digests against which the binding is being consumed.

The binding set must be canonical, duplicate-free and bounded. It covers the union of relation-specific `required_proof_refs` and the participant P_id proof refs declared by `participant_identity_bindings`, exactly. The target contract's `required_proof_refs` remains the relation-specific set; P_id prerequisites remain a separate typed category. A proof reference cannot be represented solely by a string in `assumption_refs`.

## 3. Required internal DAG semantics

Each mapped proof-reference node must have a typed output assignment that includes the exact `proof_ref`, `source_kind`, participant, source certificate digest, source scope digest, current relation scope/evidence/rule snapshot digests, and source receipt/contract references where applicable. Its effect is a versioned typed result such as `ECOLOGICAL_PROOF_REFERENCE:<proof_ref>:PROVEN`.

The node is not trusted because its output says PROVEN. The independent checker must evaluate the pinned rule and verify the typed inputs against the independently authenticated source proof context.

For every `EcologicalProofObligationBinding`:
- each required proof ref maps to exactly one proof-reference node;
- each obligation node must list the corresponding proof-reference node in `input_node_refs` (not merely in `assumption_refs`);
- the obligation rule must consume the typed output slots and derive its own expected effect;
- the relation-root node must consume all obligation nodes;
- all proof-reference and obligation nodes must be reachable from the root;
- no cycles, dangling nodes, duplicate mappings, node reuse across distinct proof refs, or unconsumed required proof refs are permitted.

The relation certificate's external `dependency_refs` remains empty. The root `LocalProofRecord` must not smuggle external dependency refs into a V2 certificate.

## 4. Two independently authenticated source kinds

### 4.1 Participant P_id receipt

The proof-reference verifier must independently validate the full signed P_id receipt and signed participant identity contract against pinned issuer/key identities, expiry, revocation policy, exact participant identity scope, P(S) certificate digest, candidate-language digest/completeness and checker identity. The relation DAG node binds the exact verified receipt and certificate digests. P_id proof refs are not re-run through the generic INSTANCE proof-revalidation worker; they are verified through the dedicated P_id trust path and must be current for the exact identity scope.

### 4.2 Local proof certificate

The proof-reference verifier resolves the exact LocalProofRecord and ProofCertificateV2, checks their proof/scope/certificate bindings, and requires a current new-scope replay PASS receipt for that proof ref. Its typed DAG node binds the source certificate digest and the verified revalidation receipt/result. The full transitive closure must be canonical, acyclic, bounded and represented in the binding set; an omitted transitive dependency makes admission INCONCLUSIVE.

## 5. Target contract separation

Extend the signed ProofTargetContract with a distinct canonical `required_proof_refs` field. Keep `required_assumption_refs` for genuine external assumptions only. The target contract must bind the exact proof-reference set or its canonical digest independently of generic assumptions.

The ecological artifact v3 must bind the target contract's proof-reference set, the proof-reference binding-set digest, participant identity binding-set digest, root certificate digest, relation constraint basis, proof-target assignment, and exact scope/evidence/rule snapshots. Artifact/contract/certificate content-addressing must be designed to avoid circular references; document the digest construction order and verify it independently.

## 6. Proof replay input bundle v4

The replay package must carry sufficient typed source material for an isolated checker to verify the closure without trusting the producer's in-memory stores:
- relation-root proof and ProofCertificateV2;
- exact ecological artifact v3 and target contract;
- each local dependency proof/certificate and the exact new-scope replay receipt/result required by the plan;
- each P_id receipt, participant identity contract and P(S) certificate needed to verify its binding;
- immutable old/new scope snapshots, evidence snapshot, rule snapshot and rule artifacts;
- pinned trust-profile reference and bounded verification policy.

The bundle validator must enforce tenant/scope identity, canonical ordering, exact set coverage, no duplicates, size/depth/count budgets, digest consistency, validity windows and revocation inputs. The worker must independently re-verify every source signature and replay every local proof certificate before evaluating the relation-root DAG.

## 7. Admission order and fail-closed outcomes

1. Resolve the exact immutable scope and signed target contract.
2. Verify the artifact and the exact required proof-reference set.
3. Verify every P_id receipt/contract/certificate independently.
4. Verify every local proof source and its current-scope replay receipt; recursively close all transitive dependencies.
5. Reconstruct and verify the immutable evidence/rule/scope snapshots and revocation state.
6. Independently replay the relation-root ProofCertificateV2 DAG, checking that every proof-reference node is consumed by its obligation node and every obligation feeds the root.
7. Re-read the committed scope, proof records, certificates and receipts; compare exact digests.
8. Only then may the admission gate return SATISFIED.

Missing, unknown, conflicting, stale, revoked, incomplete, cyclic, over-budget, cross-tenant, untrusted, partially replayed, or readback-mismatched inputs remain INCONCLUSIVE or FAIL. No candidate admission or side-effect execution may occur on those outcomes.

## 8. Relation semantics are a separate mandatory gate

The v3 proof-reference model does not formalize the thirteen ecological relation kinds. Each relation kind still requires an independently reviewed formal semantic contract: typed inputs, necessary/sufficient truth conditions, scope/rank/time/precision constraints, falsifiers, conflict/unknown behavior, and an approved rule profile. `PRECONDITIONS_READY_FOR_PROOF_CHECK` is only a shape/precondition result, not a formalized relation semantics result. Until the semantic registry says FORMALIZED under an approved authority, the admission result remains INCONCLUSIVE regardless of a structurally valid proof bundle.

## 9. Required adversarial verification

Tests must cover:
- missing, duplicate, substituted and cross-tenant proof-reference bindings;
- proof ref present only in assumptions but absent from DAG inputs;
- binding node unreachable from the relation root;
- obligation node not consuming its required proof-reference node;
- incorrect participant, scope, source certificate, receipt, rule or output digest;
- missing/expired/revoked P_id receipt or identity contract;
- missing/stale/revoked local proof replay receipt;
- omitted, duplicated, cyclic, stale and over-budget transitive closure;
- partial PASS, UNKNOWN, CONFLICT and resource exhaustion;
- artifact/target-contract/certificate digest cycles or substitution;
- evidence/rule/scope snapshot drift between build, replay and readback;
- crash, duplicate delivery, stale worker lease/fencing token and immutable-store readback mismatch;
- proof refs incorrectly placed in `assumption_refs` or external `dependency_refs`;
- explicit proof that no candidate admission or execution is possible unless the complete closure gate and formal relation semantics both pass.

## 10. Versioning and migration

Do not reinterpret artifact v2 or replay bundle v3 in place. Introduce artifact schema v3 and replay bundle schema v4 with strict parsers. Keep old versions readable only for audit/replay where needed; they cannot satisfy the v3 proof-closure gate. Forward-only PostgreSQL migrations 043/044 require the v3 typed binding array and exact scope snapshot digest; the artifact store verifies both named CHECK constraints at startup in addition to tenant RLS. The signed target contract separately binds `required_proof_refs`. Existing artifact records remain immutable.

## 11. Non-claims

This design does not establish global/open-world P(S) completeness, formal truth for any ecological relation, universal LCSE theorem validity, production key custody, or Production GA. It defines the missing proof-closure protocol needed before ecological relation admission can become operational.


## 12. Implementation status at 2026-12-23

The v3 typed artifact binding structure is implemented in the research branch, and the proof replay transport has advanced to strict schema `lcse-proof-replay-input/4`. Bundle v4 transports typed P_id/local-proof source attestations and the independent worker verifies configured source signatures and exact scope bindings.

This does **not** close the transitive local-proof dependency graph: the worker intentionally returns INCONCLUSIVE for source proofs with external dependencies or required proof refs. P_id revocation enforcement, formal semantics for each ecological relation kind, and durable two-phase admission are also outstanding. The current CI evidence and implementation boundary are recorded in `NGM_PROOF_CLOSURE_BUNDLE_V4_IMPLEMENTATION.md` and checkpoint section 21.
