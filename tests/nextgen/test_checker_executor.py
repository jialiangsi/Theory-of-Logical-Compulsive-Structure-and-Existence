from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from lcse_nextgen.checker_executor import (
    CheckerDecision,
    ProofRevalidationCheckerExecutor,
)
from lcse_nextgen.locality import LocalProofRecord, LocalScope, ProofKind, ScopeExpansionDelta
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.proof_certificate import ProofCertificate, ProofCertificateNode, rule_protocol_digest_for_nodes
from lcse_nextgen.proof_certificate_v2 import (
    ProofCertificateNodeV2, ProofCertificateV2, rule_protocol_digest_v2,
)
from lcse_nextgen.proof_certificate_store import InMemoryProofCertificateStore
from lcse_nextgen.proof_revalidation import (
    HMACProofRevalidationVerifier,
    ProofRevalidationStatus,
    build_proof_revalidation_plan,
)


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
KEY = b"checker-executor-test-key-with-at-least-32-bytes"


def make_plan():
    old_scope = LocalScope(
        "tenant-checker:local", "target:checker", "anchor:checker",
        "universe:checker:1", "goal:checker", "sem:checker", "rules:checker",
        "evidence:checker:1", "precision:exact", ("assumption:bounded",),
    )
    proof = LocalProofRecord(
        "proof:checker", old_scope, ProofKind.INSTANCE,
        ("dep:identity",), ("evidence:checker:1",), ("assumption:bounded",),
        "a" * 64, "checker:1",
    )
    new_scope = replace(old_scope, evidence_snapshot_digest="evidence:checker:2")
    delta = ScopeExpansionDelta(new_scope, revoked_evidence_refs=("evidence:checker:1",))
    plan = build_proof_revalidation_plan((proof,), delta, now=NOW)
    return proof, plan, plan.tasks[0]


class FakeChecker:
    def __init__(self, decision):
        self.decision = decision
        self.calls = 0

    def check(self, plan, task, proof, *, idempotency_key, heartbeat):
        self.calls += 1
        assert idempotency_key == task.task_id
        assert plan.new_scope.scope_digest == task.new_scope_digest
        assert proof.proof_ref == task.proof_ref
        return self.decision


def valid_decision(**changes):
    values = dict(
        checker_ref="checker:isolated-service",
        checker_version="2.1.0",
        status=ProofRevalidationStatus.PASS,
        certificate_digest="b" * 64,
        dependency_refs=("dep:identity",),
        evidence_refs=("evidence:checker:2",),
        assumption_refs=("assumption:bounded",),
    )
    values.update(changes)
    return CheckerDecision(**values)


def make_executor(decision):
    checker = FakeChecker(decision)
    signer = HMACProofRevalidationVerifier(KEY, "signer:proof-revalidation")
    executor = ProofRevalidationCheckerExecutor(
        checker, signer,
        checker_ref="checker:isolated-service",
        checker_version="2.1.0",
        receipt_ttl_seconds=120,
        clock=lambda: NOW,
    )
    return executor, checker


def test_v2_certificate_dependencies_are_bound_through_typed_local_proof_nodes():
    from lcse_nextgen.checker_executor import _certificate_dependency_refs

    output = {
        "structure_ref": "structure:proof-reference",
        "assignment": {
            "proof_ref": "proof:child",
            "source_kind": "LOCAL_PROOF_CERTIFICATE",
            "participant_ref": "",
            "source_scope_digest": "a" * 64,
            "source_certificate_digest": "b" * 64,
            "source_contract_ref": "proof-target-contract:child",
            "source_receipt_ref": "",
        },
        "effect": "ECOLOGICAL_PROOF_REFERENCE:proof:child:PROVEN",
    }
    node = ProofCertificateNodeV2(
        node_ref="proof-node:child-reference",
        rule_ref="rule:lcse.ecological.proof_reference.local",
        rule_version="1.0.0",
        rule_digest="c" * 64,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref="claim:checker",
        evidence_refs=(),
        assumption_refs=(),
        output_structure=output,
        output_digest=digest(output),
    )
    certificate = ProofCertificateV2(
        proof_ref="proof:parent",
        scope_digest="d" * 64,
        root_node_ref=node.node_ref,
        nodes=(node,),
        evidence_refs=(),
        assumption_refs=(),
        created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_v2((node,)),
    )
    assert certificate.validate() == ()
    assert certificate.dependency_refs == ()
    assert _certificate_dependency_refs(certificate) == ("proof:child",)


def test_v2_certificate_dependency_binding_rejects_duplicate_or_malformed_references():
    from lcse_nextgen.checker_executor import _certificate_dependency_refs

    def node(node_ref, proof_ref):
        output = {
            "structure_ref": "structure:proof-reference",
            "assignment": {
                "proof_ref": proof_ref,
                "source_kind": "LOCAL_PROOF_CERTIFICATE",
                "participant_ref": "",
                "source_scope_digest": "a" * 64,
                "source_certificate_digest": "b" * 64,
                "source_contract_ref": "proof-target-contract:child",
                "source_receipt_ref": "",
            },
            "effect": "ECOLOGICAL_PROOF_REFERENCE:" + proof_ref + ":PROVEN",
        }
        return ProofCertificateNodeV2(
            node_ref=node_ref,
            rule_ref="rule:lcse.ecological.proof_reference.local",
            rule_version="1.0.0",
            rule_digest="c" * 64,
            input_node_refs=(),
            input_slot_refs=(),
            claim_ref="claim:checker",
            evidence_refs=(),
            assumption_refs=(),
            output_structure=output,
            output_digest=digest(output),
        )

    first = node("proof-node:child-reference-1", "proof:child")
    second = node("proof-node:child-reference-2", "proof:child")
    duplicate = ProofCertificateV2(
        proof_ref="proof:parent", scope_digest="d" * 64,
        root_node_ref=second.node_ref, nodes=(first, second),
        evidence_refs=(), assumption_refs=(), created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_v2((first, second)),
    )
    assert _certificate_dependency_refs(duplicate) is None


def test_checker_executor_binds_independent_decision_and_signed_receipt():
    proof, plan, task = make_plan()
    executor, checker = make_executor(valid_decision(
        status=ProofRevalidationStatus.INCONCLUSIVE, certificate_digest="",
    ))
    heartbeats = []
    receipt = executor.execute(
        plan, task, proof, idempotency_key=task.task_id,
        heartbeat=lambda: heartbeats.append("renewed"),
    )
    assert checker.calls == 1
    assert heartbeats == ["renewed"]
    assert receipt.status is ProofRevalidationStatus.INCONCLUSIVE
    assert receipt.task_id == task.task_id
    assert receipt.proof_ref == proof.proof_ref
    assert receipt.new_scope_digest == plan.new_scope.scope_digest
    assert receipt.checker_version == "2.1.0"
    assert receipt.expires_at == (NOW + timedelta(seconds=120)).isoformat()


def test_checker_executor_rejects_wrong_idempotency_or_scope_binding():
    proof, plan, task = make_plan()
    executor, checker = make_executor(valid_decision())
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_INPUT_BINDING_INVALID"):
        executor.execute(
            plan, task, proof, idempotency_key="wrong-key", heartbeat=lambda: None,
        )
    assert checker.calls == 0


def test_checker_executor_rejects_unregistered_checker_identity():
    proof, plan, task = make_plan()
    executor, checker = make_executor(valid_decision(
        checker_ref="checker:attacker",
        status=ProofRevalidationStatus.INCONCLUSIVE, certificate_digest="",
    ))
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_UNTRUSTED_CHECKER_IDENTITY"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )
    assert checker.calls == 1


def test_checker_executor_rejects_noncanonical_or_incomplete_decision():
    proof, plan, task = make_plan()
    bad_refs = valid_decision(
        dependency_refs=("dep:z", "dep:a"),
        status=ProofRevalidationStatus.INCONCLUSIVE, certificate_digest="",
    )
    executor, _ = make_executor(bad_refs)
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_DECISION_INVALID"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )


def test_checker_executor_signer_must_preserve_exact_decision_binding():
    proof, plan, task = make_plan()

    class MutatingSigner:
        def sign(self, task, **kwargs):
            receipt = HMACProofRevalidationVerifier(KEY, "signer:proof-revalidation").sign(
                task, **kwargs,
            )
            return replace(receipt, evidence_refs=("evidence:forged",))

    checker = FakeChecker(valid_decision(
        status=ProofRevalidationStatus.INCONCLUSIVE, certificate_digest="",
    ))
    executor = ProofRevalidationCheckerExecutor(
        checker, MutatingSigner(),
        checker_ref="checker:isolated-service", checker_version="2.1.0",
        clock=lambda: NOW,
    )
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_SIGNED_RECEIPT_BINDING_INVALID"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )


def test_checker_executor_rejects_naive_clock():
    proof, plan, task = make_plan()
    checker = FakeChecker(valid_decision(
        status=ProofRevalidationStatus.INCONCLUSIVE, certificate_digest="",
    ))
    signer = HMACProofRevalidationVerifier(KEY, "signer:proof-revalidation")
    executor = ProofRevalidationCheckerExecutor(
        checker, signer,
        checker_ref="checker:isolated-service", checker_version="2.1.0",
        clock=lambda: datetime(2026, 12, 21, 12, 0),
    )
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_CLOCK_MUST_BE_AWARE"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )


def test_checker_executor_rejects_pass_without_evidence():
    proof, plan, task = make_plan()
    executor, _ = make_executor(valid_decision(evidence_refs=()))
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_DECISION_INVALID"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )


def test_checker_executor_loads_and_binds_content_addressed_certificate():
    proof, plan, _task = make_plan()
    output = {"structure_ref": "structure:proof-root", "truth": "entailed"}
    node = ProofCertificateNode(
        "proof-node:root", "rule:verified-derivation", "v1", (),
        tuple(sorted(proof.evidence_refs)), tuple(sorted(proof.assumption_refs)),
        output, digest(output), digest({"rule": "verified-derivation"}),
    )
    certificate = ProofCertificate(
        proof_ref=proof.proof_ref,
        scope_digest=proof.scope.scope_digest,
        root_node_ref=node.node_ref,
        nodes=(node,),
        evidence_refs=tuple(sorted(proof.evidence_refs)),
        assumption_refs=tuple(sorted(proof.assumption_refs)),
        created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_for_nodes((node,)),
        dependency_refs=tuple(sorted(proof.dependency_refs)),
    )
    proof = replace(proof, certificate_digest=certificate.certificate_digest)
    plan = build_proof_revalidation_plan(
        (proof,),
        ScopeExpansionDelta(
            plan.new_scope, revoked_evidence_refs=("evidence:checker:1",),
        ),
        now=NOW,
    )
    task = plan.tasks[0]
    store = InMemoryProofCertificateStore()
    store.put(certificate)

    class CertificateAwareChecker:
        def __init__(self):
            self.received = None
        def check(self, plan, task, proof, *, idempotency_key, heartbeat):
            raise AssertionError("certificate-aware path must be used")
        def check_with_certificate(
            self, plan, task, proof, certificate, *, idempotency_key, heartbeat,
        ):
            self.received = certificate
            assert certificate.certificate_digest == proof.certificate_digest
            return valid_decision(
                certificate_digest=certificate.certificate_digest,
                dependency_refs=certificate.dependency_refs,
                evidence_refs=certificate.evidence_refs,
                assumption_refs=certificate.assumption_refs,
            )

    checker = CertificateAwareChecker()
    signer = HMACProofRevalidationVerifier(KEY, "signer:proof-revalidation")
    executor = ProofRevalidationCheckerExecutor(
        checker, signer,
        checker_ref="checker:isolated-service", checker_version="2.1.0",
        clock=lambda: NOW, certificate_store=store,
        require_certificate_artifact=True,
    )
    receipt = executor.execute(
        plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert checker.received == certificate
    assert receipt.certificate_digest == certificate.certificate_digest


def test_checker_executor_fails_closed_when_certificate_artifact_is_missing():
    proof, plan, task = make_plan()

    class CertificateAwareChecker:
        def check(self, plan, task, proof, *, idempotency_key, heartbeat):
            raise AssertionError("legacy checker path must not run")
        def check_with_certificate(
            self, plan, task, proof, certificate, *, idempotency_key, heartbeat,
        ):
            raise AssertionError("missing certificate must fail before checker invocation")

    executor = ProofRevalidationCheckerExecutor(
        CertificateAwareChecker(),
        HMACProofRevalidationVerifier(KEY, "signer:proof-revalidation"),
        checker_ref="checker:isolated-service", checker_version="2.1.0",
        clock=lambda: NOW, certificate_store=InMemoryProofCertificateStore(),
        require_certificate_artifact=True,
    )
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_CERTIFICATE_BINDING_INVALID"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )



def test_checker_executor_never_attests_pass_without_content_addressed_certificate():
    proof, plan, task = make_plan()
    executor, checker = make_executor(valid_decision())
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_PASS_CERTIFICATE_REQUIRED"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )
    assert checker.calls == 1


def test_checker_executor_rejects_decision_that_omits_proof_dependencies_or_evidence():
    proof, plan, task = make_plan()
    decision = valid_decision(
        status=ProofRevalidationStatus.INCONCLUSIVE,
        certificate_digest="",
        dependency_refs=(),
    )
    executor, checker = make_executor(decision)
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_DECISION_PROOF_BINDING_MISMATCH"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )
    assert checker.calls == 1


def test_checker_executor_rejects_certificate_decision_digest_substitution():
    proof, plan, _task = make_plan()
    output = {"structure_ref": "structure:proof-root", "truth": "entailed"}
    node = ProofCertificateNode(
        "proof-node:root", "rule:verified-derivation", "v1", (),
        tuple(sorted(proof.evidence_refs)), tuple(sorted(proof.assumption_refs)),
        output, digest(output), digest({"rule": "verified-derivation"}),
    )
    certificate = ProofCertificate(
        proof_ref=proof.proof_ref,
        scope_digest=proof.scope.scope_digest,
        root_node_ref=node.node_ref,
        nodes=(node,),
        evidence_refs=tuple(sorted(proof.evidence_refs)),
        assumption_refs=tuple(sorted(proof.assumption_refs)),
        created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_for_nodes((node,)),
        dependency_refs=tuple(sorted(proof.dependency_refs)),
    )
    proof = replace(proof, certificate_digest=certificate.certificate_digest)
    plan = build_proof_revalidation_plan(
        (proof,),
        ScopeExpansionDelta(
            replace(proof.scope, evidence_snapshot_digest="evidence:checker:2"),
            revoked_evidence_refs=("evidence:checker:1",),
        ),
        now=NOW,
    )
    task = plan.tasks[0]
    store = InMemoryProofCertificateStore()
    store.put(certificate)

    class CertificateAwareChecker:
        def check(self, *args, **kwargs):
            raise AssertionError("certificate-aware path must be used")
        def check_with_certificate(
            self, plan, task, proof, certificate, *, idempotency_key, heartbeat,
        ):
            return valid_decision(
                certificate_digest="d" * 64,
                dependency_refs=certificate.dependency_refs,
                evidence_refs=certificate.evidence_refs,
                assumption_refs=certificate.assumption_refs,
            )

    executor = ProofRevalidationCheckerExecutor(
        CertificateAwareChecker(),
        HMACProofRevalidationVerifier(KEY, "signer:proof-revalidation"),
        checker_ref="checker:isolated-service", checker_version="2.1.0",
        clock=lambda: NOW, certificate_store=store,
        require_certificate_artifact=True,
    )
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_CERTIFICATE_DECISION_BINDING_MISMATCH"):
        executor.execute(
            plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
        )


def test_checker_executor_requires_exact_bundle_digest_from_independent_checker():
    proof, _old_plan, _old_task = make_plan()
    proof = replace(proof, dependency_refs=())
    output = {
        "structure_ref": "structure:checker-root",
        "assignment": {"value": 1},
        "effect": "ALLOW",
    }
    node = ProofCertificateNodeV2(
        "proof-node:checker-root", "rule:checker", "1.0.0", "d" * 64,
        (), (), "claim:checker", tuple(sorted(proof.evidence_refs)),
        tuple(sorted(proof.assumption_refs)), output, digest(output),
    )
    certificate = ProofCertificateV2(
        proof_ref=proof.proof_ref,
        scope_digest=proof.scope.scope_digest,
        root_node_ref=node.node_ref,
        nodes=(node,),
        evidence_refs=tuple(sorted(proof.evidence_refs)),
        assumption_refs=tuple(sorted(proof.assumption_refs)),
        created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_v2((node,)),
    )
    proof = replace(proof, certificate_digest=certificate.certificate_digest)
    plan = build_proof_revalidation_plan(
        (proof,),
        ScopeExpansionDelta(
            replace(proof.scope, evidence_snapshot_digest="evidence:checker:2"),
            revoked_evidence_refs=("evidence:checker:1",),
        ),
        now=NOW,
    )
    task = plan.tasks[0]
    certificate_store = InMemoryProofCertificateStore()
    certificate_store.put(certificate)

    class Bundle:
        def __init__(self):
            self.plan, self.task, self.proof, self.certificate = plan, task, proof, certificate
            self.bundle_digest = "e" * 64
        def validate(self):
            return ()
        def to_payload(self):
            return {"bundle_digest": self.bundle_digest}

    bundle = Bundle()

    class BundleProvider:
        def build(self, *args):
            return bundle

    class BundleChecker:
        def check(self, *args, **kwargs):
            raise AssertionError("bundle-aware checker path required")
        def check_with_certificate(self, *args, **kwargs):
            raise AssertionError("bundle-aware checker path required")
        def check_with_bundle(self, *args, **kwargs):
            return CheckerDecision(
                checker_ref="checker:isolated-service",
                checker_version="2.1.0",
                status=ProofRevalidationStatus.PASS,
                certificate_digest=certificate.certificate_digest,
                dependency_refs=tuple(sorted(proof.dependency_refs)),
                evidence_refs=tuple(sorted(proof.evidence_refs)),
                assumption_refs=tuple(sorted(proof.assumption_refs)),
                instance_ref=("structure:checker-root" if task.requires_instance_validation else ""),
                input_bundle_digest=bundle.bundle_digest,
            )

    executor = ProofRevalidationCheckerExecutor(
        BundleChecker(), HMACProofRevalidationVerifier(KEY, "signer:proof-revalidation"),
        checker_ref="checker:isolated-service", checker_version="2.1.0",
        clock=lambda: NOW, certificate_store=certificate_store,
        require_certificate_artifact=True, input_bundle_provider=BundleProvider(),
    )
    receipt = executor.execute(
        plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert receipt.status is ProofRevalidationStatus.PASS
    assert receipt.input_bundle_digest == bundle.bundle_digest


def test_checker_executor_rejects_checker_decision_for_different_bundle_digest():
    proof, _old_plan, _old_task = make_plan()
    proof = replace(proof, dependency_refs=())
    output = {
        "structure_ref": "structure:checker-root",
        "assignment": {"value": 1},
        "effect": "ALLOW",
    }
    node = ProofCertificateNodeV2(
        "proof-node:checker-root", "rule:checker", "1.0.0", "d" * 64,
        (), (), "claim:checker", tuple(sorted(proof.evidence_refs)),
        tuple(sorted(proof.assumption_refs)), output, digest(output),
    )
    certificate = ProofCertificateV2(
        proof_ref=proof.proof_ref, scope_digest=proof.scope.scope_digest,
        root_node_ref=node.node_ref, nodes=(node,),
        evidence_refs=tuple(sorted(proof.evidence_refs)),
        assumption_refs=tuple(sorted(proof.assumption_refs)),
        created_at=NOW.isoformat(), rule_protocol_digest=rule_protocol_digest_v2((node,)),
    )
    proof = replace(proof, certificate_digest=certificate.certificate_digest)
    plan = build_proof_revalidation_plan(
        (proof,), ScopeExpansionDelta(
            replace(proof.scope, evidence_snapshot_digest="evidence:checker:2"),
            revoked_evidence_refs=("evidence:checker:1",),
        ), now=NOW,
    )
    task = plan.tasks[0]
    store = InMemoryProofCertificateStore()
    store.put(certificate)

    class Bundle:
        def __init__(self):
            self.plan, self.task, self.proof, self.certificate = plan, task, proof, certificate
            self.bundle_digest = "f" * 64
        def validate(self): return ()
        def to_payload(self): return {"bundle_digest": self.bundle_digest}

    bundle = Bundle()
    class Provider:
        def build(self, *args): return bundle
    class Checker:
        def check(self, *args, **kwargs): raise AssertionError
        def check_with_certificate(self, *args, **kwargs): raise AssertionError
        def check_with_bundle(self, *args, **kwargs):
            return CheckerDecision(
                "checker:isolated-service", "2.1.0", ProofRevalidationStatus.PASS,
                certificate.certificate_digest, tuple(sorted(proof.dependency_refs)),
                tuple(sorted(proof.evidence_refs)), tuple(sorted(proof.assumption_refs)),
                ("structure:checker-root" if task.requires_instance_validation else ""),
                "0" * 64,
            )

    executor = ProofRevalidationCheckerExecutor(
        Checker(), HMACProofRevalidationVerifier(KEY, "signer:proof-revalidation"),
        checker_ref="checker:isolated-service", checker_version="2.1.0",
        clock=lambda: NOW, certificate_store=store,
        require_certificate_artifact=True, input_bundle_provider=Provider(),
    )
    with pytest.raises(ValueError, match="CHECKER_EXECUTOR_INPUT_BUNDLE_BINDING_MISMATCH"):
        executor.execute(plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None)
