# NGM proof-closure replay bundle v4 — implementation and verified boundary

Status: IMPLEMENTED RESEARCH PROTOCOL / PARTIAL SOURCE-CLOSURE SUPPORT. This document describes the implementation at code baseline `e20b5bb75e0dab39928dd9274388f8addbac4838530b615e4fa0600047571356`. It is not a production trust service, a complete transitive proof-closure engine, or authorization to mark an ecological relation SATISFIED.

## 1. Why bundle v4 exists

Artifact v3 introduced typed proof-reference bindings in the relation certificate DAG, but a replay worker still needed the actual source material for every referenced proof. A typed reference alone is not evidence that its source was authenticated or independently replayed.

Bundle v4 adds a transportable, canonical source-attestation envelope. The receiving checker must hydrate the typed records, verify the bundle digest, verify each source against its own pinned trust profile, and independently replay the relevant proof. The bundle itself is not a proof and does not supply trust roots.

## 2. Implemented envelope

Runtime schema: `lcse-proof-replay-input/4`.

The envelope binds:
- proof-revalidation plan and selected task;
- source LocalProofRecord and ProofCertificateV2;
- committed old/new OpenDomainScopeSnapshot values;
- frozen EvidenceStoreSnapshot and RuleStoreSnapshot;
- exact rule publication receipts and finite-rule expressions used by certificates;
- signed ProofTargetContract;
- artifact-v3 ecological relation proof artifact;
- typed EcologicalProofReferenceAttestation values;
- trust-profile reference and committed-snapshot policy.

Canonical serialization rejects non-finite numbers, non-string mapping keys, unsupported objects, duplicate JSON keys, noncanonical hydrated payloads, unknown/missing dataclass fields, and mismatched bundle digests. The bundle is bounded to 32 MiB and the top-level proof-reference attestation list to 512 entries.

## 3. Source attestation kinds

### 3.1 P_id receipt source

A `P_ID_RECEIPT` attestation carries:
- signed P(S) identity target contract;
- PSIdentityRecord, including signed receipt and certificate payload;
- exact proof-reference binding to participant, identity scope, certificate digest, receipt ref and contract ref.

The isolated checker uses pinned identity-authority keys from its trust profile. It verifies the target contract and receipt signatures, issuer/verifier/checker identity, exact participant identity scope, candidate-language fields, scope/evidence/rule snapshot bindings and record digest/tenant consistency.

### 3.2 Local proof source

A `LOCAL_PROOF_CERTIFICATE` attestation carries:
- LocalProofRecord and ProofCertificateV2;
- source OpenDomainScopeSnapshot;
- source ProofTargetContract;
- source revalidation task and signed PASS receipt;
- source replay bundle digest.

The worker checks the pinned proof-revalidation checker identity/version, target contract bindings, source proof/certificate, tenant and replay receipt. A missing trust root is INCONCLUSIVE, not an implicit PASS.

## 4. Bundle and worker validation

The v4 parser enforces an exact payload field set and exact typed dataclass fields. Validation checks:
- plan/task/proof/certificate identity and scope consistency;
- committed old/new scope snapshots and their content-addressed references;
- evidence snapshot projection against the new scope;
- certificate evidence and claim references;
- exact rule artifact set, publication receipt and formal-expression digest bindings;
- target contract and relation-constraint bindings;
- artifact-v3 validation against the exact relation constraint, scope, evidence, rule and root certificate;
- one-to-one canonical coverage between artifact proof-reference bindings and top-level source attestations;
- P_id identity-scope binding and local-source replay-task membership;
- bundle size, canonical encoding and digest.

The isolated worker does not trust fields merely because the sender supplied them. It uses the local trust profile to verify source signatures and returns INCONCLUSIVE when a required source authority is not configured. Malformed or substituted proof-reference bindings fail closed.

## 5. Verified CI evidence

At implementation baseline `e20b5bb75e0dab39928dd9274388f8addbac4838530b615e4fa0600047571356`:

- Workflow: `51191942586` (NGM research-kernel CI).
- Python 3.11: 687 passed / 3 skipped.
- Python 3.12: 687 passed / 3 skipped.
- Python 3.13: 687 passed / 3 skipped.
- PostgreSQL 16 tenant-RLS/store integration: 50 passed.

The three ordinary Python-matrix skips are optional PostgreSQL-dependent tests; the separate PostgreSQL 16 job ran them in the database integration environment. These results verify the repository test suite at this SHA only. They do not establish production deployment readiness or theorem validity.

## 6. Explicit blockers — closure is not complete

1. **Transitive local-proof closure is not supported yet.** The current worker deliberately returns INCONCLUSIVE when a local source proof has non-empty external `dependency_refs` or its target contract has `required_proof_refs`. A future bounded closure format must carry and verify every transitive dependency, reject cycles/omissions/duplicates, and independently replay the full dependency DAG.
2. **P_id revocation is not yet independently enforced by this source-attestation path.** Signature, expiry and scope checks exist; a dedicated pinned revocation source/policy and replay-time revocation check remain required.
3. **Relation semantics are not formalized.** Thirteen ecological relation kinds still need individually approved formal contracts, falsifiers, scope/time/rank/precision rules, four-valued unknown/conflict handling and independent proofs. Shape readiness is not semantic proof.
4. **Artifact-v3 admission gate is not yet a complete two-phase OpenDomainPipeline transaction.** Candidate/evidence/scope finalization and proof replay need an explicit recoverable linearization point, idempotent outbox and authoritative readback.
5. **The worker is process-isolated reference code, not a hardened production sandbox.** OS-level syscall/network isolation, CPU/memory/time quotas, secret isolation and independent deployment remain outstanding.
6. Production PKI/KMS/HSM, trust-root lifecycle, key rotation, source-provider authenticity, cross-service consistency, backup/restore, chaos/load testing, SLOs, threat review and deployment operations remain open.

Until these blockers are closed and the relevant relation semantics are formally approved, ecological relation results remain UNKNOWN/INCONCLUSIVE. No SATISFIED, Shadow/Canary or Production GA claim is permitted.

## 7. Next engineering sequence

1. Define a bounded transitive source-proof closure graph and its canonical digest; specify exact proof-ref coverage, scope lineage, cycle detection, maximum nodes/depth/bytes and duplicate handling.
2. Add an independent P_id revocation contract and a pinned revocation verifier to the worker trust profile.
3. Extend adversarial tests for missing/duplicate/transitive/cyclic/stale/revoked/cross-tenant source proofs, trust-root substitution, partial replay and readback drift.
4. Integrate the admission gate into a two-phase OpenDomainPipeline flow with a durable idempotent journal/outbox and immutable final snapshots.
5. Formalize each ecological relation kind independently before any status can become SATISFIED.
6. Keep production key custody, hardened checker sandbox, real providers, side-effect execution/readback, operational SLO and disaster-recovery acceptance as separate release gates.

## 8. Compatibility and non-claims

Bundle v4 is forward-only. It does not reinterpret v3 payloads. V3 artifacts remain immutable and may be retained for audit, but only artifacts and bundles satisfying the current typed bindings and trust checks may enter the research admission path.

This implementation does not prove global/open-world P(S) completeness, does not prove any ecological relation in all domains, does not turn finite EAG-PS results into ontology-wide claims, and does not establish the physical photonic chip or virtual-consciousness research branches as implemented middleware capabilities.
