# NGM continuation checkpoint — 2026-12-26

**Active branch:** `research/ngm-handoff-adversarial-2026-12-24`
**Last green code/test HEAD:** `330b5e7fed96f0105329dbed81b6c381105d17b33b698c4c0456bf34e0d3d3eb`
**CI:** [51841866906](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51841866906) — fully green: Python 3.11/3.12/3.13 each 863 passed / 6 skipped; PostgreSQL 16 82 passed; Alpha Compose acceptance container 82 passed; compileall and JSON syntax checks passed.
**Repository API pushed_at observed with this code HEAD:** `2026-12-25T20:13:50Z` (documentation commits move pushed_at; refresh live API and branch ref before every resume).
**Current baseline:** [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md)
**Unit registry:** [NGM_ENGINEERING_UNIT_REGISTRY_V2.md](NGM_ENGINEERING_UNIT_REGISTRY_V2.md)

## 1. Resume rules
- Resolve current branch ref, repository API `pushed_at`, commit ancestry and newest Actions runs before relying on any saved SHA.
- Continue only in this repository and active branch.
- Completed units below must not be reimplemented. Verify only if new code changes their interfaces.
- Code/test HEAD is 330b5e7. Documentation commits do not alter this code/test baseline; live ref may be newer.
- Do not claim a complete line-by-line audit of every source file.

## 2. Completed and evidenced units (do not repeat)
- U02 P_id bounded evidence-backed identity reduction, signed receipts/contracts, authority approval and exact historical contract lookup.
- U05 three-axis object/semantic/evidence scope reproof; U06 frozen input scope and resumable P_id authority renewal.
- U10 V6 source historical contract/root expanded target contract separation and local-proof attestation schema v3.
- U11 PostgreSQL migrations 001–053 structural audit, RLS/FORCE RLS, runtime grants, immutable records and event-chain checks.
- U12 full bounded relation-bearing application integration: actual PostgreSQL OpenDomainRuntime/OpenDomainPipeline, authenticated OpenDomainApplicationService, P_id identity reduction, ecological relation coordinator, A/B/C V6 source DAG, root subprocess/readback and OpenDomainProtocolApplicationService handoff gate execute in one request. Root coordinator status remains INCONCLUSIVE (OpenDomain four-valued relation value UNKNOWN); protocol handoff rejects before candidate lookup, SIR and RuleProtocol. Candidate/evidence/formal providers are deterministic test adapters.
- U13 SIR P_ID/P_TASK/P_EXEC typed separation and owner bindings.
- U17 resource-bounded checker and EAG-PS proposal subprocess adapters; OS sandbox remains open.
- U19 Alpha PostgreSQL Compose acceptance harness: full 82-test suite passed inside the non-root read-only acceptance container. This is not an API deployment.
- U21 bounded EAG-PS proposal bridge: typed Anchor/Proposal/Card/Batch compiler; frozen grammar/schema/constants/evidence/universe checks; tenant-bound immutable PostgreSQL batch store (migrations 052/053); P_id resolver/projector/independent replay uses exact persisted batch even with provider offline; deterministic-provider PostgreSQL P_id E2E.
- U22 transient semantic-search failure semantics: subprocess provider execution failures become P_id INCONCLUSIVE/SEARCH_INCOMPLETE; OpenDomain returns IDENTITY_SEARCH_INCOMPLETE_RETRYABLE and leaves durable journal PREPARED so same frozen request/scope can retry. A partial persisted batch remains BOUNDED_ONLY/SEARCH_INCOMPLETE and is not silently overwritten.
- U23 authenticated protocol handoff API: optional `/v1/open-domain/protocol-handoffs`; enforces same underlying OpenDomain application service and a mandatory separate protocol readiness probe; maps relation gate failures to HTTP 409 and retryable SEARCH_INCOMPLETE to HTTP 503 with Retry-After. This is an API surface, not an Alpha deployment.
- Relation gate semantics: only `NOT_REQUIRED` or `SATISFIED` reaches SIR/RuleProtocol. Four-valued evidence `TRUE` is not a relation-gate success token; FALSE/UNKNOWN/CONFLICT/INCONCLUSIVE are rejected.

## 3. Exact boundaries (not completed)
- General P(S) is not complete. EAG-PS is limited to EXISTS/EQ/NE over a frozen typed schema/constants, finite object universe, evidence snapshot and resource budget. Completeness/minimality are only within that declared grammar.
- The POSIX `SubprocessPredicateProposalProvider` enforces CPU, address-space, file, process, input/output and wall-clock limits; strict JSON, allowlisted environment and process-group termination. It is not yet wired behind an approved production semantic-provider configuration. No OS-level network/seccomp/filesystem isolation.
- Partial persisted proposal batches are immutable and exact-replayable. The current anchor lookup rejects multiple batches as ambiguous; explicit batch refresh/version/supersession semantics remain open.
- Environment-derivation relation semantics remain NOT FORMALIZED; public relation root remains INCONCLUSIVE, not SATISFIED.
- U12 proves the bounded runtime composition and fail-closed handoff with real PostgreSQL stores and actual OpenDomainPipeline, but uses deterministic candidate/evidence/formal adapters. It does not prove generalized P(S), semantic completeness outside EXISTS/EQ/NE, or relation SATISFIED.
- U23 API route is optional and injected; no deployment composition root, production OIDC/JWKS config, external provider registry, TLS ingress, observability, SLO/DR or signed production release.
- Alpha is only a PostgreSQL acceptance harness with test/simulation adapters.
- Full source tree has not been audited line by line. At code HEAD 330b5e7 the tree has 387 paths (368 blobs), 119 `src/lcse_nextgen` entries, 84 `tests/nextgen` entries and 53 PostgreSQL SQL migrations.

## 4. Next work — precise order
1. U21/U22: add a trusted, versioned semantic-provider registry around the subprocess adapter; implement partial-batch refresh/version/supersession while preserving exact historical replay; add cancellation/retry policy.
2. Generalize P(S) from the theory's strict semantics: versioned typed atom/term grammar, normalization/equivalence, four-valued evidence semantics, cost/budget model, completeness contract and independent checker before adding new operators. Keep P_id/P_task/P_exec/R(S_n) separate.
3. Independently formalize and adversarially falsify environment-derivation relation semantics; do not upgrade public relation status from INCONCLUSIVE based on infrastructure tests.
4. Alpha API deployment: build a production composition root, real OIDC/JWKS configuration, trusted provider interfaces, graceful lifespan, concurrency/deadline controls, observability, TLS/secrets and rollback. The current Compose harness is acceptance-only.
5. Complete remaining source audit: RuleProtocol transition/compensation recovery; OIDC/JWKS key lifecycle; plan-level wall-clock enforcement; API startup/shutdown/error/backpressure; ThinkGraph parallel conflict/termination; packaging and release.
6. Production GA remains a separate later gate.

## 5. Canonical unit and evidence documents
- [Fact baseline](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md)
- [Unit registry V2](NGM_ENGINEERING_UNIT_REGISTRY_V2.md)
- [EAG-PS bridge audit](EAG_PS_DISCOVERY_BRIDGE_AUDIT_2026-12-26.md)
- [Relation handoff gate audit](OPEN_DOMAIN_PROTOCOL_RELATION_GATE_AUDIT_2026-12-26.md)
- [PostgreSQL migration audit](POSTGRES_MIGRATION_AUDIT_2026-12-26.md)
- [Alpha acceptance criteria](../02_ARCHITECTURE/NGM_ALPHA_ACCEPTANCE_CRITERIA_V1.md)
- [Alpha Compose harness](../../deploy/alpha/README.md)
