# SIR/0.2 Semantic Preservation Scope — 2026-12-22

## Purpose

This note makes an important assurance boundary explicit. SIR/0.2 is a typed, admissibility-checked structural operation IR. Its backend certificate must not imply that every field has already been lowered into executable backend semantics.

## Semantic-preservation claims currently checked

The current `SemanticPreservationCertificateV2` independently rechecks:
- exact SIR hash and evidence snapshot digest binding;
- execution plan, plan-context and operation-snapshot digest binding;
- scope and target identity/version anchoring;
- classification of all constraints into identity/task/environment groups;
- one typed atom AST per constraint, with schema and DSL type-check binding;
- source-map coverage of constraints and source references;
- coverage of ThinkGraph operation IDs by declared backend requirements;
- backend profile/capability match and signed registry snapshot digest;
- presence of readback contracts.

These are real integrity, admissibility and mapping-coverage checks. They do not by themselves prove that an arbitrary backend implements the same mathematical relation or operation semantics.

## Integrity-bound-only fields

The backend certificate now explicitly lists fields that are committed by the canonical SIR hash but are not yet fully translated into backend executable semantics:
- typed relation semantics;
- Event lifecycle semantics;
- proof-obligation discharge semantics;
- readback contract details and observer semantics;
- Nmind operation semantics and their pre/postcondition execution;
- target contract semantics;
- abstraction-layer and precision-policy semantics;
- source provenance content correspondence.

Changing any of these fields changes the SIR hash and invalidates the certificate. This is integrity binding, not semantic equivalence. A later compiler release may move a field from this list into the independently demonstrated semantic-preservation set only when a typed lowering rule, backend contract, executable conformance test and independent verifier exist.

## Required next stages

1. Define a versioned relation algebra and relation-specific proof obligations; preserve relation kind, direction, arity, endpoint identity/version, scope, temporal binding, evidence and composition law.
2. Define operation semantics as a typed contract: input/output structure types, preconditions, postconditions, state transition, identity-change policy, side-effect class, idempotency, compensation, resource bounds and termination.
3. Define target and Event lifecycle semantics, including success, failure, ambiguity, cancellation, conflict and recovery.
4. Define readback semantics and bind observation method, trust root, observed identity/version/state hash, freshness, and independent verification.
5. Lower the above into a backend-neutral executable contract before backend-specific code generation.
6. For each backend family, supply a conformance suite and independent semantic verifier; include differential tests against the reference interpreter.
7. Only then promote the relevant fields from integrity-bound-only to semantically preserved.

## Assurance language

Do not call the current certificate a proof of complete Genesis Compiler semantic preservation. Accurate description: it certifies SIR/0.2 admissibility and a bounded set of identity, evidence, planning, constraint, provenance-index, operation-coverage and backend-registry bindings, while explicitly committing additional fields by SIR hash only.

Production acceptance also requires independently provisioned trust roots, KMS/HSM, hardened execution isolation, real providers, independently sourced readback, distributed consistency, chaos/recovery, observability and security review.