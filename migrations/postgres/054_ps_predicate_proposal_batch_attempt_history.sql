-- Preserve immutable EAG-PS proposal attempts for one anchor.
-- Resolution selects a complete attempt first, otherwise the best/latest partial.
-- Exact historical replay remains keyed by (tenant_id,batch_digest).
DROP INDEX IF EXISTS lcse_ps_predicate_proposal_batch_anchor_lookup_idx;

CREATE INDEX lcse_ps_predicate_proposal_batch_anchor_lookup_idx
ON lcse_ps_predicate_proposal_batch
    (tenant_id,anchor_digest,scope_ref,universe_digest,created_at DESC,batch_digest DESC);
