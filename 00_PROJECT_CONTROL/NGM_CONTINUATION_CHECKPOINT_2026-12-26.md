# NGM continuation checkpoint — 2026-12-26

**Active branch:** `research/ngm-handoff-adversarial-2026-12-24`
**Last green code/test HEAD:** `a496eadb2c2e3c490a5d23e2b52bbb64470d95e2e84ac92fcb1a4ac4db799ae3`
**CI:** [51838746558](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51838746558) — fully green: Python 3.11/3.12/3.13 each 858 passed / 6 skipped; PostgreSQL 16 82 passed; Alpha Compose acceptance container 82 passed; compileall and JSON syntax checks passed.
**Repository API pushed_at observed with this code HEAD:** `2026-12-25T19:47:18Z` (documentation commits move pushed_at; refresh live API and branch ref before every resume).
**Current baseline:** [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md)
**Unit registry:** [NGM_ENGINEERING_UNIT_REGISTRY_V2.md](NGM_ENGINEERING_UNIT_REGISTRY_V2.md)

## 1. Resume rules
- Resolve current branch ref, repository API `pushed_at`, commit ancestry and newest Actions runs before relying on any saved SHA.
- Continue only in this repository and active branch.
- Completed units below must not be reimplemented. Verify only if new code changes their interfaces.
- Code/test HEAD is a496ead. Documentation commits do not alter this code/test baseline; live ref may be newer.
- Do not claim a complete line-by-line audit of every source file.

## 2. Completed and evidenced units (do not repeat)
- U02 P_id bounded evidence-backed identity reduction, signed receipts/contracts, authority approval and exact historical contract lookup.
- U05 three-axis object/semantic/evidence scope reproof; U06 frozen input scope and resumable P_id authority renewal.
- U10 V6 source historical contract/root expanded contract separation and local-proof attestation schema v3.
- U11 PostgreSQL migrations 001–053 structural audit, RLS/FORCE RLS, runtime grants, immutable records and event-chain checks.
- U13 SIR P_ID/P_TASK/P_EXEC typed separation and owner bindings.
- U17 resource-bounded checker and EAG-PS proposal subprocess adapters; OS sandbox remains open.
- U19 Alpha PostgreSQL Compose acceptance harness: full 82-test suite passed inside the non-root read-only acceptance container. This is not an API deployment.
- U21 bounded EAG-PS proposal bridge: typed Anchor/Proposal/Card/Batch compiler; frozen grammar/schema/constants/evidence/universe checks; tenant-bound immutable PostgreSQL batch store (migrations 052/053); P_id resolver/projector/independent replay uses exact persisted batch even with provider offline; deterministic-provider PostgreSQL P_id E2E.
- U22 transient semantic-search failure semantics: subprocess provider execution failures become P_id INCONCLUSIVE/SEARCH_INCOMPLETE; OpenDomain returns IDENTITY_SEARCH_INCOMPLETE_RETRYABLE and leaves durable journal PREPARED so same frozen request/scope can retry. A partial persisted batch remains BOUNDED_ONLY/SEARCH_INCOMPLETE and is not silently overwritten.
- U12 partial integration: the real PostgreSQL A/B/C source DAG/root subprocess/readback and EcologicalRelationAdmissionCoordinator now execute inside the authenticated OpenDomainApplicationService boundary (a thin test pipeline adapter invokes the coordinator); the resulting INCONCLUSIVE relation value is rejected by OpenDomainProtocolApplicationService before candidate lookup, SIR construction or RuleProtocol handoff. The actual production OpenDomainPipeline composition with the same coordinator remains open.
- Relation gate to protocol handoff is fail-closed: only NOT_REQUIRED or TRUE reaches SIR/RuleProtocol; FALSE/UNKNOWN/CONFLICT/INCONCLUSIVE do not.
- A/B/C V6 source-task subprocess closure, PostgreSQL bundle store, relation root subprocess and exact root readback are implemented and tested.

## 3. Exact boundaries (not completed)
- General P(S) is not complete. EAG-PS is limited to EXISTS/EQ/NE over a frozen typed schema/constants, finite object universe, evidence snapshot and resource budget. Completeness/minimality are only within that declared grammar.
- The POSIX `SubprocessPredicateProposalProvider` enforces CPU, address-space, file, process, input/output and wall-clock limits; strict JSON, allowlisted environment and process-group termination. It is not yet wired behind an approved production semantic-provider configuration. No OS-level network/seccomp/filesystem isolation.
- Partial persisted proposal batches are immutable and exact-replayable. The current anchor lookup rejects multiple batches as ambiguous; explicit batch refresh/version/supersession semantics remain open.
- Environment-derivation relation semantics remain NOT FORMALIZED; public relation root remains INCONCLUSIVE, not SATISFIED.
- The OpenDomain application→P_id→SIR/RuleProtocol→PostgreSQL readback path and A/B/C→root readback path are verified separately; U12 now joins the real relation coordinator to the authenticated application/handoff boundary via a thin pipeline adapter. A full actual OpenDomainPipeline→relation coordinator→A/B/C→root→final gate acceptance remains open.
- Alpha is only a PostgreSQL acceptance harness with test/simulation adapters. No real provider/API service deployment, production KMS/HSM, TLS ingress, operational SLO/DR or signed production release.
- Full source tree has not been audited line by line. At code HEAD a496ead the tree has 387 paths (368 blobs), 119 `src/lcse_nextgen` entries, 84 `tests/nextgen` entries and 53 PostgreSQL SQL migrations.

## 4. Next work — precise order
1. Replace the U12 thin test pipeline adapter with the actual OpenDomainPipeline configured against the existing PostgreSQL runtime/stores and the same EcologicalRelationAdmissionCoordinator. Keep the root result INCONCLUSIVE; prove it is rejected before candidate selection/SIR/RuleProtocol.
2. Continue U21/U22: add a trusted versioned provider registry around the subprocess adapter; design explicit partial-batch refresh/supersession without breaking exact historical replay; add cancellation/retry semantics. Keep EXISTS/EQ/NE frozen until new atom semantics, typing, normalization/equivalence, cost, evidence and independent-check rules are specified.
3. Formalize and adversarially falsify environment-derivation relation semantics as a separate semantic unit; never infer formalization from internal witness tests.
4. Complete remaining source audit: RuleProtocol transition/compensation recovery; OIDC/JWKS key lifecycle; plan-level wall-clock enforcement; API startup/shutdown/error/backpressure; ThinkGraph parallel conflict/termination; packaging and release.
5. Only after the actual combined pipeline acceptance path and real provider interfaces are ready, freeze an API-serving Alpha deployment. Production GA remains a separate later gate.

## 5. Canonical unit and evidence documents
- [Fact baseline](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md)
- [Unit registry V2](NGM_ENGINEERING_UNIT_REGISTRY_V2.md)
- [EAG-PS bridge audit](EAG_PS_DISCOVERY_BRIDGE_AUDIT_2026-12-26.md)
- [Relation handoff gate audit](OPEN_DOMAIN_PROTOCOL_RELATION_GATE_AUDIT_2026-12-26.md)
- [PostgreSQL migration audit](POSTGRES_MIGRATION_AUDIT_2026-12-26.md)
- [Alpha acceptance criteria](../02_ARCHITECTURE/NGM_ALPHA_ACCEPTANCE_CRITERIA_V1.md)
- [Alpha Compose harness](../../deploy/alpha/README.md)
