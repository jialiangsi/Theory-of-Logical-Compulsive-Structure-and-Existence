-- Least-privilege runtime access to immutable V6 proof replay bundles.
REVOKE ALL ON TABLE
    lcse_proof_replay_input_bundle,
    lcse_proof_replay_input_bundle_event_head,
    lcse_proof_replay_input_bundle_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_proof_replay_input_bundle TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_proof_replay_input_bundle_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_proof_replay_input_bundle_event_head TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_proof_replay_input_bundle_event TO lcse_runtime;
