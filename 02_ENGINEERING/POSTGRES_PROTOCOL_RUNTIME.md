# Durable PostgreSQL RuleProtocol Runtime

## Purpose

The next-generation kernel now has a single composition boundary for the PostgreSQL lifecycle store, immutable RuleProtocol/SIR snapshots, and the durable protocol coordinator.

`create_postgres_protocol_runtime(...)` constructs:

- `PostgresProtocolStore` for the tenant-scoped lifecycle, signed receipts, and audit chain;
- `PostgresProtocolRequestStore` for immutable tenant-scoped request/SIR snapshots;
- `ProtocolExecutionCoordinator` with `request_store.load_request` as its recovery loader.

The runtime exposes `create_and_run(request, sir)`, `resume(protocol_id)`, `load_pair(protocol_id)`, `verify_schema()`, and `verify_protocol_integrity(protocol_id)`.

## Required ordering and restart semantics

1. The authenticated application binds the tenant context.
2. `create_and_run` persists and hash-binds the canonical RuleProtocol request and SIR/0.2 pair.
3. Only after snapshot persistence succeeds does it create/advance the lifecycle record.
4. If the coordinator process stops after an external provider has accepted or committed an idempotent action but before the response is durably recorded, a restarted runtime loads the request from PostgreSQL and resumes through the coordinator's existing idempotency, receipt-verification, readback, and compensation paths.

An immutable snapshot left behind by a crash before lifecycle creation is a prepared request, not an execution. The caller may safely retry the same request/SIR pair; a conflicting payload under the same protocol ID, idempotency key, or nonce is rejected.

## Canonical typed decoding

The request store now defaults to the canonical RuleProtocol request decoder and the strict `sir_v2_from_mapping` decoder. The latter reconstructs nested dataclasses, enums, tuples, and typed mappings; rejects unknown/missing fields and scalar coercions; and verifies the SIR/0.2 version.

JSONB represents JSON arrays as lists. Thus Python tuple/list container identity inside free-form JSON extension fields is not preserved; the contract is canonical JSON semantics and digest equality, not Python object identity. The outer SIR dataclass is reconstructed with its declared tuple types.

Decoding is not semantic validation. The runtime still requires a trusted validation provider to validate the SIR, P_id evidence, RuleProtocol alignment, proof obligations, and backend-specific readback contract before authorization/execution.

## Trust boundary

The factory deliberately requires independent authorization, execution, readback, and compensation verifiers plus explicit validation/authorization/execution/readback/compensation providers. It does not create keys, infer trust, auto-apply migrations, or replace a deployment's KMS/PKI, principal binding, provider fencing, or external state readback.

The caller must:

- use a dedicated runtime database role with least privilege;
- apply migrations through a separate privileged migration role;
- bind tenant context from authenticated identity, never request-body data;
- provide production verifiers backed by an independently trusted key registry;
- ensure the external provider atomically enforces idempotency and fencing tokens;
- keep real provider state readback independent of the execution response.

## Evidence status

The PostgreSQL integration test is designed to exercise the composition, snapshot round-trip, a timeout-after-provider-acceptance path, runtime reconstruction, durable request recovery, and resumed lifecycle. The first CI attempt exposed a test assertion mismatch caused by JSONB's canonical list representation; the assertion was corrected to compare canonical digests. The corrected research-kernel CI passed on 2026-12-21: Python 3.11/3.12/3.13 each 512 passed, 3 skipped; PostgreSQL 16 integration 42 passed. The reference-kernel run for the same code tree passed 559 tests. These are test-only Ed25519 keys and synthetic providers, not evidence of production KMS/PKI, third-party provider fencing, customer deployment, or production acceptance.
