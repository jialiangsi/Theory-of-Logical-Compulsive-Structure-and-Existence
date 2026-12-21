-- Least-privilege append-only finite rule expression permissions.
REVOKE ALL ON TABLE
    lcse_rule_expression,
    lcse_rule_expression_event_head,
    lcse_rule_expression_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_rule_expression TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_rule_expression_event TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_rule_expression_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_rule_expression_event_head TO lcse_runtime;
