# Crash-Resumable RuleProtocol Coordinator

`ProtocolExecutionCoordinator` drives the existing RuleProtocol lifecycle using a versioned compare-and-swap store. It does not perform semantic interpretation or sign receipts itself. Validation, authorization, backend execution, reconciliation, readback and compensation are injected trust services.

## Lifecycle

1. DRAFT → VALIDATING.
2. Validation may produce VALIDATED, NEEDS_EVIDENCE, NEEDS_HUMAN or REJECTED. Evidence/human states pause; a later resume re-enters VALIDATING.
3. VALIDATED → AUTH_PENDING. Authorization receipt is checked for actor binding and all explicitly requested capability refs.
4. ALLOW → AUTHORIZED → EXECUTION_PENDING. DENY → terminal DENIED.
5. Provider begin must return a signed STARTED receipt; only then does the record enter EXECUTING.
6. execute_idempotently returns SUCCESS, FAILED or UNKNOWN. A transport exception leaves the record EXECUTING; a retry uses the same protocol idempotency key and must return the same provider operation, not create a second side effect.
7. UNKNOWN → RECONCILIATION_PENDING. Provider reconciliation must return a signed, reconciliation-ref-bound SUCCESS/FAILED receipt. Repeated UNKNOWN escalates to MANUAL_RECOVERY.
8. SUCCESS → EXECUTED_UNVERIFIED → READBACK_PENDING. Only a signed independent readback MATCH can reach VERIFIED_COMMITTED.
9. Readback MISMATCH → VERIFICATION_FAILED → COMPENSATION_PENDING. A signed compensation SUCCESS reaches COMPENSATED; compensation failure reaches MANUAL_RECOVERY.

Each state change is persisted by the store's expected-version CAS transition. The SQLite reference store now applies its configured receipt verifiers by default, matching PostgreSQL behavior. Event records retain receipt evidence and the hash chain detects tampering.

## Crash and retry contract

- Validation and authorization adapters must be idempotent for a protocol ID.
- Provider begin, execute_idempotently and reconcile must be idempotent by the immutable protocol idempotency key. A timeout after an external side effect must not cause a second action on resume.
- Readback and compensation must be retry-safe. A failed call leaves the state pending; it is not silently converted to success or failure.
- Request and SIR payloads are not embedded in ProtocolLifecycle; production must supply a durable request_loader that retrieves the canonical request by protocol ID. The coordinator verifies its canonical request hash, SIR hash, idempotency key and nonce against the lifecycle record.
- The store must be tenant-bound for PostgreSQL operation. The coordinator does not accept a tenant ID from the request or bind one itself; the authenticated service/worker binds tenant context before calling it.

## Provider responsibilities

- Validation provider: verify SIR/RuleProtocol consistency, P_id trust receipt, required proof certificates, formal rule snapshots, backend lowering constraints and required preconditions. Return references, not a boolean claim without evidence.
- Authorization provider: enforce actor, capability, scope, risk and policy; sign an authorization receipt. Coordinator additionally checks actor identity and explicitly requested capability refs.
- Execution provider: bind provider identity, SIR/request hashes, idempotency key and target; issue STARTED and outcome receipts. FAILED must mean no unaccounted side effect remains; otherwise return UNKNOWN.
- Reconciliation provider: query by the same idempotency key and return a receipt bound to the coordinator's reconciliation reference.
- Readback provider: be independently trusted from the execution provider where feasible; observe the actual target state and sign MATCH/MISMATCH against the declared readback contract.
- Compensation provider: issue signed compensation result. The current COMPENSATED state means the compensation provider signed SUCCESS; it is not yet an independent proof that the original target state was fully restored. A separate compensation-readback contract and verifier remain a production hardening item.

## Deliberate non-goals

The coordinator does not expose a generic LLM-output execution endpoint, does not accept unsigned provider outcomes, does not bypass the formal checker, and does not claim that a provider signature proves provider independence. Production must supply KMS/HSM keys, independent provider/readback trust roots, durable request/SIR storage, external queue/retry scheduling, tenant context, gateway controls, observability and disaster recovery.
