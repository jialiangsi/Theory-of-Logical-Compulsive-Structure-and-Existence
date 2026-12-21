-- Immutable tenant-scoped claim/scope grants and append-only revocations.
CREATE TABLE lcse_claim_access_grant (
    tenant_id TEXT NOT NULL CHECK (length(btrim(tenant_id)) > 0),
    grant_id TEXT NOT NULL CHECK (grant_id LIKE 'claim-grant:%'),
    claim_id TEXT NOT NULL CHECK (claim_id LIKE 'claim:%'),
    scope_id TEXT NOT NULL CHECK (scope_id LIKE 'scope:%'),
    subject_ref TEXT NOT NULL CHECK (subject_ref LIKE 'subject:%'),
    action TEXT NOT NULL CHECK (length(btrim(action)) BETWEEN 1 AND 128),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ,
    issuer_ref TEXT NOT NULL CHECK (issuer_ref LIKE 'issuer:%'),
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, grant_id),
    CHECK (valid_until IS NULL OR valid_until > valid_from)
);

CREATE INDEX lcse_claim_access_grant_lookup_idx
ON lcse_claim_access_grant (
    tenant_id, claim_id, scope_id, subject_ref, action, valid_from DESC
);

CREATE TABLE lcse_claim_access_revocation (
    tenant_id TEXT NOT NULL,
    grant_id TEXT NOT NULL,
    revoked_at TIMESTAMPTZ NOT NULL,
    revoked_by TEXT NOT NULL CHECK (revoked_by LIKE 'subject:%' OR revoked_by LIKE 'issuer:%'),
    reason_ref TEXT NOT NULL CHECK (reason_ref LIKE 'reason:%'),
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, grant_id),
    FOREIGN KEY (tenant_id, grant_id)
        REFERENCES lcse_claim_access_grant(tenant_id, grant_id) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION lcse_guard_claim_access_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_CLAIM_ACCESS_RECORD_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_claim_access_grant_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_claim_access_grant
FOR EACH ROW EXECUTE FUNCTION lcse_guard_claim_access_immutable();

CREATE TRIGGER lcse_claim_access_revocation_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_claim_access_revocation
FOR EACH ROW EXECUTE FUNCTION lcse_guard_claim_access_immutable();

ALTER TABLE lcse_claim_access_grant ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_claim_access_grant FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_claim_access_grant_tenant_policy ON lcse_claim_access_grant
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));

ALTER TABLE lcse_claim_access_revocation ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_claim_access_revocation FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_claim_access_revocation_tenant_policy ON lcse_claim_access_revocation
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
