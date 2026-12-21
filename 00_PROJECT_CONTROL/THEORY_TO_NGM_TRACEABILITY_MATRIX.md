# Theory → NGM Traceability Matrix

Baseline branch: research/m0-source-integration  
Verified checkpoint b5c8626750c2a9f688e307412b191fff811dd5c6d59eee750b0f0d0ec3a3b5bf: Python 3.11/3.12/3.13 each 466 passed, 3 skipped; PostgreSQL 16 37 passed. A test-harness-only ASGITransport adjustment is in a fresh CI run.

| Theory / design obligation | NGM implementation | Verification evidence | Current status / boundary |
|---|---|---|---|
| P(S) as scoped identity/core-requirement object | eag_ps, ps_evidence, ps_trust, structure snapshots | test_eag_ps, test_ps_trust, SIR tests | Implemented in finite declared candidate language; no global/open-language completeness claim |
| P_id / P_exec / P_task separation | SIR constraint kinds, SIR v2, RuleProtocol projection | test_sir_protocol, test_sir_v2* | Implemented and tested as separate typed constraints; semantic soundness remains a proof obligation |
| R(Sn) separate from each P(S) | RelationAssertion, SIR relations, multi-structure branch gate | kernel and locality tests | Typed separation implemented; complete 14-relation semantic engine not established |
| Four-valued evidence (support/refute/unknown/conflict) | EvidenceGraph, FourValue, evidence snapshots, SIR anchor buckets | test_evidence_graph, test_sir_v2_evidence | Implemented; evidence conflict is not collapsed into ontological contradiction |
| Structural reduction standard/special branches | locality.ReductionAnchor, select_reduction_branch, bind_reduction_branch_meta_logic | test_locality* | Standard, temporary-local, non-decisional and multi-structure paths guarded; paradox operation execution intentionally unsupported |
| Temporary-local structure and update triggers | LocalScope, falsifiability/update refs, ScopeExpansionDelta, assess_proof_impact | test_locality, test_open_domain_scope | Scope and proof impact classification implemented; no claim that every semantic expansion is automatically detected |
| Three-axis open domain | ObjectDomainSnapshot, SemanticDomainSnapshot, EvidenceDomainSnapshot, ScopeExpansionDelta | test_open_domain_scope | Object, semantic and evidence snapshots versioned and digest-bound; provider discovery remains pluggable |
| Local result presentation and closure | present_local_result, ClosureState, PresentationKind | test_locality | Deterministic presentation states include incomplete/conflict/undecidable/out-of-scope/resource-limit/invalid; no fabricated answer |
| Nmind / ThinkGraph / events / target contracts | model, kernel, target_contract, scheduler | test_kernel, test_target_contract, test_scheduler | Structural compute graph and validation implemented; full scheduler semantics and termination proof not established |
| SIR as canonical typed IR | SIRModuleV2, atom AST, anchors, proof obligations, readback contracts, backend requirements | test_sir_v2*, schema tests | SIR/0.2.0 implemented; backend semantic preservation is certificate-gated but not universally proven |
| RuleProtocol binds SIR and operation | sir_v2_protocol, RuleProtocol/2.2.0, projection verifier | test_sir_v2_protocol, test_sir_protocol | Protocol is a request/projection, not an authorization permit; original SIR hash remains bound |
| Rule hierarchy / conflict governance | rules, RuleRegistry, authority receipts, resolution snapshots | test_rules* | Rule levels, provenance, effective time, refinement/conflict and deny behavior implemented; external governance remains operational |
| Durable OpenDomain pipeline | open_domain, run journal, evidence/candidate/locality/certificate stores | test_open_domain*, PostgreSQL migration tests | Replayable staged pipeline with durable journal and tenant isolation; cross-store distributed transaction/outbox not complete |
| Independent proof revalidation | checker_executor, subprocess_proof_checker, proof revalidation store/worker | test_finite_rule_certificate_checker, test_proof_revalidation* | External checker protocol/subprocess adapter exists; independent service deployment, pinned trust root and organizational independence not established |
| Asymmetric P(S) and protocol trust | Ed25519PSTrustSigner/Verifier; Ed25519ProtocolReceiptSigner plus authorization/execution/compensation/readback verifiers; HMAC retained for tests | test_ed25519_ps_trust, test_ed25519_protocol_receipts, test_protocol_coordinator | Asymmetric receipt primitives and coordinator integration tests implemented; KMS/HSM key custody, key registry, rotation/revocation and independent checker/provider deployment remain gates |
| Principal identity and JWT validation | PyJWTPrincipalVerifier, CachingJwksKeyResolver | test_oidc_principal_verifier, test_jwks_resolver | Asymmetric JWT signature/claims/clock validation implemented; actual JWKS transport, durable revocation and token binding are injected deployment services |
| Claim/scope/action authorization | PostgresClaimAuthorizer, immutable grants and append-only revocations | PostgreSQL 16 integration tests | Tenant-scoped, runtime read-only; admin provisioning and dual-control workflow remain deployment work |
| Tenant quota | PostgresTenantRateLimiter, token-bucket migration | PostgreSQL concurrency/isolation tests | Atomic tenant/subject/operation quota implemented; operational policy distribution and monitoring remain |
| Authenticated HTTP boundary | create_fastapi_app, body-size middleware, liveness/readiness | test_api | Optional FastAPI API implemented; no generic side-effect endpoint, TLS/gateway/production server operations remain |
| Side-effect execution and independent readback | ProtocolExecutionCoordinator, protocol CAS store, Ed25519ProtocolReceiptSigner and four Ed25519 verifiers, SIR readback contracts | test_protocol_coordinator, test_ed25519_protocol_receipts, PostgreSQL protocol-store tests | Crash-resumable coordinator implemented and SQLite lifecycle-tested; actual provider adapters, durable request/SIR loader, independent compensation readback and Postgres coordinator end-to-end test remain gates |
| Audit integrity | hash-linked audit records and PostgreSQL append-only stores | audit/migration tests | Tamper-evident application records implemented; external WORM/HSM anchoring and operational retention not established |
| Physical topological-photonic backend | Chapter 3.7 design; software backend registry abstractions | no physical device tests | Design proposal only; no physical feasibility/performance/quantum advantage claim |
| Virtual fitted subjectivity | conceptual model in theory source | no consciousness validation | Not implemented or claimed; not part of middleware runtime |

## Release interpretation

- IMPLEMENTED means a code path exists.
- UNIT_TESTED means automated tests cover the behavior.
- POSTGRES_TESTED means the PostgreSQL 16 integration job exercises it.
- FORMALLY_PROVED requires explicit assumptions, proof artifacts and independent checking; no broad NGM claim is made at this level.
- EMPIRICALLY_VALIDATED requires deployment-like experiments; no Production GA claim is made at this level.

Production GA remains blocked by the remaining identity/key-custody, independent-checker, sandbox/egress, cross-store recovery, provider/readback, observability/SLO, disaster-recovery and adversarial operational test gates.


## Latest coordinator verification

At source checkpoint 06bcdb54f4d8bfab0141a9df642bdfbd0198092bc23163e5b4a3db7e5aa7e62e:
- NGM reference-kernel suite: 521 passed.
- Python 3.11/3.12/3.13: each 479 passed, 3 skipped.
- PostgreSQL 16: 37 passed.

The coordinator tests cover signed end-to-end commit, lost-response retry, unknown-outcome reconciliation, readback mismatch/compensation, evidence and human-review pause/resume, authorization denial, actor/capability binding failures, unresolved manual recovery and durable request-loader recovery.

The SQLite reference protocol store initially did not pass its configured receipt verifiers into transition_protocol by default. The coordinator integration test exposed this; the store was corrected to apply configured authorization/execution/readback/compensation verifiers, matching the PostgreSQL store behavior.


## New proof-checker target contract and trust boundary (2026-12-21)

| Structural requirement | NGM enforcement point | Current implementation | Boundary / status |
|---|---|---|---|
| Target/output must be externally specified, not self-declared by the rule or certificate | `ProofTargetContract` + `FiniteRuleCertificateChecker` | Signed content-addressed contract binds tenant/scope/target/semantic version/output structure/effect/optional assignment digest/assumptions | Implemented for single-node finite-rule/1 |
| Evidence authenticity is distinct from storage integrity | `EvidenceGraph.verify_record` with independent `evidence_verifier` | Every supporting evidence receipt is cryptographically re-verified at checker time; invalid/expired/wrong-scope evidence cannot support PASS | Implemented |
| Proof premises preserve polarity and semantic anchor | `FiniteRuleCertificateChecker` | Claim subject and semantic version bound to output; only SUPPORTS evidence can support a proof; trusted contradictions fail, unresolved contradictions remain inconclusive | Implemented for single-node finite-rule/1 |
| Receipt signer cannot attest an arbitrary proof/certificate | `ProofRevalidationCheckerExecutor` | Historical dependency/assumption closure pinned; PASS requires the exact content-addressed certificate and matching premise closure | Implemented |
| Receipt authenticity is asymmetric-capable | `Ed25519ProofRevalidationSigner/Verifier` | Private-key signer and public-key-only verifier; checker identity and task/proof/scope/expiry are signed and checked | Reference implementation; KMS/HSM deployment pending |
| Target contract persistence is tenant-isolated and tamper-evident | `PostgresProofTargetContractStore`, migrations 033–034 | FORCE RLS, immutable rows, content address, append-only event hash chain and least-privilege grants | Implemented and PostgreSQL-tested |
| Complete worker/runtime wiring | `create_postgres_proof_revalidation_runtime` | Wires six PostgreSQL stores, checker, artifact-required executor and lease-enforced worker | Reference runtime factory; service deployment pending |
| Multi-node compositional derivation semantics | `PROOF_CERTIFICATE_V2_COMPOSITIONAL_SEMANTICS.md` | Typed input slots, deterministic bindings and bounded DAG replay specified | Draft only; no V2 PASS implementation |


## Immutable scope snapshot binding

| Requirement | Implementation | Verification | Boundary |
|---|---|---|---|
| Proof replay must bind to a committed OpenDomain scope snapshot, not caller-supplied scope metadata alone | FiniteRuleCompositionalCertificateChecker.scope_snapshot_provider; PostgresOpenDomainRunStore.get_scope_snapshot_by_ref | test_finite_rule_compositional_checker; test_postgres_migrations | Verified committed snapshot is compared to exact proof scope; absent/mismatch is INCONCLUSIVE. This authenticates scope lineage, not the truth of external evidence. |

Verified commit 1d65e303bb1cde2cf38cf44f4fe18f993f74851a5a125f012da51a868f0a456e: NGM reference kernel 609 passed; Python 3.11/3.12/3.13 each 562 passed / 3 skipped; PostgreSQL 16.16 42 passed. All workflow jobs succeeded.

## Evidence revocation lifecycle binding

| Requirement | Implementation | Verification | Boundary |
|---|---|---|---|
| Signed evidence revocations must survive snapshotting, projection and independent proof replay | EvidenceStoreSnapshot.revocation_receipts; EvidenceDomainSnapshot source/projection digests; EvidenceGraph; both finite-rule checkers | test_evidence_store; test_postgres_migrations; test_finite_rule_compositional_checker | Revoked evidence cannot support PASS. Missing/invalid revocation trust is INCONCLUSIVE. Current HMAC verifiers remain reference implementations, not production PKI. |

Verified commit c49740f897cd9e624439d260e681f94b7b50f1a31f46ea908f941ff6ad9229a5: NGM reference kernel 610 passed; Python 3.11/3.12/3.13 each 563 passed / 3 skipped; PostgreSQL 16.16 42 passed. All workflow jobs succeeded.