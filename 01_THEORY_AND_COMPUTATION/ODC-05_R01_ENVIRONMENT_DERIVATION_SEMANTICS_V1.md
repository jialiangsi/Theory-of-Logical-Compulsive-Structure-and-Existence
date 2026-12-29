# ODC-05 R01 — Environment Derivation Semantic Contract

- Contract ID: `ODC-05-R01.1-CF-01`
- Global relation ID: `1 / LOGICAL_ENVIRONMENT_DERIVATION`
- Version: 1.0.0-draft
- Status: **DRAFT — design/verification contract only; not a formalized public relation**
- Normative foundations: `OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md`; `STRUCTURAL_RELATION_TAXONOMY_AND_PROOF_OBLIGATIONS.md`; SRC-001, *爱与存在——逻辑迫使性结构存在论* V1.0, pp. 657–660, 692–694, 718–726, and RuleProtocol REL-01 / LFRE-CORE-016, pp. 1833–1834.
- Implementation boundary: reuse the existing P_id projector/checker, EcologicalRelationProofArtifact schema/5, ProofCertificateV2, proof-reference attestation DAG, isolated V6 worker, PostgreSQL artifact/replay stores, admission coordinator and SIR gate. This contract authorizes no parallel engine.

## 1. Relation identity

Environment derivation is the scoped relation:

`A + p_{env} = A + B_1 + \dots + B_n`

where:
- A is an already independently established structure;
- `p_env` is an explicitly anchored extra environment parameter / multi-value scenario / application boundary;
- each `B_i` is a newly derived structure with its own independent ontology, P(S) and identity;
- A's own minimum complete core `P(S_A)` remains complete and unchanged in its ontology layer;
- none of the `B_i` is inserted into `P(S_A)`;
- denying the existence of any required `B_i` under the same anchored expanded environment must collapse A's core identity (CA), not merely reduce convenience or empirical performance.

This is not environment evolution. If A's core is reorganized, broken or causes category alienation, the relation is R02 / global taxonomy #2, not R01. It is not necessary causal-position generation (which is endogenous to A and has no extra environment input), nor symbiosis (which is synchronous and has no causal ordering).

## 2. Frozen frame and participant preconditions

A proof attempt binds immutable baseline and expanded frames:

- `S_0=(U_0, Sem_0, E_0, V_0, B_0)`
- `S_1=(U_1, Sem_1, E_1, V_1, B_1)`

Required conditions:

1. A has an independently verified baseline `P_id(A,S_0)` lock.
2. A and every `B_i` have independently verified current `P_id` identity evidence in `S_1`.
3. The object domains are closed-proven within their declared finite scope and `U_0 \subseteq U_1`; no claim of global-universe closure is made.
4. Tenant, scope identity, anchor, target, logic layer, precision, limiting standard, application range, time window and rank are explicitly bound. The environment parameter boundary binds baseline/expanded parameter value digests, scope-basis digests, object-domain digests, evidence snapshot digests and rule snapshot digests.
5. Apart from the explicitly bound environment parameter and relation binding, unrelated semantic bindings and structural anchors remain unchanged. Any unapproved semantic or anchor drift makes the result INCONCLUSIVE or REJECTED according to whether it is missing/unknown or demonstrably mismatched.
6. The candidate language, generation manifest, rule versions, checker versions, evidence provenance and resource bounds are frozen and digest-bound for each proof attempt.

A digest establishes content binding only. It does not establish evidence authenticity, P_id correctness or relation truth.

## 3. Source-core preservation

Let `\Pi_A(S)` be the independently recomputed P_id projection for A, including candidate-language digest, selected predicate references, finite universe and four-valued truth table.

R01 requires:

- the baseline and expanded candidate-language digests are identical;
- the selected P_id predicate references are identical;
- the source extension is identical;
- for every object in `U_0` and every selected source predicate, the baseline and expanded truth values are identical;
- every relevant value is decisive (TRUE or FALSE); UNKNOWN remains INCONCLUSIVE and CONFLICT remains CONFLICT;
- the source's preserved extension and exact projection digests are bound into typed SOURCE_CORE_PRESERVED and SOURCE_NON_ALIENATION witnesses.

This proves preservation only within the declared candidate language, finite universe and frozen frame. It must not be described as unrestricted/global minimality.

## 4. Derived-target independence

For every derived target `B_i`, independently verify its own P_id receipt/projection under `S_1`.

- Its identity contract, receipt, candidate language, source evidence, scope evidence, rule snapshot, precision and target extension must bind to the same expanded frame.
- The source and derived-target identity extensions must be pairwise disjoint where required by the relation's exclusive identity boundaries.
- For multiple targets, every target is checked separately and all source/target and target/target intersections are recomputed; no sibling target may substitute for another.
- The target is not part of A's P(S), and A's P(S) is not used as a substitute for the target's independent P(S).

## 5. R(S_n): relation constraints are a separate proof object

The relation's minimum complete constraint set `R(S_n)` is not P(S) of A or any B_i, and the relation R itself is not included in its own R(S_n).

Each candidate relation element must be derived from the participants' exclusive core boundaries and the boundary between participants—not by splitting the verbal definition of “environment derivation”. For every retained element:

1. establish the exact constraint and participant-boundary mapping;
2. prove that negating the element independently collapses the relation and causes at least one participant's CA / category alienation / boundary failure;
3. prove non-substitutability: no other relation element or single-structure P(S) element completely covers its exclusive constraint boundary;
4. prove minimal complete coverage of the declared R(S_n) within the frozen language, scope and cost/search bound;
5. keep causal linkage or mutual dependence distinct from logical redundancy.

The relation root must bind the exact R(S_n) basis, element proof references, participant P_id receipt references, scope and target contract.

## 6. Per-target counterfactual denial (the critical CA-impact obligation)

For each target `B_i`, construct a separate counterfactual frame `S_i^-` that represents denial of that target while retaining the same anchored expanded environment.

Minimum binding:

- exact base expanded-scope digest and denied target ref;
- counterfactual object-domain digest for `U_1 \setminus \{B_i\}`;
- explicit immutable delta describing the denied target and any evidence that is necessarily dependent on that target;
- unchanged tenant, scope identity, anchor, logic layer, precision, rank, limiting standard, application range, time window and unrelated semantic bindings;
- counterfactual evidence snapshot and its provenance/verification/revocation state;
- the same source candidate-language digest and selected P_id predicate references as the expanded source proof.

The checker must **independently recompute** A's counterfactual P_id predicate evaluation from the counterfactual frame and evidence. A self-authored truth table, a witness digest, a boolean flag, or an assertion that one predicate is FALSE is not sufficient.

The counterfactual result must establish that:
- all selected predicates are decisively evaluated; UNKNOWN or CONFLICT cannot be converted into FALSE;
- at least one predicate required by A's P(S) is FALSE for A under `S_i^-`;
- A therefore no longer satisfies its previously locked P_id core in that counterfactual frame;
- the observed failure is attributable to denial of `B_i` and the explicitly bound dependent evidence delta, not unrelated scope, rule, precision, semantic or evidence drift;
- the proof is bound to a typed ProofCertificateV2 node and independently replayed by the existing V6 worker.

One independently checked denial proof is required for each target. A single generic denial witness cannot cover multiple targets unless it contains distinct, complete, target-bound counterfactual frames and proofs.

## 7. Status semantics

- **PROVEN**: all participant identities, source preservation, target independence, R(S_n), parameter boundary and every per-target independently replayed denial proof are complete and valid.
- **REJECTED**: a definite identity/scope/parameter mismatch, source-core mutation, target overlap violating the exclusive boundary, malformed proof, forged witness or failed required predicate is established.
- **CONFLICT**: authenticated contradictory evidence produces a four-valued CONFLICT. Never normalize it to FALSE or TRUE.
- **INCONCLUSIVE**: required evidence/proof is missing, stale, revoked without a decisive replacement, out of scope, UNKNOWN, resource-limited, unsupported or not independently replayed.

Public availability remains `DECLARED_NOT_FORMALIZED` until the complete R01.1–R01.5 evidence chain is accepted. A private semantic function returning PROVEN, a valid schema/5 artifact, a passing component test or green general CI is not sufficient to promote availability.

## 8. Canonical proof graph and existing infrastructure

The single canonical graph must use:

- participant P_id receipt leaves and independently replayed identity contracts;
- typed R(S_n) obligation nodes and their exact proof-reference bindings;
- environment parameter boundary proof;
- source-core preservation and non-alienation witnesses;
- one independently replayed counterfactual denial proof node per target;
- a relation-root ProofCertificateV2 DAG with bounded topological order, exact input-node/slot refs and output digests;
- schema/5 EcologicalRelationProofArtifact and `validate_against` binding to constraint, scope, evidence, rules and target contract;
- existing V6 bundle construction, isolated subprocess checker and source-closure validator;
- existing PostgreSQL put/get-by-digest readback, coordinator, admission and SIR/handoff gate.

No alternate proof engine, source DAG, E2E fixture, PostgreSQL store or replay worker is permitted.

## 9. Required adversarial matrix

At minimum, independently test:

- missing/duplicate target, target-set reordering and sibling substitution;
- missing, duplicate, orphaned or wrong-parent proof references;
- forged or altered counterfactual truth table with recomputed outer digest;
- changed target-denial delta, unrelated object mutation, unrelated semantic binding drift;
- changed environment parameter, precision, rule snapshot, candidate language or evidence snapshot;
- evidence provenance failure, expiry, revocation, UNKNOWN and CONFLICT;
- counterfactual scope not closed-proven, target not actually removed, or remaining object mutation;
- source P_id projection changes in the baseline universe;
- target/source identity overlap;
- each R(S_n) element removed, substituted or shown redundant by a complete exclusive-boundary equivalence proof;
- multi-target positive case and per-target negative/UNKNOWN/CONFLICT cases;
- relation root readback mismatch, admission non-SATISFIED, and attempted SIR/handoff before authorization.

All non-PROVEN outcomes must remain fail-closed at admission and protocol handoff.

## 10. Current implementation audit and unresolved work

Existing assets:
- `ecological_relation_semantics.py` implements the private R01 semantic checks, source projections, boundary checks, typed obligation witnesses and per-target denial-witness shape/scope binding.
- `ecological_relation_replay.py` and schema/5 provide the canonical typed R01 artifact/witness graph.
- `proof_checker_worker.py`, V6 bundle/source-attestation graph and PostgreSQL integration provide the intended independent replay and persistence infrastructure.

Observed gap:
- The current private `_world()` fixture manually constructs the counterfactual truth table and a one-node certificate that commits its digest. `_verify_environment_denial_witness` validates witness structure, digest, counterfactual scope/evidence bindings and decisive FALSE presence, but does not independently recompute the counterfactual truth table from the evidence semantics.
- The existing real signed-participant V6/PostgreSQL integration fixture remains schema/4 with the minimal obligation set and relation root INCONCLUSIVE. It does not yet carry the complete schema/5 R01 graph or a real independently replayed counterfactual denial task.
- Therefore the private fixture is component evidence only. R01 is PARTIAL; public availability must remain fail-closed.

## 11. Acceptance order

1. Freeze this semantic contract against the theory source and review every R01 code predicate against it.
2. Close `ODC-05-R01.1-CF-01`: implement the independently recomputed counterfactual P_id/CA proof using the existing P_id projector/checker and V6 ProofCertificateV2 source DAG; add the positive and adversarial tests.
3. Carry the complete schema/5 twelve-obligation graph and all target-specific denial proofs into the existing real signed-participant V6 fixture; accept R01.3 only after positive independent relation-root replay and all negative cases.
4. Extend the existing PostgreSQL integration in place; accept R01.4 only after durable schema/5 readback, coordinator SATISFIED, admission and authorized SIR/handoff.
5. Complete R01.5 multi-target, revocation, tamper, scope/evidence/rule invalidation and full adversarial acceptance.
6. Only after R01.1–R01.5 are separately accepted may R01 availability be changed to FORMALIZED. Then continue sequentially R02–R11, global thirteen-relation acceptance, formal ODC-05 closure and only then SCO.


## 12. Source-bundle binding for local proof attestations

The existing local proof attestation schema/3 deliberately does not embed a second `EvidenceStoreSnapshot`. The counterfactual evidence snapshot belongs to the local denial proof's V6 input bundle. Its source certificate must bind the counterfactual scope digest, evidence snapshot digest, recomputed P_id projection digest, candidate-language digest, selected-predicate set digest and counterfactual truth-table digest. The local proof's signed `ProofRevalidationReceipt` binds the source certificate, evidence/dependency/assumption references and input-bundle digest.

The relation-root semantic gate may use this receipt path only after the V6 trust profile has verified the receipt signature and local attestation. It must not require `source_evidence_snapshot` to be embedded in a schema/3 local attestation. This preserves one authoritative bundle/snapshot path and avoids duplicate evidence payloads.

The current private fixture now exercises both paths: direct counterfactual snapshot validation and the schema/3-compatible receipt/bundle binding path. The receipt used in the private fixture is synthetic; this does **not** establish real V6 independent replay. The source task must still execute a registered typed P_id counterfactual-denial check against its actual bundle before its PASS receipt can support R01 acceptance.



## 13. Non-circular counterfactual snapshot and scope binding

The denial evidence record is itself a member of the counterfactual evidence snapshot and usually of the scope's evidence-domain projection. Embedding that same snapshot's digest or the final scope digest inside the record payload would create a self-referential content-addressing cycle: record payload → record digest → evidence snapshot/evidence-domain digest → scope digest → record payload. This is not constructible without changing the digest it claims to contain.

The signed denial record therefore binds its relation identity and target-denial provenance. The counterfactual evidence snapshot digest is bound by the denial witness and typed ProofCertificateV2 assignment; the counterfactual scope digest is bound by the local source proof's frozen scope and typed certificate assignment. The independent checker compares those outer bindings against the actual trusted snapshot and scope it reads. It must not demand that a snapshot or scope digest be embedded in a record that contributes to that digest. This preserves exact binding at a non-circular layer.


## 14. 2026-12-28 live implementation audit — per-element R(S_n) double-negation is still open

This section is a normative implementation correction derived from the source's A10-1/A10-2/A10-3 relation axioms (main text pp. 692–694), the relation taxonomy's shared R(S_n) protocol, and the unified R_meta contract. It does not promote R01.

### 14.1 Non-negotiable element-level condition

For every candidate relation constraint element (p_i in R(S_n)), the proof must independently establish:

1. The element is derived from the participants' exclusive P(S) boundaries and the inter-structure boundary, not from a decomposition of the relation's verbal definition.
2. The element is a necessary part of the relation's complete constraint set.
3. Denying this exact element under the same frozen anchor causes the ecological relation itself to collapse and causes at least one participant's identity/category boundary to fail (CA or a formally equivalent typed result).
4. No other relation element or single-structure P(S) element fully substitutes for the same exclusive boundary.
5. The retained set is complete and minimal within the declared candidate language and search/resource bound.

The denial of a target B_i in R01 is the relation-level derivation necessity witness. It is **not** a substitute for the separate denial of every (p_i in R(S_n)). Relation-level denial and constraint-element-level denial are distinct proof obligations.

### 14.2 Current code gap

The current `EcologicalRelationConstraintElementProofInput` carries only `constraint_ref`, `constraint_proof_ref`, `minimality_proof_ref` and `non_substitution_proof_ref`. The current R01 semantic kernel checks the element reference set and binds witness digests, but it does not yet bind each source proof certificate's actual semantic role/subject to the exact element, nor does it require a typed per-element counterfactual frame showing relation collapse plus participant CA.

Consequently, a trusted PASS receipt for a generic local proof is not sufficient evidence that the referenced proof establishes this exact element's derivation, element denial/minimality or non-substitutability. The source certificate's root claim/effect must be bound to the element and role, then independently replayed by the existing V6 worker.

The schema/5 artifact's twelve canonical obligation kinds remain a useful typed graph baseline, but the existence of the three element-related obligation names does not by itself satisfy A10-3. Their source proof references must be semantically role-bound and their per-element counterfactual proof must be checked.

### 14.3 Required next schema/proof contract

R01.3 must add a versioned typed relation-element proof contract (use a new schema version rather than silently changing old schema/5 digest semantics) that binds at least:

- canonical relation and constraint-element references;
- the element's typed semantic body/digest and its source participant P_id boundary references;
- the inter-structure exclusive-boundary digest from which it is derived;
- the exact proof role and subject for each source proof;
- the per-element counterfactual frame/scope/evidence/rule snapshot digests;
- the exact denied element and counterfactual relation-constraint-set digest;
- the participant(s) whose P_id/category boundary collapses and the independently checked P_id denial proof refs;
- the non-substitution witness and candidate-coverage digest;
- the finite candidate language, completeness status and resource bound.

The source task for element denial must use the existing ProofCertificateV2 and isolated V6 worker. It may reuse the existing P_id projector/checker and typed counterfactual-denial infrastructure where the frame semantics are equivalent; it must not create a second proof engine. The V6 task must prove both the relation-element denial consequence and the participant CA consequence under the exact same anchored frame.

### 14.4 Acceptance boundary

- The schema/5 twelve-obligation graph remains accepted only as an artifact-shape/coverage baseline.
- R01.1 source-task target-denial replay remains accepted within its bounded scope.
- R01.3 is not accepted until a production-built typed relation-element graph and real schema/6 (or later) V6 relation-root replay bind and verify every element-level proof role and counterfactual.
- R01 public availability remains `DECLARED_NOT_FORMALIZED`; admission remains fail-closed.


## 15. 2026-12-28 JST live implementation delta — schema/6 element-contract prototype (not formalized)

### 15.1 Current code evidence

The recovery branch now contains a schema/6 prototype for the A10-3 relation-constraint-element proof contract:

- `EcologicalRelationConstraintElementProofInputV2` carries relation/element/rule identity; participant projection and source-boundary bindings; derived boundary/body digests; derivation/minimality/non-substitution proof refs; counterfactual scope/evidence/object-domain and remaining-element basis digests; CA participant refs; P_id denial proof refs; substitute candidates; and candidate-coverage/non-substitution digests.
- The schema/6 `EcologicalRelationProofArtifact` commits to the typed element-binding digest and validates the referenced element rule against the trusted RuleStore snapshot's rule version and digest.
- Relation precondition/constraint construction accepts the V2 element contract and now binds an explicit `relation_ref`; the relation ref is not folded into the participant-derived relation basis.
- The existing V6 replay bundle hydration path restores omitted optional fields from older schema projections, preserves exact field-shape validation, and rederives the relation artifact's content-addressed ref from its canonical body.
- Exact tested code HEAD `02c29ec3fa69a798c76c11c80b4134f152388e6114030de016509d1885479ed1`; CI [52143676045](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52143676045) passed all five jobs (Python 3.11/3.12/3.13: 1010 passed, 7 skipped each; PostgreSQL 16: 83 passed; Alpha Compose: 83 passed).

### 15.2 What the schema/6 prototype does not prove

The schema/6 prototype is an envelope/digest/rule-binding step, not A10-3 acceptance. Its current typed fields and hashes do not independently establish:

1. That the derivation/minimality/non-substitution source certificate roots actually prove their named semantic roles for this exact element and subject.
2. That each p_i has a real counterfactual frame removing exactly that element from the same relation's R(S_n), with the same scope/evidence/rule/parameter anchors and all other elements preserved.
3. That the counterfactual relation itself collapses under the exact element denial.
4. That at least one participant's P_id/category boundary independently fails under the same frame, with its P_id denial proof replayed by the existing isolated V6 worker.
5. That candidate enumeration is complete within an explicit finite language and resource/search bound. A candidate-language digest or candidate-coverage digest alone is not completeness evidence.
6. That a canonical production builder emits the complete graph using trusted published RuleStore/RuleProtocol artifacts and that a real schema/6 relation-root bundle receives PASS from the existing isolated V6 worker.

The current `_environment_derivation_semantics` gate intentionally returns INCONCLUSIVE for schema/6 with `ECOLOGICAL_RSN_ELEMENT_V2_COUNTERFACTUAL_SEMANTICS_NOT_FORMALIZED`. Preserve this gate. A green general CI and a valid schema/6 artifact do not promote R01.

### 15.3 Updated R01.3 sequence

- **R01.3.1a — ACCEPTED:** exact schema/5 obligation-node proof-reference input closure.
- **R01.3.1b — IMPLEMENTED PROTOTYPE / NOT ACCEPTED:** schema/6 V2 typed element envelope, element digest, trusted rule binding and fail-closed tests.
- **R01.3.2 — OPEN:** extend the existing V6 replay frame with exact relation-element denial; bind relation collapse and participant CA to the same counterfactual frame; replay the P_id denial through the existing typed ProofCertificateV2/V6 path.
- **R01.3.3 — OPEN:** canonical production graph builder and trusted published RuleStore/RuleProtocol rule artifacts.
- **R01.3.4 — OPEN:** real schema/6 relation-root V6 replay, PASS on the exact bundle digest.
- **R01.3.5 — OPEN:** worker/admission/PostgreSQL/SIR adversarial matrix and R01 closeout.

No parallel proof engine, worker, or integration-test harness is permitted. R01.1 remains accepted only for bounded source-task target denial; R01.2 remains accepted only for schema/5 artifact shape/coverage; R01.4 remains partial; R01.5 remains open. R01 public availability remains `DECLARED_NOT_FORMALIZED`.


## 16. 2026-12-28 JST R01.3.2a frame implementation addendum (not formalized)

The current recovery branch adds `EcologicalRelationElementCounterfactualFrameV1` as an extension of the existing `EcologicalCounterfactualFrameV1` in the existing V6 replay bundle. It binds the exact relation, denied derived target, denied R(S_n) element, remaining element refs and counterfactual relation-basis digests. The frame preserves the relation's semantic identity but removes the relation constraint from the counterfactual scope, while the base frame verifies target exclusion and evidence/scope projection. Bundle validation cross-checks the frame against the schema/6 V2 element contract; the V6 checker keys frames and P_id denial nodes by relation/target/denied-element triple. The P_id denial builder/verifier can bind the denied element and requires the explicit relation-element-denial revocation reason.

Exact tested code HEAD `006d5c38fd7606f103751c7f4576bd5ab1aab5f0ad41a13fc9465e389f494dbe`; CI [52146618880](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52146618880) passed all five jobs (Python 3.11/3.12/3.13 each 1011 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed).

This is **R01.3.2a IMPLEMENTED CONTRACT / NOT ACCEPTED**. It is not yet an independently replayed A10-3 element-denial proof. The counterfactual relation-constraint basis digest is not yet independently recomputed from participant P_id proof refs, frame scope relation-basis digest, evidence snapshot, frozen rule snapshot and parameter boundary. The P_id denial certificate does not yet bind both relation-basis digests in its witness/assignment/evidence payload, and no end-to-end V6 source-task replay with non-empty `denied_constraint_ref` has been accepted. Source proof role/subject, relation-collapse proof, participant CA, candidate-language completeness and explicit resource bounds remain open. Preserve the schema/6 semantic gate as INCONCLUSIVE until those checks are implemented and independently replayed.


## 17. 2026-12-28 JST R01.3.2b addendum — counterfactual relation-basis proof binding

The relation-precondition basis formula is now centralized in `ecological_relation_precondition_basis_digest` and reused by the resolver and V6 bundle validator. For an element-denial frame, the bundle recomputes the constraint-basis digest from the ordered participant set, actual participant P_id proof refs in the relation artifact, counterfactual scope relation-basis digest, evidence snapshot digest, frozen rule snapshot digest and parameter-boundary digest. The P_id denial builder requires both the counterfactual relation-constraint basis digest and relation basis digest whenever denied_constraint_ref is non-empty, and binds them into the witness and certificate assignment. The ProofCertificateV2 node schema accepts the extended element-denial form only as a complete three-field extension; the existing V6 checker forwards the fields and the P_id verifier compares them against the evidence payload.

Exact tested HEAD `25017b3914a4e1dc725782b59a61311fe737a4c1500c7bccb2632796278d32a0`; CI [52148919686](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52148919686) passed all five jobs (Python 3.11/3.12/3.13 each 1012 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed).

This is **R01.3.2b IMPLEMENTED / UNIT TESTS GREEN / V6 ELEMENT REPLAY NOT ACCEPTED**. The new bundle recomputation branch has not yet been exercised by a schema/6 element-frame bundle, and the element-specific P_id denial evidence/revocation path has not yet passed an isolated V6 subprocess replay with non-empty denied_constraint_ref. Source proof roles/subjects and schema/6 relation-root semantics remain open. Proceed with R01.3.2c using the existing V6 worker, ProofCertificateV2, bundle and attestation infrastructure; do not create parallel components.


## R01.3.2d2 — role/subject provenance contract and persistence (2026-12-28 JST)

The existing proof-reference path now distinguishes a proof's semantic role from the subject it proves. For role-bound local proofs, attestation schema/4 requires the source certificate root assignment to carry the exact role and subject; the signed ProofTargetContract must bind that root assignment, and the existing independent worker verifies the equality. The ecological relation artifact uses schema/7 to require role/subject bindings and cross-checks the R01 element-specific proof roles.

The V2 element input has an additive schema/3 form with explicit p_id_denial_subject_bindings: each denial proof ref is paired with its exact CA participant. The relation precondition resolver includes those denial refs in the exact required-proof-ref set. Positional pairing of independently sorted proof-ref and participant tuples is prohibited.

| Typed role | Exact subject |
|---|---|
| R01_RSN_ELEMENT_ESTABLISHMENT | constraint_ref |
| R01_RSN_ELEMENT_DENIAL_COLLAPSE | constraint_ref |
| R01_RSN_ELEMENT_NON_SUBSTITUTION | constraint_ref |
| R01_PARTICIPANT_P_ID_DENIAL | CA participant_ref, via schema/3 explicit mapping |
| R01_DERIVED_TARGET_P_ID_DENIAL | derived target_ref |
| PARTICIPANT_P_ID_IDENTITY | identity participant_ref |

The existing open-domain scope and proof-replay bundle hydration paths now restore schema/2 and schema/3 element contracts and additive role fields. Existing PostgreSQL stores persist the payload through JSONB; the inspected schema constraints do not require a schema/6-only migration.

Verification: CI [52167797352](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52167797352) SUCCESS: Python 3.11/3.12/3.13 each 1014 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.

Acceptance boundary: R01.3.2d2 is IMPLEMENTED and CI-GREEN but is not a complete R01 role-closure acceptance. Remaining relation-level obligations still use a generic role fallback. R01.3.3 must bind every remaining obligation to an explicit semantic role and exact subject, then construct and replay the canonical schema/7 relation-root graph through the existing isolated V6 worker. The public semantic gate remains INCONCLUSIVE; R01 and ODC-05 remain open.


## R01.3.3a — canonical obligation role/subject validation

The existing schema/7 role validator now cross-checks proof-reference bindings against the canonical R01 obligation bindings and their required proof refs. It enforces exact subject anchors for participant independence, R(S_n) derivation, scope/evidence/rule/parameter snapshot binding, R_SN element establishment/minimality/non-substitution, environment parameter anchoring, source-core preservation/non-alienation, target independence and target-denial/source-core collapse. It rejects generic relation-obligation role fallback and requires exact coverage between obligation proof refs and the artifact's required_proof_refs.

R_SN element denial subjects remain anchored by the explicit schema/3 proof-ref-to-participant map; target denial witnesses are anchored to the target_ref in the environment derivation binding. The existing source attestation schema/4 and independent V6 worker continue to verify the source certificate root's signed role/subject assignment.

Verification: CI [52169257495](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52169257495) SUCCESS — Python 3.11/3.12/3.13 each 1014 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.

Acceptance boundary: R01.3.3a is implemented and CI-green, but the canonical relation-root DAG is not yet built. R01.3.3b must assemble the proof-reference leaves, obligation nodes and root node using the existing ProofCertificateV2 and RuleStore; R01.3.4 must independently replay that bundle through the existing V6 worker. R01 and ODC-05 remain open.


## R01.3.3b.1 — canonical relation-root DAG assembler (2026-12-28 JST)

The existing relation replay owner now exposes `build_ecological_relation_root_certificate_v2`. It assembles the already typed proof-reference leaves, obligation nodes and root node into one `ProofCertificateV2`. It validates exact participant identity/P_ID source bindings, frozen scope and RuleStore snapshot digests, direct proof-reference coverage, obligation-to-proof-node inputs, root-to-obligation inputs, RuleStore active published record/PUBLISH receipt digest linkage, canonical node/slot ordering, duplicate and node-budget limits, and final certificate validity. The RuleProtocol digest is computed from the assembled node sequence.

The existing two-participant relation-root fixture now exercises this assembler and verifies that the requested relation proof ref is preserved rather than shadowed by a source proof ref. This is a bounded two-obligation fixture, not the complete twelve-obligation schema/7 R01 graph.

Verification: CI [52314144219](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52314144219) SUCCESS — Python 3.11/3.12/3.13 each 1014 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose passed.

Acceptance boundary: R01.3.3b.1 is IMPLEMENTED / CI GREEN as a graph-assembly primitive only. It does not create all twelve canonical R01 obligation nodes, resolve/evaluate trusted RuleProtocol expressions, authenticate source attestations, seal the final schema/7 artifact or sign the final target contract. Those checks remain with the existing V6 worker and current artifact/target-contract owners. R01.3.3b.2 remains OPEN for complete production graph construction; R01.3.4 remains OPEN for a positive full schema/7 relation-root V6 replay; R01.3.5 remains OPEN for PostgreSQL/admission/SIR and adversarial acceptance. R01 and ODC-05 remain open.


## 2026-12-28 JST — R01.3.3b.1 refined canonical assembly boundary

Tested code HEAD `b090a68f33e9cf27864c168423c35f4fa1120460db4c1359fcab7cfba2c85d06`, CI [52317062819](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52317062819) SUCCESS (Python 3.11/3.12/3.13 each 1015 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose passed).

The relation-root assembler now owns only canonical ProofCertificateV2 ordering/assembly, participant identity receipt linkage, scope/RuleStore snapshot linkage, proof-reference and obligation-node coverage, active published RuleStore/PUBLISH receipt linkage, node budgets, RuleProtocol digest and generic certificate DAG validation. The existing `EcologicalRelationProofArtifact.validate_against()` and `validate_r01_role_subject_bindings()` remain the single semantic owners for exact obligation/root edges and role/subject mapping; the V6 worker remains the source-attestation and finite-rule replay authority. This explicitly avoids duplicating relation artifact semantics.

Regression coverage now rejects missing proof-reference leaves and disconnected root graphs. This remains a bounded two-obligation relation-root fixture, not a full twelve-obligation schema/7 R01 relation root. R01.3.3b.2 (complete production graph), R01.3.4 (full schema/7 V6 replay), and R01.3.5 (PostgreSQL/admission/SIR and adversarial acceptance) remain OPEN. R01 and ODC-05 remain open.


## 2026-12-29 JST — A10-3 element-denial source-task replay status correction

The existing R01.3.2d2 typed role/subject and counterfactual-frame path now has a CI-green isolated V6 **source-task** replay for an exact R(S_n) element denial. The test uses a participant-preserving object universe, a separate counterfactual evidence snapshot, source P_id evidence revocation under the worker-pinned authority, a signed false-state denial claim, and the existing P_id projector/checker. The direct denial verifier returns PROVEN and the existing subprocess V6 worker returns PASS for the exact bundle digest.

This is deliberately narrower than a relation-root proof: it demonstrates that denying the exact element can collapse the named participant's P_id in the bound source task. It does not independently prove the complete relation-root collapse, does not assemble all twelve canonical R01 obligations into a production schema/7 root, and does not close R01.3.4 or R01.3.5. Relation-level semantics must still be recomputed from the exact artifact and relation constraint in the root V6 task; no source-task PASS may be promoted to relation PROVEN.

Verification: CI [52343674579](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52343674579) SUCCESS — Python 3.11/3.12/3.13 each 1016 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed. Tested HEAD: `9ac7404705879d28c1e888662678d909aa3f29c03ca3eab5e505dd978ecbbd48`.


## 18. 2026-12-29 witness-manifest implementation recovery boundary

The schema/7 published-rule root and artifact are the current structural baseline only. A schema/8 typed witness manifest is the next implementation candidate, but the first prototype was removed after CI run 52415848132 failed (22 Python failures). The failures exposed test fixture/API mismatch (unsupported evaluator kwargs), V1/V2 relation-element contract mismatch, and a non-canonical root-expression digest. Recovery commit 51d789fee3b51b63a305ae9604a0def1490576942c641a9ec542647c8c823a57 restored the six affected code/test owners to the coherent schema/7 baseline; the schema/8 design remains in the ODC-05 guardrail plan section 17.

For the next implementation, the exact eight witness fact payloads already constructed by _environment_derivation_semantics are normative. The manifest must store those facts under (obligation_kind, subject_ref) and the semantic verifier must recompute and compare them. Use actual P_id projections and verified receipt refs from the existing fixture; use EcologicalRelationConstraintElementProofInputV2 for the proof artifact/root path. Do not weaken or rewrite the existing V1 semantic unit fixture. Root and obligation expressions must be the exact published finite-rule/3 expressions accepted by the canonical root builder. Schema/8 is not accepted until source-attested full-root V6, durable PostgreSQL digest readback, coordinator/admission/SIR and the frozen adversarial matrix all pass.


## 19. Schema/8 witness-manifest checkpoint and remaining semantic boundary

The schema/8 candidate now exists in the existing relation artifact/proof path. It stores one typed manifest, exact eight-family subject coverage, a manifest digest bound into proof-reference frames, per-subject finite-rule/3 obligation nodes and the relation root. The canonical root-node builder preserves the supplied schema/8 expression and checks that every obligation node carries the same manifest digest. The existing PostgreSQL payload hydrator reconstructs the manifest and checks digest parity.

Code/test checkpoint c31fa5f332704739020d1cf6276e93c7d41981b7a483b2fc607c6b02f14f93f8; CI 52428857824 SUCCESS, all five jobs. Python 3.11/3.12/3.13 each 1026 passed, 7 skipped, 1 warning; PostgreSQL 16 84 passed; Alpha Compose/API image validation passed.

The schema/8 witness-node verifier is tested against the witness payloads generated by the existing evidence-backed semantic fixture, including manifest tamper and graph-rebind rejection. This is not yet the full semantic evaluator acceptance for a schema/8 artifact with V2 R(S_n) element contracts. The schema/8 root-builder test still uses synthetic proof-reference leaves. Full source-attestation closure, exact V6 relation-root PASS, actual PostgreSQL schema/8 write/readback, coordinator/admission/SIR and adversarial closure remain OPEN. R01 is PARTIAL / DECLARED_NOT_FORMALIZED.

Next: compose the schema/8 root with the existing real two-participant P_id receipts and A→B→C source-attestation DAG; use the existing V6 worker and store/coordinator path. Do not rebuild already implemented schema/8 structural components.


## 20. R01.3.4 integration — exact source/semantic gap

The repository has three partial but complementary fixtures: (1) the environment-derivation semantic fixture has actual evidence-backed P_id projections/receipts and the actual counterfactual denial witness/certificate; (2) the two-real-participant local-proof fixture has real P_id receipt attestations and an A→B→C source-task DAG that passes the existing isolated V6 worker, but its final relation artifact is still schema/4 with two obligations; (3) the schema/8 root-builder fixture has all twelve obligation kinds and fourteen nodes, but its 13 local R01 role/subject refs, V2 element counterfactual values and environment binding are synthetic.

The A→B→C DAG does not attest the 13 local R01 role/subject refs. The two P_id receipt attestations are real but do not replace the role-specific local proof references. The V2 R(S_n) element must be reconstructed from the actual P_id projections and verified denial certificate, and the environment binding must use the actual baseline/expanded projections and denial witness from the semantic fixture.

The next engineering objective is one integrated R01.3.4 fixture using the existing test owners and shared services: freeze one tenant/scope/evidence/rule snapshot; construct the real V2 element and environment binding; create and semantically verify the schema/8 manifest; resolve and attest all 13 local role/subject refs through the existing proof-reference provider (or demonstrate an exact valid reuse mapping); place that exact schema/8 artifact in the existing V6 replay bundle; require full-root PASS for the exact bundle digest; persist/read back that same artifact by digest; then prove coordinator/admission/SIR. Keep schema/4 as a negative regression. No new proof engine, checker, store, admission path or parallel test harness.


## 21. Evidence-backed V2 element input — next semantic integration gate

The environment-derivation fixture now exposes actual P_id baseline/expanded source/target projections, verified identity receipts, the counterfactual scope/evidence snapshot and the P_id denial certificate. A focused V2 element-input test derives participant projection digests and typed source-boundary bindings from those actual projections, binds the denial certificate proof_ref to its CA participant, anchors the exact relation_ref, resolves preconditions to READY_FOR_PROOF_CHECK, builds the upgraded relation constraint and validates the updated scope. This is a closed V2 input-construction substep, not a full schema/8 semantic result.

Code/test checkpoint 128b3f9638cab7b05e596ca4c42fabe8a2bd4c6ba7ce4d6fed71d2f0fa438c4f; CI 52430942199 SUCCESS, all five jobs; Python 3.11/3.12/3.13 each 1027 passed, 7 skipped, 1 warning; PostgreSQL 16 84 passed; Alpha Compose/API validation passed.

Next: compose the evidence-backed V2 element and actual environment binding into the existing schema/8 root builder and artifact; build the manifest from the same actual projections/receipts/denial proof; invoke the full semantic evaluator and require independent recomputation to match. Then close source-attestation for all 13 local R01 role/subject refs, exact full-root V6 PASS, same-artifact PostgreSQL readback, coordinator/admission/SIR and the adversarial matrix. Do not treat the structural root-builder fixture's synthetic V2 element as evidence.
