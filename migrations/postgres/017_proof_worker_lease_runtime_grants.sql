-- Least-privilege runtime grants for fenced proof-revalidation workers.
REVOKE ALL ON TABLE
    lcse_proof_revalidation_lease,
    lcse_proof_revalidation_lease_event_head,
    lcse_proof_revalidation_lease_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_proof_revalidation_lease TO lcse_runtime;
GRANT UPDATE (owner_id,fencing_token,lease_token_digest,lease_expires_at,heartbeat_at)
    ON TABLE lcse_proof_revalidation_lease TO lcse_runtime;

GRANT SELECT, INSERT ON TABLE
    lcse_proof_revalidation_lease_event_head,
    lcse_proof_revalidation_lease_event
TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_proof_revalidation_lease_event_head TO lcse_runtime;
