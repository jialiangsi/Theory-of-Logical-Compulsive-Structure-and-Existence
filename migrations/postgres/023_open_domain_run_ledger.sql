-- Durable tenant-scoped saga journal for OpenDomainPipeline runs.
CREATE TABLE lcse_open_domain_run (
    tenant_id TEXT NOT NULL CHECK (length(btrim(tenant_id)) > 0),
    run_id TEXT NOT NULL CHECK (length(btrim(run_id)) > 0),
    scope_id TEXT NOT NULL CHECK (length(btrim(scope_id)) > 0),
    request_digest TEXT NOT NULL CHECK (request_digest ~ '^[0-9a-f]{64}
    state TEXT NOT NULL CHECK (state IN (
        'PREPARED','GENERATED','EVIDENCE_APPENDED','ADMISSION_COMPLETE',
        'SCOPE_PLANNED','SCOPE_COMMITTED','COMPLETED'
    )),
    version INTEGER NOT NULL CHECK (version >= 1),
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(payload_json) = 'object'),
    payload_digest TEXT NOT NULL CHECK (payload_digest ~ '^[0-9a-f]{64}
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,run_id)
);

CREATE TABLE lcse_open_domain_run_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_open_domain_run_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    run_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    action TEXT NOT NULL CHECK (action IN ('RUN_PREPARED','RUN_ADVANCED')),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,sequence),
    UNIQUE (tenant_id,run_id,version),
    FOREIGN KEY (tenant_id,run_id)
        REFERENCES lcse_open_domain_run(tenant_id,run_id) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_open_domain_run_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.run_id IS DISTINCT FROM OLD.run_id
        OR NEW.scope_id IS DISTINCT FROM OLD.scope_id
        OR NEW.request_digest IS DISTINCT FROM OLD.request_digest
        OR NEW.created_at IS DISTINCT FROM OLD.created_at
        OR NEW.version <> OLD.version + 1
        OR EXISTS (
            SELECT 1 FROM jsonb_each(OLD.payload_json) AS old_entry(key,value)
            WHERE NEW.payload_json -> old_entry.key IS DISTINCT FROM old_entry.value
        )
        OR NEW.updated_at::timestamptz < OLD.updated_at::timestamptz
        OR NOT (
            (OLD.state = 'PREPARED' AND NEW.state = 'GENERATED')
            OR (OLD.state = 'GENERATED' AND NEW.state = 'EVIDENCE_APPENDED')
            OR (OLD.state = 'EVIDENCE_APPENDED' AND NEW.state = 'ADMISSION_COMPLETE')
            OR (OLD.state = 'ADMISSION_COMPLETE' AND NEW.state IN ('SCOPE_PLANNED','COMPLETED'))
            OR (OLD.state = 'SCOPE_PLANNED' AND NEW.state = 'SCOPE_COMMITTED')
            OR (OLD.state = 'SCOPE_COMMITTED' AND NEW.state = 'COMPLETED')
        ) THEN
        RAISE EXCEPTION 'LCSE_OPEN_DOMAIN_RUN_IMMUTABLE_OR_TRANSITION_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_open_domain_run_guard
BEFORE UPDATE ON lcse_open_domain_run
FOR EACH ROW EXECUTE FUNCTION lcse_guard_open_domain_run_update();

CREATE OR REPLACE FUNCTION lcse_guard_open_domain_run_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_OPEN_DOMAIN_RUN_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_open_domain_run_event_head_guard
BEFORE UPDATE ON lcse_open_domain_run_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_open_domain_run_event_head_update();

ALTER TABLE lcse_open_domain_run ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_tenant_policy ON lcse_open_domain_run
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_open_domain_run_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_event_head_tenant_policy ON lcse_open_domain_run_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_open_domain_run_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_event_tenant_policy ON lcse_open_domain_run_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
),
    state TEXT NOT NULL CHECK (state IN (
        'PREPARED','GENERATED','EVIDENCE_APPENDED','ADMISSION_COMPLETE',
        'SCOPE_PLANNED','SCOPE_COMMITTED','COMPLETED'
    )),
    version INTEGER NOT NULL CHECK (version >= 1),
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    payload_digest TEXT NOT NULL CHECK (length(payload_digest) = 64),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,run_id)
);

CREATE TABLE lcse_open_domain_run_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_open_domain_run_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    run_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    action TEXT NOT NULL CHECK (action IN ('RUN_PREPARED','RUN_ADVANCED')),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,sequence),
    UNIQUE (tenant_id,run_id,version),
    FOREIGN KEY (tenant_id,run_id)
        REFERENCES lcse_open_domain_run(tenant_id,run_id) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_open_domain_run_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.run_id IS DISTINCT FROM OLD.run_id
        OR NEW.scope_id IS DISTINCT FROM OLD.scope_id
        OR NEW.request_digest IS DISTINCT FROM OLD.request_digest
        OR NEW.created_at IS DISTINCT FROM OLD.created_at
        OR NEW.version <> OLD.version + 1
        OR NOT (NEW.payload_json @> OLD.payload_json)
        OR NEW.updated_at::timestamptz < OLD.updated_at::timestamptz
        OR NOT (
            (OLD.state = 'PREPARED' AND NEW.state = 'GENERATED')
            OR (OLD.state = 'GENERATED' AND NEW.state = 'EVIDENCE_APPENDED')
            OR (OLD.state = 'EVIDENCE_APPENDED' AND NEW.state = 'ADMISSION_COMPLETE')
            OR (OLD.state = 'ADMISSION_COMPLETE' AND NEW.state IN ('SCOPE_PLANNED','COMPLETED'))
            OR (OLD.state = 'SCOPE_PLANNED' AND NEW.state = 'SCOPE_COMMITTED')
            OR (OLD.state = 'SCOPE_COMMITTED' AND NEW.state = 'COMPLETED')
        ) THEN
        RAISE EXCEPTION 'LCSE_OPEN_DOMAIN_RUN_IMMUTABLE_OR_TRANSITION_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_open_domain_run_guard
BEFORE UPDATE ON lcse_open_domain_run
FOR EACH ROW EXECUTE FUNCTION lcse_guard_open_domain_run_update();

CREATE OR REPLACE FUNCTION lcse_guard_open_domain_run_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_OPEN_DOMAIN_RUN_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_open_domain_run_event_head_guard
BEFORE UPDATE ON lcse_open_domain_run_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_open_domain_run_event_head_update();

ALTER TABLE lcse_open_domain_run ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_tenant_policy ON lcse_open_domain_run
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_open_domain_run_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_event_head_tenant_policy ON lcse_open_domain_run_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_open_domain_run_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_event_tenant_policy ON lcse_open_domain_run_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,run_id)
);

CREATE TABLE lcse_open_domain_run_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_open_domain_run_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    run_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    action TEXT NOT NULL CHECK (action IN ('RUN_PREPARED','RUN_ADVANCED')),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,sequence),
    UNIQUE (tenant_id,run_id,version),
    FOREIGN KEY (tenant_id,run_id)
        REFERENCES lcse_open_domain_run(tenant_id,run_id) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_open_domain_run_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.run_id IS DISTINCT FROM OLD.run_id
        OR NEW.scope_id IS DISTINCT FROM OLD.scope_id
        OR NEW.request_digest IS DISTINCT FROM OLD.request_digest
        OR NEW.created_at IS DISTINCT FROM OLD.created_at
        OR NEW.version <> OLD.version + 1
        OR NOT (NEW.payload_json @> OLD.payload_json)
        OR NEW.updated_at::timestamptz < OLD.updated_at::timestamptz
        OR NOT (
            (OLD.state = 'PREPARED' AND NEW.state = 'GENERATED')
            OR (OLD.state = 'GENERATED' AND NEW.state = 'EVIDENCE_APPENDED')
            OR (OLD.state = 'EVIDENCE_APPENDED' AND NEW.state = 'ADMISSION_COMPLETE')
            OR (OLD.state = 'ADMISSION_COMPLETE' AND NEW.state IN ('SCOPE_PLANNED','COMPLETED'))
            OR (OLD.state = 'SCOPE_PLANNED' AND NEW.state = 'SCOPE_COMMITTED')
            OR (OLD.state = 'SCOPE_COMMITTED' AND NEW.state = 'COMPLETED')
        ) THEN
        RAISE EXCEPTION 'LCSE_OPEN_DOMAIN_RUN_IMMUTABLE_OR_TRANSITION_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_open_domain_run_guard
BEFORE UPDATE ON lcse_open_domain_run
FOR EACH ROW EXECUTE FUNCTION lcse_guard_open_domain_run_update();

CREATE OR REPLACE FUNCTION lcse_guard_open_domain_run_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_OPEN_DOMAIN_RUN_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_open_domain_run_event_head_guard
BEFORE UPDATE ON lcse_open_domain_run_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_open_domain_run_event_head_update();

ALTER TABLE lcse_open_domain_run ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_tenant_policy ON lcse_open_domain_run
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_open_domain_run_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_event_head_tenant_policy ON lcse_open_domain_run_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_open_domain_run_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_event_tenant_policy ON lcse_open_domain_run_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
),
    state TEXT NOT NULL CHECK (state IN (
        'PREPARED','GENERATED','EVIDENCE_APPENDED','ADMISSION_COMPLETE',
        'SCOPE_PLANNED','SCOPE_COMMITTED','COMPLETED'
    )),
    version INTEGER NOT NULL CHECK (version >= 1),
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    payload_digest TEXT NOT NULL CHECK (length(payload_digest) = 64),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,run_id)
);

CREATE TABLE lcse_open_domain_run_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_open_domain_run_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    run_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    action TEXT NOT NULL CHECK (action IN ('RUN_PREPARED','RUN_ADVANCED')),
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id,sequence),
    UNIQUE (tenant_id,run_id,version),
    FOREIGN KEY (tenant_id,run_id)
        REFERENCES lcse_open_domain_run(tenant_id,run_id) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_open_domain_run_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.run_id IS DISTINCT FROM OLD.run_id
        OR NEW.scope_id IS DISTINCT FROM OLD.scope_id
        OR NEW.request_digest IS DISTINCT FROM OLD.request_digest
        OR NEW.created_at IS DISTINCT FROM OLD.created_at
        OR NEW.version <> OLD.version + 1
        OR NOT (NEW.payload_json @> OLD.payload_json)
        OR NEW.updated_at::timestamptz < OLD.updated_at::timestamptz
        OR NOT (
            (OLD.state = 'PREPARED' AND NEW.state = 'GENERATED')
            OR (OLD.state = 'GENERATED' AND NEW.state = 'EVIDENCE_APPENDED')
            OR (OLD.state = 'EVIDENCE_APPENDED' AND NEW.state = 'ADMISSION_COMPLETE')
            OR (OLD.state = 'ADMISSION_COMPLETE' AND NEW.state IN ('SCOPE_PLANNED','COMPLETED'))
            OR (OLD.state = 'SCOPE_PLANNED' AND NEW.state = 'SCOPE_COMMITTED')
            OR (OLD.state = 'SCOPE_COMMITTED' AND NEW.state = 'COMPLETED')
        ) THEN
        RAISE EXCEPTION 'LCSE_OPEN_DOMAIN_RUN_IMMUTABLE_OR_TRANSITION_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_open_domain_run_guard
BEFORE UPDATE ON lcse_open_domain_run
FOR EACH ROW EXECUTE FUNCTION lcse_guard_open_domain_run_update();

CREATE OR REPLACE FUNCTION lcse_guard_open_domain_run_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_OPEN_DOMAIN_RUN_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_open_domain_run_event_head_guard
BEFORE UPDATE ON lcse_open_domain_run_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_open_domain_run_event_head_update();

ALTER TABLE lcse_open_domain_run ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_tenant_policy ON lcse_open_domain_run
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_open_domain_run_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_event_head_tenant_policy ON lcse_open_domain_run_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_open_domain_run_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_open_domain_run_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_open_domain_run_event_tenant_policy ON lcse_open_domain_run_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
