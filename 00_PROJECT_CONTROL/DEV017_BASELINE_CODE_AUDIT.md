# DEV-0.17 baseline code audit and NGM migration map

Audit scope: the Library archive `LCSE_Middleware_V5.0_GA_BASELINE_CANDIDATE_DEV_0.17.0.zip`, extracted read-only to an isolated working directory and compared conceptually with the current `lcse_nextgen` research branch. No files in the archive were modified. The other two repositories were not accessed.

## 1. Reproducibility evidence

- Baseline test suite: **186 passed, 1 skipped**.
- `scripts/verify_dev17_release.py`: **14/14 release checks passed**.
- The release verifier confirms the packaged manifest and nested V4.1 baseline integrity.
- The archive's own release metadata reports `simulated_ga=false` and `production_ga=false`.
- These are reproducibility and packaging results, not evidence of production readiness or real-world domain correctness.

## 2. What DEV-0.17 actually contains

DEV-0.17 is a V5 bootstrap / V4.1 compatibility candidate. Its source package contains a small `lcse_v5` layer, a vendored `core_v0_8` research kernel, an opaque/read-only V4.1 adapter, synthetic governance/execution services, and test fixtures.

The architecture is deliberately bounded:

- **V4.1 adapter:** read-only canonical source records, opaque field preservation and explicit mapping proposals. It does not claim domain semantics for unmapped source fields.
- **P(S) kernel:** finite candidate grammar and finite-domain minimization. The bootstrap engine's `solve_reference_ps()` loads a fixed sample problem; the proof-bundle builder compares the supplied P(S) certificate to that reference result. This is not a general runtime P(S) reduction service for arbitrary structures.
- **Proof bundle:** the reference bundle is constructed around a known sample certificate and is deliberately non-executable / not authorized.
- **SIR:** schema and protocol conformance validation exist, but `validate_sir` consumes caller-provided `constraint_verdicts`. It does not independently derive every rule verdict from source evidence or a formal proof kernel.
- **RuleProtocol:** strict typed shape/conformance checks are useful, but they are not equivalent to execution of all logical relation rules or independent proof of relation truth.
- **DSL contract:** typed AST compilation and structural checks exist; the DSL is deliberately restricted and is not a general open-domain semantic evaluator.
- **Evidence graph:** validates a bounded graph structure and provenance references in a synthetic trust model; it does not by itself authenticate arbitrary real-world sources.
- **Trust/governance:** HMAC test keys and synthetic profiles are used. Production KMS/HSM/PKI and organization-grade key rotation/revocation are explicitly outside the baseline.
- **Execution:** SQLite-backed local durable state and fake/synthetic providers are used. This is not a production multi-tenant Postgres/RLS execution service with real provider adapters.
- **API/workflow:** synthetic-mode guards and offline replay exist. Real provider authorization, external side effects, shadow/canary deployment, and operational SLO evidence are not established.

## 3. The G0–G7 status is not a GA claim

The baseline documents report G0 and G1 passing within their explicitly synthetic/local scopes, while later gates remain bounded or unverified:

- G0: PASS for the synthetic 14-route contract and selected auth/permission/tenant/rollback evidence; not exhaustive real external WORM failure coverage.
- G1: PASS for local synthetic runtime, loopback launcher, SQLite backup/restore and fake-provider E2E.
- G2: PostgreSQL acceptance-harness static consistency PASS; live PostgreSQL RLS/read-only/negative-write behavior NOT_EMPIRICALLY_VALIDATED.
- G3: 13-table / 102-field lossless opaque transport PASS; all semantic classifications remain OPAQUE_UNMAPPED and domain-owner/canonical-schema approval is NOT_GRANTED.
- G4: bounded DSL/P(S)/SIR/Proof Bundle tests PASS within a frozen finite scope; this is not open-world structural reduction.
- G5: synthetic Evidence/RulePack/Approval/Permit tests PASS; production KMS/HSM/PKI and organization-grade key lifecycle are not established.
- G6: local durable Fake Provider/fencing/idempotency/readback/Saga/outbox workflow PASS; real external provider adapters are not established.
- G7: offline replay 8/8 exact; Shadow/Canary NOT_ADMITTED.
- The baseline itself sets `production_ga=false`.

The test suite and release verifier passing must not be described as satisfying these gates.

## 4. Relationship to the current NGM branch

The current `lcse_nextgen` branch is a substantial new research kernel, not simply a continuation of the DEV-0.17 source tree. The rough migration map is:

| DEV-0.17 component | Current NGM direction | Remaining boundary |
|---|---|---|
| `vendor/core_v0_8/lcse_pkernel.py`, `independent_dp.py` | `eag_ps.py`, typed certificates and independent DP checker | Still a bounded finite predicate language; runtime P(S) integration is not yet wired into OpenDomainPipeline. |
| `lcse_v5/proof_bundle.py` | ProofCertificateV2, ProofReplayInputBundle, compositional checker, proof revalidation | Ecological artifact v1 still maps proof refs as assumptions; V2 needs internal proof-ref-to-node bindings. |
| `lcse_v5/sir.py` | SIR v2, protocol compiler, protocol coordinator | Full theory-derived SIR and semantic-preserving backend compilation remain incomplete. |
| `lcse_v5/dsl_contract.py` | versioned DSL and formal rule/checker modules | Current DSL scope remains bounded; no general open-domain semantic engine. |
| `lcse_v5/trust.py` | ProofTargetContract, trust profiles, receipt signers | Reference HMAC remains TEST_ONLY; production KMS/HSM/PKI required. |
| `lcse_v5/durable_execution.py` | PostgreSQL durable stores, run/replay and fencing mechanisms | Real provider adapters, operational failure drills and SLO evidence remain. |
| `lcse_v5/durable_governance.py` | authorization, approvals, permits and revocation | Production identity, key management and policy integration remain. |
| `lcse_v5/adapter/*` | source/evidence adapters and scope resolvers | Domain-owned source mapping and authenticated scope registry are still required. |

## 5. New theoretical requirements not represented by DEV-0.17

The later parts 4–7 of the seven-part core deconstruction, the full structural-reduction system, the relation chapter and the chip/compiler/middleware material add requirements beyond the old baseline:

1. Explicit distinction between the total LCSE theory, the structural-reduction meta-logic, the structural computation system, and middleware as a transition application.
2. A first-class P(S) identity lock bound to a complete local scope, evidence, candidate language and independent certificate checker.
3. A separate relation R and minimal relation-constraint set R(Sn), distinct from every participant's P(S).
4. Thirteen ecological relation forms plus the separate logical-absolute-domain boundary item; all relation results are scope/rank/time/precision bound.
5. A true SIR intermediate representation with typed proof obligations and semantics-preserving compilation, not just a schema-valid JSON plan.
6. A hard separation between LLM candidate generation, formal verification, authorization, side-effect execution and readback.
7. A complete open-domain lifecycle: scope expansion, evidence change, proof impact analysis, revalidation, revocation and audit.
8. A later physical-computation path through the chip and Genesis Compiler architecture, which must not be conflated with the current software middleware.

## 6. Engineering decision

DEV-0.17 remains a valuable historical baseline and regression reference. It is not the current production implementation target and must not be copied forward as though it already satisfies the later theory.

The NGM branch should preserve its useful contracts and tests where sound, but should prioritize:
- integrating P(S) reduction and identity receipts into the OpenDomain runtime;
- completing the typed scope parameters and trusted scope resolver;
- replacing ecological proof-ref assumptions with internal ProofCertificateV2 DAG bindings;
- formalizing and proving each relation kind separately;
- completing production trust, provider, sandbox, database and operational gates.

The baseline archive remains read-only. The active work stays in the single authorized GitHub repository and the isolated NGM research branch.


## 7. Terminology guard: seven parts versus eight deconstruction iterations

The DEV-0.17 `ARCHITECTURE_MAPPING.md` uses phrases such as “第三次解构” through “第八次解构” and “第八次联合内核原型”. These refer to the numbered deconstruction iterations contained within the first part of the seven-part “逻辑结构运算体系核心本质解构” material. They do **not** mean that the seven-part core-deconstruction document has eight parts. The current project architecture continues to preserve the exact seven-part document structure; the 1–8 iterations are an internal sequence inside part one.
