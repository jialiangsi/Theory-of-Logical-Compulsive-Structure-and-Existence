# Proof Replay Input Bundle — current schema v6 (historical v1 filename)

Status: IMPLEMENTED REFERENCE CONTRACT / NOT YET PRODUCTION-ACCEPTED

## Purpose

The bundle is the canonical, content-addressed transport object for replaying a finite-rule/2 proof outside the worker process. It closes the gap in which a subprocess received only plan/task/proof/certificate metadata but could not independently reconstruct the source facts, rule bodies, target contract, or immutable open-domain scope.

A bundle is an input package, not a proof. A valid bundle digest proves only that the package bytes match that digest. It does not prove that signatures are trusted, evidence is true, the certificate is valid, or the checker is correct.

## Payload contents

Schema identifier: `lcse-proof-replay-input/6`. Schemas v1–v5 are historical and are not silently reinterpreted as v6. V6 adds bounded transitive ecological proof-reference attestations (P_id receipt roots and recursively linked local proof-source certificates), typed hydration of those attestations, and complete old/new committed scope snapshot binding.

The canonical body contains:

1. Trust-profile reference and bundle creation timestamp.
2. Full ProofRevalidationPlan and selected ProofRevalidationTask.
3. Historical LocalProofRecord and typed ProofCertificateV2 DAG.
4. Immutable old/new OpenDomainScopeSnapshot objects when scope references exist. Production mode requires both snapshots and exact equality between each snapshot's LocalScope projection and the scope being replayed.
5. Tenant-bound EvidenceStoreSnapshot, including claims, evidence records, source verification receipts and signed revocation receipts. Source snapshot and scoped projection digests are rechecked.
6. Full tenant-scoped RuleStoreSnapshot, including every RuleRecord and its RulePublicationReceipt, plus exact RuleRecord + RulePublicationReceipt + FiniteRuleExpressionV2 artifacts for every unique rule/version/digest referenced by the certificate. The full registry snapshot allows the receiving checker to replay active/suspended/revoked rule state and conflict/refinement policy, not merely trust the worker's selected rule subset.
7. Signed ProofTargetContract for the proposed new scope. `expected_assignment_digest` binds only the final proof-output assignment; `relation_constraint_assignment_digest` separately binds `LocalScope.relation_constraints_digest`; `ecological_relation_artifact_digest` binds the typed ecological proof artifact. These domains are never interchangeable.
8. Optional typed ecological-relation proof artifact(s), required whenever the committed new scope contains an ecological relation constraint. The current implementation permits exactly one such constraint per target contract.
9. Canonical SHA-256 bundle digest over the complete body.

The builder rejects source-store integrity failures, tenant-context mismatches, missing rule artifacts, missing evidence/claims, mismatched scope snapshots, target-contract scope mismatch, certificate/proof binding mismatch, malformed signatures/receipts and size-limit violations before returning a bundle.

## Trust model

The worker is not a trust authority. The independent checker must:

- Recompute the canonical bundle digest.
- Validate the schema and every cross-reference independently.
- Verify old/new scope snapshots against its own trusted OpenDomain snapshot chain or pinned snapshot-verification policy.
- Verify every rule publication receipt in the complete rule registry snapshot, then enforce rule status, validity windows, conflict/refinement constraints and exact certificate rule bindings. Also verify evidence source receipts, revocation receipts and target-contract signatures using keys from its own pinned trust profile.
- Re-evaluate the finite-rule expressions and certificate DAG; never accept a worker-supplied PASS flag.
- Return exact dependency/evidence/assumption sets and the bundle digest it actually replayed.
- Return INCONCLUSIVE on unsupported schema/semantics, missing trust material, resource exhaustion, invalid signatures, ambiguous evidence or timeout.

No signing key or secret is included in the bundle. The trust_profile_ref is only a selector; the receiving checker must resolve it to independently controlled trust roots. Current HMAC implementations are reference/test authorities, not a production public-key trust deployment.

## Checker process protocol

- Legacy metadata-only request: LCSE-PROOF-CHECKER/1.
- Bundle-aware request: `LCSE-PROOF-CHECKER/5`, carrying the complete canonical V6 `input_bundle` (including the full rule registry snapshot and transitive proof-reference attestations).
- A bundle-aware response must include input_bundle_digest inside the decision. The subprocess adapter rejects missing or mismatched echoes.
- The executor additionally requires the returned CheckerDecision.input_bundle_digest to equal the exact bundle digest built for the task before asking the receipt signer to attest the result.

The process adapter enforces command allowlisting, no shell, a restricted environment, process-group kill, timeout/heartbeat, CPU/address-space/file-size/file-descriptor/process limits, and bounded output. It is defense in depth only. Production still requires a separately controlled container/VM identity, network egress denial, read-only filesystem, syscall/seccomp policy, immutable checker image provenance, pinned trust material, KMS/HSM custody and deployment-level resource/availability controls.

## Important limitations

- The canonical V6 builder, strict payload hydration, reference worker and resource-bounded subprocess adapter are implemented. The remaining V6 closure gate is a single fully valid end-to-end fixture combining the real signed P_id receipt/revocation, A→B→C local proof-source attestations, V4 ecological artifact, committed scopes, canonical serialization and the actual isolated subprocess worker. The current V4/V6 builder fixture still stubs full semantic validation, while the real cryptographic multi-hop fixture still invokes the trust-profile verifier in-process.
- Evidence, evidence-revocation, rule-publication and local proof-target-contract authorities still include HMAC reference implementations. P_id identity contracts/receipts/revocation and local proof-revalidation receipts can be verified with pinned Ed25519 public keys; the worker trust profile accepts legacy HMAC-SHA256 and explicit Ed25519 source-replay verification. A production public-key authority registry, governed profile publication, key rotation/revocation, KMS/HSM custody and independent trust-root distribution remain.
- The PostgreSQL runtime factory can opt into the independent path by supplying an independent checker and a pinned trust_profile_ref. It then constructs the bundle builder from the same tenant-scoped stores and requires committed old/new scope snapshots. The default remains the in-process reference checker.
- The bundle is currently scoped to finite-rule/2 compositional proof replay. It is not a universal SIR execution artifact and does not establish arbitrary-domain completeness.
- Passing unit/CI tests does not establish production deployment acceptance.

## Required acceptance tests before production use

1. Differential replay against a second checker implementation.
2. Mutation tests for every field and every reference edge, including cross-tenant substitution.
3. Signature tampering, key rotation, expired/revoked key, expired evidence, revoked evidence and stale target contract tests.
4. Canonical JSON duplicate-key, oversized nesting, huge integer, non-finite number and decompression-bomb tests.
5. Timeout, OOM, CPU exhaustion, child-process escape, filesystem/network access and process-kill tests under the actual production sandbox.
6. Reproducible checker image build, SBOM/signature verification, deployment attestation and trust-profile pinning.
7. End-to-end PostgreSQL lease fencing, bundle retrieval, independent checker replay, receipt signing and proof registry promotion under crash/retry/duplicate delivery.


## Schema v2 target-contract binding

The v2 target contract carries two independent optional digests. `expected_assignment_digest` is checked against the independent checker’s root output assignment. `relation_constraint_assignment_digest` is checked against the new LocalScope relation-constraint snapshot and participates in scope replay compatibility. Ecological precondition builders populate the latter and leave the former unset unless an output assignment is separately specified. The HMAC/Ed25519 signature and contract content address cover both fields. The bundle validator and SIR/0.2 validator enforce the relation-specific field; the compositional checker preserves the proof-output field for final certificate validation.

This schema change does not itself implement ecological relation semantics. The current worker still replays finite-rule/2 certificate DAGs; relation-specific proof-obligation manifests require a typed artifact and independent semantic evaluator before any ecological relation can become admissible.


## Schema v3 ecological relation proof artifact

The v3 bundle can carry a content-addressed `EcologicalRelationProofArtifact`. It binds the relation kind/ref, participant structures, R(Sn) basis, obligation manifest, required proof refs, stable scope-basis digest, raw evidence snapshot digest, complete rule-registry snapshot digest, certificate digest and obligation-to-certificate-node output bindings. Each binding names the exact node(s), expected `ECOLOGICAL_OBLIGATION:<kind>:PROVEN` effect and output digest. The artifact digest is separately covered by the signed ProofTargetContract.

The bundle validator checks artifact/scope/constraint/certificate/snapshot/target-contract consistency and refuses ecological target contracts without artifacts. The isolated finite-rule checker still has to replay the complete certificate DAG; an artifact or its digest is not proof by itself. Production-grade ecological admission additionally requires an independently pinned, trusted ecological rule profile mapping each obligation kind to approved rule identities and versions. That profile and full OpenDomainPipeline gate integration are not yet complete. Until then, ecological constraints remain non-admissible and OpenDomainPipeline returns UNKNOWN/INCONCLUSIVE.


## Bundle-aware in-process checker and ecological fail-closed boundary

The reference `FiniteRuleCompositionalCertificateChecker.check_with_bundle` now requires a pinned `trust_profile_ref`, validates the exact plan/task/proof/certificate binding, independently reads the evidence and full rule snapshots, verifies the signed target contract against its own target store, and requires old/new committed scope snapshot readback. It checks the exact rule artifacts referenced by the certificate before replaying. Snapshot comparisons exclude only volatile top-level `created_at`; all content, tenant, receipt and digest fields remain compared.

An optional `ecological_relation_profile_verifier` is an explicit trusted extension point. If a bundle contains ecological relation artifacts and no verifier is configured, the in-process checker returns INCONCLUSIVE. A configured verifier must independently authorize the exact bundle's obligation-to-rule semantics; a structurally valid artifact is not itself proof.

The shipped HMAC reference worker (`proof_checker_worker.evaluate_bundle`) now requires an exact ecological obligation-to-rule allowlist in its deployment-controlled trust profile whenever ecological artifacts are present. The profile maps each relation kind and every obligation kind to approved `(rule_ref, rule_version, rule_digest)` triples; the artifact's node bindings must match those triples, and the ordinary independent certificate/evidence/rule replay still has to pass. Missing profile entries return INCONCLUSIVE; a mismatched rule binding returns FAIL. This makes the semantic authority explicit rather than trusting the artifact's own rule labels. The HMAC profile remains a reference/test trust root, not a production PKI/KMS deployment. The OpenDomainPipeline's ecological gate remains UNKNOWN / INCONCLUSIVE until that profile and a fully trusted replay path are implemented.


The optional `ecological_rule_profiles` trust-profile field is an array of relation-kind entries. Each entry contains the exact obligation-kind set and approved rule triples for each obligation. Profile entries are unique per relation kind; obligation entries and rule triples must be non-empty, canonical and digest-valid. A production rollout must replace the file-based HMAC reference authority with independently governed signed profile publication, key rotation/revocation and auditable approval.


## Current V6 transitive proof-source and worker boundary

- The V6 payload carries a sorted, bounded set of `EcologicalProofReferenceAttestation` records. Direct proof-reference bindings must match the artifact exactly; local proof dependencies must form an exact acyclic closure with no missing, orphaned, duplicate or unconsumed source edges. The closure has explicit node and depth limits.
- A P_id leaf binds the participant identity contract, identity record/receipt and signed revocation snapshot. A local proof-source node binds its historical `LocalProofRecord`, `ProofCertificateV2`, immutable source `OpenDomainScopeSnapshot`, signed `ProofTargetContract`, revalidation task/receipt and source replay digest. The worker independently checks the pinned authority, receipt signature, target contract, scope projection and dependency closure.
- The worker accepts HMAC-SHA256 local source replay authorities for compatibility and Ed25519 public-key-only authorities for asymmetric receipt verification. Trust-profile private signing keys are never transported in the bundle.
- The V4 ecological artifact deliberately excludes the complete scope snapshot digest from its content-addressed body. V6 separately carries and validates the committed full scope snapshot and its exact `LocalScope` projection, preserving non-circular digest domains.
- The subprocess adapter's maximum request size is aligned to the V6 bundle byte limit plus a bounded JSON envelope allowance; the worker enforces the same request ceiling. This prevents a valid maximum-size bundle from being rejected solely because the parent and worker transport caps were smaller than the bundle contract.
- This path is proof transport and source-attestation verification, not ecological-relation semantic admission. Environment derivation remains `DECLARED_NOT_FORMALIZED`; missing semantic authority must remain INCONCLUSIVE and no relation may be promoted to `SATISFIED`.
