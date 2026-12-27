# Open-domain application-closure continuation checkpoint — 2026-12-26

## Mandatory live recovery

Before every resume, query repository API `pushed_at`, all branches, this branch HEAD, parent chain, changed files and latest Actions. This file is a handoff aid, not a substitute for live GitHub facts.

- Repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`
- Only authorized repository. Do not read, cite, or operate the other two repositories.
- Working branch: `research/open-domain-application-closure-2026-12-26`
- Last fully green code checkpoint: `d8b56321df11a8e0eae0875832fb412c3e96d5101977218e9cd48a99d9b23155`
- Documentation-only synchronization commits followed that code checkpoint. Current branch HEAD and API `pushed_at` must be re-queried live; do not treat this checkpoint file's commit as current.
- Latest fully green Actions run: [51870489234](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51870489234), conclusion SUCCESS, HEAD `d8b5632...`; subsequent `23e7c52...` changes documentation/checkpoint files only.
- main remains separate and has not been merged. Do not perform a blind merge.

## Non-negotiable open-domain definition

**Open-domain application closure is task-local application closure, not exhaustive reconstruction of an unknown global universe.**

An application reconstructs and computes only the structures, relations, operations, evidence and proof obligations actually required by the current task. It must return a complete, scoped, verifiable result and correctly preserve out-of-scope unknowns, unsupported semantics, evidence insufficiency, conflicts, resource limits and future changes. Unrelated unknown global data and optional non-required records do not create dependencies and do not block a task. A required unknown or conflict is explicitly handled, not relabelled as success.

The normative definition and equations are in:
- `01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md`
- `01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_LOCALITY_AND_REDUCTION_BRANCHES.md`
- `01_THEORY_AND_COMPUTATION/STRUCTURAL_RELATION_TAXONOMY_AND_PROOF_OBLIGATIONS.md`

V1 `OPEN_DOMAIN_APPLICATION_CLOSURE_SPEC_V1.md` is retained as historical baseline; V2 is normative.

## Theory/architecture synchronization completed

- Formal model V2: local task frame, S_target four elements, P(S)/P_id/P_task/P_exec/R(S_n), seven-step reduction, five preclassification dimensions, four meta-classes/24 type IDs, five structural elements, task-required relation semantics, manifest-bound closure, explicit out-of-scope dispositions, canonical presentation, three-axis incremental closure, resource and proof boundaries.
- Structural computation orchestration V1: separate post-ODC stage for five-element necessity, S_target stabilization/full stability, Event/affair state, instantaneous/non-instantaneous lifecycle, Nmind, ThinkGraph multidimensional integration/path choice, and learning/knowledge/algorithm memory with approval and private-asset isolation.
- Combined engineering registry: ODC-00..11 and SCO-01..08 have separate IDs, dependencies and acceptance evidence.

## Current code and CI facts

### Implemented and tested in current checkpoint

- `application_closure.py`: typed local closure contract/result; explicit terminal states; iterative (non-recursive) dependency cycle detection.
- Required obligations alone form the task dependency graph. Optional `NOT_REQUIRED` records do not introduce missing dependencies or cycles into the task's dependency closure. A required obligation cannot depend on an optional one.
- `application_closure_manifest.py`: status-independent `TaskObligationDefinition` manifest is separated from runtime `ClosureObligation` outcomes; exact definition-set comparison binds obligation refs, dimensions, required flags, dependencies, evidence refs and reason codes.
- Manifest binds request, scope ID/digest, target contract digest, generator identity and source bindings; a caller-supplied trusted verifier is mandatory and fails closed.
- Runtime outcome digest separately binds statuses; the final result digest binds manifest, complete runtime obligation digest, out-of-scope disposition and closure result.
- REPORT / REQUEST_SCOPE_EXPANSION / REJECT out-of-scope policies produce distinct typed dispositions.
- Tests cover manifest mismatch, status-independent plan binding, trusted verifier rejection/exception, deep dependency graphs, optional unrelated records/cycles and terminal states.
- Package exports expose the manifest-bound API.

### Latest CI

Run `51870489234` is fully green:
- Python 3.11 / 3.12 / 3.13 research-kernel tests, compileall and JSON validation: success.
- PostgreSQL 16 tenant RLS/store integration: success.
- Alpha Compose PostgreSQL acceptance deployment: success.

A preceding run exposed a stale test asserting that an optional record's dangling dependency must block closure. That assertion contradicted task-local semantics; it was corrected, and the latest run above passed. Do not resurrect the old assertion.

### Still NOT complete / not to be misreported

ODC-01 is implemented/tested at the contract-evaluator slice, but is **not integrated or accepted as complete application closure**:
- No verified-`OpenDomainScopeSnapshot` to unified closure-contract adapter yet.
- Not yet wired through every `OpenDomainApplicationService` / `OpenDomainPipeline` exit.
- Trusted manifest verifier is an injected interface; production signing/key management is not integrated.
- Evidence refs are bound, but source trust, existence, validity/expiry/revocation and proof/checker replay are not yet fully integrated into this closure envelope.
- Full `Presentation=(Kind,Payload,Scope,Preconditions,Evidence,Status,Trace,Certificate)`, independent checker and real readback are still ODC-07 work.
- Scope-expansion disposition exists; persistence, approval and actual new-frame/recompute workflow remain to be integrated with ODC-08.

ODC-02 has a source-grounded base registry with four meta-classes and SI-01..SI-24 IDs, but full orthogonal sub-axis compatibility, task applicability/trigger conditions, five-element necessity mapping and proof obligations are not accepted. ODC-03..09 remain PARTIAL; ODC-10 is not accepted; ODC-11 deployment/operations not started.

## Documentation synchronization commit

The live ODC status has also been synchronized into README, the ODC work-unit ledger, and the combined ODC/SCO engineering registry in documentation-only commits after code checkpoint `d8b5632...`. These commits do not change the code tested by run `51870489234`.

## Exact next work — do not re-plan completed units

1. ODC-01 integration: build a contract adapter from a resolver-verified `OpenDomainScopeSnapshot` (scope digest binds object/semantic/evidence axes, rule, precision, observation and resource bounds); bind target contract digest; inject trusted manifest planner/verifier; map actual pipeline result into runtime obligation outcomes; enforce REPORT/REQUEST_EXPANSION/REJECT at the application boundary.
2. Unify closure with existing `LocalScope`, `present_local_result`, `OpenDomainScopeSnapshot` and `OpenDomainPipeline`; no parallel closure definitions.
3. Complete ODC-02 type/element mapping and ODC-03 seven-step reducer; then ODC-04 P(S)/P_id, ODC-05 R(S_n), ODC-06 operations, ODC-07 presentation/checker/readback, ODC-08 three-axis delta/revalidation, ODC-09 S_target lifecycle.
4. ODC-10 cross-domain adversarial acceptance; ODC-11 Alpha operational packaging.
5. Only after ODC acceptance start SCO-01..08 per `STRUCTURAL_COMPUTATION_ORCHESTRATION_ALGORITHMS_V1.md`.

Do not repeat U12/U21/U22/U23. Do not require every relation kind to be formalized; formalize and prove only relations actually required by the task. Do not claim Production GA from Alpha Compose success.


## Live recovery addendum — 2026-12-26 02:46 UTC

This addendum supplements, and does not replace, the live API checks required above.

- Current code checkpoint before this documentation synchronization: `1bc2107e393e44da2a082829cb118dadce3b81fe8ef87534729e6982bfb65897`.
- CI run `51885787021` completed successfully: Python 3.11/3.12/3.13, PostgreSQL 16 tenant RLS/store integration, and Alpha acceptance Compose deployment all succeeded.
- Preclassification planner baseline `771427d...`; current scope/evidence binding is in `471c59f...` plus fixture correction `1bc2107...`.
- Five-axis preclassification is a separate task-relative routing contract; it does not replace the four-meta-class/24-type registry or five-element evaluation, and it does not reimplement the seven-step reducer.
- The planner and scope binding are implemented and tested. They are not yet application-closure-adapter/pipeline integrated, and therefore ODC-02A is not ACCEPTED.
- Evidence refs from each preclassification assessment must be members of the frozen evidence-domain snapshot. This is enforced by `OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_EVIDENCE_OUTSIDE_SNAPSHOT`.
- Target contract signers (HMAC and Ed25519) bind the preclassification digest; the PostgreSQL scope resolver rejects a missing or mismatched digest.
- The legacy package-level `ReductionBranch` export remains the `locality.py` enum; the new planner enum is imported from its own module and no longer shadows the public API.
- Do not repeat U12/U21/U22/U23 or the existing locality branch gate. Next audit: map the existing reduction and proof pipeline to ODC-03/04/05 using code/tests, then integrate the preclassification result into the application closure obligation graph before Alpha/production work.


## Latest verified code CI

- Commit: `bd1f377d284081936d557c307450ecbe1a16fe6ab79e5ddfcc8082a4d5b9799e`
- Run: `51887273137` — SUCCESS
- Python 3.11 / 3.12 / 3.13: SUCCESS
- PostgreSQL 16 tenant RLS/store integration: SUCCESS
- Alpha PostgreSQL acceptance Compose harness: SUCCESS


## Live recovery addendum — 2026-12-26 03:17 UTC

- Verified code checkpoint: `dcd65bec57b37317d8be9f76dcacf2c282e636f7a2fcd81edbc0a2ba464e144c`.
- CI run `51888997705` SUCCESS: Python 3.11 = 948 passed / 6 skipped; Python 3.12 and 3.13 green; PostgreSQL 16 tenant RLS/store integration green; Alpha acceptance Compose green.
- Preclassification schema version advanced to 1.1.0. Branch plans now preserve explicit contracts and participant proof refs; four verifier roles are separated. Paradox branch is UNSUPPORTED; non-decisional M3 semantics align with existing locality binder.
- Next distinct unit: composite typed branch-plan binding to existing `ReductionAnchor` and `MetaLogicContext`, then handoff into Nmind/kernel. Do not duplicate existing locality branch gate, seven-step reducer, EAG-PS, P_id or relation semantics.


## Live recovery addendum — 2026-12-26 03:31 UTC

- Code checkpoint: `1f7c31dd05c24533152fae2abbf72e767fe40aadf1d270d85905b47001ae4e99` passed CI run `51890322242`.
- Python 3.11: 954 passed / 6 skipped; Python 3.12 and 3.13 green; PostgreSQL 16 tenant RLS/store integration green; Alpha PostgreSQL acceptance Compose green.
- ODC-02B branch-plan → existing locality branch gate → MetaLogicContext adapter is implemented/tested.
- ODC-02C target/scope-bound Nmind application, trace digest and replay guard are implemented/tested; existing `validate_nmind` accepts the bound Nmind.
- Next ODC-02D is the live pipeline preflight/runtime handoff. Current application service closure evaluation occurs after pipeline execution; do not misrepresent it as a preflight plan already controlling execution. Build the preflight boundary and connect the runtime-produced P(S)/P_id/relation proofs to the branch binding before claiming end-to-end closure.


## Live continuation addendum — 2026-12-26 14:24 UTC

- Repository API pushed_at: 2026-12-26T14:22:41Z; working branch HEAD: c2271d159f6256799fe2d43b164c862db4602fd82aa7f70c157861a2f25e4bdb.
- Commit 31af89f9... added a verified-preclassification preflight gate to OpenDomainApplicationService. The service now requires a typed, digest-bound evaluator whenever the frozen scope carries a preclassification. Non-DETERMINATE outcomes return a scoped blocked result before pipeline.run_scoped; a regression test asserts the pipeline call list remains empty. CI 51960266029 SUCCESS across Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose.
- Commit c2271d1... wires the same evaluator dependency through create_postgres_open_domain_application; Actions run 51960591754 was pending at this checkpoint.
- ODC-02B/C are implemented/tested and StructuralRuntime consumes the binding before kernel checks. ODC-02D is split: D.1 application preflight gate implemented/tested; D.2 PostgreSQL composition wiring committed/pending CI; D.3 actual cross-runtime handoff from determinate OpenDomain plan plus P(S)/P_id/R(S_n) proofs into the composed Nmind/operation execution and readback remains.
- structure_information_taxonomy.py and structure_information_evaluator.py implement and test the four meta-classes/24 types, orthogonal axes and task-relative five-element accounting. Do not repeat them; integrate them into the durable composition and closure proof chain.
- application_closure.py, application_closure_manifest.py, and open_domain_application_closure.py are layered evaluator, manifest-binding, and runtime-projection responsibilities, not three competing closure engines. Keep one canonical obligation manifest and one present_local_result path.
- Alpha Compose remains a PostgreSQL acceptance harness only, not an API-serving Alpha deployment. Do not claim Production GA.


## Live continuation addendum — 2026-12-26 14:27 UTC

- Current branch HEAD: 88258cb884455d33159e537e76b46cd41d116bbed3d44965105ed3a5b0e006b1; repository API pushed_at at last live query: 2026-12-26T14:24:14Z.
- Latest full Actions run 51960769320 for HEAD 88258cb... completed SUCCESS: Python 3.11/3.12/3.13, PostgreSQL 16 tenant/RLS/store integration and Alpha Compose acceptance all green. This run includes the c2271d1 PostgreSQL preflight-factory wiring and the synchronized ODC documents.
- The c2271d1 code path is therefore CI-verified; the earlier run 51960591754 was cancelled by the subsequent checkpoint run and is not used as success evidence.
- Source/test audit correction: ODC-03 through ODC-09 are not blank units. Existing assets are distributed across locality, EAG-PS, P_id, relation semantics, operation registry/runtime, ThinkGraph, SIR V2, protocol coordinator, proof impact/revalidation and PostgreSQL stores. The work ledger now lists the audited source paths and focused test counts. These existing engines must be reused; only integration gaps remain.
- ODC-02 taxonomy/evaluator: four meta-classes/24 types, orthogonal axes and task-relative five-element accounting exist with 9 evaluator tests and 9 taxonomy tests. Five-axis preclassification remains a separate branch-selection layer.
- ODC-02D.1/.2 preflight boundary and PostgreSQL composition wiring are implemented and CI-verified. ODC-02D.3 cross-runtime execution/readback composition remains.
- Alpha Compose green means PostgreSQL acceptance only; it does not deploy an API-serving Alpha service.


## Live continuation addendum — 2026-12-26 14:37 UTC

- Live branch HEAD: ffbc307d4d519e902c0565c733192e35db734137e7be5da4cfba9c06158eb376; repository API pushed_at at last live query: 2026-12-26T14:34:51Z.
- Latest full Actions run 51961987193 for HEAD ffbc307... completed SUCCESS: Python 3.11/3.12/3.13, PostgreSQL 16 tenant/RLS/store integration, and Alpha Compose acceptance all green.
- The PostgreSQL application factory now forwards the four-meta-class/24-type/five-element evaluation resolver, the five-axis preflight evaluator, and the manifest verifier/verifier identity. These are injected trusted dependencies; no fake domain provider or trust root is introduced.
- The superseded post-run-only preclassification resolver has been removed. One preflight resolver now owns this function. A DETERMINATE result is accepted only if its plan exactly equals the canonical derived plan, has valid plan/result digests, includes one valid classification digest per participant, and contains every expected verified assessment/evidence/trigger/participant-proof reference. The forged-plan regression proves this fails before pipeline entry.
- ODC-02D.1/.2 are IMPLEMENTED + TESTED + PostgreSQL-COMPOSED + CI-VERIFIED. ODC-02D.3 remains the explicit branch-plan application into the actual SIR/ThinkGraph/Nmind execution composition; do not mark it complete from preflight alone.
- Alpha Compose is green but remains a PostgreSQL acceptance harness, not an API-serving Alpha deployment. Real OIDC/JWKS, generator/evidence/formal providers, KMS/HSM, execution/readback/compensation providers and operational hardening remain deployment prerequisites.


## Alpha deployment continuation — 2026-12-26 14:42 UTC

- Branch HEAD at this checkpoint: 051a0be1b5c37a84b55121d1cb7d16acd37b027b0957fd7458ec50e109cb2ddc; repository API pushed_at: 2026-12-26T14:40:06Z.
- Alpha-01 API-serving container and fail-closed provider injection host implemented in commit 051a0be. It uses the existing FastAPI boundary, a typed AlphaProviderBundle, and operator-controlled module:function factory. Missing provider factory prevents startup. No fake trust roots or providers are bundled.
- CI run 51962578166 SUCCESS includes Python 3.11/3.12/3.13, PostgreSQL 16, the existing Alpha PostgreSQL acceptance Compose run, Alpha API Compose validation and API image build.
- This verifies the API host image and deployment configuration, not a live provider-backed API deployment. ALPHA-02 real providers/trust root and ALPHA-03 operational hardening remain open; Production GA is not claimed.
- Detailed unit boundaries are in 00_PROJECT_CONTROL/ALPHA_DEPLOYMENT_WORK_UNITS.md.


## Live continuation addendum — 2026-12-26 15:03 UTC

- Branch HEAD: 54d9b7d3d0ee6564104a97c31f1df7c5ef33351ca2a581151e4ce78353ccc21d; repository API pushed_at: 2026-12-26T15:00:20Z.
- Latest full CI run 51964880566 SUCCESS across Python 3.11/3.12/3.13, PostgreSQL 16, Alpha PostgreSQL acceptance, Alpha API Compose validation and API image build.
- ODC-02D is complete for the implemented application path: (1) preflight rejects non-DETERMINATE states before pipeline execution; (2) PostgreSQL composition injects the trusted evaluator and structure-information/manifest dependencies; (3) the SIR builder receives the canonical plan and rejects assembly unless the target Nmind has the matching branch-binding trace and branch-specific MetaLogicContext. Unsupported paradox and non-decisional-special compositions remain fail-closed.
- The SIR boundary does not implement a new reducer; it enforces the existing locality/MetaLogicContext/Nmind branch adapter. EAG-PS, P_id, relation semantics and the seven-step workflow remain existing core assets.
- Alpha API host now requires a PostgreSQL-backed application with verify_schema(); /health/ready combines schema verification and provider readiness. Protocol readiness also combines application readiness and protocol provider readiness. This is still an image/host, not a live provider-backed deployment.


## Latest live checkpoint — 2026-12-26 15:04 UTC

- Repository API pushed_at: 2026-12-26T15:03:38Z; branch HEAD: 6dc9cdfbdccf28c03bfa1decb00028d8b96d712f66099e96427f174d90ef64f0.
- Latest fully green code CI run: 51964880566 SUCCESS on parent code commit 54d9b7d... across Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha acceptance/API image build. The current HEAD is a documentation-only checkpoint commit; run 51965284861 was in progress at the time of this note.
- ODC-02D is complete for OpenDomain -> application closure -> SIR/ThinkGraph assembly. The SIR builder now enforces the verified plan's branch binding and MetaLogicContext before accepting the target Nmind context.
- Alpha-01 is image-build-verified. AlphaProviderBundle requires a PostgreSQL-backed application with verify_schema(); readiness requires schema verification plus the provider readiness probe. A real operator provider bundle is still required before live deployment.


## Live ODC-10 acceptance checkpoint — 2026-12-26 15:12 UTC

- Branch HEAD at this checkpoint: 0a32bb2192f916e4cb84799274f750e9b3168aa92b2b72dc00beb9b7eb7a7306; repository API pushed_at: 2026-12-26T15:09:07Z.
- Latest full CI run 51965938651 SUCCESS: Python 3.11/3.12/3.13, PostgreSQL 16 tenant/RLS/store integration, Alpha PostgreSQL acceptance, Alpha API Compose validation and API image build.
- ODC-10 now includes a three-domain local-closure matrix (finance, logistics, workflow), proving task-local deterministic closure without global object-domain closure. Existing regressions cover required unknown relation, out-of-scope policy, conflicts, resources, expansion and replay.
- ODC-00..10 are code-level accepted for currently implemented relation/runtime/provider interfaces. This does not mean all 13 ecological relations or every domain-specific algorithm are implemented; unsupported required relations remain UNKNOWN/INCONCLUSIVE. Alpha live provider deployment remains open.
- ODC work-unit table has been corrected against current source/test assets; previous PARTIAL labels that merely reflected missing end-to-end acceptance no longer imply those existing engines are absent.


## Structural-computation stage handoff — 2026-12-26 15:15 UTC

- ODC-00..10 code-level acceptance is recorded in OPEN_DOMAIN_APPLICATION_CLOSURE_WORK_UNITS.md and the three-domain closure test passed in CI run 51965938651.
- The next independent phase is SCO-01..SCO-08, using the existing algorithm architecture document. A source audit found SCO-01, SCO-05 and SCO-06 already have substantial implementations; SCO-02 target stabilization is the first genuinely missing high-priority algorithm; SCO-03/04 and SCO-07 remain partial/not started; SCO-08 final integration remains partial.
- New source-of-truth ledger: 00_PROJECT_CONTROL/STRUCTURAL_COMPUTATION_WORK_UNITS.md. Do not rebuild existing five-element evaluator, Nmind, StructuralRuntime, Event base model or ThinkGraph DAG planner.


## Live continuation after structural-computation work began

- Current source-of-truth status is in `STRUCTURAL_COMPUTATION_WORK_UNITS.md`; SCO-01..08 are a post-ODC phase, not unfinished ODC work.
- SCO-02 target stabilizer was added after the earlier audit snapshot. Its full-lock verification was hardened to replay independent source/evidence/proof verifiers in commit `de5e970...`.
- Current branch head at this checkpoint update must be re-queried from GitHub. CI run `51971377667` is the verification gate for `de5e970...`; until green, the hardening is implemented but not yet CI-verified.
- ODC-00..10 remains task-local application closure for the supported relation/runtime interfaces. It does not claim global-universe reconstruction or universal support for all relation families. ALPHA-01 image build is CI-verified; live operator provider deployment and operational acceptance remain open.


## Live continuation addendum — 2026-12-27T02:18Z

This addendum supersedes older checkpoint statements where code/CI evidence is newer. Live branch `research/open-domain-application-closure-2026-12-26`; HEAD `5de239d035db4be04525c723a52790e4fa671116ea0aee11218927bc6c01ea70`; repository API `pushed_at=2026-12-27T02:18:00Z`; CI `52043361419` passed all five jobs. R01.2 remains accepted only at its canonical artifact/witness boundary. R01.1-CF-01A is implemented/private-fixture-tested, but real V6 counterfactual P_id replay is still absent; R01.1, R01.3, R01.4, R01.5 and parent R01 remain partial/open. Public relation availability remains `DECLARED_NOT_FORMALIZED`. Continue at the typed counterfactual P_id denial verifier in the existing P_id/V6 path; do not rebuild R01.2 or create a parallel E2E harness.
