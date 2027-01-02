

## 28. R01 freeze and R02 activation — 2026-12-30

R01 is now **ACCEPTED / FROZEN**. The finite resource-budget matrix item is covered by the existing shared tests `test_finite_rule_v2_resource_exhaustion_is_unknown_not_false` and `test_finite_rule_v2_field_budget_is_bounded_and_inconclusive`; no duplicate test harness was created. The frozen R01 evidence chain is: 13/13 source proofs V6 PASS/attested → same schema/8 semantic PROVEN → full-root V6 PASS → same-artifact PostgreSQL readback/integrity → default Coordinator/Admission SATISFIED with the complete pinned trust profile → SIR relation-gate digest binding → shared trusted SIR/protocol positive and negative path tests → R01 semantic/source-attestation/revalidation/budget adversarial matrix. Latest CI [52786720855](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52786720855) is 5/5 green. Preserve all exact accepted digests and never repeat R01 acceptance absent a concrete regression or versioned semantic change.

**R02 is the only active relation unit.** Follow the source contract in `ODC_05_ELEVEN_RELATION_FORMAL_SEMANTICS_V0_1.md`: anchored Γ0→Γ1 environment delta; source A's former P(S) reorganizes/collapses/breaks and category/identity changes; successor B_i independently establish P(S)/P_id; no identity inheritance; transition necessity. Distinguish strictly from R01 (source P(S) core remains unchanged) and from same-identity state update (not R02). Freeze its finite R(S_n), exact typed witnesses, A10-3 impact, denial, non-substitution, temporal/scope, evidence and resource bounds before implementation. Modify only canonical relation owners; reuse all shared proof and runtime infrastructure. R03 must not start until R02 is accepted and frozen.


## 27. Live ODC-05 checkpoint override — 2026-12-30 16:00Z

This addendum supersedes stale R01 failure/next-step claims in earlier sections; those entries remain historical.

- Authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence` only.
- Active branch: `research/r01-current-recovery-2026-12-29`; HEAD `697bd240e00446b23874fa8543a0484159088b2b7f6e876b48aab65ba8ed2040`; repository API `pushed_at=2026-12-30T16:00:42Z`.
- Latest CI [52786720855](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52786720855): SUCCESS, 5/5 jobs (Python 3.11/3.12/3.13, PostgreSQL 16, Alpha Compose).
- R01 public availability is `FORMALIZED`; default Coordinator/AdmissionGate returns `SATISFIED` on the same schema/8 artifact. The gate uses the identical complete pinned trust profile as V6; replay plan/tasks/receipts/new proofs are read back and integrity checked. The staged monkeypatch is removed. Exact semantic digest/graph binding passes the SIR builder's relation-gate validator; shared protocol tests cover positive trusted SIR/protocol and fail-closed states.
- R01 parent freeze has one finite remaining item: locate/record the canonical shared V6/finite-rule resource-budget-exhaustion test for the frozen adversarial matrix (or add one shared test only if absent). Do not reopen accepted R01 proof/root/artifact/coordinator gates.
- One-pass M1 audit is recorded in the execution blueprint. Shared identity/proof/V6/PG/coordinator/admission/SIR/invalidation infrastructure is reusable; R02–R11 need only relation-specific typed inputs/predicates/witnesses in canonical owners. No duplicate infrastructure or speculative refactor. Defer schema compatibility until R02 contract review; preserve schema/8.

Fixed order: finish the one R01 matrix check → freeze R01 → R02 → R03 → R04 → R05 → R06 → R07 → R08 → R09 → R10 → R11, each accepted/frozen immediately → one aggregate thirteen-kind consistency gate → ODC-05 release manifest/closure → SCO. #5/#6 reused; #14 excluded. R08 arity ≥2 correction belongs to R08 activation.

Anti-loop: each change closes one named predicate; accepted child gates are immutable; after two focused attempts without progress, inspect earliest failing layer; no parallel relation engines, stores, workers, admission gates or test harnesses.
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

`LOGICAL_ABSOLUTE_DOMAIN` (#14) is not a fourteenth same-rank ecological relation and is not an ordinary relation edge. It denotes the independent-rank constant-structure slot (`K_s`) outside the same-rank sequence. The source theory says it does not participate in same-rank relation computation or ordinary same-rank reduction/element judgment. Before its own structural self-proof is complete, it is only a logical placeholder; after that proof, it may function as a constant external/ultimate adjudication standard.

**Its self-proof is outside ODC-05 and is not a gate to ODC-05 closure.** The source theory explicitly separates the validity of the same-rank ecological-relation law from substantive proof of the independent-rank structure. ODC-05 must only verify that #14 is excluded from same-rank relation operations and is never treated as a peer relation.

A future application may instantiate this independent-rank slot as a highest-authority rule (for example, a non-overridable instruction boundary), but that runtime policy must be separately and explicitly defined with its own identity, issuer, scope, version, verification, precedence, revocation and conflict semantics. The theoretical placeholder itself grants no runtime permission, superuser status or automatic command priority.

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

R01 remains PARTIAL and public availability remains `DECLARED_NOT_FORMALIZED`. Reuse all already accepted subunits and existing infrastructure. Do not repeat source-task denial replay, typed role/subject validation, finite-rule/3 support, RuleStore publication, schema/5 storage hydration, ProofCertificateV2/V6 worker implementation, PostgreSQL primitives or the twelve-kind structural root assembler.

Already implemented and CI-verified:
1. The canonical published-rule/finite-rule/3 root builder assembles the twelve obligation kinds.
2. The builder accepts typed V2 R(S_n) element contracts and the typed environment-derivation binding, checks their exact frame digests, and delegates role/subject checking to the existing `validate_r01_role_subject_bindings` validator (no duplicate validator).
3. The resulting root is passed through the existing schema/7 artifact constructor and structural validator.
4. The conformance test uses distinct role-bound proof refs and rejects target-denial/source-core role substitution.

The remaining R01 objective is **not** to rebuild the root or artifact. It is to turn the structural schema/7 artifact into the semantically witnessed, source-attested production artifact and carry that exact digest through the existing path:
1. Freeze the witness contract from the existing R01 semantic verifier. The current verifier/test contract requires witness-bearing nodes for eight obligation kinds: participant identity independence, R(S_n) derivation, element establishment, element minimality, element non-substitution, source-core preservation, source non-alienation and target independence. The other four obligations are bound through P_id, scope, parameter and target-denial typed records; do not invent witness payloads for them.
2. Add one typed, versioned obligation-witness manifest to the existing relation artifact. Bind its digest and each witness subject to the corresponding ProofCertificateV2 obligation node. Use the existing finite-rule/3 expressions and V6 worker; do not add a witness engine or parallel checker. The semantic verifier must independently recompute every witness from participant P(S)/P_id, typed R(S_n) elements, environment binding, frozen scope, evidence and rule snapshots.
3. Replace synthetic test proof refs with the actual source proof certificates and existing source-attestation closure in the signed-participant integration. The current root-builder fixture is structural only and does not prove source attestation.
4. Replace the legacy schema/4 positive fixture with this exact complete schema/7-or-newer artifact in the existing integration. Keep schema/4 only as a negative regression.
5. Run the existing isolated V6 worker and require PASS for the exact full relation-root bundle digest.
6. Persist that same artifact in existing PostgreSQL, read back by digest, reconstruct and validate byte/digest equivalence.
7. Pass the existing coordinator, relation proof PROVEN, admission SATISFIED and authorized SIR handoff.
8. Run the frozen R01 adversarial/invalidation matrix, then immediately freeze R01 and move to R02. Add no new obligations without a source-theory requirement or concrete counterexample.

**Stop condition:** the exact witnessed, source-attested artifact passes full-root V6, durable readback, coordinator/admission/SIR handoff and the frozen adversarial matrix. No exploratory R01 expansion after that point.

## 9. ODC-05 project sequence and completion

- Phase 0 — shared-kernel and catalog audit: confirm #5/#6 reuse; confirm one relation registry/kernel/proof path; map all 13 IDs; freeze shared interfaces.
- Phase 1 — R01–R04 sequential formalization and immediate freeze.
- Phase 2 — R05–R11 sequential formalization and immediate freeze (work-unit IDs R05–R11 correspond to global IDs 7–13; keep the mapping table authoritative).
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

- `build_ecological_relation_root_certificate_from_published_rules_v3` assembles all twelve canonical R01 obligation kinds from published, frame-generic finite-rule/3 expressions in the existing RuleStore/V6 path.
- The builder accepts typed V2 R(S_n) element contracts and a typed environment-derivation binding; it verifies the exact element/environment frame digests and reuses the existing `validate_r01_role_subject_bindings` validator. No second role validator or proof engine was added.
- The corresponding conformance test is `tests/nextgen/test_ecological_local_proof_attestation.py`. It constructs the root and passes it through the existing schema/7 artifact constructor and structural validator.
- The fixture still uses synthetic local proof-reference leaves. It is a structural builder test, not a source-attestation proof, not a semantic witness proof and not a full relation-root V6 replay.

**R01.3.3b.2 remains PARTIAL.** The published-rule twelve-kind graph and schema/7 structural artifact construction are now implemented and CI-verified. Actual source-attestation closure, the eight required independently recomputable witness families, full-root V6 PASS, PostgreSQL artifact readback, coordinator/admission SATISFIED and authorized SIR handoff remain OPEN.

The next single engineering objective is the typed witness manifest and per-subject witness-bearing obligation nodes, built from the existing R01 semantic inputs and checked independently by `_verify_environment_obligation_witness`. Use the existing finite-rule/3 expression path and existing artifact/store/worker. Then replace synthetic refs with real source-attested proofs and run the exact same artifact through V6/PostgreSQL/coordinator/admission/SIR. Do not create a parallel test harness, witness engine or worker.


## 13. Source-theory alignment — finite relation closure and A10-3

The relation contract is bounded by a frozen relation-evaluation frame, analogous to the source theory's P(S) evaluation frame:

`F_R = (W_R, L_R, P_R, M_R, ≡_R, A_R)`

where:
- `W_R`: the declared participant/instance and object domain;
- `L_R`: the typed relation language and finite candidate expression set;
- `P_R`: the candidate relation predicates and R(S_n) constraint vocabulary;
- `M_R`: the relation evaluator and independent verifier versions;
- `≡_R`: the identity/equivalence criterion for this relation under the frozen semantic anchor;
- `A_R`: admissibility conditions, scope, logic layer, rank, precision, time, evidence, parameter and resource limits.

The relation's minimality and completeness claims are relative to this exact frame. They do not imply a globally complete relation ontology or exhaustive knowledge of every possible future instance. The same participant structures may have multiple simultaneous relations, and those relations may change when participant P(S), logic-layer anchoring, scope, time, evidence, rules or parameter boundaries change. Invoke only the relation predicates required by the current structural operation; a task that explicitly requests a relation graph may evaluate the relevant candidate pairs within that task's declared participant set.

**A10-3 is mandatory for every retained R(S_n) element:** absolute denial of that exact element must independently collapse the relation and independently produce at least one participant's P(S) identity collapse/范畴异化 or a specific participant category-boundary misalignment/范畴错位. Relation collapse, participant CA and category misalignment are distinct findings and must be evidenced separately. The element must also pass non-substitutability and exclusive-boundary checks. Causal linkage, mutual dependence or membership in one proof chain is not a redundancy argument.

Current implementation gap to resolve before R02: the existing V2 element input explicitly models participant CA through P_id-denial refs and subject bindings, but does not yet expose a separate typed category-misalignment witness branch. For each relation, first determine from its source-theory semantics whether participant CA is the applicable impact. If category misalignment is the applicable impact, extend the **shared** element/boundary-impact schema once with typed impact-kind, participant subject, boundary anchor and proof reference; do not create relation-specific duplicate schemas. If a branch is genuinely not applicable, record a source-grounded reason. Never silently treat a missing boundary-impact proof as PASS.

Keep three different failure layers distinct:
1. **Relation identity collapse:** R(S_n) no longer holds; the relation ceases to be that relation.
2. **Participant identity/category impact:** one or more participant P(S) identities collapse/alienate or their anchored category boundary is misaligned.
3. **Application/admission failure:** policy, authorization, evidence freshness or runtime permission blocks use; this does not by itself prove the ontological relation false.

The source theory also distinguishes ordinary single-structure reduction, the optional step-8 ecological relation procedure and multi-structure synchronous reduction. ODC-05 formalizes reusable relation semantics; it does not make relation evaluation a mandatory prelude to every structure operation.

## 14. Canonical code ownership and no-duplicate registry

The detailed unit registry is maintained in `00_PROJECT_CONTROL/ODC_05_ENGINEERING_UNIT_REGISTRY_V1.md`. The following are the single canonical owners; new work must extend these owners or add a narrowly scoped semantic plug-in, never clone their responsibilities:

| Engineering unit | Canonical owner | Responsibility boundary |
|---|---|---|
| Relation taxonomy, typed preconditions and R(S_n) element schema | `src/lcse_nextgen/relation_semantics.py` | Canonical relation types and semantic input contracts; keep generic graph RelationKind separate from EcologicalRelationKind. |
| Relation semantic evaluator and independent witness verification | `src/lcse_nextgen/ecological_relation_semantics.py` | Relation-specific semantics, relation/element denial and witness recomputation. |
| Relation proof artifact, proof-reference bindings, obligation graph and root builder | `src/lcse_nextgen/ecological_relation_replay.py` | One artifact/proof-graph owner; no second relation proof builder. |
| Source attestation record types | `src/lcse_nextgen/ecological_proof_reference_attestations.py` | Typed provenance/attestation objects. |
| Source proof DAG resolution and attestation closure | `src/lcse_nextgen/ecological_proof_reference_provider.py` | Resolve existing source proofs; do not implement another resolver. |
| Relation replay orchestration | `src/lcse_nextgen/ecological_relation_replay_service.py` | Call the shared V6 replay path; no relation-specific worker. |
| Relation admission gate | `src/lcse_nextgen/ecological_relation_admission.py` | Decide whether a proven relation satisfies the declared operation. |
| End-to-end coordination | `src/lcse_nextgen/ecological_relation_admission_coordinator.py` | Compose replay, relation proof, admission and authorized handoff. |
| Durable relation proof artifact store | `src/lcse_nextgen/postgres_ecological_relation_proof_artifact_store.py` | One PostgreSQL owner for relation artifacts and digest readback. |

Shared infrastructure, not to be reimplemented under ODC-05: `proof_certificate_v2.py`, `proof_checker_worker.py`, `finite_rule_compositional_checker.py`, `finite_rule_v2.py`, `rule_store.py`, `postgres_rule_store.py`, generic proof/replay-bundle stores, tenant/RLS infrastructure and SIR/RuleProtocol. Relation-specific semantics plug into these shared owners.

Existing conformance-test ownership:
- `tests/nextgen/test_ecological_relation_semantics.py`: semantic input and relation evaluator contract.
- `tests/nextgen/test_ecological_environment_derivation.py`: R01 semantic witness and counterfactual behavior.
- `tests/nextgen/test_ecological_local_proof_attestation.py`: source refs, attestation bindings and canonical root/artifact builder.
- `tests/nextgen/test_ecological_relation_proof_artifact_store.py`: durable relation artifact store.
- `tests/nextgen/test_ecological_relation_admission_coordinator.py` and existing PostgreSQL migration integration: admission/coordinator integration.

Before creating any new code or test unit, search this registry and the current repository tree for an existing owner. If an existing owner already covers the target, extend it. If two modules overlap, document the single owner and migrate callers/tests before deleting anything. The final release manifest must map each accepted ODC unit to its code, tests, schema/migration, proof artifact and CI evidence.

## 15. Artifact digest boundary

For relation proof artifact schema/4 and later, keep the artifact-level `scope_snapshot_digest` empty where the existing builder's circularity guard requires it. The complete immutable scope snapshot is bound separately by the proof replay bundle/target contract; the relation artifact carries the non-circular scope basis and snapshot references. Passing the full scope snapshot digest into the artifact builder triggers the explicit circular-scope rejection. Do not work around that guard by weakening validation or duplicating scope digests in a parallel artifact.

## 16. Current verified R01 engineering checkpoint

- Code checkpoint HEAD: `63e9f3a9f3874d8328ed600b6aff5d0308cde22373b0e900037df12b43cda48a` on `research/r01-current-recovery-2026-12-29`.
- Repository API `pushed_at` at that checkpoint: `2026-12-28T23:42:36Z`.
- CI run `52410574183` (run 4442): SUCCESS, all five jobs; Python 3.11/3.12/3.13 each report 1024 passed, 7 skipped, 1 warning; PostgreSQL 16 tenant/RLS/store integration and Alpha Compose/API image validation also succeeded.
- This proves the current code/test checkpoint is coherent. It does **not** prove a full R01 relation-root V6 PASS or R01 acceptance.
- R01 remains PARTIAL / public availability `DECLARED_NOT_FORMALIZED`. The next exact work item is the typed witness manifest and witness-bearing obligation-node construction, then real source-attestation closure and the existing end-to-end acceptance path.


## 17. R01 witness-manifest contract — normative next implementation

The schema/7 root-to-artifact test proves structural construction only. The next witness-complete candidate should use one typed artifact-level `EcologicalRelationObligationWitnessManifestV1` (artifact schema/8), not a parallel witness engine.

Manifest contract:
- one canonical manifest per relation artifact;
- entries are uniquely keyed by `(obligation_kind, subject_ref)`;
- each entry carries only the subject-specific witness facts and their canonical digest;
- the manifest frame binds relation ref/kind, scope basis, evidence snapshot, frozen RuleStore snapshot, relation-constraint basis, environment parameter-boundary digest, source ref, participant refs and R(S_n) element refs;
- exclude `proof_target_assignment_digest` from the manifest to avoid a digest cycle; it is already bound and independently checked in the ProofCertificateV2 frame;
- manifest digest is included in every relation proof-reference frame and in the root/obligation node outputs;
- each witness-bearing obligation node identifies its witness subject through a designated `witness_source_proof_ref` input. The existing finite-rule/3 expression copies the subject ref and manifest digest; it does not copy witness facts into a source-proof attestation or claim that the source proof attests those facts;
- the artifact stores the manifest; the ProofCertificateV2 graph binds its digest; V6 validates the exact graph; the existing semantic verifier independently recomputes each witness fact from P(S)/P_id projections, typed R(S_n) elements, environment binding, scope and evidence.

Required witness entry coverage is exactly the eight existing semantic families:
1. PARTICIPANT_IDENTITY_INDEPENDENCE — one entry per participant;
2. R_SN_DERIVED_FROM_PARTICIPANT_P_ID — one per relation element;
3. RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED — one per relation element;
4. RELATION_CONSTRAINT_ELEMENTS_MINIMAL — one per relation element;
5. RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE — one per relation element;
6. SOURCE_CORE_PRESERVED — one for the source;
7. SOURCE_NON_ALIENATION — one for the source;
8. TARGETS_INDEPENDENT — one per participant (source-side and target-side roles are distinct).

The other four R01 obligations are bound through the existing participant P_id, scope/evidence, environment parameter and target-denial typed records. They must not receive invented witness entries.

For each witness-bearing node, the designated witness source proof ref must have the role/subject corresponding to that obligation and subject. The semantic verifier must require exactly one matching manifest entry, independently recompute its facts, reject missing/duplicate/extra entries and check the node's manifest digest/subject binding. No new worker, RuleStore, database, admission path or checker is permitted. Reuse the existing RuleStore, finite-rule/3, ProofCertificateV2, V6, artifact store and semantic verifier.

The manifest is not a substitute for source attestation: local proof refs must still resolve through the existing source proof DAG and attestation closure. A green schema/7 structural test or manifest validation alone is not R01 acceptance.


## 18. 2026-12-29 schema/8 prototype recovery — no code retained

The first schema/8 prototype was not production-valid. CI run 52415848132 (run 4460) failed with 22 Python failures. Root causes were: (a) the existing _environment_derivation_semantics fixture was changed to pass unsupported arguments; (b) a V1 relation-element input was passed into a V2-only artifact/root path; and (c) the schema/8 root expression was not identical to the expression enforced by the canonical root-node builder. The prototype was removed in recovery commit 51d789fee3b51b63a305ae9604a0def1490576942c641a9ec542647c8c823a57, restoring six affected code/test files to the coherent schema/7 baseline. The ODC-05 finite-scope plan and schema/8 manifest design in section 17 remained authoritative. This records only the rollback of that first failed prototype; the later schema/8 structural implementation is recorded in sections 22–23 and the live unit registry.

Before retrying, use the exact expected witness payloads assembled in the existing _environment_derivation_semantics function as the single semantic source of truth. The manifest builder must not invent alternate fact shapes. Build the witness manifest using actual independently computed participant projections, verified P_id receipts and the V2 R(S_n) element contract. Test each layer in its existing owning module. The root expression must be updated and validated in lockstep with the existing root-node builder and trusted published finite-rule/3 expression, never as a test-only alternate. Keep schema/7 regression behavior unchanged. A green CI on schema/7 is only the restored baseline, not R01 acceptance.


## 20. R01.3.4 integration map — exact existing-fixture gap

The next R01 unit must join three existing fixture owners, not create a fourth:

| Existing fixture | Already proves | Still does not prove |
|---|---|---|
| test_ecological_environment_derivation.py | Evidence-backed P_id projections/receipts, source baseline preservation, counterfactual target denial, R01 semantic witness recomputation | Schema/8 artifact and proof-reference witness-node binding |
| test_ecological_local_proof_attestation.py — two-real-P_id helper | Two real participant P_id receipts; A→B→C source-proof DAG; source-task V6 PASS and tamper/revocation checks | The 13 local R01 role/subject refs used by schema/8; full R01 root V6 PASS |
| test_ecological_local_proof_attestation.py — schema/8 root-builder section | Twelve obligation kinds, 14 nodes, manifest digest/subject binding and artifact structure | Real source-attestation closure and evidence-backed V2 counterfactual/environment fields |

The 13 entries in local_role_subjects are unique local R01 proof-reference roles/subjects. The current A→B→C attestations do not cover them. The two P_id receipt attestations are separate and already real. The synthetic V2 element binding currently uses placeholder participant projection digests and counterfactual scope/evidence digests; the environment binding uses placeholder expanded projection/denial witness values. Replace these with the actual values generated by the environment-derivation evidence-backed fixture.

The single acceptance sequence is: actual P_id projections/receipts + actual counterfactual denial certificate → V2 R(S_n) element and environment binding → schema/8 manifest → full semantic evaluator recomputation → role/subject source-attestation closure for all required refs → exact full-root V6 PASS → same-artifact PostgreSQL digest readback → coordinator PROVEN → admission SATISFIED → authorized SIR handoff → frozen adversarial matrix. Schema/4 remains negative-only. No additional root assembler, manifest type, source resolver, worker, store or coordinator is authorized.


## 21. Evidence-backed V2 element-input checkpoint — 2026-12-29

The existing environment-derivation fixture now exposes actual baseline/expanded participant P_id projections, identity receipts, counterfactual scope/evidence snapshot and the verified P_id denial certificate. The focused V2 element test derives participant projection digests and typed source-boundary bindings from those projections, binds the actual denial proof_ref to the CA participant, anchors the exact relation_ref (required by the V2 input contract), resolves preconditions to READY_FOR_PROOF_CHECK, builds the upgraded relation constraint and validates the updated scope. This is evidence-backed V2 input construction; it is not yet a schema/8 artifact semantic acceptance.

Code/test checkpoint HEAD 128b3f9638cab7b05e596ca4c42fabe8a2bd4c6ba7ce4d6fed71d2f0fa438c4f; CI 52430942199 SUCCESS, 5/5 jobs: Python 3.11/3.12/3.13 each 1027 passed, 7 skipped, 1 warning; PostgreSQL 16 84 passed; Alpha Compose/API validation passed.

**Next exact substep:** use the evidence-backed V2 element, actual environment binding and actual P_id projections/denial proof to build the existing schema/8 root artifact and manifest; run the full semantic evaluator on that same artifact and require independently recomputed witness facts to match. Only after this succeeds should source-attestation closure for all 13 local R01 role/subject refs be integrated, followed by exact full-root V6 PASS, PostgreSQL digest readback, coordinator/admission/SIR and adversarial closure. Do not repeat the schema/8 structural assembler or V2 input builder.


## 22. 2026-12-29 A10-3 denial-source separation and canonical scope semantics

This addendum supersedes any overstatement in §21 about the V2 element fixture. It also clarifies the historical wording in §18: §18 records the rollback of the first failed schema/8 prototype; it does **not** mean that the later schema/8 structural implementation is absent. The later structural implementation is recorded in the unit registry §10 and remains the canonical implementation to reuse.

**Theory boundary.** A10-3 applies to every retained R(S_n) element: absolute denial of that exact element must collapse the relation and independently cause at least one participant's P(S) identity collapse/category alienation or a specifically evidenced category-boundary misalignment. Relation collapse and participant identity/category impact are separate findings. The relation's own definition cannot be used to generate its constraint elements.

**Corrected denial distinction.** The prior candidate V2 fixture incorrectly reused the environment-transition denial (source A denies derived target B) as if it were the A10-3 participant identity denial (deny this exact R(S_n) element and collapse participant A's P_id). Those are distinct proof obligations. The candidate V2 fixture now:
- uses the actual participant P_id projections and their selected source-boundary predicates;
- binds the A10-3 denial proof ref to the intended participant subject;
- uses domain-separated, explicitly pending digests for the not-yet-built element-denial counterfactual frame, evidence frame, object domain and relation-constraint basis;
- retains an explicitly pending local proof ref rather than mislabelling the environment A→B denial certificate as the A10-3 proof.

This fixture validates only candidate V2 input structure and precondition readiness. It is **not** a completed element-denial proof, full semantic acceptance or schema/8 artifact acceptance.

**New isolated source-proof subgate.** The existing test_v6_worker_replays_element_counterfactual_denial_from_bound_frame fixture now also constructs a role/subject-bound local attestation over its real element-denial certificate and passes it through the production _verify_r01_element_denial_source helper. The same exact denial proof is replayed by the existing V6 worker and its signed PASS receipt/bundle digest are checked. The attestation validator binds R01_PARTICIPANT_P_ID_DENIAL to the canonical P_ID_COUNTERFACTUAL_DENIAL root shape (source participant = denied participant = role subject, exact relation/constraint, signed target contract); it deliberately does not add non-canonical role fields to the closed ProofCertificateV2 assignment schema. This is one independently verified source-proof fixture, not yet the same schema/8 relation artifact.

A regression fix also corrected the canonical participant identity evidence tuple: call sites provide (contract, record); the R01 element-denial verifier had named these in reverse order and consequently attempted to read selected predicates from the contract rather than the P_id identity record. The verifier now reads the record from the second tuple position, with a focused regression test.

**Scope/evidence distinctions are normative:**
- the relation element binds the full counterfactual scope snapshot digest;
- the P_id target contract binds the participant-local identity scope derived from that full scope; these digests are not equal by definition, and the V6 source replay validates the projection;
- the element's source evidence snapshot digest and the scope's evidence-domain snapshot digest are separate typed values; the V6 source replay validates the latter against the scope frame. Do not force either pair into one digest field or compare them as identical.

**Verified code/test checkpoint:** HEAD 4e45365a31b709fd1c77d9d8be9a7ff8a8445df10e19147d7ef3ef43c630aca9 on research/r01-current-recovery-2026-12-29; repository API pushed_at=2026-12-29T04:54:33Z. CI run [52452289212](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52452289212) SUCCESS, 5/5 jobs: Python 3.11/3.12/3.13 each 1028 passed, 7 skipped, 1 warning; PostgreSQL 16 tenant/RLS/store integration 84 passed; Alpha Compose/API acceptance succeeded.

**R01 remains PARTIAL / public availability DECLARED_NOT_FORMALIZED.** This checkpoint does not claim that the actual A10-3 denial proof is integrated into the schema/8 artifact. The 13 local R01 role/subject refs are not all source-attested; the same-artifact schema/8 semantic recomputation, full-root V6 PASS, PostgreSQL artifact digest readback, coordinator PROVEN, admission SATISFIED, authorized SIR handoff and frozen adversarial matrix remain open.

**Next exact unit:** join the actual V2 candidate element, its real A10-3 denial source attestation, the actual environment-derivation binding and the existing schema/8 manifest/root path under one frozen tenant/scope/evidence/rule frame. Run the full semantic evaluator against that exact artifact. Then close all 13 local role/subject source refs (or prove exact valid reuse), run full-root V6, same-artifact PostgreSQL readback, coordinator/admission/SIR and the frozen invalidation matrix. Do not rebuild the existing schema/8 manifest/root assembler or create a parallel proof path.


## 23. 2026-12-29 R01 role/subject source-proof V6 checkpoint

**Verified checkpoint:** branch `research/r01-current-recovery-2026-12-29`; code/test HEAD `20960fbe4627f53c1c3082811b212761cafacb549cc5c4e3b96ad9a1f90e877c`; repository API `pushed_at=2026-12-29T08:02:27Z`. CI [52477887928](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52477887928) SUCCESS, 5/5 jobs: Python 3.11/3.12/3.13 each 1028 passed, 7 skipped, 1 warning; PostgreSQL 16 tenant/RLS/store integration 84 passed; Alpha Compose/API acceptance succeeded.

**Closed subgate — seven distinct role/subject source proofs now pass the existing V6 worker.** The existing local proof fixture now constructs and replays these seven actual source-task proofs, each with its role and subject bound into the published finite-rule output, proof certificate, source target contract and local attestation:

- `proof:two-p-id-source:A` — `R01_SOURCE_CORE_PRESERVATION`, subject `object:a`;
- `proof:two-p-id-source:B` — `R01_SOURCE_NON_ALIENATION`, subject `object:a`;
- `proof:two-p-id-source:C` — `R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING`, the frozen scope/evidence/rule/parameter frame;
- `proof:two-p-id-source:D` and `proof:two-p-id-source:E` — participant identity independence, subjects `object:a` and `object:b`;
- `proof:two-p-id-source:F` and `proof:two-p-id-source:G` — target identity independence, subjects `object:a` and `object:b`.

Each PASS receipt is bound to the exact source V6 bundle digest. The A→B→C local source DAG is retained as a nested dependency chain. D–G are independent role proofs and are not falsely inserted into the legacy schema/4 root artifact. The V4 root-closure fixture now validates only the direct proof refs actually declared by that artifact plus its nested A/B/C dependencies; D–G are separately replayed and attested for the later schema/8 integration. The source-root finite-rule expressions now reproduce the role/subject assignment fields instead of silently omitting them.

The independently replayed A10-3 participant P_id denial proof remains a separate additional source proof. The two participant P_id receipt attestations are real and remain distinct from the 13 local R01 role/subject refs.

**Exact remaining gap — five of the thirteen local R01 proof refs are still not independently replayed or source-attested:**

1. `proof:rsn:element:derived:delegated-agency` — R(S_n) element establishment;
2. `proof:rsn:element:minimal:delegated-agency` — A10-3 element-denial/minimality collapse;
3. `proof:rsn:element:non-substitutable:delegated-agency` — non-substitution;
4. `proof:environment-parameter:v6-element-replay` — environment parameter boundary anchor;
5. `proof:environment-target-denial:v6-element-replay` — derived-target P_id denial.

The integrated schema/8 semantic fixture now passes the seven V6 source-proof refs and the separate participant-denial proof into its `verified_proof_refs` set. It confirms exactly these five refs remain missing and returns `INCONCLUSIVE / ECOLOGICAL_ENVIRONMENT_REQUIRED_PROOF_NOT_REPLAYED`. This is an intentionally truthful partial result, not semantic acceptance. The five refs must be backed by actual typed evidence, independently replayed source certificates, signed source-task receipts and role/subject-bound attestations; do not fill them with synthetic local-role placeholders or count a witness digest as a proof.

**Next single unit — R01.3.5: close the five remaining source proofs.** Reuse the existing `ProofCertificateV2`, finite-rule/3, V6 worker, proof-reference attestation provider, schema/8 artifact and semantic verifier. Build each proof from its own typed semantic fact and actual evidence/counterfactual frame; bind the environment parameter proof to the exact baseline→expanded boundary and the derived-target denial proof to the exact target denial witness. Then require all 13 unique local role/subject refs to have source-attested V6 PASS and rerun the full semantic evaluator on the same schema/8 artifact. Do not create a parallel rule engine, proof worker, source resolver, or test harness.

**R01 remains PARTIAL / public availability DECLARED_NOT_FORMALIZED.** Full-root V6 PASS on the same schema/8 artifact, PostgreSQL write/readback digest parity, coordinator PROVEN, admission SATISFIED, authorized SIR handoff and the frozen adversarial matrix remain open. Do not start R02 or close R01 until those gates pass and the relation is immediately frozen.


## 24. R01.3.5 — derived-target P_id denial source proof accepted (2026-12-29)

**Verified code/test checkpoint:** branch `research/r01-current-recovery-2026-12-29`; HEAD `cd971ced0438502b818490736e68d505495af56a5cc4b1e2cf9521f1c94d42cf`; repository API `pushed_at=2026-12-29T09:20:50Z`. CI [52490054071](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52490054071) SUCCESS, 5/5 jobs. Python 3.11/3.12/3.13 each 1028 passed, 7 skipped, 1 warning; PostgreSQL 16 tenant/RLS/store integration passed; Alpha Compose/API acceptance passed.

### Newly accepted R01.3.5 subgate

The existing V6 source-task fixture now independently builds, verifies and replays the derived-target P_id denial proof. It produces a signed PASS receipt bound to the exact V6 source bundle digest and constructs a role/subject-bound `EcologicalProofReferenceAttestation` for:
- role: `R01_DERIVED_TARGET_P_ID_DENIAL`;
- subject: the denied expanded target `object:b`;
- source participant: the separately preserved `object:a`.

The canonical `P_ID_COUNTERFACTUAL_DENIAL` certificate assignment is closed. The role binding is therefore checked against its typed `source_ref` / `denied_target_ref` / `relation_ref` fields and the signed source target contract. No non-canonical fields are injected into the proof node. Both the attestation data validator and the independent V6 trust-profile worker enforce the same typed relation. This preserves the distinction between participant P_id denial and environment-transition A→B denial.

The counterfactual evidence and revocation receipts are verified using the trust roots pinned by the isolated V6 profile. The original source-evidence revocation remains effective; the test does not bypass or relax revocation verification. The P_id receipt store and receipt verifier remain the actual participant identity sources.

### Updated R01.3.5 accounting

Eight of the thirteen unique local R01 role/subject proof refs now have independently replayed V6 PASS source attestations:
- A–G: source-core preservation, source non-alienation, scope/evidence/rule/parameter frame, participant identity independence for both participants, and target identity independence for both participants;
- the newly accepted derived-target P_id denial role proof for `object:b`.

The separate A10-3 participant P_id denial proof remains an additional proof class, not a substitute for any of the thirteen local refs. The two participant P_id receipt attestations also remain distinct.

**Exactly four local role/subject refs remain open:**
1. `proof:rsn:element:derived:delegated-agency` — actual R(S_n) element establishment;
2. `proof:rsn:element:minimal:delegated-agency` — exact A10-3 element denial, relation collapse and independent participant P(S)/P_id identity or category impact;
3. `proof:rsn:element:non-substitutable:delegated-agency` — bounded candidate-language coverage and proof that no admissible candidate substitutes while preserving the required boundary;
4. `proof:environment-parameter:v6-element-replay` — independently sourced and replayed exact baseline→expanded environment parameter boundary.

The current same-schema/8 integration recomputation remains `INCONCLUSIVE / ECOLOGICAL_ENVIRONMENT_REQUIRED_PROOF_NOT_REPLAYED` for exactly those four refs. This is intentional and truthful. It is not a semantic acceptance and does not close R01.

### Next exact engineering unit

Build the remaining four source proofs from their own typed facts, actual P_id projections/receipts, exact frozen baseline/expanded scope and evidence frames, and the bounded candidate language. Reuse the existing ProofCertificateV2, finite-rule/3, V6 worker, attestation provider, schema/8 artifact and semantic evaluator. Each proof must pass V6 with its exact source bundle digest and role/subject attestation. Do not use placeholder digests as proof, do not alias A→B target denial to A10-3, and do not reopen the accepted A–G or derived-target denial subgates.

After all thirteen local refs are source-attested, rerun semantic recomputation on the same schema/8 artifact and require PROVEN. Then complete the same-artifact full-root V6, PostgreSQL write/readback digest parity, coordinator PROVEN, admission SATISFIED, authorized SIR handoff and frozen adversarial matrix. Freeze R01 immediately after every gate passes; only then start R02.

**R01 remains PARTIAL / public availability DECLARED_NOT_FORMALIZED. ODC-05 remains OPEN. SCO has not started.**

## 25. 2026-12-30 R01 schema/8 full-root + PostgreSQL artifact acceptance checkpoint

**Verified checkpoint:** code/test HEAD before this documentation update `b517bdf5f3f1b26de92c36daad3c48901209c9b121d1f6aedf6da691184a1422`; repository API `pushed_at=2026-12-30T04:06:50Z`; CI [52676309096](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52676309096) SUCCESS, 5/5 jobs. Python 3.11/3.12/3.13 each 1028 passed, 7 skipped, 1 warning; PostgreSQL 16 integration 85 passed; Alpha Compose/API acceptance 85 passed.

### Accepted subgates — freeze these; do not reopen

1. All thirteen unique local R01 role/subject refs have source-attested V6 PASS. The two participant P_id receipt attestations remain separate; the A10-3 element-denial proof and derived-target P_id denial remain distinct typed proof classes.
2. The same schema/8 artifact is independently semantically recomputed as `PROVEN` with no issues.
3. The same artifact's root certificate and V6 bundle are replayed by the existing isolated V6 worker; full relation-root status is PASS and bound to the exact root bundle digest.
4. PostgreSQL persists and reads back that exact schema/8 artifact used by the full-root fixture. Content digest, artifact ref, certificate digest, canonical body and store-integrity verification agree. The new PG test reuses the existing full-root fixture, existing artifact store and existing V6 worker; it does not create a parallel engine.
5. Evidence-closure binding is now explicit and type-correct: proof-reference node `evidence_refs` carries the child proof's complete evidence closure; nested typed attestations must match their parent certificate node; schema/8 relation-root direct nodes must match their typed source bindings. Evidence refs are not inserted as generic finite-rule output fields. PostgreSQL hydration converts the source-evidence collection back to its immutable tuple type. Root evidence checks are schema/8-gated so legacy schema/3–7 artifacts preserve their historical contract.

### Remaining R01 gates — the only next direction

R01 remains **PARTIAL / public availability DECLARED_NOT_FORMALIZED** until all of the following pass on the same schema/8 root artifact and exact proof closure:

- **Coordinator:** root and all required local source proofs are read from the durable revalidation plan/store and the coordinator returns relation `PROVEN`.
- **Admission:** the public R01 availability is formally `FORMALIZED`; the real gate recomputes semantics with the V6 bundle, validates the signed replay plan/tasks/receipts/new proofs and all durable store-integrity/readback constraints, then returns `SATISFIED`.
- **SIR:** the trusted SIR builder verifies the admitted result and the authorized handoff reaches the existing protocol runtime. No bypass or mock-only success is accepted as the R01 end-to-end gate.
- **Adversarial closure:** freeze and execute the already-defined invalidation matrix for source/binding/certificate tamper, receipt revocation, scope/evidence/rule/parameter drift, counterfactual denial, multi-relation conflict, UNKNOWN/CONFLICT, invalidation/revocation and resource exhaustion.
- **Freeze:** record immutable R01 contract/checker/fixtures/digests, source graph, exact semantic proof digest, root bundle digest, PG artifact digest/readback and coordinator/admission/SIR acceptance receipts. Immediately move the registry to FROZEN/ACCEPTED and begin R02.

### Exact continuation discipline

- Do not reopen the thirteen accepted local source proofs, same-artifact semantic recomputation, full-root V6 PASS or PostgreSQL artifact round-trip unless a new concrete regression demonstrates a defect.
- Keep the legacy schema/4 PostgreSQL source-DAG test as a negative fail-closed regression; do not treat it as the positive schema/8 gate.
- Do not mark R01 `FORMALIZED` until the real coordinator/admission/SIR and adversarial gates pass. The current schema/8 semantic fixture still uses `allow_unformalized_candidate=True`; remove that allowance only after formalization and prove the default public path.
- Do not start R02 before R01 is immediately frozen. R02–R11 remain unstarted. ODC-05 remains OPEN; SCO remains blocked.


---

## 26. Normative execution-blueprint synchronization — 2026-12-30

The complete operational plan is maintained in **`00_PROJECT_CONTROL/ODC_05_UNIFIED_EXECUTION_BLUEPRINT_V1.md`**. This blueprint is mandatory reading before every ODC-05 engineering session and is part of this normative control document.

The blueprint supersedes stale continuation instructions and non-normative historical status text where they conflict. It does not supersede source-theory semantics; it translates the frozen theory contracts into a finite engineering sequence.

### Current audited baseline
- Authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence` only.
- Active branch: `research/r01-current-recovery-2026-12-29`.
- Code HEAD audited: `0ae9cd02894dd1f6939c3cbb1e08b5d510568837f8bb2cfe952fdacbb226148e`.
- Latest CI: [52749164545](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52749164545), failed.
- Python 3.11/3.12/3.13 pass. PostgreSQL 16 and Alpha Compose fail on `test_postgres_r01_coordinator_proves_relation_and_authorizes_sir_handoff`; result `INCONCLUSIVE / ECOLOGICAL_ADMISSION_V6_PROOF_SOURCE_CLOSURE_INVALID`.
- Concrete configuration defect: AdmissionGate receives a partial legacy `state["profile"]`, while source/root V6 verification uses the complete `state["pinned_profile"]`; schema/8 obligation rules are therefore absent from the AdmissionGate profile. The correction remains unimplemented/unverified.
- The same test stages a monkeypatch that temporarily reports R01 as FORMALIZED. This is not valid public acceptance evidence and must be removed from the final path.

### Frozen R01 child gates
The following are accepted and must not be repeated absent concrete regression evidence: 13/13 role/subject source proofs with V6 PASS and source attestations; same schema/8 semantic recomputation PROVEN; exact full-root V6 PASS; same-artifact PostgreSQL write/readback and digest/integrity parity.

Only coordinator → real AdmissionGate → authorized SIR handoff, frozen adversarial/invalidation matrix, and immediate R01 freeze remain. Historical status superseded 2026-12-31: R01 is ACCEPTED/FROZEN and R02 is ACTIVE. Do not repeat R01 gates or reopen accepted subgates absent a reproducible regression.

### Fixed execution order
1. Finish/freeze R01 using the exact existing schema/8 artifact and shared path.
2. Run one bounded shared-kernel readiness audit (M1); no speculative generalization.
3. Implement R02, R03, R04, R05, R06, R07, R08, R09, R10, R11 sequentially; accept and freeze each immediately.
4. Run one thirteen-relation aggregate consistency gate without repeating individual suites.
5. Publish the ODC-05 release manifest and close ODC-05.
6. SCO is outside ODC-05 and remains blocked until ODC-05 closure.

M1 has completed the compatibility audit and selected one shared schema/9 discriminated relation artifact envelope with a generic witness manifest V2. Preserve schema/8 immutably for frozen R01. R08 must support arity ≥2; correct the shared representation only when R08 is active.

**Mandatory anti-loop controls:** every change names one open acceptance predicate; preserve accepted subgates; diagnose the earliest failing layer; no duplicate owner/harness; no unrelated cleanup; stop for root-cause review after two focused iterations without progress; frozen relations reopen only under a written reproducible defect or versioned semantic change.

See the blueprint for the full relation-by-relation truth discriminators, exact work packet, test/CI sequence, schema policy, failure triage and resume protocol.


## 13. Live execution state — 2026-12-31

R01 is ACCEPTED/FROZEN. M1 is COMPLETE. R02 is the sole ACTIVE relation unit. The active branch HEAD at this checkpoint is `a8982903818a99d17342909e82b9e688822304f218c50c3ad30fa230340e2258`; API pushed_at was `2026-12-30T18:32:17Z`; CI [52813861961](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52813861961) passed all five jobs.

R02's typed Γ0→Γ1 precondition frame is implemented and CI-verified. It contains subject-bound per-successor non-inheritance and necessity proof refs, an explicit transition-order proof ref, and identity projection digests. It rejects the old unbound flat proof-ref inputs for R02 and includes all frame proof refs in the required proof closure and assignment digest.

R02 is not accepted: the schema/9 artifact envelope and generic witness manifest V2, baseline-source P_ID admission handling, R02 semantic evaluator, artifact store/replay hydration, and full V6→PostgreSQL→Coordinator→AdmissionGate→SIR chain remain open. Source A's Γ0 identity must be validated using the existing nested-baseline P_ID attestation and its baseline scope/evidence snapshots; successor identities are verified at Γ1. No separate identity infrastructure is permitted.

Next single task: implement the shared schema/9 envelope and generic witness manifest in the existing canonical artifact owner, leaving R01 schema/8 unchanged. R03 remains blocked until R02 acceptance and freeze.


## 14. R02-S9-WM2 verified component — 2026-12-31

The generic V2 obligation-witness manifest component is implemented in the existing `ecological_relation_replay.py` owner and tested in the existing relation-replay test owner. Its exact coverage key is `(obligation_kind, exact subject_ref)`, supplied by the active relation contract; it binds the common relation/scope/evidence/rule/parameter/assignment/semantic-binding frame. Duplicate witness subjects and noncanonical serialized entry order fail closed. The schema/8 R01 manifest and accepted artifact path remain unchanged.

Verified HEAD `07094aa7746b51a5d5ec16a6508643afb478b318fea664ef6b7545f899a39582`; API pushed_at `2026-12-30T20:29:23Z`; CI [52833895290](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52833895290) SUCCESS 5/5 (Python 3.11/3.12/3.13 each 1037 passed, 7 skipped, 1 warning; PostgreSQL 16 success; Alpha acceptance success).

This is a component subgate only. R02 remains ACTIVE and NOT ACCEPTED. Next: integrate the shared schema/9 discriminated artifact envelope and R02 typed semantic binding in the existing replay/artifact owners, then connect V6/PostgreSQL/Coordinator/Admission/SIR. No duplicate engine/store/worker/harness; no R01 reopening; #14 remains excluded.


## 29. R02 schema/9 component checkpoint — 2026-12-30 21:08Z

The latest verified code/test checkpoint is `f39d9139d3dfaae0221371c01730051fb44f63f28236dbec2eaf5a9134adb744` on `research/r01-current-recovery-2026-12-29`; repository API `pushed_at=2026-12-30T21:08:04Z`. CI [52840244448](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52840244448) is SUCCESS 5/5: Python 3.11/3.12/3.13 each 1043 passed, 7 skipped, 1 warning; PostgreSQL 16 and Alpha acceptance passed.

R02-S9-ART1 is component-implemented in existing canonical owners: shared schema/9 artifact envelope; R02 typed semantic binding; generic witness manifest V2; common proof-reference and root-assignment digest commitments; one shared finite-rule root composer; strict PostgreSQL payload parser; strict V6 hydration with schema/8 compatibility. #14 is rejected by the same-rank root composer. This is not R02 acceptance.

Non-negotiable remaining R02 acceptance:
1. semantic evaluator recomputation from source-grounded proof facts, with Γ0 A identity, source P(S) breakage/category alienation and Γ1 independent B_i identities;
2. exact R(S_n) establishment/minimality/non-substitutability and relation-denial/participant-category-impact witnesses;
3. temporal AdmissionGate: A against nested baseline Γ0 scope/evidence; B_i against expanded/current Γ1;
4. same schema/9 artifact through ProofCertificateV2, isolated V6, PostgreSQL put/get digest parity, Coordinator, AdmissionGate and exact SIR relation gate;
5. nearest-neighbor R01 and same-identity-update exclusions, tampering/revocation/scope-time drift/conflict/incomplete evidence/resource exhaustion, with UNKNOWN/INCONCLUSIVE fail-closed behavior.

R01 remains ACCEPTED/FROZEN and schema/8 immutable. R02 alone remains ACTIVE; R03–R11 remain sequentially blocked. Do not create a parallel relation engine, identity system, proof worker, store, admission path or test harness. #5/#6 are reused; #14 is an independent-rank exclusion, not a closure condition.



## 16. R02 semantic evaluator and temporal AdmissionGate — 2027-01-01

Verified code/test checkpoint before this documentation update: branch \`research/r01-current-recovery-2026-12-29\`, HEAD \`d66eb70ff7d9832995bd31ac4620e5776686ee4bd18ea89bcb8c629036ba6fec\`, repository API \`pushed_at=2027-01-01T02:20:06Z\`; CI [53075031457](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53075031457) SUCCESS 5/5. Python 3.11/3.12/3.13 each 1047 passed, 7 skipped, 1 warning; PostgreSQL 16 86 passed; Alpha Compose/API acceptance passed.

### Current R02 child gates

1. **R02-S9-WM2:** shared generic manifest V2 — component implemented/CI verified.
2. **R02-S9-ART1:** shared schema/9 envelope, R02 typed binding, root composer, PostgreSQL parser and V6 hydration — component implemented/CI verified.
3. **R02-SEM-EVAL:** candidate semantic evaluator — implemented/CI verified; positive source-grounded schema/9 artifact proof remains open.
4. **R02-ADM-TEMPORAL:** candidate temporal admission — implemented/CI verified; A is read back and validated against nested Γ0 baseline scope/evidence; B_i are validated independently at Γ1.
5. **R02-V6-INT:** schema/9 V6 trust recognition and shared Coordinator V6 bundle/source closure — implemented/CI verified. Relation-specific trust-profile rules still must be supplied and pass on the positive R02 artifact.

The candidate admission mode is **default false** and applies only to R02. It cannot bypass the required worker-verified V6 bundle/source closure. Do not advertise R02 as FORMALIZED or accepted based on component tests.

### Non-negotiable remaining sequence

- First build a positive source-grounded schema/9 artifact using the existing V6/P_ID/attestation fixture owners, not a copied R01 harness. Include the nested Γ0 source P_ID attestation and baseline snapshots, independent Γ1 successor receipts, all exact role/subject proof bindings, V2 R(S_n) elements, exact manifest V2 and root certificate. The same artifact must return semantic PROVEN and pass the temporal AdmissionGate candidate path.
- Then exercise the same artifact through isolated V6 PASS, real PostgreSQL put/get-by-digest/body/certificate parity, Coordinator PROVEN, AdmissionGate SATISFIED and authorized SIR handoff.
- Then execute the frozen R02 adversarial matrix: R01 nearest-neighbor exclusion; ordinary same-identity update exclusion; Γ0/Γ1 scope/time drift; source-core/category proof tampering; P_ID conflict/revocation; successor non-inheritance/necessity failure; transition-order drift; R(S_n) witness omission, aliasing and substitution; evidence/rule/parameter drift; incomplete proof closure; UNKNOWN/INCONCLUSIVE; budget exhaustion and store-integrity failure.
- Only after all gates pass: freeze R02 contract/checker/fixtures/digests/acceptance evidence and activate R03.

R01 is ACCEPTED/FROZEN and must not be reopened. M1 is COMPLETE. R03–R11 remain sequentially blocked. The thirteen relation semantics continue to share one kernel/proof graph/V6/PG/Coordinator/Admission/SIR path. #14 remains outside the thirteen same-rank relation operations. ODC-05 remains OPEN; SCO remains blocked.


## 17. R02 source-transition V3 proof-binding guardrails — 2027-01-01

Verified code/test HEAD before this documentation synchronization: c6a0e29b0f764177eff6764eb9e13e130057e13b9f4a1ff6d58fb7cba61c5357; repository API pushed_at=2027-01-01T04:12:59Z; CI [53086897071](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53086897071) SUCCESS 5/5 (Python 3.11/3.12/3.13 each 1054 passed, 7 skipped, 1 warning; PostgreSQL 16 86 passed; Alpha Compose/API acceptance 86 passed).

- R02 Schema/9 semantic acceptance requires EcologicalEnvironmentEvolutionTransitionFrameV3 and semantic-binding variant /3. V2 is not an admissible fallback for R02 acceptance.
- Source core breakage and source category alienation are distinct typed facts, distinct witness digests and distinct proof roles/refs. A generic transition label or one reused proof ref cannot satisfy both.
- Every R02 local proof role must bind its semantic-fact digest into the source ProofCertificateV2 root assignment; the signed target contract and V6 source closure must authenticate that exact assignment.
- Every Schema/9 P_ID identity proof reference must bind the exact identity projection digest. The P_ID attestation and semantic evaluator independently check the same digest.
- Schema/9 proof-reference nodes must bind the exact common relation frame, Γ0/Γ1 parameter boundary, semantic-binding digest, manifest digest, role, subject and fact. Do not let Schema/8 R01 witness-manifest commitments be misclassified as Schema/9.
- Preserve the single V6 / ProofCertificateV2 / PostgreSQL / Coordinator / AdmissionGate / SIR path. No R02-only proof engine, identity store, artifact store, worker or integration harness.
- Keep R01 ACCEPTED/FROZEN and Schema/8 byte-compatible. Do not reopen R01.
- Do not start R03 until R02 is positive-source-fixture verified, durably persisted/replayed through the shared path, adversarially closed and formally frozen.

The current component tests do not close R02. The immediate next unit remains R02-POSITIVE-S9-FIXTURE using existing fixture owners, followed by same-artifact PostgreSQL → V6 → Coordinator → AdmissionGate → SIR acceptance and the R02 adversarial matrix.


## 18. R02 fact-digest and snapshot-cycle guardrails — 2027-01-01

1. Every R02 source-proof binding must carry the exact role-specific `semantic_fact_digest` defined by the R02 typed artifact contract. The semantic evaluator independently recomputes all role facts from the relation frame, participant projections, scope/evidence/rule anchors and typed R(S_n) element witnesses. A non-empty digest, role label, subject label or V6 PASS alone is insufficient.
2. The Γ0 source P_ID receipt and every Γ1 successor P_ID receipt must appear in the actual verified receipt set. Do not derive a verified set from the artifact's own declarations.
3. Schema/9 obligation roots may contain multiple witness-bearing nodes for one obligation kind when the manifest has multiple subjects. Every expected kind must still be represented; exact `(obligation_kind, subject_ref)` coverage is checked by the shared semantic evaluator.
4. Keep the relation-level rule snapshot commitment separate from each local source proof's source replay bundle/receipt commitment. Do not put a boundary-dependent fact digest constant into a finite-rule expression whose digest contributes to the same boundary's relation rule snapshot. The local source attestation and signed V6 source-revalidation receipt remain the authority for the source task; the relation binding separately commits to the relation-level rule snapshot.
5. All work remains inside the existing shared V6, ProofCertificateV2, source-attestation, PostgreSQL, AdmissionGate, Coordinator and SIR paths. No relation-specific proof engine, parallel source-closure system or duplicate integration harness may be created.

R02 remains ACTIVE / NOT ACCEPTED. The next unit is the existing R02-POSITIVE-S9-FIXTURE, adapting the existing V6/P_ID/attestation fixture owner. Do not reopen R01 or begin R03.


## 2027-01-01 07:15Z — R02 temporal fixture checkpoint

CI [53105557145](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53105557145) is SUCCESS 5/5 on `8993d28de82753558ff81b884a725659b3587ccd0e442b2001faa2b226839e45`: Python 3.11/3.12/3.13 each 1056 passed, 7 skipped, 1 warning; PostgreSQL 16 86 passed; Alpha Compose/API acceptance 86 passed.

The existing shared V6/P_ID fixture now has regression assertions for the signed Γ0 baseline identity of source A and the independent Γ1 successor identity of B. This is only identity-fixture groundwork. It is not the positive R02 Schema/9 artifact and does not satisfy R02 acceptance. The next open unit remains `R02-POSITIVE-S9-FIXTURE`; preserve the shared proof, replay, persistence, admission and SIR infrastructure, and do not reopen R01 or start R03.


## 2027-01-01 07:26Z — R02 temporal-role guardrail

CI [53106781591](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53106781591) SUCCESS 5/5 on `ba13050a1622598d0226646ab917b7773d90a43f5e259a99a8b7aea83acac87c`: Python 3.11/3.12/3.13 each 1056 passed, 7 skipped, 1 warning; PostgreSQL 16 86 passed; Alpha acceptance 86 passed.

Do not reuse the shared helper's expanded-A receipt as R02's source identity. A is the Γ0 source identity only; B_i are independently issued Γ1 successor identities. The current test is a fixture/profile substrate check, not an R02 artifact: it has not yet nested the Γ0 source attestation beneath the distinct R02 source-core-breakage proof. The next open unit remains the single source-grounded Schema/9 positive fixture, using the existing shared V6/P_ID infrastructure and the theory's P(S) breakage/category alienation distinction.


## 20. Execution record — R02 source identity edge, 2027-01-02

The active R02 fixture work now has a verified component subtask `R02-SRC-ATTEST-01`: the Γ0 P_ID receipt is nested under a distinct source-core-breakage proof edge, with exact role/subject/fact binding, parent-certificate reference-node consumption, pinned P_ID/local-proof trust-profile verification, and negative checks for expanded-A substitution, wrong parent and forged signatures. This reuses the existing identity, certificate and attestation infrastructure.

Do not promote this component to R02 acceptance. The R02 local attestations in this callback have not themselves been replayed by the isolated V6 worker; the fixture-only source-core observation/category digests are not the actual Γ1 counterfactual denial/category witnesses. The R02 positive Schema/9 artifact remains OPEN.

Next work unit: `R02-SRC-CORE-DENIAL-02` — construct the source-core proof from the exact Γ0 P_ID receipt plus an actual Γ1 typed `P_ID_COUNTERFACTUAL_DENIAL` proof node, wrapped by the existing shared ProofCertificateV2/V6 source-proof path; separately bind an evidenced category-alienation witness. Continue using the one shared relation artifact, proof graph, replay, PostgreSQL, Coordinator, AdmissionGate and SIR path. R01 stays frozen; R03–R11 stay blocked until R02 is accepted.

Live verification: HEAD `3322e57d884c147d28f9cd908b3026aed3f33b7529cb538e8d271044f7201417`; `pushed_at=2027-01-02T03:39:38Z`; CI [53243289706](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53243289706) SUCCESS 5/5.
