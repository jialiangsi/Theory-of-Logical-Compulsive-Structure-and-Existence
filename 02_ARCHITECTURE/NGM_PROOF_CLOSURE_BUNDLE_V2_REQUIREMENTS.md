# Ecological proof-closure bundle requirements — v2

Status: NOT IMPLEMENTED; mandatory blocker before any ecological relation can be admitted.

## 1. Defect found during integration audit

The current ProofReplayInputBundle v3 carries one LocalProofRecord, one ProofCertificateV2, one target contract and at most one ecological relation artifact. The ecological artifact's certificate_digest is bound to the relation-root certificate. The current bundle builder resolves the same ecological target contract/artifact for every proof-revalidation task in the scope.

Consequently, independently replaying each required LocalProofRecord as a separate task under the same ecological target contract cannot be assumed to work: dependency proofs normally have distinct certificate digests, while the artifact is bound to the root certificate. Omitting the artifact is also rejected by the v3 bundle validator when the target contract carries an ecological artifact digest.

This is a real protocol/data-model gap. The newly added admission gate and forced-dependency replay option define a fail-closed acceptance contract, but the existing replay-bundle builder does not yet provide a complete executable path for that multi-proof closure. Do not treat the gate as production-ready or mark ecological relations SATISFIED until this gap is closed and adversarially tested.

## 2. Required v4 bundle model

The next bundle schema must carry a typed, bounded proof-closure package rather than silently reusing one ecological artifact for unrelated proof certificates. It must support:

- one relation-root proof and its root ProofCertificateV2;
- each required dependency proof as a typed immutable LocalProofRecord plus its own ProofCertificateV2;
- exact proof-ref to certificate-root/node binding;
- exact per-proof scope, evidence snapshot, rule snapshot, target contract and checker trust-profile binding;
- recursive dependency closure with cycle detection, canonical ordering, maximum depth/count/bytes and tenant isolation;
- revocation status and validity windows for every proof, evidence record, rule publication and target contract;
- independent replay of every proof certificate, or a single composed DAG in which every proof-ref conclusion is explicitly bound to independently checked certificate nodes;
- a root relation certificate that consumes only the independently verified dependency outputs, never opaque assumption strings;
- a signed receipt that binds the complete closure bundle digest and the exact set of replayed proof refs/certificate digests.

## 3. Two valid implementation strategies

### Strategy A — dependency bundle with multiple independently replayed certificates

Each required proof carries its own immutable certificate and trust inputs. The isolated checker replays all dependency certificates first, verifies their exact outputs, then checks the relation-root certificate against those outputs. The signed receipt binds the complete bundle and all outcomes.

### Strategy B — one compositional certificate DAG

All dependency proofs and the relation conclusion are represented as distinct nodes in one acyclic certificate DAG. The typed artifact maps each required proof_ref to the exact node/root and output digest that proves it. The checker verifies every node and rule mapping. The relation-root nodes may consume only those proven outputs. Opaque proof_ref strings cannot stand in for proof nodes.

Either strategy must prove dependency closure, not merely check that references appear in certificate.assumption_refs.

## 4. Admission invariants

1. The relation-root LocalProofRecord's dependency_refs must match the canonical direct dependency set declared by the artifact/constraint.
2. The transitive closure must be complete, acyclic, bounded and tenant/scope consistent.
3. Every dependency conclusion must be independently verified under the exact current scope and frozen evidence/rule snapshots.
4. Every dependency proof must be current; a historical proof in an old scope is never automatically reusable.
5. The relation-root certificate must consume the verified dependency conclusions, not the old proof-ref labels.
6. Any missing, stale, revoked, conflicting, unknown, untrusted or resource-limited dependency makes the relation INCONCLUSIVE.
7. Replay PASS is not admission; only the independent gate may return SATISFIED after all closure and target-contract checks.

## 5. Required tests

- distinct root and dependency certificates with a complete valid closure;
- root certificate references a dependency but no dependency certificate is supplied;
- dependency certificate digest substituted or output digest changed;
- direct dependency set differs from the artifact;
- transitive dependency omitted, duplicated, cyclic or over limit;
- old-scope dependency proof supplied without a new-scope replay;
- evidence/rule/target contract revoked or changed between bundle build, replay and readback;
- cross-tenant proof, artifact, receipt or certificate;
- partial PASS with one dependency UNKNOWN/FAIL;
- duplicate delivery, worker crash, stale fencing token and readback mismatch;
- generic checker without pinned ecological semantic profile;
- prove that no candidate admission or execution occurs unless the complete closure gate returns SATISFIED.

Until the v4 closure package and these tests pass, the OpenDomainPipeline ecological relation gate must remain UNKNOWN/INCONCLUSIVE.

## 8. Mandatory compatibility with ProofCertificateV2

The current `ProofCertificateV2` explicitly rejects non-empty external `dependency_refs`; its supported compositional model is an internal certificate DAG. `ProofRevalidationCheckerExecutor` also requires the certificate's dependency refs to equal the `LocalProofRecord.dependency_refs`. Therefore a design that stores required ecological proof refs only as external `LocalProofRecord.dependency_refs` cannot pass the V2 certificate validator. The V1 ecological artifact currently puts `required_proof_refs` into certificate/node `assumption_refs`; that proves only that the strings were declared as assumptions, not that those proofs were derived.

The recommended V2 path is therefore **Strategy B: one compositional certificate DAG**, not a collection of unrelated certificates hidden behind one artifact.

### 8.1 V2 artifact proof-reference bindings

Introduce an `EcologicalProofReferenceBinding` with at least:

- `proof_ref`: canonical stable proof obligation/reference;
- `certificate_node_ref`: exact internal DAG node that proves this proof_ref in the current scope;
- `obligation_kind`: approved typed proof kind (for example participant P_id validity or participant independence);
- `rule_ref`, `rule_version`, `rule_digest`: exact pinned derivation rule;
- `expected_output_digest`: digest of the node's typed output;
- `participant_ref` and current `scope/evidence/rule snapshot digests`.

The mapped node must have a typed output assignment containing the exact proof_ref, participant, scope, evidence and rule snapshot digests, and an approved effect such as `ECOLOGICAL_PROOF_REFERENCE:<proof_ref>:PROVEN` (or a typed obligation effect plus an explicit proof_ref assignment). The checker must actually evaluate the node's rule, not trust the output label.

### 8.2 DAG composition rules

- Every `required_proof_ref` in the relation constraint must map to exactly one canonical proof-reference binding (or to a documented set of proof nodes for a multi-part proof).
- The relation obligation node's `input_node_refs` must include the mapped proof-reference nodes it consumes. It must not rely on those refs appearing only in `assumption_refs`.
- The root relation node must consume all required relation-obligation nodes.
- Every node is reachable from the certificate root; no dangling/unreachable proof node, cycle, duplicate proof_ref mapping or node reuse outside the declared composition is allowed.
- `ProofCertificateV2.dependency_refs` and the root `LocalProofRecord.dependency_refs` remain empty when all dependencies are internal DAG nodes. `certificate.assumption_refs` must not contain the required proof refs as opaque unresolved assumptions.
- The target contract must bind the required proof-ref set separately from generic external assumptions (prefer a versioned `required_proof_refs` field or a canonical proof-reference-set digest).
- The checker trust profile pins each proof-reference rule and relation-obligation rule. The receipt signs the exact complete bundle digest and proof-ref/node/output mapping.

The current V1 gate's recursive `LocalProofRecord.dependency_refs` traversal is a separate external ProofRegistry design path; it is not compatible with the current V2 compositional certificate contract and must be replaced or explicitly version-gated before V2 ecological admission is enabled.

## 9. Current admission gate remains deliberately non-operational

The current relation semantic registry reports `DECLARED_NOT_FORMALIZED` for all thirteen ecological relation kinds. The gate therefore blocks before any proof status can become SATISFIED. In addition, the current V1 artifact does not bind required proof refs to independently checked internal DAG nodes, and the V2 external-dependency restriction prevents the gate's external-closure path from becoming a valid PASS. These are deliberate fail-closed blockers, not a test failure to be bypassed.


## 10. Implementation status update — 2026-12-23

This document remains the historical defect/requirements record for bundle v2. The current engineering branch has partially implemented the Strategy B structural foundation as **ecological relation artifact v3**:

- a typed `EcologicalProofReferenceBinding` maps each relation proof ref and each participant P_id prerequisite to a unique certificate DAG node;
- every obligation node must consume the mapped proof-reference nodes through actual `input_node_refs`;
- P_id node bindings are cross-checked against the participant identity receipt/contract/certificate bindings;
- relation-specific `required_proof_refs` are distinct from participant P_id prerequisite refs;
- `ProofTargetContract.required_proof_refs` is now signed and separate from `required_assumption_refs`;
- the ecological admission gate requires artifact v3, an empty external dependency list on the relation root, and exact resolution of local proof references and participant P_id references;
- PostgreSQL migrations 043/044 enforce the v3 proof-reference payload shape and exact scope-snapshot digest; the artifact store now checks these named CHECK constraints at startup while preserving immutable v2 records.

This is **not the complete proof-closure implementation**. The current replay bundle remains schema v3 and does not transport the full signed P_id identity contracts/receipts and all local dependency proof source materials to an isolated checker. The reference worker therefore returns INCONCLUSIVE for artifact-v3 proof-reference bindings rather than treating the typed node metadata as authenticated proof. This fail-closed behavior is intentional.

The next required step is the proof-replay input bundle v4 source-attestation package described in `NGM_PROOF_CLOSURE_BUNDLE_V3_DESIGN.md`. The independent checker must verify each source proof and signature, replay the relation-root DAG, and bind the complete closure digest into the signed receipt. The relation semantics registry also remains a separate mandatory blocker: no relation kind may be admitted while its formal semantics status is not FORMALIZED.

Do not describe artifact v3 as production proof closure, and do not promote any ecological relation to SATISFIED on the basis of the structural artifact alone.
