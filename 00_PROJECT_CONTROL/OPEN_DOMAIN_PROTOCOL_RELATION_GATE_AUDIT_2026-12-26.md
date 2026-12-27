# OpenDomain relation-gate to protocol handoff audit — 2026-12-26

**Audited code/test HEAD:** `330b5e7fed96f0105329dbed81b6c381105d17b33b698c4c0456bf34e0d3d3eb`
**CI:** [run 51841866906](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51841866906) — Python 3.11/3.12/3.13 each **863 passed / 6 skipped**; PostgreSQL 16 **82 passed**; Compose Alpha PostgreSQL acceptance **82 passed**; compileall and JSON syntax checks passed.

## 1. Relation gate status contract

The OpenDomain relation gate is not a four-valued evidence predicate. Its success token is `SATISFIED`, with `NOT_REQUIRED` for requests without a relation gate. The pipeline emits `SATISFIED` only when the ecological admission coordinator returns a satisfied decision. If environment-derivation semantics are not formalized, the coordinator returns `INCONCLUSIVE` and OpenDomain projects that to four-valued `relation_value=UNKNOWN`.

The distinct evidence truth token `TRUE` must **not** be treated as relation-gate success. `OpenDomainProtocolHandoffService` already required `NOT_REQUIRED` or `SATISFIED`; the application-level guard was corrected to use the same contract. The regression suite now explicitly rejects `TRUE` as an invalid/non-PASS relation value.

## 2. Fail-closed handoff guard

The handoff boundary previously checked candidate admissibility, evidence TRUE, overall status COMPLETED and identity-revalidation flags, but did not check `OpenDomainRunResult.relation_value`. That created a cross-layer fail-open possibility. The guard in `src/lcse_nextgen/open_domain_protocol_application.py` now requires, before candidate lookup or SIR construction:
- `relation_value == NOT_REQUIRED` when no relation gate applies; or
- `relation_value == SATISFIED` when a relation gate applies and is satisfied.

Every other value is rejected with `OPEN_DOMAIN_PROTOCOL_RELATION_GATE_NOT_SATISFIED`. Retryable P_id search exhaustion is separately surfaced as `OPEN_DOMAIN_PROTOCOL_IDENTITY_SEARCH_INCOMPLETE_RETRYABLE` before candidate lookup.

## 3. Actual end-to-end PostgreSQL integration

The PostgreSQL integration test `test_postgres_ecological_v6_source_dag_root_readback_end_to_end` composes:
1. The real `create_postgres_open_domain_runtime` composition root and actual `OpenDomainPipeline`.
2. Authenticated `OpenDomainApplicationService` request and frozen relation-bearing scope.
3. P_id identity reduction and compositional proof path.
4. Real `EcologicalRelationAdmissionCoordinator` and PostgreSQL V6 bundle/readback stores.
5. A/B/C source-task subprocess replay and relation-root subprocess/readback.
6. `OpenDomainProtocolApplicationService` final gate.

The relation coordinator returns `INCONCLUSIVE` because environment-derivation semantics are not formalized; the OpenDomain result maps that to `UNKNOWN`. The protocol handoff rejects before candidate selection, SIR construction or RuleProtocol. The test asserts that SIR builder and handoff are never called.

Candidate generator, evidence provider and formal checker in this integration are deterministic test adapters. The PostgreSQL stores, runtime composition, P_id service, relation coordinator, replay workers and handoff gate are the actual implementations. This closes the bounded integration path, not production provider readiness or generalized P(S).

## 4. Protocol handoff API surface (U23)

`create_fastapi_app` now optionally exposes `POST /v1/open-domain/protocol-handoffs` when an `OpenDomainProtocolApplicationService` is supplied. App construction requires:
- The protocol application to wrap the exact same `application.service` instance used by the ordinary OpenDomain route.
- A separate mandatory `protocol_readiness_probe`, composed by deployment code to verify handoff/SIR dependencies.

The route reuses authenticated bearer principal construction and the same bounded request parser. It does not accept caller-authored SIR; it accepts a candidate reference and delegates SIR construction/handoff to the trusted protocol application. Relation-gate non-PASS maps to HTTP 409. Retryable identity search incompleteness maps to HTTP 503 with `Retry-After: 1`; tenant quota maps to 429. The route is optional and tested, but no Alpha API service is deployed.

## 5. Regression coverage

`tests/nextgen/test_open_domain_protocol_application.py` verifies:
- `FALSE`, `UNKNOWN`, `CONFLICT`, `INCONCLUSIVE` and the invalid evidence token `TRUE` are rejected before SIR build/verify and protocol handoff.
- `SATISFIED` reaches the trusted SIR/handoff path; `NOT_REQUIRED` remains covered.
- A blocked relation result with no candidates reports the relation-gate failure, not a misleading candidate-selection error.
- `IDENTITY_SEARCH_INCOMPLETE_RETRYABLE` is surfaced before candidate lookup.
- Tenant context is unbound after fail-closed returns.

`tests/nextgen/test_api.py` verifies protocol handoff route binding, relation-gate 409 mapping, retryable SEARCH_INCOMPLETE 503/Retry-After, mandatory protocol readiness, and absence of the route when no protocol application is configured.

## 6. Remaining boundaries

U12's bounded relation-bearing OpenDomain application → P_id → A/B/C V6 source DAG → root readback → final handoff-gate integration is CI verified. This does **not** formalize environment derivation, so the relation root must remain INCONCLUSIVE/UNKNOWN and must not reach SIR/RuleProtocol. It also does not expand the EAG-PS candidate grammar or complete generalized P(S).

The U23 API surface is not a deployment. A production composition root, real OIDC/JWKS configuration, provider registry, TLS ingress, operational observability/SLOs, KMS/HSM, OS sandbox and rollback remain separate Alpha/production units.


## Addendum — live R01 counterfactual audit, 2026-12-27

Live repository check at the end of this increment: branch `research/open-domain-application-closure-2026-12-26`, code HEAD `5de239d035db4be04525c723a52790e4fa671116ea0aee11218927bc6c01ea70`, repository `pushed_at=2026-12-27T02:18:00Z`; CI 52043361419 passed Python 3.11/3.12/3.13, PostgreSQL 16 tenant RLS/store integration, and Alpha Compose/image acceptance.

The private R01 fixture no longer fabricates the target-denial truth table: it recomputes it from a signed counterfactual evidence frame with an explicit false-state source claim and target-bound provenance. The relation semantic helper also handles the real local-proof schema/3 receipt path without requiring a duplicated evidence snapshot in the attestation.

This remains component-level evidence only. The private receipt is synthetic; no actual V6 source task has yet independently replayed a typed counterfactual P_id denial node against the counterfactual evidence bundle. The denial rule is not yet a registered/typed V6 checker operation. Accordingly R01.1-CF-01 remains OPEN/BLOCKING, R01.3 remains PARTIAL, R01 remains PARTIAL and public availability remains DECLARED_NOT_FORMALIZED. Do not promote status based on this increment or repeat the already-accepted R01.2 artifact work.
