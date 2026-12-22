-- Bind ecological artifact v3 proof-reference nodes to an exact scope snapshot.
ALTER TABLE lcse_ecological_relation_proof_artifact
ADD CONSTRAINT lcse_ecological_relation_proof_artifact_v3_scope_digest_check
CHECK (
    artifact_json ->> 'schema_version' <> 'lcse-ecological-relation-proof/3'
    OR (
        length(artifact_json ->> 'scope_snapshot_digest') = 64
        AND artifact_json ->> 'scope_snapshot_digest' ~ '^[0-9a-f]+$'
    )
);
