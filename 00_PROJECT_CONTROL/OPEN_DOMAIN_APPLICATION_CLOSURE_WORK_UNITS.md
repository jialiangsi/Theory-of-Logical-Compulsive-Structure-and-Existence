# Open-Domain Application Closure — Engineering Work-Unit Ledger

Version: 1.0.0
Normative specification: `01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_APPLICATION_CLOSURE_SPEC_V1.md`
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
| ODC-00 | Source synthesis and normative application-closure specification | SRC-001 Parts V/VII, reduction tool, computation-thinking taxonomy | Existing locality/runtime/relation documents and source PDF | Freeze normative definition, formulas, taxonomy crosswalk, non-goals and work-unit ledger | FORMALIZED (this branch) |
| ODC-01 | Local application closure contract/evaluator | ODC-00 | `locality.py` LocalScope, Dependency, LocalPresentation, present_local_result | Typed obligation graph, terminal states, required-vs-optional dependencies, cycle/missing-dependency rejection, canonical digest, tests | IMPLEMENTED; first CI exposed ordering-test defect; corrected in `85bfe9c...`; rerun pending |
| ODC-02 | Four-meta-class / 24-type structure information registry | ODC-00 | model.py StructureRef/StructuralInformation; five-element model | Versioned source-preserving registry, orthogonal multi-classification, allowed-combination checks and task-scoped relevance; tests | DEFINED |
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
| Baseline | `fedbb2a9...` | Latest API HEAD; includes isolated exact EAG-PS batch replay and migration 054 test fix | Existing baseline |
| ODC-00/01 implementation | `8ca7a8a...` then fix `85bfe9c...`; first CI run `51859771749` failed 13 new tests because the contract incorrectly required enum-value ordering; fixed by canonicalizing only the digest. New commit push run `51859874974` pending. | Spec, ledger, locality/runtime crosswalk, evaluator, package exports, tests | Await corrected CI; do not mark ACCEPTED until green |

## 6. Resume protocol

On interruption, resume in this order:
1. Re-query live API state and identify the latest commit actually pushed.
2. Read this ledger and the normative spec before planning.
3. Inspect commits since the recorded checkpoint and classify each as code, tests, docs, migration or isolated repair.
4. Read the implementation and tests for the current unit; run only missing or failing checks, not already accepted work.
5. Continue at the first unmet acceptance criterion in the earliest non-accepted unit.
6. Update the ledger in the same commit as every meaningful unit transition.
