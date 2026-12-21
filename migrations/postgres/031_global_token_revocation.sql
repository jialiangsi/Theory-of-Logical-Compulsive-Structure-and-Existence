-- Global issuer/JTI revocation registry. JWT IDs are unique within an issuer;
-- the runtime role can read but cannot insert, mutate or delete revocations.
CREATE TABLE lcse_token_revocation (
    issuer_ref TEXT NOT NULL CHECK (issuer_ref LIKE 'issuer:%'),
    token_id TEXT NOT NULL CHECK (token_id LIKE 'token:%'),
    revoked_at TIMESTAMPTZ NOT NULL,
    revoked_by TEXT NOT NULL CHECK (
        revoked_by LIKE 'issuer:%' OR revoked_by LIKE 'subject:%'
    ),
    reason_ref TEXT NOT NULL CHECK (reason_ref LIKE 'reason:%'),
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (issuer_ref, token_id)
);

CREATE OR REPLACE FUNCTION lcse_guard_token_revocation_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LCSE_TOKEN_REVOCATION_IMMUTABLE'
        USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER lcse_token_revocation_immutable_guard
BEFORE UPDATE OR DELETE ON lcse_token_revocation
FOR EACH ROW EXECUTE FUNCTION lcse_guard_token_revocation_immutable();

REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON lcse_token_revocation FROM lcse_runtime;
GRANT SELECT ON lcse_token_revocation TO lcse_runtime;
