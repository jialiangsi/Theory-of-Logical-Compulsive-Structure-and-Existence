# OpenDomain relation-gate to protocol handoff audit — 2026-12-26

**Audited code/test HEAD:** `39666b902f9f0271abe6c9fa22c7373900fd3fff003139a2128e902521b02f32`
**CI:** [run 51840185292](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51840185292) — Python 3.11/3.12/3.13 each **858 passed / 6 skipped**; PostgreSQL 16 **82 passed**; Compose Alpha PostgreSQL acceptance **82 passed**; compileall and JSON syntax checks passed.

## 1. Finding and corrective guard

The OpenDomain core computes and persists a separate ecological relation gate. For an ecological relation constraint, the coordinator's valid result is only considered satisfied when the admission decision is `SATISFIED`; while environment-derivation semantics are not formalized, it returns `INCONCLUSIVE` and the OpenDomain result carries `relation_value=UNKNOWN`. Other four-valued relation outcomes such as `FALSE` and `CONFLICT` are likewise non-PASS.

The handoff boundary previously checked candidate admissibility, evidence TRUE, overall status COMPLETED and identity-revalidation flags, but did not check `OpenDomainRunResult.relation_value`. That created a cross-layer fail-open possibility. The guard in `src/lcse_nextgen/open_domain_protocol_application.py` now requires, before candidate lookup or SIR construction:
- `relation_value == NOT_REQUIRED` when no relation gate applies; or
- `relation_value == TRUE` when a relation gate applies and is satisfied.

Every other value is rejected with `OPEN_DOMAIN_PROTOCOL_RELATION_GATE_NOT_SATISFIED`. A retryable P_id search exhaustion is separately surfaced as `OPEN_DOMAIN_PROTOCOL_IDENTITY_SEARCH_INCOMPLETE_RETRYABLE` before candidate lookup.

## 2. Actual end-to-end PostgreSQL integration

The PostgreSQL integration test `test_postgres_ecological_v6_source_dag_root_readback_end_to_end` now composes:
1. The real `create_postgres_open_domain_runtime` composition root and actual `OpenDomainPipeline`.
2. Authenticated `OpenDomainApplicationService` request and frozen relation-bearing scope.
3. P_id identity reduction and compositional proof path.
4. Real `EcologicalRelationAdmissionCoordinator` and PostgreSQL V6 bundle/readback stores.
5. A/B/C source-task subprocess replay and relation-root subprocess/readback.
6. `OpenDomainProtocolApplicationService` final gate.

The relation coordinator returns `INCONCLUSIVE` because environment-derivation semantics are not formalized; the OpenDomain result maps that to four-valued `UNKNOWN`. The protocol handoff rejects before candidate selection, SIR construction or RuleProtocol. The test asserts that SIR builder and handoff are never called.

Candidate generator, evidence provider and formal checker in this integration are deterministic test adapters. The PostgreSQL stores, runtime composition, P_id service, relation coordinator, replay workers and handoff gate are the actual implementations. This closes the bounded integration path, not production provider readiness or generalized P(S).

## 3. Regression coverage

`tests/nextgen/test_open_domain_protocol_application.py` verifies:
- `FALSE`, `UNKNOWN`, `CONFLICT` and `INCONCLUSIVE` are rejected before SIR build/verify and protocol handoff.
- A blocked relation result with no candidates reports the relation-gate failure, not a misleading candidate-selection error.
- `IDENTITY_SEARCH_INCOMPLETE_RETRYABLE` is surfaced before candidate lookup.
- `TRUE` reaches the trusted SIR/handoff path; `NOT_REQUIRED` remains covered.
- Tenant context is unbound after fail-closed returns.

CI at HEAD 39666b9 passes all Python versions, PostgreSQL 16 and the full Compose Alpha acceptance suite.

## 4. Scope and remaining boundaries

This closes U12's bounded relation-bearing OpenDomain application → P_id → A/B/C V6 source DAG → root readback → final handoff-gate integration. It does **not** formalize environment derivation, so the relation root must remain INCONCLUSIVE/UNKNOWN and must not reach SIR/RuleProtocol. It also does not expand the EAG-PS candidate grammar or complete generalized P(S).

Production candidate/evidence/formal providers, trusted provider registry, OS sandbox, KMS/HSM and Alpha API deployment remain separate units.
