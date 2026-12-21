-- Least-privilege runtime grants for signed structural operation definitions.
REVOKE ALL ON TABLE
    lcse_operation_definition,
    lcse_operation_event_head,
    lcse_operation_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_operation_definition TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_operation_event TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_operation_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_operation_event_head TO lcse_runtime;
