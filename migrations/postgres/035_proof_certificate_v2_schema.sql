-- Extend the immutable certificate store to the typed compositional v2 schema.
-- Existing v1 artifacts remain byte-for-byte unchanged and readable.
ALTER TABLE lcse_proof_certificate
    DROP CONSTRAINT lcse_proof_certificate_schema_version_check;

ALTER TABLE lcse_proof_certificate
    ADD CONSTRAINT lcse_proof_certificate_schema_version_check
    CHECK (schema_version IN ('lcse-proof-cert/1', 'lcse-proof-cert/2'));
