-- Immutable tenant-scoped ecological relation proof artifacts and append-only audit chain.
CREATE TABLE lcse_ecological_relation_proof_artifact (
    tenant_id TEXT NOT NULL CHECK (length(btrim(tenant_id)) > 0),
    content_digest TEXT NOT NULL CHECK (
        length(content_digest) = 64 AND content_digest ~ '^[0-9a-f]+$'
    ),
    artifact_ref TEXT NOT NULL CHECK (
        artifact_ref LIKE 'ecological-relation-proof-sha256:%'
    ),
    artifact_json JSONB NOT NULL CHECK (jsonb_typeof(artifact_json) = 'object'),
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, content_digest),
    UNIQUE (tenant_id, artifact_ref),
    CHECK (artifact_ref = 'ecological-relation-proof-sha256:' || content_digest),
    CHECK (artifact_json ->> 'artifact_ref' = artifact_ref),
    CHECK (artifact_json ->> 'tenant_ref' = tenant_id),
    CHECK (octet_length(artifact_json::text) <= 524288)
);

CREATE TABLE lcse_ecological_relation_proof_artifact_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT '',
    CHECK (
        (last_sequence = 0 AND last_hash = '')
        OR (last_sequence > 0 AND length(last_hash) = 64 AND last_hash ~ '^[0-9a-f]+$')
    )
);

CREATE TABLE lcse_ecological_relation_proof_artifact_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    artifact_ref TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'ECOLOGICAL_RELATION_ARTIFACT_STORED'),
    previous_hash TEXT NOT NULL CHECK (
        previous_hash = '' OR (length(previous_hash) = 64 AND previous_hash ~ '^[0-9a-f]+$')
    ),
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]+$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, artifact_ref),
    FOREIGN KEY (tenant_id, artifact_ref)
        REFERENCES lcse_ecological_relation_proof_artifact(tenant_id, artifact_ref)
        ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_ecological_relation_proof_artifact_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_ECOLOGICAL_RELATION_PROOF_ARTIFACT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_ecological_relation_proof_artifact_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_ecological_relation_proof_artifact
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ecological_relation_proof_artifact_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_ecological_relation_proof_artifact_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_ECOLOGICAL_RELATION_PROOF_ARTIFACT_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_ecological_relation_proof_artifact_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_ecological_relation_proof_artifact_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ecological_relation_proof_artifact_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_ecological_relation_proof_artifact_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_ECOLOGICAL_RELATION_PROOF_ARTIFACT_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_ecological_relation_proof_artifact_event_head_guard
BEFORE UPDATE ON lcse_ecological_relation_proof_artifact_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ecological_relation_proof_artifact_event_head_update();

ALTER TABLE lcse_ecological_relation_proof_artifact ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ecological_relation_proof_artifact FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ecological_relation_proof_artifact_tenant_policy
ON lcse_ecological_relation_proof_artifact
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_ecological_relation_proof_artifact_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ecological_relation_proof_artifact_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ecological_relation_proof_artifact_event_head_tenant_policy
ON lcse_ecological_relation_proof_artifact_event_head
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_ecological_relation_proof_artifact_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ecological_relation_proof_artifact_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ecological_relation_proof_artifact_event_tenant_policy
ON lcse_ecological_relation_proof_artifact_event
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
