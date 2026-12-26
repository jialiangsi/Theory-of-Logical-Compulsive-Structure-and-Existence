# Open-Domain Application Closure Specification

Version: 1.0.0
Status: historical V1 engineering baseline; normative closure semantics are superseded by `OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md`
Normative successor: `01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md`.
Source basis: SRC-001, *爱与存在——逻辑迫使性结构存在论* V1.0, Part V (open-domain computation, PDF pp. 551–591), Part VII (uniqueness/completeness/determinism/minimality, pp. 592–623), structural-reduction tool chapters (approximately pp. 627–756), and computational-thinking structure taxonomy / target-output contracts (pp. 979–994).
Supersedes: any interpretation of “open-domain closure” as exhaustive reconstruction of the unknown global universe.

## 0. Normative meaning: application closure, not global-universe closure

Open-domain application closure means that an application can operate maturely in an open, unknown, and changing environment by reconstructing and computing only the local structures required by its current task; applying the required constraints and relations; validating evidence and proof obligations; producing a typed, scope-bounded result; and correctly handling what remains outside the local boundary.

It does **not** mean:
- reconstructing, enumerating, or proving the entire unknown universe;
- requiring all possible object, semantic, or evidence domains to become closed before an application can run;
- formalizing every relation kind before any local task can run;
- treating unknown facts outside the local boundary as false, irrelevant, or already understood.

A local structure is not a defective partial copy of a global structure. It is the task-relative computational object whose boundary is fixed by the target, semantic basis, required dependencies, evidence, precision, assumptions, and resource/observation limits.

The application must remain open-boundary aware: unknown external objects, unsupported semantics, insufficient or conflicting evidence, scope changes, and resource limits must remain explicit outcomes or expansion requests. They must never be silently filled by a model.

## 1. Formal local application model

Let the open environment be:
`U = (U_O, U_S, U_E)`
where object, semantic, and evidence domains may independently expand or change.

For a task `T`, define its frozen local computation frame:
`L_T = (U_L, C_L, E_L, G_T, R_T, B_T, V_T)`
where:
- `U_L`: task-relevant local object universe, inclusion/exclusion boundary and object versions;
- `C_L`: anchor, referents, target identity and local boundary conditions;
- `E_L`: claim- and scope-local evidence projection with provenance, validity and revocation state;
- `G_T`: target contract, including S_target;
- `R_T`: selected semantic, relation, operation and governance rules with versions;
- `B_T`: observation, computation, time and resource budgets plus termination conditions;
- `V_T`: semantic, rule, precision, checker and runtime versions.

The frame is immutable for one computation attempt. A material change creates a new frame and a typed delta; it does not silently mutate an in-flight computation.

A task-local computation is:
`F_T : L_T -> P_T`
where `P_T` is a canonical result presentation, not necessarily a single factual answer.

### 1.1 Local sufficiency

A local frame is sufficient for a task exactly when:
1. the target intent and completion contract are anchored;
2. the task boundary and relevant object/semantic/evidence snapshots are explicit;
3. every required structure has a typed identity contract and its P(S)/P_id obligations have an explicit result;
4. every relation actually required by this task has a versioned semantic contract, participant bindings, R(S_n) obligations, evidence and an independently checkable result;
5. every required operation has a registered semantic definition, preconditions, postconditions, side-effect/identity-change policy and meta-logic checks;
6. all critical dependencies have explicit states;
7. the output can be represented with scope, assumptions, evidence, unresolved items, proof/checker references and trace;
8. the change policy states what must be revalidated if the local boundary or any of its three axes changes.

No obligation is created merely because an object, relation or semantic type exists somewhere outside the task's dependency closure. Conversely, an obligation actually needed by the target cannot be dropped to make the task appear closed.

## 2. Closure is a layered application property

Do not collapse all closure notions into a single boolean.

| Closure layer | Required condition |
|---|---|
| Target closure | S_target intent, required conditions, method path and completion/result contract are identified to the level required by the task. |
| Boundary closure | Local object, semantic, evidence and resource/observation boundaries are explicit and frozen. |
| Structural closure | Required structures have explicit identity/structure-reduction outcomes in the declared local language and scope. |
| Relation closure | Only task-required relations are admitted; each has typed endpoints, scope, semantic version, R(S_n), evidence and proof outcome. |
| Operation closure | Each required operation has registered semantics, valid inputs, pre/postconditions, identity-change and side-effect governance. |
| Evidence/proof closure | Every critical dependency is accounted for; proof claims bind to exact snapshots and independent checker results. |
| Presentation closure | Every execution path produces one canonical, typed, scope-bounded presentation, including non-success states. |
| Change closure | Object/semantic/evidence changes produce deltas, impact analysis, selective recomputation and revalidation; old results remain immutable and old-scope bounded. |
| Execution closure (when requested) | Authorization, execution, readback and postcondition verification are separately completed. A successful command receipt alone is not completion. |

Define `Obligations(L_T)` as the finite set of task-required obligations. Each obligation has one explicit terminal state:
`SATISFIED, UNKNOWN, CONFLICT, INVALID, OUT_OF_SCOPE, RESOURCE_LIMIT, UNDECIDABLE`
or is explicitly `NOT_REQUIRED` only when it is not a required obligation.

`ApplicationClosed(L_T)` holds iff:
- the local frame is valid and frozen;
- every required dimension declared by the task has at least one corresponding obligation;
- every required obligation has an explicit terminal state;
- all dependency references resolve, the dependency graph is acyclic, and a SATISFIED obligation does not depend on a non-SATISFIED obligation;
- the canonical presentation and its scope binding are produced.

`DeterministicApplicationClosed(L_T)` additionally requires every required obligation to be SATISFIED, no unresolved/conflicting/out-of-scope/resource/undecidable/invalid state, and deterministic execution under fixed versions, snapshots, budget and tie-break policy.

Thus:
`DeterministicApplicationClosed => ApplicationClosed`
but not conversely.

An application may be properly closed with UNKNOWN, CONFLICT, OUT_OF_SCOPE, RESOURCE_LIMIT or UNDECIDABLE. Such a result is a completed, truthful handling of the current task boundary, not a successful factual determination. Missing obligations are different: they mean the application is not closed.

## 3. Canonical result presentation

Every task returns exactly one canonical presentation:
`P_T = (Kind, Payload, Scope, Preconditions, Evidence, Status, Trace, Proofs, ChangePolicy)`

Minimum requirements:
- `Kind`: determinate answer, local structure, category set, candidates, incomplete/unknown, conflict, undecidable, out-of-scope, invalid/precondition-failed, resource-limited, or execution outcome unknown;
- `Payload`: canonical typed content; candidate sets are deterministically ordered and deduplicated;
- `Scope`: exact local frame/scope digest and applicability boundary;
- `Preconditions`: satisfied and unsatisfied preconditions;
- `Evidence`: supporting/refuting evidence refs and evidence snapshot digest;
- `Status`: distinct machine-readable outcome; UNKNOWN is never FALSE, CONFLICT is never TRUE;
- `Trace`: input, transformations, operation nodes, decisions and termination reason;
- `Proofs`: proof/certificate refs, checker identity/version and verification result;
- `ChangePolicy`: what changes invalidate, preserve-old-scope-only or require instance recheck.

Canonical presentation uniqueness is about the normalized presentation for a fixed frozen frame, not about forcing every task to return one answer. A candidate set, UNKNOWN or CONFLICT can be the unique correct presentation.

## 4. Three independent open axes and local boundary handling

### 4.1 Object domain
Track object refs, types, versions, content digests, inclusion/exclusion rules and identity changes. New objects do not automatically alter old object identity; they do create new-instance obligations if the task's local universe expands.

### 4.2 Semantic domain
Track the DSL/predicate vocabulary, relation and operation contracts, type signatures, semantic versions, precision and interpretation rules. A newly admitted semantic primitive may change expressibility, proof obligations and minimality; affected proofs must be re-evaluated.

### 4.3 Evidence domain
Track evidence refs, source families, content hashes, verification receipts, validity time, expiry, revocation and claim/scope projection. Evidence changes propagate through the dependency DAG; evidence from another claim/tenant/scope must not contaminate the local projection.

### 4.4 Outside-boundary policy
For a dependency beyond the declared local frame, choose and record one of:
- report `OUT_OF_SCOPE`;
- request a scope-expansion/replanning event;
- reject the request as outside its declared contract.

Never infer that outside-boundary objects do not exist. Never silently expand the current frame. Never require exhaustive reconstruction of the outside universe.

## 5. Unified meta-logic and structural reduction

The logical-compulsive structural-reduction system is the structural reasoning foundation of the unified meta-logic, not a detached preprocessing filter. Its constraints apply to identity, relations, operations, change, target satisfaction, evidence, proof, compilation, authorization, execution and readback.

### 5.1 Standard structural reduction workflow

The runtime must implement and trace the source's standard sequence:
1. anchor referent, semantic basis, precision, logic layer and target context; identify the relevant category and exclude unrelated categories;
2. generate candidate core requirements for the target structure;
3. perform the source's double-negation/reductio checks, including category distortion, non-substitutability and exclusive-boundary tests for each candidate;
4. perform positive and reverse completeness checks and establish the minimum complete core requirement set P(S);
5. perform redundancy/minimality review without confusing causal linkage with logical redundancy;
6. semantically name and relatively define the reduced structure;
7. lock logic rank, local scope, applicability, assumptions, validity and invalidation conditions.

The higher-order ecological relation stage is separate: participating structures must first have independent identity locks. It is invoked only when the task actually requires such a relation.

A candidate generator (including an LLM) is untrusted. Candidate generation is not proof. A reduction is not formally established until its proof obligations and independent checker pass or its unresolved state is explicitly presented.

### 5.2 Five orthogonal preclassification dimensions

Before choosing the reduction branch, classify:
1. category logic: ordinary A/non-A distinction versus a proven closed binary mutually exclusive universe;
2. identity: static versus dynamic;
3. time: non-temporal versus temporally bound;
4. limit/adaptation: standard, embedded local limit scale, or paradox-conflict handling;
5. ecological relation: single structure, serial multi-structure, or synchronous multi-structure.

Static/dynamic and temporal/non-temporal are independent axes, yielding four combinations. Never infer one from the other.

### 5.3 Special reduction branches

- Temporary local ontology: only after ordinary anchoring and initial reduction work, when an objective observation/cognition limit prevents convergence. It must bind maximum converged boundary, provisional assumptions, falsifiers, update policy, validity window and invalidation conditions.
- Non-decisional reduction: only when the task needs the identity of A, not exhaustive classification of the complement. It limits only the relevant complement-exhaustiveness force; M1/M2 and core M3 identity/category checks remain binding.
- Paradox/conflict: first rule out incomplete input, incorrect decomposition and irrelevant-structure contamination. Preserve original claims/evidence; reconstruct the contradiction topology and do not arbitrarily repair truth values. Until its dedicated protocol exists, do not send it into generic execution.
- Multi-structure synchronous reduction: only when the initial semantic basis itself contains multiple independently identifiable structures with a necessary relation. Otherwise reduce each structure first and perform optional relation reasoning afterwards.

Branch choice is an auditable proof-governed decision, not a caller-controlled mode flag.

## 6. Structure information taxonomy and selective completion

The source's four meta-classes and 24 fine-grained structure-information types are normative classification vocabulary. They are not 24 mutually exclusive values of one enum. A structure may carry multiple orthogonal classifications, and its classification can change when the task, decomposition or composition changes. Each classification must be scope- and task-bound.

### 6.1 Four meta-classes and 24 types

**Meta-class I — rank dimension**
1. same-rank structure information;
2. independent-rank structure information.

**Meta-class II — logic-level dimension**
3. ontology-level logical-structure information;
4. application-adaptation anchored-level structure information;
5. same-rank abstract-structure information;
6. local-mapping structure information;
7. same-rank local-structure information;
8. non-temporary local-ontology structure information;
9. temporary local-ontology structure information.

**Meta-class III — temporal/dynamic dimension**
10. static-structure information;
11. dynamic-system structure information;
12. non-temporal structure information;
13. temporally bound structure information.

**Meta-class IV — computation-adaptation dimension**
14. standard structure information;
15. embedded-local-limit-scale structure information;
16. stably locked structure information;
17. non-stably locked structure information;
18. paradox-conflict structure information;
19. composite-locked structure information;
20. undecidable/unexpressible structure information;
21. computationally scarce structure information;
22. fully stably locked target-output structure information;
23. cross-modal structure information;
24. multi-agent collaborative structure information.

The type registry must preserve source definitions, semantic boundaries, allowed combinations, branch triggers, applicability and proof requirements. It must not impose false exclusivity between orthogonal axes.

### 6.2 Five structural-information elements

1. complete logical boundary / P(S) identity anchor;
2. internal rules;
3. intrinsic properties;
4. position / role / function / permission context;
5. facts and situational relations.

Only the identity boundary is the universal anchor. Elements 2–5 are selectively completed according to whether their absence prevents the current target from being achieved. Irrelevant categories are excluded; unknown relevant elements remain explicit. The system must not turn the five elements into mandatory non-null database columns for every task.

### 6.3 S_target is the upper-level task contract

`S_target = (S_intent, S_cond, S_path, S_result)`

- `S_intent`: target intention and required result standard; fixes target identity;
- `S_cond`: minimum necessary conditions;
- `S_path`: executable method path connecting conditions to intent;
- `S_result`: in-progress state and final completion fact.

The four elements are non-substitutable. A task is not complete merely because a path was generated or a command executed. Completion requires result/readback evidence to satisfy the target intent and contract. The fully stable-locked target is a stronger state requiring all four elements to meet their stability criteria; it is not a prerequisite for every low-risk exploratory task.

## 7. Relation taxonomy: distinct vocabularies and proof objects

Keep three layers separate:
- basic typed graph relations (composition, subordination, dependency, constraint, mutual exclusion, equivalence, substitution, mapping, cooperation, competition, causality, temporal, spatial);
- thirteen ecological relation forms from the source;
- `R(S_n)`, the minimum complete constraint set maintaining a particular relation in its anchored scope.

`P(S)` establishes one structure's identity. `R` is the relation among independently anchored structures. `R(S_n)` establishes the relation's own conditions. Never merge R(S_n) into any participant's P(S), or define R(S_n) circularly by paraphrasing R.

The thirteen ecological forms:
1. environment derivation;
2. environment evolution;
3. necessary causal-position generation;
4. set;
5. boundary mutual exclusion;
6. binary opposition;
7. correspondence mapping;
8. isomorphism;
9. interaction;
10. symbiosis;
11. family structure;
12. parasitism/control;
13. recursion/self-reference feedback.

The logical absolute domain is a fourteenth reserved independent-rank item, not an ordinary same-rank relation edge, until its separate self-proof and authorization are complete.

Relation proof must bind participant P(S) proofs, relation identity, logic rank, precision, local scope, time/context, R(S_n) elements, double-negation/denial witnesses, non-substitutability, exclusive-boundary and CA-impact checks, evidence and independent checker. Co-occurrence, correlation, adjacency, generic relation labels or LLM assertions are not proof.

Relations are task-selective: an unsupported relation not required by the current task does not block that task. A relation required by the task but not formalized must remain UNKNOWN/INCONCLUSIVE and block only the dependent operation.

Critical distinctions:
- derivation preserves A's P(S); evolution changes/breaks A's P(S);
- causal-position generation is one-way and does not require external environment input; symbiosis is synchronous mutual necessity without causal ordering;
- boundary mutual exclusion is not ordinary functional incompatibility;
- binary opposition additionally requires a closed exhaustive two-member universe;
- isomorphism is not identity;
- generic graph causality/mutual-exclusion/mapping is not automatically the corresponding LCSE ecological relation.

## 8. Unified structural operation lifecycle

The local runtime composes, as separate typed contracts:
- `P(S)` / `P_id`: structure identity and its proof;
- `R(S_n)`: relation identity and proof;
- `P_task`: target intent, required conditions and completion contract;
- `P_exec`: execution environment, authority, resources, side effects and safety constraints;
- operation semantic contract: input/output types, preconditions, postconditions, identity-change policy, side-effect class, reversibility/compensation and termination;
- evidence/proof/checker context;
- SIR as semantic intermediate representation and RuleProtocol as rule/authorization lifecycle governance.

The operation family must cover anchoring/identification, decomposition, composition/merge, relation, constraint merge/convergence, mapping/transformation, inference/evolution, validation/comparison and feedback/revision. The source's Nmind/ThinkGraph/event model supplies the task and execution orchestration layers.

For each operation, validate before and after execution. Identity-preserving operations must prove identity preservation; transformations that change identity must declare the corresponding change policy. A command receipt is not a postcondition proof. If real execution is requested, require independent readback and compare it with S_result.

## 9. Incremental expansion and proof validity

When any local axis or governing parameter changes:
1. create an immutable new scope snapshot and reproducible delta;
2. compare object, semantic, evidence, target, assumptions, precision, rules, operation contracts, resource budget and evaluation time;
3. compute direct and transitive dependency impact;
4. retain old results under their old scope;
5. invalidate affected proofs, or require instance checks for parameterized proofs;
6. recompute only the affected local dependency closure;
7. independently replay new proofs and produce a new canonical presentation.

A new object outside the task's dependency closure does not force global recomputation. A new object included in the task's local domain requires an instance obligation. Evidence revocation/expiry propagates through all derived dependencies. No old proof silently widens to a new scope.

## 10. Four core properties under local application closure

- **Uniqueness**: for a fixed frozen local frame, versions, budget and tie-break policy, one canonical presentation is produced. This does not require one factual answer.
- **Completeness**: every task-required obligation and every permitted terminal state in the declared local formal system has a defined handling path. It does not mean the unknown global universe is exhaustively known.
- **Determinism**: identical frozen frames and deterministic components produce the same canonical presentation. New evidence or a new scope is a new input, not a failure of same-input determinism.
- **Minimality**: state the minimization domain explicitly (P(S), selected structure elements, relation R(S_n), operation path, representation or mechanism set). A minimum is only relative to the declared language, interpretation, scope, cost function and search-completeness certificate. A bounded search result is not global minimality.

## 11. Engineering work-unit ledger and acceptance gates

The authoritative execution ledger is `00_PROJECT_CONTROL/OPEN_DOMAIN_APPLICATION_CLOSURE_WORK_UNITS.md`. Every unit has a stable ID, dependency list, code/doc/test paths, acceptance evidence, status and last verified commit. Status vocabulary:
`DEFINED -> FORMALIZED -> IMPLEMENTED -> TESTED -> INTEGRATED -> ACCEPTED`
with independent `BLOCKED` and `NOT_REQUIRED_FOR_TASK` outcomes. No status may be skipped or inferred from a neighbouring unit.

The minimum application-closure acceptance scenario must prove:
- one task with only a local subset of a larger open universe;
- local P(S) identity and only the relations actually needed;
- a task that succeeds while an unrelated unsupported relation remains outside the dependency closure;
- a task blocked with explicit UNKNOWN when a required relation/evidence item is unsupported;
- CONFLICT, OUT_OF_SCOPE, RESOURCE_LIMIT and UNDECIDABLE presented distinctly;
- scope expansion on each of object, semantic and evidence axes;
- old-scope proof retention and affected-proof invalidation/instance recheck;
- deterministic replay under a frozen frame;
- target contract and final result/readback alignment;
- no global-universe enumeration requirement.

## 12. Explicit non-goals and safety invariants

- No global unknown-universe enumeration or reconstruction.
- No closed-world inference from absence.
- No mandatory completion of every taxonomy item before any task runs.
- No conversion of UNKNOWN/CONFLICT/OUT_OF_SCOPE/RESOURCE_LIMIT into FALSE or success.
- No relation admission from labels, co-occurrence or caller-provided booleans.
- No automatic widening of old proofs or scope.
- No equating P(S), R(S_n), P_task and P_exec.
- No equating SIR with RuleProtocol.
- No equating compile/authorization/command receipt with real-world completion.
- No production-readiness claim from research-kernel tests alone.
