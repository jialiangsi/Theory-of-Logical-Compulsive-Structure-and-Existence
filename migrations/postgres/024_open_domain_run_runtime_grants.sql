-- Least-privilege access for the durable OpenDomain run ledger.
REVOKE ALL ON TABLE
    lcse_open_domain_run,
    lcse_open_domain_run_event_head,
    lcse_open_domain_run_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_open_domain_run TO lcse_runtime;
GRANT UPDATE (state,version,payload_json,payload_digest,updated_at)
    ON TABLE lcse_open_domain_run TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_open_domain_run_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_open_domain_run_event_head TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_open_domain_run_event TO lcse_runtime;
