# Independent Proof Checker Subprocess Protocol

Status: resource-bounded subprocess adapter implemented and reference-tested. This is not the proof-checking algorithm and is not, by itself, a complete OS sandbox.

## Components

- `IndependentProofChecker`: checker port consumed by `ProofRevalidationCheckerExecutor`.
- `SubprocessIndependentProofChecker`: POSIX process adapter in `src/lcse_nextgen/subprocess_proof_checker.py`.
- `ProofRevalidationCheckerExecutor`: binds the response to the plan/task/proof/scope and passes the configured checker identity to a separate receipt signer.
- Receipt signer: must be separately controlled; production should use KMS/HSM/PKI, not the reference HMAC implementation.

## Request protocol

The adapter writes one canonical UTF-8 JSON object to child stdin:

```json
{
  "protocol": "LCSE-PROOF-CHECKER/1",
  "idempotency_key": "proof-revalidation-task-id",
  "plan": {},
  "task": {},
  "proof": {},
  "certificate": {}
}
```

The actual `plan`, `task` and `proof` values are the canonical dataclass projections, not necessarily empty objects as shown above. When the executor is configured with a certificate store, it resolves the proof's certificate_digest, verifies proof/scope/dependency/evidence/assumption bindings, and passes the complete content-addressed certificate payload in `certificate`. Without that configuration the field is null and the legacy metadata-only checker path remains.

## Response protocol

The child must write exactly one JSON object to stdout:

```json
{
  "protocol": "LCSE-PROOF-CHECKER/1",
  "idempotency_key": "same-task-id",
  "decision": {
    "checker_ref": "checker:deployment-pinned-id",
    "checker_version": "immutable-version",
    "status": "PASS",
    "certificate_digest": "64-lowercase-hex-digest",
    "dependency_refs": [],
    "evidence_refs": ["evidence:ref"],
    "assumption_refs": [],
    "instance_ref": ""
  }
}
```

The decision may also include `instance_ref` when the task requires instance validation. Unknown fields, duplicate JSON keys, invalid status, non-canonical references, wrong idempotency key, malformed JSON and non-zero process exit all fail closed. The executor independently pins `checker_ref` and `checker_version`; a child cannot select its own trusted identity.

## Process controls

The adapter:
- requires an absolute executable path and invokes it without a shell;
- starts a fresh process group in a private temporary working directory;
- supplies a minimal environment allowlist and does not inherit arbitrary parent environment variables;
- sends only the request over stdin; discards stderr;
- applies POSIX CPU, address-space, output-file, open-file, process-count and core-dump limits;
- bounds input/output bytes and wall-clock execution time;
- renews the worker lease from a parent heartbeat thread;
- kills the process group on timeout or heartbeat failure.

Default limits are conservative reference settings and must be sized from measured checker workloads.

## Critical isolation limitation

POSIX rlimits and a temporary working directory do **not** provide network isolation, filesystem confinement, syscall filtering, UID/GID separation or protection from kernel vulnerabilities. The checker must still be deployed in an independently controlled sandbox/container with:
- non-root UID/GID and read-only root filesystem;
- no ambient credentials or host mounts;
- default-deny network egress, with narrowly allowlisted resolver access if required;
- seccomp/AppArmor/SELinux policy and dropped capabilities;
- cgroup CPU/memory/PID quotas;
- signed immutable checker image and version pinning;
- independent certificate/evidence retrieval permissions.

Do not describe this adapter alone as a secure sandbox. It is a bounded process launcher that must sit inside the deployment isolation boundary.

## Remaining checker trust work

The checker algorithm and its certificate semantics must be independently implemented, versioned, reviewed and tested. The process adapter only transports inputs/decisions. A separate signing service must attest the exact decision and checker identity. Production acceptance additionally requires adversarial certificate tests, checker differential testing, fuzzing, sandbox escape review, key rotation and operational monitoring.


## Implementation and CI evidence

`SubprocessIndependentProofChecker` is implemented in `src/lcse_nextgen/subprocess_proof_checker.py`. It requires an absolute command path, no shell, strict JSON envelope/idempotency binding, duplicate-key rejection, minimal non-secret environment, bounded input/output, wall-clock timeout, POSIX resource limits (using `prlimit` when available), lease heartbeat and process-group termination on timeout/lease loss.

Tests cover a valid response, heartbeat renewal, timeout, heartbeat loss, malformed/unbound responses and environment-secret non-inheritance.

CI at checkpoint `e1e502e4`:
- NGM reference suite: 462 passed;
- Python 3.11/3.12/3.13: 424 passed, 3 skipped each;
- PostgreSQL 16: 33 passed;
- compileall and JSON syntax validation passed.

**Do not overstate the result:** the adapter is not a proof algorithm and not a complete sandbox. Network/filesystem/syscall isolation and a separately implemented checker remain deployment and verification requirements.


## Proof artifact gap

The v1 certificate model and immutable PostgreSQL store are now implemented. `ProofRevalidationCheckerExecutor` can resolve and bind the certificate by the proof record's existing certificate digest; `check_with_certificate()` sends the artifact to the subprocess. The remaining gap is semantic: the child still needs an independently implemented RuleProtocol evaluator and trusted rule-body retrieval. Structural certificate validity alone must never produce PASS.


## Certificate artifact and executor binding

The v1 structural model and PostgreSQL store are implemented. The executor fetches the artifact by the proof record's certificate digest, validates its proof/scope/dependency/evidence/assumption bindings, and only then calls `check_with_certificate()`. The child receives the complete content-addressed certificate payload, including RuleProtocol and per-rule body digests.

CI checkpoint `3d1712e0`: NGM reference 469 passed; Python 3.11/3.12/3.13 each 430 passed / 3 skipped; PostgreSQL 16 34 passed.

The RuleProtocol evaluator remains external/unimplemented. A well-formed certificate is not proof of its own derivation; checker PASS requires independently replaying every supported rule. Unsupported rules must return INCONCLUSIVE.


## Signer-side binding invariants (2026-12-21)

Before a checker decision can be signed, `ProofRevalidationCheckerExecutor` now enforces:
- dependency and assumption references exactly equal the historical proof record; a checker cannot omit or substitute derivation dependencies or assumptions;
- when a content-addressed certificate is configured, the decision digest must equal that retrieved artifact; a `PASS` must also preserve the artifact's exact dependency/evidence/assumption reference sets;
- non-PASS outcomes may report newly observed evidence references for the expanded scope, but those references are diagnostic only and cannot be used to construct a new accepted proof;
- a `PASS` decision is rejected unless the executor retrieved and validated the content-addressed certificate artifact. Metadata-only compatibility mode can return `FAIL` or `INCONCLUSIVE`, but cannot produce an attested success.

These checks are performed by the trusted parent executor before calling the receipt signer; the child process cannot redefine the proof's dependency closure or the certificate being attested. A new evidence set requires a new content-addressed certificate before it can be accepted as PASS.


## Asymmetric proof-revalidation receipt authority

The receipt model now accepts either the legacy HMAC-SHA256 reference signature or an Ed25519 signature. The HMAC verifier explicitly rejects Ed25519-length signatures; the Ed25519 verifier explicitly rejects HMAC-length signatures. `Ed25519ProofRevalidationSigner` accepts only a private key and `Ed25519ProofRevalidationVerifier` accepts only a public key, so the worker's verification process does not possess receipt-minting capability.

The signature covers the canonical receipt body, including task/proof/new-scope bindings, checker identity, certificate digest and premise references. The verifier additionally checks the task, proof, new scope, signer identity, checker identity and validity interval. The Ed25519 implementation is a reference asymmetric adapter; production private-key custody and rotation must be backed by KMS/HSM/PKI.


## PostgreSQL proof-revalidation runtime composition

`create_postgres_proof_revalidation_runtime` now wires the tenant-scoped EvidenceStore, RuleStore, RuleExpressionStore, ProofCertificateStore, ProofTargetContractStore and lease-enforced ProofRevalidationStore into the bounded semantic checker, certificate-required parent executor and worker. The factory does not run migrations. It requires independently supplied evidence, revocation, rule-authority, target-contract and receipt trust adapters; it pins receipt signer/verifier IDs and both checker references before constructing the worker. The returned runtime exposes schema and cross-store integrity checks.

The default HMAC implementations are test/reference authorities. Production must supply asymmetric/KMS-backed signers and public verifiers, a tenant context derived from authenticated server identity, and hardened checker process deployment.
