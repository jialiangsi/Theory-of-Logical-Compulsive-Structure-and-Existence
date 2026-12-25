> **SUPERSEDED 2026-12-26:** Current P_id/OpenDomain status and remaining gates are recorded in [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md) and [NGM_ENGINEERING_UNIT_REGISTRY_V2.md](NGM_ENGINEERING_UNIT_REGISTRY_V2.md). This audit remains historical evidence; do not reuse its SHA/test counts or completion gaps as current.

# NGM P_id / OpenDomain closure audit delta — 2026-12-23

> **Historical audit snapshot (2026-12-23):** This document records the code and CI state at its original date. Its branch/SHA/test counts and any later-described missing features are not the current authority. Use [NGM_ENGINEERING_FACT_BASELINE_2026-12-25.md](NGM_ENGINEERING_FACT_BASELINE_2026-12-25.md) for current implementation status, latest HEAD/CI and remaining gaps.


**Status:** VERIFIED RESEARCH-KERNEL AUDIT DELTA — NOT A PRODUCTION OR ALPHA ACCEPTANCE  
**Repository:** `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`  
**Branch:** `research/ngm-proof-closure-admission-gate-2026-12-23`  
**Authoritative continuation record:** `00_PROJECT_CONTROL/NGM_CONTINUATION_CHECKPOINT_2026-12-23.md`, section 41.

## 1. Scope and theory boundary

This audit delta concerns the current NGM P_id-to-OpenDomain integration only. It does not replace or collapse the theory layers:

1. **逻辑迫使性结构存在论** — the overall ontological/theoretical basis.
2. **逻辑迫使性结构还原体系** — the underlying meta-logical reduction and admissibility basis.
3. **逻辑结构运算体系** — the structural computation model, including identity, relations, constraints, operations, transformation, evolution and verification.
4. **LCSE Middleware / NGM** — one software realization path for selected structural computation mechanisms; it is not the whole theory or all of structural computation.

The source V1.0 text's seven-part core deconstruction, reduction-system chapters, computational-thinking architecture, virtual fitting model, topology-photonic computing mechanism and Genesis compiler are different conceptual levels. Hardware and virtual-consciousness research are not prerequisites for this middleware release slice. The first software Alpha is bounded and scope-explicit, not a claim of universal open-world completeness.

P_id, P_task and P_exec remain distinct:
- `P_id(S)` establishes a participant's structural identity within a declared frozen scope.
- `P_task(S, Goal, C)` evaluates the task-specific target and postconditions.
- `P_exec(S, O, C)` evaluates current authorization, resources, environment and execution preconditions.

A relation `R(S_n)` has its own semantics and proof obligations. A precondition resolver does not prove a relation.

## 2. Verified P_id composition path

The active branch connects:

`OpenDomainScopeSnapshot`
→ scope-local evidence snapshot
→ evidence-backed P(S) projection
→ bounded finite EAG-PS candidate generation
→ independent detailed checker
→ signed P_id receipt and immutable identity record
→ typed `P_ID_IDENTITY` leaf in `ProofCertificateV2`
→ independent compositional replay
→ OpenDomain candidate admission
→ durable run journal and recovery.

The typed P_id leaf is not a generic assertion. It binds the target, proof/receipt/contract refs, EAG-PS certificate digest, participant identity-scope digest, source and scope evidence digests, rule snapshot, candidate-language digest and checker version. The checker re-loads the immutable identity record and independently replays the finite certificate; it does not accept the producer's `locked` Boolean as proof.

The participant identity scope binds object, semantic and evidence snapshots plus structural parameters. It deliberately excludes task/relation target artifacts that may consume P_id and would otherwise create circular dependencies. P_id is bounded by the exact declared universe, language, precision, evidence and rule snapshot; it does not establish a global theorem about an open world.

## 3. Evidence-scope expansion and re-proof lifecycle

The earlier implementation detected evidence added after P_id and failed closed, but the re-proof lifecycle was not yet demonstrated. The current branch now tests:

1. P_id is issued against a frozen participant evidence projection.
2. New evidence arrives after identity proof creation.
3. The final evidence-domain projection changes, so the old P_id binding is no longer accepted for the expanded scope.
4. OpenDomain returns `IDENTITY_REVALIDATION_REQUIRED`, marks affected candidates `UNRESOLVED` / `UNKNOWN` / non-admissible and persists the new scope and revalidation obligation.
5. Repeating the original request recovers the same obligation without regenerating candidates.
6. A new request uses the expanded scope, an immutable new identity-contract version and a freshly computed P_id proof. Only this new proof can authorize admission under the expanded scope.

The lifecycle is demonstrated in the in-memory OpenDomain end-to-end test. PostgreSQL persistence for multiple immutable identity-contract scope versions is independently tested by migration 045 and its integration test. The combined re-proof lifecycle is not yet a single PostgreSQL end-to-end test.

## 4. Durable typed P_id failure outcomes

A P_id result that cannot establish a lock is no longer required to surface solely as an exception. The OpenDomain result preserves:
- `identity_lock_status`: `INCONCLUSIVE`, `REJECTED`, `BOUNDED_ONLY`, or `NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE`;
- sorted `identity_issues`;
- `identity_ps_status` and `identity_checker_status`.

The pipeline returns no candidates and does not invoke candidate generation when P_id cannot lock. With a durable run store, it records the exact input and identity evidence snapshots, failed target, typed result and digest in terminal `IDENTITY_BLOCKED`. Recovery validates the digest and request/claim/scope binding and returns the same result without rerunning the reducer or generator.

Migration 046 adds `IDENTITY_BLOCKED` to the OpenDomain ledger's allowed state and trigger-guarded transition `PREPARED → IDENTITY_BLOCKED`. PostgreSQL tests cover the transition and terminality; the pipeline test covers an evidence-conflict/inconclusive result and idempotent recovery.

This preserves evidence conflict and resource-limit distinctions in `identity_ps_status` and issue codes. It does not yet constitute a complete result-presentation contract for every candidate-level UNKNOWN, CONFLICT, OUT_OF_SCOPE, INVALID and RESOURCE_LIMIT case.

## 5. Database and test evidence

Latest fully green branch/test baseline before this documentation update:

- Branch/test SHA: `ff9f4280015659605e9f8e2616dcb2a01bca0972eef47f254db2f908913c2799`.
- CI run: [51386658364](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51386658364).
- Python 3.11/3.12/3.13: 732 passed / 3 skipped each.
- PostgreSQL 16 tenant-RLS/store integration: 52 passed.
- PostgreSQL migration count: 46 (001–046).

Migration 045 enables append-only P_id identity-contract versions keyed by participant identity scope digest. Migration 046 adds durable terminal P_id-blocked outcomes. These tests demonstrate schema and adapter behavior under the test PostgreSQL service; they do not prove a production deployment, production key custody or customer-data readiness.

## 6. Remaining work before bounded internal Alpha

1. End-to-end object-domain and semantic-domain expansion/re-proof, complementing the evidence-axis lifecycle.
2. Scoped expiry, revocation and contradiction tests through actual P_id → OpenDomain execution; preserve four-valued and unknown semantics.
3. Full candidate/result presentation types for UNKNOWN, CONFLICT, OUT_OF_SCOPE, INVALID and RESOURCE_LIMIT with stable serialization/replay.
4. Adversarial tamper, replay, key/contract mismatch, tenant substitution and resource-boundary cases.
5. Operation postcondition closure and independent readback contracts; accepted proposals remain non-executable until external trust/provider gates pass.
6. Formal semantics for ecological relations one at a time. The thirteen declared relation kinds remain `DECLARED_NOT_FORMALIZED`.
7. Production KMS/HSM/PKI custody/rotation/revocation, sandbox/egress, real providers, independent readback, durable outbox/cross-store recovery, WORM audit, observability/SLO, security review, load/chaos/failover and disaster recovery.

The branch remains an unmerged Research Kernel / Engineering Candidate. No Alpha release, global open-world completeness or Production GA claim is made.


## 7. Additional verified scope/outcome cases after the first audit delta

- Object-domain and semantic-domain changes independently change the participant P_id scope digest. The old signed identity contract is rejected under either changed scope; no silent contract reuse is permitted.
- EXPIRED, REVOKED and CONFLICT evidence-domain states independently change the P_id identity-scope digest.
- The real evidence-backed P_id reducer receives expired evidence and returns `INCONCLUSIVE` / `INSUFFICIENT_EVIDENCE`, with no proof record or signed receipt.
- Candidate result objects now carry a reason and a derived `presentation_status`; serialization stores the presentation and replay recomputes it to detect mismatches. The unit test covers ADMISSIBLE, UNKNOWN, CONFLICT, OUT_OF_SCOPE, INVALID, RESOURCE_LIMIT and FALSE.

The new tests bring the green Python matrix to 726 passed / 3 skipped and PostgreSQL integration to 52 passed at CI run 51380085134. Identity-decisive evidence revocation is now tested end to end: after a new signed scope contract is supplied, P_id returns INCONCLUSIVE/INSUFFICIENT_EVIDENCE, OpenDomain persists IDENTITY_BLOCKED, and no candidate generation or evidence collection occurs; replay returns the same typed outcome. Contradiction through the full runtime and source-path presentation adversarial tests remain open.


## 8. Signed revocation now participates in P_id/OpenDomain revalidation

The full scoped pipeline test now revokes an in-scope evidence record during candidate evidence collection while also adding late evidence. The revoked record belongs to a non-target predicate, so the P_id distinguishing evidence remains available. The run:

1. verifies and persists the signed revocation receipt;
2. projects the evidence record as `REVOKED` in the new EvidenceDomainSnapshot;
3. detects the change against the original frozen P_id scope;
4. returns a durable revalidation obligation and demotes candidate admission;
5. replays the same obligation idempotently;
6. issues a new signed identity contract for the expanded scope and re-runs P_id;
7. admits the candidate only after the new P_id proof succeeds.

A code review found that the evidence replay baseline previously treated any change to an existing evidence entry as generic drift. That would have rejected a legitimate signed revocation before the OpenDomain revalidation stage. The baseline gate now permits only monotonic ACTIVE→REVOKED changes with a matching valid signed revocation receipt and ACTIVE→EXPIRED changes whose valid-to time has elapsed; all other baseline evidence drift remains fail-closed. The final scope comparison also includes the evidence projection snapshot reference, not only the entry tuple.

The evidence-backed P_id source resolver validates revocation receipts for records represented as REVOKED while stored as VERIFIED, and the EvidenceDomainSnapshot projection reflects receipt-backed revocation. CI run 51383331799 passes 726 tests per Python matrix and 52 PostgreSQL integration tests. Revoking identity-decisive evidence must still be tested to prove the new P_id result is INCONCLUSIVE/blocked; contradiction and adversarial replay cases remain open.


## 9. Identity-decisive evidence revocation is fail-closed end to end

After a successful scope re-proof, the integration test revokes both support records that establish the target participant's identity. It creates a new evidence snapshot, a new participant identity-scope digest and a new signed target contract for that exact snapshot. The real evidence-backed P_id service does not reuse the prior receipt: with the decisive support evidence revoked, it returns `INCONCLUSIVE` / `INSUFFICIENT_EVIDENCE`. OpenDomain converts this to a typed terminal `IDENTITY_BLOCKED` run result, persists the evidence snapshot and result digest, and returns no candidates. The candidate generator and evidence provider are both asserted not to have been called. A same-request replay returns the same result without recomputing P_id.

This closes the tested revocation distinction: non-target revocation changes the participant scope and can be re-proved under a new signed contract; revocation of identity-decisive evidence cannot be bypassed by merely signing a new contract and remains inconclusive until adequate verified evidence exists.


## 10. Typed P_id failure and candidate outcome matrix

The OpenDomain runtime's P_id non-lock path is now tested for:

- `INCONCLUSIVE` due to evidence conflict;
- `INCONCLUSIVE` due to search-budget exhaustion;
- `REJECTED`;
- `BOUNDED_ONLY`;
- `NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE`.

Each result retains the exact identity status, P(S) status, checker status and issue tuple; persists as `IDENTITY_BLOCKED`; and returns no candidates without calling the candidate generator or evidence provider. Replay returns the same typed result.

Candidate-level source-path tests assert `CONFLICT`, `FALSE`, `OUT_OF_SCOPE` and `INVALID`; the candidate result serializer round-trips `ADMISSIBLE`, `UNKNOWN`, `CONFLICT`, `OUT_OF_SCOPE`, `INVALID`, `RESOURCE_LIMIT` and `FALSE`. Remaining work is source-path UNKNOWN/RESOURCE_LIMIT, payload-tamper tests, and broader adversarial replay coverage.


## 11. Fresh contract re-proof after object and semantic scope revisions

The P_id reducer test now proves both sides of scope versioning for object and semantic axes:

- Adding an object to the declared object domain changes the participant identity scope digest; the old signed contract is rejected as `PS_SOURCE_IDENTITY_CONTRACT_NOT_FOUND`.
- Changing the semantic-domain snapshot/version likewise rejects the old signed contract.
- A fresh signed contract for a revised object-domain snapshot, with the same closed object set and refreshed closure certificate reference, allows P_id to re-prove `LOCKED_WITHIN_SCOPE`.
- A fresh signed contract for a semantic-domain snapshot expanded with an additional non-target predicate binding also allows P_id to re-prove `LOCKED_WITHIN_SCOPE` while preserving the original target predicate semantics.

This closes reducer-level fresh-contract re-proof for all three scope axes: object, semantic and evidence. Full OpenDomain runtime orchestration for object/semantic re-proof, and the equivalent PostgreSQL end-to-end path, remain acceptance gates.

## 12. Full runtime scope-axis re-proof and source-path uncertainty closure

The continuation checkpoint's section 30 supersedes the earlier section 29 ordering and records the exact code/test SHA and CI run. The verified additions are:

- Object-domain revision: the full evidence-backed P_id/OpenDomain test adds a new object plus signed evidence for the declared predicate language, issues a new immutable identity contract and proves fresh identity locking through `run_scoped`, typed compositional certificate replay and journal recovery.
- Semantic-domain revision: a changed semantic-domain snapshot receives a fresh signed identity contract and is independently reduced/replayed through the same runtime.
- PostgreSQL E2E: the three-predicate deployment integration test advances the durable local-scope head through expected-version CAS for object and semantic revisions. Each revision obtains a fresh identity contract, receipt, immutable identity record and P_id DAG certificate; OpenDomain run recovery is verified against PostgreSQL stores and tenant RLS.
- Actual contradiction and expiry paths: the real P_id reducer now sees signed SUPPORTS/REFUTES evidence for one identity claim and returns `INCONCLUSIVE / EVIDENCE_CONFLICT`; expired evidence/receipts return `INCONCLUSIVE / INSUFFICIENT_EVIDENCE`. Both are persisted as terminal `IDENTITY_BLOCKED` results with no candidate generation or provider call and stable same-request recovery.
- Candidate-level `UNKNOWN` and `RESOURCE_LIMIT` are exercised through the scoped runtime and durable result replay, complementing existing source-path `CONFLICT`, `FALSE`, `OUT_OF_SCOPE` and `INVALID` coverage.

Exact CI: SHA `db19f0013821769e86dadac6fd2e2124c07ee284691613c7bc7c7743f5211282`, run `51399504096`: 734 passed / 3 skipped on each Python version; PostgreSQL 16 integration 69 passed.

The remaining Alpha blockers are now adversarial P_id/receipt/certificate/tenant tamper and replay coverage, operation postcondition/readback contracts, broader candidate/solver resource-boundary tests, SIR/RuleProtocol completion, and one-by-one formalization of ecological relation semantics. Thirteen ecological relation kinds remain `DECLARED_NOT_FORMALIZED`; this audit does not authorize ecological relation admission.

## 13. Typed operation postcondition and pending readback boundary

The authoritative checkpoint is now section 31. The verified structural-operation addition is:

- A typed `PostconditionWitness` binds the condition, exact output snapshot digest, scope, field path, expected value, evidence refs, rule snapshot digest and checker identity/version.
- The primary kernel and independent checker independently resolve the actual candidate output value and verify its digest and evidence binding; an adapter-supplied PASS enum alone is insufficient on the opted-in typed path.
- A content-addressed `ReadbackContract` binds the target result-contract ref, scope, target, exact outputs and postcondition refs, plus provider/verifier refs.
- The runtime reports `PENDING_EXTERNAL_READBACK` while retaining `executable=false` and `authorization=NOT_GRANTED`. No provider call or external side effect is claimed.
- The deployment demo opts into typed postconditions and covers placement, identity-state preservation, task/P_exec failures and identity-break rejection. CI: SHA `18b07a4f...`, run `51402424475`, 739 passed / 3 skipped on each Python version, PostgreSQL 16 integration 69 passed.

Compatibility remains explicit: SIR/RuleProtocol Nmind nodes default to the legacy non-required typed-postcondition flag until their existing result/readback projection is mapped to these types and independently replayed. This integration is an Alpha gate, not completed work. A pending readback contract is not a signed live readback receipt.

The next audit focus is SIR/0.2 and RuleProtocol 2.1 mapping, adversarial witness/readback/authority tamper tests, signed live readback receipt schema, and operation result replay. External provider execution and production readback remain NOT IMPLEMENTED. Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`.

## 14. SIR / SIR V2 / RuleProtocol integration of typed postcondition and readback contracts

The authoritative continuation record is section 32. Verified additions:

- SIR validation binds opted-in Nmind postcondition witnesses and the content-addressed operation readback contract to the exact SIRReadbackContract, output structure/version, scope, identity contract, provider method, verifier-specific PASS proof obligations and result-contract reference.
- RuleProtocol's output contract now carries the typed readback contract refs, postcondition witness digests and result-contract refs derived from SIR; alignment recomputes them and rejects mismatches. JSON codec normalization preserves typed binding values.
- SIR/0.2 draft JSON schema includes optional PostconditionWitness, OperationReadbackContract and explicit typed requirement flag. SIR V2 decoder remains backward-compatible only for omitted fields with declared dataclass defaults; unknown and missing required fields remain rejected.
- SIR V2 validation and its RuleProtocol output contract now bind the typed readback and witness digests; tests rebuild backend preservation artifacts for the modified SIR hash and reject provider/witness substitution.
- CI SHA `5325a892...`, run `51405592342`: 745 passed / 3 skipped on Python 3.11/3.12/3.13; PostgreSQL 16 integration 69 passed.

The typed path remains opt-in for compatibility. All new SIR/0.2 side-effect operations declaring a result contract must be migrated to require typed witnesses; the DSL/compiler must generate witnesses from declared postcondition expressions; and the pending readback contract still needs a signed live receipt and independent verifier. No external provider execution or live readback is implemented. Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`.



## 15. Typed postcondition operators and provider-bound signed readback

The current continuation checkpoint's section 34 supersedes this audit's earlier section 14 for the latest SIR/RuleProtocol/readback delta.

Verified code/test HEAD `7dda8ad233efb645a2f2bb9a39553779f6f7819419f986d5f110269c71afa2b9`, CI run `51415331718`: Python 3.11/3.12/3.13 each 753 passed / 3 skipped; PostgreSQL 16 tenant-RLS/store integration 69 passed.

- SIR V2 compiler now lowers scalar field-to-constant postconditions using `EQ`, `NE`, `LT`, `LE`, `GT` and `GE`. The typed witness records the operator, and primary and independent checkers evaluate it. Default EQ digest and SIR canonical hash compatibility is preserved.
- Protocol readback receipts now bind the contract's observation-method/provider reference and a signed observation-evidence snapshot digest. Ed25519 and HMAC verification reject provider substitution and observation-digest mutation.
- Protocol lifecycle records persist the provider binding; SQLite and PostgreSQL audit replay accept the typed six-element contract tuple while preserving legacy five-element tuples. The coordinator test exercises signed provider-bound readback through durable audit replay.
- The receipt digest is signed but its underlying evidence snapshot is not yet independently resolved and checked by a separate evidence verifier. The observation-method reference is not yet backed by a production provider-key registry/KMS trust lifecycle.
- Single-output and scalar expression limits remain. Multi-output witness coverage and richer compound/relational DSL operators are not implemented. The deployment demo remains non-executable pending real external readback; no production provider was invoked.
- Ecological relations remain unformalized; no universal open-world completeness or Production GA claim is made.


## 16. SIR-bound semantic readback and independent evidence verification

This section supersedes earlier status snapshots for the typed readback path. Verified HEAD `863438d6f2fe1ba51d0aedcca1af3dc737cc3f983cdbf5cda94777e58922ca1d`, CI run `51420714224`: Python 3.11/3.12/3.13 each 759 passed / 3 skipped; PostgreSQL 16 tenant-RLS/store integration 69 passed.

- SIR V2 protocol binding includes complete `PostconditionWitness` specs in each readback contract row, not only condition refs or witness digests. The lifecycle tuple and SQLite/PostgreSQL audit replay retain the nested specs.
- `EvidenceStoreReadbackResolver` is tenant-pinned and verifies the evidence store integrity, exact fresh observation subset digest, provider/method ref, target/version/scope, state hash, evidence receipts and witness digests.
- The resolver independently evaluates the typed observed attribute path using EQ/NE/LT/LE/GT/GE and checks that four-valued evidence agrees with the semantic result. MATCH requires all conditions true; MISMATCH requires at least one proven false condition; UNKNOWN and CONFLICT are rejected.
- Historical observations from older versions or state hashes are not mixed into the current readback snapshot. SQLite and PostgreSQL integration tests cover the typed path.
- Still not a live external-provider implementation: the current provider reference is the SIR observation-method reference, not a production provider-key registry. KMS/HSM, provider key lifecycle, live external state acquisition and independently initiated external readback remain open.
- The current profile is single-output and scalar-only. Compound/relational DSL, quantifiers, multi-output witnesses, formal ecological relation semantics and universal open-domain completeness are not claimed.
- Next gate is a single reproducible internal Alpha integrating the existing P_id/OpenDomain proof path, ProofCertificateV2, SIR/RuleProtocol and signed semantic readback; production gates remain separate.


## 17. P_id/OpenDomain proof consumed by the integrated SIR/RuleProtocol Alpha (2026-12-24)

This section updates the downstream integration status only; it does not expand the mathematical scope of the finite P_id/OpenDomain proof.

- Verified code/test HEAD: 7fa5d3383c359ae729349bba89fe998a91efe433917f1284a278ef6fa03cd0cf; CI run 51431422630 is fully green: Python 3.11/3.12/3.13 each 766 passed / 3 skipped, PostgreSQL 16 integration 69 passed.
- The deployment Alpha harness now consumes the accepted P_id/OpenDomain result and its compositional proof certificate, passes the identity-preserving candidate through the structural-operation runtime, and compiles the resulting typed operation to SIR/0.2 and RuleProtocol/2.1.
- The P_id certificate digest, identity contract, scope and evidence snapshot are bound through the signed P_id trust receipt and RuleProtocol request. The proof artifact references are not treated as EvidenceGraph record IDs: StructureSnapshot.evidence_refs contains actual signed source-evidence records, while P_id receipt/certificate references remain separate proof/trust references.
- The integration tests cover MATCH→VERIFIED_COMMITTED, proven MISMATCH→COMPENSATED, UNKNOWN/CONFLICT→READBACK_PENDING, signed UNKNOWN execution followed by successful reconciliation, and unresolved reconciliation→MANUAL_RECOVERY with the signed UNKNOWN reconciliation receipt retained in audit evidence.
- A versioned LCSE-NGM-ALPHA-RUN-BUNDLE/1.0 can be returned and exported as JSON. It captures the P_id identity record/certificate, compositional proof certificate DAG, scope and evidence snapshots, SIR/0.2 payload/hash, backend artifact, RuleProtocol request/trust receipt, readback evidence snapshot, lifecycle record, signed transition receipt evidence and audit-chain result.
- This remains a deterministic internal demonstration using ephemeral/local stores and simulated providers. It is not live external-provider execution, not an independently initiated external observation, and not Production GA.

### Remaining P_id/OpenDomain-specific proof boundary

- The proof remains scoped to the declared object/semantic/evidence domains, finite candidate language, frozen evidence and rule snapshots, and explicit resource bounds.
- P_id/OpenDomain is now consumed downstream by SIR/RuleProtocol in the Alpha harness, but that does not make finite candidate admission equivalent to universal open-world ontology discovery.
- Scope-expansion re-proof and evidence revocation remain governed by the earlier closure sections. The Alpha run bundle is a reproducibility/audit envelope, not a replacement for proof replay or scope revalidation.


## 18. Real P_id plus multi-hop local proof source attestation (2026-12-24)

- Verified code/test HEAD: 6ca2c0f6a69baf04b0b335c44e5126918787660e4c0f0b70e64878971fd176e6; CI run 51435468280 is fully green: Python 3.11/3.12/3.13 each 768 passed / 3 skipped, PostgreSQL 16 integration 69 passed.
- The in-process independent trust profile now has a real cryptographic fixture with a signed Ed25519 P_id identity receipt, signed identity target contract, signed revocation snapshot, HMAC-signed local proof target contracts, Ed25519-signed source replay/revalidation receipts, and a nested local proof chain A→B→C.
- The verifier accepts the intact closure and rejects a forged terminal receipt signature, a revoked P_id receipt, and a missing terminal nested proof source.
- The test also establishes the digest-domain distinction: OpenDomainScopeSnapshot.scope_digest is not LocalScope.scope_digest. The source attestation binds the LocalScope digest separately and checks the OpenDomain snapshot reference plus exact projection equality.
- This closes a real cryptographic source-attestation gap but does not yet prove full subprocess replay. The fixture is not yet hydrated as a complete ProofReplayInputBundle V6 with committed scope providers, rule/evidence snapshots and a typed EcologicalRelationProofArtifact validated against the scope constraint. It also does not formalize environment derivation semantics or enable any relation admission.


## 19. V4 ecological artifact non-circularity and admission-gate support (2026-12-24)

- Verified code/test HEAD: `3af8353125f99cc199a048578f6eaac9228b5f43869142908f0bde197aa8356b`; CI run `51446494068`: Python 3.11/3.12/3.13 each 771 passed / 3 skipped; PostgreSQL 16 integration 69 passed.
- The ecological relation artifact builder now defaults to schema V4. V4 omits the full OpenDomain scope snapshot digest from its content-addressed body and binds the stable relation scope basis; ProofReplayInputBundle V6 independently carries the committed full scope snapshot and verifies its reference and exact LocalScope projection.
- V4 validation rejects a top-level scope snapshot digest and rejects full-scope digest fields embedded in the root, obligation and proof-reference certificate-node assignments. This prevents a producer from recreating the circular digest dependency inside the proof DAG.
- The admission gate accepts V3 and V4 artifacts; V3 remains a compatibility path. The isolated worker's ecological trust-profile verifier already recognizes V4. A complete certificate-DAG validation test now checks V4 artifact/certificate/constraint/target digest consistency and rejects circular full-scope fields independently in proof-reference, obligation and root nodes. An admission-gate path test confirms V4 passes the schema gate and reaches the expected semantic block (`INCONCLUSIVE / RELATION_SEMANTICS_NOT_FORMALIZED`), rather than being rejected as an unsupported artifact version. The V4 artifact also round-trips through the V6 typed hydration helper. The gate now explicitly binds the retrieved target contract's ref to the scope snapshot ref and the retrieved artifact's content digest to the signed target-contract digest. Proof-DAG node refs are globally unique across source-proof and obligation layers, and the relation root is forbidden from reuse as either layer. A V6 bundle-builder test now freezes a V4 artifact with committed old/new scopes, plan/task, certificate, evidence/rule snapshots and signed target contract and round-trips the canonical payload through typed hydration. The test stubs the bundle's full semantic validate method; it does not yet claim a fully validated worker replay.
- The real cryptographic multi-hop trust-profile fixture has been updated to V4 and still verifies a direct Ed25519 P_id proof plus nested A→B→C local proof chain, while rejecting forged terminal receipt, revoked P_id and missing leaf.
- This is not yet the complete serialized ProofReplayInputBundle V6 → isolated subprocess ecological replay. The multi-hop trust-profile test still invokes the trust-profile verifier using a bundle-shaped fixture. The next closure gate is to build the canonical V6 bundle with committed scope snapshots, evidence/rule artifacts and typed relation artifact, hydrate it in the subprocess, and assert exact digest echo and independent decision.
- Environment derivation remains `DECLARED_NOT_FORMALIZED`; admission must remain fail-closed and must not return `SATISFIED`. The v4 artifact schema removes a content-address cycle; it does not prove the relation's ontology or semantic truth.
- Production external providers, provider authority registry, KMS/HSM/PKI custody/rotation/revocation, distributed outbox, WORM audit and operational acceptance remain separate blockers.


### Theory source-page correction for the next relation-semantic profile

Direct PDF page reads confirm:
- Environment derivation definition and its necessity / original-identity-preservation / derived-structure-independence boundaries: printed pp. 658–659.
- Common ecological relation rules and Core Axiom 10, including the separation of relation ontology R from relation constraint group R(Sn), the ban on circularly deriving constraints from R's own definition, and dual-direction / dual-dimension double-negation plus non-substitutability: printed pp. 691–693. Printed pp. 688–690 are about logic-protocol switching and should not be cited as the relation-minimality section.
- RuleProtocol REL-01 environment derivation judgment criteria, schema and formal constraints: printed pp. 1832–1834.


## 21. V6 trust-profile and subprocess transport-budget delta

- Code/test HEAD: `90d5f40fc1016b1c41e5256b4b8a56bbdc26c544565b9cd342e8e6a59769e306`; CI run `51451430981` fully green: Python 3.11/3.12/3.13 each 773 passed / 3 skipped; PostgreSQL 16 integration 69 passed.
- The isolated worker trust profile now accepts legacy HMAC-SHA256 and pinned Ed25519 public-key-only local proof-revalidation authorities. The previously unreachable optional checker-version parser branch is corrected and both legacy/explicit HMAC forms plus Ed25519 signature verification have regression coverage.
- The V6 canonical bundle cap is 32 MiB. The subprocess request and worker stdin caps now share a 32 MiB + 64 KiB ceiling so a maximum-sized bundle plus its protocol envelope is transportable without widening the bundle itself.
- Remaining: the actual real P_id + A→B→C proof-source fixture has not yet been combined with a fully validated V4 V6 bundle through the actual subprocess worker. Existing tests separately cover real in-process source-chain verification, V4 artifact/builder hydration (with semantic validation stubbed), and generic V6 subprocess replay. Do not combine those separate tests into a claim that the complete ecological replay path is closed.
- Environment derivation remains DECLARED_NOT_FORMALIZED; no ecological relation is SATISFIED. Production external providers, independent live readback, KMS/HSM/PKI authority lifecycle, distributed outbox, WORM audit and operational acceptance remain open.


## 22. P_id / relation-basis target-contract parameter exclusion

- Code/test HEAD: `996cbd49035676062f994813e188e3d813b92f6d823f77192f47a7aa9290c043`; CI run `51452525918` fully green: Python 3.11/3.12/3.13 each 774 passed / 3 skipped; PostgreSQL 16 integration 69 passed.
- `OpenDomainScopeSnapshot.relation_basis_digest` now excludes both `target_contract_ref` and the corresponding `parameter_digests["target_contract"]` entry. This matches the V4 non-circular artifact contract: the relation artifact can bind a stable anchored-scope basis before the consuming relation target contract is signed.
- `to_identity_local_scope` now excludes the consuming target-contract parameter digest, consistent with P_id being a prerequisite to task/relation target contracts. The full scope digest continues to bind the target contract and all other scope inputs.
- Tests distinguish target-contract-only changes (stable P_id scope/relation basis) from genuine assumption changes (new relation basis and full-scope digest). This closes a previously hidden cycle that the V6 builder test had not caught because its full bundle validation was stubbed.
- Full V4 + real two-participant P_id + A→B→C V6 bundle validation and subprocess replay remain open. Do not infer completion from the new digest-domain tests.



## 23. Relation semantic-anchor regression correction (2026-12-24)

- Verified continuation HEAD: `fc7ee52427b0ed53affbe90cdca57b57282bc0d942755ea9f18fd14eaf059950`; checkpoint documentation is recorded in section 42 of `NGM_CONTINUATION_CHECKPOINT_2026-12-23.md`.
- CI run [51469858720](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51469858720) fully green: Python 3.11/3.12/3.13 each **775 passed / 3 skipped**; PostgreSQL 16 tenant-RLS/store integration **69 passed**; source compilation and JSON schema syntax validation passed.
- Root cause: the two-participant P_id fixture registered one semantic-domain relation reference but later used a different relation reference for the V4 artifact, signed target contract and scope constraint. The scope validator correctly rejected the constraint as out of scope.
- Correction: align the fixture's semantic binding reference to the exact later artifact/constraint/target-contract reference. One test fixture string changed; no production source, P_id scope derivation, relation validation or security boundary was weakened.
- This closes the previously failing relation-scope regression only. It does not prove complete V6 bundle validation or subprocess execution of the real P_id + A→B→C source closure.
- Next: combine the real V4 artifact, two real participant identity records, signed revocation snapshot, A→B→C source attestations, actual rule/evidence/scope snapshots and target contract into one fully validated V6 bundle; canonical roundtrip; independently pinned subprocess worker; exact digest echo and adversarial negative cases.
- Environment derivation and the thirteen declared ecological relation kinds remain `DECLARED_NOT_FORMALIZED`. This branch remains Research Kernel / Engineering Candidate, not Alpha or Production GA.


## 24. V6 subprocess schema downgrade rejection and relation-scope negative control

- Verified code/test HEAD: `6880c103c7dc2dc88ab8c049b4cbd19efcf3cc36bfb6e1b38417e9540d076679`; CI run [51470803643](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51470803643) fully green: Python 3.11/3.12/3.13 each **775 passed / 3 skipped**; PostgreSQL 16 **69 passed**.
- The subprocess adapter now requires `lcse-proof-replay-input/6` on both the in-memory bundle and the serialized payload returned by `to_payload()`. Direct lower-level calls cannot bypass the schema pin. Legacy V1 and in-memory/payload schema disagreement fail closed before process launch.
- The relation-scope test now explicitly confirms that the correct semantic anchor validates and a mismatched relation reference remains rejected as `ECOLOGICAL_RELATION_CONSTRAINT_RELATION_OUT_OF_SCOPE`.
- This closes the adapter's V6 schema downgrade gap and adds a negative regression for the relation scope gate. It does not close the real V6 ecological multi-hop subprocess path.
- Remaining: one fully validated V6 bundle containing real P_id identity records and revocation snapshot, V4 relation artifact/constraint/target contract, A→B→C local proof-source attestation closure, complete rule/evidence/scope artifacts, canonical roundtrip, actual subprocess worker, independent trust profile, exact digest echo and adversarial negatives.
- Environment derivation and all thirteen ecological relation kinds remain `DECLARED_NOT_FORMALIZED`; no Alpha or Production GA claim.


## 25. V6 builder validation-bypass removal (2026-12-24)

- Code/test HEAD: `388a952e76b9fe2a8dd40d30a438e925ec27c9b2c1d4393f6579fc1bc8957cef`; CI run [51474261181](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51474261181) fully green: Python 3.11/3.12/3.13 each **775 passed / 3 skipped**; PostgreSQL 16 integration **69 passed**.
- Removed the `ProofReplayInputBundle.validate` monkeypatch from the V4 ecological artifact builder fixture. The fixture had synthetic P_id binding placeholders, no real P_id receipt attestations and no corresponding ecological relation constraint; it therefore was not a valid V6 ecological bundle.
- The test now asserts that `ProofReplayInputBundleBuilder.build()` rejects this incomplete artifact. This prevents a test-only validation bypass from being misread as a successful V6 roundtrip.
- The non-ecological V6 bundle roundtrip and generic subprocess tests remain valid but independent. Real two-participant P_id signatures and real A→B→C source-chain signatures still exist only in the separate in-process tests.
- **Still open:** one integrated fully validated V6 bundle combining both real P_id participant receipts, V4 relation certificate/artifact/constraint/signed target contract, A→B→C local source certificates and signed revalidation receipts, real evidence/rule/scope snapshots and rule artifacts, canonical payload roundtrip, and actual isolated subprocess worker execution under a separately pinned trust profile.
- Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; no relation is promoted to `SATISFIED`. This is neither Alpha nor Production GA.


## 26. Combined real two-participant P_id/V4 artifact trust verification (2026-12-24)

- Integration branch `research/ngm-v6-real-pid-closure-2026-12-24`; code/test base `aeefa2a5b5c976826c703afcba52d1ceb996f2536e367284789715533230dba6`.
- Added a real two-participant direct-source attestation set for the V4 relation artifact. Each attestation carries its actual signed P_id identity contract and receipt record; both share a signed Ed25519 revocation snapshot and are verified through the configured issuer/verifier identity map.
- Negative cases target the exact participant receipt by ref and reject signature tampering, revocation of that receipt, and omission of one direct source.
- Local source test helpers now accept explicit local proof-reference rule refs and source root rule refs, enabling future distinct per-source rule artifact construction.
- This is a combined in-process trust-profile verification only. It is not yet a complete V6 replay bundle and is not subprocess evidence.
- Remaining release gate: integrate the real A→B→C local proof chain into the same V4 artifact/source graph, construct actual rule/evidence/scope snapshots and all rule artifacts, validate/roundtrip a real V6 bundle, then replay it through the isolated subprocess worker with independently pinned trust roots. Require exact digest echo and tamper/revocation/missing/orphan/cycle/tenant/scope/target negatives.
- Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; no ecological relation is `SATISFIED`. Alpha and Production GA remain open.


## 27. Green CI for two-participant P_id/V4 in-process source verification (2026-12-24)

- Code/test HEAD: `5ddfe2d1a70e275b538d1548c12526aff0609d5c32a975733ca773cd081dd375`; CI run [51475255202](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51475255202) fully green: Python 3.11/3.12/3.13 each **775 passed / 3 skipped**; PostgreSQL 16 **69 passed**; compileall and JSON schema validation passed.
- The combined direct-source test verifies two real P_id receipts and their identity contracts under one actual V4 relation artifact and one signed revocation snapshot using the configured in-process trust profile.
- Negative cases verify rejection of a forged signature on the exact referenced participant receipt, revocation of that same receipt, and omission of one of the two direct attestation roots.
- A fixture variable mismatch was corrected to use the actual `_contract_verifier` returned by the evidence-backed fixture. No production verifier or acceptance behavior was changed.
- **Still open:** the two-participant P_id source graph and the A→B→C local source chain remain separate in-process fixtures. They are not yet one artifact/attestation closure, one fully validated V6 bundle, or one isolated subprocess replay. The next gate is to compose those sources, provide all real snapshots/rule artifacts, require `bundle.validate() == ()`, canonical payload roundtrip, and run the actual worker with a separately pinned trust profile.
- Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; Alpha and Production GA remain unachieved.


## 28. Combined two-participant P_id and A→B→C in-process closure graph (2026-12-24)

- Code/test HEAD: `38a3eec0c3b91586dcbc0ff2818814613ffb776fbd45ff6647d23f469f356afe`; CI run [51475618016](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51475618016) fully green: Python 3.11/3.12/3.13 each **775 passed / 3 skipped**; PostgreSQL 16 **69 passed**; compileall and JSON schema checks passed.
- The real multi-hop source fixture now issues two distinct P_id participant receipts/contracts. One attestation graph contains both direct P_id roots and the direct local proof A with nested B and C. The in-process pinned trust profile verifies the P_id contract/receipt signatures, revocation snapshot, local source target contracts, Ed25519 revalidation receipts and nested certificate-node consumption.
- Negative coverage includes forged C receipt, revocation of the referenced participant P_id receipt, and omission of the C leaf.
- **Representation boundary:** this combined traversal test uses an artifact-shaped `SimpleNamespace` fixture. It is not an actual V4 `EcologicalRelationProofArtifact` instance, and it is not a fully validated V6 bundle or subprocess execution. The separate two-participant test does validate the actual V4 artifact and direct P_id bindings.
- Next: merge the tested two-P_id + A→B→C source graph into one actual V4 artifact/certificate/constraint/target contract, supply all actual evidence/rule/scope snapshots and rule artifacts, build a real V6 bundle with no validation stubs, canonical roundtrip and run the isolated worker under a separately pinned trust profile. Expect INCONCLUSIVE if ecological relation semantics remain unapproved, but verify all configured cryptographic sources and exact digest echo.
- Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; Alpha and Production GA remain open.


## 29. Actual V4 artifact binds two P_id roots and A→B→C signed local proof closure (2026-12-24)

- Code/test HEAD: `52faefa3d51701e76aa2ac1a3167ce502412982ea1cbea76b96e801bf36c3bf9`; CI run [51476372014](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51476372014) fully green: Python 3.11/3.12/3.13 each **775 passed / 3 skipped**; PostgreSQL 16 **69 passed**; compileall and JSON schema checks passed.
- The actual `EcologicalRelationProofArtifact` V4 now contains both participant P_id proof-reference bindings and direct local proof A. Its actual relation certificate has typed proof-reference nodes, a P_id obligation node consuming both P_id roots, a source-core obligation node consuming A, and a relation root consuming both obligations. The actual relation constraint and signed relation target contract bind the complete required proof-reference set.
- The same actual V4 artifact is exercised with signed P_id receipts/contracts/revocation and local A→B→C proof-source attestations. The in-process trust profile verifies all source signatures and nested certificate-node consumption. Negative cases cover out-of-scope relation anchor, forged P_id receipt, revoked P_id receipt, forged C revalidation receipt and missing C leaf.
- **Still open:** this actual V4 artifact/source closure is not yet wrapped in a fully valid V6 `ProofReplayInputBundle`; the actual builder path has not yet consumed the real rule/evidence/scope snapshots and all relation/A/B/C rule artifacts; no canonical V6 roundtrip or subprocess replay is claimed.
- Next: construct the complete V6 bundle using actual stores/snapshots/rule artifacts, validate without monkeypatches, canonical roundtrip and exact digest, then run the isolated worker with an independently pinned trust profile. The checker may return INCONCLUSIVE for unapproved ecological proof-reference semantics, but all configured cryptographic sources must still be verified.
- Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; Alpha and Production GA remain open.


## 30. Full V6 + actual V4 + two P_id + A→B→C subprocess integration (2026-12-24)

- Code/test HEAD: `021ac0f8666e60c7d2b89326f71fdc6b32308fd909daecc482f13a1cd7b5d9bd`; CI run [51479761990](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51479761990) fully green: Python 3.11/3.12/3.13 each **775 passed / 3 skipped**; PostgreSQL 16 **69 passed**; compileall and JSON schema checks passed.
- The actual V4 artifact and relation certificate/constraint/signed target contract, two real P_id roots, local A→B→C source closure, actual scope/evidence/rule snapshots and every required rule artifact are now assembled by `ProofReplayInputBundleBuilder` into one V6 bundle. No validation monkeypatch is used. `bundle.validate() == ()`, V6 canonical payload roundtrip and exact digest are asserted.
- The exact V6 payload is replayed by the real isolated `proof_checker_worker` through `SubprocessIndependentProofChecker`, with a separate pinned trust profile. The worker returns INCONCLUSIVE intentionally because ecological proof-reference semantics are not yet approved; it verifies root target-contract signature, rule publication signatures, P_id contract/receipt/revocation, A/B/C local target contracts/revalidation receipts, and bounded source closure before returning. It echoes the exact bundle digest.
- Subprocess negative tests alter a real participant P_id receipt signature and the C-leaf local revalidation receipt signature. Both modified bundles remain structurally valid; the worker independently returns FAIL and echoes each modified bundle's exact digest.
- V6 hydration was fixed to rehydrate `OpenDomainScopeSnapshot.relation_constraints` as typed `EcologicalRelationConstraint` instances; JSON-roundtripped dicts no longer invalidate scope/artifact linkage. Worker preflight verifies root target contract and rule publication receipts before ecological semantic-profile INCONCLUSIVE.
- Remaining: explicit subprocess tamper tests for root target contract and rule publication receipt; approve ecological proof-reference/obligation semantics; full OS sandbox; durable P(S)+OpenDomainPipeline transaction/revalidation/readback closure; Alpha deployment acceptance and production hardening. The worker adapter remains a bounded process launcher, not a complete sandbox. No ecological relation is `SATISFIED` solely by this integration test.


## 31. Root target-contract and rule-publication trust negative subprocess coverage (2026-12-24)

- Code/test HEAD: `b2974b8bc0016ee3d9a8a6b470cc6868c50f6b023ffcd7fdd3b1a86268061e68`; CI run [51480091731](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51480091731) fully green: Python 3.11/3.12/3.13 each **775 passed / 3 skipped**; PostgreSQL 16 **69 passed**; compileall and JSON schema checks passed.
- The subprocess test now alters the root relation target-contract signature while keeping the V6 bundle structurally valid; the independent worker returns FAIL and echoes the exact modified bundle digest.
- A second subprocess case pins an incorrect RuleProtocol publication authority key; the otherwise valid bundle is rejected with FAIL because the worker cannot verify the rule publication receipts.
- Combined with the earlier forged P_id receipt and forged C-leaf Ed25519 receipt tests, the actual worker now has end-to-end negative coverage for identity, transitive source proof, root target contract and rule-authority trust.
- Semantic profile omission remains an intentional INCONCLUSIVE outcome after trust verification; this does not authorize ecological relation PASS.


## 32. Durable OpenDomain scope-commit → revalidation-plan enqueue saga (2026-12-24)

- Code/test HEAD `11f34c5561ee4eee841f0560417b86bb428169c72f55c2501abe86edddb251ff`; CI [51482888632](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51482888632) green: Python 3.11/3.12/3.13 each **777 passed / 3 skipped**; PostgreSQL 16 **69 passed**.
- `PostgresOpenDomainRuntime` now wires a durable `PostgresProofRevalidationStore`; the journal state machine and migration 047 add `REVALIDATION_ENQUEUED`.
- The committed scope and deterministic plan ID/digest are journaled before idempotent `register_plan`; only after registration does the journal advance to REVALIDATION_ENQUEUED and COMPLETED. Crash recovery rebuilds the exact plan from the frozen plan timestamp and immutable proof history and replays registration idempotently.
- This is a replay-safe outbox-style saga across two PostgreSQL stores, not a cross-store ACID transaction. Worker leasing remains independently enforced by the proof-revalidation store.

## 33. Proof-revalidation outcome projection into the next OpenDomain scope computation (2026-12-24)

- Both SQLite and PostgreSQL proof-revalidation stores now expose completed outcomes by exact `(scope_id, scope_digest)`.
- OpenDomain overlays the outcomes before scope expansion and again during recovery. PASS persists the new proof in the local-scope ledger and replaces the historical proof in the active proof set; FAIL excludes the historical proof from active proof computation but retains its audit record; INCONCLUSIVE remains unresolved and cannot be projected as PASS.
- Repeated projection is idempotent and checks immutable proof equality. A proof can only be newly projected when the local-scope head still matches its scope; otherwise the runtime fails closed.
- Test suite: Python 3.11/3.12/3.13 each **777 passed / 3 skipped**; PostgreSQL 16 **69 passed**.
- Remaining P(S)/OpenDomain closure gates: automatic P_id identity re-reduction and new identity receipt issuance; ecological proof-reference/obligation semantics and relation falsifiers; end-to-end operation authorization/execution/provider postcondition/readback; hardened OS sandbox and Alpha deployment acceptance. Do not equate the local-proof feedback loop with full Production GA.


## 34. OpenDomain-to-SIR/RuleProtocol handoff boundary (2026-12-24)

- Verified code/test HEAD `0d4b571970c966dab471158964d83b4b1a1a14264e34b52eec6573d607ead616`; CI [51586494882](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51586494882) fully green: Python 3.11/3.12/3.13 each **782 passed / 3 skipped**, PostgreSQL 16 **69 passed**, compileall/JSON schema passed.
- `OpenDomainProtocolHandoffService` is now exercised by a focused integration test with an admissible candidate, exact candidate digest/source-map binding, locked P_id identity binding, real Ed25519 receipt verification, signed revocation snapshot verification, evidence snapshot verification, signed backend registry resolution, SIR/0.2 backend compilation, RuleProtocol 2.2 compilation and delegation to the injected runtime.
- Fixture integrity was corrected to use the authenticated protocol scope's tenant and a consistent frozen test time; the reusable identity receipt helper now signs the requested tenant and matching revocation snapshot. No production trust check was bypassed or weakened.
- Evidence limitation: the bridge test uses in-memory test stores and a recording runtime stub. It does not yet prove bridge composition with PostgreSQL protocol request/lifecycle stores, coordinator recovery, external authorization/provider dispatch or real independent readback. No external side effect is performed.
- Next: adversarial bridge refusal tests (tenant/receipt/revocation/candidate/scope/backend drift), then compose with the PostgreSQL protocol runtime and authenticated tenant application boundary. Fresh P_id target-contract issuance must remain an explicit trusted authority action; a reducer must not self-issue a new contract when the identity scope or candidate language changes.
- Ecological proof-reference semantics remain unapproved; V6 subprocess returns intentional INCONCLUSIVE. Alpha and Production GA remain unreleased.


## 35. Bridge trust-boundary adversarial refusal coverage (2026-12-24)

- Code/test HEAD `eee0af4aca22211baea15b9d68ca92d4fd19099d9ba896d9746079ec2b161168`; CI [51587725222](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51587725222) fully green: Python 3.11/3.12/3.13 each **782 passed / 3 skipped**, PostgreSQL 16 **69 passed**, compileall/JSON Schema passed.
- The OpenDomain handoff test now checks four negative conditions: altered candidate payload/digest, altered P_id scope digest, identity-record tenant mismatch, and a valid signed receipt explicitly revoked by the signed revocation snapshot.
- Every negative case fails before `protocol_runtime.create_and_run`; the runtime call count remains unchanged. Revocation reaches the RuleProtocol trust verifier and produces `RULE_PROTOCOL_P_ID_TRUST_RECEIPT_INVALID`.
- The preceding positive test still verifies the locked P_id binding, Ed25519 receipt, revocation snapshot, evidence snapshot, signed backend registry, SIR/0.2 lowering and RuleProtocol 2.2 compilation.
- Remaining bridge boundary gaps: backend-authority signature/trust negative, PostgreSQL protocol runtime composition, durable request/SIR recovery and lifecycle audit from this handoff, and real authorization/provider/readback integration. Alpha remains unreleased.


## 36. Backend registry authority refusal added and verified (2026-12-24)

- CI [51588457560](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51588457560) fully green at checkpoint `402039fdc5cd6f15c6aca47b669cb8246f72c1facb9c8f02237576b11307a50d`: Python 3.11/3.12/3.13 each **782 passed / 3 skipped**, PostgreSQL 16 **69 passed**, compileall/JSON Schema passed.
- The bridge test replaces the backend registry's authority verifier with an unrelated key while leaving the profile publication receipt untouched. SIR backend lowering rejects with `BACKEND_PROFILE_ATTESTATION_INVALID` and the protocol runtime is not called.
- The bridge now has tested fail-closed negatives for candidate source-map digest drift, P_id scope drift, tenant mismatch, revoked P_id receipt and backend authority trust drift.
- This remains a test-store/recording-runtime bridge test. PostgreSQL protocol-runtime composition, bridge-level durable recovery, actual authorization/provider execution and authoritative readback remain unproven. No Alpha release.


## 37. PostgreSQL protocol-runtime handoff and restart boundary (2026-12-24)

- Verified code/test HEAD `84e126e801d604936e7590f2d5ec276bcf9ad30a99a1d9eeb1c586449f137c47`; CI [51600579858](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51600579858): Python 3.11/3.12/3.13 each 782 passed / 4 skipped, PostgreSQL 16 70 passed, compileall/JSON schemas passed.
- New PostgreSQL E2E sends an OpenDomain candidate + locked P_id binding + SIR through `OpenDomainProtocolHandoffService` into `create_postgres_protocol_runtime`. It verifies canonical request/SIR persistence, hash binding, `VERIFIED_COMMITTED`, lifecycle audit chain and exact SIR roundtrip.
- A fresh runtime object over the same stores resumes the committed protocol; execution provider call count remains one. A different tenant context cannot read the request/SIR pair or lifecycle record.
- Claim boundary: PostgreSQL protocol lifecycle and request/SIR stores are real; test fixture creates the immutable request snapshot table in its isolated schema using the same contract as migration 032 rather than applying the complete migration runner. Candidate and P_id identity stores remain in-memory test stores; auth, execution, readback and compensation providers are deterministic test doubles. No live external side effect or authoritative provider readback is demonstrated.
- Still open: authenticated `create_postgres_open_domain_application()` composed directly with the handoff; Postgres candidate/P_id/target-contract stores in that exact end-to-end path; full migration-runner deployment path; independent external provider integration/readback; OS sandbox.
- P_id target-contract renewal must be two-party: a typed exact-scope renewal request is generated by the reduction boundary, then an independent authorized authority signs and persists a new contract. No reducer self-signing or old-scope contract reuse.
- V6 cryptographic source closure remains complete at its prior bounded claim boundary, but ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; the worker's INCONCLUSIVE outcome remains intentional. Alpha NOT_RELEASED; Production GA NOT_STARTED.


## 38. Authenticated application-to-protocol orchestration contract (2026-12-24)

- Verified code/test HEAD `390196b23b49b2b8eb69ec5cf0c0ce020391daa200940f26c590468eeea06bea`; CI [51601705273](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51601705273): Python 3.11/3.12/3.13 each 787 passed / 4 skipped; PostgreSQL 16 70 passed; compileall/JSON schema checks passed.
- Added `OpenDomainProtocolApplicationService`: calls the authenticated OpenDomain application boundary before handoff; binds the same server-derived tenant context through trusted SIR construction and bridge invocation; requires explicit candidate selection and candidate admissibility/TRUE evidence; verifies exact SIR against principal/request/result/candidate via an injected trusted builder; and binds run ID/claim/scope to the authenticated idempotency key.
- Refuses non-admissible or duplicate candidates, SIR verification failure, and request/claim/scope drift before protocol runtime invocation. Tenant context is reset on success and failure.
- Test boundary: orchestration unit tests use fake application and bridge, not the actual PostgreSQL application bundle. The separately green PostgreSQL E2E covers bridge-to-PostgreSQL protocol runtime, not the entire authenticated OpenDomain application-to-bridge stack.
- Next: migration-runner-backed full composition with `create_postgres_open_domain_application()`, Postgres candidate/P_id identity/target-contract stores, trusted SIR builder and Postgres protocol runtime under a least-privilege runtime login. P_id renewal needs a typed authority request and independent contract issuer; no reducer self-signing. External provider and authoritative readback remain unproven.


## 39. Typed P_id contract renewal and durable OpenDomain recovery (2026-12-24)

- Verified code/test HEAD `af4bdefea768de061f4690e42e43668f6126d1d2ffd0454a6bc70afb7668807a`; CI [51603628606](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51603628606): Python 3.11/3.12/3.13 each 792 passed / 4 skipped; PostgreSQL 16 71 passed; compileall/JSON schema checks passed.
- Missing exact-scope contract is no longer an opaque generic reduction rejection. The resolver emits a content-addressed `PSIdentityTargetContractRenewalRequest`; reducer returns `CONTRACT_RENEWAL_REQUIRED` and cannot issue receipt/proof.
- `PSIdentityTargetContractRenewalService` is a separate authority-side component. Its approval verifier receives the exact renewal request and exact proposed contract terms; a changed candidate-language version or other term cannot reuse the approval. The issuer uses the matching Ed25519 signer/verifier, exact-scope binding, tenant context, store write, exact readback and integrity verification.
- OpenDomain run result persists the typed renewal request in its `IDENTITY_BLOCKED` journal and restores it after recovery. Object-domain and semantic-domain expansions both require fresh contracts for their new identity-local scope digests.
- PostgreSQL E2E now exercises the blocked request, durable recovery, authority-approved fresh contract issuance into the real PostgreSQL target-contract store, and a subsequent new OpenDomain run that produces a fresh P_id receipt/certificate bound to that contract. Old scope contracts remain immutable and are not reused.
- Test authority approval verifier is deterministic and binds request+terms digest; no live enterprise approval provider or KMS/HSM is claimed.
- P_id renewal is now integration-tested; remaining P(S)/OpenDomain gap is the one-stack composition of actual authenticated PostgreSQL OpenDomain application + durable candidate/P_id stores + trusted SIR builder + protocol orchestration + PostgreSQL RuleProtocol runtime under one least-privilege migration-runner schema. Provider effects and authoritative readback remain separate.


## 40. PostgreSQL application/orchestration composition (2026-12-24)

- Verified code/test HEAD `62e82648134b25a46dc306a7515a352274b627f3774051d3e4b24cb944a1f476`; CI [51605854800](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51605854800): Python 3.11/3.12/3.13 each 792 passed / 4 skipped; PostgreSQL 16 71 passed.
- The real `create_postgres_open_domain_application()` bundle now runs through `OpenDomainProtocolApplicationService` in a PostgreSQL integration test. Real claim grants, rate limiting, run/evidence/candidate stores and P_id stores are used; the same tenant context spans authenticated application execution and the orchestration handoff. `revocation_verifier` is now explicitly injectable through the app factory and tested.
- Scope resolver and bridge/SIR builder are test doubles in this composition test. The actual signed Postgres scope resolver and actual bridge compilation/admission + Postgres protocol runtime remain separately covered components, not yet one unified test.
- The stale base-scope attempt failed as designed with local-scope head mismatch after expansion; using the latest semantic-axis scope/digest passes. Scope and tenant identifiers are now distinct in the shared pipeline test fixture and conform to the DB claim-grant scope namespace.
- Next: replace the test scope resolver with `PostgresOpenDomainScopeResolver` and signed proof-target contract store; replace recording bridge with actual `OpenDomainProtocolHandoffService`, a trusted SIR builder, and `create_postgres_protocol_runtime()`. Keep simulated auth/provider/readback adapters explicitly labeled until real controlled provider integration.


## 41. Signed PostgreSQL scope resolver and tenant-bound evidence snapshot parity (2026-12-24)

- Verified code/test HEAD `2dbd8b0ae711ffa2141943a072447521089ce25074db7d3d875e7fed6179b3c1`; CI [51607248608](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51607248608): Python 3.11/3.12/3.13 each 793 passed / 4 skipped; PostgreSQL 16 71 passed.
- Application composition now uses real `PostgresOpenDomainScopeResolver`, `PostgresOpenDomainRunStore` and `PostgresProofTargetContractStore`; a signed target contract is persisted and checked against the committed scope snapshot, tenant, semantic version, assumptions and P_id target set. Scope mode is explicitly `CLOSED_PROVEN`.
- EvidenceGraph tenant-scoped digest now includes source tenant identity and is tested to equal the authoritative EvidenceStoreSnapshot digest. This closes the digest identity mismatch between P_id receipt, OpenDomain result and SIR snapshot anchoring for tenant-scoped graphs.
- The SIR builder and bridge in this application composition test are still test doubles; actual signed scope resolver is no longer a test double. Next: trusted dynamic SIR assembly + real `OpenDomainProtocolHandoffService`, initially with recording protocol runtime, then actual PostgreSQL protocol runtime.


## 42. Unified migration-backed OpenDomain/SIR/RuleProtocol runtime composition (2026-12-24)

- Latest code/test HEAD: `285125eca608fdeaa90dcdd8b3aaa0549db9620493df4d0d998bf8aeeaeef506`.
- Parent CI [51611625356](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51611625356) had all three Python-version jobs pass. Its PostgreSQL job failed at test setup because `test_postgres_migrations.py` still supplied the obsolete `backend_artifact_verifier` argument to the current bridge constructor. That argument was removed; the updated test has not yet received a fresh CI run.
- The migration-backed integration test now uses the real PostgreSQL OpenDomain application, actual signed PostgreSQL scope resolver/target-contract store, durable candidate/P_id stores, actual `OpenDomainSIRBuilder`, actual `OpenDomainProtocolHandoffService`, and actual `create_postgres_protocol_runtime()` in the same least-privilege migration-runner schema.
- SIR assembly uses a deterministic test assembly provider to provide versioned fragments and context. The builder itself loads and binds the actual candidate record, P_id identity receipt/contract, tenant-scoped evidence snapshot and exact committed scope digest; it assembles SIR/0.2 and its `verify()` path independently rebuilds and validates the exact SIR.
- The PostgreSQL protocol runtime now persists the canonical request/SIR pair and lifecycle; test adapters issue Ed25519 authorization, execution, readback and compensation receipts. The readback test provider writes fresh evidence into the actual PostgreSQL evidence store and the independent `EvidenceStoreReadbackResolver` validates it. The test asserts VERIFIED_COMMITTED, digest/audit integrity, restart resume without duplicate provider dispatch, and cross-tenant read denial.
- This integration test is **written but not freshly CI-verified at HEAD 285125e**. Do not call the entire composition green until a new PostgreSQL run passes.
- Provider adapters are still deterministic test fixtures, not live external provider integrations. The test does not establish real provider atomic fencing, production KMS/HSM, or production readiness.
- P(S)/OpenDomain closure status: durable scope/P_id/candidate/evidence binding and handoff path are now composed in one test; the P_id authority renewal path is separately PostgreSQL-tested. Still open: one same-stack test for renewal → new scope → fresh SIR/protocol handoff, plus relation-semantic formalization. Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; INCONCLUSIVE is not SATISFIED.


## 43. Verified PostgreSQL full-stack SIR/RuleProtocol integration and digest-axis separation (2026-12-24)

- Code/test HEAD `cff36b0303b7a644183fc29461803c4ad46ce5e9586441b3f5f95b497dcd7817`; CI [51619308493](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51619308493) fully green: Python 3.11/3.12/3.13 each 793 passed / 4 skipped; PostgreSQL 16 71 passed; compile-source and JSON syntax checks passed.
- The migration-backed test now composes the real PostgreSQL OpenDomain application, signed PostgreSQL scope resolver and target contract, durable candidate/P_id stores, real SIR builder, real handoff bridge, and real PostgreSQL RuleProtocol runtime in one least-privilege schema. Deterministic providers remain test adapters.
- It persists and verifies the canonical request/SIR pair, VERIFIED_COMMITTED lifecycle, request/SIR integrity, audit chain, fresh-runtime resume without duplicate dispatch, and cross-tenant denial. Readback observation evidence is written into PostgreSQL and independently resolved by `EvidenceStoreReadbackResolver`.
- Corrected a prior semantic conflation:
  - P_id identity-local `scope_digest` is not `OpenDomainRunResult.result_scope_digest`.
  - P_id `scope_evidence_snapshot_digest` is not the SIR evidence-store snapshot digest.
  - SIR DSL semantic version is not the P_id scope semantic-domain version.
- The SIR builder checks P_id receipt scope digest against its identity binding, P_id scope evidence digest against the resolved `EvidenceDomainSnapshot`, and full OpenDomain scope digest against the committed scope snapshot. The bridge verifies the SIR evidence-store snapshot independently and gives the P_id trust verifier the P_id receipt's own scope-evidence reference/digest.
- Protocol P_id trust verification now compares the signed identity receipt's domain semantic version rather than incorrectly substituting `sir.semantic_version` (the SIR language version).
- The above exact implementation is CI-verified at HEAD cff36b.
- Remaining boundaries: same-stack P_id renewal→fresh SIR/protocol handoff; formal ecological relation semantics; real provider atomic fencing/idempotency, UNKNOWN reconciliation and authoritative readback; production sandbox/KMS/HSM/deployment hardening. Ecological relation semantics remain DECLARED_NOT_FORMALIZED; Alpha NOT_RELEASED.



## 44. Same-stack authority-renewed P_id scope and repeated full-snapshot SIR/RuleProtocol execution (2026-12-24)

- Verified code/test HEAD `b3489b7963e6ab496da3cc50ab2dd1c774b49ea70e601392429ff5af27c3d0f9`; CI [51621364639](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51621364639) green: Python 3.11/3.12/3.13 each 793 passed / 4 skipped; PostgreSQL 16 71 passed; source compilation/JSON syntax passed.
- The migration-backed integration test now composes not only the initial OpenDomain→SIR→PostgreSQL RuleProtocol commit but also a second authenticated handoff against the independently authority-renewed semantic scope.
- The second handoff runs after the first protocol has appended signed readback evidence to the tenant evidence store. The full evidence-store digest changes, while the signed scope evidence-domain snapshot remains a distinct bounded projection. The SIR builder successfully binds both without polluting the scope graph with unrelated tenant evidence.
- The SIR builder now loads the complete canonical tenant evidence snapshot and verifies it against `OpenDomainRunResult.evidence_snapshot_digest`; it projects exact scope-local claims/records/verification receipts/revocations from `EvidenceDomainSnapshot.entries`, validates every record, and binds the projection through `EvidenceGraph.snapshot_digest`.
- SIR now preserves:
  - full evidence snapshot: `evidence_snapshot_ref/digest`;
  - scope-local evidence graph: `evidence_graph_ref` with `EvidenceGraph.snapshot_digest`;
  - source linkage: `EvidenceGraph.source_snapshot_digest` equal to the full snapshot digest.
- Generic SIR assembler/validator accepts this explicit source/projection distinction while retaining legacy graph-only contexts. SIR builder-specific validation still checks content-addressed graph and snapshot references.
- The second protocol is VERIFIED_COMMITTED; integrity/audit chain verify; fresh-runtime resume does not dispatch again; execution provider count is exactly two; cross-tenant load is refused.
- Readback test helper retains stable claim identities and writes unique observation records/receipts per protocol; all observations must agree with the signed current state.
- Remaining: production authority/KMS/HSM; real provider atomic fencing/idempotency, UNKNOWN reconciliation and authoritative readback; ecological relation semantics; OS sandbox and Alpha deployment hardening. Alpha NOT_RELEASED.



## 45. P_id finite-certificate replay added to the isolated V6 worker (2026-12-24)

CI [51625368212](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51625368212) is fully green at code/test HEAD `78ec9300c95a8c1164420fb3302dc75c3ca41c43714924fe9b43a567b742198f`: Python 3.11/3.12/3.13 each 793 passed / 4 skipped; PostgreSQL 16 71 passed.

The isolated V6 worker no longer treats a valid P_id receipt signature plus certificate digest as sufficient. It reconstructs an evidence-backed P_id projector from the frozen bundle scope/evidence snapshot and pinned trust roots, then independently replays the stored finite candidate language, generation manifest, projection and EAG-PS certificate via `PSIdentityReductionService.verify_record` / `check_ps_certificate_detailed`. The replay path is read-only. A test re-signs a receipt over an invalid finite certificate payload with matching certificate digest and confirms the worker rejects it.

The full V6 subprocess composition with real P_id participants and A→B→C local proof attestations remains INCONCLUSIVE. This is not ecological proof satisfaction. The next task is to isolate the INCONCLUSIVE cause and formalize the first ecological relation semantic profile; do not relax fail-closed behavior. Alpha NOT_RELEASED; Production GA NOT_STARTED.


## 46. Full V6 source closure verified; relation semantics remain the admission blocker (2026-12-24)

CI [51626435498](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51626435498) is fully green at code/test HEAD `2d83a1dccd27a4c44f6fbc4155f3bbb95aa98d93c9a98d85ebd041e8a2efadb0`: Python 3.11/3.12/3.13 each 793 passed / 4 skipped; PostgreSQL 16 71 passed.

The full V6 test now supplies exact signed rule digests for P_id and local proof reference nodes. The isolated trust profile verifies the complete source closure as True: two participant P_id records and finite-certificate replay, signed identity contracts/receipts/revocation, and the A→B→C local proof chain. The subprocess result remains INCONCLUSIVE, not because the source closure failed, but because ENVIRONMENT_DERIVATION is still DECLARED_NOT_FORMALIZED.

The worker now explicitly refuses to convert a valid cryptographic source closure or trusted rule allowlist into ecological PASS when the relation kind's semantic availability is not FORMALIZED. Existing bounded semantics for BOUNDARY_EXCLUSION and BINARY_OPPOSITION remain the only two ecological kinds currently marked FORMALIZED; their claims are limited to a frozen closed object universe.

Next: implement ENVIRONMENT_DERIVATION semantics from source/expanded P_id certificate comparison, environment-parameter anchoring, target independence, non-alienation and non-inheritance. Then bind the result into both worker and admission gate. Alpha NOT_RELEASED; Production GA NOT_STARTED.


## 47. Semantic verifier integrated into V6 worker and admission gate (2026-12-24)

CI [51628467189](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51628467189) is fully green at HEAD `7e4b7bbf741cb6b338eb0c945f8ef30c4068c5c3e6ca2be2bf9bbafdc483f7fb`: Python 3.11/3.12/3.13 each 798 passed / 4 skipped; PostgreSQL 16 71 passed.

The bounded finite semantic verifier is now called by both the isolated V6 worker and the ecological admission gate. The worker requires semantic PROVEN after P_id/source closure; REJECTED returns FAIL and unknown remains INCONCLUSIVE. The admission gate records the semantic proof digest and cannot return SATISFIED unless the same verifier returns PROVEN.

Tests now cover boundary-exclusion disjoint/overlap outcomes, binary-opposition exhaustive partition, missing identity evidence and worker fail-on-refutation. The P_id semantic extension check now binds receipt fields and generation/candidate-language digests to the actual PSIdentityRecord schema. A zero-predicate minimum is allowed only when it correctly represents the entire frozen finite universe.

The only currently FORMALIZED ecological kinds remain BOUNDARY_EXCLUSION and BINARY_OPPOSITION within a closed finite universe. ENVIRONMENT_DERIVATION, ENVIRONMENT_EVOLUTION, NECESSARY_CAUSAL_POSITION_GENERATION and SYMBIOSIS remain DECLARED_NOT_FORMALIZED. The full V6 environment-derivation bundle therefore remains INCONCLUSIVE. Alpha NOT_RELEASED; Production GA NOT_STARTED.


## 48. Full V6 source-closure subprocess gate passes; semantic closure remains open (2026-12-24)

**Verified branch/HEAD:** `research/ngm-handoff-adversarial-2026-12-24` / `ed742f00d987ed6a0afd041ad9fd1c2b0a85a83cd48e31666ac4ec4b8b5eba70`.

**CI:** [51678507859](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51678507859) fully green: Python 3.11/3.12/3.13 each **813 passed / 5 skipped**; PostgreSQL 16.16 **75 passed**; compileall and JSON Schema syntax checks passed.

The full V6 test now drives three real source tasks (C, B, A) through the isolated subprocess checker, obtains PASS decisions and exact bundle-digest echoes, and signs each source revalidation receipt over the exact V6 source bundle. The final V6 relation bundle includes two participant P_id records, a nested baseline P_id record with its own frozen source evidence snapshot, A→B→C certificates/attestations, rule/evidence artifacts, scope snapshots and the root target contract. Canonical hydration preserves the exact bundle digest.

The final root subprocess verifies the complete source closure but remains **INCONCLUSIVE** because ENVIRONMENT_DERIVATION is still DECLARED_NOT_FORMALIZED. This correctly separates cryptographic provenance from relation semantics. Negative subprocess cases reject tampered direct P_id receipt, nested baseline P_id receipt, C-leaf revalidation receipt, root target-contract signature and incorrect rule-authority key; additional source-closure checks reject revoked P_id and missing leaf cases.

The work corrected source-kind-specific contract reference validation and corrected the source-A certificate's evidence binding: baseline identity evidence belongs to the frozen evidence snapshot and nested P_id attestation, not as direct evidence for a typed proof-reference node. The source-A rule inputs are aligned to its actual certificate node order.

**Remaining semantic gate:** a separate in-process environment-derivation fixture exercises baseline/expanded P_id records and an anchored parameter-boundary semantic verifier, but it does not yet compose those artifacts into this same full V6 subprocess path. A's P(S) preservation across a genuinely changed environment-parameter boundary is therefore not yet proven end-to-end. Complete that binding and the source-core preservation, non-alienation, target B/C independence/non-inheritance obligations; then enforce the same semantic verifier in worker and admission gate. Keep ENVIRONMENT_DERIVATION unavailable for SATISFIED until then.

**Release boundary:** V6 cryptographic source closure is now verified at the research-kernel level. This is not an Alpha release, not live-provider execution, and not Production GA. External provider fencing/idempotency/readback, production trust roots/KMS/HSM, OS sandbox, WORM audit, resilience and operational acceptance remain outstanding.


## 49. Environment-derivation obligation/reference coverage and adversarial verifier tests (2026-12-25)

- Code/test HEAD `edf5f2dbc9917eb8fa73ffcc697ab0c8d0a3bceb1c6372cb927fbda5b37aae7d`; CI [51684572831](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51684572831) green: Python 3.11/3.12/3.13 each **820 passed / 5 skipped**; PostgreSQL 16 **75 passed**.
- The environment-derivation verifier now checks exact equality between all obligation-bound local proof refs and the constraint's required local proof refs. It treats direct participant P_id receipts as a separate typed class and checks exact direct participant coverage, unique refs, and exact local-proof-attestation coverage.
- Added adversarial tests for denial-witness digest tampering, UNKNOWN truth values in counterfactual P_id, counterfactual scope-anchor drift, out-of-snapshot denial evidence, root-certificate conclusion mismatch, missing obligation proof binding and unbound extra local proof attestations.
- This does not close environment derivation. The registry remains DECLARED_NOT_FORMALIZED; worker/admission remain fail-closed. The new semantic fixture is still in-process and does not represent the complete changed-boundary V6 subprocess path.
- Next: bind each obligation to typed proof-reference binding/certificate node/expected output digest and root-DAG consumption; independently check source non-alienation, target independence and R(Sn) established/minimal/non-substitutable proofs; then compose the changed-boundary baseline/expanded P_id semantics with the full V6 subprocess A→B→C bundle. Alpha remains NOT_RELEASED; Production GA NOT_STARTED.


## 50. Typed P_id/R(Sn) obligation witnesses in the environment-derivation verifier (2026-12-25)

- Current code/test HEAD: `34257d9899ce9fcefa254f1bcf0c923825be59eda78900f9f6446ccaacca4ae4`; CI [51686467763](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51686467763) green: Python 3.11/3.12/3.13 each **825 passed / 5 skipped**, PostgreSQL 16 **75 passed**.
- Added digest-bound `environment_obligation_witnesses` to the in-process semantic verification path. The verifier now recomputes source-core/non-alienation projections, participant and target independence, and R(Sn) element bindings for derived/established/minimal/non-substitutable proof roles. Each witness is bound to the frozen scope/evidence/rule/parameter boundary and actual participant P_id receipts/projection digests.
- The participant-independence proof refs are separately used for source-side and target-side `TARGETS_INDEPENDENT` witnesses; this preserves the existing precondition input contract and requires both sides to agree on the same projections.
- Missing witnesses remain INCONCLUSIVE; malformed or mismatched witnesses REJECTED. Added negative tests for target witness side-role tampering/missing, R(Sn) minimality tampering/missing non-substitutability, in addition to prior baseline, counterfactual and proof-reference adversarial cases.
- **Still not V6 semantic closure:** relation availability remains DECLARED_NOT_FORMALIZED. Existing real V6 subprocess coverage verifies direct P_id receipts, nested baseline P_id and A→B→C proof-source closure, but not one full V6 bundle with changed environment boundary + all 12 semantic obligations. New semantic fixture remains in-process.
- Next: compose full V6 changed-boundary baseline/expanded P_id plus all obligation certificates; replay in isolated subprocess; assert digest echo and adversarial negatives; only then update relation availability and worker/admission semantics. Alpha NOT_RELEASED; Production GA NOT_STARTED.
