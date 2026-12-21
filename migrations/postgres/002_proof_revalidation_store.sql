-- PostgreSQL 16+ tenant-isolated proof revalidation persistence.
-- Apply with the restricted migration-owner role. Runtime role must not own tables.
CREATE TABLE lcse_proof_revalidation_plan (
    tenant_id TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    plan_digest TEXT NOT NULL,
    plan_json JSONB NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, plan_id)
);

CREATE TABLE lcse_proof_revalidation_proof (
    tenant_id TEXT NOT NULL,
    proof_ref TEXT NOT NULL,
    proof_digest TEXT NOT NULL,
    proof_json JSONB NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, proof_ref)
);

CREATE TABLE lcse_proof_revalidation_task (
    tenant_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    proof_ref TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    status TEXT NOT NULL CHECK (status IN ('PENDING','PASS','FAIL','INCONCLUSIVE')),
    task_json JSONB NOT NULL,
    receipt_digest TEXT NOT NULL DEFAULT '',
    outcome_json JSONB,
    outcome_digest TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, task_id),
    FOREIGN KEY (tenant_id, plan_id)
        REFERENCES lcse_proof_revalidation_plan(tenant_id, plan_id) ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id, proof_ref)
        REFERENCES lcse_proof_revalidation_proof(tenant_id, proof_ref) ON DELETE RESTRICT,
    CHECK (
        (status = 'PENDING' AND receipt_digest = '' AND outcome_json IS NULL AND outcome_digest = '')
        OR
        (status <> 'PENDING' AND receipt_digest <> '' AND outcome_json IS NOT NULL AND outcome_digest <> '')
    )
);

CREATE TABLE lcse_proof_revalidation_receipt (
    tenant_id TEXT NOT NULL,
    receipt_digest TEXT NOT NULL,
    task_id TEXT NOT NULL,
    receipt_json JSONB NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, receipt_digest),
    FOREIGN KEY (tenant_id, task_id)
        REFERENCES lcse_proof_revalidation_task(tenant_id, task_id) ON DELETE RESTRICT
);

CREATE TABLE lcse_proof_revalidation_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_proof_revalidation_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    event_type TEXT NOT NULL CHECK (event_type IN ('PLAN_REGISTERED','RECEIPT_APPLIED')),
    plan_id TEXT NOT NULL,
    task_id TEXT NOT NULL DEFAULT '',
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    FOREIGN KEY (tenant_id, plan_id)
        REFERENCES lcse_proof_revalidation_plan(tenant_id, plan_id) ON DELETE RESTRICT,
    CHECK (
        (event_type = 'PLAN_REGISTERED' AND task_id = '')
        OR
        (event_type = 'RECEIPT_APPLIED' AND task_id <> '')
    )
);

CREATE INDEX ix_lcse_revalidation_task_status
    ON lcse_proof_revalidation_task (tenant_id, status, updated_at);

CREATE OR REPLACE FUNCTION lcse_guard_proof_revalidation_task_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.task_id IS DISTINCT FROM OLD.task_id
        OR NEW.plan_id IS DISTINCT FROM OLD.plan_id
        OR NEW.proof_ref IS DISTINCT FROM OLD.proof_ref
        OR NEW.task_json IS DISTINCT FROM OLD.task_json
        OR NEW.created_at IS DISTINCT FROM OLD.created_at
        OR OLD.status <> 'PENDING'
        OR NEW.status = 'PENDING'
        OR NEW.version <> OLD.version + 1
        OR NEW.receipt_digest = ''
        OR NEW.outcome_json IS NULL
        OR NEW.outcome_digest = ''
        OR NEW.outcome_json->>'plan_id' IS DISTINCT FROM NEW.plan_id
        OR NEW.outcome_json->>'task_id' IS DISTINCT FROM NEW.task_id
        OR NEW.outcome_json->>'status' IS DISTINCT FROM NEW.status
        OR NEW.outcome_json->>'receipt_digest' IS DISTINCT FROM NEW.receipt_digest THEN
        RAISE EXCEPTION 'LCSE_PROOF_REVALIDATION_TASK_IMMUTABLE_OR_TRANSITION_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_revalidation_task_transition_guard
BEFORE UPDATE ON lcse_proof_revalidation_task
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_revalidation_task_update();

CREATE OR REPLACE FUNCTION lcse_guard_proof_revalidation_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_REVALIDATION_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_revalidation_event_head_monotonic_guard
BEFORE UPDATE ON lcse_proof_revalidation_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_revalidation_event_head_update();

ALTER TABLE lcse_proof_revalidation_plan ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_plan FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_plan_tenant_policy ON lcse_proof_revalidation_plan
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_revalidation_proof ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_proof FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_proof_tenant_policy ON lcse_proof_revalidation_proof
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_revalidation_task ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_task FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_task_tenant_policy ON lcse_proof_revalidation_task
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_revalidation_receipt ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_receipt FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_receipt_tenant_policy ON lcse_proof_revalidation_receipt
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_revalidation_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_event_head_tenant_policy ON lcse_proof_revalidation_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_revalidation_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_event_tenant_policy ON lcse_proof_revalidation_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
