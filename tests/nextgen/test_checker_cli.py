from datetime import datetime, timezone

import pytest

from lcse_nextgen.checker_cli import _reject_duplicate_keys, decode_request, handle_request
from lcse_nextgen.checker_executor import CheckerDecision
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.locality import LocalProofRecord, LocalScope, ScopeExpansionDelta, ProofKind
from lcse_nextgen.proof_certificate_v2 import (
    ProofCertificateNodeV2, ProofCertificateV2, rule_protocol_digest_v2,
)
from lcse_nextgen.proof_revalidation import (
    ProofRevalidationStatus, build_proof_revalidation_plan,
)
from lcse_nextgen.subprocess_proof_checker import _jsonable, PROTOCOL


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)


def request_payload():
    old_scope = LocalScope(
        "scope:cli", "target:cli", "anchor:cli", "universe:cli:v1",
        "target-contract:cli", "sem:cli:v1", "rules:cli:v1",
        "a" * 64, "precision:exact",
        tenant_ref="tenant:cli", claim_ref="claim:cli",
    )
    new_scope = LocalScope(
        "scope:cli", "target:cli", "anchor:cli", "universe:cli:v1",
        "target-contract:cli", "sem:cli:v1", "rules:cli:v2",
        "a" * 64, "precision:exact",
        tenant_ref="tenant:cli", claim_ref="claim:cli",
    )
    output = {
        "structure_ref": "structure:cli",
        "assignment": {"amount": 7},
        "effect": "ALLOW",
    }
    node = ProofCertificateNodeV2(
        "proof-node:cli", "rule:cli", "1.0.0", "b" * 64,
        (), (), "claim:cli", ("evidence:cli",), (),
        output, digest(output),
    )
    nodes = (node,)
    certificate = ProofCertificateV2(
        "proof:cli", old_scope.scope_digest, node.node_ref, nodes,
        ("evidence:cli",), (), NOW.isoformat(), rule_protocol_digest_v2(nodes),
    )
    proof = LocalProofRecord(
        "proof:cli", old_scope, ProofKind.INSTANCE, (),
        ("evidence:cli",), (), certificate.certificate_digest, "2.0",
    )
    plan = build_proof_revalidation_plan(
        (proof,), ScopeExpansionDelta(new_scope, rules_changed=True), now=NOW,
    )
    task = plan.tasks[0]
    return {
        "protocol": PROTOCOL,
        "idempotency_key": task.task_id,
        "plan": _jsonable(plan),
        "task": _jsonable(task),
        "proof": _jsonable(proof),
        "certificate": certificate.to_payload(),
    }


class FakeChecker:
    def check_with_certificate(self, plan, task, proof, certificate, *, idempotency_key, heartbeat):
        heartbeat()
        return CheckerDecision(
            "checker:cli", "2.0", ProofRevalidationStatus.PASS,
            certificate.certificate_digest,
            tuple(sorted(proof.dependency_refs)),
            tuple(sorted(proof.evidence_refs)),
            tuple(sorted(proof.assumption_refs)),
        )


def test_checker_cli_decodes_v2_certificate_and_emits_strict_envelope():
    payload = request_payload()
    plan, task, proof, certificate, key = decode_request(payload)
    assert plan.validate() == ()
    assert task.task_id == key
    assert proof.proof_ref == certificate.proof_ref
    response = handle_request(payload, FakeChecker())
    assert response["protocol"] == PROTOCOL
    assert response["idempotency_key"] == key
    assert response["decision"]["status"] == "PASS"
    assert response["decision"]["certificate_digest"] == certificate.certificate_digest


def test_checker_cli_rejects_unknown_request_fields_and_duplicate_json_keys():
    payload = request_payload()
    payload["unrecognized"] = True
    with pytest.raises(ValueError, match="ENVELOPE_INVALID"):
        decode_request(payload)
    with pytest.raises(ValueError, match="DUPLICATE_JSON_KEY"):
        _reject_duplicate_keys([("protocol", PROTOCOL), ("protocol", PROTOCOL)])


def test_checker_cli_rejects_task_certificate_and_idempotency_substitution():
    payload = request_payload()
    payload["idempotency_key"] = "proof-revalidation-task:substituted"
    with pytest.raises(ValueError, match="REQUEST_BINDING_INVALID"):
        decode_request(payload)


def test_checker_cli_main_reads_bounded_stdin_and_writes_only_protocol_json(monkeypatch):
    import io
    import json
    import sys
    import lcse_nextgen.checker_cli as cli

    payload = request_payload()
    stdin = type("Input", (), {"buffer": io.BytesIO(json.dumps(payload).encode("utf-8"))})()
    output_buffer = io.BytesIO()
    stdout = type("Output", (), {
        "buffer": output_buffer,
    })()
    monkeypatch.setattr(sys, "stdin", stdin)
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(cli, "_load_factory", lambda _spec: FakeChecker())

    assert cli.main(["--factory", "tests:fake"]) == 0
    response = json.loads(output_buffer.getvalue())
    assert response["protocol"] == PROTOCOL
    assert response["decision"]["status"] == "PASS"


def test_checker_cli_rejects_oversized_integer_and_nonfinite_float():
    from lcse_nextgen.checker_cli import _parse_float, _parse_int
    with pytest.raises(ValueError, match="INTEGER_TOO_LARGE"):
        _parse_int("9" * 1235)
    with pytest.raises(ValueError, match="NONFINITE_JSON_NUMBER"):
        _parse_float("1e10000")
