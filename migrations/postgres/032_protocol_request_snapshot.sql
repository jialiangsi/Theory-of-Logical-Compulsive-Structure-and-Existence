-- Immutable tenant-scoped canonical RuleProtocol request and SIR snapshots.
CREATE TABLE lcse_protocol_request_snapshot (
    tenant_id TEXT NOT NULL CHECK (tenant_id LIKE 'tenant:%'),
    protocol_id TEXT NOT NULL CHECK (protocol_id LIKE 'protocol:%'),
    request_hash TEXT NOT NULL CHECK (request_hash ~ '^[0-9a-f]{64}$'),
    sir_hash TEXT NOT NULL CHECK (sir_hash ~ '^[0-9a-f]{64}$'),
    idempotency_key TEXT NOT NULL CHECK (length(btrim(idempotency_key)) BETWEEN 1 AND 512),
    nonce TEXT NOT NULL CHECK (length(btrim(nonce)) BETWEEN 16 AND 512),
    request_json JSONB NOT NULL,
    sir_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, protocol_id),
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (tenant_id, nonce)
);

CREATE OR REPLACE FUNCTION lcse_guard_protocol_request_snapshot_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROTOCOL_REQUEST_SNAPSHOT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_protocol_request_snapshot_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_protocol_request_snapshot
FOR EACH ROW EXECUTE FUNCTION lcse_guard_protocol_request_snapshot_immutable();

ALTER TABLE lcse_protocol_request_snapshot ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_protocol_request_snapshot FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_protocol_request_snapshot_tenant_policy
ON lcse_protocol_request_snapshot
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

GRANT SELECT, INSERT ON lcse_protocol_request_snapshot TO lcse_runtime;
REVOKE UPDATE, DELETE, TRUNCATE ON lcse_protocol_request_snapshot FROM lcse_runtime;
