-- Fenced proof-revalidation worker leases and an independently chained lease audit.
CREATE TABLE lcse_proof_revalidation_lease (
    tenant_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    fencing_token BIGINT NOT NULL CHECK (fencing_token >= 1),
    lease_token_digest TEXT NOT NULL CHECK (lease_token_digest ~ '^[0-9a-f]{64}
    lease_expires_at TEXT NOT NULL,
    heartbeat_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,task_id),
    FOREIGN KEY (tenant_id,task_id)
        REFERENCES lcse_proof_revalidation_task(tenant_id,task_id) ON DELETE RESTRICT
);

CREATE TABLE lcse_proof_revalidation_lease_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_proof_revalidation_lease_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    plan_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('TASK_LEASED','TASK_LEASE_RENEWED')),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,sequence),
    FOREIGN KEY (tenant_id,plan_id)
        REFERENCES lcse_proof_revalidation_plan(tenant_id,plan_id) ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id,task_id)
        REFERENCES lcse_proof_revalidation_task(tenant_id,task_id) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_revalidation_lease_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.task_id IS DISTINCT FROM OLD.task_id
        OR NEW.lease_token_digest IS NULL
        OR NEW.lease_expires_at <= NEW.heartbeat_at THEN
        RAISE EXCEPTION 'LCSE_PROOF_REVALIDATION_LEASE_BINDING_INVALID'
            USING ERRCODE = '23514';
    END IF;
    IF NEW.fencing_token = OLD.fencing_token THEN
        IF NEW.owner_id IS DISTINCT FROM OLD.owner_id
            OR NEW.heartbeat_at <= OLD.heartbeat_at
            OR NEW.lease_token_digest IS DISTINCT FROM OLD.lease_token_digest
            OR NEW.lease_expires_at <= OLD.lease_expires_at THEN
            RAISE EXCEPTION 'LCSE_PROOF_REVALIDATION_LEASE_RENEWAL_INVALID'
                USING ERRCODE = '23514';
        END IF;
    ELSE
        IF NEW.fencing_token <> OLD.fencing_token + 1
            OR NEW.lease_token_digest = OLD.lease_token_digest
            OR OLD.lease_expires_at > NEW.heartbeat_at THEN
            RAISE EXCEPTION 'LCSE_PROOF_REVALIDATION_LEASE_FENCING_INVALID'
                USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_revalidation_lease_update_guard
BEFORE UPDATE ON lcse_proof_revalidation_lease
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_revalidation_lease_update();

CREATE OR REPLACE FUNCTION lcse_guard_proof_revalidation_lease_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_REVALIDATION_LEASE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_revalidation_lease_event_head_monotonic_guard
BEFORE UPDATE ON lcse_proof_revalidation_lease_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_revalidation_lease_event_head_update();

ALTER TABLE lcse_proof_revalidation_lease ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_lease FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_lease_tenant_policy ON lcse_proof_revalidation_lease
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_revalidation_lease_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_lease_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_lease_event_head_tenant_policy ON lcse_proof_revalidation_lease_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_revalidation_lease_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_lease_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_lease_event_tenant_policy ON lcse_proof_revalidation_lease_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
),
    lease_expires_at TEXT NOT NULL,
    heartbeat_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,task_id),
    FOREIGN KEY (tenant_id,task_id)
        REFERENCES lcse_proof_revalidation_task(tenant_id,task_id) ON DELETE RESTRICT
);

CREATE TABLE lcse_proof_revalidation_lease_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_proof_revalidation_lease_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    plan_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('TASK_LEASED','TASK_LEASE_RENEWED')),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,sequence),
    FOREIGN KEY (tenant_id,plan_id)
        REFERENCES lcse_proof_revalidation_plan(tenant_id,plan_id) ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id,task_id)
        REFERENCES lcse_proof_revalidation_task(tenant_id,task_id) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_revalidation_lease_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.task_id IS DISTINCT FROM OLD.task_id
        OR NEW.lease_token_digest IS NULL
        OR NEW.lease_expires_at <= NEW.heartbeat_at THEN
        RAISE EXCEPTION 'LCSE_PROOF_REVALIDATION_LEASE_BINDING_INVALID'
            USING ERRCODE = '23514';
    END IF;
    IF NEW.fencing_token = OLD.fencing_token THEN
        IF NEW.owner_id IS DISTINCT FROM OLD.owner_id
            OR NEW.heartbeat_at <= OLD.heartbeat_at
            OR NEW.lease_token_digest IS DISTINCT FROM OLD.lease_token_digest
            OR NEW.lease_expires_at <= OLD.lease_expires_at THEN
            RAISE EXCEPTION 'LCSE_PROOF_REVALIDATION_LEASE_RENEWAL_INVALID'
                USING ERRCODE = '23514';
        END IF;
    ELSE
        IF NEW.fencing_token <> OLD.fencing_token + 1
            OR NEW.lease_token_digest = OLD.lease_token_digest
            OR OLD.lease_expires_at > NEW.heartbeat_at THEN
            RAISE EXCEPTION 'LCSE_PROOF_REVALIDATION_LEASE_FENCING_INVALID'
                USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_revalidation_lease_update_guard
BEFORE UPDATE ON lcse_proof_revalidation_lease
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_revalidation_lease_update();

CREATE OR REPLACE FUNCTION lcse_guard_proof_revalidation_lease_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_REVALIDATION_LEASE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_revalidation_lease_event_head_monotonic_guard
BEFORE UPDATE ON lcse_proof_revalidation_lease_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_revalidation_lease_event_head_update();

ALTER TABLE lcse_proof_revalidation_lease ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_lease FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_lease_tenant_policy ON lcse_proof_revalidation_lease
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_revalidation_lease_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_lease_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_lease_event_head_tenant_policy ON lcse_proof_revalidation_lease_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_revalidation_lease_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_revalidation_lease_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_revalidation_lease_event_tenant_policy ON lcse_proof_revalidation_lease_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
