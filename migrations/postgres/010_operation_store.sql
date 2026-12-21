-- Tenant-isolated signed structural operation definitions and audit journal.
CREATE TABLE lcse_operation_definition (
    tenant_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    semantic_version TEXT NOT NULL,
    record_json JSONB NOT NULL,
    definition_digest TEXT NOT NULL,
    receipt_json JSONB NOT NULL,
    receipt_digest TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, operation_id, semantic_version)
);

CREATE TABLE lcse_operation_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_operation_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    operation_id TEXT NOT NULL,
    semantic_version TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'OPERATION_PUBLISHED'),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, operation_id, semantic_version, action),
    FOREIGN KEY (tenant_id, operation_id, semantic_version)
        REFERENCES lcse_operation_definition(tenant_id, operation_id, semantic_version) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_operation_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_OPERATION_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_operation_event_head_monotonic_guard
BEFORE UPDATE ON lcse_operation_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_operation_event_head_update();

ALTER TABLE lcse_operation_definition ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_operation_definition FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_operation_definition_tenant_policy ON lcse_operation_definition
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_operation_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_operation_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_operation_event_head_tenant_policy ON lcse_operation_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_operation_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_operation_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_operation_event_tenant_policy ON lcse_operation_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
