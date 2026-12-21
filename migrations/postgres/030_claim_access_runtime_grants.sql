-- Runtime may only read grants/revocations; administrative identity provisions access.
GRANT SELECT ON lcse_claim_access_grant TO lcse_runtime;
GRANT SELECT ON lcse_claim_access_revocation TO lcse_runtime;
