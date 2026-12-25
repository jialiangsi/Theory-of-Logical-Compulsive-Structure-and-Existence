# NGM continuation checkpoint — 2026-12-26

**Checkpoint branch ref:** `research/ngm-handoff-adversarial-2026-12-24`
**Parent code/test HEAD:** `ef6f6859282eaa2356ca04d006e0ad26615bc4cb8cb4110e2825681d28da7051`
**Repository API pushed_at at parent code/test HEAD:** `2026-12-25T18:42:02Z`
**Last green code/test HEAD:** `24fd0d27d3f5316b0e54d05869be2f2367052bec526b6d8efc7d30633d681550`
**Last green CI:** [51830942600](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51830942600) — Python 3.11/3.12/3.13 each 844 passed / 6 skipped; PostgreSQL 16 82 passed; Docker Compose Alpha PostgreSQL acceptance 82 passed; compileall/JSON checks passed.
**Code-level correction:** `OpenDomainProtocolApplicationService` now fails closed unless relation_value is `NOT_REQUIRED` or `TRUE`; regression tests reject FALSE/UNKNOWN/CONFLICT/INCONCLUSIVE before SIR or protocol handoff. Audit: [OPEN_DOMAIN_PROTOCOL_RELATION_GATE_AUDIT_2026-12-26.md](OPEN_DOMAIN_PROTOCOL_RELATION_GATE_AUDIT_2026-12-26.md).
**New U21 increment:** EAG-PS now has a tenant-bound full Anchor/PredicateCardBatch persisted by the immutable PostgreSQL store (migrations 052/053), integrated with EvidenceBackedPSReductionSourceResolver, P_id projector and independent receipt replay. Proposal generator/version is checked against the signed P_id target contract; exact batches replay by digest/unique anchor even when the proposal provider is offline. PostgreSQL runtime wiring validates the same tenant and connection context. A deterministic-provider P_id PostgreSQL E2E covers batch persistence, providerless revalidation and recovery. CI run 51830942600 is green at 844 Python tests/version (6 PG-only skips), 82 PostgreSQL tests and 82 Alpha-container tests. The grammar remains EXISTS/EQ/NE; no production semantic provider or generalized/global P(S) closure is claimed.
This checkpoint file's own commit advances the branch ref; the live ref API and repository `pushed_at` are authoritative on resume.

## 1. Resume discipline

- Continue only on the active branch above and only in the authorized repository.
- Resolve current HEAD from the branch API ref and check repository API `pushed_at`; never use README or saved SHA alone.
- Use [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md) for current verified facts and [NGM_ENGINEERING_UNIT_REGISTRY_V2.md](NGM_ENGINEERING_UNIT_REGISTRY_V2.md) for unit status/dependencies.
- [NGM_CONTINUATION_CHECKPOINT_2026-12-25.md](NGM_CONTINUATION_CHECKPOINT_2026-12-25.md), V1 registry, and 2025-12-25 baseline are superseded historical material.
- Do not repeat completed work units: migration 001–053 audit map, P_id renewal lifecycle, exact historical contract lookup, V6 local attestation schema v3, source/root contract separation, SIR P_ID/P_TASK/P_EXEC typed owner binding, three-axis P_id reproof, and U21's EAG-PS→P_id resolver/projector/PostgreSQL batch-store integration are already implemented and green at the last code/test HEAD.

## 2. Current completed/verified engineering units

1. **P_id bounded identity reduction:** evidence-backed finite candidate language, signed identity records/contracts, approval request/approval and exact historical contract references.
2. **P_id authority renewal:** resumable `IDENTITY_RENEWAL_PENDING → PREPARED` lifecycle and terminal `IDENTITY_BLOCKED`; migration 050.
3. **P_id contract versioning:** multiple immutable target contracts for same scope digest; migration 051.
4. **OpenDomain three-axis scope:** object, semantic and evidence projections with immutable snapshots, ScopeExpansionDelta and reproof for each axis.
5. **Frozen input scope recovery:** input scope snapshot persisted before replay admission and resolved by exact digest; idempotent begin and fail-closed mismatch/missing checks.
6. **SIR P_id/P_task/P_exec:** OpenDomain SIR requires all three, binds P_ID to target, P_TASK to claim/goal and P_EXEC to ThinkGraph operation; SIR→RuleProtocol independently verifies P_ID target and P_EXEC operation binding.
7. **V6 source/root contract separation:** source historical contract and relation-root expanded contract are separate.
8. **Local-proof attestation schema v3:** exact source-task revalidation scope is carried and verified independently from the historical source scope snapshot; old P_id attestations hydrate compatibly.
9. **A/B/C source DAG and PostgreSQL root readback:** source-task subprocess closure, V6 bundle store, coordinator, root subprocess and exact root readback tested. Root stays INCONCLUSIVE while environment-derivation semantics are unformalized.
10. **PostgreSQL OpenDomain application path:** P_id→SIR→RuleProtocol→simulated signed readback/recovery and tenant isolation tested; three scope axes reproofed.
11. **PostgreSQL migrations 001–053:** structural migration audit, RLS/grant/event-chain review, 82 PostgreSQL integration tests, including the new tenant-bound EAG-PS proposal batch store.
12. **Alpha acceptance harness:** Dockerfile/Compose, non-root read-only test runner, PostgreSQL 16; the complete Compose suite passes 82 tests in CI run 51830942600.
13. **EAG-PS P_id integration (U21):** tenant-bound Anchor and full batch persisted with RLS/hash-chain/unique anchor key; source resolver/projector and independent P_id verifier replay exact stored batch; runtime factory verifies DB/tenant wiring; deterministic-provider PostgreSQL E2E is green.

## 3. Important boundaries that remain

- Environment-derivation relation semantics are **NOT FORMALIZED**. Do not upgrade the public root to SATISFIED or treat internal witness tests as formalization.
- The A/B/C V6 PostgreSQL root path and the OpenDomain application→RuleProtocol→readback path are verified separately. One relation-bearing top-level OpenDomainProtocolApplicationService request joining both paths remains open. The protocol handoff boundary now independently rejects all non-PASS relation values before SIR construction.
- The Alpha Compose unit is a PostgreSQL acceptance harness, not a deployed FastAPI service. Its full PostgreSQL suite passes inside the container in CI run 51830942600.
- Test/simulation providers are not production validation/authorization/execution/readback/compensation providers.
- HMAC/reference trust profiles are not production KMS/HSM custody.
- The checker subprocess has resource limits; network namespace/seccomp/filesystem sandboxing remains deployment work.
- Full source-tree line-by-line audit is not complete; audit coverage and remaining modules are recorded in the baseline/registry.
- Production API factory, ingress/TLS, secrets, observability/SLOs, load/soak, backup/restore, DR and signed release provenance remain open.

## 4. Exact next work order

1. Continue U21 by implementing a resource-bounded semantic proposal provider adapter (deadline, output-size, cancellation, retry/partial-result and SEARCH_INCOMPLETE contract) and adversarial provider tests. Do not repeat the already green typed compiler, PostgreSQL batch store or P_id replay integration. Keep EXISTS/EQ/NE frozen until new atom semantics, typing, normalization/equivalence, cost, evidence and independent-check rules are specified.
2. Add one relation-bearing top-level OpenDomainProtocolApplicationService test that uses the existing A/B/C V6 source tasks, Postgres bundle store, coordinator, root subprocess/readback and final gate. Expected final root remains INCONCLUSIVE until semantics are formalized.
3. Continue independent formalization/adversarial falsification of environment-derivation semantics. Keep this as a separate theory/semantic unit; do not mix it with infrastructure test fixes.
4. Complete remaining source audit: RuleProtocol transition/compensation recovery, OIDC/JWKS key lifecycle, plan-level wall-clock deadline enforcement, API graceful lifecycle/error/backpressure, ThinkGraph parallel conflict/termination, packaging/release.
5. Implement real provider interfaces and production trust roots; only then freeze an API-serving Alpha deployment.
6. Production GA remains a later separate gate.

## 5. Canonical engineering references

- [Engineering fact baseline](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md)
- [Engineering unit registry V2](NGM_ENGINEERING_UNIT_REGISTRY_V2.md)
- [PostgreSQL migration audit](POSTGRES_MIGRATION_AUDIT_2026-12-26.md)
- [OpenDomain relation-gate handoff audit](OPEN_DOMAIN_PROTOCOL_RELATION_GATE_AUDIT_2026-12-26.md)
- [EAG-PS proposal bridge audit](EAG_PS_DISCOVERY_BRIDGE_AUDIT_2026-12-26.md)
- [V6 source/root contract separation and schema-v3 attestation](../02_ARCHITECTURE/NGM_V6_SOURCE_TASK_REPLAY_CONTRACT_SEPARATION_V1.md)
- [Alpha PostgreSQL acceptance harness](../../deploy/alpha/README.md)
- [PostgreSQL migration runbook](../../migrations/postgres/README.md)
