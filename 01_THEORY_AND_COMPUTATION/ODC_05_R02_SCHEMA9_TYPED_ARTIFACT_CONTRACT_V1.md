# ODC-05 R02 — Shared Schema/9 Relation Artifact Contract Freeze

- Status: **R02 DESIGN CONTRACT FROZEN; IMPLEMENTATION NOT YET ACCEPTED**
- Date: 2026-12-31
- Authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`
- Active branch: `research/r01-current-recovery-2026-12-29`
- Parent checkpoint: `afd8370676f5ad03eeef8da05d52bedab095d8d503b9b1bf2bd6d5c7504c2af8`
- Canonical owners: `relation_semantics.py`, `ecological_relation_semantics.py`, `ecological_relation_replay.py`; existing relation tests.
- Scope: one shared, versioned ecological relation artifact envelope; the only variant implemented in this increment is R02.

## 1. Source-theory invariants

R02 is not a synonym for environment change. It is the relation in which an already established source A, under an explicitly anchored environment transition, undergoes reorganization/collapse/breakage of its former minimum-complete P(S) core, causing irreversible category alienation and loss of A's former identity at the current logic layer; one or more successor structures B_i are generated with independently established P(S)/P_id and no identity inheritance from A. The transition is logically necessary within the declared finite model/evidence scope.

The exact nearest-neighbor boundary is:
- R01: A's former P(S) core remains complete and its identity is preserved; new independent B_i are added.
- R02: A's former P(S) core is broken and its identity/category is irreversibly alienated; B_i are new independent identities.
- Same-identity state/attribute update: insufficient for R02.

The V1.0 source text (printed pp. 658–661) requires R(S_n) to be derived from participants' exclusive P(S) boundaries and their inter-structure boundary, not by decomposing the relation name. Relation constraints remain external to each participant's P(S). Denying a retained necessary R(S_n) element must collapse the relation and independently establish the applicable participant identity collapse/category alienation or a typed category-boundary misalignment. Relation collapse and participant identity/category impact are separate proof facts.

## 2. Live code audit facts

At parent checkpoint `afd8370676f5ad03eeef8da05d52bedab095d8d503b9b1bf2bd6d5c7504c2af8`:
- `EcologicalRelationKind.ENVIRONMENT_EVOLUTION`, global ID 2 and work-unit R02 already exist.
- `EcologicalRelationProofInputs` already has partial R02 proof-ref slots: source-core-breakage, source-categorical-alienation, per-target identity non-inheritance, and transition-necessity refs.
- The resolver checks those refs, but `EcologicalRelationConstraint` and `EcologicalRelationPreconditionResult` do not carry a canonical R02 semantic transition frame; R02 information can be lost between input resolution and artifact construction.
- `verify_ecological_relation_semantics` dispatches R01 and bounded global #5/#6 only. R02 has no evaluator and remains fail-closed.
- Artifact schema/5–8 is R01-specialized: schema/5–8 require `EcologicalEnvironmentDerivationArtifactBinding`; schema/8 additionally requires R01-specific witness coverage and schema/7–8 role/subject validation. These contracts must not be relaxed or reinterpreted.
- Existing shared `EcologicalRelationObligationBinding`, source-attestation closure, ProofCertificateV2/V6, PostgreSQL store, Coordinator, AdmissionGate and SIR are the canonical shared path. No new engine/store/worker/admission/harness is authorized.

## 3. Schema/9 decision

Introduce **one shared discriminated relation artifact envelope** in the existing `ecological_relation_replay.py` artifact owner. Schema/9 is not a new R02-only artifact schema. It has:
1. The common immutable relation frame already represented by the artifact: tenant, scope, relation ref/kind, ordered participant identities, R(S_n) basis/assignment digests, obligation kinds/required proof refs, scope/evidence/rule anchors, ProofCertificateV2 digest, participant P_id bindings and typed source-proof bindings.
2. One `relation_semantic_binding` envelope with an explicit relation-kind discriminator, variant schema identifier, canonical typed variant body and content digest. A strict variant registry/parser validates that the discriminator, variant schema and concrete typed payload agree. Add R03–R11 variants to this same union/registry only when their work unit is active; do not create relation-specific artifact envelopes.
3. One generalized, versioned obligation-witness manifest for schema/9. It binds witness facts to the same relation frame and validates exact obligation-kind/subject coverage from the active relation contract. Keep the schema/8 manifest reader and R01 coverage validator unchanged.
4. A root-assignment commitment to the semantic-binding digest and witness-manifest digest, plus proof-reference frame binding to the same common frame. Proof refs remain single-source in the obligation bindings; the semantic binding carries typed transition facts and their digest, not a second mutable copy of the same proof-ref list.

Schema/8 remains a fully supported immutable legacy contract for R01. Do not migrate, rewrite, reserialize or silently reinterpret any accepted schema/8 artifact, certificate, digest, witness manifest or R01 root. New R02 artifacts use schema/9 only. Schema/9 must reject R01 payloads unless a separately versioned R01 schema/9 variant is deliberately introduced in a future change; this R02 increment does not do so.

## 4. R02 typed semantic-binding variant

The R02 variant must bind, at minimum:
- `source_ref` and one-or-more `successor_refs`, with exact participant coverage and no duplicate/alias identity;
- the complete existing `EcologicalEnvironmentParameterBoundaryV1` digest/body, preserving its baseline and expanded scope, object-domain, evidence and rule anchors, plus logic layer, precision, limiting standard, application range, time window and rank;
- an explicit ordered transition frame `Γ0 → Γ1`, including baseline/expanded anchor digests and a transition-order digest; no implicit ordering inferred from names or timestamps;
- the source's pre-transition P(S)/P_id identity projection digest and a separately typed source transition/category-alienation result digest. The latter is not asserted to be the same continuing P_id identity and must not be represented as an ordinary state update;
- independent successor P_id binding digests, one per successor, matched to the existing participant identity bindings;
- a digest of the R02 obligation/witness frame.

The source's pre-transition P_id proof is the existing role-bound P_ID receipt for A, nested under the source-core-breakage proof edge. Its existing `EcologicalProofReferenceAttestation` carries `source_scope_snapshot` and `source_evidence_snapshot`; this is the Γ0 identity proof, not a new identity system. Successor P_id receipts are independently attested at Γ1. The semantic evaluator must match `source_identity_before_digest` to A's baseline identity-record projection digest and each successor projection digest to its own current P_ID identity record. Admission must validate A against the nested baseline scope/evidence and B_i against the expanded/current scope.

The R02 frame V2 also carries an explicit transition-order proof ref and one typed successor proof binding per B_i, each mapping that exact successor to its non-inheritance proof ref and transition-necessity proof ref. The old unbound flat R02 proof-ref tuples are rejected. The generic obligation bindings are derived from these role/subject mappings and remain bound to the same frame; no proof reference may be reused across distinct roles.

The common `EcologicalEnvironmentParameterBoundaryV1` may be reused as the environment anchor, but it is not itself proof of source identity evolution, core breakage, successor independence, non-inheritance or necessity.

## 5. Finite R02 obligation/witness contract

The active R02 obligation registry must cover:
- environment transition anchored;
- source identity before transition;
- source core breakage;
- source category/identity alienation;
- successor identity independence (per successor);
- identity non-inheritance (per successor);
- transition necessity (per successor or one explicitly justified shared necessity proof);
- R(S_n) derivation, establishment, minimality and non-substitutability;
- transition temporal order and scope/evidence/rule/parameter binding;
- exact denial of each retained R(S_n) element, relation collapse and independently evidenced participant CA/category-boundary impact;
- dependency closure.

Every witness entry is keyed by (obligation kind, exact subject ref); coverage must be exact, no missing or extra subject. The manifest and all witnesses are content-addressed and bound to the same Γ0→Γ1 frame. The finite candidate language, proof graph limits and resource budget remain explicit. Missing/incomplete evidence, unresolved category transition, scope drift or resource exhaustion returns UNKNOWN/INCONCLUSIVE, never FALSE or PROVEN.

## 6. Required R02 acceptance sequence

1. Typed input → precondition result → constraint preserves the exact R02 transition frame and recomputed assignment digest.
2. Schema/9 artifact serialization/deserialization and strict discriminant/variant validation; legacy schema/8 fixtures and digests remain byte-for-byte behaviorally unchanged.
3. Positive R02 case; nearest-neighbor R01 case (source core preserved); same-identity update counterexample; missing/tampered breakage, category alienation, successor P_id, non-inheritance, necessity, order, denial and A10-3 impact.
4. Scope/evidence/rule/parameter/time drift, source-attestation revocation, identity substitution, conflicting evidence, incomplete witness coverage and shared budget exhaustion fail closed.
5. Same schema/9 artifact through ProofCertificateV2 → isolated V6 replay → PostgreSQL digest/body/artifact-ref readback → existing Coordinator/AdmissionGate → exact SIR relation-gate binding.
6. Existing focused semantic/replay test owners, then required Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose CI. Freeze R02 immediately after all predicates pass; do not start R03 earlier.

## 7. Explicit non-goals

No R01 revalidation/rebuild; no schema/8 changes; no new certificate, proof engine, worker, source store, relation store, Coordinator, AdmissionGate, SIR or integration harness; no speculative implementation of R03–R11; no global relation scan. R08 arity ≥2 is addressed only when R08 becomes active. Global #5/#6 remain reused and #14 remains excluded from same-rank relation operations.


## 8. Implemented R02 precondition subgate — 2026-12-31

At verified HEAD `a8982903818a99d17342909e82b9e688822304f218c50c3ad30fa230340e2258`, the existing `relation_semantics.py` owner now contains:
- `EcologicalEnvironmentEvolutionTransitionFrameV2` with exact source/successor participant coverage, no positional source assumption, the environment parameter boundary, source-before identity digest, source transition result digest, transition-order digest and proof ref, and successor identity projection digests;
- `EcologicalEnvironmentEvolutionSuccessorProofBindingV1`, mapping each exact successor to distinct identity-noninheritance and transition-necessity proof refs;
- explicit R02 obligations `TRANSITION_NECESSITY` and `TRANSITION_ORDERED`;
- precondition target cardinality sourced from the typed successor list, not `participants[1:]`;
- typed frame propagation through inputs, precondition result and relation constraint, included in the proof-target assignment digest;
- required-proof closure inclusion, legacy unbound flat-ref rejection, exact successor subject coverage and proof-ref collision checks.

Existing tests cover source not being the first participant, multi-successor frame coverage, invalid successor proof coverage, schema-version mismatch, explicit R02 obligation registration and assignment-frame propagation.

CI [52813861961](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52813861961) passed 5/5, including Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose.

**This is only the R02 typed-precondition subgate. It does not mean R02 is accepted.** The schema/9 shared artifact envelope, generic witness manifest V2, PostgreSQL parser, V6 bundle hydration, baseline-source AdmissionGate handling, R02 evaluator and end-to-end acceptance remain open.

## 9. Temporal identity and shared proof-path decision

R02 source A is proven as an identity at Γ0; each successor B_i is proven as an independent identity at Γ1. Reuse the existing nested-baseline P_ID attestation mechanism (`parent_proof_ref`, `source_scope_snapshot`, `source_evidence_snapshot`) for A and the existing P_ID receipts/attestations for B_i. Extend the existing AdmissionGate participant-identity verification to validate A against the nested baseline scope/evidence and B_i against the expanded/current scope. The same identity contracts, receipt verifier, revocation snapshot, ProofCertificateV2/V6, PostgreSQL store, Coordinator, AdmissionGate and SIR remain the only infrastructure. No parallel identity/proof/store/worker system is allowed.


## 10. Implementation checkpoint — 2026-12-30 21:08Z

The frozen schema/9 contract now has a component implementation in the canonical shared owners, verified at code/test HEAD `f39d9139d3dfaae0221371c01730051fb44f63f28236dbec2eaf5a9134adb744`. CI [52840244448](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52840244448) SUCCESS 5/5 (Python 3.11/3.12/3.13 each 1043 passed, 7 skipped, 1 warning; PostgreSQL 16 and Alpha acceptance succeeded).

Implemented components: schema/9 artifact envelope; strict R02 semantic-binding discriminator/parser; generic witness manifest V2; proof-reference semantic-binding and manifest digest commitments; root assignment commitments and shared active-obligation root composer; PostgreSQL parser dispatch for V2 and semantic binding; V6 bundle strict hydration and derived-digest checks; schema/8 compatibility defaults. The shared root composer rejects independent-rank #14.

This is not the acceptance sequence in §6 completed. In particular, a positive R02 artifact has not yet passed actual PostgreSQL durable put/get, isolated V6 source closure, Coordinator, temporal AdmissionGate and SIR. R02 evaluator and Γ0/Γ1 admission remain open; no R02 acceptance or freeze is claimed. Preserve schema/8 R01 immutably.



## 9. R02 semantic evaluator and temporal admission integration — 2027-01-01

**Verified code checkpoint before this documentation update:** branch \`research/r01-current-recovery-2026-12-29\`; HEAD \`d66eb70ff7d9832995bd31ac4620e5776686ee4bd18ea89bcb8c629036ba6fec\`; repository API \`pushed_at=2027-01-01T02:20:06Z\`; CI [53075031457](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53075031457) SUCCESS 5/5. Python 3.11/3.12/3.13 each 1047 passed, 7 skipped, 1 warning; PostgreSQL 16 tenant/RLS/store integration 86 passed; Alpha Compose/API acceptance passed.

### Implemented candidate components

- **R02-SEM-EVAL:** the existing \`ecological_relation_semantics.py\` owner now dispatches an R02 evaluator. It requires schema/9, the typed Γ0→Γ1 frame, the R02 semantic binding, manifest V2, the relation-root certificate and complete verified local-proof closure. It recovers source A only from the nested baseline P_ID attestation under the source-core-breakage edge; it independently projects each successor B_i against the expanded Γ1 scope. It binds the participant projection digests into each V2 R(S_n) element, checks exact \`(obligation_kind, subject_ref)\` manifest coverage and independently recomputes the witness facts. Missing/ambiguous baseline evidence, conflicts, incomplete source closure and coverage gaps remain INCONCLUSIVE/CONFLICT; contradictory typed facts are rejected.
- **R02 role/subject contract (candidate canonical names):** \`PARTICIPANT_P_ID_IDENTITY\`; \`R02_PARTICIPANT_IDENTITY_INDEPENDENCE\`; \`R02_RSN_ELEMENT_ESTABLISHMENT\`; \`R02_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING\`; \`R02_RSN_ELEMENT_DENIAL_COLLAPSE\`; \`R02_PARTICIPANT_P_ID_DENIAL\`; \`R02_RSN_ELEMENT_NON_SUBSTITUTION\`; \`R02_ENVIRONMENT_PARAMETER_ANCHOR\`; \`R02_SOURCE_CORE_BREAKAGE\`; \`R02_SOURCE_CATEGORICAL_ALIENATION\`; \`R02_TARGET_IDENTITY_NONINHERITANCE\`; \`R02_TRANSITION_NECESSITY\`; \`R02_TRANSITION_ORDER\`. Proof-ref aliasing across roles is rejected. Parameter/source/order semantic fact digests are bound to the typed boundary/transition frame.
- **R02-ADM-TEMPORAL:** the existing AdmissionGate accepts the schema/9 envelope and separates identity validation by temporal scope: A is read back from the existing identity store and verified against its nested Γ0 scope/evidence P_ID attestation; every B_i is verified independently against Γ1. No second identity store or P_ID verifier is introduced.
- **R02-V6-INT:** schema/9 is recognized by the existing V6 trust-profile verifier. The existing Coordinator sends R02 through the same worker-verified V6 bundle store and transitive local source-proof closure used by R01. AdmissionGate has an explicit candidate-mode switch, **default false**, and only permits that mode for R02; public/default admission remains fail-closed until R02 is formally accepted.
- Tests were added to the existing semantic, replay/trust-profile, AdmissionGate and Coordinator suites. A time-dependent protocol test was made deterministic by fixing its test clock; no production protocol behavior was changed.

### Acceptance boundary — R02 remains ACTIVE / NOT ACCEPTED

This checkpoint verifies implementation components and the complete existing CI suite. It does **not** yet prove a positive source-grounded schema/9 artifact from end to end. The following remain open:

1. A positive R02 artifact fixture containing the actual nested Γ0 source P_ID attestation, independent Γ1 successor P_ID attestations, all role/subject-bound local source proofs, typed V2 R(S_n) elements, exact V2 witness manifest and root certificate. It must produce semantic PROVEN without monkeypatching or synthetic proof-ref substitution.
2. Same-artifact isolated V6 PASS and durable PostgreSQL put/get-by-digest/body/certificate parity for schema/9.
3. Coordinator PROVEN, AdmissionGate SATISFIED in the explicit acceptance candidate harness, then the default public/formalized path after freeze, and authorized SIR handoff.
4. The R02 negative/adversarial matrix: nearest-neighbor R01 derivation exclusion, same-identity ordinary update exclusion, wrong Γ0/Γ1 scope, missing/ambiguous baseline, P_ID conflict/revocation, transition-order drift, witness omission/aliasing/tamper, source proof tamper, UNKNOWN/INCONCLUSIVE, budget exhaustion and store-integrity failure.

R01 remains ACCEPTED/FROZEN; schema/8 remains unchanged. R02 remains the sole ACTIVE relation. R03–R11 remain sequentially blocked. #14 \`LOGICAL_ABSOLUTE_DOMAIN\` remains excluded from the thirteen same-rank relations and is not an ODC-05 close condition.

**Next single engineering task:** build the positive R02 same-artifact fixture by adapting the existing V6/P_ID/attestation fixture owners (do not fork the R01 harness), then exercise the new evaluator and Γ0/Γ1 AdmissionGate against that exact artifact. Only after that positive semantic proof should the same artifact proceed to PostgreSQL/V6/Coordinator/SIR acceptance.


## 11. R02 source-transition V3 and proof-fact anchoring — 2027-01-01

This section supersedes the earlier component-level V2 frame description for R02 semantic acceptance. The shared Schema/9 envelope remains the single relation artifact envelope; this is a typed R02 semantic-binding refinement, not a second artifact or proof system.

- The accepted Schema/9 R02 semantic-binding variant is now lcse-r02-environment-evolution-frame/3, backed by EcologicalEnvironmentEvolutionTransitionFrameV3 and EcologicalEnvironmentEvolutionSourceTransitionResultV1.
- The typed source-transition result separately binds the source identity/core before digest, source core after digest, source category before/after refs, distinct core-breakage and category-transition witness digests, logic-layer ref, and distinct local proof refs. The source-core and category-alienation facts therefore cannot be collapsed into one generic transition digest.
- Schema/9 artifact validation and the R02 semantic evaluator require frame V3. Frame V2 remains available only for historical/component parsing; it is not admissible for Schema/9 R02 semantic acceptance.
- R02 source proof roles are admitted by the existing EcologicalProofReferenceBinding. Every R02_* local source role must carry a semantic-fact digest. The local EcologicalProofReferenceAttestation checks that digest against the actual ProofCertificateV2 source-root assignment, which is itself bound by the signed target contract and V6 source closure.
- Schema/9 P_ID identity proof references must carry the exact P_ID projection digest as their semantic-fact digest. The P_ID receipt attestation independently checks the digest against the signed identity record; the semantic evaluator compares each digest to the independently recovered source/successor projection.
- Schema/9 proof-reference nodes are validated against the exact shared relation frame, environment-parameter boundary digest, semantic-binding digest, witness-manifest digest, role, subject and semantic fact. The Schema/8 R01 manifest path remains distinguishable and unchanged.
- Existing tests now cover V3 typed-frame validation/round-trip, PostgreSQL payload hydration, R02 role and semantic-fact binding, P_ID projection binding, local source-root fact anchoring, temporal AdmissionGate frame handling and witness-role collision rejection.

Verified code/test checkpoint before this documentation commit: branch research/r01-current-recovery-2026-12-29, HEAD c6a0e29b0f764177eff6764eb9e13e130057e13b9f4a1ff6d58fb7cba61c5357, repository API pushed_at=2027-01-01T04:12:59Z. CI [53086897071](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53086897071) SUCCESS 5/5: Python 3.11/3.12/3.13 each 1054 passed, 7 skipped, 1 warning; PostgreSQL 16 tenant/RLS/store integration 86 passed; Alpha Compose/API acceptance 86 passed.

**Acceptance boundary:** this is a component implementation and regression checkpoint only. It does not establish a positive source-grounded Schema/9 R02 artifact, R02 ACCEPTED/FROZEN, or ODC-05 closure. The next single task remains the positive source-grounded fixture using the existing V6/P_ID/attestation fixture owners. R01 Schema/8 remains immutable; R03–R11 remain sequentially blocked.


## 12. Canonical R02 source-proof fact commitments and multi-subject root composition — 2027-01-01

### 12.1 Every R02 source-proof role has an independently recomputed semantic fact

A non-empty `semantic_fact_digest` is not sufficient. The relation semantic evaluator recomputes the expected digest for every participant identity and every R02 local-proof role, then compares it with the attested `EcologicalProofReferenceBinding.semantic_fact_digest`. Any mismatch is `INCONCLUSIVE`; no role may pass merely because its role name, subject, or V6 receipt exists.

| Proof role | Required `semantic_fact_digest` |
|---|---|
| `PARTICIPANT_P_ID_IDENTITY` | Exact participant projection digest from the corresponding Γ0 source receipt or Γ1 successor receipt |
| `R02_PARTICIPANT_IDENTITY_INDEPENDENCE` | `digest({"schema":"lcse-r02-participant-identity-independence-fact/1","participant_ref":subject,"participant_projection_digest":own_projection,"other_participant_projection_digests":sorted_peer_projection_pairs,"relation_constraint_basis_digest":basis_digest})` |
| `R02_RSN_ELEMENT_ESTABLISHMENT` | Exact typed element `constraint_body_digest` |
| `R02_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING` | `digest({"schema":"lcse-r02-scope-evidence-rule-parameter-binding-fact/1","scope_id":scope_id,"scope_basis_digest":scope_basis_digest,"evidence_snapshot_digest":evidence_digest,"rule_snapshot_digest":rule_snapshot_digest,"parameter_boundary_digest":boundary_digest})` |
| `R02_RSN_ELEMENT_DENIAL_COLLAPSE` | Exact typed element `denial_witness_digest` |
| `R02_PARTICIPANT_P_ID_DENIAL` | `digest({"schema":"lcse-r02-participant-p-id-denial-fact/1","relation_ref":relation_ref,"element_ref":element_ref,"participant_ref":subject,"denial_witness_digest":denial_digest,"counterfactual_scope_digest":scope_digest,"counterfactual_evidence_snapshot_digest":evidence_digest,"counterfactual_object_domain_digest":object_domain_digest,"counterfactual_relation_basis_digest":relation_basis_digest,"effect":"PARTICIPANT_IDENTITY_COLLAPSED"})` |
| `R02_RSN_ELEMENT_NON_SUBSTITUTION` | Exact typed element `non_substitution_witness_digest` |
| `R02_ENVIRONMENT_PARAMETER_ANCHOR` | Exact `EcologicalEnvironmentParameterBoundaryV1.boundary_digest` |
| `R02_SOURCE_CORE_BREAKAGE` | Exact `source_transition_result.core_breakage_fact_digest` |
| `R02_SOURCE_CATEGORICAL_ALIENATION` | Exact `source_transition_result.category_alienation_fact_digest` |
| `R02_TARGET_IDENTITY_NONINHERITANCE` | `digest({"schema":"lcse-r02-target-identity-noninheritance-fact/1","source_identity_before_digest":source_identity_digest,"successor_ref":subject,"successor_identity_projection_digest":successor_projection_digest,"noninheritance_proof_ref":proof_ref})` |
| `R02_TRANSITION_NECESSITY` | `digest({"schema":"lcse-r02-transition-necessity-fact/1","successor_ref":subject,"successor_identity_projection_digest":successor_projection_digest,"transition_order_digest":transition_order_digest,"necessity_proof_ref":proof_ref})` |
| `R02_TRANSITION_ORDER` | Exact `frame.transition_order_digest` |

All `digest(...)` expressions use the repository's canonical `eag_ps.digest` encoding. The exact keys and values above are part of the schema/9 contract. The source certificate root assignment must carry the same digest; the local source attestation and signed V6 source-revalidation receipt must authenticate that source certificate. The relation evaluator then independently recomputes the expected value from the typed relation frame, scope, evidence, element and participant projections.

### 12.2 Relation rule snapshot and source replay bundle are distinct commitments

`relation_rule_snapshot_digest` in the R02 frame and relation artifact refers to the published relation-level rule snapshot used for the R02 obligation expressions and relation root. Each local source proof is independently authenticated by its `EcologicalProofReferenceAttestation`, `source_replay_bundle_digest`, and signed `source_revalidation_receipt.input_bundle_digest`; these bind the source task's own frozen scope/evidence/rule inputs.

Do not create a digest cycle by embedding a boundary-dependent `semantic_fact_digest` as a constant in a finite-rule expression whose own digest is included in that same relation-level rule snapshot. The positive fixture must freeze the relation-level frame inputs and use the existing source-attestation/V6 closure contract to authenticate local source proofs. Where source proof replay uses a distinct source snapshot, keep that snapshot bound by its source replay bundle and receipt; never substitute it for `relation_rule_snapshot_digest`. This is a separation of commitments within the shared V6/proof infrastructure, not a second proof engine.

### 12.3 Schema/9 obligation/root composition

- The shared proof-reference output now carries `semantic_binding_digest`; the schema/9 obligation expression copies it from the proof-reference leaf into `relation_semantic_binding_digest`.
- Root composer V4 accepts multiple witness-bearing obligation nodes for one `obligation_kind`, with at least one node for every expected kind and the existing bounded input budget. This is required when the manifest contains several `subject_ref` values for a single obligation kind.
- Exact `(obligation_kind, subject_ref)` manifest coverage remains independently recomputed by the semantic evaluator. Root composition alone is not acceptance.
- These are refinements of the shared Schema/9 artifact, proof-reference and root-composition path; no per-relation engine or proof store is introduced.

**Acceptance remains unchanged:** R02 is ACTIVE / NOT ACCEPTED until one real source-grounded Schema/9 artifact passes semantic evaluation, temporal AdmissionGate, same-artifact PostgreSQL roundtrip, V6, Coordinator, authorized SIR and the adversarial matrix.


## 13. Γ0 nested-attestation component checkpoint — 2027-01-02

The shared source-attestation fixture now verifies a component of the frozen §4 source-identity rule: the exact Γ0 P_ID receipt is carried by a role/subject/fact-digest-bound P_ID reference and nested beneath the R02 source-core-breakage proof ref through `parent_proof_ref`. The parent ProofCertificateV2 contains the matching reference node and consumes it from the parent root. The existing proof-source closure validator and pinned trust-profile P_ID/local-proof verifiers check the nested edge, signed Γ0 receipt, source target contracts and source revalidation receipts. Negative cases reject expanded-A receipt substitution, wrong parent ref, forged Γ0 receipt signature and forged local source revalidation signature.

This is a component test only. The new R02 source attestations are constructed in the shared fixture callback after its existing V6 run; they are checked by the pinned trust-profile verifiers but are not themselves passed through isolated V6 replay. The fixture-only post-source-core observation and category digests are not actual Γ1 counterfactual P_ID denial/category witnesses. The expanded-A scaffold is not used as an R02 source identity or as a successor identity. Therefore §6 positive-artifact acceptance remains open and R02 remains ACTIVE / NOT ACCEPTED.

Verified HEAD `3322e57d884c147d28f9cd908b3026aed3f33b7529cb538e8d271044f7201417`; API `pushed_at=2027-01-02T03:39:38Z`; CI [53243289706](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/53243289706) SUCCESS 5/5 (Python 3.11/3.12/3.13 each 1057 passed, 7 skipped, 1 warning; PostgreSQL 16 86 passed; Alpha 86 passed).

Next required proof work is the actual Γ1 counterfactual source-core denial node, rooted in the exact Γ0 P_ID receipt and replayed through the existing V6 worker, plus the separately evidenced category-alienation witness. Both remain inside the same R02 Schema/9 artifact and shared proof path; no parallel infrastructure is authorized.
