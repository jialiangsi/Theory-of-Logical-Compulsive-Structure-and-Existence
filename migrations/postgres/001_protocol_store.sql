-- PostgreSQL 16+ reference schema for RuleProtocol lifecycle persistence.
-- Apply with a migration runner under a restricted migration role.
CREATE TABLE IF NOT EXISTS lcse_protocol_lifecycle (
    protocol_id TEXT PRIMARY KEY,
    version INTEGER NOT NULL CHECK (version >= 1),
    state TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    sir_hash TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    nonce TEXT NOT NULL UNIQUE,
    payload_json JSONB NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lcse_protocol_transition_event (
    protocol_id TEXT NOT NULL REFERENCES lcse_protocol_lifecycle(protocol_id) ON DELETE RESTRICT,
    version INTEGER NOT NULL CHECK (version >= 1),
    from_state TEXT,
    to_state TEXT NOT NULL,
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (protocol_id, version)
);

CREATE INDEX IF NOT EXISTS ix_lcse_protocol_state
    ON lcse_protocol_lifecycle (state, updated_at);
