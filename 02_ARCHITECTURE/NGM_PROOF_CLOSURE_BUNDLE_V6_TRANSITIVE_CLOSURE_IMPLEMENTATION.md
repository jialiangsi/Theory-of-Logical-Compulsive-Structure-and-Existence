# Proof replay bundle v6 — bounded transitive source-proof closure

Status: IMPLEMENTED RESEARCH STRUCTURAL GATE / PARTIAL END-TO-END TRUST INTEGRATION. Code baseline: `250c841d0ae8ad22a99708489c61c985614ccad78bcac7b725067d89bba62865`. This is not Production GA and does not establish ecological relation semantics or global open-domain completeness.

## 1. Protocol

- Strict bundle schema: `lcse-proof-replay-input/6`.
- Isolated checker envelope: `LCSE-PROOF-CHECKER/5`.
- V6 extends v5's signed P_id revocation snapshots with a flat, bounded transitive proof-source closure graph.
- V5 payloads are not silently reinterpreted as v6.

## 2. Graph representation

Each typed `EcologicalProofReferenceAttestation` now carries `parent_proof_ref`:
- empty string: direct proof source bound by the relation artifact;
- non-empty: nested proof source bound to a typed dependency node in the parent local proof's source certificate.

The graph is transported as a flat list rather than recursively nested JSON. An edge is identified by `(parent_proof_ref, proof_ref)`. Repeated use of one proof source under multiple parents is permitted only when the complete canonical source payload is identical; each parent has its own certificate-node edge binding.

## 3. Exact closure and certificate-consumption checks

New reusable validator: `validate_proof_source_closure_graph`.

It checks:
- direct attestations exactly cover the artifact's proof-reference bindings;
- canonical attestation ordering and unique parent/proof edge pairs;
- same proof ref cannot carry conflicting source payloads;
- every nested parent exists and is a LOCAL_PROOF_CERTIFICATE source;
- P_ID_RECEIPT sources are leaves;
- for each local source, sorted `LocalProofRecord.dependency_refs`, signed `ProofTargetContract.required_proof_refs`, and nested child attestations are exactly equal;
- all attestations are reachable from direct artifact roots; orphan and missing dependencies fail;
- DFS rejects cycles and depth greater than 32; the bundle caps the total source attestations at 512;
- every nested edge maps to a non-root node in the parent source certificate;
- the node's exact assignment binds proof ref, source kind, participant, source scope digest, source certificate digest, source contract and source receipt;
- node rule ref/version/digest, expected output digest and versioned proof-reference effect match the edge binding;
- the node is consumed by a downstream node; the parent certificate validator enforces that the full DAG is connected to its root.

The shared `validate_nested_proof_source_edge` routine is used by both bundle validation and the isolated worker to avoid divergent structural interpretations.

## 4. Independent worker traversal

The worker now:
- indexes attestations by parent/proof edge;
- verifies canonical ordering, direct-root coverage and the complete reachable graph;
- applies the pinned source-kind rule policy to every direct and nested edge;
- recursively verifies every source, using P_id contract/receipt/revocation checks for P_ID leaves and pinned target-contract/revalidation-receipt checks for local proof sources;
- returns INCONCLUSIVE when any required source trust root is unconfigured, FAIL on any malformed/mismatched/revoked/cyclic/omitted source, and PASS only when every source path is verified;
- checks finite-rule artifact bindings for the relation certificate and every carried source certificate.

The local source proof's certificate must expose each external dependency as a typed proof-reference node, and that node must be consumed in the parent certificate DAG. A dependency name in metadata or assumptions alone is insufficient.

## 5. Tests and CI

Workflow `51196205520` passed at code baseline `250c841d0ae8ad22a99708489c61c985614ccad78bcac7b725067d89bba62865`:
- Python 3.11: **699 passed / 3 skipped**;
- Python 3.12: **699 passed / 3 skipped**;
- Python 3.13: **699 passed / 3 skipped**;
- PostgreSQL 16 tenant-RLS/store integration: **50 passed**.

New tests cover typed nested node consumption, output/source substitution, disconnected parent certificates, invalid self-parent refs, exact nested leaf closure, missing and orphan sources, cycle detection, and recursive worker traversal with the source signature verifiers isolated behind test doubles. P_id signatures/revocation and local source receipt verifiers have separate tests.

**Not yet covered:** a single end-to-end multi-hop fixture with real Ed25519 P_id authority + revocation keys, real signed local proof target contracts, real source replay receipts and the subprocess worker. This remains a release gate before claiming full cryptographic closure integration.

## 6. Remaining limitations

1. The current graph closes declared proof dependencies within the bounded certificate/attestation language. It does not establish that the declared dependency language is complete for every real-world proof domain.
2. Full multi-hop cryptographic integration testing with real source authorities and signed source replay receipts remains outstanding.
3. P_id revocation snapshots have bounded freshness and a locally pinned sequence floor; no production transparency/checkpoint distribution service, monotonic sequence persistence or rollback monitoring is deployed.
4. The thirteen ecological relation kinds still require individually approved formal semantics, falsifiers, scope/time/rank/precision rules, four-valued unknown/conflict handling and independent evidence.
5. The gate is not yet integrated as a durable two-phase OpenDomainPipeline transaction with an idempotent journal/outbox, recoverable linearization point and authoritative post-commit readback.
6. The process-isolated checker is not a hardened OS sandbox with syscall/network restrictions and enforced CPU/memory/time quotas.
7. Production PKI/KMS/HSM, key lifecycle, provider authenticity, cross-service consistency, backup/restore, chaos/load/security testing, SLOs and deployment operations remain open.

Until those gates close, relation outcomes remain UNKNOWN/INCONCLUSIVE unless a specific formal relation proof has passed its approved semantics. No Production GA or global open-domain completeness claim is permitted.
