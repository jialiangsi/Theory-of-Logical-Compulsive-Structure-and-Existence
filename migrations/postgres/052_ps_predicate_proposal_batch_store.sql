-- Tenant-scoped immutable EAG-PS predicate proposal batches and append-only audit chain.
CREATE TABLE lcse_ps_predicate_proposal_batch (
    tenant_id TEXT NOT NULL CHECK (length(btrim(tenant_id)) > 0),
    batch_digest TEXT NOT NULL CHECK (
        length(batch_digest) = 64 AND batch_digest ~ '^[0-9a-f]+$'
    ),
    anchor_digest TEXT NOT NULL CHECK (
        length(anchor_digest) = 64 AND anchor_digest ~ '^[0-9a-f]+$'
    ),
    scope_ref TEXT NOT NULL CHECK (length(btrim(scope_ref)) > 0),
    universe_digest TEXT NOT NULL CHECK (
        length(universe_digest) = 64 AND universe_digest ~ '^[0-9a-f]+$'
    ),
    batch_json JSONB NOT NULL CHECK (jsonb_typeof(batch_json) = 'object'),
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, batch_digest),
    CONSTRAINT lcse_ps_predicate_proposal_batch_payload_check CHECK (
        batch_json ->> 'batch_digest' = batch_digest
        AND batch_json ->> 'tenant_ref' = tenant_id
        AND batch_json ->> 'anchor_digest' = anchor_digest
        AND batch_json ->> 'scope_ref' = scope_ref
        AND batch_json ->> 'universe_digest' = universe_digest
        AND jsonb_typeof(batch_json -> 'anchor') = 'object'
        AND batch_json -> 'anchor' ->> 'tenant_ref' = tenant_id
    ),
    CHECK (octet_length(batch_json::text) <= 8388608)
);

CREATE UNIQUE INDEX lcse_ps_predicate_proposal_batch_anchor_lookup_idx
ON lcse_ps_predicate_proposal_batch
    (tenant_id,anchor_digest,scope_ref,universe_digest,created_at,batch_digest);

CREATE TABLE lcse_ps_predicate_proposal_batch_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT '',
    CHECK (
        (last_sequence = 0 AND last_hash = '')
        OR (last_sequence > 0 AND length(last_hash) = 64 AND last_hash ~ '^[0-9a-f]+$')
    )
);

CREATE TABLE lcse_ps_predicate_proposal_batch_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    batch_digest TEXT NOT NULL CHECK (
        length(batch_digest) = 64 AND batch_digest ~ '^[0-9a-f]+$'
    ),
    action TEXT NOT NULL CHECK (action = 'P_ID_PREDICATE_PROPOSAL_BATCH_STORED'),
    previous_hash TEXT NOT NULL CHECK (
        previous_hash = '' OR (length(previous_hash) = 64 AND previous_hash ~ '^[0-9a-f]+$')
    ),
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]+$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, batch_digest),
    FOREIGN KEY (tenant_id, batch_digest)
        REFERENCES lcse_ps_predicate_proposal_batch(tenant_id, batch_digest)
        ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_ps_predicate_proposal_batch_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PS_PREDICATE_PROPOSAL_BATCH_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_ps_predicate_proposal_batch_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_ps_predicate_proposal_batch
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ps_predicate_proposal_batch_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_ps_predicate_proposal_batch_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PS_PREDICATE_PROPOSAL_BATCH_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_ps_predicate_proposal_batch_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_ps_predicate_proposal_batch_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ps_predicate_proposal_batch_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_ps_predicate_proposal_batch_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'LCSE_PS_PREDICATE_PROPOSAL_BATCH_EVENT_HEAD_IMMUTABLE'
            USING ERRCODE = '23514';
    END IF;
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PS_PREDICATE_PROPOSAL_BATCH_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_ps_predicate_proposal_batch_event_head_guard
BEFORE UPDATE OR DELETE ON lcse_ps_predicate_proposal_batch_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ps_predicate_proposal_batch_event_head_update();

ALTER TABLE lcse_ps_predicate_proposal_batch ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ps_predicate_proposal_batch FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ps_predicate_proposal_batch_tenant_policy
ON lcse_ps_predicate_proposal_batch
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_ps_predicate_proposal_batch_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ps_predicate_proposal_batch_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ps_predicate_proposal_batch_event_head_tenant_policy
ON lcse_ps_predicate_proposal_batch_event_head
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_ps_predicate_proposal_batch_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ps_predicate_proposal_batch_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ps_predicate_proposal_batch_event_tenant_policy
ON lcse_ps_predicate_proposal_batch_event
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
