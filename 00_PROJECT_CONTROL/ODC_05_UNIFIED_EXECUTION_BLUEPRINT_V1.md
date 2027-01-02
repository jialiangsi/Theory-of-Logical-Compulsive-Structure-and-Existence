

## 11. R01 freeze record — 2026-12-30 (M0 CLOSED)

The shared resource-budget item is covered by the canonical finite-rule owner and the latest all-green CI: `tests/nextgen/test_finite_rule_v2.py::test_finite_rule_v2_resource_exhaustion_is_unknown_not_false` and `::test_finite_rule_v2_field_budget_is_bounded_and_inconclusive`. This is shared kernel evidence, not a relation-specific checker. The complete frozen R01 matrix is composed from the R01 semantic adversarial tests enumerated in §10, shared source-attestation revocation tests, shared proof-revalidation invalidation/signature/scope/expiry tests, and the finite-rule budget tests above.

**R01 is ACCEPTED / FROZEN.** Public availability remains `FORMALIZED`. Freeze evidence: 13/13 local role/subject source proofs V6 PASS and attested; same schema/8 semantic recomputation PROVEN; exact root V6 PASS; same artifact PostgreSQL write/readback and integrity parity; default Coordinator/Admission SATISFIED with full pinned profile; replay task/receipt/new-proof durable readback; exact semantic digest/graph gate binding; adversarial/invalidation matrix coverage; CI [52786720855](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52786720855) 5/5 green. No accepted child gate is to be rerun absent a named regression.

### M2 activation — R02 only

R02 is now the sole active relation unit. Its source-theory positive condition is: A is independently proven at Γ0; a specific environment delta is bound to Γ1; A's former P(S) organization is independently proven to reorganize/collapse/break and its category/identity changes; successor B_i each have independent P(S)/P_id; B_i do not inherit A's identity; and the transition is necessary within the declared model/evidence scope. If A's P(S) core remains unchanged, it is R01 derivation; if B is merely a state update of the same identity, R02 is not proven.

R02's finite R(S_n) obligations: environment transition boundary; before/after P(S) certificates; source collapse/category-change proof; successor identity proof; no-inheritance proof; necessity; non-substitutability; temporal/scope order; counterfactual denial; dependency closure. Derive these only from the participants' independently established exclusive P(S) boundaries and inter-structure boundary; do not decompose the relation name. Preserve R01 schema/8 and all R01 frozen evidence. Implement only R02 typed input/predicate/witness deltas in canonical owners; reuse the same ProofCertificateV2/V6/PG/coordinator/admission/SIR path. No R02 code may change the frozen R01 contract or its accepted digests.

**R02 finite acceptance predicate:** distinguish source identity/category evolution from R01 source-core preservation; prove successor identities independently and prove non-inheritance; require necessity under one anchored Γ0→Γ1 transition; reject same-identity state updates; return UNKNOWN/INCONCLUSIVE for missing before/after identity evidence, incomplete candidate language, unsupported scope or budget exhaustion; preserve shared A10-3/R(S_n), source-attestation and V6 closure. Next step: audit only the canonical R02 input/evaluator/artifact owners and their tests, freeze the typed R02 contract before code changes.


## 10. Live engineering checkpoint — 2026-12-30 16:00Z (supersedes stale §5/§9 status)

- Repository API `pushed_at`: `2026-12-30T16:00:42Z`; branch `research/r01-current-recovery-2026-12-29`; HEAD `697bd240e00446b23874fa8543a0484159088b2b7f6e876b48aab65ba8ed2040`.
- Latest CI [52786720855](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52786720855): SUCCESS, 5/5 jobs (Python 3.11/3.12/3.13, PostgreSQL 16, Alpha acceptance/Compose).
- R01 public semantic availability is now `FORMALIZED`. The positive PostgreSQL coordinator test uses the unmodified Coordinator and real AdmissionGate, with the same complete `state["pinned_profile"]` object as the V6 worker; the previous staged monkeypatch is removed.
- On the same schema/8 artifact, Coordinator/Admission returns `SATISFIED`, a 64-character semantic proof digest, all replay tasks PASS, and durable plan/task/receipt/new-proof readback plus replay/bundle/local-scope/artifact store integrity pass. The exact semantic digest and relation graph binding pass `OpenDomainSIRBuilder._validate_relation_gate_binding`.
- Shared protocol application tests separately exercise trusted positive `SATISFIED/TRUE → SIR → protocol` and fail-closed FALSE/UNKNOWN/CONFLICT/INCONCLUSIVE paths. Treat this as software integration evidence, not a claim of production deployment.
- Previously accepted R01 gates remain frozen: 13/13 role/subject source proofs; same schema/8 semantic recomputation PROVEN; exact full-root V6 replay; same-artifact PostgreSQL artifact roundtrip. Never rebuild these absent a concrete regression.

### R01 adversarial matrix evidence and one remaining coverage check
R01 semantic tests cover environment-parameter proof tampering, counterfactual witness digest tampering, UNKNOWN/CONFLICT, scope-anchor drift, denial evidence outside snapshot, root-certificate/recomputed-relation mismatch, exact obligation/ref coverage, unbound direct attestation, missing non-alienation, wrong-element minimality, missing non-substitutability, and wrong-side/missing target-independence witnesses. Source-attestation tests cover revoked identity receipts/attestations. Shared proof-revalidation tests cover revoked-evidence invalidation, preserved history, receipt signature/scope/expiry, and atomic/idempotent store behavior. The exact canonical shared V6/finite-rule resource-budget-exhaustion acceptance case still must be located and recorded; do not invent a relation-specific duplicate if an existing shared test owns it. R01 is therefore FORMALIZED and Coordinator/Admission accepted, but parent freeze remains pending this one finite matrix-coverage check.

### Bounded M1 shared-kernel readiness audit (one pass; no speculative refactor)
| Capability | Existing canonical owner | Result for R02+ |
|---|---|---|
| Taxonomy/identity | `relation_semantics.py`, `EcologicalRelationKind` | Reuse; R01 and bounded #5/#6 registered. |
| Participant P(S)/P_id and signed receipts | Existing identity projector, receipt and attestation providers | Reuse unchanged. |
| Relation/R(S_n) typed inputs | `EcologicalRelationProofInputs` and precondition resolver | Partial: R01/R02/R03/R08 first-wave fields exist; R04/R05–R07/R09–R11 need relation-local typed contracts. Enum presence is not implementation. |
| Semantic evaluation | `ecological_relation_semantics.py` | R01 and bounded #5/#6 only; implement R02–R11 predicates in this owner. |
| Artifact/proof graph | `ecological_relation_replay.py`, schema/8 | R01 schema/8 is specialized. Compare actual R02 typed contract to schema/8 before choosing compatibility extension vs one shared versioned discriminated relation-artifact contract with R01 schema/8 reader. Never create one schema per relation. |
| Source closure/V6 | Existing attestation/provider/replay service and isolated V6 worker | Reuse unchanged. |
| Durable persistence | Existing PostgreSQL relation artifact store/migrations | Reuse unchanged. |
| Coordinator/admission/SIR | Existing coordinator, AdmissionGate, SIR/RuleProtocol | Reuse unchanged. |
| Status/invalidation/budget | Existing snapshots, revalidation planner, signed receipts and shared resource bounds | Reuse; relation plugins declare dependencies, not invalidation engines. |

M1 conclusion: shared infrastructure is sufficient; missing work is relation-specific typed inputs/predicates/witnesses in canonical owners, not a new middleware layer. No speculative abstraction is justified. Defer schema compatibility decision until R02's finite contract is frozen. Known R08 mismatch: theory requires arity ≥2 while current resolver/proof-ref tuple is exact-two; correct the shared representation only when R08 is active.

**Next single predicate:** locate and record the existing shared V6/finite-rule resource-budget-exhaustion test. If none exists, add exactly one shared-worker resource-bound test in its canonical existing owner. Run focused test and required CI, freeze R01 immediately, then start R02. No other R01 work is authorized.
# ODC-05 Unified Relation Semantics — Engineering Execution Blueprint

- Status: **NORMATIVE ODC-05 EXECUTION CONTROL**
- Version: 1.0.0
- Updated: 2026-12-30
- Applies to: ODC-05 only
- Primary control: `ODC_05_ENGINEERING_GUARDRAILS_AND_EXECUTION_PLAN_V1.md`
- Ownership/traceability: `ODC_05_ENGINEERING_UNIT_REGISTRY_V1.md`
- Theory contract: `01_THEORY_AND_COMPUTATION/ODC_05_ELEVEN_RELATION_FORMAL_SEMANTICS_V0_1.md`
- Current recovery branch: `research/r01-current-recovery-2026-12-29`
- Last code/test baseline audited for this plan: `0ae9cd02894dd1f6939c3cbb1e08b5d510568837f8bb2cfe952fdacbb226148e`
- Latest observed CI: run `52749164545`, failed in PostgreSQL 16 and Alpha Compose on the R01 coordinator/admission/SIR integration test; Python 3.11/3.12/3.13 passed.

This document is the operational continuation plan. If any historical checkpoint, status note, speculative implementation note or older next-step list conflicts with this document or the current guardrail plan, the current live branch facts and the newest normative control addenda prevail.

---

## 0. Mandatory resume protocol — execute before any ODC-05 work

At every new ODC-05 session:

1. Read this document, the current Guardrails plan, the Unit Registry, and `00_PROJECT_CONTROL/PROJECT_STATUS.md` before coding.
2. Query GitHub repository API `pushed_at`, the exact active branch HEAD, the latest commits, and latest Actions runs. Do not trust a remembered SHA or the default `main` branch.
3. Confirm that the active branch remains `research/r01-current-recovery-2026-12-29`, or explicitly record the newer authorized ODC-05 branch if the project owner has changed it. Do not switch to `main` by assumption and do not merge divergent branches without an explicit graph/ownership analysis.
4. Read the latest CI failure logs before selecting a task. Reuse accepted evidence by its exact commit, artifact digest, bundle digest and CI reference.
5. Search the canonical code-owner registry before creating or modifying a module/test. Extend the owner; do not duplicate it.
6. Select exactly one currently open milestone from §5. Do not reopen a frozen unit absent a named regression/security/invalidation defect or versioned semantic change.
7. State the one finite acceptance predicate that the change is intended to close. If no such predicate exists, stop; it is not an ODC-05 task.

Repository boundary: only `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence` is authorized. Do not read, cite, or operate on the user's other repositories. Open-domain application closure is complete and out of scope; do not restart it.

## 1. Non-negotiable technical objective

ODC-05 formalizes exactly thirteen same-rank ecological relation semantics **inside one unified LCSE bottom meta-logic**. They are not thirteen independent middleware products or parallel relation engines.

The target dependency chain is:

`LCSE ontology/formal theory`
→ `logical-compulsion structural reduction`
→ `P(S), P_id, R, R(S_n), rank/scope/category boundaries`
→ **one shared relation-semantic kernel and versioned contract registry**
→ on-demand relation judgments
→ NMind / ThinkGraph / Event integration as required by the operation
→ SIR / RuleProtocol governed execution.

One shared kernel and one shared proof/execution path must own:
- canonical ecological relation taxonomy and stable global IDs;
- independently established participant P(S), P_id receipts/projections;
- relation identity R and relation constraints R(S_n), with strict type separation;
- scope/rank/time/parameter/evidence/rule/contract/checker/resource anchors;
- relation status and dependency-directed invalidation;
- compositional proof graph and typed source references;
- ProofCertificateV2, isolated V6 independent replay and trust closure;
- immutable PostgreSQL artifact persistence and digest readback;
- coordinator, AdmissionGate and authorized SIR/RuleProtocol handoff.

Each relation may add only its own finite semantic predicate, typed inputs/obligations, witness facts and distinguishing positive/negative fixtures. Shared proof, storage, replay, trust, orchestration, admission and protocol machinery is reused.

**Forbidden:** relation-specific proof engines, stores, replay workers, V6 workers, coordinators, admission gates, middleware pipelines, duplicated generic test harnesses, or a new global ontology scan.

Generic graph `RelationKind`, the thirteen ecological relation semantics and `R(S_n)` are distinct vocabularies/layers. A graph edge or label never proves an ecological relation.

## 2. Stable taxonomy and work-unit crosswalk

| Global ID | Canonical same-rank relation | ODC unit | Required semantic discriminator |
|---:|---|---|---|
| 1 | LOGICAL_ENVIRONMENT_DERIVATION | R01 | Environment delta generates independent target(s), while source P(S) core remains unchanged. |
| 2 | LOGICAL_ENVIRONMENT_EVOLUTION | R02 | Anchored environment transition reorganizes/collapses/changes the source identity/category; successor(s) have independent P(S)/P_id and do not inherit source identity. |
| 3 | LOGICAL_NECESSARY_CAUSAL_POSITION_GENERATION | R03 | Strict one-way irreversible causal-position order; no external environment input is a necessary premise; not synchronous mutual necessity. |
| 4 | LOGICAL_SET_RELATION | R04 | Set/coverage relation among independently complete child structures; child CA impacts set relation, but parent CA does not automatically imply child CA. |
| 5 | LOGICAL_BOUNDARY_MUTUAL_EXCLUSION | Existing bounded implementation | Reuse the already accepted finite-domain semantics; do not create R05. |
| 6 | LOGICAL_BINARY_OPPOSITION | Existing bounded implementation | Reuse the already accepted finite-domain semantics; do not create R06. |
| 7 | LOGICAL_CORRESPONDING_MAPPING | R05 | Typed/versioned mapping over a declared source subdomain, with explicit undefined behavior outside it and no identity transfer. |
| 8 | LOGICAL_ISOMORPHISM | R06 | Bijection plus bidirectional preservation/reflection of declared logical form, constraints and topology; not identity. |
| 9 | LOGICAL_INTERACTION | R07 | A's proven state/parameter delta is consumed as an admissible input by B and causes an independently recomputed B transition; reverse direction is separately proven. |
| 10 | LOGICAL_SYMBIOSIS | R08 | At least two participants, mutual necessity and sufficiency under one anchor, synchronous establishment/failure, no causal ordering. |
| 11 | LOGICAL_FAMILY_STRUCTURE | R09 | Proven shared semantic basis plus necessary differentiation; members retain independent P(S)/P_id and non-substitutability. |
| 12 | LOGICAL_PARASITIC_CONSTRAINT | R10 | Strict A→B functional/effect constraint; A's CA may disable B's function but does not prove B's ontological CA; no reciprocal collapse. |
| 13 | LOGICAL_RECURSION_SELF_REFERENCE_FEEDBACK | R11 | A's output returns to A's own typed legal input slot; feedback transition is measured, P(S)/M1/M2-safe and bounded. |

R01–R11 are engineering work-unit names, not global taxonomy IDs. Global #5/#6 are part of the thirteen-kind aggregate but are already bounded-formalized and must be reused. `LOGICAL_ABSOLUTE_DOMAIN` (#14) is an independent-rank reserved boundary, not a fourteenth same-rank relation, not an ODC-05 work unit, and not a closure gate. It grants no automatic runtime authority.

## 3. Shared semantic and proof contract

### 3.1 Non-circular relation evaluation

For every candidate relation:

1. Freeze anchor `Γ`: logic layer/rank, semantic and category boundaries, precision/limiting standard, object/participant domains, time/order, parameters/ranges, evidence snapshot/provenance/revocation, rules, relation contract/checker versions and resource budget.
2. Establish each participant's P(S) and P_id independently, with authenticated identity receipts/projections.
3. Identify R as a separate relation object.
4. Derive candidate R(S_n) only from participants' exclusive P(S) boundaries and the inter-structure boundary. Never derive R(S_n) by decomposing the relation name or prose definition.
5. For each retained R(S_n) element, prove its boundary source, semantic role, subject, dependency, exact denial consequence, non-substitutability and non-redundancy within the frozen finite candidate language.
6. Apply A10-3 as specified by the source theory: denial of the exact element must collapse the relation and independently produce the applicable participant P(S)/P_id CA or typed category-boundary misalignment. Relation collapse and participant identity/category impact are distinct findings. A missing impact proof is not PASS. If a particular impact branch is not applicable, record a source-grounded reason.
7. Bind all facts to typed certificate nodes, exact inputs, rules/version/digests, scope/evidence snapshots, tenant and transitive source-attestation closure.
8. Independently recompute semantic facts and replay the exact root proof with V6.

### 3.2 Status semantics

Use the shared status model:
- `PROVEN`: all required positive and exclusion obligations are independently replayed under the exact anchor.
- `REFUTED`: a verified counterexample disproves a necessary condition in the same closed local scope.
- `UNKNOWN/INCONCLUSIVE`: missing evidence, incomplete closure, unsupported scope, checker/trust failure or resource exhaustion.
- `CONFLICT`: independently authenticated incompatible evidence under the same evidence policy.
- `OUT_OF_SCOPE`: relation is not required/applicable to this operation; not a negative truth claim.

Only PROVEN can satisfy a required relation predicate. Never coerce UNKNOWN to FALSE. Do not force one unique relation per participant pair. Multiple relations may coexist and evolve. Evaluate only relations required by the current structural operation.

### 3.3 Finite completion, not exhaustive ontology research

Every relation contract freezes a finite `F_R=(W_R,L_R,P_R,M_R,≡_R,A_R)`: declared participants/instance domain, typed finite candidate language, predicates/constraint vocabulary, evaluator/checker versions, equivalence criterion, admissibility/scope/evidence/parameter/resource limits. Minimality and completeness claims are relative to this frame, never global claims about all future relations or evidence.

## 4. Code ownership — one owner per responsibility

Use the existing canonical owners recorded in the Unit Registry:
- `relation_semantics.py`: taxonomy, typed preconditions, relation constraints and R(S_n) input contracts.
- `ecological_relation_semantics.py`: relation-specific evaluator, denial and witness recomputation.
- `ecological_relation_replay.py`: one relation artifact/proof graph/root builder and validation.
- `ecological_proof_reference_attestations.py`: typed source-attestation records.
- `ecological_proof_reference_provider.py`: source DAG resolution and attestation closure.
- `ecological_relation_replay_service.py`: orchestration through existing V6.
- `ecological_relation_admission.py`: one relation-to-operation gate.
- `ecological_relation_admission_coordinator.py`: one shared coordinator/handoff path.
- `postgres_ecological_relation_proof_artifact_store.py`: one immutable relation artifact store.
- existing ProofCertificateV2/V6, finite-rule, RuleStore, tenant/RLS, replay-bundle, SIR and RuleProtocol owners remain shared infrastructure.

A relation plug-in must not own any of the shared services above. Existing test owners are extended rather than copied. A new file is justified only where the semantic fixture is genuinely distinct and no current owner can hold it without obscuring ownership; record that justification in the registry.

## 5. Execution sequence — no parallel relation streams

### Milestone M0 — finish and freeze R01 (current)

Accepted and frozen subgates:
- 13/13 local R01 role/subject source proofs independently V6 PASS and source-attested;
- same schema/8 artifact semantic recomputation PROVEN;
- same schema/8 root bundle full-root V6 PASS;
- same schema/8 artifact PostgreSQL put/get-by-digest/readback and integrity parity.

These four gates are not reopened or repeated absent concrete regression evidence.

Only remaining R01 gates:
1. Fix the trust-profile wiring so AdmissionGate validates the exact complete pinned trust profile used by the V6 worker/source proof path. Current test passes a legacy partially constructed `state["profile"]` to AdmissionGate, while the root source replay uses `state["pinned_profile"]`; the former does not cover schema/8 obligations. The latest failure is `INCONCLUSIVE / ECOLOGICAL_ADMISSION_V6_PROOF_SOURCE_CLOSURE_INVALID`. Add an explicit same-profile/configuration consistency assertion and expose the underlying profile rejection detail. Do not weaken trust validation or broaden trust roots to force a pass.
2. Remove the staged monkeypatch that temporarily advertises R01 as FORMALIZED for the final acceptance assertion. Keep preflight/candidate testing explicitly separate from public formalization. The public availability transition must be driven by the actual accepted finite gate, not by test substitution.
3. On the exact same schema/8 artifact and bundle digest, verify durable replay plan/task/receipt/new-proof readback and integrity, Coordinator relation PROVEN, real Admission SATISFIED and trusted SIR handoff through the default path.
4. Freeze and run the already-defined R01 adversarial/invalidation matrix. Do not expand it without a named source-theory obligation or concrete defect.
5. Freeze R01 immediately: record contract/checker/fixture versions, artifact/root/bundle digests, proof graph, PG readback, Coordinator/Admission/SIR receipts, adversarial results, commit and CI. Set registry status FROZEN/ACCEPTED and public availability FORMALIZED only after all gates pass.

Single-test-first order: run only `test_postgres_r01_coordinator_proves_relation_and_authorizes_sir_handoff`; if it passes, run the PostgreSQL integration suite and the Alpha Compose acceptance job, then the complete required CI matrix. If it fails, diagnose the first failed layer from structured diagnostics; do not rerun accepted R01 subgates.

### Milestone M1 — shared-kernel contract readiness (one bounded gate before R02)

Before implementing R02, perform one finite architecture audit of the existing shared owners against the eleven relation contracts. This is not a new architecture project and must not delay R01 closure.

Audit only these common capabilities:
- typed participant identity and role/cardinality;
- relation object and R(S_n) separation;
- shared anchor/snapshot and invalidation;
- relation-specific obligation/witness representation;
- proof-reference and source-attestation closure;
- independent semantic recomputation and V6 replay;
- immutable artifact persistence/readback;
- coordinator/admission/SIR contract;
- bounded status and resource handling.

Output one short gap matrix: existing/reusable, missing shared capability, owning module, first relation that needs it, finite acceptance test. Implement a shared abstraction only if at least two relation contracts need it or the shared kernel contract itself requires it. A capability needed by one relation remains a narrowly scoped plug-in in the existing owner. Do not generalize speculatively.

**Artifact schema policy:** do not pre-commit to schema/9 or any other version solely because R01 schema/8 is specialized. First compare the actual schema/8 type/validator with the R02+ common requirements. If schema/8 can carry relation-discriminated typed bindings without weakening R01 validation, extend compatibly. If it cannot, define one versioned generic relation-artifact contract once, with an explicit R01 schema/8 compatibility reader and migration/compatibility tests. Make this decision in M1 with evidence; never create one schema per relation.

### Milestone M2 — implement R02 through R11 sequentially

Strict order: R02 → R03 → R04 → R05 → R06 → R07 → R08 → R09 → R10 → R11. Do not start the next unit until the current unit is accepted and frozen.

For each unit, use the exact bounded work packet:
1. **Semantic delta (one pass):** read the relevant source-theory passage and the canonical eleven-relation contract. Record the positive truth condition, the nearest two confusable relations, and exclusions. Do not re-summarize the whole theory.
2. **Reuse audit (one pass):** inspect only the registry owners, existing relation input/evaluator paths, migration/schema and owning tests. Mark each needed item as reuse / extend / absent. No broad repository archaeology after this matrix is complete unless a concrete dependency is discovered.
3. **Freeze contract:** set arity/cardinality, participant roles, directionality/symmetry, anchor, typed R(S_n), exact obligations, A10-3 impact branch, positive/negative/nearest-neighbor fixtures, finite candidate language/budget and completion predicate before coding.
4. **Implement delta only:** add/extend relation-specific typed inputs and semantic predicate in the canonical shared owners. Do not implement proof graph, worker, store, coordinator, admission or handoff again.
5. **Conformance:** add only relation-specific positive, decisive negative and nearest-neighbor distinction cases plus applicable coexistence/invalidation case. Common trust/tamper/RLS/V6 tests are parameterized/reused through existing shared harnesses, not copied per relation.
6. **End-to-end:** pass the same artifact/proof digest through existing source closure, V6, PostgreSQL, coordinator/admission and SIR only to the extent required by the frozen ODC acceptance contract.
7. **Accept and freeze:** focused test → relevant full Python matrix → PostgreSQL integration → Alpha acceptance → CI. Record exact evidence and mark ACCEPTED/FROZEN. Immediately begin the next unit.

The semantic contract document V0.1 is a draft, not acceptance. Implement its relation-specific clauses; do not reinterpret it into a new independent system.

### Milestone M3 — thirteen-relation aggregate consistency gate

After R01–R11 and reused #5/#6 are individually frozen, run one aggregate gate only:
- exactly thirteen canonical same-rank IDs and correct R-unit crosswalk;
- all eleven new contracts invoke the same kernel interfaces;
- #5/#6 reuse their accepted bounded implementation;
- no duplicate proof/store/worker/coordinator/admission path;
- plural coexistence, scoped conflict, temporal transition and dependency invalidation compose;
- UNKNOWN/INCONCLUSIVE/OUT_OF_SCOPE semantics remain fail-closed and non-coercive;
- #14 is excluded from same-rank computation and does not grant runtime authority;
- shared integration and CI pass.

Do not rerun each relation's full implementation suite in this aggregate gate. Use frozen evidence and targeted composition tests.

### Milestone M4 — ODC-05 closure

Publish a release manifest mapping each global relation ID to its contract/checker version, canonical owner, tests, accepted proof/artifact digests, V6 result, durable readback, admission/handoff status, CI evidence and known limits. Mark ODC-05 closed only when M3 and the release manifest pass. SCO remains outside this plan and cannot be used to expand ODC-05.

## 6. Anti-loop execution controls — mandatory

### 6.1 One work packet, one completion predicate

Before a code change, the work packet must state:
- current relation/unit and its one open acceptance predicate;
- accepted evidence that must not be repeated;
- exact owning modules/tests to change;
- exact test command(s) and expected output;
- explicit stop condition and next unit after success.

No change without a named acceptance obligation. No unrelated cleanup/refactor while a relation is open.

### 6.2 Milestone commits, not fragmented exploration

Group changes into coherent milestones: contract freeze, semantic implementation, focused conformance, integrated acceptance, freeze record. A small corrective commit is allowed for a demonstrated failure; speculative micro-commits are not. After each milestone, evaluate whether the single completion predicate is met.

### 6.3 Failure triage by layer

Classify a failure before changing code:
1. relation semantic predicate;
2. participant P(S)/P_id or R(S_n) input;
3. source proof/attestation closure;
4. independent V6 replay/trust profile;
5. persistence/readback/integrity;
6. coordinator/admission;
7. SIR/RuleProtocol handoff;
8. test harness/fixture mismatch.

Fix the earliest proven failing layer only. Do not alter already passing lower layers. Do not relax security or semantic obligations to make CI green.

### 6.4 Reopen policy

A frozen unit can be reopened only with a written defect record containing reproduction, affected accepted digest(s), violated contract, impact and a finite regression test. Otherwise it remains frozen. New theory content requires a versioned semantic change request, not an untracked implementation extension.

### 6.5 No-progress stop

If two consecutive focused iterations do not move the same finite acceptance predicate, stop implementation and perform a root-cause review of the owning interface and fixture. Do not add new proof obligations or create another harness to escape the failure.

## 7. Relation-specific guardrails that prevent semantic drift

- R01 vs R02: source P(S) core preservation means derivation; source core/category reorganization or collapse under an anchored environment transition means evolution. Do not mix their denial certificates.
- R03 vs R08: strict one-way irreversible causal-position order without an external necessary environment input means R03; synchronous mutual necessity/sufficiency without causal ordering means R08.
- R04: child identities are independently complete; child CA can collapse the set relation, but parent CA does not automatically collapse child identities.
- R05 vs R06: mapping is scoped, typed and may be partial outside its declared source domain; isomorphism requires a bijection and bidirectional preservation/reflection. Neither merges identity.
- R07: one direction does not prove reciprocal interaction; each direction needs its own typed input/output proof.
- R08: arity is **at least two**, not exactly two. The current code's exact-two resolver/ref tuple is a known contract mismatch to correct when R08 begins, not a reason to distort the theory.
- R09: common ancestry/basis does not establish member identity or substitutability.
- R10: functional/effect disablement is not ontological nonexistence; prove direction and non-reciprocity.
- R11: feedback must bind A's output to A's own legal typed input slot and preserve P(S), M1/M2 and declared termination/resource policy.

## 8. Known documentation and code mismatches to reconcile

1. The Guardrails §9 phase label currently says `R07–R11`, while its parenthetical maps work units R05–R11 to global #7–#13. Correct the phase label to R05–R11 in the authoritative addendum; do not alter taxonomy IDs.
2. R08 source contract says arity ≥2, while the current precondition resolver and mutual-necessity proof-reference tuple constrain exactly two. Correct the shared typed input/validation representation when R08 is the active unit; do not build a separate R08 engine.
3. Existing `EcologicalRelationProofInputs`/precondition resolver have only partial first-wave coverage; the existence of enum entries or typed fields does not mean an evaluator is implemented. R02/R03/R08 partial inputs are not accepted relation semantics; R04/R05–R07/R09–R11 require a scoped audit when each becomes active.
4. The R01 schema/8 artifact contains R01-specific environment binding/witness semantics. It is accepted for R01. Do not refactor it during R01 closeout. M1 decides the minimum compatible common representation needed for R02+; do not assume a new schema version before inspecting actual compatibility.
5. The current test uses a staged monkeypatch to advertise R01 as FORMALIZED and an AdmissionGate trust profile different from the full pinned worker profile. These are acceptance-path defects, not reasons to reopen accepted R01 proofs.

## 9. Current audited baseline and immediate continuation

At plan synchronization time:
- Repository API `pushed_at`: `2026-12-30T12:23:09Z`.
- Active branch: `research/r01-current-recovery-2026-12-29`.
- Code HEAD: `0ae9cd02894dd1f6939c3cbb1e08b5d510568837f8bb2cfe952fdacbb226148e`.
- Latest CI run: `52749164545`, workflow run 4777, failure.
- Python 3.11/3.12/3.13 passed.
- PostgreSQL 16 and Alpha Compose failed. Alpha log confirms `test_postgres_r01_coordinator_proves_relation_and_authorizes_sir_handoff` returns `INCONCLUSIVE` with `ECOLOGICAL_ADMISSION_V6_PROOF_SOURCE_CLOSURE_INVALID`; PG job reports the same failing test.
- The AdmissionGate in the PG coordinator fixture receives `state["profile"]`, a manually constructed partial legacy profile; root/source replay uses the complete `state["pinned_profile"]`. The complete profile is built from the full schema/8 trust profile and verifies the hydrated bundle; AdmissionGate's profile cannot verify all schema/8 artifact obligations. This is a concrete test/runtime configuration mismatch established by code comparison and CI failure; the correction is not yet implemented or verified.
- The test's `_StagedAdmissionGate` monkeypatch temporarily changes R01 availability to FORMALIZED. It is not valid public formalization evidence and must be removed from the final acceptance path.
- Four R01 accepted subgates listed in M0 remain frozen. No R02–R11 implementation has been accepted or started.

**Historical note (superseded 2026-12-31):** the preceding R01 AdmissionGate checklist was completed and R01 is ACCEPTED/FROZEN. It is not an active task and must not be repeated.

**Current immediate task:** implement the shared schema/9 discriminated relation artifact envelope and generic witness manifest V2 in the existing artifact owner, adding only the R02 typed binding variant. Preserve the R01 schema/8 reader and digests unchanged. Then wire the existing V6 → PostgreSQL → Coordinator → AdmissionGate → SIR path for R02.

## 10. Session completion record

Every ODC-05 work session must append a short record to the Unit Registry/Project Status with:
- date/time and branch HEAD before/after;
- exact files changed;
- acceptance predicate addressed;
- focused/full tests and CI run;
- accepted/rejected evidence;
- next single task.

This blueprint must be read at the start of every future ODC-05 engineering session.

## 12. R02 schema/9 contract freeze — 2026-12-31

The full field-level design and acceptance contract is frozen in [ODC_05_R02_SCHEMA9_TYPED_ARTIFACT_CONTRACT_V1.md](ODC_05_R02_SCHEMA9_TYPED_ARTIFACT_CONTRACT_V1.md). This supersedes the prior open question about whether to extend schema/8: **preserve schema/8 immutably for frozen R01; introduce one shared schema/9 discriminated relation artifact envelope in the existing artifact owner; add only the R02 typed semantic-binding variant now.** The shared obligation-witness manifest is generalized/versioned for schema/9; schema/8 R01 coverage remains unchanged. R02 input→precondition→constraint must preserve the typed Γ0→Γ1 transition frame. Proof refs remain single-source in obligation bindings; typed semantic binding commits to the frame/digests. This is a contract/design freeze only; no R02 evaluator or schema/9 code implementation is claimed at this checkpoint.


## 13. Live authority checkpoint — 2026-12-31

- Latest verified API pushed_at: `2026-12-30T18:32:17Z`.
- Active branch: `research/r01-current-recovery-2026-12-29`.
- HEAD: `a8982903818a99d17342909e82b9e688822304f218c50c3ad30fa230340e2258`.
- Latest CI: [52813861961](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52813861961), SUCCESS 5/5: Python 3.11/3.12/3.13, PostgreSQL 16, Alpha Compose.
- R01: ACCEPTED/FROZEN. No further R01 implementation or replay unless a reproducible regression is found.
- M1 bounded shared-kernel audit: COMPLETE. Schema/9 decision made: one shared discriminated relation artifact envelope; generic versioned witness manifest; R01 schema/8 remains immutable.
- R02: ACTIVE. Typed precondition transition frame V2 is implemented in the existing relation-semantics owner. It explicitly maps source/successors, environment boundary, source-before identity digest, source transition result digest, transition order digest/proof, successor identity projections, and each successor's non-inheritance/necessity proof refs. R02 obligation kinds now include TRANSITION_NECESSITY and TRANSITION_ORDERED. The frame is carried through inputs → precondition result → constraint and committed into the assignment digest. Exact subject mapping and proof-reference collision checks are enforced.
- R02 remains NOT ACCEPTED: schema/9 artifact envelope, generic manifest V2, serialization/hydration, R02 semantic evaluator, temporal P_ID baseline admission verification, and end-to-end V6/PG/Coordinator/Admission/SIR acceptance are still open.
- Temporal identity rule: source A's P_ID evidence is the historical Γ0 identity; successor B_i P_ID evidence is independently established at Γ1. Reuse existing role-bound P_ID attestations with nested baseline `source_scope_snapshot` and `source_evidence_snapshot`; do not create a new P_ID engine/store. Admission must verify source against that nested baseline and successors against the expanded/current scope.
- Next task is schema/9 shared artifact contract implementation in `ecological_relation_replay.py` and its existing store/replay owners. Do not activate R03 until R02 is fully accepted and frozen.


## 14. R02 live implementation checkpoint — 2026-12-31 20:29Z

The active branch now contains the generic obligation-witness manifest V2 component in the existing relation artifact owner. It binds relation identity/kind, scope/evidence/rule snapshots, relation-constraint basis, parameter boundary, proof-target assignment and semantic-binding digest. Exact witness coverage is generic and contract-supplied by `(obligation_kind, exact subject_ref)`; the V2 manifest does not embed R01-only coverage policy. Duplicate and noncanonical ordering are rejected; canonical body hydration preserves content digest.

Code commits: `a7c844d753bf856a86dedcc409dc405db7508f1b22dedea5f920c008f5afe97b`, `1440286e577a937351b09ff09425d841b2679718ae1ba1410fddc27a1d9ba3a8`, `07094aa7746b51a5d5ec16a6508643afb478b318fea664ef6b7545f899a39582`.

CI [52833895290](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52833895290) is SUCCESS 5/5: Python 3.11/3.12/3.13 each 1037 passed, 7 skipped, 1 warning; PostgreSQL 16 and Alpha Compose/acceptance passed.

This closes only the generic manifest V2 component. Schema/9 artifact-envelope integration, R02 semantic-binding variant, PostgreSQL/V6 hydration, evaluator, Γ0/Γ1 temporal P-ID admission and same-artifact Coordinator/Admission/SIR remain open. R01 schema/8 stays immutable. Continue with the shared schema/9 envelope; do not start R03.


## 15. R02 schema/9 shared artifact/replay component — 2026-12-30 21:08Z

Verified code/test checkpoint: branch `research/r01-current-recovery-2026-12-29`, HEAD `f39d9139d3dfaae0221371c01730051fb44f63f28236dbec2eaf5a9134adb744`, API `pushed_at=2026-12-30T21:08:04Z`. CI [52840244448](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52840244448) SUCCESS 5/5 (Python 3.11/3.12/3.13 each 1043 passed, 7 skipped, 1 warning; PostgreSQL 16; Alpha Compose/acceptance).

The existing canonical artifact/replay owners now contain one shared schema/9 relation artifact envelope, one R02 typed semantic-binding variant, generic V2 obligation-witness manifest, proof-reference frame digest commitments, and a shared schema/9 root composer driven by the active relation's exact obligation set. PostgreSQL payload hydration dispatches the V2 manifest and typed binding with digest checks. V6 replay hydration invokes strict typed parsers and checks derived digests; legacy schema/8 fields are defaulted compatibly. The shared root composer excludes independent-rank #14.

This closes only a schema/9 component subgate. It does not claim positive schema/9 durable PostgreSQL roundtrip, semantic recomputation, V6 source closure, temporal AdmissionGate validation or SIR authorization. R01 schema/8 and its accepted digests remain frozen. R02 remains ACTIVE / NOT ACCEPTED; R03–R11 remain blocked.

**Next single engineering predicate:** implement the finite R02 semantic evaluator in `ecological_relation_semantics.py`, reusing the existing P_ID projection and attestation helpers. It must bind A's pre-transition identity to the nested Γ0 source scope/evidence, independently bind each B_i at Γ1, distinguish R01 core preservation and same-identity updates, and return UNKNOWN/INCONCLUSIVE for incomplete evidence or exhausted bounds. Then extend the existing AdmissionGate to use the nested baseline only for A and expanded/current scope for B_i, followed by one same-artifact V6→PostgreSQL→Coordinator→AdmissionGate→SIR acceptance path.



## 16. Live R02 checkpoint — 2027-01-01

The latest verified code/test checkpoint before this blueprint update is \`d66eb70ff7d9832995bd31ac4620e5776686ee4bd18ea89bcb8c629036ba6fec\` on \`research/r01-current-recovery-2026-12-29\`; repository API \`pushed_at=2027-01-01T02:20:06Z\`. CI [53075031457](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53075031457) SUCCESS 5/5: Python 3.11/3.12/3.13 each 1047 passed, 7 skipped, 1 warning; PostgreSQL 16 86 passed; Alpha Compose/API acceptance passed.

R01 remains ACCEPTED/FROZEN; M1 remains COMPLETE; R02 is the sole ACTIVE relation and NOT ACCEPTED; R03–R11 remain blocked. #5/#6 are reused; #14 is excluded from the thirteen same-rank relation operations.

R02 candidate implementation now spans the existing canonical owners:
- semantic evaluator: Γ0 nested source P_ID and baseline snapshots, Γ1 independent successor P_ID projections, typed R(S_n) participant projection binding, exact V2 manifest coverage/fact recomputation, relation-root and role/subject proof checks;
- AdmissionGate: schema/9 and temporal Γ0/Γ1 identity validation using existing stores and nested attestation;
- V6: schema/9 trust-profile recognition;
- Coordinator: R02 uses the same V6 bundle store and transitive local source closure as R01;
- candidate mode: explicit, R02-only and default false.

CI verifies components, not R02 acceptance. No positive source-grounded schema/9 artifact has yet been proven through the semantic evaluator and temporal AdmissionGate. Real schema/9 PostgreSQL put/get, same-artifact V6 PASS, Coordinator PROVEN, AdmissionGate SATISFIED, authorized SIR handoff and adversarial matrix remain open.

**Immediate next task:** create one positive R02 schema/9 artifact fixture by adapting existing V6/P_ID/attestation fixture owners rather than cloning the R01 harness. It must include source A's nested Γ0 receipt and snapshots, each B_i's independent Γ1 receipt, exact role/subject-bound local proofs, typed V2 R(S_n) elements, generic witness manifest V2 and root certificate. Exercise semantic PROVEN and temporal admission against that same artifact. Then continue the same artifact through PostgreSQL → V6 → Coordinator → AdmissionGate → SIR, followed by adversarial closure and R02 freeze. Do not activate R03 before R02 is accepted and frozen.


## 17. Live R02 source-transition V3 checkpoint — 2027-01-01

Verified code/test HEAD before this documentation synchronization: c6a0e29b0f764177eff6764eb9e13e130057e13b9f4a1ff6d58fb7cba61c5357 on research/r01-current-recovery-2026-12-29; repository API pushed_at=2027-01-01T04:12:59Z. CI [53086897071](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53086897071) SUCCESS 5/5: Python 3.11/3.12/3.13 each 1054 passed, 7 skipped, 1 warning; PostgreSQL 16 86 passed; Alpha Compose/API acceptance 86 passed.

R02 remains the sole ACTIVE relation and NOT ACCEPTED. R01 remains ACCEPTED/FROZEN; M1 remains COMPLETE; R03–R11 remain sequentially blocked. #5/#6 are reused. #14 remains excluded from the thirteen same-rank relation operations and is not an ODC-05 closure condition.

The existing shared R02 artifact/replay unit now uses typed source-transition frame V3 and the /3 semantic-binding variant. Its typed source result separates source core breakage from category alienation. The shared proof-reference contract admits the canonical R02 role set, requires role-specific semantic-fact digests, binds local R02 facts to actual ProofCertificateV2 root assignments, and binds P_ID proof facts to the exact P_ID projection digest. Schema/9 proof-reference nodes validate the exact common relation frame, parameter boundary, semantic binding and manifest commitments. Schema/8 R01 behavior remains unchanged.

This is a component-level refinement only. The evaluator and temporal AdmissionGate candidate paths still require a positive source-grounded Schema/9 artifact before they can be treated as an accepted relation. No parallel engine, identity service, proof worker, store, coordinator, admission gate or test harness has been created.

**Next single engineering task — R02-POSITIVE-S9-FIXTURE:** adapt the existing V6/P_ID/attestation fixture owners, not a copied R01 harness. Construct one artifact containing A's nested Γ0 source identity and baseline scope/evidence, each B_i's independent Γ1 identity, distinct typed source-core/category proofs, exact role/subject/fact-bound local proofs, typed R(S_n) elements, witness manifest V2 and root certificate. Require semantic PROVEN and temporal AdmissionGate candidate acceptance against that same artifact. Then move that exact artifact through PostgreSQL put/get, V6 PASS, Coordinator, AdmissionGate and SIR before adversarial closure and R02 freeze.


## 18. Live R02 continuation — 2027-01-01 06:26Z

The only active relation remains R02. R01 is ACCEPTED/FROZEN and is not reopened. R03–R11 remain sequentially blocked until R02 is accepted and frozen. The thirteen relations continue to share one underlying logic/identity/proof/replay/admission/persistence/SIR infrastructure; relation-specific semantics do not authorize parallel engines.

Verified code/test checkpoint: `562518e971cbe2d03e9e16c2cba3b80336beb8e8afc491b5ead7a3b7fd09cc64` on `research/r01-current-recovery-2026-12-29`; repository API `pushed_at=2027-01-01T06:19:55Z`. CI [53099768221](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53099768221) is SUCCESS 5/5: all three Python versions pass (1055 passed, 7 skipped, 1 warning each); PostgreSQL 16 and Alpha Compose/API acceptance pass.

This checkpoint closes two finite component refinements:
1. Schema/9 proof-reference leaves propagate `semantic_binding_digest` into obligation-node relation-frame assignments; root composer V4 supports multiple witness nodes for one obligation kind, needed for multiple subjects in the exact witness manifest.
2. R02 semantic evaluation recomputes the semantic fact digest for every P_ID and local source-proof role, not merely checking that a role-bound digest is non-empty. The actual verified P_ID receipt set must include the Γ0 source receipt and each Γ1 successor receipt. A tampered role fact is INCONCLUSIVE.

**Next active unit: R02-POSITIVE-S9-FIXTURE.** Adapt the existing V6/P_ID/attestation fixture owner; do not clone the R01 harness. Produce one actual Schema/9 artifact with A's nested Γ0 source receipt and scope/evidence snapshots, every B_i's independent Γ1 receipt, role/subject/fact-bound local source proofs, typed R(S_n) V2 elements, witness manifest V2 and root certificate. Prove semantic PROVEN and temporal AdmissionGate candidate-path acceptance on that same artifact. Keep the relation-level rule snapshot commitment distinct from local source replay bundle/receipt commitments; do not create a circular digest by embedding a boundary-dependent fact constant into the rule snapshot that defines that boundary.

Then continue without changing the sequence: same-artifact PostgreSQL put/get and digest parity → isolated V6 PASS → Coordinator → AdmissionGate → authorized SIR → adversarial/invalidation matrix → R02 ACCEPTED/FROZEN. Only then enter R03. The final thirteen-relation check is a single shared-infrastructure check, not a repeat of each relation's development. `LOGICAL_ABSOLUTE_DOMAIN #14` remains an independent-rank exclusion boundary, not a fourteenth relation or ODC-05 closure condition.


## 19. R02 temporal identity fixture regression — 2027-01-01 07:15Z

Verified HEAD `8993d28de82753558ff81b884a725659b3587ccd0e442b2001faa2b226839e45`, branch `research/r01-current-recovery-2026-12-29`, repository API `pushed_at=2027-01-01T07:15:01Z`. CI [53105557145](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53105557145) SUCCESS 5/5: Python 3.11/3.12/3.13 each 1056 passed, 7 skipped, 1 warning; PostgreSQL 16 86 passed; Alpha Compose/API acceptance 86 passed.

The shared V6/P_ID fixture now asserts a real nested Γ0 baseline receipt/scope for source A and a distinct Γ1 receipt/scope for successor B, including independent projections and attestation closure. The helper's callback is the assertion boundary; the helper itself returns no value. This fixes a test-only false failure and adds temporal identity-substrate regression coverage. It is not a positive R02 Schema/9 artifact and does not alter R02 aggregate status.

**Next active unit remains `R02-POSITIVE-S9-FIXTURE`**. Continue from the existing shared fixture owner; do not fork the R01 harness. Construct the one actual source-grounded artifact and exercise semantic PROVEN plus temporal AdmissionGate candidate acceptance against that same artifact. Preserve the distinct relation-level rule snapshot versus each local source replay bundle/receipt commitment. Then proceed through same-artifact PostgreSQL → V6 → Coordinator → AdmissionGate → authorized SIR → adversarial closure → R02 ACCEPTED/FROZEN. Do not activate R03 early.


## 20. R02 Γ0 source identity boundary correction — 2027-01-01 07:26Z

Verified HEAD `ba13050a1622598d0226646ab917b7773d90a43f5e259a99a8b7aea83acac87c`, repository API `pushed_at=2027-01-01T07:26:32Z`. CI [53106781591](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53106781591) SUCCESS 5/5: Python 3.11/3.12/3.13 each 1056 passed, 7 skipped, 1 warning; PostgreSQL 16 86 passed; Alpha Compose/API acceptance 86 passed.

The shared V6 fixture test now explicitly refuses to treat the helper's expanded-A receipt (which exists for its R01 fixture path) as R02's source identity. R02 participant identity is A at Γ0 only, plus each independently attested B_i at Γ1. This test remains profile/identity-input groundwork; its nested baseline attestation is not yet parented under an R02 source-core-breakage proof and is not a positive Schema/9 artifact.

**Next active unit remains `R02-POSITIVE-S9-FIXTURE`.** Build the real source-grounded artifact from the existing V6/P_ID/attestation owners, not a parallel harness. The source transition must prove the former A P(S) core breakage and category alienation separately, bind A's Γ0 P_ID attestation beneath the R02 source-core-breakage proof, bind independent Γ1 B_i P_ID receipts, and then carry all exact role/subject/fact proofs into typed R(S_n), manifest V2 and the root certificate. Use the source-theory distinction `A + anchored environment = B_i` for R02, not R01's `A + environment = A + B_i`, and exclude same-identity state updates. Preserve separate relation-level rule snapshot and local source replay bundle/receipt commitments. No R03 activation until R02 is ACCEPTED/FROZEN.


## 21. Live ODC-05 execution checkpoint — 2027-01-02

- R01 remains ACCEPTED/FROZEN; no R01 rework is authorized.
- R02 remains the sole ACTIVE relation and remains NOT ACCEPTED. R03–R11 remain sequentially blocked.
- `R02-SRC-ATTEST-01` is component-implemented and CI-verified: the exact Γ0 source P_ID receipt is nested under the R02 source-core-breakage proof edge and checked with the existing pinned trust-profile verifiers. Negative substitution, wrong-parent and forged-signature cases are covered.
- This component is not the R02 positive Schema/9 artifact and is not an isolated V6 PASS for the newly constructed R02 source certificates. The fixture-only transition observation/category digests are not accepted semantic witnesses; no R02 freeze is claimed.
- Verified HEAD `3322e57d884c147d28f9cd908b3026aed3f33b7529cb538e8d271044f7201417`; API `pushed_at=2027-01-02T03:39:38Z`; CI [53243289706](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53243289706) SUCCESS 5/5 (Python 3.11/3.12/3.13 each 1057 passed, 7 skipped, 1 warning; PostgreSQL 16 86 passed; Alpha 86 passed).
- Next exact task: `R02-SRC-CORE-DENIAL-02` — create the actual Γ1 counterfactual P_ID denial proof using the existing typed P_ID denial node and shared V6/ProofCertificateV2 path, nested under the same source-core proof; separately bind the source-category-alienation witness. Then construct and verify one same-artifact R02 Schema/9 positive fixture. Do not create a parallel engine or acceptance harness.

