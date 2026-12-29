# Open-Domain Application Closure — Engineering Work-Unit Ledger

Version: 1.2.0
Normative specification: `01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md` (V1 is retained as historical baseline)
Repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`
Working branch: `research/r01-proof-certificate-v2-recovery-2026-12-27` (latest verified pushed engineering branch; re-query API on every resume)
Baseline parent: `fedbb2a9e4d22919b5aa46349f81d97add42c6b241370fbdc1964c4d1a0bbff2`
Normal engineering checkpoint before isolated patch: `ad4e4a4d4dda46bad1970aaa4b68bc984d6ec54cde44f6be849b0b15dc03c3f0`

## 1. Recovery rules

1. At every resume, query GitHub repository `pushed_at`, branch HEAD, commit ancestry, changed files and latest Actions. Never trust this ledger's SHA as current without rechecking.
2. Preserve the distinction between the normal U12/U21/U22/U23 engineering sequence ending at `ad4e4a4d...` and the isolated `fedbb2a9...` exact-batch-replay/migration-test patch. Do not blindly revert either.
3. Never repeat a unit marked ACCEPTED unless new code, evidence, scope or an explicit regression justifies reopening it.
4. One work unit per commit where practical. Each commit must update this ledger with code paths, tests, result and next unit.
5. A documentation update is not an implementation. A unit is not TESTED until its automated tests run; not INTEGRATED until the real composition path runs; not ACCEPTED until all declared gates pass.
6. Do not require global-universe reconstruction or all taxonomy entries to be complete before a task-local application can close.

## 2. Status vocabulary

- DEFINED: scope and acceptance criteria fixed.
- FORMALIZED: semantics, invariants and failure states stated precisely.
- IMPLEMENTED: production-shape code exists.
- TESTED: unit/adversarial tests pass.
- INTEGRATED: tested through the real composition path and stores.
- ACCEPTED: all unit gates pass and evidence is recorded.
- BLOCKED: explicit dependency or external capability prevents progress.
- NOT_REQUIRED_FOR_TASK: capability is outside this task's dependency closure; not a global completion claim.

## 3. Work-unit register

| ID | Work unit | Dependencies | Existing assets | Remaining work / acceptance evidence | Current audited status |
|---|---|---|---|---|---|
| ODC-00 | Source synthesis and normative application-closure specification | SRC-001 Parts V/VII, reduction tool, computation-thinking taxonomy | OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md | Maintain normative definition, task-local frame, obligation manifest, result-state model and three-axis change semantics | FORMALIZED V2; baseline frozen |
| ODC-01 | Local application closure contract/evaluator and manifest binding | ODC-00 | application_closure_manifest.py, open_domain_application_closure.py, open_domain_application.py, postgres_open_domain_application.py, open_domain_scope.py | Configure production manifest trust verifier; task-specific unresolved proof/evidence obligations remain explicit rather than being inferred or suppressed | IMPLEMENTED + TESTED + POSTGRES-COMPOSED + CI-VERIFIED |
| ODC-02 | Four-meta-class / 24-type structure information registry and five-axis preclassification | ODC-00 | structure_information_taxonomy.py, structure_information_evaluator.py, structure_preclassification.py, open_domain_scope.py, proof_target_contract.py, SIR builder | Add or formalize further types/branches only when a real task requires them; unsupported combinations remain UNKNOWN/UNSUPPORTED | IMPLEMENTED + TESTED + APPLICATION/SIR-INTEGRATED |
| ODC-03 | Seven-step structural reduction workflow and branch orchestration | ODC-00, ODC-02 | locality.py ReductionAnchor/branch gates; EAG-PS; P_id; structure_reduction_branch_adapter.py; OpenDomainSIRBuilder | Preserve typed stage handoffs and proofs. Do not create another monolithic seven-step reducer: the existing workflow is distributed across these modules and SIR now enforces its selected branch binding | EXISTING WORKFLOW IMPLEMENTED + TESTED; SIR BRANCH HANDOFF ENFORCED |
| ODC-04 | Local P(S)/P_id reduction language and proof contract | ODC-03 | eag_ps.py, ps_identity.py, finite DSL, signed receipts, independent certificate checkers | Extend finite language only for task-required structures; retain explicit bounded-language completeness labels and replay | IMPLEMENTED + TESTED; bounded language scope explicit |
| ODC-05 | Typed relation semantics and R(S_n) proof kernel | ODC-02, ODC-03, ODC-04 | Existing relation contracts, ecological semantics, artifact store, V6 replay worker/bundle, admission coordinator/gate and PostgreSQL stores | Complete ODC-05-R01..R11 sequentially; preserve the two already-formalized relations; do not duplicate ODC-08 replay infrastructure or scan all relations per operation | OPEN — R01.1 bounded source-task denial replay ACCEPTED; R01.2 schema/5 twelve-obligation artifact graph ACCEPTED; R01.3 relation-root V6 replay OPEN; R01.4 durable PostgreSQL→admission→SIR handoff PARTIAL; R01.5 full adversarial matrix OPEN; R02..R11 not accepted; no SCO until all eleven ACCEPTED |
| ODC-06 | Unified structural operation/meta-logic execution | ODC-03, ODC-04, ODC-05 | operations.py, OperationRegistry, runtime.py, ThinkGraph, MetaLogicContext | Continue composing P(S)/P_id + R(S_n) + P_task + P_exec + operation laws where task execution requires them; no duplicate runtime/graph engine | CORE RUNTIME + THINKGRAPH IMPLEMENTED + TESTED |
| ODC-07 | Canonical local result presentation and independent proof/readback closure | ODC-01, ODC-04, ODC-05, ODC-06 | locality.present_local_result; OpenDomainApplicationClosureAdapter; SIR V2 builder/compiler; protocol coordinator/readback contracts | Keep closure digest, scope/evidence/proof trace and readback bound. Protocol readback applies when protocol execution is requested; unsupported exits remain explicit | IMPLEMENTED + TESTED across local presentation and SIR/RuleProtocol path |
| ODC-08 | Three-axis incremental expansion and proof impact | ODC-01, ODC-07 | open_domain_scope.py, locality.py ScopeExpansionDelta, proof_revalidation.py, PostgreSQL revalidation stores/worker | Extend only for newly supported change axes or task dependency kinds; retain prior scope/proof history and selective revalidation | IMPLEMENTED + TESTED; durable PostgreSQL replay path exists |
| ODC-09 | S_target/P_task lifecycle and task/event completion | ODC-01, ODC-06, ODC-07 | TargetStructureContract, Event, ThinkGraph, runtime, protocol lifecycle coordinator | Further stable-structure/output-target algorithm work belongs to the separate SCO architecture units; do not duplicate the existing target/event lifecycle | CORE TARGET/EVENT LIFECYCLE IMPLEMENTED + TESTED |
| ODC-10 | Cross-domain reference application and adversarial acceptance | ODC-01..09 | Existing unknown-relation/out-of-scope/resource/conflict/expansion/replay tests; deployment identity protocol demo; three-domain closure matrix | Add real provider-backed domain scenarios when the operator provider bundle exists; keep unknown global domain outside the task-local closure | THREE-DOMAIN TASK-LOCAL CLOSURE MATRIX + ADVERSARIAL REGRESSION SUITE CI-VERIFIED (run 51965938651) |
| ODC-11 | Alpha packaging, deployment and operations | ODC-10 plus provider dependencies | FastAPI API boundary, AlphaProviderBundle, Dockerfile/Compose host, OIDC/JWKS and PostgreSQL adapters | Supply operator-reviewed provider bundle, credential-binding provider, secure subprocess isolation, KMS/HSM, real protocol execution/readback/compensation, TLS, observability, backup/DR/load/soak | ALPHA-01 API HOST IMAGE VERIFIED; LIVE PROVIDER DEPLOYMENT/OPERATIONS PENDING |


## 4. Already completed units that must not be repeated

| Existing unit | Verified scope | Resume rule |
|---|---|---|
| U12 PostgreSQL OpenDomain integration | Real PostgreSQL path and fail-closed relation handoff; environment derivation remained INCONCLUSIVE/UNKNOWN | Do not rebuild the same fail-closed integration. Add a distinct positive path only after relation proof semantics are complete. |
| U21 EAG-PS partial batch refresh/history/retry cap | Immutable attempts, partial-to-complete refresh, digest readback and exact historical batch replay patch | Do not reimplement refresh/history. Regression-test only when a real dependent change requires it. |
| U22 SEARCH_INCOMPLETE retry | Frozen-request retry and distinct incomplete status | Do not recreate retry plumbing. |
| U23 authenticated Protocol Handoff API | Route, authentication reuse, readiness and relation gate tests | Do not reimplement API. Deployment/production composition is a separate unit. |

## 5. Current branch activity log

| Checkpoint | Commit / evidence | Changes | Status |
|---|---|---|---|
| Live resume baseline | `aa63e59...` | Re-verified remote branch HEAD and repository pushed_at before this continuation; no later remote commit was present at that moment. | Historical resume point |
| ODC specification and architecture plan | commits through `04e352f...` | Added normative formal model V2, structural-computation orchestration algorithms V1, and combined ODC/SCO engineering registry. | Documentation synchronized |
| ODC-01 manifest-bound evaluator | `fcfcd8f...`; CI `51869916992` | Trusted manifest verifier, full result digest, package export. The first run was superseded while further work continued. | Superseded by subsequent commits |
| Plan/outcome separation | `7f6ef4a...`; CI `51870042391` | Manifest now contains status-independent TaskObligationDefinition records; runtime ClosureObligation statuses are separately digested. CI fully green. | TESTED |
| Task-only dependency closure | `1561063...` then test correction `d8b5632...`; CI `51870489234` | Iterative cycle detection; only required obligations form the dependency graph; optional NOT_REQUIRED records and their unrelated cycles do not expand or block task closure. A stale test assertion was corrected after CI exposed it. | TESTED; full CI green |
| Documentation handoff synchronization | `23e7c52...` | Updated README current stage, V1/V2 normative relationship, work-unit ledger and checkpoint; docs-only commit after the green code run. | SYNCHRONIZED |

## 6. Resume protocol


On interruption, resume in this order:
1. Re-query live API state and identify the latest commit actually pushed.
2. Read this ledger and the normative spec before planning.
3. Inspect commits since the recorded checkpoint and classify each as code, tests, docs, migration or isolated repair.
4. Read the implementation and tests for the current unit; run only missing or failing checks, not already accepted work.
5. Continue at the first unmet acceptance criterion in the earliest non-accepted unit.
6. Update the ledger in the same commit as every meaningful unit transition.


## 7. Separate post-ODC structural-computation stage

See `01_THEORY_AND_COMPUTATION/STRUCTURAL_COMPUTATION_ORCHESTRATION_ALGORITHMS_V1.md` and `00_PROJECT_CONTROL/OPEN_DOMAIN_AND_STRUCTURAL_COMPUTATION_ENGINEERING_REGISTRY_V1.md`. SCO-01..08 are separate from ODC-00..11. Do not mix full Nmind/ThinkGraph/Event, five-element necessity, S_target stabilization, instantaneous/non-instantaneous lifecycle, path planning or learning-memory implementation into ODC acceptance.

## 8. Five-axis preclassification integration subunit (2026-12-26)

- Added `structure_preclassification.py` as a task-relative five-axis assessment and branch-plan selector. It reuses the existing seven-step sequence identifier; it does not duplicate the reduction executor.
- The plan is not a proof. Each assessment, evidence reference and branch trigger requires independent verification. UNKNOWN/CONFLICT/INVALID suppresses the deterministic plan.
- `OpenDomainScopeSnapshot` binds the preclassification digest, object/identity/relation/temporary-local/time/limiting-scale boundaries. The scope resolver requires the signed target contract to carry the same preclassification digest.
- HMAC and Ed25519 target-contract signers both expose the digest field.
- Package export collision was corrected: the preclassification module's `ReductionBranch` no longer shadows the existing `locality.ReductionBranch` public API.
- The new planner test matrix covers static/dynamic × temporal independence, binary opposition, serial/synchronous multi-structure, temporary local ontology, non-decisional M1/M2, UNKNOWN/CONFLICT, type mismatch and independently verified branch triggers.
- Scope evidence-snapshot binding was added with an adversarial out-of-snapshot reference test. CI evidence for this last scope-binding change is the run triggered by commit `1bc2107...`; do not mark ACCEPTED until that run is green.


- Follow-up CI run `51887273137` for code commit `bd1f377d...` completed successfully across Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha PostgreSQL acceptance.


## 10. ODC-02A semantic hardening (2026-12-26)

- Preclassification contract schema is now `LCSE-STRUCTURE-PRECLASSIFICATION/1.1.0`.
- The canonical reduction plan preserves explicit branch-specific contracts: binary-opposition contract; temporary-local contract; protocol and paradox triggers; relation constraints; participant structure-reduction proof bindings; synchronization contract; shared semantic base; synchronous reducer.
- Verification roles are separated: assessment verifier, evidence verifier, branch-contract verifier, participant-proof verifier. Participant P(S) proof refs are never passed through the branch-contract verifier.
- NON_DECISIONAL keeps M3 core identity checks enabled while disabling only M3 complement exhaustiveness, aligned with `locality.bind_reduction_branch_meta_logic`.
- PARADOX_CONFLICT returns `UNSUPPORTED` until the typed paradox protocol exists; the closure adapter maps this to `UNDECIDABLE`, not DETERMINATE.
- CI run `51888997705`: 948 passed / 6 skipped on Python 3.11, with Python 3.12/3.13 green; PostgreSQL 16 integration green; Alpha Compose acceptance green.
- Still not end-to-end accepted: the verified plan has not yet been converted into a composite `ReductionAnchor` / `MetaLogicContext` binding consumed by the Nmind/kernel execution path. This is the next distinct subunit; do not rebuild the seven-step reducer, EAG-PS, P_id, or relation semantics.


## 11. ODC-02B — verified branch-plan to MetaLogicContext adapter

**Status: IMPLEMENTED + TESTED**

- New module: `src/lcse_nextgen/structure_reduction_branch_adapter.py`.
- Reuses the existing locality `ReductionAnchor`, `select_reduction_branch`, and `bind_reduction_branch_meta_logic`; it does not replace or fork them.
- Verifies the evaluation's preclassification/plan digest and the completeness of assessment, evidence, branch-contract and participant-proof verification refs.
- Builds branch decisions for the primary protocol branch and independently validates orthogonal temporary-local and multi-structure branches.
- Keeps the composition boundary explicit: NON_DECISIONAL + temporary-local/multi/binary-opposition is UNSUPPORTED pending a composition proof; paradox is UNSUPPORTED.
- Produces a typed `MetaLogicContext` and a canonical binding digest.

## 12. ODC-02C — apply verified binding to Nmind

**Status: IMPLEMENTED + TESTED**

- `apply_reduction_binding_to_nmind` applies the bound `MetaLogicContext` only when Nmind target and scope match the binding anchor.
- Appends plan digest, binding digest, primary branch and branch-decision list to Nmind trace.
- Same-plan/same-binding replay is idempotent; same-plan/different-binding replay is rejected.
- The kernel acceptance test confirms the bound Nmind passes `validate_nmind`.

## 13. ODC-02D — live application-pipeline handoff

**Status: ODC-02D.1/.2/.3 IMPLEMENTED + TESTED + POSTGRES-COMPOSED + SIR-INTEGRATED + CI-VERIFIED.**

- ODC-02B and ODC-02C are already implemented: the verified plan binds through the existing locality gate to MetaLogicContext, and apply_reduction_binding_to_nmind applies it with target/scope and replay guards. StructuralRuntime now consumes that binding before primary and independent kernel checking; tests cover UNKNOWN/UNSUPPORTED blocking and branch-binding failures.
- ODC-02D.1 adds an application-service preflight boundary. If a frozen scope carries structure_preclassification, a typed preflight evaluator is mandatory and must return an evaluation bound to the exact preclassification digest. UNKNOWN/CONFLICT/INVALID/UNSUPPORTED returns a typed non-execution result and the OpenDomainPipeline is not called. DETERMINATE is carried into the closure artifact.
- The new adversarial test verifies UNKNOWN preclassification prevents pipeline execution. Commit 31af89f...; CI run 51960266029 SUCCESS across Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose.
- ODC-02D.2 exposes the preflight evaluator through create_postgres_open_domain_application, so the durable PostgreSQL composition root can supply the same trusted evaluator. Commit c2271d1...; CI run 51960591754 was pending at this document synchronization and must be rechecked live.
- ODC-02D.3 now binds the determinate plan into OpenDomain SIR assembly. OpenDomainSIRBuildInput carries the scope-bound preclassification, evaluation and canonical plan to the trusted assembly provider. OpenDomainSIRBuilder re-verifies the scope first, requires a DETERMINATE evaluation whose plan exactly equals derive_plan(), and rejects a SIR context unless the target Nmind carries one matching STRUCTURE_REDUCTION_BRANCH_BINDING trace with exact plan/preclassification/scope digests, complete mapped branch decisions and branch-specific MetaLogicContext flags/statuses.
- The SIR boundary explicitly rejects unsupported paradox and unsupported non-decisional/special-branch combinations. The mapping from five-axis PlanBranch values to locality ReductionBranch decisions is explicit; orthogonal temporary-local + multi-structure paths are checked as two branch decisions.
- Focused tests cover standard, non-decisional, orthogonal temporary+multi, missing/mismatched binding and paradox rejection. Commits 5a59747 and 1663a15; CI run 51964580616 SUCCESS. Latest run 51964880566 also SUCCESS across Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose/image build.
- Do not rebuild the existing seven-step reduction workflow, EAG-PS, P_id, relation semantics, locality branch gate, or Nmind kernel. The SIR assembly boundary now enforces their existing branch-binding result.

## 14. Live recovery and exact continuation — 2026-12-26 14:24 UTC

- Repository API pushed_at: 2026-12-26T14:22:41Z.
- Branch HEAD at this checkpoint: c2271d159f6256799fe2d43b164c862db4602fd82aa7f70c157861a2f25e4bdb.
- Last fully green code commit: 31af89f9a21ad152b9c0374c07e06997e09b4d53167c33a805448ac0f34f4b12, Actions run 51960266029 SUCCESS (Python 3.11/3.12/3.13, PostgreSQL 16, Alpha Compose).
- Current latest commit c2271d1... adds PostgreSQL application factory wiring for the preflight evaluator; run 51960591754 was pending at checkpoint creation.
- Code audit confirms these are distinct layers, not duplicate engines: (1) application_closure.py generic typed task-local obligation evaluator; (2) application_closure_manifest.py trusted task-plan manifest and exact obligation-set binding; (3) open_domain_application_closure.py adapter projecting existing OpenDomain run/scope/evidence/proof state into manifest-bound closure and canonical local presentation; (4) structure_information_taxonomy.py + structure_information_evaluator.py four meta-classes, 24 types, orthogonal axes and task-relative five-element accounting; (5) structure_preclassification.py five-axis branch selection only, not taxonomy/evaluator or seven-step reducer; (6) structure_reduction_branch_adapter.py composes verified branch plan with existing locality/meta-logic and Nmind contracts, not a reducer.
- ODC-02 taxonomy/evaluator code and tests are present (9 evaluator tests, 9 taxonomy tests) and are IMPLEMENTED + TESTED; production application composition and complete task-specific proof acceptance remain separate gates.
- Existing core assets independently inspected: locality.py branch selection and local presentation; eag_ps.py finite P(S) generation/certification; ps_identity.py P_id reduction/receipt/contract lifecycle; relation_semantics.py relation preconditions/contracts; ecological_relation_semantics.py typed ecological verification; operations.py operation registry/law receipts; thinkgraph.py graph scheduling/budget planning. Reuse these; do not create competing implementations.
- The repository currently has a PostgreSQL/Compose acceptance harness, not an API-serving Alpha deployment. Alpha production composition, real identity/provider integration and operational controls remain future deployment work.


## 15. Code-audit correction: existing ODC core assets (2026-12-26 14:27 UTC)

The previous PARTIAL labels in the baseline table describe incomplete ODC acceptance, not absence of prior implementation. A direct source/test audit confirms substantial existing functionality; do not rebuild it.

| Work unit | Existing source assets | Existing focused tests | Accurate continuation boundary |
|---|---|---:|---|
| ODC-03 reduction workflow | OpenDomainScopeSnapshot, locality.ReductionAnchor/select_reduction_branch/bind_reduction_branch_meta_logic, EAG-PS finite candidate/proof engine, P_id projector/reducer, and the seven-step sequence identifier reused by the preclassification planner | locality 41; EAG-PS 32; P_id 25 | Reuse the distributed existing workflow. Only add missing orchestration/typed stage handoff required by the integrated application; do not create another seven-step reducer. |
| ODC-04 P(S)/P_id | eag_ps.py finite generation, minimum search, positive/nonexistence certificates and independent checkers; ps_identity.py source projection, receipts, scoped contracts, durable replay and renewal | EAG-PS 32; P_id 25 | Core engine is implemented/tested. Remaining work is only task-required proof binding and integrated acceptance for each selected type/scope. Bounded-language incompleteness remains explicit. |
| ODC-05 R(S_n) | relation_semantics.py typed relation contracts/preconditions; ecological_relation_semantics.py independent semantic verification; ecological admission/replay/coordinator and PostgreSQL artifact stores | relation semantics 22; ecological semantics 7; admission/replay tests also exist | Several relation families have executable semantics; unsupported or unformalized relations remain UNKNOWN/INCONCLUSIVE. Implement only relations required by the task. U12 fail-closed relation gate is not to be rebuilt. |
| ODC-06 operations/runtime | operations.py signed operation registry/law receipts; runtime.py Nmind validation with primary and independent checker agreement; thinkgraph.py dependency waves, conflict footprints, budget and termination gates | operations 13; runtime 15; ThinkGraph 13 | Core operation and planning engines are implemented/tested. Remaining work is composition with the verified task plan and actual OpenDomain/SIR path, not a new runtime or graph planner. |
| ODC-07 presentation/readback | locality.present_local_result; SIR V2 builder/validator; SIR-to-RuleProtocol compiler; protocol coordinator and signed readback/compensation contracts | locality 41; SIR V2 protocol 9; protocol coordinator 9; OpenDomain protocol bridge 2 + PostgreSQL bridge 1 | Existing canonical local presentation and protocol readback path are real assets. Remaining work is proving one uninterrupted closure/evidence/trace/readback binding across all application exits and production providers. |
| ODC-08 incremental closure | ScopeExpansionDelta, proof-impact assessment, proof_revalidation plan/worker, durable PostgreSQL stores and replay | locality 41; proof revalidation 15; OpenDomain pipeline 39 | Core incremental proof impact/revalidation exists. Remaining work is task-local end-to-end change-axis recompute and retained-history acceptance; do not rebuild revalidation. |
| ODC-09 target lifecycle | TargetStructureContract, Event, ThinkGraph planning, protocol lifecycle state machine and durable coordinator | runtime 15; ThinkGraph 13; protocol coordinator 9 | Core target/operation/event lifecycle pieces exist. Remaining work is to bind S_target intent/conditions/path/result and stable-state criteria across the complete OpenDomain-to-protocol execution. |

Test counts are named test functions in the audited current branch, not an aggregate claim of acceptance. The latest full CI run below remains the executable gate evidence.


## 16. PostgreSQL composition completion for task-relative evaluators — 2026-12-26 14:37 UTC

- PostgreSQL application composition now exposes and forwards three trusted dependencies: the task-relative four-meta-class/24-type/five-element evaluator, the five-axis preclassification preflight evaluator, and the manifest verifier plus verifier identity.
- The superseded post-run-only preclassification resolver was removed. There is now one canonical preflight resolver; when a scope contains preclassification, it is mandatory, digest-bound, and must produce a canonical plan equal to StructurePreclassification.derive_plan(). A DETERMINATE result must also carry one valid classification digest per participant and all expected verified assessment/evidence/trigger/participant-proof refs.
- A forged DETERMINATE result without a plan is explicitly rejected before OpenDomainPipeline execution. UNKNOWN and other non-DETERMINATE results remain explicit non-execution outcomes.
- Commits: 7ae5a16 (remove obsolete resolver), ffbc307 (PostgreSQL factory evaluator/verifier wiring). Latest CI run 51961987193 SUCCESS across Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose.


## 17. ODC-02D closure — 2026-12-26 15:03 UTC

- ODC-02D.1: verified task preflight blocks non-DETERMINATE classifications before OpenDomainPipeline.
- ODC-02D.2: PostgreSQL application factory forwards the preflight evaluator, task-relative structure-information evaluator, and manifest verifier.
- ODC-02D.3: SIR build input carries the canonical plan; the SIR builder requires a matching Nmind branch-binding trace and checks branch-specific MetaLogicContext, including non-decisional and orthogonal temporary/multi paths. Unsupported paradox/special compositions are rejected.
- Focused SIR branch-binding tests: 6. OpenDomain application preflight tests: 2. Latest full CI run 51964880566 SUCCESS.
- ODC-02D is now COMPLETE for the implemented OpenDomain -> closure -> SIR/ThinkGraph assembly path. This does not claim every relation family is implemented or that Alpha providers/Production GA are complete.


## 18. ODC-10 cross-domain acceptance baseline — 2026-12-26 15:12 UTC

- Added a three-domain closure matrix (finance/account, logistics/inventory-item, workflow/work-item) using distinct semantic predicates and task-local scopes. Each returns deterministic application closure while explicitly leaving the enclosing object domain not globally closed.
- Existing acceptance cases in the same application test module continue to verify required-unknown relation handling, out-of-scope reporting/expansion policy and explicit non-deterministic status. Existing conflict, resource-budget, incremental proof-impact and replay tests remain part of the CI suite.
- CI run 51965938651 SUCCESS across Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose/API image build.
- ODC-00..10 code-level application closure acceptance is complete for the currently implemented relation/runtime/provider interfaces. This is not a claim that every possible relation family or every domain algorithm has been implemented; unsupported task-required relations remain UNKNOWN/INCONCLUSIVE. ODC-11 live provider deployment remains separate.



## Authoritative continuation addendum — 2026-12-27 (supersedes stale rows above)

**Live branch:** `research/open-domain-application-closure-2026-12-26`  
**Audited HEAD before this documentation update:** `3f8dadbd42f5f8888cc210546c700b28c7b57d89f348ca712c7136136b854361`  
**Repository API pushed_at:** 2026-12-26T15:59:58Z.  
**Latest CI at audited HEAD:** run 51971910503 SUCCESS; Python 3.11/3.12/3.13, PostgreSQL 16, Alpha Compose acceptance and Alpha API image build all green.

### ODC closure decision

ODC-00 through ODC-10 are **CLOSED / ACCEPTED for task-local application-closure scope** at this branch baseline. This is not a claim of global ontology closure, all-domain provider completeness, or that every ecological relation family is formalized. ODC-11 remains **PARTIAL / NOT ACCEPTED FOR PRODUCTION**: Alpha PostgreSQL acceptance and API image build are verified, but real provider deployment and production operations are not.

ODC-05 is closed as a bounded relation-kernel unit with an explicit per-kind status matrix, not as a claim that all thirteen source relations are formalized. The system MUST NOT scan or evaluate the thirteen relations on every structural operation. It resolves a relation only when the task's declared dependency requires one. Before admitting that relation to recognition/proof/execution, the selected kind must have a versioned formal semantic contract and independent checker. A listed enum, schema, cardinality signature, precondition-ready status, proof-ref string or caller boolean is not a formal semantics proof.

### ODC-05 — exact thirteen-relation formalization status

The source taxonomy contains thirteen same-rank ecological relation forms. The special `LOGICAL_ABSOLUTE_DOMAIN` is a separate-rank placeholder and is excluded from the thirteen; it is not an ordinary graph edge.

| # | Relation | Audited status at HEAD | Engineering disposition |
|---:|---|---|---|
| 1 | LOGICAL_ENVIRONMENT_DERIVATION | DECLARED_NOT_FORMALIZED; substantial proof scaffold exists but counterfactual CA witness/root closure is explicitly unresolved | Keep fail-closed; complete only as ODC-05-R01 with formal denial semantics, independent proof and adversarial tests |
| 2 | LOGICAL_ENVIRONMENT_EVOLUTION | DECLARED_NOT_FORMALIZED; first-wave precondition scaffold only | ODC-05-R02; no inference from derivation semantics |
| 3 | LOGICAL_NECESSARY_CAUSAL_POSITION_GENERATION | DECLARED_NOT_FORMALIZED; first-wave obligation scaffold only | ODC-05-R03; prove order, irreversibility, uniqueness and no external environment |
| 4 | LOGICAL_SET_RELATION | DECLARED_NOT_FORMALIZED | ODC-05-R04; prove set/child identity and asymmetric CA rules |
| 5 | LOGICAL_BOUNDARY_MUTUAL_EXCLUSION | FORMALIZED in bounded finite extensional semantics | ACCEPTED only for frozen CLOSED_PROVEN object universe, independently verified participant P_id and declared scope |
| 6 | LOGICAL_BINARY_OPPOSITION | FORMALIZED in bounded closed-complement semantics | ACCEPTED only for exactly two participants and exhaustive closed-universe partition |
| 7 | LOGICAL_CORRESPONDING_MAPPING | DECLARED_NOT_FORMALIZED | ODC-05-R05 |
| 8 | LOGICAL_ISOMORPHISM | DECLARED_NOT_FORMALIZED | ODC-05-R06; do not conflate isomorphism with identity |
| 9 | LOGICAL_INTERACTION | DECLARED_NOT_FORMALIZED | ODC-05-R07 |
| 10 | LOGICAL_SYMBIOSIS | DECLARED_NOT_FORMALIZED; first-wave obligation scaffold only | ODC-05-R08; synchronous mutual necessity, not causal sequencing |
| 11 | LOGICAL_FAMILY_STRUCTURE | DECLARED_NOT_FORMALIZED | ODC-05-R09 |
| 12 | LOGICAL_PARASITIC_CONSTRAINT | DECLARED_NOT_FORMALIZED | ODC-05-R10 |
| 13 | LOGICAL_RECURSION_SELF_REFERENCE_FEEDBACK | DECLARED_NOT_FORMALIZED | ODC-05-R11; feedback must preserve local self-consistency and termination/balance contract |

**Implementation audit correction:** `ecological_relation_semantics.py` declares its executable semantics to cover only boundary exclusion and binary opposition; `ecological_relation_availability()` returns FORMALIZED only for those two kinds. `resolve_ecological_relation_preconditions()` has first-wave obligation shapes for environment derivation, environment evolution, necessary causal-position generation and symbiosis, but READY_FOR_PROOF_CHECK is not formalization or proof. The environment-derivation verifier contains a substantial partial path but explicitly returns inconclusive when counterfactual CA witness semantics/root closure are missing. The other seven kinds have no relation-specific complete verifier. Generic `RelationKind` vocabulary is a separate graph vocabulary and cannot substitute for these thirteen.

### ODC-05 proof gate contract

For a task-required relation kind, the gate requires: (1) participant structures have independently verified P(S)/P_id within the frozen scope; (2) relation identity and participants are separately bound; (3) R(S_n) is derived from participant exclusive boundaries, not circularly from the relation label; (4) scope/rank/time/precision/parameter and evidence snapshot are bound; (5) relation-specific positive and denial/counterfactual proof obligations are independently checked; (6) minimality/non-substitutability and collapse/CA consequences are checked where required by the source definition; (7) proof references resolve to checked certificate nodes and their transitive source closure; (8) unsupported, stale, contradictory or incomplete cases remain UNKNOWN/INCONCLUSIVE and cannot reach SIR/RuleProtocol as satisfied relations.

No new relation kinds may be added under ODC-05. ODC-05-R01..R11 are tracking IDs for the eleven existing unformalized taxonomy entries only; they are not additional relation types. Each subunit must have one semantic contract, one independent verifier/checker profile, positive/negative/boundary tests, proof replay, scope invalidation tests, and a recorded acceptance decision. No generic predicate may be reused to falsely certify different relation semantics.

### Closeout rule

ODC-00..10 remain closed for their declared task-local boundaries. ODC-05 relation backlog is explicitly tracked and is not a reason to reopen completed ODC-01..10 infrastructure. Reopen only the affected ODC-05-Rxx when its formalization is actually needed by a declared task or when the user explicitly authorizes completion of the entire thirteen-kind taxonomy. ODC-11 production deployment remains separate.


## Authoritative ODC-05 program completion correction — 2026-12-27

The previous addendum's “reopen only when a task requires it” disposition is superseded by the user's explicit instruction to complete the entire eleven-kind backlog before SCO. The eleven are program-required, while per-operation relation scanning remains prohibited.

New normative draft: `01_THEORY_AND_COMPUTATION/ODC_05_ELEVEN_RELATION_FORMAL_SEMANTICS_V0_1.md`. It supplies distinct truth conditions, nearest-neighbor exclusions and R(S_n) obligations for R01..R11. Status is only SPECIFIED / NOT IMPLEMENTED. None of the eleven is yet ACCEPTED. ODC-05 is OPEN until each relation has an executable semantics implementation, persisted typed witness, independent proof replay, negative/boundary/adversarial tests, scope invalidation and admission gate acceptance. Do not move to SCO before all eleven close.

ODC-00..04 and ODC-06..10 are not reopened; reuse their existing application closure, P(S)/P_id, proof replay, runtime, SIR and persistence foundations. ODC-11 production hardening remains separate.


## ODC-05-R01 implementation audit checkpoint — 2026-12-27

Live branch audit at HEAD `f5ffce1ce20e6542948dac6d29d02b5aac4752a77c08129101159d0a7dfe7893` confirmed that R01 already has a substantial implementation path in `ecological_relation_semantics.py`: frozen environment parameter boundary binding; baseline/current P_id projection comparison; source-core preservation/non-alienation; participant and target independence; R(S_n) element obligation witnesses; and per-target denial witness scope/evidence binding. This work is reused, not duplicated.

The R01 verifier is intentionally not enabled: `ecological_relation_availability()` still returns DECLARED_NOT_FORMALIZED for R01, so the public semantic verifier exits INCONCLUSIVE before entering the derivation path. The internal path also requires an end-to-end independently replayed relation-root certificate and source-core counterfactual proof fixture; a component witness alone is insufficient. Do not change availability until those end-to-end gates pass.

Added component tests at `tests/nextgen/test_ecological_environment_denial_witness.py` for witness round-trip/digest binding, tamper rejection, UNKNOWN/CONFLICT closure, and actual source-core falsification. These tests are supporting evidence only; they do not mark R01 IMPLEMENTED/INTEGRATED/ACCEPTED. Next required unit: construct a real R01 relation fixture using existing P_id, proof-reference attestation, relation artifact, compositional certificate and admission/replay stores; prove positive and adversarial counterfactual cases; then enable only R01 in the availability registry after all tests pass.



## Live program gate correction — 2026-12-27 (supersedes prior optional wording)

Taxonomy count is **13**, not 11: two bounded relations are already formalized and eleven are not. ODC-05-R01..R11 are identifiers for the eleven unfinished members of the thirteen-kind taxonomy. The separate-rank `LOGICAL_ABSOLUTE_DOMAIN` is not part of the thirteen.

The user has explicitly required all eleven remaining relations to reach ACCEPTED before SCO begins. This is now the mandatory project sequence. The runtime must still skip relation evaluation when a task declares no relation dependency, and must evaluate only selected relation kinds; completing the kernel does not mean scanning all thirteen per operation.

Live HEAD at the latest audit: `adcf4236f6c741a358bba7f753af62890629955c18a5df889014abb719640e38`; repository API `pushed_at`: `2026-12-26T18:43:38Z`; CI run `51991754069` SUCCESS across Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose/API image validation.

R01 is PARTIAL: existing semantic verifier and typed counterfactual witness component exist; latest added component tests pass, but public availability remains DECLARED_NOT_FORMALIZED. Relation-root certificate, end-to-end positive/negative counterfactual replay and admission acceptance remain outstanding. R02..R11 are SPECIFIED in V0.1 draft only, not implemented/accepted. Do not mark any of the eleven ACCEPTED based on draft truth conditions or precondition scaffolds.



## R01 continuation checkpoint — 2026-12-27 recovery

- Live code HEAD: `fa1ad710e9b4060c68d60608729061d186b5aa9e05537e289b0e02c2fc74de78`; repository API `pushed_at=2026-12-26T19:05:46Z`.
- Parent `bc0d87f...` corrected the R01 semantic contract/implementation mismatch: environment derivation accepts one source and one or more independently identified targets. The plural root binding is canonical; the singular binding remains only for historical one-target certificates. Per-target counterfactual denial coverage remains mandatory.
- Commit `0f9d30c...` separated four-valued conflict from unknown in participant P_id projection and counterfactual denial-witness validation. Conflict now remains an explicit `EcologicalRelationSemanticStatus.CONFLICT`; unknown remains inconclusive. This is a semantic-state correction inside ODC-05-R01, not a new work unit.
- The first run for `0f9d30c...` exposed two existing compatibility assertions requiring the legacy `TRUTH_TABLE_NOT_CLOSED` diagnostic for UNKNOWN. Commit `fa1ad71...` retained that diagnostic alongside the more precise UNKNOWN/CONFLICT codes; no tests were weakened.
- CI run `51994415032` for `fa1ad71...` is **SUCCESS**: Python 3.11/3.12/3.13, PostgreSQL 16 tenant RLS/store integration, and Alpha Compose/API image validation all passed.
- R01 status remains **PARTIAL — not ACCEPTED**. The public availability registry remains `DECLARED_NOT_FORMALIZED`. This checkpoint does not establish a complete relation-root certificate, full independent V6 replay/admission success, or PostgreSQL persisted end-to-end relation witness.
- Next acceptance work remains inside existing ODC-05-R01: complete the real root-certificate and typed-obligation witness path; independently replay positive and per-target negative counterfactual proofs through the worker/V6 bundle; verify admission gate, artifact/certificate readback, durable PostgreSQL audit state, source/target/sibling identity independence, tamper/revocation/scope invalidation and failure states. Only then may R01 be marked ACCEPTED and its availability enabled.
- R02–R11 remain SPECIFIED only. No SCO work has started. ODC-01–ODC-10 are reused and must not be rebuilt; only concrete regressions may reopen their code.


## Live R01 recovery checkpoint — 2026-12-27 (API re-verified)

- Repository API `pushed_at=2026-12-26T19:10:43Z`; branch `research/open-domain-application-closure-2026-12-26`; live HEAD `224e2718577d0808bb40176b2c4815c19990999291a58203b9d09f8157af3b36`.
- Latest Actions run `51995021490` for this exact HEAD: **SUCCESS**. The preceding R01 conflict-state compatibility run `51994699352` and conflict propagation run `51994415032` also succeeded. The current-head run is the acceptance evidence for the latest code/test tree.
- Commit `224e271` adds an end-to-end semantic-path regression: a counterfactual denial witness whose source P_id truth table is CONFLICT must return `EcologicalRelationSemanticStatus.CONFLICT`, not UNKNOWN/INCONCLUSIVE. This complements the earlier typed-witness state test.
- R01 semantic code now handles one source with one-or-more targets, canonical plural root target binding, per-target counterfactual denial witness coverage, and separate CONFLICT versus UNKNOWN states. The current multi-target regression directly tests the root-binding helper; a full multi-target relation fixture has not yet been independently accepted.
- Source audit confirms that the V6 bundle, independent checker, relation artifact, replay service, coordinator and admission gate components already exist. However, the present coordinator/replay-service tests use test doubles for the replay/gate/worker boundaries, while the semantic fixture uses synthetic certificate-like objects. Their existence is not equivalent to a real R01 end-to-end execution.
- **R01 remains PARTIAL — NOT ACCEPTED.** No claim is made that the relation-root certificate has passed a real V6 independent checker round-trip, that the coordinator has completed a non-mocked replay-to-admission pass, or that the complete R01 artifact/witness trail has passed durable PostgreSQL write/readback and tamper/revocation/scope-invalidation acceptance.
- R02–R11 remain SPECIFIED only. No SCO work is authorized or started. The mandatory sequence remains R01 E2E closure → R02–R11 independent implementation/acceptance → all-thirteen relation acceptance → ODC-05 formal close → SCO.
- Next implementation task remains inside ODC-05-R01: compose and exercise a real typed relation-root certificate + V6 bundle using the existing artifact, source-attestation, checker, replay and admission components; remove mocks at the integration boundary; then add durable PostgreSQL readback and adversarial cases. Do not create a parallel replay engine or duplicate ODC-08 infrastructure.


## 14. Live R01 continuation checkpoint — 2026-12-27 (API re-verified)

- Repository API pushed_at: 2026-12-26T19:16:27Z; branch research/open-domain-application-closure-2026-12-26; live HEAD f669e4cf91cd24477a1ca11cb0ef331977c9b476f4938e8a1ec673525c14f54c.
- Current-head Actions run 51995704040 completed SUCCESS. All five jobs passed: Python 3.11, 3.12, 3.13, PostgreSQL 16 tenant/RLS/store integration, and Alpha Compose/API image validation.
- Commits after the prior f4801587 checkpoint are preserved and audited: bc0d87f supports one source to multiple independent targets; 0f9d30c and fa1ad71 preserve distinct CONFLICT/UNKNOWN semantics and compatibility; 224e271 adds a counterfactual semantic-path conflict regression; f669e4c synchronizes this live checkpoint.
- R01 code currently contains a substantial semantic verifier, multi-target root binding, typed per-target denial witness validation, nested P_id source attestation verification, V6 proof-source closure, independent replay worker, admission gate/coordinator and artifact persistence foundations. These are existing assets to compose, not parallel implementations to recreate.
- R01 remains PARTIAL / NOT ACCEPTED. ecological_relation_availability(ENVIRONMENT_DERIVATION) remains DECLARED_NOT_FORMALIZED. A more complete existing integration asset was found and is reused: tests/nextgen/test_ecological_local_proof_attestation.py builds two real participant P_id receipts, a relation-root certificate/artifact, V6 bundle, subprocess independent checker and tamper cases; tests/nextgen/test_postgres_migrations.py::test_postgres_ecological_v6_source_dag_root_readback_end_to_end composes PostgreSQL artifact/identity/proof stores, the actual replay worker, coordinator and admission gate. However, that fixture is deliberately rejected as INCONCLUSIVE at the relation root while R01 is unavailable, and its artifact has only the older minimal obligation set (e.g. SOURCE_CORE_PRESERVED), not the complete current R01 obligation/witness set, parameter-boundary proof, per-target denial certificates and independently replayed positive/negative counterfactual closure. The Postgres orchestration asserts root INCONCLUSIVE and blocks SIR/handoff. Existing coordinator/replay-service unit tests still use doubles; the Postgres integration is real for the current partial source-DAG path, not R01 semantic acceptance. Current multi-target coverage tests the root binding helper, not a full multi-target relation proof.
- The next work stays inside ODC-05-R01: extend/rebuild the existing two-P_id fixture into the complete current R01 contract (baseline source P_id attestation, frozen environment parameter boundary, all twelve typed obligations, source-core preservation/non-alienation witnesses, participant/target/sibling independence, R(S_n) established/minimal/non-substitutable witnesses, and one denial certificate per target); execute the resulting root certificate through the existing subprocess V6 checker, durable replay coordinator and admission gate; then prove PostgreSQL readback, revocation/tamper/scope invalidation and multi-target adversarial behavior. Reuse the existing Postgres integration instead of building another orchestration path. Do not enable R01 availability until these pass.
- R02–R11 remain SPECIFIED only. The mandatory sequence remains R01 E2E closure → R02–R11 independent implementation and acceptance → thirteen-kind confusion/combination and regression acceptance → ODC-05 formal close → SCO.


### R01 audit refinement — existing real V6/PostgreSQL path

The earlier checkpoint wording that implied there was no real V6/PostgreSQL ecological integration path was too broad. The existing real path is `test_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding` plus `test_postgres_ecological_v6_source_dag_root_readback_end_to_end`. It exercises real P_id receipt generation, typed relation artifact/certificate, V6 bundle hydration, subprocess independent checking, source proof DAG replay, PostgreSQL stores, coordinator and admission gate. It is not R01 acceptance: the fixture predates the full R01 witness/obligation contract and the root is expected to remain INCONCLUSIVE. This distinction is now authoritative for continuation and prevents duplicating the existing integration harness.



## ODC-05-R01 child-unit register — live audit 2026-12-27

This decomposition introduces **acceptance-boundary child IDs under the existing ODC-05-R01**; it does not create new relation kinds, duplicate the existing R01 semantic engine, or authorize a parallel V6/PostgreSQL harness. The parent R01 remains PARTIAL / NOT ACCEPTED. Child status is evidence-scoped: a component test is not end-to-end acceptance.

| Child ID | Unique acceptance boundary | Existing owner paths/assets (reuse) | Audited status | Closure evidence still required |
|---|---|---|---|---|
| ODC-05-R01.1 | R01 semantic kernel: environment boundary, baseline/current P_id preservation, non-alienation, independence, R(S_n), per-target denial | `src/lcse_nextgen/ecological_relation_semantics.py`; `tests/nextgen/test_ecological_environment_derivation.py`; `tests/nextgen/test_ecological_environment_denial_witness.py` | IMPLEMENTED / PRIVATE-COMPONENT-TESTED. The positive `_world()` fixture exercises all 12 typed obligations and the private verifier returns PROVEN. Public API remains fail-closed because availability is DECLARED_NOT_FORMALIZED. | Convert the positive proof inputs to the canonical durable relation artifact/certificate form; prove public verifier equivalence after replay; retain all negative and four-valued tests. |
| ODC-05-R01.2 | Canonical durable R01 root artifact and typed witness graph | `ecological_relation_replay.py`; `postgres_ecological_relation_proof_artifact_store.py`; `proof_certificate_v2.py`; `tests/nextgen/test_ecological_environment_derivation.py` | **ACCEPTED** at canonical typed artifact/witness-graph boundary. Full schema/5 artifact, 12 typed obligation nodes, typed proof-reference nodes, digest-bound root, typed per-target denial certificate and bounded `ProofCertificateV2` DAG are constructed. `validate`, `validate_against`, private semantic PROVEN and full artifact-body → PostgreSQL parser hydration/content-digest round-trip pass. | Closed by code HEAD `71a40ab41fa399459f864baab8575eefce922fd188ef0eba0e9a9ae046c9b0ec`, focused test `test_environment_derivation_schema5_artifact_is_a_complete_typed_certificate_graph`, CI `52012299356`. V6 independent replay, full PostgreSQL put/get readback and admission/handoff are explicitly separate in .3/.4; parent R01 remains PARTIAL. |
| ODC-05-R01.3 | Signed transitive source closure and independent V6 subprocess replay | `tests/nextgen/test_ecological_local_proof_attestation.py`; existing `_build_local_source`, V6 builder, trust profile, subprocess checker and replay worker | PARTIAL. Real participant P_id receipts and source DAG C→B→A are independently replayed; source proofs PASS, while the relation root remains INCONCLUSIVE because R01 is unavailable and the artifact is incomplete. | Extend the existing fixture (do not create a second harness) so the complete R01 root and all direct/nested source attestations replay to a positive relation-root PASS; prove forged, missing, stale and mismatched sources fail. |
| ODC-05-R01.4 | Durable PostgreSQL readback, replay coordinator, admission decision and SIR/handoff gate | `tests/nextgen/test_postgres_migrations.py::test_postgres_ecological_v6_source_dag_root_readback_end_to_end`; existing identity/proof/artifact stores, replay worker, coordinator and admission gate | PARTIAL. Real PostgreSQL orchestration and durable readback exist for the partial source-DAG path; the relation root is INCONCLUSIVE and correctly blocks SIR/handoff. | Reuse and extend this exact integration to persist/read back the complete positive R01 artifact/witness graph, prove admission SATISFIED only after independent PASS, and assert permitted downstream handoff only after authorization. |
| ODC-05-R01.5 | R01 adversarial, revocation, scope invalidation and full multi-target acceptance | Existing denial-witness, semantic adversarial, proof-source tamper, revocation, scope and root-target-binding tests | PARTIAL. Component-level tamper/UNKNOWN/CONFLICT checks and plural root-binding helper tests exist; they do not establish a complete multi-target R01 proof through V6 and PostgreSQL. | Add full multi-target positive/negative replay; per-target denial coverage; tamper, revocation, changed parameter/evidence/rule/scope and sibling-substitution cases; preserve UNKNOWN versus CONFLICT; all must fail closed at admission. |

### R01 integration facts that govern continuation

- The positive private semantic fixture is `tests/nextgen/test_ecological_environment_derivation.py::_world()`; its `test_environment_derivation_recomputes_source_p_id_preservation_and_target_independence` directly calls `_environment_derivation_semantics` and asserts PROVEN. It already constructs the 12-obligation witness set, frozen environment parameter boundary, baseline and expanded P_id projections, R(S_n) element proofs, and a target-denial witness. This is semantic-component evidence, not a real independent replay.
- The real source-closure fixture is `tests/nextgen/test_ecological_local_proof_attestation.py::_run_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding`. It already produces real P_id receipts, a transitive local-proof DAG, V6 bundle hydration, subprocess independent checking and tamper cases. Its current relation artifact has only the older `PARTICIPANTS_HAVE_P_ID` and `SOURCE_CORE_PRESERVED` obligations and no complete environment boundary / 12-obligation / per-target denial closure.
- The existing PostgreSQL integration `test_postgres_ecological_v6_source_dag_root_readback_end_to_end` composes PostgreSQL identity, proof and relation-artifact stores, the durable replay worker, coordinator and admission gate. It intentionally observes relation-root INCONCLUSIVE and verifies that SIR construction and protocol handoff are blocked.
- Therefore the single next integration seam is **compose the complete `_world()` R01 semantic proof contract into the existing real signed-P_id/V6/PostgreSQL path**. Do not rebuild the semantic kernel, source-DAG checker, V6 bundle, replay worker, PostgreSQL stores, coordinator, or admission gate. Do not create another end-to-end harness.
- Parent R01 availability must remain DECLARED_NOT_FORMALIZED until child units .1–.5 have their required evidence and the public relation-root V6 replay → PostgreSQL readback → admission/handoff chain is positively and adversarially accepted.

### Child-unit sequencing and release traceability

Execute .1 verification → .2 durable artifact/witness closure → .3 independent V6 replay → .4 PostgreSQL/admission integration → .5 full adversarial and multi-target acceptance. A child may be marked ACCEPTED only with its own exact commit, focused test evidence and CI run; the parent R01 is ACCEPTED only when all five child boundaries close. Shared infrastructure is referenced by these IDs, never copied into new modules or duplicate test harnesses. R02–R11 remain untouched until R01 is fully accepted.


### R01.2 implementation increment — 2026-12-27

The following work extends the existing canonical artifact/replay/store assets; it does not create a second R01 engine or a parallel E2E harness.

- Added EcologicalEnvironmentDenialProofBinding and EcologicalEnvironmentDerivationArtifactBinding to src/lcse_nextgen/ecological_relation_replay.py. The typed R01 payload commits the source and canonical target set, frozen environment parameter boundary, baseline P_id parent/proof/receipt/contract/scope/certificate/candidate-language bindings, baseline and expanded source projection digests, target projection digests, and one denial witness binding per target.
- Added ecological relation proof artifact schema lcse-ecological-relation-proof/5. It is R01-only, requires the typed environment derivation binding, validates target and denial coverage, includes the binding in the content address, and requires the relation-root certificate assignment to bind its digest, source, target set and parameter-boundary digest. Existing schemas 2/3/4 remain supported without silently acquiring schema/5 semantics.
- The private R01 semantic verifier now compares a schema/5 artifact binding against the baseline receipt and source-core parent, independently recomputed baseline/current source projections, each target projection, the exact frozen parameter boundary, and the exact counterfactual denial witness bodies obtained from the direct proof attestations. Mismatch rejects; no public availability was enabled.
- PostgresEcologicalRelationProofArtifactStore._artifact_from_payload now hydrates the nested typed R01 binding and denial witness records. This is parser/readback-shape support, not yet proof of a positive real PostgreSQL R01 write/readback.
- Added tests test_environment_derivation_artifact_binding_is_canonical_and_target_complete (including tamper rejection) and test_postgres_artifact_hydration_roundtrips_versioned_r01_binding.
- CI [52006551050](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52006551050) passed all five jobs at code HEAD 2fc0d7927b65c62fbd287a518939e1f54543d8e07da8c66224c1f14ca90bdfd2.
- Acceptance status remains PARTIAL. The existing real V6/PostgreSQL fixture still has the legacy minimal two-obligation artifact and is intentionally INCONCLUSIVE. Schema/5 is not yet assembled from the full 12-obligation certificate in that real fixture; no positive V6 replay, positive durable PostgreSQL readback, SATISFIED admission or authorized SIR/handoff has been demonstrated.
- Next work is to extend _run_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding and test_postgres_ecological_v6_source_dag_root_readback_end_to_end in place: construct all twelve real typed obligation nodes and all per-target denial certificates, seal schema/5, verify exact source-reference DAG bindings, then run the existing subprocess checker/replay/coordinator/admission/PostgreSQL readback chain. Preserve the negative fail-closed case and add positive and tamper/revocation/scope invalidation cases. Do not introduce a parallel harness.


### R01.2 validation-hardening increment — 2026-12-27

- Code HEAD 8f74ff3d2eb69b0b064b6a2a21d4ccd4af260f1eff8224cd3da963e526916cae; API pushed_at 2026-12-26T20:53:34Z.
- CI [52007175472](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52007175472) passed all five jobs.
- The schema/5 R01 binding now rejects malformed environment-boundary shapes/digests, noncanonical or malformed target-projection tuples, missing/duplicate/non-target denial proof bindings and invalid witness bindings. New adversarial assertions cover malformed target digests and absent denial coverage.
- ODC-05-R01.2 remains PARTIAL, not accepted. The full 12-obligation artifact still needs to be assembled into the existing real signed P_id/V6/PostgreSQL fixture, independently replayed, persisted/read back, and carried through admission/handoff. Do not create another harness.


### R01.2 validate_against binding increment — 2026-12-27

- Code HEAD 35449b55ac3d18f81bff5f2d62935890fb308f21ee990ce5b93139fcc52b275d; API pushed_at 2026-12-26T20:59:21Z.
- CI [52007819524](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52007819524) passed all five jobs.
- Schema/5 validate_against now executes the typed proof-reference-node binding checks (proof ref, source identity, rule, output effect/digest, relation scope/evidence/rule snapshots) rather than skipping them; it also binds the schema/5 environment boundary to the exact EcologicalRelationConstraint boundary and expanded scope/evidence/rule snapshot digests.
- R01.2 remains PARTIAL. The complete 12-obligation canonical artifact graph still needs to be constructed and accepted in the existing R01 proof fixture, then composed into the existing real V6/PostgreSQL path. No R01 acceptance or public gate enablement.


### R01.2 digest-bound certificate transport increment — 2026-12-27

- Code HEAD ba7d3399d392e89fc0af94ebdc203a81a0352a5b5fdaa7e84c1b48da6da28688; API pushed_at 2026-12-26T21:06:37Z.
- CI [52008698157](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52008698157) passed all five jobs.
- R01 relation root now carries environment_parameter_boundary_digest instead of a nested env_parameters object. Each counterfactual source-proof root carries environment_denial_witness_digest instead of a nested witness object; the complete body is held in the schema/5 durable binding and checked against the root digest plus the witness's own digest.
- Updated private R01 fixture and adversarial helpers to exercise schema/5 binding, digest transport, tamper, UNKNOWN/CONFLICT, scope drift and evidence-scope rejection. This makes R01 witness payloads compatible with ProofCertificateNodeV2's scalar-only assignment contract.
- R01.2 remains PARTIAL: replace the relation test-double certificate with a real ProofCertificateV2 DAG containing all 12 typed obligation nodes and proof-reference nodes, then compose into the existing real V6/PostgreSQL positive flow. No R01 acceptance or public gate enablement.


### R01.2 participant identity reference increment — 2026-12-27

- Code HEAD 27a4c2d9ee0e58fa430ee1f7042e5b1fc7458c7f157791a8f8fc4a02a42e0aea; API pushed_at 2026-12-26T21:15:52Z.
- CI [52009791932](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52009791932) passed all five jobs.
- Participant identity proof refs in the R01 fixture are now canonical receipt-derived refs and match the direct P_ID_RECEIPT attestation bindings. They are carried by the participant identity and proof-reference bindings, not conflated with the ecological obligation proof-ref union.
- R01.2 remains PARTIAL. Next: materialize the 12 typed ecological obligation bindings and all typed proof-reference nodes into a real ProofCertificateV2 DAG, seal schema/5, and validate it against the exact relation constraint/target contract. Then carry it through the existing V6/PostgreSQL E2E; do not create a parallel harness.


### ODC-05-R01.2 acceptance record — 2026-12-27

- Status: ACCEPTED (canonical typed artifact and witness-graph boundary only).
- Code HEAD `71a40ab41fa399459f864baab8575eefce922fd188ef0eba0e9a9ae046c9b0ec`; API pushed_at `2026-12-26T21:37:20Z`.
- CI [52012299356](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52012299356) passed all five jobs.
- Focused acceptance test: `tests/nextgen/test_ecological_environment_derivation.py::test_environment_derivation_schema5_artifact_is_a_complete_typed_certificate_graph`.
- Evidence: schema/5 artifact sealed/content-addressed; all 12 typed obligation bindings and nodes; proof-reference bindings and nodes for all required relation proofs and participant receipt-derived P_id proofs; root binds environment boundary and binding digest; `ProofCertificateV2` DAG is topological and fan-in bounded; per-target denial certificate is typed and structurally valid, with its exact certificate digest bound by the proof-reference binding; `artifact.validate`, `certificate.validate`, `artifact.validate_against`, and private semantic verdict PROVEN all pass.
- Durability/hydration evidence: full artifact body plus artifact_ref is passed through `PostgresEcologicalRelationProofArtifactStore._artifact_from_payload`; hydrated artifact validates and preserves content digest, artifact ref and nested environment binding body. The parser validates the R01 binding schema and parameter-boundary digest before reconstruction.
- Explicit exclusions: no V6 subprocess positive relation-root replay yet; no full positive R01 `put/get_by_digest` PostgreSQL store round-trip yet; no SATISFIED admission or authorized SIR/handoff; no full revocation/scope-invalidation/multi-target adversarial matrix. Those remain ODC-05-R01.3/.4/.5. Parent R01 stays PARTIAL / NOT ACCEPTED and public availability remains fail-closed.


### ODC-05-R01.3 — independent V6 worker schema/5 validation increment — 2026-12-27

- Latest code HEAD: `62c8fa61cf88eab7edeb19c6a7cce8bfa2a491a777d4b353d3133eb56ac2a72e`; repository API `pushed_at=2026-12-26T22:30:26Z`.
- CI [52018413969](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52018413969) SUCCESS across all five jobs.
- `proof_checker_worker.py::verify_ecological_artifacts` now accepts schema/5 as a recognized artifact schema, requires typed artifact validation (untyped schema/5 objects fail closed), verifies all typed obligation rule bindings, direct proof-reference bindings, and the complete bounded transitive source-attestation DAG. At relation-root task evaluation it resolves exactly one matching `EcologicalRelationConstraint` and calls `artifact.validate_against` against the V6 certificate, new scope, evidence/rule snapshots and target contract.
- The canonical typed schema/5 fixture is built in `test_ecological_environment_derivation.py::_build_typed_r01_artifact`; the worker tamper assertion proves a modified expanded-source projection digest is rejected before source replay.
- **Status remains PARTIAL, not accepted:** current test only proves worker rejection of a tampered schema/5 artifact; it does not yet prove positive independent V6 replay with the real signed P_id receipts + local source DAG + all 12 relation obligations. The existing `_run_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding` and `test_postgres_ecological_v6_source_dag_root_readback_end_to_end` still use a legacy schema/4, two-obligation relation artifact and deliberately fail closed to INCONCLUSIVE. No positive PostgreSQL `put/get_by_digest`, SATISFIED admission, or authorized SIR/handoff.
- Next exact seam: upgrade the existing signed fixture's relation constraint, proof-reference attestation closure, source proof certificates, target contract, and V6 bundle to carry the schema/5 typed 12-obligation artifact; keep the negative legacy case as a regression. Then prove independent subprocess relation-root replay before beginning R01.4. Do not create a second fixture/harness.
- Unit ownership remains disjoint: R01.2 ACCEPTED; R01.3 PARTIAL; R01.4 and R01.5 not yet accepted. R01 parent and ODC-05 remain OPEN.



## Authoritative live checkpoint — 2026-12-27, HEAD 614cfa8

This addendum supersedes older live checkpoints above where they disagree. The branch was revalidated from the GitHub repository API immediately before this update: `pushed_at=2026-12-26T23:31:14Z`, active branch `research/open-domain-application-closure-2026-12-26`, HEAD `614cfa8facb3730f0ca2cea8532e0b1ae1d40364e08ccd644696ca73ea47d3ec`.

### R01.3 latest implementation increment

- Latest commit `614cfa8facb3730f0ca2cea8532e0b1ae1d40364e08ccd644696ca73ea47d3ec` extracts/reuses the canonical ecological proof-obligation set and makes schema/5 R01 validation reject partial or substituted obligation sets even if their assignment digest is recomputed.
- CI run [52025288999](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52025288999) is green: Python 3.11/3.12/3.13 each 996 passed, 6 skipped; PostgreSQL 16 82 passed; Alpha Compose 82 passed; Alpha API image build/acceptance succeeded.
- R01.2 remains ACCEPTED at typed schema/5 artifact/witness graph boundary only. R01.3 remains PARTIAL: worker-side schema/5 validation and canonical obligation-set enforcement are implemented, but the real two-participant signed P_id + source DAG + V6 relation-root fixture still uses schema/4 and two obligations and is INCONCLUSIVE. No positive schema/5 V6 root replay has been accepted.
- R01.4 and R01.5 remain open: no full positive PostgreSQL artifact `put/get_by_digest`, SATISFIED admission, authorized SIR handoff, or complete tamper/revocation/scope-invalidation/multi-target matrix.

### Numbering and semantic boundary correction

Global same-rank taxonomy numbering is: 1 environment derivation; 2 environment evolution; 3 necessary causal-position generation; 4 set relation; 5 boundary mutual exclusion; 6 binary opposition; 7 corresponding mapping; 8 isomorphism; 9 interaction; 10 symbiosis; 11 family structure; 12 parasitic constraint; 13 recursion/self-reference feedback. The separate `LOGICAL_ABSOLUTE_DOMAIN` reserved item is not a same-rank relation.

ODC-05-R01..R11 are work-unit IDs for the eleven unformalized forms, not global taxonomy indices. In particular ODC-05-R05 = corresponding mapping (global #7), and ODC-05-R06 = isomorphism (global #8); global #5/#6 are the already-formalized finite-domain boundary exclusion and binary opposition. Use canonical relation kind IDs in code, persistence and tests; keep the ODC work-unit mapping explicit.

### Continuation order

1. Upgrade the existing real signed-participant V6 fixture to carry the exact schema/5 canonical 12-obligation artifact and all typed proof-reference/denial witness edges; preserve the schema/4 case as a negative regression.
2. Resolve the formal-semantics/availability gate without allowing a trust-profile allowlist or generic certificate to self-assert semantic validity. Only a semantic verifier result PROVEN under the exact constraint/scope/evidence/rule/target contract can support the relation-root decision.
3. Complete R01.3 independent V6 positive replay; then R01.4 durable PostgreSQL write/readback, coordinator/admission SATISFIED and authorized SIR handoff; then R01.5 adversarial invalidation.
4. Implement and independently accept R02 through R11 sequentially, reusing the existing proof/replay/admission pipeline.
5. Run thirteen-kind global taxonomy acceptance and cross-kind confusion tests; ensure the two already-formalized finite-domain relations do not regress; formally close ODC-05; only then proceed to SCO.

Do not reimplement ODC-00..04 or ODC-06..10 foundations, and do not introduce a parallel R01 proof engine or parallel E2E fixture.


## R01.4 durable artifact-store child gate — 2026-12-27 (HEAD 4df646a)

- Added `test_postgres_schema5_r01_artifact_put_get_by_digest_roundtrip` in `tests/nextgen/test_postgres_ecological_relation_proof_artifact_store.py`.
- Isolated PostgreSQL runtime-role fixture applies migrations 036–044 and exercises typed schema/5 R01 artifact put, idempotent duplicate put, exact digest readback, nested environment-binding hydration, artifact/content digest parity, append-only audit integrity, and cross-tenant invisibility.
- Current-head CI [52031260491](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52031260491) SUCCESS: Python 3.11/3.12/3.13 each 996 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed; Alpha API image build/acceptance succeeded.
- Child gate: ACCEPTED for PostgreSQL durable schema/5 artifact transport/readback only.
- Parent R01.4 remains PARTIAL: coordinator/admission SATISFIED and authorized SIR handoff are not established by this store test. R01.3 remains PARTIAL because the existing real signed two-participant source-DAG/V6 relation-root fixture is still schema/4 and INCONCLUSIVE/fail-closed. R01.5 remains open.
- The store test deliberately does not promote R01 availability or semantic status. The relation semantic verifier and exact 12-obligation artifact still require independent worker acceptance in the real source-DAG path.


## R01.4 PostgreSQL immutable-store hardening — 2026-12-27

- The schema/5 artifact persistence test now exercises direct UPDATE attempts against the stored artifact row and append-only event row; both are rejected by the PostgreSQL immutability triggers. It also checks cross-tenant read invisibility and write rejection.
- Current-head CI [52031774154](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52031774154) SUCCESS: Python 3.11/3.12/3.13 each 996 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed; Alpha API image build/acceptance succeeded.
- Durable schema/5 store child gate remains ACCEPTED with the expanded immutability/RLS evidence. R01.4 parent remains PARTIAL until coordinator/admission SATISFIED and authorized SIR handoff are tested. R01.3 real V6 positive replay and R01.5 adversarial invalidation remain open.


## Authoritative live recovery — 2026-12-27 01:xx UTC (post-revert CI verified)

This addendum supersedes earlier SHA, CI and availability statements in this ledger where they disagree. It is grounded in a fresh repository API read, branch ref read, commit ancestry, the current commit diff and the complete latest Actions job list.

- Repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`; API `pushed_at=2026-12-27T00:56:12Z`.
- Active working branch: `research/open-domain-application-closure-2026-12-26`.
- Live HEAD: `5b9023b555e66a05648dba7303a8431cc602cc6a0909b62732ab87b2af714513` — `revert(odc-05-r01): preserve end-to-end availability gate`.
- The latest push-triggered workflow for this exact HEAD is run [52034640663](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52034640663), completed **SUCCESS**. All five jobs passed: Python 3.11, Python 3.12, Python 3.13, PostgreSQL 16 tenant RLS/store integration, and Alpha acceptance image/Compose validation. The Alpha job includes Compose validation, PostgreSQL Alpha acceptance deployment, API deployment configuration validation and provider-injection image build. This is CI evidence for this commit; it is not a production deployment or ODC-05/R01 acceptance.
- The immediately preceding attempt to expose environment derivation as FORMALIZED was reverted. The current code explicitly returns INCONCLUSIVE for environment derivation while its availability remains DECLARED_NOT_FORMALIZED. The reverted commit's failed CI is not current HEAD evidence; current HEAD's five-job run is green.
- R01 boundaries at this live HEAD:
  - R01.2 ACCEPTED only for the typed schema/5 canonical artifact and witness graph boundary: 12 canonical obligation nodes, typed proof-reference nodes, participant receipt-derived P_id bindings, digest-bound environment boundary, bounded compositional ProofCertificateV2 DAG and per-target denial witness binding.
  - R01.3 PARTIAL: worker-side schema/5 recognition, typed validation, canonical obligation-set enforcement and bounded transitive source-closure checks exist. The real signed two-participant P_id + source DAG + V6 relation-root integration remains on the legacy schema/4/two-obligation path and correctly fails closed as INCONCLUSIVE. No positive independent schema/5 relation-root replay is accepted.
  - R01.4 PARTIAL at parent level. Its PostgreSQL schema/5 artifact put/idempotency/get-by-digest/hydration, immutability-trigger and tenant-isolation child gate is ACCEPTED. Coordinator/admission SATISFIED and authorized SIR/protocol handoff are not established.
  - R01.5 OPEN: full tamper, revocation, scope invalidation and multi-target adversarial acceptance is incomplete.
  - Parent R01 and ODC-05 remain OPEN; environment derivation availability must remain fail-closed.
- The latest successful current-HEAD CI does not promote any of the above subunit statuses. Do not infer semantic validity from artifact validity, certificate shape, schema recognition, a trust profile, PostgreSQL transport, or green generic CI.
- Exact continuation seam remains R01.3: upgrade the existing real signed-participant V6 integration fixture (not a new fixture) so its relation constraint, proof-reference attestation closure, source proof certificates, target contract and V6 replay bundle carry the canonical schema/5 12-obligation artifact. Preserve the schema/4 negative INCONCLUSIVE regression. Require the existing independent V6 worker/subprocess to replay the positive relation root against the exact frozen constraint/scope/evidence/rule/target contract before advancing to R01.4 coordinator/admission/handoff.
- Global taxonomy numbering and R01-R11 work-unit mapping remain as specified in the earlier authoritative correction: R01=global #1, R02=#2, R03=#3, R04=#4, R05=global #7 corresponding mapping, R06=global #8 isomorphism, R07=#9 interaction, R08=#10 symbiosis, R09=#11 family, R10=#12 parasitic constraint. R11=global #13 recursion/self-reference. Global #5/#6 remain the two separately formalized finite-domain relations; LOGICAL_ABSOLUTE_DOMAIN is reserved and outside the thirteen.
- No new proof engine, replay harness, or duplicate R01 fixture is authorized. Reuse existing V6, ProofCertificateV2, artifact store, PostgreSQL, admission coordinator/gate and SIR/protocol handoff.


## Authoritative continuation refresh — 2026-12-27 01:40 UTC

This refresh supersedes the immediately preceding live-recovery metadata above. The GitHub repository API, exact branch ref, commit ancestry and completed Actions jobs were re-read for this continuation.

- Repository API `pushed_at=2026-12-27T01:36:27Z`.
- Active branch: `research/open-domain-application-closure-2026-12-26`; current branch HEAD: `797868b6ae6b6fa1967ec850d61302a6e67187f902fb7b650133bf2ce00cb7b1`.
- HEAD 797868b6ae6b6fa1967ec850d61302a6e67187f902fb7b650133bf2ce00cb7b1 is a documentation-only master-plan synchronization; its parent is `b5b7f0a655ae3047827a9e773904bfd6bae93c0908dbd53d45852663bd507aba`, also documentation-only. The immediately preceding implementation baseline remains `5b9023b555e66a05648dba7303a8431cc602cc6a0909b62732ab87b2af714513`; neither documentation commit changes runtime behavior.
- Current documentation HEAD CI: [52038968585](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52038968585) SUCCESS, all five jobs completed successfully (Python 3.11/3.12/3.13, PostgreSQL 16 tenant RLS/store integration, Alpha acceptance image/Compose validation).
- Implementation baseline CI: [52034640663](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52034640663) SUCCESS, all five jobs passed. This is the latest implementation-bearing commit currently at the branch tip's ancestry; the newer commits are docs-only.
- Acceptance remains unchanged: R01.2 ACCEPTED at the canonical typed schema/5 artifact/witness-graph boundary only; R01.3 PARTIAL (no positive independent schema/5 relation-root V6 subprocess replay on the real signed two-participant P_id/source-DAG fixture); R01.4 PARTIAL (schema/5 PostgreSQL artifact transport/readback child gate accepted, but coordinator/admission SATISFIED and authorized SIR handoff not accepted); R01.5 OPEN. R01 parent and ODC-05 remain OPEN; environment derivation availability stays DECLARED_NOT_FORMALIZED and fail-closed.
- Exact next seam: extend the existing real signed-participant integration fixture in place to compose the already-accepted schema/5 canonical twelve-obligation artifact and typed source/denial edges; retain schema/4 as negative fail-closed coverage; require independent V6 root replay against exact constraint/scope/evidence/rule/target-contract bindings. No new fixture, proof engine, replay worker, or duplicate store is permitted.
- R02–R11 remain gated behind sequential independent R01 acceptance. Global taxonomy acceptance and formal ODC-05 closure precede SCO. Unit IDs and ownership boundaries remain authoritative; every new artifact must be checked against the registry before creation.


## R01.3 gate regression — public formalization boundary preserved (2026-12-27)

- Stable child ID: `ODC-05-R01.3-GATE-01` — public R01 formalization gate cannot be bypassed by a private schema/5 proof fixture.
- Changed only the existing `tests/nextgen/test_ecological_environment_derivation.py`; no new fixture, runtime module, proof engine, or duplicate replay path was created.
- The test builds the existing complete typed schema/5 twelve-obligation artifact and certificate, confirms the bounded private semantic kernel returns PROVEN for that fixture, then confirms `verify_ecological_relation_semantics` still returns INCONCLUSIVE with `ECOLOGICAL_RELATION_KIND_NOT_FORMALIZED`. This protects the distinction between private fixture proof, typed artifact validity and public semantic availability.
- Commit: `f156c2093af593e408da93320e611c939feb8a24972afa5d8ec40ff6dca818f3`; CI [52040610267](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52040610267) SUCCESS across all five jobs: Python 3.11/3.12/3.13, PostgreSQL 16 tenant RLS/store integration, and Alpha Compose/API image validation.
- Child `ODC-05-R01.3-GATE-01`: ACCEPTED for this explicit fail-closed regression boundary only. It does not accept R01.3 or parent R01. R01.3 still lacks positive independent schema/5 relation-root replay through the real signed P_id/source-DAG fixture; R01.4 coordinator/admission SATISFIED and authorized SIR handoff remain open; R01.5 remains open. Availability remains DECLARED_NOT_FORMALIZED.

## Authoritative continuation refresh — 2026-12-27 01:55 UTC

- Repository API `pushed_at=2026-12-27T01:52:03Z`; active branch `research/open-domain-application-closure-2026-12-26`; exact branch HEAD `f156c2093af593e408da93320e611c939feb8a24972afa5d8ec40ff6dca818f3`.
- HEAD is the R01.3 gate regression test commit above. The preceding `6707752809c78d0386c05ab81b642953a0286ba1717c7a2c8c83a234848bb765` documentation reconciliation commit was superseded by this test commit; its CI was cancelled by the newer push, not failed. Prior `797868b6ae6b6fa1967ec850d61302a6e67187f902fb7b650133bf2ce00cb7b1` documentation CI succeeded. Runtime implementation baseline remains `5b9023b555e66a05648dba7303a8431cc602cc6a0909b62732ab87b2af714513` with CI [52034640663](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52034640663) SUCCESS.
- Current HEAD CI [52040610267](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52040610267) completed SUCCESS with all five jobs passing. No production deployment or relation acceptance is implied.
- Continue at the existing R01.3 integration seam; preserve all already accepted R01.2 artifact work and the R01.3-GATE-01 regression. Do not restart R01.1/.2, duplicate existing source-DAG tests, or enable availability prematurely.


## R01 semantic audit refinement — counterfactual proof independence gap (2026-12-27)

A targeted source/test audit refined the previously recorded R01 counterfactual requirement. This is a blocker clarification, not an acceptance promotion.

- New bounded child ID: `ODC-05-R01.1-CF-01` — independently establish each target-denial counterfactual against the source P_id semantics using the existing V6/ProofCertificateV2 proof path.
- Current private fixture `tests/nextgen/test_ecological_environment_derivation.py::_world()` manually constructs the denial truth table (including a FALSE value for the source predicate) and stores its digest in a one-node local certificate. The private semantic helper validates witness shape, digest, counterfactual scope/domain/evidence bindings and requires a FALSE source value, but it does not itself recompute that truth table from the counterfactual evidence semantics.
- The real signed-participant integration fixture does not yet carry this schema/5 denial proof through an independently replayed V6 source task. Therefore component-level witness validation and private semantic PROVEN are not evidence that the counterfactual truth values have been independently derived from the evidence. The public R01 gate remains INCONCLUSIVE, correctly.
- Required closure for `ODC-05-R01.1-CF-01`: define and freeze the counterfactual predicate-evaluation contract; bind the denial proof to actual counterfactual scope/evidence and the same candidate-language semantics; represent its derivation in the existing typed ProofCertificateV2/source-reference DAG; have the existing isolated V6 worker independently verify the rule and all evidence inputs; prove missing, forged, changed-evidence, changed-scope, UNKNOWN and CONFLICT cases fail closed. Reuse the current P_id projection/checker, attestation graph and worker; do not add a parallel P_id solver or denial-proof engine.
- Status: OPEN / BLOCKING for R01.1 semantic acceptance and for any R01 availability promotion. Existing R01.1 implementation remains PRIVATE-COMPONENT-TESTED only. R01.2 and `ODC-05-R01.3-GATE-01` retain their previously recorded bounded acceptance scopes; R01.3, R01.4 and R01.5 remain PARTIAL/OPEN.

## Authoritative continuation refresh — 2026-12-27 01:58 UTC

- Repository API `pushed_at=2026-12-27T01:54:40Z`; active branch `research/open-domain-application-closure-2026-12-26`; exact HEAD before this documentation-only audit synchronization: `9d3d1e29d43c4e99783d0e06496477ce6c05c3a3d1c15065ee0611cc08c94a72`.
- CI [52040872306](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52040872306) for the preceding checkpoint documentation commit completed SUCCESS across all five jobs. Latest implementation/test commit remains `f156c2093af593e408da93320e611c939feb8a24972afa5d8ec40ff6dca818f3`, with CI [52040610267](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52040610267) SUCCESS.
- Continue from `ODC-05-R01.1-CF-01` as an explicit proof-independence gap, without rebuilding accepted schema/5 artifact structures or existing V6/PostgreSQL harnesses.


## New bounded R01 semantic-contract artifact — 2026-12-27

- Added `01_THEORY_AND_COMPUTATION/ODC-05_R01_ENVIRONMENT_DERIVATION_SEMANTICS_V1.md` as the normative R01-specific engineering contract draft, grounded in SRC-001 pp. 657–660/692–694/718–726 and RuleProtocol REL-01/LFRE-CORE-016, while retaining Formal Model V2 as the ODC-wide normative model.
- The contract makes the source/target distinction explicit: A's P(S) is preserved, B_i has independent P(S), R(S_n) remains separate, and each target needs a distinct counterfactual CA-impact proof. It explicitly forbids promoting a digest-bound/manual truth table as independently established evidence.
- This is a design artifact for `ODC-05-R01.1-CF-01`, not code acceptance and not public relation formalization. Its status is DRAFT until the existing P_id/V6 worker independently recomputes counterfactual semantics and the integrated R01 gates pass.
- No duplicate proof engine, fixture, or store is introduced. The exact implementation path and adversarial matrix are specified in the new file.


## R01.1-CF-01A — evidence-backed counterfactual fixture increment (2026-12-27)

- Implemented the private counterfactual evidence fixture in the existing `test_ecological_environment_derivation.py::_world`; no second harness or proof engine was created.
- The counterfactual frame now revokes A's original positive evidence with a signed revocation receipt, adds a signed explicit false-state claim for A with target-B provenance, removes B from the counterfactual closed object domain, and preserves the expanded-frame evidence references with the revoked status represented in the evidence domain.
- The existing `EvidenceBackedPSReductionSourceResolver` and `SnapshotPSReductionProjector` recompute the counterfactual P_id truth table. The witness is constructed from the computed selected-predicate rows; it is no longer manually populated with a FALSE value.
- The denial proof certificate binds the counterfactual scope digest, evidence snapshot digest, projection digest, candidate-language digest, selected-predicate-set digest and truth-table digest.
- `_verify_environment_denial_witness` now supports the schema/3 local-proof-attestation path without embedding a duplicate EvidenceStoreSnapshot: it checks the source proof/certificate, PASS revalidation receipt, input-bundle digest, evidence/dependency/assumption references and certificate output bindings. A dedicated test covers this shape.
- Focused test: `test_environment_denial_witness_uses_v6_source_receipt_without_embedded_snapshot`.
- CI run [52043361419](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52043361419) passed all five jobs at code HEAD `5de239d035db4be04525c723a52790e4fa671116ea0aee11218927bc6c01ea70`. Repository API `pushed_at=2026-12-27T02:18:00Z`.
- Status: **IMPLEMENTED / PRIVATE-FIXTURE-TESTED; NOT INDEPENDENTLY ACCEPTED**. The private source receipt is synthetic, and the current fixture still lacks a registered signed denial rule / typed P_id counterfactual-denial node executed by the real V6 worker. R01.1-CF-01 remains OPEN/BLOCKING; R01.1, R01.3 and parent R01 remain PARTIAL. Public availability stays `DECLARED_NOT_FORMALIZED`.
- Next exact seam: add a counterfactual-denial verification method to the existing P_id identity verifier, represent it as a typed ProofCertificateV2 node, dispatch it in the existing V6 worker using the source task's actual counterfactual scope/evidence bundle and signed counterfactual identity contract, then extend the existing real signed-participant V6/PostgreSQL fixture in place.


## Authoritative live continuation — 2026-12-27 03:22 UTC

This entry supersedes prior live SHA/pushed_at/CI assertions above where they differ. It was recorded only after re-reading repository metadata, the exact branch ref, recent commit ancestry, the current diff and the exact Actions run.

- Sole authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`; active branch: `research/open-domain-application-closure-2026-12-26`.
- Repository API `pushed_at=2026-12-27T03:19:22Z`.
- Exact branch HEAD: `189a3d020f60db98f36e37b9c456d81894a86b36bee0ab11f51571dc0a22ab27`. Recent implementation chain: `6301330` (denial relation/revocation binding attempt; CI 52047147198 failed), `e3b1b89` (removed evidence-snapshot self-reference; superseded before its CI completed), then `189a3d020f60db98f36e37b9c456d81894a86b36bee0ab11f51571dc0a22ab27` (removed the remaining self-referential scope-digest check and an invalid fixture reference to a scope object that is constructed later).
- Exact HEAD CI [52049754735](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52049754735) completed SUCCESS across all five jobs: Python 3.11/3.12/3.13, PostgreSQL 16 tenant RLS/store integration and Alpha acceptance image/Compose validation. The failed 52047147198 run belongs to the superseded commit, not current HEAD.
- R01.1-CF-01 implementation now has: evidence-backed counterfactual fixture (signed revocation of original A support, signed explicit false-state evidence with target-B provenance, closed counterfactual object domain); existing P_id projector recomputation; typed `P_ID_COUNTERFACTUAL_DENIAL` ProofCertificateV2 node schema/builder; relation-ref binding in the signed denial evidence; and non-circular outer witness/certificate/scope binding.
- Important audit finding: do not place a counterfactual evidence-snapshot digest or final counterfactual scope digest in a record that is itself included in that snapshot/scope digest. That is self-referential and unconstructible. The exact snapshot digest belongs in the denial witness/certificate assignment; the exact scope digest belongs in the source proof scope and typed certificate assignment. The checker must compare those values with trusted readback.
- Status: `ODC-05-R01.1-CF-01` remains OPEN/BLOCKING. Its component-level P_id recomputation and typed certificate builder exist, but the typed denial node is **not yet independently dispatched by the existing V6 finite compositional checker**. Current `finite_rule_compositional_checker.py` dispatches `P_ID_IDENTITY` leaves only; it does not yet recompute/accept the counterfactual denial node in a real source-task replay. No positive real V6 source-task replay or signed two-participant relation-root replay is accepted.
- Exact next seam: implement and test denial-node dispatch in the existing checker/worker, with a verified source-identity premise, exact counterfactual scope snapshot, exact evidence snapshot, target-specific denial evidence refs and selected-predicate set recovered from trusted P_id proof material. Preserve fail-closed handling for missing/changed evidence, changed scope, wrong relation/target, UNKNOWN, CONFLICT and revocation. Then wire this source task into the existing signed two-participant V6/PostgreSQL fixture; do not create a new harness.
- R01.2 remains ACCEPTED only for the canonical schema/5 typed twelve-obligation artifact/witness graph. R01.3 remains PARTIAL; R01.4 remains PARTIAL (PostgreSQL artifact transport/readback child gates only, not coordinator/admission SATISFIED/SIR handoff); R01.5 remains OPEN. Parent R01 and ODC-05 remain OPEN; public availability remains `DECLARED_NOT_FORMALIZED`.
- R02–R11 remain sequentially gated behind complete R01 acceptance. Global #5/#6 remain separately formalized; R01–R11 map to global #1–4 and #7–13. The shared thirteen-kind decision boundary and unified `R_meta` calculation contract are now crosswalked in `UNIFIED_META_LOGIC_AND_STRUCTURAL_OPERATION.md` and `STRUCTURAL_RELATION_TAXONOMY_AND_PROOF_OBLIGATIONS.md`; this documentation is normative engineering guidance, not relation implementation or acceptance.


## Authoritative live recovery — typed counterfactual denial checker seam — 2026-12-27 04:44 UTC

This checkpoint supersedes prior live branch SHA/pushed_at/CI snapshots above where they differ. It is grounded in a fresh repository metadata read, exact branch ref, current commit chain, and exact Actions run.

- Sole authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`.
- Active branch: `research/open-domain-application-closure-2026-12-26`.
- Repository API `pushed_at=2026-12-27T04:43:48Z`.
- Exact branch HEAD: `5d755e6bb8a2e4d7221abe21f03ddc772029d769f9c82da1e75eb45807cd93c9`; HEAD commit message: `test(odc-05-r01): align denial claim with source participant identity`.
- Exact HEAD CI [52058380986](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52058380986) completed SUCCESS across all five jobs: Python 3.11, 3.12, 3.13; PostgreSQL 16 tenant RLS/store integration; Alpha acceptance image/Compose validation.
- Recent implementation chain (all ancestors of current HEAD): `24d4f003` fixed the keyword-only `EvidenceBackedPSReductionSourceResolver` construction and allowed the checker to accept a verifier that implements the typed denial method; `135af73b` admitted the denial node into structural-identity proof replay; `03f2ff50` constrained its finite-rule predecessor to the direct typed P_ID proof-reference node only; `3b413883` bound denial-root claim subject and returned instance to the source participant; `5c13455b` added a dispatch assertion; `5d755e6b` aligned the fixture's source participant with the actual signed claim subject. Superseded CI failures/cancellations on earlier commits are not the status of this HEAD.

### Bounded child-unit disposition

- `ODC-05-R01.1-CF-01A`: ACCEPTED only for evidence-backed counterfactual fixture construction and existing-projector recomputation tests (signed source-support revocation, signed target-provenance false-state evidence, closed counterfactual object domain). Its receipt in the private fixture remains synthetic; this is not worker acceptance.
- `ODC-05-R01.1-CF-01B`: ACCEPTED only for the typed `P_ID_COUNTERFACTUAL_DENIAL` certificate/checker dispatch seam. The typed node is represented in the existing ProofCertificateV2 DAG; the existing `PIdIdentityProofNodeVerifier.verify_counterfactual_denial_node` validates the trusted source P_ID receipt premise, signed counterfactual identity contract, exact counterfactual scope/evidence snapshot, target-specific denial evidence provenance, revocation and independently recomputed P_id projection/truth table. The finite compositional checker now dispatches the node and permits only its direct `ECOLOGICAL_PROOF_REFERENCE:P_ID_RECEIPT` predecessor in a STRUCTURAL_IDENTITY proof; the denial root's claim subject and instance are bound to the source participant.
- Tests include actual verifier recomputation, wrong-target provenance rejection, unknown/conflict/tamper/scope-drift/out-of-snapshot fail-closed cases, and a checker dispatch test that asserts the typed node reaches the denial verifier. Exact CI 52058380986 is green on all five jobs.
- `ODC-05-R01.1-CF-01C` is the next distinct OPEN child: exercise the actual verifier (not a test fake) through the existing isolated V6 worker on a source-task ProofReplayInputBundle, using the real signed participant P_id attestation and the exact counterfactual scope/evidence snapshot. Then attach that independently replayed source task to the existing signed two-participant A/B/C relation-root integration fixture. This is an extension of the existing harness, not a new fixture family or parallel checker.

### Current acceptance boundary (not promoted by green CI)

- R01.2 remains ACCEPTED only for canonical schema/5 twelve-obligation typed artifact/witness graph.
- R01.1 remains PARTIAL/BLOCKED until CF-01C real V6 worker source-task replay and its adversarial matrix pass.
- R01.3 remains PARTIAL: no positive schema/5 relation-root replay in the actual signed two-participant P_id/A-B-C DAG; the relation root remains fail-closed INCONCLUSIVE.
- R01.4 remains PARTIAL: PostgreSQL schema/5 artifact transport/readback child gates only; coordinator/admission SATISFIED and authorized SIR handoff are not accepted.
- R01.5 remains OPEN. Parent R01 and ODC-05 remain OPEN. Public environment-derivation availability remains `DECLARED_NOT_FORMALIZED`.
- Do not restart R01.2, duplicate CF-01A/B, or promote R01 based on private verifier tests, checker dispatch tests, or green general CI.

### Unified meta-logic and thirteen-relation boundary recovered

The repository's `UNIFIED_META_LOGIC_AND_STRUCTURAL_OPERATION.md`, `STRUCTURAL_RELATION_TAXONOMY_AND_PROOF_OBLIGATIONS.md`, and `OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md` were re-read together. The shared `R_meta` is a cross-cutting contract, not a front-end filter: Reference, Scope, WellFormedness, Identity, CoreRequirements, CategoryBoundary, RelationValidity, OperationValidity, ChangeValidity, TargetRequirements, Correspondence, EvidenceStatus and Verification apply across input, relation, operation, change, target formation and readback. Relation reasoning must first establish each participant's unchanged independent P(S), distinguish relation ontology R from its minimal complete R(S_n), derive R(S_n) only from participant-exclusive core boundaries and the inter-structure boundary (never from the relation's verbal definition), apply relation-level then each constraint-level double-negation, and establish participant CA/category-boundary impact, non-substitutability and exclusive boundary. Redundancy requires complete exclusive-boundary coverage, not causal linkage. Every result is frozen-scope local and must be revalidated on rank/time/parameter/scope/evidence/semantic changes.

Global taxonomy #1–#13 remains distinct from ODC work-unit numbering: R01–R04 map to global #1–#4; R05–R11 map to global #7–#13. Global #5 boundary mutual exclusion and #6 binary opposition remain separately formalized and must be included in global acceptance; `LOGICAL_ABSOLUTE_DOMAIN` is an independent-rank reserved boundary, not a fourteenth same-rank edge. Only #5/#6 are FORMALIZED; R01–R11 remain gated individually. Generic graph `RelationKind` vocabulary must never be conflated with the thirteen LCSE ecological relations. The taxonomy/unified-meta documents remain research-normative drafts and must be mapped into versioned contracts, code, proof obligations and adversarial tests; do not claim the shared meta-kernel is already implemented merely because the crosswalk exists.


## 2026-12-27 continuation addendum — ProofCertificateV2 recovery

This addendum supersedes the earlier R01.1 next-step statements where they say that the typed counterfactual denial node or V6 worker dispatch still needs to be implemented. Those components already exist in `proof_certificate_v2.py` (typed node/builder), `proof_replay_bundle.py` (V6 counterfactual frame), `proof_checker_worker.py` (isolated worker dispatch), and `ps_identity.py` (counterfactual P_id recomputation). Do not recreate them.

### Live recovery facts

- Latest pre-repair engineering HEAD: `e14235f85e0f6597d56597d7bb8e9f3752124fc4bcd93c9036f67ed77054b787`; its immediate parent: `c57b8e5b67fa3a0cc41ffe2a0a08fff139f0cec62666377a3e9de80bd78156a7`.
- The e142 commit appended a duplicate copy of the proof certificate module to the end of the file, creating invalid token concatenations and duplicate class/function definitions. Restore the single canonical module from c57's tree while retaining all other e142 changes.
- The original identity builder referenced undefined `denial_evidence_refs` despite accepting `evidence_refs`. The original denial builder also attached the combined source+denial evidence list to the denial node/certificate. These are two distinct defects and require separate assertions.
- Recovery branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`.
- Canonical source module restoration and evidence-boundary repair were committed before this addendum. A focused test change asserts identity evidence remains on the P_id identity leaf while the denial node and source-task certificate carry only denial-frame evidence. Resolve exact commit SHAs from branch ancestry on resume; do not assume this file's commit is the current code HEAD.

### R01.1 evidence boundary

The source P_id identity certificate carries its own evidence references and is independently attested through the existing proof-reference closure. The counterfactual denial node and its source-task certificate carry only `denial_evidence_refs`. The builder checks that the combined evidence context includes both source identity evidence and denial evidence, and that the witness's denial refs exactly match the requested denial refs. The V6 bundle frame separately binds the counterfactual scope/evidence snapshots. No second proof engine or worker is permitted.

### Current R01 acceptance state

- R01.1: implementation exists and certificate source has been restored; regression tests added. Acceptance remains pending full CI and the V6 isolated replay test on the recovery branch.
- R01.2: schema/5 and 12 canonical obligations already exist; prior acceptance evidence must be re-run on the repaired branch.
- R01.3: relation-root V6 replay remains partial/open.
- R01.4: PostgreSQL → coordinator → admission → SIR durable handoff remains partial/open.
- R01.5: full adversarial failure matrix remains partial/open.
- R01 overall remains `DECLARED_NOT_FORMALIZED` until all five subunits meet their acceptance criteria.

### Mandatory resume sequence

Re-query repository API `pushed_at`, all branch heads, recovery branch ancestry, latest Actions jobs/logs, and current file blobs. Run focused proof-certificate and V6 worker tests, then the full Python/PostgreSQL/Alpha Compose matrix. Only after green CI proceed to R01.3, R01.4 and R01.5. Then R02–R11 individually, global thirteen-relation acceptance, formal ODC-05 closure, and only then formal SCO.


## 15. Authoritative live recovery — ProofCertificateV2 repair and R01.1 closeout (2026-12-28 JST)

This section supersedes all earlier branch/SHA/status snapshots in this ledger where they conflict. It is based on a fresh GitHub repository API read, all 22 branch heads, the current recovery-branch commit chain, source/test inspection and the exact Actions run.

### Live repository and CI facts

- Sole authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`.
- Repository API `pushed_at=2026-12-27T15:35:43Z`; default branch remains `main`, which is not the engineering baseline.
- Latest pushed engineering branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`.
- Verified HEAD: `163499d51bb1b0e1a968f8d755d046921559642c52359d9ca146e6ad235513fd`.
- The old `research/open-domain-application-closure-2026-12-26` branch remains at the damaged pre-recovery `e14235f...` head; do not switch back to it or use main as the baseline.
- The repaired `proof_certificate_v2.py` is the single canonical 867-line implementation. Top-level `ProofCertificateNodeV2`, `ProofCertificateV2`, `rule_protocol_digest_v2`, `build_p_id_identity_certificate_v2`, and `build_p_id_counterfactual_denial_certificate_v2` each have one definition. The appended duplicate implementation and malformed token concatenation are gone.
- The identity builder uses its declared `evidence_refs`; the counterfactual denial node and source-task certificate contain only `denial_evidence_refs`. Source identity evidence remains on the independently attested P_id identity leaf.
- Exact CI run [52131180190](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52131180190), HEAD `163499d...`, completed SUCCESS across all five jobs: Python 3.11, Python 3.12, Python 3.13, PostgreSQL 16 tenant-RLS/store integration, Alpha Compose.
- Python 3.11/3.12/3.13 each report 1006 passed, 7 skipped. The seven Python skips are PostgreSQL tests skipped because psycopg is absent in those Python jobs; the separate PostgreSQL 16 job passed. Alpha Compose reports 83 passed.

### R01.1 bounded source-task denial replay — ACCEPTED

The acceptance boundary is the source-task P_id counterfactual denial replay, not the ecological relation-root conclusion.

- CF-01A: existing counterfactual evidence-frame construction and real P_id projector recomputation are reused; no new projector or evidence engine was created.
- CF-01B: the existing typed `P_ID_COUNTERFACTUAL_DENIAL` ProofCertificateV2 node and finite compositional checker dispatch are reused.
- CF-01C: `test_v6_worker_replays_counterfactual_denial_from_bound_frame` constructs the source-task V6 bundle with the real signed participant P_id attestation, exact counterfactual scope/evidence snapshot, typed denial certificate and witness; it invokes the existing `SubprocessIndependentProofChecker` and requires PASS for the exact bundle digest. It also attaches this independently replayed source task to the existing signed two-participant A/B/C relation fixture.
- Existing verifier-level negative coverage includes wrong-target provenance, UNKNOWN, CONFLICT, witness-digest tampering, scope-anchor drift and denial evidence outside the frozen snapshot. These are direct verifier/witness tests; broader worker/bundle/admission/persistence adversarial coverage remains under R01.5.
- Latest full CI is green on the exact HEAD. No duplicate V6 worker, proof engine or parallel fixture family was introduced.
- Do not reopen or reimplement CF-01A/B/C absent a regression or a new requirement.

### R01.2 schema/5 artifact graph — ACCEPTED, bounded scope

The existing typed schema/5 artifact and its twelve canonical R01 proof-obligation bindings are present and revalidated by the latest green CI. This acceptance covers the canonical typed artifact/witness graph and obligation coverage only. It does not by itself establish the relation-root semantics, actual V6 root replay, or public R01 availability.

### Remaining R01 gates

- R01.3 — OPEN: a positive schema/5 ecological relation-root replay through the isolated V6 worker using the full signed participant P_id and local-proof source closure is not yet accepted. Current worker behavior intentionally remains INCONCLUSIVE while R01 public availability is `DECLARED_NOT_FORMALIZED`. The existing private semantic fixture is not equivalent to an independent root replay.
- R01.4 — PARTIAL: PostgreSQL schema/5 artifact transport/readback exists; complete durable artifact → replay coordinator → admission SATISFIED → authorized SIR handoff remains unaccepted.
- R01.5 — OPEN: complete adversarial matrix across V6 frame mutation, source proof closure, relation-root replay, admission, persistence, scope/evidence/rule/parameter drift, revocation, UNKNOWN/CONFLICT and authorization boundaries remains unaccepted.
- Parent R01 remains PARTIAL and public `ecological_relation_availability(ENVIRONMENT_DERIVATION)` remains `DECLARED_NOT_FORMALIZED`.
- R02–R11 remain individually gated. Global #5 boundary mutual exclusion and #6 binary opposition remain the only already-formalized same-rank relation kinds. No global thirteen-relation acceptance and no ODC-05 closure have occurred.

### Next canonical engineering unit

Continue with R01.3 only. Audit the existing private `_environment_derivation_semantics` implementation, its 12 obligation witness checks, the schema/5 durable artifact, the trusted rule profile and the exact V6 relation-root path. Identify and close the semantic-to-independent-checker gaps before changing public availability. Do not simply flip the R01 availability enum or remove the fail-closed gate to make the existing fixture pass. Reuse the existing artifact, certificate, source attestation, V6 worker, PostgreSQL store and coordinator infrastructure. R01.4/R01.5 remain separate units; R02–R11 must not begin before R01 is fully accepted.

### Unified meta-logic boundary reminder

The current `UNIFIED_META_LOGIC_AND_STRUCTURAL_OPERATION.md` is version 0.1.0-draft. Its `R_meta` dimensions—Reference, Scope, WellFormedness, Identity, CoreRequirements, CategoryBoundary, RelationValidity, OperationValidity, ChangeValidity, TargetRequirements, Correspondence, EvidenceStatus and Verification—are cross-cutting constraints across input, relation, operation, change, target formation and readback. They are not yet a complete generic executable kernel. For R01, keep participant P(S)/P_id independent from relation R and R(S_n); derive R(S_n) only from independently established participant core boundaries and their inter-structure boundary; require relation-level and each relation-constraint-element double-negation, minimality, non-substitutability and exclusive-boundary evidence. Preserve UNKNOWN/CONFLICT/OUT-OF-SCOPE as distinct fail-closed outcomes. A private helper or witness-shaped payload is not independent semantic proof.


## 16. R01.3 semantic-to-worker provenance hardening (2026-12-28 JST)

### Verified code change

- Current code/test HEAD at the start of this unit: `a6e9aa540c76ce094b2c38477fbea2cf8989bf8c4bf91912417c04391b54fe6f`.
- `proof_checker_worker.evaluate_bundle` previously passed `artifact.required_proof_refs` directly to `verify_ecological_relation_semantics` as `verified_proof_refs`. That parameter name overstated the source of the values.
- After `profile.verify_ecological_artifacts(bundle)` returns True, the worker now derives the verified direct local-proof ref set from the actual relation-bound `LOCAL_PROOF_CERTIFICATE` attestations with no parent edge, canonicalizes it, and requires exact equality with the artifact's declared `required_proof_refs`. A mismatch returns INCONCLUSIVE before invoking the semantic kernel. The semantic kernel receives only this independently attested set.
- P_id receipt refs continue to be collected from the relation-bound attestation closure; the trust profile has already verified the direct and nested P_id records and their signatures.
- Added `test_relation_root_worker_does_not_trust_artifact_declared_proof_refs`, which forces the R01 formalization gate open in a controlled test and proves that a mismatched attestation set is rejected before the semantic kernel can run.
- CI run [52137181807](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52137181807) passed all five jobs. Python 3.11/3.12/3.13 each report 1007 passed, 7 skipped; PostgreSQL 16 and Alpha Compose passed.

### R01.3 audit findings — not yet root acceptance

The following distinction is mandatory:

1. `_environment_derivation_semantics` is a substantial private bounded semantic evaluator. It recomputes source and target P_id projections, verifies source-core preservation/non-alienation, participant/target independence, environment parameter boundary and snapshot binding, R(S_n) element witness coverage, per-target denial witnesses, durable schema/5 equivalence and relation-root conclusion fields.
2. `test_environment_derivation_schema5_artifact_is_a_complete_typed_certificate_graph` constructs a typed schema/5 graph and checks twelve obligations; it also exercises PostgreSQL artifact payload round-trip. But its source proof references are assembled by a test-only `_world()` fixture using `SimpleNamespace` proof attestations, and its relation rules are not a complete production RuleStore/RuleProtocol publication snapshot. Its direct call to the private semantic helper returning PROVEN is not a V6 root replay.
3. `test_public_r01_gate_stays_inconclusive_for_private_schema5_proof` correctly asserts that this private fixture cannot promote public R01 availability. Keep this gate.
4. `test_v6_worker_replays_counterfactual_denial_from_bound_frame` is the real isolated V6 positive source-task replay, but its attached relation-root artifact is the older bounded schema/4 integration fixture and the relation-root result is intentionally INCONCLUSIVE. It is not the schema/5 relation-root acceptance required by R01.3.
5. `EcologicalRelationProofArtifact.validate_against` checks schema/5 obligation nodes consume the proof-reference nodes declared by each obligation; `HMACReferenceTrustProfile.verify_ecological_artifacts` verifies the exact direct proof-reference set, recursively validates the bounded source closure and applies the trusted ecological rule profile. R01.3 must exercise these together with the V6 root checker, not bypass them.
6. The schema/5 test builder currently lives in `tests/nextgen/test_ecological_environment_derivation.py` as `_build_typed_r01_artifact`. It is not yet a production canonical certificate-graph builder. Its dynamically constructed rule refs/digests and test-only source attestations must not be mistaken for an independently replayable production graph.

### Remaining R01.3 work, ordered

- R01.3.1: establish a canonical production builder for the schema/5 relation certificate/artifact graph using existing `ProofCertificateV2`, `RuleStoreSnapshot`, finite-rule/2 expressions, signed rule publication receipts and existing proof-reference bindings. Replace—not duplicate—the test-only graph construction once the production builder is accepted.
- R01.3.2: make every obligation's proof role and semantic target explicit in the source proof binding and verify the source certificate/target contract/revalidation receipt actually corresponds to that role. A proof-ref string or generic PASS proof unrelated to the obligation is insufficient.
- R01.3.3: build the schema/5 root bundle with the existing actual signed participant P_id receipts, direct local-proof attestations and any required nested baseline P_id attestation. Replay it through the existing isolated V6 worker and require PASS on the exact bundle digest.
- R01.3.4: add fail-closed worker tests for source-proof substitution, omitted/duplicated obligation refs, wrong element/role, rule-profile drift, scope/evidence/parameter drift and tampered schema/5 durable witness bindings.
- Only after R01.3.1–R01.3.4 and R01.4/R01.5 are independently accepted may the public R01 availability gate be promoted. Do not change it to FORMALIZED now.


## 17. R01 A10-3 correction — every R(S_n) element requires its own denial proof

The source A10-1/A10-2/A10-3 axioms (main text pp. 692–694) and the R01 semantic contract require more than a target-denial witness. For every retained relation constraint element (p_i in R(S_n)), denying that exact element must independently collapse the relation and cause at least one participant CA/category-boundary failure. This is distinct from denying each derived target B_i.

### Exact audit finding

- Current `EcologicalRelationConstraintElementProofInput` contains only four references: `constraint_ref`, `constraint_proof_ref`, `minimality_proof_ref`, `non_substitution_proof_ref`.
- The R01 private semantic evaluator verifies that these refs exist, are covered by obligation bindings and appear in the witness element digest. It does not yet require a typed per-element counterfactual frame, identify the exact participant exclusive-boundary source for the element, or check that the source certificate's root assignment/effect actually proves this element's derivation, denial/minimality or non-substitutability role.
- The trusted source-task receipt verifies that a source proof passed under a trusted V6 profile. It does not, by itself, prove that the source proof is semantically about the exact R(S_n) element unless the source proof's target contract/root output is role- and subject-bound to that element.
- The private schema/5 fixture's generic source proof refs and witness-shaped assignments therefore do not establish A10-3. The twelve-obligation graph remains an accepted schema/shape baseline, not complete R01 semantics.
- The recent schema/5 exact-input fix closes one graph ambiguity: each schema/5 obligation node must consume exactly its declared proof-reference nodes, not a superset. It does not solve proof-role or element-denial semantics.

### Required R01.3 schema extension

Use a new versioned relation-proof artifact schema for the new typed relation-element contract; do not silently alter schema/5 digest semantics. It must bind:
1. exact relation/element identity and typed constraint body;
2. participant P_id exclusive-boundary references and the inter-structure boundary from which the element is derived;
3. exact proof role and subject for each source certificate;
4. a counterfactual frame that denies this element while preserving all unrelated scope/semantic/evidence/rule/parameter anchors;
5. the counterfactual relation-constraint-set digest and explicit relation-collapse result;
6. at least one participant's independently recomputed P_id/CA failure, with typed P_id denial proof refs;
7. a non-substitution witness and complete candidate-coverage digest;
8. finite-language completeness and resource/search bounds.

The element-denial source task must reuse ProofCertificateV2, the existing P_id projector/checker and the existing isolated V6 worker. It must not create a parallel proof engine. A generic PASS proof, a proof-ref string, a `MINIMAL` label or a self-authored boolean is not sufficient.

### Updated R01.3 child order

- R01.3.1 — versioned typed relation-element/proof-role contract, per-node proof-ref/subject mapping and exact graph validation.
- R01.3.2 — independent per-element counterfactual denial: relation collapse plus participant CA, with same-frame scope/evidence/rule/parameter binding.
- R01.3.3 — canonical production schema builder and trusted RuleStore/RuleProtocol rule publication for the complete R01 root graph.
- R01.3.4 — full schema-root V6 replay with signed participant P_id and local-proof closure; PASS on exact bundle digest.
- R01.3.5 — worker/admission/PostgreSQL/SIR adversarial matrix and R01.3 acceptance.
  
The earlier R01.3.1–R01.3.4 labels in section 16 are superseded by this finer-grained sequence. R01 remains PARTIAL and the public gate remains DECLARED_NOT_FORMALIZED.


## 18. R01.3.1a exact schema/5 obligation input closure — ACCEPTED

- Code commit: `a788e107d37def4602aa719adf552731c87fb7a2519921c311d8b68a8e429bfb`.
- Test commit: `a3548140cc622f2c31822a46f709a781bb752d3105489aedb8ad2da73af117da`.
- For schema/5, each obligation certificate node must now consume exactly the sorted proof-reference node refs declared by that obligation binding. A superset containing an unrelated proof-reference node is rejected. Older schema versions retain their previous compatibility behavior.
- Added `test_schema5_obligation_node_rejects_extra_unbound_proof_reference_input`, which tampers a typed schema/5 certificate, reseals its digest/target-contract artifact binding, and verifies the exact input-closure rejection.
- CI run [52137762099](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52137762099) passed all five jobs. Python 3.11/3.12/3.13 each report 1008 passed, 7 skipped; PostgreSQL 16 and Alpha Compose passed.
- This closes only the exact schema/5 obligation-input subunit. It does not bind each source proof to its semantic role/subject, does not provide the A10-3 per-element counterfactual denial proof, and does not establish a positive schema/5 relation-root V6 replay. R01.3 remains OPEN.


## 19. R01.3.1b schema/6 R(S_n) element-contract prototype — IMPLEMENTED / NOT ACCEPTED (2026-12-28 JST)

### Live code and CI evidence

- Tested code HEAD: `02c29ec3fa69a798c76c11c80b4134f152388e6114030de016509d1885479ed1`.
- Repository API `pushed_at=2026-12-27T17:16:39Z` at the exact code checkpoint.
- Exact code CI [52143676045](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52143676045) passed all five jobs: Python 3.11/3.12/3.13 each 1010 passed, 7 skipped; PostgreSQL 16: 83 passed; Alpha Compose: 83 passed.
- The later checkpoint documentation commit is not a new code test result; re-query the live branch ref and Actions before the next code change.

### What now exists

- `EcologicalRelationConstraintElementProofInputV2` provides a versioned schema/2 typed element envelope with relation/element/rule identity; participant P_id projection digests; source-boundary bindings; derived source/inter-structure boundary and element-body digests; exact derivation/minimality/non-substitution proof refs; counterfactual scope/evidence/object-domain and remaining-element basis digests; CA participant refs; P_id denial proof refs; substitute candidates; and candidate-coverage/non-substitution witness digests.
- `EcologicalRelationProofArtifact` schema/6 carries the digest of the typed V2 element-binding set. Its validation checks the element digest, trusted RuleStore rule version/digest, element proof-reference coverage and schema/6 R01 binding requirements.
- `EcologicalRelationConstraint` and relation precondition resolution accept the V2 element contract. `EcologicalRelationProofInputs.relation_ref` is explicit for V2; mismatched relation identity is rejected. The relation identity is not folded into the participant-derived relation basis.
- V6 artifact hydration now reconstructs omitted schema-versioned optional/derived fields while preserving exact canonical field validation and recomputing the content-addressed artifact ref.
- Tests cover V2 contract digest consistency, constraint coverage, relation identity mismatch, schema/6 fail-closed behavior and V6 roundtrip compatibility.

### Explicit non-acceptance

This is a typed envelope and digest/rule-binding prototype only. It is **not** an accepted A10-3 proof and does not promote R01. The current semantic kernel intentionally returns INCONCLUSIVE for schema/6 with `ECOLOGICAL_RSN_ELEMENT_V2_COUNTERFACTUAL_SEMANTICS_NOT_FORMALIZED`.

The following are still absent and must not be inferred from the new digests:

1. Semantic source-proof role/subject binding against each actual source certificate root, signed target contract and trusted direct attestation.
2. A typed per-element counterfactual frame that removes exactly the selected p_i from the same relation's R(S_n), preserves all unrelated anchors and binds the exact remaining element set.
3. An independently replayed relation-collapse result under that frame.
4. A P_id denial proof bound to the same frame that independently recomputes at least one participant's CA/category-boundary failure.
5. Finite candidate-language completeness, explicit enumeration completion and resource/search bounds; candidate-language and candidate-coverage digests alone do not prove completeness.
6. A canonical production R01 graph builder with trusted published RuleStore/RuleProtocol artifacts and a positive schema/6 relation-root PASS through the existing isolated V6 worker.

### Work-unit register update

| Unit | Current state | Exact boundary |
|---|---|---|
| R01.1 | ACCEPTED | Bounded source-task P_id target-denial replay through existing isolated V6 worker |
| R01.2 | ACCEPTED | Schema/5 typed artifact and twelve-obligation graph shape/coverage |
| R01.3.1a | ACCEPTED | Exact schema/5 obligation-node proof-reference input closure |
| R01.3.1b | IMPLEMENTED PROTOTYPE / NOT ACCEPTED | Schema/6 V2 typed element envelope, digest/rule binding and fail-closed tests |
| R01.3.2 | OPEN | Same-frame per-element denial, relation collapse and participant CA replay |
| R01.3.3 | OPEN | Canonical production graph builder and trusted published RuleStore/RuleProtocol rules |
| R01.3.4 | OPEN | Real schema/6 relation-root V6 PASS on exact bundle digest |
| R01.3.5 | OPEN | Worker/admission/PostgreSQL/SIR adversarial matrix and R01 closeout |
| R01.4 | PARTIAL | Durable artifact transport exists; coordinator→admission SATISFIED→authorized SIR handoff not accepted |
| R01.5 | OPEN | Full R01 adversarial matrix not accepted |

### Next action

Continue only with R01.3.2. Extend the existing V6 bundle/frame and typed P_id denial verifier path; do not create a parallel checker or a second test harness. Keep schema/6 fail-closed until role/subject binding, same-frame element denial, relation collapse and participant CA are independently verified. R01–R11 ordering and the global thirteen-relation → ODC-05 → SCO gates remain unchanged.


## 20. R01.3.2a typed relation-element counterfactual frame — IMPLEMENTED CONTRACT / NOT ACCEPTED (2026-12-28 JST)

### Exact tested checkpoint

- Tested code HEAD: `006d5c38fd7606f103751c7f4576bd5ab1aab5f0ad41a13fc9465e389f494dbe`.
- Repository API `pushed_at=2026-12-27T17:40:30Z`; 22 branches.
- CI [52146618880](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52146618880) SUCCESS: Python 3.11/3.12/3.13 each 1011 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.

### Implemented scope

- Added `EcologicalRelationElementCounterfactualFrameV1` as a typed extension of the existing V6 `EcologicalCounterfactualFrameV1`; it reuses the existing bundle field and the existing isolated worker.
- The frame binds `relation_ref`, `denied_target_ref`, `denied_constraint_ref`, `remaining_element_refs`, `counterfactual_relation_constraint_basis_digest` and `counterfactual_relation_basis_digest`.
- It requires the relation identity to remain in the semantic domain while the corresponding relation constraint is absent from the counterfactual scope; the base frame independently validates target removal, scope/evidence consistency and evidence-domain projection.
- The bundle validates the frame against the base schema/6 V2 element: exactly one element denied, all base element bindings are V2, remaining refs are exact, the denied target belongs to the relation participants but is not itself a CA participant, CA participants remain in the identity target set, the frame's relation constraints preserve all unrelated constraints, and V2 scope/evidence/object-domain/basis digests match the frame.
- Frame and denial-node keys now use `(relation_ref, denied_target_ref, denied_constraint_ref)`; the existing `FiniteRuleCompositionalCertificateChecker` dispatches by this key.
- The existing P_id denial certificate builder/verifier accepts optional `denied_constraint_ref`; the verifier checks the evidence payload's exact element ref and uses `COUNTERFACTUAL_RELATION_ELEMENT_DENIAL` for this denial mode.
- Focused tests cover the frame shape, semantic relation binding, collapsed scope and digest consistency. Python and infrastructure CI all pass at the exact code HEAD.

### Not yet accepted

This unit does not yet constitute an A10-3 element-denial proof. The following are still open:

1. Independently recompute `counterfactual_relation_constraint_basis_digest` from the actual participant P_id proof refs, frame scope relation-basis digest, evidence snapshot, rule snapshot and parameter boundary; it is currently a supplied digest checked for consistency, not independently reconstructed.
2. Bind `counterfactual_relation_constraint_basis_digest` and `counterfactual_relation_basis_digest` into the P_id denial certificate assignment, witness digest and denial evidence payload.
3. Execute a real source-task V6 replay using an element frame with non-empty `denied_constraint_ref`; current tests cover the frame contract but not this end-to-end dispatch.
4. Verify the source certificate root's exact semantic role and subject for each derivation, element-denial/collapse, non-substitution and participant-CA proof.
5. Verify finite candidate-language completeness and explicit resource/search bounds.
6. Integrate the verified element frames into schema/6 relation-root semantics, then obtain an isolated V6 root PASS on the exact bundle digest.

The schema/6 semantic kernel remains fail-closed/INCONCLUSIVE. R01.3 is OPEN, R01 remains PARTIAL, and public R01 availability remains `DECLARED_NOT_FORMALIZED`.

### Work-unit register delta

| Unit | State | Boundary |
|---|---|---|
| R01.3.1a | ACCEPTED | Exact schema/5 obligation-node proof-reference closure |
| R01.3.1b | IMPLEMENTED PROTOTYPE / NOT ACCEPTED | Schema/6 V2 element envelope and digest/rule binding |
| R01.3.2a | IMPLEMENTED CONTRACT / NOT ACCEPTED | V6 element-denial frame shape, bundle cross-check and triple-key dispatch |
| R01.3.2b | OPEN | Independently recompute and bind counterfactual relation basis digests; real V6 source replay |
| R01.3.3 | OPEN | Canonical production graph builder and trusted RuleStore/RuleProtocol rule artifacts |
| R01.3.4 | OPEN | Positive schema/6 relation-root V6 PASS |
| R01.3.5 | OPEN | Admission/PostgreSQL/SIR adversarial matrix and R01 closeout |

Proceed with R01.3.2b; do not repeat the schema/6 envelope or frame contract already present. Do not create a parallel proof engine or checker.


## 21. R01.3.2b counterfactual basis recomputation and P_id denial binding — IMPLEMENTED / UNIT TESTS GREEN / V6 ELEMENT REPLAY OPEN (2026-12-28 JST)

### Exact tested checkpoint

- Repository API `pushed_at=2026-12-27T17:59:49Z`.
- Active branch `research/r01-proof-certificate-v2-recovery-2026-12-27`, 22 branches.
- Tested code HEAD `25017b3914a4e1dc725782b59a61311fe737a4c1500c7bccb2632796278d32a0`.
- CI [52148919686](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52148919686) SUCCESS: Python 3.11/3.12/3.13 each 1012 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.

### Implemented

1. Added canonical `ecological_relation_precondition_basis_digest`; the existing relation precondition resolver and V6 bundle validation share the exact formula.
2. Bundle validation recomputes the counterfactual relation-constraint basis using participant refs and the actual ordered artifact participant P_id proof refs, counterfactual relation-basis scope digest, evidence snapshot digest, frozen rule snapshot digest and parameter boundary digest. It rejects mismatched participant order/coverage and mismatched supplied basis.
3. P_id counterfactual-denial certificate builder requires the denied element ref and both counterfactual basis digests as an atomic field group. It binds these into witness content/digest and certificate assignment.
4. ProofCertificateV2 node validation accepts only the legacy target-denial assignment shape or the complete extended element-denial assignment shape; partial extended shapes are rejected.
5. The existing V6 compositional checker forwards both basis digests and denied_constraint_ref to the P_id verifier. The verifier checks certificate assignment and evidence payload, and requires the element-denial revocation reason when the denied element is present.
6. Added a builder-level test using a canonical P_id identity certificate; full Python, PostgreSQL and Alpha Compose CI passed.

### Explicit non-acceptance boundary

- R01.3.2b has green unit/build validation, but the bundle recomputation branch is not yet accepted through an actual schema/6 element-frame bundle.
- No independent subprocess V6 replay with non-empty denied_constraint_ref has passed.
- The P_id verifier's element-specific evidence payload/revocation path is not yet exercised end-to-end.
- No source proof role/subject validation or schema/6 relation-root V6 PASS exists.

### Work-unit register

| Unit | State | Scope |
|---|---|---|
| R01.3.2a | IMPLEMENTED CONTRACT / NOT ACCEPTED | Typed element frame, collapse checks and triple-key dispatch |
| R01.3.2b | IMPLEMENTED / UNIT TESTS GREEN / INTEGRATION OPEN | Canonical basis recomputation and P_id denial assignment/witness/evidence binding |
| R01.3.2c | OPEN | Real schema/6 V6 source-task bundle, round-trip, isolated worker PASS and tamper matrix |
| R01.3.3 | OPEN | Canonical production graph builder and trusted RuleStore/RuleProtocol artifacts |
| R01.3.4 | OPEN | Positive schema/6 relation-root V6 PASS |
| R01.3.5 | OPEN | Admission/PostgreSQL/SIR adversarial matrix and R01 closeout |

Proceed with R01.3.2c. Reuse the existing worker and bundle; do not repeat or fork the completed basis/frame implementation.


## 22. R01.3.2c — real V6 element-denial source-task replay, typed-frame round-trip and tamper acceptance (2026-12-28 JST)

### Live repository and exact green checkpoint

- Authorized repository only: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`.
- Repository API `pushed_at=2026-12-27T19:44:52Z` at the tested code checkpoint.
- Active branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`; 22 branches were enumerated and compared. Default `main` remains behind and is not the active engineering line.
- Exact tested code HEAD: `071a90152bf629cab55369f4ac8650d9b2e6d3c710ef16dbe8fcd736ad285ecb`.
- Exact CI [52161757387](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52161757387) SUCCESS, all five jobs:
  - Python 3.11: 1012 passed, 7 skipped.
  - Python 3.12: 1012 passed, 7 skipped.
  - Python 3.13: 1012 passed, 7 skipped.
  - PostgreSQL 16: 83 passed.
  - Alpha Compose: 83 passed.
- Tree at this code HEAD: 429 entries; 128 `src/lcse_nextgen` Python files; 95 `tests/nextgen` Python files; 54 SQL migrations.

### Implemented and independently exercised

1. Extended the existing `test_v6_worker_replays_element_counterfactual_denial_from_bound_frame` path rather than creating a parallel harness. It uses the real two-participant P_id relation fixture, signed participant identity bindings, the existing V6 bundle builder, the existing `SubprocessIndependentProofChecker`, and a non-empty `denied_constraint_ref`.
2. The source-task certificate now binds the denied constraint and both counterfactual relation-basis digests in the denial witness and ProofCertificateV2 assignment. The denial evidence payload carries the exact denied constraint ref, and the source evidence revocation is re-signed with `COUNTERFACTUAL_RELATION_ELEMENT_DENIAL`.
3. The V6 source-task bundle contains a schema/6 relation artifact and `EcologicalRelationElementCounterfactualFrameV1`; bundle validation independently recomputes the counterfactual relation-constraint basis from participant P_id proof refs, frame scope relation basis, evidence snapshot, frozen rule snapshot and parameter-boundary digest.
4. The direct P_id verifier returns the element-denial proof result, and the isolated subprocess V6 worker returns PASS for the exact bundle digest.
5. Fixed the existing bundle hydrator to dispatch the additive element-frame subtype while retaining the base frame collection annotation. Canonical round-trip now preserves the concrete frame subtype and exact payload.
6. Fixed environment-derivation artifact binding hydration: the serialized `schema` and computed `parameter_boundary_digest` are validated as derived fields, not mistaken for constructor fields or silently trusted. The round-trip test verifies both successful reconstruction and rejection of a tampered derived boundary digest.
7. Added fail-closed tamper tests for a mismatched denied-constraint/frame binding, a mismatched counterfactual relation-constraint basis, and a tampered evidence snapshot. All are rejected by the existing bundle validation path.

### Strict acceptance boundary

**R01.3.2c is ACCEPTED only for the bounded V6 source-task/frame/hydration/tamper scope above. It does not accept R01.3.2 as a whole or any relation-root proof.**

The test fixture deliberately uses:
- one shared typed predicate from the frozen semantic snapshot for both participant boundary anchors;
- a synthetic pre-expansion baseline scope-basis digest because this fixture's baseline and relation scope otherwise share the same relation-basis projection;
- synthetic local proof-reference entries for constraint establishment, minimality, non-substitution, parameter anchoring and target-denial obligations.

These fixture values exercise typed schema, digest binding, V6 transport and denial replay. They are not independently attested semantic proofs, do not prove participant-exclusive P(S) boundaries, do not prove a real environment parameter transition, and do not discharge source-proof role/subject validation. The schema/6 artifact certificate digest is intentionally distinct from the source-task denial certificate; this is a source-task replay, not a relation-root V6 PASS.

### Updated work-unit register

| Unit | State | Acceptance boundary |
|---|---|---|
| R01.3.1a | ACCEPTED | Exact schema/5 obligation-node proof-reference closure |
| R01.3.1b | IMPLEMENTED PROTOTYPE / NOT ACCEPTED | Schema/6 V2 element envelope and digest/rule binding |
| R01.3.2a | ACCEPTED, BOUNDED | Typed element frame, base-scope cross-check and triple-key dispatch through V6 |
| R01.3.2b | ACCEPTED, BOUNDED | Canonical counterfactual basis recomputation and denial assignment/witness/evidence binding |
| R01.3.2c | ACCEPTED, BOUNDED | Actual isolated V6 source-task replay, canonical round-trip, derived-field hydration and tamper rejection |
| R01.3.2d | OPEN | Source proof role/subject binding and signed target-contract/root-output verification |
| R01.3.3 | OPEN | Canonical production relation graph builder and trusted RuleStore/RuleProtocol rule artifacts |
| R01.3.4 | OPEN | Positive schema/6 relation-root V6 PASS on the exact bundle digest |
| R01.3.5 | OPEN | Admission/PostgreSQL/SIR adversarial matrix and R01 closeout |

The earlier ODC-05-R01.1-CF-01C source-task replay requirement is now satisfied at the isolated V6 source-task boundary. Attaching the independently replayed denial proof as a role-verified source edge in the canonical relation-root DAG remains part of R01.3.2d/R01.3.3; do not count this source-task PASS as root closure.

R01 remains PARTIAL; public R01 availability remains `DECLARED_NOT_FORMALIZED`. Schema/6 relation semantics remain fail-closed/INCONCLUSIVE. No positive relation-root V6 PASS exists.

### Next canonical task — R01.3.2d

1. Strengthen the existing `EcologicalProofReferenceAttestation` local-proof path so the source certificate root node's `structure_ref`, `effect` and assignment digest must exactly match its signed `ProofTargetContract` expected structure/effect/assignment.
2. Add one versioned role-binding contract to the existing ecological relation artifact path, not a second proof-reference engine. Bind each element's constraint-establishment, minimality, non-substitution and P_id counterfactual-denial proof refs to exact role, constraint, participant/target subject, expected effect and assignment.
3. Verify every role binding against its actual source `EcologicalProofReferenceAttestation`, source certificate root, signed target contract, source scope/evidence/rule snapshots and successful revalidation receipt. A generic proof ref or PASS receipt without role/subject equality is insufficient.
4. Replace the shared-predicate and synthetic proof-ref fixture placeholders with independently attested participant-exclusive boundary and element-role proofs before claiming semantic acceptance.
5. Only after R01.3.2d closes, implement the canonical production relation-root graph builder in the existing replay/artifact modules, then require an isolated V6 relation-root PASS. Preserve the strict R01.1–R11 → thirteen-relation total acceptance → ODC-05 close → SCO order.


## 23. R01.3.2d1 — local source-proof root output must match its signed target contract (2026-12-28 JST)

### Tested checkpoint

- Repository API `pushed_at=2026-12-27T19:50:34Z`.
- Active branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`.
- Exact code HEAD: `7df0e97b49968a65cb437a4d782af0966f89904b4e6bc81aa8db71e69a4dbd91`.
- CI [52162434401](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52162434401) SUCCESS, all five jobs:
  - Python 3.11/3.12/3.13: 1012 passed, 7 skipped each.
  - PostgreSQL 16: 83 passed.
  - Alpha Compose: 83 passed.

### Implemented

- Strengthened the existing `EcologicalProofReferenceAttestation.validate` local-proof branch.
- The source certificate's exact root node must now match the signed `ProofTargetContract` on `structure_ref`, `effect`, and `digest(assignment)`.
- The root check is performed independently of other source-issue aggregation, so a forged/stale target contract cannot conceal a root-output mismatch.
- Added three adversarial cases mutating the target contract's expected effect, expected structure and expected assignment digest. Each produces `ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_ROOT_TARGET_CONTRACT_MISMATCH`.
- Existing V6 worker, attestation schema, ProofCertificateV2 and proof-reference closure graph are reused; no parallel attestation/checker was introduced.

### Acceptance boundary

**R01.3.2d1 is ACCEPTED.** This is generic source-certificate-root ↔ signed-target-contract integrity only. It does not yet establish that a source proof is the correct semantic role or subject for an R(S_n) element. A correctly signed generic `LOCAL_PROOF:PROVEN` contract is still insufficient for an element role.

### Updated work-unit register

| Unit | State | Boundary |
|---|---|---|
| R01.3.2d1 | ACCEPTED | Generic local source root output matches signed target contract |
| R01.3.2d2 | OPEN | Explicit element proof role/subject binding against V2 element, participant P_id, counterfactual frame and source attestation |
| R01.3.2d | OPEN | Composite role/subject source-proof validation; closes only after d2 |
| R01.3.3 | OPEN | Canonical production relation-root graph builder and trusted RuleStore/RuleProtocol artifacts |
| R01.3.4 | OPEN | Positive schema/6-or-later relation-root V6 PASS on exact bundle digest |
| R01.3.5 | OPEN | Admission/PostgreSQL/SIR adversarial matrix and R01 closeout |

### Next canonical task — R01.3.2d2

Extend the existing `EcologicalProofReferenceBinding` / `EcologicalRelationProofArtifact` path with a versioned role/subject contract for the element-specific proof refs:
- constraint establishment;
- element minimality/counterfactual collapse;
- non-substitutability;
- P_id counterfactual denial for a named CA participant.

For each role, bind the exact relation/constraint/participant subject, expected source effect, expected structure and assignment digest to the actual `EcologicalProofReferenceAttestation`, source certificate root and signed target contract. Cross-check P_id denial against the exact frame, denied target, both basis digests and denial evidence. Audit the existing artifact PostgreSQL schema/version constraints before selecting the next schema version/migration. Do not create a parallel proof-reference or attestation subsystem.


## R01.3.2d2 — versioned element role/subject contract (2026-12-28 JST)

State: IMPLEMENTED / CI GREEN / NOT ACCEPTED as complete R01 source-role closure.

### Canonical owners and changes

- ecological_relation_replay.py: canonical EcologicalProofReferenceBinding role/subject fields, artifact schema/7, builder support and R01 element role-subject cross-check. This remains the single artifact owner.
- ecological_proof_reference_attestations.py: schema/4 role-bound source attestations; the source certificate root assignment must match the signed ProofTargetContract role and subject. This remains the single attestation owner.
- proof_checker_worker.py: the existing independent worker enforces the same role/subject equality; no new worker.
- relation_semantics.py: V2 element input schema/3 carries explicit denial-proof-to-CA-participant subject pairs; the precondition resolver includes these denial refs in the exact required-proof-ref set.
- open_domain.py and proof_replay_bundle.py: existing hydration paths restore schema/2 and schema/3 payloads with additive-field backward compatibility.
- Existing PostgreSQL artifact/scope stores remain the persistence owners. JSONB payload compatibility means no DDL migration was required for these additive fields.

### Element role contract

| Role | Required subject |
|---|---|
| R01_RSN_ELEMENT_ESTABLISHMENT | Exact constraint_ref |
| R01_RSN_ELEMENT_DENIAL_COLLAPSE | Exact constraint_ref |
| R01_RSN_ELEMENT_NON_SUBSTITUTION | Exact constraint_ref |
| R01_PARTICIPANT_P_ID_DENIAL | Exact CA participant_ref, from schema/3 explicit proof-ref/participant mapping |
| R01_DERIVED_TARGET_P_ID_DENIAL | Exact derived target_ref |
| PARTICIPANT_P_ID_IDENTITY | Exact identity participant_ref |

Role-bound local source attestations require attestation schema/4. The source certificate root's signed target contract, structure, effect, assignment digest, semantic role and subject must all agree. The existing V6 worker checks this independently. Schema/7 artifact validation checks the typed element role/subject coverage and P_id identity role/subject. Schema/7 still passes through the existing fail-closed public semantic gate; no R01 availability promotion is implied.

### Remaining boundary

The schema/7 helper currently uses a generic relation-obligation role fallback for relation-level refs not covered by the explicit element/target maps. R01.3.3 must replace that fallback with obligation-specific role/subject bindings for the remaining R01 obligations and then build/replay the complete canonical relation-root graph. No relation-root V6 PASS, complete R01 acceptance or ODC-05 closure exists yet.


## R01.3.3 — obligation role/subject closure and production relation-root construction

| Subunit | State | Boundary |
|---|---|---|
| R01.3.3a | IMPLEMENTED / CI GREEN | The existing schema/7 validator maps all twelve canonical R01 obligation kinds to allowed semantic roles and exact subjects; generic fallback is rejected. |
| R01.3.3b.1 | IMPLEMENTED / CI GREEN | Canonical ProofCertificateV2 relation-root DAG assembler: exact participant identity, proof-ref/obligation/root edge closure, RuleStore published-record/receipt linkage, node budgets and RuleProtocol digest. Bounded two-obligation fixture only. |
| R01.3.3b.2 | OPEN | Full production schema/7 builder for all twelve R01 obligations, using typed source proof refs/attestations, trusted RuleStore expressions, relation artifact sealing and signed target-contract binding. |
| R01.3.4 | OPEN | Independently replay the exact relation-root bundle through the existing isolated V6 worker and obtain PASS. |
| R01.3.5 | OPEN | PostgreSQL persistence, admission and SIR handoff plus adversarial/invalidation acceptance matrix. |

### R01.3.3a role/subject mapping

The schema/7 role validator uses the existing obligation_bindings and required_proof_refs. It requires exact proof-ref coverage and rejects generic relation-obligation roles. It validates:

- PARTICIPANT_IDENTITY_INDEPENDENCE → exact participant_ref.
- R_SN_DERIVED_FROM_PARTICIPANT_P_ID → either a typed R_SN element-establishment proof with its exact constraint_ref, or a relation-level R_SN derivation proof with relation_ref.
- SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING → exact scope_id.
- RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED / MINIMAL / NON_SUBSTITUTABLE → exact constraint_ref or participant_ref from the schema/3 element map.
- ENVIRONMENT_PARAMETER_ANCHORED → exact parameter_ref.
- SOURCE_CORE_PRESERVED / SOURCE_NON_ALIENATION → exact source_ref.
- TARGETS_INDEPENDENT → exact target_ref per target or a single relation-level subject.
- TARGET_DENIAL_COLLAPSES_SOURCE_CORE → exact target_ref per target or a relation-level subject; a typed target P_id denial witness may be used only when its subject equals the target.
- PARTICIPANT_P_ID_VALID → identity receipt refs are separately checked against exact participant identity bindings.

The validator does not create source proofs or the root certificate. R01.3.3b remains a separate, explicitly open builder task.


## R01.3.3b.1 — canonical relation-root DAG assembler (2026-12-28 JST)

**State: IMPLEMENTED / CI GREEN / BOUNDED SUBUNIT ONLY.** This does not close R01.3.3b, R01, or ODC-05.

### Canonical owner and behavior

- Owner: `src/lcse_nextgen/ecological_relation_replay.py`, function `build_ecological_relation_root_certificate_v2`.
- The function assembles one `ProofCertificateV2` from the existing typed proof-reference leaves, obligation nodes and one relation root. It is a graph assembler; it does not create a second proof model.
- It checks participant identity bindings against the P_ID_RECEIPT proof-reference bindings; scope basis, RuleStore snapshot and root assignment digests; one-to-one direct proof-reference binding/node coverage; required-proof-ref coverage across obligations; obligation binding/node coverage; canonical node ordering; active published RuleStore record and PUBLISH receipt digest linkage; duplicate/node-budget constraints; and final `ProofCertificateV2.validate()` for generic DAG topology/connectivity. It deliberately does not duplicate relation-specific obligation/root edge or role/subject validation; those remain owned by `EcologicalRelationProofArtifact.validate_against()` and `validate_r01_role_subject_bindings()`.
- It computes the certificate's `rule_protocol_digest_v2` from the assembled canonical node sequence.
- Source-attestation signature/closure verification and finite-rule expression replay remain the responsibility of the existing independent V6 worker. The assembler does not mint source attestations, resolve or execute rule expressions, seal the final relation artifact, or sign the final ProofTargetContract.

### Test and verification

The existing bounded two-participant relation-root fixture now calls the canonical assembler rather than manually instantiating the final `ProofCertificateV2`. It asserts the requested relation proof ref is preserved and rejects a missing proof-reference leaf and a disconnected root graph. This fixture has two obligation nodes; it is not the complete twelve-obligation schema/7 R01 root.

Tested code HEAD: `b090a68f33e9cf27864c168423c35f4fa1120460db4c1359fcab7cfba2c85d06`.
CI [52317062819](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52317062819) SUCCESS:
- Python 3.11: 1015 passed, 7 skipped.
- Python 3.12: 1015 passed, 7 skipped.
- Python 3.13: 1015 passed, 7 skipped.
- PostgreSQL 16: 83 passed.
- Alpha Compose: passed.

### Exact remaining work

- **R01.3.3b.2 OPEN:** construct all twelve canonical R01 obligation nodes from explicit schema/7 role/subject bindings and trusted published RuleStore/RuleProtocol expressions; derive each obligation binding and output digest; construct the root from the complete obligation set; seal the schema/7 artifact and bind it to the signed target contract and frozen scope/evidence/rule/parameter snapshots. Keep source-attestation and rule-expression verification in the existing V6 worker.
- **R01.3.4 OPEN:** replay the exact complete schema/7 relation-root bundle through the existing isolated V6 worker and obtain PASS on the exact bundle digest.
- **R01.3.5 OPEN:** PostgreSQL durable artifact → coordinator → admission SATISFIED → authorized SIR handoff, plus the complete adversarial/invalidation matrix.

Do not repeat R01.3.2a/b/c/d2, R01.3.3a, or the already implemented V6 worker/ProofCertificateV2/RuleStore/attestation/hydration infrastructure. R01 remains PARTIAL and publicly `DECLARED_NOT_FORMALIZED`; ODC-05 remains OPEN; SCO has not formally started.


## ODC-05 cross-cutting catalog support — stable relation IDs (2026-12-28 JST)

The existing `EcologicalRelationKind` enum now exposes:
- `global_id`: stable source taxonomy ID 1–14.
- `odc05_work_unit_id`: #1–4 map to R01–R04; #7–13 map to R05–R11; #5/#6 return None because they are already bounded-formalized; #14 returns None because it is the independent-rank `LOGICAL_ABSOLUTE_DOMAIN` boundary.
- `is_same_rank_relation`: true for the thirteen ordinary relation forms, false only for #14.

The canonical persisted identity remains `relation_kind.value`; numeric global IDs and ODC work-unit IDs are derived governance metadata, not a second database identity column. Test owner: `tests/nextgen/test_relation_semantics.py::test_relation_catalog_has_stable_global_ids_and_odc05_crosswalk`. This is part of the existing ODC-05 catalog/acceptance work, not a new relation or a duplicate R-unit.

Verification: CI [52317062819](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52317062819) SUCCESS — Python 3.11/3.12/3.13 each 1015 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose passed.


### R01.3.2d2 A10-3 element-denial source-task replay follow-through — 2026-12-29 JST

**State: IMPLEMENTED / CI GREEN / SOURCE-TASK ONLY.** This is a continuation of the existing R01.3.2d2 role/subject and counterfactual-frame work, not a new or parallel work unit.

- The existing typed `EcologicalRelationElementCounterfactualFrameV1` is now exercised with an independently rebuilt counterfactual evidence snapshot that keeps the participant object universe and denies the exact R(S_n) element. It is distinct from the existing target-denial frame that removes a derived target.
- The frame revokes the source P_id evidence subset under the worker-pinned evidence-revocation authority and includes a signed false-state claim for the same participant. The existing P_id projector recomputes the candidate truth table; the test does not hand-author the result.
- The typed `P_ID_COUNTERFACTUAL_DENIAL` node binds the exact relation ref, denied constraint ref, counterfactual scope/evidence digests and both relation-basis digests. The role/subject contract binds the denial proof to the exact CA participant and the element denial role to the exact constraint ref.
- The direct `PIdIdentityProofNodeVerifier` result is PROVEN; the existing isolated subprocess V6 worker returns PASS on the exact source-task bundle digest. The proof-certificate builder now accepts both target-denial (distinct source/target) and element-denial (same source/target) assignments when the element frame is explicitly bound; the independent verifier enforces the relevant relation-specific identity condition.
- CI [52343674579](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52343674579) SUCCESS: Python 3.11/3.12/3.13 each 1016 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.

**Not accepted by this subunit:** full relation-root collapse, all twelve R01 obligations in one production-built schema/7 DAG, positive full relation-root V6 replay, durable PostgreSQL/coordinator/admission/SIR closure, or the complete R01 adversarial matrix. Keep R01.3.3b.2, R01.3.4 and R01.3.5 OPEN. Do not repeat the source-task replay, typed frame, revocation path, P_id verifier or V6 dispatch once this exact acceptance is recorded.


---

# ODC-05 NORMATIVE ENGINEERING GUARDRAIL — 2026-12-29

Read first: `00_PROJECT_CONTROL/ODC_05_ENGINEERING_GUARDRAILS_AND_EXECUTION_PLAN_V1.md`. This document supersedes any conflicting process wording in earlier historical work-unit notes.

- ODC-05 is finite formalization of the thirteen existing same-rank ecological relation semantics for task-local open-domain application closure. It is not global relation enumeration or global ontology closure.
- The thirteen forms are semantic entries in one shared bottom meta-logic and one shared relation kernel. They are not thirteen independent middleware/proof/store/worker/admission engines.
- #5 boundary mutual exclusion and #6 binary opposition reuse their existing bounded implementations; do not rebuild them. R01–R11 map to the remaining global IDs #1–4 and #7–13. #14 `LOGICAL_ABSOLUTE_DOMAIN` is a reserved independent-rank logical placeholder, not a same-rank relation edge or automatic runtime superuser permission.
- Relation judgments are scoped, plural and dynamic. Multiple relations may coexist; relation status can change with structure evolution, evidence, parameters, time or rules. Evaluate only relations required by the current operation; no unconditional thirteen-way scan and no forced unique label.
- Every relation must satisfy the formalization checklist, bounded acceptance predicate and immediate-freeze rule in the guardrail plan. Aggregate acceptance checks shared-kernel consistency only; it does not reopen accepted relation work.

## R01 recovery boundary

R01 remains PARTIAL / public availability `DECLARED_NOT_FORMALIZED`. Reuse all accepted R01 subunits and existing P_id, ProofCertificateV2, V6 worker, RuleStore, PostgreSQL and coordinator infrastructure. The only remaining objective is the single complete relation-root path: canonical twelve-obligation schema/7 root → exact full-root V6 PASS → same-artifact PostgreSQL digest readback → coordinator/admission SATISFIED → authorized SIR handoff → frozen adversarial matrix. Keep the legacy schema/4 fixture only as a negative regression. Do not repeat already accepted source-task, role/subject, artifact hydration, storage or bounded assembler work. Do not add obligations without a source-theory requirement or demonstrated counterexample.

This guardrail is normative for future work. Historical progress entries remain historical and must not be interpreted as current-head status.


## 2026-12-29 live-code reconciliation — R01.3.3b.2

**State: PARTIAL — structural root assembler implemented; full schema/7 relation proof remains OPEN.**

Current owners:
- `src/lcse_nextgen/ecological_relation_replay.py::build_ecological_relation_root_certificate_from_published_rules_v3`: builds the canonical twelve-kind R01 DAG from published finite-rule/3 expressions, typed proof-reference leaves and the existing RuleStore snapshot.
- `src/lcse_nextgen/ecological_relation_replay.py::validate_r01_role_subject_bindings` (the existing canonical role/subject validator, now reused directly by the published-rule root builder): checks exact participant/element/scope/parameter/source/target role-subject coverage before returning the root certificate.
- `tests/nextgen/test_ecological_local_proof_attestation.py`: positive twelve-kind published-rule assembly and negative role-subject substitution test.

Important boundary: the published-rule root is now passed through the existing schema/7 artifact constructor and its structural validator. This is still not a semantic R01 proof. The final relation semantic verifier requires witness-bearing obligation nodes and independently recomputes their payloads; the root builder currently emits frame/member-ref nodes only. The previous test fixture's single-source-proof reuse is replaced by distinct role-bound proof refs. The full root has not yet passed V6 as the relation root, durable PostgreSQL artifact readback, coordinator/admission SATISFIED or authorized SIR handoff.

Next exact unit: complete schema/7 artifact + witness-bearing obligation node construction from the existing typed R01 element/environment bindings; then plug that exact artifact into the existing V6/PostgreSQL integration path. Keep R01.3.3b.2, R01.3.4 and R01.3.5 OPEN until their actual end-to-end acceptance predicates pass. Do not repeat finite-rule/3 support, RuleStore publication, V6 expression hydration, or the twelve-kind structural assembler.


## 2026-12-29 checkpoint update — schema/7 root-to-artifact structural integration

Code checkpoint: `63e9f3a9f3874d8328ed600b6aff5d0308cde22373b0e900037df12b43cda48a`; repository API `pushed_at=2026-12-28T23:42:36Z`; active branch `research/r01-current-recovery-2026-12-29`. CI run [52410574183](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52410574183) (run 4442) SUCCESS, 5/5 jobs. Python 3.11/3.12/3.13 each: 1024 passed, 7 skipped, 1 warning. PostgreSQL 16 tenant/RLS/store integration and Alpha Compose/API image validation passed.

R01 remains PARTIAL / public availability DECLARED_NOT_FORMALIZED. New verified implementation:
- `build_ecological_relation_root_certificate_from_published_rules_v3` builds the twelve canonical obligation kinds using published finite-rule/3 expressions.
- The builder now requires typed V2 R(S_n) element bindings and a typed environment-derivation binding; checks the exact relation-frame digests; and delegates role/subject validation to the existing `validate_r01_role_subject_bindings` owner.
- `tests/nextgen/test_ecological_local_proof_attestation.py` exercises the root builder, schema/7 artifact construction and structural validation, plus a negative role-substitution case.
- No second role validator, proof engine, V6 worker, artifact store or admission path was added.

This fixture still uses synthetic local proof-reference leaves. It does not establish source-attestation closure or semantic witness truth. The semantic verifier currently requires witness-bearing nodes for eight obligation kinds: participant identity independence, R(S_n) derivation, element establishment, element minimality, element non-substitution, source-core preservation, source non-alienation and target independence. The other four obligations are covered by P_id, scope, parameter and target-denial typed records; do not invent extra witness obligations.

Next exact child unit: create the typed obligation-witness manifest and per-subject witness-bearing obligation nodes, bind the manifest digest and subject to the ProofCertificateV2 nodes, and have the existing semantic verifier independently recompute each witness. Then replace synthetic refs with real source-attested proofs and carry the same schema/7-or-newer artifact through full-root V6, PostgreSQL digest readback, coordinator, admission and authorized SIR handoff. No parallel witness engine or test harness. The independent-rank #14 self-proof is outside ODC-05 and is not an ODC-05 closure gate; #14 is excluded from same-rank relation computation.


## 2026-12-29 witness-complete schema design freeze (implementation pending)

The next R01 unit is now bounded as follows: schema/7 remains the structural root-to-artifact baseline; witness-complete artifact candidate is schema/8 with one typed `EcologicalRelationObligationWitnessManifestV1`. Entries are keyed by `(obligation_kind, subject_ref)`, contain subject-specific facts/digest, and bind the relation/scope/evidence/rule/relation-basis/parameter/source/participant/element frame. Exclude `proof_target_assignment_digest` from the manifest to avoid circularity; it remains in the ProofCertificateV2 frame and is independently checked.

The ProofCertificateV2 obligation nodes bind the manifest digest and witness subject through the designated witness-source proof ref. The semantic verifier independently recomputes the manifest facts. No witness data is represented as if it were attested by a source proof; the existing source proof DAG/attestation closure remains a separate mandatory gate. Eight witness families only; the other four R01 obligations remain bound through P_id, scope/evidence, parameter and target-denial typed records. This design uses the existing finite-rule/3, ProofCertificateV2, V6, artifact store, and semantic verifier; no new engine or worker.


## 2026-12-29 recovery checkpoint — schema/8 prototype removed

- Active branch: research/r01-current-recovery-2026-12-29.
- Current HEAD: 51d789fee3b51b63a305ae9604a0def1490576942c641a9ec542647c8c823a57.
- Repository API pushed_at=2026-12-29T01:40:27Z.
- CI 52426957230 SUCCESS, all five jobs; Python 3.11/3.12/3.13 each 1024 passed, 7 skipped, 1 warning; PostgreSQL 16 and Alpha Compose/API image validation passed.
- A schema/8 prototype attempt failed CI run 52415848132 (22 Python failures) because test-fixture edits passed unsupported parameters to the existing semantic evaluator, mixed V1 and V2 R(S_n) contracts, and built a root expression inconsistent with the canonical root-node expression.
- Recovery commit 51d789f restored six affected code/test files to the coherent schema/7 baseline; no schema/8 implementation code remains. Normative schema/8 design in the ODC-05 guardrail section 17 is retained.
- R01 remains PARTIAL / DECLARED_NOT_FORMALIZED. No relation-root V6 PASS, full PostgreSQL artifact readback, coordinator/admission SATISFIED or authorized SIR handoff is claimed.

**Next exact unit:** implement the frozen schema/8 witness-manifest contract inside the existing owners. Derive the eight witness families from the existing semantic verifier's expected payloads; use actual independently computed P_id projections/receipts and V2 R(S_n) element contracts; bind one manifest digest and one exact subject to each witness-bearing ProofCertificateV2 obligation node; independently recompute the manifest facts in the existing semantic verifier. Keep this work in the existing replay/semantics/test owners; do not add a parallel engine or test harness. Do not touch the existing _world() function signature to accommodate a new test helper.


## 2026-12-29 schema/8 structural checkpoint — current R01 handoff

Code/test checkpoint HEAD c31fa5f332704739020d1cf6276e93c7d41981b7a483b2fc607c6b02f14f93f8; branch research/r01-current-recovery-2026-12-29; repository API pushed_at at checkpoint 2026-12-29T01:54:37Z. CI [52428857824](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52428857824) SUCCESS, 5/5 jobs: Python 3.11/3.12/3.13 each 1026 passed, 7 skipped, 1 warning; PostgreSQL 16 integration 84 passed; Alpha Compose/API image validation passed.

**Current state:** schema/8 typed witness-manifest and subject-bound obligation-node structure is implemented in the existing shared relation artifact/proof path. The root builder supports multiple subject-specific nodes per witness family and carries one manifest digest through proof-reference frames, obligation outputs and root output. Focused tests cover exact coverage, root/artifact structural validation, semantic witness-node binding and tamper rejection. The manifest is hydrated by the existing PostgreSQL artifact payload hydrator with digest parity.

**Remaining R01 gates:** (1) full semantic evaluator recomputation for the schema/8 artifact with the V2 R(S_n) element contract; (2) replace synthetic proof refs with the actual source-attested proof DAG and two real participant P_id receipts; (3) exact full-root V6 PASS; (4) same artifact PostgreSQL write/readback by digest; (5) coordinator PROVEN → admission SATISFIED → authorized SIR handoff; (6) frozen revocation/scope/parameter/role/subject/element adversarial matrix. R01 remains PARTIAL / DECLARED_NOT_FORMALIZED. Do not repeat the accepted twelve-kind structural assembler or schema/8 manifest contract; advance only the real source-attestation/V6 composition.


## 2026-12-29 correction — exact R01 source-attestation gap

The schema/8 structural root test and the real two-participant source-attestation test are complementary, not one integrated proof. The real A→B→C source DAG currently attests its own three local source proofs and the two P_id receipts; it does not attest the 13 local R01 role/subject proof refs used by the schema/8 root fixture. The schema/8 fixture's V2 element counterfactual/projection fields and environment binding are also synthetic. The actual P_id projections and counterfactual denial proof exist in the environment-derivation semantic fixture but have not yet been unified with the schema/8 artifact.

**Next exact R01.3.4 unit:** unify those existing fixtures under one frozen scope/evidence/rule snapshot; use the actual evidence-backed P_id projections and denial certificate to construct the V2 R(S_n) element, environment binding and manifest; run the full semantic evaluator; resolve/attest every one of the 13 local R01 role/subject refs through the existing source-proof provider (or prove an exact valid reuse mapping); then run the exact schema/8 artifact through existing V6, PostgreSQL, coordinator/admission and SIR. Preserve schema/4 only as negative regression. Do not count A→B→C as coverage for the 13 R01 refs, and do not rebuild schema/8 or any shared infrastructure.


## 2026-12-29 evidence-backed V2 element-input checkpoint

The environment-derivation test fixture now exposes actual baseline/expanded participant P_id projections, verified identity receipts, the counterfactual scope/evidence snapshot and the P_id denial certificate. A focused test builds the V2 R(S_n) element input from these values, canonicalizes selected predicate labels into the typed predicate-ref boundary schema, binds the actual denial proof_ref to its CA participant and exact relation_ref, resolves preconditions to READY_FOR_PROOF_CHECK, builds the upgraded relation constraint and validates the updated scope.

Code/test checkpoint HEAD 128b3f9638cab7b05e596ca4c42fabe8a2bd4c6ba7ce4d6fed71d2f0fa438c4f; pushed_at at checkpoint 2026-12-29T02:10:17Z; CI [52430942199](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52430942199) SUCCESS, 5/5 jobs; Python 3.11/3.12/3.13 each 1027 passed, 7 skipped, 1 warning; PostgreSQL 16 84 passed; Alpha Compose/API validation passed.

This test is a V2 input/constraint conformance substep only. The actual V2 element and environment binding have not yet been composed into the schema/8 artifact/root builder or full semantic evaluator. The next exact task is to do that using the same evidence-backed fixture and existing schema/8 builder, then require semantic recomputation before any source-attestation/V6 integration. The 13 local role/subject proof refs remain synthetic in the schema/8 structural root fixture.
