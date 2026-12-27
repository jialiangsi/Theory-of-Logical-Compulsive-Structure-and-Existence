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
