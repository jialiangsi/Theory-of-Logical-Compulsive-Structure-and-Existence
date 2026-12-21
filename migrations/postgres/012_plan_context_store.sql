-- Tenant-isolated signed ThinkGraph planning contracts.
CREATE TABLE lcse_plan_context_definition (
    tenant_id TEXT NOT NULL,
    budget_ref TEXT NOT NULL,
    termination_ref TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    record_json JSONB NOT NULL,
    definition_digest TEXT NOT NULL,
    receipt_json JSONB NOT NULL,
    receipt_digest TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,budget_ref,termination_ref,scope_id)
);

CREATE TABLE lcse_plan_context_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_plan_context_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    budget_ref TEXT NOT NULL,
    termination_ref TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'PLAN_CONTEXT_PUBLISHED'),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,sequence),
    UNIQUE (tenant_id,budget_ref,termination_ref,scope_id,action),
    FOREIGN KEY (tenant_id,budget_ref,termination_ref,scope_id)
        REFERENCES lcse_plan_context_definition(tenant_id,budget_ref,termination_ref,scope_id)
        ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_plan_context_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PLAN_CONTEXT_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_plan_context_event_head_monotonic_guard
BEFORE UPDATE ON lcse_plan_context_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_plan_context_event_head_update();

ALTER TABLE lcse_plan_context_definition ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_plan_context_definition FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_plan_context_definition_tenant_policy ON lcse_plan_context_definition
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_plan_context_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_plan_context_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_plan_context_event_head_tenant_policy ON lcse_plan_context_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_plan_context_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_plan_context_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_plan_context_event_tenant_policy ON lcse_plan_context_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
