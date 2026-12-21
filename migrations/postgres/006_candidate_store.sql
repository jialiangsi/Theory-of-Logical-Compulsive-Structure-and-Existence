-- Tenant-isolated candidate admission registry with immutable candidate identity.
CREATE TABLE lcse_candidate (
    tenant_id TEXT NOT NULL,
    candidate_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    state TEXT NOT NULL,
    record_json JSONB NOT NULL,
    record_digest TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, candidate_id)
);

CREATE TABLE lcse_candidate_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_candidate_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    candidate_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    from_state TEXT,
    to_state TEXT NOT NULL,
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, candidate_id, version),
    FOREIGN KEY (tenant_id, candidate_id)
        REFERENCES lcse_candidate(tenant_id, candidate_id) ON DELETE RESTRICT
);

CREATE INDEX ix_lcse_candidate_state
    ON lcse_candidate (tenant_id, state, updated_at);

CREATE OR REPLACE FUNCTION lcse_guard_candidate_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.candidate_id IS DISTINCT FROM OLD.candidate_id
        OR NEW.record_json->'candidate' IS DISTINCT FROM OLD.record_json->'candidate'
        OR NEW.record_json->>'scope_id' IS DISTINCT FROM OLD.record_json->>'scope_id'
        OR NEW.record_json->>'claim_id' IS DISTINCT FROM OLD.record_json->>'claim_id'
        OR NEW.version <> OLD.version + 1
        OR NEW.record_json->>'version' IS DISTINCT FROM NEW.version::text
        OR NEW.record_json->>'state' IS DISTINCT FROM NEW.state THEN
        RAISE EXCEPTION 'LCSE_CANDIDATE_IMMUTABLE_BINDING_OR_VERSION_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_candidate_immutable_update_guard
BEFORE UPDATE ON lcse_candidate
FOR EACH ROW EXECUTE FUNCTION lcse_guard_candidate_update();

CREATE OR REPLACE FUNCTION lcse_guard_candidate_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_CANDIDATE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_candidate_event_head_monotonic_guard
BEFORE UPDATE ON lcse_candidate_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_candidate_event_head_update();

ALTER TABLE lcse_candidate ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_candidate FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_candidate_tenant_policy ON lcse_candidate
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_candidate_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_candidate_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_candidate_event_head_tenant_policy ON lcse_candidate_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_candidate_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_candidate_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_candidate_event_tenant_policy ON lcse_candidate_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
