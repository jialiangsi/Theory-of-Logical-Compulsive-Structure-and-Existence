# Independent proof-checker process protocol and deployment boundary

Status: executable research-kernel process contract; not a production sandbox certification.

## 1. Process contract

The parent uses `SubprocessIndependentProofChecker` and starts one fresh checker process per leased proof task. It passes one UTF-8 JSON document on stdin and expects exactly one JSON envelope on stdout:

- protocol: `LCSE-PROOF-CHECKER/1`
- idempotency key: the stable proof-revalidation task ID
- plan, task, proof: strict typed snapshots
- certificate: versioned `lcse-proof-cert/1` or `lcse-proof-cert/2` payload

The child entrypoint is `python -m lcse_nextgen.checker_cli --factory package.module:create_checker`. The factory is deployment-controlled and must construct a checker with read-only, tenant-scoped dependencies. The CLI strictly decodes dataclasses/enums, rejects unknown fields and duplicate JSON keys, verifies plan/task/proof/certificate bindings, invokes `check_with_certificate`, validates the decision against the task, and writes only the protocol envelope to stdout. Diagnostics go to stderr and non-zero exit; the parent treats non-zero exit, timeout, invalid JSON, or binding mismatch as retryable checker failure rather than PASS.

Example command (the absolute interpreter path is required by the parent adapter):

```text
/opt/lcse/venv/bin/python -m lcse_nextgen.checker_cli --factory deployment.checker_factory:create_checker
```

The parent adapter provides a fresh temporary working directory, a minimal environment allowlist, closed file descriptors, POSIX CPU/address-space/file-size/file-descriptor/process limits, no core dumps, process-group termination on timeout/heartbeat failure, and strict input/output byte limits. The parent worker renews the PostgreSQL lease independently while the child runs.

## 2. Factory requirements

The factory must:
- resolve the authenticated tenant from workload identity, not from an untrusted request field;
- use read-only credentials for evidence, rule, target-contract and certificate reads;
- use production KMS/HSM-backed verifiers or a local attested verifier service, never embed long-lived signing keys in the checker image;
- pin rule-expression schema, checker version, evidence verifier and target-contract verifier;
- reject network access by default and never expose tool execution capabilities to the checker;
- return a checker implementing `check_with_certificate(plan, task, proof, certificate, idempotency_key, heartbeat)`;
- remain deterministic for the same versioned inputs and evidence snapshot.

The checker must not write proof status, sign a revalidation receipt, change scope, or perform business side effects. The parent executor/worker is responsible for validating the decision, signing the receipt, fencing the lease and atomically applying the result.

## 3. Security boundary — what the adapter does not provide

The Python subprocess adapter is defense in depth, not a complete sandbox. It does not itself provide a mount namespace, chroot, seccomp profile, Landlock policy, network namespace/firewall, immutable image provenance, SBOM/signature verification, kernel hardening, or protection against all host-level side channels. These must be supplied and independently tested by the deployment platform.

Production deployment must run the checker in a dedicated non-root container/VM with:
- read-only root filesystem and minimal explicitly mounted data;
- no host Docker socket, cloud metadata access, or inherited service-account token;
- default-deny egress and explicit allowlisted read-only dependencies only;
- seccomp/AppArmor/SELinux or equivalent syscall controls;
- cgroup CPU/memory/PID limits and disk quotas in addition to process RLIMITs;
- image digest pinning, signed build provenance, vulnerability scanning and reproducible release artifacts;
- short-lived workload identity and audited key access.

## 4. Result semantics

- `PASS`: only a supported finite-rule checker has replayed every declared node, verified evidence and target bindings, and produced a decision bound to the certificate and task.
- `FAIL`: a supported rule or binding is contradicted.
- `INCONCLUSIVE`: unsupported schema/operator, unresolved evidence, missing trust anchor, or resource limit.
- Process crash, timeout, malformed output, lease heartbeat loss or protocol mismatch: no checker decision is accepted; the task remains retryable after lease expiry/fencing.

A process exit code of zero is not a proof result. Only a schema-valid decision that passes parent-side binding and signature checks can be applied.
