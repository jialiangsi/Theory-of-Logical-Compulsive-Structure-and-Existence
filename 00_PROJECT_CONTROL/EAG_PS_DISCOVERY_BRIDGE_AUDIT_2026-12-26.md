# EAG-PS semantic predicate proposal bridge audit — 2026-12-26

**Code/test HEAD:** `a496eadb2c2e3c490a5d23e2b52bbb64470d95e2e84ac92fcb1a4ac4db799ae3`
**CI:** [run 51838746558](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51838746558) — Python 3.11/3.12/3.13 each **858 passed / 6 skipped**; PostgreSQL 16 **82 passed**; Alpha Compose PostgreSQL acceptance **82 passed**; compileall and JSON schema checks passed.
**New implementation:** `src/lcse_nextgen/eag_ps_discovery.py`, `src/lcse_nextgen/subprocess_predicate_proposal_provider.py`, `src/lcse_nextgen/postgres_ps_predicate_proposal_batch_store.py`, `src/lcse_nextgen/ps_identity_sources.py`, `src/lcse_nextgen/ps_identity.py`, `src/lcse_nextgen/open_domain.py`, `src/lcse_nextgen/postgres_open_domain_runtime.py`, migrations 052/053.
**Regression tests:** `tests/nextgen/test_eag_ps_discovery.py` (7 compiler tests), `tests/nextgen/test_subprocess_predicate_proposal_provider.py` (9 subprocess resource/validation tests), `tests/nextgen/test_ps_identity.py` (provider/replay plus three transient-search-failure tests), `tests/nextgen/test_open_domain_pipeline.py` (PREPARED same-scope retry), `tests/nextgen/test_postgres_ps_predicate_proposal_batch_store.py` (5 PostgreSQL store tests), and the PostgreSQL three-predicate P_id end-to-end integration test.

## 1. Theory boundary

The formal model distinguishes the bounded identity core `P_id(S | A, Ω, V)` from `P_exec(S,O,C)` and `P_task(S,Goal,C)`. The current EAG-PS finite kernel's candidate grammar is exactly `EXISTS`, `EQ` and `NE` over a declared typed schema and finite constants. Completeness/minimality is valid only inside that frozen grammar, schema, constants, evidence snapshot and resource budget.

Semantic discovery may propose candidates; it may not assert that a predicate is true, necessary, complete or globally minimal. The formal kernel validates type, grammar, anchor, scope, evidence and counterexample boundaries, then evaluates the resulting predicate over the frozen four-valued evidence table.

## 2. New typed proposal boundary

The module defines:
- `EAGPSAnchorV1`: anchor ref, tenant ref, scope ref, precision ref, positive/negative evidence refs, norm refs, context digest and version.
- `PredicateProposalV1`: untrusted proposal with proposal ref, anchor/scope, AST operator/field/type/value, explanatory definition, evidence refs, counterexample refs, generator/version and semantics version.
- `PredicateCardV1`: typed formal card containing the full proposal payload, proposal digest, anchor digest, exact candidate ID, grammar version, provenance, evidence/counterexample refs and card digest.
- `PredicateCardBatchV1`: canonical ordered cards and full Anchor payload bound to tenant, anchor digest, scope and frozen universe digest.
- `EAGPSProposalCompilation`: batch plus CandidateGeneration with a generator manifest bound to the batch digest.

## 3. Validation and fail-closed behavior

The compiler rechecks:
1. The proposal belongs to the exact anchor and scope.
2. Evidence refs are drawn only from the anchor's positive/negative evidence set.
3. Counterexample refs are drawn only from the frozen object universe.
4. The field and field type match the declared schema.
5. EQ/NE values are typed and declared constants; EXISTS carries no value.
6. Candidate IDs are recomputed from the exact formal AST and grammar version.
7. Proposal payload, card, batch and universe are digest-bound.
8. Cards are unique and ordered; all candidates must belong to the exhaustive frozen grammar.

A subset of proposal cards is always `GENERATION_INCOMPLETE`; the P(S) solver can then report only a minimum within generated candidates. The P_id public result now exposes `SEARCH_INCOMPLETE` for that bounded result; it cannot report non-definability or a global minimum. Only an exact card set equal to the complete frozen finite grammar can be marked `GENERATION_COMPLETE_WITHIN_BOUNDS`.

Formalization is not truth or necessity proof. The separate EAG-PS four-valued evaluation and independent certificate checker still determine whether the predicate covers the target and distinguishes non-target objects. UNKNOWN and CONFLICT remain non-PASS and are not coerced to FALSE.

## 4. Regression coverage

The compiler suite's seven tests verify:
- A proposal subset remains GENERATION_INCOMPLETE and its solver result is only minimum-within-generated-candidates.
- Exact coverage of the frozen grammar can be independently certified within that grammar.
- Anchor/scope mismatch, evidence outside anchor and counterexamples outside universe are rejected.
- Undeclared constants and field-type mismatch are rejected.
- Candidate AST substitution is rejected even after rehashing.
- A forged card cannot move evidence refs outside the anchor or counterexamples outside the universe by recomputing its digests.
- UNKNOWN and CONFLICT evidence are preserved by the solver.

The P_id integration suite additionally verifies that:
- Proposal generator/version must match the signed P_id target contract.
- The resolver stores the full tenant-bound Anchor and exact proposal batch before projection.
- The P_id projector and independent receipt verifier reconstruct the same generation from the persisted batch digest.
- The provider is not required during later verification when the exact batch is available.
- PostgreSQL RLS, unique anchor key, append-only event chain, idempotent readback and runtime non-owner grants are enforced.
- The PostgreSQL OpenDomain P_id E2E uses a deterministic test provider, persists the batch, verifies the receipt with the provider disabled, and recovers the durable run.

## 5. Remaining work — U21 is partial; U22 retry semantics are bounded

This is an integrated bounded proposal-to-P_id replay path, not a complete semantic discovery service or a completed general P(S) runtime.

Implemented since the first bridge audit:
- `SubprocessPredicateProposalProvider` applies CPU, address-space, file, process, input/output and wall-clock limits, strict JSON, a clean allowlisted environment and process-group termination. Nine adapter tests pass.
- Subprocess execution failures before a batch is persisted map to P_id `INCONCLUSIVE` with `PSStatus.SEARCH_INCOMPLETE`; they are not misreported as evidence that the target identity is false.
- OpenDomain surfaces `IDENTITY_SEARCH_INCOMPLETE_RETRYABLE` and leaves the durable run journal in `PREPARED`, so the exact same frozen request/scope can be retried. A persisted partial proposal batch instead returns `BOUNDED_ONLY/SEARCH_INCOMPLETE` and is not silently overwritten.

Still open:
- The subprocess adapter is not wired behind an approved, trusted, versioned production semantic-provider registry/configuration. The PostgreSQL E2E still uses a deterministic test provider.
- Explicit partial-batch refresh/supersession is not implemented. The current anchor lookup expects a unique batch; multiple batch digests for one anchor are treated as ambiguous. A refresh design must preserve exact historical replay by digest and avoid silently replacing a batch used by an existing P_id receipt.
- Define cancellation and provider retry/backoff policy for the production adapter; test provider unavailability and resource exhaustion at the application boundary.
- Keep proposal formalization distinct from truth/necessity: only the independent four-valued evidence evaluator and P_id certificate checker can accept a predicate within the declared finite grammar.
- Expand the grammar only with complete type signatures, interpretation rules, normalization/equivalence rules, versioning, cost rules, evidence rules and independent-check rules.
- Add relation/type/state/temporal/evidence atoms only after their semantics and four-valued evidence behavior are formalized.
- Add counterexample-driven candidate refinement and scope-expansion reproof without promoting heuristic completeness.
- Compose P_id with P_task/P_exec/R(S_n) without collapsing their distinct roles.
- The current resolver/store/projector integration is local to the declared tenant/scope/precision/evidence/universe and does not establish global open-world closure.

Do not describe U21 or U22 as general P(S) closure, and do not treat this increment as global open-world completeness.
