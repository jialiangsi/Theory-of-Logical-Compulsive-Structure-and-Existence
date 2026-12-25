# NGM continuation checkpoint — 2026-12-26

**Active branch:** `research/ngm-handoff-adversarial-2026-12-24`
**Last green code/test HEAD:** `0223390ee7fa199bf23b265e185af24fc9c813a86ef1616094dbbe7f83ef6a88`
**CI:** [51835761328](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51835761328) — fully green: Python 3.11/3.12/3.13 each 853 passed / 6 skipped; PostgreSQL 16 82 passed; Alpha Compose acceptance container 82 passed; compileall and JSON syntax checks passed.
**Repository API pushed_at observed with this code HEAD:** `2026-12-25T19:21:59Z` (documentation commits move pushed_at; refresh live API and branch ref before every resume).
**Most recent code fix:** `0223390` changed the subprocess parser from a nonexistent `PredicateProposalV1.validate()` call to the actual `validate_shape()` API. The two regression tests now pass; no assertions were weakened.
**Current baseline:** [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md)
**Unit registry:** [NGM_ENGINEERING_UNIT_REGISTRY_V2.md](NGM_ENGINEERING_UNIT_REGISTRY_V2.md)

## 1. Resume rules
- Resolve the current branch ref, repository API `pushed_at`, commit ancestry and newest Actions runs before relying on any saved SHA.
- Continue only in this repository and active branch.
- Completed units below must not be reimplemented. Verify only if new code changes their interfaces.
- Current code HEAD is 0223390. Documentation commits after it do not change that code/test baseline; live ref may be newer because of docs-only commits.
- Do not call this a complete line-by-line audit of every source file.

## 2. Completed and evidenced units (do not repeat)
- U02 P_id bounded evidence-backed identity reduction, signed receipt and target contracts, approval and exact historical contract lookup.
- U05 three-axis object/semantic/evidence scope reproof; U06 durable frozen input scope and resumable P_id authority renewal.
- U10 V6 source historical contract/root expanded contract separation and local-proof attestation schema v3.
- U11 migrations 001–053 structural audit, tenant RLS/FORCE RLS, runtime grants, immutable records and event-chain checks.
- U13 SIR P_ID/P_TASK/P_EXEC typed separation and owner bindings.
- U17 resource-bounded checker subprocess; EAG-PS proposal subprocess adapter is also now implemented/tested, but OS sandbox remains open.
- U19 Alpha PostgreSQL Compose acceptance harness: full 82-test suite passed inside the non-root read-only acceptance container. This is not an API deployment.
- U21 bounded EAG-PS proposal bridge: typed Anchor/Proposal/Card/Batch compiler; exact frozen grammar/schema/constants/evidence/universe checks; tenant-bound immutable PostgreSQL batch store (migrations 052/053); P_id resolver/projector/independent replay uses exact persisted batch even with provider offline; deterministic-provider PostgreSQL P_id E2E.
- Relation gate to protocol handoff now fails closed: only NOT_REQUIRED or TRUE reaches SIR/RuleProtocol; FALSE/UNKNOWN/CONFLICT/INCONCLUSIVE are rejected before SIR build.
- A/B/C V6 source-task subprocess closure, PostgreSQL bundle store, relation root subprocess and exact root readback are implemented and tested separately from the top-level OpenDomain application flow.

## 3. Exact boundaries (not completed)
- General P(S) is not complete. EAG-PS is limited to EXISTS/EQ/NE over a frozen typed schema/constants, finite object universe, evidence snapshot and resource budget. Completeness/minimality are only within that declared grammar.
- The POSIX `SubprocessPredicateProposalProvider` enforces CPU, address-space, file, process, input/output and wall-clock limits; strict JSON, allowlisted environment and process-group termination. It is not yet wired behind an approved production semantic-provider configuration and has no retry/partial-result/SEARCH_INCOMPLETE contract. No OS-level network/seccomp/filesystem isolation.
- Environment-derivation relation semantics remain NOT FORMALIZED; public relation root remains INCONCLUSIVE, not SATISFIED.
- The OpenDomain application→SIR/RuleProtocol→PostgreSQL readback path and A/B/C→root readback path are verified separately. One relation-bearing top-level OpenDomainProtocolApplicationService request joining them remains open.
- Alpha is only a PostgreSQL acceptance harness with test/simulation adapters. No real provider/API service deployment, production KMS/HSM, TLS ingress, operational SLO/DR or signed production release.
- Full source tree has not been audited line by line. At code HEAD 0223390 the tree has 387 paths (368 blobs), 119 `src/lcse_nextgen` entries, 84 `tests/nextgen` entries and 53 PostgreSQL SQL migrations.

## 4. Next work — precise order
1. Build the single relation-bearing top-level OpenDomainProtocolApplicationService integration test using the existing authenticated app path, PostgreSQL OpenDomain runtime, EAG-PS-backed P_id, relation coordinator, A/B/C V6 source DAG, root subprocess/readback and final relation gate. Expected root remains INCONCLUSIVE while semantics are unformalized. Reuse existing fixtures/helpers; do not duplicate the existing two independent PostgreSQL E2E tests.
2. Continue U21: add a trusted provider configuration/registry around the subprocess adapter, define cancellation, retry, partial-result and SEARCH_INCOMPLETE semantics, and test provider unavailability without promoting incomplete proposals to complete grammar coverage.
3. Formalize and adversarially falsify environment-derivation relation semantics as an independent semantic unit; never infer formalization from internal witness tests.
4. Continue remaining code audit: RuleProtocol state transition/compensation recovery; OIDC/JWKS key lifecycle; plan-level wall-clock enforcement; API startup/shutdown/error/backpressure; ThinkGraph parallel conflict/termination; packaging and release.
5. Only after the combined acceptance path and real provider interfaces are ready, freeze an API-serving Alpha deployment. Production GA remains a separate later gate.

## 5. Canonical unit and evidence documents
- [Fact baseline](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md)
- [Unit registry V2](NGM_ENGINEERING_UNIT_REGISTRY_V2.md)
- [EAG-PS bridge audit](EAG_PS_DISCOVERY_BRIDGE_AUDIT_2026-12-26.md)
- [Relation handoff gate audit](OPEN_DOMAIN_PROTOCOL_RELATION_GATE_AUDIT_2026-12-26.md)
- [PostgreSQL migration audit](POSTGRES_MIGRATION_AUDIT_2026-12-26.md)
- [Alpha acceptance criteria](../02_ARCHITECTURE/NGM_ALPHA_ACCEPTANCE_CRITERIA_V1.md)
- [Alpha Compose harness](../../deploy/alpha/README.md)
