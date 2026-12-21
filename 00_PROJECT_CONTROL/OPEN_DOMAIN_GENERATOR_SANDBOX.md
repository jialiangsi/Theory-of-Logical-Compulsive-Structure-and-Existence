# Open-domain Candidate Generator Process Boundary

Status: resource-bounded reference adapter; not a complete hostile-code sandbox.

## Purpose

`OpenDomainPipeline` applies a candidate-count admission limit after its generator returns. That protects stores from accepting an oversized tuple but does not bound CPU, memory, wall-clock time, output bytes, file writes or descendant processes during generation.

`src/lcse_nextgen/subprocess_candidate_generator.py` adds a process boundary implementing the existing `CandidateGenerator.generate(OpenDomainRequest)` port.

## Wire contract

The child receives one UTF-8 JSON object on stdin:

- `request_id`
- `claim` (the six ClaimRecord fields)
- `scope_id`
- `prompt`
- `max_candidates`

The child returns exactly `{"candidates":[...]}` on stdout. Each candidate contains required fields `candidate_id`, `kind`, `payload`, `source_refs`, `generator`, `generator_version`, `scope_id`; optional fields are `status` and `scope_digest`. Unknown fields, malformed values, duplicate handling errors downstream, non-JSON output and over-budget candidate counts fail closed.

## Enforced by this adapter

- argv execution with `shell=False`; no shell interpolation;
- clean, explicitly configured environment rather than inheriting the parent environment;
- bounded input bytes;
- wall-clock deadline;
- POSIX process-group kill on timeout, including descendants;
- POSIX child limits for CPU time, address space, file size, open descriptors and core dumps;
- stdout redirected to a temporary file subject to the child file-size limit, then read with a strict output-byte cap (avoids unbounded parent memory buffering);
- stderr discarded by default to avoid leaking prompt or credential data;
- temporary working directory unless an explicit absolute work directory is configured;
- strict JSON and candidate schema validation.

## Not enforced here

Standard-library process limits do not prevent network access, filesystem reads outside the working directory, kernel attack surface, or every resource-exhaustion vector. Production must run the command in a hardened container/microVM with:
- non-root UID/GID, no-new-privileges, seccomp/AppArmor/SELinux;
- read-only root filesystem and dedicated bounded scratch volume;
- network egress denied by default, with explicit destination allowlists;
- cgroup v2 CPU/memory/PID/I/O limits and per-tenant concurrency quotas;
- image digest pinning, SBOM/signature verification and patch lifecycle;
- parent-side cancellation, metrics, tracing and abuse monitoring.

The adapter is a meaningful process/resource boundary for controlled deployments, not proof that arbitrary code is safe. The candidate generator remains an untrusted proposal source; formal checker, evidence verification and authorization remain separate stages.


Implementation note: limits are applied by a minimal Python bootstrap process which immediately `execvpe()`s the configured generator. The adapter intentionally avoids `Popen(preexec_fn=...)`, which can deadlock when process creation occurs in a multithreaded service. The bootstrap itself receives only the explicitly configured environment and no user generator code runs before limits are applied.
