# P_id structural identity lock service — V1 engineering contract

Status: implemented bounded service and PostgreSQL persistence adapter; production evidence projector, production key custody, and deployment qualification remain open.

## 1. Purpose and epistemic boundary

This service connects the finite-domain P(S) solver/checker to an explicit structural identity lock (P_id) for a declared target structure. It is not an unrestricted open-world ontology oracle. A successful result means only:

> For this exact tenant, target, closed local object universe, target extension, semantic/candidate language, evidence snapshot, rule snapshot, precision and structural parameter tuple, the independently checked certificate establishes a minimum P(S) within the declared frozen finite language.

It does not establish a global or unbounded-world minimum, nor prove that the declared candidate language exhausts every possible predicate in reality.

## 2. Scope contract

OpenDomainScopeSnapshot now includes:

- logic_layer_ref;
- limiting_standard_ref;
- application_range_ref;
- time_window_ref;
- rank_ref;
- identity_lock_required;
- identity_target_refs (canonical sorted participant target set).

precision_ref remains bound through the typed semantic-domain snapshot. The complete tuple, identity-lock mode and participant list are bound into both the canonical scope digest and LocalScope.parameter_snapshot_digest. Changes therefore invalidate prior-scope proofs.

When identity_lock_required is true, run_scoped() requires an injected P_id reducer before any candidate generation or formal candidate admission. It runs an independent reduction for every declared identity target (or the scope target when the list is empty), verifies that each returned proof is a STRUCTURAL_IDENTITY proof bound to the exact scope, participant, identity contract, certificate digest and checker version, and includes those proofs in the durable run idempotency digest and local-scope proof set.

An explicit identity_target_refs list must be sorted, unique, contained in the frozen object domain, and include the scope target. It supports relation scopes where multiple participants each require their own P_id(Sn) identity proof.

## 3. Trusted projection contract

PSReductionProjector is a trusted adapter port, not an LLM prompt. Its implementation must produce a canonical PSReductionProjection and independently verify:

1. The local object universe exactly matches the scope object-domain snapshot and its closure certificate is authoritative.
2. The target extension is correct for the requested participant identity contract.
3. The schema, constants and candidate-language version are frozen and deterministically enumerated.
4. The truth table is complete for every generated candidate × universe object cell and preserves TRUE/FALSE/UNKNOWN/CONFLICT.
5. Every evidence reference belongs to the declared evidence snapshot; evidence provenance, freshness, revocation, source trust and conflict policy are checked.
6. The projection binds both the source evidence-store snapshot digest and the scope evidence-domain snapshot digest.
7. The rule snapshot reference, version and digest match the authoritative rule snapshot.
8. The requested participant's identity contract is authoritative; for the primary scope target it must equal target_contract_ref, while each additional participant must resolve its own contract.
9. Tenant context and all projection inputs are authenticated, not inferred from model output.

The service re-generates the finite candidate manifest itself and rejects any projector output whose manifest digest differs. It then calls EAG-PS and the independent detailed certificate checker. UNKNOWN/CONFLICT, missing evidence, an open local universe, budget exhaustion, incomplete language or any checker result other than PASS cannot issue a lock.

## 4. Signed receipt and proof record

PSIdentityReceiptV2 binds:

- tenant, participant target and participant identity contract;
- scope ID/digest, anchor and semantic version;
- logic layer, precision, limiting standard, application range, time window and rank;
- candidate language reference/version/digest and generation manifest digest;
- projection digest and source/scope evidence snapshot digests;
- rule snapshot reference/version/digest;
- content-addressed P(S) certificate reference/digest;
- independent checker reference/version;
- issuer, verifier/key ID, issue/expiry and Ed25519 signature.

The service verifies the receipt against the exact expected bindings, writes the certificate and receipt as one PSIdentityRecord, reads it back from the tenant-scoped store, rechecks the signature and store integrity, and only then emits a LocalProofRecord with ProofKind.STRUCTURAL_IDENTITY.

The Ed25519 signer is an adapter port. Production must use KMS/HSM-backed private-key custody, rotation, revocation, issuer governance and separation of duties. A software key object in tests is not production key management.

## 5. PostgreSQL persistence

Migrations:

- 039_ps_identity_record_store.sql: immutable tenant-scoped records, event head, append-only event chain, RLS/FORCE RLS, immutability triggers and monotonic event-head guard.
- 040_ps_identity_record_runtime_grants.sql: least-privilege runtime SELECT/INSERT and column-limited event-head updates; no record UPDATE/DELETE.

PostgresPSIdentityRecordStore checks schema, content-addressed record bindings, immutable readback and the per-tenant event hash chain. PostgresOpenDomainRuntime accepts an identity reducer only when its record store is this PostgreSQL adapter; application schema and tenant-integrity checks include the P_id store.

Database integrity is not signature truth: receipt verification remains a separate service responsibility. PostgreSQL row-level security is not a substitute for application authorization or key custody.

## 6. Current implementation state

- Typed structural scope fields and digest binding: implemented and tested.
- Identity-lock scope mode and multi-target participant list: implemented and tested.
- EAG-PS reduction orchestration and independent checker invocation: implemented as a service using injected projector.
- Ed25519 receipt schema/signature/expected-binding verifier: implemented; production KMS/HSM integration not established.
- Immutable tenant/RLS PostgreSQL identity-record store and event chain: implemented; PostgreSQL 16 integration tested.
- OpenDomainPipeline.run_scoped() P_id admission gate: implemented for scopes that explicitly set identity_lock_required=true; every declared target must return a verified proof record before candidate generation.
- Trusted source/evidence projection implementation: NOT ESTABLISHED.
- Authoritative object-domain closure-certificate verification and participant-specific identity-contract resolver: delegated to trusted projector/scope resolver; production implementations NOT ESTABLISHED.
- Relation-semantic formalization and executable multi-proof ecological relation closure: still blocked by their separate upstream gates.
- Production KMS/HSM, external evidence provider qualification, operational DR, performance, security and release signoff: NOT ESTABLISHED.

## 7. Next required work

1. Implement a production PSReductionProjector over authenticated PostgreSQL object, semantic, rule and evidence snapshots; no caller-supplied truth-table assertions.
2. Implement authoritative object-domain closure and participant identity-contract resolution with signed/versioned source contracts.
3. Bind P_id proofs into relation proof artifacts as explicit certificate-DAG dependencies; reject opaque assumption strings.
4. Complete proof-closure bundle v4 and independently replay all participant P_id certificates before ecological relation admission.
5. Add revocation and invalidation flows for identity receipts on scope, evidence, rule, identity-contract, precision or time-window changes.
6. Add real KMS/HSM signing and key rotation/revocation tests, then fault-injection and end-to-end PostgreSQL tests.
7. Keep all results UNKNOWN/INCONCLUSIVE until each exact scope/participant proof and all relation obligations pass.

## 8. Verification evidence

At repository commit 47e60660392d6bf24afb003e69178760dce5fd0628f78f1c73f6c78c77b83cda:

- Python 3.11: 667 passed, 3 skipped.
- Python 3.12: 667 passed, 3 skipped.
- Python 3.13: 667 passed, 3 skipped.
- PostgreSQL 16 tenant/RLS/store integration: 47 passed.

These tests establish the tested software contracts only. They do not establish a production evidence projector, real-world P(S) completeness, universal relation truth, or Production GA.

## 9. Signed participant identity contracts and evidence-backed projector

The projection path now has a concrete deterministic implementation rather than only an abstract projector port:

- PSIdentityTargetContractV1 is a separately signed, content-addressed participant contract. It binds tenant, scope ID/digest, participant target, object-domain digest, semantic version, precision, logic layer, limiting standard, application range, time window, rank, target extension, candidate language, candidate generator, schema/constants, candidate-language completeness, source/scope evidence snapshots and rule snapshot.
- The participant identity contract is distinct from the scope task/operation target contract. The former establishes the identity-reduction contract for a particular participant; the latter governs the task or proof target. They must never be treated as interchangeable.
- EvidenceBackedPSReductionSourceResolver resolves and verifies the signed contract, selects only claims in the exact local scope and semantic version, verifies evidence records/receipts and revocation state through EvidenceGraph, binds each evidence payload to claim/tenant/scope/subject/predicate/value, and constructs typed rows.
- Positive support yields the typed value; multiple incompatible supported values or four-valued conflict yields CONFLICT; absent, refuted-only, expired, revoked or otherwise unverified values remain UNKNOWN. The projector never silently turns missing evidence into FALSE.
- SnapshotPSReductionProjector independently regenerates the finite candidate manifest and truth table, binds candidate-language identity separately from generator implementation identity, and preserves whether the declared candidate language is complete. An incomplete language can produce only BOUNDED_ONLY, never a P_id lock.

The resolver is still a trust boundary: its contract issuer must be authoritative for the target extension and schema; the scope resolver must authenticate the closed object-domain snapshot and closure certificate; the evidence verifier/revocation verifier must be production-grade. This is bounded local structural reduction, not autonomous global open-world ontology discovery.

## 10. Durable participant-contract persistence

Migrations 041/042 and PostgresPSIdentityTargetContractStore now persist signed participant identity contracts under tenant/scope/target keys. The store is immutable, content-addressed, RLS/FORCE-RLS protected, read-back checked and protected by an append-only event hash chain. The PostgreSQL runtime composition requires both PostgresPSIdentityRecordStore and PostgresPSIdentityTargetContractStore when an identity reducer is configured. Application schema and tenant-integrity checks include both stores.

KMS/HSM integration, key rotation/revocation governance and production issuer authorization remain NOT ESTABLISHED.

## 11. Ecological relation participant gate

An ecological relation scope is invalid unless identity_lock_required is true and identity_target_refs covers every participant in the ecological relation constraint. The scoped pipeline runs P_id independently for each declared participant before candidate generation and fails closed on any missing or non-LOCKED participant result.

The ecological relation proof replay must still bind those generated participant identity proofs into its executable proof-closure artifact. The current proof replay bundle v3 does not yet provide that complete multi-certificate closure; relation semantics are also still DECLARED_NOT_FORMALIZED. Therefore the new participant gate is necessary but not sufficient for ecological relation SATISFIED admission.
