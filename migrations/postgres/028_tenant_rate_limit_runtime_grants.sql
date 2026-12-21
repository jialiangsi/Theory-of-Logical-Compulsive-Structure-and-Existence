-- Least-privilege runtime access: no DELETE and no bucket identity mutation.
GRANT SELECT, INSERT ON lcse_tenant_rate_limit_bucket TO lcse_runtime;
GRANT UPDATE (
    policy_version, capacity, refill_per_second, tokens,
    last_refill_at, updated_at
) ON lcse_tenant_rate_limit_bucket TO lcse_runtime;
