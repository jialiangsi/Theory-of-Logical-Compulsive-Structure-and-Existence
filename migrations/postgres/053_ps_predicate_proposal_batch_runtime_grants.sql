-- Least-privilege runtime access to immutable EAG-PS proposal batches.
REVOKE ALL ON TABLE
    lcse_ps_predicate_proposal_batch,
    lcse_ps_predicate_proposal_batch_event_head,
    lcse_ps_predicate_proposal_batch_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_ps_predicate_proposal_batch TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_ps_predicate_proposal_batch_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_ps_predicate_proposal_batch_event_head TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_ps_predicate_proposal_batch_event TO lcse_runtime;
