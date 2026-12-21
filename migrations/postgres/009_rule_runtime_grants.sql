-- Least-privilege runtime grants for signed rule publication storage.
REVOKE ALL ON TABLE
    lcse_rule_record,
    lcse_rule_event_head,
    lcse_rule_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_rule_record TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_rule_event TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_rule_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_rule_event_head TO lcse_runtime;
