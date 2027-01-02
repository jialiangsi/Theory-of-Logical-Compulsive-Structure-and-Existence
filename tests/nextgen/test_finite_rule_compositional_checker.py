from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceRecord, EvidenceVerification,
    EvidenceVerificationReceipt, HMACEvidenceVerifier,
    HMACEvidenceRevocationVerifier,
)
from lcse_nextgen.evidence_store import EvidenceStoreSnapshot
from lcse_nextgen.finite_rule_compositional_checker import (
    FiniteRuleCompositionalCertificateChecker,
)
from lcse_nextgen.finite_rule_v2 import (
    FiniteRuleExpressionV2, FiniteRuleInputSlotV2,
    FiniteRuleOutputBindingV2, finite_rule_v2_digest,
    FiniteRuleExpressionV3, FiniteRuleInputSlotV3,
    FiniteRuleOutputBindingV3, finite_rule_v3_digest, evaluate_finite_rule_v3,
)
from lcse_nextgen.locality import LocalProofRecord, LocalScope, ProofImpactKind, ProofKind
from lcse_nextgen.model import CheckStatus
from lcse_nextgen.proof_certificate_v2 import (
    ProofCertificateNodeV2, ProofCertificateV2,
    build_p_id_identity_certificate_v2,
    build_p_id_counterfactual_denial_certificate_v2, rule_protocol_digest_v2,
)
from lcse_nextgen.proof_replay_bundle import EcologicalCounterfactualFrameV1
from lcse_nextgen.proof_revalidation import (
    ProofRevalidationAction, ProofRevalidationPlan, ProofRevalidationStatus,
    ProofRevalidationTask,
)
from lcse_nextgen.proof_target_contract import (
    HMACProofTargetContractAuthority, InMemoryProofTargetContractStore,
)
from lcse_nextgen.rules import (
    HMACRuleAuthorityVerifier, RuleConflictPolicy, RuleLevel, RuleRecord, RuleStatus,
    rule_record_digest, rule_ref_for_record, _rule_body,
)
from lcse_nextgen.rule_store import RuleStoreSnapshot


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
TENANT = "tenant:compositional"
SCOPE = "scope:compositional"
TARGET = "target:compositional"
ANCHOR = "anchor:compositional"
SEMANTICS = "finite-rule/2"
LEAF_CLAIM = "claim:compositional-leaf"
ROOT_CLAIM = "claim:compositional-root"
LEAF_EVIDENCE = "evidence:compositional-leaf"
ROOT_EVIDENCE = "evidence:compositional-root"
STRUCTURE = "structure:compositional"


class FakeEvidenceStore:
    def __init__(self, snapshot):
        self._snapshot = snapshot
    def verify_integrity(self):
        return True
    def snapshot(self):
        return self._snapshot
    def snapshot_for_claims(self, claim_ids, scope_id, *, now=None):
        assert scope_id == SCOPE
        assert tuple(claim_ids) == tuple(sorted((LEAF_CLAIM, ROOT_CLAIM)))
        return self._snapshot


class FakeRuleStore:
    def __init__(self, rules):
        self.rules = {rule_ref_for_record(item): item for item in rules}
        self.authority = HMACRuleAuthorityVerifier(
            b"compositional-rule-key-at-least-32-bytes", "authority:compositional",
        )
        self.receipts = {
            ref: self.authority.sign(
                item, action="PUBLISH",
                issued_at=(NOW - timedelta(hours=2)).isoformat(),
                expires_at=(NOW + timedelta(hours=2)).isoformat(),
            )
            for ref, item in self.rules.items()
        }
    def get_rule(self, rule_ref, rule_version, *, now):
        item = self.rules.get(rule_ref)
        return item if item is not None and item.version == rule_version else None
    def get_rule_with_receipt(self, rule_ref, rule_version, *, now):
        item = self.get_rule(rule_ref, rule_version, now=now)
        return (item, self.receipts[rule_ref]) if item is not None else None
    def snapshot(self):
        pairs = tuple(sorted(
            self.rules.items(), key=lambda item: (item[1].rule_id, item[1].version),
        ))
        rules = tuple(item[1] for item in pairs)
        receipts = tuple(self.receipts[item[0]] for item in pairs)
        body = {
            "rules": [_rule_body(item) for item in rules],
            "publication_receipts": [asdict(item) for item in receipts],
            "tenant_ref": TENANT,
        }
        return RuleStoreSnapshot(
            rules, digest(body), NOW.isoformat(), receipts, TENANT,
        )


class FakeExpressionProvider:
    def __init__(self, documents):
        self.documents = dict(documents)
    def resolve(self, ref):
        return self.documents.get(ref)


def make_rule(rule_id, expression_ref, expression):
    expression_hash = (
        finite_rule_v3_digest(expression)
        if isinstance(expression, FiniteRuleExpressionV3)
        else finite_rule_v2_digest(expression)
    )
    return RuleRecord(
        rule_id=rule_id,
        rule_level=RuleLevel.L3,
        name="compositional rule",
        scope={
            "tenant": TENANT, "scope": SCOPE, "target": TARGET,
            "anchor": ANCHOR, "semantic_version": SEMANTICS,
        },
        issuer="issuer:compositional",
        role="role:rules",
        approval_ref="approval:compositional",
        source_ref="source:compositional",
        source_content_hash="a" * 64,
        version="1.0.0",
        effective_at=(NOW - timedelta(hours=2)).isoformat(),
        expires_at="",
        conflict_policy=RuleConflictPolicy.DENY,
        modification_permissions=(),
        evidence_requirements=("source-attestation",),
        status=RuleStatus.ACTIVE,
        formal_expression_ref=expression_ref,
        formal_expression_hash=expression_hash,
        semantic_version=SEMANTICS,
        created_at=(NOW - timedelta(hours=3)).isoformat(),
    )


def make_case(
    *, tenant_ref=TENANT, forged_evidence=False, wrong_root_target=False,
    contradiction=None, relation_constraints_digest="", old_relation_constraints_digest="",
    bind_relation_constraints=True, object_domain_change=False,
    open_domain_snapshot_ref="", committed_scope_matches=False,
    revoked_evidence=False, provide_revocation_verifier=True,
    finite_rule_v3_root=False,
):
    leaf_expression = FiniteRuleExpressionV2(
        "finite-rule/2",
        (),
        (("amount", (0, 100)),),
        {"op": "const", "value": STRUCTURE},
        (FiniteRuleOutputBindingV2("amount", {"op": "const", "value": 100}),),
        {"op": "gt", "field": "amount", "value": 0},
        "ALLOW",
    )
    if finite_rule_v3_root:
        root_expression = FiniteRuleExpressionV3(
            "finite-rule/3",
            (FiniteRuleInputSlotV3(
                "slot:leaf", required_effects=("ALLOW",),
                required_structure_refs=(STRUCTURE,),
            ),),
            (("condition_gate", (True,)),),
            {"op": "input", "slot_ref": "slot:leaf", "path": "structure_ref"},
            (
                FiniteRuleOutputBindingV3(
                    "amount", "integer",
                    {"op": "input", "slot_ref": "slot:leaf", "path": "assignment.amount"},
                ),
                FiniteRuleOutputBindingV3(
                    "condition_gate", "boolean", {"op": "const", "value": True},
                ),
                FiniteRuleOutputBindingV3(
                    "source_structure_ref", "string",
                    {"op": "input", "slot_ref": "slot:leaf", "path": "structure_ref"},
                ),
            ),
            {"op": "eq", "field": "condition_gate", "value": True},
            "ALLOW",
        )
    else:
        root_expression = FiniteRuleExpressionV2(
            "finite-rule/2",
            (FiniteRuleInputSlotV2("slot:leaf", "ALLOW", STRUCTURE),),
            (("amount", (0, 100)),),
            {"op": "input", "slot_ref": "slot:leaf", "path": "structure_ref"},
            (FiniteRuleOutputBindingV2(
                "amount", {"op": "input", "slot_ref": "slot:leaf", "path": "assignment.amount"},
            ),),
            {"op": "gt", "field": "amount", "value": 0},
            "ALLOW",
        )
    leaf_rule = make_rule("rule:leaf", "expr:leaf", leaf_expression)
    root_rule = make_rule("rule:root", "expr:root", root_expression)

    leaf_output = {
        "structure_ref": STRUCTURE, "assignment": {"amount": 100}, "effect": "ALLOW",
    }
    root_output = (
        evaluate_finite_rule_v3(root_expression, {"slot:leaf": leaf_output}).output
        if finite_rule_v3_root else dict(leaf_output)
    )
    claims = (
        ClaimRecord(
            LEAF_CLAIM, STRUCTURE, "predicate:verified", "object:leaf",
            SCOPE, SEMANTICS,
        ),
        ClaimRecord(
            ROOT_CLAIM, STRUCTURE, "predicate:verified", "object:root",
            SCOPE, SEMANTICS,
        ),
    )
    evidence_verifier = HMACEvidenceVerifier(
        b"compositional-evidence-key-at-least-32-bytes",
        "verifier:compositional",
    )
    records = []
    receipts = []
    for claim, evidence_id, output in (
        (claims[0], LEAF_EVIDENCE, leaf_output),
        (claims[1], ROOT_EVIDENCE, root_output),
    ):
        payload = {"lcse_fact": output}
        record = EvidenceRecord(
            evidence_id, claim.claim_id, "SUPPORTS", "source:compositional",
            "source-family:compositional", SCOPE,
            (NOW - timedelta(minutes=2)).isoformat(), payload, digest(payload),
            EvidenceVerification.VERIFIED, (NOW + timedelta(hours=1)).isoformat(),
            ("provenance:compositional",),
        )
        receipt = evidence_verifier.sign(
            record,
            verified_at=(NOW - timedelta(minutes=1)).isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
        )
        records.append(record)
        receipts.append(receipt)
    if forged_evidence:
        receipts[1] = replace(receipts[1], signature="0" * len(receipts[1].signature))
    if contradiction in {"verified", "unverified"}:
        contradiction_payload = {"lcse_fact": root_output}
        contradiction_record = EvidenceRecord(
            "evidence:compositional-contradiction", ROOT_CLAIM, "REFUTES",
            "source:compositional-contradiction",
            "source-family:compositional-contradiction", SCOPE,
            (NOW - timedelta(minutes=2)).isoformat(),
            contradiction_payload, digest(contradiction_payload),
            (
                EvidenceVerification.VERIFIED
                if contradiction == "verified" else EvidenceVerification.UNVERIFIED
            ),
            (NOW + timedelta(hours=1)).isoformat(),
            ("provenance:compositional-contradiction",),
        )
        records.append(contradiction_record)
        if contradiction == "verified":
            receipts.append(evidence_verifier.sign(
                contradiction_record,
                verified_at=(NOW - timedelta(minutes=1)).isoformat(),
                expires_at=(NOW + timedelta(hours=1)).isoformat(),
            ))
    revocation_verifier = HMACEvidenceRevocationVerifier(
        b"compositional-revocation-key-at-least-32-bytes",
        "revoker:compositional",
    )
    revocation_receipts = ()
    if revoked_evidence:
        revoked_id = LEAF_EVIDENCE
        revocation_receipts = (revocation_verifier.sign(
            revoked_id, "SOURCE_WITHDRAWN", "revoker:compositional",
            (NOW - timedelta(seconds=30)).isoformat(),
        ),)
        records[0] = replace(records[0], verification=EvidenceVerification.REVOKED)
    body = {
        "claims": [asdict(item) for item in claims],
        "records": [asdict(item) for item in records],
        "verification_receipts": [asdict(item) for item in receipts],
        "tenant_ref": tenant_ref,
    }
    if revocation_receipts:
        body["revocation_receipts"] = [asdict(item) for item in revocation_receipts]
    snapshot = EvidenceStoreSnapshot(
        claims, tuple(records), tuple(receipts), digest(body), NOW.isoformat(), tenant_ref,
        revocation_receipts,
    )
    from lcse_nextgen.open_domain_scope import EvidenceDomainSnapshot
    projection = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        snapshot, claim_ids=tuple(sorted((LEAF_CLAIM, ROOT_CLAIM))), scope_id=SCOPE,
    )
    target_authority = HMACProofTargetContractAuthority(
        b"compositional-target-key-at-least-32-bytes",
        "issuer:compositional-target",
    )
    target_contract = target_authority.sign(
        tenant_ref=TENANT,
        scope_id=SCOPE,
        target_ref=TARGET,
        semantic_version=SEMANTICS,
        expected_structure_ref=("structure:wrong" if wrong_root_target else STRUCTURE),
        expected_effect="ALLOW",
        expected_assignment_digest=digest(root_output["assignment"]),
        relation_constraint_assignment_digest=(
            relation_constraints_digest if bind_relation_constraints else ""
        ),
        required_assumption_refs=(),
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    target_store = InMemoryProofTargetContractStore()
    target_store.put(target_contract)
    old_scope = LocalScope(
        SCOPE, TARGET, ANCHOR, "universe:compositional", target_contract.contract_ref,
        SEMANTICS, "rules:v1", "b" * 64, "precision:exact",
        object_domain_digest=("d" * 64 if object_domain_change else ""),
        tenant_ref=TENANT, claim_ref=ROOT_CLAIM,
        related_claim_refs=(LEAF_CLAIM,),
        relation_constraints_digest=old_relation_constraints_digest,
    )
    new_scope = LocalScope(
        SCOPE, TARGET, ANCHOR, "universe:compositional", target_contract.contract_ref,
        SEMANTICS, "rules:v2", projection.snapshot_digest, "precision:exact",
        object_domain_digest=("e" * 64 if object_domain_change else ""),
        evidence_domain_digest=projection.snapshot_digest,
        tenant_ref=TENANT, claim_ref=ROOT_CLAIM,
        related_claim_refs=(LEAF_CLAIM,),
        relation_constraints_digest=relation_constraints_digest,
        open_domain_scope_snapshot_ref=open_domain_snapshot_ref,
    )
    leaf = ProofCertificateNodeV2(
        "proof-node:leaf", rule_ref_for_record(leaf_rule), leaf_rule.version,
        rule_record_digest(leaf_rule), (), (), LEAF_CLAIM, (LEAF_EVIDENCE,), (),
        leaf_output, digest(leaf_output),
    )
    root = ProofCertificateNodeV2(
        "proof-node:root", rule_ref_for_record(root_rule), root_rule.version,
        rule_record_digest(root_rule), (leaf.node_ref,), ("slot:leaf",),
        ROOT_CLAIM, (ROOT_EVIDENCE,), (), root_output, digest(root_output),
    )
    nodes = (leaf, root)
    certificate = ProofCertificateV2(
        proof_ref="proof:compositional",
        scope_digest=old_scope.scope_digest,
        root_node_ref=root.node_ref,
        nodes=nodes,
        evidence_refs=(LEAF_EVIDENCE, ROOT_EVIDENCE),
        assumption_refs=(),
        created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )
    proof = LocalProofRecord(
        "proof:compositional", old_scope, ProofKind.INSTANCE, (),
        certificate.evidence_refs, (), certificate.certificate_digest, "1.0.0",
    )
    task = SimpleNamespace(
        task_id="proof-revalidation-task:compositional",
        proof_ref=proof.proof_ref,
        old_scope_digest=old_scope.scope_digest,
        new_scope_digest=new_scope.scope_digest,
        requires_instance_validation=True,
    )
    plan = SimpleNamespace(new_scope=new_scope)
    checker = FiniteRuleCompositionalCertificateChecker(
        FakeRuleStore((leaf_rule, root_rule)),
        FakeExpressionProvider({"expr:leaf": leaf_expression, "expr:root": root_expression}),
        FakeEvidenceStore(snapshot),
        evidence_verifier=evidence_verifier,
        revocation_verifier=(revocation_verifier if provide_revocation_verifier else None),
        target_contract_store=target_store,
        target_contract_verifier=target_authority,
        checker_ref="checker:compositional",
        checker_version="2.0",
        clock=lambda: NOW,
        scope_snapshot_provider=(
            SimpleNamespace(
                get_scope_snapshot_by_ref=lambda ref: (
                    SimpleNamespace(
                        validate=lambda: (),
                        to_local_scope=lambda: new_scope,
                    ) if ref == open_domain_snapshot_ref else None
                ),
            ) if committed_scope_matches else None
        ),
    )
    return checker, plan, task, proof, certificate


def test_compositional_checker_replays_a_two_node_typed_derivation():
    checker, plan, task, proof, certificate = make_case()
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.PASS
    assert decision.instance_ref == STRUCTURE
    assert decision.evidence_refs == (LEAF_EVIDENCE, ROOT_EVIDENCE)


def test_compositional_checker_rejects_forged_per_node_evidence():
    checker, plan, task, proof, certificate = make_case(forged_evidence=True)
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE


def test_compositional_checker_requires_the_independent_root_target_contract():
    checker, plan, task, proof, certificate = make_case(wrong_root_target=True)
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.FAIL


def test_compositional_checker_rejects_cross_tenant_evidence_snapshot():
    checker, plan, task, proof, certificate = make_case(tenant_ref="tenant:other")
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE


def test_compositional_checker_does_not_accept_unsupported_rule_schema_or_missing_parent():
    checker, plan, task, proof, certificate = make_case()
    root = certificate.nodes[-1]
    broken = replace(root, input_node_refs=("proof-node:missing",))
    nodes = (certificate.nodes[0], broken)
    malformed = replace(certificate, nodes=nodes)
    with pytest.raises(ValueError, match="PROOF_BINDING_INVALID"):
        checker.check_with_certificate(
            plan, task, proof, malformed,
            idempotency_key=task.task_id, heartbeat=lambda: None,
        )


def test_compositional_checker_rejects_verified_active_contradictory_evidence():
    checker, plan, task, proof, certificate = make_case(contradiction="verified")
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.FAIL


def test_compositional_checker_keeps_unverified_contradiction_inconclusive():
    checker, plan, task, proof, certificate = make_case(contradiction="unverified")
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE


def test_compositional_checker_rejects_unbound_relation_constraint_scope_digest():
    checker, plan, task, proof, certificate = make_case(
        relation_constraints_digest="c" * 64,
        bind_relation_constraints=False,
    )
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.FAIL


def test_compositional_checker_replays_relation_scope_when_target_contract_binds_assignment():
    assignment_digest = digest({"amount": 100})
    checker, plan, task, proof, certificate = make_case(
        relation_constraints_digest=assignment_digest,
        old_relation_constraints_digest="",
    )
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.PASS


def test_compositional_checker_is_inconclusive_when_object_domain_changes():
    checker, plan, task, proof, certificate = make_case(object_domain_change=True)
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE


def test_compositional_checker_requires_committed_open_domain_scope_snapshot():
    snapshot_ref = "open-domain-scope-sha256:" + "a" * 64
    checker, plan, task, proof, certificate = make_case(
        open_domain_snapshot_ref=snapshot_ref,
    )
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE

    checker, plan, task, proof, certificate = make_case(
        open_domain_snapshot_ref=snapshot_ref,
        committed_scope_matches=True,
    )
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.PASS


def test_compositional_checker_rejects_mismatched_committed_open_domain_scope_snapshot():
    snapshot_ref = "open-domain-scope-sha256:" + "b" * 64
    checker, plan, task, proof, certificate = make_case(
        open_domain_snapshot_ref=snapshot_ref,
        committed_scope_matches=True,
    )
    wrong_scope = replace(plan.new_scope, universe_ref="universe:forged")
    plan = SimpleNamespace(new_scope=wrong_scope)
    task = SimpleNamespace(
        **{**vars(task), "new_scope_digest": wrong_scope.scope_digest}
    )
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE


def test_compositional_checker_requires_and_verifies_signed_evidence_revocations():
    checker, plan, task, proof, certificate = make_case(
        revoked_evidence=True, provide_revocation_verifier=False,
    )
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE

    checker, plan, task, proof, certificate = make_case(revoked_evidence=True)
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.FAIL


def _make_typed_revalidation_plan(new_scope, proof):
    provisional = ProofRevalidationTask(
        task_id="",
        proof_ref=proof.proof_ref,
        old_scope_digest=proof.scope.scope_digest,
        new_scope_digest=new_scope.scope_digest,
        impact=ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE,
        action=ProofRevalidationAction.REVALIDATE,
        invalidation_reasons=("SCOPE_EXPANSION",),
        requires_instance_validation=False,
    )
    provisional_plan = ProofRevalidationPlan(
        plan_id="",
        new_scope=new_scope,
        tasks=(provisional,),
        retained_old_scope_proof_refs=(),
        created_at=NOW.isoformat(),
    )
    plan_id = "proof-revalidation-plan:" + provisional_plan.plan_digest
    task_id = "proof-revalidation-task:" + digest({
        "plan_id": plan_id, "task_body": provisional.body(),
    })
    task = replace(provisional, task_id=task_id)
    return ProofRevalidationPlan(
        plan_id=plan_id,
        new_scope=new_scope,
        tasks=(task,),
        retained_old_scope_proof_refs=(),
        created_at=NOW.isoformat(),
    ), task


def test_proof_replay_input_bundle_freezes_all_rule_evidence_and_target_inputs():
    from lcse_nextgen.proof_replay_bundle import ProofReplayInputBundleBuilder

    checker, loose_plan, _loose_task, proof, certificate = make_case()
    plan, task = _make_typed_revalidation_plan(loose_plan.new_scope, proof)
    builder = ProofReplayInputBundleBuilder(
        evidence_store=checker.evidence_store,
        rule_store=checker.rule_store,
        rule_expression_provider=checker.rule_expression_provider,
        target_contract_store=checker.target_contract_store,
        scope_snapshot_provider=None,
        trust_profile_ref="checker-trust-profile:test-v1",
        clock=lambda: NOW,
        require_committed_scope_snapshots=False,
    )
    bundle = builder.build(plan, task, proof, certificate)
    assert bundle.validate() == ()
    assert bundle.bundle_digest == digest(bundle.body())
    assert len(bundle.rule_artifacts) == 2
    assert bundle.rule_snapshot.validate() == ()
    assert len(bundle.rule_snapshot.publication_receipts) == 2
    assert bundle.evidence_snapshot.tenant_ref == TENANT
    assert bundle.target_contract.contract_ref == plan.new_scope.target_contract_ref
    assert bundle.to_payload()["bundle_digest"] == bundle.bundle_digest
    from lcse_nextgen.proof_replay_bundle import ProofReplayInputBundle
    decoded = ProofReplayInputBundle.from_payload(bundle.to_payload())
    assert decoded == bundle


def test_proof_replay_bundle_binds_relation_constraint_digest_to_signed_target():
    from lcse_nextgen.proof_replay_bundle import ProofReplayInputBundleBuilder

    assignment_digest = digest({"amount": 100})
    checker, loose_plan, _loose_task, proof, certificate = make_case(
        relation_constraints_digest=assignment_digest,
        old_relation_constraints_digest="",
    )
    plan, task = _make_typed_revalidation_plan(loose_plan.new_scope, proof)
    builder = ProofReplayInputBundleBuilder(
        evidence_store=checker.evidence_store,
        rule_store=checker.rule_store,
        rule_expression_provider=checker.rule_expression_provider,
        target_contract_store=checker.target_contract_store,
        scope_snapshot_provider=None,
        trust_profile_ref="checker-trust-profile:relation-v1",
        clock=lambda: NOW,
        require_committed_scope_snapshots=False,
    )
    bundle = builder.build(plan, task, proof, certificate)
    assert bundle.validate() == ()
    tampered_scope = replace(plan.new_scope, relation_constraints_digest="f"*64)
    tampered_plan = replace(plan, new_scope=tampered_scope)
    tampered_bundle = replace(bundle, plan=tampered_plan)
    assert "PROOF_REPLAY_BUNDLE_RELATION_CONSTRAINT_TARGET_BINDING_MISMATCH" in tampered_bundle.validate()


def test_proof_replay_input_bundle_rejects_digest_tampering_and_missing_rule_artifacts():
    from lcse_nextgen.proof_replay_bundle import ProofReplayInputBundleBuilder

    checker, loose_plan, _loose_task, proof, certificate = make_case()
    plan, task = _make_typed_revalidation_plan(loose_plan.new_scope, proof)
    builder = ProofReplayInputBundleBuilder(
        evidence_store=checker.evidence_store,
        rule_store=checker.rule_store,
        rule_expression_provider=checker.rule_expression_provider,
        target_contract_store=checker.target_contract_store,
        scope_snapshot_provider=None,
        trust_profile_ref="checker-trust-profile:test-v1",
        clock=lambda: NOW,
        require_committed_scope_snapshots=False,
    )
    bundle = builder.build(plan, task, proof, certificate)
    assert "PROOF_REPLAY_BUNDLE_DIGEST_MISMATCH" in replace(
        bundle, bundle_digest="0" * 64,
    ).validate()
    assert "PROOF_REPLAY_BUNDLE_RULE_SET_MISMATCH" in replace(
        bundle, rule_artifacts=bundle.rule_artifacts[:1],
    ).validate()


def test_process_isolated_reference_worker_replays_canonical_bundle_end_to_end():
    import base64
    import json
    import os
    import sys
    import tempfile
    from pathlib import Path
    from lcse_nextgen.proof_replay_bundle import ProofReplayInputBundleBuilder
    from lcse_nextgen.subprocess_proof_checker import SubprocessIndependentProofChecker

    checker, loose_plan, _loose_task, proof, certificate = make_case()
    plan, task = _make_typed_revalidation_plan(loose_plan.new_scope, proof)
    trust_ref = "checker-trust-profile:worker-test-v1"
    builder = ProofReplayInputBundleBuilder(
        evidence_store=checker.evidence_store,
        rule_store=checker.rule_store,
        rule_expression_provider=checker.rule_expression_provider,
        target_contract_store=checker.target_contract_store,
        scope_snapshot_provider=None,
        trust_profile_ref=trust_ref,
        clock=lambda: NOW,
        require_committed_scope_snapshots=False,
    )
    bundle = builder.build(plan, task, proof, certificate)

    def b64(value):
        return base64.b64encode(value).decode("ascii")

    profile = {
        "schema_version": "lcse-checker-trust-profile-hmac/1",
        "trust_profile_ref": trust_ref,
        "checker_ref": "checker:compositional",
        "checker_version": "2.0",
        "evidence_verifier": {
            "verifier_id": "verifier:compositional",
            "key_b64": b64(b"compositional-evidence-key-at-least-32-bytes"),
        },
        "revocation_verifier": {
            "verifier_id": "revoker:compositional",
            "key_b64": b64(b"compositional-revocation-key-at-least-32-bytes"),
        },
        "rule_authority_verifier": {
            "verifier_id": "authority:compositional",
            "key_b64": b64(b"compositional-rule-key-at-least-32-bytes"),
        },
        "target_contract_verifier": {
            "issuer_ref": "issuer:compositional-target",
            "key_b64": b64(b"compositional-target-key-at-least-32-bytes"),
        },
        "max_total_assignments": 100000,
        "allow_legacy_scope_snapshots": True,
        "evaluation_time": NOW.isoformat(),
    }
    with tempfile.TemporaryDirectory() as temp_dir:
        profile_path = Path(temp_dir) / "trust-profile.json"
        profile_path.write_text(json.dumps(profile), encoding="utf-8")
        os.chmod(profile_path, 0o600)
        isolated = SubprocessIndependentProofChecker(
            (sys.executable, "-m", "lcse_nextgen.proof_checker_worker",
             "--trust-profile-file", str(profile_path)),
            checker_ref="checker:compositional",
            checker_version="2.0",
            timeout_seconds=8,
            heartbeat_interval_seconds=0.2,
            cpu_seconds=5,
            memory_bytes=512 * 1024 * 1024,
        )
        decision = isolated.check_with_bundle(
            plan, task, proof, certificate, bundle,
            idempotency_key=task.task_id, heartbeat=lambda: None,
        )
    assert decision.validate(task) == ()
    assert decision.status is ProofRevalidationStatus.PASS
    assert decision.input_bundle_digest == bundle.bundle_digest



def test_compositional_checker_separates_relation_binding_from_output_assignment():
    relation_digest = digest({"relation_constraint": "ecological:derived"})
    assert relation_digest != digest({"amount": 100})
    checker, plan, task, proof, certificate = make_case(
        relation_constraints_digest=relation_digest,
        old_relation_constraints_digest="",
    )
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.PASS



def test_reference_bundle_worker_never_passes_ecological_artifact_without_semantic_profile():
    from types import SimpleNamespace
    from lcse_nextgen.proof_checker_worker import evaluate_bundle

    trust_ref = "checker-trust-profile:test-v1"
    profile = SimpleNamespace(
        trust_profile_ref=trust_ref,
        allow_legacy_scope_snapshots=True,
        checker_ref="checker:compositional",
        checker_version="2.0",
        verify_ecological_artifacts=lambda _bundle: None,
    )
    proof = SimpleNamespace(
        dependency_refs=("dependency:one",),
        evidence_refs=("evidence:one",),
        assumption_refs=("assumption:one",),
    )
    certificate = SimpleNamespace(certificate_digest="a" * 64)
    bundle = SimpleNamespace(
        trust_profile_ref=trust_ref,
        committed_scope_snapshots_required=False,
        validate=lambda: (),
        ecological_relation_artifacts=(object(),),
        proof=proof,
        certificate=certificate,
        bundle_digest="b" * 64,
    )
    decision = evaluate_bundle(bundle, profile)
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE
    assert decision.input_bundle_digest == bundle.bundle_digest
    assert decision.certificate_digest == certificate.certificate_digest



def test_bundle_aware_checker_fails_closed_without_independent_scope_snapshot_readback():
    from lcse_nextgen.proof_replay_bundle import ProofReplayInputBundleBuilder

    checker, loose_plan, _loose_task, proof, certificate = make_case()
    trust_ref = "checker-trust-profile:in-process-test"
    checker.trust_profile_ref = trust_ref
    plan, task = _make_typed_revalidation_plan(loose_plan.new_scope, proof)
    builder = ProofReplayInputBundleBuilder(
        evidence_store=checker.evidence_store,
        rule_store=checker.rule_store,
        rule_expression_provider=checker.rule_expression_provider,
        target_contract_store=checker.target_contract_store,
        scope_snapshot_provider=None,
        trust_profile_ref=trust_ref,
        clock=lambda: NOW,
        require_committed_scope_snapshots=False,
    )
    bundle = builder.build(plan, task, proof, certificate)
    decision = checker.check_with_bundle(
        plan, task, proof, certificate, bundle,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE
    assert decision.input_bundle_digest == bundle.bundle_digest



def test_reference_trust_profile_pins_exact_ecological_obligation_rule_bindings():
    from types import SimpleNamespace
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile

    rule_digest = "a" * 64
    raw_profiles = [{
        "relation_kind": "ENVIRONMENT_DERIVATION",
        "obligations": [{
            "obligation_kind": "SOURCE_CORE_PRESERVED",
            "rules": [{
                "rule_ref": "rule:ecological:source-core",
                "rule_version": "1.2.0",
                "rule_digest": rule_digest,
            }],
        }],
    }]
    profile = object.__new__(HMACReferenceTrustProfile)
    profile.ecological_rule_profiles = HMACReferenceTrustProfile._parse_ecological_rule_profiles(
        raw_profiles,
    )
    profile.ecological_proof_reference_rules = HMACReferenceTrustProfile._parse_ecological_proof_reference_rules(
        raw_profiles,
    )
    binding = SimpleNamespace(
        obligation_kind="SOURCE_CORE_PRESERVED",
        rule_refs=("rule:ecological:source-core",),
        rule_versions=("1.2.0",),
        rule_digests=(rule_digest,),
    )
    artifact = SimpleNamespace(
        schema_version="lcse-ecological-relation-proof/3",
        relation_ref="relation:test:1",
        proof_reference_bindings=(),
        relation_kind=SimpleNamespace(value="ENVIRONMENT_DERIVATION"),
        proof_obligation_kinds=("SOURCE_CORE_PRESERVED",),
        obligation_bindings=(binding,),
    )
    bundle = SimpleNamespace(ecological_relation_artifacts=(artifact,), ecological_proof_reference_attestations=())
    assert profile.verify_ecological_artifacts(bundle) is True

    wrong_binding = SimpleNamespace(
        obligation_kind=binding.obligation_kind,
        rule_refs=binding.rule_refs,
        rule_versions=binding.rule_versions,
        rule_digests=("b" * 64,),
    )
    wrong_artifact = SimpleNamespace(
        schema_version=artifact.schema_version,
        proof_reference_bindings=(),
        relation_kind=artifact.relation_kind,
        proof_obligation_kinds=artifact.proof_obligation_kinds,
        obligation_bindings=(wrong_binding,),
    )
    assert profile.verify_ecological_artifacts(
        SimpleNamespace(ecological_relation_artifacts=(wrong_artifact,), ecological_proof_reference_attestations=())
    ) is False
    assert profile.verify_ecological_artifacts(
        SimpleNamespace(ecological_relation_artifacts=(artifact,), ecological_proof_reference_attestations=())
    ) is True
    unauthenticated_sources = SimpleNamespace(
        **{**artifact.__dict__, "proof_reference_bindings": ("typed-proof-ref",)},
    )
    assert profile.verify_ecological_artifacts(
        SimpleNamespace(ecological_relation_artifacts=(unauthenticated_sources,), ecological_proof_reference_attestations=())
    ) is False


def test_reference_trust_profile_rejects_malformed_ecological_rule_mapping():
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile

    with pytest.raises(ValueError, match="ECOLOGICAL_RULE_BINDING_INVALID"):
        HMACReferenceTrustProfile._parse_ecological_rule_profiles([{
            "relation_kind": "ENVIRONMENT_DERIVATION",
            "obligations": [{
                "obligation_kind": "SOURCE_CORE_PRESERVED",
                "rules": [{
                    "rule_ref": "rule:ecological",
                    "rule_version": "1.0.0",
                    "rule_digest": "not-a-digest",
                }],
            }],
        }])


def test_compositional_checker_dispatches_typed_p_id_identity_leaf():
    base_checker, base_plan, _base_task, base_proof, _base_certificate = make_case()
    authority = HMACProofTargetContractAuthority(
        b"p-id-proof-target-contract-key-at-least-32-bytes",
        "authority:p-id-proof-target",
    )
    contract = authority.sign(
        tenant_ref=TENANT, scope_id=SCOPE, target_ref=TARGET,
        semantic_version=SEMANTICS,
        expected_structure_ref="structure:" + STRUCTURE,
        expected_effect="P_ID_LOCKED_WITHIN_SCOPE",
        required_identity_target_refs=(STRUCTURE,),
        issued_at=(NOW - timedelta(hours=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    scope = replace(
        base_plan.new_scope,
        target_contract_ref=contract.contract_ref,
        open_domain_scope_snapshot_ref="open-domain-scope-sha256:" + "9" * 64,
    )
    certificate = build_p_id_identity_certificate_v2(
        proof_ref="proof:p-id-composed:" + "a" * 64,
        identity_proof_ref="proof:p-id:" + "b" * 64,
        scope_digest=scope.scope_digest,
        claim_ref=ROOT_CLAIM,
        evidence_refs=base_proof.evidence_refs,
        target_structure_ref=STRUCTURE,
        identity_contract_ref="ps-identity-target-contract-sha256:" + "c" * 64,
        receipt_ref="p-id-receipt-sha256:" + "d" * 64,
        certificate_ref="ps-certificate-sha256:" + "e" * 64,
        certificate_digest="e" * 64,
        projection_digest="1" * 64,
        source_evidence_snapshot_digest="2" * 64,
        scope_evidence_snapshot_digest="3" * 64,
        rule_snapshot_ref="rule-snapshot:p-id",
        rule_snapshot_digest="4" * 64,
        candidate_language_digest="5" * 64,
        checker_version="eag-ps-checker:0.2.0",
        created_at=NOW.isoformat(),
    )
    proof = LocalProofRecord(
        proof_ref=certificate.proof_ref,
        scope=scope,
        proof_kind=ProofKind.STRUCTURAL_IDENTITY,
        dependency_refs=(),
        evidence_refs=certificate.evidence_refs,
        assumption_refs=(),
        certificate_digest=certificate.certificate_digest,
        checker_version="p-id-proof-node-checker:1",
        instance_ref=STRUCTURE,
    )
    task = ProofRevalidationTask(
        task_id="proof-revalidation-task:p-id-node",
        proof_ref=proof.proof_ref,
        old_scope_digest=scope.scope_digest,
        new_scope_digest=scope.scope_digest,
        impact=ProofImpactKind.PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK,
        action=ProofRevalidationAction.INSTANCE_CHECK,
        invalidation_reasons=(),
        requires_instance_validation=True,
    )
    plan = ProofRevalidationPlan(
        plan_id="proof-revalidation-plan:p-id-node",
        new_scope=scope,
        tasks=(task,),
        retained_old_scope_proof_refs=(),
        created_at=NOW.isoformat(),
    )

    class PIdNodeVerifier:
        def verify_node(self, node, *, scope_snapshot, evidence_snapshot, claim, now):
            assert node.node_kind == "P_ID_IDENTITY"
            assert scope_snapshot.identity_target_refs == (STRUCTURE,)
            assert claim.claim_id == ROOT_CLAIM
            assert evidence_snapshot == base_checker.evidence_store.snapshot()
            return SimpleNamespace(status="PASS", issues=())

    committed_snapshot = SimpleNamespace(
        validate=lambda: (),
        to_local_scope=lambda: scope,
        to_identity_local_scope=lambda target_ref: scope,
        identity_target_refs=(STRUCTURE,),
        scope_id=SCOPE,
        tenant_ref=TENANT,
    )

    class ScopeSnapshotProvider:
        def get_scope_snapshot_by_ref(self, snapshot_ref):
            assert snapshot_ref == "open-domain-scope-sha256:" + "9" * 64
            return committed_snapshot

    target_store = InMemoryProofTargetContractStore()
    target_store.put(contract)
    checker = FiniteRuleCompositionalCertificateChecker(
        rule_store=FakeRuleStore(()),
        rule_expression_provider=FakeExpressionProvider({}),
        evidence_store=base_checker.evidence_store,
        evidence_verifier=HMACEvidenceVerifier(
            b"evidence-key-at-least-32-bytes-long", "evidence-authority",
        ),
        revocation_verifier=HMACEvidenceRevocationVerifier(
            b"evidence-revocation-key-at-least-32-bytes",
            "evidence-revocation-authority",
        ),
        target_contract_store=target_store,
        target_contract_verifier=authority,
        checker_ref="checker:p-id-composition",
        checker_version="p-id-composition-checker:1",
        clock=lambda: NOW,
        scope_snapshot_provider=ScopeSnapshotProvider(),
        p_id_identity_node_verifier=PIdNodeVerifier(),
    )
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.PASS
    assert decision.instance_ref == STRUCTURE



def test_compositional_checker_dispatches_typed_p_id_counterfactual_denial():
    base_checker, base_plan, _base_task, base_proof, _base_certificate = make_case()
    authority = HMACProofTargetContractAuthority(
        b"p-id-denial-proof-target-contract-key-at-least-32-bytes",
        "authority:p-id-denial-proof-target",
    )
    snapshot_ref = "open-domain-scope-sha256:" + "9" * 64
    contract_ref = "ps-identity-contract-sha256:" + "c" * 64
    contract = authority.sign(
        tenant_ref=TENANT, scope_id=SCOPE, target_ref=TARGET,
        semantic_version=SEMANTICS,
        expected_structure_ref="structure:" + STRUCTURE,
        expected_effect="P_ID_COUNTERFACTUAL_DENIAL_PROVEN",
        required_identity_target_refs=(),
        issued_at=(NOW - timedelta(hours=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    scope = replace(
        base_plan.new_scope,
        target_contract_ref=contract.contract_ref,
        open_domain_scope_snapshot_ref=snapshot_ref,
    )
    selected = ("predicate:deployment:coverage",)
    source_identity_certificate = build_p_id_identity_certificate_v2(
        proof_ref="proof:p-id-composed-denial:" + "a" * 64,
        identity_proof_ref="proof:p-id:" + "b" * 64,
        scope_digest=scope.scope_digest,
        claim_ref=ROOT_CLAIM,
        evidence_refs=base_proof.evidence_refs,
        target_structure_ref=STRUCTURE,
        identity_contract_ref=contract_ref,
        receipt_ref="p-id-receipt-sha256:" + "d" * 64,
        certificate_ref="ps-certificate-sha256:" + "e" * 64,
        certificate_digest="e" * 64,
        projection_digest="1" * 64,
        source_evidence_snapshot_digest="2" * 64,
        scope_evidence_snapshot_digest="3" * 64,
        rule_snapshot_ref="rule-snapshot:p-id",
        rule_snapshot_digest="4" * 64,
        candidate_language_digest="5" * 64,
        checker_version="eag-ps-checker:0.2.0",
        created_at=NOW.isoformat(),
        selected_predicate_refs=selected,
    )
    counterfactual_contract_ref = "ps-identity-contract-sha256:" + "f" * 64
    counterfactual_evidence_digest = base_checker.evidence_store.snapshot().snapshot_digest
    witness_body = {
        "source_ref": STRUCTURE,
        "target_ref": "object:denied",
        "denied_target_ref": "object:denied",
        "relation_ref": "relation:counterfactual-checker",
        "counterfactual_contract_ref": counterfactual_contract_ref,
        "counterfactual_scope_digest": scope.scope_digest,
        "counterfactual_evidence_snapshot_digest": counterfactual_evidence_digest,
        "counterfactual_projection_digest": "6" * 64,
        "candidate_language_digest": "5" * 64,
        "selected_predicate_refs": selected,
        "denial_evidence_refs": base_proof.evidence_refs,
        "truth_table": {"predicate:deployment:coverage": False},
    }
    witness_body["witness_digest"] = digest(witness_body)
    denial_certificate = build_p_id_counterfactual_denial_certificate_v2(
        proof_ref="proof:counterfactual-denial:" + "9" * 64,
        scope_digest=scope.scope_digest,
        source_identity_certificate=source_identity_certificate,
        relation_ref=witness_body["relation_ref"],
        denied_target_ref=witness_body["denied_target_ref"],
        counterfactual_contract_ref=counterfactual_contract_ref,
        counterfactual_contract_payload={
            "contract_ref": counterfactual_contract_ref,
            "signature": "test-signature",
        },
        counterfactual_scope_digest=scope.scope_digest,
        counterfactual_evidence_snapshot_digest=counterfactual_evidence_digest,
        counterfactual_projection_digest="6" * 64,
        candidate_language_digest="5" * 64,
        selected_predicate_refs=selected,
        truth_table_digest=digest(witness_body["truth_table"]),
        denial_evidence_refs=base_proof.evidence_refs,
        evidence_refs=base_proof.evidence_refs,
        witness_body=witness_body,
        checker_version="eag-ps-checker:0.2.0",
        p_id_reference_rule_digest="a" * 64,
        created_at=NOW.isoformat(),
    )
    assert denial_certificate.validate() == ()
    proof = LocalProofRecord(
        proof_ref=denial_certificate.proof_ref,
        scope=scope,
        proof_kind=ProofKind.STRUCTURAL_IDENTITY,
        dependency_refs=(),
        evidence_refs=denial_certificate.evidence_refs,
        assumption_refs=(),
        certificate_digest=denial_certificate.certificate_digest,
        checker_version="p-id-counterfactual-denial-checker:1",
        instance_ref=STRUCTURE,
    )
    task = ProofRevalidationTask(
        task_id="proof-revalidation-task:p-id-counterfactual-denial",
        proof_ref=proof.proof_ref,
        old_scope_digest=scope.scope_digest,
        new_scope_digest=scope.scope_digest,
        impact=ProofImpactKind.PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK,
        action=ProofRevalidationAction.INSTANCE_CHECK,
        invalidation_reasons=(),
        requires_instance_validation=True,
    )
    plan = ProofRevalidationPlan(
        plan_id="proof-revalidation-plan:p-id-counterfactual-denial",
        new_scope=scope,
        tasks=(task,),
        retained_old_scope_proof_refs=(),
        created_at=NOW.isoformat(),
    )

    class PIdDenialVerifier:
        def __init__(self):
            self.calls = []
        def verify_counterfactual_denial_node(
            self, node, source_reference_node, *,
            scope_snapshot, evidence_snapshot, claim, denied_constraint_ref="",
            counterfactual_relation_constraint_basis_digest="",
            counterfactual_relation_basis_digest="", counterfactual_frame=None, now,
        ):
            self.calls.append((
                node.node_kind, source_reference_node.node_kind, claim.subject_ref,
                denied_constraint_ref,
                counterfactual_relation_constraint_basis_digest,
                counterfactual_relation_basis_digest,
            ))
            assert node.node_kind == "P_ID_COUNTERFACTUAL_DENIAL"
            assert source_reference_node.output_structure["assignment"]["source_kind"] == "P_ID_RECEIPT"
            assert scope_snapshot.scope_id == SCOPE
            assert evidence_snapshot == base_checker.evidence_store.snapshot()
            assert claim.claim_id == ROOT_CLAIM
            return SimpleNamespace(status="PROVEN", issues=())

    committed_snapshot = SimpleNamespace(
        validate=lambda: (),
        to_local_scope=lambda: scope,
        to_identity_local_scope=lambda target_ref: scope,
        identity_target_refs=(),
        scope_id=SCOPE,
        tenant_ref=TENANT,
        scope_digest="9" * 64,
        claim_refs=scope.claim_refs,
    )
    counterfactual_frame = EcologicalCounterfactualFrameV1(
        relation_ref=witness_body["relation_ref"],
        denied_target_ref=witness_body["denied_target_ref"],
        base_scope_digest=committed_snapshot.scope_digest,
        scope_snapshot_ref=snapshot_ref,
        scope_snapshot=committed_snapshot,
        evidence_snapshot=base_checker.evidence_store.snapshot(),
    )

    class ScopeSnapshotProvider:
        def get_scope_snapshot_by_ref(self, ref):
            assert ref == snapshot_ref
            return committed_snapshot

    target_store = InMemoryProofTargetContractStore()
    target_store.put(contract)
    checker = FiniteRuleCompositionalCertificateChecker(
        rule_store=FakeRuleStore(()),
        rule_expression_provider=FakeExpressionProvider({}),
        evidence_store=base_checker.evidence_store,
        evidence_verifier=HMACEvidenceVerifier(
            b"evidence-key-at-least-32-bytes-long", "evidence-authority",
        ),
        revocation_verifier=HMACEvidenceRevocationVerifier(
            b"evidence-revocation-key-at-least-32-bytes",
            "evidence-revocation-authority",
        ),
        target_contract_store=target_store,
        target_contract_verifier=authority,
        checker_ref="checker:p-id-counterfactual-denial",
        checker_version="p-id-counterfactual-denial-checker:1",
        clock=lambda: NOW,
        scope_snapshot_provider=ScopeSnapshotProvider(),
        p_id_identity_node_verifier=PIdDenialVerifier(),
    )
    missing_frame_decision = checker.check_with_certificate(
        plan, task, proof, denial_certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert missing_frame_decision.status is ProofRevalidationStatus.INCONCLUSIVE

    duplicate_frame_decision = checker.check_with_certificate(
        plan, task, proof, denial_certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
        ecological_counterfactual_frames=(counterfactual_frame, counterfactual_frame),
    )
    assert duplicate_frame_decision.status is ProofRevalidationStatus.INCONCLUSIVE

    decision = checker.check_with_certificate(
        plan, task, proof, denial_certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
        ecological_counterfactual_frames=(counterfactual_frame,),
    )
    assert checker.p_id_identity_node_verifier.calls == [
        ("P_ID_COUNTERFACTUAL_DENIAL", "FINITE_RULE", STRUCTURE, "", "", ""),
    ]
    assert decision.status is ProofRevalidationStatus.PASS

    from lcse_nextgen.proof_replay_bundle import EcologicalRelationElementCounterfactualFrameV1

    denied_constraint_ref = "constraint:r01:element:alpha"
    constraint_basis_digest = "8" * 64
    relation_basis_digest = "9" * 64
    element_witness_payload = {
        key: value for key, value in witness_body.items()
        if key != "witness_digest"
    }
    element_witness_payload.update({
        "denied_constraint_ref": denied_constraint_ref,
        "counterfactual_relation_constraint_basis_digest": constraint_basis_digest,
        "counterfactual_relation_basis_digest": relation_basis_digest,
    })
    element_witness_body = {
        **element_witness_payload,
        "witness_digest": digest(element_witness_payload),
    }
    element_denial_certificate = build_p_id_counterfactual_denial_certificate_v2(
        proof_ref="proof:counterfactual-denial:element:" + "a" * 64,
        scope_digest=scope.scope_digest,
        source_identity_certificate=source_identity_certificate,
        relation_ref=witness_body["relation_ref"],
        denied_target_ref=witness_body["denied_target_ref"],
        counterfactual_contract_ref=counterfactual_contract_ref,
        counterfactual_contract_payload={
            "contract_ref": counterfactual_contract_ref,
            "signature": "test-signature",
        },
        counterfactual_scope_digest=scope.scope_digest,
        counterfactual_evidence_snapshot_digest=counterfactual_evidence_digest,
        counterfactual_projection_digest="6" * 64,
        candidate_language_digest="5" * 64,
        selected_predicate_refs=selected,
        truth_table_digest=digest(element_witness_body["truth_table"]),
        denial_evidence_refs=base_proof.evidence_refs,
        evidence_refs=base_proof.evidence_refs,
        witness_body=element_witness_body,
        checker_version="eag-ps-checker:0.2.0",
        p_id_reference_rule_digest="a" * 64,
        created_at=NOW.isoformat(),
        denied_constraint_ref=denied_constraint_ref,
        counterfactual_relation_constraint_basis_digest=constraint_basis_digest,
        counterfactual_relation_basis_digest=relation_basis_digest,
    )
    assert element_denial_certificate.validate() == ()
    element_proof = replace(
        proof,
        proof_ref=element_denial_certificate.proof_ref,
        evidence_refs=element_denial_certificate.evidence_refs,
        certificate_digest=element_denial_certificate.certificate_digest,
    )
    element_task = replace(
        task,
        task_id="proof-revalidation-task:p-id-counterfactual-denial:element",
        proof_ref=element_proof.proof_ref,
    )
    element_plan = replace(
        plan,
        plan_id="proof-revalidation-plan:p-id-counterfactual-denial:element",
        tasks=(element_task,),
    )
    element_frame = EcologicalRelationElementCounterfactualFrameV1(
        relation_ref=witness_body["relation_ref"],
        denied_target_ref=witness_body["denied_target_ref"],
        base_scope_digest=committed_snapshot.scope_digest,
        scope_snapshot_ref=snapshot_ref,
        scope_snapshot=committed_snapshot,
        evidence_snapshot=base_checker.evidence_store.snapshot(),
        denied_constraint_ref=denied_constraint_ref,
        remaining_element_refs=(),
        counterfactual_relation_constraint_basis_digest=constraint_basis_digest,
        counterfactual_relation_basis_digest=relation_basis_digest,
    )
    element_decision = checker.check_with_certificate(
        element_plan, element_task, element_proof, element_denial_certificate,
        idempotency_key=element_task.task_id, heartbeat=lambda: None,
        ecological_counterfactual_frames=(element_frame,),
    )
    assert element_decision.status is ProofRevalidationStatus.PASS
    assert checker.p_id_identity_node_verifier.calls[-1] == (
        "P_ID_COUNTERFACTUAL_DENIAL", "FINITE_RULE", STRUCTURE,
        denied_constraint_ref, constraint_basis_digest, relation_basis_digest,
    )
    assert decision.instance_ref == STRUCTURE



def test_compositional_checker_replays_finite_rule_v3_dynamic_outputs():
    checker, plan, task, proof, certificate = make_case(finite_rule_v3_root=True)
    decision = checker.check_with_certificate(
        plan, task, proof, certificate,
        idempotency_key=task.task_id, heartbeat=lambda: None,
    )
    assert decision.status is ProofRevalidationStatus.PASS
    assert decision.instance_ref == STRUCTURE
    root = next(
        node for node in certificate.nodes
        if node.node_ref == certificate.root_node_ref
    )
    assert root.output_structure["assignment"]["source_structure_ref"] == STRUCTURE
    assert root.output_structure["assignment"]["condition_gate"] is True
