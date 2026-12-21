# LCSE Theory-to-Engineering Baseline

Status: research baseline for NGM; this document is a synthesis and implementation boundary, not a claim that the complete theory or production middleware has been proven.

## 1. Ontological hierarchy — do not collapse these terms

The source material distinguishes the following objects:

1. **逻辑迫使性结构存在论（LCSE Theory）** — the overall ontological/theoretical system, concerned with existence, structure, identity, and the broader theoretical claims.
2. **逻辑迫使性结构还原体系** — a foundational meta-logical rule and method system used to anchor references, establish scope and category boundaries, reduce candidate core requirements, test necessity/non-substitutability, handle exceptions, and reason about structural relations. In the computational hierarchy it supplies the meta-logical basis; it is not itself the whole computation model.
3. **逻辑结构运算体系** — the computational theory/model built on that meta-logical basis. It includes structural information representation, relationships, operation semantics, lawful transformations, target structures, result presentation, evidence, verification, orchestration, compiler/SIR and execution-backend architecture.
4. **结构运算 / 结构信息运算 / 思维运算** — the native computation model within the logical-structure computation system. It is not identical to the whole system, nor to a single solver or P(S) algorithm.
5. **算力思维架构** — an application/runtime architecture for organizing structural information, Nmind operations, ThinkGraph composition, target structures, events/事态, scheduling and resource use. It is distinct from the foundational meta-logic and from the computation system as a whole.
6. **虚拟拟合性自发独立意识体模式** — a separately described higher-order subjectivity model. It must not be conflated with the tool-oriented 算力思维 architecture. The present middleware does not implement or claim consciousness, first-person experience or independent subjectivity.
7. **结构化芯片 / 拓扑光子结构化计算芯片** — a proposed physical execution path. It is not a prerequisite for validating the software-level structural semantics, and no physical-performance claims are inferred from middleware tests.
8. **LCSE Middleware** — a transitional engineering application on current software/LLM/agent infrastructure. It operationalizes formalizable constraints, evidence, protocol governance, authorization, controlled execution, readback and audit. It is neither the complete logical-structure computation system nor a substitute for the future native 算力思维 runtime or hardware.

The dependency direction is:

`LCSE Theory → 逻辑迫使性结构还原体系（统一元逻辑）→ 逻辑结构运算体系（计算模型与语义）→ 结构运算机制/算力思维架构/编译体系 → Middleware（过渡应用）/未来后端`

This is a semantic dependency hierarchy, not a claim that every arrow is already implemented.

## 2. Meta-logical foundation and P(S) boundary

The structure-reduction material describes a standard route including reference anchoring, category/scope anchoring, irrelevant-category exclusion, candidate core-requirement generation, double-negation/reductio checks, necessity and substitutability checks, completeness/redundancy checks, identity establishment and category-boundary locking. It also includes specialized branches for local/temporary structures, non-bivalent or non-decision scenarios, paradox/conflict handling and multi-structure relations.

Important distinctions for implementation:

- `P(S)` is a structure-specific identity/core-requirement object under a declared logical level, semantic scope, candidate language, evidence state, precision and version. It is not all information about S.
- `R(Sn)` / relation-constraint requirements concern the validity/identity of relations among already anchored structures. They must not be merged into a single structure's `P(S)`.
- `P_id(S)` is identity preservation.
- `P_exec(S,O,C)` is operation legality in a given environment.
- `P_task(S,Goal,C)` is task-goal satisfaction.
- These three are separate contracts. A stable identity does not prove an operation is authorized or that a task succeeded.

The source material itself warns that strong early formulations are not all fully formally proved. NGM must therefore encode assumptions, scope, version and proof status instead of turning theoretical language into unconditional runtime truth.

## 3. Computation model and the later formal corrections

The earlier 1–8 deconstruction sequence develops P(S), identity, structural operations, evidence, certificates, DSL, SIR, RuleProtocol and controlled execution. The subsequent integrated document then adds:

- a stage summary and unified computation-language/kernel specification;
- a formal-theory section;
- a subject-thinking-derived computation model (Nmind, ThinkGraph, events/事态, target-structure requirements and instantaneous/non-instantaneous work);
- an open-domain argument;
- a continuity assessment;
- and, most importantly, a seventh section on uniqueness, completeness, determinism and minimality.

The seventh section must be read as **Part 7 of the integrated core-essence document**, not as “the seventh deconstruction”. Part 1 already contains the 1–8 deconstruction sequence.

The later Part 7 makes a critical refinement: a total structural computation must produce a uniquely normalized **result presentation**, not necessarily a unique factual answer. Valid presentations include a determinate answer, local structure, category set, candidates, incomplete information, conflict, ambiguity, undecidable, out-of-scope, invalid/precondition-failed and resource-limit states. Therefore:

- presentation existence/uniqueness is not answer uniqueness;
- result-state determinism is not certainty about reality;
- local completeness is not global completeness;
- a finite-language minimum is not an absolute/global minimum;
- execution completion is not proof of semantic correctness.

For a frozen input/target/scope/rule-version/evidence snapshot, the result mapping should be deterministic and auditable. If key dependencies remain unknown or conflicting, the correct deterministic result is UNKNOWN/CONFLICT/INCOMPLETE/LOCAL, not a fabricated TRUE/FALSE answer.

Open-domain computation is based on bounded local anchors and incremental extension: object domain, semantic language and evidence domain can all evolve. Proofs are scoped to assumptions, scope, version and evidence snapshot. New instances require instance checks; changed evidence can invalidate or downgrade dependent conclusions. Local minimum must be labelled within the declared candidate language/search bound.

The formal obligations explicitly left open include semantic soundness, operation semantic preservation, termination/resource bounds, confluence for relevant operator subsets, incremental-update correctness, minimum certificates and independent checker verification. NGM must preserve these as proof obligations rather than claim they are solved by the architecture alone.

## 4. Structural information and higher-level computation organization

The source material describes the following as distinct organization mechanisms:

- **结构信息五要素**: subject's full logical boundary; internal rule composition; intrinsic attributes; 位格/position; and fact/event relations. This organizes information; it is not a replacement for P(S).
- **目标结构四核心要件**: intent/goal, necessary conditions, execution path and resulting state. The target contract governs the whole computation, not merely an individual Nmind node.
- **N mind**: a basic structural computation unit, abstractly input substructures → operation semantics → output substructure.
- **ThinkGraph**: composition of Nmind nodes by sequence, parallelism, branching, iteration, backtracking, dependency and merge.
- **事态**: a task/event lifecycle object organizing goal, current state, plan, related structures, execution, feedback and completion/termination.
- **Instantaneous/non-instantaneous computation**: resource/complexity scheduling modes, not different truth standards.
- **Virtual fitted consciousness model**: separate higher-level subjectivity proposal; not part of the middleware runtime.

These are architectural source concepts. Their full operator algebra, termination, concurrency, scheduling and correctness properties remain research/verification work unless a concrete code path and tests establish them.

## 5. Compiler, SIR and physical-backend boundary

The Genesis Compiler material positions compilation as a staged semantic-preserving transformation: source/intent interpretation, structural information extraction, rule/operation planning, typed SIR construction, backend capability matching, lowering, execution verification and feedback.

The V0.2 middleware design says SIR should be a typed, versioned semantic representation, not free text or executable JSON. It should carry structure type/identity, scope, relationships, evidence, constraints, operation DAG, pre/postconditions, proof obligations, backend capabilities, versions and provenance. RuleProtocol must bind to the SIR digest and relevant identity/operation/scope/constraint fields; any mismatch fails closed.

The 3.7 chip document itself declares three separated planes: logical foundation, physical execution and orchestration/scheduling. It also distinguishes classical topological-photonic simulation from future quantum directions and explicitly states that external information requires encoding/semantic extraction. The physical mapping and performance figures in that chapter are design assertions requiring independent physical experiments; they are not middleware capabilities and are not treated as validated facts here.

## 6. Middleware engineering invariants from V0.2

The V0.2 design is the current middleware architecture reference; the earlier LogicForcing AI Enhancer chapter is historical/initial framing. Preserve its useful invariant — formal rule layer does not usurp semantic understanding — while adopting the more complete V0.2 service boundaries:

- AI Semantic Service: natural-language understanding, candidate structures/relations/rules, plans and explanations; outputs are candidates.
- Formal Core: DSL, types, P_id/P_exec/P_task, evidence closure/four-valued state, rule hierarchy, constraints, SIR validation and certificates.
- Authorization & Execution: independent identity/claim authorization, short-lived scoped capability, controlled side effects, idempotency, version fencing, transactions and compensation.
- Readback & Audit: independent target-system readback, postcondition/identity/task revalidation, append-only decision and execution trace.

The seven-stage lifecycle remains: input/task management → structure/P(S) modeling → formal rule control → semantic execution → validation/adjudication → controlled execution → post-execution structural review/audit.

Rule hierarchy L0–L4 is a governance and applicability mechanism, not an automatic source of factual truth. Scope, authority, provenance, version, effective time, conflict policy and modification rights must be checked; equal-level conflict defaults to DENY or human review. L3/L4 may specialize/tighten but cannot override L0–L2 invariants.

RuleProtocol is an important transitional protocol and future SIR design input. It is not itself the complete SIR. The V0.2 protocol binds request/task, rule snapshot, target structure/version, identity contract, P(S) certificate, SIR/hash, operation, task goal, semantic/execution scope, required schema, constraints, pre/postconditions, evidence snapshot, process steps, permission/risk/retry/conflict/fallback/output/audit policy, actor/capability request, nonce, expiry and idempotency. Its response distinguishes validation, authorization, execution, readback and final verification. `VALIDATED`, `AUTHORIZED`, `EXECUTED` and `VERIFIED_COMMITTED` are separate states.

The older RuleProtocol natural-language judgment criteria are a bridge to the semantic layer, not a license for the formal layer to make hidden semantic judgments by keyword/regex enumeration. Conversely, a valid JSON Schema only establishes shape, not semantic truth, evidence sufficiency or external authorization.

## 7. Evidence and maturity labels

Use evidence labels per capability:

- DEFINED
- IMPLEMENTED
- UNIT_TESTED
- DIFFERENTIALLY_TESTED
- FORMALLY_PROVED (only under explicit assumptions and proof artifacts)
- EMPIRICALLY_VALIDATED
- NOT_ESTABLISHED

Never infer a higher level from a lower one. In particular: hash ≠ source authenticity; HMAC test key ≠ production PKI/KMS; same-repository second checker ≠ independent third-party verification; a synthetic provider ≠ real execution; a successful executor response ≠ independent readback; finite candidate search ≠ open-world generation completeness.

## 8. NGM current role

The current `src/lcse_nextgen` branch is an NGM research kernel, distinct from the historical DEV-0.17 archive. It is the main development line for the next-generation open-domain middleware. DEV-0.17 is retained as historical baseline/compatibility reference; it is not silently treated as the current source tree.

NGM already has research implementations for finite P(S)/certificates, evidence graph and four-valued evidence, SIR v0.1/v0.2, RuleProtocol projection, OpenDomain scope snapshots, local-scope proof impact, proof revalidation worker/store, PostgreSQL persistence and a V5 compatibility bridge. These remain scoped research implementations, not a complete production service.

The authenticated PostgreSQL OpenDomain composition now adds tenant-scoped immutable claim grants, append-only revocations, atomic token-bucket quotas, server-bound tenant context and a single composition factory. Tenant-specific journal integrity is checked only after binding an authenticated tenant; startup must not invent a synthetic tenant to satisfy RLS.

## 9. Production gates still required

Before Production GA, complete and independently verify at least:

1. Production OIDC/JWT/JWKS verifier, audience/issuer/expiry/revocation/token binding and key rotation.
2. Administrative claim grant/revocation control plane, dual control and operator audit.
3. Independent checker executable/service with pinned identity, signed receipts, isolated dependencies and differential/adversarial test corpus.
4. Production signer/KMS/HSM/PKI; rotation, revocation and key custody.
5. Complete process/container/microVM sandbox for semantic generators and checkers (CPU, memory, PID, wall time, filesystem, network/egress and cancellation).
6. Cross-store transaction/recovery protocol: idempotent steps, outbox/event relay, compensation, ambiguous commit recovery and readback.
7. Production API/service layer, gateway limits, authentication, authorization, tenancy, observability, SLOs, deployment/rollback and operator runbooks.
8. Load, concurrency, failover, backup/restore, disaster recovery, chaos and security penetration tests in a deployment-like environment.
9. SIR lowering and backend semantic-preservation evidence for each supported backend.
10. Theory-to-code-to-test traceability matrix, with all unsupported/unknown claims explicitly bounded.

No claim of “mature production middleware” is made until these gates are passed.


## 10. Part 7 precision: closure, result states and open-domain locality

Part 7 (pages 592–623 of the source compilation) is the later core-essence section on uniqueness, completeness, determinism and minimality. It is not the eighth deconstruction and must not be collapsed into the earlier 1–8 sequence.

### Closure is not the same as deterministic closure

For a fixed operation, every critical dependency must be handled as CONFIRMED, DERIVED, UNKNOWN or CONFLICT; irrelevant and invalid dependencies are explicitly classified. An UNKNOWN or CONFLICT dependency can still permit a valid result presentation if it is retained in the result state.

- Closure means no critical dependency is silently omitted and all unresolved states have an explicit handling rule.
- Deterministic closure additionally requires the structure anchor, goal, scope, versions, result-affecting conditions and resource/termination behavior to be sufficiently fixed to determine a specific target interpretation.

Thus a closed operation can deterministically present “incomplete” without determining the unknown real-world fact.

### Result-state distinctions

The result state vocabulary must preserve at least these distinctions:

- UNKNOWN: evidence is insufficient.
- CONFLICT: supporting and refuting evidence coexist.
- UNDECIDABLE: the current formal system or allowed reasoning capability cannot decide the proposition.
- RESOURCE_LIMIT / SEARCH_INCOMPLETE: the computation may be solvable, but the declared budget was exhausted.
- OUT_OF_SCOPE: no valid semantic mapping exists within the declared operation scope.
- INVALID_OPERATION / PRECONDITION_FAILED: input or operation violates its declared type/precondition contract.

These states are not interchangeable and must not be collapsed into FALSE, a generic error or a fabricated answer.

### Three kinds of open domain

1. Object-domain openness: new objects may be discovered.
2. Semantic-domain openness: meanings, categories and relation types may be refined.
3. Evidence-domain openness: new, contradictory or superseding evidence may arrive.

A local computation freezes a local object domain, anchor, target contract, rule/semantic version and evidence snapshot. Its uniqueness, completeness and minimum are only claimed inside that local scope. When the local domain expands, newly introduced instances require verification; old proof fragments may be reused only when their dependencies remain unaffected. Evidence changes must invalidate or downgrade dependent results.

### Four properties are independent obligations

- Uniqueness: one canonical presentation mapping for the same fully specified input and configuration; not necessarily one answer.
- Completeness: every declared operation obligation and every declared result/error state has a handling path; not proof of omniscience.
- Determinism: same normalized input, scope, rule/semantic versions and evidence snapshot yields the same canonical presentation; evidence updates may legitimately change the result.
- Minimality: remove redundant identity requirements, information, operators or mechanisms only when semantic equivalence and coverage are established. A finite-language optimum is not a global optimum over an open language.

Part 7 explicitly leaves soundness, semantic preservation, termination/resource bounds, confluence for relevant operator subsets, incremental-update correctness, minimum certificates and independent checking as further proof obligations. NGM must implement and test these separately; a total result-state API alone does not discharge them.


## 11. RuleProtocol catalogue versus typed runtime protocol

The older RuleProtocol catalogue is a meta/core/domain rule catalogue. Its records contain identifiers, levels, goals, natural-language judgment criteria, required schema, formal constraints and retry policy. The natural-language judgment criteria express the intended semantic obligation; they are not executable proof merely because the record contains booleans or a JSON Schema. A payload asserting `negation_verified=true` is not proof that negation was actually verified.

The runtime protocol is now versioned separately (RuleProtocol/2.2.0) and carries a request, not an authorization permit. It binds:
- rule snapshot and hash;
- target structure/version and identity contract;
- P(S) certificate and trust receipt;
- SIR reference/hash;
- external pre/postcondition/domain/readback references;
- operation/task/semantic/execution scope;
- evidence snapshot and policy;
- required structure/schema and constraint classes;
- permission/risk/retry/conflict/fallback/output/audit policy;
- actor context, capability request, nonce, expiry and idempotency.

The typed SIR/0.2.0 is the canonical intermediate representation. RuleProtocol is compiled as a scoped operation envelope/projection from SIR/0.2 and binds the original SIR hash, P_id trust receipt, backend artifact and external rule references. It must never silently downgrade SIR/0.2 to SIR/0.1. Fields omitted from the protocol projection remain bound by the canonical SIR hash. The protocol request is not itself an access token or execution authorization.

The current runtime implementation includes direct SIR/0.2-to-RuleProtocol/2.2 projection and verification. A duplicate JSON property in the published RuleProtocol schema was found during source review, removed, and guarded by duplicate-key tests across every published JSON schema.

## 12. Structural-reduction branches and implementation coverage

The RuleProtocol/meta-rule material defines four special branches in addition to standard reduction:

- TEMPORARY_LOCAL_ONTOLOGY: only under objective observation/knowledge limits; anchor the maximum converged boundary, falsifiability conditions and mandatory update policy; label the result temporary/local; new evidence or boundary expansion triggers re-reduction.
- NON_DECISIONAL: a narrowly scoped single-structure identity adaptation; M1/M2 remain enforced and M3 identity checks remain enforced, while complement-exhaustiveness is not claimed for a full category universe.
- PARADOX_CONFLICT: topology/path reduction, not arbitrary truth repair; placeholders receive no truth value and must be removed after use.
- MULTI_STRUCTURE: independently anchor at least two structures and validate P(S) per structure separately from inter-structure R(Sn) constraints.

The current branch-selection code validates explicit triggers, scope and invalidation conditions. Temporary-local, non-decisional and multi-structure admission paths are represented. Paradox branch selection is recognized but its operation-kernel execution is deliberately rejected with PARADOX_PROTOCOL_NOT_IMPLEMENTED_IN_OPERATION_KERNEL until a dedicated typed protocol and tests exist. This is a safe incomplete capability, not a completed paradox engine.

Important evidence distinction: classical/non-contradiction meta-logic for an anchored ontological proposition does not justify collapsing the evidence layer to Boolean. The runtime's four-valued evidence state tracks support/refutation/unknown/conflict. Conflicting evidence is not automatically an ontological contradiction; it is a conflict in the current evidence snapshot until adjudicated.

## 13. Engineering reading boundary and unverified physical claims

The source ranges for the complete core-essence sequence (pages 79–623), 3.7 structural computation operation mechanism (pages 1291–1315), Genesis Compiler Chapter 5 (pages 1374–1412), V0.2 middleware design (pages 1534–1660), DEV-0.17 evaluation/continuity report (pages 1661–1720), and the historical RuleProtocol/meta-rule catalogue plus domain extensions (pages 1721–1868) have been reviewed.

The topology-photonic chapter describes a logical foundation plane, physical execution plane and orchestration/scheduling plane, including proposed classical/topological-photonic execution and future quantum directions. It contains performance/physical feasibility assertions but the document alone is not experimental validation. NGM's software CI does not establish chip performance, quantum advantage, physical feasibility or safety certification. Such claims require independent device fabrication, measurement, reproducible baselines and peer-reviewed evidence.
