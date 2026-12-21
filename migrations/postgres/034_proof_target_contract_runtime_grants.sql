-- Least-privilege runtime access to immutable target contracts.
REVOKE ALL ON TABLE
    lcse_proof_target_contract,
    lcse_proof_target_contract_event_head,
    lcse_proof_target_contract_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_proof_target_contract TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_proof_target_contract_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_proof_target_contract_event_head TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_proof_target_contract_event TO lcse_runtime;
