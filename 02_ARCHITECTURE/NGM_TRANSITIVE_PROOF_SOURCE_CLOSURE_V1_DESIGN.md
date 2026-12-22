# NGM transitive proof-source closure graph v1 — design contract

Status: STRUCTURAL GRAPH VALIDATOR AND RECURSIVE WORKER PATH IMPLEMENTED IN V6; FULL MULTI-HOP CRYPTOGRAPHIC INTEGRATION REMAINS A RELEASE GATE. See `NGM_PROOF_CLOSURE_BUNDLE_V6_TRANSITIVE_CLOSURE_IMPLEMENTATION.md` for the exact code/test boundary.

## 1. Problem statement

The current v5 checker authenticates direct relation proof-reference sources, but it deliberately returns INCONCLUSIVE when a LOCAL_PROOF_CERTIFICATE source has non-empty `LocalProofRecord.dependency_refs` or `ProofTargetContract.required_proof_refs`.

A direct source receipt is not enough to establish a transitive dependency chain. The checker must prove that every dependency is:
1. named by the parent local proof and its signed target contract;
2. represented by a typed proof-reference node in the parent certificate DAG;
3. consumed by the parent derivation through real DAG input edges;
4. backed by its own authenticated source attestation;
5. recursively closed to leaf P_id receipts or dependency-free local proofs;
6. within one exact tenant and the permitted scope lineage.

## 2. Flat bounded graph, not recursive JSON nesting

The next bundle version should transport a flat list of typed `EcologicalProofReferenceAttestation` records. Each record gains `parent_proof_ref`:
- empty string means a direct source of the relation-root artifact;
- otherwise it names the local source proof whose certificate contains the typed dependency node.

A direct artifact binding continues to map a required relation proof ref to a node in the relation-root certificate. A nested attestation's binding maps its proof ref to a typed node in the parent local proof's source certificate.

The graph is keyed by the edge pair `(parent_proof_ref, proof_ref)`. The same proof source may be referenced by multiple parents; each parent edge has its own certificate-node binding. Repeated source material for the same proof ref must be byte-for-byte canonical-equivalent across attestations.

## 3. Exact closure invariants

For each ecological relation artifact:
- direct attestations (`parent_proof_ref == ""`) exactly cover the artifact's proof-reference bindings;
- no duplicate edge pair is allowed;
- every nested parent ref resolves to a LOCAL_PROOF_CERTIFICATE attestation;
- a P_ID_RECEIPT attestation is a leaf and cannot have children;
- for each local source proof, its sorted `dependency_refs` exactly equal its signed target contract's `required_proof_refs`;
- child attestations for that parent exactly cover that dependency set;
- every attestation is reachable from a direct artifact proof ref; orphan source attestations are rejected;
- cycles, self-dependencies, duplicate nodes, mismatched shared source payloads and cross-tenant edges are rejected;
- maximum closure size 512 attestations and maximum dependency depth 32 (initial bounded defaults).

## 4. Parent-certificate consumption contract

For every nested child edge, the parent source certificate must contain the exact `certificate_node_ref` named by the child binding. That node must:
- be a non-root node in the parent certificate DAG;
- bind the child's exact proof ref, source kind, participant ref, source scope digest, source certificate digest, source contract ref and source receipt ref in its typed assignment;
- have the exact rule ref/version/digest and expected output digest from the binding;
- emit the versioned effect `ECOLOGICAL_PROOF_REFERENCE:<proof_ref>:PROVEN`;
- be consumed by at least one downstream certificate node via `input_node_refs`;
- be reachable from the parent certificate root (the V2 certificate validator already rejects disconnected DAG nodes).

The independent finite-rule checker must validate the parent certificate's actual rule semantics. A proof-ref string in assumptions or a dependency list without a corresponding typed node and input edge is never sufficient.

## 5. Source verification

- P_ID_RECEIPT leaves require the signed identity contract, identity record/receipt, independent signed revocation snapshot, exact participant identity scope and separately pinned authority keys.
- LOCAL_PROOF_CERTIFICATE nodes require the source proof/certificate, exact source scope snapshot, signed target contract, revalidation task, PASS receipt and replay-bundle digest. The task must be part of the same replay plan and its new scope must equal the relation's exact current scope.
- A missing trust root is INCONCLUSIVE; invalid signature, expiry, revocation, tenant mismatch, altered payload, scope mismatch or certificate-node mismatch is FAIL.
- The worker traverses the graph with DFS, memoization and an explicit visiting set. It must never recurse without the configured depth/node budgets.

## 6. Bundle versioning and validation

Use a new strict replay bundle schema version and checker protocol version. Do not reinterpret v5 payloads. Bundle validation must:
- hydrate only exact typed fields;
- check canonical attestation payload equivalence for repeated proof refs;
- enforce exact direct coverage and exact nested dependency coverage;
- check the edge-node assignments and real input-edge consumption;
- reject orphan, duplicate, cyclic, over-depth, over-budget and cross-tenant graphs;
- include every source certificate's evidence refs, claims and rule artifacts in the frozen snapshots;
- bind every source replay receipt to its exact source replay-bundle digest.

## 7. Adversarial acceptance matrix

Required tests:
- two-level and multi-level valid closure ending in P_id leaves;
- shared dependency referenced by two parents with distinct edge nodes but identical source material;
- missing child, extra child, duplicate edge, duplicate proof ref with different source payload;
- child attached to wrong parent, wrong source certificate digest, wrong scope/tenant;
- proof ref only in assumptions, typed node omitted, node not consumed by any parent, wrong output effect/digest/rule;
- self-cycle, two-node cycle, deep cycle, excessive depth and excessive node count;
- missing/expired/revoked P_id leaf, stale revocation snapshot, missing authority;
- local source missing PASS receipt, stale task, changed scope, changed replay-bundle digest;
- partial replay, UNKNOWN/CONFLICT, lease expiry/fencing, crash/recovery and readback mismatch;
- ensure no admission or side-effect execution can occur unless the full graph and formal relation semantics pass.

## 8. Non-claims

This graph only closes the proof-source dependency graph within a bounded, declared language and scope. It does not prove global/open-world P(S) completeness, does not formalize any ecological relation kind, and does not replace production PKI/KMS, revocation transparency, hardened checker isolation or durable two-phase admission.


## 9. V6 implementation status

The research branch now implements the flat `parent_proof_ref` attestation graph, exact direct and nested dependency coverage, same-source payload consistency, parent-certificate typed node consumption, cycle/orphan/depth/node-budget checks, and recursive isolated-worker source verification. The strict bundle and checker protocols are `lcse-proof-replay-input/6` and `LCSE-PROOF-CHECKER/5`.

The structural validator and recursive worker path have unit tests. A single full multi-hop integration fixture using real Ed25519 identity/revocation authorities, signed local target contracts, source replay receipts and the subprocess worker is still required before treating this as fully cryptographically integrated. Production trust distribution, hard sandboxing and approved relation semantics remain separate gates.
