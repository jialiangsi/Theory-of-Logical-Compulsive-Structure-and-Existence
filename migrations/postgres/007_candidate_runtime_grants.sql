-- Least-privilege candidate registry runtime grants, after migration 006.
REVOKE ALL ON TABLE
    lcse_candidate,
    lcse_candidate_event_head,
    lcse_candidate_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_candidate TO lcse_runtime;
GRANT UPDATE (version,state,record_json,record_digest,updated_at)
    ON TABLE lcse_candidate TO lcse_runtime;

GRANT SELECT, INSERT ON TABLE lcse_candidate_event TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_candidate_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_candidate_event_head TO lcse_runtime;
