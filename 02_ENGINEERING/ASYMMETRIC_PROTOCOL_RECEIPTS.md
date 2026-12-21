# Asymmetric RuleProtocol Receipts

The RuleProtocol lifecycle separates VALIDATED, AUTHORIZED, EXECUTING, EXECUTED_UNVERIFIED, READBACK_PENDING, VERIFIED_COMMITTED and COMPENSATED. The reference HMAC receipt implementations remain useful for deterministic tests, but HMAC is not the production trust mode.

NGM now provides Ed25519 receipt support:
- `Ed25519ProtocolReceiptSigner`: signs authorization, execution, compensation and readback receipts.
- `Ed25519AuthorizationVerifier`
- `Ed25519ExecutionVerifier`
- `Ed25519CompensationVerifier`
- `Ed25519ReadbackVerifier`

The signer accepts a `sign(bytes) -> bytes` object so a deployment can delegate private-key operations to KMS/HSM or a separate signing service. Verifiers implement the existing RuleProtocol verifier protocols and preserve their request/SIR/idempotency/actor/capability/execution/readback bindings, state-dependent reconciliation checks and validity-time checks.

The integration tests drive:
1. validated → authorized → execution started → execution succeeded → independent readback match → verified committed;
2. execution succeeded → readback mismatch → compensation pending → compensation success → compensated;
3. signature tampering and idempotency-binding mismatch rejection.

## Trust and operational boundary

- Authorization signer, provider execution signer, readback observer and compensation signer should be separate trust domains/keys where appropriate.
- Provider and readback identities must be pinned independently; an application must not self-issue provider success or readback MATCH receipts.
- A signature proves that a configured key signed a payload; it does not prove the signer was independent, honest, correctly operated or semantically correct.
- KMS/HSM integration, key registry, rotation/revocation, provider mTLS/JWS verification, independent readback service and audit custody remain deployment work.
- Protocol state transitions are still fail-closed; an execution outcome UNKNOWN must enter reconciliation, and a readback mismatch cannot transition to VERIFIED_COMMITTED.
