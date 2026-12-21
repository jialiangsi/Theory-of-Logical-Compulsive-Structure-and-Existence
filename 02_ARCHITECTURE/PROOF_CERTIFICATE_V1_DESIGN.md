# LCSE Proof Certificate v1 — Architecture Proposal

Status: v1 structural certificate model, in-memory store, PostgreSQL immutable store and executor-to-subprocess artifact handoff are implemented in the research branch. The RuleProtocol evaluator and complete independent proof algorithm remain unimplemented; this document remains the architecture contract and extension proposal.

## 1. Purpose and theory alignment

The proof certificate is the machine-verifiable structural artifact between:
- P(S) structural reconstruction and the frozen local scope;
- RuleProtocol's versioned formal rule layer;
- SIR's future intermediate representation;
- independent checker execution and signed proof-revalidation receipts.

A certificate is not a natural-language explanation and not a model-generated PASS assertion. It is an immutable, content-addressed derivation graph whose rule semantics, scope, evidence and assumptions can be independently reconstructed.

## 2. Proposed canonical envelope

```json
{
  "schema": "lcse-proof-cert/1",
  "proof_ref": "proof:...",
  "scope": {
    "scope_id": "scope:...",
    "scope_digest": "64-lowercase-hex",
    "rule_protocol_digest": "64-lowercase-hex",
    "semantic_version": "sem:...",
    "object_domain_digest": "64-lowercase-hex",
    "evidence_domain_digest": "64-lowercase-hex",
    "rule_protocol_digest": "64-lowercase-hex"
  },
  "conclusion": {
    "structure_ref": "structure:...",
    "structure_type": "type:...",
    "canonical_payload": {}
  },
  "nodes": [
    {
      "node_ref": "proof-node:...",
      "rule_ref": "rule:...",
      "rule_version": "immutable-version",
      "rule_digest": "64-lowercase-hex",
      "input_node_refs": [],
      "evidence_refs": [],
      "assumption_refs": [],
      "output_digest": "64-lowercase-hex"
    }
  ],
  "root_node_ref": "proof-node:...",
  "dependency_refs": [],
  "evidence_refs": [],
  "assumption_refs": []
}
```

The final schema must use the repository's canonical ref and JSON validators. The example is explanatory, not an accepted schema.

## 3. Required invariants

1. **Content addressing:** canonical JSON digest determines `certificate_digest` and `certificate_ref`; the store verifies both on write and read.
2. **Proof/scope binding:** proof_ref and complete frozen scope digest are immutable; no certificate can be replayed against another scope.
3. **Acyclic derivation:** nodes are unique and topologically ordered; every input node reference resolves to an earlier node; root exists and is the only declared conclusion root.
4. **Rule pinning:** every rule_ref resolves to an immutable RuleProtocol version and rule-body digest; unknown or revoked rules return INCONCLUSIVE/FAIL according to explicit policy, never PASS.
5. **Evidence binding:** every evidence ref resolves to a verified, unrevoked record in the bound scope; payload digest and source authority are checked, not just reference existence.
6. **Assumption binding:** every assumption ref resolves to an explicit scope assumption; unbound assumptions fail closed.
7. **Structural output binding:** every node output is a canonical P(S) structure projection; output digests are recomputed by the checker.
8. **No executable payload:** certificates contain declarative structures and references, never arbitrary code or model-supplied executable functions.
9. **Deterministic result:** same certificate, scope, rule registry and evidence snapshot produce the same decision.
10. **Independent attestation:** checker identity/version and certificate digest are signed by a separate receipt signer (production KMS/HSM/PKI).

## 4. Checker result semantics

- PASS: all nodes replayed, all rule versions trusted, all premises/evidence/assumptions resolved, output and conclusion digests match.
- FAIL: a deterministic contradiction, invalid digest, invalid DAG, invalid binding or rule counterexample is established.
- INCONCLUSIVE: required evidence/rule/certificate data is unavailable, unsupported, over budget or outside the checker's implemented logic.
- CONFLICT: reserved for an explicit multi-source or structural conflict state; it must not be silently coerced to PASS.

A finite-domain rule proof remains bounded to its declared finite domain. It must never be promoted to an open-domain theorem.

## 5. Storage port proposal

`ProofCertificateStorePort.put(certificate)` and `get(certificate_ref)` should be content-addressed and idempotent. A PostgreSQL implementation should use:
- tenant RLS and FORCE RLS;
- immutable certificate rows;
- append-only audit events and per-tenant hash-chain head;
- least-privilege runtime grants;
- payload-size limits;
- digest verification on every read;
- explicit retention/archival and legal hold policy.

The LocalProofRecord should reference certificate_ref and certificate_digest; it should not duplicate mutable certificate content. The checker executor should load and verify the artifact before invoking the independent checker, then pass the complete certificate to the isolated process over stdin or a read-only artifact channel.

## 6. RuleProtocol and SIR relationship

RuleProtocol supplies the authority/versioned semantics for rule_ref. SIR should eventually provide a canonical typed projection for:
- P(S) structure and its five information elements;
- structural relations and dependency edges;
- operation preconditions/postconditions and constraint layers;
- evidence, assumptions and scope bindings;
- derivation node inputs/outputs.

The certificate schema must not invent semantics absent from RuleProtocol or SIR. It should reference exact versions and preserve unknown/underdetermined states.

## 7. Current implementation boundary

Implemented:
- `ProofCertificate` / `ProofCertificateNode` structural model with canonical content digest, derived `proof-cert:<digest>` reference, rule-body and RuleProtocol digests, DAG/topological/reachability checks, evidence/assumption set binding and strict JSON round-trip.
- `InMemoryProofCertificateStore` for tests/local runs.
- `PostgresProofCertificateStore` with tenant RLS, immutable rows, payload bounds, append-only per-tenant event chain and integrity audit.
- `ProofRevalidationCheckerExecutor` can fetch a certificate by the proof record's existing `certificate_digest`, verify proof/scope/dependency/evidence/assumption binding, and require a certificate-aware checker.
- `SubprocessIndependentProofChecker.check_with_certificate()` passes the verified content-addressed artifact to the child process.

Not implemented:
- deterministic RuleProtocol rule-body retrieval/evaluation and proof replay;
- a complete certificate-authoring/compiler pipeline from SIR/RuleProtocol;
- independent checker algorithm coverage for the full LCSE rule language;
- production KMS/HSM signing and deployment sandbox policy.

The certificate structure is now persisted and delivered to a checker, but a checker must not return PASS merely because the artifact is structurally valid. Until rule semantics are independently replayed, unsupported derivations must return INCONCLUSIVE. This is not yet a complete independently replayable proof system.

## 8. Remaining implementation sequence

1. Freeze the v1 JSON Schema and cross-language canonicalization vectors.
2. Implement immutable RuleProtocol artifact retrieval and verify each `rule_ref` + `rule_version` against `rule_digest` and `rule_protocol_digest`.
3. Implement a deterministic evaluator for a deliberately small, explicitly enumerated RuleProtocol subset; all unsupported rules return INCONCLUSIVE.
4. Bind evidence refs to active, verified, unrevoked evidence payloads and source-authority receipts.
5. Build the certificate authoring/compiler projection from SIR/P(S) and prove it emits canonical DAGs.
6. Add differential, mutation, fuzz, replay, scope-drift and adversarial certificate tests.
7. Add production KMS/HSM receipt signing and complete container/network/seccomp/cgroup sandbox deployment.
8. Only then consider production checker approval.

This proposal does not authorize treating the finite-rule checker or structural operation checker as a complete general proof checker.


## Implemented artifact-store and executor handoff

The v1 model now includes a top-level RuleProtocol digest and per-node rule-body digest. The PostgreSQL store persists and verifies these bindings, enforces a 16 MiB payload cap, uses tenant RLS and immutable rows, and maintains an append-only per-tenant hash chain. The executor resolves certificates by the LocalProofRecord's existing certificate digest and checks proof_ref, scope digest, dependency refs, evidence refs and assumption refs before invoking `check_with_certificate`.

The subprocess request now includes the complete verified certificate payload and its content address. A certificate-aware executor test verifies the artifact is delivered; a PostgreSQL test verifies concurrent idempotent insertion, tenant isolation and immutable runtime permissions.

CI checkpoint `3d1712e0`:
- NGM reference suite: 469 passed;
- Python 3.11/3.12/3.13: 430 passed, 3 skipped each;
- PostgreSQL 16: 34 passed;
- compileall and JSON validation passed.

The deterministic RuleProtocol evaluator and certificate-authoring/compiler path remain open. Structural validity and correct artifact handoff do not prove derivation semantics; unsupported rules must remain INCONCLUSIVE.


## Bounded checker implementation status

Added `FiniteRuleCertificateChecker` as the first deterministic proof-checking slice. It accepts only a single-node `ProofKind.INSTANCE` certificate with no external dependencies. It resolves an exact active signed rule version, checks the rule body digest and semantic version, verifies the finite-rule expression hash, and evaluates one assignment only inside the declared finite domain. It requires each cited evidence payload to attest the exact `lcse_fact` and detects active contradictory facts; unresolved conflicts are INCONCLUSIVE. Multi-node proofs and unsupported rule semantics are INCONCLUSIVE.

Added `PostgresEvidenceStore.snapshot_for_scope()` so the checker can load only the relevant tenant/claim/scope evidence slice after store-integrity verification. A PostgreSQL integration test confirms its projection matches the corresponding full-snapshot projection.

CI checkpoint `ecbb1076`: NGM 475 passed; Python 3.11/3.12/3.13 each 436 passed / 3 skipped; PostgreSQL 16 34 passed; compileall/schema checks passed.

This remains a narrow finite instance checker, not general proof replay or open-domain theorem verification.


### RuleProtocol digest interpretation

In the implemented v1 model, `rule_protocol_digest` is the canonical aggregate digest of the unique `(rule_ref, rule_version, rule_digest)` bindings actually referenced by the certificate. It is not a digest of the entire tenant rule registry. The checker resolves each exact rule version from the trusted RuleStore and verifies its body digest; future SIR/compiler versions may additionally bind a frozen global RuleProtocol snapshot reference.
