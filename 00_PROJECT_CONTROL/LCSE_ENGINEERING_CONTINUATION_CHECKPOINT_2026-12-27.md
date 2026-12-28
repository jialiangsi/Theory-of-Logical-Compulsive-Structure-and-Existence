# LCSE engineering continuation checkpoint — 2026-12-27

**Authority:** live GitHub repository API, current branch ancestry, source files, tests, and Actions. This checkpoint is a recovery record, not a claim that R01 or ODC-05 is accepted.

## Repository boundary

The only authorized repository for this work is `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`. Do not read, cite, clone, or modify the user's other repositories.

## Recovery ancestry and live metadata

- Repository API `pushed_at` at recovery: `2026-12-27T05:38:24Z`.
- Latest pre-recovery active engineering branch: `research/open-domain-application-closure-2026-12-26`.
- Latest pre-recovery HEAD: `e14235f85e0f6597d56597d7bb8e9f3752124fc4bcd93c9036f67ed77054b787`.
- Immediate parent: `c57b8e5b67fa3a0cc41ffe2a0a08fff139f0cec62666377a3e9de80bd78156a7`.
- Recovery branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`.
- Recovery code repair is based on the canonical `proof_certificate_v2.py` blob from the immediate parent, while retaining all other code from the latest HEAD.
- The previous HEAD's ProofCertificateV2 blob had 2,502 lines and duplicate top-level definitions. The restored canonical blob has 867 lines and one definition each for `ProofCertificateNodeV2`, `ProofCertificateV2`, `rule_protocol_digest_v2`, `build_p_id_identity_certificate_v2`, and `build_p_id_counterfactual_denial_certificate_v2`.

The repository default branch `main` is not the engineering baseline. Do not reset to the historical green SHA: it predates subsequent ODC/R01 work.

## Repairs committed on the recovery branch

1. Restore the single canonical ProofCertificateV2 module from the immediate parent of the corrupted append-only commit.
2. In `build_p_id_identity_certificate_v2`, use its declared `evidence_refs` argument consistently in node material, node payload and certificate aggregation. This removes the undefined `denial_evidence_refs` reference.
3. In `build_p_id_counterfactual_denial_certificate_v2`, keep source P_id evidence attached to the independently attested source identity certificate; the counterfactual denial node and its source-task certificate carry only `denial_evidence_refs`. The builder still verifies that source and denial evidence are both present in the supplied combined evidence set, and verifies the denial refs against the witness.
4. Extend `tests/nextgen/test_proof_certificate_v2.py` to assert the P_id identity evidence set and the separate counterfactual denial evidence set, including canonical payload round-trip.

## Exact current source-of-truth checks required on every resume

Always re-query:
- repository API `pushed_at`;
- all branch HEADs and commit timestamps;
- active recovery branch HEAD and ancestry;
- latest workflow runs, jobs and failure logs;
- work-unit ledger and code/test diffs since the last accepted checkpoint.

Never trust a SHA in this document without verifying it against GitHub. This file's code-repair checkpoint is the commit immediately before this documentation commit; resolve it from branch ancestry.

## Work-unit identity and duplicate-prevention registry

| Unit ID | Canonical responsibility | Existing owner modules | State at recovery |
|---|---|---|---|
| ODC-01 | Three-axis open-domain scope, local closure, expansion impact | `open_domain_scope.py`, `locality.py` | Existing implementation; do not recreate |
| ODC-02 | Structural information taxonomy and five-element evaluation | `structure_information_taxonomy.py`, `structure_information_evaluator.py`, `structural_type_taxonomy.py` | Existing implementation; integration gaps only |
| ODC-03 | Structural reduction/preclassification and branch selection | `eag_ps_discovery.py`, `structure_preclassification.py`, `structure_reduction_branch_adapter.py`, `temporary_local_ontology.py` | Existing bounded implementation |
| ODC-04 | P(S)/P_id identity projection, receipts, source attestations and trust | `eag_ps.py`, `ps_identity.py`, `ps_identity_sources.py`, `ps_identity_revocation.py`, `ecological_proof_reference_attestations.py` | Existing bounded implementation |
| ODC-05-R01.1 | Environment-derivation source-task counterfactual P_id denial replay | `proof_certificate_v2.py`, `proof_replay_bundle.py`, `proof_checker_worker.py`, `ps_identity.py` | Typed denial node, V6 frame and isolated worker dispatch already exist; certificate module repaired; acceptance pending |
| ODC-05-R01.2 | R01 schema/5 and 12 canonical proof obligations | `ecological_relation_replay.py` | Existing implementation and prior acceptance evidence; must rerun on repaired HEAD |
| ODC-05-R01.3 | R01 relation-root V6 independent replay | `ecological_relation_replay_service.py`, `proof_checker_worker.py`, `proof_replay_bundle.py` | Partial; not accepted |
| ODC-05-R01.4 | PostgreSQL persistence → coordinator → admission → SIR handoff | `postgres_ecological_relation_proof_artifact_store.py`, `ecological_relation_admission_coordinator.py`, `open_domain_sir_builder.py` | Components exist; complete end-to-end acceptance open |
| ODC-05-R01.5 | R01 adversarial/failure matrix | R01-specific tests across replay, identity, admission and persistence | Partial; not accepted |
| ODC-05-R02..R11 | Remaining eleven relation-specific formalization and independent acceptance | Existing relation taxonomy/gates plus one canonical implementation per relation | Not formally accepted; inspect before creating any unit |
| ODC-05-GLOBAL | Cross-relation boundary, composition and global thirteen-relation acceptance | `relation_semantics.py`, relation replay/checker and canonical relation ledger | Not accepted; only global #5/#6 have finite-domain formalized status |
| ODC-06/SCO | Structural computation orchestration and runtime | `operations.py`, `runtime.py`, `thinkgraph.py`, `target_stabilizer.py`, Event/protocol modules | Early components already exist; formal SCO phase must remain gated on ODC-05 closure |
| RELEASE | Packaging, trust, operations, security and production evidence | deployment, API, PostgreSQL, trust and observability modules | Production GA open |

The global taxonomy numbering is not ODC numbering: global #1–#4 map to R01–R04; global #7–#13 map to R05–R11. Global #5 boundary mutual exclusion and #6 binary opposition are separately formalized in bounded scope. `LOGICAL_ABSOLUTE_DOMAIN` is a reserved independent-rank boundary, not a fourteenth same-rank relation.

## R01 evidence boundary invariant

- Source identity certificate: carries the source participant's P_id evidence.
- P_id source proof attestation: independently verifies that source identity proof, receipt, contract, certificate and source scope.
- Counterfactual denial frame: separately binds the denied target, counterfactual scope snapshot and counterfactual evidence snapshot.
- Denial node and source-task proof certificate: carry only the denial-frame evidence refs.
- The builder verifies both evidence sets against the supplied combined evidence context; the worker independently resolves the frame and replays P_id in that counterfactual scope.

Do not merge these evidence domains into one undifferentiated node-level list. Do not create a second proof engine or a parallel V6 worker.

## Required next engineering sequence

1. Obtain green Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose CI on the repaired recovery branch. The existing CI workflow triggers on `main`, `research/**` and pull requests.
2. Re-run the focused ProofCertificateV2, P_id, counterfactual denial, local proof attestation and V6 worker tests; then the full matrix.
3. Re-validate R01.1/R01.2; do not reimplement the typed denial node or schema/5.
4. Complete and independently accept R01.3 relation-root replay, R01.4 durable PostgreSQL-to-SIR handoff and R01.5 adversarial matrix.
5. Implement and independently accept R02 through R11, one canonical unit per relation, reusing shared certificate/replay/admission infrastructure.
6. Complete thirteen-relation global boundary/composition acceptance.
7. Formally close ODC-05 only after all preceding evidence is accepted.
8. Then execute the formal SCO phase, reusing already existing SCO-01/02/05/06 assets without duplicating them.
9. Complete release/security/operations evidence before claiming Production GA.

## Acceptance discipline

A unit is ACCEPTED only when its normative contract, canonical implementation, independent verifier, positive/negative/adversarial tests, persistence/integration evidence where applicable, and immutable CI/checkpoint references agree. Code presence, a schema, a private helper, or a passing focused test alone is not acceptance.

One canonical owner per engineering responsibility. Cross-cutting utilities must be shared; do not fork duplicate implementations under similar names. Every completed unit must receive a closeout record and tests must not be endlessly re-run as a substitute for advancing to the next open unit.


## 2026-12-28 JST authoritative resume checkpoint — supersedes earlier live facts above

**This is the latest verified engineering checkpoint.** Earlier SHA, pushed_at, CI and R01.1 status statements in this file are historical unless repeated here.

### Live source of truth

- Repository API `pushed_at`: `2026-12-27T15:35:43Z`.
- Only authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`.
- Latest pushed engineering branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`.
- Exact HEAD: `163499d51bb1b0e1a968f8d755d046921559642c52359d9ca146e6ad235513fd`.
- The default `main` branch is not the engineering baseline. The older `research/open-domain-application-closure-2026-12-26` branch remains at `e14235f...`, whose ProofCertificateV2 module was corrupted by a duplicate append. The recovery branch restores the canonical module while retaining the other development changes.
- The work-unit ledger was synchronized immediately after this HEAD in commit `4aa541f74cd5b6fd3a6b9f4ebb762fa176e97ce1e3f8b2c854800e4482dd4365`. That documentation commit is now the branch tip; re-query the live branch ref before any further work.

### Repair and CI

- `src/lcse_nextgen/proof_certificate_v2.py`: one canonical 867-line implementation; no duplicate top-level classes/builders; malformed concatenated function token removed.
- Identity certificate builder now uses its declared `evidence_refs`.
- Counterfactual denial node and source-task certificate carry only denial-frame evidence refs; source P_id evidence remains on the separately attested identity leaf.
- Exact code HEAD `163499d...` CI run [52131180190](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52131180190) passed all five jobs: Python 3.11/3.12/3.13, PostgreSQL 16 tenant-RLS/store integration and Alpha Compose.
- Python 3.11/3.12/3.13: each 1006 passed, 7 skipped (the seven PostgreSQL tests skip in Python-only jobs because psycopg is absent there; PostgreSQL has its own passing job). Alpha Compose: 83 passed.

### Closed child units and exact boundary

- `ODC-05-R01.1-CF-01A`: accepted evidence-backed counterfactual fixture construction and projector recomputation.
- `ODC-05-R01.1-CF-01B`: accepted typed ProofCertificateV2 denial node and existing finite-checker dispatch.
- `ODC-05-R01.1-CF-01C`: accepted positive source-task V6 replay through the actual isolated `SubprocessIndependentProofChecker`, using the signed participant P_id attestation and exact counterfactual scope/evidence frame; PASS is bound to the bundle digest and the task is attached to the existing two-participant A/B/C relation fixture.
- The verifier-level failure suite covers wrong target, UNKNOWN, CONFLICT, witness tampering, scope-anchor drift and denial evidence out of snapshot. The complete worker/root/admission/PostgreSQL adversarial matrix is not thereby closed.
- R01.1 is ACCEPTED for this bounded source-task denial replay. R01.2 is ACCEPTED for schema/5 typed artifact plus twelve canonical obligations, not for complete root semantics.
- R01.3 remains OPEN: schema/5 relation-root V6 replay has not achieved an independently accepted positive PASS. The worker's INCONCLUSIVE result while public R01 availability remains `DECLARED_NOT_FORMALIZED` is intentional fail-closed behavior.
- R01.4 remains PARTIAL: PostgreSQL artifact transport/readback exists; durable coordinator → admission SATISFIED → authorized SIR handoff is not accepted.
- R01.5 remains OPEN. Parent R01 remains PARTIAL. R02–R11 remain gated. Global #5/#6 are the only already-formalized same-rank relations. ODC-05 is not closed; formal SCO has not begun.

### Exact next task — R01.3 semantic-to-worker closure

1. Audit `_environment_derivation_semantics` in `ecological_relation_semantics.py` against the source definition of global relation #1 and the full R_meta contract.
2. Inspect whether each of the twelve obligation witnesses is backed by a semantically meaningful, independently replayed source proof and a trusted, versioned RuleProtocol rule—not merely a proof-ref string or a model-authored witness-shaped assignment.
3. Verify the root worker receives the exact verified proof-ref set; do not infer verification merely by copying `artifact.required_proof_refs` into a parameter named `verified_proof_refs`.
4. Integrate a schema/5 artifact into the existing isolated V6 worker using actual signed P_id and local-proof attestations, frozen scope/evidence/rule snapshots and the existing ProofCertificateV2 DAG. Do not create a parallel proof checker or synthetic second harness.
5. Only after the independent root replay and adversarial tests pass may R01 public availability be promoted to FORMALIZED. A private fixture returning PROVEN is not sufficient.
6. Then complete R01.4 and R01.5; only after all R01 subunits are accepted begin R02–R11.

### Theory boundary to preserve

The source taxonomy separates participant P(S), relation R and relation-identity requirements R(S_n). R(S_n) must be derived from participant-exclusive P(S) boundaries and the inter-structure boundary, never by splitting the relation's verbal definition or inserting R(S_n) into P(S). Relation-level and each candidate relation requirement must pass double-negation, non-substitutability and exclusive-boundary checks. Source #1 environment derivation requires the source's P(S) to remain complete and unchanged under anchored extra environment parameters, while independently identified target structures necessarily emerge; each target's counterfactual denial must collapse a source core requirement. This differs from environment evolution (source core reorganizes/collapses and category changes), necessary causal-position generation (no external environment and one-way irreversibility), and symbiosis (mutual necessity and synchronous emergence/failure).

The unified meta-logic document is still a 0.1.0-draft crosswalk, not a completed generic executable kernel. Its 13 R_meta dimensions remain applicable across all stages, not only preflight identity reduction. Keep T/F/U/C distinct; formal proof does not establish external factual truth; bounded-domain completeness must not be described as arbitrary open-domain completeness.


## 2026-12-28 JST resume delta — R01.3 verified-proof provenance hardening

- Latest repository API `pushed_at=2026-12-27T16:26:59Z`.
- Latest branch ref (documentation-only tip): `1debf5c70c0b9a84c1b821d5e7b2fe642c7f7a60d285b1cb6168c3b29afcf342`.
- Latest fully tested code HEAD: `a6e9aa540c76ce094b2c38477fbea2cf8989bf8c4bf91912417c04391b54fe6f`.
- Code CI run [52137181807](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52137181807) passed all five jobs. Python 3.11/3.12/3.13 each 1007 passed, 7 skipped; PostgreSQL 16 and Alpha Compose passed. The later documentation-only HEAD run [52137533818](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52137533818) was queued at checkpoint creation and must be checked on resume.
- `proof_checker_worker.evaluate_bundle` now derives `verified_proof_refs` from the direct relation-bound local proof attestations after the trust profile returns True and requires exact equality with artifact declarations. It no longer passes the artifact's own `required_proof_refs` as a self-asserted verified set. Regression test: `test_relation_root_worker_does_not_trust_artifact_declared_proof_refs`.
- R01.1 remains ACCEPTED for the bounded source-task counterfactual denial replay. R01.2 remains ACCEPTED only for the schema/5 typed artifact/twelve-obligation graph. R01.3 remains OPEN; the public availability gate remains DECLARED_NOT_FORMALIZED.
- The R01.3 audit established that the private `_environment_derivation_semantics` fixture returning PROVEN is not a V6 root acceptance: test-only `_world()` attestations are SimpleNamespace objects and the test builder's rule refs/digests are not a complete trusted production RuleStore publication snapshot. The existing real V6 source-task test is not a schema/5 relation-root test; its root remains INCONCLUSIVE.
- R01.3 must proceed as four explicitly tracked subunits: (1) canonical production schema/5 certificate/artifact graph builder using existing ProofCertificateV2, finite-rule/2, RuleStoreSnapshot and signed rule receipts; (2) bind each proof ref to its actual semantic role/target and verify the source proof actually establishes that role; (3) real signed schema/5 root bundle through the existing isolated V6 worker with PASS on exact bundle digest; (4) worker-level adversarial substitution/omission/duplication/rule/scope/evidence/parameter/tamper tests. The work-unit ledger section 16 has the detailed acceptance boundary.
- Do not reopen CF-01A/B/C, do not duplicate the V6 engine, do not promote R01 availability by removing the fail-closed gate, and do not start R02 before R01 is fully accepted.


## 2026-12-28 JST latest resume delta — A10-3 and exact obligation-input closure

- Latest repository API `pushed_at=2026-12-27T16:35:53Z`.
- Latest branch ref at checkpoint creation: `681074e0faaf3606cf5e436029183e965843dbcefc4cb0ec38feeeb4dbf2a307`.
- Latest fully tested code HEAD: `a3548140cc622f2c31822a46f709a781bb752d3105489aedb8ad2da73af117da`.
- Code CI [52137762099](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52137762099) passed all five jobs; Python 3.11/3.12/3.13 each 1008 passed, 7 skipped; PostgreSQL 16 and Alpha Compose passed.
- Schema/5 `EcologicalRelationProofArtifact.validate_against` now rejects an obligation node whose `input_node_refs` contain any proof-reference node outside the exact sorted set declared by that obligation. Test `test_schema5_obligation_node_rejects_extra_unbound_proof_reference_input` passes. This is accepted as R01.3.1a only.
- Theory recovery from the Library main volume confirms A10-1/A10-2/A10-3: relation R and R(S_n) are separate from participant P(S); R(S_n) must be derived from participants' exclusive P(S) boundaries and the inter-structure boundary, not from the relation's verbal definition; denial of any single (p_i \in R(S_n)) causes relation collapse and at least one participant CA/category alienation. Source taxonomy #1 defines environment derivation as A retaining unchanged P(S) under anchored extra environment parameters while independent B_i necessarily emerge; denying each required B_i collapses A's core.
- The R01 contract document now explicitly records the A10-3 implementation gap. The current `EcologicalRelationConstraintElementProofInput` has only four references and does not yet bind a typed element body, participant exclusive-boundary derivation, per-element counterfactual frame, CA participant, or the semantic role/subject of each source proof. A generic PASS receipt or `minimality_proof_ref` label is insufficient unless the V6 source certificate's root effect/assignment proves this exact element and role.
- The work-unit ledger now distinguishes: R01.1 bounded source-task target-denial replay ACCEPTED; R01.2 schema/5 twelve-obligation graph ACCEPTED as shape/coverage baseline; R01.3.1a exact schema/5 obligation inputs ACCEPTED; R01.3 role/subject binding, A10-3 per-element denial, production builder and positive root V6 replay OPEN; R01.4 PARTIAL; R01.5 OPEN.
- The updated R01 spec and ledger define the next R01.3 schema extension: versioned typed relation-element contract, source P_id boundary mapping, exact proof roles/subjects, same-anchor per-element counterfactual relation basis/evidence/scope, explicit relation collapse, independently replayed participant CA, non-substitution and finite candidate coverage. Use a new schema version; do not silently mutate schema/5 digest semantics.
- Latest documentation-only branch tip CI [52138646527] was pending at checkpoint creation and must be checked. The earlier documentation CI [52138538246] was in progress. Re-query live API before further changes.
- Do not promote R01 availability, do not start R02, and do not treat the 1008-pass general CI as ODC-05 closure.


## 2026-12-28 JST authoritative resume delta — schema/6 R(S_n) element-contract prototype

This delta supersedes the previous live SHA/pushed_at/CI facts above. It does not promote R01 or close ODC-05.

### Live repository and exact CI

- Repository API `pushed_at=2026-12-27T17:16:39Z`.
- Sole authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`.
- Active engineering branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`.
- Exact branch HEAD: `02c29ec3fa69a798c76c11c80b4134f152388e6114030de016509d1885479ed1`.
- The repository currently has 22 branches. `main` remains non-authoritative; do not switch away from the recovery branch.
- Exact HEAD CI [52143676045](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52143676045) completed SUCCESS across all five jobs.
- Python 3.11/3.12/3.13: each 1010 passed, 7 skipped. PostgreSQL 16 tenant-RLS/store integration: 83 passed. Alpha Compose: 83 passed.

### Verified engineering changes since the prior checkpoint

- `proof_certificate_v2.py` remains the restored single canonical 866-line module. Each of `ProofCertificateNodeV2`, `ProofCertificateV2`, `rule_protocol_digest_v2`, `build_p_id_identity_certificate_v2` and `build_p_id_counterfactual_denial_certificate_v2` has exactly one definition.
- R01 source-task V6 replay fixture now reuses the exact `EcologicalRelationConstraint` object committed by the two-participant relation fixture. The fixture still passes through the existing isolated `SubprocessIndependentProofChecker`; no duplicate worker or test harness was introduced.
- V6 bundle hydration now restores omitted optional fields for versioned `EcologicalRelationProofArtifact` projections, including schema-specific proof-reference, scope-snapshot, environment-boundary and element-binding fields. The content-addressed `artifact_ref` is recomputed from the hydrated canonical body rather than trusted from transport.
- Hydration mismatch diagnostics now report exact missing/unexpected dataclass fields. This was used to identify the schema-version projection gap rather than weakening the exact-shape check.
- `EcologicalRelationProofInputs` now carries an explicit `relation_ref` for V2 element contracts. V2 element preconditions reject a relation-ref mismatch; the relation identity is deliberately excluded from the participant-derived relation basis to avoid circular derivation.
- The schema/6 prototype adds `EcologicalRelationConstraintElementProofInputV2`, a typed per-element envelope containing participant projection and source-boundary digests, element/rule identity, counterfactual scope/evidence/object-domain and remaining-element basis digests, CA participant refs, P_id denial proof refs, substitute candidates and candidate-coverage/non-substitution digests. The schema/6 artifact binds the element-contract digest and trusted RuleStore rule version/digest.
- The V2 element-contract unit tests and the explicit fail-closed semantic test pass in the exact green CI.

### Acceptance boundary — do not overstate schema/6

- R01.1 remains ACCEPTED only for the bounded source-task P_id target-denial replay through the existing isolated V6 worker.
- R01.2 remains ACCEPTED only for schema/5 typed artifact and twelve-obligation graph shape/coverage.
- R01.3.1a remains ACCEPTED only for exact schema/5 obligation-node input closure.
- Track the new schema/6 element-contract envelope as **R01.3.1b — IMPLEMENTED PROTOTYPE / NOT ACCEPTED**. The envelope and digest/rule bindings exist, but they do not yet establish semantic source-proof role/subject, per-element counterfactual relation collapse, independently recomputed participant CA, or finite candidate-language completeness/resource bounds.
- `_environment_derivation_semantics` deliberately returns INCONCLUSIVE for schema/6 with `ECOLOGICAL_RSN_ELEMENT_V2_COUNTERFACTUAL_SEMANTICS_NOT_FORMALIZED`. Preserve this fail-closed gate.
- No positive schema/6 relation-root V6 PASS has been accepted. R01.3 remains OPEN; R01.4 remains PARTIAL; R01.5 remains OPEN; parent R01 remains PARTIAL and public availability remains `DECLARED_NOT_FORMALIZED`.

### Next canonical task — R01.3.2 element-denial frame and role-bound source replay

1. Extend the existing V6 replay bundle/frame path with a typed relation-element counterfactual frame. It must preserve tenant, scope anchor, semantic/rank/time/precision, rule, parameter and evidence boundaries; remove exactly one element from the same relation's R(S_n); bind the remaining element set and recomputed counterfactual relation-constraint basis; and bind the exact derived-target denial frame used to recompute participant P_id.
2. For every element, require source proof certificates with exact roles and subjects: element derivation from participant-exclusive P(S) boundaries/inter-structure boundary; denial of this exact element causing relation collapse; non-substitutability; and P_id/CA denial for at least one named participant. Validate the source certificate root output/effect/assignment against its signed target contract and direct trusted attestation; a proof-ref or generic PASS receipt is insufficient.
3. Reuse the existing `ProofCertificateV2`, typed `P_ID_COUNTERFACTUAL_DENIAL` node, P_id projector/verifier and isolated V6 worker. Extend their existing frame semantics as needed; do not add a parallel proof engine, worker or integration harness.
4. Bind finite candidate-language identity, complete enumeration status and resource/search bounds to the proof. A candidate digest alone is not a completeness proof.
5. Keep schema/6 semantics fail-closed until the independent element-denial and role/subject checks are implemented and replayed. Only then build the canonical production R01 root graph, require a real isolated V6 root PASS on the exact bundle digest, and continue R01.4/R01.5.

The strict program order remains R01.1–R01.5 → R02–R11 individually → global thirteen-relation acceptance → formal ODC-05 closeout → formal SCO → production release/security/operations acceptance.


## 2026-12-28 JST authoritative delta — R01.3.2a typed element-denial frame

### Live repository and exact green code checkpoint

- Repository API `pushed_at=2026-12-27T17:40:30Z`.
- Active branch `research/r01-proof-certificate-v2-recovery-2026-12-27`, 22 repository branches.
- Exact tested code HEAD: `006d5c38fd7606f103751c7f4576bd5ab1aab5f0ad41a13fc9465e389f494dbe`.
- Exact CI [52146618880](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52146618880) SUCCESS, all five jobs: Python 3.11/3.12/3.13 each 1011 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.

### R01.3.2a implementation now present

- `EcologicalRelationElementCounterfactualFrameV1` extends the existing `EcologicalCounterfactualFrameV1`; it is carried in the existing `ProofReplayInputBundle.ecological_counterfactual_frames` field. No parallel bundle, checker or worker was introduced.
- The element frame binds relation_ref, denied_target_ref, denied_constraint_ref, exact remaining_element_refs, counterfactual relation-constraint basis digest and counterfactual relation-basis digest. It preserves the relation identity in the semantic domain while requiring the relation constraint itself to be absent from the collapsed counterfactual scope.
- Bundle validation cross-checks the element frame against the base scope's schema/6 V2 element set: exactly one denied element, all source elements schema/2, exact remaining-element projection, denied target among the relation participants but not a CA participant, CA participants retained in the frame identity targets, and frame scope/evidence/object-domain digests equal the V2 contract.
- The base frame checks still enforce tenant/scope/anchor/rule/parameter/semantic preservation, exact object-domain target removal, evidence snapshot projection and counterfactual target exclusion. Counterfactual claim expansion is allowed only as a superset of the base related claims.
- Frame identity is now keyed by the triple `(relation_ref, denied_target_ref, denied_constraint_ref)` in bundle validation and the existing `FiniteRuleCompositionalCertificateChecker`, allowing multiple relation-element denials for one relation/target without key collision.
- The existing P_id denial builder/verifier accepts an optional denied_constraint_ref. The verifier requires the denial evidence payload to bind that exact element and switches to the explicit `COUNTERFACTUAL_RELATION_ELEMENT_DENIAL` revocation reason when the element ref is present.
- A focused frame contract test exercises the V2 element, semantic relation identity, exact collapsed scope and basis digest consistency. The exact code HEAD CI is green.

### Current acceptance limit

- **R01.3.2a — IMPLEMENTED CONTRACT / NOT ACCEPTED.** The frame data shape and bundle cross-check are implemented, but no end-to-end V6 worker replay with a non-empty denied_constraint_ref has yet been accepted.
- The frame's `counterfactual_relation_constraint_basis_digest` is still supplied by the V2 contract; the bundle does not yet independently recompute it from participant P_id proof refs, frame relation-basis scope, evidence snapshot, rule snapshot and parameter boundary.
- The P_id denial node currently binds denied_constraint_ref but does not yet bind both counterfactual relation basis digests in its witness/assignment/evidence payload.
- No source proof role/subject verification has yet been accepted for derivation, element-denial collapse, non-substitution and participant CA proofs.
- No finite candidate-language completeness/resource-bound proof has been accepted.
- Schema/6 semantic verification remains deliberately INCONCLUSIVE with `ECOLOGICAL_RSN_ELEMENT_V2_COUNTERFACTUAL_SEMANTICS_NOT_FORMALIZED`; no positive schema/6 relation-root V6 PASS exists. R01.3 remains OPEN.

### Next task

Proceed with **R01.3.2b**: centralize the existing relation-precondition basis-digest formula and independently recompute the counterfactual relation-constraint basis from the actual artifact participant P_id proof refs, frame scope relation-basis digest, evidence snapshot, frozen rule snapshot and parameter boundary; bind both relation-basis digests into the P_id denial certificate assignment, witness and evidence payload; then build and independently replay a real V6 element-denial source task using the non-empty denied_constraint_ref. Preserve the existing worker and fail-closed schema/6 relation-root gate until source roles/subjects and relation-collapse semantics are independently checked.


## 2026-12-28 JST authoritative delta — R01.3.2b counterfactual basis recomputation and P_id denial binding

### Live repository and tested checkpoint

- Repository API `pushed_at=2026-12-27T17:59:49Z`.
- Active branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`; 22 branches.
- Exact code HEAD: `25017b3914a4e1dc725782b59a61311fe737a4c1500c7bccb2632796278d32a0`.
- CI [52148919686](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52148919686) SUCCESS, all five jobs: Python 3.11/3.12/3.13 each 1012 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.

### R01.3.2b implementation now present

- Centralized the relation-precondition basis formula as `ecological_relation_precondition_basis_digest`; `resolve_ecological_relation_preconditions` and replay validation now use the same canonical function.
- The V6 bundle validator independently recomputes the counterfactual relation-constraint basis from the ordered base participant refs, their actual artifact P_id proof refs, the counterfactual frame's relation-basis scope digest, frozen evidence snapshot digest, frozen rule snapshot digest and the base relation parameter-boundary digest. It rejects participant-binding order/coverage mismatch and a supplied basis digest that does not recompute.
- The P_id counterfactual-denial builder now requires both basis digests whenever `denied_constraint_ref` is present; both are bound into the witness body/digest and ProofCertificateV2 assignment. Target-only denial remains backward compatible with the original assignment shape.
- `ProofCertificateNodeV2.validate` accepts exactly two denial assignment schemas: the legacy target-denial form, or the extended element-denial form containing the denied constraint ref and both basis digests. Partial/mixed field sets fail closed.
- The existing V6 checker forwards the frame's denied element and both basis digests to the P_id verifier. The verifier checks assignment and denial-evidence payload equality and uses the relation-element denial reason code.
- A focused builder test constructs a canonical source P_id identity certificate and verifies the extended denial certificate assignment and ProofCertificateV2 validation. The full repository Python, PostgreSQL and Alpha Compose CI is green.

### Acceptance boundary

- **R01.3.2b — IMPLEMENTED / UNIT TESTS GREEN / V6 ELEMENT REPLAY NOT ACCEPTED.** The canonical digest formula, independent bundle recomputation path, extended certificate schema and builder assignment binding are implemented. The new builder test is green.
- The bundle recomputation branch has not yet been exercised by a real bundle containing an element frame and schema/6 artifact.
- The P_id verifier's non-empty element-denial evidence-payload branch has not yet been exercised by an independent V6 subprocess worker.
- No source-role/subject verification or schema/6 relation-root PASS has been accepted.
- Keep schema/6 relation semantics fail-closed/INCONCLUSIVE until R01.3.2c and subsequent root-gate work are complete.

### Next task

Proceed with **R01.3.2c**: create a genuine V6 source-task bundle containing the schema/6 V2 relation artifact, one `EcologicalRelationElementCounterfactualFrameV1`, a P_id denial certificate with non-empty denied_constraint_ref and both basis digests, matching signed denial evidence/revocation reason, and all required source attestations. Round-trip the bundle, execute it through the existing isolated subprocess checker, require PASS for the exact bundle digest, and add tamper cases for each frame/basis/evidence/assignment binding. Do not rebuild the existing worker, bundle, P_id or PostgreSQL infrastructure.


## 2026-12-28 JST authoritative continuation — R01.3.2c accepted at bounded source-task scope

### Live GitHub recovery

- Authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence` only.
- Repository API `pushed_at=2026-12-27T19:44:52Z`.
- Active branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`.
- Exact tested code HEAD: `071a90152bf629cab55369f4ac8650d9b2e6d3c710ef16dbe8fcd736ad285ecb`.
- 22 repository branches enumerated; `main` remains behind. Do not treat it as the active engineering line.
- Latest CI [52161757387](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52161757387) SUCCESS:
  - Python 3.11/3.12/3.13 each 1012 passed, 7 skipped.
  - PostgreSQL 16: 83 passed.
  - Alpha Compose: 83 passed.
- Recursive tree at the tested code HEAD: 429 entries, 128 nextgen Python source files, 95 nextgen Python test files, 54 SQL migrations.

### Exact continuation point

The most recent accepted work is **R01.3.2c**, implemented in the existing `tests/nextgen/test_ecological_local_proof_attestation.py` and `src/lcse_nextgen/proof_replay_bundle.py`.

- The existing V6 source-task integration now carries a non-empty `denied_constraint_ref`, both counterfactual relation basis digests, signed denial evidence and the element-specific revocation reason through the actual `SubprocessIndependentProofChecker`.
- The direct P_id verifier and isolated subprocess worker pass; the worker's accepted result is bound to the exact replay bundle digest.
- `EcologicalRelationElementCounterfactualFrameV1` survives canonical `ProofReplayInputBundle` round-trip as its concrete subtype.
- The existing bundle hydrator validates the environment-derivation binding's serialized schema and derived parameter-boundary digest. A tampered derived digest is rejected.
- The existing bundle validation rejects tampered denied-constraint/frame, counterfactual-basis and evidence-snapshot bindings.
- CI is green across all five jobs.

### Do not overstate the accepted fixture

R01.3.2c is accepted only for the bounded V6 source-task/frame/transport/round-trip/tamper scope. The test fixture still uses one shared typed predicate anchor for both participants, a synthetic pre-expansion baseline scope-basis digest, and synthetic local proof-reference entries for several relation obligations. These values test schema/digest/frame/worker mechanics; they are not semantic source-proof attestations. No participant-exclusive P(S) boundary proof, element-role/subject source proof, or positive relation-root V6 PASS has been accepted. The schema/6 public semantic gate remains fail-closed/INCONCLUSIVE; R01 remains PARTIAL and public availability remains `DECLARED_NOT_FORMALIZED`.

### Work-unit state and next task

| Unit | State |
|---|---|
| R01.3.1a | ACCEPTED |
| R01.3.1b | IMPLEMENTED PROTOTYPE / NOT ACCEPTED |
| R01.3.2a | ACCEPTED, BOUNDED |
| R01.3.2b | ACCEPTED, BOUNDED |
| R01.3.2c | ACCEPTED, BOUNDED |
| R01.3.2d | OPEN — source proof role/subject and signed target-contract/root-output verification |
| R01.3.3 | OPEN — canonical production relation-root graph builder and trusted RuleStore/RuleProtocol artifacts |
| R01.3.4 | OPEN — positive schema/6 relation-root V6 PASS |
| R01.3.5 | OPEN — admission/PostgreSQL/SIR adversarial matrix and R01 closeout |

**Continue directly with R01.3.2d.** First strengthen the existing `EcologicalProofReferenceAttestation` local-proof validation so the source certificate root output exactly matches its signed target contract's expected structure, effect and assignment digest. Then add one versioned role/subject binding to the existing ecological relation artifact path, verify each role against its actual source attestation/certificate/contract/revalidation receipt, and only then build the production relation-root graph. Do not recreate the V6 worker, bundle, P_id verifier, schema/6 frame, basis formula or PostgreSQL infrastructure already accepted above.

The mandatory program order remains R01–R11 individually → thirteen-relation total acceptance → formal ODC-05 closeout → SCO → production release/security/operations acceptance.


## 2026-12-28 JST authoritative delta — R01.3.2d1 source-root/target-contract integrity

- Live repository API `pushed_at=2026-12-27T19:50:34Z`.
- Active branch `research/r01-proof-certificate-v2-recovery-2026-12-27`; exact tested HEAD `7df0e97b49968a65cb437a4d782af0966f89904b4e6bc81aa8db71e69a4dbd91`.
- CI [52162434401](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52162434401) SUCCESS: Python 3.11/3.12/3.13 each 1012 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.
- The existing `EcologicalProofReferenceAttestation.validate` now requires a local source certificate root's structure_ref, effect and assignment digest to match the signed `ProofTargetContract`. Three adversarial target-contract field mutations are rejected with the dedicated root/contract mismatch issue.
- **R01.3.2d1 ACCEPTED**, generic source root integrity only. This does not prove semantic role/subject correctness for R(S_n).
- **Continue at R01.3.2d2**: add versioned role/subject bindings to the existing `EcologicalProofReferenceBinding` / `EcologicalRelationProofArtifact` path; validate constraint establishment, minimality/collapse, non-substitution and participant P_id-denial roles against actual source attestations, certificate roots, signed contracts, counterfactual frames and evidence. Before choosing schema/7, inspect the existing PostgreSQL artifact schema and migrations for allowed schema versions. Do not build a parallel proof reference engine.


## 2026-12-28 JST authoritative continuation — R01.3.2d2 role/subject binding implementation

### Live GitHub facts

- Repository API pushed_at: 2026-12-27T20:35:17Z.
- Active branch: research/r01-proof-certificate-v2-recovery-2026-12-27.
- Exact tested code HEAD: dc8392758dc61389c8464f5eed58a87ba30bd2a1599e17ffc2b24c77c3aaf848; parent 075d58723301779a0d8690c12fee69c80d4f975e110fa89a1862c6ece5f7855b.
- The branch fix/r01-proof-certificate-v2-recovery-2026-12-27 is an ancestor of this active branch (research branch ahead by 164 commits, behind by 0); it is not a competing divergent implementation line.
- Current branch CI [52167797352](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52167797352) completed SUCCESS across all five jobs:
  - Python 3.11/3.12/3.13: 1014 passed, 7 skipped each.
  - PostgreSQL 16 tenant RLS/store integration: 83 passed.
  - Alpha Compose acceptance: 83 passed, including PostgreSQL deployment, API configuration validation and provider-injection image build.
- Recursive tree: 429 entries, 128 nextgen Python source files, 95 nextgen Python test files, 54 SQL migrations.
- main remains behind and is not the engineering baseline.

### Implementation completed in R01.3.2d2

1. EcologicalProofReferenceBinding now carries optional typed semantic_role and subject_ref; both participate in canonical binding content when present. Invalid/partial role-subject pairs fail closed.
2. Role-bound EcologicalProofReferenceAttestation uses schema/4. Its local-proof branch requires the certificate root assignment's role and subject to match the signed ProofTargetContract; the existing independent worker repeats this check. Nested source-proof edges carry the same role/subject assignment.
3. The existing ecological relation artifact supports schema/7. Its validator requires role/subject fields on proof references, validates P_id identity role/subject, and cross-checks the element-specific proof roles against the typed R01 element contract. The existing canonical artifact builder can emit schema/7. No parallel artifact or proof-reference subsystem was created.
4. EcologicalRelationConstraintElementProofInputV2 now supports schema/3 with an explicit p_id_denial_subject_bindings map from denial proof ref to CA participant. This removes the unsafe assumption that separately sorted proof-ref and participant tuples can be paired by position. Schema/2 remains backward compatible.
5. resolve_ecological_relation_preconditions now includes each element's participant P_id-denial proof refs in the exact required_proof_refs set. Omitting them had made the persisted relation constraint incomplete.
6. The existing open-domain scope hydrator now reconstructs V2 schema/2 and schema/3 element contracts, including nested subject maps. The existing proof-replay bundle hydrator supplies defaults for additive role fields and V2 schema/2 payloads, preserving old canonical payloads.
7. The existing public R01 semantic gate deliberately remains INCONCLUSIVE for schema/7. Role-bound source attestations and a valid artifact schema are not by themselves a positive relation-root proof.
8. Existing PostgreSQL artifact/scope payloads are JSONB and the inspected schema constraints do not impose a schema/6-only payload restriction; these additive fields require no new SQL migration. Existing stores and tenant/RLS paths are reused.

### Verification and acceptance boundary

- Added/extended tests for signed source-root role/subject equality, schema-version fail-closed behavior, worker rejection of role substitution, signed multi-hop source-proof role bindings, exact V2 element subject coverage, rejection of forged subject mappings, and V2/V3 persisted scope hydration.
- R01.3.2d2 — IMPLEMENTED / FULL CI GREEN / NOT ACCEPTED as complete R01 source-role closure. The element-specific establishment, minimality/collapse, non-substitution and participant P_id-denial roles are typed and bound; P_id identity and environment target-denial bindings are also explicit. Remaining relation-level obligation refs still use a generic relation-obligation role fallback and require obligation-specific subject contracts before the production relation-root graph can be accepted.
- R01.3.2d1 remains ACCEPTED for generic source-root ↔ signed-target-contract integrity. R01.3.2a/b/c retain their bounded acceptances.
- R01.3.3 remains OPEN: canonical production relation-root builder, complete obligation-specific role/subject assignments and trusted RuleStore/RuleProtocol source artifacts.
- R01.3.4 remains OPEN: positive relation-root replay through the existing isolated V6 worker, PASS on the exact canonical bundle digest.
- R01.3.5 remains OPEN: admission/PostgreSQL/SIR adversarial and invalidation matrix.
- R01 remains PARTIAL; public availability remains DECLARED_NOT_FORMALIZED; ODC-05 remains OPEN.

### Exact next task

Continue at R01.3.3 without repeating R01.3.2a/b/c/d2. Complete the remaining obligation-specific role/subject contracts for participant identity independence, R(S_n) derivation, scope/evidence/domain/rule/parameter snapshot binding, environment parameter anchoring, source-core preservation/non-alienation, target independence and target-denial collapse. Bind each proof ref to its exact subject and actual source attestation, certificate root, signed target contract, scope/evidence/rule snapshots and successful revalidation receipt. Then construct the canonical schema/7 relation-root graph with the existing artifact builder and require the existing isolated V6 worker to PASS the exact root bundle. Preserve the global sequence R01–R11 → thirteen-relation total acceptance → formal ODC-05 closeout → SCO.


## 2026-12-28 JST continuation — R01.3.3a obligation-specific role/subject validator

### Live state

- Repository pushed_at: 2026-12-27T20:47:35Z.
- Active branch: research/r01-proof-certificate-v2-recovery-2026-12-27.
- Tested code HEAD: 3e4e1b02abe7a08637352e9e67ed250ea1663595624ac4ef21726219bb5487f8.
- CI [52169257495](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52169257495) SUCCESS:
  - Python 3.11/3.12/3.13: 1014 passed, 7 skipped each.
  - PostgreSQL 16: 83 passed.
  - Alpha Compose: 83 passed, including API provider-injection image build.

### R01.3.3a implemented

The schema/7 R01 role-subject validator now uses the existing obligation_bindings as the authoritative mapping between proof refs and the twelve canonical R01 obligation kinds. It rejects generic role fallbacks, requires the union of obligation proof refs to equal required_proof_refs, and validates each proof ref's semantic role and subject against the relevant typed source, participant, scope, parameter, target or R_SN element.

Covered obligation roles include participant identity independence; R(S_n) derivation; scope/evidence/domain/rule/parameter snapshot binding; R_SN element establishment, minimality and non-substitution; environment parameter anchoring; source-core preservation and non-alienation; target independence; and target-denial/source-core collapse. Element proof refs are cross-checked against schema/3 explicit proof-ref-to-participant mappings. Target P_id denial witnesses may discharge the target-denial obligation only when their subject exactly matches the target in the environment binding.

The role validator is still a validator, not a relation-root builder. It does not create missing source attestations or certificates and does not itself produce a V6 PASS.

### Work-unit state

- R01.3.2d2: IMPLEMENTED / CI GREEN; versioned source attestation schema/4, artifact schema/7, schema/3 explicit participant mapping and backwards-compatible hydration.
- R01.3.3a: IMPLEMENTED / CI GREEN; obligation-specific role/subject validation for the canonical R01 obligation vocabulary.
- R01.3.3b: OPEN; canonical production relation-root certificate graph builder using the existing ProofCertificateV2, artifact builder, RuleStore, signed target contracts and source attestations.
- R01.3.4: OPEN; positive relation-root replay through the existing isolated V6 worker on the exact canonical bundle digest.
- R01.3.5: OPEN; admission/PostgreSQL/SIR handoff and adversarial/invalidation matrix.
- R01 remains PARTIAL; public gate remains DECLARED_NOT_FORMALIZED; ODC-05 remains OPEN.

### Exact next task

Proceed to R01.3.3b. Audit and reuse the existing ProofCertificateV2 node model, RuleStore snapshot, EcologicalRelationProofArtifact builder, ProofTargetContract signer, proof-reference attestations and ProofReplayInputBundle. Build one canonical DAG with proof-reference leaves, obligation nodes and one relation root; compute every output digest and rule protocol digest from canonical node content; bind the root to the exact scope/evidence/rule/parameter snapshots and relation artifact. Do not introduce a second certificate engine, artifact store or worker. The resulting bundle must be independently replayable in R01.3.4.


## 2026-12-28 JST continuation checkpoint — R01.3.3b.1 (canonical DAG assembler)

### Live-tested code state

- Active branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`.
- Tested code HEAD: `c188168fb790672c7e31eba72e76c961433b22553c96888805889a4d0c363cc5`.
- CI [52314144219](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52314144219) SUCCESS, all five jobs:
  - Python 3.11/3.12/3.13: 1014 passed, 7 skipped each.
  - PostgreSQL 16: 83 passed.
  - Alpha Compose: passed.

### Implemented subunit

The existing `ecological_relation_replay.py` now owns `build_ecological_relation_root_certificate_v2`, which assembles the existing proof-reference nodes, obligation nodes and relation-root node into one `ProofCertificateV2`. It checks participant identity and P_ID source bindings, scope/rule snapshot digests, direct proof-ref coverage, obligation-to-proof inputs, root-to-obligation inputs, RuleStore active published record/receipt linkage, node budgets and final certificate validity, and computes the RuleProtocol digest. The bounded two-participant/two-obligation relation-root fixture now uses this assembler.

The assembler is not the complete production R01 graph builder. It does not create the twelve canonical obligation nodes, resolve/evaluate RuleProtocol expressions, authenticate source attestations, seal the final schema/7 artifact or sign the final target contract. The existing V6 worker remains the authority for source-attestation verification and independent replay.

### Next exact engineering checkpoint

1. R01.3.3b.2 — build the full twelve-obligation schema/7 relation-root graph using the existing role/subject validator, source attestation schema/4, schema/3 denial-subject mapping, ProofCertificateV2, RuleStore/RuleProtocol and existing artifact/target-contract owners. Compute all node output digests from canonical content. Do not create a parallel checker, store or attestation path.
2. R01.3.4 — construct the exact ProofReplayInputBundle and obtain PASS through the existing isolated V6 worker. Record the exact bundle digest and worker receipt.
3. R01.3.5 — verify PostgreSQL persistence, coordinator, admission SATISFIED, authorized SIR handoff, invalidation and adversarial cases.
4. Only after R01 is independently accepted, proceed R02–R11 one by one, then total acceptance of all thirteen relations, formal ODC-05 closure, and only then SCO.

### Durable status boundary

- R01.1: bounded source-task target-denial replay accepted.
- R01.2: schema/5 typed artifact/twelve-obligation shape and coverage accepted.
- R01.3.2a/b/c/d2 and R01.3.3a: existing bounded contracts/role validation remain implemented and CI-green; do not redo them.
- R01.3.3b.1: canonical graph assembler implemented and CI-green, bounded two-obligation fixture only.
- R01.3.3b.2, R01.3.4, R01.3.5: OPEN.
- R01 remains PARTIAL and public availability remains `DECLARED_NOT_FORMALIZED`; ODC-05 remains OPEN; SCO has not started.


## 2026-12-28 JST continuation checkpoint — b090a68 (relation graph assembler + global catalog IDs)

### Live-tested baseline

- Repository API `pushed_at=2026-12-28T14:37:58Z` at tested code commit.
- Active branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`.
- Tested HEAD: `b090a68f33e9cf27864c168423c35f4fa1120460db4c1359fcab7cfba2c85d06`.
- All 22 repository branch HEADs were rechecked; this active branch is newest. The main branch is not the active engineering baseline.
- CI [52317062819](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52317062819) SUCCESS: Python 3.11/3.12/3.13 each 1015 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose passed.

### R01.3.3b.1 current implementation boundary

`build_ecological_relation_root_certificate_v2` assembles the canonical ProofCertificateV2 node sequence, binds participant identity receipts to P_ID proof-reference leaves, binds scope and RuleStore snapshot digests, checks proof-ref and obligation-node coverage, checks active published RuleStore record/PUBLISH receipt linkage, enforces node budgets and runs generic certificate DAG validation. It computes RuleProtocol digest. The exact relation-specific obligation/root edge and role/subject validation is intentionally centralized in `EcologicalRelationProofArtifact.validate_against()` / `validate_r01_role_subject_bindings()`; source-attestation authentication and finite-rule replay remain in the existing V6 worker. This is a bounded two-obligation fixture, not a complete schema/7 R01 root.

The assembler regression test rejects missing proof-reference leaves and disconnected root graphs. The canonical relation proof ref is asserted to remain distinct from source proof refs.

### Cross-cutting relation catalog

`EcologicalRelationKind` now provides stable `global_id`, `odc05_work_unit_id`, and `is_same_rank_relation` properties. The mapping is #1–4 → R01–R04, #5/#6 → no ODC work unit (already bounded-formalized), #7–13 → R05–R11, #14 → no ODC work unit and not same-rank (`LOGICAL_ABSOLUTE_DOMAIN`). The persisted canonical identity remains `relation_kind.value`; numeric ID and work-unit mapping are derived metadata. The new catalog test verifies all fourteen entries and the thirteen/special distinction.

### Next exact engineering work

1. R01.3.3b.2 — complete production schema/7 builder for all twelve canonical obligations using existing typed source proofs, artifact validator, RuleStore/RuleProtocol and target-contract owner. Resolve fixed-arity finite-rule input constraints and snapshot-digest dependency without circularity; do not bypass RuleStore or V6.
2. R01.3.4 — exact complete schema/7 relation-root bundle through isolated V6 worker, PASS with bundle digest and worker receipt.
3. R01.3.5 — PostgreSQL persistence → coordinator → admission SATISFIED → authorized SIR handoff, plus adversarial/invalidation matrix.
4. Only after R01 independent acceptance proceed R02–R11, then total thirteen-relation acceptance, formal ODC-05 closure, then SCO.

### Durable status

- R01.1 and R01.2: bounded acceptance records remain valid.
- R01.3.2a/b/c/d2 and R01.3.3a: implemented bounded contracts/role validation; do not redo.
- R01.3.3b.1: implemented and CI-green as bounded canonical assembler.
- R01.3.3b.2, R01.3.4, R01.3.5: OPEN.
- R01 remains PARTIAL / `DECLARED_NOT_FORMALIZED`; ODC-05 remains OPEN; SCO has not formally started.


## 2026-12-29 JST continuation checkpoint — 9ac7404 (A10-3 source-task replay hardening)

### Live-tested baseline

- Repository API `pushed_at=2026-12-28T17:05:58Z` (2026-12-29 02:05:58 JST).
- Active branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`; tested HEAD: `9ac7404705879d28c1e888662678d909aa3f29c03ca3eab5e505dd978ecbbd48`.
- The active branch was rechecked against the repository's 22 branch heads; this remains the newest engineering branch. `main` is not the engineering baseline; the `fix/r01-proof-certificate-v2-recovery-2026-12-27` branch remains an ancestor, not a competing active baseline.
- CI [52343674579](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52343674579) SUCCESS: Python 3.11/3.12/3.13 each 1016 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.

### Exact changes verified

- ProofCertificateV2 now accepts the exact A10-3 same-participant source/denied-target assignment when `denied_constraint_ref` and both relation-basis digests are present, while preserving the separate target-denial path.
- The P_id counterfactual verifier now validates relation identity against `SemanticDomainSnapshot.bindings`, the actual typed semantic anchor.
- The existing isolated V6 source-task test builds the element-denial frame from the correct scoped counterfactual evidence snapshot, revokes the source P_id evidence with the worker-pinned authority, independently recomputes the P_id projection, obtains direct denial PROVEN, and obtains V6 worker PASS for the exact bundle digest.
- The test is still a source-task proof. It is not a complete relation-root proof and must not be used to promote public R01 availability.

### Next exact engineering task

1. **R01.3.3b.2** — build the complete production schema/7 relation-root graph for all twelve canonical R01 obligations from typed role/subject source refs and actual attestation closure; use trusted published RuleStore/RuleProtocol expressions; derive obligation bindings/output digests; seal the existing relation artifact; sign the existing target contract; bind the frozen scope/evidence/rule/parameter snapshots without digest cycles.
2. **R01.3.4** — run the exact complete schema/7 relation-root bundle through the existing isolated V6 worker and record PASS plus the exact bundle digest/worker receipt.
3. **R01.3.5** — reuse PostgreSQL artifact persistence → existing coordinator → admission SATISFIED → authorized SIR handoff; complete relation-specific invalidation and adversarial matrix.
4. Only after R01.1–R01.5 are independently accepted proceed R02–R11, then all-thirteen relation acceptance, formal ODC-05 closure, and only then SCO.

### Durable status / do not repeat

- R01.1 and R01.2: bounded acceptance records remain valid.
- R01.3.2a/b/c/d2 and R01.3.3a: existing frame/basis/role/subject contracts and validators remain implemented; do not rebuild them.
- A10-3 element-denial source-task replay: IMPLEMENTED / CI GREEN on this checkpoint; not relation-root acceptance.
- R01.3.3b.1: canonical assembler implemented/CI-green as a bounded two-obligation primitive.
- R01.3.3b.2, R01.3.4 and R01.3.5: OPEN.
- R01 remains PARTIAL / `DECLARED_NOT_FORMALIZED`; R02–R11 remain individually unaccepted; global #5/#6 remain bounded-formalized; ODC-05 remains OPEN; SCO has not formally started.
