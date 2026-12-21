"""Resource-bounded subprocess adapter for untrusted open-domain generators.

The worker protocol is JSON over stdin/stdout. This adapter applies process-level
CPU, address-space, file-size and descriptor limits and kills the entire process
group on deadline. It is not a complete container sandbox: production deployment
must additionally enforce filesystem isolation, seccomp/AppArmor, no-new-privileges,
read-only mounts and network egress denial outside this process.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import tempfile
from dataclasses import asdict
from pathlib import Path
import sys
from typing import Mapping, Sequence

try:
    import resource
except ImportError:  # pragma: no cover - platform guard is tested by constructor
    resource = None

from .eag_ps import canonical_json
from .evidence import ClaimRecord
from .model import SemanticCandidate
from .open_domain import OpenDomainRequest


def _strict_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("SUBPROCESS_GENERATOR_DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _reject_json_constant(value: str):
    raise ValueError("SUBPROCESS_GENERATOR_NONFINITE_JSON_NUMBER")


class SubprocessCandidateGenerator:
    """Run an untrusted candidate generator with bounded resources and I/O.

    The child receives one JSON object:
      {"request_id", "claim", "scope_id", "prompt", "max_candidates"}
    and must emit {"candidates": [...]} as UTF-8 JSON on stdout.
    Stderr is discarded to avoid leaking prompts/secrets into logs.
    """

    def __init__(
        self,
        command: Sequence[str],
        *,
        environment: Mapping[str, str] | None = None,
        working_directory: str | Path | None = None,
        timeout_seconds: float = 15.0,
        cpu_seconds: int = 10,
        memory_bytes: int = 512 * 1024 * 1024,
        max_input_bytes: int = 256 * 1024,
        max_output_bytes: int = 2 * 1024 * 1024,
        max_file_bytes: int = 8 * 1024 * 1024,
    ):
        if os.name != "posix" or resource is None:
            raise ValueError("SUBPROCESS_GENERATOR_REQUIRES_POSIX_RESOURCE_LIMITS")
        if (
            not isinstance(command, (tuple, list)) or not command
            or any(not isinstance(item, str) or not item for item in command)
        ):
            raise ValueError("SUBPROCESS_GENERATOR_COMMAND_INVALID")
        if type(timeout_seconds) not in (int, float) or not 0.05 <= timeout_seconds <= 300:
            raise ValueError("SUBPROCESS_GENERATOR_TIMEOUT_INVALID")
        if type(cpu_seconds) is not int or not 1 <= cpu_seconds <= 300:
            raise ValueError("SUBPROCESS_GENERATOR_CPU_LIMIT_INVALID")
        if type(memory_bytes) is not int or memory_bytes < 64 * 1024 * 1024:
            raise ValueError("SUBPROCESS_GENERATOR_MEMORY_LIMIT_INVALID")
        for name, value, minimum, maximum in (
            ("INPUT", max_input_bytes, 1024, 4 * 1024 * 1024),
            ("OUTPUT", max_output_bytes, 1024, 16 * 1024 * 1024),
            ("FILE", max_file_bytes, 1024, 64 * 1024 * 1024),
        ):
            if type(value) is not int or not minimum <= value <= maximum:
                raise ValueError("SUBPROCESS_GENERATOR_" + name + "_LIMIT_INVALID")
        if environment is not None and (
            not isinstance(environment, Mapping)
            or any(not isinstance(k, str) or not k or not isinstance(v, str) for k, v in environment.items())
        ):
            raise ValueError("SUBPROCESS_GENERATOR_ENVIRONMENT_INVALID")
        if working_directory is not None and not Path(working_directory).is_absolute():
            raise ValueError("SUBPROCESS_GENERATOR_WORKDIR_MUST_BE_ABSOLUTE")

        self.command = tuple(command)
        self.environment = dict(environment or {
            "PATH": os.defpath,
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "PYTHONIOENCODING": "utf-8",
        })
        self.working_directory = str(working_directory) if working_directory else None
        self.timeout_seconds = float(timeout_seconds)
        self.cpu_seconds = cpu_seconds
        self.memory_bytes = memory_bytes
        self.max_input_bytes = max_input_bytes
        self.max_output_bytes = max_output_bytes
        self.max_file_bytes = max_file_bytes

    def _limited_exec_command(self) -> tuple[str, ...]:
        # Apply limits in a tiny bootstrap process, then exec the generator. This
        # avoids Popen(preexec_fn=...), which can deadlock in multithreaded servers.
        bootstrap = "\n".join((
            "import os, resource, sys",
            f"resource.setrlimit(resource.RLIMIT_CPU, ({self.cpu_seconds}, {self.cpu_seconds + 1}))",
            f"resource.setrlimit(resource.RLIMIT_AS, ({self.memory_bytes}, {self.memory_bytes}))",
            f"resource.setrlimit(resource.RLIMIT_FSIZE, ({self.max_file_bytes}, {self.max_file_bytes}))",
            "resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))",
            "resource.setrlimit(resource.RLIMIT_CORE, (0, 0))",
            "os.umask(0o077)",
            "os.execvpe(sys.argv[1], sys.argv[1:], os.environ)",
        ))
        return (sys.executable, "-c", bootstrap, *self.command)

    @staticmethod
    def _terminate_group(process: subprocess.Popen) -> None:
        # Also kill descendants if the leader exited normally but left a child
        # running in the isolated process group.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        if process.poll() is None:
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)

    def generate(self, request: OpenDomainRequest) -> tuple[SemanticCandidate, ...]:
        if (
            not isinstance(request, OpenDomainRequest)
            or not isinstance(request.claim, ClaimRecord)
            or not isinstance(request.request_id, str) or not request.request_id.strip()
            or not isinstance(request.scope_id, str) or not request.scope_id.strip()
            or not isinstance(request.prompt, str) or not request.prompt.strip()
            or type(request.max_candidates) is not int or not 1 <= request.max_candidates <= 256
            or any(not isinstance(value, str) or not value.strip() for value in (
                request.claim.claim_id, request.claim.subject_ref, request.claim.predicate_ref,
                request.claim.object_ref, request.claim.scope_id, request.claim.semantics_version,
            ))
            or request.claim.scope_id != request.scope_id
        ):
            raise ValueError("SUBPROCESS_GENERATOR_REQUEST_INVALID")
        payload = {
            "request_id": request.request_id,
            "claim": asdict(request.claim),
            "scope_id": request.scope_id,
            "prompt": request.prompt,
            "max_candidates": request.max_candidates,
        }
        raw_input = canonical_json(payload).encode("utf-8")
        if len(raw_input) > self.max_input_bytes:
            raise ValueError("SUBPROCESS_GENERATOR_INPUT_LIMIT_EXCEEDED")

        with tempfile.TemporaryDirectory(prefix="lcse-generator-") as temporary:
            cwd = self.working_directory or temporary
            with tempfile.TemporaryFile(mode="w+b") as stdout_file:
                process = subprocess.Popen(
                    self._limited_exec_command(),
                    stdin=subprocess.PIPE,
                    stdout=stdout_file,
                    stderr=subprocess.DEVNULL,
                    cwd=cwd,
                    env=self.environment,
                    shell=False,
                    close_fds=True,
                    start_new_session=True,
                )
                try:
                    process.communicate(raw_input, timeout=self.timeout_seconds)
                except subprocess.TimeoutExpired:
                    self._terminate_group(process)
                    raise TimeoutError("SUBPROCESS_GENERATOR_DEADLINE_EXCEEDED") from None
                self._terminate_group(process)
                if process.returncode != 0:
                    raise RuntimeError("SUBPROCESS_GENERATOR_PROCESS_FAILED:" + str(process.returncode))
                stdout_file.seek(0)
                stdout = stdout_file.read(self.max_output_bytes + 1)
                if len(stdout) > self.max_output_bytes:
                    raise ValueError("SUBPROCESS_GENERATOR_OUTPUT_LIMIT_EXCEEDED")
        try:
            response = json.loads(
                stdout.decode("utf-8"),
                object_pairs_hook=_strict_json_object,
                parse_constant=_reject_json_constant,
            )
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            raise ValueError("SUBPROCESS_GENERATOR_OUTPUT_INVALID_JSON") from None
        if not isinstance(response, dict) or set(response) != {"candidates"}:
            raise ValueError("SUBPROCESS_GENERATOR_OUTPUT_SCHEMA_INVALID")
        items = response["candidates"]
        if not isinstance(items, list) or len(items) > request.max_candidates:
            raise ValueError("SUBPROCESS_GENERATOR_CANDIDATE_COUNT_INVALID")

        candidates = []
        required = {"candidate_id", "kind", "payload", "source_refs", "generator",
                    "generator_version", "scope_id"}
        allowed = required | {"status", "scope_digest"}
        for item in items:
            if not isinstance(item, dict) or not required.issubset(item) or set(item) - allowed:
                raise ValueError("SUBPROCESS_GENERATOR_CANDIDATE_SCHEMA_INVALID")
            if not isinstance(item["payload"], dict) or not isinstance(item["source_refs"], list):
                raise ValueError("SUBPROCESS_GENERATOR_CANDIDATE_PAYLOAD_INVALID")
            if (
                any(not isinstance(ref, str) or not ref.strip() for ref in item["source_refs"])
                or item["source_refs"] != sorted(set(item["source_refs"]))
            ):
                raise ValueError("SUBPROCESS_GENERATOR_CANDIDATE_SOURCE_REFS_INVALID")
            if any(not isinstance(item[name], str) or not item[name].strip()
                   for name in ("candidate_id", "kind", "generator", "generator_version", "scope_id")):
                raise ValueError("SUBPROCESS_GENERATOR_CANDIDATE_IDENTITY_INVALID")
            if item["scope_id"] != request.scope_id:
                raise ValueError("SUBPROCESS_GENERATOR_CANDIDATE_SCOPE_MISMATCH")
            if "scope_digest" in item and (
                not isinstance(item["scope_digest"], str)
                or (item["scope_digest"] and (
                    len(item["scope_digest"]) != 64
                    or any(ch not in "0123456789abcdef" for ch in item["scope_digest"])
                ))
            ):
                raise ValueError("SUBPROCESS_GENERATOR_CANDIDATE_SCOPE_DIGEST_INVALID")
            if "status" in item and (
                not isinstance(item["status"], str) or not item["status"].strip()
            ):
                raise ValueError("SUBPROCESS_GENERATOR_CANDIDATE_STATUS_INVALID")
            candidates.append(SemanticCandidate(
                candidate_id=item["candidate_id"],
                kind=item["kind"],
                payload=item["payload"],
                source_refs=tuple(item["source_refs"]),
                generator=item["generator"],
                generator_version=item["generator_version"],
                scope_id=item["scope_id"],
                status=item.get("status", "PROPOSED_UNVERIFIED"),
                scope_digest=item.get("scope_digest", ""),
            ))
        return tuple(candidates)
