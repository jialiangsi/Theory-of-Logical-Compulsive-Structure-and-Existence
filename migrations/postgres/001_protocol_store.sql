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
