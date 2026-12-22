# NGM P(S) reduction integration V1

Status: architecture gap analysis and integration contract. This is not an implementation claim.

## 1. Current implementation finding

The finite EAG-PS solver and independent checker exist as a standalone module. The current `OpenDomainPipeline` does not invoke `generate_finite_candidates`, `solve_ps`, `check_ps_certificate_detailed` or `check_ps_nonexistence_certificate_detailed`; it imports only the EAG-PS digest helper. `OpenDomainScopeSnapshot` carries object, semantic and evidence snapshots, but does not carry a verified P(S) reduction receipt. The authenticated OpenDomain service now routes through a trusted scope resolver, but the pipeline can still generate/admit scoped semantic candidates without a first-class P(S) identity-lock result.

Therefore, the current NGM OpenDomain pipeline is a candidate/evidence admission kernel, not yet a complete implementation of LCSE structural reduction. The EAG-PS finite solver is not yet integrated into the runtime identity path. Do not describe current candidate admission as proof of P(S), structural identity, or full LCSE open-domain reasoning.

## 2. Required runtime stage order

For any request that treats an object as a structure, relation participant, or target of a structure operation, the runtime must execute:

1. **Anchor and scope freeze** — bind target, logic layer, semantic boundary, precision, limiting standard, application range, time window, rank, evidence sources, rule version and resource budget.
2. **Candidate predicate proposal** — AI may propose candidate predicates and semantic decompositions. It cannot decide their truth or certify completeness.
3. **Deterministic evidence projection** — a trusted projection service constructs the finite local universe, target extension, predicate schema/constants and four-valued truth table from provenance-bearing evidence.
4. **Language freeze and completeness attestation** — bind the exact candidate grammar/version, all constants, generator/version, schema digest and whether generation is complete within that declared language.
5. **P(S) minimization** — run the finite EAG-PS solver only within the declared language and local finite domain.
6. **Independent certificate check** — run the detailed checker; resource exhaustion is INCONCLUSIVE, not FAIL or PASS.
7. **P(S) identity lock** — issue a signed P_id receipt only when the scope is closed for the declared question, language generation is complete, all required evidence is admissible and the independent checker returns PASS.
8. **Relation analysis** — only now derive relation R and its separate R(Sn) constraints. Relation proof refs must resolve to P_id receipts or internal certificate-DAG nodes.
9. **Task and execution constraints** — evaluate task-specific requirements, authorization, resource limits and pre/postconditions. A valid P(S) is necessary for structure identity; it is not by itself authorization to execute an operation.

## 3. P(S) reduction outcome semantics

| Solver / checker result | Runtime identity state | Permitted use |
|---|---|---|
| Complete frozen language + finite local domain + solver certificate + independent checker PASS | `P_ID_LOCKED_WITHIN_SCOPE` | May serve as a participant identity proof in this exact scope and version. |
| `MINIMAL_WITHIN_GENERATED_CANDIDATES`, incomplete generator, or incomplete language attestation | `P_ID_BOUNDED_ONLY` | Exploration and candidate ranking only; cannot support relation SATISFIED or irreversible structure operations. |
| `SEARCH_BUDGET_EXCEEDED`, checker `INCONCLUSIVE_RESOURCE_LIMIT`, missing/stale evidence, UNKNOWN/CONFLICT, scope not closed for the target question | `P_ID_INCONCLUSIVE` | No identity lock; retain reason and request bounded continuation or additional evidence. |
| Complete frozen language proves no representation | `P_ID_NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE` | Means no representation in this exact finite language and scope, not that no P(S) exists in reality or in a richer language. |
| Checker FAIL | `P_ID_REJECTED` | Reject the certificate; preserve evidence and failure reason. |

A semantic extension may be unique even when multiple syntactically distinct minimum predicate sets exist. The receipt must preserve the distinction between semantic uniqueness and syntax-level multiple minima.

## 4. Proposed typed integration contract

### 4.1 PSReductionRequest

Required fields:

- `structure_ref`, `scope_id`, `scope_digest`, `anchor_ref`, `logic_layer_ref`;
- `precision_ref`, `limiting_standard_ref`, `application_range_ref`, `time_window_ref`, `rank_ref`;
- `universe_refs`, `target_refs`, `predicate_schema`, `predicate_constants`;
- `truth_table` produced by the deterministic evidence projection, never directly authored by the LLM;
- `evidence_refs`, `evidence_snapshot_digest`, `rule_snapshot_ref/version/digest`;
- `candidate_language_version`, `candidate_language_digest`, `generator_ref/version`, `generation_completeness`;
- `resource_budget` (candidate, universe, truth-table, search-combination, DP-state, certificate-byte and witness-materialization bounds).

### 4.2 PSReductionResult and P_id receipt

The result must bind:

- exact P(S) certificate digest and schema version;
- exact scope, structure, anchor, semantic boundary and parameter tuple;
- candidate language and generation manifest digests;
- evidence snapshot and source receipt digests;
- rule snapshot and version;
- solver result, all minimum representations, completeness status and resource usage;
- detailed independent checker result and checker identity/version;
- issue codes, expiry/revocation status and revalidation policy.

The P_id receipt must be signed by a trusted authority. The receipt is not created merely because the solver returned a candidate minimum. The independent checker must PASS and all scope/evidence/language preconditions must be satisfied.

### 4.3 LocalProofRecord and ProofCertificateV2

For a compositional V2 certificate, the P_id proof should be represented by internal certificate-DAG nodes. `ProofCertificateV2.dependency_refs` remains empty when dependencies are internal. The P_id proof_ref must map to an exact certificate node and output digest; it must not be carried only as an opaque assumption string. This is compatible with the proof-reference binding requirements in `NGM_PROOF_CLOSURE_BUNDLE_V2_REQUIREMENTS.md`.

## 5. Scope fields that must be explicit

The theory requires relation and structure results to be bound to logic layer, precision, limiting standard, application range, time and rank. The current `OpenDomainScopeSnapshot` has anchor/target/contract references, a semantic-domain version/DSL/type-system/precision reference, an evidence snapshot with an `evaluated_at` timestamp, observation-limit, maximum-converged-boundary and resource-budget references. It does not expose first-class `logic_layer_ref`, `limiting_standard_ref`, `application_range_ref`, `time_window_ref` or `rank_ref` fields. The evidence snapshot's `evaluated_at` is not a time-window contract, and `type_system_ref` is not automatically equivalent to a logic-layer identity. These fields must be added in a versioned scope schema or represented as typed, mandatory, independently validated parameters; opaque untyped `parameter_digests` alone are insufficient for semantic checks.

## 6. AI and formal-core boundary

- LLM output is a candidate predicate set, decomposition or explanation.
- Deterministic evidence projection binds each predicate evaluation to source evidence and four-valued evidence state.
- EAG-PS computes a minimum only within the frozen finite language and declared finite local domain.
- The independent checker verifies the mathematical certificate against the supplied truth table; it does not prove the truth table's source claims.
- A separate evidence verifier must authenticate provenance, freshness, source authority, contradiction handling and scope applicability.
- P_id receipt issuance is a formal-core operation. The LLM cannot issue, sign, self-verify or override it.

## 7. Required tests before runtime integration

1. No candidate can become a structure participant without a current P_id receipt bound to the exact scope digest.
2. A P_id receipt from a different scope, time window, logic layer, precision, limiting standard, application range or rank is rejected.
3. Incomplete candidate generation never becomes P_ID_LOCKED.
4. UNKNOWN/CONFLICT or stale/revoked evidence never becomes a positive P_id result.
5. Solver and checker resource exhaustion is INCONCLUSIVE and cannot be converted into FAIL/TRUE by fallback logic.
6. The truth table must be independently reconstructed or authenticated; the checker must not be treated as source-truth verification.
7. Semantic uniqueness and syntax-level multiple minima are separately represented.
8. P_id invalidation propagates to dependent relation R, R(Sn), task and operation proofs.
9. Replaying a P_id proof in a new scope requires impact analysis and fresh evidence/rule validation.
10. Direct calls to the low-level candidate pipeline cannot bypass the authenticated scope/P_id boundary.

## 8. Current blockers

- EAG-PS is standalone; no runtime P(S) reduction/evidence-projection service is wired into `OpenDomainPipeline`.
- The current scope schema lacks explicit first-class application-range and rank fields.
- The current relation artifact v1 does not map required proof refs to internal certificate-DAG nodes.
- All ecological relation semantic contracts remain `DECLARED_NOT_FORMALIZED`.
- The generic application requires an injected trusted scope resolver; a standard PostgreSQL scope registry/resolver is not yet provided.
- Production key management, independent checker sandbox deployment, provider adapters, observability and operational SLO evidence remain outstanding.

Until these gaps are closed, the middleware must describe its open-domain capability as bounded candidate/evidence processing and scoped proof scaffolding, not complete P(S)-driven structural computation.


## 9. First-class structural parameter binding (implemented in NGM scope schema)

The current `OpenDomainScopeSnapshot` now carries explicit, digest-bound fields:

- `logic_layer_ref`;
- `limiting_standard_ref`;
- `application_range_ref`;
- `time_window_ref`;
- `rank_ref`;
- `precision_ref` remains sourced from the typed semantic-domain snapshot.

The five new references are all-or-none. A scope may omit them for claim-only candidate workflows, but any scope carrying relation constraints is rejected unless all five are present. The canonical scope digest includes the complete typed parameter tuple, and the projection into `LocalScope.parameter_snapshot_digest` now includes it as well. Therefore a change to logic layer, limiting standard, application range, time window or rank invalidates proofs from the previous scope rather than being silently treated as an unchanged parameter frame.

This is an implemented scope-contract hardening, not yet an identity lock. The fields are references to authoritative immutable contracts; the scope resolver must resolve and authenticate their content. A caller-supplied reference string or its presence is not proof that the parameter contract is true or authorized.

CI evidence at commit `3753841f895edd9caaac257317ded9a22f507df94a0e252825f7e16eed412e6038`: Python 3.11/3.12/3.13 each 659 passed, 3 skipped; PostgreSQL 16 tenant-RLS/store integration passed. This validates the current tests only; it does not establish the missing P(S) runtime path.
## 10. P_id identity lock runtime integration

A bounded P_id identity lock service is now implemented in the research kernel. It consumes a trusted PSReductionProjection, independently regenerates the finite candidate manifest, runs EAG-PS and its independent checker, signs a participant/scope/evidence/rule/language-bound PSIdentityReceiptV2, persists the certificate and receipt in an immutable tenant-scoped PostgreSQL record store, reads the record back, verifies the signature and store integrity, and emits a LocalProofRecord with ProofKind.STRUCTURAL_IDENTITY.

OpenDomainScopeSnapshot now has identity_lock_required and identity_target_refs. The latter is a canonical participant set contained in the closed local object domain and must include the scope target. For every declared target, run_scoped() invokes the configured reducer before candidate generation, checks the returned receipt/proof binding, and includes the P_id proofs in the run idempotency digest and local proof set. A missing reducer or any non-LOCKED result fails closed.

The new PostgreSQL migrations 039 and 040 create the append-only tenant/RLS identity-record store and least-privilege runtime grants. The standard PostgreSQL open-domain runtime/application factory can accept a reducer only when it uses PostgresPSIdentityRecordStore, and application health/integrity checks include that store.

Important limits: the trusted production evidence projector is still NOT ESTABLISHED; closure-certificate verification and participant-specific identity-contract resolution are delegated to that trusted adapter; KMS/HSM key custody is not integrated; relation semantics and proof-closure bundle v4 remain separate blockers. The P_id lock is bounded to the exact frozen local scope and candidate language, not a global open-world proof.## 11. Evidence-backed P(S) projection and signed participant contracts

Added PSIdentityTargetContractV1, Ed25519 signer/verifier, an immutable in-memory reference store for tests, and EvidenceBackedPSReductionSourceResolver. The contract is per participant and is separate from the scope's task/operation target contract. It signs the target extension, object-domain digest, semantic version, precision, structural parameters, candidate language and generator, schema/constants, evidence snapshots and rule snapshot.

EvidenceBackedPSReductionSourceResolver uses the exact scoped claim set and EvidenceGraph to verify evidence records, receipts and revocation status. It also checks the payload-to-claim binding (claim, tenant, scope, subject, predicate, value, semantics version). Supported typed values become rows; conflicting supported values remain CONFLICT; absent/refuted-only/unverified evidence remains UNKNOWN. It never infers FALSE from absence.

SnapshotPSReductionProjector deterministically regenerates the finite candidate manifest and truth table. Candidate language and generator implementation are distinct bindings. A contract declaring an incomplete candidate language can yield only BOUNDED_ONLY, not LOCKED.

Added PostgresPSIdentityTargetContractStore and migrations 041/042. PostgreSQL runtime composition now requires both the P_id receipt/certificate store and the signed participant-contract store when a reducer is configured. Ecological relation scopes must require P_id locks for every participant.

Remaining trust boundary: the contract issuer must be authoritative for target extension/schema; the scope resolver must verify the closed object domain and closure certificate; the evidence/revocation verifiers need production trust roots. P_id results remain finite-language/local-scope results.