-- Permit append-only P_id target-contract versions for the same tenant/scope/target.
-- Each contract is bound to one exact frozen identity-scope digest.
BEGIN;

ALTER TABLE lcse_ps_identity_target_contract
    ADD COLUMN scope_digest TEXT
    GENERATED ALWAYS AS (contract_json ->> 'scope_digest') STORED;

ALTER TABLE lcse_ps_identity_target_contract
    DROP CONSTRAINT lcse_ps_identity_target_contract_pkey;

ALTER TABLE lcse_ps_identity_target_contract
    ADD CONSTRAINT lcse_ps_identity_target_contract_scope_digest_check
    CHECK (scope_digest ~ '^[0-9a-f]{64}$');

ALTER TABLE lcse_ps_identity_target_contract
    ADD CONSTRAINT lcse_ps_identity_target_contract_pkey
    PRIMARY KEY (tenant_id, scope_id, target_structure_ref, scope_digest);

COMMENT ON COLUMN lcse_ps_identity_target_contract.scope_digest IS
    'Generated immutable version key derived from the signed contract JSON scope_digest.';

COMMIT;
