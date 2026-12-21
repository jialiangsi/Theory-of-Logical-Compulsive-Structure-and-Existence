-- Least-privilege runtime role and grants.
-- Apply as the migration owner after migrations 001 and 002.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lcse_runtime') THEN
        CREATE ROLE lcse_runtime NOLOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT;
    END IF;
END
$$;

ALTER ROLE lcse_runtime NOLOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT;

DO $$
DECLARE
    schema_name TEXT := current_schema();
BEGIN
    EXECUTE format('GRANT USAGE ON SCHEMA %I TO lcse_runtime', schema_name);
END
$$;

REVOKE ALL ON TABLE
    lcse_protocol_lifecycle,
    lcse_protocol_transition_event,
    lcse_proof_revalidation_plan,
    lcse_proof_revalidation_proof,
    lcse_proof_revalidation_task,
    lcse_proof_revalidation_receipt,
    lcse_proof_revalidation_event_head,
    lcse_proof_revalidation_event,
    lcse_evidence_claim,
    lcse_evidence_record,
    lcse_evidence_verification_receipt,
    lcse_evidence_revocation,
    lcse_evidence_event_head,
    lcse_evidence_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_protocol_lifecycle TO lcse_runtime;
GRANT UPDATE (version,state,payload_json,updated_at)
    ON TABLE lcse_protocol_lifecycle TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_protocol_transition_event TO lcse_runtime;

GRANT SELECT, INSERT ON TABLE
    lcse_proof_revalidation_plan,
    lcse_proof_revalidation_proof,
    lcse_proof_revalidation_receipt,
    lcse_proof_revalidation_event
TO lcse_runtime;

GRANT SELECT, INSERT ON TABLE
    lcse_proof_revalidation_task,
    lcse_proof_revalidation_event_head
TO lcse_runtime;

GRANT UPDATE (version,status,receipt_digest,outcome_json,outcome_digest,updated_at)
    ON TABLE lcse_proof_revalidation_task TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_proof_revalidation_event_head TO lcse_runtime;

-- Create a login role through the deployment secret manager and grant membership:
-- CREATE ROLE lcse_app LOGIN PASSWORD '<managed-secret>' NOSUPERUSER NOBYPASSRLS;
-- GRANT lcse_runtime TO lcse_app;
-- The runtime login must not own schema objects or inherit migration-owner privileges.


GRANT SELECT, INSERT ON TABLE
    lcse_evidence_claim,
    lcse_evidence_record,
    lcse_evidence_verification_receipt,
    lcse_evidence_revocation,
    lcse_evidence_event
TO lcse_runtime;

GRANT SELECT, INSERT ON TABLE lcse_evidence_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_evidence_event_head TO lcse_runtime;
