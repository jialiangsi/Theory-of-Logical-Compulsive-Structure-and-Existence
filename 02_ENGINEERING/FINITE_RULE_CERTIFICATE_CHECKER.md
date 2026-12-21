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

The checker delegates signature/authority validation to the tenant-isolated RuleStore and EvidenceStore. Production still requires independent checker deployment through the subprocess/container boundary, KMS/HSM receipt signing, network/filesystem/syscall sandboxing and differential/adversarial tests.

This is a first deterministic checker slice, not a replacement for full P(S) structural derivation replay or the future SIR/RuleProtocol compiler.
