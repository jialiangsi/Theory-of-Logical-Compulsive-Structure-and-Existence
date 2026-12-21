# Durable OpenDomain Run Ledger

Status: PostgreSQL reference implementation and CI-tested storage contract. Pipeline integration and crash-resume orchestration remain in progress.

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

## State machine

```text
PREPARED
  -> GENERATED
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

- NGM reference workflow: 454 passed.
- Python 3.11/3.12/3.13: 417 passed, 3 skipped each.
- PostgreSQL 16.16: 32 passed, including tenant isolation, concurrent begin idempotency, monotonic transitions, immutable payload trigger and append-only event permissions.
- Compileall and JSON schema checks passed.

## Remaining integration work

The ledger is currently a tested persistence primitive; `OpenDomainPipeline.run()` and `run_scoped()` do not yet orchestrate all phases through it. Do not claim end-to-end crash recovery until the pipeline persists generated candidates, evidence snapshot, admission result, scope plan and scope-commit outcome, and can reconstruct/reconcile after a crash at every boundary. In particular, scope expansion must be reconciled if the database commit succeeds but the worker crashes before recording `SCOPE_COMMITTED`.
