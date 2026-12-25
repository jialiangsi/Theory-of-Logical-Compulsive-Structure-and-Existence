"""Resource-bounded subprocess adapter for untrusted EAG-PS proposal providers.

The child protocol is versioned JSON over stdin/stdout. The adapter constrains
CPU, address space, file size, descriptors, process count, input/output bytes and
wall-clock time, and kills the complete process group on deadline. It is not a
container sandbox: production must additionally enforce filesystem isolation,
seccomp/AppArmor, no-new-privileges, read-only mounts and network egress denial.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import fields, is_dataclass
from datetime import datetime
from enum import Enum
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from typing import Any

try:
    import resource
except ImportError:  # pragma: no cover - constructor rejects unsupported platforms
    resource = None

from .eag_ps_discovery import EAGPSAnchorV1, PredicateProposalV1


PROTOCOL = "LCSE-EAG-PS-PROPOSAL/1"
_ALLOWED_ENVIRONMENT_KEYS = frozenset({
    "PATH", "LANG", "LC_ALL", "TZ", "PYTHONIOENCODING",
})


def _jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return _jsonable(value.value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_DATETIME_MUST_BE_AWARE")
        return value.isoformat()
    if is_dataclass(value):
        return {item.name: _jsonable(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_MAPPING_KEY_INVALID")
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonable(item) for item in value]
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_NONFINITE_NUMBER")
        return value
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_INPUT_NOT_JSON_SERIALIZABLE")


def _strict_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _reject_json_constant(value: str):
    raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_NONFINITE_JSON_NUMBER")


class SubprocessPredicateProposalProvider:
    """Execute an untrusted proposal process with strict resource and I/O bounds.

    Child input:
      {
        "protocol": "LCSE-EAG-PS-PROPOSAL/1",
        "anchor": {...},
        "schema": {...},
        "constants": {...},
        "universe_refs": [...],
        "rows": [...],
        "now": "aware ISO-8601 timestamp",
        "max_proposals": N
      }

    Child output:
      {"proposals": [PredicateProposalV1 body, ...]}

    Output proposals are untrusted. The caller must still bind them to the
    signed target contract and pass them through formalize_predicate_proposal
    and compile_predicate_cards.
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
        max_processes: int = 4,
        max_input_bytes: int = 1024 * 1024,
        max_output_bytes: int = 4 * 1024 * 1024,
        max_file_bytes: int = 8 * 1024 * 1024,
        max_proposals: int = 10000,
    ):
        if os.name != "posix" or resource is None:
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_REQUIRES_POSIX_RESOURCE_LIMITS")
        if (
            not isinstance(command, (tuple, list)) or not command
            or len(command) > 64
            or any(
                not isinstance(part, str) or not part or "\x00" in part
                for part in command
            )
            or not os.path.isabs(command[0])
        ):
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_COMMAND_INVALID")
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not math.isfinite(timeout_seconds)
            or not 0.1 <= timeout_seconds <= 300
        ):
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_TIMEOUT_INVALID")
        if type(cpu_seconds) is not int or not 1 <= cpu_seconds <= 300:
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_CPU_LIMIT_INVALID")
        if (
            type(memory_bytes) is not int
            or not 64 * 1024 * 1024 <= memory_bytes <= 8 * 1024 * 1024 * 1024
        ):
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_MEMORY_LIMIT_INVALID")
        if type(max_processes) is not int or not 1 <= max_processes <= 64:
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_PROCESS_LIMIT_INVALID")
        for label, value, minimum, maximum in (
            ("INPUT", max_input_bytes, 1024, 4 * 1024 * 1024),
            ("OUTPUT", max_output_bytes, 1024, 16 * 1024 * 1024),
            ("FILE", max_file_bytes, 1024, 64 * 1024 * 1024),
        ):
            if type(value) is not int or not minimum <= value <= maximum:
                raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_" + label + "_LIMIT_INVALID")
        if max_file_bytes < max_output_bytes:
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_FILE_LIMIT_BELOW_OUTPUT_LIMIT")
        if type(max_proposals) is not int or not 1 <= max_proposals <= 10000:
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_COUNT_LIMIT_INVALID")
        if environment is not None and (
            not isinstance(environment, Mapping)
            or any(
                not isinstance(key, str) or key not in _ALLOWED_ENVIRONMENT_KEYS
                or not isinstance(value, str) or "\x00" in value or "\n" in value
                for key, value in environment.items()
            )
        ):
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_ENVIRONMENT_INVALID")
        if working_directory is not None and not Path(working_directory).is_absolute():
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_WORKDIR_MUST_BE_ABSOLUTE")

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
        self.max_processes = max_processes
        self.max_input_bytes = max_input_bytes
        self.max_output_bytes = max_output_bytes
        self.max_file_bytes = max_file_bytes
        self.max_proposals = max_proposals

    def _limited_exec_command(self) -> tuple[str, ...]:
        # Apply limits in a bootstrap process, then exec the provider. Avoid
        # Popen(preexec_fn=...), which can deadlock in multithreaded API servers.
        bootstrap = [
            "import os, resource, sys",
            f"resource.setrlimit(resource.RLIMIT_CPU, ({self.cpu_seconds}, {self.cpu_seconds + 1}))",
            f"resource.setrlimit(resource.RLIMIT_AS, ({self.memory_bytes}, {self.memory_bytes}))",
            f"resource.setrlimit(resource.RLIMIT_FSIZE, ({self.max_file_bytes}, {self.max_file_bytes}))",
            "resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))",
            "resource.setrlimit(resource.RLIMIT_CORE, (0, 0))",
        ]
        if hasattr(resource, "RLIMIT_NPROC"):
            bootstrap.append(
                f"resource.setrlimit(resource.RLIMIT_NPROC, ({self.max_processes}, {self.max_processes}))"
            )
        bootstrap.extend((
            "os.umask(0o077)",
            "os.execvpe(sys.argv[1], sys.argv[1:], os.environ)",
        ))
        return (sys.executable, "-c", "\n".join(bootstrap), *self.command)

    @staticmethod
    def _terminate_group(process: subprocess.Popen) -> None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        if process.poll() is None:
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)

    def propose(
        self, anchor: EAGPSAnchorV1, *,
        schema: Mapping[str, str],
        constants: Mapping[str, tuple[Any, ...]],
        universe_refs: tuple[str, ...],
        rows: tuple[Mapping[str, Any], ...],
        now: datetime,
    ) -> tuple[PredicateProposalV1, ...]:
        if not isinstance(anchor, EAGPSAnchorV1) or anchor.validate():
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_ANCHOR_INVALID")
        if (
            not isinstance(schema, Mapping)
            or not isinstance(constants, Mapping)
            or not isinstance(universe_refs, tuple)
            or universe_refs != tuple(sorted(set(universe_refs)))
            or any(not isinstance(ref, str) or not ref.strip() for ref in universe_refs)
            or not isinstance(rows, tuple)
            or not isinstance(now, datetime) or now.tzinfo is None
        ):
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_REQUEST_INVALID")
        payload = {
            "protocol": PROTOCOL,
            "anchor": anchor.body(),
            "schema": dict(schema),
            "constants": dict(constants),
            "universe_refs": universe_refs,
            "rows": rows,
            "now": now,
            "max_proposals": self.max_proposals,
        }
        try:
            raw_input = json.dumps(
                _jsonable(payload), sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError):
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_INPUT_SERIALIZATION_FAILED") from None
        if len(raw_input) > self.max_input_bytes:
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_INPUT_LIMIT_EXCEEDED")

        with tempfile.TemporaryDirectory(prefix="lcse-eagps-proposal-") as temporary:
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
                    raise ValueError(
                        "SUBPROCESS_PREDICATE_PROPOSAL_DEADLINE_EXCEEDED"
                    ) from None
                except OSError:
                    self._terminate_group(process)
                    raise ValueError(
                        "SUBPROCESS_PREDICATE_PROPOSAL_PROCESS_IO_FAILED"
                    ) from None
                self._terminate_group(process)
                if process.returncode != 0:
                    raise ValueError(
                        "SUBPROCESS_PREDICATE_PROPOSAL_PROCESS_FAILED:"
                        + str(process.returncode)
                    )
                stdout_file.seek(0)
                raw_output = stdout_file.read(self.max_output_bytes + 1)
                if len(raw_output) > self.max_output_bytes:
                    raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_OUTPUT_LIMIT_EXCEEDED")

        try:
            response = json.loads(
                raw_output.decode("utf-8"),
                object_pairs_hook=_strict_json_object,
                parse_constant=_reject_json_constant,
            )
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_OUTPUT_INVALID_JSON") from None
        if not isinstance(response, dict) or set(response) != {"proposals"}:
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_OUTPUT_SCHEMA_INVALID")
        items = response["proposals"]
        if not isinstance(items, list) or len(items) > self.max_proposals:
            raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_COUNT_INVALID")

        required = {
            "proposal_ref", "anchor_ref", "scope_ref", "op", "field", "field_type",
            "value", "definition", "evidence_refs", "counterexample_refs",
            "generator_ref", "generator_version", "semantics_version",
        }
        anchor_evidence_refs = (
            set(anchor.positive_evidence_refs) | set(anchor.negative_evidence_refs)
        )
        universe = set(universe_refs)
        proposals = []
        seen_refs = set()
        for item in items:
            if not isinstance(item, dict) or set(item) != required:
                raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_ITEM_SCHEMA_INVALID")
            if (
                not isinstance(item["evidence_refs"], list)
                or not isinstance(item["counterexample_refs"], list)
                or item["evidence_refs"] != sorted(set(item["evidence_refs"]))
                or item["counterexample_refs"] != sorted(set(item["counterexample_refs"]))
                or any(not isinstance(ref, str) or not ref.strip() for ref in (
                    item["evidence_refs"] + item["counterexample_refs"]
                ))
            ):
                raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_REFS_INVALID")
            value = item["value"]
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_VALUE_INVALID")
            if value is not None and not isinstance(value, (str, int, float, bool)):
                raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_VALUE_INVALID")
            proposal = PredicateProposalV1(
                proposal_ref=item["proposal_ref"],
                anchor_ref=item["anchor_ref"],
                scope_ref=item["scope_ref"],
                op=item["op"],
                field=item["field"],
                field_type=item["field_type"],
                value=value,
                definition=item["definition"],
                evidence_refs=tuple(item["evidence_refs"]),
                counterexample_refs=tuple(item["counterexample_refs"]),
                generator_ref=item["generator_ref"],
                generator_version=item["generator_version"],
                semantics_version=item["semantics_version"],
            )
            if (
                proposal.validate_shape()
                or proposal.anchor_ref != anchor.anchor_ref
                or proposal.scope_ref != anchor.scope_ref
                or not set(proposal.evidence_refs).issubset(anchor_evidence_refs)
                or not set(proposal.counterexample_refs).issubset(universe)
                or proposal.proposal_ref in seen_refs
            ):
                raise ValueError("SUBPROCESS_PREDICATE_PROPOSAL_ITEM_REJECTED")
            seen_refs.add(proposal.proposal_ref)
            proposals.append(proposal)
        return tuple(proposals)
