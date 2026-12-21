-- Tenant-isolated local scope versions, proof lineage and proof impact decisions.
CREATE TABLE lcse_local_scope_version (
    tenant_id TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    scope_digest TEXT NOT NULL,
    parent_scope_digest TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,scope_id,version),
    UNIQUE (tenant_id,scope_id,scope_digest)
);

CREATE TABLE lcse_local_scope_head (
    tenant_id TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    current_version INTEGER NOT NULL,
    current_scope_digest TEXT NOT NULL,
    PRIMARY KEY (tenant_id,scope_id),
    FOREIGN KEY (tenant_id,scope_id,current_scope_digest)
        REFERENCES lcse_local_scope_version(tenant_id,scope_id,scope_digest) ON DELETE RESTRICT
);

CREATE TABLE lcse_local_proof_record (
    tenant_id TEXT NOT NULL,
    proof_ref TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    scope_digest TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    recorded_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,proof_ref),
    FOREIGN KEY (tenant_id,scope_id,scope_digest)
        REFERENCES lcse_local_scope_version(tenant_id,scope_id,scope_digest) ON DELETE RESTRICT
);

CREATE TABLE lcse_local_proof_impact (
    tenant_id TEXT NOT NULL,
    proof_ref TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    new_scope_digest TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    recorded_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,proof_ref,new_scope_digest),
    FOREIGN KEY (tenant_id,proof_ref)
        REFERENCES lcse_local_proof_record(tenant_id,proof_ref) ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id,scope_id,new_scope_digest)
        REFERENCES lcse_local_scope_version(tenant_id,scope_id,scope_digest) ON DELETE RESTRICT
);

CREATE TABLE lcse_local_scope_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_local_scope_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    scope_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    action TEXT NOT NULL CHECK (action IN (
        'SCOPE_CREATED','SCOPE_EXPANDED','PROOF_RECORDED','PROOF_IMPACT_ASSESSED'
    )),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,sequence),
    FOREIGN KEY (tenant_id,scope_id)
        REFERENCES lcse_local_scope_head(tenant_id,scope_id) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_local_scope_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.scope_id IS DISTINCT FROM OLD.scope_id
        OR NEW.current_version <> OLD.current_version + 1
        OR NEW.current_scope_digest IS NULL
        OR NEW.current_scope_digest = OLD.current_scope_digest THEN
        RAISE EXCEPTION 'LCSE_LOCAL_SCOPE_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_local_scope_head_monotonic_guard
BEFORE UPDATE ON lcse_local_scope_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_local_scope_head_update();

CREATE OR REPLACE FUNCTION lcse_guard_local_scope_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_LOCAL_SCOPE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_local_scope_event_head_monotonic_guard
BEFORE UPDATE ON lcse_local_scope_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_local_scope_event_head_update();

ALTER TABLE lcse_local_scope_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_local_scope_version FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_local_scope_version_tenant_policy ON lcse_local_scope_version
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_local_scope_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_local_scope_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_local_scope_head_tenant_policy ON lcse_local_scope_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_local_proof_record ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_local_proof_record FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_local_proof_record_tenant_policy ON lcse_local_proof_record
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_local_proof_impact ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_local_proof_impact FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_local_proof_impact_tenant_policy ON lcse_local_proof_impact
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_local_scope_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_local_scope_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_local_scope_event_head_tenant_policy ON lcse_local_scope_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_local_scope_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_local_scope_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_local_scope_event_tenant_policy ON lcse_local_scope_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
