# Structural Relation Model and R(Sn) — 2026-12-22

## 1. Keep three layers distinct

1. **Basic typed relations** describe how two or more structures are related in a computation. The theory source lists composition, subordination, dependency, constraint, mutual exclusion, equivalence, substitution, mapping, cooperation, competition, causality, temporal and spatial relations. These are not mere labels: each needs a typed signature, endpoint roles, scope, context, evidence, validity conditions and relation-specific constraints.
2. **Ecological relation patterns** describe higher-order relations among independently anchored structures. The source explicitly enumerates fourteen forms: environment derivation; environment evolution; necessary causal-position generation; set; boundary exclusion; binary opposition; correspondence mapping; isomorphism; interaction; symbiosis; family structure; parasitism/control (one numbered form in the source); recursive/self-referential feedback; and logical absolute domain. The fourteenth, logical absolute domain, is not an ordinary same-rank relation: the source marks it as a reserved independent-rank placeholder until its structural self-proof is complete, and prohibits it from participating in same-rank ecological relation operations. The registry therefore marks it RESERVED_NON_OPERATIONAL.
3. **R(Sn) relation-constraint conditions** are the conditions required for a particular relation to hold in a declared local structure. They are separate from P(S), which anchors an individual structure's identity. A relation can be declared while its validity remains UNKNOWN or CONFLICT.

## 2. Existing implementation assets

- `model.RelationAssertion` already represents a relation as an object with relation ID/type, source and target structure references, scope, evidence, validity and parameters.
- `relation_constraints.RelationGraphSnapshot` builds a finite relation matrix from scoped signed evidence; missing evidence remains UNKNOWN rather than closed-world FALSE.
- `RelationConstraint` and `evaluate_relation_constraints` currently implement edge required/forbidden, functional, total, irreflexive, symmetric and acyclic checks.
- This continuation adds reflexive, asymmetric, antisymmetric and transitive constraints. Asymmetry and antisymmetry are intentionally distinct: asymmetry forbids self-edges; antisymmetry constrains reciprocal edges only between distinct objects.
- relation_semantics.py now provides a versioned schema-only registry for the thirteen basic typed relation kinds and an explicit fourteen-form ecological taxonomy. A resolved basic relation contract means only that its declared signature/cardinality/context shape is recognized; it is not proof of the relation's truth conditions or ecological derivation. SIR/0.2 keeps recognized-but-unformalized relations non-admissible and unknown relation labels unresolved.
- The finite graph has an explicit edge-cell bound; transitivity additionally has a triple-evaluation budget.

## 3. Semantic limits of the current implementation

The finite graph constraint engine evaluates generic mathematical properties of an evidence-bound relation matrix. It does not yet assign domain semantics to all basic relation types or implement all ecological relation derivation rules. In particular, it does not prove that an edge is composition, causality, temporal, spatial, substitution or isomorphism merely because an arbitrary relation label was attached.

The current `SIR/0.2` validation checks relation IDs, scope and endpoint existence and commits relation content into the canonical SIR hash. Its backend preservation certificate currently treats detailed relation semantics as integrity-bound-only, not as fully lowered executable semantics.

## 4. Required typed relation contract

Before freezing a relation enum or compiler mapping, define a versioned `RelationSemanticContract` with:
- canonical relation kind and semantic version;
- source/target role signatures and cardinality;
- directionality, symmetry and permitted self-reference;
- scope and temporal/spatial context requirements;
- evidence and proof obligations for relation establishment;
- relation-specific R(Sn) constraints;
- composition/interaction laws and conflict behavior;
- allowed structural change and invalidation policy;
- UNKNOWN, CONFLICT, OUT_OF_SCOPE and RESOURCE_LIMIT handling;
- source provenance and independent checker reference.

Do not infer a relation from co-occurrence, correlation, adjacency or an LLM label. A proposed relation remains a candidate until its contract and evidence obligations are satisfied.

## 5. Next implementation sequence

1. Crosswalk every `RelationAssertion` producer/consumer and current relation-type string before enforcing a closed enum.
2. Introduce a versioned registry of relation semantic contracts while retaining compatibility for unknown relation kinds as explicitly unresolved, not silently accepted.
3. Bind each SIR relation to its semantic contract snapshot and relation-specific R(Sn) obligations.
4. Independently evaluate contract compatibility, endpoint typing, evidence closure and scope validity.
5. Add relation-specific conformance tests and adversarial tests for missing, conflicting, stale and revoked evidence.
6. Only after these checks exist, lower relation operations into backend-neutral execution contracts and promote relation semantics out of the integrity-bound-only list.