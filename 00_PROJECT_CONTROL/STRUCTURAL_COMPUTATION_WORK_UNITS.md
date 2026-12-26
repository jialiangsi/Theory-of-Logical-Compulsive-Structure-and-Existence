# Structural computation orchestration work units (SCO-01..SCO-08)

Version: 1.0.0  
Scope: post-ODC architecture-level algorithms for the final LCSE middleware runtime.  
Rule: this registry records existing implementation before adding code. Do not rebuild existing Nmind, ThinkGraph, five-element taxonomy/evaluator, Event, or runtime modules under new names.

## Audited current source baseline

Repository: jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence  
Branch: research/open-domain-application-closure-2026-12-26  
Audit base HEAD: aa6aed400c3de0b448115b4e93896488047fc0a597218826d3ef3152487b2bcd  
Repository API pushed_at: 2026-12-26T15:13:01Z

| Unit | Existing implementation (reuse) | Focused test evidence | Current status | Exact remaining boundary |
|---|---|---:|---|---|
| SCO-01 Five-element necessity engine | structure_information_taxonomy.py already defines all five StructuralElement values, REQUIRED/OPTIONAL/IRRELEVANT/UNKNOWN/CONFLICT statuses, and requires all five to be accounted for. StructureInformationTaskContract + StructureInformationClassification + evaluate_structure_information_task verify type selection, element necessity, evidence and proof obligations. StructuralInformation in model.py carries boundary/internal_rules/intrinsic_properties/position/facts_and_situations. | structure-information evaluator 9; taxonomy 9 | CORE IMPLEMENTED + TESTED; RUNTIME PROFILE INTEGRATION PARTIAL | Reuse evaluator. Add a typed ElementProfile projection from the existing classification/evaluation into StructureSnapshot/Nmind and ensure task-required statuses/proofs are bound to operation preconditions. Do not create a second five-element evaluator. |
| SCO-02 S_target four-element stabilizer | target_stabilizer.py + test_target_stabilizer.py; consumes existing TargetStructureContract and SI-22 taxonomy; independently assesses S_intent, S_cond, S_path, S_result; binds task/scope/semantic/rule/precision/evidence snapshot and component source/evidence/proof refs. | 10 focused tests (including source/evidence/proof verifier replay and conflict adversarial tests) | IMPLEMENTED + TESTED; SI-22 LOCK REQUIRES INDEPENDENT VERIFIER REPLAY; CROSS-RUNTIME INTEGRATION PENDING | Integrate the verified stability certificate into existing Nmind/ThinkGraph task flow without forcing full stability for tasks that do not require it; preserve partial/ambiguous/conflict states. Do not create another target contract or event engine. |
| SCO-03 Event/state model | Event and EventStatus exist in model.py; protocol coordinator has lifecycle state and durable history. | protocol coordinator 9; runtime 15 | BASE EVENT ENTITY + PROTOCOL LIFECYCLE PRESENT; GENERAL EVENT SEMANTICS PARTIAL | Extend through a versioned EventState contract: subject structures, predicate, time mode, preconditions, state-before/transition/state-after, relations, evidence, goal impact and validity. Keep fact vs description and state vs transition separate. |
| SCO-04 Instantaneous/non-instantaneous lifecycle | EventStatus, protocol coordinator, idempotency, bounded retry, checkpoint/history and readback/compensation contracts exist. | protocol coordinator 9; pipeline 39; PostgreSQL retry/replay suites | COMPONENTS IMPLEMENTED; UNIFIED LIFECYCLE PARTIAL | Compose one lifecycle contract across Nmind/Event/ThinkGraph/protocol: resume snapshot, completed nodes, idempotency, budget, cancellation, irreversible side-effect gate, readback and compensation. Do not rebuild U22 retry/recovery or protocol coordinator. |
| SCO-05 Nmind typed operation runtime | Nmind, StructureSnapshot, MetaLogicContext, ConstraintContext, OperationContract, PostconditionWitness and ReadbackContract exist in model.py. StructuralRuntime builds proposals, applies the existing reduction-branch adapter, runs primary + independent checkers, and never grants execution capability. | runtime 15; operations 13 | CORE MODEL/RUNTIME IMPLEMENTED + TESTED | Extend composition to consume SCO-01 profiles and SCO-02 stable target certificate. Keep P(S), P_id, P_task, P_exec and R(S_n) separate; do not create a second Nmind/runtime. External effects remain behind explicit authorized providers. |
| SCO-06 ThinkGraph planner/path selection | ThinkGraphPlanner validates DAG, operation trust, independent checker agreement, context, merge policy, resource budgets, termination, parallel-safe batches and read/write footprint conflicts. | ThinkGraph 13 | DAG PLANNER IMPLEMENTED + TESTED; ALTERNATIVE PATH SELECTION PARTIAL | Add explicit candidate-path generation/comparison and non-dominated candidate presentation using task-declared priorities/cost dimensions. If no task priority can select a unique path, return candidates; never invent hidden weights. |
| SCO-07 Learning/knowledge/algorithm memory | No dedicated domain-algorithm memory, skill package, application template or private-algorithm workspace module/migration found in current source tree. | none | NOT IMPLEMENTED | Build isolated records and lifecycle PROPOSED->VALIDATING->VERIFIED->APPROVED->ACTIVE/DEPRECATED/REVOKED; source/proof/test/version binding, tenant/owner ACL, encryption, audit, export/revoke and candidate-only self-improvement. |
| SCO-08 Final structural-computation integration | ODC closure, SIR V2, RuleProtocol, StructuralRuntime, ThinkGraphPlanner, proof/revalidation and protocol readback exist as separate working paths. | ODC/Protocol/Runtime/ThinkGraph suites; deployment identity protocol demo | INTEGRATION PARTIAL | Compose SCO-01..07 into one deterministic task-local execution flow with a single S_target certificate, Event lifecycle, ThinkGraph plan, Nmind proofs, evidence, result presentation and readback; then cross-domain adversarial acceptance. |

## Dependency order and non-duplication

1. SCO-02 target stabilizer (highest immediate priority; consumes the existing TargetStructureContract and SI-22).
2. SCO-01 ElementProfile-to-Nmind projection (reuse the existing taxonomy/evaluator; no second classifier).
3. SCO-03 EventState contract and transition checker.
4. SCO-04 lifecycle composition, reusing current retry/checkpoint/protocol machinery.
5. SCO-05 bind the above into the existing Nmind runtime.
6. SCO-06 extend the existing ThinkGraph DAG planner with explicit alternative path selection.
7. SCO-07 isolated knowledge/algorithm memory.
8. SCO-08 final assembly and acceptance.

Every unit must have a unique ID, owner module, input/output contract, dependency list, schema/migration list, negative tests, CI evidence, and closure record. A unit is not complete merely because its design document exists.

## SCO-02 acceptance contract

- All four S_target elements are separately represented, independently assessed and bound to one target contract + scope digest.
- Each element state is one of STABLE, PARTIALLY_STABLE, UNKNOWN, CONFLICT, INVALID; the aggregate state is derived, never model-selected.
- STABLE requires all four elements STABLE, verified evidence/proofs, no critical conflict, and a frozen target-contract digest.
- SI-22 / FULLY_STABLE_LOCKED_OUTPUT_TARGET is emitted only for aggregate STABLE.
- Partial/ambiguous/conflicted/invalid states preserve unresolved refs and permitted clarification actions; no silent auto-completion that changes user intent.
- A target delta creates a new contract version and invalidates only dependent proofs/nodes; old results remain bound to the old digest.


## SCO-02 implementation checkpoint — 2026-12-26

- Implemented `src/lcse_nextgen/target_stabilizer.py` and focused tests in `tests/nextgen/test_target_stabilizer.py`.
- The four target components are mapped exactly to the existing TargetStructureContract: intent_ref, required_conditions, method_path_ref, result_contract_ref (falling back to completion_contract_ref only when no result contract is declared; completion_contract_ref remains the acceptance contract).
- Per-element assessment states: STABLE / PARTIALLY_STABLE / UNKNOWN / CONFLICT / INVALID; aggregate states: STABLE / PARTIALLY_STABLE / AMBIGUOUS / CONFLICTED / INVALID.
- SI-22 and stable-lock digest are emitted only when all four elements are stable.
- Hardening in commit `de5e970...`: a self-consistent result digest is not accepted as proof of source verification. Full lock now requires independent replay of the same source/evidence/proof verifier decisions; forged verified-reference lists fail replay.
- CI run `51971559972` SUCCESS on code+test commit `68b69af...`: Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose/API image build all passed. SCO-02 is IMPLEMENTED + TESTED; cross-runtime integration remains pending.
- Next non-duplicate unit: SCO-01 ElementProfile projection into existing StructureSnapshot/Nmind, reusing the existing five-element evaluator. Then SCO-02 certificate binding into the runtime; these are separate subunits and must not duplicate the evaluator or Nmind engine.


- Follow-up validation: the first CI run for `de5e970...` (`51971377667`) was cancelled by the immediately following documentation push; it is not evidence of pass or fail. Additional tests now cover independent evidence/proof verifier replay and explicit conflict propagation. The next combined code+ledger commit is the CI gate; do not mark SCO-02 TESTED until its run succeeds.


## SCO-02 independent verifier replay — CI accepted

- Code commit: `de5e970a0eeaddee75876863a676a0d0faea78f3476899b7dfbe54ab37ed567e`.
- Adversarial test expansion + ledger sync: `68b69af1b555770b6f2255a6b156670c2fab35f2db79dc4ce47837e2af1a4157`.
- CI run `51971559972` SUCCESS: Python 3.11, 3.12 and 3.13; PostgreSQL 16; Alpha Compose validation, PostgreSQL acceptance and API image build.
- Ten focused target-stabilizer tests now cover four-element lock, unknown/false source handling, ambiguity, conflict, wrong digest, forged verified refs, mandatory independent source replay, independent evidence replay and proof conflict.
- The pure result digest is not treated as proof of verifier acceptance. A full SI-22 lock requires replaying verifier decisions and equality with the canonical evaluation result.



## Authoritative continuation addendum — 2026-12-27 (supersedes earlier SCO-02 status)

**Audited branch HEAD:** `3f8dadbd42f5f8888cc210546c700b28c7b57d89f348ca712c7136136b854361`; repository API pushed_at 2026-12-26T15:59:58Z. Latest CI run 51971910503 SUCCESS.

The previous 15:15 audit is stale. Do not follow its statement that SCO-02 is missing. Current source/test audit:

| Unit | Current verified status | Remaining non-duplicate work |
|---|---|---|
| SCO-01 | Existing five-element taxonomy/evaluator is IMPLEMENTED + TESTED; StructuralInformation model already carries the five fields. The typed task-relative ElementProfile projection into StructureSnapshot/Nmind and runtime precondition binding is not yet accepted as complete. | Add only the projection/consumption seam; do not rebuild taxonomy/evaluator or create another five-element engine. |
| SCO-02 | `target_stabilizer.py` and 10 focused tests exist. Four S_target elements are separately assessed; SI-22 lock requires independent source/evidence/proof verifier replay. Latest CI after replay adversarial tests is green. | Cross-runtime binding into Nmind/ThinkGraph remains the next distinct integration seam. Do not recreate TargetStructureContract or target stabilizer. |
| SCO-03 | Event base entity and protocol lifecycle exist. | Versioned EventState semantics and independently checked transition contract. |
| SCO-04 | Retry, checkpoint, idempotency, protocol readback/compensation components exist. | Compose one lifecycle across Event/Nmind/ThinkGraph/protocol; do not rebuild U22 or protocol coordinator. |
| SCO-05 | Nmind, StructureSnapshot, MetaLogicContext, ConstraintContext, operation contracts, primary/independent checkers and no-direct-execution boundary exist. | Integrate SCO-01/02 verified outputs into existing runtime; no replacement Nmind/runtime. |
| SCO-06 | ThinkGraph DAG planner, budgets, termination, parallel-safety and conflict checks exist. | Explicit alternative path candidate generation, non-dominated comparison and re-planning only. |
| SCO-07 | Dedicated governed learning/algorithm memory not found. | New unit only after source/ACL/tenant/version/proof lifecycle contract is specified. |
| SCO-08 | ODC, SIR, RuleProtocol, runtime, ThinkGraph and proof/replay paths exist separately. | One final integrated task-local flow and cross-domain acceptance, not a rewrite of those subsystems. |

Dependency sequence for Stage 1: SCO-01 projection + SCO-02 runtime binding (parallel only if interfaces remain independent), then SCO-03, SCO-04, SCO-05 composition, SCO-06, SCO-07, SCO-08. Existing code is reused; each seam gets a uniquely numbered subunit and explicit acceptance evidence.
