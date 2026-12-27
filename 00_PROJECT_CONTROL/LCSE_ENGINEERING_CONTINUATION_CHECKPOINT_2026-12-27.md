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
