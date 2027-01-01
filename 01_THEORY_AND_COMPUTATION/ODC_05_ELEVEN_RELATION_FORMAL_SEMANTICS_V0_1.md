# ODC-05 — Formal Semantics Specification for the Eleven Unformalized Ecological Relations

Version: 0.1.0 (formalization work baseline; NOT implementation acceptance)  
Date: 2026-12-27  
Parent taxonomy: `01_THEORY_AND_COMPUTATION/STRUCTURAL_RELATION_TAXONOMY_AND_PROOF_OBLIGATIONS.md`  
Parent gate: `02_ARCHITECTURE/NGM_ECOLOGICAL_RELATION_ADMISSION_GATE_V1.md`

## 0. Status and scope

This document is a normative engineering formalization draft for exactly the eleven existing taxonomy entries currently declared not formalized. It adds no relation kinds. It does not change `ecological_relation_availability()`, does not enable admission, and does not authorize SIR/RuleProtocol execution. All eleven remain fail-closed until executable relation-specific checkers, durable witness serialization, independent replay, adversarial tests and integration are accepted.

The existing two bounded formalized relations (boundary mutual exclusion and binary opposition) are out of scope and must not be reimplemented. `LOGICAL_ABSOLUTE_DOMAIN` remains a reserved independent-rank placeholder, not an ecological relation.

## 1. Shared mathematical universe and notation

A relation judgment is never context-free. Define its anchor:

\[
\Gamma=(L,\rho,\tau,\pi,\lambda,U_O,U_S,U_E,\Theta,V_R,B)
\]

where L is logic layer, rho rank, tau time/temporal frame, pi precision, lambda limitation standard, U_O object domain, U_S semantic domain, U_E evidence domain, Theta parameter assignment, V_R relation-semantics version, and B resource/decision budget. A proof is valid only for this exact anchor and the participant identity certificates it names.

For each participant structure S_i:
- P_i is its independently established P(S) identity core;
- id_i is its P_id certificate/receipt;
- Ext_Γ(S_i) is the extension recomputed by the pinned P_id checker over the frozen object domain and evidence snapshot;
- CA_i means the independently verified collapse/identity-loss condition, not an API boolean;
- R is the separately identified relation object;
- R(S_n) is derived from participants' exclusive P(S) boundaries and the anchored boundary between them, never from the relation label or prose definition.

A fact used by a relation checker must be a typed proof-node output in the compositional certificate graph, with a verified rule/version/digest, exact input-node references, exact scope/evidence/rule snapshot and independently replayed output digest. An opaque proof reference or caller-provided boolean is not a fact.

## 2. Shared relation judgment

For relation kind k, participants X and anchor Gamma, define:

\[
\Gamma\vdash R_k(X) : \{\textsf{PROVEN},\textsf{REFUTED},\textsf{INCONCLUSIVE},\textsf{CONFLICT}\}.
\]

- PROVEN requires every positive and exclusion obligation for k to be independently replayed.
- REFUTED requires a checked counterexample to a necessary condition under the same closed scope; absence of evidence is not refutation.
- INCONCLUSIVE covers missing/unknown/unclosed scope, proof, trust, budget or checker state.
- CONFLICT requires independently supported incompatible positive and negative evidence under the same evidence policy.

No other state is silently coerced to false or true. Only PROVEN may be admitted.

## 3. Relation-specific contracts

### ODC-05-R01 — LOGICAL_ENVIRONMENT_DERIVATION

**Arity:** one source A and one or more generated independent structures B_i. **Direction:** A → B_i, but not an identity transformation of A.

Positive truth condition:
1. A has a valid, unchanged P_A/id_A under baseline anchor Gamma_0.
2. A frozen environment-parameter delta DeltaTheta is independently established and belongs to the anchored environment boundary.
3. Under Gamma_1 = Gamma_0 + DeltaTheta, one or more B_i have independently proven P(B_i)/P_id.
4. The source-core preservation projection proves P_A(Gamma_0)=P_A(Gamma_1); no source CA or category transition occurs.
5. Each B_i is identity-independent from A and from sibling B_j under the relevant exclusive-boundary test.
6. The generation dependency is necessary under the declared finite candidate language and budget, rather than a mere observed correlation.

Exclusions: source transformation/category change is evolution (R02), not derivation; an externally caused B without a necessary environment dependency is not derivation; B cannot be inserted into P(A).

R(S_n) obligations: environment boundary identity; parameter delta and admissible range; source-core preservation; generated-structure identity; generation necessity; source/target independence; non-substitutability; two-way denial/collapse witness; proof dependency closure.

### ODC-05-R02 — LOGICAL_ENVIRONMENT_EVOLUTION

**Arity:** source A and one or more successor independent structures B_i. **Direction:** anchored environment transition A → B_i.

Positive truth condition:
1. A is proven at Gamma_0 with P_A/id_A.
2. A specific environment delta is proven and bound to Gamma_1.
3. A's former P(S) organization is independently shown to reorganize, collapse or break under Gamma_1, and its category/identity state changes (CA_A or a separately typed identity-transition result).
4. B_i independently satisfy their own P(S)/P_id after the transition.
5. B_i do not inherit A's P(S) or P_id; no identity-continuity shortcut is allowed.
6. The transition is necessary under the declared model and evidence scope.

Exclusions: if A's core remains unchanged, classify candidate as derivation R01; if B is merely a state update of the same identity, this relation is not proven.

R(S_n): environment transition boundary; before/after P(S) certificates; source collapse/category-change proof; successor identity proof; no-inheritance proof; necessity; non-substitutability; temporal/scope order; counterfactual denial and dependency closure.

### ODC-05-R03 — LOGICAL_NECESSARY_CAUSAL_POSITION_GENERATION

**Arity:** exactly one cause-position A and one or more effect-position B_i. **Direction:** strict one-way causal-position order.

Positive truth condition:
1. A's P(S) and causal-position establishment are proven first.
2. The complete exclusive logical boundary of A entails generation of B_i under the declared rule profile.
3. No external environment input is a necessary premise for this generation.
4. The order A ≺ B_i is strict; B_i cannot precede A or independently satisfy the same causal-position identity.
5. The generation is irreversible within the declared temporal model.
6. B_i's empirical execution/observation failure does not retroactively negate A's ontological/logical establishment.
7. The generated effect-position is unique within the declared candidate universe, or all equivalent realizations are explicitly quotient-bound.

Exclusions: synchronous mutual necessity without causal order is symbiosis R08; ordinary empirical causation with external necessary conditions is not this relation.

R(S_n): cause identity; precedence; entailment; no-external-environment; irreversibility; effect dependency; non-reverse precedence; uniqueness; empirical-failure non-falsification; denial/collapse; closure.

### ODC-05-R04 — LOGICAL_SET_RELATION

**Arity:** one set-structure A and one or more independently complete child structures A_i.

Positive truth condition:
1. A's P(S) contains a proven set-membership/coverage boundary over the selected child identities.
2. Each A_i has independent P(S)/P_id and is not merely a data fragment or label.
3. The set relation proves the declared coverage and that the relevant set operation necessarily carries the selected children.
4. CA(A_i) entails the corresponding loss/collapse of A's set relation under the declared set semantics.
5. CA(A) does not, without an additional theorem, entail CA(A_i).
6. Child identity and external set relation are distinct typed objects.

Exclusions: simple aggregation without complete child structures; membership labels without coverage; assuming parent-to-child collapse symmetry.

R(S_n): parent coverage boundary; child identity and membership; carry/operation semantics; asymmetric CA implication; non-substitutability; denial/collapse; duplicate/overlap policy; closure.

### ODC-05-R05 — LOGICAL_CORRESPONDING_MAPPING

**Arity:** one abstract/source A and one or more local target structures B_i.

Positive truth condition:
1. A has independently proven P(A)/P_id and remains unchanged.
2. A mapping function is typed and versioned under a fixed application anchor, parameter assignment, precision and limitation standard.
3. Mapping output B_i has independent local P(S)/P_id and is bound to the exact mapping result digest.
4. Mapping is total over its declared source subdomain and has an explicit partial/undefined result outside it; no implicit totality over the open world.
5. Mapping preserves only the declared invariants; it must not silently transfer source identity to B_i.
6. Re-evaluation under changed parameters yields a new scoped mapping result, not mutation of A.

Exclusions: isomorphism requires stronger bidirectional structure preservation (R06); mapping output is not A's identity; unbounded extrapolation is forbidden.

R(S_n): source domain; target local domain; function/parameter semantics; precision and limit contract; invariant preservation; identity independence; coverage/undefined handling; non-substitutability; proof closure.

### ODC-05-R06 — LOGICAL_ISOMORPHISM

**Arity:** at least two independently identified structures. **Symmetry:** yes; the relation is transitive only where the same semantic signature and compatible anchor are maintained.

Positive truth condition:
1. Every participant has independent P(S)/P_id and independent ontology/application boundary.
2. A bijection exists between the declared structural carriers.
3. The bijection preserves and reflects every declared logical form, constraint rule and topology edge (both directions).
4. The semantic basis, ontology boundary and application range remain independent; identity is not merged.
5. Composition of accepted isomorphisms is checked only when anchors, signatures and carrier definitions are compatible.

Exclusions: one-way mapping is insufficient; similarity, equal labels, equal outputs or partial homomorphism is insufficient; isomorphism is not identity.

R(S_n): carrier closure; bijection/inverse; relation preservation and reflection; constraint/topology preservation; anchor compatibility; participant independence; composition/transitivity conditions; counterexample witness; proof closure.

### ODC-05-R07 — LOGICAL_INTERACTION

**Arity:** two or more participants. **Direction:** directed; one-way or two-way.

Positive truth condition:
1. Each participant has independent P(S)/P_id before interaction.
2. A's parameter/state delta is proven and is an admissible input under B's declared input contract.
3. B's transition function consumes that input within B's local self-consistency boundary.
4. B's parameter/output changes and the changed output is independently recomputed.
5. B retains P(S); if the input breaks B's core, interaction is not proven and the boundary-exclusion route must be evaluated separately.
6. For two-way interaction, both directions are separately proven; reciprocity is never inferred from one direction.

Exclusions: co-occurrence without input/output dependency; unauthorized external side effect; core-breaking input; inferred reverse edge.

R(S_n): input/output contract; direction; transition rule; local consistency; before/after identity; state delta; evidence lineage; optional reverse-direction proof; denial/collapse and closure.

### ODC-05-R08 — LOGICAL_SYMBIOSIS

**Arity:** at least two participants. **Temporal form:** synchronous within one anchored logic layer, target and boundary; no causal ordering.

Positive truth condition:
1. Each participant has independently proven identity.
2. Under the same anchor, each participant is necessary for the other's continued existence/valid operation, and the declared sufficiency conditions hold in both directions.
3. Establishment and failure are synchronous under the declared temporal granularity.
4. Neither participant is ordered as cause-position before the other.
5. Outside the anchored scope, each participant may independently exist; this does not contradict scoped symbiosis.

Exclusions: A→B irreversible sequence is R03; mere mutual benefit or interaction is insufficient; differing time anchors cannot establish synchrony.

R(S_n): same-layer/target/boundary; mutual necessity; mutual sufficiency; synchronous generation; synchronous failure; absence of causal order; outside-scope independence; denial/collapse; closure.

### ODC-05-R09 — LOGICAL_FAMILY_STRUCTURE

**Arity:** one shared semantic basis/core and at least two independent family members.

Positive truth condition:
1. A shared semantic basis or lower-level core is independently established.
2. Each member's derivation from the shared basis is proven.
3. Distinct application layers, parameter assignments or endorsement mechanisms explain the necessary differentiation.
4. Each member has independent P(S)/P_id after differentiation.
5. Shared ancestry does not imply identity, equivalence or substitutability.
6. Family membership is scoped to the shared basis/version; changed basis requires revalidation.

Exclusions: similarity without shared proven basis; one structure duplicated under aliases; family label without member independence.

R(S_n): shared basis identity; derivation lineage; differentiation rule; member identity; application/parameter distinctions; non-identity; non-substitutability; scope/version closure.

### ODC-05-R10 — LOGICAL_PARASITIC_CONSTRAINT

**Arity:** controller/source A and constrained participant B. **Direction:** strictly A → B.

Positive truth condition:
1. A and B are independently established structures.
2. B's operating efficacy/stability/real-world effect is constrained by A's core boundary under the declared anchor.
3. A's CA disables B's function/effect under the declared constraint rule.
4. A's CA does not establish B's ontological CA; B may remain an independent existent structure while functionally disabled.
5. B's parameter/function changes do not reciprocally CA A.
6. Direction and non-reciprocity are independently verified.

Exclusions: mutual dependence is symbiosis; ordinary interaction does not imply parasitic constraint; functional disablement must not be mislabeled ontological nonexistence.

R(S_n): independent identities; controlling boundary; function/effect projection; A-CA → B-function-disabled; no A-CA → B-CA inference; no reciprocal B→A collapse; direction; counterfactual and closure.

### ODC-05-R11 — LOGICAL_RECURSION_SELF_REFERENCE_FEEDBACK

**Arity:** one dynamic structure A with an explicitly closed feedback loop.

Positive truth condition:
1. A has independently established P(S)/P_id and a versioned local self-consistency boundary.
2. A's output is bound to a specific feedback input slot of the same A; no alias or external structure substitution is allowed.
3. The feedback input is legal under A's own core constraints and the declared transition semantics.
4. The transition is classified as positive acceleration, negative divergence or dynamic balance using a declared measurable state/order function; the classification cannot be a free-text label.
5. Every transition preserves P(S), or an explicit, separately proved identity transition is emitted; silent identity drift is rejected.
6. M1/M2 invariants, termination/resource bounds and oscillation/divergence policy remain binding.
7. Self-reference is anchored and well-founded under the declared operational semantics; unanchored paradoxical self-reference is not admitted.

Exclusions: arbitrary cyclic graph edges; recursion without state/termination semantics; output-as-input without identity-preserving legal slot; self-reference is not automatically a logical contradiction.

R(S_n): self identity; feedback slot; output/input binding; transition function; local consistency; state/order measure; feedback classification; P(S) preservation; M1/M2; termination/resource bound; cycle/oscillation policy; proof closure.

## 4. Shared R(S_n) derivation protocol (non-circular)

For every relation kind, the relation-specific checker must:
1. Freeze and validate Gamma and independently verified participant P(S)/P_id receipts.
2. Derive participant exclusive boundaries from the P(S) certificates; do not use relation label or relation prose as a premise.
3. Generate candidate relation constraints from the intersection/ordering/parameter boundary of participants.
4. For each candidate c, independently check: denying R collapses the relation and affects the required participant identity/category; denying c collapses R and affects the required participant identity/category; c is non-substitutable; c is not redundant under complete exclusive-boundary coverage.
5. Admit only the minimal complete candidate set as R(S_n) under the declared finite candidate language and budget. If the candidate language is incomplete or the budget is exhausted, return INCONCLUSIVE/SEARCH_INCOMPLETE, never MINIMAL.
6. Bind every obligation to a typed certificate node and transitive dependency closure. Verify exact node output digest, rule identity/version/digest, scope/evidence/rule snapshots and tenant.
7. Independently replay both positive obligations and relation-specific exclusions/counterfactuals.
8. Persist the relation result, R(S_n), checker profile and scope digest immutably; changed participant identity, evidence, rule or anchor invalidates dependent proofs.

## 5. Admission and runtime rules

- No per-operation enumeration of all thirteen relation kinds. The task dependency manifest selects zero or more kinds.
- If no relation dependency is declared, relation evaluation is skipped; this is not an error.
- If a relation kind is selected but its checker/profile is absent or untrusted, result is INCONCLUSIVE and admission is denied.
- A relation kind is marked FORMALIZED only after semantic spec, executable verifier, independent checker, persisted witness schema, proof replay, positive/negative/boundary/adversarial tests and scope invalidation tests all pass.
- The generic `RelationKind` graph vocabulary is not a substitute for any LCSE ecological relation kind.

## 6. Acceptance matrix and subunit state

| Unit | Relation | Formal truth conditions specified | Executable checker | Independent replay | Status |
|---|---|---:|---:|---:|---|
| ODC-05-R01 | Environment derivation | Yes, draft | No | No | SPECIFIED / NOT IMPLEMENTED |
| ODC-05-R02 | Environment evolution | Yes, draft | No | No | SPECIFIED / NOT IMPLEMENTED |
| ODC-05-R03 | Necessary causal-position generation | Yes, draft | No | No | SPECIFIED / NOT IMPLEMENTED |
| ODC-05-R04 | Set relation | Yes, draft | No | No | SPECIFIED / NOT IMPLEMENTED |
| ODC-05-R05 | Corresponding mapping | Yes, draft | No | No | SPECIFIED / NOT IMPLEMENTED |
| ODC-05-R06 | Isomorphism | Yes, draft | No | No | SPECIFIED / NOT IMPLEMENTED |
| ODC-05-R07 | Interaction | Yes, draft | No | No | SPECIFIED / NOT IMPLEMENTED |
| ODC-05-R08 | Symbiosis | Yes, draft | No | No | SPECIFIED / NOT IMPLEMENTED |
| ODC-05-R09 | Family structure | Yes, draft | No | No | SPECIFIED / NOT IMPLEMENTED |
| ODC-05-R10 | Parasitic constraint | Yes, draft | No | No | SPECIFIED / NOT IMPLEMENTED |
| ODC-05-R11 | Recursion/self-reference feedback | Yes, draft | No | No | SPECIFIED / NOT IMPLEMENTED |

This specification is not an acceptance record. The ODC-05 workstream remains OPEN until all eleven rows reach ACCEPTED or a separately documented NOT_REQUIRED_FOR_TASK disposition is explicitly authorized. The requested sequence is to finish all eleven before Stage 1 SCO integration begins.

## 7. Required tests per relation

Each Rxx must have at least: canonical positive witness; one counterexample per necessary condition; missing participant P_id; wrong tenant; stale scope; changed evidence digest; changed rule digest; incomplete candidate language; resource exhaustion; forged proof ref; incorrect R(S_n); redundant constraint; substituted participant; invalid rank/time/precision; replay determinism; serialization roundtrip; proof invalidation after each relevant delta. Relation-specific tests must distinguish it from its nearest taxonomy neighbor (R01/R02, R03/R08, R05/R06, R07/R10, R04/set-vs-composition).

## 8. Engineering sequence

1. R01–R03: environment derivation/evolution and causal-position semantics (reuse the existing first-wave witness/artifact/checker pipeline; do not create a second pipeline).
2. R04: set relation with asymmetric CA law.
3. R05–R06: mapping and isomorphism with explicit partial/bijection semantics.
4. R07–R08: interaction and symbiosis with direction/time disambiguation.
5. R09–R10: family and parasitic constraint with identity/function separation.
6. R11: recursion/self-feedback with explicit state measure, M1/M2, and resource/termination policy.
7. Cross-kind confusion suite and one admission-gate end-to-end test for each accepted kind.
8. Close ODC-05 and only then begin remaining SCO integration work.



## Authoritative implementation-state correction — 2026-12-27 (HEAD 614cfa8)

The acceptance matrix above records the original specification baseline, not the current implementation state. The live branch has since implemented a substantial R01 artifact and verifier path. The current state is:

| Work unit | Current state | Precisely accepted boundary |
|---|---|---|
| ODC-05-R01 | PARTIAL | R01.2 ACCEPTED for typed schema/5 artifact + 12 canonical obligation nodes + proof-reference/witness graph; R01.3 PARTIAL for worker schema/5 validation/canonical-set enforcement; no positive real V6 relation-root replay yet; R01.4/.5 open. |
| ODC-05-R02 | SPECIFIED / NOT IMPLEMENTED | Semantic draft only; no independent relation checker/replay acceptance. |
| ODC-05-R03 | SPECIFIED / NOT IMPLEMENTED | Semantic draft and first-wave obligation shape only; no independent relation checker/replay acceptance. |
| ODC-05-R04 | SPECIFIED / NOT IMPLEMENTED | Semantic draft only. |
| ODC-05-R05 | SPECIFIED / NOT IMPLEMENTED | Corresponding mapping; this is global taxonomy #7, not global #5. |
| ODC-05-R06 | SPECIFIED / NOT IMPLEMENTED | Isomorphism; this is global taxonomy #8, not global #6. |
| ODC-05-R07 | SPECIFIED / NOT IMPLEMENTED | Semantic draft only. |
| ODC-05-R08 | SPECIFIED / NOT IMPLEMENTED | Semantic draft and first-wave obligation shape only; no independent relation checker/replay acceptance. |
| ODC-05-R09 | SPECIFIED / NOT IMPLEMENTED | Semantic draft only. |
| ODC-05-R10 | SPECIFIED / NOT IMPLEMENTED | Semantic draft only. |
| ODC-05-R11 | SPECIFIED / NOT IMPLEMENTED | Semantic draft only. |

Global same-rank relation IDs remain 1–13 as defined in `STRUCTURAL_RELATION_TAXONOMY_AND_PROOF_OBLIGATIONS.md`. Global #5 boundary mutual exclusion and #6 binary opposition are already FORMALIZED only within their declared finite-domain semantics; they are not ODC-05-R05/R06. `LOGICAL_ABSOLUTE_DOMAIN` is a separate independent-rank reserved item.

At HEAD `614cfa8facb3730f0ca2cea8532e0b1ae1d40364e08ccd644696ca73ea47d3ec`, schema/5 R01 `validate_against` enforces the canonical twelve-obligation set. The current V6 integration fixture still uses a legacy schema/4 two-obligation artifact and remains INCONCLUSIVE/fail-closed. Do not infer R01 semantic acceptance from artifact validity, worker schema recognition, CI green, or a trust-profile allowlist. The relation-root gate must continue to require the semantic verifier to return PROVEN for the exact typed artifact and frozen contract, followed by independent certificate replay and admission.

The requested program order remains R01→R11 individually implemented and independently accepted, then all-thirteen global taxonomy/cross-kind acceptance, then formal ODC-05 closeout, then SCO. This addendum is the current status authority over the older baseline matrix above.


## R01 durable-store transport evidence — 2026-12-27

A PostgreSQL integration child gate now covers the typed schema/5 artifact's durable store transport: isolated schema/runtime role, migrations 036–044, put/idempotent duplicate, get-by-content-digest, nested R01 environment-binding hydration, content digest/artifact ref parity, audit-chain integrity, and cross-tenant invisibility. Current CI run [52031260491](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52031260491) passes PostgreSQL 16 (83) and Alpha Compose (83), with all three Python matrices green (996 passed, 7 skipped each).

This is an accepted persistence child gate only. It is not V6 semantic replay, not SATISFIED admission, not SIR handoff, and not R01 parent acceptance. R01.3 remains PARTIAL; R01.4 remains PARTIAL despite its durable-store subgate; R01.5 remains open. Do not change the global relation availability gate on this evidence.


The PostgreSQL durability child gate has additionally verified that direct mutation attempts against both the artifact row and append-only event row are rejected by database triggers, and that cross-tenant reads and writes are denied. Current CI [52031774154](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52031774154) is green (PostgreSQL 16: 83 passed; Alpha Compose: 83 passed; each Python matrix: 996 passed, 7 skipped). This strengthens only the durable-storage boundary; it does not constitute independent V6 relation semantics or R01 parent acceptance.


## Live implementation correction — 2026-12-28 JST

This addendum supersedes earlier status snapshots in this specification where they conflict:

- R01.1: ACCEPTED only for bounded source-task P_id counterfactual target denial replay through the isolated V6 worker.
- R01.2: ACCEPTED only for schema/5 typed artifact and twelve-obligation graph shape/coverage.
- R01.3.1a: ACCEPTED for exact schema/5 obligation input closure (each obligation node consumes exactly its declared proof-reference nodes).
- R01.3 remains OPEN: source-proof semantic role/subject binding, A10-3 per-element counterfactual denial, canonical production schema builder/trusted RuleStore graph, positive relation-root V6 replay and root-level adversarial coverage remain outstanding.
- R01.4 PARTIAL: durable PostgreSQL artifact transport exists; coordinator→admission SATISFIED→authorized SIR handoff is not accepted.
- R01.5 OPEN: full worker/admission/persistence adversarial matrix is not accepted.
- R02–R11 remain individually unimplemented/unaccepted. Global #5 boundary mutual exclusion and #6 binary opposition remain the only two already-formalized same-rank relation kinds, bounded to their declared finite-domain semantics.

**A10-3 clarification:** for every (p_i \in R(S_n)), denial of that exact relation constraint element must independently collapse R and cause at least one participant CA/category-boundary failure. This is distinct from the R01 target-denial proof that denying B_i collapses source A. The current schema/5 `EcologicalRelationConstraintElementProofInput` has only proof-reference fields and does not yet bind a typed element body, participant exclusive-boundary derivation, exact source-proof role/subject, or a per-element counterfactual frame. A generic local-proof PASS receipt or `minimality_proof_ref` label is insufficient.

The next R01 implementation must use a new versioned relation-element proof contract (do not alter schema/5 digest semantics silently), bind each derivation/denial/non-substitution source certificate to its exact element and role, and replay the denial using the existing ProofCertificateV2/V6/P_id infrastructure. Public R01 availability remains `DECLARED_NOT_FORMALIZED`; no admission or SIR handoff may be enabled.


## Live engineering addendum — 2026-12-28 JST

The thirteen source relation forms and the separate logical-absolute-domain boundary are now machine-crosswalked in the existing `EcologicalRelationKind` enum: stable global IDs #1–#14, ODC-05 work-unit IDs R01–R04 for #1–4 and R05–R11 for #7–13, with #5/#6 explicitly having no R-unit and #14 marked as independent-rank/non-same-rank. The canonical persisted key remains `relation_kind.value`; numeric IDs are derived metadata. Tests assert all fourteen entries and the thirteen-versus-special boundary.

At tested HEAD `b090a68f33e9cf27864c168423c35f4fa1120460db4c1359fcab7cfba2c85d06`, CI [52317062819](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52317062819) SUCCESS: Python 3.11/3.12/3.13 each 1015 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose passed.

R01 remains PARTIAL: R01.3.3b.1 bounded canonical DAG assembly is implemented/CI-green; R01.3.3b.2 full twelve-obligation schema/7 builder, R01.3.4 complete relation-root V6 replay, and R01.3.5 PostgreSQL/admission/SIR plus adversarial acceptance remain open. ODC-05 is not closed and SCO has not started.


---

## NORMATIVE PROCESS CORRECTION — 2026-12-29

This historical V0.1 semantic draft remains the relation-specific source contract baseline. Its older process recommendations must be read subject to the newer normative project-control document:

- `00_PROJECT_CONTROL/ODC_05_ENGINEERING_GUARDRAILS_AND_EXECUTION_PLAN_V1.md`

**Hard boundary:** exactly thirteen same-rank ecological relation semantics are formalized as members of one unified bottom meta-logic. They are not thirteen independent middleware engines. Global #5/#6 reuse their existing bounded formalizations. The eleven remaining forms map to ODC-05 R01–R11. The independent-rank `LOGICAL_ABSOLUTE_DOMAIN` (#14) is a reserved logical placeholder, not a same-rank relation and not runtime authority by itself.

A relation judgment is plural, scoped and dynamic. Multiple relations may coexist between participants; a relation may change or disappear as structures evolve. Relation evaluation is on-demand, only when the current structural operation's target, semantics or dependencies require it. Never scan all thirteen relations for every operation and never require one unique relation label.

Per-relation acceptance must use the shared formalization checklist and immediate-freeze rule in the guardrail plan. Once accepted, do not reimplement or reopen absent a demonstrated defect or versioned semantic change. The aggregate thirteen-relation gate verifies registry, shared-kernel compatibility and composition only; it does not repeat individual acceptance.


## 2026-12-29 theory-to-engineering boundary clarification

The ODC-05 relation contract is bounded by a frozen evaluation frame analogous to the P(S) evaluation frame in the source theory:

`F_R = (W_R, L_R, P_R, M_R, ≡_R, A_R)`

The participant/instance domain, relation language, candidate predicates, evaluator, relation identity criterion and admissibility constraints must be frozen for each relation. R(S_n) minimality and completeness are relative to this frame, not global claims about every possible relation instance.

The source theory's A10-3 relation-constraint rule is mandatory: absolute denial of each retained R(S_n) element must independently collapse the relation and independently produce at least one participant's P(S) identity collapse/范畴异化 or a specific category-boundary misalignment/范畴错位. Relation collapse, participant CA and category misalignment are distinct outcomes. The current V2 element input explicitly models participant P_id denial/CA; it does not yet have a separate typed category-misalignment proof branch. Before implementing R02, audit whether its semantics require that branch; if so, extend the shared element/boundary-impact schema once, not a relation-specific duplicate. If not applicable, record the source-grounded reason.

The independent-rank constant structure K_s / `LOGICAL_ABSOLUTE_DOMAIN` (#14) is outside the same-rank sequence. Before its own structural self-proof closes, it is only a logical placeholder; after closure it may serve as a constant external adjudication standard. That self-proof is outside ODC-05 and does not gate same-rank relation formalization or ODC-05 closure. ODC-05 only verifies #14 is excluded from same-rank relation operations. An application may later instantiate the slot as an authority policy, but the placeholder itself does not grant runtime permission or automatic command priority.

Relation evaluation is on-demand, plural and dynamic: multiple same-rank relations may coexist between structures; relations may change when participant P(S), logic-layer anchor, scope, parameter, time, evidence or rule versions change. Do not run a thirteen-way scan for every structural operation. A relation graph task may evaluate relevant candidates only within its declared participant set and frozen evaluation frame.

The generic graph RelationKind vocabulary and the thirteen LCSE ecological relation semantics remain separate taxonomies. The special #14 is a rank boundary, not a fourteenth same-rank relation.


## Witness evidence boundary

Witness payloads are candidate evidence attached to the relation artifact/proof graph, not source-proof attestations. The source proof DAG must still be independently resolved and attested. The relation semantic verifier independently recomputes each witness from the frozen P(S)/P_id projections, relation element bindings, environment binding, scope and evidence. A witness manifest digest in ProofCertificateV2 binds the exact witness set but does not itself prove semantic truth.


## R02 A10-3 participant-impact path resolution — 2027-01-01

The R02 implementation uses the participant identity-collapse (CA) branch of the A10-3 impact requirement. The shared typed element input's schema/3 extension carries `p_id_denial_subject_bindings`; validation requires an exact subject mapping to `ca_participant_refs). For each retained R(S_n) element, the R02 semantic evaluator independently recomputes the denial witness and participant-specific P_ID-denial semantic fact digest, including the counterfactual scope, evidence, object-domain and relation-basis commitments. The corresponding local proof must be V6-attested and bound to that exact fact.

The source's categorical alienation is separately proved by `R02_SOURCE_CATEGORICAL_ALIENATION`; it does not substitute for the per-element A10-3 participant-impact proof. For R02, the typed CA path is therefore the selected and sufficient impact branch. A separate category-boundary-misalignment branch is not added to R02 merely as a duplicate alternative. If another relation later requires that alternative, extend the shared element/boundary schema once and reuse it across relations rather than introducing a relation-specific proof subsystem.
