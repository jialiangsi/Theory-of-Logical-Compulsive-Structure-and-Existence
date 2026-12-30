# ODC-05 R02 — Shared Schema/9 Relation Artifact Contract Freeze

- Status: **R02 DESIGN CONTRACT FROZEN; IMPLEMENTATION NOT YET ACCEPTED**
- Date: 2026-12-31
- Authorized repository: `jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`
- Active branch: `research/r01-current-recovery-2026-12-29`
- Parent checkpoint: `afd8370676f5ad03eeef8da05d52bedab095d8d503b9b1bf2bd6d5c7504c2af8`
- Canonical owners: `relation_semantics.py`, `ecological_relation_semantics.py`, `ecological_relation_replay.py`; existing relation tests.
- Scope: one shared, versioned ecological relation artifact envelope; the only variant implemented in this increment is R02.

## 1. Source-theory invariants

R02 is not a synonym for environment change. It is the relation in which an already established source A, under an explicitly anchored environment transition, undergoes reorganization/collapse/breakage of its former minimum-complete P(S) core, causing irreversible category alienation and loss of A's former identity at the current logic layer; one or more successor structures B_i are generated with independently established P(S)/P_id and no identity inheritance from A. The transition is logically necessary within the declared finite model/evidence scope.

The exact nearest-neighbor boundary is:
- R01: A's former P(S) core remains complete and its identity is preserved; new independent B_i are added.
- R02: A's former P(S) core is broken and its identity/category is irreversibly alienated; B_i are new independent identities.
- Same-identity state/attribute update: insufficient for R02.

The V1.0 source text (printed pp. 658–661) requires R(S_n) to be derived from participants' exclusive P(S) boundaries and their inter-structure boundary, not by decomposing the relation name. Relation constraints remain external to each participant's P(S). Denying a retained necessary R(S_n) element must collapse the relation and independently establish the applicable participant identity collapse/category alienation or a typed category-boundary misalignment. Relation collapse and participant identity/category impact are separate proof facts.

## 2. Live code audit facts

At parent checkpoint `afd8370676f5ad03eeef8da05d52bedab095d8d503b9b1bf2bd6d5c7504c2af8`:
- `EcologicalRelationKind.ENVIRONMENT_EVOLUTION`, global ID 2 and work-unit R02 already exist.
- `EcologicalRelationProofInputs` already has partial R02 proof-ref slots: source-core-breakage, source-categorical-alienation, per-target identity non-inheritance, and transition-necessity refs.
- The resolver checks those refs, but `EcologicalRelationConstraint` and `EcologicalRelationPreconditionResult` do not carry a canonical R02 semantic transition frame; R02 information can be lost between input resolution and artifact construction.
- `verify_ecological_relation_semantics` dispatches R01 and bounded global #5/#6 only. R02 has no evaluator and remains fail-closed.
- Artifact schema/5–8 is R01-specialized: schema/5–8 require `EcologicalEnvironmentDerivationArtifactBinding`; schema/8 additionally requires R01-specific witness coverage and schema/7–8 role/subject validation. These contracts must not be relaxed or reinterpreted.
- Existing shared `EcologicalRelationObligationBinding`, source-attestation closure, ProofCertificateV2/V6, PostgreSQL store, Coordinator, AdmissionGate and SIR are the canonical shared path. No new engine/store/worker/admission/harness is authorized.

## 3. Schema/9 decision

Introduce **one shared discriminated relation artifact envelope** in the existing `ecological_relation_replay.py` artifact owner. Schema/9 is not a new R02-only artifact schema. It has:
1. The common immutable relation frame already represented by the artifact: tenant, scope, relation ref/kind, ordered participant identities, R(S_n) basis/assignment digests, obligation kinds/required proof refs, scope/evidence/rule anchors, ProofCertificateV2 digest, participant P_id bindings and typed source-proof bindings.
2. One `relation_semantic_binding` envelope with an explicit relation-kind discriminator, variant schema identifier, canonical typed variant body and content digest. A strict variant registry/parser validates that the discriminator, variant schema and concrete typed payload agree. Add R03–R11 variants to this same union/registry only when their work unit is active; do not create relation-specific artifact envelopes.
3. One generalized, versioned obligation-witness manifest for schema/9. It binds witness facts to the same relation frame and validates exact obligation-kind/subject coverage from the active relation contract. Keep the schema/8 manifest reader and R01 coverage validator unchanged.
4. A root-assignment commitment to the semantic-binding digest and witness-manifest digest, plus proof-reference frame binding to the same common frame. Proof refs remain single-source in the obligation bindings; the semantic binding carries typed transition facts and their digest, not a second mutable copy of the same proof-ref list.

Schema/8 remains a fully supported immutable legacy contract for R01. Do not migrate, rewrite, reserialize or silently reinterpret any accepted schema/8 artifact, certificate, digest, witness manifest or R01 root. New R02 artifacts use schema/9 only. Schema/9 must reject R01 payloads unless a separately versioned R01 schema/9 variant is deliberately introduced in a future change; this R02 increment does not do so.

## 4. R02 typed semantic-binding variant

The R02 variant must bind, at minimum:
- `source_ref` and one-or-more `successor_refs`, with exact participant coverage and no duplicate/alias identity;
- the complete existing `EcologicalEnvironmentParameterBoundaryV1` digest/body, preserving its baseline and expanded scope, object-domain, evidence and rule anchors, plus logic layer, precision, limiting standard, application range, time window and rank;
- an explicit ordered transition frame `Γ0 → Γ1`, including baseline/expanded anchor digests and a transition-order digest; no implicit ordering inferred from names or timestamps;
- the source's pre-transition P(S)/P_id identity projection digest and a separately typed source transition/category-alienation result digest. The latter is not asserted to be the same continuing P_id identity and must not be represented as an ordinary state update;
- independent successor P_id binding digests, one per successor, matched to the existing participant identity bindings;
- a digest of the R02 obligation/witness frame.

The following proof references remain in the single canonical `obligation_bindings` mapping (not duplicated as an alternative source of truth in the semantic binding): environment transition proof; source-core breakage; categorical alienation; each successor's independent identity; each successor's non-inheritance; per-successor transition necessity; R(S_n) establishment/minimality/non-substitution; temporal ordering; exact denial/collapse and A10-3 participant impact; dependency closure.

The common `EcologicalEnvironmentParameterBoundaryV1` may be reused as the environment anchor, but it is not itself proof of source identity evolution, core breakage, successor independence, non-inheritance or necessity.

## 5. Finite R02 obligation/witness contract

The active R02 obligation registry must cover:
- environment transition anchored;
- source identity before transition;
- source core breakage;
- source category/identity alienation;
- successor identity independence (per successor);
- identity non-inheritance (per successor);
- transition necessity (per successor or one explicitly justified shared necessity proof);
- R(S_n) derivation, establishment, minimality and non-substitutability;
- transition temporal order and scope/evidence/rule/parameter binding;
- exact denial of each retained R(S_n) element, relation collapse and independently evidenced participant CA/category-boundary impact;
- dependency closure.

Every witness entry is keyed by (obligation kind, exact subject ref); coverage must be exact, no missing or extra subject. The manifest and all witnesses are content-addressed and bound to the same Γ0→Γ1 frame. The finite candidate language, proof graph limits and resource budget remain explicit. Missing/incomplete evidence, unresolved category transition, scope drift or resource exhaustion returns UNKNOWN/INCONCLUSIVE, never FALSE or PROVEN.

## 6. Required R02 acceptance sequence

1. Typed input → precondition result → constraint preserves the exact R02 transition frame and recomputed assignment digest.
2. Schema/9 artifact serialization/deserialization and strict discriminant/variant validation; legacy schema/8 fixtures and digests remain byte-for-byte behaviorally unchanged.
3. Positive R02 case; nearest-neighbor R01 case (source core preserved); same-identity update counterexample; missing/tampered breakage, category alienation, successor P_id, non-inheritance, necessity, order, denial and A10-3 impact.
4. Scope/evidence/rule/parameter/time drift, source-attestation revocation, identity substitution, conflicting evidence, incomplete witness coverage and shared budget exhaustion fail closed.
5. Same schema/9 artifact through ProofCertificateV2 → isolated V6 replay → PostgreSQL digest/body/artifact-ref readback → existing Coordinator/AdmissionGate → exact SIR relation-gate binding.
6. Existing focused semantic/replay test owners, then required Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose CI. Freeze R02 immediately after all predicates pass; do not start R03 earlier.

## 7. Explicit non-goals

No R01 revalidation/rebuild; no schema/8 changes; no new certificate, proof engine, worker, source store, relation store, Coordinator, AdmissionGate, SIR or integration harness; no speculative implementation of R03–R11; no global relation scan. R08 arity ≥2 is addressed only when R08 becomes active. Global #5/#6 remain reused and #14 remains excluded from same-rank relation operations.
