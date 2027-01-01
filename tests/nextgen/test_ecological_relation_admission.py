from lcse_nextgen.ecological_relation_admission import EcologicalRelationAdmissionGate


class _Dependency:
    def __getattr__(self, name):
        if name == "verify_integrity":
            return lambda *args, **kwargs: True
        return lambda *args, **kwargs: None


def test_admission_gate_fails_closed_without_a_committed_scope_and_replay():
    dependency = _Dependency()
    gate = EcologicalRelationAdmissionGate(
        target_contract_store=dependency,
        target_contract_verifier=dependency,
        artifact_store=dependency,
        certificate_store=dependency,
        revalidation_store=dependency,
        receipt_verifier=dependency,
        local_scope_store=dependency,
        evidence_store=dependency,
        rule_store=dependency,
        identity_record_store=dependency,
        identity_receipt_verifier=dependency,
        identity_contract_store=dependency,
        identity_contract_verifier=dependency,
    )

    decision = gate.evaluate(None, None)

    assert decision.status == "INCONCLUSIVE"
    assert not decision.satisfied
    assert decision.issues == ("ECOLOGICAL_ADMISSION_SCOPE_INVALID",)


def test_admission_gate_rejects_unbounded_dependency_limits():
    dependency = _Dependency()
    with __import__("pytest").raises(ValueError, match="MAX_DEPTH_INVALID"):
        EcologicalRelationAdmissionGate(
            target_contract_store=dependency, target_contract_verifier=dependency,
            artifact_store=dependency, certificate_store=dependency,
            revalidation_store=dependency, receipt_verifier=dependency,
            local_scope_store=dependency, evidence_store=dependency, rule_store=dependency,
            identity_record_store=dependency, identity_receipt_verifier=dependency,
            identity_contract_store=dependency, identity_contract_verifier=dependency,
            max_dependency_depth=0,
        )


def test_admission_verifies_signed_participant_identity_contract_and_receipt():
    from dataclasses import replace
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from lcse_nextgen.eag_ps import digest
    from lcse_nextgen.ecological_relation_replay import EcologicalParticipantIdentityProofBinding
    from lcse_nextgen.ps_identity import (
        Ed25519PSIdentityReceiptSigner, Ed25519PSIdentityReceiptVerifier, PSIdentityRecord,
    )
    from lcse_nextgen.ps_identity_sources import (
        Ed25519PSIdentityTargetContractSigner, Ed25519PSIdentityTargetContractVerifier,
    )

    now = datetime.now(timezone.utc)
    tenant = "tenant:admission-p-id"
    scope_id = "scope:admission-p-id"
    participant = "structure:admission-p-id"
    identity_scope_digest = "a" * 64
    object_domain_digest = "b" * 64
    source_evidence_digest = "c" * 64
    scope_evidence_digest = "d" * 64
    rule_digest = "e" * 64
    semantic_version = "sem:admission:1"
    precision_ref = "precision:exact"
    logic_layer_ref = "logic:base"
    limiting_standard_ref = "limit:bounded"
    application_range_ref = "range:local"
    time_window_ref = "time:2026"
    rank_ref = "rank:1"
    anchor_ref = "anchor:admission"

    contract_private = Ed25519PrivateKey.generate()
    contract_signer = Ed25519PSIdentityTargetContractSigner(
        contract_private, "ed25519:p-id-contract:test",
        issuer_ref="issuer:p-id-contract:test",
    )
    contract_verifier = Ed25519PSIdentityTargetContractVerifier(
        contract_private.public_key(), "ed25519:p-id-contract:test",
        issuer_ref="issuer:p-id-contract:test",
    )
    issued_at = (now - timedelta(minutes=1)).isoformat()
    expires_at = (now + timedelta(hours=1)).isoformat()
    contract_body = {
        "tenant_ref": tenant,
        "scope_id": scope_id,
        "scope_digest": identity_scope_digest,
        "target_structure_ref": participant,
        "object_domain_digest": object_domain_digest,
        "semantic_version": semantic_version,
        "precision_ref": precision_ref,
        "logic_layer_ref": logic_layer_ref,
        "limiting_standard_ref": limiting_standard_ref,
        "application_range_ref": application_range_ref,
        "time_window_ref": time_window_ref,
        "rank_ref": rank_ref,
        "target_extension": (participant,),
        "candidate_language_ref": "language:admission",
        "candidate_language_version": "0.2.0",
        "candidate_generator_ref": "eag-ps-finite-enumerator",
        "candidate_generator_version": "0.2.0",
        "schema": (("active", "Bool"),),
        "constants": (("active", (False, True)),),
        "candidate_language_complete": True,
        "source_evidence_snapshot_digest": source_evidence_digest,
        "scope_evidence_snapshot_digest": scope_evidence_digest,
        "rule_snapshot_ref": "rules:admission",
        "rule_version": "1.0.0",
        "rule_snapshot_digest": rule_digest,
        "issued_at": issued_at,
        "expires_at": expires_at,
    }
    contract = contract_signer.sign(contract_body)

    certificate_payload = {"schema": "finite-ps-certificate/0.1", "proof": "checked"}
    certificate_digest = digest(certificate_payload)
    projection_digest = "f" * 64
    candidate_language_digest = "1" * 64
    generation_manifest_digest = "2" * 64
    receipt_private = Ed25519PrivateKey.generate()
    receipt_signer = Ed25519PSIdentityReceiptSigner(
        receipt_private, "ed25519:p-id-receipt:test",
        issuer_ref="issuer:p-id-receipt:test", checker_ref="checker:p-id-test",
    )
    receipt_verifier = Ed25519PSIdentityReceiptVerifier(
        receipt_private.public_key(), "ed25519:p-id-receipt:test",
        issuer_ref="issuer:p-id-receipt:test", checker_ref="checker:p-id-test",
    )
    receipt_body = {
        "tenant_ref": tenant,
        "target_structure_ref": participant,
        "identity_contract_ref": contract.contract_ref,
        "scope_id": scope_id,
        "scope_digest": identity_scope_digest,
        "anchor_ref": anchor_ref,
        "semantic_version": semantic_version,
        "logic_layer_ref": logic_layer_ref,
        "precision_ref": precision_ref,
        "limiting_standard_ref": limiting_standard_ref,
        "application_range_ref": application_range_ref,
        "time_window_ref": time_window_ref,
        "rank_ref": rank_ref,
        "candidate_language_ref": "language:admission",
        "candidate_language_version": "0.2.0",
        "candidate_language_digest": candidate_language_digest,
        "candidate_language_complete": "true",
        "generation_manifest_digest": generation_manifest_digest,
        "projection_digest": projection_digest,
        "source_evidence_snapshot_digest": source_evidence_digest,
        "scope_evidence_snapshot_digest": scope_evidence_digest,
        "rule_snapshot_ref": "rules:admission",
        "rule_version": "1.0.0",
        "rule_snapshot_digest": rule_digest,
        "certificate_ref": "ps-certificate-sha256:" + certificate_digest,
        "certificate_digest": certificate_digest,
        "checker_version": "eag-ps-checker:0.2.0",
        "issued_at": issued_at,
        "expires_at": expires_at,
    }
    receipt = receipt_signer.sign(receipt_body)
    record = PSIdentityRecord(
        tenant, receipt, certificate_payload, projection_digest, issued_at,
    )
    assert record.validate() == ()

    class Store:
        def __init__(self, value):
            self.value = value
        def tenant_context(self):
            return tenant
        def verify_integrity(self):
            return True
        def get(self, *args, **kwargs):
            return self.value

    identity_binding = EcologicalParticipantIdentityProofBinding(
        participant_ref=participant,
        proof_ref="proof:p-id:" + receipt.receipt_ref.removeprefix("p-id-receipt-sha256:"),
        receipt_ref=receipt.receipt_ref,
        identity_contract_ref=contract.contract_ref,
        identity_scope_digest=identity_scope_digest,
        certificate_digest=certificate_digest,
        checker_version="eag-ps-checker:0.2.0",
        candidate_language_digest=candidate_language_digest,
        candidate_language_complete="true",
    )
    artifact = SimpleNamespace(
        participant_identity_bindings=(identity_binding,),
        participant_refs=(participant,),
    )
    scope_snapshot = SimpleNamespace(
        tenant_ref=tenant,
        scope_id=scope_id,
        identity_lock_required=True,
        identity_target_refs=(participant,),
        to_identity_local_scope=lambda target: SimpleNamespace(
            scope_digest=identity_scope_digest, anchor_ref=anchor_ref,
        ),
        object_domain=SimpleNamespace(
            snapshot_digest=object_domain_digest,
            entries=(SimpleNamespace(object_ref=participant),),
        ),
        semantic_domain=SimpleNamespace(
            semantic_version=semantic_version, precision_ref=precision_ref,
        ),
        logic_layer_ref=logic_layer_ref,
        limiting_standard_ref=limiting_standard_ref,
        application_range_ref=application_range_ref,
        time_window_ref=time_window_ref,
        rank_ref=rank_ref,
        evidence_domain=SimpleNamespace(snapshot_digest=scope_evidence_digest),
        rule_snapshot_ref="rules:admission",
        rule_version="1.0.0",
        parameter_digests=(("rule_snapshot", rule_digest),),
    )
    dependency = _Dependency()
    gate = EcologicalRelationAdmissionGate(
        target_contract_store=dependency, target_contract_verifier=dependency,
        artifact_store=dependency, certificate_store=dependency,
        revalidation_store=dependency, receipt_verifier=dependency,
        local_scope_store=dependency, evidence_store=dependency, rule_store=dependency,
        identity_record_store=Store(record), identity_receipt_verifier=receipt_verifier,
        identity_contract_store=Store(contract), identity_contract_verifier=contract_verifier,
    )
    verified_refs, identity_evidence = gate._verify_participant_identity_bindings(
        artifact, scope_snapshot, tenant, now,
    )
    assert verified_refs == (identity_binding.proof_ref,)
    assert identity_evidence == {participant: (contract, record)}

    tampered_contract = replace(contract, scope_digest="9" * 64)
    bad_gate = EcologicalRelationAdmissionGate(
        target_contract_store=dependency, target_contract_verifier=dependency,
        artifact_store=dependency, certificate_store=dependency,
        revalidation_store=dependency, receipt_verifier=dependency,
        local_scope_store=dependency, evidence_store=dependency, rule_store=dependency,
        identity_record_store=Store(record), identity_receipt_verifier=receipt_verifier,
        identity_contract_store=Store(tampered_contract), identity_contract_verifier=contract_verifier,
    )
    try:
        bad_gate._verify_participant_identity_bindings(
            artifact, scope_snapshot, tenant, now,
        )
    except ValueError as exc:
        assert "ECOLOGICAL_ADMISSION_P_ID_CONTRACT_INVALID" in str(exc) or (
            "ECOLOGICAL_ADMISSION_P_ID_CONTRACT_BINDING_INVALID" in str(exc)
        )
    else:
        raise AssertionError("tampered participant identity contract was accepted")


def test_admission_gate_keeps_r02_blocked_until_formalized(monkeypatch):
    from dataclasses import replace
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace

    from lcse_nextgen.eag_ps import digest
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalParticipantIdentityProofBinding, EcologicalRelationProofArtifact,
    )
    from lcse_nextgen.proof_certificate_v2 import (
        ProofCertificateNodeV2, ProofCertificateV2, rule_protocol_digest_v2,
    )
    from lcse_nextgen.proof_target_contract import (
        HMACProofTargetContractAuthority,
    )
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationConstraint, EcologicalRelationKind,
        ecological_relation_assignment_digest,
    )
    from lcse_nextgen.open_domain_scope import SemanticBinding
    from test_ps_identity import h, make_scope

    now = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
    participants = ("object:a", "object:b")
    scope = make_scope()
    relation_ref = "relation:environment-evolution:gate-v4"
    relation_binding = SemanticBinding(
        relation_ref, "RELATION", "v1", digest({"relation": relation_ref}),
    )
    scope = replace(
        scope,
        semantic_domain=replace(
            scope.semantic_domain,
            bindings=tuple(sorted(
                (*scope.semantic_domain.bindings, relation_binding),
                key=lambda item: item.semantic_ref,
            )),
        ),
        identity_lock_required=True,
        identity_target_refs=participants,
    )
    basis_digest = scope.relation_basis_digest
    obligation_kinds = ("SOURCE_CORE_PRESERVED",)
    assignment_digest = ecological_relation_assignment_digest(
        EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        "a" * 64, obligation_kinds, (),
    )
    identity_bindings = tuple(
        EcologicalParticipantIdentityProofBinding(
            participant_ref=participant,
            proof_ref="proof:p-id:" + str(index + 1) * 64,
            receipt_ref="p-id-receipt-sha256:" + str(index + 1) * 64,
            identity_contract_ref="ps-identity-contract-sha256:" + str(index + 3) * 64,
            identity_scope_digest=str(index + 5) * 64,
            certificate_digest=str(index + 7) * 64,
            checker_version="checker:p-id:1",
            candidate_language_digest=str(index + 9) * 64,
            candidate_language_complete="true",
        )
        for index, participant in enumerate(participants)
    )
    root_output = {
        "structure_ref": "structure:environment-evolution",
        "assignment": {"relation_ref": relation_ref},
        "effect": "ECOLOGICAL_RELATION:ENVIRONMENT_EVOLUTION:PROVEN",
    }
    root = ProofCertificateNodeV2(
        "proof-node:gate-v4-root", "rule:gate-v4-root", "1.0.0", "b" * 64,
        (), (), "claim:gate-v4", (), (), root_output, digest(root_output),
    )
    certificate = ProofCertificateV2(
        "proof:gate-v4", "c" * 64, root.node_ref, (root,), (), (),
        now.isoformat(), rule_protocol_digest_v2((root,)),
    )
    artifact = EcologicalRelationProofArtifact(
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        relation_ref=relation_ref,
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        participant_refs=participants,
        relation_constraint_basis_digest="a" * 64,
        proof_target_assignment_digest=assignment_digest,
        proof_obligation_kinds=obligation_kinds,
        required_proof_refs=(),
        scope_basis_digest=basis_digest,
        evidence_snapshot_digest="d" * 64,
        rule_snapshot_digest="e" * 64,
        certificate_digest=certificate.certificate_digest,
        obligation_bindings=(),
        participant_identity_bindings=identity_bindings,
        proof_reference_bindings=(),
        scope_snapshot_digest="",
        schema_version="lcse-ecological-relation-proof/4",
    )
    artifact = replace(artifact, artifact_ref=artifact.expected_artifact_ref)
    authority = HMACProofTargetContractAuthority(
        b"ecological-v4-admission-gate-key-32-bytes!!",
        "issuer:ecological-v4-admission-gate",
    )
    contract = authority.sign(
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        target_ref=scope.target_ref,
        semantic_version=scope.semantic_domain.semantic_version,
        expected_structure_ref="structure:environment-evolution",
        expected_effect="ECOLOGICAL_RELATION:ENVIRONMENT_EVOLUTION:PROVEN",
        expected_assignment_digest="f" * 64,
        relation_constraint_assignment_digest=assignment_digest,
        ecological_relation_artifact_digest=artifact.content_digest,
        required_assumption_refs=(),
        required_proof_refs=(),
        required_identity_target_refs=participants,
        issued_at=(now - timedelta(minutes=1)).isoformat(),
        expires_at=(now + timedelta(hours=1)).isoformat(),
    )
    constraint = EcologicalRelationConstraint(
        constraint_ref="constraint:gate-v4",
        relation_ref=relation_ref,
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        participant_refs=participants,
        relation_constraint_basis_digest="a" * 64,
        proof_target_assignment_digest=assignment_digest,
        proof_target_contract_ref=contract.contract_ref,
        proof_obligation_kinds=obligation_kinds,
        required_proof_refs=(),
    )
    params = tuple(sorted(
        (key, h(contract.contract_ref) if key == "target_contract" else value)
        for key, value in scope.parameter_digests
    ))
    scope = replace(
        scope, target_contract_ref=contract.contract_ref,
        parameter_digests=params, relation_constraints=(constraint,),
    )
    assert scope.validate() == ()

    class Store:
        def __init__(self, value=None):
            self.value = value
        def tenant_context(self):
            return scope.tenant_ref
        def verify_integrity(self, *_args, **_kwargs):
            return True
        def get(self, *_args, **_kwargs):
            return self.value
        def get_by_digest(self, *_args, **_kwargs):
            return self.value
        def snapshot(self, *_args, **_kwargs):
            return SimpleNamespace(
                tenant_ref=scope.tenant_ref,
                snapshot_digest="d" * 64 if self.value is evidence_store else "e" * 64,
            )
        def verify(self, *_args, **_kwargs):
            return True
        def get_plan(self, *_args, **_kwargs):
            return None
        def get_task_record(self, *_args, **_kwargs):
            return None
        def get_receipt(self, *_args, **_kwargs):
            return None
        def get_proof(self, *_args, **_kwargs):
            return None
        def get_scope(self, *_args, **_kwargs):
            return None
        def record_proof(self, *_args, **_kwargs):
            return None

    evidence_store = Store()
    rule_store = Store()
    target_store = Store(contract)
    artifact_store = Store(artifact)
    certificate_store = Store(certificate)
    revalidation_store = Store()
    local_scope_store = Store()
    identity_record_store = Store()
    identity_contract_store = Store()
    gate = EcologicalRelationAdmissionGate(
        target_contract_store=target_store,
        target_contract_verifier=authority,
        artifact_store=artifact_store,
        certificate_store=certificate_store,
        revalidation_store=revalidation_store,
        receipt_verifier=Store(),
        local_scope_store=local_scope_store,
        evidence_store=evidence_store,
        rule_store=rule_store,
        identity_record_store=identity_record_store,
        identity_receipt_verifier=Store(),
        identity_contract_store=identity_contract_store,
        identity_contract_verifier=Store(),
    )
    monkeypatch.setattr(EcologicalRelationProofArtifact, "validate", lambda self: ())
    monkeypatch.setattr(
        EcologicalRelationProofArtifact, "validate_against",
        lambda self, **_kwargs: (),
    )
    monkeypatch.setattr(ProofCertificateV2, "validate", lambda self: ())
    monkeypatch.setattr(
        gate, "_verify_participant_identity_bindings",
        lambda *_args, **_kwargs: (
            tuple(item.proof_ref for item in identity_bindings),
            {},
        ),
    )

    decision = gate.evaluate(scope, SimpleNamespace(plan_id="proof-revalidation-plan:pending"), now=now)
    assert decision.status == "INCONCLUSIVE"
    assert decision.issues == ("ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_FORMALIZED",)
    # A semantic PROVEN result cannot bypass the independent public
    # availability gate. Candidate replay may pass before formalization, but
    # admission remains INCONCLUSIVE until the relation is released.
    from lcse_nextgen import ecological_relation_admission as admission_module
    from lcse_nextgen.ecological_relation_semantics import EcologicalRelationSemanticStatus
    monkeypatch.setattr(
        admission_module, "verify_ecological_relation_semantics",
        lambda **_kwargs: SimpleNamespace(
            status=EcologicalRelationSemanticStatus.PROVEN,
            proof_digest="f" * 64,
        ),
    )
    still_closed = gate.evaluate(
        scope, SimpleNamespace(plan_id="proof-revalidation-plan:pending"), now=now,
    )
    assert still_closed.status == "INCONCLUSIVE"
    assert still_closed.issues == (
        "ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_FORMALIZED",
    )

    from lcse_nextgen.relation_semantics import EcologicalRelationAvailability
    monkeypatch.setattr(
        admission_module, "ecological_relation_availability",
        lambda _kind: EcologicalRelationAvailability.FORMALIZED,
    )
    monkeypatch.setattr(
        admission_module, "verify_ecological_relation_semantics",
        lambda **_kwargs: SimpleNamespace(
            status=EcologicalRelationSemanticStatus.REJECTED,
            proof_digest="f" * 64,
        ),
    )
    semantic_decision = gate.evaluate(
        scope, SimpleNamespace(plan_id="proof-revalidation-plan:pending"), now=now,
    )
    assert semantic_decision.status == "INCONCLUSIVE"
    assert semantic_decision.issues == (
        "ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_PROVEN",
    )

    # An inconclusive semantic candidate cannot be admitted from the in-process
    # fixture alone: environment derivation requires the complete V6 replay
    # bundle and its independently verified source-closure attestations.
    monkeypatch.setattr(
        admission_module, "verify_ecological_relation_semantics",
        lambda **_kwargs: SimpleNamespace(
            status=EcologicalRelationSemanticStatus.INCONCLUSIVE,
            proof_digest="f" * 64,
        ),
    )
    missing_v6_decision = gate.evaluate(
        scope, SimpleNamespace(plan_id="proof-revalidation-plan:pending"), now=now,
    )
    assert missing_v6_decision.status == "INCONCLUSIVE"
    # R02 uses the same worker-verified V6 source-closure path as R01.
    # A candidate semantic verdict cannot bypass the complete replay bundle.
    assert missing_v6_decision.issues == (
        "ECOLOGICAL_ADMISSION_V6_PROOF_REPLAY_BUNDLE_REQUIRED",
    )


def test_admission_binds_revalidated_record_to_immutable_historical_certificate():
    from dataclasses import replace
    from datetime import datetime, timezone

    from lcse_nextgen.eag_ps import digest
    from lcse_nextgen.locality import LocalProofRecord, LocalScope, ProofKind
    from lcse_nextgen.proof_certificate_v2 import (
        ProofCertificateNodeV2, ProofCertificateV2, rule_protocol_digest_v2,
    )

    now = datetime(2026, 12, 30, 6, 0, tzinfo=timezone.utc)
    historical_scope = LocalScope(
        "tenant:r01-admission", "target:r01", "anchor:r01", "universe:r01",
        "goal:r01", "sem:r01", "rules:r01", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "precision:exact",
        ("assumption:bounded",), tenant_ref="tenant:r01-admission",
    )
    new_scope = replace(
        historical_scope, evidence_snapshot_digest="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    )
    output = {
        "structure_ref": "structure:r01",
        "assignment": {"historical_proof_ref": "proof:r01:historical"},
        "effect": "R01_SOURCE_PROOF_PROVEN",
    }
    node = ProofCertificateNodeV2(
        "proof-node:r01:historical", "rule:r01:historical", "1.0.0",
        "a" * 64, (), (), "claim:r01", (), (), output, digest(output),
    )
    certificate = ProofCertificateV2(
        "proof:r01:historical", historical_scope.scope_digest,
        node.node_ref, (node,), (), (), now.isoformat(),
        rule_protocol_digest_v2((node,)),
    )
    assert certificate.validate() == ()
    historical = LocalProofRecord(
        certificate.proof_ref, historical_scope, ProofKind.INSTANCE,
        (), (), (), certificate.certificate_digest, "checker:r01:historical",
        instance_ref="target:r01",
    )
    revalidated = LocalProofRecord(
        "proof:revalidated:" + "b" * 64, new_scope, ProofKind.INSTANCE,
        (), (), (), certificate.certificate_digest, "checker:r01:v6",
        instance_ref="target:r01",
    )
    assert historical.validate() == ()
    assert revalidated.validate() == ()
    assert EcologicalRelationAdmissionGate._revalidated_certificate_matches_historical_proof(
        historical, revalidated, certificate,
    )

    # The new-scope record must not pretend the immutable historical certificate
    # was rewritten to a different proof_ref or scope_digest.
    wrong_scope_certificate = replace(certificate, scope_digest=new_scope.scope_digest)
    assert not EcologicalRelationAdmissionGate._revalidated_certificate_matches_historical_proof(
        historical, revalidated, wrong_scope_certificate,
    )
    wrong_digest_proof = replace(revalidated, certificate_digest="c" * 64)
    assert not EcologicalRelationAdmissionGate._revalidated_certificate_matches_historical_proof(
        historical, wrong_digest_proof, certificate,
    )
    wrong_ref_proof = replace(revalidated, proof_ref=historical.proof_ref)
    assert not EcologicalRelationAdmissionGate._revalidated_certificate_matches_historical_proof(
        historical, wrong_ref_proof, certificate,
    )



def test_r02_admission_requires_nested_gamma0_source_identity_attestation():
    from datetime import datetime, timezone
    from types import SimpleNamespace

    from lcse_nextgen.relation_semantics import EcologicalRelationKind

    dependency = _Dependency()
    gate = EcologicalRelationAdmissionGate(
        target_contract_store=dependency,
        target_contract_verifier=dependency,
        artifact_store=dependency,
        certificate_store=dependency,
        revalidation_store=dependency,
        receipt_verifier=dependency,
        local_scope_store=dependency,
        evidence_store=dependency,
        rule_store=dependency,
        identity_record_store=dependency,
        identity_receipt_verifier=dependency,
        identity_contract_store=dependency,
        identity_contract_verifier=dependency,
    )
    from lcse_nextgen.relation_semantics import (
        EcologicalEnvironmentEvolutionSourceTransitionResultV1,
        EcologicalEnvironmentEvolutionSuccessorProofBindingV1,
        EcologicalEnvironmentEvolutionTransitionFrameV3,
        EcologicalEnvironmentParameterBoundaryV1,
    )
    participants = ("object:a", "object:b")
    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref="parameter:r02:admission",
        baseline_value_digest="1" * 64,
        expanded_value_digest="2" * 64,
        baseline_scope_basis_digest="3" * 64,
        expanded_scope_basis_digest="4" * 64,
        baseline_object_domain_digest="5" * 64,
        expanded_object_domain_digest="6" * 64,
        baseline_evidence_snapshot_digest="7" * 64,
        expanded_evidence_snapshot_digest="8" * 64,
        baseline_rule_snapshot_digest="9" * 64,
        expanded_rule_snapshot_digest="a" * 64,
        logic_layer_ref="logic-layer:r02",
        precision_ref="precision:exact",
        limiting_standard_ref="limit:finite",
        application_range_ref="range:local",
        time_window_ref="time:transition",
        rank_ref="rank:structural",
    )
    transition = EcologicalEnvironmentEvolutionSourceTransitionResultV1(
        source_ref="object:a",
        source_identity_before_digest="b" * 64,
        source_core_before_digest="b" * 64,
        source_core_after_digest="c" * 64,
        source_category_before_ref="category:source:before",
        source_category_after_ref="category:source:after",
        source_core_breakage_witness_digest="d" * 64,
        source_category_transition_witness_digest="e" * 64,
        logic_layer_ref=boundary.logic_layer_ref,
        source_core_breakage_proof_ref="proof:r02:source-breakage",
        source_category_alienation_proof_ref="proof:r02:source-alienation",
    )
    frame = EcologicalEnvironmentEvolutionTransitionFrameV3(
        source_ref="object:a",
        successor_refs=("object:b",),
        environment_parameter_boundary=boundary,
        source_identity_before_digest="b" * 64,
        source_transition_result=transition,
        transition_order_digest="f" * 64,
        successor_identity_projection_digests=(("object:b", "1" * 64),),
        transition_order_proof_ref="proof:r02:transition-order",
        successor_proof_bindings=(
            EcologicalEnvironmentEvolutionSuccessorProofBindingV1(
                "object:b", "proof:r02:no-inheritance", "proof:r02:necessity",
            ),
        ),
    )
    artifact = SimpleNamespace(
        schema_version="lcse-ecological-relation-proof/9",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        participant_refs=participants,
        participant_identity_bindings=tuple(
            SimpleNamespace(participant_ref=ref) for ref in participants
        ),
        relation_semantic_binding=SimpleNamespace(environment_evolution_frame=frame),
        obligation_bindings=(
            SimpleNamespace(
                obligation_kind="SOURCE_CORE_BREAKAGE",
                required_proof_refs=("proof:r02:source-breakage",),
            ),
            SimpleNamespace(
                obligation_kind="SOURCE_CATEGORICAL_ALIENATION",
                required_proof_refs=("proof:r02:source-alienation",),
            ),
        ),
    )
    scope = SimpleNamespace(
        identity_lock_required=True,
        identity_target_refs=participants,
        scope_id="scope:r02",
    )
    try:
        gate._verify_participant_identity_bindings(
            artifact, scope, "tenant:r02", datetime.now(timezone.utc),
            proof_reference_attestations=(),
        )
    except ValueError as exc:
        assert "ECOLOGICAL_ADMISSION_R02_GAMMA0_BASELINE_ATTESTATION_MISSING_OR_AMBIGUOUS" in str(exc)
    else:
        raise AssertionError("R02 admission accepted source A without a nested Γ0 P_id attestation")
