# ODC-05 Engineering Guardrails and Finite Execution Plan

- Status: **NORMATIVE PROJECT CONTROL — supersedes conflicting process guidance**
- Version: 1.0.0
- Recovery baseline: `research/r01-current-recovery-2026-12-29` at the time of authoring
- Scope: ODC-05 only; thirteen same-rank ecological relation semantics and the reserved independent-rank logical-absolute-domain boundary.
- Purpose: prevent global-exhaustiveness drift, fragmented R01 iteration, duplicate engines and premature SCO work.

## 0. STOP RULE — READ BEFORE EVERY ODC-05 SESSION

**ODC-05 is a finite application-enabling formalization project, not a project to exhaustively classify every possible relation in the world.**

The required scope is exactly:
1. the thirteen foundational same-rank ecological relation forms already enumerated in the source taxonomy;
2. finite, explicit, executable semantic contracts and proof boundaries sufficient for open-domain application closure;
3. on-demand relation identification and evaluation inside the scope of a particular structural operation;
4. one cross-relation consistency acceptance after the individual relation contracts have been frozen.

It is expressly NOT required to:
- enumerate all possible real-world relations or all relation combinations;
- prove every conceivable participant pair has exactly one relation;
- run all thirteen relation checkers for every structural operation;
- force a relation judgment where the operation does not depend on one;
- prove a globally closed universe, globally complete ontology, or all possible future evidence;
- create thirteen middleware engines, thirteen proof systems, thirteen stores, thirteen replay workers, or thirteen admission paths;
- reopen an accepted relation merely to repeat its implementation or acceptance tests.

If a proposed task does not close a named, finite acceptance obligation in this document, it is not an ODC-05 task and must not be started without an explicit scope change.

## 1. Theory-aligned architecture

The dependency chain is:

`LCSE ontology / formal theory`
→ `logical-compulsion structural reduction` (shared meta-logical foundation)
→ `P(S), P_id, R, R(S_n), scope and category boundaries`
→ `one shared relation-semantic kernel + versioned relation-contract registry`
→ `on-demand relation judgments`
→ `NMind / ThinkGraph / Event / multi-dimensional information integration`
→ `SIR / RuleProtocol / governed execution`.

The thirteen relation forms are **thirteen base relation semantics within the same unified meta-logic**, not thirteen independent middleware products. Each relation may have a small relation-specific semantic contract and evaluator/checker plug-in, but it must use the same shared types, proof graph, scope model, evidence model, status model, persistence, independent checker and admission boundary.

### 1.1 Shared kernel — one implementation

Reuse and extend the existing project infrastructure:
- participant structure identity: existing P(S) and P_id projector/checker and signed identity receipts;
- relation object: canonical relation kind/version, participant roles, scope, parameter/time frame, evidence and status;
- relation constraints: R(S_n), separate from all participant P(S);
- proof: existing ProofCertificateV2, typed proof references, source-attestation closure and isolated V6 worker;
- persistence: existing PostgreSQL artifact store and digest readback;
- orchestration: existing coordinator, admission and SIR/RuleProtocol handoff;
- invalidation: existing evidence/rule/scope snapshot and dependency-digest mechanisms.

No new generic relation proof engine, relation-specific persistence engine, replay worker, or admission engine is permitted. A relation-specific checker may implement only its own semantic predicate and typed obligations while delegating common proof, trust, replay and storage behavior to the shared infrastructure.

### 1.2 Do not confuse relation vocabularies

Keep separate:
- generic graph `RelationKind` (composition, dependency, causality, temporal, spatial, etc.);
- thirteen LCSE same-rank ecological relation semantics;
- relation-specific `R(S_n)` constraints.

A generic graph edge or label is not proof of an ecological relation. Mapping between the vocabularies requires an explicit typed, scope-bound semantic mapping. Do not merge their enums or infer one from the other.

## 2. The thirteen plus one boundary

The thirteen same-rank ecological relation forms are fixed by the source taxonomy:

| Global ID | Canonical relation | ODC-05 work unit | Current project baseline |
|---:|---|---|---|
| 1 | LOGICAL_ENVIRONMENT_DERIVATION | R01 | PARTIAL; not publicly formalized |
| 2 | LOGICAL_ENVIRONMENT_EVOLUTION | R02 | Not accepted |
| 3 | LOGICAL_NECESSARY_CAUSAL_POSITION_GENERATION | R03 | Not accepted |
| 4 | LOGICAL_SET_RELATION | R04 | Not accepted |
| 5 | LOGICAL_BOUNDARY_MUTUAL_EXCLUSION | Existing bounded formalization | Reuse; do not rebuild |
| 6 | LOGICAL_BINARY_OPPOSITION | Existing bounded formalization | Reuse; do not rebuild |
| 7 | LOGICAL_CORRESPONDING_MAPPING | R05 | Not accepted |
| 8 | LOGICAL_ISOMORPHISM | R06 | Not accepted |
| 9 | LOGICAL_INTERACTION | R07 | Not accepted |
| 10 | LOGICAL_SYMBIOSIS | R08 | Not accepted |
| 11 | LOGICAL_FAMILY_STRUCTURE | R09 | Not accepted |
| 12 | LOGICAL_PARASITIC_CONSTRAINT | R10 | Not accepted |
| 13 | LOGICAL_RECURSION_SELF_REFERENCE_FEEDBACK | R11 | Not accepted |

R01–R11 are work-unit labels for the eleven not-yet-formalized relations. They are not global taxonomy IDs. Global #5 and #6 are already bounded-formalized and are not to be reimplemented as R05/R06.

### 2.1 Independent-rank logical absolute domain (#14)

`LOGICAL_ABSOLUTE_DOMAIN` is not a fourteenth same-rank ecological relation and is not an ordinary relation edge. It is an independent-rank logical placeholder/boundary in the source theory. The source tool text says it remains a placeholder until its own structural self-proof is complete and excludes it from same-rank ecological relation computation.

For future application use, an application may define a highest-authority/absolute-domain rule (for example, a non-overridable instruction or authority boundary), but this must be an explicit application-level policy with its own identity, scope, issuer, verification, precedence, revocation and conflict semantics. Do not infer that every occurrence of #14 grants runtime superuser authority. Do not hard-code a universal authority role from the theoretical placeholder. Until its independent self-proof and a separate application policy are approved, it remains RESERVED / NON-OPERATIONAL.

## 3. Relation judgments are scoped, plural and dynamic

A relation judgment is not a permanent, context-free, single-valued label.

For a participant set X and anchor Γ, the result is a set of independently evaluated relation judgments:
`J(X, Γ, t, evidenceVersion, ruleVersion) = {R_k | R_k is relevant and evaluated}`.

The anchor must bind, as applicable:
- logic layer and rank;
- semantic/ontology boundary and precision;
- temporal frame and ordering;
- object, participant and application domains;
- evidence snapshot and provenance/revocation state;
- rule/contract/checker versions;
- parameter assignment and allowed parameter range;
- resource/decision budget.

The same participant structures may simultaneously satisfy more than one relation under the same or different explicitly anchored dimensions. A candidate relation may be PROVEN, REFUTED, INCONCLUSIVE/UNKNOWN, or CONFLICT. These states must never be silently coerced. A relation may emerge, change, cease, become inapplicable, or be invalidated as the structural operation evolves. Any change to participant identity, scope, parameter, time, evidence, rule version or dependency must trigger impact analysis and only the necessary dependent revalidation.

**No forced uniqueness:** do not require exactly one relation kind for a pair of structures.

**No forced exhaustive scan:** relation evaluation is invoked only when the current operation's declared semantics, target structure, dependencies or proof obligations require it. A ThinkGraph/NMind multi-dimensional integration stage may request one or more relation evaluators when the information dimensions actually depend on those relations. An operation with no relation dependency performs no relation scan.

**No universal closed-world assumption:** absence of a relation proof means UNKNOWN/INCONCLUSIVE, not false. Finite closure is only within the declared task-local object/evidence/semantic scope.

## 4. Formalization contract required for EACH relation

Each relation receives one versioned semantic contract and one conformance suite. The contract must include all items below, with relation-specific content rather than boilerplate assertions.

### A. Identity and discriminating conditions
1. Canonical global relation ID, name, version, arity, participant roles and directionality/symmetry.
2. Positive defining condition: what the relation is.
3. Nearest-neighbor distinctions: the closest confusable relations and the exact logical discriminator for each.
4. Exclusions and counterexamples: what must not be classified as this relation.
5. Coexistence rules: which other relations may simultaneously hold and which are mutually exclusive only under a stated anchor.

### B. Independent participant identity
6. Establish each participant's P(S) and P_id independently before relation evaluation.
7. Bind participant identity receipts/projections and exact role/subject references.
8. Never derive participant identity from the relation definition, relation label or R(S_n).
9. Detect participant identity overlap, substitution, aliasing and category-boundary failure where relevant.

### C. Scope and rank anchor
10. Freeze logic layer, rank, semantic basis, ontology/category boundary, precision, limiting standard, temporal frame, object/participant domain, application range, evidence domain and parameter range.
11. Bind versions and content digests for scope, evidence, rules, contract, checker and resource limits.
12. State whether the relation is directional, synchronous, temporal, reversible, transitive, recursive or otherwise constrained; do not infer such properties from labels.

### D. R(S_n) reduction and necessity
13. Derive R(S_n) from the participants' independently established exclusive P(S) boundaries and the inter-structure logical boundary.
14. Keep R, R(S_n), and every participant P(S) as distinct typed objects.
15. Do not obtain R(S_n) by splitting the natural-language relation definition.
16. For every retained necessary element, identify its exact boundary source, semantic role, proof subject and dependency.
17. Establish relation-level double-negation/collapse and, where required by the theory's A10-3 logic, element-level denial: denying that exact element under the same frozen anchor collapses the relation and produces the relevant participant CA/category-boundary impact.
18. Prove non-substitutability and minimality within the declared finite candidate language and resource budget. Causal linkage or mutual dependence alone is not redundancy; redundancy requires complete coverage/equivalence of the same exclusive boundary.

### E. Proof and independent verification
19. Use existing ProofCertificateV2, typed proof references, existing V6 isolated worker and independent checker. Do not invent a parallel proof engine.
20. Bind each proof to exact relation, element/role/subject, participants, scope, evidence, rules, parameters and target contract.
21. Verify proof provenance, source-attestation closure, exact input-node references, output digests and checker version.
22. Distinguish local semantic-unit proof from relation-root proof and from application admission. A local PROVEN result is not public relation formalization.

### F. Positive, negative and invalidation boundaries
23. At least one positive case, one decisive negative counterexample, nearest-neighbor confusion cases, and multi-relation coexistence case where relevant.
24. UNKNOWN/missing evidence, CONFLICT, OUT_OF_SCOPE, stale/revoked evidence, changed participant identity, changed scope/parameter/time/rule version, dependency invalidation and resource exhaustion.
25. Relation emergence, transition, disappearance, alienation/assimilation, category change and boundary-break conditions as applicable to the specific relation.
26. State exact conditions under which the relation is preserved, transformed, invalidated, or must be re-evaluated. Do not add an alienation scenario if the relation's theory semantics do not entail one; instead record NOT_APPLICABLE with justification.

### G. Bounded completion
27. Declare the finite candidate language, finite proof obligations, maximum proof graph size/depth/fan-in, checker time/resource budget and exact completion predicate.
28. Explicitly state what is outside scope. Open-world unknowns remain unknown; they do not block completion when all task-local obligations are discharged.
29. Once the acceptance predicate is met, freeze the contract, checker version, fixtures, proof schema and digests. Further change requires a named defect or versioned change request, not exploratory re-opening.

## 5. Shared relation status model and admission rule

Canonical status vocabulary:
- `PROVEN`: every required positive and exclusion proof is independently replayed under the exact frozen anchor.
- `REFUTED`: a checked counterexample disproves a necessary condition within the same closed local scope.
- `UNKNOWN/INCONCLUSIVE`: insufficient evidence, unsupported scope, incomplete proof, unavailable checker or exhausted budget.
- `CONFLICT`: independently authenticated incompatible evidence under the same policy.
- `OUT_OF_SCOPE`: the relation is not applicable to the current operation's declared scope (not a negative truth claim).

Only PROVEN may satisfy an operation's required relation predicate. OUT_OF_SCOPE is valid only when the operation does not require that relation. UNKNOWN, CONFLICT, INCONCLUSIVE and REFUTED remain fail-closed where the relation is required.

The public availability of a relation may become FORMALIZED only after its finite acceptance gate passes. This does not claim global knowledge of all possible instances.

## 6. Per-relation acceptance and immediate freeze

Each relation is processed sequentially, one work unit at a time:
1. Read the source theory passages and current canonical taxonomy/contract; write a one-page semantic delta and nearest-neighbor distinction table.
2. Audit existing code, tests, migrations and reusable infrastructure before changing anything.
3. Freeze the relation contract, exact proof obligations, positive/negative fixtures and completion predicate **before implementation**.
4. Implement only the missing relation-specific semantic logic and typed bindings in the shared kernel. Reuse all common infrastructure.
5. Add the relation's bounded conformance and adversarial tests.
6. Run focused tests, then relevant full Python matrix, PostgreSQL integration and CI.
7. Verify exact artifact digest, V6 independent replay, persistence/readback and admission/handoff only where the ODC acceptance contract requires it.
8. Record accepted artifacts, code/test paths, commit, CI run and limitations in the registry/status/ledger.
9. **Immediately freeze the relation.** Mark its contract/version/checker/fixtures ACCEPTED and prohibit reopening unless a concrete regression, security defect, invalidation defect or versioned semantic change is demonstrated.

Do not repeat accepted work. The thirteen-relation aggregate gate checks only:
- registry has exactly thirteen canonical same-rank relation IDs;
- #5/#6 map to existing accepted bounded implementations;
- R01–R11 map to their accepted relation contracts;
- all contracts use the shared kernel/proof/status/scope interfaces;
- no duplicate engine/store/worker/admission path exists;
- coexistence, conflict, temporal change and invalidation are composable;
- independent-rank #14 is excluded from same-rank operations;
- the aggregate integration/CI passes.

The aggregate gate does **not** re-run the full implementation process for every relation or reopen its semantic contract.

## 7. Root-cause correction: how R01 lost two days

The previous R01 process exhibited these engineering failures:

1. **Acceptance contract frozen too late.** The twelve-obligation root, element-denial requirements, exact role/subject binding and real V6 acceptance predicate were clarified through successive implementation iterations rather than frozen before work.
2. **Local proof progress mistaken for system progress.** Private semantic tests, source-task V6 PASS, artifact hydration and bounded root assemblers were repeatedly advanced, while the actual complete relation-root positive V6 replay and end-to-end application closure remained absent.
3. **Test-fixture path diverged from production path.** New typed builders were validated in isolated fixtures while the real signed-participant integration still exercised legacy schema/4/two-obligation behavior.
4. **Proof-obligation expansion was not bounded early.** Relation-level denial, each R(S_n)-element denial, source attestation roles and multiple layers of digest/snapshot binding were added incrementally, without a single frozen completion matrix.
5. **Micro-iteration replaced milestone closure.** Numerous small commits adjusted role bindings, receipts, scope/evidence/rule snapshots and fixtures without first demonstrating the full target path.
6. **No hard stop criterion.** Passing subtests were allowed to generate further local refinements rather than forcing the question: does this change advance the single missing end-to-end acceptance predicate?

These are process and integration-control failures, not evidence that the theory requires endless proof expansion. The correction is one frozen contract, one canonical fixture, one shared path, finite proof obligations and milestone-based commits.

## 8. R01 recovery plan — finish, do not restart

R01 remains PARTIAL and public availability remains `DECLARED_NOT_FORMALIZED`. Reuse all already accepted subunits and existing infrastructure. Do not repeat source-task denial replay, schema/7 role-subject validation, schema/5 storage hydration, ProofCertificateV2/V6 worker implementation, RuleStore or PostgreSQL primitives.

The one remaining objective is to carry the exact complete R01 relation artifact through the real production-shaped path:
1. Freeze the canonical twelve-obligation schema/7 graph, participant roles, exact subjects, R(S_n) elements, per-element denial proof refs, target-denial refs, rule/evidence/scope/parameter snapshots and signed target contract.
2. Build that complete graph using the existing canonical builder from published RuleStore rules and existing typed proof references.
3. Replace the legacy schema/4 positive fixture with this exact artifact in the existing signed-participant integration. Keep schema/4 only as a negative regression.
4. Run the existing isolated V6 worker and require PASS for the exact full relation-root bundle digest (not merely a component/source-task digest).
5. Persist that same artifact in existing PostgreSQL, read back by digest, reconstruct and validate byte/digest equivalence.
6. Pass the existing coordinator, relation proof PROVEN, admission SATISFIED and authorized SIR handoff.
7. Run only the frozen R01 adversarial/invalidation matrix; record each required result.
8. Freeze R01 and move to R02. Do not add new obligations unless a source-theory requirement or concrete counterexample proves a missing obligation.

**Stop condition:** when the exact complete artifact passes V6, durable readback, coordinator/admission/handoff and frozen adversarial matrix, R01 is accepted. No additional exploratory R01 work is authorized.

## 9. ODC-05 project sequence and completion

- Phase 0 — shared-kernel and catalog audit: confirm #5/#6 reuse; confirm one relation registry/kernel/proof path; map all 13 IDs; freeze shared interfaces.
- Phase 1 — R01–R04 sequential formalization and immediate freeze.
- Phase 2 — R07–R11 sequential formalization and immediate freeze (work-unit IDs R05–R11 correspond to global IDs 7–13; keep the mapping table authoritative).
- Phase 3 — cross-relation composition/compatibility and registry consistency gate; no reimplementation.
- Phase 4 — formal ODC-05 closure report and project-status update.
- SCO begins only after ODC-05 is formally closed. ODC-05 completion does not claim all possible relations or global universe closure.

## 10. Required documentation update after each relation

For each R-unit, update:
- its own versioned semantic contract;
- `ODC_05_ENGINEERING_GUARDRAILS_AND_EXECUTION_PLAN_V1.md` status/milestone table;
- `OPEN_DOMAIN_APPLICATION_CLOSURE_WORK_UNITS.md` work-unit acceptance ledger;
- `PROJECT_STATUS.md` current authoritative checkpoint;
- the relation registry/crosswalk and traceability matrix where needed.

Every update must state: relation/global ID, ODC work-unit ID, contract version, code owner, tests, accepted proof artifact/digest, V6 result, persistence/admission result, CI run, exact scope, exclusions, status and next single milestone. Historical checkpoints remain historical; do not leave a stale checkpoint presented as current.

## 11. Session handoff checklist

At the start of every ODC-05 continuation:
1. Read this guardrail document first.
2. Verify GitHub API current pushed_at, active branch HEAD and CI; never trust stale status prose.
3. Identify the first unaccepted finite gate from the ledger.
4. Confirm no already accepted work is being repeated.
5. Name the exact acceptance predicate and exact files/tests to change.
6. If the task does not advance that predicate, do not code.
7. After completion, update this document and the ledger in the same documentation synchronization change.
8. Keep the next session's handoff to one concrete next action, not a fresh broad plan.

## 12. Non-negotiable prohibitions

- No global relation enumeration or universal ontology closure.
- No thirteen-way relation scan on every operation.
- No requirement that a structure pair has exactly one relation.
- No relation-specific duplicate middleware/proof/store/worker/admission engines.
- No deriving P(S) from R or R(S_n).
- No deriving R(S_n) from relation prose.
- No treating generic graph labels as ecological proof.
- No treating private PROVEN, component tests, source-task PASS or green CI as full relation acceptance.
- No reopening accepted relations absent a concrete defect or versioned semantic change.
- No starting SCO before formal ODC-05 closure.


## 2026-12-29 live-code reconciliation — R01 root-builder boundary

The current branch contains additional code beyond the earlier R01 ledger checkpoint:

- `build_ecological_relation_root_certificate_from_published_rules_v3` assembles all twelve canonical R01 obligation node kinds from published, frame-generic finite-rule/3 expressions in the existing RuleStore/V6 rule path.
- The corresponding test is in `tests/nextgen/test_ecological_local_proof_attestation.py`; finite-rule/3 is supported by the existing V6 compositional checker and PostgreSQL rule-expression hydration.
- This is **structural root assembly only**, not a complete R01 proof. The earlier fixture reused one source proof across multiple unrelated obligations and did not create a final schema/7 artifact or witness-bearing obligation nodes. It did not run the resulting twelve-obligation root through the real V6 bundle, PostgreSQL artifact readback, coordinator, admission or SIR handoff.
- The root builder now delegates role/subject checking to the existing canonical `validate_r01_role_subject_bindings` validator; it does not introduce a second validator. It also binds the supplied V2 R(S_n) element contracts and environment-derivation artifact to the exact frame digests. The conformance fixture uses distinct typed proof refs and rejects a target-denial proof relabelled as source-core preservation.

Therefore R01.3.3b.2 is **PARTIAL**: published-rule twelve-kind graph assembly and typed role/subject coverage exist; the existing schema/7 artifact constructor is now exercised against the published-rule root; however actual source attestation closure and independently recomputable obligation witnesses remain OPEN. R01.3.4 and R01.3.5 remain OPEN. Do not mark R01 complete from the root-assembly test or from general CI success.

The next single engineering objective is to carry the exact role-bound root into the canonical schema/7 artifact and existing relation semantic verifier, ensuring every required obligation node carries the typed witness that `_verify_environment_obligation_witness` independently recomputes. Then run that same artifact through the existing V6/PostgreSQL/coordinator/admission/SIR path. Do not create a parallel test harness or worker.
