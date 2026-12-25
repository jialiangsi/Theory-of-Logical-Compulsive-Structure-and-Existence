# OpenDomain relation-gate to protocol handoff audit — 2026-12-26

**Audited code HEAD:** `76835bec46ec9757e4abb97379f4af1786ecba365ed797d58a3a14e4c5a6af10`
**Code fix commit:** `eb99f82737d3d476e249c3298fda7dcbd04aedf7559e845cb4127bf141281c5d`
**Regression-test commit:** `76835bec46ec9757e4abb97379f4af1786ecba365ed797d58a3a14e4c5a6af10`
**CI:** [run 51824930311](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51824930311) — Python 3.11/3.12/3.13 each **835 passed / 5 skipped**; PostgreSQL 16 **77 passed**; Compose Alpha PostgreSQL acceptance **77 passed**; compileall and JSON schema checks passed.

## 1. Finding

The OpenDomain core correctly computes and persists a separate ecological relation gate. For an ecological relation constraint, the coordinator's valid result is only considered satisfied when the admission decision is `SATISFIED`; while environment-derivation semantics are not formalized, it returns `INCONCLUSIVE` and the OpenDomain result carries `relation_value=UNKNOWN`. Other four-valued relation outcomes such as `FALSE` and `CONFLICT` are likewise non-PASS.

However, before this change, `OpenDomainProtocolApplicationService.execute_and_handoff()` checked candidate admissibility, evidence TRUE, overall status COMPLETED, and identity-revalidation flags, but did not check `OpenDomainRunResult.relation_value`. That created a cross-layer fail-open possibility: a candidate could be individually validated and the run could be completed while the separate ecological relation gate remained UNKNOWN/CONFLICT/INCONCLUSIVE; the application boundary could then proceed to trusted SIR construction and RuleProtocol handoff.

This was a boundary mismatch between two already implemented units, not a missing relation coordinator or a reason to redo the V6 source/root work.

## 2. Corrective implementation

In `src/lcse_nextgen/open_domain_protocol_application.py`, before SIR construction, the handoff boundary now requires:

- `relation_value == NOT_REQUIRED` when no relation gate applies; or
- `relation_value == TRUE` when a relation gate applies and is satisfied.

Every other value is rejected with `OPEN_DOMAIN_PROTOCOL_RELATION_GATE_NOT_SATISFIED`. This check runs before the trusted SIR builder and protocol bridge, so an unsatisfied or inconclusive relation cannot cross into protocol execution.

## 3. Regression coverage

`tests/nextgen/test_open_domain_protocol_application.py` now verifies:
- `FALSE`, `UNKNOWN`, `CONFLICT`, and `INCONCLUSIVE` are rejected before SIR build/verify and before protocol handoff.
- `TRUE` is accepted and reaches the trusted SIR/handoff path.
- Existing `NOT_REQUIRED` path remains covered by the original authenticated application test.
- The failure path leaves the tenant context unbound after return.

CI at the audited HEAD is green on all Python versions, PostgreSQL 16 and the Docker Compose Alpha acceptance stack.

## 4. Scope and remaining acceptance

This closes the protocol-boundary fail-closed guard. It does **not** claim that the two previously separate PostgreSQL integration scenarios have been joined into one relation-bearing top-level OpenDomainProtocolApplicationService test. The remaining integrated acceptance must pass a relation-bearing scope through authenticated OpenDomain application, actual PostgreSQL coordinator/bundle store, A/B/C V6 source replay, root subprocess/readback and the final relation gate; the final root must remain INCONCLUSIVE while environment-derivation semantics are not formalized.

It also does not formalize environment derivation, expand the EAG-PS candidate grammar, or complete generalized P(S). Those are independent engineering/theory units and must not be conflated with this boundary fix.
