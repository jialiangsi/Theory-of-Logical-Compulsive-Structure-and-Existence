"""Strict one-shot JSON process entrypoint for independent proof checkers.

Deploy this module inside an externally sandboxed image and provide a trusted
factory as module:function. The factory constructs the checker and its
read-only, tenant-scoped dependencies from deployment-controlled identity and
secret mounts. No credentials or ambient environment are inherited from the
parent adapter.
"""
from __future__ import annotations

import argparse
from dataclasses import fields
import importlib
import json
import sys
from typing import Any, Mapping

from .checker_executor import CheckerDecision
from .locality import LocalProofRecord, LocalScope, ProofKind
from .proof_certificate import proof_certificate_from_payload
from .proof_revalidation import (
    ProofImpactKind, ProofRevalidationAction, ProofRevalidationPlan,
    ProofRevalidationTask,
)
from .subprocess_proof_checker import PROTOCOL, BUNDLE_PROTOCOL
from .proof_replay_bundle import ProofReplayInputBundle


def _strict_dataclass_fields(cls, value: Mapping[str, Any], code: str) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != {item.name for item in fields(cls)}:
        raise ValueError(code)
    return dict(value)


def _decode_scope(raw: Mapping[str, Any]) -> LocalScope:
    values = _strict_dataclass_fields(LocalScope, raw, "CHECKER_CLI_SCOPE_FIELDS_INVALID")
    for name in ("assumptions", "related_claim_refs"):
        if not isinstance(values[name], list):
            raise ValueError("CHECKER_CLI_SCOPE_ARRAY_INVALID")
        values[name] = tuple(values[name])
    return LocalScope(**values)


def _decode_task(raw: Mapping[str, Any]) -> ProofRevalidationTask:
    if not isinstance(raw, Mapping):
        raise ValueError("CHECKER_CLI_TASK_FIELDS_INVALID")
    expected = {item.name for item in fields(ProofRevalidationTask)}
    legacy = expected - {"depends_on_proof_refs"}
    if set(raw) not in (expected, legacy):
        raise ValueError("CHECKER_CLI_TASK_FIELDS_INVALID")
    values = dict(raw)
    values.setdefault("depends_on_proof_refs", [])
    if (
        not isinstance(values["invalidation_reasons"], list)
        or not isinstance(values["depends_on_proof_refs"], list)
    ):
        raise ValueError("CHECKER_CLI_TASK_ARRAY_INVALID")
    values["invalidation_reasons"] = tuple(values["invalidation_reasons"])
    values["depends_on_proof_refs"] = tuple(values["depends_on_proof_refs"])
    try:
        values["impact"] = ProofImpactKind(values["impact"])
        values["action"] = ProofRevalidationAction(values["action"])
    except (TypeError, ValueError):
        raise ValueError("CHECKER_CLI_TASK_ENUM_INVALID") from None
    return ProofRevalidationTask(**values)


def decode_request(payload: Mapping[str, Any]):
    if (
        not isinstance(payload, Mapping)
        or set(payload) != {"protocol", "idempotency_key", "plan", "task", "proof", "certificate"}
        or payload.get("protocol") != PROTOCOL
        or not isinstance(payload.get("idempotency_key"), str)
        or not payload["idempotency_key"].strip()
    ):
        raise ValueError("CHECKER_CLI_REQUEST_ENVELOPE_INVALID")

    plan_values = _strict_dataclass_fields(
        ProofRevalidationPlan, payload["plan"], "CHECKER_CLI_PLAN_FIELDS_INVALID",
    )
    plan_values["new_scope"] = _decode_scope(plan_values["new_scope"])
    if not isinstance(plan_values["tasks"], list):
        raise ValueError("CHECKER_CLI_PLAN_TASKS_INVALID")
    plan_values["tasks"] = tuple(_decode_task(item) for item in plan_values["tasks"])
    if not isinstance(plan_values["retained_old_scope_proof_refs"], list):
        raise ValueError("CHECKER_CLI_PLAN_RETAINED_REFS_INVALID")
    plan_values["retained_old_scope_proof_refs"] = tuple(
        plan_values["retained_old_scope_proof_refs"]
    )
    plan = ProofRevalidationPlan(**plan_values)

    task = _decode_task(payload["task"])
    proof_values = _strict_dataclass_fields(
        LocalProofRecord, payload["proof"], "CHECKER_CLI_PROOF_FIELDS_INVALID",
    )
    proof_values["scope"] = _decode_scope(proof_values["scope"])
    for name in ("dependency_refs", "evidence_refs", "assumption_refs"):
        if not isinstance(proof_values[name], list):
            raise ValueError("CHECKER_CLI_PROOF_ARRAY_INVALID")
        proof_values[name] = tuple(proof_values[name])
    try:
        proof_values["proof_kind"] = ProofKind(proof_values["proof_kind"])
    except (TypeError, ValueError):
        raise ValueError("CHECKER_CLI_PROOF_KIND_INVALID") from None
    proof = LocalProofRecord(**proof_values)

    certificate_payload = payload["certificate"]
    if not isinstance(certificate_payload, Mapping):
        raise ValueError("CHECKER_CLI_CERTIFICATE_REQUIRED")
    certificate = proof_certificate_from_payload(certificate_payload)

    if (
        plan.validate()
        or task.validate()
        or proof.validate()
        or certificate.validate()
        or task.task_id != payload["idempotency_key"]
        or not any(
            item.task_id == task.task_id and item.task_digest == task.task_digest
            for item in plan.tasks
        )
        or task.proof_ref != proof.proof_ref
        or task.old_scope_digest != proof.scope.scope_digest
        or task.new_scope_digest != plan.new_scope.scope_digest
        or certificate.proof_ref != proof.proof_ref
        or certificate.scope_digest != proof.scope.scope_digest
        or certificate.certificate_digest != proof.certificate_digest
        or certificate.dependency_refs != tuple(sorted(proof.dependency_refs))
        or certificate.evidence_refs != tuple(sorted(proof.evidence_refs))
        or certificate.assumption_refs != tuple(sorted(proof.assumption_refs))
    ):
        raise ValueError("CHECKER_CLI_REQUEST_BINDING_INVALID")
    return plan, task, proof, certificate, payload["idempotency_key"]


def decode_bundle_request(payload: Mapping[str, Any]):
    if (
        not isinstance(payload, Mapping)
        or set(payload) != {"protocol", "idempotency_key", "input_bundle"}
        or payload.get("protocol") != BUNDLE_PROTOCOL
        or not isinstance(payload.get("idempotency_key"), str)
        or not payload["idempotency_key"].strip()
        or len(payload["idempotency_key"]) > 256
    ):
        raise ValueError("CHECKER_CLI_BUNDLE_ENVELOPE_INVALID")
    bundle = ProofReplayInputBundle.from_payload(payload["input_bundle"])
    if (
        not isinstance(bundle, ProofReplayInputBundle)
        or bundle.validate()
        or bundle.task.task_id != payload["idempotency_key"]
        or bundle.task not in bundle.plan.tasks
        or bundle.task.proof_ref != bundle.proof.proof_ref
        or bundle.task.old_scope_digest != bundle.proof.scope.scope_digest
        or bundle.task.new_scope_digest != bundle.plan.new_scope.scope_digest
        or bundle.certificate.proof_ref != bundle.proof.proof_ref
        or bundle.certificate.scope_digest != bundle.proof.scope.scope_digest
        or bundle.certificate.certificate_digest != bundle.proof.certificate_digest
    ):
        raise ValueError("CHECKER_CLI_BUNDLE_BINDING_INVALID")
    return bundle.plan, bundle.task, bundle.proof, bundle.certificate, bundle, payload["idempotency_key"]


def handle_request(payload: Mapping[str, Any], checker: Any) -> dict[str, Any]:
    is_bundle = isinstance(payload, Mapping) and payload.get("protocol") == BUNDLE_PROTOCOL
    if is_bundle:
        if not callable(getattr(checker, "check_with_bundle", None)):
            raise ValueError("CHECKER_CLI_BUNDLE_CHECKER_INTERFACE_INVALID")
        plan, task, proof, certificate, bundle, idempotency_key = decode_bundle_request(payload)
        decision = checker.check_with_bundle(
            plan, task, proof, certificate, bundle,
            idempotency_key=idempotency_key,
            heartbeat=lambda: None,
        )
    else:
        if not callable(getattr(checker, "check_with_certificate", None)):
            raise ValueError("CHECKER_CLI_CHECKER_INTERFACE_INVALID")
        plan, task, proof, certificate, idempotency_key = decode_request(payload)
        bundle = None
        decision = checker.check_with_certificate(
            plan, task, proof, certificate,
            idempotency_key=idempotency_key,
            heartbeat=lambda: None,
        )
    if (
        not isinstance(decision, CheckerDecision)
        or decision.validate(task)
        or decision.certificate_digest != certificate.certificate_digest
        or decision.dependency_refs != tuple(sorted(proof.dependency_refs))
        or decision.evidence_refs != tuple(sorted(proof.evidence_refs))
        or decision.assumption_refs != tuple(sorted(proof.assumption_refs))
        or (bundle is not None and decision.input_bundle_digest != bundle.bundle_digest)
        or (bundle is None and decision.input_bundle_digest)
    ):
        raise ValueError("CHECKER_CLI_DECISION_BINDING_INVALID")
    decision_payload = {
        "checker_ref": decision.checker_ref,
        "checker_version": decision.checker_version,
        "status": decision.status.value,
        "certificate_digest": decision.certificate_digest,
        "dependency_refs": list(decision.dependency_refs),
        "evidence_refs": list(decision.evidence_refs),
        "assumption_refs": list(decision.assumption_refs),
    }
    if decision.instance_ref:
        decision_payload["instance_ref"] = decision.instance_ref
    if bundle is not None:
        decision_payload["input_bundle_digest"] = bundle.bundle_digest
    return {
        "protocol": BUNDLE_PROTOCOL if bundle is not None else PROTOCOL,
        "idempotency_key": idempotency_key,
        "decision": decision_payload,
    }


def _parse_int(value: str) -> int:
    if len(value.lstrip("-")) > 1234:
        raise ValueError("CHECKER_CLI_INTEGER_TOO_LARGE")
    return int(value)


def _parse_float(value: str) -> float:
    import math
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("CHECKER_CLI_NONFINITE_JSON_NUMBER")
    return result


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("CHECKER_CLI_DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _load_factory(spec: str):
    if not isinstance(spec, str) or ":" not in spec:
        raise ValueError("CHECKER_CLI_FACTORY_SPEC_INVALID")
    module_name, function_name = spec.split(":", 1)
    if not module_name or not function_name or not module_name.replace("_", "a").replace(".", "a").isalnum():
        raise ValueError("CHECKER_CLI_FACTORY_SPEC_INVALID")
    module = importlib.import_module(module_name)
    factory = getattr(module, function_name, None)
    if not callable(factory):
        raise ValueError("CHECKER_CLI_FACTORY_NOT_CALLABLE")
    checker = factory()
    if not any(callable(getattr(checker, method, None)) for method in (
        "check_with_certificate", "check_with_bundle",
    )):
        raise ValueError("CHECKER_CLI_FACTORY_RESULT_INVALID")
    return checker


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lcse-proof-checker")
    parser.add_argument("--factory", required=True, help="trusted module:function checker factory")
    parser.add_argument("--max-input-bytes", type=int, default=8 * 1024 * 1024)
    parser.add_argument("--max-output-bytes", type=int, default=1024 * 1024)
    args = parser.parse_args(argv)
    if not 1024 <= args.max_input_bytes <= 16 * 1024 * 1024:
        raise SystemExit(64)
    if not 1024 <= args.max_output_bytes <= 8 * 1024 * 1024:
        raise SystemExit(64)
    try:
        raw = sys.stdin.buffer.read(args.max_input_bytes + 1)
        if len(raw) > args.max_input_bytes:
            raise ValueError("CHECKER_CLI_INPUT_TOO_LARGE")
        payload = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_int=_parse_int,
            parse_float=_parse_float,
            parse_constant=lambda _value: (_ for _ in ()).throw(
                ValueError("CHECKER_CLI_NONFINITE_JSON_NUMBER")
            ),
        )
        checker = _load_factory(args.factory)
        response = handle_request(payload, checker)
        output = json.dumps(
            response, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
        if len(output) > args.max_output_bytes:
            raise ValueError("CHECKER_CLI_OUTPUT_TOO_LARGE")
        sys.stdout.buffer.write(output)
        sys.stdout.buffer.flush()
        return 0
    except Exception as exc:
        # Never write diagnostic material to stdout; parent sees non-zero exit.
        sys.stderr.write(type(exc).__name__ + ":" + str(exc)[:512] + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
