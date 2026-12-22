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
        "checker_ref": "checker:p-id-test",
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
        def get(self, *args):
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
    assert gate._verify_participant_identity_bindings(
        artifact, scope_snapshot, tenant, now,
    ) == (identity_binding.proof_ref,)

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
