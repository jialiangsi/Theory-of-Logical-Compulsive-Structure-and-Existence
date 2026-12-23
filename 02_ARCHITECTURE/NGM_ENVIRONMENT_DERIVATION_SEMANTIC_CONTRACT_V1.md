# NGM Environment Derivation Relation Semantic Contract V1

**Status:** DESIGN CONTRACT — NOT FORMALIZED  
**Relation kind:** `ENVIRONMENT_DERIVATION`  
**Operational availability:** `DECLARED_NOT_FORMALIZED`  
**Purpose:** Define the exact proof obligations and acceptance boundary before implementing an independent semantic checker. This document does not authorize changing the relation availability to `FORMALIZED`.

## 1. Theoretical invariants

The contract follows the relation-level principles in *逻辑结构运算体系核心本质解构* and the relation discussion in *爱与存在——逻辑迫使性结构存在论*:

1. A participant's structural identity `P_id(S)`, the relation `R(Sn)`, and the relation-constraint set `C` are different typed objects. A relation is not a component of either participant's core identity.
2. The source participant `A` and each derived participant `B_i` must have independently established structural identities. The relation cannot be used as evidence of the identities from which it is supposedly derived.
3. The source core identity of `A` is preserved by the derivation. The derived structure `B_i` is independently identifiable and is not silently absorbed into `P_id(A)`.
4. The environment parameter set `E` must be explicitly anchored to the declared scope and evidence snapshot. An observed correlation or a name-only environment reference is not a derivation proof.
5. The defining necessity condition is: under the declared boundary, denying the derived structure entails collapse of the source structure's core identity, written `¬B_i ⇒ CA(A)`. This is stronger than temporal succession, association, correlation, or a prediction that B is useful to A.
6. The relation constraint set `C = {c_1, …, c_n}` is external to participant identity. Each element must be necessary and non-substitutable; no redundant element may be retained merely because it is present in the data.
7. The relation conclusion, its constraint set, and the proof of the relation must not be smuggled into the premises that establish participant identity. This prevents circular identity construction.

These are semantic conditions. Passing a schema or supplying a proof-reference string is only preparation for proof checking, not proof that any condition is true.

## 2. Typed relation boundary

The intended relation instance is:

`R_env(A, B_1…B_n, E, C | Ω, D_e, D_r, Γ)`

Where:

- `A`: source participant structure.
- `B_i`: one or more derived participant structures.
- `E`: anchored environment parameter structure.
- `C`: minimal relation-constraint set.
- `Ω`: frozen object, semantic, and evidence scope, including logic layer, precision, limiting standard, application range, time window, and rank.
- `D_e`: immutable evidence-snapshot digest.
- `D_r`: immutable domain-rule-snapshot digest.
- `Γ`: parameter-boundary digest.

All digests and participant references must be bound through the signed target contract, relation artifact, proof certificate, and run journal. Scope expansion creates a new proof obligation; it must not silently rewrite the original relation instance.

## 3. Required proof obligations

The current schema resolver emits the following common and relation-specific obligation kinds. Their names are identifiers, not proof results.

### 3.1 Common obligations

- `PARTICIPANT_P_ID_VALID`: every participant's P_id proof, identity contract, signed receipt, scope and revocation state are independently checked.
- `PARTICIPANT_IDENTITY_INDEPENDENCE`: participants are independently identifiable; one participant's identity is not inferred from the relation or another participant.
- `R_SN_DERIVED_FROM_PARTICIPANT_P_ID`: the relation is constructed from the independently established participant identities, not used to define them.
- `SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING`: all premises and conclusions are bound to the same declared scope, evidence snapshot, rule snapshot and parameter boundary.

### 3.2 Environment-derivation obligations

- `ENVIRONMENT_PARAMETER_ANCHORED`: the environment parameters are explicit, evidence-anchored, complete within the declared boundary, and not inferred from an unbounded or shifting domain.
- `SOURCE_CORE_PRESERVED`: the derivation preserves the source structure's core identity.
- `SOURCE_NON_ALIENATION`: the source is not transformed into a different or categorically alien structure by the derivation.
- `TARGETS_INDEPENDENT`: every derived target has its own independently established identity and is not a hidden component of the source identity.
- `TARGET_DENIAL_COLLAPSES_SOURCE_CORE`: for every target, the proof of denying that target entails collapse of the source core identity under the same scope and parameter boundary.

The resolver also requires an environment-parameter reference, source-core-preservation proof reference, source-non-alienation proof reference, participant-independence proof references, and one transition-necessity proof reference per target. These are proof inputs to replay, not truth flags.

## 4. Relation-constraint minimality

For each `c_i ∈ C`, the semantic checker must establish all of the following:

1. `c_i` participates in the relation's necessary derivation under the declared boundary.
2. Negating `c_i` independently collapses the relation or causes a specified participant identity collapse/category error.
3. No other `c_j` or alternative derivation can substitute for `c_i` while preserving the same relation conclusion and boundary.
4. Removing `c_i` changes the proof result; a duplicate or redundant constraint is rejected.
5. The proof of `c_i` does not use the relation conclusion as a premise.

A list of constraints, a count of constraints, or a Boolean `minimal=true` field is not a minimality proof. The checker needs an independently replayable negation/falsification witness for each element.

## 5. Proof and trust requirements

- `participant_p_id_proof_refs` are typed identity bindings. They are not ordinary local relation-obligation proof references.
- `required_proof_refs` contains the local relation-obligation proofs that the relation gate must replay. The artifact separately binds P_id references through `EcologicalParticipantIdentityProofBinding` and `EcologicalProofReferenceBinding`.
- Every obligation kind must have a typed `EcologicalProofObligationBinding` and corresponding certificate-DAG nodes.
- Each proof-reference node must bind the exact proof reference, certificate digest, participant, scope, and source type. The transitive dependency closure must be complete, bounded, acyclic, and independently replayed.
- The independent checker must verify the rule reference and rule digest against an immutable rule snapshot. A producer-supplied Boolean such as `source_core_preserved=true` is only an assertion and must never be accepted as proof.
- The relation artifact, target contract, P_id receipts, evidence snapshot, rule snapshot, and replay receipts must all be cross-bound. A mismatch is fail-closed.

The RuleProtocol examples in the source materials are useful as declarative rule/obligation names. Their Boolean-shaped fields do not, by themselves, constitute an independently replayable semantic proof.

## 6. Truth and failure policy

| Outcome | Required interpretation |
|---|---|
| `TRUE` / `SATISFIED` | Every common and environment-derivation obligation has passed independent replay under the same frozen scope and trust snapshot. |
| `FALSE` | A decisive, in-scope falsifier has been proved; absence of evidence is not enough. |
| `UNKNOWN` | Required evidence or proof premises are missing or insufficient. |
| `CONFLICT` | Valid evidence supports incompatible outcomes under the same declared boundary. |
| `INCONCLUSIVE` | The checker, rule pack, or proof closure is not yet formally available or cannot safely decide. |

The current NGM gate must continue to return non-admission while this semantic contract has no independently verified checker. In particular, `DECLARED_NOT_FORMALIZED` must not be overridden by a configuration flag or a successful schema-resolution result.

## 7. Mandatory falsifiers

The checker must reject or return the appropriate non-TRUE result when any of these is established:

- the source core changes during derivation;
- a target is part of the source's core identity rather than independently identifiable;
- the environment parameter is unanchored, incomplete, or outside the declared time/rank/precision boundary;
- denying a target does not entail source-core collapse;
- a relation-constraint element is redundant, substitutable, or not necessary;
- the relation or its conclusion is used circularly to prove a participant identity;
- a participant P_id receipt, identity contract, scope, certificate, evidence snapshot, or rule snapshot is mismatched, expired, revoked, or unverifiable;
- the proof graph is incomplete, cyclic, over budget, or contains an unbound dependency;
- evidence is contradictory or the declared scope is too narrow to decide.

## 8. Domain adapters and examples

The source material's asset-ownership/governance example is illustrative, not a universal rule. A domain adapter may supply axioms, evidence interpretation, and derivation witnesses for a particular application, but it must not weaken the common LCSE obligations or replace them with labels or Booleans.

The generic checker and the domain adapter must remain separate:

- the generic checker validates identity separation, scope binding, proof closure, necessity, non-circularity, and minimality structure;
- the domain adapter supplies formally specified domain rules and evidence interpretations;
- the independent replay kernel verifies the actual certificate DAG under a pinned rule snapshot.

A synthetic fixture can test checker mechanics. It cannot justify a production `FORMALIZED` designation for an actual domain.

## 9. Exit criteria for formalization

`ENVIRONMENT_DERIVATION` may move from `DECLARED_NOT_FORMALIZED` only after all of the following exist and pass:

1. A versioned semantic rule pack with explicit premises, inference rules, conclusions, and falsifiers.
2. A typed semantic witness schema covering every obligation above, including per-target and per-constraint witnesses.
3. An independent checker that does not trust producer-supplied outcome flags.
4. Certificate-DAG binding and transitive proof-closure replay for every witness.
5. Positive, decisive-negative, unknown, conflict, boundary-mismatch, circularity, substitution, and minimality adversarial tests.
6. A domain adapter with independently reviewable axioms and evidence rules for the claimed application domain.
7. A signed, immutable formalization record binding checker version, rule digest, schema version, and supported domain/scope.
8. Admission-gate tests proving that the relation remains blocked when any one obligation is missing, mismatched, expired, revoked, or unformalized.

Until these exit criteria are met, this document is a design contract and the relation remains non-operational for candidate admission.
