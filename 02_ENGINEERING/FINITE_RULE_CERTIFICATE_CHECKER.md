# Bounded Finite-Rule Certificate Checker

Status: implemented reference checker for a deliberately narrow proof subset. It is not a general LCSE proof checker.

## Supported subset

`FiniteRuleCertificateChecker` accepts only:
- one certificate node;
- no internal premise-node edges;
- no external proof dependencies;
- one active, signed RuleRecord whose rule_ref/version/body digest match the certificate;
- one finite-rule/1 expression whose stored expression digest matches the RuleRecord;
- one assignment entirely inside the expression's declared finite domains;
- evidence records in the exact tenant/claim/scope snapshot, verified and active at check time;
- every referenced evidence payload explicitly attesting the same fact;
- assumptions explicitly present in the new LocalScope.

The certificate node output must be exactly:

```json
{
  "structure_ref": "structure:...",
  "assignment": {"field": "finite-domain-value"},
  "effect": "ALLOW"
}
```

Each referenced EvidenceRecord payload must contain:

```json
{
  "lcse_fact": {
    "structure_ref": "structure:...",
    "assignment": {"field": "finite-domain-value"},
    "effect": "ALLOW"
  }
}
```

The checker verifies the evidence store integrity, snapshot digest, source verification state, payload digest, validity interval and exact fact equality before evaluating the rule expression. The RuleRecord is resolved by exact `rule_ref` and immutable version through `PostgresRuleStore.get_rule()`, which verifies store integrity and publication authority. Rule body and RuleProtocol aggregate digests are pinned in the certificate.

## Decision behavior

- PASS only when the rule's finite predicate evaluates true for the evidence-attested assignment and all bindings are valid.
- FAIL when evidence is revoked/expired/invalid, the attested fact differs, the rule predicate is false, or a rule/body binding contradicts.
- INCONCLUSIVE when a rule is unavailable, evidence is unverified/conflicted, the finite domain cannot decide, semantic version is unsupported, or the certificate is outside the supported subset.

Multi-node derivations and any external proof dependencies return INCONCLUSIVE. The checker never extrapolates beyond the declared finite domain and never promotes a finite instance to an open-domain theorem.

## Security and scope boundary

The checker delegates rule authority resolution to the tenant-isolated RuleStore, but pins an independent EvidenceVerifier and cryptographically re-verifies each EvidenceVerificationReceipt itself. The EvidenceStore integrity check is only a storage-integrity gate, not evidence authenticity. Production still requires independent checker deployment through the subprocess/container boundary, KMS/HSM receipt signing, network/filesystem/syscall sandboxing and differential/adversarial tests.

This is a first deterministic checker slice, not a replacement for full P(S) structural derivation replay or the future SIR/RuleProtocol compiler.


## CI and scope-query evidence

Added `PostgresEvidenceStore.snapshot_for_scope(claim_id, scope_id)`, which verifies tenant-store integrity and materializes only the requested claim/scope slice. Its projection is integration-tested against the corresponding filtered projection of the full snapshot.

CI checkpoint `ecbb1076`:
- NGM reference suite: 475 passed;
- Python 3.11/3.12/3.13: 436 passed, 3 skipped each;
- PostgreSQL 16: 34 passed;
- compileall and JSON syntax validation passed.

The checker currently verifies exact evidence payload fact binding and detects verified active contradictions; unresolved contradictory evidence returns INCONCLUSIVE. It only supports ProofKind.INSTANCE, one node and no dependencies.


## Independent source-attestation verification hardening

- `FiniteRuleCertificateChecker` now requires an independently configured `evidence_verifier`.
- It constructs an `EvidenceGraph` from the verified snapshot and checks every evidence reference with `verify_record()` at the checker clock time.
- An ACTIVE storage label with an invalid, missing, expired, future-dated, or wrong-scope signature is treated as unresolved (`INCONCLUSIVE`), not as proof support.
- An unverified contradictory record cannot force a false `FAIL`; only independently verified active contradictory evidence can do so.
- Regression test tampers with the signature while recomputing the snapshot digest and confirms the checker still refuses PASS.

This closes a trust-boundary gap: database consistency and event hash chains do not independently authenticate evidence-source receipts.


## Semantic anchor and polarity constraints

The bounded checker also requires the claim's subject anchor to equal the certificate output structure reference, the claim semantic version to equal the target LocalScope semantic version, and the resolved rule scope to be explicitly tenant-bound. Evidence cited as a proof premise must be independently verified and have SUPPORTS polarity; a REFUTES record cannot be used as a supporting premise even if its payload repeats the expected fact.


## Signed target contract gate

A successful finite-rule replay is not sufficient unless its output satisfies the request's independently authorized target. The checker now requires a target-contract provider and verifier. The contract is immutable and content-addressed, and binds tenant, scope, target, semantic version, expected output structure, effect, optional exact assignment digest, required assumptions, issuer and validity interval.

The checker verifies the target-contract authority signature independently of the certificate and evidence signatures. Missing/unavailable/invalid contracts produce INCONCLUSIVE. A valid signed contract whose scope or expected output disagrees with the replayed result produces FAIL. The checker cannot let the rule or certificate define its own success target.

`HMACProofTargetContractAuthority` and `InMemoryProofTargetContractStore` are reference/test implementations; production requires an independently controlled contract registry and KMS/HSM-backed authority.


The target-contract model supports HMAC-SHA256 reference authority and asymmetric Ed25519 signing/verification. The Ed25519 signer holds only a private key; the verifier holds only the public key and pins the issuer reference. The PostgreSQL target-contract store is tenant-isolated, append-only, content-addressed, RLS-enforced and hash-chain audited (migrations 033–034). Storage integrity remains separate from cryptographic authority verification performed by the checker.

## Compositional finite-rule/2 checker

A separate `FiniteRuleCompositionalCertificateChecker` now implements the bounded `lcse-proof-cert/2` / `finite-rule/2` subset described in `PROOF_CERTIFICATE_V2_COMPOSITIONAL_SEMANTICS.md`.

Unlike the v1 checker, v2 resolves and replays each node in topological order. Each node binds an exact RuleRecord digest/version, a typed ordered input-slot list, one claim, a finite-rule/2 expression, evidence and assumptions, and a deterministically recomputed output. A child receives only the output of an already independently replayed predecessor. Input slots must match the predecessor effect and any required structure identity.

Every node's claim must bind the recomputed output structure and exact semantic/scope version. Every cited evidence record must belong to that node's claim and scope, carry SUPPORTS polarity, independently verify under the configured EvidenceVerifier, and attest the exact recomputed `lcse_fact`. Verified active contradictions fail; unresolved or unverified contradictions remain INCONCLUSIVE. Evidence snapshots must be tenant-bound and their projection digest must match the new LocalScope.

The root output is accepted only when it satisfies the separately signed ProofTargetContract. The checker currently supports only ProofKind.INSTANCE and an internal certificate DAG with no external dependency refs. It has fixed node/depth/fan-in, certificate-byte, evidence-byte and aggregate assignment budgets. It does not infer beyond declared finite domains.

The PostgreSQL runtime selects the checker explicitly with `checker_profile="finite-rule/2"`; the default remains `finite-rule/1` for compatibility. Both proof certificate versions share the immutable tenant-scoped certificate store, with additive migration 035 permitting v2 schema records. The SQLite/PostgreSQL rule-expression stores persist both expression versions.

This implementation is a bounded research-kernel capability, not a Production GA claim. Independent differential evaluation, production key custody, checker-image attestation, complete OS/container isolation, multi-host recovery/load/security tests and operational acceptance remain open.
