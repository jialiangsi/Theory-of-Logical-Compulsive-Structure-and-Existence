> **SUPERSEDED 2026-12-26:** Resume from [NGM_CONTINUATION_CHECKPOINT_2026-12-26.md](NGM_CONTINUATION_CHECKPOINT_2026-12-26.md) and [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md). This dated checkpoint is historical only.

# NGM Continuation Checkpoint — 2026-12-22

## Scope and source boundary

This checkpoint continues only in research/ngm-checker-protocol-repair-2026-12-22, branched from research/m0-source-integration at 2907e59e5724d7c5c0732c6d92401ddeb5883532944fbb8aa34ae9a51481990c. The default branch is not modified. The only repository in scope is jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence.

## Theory recovery — authoritative distinctions

1. LCSE ontology is the overall theoretical ontology.
2. Logical Structural Operation System (LSOS) is the complete structure-native computation system developed on the ontology and its formal foundations.
3. Logical Forcing Structural Reduction System supplies the unified bottom-level meta-logical rules and reduction methods on which LSOS depends. It is not merely a one-time P(S) extractor or an input preprocessor. Its rules govern reference, identity, relation validity, operation legality, structural change, output formation, correspondence, verification and feedback.
4. Middleware is the transitional software application and first practical engineering foothold for LSOS on conventional computing and probabilistic AI infrastructure. It is not the full LSOS or the complete thought-computation architecture.

### P(S) boundary

P(S) is the minimal complete core logical prerequisite set for a specified structure identity/category under an explicit reference, domain, semantic scope, criterion and candidate language. It is not the whole structure, all attributes, all relations, all domain rules, all task conditions, all computation steps or all output content. Keep P_id, P_task and P_exec semantically distinct.

### Recovered architecture from the V1.0 source

- Pages 429–510 (the section headed “以主体思维本质结构为原型的思维运算模型架构总结”) explicitly distinguish real living consciousness, the computational LSOS, and virtual fitted consciousness as different categories. Functional continuity or self-modeling does not prove subjective experience.
- Structural information five dimensions: complete subject logical boundary; internal rule constitution; intrinsic properties; position/role; facts and situations/relations. These are dynamic information organization dimensions, not five synonyms for P(S).
- Typed relation semantics must distinguish composition, subordination, dependency, constraint, mutual exclusion, equivalence, substitution, mapping, cooperation, competition, causality, temporal and spatial relations. An untyped A -> B is not executable semantics.
- Output target has four core elements: intent/acceptance standard, necessary conditions, executable path, and execution/completion result.
- Nmind is a basic operation abstraction; ThinkGraph composes and schedules operation units; Event manages the goal-oriented process lifecycle. They are not interchangeable.
- Instantaneous reasoning is a bounded first pass; non-instantaneous reasoning extends it through multidimensional integration and iterative branches, inheriting valid work rather than repeating it. Branch count, concurrency, verification and termination are resource-bounded.
- The meta-logic is not an external checker invoked only before computation; every Nmind and composition must conform to it. Domain rules provide direct operation semantics; ThinkGraph organizes dependencies and composition.
- SIR carries structure types, identity contracts, relations, operation DAGs, pre/postconditions, evidence, constraints, change policies, proof obligations, resource bounds, backend capabilities, provenance and versions. It is distinct from LCSE-Theory and from the meta-logic itself.
- Genesis Compiler must preserve observable semantics across source semantics -> SIR -> backend semantics; successful syntax/code generation is not proof of semantic preservation. Unsupported operations, precision loss and approximation must be explicit.
- The 3.7 software-abstraction pipeline includes multimodal intake, structural extraction/P(S), information completion, stability classification, identity locking/encoding, operation/path scheduling, full-chain validation, result output and feedback. Photonic hardware is not a prerequisite for software computation.
- The V0.2 middleware design separates semantic candidate generation, formal core, authorization/execution and readback/audit. Candidate outputs do not acquire rule publication, authorization or execution authority merely by being generated.
- The seventh theory part's properties and proof obligations must be read with their stated scope. A finite-domain P(S) theorem does not imply arbitrary open-world omniscience.

### Open-domain computation

Use the open object domain, open semantic domain and open evidence domain as first-class extension dimensions. A local proof is valid only under its explicit assumptions/scope. Scope growth must identify changed objects, relations, constraints, rules and evidence; recompute proof impact; retain still-valid proofs; invalidate or downgrade affected proofs; and create new proof obligations. Preserve distinct verdicts such as PROVED, REFUTED, CONDITIONAL, UNKNOWN, CONFLICT, OUT_OF_SCOPE and RESOURCE_LIMIT. Do not coerce missing knowledge into facts.

## Current engineering state inherited

The research kernel already contains typed structure/relations, EAG-PS finite-domain core, evidence graph and four-valued evidence, open-domain three-axis snapshots, local-scope expansion/proof-impact/revalidation, durable PostgreSQL OpenDomain saga, finite-rule compositional certificate checking, proof certificate V1/V2 models, replay input bundle builder, isolated worker, RuleProtocol state machine, SIR/0.1 and 0.2 prototypes, backend mapping checks, OIDC/JWT/JWKS boundaries, FastAPI application boundary and PostgreSQL stores/migrations.

These are research-kernel capabilities with explicitly limited scope, not Production GA. Remaining production gaps include production PKI/KMS/HSM, externally controlled trust provisioning, hardened network/syscall sandbox, real providers and independent readback, distributed cross-store consistency/outbox, multi-host load/chaos, disaster recovery, observability/SLO, threat review and security acceptance.

## This continuation's concrete repair

At inherited HEAD, the two workflow failures were:
- SubprocessIndependentProofChecker.__init__ did not accept checker_ref and checker_version passed by the end-to-end reference worker test.
- The V1 certificate-payload subprocess test asserted a V2 bundle envelope and read req['certificate'] although the V1 adapter sends plan/task/proof/certificate.

Changes on this branch:
- Added optional paired checker_ref / checker_version identity pinning to the subprocess adapter; partial or malformed pins are rejected, and a pinned response must match both fields.
- Corrected the V1 certificate-payload test to assert and inspect the actual V1 request envelope.
- Added identity pin negative tests.
- Added bounded stderr capture for failed checker subprocesses and a worker diagnostic containing only an exception class plus a safe uppercase error code, to make independent replay failures diagnosable without dumping arbitrary exception contents or credentials.

The worker's V2 path remains separate from the V1 CLI path: V2 accepts a complete ProofReplayInputBundle, reconstructs the frozen plan/task/proof/certificate/scope/evidence/rule/expression/target inputs, instantiates the finite-rule compositional checker using the worker's own trust profile, and replays the certificate. The bundle digest is echoed and checked. This is a bounded finite-rule reference checker, not a general open-domain theorem prover.

## Verification status

The inherited commit 2907e59e had 568 passed, 2 failed, 3 skipped in each Python matrix; PostgreSQL 16 job passed. The two failures are documented above.

An initial CI run on the repair branch began before the final diagnostic commits and still failed in the end-to-end worker test; its output hid worker stderr. The diagnostic improvement is committed after that run and has not yet been validated by a workflow on the final branch HEAD. Do not claim the repair is green until a workflow tied to the final SHA completes. The earlier Python test result after the first repair attempt was 571 passed, 1 failed, 3 skipped, but it predates stderr diagnostics and the final worker/adapter diagnostic commits.

## Next action

1. Run the complete Python 3.11/3.12/3.13 matrix and PostgreSQL 16 job on the final branch HEAD.
2. Use the safe worker error code if V2 replay still fails; fix the actual bundle hydration/trust/semantic mismatch rather than weakening assertions.
3. Verify exact V1 and V2 protocol tests separately, including checker identity pinning and complete bundle digest binding.
4. Continue the remaining theory source crosswalk: structural reduction full rules and special branches, 3.7 details, Genesis Compiler chapter five, and the middleware sixth-part material; preserve exact source page/section traceability.
5. After CI is green, perform OpenDomain saga + scope expansion + evidence revocation + proof impact + independent bundle replay adversarial/concurrency recovery tests.
6. Then freeze SIR semantics/schema and formalize complete typed relation and operation algebra; do not expand features before those contracts are coherent.
7. Keep all work on this research branch until review; do not merge into main automatically.
## Continuation update — typed relation contracts and SIR admissibility

### Verified current state

- Current branch HEAD: 5fe32e36c63708d7ee4f03c696166dd55f95fde63550f09fc52cc44074501d2e.
- Latest complete CI run: 51058773820, tied to the exact code/test parent 3354ac562c57cc07c9392f2fd002b15a19ff590e15f289b4f5548c43c1c96; the final 5fe32e36... commit after it changes only the traceability document.
- Python 3.11/3.12/3.13: 585 passed, 3 skipped each.
- PostgreSQL 16: 42 passed.
- All four jobs succeeded. Rerun CI after any subsequent source/test changes.

### Theory clarification from original source pages 655–668 and 719–723

- There are thirteen basic typed relation forms: composition, subordination, dependency, constraint, mutual exclusion, equivalence, substitution, mapping, cooperation, competition, causality, temporal and spatial.
- The source separately enumerates fourteen ecological relation forms: environment derivation, environment evolution, necessary causal-position generation, set, boundary exclusion, binary opposition, correspondence mapping, isomorphism, interaction, symbiosis, family structure, parasitism/control, recursive/self-referential feedback, and logical absolute domain.
- Parasitism/control is one numbered item (12), not two. The fourteenth item is logical absolute domain, a reserved independent-rank placeholder in the tool text. Until its structural self-proof is complete, it must not participate in same-rank ecological relation operations; it can only serve as a reserved ultimate adjudication marker.
- The theory distinguishes derivation from evolution by whether the original structure's P(S) remains intact and categorical alienation is absent/present. It distinguishes necessary causal-position generation from symbiosis by one-way irreversible logical order versus synchronous mutual necessary conditions. Boundary exclusion is broader; binary opposition is its complete subset only in a closed binary universe.
- R(S_n) relation-constraint sets are independent of each structure's P(S); they must be derived from the participants' actual core-boundary relations, not circularly split from the relation's own definition. Every R(S_n) element must independently cause relation collapse and at least one participant's categorical alienation or category error when denied.

### New implementation on this branch

- Added src/lcse_nextgen/relation_semantics.py: versioned schema-only contracts for all thirteen basic relation kinds; endpoint cardinality, direction/self-reference shape, required contextual fields, and named proof-obligation kinds; explicit fourteen-member ecological taxonomy; LOGICAL_ABSOLUTE_DOMAIN marked RESERVED_NON_OPERATIONAL; other ecological forms marked DECLARED_NOT_FORMALIZED.
- Added tests in tests/nextgen/test_relation_semantics.py.
- Integrated contract resolution into validate_sir_v2: unknown relation labels remain unresolved, not silently accepted; invalid endpoint/cardinality/scope signatures are rejected; missing relation-specific context remains unresolved; recognized schema-only relations are non-admissible until their semantics have been formalized and independently checked.
- Added SIR/0.2 tests proving recognized-but-unformalized and unknown relation labels cannot be admitted.
- Updated STRUCTURAL_RELATION_MODEL_AND_RSN_2026-12-22.md with the corrected fourteen-form taxonomy and implementation boundary.

### Explicit assurance boundary

The new relation registry is not a complete implementation of all thirteen basic relation truth conditions or fourteen ecological derivation procedures. It establishes a typed schema and fail-closed admissibility boundary. The generic finite relation matrix provides evidence-bound four-valued graph facts and generic mathematical constraints, not proof that an edge is causality, composition, symbiosis, isomorphism, etc. SIR/0.2 deliberately refuses to promote these relations to admissible execution semantics until those semantics exist.

### Next engineering work

1. Implement typed proof/evidence contracts for the first ecological distinctions directly supported by the source: derivation vs evolution; necessary causal-position generation vs symbiosis; boundary exclusion vs closed-universe binary opposition; parasitism/control's unidirectional host-function dependency.
2. Derive R(S_n) from participants' P(S) boundaries and scoped evidence; do not accept relation labels or booleans as proof.
3. Add proof-certificate binding, evidence revocation and local-scope invalidation for relation contracts.
4. Connect relation-specific proof obligations into SIR/0.2 and the independent checker. Only then allow selected relation forms to become admissible.
5. Separately audit operation-law proof references: current OperationLawProfile.proof_refs are references/claims; the registry checks their presence but does not itself prove commutativity, associativity, idempotence, invertibility, monotonicity, parallel safety or determinism. Scheduler/backend use of such laws needs a trusted proof resolver or must remain non-authorizing.
6. Keep all work on this research branch. Do not merge main or alter the protected baseline.
## Operation-law proof gate — 2026-12-22 continuation

- Added OperationLawProofVerifier protocol to OperationRegistry. A signed operation record with any algebraic/determinism law claims (commutative, associative, idempotent, invertible, monotone, parallel_safe, deterministic) is now UNRESOLVED if no trusted law verifier is configured, and DENIED if the verifier does not affirm the claims. This prevents mere non-empty proof_refs from authorizing execution/planning laws.
- Updated scheduler.py: parallel batches require an explicit verified_parallel_operation_ids set from a trusted caller. Without this set, the scheduler falls back to serial batches even when the operation merely declares parallel_safe. Resource budgets, topological dependencies, read/write disjointness, idempotency and side-effect constraints remain enforced.
- ThinkGraph tests inject a test-only law verifier; this is not a production verifier. Production deployments with law claims remain fail-closed until an independent proof-backed verifier is integrated.
- Added tests for absent verifier -> UNRESOLVED, rejecting verifier -> DENIED, accepting verifier -> ACCEPTED, and scheduler serial fallback without verified IDs.
- A first validation exposed two scheduler test failures because the shared fixture reused the same operation_id for two nodes. Corrected the fixture to assign unique operation IDs; no production behavior was weakened.
- Exact code/test commit: ad265fdb311987e1822ed6106f93791eff8aad524051e19de8eb66db2895e4e3. Validated on isolated branch research/ngm-operation-law-proof-gate-validation-2-2026-12-22 at run 51060308254: Python 3.11/3.12/3.13 each 589 passed, 3 skipped; PostgreSQL 16 42 passed. All four jobs succeeded. The isolated branch contains only an additional validation note; source/test contents match the primary branch at ad265fdb.
- The primary branch's own run had runner/concurrency cancellation noise; the isolated branch run is the clean complete validation for this exact source/test commit. Keep the temporary validation branch separate; do not merge it.
- Remaining assurance gap: the new OperationLawVerificationReceipt binds the exact operation definition, verifier identity/version, canonical proof references, proof snapshot digest and verification time into the operation snapshot. However, the production adapter that resolves those proof references into independent ProofCertificateV2/ProofReplayInputBundle artifacts and obtains a PASS from the isolated checker is not yet implemented. Test-only verifiers are not production trust roots; do not claim the complete operation-law proof replay chain is complete.
## Content-addressed operation-law verification receipt — 2026-12-22

- Replaced the boolean OperationLawProofVerifier result with OperationLawVerificationReceipt. The receipt binds operation_id, semantic_version, scope_id, exact operation-definition digest, verifier identity/version, canonical exact proof_refs, proof snapshot digest, verification timestamp, status and issues.
- OperationRegistry validates the receipt against the exact signed OperationDefinitionRecord. The resulting operation snapshot digest now includes the full law-verification receipt body, so ThinkGraph plan operation snapshots inherit the verifier identity/version and proof snapshot binding.
- Explicit statuses: VERIFIED permits the claimed law; UNRESOLVED keeps the operation non-admissible; REJECTED denies it. Verifier exceptions are UNRESOLVED, not silently accepted. Malformed or mismatched receipts are DENIED.
- Law proof references must now be canonical sorted, unique, non-empty, whitespace/control-free strings (maximum 512 characters).
- Tests cover receipt binding mismatch, unresolved proof status, rejected status, exact proof-ref binding, and accepted receipt. Test-only verifiers create deterministic content-addressed receipts; they are not production trust roots.
- Current primary branch HEAD: 063b52b4d03457d1add3d6634937cbb6bb202c59577b6e615bbb318bf73ddd7e.
- Complete CI run 51060962486, exact HEAD 063b52b4...: Python 3.11/3.12/3.13 each 591 passed, 3 skipped; PostgreSQL 16 42 passed. All four jobs succeeded.
- This still does not supply a production cryptographic signer for verifier receipts or a production independent proof-certificate adapter. It binds a trusted verifier's output and identity into the operation snapshot, but production trust-root provisioning, checker sandbox and external proof artifact resolution remain open.

Current source/test HEAD after receipt binding and canonical reference validation: 063b52b4d03457d1add3d6634937cbb6bb202c59577b6e615bbb318bf73ddd7e. Complete CI run 51060962486: 591 passed, 3 skipped on each Python 3.11/3.12/3.13 matrix; PostgreSQL 16 42 passed; all jobs succeeded. The following checkpoint-document commit is documentation-only.

## Open-domain run-ledger idempotency adversarial test — 2026-12-22

- Extended the PostgreSQL run-ledger integration test to reject reuse of the same tenant/run id with a different request digest, even when the scope id is unchanged.
- Added a concurrent conflicting-begin test: two callers race on the same tenant/run id with different request digests; exactly one PREPARED record may win, the other must receive OPEN_DOMAIN_RUN_IDEMPOTENCY_CONFLICT, the persisted request digest must match one contender, version remains 1, and the event/hash integrity check must pass.
- Existing tests already cover same-digest concurrent begin, same scope mismatch, monotonic transitions, stale version, immutable payload conflict, tenant isolation, crash after evidence append, crash after scope commit, and evidence revocation/reassessment.
- Exact current code/test HEAD: 18b8f46f91e5615af166647aac65640a8e05abc2782c9e4eb0736834870e02f3.
- CI run 51061409185: Python 3.11/3.12/3.13 each 591 passed, 3 skipped; PostgreSQL 16 43 passed. All four jobs succeeded.
- Next open-domain adversarial gap to investigate: race between evidence snapshot freeze, signed revocation commit, formal admission, independent proof replay and scope commit. Existing revocation reassessment tests cover a subsequent run, but not every interleaving within a single in-flight run.
## Evidence snapshot provenance and in-flight revocation readback — 2026-12-22

- Found and fixed a digest-domain ambiguity: EvidenceGraph.snapshot_digest is a graph-content digest, while EvidenceStoreSnapshot.snapshot_digest includes tenant-bound source-store state. These digests are not interchangeable.
- EvidenceGraph now carries source_snapshot_digest and source_tenant_ref separately. SQLiteEvidenceStore.graph() and PostgresEvidenceStore.graph() bind these fields from the exact immutable store snapshot used to construct the graph.
- OpenDomainPipeline now uses the source snapshot digest for run-journal identity and final readback, rather than comparing or storing the graph's independent content digest as if it were the store digest.
- Added a final evidence-store graph readback before publishing ADMISSION_COMPLETE/COMPLETED. If evidence/revocation state advanced during formal admission, previously assessed candidates are reassessed against the latest graph and results are rebound to the latest source snapshot digest.
- Added test_open_domain_pipeline_rechecks_revocation_during_inflight_admission: a signed revocation is committed immediately after formal checking but before evidence admission completes; final readback must downgrade the candidate to UNKNOWN/UNRESOLVED and prevent admission. This is distinct from the existing subsequent-run revocation test.
- The initial test harness accidentally used an unsupported now= keyword on SQLiteEvidenceStore.revoke_evidence and was corrected to its actual API; the final test executes the intended race.
- Exact source/test HEAD: e90e834a179513495ad393cf4edcc48aa737a2fccbcc943ca55cc98d87c24936.
- CI run 51063390869: Python 3.11/3.12/3.13 each 592 passed, 3 skipped; PostgreSQL 16 43 passed. All four jobs succeeded.
- Residual race boundary: a revocation committed after the final source snapshot readback is a later event, not one that can be atomically prevented across the evidence and candidate stores. The result is explicitly bound to the final snapshot digest; subsequent reads/reassessment must invalidate stale admission. Full cross-store transactional/outbox coordination remains a production requirement.
## Evidence graph source-snapshot binding verification

- Added PostgreSQL integration assertions that EvidenceGraph.source_snapshot_digest exactly equals the EvidenceStoreSnapshot.snapshot_digest used to construct it, and source_tenant_ref equals the active tenant for both tenant stores.
- This verifies the source snapshot identity is not confused with EvidenceGraph.snapshot_digest (the graph's own normalized content digest).
- Exact source/test HEAD: ff2dd666722c8f7f6ccffce6d6bd34a81bdc1e953a5b5cbdd6ac5ca90f032c82.
- CI run 51063697317: Python 3.11/3.12/3.13 each 592 passed, 3 skipped; PostgreSQL 16 43 passed. All four jobs succeeded.
## Explicit local object-domain closure and binary-opposition preconditions

- ObjectDomainSnapshot now has explicit closure_status (OPEN by default, UNKNOWN, CLOSED_PROVEN) and closure_certificate_ref. A finite object list never implies closure. CLOSED_PROVEN requires an explicit certificate reference; a certificate ref without CLOSED_PROVEN is rejected.
- Added closure_basis_digest, which binds the object-domain snapshot identity, entries, inclusion/exclusion rules and source scope without circularly including the closure certificate. An independent checker must validate the certificate against this exact basis before any closed-world inference is authorized.
- Added binary-opposition precondition gate: it requires a CLOSED_PROVEN object domain, exactly two canonical categories, a closure certificate ref, an exhaustive partition proof ref and a mutual-exclusion proof ref. Its strongest status is PRECONDITIONS_READY_FOR_PROOF_CHECK, explicitly not ADMISSIBLE. Open/unknown domains remain UNRESOLVED; malformed category partitions are INVALID.
- This formalizes the source's rule that binary opposition is only the complete subset of boundary exclusion within a closed binary universe. General boundary exclusion remains a broader relation and does not imply a closed binary universe.
- Added JSON payload hydration for ObjectDomainClosureStatus so persisted snapshots can restore enum identity. The first roundtrip test was corrected to preserve tuple-typed fields; the final hydration test passes.
- Exact code/test HEAD: 9a48ffa622addcfaa99491ac4140133570356ea2b0db7884b7e700756412717f.
- CI run 51064694701: Python 3.11/3.12/3.13 each 598 passed, 3 skipped; PostgreSQL 16 43 passed. All four jobs succeeded.
- Remaining gap: closure_certificate_ref is only a typed reference and precondition; no production independent closure-proof resolver is wired into this helper yet. Binary opposition remains non-admissible until closure, partition and mutual-exclusion proofs are replayed against the same scope/evidence/rule snapshot.
## Boundary exclusion versus binary opposition — precondition contracts

- Added resolve_boundary_exclusion_preconditions: it accepts two or more canonical categories plus an exclusion proof reference and does not require a closed universe.
- Binary opposition remains stricter: exactly two canonical categories, explicitly CLOSED_PROVEN object domain, closure proof, exhaustive partition proof and mutual-exclusion proof.
- Both helpers return PRECONDITIONS_READY_FOR_PROOF_CHECK at most. Neither makes a relation admissible; independent proof replay and scope/evidence binding are still required.
- CI run 51065045512, exact source/test HEAD 9bbec1753709b9f5b2cc406781effe5eddf26aa0816d74ca2c9ec2fe204d814b: Python 3.11/3.12/3.13 each 600 passed, 3 skipped; PostgreSQL 16 43 passed. All four jobs succeeded.
## First-wave ecological relation proof preconditions

- Added EcologicalRelationProofInputs and resolve_ecological_relation_preconditions for four source-grounded forms: environment derivation, environment evolution, necessary causal-position generation, and symbiosis.
- Derivation requires participant P_id proofs, independently referenced R(Sn) constraint proofs, environment parameter reference, source-core preservation proof, non-alienation proof and target independence proof(s).
- Evolution requires participant P_id/R(Sn) proofs, environment parameter reference, source-core breakage proof, categorical-alienation proof, target independence and target identity-noninheritance proof(s).
- Necessary causal-position generation requires exactly two participants, no-external-environment proof, source precedence, target dependency, target non-reverse-precedence and unique-generation proofs.
- Symbiosis requires exactly two participants, bidirectional mutual-necessity proofs, synchronous generation and failure proofs, and same logic layer, goal and boundary references.
- The R(Sn) constraint basis digest is derived from participant references, participant P_id proof refs, scope digest, evidence snapshot digest, domain-rule snapshot digest and parameter-boundary digest. The ecological relation label itself is excluded, preventing circular derivation of R(Sn) from R(Sn).
- The gate distinguishes READY_FOR_PROOF_CHECK, UNRESOLVED, INVALID and RESERVED_NON_OPERATIONAL. READY_FOR_PROOF_CHECK is not admissibility; all proof references still require independent replay against the same snapshots.
- LOGICAL_ABSOLUTE_DOMAIN remains reserved/non-operational and cannot enter same-rank ecological relation composition.
- CI run 51066219723 validated source/test commit 30bfca33465b9050a4b3f5c1eca399e6856403f2ab158d74c41cdd324d304f2d on validation-only branch research/ngm-ecological-preconditions-validation-2026-12-22: Python 3.11/3.12/3.13 each 606 passed, 3 skipped; PostgreSQL 16 43 passed. All four jobs succeeded. Validation branch includes only an additional note; do not merge it.
## Refinement of ecological transition proof obligations

- Environmental derivation and evolution now each require a per-generated-target transition-necessity proof: denying each generated structure must collapse the specified source (and for evolution, the source/new-structure identity relation) as defined by the theory.
- Every participating structure now requires its own independent-identity proof, not only a P_id proof. This applies to causal-position and symbiosis as well as environmental transitions.
- Necessary causal-position generation additionally requires proof that empirical failure/non-observation of the target does not retroactively falsify the already established source structure. This preserves the source's one-way ontological/evidential asymmetry.
- The shared digest is named parameter_boundary_digest to avoid implying an external environment is required for the endogenous causal-position relation.
- Exact source/test commit 4eae40d090e0a7e1cf365567afb0af49aca8e328192ab31a1d82954078486468 validated by CI run 51066755292: Python 3.11/3.12/3.13 each 607 passed, 3 skipped; PostgreSQL 16 43 passed. All four jobs succeeded.
## Explicit ecological proof-obligation manifest and target binding

- EcologicalRelationPreconditionResult now exposes relation_kind and proof_obligation_kinds separately from relation_constraint_basis_digest and required_proof_refs.
- First-wave obligation manifests: derivation (source core preserved, no category alienation, target independence, target-denial collapses source core); evolution (source core breakage, categorical alienation, target identity noninheritance, evolution-denial collapse); causal-position generation (no external environment, A precedes B, B depends on A, B cannot precede A, A uniquely generates B, target empirical failure does not falsify A); symbiosis (bidirectional necessity, synchronous generation/failure, same layer/goal/boundary). All include participant P_id, participant independence, R(Sn)-from-P_id and snapshot-binding obligations.
- Added proof_target_assignment_digest, content-addressing relation_kind + R(Sn) basis digest + obligation manifest + required proof refs. This allows ProofTargetContract.expected_assignment_digest to bind the exact ecological proof obligations while keeping relation kind excluded from the R(Sn) basis itself.
- CI run 51067297363, source/test commit dffa629c26b8cdd75030236586777f70009beb0f16b1dfed375026da7a03cec5: Python 3.11/3.12/3.13 each 607 passed, 3 skipped; PostgreSQL 16 43 passed. All four jobs succeeded.
## Signed ProofTargetContract bridge for ecological relation obligations

- Added build_ecological_relation_proof_target_contract. It accepts only PRECONDITIONS_READY_FOR_PROOF_CHECK results, requires a signer capability, and signs a ProofTargetContract with expected_effect `ECOLOGICAL_RELATION:<kind>:PROVEN`, expected_assignment_digest equal to the exact proof_target_assignment_digest, and required_assumption_refs equal to the canonical proof refs.
- This bridges ecological relation proof obligations into the existing ProofTargetContract / ProofReplayBundle path without claiming the relation is already proven. The target contract's signature/authority is still independent from the proof certificate that must establish the relation.
- Added tests for signed contract creation, immutable store persistence, HMAC authority verification, exact assignment/assumption binding, and rejection of unresolved preconditions.
- Exact source/test commit 204493161de362d50319c3d3606f3551015aa763b2a0843a05a5c1a0738fab8a validated by CI run 51068203533: Python 3.11/3.12/3.13 each 609 passed, 3 skipped; PostgreSQL 16 43 passed. All four jobs succeeded.
## SIR/0.2 ecological relation integration

- SIR/0.2 relation validation now recognizes the four first-wave ecological relation kinds and routes them through EcologicalRelationProofInputs rather than treating them as generic unknown relation types.
- The SIR relation assertion carries participant P_id and independence proof refs, R(Sn) proof refs, transition-specific proof refs, and exact scope/domain-rule/parameter-boundary digests. Participant refs are derived from the assertion's source/target structure refs; evidence digest is taken from the SIR itself.
- Validation compares relation proof inputs against context-provided scope_snapshot_digest, domain_rule_snapshot_digest and parameter_boundary_digest; evidence digest must match the SIR evidence snapshot. Mismatches are hard issues.
- A relation can pass precondition shaping only if its signed ProofTargetContract is present, signature verifies under the supplied verifier, and tenant/scope/target/semantic-version/expected-structure/effect/assignment digest/assumption refs all exactly match the relation's proof obligation manifest.
- Even after the target contract verifies, SIR/0.2 deliberately returns SIR_V2_ECOLOGICAL_RELATION_PROOF_REPLAY_REQUIRED and remains non-admissible. This is the correct boundary until the proof certificate is independently replayed by the isolated checker; a signed target contract alone is not proof of the relation.
- Tests cover missing target context, signed target contract binding, proof-replay-required non-admissibility, and snapshot mismatch. A first test run failed because the synthetic relation referenced an evidence ID absent from its evidence snapshot; the fixture was corrected to use no unsupported evidence ref.
- Exact source/test commit 78ec3f42269d897776983bbf7e91843513d7f7ddeb9c2c908cc20a8a9c2f8446 validated by CI run 51069610340: Python 3.11/3.12/3.13 each 611 passed, 3 skipped; PostgreSQL 16 43 passed. All four jobs succeeded.
## Relation-constraint-aware independent proof replay

- The finite compositional checker previously rejected every non-empty relation_constraints_digest, which meant it could not independently replay a proof instance whose new local scope introduced a typed relation constraint.
- _scope_replay_compatible now allows only (a) unchanged relation-constraint digests, or (b) a one-way transition from an empty old relation-constraint digest to a non-empty new digest that exactly equals the signed ProofTargetContract.expected_assignment_digest. Arbitrary relation-constraint changes remain rejected/inconclusive.
- The checker now loads and verifies the target contract before scope-compatibility evaluation. It checks contract ref, tenant, scope, target and semantic version, then enforces the relation assignment digest binding. The same verified target object is reused during final root-output checks.
- ProofReplayInputBundle.validate applies the same invariant: if the new LocalScope has relation constraints, its relation_constraints_digest must exactly equal the signed target contract expected_assignment_digest.
- Added tests: unbound relation constraint scope digest fails; target-bound relation constraint scope addition can replay successfully; bundle tampering of the relation digest is rejected. The proof certificate root assignment digest must still match the signed target assignment digest and its required assumptions.
- This creates the first end-to-end binding chain from ecological precondition manifest -> proof_target_assignment_digest -> signed ProofTargetContract.expected_assignment_digest -> LocalScope.relation_constraints_digest -> ProofReplayInputBundle -> independent checker -> root output assignment digest.
- Exact source/test commit 57bdc020f3e87e7485abf2832e7b476900c5db02bb9853da1ac9db6a15c88f97 validated by CI run 51070908074: Python 3.11/3.12/3.13 each 613 passed, 3 skipped; PostgreSQL 16 43 passed. All four jobs succeeded.

## ProofTargetContract assignment-domain separation and replay schema v2

### Defect discovered and corrected

The previous ecological bridge overloaded `ProofTargetContract.expected_assignment_digest` with two unrelated meanings:
1. the digest of the proof's final output assignment; and
2. the digest binding the local scope's ecological/relation-constraint obligation set.

The compositional checker correctly compares `expected_assignment_digest` to the final certificate root output assignment. Reusing that field for the relation-constraint digest made the ecological contract impossible to satisfy whenever the two digests differed, and obscured the distinction between what is being proven and which constraints govern the proof.

### Implementation

- Added the separately signed `relation_constraint_assignment_digest` field to `ProofTargetContract`, including canonical body, content address, validation, HMAC signing and Ed25519 signing.
- Ecological relation contract builder now binds `proof_target_assignment_digest` into `relation_constraint_assignment_digest`; it leaves `expected_assignment_digest` empty unless a proof-output assignment is independently specified.
- `FiniteRuleCompositionalCertificateChecker` now uses the dedicated relation field for scope-compatibility and relation-constraint checks, while preserving `expected_assignment_digest` exclusively for the certificate root output assignment.
- `ProofReplayInputBundle.validate` checks the new dedicated field against `LocalScope.relation_constraints_digest`.
- SIR/0.2 ecological relation validation checks the dedicated relation field against the precondition assignment digest.
- Proof replay bundle schema was bumped from `lcse-proof-replay-input/1` to `lcse-proof-replay-input/2`; process envelope remains `LCSE-PROOF-CHECKER/2`.
- Added tests for independent Ed25519/HMAC binding, malformed relation digest rejection, bundle mismatch rejection, SIR binding, and a compositional replay where the relation-constraint digest deliberately differs from the final output-assignment digest.
- Corrected an open-domain pipeline test to preserve the claim-subject target identity; ecological relation IDs are constraints over that target, not replacements for the request's target identity.

### Verification

- A transient test failure exposed two stale assertions/fixtures after the field split; these were corrected without weakening any acceptance condition.
- Exact source/test HEAD: `583dc010150d90ca9fd36e70d897dc97e94409ffee78c96ca2cadf8220168e91`.
- CI run `51094161279`: Python 3.11, 3.12 and 3.13 each `618 passed, 3 skipped`; PostgreSQL 16 `43 passed`; all four jobs succeeded.
- This validates the schema split and the existing finite-rule replay path. It does **not** mean the ecological relation's own semantic obligations have been independently proven: current OpenDomainPipeline intentionally returns UNKNOWN / proof-replay-required for ecological constraints, and the generic finite-rule checker does not yet interpret the ecological proof-obligation manifest as relation-specific semantics.

### Next work (do not skip the semantic boundary)

1. Design an explicit ecological-relation proof artifact and independent checker contract, separate from generic finite-rule output assignment. It must bind relation kind, participants, R(Sn) basis, proof-obligation manifest, required proof refs, scope/evidence/revocation/rule snapshots, and the target relation identity.
2. Extend ProofReplayInputBundle v2 only with a versioned typed ecological proof artifact (or a separately versioned bundle schema); do not treat `required_assumption_refs` as if their presence proves their contents.
3. The independent checker must resolve every obligation to certificate nodes/evidence and replay each relation-specific predicate. Missing/unknown/conflicting/revoked evidence returns UNKNOWN/CONFLICT/INCONCLUSIVE as appropriate; no LLM label or opaque proof-ref string may authorize a relation.
4. Only after independent replay succeeds may the relation gate become TRUE/admissible. Preserve the current fail-closed behavior until then.
5. Keep generic `expected_assignment_digest` and `relation_constraint_assignment_digest` separate in every SIR, bundle, checker, store and migration path. Never recombine them.


## Typed ecological relation replay artifact and Proof Replay Bundle v3

- Added `ecological_relation_replay.py` with `EcologicalProofObligationBinding` and content-addressed `EcologicalRelationProofArtifact`.
- The artifact binds tenant/scope/relation identity, relation kind, canonical participant set, R(Sn) basis digest, ecological proof-target assignment digest, exact proof-obligation manifest, required proof refs, stable scope-basis digest, raw evidence snapshot digest, full rule-registry snapshot digest, certificate digest, and obligation-to-certificate-node bindings.
- Each obligation binding requires unique certificate node refs, canonical required proof refs, exact `ECOLOGICAL_OBLIGATION:<kind>:PROVEN` effect, and expected node output digests. Validation requires the mapped proof refs to cover the complete required proof-ref set and prohibits node reuse across distinct obligations.
- Against the frozen scope/evidence/rule/certificate/target-contract inputs, artifact validation checks exact relation constraint identity and manifest, the stable `relation_basis_digest` (which excludes relation constraint and target contract to avoid a content-addressing cycle), tenant and snapshot digests, certificate digest, target contract's signed artifact digest, and each referenced node's effect/output digest/required snapshot and relation assignment fields.
- Added `ecological_relation_artifact_digest` to signed ProofTargetContract body and both HMAC/Ed25519 signers. The ecological target-contract builder accepts the artifact digest. The digest is signed and content-addressed.
- ProofReplayInputBundle now carries a tuple of typed ecological artifacts; schema bumped to `lcse-proof-replay-input/3`. Bundle validation requires exactly one artifact for the currently supported single ecological constraint per target contract, validates it against all bundle inputs, rejects orphaned artifacts/contracts, and fails closed if an ecological target contract is present without an artifact. Builder accepts the optional artifact tuple.
- The artifact model deliberately does not itself make a relation admissible. The isolated finite-rule checker must still replay all certificate nodes and the artifact must validate before the bundle can be accepted. A future trusted ecological rule profile/registry must ensure each named obligation is mapped to an approved, versioned semantic rule; opaque references and self-declared output effects are not a trust root.
- Added tests for artifact content addressing, exact obligation/proof-ref coverage, node non-reuse, invalid effects, and target-contract artifact digest signature tampering.
- Exact source/test HEAD: `91d6970b113ffd05efe025a093e898e09dbefffc82464b390c9ce41172d5ae8d`.
- CI run `51095967983`: Python 3.11/3.12/3.13 each `622 passed, 3 skipped`; PostgreSQL 16 `43 passed`; all four jobs succeeded.

### Remaining ecological replay integration gaps

1. Add a trusted, versioned ecological rule profile mapping each obligation kind to approved rule identities/digests and semantic versions; the checker must pin this profile independently, not trust the artifact's own mapping.
2. Add end-to-end fixtures that build a real ecological artifact from preconditions, certificate DAG, signed rule snapshot and immutable scope/evidence snapshots, then round-trip it through ProofReplayInputBundle v3 and the subprocess worker.
3. Add certificate/evidence revocation and local-scope invalidation tests for every mapped obligation.
4. Integrate the artifact into OpenDomainPipeline's relation gate. Until the independent worker returns PASS for the exact bundle and the trusted ecological profile validates, the gate must remain UNKNOWN/INCONCLUSIVE and must not generate/admit candidates.
5. Multi-constraint ecological bundles are intentionally rejected for now; introduce a signed manifest root before supporting multiple relation artifacts under one target contract.


## Checker CLI bundle-v2 recovery and protocol closure — 2026-12-23

### Defect found by source-level audit

The process adapter and bundle builder already emitted `LCSE-PROOF-CHECKER/2` requests carrying `input_bundle`, and the bundle contract was at schema v3. However, the shipped `checker_cli.py` entrypoint still accepted only the V1 metadata envelope and called `check_with_certificate`. Therefore a deployment using the repository's CLI as its process entrypoint could not consume the exact v2 bundle emitted by the worker. The earlier checkpoint's statement that the process protocol was integrated was too broad: the parent-side adapter was V2-capable, but the CLI entrypoint was not.

### Changes on the primary research branch

- Added strict `decode_bundle_request`: exact envelope fields, V2 protocol pin, bounded nonblank idempotency key, canonical `ProofReplayInputBundle.from_payload` hydration, bundle schema/digest validation, task/plan/proof/certificate identity checks and scope-digest binding.
- `handle_request` now routes V1 to `check_with_certificate` and V2 to `check_with_bundle`; it does not silently downgrade V2 to V1.
- V2 response requires the checker decision to echo the exact input bundle digest; the CLI includes that digest in the V2 decision envelope. Missing or substituted digest fails closed.
- Checker factory loading now permits a bundle-only checker implementation, while each request still requires the exact interface for its protocol.
- Added CLI tests for V2 dispatch, digest echo, digest substitution rejection and bundle-only factory support. Existing V1 tests remain in place.
- Source/test commits: `bf648f7` (V2 decode/routing), `bcc2511` (bundle-only factory), `9e6ee0b` (V2 CLI tests). Validation: CI run `51105855797` on source/test HEAD `9e6ee0b` completed successfully. Python 3.11/3.12/3.13 each `627 passed, 3 skipped`; PostgreSQL 16 `44 passed`; all four jobs succeeded. The subsequent HEAD `c8aab0f` changes only this checkpoint document.

### Remaining hard boundary

This closes a concrete protocol-entrypoint mismatch; it does not by itself make ecological relation proofs admissible. The deployed factory must still supply an independently governed checker implementation that validates the complete bundle, target/evidence/rule/revocation/scope trust, and relation-specific semantics. The repository's generic finite-rule checker and artifact structure do not constitute an approved ecological semantic rule profile. OpenDomainPipeline must remain fail-closed for ecological constraints until that independent profile and its proof replay are verified, and a revalidation PASS produces a new-scope proof.


## Bundle-aware checker and ecological semantic-profile gate — 2026-12-23

### Bundle-aware in-process checker

- Added `FiniteRuleCompositionalCertificateChecker.check_with_bundle`.
- It pins the exact `trust_profile_ref`, checks plan/task/proof/certificate equality, independently re-reads the tenant evidence snapshot, full rule registry snapshot and signed target contract, and compares them with the bundle. Volatile top-level `created_at` fields are excluded from snapshot comparison; all content, tenant, receipt and digest fields remain compared.
- It requires both old/new committed scope snapshots to be independently resolved and compared. Missing resolver, missing scope refs or mismatch returns INCONCLUSIVE.
- It checks every certificate rule node against the bundle's validated exact rule artifact before invoking the ordinary compositional replay.
- Ecological artifacts require a configured `ecological_relation_profile_verifier`; absent verifier returns INCONCLUSIVE. The optional verifier is a trusted deployment capability, not a self-authorizing field in the artifact.
- PostgreSQL runtime factory accepts and validates the ecological profile verifier and pins the configured bundle trust-profile ref in the compositional checker.

### Independent worker ecological rule profile

- The isolated reference worker's deployment-controlled HMAC trust profile now accepts optional `ecological_rule_profiles`.
- Each relation-kind profile declares the exact obligation-kind set; each obligation maps to approved `(rule_ref, rule_version, rule_digest)` triples.
- Artifact obligation bindings must match those pinned triples. Missing relation profile -> INCONCLUSIVE; mismatched obligation set/rule binding -> FAIL. If exact mapping matches, the worker still replays all finite-rule certificate nodes, source evidence, revocation receipts, full rule snapshot and signed target contract before returning PASS.
- This replaces the previous blanket ecological-artifact block with a real, explicit trust-profile gate. The HMAC file-based profile is a reference trust root only; production requires independently governed signed profile publication, PKI/KMS/HSM, rotation/revocation and audit.
- The OpenDomainPipeline still deliberately keeps ecological constraints UNKNOWN until a full end-to-end admission integration is completed.

### Checker CLI protocol recovery

- Parent subprocess adapter, checker CLI and worker now have explicit V1 metadata and V2 full-bundle routes. V2 never downgrades to V1 and must echo the exact bundle digest.
- Added strict V2 payload hydration via `ProofReplayInputBundle.from_payload`, task/plan/proof/certificate identity checks, bundle-only checker factory support and digest-substitution rejection tests.

### Validation

- Exact source/test HEAD: `886da1621fdac9aa543b9ca2e1f0e48345e61312ea2b8a8110cfd44359a95328`.
- CI run `51107583424`: Python 3.11/3.12/3.13 each `631 passed, 3 skipped`; PostgreSQL 16 `44 passed`; all four jobs succeeded.
- Earlier failed run `51107330800` exposed a misplaced initialization block in the HMAC profile and an incomplete fake profile in a unit test. Both were corrected before the successful exact-HEAD run above. Do not cite the failed run as current status.

### Next engineering stage

1. Complete trusted ecological profile governance and create real end-to-end fixtures: preconditions -> signed target contract -> immutable artifact -> v3 bundle -> isolated checker -> signed receipt -> new-scope proof.
2. Build the relation replay coordinator that registers proof-revalidation plans, executes leased independent checker tasks, persists PASS-generated new-scope proofs, and exposes a verifiable result to the admission gate.
3. Integrate that coordinator with OpenDomainPipeline without accepting historical-scope proofs as current-scope proofs and without bypassing the current UNKNOWN gate.
4. Add revocation/scope-change races and crash recovery around relation replay and admission.
5. Continue production readiness: public-key trust roots, sandbox/network isolation, real provider/readback, cross-store outbox/atomicity, operational deployment and security/SLO testing.


## Durable ecological relation replay coordinator — 2026-12-23

- Added `EcologicalRelationProofReplayService` and `EcologicalRelationReplayResult` in `src/lcse_nextgen/ecological_relation_replay_service.py`, exported from the package API.
- The service requires the new relation-bound LocalScope to already be committed in the tenant's LocalScope store. It rejects missing tenant contexts, mismatched worker/store wiring, store integrity failures, unbound relation target scopes and task counts above the configured bounded limit.
- It builds the existing deterministic ProofRevalidationPlan from historical-scope proofs and the explicit ScopeExpansionDelta; it does not mutate or widen the historical proof.
- It registers the plan durably, invokes the existing lease-aware ProofRevalidationWorker, reads back every task outcome, verifies the revalidation store's signed receipts with the worker's configured receipt verifier before and after replay, and accepts only PASS outcomes bound to the exact plan/task/historical proof.
- Each new-scope proof is persisted into the already committed new-scope head and read back exactly. Non-PASS, missing outcomes, mismatched outcomes, worker errors, persistence failures or integrity failures never produce a replay_passed result. The result property is deliberately named `replay_passed`, not `admissible`: replay success is not itself an OpenDomainPipeline admission decision.
- Added unit tests for PASS -> new proof persistence/readback, INCONCLUSIVE -> no new proof persistence, and rejection of uncommitted/unbound relation scopes.
- Exact source/test HEAD: `d7fdd9ca8bd8491d2b0da76dde01711a26faa88a11c4d1ab31faf0b2041ce4de`.
- CI run `51108966286`: Python 3.11/3.12/3.13 each `634 passed, 3 skipped`; PostgreSQL 16 `44 passed`; all four jobs succeeded.

### Remaining integration boundary

The replay coordinator is a durable orchestration layer, not yet the OpenDomainPipeline ecological gate. The next step is to let the pipeline consume a verified replay result only after it rechecks the exact signed target contract, artifact digest, task receipts and new-scope proofs against its own tenant/scope context. Until that gate integration is complete, ecological relations remain UNKNOWN/INCONCLUSIVE and candidates are not admitted on the basis of this service alone.
