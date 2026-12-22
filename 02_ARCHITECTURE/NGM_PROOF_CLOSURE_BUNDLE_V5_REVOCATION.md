# Proof replay bundle v5 — independent P_id revocation status

Status: IMPLEMENTED RESEARCH TRUST CHECK / PARTIAL REVOCATION FRESHNESS. Code baseline: `5ea53ef20f375b44524f12fe8259e11622dba73c1dcac20fb82d398e7c8f82ef`. This extends bundle v4; it does not complete transitive proof closure or make the middleware production-ready.

## 1. Why v5 is a new protocol version

P_id receipt signatures and expiry checks do not establish that a receipt has not subsequently been revoked. Revocation must be independently governed; the identity receipt signer must not be able to self-certify its own current revocation status.

The bundle schema is now `lcse-proof-replay-input/5`, and the isolated checker envelope is `LCSE-PROOF-CHECKER/4`. V4 payloads are not reinterpreted as v5: a P_id source without the required signed revocation snapshot is not admissible through this path.

## 2. Signed revocation snapshot

New module: `src/lcse_nextgen/ps_identity_revocation.py`.

`PSIdentityRevocationSnapshotV1` binds:
- exact tenant;
- independent revocation issuer and verifier identity;
- monotonically increasing authority sequence;
- issued-at and expiry timestamps;
- canonical sorted unique list of revoked P_id receipt references;
- Ed25519 signature and content digest.

The verifier checks signature, issuer/verifier pinning, tenant, sequence floor, timezone-aware validity, maximum snapshot age and maximum snapshot TTL. The current reference defaults are a five-minute maximum age and ten-minute maximum TTL; deployments may pin stricter values in the worker trust profile.

## 3. Separate trust domain

The worker trust profile accepts optional `ps_identity_revocation_authorities` entries containing:
- `issuer_ref`;
- `verifier_id`;
- Ed25519 public key (base64);
- `max_age_seconds`;
- `max_ttl_seconds`;
- `minimum_sequence`.

This trust root is separate from the P_id identity-contract and receipt verification keys. Duplicate authority identities, malformed keys, invalid time bounds and invalid sequence floors are rejected.

For every `P_ID_RECEIPT` proof-reference attestation:
1. the signed revocation snapshot is mandatory in the typed attestation;
2. the snapshot tenant must equal the identity-contract tenant;
3. the checker resolves the exact pinned revocation authority;
4. signature, tenant, sequence and freshness are verified;
5. the exact P_id receipt ref must not appear in the revoked set;
6. only then does the checker continue with the P_id contract/receipt signature and exact identity-scope checks.

Outcomes:
- no configured revocation trust root: INCONCLUSIVE;
- missing snapshot: malformed/incomplete attestation, rejected before replay;
- invalid signature, stale/expired snapshot, wrong tenant or sequence rollback below the configured floor: FAIL;
- receipt explicitly revoked: FAIL;
- valid fresh snapshot with receipt absent from the revoked set: revocation check PASS, but all other P_id and ecological proof checks still apply.

## 4. Important freshness and rollback limitation

A signed snapshot is an authority assertion as of its `issued_at`, not a globally synchronized transparency log. The configured `minimum_sequence` prevents rollback below a locally pinned floor, and the short maximum age bounds stale status, but the isolated worker does not itself know whether a newer snapshot was published moments later.

A production-grade revocation service still needs a monotonic checkpoint/distribution mechanism (for example, a signed transparency-log checkpoint or an independently operated freshness service), sequence persistence and rollback monitoring. The current implementation is a cryptographically verified, time-bounded research control—not proof of instantaneous global revocation propagation.

The caller must attach a signed snapshot to each P_id source attestation. A production revocation snapshot provider, cache policy, availability strategy and operational distribution path are not yet implemented.

## 5. Verification evidence

At code baseline `5ea53ef20f375b44524f12fe8259e11622dba73c1dcac20fb82d398e7c8f82ef`, workflow `51193556130` passed:
- Python 3.11: **692 passed / 3 skipped**;
- Python 3.12: **692 passed / 3 skipped**;
- Python 3.13: **692 passed / 3 skipped**;
- PostgreSQL 16 tenant-RLS/store integration: **50 passed**.

Tests cover signed snapshot creation, tenant binding, freshness, expiry, minimum sequence, malformed receipt refs, separate trust-profile authority pinning, and active/revoked/untrusted outcomes in the worker's P_id revocation gate.

These tests do not establish production revocation distribution, transitive proof closure, formal relation semantics or Production GA.

## 6. Remaining blockers

1. Transitive local-proof closure remains unsupported; the checker returns INCONCLUSIVE for source proofs with external dependency refs or required proof refs.
2. No production revocation snapshot provider or transparency/checkpoint distribution service exists; freshness is bounded by profile policy.
3. The thirteen ecological relation kinds remain unformalized; no relation may be promoted to SATISFIED solely from artifact shape or source signatures.
4. Two-phase OpenDomainPipeline admission, durable outbox/journal and final readback remain incomplete.
5. The isolated checker is not yet a hardened OS sandbox with syscall/network restrictions and enforced resource quotas.
6. Production PKI/KMS/HSM, provider authenticity, cross-service consistency, backup/restore, chaos/load testing, SLOs and security acceptance remain open.

The complete release boundary remains: NGM Research Kernel, not Production GA.
