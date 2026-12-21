# LCSE Proof Certificate v1 — Architecture Proposal

Status: design proposal only. No v1 certificate schema, certificate store or complete independent proof algorithm is claimed implemented by this document.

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

## 7. Current implementation gap

Current `LocalProofRecord` stores certificate_digest and checker-version metadata, but not the certificate body or a certificate_ref-backed artifact store. The subprocess adapter currently sends plan/task/proof metadata; it does not load a canonical proof certificate. Therefore it is a process boundary adapter only, not yet an independently replayable proof system.

## 8. Implementation sequence

1. Freeze schema and canonicalization tests.
2. Add ProofCertificate model and structural/DAG validator.
3. Add content-addressed in-memory test store and PostgreSQL tenant-scoped immutable store.
4. Extend LocalProofRecord with certificate_ref and schema version, preserving explicit legacy handling.
5. Extend ProofRevalidationCheckerExecutor to fetch, verify and pass certificate artifacts.
6. Extend subprocess protocol with certificate payload and strict size budget.
7. Implement a small deterministic RuleProtocol evaluator subset; all unsupported rules return INCONCLUSIVE.
8. Differential, mutation, fuzz, replay, scope-drift and adversarial certificate tests.
9. Only then consider production checker approval.

This proposal does not authorize treating the finite-rule checker or structural operation checker as a complete general proof checker.
