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