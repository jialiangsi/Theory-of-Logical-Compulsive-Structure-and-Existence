-- Evidence runtime grants. Applied only after migration 004 created the evidence tables.
REVOKE ALL ON TABLE
    lcse_evidence_claim,
    lcse_evidence_record,
    lcse_evidence_verification_receipt,
    lcse_evidence_revocation,
    lcse_evidence_event_head,
    lcse_evidence_event
FROM PUBLIC;

GRANT SELECT, INSERT ON TABLE
    lcse_evidence_claim,
    lcse_evidence_record,
    lcse_evidence_verification_receipt,
    lcse_evidence_revocation,
    lcse_evidence_event
TO lcse_runtime;

GRANT SELECT, INSERT ON TABLE lcse_evidence_event_head TO lcse_runtime;
GRANT UPDATE (last_sequence,last_hash)
    ON TABLE lcse_evidence_event_head TO lcse_runtime;
