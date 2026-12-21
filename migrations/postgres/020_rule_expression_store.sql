-- Tenant-isolated immutable finite rule expression catalogue.
CREATE TABLE lcse_rule_expression (
    tenant_id TEXT NOT NULL,
    expression_ref TEXT NOT NULL,
    document_json JSONB NOT NULL,
    content_digest TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,expression_ref)
);

CREATE TABLE lcse_rule_expression_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_rule_expression_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    expression_ref TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'EXPRESSION_PUBLISHED'),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,sequence),
    UNIQUE (tenant_id,expression_ref,action),
    FOREIGN KEY (tenant_id,expression_ref)
        REFERENCES lcse_rule_expression(tenant_id,expression_ref) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_rule_expression_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_RULE_EXPRESSION_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_rule_expression_event_head_monotonic_guard
BEFORE UPDATE ON lcse_rule_expression_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_rule_expression_event_head_update();

ALTER TABLE lcse_rule_expression ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_rule_expression FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_rule_expression_tenant_policy ON lcse_rule_expression
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_rule_expression_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_rule_expression_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_rule_expression_event_head_tenant_policy ON lcse_rule_expression_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_rule_expression_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_rule_expression_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_rule_expression_event_tenant_policy ON lcse_rule_expression_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
