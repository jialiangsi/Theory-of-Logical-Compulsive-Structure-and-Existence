from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.ecological_proof_reference_attestations import (
    EcologicalProofReferenceAttestation,
)
from lcse_nextgen.ecological_relation_replay import EcologicalProofReferenceBinding
from lcse_nextgen.locality import LocalProofRecord, ProofKind, ScopeExpansionDelta
from lcse_nextgen.proof_certificate_v2 import (
    ProofCertificateNodeV2, ProofCertificateV2, rule_protocol_digest_v2,
)
from lcse_nextgen.proof_revalidation import (
    Ed25519ProofRevalidationSigner, Ed25519ProofRevalidationVerifier,
    ProofRevalidationStatus, build_proof_revalidation_plan,
)
from lcse_nextgen.proof_target_contract import HMACProofTargetContractAuthority
from test_ps_identity import _evidence_backed_fixture, NOW


def test_local_source_attestation_binds_open_domain_snapshot_and_projected_scope_separately():
    scope, _evidence_snapshot, _resolver, _identity_contract, _contract_verifier, _ = (
        _evidence_backed_fixture()
    )
    local_authority = HMACProofTargetContractAuthority(
        b"ecological-local-source-target-contract-key-32-bytes",
        "issuer:ecological-local-source",
    )
    proof_ref = "proof:source-core-preserved"
    assignment = {
        "proof_ref": proof_ref,
        "source_kind": "LOCAL_PROOF_CERTIFICATE",
        "dependency_refs_digest": digest([]),
    }
    output = {
        "structure_ref": "structure:source-core-preserved",
        "assignment": assignment,
        "effect": "LOCAL_PROOF:PROVEN",
    }
    target_contract = local_authority.sign(
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        target_ref=scope.target_ref,
        semantic_version=scope.semantic_domain.semantic_version,
        expected_structure_ref=output["structure_ref"],
        expected_effect=output["effect"],
        expected_assignment_digest=digest(assignment),
        required_assumption_refs=(),
        required_proof_refs=(),
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    source_scope_snapshot = replace(
        scope, target_contract_ref=target_contract.contract_ref,
    )
    projected_scope = source_scope_snapshot.to_local_scope()
    assert source_scope_snapshot.scope_digest != projected_scope.scope_digest
    assert (
        projected_scope.open_domain_scope_snapshot_ref
        == "open-domain-scope-sha256:" + source_scope_snapshot.scope_digest
    )

    root = ProofCertificateNodeV2(
        node_ref="proof-node:source-core-preserved:root",
        rule_ref="rule:source-proof:root",
        rule_version="1.0.0",
        rule_digest="1" * 64,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref="claim:source-core-preserved",
        evidence_refs=(),
        assumption_refs=(),
        output_structure=output,
        output_digest=digest(output),
    )
    certificate = ProofCertificateV2(
        proof_ref=proof_ref,
        scope_digest=projected_scope.scope_digest,
        root_node_ref=root.node_ref,
        nodes=(root,),
        evidence_refs=(),
        assumption_refs=(),
        created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_v2((root,)),
    )
    assert certificate.validate() == ()
    proof = LocalProofRecord(
        proof_ref=proof_ref,
        scope=projected_scope,
        proof_kind=ProofKind.INSTANCE,
        dependency_refs=(),
        evidence_refs=certificate.evidence_refs,
        assumption_refs=certificate.assumption_refs,
        certificate_digest=certificate.certificate_digest,
        checker_version="checker:source-proof:1",
    )
    assert proof.validate() == ()

    new_scope = replace(
        projected_scope,
        assumptions=tuple(sorted((*projected_scope.assumptions, "assumption:revalidation-scope"))),
    )
    plan = build_proof_revalidation_plan(
        (proof,), ScopeExpansionDelta(new_scope), now=NOW,
        force_revalidate_refs=(proof_ref,),
    )
    task = plan.tasks[0]
    replay_bundle_digest = digest({
        "proof_ref": proof_ref,
        "certificate_digest": certificate.certificate_digest,
        "scope_digest": projected_scope.scope_digest,
        "target_contract_ref": target_contract.contract_ref,
    })
    private = Ed25519PrivateKey.generate()
    signer_id = "ed25519:source-proof-replay:local-test"
    checker_ref = "checker:source-proof-replay:local-test"
    signer = Ed25519ProofRevalidationSigner(
        private, signer_id, checker_ref=checker_ref,
    )
    verifier = Ed25519ProofRevalidationVerifier(
        private.public_key(), signer_id, checker_ref=checker_ref,
    )
    receipt = signer.sign(
        task,
        status=ProofRevalidationStatus.PASS,
        checker_version="checker:source-proof:1",
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest=certificate.certificate_digest,
        dependency_refs=proof.dependency_refs,
        evidence_refs=proof.evidence_refs,
        assumption_refs=proof.assumption_refs,
        checker_ref=checker_ref,
        input_bundle_digest=replay_bundle_digest,
    )
    binding = EcologicalProofReferenceBinding(
        proof_ref=proof_ref,
        source_kind="LOCAL_PROOF_CERTIFICATE",
        participant_ref="",
        source_scope_digest=projected_scope.scope_digest,
        source_certificate_digest=certificate.certificate_digest,
        source_contract_ref=target_contract.contract_ref,
        source_receipt_ref="",
        certificate_node_ref="proof-node:relation:source-core-preserved",
        rule_ref="rule:lcse.ecological.proof_reference.local",
        rule_version="1.0.0",
        rule_digest="2" * 64,
        expected_output_digest="3" * 64,
    )
    attestation = EcologicalProofReferenceAttestation(
        relation_ref="relation:source-core-preservation:test",
        binding=binding,
        source_proof=proof,
        source_certificate=certificate,
        source_scope_snapshot=source_scope_snapshot,
        source_target_contract=target_contract,
        source_revalidation_task=task,
        source_revalidation_receipt=receipt,
        source_replay_bundle_digest=replay_bundle_digest,
    )

    assert attestation.validate() == ()
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile
    profile = object.__new__(HMACReferenceTrustProfile)
    profile.proof_revalidation_verifier = verifier
    profile._proof_revalidation_checker_version = "checker:source-proof:1"
    profile.target_contract_verifier = local_authority
    bundle = SimpleNamespace(plan=SimpleNamespace(new_scope=new_scope))
    assert profile._verify_local_proof_attestation(bundle, attestation, NOW) is True

    forged_receipt = replace(receipt, signature="0" * len(receipt.signature))
    forged = replace(attestation, source_revalidation_receipt=forged_receipt)
    assert forged.validate() == ()
    assert profile._verify_local_proof_attestation(bundle, forged, NOW) is False
