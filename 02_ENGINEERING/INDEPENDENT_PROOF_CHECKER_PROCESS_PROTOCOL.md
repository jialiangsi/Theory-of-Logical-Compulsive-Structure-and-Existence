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
  "proof": {}
}
```

The actual `plan`, `task` and `proof` values are the canonical dataclass projections, not necessarily empty objects as shown above.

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
