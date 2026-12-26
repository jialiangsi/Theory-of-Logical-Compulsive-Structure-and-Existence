# Open-Domain Application Closure — Engineering Work-Unit Ledger

Version: 1.2.0
Normative specification: `01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md` (V1 is retained as historical baseline)
Repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`
Working branch: `research/open-domain-application-closure-2026-12-26`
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

| ID | Work unit | Dependencies | Existing assets | Remaining work / acceptance evidence | Status at baseline |
|---|---|---|---|---|---|
| ODC-00 | Source synthesis and normative application-closure specification | SRC-001 Parts V/VII, reduction tool, computation-thinking taxonomy | V1 historical baseline; `OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md` | Freeze normative definition, local-frame and obligation-manifest semantics, non-goals, result-state model, three-axis change model | FORMALIZED V2 |
| ODC-01 | Local application closure contract/evaluator and manifest binding | ODC-00 | `application_closure.py`, `application_closure_manifest.py`, `locality.py`, `open_domain_scope.py` | Manifest definitions separated from runtime outcomes; exact task/scope/target binding; trusted verifier; full obligation/result digests; task-only dependency graph; still requires verified-scope adapter and real pipeline integration, evidence checker, canonical presentation/readback | IMPLEMENTED + TESTED (CI 51870489234); NOT INTEGRATED / NOT ACCEPTED |
| ODC-02 | Four-meta-class / 24-type structure information registry | ODC-00 | `structure_information_taxonomy.py`, model.py StructureRef/StructuralInformation | Base four-meta-class/24-ID registry exists; still needs orthogonal sub-axis compatibility, applicability/trigger rules, five-element mapping and task-relative necessity proofs | PARTIAL; base registry implemented, semantic completion not accepted |
| ODC-02A | Five-axis preclassification and reduction-branch planner | ODC-00/02 | `structure_preclassification.py`; `open_domain_scope.py`; `proof_target_contract.py`; PostgreSQL scope resolver | Five orthogonal assessments; canonical branch plan; independent assessment/evidence/trigger verification; scope/object/identity/relation/evidence binding; signed target-contract digest; then closure-adapter and reducer integration | IMPLEMENTED + TESTED + SCOPE/CONTRACT-BOUND (CI run 51885307793 for planner; evidence-snapshot binding run pending); NOT APPLICATION-INTEGRATED / NOT ACCEPTED |
| ODC-03 | Executable seven-step structural reducer and branch orchestration | ODC-00, ODC-02 | locality.py ReductionAnchor/branch guards; EAG-PS finite P_id | Orchestrator with typed stage outputs, candidate-vs-proof boundary, falsification/alternative checks, audit trace; tests | PARTIAL |
| ODC-04 | Local P(S)/P_id reduction language and proof contract | ODC-03 | eag_ps.py, ps_identity.py, finite DSL, signed receipts | Extend language/adapter contracts by task-required types; retain bounded-language completeness labels and independent replay | PARTIAL |
| ODC-05 | Typed relation semantic contracts and R(S_n) proof kernel | ODC-02, ODC-03, ODC-04 | relation_semantics.py, ecological_relation_semantics.py, relation_constraints.py, V6 proof replay | Contract registry, participant P(S) binding, R(S_n) derivation, relation-specific double-negation/non-substitutability/CA checks; implement per relation with negative tests | PARTIAL |
| ODC-06 | Unified structural operation/meta-logic execution composition | ODC-03, ODC-04, ODC-05 | operations.py, OperationRegistry, runtime.py, ThinkGraph, MetaLogicContext | Compose P(S)/P_id + R(S_n) + P_task + P_exec + operation laws; pre/postconditions, identity-change and side-effect checks | PARTIAL |
| ODC-07 | Canonical result presentation and independent proof/readback closure | ODC-01, ODC-04, ODC-05, ODC-06 | locality.py present_local_result; proof certificates/checkers; protocol readback contracts | One typed presentation contract across every pipeline exit; exact scope/proof/evidence/trace binding; independent checker and readback | PARTIAL |
| ODC-08 | Three-axis incremental expansion and proof impact | ODC-01, ODC-07 | open_domain_scope.py, locality.py, proof_revalidation.py, PostgreSQL revalidation stores/worker | Transitive dependency closure, selective invalidation/recompute, old-scope retention, task-local incremental replay | PARTIAL |
| ODC-09 | S_target/P_task lifecycle and task/event completion | ODC-01, ODC-06, ODC-07 | TargetStructureContract, Event, ThinkGraph, runtime | Preserve intent/conditions/path/result distinction; result contract tied to readback; lifecycle and replan semantics | PARTIAL |
| ODC-10 | Cross-domain reference application and adversarial acceptance suite | ODC-01..09 | existing tests and deployment identity demo | At least two distinct domains, local success despite unrelated unknown global data, required-unknown block, conflict/out-of-scope/resource tests, expansion/replay | DEFINED |
| ODC-11 | Alpha packaging, deployment and operations | ODC-10 plus production providers | FastAPI route, PostgreSQL runtime, Compose acceptance | Production composition root, OIDC/JWKS, provider registry, sandbox, KMS, readback, TLS, observability, backup/DR/load/soak | BLOCKED / NOT STARTED |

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
