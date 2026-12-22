-- Least-privilege runtime access to immutable ecological proof artifacts.
REVOKE ALL ON TABLE
    lcse_ecological_relation_proof_artifact,
    lcse_ecological_relation_proof_artifact_event_head,
    lcse_ecological_relation_proof_artifact_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_ecological_relation_proof_artifact TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_ecological_relation_proof_artifact_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_ecological_relation_proof_artifact_event_head TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_ecological_relation_proof_artifact_event TO lcse_runtime;
