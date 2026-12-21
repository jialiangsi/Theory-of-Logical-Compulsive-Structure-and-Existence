-- Least-privilege runtime grants for signed planning contexts.
REVOKE ALL ON TABLE
    lcse_plan_context_definition,
    lcse_plan_context_event_head,
    lcse_plan_context_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_plan_context_definition TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_plan_context_event TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_plan_context_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_plan_context_event_head TO lcse_runtime;
