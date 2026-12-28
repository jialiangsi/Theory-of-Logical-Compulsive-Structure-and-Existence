# Durable OpenDomain Run Ledger

Status: PostgreSQL reference implementation integrated with OpenDomainPipeline; phase journaling and crash-recovery reconciliation are CI-tested. This is a productionization milestone, not Production GA.

## Why this exists

Open-domain processing spans independently committed stores: evidence append, candidate registration/admission, local-scope expansion and proof-revalidation planning. Individual evidence and candidate writes are idempotent, but the entire run is not yet one resumable unit. A process crash between stores must not be treated as if all phases committed together.

## Storage contract

- Port: `OpenDomainRunStorePort` in `src/lcse_nextgen/store_ports.py`.
- Reference implementation: `PostgresOpenDomainRunStore`.
- Migrations: `023_open_domain_run_ledger.sql`, `024_open_domain_run_runtime_grants.sql`.
- Tenant identity comes only from the authenticated server-side `tenant_context`; run/request payloads cannot choose a tenant.
- `request_digest` and run identity are immutable. Reusing a run ID with another scope or request digest fails with an idempotency conflict.
- Phase payload is append-only at top-level keys. Existing keys cannot be overwritten; each state transition increments a CAS version and updates a payload digest.
- Every phase transition and preparation event is included in a tenant-scoped monotonic hash chain.
- SQL enforces RLS, forced RLS, legal state transitions, version increments, immutable run identity and payload-key immutability. Runtime grants do not permit deleting runs or updating/deleting events.
- `verify_integrity()` verifies the event chain, per-run version sequence, latest state/payload digest and runs under a repeatable-read snapshot.
- `PostgresOpenDomainRunStore` runs this integrity audit at construction by default (`verify_on_startup=True`); large installations may disable the startup scan only when an equivalent scheduled audit is operational.

## State machine

```text
PREPARED
  -> GENERATED
  -> EVIDENCE_PREPARED
  -> EVIDENCE_APPENDED
  -> ADMISSION_COMPLETE
       -> COMPLETED                 (non-scoped run)
       -> SCOPE_PLANNED
            -> SCOPE_COMMITTED
                 -> COMPLETED       (scoped run)
```

Each transition is monotonic. Transient failure leaves the last committed state unchanged; a retry may continue from that checkpoint. Repeating `begin` with the same run ID, scope and request digest returns the existing record. Repeating an already-applied `advance` with the same state and payload delta is idempotent. Conflicting payload, stale CAS version or illegal transition fails closed.

## API sketch

```python
record = run_store.begin(
    run_id=request_id,
    scope_id=scope_id,
    request_digest=canonical_request_digest,
)
record = run_store.advance(
    record.run_id,
    expected_version=record.version,
    new_state="GENERATED",
    payload_delta={"generated_candidates": candidate_payloads},
)
```

Payloads must be canonical JSON objects and are capped at 16 MiB per phase delta. Do not put credentials, bearer tokens or raw secrets in the ledger. Candidate/run artifacts may still be sensitive and require database encryption at rest, access auditing and retention policy.

## Verified evidence

- NGM reference workflow: 458 passed.
- Python 3.11/3.12/3.13: 420 passed, 3 skipped each.
- PostgreSQL 16.16: 33 passed, including tenant isolation, concurrent begin idempotency, monotonic transitions, immutable payload trigger, append-only event permissions and PostgreSQL-backed scoped crash recovery.
- Compileall and JSON schema checks passed.

## Pipeline integration and recovery behavior

When a run store is injected, `OpenDomainPipeline.run()` and `run_scoped()` now journal:
1. Generated candidates before evidence collection.
2. Exact evidence records and signed receipts in `EVIDENCE_PREPARED` before the first append, so a crash halfway through append replays the same bundle rather than asking the provider for a new signature.
3. Append results and the evidence snapshot digest in `EVIDENCE_APPENDED`.
4. Candidate admission results in `ADMISSION_COMPLETE`.
5. For scoped runs, the complete result scope, expected local-scope version, scope delta digest and deterministic plan timestamp in `SCOPE_PLANNED`, before attempting the scope CAS.
6. Scope commit and proof-plan completion in `SCOPE_COMMITTED` and `COMPLETED`.

Recovery checks result/payload digests and the evidence snapshot. Scoped replay rejects unrelated evidence drift. If a crash occurs after the local-scope database commit but before the journal advances, recovery reads the current scope head: it either performs the CAS if the old head is still current or recognizes the already-committed result head and finalizes the journal without incrementing the scope version again. Proof plans are rebuilt using the persisted original plan timestamp and checked against the stored plan digest.

Crash tests cover (a) evidence append committed before simulated process death, then exact signed-bundle replay without rerunning the generator/provider; (b) local-scope commit completed before simulated process death, then recovery without a duplicate scope version; and (c) a PostgreSQL-backed scoped pipeline with PostgreSQL run, evidence, candidate and local-scope stores.

**Configuration requirement:** durable behavior is opt-in at composition time. Production deployments must inject `PostgresOpenDomainRunStore` with a server-derived tenant context. If `run_store=None`, the pipeline retains its non-journaled compatibility mode and does not provide crash-resume guarantees.

## Remaining productionization work

The reference-kernel saga is now integrated and tested, but Production GA still requires operational rollout controls: mandatory run-store injection in the service composition root, production identity/authz and tenant-context integration, KMS/HSM-backed signing and key rotation, external provider trust configuration, retention/archival, multi-host contention/load/chaos tests, backup/restore and disaster recovery, deployment hardening, observability/SLOs and security review. The current CI evidence does not substitute for those environment-specific gates.


## PostgreSQL runtime composition root

`create_postgres_open_domain_runtime()` in `src/lcse_nextgen/postgres_open_domain_runtime.py` now constructs the PostgreSQL evidence, candidate, local-scope, run and proof-certificate stores from one connection configuration and one server-derived tenant-context callback. It returns a `PostgresOpenDomainRuntime` bundle and creates the pipeline with `require_durable_journal=True`. The pipeline checks this requirement again at invocation time, so accidentally clearing the run-store dependency fails closed.

The factory does not run migrations. Deployments must apply migrations with the separate migration identity, then provide a least-privilege runtime connection, evidence/formal verifiers and an authenticated tenant-context callback. Run-store integrity audit is enabled at startup by default; deployments that defer it must provide an equivalent scheduled per-tenant audit.


## Proof-certificate artifact integration

The runtime bundle now also exposes `PostgresProofCertificateStore`. The certificate model is content-addressed by canonical digest and binds:
- proof_ref and frozen scope_digest;
- immutable RuleProtocol digest;
- each derivation node's rule_ref, rule_version and rule-body digest;
- dependency, evidence and assumption reference sets;
- topologically ordered, root-reachable proof DAG and canonical output digests.

`ProofRevalidationCheckerExecutor` can be configured with `certificate_store` and `require_certificate_artifact=True`. It fetches by the existing LocalProofRecord.certificate_digest, verifies proof/scope/dependency/evidence/assumption binding, and requires a certificate-aware checker. `SubprocessIndependentProofChecker.check_with_certificate()` passes the complete verified certificate payload to the child.

PostgreSQL migration 025/026 provides immutable tenant-scoped certificate rows, RLS, a per-tenant append-only event chain, payload-size constraints and least-privilege runtime grants. A real PostgreSQL integration test covers concurrent idempotent put, tenant isolation, readback and runtime UPDATE/DELETE denial.


## Finite-rule checker integration

The reference `FiniteRuleCertificateChecker` consumes the certificate store artifact, exact rule lookup and tenant/claim/scope evidence slice. It only supports one-node, dependency-free ProofKind.INSTANCE proofs and requires every cited evidence payload to attest the exact `lcse_fact`. This is an explicit finite subset; unsupported proof forms remain INCONCLUSIVE.


## 2026-12-27 execution event — R01.1-CF-01A

- Code checkpoint: `5de239d035db4be04525c723a52790e4fa671116ea0aee11218927bc6c01ea70`.
- CI: run `52043361419`, all five jobs passed.
- Repository `pushed_at`: `2026-12-27T02:18:00Z`.
- Work completed: evidence-backed counterfactual projection in existing private fixture; signed revocation + false-state claim; counterfactual scope/evidence/projection digests bound into denial certificate; schema/3 local-proof receipt path test without embedded evidence snapshot.
- Status: component implementation only; no real V6 typed counterfactual denial replay, no R01 acceptance. Next: existing P_id verifier + typed proof node + V6 dispatch; then existing real V6/PostgreSQL fixture.


## 2026-12-28 JST — R01.3.2c isolated V6 element-denial source-task acceptance

- Repository API at tested code HEAD: `pushed_at=2026-12-27T19:44:52Z`.
- Active branch: `research/r01-proof-certificate-v2-recovery-2026-12-27`; exact code HEAD `071a90152bf629cab55369f4ac8650d9b2e6d3c710ef16dbe8fcd736ad285ecb`.
- CI run [52161757387](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52161757387): SUCCESS, five jobs.
  - Python 3.11/3.12/3.13: 1012 passed, 7 skipped each.
  - PostgreSQL 16: 83 passed.
  - Alpha Compose: 83 passed.
- Code changes: actual V6 source-task test now exercises a non-empty R01 denied_constraint_ref and both recomputed basis digests; the denial evidence payload/revocation binds the exact element; existing subprocess worker returns PASS for the exact bundle digest.
- Fixed existing V6 bundle hydration for the typed element frame subclass and for the derived `schema`/`parameter_boundary_digest` projection in `EcologicalEnvironmentDerivationArtifactBinding`; round-trip preserves concrete frame type and rejects a tampered derived digest.
- Added bundle tamper cases for denied-constraint/frame binding, counterfactual basis binding and evidence snapshot integrity. Existing V6, ProofCertificateV2, PostgreSQL, admission and SIR infrastructure was reused; no parallel engine or worker created.
- Acceptance is deliberately bounded: the fixture still uses a shared typed predicate anchor and synthetic local proof-reference entries/baseline boundary. It does not establish participant-exclusive source boundaries, source proof roles/subjects, or a relation-root proof.
- Work-unit state: R01.3.2a/b/c ACCEPTED within their bounded contracts; R01.3.2d OPEN (source proof role/subject and signed target-contract/root-output verification); R01.3.3 production root graph builder OPEN; R01.3.4 positive relation-root V6 PASS OPEN; R01.3.5 admission/PostgreSQL/SIR adversarial matrix OPEN. R01 remains PARTIAL and public availability remains `DECLARED_NOT_FORMALIZED`.
- Next: implement R01.3.2d in the existing `EcologicalProofReferenceAttestation` / `EcologicalRelationProofArtifact` path; do not repeat the accepted V6 frame, basis, worker or hydration work.


## 2026-12-28 JST — R01.3.2d1 source root/target-contract binding accepted

- Repository API `pushed_at=2026-12-27T19:50:34Z`; active branch `research/r01-proof-certificate-v2-recovery-2026-12-27`; tested HEAD `7df0e97b49968a65cb437a4d782af0966f89904b4e6bc81aa8db71e69a4dbd91`.
- CI [52162434401](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52162434401) SUCCESS, all five jobs: Python 3.11/3.12/3.13 each 1012 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.
- Added a generic local source-attestation root contract check: source certificate root structure/effect/assignment digest must equal the signed ProofTargetContract expected structure/effect/assignment digest.
- Added adversarial mutations for each of those three target-contract fields; root mismatch is detected even when the forged contract also fails signature validation.
- **R01.3.2d1 ACCEPTED** for generic root-target-contract integrity only. Explicit element proof role/subject validation remains open; generic `LOCAL_PROOF:PROVEN` is not accepted as an R(S_n) role.
- Next: R01.3.2d2, versioned role/subject bindings in the existing ecological proof-reference/artifact path; audit PostgreSQL schema constraints before schema-version/migration decisions.


## 2026-12-28 JST execution event — R01.3.2d2 role/subject binding

- Live repository API pushed_at: 2026-12-27T20:35:17Z; active branch research/r01-proof-certificate-v2-recovery-2026-12-27; tested HEAD dc8392758dc61389c8464f5eed58a87ba30bd2a1599e17ffc2b24c77c3aaf848.
- CI [52167797352](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52167797352) SUCCESS: Python 3.11/3.12/3.13 each 1014 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed, including API provider-injection image build.
- Implemented optional typed semantic role/subject fields in the existing proof-reference binding; role-bound source attestation schema/4; signed source-root/target-contract role and subject equality; independent worker check; artifact schema/7; schema/3 R_SN element input with explicit P_id denial proof-ref → CA participant mapping; precondition required-proof-ref closure for denial refs; V2/V3 scope hydration and backwards-compatible replay-bundle hydration.
- The explicit subject map replaces positional pairing of sorted proof refs and sorted participants. This prevents an order-dependent false subject assignment.
- No new SQL migration was needed: the existing artifact/scope payload stores use JSONB and the inspected constraints do not hard-code schema/6. Existing PostgreSQL stores, RLS and integration tests were reused.
- R01.3.2d2 IMPLEMENTED / CI GREEN / NOT ACCEPTED as complete relation-root role closure. Element-specific proof roles, participant P_id-denial subjects, P_id identity roles and target-denial subjects are now bound. Remaining relation-level obligations still need obligation-specific role/subject assignment and a positive canonical relation-root V6 replay.
- Continue with R01.3.3; do not recreate the source-task denial frame, basis recomputation, subprocess worker, artifact store or V2/V3 hydration work.


## 2026-12-28 JST execution event — R01.3.3a obligation-specific role/subject validation

- Tested HEAD: 3e4e1b02abe7a08637352e9e67ed250ea1663595624ac4ef21726219bb5487f8; repository pushed_at: 2026-12-27T20:47:35Z.
- CI [52169257495](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52169257495) SUCCESS: Python 3.11/3.12/3.13 each 1014 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.
- R01.3.3a now validates all twelve canonical R01 obligation kinds against explicit proof-reference semantic roles and exact subjects. It rejects generic role fallback and requires obligation proof-ref coverage to equal the canonical required-proof-ref set. Element denial subjects remain sourced from the explicit schema/3 mapping; target denial subjects are checked against the environment binding.
- This is a validation subunit only. No production relation-root graph or positive V6 relation-root replay is claimed.
- Next: R01.3.3b canonical DAG builder, reusing ProofCertificateV2, RuleStore, existing artifact builder, ProofTargetContract and source attestation infrastructure.


## 2026-12-28 JST execution event — R01.3.3b.1 canonical DAG assembler

- Tested code HEAD: `c188168fb790672c7e31eba72e76c961433b22553c96888805889a4d0c363cc5`; CI [52314144219](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52314144219) completed SUCCESS.
- Python 3.11/3.12/3.13 each 1014 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose passed.
- Added `build_ecological_relation_root_certificate_v2` in the existing ecological relation replay owner. It assembles the existing proof-reference leaves, obligation nodes and relation root into a validated ProofCertificateV2; checks exact identity/proof-ref/obligation/root graph coverage, RuleStore active published record/receipt linkage, and computes RuleProtocol digest.
- Refactored the existing bounded two-participant relation-root fixture to use the canonical assembler; the test also asserts the canonical relation proof ref is not shadowed by a source proof ref.
- Boundary: R01.3.3b.1 is implemented and CI-green only for graph assembly. It does not create all twelve R01 nodes, evaluate the RuleProtocol expressions, mint attestations, seal schema/7 artifact or sign the final target contract. No full schema/7 relation-root V6 PASS is claimed.
- Next exact task: R01.3.3b.2 complete production builder, then R01.3.4 exact-bundle isolated V6 replay, then R01.3.5 PostgreSQL/admission/SIR and adversarial closeout.
- R01 remains PARTIAL / `DECLARED_NOT_FORMALIZED`; R02–R11 remain gated; global #5/#6 retain bounded formalization; ODC-05 is not closed; SCO has not started.


## 2026-12-28 JST execution event — R01.3.3b.1 refinement and relation catalog crosswalk

- Live repository state at tested commit: `pushed_at=2026-12-28T14:37:58Z`, active branch `research/r01-proof-certificate-v2-recovery-2026-12-27`, HEAD `b090a68f33e9cf27864c168423c35f4fa1120460db4c1359fcab7cfba2c85d06`.
- Full 22-branch scan confirmed this is the newest branch HEAD; `main` and all other research/fix branches are behind. The prior `fix/r01-proof-certificate-v2-recovery-2026-12-27` branch is an ancestor, not a competing active baseline.
- CI [52317062819](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52317062819) SUCCESS: Python 3.11/3.12/3.13 each 1015 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose passed.
- Refined `build_ecological_relation_root_certificate_v2` so it owns canonical certificate assembly, participant identity/P_ID source linkage and RuleStore snapshot linkage only. Relation-specific obligation/root edge and role/subject validation remains centralized in the existing artifact validator; V6 remains source-attestation and finite-rule replay authority. This avoids a second implementation of artifact semantics.
- Added stable `EcologicalRelationKind.global_id`, `odc05_work_unit_id`, and `is_same_rank_relation` properties plus an exact 1–14 crosswalk test. Persisted identity remains the canonical enum string `relation_kind.value`; no duplicate numeric DB identity was added.
- R01.3.3b.1 remains IMPLEMENTED / CI GREEN as a bounded two-obligation assembler. R01.3.3b.2 full twelve-obligation schema/7 production builder remains OPEN; R01.3.4 full schema/7 V6 root replay remains OPEN; R01.3.5 PostgreSQL/admission/SIR and adversarial acceptance remains OPEN.


## 2026-12-29 JST execution event — R01 A10-3 element-denial source-task replay hardening

- Live repository API: `pushed_at=2026-12-28T17:05:58Z` (2026-12-29 02:05:58 JST); active branch `research/r01-proof-certificate-v2-recovery-2026-12-27`; tested code HEAD `9ac7404705879d28c1e888662678d909aa3f29c03ca3eab5e505dd978ecbbd48`.
- CI [52343674579](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/52343674579) SUCCESS: Python 3.11/3.12/3.13 each 1016 passed, 7 skipped; PostgreSQL 16 83 passed; Alpha Compose 83 passed.
- Corrected the existing ProofCertificateV2 counterfactual-denial assignment validator: when an exact `denied_constraint_ref` and both relation-basis digests are present, the source and denied-target refs may be equal or distinct. The V6 P_id verifier remains the authority that enforces the same-participant condition for an A10-3 element-denial frame; target-denial and element-denial are not conflated.
- Corrected `PIdIdentityProofNodeVerifier.verify_counterfactual_denial_node` to resolve the relation anchor from the actual `SemanticDomainSnapshot.bindings` (`semantic_ref == relation_ref` and `kind == RELATION`), rather than a nonexistent `relation_refs` attribute.
- Extended the existing isolated V6 source-task integration test: the element frame uses its own counterfactual evidence snapshot rather than unrelated broad bundle evidence; it revokes the exact source P_id evidence subset; evidence revocations are signed by the worker-pinned evidence-revocation authority; the direct typed denial verifier returns PROVEN and the existing subprocess V6 worker returns PASS for the exact bundle digest.
- Acceptance boundary: this proves the A10-3 element-denial **source-task** P_id collapse path and its existing V6 replay. It does not prove the complete relation-root collapse, does not build the twelve-obligation schema/7 root, and does not satisfy R01.3.4/R01.3.5.
- R01.3.3b.1 remains IMPLEMENTED / CI GREEN as a bounded two-obligation assembler. R01.3.3b.2 (full production schema/7 builder), R01.3.4 (full relation-root V6 replay), and R01.3.5 (PostgreSQL → coordinator → admission → SIR plus adversarial acceptance) remain OPEN. R01 remains PARTIAL / `DECLARED_NOT_FORMALIZED`; ODC-05 remains OPEN; SCO has not started.
