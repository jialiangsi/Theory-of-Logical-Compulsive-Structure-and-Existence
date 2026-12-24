-- Immutable tenant-scoped V6 replay bundles and append-only audit chain.
CREATE TABLE lcse_proof_replay_input_bundle (
    tenant_id TEXT NOT NULL CHECK (length(btrim(tenant_id)) > 0),
    task_id TEXT NOT NULL CHECK (length(btrim(task_id)) > 0),
    plan_id TEXT NOT NULL CHECK (length(btrim(plan_id)) > 0),
    proof_ref TEXT NOT NULL CHECK (length(btrim(proof_ref)) > 0),
    bundle_digest TEXT NOT NULL CHECK (
        length(bundle_digest) = 64 AND bundle_digest ~ '^[0-9a-f]+$'
    ),
    bundle_json JSONB NOT NULL CHECK (jsonb_typeof(bundle_json) = 'object'),
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, task_id),
    UNIQUE (tenant_id, bundle_digest),
    CONSTRAINT lcse_proof_replay_input_bundle_payload_check CHECK (
        bundle_json ->> 'schema_version' = 'lcse-proof-replay-input/6'
        AND bundle_json ->> 'bundle_digest' = bundle_digest
    ),
    CONSTRAINT lcse_proof_replay_input_bundle_task_check CHECK (
        bundle_json -> 'task' ->> 'task_id' = task_id
        AND bundle_json -> 'plan' ->> 'plan_id' = plan_id
        AND bundle_json -> 'proof' ->> 'proof_ref' = proof_ref
        AND bundle_json -> 'plan' -> 'new_scope' ->> 'tenant_ref' = tenant_id
    ),
    CHECK (octet_length(bundle_json::text) <= 35651584)
);

CREATE TABLE lcse_proof_replay_input_bundle_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT '',
    CHECK (
        (last_sequence = 0 AND last_hash = '')
        OR (last_sequence > 0 AND length(last_hash) = 64 AND last_hash ~ '^[0-9a-f]+$')
    )
);

CREATE TABLE lcse_proof_replay_input_bundle_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    task_id TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'PROOF_REPLAY_BUNDLE_STORED'),
    previous_hash TEXT NOT NULL CHECK (
        previous_hash = '' OR (length(previous_hash) = 64 AND previous_hash ~ '^[0-9a-f]+$')
    ),
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]+$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, task_id),
    FOREIGN KEY (tenant_id, task_id)
        REFERENCES lcse_proof_replay_input_bundle(tenant_id, task_id)
        ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_proof_replay_input_bundle_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_REPLAY_INPUT_BUNDLE_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_replay_input_bundle_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_replay_input_bundle
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_replay_input_bundle_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_replay_input_bundle_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PROOF_REPLAY_INPUT_BUNDLE_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_proof_replay_input_bundle_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_proof_replay_input_bundle_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_replay_input_bundle_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_proof_replay_input_bundle_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PROOF_REPLAY_INPUT_BUNDLE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_proof_replay_input_bundle_event_head_guard
BEFORE UPDATE ON lcse_proof_replay_input_bundle_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_proof_replay_input_bundle_event_head_update();

ALTER TABLE lcse_proof_replay_input_bundle ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_replay_input_bundle FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_replay_input_bundle_tenant_policy
ON lcse_proof_replay_input_bundle
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_replay_input_bundle_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_replay_input_bundle_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_replay_input_bundle_event_head_tenant_policy
ON lcse_proof_replay_input_bundle_event_head
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_proof_replay_input_bundle_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_proof_replay_input_bundle_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_proof_replay_input_bundle_event_tenant_policy
ON lcse_proof_replay_input_bundle_event
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
