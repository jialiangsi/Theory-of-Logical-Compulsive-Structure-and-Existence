-- Require the explicit typed proof-reference DAG bindings for ecological artifact v3.
-- Existing v2 artifacts remain immutable and readable for audit; they cannot satisfy
-- the v3 admission gate.
ALTER TABLE lcse_ecological_relation_proof_artifact
ADD CONSTRAINT lcse_ecological_relation_proof_artifact_v3_proof_refs_check
CHECK (
    artifact_json ->> 'schema_version' <> 'lcse-ecological-relation-proof/3'
    OR (
        jsonb_typeof(artifact_json -> 'proof_reference_bindings') = 'array'
        AND jsonb_typeof(artifact_json -> 'required_proof_refs') = 'array'
    )
);
