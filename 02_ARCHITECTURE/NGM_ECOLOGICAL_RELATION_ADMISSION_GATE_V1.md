# NGM Ecological Relation Admission Gate v1

Status: engineering design baseline; not a production-complete semantic engine.

## 1. Position in the LCSE architecture

This component is an engineering boundary inside the Logic Structure Computation branch. It does not implement the whole LCSE Theory, and it does not turn a typed relation label or a precondition manifest into a proven relation.

The dependency chain is:
1. LCSE Theory supplies the theoretical ontology and logical constraints.
2. The Logic-Compulsive Structural Reduction system supplies the common meta-logical reduction basis.
3. The Logic Structure Computation system represents scoped structures, P(S)-related identity/constraint obligations, and proof-bearing structural operations.
4. RuleProtocol/SIR and the middleware carry typed, versioned, evidence-bound operations.
5. The ecological relation admission gate is a bounded proof-admission boundary for selected relation forms. It is not a universal relation semantics engine.

## 2. Critical distinction: a proof reference is not a proof

required_proof_refs and assumption_refs are identifiers. Their presence in a scope or certificate does not establish the content, validity, or current-scope applicability of the referenced proof.

For an ecological relation to be admitted:
- The relation proof's historical LocalProofRecord must bind its dependency_refs exactly to the artifact's required_proof_refs.
- Every required proof reference must resolve to a historical proof record in the same tenant and expected old scope.
- Every required proof, plus the relation-root proof, must have a task in the same revalidation plan.
- Required proof tasks must be forced through independent replay even if ordinary impact analysis would classify them as PRESERVED_OLD_SCOPE_ONLY. Old-scope preservation is not permission to reuse a proof in a new scope.
- Every required task must finish with a signed PASS receipt bound to the exact proof, new scope, certificate and canonical replay-input-bundle digest.
- Every new-scope proof must be read back from the tenant-scoped LocalScope store and match its signed receipt.
- Dependency closure must be acyclic and bounded. Missing, duplicate, unresolvable, stale, non-PASS or unpersisted dependencies keep the relation INCONCLUSIVE.

The checker receipt proves that the configured checker replayed its exact bundle. The admission gate separately verifies that the bundle's proof obligations have a complete, current-scope proof closure. Neither a receipt nor an artifact alone is an admission decision.

## 3. Admission inputs and independent checks

The gate receives the committed OpenDomainScopeSnapshot, the exact EcologicalRelationConstraint, the replay result and the new-scope proofs. It reads authoritative state from:
- the signed ProofTargetContract store and pinned verifier;
- the immutable ecological proof-artifact store;
- the proof-certificate store;
- the proof-revalidation plan/task/receipt store and pinned receipt verifier;
- the LocalScope proof store;
- the evidence and rule stores used by the replay checker.

The gate must verify, under the authenticated tenant context:

0. The relation kind has an independently published and trusted semantic contract whose status is FORMALIZED. The current registry returns DECLARED_NOT_FORMALIZED for the first-wave ecological kinds; therefore the current implementation intentionally returns INCONCLUSIVE for all of them. A READY_FOR_PROOF_CHECK precondition result is not a formalized truth condition and cannot authorize admission.
1. Exactly one supported ecological constraint is present for this first-wave gate.
2. The target contract signature, validity interval, tenant, scope, target, semantic version, relation-assignment digest, artifact digest, expected effect and required assumptions match the committed scope and constraint.
3. The content-addressed artifact matches the constraint and the exact evidence/rule/scope snapshots and certificate.
4. The replay plan is for the exact new LocalScope and includes the relation-root proof and every required proof dependency.
5. The root historical proof certificate digest matches the artifact certificate digest, and its dependency closure matches the artifact's required proof references.
6. All required task records, outcomes and receipts are present, terminal PASS, plan/task/proof/scope bound, signature-valid, and carry a non-empty signed bundle digest.
7. Every new proof is present in the LocalScope store and is byte-for-byte equal to the corresponding replay outcome.
8. All trust stores pass integrity checks and all tenant contexts agree.

A generic checker without the pinned ecological obligation-to-rule profile cannot return ecological PASS. A schema-valid artifact is not proof of approved obligation semantics.

## 4. Status mapping

- SATISFIED / TRUE: only when every check above succeeds.
- INCONCLUSIVE: missing replay, missing dependency, invalid/expired trust, snapshot drift, unavailable readback, checker uncertainty, or any incomplete proof closure.
- FALSE: only an explicit independently verified refutation under an approved relation-specific rule profile. A generic proof-replay FAIL is not automatically a relation FALSE.
- CONFLICT: requires explicit positive and negative proof support under the configured evidence semantics; it is not inferred from a checker error.

All non-SATISFIED outcomes suppress candidate generation and admission.

## 5. Run and recovery semantics

The relation replay is a prerequisite phase: the new relation-bound scope is committed first, historical proofs are replayed into that scope, and the admission attempt is then submitted with the replay result and read-back new proofs.

An OpenDomainRequest.request_id identifies one immutable admission attempt. A blocked attempt is terminal and auditable. After proof replay or evidence/trust changes, the caller starts a new admission attempt with a new request ID; the prior attempt is never silently rewritten. Replay plan IDs and receipt digests provide correlation across attempts.

## 6. Initial supported scope and explicit limits

The first-wave ecological precondition resolver currently supports only:
- ENVIRONMENT_DERIVATION
- ENVIRONMENT_EVOLUTION
- NECESSARY_CAUSAL_POSITION_GENERATION
- SYMBIOSIS

Other named ecological relation kinds remain unresolved or reserved. LOGICAL_ABSOLUTE_DOMAIN remains non-operational and must not be instantiated as a same-rank ecological relation.

This gate does not claim open-world completeness, universal relation semantics, automatic discovery of all P(S), or proof of all real-world causal/ecological claims. At present, relation-semantic formalization itself is an upstream blocker, so no ecological relation kind is eligible for SATISFIED admission. It establishes a bounded, auditable local proof-admission path with explicit unknown/conflict handling.

## 7. Required acceptance tests

- Force replay of a required proof even when ordinary impact analysis would retain it as old-scope-only.
- Reject missing, duplicate, stale, cross-tenant, cyclic, or over-budget dependency closure.
- Reject a relation-root proof whose dependency refs differ from artifact required refs.
- Reject a replay result with missing/non-PASS tasks, unsigned or expired receipts, empty bundle digests, mismatched certificate digests, or failed readback.
- Reject expired/mismatched target contracts and artifacts bound to different snapshots.
- Confirm generic checker mode remains INCONCLUSIVE for ecological artifacts.
- Confirm no candidate generation or evidence admission occurs unless the gate returns SATISFIED.
- Exercise the full path with the independent checker process and PostgreSQL RLS/immutability stores, not only fake workers.

## 8. Compatibility warning: v1 is a fail-closed prototype, not the final V2 gate

This v1 document describes an external proof-registry closure approach. The current `ProofCertificateV2` model instead requires compositional dependencies to be internal DAG nodes and rejects non-empty external `dependency_refs`. The current ecological artifact v1 only records required proof refs as assumptions and does not map each ref to an independently checked proof node. Therefore the v1 external-LocalProofRecord closure path is not a valid production path for the current V2 certificate format.

Do not wire this v1 gate into a production candidate-admission path. It must be replaced or version-gated by a v2 gate that verifies the typed proof-reference-to-node bindings described in `NGM_PROOF_CLOSURE_BUNDLE_V2_REQUIREMENTS.md`. The current code intentionally blocks all relation kinds before SATISFIED because their semantic contracts are not formalized; the additional bundle incompatibility is a separate hard blocker.
## 8. Participant P_id prerequisite

An ecological relation scope must set identity_lock_required=true and identity_target_refs must cover every participant. Each participant receives a separate P_id reduction receipt/proof before candidate generation. The participant identity contract is not the same as the task proof target contract.

The ecological relation proof artifact must still bind and independently replay these P_id proofs as part of a complete multi-proof closure. The current bundle-v3 path is insufficient; until bundle v4 and FORMALIZED relation semantics exist, ecological admission remains UNKNOWN/INCONCLUSIVE.