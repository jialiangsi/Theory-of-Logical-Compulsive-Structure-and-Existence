from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceRecord, EvidenceVerification,
    EvidenceVerificationReceipt, HMACEvidenceVerifier,
)
from lcse_nextgen.evidence_store import EvidenceStoreSnapshot
from lcse_nextgen.finite_rule_certificate_checker import FiniteRuleCertificateChecker
from lcse_nextgen.checker_executor import ProofRevalidationCheckerExecutor
from lcse_nextgen.proof_certificate_store import InMemoryProofCertificateStore
from lcse_nextgen.finite_rule_logic import (
    FiniteDomainRuleLogicChecker, InMemoryRuleExpressionProvider,
    RuleExpressionDocument, rule_expression_digest,
)
from lcse_nextgen.locality import LocalProofRecord, LocalScope, ProofKind, ScopeExpansionDelta
from lcse_nextgen.model import CheckStatus
from lcse_nextgen.open_domain_scope import EvidenceDomainSnapshot
from lcse_nextgen.proof_certificate import (
    ProofCertificate, ProofCertificateNode, rule_protocol_digest_for_nodes,
)
from lcse_nextgen.proof_revalidation import (
    ProofRevalidationStatus, build_proof_revalidation_plan,
    HMACProofRevalidationVerifier,
)
from lcse_nextgen.rules import (
    RuleConflictPolicy, RuleLevel, RuleRecord, RuleStatus, rule_record_digest,
    rule_ref_for_record,
)
from lcse_nextgen.proof_target_contract import (
    HMACProofTargetContractAuthority, InMemoryProofTargetContractStore,
)



NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
TENANT = "tenant:finite-checker"
CLAIM = "claim:finite-checker"
SCOPE = "scope:finite-checker"
EVIDENCE = "evidence:finite-checker"
ASSUMPTION = "assumption:finite-checker"


class FakeEvidenceStore:
    def __init__(self, snapshot):
        self._snapshot = snapshot
    def verify_integrity(self):
        return True
    def snapshot(self):
        return self._snapshot


class FakeRuleStore:
    def __init__(self, rule):
        self.rule = rule
    def get_rule(self, rule_ref, rule_version, *, now):
        if rule_ref == rule_ref_for_record(self.rule) and rule_version == self.rule.version:
            return self.rule
        return None


def make_rule():
    document = RuleExpressionDocument(
        "finite-rule/1",
        (("amount", (0, 50, 100, 200)), ("region", ("EU", "US"))),
        {"op": "and", "args": [
            {"op": "gt", "field": "amount", "value": 100},
            {"op": "eq", "field": "region", "value": "EU"},
        ]},
        "ALLOW",
    )
    rule = RuleRecord(
        "finite-checker", RuleLevel.L3, "finite checker rule",
        {"tenant": TENANT}, "issuer:finite", "role:rules",
        "approval:finite", "source:finite", "a" * 64, "1.0.0",
        (NOW - timedelta(minutes=5)).isoformat(), "", RuleConflictPolicy.DENY,
        (), ("source-attestation",), RuleStatus.ACTIVE, "expr:finite-checker",
        rule_expression_digest(document), "finite-rule/1",
        (NOW - timedelta(minutes=6)).isoformat(),
    )
    return rule, document


def make_evidence_store(fact, *, polarity="SUPPORTS"):
    claim = ClaimRecord(
        CLAIM, "structure:finite-checker", "predicate:entails",
        "object:finite-checker", SCOPE, "finite-rule/1",
    )
    payload = {"lcse_fact": fact}
    record = EvidenceRecord(
        EVIDENCE, CLAIM, polarity, "source:finite-checker",
        "source-family:finite-checker", SCOPE,
        (NOW - timedelta(minutes=2)).isoformat(), payload, digest(payload),
        EvidenceVerification.VERIFIED, (NOW + timedelta(hours=1)).isoformat(),
        ("provenance:finite-checker",),
    )
    verifier = HMACEvidenceVerifier(
        b"finite-certificate-evidence-key-at-least-32-bytes",
        "verifier:finite-checker",
    )
    receipt = verifier.sign(
        record,
        verified_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    body = {
        "claims": [asdict(claim)],
        "records": [asdict(record)],
        "verification_receipts": [asdict(receipt)],
    }
    snapshot = EvidenceStoreSnapshot(
        (claim,), (record,), (receipt,), digest(body), NOW.isoformat(),
    )
    return FakeEvidenceStore(snapshot), verifier


def make_case(*, fact_override=None, assignment=None, evidence_polarity="SUPPORTS",
              target_structure_ref="structure:finite-checker", target_effect="ALLOW"):
    rule, document = make_rule()
    assignment = assignment or {"amount": 200, "region": "EU"}
    fact = {
        "structure_ref": "structure:finite-checker",
        "assignment": assignment,
        "effect": "ALLOW",
    }
    evidence_fact = fact_override if fact_override is not None else fact
    evidence_store, evidence_verifier = make_evidence_store(evidence_fact, polarity=evidence_polarity)
    evidence_snapshot = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        evidence_store.snapshot(), claim_id=CLAIM, scope_id=SCOPE,
    )
    target_authority = HMACProofTargetContractAuthority(
        b"finite-proof-target-contract-key-at-least-32-bytes",
        "issuer:finite-target-contract",
    )
    target_contract = target_authority.sign(
        tenant_ref=TENANT, scope_id=SCOPE, target_ref="target:finite",
        semantic_version="finite-rule/1",
        expected_structure_ref=target_structure_ref, expected_effect=target_effect,
        expected_assignment_digest=digest(assignment),
        required_assumption_refs=(ASSUMPTION,),
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    target_store = InMemoryProofTargetContractStore()
    target_store.put(target_contract)
    old_scope = LocalScope(
        SCOPE, "target:finite", "anchor:finite", "universe:finite",
        target_contract.contract_ref, "finite-rule/1", "rules:1", "b" * 64, "precision:finite",
        assumptions=(ASSUMPTION,), tenant_ref=TENANT, claim_ref=CLAIM,
        rule_snapshot_ref="rule-snapshot:finite",
    )
    new_scope = LocalScope(
        SCOPE, "target:finite", "anchor:finite", "universe:finite",
        target_contract.contract_ref, "finite-rule/1", "rules:1", evidence_snapshot.snapshot_digest,
        "precision:finite", assumptions=(ASSUMPTION,),
        evidence_domain_digest=evidence_snapshot.snapshot_digest,
        tenant_ref=TENANT, claim_ref=CLAIM,
        rule_snapshot_ref="rule-snapshot:finite",
    )
    node = ProofCertificateNode(
        "proof-node:finite", rule_ref_for_record(rule), rule.version, (),
        (EVIDENCE,), (ASSUMPTION,), fact, digest(fact),
        rule_record_digest(rule),
    )
    certificate = ProofCertificate(
        proof_ref="proof:finite-checker",
        scope_digest=old_scope.scope_digest,
        root_node_ref=node.node_ref,
        nodes=(node,),
        evidence_refs=(EVIDENCE,),
        assumption_refs=(ASSUMPTION,),
        created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_for_nodes((node,)),
    )
    proof = LocalProofRecord(
        "proof:finite-checker", old_scope, ProofKind.INSTANCE, (),
        (EVIDENCE,), (ASSUMPTION,), certificate.certificate_digest,
        "1.0.0",
    )
    task = SimpleNamespace(
        task_id="proof-revalidation-task:finite-checker",
        proof_ref=proof.proof_ref,
        old_scope_digest=old_scope.scope_digest,
        new_scope_digest=new_scope.scope_digest,
        requires_instance_validation=True,
    )
    plan = SimpleNamespace(new_scope=new_scope, created_at=NOW.isoformat())
    provider = InMemoryRuleExpressionProvider({"expr:finite-checker": document})
    logic = FiniteDomainRuleLogicChecker(provider)
    checker = FiniteRuleCertificateChecker(
        FakeRuleStore(rule), evidence_store, logic,
        evidence_verifier=evidence_verifier,
        target_contract_store=target_store,
        target_contract_verifier=target_authority,
        checker_ref="checker:finite-rule-instance", checker_version="1.0",
        clock=lambda: NOW,
    )
    return checker, plan, task, proof, certificate, target_store, target_authority


def test_finite_rule_certificate_checker_passes_only_evidence_bound_in_domain_instance():
    checker, plan, task, proof, certificate, _target_store, _target_authority = make_case()
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.PASS
    assert decision.instance_ref == "structure:finite-checker"
    assert decision.evidence_refs == (EVIDENCE,)


def test_finite_rule_certificate_checker_rejects_evidence_that_does_not_attest_fact():
    other_fact = {
        "structure_ref": "structure:finite-checker",
        "assignment": {"amount": 50, "region": "EU"},
        "effect": "ALLOW",
    }
    checker, plan, task, proof, certificate, _target_store, _target_authority = make_case(fact_override=other_fact)
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.FAIL


def test_finite_rule_certificate_checker_returns_inconclusive_outside_finite_domain():
    checker, plan, task, proof, certificate, _target_store, _target_authority = make_case(
        assignment={"amount": 201, "region": "EU"},
    )
    # The certificate's output is still validly content-addressed, but the rule
    # checker cannot extrapolate beyond the declared finite domain.
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE


def test_finite_rule_certificate_checker_returns_inconclusive_for_multi_node_proofs():
    checker, plan, task, proof, certificate, _target_store, _target_authority = make_case()
    node = certificate.nodes[0]
    second = ProofCertificateNode(
        "proof-node:extra", node.rule_ref, node.rule_version, (), node.evidence_refs,
        node.assumption_refs, node.output_structure, node.output_digest, node.rule_digest,
    )
    # A valid two-node certificate is outside this checker's intentionally
    # bounded single-rule instance subset.
    second_root = ProofCertificateNode(
        "proof-node:root", node.rule_ref, node.rule_version,
        ("proof-node:extra",), node.evidence_refs, node.assumption_refs,
        node.output_structure, node.output_digest, node.rule_digest,
    )
    multi = ProofCertificate(
        proof_ref=certificate.proof_ref,
        scope_digest=certificate.scope_digest,
        root_node_ref=second_root.node_ref,
        nodes=(second, second_root),
        evidence_refs=certificate.evidence_refs,
        assumption_refs=certificate.assumption_refs,
        created_at=certificate.created_at,
        rule_protocol_digest=rule_protocol_digest_for_nodes((second, second_root)),
    )
    proof = LocalProofRecord(
        proof.proof_ref, proof.scope, proof.proof_kind, proof.dependency_refs,
        proof.evidence_refs, proof.assumption_refs, multi.certificate_digest,
        proof.checker_version, proof.parameter_domain_ref,
    )
    decision = checker.check_with_certificate(
        plan, task, proof, multi,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE



def test_finite_rule_certificate_checker_integrates_with_signed_receipt_executor():
    checker, simple_plan, _simple_task, proof, certificate, _target_store, _target_authority = make_case()
    plan = build_proof_revalidation_plan(
        (proof,), ScopeExpansionDelta(simple_plan.new_scope, rules_changed=True),
        now=NOW,
    )
    task = plan.tasks[0]
    store = InMemoryProofCertificateStore()
    store.put(certificate)
    executor = ProofRevalidationCheckerExecutor(
        checker,
        HMACProofRevalidationVerifier(
            b"finite-rule-certificate-receipt-key-at-least-32",
            "signer:finite-rule-certificate",
        ),
        checker_ref=checker.checker_ref,
        checker_version=checker.checker_version,
        clock=lambda: NOW,
        certificate_store=store,
        require_certificate_artifact=True,
    )
    receipt = executor.execute(
        plan, task, proof, idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert receipt.status is ProofRevalidationStatus.PASS
    assert receipt.certificate_digest == certificate.certificate_digest
    assert receipt.checker_ref == checker.checker_ref



def test_finite_rule_certificate_checker_reverifies_evidence_signature_independently():
    checker, plan, task, proof, certificate, _target_store, _target_authority = make_case()
    snapshot = checker.evidence_store._snapshot
    forged_receipt = replace(snapshot.verification_receipts[0], signature="0" * 64)
    body = {
        "claims": [asdict(item) for item in snapshot.claims],
        "records": [asdict(item) for item in snapshot.records],
        "verification_receipts": [asdict(forged_receipt)],
    }
    checker.evidence_store._snapshot = replace(
        snapshot,
        verification_receipts=(forged_receipt,),
        snapshot_digest=digest(body),
    )
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE



def test_finite_rule_certificate_checker_rejects_refuting_evidence_as_proof_support():
    checker, plan, task, proof, certificate, _target_store, _target_authority = make_case(evidence_polarity="REFUTES")
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.FAIL


def test_finite_rule_certificate_checker_requires_trusted_target_contract():
    checker, plan, task, proof, certificate, target_store, _authority = make_case()
    target_store._contracts.clear()
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE


def test_finite_rule_certificate_checker_rejects_signed_target_contract_mismatch():
    checker, plan, task, proof, certificate, _target_store, _authority = make_case(
        target_structure_ref="structure:other-target",
    )
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.FAIL


def test_finite_rule_certificate_checker_rejects_forged_target_contract_signature():
    checker, plan, task, proof, certificate, target_store, _authority = make_case()
    contract = target_store.get(plan.new_scope.target_contract_ref)
    target_store._contracts[contract.contract_ref] = replace(contract, signature="0" * 64)
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE
