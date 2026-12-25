# NGM Alpha Acceptance Criteria V1

> **Acceptance contract versus implementation status:** The requirements in this document remain normative. Older status snapshots below are superseded; use [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](../00_PROJECT_CONTROL/NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md) and [NGM_ENGINEERING_UNIT_REGISTRY_V2.md](../00_PROJECT_CONTROL/NGM_ENGINEERING_UNIT_REGISTRY_V2.md) for current code/CI evidence.

**Current status (2026-12-26):** PRE-ALPHA ENGINEERING CONTRACT — NOT AN ALPHA SERVICE RELEASE. Last green code/test HEAD `330b5e7fed96f0105329dbed81b6c381105d17b33b698c4c0456bf34e0d3d3eb`; CI [51841866906](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51840185292): Python 3.11/3.12/3.13 each 863 passed / 6 skipped, PostgreSQL 16 82 passed, Alpha Compose PostgreSQL acceptance 82 passed, compileall/JSON checks passed.

Verified: bounded P_id and EAG-PS proposal bridge; tenant-bound immutable proposal batches and providerless P_id replay; POSIX resource-bounded semantic-proposal subprocess adapter; typed SEARCH_INCOMPLETE outcomes and same-frozen-request PREPARED retry for transient pre-batch provider failures; P_id authority renewal; same-scope contract versions; three-axis scope reproof; frozen input-scope recovery; SIR P_ID/P_TASK/P_EXEC owner binding; PostgreSQL OpenDomain→RuleProtocol→readback/recovery; and separate A/B/C V6→root subprocess/readback path. U12 now passes a single authenticated PostgreSQL relation-bearing request through the actual OpenDomainRuntime/OpenDomainPipeline, P_id identity reduction, ecological coordinator, A/B/C V6 source replay, root subprocess/readback and final handoff gate. The root remains INCONCLUSIVE/UNKNOWN and is rejected before candidate selection/SIR/RuleProtocol. Candidate/evidence/formal providers are deterministic test adapters; production providers remain open. The optional authenticated protocol handoff API route is implemented with a mandatory readiness probe, but no API-serving deployment exists. Persisted partial batches remain BOUNDED_ONLY/SEARCH_INCOMPLETE and are not auto-overwritten. The relation root remains INCONCLUSIVE until environment-derivation semantics are formalized. The PostgreSQL Alpha harness is not a user-facing API deployment. General P(S) remains PARTIAL and bounded to the current EXISTS/EQ/NE grammar. Production GA is not started.

**Current branch:** `research/ngm-handoff-adversarial-2026-12-24`  
**Purpose:** Freeze the smallest end-to-end demonstration that proves the P(S) identity path is genuinely connected to the open-domain runtime, while preserving the LCSE theory's scope and proof boundaries.

## 1. Alpha scope and non-goals

The first Alpha is a reproducible, internally verifiable, bounded-domain structural-computation demonstration. It is not a claim that the middleware already solves arbitrary open-world ontology problems, that all thirteen ecological relations are formalized, or that Production GA has been reached.

The initial demonstration domain is the source material's microservice deployment structure:

- A valid deployment contains the required `auth`, `api`, and `db` services.
- Every service identity is unique.
- No unapproved service is present.
- Host capacity, service versions, dependencies, and isolation are evaluated separately as task/environment constraints.

The demonstration uses a finite, explicitly frozen witness universe. A local scope may be closed for this computation without claiming that the global world is closed.

## 2. P(S) identity contract

For the deployment example, the core identity predicates are:

1. `P1_required_coverage`: every required service is present.
2. `P2_no_unapproved_service`: no unapproved service is present.
3. `P3_unique_service_identity`: each service ID occurs exactly once.

The frozen witness set must include the valid target and three independent counterexamples:

| Witness | P1 | P2 | P3 | Expected |
|---|---:|---:|---:|---|
| valid deployment | TRUE | TRUE | TRUE | target identity |
| missing `api` | FALSE | TRUE | TRUE | excluded by P1 |
| unapproved `metrics` | TRUE | FALSE | TRUE | excluded by P2 |
| duplicate `auth` | TRUE | TRUE | FALSE | excluded by P3 |

The EAG-PS checker must independently establish:

- the target extension is exactly the valid deployment within the declared universe;
- the frozen candidate language was completely enumerated within its declared grammar and budget;
- all three predicates are necessary (removing any one admits its corresponding counterexample);
- the minimum cardinality is 3 within that frozen language and witness universe;
- semantic-extension uniqueness is distinguished from syntactic representation uniqueness;
- the certificate is bound to the target, scope, precision, evidence snapshot, rule snapshot, and candidate-language manifest.

This is not a global theorem about every possible deployment representation or every future predicate language.

## 3. P_id, P_task, P_exec and relation separation

The Alpha must keep these objects distinct:

- `P_id(S)`: the three deployment identity predicates above.
- `P_task(S, Goal, C)`: the task-specific target, e.g. the requested deployment change and required postconditions.
- `P_exec(S, O, C)`: current authorization, host capacity, execution environment, resource budget, provider availability, and execution preconditions.
- `R(S_n)`: explicit relationships among structures, with their own typed semantics and proof obligations.

Host capacity, allowed versions, dependency availability, and `api`/`db` isolation are not silently promoted into P_id. A deployment can retain its identity and still fail the current task or environment constraints.

## 4. Open-domain runtime path

The Alpha runtime must execute this order:

1. Resolve and verify the tenant, request, target, semantic scope, and immutable object/semantic/evidence snapshots.
2. Verify the signed `ProofTargetContract`, including `required_identity_target_refs`; the scope resolver must reject missing, unsigned, or mismatched identity-target requirements.
3. Build the evidence-backed P(S) projection from the frozen evidence snapshot.
4. Generate the explicitly bounded candidate language and evaluate it over the declared finite witness universe.
5. Run the independent EAG-PS checker; no producer-supplied Boolean may stand in for the checker result.
6. Issue and persist the signed P_id receipt and its certificate record in the identity-proof store.
7. Run OpenDomain candidate generation/admission only after the required P_id locks pass.
8. Return a typed result binding the target, proof reference, receipt reference, certificate reference/digest, identity-contract reference, scope digest, and checker version.
9. Persist the same binding in the durable run journal; recovery must reconstruct and re-verify the proof/receipt and reject any mismatch.
10. Preserve the original frozen evidence/rule snapshots and make scope expansion produce a new proof obligation rather than silently extending an old proof.

The current research branch contains the evidence-backed P_id service, scoped OpenDomain invocation, signed identity-target authority, typed P_id compositional proof leaves, independent replay, durable result/journal bindings and a PostgreSQL 16 end-to-end application test. The test exercises the valid deployment plus three independent identity counterexamples, proves the three-predicate minimum, persists the receipt/identity record/proof certificate/run journal under tenant RLS and recovers idempotently. Object, semantic and evidence axes are independently expanded and re-proved; each expansion changes only its intended projection digest and obtains a fresh scope-bound P_id identity binding. The durable run journal preserves the frozen input scope before replay admission. P_id renewal is resumable through IDENTITY_RENEWAL_PENDING and returns to PREPARED after exact contract availability/approval; IDENTITY_BLOCKED remains terminal. Candidate results preserve ADMISSIBLE, UNKNOWN, CONFLICT, OUT_OF_SCOPE, INVALID, RESOURCE_LIMIT and FALSE as distinct typed outcomes. Expired evidence remains INCONCLUSIVE, and signed revocation triggers revalidation rather than being coerced to FALSE. The SIR path now requires distinct P_ID, P_TASK and P_EXEC constraints with target/goal/operation bindings; RuleProtocol persists the three distinct scopes and the PostgreSQL test verifies signed semantic readback/recovery. A/B/C V6 source-task subprocess and PostgreSQL relation-root readback are also tested as a separate path; the root remains INCONCLUSIVE while environment-derivation semantics are not formalized. The deterministic operator-runnable demo and trace output pass CI. Alpha remains NOT_RELEASED as a service: the Compose artifact is an acceptance harness using test adapters, not a real external provider/API deployment. A single relation-bearing top-level OpenDomainProtocolApplicationService request joining the A/B/C root path remains an acceptance gate.

## 5. Required Alpha demonstrations

### 5.1 Positive identity and admission

- The valid deployment receives a P_id certificate and signed receipt.
- The OpenDomain run result returns `LOCKED_WITHIN_SCOPE` and a verifiable identity binding.
- Candidate generation occurs only after the identity lock.
- Repeating the same run recovers the same journaled identity binding without regenerating candidates or issuing a different receipt.

### 5.2 Identity counterexamples

- Missing required service is excluded by P1.
- Unapproved service is excluded by P2.
- Duplicate service identity is excluded by P3.
- Removing any one predicate demonstrably admits its corresponding counterexample and therefore fails exact extension equality.

### 5.3 Task/environment operations

- A legal `MoveService(auth, host-c)` is accepted only when P_id is preserved, task constraints pass, and environment constraints pass.
- `MoveService(db, host-b)` is rejected when it violates the `api`/`db` isolation rule, even if host capacity is not exceeded.
- A transformation that breaks identity returns `IDENTITY_BREAK` or creates a new explicitly linked instance; it must not be mislabeled as identity-preserving.
- A rejected candidate never mutates the formal state. A successful operation requires a versioned commit and independent postcondition/readback evidence.

### 5.4 Open-domain change and uncertainty

- Object-domain expansion creates a new immutable scope delta; old P_id proof remains valid only for its old scope.
- Semantic-domain expansion changes the candidate-language/version boundary and triggers a new P(S) obligation.
- Evidence addition, expiry, revocation, and contradiction are tested independently.
- `UNKNOWN`, `CONFLICT`, `OUT_OF_SCOPE`, `INVALID`, and `RESOURCE_LIMIT` are not coerced into TRUE/FALSE or successful admission.
- The result-presentation contract returns one deterministic typed presentation, which may itself be incomplete, conflicting, local, or resource-limited.

## 6. Proof composition and persistence gates

The P_id composition and PostgreSQL deployment integration gates are now implemented and pass on the active research branch:

- P_id is a typed leaf in the generic `ProofCertificateV2` DAG and is independently replayed by `PIdIdentityProofNodeVerifier`, including the compositional checker dispatch path.
- The P_id certificate and signed receipt are content-addressed and persisted in PostgreSQL stores with tenant binding and independent readback.
- The OpenDomain run journal binds P_id proof, receipt, contract, scope, frozen evidence/rule digests, compositional certificate and result digest; the completed run recovers idempotently.
- A PostgreSQL 16 E2E test exercises the three-predicate deployment example through the OpenDomain runtime, tenant RLS and recovery.
- EAG-PS certificate replay accepts canonical JSON persistence round-trips without weakening certificate digest, grammar, witness or scope checks.

Current known gaps before the bounded internal Alpha is released:

1. Evidence-, object-, and semantic-axis P_id re-proof now traverses the complete OpenDomain runtime. Object revision includes a new object plus signed evidence for every declared P_id predicate; semantic revision uses a new immutable semantic snapshot and fresh identity contract. The PostgreSQL 16 E2E advances the durable scope head with expected-version CAS and verifies fresh identity records, receipts, compositional certificates and idempotent recovery for both revisions. The old P_id proof remains bound to its original scope.
2. Actual contradiction and expiry now traverse the real P_id → OpenDomain path: signed SUPPORTS/REFUTES evidence yields INCONCLUSIVE/EVIDENCE_CONFLICT; expired records/receipts yield INCONCLUSIVE/INSUFFICIENT_EVIDENCE. Both become terminal IDENTITY_BLOCKED results with no candidate generation/provider call and stable replay. Signed non-target revocation/fresh re-proof and identity-decisive revocation/blocked outcomes remain covered.
3. Candidate-level UNKNOWN and RESOURCE_LIMIT now have scoped-runtime source-path and journal-recovery tests, complementing CONFLICT, FALSE, OUT_OF_SCOPE and INVALID. Serialized presentation status is recomputed and tampering is rejected.
4. Add adversarial tamper/replay/key/contract/tenant mismatch cases across the P_id receipt, EAG-PS certificate, typed DAG node, frozen snapshots and result payload; exercise actual solver and candidate budget boundaries.
5. The candidate-only operation demonstration binds typed output postcondition witnesses and a content-addressed pending external readback contract. The primary kernel and independent checker verify output digest, field values and evidence binding. SIR, SIR V2 and RuleProtocol now cross-bind these typed refs/digests when opted in; SIR/0.2 side-effect nodes declaring result contracts must still be made universally mandatory, and the DSL/compiler must generate the witnesses rather than relying on caller construction. External readback is explicitly PENDING; no provider is invoked. Do not claim external execution until a signed live readback receipt, provider, authorization and trust gates pass.
6. The thirteen ecological relation kinds remain `DECLARED_NOT_FORMALIZED`; they must not be promoted to `SATISFIED`.
7. Production KMS/HSM/PKI custody, rotation/revocation operations, hardened checker sandbox/egress, external provider adapters and independent readback, durable outbox/cross-store recovery, WORM audit, SLO/observability, security review, load/chaos/failover, and disaster-recovery acceptance remain outstanding.

## 7. Release gate and claim discipline

Alpha acceptance requires:

- all supported Python CI versions green;
- PostgreSQL 16 tenant/RLS/store integration green;
- deterministic demo inputs and expected outputs committed;
- positive, negative, unknown, conflict, scope-expansion, resource-limit, recovery, and tamper tests;
- independent certificate verification and a reproducible trace bundle;
- a documented operator workflow and known-limitations register;
- no unformalized relation promoted to `SATISFIED`;
- no claim of open-world global completeness, universal P(S), or Production GA.

The first Alpha is a validated engineering slice of the LCSE structural-computation model. It must show precisely what has been computed, under which finite language, scope, evidence, rules, and resource budget, and what remains unknown or outside the boundary.


## 8. Deterministic demo artifact

The bounded local demo is implemented at `examples/nextgen/deployment_identity_open_domain_demo.py`; operator instructions and scope limitations are in `examples/nextgen/README.md`.

Run:

```bash
PYTHONPATH=src python -m examples.nextgen.deployment_identity_open_domain_demo
```

The demo uses fixed demo-only signing keys and a frozen evaluation time. Its test runs the full P_id → typed proof composition → OpenDomain admission path and idempotent recovery. Local stores are ephemeral SQLite/in-memory only; PostgreSQL tenant-RLS persistence and recovery are separately verified by the dedicated PostgreSQL 16 E2E test.

Latest green branch/test CI: `5325a8923147bf0b2b41e58a09cf4e315c7be1c819703bc9e833665326e7fdda`, run `51405592342`; Python 3.11/3.12/3.13 each 745 passed / 3 skipped; PostgreSQL 16 69 passed.


## 9. P_task/P_exec operation-admission demonstration

The local demo now passes the verified P_id receipt and typed compositional certificate into the structural operation runtime. The evidence adapter independently replays the P_id node before the operation's identity constraint is accepted.

The signed operation registry resolves a MoveService operation definition. The demo verifies:
- identity-preserving operation proposal accepted as a candidate;
- P_task failure rejected independently;
- P_exec environment failure rejected independently;
- identity-breaking output rejected under the PRESERVE policy;
- accepted proposal remains `executable=false` and `authorization=NOT_GRANTED`.

This demonstrates structural admission only. It does not execute the operation or call an external provider.

Latest green CI at the current checkpoint: `db19f0013821769e86dadac6fd2e2124c07ee284691613c7bc7c7743f5211282`, run `51399504096`; Python 3.11/3.12/3.13 each 734 passed / 3 skipped; PostgreSQL 16 69 passed.


## 10. P_id scope revalidation and typed blocked outcomes

The evidence-axis revalidation lifecycle now has an end-to-end bounded test: late evidence invalidates the prior P_id scope, OpenDomain persists a revalidation obligation and marks candidates unresolved, replay recovers the same obligation, and a new request with a new immutable scope-versioned identity contract obtains a fresh P_id proof before admission. PostgreSQL migration 045 supports append-only identity-contract scope versions.

When P_id cannot lock, OpenDomain now returns typed `INCONCLUSIVE`, `REJECTED`, `BOUNDED_ONLY`, or `NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE` outcomes, with issue and PS/checker status fields. No candidate is generated. A durable run transitions to terminal `IDENTITY_BLOCKED`, preserving the evidence snapshot and result digest for idempotent recovery. Migration 046 and PostgreSQL ledger tests cover this terminal state.

These are research-kernel gates, not a released Alpha. Evidence-, object-, and semantic-axis re-proof now traverses the full runtime; scoped expiry, signed revocation and contradictory evidence are blocked fail-closed; candidate UNKNOWN and RESOURCE_LIMIT are source-path tested. Remaining work is adversarial tamper/replay across identity receipts, EAG-PS certificates, proof-DAG bindings, frozen snapshots, typed postcondition witnesses, readback contract and tenant boundaries; SIR/RuleProtocol integration of the new typed result/readback path; signed live readback receipts; and production trust/provider acceptance.


Candidate-level result presentation is now explicit and journal-stable: each result carries a reason and a derived `presentation_status` for ADMISSIBLE, UNKNOWN, CONFLICT, OUT_OF_SCOPE, INVALID, RESOURCE_LIMIT or FALSE. The parser recomputes and checks the stored presentation status during replay. Current unit tests cover the mapping and round-trip; source-path and adversarial tamper tests remain required before Alpha sign-off.


P_id/OpenDomain typed non-lock outcome coverage includes evidence conflict, solver budget exhaustion, rejected contract, bounded-only and not-representable statuses. All are journaled as IDENTITY_BLOCKED and short-circuit candidate generation. Candidate source-path assertions cover conflict, false/refuted, out-of-scope, formal invalidity, UNKNOWN and RESOURCE_LIMIT. Object/semantic fresh-contract re-proof and PostgreSQL scope-CAS E2E are now green. Remaining Alpha work is cross-artifact tamper/replay, solver and execution resource ceilings, operation postcondition/independent readback contracts, SIR/RuleProtocol semantic closure, and operator/security acceptance.


## 11. 2026-12-24 proof-closure and OpenDomain runtime acceptance delta

### Passed research-kernel gates

- Real V4 relation artifact + two P_id participant receipts/contracts + signed revocation snapshot + A→B→C local proof-source closure are assembled by the actual V6 bundle builder with no validation monkeypatch.
- Full V6 validation, canonical payload roundtrip and exact digest preservation pass.
- The canonical V6 bundle runs through the actual isolated subprocess worker with a separately pinned trust profile. The worker verifies P_id, revocation, local source contracts/receipts, root target contract, rule publication receipts and bounded source closure. It returns INCONCLUSIVE while ecological proof-reference semantics remain unapproved; this is the required fail-closed result, not a failed integration.
- Subprocess negatives cover forged P_id receipt, forged C-leaf revalidation receipt, altered root target-contract signature and an incorrect RuleProtocol publication authority key.
- PostgreSQL OpenDomain runtime now durably journals SCOPE_COMMITTED → REVALIDATION_ENQUEUED → COMPLETED, registers the exact proof-revalidation plan idempotently, and replays registration after interruption.
- Completed PASS/FAIL/INCONCLUSIVE proof-revalidation outcomes are projected by exact scope into subsequent OpenDomain proof processing. PASS replaces the active proof with its new scoped proof; FAIL removes the historical proof from active proof computation; INCONCLUSIVE remains unresolved.

### Still blocking Alpha release

1. P_id identity re-reduction must be an automatic durable workflow: re-run the reducer against the new immutable identity scope, obtain a fresh identity contract/receipt/revocation binding, and project it into the active identity proof set. Current P_id branch persists local proof revalidation plans but does not itself issue the fresh P_id receipt.
2. Ecological proof-reference and obligation semantics must be frozen per relation kind, with falsifiers, scope/rank/time/precision rules, evidence policy and four-valued UNKNOWN/CONFLICT handling. Until then the V6 worker must remain INCONCLUSIVE; no ecological relation is SATISFIED.
3. SIR/RuleProtocol must bind the admitted structure and proof obligations to operation semantics, pre/postconditions, authorization and resource budgets.
4. Provider execution must use independent authorization, idempotent dispatch/outbox, fencing tokens, durable execution journal, authoritative readback and postcondition verification. A completed plan or provider acknowledgement is not VERIFIED_COMMITTED.
5. The subprocess checker needs an actual OS sandbox boundary: non-root UID/GID, read-only filesystem, no ambient credentials, default-deny network, syscall confinement, cgroups and measured CPU/memory/time budgets.
6. Deterministic Alpha packaging, migration/install/upgrade/rollback procedure, reference deployment, operational runbook, security review and adversarial/load acceptance remain outstanding.

Current CI at research checkpoint 11f34c5561ee4eee841f0560417b86bb428169c72f55c2501abe86edddb251ff, run 51482888632: Python 3.11/3.12/3.13 each 777 passed / 3 skipped; PostgreSQL 16 69 passed. This is a green Engineering Candidate, not an Alpha release or Production GA.


## 12. OpenDomain → SIR/RuleProtocol handoff delta (2026-12-24)

The bridge `OpenDomainProtocolHandoffService` now has a green integration test (CI run `51586494882`): an admissible OpenDomain candidate and `LOCKED_WITHIN_SCOPE` P_id result are bound to the exact candidate digest/source map, signed P_id receipt, revocation snapshot and evidence snapshot; the service compiles SIR/0.2 to the signed backend registry and RuleProtocol 2.2, then delegates the exact SIR/protocol pair to the configured runtime.

This closes the test-level handoff contract only. The test uses synthetic in-memory stores and a recording runtime stub. It does not yet exercise the PostgreSQL protocol runtime, durable coordinator recovery, a real authorization provider, a real external provider, or authoritative provider readback. The separate deterministic Alpha demo continues to use a simulated test adapter and performs no external side effects.

Before Alpha release, the integrated deployment must add:
- bridge negative cases for tenant, receipt freshness/revocation, candidate digest, scope digest, backend signature and protocol trust drift; all must refuse before runtime invocation;
- PostgreSQL runtime composition with authenticated tenant binding, canonical request/SIR persistence, crash recovery and audit-chain verification;
- authority-approved P_id target-contract renewal for changed identity scopes. The old contract must not be reused, and the reducer must not self-issue a contract or infer new target-extension/candidate-language terms;
- typed P_task/P_exec enforcement, authorization, provider-side atomic idempotency/fencing, independent readback and postcondition evidence;
- OS sandbox, package/install/upgrade/rollback/runbook, security and adversarial/load acceptance.

Current verified CI at code/test HEAD `0d4b571970c966dab471158964d83b4b1a1a14264e34b52eec6573d607ead616`: Python 3.11/3.12/3.13 each 782 passed / 3 skipped; PostgreSQL 16 69 passed. The research branch is still pre-Alpha; no Production GA claim is permitted.


## 13. Bridge trust refusal coverage delta (2026-12-24)

The OpenDomain→SIR/RuleProtocol bridge test now has positive and negative trust-boundary coverage. In addition to the positive P_id receipt/revocation/evidence and signed backend compilation path, it rejects:
- a candidate payload whose digest no longer matches the SIR source map;
- a P_id binding with a different scope digest;
- an identity record whose tenant differs from its signed receipt;
- a validly signed P_id receipt listed in a valid signed revocation snapshot.

Each negative case asserts that the protocol runtime is not invoked. The revoked-receipt case reaches the RuleProtocol trust verifier and is rejected with `RULE_PROTOCOL_P_ID_TRUST_RECEIPT_INVALID`.

CI run `51587725222` is green: Python 3.11/3.12/3.13 each 782 passed / 3 skipped; PostgreSQL 16 69 passed; compileall and JSON Schema checks passed.

Still required before Alpha: backend authority signature/trust negative; PostgreSQL protocol runtime composition with authenticated tenant context; durable request/SIR persistence, crash recovery and lifecycle audit through the bridge; actual authorization and provider-side fencing/idempotency; independent readback/postcondition evidence; OS sandbox; package/install/upgrade/rollback/runbook/security/adversarial/load acceptance. The current bridge test uses test stores and a recording runtime; it is not an Alpha deployment or real provider execution.


## 14. Backend authority refusal and PostgreSQL bridge gate (2026-12-24)

The bridge now has a green backend-authority negative test: an otherwise signed backend profile/receipt is rejected when the registry is configured with a different authority key. The bridge fails before protocol runtime invocation. Together with the prior negatives, the handoff test rejects candidate source-map digest drift, P_id scope drift, identity-record tenant mismatch, revoked P_id receipt and backend authority trust drift.

Verified CI at checkpoint `402039fdc5cd6f15c6aca47b669cb8246f72c1facb9c8f02237576b11307a50d`, run `51588457560`: Python 3.11/3.12/3.13 each 782 passed / 3 skipped; PostgreSQL 16 69 passed; compileall and JSON Schema checks passed.

The next Alpha gate is direct PostgreSQL runtime composition behind `OpenDomainProtocolHandoffService`: authenticated tenant context, immutable request/SIR persistence, timeout/restart recovery, signed lifecycle receipts and audit-chain integrity. The current bridge test still uses test stores and a recording runtime; it is not a deployment. External authorization/provider/readback, OS sandbox and package/install/upgrade/rollback/security/load acceptance remain outstanding.


## 13. PostgreSQL handoff persistence and restart-recovery evidence (2026-12-24)

CI run `51600579858` is green at code/test HEAD `84e126e801d604936e7590f2d5ec276bcf9ad30a99a1d9eeb1c586449f137c47`: Python 3.11/3.12/3.13 each 782 passed / 4 skipped; PostgreSQL 16 70 passed.

The new PostgreSQL bridge E2E demonstrates exact request/SIR snapshot persistence, lifecycle audit-chain verification, readback hash equality, fresh-runtime resume from `VERIFIED_COMMITTED` without duplicate simulated execution, and cross-tenant isolation. The protocol runtime uses real PostgreSQL lifecycle and request/SIR stores.

This is not yet an Alpha acceptance pass. Test-only in-memory candidate/P_id stores and simulated authorization/execution/readback/compensation providers remain; the full authenticated PostgreSQL OpenDomain application boundary is not composed into the bridge. The request-snapshot table is created in the isolated test schema according to migration 032 rather than testing the complete production migration-runner deployment. No real external provider effect or authoritative provider readback is claimed.

Required next Alpha gates:
- compose the bridge behind `create_postgres_open_domain_application()` using one authenticated tenant context, claim authorization, quota, signed scope resolver and PostgreSQL candidate/P_id/identity-contract stores;
- migrate a clean PostgreSQL schema using the production migration runner and verify runtime-role least privilege, RLS, immutability and startup schema checks;
- require an explicit admissible candidate and trusted deterministic SIR builder; reject untrusted SIR and candidate ambiguity;
- authority-approved P_id target-contract renewal for each changed identity scope, with old-scope contract reuse rejected;
- real authorization/provider adapter, atomic provider fencing/idempotency, independent authoritative postcondition readback, UNKNOWN reconciliation and compensation;
- OS sandbox, install/upgrade/rollback, deployment runbook, secrets/KMS, adversarial/load/chaos/backup/restore acceptance.

Alpha remains NOT_RELEASED and Production GA remains NOT_STARTED.


## 14. Authenticated OpenDomain-to-protocol orchestration contract (2026-12-24)

Verified CI [51601705273](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51601705273) at code/test HEAD `390196b23b49b2b8eb69ec5cf0c0ce020391daa200940f26c590468eeea06bea`: Python 3.11/3.12/3.13 each 787 passed / 4 skipped; PostgreSQL 16 70 passed.

The new `OpenDomainProtocolApplicationService` establishes a test-covered orchestration contract: authenticated OpenDomain application execution precedes handoff; one server-derived tenant context is rebound through trusted SIR build/verification and bridge invocation; candidate selection is explicit and unique; only admissible, within-scope, four-valued TRUE candidates may proceed; and the run ID, claim and scope must match the authenticated idempotency key/request. The SIR is built by an injected trusted builder and must pass its independent binding verifier; caller/model-supplied SIR is not accepted.

This is unit-tested with fake application/bridge dependencies. It is not a full PostgreSQL authenticated application E2E. The separate PostgreSQL bridge E2E uses the actual protocol lifecycle/request stores but test candidate/P_id stores and simulated authorization/execution/readback providers.

Additional Alpha gate:
- combine this orchestration with `create_postgres_open_domain_application()`, PostgreSQL candidate/P_id identity/target-contract stores, the migration runner, least-privilege runtime credentials, and `create_postgres_protocol_runtime()` in one integration scenario;
- exercise changed-scope P_id contract renewal through an independent authority-signed contract and reject reuse of the old contract;
- then replace simulated auth/provider/readback adapters with real controlled integrations and prove provider-side idempotency/fencing and authoritative readback.

Alpha remains NOT_RELEASED; Production GA NOT_STARTED.


## 15. Authority-gated P_id target-contract renewal evidence (2026-12-24)

CI [51603628606](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51603628606) is green at code/test HEAD `af4bdefea768de061f4690e42e43668f6126d1d2ffd0454a6bc70afb7668807a`: Python 3.11/3.12/3.13 each 792 passed / 4 skipped; PostgreSQL 16 71 passed.

P_id target-contract renewal now has a typed request bound to the exact identity-local scope digest and source/scope evidence/rule snapshots. Missing contract returns `CONTRACT_RENEWAL_REQUIRED` and no identity receipt. A separate authority-side issuer requires an approval verifier over both the exact request and exact contract terms, then signs with Ed25519, persists to the PostgreSQL target-contract store, reads back the exact scope version and verifies store integrity.

The PostgreSQL OpenDomain E2E now proves object-domain and semantic-domain expansion each produce a durable blocked renewal request; the same request survives run-journal recovery; authority approval and a fresh contract for the new scope digest then allow a new run to issue a new P_id receipt/certificate. The prior contract remains immutable and cannot be reused.

The test approval verifier is deterministic and test-only. Before Alpha:
- replace it with a real independently authenticated authority approval service and durable approval/audit evidence;
- use KMS/HSM-backed signing keys, authority policy, key rotation/revocation and operator workflows;
- compose the actual authenticated PostgreSQL OpenDomain application, durable candidate/P_id stores, trusted SIR builder, orchestration service and PostgreSQL RuleProtocol runtime in one least-privilege migration-runner-backed E2E;
- integrate real external provider adapters with provider-side atomic fencing/idempotency and independent authoritative readback.

Alpha remains NOT_RELEASED; Production GA NOT_STARTED.


## 16. Real PostgreSQL application + orchestration composition (2026-12-24)

CI [51605854800](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51605854800) is green at code/test HEAD `62e82648134b25a46dc306a7515a352274b627f3774051d3e4b24cb944a1f476`: Python 3.11/3.12/3.13 each 792 passed / 4 skipped; PostgreSQL 16 71 passed.

The actual PostgreSQL OpenDomain application bundle now runs through the authenticated orchestration wrapper in an integration test. It uses real PostgreSQL claim grant, rate limiter, evidence/candidate/run/P_id stores and preserves the authenticated tenant context through the handoff. The application factory now accepts an injectable revocation verifier.

Still not a full unified production-like Alpha path: the test uses a test scope resolver and recording bridge/SIR builder. Before Alpha, replace these with the signed `PostgresOpenDomainScopeResolver`, proof-target contract store, trusted deterministic SIR builder, actual `OpenDomainProtocolHandoffService`, and PostgreSQL RuleProtocol runtime. The separate bridge-to-PostgreSQL runtime test remains green, but the full components are not yet combined in one scenario.

Alpha remains NOT_RELEASED; Production GA NOT_STARTED.


## 17. Signed PostgreSQL scope resolution and tenant-bound SIR evidence snapshot (2026-12-24)

CI [51607248608](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51607248608) is green at code/test HEAD `2dbd8b0ae711ffa2141943a072447521089ce25074db7d3d875e7fed6179b3c1`: Python 3.11/3.12/3.13 each 793 passed / 4 skipped; PostgreSQL 16 71 passed.

The PostgreSQL application composition test now uses the actual signed `PostgresOpenDomainScopeResolver` and persisted proof-target contract; tenant, committed scope digest, semantic version, assumptions, identity target set and CLOSED_PROVEN scope mode are checked. Tenant-scoped EvidenceGraph digest now includes tenant identity and matches the authoritative EvidenceStoreSnapshot digest.

The bridge/SIR builder in the application composition remains a test double. Alpha still requires a trusted dynamic SIR builder and actual `OpenDomainProtocolHandoffService`, then a single-stack composition with `create_postgres_protocol_runtime()`, authorization, provider fencing/idempotency, authoritative readback and recovery.

Alpha remains NOT_RELEASED; Production GA NOT_STARTED.


## 18. Unified migration-backed OpenDomain/SIR/RuleProtocol composition — implementation pending fresh CI (2026-12-24)

The migration-backed integration test has been advanced to compose in one isolated schema:

- actual PostgreSQL OpenDomain application and claim authorization/rate-limit boundaries;
- signed PostgreSQL scope resolver and durable proof-target contract;
- PostgreSQL candidate, P_id identity receipt and target-contract stores;
- actual `OpenDomainSIRBuilder` with tenant/evidence/scope/P_id/candidate binding and independent rebuild/validation;
- actual `OpenDomainProtocolHandoffService` and signed backend registry;
- actual PostgreSQL RuleProtocol request/SIR snapshot and lifecycle runtime, using the non-owner least-privilege role;
- Ed25519 authorization/execution/readback/compensation receipt verifiers, deterministic provider fixtures, fresh observation evidence in PostgreSQL and independent readback evidence verification;
- lifecycle/audit/digest integrity, fresh-runtime recovery without duplicate dispatch, and cross-tenant request/SIR read denial.

**Validation status:** the parent run [51611625356](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51611625356) passed all Python jobs but its PostgreSQL job failed on a stale test constructor argument. The stale argument was removed and the PostgreSQL test now exercises the actual durable protocol runtime. HEAD `285125eca608fdeaa90dcdd8b3aaa0549db9620493df4d0d998bf8aeeaeef506` has not yet been freshly run by CI. Treat this as implemented test coverage awaiting validation, not as a green Alpha gate.

Still required before Alpha:
1. fresh PostgreSQL CI green at the new HEAD and any necessary precise fixes;
2. same-stack authority-approved P_id renewal → exact new scope → fresh SIR/protocol handoff, preserving old proof history;
3. formalized ecological relation semantics and independent proof obligations; `DECLARED_NOT_FORMALIZED` / `INCONCLUSIVE` cannot be treated as satisfied;
4. real controlled provider integration with provider-side atomic fencing/idempotency, UNKNOWN reconciliation, compensation and independent authoritative readback;
5. checker OS sandbox, KMS/HSM authority lifecycle, deployment packaging, install/upgrade/rollback, operational runbooks, threat model and adversarial/load acceptance.

Alpha remains NOT_RELEASED; Production GA NOT_STARTED.


## 19. Full PostgreSQL OpenDomain-to-RuleProtocol composition — verified (2026-12-24)

<badge>Not an Alpha release</badge>

CI [51619308493](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51619308493) at code/test HEAD `cff36b0303b7a644183fc29461803c4ad46ce5e9586441b3f5f95b497dcd7817` is fully green: Python 3.11/3.12/3.13 each 793 passed / 4 skipped; PostgreSQL 16 71 passed; source compilation and JSON syntax checks passed.

The migration-backed PostgreSQL integration test now composes the real authenticated OpenDomain application, signed scope resolver, durable candidate/P_id stores, trusted SIR builder, actual handoff bridge and actual PostgreSQL protocol runtime in one least-privilege schema. It verifies canonical request/SIR persistence, VERIFIED_COMMITTED, digest/audit integrity, fresh-runtime resume without duplicate dispatch and cross-tenant denial. Readback evidence is written to PostgreSQL and independently checked. Ed25519 protocol receipts are verified; provider implementations remain deterministic test adapters.

The following separations are Alpha-critical and now enforced:
- P_id identity-local scope digest vs full OpenDomain scope digest;
- P_id scope evidence-domain digest vs SIR evidence-store snapshot digest;
- P_id domain semantic version vs SIR DSL semantic version.

Still required before Alpha:
1. same-stack authority-approved P_id renewal → exact new scope → fresh SIR/protocol handoff, with old proof history immutable;
2. formalized ecological relation semantics and independently checked relation proof obligations;
3. controlled real provider integration proving atomic fencing/idempotency, UNKNOWN reconciliation, compensation and independent authoritative readback;
4. checker OS sandbox, production KMS/HSM authority lifecycle, package/install/upgrade/rollback, operational runbooks, threat model and adversarial/load acceptance.

Ecological relation semantics remain DECLARED_NOT_FORMALIZED; INCONCLUSIVE is not SATISFIED. Alpha NOT_RELEASED; Production GA NOT_STARTED.


## 20. Authority-renewed P_id scope and repeated protocol handoff — verified (2026-12-24)

CI [51621364639](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51621364639) at code/test HEAD `b3489b7963e6ab496da3cc50ab2dd1c774b49ea70e601392429ff5af27c3d0f9` is green: Python 3.11/3.12/3.13 each 793 passed / 4 skipped; PostgreSQL 16 71 passed; source compilation and JSON syntax checks passed.

The migration-backed E2E now proves a second authenticated OpenDomain → P_id → trusted SIR/0.2 → PostgreSQL RuleProtocol → signed readback → VERIFIED_COMMITTED lifecycle after object/semantic scope expansion and independent authority-approved P_id contract renewal. The second protocol runs after the first protocol's readback evidence has changed the full tenant evidence-store snapshot. The SIR builder binds the full source snapshot separately from the scope-local EvidenceGraph projection and refuses missing or invalid scope evidence. A fresh runtime resumes the second protocol without duplicate dispatch; cross-tenant load remains denied.

This closes the previously separate renewal and protocol-runtime paths in one deterministic reference integration. It does not prove a live enterprise approval authority, KMS/HSM, or real external provider. Ecological relation semantics remain DECLARED_NOT_FORMALIZED and INCONCLUSIVE is not SATISFIED.

Still required before Alpha:
1. formal ecological relation semantics and independently checked proof obligations;
2. controlled real provider with atomic fencing/idempotency, UNKNOWN reconciliation, compensation and authoritative readback;
3. KMS/HSM-backed P_id authority identity, policy, rotation and revocation;
4. checker OS sandbox, package/install/upgrade/rollback, runbooks, threat model and adversarial/load acceptance.

Alpha NOT_RELEASED; Production GA NOT_STARTED.


## 21. Independent P_id certificate replay in the isolated V6 worker (2026-12-24)

CI [51625368212](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51625368212) is fully green at code/test HEAD `78ec9300c95a8c1164420fb3302dc75c3ca41c43714924fe9b43a567b742198f`: Python 3.11/3.12/3.13 each 793 passed / 4 skipped; PostgreSQL 16 71 passed.

The isolated worker now independently replays the signed P_id certificate payload against the frozen OpenDomain scope and full evidence-store snapshot. It reconstructs the evidence-backed projection with the pinned contract/receipt/evidence/revocation trust roots, regenerates the finite candidate language and manifest, recomputes the truth table and runs the independent EAG-PS certificate checker. A negative test re-signs an invalid certificate payload with a matching digest and confirms refusal.

This closes the worker's P_id signature-versus-proof gap. It does not close ecological relation semantics: the full V6 subprocess relation composition still returns INCONCLUSIVE, and the relation semantic profile is not formalized. Alpha NOT_RELEASED; Production GA NOT_STARTED.


## 22. Full V6 source closure passes independently; environment derivation remains unformalized (2026-12-24)

CI [51626435498](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51626435498) is fully green at code/test HEAD `2d83a1dccd27a4c44f6fbc4155f3bbb95aa98d93c9a98d85ebd041e8a2efadb0`: Python 3.11/3.12/3.13 each 793 passed / 4 skipped; PostgreSQL 16 71 passed.

The full V6 subprocess fixture now has an exact trusted proof-reference profile. Its preflight assertion confirms that the isolated trust profile verifies both participant P_id certificates and the A→B→C local proof source closure. The subprocess outcome remains INCONCLUSIVE because ENVIRONMENT_DERIVATION semantics are not yet formalized. The worker enforces this boundary and will not promote a valid cryptographic closure to PASS for an unformalized relation.

Existing bounded semantic verifiers cover BOUNDARY_EXCLUSION and BINARY_OPPOSITION within a closed finite object universe. ENVIRONMENT_DERIVATION, ENVIRONMENT_EVOLUTION, NECESSARY_CAUSAL_POSITION_GENERATION and SYMBIOSIS remain unavailable for SATISFIED admission.

Alpha remains NOT_RELEASED. Production GA remains NOT_STARTED.


## 23. Bounded ecological semantics now gate worker and admission (2026-12-24)

CI [51628467189](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51628467189) is fully green at HEAD `7e4b7bbf741cb6b338eb0c945f8ef30c4068c5c3e6ca2be2bf9bbafdc483f7fb`: Python 3.11/3.12/3.13 each 798 passed / 4 skipped; PostgreSQL 16 71 passed.

The bounded semantic verifier is now integrated into the isolated V6 worker and admission gate. Both require PROVEN; a semantic refutation fails closed and missing evidence remains INCONCLUSIVE. Admission stores the semantic proof digest. Test coverage now includes disjoint/overlapping P_id extensions, exhaustive binary partition, missing identity evidence and worker fail-on-refutation.

Only BOUNDARY_EXCLUSION and BINARY_OPPOSITION are currently FORMALIZED, and only within a frozen closed finite universe. ENVIRONMENT_DERIVATION, ENVIRONMENT_EVOLUTION, NECESSARY_CAUSAL_POSITION_GENERATION and SYMBIOSIS remain unformalized. Alpha remains NOT_RELEASED; Production GA remains NOT_STARTED.

## 24. Nested baseline P_id attestation replay — worker-level verification (2026-12-24)

CI [51637116016](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51637116016) is fully green at code/test HEAD `b00f18da80b60f0acc91f9a7f74abb424678b9aafb298200f635e66d92c7f8f7`: Python 3.11/3.12/3.13 each 800 passed / 4 skipped; PostgreSQL 16 71 passed.

A new worker-level test now verifies a nested baseline P_id attestation against a frozen baseline evidence snapshot, signed target identity contract, signed Ed25519 revocation snapshot and typed P_ID_IDENTITY leaf consumed by its parent source proof certificate. The worker checks the real certificate DAG edge and independently replays the identity proof. Tampered baseline evidence is rejected. The worker also binds the baseline evidence snapshot into the transitive source-attestation digest.

This is not yet the full combined V6 subprocess regression: the existing A→B→C V6 subprocess closure and this nested-baseline P_id replay are currently verified in separate tests. The combined end-to-end composition remains the next proof-closure task.

The bounded ecological semantic status is unchanged: only BOUNDARY_EXCLUSION and BINARY_OPPOSITION are FORMALIZED. ENVIRONMENT_DERIVATION, ENVIRONMENT_EVOLUTION, NECESSARY_CAUSAL_POSITION_GENERATION and SYMBIOSIS remain unformalized and cannot be admitted as SATISFIED. Alpha remains NOT_RELEASED; Production GA remains NOT_STARTED.

## 25. Full V6 subprocess closure composes nested baseline P_id and A→B→C (2026-12-24)

At `180126141d073317be507d1580d2b595411e37b3137de851932c0afdf6c1ad56`, CI [51639634618](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51639634618) is fully green: Python 3.11/3.12/3.13 each 800 passed / 4 skipped; PostgreSQL 16 71 passed.

The full V6 replay bundle now composes, in one isolated subprocess execution, direct participant P_id attestations, a nested baseline P_id receipt and frozen evidence snapshot, a typed P_ID_IDENTITY leaf consumed through a typed proof-reference node in source A's certificate, and the complete A→B→C local proof/revalidation chain. The worker independently verifies the complete source closure and echoes the exact bundle digest. It correctly returns INCONCLUSIVE for ENVIRONMENT_DERIVATION because that relation's semantics are not yet formalized. Baseline/direct P_id signature tampering, C receipt tampering, target-contract tampering, wrong rule-authority trust root and missing source leaves are rejected.

This does **not** yet establish P(S) preservation across a genuinely changed environment-parameter boundary. The environment parameter anchor, source-A P(S) equivalence, non-alienation, target identity independence/noninheritance, transition necessity, and relation R(Sn) proof obligations still require deterministic semantic verification in both the V6 worker and admission gate. ENVIRONMENT_DERIVATION remains unavailable for SATISFIED admission. Alpha remains NOT_RELEASED until the bounded release acceptance suite is met.
