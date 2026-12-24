# NGM P_id Contract Renewal Lifecycle V1

Status: **Design baseline — pipeline/run-journal integration pending**  
Date: 2026-12-24

## 1. Purpose and non-goals

A changed object domain, semantic version, precision/range/time anchor, evidence snapshot, or RuleProtocol snapshot can invalidate the exact P_id identity-scope contract binding. The absence of a fresh authority-issued contract is not a structural falsifier. The reducer must remain **INCONCLUSIVE / P_ID_CONTRACT_RENEWAL_REQUIRED** until an independent authority approves and issues a contract for the exact new scope.

This lifecycle must not allow the AI semantic service, candidate generator, OpenDomain pipeline, or P_id reducer to self-issue or self-approve identity terms. The AI/reducer has no P_id contract signing key.

The lifecycle does not itself prove an ecological relation obligation. It only establishes authority-approved P_id identity scope terms and a fresh P_id reduction/receipt.

## 2. Already implemented

1. `PSIdentityTargetContractApprovalRequestV1`: immutable, content-addressed request binding tenant, scope, target, P_id scope digest, object-domain digest, semantic/precision/logic/rank/time/range anchors, source and scope evidence snapshots, RuleProtocol snapshot and requester/reason/time bounds.
2. `PSIdentityTargetContractApprovalV1`: independent Ed25519 approval; its signed body binds the exact request_ref and digest of the approved target-extension, candidate-language/generator, schema/constants and completeness terms.
3. `PSIdentityTargetContractRenewalService`: verifies approval and request binding before using the contract-authority signer; signs a fresh contract; persists and reads back it; verifies the contract.
4. Contract approval and contract signing trust roots must have distinct verifier IDs and issuer refs.
5. In-memory and PostgreSQL contract stores retain the complete signed approval payload/ref/digest in the append-only contract event chain. PostgreSQL immutability trigger and event-chain integrity are tested.
6. Missing exact-scope contract returns INCONCLUSIVE / P_ID_CONTRACT_RENEWAL_REQUIRED. `has_current_contract()` checks availability without issuing a receipt.

## 3. Required durable OpenDomain lifecycle

The run journal must treat renewal as a resumable wait state, not terminal IDENTITY_BLOCKED:

```text
PREPARED
  ├─ all P_id obligations locked ───────────────> GENERATED
  ├─ non-renewable identity failure ────────────> IDENTITY_BLOCKED
  └─ missing exact-scope contract ──────────────> IDENTITY_RENEWAL_PENDING
                                                     │
                      approval not yet issued ──────┤ (remain pending)
                                                     │
                      authority contract stored ────┘
                                                     ↓
                                                  PREPARED
                                                     │
                                    re-run missing P_id reductions
                                                     │
                                    all P_id obligations locked
                                                     ↓
                                                 GENERATED
```

The state store must allow only the explicit `PREPARED → IDENTITY_RENEWAL_PENDING → PREPARED` renewal cycle. It must not permit arbitrary rewinds from IDENTITY_BLOCKED, GENERATED, or later lifecycle states.

## 4. Request and approval binding

- The pipeline creates one approval request per missing target using the exact frozen `OpenDomainScopeSnapshot`, source `EvidenceStoreSnapshot`, and RuleProtocol snapshot.
- The request is content-addressed and stored in the tenant-isolated, hash-chained OpenDomain run journal. Its request_ref is carried in the signed authority approval.
- The authority reviews/chooses terms; the request itself does not prescribe or auto-expand target extension, candidate language, schema or constants.
- The approval signer signs request_ref plus terms_digest and all relevant scope/evidence/rule anchors.
- The renewal service rejects stale request, changed scope, changed target, changed terms, expired approval, cross-tenant replay, wrong approval key, or shared approval/contract trust-root configuration.
- The contract store atomically appends the fresh contract and the signed approval payload in the same immutable event chain.

## 5. Resume and idempotency requirements

1. A pending run stores the full request payload, request_ref/digest, frozen scope/evidence/rule snapshots, and any already completed identity proofs/bindings.
2. If no valid exact-scope contract exists and the request is unexpired, rerun returns the same pending request without issuing receipts or generating candidates.
3. Once the authority contract is present, the pipeline transitions back to PREPARED and reruns only missing target reductions. Already locked targets are loaded from the journal and not recomputed.
4. Before the first post-approval reduction attempt, the journal stores an immutable attempt timestamp. A restart reuses that timestamp so Ed25519 receipt refs and record-store writes are deterministic.
5. Multiple targets and multiple approval rounds use append-only versioned request/proof payload keys; no existing journal payload key is overwritten.
6. Expired requests create a new request version. Old requests and approvals remain auditable and cannot be replayed.
7. If the reducer crashes after record-store insertion but before journal update, deterministic retry must produce the same receipt and idempotent record-store write.

## 6. Result semantics

- `identity_lock_status = PENDING_AUTHORITY_APPROVAL`
- `identity_ps_status = INCONCLUSIVE`
- `overall_status = IDENTITY_PENDING_AUTHORITY_APPROVAL`
- `identity_issues` includes `P_ID_CONTRACT_RENEWAL_REQUIRED`
- `identity_renewal_request_ref` and `identity_renewal_request_digest` are mandatory.
- Partial identity_bindings are allowed only for targets already independently locked; candidates remain empty and no candidate admission, execution or side effect occurs.
- Other inconclusive states (unknown/conflict, unsupported language, missing evidence, checker timeout) must not be mislabeled as authority renewal.

## 7. Security and acceptance tests

- pending state persisted and survives new runtime instance;
- request payload digest/ref and exact scope/evidence/rule binding survive canonical roundtrip;
- approval request_ref and terms_digest tamper rejected;
- approval expiry, cancellation, supersession and cross-tenant/cross-target replay rejected;
- authority key rotation/revocation and old approval replay rejected;
- PENDING → PREPARED transition only after valid exact-scope contract readback or explicit request expiry handling;
- partial multi-target proof persistence and resume;
- crash injection before/after contract append, P_id receipt issuance, proof record write and journal advance;
- no duplicate receipts or provider effects after retry;
- no candidate generation/admission while any target remains pending;
- journal and contract-store event chains verify after all negative cases.

## 8. Remaining implementation boundary

This document is the normative integration plan. The request/approval/renewal cryptographic components are implemented and CI-tested; the OpenDomain run-journal pending state, multi-target partial-proof resume and crash-idempotent re-reduction coordinator are **not yet implemented**. Do not claim the full P_id renewal lifecycle is closed until those tests pass.
