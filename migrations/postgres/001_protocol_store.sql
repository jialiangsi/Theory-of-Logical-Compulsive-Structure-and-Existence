-- PostgreSQL 16+ RuleProtocol persistence schema.
-- Apply with the restricted migration-owner role, never with the runtime app role.
-- The runtime role must not own these tables and must be NOSUPERUSER/NOBYPASSRLS.
CREATE TABLE lcse_protocol_lifecycle (
    tenant_id TEXT NOT NULL,
    protocol_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    state TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    sir_hash TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    nonce TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, protocol_id),
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (tenant_id, nonce)
);

CREATE TABLE lcse_protocol_transition_event (
    tenant_id TEXT NOT NULL,
    protocol_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    from_state TEXT,
    to_state TEXT NOT NULL,
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, protocol_id, version),
    FOREIGN KEY (tenant_id, protocol_id)
        REFERENCES lcse_protocol_lifecycle(tenant_id, protocol_id) ON DELETE RESTRICT
);

CREATE INDEX ix_lcse_protocol_state
    ON lcse_protocol_lifecycle (tenant_id, state, updated_at);

CREATE OR REPLACE FUNCTION lcse_guard_protocol_lifecycle_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.protocol_id IS DISTINCT FROM OLD.protocol_id
        OR NEW.request_hash IS DISTINCT FROM OLD.request_hash
        OR NEW.sir_hash IS DISTINCT FROM OLD.sir_hash
        OR NEW.idempotency_key IS DISTINCT FROM OLD.idempotency_key
        OR NEW.nonce IS DISTINCT FROM OLD.nonce
        OR NEW.created_at IS DISTINCT FROM OLD.created_at
        OR NEW.payload_json->>'protocol_id' IS DISTINCT FROM NEW.protocol_id
        OR NEW.payload_json->>'request_hash' IS DISTINCT FROM NEW.request_hash
        OR NEW.payload_json->>'sir_hash' IS DISTINCT FROM NEW.sir_hash
        OR NEW.payload_json->>'idempotency_key' IS DISTINCT FROM NEW.idempotency_key
        OR NEW.payload_json->>'nonce' IS DISTINCT FROM NEW.nonce
        OR NEW.payload_json->>'issued_at' IS DISTINCT FROM OLD.payload_json->>'issued_at'
        OR NEW.payload_json->>'expires_at' IS DISTINCT FROM OLD.payload_json->>'expires_at'
        OR NEW.version <> OLD.version + 1
        OR NEW.payload_json->>'version' IS DISTINCT FROM NEW.version::text
        OR NEW.payload_json->>'state' IS DISTINCT FROM NEW.state THEN
        RAISE EXCEPTION 'LCSE_PROTOCOL_IMMUTABLE_BINDING_OR_VERSION_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_protocol_lifecycle_immutable_update_guard
BEFORE UPDATE ON lcse_protocol_lifecycle
FOR EACH ROW EXECUTE FUNCTION lcse_guard_protocol_lifecycle_update();

ALTER TABLE lcse_protocol_lifecycle ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_protocol_lifecycle FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_protocol_lifecycle_tenant_policy ON lcse_protocol_lifecycle
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_protocol_transition_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_protocol_transition_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_protocol_event_tenant_policy ON lcse_protocol_transition_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
