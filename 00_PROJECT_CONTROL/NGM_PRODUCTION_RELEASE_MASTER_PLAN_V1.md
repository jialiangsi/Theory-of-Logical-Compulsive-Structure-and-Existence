# LCSE Middleware — Production-Grade Reference Release Master Plan

Version: 1.0.0  
Authority date: 2026-12-27 (UTC+8)  
Repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`  
Active branch at audit: `research/open-domain-application-closure-2026-12-26`  
Audited parent HEAD: `3f8dadbd42f5f8888cc210546c700b28c7b57d89f348ca712c7136136b854361`  
Repository API `pushed_at`: `2026-12-26T15:59:58Z`  
Latest CI at audited HEAD: run `51971910503`, SUCCESS.

## 1. Final product target

Deliver **LCSE Middleware — Production-Grade Reference Release**: a reproducible, documented, secure-by-default reference implementation on general-purpose computing infrastructure, PostgreSQL, Docker/Compose and configured provider interfaces. The reference release must contain the complete bounded structural-computation path, explicit proof/trust boundaries, durable execution lifecycle, independently checkable SIR/RuleProtocol/Proof Bundle contracts, deployment and operational evidence. Real business data, production identity tenant, external provider credentials and customer-specific semantics remain deployment configuration; they are not fabricated by this project.

The release is not declared Production GA merely because unit tests/Compose pass. It requires production security, operational, provider-backed and performance gates.

## 2. Non-negotiable architectural boundaries

1. Theory, reduction meta-logic, structural-computation system and middleware implementation are distinct layers.
2. P(S), P_id, P_task, P_exec and R(S_n) are distinct typed proof/constraint roles.
3. SIR expresses structural and operation semantics; RuleProtocol governs authorization, request lifecycle and external execution. Neither substitutes for the other.
4. A relation is not discovered or evaluated on every operation. Resolve only relation dependencies required by the task. A selected relation is admissible only if its own versioned semantics and independent proof/checker are formalized.
5. UNKNOWN, CONFLICT, INCONCLUSIVE, OUT_OF_SCOPE, SEARCH_INCOMPLETE and RESOURCE_LIMIT are not PASS.
6. Finite proof and completeness claims are always bound to object/semantic/evidence scope, language, rule version, time/rank/precision and resource budget.
7. Existing modules and migrations are reused. No parallel evaluator, reducer, Nmind engine, ThinkGraph planner, event lifecycle or protocol state machine may be created without an explicit architecture decision and deprecation plan.

## 3. Five delivery stages

### Stage 1 — SCO structural-computation organization algorithms

**Purpose:** integrate the already existing structural thinking primitives into one deterministic task-local computation flow.

| Unit | Existing work to reuse | Remaining acceptance work |
|---|---|---|
| SCO-01 | Five-element taxonomy/evaluator, StructuralInformation model | Typed ElementProfile/StructureSnapshot projection into Nmind and operation preconditions; verify task-relative REQUIRED/OPTIONAL/IRRELEVANT/UNKNOWN/CONFLICT semantics. |
| SCO-02 | `target_stabilizer.py`, four-element assessments, SI-22 and independent verifier replay | Bind verified stability result into existing Nmind/ThinkGraph flow; preserve partial/ambiguous/conflict states and invalidate only dependent nodes on target delta. |
| SCO-03 | Event base entity and protocol lifecycle | Versioned EventState, fact/description and state/transition separation, temporal binding, pre/post state and goal-impact proofs. |
| SCO-04 | U22 retry/recovery, checkpoints, idempotency, protocol readback/compensation | Unified instantaneous/non-instantaneous lifecycle composition, cancellation, deadline, fencing, recovery, readback and compensation. |
| SCO-05 | Existing Nmind/StructureSnapshot/MetaLogicContext/StructuralRuntime/checkers | Consume SCO-01/02/03/04 outputs in the existing runtime without duplicating its kernel. |
| SCO-06 | Existing ThinkGraph DAG planner, budget/termination/parallel safety | Alternative path generation, explicit cost/priority contract, non-dominated candidate set and local re-planning. |
| SCO-07 | No dedicated governed algorithm memory found | Domain knowledge/algorithm/skill/application memory with tenant isolation, source/proof/test/version binding, approval, revoke and audit. |
| SCO-08 | Existing ODC, SIR, RuleProtocol, runtime, proof and readback paths | Final end-to-end orchestration, cross-domain adversarial acceptance and complete dependency trace. |

**Current state:** SCO-01 core evaluator exists; profile projection remains. SCO-02 is implemented and focused-test accepted; cross-runtime binding remains. SCO-03/04 partial; SCO-05 core exists but integration remains; SCO-06 DAG planner exists but alternative-path selection remains; SCO-07 absent; SCO-08 partial. See `STRUCTURAL_COMPUTATION_WORK_UNITS.md` for unit-level gates. No SCO unit is to be restarted from scratch.

### Stage 2 — Proof and SIR / RuleProtocol version-system convergence

Reuse the existing SIR V2 compiler and projection, typed P_ID/P_TASK/P_EXEC, RuleProtocol lifecycle, Proof Bundle V6 transitive replay, Evidence Snapshot and independent checker infrastructure. Do not create a second proof bundle or protocol stack.

Remaining work is specification convergence and proof: freeze versioned schemas and compatibility rules; define canonicalization and semantic-version policy; map each proof ref to checked certificate node/output digest and transitive dependency closure; checker identity/version and trust-root policy; evidence expiry/revocation and proof invalidation; SIR lowering/backend semantic preservation for each declared profile; RuleProtocol authorization/execution lifecycle conformance; compatibility and migration tests. Distinguish implemented data shapes from production trust roots and proven semantics preservation.

### Stage 3 — Server and persistence productionization

Reuse FastAPI components, PostgreSQL runtime, existing migrations/RLS, durable journals, outbox/event chains, worker lease/fencing, protocol state/readback/compensation and Alpha composition. Audit current 054 migration state before any new migration.

Remaining work: production composition root and lifecycle; tenant/role policy and RLS adversarial audit; transaction boundaries across stores; outbox/durable queue and Saga semantics; idempotent provider calls; concurrency/fencing and ambiguous-commit recovery; retention/archival; migration upgrade/rollback; backup/restore and disaster-recovery drills; multi-instance deployment; graceful shutdown and backpressure; production provider registry and credential binding. Existing Postgres integration tests are reference evidence, not production DBA/DR sign-off.

### Stage 4 — Security, deployment and operations hardening

Reuse current OIDC/JWKS validation, token revocation, tenant authorization, request limits, resource-bounded subprocess adapters, non-root/read-only Compose patterns and image-build checks.

Remaining work: production KMS/HSM/PKI, signing trust roots and rotation/revocation; real OIDC issuer/JWKS governance; secret/credential binding; OS sandbox (seccomp/AppArmor/namespaces/cgroups/filesystem/network egress); TLS ingress and network policy; SBOM/dependency/image provenance and vulnerability scans; OpenTelemetry logs/metrics/traces; SLO/alerts/runbooks; load/concurrency/soak/fault-injection/security testing; backup/restore/DR; release signing and rollback drills. POSIX resource limits are not an OS sandbox.

### Stage 5 — Production-Grade Reference Release

A single release manifest must map every accepted engineering unit to code paths, schemas/migrations, tests, CI runs, deployment assets, docs, version compatibility, trust/checker profile and known limitation. Build a reproducible Docker/Compose deployment with PostgreSQL, API, worker/checker and local simulation providers; run end-to-end acceptance; publish architecture/API/operator docs, migration/upgrade/rollback instructions, threat model, test evidence, SBOM and signed release artifacts. Release gate requires no unresolved correctness/security-critical item hidden as PASS; external provider integration limitations must be explicit.

## 4. ODC closeout and relation formalization policy

ODC-00..ODC-10 are closed/accepted for declared task-local application-closure boundaries. ODC-11 remains the deployment/operations unit and is not production accepted.

ODC-05's thirteen relation kinds are exactly those listed in `01_THEORY_AND_COMPUTATION/STRUCTURAL_RELATION_TAXONOMY_AND_PROOF_OBLIGATIONS.md`. Only boundary mutual exclusion and binary opposition currently have executable formal semantics, and only within their frozen finite closed-universe profiles. Environment derivation has a substantial but incomplete proof path and remains DECLARED_NOT_FORMALIZED; environment evolution, necessary causal-position generation, set relation, corresponding mapping, isomorphism, interaction, symbiosis, family structure, parasitic constraint and recursive self-feedback remain unformalized. `LOGICAL_ABSOLUTE_DOMAIN` is a separate-rank reserved placeholder, not a fourteenth same-rank relation.

ODC-05-R01..R11 are tracking identifiers for the eleven already existing unformalized relation kinds, not new relation categories. Formalize only the selected kind when a declared task requires it, or when a deliberate program decision is made to complete the entire taxonomy. Do not make every structural operation enumerate all thirteen. A relation schema/precondition or `READY_FOR_PROOF_CHECK` does not count as formalized. Each completed relation requires relation-specific semantics, R(S_n) derivation, independent checker, positive/negative/boundary tests, replay, scope invalidation and documented acceptance.

## 5. Existing completed infrastructure — do not duplicate

- ODC-00..10 task-local closure model, evaluator/manifest, preclassification, seven-step distributed reduction workflow, bounded P_id, relation gates, runtime, SIR projection, three-axis expansion, target/event base lifecycle and cross-domain acceptance.
- ODC-02D pipeline preflight/MetaLogicContext/Nmind/SIR branch binding.
- U12 actual PostgreSQL OpenDomainPipeline + P_id + ecological V6 root/readback + fail-closed protocol handoff.
- U21 EAG-PS proposal batch compiler/store/replay and PostgreSQL integration; U22 SEARCH_INCOMPLETE retry; U23 authenticated protocol-handoff API.
- SCO-01 five-element evaluator core; SCO-02 four-element target stabilizer and independent verifier replay; Nmind and ThinkGraph cores.
- SIR V2, RuleProtocol projection/lifecycle, Proof Bundle V6, PostgreSQL 001–054 migration family (verify exact active branch count before changing), RLS/least-privilege stores, Alpha acceptance Compose and API image build.

The above items may be regression-tested when a dependency changes; they must not be reimplemented as new units.

## 6. Unit identity and release traceability rules

Every new unit/subunit must be checked against this plan, ODC ledger, SCO ledger and code tree before creation. Use the existing IDs; add a child ID only for a real independent acceptance boundary. No duplicate or near-duplicate unit may be opened. Each unit record must contain: unique ID, objective, in/out scope, dependencies, owner paths, schema/migration, positive/negative/adversarial tests, CI evidence, status, limitations, closure commit and next dependency. Status transitions are DEFINED → FORMALIZED → IMPLEMENTED → TESTED → INTEGRATED → ACCEPTED; BLOCKED and NOT_REQUIRED_FOR_TASK are explicit side states.

Final assembly uses a dependency manifest, not folder merging. Each module/schema/migration/test/provider/checker/doc is mapped to one or more unit IDs and one release component; shared assets are referenced once and not copied into duplicate workstreams. Every required unit must be either ACCEPTED or explicitly documented as external/configuration dependency; no unit may disappear during integration.

## 7. Resume protocol

1. Query repository API metadata and `pushed_at`; enumerate the authorized research branch; resolve branch HEAD from live refs/commits; query latest Actions runs/jobs.
2. Compare live HEAD against this document's checkpoint; inspect every intervening commit and changed path.
3. Read this plan, ODC ledger, SCO ledger and exact code/tests for the next unmet acceptance item. Project status/checkpoint docs are historical until reconciled with code and CI.
4. Never use the main branch as merge base without a deliberate reviewed integration plan; the active branch is diverged (at this audit it was ahead 3941 / behind 7).
5. Reopen only the affected unit with a concrete failing or missing acceptance criterion; do not redo ODC-01..10 or existing SCO primitives.
6. Each meaningful unit transition updates its ledger and this plan's live checkpoint. One commit per independently verifiable work unit where practical.
7. Continue only in this repository. Other repositories are outside the authorized scope.

## 8. Audited checkpoint (pre-documentation commit)

- Branch: `research/open-domain-application-closure-2026-12-26`
- HEAD: `3f8dadbd42f5f8888cc210546c700b28c7b57d89f348ca712c7136136b854361`
- Parent: `68b69af1b555770b6f2255a6b156670c2fab35f2db79dc4ce47837e2af1a4157`
- Last pushed: `2026-12-26T15:59:58Z`
- CI: `51971910503` SUCCESS (3 Python matrix jobs, PostgreSQL 16 integration, Alpha Compose/API image job).
- Last commit message: `docs: add Alpha operator runbook and accept SCO-02 replay tests`.
- No source-code changes are made by this planning synchronization.


## Authoritative ODC-05 execution sequence correction — 2026-12-27

The user has explicitly authorized completion of all eleven existing unformalized relations before proceeding to Stage 1 SCO integration. Therefore the earlier conditional wording (“only when a task requires it”) is superseded for this program: ODC-05-R01..R11 are now REQUIRED program work, not optional task dependencies. No relation enumeration is required at runtime; the full taxonomy is formalized once in the relation kernel and a task selects only its declared relation dependencies.

Formal semantics draft: `01_THEORY_AND_COMPUTATION/ODC_05_ELEVEN_RELATION_FORMAL_SEMANTICS_V0_1.md`. This draft defines bounded truth conditions, exclusions and R(S_n) proof obligations for all eleven, but does NOT mark any of the eleven implemented or accepted. They remain SPECIFIED / NOT IMPLEMENTED until durable witness schema, relation-specific executable verifier, independent checker replay, positive/negative/adversarial tests, scope invalidation and admission/SIR integration pass. ODC-05 as a whole is OPEN; ODC-00..04 and ODC-06..10 infrastructure remains closed/accepted within its declared scope and must be reused.

Next coding order: R01-R03 (reuse existing derivation artifact/denial witness and obligation machinery); R04 set relation; R05-R06 mapping/isomorphism; R07-R08 interaction/symbiosis; R09-R10 family/parasitic constraint; R11 recursion; then cross-kind confusion and full admission replay. Do not start SCO until all R01-R11 are ACCEPTED and ODC-05 closeout evidence is recorded.



## Live ODC-05 execution checkpoint — 2026-12-27

**This section supersedes earlier ODC-05 optional/conditional wording and the historical HEAD snapshot above.**

- Live branch HEAD at this audit: `adcf4236f6c741a358bba7f753af62890629955c18a5df889014abb719640e38`.
- Repository API `pushed_at`: `2026-12-26T18:43:38Z`.
- Latest run for this HEAD: `51991754069`, SUCCESS (Python 3.11/3.12/3.13, PostgreSQL 16 tenant/RLS/store integration, Alpha Compose/API image validation).
- Taxonomy count is **13 same-rank ecological relation kinds**. Exactly **2** currently have bounded executable formal semantics (boundary mutual exclusion and binary opposition); exactly **11** remain to be completed. `ODC-05-R01..R11` name those eleven work units only; they do not redefine the taxonomy as eleven relations. `LOGICAL_ABSOLUTE_DOMAIN` is separate-rank and outside the thirteen.
- User has explicitly directed that all eleven be formally implemented and accepted before Stage 1 SCO begins. This is a mandatory program gate, not optional task-driven scope. Per-operation enumeration remains prohibited: the system only evaluates relation kinds selected by the task dependency manifest.
- Normative semantic draft: `01_THEORY_AND_COMPUTATION/ODC_05_ELEVEN_RELATION_FORMAL_SEMANTICS_V0_1.md` (SPECIFIED only, not implementation acceptance).
- R01: existing semantic path supports one source and one-or-more independent targets, with plural root binding canonical and per-target denial witness coverage. Four-valued CONFLICT is now distinct from UNKNOWN in P_id projection and denial-witness validation. CI run 51994415032 passed across Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose/API image. R01 remains PARTIAL: public availability is DECLARED_NOT_FORMALIZED; complete relation-root certificate + independent V6 replay/admission + durable PostgreSQL end-to-end acceptance are still outstanding. Do not enable R01 yet.
- R02..R11: semantic contracts are drafted; no relation-specific complete executable checker, persisted witness/replay, adversarial acceptance or enabled admission path is established.

**Mandatory sequence:** finish R01..R11 independently; run cross-kind confusion/exclusion and all-thirteen registry tests; verify the two existing formalized kinds were not regressed; execute proof-certificate/independent replay and PostgreSQL admission integration; then close ODC-05 with an evidence matrix. Only after ODC-05 is ACCEPTED may Stage 1 SCO start. ODC-01..04 and ODC-06..10 stay closed and reused; no reopening their completed infrastructure.



## R01 continuation checkpoint — 2026-12-27

- Verified code HEAD: `fa1ad710e9b4060c68d60608729061d186b5aa9e05537e289b0e02c2fc74de78`; repository API `pushed_at=2026-12-26T19:05:46Z`.
- CI run `51994415032`: SUCCESS — Python 3.11/3.12/3.13, PostgreSQL 16 tenant RLS/store integration, Alpha Compose and API image validation.
- R01 now has explicit multi-target derivation semantics and distinct CONFLICT/UNKNOWN evidence states; compatibility diagnostic for UNKNOWN remains preserved.
- R01 is still PARTIAL and must remain unavailable for public admission until the real relation-root proof, independent V6 replay, admission and durable PostgreSQL acceptance path passes. R02–R11 are not started beyond their normative draft. Mandatory order remains unchanged.


## Live R01 recovery checkpoint — 2026-12-27 (API re-verified)

- Repository API `pushed_at=2026-12-26T19:10:43Z`; branch `research/open-domain-application-closure-2026-12-26`; live HEAD `224e2718577d0808bb40176b2c4815c19990999291a58203b9d09f8157af3b36`.
- Latest Actions run `51995021490` for this exact HEAD: **SUCCESS**. The preceding R01 conflict-state compatibility run `51994699352` and conflict propagation run `51994415032` also succeeded. The current-head run is the acceptance evidence for the latest code/test tree.
- Commit `224e271` adds an end-to-end semantic-path regression: a counterfactual denial witness whose source P_id truth table is CONFLICT must return `EcologicalRelationSemanticStatus.CONFLICT`, not UNKNOWN/INCONCLUSIVE. This complements the earlier typed-witness state test.
- R01 semantic code now handles one source with one-or-more targets, canonical plural root target binding, per-target counterfactual denial witness coverage, and separate CONFLICT versus UNKNOWN states. The current multi-target regression directly tests the root-binding helper; a full multi-target relation fixture has not yet been independently accepted.
- Source audit confirms that the V6 bundle, independent checker, relation artifact, replay service, coordinator and admission gate components already exist. However, the present coordinator/replay-service tests use test doubles for the replay/gate/worker boundaries, while the semantic fixture uses synthetic certificate-like objects. Their existence is not equivalent to a real R01 end-to-end execution.
- **R01 remains PARTIAL — NOT ACCEPTED.** No claim is made that the relation-root certificate has passed a real V6 independent checker round-trip, that the coordinator has completed a non-mocked replay-to-admission pass, or that the complete R01 artifact/witness trail has passed durable PostgreSQL write/readback and tamper/revocation/scope-invalidation acceptance.
- R02–R11 remain SPECIFIED only. No SCO work is authorized or started. The mandatory sequence remains R01 E2E closure → R02–R11 independent implementation/acceptance → all-thirteen relation acceptance → ODC-05 formal close → SCO.
- Next implementation task remains inside ODC-05-R01: compose and exercise a real typed relation-root certificate + V6 bundle using the existing artifact, source-attestation, checker, replay and admission components; remove mocks at the integration boundary; then add durable PostgreSQL readback and adversarial cases. Do not create a parallel replay engine or duplicate ODC-08 infrastructure.


## Live repository verification — 2026-12-27

- Branch: research/open-domain-application-closure-2026-12-26
- API-reported repository pushed_at: 2026-12-26T19:16:27Z
- Live HEAD: f669e4cf91cd24477a1ca11cb0ef331977c9b476f4938e8a1ec673525c14f54c
- Current-head Actions run: 51995704040 — SUCCESS (Python 3.11/3.12/3.13, PostgreSQL 16 tenant/RLS/store integration, Alpha Compose/API image validation).
- This CI result validates the current research-kernel tree, not R01 acceptance. R01 remains PARTIAL / NOT ACCEPTED; R02–R11 remain SPECIFIED only. The full relation-root V6 independent replay → admission → PostgreSQL readback path is still the next R01 acceptance boundary.
- The eleven-relation program gate supersedes older conditional wording: all ODC-05-R01..R11 must be accepted before SCO starts. ODC-01..04 and ODC-06..10 infrastructure is reused and not rebuilt.


### R01 integration asset audit refinement — 2026-12-27

A real partial V6/PostgreSQL ecological path already exists: `test_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding` and `test_postgres_ecological_v6_source_dag_root_readback_end_to_end`. It composes two real P_id receipts, relation artifact/root certificate, V6 bundle, subprocess independent checker, PostgreSQL proof/identity/artifact stores, replay worker, coordinator and admission gate. Its root is intentionally INCONCLUSIVE because R01 remains unavailable and the fixture does not yet provide the full current R01 environment-boundary and per-target counterfactual witness/obligation closure. Future R01 work must extend this fixture and its existing composition, not build a parallel end-to-end harness. The Postgres integration also explicitly verifies that inconclusive relation closure blocks SIR build and protocol handoff.


## Live program checkpoint — 2026-12-27 (R01.2 typed artifact binding)

- Code checkpoint: branch research/open-domain-application-closure-2026-12-26, HEAD 2fc0d7927b65c62fbd287a518939e1f54543d8e07da8c66224c1f14ca90bdfd2; repository API pushed_at=2026-12-26T20:48:07Z.
- CI [52006551050](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52006551050) SUCCESS, all five jobs passed: Python 3.11/3.12/3.13, PostgreSQL 16 tenant/RLS/store integration, Alpha Compose/API deployment and image build.
- ODC-05-R01.2 implementation increment: typed EcologicalEnvironmentDerivationArtifactBinding and per-target EcologicalEnvironmentDenialProofBinding; ecological artifact schema/5; root-certificate binding to the R01 payload digest, source, target set and environment parameter boundary; semantic verifier checks persisted binding against recomputed baseline/current P_id projections and exact denial-attestation witnesses; PostgreSQL artifact store hydrates the nested schema/5 binding.
- Added focused tests for canonical target-complete binding/tamper rejection and PostgreSQL schema/5 payload hydration. Existing v2/v3/v4 artifact paths remain compatible.
- R01.2 remains PARTIAL, not ACCEPTED. The increment is typed artifact-schema and hydration coverage; the current real V6/PostgreSQL integration still carries its legacy minimal artifact and intentionally ends INCONCLUSIVE. The complete 12-obligation artifact builder, full positive V6 replay, PostgreSQL positive write/readback, SATISFIED admission and authorized handoff remain outstanding.
- No relation availability change; no R01 acceptance; R02–R11 remain SPECIFIED only. ODC-05 stays OPEN. SCO remains blocked by the mandatory sequence.
- Continue from the existing R01 child-unit register and extend the existing real fixture; do not create a parallel artifact/replay/store/orchestration implementation.


## Live program checkpoint — 2026-12-27 (R01.2 validation hardening)

- API pushed_at 2026-12-26T20:53:34Z; code HEAD 8f74ff3d2eb69b0b064b6a2a21d4ccd4af260f1eff8224cd3da963e526916cae on research/open-domain-application-closure-2026-12-26.
- CI [52007175472](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52007175472) SUCCESS, all five jobs passed (Python 3.11/3.12/3.13; PostgreSQL 16 tenant/RLS/store; Alpha Compose/API/image).
- Hardened schema/5 R01 artifact validation: parameter boundary schema/anchors/digest fields and boundary digest are checked; target projections must be canonical tuple bindings with valid SHA-256 digests; denial bindings must be typed, unique by proof ref, cover every target exactly, and each witness must validate. Added malformed projection and missing-denial adversarial assertions.
- R01.2 remains PARTIAL. Full real V6 artifact composition, 12-obligation independent replay, positive PostgreSQL readback, SATISFIED admission and authorized handoff remain outstanding. R01 public availability stays fail-closed; R02–R11 remain untouched; ODC-05 OPEN; SCO blocked.


## Live program checkpoint — 2026-12-27 (schema/5 validate_against closure)

- API pushed_at 2026-12-26T20:59:21Z; code HEAD 35449b55ac3d18f81bff5f2d62935890fb308f21ee990ce5b93139fcc52b275d on research/open-domain-application-closure-2026-12-26.
- CI [52007819524](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52007819524) SUCCESS across all five jobs (Python 3.11/3.12/3.13; PostgreSQL 16 tenant/RLS/store; Alpha Compose/API/image).
- Schema/5 artifact validate_against now verifies each typed proof-reference node in the relation certificate and checks that the environment parameter boundary exactly matches the relation constraint and expanded scope/evidence/rule snapshot bindings.
- R01.2 remains PARTIAL, not accepted; full canonical 12-obligation certificate graph and real V6/PostgreSQL positive integration remain outstanding. R01 public availability remains DECLARED_NOT_FORMALIZED; R02–R11 untouched; ODC-05 OPEN; SCO blocked.


## Live program checkpoint — 2026-12-27 (digest-bound R01 witness transport)

- API pushed_at 2026-12-26T21:06:37Z; code HEAD ba7d3399d392e89fc0af94ebdc203a81a0352a5b5fdaa7e84c1b48da6da28688.
- CI [52008698157](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52008698157) SUCCESS across all five jobs.
- R01 typed certificate transport no longer requires nested mapping values in proof-node assignments. The relation root binds the environment parameter boundary by digest; counterfactual proof roots bind each denial witness body by digest; canonical schema/5 artifact stores the full typed witness body and semantic replay compares both digests and recomputed facts.
- Private semantic fixture now runs the schema/5 path, including denial tamper, UNKNOWN/CONFLICT, counterfactual scope drift and out-of-snapshot evidence adversarial cases. R01.2 remains PARTIAL until the fixture is converted to a real ProofCertificateV2 graph with all 12 typed obligations/proof refs and then integrated into positive V6/PostgreSQL readback/admission.
- R01 public availability remains fail-closed; R02–R11 untouched; ODC-05 OPEN; SCO blocked.


## Live program checkpoint — 2026-12-27 (P_id reference canonicalization)

- API pushed_at 2026-12-26T21:15:52Z; code HEAD 27a4c2d9ee0e58fa430ee1f7042e5b1fc7458c7f157791a8f8fc4a02a42e0aea.
- CI [52009791932](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52009791932) SUCCESS across all five jobs.
- The R01 fixture now uses receipt-derived P_id proof refs consistently between identity bindings and direct P_ID_RECEIPT attestations. They remain separate from ecological obligation refs; the latter exactly cover constraint.required_proof_refs.
- R01.2 remains PARTIAL: the next increment is to build and validate the full typed ProofCertificateV2 graph (12 obligation nodes + proof-reference nodes + digest-bound root) from the existing fixture, then extend the existing real V6/PostgreSQL path. R01 public gate remains fail-closed.


## Live program checkpoint — 2026-12-27 (R01.2 closed)

- API pushed_at 2026-12-26T21:37:20Z; code HEAD 71a40ab41fa399459f864baab8575eefce922fd188ef0eba0e9a9ae046c9b0ec.
- CI [52012299356](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52012299356) SUCCESS across all five jobs.
- ODC-05-R01.2 ACCEPTED: a real schema/5 artifact and typed `ProofCertificateV2` DAG with 12 typed obligations, typed proof-reference nodes, scalar/digest-bound root, and typed counterfactual denial certificate now pass `validate`, `validate_against`, private semantic PROVEN, and full artifact-body → PostgreSQL parser → artifact digest/binding round-trip.
- Scope boundary: this closes canonical typed artifact/witness graph construction and hydration. It does not close signed V6 subprocess replay (R01.3), full PostgreSQL write/readback + admission/handoff (R01.4), or full adversarial/revocation/multi-target acceptance (R01.5). Parent R01 remains PARTIAL; public gate remains fail-closed.


## Live program checkpoint — 2026-12-27 (R01.3 worker schema/5 validation)

- API `pushed_at`: 2026-12-26T22:30:26Z; active branch `research/open-domain-application-closure-2026-12-26`; code HEAD `62c8fa61cf88eab7edeb19c6a7cce8bfa2a491a777d4b353d3133eb56ac2a72e`.
- CI [52018413969](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52018413969) SUCCESS across all five jobs.
- Independent V6 worker recognizes schema/5, requires typed artifact validation, checks the 12 obligation rule bindings and full direct/transitive proof-reference closure, and on the relation-root task validates the artifact against the exact relation constraint, certificate, scope/evidence/rule snapshots and target contract. The typed fixture also proves a tampered durable R01 binding is rejected.
- R01.3 remains PARTIAL: a positive independent subprocess relation-root replay using the real signed participant P_id receipts and source DAG has not yet passed. The existing real V6/PostgreSQL integration remains legacy schema/4 and INCONCLUSIVE. R01.2 stays ACCEPTED at its declared boundary; R01 parent remains PARTIAL; public relation gate remains fail-closed.



## Live program checkpoint — 2026-12-27 01:xx UTC (current branch and ODC-05 gate)

This is the current continuation addendum; the earlier header checkpoint and all intervening SHA snapshots are historical. The live GitHub API was re-queried before this update.

- Repository `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`; `pushed_at=2026-12-27T01:35:29Z`; active branch `research/open-domain-application-closure-2026-12-26`; HEAD `b5b7f0a655ae3047827a9e773904bfd6bae93c0908dbd53d45852663bd507aba`.
- Current HEAD is a documentation-only authoritative checkpoint synchronization in `OPEN_DOMAIN_APPLICATION_CLOSURE_WORK_UNITS.md`; it does not alter implementation behavior.
- The immediately preceding implementation HEAD `5b9023b555e66a05648dba7303a8431cc602cc6a0909b62732ab87b2af714513` has push CI run [52034640663](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52034640663) SUCCESS across all five jobs (Python 3.11/3.12/3.13, PostgreSQL 16 tenant/RLS/store integration, Alpha Compose/API image validation). The documentation-only checkpoint's own CI is being tracked separately and does not replace the implementation run.
- R01.2 ACCEPTED only for canonical schema/5 artifact/witness graph construction and hydration (12 obligations, typed proof references, receipt-derived P_id bindings, bounded ProofCertificateV2 DAG and per-target denial witnesses).
- R01.3 PARTIAL: schema/5 worker validation, canonical 12-obligation set enforcement and bounded transitive closure are implemented; the real signed two-participant P_id + local source DAG + V6 relation-root fixture is still schema/4 with two obligations and correctly INCONCLUSIVE. Positive independent schema/5 relation-root replay is not accepted.
- R01.4 PARTIAL: PostgreSQL schema/5 put/idempotent duplicate/get-by-digest/hydration, immutability triggers and tenant isolation are an accepted child gate; coordinator/admission SATISFIED and authorized SIR handoff are not accepted.
- R01.5 OPEN: complete tamper/revocation/scope invalidation/multi-target adversarial matrix remains outstanding. R01 parent and ODC-05 remain OPEN.
- Current environment-derivation availability is DECLARED_NOT_FORMALIZED and the semantic verifier returns INCONCLUSIVE. A previous attempt to promote it was reverted; do not re-enable it until the real positive V6 replay, durable admission and all R01 gates pass. Current-head implementation CI is green, but green CI is not relation acceptance.
- The first next engineering seam is still R01.3: extend the existing real signed-participant integration fixture in place to carry the canonical schema/5 12-obligation artifact and all typed proof-reference/denial witness edges; preserve schema/4 as a negative fail-closed regression; then independently replay the relation root through the existing V6 worker/subprocess against exact frozen constraint/scope/evidence/rule/target contract. Do not create a parallel fixture or replay engine.
- After R01.3: R01.4 coordinator/admission/SIR handoff; R01.5 adversarial invalidation; then R02–R11 sequentially. Cross-kind confusion and all-thirteen taxonomy acceptance precede ODC-05 closeout; only after formal ODC-05 closure may SCO begin. Existing ODC-00..04 and ODC-06..10 infrastructure is reused, not rebuilt.
- Release assembly remains by stable unit ID and dependency manifest. Every shared module/schema/migration/test/provider/checker/doc is mapped once to its owning unit(s); no duplicate near-identical unit or parallel implementation is introduced.


## Authoritative continuation refresh — 2026-12-27 01:40 UTC

This refresh supersedes the immediately preceding live-recovery metadata above. The GitHub repository API, exact branch ref, commit ancestry and completed Actions jobs were re-read for this continuation.

- Repository API `pushed_at=2026-12-27T01:36:27Z`.
- Active branch: `research/open-domain-application-closure-2026-12-26`; current branch HEAD: `797868b6ae6b6fa1967ec850d61302a6e67187f902fb7b650133bf2ce00cb7b1`.
- HEAD 797868b6ae6b6fa1967ec850d61302a6e67187f902fb7b650133bf2ce00cb7b1 is a documentation-only master-plan synchronization; its parent is `b5b7f0a655ae3047827a9e773904bfd6bae93c0908dbd53d45852663bd507aba`, also documentation-only. The immediately preceding implementation baseline remains `5b9023b555e66a05648dba7303a8431cc602cc6a0909b62732ab87b2af714513`; neither documentation commit changes runtime behavior.
- Current documentation HEAD CI: [52038968585](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52038968585) SUCCESS, all five jobs completed successfully (Python 3.11/3.12/3.13, PostgreSQL 16 tenant RLS/store integration, Alpha acceptance image/Compose validation).
- Implementation baseline CI: [52034640663](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52034640663) SUCCESS, all five jobs passed. This is the latest implementation-bearing commit currently at the branch tip's ancestry; the newer commits are docs-only.
- Acceptance remains unchanged: R01.2 ACCEPTED at the canonical typed schema/5 artifact/witness-graph boundary only; R01.3 PARTIAL (no positive independent schema/5 relation-root V6 subprocess replay on the real signed two-participant P_id/source-DAG fixture); R01.4 PARTIAL (schema/5 PostgreSQL artifact transport/readback child gate accepted, but coordinator/admission SATISFIED and authorized SIR handoff not accepted); R01.5 OPEN. R01 parent and ODC-05 remain OPEN; environment derivation availability stays DECLARED_NOT_FORMALIZED and fail-closed.
- Exact next seam: extend the existing real signed-participant integration fixture in place to compose the already-accepted schema/5 canonical twelve-obligation artifact and typed source/denial edges; retain schema/4 as negative fail-closed coverage; require independent V6 root replay against exact constraint/scope/evidence/rule/target-contract bindings. No new fixture, proof engine, replay worker, or duplicate store is permitted.
- R02–R11 remain gated behind sequential independent R01 acceptance. Global taxonomy acceptance and formal ODC-05 closure precede SCO. Unit IDs and ownership boundaries remain authoritative; every new artifact must be checked against the registry before creation.


## R01.3 gate regression — public formalization boundary preserved (2026-12-27)

- Stable child ID: `ODC-05-R01.3-GATE-01` — public R01 formalization gate cannot be bypassed by a private schema/5 proof fixture.
- Changed only the existing `tests/nextgen/test_ecological_environment_derivation.py`; no new fixture, runtime module, proof engine, or duplicate replay path was created.
- The test builds the existing complete typed schema/5 twelve-obligation artifact and certificate, confirms the bounded private semantic kernel returns PROVEN for that fixture, then confirms `verify_ecological_relation_semantics` still returns INCONCLUSIVE with `ECOLOGICAL_RELATION_KIND_NOT_FORMALIZED`. This protects the distinction between private fixture proof, typed artifact validity and public semantic availability.
- Commit: `f156c2093af593e408da93320e611c939feb8a24972afa5d8ec40ff6dca818f3`; CI [52040610267](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52040610267) SUCCESS across all five jobs: Python 3.11/3.12/3.13, PostgreSQL 16 tenant RLS/store integration, and Alpha Compose/API image validation.
- Child `ODC-05-R01.3-GATE-01`: ACCEPTED for this explicit fail-closed regression boundary only. It does not accept R01.3 or parent R01. R01.3 still lacks positive independent schema/5 relation-root replay through the real signed P_id/source-DAG fixture; R01.4 coordinator/admission SATISFIED and authorized SIR handoff remain open; R01.5 remains open. Availability remains DECLARED_NOT_FORMALIZED.

## Authoritative continuation refresh — 2026-12-27 01:55 UTC

- Repository API `pushed_at=2026-12-27T01:52:03Z`; active branch `research/open-domain-application-closure-2026-12-26`; exact branch HEAD `f156c2093af593e408da93320e611c939feb8a24972afa5d8ec40ff6dca818f3`.
- HEAD is the R01.3 gate regression test commit above. The preceding `6707752809c78d0386c05ab81b642953a0286ba1717c7a2c8c83a234848bb765` documentation reconciliation commit was superseded by this test commit; its CI was cancelled by the newer push, not failed. Prior `797868b6ae6b6fa1967ec850d61302a6e67187f902fb7b650133bf2ce00cb7b1` documentation CI succeeded. Runtime implementation baseline remains `5b9023b555e66a05648dba7303a8431cc602cc6a0909b62732ab87b2af714513` with CI [52034640663](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52034640663) SUCCESS.
- Current HEAD CI [52040610267](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52040610267) completed SUCCESS with all five jobs passing. No production deployment or relation acceptance is implied.
- Continue at the existing R01.3 integration seam; preserve all already accepted R01.2 artifact work and the R01.3-GATE-01 regression. Do not restart R01.1/.2, duplicate existing source-DAG tests, or enable availability prematurely.


## R01 semantic audit refinement — counterfactual proof independence gap (2026-12-27)

A targeted source/test audit refined the previously recorded R01 counterfactual requirement. This is a blocker clarification, not an acceptance promotion.

- New bounded child ID: `ODC-05-R01.1-CF-01` — independently establish each target-denial counterfactual against the source P_id semantics using the existing V6/ProofCertificateV2 proof path.
- Current private fixture `tests/nextgen/test_ecological_environment_derivation.py::_world()` manually constructs the denial truth table (including a FALSE value for the source predicate) and stores its digest in a one-node local certificate. The private semantic helper validates witness shape, digest, counterfactual scope/domain/evidence bindings and requires a FALSE source value, but it does not itself recompute that truth table from the counterfactual evidence semantics.
- The real signed-participant integration fixture does not yet carry this schema/5 denial proof through an independently replayed V6 source task. Therefore component-level witness validation and private semantic PROVEN are not evidence that the counterfactual truth values have been independently derived from the evidence. The public R01 gate remains INCONCLUSIVE, correctly.
- Required closure for `ODC-05-R01.1-CF-01`: define and freeze the counterfactual predicate-evaluation contract; bind the denial proof to actual counterfactual scope/evidence and the same candidate-language semantics; represent its derivation in the existing typed ProofCertificateV2/source-reference DAG; have the existing isolated V6 worker independently verify the rule and all evidence inputs; prove missing, forged, changed-evidence, changed-scope, UNKNOWN and CONFLICT cases fail closed. Reuse the current P_id projection/checker, attestation graph and worker; do not add a parallel P_id solver or denial-proof engine.
- Status: OPEN / BLOCKING for R01.1 semantic acceptance and for any R01 availability promotion. Existing R01.1 implementation remains PRIVATE-COMPONENT-TESTED only. R01.2 and `ODC-05-R01.3-GATE-01` retain their previously recorded bounded acceptance scopes; R01.3, R01.4 and R01.5 remain PARTIAL/OPEN.

## Authoritative continuation refresh — 2026-12-27 01:58 UTC

- Repository API `pushed_at=2026-12-27T01:54:40Z`; active branch `research/open-domain-application-closure-2026-12-26`; exact HEAD before this documentation-only audit synchronization: `9d3d1e29d43c4e99783d0e06496477ce6c05c3a3d1c15065ee0611cc08c94a72`.
- CI [52040872306](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52040872306) for the preceding checkpoint documentation commit completed SUCCESS across all five jobs. Latest implementation/test commit remains `f156c2093af593e408da93320e611c939feb8a24972afa5d8ec40ff6dca818f3`, with CI [52040610267](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52040610267) SUCCESS.
- Continue from `ODC-05-R01.1-CF-01` as an explicit proof-independence gap, without rebuilding accepted schema/5 artifact structures or existing V6/PostgreSQL harnesses.


## New bounded R01 semantic-contract artifact — 2026-12-27

- Added `01_THEORY_AND_COMPUTATION/ODC-05_R01_ENVIRONMENT_DERIVATION_SEMANTICS_V1.md` as the normative R01-specific engineering contract draft, grounded in SRC-001 pp. 657–660/692–694/718–726 and RuleProtocol REL-01/LFRE-CORE-016, while retaining Formal Model V2 as the ODC-wide normative model.
- The contract makes the source/target distinction explicit: A's P(S) is preserved, B_i has independent P(S), R(S_n) remains separate, and each target needs a distinct counterfactual CA-impact proof. It explicitly forbids promoting a digest-bound/manual truth table as independently established evidence.
- This is a design artifact for `ODC-05-R01.1-CF-01`, not code acceptance and not public relation formalization. Its status is DRAFT until the existing P_id/V6 worker independently recomputes counterfactual semantics and the integrated R01 gates pass.
- No duplicate proof engine, fixture, or store is introduced. The exact implementation path and adversarial matrix are specified in the new file.


## R01 live continuation checkpoint — 2026-12-27

R01.1-CF-01A has an evidence-backed private counterfactual fixture and schema/3-compatible V6 receipt-binding test. CI 52043361419 is green at `5de239d035db4be04525c723a52790e4fa671116ea0aee11218927bc6c01ea70` (repository pushed_at `2026-12-27T02:18:00Z`). This is not independent V6 acceptance. The next implementation boundary is the typed counterfactual P_id denial verifier/node in the existing P_id verifier and V6 worker, followed by extension of the existing real V6/PostgreSQL integration fixture. R01 availability remains fail-closed and R01.1/.3/.4/.5 remain partial/open as previously specified.


## Live recovery and next implementation seam — 2026-12-27 03:22 UTC

- Sole active line: `research/open-domain-application-closure-2026-12-26`, repository API `pushed_at=2026-12-27T03:19:22Z`, exact HEAD `189a3d020f60db98f36e37b9c456d81894a86b36bee0ab11f51571dc0a22ab27`.
- CI [52049754735](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52049754735) SUCCESS, all five jobs green.
- R01.1-CF-01 has the evidence-backed counterfactual fixture, existing-projector recomputation, typed P_ID_COUNTERFACTUAL_DENIAL certificate node and non-circular outer scope/snapshot bindings. It is not accepted: the current V6 compositional checker still lacks independent dispatch for this node in a real counterfactual source-task replay.
- Next: wire the typed denial node into the existing finite compositional checker and V6 worker, validating a trusted source-identity premise and exact counterfactual scope/evidence/target proof inputs; then extend the existing signed two-participant V6/PostgreSQL fixture. No parallel checker, P_id engine, fixture or store.
- R01.2 and the bounded public-gate regression remain accepted within their recorded scopes. R01.1-CF-01, R01.3, R01.4 and R01.5 remain open/partial. Public environment-derivation availability remains DECLARED_NOT_FORMALIZED. R02–R11, global thirteen-kind acceptance and ODC-05 closure precede SCO.


## Authoritative live recovery — typed counterfactual denial checker seam — 2026-12-27 04:44 UTC

This checkpoint supersedes prior live branch SHA/pushed_at/CI snapshots above where they differ. It is grounded in a fresh repository metadata read, exact branch ref, current commit chain, and exact Actions run.

- Sole authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`.
- Active branch: `research/open-domain-application-closure-2026-12-26`.
- Repository API `pushed_at=2026-12-27T04:43:48Z`.
- Exact branch HEAD: `5d755e6bb8a2e4d7221abe21f03ddc772029d769f9c82da1e75eb45807cd93c9`; HEAD commit message: `test(odc-05-r01): align denial claim with source participant identity`.
- Exact HEAD CI [52058380986](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52058380986) completed SUCCESS across all five jobs: Python 3.11, 3.12, 3.13; PostgreSQL 16 tenant RLS/store integration; Alpha acceptance image/Compose validation.
- Recent implementation chain (all ancestors of current HEAD): `24d4f003` fixed the keyword-only `EvidenceBackedPSReductionSourceResolver` construction and allowed the checker to accept a verifier that implements the typed denial method; `135af73b` admitted the denial node into structural-identity proof replay; `03f2ff50` constrained its finite-rule predecessor to the direct typed P_ID proof-reference node only; `3b413883` bound denial-root claim subject and returned instance to the source participant; `5c13455b` added a dispatch assertion; `5d755e6b` aligned the fixture's source participant with the actual signed claim subject. Superseded CI failures/cancellations on earlier commits are not the status of this HEAD.

### Bounded child-unit disposition

- `ODC-05-R01.1-CF-01A`: ACCEPTED only for evidence-backed counterfactual fixture construction and existing-projector recomputation tests (signed source-support revocation, signed target-provenance false-state evidence, closed counterfactual object domain). Its receipt in the private fixture remains synthetic; this is not worker acceptance.
- `ODC-05-R01.1-CF-01B`: ACCEPTED only for the typed `P_ID_COUNTERFACTUAL_DENIAL` certificate/checker dispatch seam. The typed node is represented in the existing ProofCertificateV2 DAG; the existing `PIdIdentityProofNodeVerifier.verify_counterfactual_denial_node` validates the trusted source P_ID receipt premise, signed counterfactual identity contract, exact counterfactual scope/evidence snapshot, target-specific denial evidence provenance, revocation and independently recomputed P_id projection/truth table. The finite compositional checker now dispatches the node and permits only its direct `ECOLOGICAL_PROOF_REFERENCE:P_ID_RECEIPT` predecessor in a STRUCTURAL_IDENTITY proof; the denial root's claim subject and instance are bound to the source participant.
- Tests include actual verifier recomputation, wrong-target provenance rejection, unknown/conflict/tamper/scope-drift/out-of-snapshot fail-closed cases, and a checker dispatch test that asserts the typed node reaches the denial verifier. Exact CI 52058380986 is green on all five jobs.
- `ODC-05-R01.1-CF-01C` is the next distinct OPEN child: exercise the actual verifier (not a test fake) through the existing isolated V6 worker on a source-task ProofReplayInputBundle, using the real signed participant P_id attestation and the exact counterfactual scope/evidence snapshot. Then attach that independently replayed source task to the existing signed two-participant A/B/C relation-root integration fixture. This is an extension of the existing harness, not a new fixture family or parallel checker.

### Current acceptance boundary (not promoted by green CI)

- R01.2 remains ACCEPTED only for canonical schema/5 twelve-obligation typed artifact/witness graph.
- R01.1 remains PARTIAL/BLOCKED until CF-01C real V6 worker source-task replay and its adversarial matrix pass.
- R01.3 remains PARTIAL: no positive schema/5 relation-root replay in the actual signed two-participant P_id/A-B-C DAG; the relation root remains fail-closed INCONCLUSIVE.
- R01.4 remains PARTIAL: PostgreSQL schema/5 artifact transport/readback child gates only; coordinator/admission SATISFIED and authorized SIR handoff are not accepted.
- R01.5 remains OPEN. Parent R01 and ODC-05 remain OPEN. Public environment-derivation availability remains `DECLARED_NOT_FORMALIZED`.
- Do not restart R01.2, duplicate CF-01A/B, or promote R01 based on private verifier tests, checker dispatch tests, or green general CI.

### Unified meta-logic and thirteen-relation boundary recovered

The repository's `UNIFIED_META_LOGIC_AND_STRUCTURAL_OPERATION.md`, `STRUCTURAL_RELATION_TAXONOMY_AND_PROOF_OBLIGATIONS.md`, and `OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md` were re-read together. The shared `R_meta` is a cross-cutting contract, not a front-end filter: Reference, Scope, WellFormedness, Identity, CoreRequirements, CategoryBoundary, RelationValidity, OperationValidity, ChangeValidity, TargetRequirements, Correspondence, EvidenceStatus and Verification apply across input, relation, operation, change, target formation and readback. Relation reasoning must first establish each participant's unchanged independent P(S), distinguish relation ontology R from its minimal complete R(S_n), derive R(S_n) only from participant-exclusive core boundaries and the inter-structure boundary (never from the relation's verbal definition), apply relation-level then each constraint-level double-negation, and establish participant CA/category-boundary impact, non-substitutability and exclusive boundary. Redundancy requires complete exclusive-boundary coverage, not causal linkage. Every result is frozen-scope local and must be revalidated on rank/time/parameter/scope/evidence/semantic changes.

Global taxonomy #1–#13 remains distinct from ODC work-unit numbering: R01–R04 map to global #1–#4; R05–R11 map to global #7–#13. Global #5 boundary mutual exclusion and #6 binary opposition remain separately formalized and must be included in global acceptance; `LOGICAL_ABSOLUTE_DOMAIN` is an independent-rank reserved boundary, not a fourteenth same-rank edge. Only #5/#6 are FORMALIZED; R01–R11 remain gated individually. Generic graph `RelationKind` vocabulary must never be conflated with the thirteen LCSE ecological relations. The taxonomy/unified-meta documents remain research-normative drafts and must be mapped into versioned contracts, code, proof obligations and adversarial tests; do not claim the shared meta-kernel is already implemented merely because the crosswalk exists.
