> **SUPERSEDED 2026-12-26:** Resume from [NGM_CONTINUATION_CHECKPOINT_2026-12-26.md](NGM_CONTINUATION_CHECKPOINT_2026-12-26.md) and [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md). This dated checkpoint is historical only.

# NGM continuation checkpoint — 2026-12-23

Status: theory/design integration checkpoint and isolated research-branch implementation. NOT a production release, NOT merged to main, and NOT authorization to claim open-domain ecological admission complete.

> **Current continuation authority (2026-12-24):** Section 38 is the current continuation authority. Active branch: `research/ngm-proof-closure-admission-gate-2026-12-23`. Latest fully green code/test SHA: `3af8353125f99cc199a048578f6eaac9228b5f43869142908f0bde197aa8356b`; CI run `51446494068`: Python 3.11/3.12/3.13 each 771 passed / 3 skipped; PostgreSQL 16 tenant-RLS/store integration 69 passed. In addition to the Section 37 cryptographic multi-hop local proof chain, ecological relation proof artifact V4 now has a non-circular content-address contract, is the default builder schema, is accepted by the admission gate while retaining V3 compatibility, and rejects full-scope digest fields in every relation proof-DAG binding layer. V4 was validated against a complete relation proof DAG, constraint, snapshot bindings and target artifact digest. This is still not a complete ProofReplayInputBundle V6 → isolated subprocess end-to-end ecological replay, and environment derivation remains DECLARED_NOT_FORMALIZED. The middleware remains a Research Kernel / Engineering Candidate, not Production GA.

## 1. Repository boundary

- Authorized repository only: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`.
- Explicitly excluded repositories were not accessed.
- Default `main` remains unchanged by this continuation.
- Work is isolated on `research/ngm-proof-closure-admission-gate-2026-12-23`.
- Branch base: `4b02d9315052e87bca2bb791ec93b8737040cd484038ab96da5a7ac1ecd77d61` (`research/ngm-ecological-admission-integration-2026-12-23`).
- Documentation checkpoint HEAD before this reconciliation: `146678ed3daef00a686463b3303bdb139a3930946533e003328d598308652ca9` (code HEAD remains `c4887e0b2736528e676644efb9eb9737c1be275d6dc68b89684555341aa4e128`).
- CI run `51139766781`: success; Python 3.11/3.12/3.13 each report 639 passed, 3 skipped; PostgreSQL 16 tenant-RLS/store integration job passed. The three Python-matrix skips are optional psycopg-dependent PostgreSQL tests; the separate PostgreSQL 16 job is the live database integration lane.

## 2. Source material reviewed before this implementation slice

### Main Library source: 《爱与存在——逻辑迫使性结构存在论》V1.0

Relevant sections reviewed in source page ranges:
- Core essence deconstruction, all seven parts: PDF pp. 79–623. Part 1 contains deconstructions 1–8; parts 2–7 are separately read. Part 7 is the further argument on uniqueness, completeness, determinacy and minimality, not a seventh deconstruction.
- Logic-compulsive structural reduction system: pp. 624–772.
- AI computing architecture and virtual consciousness fitting materials: pp. 952–1123.
- Topological photonic structured-computation material, including section 3.7 and adjacent physical architecture: pp. 1124–1431.
- Genesis Compiler chapter 5 and its architecture/compilation material: reviewed within the chip/compiler section; the chapter's core range is approximately pp. 1374–1412, with adjacent compiler/physical mapping material reviewed through pp. 1532.
- Middleware-related content in the main volume: pp. 1533–1947.

These are targeted relevant sections, not a claim that every unrelated page of the 1,947-page volume was exhaustively studied. Some chip-document numeric performance statements are explicitly marked by the source itself as early-draft estimates rather than proven results; they remain unverified and must not become engineering claims.

### Engineering documents and DEV-0.17 source archive reviewed

- `LCSE_Middleware_V0.2.txt` (801 lines): full design baseline read, including theory/computation/middleware boundaries, P_id/P_exec/P_task, L0–L4, RuleRecord/RuleProtocol, SIR, four service boundaries, seven-layer flow, migration M0–M5, API/data/security/acceptance requirements.
- `GA_八阶段规范基线.txt` (604 lines): full G0–G7 release and acceptance process reviewed.
- `LCSE_前八次解构与计算理论_V0.9.txt` (810 lines): full historical unified theory/DSL/core/SIR specification reviewed. This is a historical eight-deconstruction-stage summary, not a replacement for the newer V1.0 seven-part core-deconstruction document.
- `M1_只读验收与语义映射审查_V1.2.txt`: reviewed the route, governance, Worker/Saga, PostgreSQL and mapping boundaries.
- DEV-0.17 README, baseline scope, build status, G0/G1, API contract, PostgreSQL security design, architecture mapping, V4.1 architecture, formal core, traceability, design review and final delivery report reviewed.
- DEV-0.17 source code was then inspected read-only in an isolated extraction. Its own test suite ran **186 passed / 1 skipped**; `scripts/verify_dev17_release.py` ran **14/14 checks passed**. The archive documents 59 V4.1.0 regression tests and 6 Adapter Golden tests; these are historical archive records, not the current NGM branch test evidence. No archive files were modified. See `00_PROJECT_CONTROL/DEV017_BASELINE_CODE_AUDIT.md`.

## 3. Unified conceptual boundary

1. `逻辑迫使性结构存在论 / LCSE Theory` is the overarching theoretical ontology.
2. `逻辑迫使性结构还原体系` is the common bottom-level meta-logical reduction basis and must be understood together with the structure-computation theory.
3. `逻辑结构运算体系` is the structure-native computation model developed within the theory; its seven-part V1.0 core-deconstruction must not be confused with the historical first-eight-deconstruction sequence.
4. AI computing architecture / virtual consciousness fitting, photonic structured-computation hardware, Genesis Compiler, SIR, RuleProtocol and Middleware occupy distinct computation, cognition, compilation, physical and engineering layers. None is identical to the LCSE Theory itself.
5. Middleware is the current practical transition/application entry point, not the whole theory or the whole structure-computation system.
6. LLM/semantic generation supplies candidates; the formal rule layer independently verifies; authorization is separate; execution is controlled; post-state requires authoritative readback.
7. P(S) minimality and completeness remain relative to the frozen universe, target extension, language/candidate set, interpretation, evidence snapshot, scope, precision and cost model. Finite-model certificates do not prove open-world ontology discovery.
8. Classical topological photonic simulation is not quantum computation. Chip performance numbers and universal hardware mapping claims require independent device-level evidence.

## 4. DEV-0.17 archive versus current NGM repository state

These are distinct engineering baselines and must not be silently treated as synchronized:

- DEV-0.17 ZIP: `V5.0-GA-BASELINE-CANDIDATE`, synthetic-only; G2 PostgreSQL RLS engine not empirically validated in that archive's reported environment; 102/102 legacy columns remain `OPAQUE_UNMAPPED`; Shadow/Canary not admitted.
- NGM research repository: newer `src/lcse_nextgen` kernel, open-domain scope/proof replay, PostgreSQL stores, signed target contracts and ecological relation proof artifacts. Its CI includes a PostgreSQL 16 integration lane. It is not proof that the DEV-0.17 archive has those changes or that all production gates are closed.
- The repository's default `main` and dated project status documents are not the sole source of truth; branch HEAD, commits, tests and dated checkpoints must be reconciled.

## 5. Work completed on this continuation branch

- Added `NGM_ECOLOGICAL_RELATION_ADMISSION_GATE_V1.md` as a fail-closed acceptance design.
- Extended proof revalidation planning with canonical `force_revalidate_refs`, so explicitly required dependencies can be forced into new-scope replay even if ordinary impact analysis would retain them as old-scope-only.
- Extended ecological replay service input with `required_proof_refs`, canonical validation and task-coverage checks.
- Added `EcologicalRelationAdmissionGate` and decision type; it checks tenant context, store integrity, target-contract signature/bindings, artifact/certificate bindings, proof dependency closure, replay plan/tasks, signed receipts, new-scope proof persistence/readback and certificate consistency.
- Added tests for forced dependency replay, missing forced proofs, fail-closed admission and bounded dependency limits.
- Added `NGM_PROOF_CLOSURE_BUNDLE_V2_REQUIREMENTS.md` documenting a further blocker discovered during integration audit.

## 6. Critical unresolved blocker — do not mark ecological relation admission complete

The current `ProofReplayInputBundle` v3 transports one proof record, one certificate and one ecological artifact bound to the relation-root certificate. The builder resolves the same ecological target contract/artifact for each revalidation task. Required dependency proofs usually have distinct certificates. Therefore the current builder does not yet provide a proven executable multi-proof closure path under the same ecological artifact/contract.

The gate is a fail-closed boundary and design/API prototype; it is not yet wired into `OpenDomainPipeline`, and it must not be used to promote ecological relation status to SATISFIED. The multi-proof bundle protocol must be upgraded first.

Required next design/implementation:
1. Define a bounded v4 proof-closure bundle that carries each dependency proof/certificate and exact proof-ref-to-certificate/node binding, or a single compositional certificate DAG proving every required proof_ref.
2. Ensure the root relation proof consumes independently verified dependency conclusions, not opaque assumption strings.
3. Use the existing `PostgresProofCertificateStore` V2 parser and migration `035_proof_certificate_v2_schema.sql`; finish adversarial PostgreSQL 16 tests for V2 certificate readback, RLS, immutability, event-chain integrity and version pinning.
4. Add independent checker support for the complete closure package and signed receipt binding the complete closure digest.
5. Add adversarial tests for omitted/transitive/cyclic/stale/revoked/cross-tenant dependencies, partial PASS, certificate substitution, snapshot drift and readback mismatch.
6. Only then wire the admission gate into a two-phase OpenDomainPipeline that prevents candidate/evidence mutation from invalidating the scope/proof snapshot between admission and final commit.

Until those steps pass, ecological relation outcomes remain UNKNOWN/INCONCLUSIVE; no Shadow/Canary or production claim follows from the current branch CI.

## 7. Next engineering sequence

1. Finish proof-closure bundle v4 and independent checker semantics.
2. Complete PostgreSQL 16 RLS/immutability/integrity verification for the existing tenant-scoped `PostgresProofCertificateStore` V2 support and pin the schema/migration contract.
3. Integrate dependency-first replay and relation-root replay as a recoverable workflow with immutable request IDs, idempotency, fencing and signed receipts.
4. Refactor OpenDomainPipeline into candidate preparation, evidence/scope finalization, proof replay/admission and final candidate publication; avoid admitting candidates before the final scope is proven.
5. Run end-to-end PostgreSQL 16 tests and failure injection; verify restart/replay determinism and no false admission.
6. Reconcile project status/roadmap/architecture docs with actual HEAD and test evidence.
7. Continue broader open-domain local-structure handling, evidence freshness/revocation, conflict/unknown propagation, relation semantics, proof composition, scope invalidation and resource-bounded search.
8. Only after all theory-to-engineering traceability and release gates are satisfied, evaluate production deployment requirements and real external providers.

## 8. Non-claims

- No claim that all 1,947 pages of the main volume were read line-by-line; only the relevant theory/technical sections above were targeted.
- No claim that all LCSE propositions have been mathematically proved.
- No claim that open-world P(S) discovery is complete.
- No claim that the current ecological proof-admission path is production-complete.
- No claim that DEV-0.17 or the NGM branch is Production GA.
- DEV-0.17 source code was inspected read-only; no files in the archive were modified.
- No changes were made to the excluded repositories or the default `main` branch.

## 9. Additional safety correction after checkpoint review

The relation-semantics registry currently reports the first-wave ecological relation kinds as `DECLARED_NOT_FORMALIZED`; the precondition resolver's `READY_FOR_PROOF_CHECK` is only a shape/precondition result, not an approved truth-condition contract. The admission gate now explicitly requires relation-semantic status `FORMALIZED` and therefore intentionally returns `INCONCLUSIVE` for all current ecological relation kinds until their truth conditions, rule profile and publication authority are independently formalized. This is separate from the proof-bundle-v4 blocker above.

The V1 admission prototype's external `LocalProofRecord.dependency_refs` traversal is not compatible with `ProofCertificateV2`, which rejects external dependency refs. It must be replaced by internal DAG proof-reference bindings. V2 certificates and their PostgreSQL persistence already exist (migration 035); the missing piece is the ecological artifact/target-contract/checker protocol that binds every required proof_ref to a checked DAG node/output digest.

The later EAG-PS/P(S)-trust hardening has now passed the current CI matrix; see the updated run evidence below.


## 10. Authenticated application boundary hardening

The authenticated OpenDomain application path previously called the unscoped `pipeline.run()` and did not resolve a trusted `OpenDomainScopeSnapshot`. This meant the application boundary did not enforce the scope-aware execution path. It now requires an injected `OpenDomainScopeResolver` with `resolve` and `verify`, validates tenant/scope/claim/target binding, and calls `pipeline.run_scoped()`. The PostgreSQL composition root additionally requires the resolver to expose schema and integrity checks. The public low-level `run()` no longer accepts a caller-supplied `_relation_gate_status`; scoped relation status is controlled by the internal pipeline path.

This is an interface/security hardening, not a complete resolver implementation. A production host must still supply a durable, tenant-bound resolver whose verification checks snapshot authority, target-contract signature/revocation, rule/evidence snapshot freshness, and scope immutability. The repository does not yet ship a standard PostgreSQL OpenDomainScopeSnapshot registry/resolver. That is an explicit integration item, not something to infer from the injected Protocol.

Latest code HEAD: `4d019c17f8b7e0c64f167575421cdc675f6d39412146101a1583648e777abde5`.

CI run `51150271512` succeeded on current branch HEAD `46c3cd43a41ab4ff8a801e0edbf3e72e1c8f9c47b13328756213db9ccf73a516` (code HEAD remains `4d019c17f8b7e0c64f167575421cdc675f6d39412146101a1583648e777abde5`):
- Python 3.11: **656 passed, 3 optional PostgreSQL tests skipped** because psycopg is absent from the Python matrix.
- Python 3.12: **656 passed, 3 optional PostgreSQL tests skipped**.
- Python 3.13: **656 passed, 3 optional PostgreSQL tests skipped**.
- PostgreSQL 16 tenant RLS/store integration: **45 passed**.

The PostgreSQL 16 job is the actual database integration lane; the three Python-matrix skips must not be counted as passing tests. Previous branch HEAD before this checkpoint reconciliation: `e9e91a067c7b5ea64f6df19b82161db8728f9b8e8473272fe55ea02265b3b803`; this checkpoint reconciliation commit: `75dbc555e5932c9087f9ccc981665e30ff9e43533d5c4315de28f9cf2861fc09`. Default `main` remains `a2d15a62c3ac0b17b76ce37690c436b3ca2bafcc3e6ab28d8504be309cccd4bd` and unchanged.


## 11. Full structural-relation taxonomy recovered from the main source

The main PDF's relation chapter (pp. 657–668, 692–694, 718–726) defines thirteen ecological relation forms and a fourteenth special logical-absolute-domain boundary. It separately defines the single-structure identity core `P(S)`, the relation itself `R`, and the minimal relation-constraint set `R(Sn)`. `R(Sn)` is not part of any participant's `P(S)`; the relation itself cannot be used to circularly define its own constraints.

The source's 13 ecological forms are environment derivation, environment evolution, necessary causal-position generation, set relation, boundary mutual exclusion, binary opposition, corresponding mapping, isomorphism, interaction, symbiosis, family structure, parasitism/constraint, and recursion/self-reference feedback. The fourteenth item, logical absolute domain, is not a same-rank relation: it is a placeholder for an independently-ranked invariant structure that is not yet self-proof-complete and must not participate in same-rank relation computation.

The relation proof process requires relation-level double-negation, dual-dimensional checks, non-substitutability and exclusive-boundary verification. Each relation is bound to logic layer, precision, limit standard/application range, time and rank. Multiple relation forms may coexist for the same structures under different anchored parameters/scopes, so any uniqueness claim must be scope-bound.

The source RuleProtocol atom mapping is now recorded in `01_THEORY_AND_COMPUTATION/STRUCTURAL_RELATION_TAXONOMY_AND_PROOF_OBLIGATIONS.md`: LFRE-CORE-016 through LFRE-CORE-029. The source's schema booleans are protocol fields, not independent proof. Current NGM code recognizes all thirteen ecological kinds in its enum; it builds relation-specific precondition obligations for four (environment derivation, environment evolution, necessary causal-position generation, symbiosis), and has separate shape/precondition gates for boundary exclusion and binary opposition. Seven forms (set, corresponding mapping, isomorphism, interaction, family structure, parasitism/constraint, recursion/self-feedback) remain unresolved. All thirteen relation semantic contracts remain `DECLARED_NOT_FORMALIZED`, so the admission gate intentionally blocks them. Absolute domain remains reserved/non-operational.


## 12. Current proof-certificate persistence and compositional gap

The repository already contains `ProofCertificateV2`, `PostgresProofCertificateStore` typed for both V1 and V2 certificates, and migration `035_proof_certificate_v2_schema.sql` allowing schema versions `lcse-proof-cert/1` and `lcse-proof-cert/2`. Do not create a duplicate V2 store without a demonstrated need. The next work is to verify the existing V2 path under PostgreSQL 16 and fix the ecological proof-reference model.

The V2 certificate intentionally uses internal DAG edges and rejects external dependency refs. The current ecological artifact v1 maps required proof refs to `assumption_refs` only. The correct next version must add typed proof-reference-to-node bindings, ensure relation-obligation nodes consume those nodes through `input_node_refs`, keep opaque proof refs out of unresolved assumptions, and bind the proof-ref set separately in a versioned target contract. See `02_ARCHITECTURE/NGM_PROOF_CLOSURE_BUNDLE_V2_REQUIREMENTS.md`.

The authenticated application now routes through a trusted `OpenDomainScopeResolver`, but the repository still has no concrete PostgreSQL scope-snapshot registry/resolver. A production deployment must provide one and must verify its tenant context, snapshot authority, target-contract signature/revocation, evidence/rule snapshot freshness and immutability.


## 13. DEV-0.17 source-code audit and current NGM comparison

The DEV-0.17 ZIP was extracted read-only and audited at source level after the required theory sections were reviewed. Its test suite reproduced **186 passed / 1 skipped**, and its release verifier reproduced **14/14**. The audit is recorded in `00_PROJECT_CONTROL/DEV017_BASELINE_CODE_AUDIT.md`.

Critical findings:
- DEV-0.17 is a V5 bootstrap/V4.1 compatibility candidate, not a production middleware.
- `solve_reference_ps()` uses a fixed sample problem; the proof-bundle builder compares against that reference certificate. It is not a general runtime P(S) service.
- SIR validates schema/protocol conformance but consumes caller-provided `constraint_verdicts`; it does not independently derive all rule truths.
- RuleProtocol conformance is not equivalent to execution/proof of the complete relation semantics.
- V4.1 transport is read-only and lossless but intentionally leaves source semantics `OPAQUE_UNMAPPED`.
- Governance uses synthetic HMAC trust; execution uses SQLite and fake providers; production KMS/PKI, real external providers and Shadow/Canary evidence are not established.
- The archive itself reports `simulated_ga=false` and `production_ga=false`.
- The archive's “第八次解构” wording refers to one of the eight internal deconstruction iterations within part 1, not an eighth part of the seven-part V1.0 core-deconstruction document.

## 14. EAG-PS finite solver hardening and four-valued checker semantics

The current NGM `eag_ps.py` now has explicit hard resource limits:
- 256 schema fields; 4096 total constants; 10000 candidate nodes;
- 4096 universe objects; 2,000,000 truth-table cells;
- 100,000 search combinations; 100,000 DP states; 2,000,000 DP transitions;
- 10,000,000 coverage operations; 1,000,000 minimum-witness references;
- 32 MB certificate payload; 1024 evidence refs; 512-character refs and 4096-character string values.

Detailed checker outcomes are `PASS`, `FAIL`, `INCONCLUSIVE_EVIDENCE` and `INCONCLUSIVE_RESOURCE_LIMIT`. The solver already distinguishes `INSUFFICIENT_EVIDENCE` and `EVIDENCE_CONFLICT`; the checker now also refuses to turn UNKNOWN/CONFLICT truth-table cells into a negative/nonexistence proof. Boolean compatibility wrappers return true only for PASS; callers needing epistemic distinction must use detailed APIs.

P(S) trust admission now has `verify_ps_trust_admission_detailed` with PASS/FAIL/INCONCLUSIVE outcomes. Missing/expired evidence, changed evidence snapshots requiring revalidation, UNKNOWN/CONFLICT and checker resource exhaustion are INCONCLUSIVE. Invalid signatures/bindings or a refuted frame claim are FAIL. The legacy bool wrapper returns true only for PASS and collapses FAIL/INCONCLUSIVE to false.

## 15. Newly documented P(S)-to-runtime integration gap

`02_ARCHITECTURE/NGM_PS_REDUCTION_INTEGRATION_V1.md` records a critical gap found by direct code inspection: EAG-PS is a standalone finite solver/checker and is not yet invoked by `OpenDomainPipeline`. The current OpenDomain path performs bounded candidate/evidence admission and scope/proof-revalidation scaffolding, but does not yet issue a first-class P_id identity lock. Candidate admission must not be represented as proof of P(S).

The next runtime design must add a deterministic evidence-projection service, freeze the finite predicate language and local scope, run EAG-PS, independently check the certificate, and issue a signed P_id receipt bound to scope/evidence/rules before relation R and R(Sn) proof work. The current scope schema also lacks first-class logic-layer, limiting-standard, application-range, time-window and rank fields. The document lists the required statuses, typed request/result contract, tests and production blockers.

## 16. Documentation synchronization and next priorities

- `PROJECT_STATUS.md` and `ROADMAP.md` now explicitly identify themselves as historical snapshots and point to this checkpoint.
- The DEV-0.17 code audit and P(S)-runtime integration gap are now first-class project documents.
- Relation admission remains fail-closed: all 13 ecological relation semantic contracts are still `DECLARED_NOT_FORMALIZED`; the multi-proof certificate DAG binding gap remains open.
- The authenticated OpenDomain application still requires an injected trusted scope resolver; a concrete PostgreSQL scope-snapshot registry/resolver is not yet shipped.
- No production GA, real external provider readiness, or full open-world P(S) discovery is claimed.

Next priority order:
1. Integrate P(S) evidence projection, EAG-PS detailed checking and signed P_id identity receipts into the OpenDomain runtime.
2. Add the missing typed scope parameters and a concrete tenant-bound PostgreSQL scope registry/resolver.
3. Complete ProofCertificateV2 internal proof-ref-to-node bindings for ecological relation proof closure.
4. Formalize and independently prove the relation-specific truth conditions; do not promote any relation to SATISFIED before that.
5. Complete SIR semantic compilation/verification, RuleProtocol execution and proof obligations.
6. Finish production trust/key management, real provider adapters, isolation, operational failure drills, observability and SLO gates.


## 17. Structural parameter scope hardening — 2026-12-23

Added first-class `logic_layer_ref`, `limiting_standard_ref`, `application_range_ref`, `time_window_ref` and `rank_ref` to `OpenDomainScopeSnapshot`. They are all-or-none; relation-constrained scopes require all five. The canonical scope digest and `LocalScope.parameter_snapshot_digest` bind the values. `ScopeExpansionDelta.parameters_changed` now reports changes to these fields, and proof-impact classification invalidates previous-scope proofs through the changed parameter snapshot.

Verified at commit `3753841f895edd9caaac257317ded9a22f507df94a0e252825f7e16eed412e6038`: 659 passed / 3 skipped on Python 3.11, 3.12 and 3.13; PostgreSQL 16 tenant-RLS/store integration passed. The prior commit `1262c943` failed because a new test referenced the wrong delta property name; this was corrected and the subsequent run passed. No production identity lock is claimed.

Next, implement a typed deterministic evidence-projection contract and a P_id reduction service that consumes only authenticated projection output, invokes EAG-PS and its independent checker, issues a scope/evidence/rule/language-bound signed identity receipt, and persists it under tenant/RLS/immutability controls. Only after that should OpenDomainPipeline require a current P_id receipt for structure-participant/relation admission.
## 18. P_id identity-lock service and scoped-runtime integration — 2026-12-23

Implemented:
- src/lcse_nextgen/ps_identity.py: trusted projection contract, deterministic finite candidate manifest re-generation, EAG-PS orchestration, independent checker, Ed25519 receipt V2, certificate/receipt record, and typed STRUCTURAL_IDENTITY proof record.
- src/lcse_nextgen/postgres_ps_identity_store.py: immutable content-addressed tenant-scoped PostgreSQL P_id record store, readback, append-only event chain and integrity verification.
- migrations 039/040: P_id record/event tables, RLS/FORCE RLS, immutability triggers, monotonic event head and least-privilege runtime grants.
- OpenDomainScopeSnapshot.identity_lock_required and identity_target_refs, bound into scope and local parameter digests; participant list changes invalidate prior-scope proofs.
- OpenDomainPipeline.run_scoped() now requires a configured reducer and a verified STRUCTURAL_IDENTITY proof for every declared target before candidate generation; receipt target, identity contract, scope, certificate digest and checker version are cross-checked.
- PostgreSQL runtime/application factories accept the reducer only with the PostgreSQL P_id record store; health/integrity checks include it.
- Multi-participant P_id and fail-closed scoped-runtime tests added.

Verification at code commit 47e60660392d6bf24afb003e69178760dce5fd0628f78f1c73f6c78c77b83cda: 667 passed / 3 skipped on Python 3.11, 3.12 and 3.13; PostgreSQL 16 tenant/RLS/store integration 47 passed.

Still NOT ESTABLISHED: production PSReductionProjector; authoritative closure-certificate and participant identity-contract resolution; production KMS/HSM integration; end-to-end proof-closure bundle v4; formalized ecological relation truth conditions; provider/DR/performance/security production gates. The service is not a Production GA claim.## 19. Evidence-backed P_id projector, signed participant contracts and PostgreSQL composition — 2026-12-23

Implemented:
- PSIdentityTargetContractV1 with Ed25519 signing/verification, content-addressed contract references and a 30-day maximum validity window.
- EvidenceBackedPSReductionSourceResolver: per-participant contract resolution, exact scope/semantic claim filtering, EvidenceGraph verification, revocation-aware evidence assessment, strict payload-to-claim binding and four-valued row construction.
- SnapshotPSReductionProjector: deterministic candidate generation and truth-table projection, independent manifest regeneration, separate candidate-language/generator identities, and bounded-language propagation.
- Evidence conflict maps to INCONCLUSIVE with EVIDENCE_CONFLICT; missing evidence maps to INCONCLUSIVE with INSUFFICIENT_EVIDENCE; incomplete candidate language can only yield BOUNDED_ONLY.
- PostgresPSIdentityTargetContractStore with content-addressed immutable records, tenant RLS/FORCE RLS, append-only event hash chain and readback verification; migrations 041/042.
- PostgreSQL runtime requires both P_id result and participant-contract stores; application schema and tenant integrity checks include both.
- Ecological relation scope validation requires identity locks for every declared participant; the scoped pipeline performs these locks before candidate generation.

Latest code checkpoint before documentation-only updates: 56006f410569a61a12fb03e79c8d7b1118168821c26547d9b28c75796f7dbe2e. CI run 51165175292 passed: Python 3.11/3.12/3.13 each 674 passed, 3 skipped; PostgreSQL 16 tenant/RLS/store integration 50 passed.

Still NOT ESTABLISHED: production KMS/HSM key custody and rotation; independent authority/qualification of target-contract issuers; authoritative closure-certificate verification; external evidence source/provider qualification; end-to-end relation proof-closure v4; formalized ecological relation truth conditions; DR/performance/security/operational release signoff. No Production GA claim.

## 20. 中断恢复后的工程状态校准（2026-12-23 22:28 UTC）

### 仓库边界与恢复基线

- 本轮只在授权仓库 `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence` 的研究分支 `research/ngm-proof-closure-admission-gate-2026-12-23` 继续工作；没有读取、引用或操作用户明确排除的另外两个仓库。
- 本轮工程改动均提交在该研究分支；未把研究分支状态等同于主分支，也未宣称 Production GA。
- 继续沿用理论层级不变量：逻辑迫使性结构存在论是总体系；逻辑结构运算体系是结构计算应用体系；逻辑迫使性结构还原体系是统一底层元逻辑规则基础；中间件只是结构运算现实落地的首个过渡应用，不是理论本体。
- 本轮没有重新读取 DEV-0.17 ZIP 中全部源代码；当前工程工作以研究分支 NGM 内核和已恢复的理论/工程文档为依据，不把 ZIP 旧工程代码当作新一代中间件的实现基准。

### 最新验证基线

- 最新完整 workflow：run `51186196537`，HEAD SHA `bfc3965a443e89d8a3c6a39c14c134f17558071c7b1260ad5c56f9762757085f`。
- Python 3.11、3.12、3.13：每个矩阵 **687 passed / 3 skipped**。
- PostgreSQL 16 tenant RLS/store integration：**50 passed**。
- 以上是 NGM Research Kernel 的自动化验证结果，不代表真实生产 Provider、生产 KMS/HSM/PKI、跨区域灾备、真实副作用执行、Shadow/Canary 或 Production GA 已验收。

### 本轮恢复并确认的工程增量

1. **P(S) 身份与证据来源**
   - 分离 candidate language identity 与 candidate generator implementation identity；P(S) projection、generation manifest、receipt 和 proof source 绑定使用独立 generator ref/version。
   - 证据投影要求 claim 被 scope 明确引用，并将 record 的 scope_id、tenant、claim_id、semantics_version、payload 与 EvidenceDomainEntry 的 evidence ref、payload digest、source family、status 对齐。
   - P_id source resolver 校验签名身份契约存储的内容寻址键，并从已验证 EvidenceGraph 构造投影；缺失、冲突或未验证信息保持 UNKNOWN/INCONCLUSIVE。
2. **开放域 scope 与恢复机制**
   - 研究分支已推进到三轴 scope（object/semantic/evidence）快照、scope 扩展、局域 proof-impact 和持久化适配器。
   - 修复 scoped saga 在“证据追加已提交、scope journal 尚未推进”窗口中断后，重放时把新证据误判为输入快照篡改的问题：只允许 journal 明确登记的本次追加证据，并要求原有 baseline entries 不变；无关新增或 baseline 变更仍拒绝。
   - 修复 scoped recovery 恢复已持久化 local ontology assessment 的变量绑定。
   - 恢复路径必须继续维持 immutable snapshot、journal state、CAS、tenant、lease/fencing 和 readback 约束；不能把 live store 当前快照直接当成初始输入快照。
3. **临时局域本体与开放域**
   - 已有临时局域本体的 contract/assessment 研究实现，允许在明确 scope 内表达局域对象、语义边界、证据和规则版本。
   - 临时局域本体的 INDETERMINATE/UNKNOWN 不是全局不存在；不允许将局域未知升级成开放域全局否定，也不允许未经身份锁定的候选进入副作用执行。
4. **生态关系 proof closure**
   - 新增 `02_ARCHITECTURE/NGM_PROOF_CLOSURE_BUNDLE_V3_DESIGN.md`，把 v2 中“required proof refs 仅作为 assumption_refs 字符串”的缺陷和 V2 证书拒绝外部 dependency_refs 的结构冲突明确化。
   - 引入 ecological artifact schema v3 的 typed proof-reference bindings：relation-specific proof refs 与 participant P_id prerequisites 分开；每个引用绑定一个唯一 relation DAG node；obligation node 必须通过真实 `input_node_refs` 消费相应 proof-reference nodes。
   - `ProofTargetContract.required_proof_refs` 已成为独立签名字段，与 `required_assumption_refs` 分离；空集合时省略该字段以保持历史合同内容地址稳定。
   - artifact v3 将 relation basis digest 与 exact `scope_snapshot_digest` 分开；root、obligation 和 proof-reference nodes 都绑定 exact scope snapshot、evidence snapshot 与 rule snapshot。
   - PostgreSQL migration 043/044 对 artifact-v3 proof-reference payload 与 exact scope digest 增加 CHECK constraints；artifact store 启动时验证 RLS 与指定约束存在且包含所需 SQL 片段。
   - admission gate 现在拒绝 v2 artifact 和非空外部 root dependency refs；本地依赖 proof、participant P_id receipt/contract 分别校验，P_id receipt 的结构参数、证据域和规则快照均需匹配 scope；并新增独立签名 P_id contract/receipt 测试。
   - replay worker 对 artifact v3 的 proof-reference source bindings 当前返回 INCONCLUSIVE，因为 replay bundle v3 尚未携带完整的 signed source contracts/receipts/local dependency source material；不得仅凭 artifact 中的 typed metadata 就当作来源已认证。

### 明确的未完成项与下一步

1. 完成 proof replay input bundle v4：携带 P_id signed identity contract/receipt/certificate、local dependency proof/certificate、当前 scope replay receipt、immutable evidence/rule/scope snapshots 和 pinned trust profile；isolated checker 必须在本地独立验证来源签名并重放所有依赖与 relation-root DAG。
2. 完成 proof-reference source verifier：对每个 binding 做 exact tenant/scope/contract/certificate/receipt/rule/evidence digest cross-binding；缺失、过期、撤销、冲突、部分 closure、循环、超预算均 INCONCLUSIVE/FAIL。
3. 对十三类生态关系逐一建立正式语义契约（必要/充分条件、范畴边界、时态/非时态、rank、precision、falsifier、四值冲突/未知处理、scope 限制和经批准的规则表达）；当前 PRECONDITIONS_READY 不是 FORMALIZED。
4. 完成 proof closure gate 的正向与攻击性测试：遗漏/替换/重复 proof ref、未消费 DAG 节点、不可达节点、跨租户、旧 scope、伪造 receipt、撤销、回读不一致、worker lease/fencing、crash/replay。
5. 持续补齐生产要求：生产 KMS/HSM/PKI、所有持久化表 RLS、outbox/transactional boundaries、真实 Provider、执行后独立 readback、Saga/补偿、灾备/性能/混沌/安全测试。
6. 在完成理论原文剩余未审阅部分前，不得声称对 1947 页主 PDF 已逐字逐页完整读完；不得把理论文本中的强主张直接标记为已证明或经验验证。对外工程能力声明继续限定在已形式化、已测试的有限 scope。

### 本 checkpoint 的关键状态判定

当前进度是 **NGM Research Kernel / typed ecological proof-reference artifact v3 structural foundation**。它不是完整 proof closure、不是完整开放域本体发现系统，也不是生产级中间件 GA。下一项最高优先级为 proof replay bundle v4 与独立 proof-reference source verification；不得先把 relation semantic status 改为 FORMALIZED 来绕过验证缺口。


## 21. Proof replay bundle v4 implementation and CI recovery (2026-12-23 22:58 UTC)

### Branch reconciliation

- Continued only on `research/ngm-proof-closure-admission-gate-2026-12-23`; the two explicitly excluded repositories were not accessed.
- Reconciled the branch HEAD against section 20's earlier checkpoint. The implementation sequence after baseline `bfc3965a443e89d8a3c6a39c14c134f17558071c7b1260ad5c56f9762757085f` added 26 commits by code baseline `e20b5bb75e0dab39928dd9274388f8addbac4838530b615e4fa0600047571356`. The current-state authority is the branch ref and commit history, not older status snapshots.
- The earlier branch CI failures were investigated from their actual job logs. The P(S) source-family field mismatch belonged to an earlier run; the current source/test fixture uses `EvidenceRecord.source_family`. The remaining current failure was a manually constructed trust-profile test fixture that did not initialize the new typed proof-reference policy fields and omitted newly required bundle/artifact identity fields. Those test fixtures were corrected.
- A further trust-boundary defect was found: malformed untyped proof-reference binding objects could raise AttributeError while the worker built lookup maps. The trust-profile verifier now validates relation identity, binding/attestation shape, binding validators, duplicate proof refs and duplicate certificate-node refs before indexing. Malformed data returns FAIL/CLOSED rather than escaping as an exception.

### Implemented v4 source-attestation path

- Added `src/lcse_nextgen/ecological_proof_reference_attestations.py` with typed `EcologicalProofReferenceAttestation` records for `P_ID_RECEIPT` and `LOCAL_PROOF_CERTIFICATE` sources.
- Upgraded `ProofReplayInputBundle` to strict schema `lcse-proof-replay-input/4`; it carries the artifact-v3 proof-reference source attestations, canonical digest, strict typed hydration and exact payload field set.
- Bundle validation enforces exact coverage between artifact-v3 proof-reference bindings and source attestations; binds P_id participant identity scope and local source replay task membership; checks evidence/claim references for source certificates; and keeps the source rule artifacts within the frozen rule snapshot.
- The replay worker verifies P_id identity contract/receipt signatures against pinned trust-profile authorities and checks tenant, participant, identity scope, candidate language, certificate digest, evidence/rule snapshots and checker identity. For local source proofs it checks source contract, certificate/proof, scope, task and signed PASS receipt against the pinned proof-revalidation verifier.
- Added fail-closed handling for malformed proof-reference bundle values and test coverage for exact typed fixture setup and malformed-binding rejection.
- Added `02_ARCHITECTURE/NGM_PROOF_CLOSURE_BUNDLE_V4_IMPLEMENTATION.md` as the current implementation contract and blocker register.

### Verified state

- Code baseline: `e20b5bb75e0dab39928dd9274388f8addbac4838530b615e4fa0600047571356`.
- GitHub Actions workflow `51191942586`: Python 3.11/3.12/3.13 each **687 passed / 3 skipped**; PostgreSQL 16 tenant-RLS/store integration **50 passed**.
- This is NGM Research Kernel evidence only; it is not production deployment validation, proof of open-domain completeness, or Production GA.

### Remaining hard blockers (must not be hidden)

1. Transitive local-proof closure remains unsupported: the checker returns INCONCLUSIVE when a local source proof has non-empty external dependency refs or a target contract has required proof refs. A bounded, canonical, cycle-free transitive source graph and independent replay are still required.
2. The P_id source-attestation path currently verifies signature, expiry and scope but does not yet enforce an independent P_id revocation source/policy.
3. The thirteen ecological relation kinds remain unformalized; PRECONDITIONS_READY/shape checks are not semantic proofs.
4. The admission gate is not yet a complete two-phase OpenDomainPipeline transaction with a durable idempotent journal/outbox and final authoritative readback.
5. The process-isolated checker is not yet a hardened OS sandbox with syscall/network restrictions and CPU/memory/time quotas.
6. Production PKI/KMS/HSM, trust-root lifecycle, provider authenticity, cross-service consistency, disaster recovery, load/chaos/security testing and SLO/operations remain outstanding.

### Next action

Design and implement the bounded transitive source-proof closure graph first, including exact proof-ref coverage, scope lineage, node/depth/byte budgets, duplicate/cycle detection and replay-time source trust. In parallel, add the independent P_id revocation contract. Keep every unsupported or untrusted case INCONCLUSIVE/FAIL and do not admit relation SATISFIED.


## 22. Proof replay bundle v5 — independent P_id revocation status (2026-12-23 23:07 UTC)

### Implemented changes

- Added `src/lcse_nextgen/ps_identity_revocation.py`:
  - immutable tenant-scoped `PSIdentityRevocationSnapshotV1`;
  - canonical content digest and sorted unique revoked receipt refs;
  - Ed25519 signer/verifier;
  - issued-at/expiry validation, maximum snapshot age/TTL and minimum sequence floor.
- Extended `EcologicalProofReferenceAttestation`: a `P_ID_RECEIPT` source now requires a typed signed revocation snapshot bound to the same tenant; local-proof source attestations reject an unrelated identity revocation snapshot.
- Extended the independent worker trust profile with a separate `ps_identity_revocation_authorities` trust domain. Its Ed25519 public key is distinct from P_id identity-contract and receipt authorities.
- The worker checks the revocation snapshot signature, issuer/verifier identity, tenant, sequence floor, freshness and expiry, then rejects a receipt explicitly listed as revoked. Missing authority remains INCONCLUSIVE; invalid or revoked status fails closed.
- Bumped strict replay envelope to `lcse-proof-replay-input/5` and isolated checker protocol to `LCSE-PROOF-CHECKER/4`; older v4 payloads are not silently reinterpreted.
- Added `tests/nextgen/test_ps_identity_revocation.py` for signed snapshot, tenant isolation, expiry/staleness, minimum sequence, malformed receipt refs, trust-root pinning and active/revoked/untrusted worker outcomes.
- Added `02_ARCHITECTURE/NGM_PROOF_CLOSURE_BUNDLE_V5_REVOCATION.md` and marked the v4 document as historical/superseded.

### Verified CI

- Code baseline: `5ea53ef20f375b44524f12fe8259e11622dba73c1dcac20fb82d398e7c8f82ef`.
- Workflow `51193556130`: Python 3.11/3.12/3.13 each **692 passed / 3 skipped**; PostgreSQL 16 tenant-RLS/store integration **50 passed**.

### Revocation limitations

- The current snapshot has a five-minute reference max-age and ten-minute max-TTL; worker trust configuration can tighten these.
- The configured minimum sequence is a locally pinned floor, not a globally monotonic transparency checkpoint. A newer snapshot could be published during the accepted freshness window. Production needs an independently operated transparency/checkpoint distribution service, sequence persistence and rollback monitoring.
- The caller must attach the signed snapshot to each P_id source attestation. A production snapshot provider/cache/availability path is not implemented yet.

### Remaining hard blockers

1. Transitive local-proof closure is still unsupported; external dependency refs or nested required proof refs produce INCONCLUSIVE.
2. Revocation snapshot distribution and anti-rollback checkpoint operations are not production-complete.
3. The thirteen ecological relation kinds remain unformalized; no SATISFIED outcome follows from shape or signature checks alone.
4. Two-phase OpenDomainPipeline admission, durable idempotent journal/outbox and final authoritative readback remain incomplete.
5. The process-isolated checker is not yet a hardened OS sandbox with enforced syscall/network/CPU/memory/time boundaries.
6. Production PKI/KMS/HSM, real provider authenticity, cross-service consistency, backup/restore, chaos/load/security testing and SLO/operations remain outstanding.

Next priority: design the bounded transitive proof-source closure graph and independently replay its complete DAG; keep all unsupported cases INCONCLUSIVE and do not promote ecological relation status.


## 23. Proof replay bundle v6 — bounded transitive source-proof closure (2026-12-23 23:23 UTC)

### Implemented

- Added parent_proof_ref to typed EcologicalProofReferenceAttestation; empty denotes a direct relation-artifact source, non-empty denotes a nested source bound to a local parent proof.
- Bumped strict replay schema to lcse-proof-replay-input/6 and isolated checker protocol to LCSE-PROOF-CHECKER/5.
- Added shared validate_nested_proof_source_edge:
  - validates the parent ProofCertificateV2 DAG;
  - binds the exact child proof ref, source kind, participant, source scope digest, source certificate digest, contract ref and receipt ref;
  - verifies rule ref/version/digest, expected effect and output digest;
  - requires a non-root child node actually consumed by a downstream node.
- Added validate_proof_source_closure_graph:
  - exact direct artifact coverage;
  - canonical ordering and unique (parent, proof) edges;
  - same proof ref must carry identical canonical source payload across parents;
  - local proof dependency refs = signed target-contract required refs = nested child attestation refs;
  - P_id source leaves cannot have children;
  - parent refs must resolve to local proof sources;
  - cycles, missing dependencies, orphan attestations, duplicate edges, over-depth and over-budget graphs fail closed.
- Limits: 512 source attestations and depth 32.
- Bundle validation and independent worker both use the same nested edge validator.
- Worker recursively traverses the full source graph, applies pinned source-kind rules at every edge, verifies P_id sources (including v5 revocation) and local source replay receipts, and rejects any unvisited/orphan source. Missing trust remains INCONCLUSIVE; malformed/mismatched/revoked/cyclic sources FAIL.
- FiniteRuleCompositionalCertificateChecker.check_with_bundle now binds rule artifacts for the relation certificate and every carried source certificate.
- Added tests for typed node consumption, source substitution, disconnected parent cert, self-parent refs, exact nested leaf coverage, missing/orphan sources, cycle detection and recursive worker traversal.

### Verified CI

- Code baseline: 250c841d0ae8ad22a99708489c61c985614ccad78bcac7b725067d89bba62865.
- Workflow 51196205520: Python 3.11/3.12/3.13 each 699 passed / 3 skipped; PostgreSQL 16 tenant-RLS/store integration 50 passed.
- New graph tests and worker recursion passed in all three Python versions.

### Honest implementation boundary

- This is a structural closure validator and recursive trust-verification path, not yet a complete multi-hop cryptographic integration test. Current worker traversal test uses test doubles for source signature verifiers; P_id signature/revocation and local replay receipt verifiers are covered separately. A single end-to-end multi-hop fixture using real Ed25519 identity/revocation keys, real signed local target contracts, real source replay receipts and the subprocess worker remains required.
- The proof graph is complete only relative to declared dependency refs and typed source bindings. It does not prove that the dependency language itself is complete for every open-world domain.
- The revocation snapshot's configured sequence floor and freshness window are not a production transparency/checkpoint distribution system.

### Remaining release blockers

1. Full multi-hop cryptographic end-to-end integration using real authority keys and signed receipts.
2. Production revocation snapshot provider, transparency/checkpoint distribution, sequence persistence and rollback monitoring.
3. Formal semantics and independent falsifiers for each ecological relation kind; no shape or signature check alone may produce SATISFIED.
4. Durable two-phase OpenDomainPipeline admission, journal/outbox, recoverable linearization and authoritative post-commit readback.
5. Hardened OS sandboxing and resource/network/syscall isolation for the checker.
6. Production PKI/KMS/HSM, key lifecycle, real provider authenticity, cross-service consistency, backup/restore, chaos/load/security testing and SLO/operations.

Next action: build a real multi-hop cryptographic integration fixture, then close the two-phase admission/readback gap. Maintain UNKNOWN/INCONCLUSIVE for any unsupported relation or source; do not claim Production GA or global open-domain completeness.


## 24. P_id worker contract mismatch correction and branch CI reconciliation (2026-12-23)

### Branch and source-of-truth reconciliation

- Continued only on `research/ngm-proof-closure-admission-gate-2026-12-23`; excluded repositories were not accessed.
- Confirmed this branch is 12 commits ahead of the last fully green code baseline `250c841d0ae8ad22a99708489c61c985614ccad78bcac7b725067d89bba62865` before the new correction commits. The later ecological admission gate/integration branch names resolve to the same ancestor/commit line for this code state; they are not separate later implementations. The old project checkpoint, README and status files contain historical timestamps/counts and must not override branch HEAD, actual diffs and CI.
- Latest pre-fix code commit `1a4f45f4c71b7160e9b5d87028f0e1c1229f7a9a58d1e1fd797cf3179888bde1` had 699 passed / 1 failed / 3 skipped on each Python version; PostgreSQL 16 integration passed 50 tests. Workflow `51317106995`.
- Inspected the actual failing logs for Python 3.11/3.12/3.13. All failures were the same contract mismatch in `proof_checker_worker.py`: it attempted to read `checker_version`, `candidate_language_digest` and `candidate_language_complete` from `EcologicalProofReferenceBinding`. Those fields are not members of that generic source-edge binding; they belong to the separately typed `EcologicalParticipantIdentityProofBinding`, which is embedded in the relation artifact and binds the participant's P_id receipt.

### Correction implemented

- Worker now resolves exactly one ecological relation artifact for the attestation's relation and exactly one participant identity binding for the source participant.
- It validates and cross-binds proof ref, receipt ref, identity-contract ref, participant identity scope digest, certificate digest, checker version, candidate-language digest and language-completeness flag across:
  - generic proof-reference edge;
  - participant identity binding in the signed/content-addressed ecological artifact;
  - signed P_id identity contract;
  - Ed25519 P_id receipt.
- The receipt verifier's expected checker/language fields now come from the typed participant identity binding, not the unrelated generic proof-reference binding. Missing/duplicate artifact or participant bindings, malformed binding or any mismatch fails closed.
- Added positive and adversarial negative test cases for checker-version and candidate-language digest substitution.
- Commits:
  - worker fix: `4cac9b626970e8261b027d3734b83246180532502874c71cd0ce194c7e440386`;
  - regression/adversarial tests: `40eb3ea338aed24d0144d86e28207389471fba0088b429fcaa65f71d21e99c3b`;
  - CI branch filter update: `7b1babbdd1b78c229eb23bc1e9dba91cac5d1c8d0d90a65966549527486279d3`.
- The workflow's push branch filter previously only named `research/m0-source-integration`, so this active isolated research branch could not get push-triggered CI. Added the active branch to the filter. The connector has not yet returned a workflow run for the new commit; therefore the fix is committed but NOT YET CI-VERIFIED. Do not report the branch as green until a fresh run passes.

### Next verification and engineering gates

1. Obtain a fresh workflow run for commit `7b1babbdd1b78c229eb23bc1e9dba91cac5d1c8d0d90a65966549527486279d3`; if no run is created, investigate repository Actions/branch trigger state before further feature work.
2. Run the focused P_id worker test and full Python 3.11/3.12/3.13 plus PostgreSQL 16 matrix.
3. Add/retain tests for missing and duplicate relation/participant identity bindings, cross-relation substitution, tenant/scope substitution and revocation.
4. Then build the single end-to-end multi-hop fixture with real Ed25519 P_id contract/receipt/revocation keys, signed local target contracts, source replay receipts and subprocess worker. Current v6 transitive traversal tests still use trust-verifier test doubles at the full-graph boundary.
5. Complete durable two-phase OpenDomainPipeline admission, idempotent journal/outbox, recoverable linearization and authoritative post-commit readback.
6. Keep all thirteen ecological relation kinds unformalized until each has an approved semantic contract, falsifier and evidence policy. Keep unsupported/unknown/conflicting cases INCONCLUSIVE; do not promote SATISFIED.

### Current truthful status

The P_id worker defect has a targeted code/test correction committed, but its new commits await CI confirmation. The last verified green baseline remains `250c841...`; the intervening pre-fix head was red. The v6 proof-source closure is still a bounded structural/trust graph, not the real multi-hop end-to-end cryptographic acceptance fixture. The middleware remains NGM Research Kernel / Engineering Candidate, not Production GA or globally complete open-domain computation.


### CI trigger clarification

A further workflow inspection corrected the trigger diagnosis above: the failing workflow is `.github/workflows/ci.yml` (name: NGM research-kernel CI), whose existing push trigger already includes `main` and `research/**`, plus `workflow_dispatch`. Therefore the active proof-closure branch was already in its push scope. The separate `nextgen-tests.yml` workflow is not the workflow that produced run 51317106995; its temporary branch-filter edit was redundant and has been reverted in commit `d84332365753d94771bfada23e14244df9cf3a986b71d4fc1df3b1f8331eaf57`. No CI-trigger configuration change is now claimed. The GitHub connector still has not surfaced a run/status for the post-fix commits; inspect repository Actions state or wait for a run before claiming verification.


## 25. OpenDomain P_id and ecological admission integration audit (2026-12-23)

Read the actual runtime code after the worker correction, rather than relying only on README/status claims.

### Confirmed integration already present

- `OpenDomainPipeline.run_scoped()` checks the frozen three-axis scope and evidence snapshot before any P_id work.
- When `identity_lock_required=true`, it requires an injected identity reducer, reduces every declared `identity_target_ref` (or the single target fallback), requires `LOCKED_WITHIN_SCOPE`, verifies the returned `STRUCTURAL_IDENTITY` LocalProofRecord and receipt bindings, and appends those P_id proofs to the proof set before candidate generation.
- The run journal binds the request, tenant, input scope digest and proof set; local-scope persistence/readback and proof-impact planning are present.
- The ecological artifact builder can create typed participant identity bindings and typed proof-reference bindings; artifact validation checks exact P_id participant/proof-reference coverage and binds the root certificate assignments to participant identity-binding digest.
- `EcologicalRelationAdmissionGate` independently checks tenant-scoped stores, signed target contract, artifact/certificate binding, participant identity contracts/records/receipts, P_id scope and trust bindings, relation semantic availability, root proof, dependency proof closure, replay tasks, signed PASS receipts, committed new scope and proof/certificate readback.

### Important integration boundary (still open)

- `OpenDomainPipeline.__init__` currently accepts `identity_reducer`, but does not accept or invoke `EcologicalRelationAdmissionGate`, a relation artifact builder/store, or the independent proof replay worker/coordinator.
- For an ecological relation constraint, `run_scoped()` deliberately sets `INCONCLUSIVE_PROOF_REPLAY_REQUIRED` and relation value UNKNOWN. `_run_internal()` suppresses candidate generation unless the relation gate is NOT_REQUIRED or SATISFIED. Thus it fails closed and does not publish relation candidates, but it also does not yet orchestrate the artifact → proof bundle → independent worker → replay receipt → admission gate → final candidate publication chain.
- The separate admission gate requires an already completed replay result and durable scope/proof readback; it cannot safely be called before that replay result exists. A correct integration therefore needs a durable multi-phase coordinator and explicit linearization point, not a direct one-line call or a boolean bypass.
- The current run journal already has PREPARED/GENERATED/evidence append/admission/scope phases for candidate runs, but ecological relation proof replay and gate decision are not yet represented as their own complete durable phases. The candidate path must remain blocked until that protocol is implemented.
- The gate currently requires the relation semantic availability to be FORMALIZED. The thirteen ecological relation kinds remain DECLARED_NOT_FORMALIZED, so even a valid P_id and proof-source closure cannot legitimately produce SATISFIED yet.
- The gate's current implementation also expects a bounded set of local dependency proofs and a particular root/internal-DAG shape; integration must preserve the exact v6 typed dependency graph and independently replay every source rather than replacing the worker's proof with a store lookup.

### Consequence for next implementation slice

After the P_id worker fix obtains a fresh green CI:
1. Build a durable ecological-relation admission coordinator state machine, separate from ordinary candidate admission.
2. Freeze candidate, evidence, rule, object/semantic/evidence scope and participant P_id snapshots under one immutable run identity.
3. Build the relation artifact and v6 closure bundle from those frozen inputs; reject missing or duplicate participant proofs.
4. Run the independent subprocess checker and persist signed checker/revalidation receipts with exact bundle/artifact/certificate digests.
5. Revalidate all required proofs dependency-first under the new scope; persist task/lease/fencing and recovery state.
6. Invoke the admission gate only after all replay tasks PASS and all stores/readbacks match.
7. Publish the relation candidate only after the admission decision and a final authoritative readback; any scope/evidence/rule/identity/revocation drift aborts or restarts the phase.
8. Keep ecological candidates non-admissible while semantics remain unformalized; in parallel, formalize each relation kind with explicit scope, time/rank/precision, necessary/sufficient conditions, falsifiers and four-valued evidence policy.

No relation was promoted to SATISFIED and no Production GA claim was made during this audit.


## 26. OpenDomain P_id recovery, ecological admission preflight, frozen-snapshot revalidation and environment-derivation contract (2026-12-23)

### Latest verified code and CI

- Latest fully verified code commit: `4b891fdc758e939c7523b5eabcccdf9cfd7e6769ccc76019bec2c74229427f57`.
- NGM research-kernel CI run `51331015280` (run 2458): Python 3.11, 3.12 and 3.13 each **708 passed / 3 skipped**; PostgreSQL 16 tenant-RLS/store integration **50 passed**. All four jobs succeeded.
- The P_id worker mismatch from pre-fix run `51317106995` is corrected and covered by the new positive/adversarial tests. Do not continue to cite the pre-fix red run as current status.
- The environment-derivation semantic-contract document was added in commit `35b2d996ec677ba704c21d9b265823fd3c68e2224690a48eea366fb68f62e94c`; it is a documentation-only descendant of the verified code. Its CI run `51331256442` (run 2459) also passed: Python 3.11/3.12/3.13 each 708 passed / 3 skipped; PostgreSQL 16 50 passed. Subsequent README and PROJECT_STATUS reconciliation commits are documentation-only; the code verification claim above remains tied to exact code SHA/run 2458.

### P_id and OpenDomain recovery corrections

- `OpenDomainPipeline.run_scoped` now obtains the existing durable run record before P_id reduction. If the run is still `PREPARED`, it reuses the journal's original `created_at` as the deterministic P_id issuance time. If the run has advanced beyond `PREPARED`, it reconstructs the exact typed P_id `LocalProofRecord` values from the journal rather than silently issuing new receipts.
- The `PREPARED → GENERATED` journal transition persists the P_id proof records and the original global evidence-snapshot digest. Recovery verifies journal proof uniqueness, exact target coverage, identity-scope binding, and—when the production identity record store is configured—the signed receipt, certificate, checker, evidence snapshot, rule snapshot, tenant and parameter bindings.
- P_id identity proofs are not ordinary local-scope proofs. They are kept in the P_id identity record store and durable run journal, not inserted into `LocalScopeStore` under an unrelated scope digest. They are also excluded from the generic local proof-revalidation task plan; the P_id service and ecological gate own their distinct identity/receipt verification path.
- Evidence replay recovery now recognizes `EVIDENCE_PREPARED`, `EVIDENCE_APPENDED` and `ADMISSION_COMPLETE` as valid journal states for verifying the run's own append-only evidence delta. Unrelated evidence drift still fails closed.
- Ecological relation decisions are persisted and checked during recovery. Before a candidate-admission continuation from `GENERATED`, `EVIDENCE_PREPARED` or `EVIDENCE_APPENDED`, the coordinator re-evaluates the ecological gate and the recomputed decision must exactly match the journaled decision. A changed/expired/revoked replay receipt or changed trust/semantic result cannot silently reuse an old `SATISFIED` decision.

### Ecological admission coordinator and trust preflight

- The new `EcologicalRelationAdmissionCoordinator` is wired into the `OpenDomainPipeline` composition path and the PostgreSQL runtime factory. It binds the target contract, immutable relation artifact, participant P_id bindings, root/local proof closure, durable revalidation plan, independent worker receipts and final admission gate.
- The admission gate now exposes a preflight path. It verifies tenant/store integrity, signed target contract, artifact/certificate binding, participant P_id contracts/receipts, semantic availability and proof-closure inputs before the coordinator allocates proof-replay work. If preflight fails, the worker is not invoked.
- The coordinator receives the run's frozen global evidence-snapshot digest and frozen rule-snapshot digest. The gate validates the artifact against those frozen digests while independently checking current store integrity. This permits replay-receipt revalidation after the run has appended its own evidence without incorrectly comparing the artifact to a later global snapshot.
- On recovery, the coordinator reuses the stable plan creation time from the run journal. Existing PASS tasks are not blindly trusted: the gate re-verifies the signed replay receipts at the current decision time. A changed decision fails closed against the journaled decision.
- The ecological gate remains non-admitting for relation kinds whose semantic availability is `DECLARED_NOT_FORMALIZED`. The coordinator and preflight are infrastructure for a future formalized relation; they do not make any relation true.

### Theory recovery and formalization boundary

- Targeted source-material review was extended to the environment-derivation discussion (printed pages 658–660), general relation-constraint minimality/non-substitution/non-circularity and scope conditions (printed pages 688–692), and RuleProtocol relation-rule examples (printed pages 1831–1835). These are targeted passages, not a claim that the entire 1,947-page source has been reread line by line.
- The environment-derivation relation requires: source core preservation; source non-alienation; independent target identity; anchored environment parameters; and the necessary denial condition `¬B ⇒ CA(A)` under the same declared scope. Each relation-constraint element must be necessary and non-substitutable, and the relation must not be used circularly to establish participant identity.
- The current resolver's common obligation kinds are `PARTICIPANT_P_ID_VALID`, `PARTICIPANT_IDENTITY_INDEPENDENCE`, `R_SN_DERIVED_FROM_PARTICIPANT_P_ID` and `SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING`. The environment-derivation obligations are `ENVIRONMENT_PARAMETER_ANCHORED`, `SOURCE_CORE_PRESERVED`, `SOURCE_NON_ALIENATION`, `TARGETS_INDEPENDENT` and `TARGET_DENIAL_COLLAPSES_SOURCE_CORE`. The resolver checks typed input presence and shape only; it is not a semantic proof checker.
- RuleProtocol's Boolean-shaped example fields are declarations/assertions, not independently replayable proofs. The semantic checker must verify typed proof witnesses and certificate-DAG derivations; it must not accept `true` flags as proof.
- New design contract: `02_ARCHITECTURE/NGM_ENVIRONMENT_DERIVATION_SEMANTIC_CONTRACT_V1.md`. It is explicitly a design contract and does not change `ENVIRONMENT_DERIVATION` availability from `DECLARED_NOT_FORMALIZED`.
- The source text's ecological-relation count is inconsistent in places (a reference to fourteen while the operational list/code contains thirteen named relation kinds plus the reserved `LOGICAL_ABSOLUTE_DOMAIN`). Keep the reserved kind non-operational and do not invent an extra relation to reconcile the count.

### Current truthful milestone and next engineering order

- M0 source/baseline integration remains maintained. M1–M4 have a substantial NGM Research Kernel but remain PARTIAL; M2 open-domain semantics and proof integration remain the key technical gate. M5 production adapters/trust integration remain PARTIAL. M6 Production GA remains NOT_STARTED.
- Next priority is to implement the typed semantic witness schema and independent semantic checker for `ENVIRONMENT_DERIVATION`, including all common and relation-specific obligations, per-target transition necessity, per-constraint minimality/non-substitution witnesses, falsifiers, and TRUE/FALSE/UNKNOWN/CONFLICT handling. Do not mark the relation FORMALIZED until the rule pack, checker, proof replay, domain adapter and adversarial tests all pass.
- After the first relation is formally verified, extend the same proof kernel to the other relation kinds one by one; do not bulk-promote the registry.
- Remaining production gates include real KMS/HSM/PKI key custody/rotation/revocation, hardened subprocess/container sandbox and egress controls, real provider adapters and independent side-effect readback, durable outbox/cross-store recovery, WORM audit, observability/SLO, security review, load/chaos/failover and disaster-recovery acceptance.


### Documentation reconciliation after section 26

- Updated `README.md` and `00_PROJECT_CONTROL/PROJECT_STATUS.md` to point to section 26 and the environment-derivation semantic contract, replace stale 699-test/250c841 status with the 708-test/4b891 code baseline, and clearly retain Research Kernel / Engineering Candidate status.
- README documentation commit `d60811eb789b755c48c694f71d974bbb7d5a6dd1710b0eccf394c58823b7016e` had its CI run cancelled when the subsequent status-document commit was pushed; this was a documentation-only commit. PROJECT_STATUS documentation commit `dcbc3f6dafbd92e807ee5118ac46f4985ae7d4fe7a50e0d142b29d48e787929d` triggered run `51331742847`, which was queued at the time of this note. The verified code SHA and its green run remain unchanged.


## 27. P(S)–OpenDomain runtime integration, source revalidation and Alpha preparation (2026-12-23)

### 27.1 Verified code and CI

- Latest verified code SHA: `6cfeee53258b33408d54126f68c79a9944cc410fe41b51ef8ebbd1489322a96c`.
- NGM CI run `51343789574` passed all four jobs:
  - Python 3.11: **713 passed / 3 skipped**.
  - Python 3.12: **713 passed / 3 skipped**.
  - Python 3.13: **713 passed / 3 skipped**.
  - PostgreSQL 16 tenant-RLS/store integration: **50 passed**.
- The current branch is still isolated and not merged into `main`. The latest verified code SHA is the test baseline; later README/status/checkpoint commits are documentation-only.

### 27.2 Theory recovery and constraints rechecked

Additional targeted reading from the main V1.0 source and the current repository theory specifications:

- Core P(S) finite identity example and structural-operation separation: printed pp. 267–270. The deployment identity core is exactly three predicates: required service coverage, no unapproved service, and unique service identity. Host capacity, service version, dependencies, and api/db isolation are task/environment constraints, not automatically P_id predicates.
- Open-domain model: printed pp. 511–515. Object domain, semantic domain and evidence domain are independent expansion axes; local structural computation does not require global world knowledge.
- Result-presentation and dependency closure: printed pp. 592–598. A complete operation maps to a typed presentation, not necessarily a determinate answer; UNKNOWN, CONFLICT, OUT_OF_SCOPE, INVALID and RESOURCE_LIMIT must remain explicit. All critical dependencies must be confirmed, derived, unknown, conflict, irrelevant or invalid under declared result rules; none may be silently omitted.
- The seven-part core essence deconstruction remains distinct from the seven-step structural-reduction process and from the separate historical V0.9 eight-deconstruction summary. Part 1 contains the first eight core deconstructions; part 7 is the further uniqueness/completeness/determinacy/minimality argument, not a seventh deconstruction.
- P_id, P_task, P_exec and R(S_n) remain distinct typed objects. The middleware must not collapse identity, task, environment, relation and execution proof into a single Boolean or a single undifferentiated constraint list.

### 27.3 P(S) and OpenDomain runtime changes now verified

- Added `PIdIdentityProofBinding` as a typed result object carrying target structure reference, proof reference, signed receipt reference, EAG-PS certificate reference/digest, identity contract reference, identity scope digest and checker version.
- `OpenDomainRunResult` now returns `identity_lock_status` (`LOCKED_WITHIN_SCOPE` or `NOT_REQUIRED`) and the corresponding typed identity bindings. The run result parser validates canonical ordering, reference relationships, digests and status/binding consistency.
- `OpenDomainPipeline.run_scoped` now carries those typed bindings alongside the separately stored P_id proof records. The run journal persists the same bindings; recovery reconstructs them from the journal and cross-checks them against the typed P_id proof records. Completed-run recovery verifies that the returned result binding exactly matches the journaled binding.
- P_id identity proofs remain separate from ordinary LocalScope proofs and are not inserted into a LocalScope store under an unrelated digest. They remain separately backed by the P_id identity record store and signed receipt.
- Added a real evidence-backed P_id/OpenDomain integration test using `EvidenceBackedPSReductionSourceResolver`, `SnapshotPSReductionProjector`, the EAG-PS solver/checker, Ed25519 identity receipts, an identity record store, `OpenDomainPipeline.run_scoped`, typed result bindings and run-journal recovery. This integration test uses in-memory stores; it is not yet the full PostgreSQL production-composition test.

### 27.4 Signed identity-target authority

- `ProofTargetContract` now contains optional `required_identity_target_refs`. The field is included in the signed body and contract digest only when non-empty, preserving the legacy digest shape for claim-only contracts.
- Both HMAC reference and Ed25519 contract signers bind this field. `PostgresProofTargetContractStore` restores it as a tuple from the JSON payload.
- `PostgresOpenDomainScopeResolver` enforces:
  - a signed contract identity requirement cannot be disabled by a scope snapshot;
  - a scope cannot enable P_id lock or name identity targets without signed target-contract authority;
  - the exact signed identity-target set must match the scope snapshot;
  - ecological relation participant refs must be included in the signed identity-target set.
- Added signer/verifier, scope-resolver and PostgreSQL contract-store round-trip tests for this authority binding.

### 27.5 P(S) finite witness example

- Added a source-aligned EAG-PS test for the microservice deployment identity core:
  - valid deployment: P1/P2/P3 all TRUE;
  - missing api: P1 FALSE;
  - unapproved metrics: P2 FALSE;
  - duplicate auth: P3 FALSE.
- The independent checker verifies minimum cardinality 3 within the frozen finite grammar/universe. Removing any selected predicate admits its corresponding counterexample. This is a finite-domain certificate, not global P(S) minimality over all possible deployment descriptions or future languages.

### 27.6 Remaining P(S)/OpenDomain and Alpha gaps

The P(S)→OpenDomain path is now integrated for signed identity-required scopes, but the first Alpha is not yet released. The following are still required:

1. A typed P_id identity proof node/reference in the generic `ProofCertificateV2` compositional DAG, with a dedicated independent replay path. The EAG-PS certificate and signed P_id receipt currently remain their own proof artifact.
2. One PostgreSQL end-to-end test combining the real evidence-backed P_id reducer, PostgreSQL evidence/identity/target-contract stores, OpenDomain runtime, tenant RLS, durable journal and idempotent recovery. Store integration and runtime composition are tested, but not yet as one full P_id run.
3. Join the three-predicate deployment P(S) example to the full OpenDomain runtime rather than leaving the minimum-core test at the EAG-PS solver level.
4. Add explicit P_task/P_exec operation checks and identity-preserving versus identity-breaking transformations; do not treat host capacity/version/dependency/isolation as P_id.
5. Add object/semantic/evidence scope expansion, P_id re-proof/revalidation, UNKNOWN/CONFLICT/OUT_OF_SCOPE/RESOURCE_LIMIT presentations, and a deterministic trace bundle.
6. Package the runnable demo, seeded dataset, operator steps, expected output, proof/evidence trace and adversarial tests as the bounded internal Alpha.

The detailed release contract is `02_ARCHITECTURE/NGM_ALPHA_ACCEPTANCE_CRITERIA_V1.md`.

### 27.7 Milestone status and next order

| Milestone | Current status |
|---|---|
| M0 source/baseline integration | MAINTAINED |
| M1 unified structural computation model | PARTIAL |
| M2 open-domain structural processing | PARTIAL; P_id is connected for signed local identity scopes, but proof composition/expansion remain |
| M3 SIR / RuleProtocol | PARTIAL |
| M4 middleware runtime | PARTIAL; research kernel, not complete operation runtime |
| M5 real adapters/trust/persistence | PARTIAL; PostgreSQL stores tested, full P_id/OpenDomain E2E and production trust remain |
| M6 Production GA | NOT_STARTED |

Next engineering order, superseding the relation-formalization priority in section 26:

1. P_id typed proof-node and independent replay integration with ProofCertificateV2.
2. PostgreSQL full end-to-end P_id/OpenDomain runtime test, including durable identity receipt and journal recovery.
3. Combine the three-predicate deployment P(S) example with the real OpenDomain runtime.
4. Demonstrate P_task/P_exec operation acceptance/rejection, scope expansion and evidence-change revalidation.
5. Package deterministic Alpha demo and internal verification trace.
6. Resume ecological relation semantic formalization one relation at a time; the thirteen current relation kinds remain `DECLARED_NOT_FORMALIZED`.

Production gates remain KMS/HSM/PKI key custody and rotation/revocation, hardened sandbox/egress, real provider adapters and independent readback, durable outbox/cross-store recovery, WORM audit, observability/SLO, security review, load/chaos/failover, disaster recovery and deployment acceptance.


## 28. P_id compositional proof closure and PostgreSQL three-predicate deployment E2E (2026-12-23)

### 28.1 Latest verified baseline

- Active branch: `research/ngm-proof-closure-admission-gate-2026-12-23`.
- Latest fully green SHA: `a105417f100ac72d76caa132b604f050279cc6e6d7751df989922bb7a3f56141`.
- CI run `51358034017` is fully green:
  - Python 3.11: **719 passed / 3 skipped**.
  - Python 3.12: **719 passed / 3 skipped**.
  - Python 3.13: **719 passed / 3 skipped**.
  - PostgreSQL 16 tenant-RLS/store integration: **51 passed**.
- This is a research-branch verification result, not a Production GA or Alpha release. The branch remains unmerged.

### 28.2 Typed P_id node and independent proof replay are now implemented

The P_id compositional proof gap recorded in section 27 has been closed at the code level:

- `ProofCertificateV2` now supports the typed `P_ID_IDENTITY` node kind with a fixed rule identity/version/digest and strict identity assignment binding.
- The typed leaf binds the original P_id proof ref, target structure, signed identity contract, signed receipt, EAG-PS certificate ref/digest, projection digest, participant identity scope, source/scope evidence snapshot digests, rule snapshot, candidate-language digest and checker version.
- The OpenDomain pipeline builds and durably stores a compositional `ProofCertificateV2` leaf for each required P_id target; its public `PIdIdentityProofBinding` includes the compositional proof and certificate references.
- `PIdIdentityProofNodeVerifier` independently reloads the durable identity record, verifies the signed receipt and identity contract, reprojects the exact frozen scope/evidence snapshot, regenerates the finite candidate language, and independently replays the EAG-PS certificate. It does not trust the producer's lock flag.
- `FiniteRuleCompositionalChecker` dispatches typed P_id leaves to the dedicated verifier, excludes them from finite-rule artifact resolution, and fails closed when the required verifier or trusted OpenDomain scope snapshot is unavailable.
- PostgreSQL OpenDomain runtime now requires PostgreSQL P_id identity-record and identity-contract stores and enables required compositional P_id certificate persistence.

### 28.3 PostgreSQL three-predicate deployment E2E now passes

A new PostgreSQL 16 integration test runs the actual three-predicate deployment identity example through the OpenDomain runtime:

- Frozen witness universe: valid deployment, missing-api deployment, unapproved-metrics deployment, duplicate-auth deployment.
- Three evidence-backed predicates: required service coverage, no unapproved service, unique service identity.
- The test asserts minimum cardinality 3, the three independent negative witnesses, signed P_id receipt, durable PostgreSQL identity record, typed P_id compositional certificate, OpenDomain result binding, completed run journal and idempotent recovery without candidate regeneration or provider recollection.
- Evidence, identity record, identity contract, proof certificate and run journal stores are PostgreSQL-backed under tenant context/RLS. The same single test exercises the actual P_id reducer, the runtime and recovery rather than testing stores and runtime in isolation.
- PostgreSQL integration is now 51 passed; all three Python matrices are 719 passed / 3 skipped.

### 28.4 Cross-store serialization defect found and fixed

The PostgreSQL E2E exposed a real persistence boundary defect: JSONB converts certificate tuple arrays into JSON arrays/lists. The EAG-PS independent checker had compared some certificate arrays strictly against tuple-valued regenerated manifests, causing a persisted certificate to fail replay despite valid signed source material.

- EAG-PS verification now normalizes JSON arrays back into its canonical immutable tuple representation before checking positive and non-existence certificates.
- Added positive and non-existence JSON round-trip replay tests.
- P_id durable record readback now compares canonical serialized content rather than Python container identity/equality, so JSONB tuple/list normalization does not create a false immutable-record mismatch.
- The full PostgreSQL deployment E2E and Python matrix pass after these changes.

### 28.5 Revised milestone judgment

| Milestone | Current status |
|---|---|
| M0 source/baseline integration | MAINTAINED |
| M1 unified structural computation model | PARTIAL |
| M2 open-domain structural processing | PARTIAL, but P_id → OpenDomain is now end-to-end verified for the bounded deployment witness universe, including PostgreSQL persistence and recovery |
| M3 SIR / RuleProtocol | PARTIAL |
| M4 middleware runtime | PARTIAL; research kernel and durable orchestration, not full production operation runtime |
| M5 real adapters/trust/persistence | PARTIAL; PostgreSQL P_id/OpenDomain E2E passes, but production KMS/HSM/PKI and real external provider/readback remain |
| M6 Production GA | NOT_STARTED |

### 28.6 Next engineering order — no repetition of completed P_id work

1. Exercise three-axis scope expansion and evidence addition/expiry/revocation/conflict; prove that a changed scope creates a new P_id obligation and that old certificates remain valid only for their original frozen scope.
2. Complete typed result presentation for UNKNOWN, CONFLICT, OUT_OF_SCOPE, INVALID and RESOURCE_LIMIT and add adversarial/tamper/key/contract/resource-boundary cases.
3. Extend operation admission to demonstrate postcondition closure and independent readback contracts without claiming real provider execution; external execution remains a separate trust/provider gate.
4. Resume formalization of ecological relations one relation at a time; the thirteen relation kinds remain `DECLARED_NOT_FORMALIZED`.
5. Continue production gates: KMS/HSM/PKI custody and rotation/revocation, hardened sandbox/egress, real provider adapters and independent readback, durable outbox/cross-store recovery, WORM audit, observability/SLO, security review, load/chaos/failover, disaster recovery and deployment acceptance.

The P_id identity lock is no longer a standalone module disconnected from OpenDomain. The bounded deployment P(S) proof now traverses evidence projection → EAG-PS → signed receipt → typed compositional proof node → OpenDomain admission → PostgreSQL persistence → independent replay/recovery. This closes that integration slice; it does not close arbitrary open-world semantics, P_task/P_exec execution, all relation kinds or Production GA.


### 28.7 Deterministic operator-runnable Alpha slice is now packaged and green

- Added `examples/nextgen/deployment_identity_open_domain_demo.py` and `examples/nextgen/README.md`.
- Operator command: `PYTHONPATH=src python -m examples.nextgen.deployment_identity_open_domain_demo`.
- The demo freezes timestamps and uses fixed DEMO-ONLY Ed25519/HMAC keys, a four-object/three-predicate/twelve-evidence witness set, ephemeral SQLite evidence/candidate stores and in-memory identity/contract/compositional-certificate/run-journal stores.
- It emits a deterministic JSON trace for minimum P_id cardinality 3, the three counterexamples, signed receipt, typed compositional proof node, OpenDomain candidate admission and completed-run recovery.
- `tests/nextgen/test_deployment_identity_alpha_demo.py` verifies the demo and its recovery path.
- PostgreSQL durability is not faked by the local demo: the separate PostgreSQL 16 test continues to verify the full three-predicate runtime path under tenant RLS.
- Evidence store snapshot and claim-registration APIs now accept an explicit timezone-aware evaluation time; both SQLite and PostgreSQL stores implement it. `OpenDomainPipeline.run_scoped` propagates its frozen `now` through input, identity, replay and final evidence snapshots. This prevents evaluation-time drift during deterministic replay and makes expiry evaluation consistent with the caller's declared run time.

Next work is no longer packaging the demo. The immediate next gate is a linked P_id → P_task/P_exec structural-operation admission demonstration, followed by three-axis scope expansion/evidence revalidation, uncertainty/adversarial outputs and internal Alpha sign-off.


### 28.8 P_id-linked P_task/P_exec structural operation admission now passes (2026-12-23)

The deterministic local demo now continues beyond OpenDomain admission and feeds the verified P_id compositional proof into `StructuralRuntime` as identity evidence:

- The operation request carries the signed P_id receipt and compositional certificate refs in its evidence and identity constraint sets.
- An `EvidenceService` adapter independently replays the `P_ID_IDENTITY` node through `PIdIdentityProofNodeVerifier`; it returns TRUE only on successful proof replay.
- A signed `OperationDefinitionRecord` is resolved through `OperationRegistry` before structural validation.
- The identity-preserving MoveService proposal is accepted as an operation candidate only when P_id evidence, P_task preconditions, P_exec environment constraints, relation/domain checks, and independent checker agree.
- P_task failure, P_exec failure and an identity-breaking output under `PRESERVE` are each rejected.
- Even the accepted proposal remains `executable=false` and `authorization=NOT_GRANTED`; no external provider or side effect is executed.

Latest fully green code SHA: `8b4c0e9f1bc77e08149181628a8da494a5e739bc5aac030bd77613dbe8320d45`; CI run `51362994453`: Python 3.11/3.12/3.13 each 721 passed / 3 skipped; PostgreSQL 16 integration 51 passed.

This closes the bounded demonstration of P_id → P_task/P_exec candidate admission. It does not close scope/evidence expansion, typed uncertainty, relation semantics, real provider execution/readback or Production GA.


## 29. P_id scope revalidation closure and typed blocked OpenDomain outcomes (2026-12-23)

### 29.1 Verified repository state

- Active branch: `research/ngm-proof-closure-admission-gate-2026-12-23`.
- Latest fully green branch/test SHA: `ff9f4280015659605e9f8e2616dcb2a01bca0972eef47f254db2f908913c2799`.
- CI run: [`51386658364`](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51386658364).
  - Python 3.11/3.12/3.13: **732 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **52 passed**.
- The preceding 5-failure CI at SHA `c74efdd5dbcdfece66f654f6f1b16d636c10dc51559d68f944e61cd9faa19de7` exposed an over-strict adapter check that assumed every test/adapter result object exposed `target_structure_ref`. The final guard now enforces the exact identity-scope digest and validates a target field when supplied; the real P_id service returns both. The fully green run above includes that correction.
- Current migration count: 46 PostgreSQL migrations (`001`–`046`).

### 29.2 Evidence-scope expansion now invalidates P_id and requires a fresh proof version

The previous behavior already detected evidence added after identity proof creation and demoted candidate admission to fail-closed `REVALIDATION_REQUIRED`. The lifecycle now also covers a signed source revocation arriving mid-run:

- A late evidence record added after P_id issuance changes the evidence-domain projection and participant identity-scope digest.
- The existing P_id binding remains attached to its original frozen scope; it is not silently widened.
- OpenDomain marks the affected identity target(s) for revalidation, changes the run status to `IDENTITY_REVALIDATION_REQUIRED`, and forces candidate state to `UNRESOLVED` / `UNKNOWN` / non-admissible.
- The original request recovers the same revalidation obligation idempotently without rerunning candidate generation.
- A subsequent run uses a new request identity, expanded evidence snapshot and a newly signed P_id target contract for the new identity-scope digest. The EAG-PS reduction is rerun; only the new binding can authorize admission under the expanded scope.
- The in-memory end-to-end test proves the full late-evidence + signed non-target revocation → evidence-domain status change → revalidation-required → idempotent recovery → new contract version → fresh P_id → candidate-admitted sequence. The revocation receipt is verified against the exact evidence ID and the revalidation replay gate only permits a monotonic ACTIVE→REVOKED transition when a valid signed revocation receipt is present.
- A second end-to-end path revokes the identity-decisive support evidence itself. Even after a new scope-bound contract is signed, the real evidence-backed P_id reducer returns `INCONCLUSIVE / INSUFFICIENT_EVIDENCE`; OpenDomain returns terminal `IDENTITY_BLOCKED`, generates no candidate and invokes neither the candidate generator nor evidence provider. Replaying the same request returns the same typed blocked result.
- The OpenDomain P_id blocked-outcome matrix now exercises `INCONCLUSIVE` due to evidence conflict, `INCONCLUSIVE` due to solver budget exhaustion, `REJECTED`, `BOUNDED_ONLY` and `NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE`. Each status is preserved as `IDENTITY_<status>`, journaled as `IDENTITY_BLOCKED`, and returned without candidate generation.
- Candidate source-path tests now assert `CONFLICT`, `OUT_OF_SCOPE`, `INVALID` and `FALSE`; the result serializer also round-trips the complete ADMISSIBLE/UNKNOWN/CONFLICT/OUT_OF_SCOPE/INVALID/RESOURCE_LIMIT/FALSE presentation set.
- `EvidenceDomainSnapshot.from_evidence_store_snapshot` now projects signed revocation receipts as `REVOKED` evidence entries. The P_id source resolver verifies the revocation receipt when the record is still stored as VERIFIED, and accepts an immutable record already marked REVOKED.
- The run-replay baseline gate permits only verified monotonic ACTIVE→REVOKED (signed receipt) and ACTIVE→EXPIRED (valid-to time reached) transitions to proceed to identity revalidation; unrelated evidence drift remains fail-closed.
- PostgreSQL migration 045 and its integration test support multiple immutable identity-contract versions for the same tenant/scope/participant, keyed by the exact `scope_digest`. Ambiguous lookups without a scope digest fail closed.

This closes the evidence-addition re-proof lifecycle for the bounded signed identity-scope path. It does not establish arbitrary open-world completeness.

### 29.3 P_id failure is now a typed, durable OpenDomain outcome

P_id no longer has to surface every non-lock result solely as an exception:

- `INCONCLUSIVE`, `REJECTED`, `BOUNDED_ONLY`, and `NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE` are preserved as explicit `identity_lock_status` values.
- The result carries sorted `identity_issues`, `identity_ps_status`, and `identity_checker_status`; this preserves distinctions such as `EVIDENCE_CONFLICT` and `SEARCH_BUDGET_EXCEEDED` rather than converting them to TRUE/FALSE.
- A failed P_id lock returns no candidates and does not call the candidate generator.
- The durable run journal enters terminal state `IDENTITY_BLOCKED` directly from `PREPARED`, storing the exact input/identity evidence snapshot, target, typed outcome and result digest.
- Recovery verifies the journaled result digest and request/claim/scope binding, then returns the same typed outcome without rerunning the reducer or generator.
- PostgreSQL migration 046 adds the terminal state under the existing immutable transition guard and tenant RLS. A PostgreSQL ledger test proves the transition and terminality; a pipeline test proves conflict/inconclusive presentation and idempotent recovery.

The typed outcome surface is now present for P_id lock failures. Candidate results now expose and journal-roundtrip a derived `presentation_status` plus the formal/evidence reason, distinguishing ADMISSIBLE, UNKNOWN, CONFLICT, OUT_OF_SCOPE, INVALID, RESOURCE_LIMIT and FALSE. Unit coverage validates the serialization/replay contract. Full source-path/adversarial coverage for every presentation status remains an Alpha gate.

### 29.4 Engineering milestone reassessment

| Milestone | Current status |
|---|---|
| M0 source/baseline integration | MAINTAINED |
| M1 unified structural computation model | PARTIAL; core P_id contracts/certificates are integrated, full structural-operation algebra remains incomplete |
| M2 open-domain structural processing | PARTIAL; signed P_id → OpenDomain, evidence-addition invalidation, new-scope re-proof, typed blocked outcomes and durable recovery are tested; object/semantic-axis adversarial re-proof and broader open-domain semantics remain |
| M3 SIR / RuleProtocol | PARTIAL; schema/lowering/semantic preservation are not frozen or fully proven |
| M4 middleware runtime | PARTIAL; research kernel and candidate-admission runtime, not complete production operation execution |
| M5 real adapters/trust/persistence | PARTIAL; PostgreSQL 16 migrations/RLS/store paths green, but production key custody, external providers, independent readback and cross-store recovery remain |
| M6 Production GA | NOT_STARTED |

### 29.5 Immediate next engineering order

1. Object- and semantic-axis P_id scope digests are tested; the old signed contract is rejected after either axis changes, and a fresh signed contract successfully re-proves at the P_id reducer layer for both object-domain and semantic-domain revisions. Still add the full OpenDomain runtime revalidation path and one combined PostgreSQL end-to-end revalidation run.
2. Expired evidence is tested through the evidence-backed P_id reducer as INCONCLUSIVE/INSUFFICIENT_EVIDENCE; the identity-scope digest changes for EXPIRED, REVOKED and CONFLICT. Both non-target signed revocation (successful fresh proof after revalidation) and identity-decisive signed revocation (INCONCLUSIVE/IDENTITY_BLOCKED with no candidate generation) are now tested through P_id → OpenDomain. Still add contradiction through the full runtime and its recovery path.
3. Candidate presentation statuses now round-trip in the run journal, with source-path assertions for conflict, false, out-of-scope and formal invalidity. Complete source-path RESOURCE_LIMIT/UNKNOWN cases and adversarial payload mutation/replay tests proving presentation status cannot be forged.
4. Add adversarial tamper, replay, key/contract mismatch, tenant substitution and budget-boundary cases to the operator demo.
5. Extend P_task/P_exec candidate admission with postcondition closure and independent readback contracts; continue to keep external execution and authorization separate.
6. Formalize ecological relation semantics one relation at a time. The thirteen relation kinds remain `DECLARED_NOT_FORMALIZED`.
7. Continue production gates: KMS/HSM/PKI custody and rotation/revocation, hardened sandbox/egress, real provider adapters, independent readback, durable outbox/cross-store recovery, WORM audit, SLO/observability, security review, load/chaos/failover, disaster recovery and deployment acceptance.

The latest code/test state in section 29 supersedes earlier status counts and next-step ordering in sections 26–28. The branch remains an unmerged research/engineering candidate; it is not an Alpha release or Production GA.

## 30. Full P_id scope-axis re-proof, contradiction/expiry and candidate uncertainty source-path closure (2026-12-23)

### 30.1 Verified repository state

- Active branch: `research/ngm-proof-closure-admission-gate-2026-12-23`.
- Verified code/test HEAD: `db19f0013821769e86dadac6fd2e2124c07ee284691613c7bc7c7743f5211282`.
- CI run `51399504096` completed successfully:
  - Python 3.11: **734 passed / 3 skipped**.
  - Python 3.12: **734 passed / 3 skipped**.
  - Python 3.13: **734 passed / 3 skipped**.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
- The three Python-matrix skips are optional psycopg-dependent tests; the separate PostgreSQL 16 job executes the database integration suite.
- The branch remains isolated and unmerged. CI success is not Alpha release approval or Production GA.

### 30.2 Object- and semantic-axis P_id re-proof now traverses the full OpenDomain runtime

The previous section 29 closed reducer-level object/semantic re-proof but explicitly left full runtime and PostgreSQL orchestration open. That gap is now covered.

- The real evidence-backed P_id/OpenDomain test adds a new object together with complete evidence for the declared P_id predicate language, updates the object-domain closure snapshot, issues a new signed identity target contract, and re-runs the real reducer through `OpenDomainPipeline.run_scoped`.
- It then changes the semantic-domain snapshot, issues another immutable signed identity contract, and again runs the real reducer, typed P_id leaf creation, independent proof replay, candidate admission and durable journal recovery.
- The test asserts distinct participant identity-scope digests and exact new contract bindings. An old P_id certificate is never widened to the changed scope.
- The PostgreSQL 16 deployment E2E now advances the same durable local-scope head through `PostgresLocalScopeStore.expand_scope` using expected-version CAS: first an object-domain expansion with newly registered claims and signed evidence for every declared P_id predicate, then a semantic-domain snapshot extension.
- Each new scope version receives a fresh Ed25519 identity contract, fresh P_id receipt and identity record, typed `ProofCertificateV2` leaf, OpenDomain candidate result and completed run journal. The same request replays from the PostgreSQL stores without repeating generation/provider work.
- This tests scope-version persistence and independent replay under tenant RLS. It remains bounded to the explicit finite candidate language and frozen deployment witness universe.

### 30.3 Contradiction and expiry now reach the real P_id/OpenDomain failure path

- The full runtime test adds a new valid SUPPORTS/REFUTES pair for the same in-scope identity claim, signs both receipts, issues a new scope-bound identity contract and invokes the real P_id reducer.
- The reducer returns `INCONCLUSIVE / EVIDENCE_CONFLICT`; OpenDomain persists terminal `IDENTITY_BLOCKED`, returns no candidates, and invokes neither the candidate generator nor the evidence provider. Same-request replay returns the same typed result.
- A second full-runtime case advances the evaluation time beyond the validity of all in-scope evidence records and receipts, issues a new contract for the expired snapshot, and verifies `INCONCLUSIVE / INSUFFICIENT_EVIDENCE`, terminal `IDENTITY_BLOCKED`, no candidate generation and stable recovery.
- The existing signed-revocation tests remain in place: non-target revocation can trigger fresh scope re-proof; revocation of identity-decisive support evidence cannot be bypassed by a newly signed contract and remains blocked.

### 30.4 Candidate uncertainty and resource limits are now source-path tested

- Candidate evidence absence now exercises the actual scoped pipeline and yields `UNKNOWN` / `UNRESOLVED`, non-admissible, with journal recovery preserving the same result.
- A formal checker budget exception is exercised through the actual candidate path and yields `RESOURCE_LIMIT`, non-admissible, with stable journal recovery.
- Existing source-path tests cover evidence `CONFLICT`, `FALSE`, `OUT_OF_SCOPE`, and formal `INVALID`; the result parser recomputes `presentation_status` and rejects a tampered serialized presentation.
- These cases preserve the four-valued/unknown distinction. They do not convert missing or expired evidence into FALSE.

### 30.5 Revised milestone judgment

| Milestone | Current status |
|---|---|
| M0 source/baseline integration | MAINTAINED |
| M1 unified structural computation model | PARTIAL; P_id identity contracts and compositional proofs are integrated, but full structural-operation algebra and proof semantics remain incomplete |
| M2 open-domain structural processing | PARTIAL; P_id re-proof now covers evidence/object/semantic scope axes through in-memory runtime and PostgreSQL CAS persistence, with typed conflict/expiry/revocation outcomes; general open-domain ontology discovery and all semantic domains remain incomplete |
| M3 SIR / RuleProtocol | PARTIAL; schema/lowering/semantic-preservation proofs and complete P_id/SIR/RuleProtocol composition remain |
| M4 middleware runtime | PARTIAL; durable research kernel and candidate-admission runtime, not complete external operation execution |
| M5 real adapters/trust/persistence | PARTIAL; PostgreSQL tenant-RLS paths are tested, but production KMS/HSM/PKI, real providers and independent readback remain |
| M6 Production GA | NOT_STARTED |

### 30.6 Immediate next engineering order

1. Add adversarial mutation/replay tests across the P_id contract, receipt, identity record, EAG-PS certificate, compositional DAG node, frozen evidence/rule snapshot, result payload and tenant boundary; exercise solver and candidate resource ceilings at their actual source boundaries.
2. Complete the P_task/P_exec operation-admission proof contract: typed postconditions, output-structure binding, operation commit proposal, independent readback contract and replay. Keep it candidate-only until real provider and authorization trust are independently integrated.
3. Freeze SIR/0.2 and complete the five lowering passes plus independently checkable semantic-preservation obligations; ensure P_id proof references remain typed inputs, not generic Boolean claims.
4. Formalize one ecological relation at a time, beginning with the existing environment-derivation design contract. Define versioned rules, typed witnesses, falsifiers, independent checker semantics and DAG closure before any `FORMALIZED` designation. All thirteen relation kinds remain `DECLARED_NOT_FORMALIZED`.
5. Continue general open-domain work beyond the bounded P_id language: local ontology discovery, candidate-language evolution, object/semantic/evidence expansion, proof-impact propagation, contradiction/unknown preservation and resource-bounded termination. No global open-world completeness claim.
6. Complete production trust and operations: KMS/HSM/PKI custody/rotation/revocation, hardened checker sandbox and egress policy, real provider adapters, independent readback, durable outbox/cross-store recovery, WORM audit, observability/SLO, security review, load/chaos/failover and disaster recovery.

The P_id-to-OpenDomain integration gap is closed for the tested finite, scope-bound identity path. It is not a proof that all structures or arbitrary open-world extensions can be discovered or decided. The next release gate is the bounded internal Alpha criteria, not a Production GA claim.

## 31. Typed operation postcondition proof and pending external readback boundary (2026-12-23)

### 31.1 Verified repository state

- Active branch: `research/ngm-proof-closure-admission-gate-2026-12-23`.
- Verified code/test HEAD: `18b07a4fd755eb6e0bb3031d8358a39b3b2cc692dbb2489ed7d3e412be9d02ad`.
- CI run `51402424475` completed successfully:
  - Python 3.11/3.12/3.13: **739 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
- This CI run supersedes section 30's `db19f001...` / `51399504096` baseline.

### 31.2 New typed postcondition and readback model

The candidate-only structural operation runtime previously accepted `postcondition_status=PASS` as an adapter-supplied enum without a typed output witness. A new optional typed path is now implemented:

- `PostconditionWitness` binds a condition reference to one exact output structure, scope, output snapshot digest, restricted attribute/field path, expected value, evidence references, rule snapshot digest and checker identity/version.
- The primary kernel recomputes the output digest, evidence binding and actual output field value; it does not trust a producer-supplied observed value.
- The independent structural checker separately recomputes the same witness obligations. A value mismatch, output mutation, scope mismatch, evidence substitution or malformed witness blocks candidate acceptance.
- `ReadbackContract` binds the signed target result-contract reference, scope, target, exact output refs, exact postcondition refs, provider/verifier references and content digest.
- `RuntimeResult` explicitly reports `PENDING_EXTERNAL_READBACK` when a readback contract is present. The runtime still sets `executable=False` and `authorization=NOT_GRANTED`; it does not call the provider or assert an external side effect.
- The deterministic deployment demo now proves two proposed-output postconditions (service placement and identity state), independently checks them, and emits a content-addressed pending readback contract. Its task-failure, execution-failure and identity-break branches remain rejected.

### 31.3 Compatibility boundary

- Typed postcondition enforcement is explicitly opted into with `postcondition_contract_required`. The Alpha deployment candidate path opts in.
- Legacy SIR/RuleProtocol Nmind nodes retain the default `False` until the new typed witness is mapped to the existing SIR V2 result/readback contract and its independent verifier. This compatibility choice prevents silently breaking older protocol fixtures, but it is not permission to claim the SIR path has already adopted typed postcondition proofs.
- The next SIR integration task must map SIR's result-contract/readback projection into `PostconditionWitness` and `ReadbackContract`, preserve the original SIR hash and RuleProtocol binding, and test tamper/replay. Only then should the typed requirement be mandatory for all operation classes that declare a result contract.

### 31.4 Revised Alpha and production status

The Alpha candidate operation path now has an explicit output-state proof and a separate external readback obligation. It remains a candidate, not an executed operation. The external provider, independent live readback, execution authorization, production trust/key custody, WORM audit, SLO, security/load/chaos/failover and disaster recovery remain unimplemented or unaccepted. The middleware remains Research Kernel / Engineering Candidate, not Production GA.

### 31.5 Immediate next engineering order

1. Integrate typed postcondition witnesses and pending readback contracts into SIR/0.2 and RuleProtocol 2.1 without conflating the two protocols; preserve original SIR hash and require independent replay.
2. Add adversarial mutations for witness expected value, output digest, evidence refs, rule digest, readback target/result ref, provider/verifier ref and operation authority; verify primary/independent checker agreement and stable result digest.
3. Define and verify a signed readback receipt schema for a future real provider. Do not treat the pending contract as evidence that an external effect occurred.
4. Formalize environment derivation as the first ecological relation: typed witness schema, rule snapshot, falsifiers, independent checker, relation truth condition and proof-DAG closure. All thirteen relation kinds remain `DECLARED_NOT_FORMALIZED`.
5. Continue open-domain ontology discovery and proof-impact propagation beyond the finite P_id witness universe and candidate language.
6. Complete production trust, real adapters, independent live readback, durable outbox/cross-store recovery, observability/SLO, security review and resilience acceptance.

The new typed path closes the candidate-output postcondition gap for the Alpha demo only. It does not complete external execution or live readback, and the SIR/RuleProtocol compatibility path still needs the explicit integration described above.

## 32. Typed postcondition/readback integration into SIR, SIR V2 and RuleProtocol (2026-12-23)

### 32.1 Verified repository state

- Active branch: `research/ngm-proof-closure-admission-gate-2026-12-23`.
- Verified code/test HEAD: `5325a8923147bf0b2b41e58a09cf4e315c7be1c819703bc9e833665326e7fdda`.
- CI run `51405592342` completed successfully:
  - Python 3.11/3.12/3.13: **745 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
- This supersedes section 31's `18b07a4f...` / `51402424475` baseline.

### 32.2 SIR and RuleProtocol typed bindings

- SIR Nmind validation now cross-binds an opted-in `PostconditionWitness` and `ReadbackContract` to exactly one `SIRReadbackContract`.
- The binding verifies content-addressed contract identity, output structure/version, provider observation method, identity contract, scope, result-contract ref, exact postcondition refs and a corresponding PASS `SIRProofObligation` for each condition with the declared independent verifier.
- `compile_rule_protocol_request` automatically adds typed readback contract refs, postcondition witness digests and result-contract refs to RuleProtocol's output contract. SIR/RuleProtocol alignment recomputes these fields and rejects substitutions; the JSON codec preserves canonical tuple form.
- Legacy SIR nodes remain compatible when they do not opt into the typed path. The typed binding is not silently inferred from a PASS enum.

### 32.3 SIR/0.2 draft schema and SIR V2 integration

- `schemas/sir-0.2-draft.schema.json` now defines `PostconditionWitness` and `OperationReadbackContract` and adds the optional typed fields to Nmind, including the explicit `postcondition_contract_required` flag.
- `sir_v2_from_mapping` now accepts omitted dataclass fields only when they have declared defaults; unknown fields and missing required fields remain rejected. This preserves old SIR V2 payloads while decoding the new typed objects.
- SIR V2 validation cross-binds typed Nmind witnesses to the SIR V2 readback contract, output version, provider, identity, scope and verifier-specific PASS proof obligations.
- SIR V2 → RuleProtocol output contract now carries typed readback contract refs, postcondition witness digests and result-contract refs. Tests rebuild the backend artifact against the modified SIR hash, verify the typed artifact and reject provider/witness-digest substitutions.
- SIR V2 generic legacy readback references remain compatible; exact postcondition proof binding is enforced for nodes that explicitly opt into typed postconditions.

### 32.4 Compatibility and remaining trust boundary

- Typed postcondition enforcement remains explicit opt-in for compatibility. Not every existing SIR/SIR V2 side-effect node has yet been migrated to typed witnesses.
- A pending `ReadbackContract` is a structured obligation and is hash-bound through SIR/RuleProtocol; it is not a signed live readback receipt. No external provider was invoked.
- The deployment runtime still reports `PENDING_EXTERNAL_READBACK`, `executable=False` and `authorization=NOT_GRANTED`.
- The thirteen ecological relation kinds remain `DECLARED_NOT_FORMALIZED`.

### 32.5 Immediate next engineering order

1. Make typed postcondition witnesses mandatory for every new SIR/0.2 side-effect operation that declares a result contract; preserve legacy SIR/0.1 decoding but do not permit new SIR/0.2 paths to bypass the typed obligation.
2. Extend the SIR V2 DSL/compiler to produce typed witnesses from declared postcondition expressions and verified rule/evidence snapshots, rather than requiring callers to construct Nmind witnesses manually. Add exact source-map and semantic-preservation coverage.
3. Define signed live readback receipt schema and independent verification: provider identity, output version, observation timestamp, result-contract ref, evidence snapshot, signature/key status, replay protection and revocation.
4. Add adversarial mutation across SIR module hash, Nmind witness, SIRReadbackContract, RuleProtocol output contract, backend preservation certificate and live receipt; require all layers to reject the same substitution.
5. Formalize environment derivation as the first ecological relation with typed witnesses, falsifiers, independent checker and proof-DAG closure. All thirteen relation kinds remain blocked until formalized.
6. Continue general open-domain ontology discovery beyond finite P_id language and complete production trust, provider, persistence, observability and resilience gates.

SIR/RuleProtocol now carry and cross-check the typed candidate postcondition/readback obligation when opted in. This is not yet universal enforcement across all new SIR/0.2 side-effect nodes and is not proof of external execution or live readback.

## 33. SIR V2 compiler-generated postcondition witnesses and mandatory readback gate (2026-12-23)

### 33.1 Verified repository state

- Active branch: `research/ngm-proof-closure-admission-gate-2026-12-23`.
- Verified code/test HEAD: `07afd99121f1744563c4c941a410786e2274a640893174f95bebc0ca56139af3`.
- CI run `51408508882` completed successfully:
  - Python 3.11/3.12/3.13: **745 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
- This supersedes section 32's `5325a892...` / `51405592342` baseline.

### 33.2 SIR V2 compiler now emits typed postcondition proofs

- Added an explicit `POSTCONDITION` constraint kind and `postcondition_constraint_refs` index to SIR V2. The backend preservation checker includes this index in its classification and integrity checks.
- SIR V2 compilation now detects every node whose operation has a non-pure side-effect footprint or whose selected backend requirement declares `requires_readback`.
- Such a node must have a result-contract reference, a single candidate output in the current compiler profile, a matching SIR readback template and a source-linked POSTCONDITION DSL fragment for every operation postcondition.
- The current compiler supports the restricted formal expression shape `EQ(field, const)`. It maps the field to an output snapshot path, derives the rule snapshot digest from the compiled rule/expression/schema/semantic version, builds a typed `PostconditionWitness`, and creates a content-addressed `ReadbackContract`.
- Before emitting PASS proof obligations, the compiler runs both primary and independent postcondition witness validators. It then binds the resulting contract to `SIRReadbackContract`, emits verifier-specific PASS `SIRProofObligation` entries, and carries the typed data into the SIR hash.
- SIR V2 admission now rejects readback-requiring operations that bypass `postcondition_contract_required`, and requires each postcondition reference to resolve to a compiled POSTCONDITION constraint plus a matching proof obligation.
- RuleProtocol's SIR V2 output contract binds the explicit postcondition constraint index, typed readback contract refs, witness digests and result-contract refs. The backend preservation certificate treats postcondition witness details as integrity-bound data.
- CI: SHA `07afd991...`, run `51408508882`, 745 passed / 3 skipped on each Python version and PostgreSQL 16 integration 69 passed.

### 33.3 Explicit limits

- The compiler currently supports one candidate output per readback contract. Multi-output operations are rejected rather than silently under-verified.
- The first DSL postcondition lowering supports equality between one field and one constant. Compound predicates, inequality/range/set operators, quantification, relation-aware expressions and proof-producing domain evaluators remain future compiler work.
- The witness proves the candidate output snapshot's declared postcondition. It does not prove that an external provider performed the operation or that a live external system matches the candidate.
- The readback contract is content-addressed and cross-bound through SIR/RuleProtocol, but it is not yet a signed live readback receipt. No provider was invoked; runtime still reports `PENDING_EXTERNAL_READBACK`, `executable=False`, `authorization=NOT_GRANTED`.
- Legacy SIR/0.1 remains compatible; new SIR V2 readback-requiring operations are now required to opt into the typed path.

### 33.4 Immediate next engineering order

1. Extend postcondition DSL lowering beyond `EQ(field,const)`: support a formally typed operator set, nested structures, arrays/sets, relation predicates and quantifiers with bounded evaluation and proof certificates.
2. Support multi-output readback contracts with one independently verifiable witness set per output and exact result-contract coverage; remove the single-output limitation only after tamper/replay tests.
3. Bind each postcondition to its rule registry snapshot, semantic version, evidence snapshot and proof-DAG dependencies; reject stale rule/evidence versions and dependency omission.
4. Define signed live readback receipts, independent provider identity verification, timestamp freshness, output-version matching, key rotation/revocation and replay protection.
5. Extend adversarial tests across source-map mutation, constraint index omission, AST substitution, output mutation, evidence substitution, readback provider/verifier substitution, SIR hash/backend artifact drift and RuleProtocol replay.
6. Formalize environment derivation as the first ecological relation. All thirteen relation kinds remain `DECLARED_NOT_FORMALIZED`.
7. Continue P(S) open-domain runtime integration and production trust/provider/observability/resilience acceptance.

The SIR V2 compiler now generates and independently checks bounded candidate-output postconditions for readback-requiring operations. This closes the previous manual-witness gap within the restricted EQ/single-output profile; it does not establish general postcondition expressiveness, live external readback or Production GA.



## 34. Typed postcondition operators and provider-bound readback receipt integration (2026-12-24)

### 34.1 Verified repository state

- Active branch: `research/ngm-proof-closure-admission-gate-2026-12-23`.
- Verified code/test HEAD: `7dda8ad233efb645a2f2bb9a39553779f6f7819419f986d5f110269c71afa2b9`.
- CI run [51415331718](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51415331718) completed successfully:
  - Python 3.11/3.12/3.13: **753 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.

### 34.2 Typed postcondition expression lowering

- `PostconditionWitness` now binds an explicit comparison operator. The SIR V2 compiler lowers the supported scalar field-to-constant operators `EQ`, `NE`, `LT`, `LE`, `GT`, and `GE`.
- Both the primary postcondition checker and the independent checker evaluate the declared operator against the bound output snapshot; the witness digest covers non-default operators.
- The SIR/0.2 draft schema declares the operator with a legacy-compatible `EQ` default. Default-EQ witness digests and canonical SIR hashes omit the default field, preserving existing EQ payload hashes.
- Compiler tests cover all six operators and a failing ordered comparison.

### 34.3 Provider-bound signed readback receipt

- `ReadbackReceipt` can now carry `provider_ref` and a SHA-256 `observation_evidence_snapshot_digest`.
- The protocol lifecycle derives the expected provider reference from the signed SIR readback contract's `observation_method_ref`. HMAC and Ed25519 receipt signers/verifiers bind the provider reference and observation snapshot digest alongside the existing protocol, request, SIR, execution, contract, target, version, observed-state hash and timestamp fields.
- Legacy five-element readback contract tuples and receipts remain supported; typed six-element tuples require both provider identity and an observation-evidence digest.
- SQLite and PostgreSQL protocol audit replay now normalize both legacy and typed contract tuple forms. The protocol coordinator's signed commit/recovery tests exercise the typed path, and tampering with provider identity or observation snapshot digest is rejected.

### 34.4 Explicit limits

- The current SIR V2 compiler remains a bounded single-output profile and supports only scalar field-to-constant comparisons; compound predicates, set/membership operators, relation expressions, quantifiers and multi-output witness coverage are not implemented.
- The readback receipt signs the observation evidence snapshot digest but the runtime does not yet independently resolve and re-verify the snapshot's underlying evidence records. The current provider binding is the contract's `observation_method_ref`; production provider-key registration, KMS/HSM custody, rotation and revocation remain unimplemented.
- No production external provider was invoked by this change. The deterministic deployment demo continues to report `PENDING_EXTERNAL_READBACK`, `executable=false` and `authorization=NOT_GRANTED`.
- Thirteen ecological relation kinds remain `DECLARED_NOT_FORMALIZED`. The bounded P_id/OpenDomain runtime closure does not establish universal open-world ontology discovery.

### 34.5 Immediate next engineering order

1. Add an independently resolved readback evidence snapshot and verify its signed records, scope, freshness, source provenance and revocation state before accepting a live readback receipt.
2. Bind provider identity to a trusted provider/key registry with explicit key status, rotation and revocation; retain provider-neutral interfaces for external KMS/HSM.
3. Generalize typed postcondition coverage to multiple candidate outputs, with one independently verifiable witness set per output and exact result-contract coverage.
4. Extend the DSL with additional formally typed operators and bounded compound/relational expressions; preserve UNKNOWN and CONFLICT rather than collapsing them to FALSE.
5. Add adversarial end-to-end mutation/replay tests across SIR AST/source maps, witnesses, provider contracts, receipts, evidence snapshots, RuleProtocol output contracts and persistence replay.
6. Complete real provider sandboxing, independent readback, outbox/recovery, observability, resilience and production security gates before any Production GA claim.


## 35. Independent semantic evaluation of typed live readback (2026-12-24)

### 35.1 Verified baseline

- Branch: `research/ngm-proof-closure-admission-gate-2026-12-23`.
- Verified code/test HEAD: `863438d6f2fe1ba51d0aedcca1af3dc737cc3f983cdbf5cda94777e58922ca1d`.
- CI run [51420714224](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51420714224) is fully green:
  - Python 3.11/3.12/3.13: **759 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.

### 35.2 SIR-bound postcondition specifications

- The SIR V2 protocol output contract now carries the complete typed `PostconditionWitness` specification for each readback contract: condition ref, output structure, scope, attribute path, expected value, output digest, evidence refs, rule snapshot, checker identity/version, comparison operator and witness digest.
- The contract-row digest and RuleProtocol request binding cover those specs. `create_protocol_lifecycle` persists them in the typed readback contract tuple; SQLite and PostgreSQL lifecycle/audit replay preserve the nested witness specs.
- Default `EQ` witness digest compatibility remains intact; non-default operators remain explicit and digest-bound.

### 35.3 Independent observation and semantic verification

- `EvidenceStoreReadbackResolver` is now a real evidence-store adapter, tested with SQLite and PostgreSQL. It pins the active tenant context, verifies evidence-store integrity, reconstructs the exact fresh evidence subset, recomputes the signed observation snapshot digest and checks provider/method ref, target, version, scope, observed-state hash, record freshness and signed evidence receipts.
- It verifies each witness digest, reads the observed value through the typed attribute path and independently evaluates `EQ`, `NE`, `LT`, `LE`, `GT`, and `GE`.
- Four-valued evidence must agree with the semantic result: `TRUE` for satisfied conditions, `FALSE` for failed conditions. `UNKNOWN` and `CONFLICT` are rejected. A `MATCH` receipt requires every postcondition to pass; a `MISMATCH` receipt must contain at least one proven failing condition.
- Historical observations for older versions/state hashes are excluded from the current observation subset. Stale, ambiguous, tampered, mismatched, unknown and conflicting evidence do not authorize commit.

### 35.4 Boundaries that remain

- The observation provider reference is currently the SIR contract's `observation_method_ref`; a production provider identity registry, provider-specific key trust, KMS/HSM custody, key rotation and revocation remain open.
- The resolver independently evaluates signed observed attributes from the tenant evidence store; it does not yet make a live call to an external provider or independently acquire raw state from the external system. The current coordinator's provider tests use deterministic test adapters.
- The supported SIR profile remains single-output and scalar field-to-constant comparisons. Compound expressions, relation operators, quantifiers and multi-output witness coverage are not complete.
- Thirteen ecological relation kinds remain `DECLARED_NOT_FORMALIZED`. This bounded verified readback path is not a proof of universal open-domain ontology completeness or Production GA.

### 35.5 Next delivery gate: complete internal Alpha

1. Package the already tested P_id/OpenDomain, ProofCertificateV2, SIR V2, RuleProtocol and typed readback path into one deterministic end-to-end Alpha scenario.
2. Add an explicit simulated-provider mode with test-only keys and clear separation from real external provider execution; include successful MATCH, proven MISMATCH/compensation, UNKNOWN, CONFLICT, timeout/recovery and scope-expansion revalidation scenarios.
3. Produce one reproducible run bundle containing the exact SIR, P_id certificate/receipt, proof DAG/replay bundle, scope/evidence snapshots, RuleProtocol lifecycle, provider receipts, readback evidence and audit chain.
4. Keep production gates separate: real provider sandbox, independent external readback, trusted provider/key registry, durable outbox/recovery, operational observability, resilience and security acceptance.


## 36. Integrated P_id/OpenDomain → SIR/RuleProtocol Alpha, fail-closed scenarios and replay bundle (2026-12-24)

### 36.1 Verified code/test checkpoint

- Active branch: research/ngm-proof-closure-admission-gate-2026-12-23.
- Fully green code/test HEAD: 7fa5d3383c359ae729349bba89fe998a91efe433917f1284a278ef6fa03cd0cf.
- CI run [51431422630](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51431422630) completed successfully:
  - Python 3.11/3.12/3.13: **766 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
- This checkpoint supersedes the prior section 35 next-delivery gate for the integrated internal Alpha demonstration. It does not supersede the production-readiness limitations below.

### 36.2 Alpha integration actually exercised

A single bounded deterministic scenario now runs the already implemented P_id/OpenDomain identity proof through the structural operation, SIR/0.2, backend capability binding, RuleProtocol/2.1, simulated execution, signed readback and lifecycle audit:

1. Replays the P_id identity proof and compositional proof certificate against the frozen OpenDomain scope/evidence context.
2. Admits a preserve-identity structural candidate without granting production execution authorization.
3. Compiles the candidate to SIR/0.2 with typed postcondition witnesses and a readback contract.
4. Independently validates the SIR and signed backend-preservation artifact.
5. Binds the P_id certificate digest, identity contract, scope, evidence snapshot and trust receipt into the RuleProtocol request; independently recompiles/verifies the protocol artifact.
6. Runs the lifecycle using explicitly simulated local providers and test-only Ed25519/HMAC keys; verifies signed execution/readback/compensation receipts and the persisted audit chain.

### 36.3 Evidence/proof reference correction

- A failed integration attempt exposed a category error: P_id receipt and compositional-certificate references are proof-artifact references, not EvidenceRecord identifiers. They must not be inserted into StructureSnapshot.evidence_refs or treated as verifiable evidence-graph record IDs.
- StructureSnapshot.evidence_refs now names the actual signed evidence records used by the identity proof. P_id receipt/certificate refs remain separately bound through the operation admission request and the signed P_id trust receipt/RuleProtocol binding.
- This preserves the distinction between source evidence, identity-proof artifacts and protocol trust receipts; it does not fabricate EvidenceGraph records to make invalid refs pass.

### 36.4 Adversarial and recovery scenarios

| Scenario | Verified terminal/retained state | Meaning |
|---|---|---|
| MATCH | VERIFIED_COMMITTED | All typed postconditions and signed readback evidence agree |
| MISMATCH | COMPENSATED | Proven semantic mismatch triggers signed compensation |
| UNKNOWN | READBACK_PENDING | Missing observation evidence cannot authorize commit or compensation |
| CONFLICT | READBACK_PENDING | Contradictory evidence cannot authorize commit or compensation |
| TIMEOUT_RECOVERED | VERIFIED_COMMITTED | Signed UNKNOWN execution outcome is reconciled idempotently before readback |
| TIMEOUT_UNRESOLVED | MANUAL_RECOVERY | Still-unknown reconciliation requires human review; readback is not attempted |

- The unresolved-execution path now persists and verifies the signed UNKNOWN reconciliation receipt and its digest before entering MANUAL_RECOVERY; the receipt is retained in the protocol transition audit evidence.
- Unknown/conflicting readback evidence is not coerced into FALSE or MATCH. The evidence resolver rejects the optimistic receipt and the lifecycle remains uncommitted at READBACK_PENDING.

### 36.5 Reproducible Alpha run bundle

The demo returns a versioned LCSE-NGM-ALPHA-RUN-BUNDLE/1.0 payload and a content digest; callers may supply bundle_path to write the exact JSON bundle. It includes:

- P_id identity binding, identity record/certificate payload and compositional proof certificate DAG;
- local scope and identity evidence snapshot used as replay inputs;
- canonical SIR/0.2 payload, SIR hash and validation result;
- backend capability/preservation artifact;
- RuleProtocol request/hash, P_id trust receipt and protocol projection;
- readback evidence snapshot/digest and observed-state hash when readback was attempted;
- complete protocol lifecycle record, ordered transition events, signed receipt evidence and audit-chain verification result.

Private/test signing keys are deliberately not exported. The bundle is a replay/audit artifact for the deterministic internal scenario, not a production credential package.

### 36.6 Remaining limits and next work

- Provider execution and observation remain simulated local adapters; no external service was invoked or modified. A live external provider and independently initiated external-state acquisition/readback are not implemented.
- Test-only HMAC/Ed25519 keys are not production trust roots. Provider/authority identity registries, KMS/HSM custody, key rotation/revocation, durable distributed outbox, crash-safe cross-system recovery, external WORM audit anchoring and production access-control approval remain open.
- The current SIR profile is single-output and scalar field-to-constant postconditions. Compound/set/relational/quantified expressions and multi-output witness coverage remain incomplete.
- Thirteen ecological relation kinds remain DECLARED_NOT_FORMALIZED; this finite, scoped proof does not establish universal open-world ontology discovery or universal domain completeness.
- Next engineering order: (1) freeze and harden SIR/0.2 schema/compiler semantics; (2) add multi-output and bounded compound/set/relational postconditions with independent proof certificates; (3) formalize environment derivation as the first ecological relation; (4) implement trusted provider/key registry and real provider sandbox/readback; (5) complete outbox/recovery, observability, load/fault/security/DR and deployment acceptance. Production GA remains a separate gate.


## 37. Real cryptographic local-proof source attestation and multi-hop closure fixture (2026-12-24)

### 37.1 Verified checkpoint

- Fully green code/test HEAD: 6ca2c0f6a69baf04b0b335c44e5126918787660e4c0f0b70e64878971fd176e6.
- CI run [51435468280](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51435468280):
  - Python 3.11/3.12/3.13: **768 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.

### 37.2 Corrected source-scope digest semantics

A real local-proof attestation exposed a digest-domain mismatch that had been hidden by fake source fixtures:

- OpenDomainScopeSnapshot.scope_digest identifies the committed OpenDomain snapshot.
- LocalScope.scope_digest identifies the projected proof/task scope; it is a different canonical object and may include the proof-target-contract reference.
- The local proof attestation must bind both correctly: the LocalScope digest is bound in the proof-reference binding and proof certificate; the OpenDomain snapshot is bound through open_domain_scope_snapshot_ref; and source_scope_snapshot.to_local_scope() must equal the proof scope.
- Removed the invalid equality requirement between the two different digest domains. No digest check was weakened: both digests, the snapshot reference and the exact projection equality remain verified.

### 37.3 Real cryptographic multi-hop test

Added a deterministic multi-hop trust-profile fixture that uses actual signed artifacts rather than permissive mock verifiers:

- A direct P_id participant proof backed by a real Ed25519 identity receipt, signed identity target contract and signed revocation snapshot.
- A three-level local proof source chain A → B → C. Each local source has its own ProofCertificateV2, HMAC-signed ProofTargetContract, immutable source OpenDomainScopeSnapshot, LocalScope projection and Ed25519-signed PASS revalidation receipt.
- The independent HMACReferenceTrustProfile verifies the direct P_id root and recursively verifies all local proof-source edges, target contracts, source-scope projections, receipt signatures and dependency closure.
- Negative cases verify rejection when the deepest local receipt signature is forged, the P_id receipt is revoked, or the terminal nested source attestation is omitted.
- Each historical source proof now has a distinct immutable source snapshot (including its own scoped assumptions and target contract); this avoids aliasing multiple projected scopes under one snapshot reference and prepares the fixture for ProofReplayInputBundle V6 hydration.

### 37.4 Boundary not yet closed

- This is real cryptographic source-chain verification in-process. It is not yet the complete ProofReplayInputBundle V6 → serialized canonical payload → isolated subprocess worker → independent replay decision path.
- The multi-hop test uses a bounded ENVIRONMENT_DERIVATION artifact shell to exercise proof-reference trust and closure; it does not formalize the environment-derivation relation semantics or establish ecological relation SATISFIED.
- Next: promote this cryptographic fixture into a fully valid ProofReplayInputBundle V6 with committed old/new scope snapshots, evidence/rule snapshots, typed ecological constraint/artifact, and trusted target contract; then run it through the isolated subprocess checker and verify exact bundle-digest echo, independent replay decision, and receipt persistence. Only after that close the first ecological relation semantic profile and enable its admission gate.


## 38. Ecological relation proof artifact V4 non-circular binding and admission-gate compatibility (2026-12-24)

### 38.1 Verified code/test checkpoint

- Verified code/test HEAD: `3af8353125f99cc199a048578f6eaac9228b5f43869142908f0bde197aa8356b`.
- CI run [51446494068](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51441649211) is fully green:
  - Python 3.11/3.12/3.13: **769 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.

### 38.2 V4 content-address and cycle boundary

- `lcse-ecological-relation-proof/4` omits the complete `scope_snapshot_digest` from the artifact body. The artifact remains bound to the immutable scope through its stable `scope_basis_digest`, while the ProofReplayInputBundle V6 separately carries and validates the committed full OpenDomain scope snapshot and its exact LocalScope projection.
- The V4 artifact is now the default schema emitted by `build_ecological_relation_proof_artifact`; V3 remains readable for compatibility.
- V4 validation rejects a non-empty full-scope digest on the artifact and rejects `scope_snapshot_digest` / `relation_scope_snapshot_digest` fields in the relation root, obligation nodes and proof-reference nodes. This prevents the cycle from being reintroduced through the certificate DAG even if the top-level artifact omits the field.
- The admission gate now accepts V3 and V4 artifacts. The independent worker trust-profile path already accepts both versions.
- Added a complete-DAG V4 test: it rebuilds all proof-node output digests without circular full-scope fields, rebinds proof-reference and obligation output digests, checks certificate and artifact content addresses, and validates the artifact against the relation constraint, evidence/rule snapshot bindings and target artifact digest. The V4 artifact also round-trips through the ProofReplayInputBundle V6 typed hydration path.
- Proof-DAG node identity is now globally unique across source-proof reference nodes and relation-constraint obligation nodes; the relation root cannot be reused as either. This implements the theory boundary between the relation ontology R, its R(Sn) proof obligations and the participant/source proof objects. Negative tests cover source/obligation node reuse and root reuse.
- Added an admission-gate path test proving a V4 artifact reaches semantic availability evaluation rather than being rejected as an unsupported schema. The expected result remains `INCONCLUSIVE / ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_FORMALIZED`; this test does not bypass semantic admission.
- Added a V6 `ProofReplayInputBundleBuilder` fixture that freezes a V4 ecological artifact alongside old/new committed scope snapshots, an actual plan/task, a proof certificate, typed evidence/rule snapshots and a signed target contract; the resulting canonical payload round-trips through `ProofReplayInputBundle.from_payload`. This is a builder/transport/hydration integration only: the test deliberately stubs the bundle's full semantic `validate()` so it does not yet prove that all ecological proof bindings and source attestations pass the independent worker.

### 38.3 Explicit limits

- The green run proves compatibility, artifact-level structural binding, V6 builder/transport/hydration and gate-path schema compatibility. It does not yet combine a fully validated V4 ProofReplayInputBundle V6, real P_id plus A→B→C local attestations, HMAC/Ed25519 trust-profile verification and isolated subprocess replay in one end-to-end test.
- The multi-hop trust-profile test uses real cryptographic P_id/local-source artifacts and now exercises artifact schema V4, but it still passes a lightweight bundle-shaped fixture directly to the trust-profile verifier rather than a canonical V6 payload through the subprocess worker.
- Environment derivation is not formalized: its relation obligation profile is not yet a semantic proof definition, and the admission gate must continue to reject it as `RELATION_SEMANTICS_NOT_FORMALIZED`. No ecological relation is promoted to `SATISFIED`.
- V4 does not expand finite proof into universal open-world ontology discovery. Scope, candidate language, evidence/rule snapshots, trust authorities and resource bounds remain explicit.

### 38.4 Immediate next engineering order

1. Build a complete canonical ProofReplayInputBundle V6 fixture for the V4 environment-derivation artifact, with committed old/new OpenDomain scope snapshots, exact LocalScope projections, typed ecological constraint, target contract, relation certificate DAG, evidence/rule artifacts, direct P_id attestation and the bounded A→B→C local proof-source chain.
2. Hydrate the serialized canonical payload in an isolated subprocess worker using a pinned trust profile; verify exact bundle-digest echo, independent PASS/FAIL/INCONCLUSIVE decision and tamper rejection for missing nested source, forged terminal receipt, revoked P_id, altered target contract and circular scope binding.
3. Only after that integrated replay gate is green, formalize the first relation semantics from the theory's environment-derivation passages: define necessary/sufficient predicates, scope, non-circularity, evidence, rule authority, proof obligations and four-valued outcomes. Do not use precondition readiness as relation proof.
4. Exercise the full durable admission/recovery path with the V4 artifact. The relation remains blocked until semantic availability is formally approved.
5. Keep production provider/KMS/HSM/PKI, outbox, WORM audit, security/fault/load/DR and deployment acceptance as separate M5/M6 gates.


### 38.5 Theory-source alignment correction

- The source text was re-read directly for the first relation profile. Environment derivation's definition and three hard boundaries are on printed pp. 658–659. The common ecological-relation rules and Core Axiom 10 are on printed pp. 691–693 (not pp. 688–692; pp. 688–690 concern logic-protocol switching). RuleProtocol's REL-01 environment-derivation rule and schema/formal-constraint examples are on printed pp. 1832–1834.
- The semantic implementation must preserve the source's distinctions: already-established participants only; all logic-layer/precision/limiting-standard/application-range/time/rank parameters explicit; relation R distinct from each participant's P(S); relation constraint group R(Sn) distinct from relation ontology R; no circular derivation of relation constraints from the relation's own definition; dual-direction and dual-dimension double-negation review; each relation constraint must be necessary and non-substitutable; temporal and hierarchy constraints remain explicit.
- Engineering interpretation must be scope-bounded and evidence-aware: the source's necessity claims become explicit, independently checkable proof obligations within a declared scope and formal language. A finite witness does not establish universal open-world completeness; unknown/conflict remain non-PASS.


## 39. Isolated worker asymmetric source-proof trust profile support (2026-12-24)

### 39.1 Verified checkpoint

- Code/test HEAD: `46e127f01f173aac89f795a7d253a823378934f4c9cc3014166aad699d769766`.
- CI run [51450304841](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51450304841) completed successfully:
  - Python 3.11/3.12/3.13: **772 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: passed.

### 39.2 Worker trust-profile correction

- Fixed the source-proof revalidation verifier parser's unreachable optional `checker_version` branch. Both legacy HMAC configuration shapes (with or without the checker-version pin) are now accepted exactly and remain fail-closed on unknown fields.
- Added public-key-only Ed25519 proof-revalidation trust configuration (`algorithm=ED25519`, `public_key_b64`) alongside legacy HMAC-SHA256 reference keys. The worker never receives the Ed25519 private signing key.
- Regression coverage signs and verifies a local source replay receipt with both HMAC and Ed25519, pins signer/checker/checker-version identity, and rejects a forged Ed25519 signature.
- This makes the isolated worker capable of verifying the asymmetric local-source receipts used by the real P_id + A→B→C trust-profile fixture. It does not itself prove a complete V6 bundle through the subprocess boundary.

### 39.3 Next closure gate remains unchanged

- Build one fully valid canonical ProofReplayInputBundle V6 containing the actual V4 ecological artifact, real signed P_id identity receipt/revocation evidence, and the transitive A→B→C local proof-source attestations.
- Serialize and hydrate the exact canonical payload in the isolated worker; verify exact bundle-digest echo, independent decision, and tamper rejection (missing leaf, forged terminal receipt, revoked P_id, target-contract substitution and scope/cycle substitution).
- Keep environment-derivation relation semantics blocked until a separate theory-aligned semantic profile and independent proof obligations are formally implemented. This transport/attestation work must not promote the relation to SATISFIED.


## 40. V6 maximum bundle transport-budget alignment (2026-12-24)

### 40.1 Verified checkpoint

- Code/test HEAD: `90d5f40fc1016b1c41e5256b4b8a56bbdc26c544565b9cd342e8e6a59769e306`.
- CI run [51451430981](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51451430981) fully green:
  - Python 3.11/3.12/3.13: **773 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.

### 40.2 Transport budget mismatch closed

- Audit found that `ProofReplayInputBundle` allowed a canonical payload up to 32 MiB, while the subprocess adapter defaulted to 8 MiB (and capped configuration at 16 MiB), and the worker request frame was capped at 32 MiB without envelope allowance. A valid large V6 bundle could therefore be rejected before replay.
- The subprocess adapter now defaults to and accepts up to `MAX_PROOF_REPLAY_BUNDLE_BYTES + 64 KiB`; the worker applies the identical request ceiling. The bounded allowance is for the JSON protocol envelope, not additional bundle content.
- Regression test verifies the parent adapter accepts the full configured maximum and rejects a value above it. Existing end-to-end worker/subprocess tests and PostgreSQL integration pass.
- This closes a transport-cap consistency defect; it does not yet prove a 32 MiB stress test or the real V4 + P_id + A→B→C V6 closure through subprocess.

### 40.3 Next exact checkpoint

1. Build a fully semantically valid canonical V6 fixture combining the real V4 ecological artifact, direct signed P_id identity/revocation evidence, and recursively attested A→B→C local proof-source chain.
2. Ensure all source proof tasks are members of the exact bundle plan, all source snapshots project to their own LocalScopes, and every rule/evidence/target authority is present in the pinned trust profile.
3. Execute canonical payload hydration and independent replay through the actual `proof_checker_worker` subprocess adapter. Verify digest echo, trusted decision, and tamper rejection for missing leaf, forged receipt, revoked P_id, substituted target contract and circular scope binding.
4. Do not promote environment derivation to FORMALIZED/SATISFIED as a side effect of proof transport. Its semantic profile remains a separate theory-aligned gate.


## 41. P_id identity-scope and V4 relation-basis target-contract cycle correction (2026-12-24)

### 41.1 Verified checkpoint

- Code/test HEAD: `996cbd49035676062f994813e188e3d813b92f6d823f77192f47a7aa9290c043`.
- CI run [51452525918](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51452525918) fully green:
  - Python 3.11/3.12/3.13: **774 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.

### 41.2 Root-cause correction

- The V6 builder's relation target contract changes `target_contract_ref` and the `parameter_digests["target_contract"]` entry. The previous `relation_basis_digest` removed the target-contract ref but retained its parameter digest, so the supposedly stable relation basis still changed when the consuming relation contract changed.
- The previous `to_identity_local_scope` also retained that parameter digest, contrary to its stated non-circular role: P_id is a prerequisite for the relation/task target contract and must not be invalidated by the contract that consumes its receipt.
- Both projections now exclude the `target_contract` parameter digest. The complete `scope_digest` still binds the actual target-contract ref, parameter digest, relation constraints and all scope assumptions; changes to those full-scope inputs remain visible and still invalidate the relevant scope proof.
- Regression tests verify: target-contract-only changes preserve the P_id identity scope and relation basis; the complete scope digest changes; a separate assumption expansion still changes the relation basis. The V6 builder test now explicitly distinguishes target-contract cycle exclusion from genuine assumption-scope changes.
- This is a prerequisite for constructing a fully validated V4/V6 bundle. It does not close that bundle's full source-attestation/subprocess path.

### 41.3 Next exact task

Resume at the V6 full-validation fixture, not at general scope redesign: produce two real participant P_id identity records on the stable identity scope; construct the V4 relation certificate/artifact and signed relation target contract; include the real A→B→C local proof-source attestation closure and all rule/evidence artifacts; then validate and replay the canonical V6 payload through the isolated subprocess. The current builder test still stubs `ProofReplayInputBundle.validate`, and the multi-hop cryptographic fixture still runs in-process.


## 42. P_id relation semantic-anchor fixture correction and green CI (2026-12-24)

### 42.1 Verified engineering checkpoint

- Active continuation branch: `research/ngm-p-id-relation-scope-anchor-2026-12-24`.
- Code/test HEAD: `fc7ee52427b0ed53affbe90cdca57b57282bc0d942755ea9f18fd14eaf059950`.
- Parent/base checkpoint: `3bde7fa952a97107a71446776b18d6365a15b14c915b8ea12039144fab8e293d`.
- CI run [51469858720](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51469858720) fully green:
  - Python 3.11/3.12/3.13: **775 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
  - Source compilation and JSON schema syntax checks passed.
- The earlier CI failure `ECOLOGICAL_RELATION_CONSTRAINT_RELATION_OUT_OF_SCOPE` is resolved on this continuation branch. No validation rule was weakened and no scope check was bypassed.

### 42.2 Exact cause and minimal correction

- The regression fixture `test_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding` initially inserted semantic binding `relation:environment-derivation:p-id-scope-test`.
- Later in that same fixture, it created the V4 relation artifact, relation target contract and relation constraint using `relation:environment-derivation:two-p-id-artifact`.
- `OpenDomainScopeSnapshot.validate()` correctly requires every relation constraint's `relation_ref` to exist in the anchored semantic domain. The fixture had two different relation identities, so the correct fail-closed result was `RELATION_CONSTRAINT_RELATION_OUT_OF_SCOPE`.
- The fix aligns the initial semantic-domain anchor with the later artifact/constraint/target-contract relation reference. It changes one fixture string only; it does not change production source code, relation semantics, P_id identity scope, proof validation, or scope enforcement.
- Verification is a complete GitHub Actions run, not a local test claim: all three Python versions and PostgreSQL 16 passed.

### 42.3 Exact remaining continuation task

Resume at the already identified V6 integration gap; do not repeat the relation-scope correction or redesign the P_id scope model.

1. Combine the real Ed25519 P_id receipt/identity contract/revocation snapshot and A→B→C local proof-source attestation closure with one actual V4 `EcologicalRelationProofArtifact`, actual relation constraint and signed target contract.
2. Build a fully valid `ProofReplayInputBundle` V6 using real evidence/rule/scope stores and rule artifacts. Remove semantic validation stubs from the integration path; require `bundle.validate() == ()` before serialization.
3. Require canonical `to_payload()` → `from_payload()` equality and exact bundle digest preservation.
4. Run that exact V6 payload through `SubprocessIndependentProofChecker.check_with_bundle` and the isolated `proof_checker_worker` using a separately pinned trust-profile file.
5. Verify worker decision and exact digest echo; negative cases must reject altered P_id receipt/contract/revocation, each A/B/C certificate or parent edge, scope/target binding, trust root, missing/orphan/cyclic source, and bundle digest.
6. Only after this closure is green, continue Alpha acceptance gaps and deployment packaging.

### 42.4 Claim boundary

This correction resolves the previously failing test and restores a green research-kernel CI matrix. It does **not** close the full V6 ecological proof-source subprocess path. Environment derivation and all thirteen ecological relation kinds remain `DECLARED_NOT_FORMALIZED`; no relation is to be promoted to `SATISFIED`. The branch remains an unmerged Research Kernel / Engineering Candidate, not an Alpha release or Production GA.


## 43. V6 subprocess transport schema pin and relation-scope negative regression (2026-12-24)

### 43.1 Verified code/test checkpoint

- Code/test HEAD: `6880c103c7dc2dc88ab8c049b4cbd19efcf3cc36bfb6e1b38417e9540d076679`.
- CI run [51470803643](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51470803643) fully green:
  - Python 3.11/3.12/3.13: **775 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
  - compileall and JSON schema syntax validation passed.

### 43.2 Subprocess protocol hardening

- `SubprocessIndependentProofChecker.check_with_bundle()` now rejects any in-memory bundle whose schema is not exactly `lcse-proof-replay-input/6`.
- The lower-level `check(..., input_bundle=...)` path enforces the same V6 requirement, so callers cannot bypass the public wrapper.
- Immediately before writing stdin, the adapter also checks the serialized `to_payload()` object is a mapping whose `schema_version` is exactly V6. A mismatch between the in-memory schema marker and serialized payload is rejected with `CHECKER_PROCESS_INPUT_BUNDLE_SCHEMA_UNSUPPORTED`.
- Tests cover legacy V1 rejection, in-memory/serialized schema disagreement, valid V6 envelope transport and exact bundle-digest echo. This closes a protocol downgrade/adapter-boundary gap: the previous generic adapter could transport a mock V1 payload under the V6 envelope and defer rejection to the worker.
- This is transport-schema hardening only. Test doubles still do not substitute for a fully validated real V6 ecological bundle.

### 43.3 Relation-scope fail-closed regression

- The two-participant P_id fixture now explicitly tests both sides: the correctly anchored relation reference validates, while changing the semantic-domain relation reference away from the constraint/artifact reference returns `ECOLOGICAL_RELATION_CONSTRAINT_RELATION_OUT_OF_SCOPE`.
- This confirms the earlier correction aligned the fixture rather than weakening the semantic-domain scope gate.

### 43.4 Next exact task remains unchanged

Build one complete, non-mocked V6 ecological replay fixture combining two real participant P_id receipts/contracts, signed revocation snapshot, actual V4 relation artifact/constraint/target contract, A→B→C local proof-source certificates and signed revalidation receipts, real scope/evidence/rule snapshots and all required rule artifacts. Require `bundle.validate() == ()`, canonical payload roundtrip, then invoke the actual worker via the subprocess adapter with an independently pinned trust-profile file. Verify exact digest echo and independent decision plus adversarial tamper/revocation/missing/orphan/cycle/tenant/scope/target/trust-root negatives.

The complete V6 ecological multi-hop subprocess E2E is still **NOT CLOSED**. Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; no relation is to be promoted to `SATISFIED`. Alpha and Production GA acceptance remain open.


## 44. Remove V6 builder validation bypass from ecological artifact fixture (2026-12-24)

### 44.1 Verified checkpoint

- Code/test commit: `388a952e76b9fe2a8dd40d30a438e925ec27c9b2c1d4393f6579fc1bc8957cef`.
- CI run [51474261181](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51474261181) fully green:
  - Python 3.11/3.12/3.13: **775 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.

### 44.2 Test-integrity correction

- The earlier test `test_proof_replay_bundle_v6_builder_roundtrips_v4_ecological_artifact` monkeypatched `ProofReplayInputBundle.validate` to return an empty issue set. Its fixture contained placeholder P_id source bindings, no real participant receipts/attestations, and no matching relation constraint in the scope snapshot.
- That test could demonstrate hydration mechanics only; it could not establish that the builder produced a valid ecological V6 replay bundle. Its previous name and roundtrip assertion overstated the evidence.
- Removed the validation monkeypatch and converted the test into an explicit fail-closed assertion: the builder must reject this unattested V4 artifact rather than serialize it as replayable.
- No production source code or acceptance rule was relaxed. The existing non-ecological V6 builder/roundtrip and subprocess integration tests remain separate evidence for their own paths.

### 44.3 Next exact task

The real V6 ecological integration remains the critical unfinished item. Extend the existing real two-participant P_id fixture and real A→B→C local source fixture into one integrated artifact/attestation set; construct the actual V4 relation certificate, target contract, constraint, snapshots and rule artifacts; pass the complete set through `ProofReplayInputBundleBuilder.build(..., ecological_proof_reference_attestations=...)` without monkeypatches; require `bundle.validate() == ()`, canonical roundtrip and exact digest; then run the real `proof_checker_worker` subprocess with a separately pinned trust-profile file. Include signed receipt/revocation and source-edge tamper negatives. Preserve UNKNOWN/INCONCLUSIVE for any ecological relation whose semantics are not independently formalized.

### 44.4 Claim boundary

The verified achievement is test-integrity hardening: incomplete V4 ecological fixtures can no longer bypass V6 semantic validation. This does not close the complete V6 multi-hop subprocess path. Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; Alpha and Production GA remain open.


## 45. Two real participant P_id receipts verified together against one V4 relation artifact (2026-12-24)

### 45.1 Code checkpoint and test scope

- Active V6 integration branch: `research/ngm-v6-real-pid-closure-2026-12-24`.
- Code/test base: `aeefa2a5b5c976826c703afcba52d1ceb996f2536e367284789715533230dba6`.
- The local-source fixture helpers now accept explicit source-reference rule refs and local root rule refs, allowing later composition with distinct versioned rule artifacts without changing existing fixture defaults.
- The real two-participant P_id test now builds two signed P_id receipt/identity-contract bindings, one signed revocation snapshot, and two direct `EcologicalProofReferenceAttestation` records under the same actual V4 relation artifact. A pinned in-process trust-profile verifier validates the complete direct-source set.
- Negative tests reject a forged participant receipt signature, a signed revocation snapshot that revokes the exact bound participant receipt, and omission of one of the two direct attestations.
- This closes a combined in-process two-participant P_id/V4-artifact trust check. It does not yet combine A→B→C local sources with those two participants in one artifact, nor does it run this fixture through a fully validated V6 bundle/subprocess.

### 45.2 Exact next integration task

Continue the same fixture toward one fully validated V6 bundle: add the A→B→C local proof-source closure as another typed direct/nested source set, ensure relation certificate/obligation nodes consume the direct source nodes, freeze actual evidence/rule/scope snapshots and all rule artifacts, then build through `ProofReplayInputBundleBuilder` without validation stubs. Require `bundle.validate() == ()`, canonical payload roundtrip, and actual `proof_checker_worker` subprocess execution under a separate pinned trust-profile file. The worker may return INCONCLUSIVE when the ecological proof-reference rule semantics are not formally approved, but it must still verify the real source signatures and echo the exact bundle digest.

### 45.3 Claim boundary

The current added test is in-process and is not evidence of full V6 subprocess closure. Do not claim ecological relation SATISFIED, Alpha, or Production GA. Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`.


## 46. Two-participant P_id/V4 in-process source verification — green CI checkpoint (2026-12-24)

### 46.1 Verified checkpoint

- Active integration branch: `research/ngm-v6-real-pid-closure-2026-12-24`.
- Code/test HEAD: `5ddfe2d1a70e275b538d1548c12526aff0609d5c32a975733ca773cd081dd375`.
- CI run [51475255202](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51475255202) fully green:
  - Python 3.11/3.12/3.13: **775 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
  - compileall and JSON schema syntax validation passed.

### 46.2 Test result and correction

- The new two-participant V4 source-verification test initially failed because the fixture unpacked its identity-contract verifier as `_contract_verifier`, while the new trust-profile map referred to `contract_verifier`. The test now uses the actual fixture verifier object.
- The final run confirms both participant P_id attestations are accepted together by the in-process trust profile, while a forged receipt signature, revocation of the exact referenced receipt, and omission of one direct attestation are rejected.
- The run also confirms the local proof-source fixture helper parameterization and removal of the earlier V6 validation monkeypatch remain green.

### 46.3 Exact continuation gate

The next task remains the single end-to-end V6 ecological bundle. The current two-participant P_id/V4 verification is still in-process; the A→B→C local chain is still covered by a separate in-process fixture. They have not yet been composed into one V4 artifact/source closure, one fully validated V6 bundle, and one actual isolated subprocess replay. Continue from this code/test HEAD; do not repeat the test-integrity fix or the two-participant P_id verification.

### 46.4 Claim boundary

No complete V6 ecological subprocess closure, Alpha deployment, or Production GA is claimed. Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; no relation is promoted to `SATISFIED`.


## 47. Two P_id roots plus A→B→C cryptographic source closure in one in-process graph (2026-12-24)

### 47.1 Verified checkpoint

- Active branch: `research/ngm-v6-real-pid-closure-2026-12-24`.
- Code/test HEAD: `38a3eec0c3b91586dcbc0ff2818814613ffb776fbd45ff6647d23f469f356afe`.
- CI run [51475618016](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51475618016) fully green:
  - Python 3.11/3.12/3.13: **775 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
  - compileall and JSON schema syntax validation passed.

### 47.2 Combined source-closure test

- Extended the real multi-hop cryptographic fixture to issue two distinct participant P_id receipts/contracts under one identity scope, rather than one.
- The same attestation graph now contains both direct P_id receipt roots plus direct local proof A, nested proof B under A, and nested proof C under B.
- A pinned in-process trust profile verifies both P_id receipt/contract signatures, the signed revocation snapshot, each local source target contract, each Ed25519 revalidation receipt, exact parent-child certificate-node consumption, and the complete reachable A→B→C closure.
- Negative tests continue to reject a forged C revalidation receipt, revocation of the participant P_id receipt, and omission of the C leaf.
- **Important representation boundary:** this combined test uses an artifact-shaped `SimpleNamespace` for the profile traversal fixture. It is not yet the actual `EcologicalRelationProofArtifact` V4 instance, and it is not a V6 bundle or subprocess run. The separate two-participant test still exercises the actual V4 artifact's validation and direct P_id bindings.

### 47.3 Next exact task

Replace the artifact-shaped combined fixture with the actual V4 relation artifact and its relation certificate/obligation nodes, while preserving the now-tested two-P_id + A→B→C cryptographic closure. Then freeze actual scope/evidence/rule snapshots and all rule artifacts, construct a V6 bundle without monkeypatches, require `bundle.validate() == ()`, canonical roundtrip and exact digest preservation, and invoke the real isolated worker with a separately pinned trust-profile file. The worker may be INCONCLUSIVE where ecological rule semantics are not formally approved, but must still independently verify all configured source signatures and return the exact input bundle digest.

### 47.4 Claim boundary

This is an integrated in-process source-closure test, not complete V6 subprocess closure. Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; no relation is promoted to `SATISFIED`. Alpha and Production GA remain open.


## 48. Actual V4 artifact with two P_id roots and A→B→C source closure (2026-12-24)

### 48.1 Verified checkpoint

- Active branch: `research/ngm-v6-real-pid-closure-2026-12-24`.
- Code/test HEAD: `52faefa3d51701e76aa2ac1a3167ce502412982ea1cbea76b96e801bf36c3bf9`.
- CI run [51476372014](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51476372014) fully green:
  - Python 3.11/3.12/3.13: **775 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
  - compileall and JSON schema syntax validation passed.

### 48.2 Integrated actual V4 source graph

- The actual `EcologicalRelationProofArtifact` V4 test now binds two real P_id participant proof references plus direct local proof A.
- The relation certificate contains typed proof-reference nodes for both P_id receipts and local A; separate obligation nodes consume the P_id roots and local A respectively; the relation root consumes both obligations.
- The V4 artifact, relation constraint and signed relation target contract share the exact required proof-reference set. Scope basis remains non-circular while the full relation scope binds the signed target contract and relation constraint.
- The actual V4 artifact is validated against the relation certificate, relation constraint, scope snapshot, evidence/rule snapshot digests and signed target contract.
- The same artifact's direct attestations now include both signed P_id receipts and local A, with B nested under A and C nested under B. The in-process pinned trust profile verifies the two P_id contracts/receipts/revocation and the local source target contracts/revalidation receipts and certificate-node edge consumption.
- Negative cases reject relation-ref scope mismatch, forged P_id receipt, revoked P_id receipt, forged C revalidation receipt and missing C leaf.

### 48.3 Remaining V6 gap

This is now an actual V4 artifact plus an in-process complete two-P_id/A→B→C source closure. It is **not yet** a fully validated V6 `ProofReplayInputBundle`, canonical bundle roundtrip or subprocess worker replay. The current test still uses a compact fixture snapshot for rule/evidence validation; all source and relation certificate rule artifacts have not yet been frozen into the actual bundle builder path.

Next: supply the full real evidence/rule/scope snapshots and every rule artifact for the relation certificate and A/B/C certificates; create the root revalidation plan/task/proof; build V6 with the attestation set and no validation monkeypatch; require `bundle.validate() == ()`, canonical payload roundtrip and exact digest; then invoke the actual isolated worker with a separately pinned trust-profile file. Expect INCONCLUSIVE where ecological proof-reference semantics are not approved, but require actual cryptographic source verification and exact digest echo.

### 48.4 Claim boundary

The V4 graph and in-process cryptographic closure are verified. Full V6 subprocess closure, Alpha and Production GA are not complete. Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; no relation is promoted to `SATISFIED`.


## 49. Full V6 two-P_id + A→B→C bundle validation, canonical roundtrip and subprocess replay (2026-12-24)

### 49.1 Verified engineering checkpoint

- Active branch: `research/ngm-v6-real-pid-closure-2026-12-24`.
- Code/test HEAD: `021ac0f8666e60c7d2b89326f71fdc6b32308fd909daecc482f13a1cd7b5d9bd`.
- CI run [51479761990](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51479761990) fully green:
  - Python 3.11/3.12/3.13: **775 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
  - compileall and JSON schema syntax validation passed.

### 49.2 Actual V6 bundle is now constructed and validated

The actual V4 relation artifact/certificate/constraint/signed target contract now travels through the real V6 builder with:
- two real P_id participant receipts, identity contracts and a signed revocation snapshot;
- direct local proof A, nested local proof B, nested local proof C;
- actual source target contracts and signed Ed25519 source revalidation receipts;
- actual old/new OpenDomainScopeSnapshot objects, including the V4 relation constraint;
- actual EvidenceStoreSnapshot projection;
- actual RuleStoreSnapshot, signed publication receipts and every rule artifact used by the relation and A/B/C certificates;
- one root relation proof and a single revalidation plan containing the root and A/B/C tasks.

The test uses `ProofReplayInputBundleBuilder` with no `validate` monkeypatch. It requires `bundle.validate() == ()`, V6 schema, `ProofReplayInputBundle.from_payload(bundle.to_payload())`, canonical payload equality and exact bundle digest preservation.

### 49.3 Actual isolated subprocess worker replay

The canonical V6 payload is sent through `SubprocessIndependentProofChecker` to the actual `lcse_nextgen.proof_checker_worker` process using a separately pinned trust-profile file with restrictive file permissions.

The worker returns **INCONCLUSIVE**, not PASS, because the trust profile deliberately does not approve ecological proof-reference rule semantics. Before returning INCONCLUSIVE, the worker verifies:
- the signed root relation target contract;
- every RuleProtocol publication receipt in the rule snapshot;
- both P_id identity contract/receipt signatures and the signed revocation snapshot;
- local A/B/C target contracts and Ed25519 revalidation receipts;
- the exact bounded transitive source-closure graph.

The subprocess response must echo the exact V6 input bundle digest. Negative subprocess cases alter the referenced P_id receipt signature and the C-leaf revalidation receipt signature; both bundles remain structurally valid but the independent worker returns FAIL with the corresponding exact input digest.

### 49.4 Additional implementation correction

- V6 hydration now explicitly restores `OpenDomainScopeSnapshot.relation_constraints` as typed `EcologicalRelationConstraint` objects. Without this, canonical JSON roundtrip left relation constraints as raw dictionaries and invalidated the hydrated V4 scope/artifact bindings.
- Worker ecological preflight now verifies root target-contract and rule-publication signatures before an unapproved ecological semantic profile can force INCONCLUSIVE. If required trust adapters are absent, it remains INCONCLUSIVE rather than attempting a generic PASS.

### 49.5 Remaining gates

This closes the previously missing real V6 + two-P_id + A→B→C + isolated subprocess integration path at the reference-worker level. It does **not** approve the ecological relation semantics themselves, and the worker's INCONCLUSIVE result is intentional. Remaining work:
1. formally approve/freeze proof-reference and ecological obligation semantics with falsifiers, scope/rank/time/precision rules and four-valued unknown/conflict handling;
2. test adversarial root target-contract and rule-publication receipt tampering in the subprocess;
3. harden process isolation beyond POSIX rlimits (network/filesystem/syscall isolation, UID/GID, cgroups/seccomp);
4. close P(S) + OpenDomainPipeline durable transaction/revalidation/readback integration;
5. complete Alpha packaging/deployment acceptance, then production operational/security/load gates.

The subprocess adapter is not a complete OS sandbox. This branch remains an Engineering Candidate, not Alpha or Production GA. No ecological relation is promoted to `SATISFIED` solely by this integration test.


## 50. Subprocess trust-envelope negative cases and verified checkpoint (2026-12-24)

- Code/test HEAD: `b2974b8bc0016ee3d9a8a6b470cc6868c50f6b023ffcd7fdd3b1a86268061e68`.
- CI run [51480091731](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51480091731) fully green:
  - Python 3.11/3.12/3.13: **775 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
  - compileall and JSON schema syntax validation passed.
- Added subprocess negative coverage for a structurally valid V6 bundle whose root relation target-contract signature is altered: worker returns FAIL and echoes the altered bundle's exact digest.
- Added a wrong rule-authority trust-root subprocess case: the valid bundle is rejected with FAIL when the independently pinned rule-authority key cannot verify the RuleProtocol publication receipts.
- Existing subprocess negatives continue to reject forged P_id receipt and forged C-leaf revalidation receipt.
- This confirms the worker checks root target-contract and rule-publication trust before returning semantic-profile INCONCLUSIVE. Ecological proof-reference semantics remain intentionally unapproved; no PASS is claimed.


## 51. Durable OpenDomain → proof-revalidation enqueue and crash recovery (2026-12-24)

- Code/test HEAD: `11f34c5561ee4eee841f0560417b86bb428169c72f55c2501abe86edddb251ff`.
- CI run [51482888632](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51482888632) fully green:
  - Python 3.11/3.12/3.13: **777 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
- OpenDomain now receives a durable `PostgresProofRevalidationStore` in the PostgreSQL runtime composition. The run journal gains the explicit `REVALIDATION_ENQUEUED` state and migration 047.
- The scope saga records the committed scope digest plus deterministic proof-plan ID/digest in `SCOPE_COMMITTED`, idempotently registers the exact plan and immutable proof set in the proof-revalidation store, advances to `REVALIDATION_ENQUEUED`, then to `COMPLETED`.
- Recovery from `SCOPE_PLANNED`, `SCOPE_COMMITTED`, and `REVALIDATION_ENQUEUED` rebuilds the plan from the frozen plan timestamp and immutable proof history, repeats `register_plan` idempotently, and completes the journal. The P_id-revalidation branch likewise records its plan digest and replays registration after journal recovery.
- This is a durable journal/outbox-style saga across the run ledger and revalidation task store; it is not a cross-database atomic transaction. Idempotency and immutable plan/proof bindings make the handoff replay-safe.

## 52. Revalidation outcome projection back into active P(S)/OpenDomain proof lineage (2026-12-24)

- Added exact-scope `list_outcomes_for_scope(scope_id, scope_digest)` to SQLite and PostgreSQL proof-revalidation stores.
- Before a later scope expansion, OpenDomain overlays completed outcomes for the exact current scope:
  - PASS: records the new proof idempotently in the local-scope ledger and replaces the historical proof in the active proof set;
  - FAIL: excludes the failed historical proof from the active proof set while preserving its immutable audit history;
  - INCONCLUSIVE: preserves the historical proof as unresolved and does not project a false success.
- The same overlay is used during recovery. Existing new proofs are checked for immutable equality; a missing proof can only be projected while the local-scope head still matches the proof's scope, otherwise the pipeline fails closed.
- Tests cover exact-scope filtering and PASS/FAIL/INCONCLUSIVE projection; PostgreSQL store lookup and the existing full OpenDomain journal/recovery integration pass.
- This closes the previously missing local-proof revalidation feedback loop into subsequent P(S)/OpenDomain scope processing. It does not complete automatic P_id identity re-reduction, ecological relation semantic approval, external operation execution/readback, or production isolation. No relation is promoted to SATISFIED by this lifecycle alone.


## 53. OpenDomain → SIR/RuleProtocol handoff integration test and fixture hardening (2026-12-24)

### Verified code/test checkpoint

- Code/test HEAD: `0d4b571970c966dab471158964d83b4b1a1a14264e34b52eec6573d607ead616`.
- CI run [51586494882](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51586494882) fully green:
  - Python 3.11/3.12/3.13: **782 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
  - compileall and JSON schema checks passed.

### Handoff path exercised

- Added an integration test for `OpenDomainProtocolHandoffService`: an admitted candidate and a `LOCKED_WITHIN_SCOPE` OpenDomain result carry a P_id proof/receipt binding; the bridge checks candidate digest and scope binding, loads the identity record, verifies the Ed25519 P_id receipt and signed revocation snapshot, checks the evidence snapshot, compiles SIR/0.2 to the signed backend profile and RuleProtocol 2.2 artifact, and delegates the exact protocol/SIR pair to the injected protocol runtime.
- The test verifies the resulting SIR and RuleProtocol hashes, receipt/certificate references, and that the runtime receives the same SIR object.
- Test fixture corrections: derive tenant identity from the trusted protocol scope context (not a nonexistent SIR anchor field); make the reusable P_id receipt/revocation fixture honor its explicit tenant and supplied validation time. The test now uses the same frozen instant as its signed SIR/evidence/plan-context fixtures. No production validation logic was changed to accommodate the test.
- CI history includes intermediate red runs while correcting the fixture's tenant and clock binding; the final run above is green.

### Claim boundary

This test exercises the handoff service with synthetic candidate/identity stores, signed test keys, and a recording protocol-runtime stub. It proves the bridge's admission-to-SIR/RuleProtocol handoff contract, not a PostgreSQL-backed bridge deployment, real authorization decision, external provider side effect, authoritative provider readback, or full lifecycle completion. The separate Alpha demo still uses `SIMULATED_TEST_ADAPTER` and explicitly performs no external side effects.

### Next engineering continuation

1. Add adversarial bridge negatives for tenant mismatch, stale/revoked identity receipt, candidate digest drift, scope digest drift, and backend/protocol trust failure; assert the runtime is never called.
2. Compose the bridge with `create_postgres_protocol_runtime` and the authenticated PostgreSQL OpenDomain application boundary; verify durable request/SIR snapshot persistence and recovery.
3. Close the still-open P_id contract renewal boundary: new scope requires a newly signed, authority-approved target contract before reducer execution; do not silently clone or self-issue a contract when object/semantic language changes.
4. Connect typed P_task/P_exec constraints and SIR readback contracts to authorization, provider fencing, idempotent dispatch, independent postcondition evidence and authoritative readback.
5. Proceed to deterministic Alpha package/deployment gates only after the above end-to-end path and sandbox acceptance are demonstrable.


## 54. OpenDomain handoff refusal-before-runtime adversarial cases (2026-12-24)

- Test-only commit: `095cc7da18d152dc1bc1269b3a0b2c010db60a4e0eeaaaff8457c1d81d5c9fc8`.
- Added negative cases to the bridge integration test for (a) candidate payload/digest drift against the SIR source map, (b) P_id binding scope digest drift, and (c) an identity record whose tenant differs from the signed receipt tenant.
- Each case asserts that `OpenDomainProtocolHandoffService.handoff` raises a fail-closed error and the recording protocol runtime call count does not increase. This directly tests the no-handoff-before-trust-check property.
- The last completed full-green CI remains run `51586494882` at code/test HEAD `0d4b571...` (782 passed / 3 skipped on Python 3.11/3.12/3.13; PostgreSQL 16 69 passed). CI run `51586893403` for the new negative cases is queued behind a prior same-branch run that has not reported completion; do not claim the new cases green until a completed run is observed.
- No production source changed in this increment. Next: complete CI, then add stale/revoked receipt and backend-signature negatives before PostgreSQL runtime composition.


## 55. Revoked P_id and bridge refusal-before-runtime suite verified (2026-12-24)

### Verified checkpoint

- Active continuation branch: `research/ngm-v6-handoff-integration-2026-12-24`.
- Code/test HEAD: `eee0af4aca22211baea15b9d68ca92d4fd19099d9ba896d9746079ec2b161168`.
- CI run [51587725222](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51587725222) fully green:
  - Python 3.11/3.12/3.13: **782 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
  - compileall and JSON schema checks passed.

### Bridge adversarial coverage

The OpenDomain→SIR/RuleProtocol bridge integration test now verifies fail-closed refusal before protocol runtime invocation for:
1. candidate payload digest drift against the SIR source-map binding;
2. P_id identity binding scope-digest drift;
3. identity record tenant mismatch against its signed receipt;
4. a validly signed P_id receipt that appears in the signed revocation snapshot.

Each refusal asserts that the recording protocol runtime call count remains unchanged. The revocation case reaches the actual RuleProtocol P_id trust verifier and fails with `RULE_PROTOCOL_P_ID_TRUST_RECEIPT_INVALID`. The positive path continues to verify Ed25519 receipt/revocation/evidence binding, signed backend resolution, SIR/0.2 lowering and RuleProtocol 2.2 compilation.

### Claim boundary and next work

These are test-store and recording-runtime bridge tests. They do not yet prove PostgreSQL bridge composition, durable protocol recovery from this bridge, live authorization, external provider effects, or authoritative readback. No production source code was changed in this increment.

Next: add backend-authority signature/trust failure at the bridge boundary, then compose the bridge with `create_postgres_protocol_runtime` and the authenticated tenant OpenDomain application. Fresh P_id target-contract issuance remains an explicit independent authority action; do not self-sign or clone a new identity contract when scope/language changes. Alpha and Production GA remain unreleased.


## 56. Backend-authority trust negative added; isolated CI continuation branch (2026-12-24)

- Continuation branch: `research/ngm-handoff-adversarial-2026-12-24`, forked from code/test commit `5c0ec69612c1e478a64de63db443151b347f7dd919d600a39571ab09fb92114e`.
- Added a bridge negative that replaces the backend registry's trusted authority verifier with a different key while leaving the published profile/receipt unchanged. The expected behavior is fail-closed `SIR_V2_BACKEND_REGISTRY_REJECTED:BACKEND_PROFILE_ATTESTATION_INVALID`, with no call to the protocol runtime.
- This extends the prior candidate-digest, P_id scope, identity-record tenant and revoked-receipt negatives. No production source is changed.
- The last completed full-green code/test run remains [51587725222](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51587725222) at HEAD `eee0af4...`: Python 3.11/3.12/3.13 each 782 passed / 3 skipped; PostgreSQL 16 69 passed.
- The backend-authority negative at commit `5c0ec696...` has not yet been verified by a completed CI run. This branch is isolated because the previous same-branch PostgreSQL CI job remained in progress without a log URL and blocked the queued run. Do not claim this new negative green until the isolated branch's CI completes.


## 57. Backend-authority trust negative verified in isolated continuation CI (2026-12-24)

- Active branch: `research/ngm-handoff-adversarial-2026-12-24`.
- Verified CI run [51588457560](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51588457560) at checkpoint commit `402039fdc5cd6f15c6aca47b669cb8246f72c1facb9c8f02237576b11307a50d`:
  - Python 3.11/3.12/3.13: **782 passed / 3 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **69 passed**.
  - compileall and JSON schema checks passed.
- The backend trust negative changes only the test registry's authority verifier to an unrelated HMAC key while preserving the signed profile/receipt. The bridge rejects the backend registry with `SIR_V2_BACKEND_REGISTRY_REJECTED:BACKEND_PROFILE_ATTESTATION_INVALID` and does not invoke the protocol runtime.
- Combined bridge refusal-before-runtime negatives now cover candidate source-map digest drift, P_id scope digest drift, tenant-mismatched identity record, revoked signed P_id receipt, and untrusted backend authority.
- The isolated branch was created because the prior branch's CI run had a PostgreSQL job stuck in `in_progress` without a log URL; the new branch obtained a fresh complete green matrix. No production source code changed in this test increment.

### Next exact task

Compose `OpenDomainProtocolHandoffService` with the real `create_postgres_protocol_runtime` and authenticated tenant application boundary. Reuse the existing PostgreSQL protocol-runtime integration fixture and add bridge-level persistence, crash recovery, audit-chain and refusal tests. Continue to treat P_id target-contract renewal as an independent authority-approved signing step. External authorization/provider/readback and OS sandbox gates remain open; Alpha and Production GA are not achieved.


## 58. PostgreSQL OpenDomain handoff runtime persistence, restart recovery and tenant isolation (2026-12-24)

### Verified checkpoint

- Code/test HEAD: `84e126e801d604936e7590f2d5ec276bcf9ad30a99a1d9eeb1c586449f137c47`.
- CI run [51600579858](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51600579858) fully green:
  - Python 3.11/3.12/3.13: **782 passed / 4 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **70 passed**.
  - compileall and JSON schema validation passed.

### What the new E2E actually proves

- New test: `tests/nextgen/test_postgres_open_domain_protocol_bridge.py`.
- It calls the real `OpenDomainProtocolHandoffService` with a P_id receipt/identity binding and SIR whose candidate source-map digest is checked; the service delegates to the real `create_postgres_protocol_runtime`.
- The PostgreSQL protocol runtime persists the canonical RuleProtocol request/SIR pair and lifecycle/audit events. The test reads the pair back, checks exact SIR/request hash binding and audit-chain integrity, and observes `VERIFIED_COMMITTED`.
- It then constructs a fresh runtime composition over the same PostgreSQL stores and resumes the already committed protocol. The simulated execution provider is called exactly once, proving restart recovery does not redispatch a completed operation.
- A different tenant context cannot read either request/SIR snapshot or lifecycle record.
- The test uses PostgreSQL 16, a real tenant-RLS app role and a request snapshot table matching migration 032. The test setup creates that request-snapshot table in its isolated schema rather than applying the full production migration chain in this test.
- Trust dependencies and providers are test fixtures: in-memory candidate/identity stores, signed test P_id/backend material, and deterministic simulated authorization/execution/readback/compensation providers. Thus the E2E proves durable protocol-store composition and state-machine recovery, not a live provider side effect, live OIDC/JWT verification, production KMS/HSM, or authoritative external-system readback.

### Updated closure boundary

- Newly demonstrated: OpenDomain handoff → SIR/RuleProtocol → PostgreSQL request/SIR snapshot + lifecycle journal → audit verification → fresh-runtime resume → tenant-isolated readback.
- Still not demonstrated: composition of the bridge itself inside `create_postgres_open_domain_application()` under its real authenticated-principal/claim-authorizer/rate-limiter/scope-resolver boundary; durable PostgreSQL P_id candidate/identity/contract stores feeding this exact bridge path; migration-runner deployment of all required migrations in a production-like schema; external authorization/provider effects and independent authoritative readback.
- P_id identity reduction remains scope-bound and requires a pre-issued authority-signed target contract. On a changed identity scope, the resolver must find a newly signed contract for the new scope digest; no reducer self-issuance is permitted.
- Ecological proof-reference semantics remain `DECLARED_NOT_FORMALIZED`; V6 worker INCONCLUSIVE remains intentional. This E2E does not change the existing V6 semantic claim boundary.
- Alpha remains NOT_RELEASED; Production GA remains NOT_STARTED; this research branch is not merged to main.

### Next exact tasks

1. Add an authenticated OpenDomain application → bridge orchestration seam that binds the same server-derived tenant context, requires an explicit admissible candidate, invokes a trusted deterministic SIR builder, and refuses before protocol runtime on principal/claim/scope/P_id failure. Do not select an arbitrary candidate or accept SIR supplied by an untrusted model/request.
2. Extend the PostgreSQL E2E to exercise the actual `create_postgres_open_domain_application()` and its authenticated tenant context, with PostgreSQL candidate, P_id identity-record and target-contract stores. Use migration-runner-applied schema and least-privilege runtime role, not test-only schema shortcuts.
3. Exercise P_id target-contract renewal as a two-party flow: reducer emits a typed renewal requirement for the exact new scope digest; independent authorized issuer signs the new contract; store persists and reads it back; only then may reduction issue a fresh receipt. Until then return a typed pending/inconclusive state and do not reuse the prior contract.
4. Continue SIR/RuleProtocol → authorization → provider-side atomic fencing/idempotency → independent postcondition evidence/readback → VERIFIED_COMMITTED or explicit UNKNOWN/compensation flow.
5. Harden checker OS sandbox and Alpha packaging/deployment/install/upgrade/rollback/security/adversarial/load acceptance.


## 59. Authenticated OpenDomain → trusted SIR → protocol handoff orchestration seam (2026-12-24)

### Verified checkpoint

- Code/test HEAD: `390196b23b49b2b8eb69ec5cf0c0ce020391daa200940f26c590468eeea06bea`.
- CI run [51601705273](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51601705273) fully green:
  - Python 3.11/3.12/3.13: **787 passed / 4 skipped** each.
  - PostgreSQL 16 tenant-RLS/store integration: **70 passed**.
  - compileall and JSON schema validation passed.

### New orchestration seam

- Added `OpenDomainProtocolApplicationService` in `src/lcse_nextgen/open_domain_protocol_application.py`, exported by the package.
- It accepts either an `OpenDomainApplicationService` or a `PostgresOpenDomainApplication` bundle, then:
  1. calls the authenticated application service first (principal verification, capability, claim authorization, quota, signed scope resolution and OpenDomain execution remain owned by that service);
  2. binds the same server-side `TenantContextProvider` tenant for SIR building and protocol handoff;
  3. requires the caller to name one exact candidate ID; duplicate/missing candidate selection is refused;
  4. requires the exact candidate to be admissible, `VALIDATED_WITHIN_SCOPE`, four-valued TRUE, and the run to be completed without pending scope reduction or P_id revalidation;
  5. invokes an injected `TrustedOpenDomainSIRBuilder.build()`, then requires its independent `verify()` to affirm the SIR against the exact principal/request/result/candidate tuple;
  6. only then invokes `OpenDomainProtocolHandoffService.handoff()`.
- It also binds the returned OpenDomain run ID to the authenticated idempotency key, claim ID and scope ID. It never accepts an arbitrary caller/model-supplied SIR.
- Tests cover successful context continuity, non-admissible candidate refusal, untrusted SIR refusal, duplicate candidate selection, request/claim/scope drift, and tenant-context cleanup on success and failure.

### Claim boundary

- This is a tested orchestration contract with fake application/bridge and a deterministic test SIR builder. It is not yet a full `create_postgres_open_domain_application()` + PostgreSQL candidate/P_id stores + PostgreSQL protocol runtime E2E through this new wrapper.
- The preceding PostgreSQL E2E still separately proves the bridge → PostgreSQL protocol runtime path, canonical request/SIR persistence, audit chain, fresh-runtime resume without duplicate simulated dispatch, and cross-tenant refusal.
- The next integration gate is to compose the real authenticated PostgreSQL OpenDomain application bundle, durable candidate and P_id identity/contract stores, trusted SIR builder, and PostgreSQL protocol runtime in one migration-runner-backed test schema with least-privilege credentials.
- P_id target-contract renewal remains a distinct authority boundary: a changed scope requires a fresh signed contract from an independent authorized issuer; no reducer self-signing or reuse of a prior scope contract.
- V6 proof-source closure remains complete at its bounded cryptographic claim boundary; ecological relation semantics remain `DECLARED_NOT_FORMALIZED` and the worker INCONCLUSIVE outcome remains intentional.
- Alpha NOT_RELEASED; Production GA NOT_STARTED; research branch not merged to main.


## 60. P_id target-contract renewal becomes a typed, authority-approved, durable OpenDomain workflow (2026-12-24)

### Verified checkpoint

- Code/test HEAD: `af4bdefea768de061f4690e42e43668f6126d1d2ffd0454a6bc70afb7668807a`.
- CI run [51603628606](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51603628606) fully green:
  - Python 3.11/3.12/3.13: **792 passed / 4 skipped** each.
  - PostgreSQL 16 tenant-RLS/migration/store integration: **71 passed**.
  - compileall and JSON schema validation passed.

### New typed renewal lifecycle

- Added `PSIdentityTargetContractRenewalRequest`, derived from the exact current OpenDomain scope and identity-local scope digest, including tenant/scope/target, object-domain digest, semantic version, precision, logic layer, limiting standard, application range, time window, rank, source/scope evidence snapshot digests and rule snapshot binding. Its request reference is content-addressed.
- A missing exact-scope contract now raises `PSIdentityTargetContractRenewalRequired`; the reducer returns `CONTRACT_RENEWAL_REQUIRED`, exposes the typed request and issues no P_id receipt/proof.
- Added `PSIdentityTargetContractRenewalService`, separate from the P_id reducer. It requires an injected independent authority approval verifier over **both the exact request and the exact proposed contract terms**, an authority signer and matching verifier, and a tenant-scoped contract store. It constrains term fields, signs the scope-bound contract, verifies it, persists it, reads it back by exact scope digest, and verifies store integrity.
- OpenDomain blocked results now carry and serialize/hydrate `identity_contract_renewal_requests` in the durable run journal. The blocked state remains `IDENTITY_BLOCKED`; recovery returns the same typed request. A new request only proceeds after the authority issuer persists a fresh contract for the exact new scope digest.
- Existing contract is never silently reused after object-domain or semantic-scope change. Old and new immutable versions coexist under distinct scope digests.

### PostgreSQL E2E extension

- Extended `test_postgres_open_domain_executes_three_predicate_deployment_p_id_and_recovers`:
  - after object-domain expansion and semantic-domain expansion, each new scope first runs without a matching contract;
  - OpenDomain returns `CONTRACT_RENEWAL_REQUIRED` with a typed request, no identity binding, and a durable `IDENTITY_BLOCKED` journal;
  - restart/recovery returns the same typed renewal request;
  - an authority-approval test verifier checks the digest of the exact request plus exact contract terms;
  - the independent Ed25519 contract issuer signs and persists the new exact-scope contract into the real PostgreSQL identity-contract store, verifies durable readback/integrity;
  - a new OpenDomain run then obtains `LOCKED_WITHIN_SCOPE`, binds the new contract ref and creates a fresh P_id receipt/certificate; run recovery returns the same binding.
- The PostgreSQL test uses a deterministic approval-verifier fixture, not a live enterprise authority/identity approval service. Ed25519 contract signing and PostgreSQL contract-store persistence/readback are real test implementations.
- Additional unit tests prove approval denial causes no store mutation, approval cannot be replayed with altered candidate-language terms, old-scope contracts are not reused, multiple immutable scope versions coexist, and typed renewal requests round-trip through OpenDomain run-result serialization.

### Remaining boundary

- P_id scope renewal is now closed at the typed protocol + deterministic authority-verifier + Ed25519 signer + PostgreSQL store integration-test level. Production approval identity, delegated authority policy, KMS/HSM key custody, key rotation/revocation and operator workflow remain deployment integrations.
- The authenticated `OpenDomainProtocolApplicationService` seam is unit-tested, and the bridge→PostgreSQL RuleProtocol runtime E2E is separately tested. One single end-to-end test still needs to compose the real `create_postgres_open_domain_application()`, durable candidate/P_id stores, trusted SIR builder, this protocol orchestration service and `create_postgres_protocol_runtime()` in one least-privilege, migration-runner-backed deployment fixture.
- External provider effects, provider-side atomic fencing/idempotency and independent authoritative readback remain open.
- V6 proof-source cryptographic closure remains at its bounded claim boundary; ecological relation semantics remain `DECLARED_NOT_FORMALIZED` and worker INCONCLUSIVE intentional.
- Alpha NOT_RELEASED; Production GA NOT_STARTED; research branch not merged to main.


## 61. Real PostgreSQL OpenDomain application composed with authenticated protocol orchestration (2026-12-24)

### Verified checkpoint

- Code/test HEAD: `62e82648134b25a46dc306a7515a352274b627f3774051d3e4b24cb944a1f476`.
- CI run [51605854800](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51605854800) fully green:
  - Python 3.11/3.12/3.13: **792 passed / 4 skipped** each.
  - PostgreSQL 16 tenant-RLS/migration/store integration: **71 passed**.
  - compileall and JSON schema validation passed.

### New real-application composition evidence

- `create_postgres_open_domain_application()` now accepts and passes through an optional `revocation_verifier` to the underlying PostgreSQL OpenDomain runtime/evidence store. The factory test asserts the exact verifier is wired.
- Extended the PostgreSQL deployment test to compose:
  - actual `create_postgres_open_domain_application()` bundle;
  - real PostgreSQL claim authorization grant and tenant rate limiter;
  - real Postgres OpenDomain run/evidence/candidate stores and P_id reducer/receipt/contract stores;
  - `OpenDomainProtocolApplicationService` using the same server-derived `TenantContextProvider`;
  - explicit admissible candidate selection, run/idempotency/claim/scope binding and tenant-context continuity through trusted SIR builder and bridge call.
- The test uses a test scope-resolver and recording bridge/SIR builder. It does not yet exercise the real signed `PostgresOpenDomainScopeResolver`, actual `OpenDomainProtocolHandoffService` compilation/admission, or `create_postgres_protocol_runtime()` in this same test. The separately green PostgreSQL bridge E2E still covers actual bridge→PostgreSQL RuleProtocol runtime persistence/recovery/tenant isolation.
- A first integration attempt correctly failed closed on `OPEN_DOMAIN_LOCAL_SCOPE_HEAD_MISMATCH` because the test tried to reuse the pre-expansion base scope after object/semantic expansion. The test now uses the latest semantic-axis scope snapshot and its exact digest. This is an expected stale-scope rejection, not a production validation relaxation.
- The claim authorization migration requires scope IDs to use the `scope:` namespace; the shared pipeline test fixture was corrected from conflating tenant and scope identifiers (`tenant:p`) to a distinct `scope:pipeline`.

### Next integration gate

Compose the actual signed PostgreSQL scope resolver + real proof target contract store + actual bridge service + trusted SIR builder + PostgreSQL protocol runtime into the same test. The current real application composition still uses a fake scope resolver and recording bridge. Provider execution/readback remain simulated in the separate protocol runtime E2E.


## 62. Signed PostgreSQL scope resolver + tenant-bound evidence graph digest parity (2026-12-24)

- Verified code/test HEAD: `2dbd8b0ae711ffa2141943a072447521089ce25074db7d3d875e7fed6179b3c1`.
- CI run [51607248608](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51607248608) fully green:
  - Python 3.11/3.12/3.13: **793 passed / 4 skipped** each.
  - PostgreSQL 16: **71 passed**.
  - compileall and JSON schema validation passed.

### Scope resolver is now real in the application composition test

- Replaced the test scope-resolver stub with `PostgresOpenDomainScopeResolver`, backed by real `PostgresOpenDomainRunStore` and `PostgresProofTargetContractStore`.
- Added an authority-signed `ProofTargetContract` to the PostgreSQL store and bound the base OpenDomain snapshot to its exact contract ref, semantic version, required assumptions and P_id identity targets.
- Explicitly declared `scope_mode=CLOSED_PROVEN`; `UNCLASSIFIED` remains non-admissible for the resolver.
- The authenticated application test now resolves the committed scope snapshot from the real run journal, verifies the signed target contract and tenant context, and executes using the exact scope digest. The recording bridge/SIR builder remain test doubles at this checkpoint.

### Evidence snapshot digest identity correction

- `EvidenceGraph.snapshot_digest` now includes `source_tenant_ref` when the graph is tenant-scoped, matching the authoritative `EvidenceStoreSnapshot.snapshot_digest` calculation.
- Added a tenant-scoped evidence-store test proving graph digest == store snapshot digest. This is required for SIR/0.2 to bind the same digest that P_id receipts and OpenDomain run results carry; it avoids cross-tenant digest aliasing.
- Non-tenant-scoped in-memory EvidenceGraph digests remain unchanged.

### Next gate

Replace the recording bridge/static SIR builder with a trusted dynamic SIR builder over the actual OpenDomain result, candidate digest, identity contract/receipt, exact scope and tenant-bound evidence snapshot; invoke the real `OpenDomainProtocolHandoffService` with signed backend profile and real P_id revocation/evidence verifiers. First keep the protocol runtime recording to isolate the bridge; then replace it with `create_postgres_protocol_runtime()` so the same end-to-end test exercises the full persisted lifecycle.


## 63. Unified migration-backed OpenDomain → trusted SIR → PostgreSQL RuleProtocol composition (2026-12-24)

### Current code checkpoint

- Latest code/test branch HEAD: `285125eca608fdeaa90dcdd8b3aaa0549db9620493df4d0d998bf8aeeaeef506`.
- Parent CI run [51611625356](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51611625356) at `e902e4d411d8799afc6535aa5e17ae04fae149cc43665e1bb712414080981be0`: Python 3.11/3.12/3.13 jobs passed; PostgreSQL job failed only because the integration test still passed the removed `backend_artifact_verifier` constructor argument to `OpenDomainProtocolHandoffService`. That obsolete argument was removed.
- **The updated PostgreSQL integration test at HEAD 285125e has not yet been run by a fresh CI workflow. Do not report the latest commit as green.**

### What the integrated test now composes

The migration-runner-backed test `test_postgres_open_domain_executes_three_predicate_deployment_p_id_and_recovers` now composes, in one isolated schema:

1. `create_postgres_open_domain_application()` with actual PostgreSQL claim grants, tenant rate limiter, run/evidence/candidate/P_id identity and target-contract stores.
2. Actual `PostgresOpenDomainScopeResolver`, immutable scope snapshot and signed proof-target contract.
3. Actual `OpenDomainSIRBuilder`, loading the durable candidate record, P_id receipt/identity contract, tenant-bound evidence snapshot and exact scope digest; deterministic assembly provider supplies the versioned SIR fragments/context, while the builder enforces binding, assembles SIR/0.2 and independently rebuilds/replays it in `verify()`.
4. Actual `OpenDomainProtocolApplicationService` and `OpenDomainProtocolHandoffService`, signed backend registry, Ed25519 P_id receipt/revocation verification and evidence snapshot binding.
5. Actual `create_postgres_protocol_runtime()` using the same migration-applied schema and non-owner, non-superuser runtime role. The former recording runtime double was removed from this integration test.
6. Ed25519 protocol authorization/execution/readback/compensation receipt verifiers and deterministic provider test adapters. The readback adapter writes fresh observation evidence to the real PostgreSQL evidence store; `EvidenceStoreReadbackResolver` independently verifies the resulting evidence snapshot and postconditions.
7. Assertions for persisted canonical request/SIR pair, lifecycle `VERIFIED_COMMITTED`, request/SIR digest integrity, audit-chain integrity, fresh-runtime resume without a second provider dispatch, and cross-tenant denial of request/SIR loading.

### Validation boundary

- This is a much stronger single-stack integration test design, but HEAD 285125e is still awaiting fresh PostgreSQL CI execution. The green Python jobs at parent HEAD do not validate the changed PostgreSQL path.
- Authorization/execution/readback/compensation adapters remain deterministic test providers; this is not a real external-provider integration or production deployment.
- The assembly provider is a deterministic test fixture/template authority. The production SIR builder class itself enforces candidate/P_id/scope/evidence binding and independent deterministic rebuild/validation; the test fixture does not constitute a general-purpose domain-specific SIR policy pack.
- Existing V6 cryptographic source-closure tests remain the evidence for the bounded V6 claim. Ecological relation semantics are still `DECLARED_NOT_FORMALIZED`; a V6 worker `INCONCLUSIVE` result for that obligation is correct and must not be relabeled as satisfied.

### Next work from this exact checkpoint

1. Obtain a fresh Python + PostgreSQL CI run for HEAD 285125e; fix failures at the precise boundary, never weaken identity/scope/RLS/readback constraints.
2. Extend the unified composition to cover authority-approved P_id scope renewal followed by fresh authenticated handoff under the new exact scope digest; preserve old-scope proof history.
3. Formalize and independently validate ecological relation semantics / relation proof obligations before allowing any relation-dependent candidate to become admissible.
4. Replace simulated provider adapters with a controlled provider integration proving provider-side atomic fencing, idempotency, reconciliation of UNKNOWN outcomes and independent authoritative readback.
5. Finish checker OS sandbox, package/install/upgrade/rollback, deployment runbooks, threat model, adversarial/load tests and Alpha acceptance. Alpha remains NOT_RELEASED; Production GA NOT_STARTED; research branch is not merged to main.


## 64. Verified full-stack migration-backed P(S)/OpenDomain/SIR/RuleProtocol closure checkpoint (2026-12-24)

### Verified code/test checkpoint

- Code/test HEAD: `cff36b0303b7a644183fc29461803c4ad46ce5e9586441b3f5f95b497dcd7817`.
- CI run [51619308493](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51619308493) is fully green:
  - Python 3.11: **793 passed / 4 skipped**
  - Python 3.12: **793 passed / 4 skipped**
  - Python 3.13: **793 passed / 4 skipped**
  - PostgreSQL 16 migration/RLS/tenant integration: **71 passed**
  - Python compile-source and JSON syntax validation passed.

### The formerly split application/runtime path is now one real PostgreSQL composition test

`test_postgres_open_domain_executes_three_predicate_deployment_p_id_and_recovers` now exercises one migration-runner-backed schema and least-privilege runtime role through:

1. Real `create_postgres_open_domain_application()`, PostgreSQL claim grant, tenant rate limiter, run/evidence/candidate/P_id identity/target-contract stores.
2. Real signed `PostgresOpenDomainScopeResolver` and exact signed proof-target contract.
3. Real `OpenDomainSIRBuilder`: loads the durable candidate, P_id receipt/identity contract, tenant-bound evidence snapshot and committed scope snapshot; assembles SIR/0.2 through a deterministic test assembly provider; independently rebuilds and verifies the exact SIR before handoff.
4. Real `OpenDomainProtocolApplicationService` and `OpenDomainProtocolHandoffService`, signed backend registry and Ed25519 P_id receipt/revocation verification.
5. Real `create_postgres_protocol_runtime()` in the same migration-applied schema and least-privilege role. The old recording protocol-runtime double has been removed from this end-to-end test.
6. Ed25519 authorization/execution/readback/compensation receipt verifiers and deterministic test provider adapters. The readback adapter writes fresh observation evidence to the actual PostgreSQL evidence store; `EvidenceStoreReadbackResolver` independently checks the readback evidence and postconditions.
7. Persisted canonical request/SIR pair, VERIFIED_COMMITTED lifecycle, digest and audit-chain integrity, fresh-runtime resume without duplicate provider dispatch, and cross-tenant request/SIR load denial.

### Important semantic corrections locked by the test

- **P_id identity-local scope digest ≠ full OpenDomain scope digest.** The P_id receipt/binding is checked against the identity-local digest; candidate and SIR anchor are checked against the full committed OpenDomain scope digest. They are not collapsed.
- **P_id scope evidence-domain digest ≠ SIR evidence-store snapshot digest.** The builder verifies the P_id receipt's scope evidence digest against `scope_snapshot.evidence_domain.snapshot_digest`; the SIR evidence snapshot is independently verified against the canonical tenant-bound evidence-store snapshot. The bridge now checks both snapshot references independently.
- **SIR language semantic version ≠ P_id domain semantic version.** DSL/SIR fragment semantic version remains the SIR language version. The P_id trust receipt's semantic version is verified against the resolved scope semantic-domain version by the trusted SIR builder and then verified from the signed identity receipt. The protocol verifier no longer substitutes the SIR language version for the P_id domain version.
- `EvidenceDomainSnapshot.claim_refs` is now a canonical sorted/deduplicated projection from its entries. The SIR test assembly provider binds actual evidence IDs into output StructureSnapshots so postcondition witness evidence refs are checked against the exact output.
- These distinctions preserve the theory's separation between structural identity, execution scope, evidence snapshots and semantic-language versioning.

### Still not claimed

- Provider adapters are deterministic test fixtures. This test does **not** prove integration with a real external provider, provider-side atomic fencing/idempotency, production reconciliation of UNKNOWN outcomes, or real-world authoritative readback.
- P_id scope renewal and fresh exact-scope contract issuance are PostgreSQL-tested separately. A single test composing authority-approved renewal → new scope → fresh SIR → protocol runtime remains open.
- V6 cryptographic source closure is verified at its bounded claim boundary. Ecological relation semantics remain `DECLARED_NOT_FORMALIZED`; a worker INCONCLUSIVE result is correct and must not be reported as ecological proof satisfaction.
- Alpha NOT_RELEASED; Production GA NOT_STARTED; research branch not merged to main.

### Next execution order

1. Extend the unified integration to include the independently authority-approved P_id renewal and fresh scope handoff without reusing the old contract.
2. Formalize ecological relation semantics and proof obligations; retain fail-closed INCONCLUSIVE until the relation checker has an independently validated semantics.
3. Integrate a controlled real provider with atomic fencing/idempotency, UNKNOWN reconciliation, compensation and independent authoritative readback.
4. Finish checker OS sandbox, KMS/HSM authority/key lifecycle, package/install/upgrade/rollback, runbooks, threat model and adversarial/load acceptance before Alpha.


## 65. Authority-renewed P_id scope → fresh SIR → PostgreSQL RuleProtocol runtime: same-stack E2E GREEN (2026-12-24)

### Verified checkpoint

- Code/test HEAD: `b3489b7963e6ab496da3cc50ab2dd1c774b49ea70e601392429ff5af27c3d0f9`.
- CI [51621364639](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51621364639) fully green:
  - Python 3.11/3.12/3.13: **793 passed / 4 skipped** each.
  - PostgreSQL 16: **71 passed**.
  - Source compilation and JSON syntax validation passed.

### New same-stack lifecycle closure

The migration-backed integration test now continues beyond the first successful protocol commit:

1. Initial authenticated OpenDomain run → durable P_id receipt → trusted SIR/0.2 → real PostgreSQL RuleProtocol runtime → provider execution → signed readback written to PostgreSQL evidence store → independent readback verification → VERIFIED_COMMITTED.
2. Object-domain and semantic-domain expansions each require typed P_id target-contract renewal; the reducer remains blocked until an independent test authority approves the exact request/terms and issues a fresh Ed25519 contract. Old scope contracts are not silently reused.
3. A new authenticated application request then targets the authority-renewed semantic scope snapshot. It obtains a new candidate and P_id binding, passes the same `OpenDomainProtocolApplicationService`, real `OpenDomainSIRBuilder`, real handoff bridge and real PostgreSQL protocol runtime.
4. The second SIR is built after the first protocol's readback evidence has already been appended to the tenant evidence store. It therefore proves the full evidence snapshot can change while the scope-local evidence graph remains exact and bounded.
5. The second protocol reaches VERIFIED_COMMITTED, its request/SIR pair and audit chain verify, a fresh runtime resumes it without duplicate dispatch, provider execution count remains exactly two, and a different tenant cannot load its pair or lifecycle.

### Full snapshot vs scope-local graph — corrected model

- `OpenDomainRunResult.evidence_snapshot_digest` binds the complete canonical tenant evidence-store snapshot.
- `EvidenceGraph.source_snapshot_digest` binds that same complete source snapshot.
- `EvidenceGraph.snapshot_digest` hashes only the scope-local projection: the exact claim/evidence refs in the signed `EvidenceDomainSnapshot`, with only their verification/revocation receipts.
- SIR `evidence_snapshot_ref/digest` binds the full snapshot; SIR `evidence_graph_ref` binds the scope-local graph projection. They are intentionally different references/digests.
- `OpenDomainSIRBuilder` loads the full store snapshot, checks its tenant and digest against the OpenDomain result, projects only the exact evidence-domain entries, verifies every projected record, and refuses missing claims/records/receipts or scope drift.
- The SIR assembler and independent validator now require the evidence snapshot digest to equal `EvidenceGraph.source_snapshot_digest` (falling back to the graph digest for legacy contexts), rather than incorrectly requiring the full snapshot digest to equal the scope graph's projection digest.
- The assembly provider binds output/postcondition evidence refs from the scope-local graph, never from the full tenant snapshot. Thus unrelated evidence is committed in the source snapshot but is not silently injected into the scope-local proof graph.

### Readback evidence across repeated commits

The PostgreSQL test fixture now retains stable readback claim identities while creating unique evidence record IDs and unique signed readback receipt IDs for each protocol. The resolver sees all observations for the relevant target/scope/predicates and requires them to agree with the current signed observed state. This is a deterministic test provider, not a production provider integration.

### Remaining limits

- The authority approval verifier is still a deterministic test fixture; live enterprise authority identity, operator workflow, KMS/HSM, key rotation/revocation and external policy integration remain open.
- Provider authorization/execution/readback/compensation adapters remain deterministic fixtures. Real provider atomic fencing/idempotency, UNKNOWN reconciliation and real authoritative readback are not yet proven.
- V6 cryptographic source closure is verified at its bounded claim boundary; ecological relation semantics remain `DECLARED_NOT_FORMALIZED`. A worker INCONCLUSIVE outcome is not ecological proof satisfaction.
- Alpha NOT_RELEASED; Production GA NOT_STARTED; research branch not merged to main.

### Next execution order

1. Formalize and independently verify ecological relation semantics/proof obligations while preserving INCONCLUSIVE fail-closed behavior.
2. Integrate one controlled real provider with atomic fencing/idempotency, UNKNOWN reconciliation, compensation and independent authoritative readback.
3. Move P_id authority approval/signing into a production KMS/HSM-backed authority service with auditable operator policy and rotation/revocation.
4. Complete checker OS sandbox, package/install/upgrade/rollback, operational runbooks, threat model, adversarial/load testing and Alpha acceptance.


## 66. V6 worker now independently replays signed P_id finite certificates (2026-12-24)

### Verified checkpoint

- Code/test HEAD: `78ec9300c95a8c1164420fb3302dc75c3ca41c43714924fe9b43a567b742198f`.
- CI [51625368212](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51625368212) fully green:
  - Python 3.11/3.12/3.13: **793 passed / 4 skipped** each.
  - PostgreSQL 16: **71 passed**.

### Closure delta

Previously, the isolated V6 worker verified the P_id receipt signature, signed target contract, identity binding, revocation snapshot and certificate digest linkage, but it did not independently replay the P(S) finite certificate payload carried by the identity record. A valid signature over a digest was therefore not itself a proof that the certificate still passed the independent EAG-PS checker.

The worker now reconstructs the P_id verification path inside the isolated process from:
- the V6 bundle's frozen OpenDomain scope and evidence-store snapshot;
- the participant's signed P_id target contract and identity record;
- the pinned Ed25519 receipt/contract trust roots and revocation authority;
- the pinned evidence/revocation verifiers from the checker trust profile.

It builds a read-only, attestation-scoped contract/record store, an evidence-backed source resolver and a deterministic P_id projector, then calls the independent `PSIdentityReductionService.verify_record` path. This rechecks tenant and identity-local scope binding, source evidence provenance, candidate generation manifest, declared finite language completeness, projection digest, receipt fields/signature, and the actual finite P(S) certificate through `check_ps_certificate_detailed`. The worker never signs or mutates identity state during replay.

Missing evidence snapshot remains INCONCLUSIVE; invalid evidence or a certificate that does not independently PASS is rejected. The new negative test constructs a syntactically valid identity record with a newly signed receipt and matching certificate digest around an invalid finite certificate payload; the worker rejects it. Thus a forged/re-signed digest pair cannot bypass P(S) replay.

### What this does and does not close

- The full V6 bundle path now carries real participant P_id records and A→B→C local-proof source attestations into the subprocess worker. The V6 worker still returns INCONCLUSIVE for the ecological relation composition test; that is deliberately not promoted to SATISFIED.
- The in-process multi-hop source-closure test continues to cover valid P_id + A→B→C chain, revoked receipt, forged local replay receipt and missing leaf.
- This closes the missing independent P_id certificate replay boundary. It does **not** complete ecological relation semantics, prove the relation's obligation predicates, or make the full ecological V6 result SATISFIED.
- `ecological_relation_availability` remains DECLARED_NOT_FORMALIZED for the four first-wave ecological relation kinds. The admission gate therefore remains fail-closed.
- Alpha remains NOT_RELEASED; Production GA remains NOT_STARTED.

### Next engineering sequence

1. Inspect why the full V6 subprocess composition remains INCONCLUSIVE after P_id replay; distinguish P_id replay, local proof replay, root certificate evaluation, and ecological semantic-profile causes. Do not relax fail-closed semantics to force PASS.
2. Formalize one first-wave ecological relation kind end-to-end (start with ENVIRONMENT_DERIVATION): freeze exact obligation schema, proof-reference coverage, semantic rule profile, proof checker interpretation, and independent positive/negative fixtures. Only then expose FORMALIZED availability for that exact version/kind.
3. Prove the same relation's P_id + R(S_n) + local proof closure in a complete V6 subprocess bundle with exact digest echo and tamper/revocation/cross-tenant refusal.
4. After semantic and V6 gates pass, integrate one controlled real provider and complete Alpha deployment hardening: atomic provider fencing/idempotency, UNKNOWN reconciliation, compensation, authoritative readback, KMS/HSM, OS sandbox, package/rollback/runbooks and adversarial/load acceptance.


## 67. V6 source-closure PASS is now separated from ecological semantic admission (2026-12-24)

### Verified checkpoint

- Code/test HEAD: `2d83a1dccd27a4c44f6fbc4155f3bbb95aa98d93c9a98d85ebd041e8a2efadb0`.
- CI [51626435498](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51626435498) fully green:
  - Python 3.11/3.12/3.13: **793 passed / 4 skipped** each.
  - PostgreSQL 16: **71 passed**.

### Exact V6 result

The complete V6 integration test now configures the exact signed rule digests for both P_id receipt-reference and local-proof-certificate-reference nodes. The test first asserts that the isolated trust profile independently verifies the full ecological source closure, including:
- both real participant P_id records and their independently replayed finite P(S) certificates;
- signed identity contracts, Ed25519 receipts and revocation snapshots;
- A→B→C local proof certificates and revalidation receipts;
- exact V6 bundle, scope, evidence and rule snapshot bindings.

That source-closure verification returns **True**. The subprocess worker nevertheless returns **INCONCLUSIVE**, by design, because the relation kind in this composition is ENVIRONMENT_DERIVATION and its domain semantics are still DECLARED_NOT_FORMALIZED.

The V6 worker now explicitly enforces this separation: cryptographic source closure may be valid, but a trust-profile allowlist or a valid root certificate cannot upgrade an unformalized relation into PASS/SATISFIED. It checks `ecological_relation_availability` after source verification and keeps the decision INCONCLUSIVE until the relation-specific semantic checker is formalized.

### Existing semantic implementation correction

The repository already contains `ecological_relation_semantics.py` v0.1.0, which implements bounded finite semantics for:
- BOUNDARY_EXCLUSION;
- BINARY_OPPOSITION.

`ecological_relation_availability` correctly marks these two kinds FORMALIZED within their frozen, closed object-universe limits. This is not universal/open-world semantics. The four first-wave precondition kinds ENVIRONMENT_DERIVATION, ENVIRONMENT_EVOLUTION, NECESSARY_CAUSAL_POSITION_GENERATION and SYMBIOSIS remain DECLARED_NOT_FORMALIZED; the full V6 composition under test is the first of these.

### Next exact work

1. Formalize ENVIRONMENT_DERIVATION from the source definition, not by reusing boundary-exclusion logic: preserve source A's P(S) across the anchored environment change; prove the environment parameter boundary; prove independent target B/C emergence; prove non-alienation and target identity non-inheritance; bind all to the same scope, evidence/rule snapshots and time/rank/precision anchors.
2. Implement a deterministic semantic verifier that consumes independently verified base-scope and expanded-scope P_id certificates plus the typed relation proof artifact. It must compare source identity projections across the two scopes and verify target identity independence/noninheritance; unknown or conflicting evidence remains INCONCLUSIVE.
3. Add exact positive, negative, substitution, scope-drift, stale/revoked, cross-tenant and resource-limit tests. Keep ENVIRONMENT_DERIVATION unavailable until this verifier is complete and independently checked.
4. Wire the same semantic result into V6 worker and the ecological admission gate; only then may the relation progress beyond INCONCLUSIVE.
5. Proceed to controlled-provider Alpha deployment only after this gate. Alpha NOT_RELEASED; Production GA NOT_STARTED.


## 68. Bounded ecological semantic verifier is now on both V6 worker and admission paths (2026-12-24)

### Verified checkpoint

- Code/test HEAD: `7e4b7bbf741cb6b338eb0c945f8ef30c4068c5c3e6ca2be2bf9bbafdc483f7fb`.
- CI [51628467189](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51628467189) fully green:
  - Python 3.11/3.12/3.13: **798 passed / 4 skipped** each.
  - PostgreSQL 16: **71 passed**.

### What is now connected

The existing bounded semantic verifier in `ecological_relation_semantics.py` is no longer an unused utility:
- V6 worker: after verifying signed P_id records/contracts/revocation and the full proof-reference closure, it finds the exact relation constraint and recomputes the formalized relation semantics from the participant P_id certificates. A semantic refutation returns FAIL; missing/unknown evidence remains INCONCLUSIVE; only PROVEN proceeds to the compositional root checker.
- Admission gate: after verifying participant P_id signatures and the exact artifact/scope/evidence/rule bindings, it invokes the same semantic verifier. SATISFIED admission is unreachable unless the semantic result is PROVEN. The deterministic semantic proof digest is now included in the admission decision for audit.

The P_id extension verifier was corrected to respect the actual `PSIdentityRecord` schema: scope and target bindings are checked through the signed receipt, not nonexistent record attributes. It also verifies the generation-manifest digest and candidate-language digest against the signed receipt. Empty minimum predicate sets are accepted when the finite target extension is exactly the whole frozen universe, consistent with the EAG-PS minimum-cardinality solver.

### Semantic test coverage

- BOUNDARY_EXCLUSION: disjoint P_id extensions → PROVEN.
- BOUNDARY_EXCLUSION: overlapping P_id extensions → REJECTED.
- BINARY_OPPOSITION: exactly two disjoint extensions exhaustively partition the closed universe → PROVEN.
- Missing participant identity evidence → INCONCLUSIVE.
- Isolated worker: a formalized relation semantic refutation returns FAIL before the generic finite-rule checker can override it.
- Admission gate: a semantic refutation prevents SATISFIED and retains an auditable semantic result digest.

### Remaining closure gap

The V6 end-to-end fixture for ENVIRONMENT_DERIVATION still correctly returns INCONCLUSIVE. The source closure itself is verified, but this relation kind is not formalized. The finite semantics module currently formalizes only BOUNDARY_EXCLUSION and BINARY_OPPOSITION within a frozen closed object universe.

### Next exact work

1. Formalize ENVIRONMENT_DERIVATION using both baseline-scope and environment-expanded-scope P_id evidence for source A, plus expanded-scope P_id for each independent target B/C. Compare the source's finite P(S) extension/projection across the two snapshots; require it to remain unchanged.
2. Bind environment parameter boundary, participant independence, each target's transition-necessity proof, source non-alienation, and target identity noninheritance/independence to typed proof nodes and the same scope/rank/time/precision/evidence/rule anchors.
3. The current V6 P_id attestation only replays new-scope participant receipts. A baseline P_id receipt needs a typed, independently replayable source-scope/evidence-snapshot path (either a typed baseline P_id attestation or a P_ID_IDENTITY node in the source proof certificate with its source scope/evidence snapshot). Do not infer baseline preservation from a local proof label alone.
4. Add positive, source-change, target-substitution, missing-baseline, stale/revoked, scope-drift and cross-tenant tests; keep ENVIRONMENT_DERIVATION DECLARED_NOT_FORMALIZED until the independent verifier is complete.
5. After the relation gate is complete, resume controlled-provider Alpha deployment. Alpha NOT_RELEASED; Production GA NOT_STARTED.

## 69. Nested baseline P_id attestation replay — worker-level gate verified (2026-12-24)

**Authoritative code checkpoint:** `research/ngm-handoff-adversarial-2026-12-24` at `b00f18da80b60f0acc91f9a7f74abb424678b9aafb298200f635e66d92c7f8f7`.

**CI:** run [51637116016](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51637116016) fully green:
- Python 3.11: 800 passed, 4 skipped.
- Python 3.12: 800 passed, 4 skipped.
- Python 3.13: 800 passed, 4 skipped.
- PostgreSQL 16: 71 passed.

The new worker-level regression constructs a signed baseline P_id identity record, signed identity-target contract, signed Ed25519 revocation snapshot, frozen baseline EvidenceStoreSnapshot and a typed `P_ID_IDENTITY` leaf embedded in a parent source ProofCertificateV2. The parent source certificate explicitly consumes that leaf through `input_node_refs`. The independent worker replays the baseline identity against its own pinned trust authorities; a tampered baseline evidence snapshot is rejected.

The test exposed and fixed two latent worker defects:
1. The baseline dependency check referenced nonexistent `ProofCertificateNodeV2.dependency_refs`; it now checks the actual typed DAG edge `input_node_refs`.
2. `PIdIdentityProofNodeVerifier.verify_node` returns a typed verification result, not a Boolean; the worker now requires `status == "PASS"` and an empty issue set.
3. The transitive source-attestation digest now includes the baseline `source_evidence_snapshot`, preventing two attestations for the same proof reference from silently differing in their frozen baseline evidence.

**Scope boundary — do not overstate this gate:** this is a real worker-level nested-baseline P_id replay test. It is not yet a single full V6 subprocess test combining the nested baseline attestation with the existing A→B→C source closure. The existing full V6 A→B→C subprocess closure and the PostgreSQL P(S) → OpenDomain → SIR/RuleProtocol → readback/recovery path remain separately green.

Ecological semantics remain bounded: only `BOUNDARY_EXCLUSION` and `BINARY_OPPOSITION` are formalized in a closed, frozen finite object universe. `ENVIRONMENT_DERIVATION`, `ENVIRONMENT_EVOLUTION`, `NECESSARY_CAUSAL_POSITION_GENERATION` and `SYMBIOSIS` remain unavailable for SATISFIED admission. No status was promoted merely because the cryptographic source chain verified.

**Next exact engineering step:** compose the nested baseline P_id attestation into the full V6 A→B→C bundle and execute it through the isolated subprocess worker, with independent trust roots, exact digest echo and tamper/revocation/expiry/parent-dependency negatives. Then implement environment-derivation semantics from the source's strict conditions: anchored environment parameter; A's core P(S) preserved without category alienation; denial of B's derivation collapses A's core identity; B/C remain independent structures and do not inherit A's identity; and the relation constraint set R(Sn) remains separate from each participant's P(S). The admission gate must enforce the same semantics as the worker before that relation can be marked FORMALIZED.

## 70. Full V6 subprocess closure now composes nested baseline P_id with A→B→C (2026-12-24)

**Code/test checkpoint:** `research/ngm-handoff-adversarial-2026-12-24` at `180126141d073317be507d1580d2b595411e37b3137de851932c0afdf6c1ad56`.

**CI:** [51639634618](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51639634618) fully green:
- Python 3.11/3.12/3.13: **800 passed / 4 skipped** each.
- PostgreSQL 16: **71 passed**.

### Integrated V6 proof composition

The full V6 `lcse-proof-replay-input/6` integration fixture now contains, in the same canonical bundle:
- the two direct participant P_id receipts and signed identity contracts;
- an additional signed baseline P_id identity contract/receipt and frozen baseline EvidenceStoreSnapshot;
- a typed `P_ID_IDENTITY` leaf embedded in source proof A's certificate;
- a typed P_id proof-reference node that consumes that identity leaf, itself consumed by A's source-proof root;
- the existing A→B→C local proof/revalidation chain;
- the ecological relation artifact, signed rule snapshot, relation target contract and all exact scope/evidence/rule bindings.

The isolated subprocess worker, using its separately pinned trust profile, verifies the complete cryptographic source closure. It returns **INCONCLUSIVE** for the relation conclusion, as required, because `ENVIRONMENT_DERIVATION` remains `DECLARED_NOT_FORMALIZED`; it echoes the exact V6 bundle digest. The source closure being valid does not promote the ecological relation to SATISFIED.

### Adversarial coverage and fixes

The combined subprocess fixture rejects tampering of the baseline P_id receipt, direct P_id receipt, C's revalidation receipt, relation target contract and rule-authority trust root; it also rejects missing source leaves. The source-closure graph now requires exact coverage of every typed proof-reference node in each local source certificate. P_id identity leaves are separate typed inputs, not falsely counted as `LocalProofRecord.dependency_refs`; only nested local-proof children must exactly match those dependency refs. A nested baseline P_id may be anchored to an earlier scope snapshot while its consuming parent proof is bound to its own later local scope, provided tenant/scope identity matches and the parent certificate is valid for its own scope.

The worker also requires the nested P_id identity leaf to be consumed by its typed proof-reference node, verifies that node's consumption by the parent certificate, uses the pinned receipt authority for the baseline receipt, and includes the baseline evidence snapshot in the per-source attestation digest.

**Important limit:** this test composes baseline P_id and A→B→C in one V6 subprocess bundle, but it does not yet prove preservation of A's P(S) across a genuinely changed environment-parameter boundary. The current baseline and expanded relation snapshots remain within the same identity-local projection. Do not claim ENVIRONMENT_DERIVATION semantics are complete.

### Next exact engineering stage

Formalize `ENVIRONMENT_DERIVATION` from the theory source (PDF pp. 658–660, 691–692): the environment parameter and its boundary must be explicitly anchored; source A's P(S) must remain unchanged without category alienation; denial of B's derivation must collapse A's core identity; B/C must have independent ontological cores and must not inherit A's identity; and relation constraints R(Sn) must remain separate from each participant's P(S). The same semantic verdict must be enforced by both the V6 worker and ecological admission gate. Keep the relation unavailable for SATISFIED admission until both paths pass the same positive/negative suite.


## 71. Full V6 two-participant P_id + nested baseline + A→B→C subprocess closure verified (2026-12-24)

**Code/test checkpoint:** `research/ngm-handoff-adversarial-2026-12-24` at `ed742f00d987ed6a0afd041ad9fd1c2b0a85a83cd48e31666ac4ec4b8b5eba70`.

**CI:** [51678507859](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51678507859) fully green:
- Python 3.11: **813 passed / 5 skipped**.
- Python 3.12: **813 passed / 5 skipped**.
- Python 3.13: **813 passed / 5 skipped**.
- PostgreSQL 16.16: **75 passed**.
- Source compilation and JSON Schema syntax checks passed.

### What is now genuinely exercised end-to-end

The full `lcse-proof-replay-input/6` fixture now uses the real bundle builder, canonical payload hydration/round-trip and the isolated subprocess checker with a separately supplied trust-profile file. It combines, in one final V6 relation bundle:
- two direct participant P_id identity records, signed identity contracts, Ed25519 receipts and revocation snapshot;
- a nested baseline P_id record/contract/receipt and its frozen source EvidenceStoreSnapshot;
- the typed P_id proof-reference node consumed by source proof A;
- source proofs A→B→C, each with its own certificate, source target contract, V6 replay bundle, independently executed subprocess decision and Ed25519 revalidation receipt bound to that exact source bundle digest;
- the relation artifact, signed root target contract, rule publication snapshot/artifacts, evidence snapshot, scope snapshots and complete attestation closure.

Each source task C, B and A returns **PASS** from the independent subprocess worker and echoes its exact V6 bundle digest. The final root V6 bundle round-trips with an unchanged canonical digest. The root worker verifies the source closure but returns **INCONCLUSIVE** for the relation conclusion because `ENVIRONMENT_DERIVATION` is still `DECLARED_NOT_FORMALIZED`. This is the required fail-closed result; it is not a source-closure failure and must not be relabeled SATISFIED.

### Defects found and corrected while closing the path

1. Typed proof-reference nodes now validate source-contract identifiers by source kind: P_id references require `ps-identity-contract-sha256:`, while local proof references require `proof-target-contract:`. Treating both as proof-target contracts rejected a valid P_id source node.
2. The source-A certificate now binds only evidence facts consumed by its own proof nodes. Baseline P_id evidence remains in the frozen V6 evidence snapshot and is independently authenticated by the nested baseline P_id attestation; it is not misrepresented as direct evidence for the typed reference node.
3. Source-A rule input slots now match the actual canonical certificate input-node order. The V6 subprocess path checks the typed source-kind/effect contract rather than relying on a test-only in-process shortcut.

### Adversarial evidence

The subprocess integration rejects a tampered direct participant P_id receipt, nested baseline P_id receipt, C-leaf revalidation receipt, root target-contract signature and a wrong rule-authority trust key. The trust-profile source-closure checks also reject a revoked P_id receipt and a missing A→B→C leaf. The exact bundle digest is checked on every source-task decision and on the final root decision.

### Boundary that remains open

This closes the cryptographic V6 proof-source closure through the actual subprocess worker. It does **not** complete the semantic proof of environment derivation. The separate `test_ecological_environment_derivation.py` fixture exercises baseline/expanded P_id records and a parameter-boundary semantic verifier in-process, but its proof artifacts are assembled with lightweight test objects; it is not yet the same complete V6/subprocess composition. The full V6 fixture also does not yet demonstrate A's P(S) invariance across a genuinely changed environment-parameter boundary.

Next exact work:
1. Connect the actual baseline-scope and expanded-scope P_id certificates/records to the V6 bundle and independently compare A's P(S) extension/projection across the anchored environment change.
2. Complete the environment-parameter boundary, source-core preservation, non-alienation, B/C independence and non-inheritance obligations with explicit scope/rank/time/precision/evidence/rule anchors.
3. Enforce the same deterministic semantic result in both the V6 worker and ecological admission gate; positive, refutation, substitution, missing-baseline, scope-drift, stale/revoked, cross-tenant and resource-limit cases must agree.
4. Keep ENVIRONMENT_DERIVATION unavailable for SATISFIED admission until that semantic suite is complete. Only then resume the remaining controlled-provider Alpha release gates.

**Release state:** internal Alpha NOT_RELEASED; Production GA NOT_STARTED. The research CI pass is not a live-provider or production-security acceptance.


## 72. Environment-derivation semantic proof-reference coverage hardened (2026-12-25)

**Code/test checkpoint:** `research/ngm-handoff-adversarial-2026-12-24` at `edf5f2dbc9917eb8fa73ffcc697ab0c8d0a3bceb1c6372cb927fbda5b37aae7d`.

**CI:** [51684572831](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51684572831) fully green:
- Python 3.11 / 3.12 / 3.13: **820 passed / 5 skipped** each.
- PostgreSQL 16: **75 passed**.

### Verified implementation delta

The bounded `ENVIRONMENT_DERIVATION` semantic verifier now requires exact obligation-to-proof-reference coverage:
- The union of the typed relation-obligation proof references must equal the constraint's exact required local-proof set.
- Direct participant `P_ID_RECEIPT` attestations remain a separate typed identity-proof class; they are not incorrectly counted as local relation-obligation proofs.
- Every required local proof reference must have exactly one direct local-proof attestation; extra, missing or duplicate direct attestations fail closed.
- Direct P_id attestations must cover each relation participant exactly once and may not collide with local relation-proof references.

Additional adversarial unit cases cover denial-witness digest tampering, UNKNOWN counterfactual P_id truth, counterfactual scope-anchor drift, denial evidence outside the frozen evidence snapshot, root-certificate conclusion mismatch, missing obligation-to-proof coverage and unbound extra local-proof attestations.

### Strict remaining boundary

This is a semantic-verifier hardening and unit-test checkpoint, **not** completion of environment-derivation semantics:
- The public relation registry still marks `ENVIRONMENT_DERIVATION` as `DECLARED_NOT_FORMALIZED`. Only `BOUNDARY_EXCLUSION` and `BINARY_OPPOSITION` remain FORMALIZED, within a frozen closed finite universe.
- The V6 A→B→C + two direct P_id + nested baseline P_id subprocess proof-source closure remains independently verified at the earlier full-V6 checkpoint. The full V6 worker must still return INCONCLUSIVE for environment derivation.
- The new environment-derivation fixture remains an in-process semantic test with lightweight certificate/attestation objects. It does not yet combine the genuinely changed baseline/expanded environment parameter, all semantic obligations and the full V6 bundle in one isolated subprocess execution.
- Do not promote the relation registry, worker outcome or admission gate to FORMALIZED/PROVEN/SATISFIED based on this unit-test result.

### Next exact work

1. Bind each obligation-specific proof reference to its exact typed `EcologicalProofReferenceBinding`, certificate node, expected output digest and root-DAG consumption; in particular independently check source non-alienation, target independence and the three `R(Sn)` element obligations (established, minimal, non-substitutable), not merely their reference counts.
2. Build one actual V6 fixture with a genuinely changed environment-parameter boundary, baseline and expanded source-A P_id certificates/receipts, expanded target P_id, counterfactual denial witness, relation-root certificate and A→B→C source closure.
3. Execute that exact canonical V6 bundle through the isolated subprocess checker using independently pinned trust roots; require exact bundle digest echo and adversarial tamper/revocation/expiry/scope-drift/cross-tenant negatives.
4. Make worker and admission gate consume the same recomputed semantic proof digest and status. Keep the relation unavailable until all semantic obligations are independently verified.
5. Only after this gate and remaining P(S)/OpenDomain lifecycle acceptance, proceed to controlled-provider Alpha acceptance. Alpha NOT_RELEASED; Production GA NOT_STARTED; no merge to `main`.

No code changes were made to `main`; no excluded repositories were accessed.


## 73. Environment-derivation semantic obligations bound to recomputed P_id/R(Sn) witnesses (2026-12-25)

**Code/test checkpoint:** `research/ngm-handoff-adversarial-2026-12-24` at `34257d9899ce9fcefa254f1bcf0c923825be59eda78900f9f6446ccaacca4ae4`.

**CI:** [51686467763](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51686467763) fully green:
- Python 3.11 / 3.12 / 3.13: **825 passed / 5 skipped** each.
- PostgreSQL 16: **75 passed**.

### New semantic checks in the bounded in-process verifier

The environment-derivation verifier now requires each local proof source to carry a typed `environment_obligation_witnesses` payload in its independently replayed certificate root. The payload is digest-checked and compared against facts recomputed from the frozen baseline/expanded scopes and P_id projections.

Covered obligation classes:
- `SOURCE_CORE_PRESERVED` and `SOURCE_NON_ALIENATION`: exact baseline/expanded source P_id projection digests, baseline receipt and preserved extension.
- `PARTICIPANT_IDENTITY_INDEPENDENCE`: each participant's projection and all counterpart projections, with recomputed empty intersections.
- `TARGETS_INDEPENDENT`: separate source-side and target-side witnesses, each tied to the exact source/target P_id projections and empty intersection.
- `R_SN_DERIVED_FROM_PARTICIPANT_P_ID`, `RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED`, `RELATION_CONSTRAINT_ELEMENTS_MINIMAL`, and `RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE`: each witness is bound to the exact constraint element digest, relation basis, target assignment, participant P_id receipt refs, participant projection digests and proof role.
- Missing witnesses return INCONCLUSIVE; mismatched or duplicate witnesses reject. Participant P_id receipts remain separate from local relation-proof references.
- Existing parameter-boundary assignment and counterfactual denial witness checks remain in force; root relation conclusion fields are checked only after the supporting facts are recomputed.

### Strict integration boundary remains

This closes more of the **semantic verifier's in-process proof obligations**, not the full V6 environment-derivation worker path:
- `ENVIRONMENT_DERIVATION` remains `DECLARED_NOT_FORMALIZED`; public `verify_ecological_relation_semantics`, worker and admission gate must continue to return INCONCLUSIVE for this relation kind.
- The existing genuine V6 subprocess test still proves the two direct participant P_id receipts + nested baseline P_id + A→B→C source-proof chain, exact V6 digest echo and tamper/revocation failures. That existing relation artifact does not yet carry the changed environment boundary plus all 12 environment-derivation obligations/witnesses.
- The new environment semantic fixture still uses lightweight in-process certificate/attestation objects. It does not prove that the typed witnesses can be built, serialized, hydrated and independently replayed as one complete V6 bundle.

### Next work, without repeating completed modules

1. Compose the changed baseline/expanded environment parameter boundary, baseline A P_id receipt, expanded A/B P_id receipts, all 12 obligation nodes and source attestations into one real `ProofReplayInputBundle/6`.
2. Bind each new witness to actual typed `ProofCertificateV2` source roots and their source target contracts/revalidation receipts. Reuse the already-working V6 A→B→C proof-source closure; do not rebuild that chain.
3. Execute the root bundle in the isolated subprocess with pinned rule and P_id trust profiles. Require exact digest echo, semantic result digest consistency and fail-closed tamper/revocation/expiry/scope/tenant negatives.
4. Only after the same semantic result is recomputed by worker and admission, promote the relation registry from DECLARED_NOT_FORMALIZED. Then close the P(S)↔OpenDomain lifecycle acceptance and proceed to Alpha deployment gates.
5. Alpha NOT_RELEASED; Production GA NOT_STARTED; no research-branch merge to `main`.

No changes to `main`; no access to excluded repositories.
