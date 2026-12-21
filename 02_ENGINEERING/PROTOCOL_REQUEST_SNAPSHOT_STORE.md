# Durable RuleProtocol Request and SIR Snapshots

Migration 032 adds the immutable tenant-scoped table lcse_protocol_request_snapshot. It stores canonical JSONB for the exact RuleProtocol request and SIR/0.2 payload, along with their SHA-256 digests, protocol ID, idempotency key and nonce.

`PostgresProtocolRequestStore`:
- derives tenant ID only from the authenticated ContextVar tenant provider;
- applies transaction-local RLS tenant context;
- verifies the request hash, SIR hash, request-to-SIR binding, idempotency key and nonce before insert;
- supports idempotent re-put of the exact same snapshot;
- rejects protocol-ID, idempotency-key or nonce conflicts;
- exposes load_request/load_sir/load_pair with injected typed decoders and re-verifies the canonical digests after decoding;
- uses an immutable table and runtime SELECT/INSERT privileges only.

Configure the RuleProtocol coordinator's request_loader as `request_store.load_request`; the formal validation provider can load the bound SIR using `request_store.load_sir`. The application/worker must persist the request/SIR pair before creating the lifecycle record and must bind the authenticated tenant context before every store call.

The decoder functions are explicit deployment dependencies because RuleProtocol and SIR are nested typed dataclasses; the store does not guess or lossy-coerce their types from JSON. Decoders must reconstruct the exact canonical dataclasses or the digest check fails closed.

The snapshot store is a durable content source, not a proof that the SIR is semantically sound. The validation provider must still verify SIR schema, P_id certificate/trust receipt, RuleProtocol/SIR alignment, formal proof obligations, backend lowering and required readback contracts.
