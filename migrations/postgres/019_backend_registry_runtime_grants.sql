-- Least-privilege append-only backend capability profile permissions.
REVOKE ALL ON TABLE
    lcse_backend_profile,
    lcse_backend_profile_event_head,
    lcse_backend_profile_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_backend_profile TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_backend_profile_event TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_backend_profile_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_backend_profile_event_head TO lcse_runtime;
