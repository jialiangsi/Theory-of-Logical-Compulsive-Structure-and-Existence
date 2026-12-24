"""Resource-bounded subprocess adapter for an independently deployed proof checker.

This is a process boundary and protocol adapter, not a proof algorithm. Network
isolation and stronger syscall isolation must be supplied by the deployment
sandbox (container/network policy/seccomp); POSIX resource limits here are defense
in depth.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from datetime import datetime
from enum import Enum
import json
import math
import os
import signal
import shutil
import subprocess
import tempfile
import threading
from typing import Callable, Mapping as TypingMapping, Sequence

from .checker_executor import CheckerDecision
from .proof_revalidation import ProofRevalidationStatus
from .proof_certificate import ProofCertificate
from .proof_certificate_v2 import ProofCertificateV2
from .proof_replay_bundle import MAX_PROOF_REPLAY_BUNDLE_BYTES


PROTOCOL = "LCSE-PROOF-CHECKER/1"
BUNDLE_PROTOCOL = "LCSE-PROOF-CHECKER/5"
MAX_CHECKER_REQUEST_BYTES = MAX_PROOF_REPLAY_BUNDLE_BYTES + 64 * 1024


def _jsonable(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("CHECKER_PROCESS_DATETIME_MUST_BE_AWARE")
        return value.isoformat()
    if is_dataclass(value):
        return {item.name: _jsonable(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("CHECKER_PROCESS_MAPPING_KEY_INVALID")
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonable(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError("CHECKER_PROCESS_INPUT_NOT_JSON_SERIALIZABLE")


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("CHECKER_PROCESS_DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _kill_process_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, AttributeError):
        try:
            process.kill()
        except ProcessLookupError:
            pass


class SubprocessIndependentProofChecker:
    """Run a separately packaged checker without shell or inherited credentials."""

    def __init__(
        self,
        command: Sequence[str],
        *,
        timeout_seconds: float = 30.0,
        heartbeat_interval_seconds: float = 2.0,
        cpu_seconds: int = 20,
        memory_bytes: int = 512 * 1024 * 1024,
        max_input_bytes: int = MAX_CHECKER_REQUEST_BYTES,
        max_output_bytes: int = 1024 * 1024,
        max_processes: int = 4,
        environment: TypingMapping[str, str] | None = None,
        checker_ref: str | None = None,
        checker_version: str | None = None,
    ):
        if os.name != "posix":
            raise RuntimeError("CHECKER_PROCESS_REQUIRES_POSIX_RESOURCE_LIMITS")
        try:
            import resource  # noqa: F401
        except ImportError:
            raise RuntimeError("CHECKER_PROCESS_RESOURCE_LIMITS_UNAVAILABLE") from None
        if (
            not isinstance(command, (tuple, list)) or not command
            or any(not isinstance(part, str) or not part or "\x00" in part for part in command)
            or not os.path.isabs(command[0])
            or len(command) > 64
        ):
            raise ValueError("CHECKER_PROCESS_COMMAND_INVALID")
        if (
            isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
            or not math.isfinite(timeout_seconds) or not 0.1 <= timeout_seconds <= 600
        ):
            raise ValueError("CHECKER_PROCESS_TIMEOUT_INVALID")
        if (
            isinstance(heartbeat_interval_seconds, bool)
            or not isinstance(heartbeat_interval_seconds, (int, float))
            or not math.isfinite(heartbeat_interval_seconds)
            or not 0.1 <= heartbeat_interval_seconds <= min(timeout_seconds, 60)
        ):
            raise ValueError("CHECKER_PROCESS_HEARTBEAT_INTERVAL_INVALID")
        if type(cpu_seconds) is not int or not 1 <= cpu_seconds <= 600:
            raise ValueError("CHECKER_PROCESS_CPU_LIMIT_INVALID")
        if type(memory_bytes) is not int or not 64 * 1024 * 1024 <= memory_bytes <= 8 * 1024 * 1024 * 1024:
            raise ValueError("CHECKER_PROCESS_MEMORY_LIMIT_INVALID")
        if (
            type(max_input_bytes) is not int
            or not 1024 <= max_input_bytes <= MAX_CHECKER_REQUEST_BYTES
        ):
            raise ValueError("CHECKER_PROCESS_INPUT_LIMIT_INVALID")
        if type(max_output_bytes) is not int or not 1024 <= max_output_bytes <= 8 * 1024 * 1024:
            raise ValueError("CHECKER_PROCESS_OUTPUT_LIMIT_INVALID")
        if type(max_processes) is not int or not 1 <= max_processes <= 64:
            raise ValueError("CHECKER_PROCESS_COUNT_LIMIT_INVALID")
        if (checker_ref is None) != (checker_version is None):
            raise ValueError("CHECKER_PROCESS_IDENTITY_PIN_INCOMPLETE")
        if checker_ref is not None and (
            not isinstance(checker_ref, str) or not checker_ref.startswith("checker:")
            or len(checker_ref) > 512
            or not isinstance(checker_version, str) or not checker_version.strip()
            or len(checker_version) > 128
        ):
            raise ValueError("CHECKER_PROCESS_IDENTITY_PIN_INVALID")
        env = dict(environment or {})
        for key, value in env.items():
            if (
                not isinstance(key, str) or not isinstance(value, str)
                or key not in {"PATH", "LANG", "LC_ALL", "TZ"}
                or "\x00" in key or "\x00" in value
                or "\n" in key or "\n" in value
            ):
                raise ValueError("CHECKER_PROCESS_ENVIRONMENT_INVALID")
        self.command = tuple(command)
        self.timeout_seconds = float(timeout_seconds)
        self.heartbeat_interval_seconds = float(heartbeat_interval_seconds)
        self.cpu_seconds = cpu_seconds
        self.memory_bytes = memory_bytes
        self.max_input_bytes = max_input_bytes
        self.max_output_bytes = max_output_bytes
        self.max_processes = max_processes
        self.environment = env
        self.checker_ref = checker_ref
        self.checker_version = checker_version
        self.prlimit_path = shutil.which("prlimit", path="/usr/bin:/bin:/usr/sbin:/sbin")

    def check_with_certificate(
        self, plan, task, proof, certificate, *, idempotency_key: str,
        heartbeat: Callable[[], object],
    ) -> CheckerDecision:
        return self.check(
            plan, task, proof, idempotency_key=idempotency_key,
            heartbeat=heartbeat, certificate=certificate,
        )

    def check_with_bundle(
        self, plan, task, proof, certificate, bundle, *,
        idempotency_key: str, heartbeat: Callable[[], object],
    ) -> CheckerDecision:
        if getattr(bundle, "schema_version", None) != "lcse-proof-replay-input/6":
            raise ValueError("CHECKER_PROCESS_INPUT_BUNDLE_SCHEMA_UNSUPPORTED")
        if (
            not isinstance(certificate, ProofCertificateV2)
            or not callable(getattr(bundle, "validate", None))
            or bundle.validate()
            or not callable(getattr(bundle, "to_payload", None))
            or bundle.plan != plan or bundle.task != task
            or bundle.proof != proof or bundle.certificate != certificate
        ):
            raise ValueError("CHECKER_PROCESS_INPUT_BUNDLE_INVALID")
        return self.check(
            plan, task, proof, idempotency_key=idempotency_key,
            heartbeat=heartbeat, certificate=certificate, input_bundle=bundle,
        )

    def check(
        self, plan, task, proof, *, idempotency_key: str,
        heartbeat: Callable[[], object], certificate=None, input_bundle=None,
    ) -> CheckerDecision:
        if (
            input_bundle is not None
            and getattr(input_bundle, "schema_version", None) != "lcse-proof-replay-input/6"
        ):
            raise ValueError("CHECKER_PROCESS_INPUT_BUNDLE_SCHEMA_UNSUPPORTED")
        if (
            not isinstance(idempotency_key, str) or not idempotency_key.strip()
            or len(idempotency_key) > 256 or "\x00" in idempotency_key
            or not callable(heartbeat)
            or getattr(task, "task_id", idempotency_key) != idempotency_key
            or (certificate is not None and (
                not isinstance(certificate, (ProofCertificate, ProofCertificateV2)) or certificate.validate()
            ))
            or (input_bundle is not None and (
                not isinstance(certificate, ProofCertificateV2)
                or not callable(getattr(input_bundle, "validate", None))
                or input_bundle.validate()
                or input_bundle.plan != plan or input_bundle.task != task
                or input_bundle.proof != proof or input_bundle.certificate != certificate
            ))
        ):
            raise ValueError("CHECKER_PROCESS_REQUEST_BINDING_INVALID")
        request = {
            "protocol": BUNDLE_PROTOCOL if input_bundle is not None else PROTOCOL,
            "idempotency_key": idempotency_key,
        }
        if input_bundle is not None:
            # The bundle already contains these exact objects. Avoid duplicating
            # them in the bounded stdin frame, and bind the serialized envelope
            # to the same V6 schema checked on the in-memory object.
            payload = input_bundle.to_payload()
            if (
                not isinstance(payload, Mapping)
                or payload.get("schema_version") != "lcse-proof-replay-input/6"
            ):
                raise ValueError("CHECKER_PROCESS_INPUT_BUNDLE_SCHEMA_UNSUPPORTED")
            request["input_bundle"] = payload
        else:
            request.update({
                "plan": _jsonable(plan),
                "task": _jsonable(task),
                "proof": _jsonable(proof),
                "certificate": (
                    certificate.to_payload()
                    if isinstance(certificate, (ProofCertificate, ProofCertificateV2)) else None
                ),
            })
        try:
            input_bytes = json.dumps(
                request, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError):
            raise ValueError("CHECKER_PROCESS_INPUT_NOT_CANONICAL_JSON") from None
        if len(input_bytes) > self.max_input_bytes:
            raise ValueError("CHECKER_PROCESS_INPUT_TOO_LARGE")

        import resource

        def apply_limits():
            os.umask(0o077)
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            resource.setrlimit(resource.RLIMIT_CPU, (self.cpu_seconds, self.cpu_seconds + 1))
            resource.setrlimit(resource.RLIMIT_AS, (self.memory_bytes, self.memory_bytes))
            resource.setrlimit(resource.RLIMIT_FSIZE, (self.max_output_bytes, self.max_output_bytes))
            resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
            if hasattr(resource, "RLIMIT_NPROC"):
                resource.setrlimit(resource.RLIMIT_NPROC, (self.max_processes, self.max_processes))

        env = {
            "PATH": self.environment.get("PATH", "/usr/bin:/bin"),
            "LANG": self.environment.get("LANG", "C"),
            "LC_ALL": self.environment.get("LC_ALL", "C"),
        }
        if "TZ" in self.environment:
            env["TZ"] = self.environment["TZ"]
        with tempfile.TemporaryDirectory(prefix="lcse-checker-") as cwd:
            with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
                launch_command = self.command
                preexec = apply_limits
                if self.prlimit_path is not None:
                    launch_command = (
                        self.prlimit_path,
                        f"--cpu={self.cpu_seconds}:{self.cpu_seconds + 1}",
                        f"--as={self.memory_bytes}:{self.memory_bytes}",
                        f"--fsize={self.max_output_bytes}:{self.max_output_bytes}",
                        "--nofile=32:32",
                        f"--nproc={self.max_processes}:{self.max_processes}",
                        "--core=0:0", "--", *self.command,
                    )
                    preexec = None
                process = subprocess.Popen(
                    launch_command,
                    stdin=subprocess.PIPE,
                    stdout=stdout_file,
                    stderr=stderr_file,
                    cwd=cwd,
                    env=env,
                    close_fds=True,
                    start_new_session=True,
                    preexec_fn=preexec,
                )
                stop = threading.Event()
                heartbeat_errors: list[BaseException] = []

                def renew_lease():
                    while not stop.wait(self.heartbeat_interval_seconds):
                        try:
                            heartbeat()
                        except BaseException as exc:
                            heartbeat_errors.append(exc)
                            _kill_process_group(process)
                            stop.set()
                            return

                heartbeat_thread = threading.Thread(
                    target=renew_lease, name="lcse-checker-lease-heartbeat", daemon=True,
                )
                heartbeat_thread.start()
                timed_out = False
                try:
                    process.communicate(input=input_bytes, timeout=self.timeout_seconds)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    _kill_process_group(process)
                    process.communicate()
                except BaseException:
                    _kill_process_group(process)
                    process.communicate()
                    raise
                finally:
                    stop.set()
                    heartbeat_thread.join(timeout=max(1.0, self.heartbeat_interval_seconds * 2))

                if heartbeat_errors:
                    raise RuntimeError("CHECKER_PROCESS_HEARTBEAT_FAILED") from heartbeat_errors[0]
                if timed_out:
                    raise TimeoutError("CHECKER_PROCESS_TIMEOUT")
                if process.returncode != 0:
                    stderr_file.seek(0)
                    diagnostic = stderr_file.read(4096).decode("utf-8", errors="replace")
                    diagnostic = "".join(
                        char for char in diagnostic
                        if char.isalnum() or char in " _:-.\n"
                    )[:512].strip()
                    suffix = ("|" + diagnostic) if diagnostic else ""
                    raise RuntimeError("CHECKER_PROCESS_EXIT_NONZERO" + suffix)

                stdout_file.seek(0, os.SEEK_END)
                output_size = stdout_file.tell()
                if output_size > self.max_output_bytes:
                    raise ValueError("CHECKER_PROCESS_OUTPUT_TOO_LARGE")
                stdout_file.seek(0)
                output_bytes = stdout_file.read(self.max_output_bytes + 1)
                if len(output_bytes) > self.max_output_bytes:
                    raise ValueError("CHECKER_PROCESS_OUTPUT_TOO_LARGE")

        try:
            response = json.loads(
                output_bytes.decode("utf-8"),
                object_pairs_hook=_reject_duplicate_keys,
                parse_constant=lambda _value: (_ for _ in ()).throw(
                    ValueError("CHECKER_PROCESS_NONFINITE_JSON_NUMBER")
                ),
            )
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            raise ValueError("CHECKER_PROCESS_RESPONSE_INVALID_JSON") from None
        expected_protocol = BUNDLE_PROTOCOL if input_bundle is not None else PROTOCOL
        if (
            not isinstance(response, dict)
            or set(response) != {"protocol", "idempotency_key", "decision"}
            or response.get("protocol") != expected_protocol
            or response.get("idempotency_key") != idempotency_key
            or not isinstance(response.get("decision"), dict)
        ):
            raise ValueError("CHECKER_PROCESS_RESPONSE_ENVELOPE_INVALID")
        decision = response["decision"]
        required = {
            "checker_ref", "checker_version", "status", "certificate_digest",
            "dependency_refs", "evidence_refs", "assumption_refs",
        }
        allowed_shapes = (required, required | {"instance_ref"})
        if input_bundle is not None:
            allowed_shapes = tuple(shape | {"input_bundle_digest"} for shape in allowed_shapes)
        if set(decision) not in allowed_shapes:
            raise ValueError("CHECKER_PROCESS_DECISION_SHAPE_INVALID")
        if input_bundle is not None and decision.get("input_bundle_digest") != input_bundle.bundle_digest:
            raise ValueError("CHECKER_PROCESS_INPUT_BUNDLE_DIGEST_MISMATCH")
        if self.checker_ref is not None and (
            decision.get("checker_ref") != self.checker_ref
            or decision.get("checker_version") != self.checker_version
        ):
            raise ValueError("CHECKER_PROCESS_IDENTITY_MISMATCH")
        if any(not isinstance(decision[key], list) for key in (
            "dependency_refs", "evidence_refs", "assumption_refs",
        )):
            raise ValueError("CHECKER_PROCESS_DECISION_REFS_INVALID")
        try:
            status = ProofRevalidationStatus(decision["status"])
        except (TypeError, ValueError):
            raise ValueError("CHECKER_PROCESS_DECISION_STATUS_INVALID") from None
        return CheckerDecision(
            checker_ref=decision["checker_ref"],
            checker_version=decision["checker_version"],
            status=status,
            certificate_digest=decision["certificate_digest"],
            dependency_refs=tuple(decision["dependency_refs"]),
            evidence_refs=tuple(decision["evidence_refs"]),
            assumption_refs=tuple(decision["assumption_refs"]),
            instance_ref=decision.get("instance_ref", ""),
            input_bundle_digest=decision.get("input_bundle_digest", ""),
        )
