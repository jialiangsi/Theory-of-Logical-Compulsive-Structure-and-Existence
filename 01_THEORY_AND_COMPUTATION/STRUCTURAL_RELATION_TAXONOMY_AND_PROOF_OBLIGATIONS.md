# Structural relation taxonomy and proof obligations from LCSE V1.0

Status: theory-to-engineering extraction. This document records the source taxonomy; it does not claim that all relation kinds are already formalized or implemented.

## 1. Foundational separation: P(S) is not R(Sn)

The source distinguishes three separate objects:

- `P(S)`: the minimal complete core logical requirement set that maintains one structure's own identity.
- `R`: the objective relation itself between two or more already-established independent structures.
- `R(Sn)`: the minimal complete relation-constraint requirement set that maintains the identity of relation R in its anchored scope.

`R(Sn)` must not be inserted into any participant's `P(S)`. The relation itself must not be inserted into its own relation-constraint set. Deriving relation requirements merely by splitting the relation's verbal definition is circular reasoning. Relation constraints must instead be derived from the participants' P(S) exclusive boundaries and the logical boundary between the participants.

Each relation-constraint candidate must pass the source's two-way/two-dimensional double-negation procedure: denying the relation must collapse the relation and affect at least one participant's identity/category; denying each candidate relation requirement must independently collapse the relation and affect at least one participant; then test non-substitutability and exclusive boundary before admitting it to R(Sn). Redundancy is not inferred from causal linkage or mutual dependence; only complete coverage/equivalence of the same exclusive boundary can establish redundancy.

## 2. Thirteen ecological relation forms

| # | Relation | Distinguishing logical condition | Key exclusion / boundary |
|---:|---|---|---|
| 1 | `LOGICAL_ENVIRONMENT_DERIVATION` | A remains identity-complete under anchored extra environment parameters; one or more independent B/C structures necessarily emerge; A's P(S) remains unchanged. | B is not part of A's P(S); A is not transformed. |
| 2 | `LOGICAL_ENVIRONMENT_EVOLUTION` | Under anchored environment parameters, A's core set is reorganized/collapsed/broken, causing category change; new independent B/C structures emerge. | A's former identity is not inherited by B; distinguish from derivation by whether A's P(S) is preserved. |
| 3 | `LOGICAL_NECESSARY_CAUSAL_POSITION_GENERATION` | Once cause-position A is established, A's own complete logical boundary necessarily generates effect-position B in a one-way, irreversible sequence without external environmental input. | B cannot precede or stand alone from A; B's empirical execution/observation failure does not retroactively negate A's ontological/logical establishment. |
| 4 | `LOGICAL_SET_RELATION` | A set-structure's P(S) elements can independently constitute complete substructures A1/A2; A's boundary covers theirs and A's operation necessarily carries them. | Child CA entails parent CA; parent CA need not entail child CA. Distinguish child identity from the external set relation. |
| 5 | `LOGICAL_BOUNDARY_MUTUAL_EXCLUSION` | Two established independent structures have completely conflicting exclusive boundaries in the same anchored logic layer, target and application range; establishing A necessarily zeros/invalidates B. | Root cause must be core exclusive-boundary conflict, not mere functional or empirical incompatibility. |
| 6 | `LOGICAL_BINARY_OPPOSITION` | A complete subset of boundary mutual exclusion in a closed binary universe: exactly A and B, same semantic basis, no middle state or third option, complete coverage. | Never infer binary opposition from ordinary A/non-A or an open universe. Both sides require synchronous reduction and proof. |
| 7 | `LOGICAL_CORRESPONDING_MAPPING` | An abstract ontology-level A necessarily maps under anchored application-layer parameters/precision/limits to one or more independent local structures B/C. | A's P(S) and identity remain unchanged; mapped structures are local to the application anchor and do not redefine A. |
| 8 | `LOGICAL_ISOMORPHISM` | Two or more independent structures have fully matching logical form, constraint rules and topology. | Their semantic bases, ontology boundaries and application ranges remain independent; isomorphism is not identity. The source also asserts transitivity of the isomorphism relation. |
| 9 | `LOGICAL_INTERACTION` | A's parameter/state change enters B as a legal input within B's local self-consistency boundary and necessarily changes B's parameters/output. | Can be one-way or two-way. If the input breaks B's core, classify the result under boundary mutual exclusion rather than ordinary interaction. |
| 10 | `LOGICAL_SYMBIOSIS` | In the same anchored logic layer, target and boundary, A and B are mutually necessary and sufficient; they arise and fail synchronously with no causal ordering. | Distinguish from causal-position generation by absence of one-way temporal order. Outside the anchored scope, each may stand independently. |
| 11 | `LOGICAL_FAMILY_STRUCTURE` | Independent structures share one fixed semantic basis or part of a lower-level core, then necessarily differentiate under distinct application layers, parameters or endorsement mechanisms. | Each family member retains independent P(S) and identity; shared ancestry does not make members identical. |
| 12 | `LOGICAL_PARASITIC_CONSTRAINT` | B exists as an independent structure, but its operating efficacy/stability/real-world effect is unidirectionally constrained by A's core; A's CA disables B's function. | A's CA does not cause B's ontological CA; B's parameter/function change does not reciprocally CA A. |
| 13 | `LOGICAL_RECURSION_SELF_REFERENCE_FEEDBACK` | A dynamic structure feeds its own output back as a legal input to its own core constraints, forming positive acceleration, negative divergence or dynamic-balance feedback. | Feedback must remain within A's local self-consistency boundary and preserve P(S); no unanchored self-reference paradox, and M1/M2 remain binding. |

## 3. The fourteenth item is not a same-rank relation

The source also lists `LOGICAL_ABSOLUTE_DOMAIN`, bringing the displayed catalogue to fourteen items. It is not an ordinary ecological relation between same-rank structures. It refers to the exclusive boundary of an independent-rank invariant structure that has completed structural self-proof. In the tool text's current stage it is explicitly only a logical placeholder until that self-proof closure is complete. Such a structure does not participate in same-rank ecological relation computation; it may only serve as an ultimate adjudication standard. Do not instantiate it as an ordinary same-rank relation edge.

## 4. General axioms and relation-graph constraints

1. Only formally established structures with complete, unchanged P(S) and no CA may enter ecological-relation reasoning.
2. Every relation must be derived from participant boundaries and their exclusive core constraints; empirical co-occurrence, functional similarity or LLM-suggested association is not proof.
3. Each relation and its R(Sn) are separately identified and anchored to logic layer, precision, limitation standard, application range, time and rank.
4. Multiple different relations may exist between the same structures under different anchored parameters/scopes. Relation identity and uniqueness must therefore be interpreted within the fixed scope/parameter tuple, not as a context-free single edge.
5. Temporal relations must preserve temporal ordering and irreversibility; non-temporal relations may have different restoration semantics.
6. Independent-rank invariant structures are excluded from same-rank relation operations.
7. Every relation must pass the relation-level double-negation and non-substitutability proof; an unproven candidate remains UNKNOWN/INCONCLUSIVE and is not admitted to the relation graph.
8. The relation graph is scoped: every node and edge carries the logic layer, precision, limit standard/application range and parameter-adjustment range. A relation proved in one scope is not reusable in another without impact analysis and revalidation.

## 5. Source taxonomy versus current NGM implementation

- Source taxonomy: thirteen same-rank ecological relation forms plus the special independent-rank logical-absolute-domain boundary item.
- Current NGM code recognizes all thirteen ecological kinds in `EcologicalRelationKind`. Global #5 boundary mutual exclusion and #6 binary opposition have executable formal semantics only within their declared bounded finite-domain contracts. They are not ODC-05-R05/R06.
- The remaining eleven same-rank kinds map to ODC-05-R01–R11. Their enum/schema presence is not formalization: each requires its own relation-specific semantic contract, canonical R(S_n), source-role proof coverage, independent root replay and acceptance.
- R01 now has schema/7 role/subject artifact validation, schema/3 explicit denial-proof-to-CA-participant mapping, schema/4 source-attestation role/subject checks, the typed relation-element counterfactual frame, counterfactual relation-basis recomputation, and the existing V6 source-task denial replay path. These are additive extensions of the existing ProofCertificateV2/V6 and PostgreSQL paths, not parallel engines.
- R01.3.3a is implemented and CI-green: the schema/7 validator maps all twelve canonical R01 obligations to explicit allowed roles and exact subjects and rejects generic fallback.
- R01.3.3b.1 is now implemented and CI-green: `build_ecological_relation_root_certificate_v2` assembles one canonical graph from existing proof-reference leaves, obligation nodes and the root node. It verifies exact participant identity binding, scope/rule-snapshot binding, direct proof-ref coverage, obligation-to-proof-node edges, root-to-obligation edges, active published RuleStore record/receipt digests, node budgets and ProofCertificateV2 validity; it computes the RuleProtocol digest. It does not authenticate source attestations or replace the V6 worker; those remain independently verified by the existing worker.
- The assembler is currently exercised by the bounded two-participant relation-root fixture. It is not yet an end-to-end schema/7 R01 builder for all twelve canonical obligations, and does not itself mint source attestations, the final typed artifact or signed target contract.
- R01.3.4 remains open: no accepted positive schema/7 relation-root replay over the complete twelve-obligation graph has been recorded. R01.3.5 remains open: the full PostgreSQL persistence → coordinator → admission → SIR handoff and adversarial/invalidation matrix is not accepted.
- R01 public availability remains `DECLARED_NOT_FORMALIZED`; a `READY_FOR_PROOF_CHECK` precondition result or a bounded source-task denial PASS is not relation PROVEN and must not open admission.
- Global #5/#6 remain the only two already-formalized same-rank relation kinds, bounded to their declared finite-domain semantics. ODC-05 remains open; SCO has not formally started.

## 6. Recommended implementation order

1. Formalize the shared relation proof kernel: participant P(S) status, relation identity, scope/rank/time binding, R(Sn), double-negation, non-substitutability, exclusive-boundary and CA impact proof obligations.
2. Formalize the first four implemented relation kinds against the exact source definitions, including derivation/evolution and causal/symbiosis disambiguation.
3. Implement compositional proof-ref bindings in ProofCertificateV2 and the independent checker; keep external dependency refs out of V2 unless a versioned ProofRegistry closure protocol is added.
4. Add proof-backed relation-graph storage, scope invalidation, relation status propagation and adversarial tests.
5. Add the remaining nine ecological relation kinds one by one, each with its own formal semantics and negative tests; do not map all types to one generic relation predicate.
6. Keep logical absolute domain outside same-rank relation computation until its separate self-proof is completed and approved.

## 7. Source locations

- Relation constraint set R(Sn), relation graph and relation taxonomy: main PDF pp. 657–668.
- Structural relation axiom A10-1 and identity/collapse formulas A10-2/A10-3: main PDF pp. 692–694.
- Relation category/parameter/rank/time boundary rules, especially the explicit distinction between derivation/evolution, causal/symbiosis, mutual exclusion/binary opposition and isomorphism/identity: main PDF pp. 718–726.
- Middleware RuleProtocol relation atoms for the first-wave relation kinds: main PDF approximately pp. 1833–1854.

## 8. Source RuleProtocol atom mapping

The main volume's middleware section supplies the following relation-atom IDs (pp. 1833–1854):

| RuleProtocol atom | Source rule ID | Relation |
|---|---|---|
| REL-01-ENV_DERIVATION | LFRE-CORE-016 | Environment derivation |
| REL-02-ENV_EVOLUTION | LFRE-CORE-017 | Environment evolution |
| REL-03-CAUSAL_POSITION | LFRE-CORE-018 | Necessary causal-position generation |
| REL-04-LOGICAL_SET | LFRE-CORE-019 | Set relation |
| REL-05-BOUNDARY_EXCLUSIVE | LFRE-CORE-020 | Boundary mutual exclusion |
| REL-06-BINARY_OPPOSITION | LFRE-CORE-021 | Binary opposition |
| REL-07-CORRESPONDING_MAPPING | LFRE-CORE-022 | Corresponding mapping |
| REL-08-ISOMORPHISM | LFRE-CORE-023 | Isomorphism |
| REL-09-INTERACTION | LFRE-CORE-024 | Interaction |
| REL-10-SYMBIOSIS | LFRE-CORE-025 | Symbiosis |
| REL-11-FAMILY_STRUCTURE | LFRE-CORE-026 | Family structure |
| REL-12-PARASITISM | LFRE-CORE-027 | Parasitism / constraint |
| REL-13-RECURSION_FEEDBACK | LFRE-CORE-028 | Recursion / self-reference feedback |
| REL-14-ABSOLUTE_DOMAIN | LFRE-CORE-029 | Special independent-rank absolute-domain boundary |

The source RuleProtocol entries define required schema fields and formal boolean consistency constraints (for example, `relation_valid` must equal the conjunction of the relevant flags). These are useful protocol contracts and rule-atom schemas, but a caller-supplied set of booleans is not an independent proof that the relation is true. The runtime must derive the flags from typed participant structures, P(S) certificates, anchored parameters, evidence and a relation-specific R(Sn) proof; it must not trust an LLM or API client to set `relation_valid=true`.

The current NGM code has not implemented all fourteen RuleProtocol atoms. It has first-wave schemas for four ecological kinds and reserves the absolute-domain item. The nine other ecological forms remain an explicit implementation backlog, and the absolute-domain atom remains non-operational pending its separate self-proof.


### 8.1 Generic graph relations are a different vocabulary

The NGM module also defines a generic `RelationKind` vocabulary (composition, subordination, dependency, constraint, mutual exclusion, equivalence, substitution, mapping, cooperation, competition, causality, temporal and spatial). This is a general graph/relationship vocabulary and is not the same taxonomy as the thirteen LCSE ecological relation forms. For example, generic `MUTUAL_EXCLUSION` is not automatically a proven `LOGICAL_BOUNDARY_MUTUAL_EXCLUSION`, and generic `CAUSALITY` is not automatically `LOGICAL_NECESSARY_CAUSAL_POSITION_GENERATION`. Mapping between them requires an explicit, scope-bound proof contract.



## ODC-05 work-unit mapping (do not confuse with global taxonomy numbering)

The global taxonomy IDs above are stable and include all thirteen same-rank relations. The ODC-05 engineering register deliberately uses a compact R01–R11 sequence only for the eleven forms that remain to be formalized:

| ODC-05 work unit | Canonical global taxonomy ID | Canonical relation |
|---|---:|---|
| R01 | 1 | Environment derivation |
| R02 | 2 | Environment evolution |
| R03 | 3 | Necessary causal-position generation |
| R04 | 4 | Set relation |
| R05 | 7 | Corresponding mapping |
| R06 | 8 | Isomorphism |
| R07 | 9 | Interaction |
| R08 | 10 | Symbiosis |
| R09 | 11 | Family structure |
| R10 | 12 | Parasitic constraint |
| R11 | 13 | Recursion/self-reference feedback |

Global taxonomy #5 (boundary mutual exclusion) and #6 (binary opposition) are not omitted: they are the two finite-domain relations already carrying executable formal semantics. `LOGICAL_ABSOLUTE_DOMAIN` / RuleProtocol REL-14 is a distinct independent-rank reserved boundary, not a fourteenth same-rank edge. Persist and serialize canonical relation IDs/names; ODC work-unit labels are planning identifiers only.



## 9. Unified meta-logic relation-calculation standard

This taxonomy is subordinate to the shared `R_meta` contract in `UNIFIED_META_LOGIC_AND_STRUCTURAL_OPERATION.md`. SRC-001 Criteria 10 (pp. 722–726) makes relation classification a rigid category decision, not a fuzzy similarity score:

- First establish each participant independently with complete, unchanged `P(S)` and no CA; then bind rank, logic layer, semantic basis, target, precision, limiting standard, application range, time and parameter-adjustment range.
- Distinguish relation ontology `R`, relation constraints `R(S_n)`, and participant identity `P(S)`. Element content may overlap across layers, but logical role, proof target and validity boundary never merge.
- Derive `R(S_n)` only from participant-exclusive core boundaries and the inter-structure boundary. Deriving it from the relation's own verbal definition is circular and invalid.
- Perform relation-level double-negation, then constraint-level double-negation for every candidate; require relation collapse and participant CA/category-boundary failure. Next prove non-substitutability and exclusive boundary. Do not mark mutually causal/chain-linked elements redundant without complete exclusive-boundary coverage proof.
- A relation result is local to its frozen frame. Parameter/rank/time/scope/evidence/semantic changes require a new frame and dependency-directed revalidation.

The thirteen global IDs map to ODC-05 units as follows: global #1→R01, #2→R02, #3→R03, #4→R04, #7→R05, #8→R06, #9→R07, #10→R08, #11→R09, #12→R10, #13→R11. Global #5 (boundary mutual exclusion) and #6 (binary opposition) retain their existing separately formalized semantics and are included in the global thirteen-kind acceptance matrix; they are not additional R01–R11 units. `LOGICAL_ABSOLUTE_DOMAIN` remains the reserved independent-rank item outside the thirteen.

The canonical distinction tests are in Section 11 of the unified meta-logic document. They are necessary semantic discriminators, not proof acceptance by themselves. Each relation also requires the shared relation-level/constraint-level proof gates and its own canonical `R(S_n)` graph. Current availability is unchanged: only #5/#6 are FORMALIZED; all other ecological kinds remain DECLARED_NOT_FORMALIZED until their individual ODC unit is accepted. READY_FOR_PROOF_CHECK is not PROVEN and must not open admission.


## 11. Live engineering checkpoint — R01.3.3b.1 (2026-12-28 JST)

- Active branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`.
- Tested code/theory HEAD: `c188168fb790672c7e31eba72e76c961433b22553c96888805889a4d0c363cc5`.
- Repository API `pushed_at=2026-12-28T14:21:36Z`.
- CI [52314144219](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52314144219) SUCCESS: Python 3.11/3.12/3.13 each 1014 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose passed.
- The new assembler is a graph-level primitive only. It checks graph closure and RuleStore snapshot linkage; the existing V6 worker remains the source-attestation verifier and finite-rule replay authority.
- The next R01.3.3b work is to build the complete production schema/7 twelve-obligation graph from the existing typed proof inputs and trusted published rules, then bind the artifact and signed target contract. Do not recreate the already-present schema/7 role validator, schema/3 denial mapping, schema/4 attestation validator, V6 worker, ProofCertificateV2 or RuleStore.

## 10. Live engineering correction — 2026-12-28 JST

The status correction in Section 5 above is based on the live recovery branch, not the historical implementation snapshot:

- Latest fully tested code HEAD: `a3548140cc622f2c31822a46f709a781bb752d3105489aedb8ad2da73af117da`; code CI [52137762099](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52137762099) passed all five jobs (Python 3.11/3.12/3.13 each 1008 passed, 7 skipped; PostgreSQL 16 and Alpha Compose passed).
- R01.1 is accepted only for the bounded source-task P_id target-denial replay through the isolated V6 worker.
- R01.2 is accepted only for the schema/5 typed artifact and twelve-obligation graph shape/coverage.
- R01.3.1a is accepted for exact schema/5 obligation input closure. It does not bind source proofs to semantic roles/subjects or prove per-element A10-3 denial.
- R01.3 remains open for role/subject binding, each relation-element counterfactual denial, production rule/artifact construction and a positive schema-root V6 replay.
- R01.4 remains partial; R01.5 remains open. R02–R11 remain gated. ODC-05 is not closed and SCO has not formally started.
- The authoritative current subunit ledger is `00_PROJECT_CONTROL/OPEN_DOMAIN_APPLICATION_CLOSURE_WORK_UNITS.md` sections 15–18; the current continuation checkpoint is `00_PROJECT_CONTROL/LCSE_ENGINEERING_CONTINUATION_CHECKPOINT_2026-12-27.md`.


## 12. Live checkpoint — 2026-12-28 JST, b090a68

- Repository API `pushed_at=2026-12-28T14:37:58Z` at the tested code commit; active branch `research/r01-proof-certificate-v2-recovery-2026-12-27`; tested HEAD `b090a68f33e9cf27864c168423c35f4fa1120460db4c1359fcab7cfba2c85d06`. A fresh scan of all 22 branch HEADs confirmed this is the newest engineering branch. `main` is not the active baseline.
- CI [52317062819](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52317062819) SUCCESS: Python 3.11/3.12/3.13 each 1015 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose passed.
- The code now machine-checks the global taxonomy/work-unit crosswalk via `EcologicalRelationKind.global_id`, `odc05_work_unit_id`, and `is_same_rank_relation`. #1–4 → R01–R04; #5/#6 are bounded-formalized and have no R-unit; #7–13 → R05–R11; #14 is the special independent-rank `LOGICAL_ABSOLUTE_DOMAIN`, not a same-rank relation. Persisted identity remains `relation_kind.value`; numeric IDs are derived metadata.
- The R01.3.3b.1 assembler has been refactored to delegate relation-specific edge/subject validation to the existing artifact validator and to delegate source-attestation/finite-rule replay to V6. It checks graph assembly, participant identity/P_ID linkage, RuleStore snapshot linkage, coverage and generic certificate DAG validity. Missing leaves and disconnected root graph are rejected.
- R01.3.3b.1 is implemented/CI-green as a bounded two-obligation assembler only. Full schema/7 twelve-obligation builder (R01.3.3b.2), positive full relation-root V6 replay (R01.3.4), and PostgreSQL/admission/SIR/adversarial acceptance (R01.3.5) remain open. R01 remains PARTIAL; ODC-05 remains open; SCO has not started.


## 13. Live checkpoint — 2026-12-29 JST, 9ac7404

- Repository API `pushed_at=2026-12-28T17:05:58Z` (2026-12-29 02:05:58 JST); active branch `research/r01-proof-certificate-v2-recovery-2026-12-27`; tested HEAD `9ac7404705879d28c1e888662678d909aa3f29c03ca3eab5e505dd978ecbbd48`.
- CI [52343674579](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52343674579) SUCCESS: Python 3.11/3.12/3.13 each 1016 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.
- The existing R01 A10-3 source-task path now independently recomputes the participant P_id counterfactual from the scoped evidence snapshot, uses worker-pinned evidence revocation, binds the exact relation element and participant subject, and passes through the existing isolated V6 worker. This is source-task evidence only, not a complete relation-root proof.
- ProofCertificateV2 element-denial assignment validation now supports the required same-participant source/denied-target form when the exact denied constraint and relation-basis digests are present. The P_id verifier validates the relation semantic anchor through the typed `SemanticDomainSnapshot.bindings` collection.
- The global relation catalog remains #1–13 for ordinary same-rank relations; #5/#6 are bounded-formalized and are not R05/R06; #14 `LOGICAL_ABSOLUTE_DOMAIN` remains the independent-rank boundary. Persisted relation identity remains `relation_kind.value`.
- R01.3.3b.1 remains a bounded two-obligation assembler. Full schema/7 builder R01.3.3b.2, full relation-root V6 replay R01.3.4 and PostgreSQL/admission/SIR/adversarial closeout R01.3.5 remain OPEN. R01 is PARTIAL; ODC-05 is OPEN; SCO has not started.
