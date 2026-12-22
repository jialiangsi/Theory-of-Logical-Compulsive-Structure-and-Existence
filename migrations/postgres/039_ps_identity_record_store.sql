-- Immutable tenant-scoped P_id identity records and append-only audit chain.
CREATE TABLE lcse_ps_identity_record (
    tenant_id TEXT NOT NULL CHECK (length(btrim(tenant_id)) > 0),
    receipt_ref TEXT NOT NULL CHECK (
        receipt_ref LIKE 'p-id-receipt-sha256:%'
        AND length(receipt_ref) = length('p-id-receipt-sha256:') + 64
    ),
    scope_digest TEXT NOT NULL CHECK (
        length(scope_digest) = 64 AND scope_digest ~ '^[0-9a-f]+$'
    ),
    target_structure_ref TEXT NOT NULL CHECK (length(btrim(target_structure_ref)) > 0),
    certificate_digest TEXT NOT NULL CHECK (
        length(certificate_digest) = 64 AND certificate_digest ~ '^[0-9a-f]+$'
    ),
    record_digest TEXT NOT NULL CHECK (
        length(record_digest) = 64 AND record_digest ~ '^[0-9a-f]+$'
    ),
    record_json JSONB NOT NULL CHECK (jsonb_typeof(record_json) = 'object'),
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, receipt_ref),
    CHECK (record_json ->> 'tenant_ref' = tenant_id),
    CHECK (record_json -> 'receipt' ->> 'tenant_ref' = tenant_id),
    CHECK (record_json -> 'receipt' ->> 'scope_digest' = scope_digest),
    CHECK (record_json -> 'receipt' ->> 'target_structure_ref' = target_structure_ref),
    CHECK (COALESCE(length(btrim(record_json -> 'receipt' ->> 'identity_contract_ref')), 0) > 0),
    CHECK (record_json -> 'receipt' ->> 'candidate_language_complete' IN ('true','false')),
    CHECK (record_json -> 'receipt' ->> 'certificate_digest' = certificate_digest),
    CHECK (record_json ->> 'projection_digest' IS NOT NULL),
    CHECK (octet_length(record_json::text) <= 35651584)
);

CREATE TABLE lcse_ps_identity_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT '',
    CHECK (
        (last_sequence = 0 AND last_hash = '')
        OR (last_sequence > 0 AND length(last_hash) = 64 AND last_hash ~ '^[0-9a-f]+$')
    )
);

CREATE TABLE lcse_ps_identity_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    receipt_ref TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'P_ID_IDENTITY_RECORD_STORED'),
    previous_hash TEXT NOT NULL CHECK (
        previous_hash = '' OR (length(previous_hash) = 64 AND previous_hash ~ '^[0-9a-f]+$')
    ),
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]+$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, receipt_ref),
    FOREIGN KEY (tenant_id, receipt_ref)
        REFERENCES lcse_ps_identity_record(tenant_id, receipt_ref)
        ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_ps_identity_record_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_P_IDENTITY_RECORD_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_ps_identity_record_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_ps_identity_record
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ps_identity_record_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_ps_identity_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_P_IDENTITY_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_ps_identity_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_ps_identity_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ps_identity_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_ps_identity_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_P_IDENTITY_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_ps_identity_event_head_guard
BEFORE UPDATE ON lcse_ps_identity_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ps_identity_event_head_update();

ALTER TABLE lcse_ps_identity_record ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ps_identity_record FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ps_identity_record_tenant_policy
ON lcse_ps_identity_record
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_ps_identity_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ps_identity_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ps_identity_event_head_tenant_policy
ON lcse_ps_identity_event_head
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_ps_identity_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ps_identity_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ps_identity_event_tenant_policy
ON lcse_ps_identity_event
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
