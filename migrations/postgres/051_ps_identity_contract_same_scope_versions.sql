-- Allow immutable P_id contract versions to share a local scope digest when
-- their source evidence snapshot (or other signed contract terms) differs.
-- Exact historical proofs are resolved by contract_ref; current lookup remains
-- scoped and chooses the newest valid contract for that scope.
BEGIN;

ALTER TABLE lcse_ps_identity_target_contract
    DROP CONSTRAINT lcse_ps_identity_target_contract_pkey;

ALTER TABLE lcse_ps_identity_target_contract
    ADD CONSTRAINT lcse_ps_identity_target_contract_pkey
    PRIMARY KEY (
        tenant_id, scope_id, target_structure_ref, scope_digest, contract_ref
    );

CREATE INDEX lcse_ps_identity_target_contract_scope_versions_idx
    ON lcse_ps_identity_target_contract (
        tenant_id, scope_id, target_structure_ref, scope_digest, created_at DESC
    );

COMMENT ON CONSTRAINT lcse_ps_identity_target_contract_pkey
    ON lcse_ps_identity_target_contract IS
    'Append-only contract versions keyed by exact immutable contract reference within a frozen identity scope.';

COMMIT;
