# EAG-PS semantic predicate proposal bridge audit — 2026-12-26

**Code/test HEAD:** `24fd0d27d3f5316b0e54d05869be2f2367052bec526b6d8efc7d30633d681550`
**CI:** [run 51826765319](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51826765319) — Python 3.11/3.12/3.13 each **842 passed / 5 skipped**; PostgreSQL 16 **77 passed**; Alpha Compose PostgreSQL acceptance **77 passed**; compileall and JSON schema checks passed.
**New implementation:** `src/lcse_nextgen/eag_ps_discovery.py`
**Regression tests:** `tests/nextgen/test_eag_ps_discovery.py` (7 tests).

## 1. Theory boundary

The formal model distinguishes the bounded identity core `P_id(S | A, Ω, V)` from `P_exec(S,O,C)` and `P_task(S,Goal,C)`. The current EAG-PS finite kernel's candidate grammar is exactly `EXISTS`, `EQ` and `NE` over a declared typed schema and finite constants. Completeness/minimality is valid only inside that frozen grammar, schema, constants, evidence snapshot and resource budget.

Semantic discovery may propose candidates; it may not assert that a predicate is true, necessary, complete or globally minimal. The formal kernel validates type, grammar, anchor, scope, evidence and counterexample boundaries, then evaluates the resulting predicate over the frozen four-valued evidence table.

## 2. New typed proposal boundary

The module defines:
- `EAGPSAnchorV1`: anchor ref, scope ref, precision ref, positive/negative evidence refs, norm refs, context digest and version.
- `PredicateProposalV1`: untrusted proposal with proposal ref, anchor/scope, AST operator/field/type/value, explanatory definition, evidence refs, counterexample refs, generator/version and semantics version.
- `PredicateCardV1`: typed formal card containing the full proposal payload, proposal digest, anchor digest, exact candidate ID, grammar version, provenance, evidence/counterexample refs and card digest.
- `PredicateCardBatchV1`: canonical ordered cards bound to anchor digest, scope and frozen universe digest.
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

A subset of proposal cards is always `GENERATION_INCOMPLETE`; the P(S) solver can then report only a minimum within generated candidates. It cannot report non-definability or a global minimum. Only an exact card set equal to the complete frozen finite grammar can be marked `GENERATION_COMPLETE_WITHIN_BOUNDS`.

Formalization is not truth or necessity proof. The separate EAG-PS four-valued evaluation and independent certificate checker still determine whether the predicate covers the target and distinguishes non-target objects. UNKNOWN and CONFLICT remain non-PASS and are not coerced to FALSE.

## 4. Regression coverage

Seven tests verify:
- A proposal subset remains GENERATION_INCOMPLETE and its solver result is only minimum-within-generated-candidates.
- Exact coverage of the frozen grammar can be independently certified within that grammar.
- Anchor/scope mismatch, evidence outside anchor and counterexamples outside universe are rejected.
- Undeclared constants and field-type mismatch are rejected.
- Candidate AST substitution is rejected even after rehashing.
- A forged card cannot move evidence refs outside the anchor or counterexamples outside the universe by recomputing its digests.
- UNKNOWN and CONFLICT evidence are preserved by the solver.

## 5. Remaining work — U21 is partial

This is a typed proposal compiler, not a complete semantic discovery service or a completed P(S) runtime. Still open:
- Integrate with `EvidenceBackedPSReductionSourceResolver` and the P_id projector, keeping authority-signed target-contract language/version approval distinct from untrusted proposals.
- Persist the full proposal/card batch in a tenant-scoped durable store and retrieve it by exact digest during independent replay.
- Define a pluggable, resource-bounded predicate proposal provider and its retry/partial-result/search-incomplete contract.
- Expand the grammar only with complete type signatures, interpretation rules, normalization/equivalence rules, versioning, cost rules, evidence rules and independent-check rules.
- Add relation/type/state/temporal/evidence atoms only after their semantics and four-valued evidence behavior are formalized.
- Add counterexample-driven candidate refinement and scope-expansion reproof without promoting heuristic completeness.
- Connect the resulting P_id proof to the existing three-axis OpenDomain lifecycle and authority renewal.

Do not describe U21 as complete, and do not treat this increment as global open-world P(S) closure.
