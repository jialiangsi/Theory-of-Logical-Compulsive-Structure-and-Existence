-- Least-privilege runtime access to immutable P_id identity records.
REVOKE ALL ON TABLE
    lcse_ps_identity_record,
    lcse_ps_identity_event_head,
    lcse_ps_identity_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_ps_identity_record TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_ps_identity_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_ps_identity_event_head TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_ps_identity_event TO lcse_runtime;
