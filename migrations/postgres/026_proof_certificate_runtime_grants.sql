-- Least-privilege runtime access to immutable proof certificates.
REVOKE ALL ON TABLE
    lcse_proof_certificate,
    lcse_proof_certificate_event_head,
    lcse_proof_certificate_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE lcse_proof_certificate TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_proof_certificate_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_proof_certificate_event_head TO lcse_runtime;
GRANT SELECT, INSERT ON TABLE lcse_proof_certificate_event TO lcse_runtime;
