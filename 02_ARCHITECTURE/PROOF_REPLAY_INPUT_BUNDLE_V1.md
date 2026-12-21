# Proof Replay Input Bundle v1

Status: IMPLEMENTED REFERENCE CONTRACT / NOT YET PRODUCTION-ACCEPTED

## Purpose

The bundle is the canonical, content-addressed transport object for replaying a finite-rule/2 proof outside the worker process. It closes the gap in which a subprocess received only plan/task/proof/certificate metadata but could not independently reconstruct the source facts, rule bodies, target contract, or immutable open-domain scope.

A bundle is an input package, not a proof. A valid bundle digest proves only that the package bytes match that digest. It does not prove that signatures are trusted, evidence is true, the certificate is valid, or the checker is correct.

## Payload contents

Schema identifier: `lcse-proof-replay-input/1`.

The canonical body contains:

1. Trust-profile reference and bundle creation timestamp.
2. Full ProofRevalidationPlan and selected ProofRevalidationTask.
3. Historical LocalProofRecord and typed ProofCertificateV2 DAG.
4. Immutable old/new OpenDomainScopeSnapshot objects when scope references exist. Production mode requires both snapshots and exact equality between each snapshot's LocalScope projection and the scope being replayed.
5. Tenant-bound EvidenceStoreSnapshot, including claims, evidence records, source verification receipts and signed revocation receipts. Source snapshot and scoped projection digests are rechecked.
6. Full tenant-scoped RuleStoreSnapshot, including every RuleRecord and its RulePublicationReceipt, plus exact RuleRecord + RulePublicationReceipt + FiniteRuleExpressionV2 artifacts for every unique rule/version/digest referenced by the certificate. The full registry snapshot allows the receiving checker to replay active/suspended/revoked rule state and conflict/refinement policy, not merely trust the worker's selected rule subset.
7. Signed ProofTargetContract for the proposed new scope.
8. Canonical SHA-256 bundle digest over the complete body.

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
- Bundle-aware request: LCSE-PROOF-CHECKER/2, carrying input_bundle (including the full rule registry snapshot).
- A bundle-aware response must include input_bundle_digest inside the decision. The subprocess adapter rejects missing or mismatched echoes.
- The executor additionally requires the returned CheckerDecision.input_bundle_digest to equal the exact bundle digest built for the task before asking the receipt signer to attest the result.

The process adapter enforces command allowlisting, no shell, a restricted environment, process-group kill, timeout/heartbeat, CPU/address-space/file-size/file-descriptor/process limits, and bounded output. It is defense in depth only. Production still requires a separately controlled container/VM identity, network egress denial, read-only filesystem, syscall/seccomp policy, immutable checker image provenance, pinned trust material, KMS/HSM custody and deployment-level resource/availability controls.

## Important limitations

- Bundle construction is implemented; an independently deployed checker that consumes and semantically replays this bundle is not yet delivered in this repository.
- The rule/evidence/target reference verifiers still include HMAC reference implementations. A production public-key key registry, rotation/revocation policy, KMS/HSM signing and independent trust-root distribution remain.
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
