> **SUPERSEDED 2026-12-26:** Use [NGM_ENGINEERING_UNIT_REGISTRY_V2.md](NGM_ENGINEERING_UNIT_REGISTRY_V2.md) for current unit statuses, implementation paths, evidence and final assembly dependencies. This V1 remains historical only.

# NGM Engineering Unit Registry V1

> This registry is the authoritative unit map for engineering continuation and final assembly. It is code-evidence oriented: a unit is not marked complete because a design document says it is complete. Each status requires an implementation path, test evidence, and an explicit acceptance boundary.

## 1. Source-of-truth and refresh protocol

- Repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`.
- Active NGM branch: `research/ngm-handoff-adversarial-2026-12-24`.
- HEAD at registry creation: `5f48572d5803160effb648740abda125140c308d3d54690dfacdf8d568865f50`.
- Repository API `pushed_at`: `2026-12-25T15:56:14Z`.
- Default branch `main` is not the NGM continuation source of truth.
- Latest CI at registry creation: run `51810591857`, pending. Earlier run `51810230826` had Python 3.11/3.12/3.13 passing and PostgreSQL failures in the V6 root closure and protocol candidate selection tests. Do not treat the active HEAD as green until the newest run completes.
- This registry does not claim that every source file has been audited line by line. Audit coverage is recorded separately from implementation status.

### Evidence rules

A unit can advance only when all applicable items are recorded:
1. Exact implementation paths and public interfaces.
2. Positive tests and negative/adversarial tests.
3. Persistence/migration/schema effects, where applicable.
4. Current branch commit and green CI evidence.
5. Updated unit documentation and cross-unit dependency references.

No old README, project-status file, audit note, or saved SHA overrides the live branch ref, commit graph, repository `pushed_at`, current code, and latest CI.

## 2. Engineering units

| Unit | Scope | Status at HEAD 5f48572 | Main implementation | Main evidence / acceptance boundary |
|---|---|---|---|---|
| U00 | Theory and semantic source baseline | DESIGN BASELINE RESTORED | `爱与存在——逻辑迫使性结构存在论 V1.0`; seven-part core essence deconstruction; structure restoration materials | The theory is the semantic source. It is not itself executable proof or runtime acceptance. Preserve the distinction between P(S), P_id, P_task and P_exec. |
| U01 | P(S) structural identity operator | PARTIAL | `src/lcse_nextgen/ps_identity.py`; `src/lcse_nextgen/ps_identity_sources.py`; `src/lcse_nextgen/proof_certificate_v2.py` | P_id has an evidence-backed reducer and proof receipt path. P(S) is broader: structural identity, local identity, and identity-preserving operation layers must be unified without collapsing P(S) into P_id. |
| U02 | P_id evidence-backed identity and authority | IMPLEMENTED BOUNDED PATH; INTEGRATION ACCEPTANCE IN PROGRESS | `src/lcse_nextgen/ps_identity.py`; `src/lcse_nextgen/ps_identity_sources.py`; `src/lcse_nextgen/postgres_ps_identity_contract_store.py` | Includes evidence-backed finite candidate projection, typed identity receipts, signed scope-bound contracts, V1 approval request/approval, independent approval trust root, and immutable approval audit payload. Acceptance requires all Python and PostgreSQL tests green, plus expiry/revocation/version lifecycle audit. |
| U03 | P_task / task-local relation semantics | PARTIAL | `src/lcse_nextgen/ecological_relation_semantics.py`; `src/lcse_nextgen/ecological_relation_admission_coordinator.py` | Source-task and relation-root scopes are separated. Environment derivation semantics remain non-FORMALIZED; public relation evaluation must remain INCONCLUSIVE until formalized and adversarially verified. |
| U04 | P_exec / identity-preserving execution | PARTIAL | `src/lcse_nextgen/open_domain.py`; `src/lcse_nextgen/rule_protocol*`; `src/lcse_nextgen/open_domain_protocol_application.py` | Candidate admission and protocol gating exist. Full external side-effect execution, compensation, and identity-preserving execution proof are not yet accepted as a complete general P_exec layer. |
| U05 | OpenDomain scope and local closure | IMPLEMENTED BOUNDED PATH | `src/lcse_nextgen/open_domain_scope.py`; `src/lcse_nextgen/open_domain.py`; `src/lcse_nextgen/postgres_locality_store.py` | Three-axis object/semantic/evidence scope, finite local closure, expansion delta, immutable scope snapshots and evidence projections. This is local closure, not closure of the entire open world. |
| U06 | OpenDomain durable run journal and recovery | IMPLEMENTED BOUNDED PATH; NEW P_id PENDING STATE INTEGRATION | `src/lcse_nextgen/open_domain.py`; `src/lcse_nextgen/postgres_open_domain_run_store.py`; `src/lcse_nextgen/store_ports.py`; migration `050_open_domain_identity_renewal_pending.sql` | Input scope snapshot is persisted before replay admission; identity approval wait uses `IDENTITY_RENEWAL_PENDING -> PREPARED`. Needs continued crash/restart, expired receipt, concurrent resume and transaction-boundary testing. |
| U07 | Evidence store, projection and revocation | PARTIAL / CORE STORES IMPLEMENTED | `src/lcse_nextgen/evidence_store.py`; `src/lcse_nextgen/postgres_evidence_store.py`; `src/lcse_nextgen/ps_identity_revocation*` | Snapshot and revocation-aware proof inputs exist. Full lifecycle audit across revocation races, retention, tenant isolation and recovery remains open. |
| U08 | Candidate generation, admission and selection | PARTIAL | `src/lcse_nextgen/open_domain.py`; `src/lcse_nextgen/open_domain_protocol_application.py`; `src/lcse_nextgen/ecological_relation_admission_coordinator.py` | Generation is gated by local identity and ecological admission. Candidate uniqueness and idempotent selection need explicit regression coverage; latest PostgreSQL CI still reports a candidate-selection failure. |
| U09 | Ecological relation artifacts and proof semantics | PARTIAL | `src/lcse_nextgen/ecological_relation_artifacts.py`; `src/lcse_nextgen/ecological_relation_semantics.py`; `src/lcse_nextgen/ecological_proof_reference_attestations.py`; `src/lcse_nextgen/ecological_proof_reference_provider.py` | Relation artifacts, source closure and P_id/local-proof attestations exist. Environment derivation is deliberately not formalized. Latest PostgreSQL root closure still reports a P_id attestation binding mismatch. |
| U10 | V6 replay bundle, source/root contract separation and subprocess worker | IMPLEMENTED SOURCE PATH; ROOT E2E ACCEPTANCE OPEN | `src/lcse_nextgen/proof_replay_bundle.py`; `src/lcse_nextgen/proof_checker_worker.py`; `src/lcse_nextgen/checker_executor.py`; `src/lcse_nextgen/finite_rule_compositional_checker.py` | V6 source historical target contract and relation-root expanded target contract are separated. A/B/C subprocess source tests exist. PostgreSQL Bundle Store + admission coordinator + root readback still requires a fully green end-to-end acceptance run. |
| U11 | PostgreSQL durable stores, RLS and migrations | IMPLEMENTED CORE; FULL MIGRATION AUDIT OPEN | `src/lcse_nextgen/postgres_*.py`; `migrations/postgres/001_*.sql` through `050_*.sql` | PostgreSQL 16 CI covers tenant RLS/store integration. Audit still required for every migration's ordering, transactionality, grants, policies, triggers, upgrade/rollback and cross-store atomicity. |
| U12 | Proof/admission coordinator and root readback | PARTIAL | `src/lcse_nextgen/ecological_relation_admission_coordinator.py`; `src/lcse_nextgen/ecological_relation_replay_service.py`; `src/lcse_nextgen/postgres_proof_replay_bundle_store.py` | DAG orchestration, subprocess replay and root readback components exist. Complete crash recovery, idempotency, receipt binding, tenant isolation and all-store transaction semantics remain acceptance gates. |
| U13 | SIR/0.2 schema, lowering and backend projections | PARTIAL | `src/lcse_nextgen/sir*`; `schemas/`; corresponding `tests/nextgen/test_sir*` | Candidate schema/projection/backend interfaces exist. Full semantic-preservation certificate, lowering correctness, backend conformance and cross-backend differential tests remain open. |
| U14 | RuleProtocol governance lifecycle | PARTIAL | `src/lcse_nextgen/rule_protocol*`; `src/lcse_nextgen/postgres_rule*`; migrations | Governance artifacts and stores exist. Full approval/authorization/execution/readback/compensation lifecycle, race handling and recovery are not yet accepted end to end. |
| U15 | ThinkGraph / planning / resource bounds | PARTIAL | `src/lcse_nextgen/think_graph*`; planner/checker components and tests | DAG structure exists. Full resource budget enforcement, termination contracts, parallel execution safety and deterministic replay need audit and adversarial tests. |
| U16 | Authentication, OIDC/JWKS, tenant security and key lifecycle | PARTIAL; SECURITY AUDIT OPEN | `src/lcse_nextgen/*auth*`; `src/lcse_nextgen/*oidc*`; `src/lcse_nextgen/*jwks*` | Authentication components exist. Key rotation, revocation, issuer/audience binding, cache poisoning, tenant confusion and fail-closed behavior require full audit. |
| U17 | Worker isolation and bounded execution | PARTIAL | `src/lcse_nextgen/proof_checker_worker.py`; subprocess/runtime worker modules | Subprocess worker execution exists. OS-level isolation, resource limits, filesystem/network restrictions, timeout enforcement and untrusted input boundaries are not yet production-accepted. |
| U18 | Runtime API, dependency injection and service lifecycle | PARTIAL | `src/lcse_nextgen/open_domain_application.py`; `src/lcse_nextgen/open_domain_protocol_application.py`; runtime factories | Application wiring exists. Full API lifecycle, graceful shutdown, retries, backpressure, rate limiting, observability and error propagation need audit. |
| U19 | Packaging, Alpha deployment and release assembly | NOT ACCEPTED | `pyproject.toml`; CI workflows; packaging configuration | Package remains a research alpha (`0.1.0a1`). No accepted Docker/Compose, Helm/Kubernetes, Terraform, production publish/signing or upgrade/rollback deployment baseline has been demonstrated. |
| U20 | Production operations, observability, security and disaster recovery | NOT ACCEPTED | Runbooks and operational artifacts are incomplete | KMS/HSM, secret rotation, telemetry, SLOs, incident response, backups/restore, disaster recovery, load/soak tests and production support model remain open. |

## 3. P_id renewal lifecycle: integrated unit boundary

The current engineering line now includes a versioned authority approval path:

1. P_id reduction detects that the exact identity scope lacks a valid target contract.
2. OpenDomain returns a typed `PSIdentityTargetContractApprovalRequestV1` in the run result, with immutable request ref/digest and evidence/scope binding.
3. The run journal enters `IDENTITY_RENEWAL_PENDING`; it preserves the frozen input scope, identity evidence snapshot, partial P_id proofs/bindings and versioned request payload.
4. An independent authority signs an approval using a trust root distinct from the contract issuer.
5. `PSIdentityTargetContractApprovalRenewalServiceV1` verifies the request, approval, exact scope and terms, issues the new contract and stores the approval record in the immutable contract audit event.
6. Re-invoking the same run id checks current contract availability, transitions the journal back to `PREPARED`, resumes uncovered P_id targets, and continues the same run.

Relevant evidence:
- `src/lcse_nextgen/ps_identity_sources.py`
- `src/lcse_nextgen/ps_identity.py`
- `src/lcse_nextgen/open_domain.py`
- `src/lcse_nextgen/postgres_ps_identity_contract_store.py`
- `src/lcse_nextgen/postgres_open_domain_run_store.py`
- `migrations/postgres/050_open_domain_identity_renewal_pending.sql`
- `tests/nextgen/test_ps_identity.py`
- `tests/nextgen/test_open_domain_pipeline.py`
- `tests/nextgen/test_postgres_migrations.py`

This does not yet close P(S) as a whole. P_id is one required layer, not a substitute for the full structural identity and identity-preserving operation model.

## 4. V6 source/root proof closure: acceptance boundary

- Implemented: V6 typed replay input bundle, historical Source Task target contract, relation-expanded Root target contract, subprocess source replay and digest-bound receipts.
- Implemented in tests: A/B/C source dependency closure with real P_id receipts and Ed25519 signatures.
- Still open: PostgreSQL Bundle Store + OpenDomain admission coordinator + root subprocess/readback as one green end-to-end path.
- Current diagnostic focus at HEAD 5f48572: PostgreSQL test reports `ECOLOGICAL_PROOF_REFERENCE_P_ID_ATTESTATION_BINDING_MISMATCH`; provider now emits field-level mismatch diagnostics. The protocol application also reports candidate selection cardinality; the next green CI run must resolve both before U10/U12 can be accepted.

## 5. Final assembly manifest

The final artifact must be assembled by unit ID, not by informal module recollection.

### Alpha assembly gate

Required units: U00, U01, U02, U03, U05, U06, U07, U08, U09, U10, U11, U12, U13, U14, U16, U17, U18.

Alpha must explicitly declare any unsupported or disabled capabilities. It must not be described as production-ready. U19/U20 must at least have a documented deployment and operations plan, even if the Alpha is single-node or restricted.

### Production assembly gate

Required units: U00–U20, with no unresolved security-critical or correctness-critical status. In addition:
- Real KMS/HSM or equivalent managed key custody and rotation.
- Signed/reproducible package and release provenance.
- Deployment manifests, configuration/secrets management, health checks and graceful lifecycle.
- Tenant isolation and security review.
- Performance, concurrency, soak and failure-injection tests.
- Backup/restore, migration rollback and disaster-recovery rehearsal.
- SLOs, telemetry, alerting, incident response and runbooks.

### Unit change protocol

Every implementation change must state:
- Unit ID(s) changed.
- Exact files changed.
- Public contract/schema/migration impact.
- Positive, negative and recovery tests added or updated.
- CI run and commit SHA.
- Documentation updated in the same engineering unit.

Cross-unit integration changes must list every affected unit and update this manifest. Do not merge an entire research branch wholesale when only one unit is being integrated; port the exact unit delta, resolve migration numbers against the active branch, and preserve all unrelated current-line behavior.

## 6. Next continuation order

1. Resolve the two live PostgreSQL failures: P_id attestation binding mismatch and protocol candidate selection cardinality.
2. Obtain a green Python 3.11/3.12/3.13 + PostgreSQL 16 CI run at the same HEAD.
3. Complete same-scope contract expiry/version semantics and exact historical contract lookup.
4. Finish PostgreSQL migration and cross-store transaction/recovery audit.
5. Finish RuleProtocol, SIR/0.2, OIDC/JWKS, worker isolation, runtime lifecycle and ThinkGraph audits.
6. Complete P(S) parent operator semantics across structural identity, local identity and identity-preserving execution.
7. Formalize environment derivation relation semantics independently; retain INCONCLUSIVE until complete.
8. Only then freeze Alpha acceptance, deployment artifacts and production release plan.
