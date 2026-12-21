-- Least-privilege runtime grants for tenant-local scope and proof lineage.
REVOKE ALL ON TABLE
    lcse_local_scope_version,
    lcse_local_scope_head,
    lcse_local_proof_record,
    lcse_local_proof_impact,
    lcse_local_scope_event_head,
    lcse_local_scope_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_local_scope_version TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_local_scope_head TO lcse_runtime;
GRANT UPDATE (current_version,current_scope_digest)
    ON TABLE lcse_local_scope_head TO lcse_runtime;

GRANT SELECT, INSERT ON TABLE
    lcse_local_proof_record,
    lcse_local_proof_impact,
    lcse_local_scope_event
TO lcse_runtime;

GRANT SELECT, INSERT ON TABLE lcse_local_scope_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_local_scope_event_head TO lcse_runtime;
