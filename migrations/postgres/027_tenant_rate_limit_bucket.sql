-- Tenant-isolated atomic token buckets for application-level quotas.
CREATE TABLE lcse_tenant_rate_limit_bucket (
    tenant_id TEXT NOT NULL CHECK (length(btrim(tenant_id)) > 0),
    subject_ref TEXT NOT NULL CHECK (subject_ref LIKE 'subject:%'),
    operation TEXT NOT NULL CHECK (length(btrim(operation)) BETWEEN 1 AND 128),
    policy_version TEXT NOT NULL CHECK (length(btrim(policy_version)) BETWEEN 1 AND 64),
    capacity NUMERIC(20,6) NOT NULL CHECK (capacity > 0),
    refill_per_second NUMERIC(20,6) NOT NULL CHECK (refill_per_second >= 0),
    tokens NUMERIC(20,6) NOT NULL CHECK (tokens >= 0 AND tokens <= capacity),
    last_refill_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, subject_ref, operation)
);

CREATE OR REPLACE FUNCTION lcse_guard_tenant_rate_limit_bucket()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.subject_ref IS DISTINCT FROM OLD.subject_ref
        OR NEW.operation IS DISTINCT FROM OLD.operation THEN
        RAISE EXCEPTION 'LCSE_TENANT_RATE_LIMIT_BUCKET_IDENTITY_IMMUTABLE'
            USING ERRCODE = '23514';
    END IF;
    IF NEW.last_refill_at < OLD.last_refill_at THEN
        RAISE EXCEPTION 'LCSE_TENANT_RATE_LIMIT_CLOCK_REGRESSION'
            USING ERRCODE = '23514';
    END IF;
    IF NEW.tokens < 0 OR NEW.tokens > NEW.capacity
        OR NEW.capacity <= 0 OR NEW.refill_per_second < 0 THEN
        RAISE EXCEPTION 'LCSE_TENANT_RATE_LIMIT_BUCKET_STATE_INVALID'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER lcse_tenant_rate_limit_bucket_guard
BEFORE UPDATE ON lcse_tenant_rate_limit_bucket
FOR EACH ROW EXECUTE FUNCTION lcse_guard_tenant_rate_limit_bucket();

ALTER TABLE lcse_tenant_rate_limit_bucket ENABLE ROW LEVEL SECURITY;
ALTER TABLE lcse_tenant_rate_limit_bucket FORCE ROW LEVEL SECURITY;
CREATE POLICY lcse_tenant_rate_limit_bucket_tenant_policy
ON lcse_tenant_rate_limit_bucket
USING (tenant_id = current_setting('lcse.tenant_id', true))
WITH CHECK (tenant_id = current_setting('lcse.tenant_id', true));
