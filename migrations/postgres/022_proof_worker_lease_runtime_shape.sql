-- Enforce lease time ordering and non-empty owner identity on INSERT as well as UPDATE.
ALTER TABLE lcse_proof_revalidation_lease
ADD CONSTRAINT lcse_proof_revalidation_lease_runtime_shape_ck
CHECK (
    length(btrim(owner_id)) > 0
    AND lease_expires_at::timestamptz > heartbeat_at::timestamptz
);
