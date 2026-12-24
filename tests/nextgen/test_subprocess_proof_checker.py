from dataclasses import dataclass
import json
import os
import sys
import time

import pytest

from lcse_nextgen.proof_revalidation import ProofRevalidationStatus
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.proof_certificate import ProofCertificate, ProofCertificateNode, rule_protocol_digest_for_nodes
from lcse_nextgen.subprocess_proof_checker import (
    BUNDLE_PROTOCOL, PROTOCOL, SubprocessIndependentProofChecker,
)
from lcse_nextgen.proof_certificate_v2 import (
    ProofCertificateNodeV2, ProofCertificateV2, rule_protocol_digest_v2,
)


@dataclass(frozen=True)
class Task:
    task_id: str
    requires_instance_validation: bool = False


def command(script):
    return (sys.executable, "-c", script)


def response_script(*, delay=0.0, extra=''):
    return (
        "import json,sys,time,os; "
        "req=json.loads(sys.stdin.read()); "
        f"time.sleep({delay}); "
        "decision={'checker_ref':'checker:isolated','checker_version':'1',"
        "'status':'PASS','certificate_digest':'" + "a" * 64 + "',"
        "'dependency_refs':[],'evidence_refs':['evidence:1'],"
        "'assumption_refs':[]}; "
        + extra
        + "print(json.dumps({'protocol':'" + PROTOCOL + "',"
          "'idempotency_key':req['idempotency_key'],'decision':decision}))"
    )


def test_subprocess_checker_returns_strict_decision_and_renews_lease():
    calls = []
    checker = SubprocessIndependentProofChecker(
        command(response_script(delay=0.35)),
        timeout_seconds=2, heartbeat_interval_seconds=0.1,
        cpu_seconds=5, memory_bytes=256 * 1024 * 1024,
    )
    decision = checker.check(
        {"plan_id": "plan:1"}, Task("task:1"), {"proof_ref": "proof:1"},
        idempotency_key="task:1", heartbeat=lambda: calls.append("renew"),
    )
    assert decision.status is ProofRevalidationStatus.PASS
    assert decision.checker_ref == "checker:isolated"
    assert decision.evidence_refs == ("evidence:1",)
    assert len(calls) >= 1


def test_subprocess_checker_enforces_pinned_checker_identity():
    checker = SubprocessIndependentProofChecker(
        command(response_script()),
        checker_ref="checker:expected",
        checker_version="1",
        timeout_seconds=2, heartbeat_interval_seconds=0.1,
        cpu_seconds=5, memory_bytes=256 * 1024 * 1024,
    )
    with pytest.raises(ValueError, match="CHECKER_PROCESS_IDENTITY_MISMATCH"):
        checker.check(
            None, Task("task:identity-pin"), None,
            idempotency_key="task:identity-pin", heartbeat=lambda: None,
        )


def test_subprocess_checker_requires_complete_identity_pin():
    with pytest.raises(ValueError, match="CHECKER_PROCESS_IDENTITY_PIN_INCOMPLETE"):
        SubprocessIndependentProofChecker(
            command("print('unused')"), checker_ref="checker:only",
        )


def test_subprocess_checker_fails_closed_on_timeout_and_heartbeat_loss():
    timeout_checker = SubprocessIndependentProofChecker(
        command(response_script(delay=1.0)),
        timeout_seconds=0.2, heartbeat_interval_seconds=0.1,
        cpu_seconds=3, memory_bytes=256 * 1024 * 1024,
    )
    with pytest.raises(TimeoutError, match="CHECKER_PROCESS_TIMEOUT"):
        timeout_checker.check(
            None, Task("task:timeout"), None,
            idempotency_key="task:timeout", heartbeat=lambda: None,
        )

    heartbeat_checker = SubprocessIndependentProofChecker(
        command(response_script(delay=1.0)),
        timeout_seconds=3, heartbeat_interval_seconds=0.1,
        cpu_seconds=5, memory_bytes=256 * 1024 * 1024,
    )
    def lost_lease():
        raise RuntimeError("lease lost")
    with pytest.raises(RuntimeError, match="CHECKER_PROCESS_HEARTBEAT_FAILED"):
        heartbeat_checker.check(
            None, Task("task:lease"), None,
            idempotency_key="task:lease", heartbeat=lost_lease,
        )


def test_subprocess_checker_rejects_malformed_or_unbound_response():
    malformed = SubprocessIndependentProofChecker(
        command("print('{not-json}')"),
        timeout_seconds=2, heartbeat_interval_seconds=0.1,
        cpu_seconds=5, memory_bytes=256 * 1024 * 1024,
    )
    with pytest.raises(ValueError, match="CHECKER_PROCESS_RESPONSE_INVALID_JSON"):
        malformed.check(
            None, Task("task:malformed"), None,
            idempotency_key="task:malformed", heartbeat=lambda: None,
        )

    unbound_script = (
        "import json,sys; req=json.loads(sys.stdin.read()); "
        "print(json.dumps({'protocol':'" + PROTOCOL + "',"
        "'idempotency_key':'another-task','decision':{}}))"
    )
    unbound = SubprocessIndependentProofChecker(
        command(unbound_script),
        timeout_seconds=2, heartbeat_interval_seconds=0.1,
        cpu_seconds=5, memory_bytes=256 * 1024 * 1024,
    )
    with pytest.raises(ValueError, match="CHECKER_PROCESS_RESPONSE_ENVELOPE_INVALID"):
        unbound.check(
            None, Task("task:unbound"), None,
            idempotency_key="task:unbound", heartbeat=lambda: None,
        )


def test_subprocess_checker_does_not_inherit_unapproved_environment(monkeypatch):
    with pytest.raises(ValueError, match="CHECKER_PROCESS_ENVIRONMENT_INVALID"):
        SubprocessIndependentProofChecker(
            command("print('unused')"),
            environment={"LCSE_CHECKER_TOKEN": "secret"},
        )
    monkeypatch.setenv("LCSE_TEST_SECRET", "must-not-leak")
    script = (
        "import json,sys,os; req=json.loads(sys.stdin.read()); "
        "decision={'checker_ref':'checker:isolated','checker_version':'1',"
        "'status':'FAIL','certificate_digest':'','dependency_refs':[],"
        "'evidence_refs':[],'assumption_refs':[]}; "
        "decision['checker_version']=os.environ.get('LCSE_TEST_SECRET','absent'); "
        "print(json.dumps({'protocol':'" + PROTOCOL + "',"
        "'idempotency_key':req['idempotency_key'],'decision':decision}))"
    )
    checker = SubprocessIndependentProofChecker(
        command(script), timeout_seconds=2, heartbeat_interval_seconds=0.1,
        cpu_seconds=5, memory_bytes=256 * 1024 * 1024,
    )
    decision = checker.check(
        None, Task("task:env"), None,
        idempotency_key="task:env", heartbeat=lambda: None,
    )
    assert decision.checker_version == "absent"



def test_subprocess_checker_receives_verified_certificate_payload():
    output = {"structure_ref": "structure:child", "value": True}
    node = ProofCertificateNode(
        "proof-node:child", "rule:child", "v1", (), ("evidence:child",), (),
        output, digest(output), digest({"rule": "child"}),
    )
    certificate = ProofCertificate(
        proof_ref="proof:child",
        scope_digest="c" * 64,
        root_node_ref=node.node_ref,
        nodes=(node,),
        evidence_refs=("evidence:child",),
        assumption_refs=(),
        created_at="2026-12-21T12:00:00+00:00",
        rule_protocol_digest=rule_protocol_digest_for_nodes((node,)),
    )
    script = (
        "import json,sys; req=json.loads(sys.stdin.read()); "
        "assert set(req)=={'protocol','idempotency_key','plan','task','proof','certificate'}; "
        "assert req['certificate']['certificate_digest']; "
        "decision={'checker_ref':'checker:isolated','checker_version':'1',"
        "'status':'PASS','certificate_digest':req['certificate']['certificate_digest'],"
        "'dependency_refs':[],'evidence_refs':['evidence:child'],'assumption_refs':[]}; "
        "print(json.dumps({'protocol':'" + PROTOCOL + "',"
        "'idempotency_key':req['idempotency_key'],'decision':decision}))"
    )
    checker = SubprocessIndependentProofChecker(
        command(script), timeout_seconds=2, heartbeat_interval_seconds=0.1,
        cpu_seconds=5, memory_bytes=256 * 1024 * 1024,
    )
    decision = checker.check_with_certificate(
        None, Task("task:certificate"), None, certificate,
        idempotency_key="task:certificate", heartbeat=lambda: None,
    )
    assert decision.certificate_digest == certificate.certificate_digest



def test_subprocess_checker_receives_complete_bundle_and_echoes_exact_digest():
    plan = {"plan_id": "proof-revalidation-plan:bundle"}
    task = Task("task:bundle")
    proof = {"proof_ref": "proof:bundle"}
    output = {
        "structure_ref": "structure:bundle",
        "assignment": {"value": 1},
        "effect": "ALLOW",
    }
    node = ProofCertificateNodeV2(
        "proof-node:bundle", "rule:bundle", "1.0.0", "a" * 64,
        (), (), "claim:bundle", ("evidence:bundle",), (), output, digest(output),
    )
    certificate = ProofCertificateV2(
        proof_ref="proof:bundle", scope_digest="b" * 64,
        root_node_ref=node.node_ref, nodes=(node,),
        evidence_refs=("evidence:bundle",), assumption_refs=(),
        created_at="2026-12-21T12:00:00+00:00",
        rule_protocol_digest=rule_protocol_digest_v2((node,)),
    )

    class Bundle:
        def __init__(self):
            self.plan, self.task, self.proof, self.certificate = plan, task, proof, certificate
            self.schema_version = "lcse-proof-replay-input/6"
            self.bundle_digest = "c" * 64
        def validate(self): return ()
        def to_payload(self):
            return {
                "schema_version": "lcse-proof-replay-input/6",
                "bundle_digest": self.bundle_digest,
                "trust_profile_ref": "checker-trust-profile:test",
            }

    bundle = Bundle()
    script = (
        "import json,sys; req=json.loads(sys.stdin.read()); "
        "assert set(req)=={'protocol','idempotency_key','input_bundle'}; "
        "decision={'checker_ref':'checker:isolated','checker_version':'2',"
        "'status':'INCONCLUSIVE','certificate_digest':'','dependency_refs':[],"
        "'evidence_refs':[],'assumption_refs':[],"
        "'input_bundle_digest':req['input_bundle']['bundle_digest']}; "
        "print(json.dumps({'protocol':'" + BUNDLE_PROTOCOL + "',"
        "'idempotency_key':req['idempotency_key'],'decision':decision}))"
    )
    checker = SubprocessIndependentProofChecker(
        command(script), timeout_seconds=2, heartbeat_interval_seconds=0.1,
        cpu_seconds=5, memory_bytes=256 * 1024 * 1024,
    )
    unsupported_bundle = Bundle()
    unsupported_bundle.schema_version = "lcse-proof-replay-input/1"
    with pytest.raises(
        ValueError, match="CHECKER_PROCESS_INPUT_BUNDLE_SCHEMA_UNSUPPORTED",
    ):
        checker.check_with_bundle(
            plan, task, proof, certificate, unsupported_bundle,
            idempotency_key=task.task_id, heartbeat=lambda: None,
        )

    mismatched_payload_bundle = Bundle()
    mismatched_payload_bundle.to_payload = lambda: {
        "schema_version": "lcse-proof-replay-input/1",
        "bundle_digest": mismatched_payload_bundle.bundle_digest,
    }
    with pytest.raises(
        ValueError, match="CHECKER_PROCESS_INPUT_BUNDLE_SCHEMA_UNSUPPORTED",
    ):
        checker.check_with_bundle(
            plan, task, proof, certificate, mismatched_payload_bundle,
            idempotency_key=task.task_id, heartbeat=lambda: None,
        )

    decision = checker.check_with_bundle(
        plan, task, proof, certificate, bundle,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE
    assert decision.input_bundle_digest == bundle.bundle_digest


def test_subprocess_checker_rejects_bundle_digest_not_echoed_by_checker():
    plan = {"plan_id": "proof-revalidation-plan:bundle"}
    task = Task("task:bundle-bad-echo")
    proof = {"proof_ref": "proof:bundle"}
    output = {
        "structure_ref": "structure:bundle",
        "assignment": {"value": 1},
        "effect": "ALLOW",
    }
    node = ProofCertificateNodeV2(
        "proof-node:bundle", "rule:bundle", "1.0.0", "a" * 64,
        (), (), "claim:bundle", ("evidence:bundle",), (), output, digest(output),
    )
    certificate = ProofCertificateV2(
        proof_ref="proof:bundle", scope_digest="b" * 64,
        root_node_ref=node.node_ref, nodes=(node,),
        evidence_refs=("evidence:bundle",), assumption_refs=(),
        created_at="2026-12-21T12:00:00+00:00",
        rule_protocol_digest=rule_protocol_digest_v2((node,)),
    )

    class Bundle:
        def __init__(self):
            self.plan, self.task, self.proof, self.certificate = plan, task, proof, certificate
            self.schema_version = "lcse-proof-replay-input/6"
            self.bundle_digest = "d" * 64
        def validate(self): return ()
        def to_payload(self):
            return {
                "schema_version": self.schema_version,
                "bundle_digest": self.bundle_digest,
            }

    bundle = Bundle()
    script = (
        "import json,sys; req=json.loads(sys.stdin.read()); "
        "decision={'checker_ref':'checker:isolated','checker_version':'2',"
        "'status':'INCONCLUSIVE','certificate_digest':'','dependency_refs':[],"
        "'evidence_refs':[],'assumption_refs':[],"
        "'input_bundle_digest':'" + "0" * 64 + "'}; "
        "print(json.dumps({'protocol':'" + BUNDLE_PROTOCOL + "',"
        "'idempotency_key':req['idempotency_key'],'decision':decision}))"
    )
    checker = SubprocessIndependentProofChecker(
        command(script), timeout_seconds=2, heartbeat_interval_seconds=0.1,
        cpu_seconds=5, memory_bytes=256 * 1024 * 1024,
    )
    with pytest.raises(ValueError, match="CHECKER_PROCESS_INPUT_BUNDLE_DIGEST_MISMATCH"):
        checker.check_with_bundle(
            plan, task, proof, certificate, bundle,
            idempotency_key=task.task_id, heartbeat=lambda: None,
        )


def test_subprocess_checker_request_budget_covers_maximum_v6_bundle_and_envelope():
    from lcse_nextgen.subprocess_proof_checker import MAX_CHECKER_REQUEST_BYTES

    checker = SubprocessIndependentProofChecker(
        command("pass"),
        max_input_bytes=MAX_CHECKER_REQUEST_BYTES,
    )
    assert checker.max_input_bytes == MAX_CHECKER_REQUEST_BYTES
    with pytest.raises(ValueError, match="CHECKER_PROCESS_INPUT_LIMIT_INVALID"):
        SubprocessIndependentProofChecker(
            command("pass"),
            max_input_bytes=MAX_CHECKER_REQUEST_BYTES + 1,
        )
