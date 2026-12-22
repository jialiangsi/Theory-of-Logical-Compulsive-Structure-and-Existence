-- Immutable tenant-scoped, content-addressed P_id identity target contracts.
CREATE TABLE lcse_ps_identity_target_contract (
    tenant_id TEXT NOT NULL CHECK (length(btrim(tenant_id)) > 0),
    scope_id TEXT NOT NULL CHECK (length(btrim(scope_id)) > 0),
    target_structure_ref TEXT NOT NULL CHECK (length(btrim(target_structure_ref)) > 0),
    contract_ref TEXT NOT NULL CHECK (contract_ref LIKE 'ps-identity-contract-sha256:%'),
    content_digest TEXT NOT NULL CHECK (
        length(content_digest) = 64 AND content_digest ~ '^[0-9a-f]+$'
    ),
    contract_json JSONB NOT NULL CHECK (jsonb_typeof(contract_json) = 'object'),
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, scope_id, target_structure_ref),
    UNIQUE (tenant_id, contract_ref),
    UNIQUE (tenant_id, content_digest),
    CHECK (contract_ref = 'ps-identity-contract-sha256:' || content_digest),
    CHECK (contract_json ->> 'contract_ref' = contract_ref),
    CHECK (contract_json ->> 'content_digest' = content_digest),
    CHECK (contract_json ->> 'tenant_ref' = tenant_id),
    CHECK (contract_json ->> 'scope_id' = scope_id),
    CHECK (contract_json ->> 'target_structure_ref' = target_structure_ref),
    CHECK (octet_length(contract_json::text) <= 131072)
);

CREATE TABLE lcse_ps_identity_target_contract_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT '',
    CHECK (
        (last_sequence = 0 AND last_hash = '')
        OR (last_sequence > 0 AND length(last_hash) = 64 AND last_hash ~ '^[0-9a-f]+$')
    )
);

CREATE TABLE lcse_ps_identity_target_contract_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    contract_ref TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action = 'P_ID_IDENTITY_CONTRACT_STORED'),
    previous_hash TEXT NOT NULL CHECK (
        previous_hash = '' OR (length(previous_hash) = 64 AND previous_hash ~ '^[0-9a-f]+$')
    ),
    event_hash TEXT NOT NULL CHECK (
        length(event_hash) = 64 AND event_hash ~ '^[0-9a-f]+$'
    ),
    payload_json JSONB NOT NULL CHECK (jsonb_typeof(payload_json) = 'object'),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence),
    UNIQUE (tenant_id, contract_ref),
    FOREIGN KEY (tenant_id, contract_ref)
        REFERENCES lcse_ps_identity_target_contract(tenant_id, contract_ref) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_ps_identity_target_contract_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PS_IDENTITY_TARGET_CONTRACT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_ps_identity_target_contract_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_ps_identity_target_contract
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ps_identity_target_contract_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_ps_identity_target_contract_event_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_PS_IDENTITY_TARGET_CONTRACT_EVENT_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_ps_identity_target_contract_event_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_ps_identity_target_contract_event
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ps_identity_target_contract_event_immutable();

CREATE OR REPLACE FUNCTION lcse_guard_ps_identity_target_contract_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_PS_IDENTITY_TARGET_CONTRACT_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_ps_identity_target_contract_event_head_guard
BEFORE UPDATE ON lcse_ps_identity_target_contract_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_ps_identity_target_contract_event_head_update();

ALTER TABLE lcse_ps_identity_target_contract ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ps_identity_target_contract FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ps_identity_target_contract_tenant_policy ON lcse_ps_identity_target_contract
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_ps_identity_target_contract_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ps_identity_target_contract_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ps_identity_target_contract_event_head_tenant_policy ON lcse_ps_identity_target_contract_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_ps_identity_target_contract_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_ps_identity_target_contract_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_ps_identity_target_contract_event_tenant_policy ON lcse_ps_identity_target_contract_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
