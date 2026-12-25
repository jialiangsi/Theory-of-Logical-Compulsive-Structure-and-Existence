-- Durable, recoverable wait for independent P_id contract authority approval.
-- 048/049 are already assigned to V6 replay bundle storage and runtime grants.
BEGIN;

ALTER TABLE lcse_open_domain_run
    DROP CONSTRAINT IF EXISTS lcse_open_domain_run_state_check;

ALTER TABLE lcse_open_domain_run
    ADD CONSTRAINT lcse_open_domain_run_state_check
    CHECK (state IN (
        'PREPARED','GENERATED','EVIDENCE_PREPARED','EVIDENCE_APPENDED',
        'ADMISSION_COMPLETE','SCOPE_PLANNED','SCOPE_COMMITTED',
        'REVALIDATION_ENQUEUED','COMPLETED','IDENTITY_BLOCKED',
        'IDENTITY_RENEWAL_PENDING'
    ));

CREATE OR REPLACE FUNCTION lcse_guard_open_domain_run_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
        OR NEW.run_id IS DISTINCT FROM OLD.run_id
        OR NEW.scope_id IS DISTINCT FROM OLD.scope_id
        OR NEW.request_digest IS DISTINCT FROM OLD.request_digest
        OR NEW.created_at IS DISTINCT FROM OLD.created_at
        OR NEW.version <> OLD.version + 1
        OR EXISTS (
            SELECT 1 FROM jsonb_each(OLD.payload_json) AS old_entry(key,value)
            WHERE NEW.payload_json -> old_entry.key IS DISTINCT FROM old_entry.value
        )
        OR (NEW.payload_json IS DISTINCT FROM OLD.payload_json
            AND NEW.payload_digest = OLD.payload_digest)
        OR NEW.updated_at::timestamptz < OLD.updated_at::timestamptz
        OR NOT (
            (OLD.state = 'PREPARED' AND NEW.state IN (
                'GENERATED','IDENTITY_BLOCKED','IDENTITY_RENEWAL_PENDING'
            ))
            OR (OLD.state = 'IDENTITY_RENEWAL_PENDING' AND NEW.state = 'PREPARED')
            OR (OLD.state = 'GENERATED' AND NEW.state = 'EVIDENCE_PREPARED')
            OR (OLD.state = 'EVIDENCE_PREPARED' AND NEW.state = 'EVIDENCE_APPENDED')
            OR (OLD.state = 'EVIDENCE_APPENDED' AND NEW.state = 'ADMISSION_COMPLETE')
            OR (OLD.state = 'ADMISSION_COMPLETE' AND NEW.state IN ('SCOPE_PLANNED','COMPLETED'))
            OR (OLD.state = 'SCOPE_PLANNED' AND NEW.state = 'SCOPE_COMMITTED')
            OR (OLD.state = 'SCOPE_COMMITTED' AND NEW.state IN ('REVALIDATION_ENQUEUED','COMPLETED'))
            OR (OLD.state = 'REVALIDATION_ENQUEUED' AND NEW.state = 'COMPLETED')
        ) THEN
        RAISE EXCEPTION 'LCSE_OPEN_DOMAIN_RUN_IMMUTABLE_OR_TRANSITION_VIOLATION'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

COMMIT;
