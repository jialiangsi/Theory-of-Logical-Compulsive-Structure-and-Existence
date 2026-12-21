-- Tenant-isolated immutable evidence, verification receipts and revocations.
-- Apply as migration owner; runtime role receives only the grants in migration 003.
CREATE TABLE lcse_evidence_claim (
    tenant_id TEXT NOT NULL,
    claim_id TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    record_json JSONB NOT NULL,
    record_digest TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, claim_id)
);

CREATE TABLE lcse_evidence_record (
    tenant_id TEXT NOT NULL,
    evidence_id TEXT NOT NULL,
    claim_id TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    record_json JSONB NOT NULL,
    record_digest TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, evidence_id),
    FOREIGN KEY (tenant_id, claim_id)
        REFERENCES lcse_evidence_claim(tenant_id, claim_id) ON DELETE RESTRICT
);

CREATE TABLE lcse_evidence_verification_receipt (
    tenant_id TEXT NOT NULL,
    evidence_id TEXT NOT NULL,
    receipt_json JSONB NOT NULL,
    receipt_digest TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, evidence_id),
    FOREIGN KEY (tenant_id, evidence_id)
        REFERENCES lcse_evidence_record(tenant_id, evidence_id) ON DELETE RESTRICT
);

CREATE TABLE lcse_evidence_revocation (
    tenant_id TEXT NOT NULL,
    evidence_id TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    revoker_ref TEXT NOT NULL,
    revoked_at TEXT NOT NULL,
    receipt_json JSONB NOT NULL,
    revocation_digest TEXT NOT NULL,
    PRIMARY KEY (tenant_id, evidence_id),
    FOREIGN KEY (tenant_id, evidence_id)
        REFERENCES lcse_evidence_record(tenant_id, evidence_id) ON DELETE RESTRICT
);

CREATE TABLE lcse_evidence_event_head (
    tenant_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    last_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE lcse_evidence_event (
    tenant_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 1),
    action TEXT NOT NULL CHECK (
        action IN ('CLAIM_REGISTERED','EVIDENCE_APPENDED','EVIDENCE_REVOKED')
    ),
    entity_id TEXT NOT NULL,
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sequence)
);

CREATE INDEX ix_lcse_evidence_claim
    ON lcse_evidence_record (tenant_id, claim_id, evidence_id);

CREATE OR REPLACE FUNCTION lcse_guard_evidence_event_head_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.last_sequence <> OLD.last_sequence + 1
        OR NEW.last_hash IS NULL OR NEW.last_hash = OLD.last_hash THEN
        RAISE EXCEPTION 'LCSE_EVIDENCE_EVENT_HEAD_MONOTONICITY_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_evidence_event_head_monotonic_guard
BEFORE UPDATE ON lcse_evidence_event_head
FOR EACH ROW EXECUTE FUNCTION lcse_guard_evidence_event_head_update();

ALTER TABLE lcse_evidence_claim ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_evidence_claim FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_evidence_claim_tenant_policy ON lcse_evidence_claim
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_evidence_record ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_evidence_record FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_evidence_record_tenant_policy ON lcse_evidence_record
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_evidence_verification_receipt ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_evidence_verification_receipt FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_evidence_receipt_tenant_policy ON lcse_evidence_verification_receipt
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_evidence_revocation ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_evidence_revocation FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_evidence_revocation_tenant_policy ON lcse_evidence_revocation
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_evidence_event_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_evidence_event_head FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_evidence_event_head_tenant_policy ON lcse_evidence_event_head
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_evidence_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_evidence_event FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_evidence_event_tenant_policy ON lcse_evidence_event
    USING (tenant_id = current_setting('lcse.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
