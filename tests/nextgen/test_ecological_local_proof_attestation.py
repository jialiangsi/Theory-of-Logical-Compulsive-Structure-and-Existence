from dataclasses import replace
from datetime import timedelta
from lcse_nextgen.evidence_store import EvidenceStoreSnapshot
from types import SimpleNamespace

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.ecological_proof_reference_attestations import (
    EcologicalProofReferenceAttestation,
)
from lcse_nextgen.ecological_relation_replay import (
    EcologicalProofReferenceBinding, derive_ecological_proof_obligation_bindings_v2,
    ecological_proof_reference_output_v2, build_ecological_proof_reference_nodes_v2,
    build_ecological_relation_obligation_expression_v3,
    build_ecological_relation_obligation_node_v2,
)
from lcse_nextgen.locality import LocalProofRecord, ProofKind, ScopeExpansionDelta
from lcse_nextgen.proof_certificate_v2 import (
    ProofCertificateNodeV2, ProofCertificateV2, rule_protocol_digest_v2,
    build_p_id_counterfactual_denial_certificate_v2,
)
from lcse_nextgen.ps_identity import PIdIdentityProofNodeVerifier
from lcse_nextgen.proof_revalidation import (
    Ed25519ProofRevalidationSigner, Ed25519ProofRevalidationVerifier,
    ProofRevalidationStatus, build_proof_revalidation_plan,
)
from lcse_nextgen.proof_target_contract import HMACProofTargetContractAuthority
from test_ps_identity import _evidence_backed_fixture, NOW


def test_r01_obligation_bindings_separate_p_id_receipts_from_relation_proofs():
    import pytest

    from lcse_nextgen.ecological_relation_replay import (
        derive_ecological_proof_obligation_bindings_v2,
    )

    def binding_for_pid(participant_ref, hex_ref):
        receipt_ref = "p-id-receipt-sha256:" + hex_ref
        provisional = EcologicalProofReferenceBinding(
            proof_ref="proof:p-id:" + hex_ref,
            source_kind="P_ID_RECEIPT",
            participant_ref=participant_ref,
            source_scope_digest="1" * 64,
            source_certificate_digest="2" * 64,
            source_contract_ref="ps-identity-contract-sha256:" + "3" * 64,
            source_receipt_ref=receipt_ref,
            certificate_node_ref="proof-node:r01:p-id:" + participant_ref.rsplit(":", 1)[-1],
            rule_ref="rule:lcse.ecological.proof_reference.p_id",
            rule_version="1.0.0",
            rule_digest="4" * 64,
            expected_output_digest="0" * 64,
            semantic_role="PARTICIPANT_P_ID_IDENTITY",
            subject_ref=participant_ref,
        )
        return replace(
            provisional,
            expected_output_digest=digest(_proof_reference_output(provisional)),
        )

    pid_a = binding_for_pid("object:a", "a" * 64)
    pid_b = binding_for_pid("object:b", "b" * 64)
    local_provisional = EcologicalProofReferenceBinding(
        proof_ref="proof:r01:source-core",
        source_kind="LOCAL_PROOF_CERTIFICATE",
        participant_ref="",
        source_scope_digest="5" * 64,
        source_certificate_digest="6" * 64,
        source_contract_ref="proof-target-contract:" + "7" * 64,
        source_receipt_ref="",
        certificate_node_ref="proof-node:r01:source-core",
        rule_ref="rule:lcse.ecological.proof_reference.local",
        rule_version="1.0.0",
        rule_digest="8" * 64,
        expected_output_digest="0" * 64,
        semantic_role="R01_SOURCE_CORE_PRESERVATION",
        subject_ref="object:a",
    )
    local = replace(
        local_provisional,
        expected_output_digest=digest(_proof_reference_output(local_provisional)),
    )
    def local_binding_for(proof_ref, participant_ref):
        provisional = replace(
            local_provisional,
            proof_ref=proof_ref,
            certificate_node_ref="proof-node:r01:" + proof_ref.removeprefix("proof:").replace(":", "-"),
            semantic_role="R01_PARTICIPANT_IDENTITY_INDEPENDENCE",
            subject_ref=participant_ref,
            expected_output_digest="0" * 64,
        )
        return replace(
            provisional,
            expected_output_digest=digest(_proof_reference_output(provisional)),
        )

    independence_a = local_binding_for("proof:r01:independence:a", "object:a")
    independence_b = local_binding_for("proof:r01:independence:b", "object:b")
    bindings = tuple(sorted(
        (pid_a, pid_b, local, independence_a, independence_b),
        key=lambda item: item.proof_ref,
    ))
    proof_nodes = build_ecological_proof_reference_nodes_v2(
        proof_reference_bindings=bindings,
        claim_ref="claim:r01:binding-separation",
    )

    pid_node_refs = tuple(sorted((pid_a.certificate_node_ref, pid_b.certificate_node_ref)))
    binding_by_node_ref = {item.certificate_node_ref: item for item in bindings}
    def obligation_node(kind, input_refs, suffix=""):
        input_refs = tuple(sorted(input_refs))
        slots = tuple(
            "slot:r01:" + kind.lower() + ":" + suffix + ":" + str(index)
            for index, _ in enumerate(input_refs)
        )
        member_refs = tuple(sorted(
            binding_by_node_ref[ref].proof_ref for ref in input_refs
        ))
        output = {
            "structure_ref": "structure:r01-obligation:" + kind.lower() + (":" + suffix if suffix else ""),
            "assignment": {
                "obligation_kind": kind,
                "subject_suffix": suffix,
                "member_proof_refs": list(member_refs),
                "member_proof_refs_digest": digest(list(member_refs)),
            },
            "effect": "ECOLOGICAL_OBLIGATION:" + kind + ":PROVEN",
        }
        return ProofCertificateNodeV2(
            node_ref="proof-node:r01:obligation:" + kind.lower() + (":" + suffix if suffix else ""),
            rule_ref="rule:lcse.r01.obligation." + kind.lower(),
            rule_version="1.0.0",
            rule_digest="9" * 64,
            input_node_refs=input_refs,
            input_slot_refs=slots,
            claim_ref="claim:r01:binding-separation",
            evidence_refs=(),
            assumption_refs=(),
            output_structure=output,
            output_digest=digest(output),
        )

    pid_obligation = obligation_node("PARTICIPANT_P_ID_VALID", pid_node_refs)
    source_obligation = obligation_node("SOURCE_CORE_PRESERVED", (local.certificate_node_ref,))
    independence_obligation_a = obligation_node(
        "PARTICIPANT_IDENTITY_INDEPENDENCE", (independence_a.certificate_node_ref,), "a",
    )
    independence_obligation_b = obligation_node(
        "PARTICIPANT_IDENTITY_INDEPENDENCE", (independence_b.certificate_node_ref,), "b",
    )
    obligation_nodes = tuple(sorted(
        (
            pid_obligation, source_obligation,
            independence_obligation_a, independence_obligation_b,
        ),
        key=lambda item: item.node_ref,
    ))
    kinds = tuple(sorted((
        "PARTICIPANT_P_ID_VALID",
        "SOURCE_CORE_PRESERVED",
        "PARTICIPANT_IDENTITY_INDEPENDENCE",
    )))

    separated = derive_ecological_proof_obligation_bindings_v2(
        proof_reference_bindings=bindings,
        proof_reference_nodes=proof_nodes,
        obligation_nodes=obligation_nodes,
        expected_obligation_kinds=kinds,
        identity_proof_refs_separate=True,
    )
    by_kind = {item.obligation_kind: item for item in separated}
    assert by_kind["PARTICIPANT_P_ID_VALID"].required_proof_refs == ()
    assert by_kind["SOURCE_CORE_PRESERVED"].required_proof_refs == (local.proof_ref,)
    assert by_kind["PARTICIPANT_IDENTITY_INDEPENDENCE"].required_proof_refs == tuple(sorted((
        independence_a.proof_ref, independence_b.proof_ref,
    )))

    pid_expression = build_ecological_relation_obligation_expression_v3(
        obligation_kind="PARTICIPANT_P_ID_VALID",
        witness_assignment={
            "environment_obligation_witness_participant_refs_digest": digest(
                ["object:a", "object:b"],
            ),
            "environment_obligation_witness_scope_digest": "a" * 64,
        },
    )
    pid_rule_node = build_ecological_relation_obligation_node_v2(
        node_ref="proof-node:r01:obligation:participant-p-id-valid:rule",
        rule_ref="rule:lcse.r01.obligation.participant_p_id_valid",
        rule_version="1.0.0",
        rule_digest="b" * 64,
        claim_ref="claim:r01:binding-separation",
        expression=pid_expression,
        proof_refs=tuple(sorted((pid_a.proof_ref, pid_b.proof_ref))),
        proof_reference_bindings=bindings,
        proof_reference_nodes=proof_nodes,
    )
    assert pid_rule_node.input_node_refs == pid_node_refs
    assert pid_rule_node.output_structure["effect"] == (
        "ECOLOGICAL_OBLIGATION:PARTICIPANT_P_ID_VALID:PROVEN"
    )
    assert pid_rule_node.output_structure["assignment"]["member_proof_refs"] == [
        pid_a.proof_ref, pid_b.proof_ref,
    ]

    scope_expression = build_ecological_relation_obligation_expression_v3(
        obligation_kind="SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING",
        witness_assignment={
            "environment_obligation_witness_scope_digest": "c" * 64,
        },
    )
    scope_rule_node = build_ecological_relation_obligation_node_v2(
        node_ref="proof-node:r01:obligation:scope-binding:rule",
        rule_ref="rule:lcse.r01.obligation.scope_binding",
        rule_version="1.0.0",
        rule_digest="d" * 64,
        claim_ref="claim:r01:binding-separation",
        expression=scope_expression,
        proof_refs=(),
        proof_reference_bindings=bindings,
        proof_reference_nodes=proof_nodes,
    )
    assert scope_rule_node.input_node_refs == ()
    assert scope_rule_node.output_structure["assignment"]["member_proof_refs"] == []

    # Legacy artifacts retain their original all-proof-ref projection.
    legacy = derive_ecological_proof_obligation_bindings_v2(
        proof_reference_bindings=bindings,
        proof_reference_nodes=proof_nodes,
        obligation_nodes=obligation_nodes,
        expected_obligation_kinds=kinds,
    )
    legacy_by_kind = {item.obligation_kind: item for item in legacy}
    assert legacy_by_kind["PARTICIPANT_P_ID_VALID"].required_proof_refs == tuple(sorted((
        pid_a.proof_ref, pid_b.proof_ref,
    )))
    assert legacy_by_kind["SOURCE_CORE_PRESERVED"].required_proof_refs == (local.proof_ref,)
    assert legacy_by_kind["PARTICIPANT_IDENTITY_INDEPENDENCE"].required_proof_refs == tuple(sorted((
        independence_a.proof_ref, independence_b.proof_ref,
    )))

    misplaced_identity = obligation_node(
        "SOURCE_CORE_PRESERVED",
        (local.certificate_node_ref, pid_a.certificate_node_ref),
    )
    with pytest.raises(
        ValueError,
        match="ECOLOGICAL_PROOF_OBLIGATION_IDENTITY_RECEIPT_SCOPE_INVALID",
    ):
        derive_ecological_proof_obligation_bindings_v2(
            proof_reference_bindings=bindings,
            proof_reference_nodes=proof_nodes,
            obligation_nodes=tuple(sorted(
                (pid_obligation, misplaced_identity), key=lambda item: item.node_ref,
            )),
            expected_obligation_kinds=kinds,
            identity_proof_refs_separate=True,
        )

    incomplete_identity = obligation_node(
        "PARTICIPANT_P_ID_VALID", (pid_a.certificate_node_ref,),
    )
    with pytest.raises(
        ValueError,
        match="ECOLOGICAL_PROOF_OBLIGATION_PARTICIPANT_IDENTITY_INPUTS_INVALID",
    ):
        derive_ecological_proof_obligation_bindings_v2(
            proof_reference_bindings=bindings,
            proof_reference_nodes=proof_nodes,
            obligation_nodes=tuple(sorted(
                (incomplete_identity, source_obligation), key=lambda item: item.node_ref,
            )),
            expected_obligation_kinds=kinds,
            identity_proof_refs_separate=True,
        )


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
        "semantic_role": "R01_SOURCE_CORE_PRESERVATION",
        "subject_ref": "object:source-A",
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
        semantic_role="R01_SOURCE_CORE_PRESERVATION",
        subject_ref="object:source-A",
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
        source_revalidation_scope=new_scope,
        source_replay_bundle_digest=replay_bundle_digest,
        schema_version="lcse-ecological-proof-reference-attestation/4",
    )

    assert binding.validate() == ()
    assert attestation.validate() == ()

    # R02 source proofs must bind their role-specific semantic fact into the
    # actual ProofCertificateV2 root assignment, not only into the relation
    # proof-reference wrapper.
    r02_proof_ref = "proof:r02:source-core-breakage"
    r02_semantic_fact_digest = digest({
        "schema": "lcse-r02-source-core-breakage-fact/1",
        "source": "object:source-A",
        "fact": "typed-source-core-breakage",
    })
    r02_assignment = {
        **assignment,
        "proof_ref": r02_proof_ref,
        "semantic_role": "R02_SOURCE_CORE_BREAKAGE",
        "subject_ref": "object:source-A",
        "semantic_fact_digest": r02_semantic_fact_digest,
    }
    r02_output = {
        "structure_ref": "structure:r02-source-core-breakage",
        "assignment": r02_assignment,
        "effect": "LOCAL_PROOF:PROVEN",
    }
    r02_contract = local_authority.sign(
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        target_ref=scope.target_ref,
        semantic_version=scope.semantic_domain.semantic_version,
        expected_structure_ref=r02_output["structure_ref"],
        expected_effect=r02_output["effect"],
        expected_assignment_digest=digest(r02_assignment),
        required_assumption_refs=(),
        required_proof_refs=(),
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    r02_scope_snapshot = replace(
        scope, target_contract_ref=r02_contract.contract_ref,
    )
    r02_projected_scope = r02_scope_snapshot.to_local_scope()
    r02_root = replace(
        root,
        node_ref="proof-node:r02-source-core-breakage:root",
        claim_ref="claim:r02-source-core-breakage",
        output_structure=r02_output,
        output_digest=digest(r02_output),
    )
    r02_certificate = ProofCertificateV2(
        proof_ref=r02_proof_ref,
        scope_digest=r02_projected_scope.scope_digest,
        root_node_ref=r02_root.node_ref,
        nodes=(r02_root,),
        evidence_refs=(),
        assumption_refs=(),
        created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_v2((r02_root,)),
    )
    assert r02_certificate.validate() == ()
    r02_proof = LocalProofRecord(
        proof_ref=r02_proof_ref,
        scope=r02_projected_scope,
        proof_kind=ProofKind.INSTANCE,
        dependency_refs=(),
        evidence_refs=r02_certificate.evidence_refs,
        assumption_refs=r02_certificate.assumption_refs,
        certificate_digest=r02_certificate.certificate_digest,
        checker_version="checker:source-proof:1",
    )
    r02_new_scope = replace(
        r02_projected_scope,
        assumptions=tuple(sorted((
            *r02_projected_scope.assumptions,
            "assumption:revalidation-scope",
        ))),
    )
    r02_plan = build_proof_revalidation_plan(
        (r02_proof,), ScopeExpansionDelta(r02_new_scope), now=NOW,
        force_revalidate_refs=(r02_proof_ref,),
    )
    r02_task = r02_plan.tasks[0]
    r02_replay_bundle_digest = digest({
        "proof_ref": r02_proof_ref,
        "certificate_digest": r02_certificate.certificate_digest,
        "scope_digest": r02_projected_scope.scope_digest,
        "target_contract_ref": r02_contract.contract_ref,
    })
    r02_receipt = signer.sign(
        r02_task,
        status=ProofRevalidationStatus.PASS,
        checker_version="checker:source-proof:1",
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest=r02_certificate.certificate_digest,
        dependency_refs=r02_proof.dependency_refs,
        evidence_refs=r02_proof.evidence_refs,
        assumption_refs=r02_proof.assumption_refs,
        checker_ref=checker_ref,
        input_bundle_digest=r02_replay_bundle_digest,
    )
    r02_binding = replace(
        binding,
        proof_ref=r02_proof_ref,
        source_scope_digest=r02_projected_scope.scope_digest,
        source_certificate_digest=r02_certificate.certificate_digest,
        source_contract_ref=r02_contract.contract_ref,
        certificate_node_ref="proof-node:relation:r02:source-core-breakage",
        semantic_role="R02_SOURCE_CORE_BREAKAGE",
        subject_ref="object:source-A",
        semantic_fact_digest=r02_semantic_fact_digest,
        source_root_output_digest=digest(r02_output),
    )
    r02_attestation = replace(
        attestation,
        relation_ref="relation:r02:source-transition:test",
        binding=r02_binding,
        source_proof=r02_proof,
        source_certificate=r02_certificate,
        source_scope_snapshot=r02_scope_snapshot,
        source_target_contract=r02_contract,
        source_revalidation_task=r02_task,
        source_revalidation_receipt=r02_receipt,
        source_revalidation_scope=r02_new_scope,
        source_replay_bundle_digest=r02_replay_bundle_digest,
    )
    assert r02_binding.validate() == ()
    assert r02_attestation.validate() == ()
    wrong_fact_binding = replace(
        r02_binding, semantic_fact_digest="0" * 64,
    )
    assert (
        "ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_ROOT_TARGET_CONTRACT_MISMATCH"
        in replace(r02_attestation, binding=wrong_fact_binding).validate()
    )

    assert (
        "ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_SCHEMA_MISMATCH"
        in replace(
            attestation,
            schema_version="lcse-ecological-proof-reference-attestation/3",
        ).validate()
    )
    wrong_subject_binding = replace(binding, subject_ref="object:wrong-subject")
    assert (
        "ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_ROOT_TARGET_CONTRACT_MISMATCH"
        in replace(attestation, binding=wrong_subject_binding).validate()
    )
    for forged_contract in (
        replace(target_contract, expected_effect="ECOLOGICAL_PROOF_REFERENCE:WRONG:PROVEN"),
        replace(target_contract, expected_structure_ref="structure:wrong-source-role"),
        replace(target_contract, expected_assignment_digest="0" * 64),
    ):
        forged_root_contract = replace(
            attestation, source_target_contract=forged_contract,
        )
        assert (
            "ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_ROOT_TARGET_CONTRACT_MISMATCH"
            in forged_root_contract.validate()
        )
    forged_role_output = {
        **output,
        "assignment": {**assignment, "semantic_role": "R01_RSN_ELEMENT_NON_SUBSTITUTION"},
    }
    forged_role_root = replace(
        root,
        output_structure=forged_role_output,
        output_digest=digest(forged_role_output),
    )
    forged_role_certificate = replace(
        certificate,
        nodes=(forged_role_root,),
        rule_protocol_digest=rule_protocol_digest_v2((forged_role_root,)),
    )
    forged_role_attestation = replace(
        attestation, source_certificate=forged_role_certificate,
    )
    assert (
        "ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_ROOT_TARGET_CONTRACT_MISMATCH"
        in forged_role_attestation.validate()
    )
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile
    profile = object.__new__(HMACReferenceTrustProfile)
    profile.proof_revalidation_verifier = verifier
    profile._proof_revalidation_checker_version = "checker:source-proof:1"
    profile.target_contract_verifier = local_authority
    bundle = SimpleNamespace(plan=SimpleNamespace(new_scope=new_scope))
    assert profile._verify_local_proof_attestation(bundle, attestation, NOW) is True
    assert profile._verify_local_proof_attestation(
        bundle, forged_role_attestation, NOW,
    ) is False

    forged_receipt = replace(receipt, signature="0" * len(receipt.signature))
    forged = replace(attestation, source_revalidation_receipt=forged_receipt)
    assert forged.validate() == ()
    assert profile._verify_local_proof_attestation(bundle, forged, NOW) is False



def _proof_reference_output(binding):
    return ecological_proof_reference_output_v2(binding)


def _local_source_binding(
    source, node_ref, rule_digest="4" * 64,
    rule_ref="rule:lcse.ecological.proof_reference.local",
    semantic_role="", subject_ref="", semantic_fact_digest="",
):
    source_root = next(
        node for node in source["certificate"].nodes
        if node.node_ref == source["certificate"].root_node_ref
    )
    provisional = EcologicalProofReferenceBinding(
        proof_ref=source["proof"].proof_ref,
        source_kind="LOCAL_PROOF_CERTIFICATE",
        participant_ref="",
        source_scope_digest=source["proof"].scope.scope_digest,
        source_certificate_digest=source["certificate"].certificate_digest,
        source_contract_ref=source["contract"].contract_ref,
        source_receipt_ref="",
        certificate_node_ref=node_ref,
        rule_ref=rule_ref,
        rule_version="1.0.0",
        rule_digest=rule_digest,
        expected_output_digest="0" * 64,
        semantic_role=semantic_role,
        subject_ref=subject_ref,
        semantic_fact_digest=semantic_fact_digest,
        source_root_output_digest=(
            source_root.output_digest
            if semantic_role in {
                "R02_SOURCE_CORE_BREAKAGE",
                "R02_SOURCE_CATEGORICAL_ALIENATION",
            } else ""
        ),
        source_evidence_refs=tuple(sorted(set(source["proof"].evidence_refs))),
    )
    return replace(
        provisional,
        expected_output_digest=digest(_proof_reference_output(provisional)),
    )


def _build_local_source(
    base_scope, proof_ref, dependencies, child_bindings, authority, now, *,
    rule_digests=None, claim_ref=None, evidence_refs=(),
    certificate_evidence_refs=None,
    root_rule_ref="rule:source-proof:root", extra_nodes=(),
    input_slot_refs=None,
    semantic_role="", subject_ref="", semantic_fact_kind="", semantic_fact_ref="",
    semantic_fact_digest="", root_expression=None,
):
    assignment = {
        "proof_ref": proof_ref,
        "dependency_refs_digest": digest(list(dependencies)),
    }
    if semantic_role:
        assignment["semantic_role"] = semantic_role
        assignment["subject_ref"] = subject_ref
    if semantic_fact_kind:
        assignment["semantic_fact_kind"] = semantic_fact_kind
        assignment["semantic_fact_ref"] = semantic_fact_ref
    if semantic_fact_digest:
        assignment["semantic_fact_digest"] = semantic_fact_digest
    output = {
        "structure_ref": "structure:" + proof_ref.removeprefix("proof:").replace(":", "-"),
        "assignment": assignment,
        "effect": "LOCAL_PROOF:PROVEN",
    }
    rule_digests = rule_digests or {}
    certificate_claim_ref = claim_ref or ("claim:" + proof_ref)
    child_nodes = []
    for binding in child_bindings:
        child_output = _proof_reference_output(binding)
        child_nodes.append(ProofCertificateNodeV2(
            node_ref=binding.certificate_node_ref,
            rule_ref=binding.rule_ref,
            rule_version=binding.rule_version,
            rule_digest=binding.rule_digest,
            input_node_refs=(),
            input_slot_refs=(),
            claim_ref=certificate_claim_ref,
            # This node represents the child proof, so its evidence
            # must be the child's exact evidence closure, not the parent's.
            evidence_refs=binding.source_evidence_refs,
            assumption_refs=(),
            output_structure=child_output,
            output_digest=binding.expected_output_digest,
        ))
    if (
        not isinstance(extra_nodes, tuple)
        or any(not isinstance(item, ProofCertificateNodeV2) for item in extra_nodes)
    ):
        raise ValueError("LOCAL_SOURCE_EXTRA_CERTIFICATE_NODES_INVALID")
    child_nodes.extend(extra_nodes)
    child_nodes = sorted(child_nodes, key=lambda item: item.node_ref)
    if len({item.node_ref for item in child_nodes}) != len(child_nodes):
        raise ValueError("LOCAL_SOURCE_DUPLICATE_CERTIFICATE_NODE_REF")
    if input_slot_refs is None:
        resolved_input_slot_refs = tuple(
            "slot:source-proof-dependency:" + str(index)
            for index, _item in enumerate(child_nodes)
        )
    else:
        resolved_input_slot_refs = input_slot_refs
        if (
            not isinstance(resolved_input_slot_refs, tuple)
            or len(resolved_input_slot_refs) != len(child_nodes)
            or any(not isinstance(item, str) or not item for item in resolved_input_slot_refs)
            or len(set(resolved_input_slot_refs)) != len(resolved_input_slot_refs)
        ):
            raise ValueError("LOCAL_SOURCE_INPUT_SLOT_REFERENCES_INVALID")
    if root_expression is not None:
        from lcse_nextgen.finite_rule_v2 import evaluate_finite_rule_v3
        if len(resolved_input_slot_refs) != len(child_nodes):
            raise ValueError("LOCAL_SOURCE_EXPRESSION_INPUT_ARITY_INVALID")
        evaluation = evaluate_finite_rule_v3(
            root_expression,
            {
                slot_ref: item.output_structure
                for slot_ref, item in zip(resolved_input_slot_refs, child_nodes)
            },
        )
        if evaluation.status.value != "PASS" or not isinstance(evaluation.output, Mapping):
            raise ValueError(
                "LOCAL_SOURCE_ROOT_EXPRESSION_FAILED|"
                + "|".join(evaluation.errors)
            )
        output = dict(evaluation.output)
        if (
            output.get("assignment", {}).get("proof_ref") != proof_ref
            or output.get("effect") == ""
        ):
            raise ValueError("LOCAL_SOURCE_ROOT_EXPRESSION_OUTPUT_BINDING_INVALID")
    contract = authority.sign(
        tenant_ref=base_scope.tenant_ref,
        scope_id=base_scope.scope_id,
        target_ref=base_scope.target_ref,
        semantic_version=base_scope.semantic_domain.semantic_version,
        expected_structure_ref=output["structure_ref"],
        expected_effect=output["effect"],
        expected_assignment_digest=digest(output["assignment"]),
        relation_constraint_assignment_digest=(
            base_scope.to_local_scope().relation_constraints_digest
        ),
        required_assumption_refs=(),
        required_proof_refs=tuple(sorted(dependencies)),
        issued_at=(now - timedelta(minutes=1)).isoformat(),
        expires_at=(now + timedelta(hours=1)).isoformat(),
    )
    source_scope_assumption = (
        "assumption:source-proof:"
        + proof_ref.removeprefix("proof:").replace(":", "-")
    )
    source_scope_snapshot = replace(
        base_scope,
        assumptions=tuple(sorted((*base_scope.assumptions, source_scope_assumption))),
        target_contract_ref=contract.contract_ref,
    )
    local_scope = source_scope_snapshot.to_local_scope()
    root = ProofCertificateNodeV2(
        node_ref="proof-node:" + proof_ref.removeprefix("proof:").replace(":", "-") + ":root",
        rule_ref=root_rule_ref,
        rule_version="1.0.0",
        rule_digest=rule_digests.get(root_rule_ref, "5" * 64),
        input_node_refs=tuple(item.node_ref for item in child_nodes),
        input_slot_refs=resolved_input_slot_refs,
        claim_ref=certificate_claim_ref,
        evidence_refs=tuple(evidence_refs),
        assumption_refs=(),
        output_structure=output,
        output_digest=digest(output),
    )
    nodes = tuple(child_nodes) + (root,)
    source_evidence_closure = tuple(sorted(set(
        (*evidence_refs, *(
            evidence_ref
            for binding in child_bindings
            for evidence_ref in binding.source_evidence_refs
        ))
    )))
    complete_evidence_refs = tuple(sorted(set(
        source_evidence_closure if certificate_evidence_refs is None
        else certificate_evidence_refs
    )))
    certificate = ProofCertificateV2(
        proof_ref=proof_ref,
        scope_digest=local_scope.scope_digest,
        root_node_ref=root.node_ref,
        nodes=nodes,
        evidence_refs=complete_evidence_refs,
        assumption_refs=(),
        created_at=now.isoformat(),
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )
    proof = LocalProofRecord(
        proof_ref=proof_ref,
        scope=local_scope,
        proof_kind=ProofKind.INSTANCE,
        dependency_refs=tuple(sorted(dependencies)),
        evidence_refs=certificate.evidence_refs,
        assumption_refs=certificate.assumption_refs,
        certificate_digest=certificate.certificate_digest,
        checker_version="checker:source-proof:1",
    )
    assert certificate.validate() == ()
    assert proof.validate() == ()
    return {
        "proof": proof,
        "certificate": certificate,
        "contract": contract,
        "scope_snapshot": source_scope_snapshot,
    }


def test_real_signed_multi_hop_source_closure_verifies_p_id_and_local_proof_chain():
    from lcse_nextgen.ecological_proof_reference_attestations import (
        EcologicalProofReferenceAttestation,
    )
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalParticipantIdentityProofBinding,
        EcologicalProofObligationBinding,
    )
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile
    from lcse_nextgen.proof_revalidation import (
        Ed25519ProofRevalidationSigner, Ed25519ProofRevalidationVerifier,
        ProofRevalidationStatus, build_proof_revalidation_plan,
    )
    from lcse_nextgen.ps_identity_revocation import (
        Ed25519PSIdentityRevocationSnapshotSigner,
        Ed25519PSIdentityRevocationSnapshotVerifier,
    )
    from test_ps_identity import (
        MemoryIdentityStore, SnapshotPSReductionProjector, make_service,
    )
    from lcse_nextgen.relation_semantics import EcologicalRelationKind

    scope, evidence_snapshot, source_resolver, identity_contract, contract_verifier, contract_signer = (
        _evidence_backed_fixture()
    )
    participants = ("object:a", "object:b")
    scope = replace(scope, identity_target_refs=participants)
    identity_contracts = {}
    for participant in participants:
        body = {
            key: value for key, value in identity_contract.body().items()
            if key not in {"issuer_ref", "verifier_id"}
        }
        body.update({
            "scope_digest": scope.to_identity_local_scope(participant).scope_digest,
            "target_structure_ref": participant,
            "target_extension": (participant,),
        })
        contract = contract_signer.sign(body)
        assert source_resolver.contract_store.put(contract) is True
        identity_contracts[participant] = contract

    identity_store = MemoryIdentityStore()
    identity_service, identity_receipt_verifier = make_service(
        projector=SnapshotPSReductionProjector(source_resolver),
        store=identity_store,
    )
    identity_results = {
        participant: identity_service.reduce(
            scope, evidence_snapshot, target_structure_ref=participant, now=NOW,
        )
        for participant in participants
    }
    identity_records = {
        participant: identity_store.get(identity_results[participant].receipt_ref)
        for participant in participants
    }
    assert all(
        record is not None and record.validate() == ()
        for record in identity_records.values()
    )
    identity_receipt = identity_records[participants[0]].receipt

    revocation_private = Ed25519PrivateKey.generate()
    revocation_verifier_id = "ed25519:p-id-revocation:multi-hop"
    revocation_issuer = "issuer:p-id-revocation:multi-hop"
    revocation_signer = Ed25519PSIdentityRevocationSnapshotSigner(
        revocation_private, revocation_verifier_id, issuer_ref=revocation_issuer,
    )
    revocation_verifier = Ed25519PSIdentityRevocationSnapshotVerifier(
        revocation_private.public_key(), revocation_verifier_id,
        issuer_ref=revocation_issuer,
        max_age=timedelta(minutes=5), max_ttl=timedelta(minutes=10),
        minimum_sequence=1,
    )
    active_revocation_snapshot = revocation_signer.sign(
        tenant_ref=scope.tenant_ref, sequence=1,
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(minutes=2)).isoformat(),
        revoked_receipt_refs=(),
    )

    local_authority = HMACProofTargetContractAuthority(
        b"multi-hop-local-proof-target-contract-key-32-bytes",
        "issuer:multi-hop-local-proof-target-contract",
    )
    source_c = _build_local_source(
        scope, "proof:source:C", (), (), local_authority, NOW,
        semantic_role="R01_SOURCE_CORE_PRESERVATION", subject_ref="object:a",
    )
    binding_c = _local_source_binding(
        source_c, "proof-node:source-B:child-C",
        semantic_role="R01_SOURCE_CORE_PRESERVATION", subject_ref="object:a",
    )
    source_b = _build_local_source(
        scope, "proof:source:B", (source_c["proof"].proof_ref,),
        (binding_c,), local_authority, NOW,
        semantic_role="R01_SOURCE_CORE_PRESERVATION", subject_ref="object:a",
    )
    binding_b = _local_source_binding(
        source_b, "proof-node:source-A:child-B",
        semantic_role="R01_SOURCE_CORE_PRESERVATION", subject_ref="object:a",
    )
    source_a = _build_local_source(
        scope, "proof:source:A", (source_b["proof"].proof_ref,),
        (binding_b,), local_authority, NOW,
        semantic_role="R01_SOURCE_CORE_PRESERVATION", subject_ref="object:a",
    )
    binding_a = _local_source_binding(
        source_a, "proof-node:relation:child-A",
        semantic_role="R01_SOURCE_CORE_PRESERVATION", subject_ref="object:a",
    )

    new_relation_scope = scope.to_local_scope()
    historical_proofs = (
        source_a["proof"], source_b["proof"], source_c["proof"],
    )
    plan = build_proof_revalidation_plan(
        historical_proofs, ScopeExpansionDelta(new_relation_scope), now=NOW,
    )
    tasks = {item.proof_ref: item for item in plan.tasks}
    assert set(tasks) == {
        source_a["proof"].proof_ref,
        source_b["proof"].proof_ref,
        source_c["proof"].proof_ref,
    }

    source_private = Ed25519PrivateKey.generate()
    source_signer_id = "ed25519:proof-revalidation:multi-hop"
    source_checker_ref = "checker:independent-proof-replay:multi-hop"
    source_checker_version = "checker:source-proof:1"
    source_signer = Ed25519ProofRevalidationSigner(
        source_private, source_signer_id, checker_ref=source_checker_ref,
    )
    source_verifier = Ed25519ProofRevalidationVerifier(
        source_private.public_key(), source_signer_id,
        checker_ref=source_checker_ref,
    )

    def local_attestation(source, binding, parent_ref=""):
        proof = source["proof"]
        certificate = source["certificate"]
        contract = source["contract"]
        task = tasks[proof.proof_ref]
        replay_digest = digest({
            "proof_ref": proof.proof_ref,
            "certificate_digest": proof.certificate_digest,
            "source_scope_digest": proof.scope.scope_digest,
            "source_contract_ref": contract.contract_ref,
            "revalidation_plan_id": plan.plan_id,
        })
        receipt = source_signer.sign(
            task,
            status=ProofRevalidationStatus.PASS,
            checker_version=source_checker_version,
            issued_at=(NOW - timedelta(minutes=1)).isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
            certificate_digest=proof.certificate_digest,
            dependency_refs=proof.dependency_refs,
            evidence_refs=proof.evidence_refs,
            assumption_refs=proof.assumption_refs,
            checker_ref=source_checker_ref,
            input_bundle_digest=replay_digest,
        )
        return EcologicalProofReferenceAttestation(
            relation_ref="relation:environment-derivation:multi-hop",
            binding=binding,
            parent_proof_ref=parent_ref,
            source_proof=proof,
            source_certificate=certificate,
            source_scope_snapshot=source["scope_snapshot"],
            source_target_contract=contract,
            source_revalidation_task=task,
            source_revalidation_receipt=receipt,
            source_revalidation_scope=plan.new_scope,
            source_replay_bundle_digest=replay_digest,
            schema_version="lcse-ecological-proof-reference-attestation/4",
        )

    attestation_a = local_attestation(source_a, binding_a)
    attestation_b = local_attestation(
        source_b, binding_b, parent_ref=source_a["proof"].proof_ref,
    )
    attestation_c = local_attestation(
        source_c, binding_c, parent_ref=source_b["proof"].proof_ref,
    )

    participant_identity_bindings = []
    p_id_bindings = []
    p_id_attestations = []
    for index, participant in enumerate(participants):
        record = identity_records[participant]
        receipt = record.receipt
        contract = identity_contracts[participant]
        proof_ref = "proof:p-id:" + receipt.receipt_ref.removeprefix(
            "p-id-receipt-sha256:"
        )
        participant_identity_bindings.append(EcologicalParticipantIdentityProofBinding(
            participant_ref=participant,
            proof_ref=proof_ref,
            receipt_ref=receipt.receipt_ref,
            identity_contract_ref=contract.contract_ref,
            identity_scope_digest=contract.scope_digest,
            certificate_digest=receipt.certificate_digest,
            checker_version=receipt.checker_version,
            candidate_language_digest=receipt.candidate_language_digest,
            candidate_language_complete=receipt.candidate_language_complete,
        ))
        provisional = EcologicalProofReferenceBinding(
            proof_ref=proof_ref,
            source_kind="P_ID_RECEIPT",
            participant_ref=participant,
            source_scope_digest=contract.scope_digest,
            source_certificate_digest=receipt.certificate_digest,
            source_contract_ref=contract.contract_ref,
            source_receipt_ref=receipt.receipt_ref,
            certificate_node_ref=f"proof-node:relation:child:P-id:{index}",
            rule_ref="rule:lcse.ecological.proof_reference.p_id",
            rule_version="1.0.0",
            rule_digest="6" * 64,
            expected_output_digest="0" * 64,
            semantic_role="PARTICIPANT_P_ID_IDENTITY",
            subject_ref=participant,
        )
        binding = replace(
            provisional,
            expected_output_digest=digest(_proof_reference_output(provisional)),
        )
        p_id_bindings.append(binding)
        p_id_attestations.append(EcologicalProofReferenceAttestation(
            relation_ref="relation:environment-derivation:multi-hop",
            binding=binding,
            identity_contract=contract,
            identity_record=record,
            identity_revocation_snapshot=active_revocation_snapshot,
            schema_version="lcse-ecological-proof-reference-attestation/4",
        ))
    participant_identity_bindings = tuple(sorted(
        participant_identity_bindings, key=lambda item: item.participant_ref,
    ))
    p_id_bindings = tuple(sorted(p_id_bindings, key=lambda item: item.proof_ref))
    p_id_attestations = tuple(p_id_attestations)
    attestation_p_id = p_id_attestations[0]

    obligation_rule = "rule:lcse.ecological.environment_derivation.source_core_preserved"
    obligation = EcologicalProofObligationBinding(
        obligation_kind="SOURCE_CORE_PRESERVED",
        certificate_node_refs=("proof-node:relation:source-core-obligation",),
        rule_refs=(obligation_rule,),
        rule_versions=("1.0.0",),
        rule_digests=("7" * 64,),
        required_proof_refs=(source_a["proof"].proof_ref,),
        expected_effect="ECOLOGICAL_OBLIGATION:SOURCE_CORE_PRESERVED:PROVEN",
        expected_output_digests=("8" * 64,),
    )
    artifact = SimpleNamespace(
        schema_version="lcse-ecological-relation-proof/4",
        relation_ref="relation:environment-derivation:multi-hop",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        proof_obligation_kinds=("SOURCE_CORE_PRESERVED",),
        obligation_bindings=(obligation,),
        proof_reference_bindings=tuple(sorted(
            (binding_a, *p_id_bindings), key=lambda item: item.proof_ref,
        )),
        participant_identity_bindings=participant_identity_bindings,
    )
    attestations = tuple(sorted(
        (attestation_a, *p_id_attestations, attestation_b, attestation_c),
        key=lambda item: (
            item.relation_ref, item.parent_proof_ref, item.binding.proof_ref,
        ),
    ))
    invalid_attestations = tuple(
        (item.binding.proof_ref, item.parent_proof_ref, item.validate())
        for item in attestations if item.validate()
    )
    assert not invalid_attestations, invalid_attestations

    profile = object.__new__(HMACReferenceTrustProfile)
    profile.ecological_rule_profiles = {
        "ENVIRONMENT_DERIVATION": {
            "SOURCE_CORE_PRESERVED": {(obligation_rule, "1.0.0", "7" * 64)},
        },
    }
    profile.ecological_proof_reference_rules = {
        "ENVIRONMENT_DERIVATION": {
            "LOCAL_PROOF_CERTIFICATE": {
                ("rule:lcse.ecological.proof_reference.local", "1.0.0", "4" * 64),
            },
            "P_ID_RECEIPT": {
                ("rule:lcse.ecological.proof_reference.p_id", "1.0.0", "6" * 64),
            },
        },
    }
    first_contract = identity_contracts[participants[0]]
    profile.ps_identity_authorities = {
        (
            identity_receipt.issuer_ref, identity_receipt.verifier_id,
            identity_receipt.checker_ref, first_contract.issuer_ref,
            first_contract.verifier_id,
        ): (identity_receipt_verifier, contract_verifier),
    }
    profile.ps_identity_revocation_authorities = {
        (revocation_issuer, revocation_verifier_id): revocation_verifier,
    }
    profile.evidence_verifier = source_resolver.evidence_verifier
    profile.revocation_verifier = source_resolver.revocation_verifier
    profile.proof_revalidation_verifier = source_verifier
    profile._proof_revalidation_checker_version = source_checker_version
    profile.target_contract_verifier = local_authority
    profile.now = lambda: NOW
    bundle = SimpleNamespace(
        new_scope_snapshot=scope,
        evidence_snapshot=evidence_snapshot,
        plan=SimpleNamespace(new_scope=new_relation_scope),
        ecological_relation_artifacts=(artifact,),
        ecological_proof_reference_attestations=attestations,
    )

    assert profile.verify_ecological_artifacts(bundle) is True, getattr(
        profile, "last_local_proof_attestation_failure", "ecological artifact binding rejected",
    )

    # A source certificate may not be relabelled as a different semantic role
    # after its signed target contract and revalidation receipt were issued.
    source_b_root = next(
        node for node in source_b["certificate"].nodes
        if node.node_ref == source_b["certificate"].root_node_ref
    )
    forged_b_output = {
        **source_b_root.output_structure,
        "assignment": {
            **source_b_root.output_structure["assignment"],
            "semantic_role": "R01_RSN_ELEMENT_NON_SUBSTITUTION",
        },
    }
    forged_b_root = replace(
        source_b_root,
        output_structure=forged_b_output,
        output_digest=digest(forged_b_output),
    )
    forged_b_certificate = replace(
        source_b["certificate"],
        nodes=tuple(
            forged_b_root if node.node_ref == forged_b_root.node_ref else node
            for node in source_b["certificate"].nodes
        ),
        rule_protocol_digest=rule_protocol_digest_v2(tuple(
            forged_b_root if node.node_ref == forged_b_root.node_ref else node
            for node in source_b["certificate"].nodes
        )),
    )
    forged_b_attestation = replace(
        attestation_b, source_certificate=forged_b_certificate,
    )
    assert (
        "ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_ROOT_TARGET_CONTRACT_MISMATCH"
        in forged_b_attestation.validate()
    )
    assert profile.verify_ecological_artifacts(SimpleNamespace(
        **{**vars(bundle), "ecological_proof_reference_attestations": tuple(
            forged_b_attestation if item is attestation_b else item
            for item in attestations
        )},
    )) is False

    # Re-sign a syntactically well-formed receipt over a deliberately invalid
    # P(S) certificate payload. Receipt signature + digest binding alone must
    # not make this identity pass: the worker must replay the finite certificate.
    original_record = identity_records[participants[0]]
    invalid_certificate_payload = {"schema": "finite-ps-certificate/unsupported"}
    invalid_certificate_digest = digest(invalid_certificate_payload)
    invalid_receipt_body = {
        key: value for key, value in original_record.receipt.body().items()
        if key not in {"checker_ref", "issuer_ref", "verifier_id"}
    }
    invalid_receipt_body.update({
        "certificate_ref": "ps-certificate-sha256:" + invalid_certificate_digest,
        "certificate_digest": invalid_certificate_digest,
    })
    invalid_receipt = identity_service.signer.sign(invalid_receipt_body)
    invalid_record = replace(
        original_record,
        receipt=invalid_receipt,
        certificate_payload=invalid_certificate_payload,
    )
    assert invalid_record.validate() == ()
    original_p_id_binding = attestation_p_id.binding
    invalid_p_id_binding = replace(
        original_p_id_binding,
        proof_ref="proof:p-id:" + invalid_receipt.receipt_ref.removeprefix(
            "p-id-receipt-sha256:"
        ),
        source_receipt_ref=invalid_receipt.receipt_ref,
        source_certificate_digest=invalid_certificate_digest,
        expected_output_digest="0" * 64,
    )
    invalid_p_id_binding = replace(
        invalid_p_id_binding,
        expected_output_digest=digest(_proof_reference_output(invalid_p_id_binding)),
    )
    invalid_p_id_attestation = replace(
        attestation_p_id,
        binding=invalid_p_id_binding,
        identity_record=invalid_record,
    )
    invalid_identity_binding = replace(
        next(
            item for item in participant_identity_bindings
            if item.participant_ref == original_p_id_binding.participant_ref
        ),
        proof_ref=invalid_p_id_binding.proof_ref,
        receipt_ref=invalid_receipt.receipt_ref,
        certificate_digest=invalid_certificate_digest,
    )
    invalid_artifact = SimpleNamespace(
        **{
            **vars(artifact),
            "participant_identity_bindings": tuple(
                invalid_identity_binding
                if item.participant_ref == invalid_identity_binding.participant_ref
                else item
                for item in participant_identity_bindings
            ),
        },
    )
    invalid_bundle = SimpleNamespace(
        new_scope_snapshot=scope,
        evidence_snapshot=evidence_snapshot,
        ecological_relation_artifacts=(invalid_artifact,),
    )
    assert profile._verify_p_id_attestation(
        invalid_bundle, invalid_p_id_attestation, NOW,
    ) is False

    forged_c_receipt = replace(
        attestation_c.source_revalidation_receipt,
        signature="0" * len(attestation_c.source_revalidation_receipt.signature),
    )
    forged_c = replace(
        attestation_c, source_revalidation_receipt=forged_c_receipt,
    )
    assert profile.verify_ecological_artifacts(SimpleNamespace(
        **{**vars(bundle), "ecological_proof_reference_attestations": tuple(
            forged_c if item is attestation_c else item for item in attestations
        )},
    )) is False

    revoked_snapshot = revocation_signer.sign(
        tenant_ref=scope.tenant_ref, sequence=2,
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(minutes=2)).isoformat(),
        revoked_receipt_refs=(identity_receipt.receipt_ref,),
    )
    revoked_p_id = replace(
        attestation_p_id, identity_revocation_snapshot=revoked_snapshot,
    )
    assert profile.verify_ecological_artifacts(SimpleNamespace(
        **{**vars(bundle), "ecological_proof_reference_attestations": tuple(
            revoked_p_id if item is attestation_p_id else item for item in attestations
        )},
    )) is False

    missing_leaf = tuple(item for item in attestations if item is not attestation_c)
    assert profile.verify_ecological_artifacts(SimpleNamespace(
        **{**vars(bundle), "ecological_proof_reference_attestations": missing_leaf},
    )) is False



def test_ecological_relation_artifact_v4_breaks_full_scope_contract_content_address_cycle():
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalParticipantIdentityProofBinding,
        EcologicalProofObligationBinding,
        EcologicalRelationProofArtifact,
        seal_ecological_relation_proof_artifact,
    )
    from lcse_nextgen.proof_target_contract import HMACProofTargetContractAuthority
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationConstraint, EcologicalRelationKind,
        ecological_relation_assignment_digest,
    )

    scope, _evidence_snapshot, _resolver, _identity_contract, _contract_verifier, _ = (
        _evidence_backed_fixture()
    )
    participants = ("object:a", "object:b")
    basis_scope = replace(scope, identity_target_refs=participants)

    identity_bindings = []
    reference_bindings = []
    for index, participant in enumerate(participants):
        token = str(index + 1) * 64
        proof_ref = "proof:p-id:" + token
        receipt_ref = "p-id-receipt-sha256:" + token
        contract_ref = "ps-identity-contract-sha256:" + str(index + 3) * 64
        identity = EcologicalParticipantIdentityProofBinding(
            participant_ref=participant,
            proof_ref=proof_ref,
            receipt_ref=receipt_ref,
            identity_contract_ref=contract_ref,
            identity_scope_digest=str(index + 5) * 64,
            certificate_digest=str(index + 7) * 64,
            checker_version="checker:p-id:1",
            candidate_language_digest=("9" if index == 0 else "a") * 64,
            candidate_language_complete="true",
        )
        identity_bindings.append(identity)
        provisional = EcologicalProofReferenceBinding(
            proof_ref=proof_ref,
            source_kind="P_ID_RECEIPT",
            participant_ref=participant,
            source_scope_digest=identity.identity_scope_digest,
            source_certificate_digest=identity.certificate_digest,
            source_contract_ref=identity.identity_contract_ref,
            source_receipt_ref=identity.receipt_ref,
            certificate_node_ref=f"proof-node:relation:p-id:{index}",
            rule_ref="rule:lcse.ecological.proof_reference.p_id",
            rule_version="1.0.0",
            rule_digest="a" * 64,
            expected_output_digest="0" * 64,
        )
        reference_output = {
            "structure_ref": "structure:proof-reference",
            "assignment": {
                "proof_ref": provisional.proof_ref,
                "source_kind": provisional.source_kind,
                "participant_ref": provisional.participant_ref,
                "source_scope_digest": provisional.source_scope_digest,
                "source_certificate_digest": provisional.source_certificate_digest,
                "source_contract_ref": provisional.source_contract_ref,
                "source_receipt_ref": provisional.source_receipt_ref,
            },
            "effect": provisional.expected_effect,
        }
        reference_bindings.append(replace(
            provisional, expected_output_digest=digest(reference_output),
        ))

    obligation = EcologicalProofObligationBinding(
        obligation_kind="PARTICIPANTS_HAVE_P_ID",
        certificate_node_refs=("proof-node:relation:participants-have-p-id",),
        rule_refs=("rule:lcse.ecological.participants.have_p_id",),
        rule_versions=("1.0.0",),
        rule_digests=("b" * 64,),
        required_proof_refs=(),
        expected_effect="ECOLOGICAL_OBLIGATION:PARTICIPANTS_HAVE_P_ID:PROVEN",
        expected_output_digests=("c" * 64,),
    )
    relation_constraint_basis_digest = "d" * 64
    proof_target_assignment_digest = ecological_relation_assignment_digest(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        relation_constraint_basis_digest,
        ("PARTICIPANTS_HAVE_P_ID",),
        (),
        (),
    )
    artifact = EcologicalRelationProofArtifact(
        artifact_ref="",
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        relation_ref="relation:environment-derivation:v4-cycle-test",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=participants,
        relation_constraint_basis_digest=relation_constraint_basis_digest,
        proof_target_assignment_digest=proof_target_assignment_digest,
        proof_obligation_kinds=("PARTICIPANTS_HAVE_P_ID",),
        required_proof_refs=(),
        scope_basis_digest=basis_scope.relation_basis_digest,
        scope_snapshot_digest="",
        evidence_snapshot_digest="f" * 64,
        rule_snapshot_digest="1" * 64,
        certificate_digest="2" * 64,
        obligation_bindings=(obligation,),
        participant_identity_bindings=tuple(identity_bindings),
        proof_reference_bindings=tuple(sorted(
            reference_bindings, key=lambda item: item.proof_ref,
        )),
        schema_version="lcse-ecological-relation-proof/4",
    )
    artifact = seal_ecological_relation_proof_artifact(artifact)
    assert artifact.validate() == ()
    assert "scope_snapshot_digest" not in artifact.body()

    authority = HMACProofTargetContractAuthority(
        b"ecological-artifact-v4-target-contract-key-32-bytes",
        "issuer:ecological-artifact-v4-test",
    )
    target_contract = authority.sign(
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        target_ref=scope.target_ref,
        semantic_version=scope.semantic_domain.semantic_version,
        expected_structure_ref="structure:environment-derivation",
        expected_effect="ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN",
        expected_assignment_digest="3" * 64,
        relation_constraint_assignment_digest=artifact.proof_target_assignment_digest,
        ecological_relation_artifact_digest=artifact.content_digest,
        required_assumption_refs=(),
        required_proof_refs=artifact.required_proof_refs,
        required_identity_target_refs=artifact.participant_refs,
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    assert target_contract.validate() == ()
    constraint = EcologicalRelationConstraint(
        constraint_ref="constraint:environment-derivation:v4-cycle-test",
        relation_ref=artifact.relation_ref,
        relation_kind=artifact.relation_kind,
        participant_refs=artifact.participant_refs,
        relation_constraint_basis_digest=artifact.relation_constraint_basis_digest,
        proof_target_assignment_digest=artifact.proof_target_assignment_digest,
        proof_target_contract_ref=target_contract.contract_ref,
        proof_obligation_kinds=artifact.proof_obligation_kinds,
        required_proof_refs=artifact.required_proof_refs,
        relation_constraint_element_bindings=(),
    )
    final_scope = replace(
        basis_scope,
        target_contract_ref=target_contract.contract_ref,
        relation_constraints=(constraint,),
    )
    assert final_scope.relation_basis_digest == artifact.scope_basis_digest
    assert constraint.proof_target_contract_ref == final_scope.target_contract_ref
    assert target_contract.ecological_relation_artifact_digest == artifact.content_digest
    assert artifact.content_digest == digest(artifact.body())


def test_proof_replay_bundle_v6_builder_rejects_unattested_v4_ecological_artifact():
    from dataclasses import replace
    import pytest

    from lcse_nextgen.eag_ps import digest
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalParticipantIdentityProofBinding, EcologicalProofObligationBinding,
        EcologicalProofReferenceBinding, EcologicalRelationProofArtifact,
    )
    from lcse_nextgen.locality import ProofKind, ScopeExpansionDelta
    from lcse_nextgen.proof_certificate_v2 import build_p_id_identity_certificate_v2
    from lcse_nextgen.proof_replay_bundle import (
        ProofReplayInputBundle, ProofReplayInputBundleBuilder,
    )
    from lcse_nextgen.proof_target_contract import HMACProofTargetContractAuthority
    from lcse_nextgen.proof_revalidation import build_proof_revalidation_plan
    from lcse_nextgen.rule_store import RuleStoreSnapshot
    from test_ps_identity import h

    scope, source_evidence, _resolver, _identity_contract, _contract_verifier, _ = (
        _evidence_backed_fixture()
    )
    evidence_snapshot = EvidenceStoreSnapshot(
        claims=source_evidence.claims,
        records=source_evidence.records,
        verification_receipts=source_evidence.verification_receipts,
        snapshot_digest=source_evidence.snapshot_digest,
        created_at=NOW.isoformat(),
        tenant_ref=source_evidence.tenant_ref,
        revocation_receipts=source_evidence.revocation_receipts,
    )
    rule_snapshot = RuleStoreSnapshot(
        rules=(),
        snapshot_digest=digest({
            "rules": [], "publication_receipts": [], "tenant_ref": scope.tenant_ref,
        }),
        created_at=NOW.isoformat(),
        publication_receipts=(),
        tenant_ref=scope.tenant_ref,
    )
    participants = ("object:a", "object:b")
    participant_bindings = []
    proof_reference_bindings = []
    for index, participant in enumerate(participants, start=1):
        receipt_digest = str(index) * 64
        contract_digest = str(index + 2) * 64
        certificate_digest = str(index + 4) * 64
        identity_scope_digest = str(index + 6) * 64
        participant_bindings.append(EcologicalParticipantIdentityProofBinding(
            participant_ref=participant,
            proof_ref="proof:p-id:" + receipt_digest,
            receipt_ref="p-id-receipt-sha256:" + receipt_digest,
            identity_contract_ref="ps-identity-contract-sha256:" + contract_digest,
            identity_scope_digest=identity_scope_digest,
            certificate_digest=certificate_digest,
            checker_version="checker:p-id:1",
            candidate_language_digest="9" * 64 if index == 1 else "a" * 64,
            candidate_language_complete="true",
        ))
        proof_reference_bindings.append(EcologicalProofReferenceBinding(
            proof_ref="proof:p-id:" + receipt_digest,
            source_kind="P_ID_RECEIPT",
            participant_ref=participant,
            source_scope_digest=identity_scope_digest,
            source_certificate_digest=certificate_digest,
            source_contract_ref="ps-identity-contract-sha256:" + contract_digest,
            source_receipt_ref="p-id-receipt-sha256:" + receipt_digest,
            certificate_node_ref="proof-node:relation-p-id:" + str(index),
            rule_ref="rule:ecological-p-id-reference",
            rule_version="1.0.0",
            rule_digest="a" * 64,
            expected_output_digest="b" * 64,
        ))
    participant_bindings = tuple(participant_bindings)
    proof_reference_bindings = tuple(sorted(
        proof_reference_bindings, key=lambda item: item.proof_ref,
    ))
    obligation = EcologicalProofObligationBinding(
        obligation_kind="SOURCE_CORE_PRESERVED",
        certificate_node_refs=("proof-node:relation-obligation:source-core",),
        rule_refs=("rule:ecological-source-core",),
        rule_versions=("1.0.0",),
        rule_digests=("c" * 64,),
        required_proof_refs=(),
        expected_effect="ECOLOGICAL_OBLIGATION:SOURCE_CORE_PRESERVED:PROVEN",
        expected_output_digests=("d" * 64,),
    )
    identity_certificate = build_p_id_identity_certificate_v2(
        proof_ref="proof:bundle-root",
        identity_proof_ref="proof:p-id:" + "9" * 64,
        scope_digest=scope.to_local_scope().scope_digest,
        claim_ref=scope.claim_ref,
        evidence_refs=("evidence:a",),
        target_structure_ref=scope.target_ref,
        identity_contract_ref="ps-identity-contract-sha256:" + "8" * 64,
        receipt_ref="p-id-receipt-sha256:" + "9" * 64,
        certificate_ref="ps-certificate-sha256:" + "7" * 64,
        certificate_digest="7" * 64,
        projection_digest="6" * 64,
        source_evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
        scope_evidence_snapshot_digest=scope.evidence_domain.snapshot_digest,
        rule_snapshot_ref=scope.rule_snapshot_ref,
        rule_snapshot_digest=dict(scope.parameter_digests)["rule_snapshot"],
        candidate_language_digest="5" * 64,
        checker_version="checker:p-id:bundle",
        created_at=NOW.isoformat(),
    )
    artifact = EcologicalRelationProofArtifact(
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        relation_ref="relation:environment-derivation:v6-roundtrip",
        relation_kind=__import__(
            "lcse_nextgen.relation_semantics", fromlist=["EcologicalRelationKind"],
        ).EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=participants,
        relation_constraint_basis_digest="e" * 64,
        proof_target_assignment_digest="f" * 64,
        proof_obligation_kinds=("SOURCE_CORE_PRESERVED",),
        required_proof_refs=(),
        scope_basis_digest=scope.relation_basis_digest,
        evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
        rule_snapshot_digest=rule_snapshot.snapshot_digest,
        certificate_digest=identity_certificate.certificate_digest,
        obligation_bindings=(obligation,),
        participant_identity_bindings=participant_bindings,
        proof_reference_bindings=proof_reference_bindings,
        scope_snapshot_digest="",
        schema_version="lcse-ecological-relation-proof/4",
    )
    artifact = replace(artifact, artifact_ref=artifact.expected_artifact_ref)
    assert artifact.validate() == ()

    authority = HMACProofTargetContractAuthority(
        b"proof-replay-v6-ecological-target-contract-key",
        "issuer:proof-replay-v6-ecological",
    )
    target_contract = authority.sign(
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        target_ref=scope.target_ref,
        semantic_version=scope.semantic_domain.semantic_version,
        expected_structure_ref="structure:ecological-relation",
        expected_effect="ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN",
        expected_assignment_digest="1" * 64,
        relation_constraint_assignment_digest=artifact.proof_target_assignment_digest,
        ecological_relation_artifact_digest=artifact.content_digest,
        required_assumption_refs=(),
        required_proof_refs=(),
        required_identity_target_refs=participants,
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    params = tuple(sorted(
        (key, h(target_contract.contract_ref) if key == "target_contract" else value)
        for key, value in scope.parameter_digests
    ))
    old_snapshot = scope
    target_contract_snapshot = replace(
        old_snapshot,
        target_contract_ref=target_contract.contract_ref,
        parameter_digests=params,
    )
    assert target_contract_snapshot.relation_basis_digest == artifact.scope_basis_digest
    new_snapshot = replace(
        target_contract_snapshot,
        assumptions=tuple(sorted((*old_snapshot.assumptions, "assumption:bundle-v6-replay"))),
    )
    assert new_snapshot.relation_basis_digest != artifact.scope_basis_digest
    old_scope = old_snapshot.to_local_scope()
    new_scope = new_snapshot.to_local_scope()
    proof = LocalProofRecord(
        proof_ref=identity_certificate.proof_ref,
        scope=old_scope,
        proof_kind=ProofKind.INSTANCE,
        dependency_refs=(),
        evidence_refs=identity_certificate.evidence_refs,
        assumption_refs=identity_certificate.assumption_refs,
        certificate_digest=identity_certificate.certificate_digest,
        checker_version="checker:proof-replay-v6",
        instance_ref=scope.target_ref,
    )
    plan = build_proof_revalidation_plan(
        (proof,), ScopeExpansionDelta(
            new_scope, changed_assumption_refs=("assumption:bundle-v6-replay",),
        ),
        now=NOW, force_revalidate_refs=(proof.proof_ref,),
    )
    task = plan.tasks[0]

    class EvidenceStore:
        def snapshot_for_claims(self, *_args, **_kwargs):
            return evidence_snapshot

    class RuleStore:
        def snapshot(self):
            return rule_snapshot
        def get_rule_with_receipt(self, *_args, **_kwargs):
            raise AssertionError("P_ID-only root certificate must not resolve finite rules")

    class ScopeProvider:
        snapshots = {
            "open-domain-scope-sha256:" + old_snapshot.scope_digest: old_snapshot,
            "open-domain-scope-sha256:" + new_snapshot.scope_digest: new_snapshot,
        }
        def get_scope_snapshot_by_ref(self, ref):
            return self.snapshots.get(ref)

    class TargetContractStore:
        def get(self, ref):
            return target_contract if ref == target_contract.contract_ref else None

    class EcologicalArtifactStore:
        def get_by_digest(self, ref):
            return artifact if ref == artifact.content_digest else None

    class RuleExpressionProvider:
        def resolve(self, *_args, **_kwargs):
            raise AssertionError("P_ID-only root certificate must not resolve expressions")

    builder = ProofReplayInputBundleBuilder(
        evidence_store=EvidenceStore(),
        rule_store=RuleStore(),
        rule_expression_provider=RuleExpressionProvider(),
        target_contract_store=TargetContractStore(),
        scope_snapshot_provider=ScopeProvider(),
        ecological_relation_artifact_store=EcologicalArtifactStore(),
        trust_profile_ref="checker-trust-profile:ecological-v4-v6-test",
        clock=lambda: NOW,
    )
    # The fixture deliberately has no real participant receipts or source
    # attestations and its scope has no matching ecological relation constraint.
    # A V4 artifact must therefore never be made to look replayable by stubbing
    # the bundle's semantic validator.
    with pytest.raises(ValueError, match="PROOF_REPLAY_BUNDLE_INVALID\\|") as exc:
        builder.build(plan, task, proof, identity_certificate)
    assert (
        "PROOF_REPLAY_BUNDLE_PROOF_REFERENCE_DIRECT_BINDINGS_MISMATCH" in str(exc.value)
        or "PROOF_REPLAY_BUNDLE_ECOLOGICAL_TARGET_BINDING_ORPHANED" in str(exc.value)
        or "PROOF_REPLAY_BUNDLE_PROOF_REFERENCE_ATTESTATIONS_ORPHANED" in str(exc.value)
    )


def test_isolated_worker_parses_pinned_hmac_and_ed25519_source_replay_authorities():
    import base64
    from cryptography.hazmat.primitives import serialization
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile
    from lcse_nextgen.proof_revalidation import (
        Ed25519ProofRevalidationSigner, HMACProofRevalidationVerifier,
        ProofRevalidationStatus,
    )
    from test_proof_revalidation import invalidated_plan

    historical, _plan, task = invalidated_plan()
    profile = object.__new__(HMACReferenceTrustProfile)
    hmac_key = b"proof-revalidation-hmac-authority-key-32-bytes"
    hmac_config = {
        "signer_id": "signer:source-replay-hmac",
        "checker_ref": "checker:source-replay",
        "checker_version": "source-checker:1",
        "key_b64": base64.b64encode(hmac_key).decode("ascii"),
    }
    legacy_hmac_verifier = profile._parse_proof_revalidation_verifier(hmac_config)
    assert profile._proof_revalidation_checker_version == "source-checker:1"
    hmac_verifier = profile._parse_proof_revalidation_verifier({
        **hmac_config, "algorithm": "HMAC_SHA256",
    })
    hmac_signer = HMACProofRevalidationVerifier(
        hmac_key, hmac_config["signer_id"], checker_ref=hmac_config["checker_ref"],
    )
    hmac_receipt = hmac_signer.sign(
        task, status=ProofRevalidationStatus.PASS,
        checker_version="source-checker:1",
        issued_at=NOW.isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest=historical.certificate_digest,
        dependency_refs=historical.dependency_refs,
        evidence_refs=historical.evidence_refs,
        assumption_refs=historical.assumption_refs,
        checker_ref=hmac_config["checker_ref"],
        input_bundle_digest="a" * 64,
    )
    assert legacy_hmac_verifier.verify(
        hmac_receipt, task, historical, _plan.new_scope, now=NOW,
    ) is True
    assert hmac_verifier.verify(
        hmac_receipt, task, historical, _plan.new_scope, now=NOW,
    ) is True

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    ed25519_config = {
        "algorithm": "ED25519",
        "signer_id": "signer:source-replay-ed25519",
        "checker_ref": "checker:source-replay",
        "checker_version": "source-checker:1",
        "public_key_b64": base64.b64encode(public_key).decode("ascii"),
    }
    ed25519_verifier = profile._parse_proof_revalidation_verifier(ed25519_config)
    assert profile._proof_revalidation_checker_version == "source-checker:1"
    ed25519_signer = Ed25519ProofRevalidationSigner(
        private_key, ed25519_config["signer_id"],
        checker_ref=ed25519_config["checker_ref"],
    )
    ed25519_receipt = ed25519_signer.sign(
        task, status=ProofRevalidationStatus.PASS,
        checker_version="source-checker:1",
        issued_at=NOW.isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
        certificate_digest=historical.certificate_digest,
        dependency_refs=historical.dependency_refs,
        evidence_refs=historical.evidence_refs,
        assumption_refs=historical.assumption_refs,
        checker_ref=ed25519_config["checker_ref"],
        input_bundle_digest="b" * 64,
    )
    assert ed25519_verifier.verify(
        ed25519_receipt, task, historical, _plan.new_scope, now=NOW,
    ) is True

    forged = replace(
        ed25519_receipt,
        signature="0" * len(ed25519_receipt.signature),
    )
    assert ed25519_verifier.verify(
        forged, task, historical, _plan.new_scope, now=NOW,
    ) is False


def _run_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding(
    tmp_path, integration_callback=None, *, include_claim_predicate_binding=False,
    include_environment_parameter_binding=False, include_r02_relation_profile=False,
):
    from lcse_nextgen.open_domain_scope import SemanticBinding
    from test_ps_identity import (
        MemoryIdentityStore, SnapshotPSReductionProjector, make_service,
    )
    from lcse_nextgen.ps_identity_sources import (
        EvidenceBackedPSReductionSourceResolver,
        InMemoryPSIdentityTargetContractStore,
    )

    if include_r02_relation_profile and not include_environment_parameter_binding:
        raise ValueError("R02 relation profile requires the typed environment-parameter fixture")
    r02_relation_ref = (
        "relation:environment-evolution:two-pid-artifact"
        if include_r02_relation_profile else ""
    )
    isolated_tenant_ref = "tenant:two-pid-v6-" + digest(str(tmp_path))[:12]
    scope, evidence_snapshot, source_resolver, identity_contract, _contract_verifier, contract_signer = (
        _evidence_backed_fixture(tenant_ref=isolated_tenant_ref)
    )
    if include_claim_predicate_binding:
        # The real OpenDomain application request must use a predicate that
        # is explicitly declared in the same frozen semantic domain as its
        # claim. Add the fixture's actual claim predicate before issuing P_id
        # contracts/receipts so identity scope and source attestations remain
        # consistently bound to the expanded semantic snapshot.
        semantic_bindings = tuple(sorted(
            (
                *scope.semantic_domain.bindings,
                SemanticBinding(
                    "active", "PREDICATE", "v1", digest({"predicate": "active"}),
                ),
                SemanticBinding(
                    "predicate:delegated-agency-boundary",
                    "PREDICATE",
                    "v1",
                    digest({"predicate": "delegated-agency-boundary"}),
                ),
            ),
            key=lambda item: item.semantic_ref,
        ))
        scope = replace(
            scope,
            semantic_domain=replace(
                scope.semantic_domain, bindings=semantic_bindings,
            ),
        )

    from lcse_nextgen.evidence_store import EvidenceStoreSnapshot
    from lcse_nextgen.open_domain_scope import EvidenceDomainSnapshot
    bundle_evidence_snapshot = EvidenceStoreSnapshot(
        claims=evidence_snapshot.claims,
        records=evidence_snapshot.records,
        verification_receipts=evidence_snapshot.verification_receipts,
        snapshot_digest=evidence_snapshot.snapshot_digest,
        created_at=NOW.isoformat(),
        tenant_ref=evidence_snapshot.tenant_ref,
        revocation_receipts=evidence_snapshot.revocation_receipts,
    )
    scope = replace(
        scope,
        evidence_domain=EvidenceDomainSnapshot.from_evidence_store_snapshot(
            bundle_evidence_snapshot,
            claim_ids=scope.claim_refs,
            scope_id=scope.scope_id,
        ),
    )
    participants = ("object:a", "object:b")
    relation_ref = "relation:environment-derivation:two-p-id-artifact"
    baseline_scope = None
    environment_parameter_ref = ""
    baseline_environment_value_digest = ""
    expanded_environment_value_digest = ""
    if include_environment_parameter_binding:
        # The source identity is issued in a frozen pre-expansion scope;
        # expanded participants are issued in a distinct scope whose typed
        # environment constraint has a different value. The relation binding
        # exists only in the expanded scope and never feeds its own proof.
        environment_parameter_ref = "parameter:environment:delegated-agency"
        baseline_environment_value_digest = digest({
            "parameter_ref": environment_parameter_ref,
            "environment_state": "baseline",
            "scope_id": scope.scope_id,
        })
        expanded_environment_value_digest = digest({
            "parameter_ref": environment_parameter_ref,
            "environment_state": "expanded",
            "scope_id": scope.scope_id,
            "participant_refs": list(participants),
        })
        baseline_semantic_bindings = tuple(sorted((
            *scope.semantic_domain.bindings,
            SemanticBinding(
                environment_parameter_ref, "CONSTRAINT", "v1",
                baseline_environment_value_digest,
            ),
        ), key=lambda item: item.semantic_ref))
        expanded_semantic_bindings = tuple(sorted((
            *scope.semantic_domain.bindings,
            SemanticBinding(
                environment_parameter_ref, "CONSTRAINT", "v1",
                expanded_environment_value_digest,
            ),
            SemanticBinding(
                relation_ref, "RELATION", "v1", digest({"relation": relation_ref}),
            ),
            *(
                (SemanticBinding(
                    r02_relation_ref, "RELATION", "v1",
                    digest({"relation": r02_relation_ref}),
                ),)
                if include_r02_relation_profile else ()
            ),
        ), key=lambda item: item.semantic_ref))
        baseline_scope = replace(
            scope,
            semantic_domain=replace(
                scope.semantic_domain, bindings=baseline_semantic_bindings,
            ),
            identity_lock_required=True,
            identity_target_refs=("object:a",),
        )
        scope = replace(
            scope,
            semantic_domain=replace(
                scope.semantic_domain, bindings=expanded_semantic_bindings,
            ),
            identity_lock_required=True,
            identity_target_refs=participants,
        )
        assert baseline_scope.validate() == ()
    else:
        semantic_bindings = tuple(sorted(
            (*scope.semantic_domain.bindings, SemanticBinding(
                relation_ref, "RELATION", "v1", digest({"relation": relation_ref}),
            )),
            key=lambda item: item.semantic_ref,
        ))
        scope = replace(
            scope,
            semantic_domain=replace(scope.semantic_domain, bindings=semantic_bindings),
            identity_lock_required=True,
            identity_target_refs=participants,
        )
        baseline_scope = scope
    assert scope.validate() == ()

    from dataclasses import asdict
    from lcse_nextgen.finite_rule_v2 import (
        FiniteRuleExpressionV2, FiniteRuleInputSlotV2, FiniteRuleOutputBindingV2,
        FiniteRuleExpressionV3, finite_rule_v2_digest, finite_rule_v3_digest,
    )
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationKind, ecological_relation_proof_obligation_kinds,
    )
    from lcse_nextgen.ecological_relation_replay import (
        build_ecological_relation_obligation_expression_v3,
        build_ecological_relation_root_expression_v3,
        build_ecological_relation_root_expression_v4,
    )
    from lcse_nextgen.rules import (
        HMACRuleAuthorityVerifier, RuleConflictPolicy, RuleLevel, RuleRecord,
        RuleStatus, _rule_body, rule_record_digest, rule_ref_for_record,
    )
    from lcse_nextgen.rule_store import RuleStoreSnapshot

    rule_authority_key = b"two-pid-v6-rule-authority-key-at-least-32-bytes"
    rule_authority_id = "authority:two-pid-v6-rule-publication"
    rule_authority = HMACRuleAuthorityVerifier(rule_authority_key, rule_authority_id)
    extra_source_root_rule_refs = (
        tuple("rule:source-proof:root:" + letter for letter in "DEFGHIJKLM")
        if include_environment_parameter_binding else ()
    )
    rule_refs = (
        "rule:lcse.ecological.proof_reference.p_id",
        "rule:lcse.ecological.proof_reference.local",
        "rule:lcse.ecological.participants.have_p_id",
        "rule:lcse.ecological.environment_derivation.source_core_preserved",
        "rule:lcse.ecological.environment_derivation.relation_conclusion",
        "rule:source-proof:root",
        "rule:source-proof:root:A",
        "rule:source-proof:root:B",
        "rule:source-proof:root:C",
        *extra_source_root_rule_refs,
    )
    r01_obligation_kinds = tuple(sorted(
        ecological_relation_proof_obligation_kinds(
            EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        )
    ))
    r01_root_rule_ref = "rule:lcse.ecological.environment_derivation.r01.root"
    r01_obligation_rule_refs = {
        kind: "rule:lcse.ecological.environment_derivation.r01.obligation." + kind.lower()
        for kind in r01_obligation_kinds
    }
    r01_witness_obligation_kinds = {
        "PARTICIPANT_IDENTITY_INDEPENDENCE",
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID",
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
        "SOURCE_CORE_PRESERVED",
        "SOURCE_NON_ALIENATION",
        "TARGETS_INDEPENDENT",
    }
    r01_schema8_obligation_rule_refs = {
        kind: "rule:lcse.ecological.environment_derivation.r01.schema8.obligation." + kind.lower()
        for kind in r01_obligation_kinds
    }
    r01_schema8_root_rule_ref = "rule:lcse.ecological.environment_derivation.r01.schema8.root"
    r02_obligation_kinds = (
        tuple(sorted(ecological_relation_proof_obligation_kinds(
            EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        )))
        if include_r02_relation_profile else ()
    )
    r02_obligation_rule_refs = {
        kind: "rule:lcse.ecological.environment_evolution.r02.obligation." + kind.lower()
        for kind in r02_obligation_kinds
    }
    r02_root_rule_ref = (
        "rule:lcse.ecological.environment_evolution.r02.root"
        if include_r02_relation_profile else ""
    )
    r02_local_source_root_rule_refs = ({
        "SOURCE_CORE_BREAKAGE":
            "rule:lcse.ecological.environment_evolution.r02.local_source.source_core_breakage",
        "SOURCE_CATEGORICAL_ALIENATION":
            "rule:lcse.ecological.environment_evolution.r02.local_source.source_categorical_alienation",
    } if include_r02_relation_profile else {})
    rule_refs = tuple(sorted(set((
        *rule_refs, *r01_obligation_rule_refs.values(), r01_root_rule_ref,
        *r01_schema8_obligation_rule_refs.values(), r01_schema8_root_rule_ref,
        *r02_obligation_rule_refs.values(),
        *r02_local_source_root_rule_refs.values(),
        *((r02_root_rule_ref,) if r02_root_rule_ref else ()),
    ))))
    source_root_specs = {
        "A": {
            "proof_ref": "proof:two-p-id-source:A",
            "dependencies": ("proof:two-p-id-source:B",),
            # The source-A rule slots must follow the canonical child-node
            # order emitted by _build_local_source.
            "input_effects": (
                "ECOLOGICAL_PROOF_REFERENCE:LOCAL_PROOF_CERTIFICATE",
                "ECOLOGICAL_PROOF_REFERENCE:P_ID_RECEIPT",
            ),
        },
        "B": {
            "proof_ref": "proof:two-p-id-source:B",
            "dependencies": ("proof:two-p-id-source:C",),
            "input_effects": (
                "ECOLOGICAL_PROOF_REFERENCE:LOCAL_PROOF_CERTIFICATE",
            ),
        },
        "C": {
            "proof_ref": "proof:two-p-id-source:C",
            "dependencies": (),
            "input_effects": (),
        },
    }
    if include_environment_parameter_binding:
        source_root_specs["A"].update({
            "semantic_role": "R01_SOURCE_CORE_PRESERVATION",
            "subject_ref": "object:a",
        })
        source_root_specs["B"].update({
            "semantic_role": "R01_SOURCE_NON_ALIENATION",
            "subject_ref": "object:a",
        })
        source_root_specs["C"].update({
            "semantic_role": "R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING",
            "subject_ref": scope.scope_id,
        })
        for letter, semantic_role, subject_ref in (
            ("D", "R01_PARTICIPANT_IDENTITY_INDEPENDENCE", "object:a"),
            ("E", "R01_PARTICIPANT_IDENTITY_INDEPENDENCE", "object:b"),
            ("F", "R01_TARGET_IDENTITY_INDEPENDENCE", "object:a"),
            ("G", "R01_TARGET_IDENTITY_INDEPENDENCE", "object:b"),
        ):
            source_root_specs[letter] = {
                "proof_ref": "proof:two-p-id-source:" + letter,
                "dependencies": (),
                "input_effects": (),
                "semantic_role": semantic_role,
                "subject_ref": subject_ref,
            }
        source_root_specs.update({
            "H": {
                "proof_ref": "proof:rsn:element:derived:delegated-agency",
                "dependencies": (),
                "input_effects": (),
                "semantic_role": "R01_RSN_ELEMENT_ESTABLISHMENT",
                "subject_ref": "constraint:r01:element:delegated-agency",
                "semantic_fact_kind": "R01_RSN_ELEMENT",
                "semantic_fact_ref": "constraint:r01:element:delegated-agency",
            },
            "I": {
                "proof_ref": "proof:00-rsn:element:minimal:delegated-agency",
                "dependencies": (),
                "input_effects": (),
                "semantic_role": "R01_RSN_ELEMENT_DENIAL_COLLAPSE",
                "subject_ref": "constraint:r01:element:delegated-agency",
                "semantic_fact_kind": "R01_ELEMENT_DENIAL_COLLAPSE",
                "semantic_fact_ref": "proof:counterfactual-denial:v6-element",
            },
            "J": {
                "proof_ref": "proof:rsn:element:non-substitutable:delegated-agency",
                "dependencies": (),
                "input_effects": (),
                "semantic_role": "R01_RSN_ELEMENT_NON_SUBSTITUTION",
                "subject_ref": "constraint:r01:element:delegated-agency",
                "semantic_fact_kind": "R01_CANDIDATE_LANGUAGE_NON_SUBSTITUTION",
                "semantic_fact_ref": "candidate-language:r01:delegated-agency",
            },
            "K": {
                "proof_ref": "proof:environment-parameter:v6-element-replay",
                "dependencies": (),
                "input_effects": (),
                "semantic_role": "R01_ENVIRONMENT_PARAMETER_ANCHOR",
                "subject_ref": "parameter:environment:delegated-agency",
                "semantic_fact_kind": "R01_ENVIRONMENT_PARAMETER_BOUNDARY",
                "semantic_fact_ref": "parameter:environment:delegated-agency",
            },
            "L": {
                "proof_ref": "proof:r01:source-non-alienation:object-a",
                "dependencies": (),
                "input_effects": (),
                "semantic_role": "R01_SOURCE_NON_ALIENATION",
                "subject_ref": "object:a",
                "semantic_fact_kind": "R01_SOURCE_NON_ALIENATION",
                "semantic_fact_ref": "p-id-projection:object:a:baseline-to-expanded",
            },
            "M": {
                "proof_ref": "proof:r01:scope-evidence-rule-parameter-binding",
                "dependencies": (),
                "input_effects": (),
                "semantic_role": "R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING",
                "subject_ref": scope.scope_id,
                "semantic_fact_kind": "R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING",
                "semantic_fact_ref": scope.scope_id,
            },
        })

    # Source-task certificates need evidence that actually supports each
    # root output. Reusing the participant P_id claim evidence here would
    # make the generic checker accept a proof whose evidence says something
    # else. Add separately signed, content-addressed local-proof facts before
    # issuing the participant P_id receipts, so every receipt binds the same
    # complete frozen evidence snapshot.
    from lcse_nextgen.evidence import EvidenceRecord, EvidenceVerification
    from lcse_nextgen.open_domain_scope import EvidenceDomainSnapshot
    source_proof_evidence_refs = {}
    source_proof_records = []
    source_proof_receipts = []
    for letter, spec in source_root_specs.items():
        proof_ref = spec["proof_ref"]
        output_assignment = {
            "proof_ref": proof_ref,
            "dependency_refs_digest": digest(list(spec["dependencies"])),
        }
        if spec.get("semantic_role"):
            output_assignment["semantic_role"] = spec["semantic_role"]
            output_assignment["subject_ref"] = spec["subject_ref"]
        if spec.get("semantic_fact_kind"):
            output_assignment["semantic_fact_kind"] = spec["semantic_fact_kind"]
            output_assignment["semantic_fact_ref"] = spec["semantic_fact_ref"]
        output = {
            "structure_ref": "structure:" + proof_ref.removeprefix("proof:").replace(":", "-"),
            "assignment": output_assignment,
            "effect": "LOCAL_PROOF:PROVEN",
        }
        evidence_ref = "evidence:local-proof-source:" + letter.lower()
        source_proof_evidence_refs[letter] = evidence_ref
        claim = next(item for item in evidence_snapshot.claims if item.claim_id == scope.claim_ref)
        payload = {
            "claim_id": claim.claim_id,
            "tenant_ref": scope.tenant_ref,
            "scope_id": scope.scope_id,
            "semantics_version": claim.semantics_version,
            "subject_ref": claim.subject_ref,
            "predicate_ref": claim.predicate_ref,
            "object_ref": claim.object_ref,
            "lcse_fact": output,
        }
        record = EvidenceRecord(
            evidence_id=evidence_ref,
            claim_id=claim.claim_id,
            polarity="SUPPORTS",
            source_ref="source:" + evidence_ref,
            source_family="family:" + evidence_ref,
            scope_id=scope.scope_id,
            observed_at=(NOW - timedelta(minutes=5)).isoformat(),
            payload=payload,
            payload_digest=digest(payload),
            verification=EvidenceVerification.VERIFIED,
            valid_until=(NOW + timedelta(hours=1)).isoformat(),
        )
        receipt = source_resolver.evidence_verifier.sign(
            record,
            verified_at=(NOW - timedelta(minutes=4)).isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
        )
        source_proof_records.append(record)
        source_proof_receipts.append(receipt)

    all_records = tuple(sorted(
        (*evidence_snapshot.records, *source_proof_records),
        key=lambda item: item.evidence_id,
    ))
    all_receipts = tuple(sorted(
        (*evidence_snapshot.verification_receipts, *source_proof_receipts),
        key=lambda item: item.evidence_id,
    ))
    snapshot_candidate = EvidenceStoreSnapshot(
        claims=evidence_snapshot.claims,
        records=all_records,
        verification_receipts=all_receipts,
        snapshot_digest="",
        created_at=NOW.isoformat(),
        tenant_ref=evidence_snapshot.tenant_ref,
        revocation_receipts=evidence_snapshot.revocation_receipts,
    )
    bundle_evidence_snapshot = replace(
        snapshot_candidate,
        snapshot_digest=snapshot_candidate.computed_digest(),
    )
    assert bundle_evidence_snapshot.validate() == ()
    evidence_snapshot = SimpleNamespace(
        claims=bundle_evidence_snapshot.claims,
        records=bundle_evidence_snapshot.records,
        verification_receipts=bundle_evidence_snapshot.verification_receipts,
        revocation_receipts=bundle_evidence_snapshot.revocation_receipts,
        snapshot_digest=bundle_evidence_snapshot.snapshot_digest,
        tenant_ref=bundle_evidence_snapshot.tenant_ref,
    )
    scope = replace(
        scope,
        evidence_domain=EvidenceDomainSnapshot.from_evidence_store_snapshot(
            bundle_evidence_snapshot,
            claim_ids=scope.claim_refs,
            scope_id=scope.scope_id,
        ),
    )
    if include_environment_parameter_binding:
        baseline_scope = replace(
            baseline_scope,
            evidence_domain=EvidenceDomainSnapshot.from_evidence_store_snapshot(
                bundle_evidence_snapshot,
                claim_ids=baseline_scope.claim_refs,
                scope_id=baseline_scope.scope_id,
            ),
        )
        assert baseline_scope.validate() == ()
    assert scope.validate() == ()

    source_root_rule_refs = {
        letter: "rule:source-proof:root:" + letter
        for letter in source_root_specs
    }
    source_root_expressions = {}
    for letter, spec in source_root_specs.items():
        proof_ref = spec["proof_ref"]
        output_assignment = {
            "proof_ref": proof_ref,
            "dependency_refs_digest": digest(list(spec["dependencies"])),
        }
        if spec.get("semantic_role"):
            output_assignment["semantic_role"] = spec["semantic_role"]
            output_assignment["subject_ref"] = spec["subject_ref"]
        if spec.get("semantic_fact_kind"):
            output_assignment["semantic_fact_kind"] = spec["semantic_fact_kind"]
            output_assignment["semantic_fact_ref"] = spec["semantic_fact_ref"]
        output = {
            "structure_ref": "structure:" + proof_ref.removeprefix("proof:").replace(":", "-"),
            "assignment": output_assignment,
            "effect": "LOCAL_PROOF:PROVEN",
        }
        input_slots = tuple(
            FiniteRuleInputSlotV2(
                "slot:source-proof-dependency:" + str(index),
                effect,
                "structure:proof-reference",
            )
            for index, effect in enumerate(spec["input_effects"])
        )
        assignment_fields = tuple(sorted(output["assignment"].items()))
        source_root_expressions[source_root_rule_refs[letter]] = FiniteRuleExpressionV2(
            "finite-rule/2",
            input_slots,
            tuple((field, (value,)) for field, value in assignment_fields),
            {"op": "const", "value": output["structure_ref"]},
            tuple(
                FiniteRuleOutputBindingV2(field, {"op": "const", "value": value})
                for field, value in assignment_fields
            ),
            {
                "op": "eq",
                "field": assignment_fields[0][0],
                "value": assignment_fields[0][1],
            },
            output["effect"],
        )
    r01_obligation_expressions = {
        rule_ref: build_ecological_relation_obligation_expression_v3(
            obligation_kind=kind,
            witness_assignment={},
            frame_from_first_input=True,
        )
        for kind, rule_ref in r01_obligation_rule_refs.items()
    }
    r01_root_expression = build_ecological_relation_root_expression_v3()
    r01_schema8_obligation_expressions = {
        rule_ref: build_ecological_relation_obligation_expression_v3(
            obligation_kind=kind,
            witness_assignment={},
            frame_from_first_input=True,
            include_witness_manifest=True,
            witness_subject_from_first_input=kind in r01_witness_obligation_kinds,
        )
        for kind, rule_ref in r01_schema8_obligation_rule_refs.items()
    }
    r01_schema8_root_expression = build_ecological_relation_root_expression_v3(
        include_witness_manifest=True,
    )
    r02_obligation_expressions = {
        rule_ref: build_ecological_relation_obligation_expression_v3(
            obligation_kind=kind,
            witness_assignment={},
            frame_from_first_input=True,
            include_witness_manifest=True,
            witness_subject_from_first_input=True,
            include_semantic_binding_digest=True,
            include_environment_derivation_binding=False,
            input_slot_overrides=(
                {
                    0: {
                        "required_proof_reference_source_kinds": ("P_ID_RECEIPT",),
                        "required_structure_refs": ("structure:proof-reference",),
                        "optional": False,
                    },
                    1: {
                        "required_effects": ("P_ID_COUNTERFACTUAL_DENIAL_PROVEN",),
                        "required_proof_reference_source_kinds": (),
                        "required_structure_refs": ("structure:object:a",),
                        "optional": False,
                    },
                }
                if kind == "SOURCE_CORE_BREAKAGE" else None
            ),
        )
        for kind, rule_ref in r02_obligation_rule_refs.items()
    }
    r02_local_source_root_assignments = {
        "SOURCE_CORE_BREAKAGE": {
            "proof_ref": "proof:two-pid-r02:source-core-breakage",
            "dependency_refs_digest": digest([]),
            "semantic_role": "R02_SOURCE_CORE_BREAKAGE",
            "semantic_fact_kind": "R02_SOURCE_CORE_BREAKAGE",
            "semantic_fact_ref": "relation:environment-evolution:two-pid-artifact",
        },
        "SOURCE_CATEGORICAL_ALIENATION": {
            "proof_ref": "proof:two-pid-r02:source-category-alienation",
            "dependency_refs_digest": digest([
                "proof:two-pid-r02:source-core-breakage",
            ]),
            "semantic_role": "R02_SOURCE_CATEGORICAL_ALIENATION",
            "semantic_fact_kind": "R02_SOURCE_CATEGORICAL_ALIENATION",
            "semantic_fact_ref": "relation:environment-evolution:two-pid-artifact",
        },
    }
    r02_local_source_root_input_bindings = {
        "SOURCE_CORE_BREAKAGE": {
            "subject_ref": {
                "slot_ref": "slot:ecological-obligation:000",
                "path": "assignment.participant_ref",
            },
            "semantic_fact_digest": {
                "slot_ref": "slot:ecological-obligation:000",
                "path": "assignment.source_core_breakage_fact_digest",
            },
        },
        "SOURCE_CATEGORICAL_ALIENATION": {
            "subject_ref": {
                "slot_ref": "slot:ecological-obligation:000",
                "path": "assignment.subject_ref",
            },
            "semantic_fact_digest": {
                "slot_ref": "slot:ecological-obligation:000",
                "path": "assignment.source_category_alienation_fact_digest",
            },
        },
    }
    r02_local_source_root_expressions = {
        kind: build_ecological_relation_obligation_expression_v3(
            obligation_kind=kind,
            witness_assignment=r02_local_source_root_assignments[kind],
            witness_input_bindings=r02_local_source_root_input_bindings[kind],
            frame_from_first_input=True,
            include_witness_manifest=True,
            witness_subject_from_first_input=True,
            include_semantic_binding_digest=True,
            include_environment_derivation_binding=False,
            output_effect="LOCAL_PROOF:PROVEN",
            output_structure_ref=(
                "structure:"
                + r02_local_source_root_assignments[kind]["proof_ref"]
                    .removeprefix("proof:").replace(":", "-")
            ),
            input_slot_overrides=(
                {
                    0: {
                        "required_proof_reference_source_kinds": ("P_ID_RECEIPT",),
                        "required_structure_refs": ("structure:proof-reference",),
                        "optional": False,
                    },
                    1: {
                        "required_effects": ("P_ID_COUNTERFACTUAL_DENIAL_PROVEN",),
                        "required_proof_reference_source_kinds": (),
                        "required_structure_refs": ("structure:object:a",),
                        "optional": False,
                    },
                }
                if kind == "SOURCE_CORE_BREAKAGE" else {
                    0: {
                        "required_proof_reference_source_kinds": ("LOCAL_PROOF_CERTIFICATE",),
                        "required_structure_refs": ("structure:proof-reference",),
                        "optional": False,
                    },
                }
            ),
        )
        for kind in r02_local_source_root_rule_refs
    }
    r02_root_expression = (
        build_ecological_relation_root_expression_v4(
            relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
            expected_obligation_kinds=r02_obligation_kinds,
        )
        if include_r02_relation_profile else None
    )
    published_expression_by_rule = {
        **source_root_expressions,
        **r01_obligation_expressions,
        **r01_schema8_obligation_expressions,
        **r02_obligation_expressions,
        **{
            r02_local_source_root_rule_refs[kind]: expression
            for kind, expression in r02_local_source_root_expressions.items()
        },
        r01_root_rule_ref: r01_root_expression,
        r01_schema8_root_rule_ref: r01_schema8_root_expression,
        **({r02_root_rule_ref: r02_root_expression} if r02_root_rule_ref else {}),
    }
    replay_expression = FiniteRuleExpressionV2(
        "finite-rule/2",
        (),
        (("value", (0,)),),
        {"op": "const", "value": "structure:two-pid-v6-rule-fixture"},
        (FiniteRuleOutputBindingV2("value", {"op": "const", "value": 0}),),
        {"op": "gt", "field": "value", "value": -1},
        "ALLOW",
    )
    rule_scope = {
        "tenant": scope.tenant_ref,
        "scope": scope.scope_id,
        "target": scope.target_ref,
        "anchor": scope.anchor_ref,
        "semantic_version": scope.semantic_domain.semantic_version,
    }
    rules = tuple(sorted((
        RuleRecord(
            rule_id=ref.removeprefix("rule:"),
            rule_level=RuleLevel.L3,
            name="two participant V6 replay fixture rule",
            scope=rule_scope,
            issuer="issuer:two-pid-v6-rule",
            role="role:formal-rules",
            approval_ref="approval:two-pid-v6-rule",
            source_ref="source:two-pid-v6-rule",
            source_content_hash=digest({"rule_ref": ref}),
            version="1.0.0",
            effective_at=(NOW - timedelta(hours=1)).isoformat(),
            expires_at="",
            conflict_policy=RuleConflictPolicy.DENY,
            modification_permissions=(),
            evidence_requirements=(),
            status=RuleStatus.ACTIVE,
            formal_expression_ref="expr:two-pid-v6:" + ref.removeprefix("rule:"),
            formal_expression_hash=(
                finite_rule_v3_digest(published_expression_by_rule[ref])
                if isinstance(published_expression_by_rule.get(ref), FiniteRuleExpressionV3)
                else finite_rule_v2_digest(
                    published_expression_by_rule.get(ref, replay_expression)
                )
            ),
            semantic_version=scope.semantic_domain.semantic_version,
            created_at=(NOW - timedelta(hours=2)).isoformat(),
        )
        for ref in rule_refs
    ), key=lambda item: (item.rule_id, item.version)))
    rule_receipts = tuple(
        rule_authority.sign(
            rule, action="PUBLISH",
            issued_at=(NOW - timedelta(minutes=30)).isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
        )
        for rule in rules
    )
    rule_snapshot_body = {
        "rules": [_rule_body(rule) for rule in rules],
        "publication_receipts": [asdict(receipt) for receipt in rule_receipts],
        "tenant_ref": scope.tenant_ref,
    }
    rule_snapshot_digest = digest(rule_snapshot_body)
    rule_snapshot = RuleStoreSnapshot(
        rules=rules,
        snapshot_digest=rule_snapshot_digest,
        created_at=NOW.isoformat(),
        publication_receipts=rule_receipts,
        tenant_ref=scope.tenant_ref,
    )
    assert rule_snapshot.validate() == ()

    class _PublishedExpressionProvider:
        def __init__(self, expressions):
            self.expressions = expressions

        def resolve(self, expression_ref):
            return self.expressions[expression_ref]

    published_expression_provider = _PublishedExpressionProvider({
        "expr:two-pid-v6:" + ref.removeprefix("rule:"): (
            published_expression_by_rule[ref]
            if ref in published_expression_by_rule else replay_expression
        )
        for ref in rule_refs
    })
    rule_digests = {
        rule_ref_for_record(rule): rule_record_digest(rule) for rule in rules
    }
    scope_params = dict(scope.parameter_digests)
    scope_params["rule_snapshot"] = rule_snapshot_digest
    scope = replace(scope, parameter_digests=tuple(sorted(scope_params.items())))
    if include_environment_parameter_binding:
        baseline_scope_params = dict(baseline_scope.parameter_digests)
        baseline_scope_params["rule_snapshot"] = rule_snapshot_digest
        baseline_scope = replace(
            baseline_scope,
            parameter_digests=tuple(sorted(baseline_scope_params.items())),
        )
        assert baseline_scope.validate() == ()
    else:
        baseline_scope = scope
    assert scope.validate() == ()

    contracts = {}
    for participant in participants:
        body = {
            key: value for key, value in identity_contract.body().items()
            if key not in {"issuer_ref", "verifier_id"}
        }
        body.update({
            "tenant_ref": scope.tenant_ref,
            "scope_digest": scope.to_identity_local_scope(participant).scope_digest,
            "target_structure_ref": participant,
            "target_extension": (participant,),
            "rule_snapshot_digest": rule_snapshot_digest,
            "source_evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
            "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
        })
        contract = contract_signer.sign(body)
        assert source_resolver.contract_store.put(contract) is True
        contracts[participant] = contract

    identity_store = MemoryIdentityStore(tenant_ref=scope.tenant_ref)
    identity_service, receipt_verifier = make_service(
        projector=SnapshotPSReductionProjector(source_resolver),
        store=identity_store,
    )
    results = {}
    for participant in participants:
        result = identity_service.reduce(
            scope, evidence_snapshot, target_structure_ref=participant, now=NOW,
        )
        record = identity_store.get(result.receipt_ref)
        assert record is not None and record.validate() == ()
        identity_scope = scope.to_identity_local_scope(participant)
        assert result.scope_digest == identity_scope.scope_digest
        assert record.receipt.scope_digest == identity_scope.scope_digest
        assert contracts[participant].scope_digest == identity_scope.scope_digest
        assert contracts[participant].target_extension == (participant,)
        assert receipt_verifier.verify(
            record.receipt,
            {
                "tenant_ref": scope.tenant_ref,
                "scope_id": scope.scope_id,
                "scope_digest": identity_scope.scope_digest,
                "anchor_ref": identity_scope.anchor_ref,
                "target_structure_ref": participant,
                "identity_contract_ref": contracts[participant].contract_ref,
                "certificate_digest": record.receipt.certificate_digest,
                "semantic_version": scope.semantic_domain.semantic_version,
                "logic_layer_ref": scope.logic_layer_ref,
                "precision_ref": scope.semantic_domain.precision_ref,
                "limiting_standard_ref": scope.limiting_standard_ref,
                "application_range_ref": scope.application_range_ref,
                "time_window_ref": scope.time_window_ref,
                "rank_ref": scope.rank_ref,
                "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
                "rule_snapshot_ref": scope.rule_snapshot_ref,
                "rule_version": scope.rule_version,
                "rule_snapshot_digest": dict(scope.parameter_digests)["rule_snapshot"],
                "checker_version": record.receipt.checker_version,
                "candidate_language_digest": record.receipt.candidate_language_digest,
                "candidate_language_complete": record.receipt.candidate_language_complete,
            },
            now=NOW,
        ) is True
        results[participant] = result

    from lcse_nextgen.ecological_relation_replay import (
        build_ecological_participant_identity_bindings,
    )
    participant_bindings = build_ecological_participant_identity_bindings(
        tuple(results[participant] for participant in participants),
        scope_snapshot=scope,
        participant_refs=participants,
    )
    assert tuple(item.participant_ref for item in participant_bindings) == participants
    assert all(item.validate() == () for item in participant_bindings)

    from lcse_nextgen.ecological_relation_replay import (
        EcologicalProofObligationBinding, EcologicalProofReferenceBinding,
        EcologicalRelationProofArtifact, seal_ecological_relation_proof_artifact,
        build_ecological_relation_root_certificate_v2,
    )
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationKind, ecological_relation_assignment_digest,
    )
    relation_artifact_ref = "relation:environment-derivation:two-p-id-artifact"
    evidence_digest = evidence_snapshot.snapshot_digest
    rule_digests = dict(rule_digests)
    relation_basis = digest({
        "relation_ref": relation_artifact_ref,
        "participants": list(participants),
        "scope_basis": scope.relation_basis_digest,
    })

    local_authority_key = b"two-p-id-v4-local-source-target-contract-key"
    local_authority = HMACProofTargetContractAuthority(
        local_authority_key, "issuer:two-p-id-v4-local-source",
    )
    source_rule_digests = {
        rule_ref: rule_digests[rule_ref]
        for rule_ref in source_root_rule_refs.values()
    }
    local_reference_rule = "rule:lcse.ecological.proof_reference.local"
    local_reference_digest = rule_digests[local_reference_rule]
    if include_environment_parameter_binding:
        baseline_contract_body = {
            key: value for key, value in identity_contract.body().items()
            if key not in {"issuer_ref", "verifier_id"}
        }
        baseline_contract_body.update({
            "tenant_ref": baseline_scope.tenant_ref,
            "scope_digest": baseline_scope.to_identity_local_scope("object:a").scope_digest,
            "target_structure_ref": "object:a",
            "target_extension": ("object:a",),
            "rule_snapshot_digest": rule_snapshot_digest,
            "source_evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
            "scope_evidence_snapshot_digest": baseline_scope.evidence_domain.snapshot_digest,
        })
    else:
        baseline_contract_body = {
            key: value for key, value in contracts["object:a"].body().items()
            if key not in {"issuer_ref", "verifier_id"}
        }
    baseline_contract_body["issued_at"] = (NOW - timedelta(minutes=2)).isoformat()
    baseline_contract_body["expires_at"] = (NOW + timedelta(hours=1)).isoformat()
    baseline_contract = contract_signer.sign(baseline_contract_body)
    baseline_contract_store = InMemoryPSIdentityTargetContractStore(scope.tenant_ref)
    assert baseline_contract_store.put(baseline_contract) is True
    baseline_resolver = EvidenceBackedPSReductionSourceResolver(
        contract_store=baseline_contract_store,
        contract_verifier=_contract_verifier,
        evidence_verifier=source_resolver.evidence_verifier,
        revocation_verifier=source_resolver.revocation_verifier,
    )
    baseline_identity_store = MemoryIdentityStore(tenant_ref=scope.tenant_ref)
    from lcse_nextgen.ps_identity import PSIdentityReductionService
    baseline_identity_service = PSIdentityReductionService(
        projector=SnapshotPSReductionProjector(baseline_resolver),
        signer=identity_service.signer,
        receipt_verifier=receipt_verifier,
        record_store=baseline_identity_store,
        checker_version=identity_service.checker_version,
    )
    baseline_result = baseline_identity_service.reduce(
        baseline_scope, evidence_snapshot, target_structure_ref="object:a", now=NOW,
    )
    assert baseline_result.locked is True, baseline_result.issues
    baseline_record = baseline_identity_store.get(baseline_result.receipt_ref)
    assert baseline_record is not None and baseline_record.validate() == ()
    baseline_receipt = baseline_record.receipt
    baseline_evidence_refs = tuple(baseline_record.certificate_payload["evidence_refs"])
    source_c = _build_local_source(
        scope, "proof:two-p-id-source:C", (), (), local_authority, NOW,
        rule_digests=source_rule_digests,
        claim_ref=scope.claim_ref,
        evidence_refs=(source_proof_evidence_refs["C"],),
        root_rule_ref=source_root_rule_refs["C"],
        semantic_role=source_root_specs["C"].get("semantic_role", ""),
        subject_ref=source_root_specs["C"].get("subject_ref", ""),
    )
    binding_c = _local_source_binding(
        source_c, "proof-node:two-p-id-source-B:child-C",
        rule_digest=local_reference_digest, rule_ref=local_reference_rule,
        semantic_role=source_root_specs["C"].get("semantic_role", ""),
        subject_ref=source_root_specs["C"].get("subject_ref", ""),
    )
    source_b = _build_local_source(
        scope, "proof:two-p-id-source:B",
        (source_c["proof"].proof_ref,), (binding_c,), local_authority, NOW,
        rule_digests=source_rule_digests,
        claim_ref=scope.claim_ref,
        evidence_refs=(source_proof_evidence_refs["B"],),
        root_rule_ref=source_root_rule_refs["B"],
        semantic_role=source_root_specs["B"].get("semantic_role", ""),
        subject_ref=source_root_specs["B"].get("subject_ref", ""),
    )
    binding_b = _local_source_binding(
        source_b, "proof-node:two-p-id-source-A:child-B",
        rule_digest=local_reference_digest, rule_ref=local_reference_rule,
        semantic_role=source_root_specs["B"].get("semantic_role", ""),
        subject_ref=source_root_specs["B"].get("subject_ref", ""),
    )
    baseline_claim = next(
        item for item in bundle_evidence_snapshot.claims
        if item.claim_id == scope.claim_ref
    )

    from lcse_nextgen.proof_certificate_v2 import build_p_id_identity_certificate_v2
    baseline_p_id_certificate = build_p_id_identity_certificate_v2(
        proof_ref="proof:p-id:" + baseline_receipt.receipt_ref.removeprefix(
            "p-id-receipt-sha256:"
        ),
        identity_proof_ref="proof:p-id:" + baseline_receipt.receipt_ref.removeprefix(
            "p-id-receipt-sha256:"
        ),
        scope_digest=baseline_receipt.scope_digest,
        claim_ref=baseline_claim.claim_id,
        evidence_refs=baseline_evidence_refs,
        target_structure_ref=baseline_receipt.target_structure_ref,
        identity_contract_ref=baseline_receipt.identity_contract_ref,
        receipt_ref=baseline_receipt.receipt_ref,
        certificate_ref="ps-certificate-sha256:" + baseline_receipt.certificate_digest,
        certificate_digest=baseline_receipt.certificate_digest,
        projection_digest=baseline_receipt.projection_digest,
        source_evidence_snapshot_digest=baseline_receipt.source_evidence_snapshot_digest,
        scope_evidence_snapshot_digest=baseline_receipt.scope_evidence_snapshot_digest,
        rule_snapshot_ref=baseline_receipt.rule_snapshot_ref,
        rule_snapshot_digest=baseline_receipt.rule_snapshot_digest,
        candidate_language_digest=baseline_receipt.candidate_language_digest,
        checker_version=baseline_receipt.checker_version,
        created_at=NOW.isoformat(),
        selected_predicate_refs=tuple(sorted(set(
            baseline_record.certificate_payload["selected"]
        ))),
    )
    baseline_p_id_node = baseline_p_id_certificate.nodes[0]
    baseline_binding_provisional = EcologicalProofReferenceBinding(
        proof_ref=baseline_p_id_certificate.proof_ref,
        source_kind="P_ID_RECEIPT",
        participant_ref="object:a",
        source_scope_digest=baseline_receipt.scope_digest,
        source_certificate_digest=baseline_receipt.certificate_digest,
        source_contract_ref=baseline_contract.contract_ref,
        source_receipt_ref=baseline_receipt.receipt_ref,
        certificate_node_ref="proof-node:two-p-id:baseline-source-A",
        rule_ref="rule:lcse.ecological.proof_reference.p_id",
        rule_version="1.0.0",
        rule_digest=rule_digests["rule:lcse.ecological.proof_reference.p_id"],
        expected_output_digest="0" * 64,
    )
    baseline_reference_output = _proof_reference_output(baseline_binding_provisional)
    baseline_binding = replace(
        baseline_binding_provisional,
        expected_output_digest=digest(baseline_reference_output),
    )
    baseline_reference_node = ProofCertificateNodeV2(
        node_ref=baseline_binding.certificate_node_ref,
        rule_ref=baseline_binding.rule_ref,
        rule_version=baseline_binding.rule_version,
        rule_digest=baseline_binding.rule_digest,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref=scope.claim_ref,
        # The typed reference is not itself the evidence fact. Its P_id
        # attestation independently authenticates the identity record; the
        # baseline evidence remains in the bundle's frozen evidence closure.
        evidence_refs=(),
        assumption_refs=(),
        output_structure=baseline_reference_output,
        output_digest=baseline_binding.expected_output_digest,
    )
    source_a = _build_local_source(
        scope, "proof:two-p-id-source:A",
        (source_b["proof"].proof_ref,), (binding_b,), local_authority, NOW,
        rule_digests=source_rule_digests,
        claim_ref=scope.claim_ref,
        evidence_refs=(source_proof_evidence_refs["A"],),
        # The source-A certificate commits only the evidence consumed by its
        # own root node. Baseline P_id evidence remains in the V6 evidence
        # snapshot and is independently bound by the P_id attestation.
        root_rule_ref=source_root_rule_refs["A"],
        extra_nodes=(baseline_reference_node,),
        semantic_role=source_root_specs["A"].get("semantic_role", ""),
        subject_ref=source_root_specs["A"].get("subject_ref", ""),
    )
    provisional_binding_a = _local_source_binding(
        source_a, "proof-node:two-p-id:source-A",
        rule_digest=local_reference_digest, rule_ref=local_reference_rule,
        semantic_role=source_root_specs["A"].get("semantic_role", ""),
        subject_ref=source_root_specs["A"].get("subject_ref", ""),
    )
    obligation_kind = "PARTICIPANTS_HAVE_P_ID"
    source_core_obligation_kind = "SOURCE_CORE_PRESERVED"
    obligation_rule = "rule:lcse.ecological.participants.have_p_id"
    source_core_obligation_rule = (
        "rule:lcse.ecological.environment_derivation.source_core_preserved"
    )
    participant_identity_proof_refs = tuple(sorted(
        item.proof_ref for item in participant_bindings
    ))
    relation_proof_refs = tuple(sorted((
        *participant_identity_proof_refs, source_a["proof"].proof_ref,
    )))
    relation_obligation_kinds = tuple(sorted((
        obligation_kind, source_core_obligation_kind,
    )))
    relation_assignment = ecological_relation_assignment_digest(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        relation_basis, relation_obligation_kinds, relation_proof_refs, (),
    )
    identity_bindings_digest = digest([item.body() for item in participant_bindings])
    proof_reference_nodes = []
    participant_reference_bindings = []
    for index, identity in enumerate(participant_bindings):
        provisional = EcologicalProofReferenceBinding(
            proof_ref=identity.proof_ref,
            source_kind="P_ID_RECEIPT",
            participant_ref=identity.participant_ref,
            source_scope_digest=identity.identity_scope_digest,
            source_certificate_digest=identity.certificate_digest,
            source_contract_ref=identity.identity_contract_ref,
            source_receipt_ref=identity.receipt_ref,
            certificate_node_ref=f"proof-node:two-p-id:{index}",
            rule_ref="rule:lcse.ecological.proof_reference.p_id",
            rule_version="1.0.0",
            rule_digest=rule_digests["rule:lcse.ecological.proof_reference.p_id"],
            expected_output_digest="0" * 64,
        )
        assignment = {
            "proof_ref": provisional.proof_ref,
            "source_kind": provisional.source_kind,
            "participant_ref": provisional.participant_ref,
            "source_scope_digest": provisional.source_scope_digest,
            "source_certificate_digest": provisional.source_certificate_digest,
            "source_contract_ref": provisional.source_contract_ref,
            "source_receipt_ref": provisional.source_receipt_ref,
            "relation_scope_basis_digest": scope.relation_basis_digest,
            "relation_evidence_snapshot_digest": evidence_digest,
            "relation_rule_snapshot_digest": rule_snapshot_digest,
        }
        output = {
            "structure_ref": "structure:proof-reference",
            "assignment": assignment,
            "effect": provisional.expected_effect,
        }
        binding = replace(provisional, expected_output_digest=digest(output))
        participant_reference_bindings.append(binding)
        proof_reference_nodes.append(ProofCertificateNodeV2(
            node_ref=binding.certificate_node_ref,
            rule_ref=binding.rule_ref,
            rule_version=binding.rule_version,
            rule_digest=binding.rule_digest,
            input_node_refs=(),
            input_slot_refs=(),
            claim_ref=scope.claim_ref,
            evidence_refs=(),
            assumption_refs=(),
            output_structure=output,
            output_digest=binding.expected_output_digest,
        ))
    local_reference_assignment = {
        "proof_ref": provisional_binding_a.proof_ref,
        "source_kind": provisional_binding_a.source_kind,
        "participant_ref": provisional_binding_a.participant_ref,
        "source_scope_digest": provisional_binding_a.source_scope_digest,
        "source_certificate_digest": provisional_binding_a.source_certificate_digest,
        "source_contract_ref": provisional_binding_a.source_contract_ref,
        "source_receipt_ref": provisional_binding_a.source_receipt_ref,
        "relation_scope_basis_digest": scope.relation_basis_digest,
        "relation_evidence_snapshot_digest": evidence_digest,
        "relation_rule_snapshot_digest": rule_snapshot_digest,
    }
    if include_environment_parameter_binding:
        local_reference_assignment["semantic_role"] = provisional_binding_a.semantic_role
        local_reference_assignment["subject_ref"] = provisional_binding_a.subject_ref
    local_reference_output = {
        "structure_ref": "structure:proof-reference",
        "assignment": local_reference_assignment,
        "effect": provisional_binding_a.expected_effect,
    }
    binding_a = replace(
        provisional_binding_a,
        expected_output_digest=digest(local_reference_output),
    )
    participant_reference_bindings.append(binding_a)
    proof_reference_nodes.append(ProofCertificateNodeV2(
        node_ref=binding_a.certificate_node_ref,
        rule_ref=binding_a.rule_ref,
        rule_version=binding_a.rule_version,
        rule_digest=binding_a.rule_digest,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref=scope.claim_ref,
        evidence_refs=(),
        assumption_refs=(),
        output_structure=local_reference_output,
        output_digest=binding_a.expected_output_digest,
    ))

    extra_sources = {}
    extra_bindings = {}
    if include_environment_parameter_binding:
        for letter in "DEFGHIJKLM":
            spec = source_root_specs[letter]
            extra_sources[letter] = _build_local_source(
                scope, spec["proof_ref"], (), (), local_authority, NOW,
                rule_digests=source_rule_digests,
                claim_ref=scope.claim_ref,
                evidence_refs=(source_proof_evidence_refs[letter],),
                root_rule_ref=source_root_rule_refs[letter],
                semantic_role=spec["semantic_role"],
                subject_ref=spec["subject_ref"],
                semantic_fact_kind=spec.get("semantic_fact_kind", ""),
                semantic_fact_ref=spec.get("semantic_fact_ref", ""),
            )
            extra_bindings[letter] = _local_source_binding(
                extra_sources[letter],
                "proof-node:two-p-id:source-" + letter,
                rule_digest=local_reference_digest,
                rule_ref=local_reference_rule,
                semantic_role=spec["semantic_role"],
                subject_ref=spec["subject_ref"],
            )

    proof_reference_nodes = sorted(
        proof_reference_nodes, key=lambda item: item.node_ref,
    )
    participant_reference_bindings = tuple(sorted(
        participant_reference_bindings, key=lambda item: item.proof_ref,
    ))
    proof_reference_nodes = sorted(
        proof_reference_nodes, key=lambda item: item.node_ref,
    )
    required_assignment = {
        "relation_ref": relation_artifact_ref,
        "relation_constraint_basis_digest": relation_basis,
        "proof_target_assignment_digest": relation_assignment,
        "scope_basis_digest": scope.relation_basis_digest,
        "evidence_snapshot_digest": evidence_digest,
        "rule_snapshot_digest": rule_snapshot_digest,
        "participant_refs_digest": digest(list(participants)),
        "participant_identity_bindings_digest": identity_bindings_digest,
    }
    obligation_output = {
        "structure_ref": "structure:environment-derivation-obligation",
        "assignment": required_assignment,
        "effect": "ECOLOGICAL_OBLIGATION:PARTICIPANTS_HAVE_P_ID:PROVEN",
    }
    obligation_output_digest = digest(obligation_output)
    obligation_node = ProofCertificateNodeV2(
        node_ref="proof-node:two-p-id:obligation",
        rule_ref=obligation_rule,
        rule_version="1.0.0",
        rule_digest=rule_digests[obligation_rule],
        input_node_refs=tuple(item.node_ref for item in proof_reference_nodes
                              if item.node_ref != binding_a.certificate_node_ref),
        input_slot_refs=tuple(
            "slot:two-p-id:" + str(index)
            for index, _item in enumerate(
                item for item in proof_reference_nodes
                if item.node_ref != binding_a.certificate_node_ref
            )
        ),
        claim_ref=scope.claim_ref,
        evidence_refs=(),
        assumption_refs=(),
        output_structure=obligation_output,
        output_digest=obligation_output_digest,
    )
    source_core_output = {
        "structure_ref": "structure:environment-derivation-source-core-obligation",
        "assignment": required_assignment,
        "effect": "ECOLOGICAL_OBLIGATION:SOURCE_CORE_PRESERVED:PROVEN",
    }
    source_core_output_digest = digest(source_core_output)
    source_core_node = ProofCertificateNodeV2(
        node_ref="proof-node:two-p-id:source-core-obligation",
        rule_ref=source_core_obligation_rule,
        rule_version="1.0.0",
        rule_digest=rule_digests[source_core_obligation_rule],
        input_node_refs=(binding_a.certificate_node_ref,),
        input_slot_refs=("slot:two-p-id:source-core",),
        claim_ref=scope.claim_ref,
        evidence_refs=(),
        assumption_refs=(),
        output_structure=source_core_output,
        output_digest=source_core_output_digest,
    )
    root_structure_ref = "structure:environment-derivation:two-p-id"
    root_output = {
        "structure_ref": root_structure_ref,
        "assignment": required_assignment,
        "effect": "ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN",
    }
    root_node = ProofCertificateNodeV2(
        node_ref="proof-node:two-p-id:root",
        rule_ref="rule:lcse.ecological.environment_derivation.relation_conclusion",
        rule_version="1.0.0",
        rule_digest=rule_digests[
            "rule:lcse.ecological.environment_derivation.relation_conclusion"
        ],
        input_node_refs=tuple(sorted((
            obligation_node.node_ref, source_core_node.node_ref,
        ))),
        input_slot_refs=("slot:two-p-id:root-obligation", "slot:two-p-id:source-core"),
        claim_ref=scope.claim_ref,
        evidence_refs=(),
        assumption_refs=(),
        output_structure=root_output,
        output_digest=digest(root_output),
    )
    obligation_nodes = tuple(sorted(
        (obligation_node, source_core_node), key=lambda item: item.node_ref,
    ))
    obligation_bindings = derive_ecological_proof_obligation_bindings_v2(
        proof_reference_bindings=participant_reference_bindings,
        proof_reference_nodes=tuple(proof_reference_nodes),
        obligation_nodes=obligation_nodes,
        expected_obligation_kinds=relation_obligation_kinds,
    )
    assembler_inputs = {
        "proof_ref": "proof:relation:two-p-id",
        "relation_ref": relation_artifact_ref,
        "relation_kind": EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        "scope_snapshot": scope,
        "claim_ref": scope.claim_ref,
        "rule_snapshot": rule_snapshot,
        "proof_reference_bindings": participant_reference_bindings,
        "participant_identity_bindings": participant_bindings,
        "proof_reference_nodes": tuple(sorted(
            proof_reference_nodes, key=lambda item: item.node_ref,
        )),
        "expected_obligation_kinds": relation_obligation_kinds,
        "obligation_bindings": obligation_bindings,
        "obligation_nodes": obligation_nodes,
        "root_node": root_node,
        "created_at": NOW.isoformat(),
    }
    relation_certificate = build_ecological_relation_root_certificate_v2(
        **assembler_inputs,
    )
    assert relation_certificate.validate() == ()
    assert relation_certificate.proof_ref == "proof:relation:two-p-id"

    # Exercise the published-rule R01 root builder with exact role/subject
    # coverage for all twelve canonical obligations. This validates structural
    # assembly only; schema/7 artifact validation, semantic witness recomputation
    # and the full V6/PG/admission path remain separate acceptance gates.
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalRelationObligationNodeSpecV1,
        build_ecological_relation_root_certificate_from_published_rules_v3,
        ecological_proof_reference_output_v2,
        EcologicalEnvironmentDerivationArtifactBinding,
        EcologicalEnvironmentDenialProofBinding,
        build_ecological_relation_proof_artifact,
    )
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationConstraintElementProofInputV2,
        EcologicalEnvironmentParameterBoundaryV1,
        EcologicalRelationPreconditionResult,
        EcologicalRelationPreconditionStatus,
    )
    local_role_subjects = (
        ("R01_PARTICIPANT_IDENTITY_INDEPENDENCE", "object:a"),
        ("R01_PARTICIPANT_IDENTITY_INDEPENDENCE", "object:b"),
        ("R01_RSN_ELEMENT_ESTABLISHMENT", "constraint:two-pid-r01"),
        ("R01_RSN_ELEMENT_DENIAL_COLLAPSE", "constraint:two-pid-r01"),
        ("R01_PARTICIPANT_P_ID_DENIAL", "object:a"),
        ("R01_RSN_ELEMENT_NON_SUBSTITUTION", "constraint:two-pid-r01"),
        ("R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING", scope.scope_id),
        ("R01_ENVIRONMENT_PARAMETER_ANCHOR", "parameter:environment:delegated-agency"),
        ("R01_SOURCE_CORE_PRESERVATION", "object:a"),
        ("R01_SOURCE_NON_ALIENATION", "object:a"),
        ("R01_TARGET_IDENTITY_INDEPENDENCE", "object:a"),
        ("R01_TARGET_IDENTITY_INDEPENDENCE", "object:b"),
        ("R01_DERIVED_TARGET_P_ID_DENIAL", "object:b"),
    )
    actual_local_bindings = {}
    if include_environment_parameter_binding:
        actual_local_bindings.update({
            ("R01_SOURCE_CORE_PRESERVATION", "object:a"): binding_a,
            ("R01_SOURCE_NON_ALIENATION", "object:a"): binding_b,
            ("R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING", scope.scope_id): binding_c,
            ("R01_PARTICIPANT_IDENTITY_INDEPENDENCE", "object:a"): extra_bindings["D"],
            ("R01_PARTICIPANT_IDENTITY_INDEPENDENCE", "object:b"): extra_bindings["E"],
            ("R01_TARGET_IDENTITY_INDEPENDENCE", "object:a"): extra_bindings["F"],
            ("R01_TARGET_IDENTITY_INDEPENDENCE", "object:b"): extra_bindings["G"],
            ("R01_RSN_ELEMENT_ESTABLISHMENT", "constraint:r01:element:delegated-agency"):
                extra_bindings["H"],
            ("R01_RSN_ELEMENT_DENIAL_COLLAPSE", "constraint:r01:element:delegated-agency"):
                extra_bindings["I"],
            ("R01_RSN_ELEMENT_NON_SUBSTITUTION", "constraint:r01:element:delegated-agency"):
                extra_bindings["J"],
            ("R01_ENVIRONMENT_PARAMETER_ANCHOR", "parameter:environment:delegated-agency"):
                extra_bindings["K"],
            ("R01_SOURCE_NON_ALIENATION", "object:a"): extra_bindings["L"],
            ("R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING", scope.scope_id):
                extra_bindings["M"],
        })
    local_bindings = []
    local_refs_by_role_subject = {}
    for index, (role, subject) in enumerate(local_role_subjects):
        actual_binding = actual_local_bindings.get((role, subject))
        if actual_binding is not None:
            local_bindings.append(actual_binding)
            local_refs_by_role_subject[(role, subject)] = actual_binding.proof_ref
            continue
        proof_ref = f"proof:two-pid:r01:local:{index:02d}"
        provisional = EcologicalProofReferenceBinding(
            proof_ref=proof_ref,
            source_kind="LOCAL_PROOF_CERTIFICATE",
            participant_ref="",
            source_scope_digest=scope.scope_digest,
            source_certificate_digest=digest({"source_proof_ref": proof_ref}),
            source_contract_ref="proof-target-contract:" + digest({
                "source_proof_ref": proof_ref, "scope": scope.scope_digest,
            }),
            source_receipt_ref="",
            certificate_node_ref=f"proof-node:two-pid:r01:local:{index:02d}",
            rule_ref=local_reference_rule,
            rule_version="1.0.0",
            rule_digest=rule_digests[local_reference_rule],
            expected_output_digest="0" * 64,
            semantic_role=role,
            subject_ref=subject,
            relation_scope_basis_digest=scope.relation_basis_digest,
            relation_evidence_snapshot_digest=evidence_digest,
            relation_rule_snapshot_digest=rule_snapshot_digest,
            relation_ref=relation_artifact_ref,
            relation_constraint_basis_digest=relation_basis,
            proof_target_assignment_digest="0" * 64,
            participant_refs_digest=digest(list(participants)),
            participant_identity_bindings_digest=identity_bindings_digest,
            environment_derivation_binding_digest=digest({
                "relation_ref": relation_artifact_ref, "frame": "R01",
            }),
            environment_source_ref="object:a",
            environment_target_refs_digest=digest(["object:b"]),
            environment_parameter_boundary_digest=digest({
                "parameter_boundary": "two-pid-r01",
            }),
            relation_constraint_element_refs_digest=digest([
                "constraint:two-pid-r01",
            ]),
            relation_constraint_element_bindings_digest=digest([
                "element-binding:two-pid-r01",
            ]),
        )
        local_bindings.append(provisional)
        local_refs_by_role_subject[(role, subject)] = proof_ref

    element_proof_ref = local_refs_by_role_subject[(
        "R01_RSN_ELEMENT_ESTABLISHMENT", "constraint:two-pid-r01",
    )]
    element_minimality_ref = local_refs_by_role_subject[(
        "R01_RSN_ELEMENT_DENIAL_COLLAPSE", "constraint:two-pid-r01",
    )]
    element_non_substitution_ref = local_refs_by_role_subject[(
        "R01_RSN_ELEMENT_NON_SUBSTITUTION", "constraint:two-pid-r01",
    )]
    element_pid_denial_ref = local_refs_by_role_subject[(
        "R01_PARTICIPANT_P_ID_DENIAL", "object:a",
    )]
    element_binding = EcologicalRelationConstraintElementProofInputV2.create(
        relation_ref=relation_artifact_ref,
        constraint_ref="constraint:two-pid-r01",
        constraint_rule_ref="rule:lcse.r01.element.two-pid",
        constraint_rule_version="1.0.0",
        constraint_rule_digest=digest({"rule": "r01-element-two-pid"}),
        participant_projection_digests=(
            ("object:a", digest({"projection": "object:a"})),
            ("object:b", digest({"projection": "object:b"})),
        ),
        source_boundary_bindings=(
            ("object:a", "predicate:source-exclusive-core"),
            ("object:b", "predicate:target-exclusive-core"),
        ),
        constraint_proof_ref=element_proof_ref,
        minimality_proof_ref=element_minimality_ref,
        non_substitution_proof_ref=element_non_substitution_ref,
        candidate_language_digest=digest({"candidate-language": "R01"}),
        counterfactual_scope_digest=digest({"counterfactual-scope": scope.scope_digest}),
        counterfactual_evidence_snapshot_digest=digest({
            "counterfactual-evidence": evidence_digest,
        }),
        counterfactual_object_domain_digest=scope.object_domain.snapshot_digest,
        counterfactual_relation_constraint_basis_digest=digest({
            "counterfactual-relation-basis": relation_basis,
        }),
        remaining_element_refs=(),
        ca_participant_refs=("object:a",),
        p_id_denial_proof_refs=(element_pid_denial_ref,),
        substitute_candidate_refs=(),
        p_id_denial_subject_bindings=((element_pid_denial_ref, "object:a"),),
    )
    assert element_binding.validate() == ()

    parameter_ref = "parameter:environment:delegated-agency"
    environment_parameter_boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref=parameter_ref,
        baseline_value_digest=digest({"value": "baseline"}),
        expanded_value_digest=digest({"value": "expanded"}),
        baseline_scope_basis_digest=baseline_receipt.scope_digest,
        expanded_scope_basis_digest=scope.relation_basis_digest,
        baseline_object_domain_digest=scope.object_domain.snapshot_digest,
        expanded_object_domain_digest=scope.object_domain.snapshot_digest,
        baseline_evidence_snapshot_digest=baseline_receipt.source_evidence_snapshot_digest,
        expanded_evidence_snapshot_digest=evidence_digest,
        baseline_rule_snapshot_digest=baseline_receipt.rule_snapshot_digest,
        expanded_rule_snapshot_digest=rule_snapshot_digest,
        logic_layer_ref=scope.logic_layer_ref,
        precision_ref=scope.semantic_domain.precision_ref,
        limiting_standard_ref=scope.limiting_standard_ref,
        application_range_ref=scope.application_range_ref,
        time_window_ref=scope.time_window_ref,
        rank_ref=scope.rank_ref,
    )
    assert environment_parameter_boundary.validate() == ()
    parameter_boundary_body = environment_parameter_boundary.body()
    parameter_boundary_digest = environment_parameter_boundary.boundary_digest
    denial_witness_core = {
        "schema": "lcse-ecological-environment-denial-witness/1",
        "source_ref": "object:a",
        "target_ref": "object:b",
        "parameter_ref": parameter_ref,
        "boundary_digest": parameter_boundary_digest,
    }
    denial_binding = EcologicalEnvironmentDenialProofBinding(
        target_ref="object:b",
        proof_ref=local_refs_by_role_subject[(
            "R01_DERIVED_TARGET_P_ID_DENIAL", "object:b",
        )],
        witness_body={
            **denial_witness_core,
            "witness_digest": digest(denial_witness_core),
        },
    )
    environment_binding = EcologicalEnvironmentDerivationArtifactBinding(
        source_ref="object:a",
        target_refs=("object:b",),
        parameter_boundary_body=parameter_boundary_body,
        baseline_parent_proof_ref=local_refs_by_role_subject[(
            "R01_SOURCE_CORE_PRESERVATION", "object:a",
        )],
        baseline_source_proof_ref=(
            "proof:p-id:" + baseline_receipt.receipt_ref.removeprefix(
                "p-id-receipt-sha256:"
            )
        ),
        baseline_source_receipt_ref=baseline_receipt.receipt_ref,
        baseline_source_contract_ref=baseline_receipt.identity_contract_ref,
        baseline_source_scope_digest=baseline_receipt.scope_digest,
        baseline_source_certificate_digest=baseline_receipt.certificate_digest,
        baseline_candidate_language_digest=baseline_receipt.candidate_language_digest,
        baseline_source_projection_digest=baseline_receipt.projection_digest,
        expanded_source_projection_digest=digest({
            "expanded-source-projection": "object:a",
        }),
        target_projection_digests=((
            "object:b", digest({"target-projection": "object:b"}),
        ),),
        denial_witness_bindings=(denial_binding,),
    )
    required_local_proof_refs = tuple(sorted(
        item.proof_ref for item in local_bindings
    ))
    environment_parameter_proof_ref = local_refs_by_role_subject[(
        "R01_ENVIRONMENT_PARAMETER_ANCHOR", parameter_ref,
    )]
    preconditions = EcologicalRelationPreconditionResult(
        status=EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK,
        relation_constraint_basis_digest=relation_basis,
        required_proof_refs=required_local_proof_refs,
        issues=(),
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        proof_obligation_kinds=r01_obligation_kinds,
        relation_constraint_element_bindings=(element_binding,),
        environment_parameter_ref=parameter_ref,
        environment_parameter_proof_ref=environment_parameter_proof_ref,
        parameter_boundary_digest=environment_parameter_boundary.boundary_digest,
        environment_parameter_boundary=environment_parameter_boundary,
    )
    full_relation_assignment = preconditions.proof_target_assignment_digest
    relation_frame = {
        "relation_scope_basis_digest": scope.relation_basis_digest,
        "relation_evidence_snapshot_digest": evidence_digest,
        "relation_rule_snapshot_digest": rule_snapshot_digest,
        "relation_ref": relation_artifact_ref,
        "relation_constraint_basis_digest": relation_basis,
        "proof_target_assignment_digest": full_relation_assignment,
        "participant_refs_digest": digest(list(participants)),
        "participant_identity_bindings_digest": identity_bindings_digest,
        "environment_derivation_binding_digest": environment_binding.content_digest,
        "environment_source_ref": environment_binding.source_ref,
        "environment_target_refs_digest": digest(list(environment_binding.target_refs)),
        "environment_parameter_boundary_digest": environment_binding.parameter_boundary_digest,
        "relation_constraint_element_refs_digest": digest([
            item.constraint_ref for item in (element_binding,)
        ]),
        "relation_constraint_element_bindings_digest": digest([
            item.body() for item in (element_binding,)
        ]),
    }
    rebound_local_bindings = []
    for item in local_bindings:
        provisional = replace(item, expected_output_digest="0" * 64,
                              **relation_frame)
        rebound_local_bindings.append(replace(
            provisional,
            expected_output_digest=digest(ecological_proof_reference_output_v2(provisional)),
        ))

    full_root_bindings = []
    for index, identity in enumerate(participant_bindings):
        provisional = EcologicalProofReferenceBinding(
            proof_ref=identity.proof_ref,
            source_kind="P_ID_RECEIPT",
            participant_ref=identity.participant_ref,
            source_scope_digest=identity.identity_scope_digest,
            source_certificate_digest=identity.certificate_digest,
            source_contract_ref=identity.identity_contract_ref,
            source_receipt_ref=identity.receipt_ref,
            certificate_node_ref=f"proof-node:two-pid:r01:participant:{index}",
            rule_ref="rule:lcse.ecological.proof_reference.p_id",
            rule_version="1.0.0",
            rule_digest=rule_digests["rule:lcse.ecological.proof_reference.p_id"],
            expected_output_digest="0" * 64,
            semantic_role="PARTICIPANT_P_ID_IDENTITY",
            subject_ref=identity.participant_ref,
            **relation_frame,
        )
        full_root_bindings.append(replace(
            provisional,
            expected_output_digest=digest(ecological_proof_reference_output_v2(provisional)),
        ))
    full_root_bindings.extend(rebound_local_bindings)
    full_root_bindings = tuple(sorted(
        full_root_bindings, key=lambda item: item.proof_ref,
    ))

    refs_for = {
        "PARTICIPANT_P_ID_VALID": participant_identity_proof_refs,
        "PARTICIPANT_IDENTITY_INDEPENDENCE": tuple(sorted(
            local_refs_by_role_subject[(role, subject)]
            for role, subject in local_role_subjects
            if role == "R01_PARTICIPANT_IDENTITY_INDEPENDENCE"
        )),
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": (
            local_refs_by_role_subject[("R01_RSN_ELEMENT_ESTABLISHMENT",
                                         "constraint:two-pid-r01")],
        ),
        "SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING": (
            local_refs_by_role_subject[("R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING",
                                         scope.scope_id)],
        ),
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": (
            local_refs_by_role_subject[("R01_RSN_ELEMENT_ESTABLISHMENT",
                                         "constraint:two-pid-r01")],
        ),
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": tuple(sorted((
            local_refs_by_role_subject[("R01_RSN_ELEMENT_DENIAL_COLLAPSE",
                                         "constraint:two-pid-r01")],
            local_refs_by_role_subject[("R01_PARTICIPANT_P_ID_DENIAL", "object:a")],
        ))),
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": (
            local_refs_by_role_subject[("R01_RSN_ELEMENT_NON_SUBSTITUTION",
                                         "constraint:two-pid-r01")],
        ),
        "ENVIRONMENT_PARAMETER_ANCHORED": (
            local_refs_by_role_subject[("R01_ENVIRONMENT_PARAMETER_ANCHOR",
                                         "parameter:environment:delegated-agency")],
        ),
        "SOURCE_CORE_PRESERVED": (
            local_refs_by_role_subject[("R01_SOURCE_CORE_PRESERVATION", "object:a")],
        ),
        "SOURCE_NON_ALIENATION": (
            local_refs_by_role_subject[("R01_SOURCE_NON_ALIENATION", "object:a")],
        ),
        "TARGETS_INDEPENDENT": tuple(sorted(
            local_refs_by_role_subject[(role, subject)]
            for role, subject in local_role_subjects
            if role == "R01_TARGET_IDENTITY_INDEPENDENCE"
        )),
        "TARGET_DENIAL_COLLAPSES_SOURCE_CORE": (
            local_refs_by_role_subject[("R01_DERIVED_TARGET_P_ID_DENIAL", "object:b")],
        ),
    }
    full_obligation_specs = tuple(sorted((
        EcologicalRelationObligationNodeSpecV1(
            obligation_kind=kind,
            node_ref=f"proof-node:two-pid:r01:obligation:{index:02d}",
            rule_ref=r01_obligation_rule_refs[kind],
            rule_version="1.0.0",
            proof_refs=refs_for[kind],
        )
        for index, kind in enumerate(r01_obligation_kinds)
    ), key=lambda item: item.node_ref))
    full_root_build = build_ecological_relation_root_certificate_from_published_rules_v3(
        proof_ref="proof:relation:two-pid:r01-full-root",
        relation_ref=relation_artifact_ref,
        scope_snapshot=scope,
        claim_ref=scope.claim_ref,
        rule_snapshot=rule_snapshot,
        expression_provider=published_expression_provider,
        proof_reference_bindings=full_root_bindings,
        participant_identity_bindings=participant_bindings,
        relation_constraint_element_bindings=(element_binding,),
        environment_derivation_binding=environment_binding,
        obligation_specs=full_obligation_specs,
        root_rule_ref=r01_root_rule_ref,
        root_rule_version="1.0.0",
        root_node_ref="proof-node:two-pid:r01:root",
        created_at=NOW.isoformat(),
    )
    assert full_root_build.certificate.validate() == ()
    assert len(full_root_build.obligation_nodes) == 12
    assert tuple(item.obligation_kind for item in full_root_build.obligation_bindings) == r01_obligation_kinds
    assert full_root_build.root_node.output_structure["assignment"]["proof_target_assignment_digest"] == full_relation_assignment

    # Reuse the existing artifact builder to bind the canonical root to schema/7.
    # This is still structural artifact construction; the source proof refs in
    # this fixture are not the production attestation closure and do not imply V6 PASS.
    full_root_artifact = build_ecological_relation_proof_artifact(
        preconditions,
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        relation_ref=relation_artifact_ref,
        participant_refs=participants,
        scope_basis_digest=scope.relation_basis_digest,
        evidence_snapshot_digest=evidence_digest,
        rule_snapshot_digest=rule_snapshot_digest,
        certificate=full_root_build.certificate,
        obligation_bindings=full_root_build.obligation_bindings,
        participant_identity_bindings=participant_bindings,
        proof_reference_bindings=full_root_bindings,
        schema_version="lcse-ecological-relation-proof/7",
        environment_derivation_binding=environment_binding,
    )
    assert full_root_artifact.schema_version == "lcse-ecological-relation-proof/7"
    assert full_root_artifact.proof_target_assignment_digest == full_relation_assignment
    assert full_root_artifact.validate() == ()

    # Schema/8 adds one task-local witness manifest and binds its digest into
    # the existing proof graph. The synthetic projections below exercise the
    # structural contract only; semantic truth is independently recomputed by
    # the production evaluator and is not claimed by this fixture.
    from lcse_nextgen.ecological_relation_semantics import (
        _ParticipantProjection,
        build_r01_obligation_witness_manifest,
    )
    synthetic_baseline_projection = _ParticipantProjection(
        extension=("object:a",),
        selected=("predicate:source-core",),
        candidate_language_digest=digest({"language": "baseline"}),
        truth_table=(),
        universe=("object:a", "object:b"),
    )
    synthetic_expanded_source_projection = _ParticipantProjection(
        extension=("object:a",),
        selected=("predicate:source-core",),
        candidate_language_digest=digest({"language": "expanded-source"}),
        truth_table=(),
        universe=("object:a", "object:b"),
    )
    synthetic_target_projection = _ParticipantProjection(
        extension=("object:b",),
        selected=("predicate:target-core",),
        candidate_language_digest=digest({"language": "target"}),
        truth_table=(),
        universe=("object:a", "object:b"),
    )
    witness_constraint = SimpleNamespace(
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        relation_ref=relation_artifact_ref,
        participant_refs=participants,
        relation_constraint_basis_digest=relation_basis,
        relation_constraint_element_bindings=(element_binding,),
    )
    witness_manifest = build_r01_obligation_witness_manifest(
        constraint=witness_constraint,
        scope_snapshot=scope,
        evidence_snapshot_digest=evidence_digest,
        rule_snapshot_digest=rule_snapshot_digest,
        environment_derivation_binding=environment_binding,
        baseline_projection=synthetic_baseline_projection,
        expanded_source_projection=synthetic_expanded_source_projection,
        target_projections={"object:b": synthetic_target_projection},
        baseline_receipt_ref=baseline_receipt.receipt_ref,
        participant_receipt_refs={
            item.participant_ref: item.receipt_ref
            for item in participant_bindings
        },
    )
    assert witness_manifest.validate() == ()
    assert witness_manifest.validate_r01_coverage() == ()

    schema8_full_root_bindings = []
    for item in full_root_bindings:
        provisional = replace(
            item,
            expected_output_digest="0" * 64,
            obligation_witness_manifest_digest=witness_manifest.content_digest,
        )
        schema8_full_root_bindings.append(replace(
            provisional,
            expected_output_digest=digest(ecological_proof_reference_output_v2(provisional)),
        ))
    schema8_full_root_bindings = tuple(sorted(
        schema8_full_root_bindings, key=lambda item: item.proof_ref,
    ))

    schema8_witness_source_refs = {
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": element_proof_ref,
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": element_proof_ref,
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": element_minimality_ref,
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": element_non_substitution_ref,
        "SOURCE_CORE_PRESERVED": local_refs_by_role_subject[(
            "R01_SOURCE_CORE_PRESERVATION", "object:a",
        )],
        "SOURCE_NON_ALIENATION": local_refs_by_role_subject[(
            "R01_SOURCE_NON_ALIENATION", "object:a",
        )],
    }
    schema8_specs = []
    schema8_index = 0
    for kind in r01_obligation_kinds:
        if kind == "PARTICIPANT_IDENTITY_INDEPENDENCE":
            subjects = participants
            for subject in subjects:
                proof_ref = local_refs_by_role_subject[(
                    "R01_PARTICIPANT_IDENTITY_INDEPENDENCE", subject,
                )]
                schema8_specs.append(EcologicalRelationObligationNodeSpecV1(
                    obligation_kind=kind,
                    node_ref=f"proof-node:two-pid:r01:schema8:obligation:{schema8_index:02d}",
                    rule_ref=r01_schema8_obligation_rule_refs[kind],
                    rule_version="1.0.0",
                    proof_refs=(proof_ref,),
                    witness_source_proof_ref=proof_ref,
                ))
                schema8_index += 1
        elif kind == "TARGETS_INDEPENDENT":
            for subject in participants:
                proof_ref = local_refs_by_role_subject[(
                    "R01_TARGET_IDENTITY_INDEPENDENCE", subject,
                )]
                schema8_specs.append(EcologicalRelationObligationNodeSpecV1(
                    obligation_kind=kind,
                    node_ref=f"proof-node:two-pid:r01:schema8:obligation:{schema8_index:02d}",
                    rule_ref=r01_schema8_obligation_rule_refs[kind],
                    rule_version="1.0.0",
                    proof_refs=(proof_ref,),
                    witness_source_proof_ref=proof_ref,
                ))
                schema8_index += 1
        elif kind in schema8_witness_source_refs:
            witness_source = schema8_witness_source_refs[kind]
            proof_refs = (
                tuple(sorted((element_minimality_ref, element_pid_denial_ref)))
                if kind == "RELATION_CONSTRAINT_ELEMENTS_MINIMAL"
                else (witness_source,)
            )
            schema8_specs.append(EcologicalRelationObligationNodeSpecV1(
                obligation_kind=kind,
                node_ref=f"proof-node:two-pid:r01:schema8:obligation:{schema8_index:02d}",
                rule_ref=r01_schema8_obligation_rule_refs[kind],
                rule_version="1.0.0",
                proof_refs=proof_refs,
                witness_source_proof_ref=witness_source,
            ))
            schema8_index += 1
        else:
            schema8_specs.append(EcologicalRelationObligationNodeSpecV1(
                obligation_kind=kind,
                node_ref=f"proof-node:two-pid:r01:schema8:obligation:{schema8_index:02d}",
                rule_ref=r01_schema8_obligation_rule_refs[kind],
                rule_version="1.0.0",
                proof_refs=refs_for[kind],
            ))
            schema8_index += 1
    schema8_specs = tuple(sorted(schema8_specs, key=lambda item: item.node_ref))
    schema8_root_build = build_ecological_relation_root_certificate_from_published_rules_v3(
        proof_ref="proof:relation:two-pid:r01-schema8-full-root",
        relation_ref=relation_artifact_ref,
        scope_snapshot=scope,
        claim_ref=scope.claim_ref,
        rule_snapshot=rule_snapshot,
        expression_provider=published_expression_provider,
        proof_reference_bindings=schema8_full_root_bindings,
        participant_identity_bindings=participant_bindings,
        relation_constraint_element_bindings=(element_binding,),
        environment_derivation_binding=environment_binding,
        obligation_specs=schema8_specs,
        obligation_witness_manifest=witness_manifest,
        root_rule_ref=r01_schema8_root_rule_ref,
        root_rule_version="1.0.0",
        root_node_ref="proof-node:two-pid:r01:schema8:root",
        created_at=NOW.isoformat(),
    )
    assert schema8_root_build.certificate.validate() == ()
    assert len(schema8_root_build.obligation_nodes) == 14
    assert len(schema8_root_build.obligation_bindings) == 12
    assert schema8_root_build.root_node.output_structure["assignment"][
        "obligation_witness_manifest_digest"
    ] == witness_manifest.content_digest
    schema8_artifact = build_ecological_relation_proof_artifact(
        preconditions,
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        relation_ref=relation_artifact_ref,
        participant_refs=participants,
        scope_basis_digest=scope.relation_basis_digest,
        evidence_snapshot_digest=evidence_digest,
        rule_snapshot_digest=rule_snapshot_digest,
        certificate=schema8_root_build.certificate,
        obligation_bindings=schema8_root_build.obligation_bindings,
        participant_identity_bindings=participant_bindings,
        proof_reference_bindings=schema8_full_root_bindings,
        schema_version="lcse-ecological-relation-proof/8",
        environment_derivation_binding=environment_binding,
        obligation_witness_manifest=witness_manifest,
    )
    assert schema8_artifact.schema_version == "lcse-ecological-relation-proof/8"
    assert schema8_artifact.obligation_witness_manifest.content_digest == witness_manifest.content_digest
    assert schema8_artifact.validate() == ()
    from lcse_nextgen.postgres_ecological_relation_proof_artifact_store import (
        PostgresEcologicalRelationProofArtifactStore,
    )
    hydrated_schema8_artifact = (
        PostgresEcologicalRelationProofArtifactStore._artifact_from_payload({
            **schema8_artifact.body(),
            "artifact_ref": schema8_artifact.artifact_ref,
        })
    )
    assert hydrated_schema8_artifact.validate() == ()
    assert hydrated_schema8_artifact.content_digest == schema8_artifact.content_digest
    assert hydrated_schema8_artifact.obligation_witness_manifest == witness_manifest

    from lcse_nextgen.ecological_relation_semantics import (
        _verify_environment_obligation_witness,
    )
    for entry in witness_manifest.entries:
        expected_witness_payload = {
            "schema": "lcse-ecological-environment-obligation-witness/1",
            "relation_ref": schema8_artifact.relation_ref,
            "scope_basis_digest": schema8_artifact.scope_basis_digest,
            "evidence_snapshot_digest": schema8_artifact.evidence_snapshot_digest,
            "rule_snapshot_digest": schema8_artifact.rule_snapshot_digest,
            "parameter_boundary_digest": environment_binding.parameter_boundary_digest,
            "source_ref": environment_binding.source_ref,
            "obligation_kind": entry.obligation_kind,
            "subject_ref": entry.subject_ref,
            **dict(entry.facts),
        }
        assert _verify_environment_obligation_witness(
            schema8_artifact,
            schema8_root_build.certificate,
            expected_witness_payload,
        ) is True

    # Recomputing the outer artifact digest must not let a changed witness
    # manifest detach from the already-built proof-reference and root nodes.
    first_entry = witness_manifest.entries[0]
    changed_facts = dict(first_entry.facts)
    first_fact = next(iter(changed_facts))
    changed_facts[first_fact] = digest({"tampered": changed_facts[first_fact]})
    tampered_entry = replace(
        first_entry,
        facts=tuple(sorted(changed_facts.items())),
    )
    tampered_manifest = replace(
        witness_manifest,
        entries=tuple(sorted(
            (tampered_entry, *witness_manifest.entries[1:]),
            key=lambda item: (item.obligation_kind, item.subject_ref),
        )),
    )
    tampered_artifact = replace(
        schema8_artifact,
        obligation_witness_manifest=tampered_manifest,
        artifact_ref="",
    )
    assert tampered_artifact.validate()

    import pytest

    # A root builder must not allow one unrelated source proof to be reused
    # under a different semantic role merely because all twelve effect labels
    # can be assembled. Rebinding the target-denial leaf as a source-core proof
    # must fail the role/subject coverage gate.
    target_denial_ref = local_refs_by_role_subject[(
        "R01_DERIVED_TARGET_P_ID_DENIAL", "object:b",
    )]
    bad_bindings = []
    for item in full_root_bindings:
        if item.proof_ref != target_denial_ref:
            bad_bindings.append(item)
            continue
        provisional = replace(
            item,
            semantic_role="R01_SOURCE_CORE_PRESERVATION",
            subject_ref="object:a",
            expected_output_digest="0" * 64,
        )
        bad_bindings.append(replace(
            provisional,
            expected_output_digest=digest(ecological_proof_reference_output_v2(provisional)),
        ))
    with pytest.raises(
        ValueError,
        match="ECOLOGICAL_RELATION_ROOT_V3_ROLE_SUBJECT_COVERAGE_INVALID",
    ):
        build_ecological_relation_root_certificate_from_published_rules_v3(
            proof_ref="proof:relation:two-pid:r01-invalid-role-root",
            relation_ref=relation_artifact_ref,
            scope_snapshot=scope,
            claim_ref=scope.claim_ref,
            rule_snapshot=rule_snapshot,
            expression_provider=published_expression_provider,
            proof_reference_bindings=tuple(sorted(
                bad_bindings, key=lambda item: item.proof_ref,
            )),
            participant_identity_bindings=participant_bindings,
            relation_constraint_element_bindings=(element_binding,),
            environment_derivation_binding=environment_binding,
            obligation_specs=full_obligation_specs,
            root_rule_ref=r01_root_rule_ref,
            root_rule_version="1.0.0",
            root_node_ref="proof-node:two-pid:r01:invalid-role-root",
            created_at=NOW.isoformat(),
        )

    import pytest
    with pytest.raises(
        ValueError,
        match="ECOLOGICAL_RELATION_ROOT_PROOF_REFERENCE_NODES_INVALID",
    ):
        build_ecological_relation_root_certificate_v2(
            **{
                **assembler_inputs,
                "proof_reference_nodes": assembler_inputs["proof_reference_nodes"][:-1],
            },
        )
    with pytest.raises(
        ValueError,
        match="ECOLOGICAL_RELATION_ROOT_OBLIGATION_EDGE_COVERAGE_INVALID",
    ):
        build_ecological_relation_root_certificate_v2(
            **{
                **assembler_inputs,
                "root_node": replace(
                    root_node, input_node_refs=(), input_slot_refs=(),
                ),
            },
        )
    with pytest.raises(
        ValueError,
        match="ECOLOGICAL_PROOF_OBLIGATION_KIND_COVERAGE_INVALID",
    ):
        build_ecological_relation_root_certificate_v2(
            **{
                **assembler_inputs,
                "expected_obligation_kinds": relation_obligation_kinds[:-1],
            },
        )
    with pytest.raises(
        ValueError,
        match="ECOLOGICAL_RELATION_ROOT_CERTIFICATE_INPUT_INVALID",
    ):
        build_ecological_relation_root_certificate_v2(
            **{
                **assembler_inputs,
                "expected_obligation_kinds": tuple(reversed(relation_obligation_kinds)),
            },
        )
    first_obligation = obligation_nodes[0]
    with pytest.raises(
        ValueError,
        match="ECOLOGICAL_PROOF_OBLIGATION_INPUT_NOT_A_CANONICAL_PROOF_REFERENCE_SET",
    ):
        build_ecological_relation_root_certificate_v2(
            **{
                **assembler_inputs,
                "obligation_nodes": (
                    replace(
                        first_obligation,
                        input_slot_refs=tuple(reversed(first_obligation.input_slot_refs)),
                    ),
                    *obligation_nodes[1:],
                ),
            },
        )

    p_id_artifact = EcologicalRelationProofArtifact(
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        relation_ref=relation_artifact_ref,
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=participants,
        relation_constraint_basis_digest=relation_basis,
        proof_target_assignment_digest=relation_assignment,
        proof_obligation_kinds=relation_obligation_kinds,
        required_proof_refs=relation_proof_refs,
        scope_basis_digest=scope.relation_basis_digest,
        evidence_snapshot_digest=evidence_digest,
        rule_snapshot_digest=rule_snapshot_digest,
        certificate_digest=relation_certificate.certificate_digest,
        obligation_bindings=obligation_bindings,
        participant_identity_bindings=participant_bindings,
        proof_reference_bindings=participant_reference_bindings,
        scope_snapshot_digest="",
        schema_version="lcse-ecological-relation-proof/4",
    )
    p_id_artifact = seal_ecological_relation_proof_artifact(p_id_artifact)
    assert p_id_artifact.validate() == ()
    assert {
        item.proof_ref for item in p_id_artifact.proof_reference_bindings
    } == set(relation_proof_refs)

    relation_authority = local_authority
    target_contract = relation_authority.sign(
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        target_ref=scope.target_ref,
        semantic_version=scope.semantic_domain.semantic_version,
        expected_structure_ref=root_structure_ref,
        expected_effect="ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN",
        expected_assignment_digest=digest(root_output["assignment"]),
        relation_constraint_assignment_digest=relation_assignment,
        ecological_relation_artifact_digest=p_id_artifact.content_digest,
        required_assumption_refs=(),
        required_proof_refs=relation_proof_refs,
        required_identity_target_refs=participants,
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    from lcse_nextgen.relation_semantics import EcologicalRelationConstraint
    constraint = EcologicalRelationConstraint(
        constraint_ref="constraint:two-p-id:environment-derivation",
        relation_ref=relation_artifact_ref,
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=participants,
        relation_constraint_basis_digest=relation_basis,
        proof_target_assignment_digest=relation_assignment,
        proof_target_contract_ref=target_contract.contract_ref,
        proof_obligation_kinds=relation_obligation_kinds,
        required_proof_refs=relation_proof_refs,
        relation_constraint_element_bindings=(),
    )
    params = dict(scope.parameter_digests)
    params["target_contract"] = digest(target_contract.contract_ref)
    relation_scope = replace(
        scope,
        target_contract_ref=target_contract.contract_ref,
        parameter_digests=tuple(sorted(params.items())),
        relation_constraints=(constraint,),
    )
    assert relation_scope.validate() == ()
    if include_claim_predicate_binding:
        assert any(
            item.kind == "PREDICATE"
            for item in relation_scope.semantic_domain.bindings
        ), relation_scope.semantic_domain.bindings

    # Keep the negative boundary explicit: a constraint whose relation ref is
    # absent from the semantic-domain snapshot must remain out of scope.
    mismatched_semantic_domain = replace(
        relation_scope.semantic_domain,
        bindings=tuple(
            replace(
                item,
                semantic_ref="relation:environment-derivation:p-id-scope-test",
            ) if item.semantic_ref == relation_artifact_ref else item
            for item in relation_scope.semantic_domain.bindings
        ),
    )
    mismatched_relation_scope = replace(
        relation_scope, semantic_domain=mismatched_semantic_domain,
    )
    assert (
        "ECOLOGICAL_RELATION_CONSTRAINT_RELATION_OUT_OF_SCOPE"
        in mismatched_relation_scope.validate()
    )

    assert relation_scope.relation_basis_digest == p_id_artifact.scope_basis_digest
    assert p_id_artifact.validate_against(
        constraint=constraint,
        scope_snapshot=relation_scope,
        evidence_snapshot=SimpleNamespace(
            tenant_ref=scope.tenant_ref, snapshot_digest=evidence_digest,
        ),
        rule_snapshot=SimpleNamespace(
            tenant_ref=scope.tenant_ref, snapshot_digest=rule_snapshot_digest,
        ),
        certificate=relation_certificate,
        target_contract=target_contract,
    ) == ()

    # A relation target contract may now consume both identity proofs without
    # changing either participant's P_id scope digest.
    # The final relation scope keeps both P_id projections stable while the
    # full scope digest binds the signed relation target contract and constraint.
    assert relation_scope.scope_digest != scope.scope_digest
    for participant in participants:
        assert (
            relation_scope.to_identity_local_scope(participant).scope_digest
            == results[participant].scope_digest
        )
    assert build_ecological_participant_identity_bindings(
        tuple(results[participant] for participant in participants),
        scope_snapshot=relation_scope,
        participant_refs=participants,
    ) == participant_bindings

    # Exercise the two real participant receipts together as one V4 artifact
    # source-closure set. This is still an in-process trust-profile test; the
    # V6 bundle/subprocess integration is a separate release gate.
    from lcse_nextgen.ecological_proof_reference_attestations import (
        EcologicalProofReferenceAttestation,
    )
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile
    from lcse_nextgen.ps_identity_revocation import (
        Ed25519PSIdentityRevocationSnapshotSigner,
        Ed25519PSIdentityRevocationSnapshotVerifier,
    )

    revocation_private = Ed25519PrivateKey.generate()
    revocation_verifier_id = "ed25519:p-id-revocation:two-participant"
    revocation_issuer = "issuer:p-id-revocation:two-participant"
    revocation_signer = Ed25519PSIdentityRevocationSnapshotSigner(
        revocation_private, revocation_verifier_id, issuer_ref=revocation_issuer,
    )
    revocation_verifier = Ed25519PSIdentityRevocationSnapshotVerifier(
        revocation_private.public_key(), revocation_verifier_id,
        issuer_ref=revocation_issuer,
        max_age=timedelta(minutes=5), max_ttl=timedelta(minutes=10),
        minimum_sequence=1,
    )
    active_revocation_snapshot = revocation_signer.sign(
        tenant_ref=scope.tenant_ref, sequence=1,
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(minutes=2)).isoformat(),
        revoked_receipt_refs=(),
    )

    from lcse_nextgen.proof_revalidation import (
        Ed25519ProofRevalidationSigner, Ed25519ProofRevalidationVerifier,
        ProofRevalidationStatus, build_proof_revalidation_plan,
    )
    from lcse_nextgen.locality import LocalProofRecord, ProofKind
    root_proof = LocalProofRecord(
        proof_ref=relation_certificate.proof_ref,
        scope=scope.to_local_scope(),
        proof_kind=ProofKind.INSTANCE,
        # Root dependencies are represented by the signed certificate DAG and
        # the coordinator's explicit replay task-dependency map, not by legacy
        # LocalProofRecord dependency_refs.
        dependency_refs=(),
        evidence_refs=relation_certificate.evidence_refs,
        assumption_refs=relation_certificate.assumption_refs,
        certificate_digest=relation_certificate.certificate_digest,
        checker_version="checker:relation-proof:1",
        instance_ref=scope.target_ref,
    )
    sources_by_letter = {
        "A": source_a, "B": source_b, "C": source_c, **extra_sources,
    }
    bindings_by_letter = {
        "A": binding_a, "B": binding_b, "C": binding_c, **extra_bindings,
    }
    historical_proofs = tuple(
        item["proof"] for item in sources_by_letter.values()
    ) + (root_proof,)
    source_plan = build_proof_revalidation_plan(
        historical_proofs,
        ScopeExpansionDelta(relation_scope.to_local_scope()),
        now=NOW,
        force_revalidate_refs=tuple(sorted(item.proof_ref for item in historical_proofs)),
    )
    source_tasks = {item.proof_ref: item for item in source_plan.tasks}
    assert set(source_tasks) == {item.proof_ref for item in historical_proofs}
    source_private = Ed25519PrivateKey.generate()
    source_signer_id = "ed25519:proof-revalidation:two-p-id-v4"
    source_checker_ref = "checker:independent-proof-replay:two-p-id-v4"
    source_checker_version = "checker:source-proof:1"
    source_signer = Ed25519ProofRevalidationSigner(
        source_private, source_signer_id, checker_ref=source_checker_ref,
    )
    source_verifier = Ed25519ProofRevalidationVerifier(
        source_private.public_key(), source_signer_id,
        checker_ref=source_checker_ref,
    )

    def make_local_source_attestation(source, binding, parent_ref=""):
        proof = source["proof"]
        certificate = source["certificate"]
        contract = source["contract"]
        task = source_tasks[proof.proof_ref]
        replay_digest = digest({
            "proof_ref": proof.proof_ref,
            "certificate_digest": proof.certificate_digest,
            "source_scope_digest": proof.scope.scope_digest,
            "source_contract_ref": contract.contract_ref,
            "revalidation_plan_id": source_plan.plan_id,
        })
        receipt = source_signer.sign(
            task,
            status=ProofRevalidationStatus.PASS,
            checker_version=source_checker_version,
            issued_at=(NOW - timedelta(minutes=1)).isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
            certificate_digest=proof.certificate_digest,
            dependency_refs=proof.dependency_refs,
            evidence_refs=proof.evidence_refs,
            assumption_refs=proof.assumption_refs,
            checker_ref=source_checker_ref,
            input_bundle_digest=replay_digest,
        )
        return EcologicalProofReferenceAttestation(
            relation_ref=relation_artifact_ref,
            binding=binding,
            parent_proof_ref=parent_ref,
            source_proof=proof,
            source_certificate=certificate,
            source_scope_snapshot=source["scope_snapshot"],
            source_target_contract=contract,
            source_revalidation_task=task,
            source_revalidation_receipt=receipt,
            source_revalidation_scope=source_plan.new_scope,
            source_replay_bundle_digest=replay_digest,
            schema_version=(
                "lcse-ecological-proof-reference-attestation/4"
                if binding.semantic_role or binding.subject_ref
                else "lcse-ecological-proof-reference-attestation/3"
            ),
        )

    local_source_attestations = {
        "A": make_local_source_attestation(source_a, binding_a),
        "B": make_local_source_attestation(
            source_b, binding_b, parent_ref=source_a["proof"].proof_ref,
        ),
        "C": make_local_source_attestation(
            source_c, binding_c, parent_ref=source_b["proof"].proof_ref,
        ),
    }
    for letter in extra_sources:
        local_source_attestations[letter] = make_local_source_attestation(
            extra_sources[letter], extra_bindings[letter],
        )
    attestation_a = local_source_attestations["A"]
    attestation_b = local_source_attestations["B"]
    attestation_c = local_source_attestations["C"]

    participant_contracts = {item.participant_ref: contracts[item.participant_ref]
                              for item in participant_bindings}
    participant_records = {
        participant: identity_store.get(results[participant].receipt_ref)
        for participant in participants
    }
    baseline_attestation = EcologicalProofReferenceAttestation(
        relation_ref=relation_artifact_ref,
        binding=baseline_binding,
        parent_proof_ref=source_a["proof"].proof_ref,
        identity_contract=baseline_contract,
        identity_record=baseline_record,
        identity_revocation_snapshot=active_revocation_snapshot,
        source_scope_snapshot=baseline_scope,
        source_evidence_snapshot=bundle_evidence_snapshot,
        schema_version="lcse-ecological-proof-reference-attestation/2",
    )
    p_id_attestations = tuple(
        EcologicalProofReferenceAttestation(
            relation_ref=relation_artifact_ref,
            binding=binding,
            identity_contract=participant_contracts[binding.participant_ref],
            identity_record=participant_records[binding.participant_ref],
            identity_revocation_snapshot=active_revocation_snapshot,
        )
        for binding in p_id_artifact.proof_reference_bindings
        if binding.source_kind == "P_ID_RECEIPT"
    )
    attestations = tuple(sorted((
        *p_id_attestations, baseline_attestation,
        *local_source_attestations.values(),
    ), key=lambda item: (
        item.relation_ref, item.parent_proof_ref, item.binding.proof_ref,
    )))
    assert all(item.validate() == () for item in attestations)
    # The V4 relation artifact declares participant P_ID receipts and source A
    # as direct inputs. B/C and the baseline receipt are nested under A/B.
    # D-G are independent role proofs reserved for the later schema/8 callback.
    root_source_refs = {
        source_a["proof"].proof_ref,
        source_b["proof"].proof_ref,
        source_c["proof"].proof_ref,
    }
    root_attestations = tuple(
        item for item in attestations
        if item.binding.source_kind == "P_ID_RECEIPT"
        or item.binding.proof_ref in root_source_refs
    )

    profile = object.__new__(HMACReferenceTrustProfile)
    profile.ecological_rule_profiles = {
        "ENVIRONMENT_DERIVATION": {
            obligation_kind: {
                (obligation_rule, "1.0.0", rule_digests[obligation_rule]),
            },
            source_core_obligation_kind: {
                (
                    source_core_obligation_rule, "1.0.0",
                    rule_digests[source_core_obligation_rule],
                ),
            },
        },
    }
    profile.ecological_proof_reference_rules = {
        "ENVIRONMENT_DERIVATION": {
            "P_ID_RECEIPT": {
                (item.rule_ref, item.rule_version, item.rule_digest)
                for item in p_id_artifact.proof_reference_bindings
                if item.source_kind == "P_ID_RECEIPT"
            },
            "LOCAL_PROOF_CERTIFICATE": {
                (binding_a.rule_ref, binding_a.rule_version, binding_a.rule_digest),
            },
        },
    }
    if include_r02_relation_profile:
        profile.ecological_rule_profiles["ENVIRONMENT_EVOLUTION"] = {
            kind: {
                (rule_ref, "1.0.0", rule_digests[rule_ref]),
            }
            for kind, rule_ref in r02_obligation_rule_refs.items()
        }
        profile.ecological_proof_reference_rules["ENVIRONMENT_EVOLUTION"] = {
            "P_ID_RECEIPT": {
                (item.rule_ref, item.rule_version, item.rule_digest)
                for item in p_id_artifact.proof_reference_bindings
                if item.source_kind == "P_ID_RECEIPT"
            },
            "LOCAL_PROOF_CERTIFICATE": {
                (binding_a.rule_ref, binding_a.rule_version, binding_a.rule_digest),
            },
        }
    first_receipt = participant_records[participants[0]].receipt
    first_contract = participant_contracts[participants[0]]
    profile.ps_identity_authorities = {
        (
            first_receipt.issuer_ref, first_receipt.verifier_id,
            first_receipt.checker_ref, first_contract.issuer_ref,
            first_contract.verifier_id,
        ): (receipt_verifier, _contract_verifier),
    }
    profile.ps_identity_revocation_authorities = {
        (revocation_issuer, revocation_verifier_id): revocation_verifier,
    }
    profile.evidence_verifier = source_resolver.evidence_verifier
    profile.revocation_verifier = source_resolver.revocation_verifier
    profile.proof_revalidation_verifier = source_verifier
    profile._proof_revalidation_checker_version = source_checker_version
    profile.target_contract_verifier = local_authority
    profile.now = lambda: NOW
    artifact_source_bundle = SimpleNamespace(
        new_scope_snapshot=relation_scope,
        evidence_snapshot=bundle_evidence_snapshot,
        plan=source_plan,
        ecological_relation_artifacts=(p_id_artifact,),
        ecological_proof_reference_attestations=root_attestations,
    )
    from lcse_nextgen.ecological_proof_reference_attestations import (
        validate_proof_source_closure_graph,
    )
    closure_issues = validate_proof_source_closure_graph(
        root_attestations,
        {item.proof_ref: item for item in p_id_artifact.proof_reference_bindings},
        relation_artifact_ref,
    )
    assert closure_issues == (), closure_issues
    baseline_attestation_verified = profile._verify_p_id_attestation(
        artifact_source_bundle, baseline_attestation, NOW,
    )
    assert baseline_attestation_verified is True, getattr(
        profile, "_last_p_id_attestation_error", "NO_DIAGNOSTIC",
    )
    assert profile._verify_local_proof_attestation(
        artifact_source_bundle, attestation_a, NOW,
    ) is True
    assert profile._verify_local_proof_attestation(
        artifact_source_bundle, attestation_b, NOW,
    ) is True
    for local_attestation in local_source_attestations.values():
        assert profile._verify_local_proof_attestation(
            artifact_source_bundle, local_attestation, NOW,
        ) is True
    assert profile.verify_ecological_artifacts(artifact_source_bundle) is True

    # Build the same actual V4 + two-P_id + A→B→C graph as a complete
    # V6 replay bundle. Every store below exposes content-addressed snapshots;
    # no bundle validation monkeypatch is permitted.
    from lcse_nextgen.proof_replay_bundle import (
        ProofReplayInputBundle, ProofReplayInputBundleBuilder,
    )

    class BundleEvidenceStore:
        def __init__(self):
            self.counterfactual_snapshots = {}
            self.scoped_snapshots = {}

        def snapshot_for_claims(self, claim_ids, scope_id, **_kwargs):
            key = (scope_id, tuple(claim_ids))
            return self.counterfactual_snapshots.get(
                key,
                self.scoped_snapshots.get(key, bundle_evidence_snapshot),
            )

    class BundleRuleStore:
        def __init__(self):
            self._rules = {
                rule_ref_for_record(rule): rule for rule in rules
            }
            self._receipts = {
                rule_ref_for_record(rule): receipt
                for rule, receipt in zip(rules, rule_receipts)
            }
        def snapshot(self):
            return rule_snapshot
        def get_rule_with_receipt(self, rule_ref, rule_version, *, now):
            rule = self._rules.get(rule_ref)
            receipt = self._receipts.get(rule_ref)
            if rule is None or receipt is None or rule.version != rule_version:
                return None
            return rule, receipt

    class BundleExpressionProvider:
        expressions = {
            "expr:two-pid-v6:" + rule_ref.removeprefix("rule:"): expression
            for rule_ref, expression in published_expression_by_rule.items()
        }
        def resolve(self, expression_ref):
            return self.expressions.get(
                expression_ref,
                replay_expression if expression_ref.startswith("expr:two-pid-v6:") else None,
            )

    class BundleTargetContractStore:
        contracts = {
            target_contract.contract_ref: target_contract,
            **{
                item["contract"].contract_ref: item["contract"]
                for item in sources_by_letter.values()
            },
        }
        def get(self, contract_ref):
            return self.contracts.get(contract_ref)

    class BundleScopeSnapshotProvider:
        snapshots = {
            "open-domain-scope-sha256:" + scope.scope_digest: scope,
            "open-domain-scope-sha256:" + baseline_scope.scope_digest: baseline_scope,
            "open-domain-scope-sha256:" + relation_scope.scope_digest: relation_scope,
            **{
                "open-domain-scope-sha256:" + item["scope_snapshot"].scope_digest:
                    item["scope_snapshot"]
                for item in sources_by_letter.values()
            },
        }
        def get_scope_snapshot_by_ref(self, snapshot_ref):
            return self.snapshots.get(snapshot_ref)

    class BundleEcologicalArtifactStore:
        def get_by_digest(self, artifact_digest):
            return p_id_artifact if artifact_digest == p_id_artifact.content_digest else None

    bundle_evidence_store = BundleEvidenceStore()
    bundle_target_contract_store = BundleTargetContractStore()
    bundle_scope_snapshot_provider = BundleScopeSnapshotProvider()
    builder = ProofReplayInputBundleBuilder(
        evidence_store=bundle_evidence_store,
        rule_store=BundleRuleStore(),
        rule_expression_provider=BundleExpressionProvider(),
        target_contract_store=bundle_target_contract_store,
        scope_snapshot_provider=bundle_scope_snapshot_provider,
        ecological_relation_artifact_store=BundleEcologicalArtifactStore(),
        trust_profile_ref="checker-trust-profile:two-pid-v6-e2e",
        clock=lambda: NOW,
    )
    # Each non-root source task receives a real V6 bundle with two distinct
    # contract roles: the expanded relation contract and its own historical
    # source-proof contract. The root bundle keeps only the relation contract.
    source_bundles = {}
    for source in sources_by_letter.values():
        source_proof = source["proof"]
        source_bundle = builder.build(
            source_plan,
            source_tasks[source_proof.proof_ref],
            source_proof,
            source["certificate"],
        )
        assert source_bundle.validate() == ()
        assert source_bundle.target_contract == target_contract
        assert source_bundle.source_proof_target_contract == source["contract"]
        source_roundtrip = ProofReplayInputBundle.from_payload(
            source_bundle.to_payload(),
        )
        assert source_roundtrip == source_bundle
        assert (
            source_roundtrip.source_proof_target_contract
            == source["contract"]
        )
        source_bundles[source_proof.proof_ref] = source_bundle

    # Re-sign each source-task receipt over the exact canonical V6 bundle
    # digest. The checker signer is a deterministic test fixture here; a
    # production PASS must be emitted by the isolated source-task worker.
    def bind_test_receipt_to_source_bundle(attestation):
        proof = attestation.source_proof
        task = attestation.source_revalidation_task
        source_bundle = source_bundles[proof.proof_ref]
        receipt = source_signer.sign(
            task,
            status=ProofRevalidationStatus.PASS,
            checker_version=source_checker_version,
            issued_at=(NOW - timedelta(minutes=1)).isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
            certificate_digest=proof.certificate_digest,
            dependency_refs=proof.dependency_refs,
            evidence_refs=proof.evidence_refs,
            assumption_refs=proof.assumption_refs,
            checker_ref=source_checker_ref,
            input_bundle_digest=source_bundle.bundle_digest,
        )
        return replace(
            attestation,
            source_revalidation_receipt=receipt,
            source_replay_bundle_digest=source_bundle.bundle_digest,
        )

    local_source_attestations = {
        letter: bind_test_receipt_to_source_bundle(attestation)
        for letter, attestation in local_source_attestations.items()
    }
    attestation_a = local_source_attestations["A"]
    attestation_b = local_source_attestations["B"]
    attestation_c = local_source_attestations["C"]
    attestations = tuple(sorted((
        *p_id_attestations, baseline_attestation,
        *local_source_attestations.values(),
    ), key=lambda item: (
        item.relation_ref, item.parent_proof_ref, item.binding.proof_ref,
    )))
    assert all(item.validate() == () for item in attestations)
    root_attestations = tuple(
        item for item in attestations
        if item.binding.source_kind == "P_ID_RECEIPT"
        or item.binding.proof_ref in root_source_refs
    )
    artifact_source_bundle = SimpleNamespace(
        **{
            **vars(artifact_source_bundle),
            "ecological_proof_reference_attestations": root_attestations,
        },
    )
    for attestation in local_source_attestations.values():
        source_bundle = source_bundles[attestation.binding.proof_ref]
        assert attestation.source_replay_bundle_digest == source_bundle.bundle_digest
        assert attestation.source_revalidation_receipt.input_bundle_digest == source_bundle.bundle_digest

    replay_bundle = builder.build(
        source_plan,
        source_tasks[root_proof.proof_ref],
        root_proof,
        relation_certificate,
        ecological_proof_reference_attestations=root_attestations,
    )
    assert replay_bundle.source_proof_target_contract is None
    assert replay_bundle.schema_version == "lcse-proof-replay-input/6"
    assert replay_bundle.validate() == ()
    replay_payload = replay_bundle.to_payload()
    from lcse_nextgen.proof_replay_bundle import _hydrate
    hydrated_candidate = _hydrate(ProofReplayInputBundle, replay_payload)
    assert hydrated_candidate.validate() == ()
    hydrated_bundle = ProofReplayInputBundle.from_payload(replay_payload)
    assert hydrated_bundle.validate() == ()
    # Compare the canonical JSON payload, not Python object identity: Any-typed
    # certificate payloads are normalized to JSON arrays during transport.
    assert hydrated_bundle.to_payload() == replay_payload
    assert hydrated_bundle.bundle_digest == replay_bundle.bundle_digest
    assert digest(replay_bundle.body()) == replay_bundle.bundle_digest


    import base64
    import json
    import sys
    from cryptography.hazmat.primitives import serialization
    from lcse_nextgen.proof_revalidation import ProofRevalidationStatus
    from lcse_nextgen.subprocess_proof_checker import SubprocessIndependentProofChecker

    def public_key_b64(key):
        raw = key.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        return base64.b64encode(raw).decode("ascii")

    first_receipt = participant_records[participants[0]].receipt
    first_contract = participant_contracts[participants[0]]
    # Pin every authority tuple used by direct participant receipts and by
    # nested baseline-source attestations. A single first-participant entry
    # is insufficient when a relation combines independently issued contracts.
    identity_authority_material = [
        (participant_contracts[ref], participant_records[ref].receipt)
        for ref in participants
    ]
    identity_authority_material.append((baseline_contract, baseline_record.receipt))
    identity_authority_entries = {}
    for contract, receipt in identity_authority_material:
        authority_key = (
            contract.issuer_ref, contract.verifier_id,
            receipt.issuer_ref, receipt.verifier_id, receipt.checker_ref,
        )
        identity_authority_entries[authority_key] = {
            "contract_issuer_ref": contract.issuer_ref,
            "contract_verifier_id": contract.verifier_id,
            "contract_key_b64": public_key_b64(_contract_verifier.verification_key),
            "receipt_issuer_ref": receipt.issuer_ref,
            "receipt_verifier_id": receipt.verifier_id,
            "receipt_checker_ref": receipt.checker_ref,
            "receipt_key_b64": public_key_b64(receipt_verifier.verification_key),
        }
    from lcse_nextgen.proof_certificate_v2 import (
        P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
        P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
        P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
    )
    trust_profile = {
        "schema_version": "lcse-checker-trust-profile-hmac/1",
        "trust_profile_ref": "checker-trust-profile:two-pid-v6-e2e",
        "checker_ref": source_checker_ref,
        "checker_version": source_checker_version,
        # Leave bounded headroom for deterministic durable-worker lease heartbeats.
        "evaluation_time": (NOW + timedelta(seconds=60)).isoformat(),
        "max_total_assignments": 10000,
        "allow_legacy_scope_snapshots": False,
        "evidence_verifier": {
            "verifier_id": "evidence-verifier:ps-source:v1",
            "key_b64": base64.b64encode(
                b"test-ps-source-evidence-key-32-bytes-minimum!!"
            ).decode("ascii"),
        },
        "revocation_verifier": {
            "verifier_id": "revocation-verifier:two-pid-v6",
            "key_b64": base64.b64encode(
                b"two-pid-v6-evidence-revocation-key-32-bytes"
            ).decode("ascii"),
        },
        "rule_authority_verifier": {
            "verifier_id": rule_authority_id,
            "key_b64": base64.b64encode(rule_authority_key).decode("ascii"),
        },
        "target_contract_verifier": {
            "issuer_ref": local_authority.issuer_ref,
            "key_b64": base64.b64encode(local_authority_key).decode("ascii"),
        },
        "ecological_rule_profiles": [
            {
                "relation_kind": "ENVIRONMENT_DERIVATION",
                "obligations": [
                    {
                        "obligation_kind": obligation_kind,
                        "rules": [{
                            "rule_ref": obligation_rule,
                            "rule_version": "1.0.0",
                            "rule_digest": rule_digests[obligation_rule],
                        }],
                    },
                    {
                        "obligation_kind": source_core_obligation_kind,
                        "rules": [{
                            "rule_ref": source_core_obligation_rule,
                            "rule_version": "1.0.0",
                            "rule_digest": rule_digests[source_core_obligation_rule],
                        }],
                    },
                ],
                "proof_reference_rules": [
                    {
                        "source_kind": "P_ID_RECEIPT",
                        "rule_ref": "rule:lcse.ecological.proof_reference.p_id",
                        "rule_version": "1.0.0",
                        "rule_digest": rule_digests["rule:lcse.ecological.proof_reference.p_id"],
                    },
                    {
                        "source_kind": "LOCAL_PROOF_CERTIFICATE",
                        "rule_ref": "rule:lcse.ecological.proof_reference.local",
                        "rule_version": "1.0.0",
                        "rule_digest": rule_digests["rule:lcse.ecological.proof_reference.local"],
                    },
                    {
                        # Counterfactual P_id denial certificates are typed
                        # source proofs replayed by the dedicated P_id verifier;
                        # they are not generic RuleStore expressions.
                        "source_kind": "LOCAL_PROOF_CERTIFICATE",
                        "rule_ref": P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
                        "rule_version": P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
                        "rule_digest": P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
                    },
                ],
            },
            {
                "relation_kind": "ENVIRONMENT_DERIVATION",
                "artifact_schema_version": "lcse-ecological-relation-proof/8",
                "obligations": [
                    {
                        "obligation_kind": kind,
                        "rules": [{
                            "rule_ref": rule_ref,
                            "rule_version": "1.0.0",
                            "rule_digest": rule_digests[rule_ref],
                        }],
                    }
                    for kind, rule_ref in sorted(
                        r01_schema8_obligation_rule_refs.items()
                    )
                ],
            },
            *([{
                "relation_kind": "ENVIRONMENT_EVOLUTION",
                "artifact_schema_version": "lcse-ecological-relation-proof/9",
                "obligations": [
                    {
                        "obligation_kind": kind,
                        "rules": [{
                            "rule_ref": rule_ref,
                            "rule_version": "1.0.0",
                            "rule_digest": rule_digests[rule_ref],
                        }],
                    }
                    for kind, rule_ref in sorted(
                        r02_obligation_rule_refs.items()
                    )
                ],
                "proof_reference_rules": [
                    {
                        "source_kind": "P_ID_RECEIPT",
                        "rule_ref": "rule:lcse.ecological.proof_reference.p_id",
                        "rule_version": "1.0.0",
                        "rule_digest": rule_digests["rule:lcse.ecological.proof_reference.p_id"],
                    },
                    {
                        "source_kind": "LOCAL_PROOF_CERTIFICATE",
                        "rule_ref": "rule:lcse.ecological.proof_reference.local",
                        "rule_version": "1.0.0",
                        "rule_digest": rule_digests["rule:lcse.ecological.proof_reference.local"],
                    },
                    {
                        "source_kind": "LOCAL_PROOF_CERTIFICATE",
                        "rule_ref": P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
                        "rule_version": P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
                        "rule_digest": P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
                    },
                ],
            }] if include_r02_relation_profile else []),
        ],
        "ps_identity_authorities": [
            identity_authority_entries[key]
            for key in sorted(identity_authority_entries)
        ],
        "ps_identity_revocation_authorities": [{
            "issuer_ref": revocation_issuer,
            "verifier_id": revocation_verifier_id,
            "key_b64": public_key_b64(revocation_private.public_key()),
            "max_age_seconds": 300,
            "max_ttl_seconds": 600,
            "minimum_sequence": 1,
        }],
        "proof_revalidation_verifier": {
            "algorithm": "ED25519",
            "signer_id": source_signer_id,
            "checker_ref": source_checker_ref,
            "checker_version": source_checker_version,
            "public_key_b64": public_key_b64(source_private.public_key()),
        },
    }
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile
    pinned_profile = HMACReferenceTrustProfile(trust_profile)
    assert pinned_profile.verify_ecological_artifacts(hydrated_bundle) is True

    trust_profile_path = tmp_path / "two-pid-v6-trust-profile.json"
    trust_profile_path.write_text(
        json.dumps(trust_profile, sort_keys=True), encoding="utf-8",
    )
    trust_profile_path.chmod(0o600)
    worker = SubprocessIndependentProofChecker(
        command=(
            sys.executable, "-m", "lcse_nextgen.proof_checker_worker",
            "--trust-profile-file", str(trust_profile_path),
        ),
        timeout_seconds=15,
        heartbeat_interval_seconds=0.1,
        cpu_seconds=10,
        memory_bytes=512 * 1024 * 1024,
    )

    # Execute the source proof DAG in dependency order through the independent
    # subprocess checker. Only a real PASS decision for the exact source V6
    # bundle may be turned into a signed source-task receipt.
    source_worker_decisions = {}
    source_execution_order = (
        ("M", "L", "K", "J", "I", "H", "G", "F", "E", "D", "C", "B", "A")
        if include_environment_parameter_binding else ("C", "B", "A")
    )
    for letter in source_execution_order:
        proof_ref = source_root_specs[letter]["proof_ref"]
        source = sources_by_letter[letter]
        source_bundle = source_bundles[proof_ref]
        source_task = source_tasks[proof_ref]
        decision = worker.check_with_bundle(
            source_plan,
            source_task,
            source["proof"],
            source["certificate"],
            source_bundle,
            idempotency_key=source_task.task_id,
            heartbeat=lambda: None,
        )
        if decision.status is not ProofRevalidationStatus.PASS:
            from lcse_nextgen.proof_checker_worker import evaluate_bundle
            diagnostic_decision = evaluate_bundle(source_bundle, pinned_profile)
            diagnostic_reason = getattr(pinned_profile, "last_v6_failure_reason", "")
        else:
            diagnostic_decision = None
            diagnostic_reason = ""
        assert decision.status is ProofRevalidationStatus.PASS, (
            f"{letter}|{diagnostic_reason}|{diagnostic_decision}|{decision}"
        )
        assert decision.input_bundle_digest == source_bundle.bundle_digest
        assert decision.input_bundle_digest == source_bundle.bundle_digest
        source_worker_decisions[proof_ref] = decision

    def bind_worker_receipt_to_source_bundle(attestation):
        proof = attestation.source_proof
        task = attestation.source_revalidation_task
        decision = source_worker_decisions[proof.proof_ref]
        source_bundle = source_bundles[proof.proof_ref]
        assert decision.status is ProofRevalidationStatus.PASS
        assert decision.input_bundle_digest == source_bundle.bundle_digest
        receipt = source_signer.sign(
            task,
            status=decision.status,
            checker_version=source_checker_version,
            issued_at=(NOW - timedelta(minutes=1)).isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
            certificate_digest=proof.certificate_digest,
            dependency_refs=proof.dependency_refs,
            evidence_refs=proof.evidence_refs,
            assumption_refs=proof.assumption_refs,
            checker_ref=source_checker_ref,
            input_bundle_digest=decision.input_bundle_digest,
        )
        return replace(
            attestation,
            source_revalidation_receipt=receipt,
            source_replay_bundle_digest=source_bundle.bundle_digest,
        )

    local_source_attestations = {
        letter: bind_worker_receipt_to_source_bundle(attestation)
        for letter, attestation in local_source_attestations.items()
    }
    attestation_a = local_source_attestations["A"]
    attestation_b = local_source_attestations["B"]
    attestation_c = local_source_attestations["C"]
    attestations = tuple(sorted((
        *p_id_attestations, baseline_attestation,
        *local_source_attestations.values(),
    ), key=lambda item: (
        item.relation_ref, item.parent_proof_ref, item.binding.proof_ref,
    )))
    assert all(item.validate() == () for item in attestations)
    root_attestations = tuple(
        item for item in attestations
        if item.binding.source_kind == "P_ID_RECEIPT"
        or item.binding.proof_ref in root_source_refs
    )
    artifact_source_bundle = SimpleNamespace(
        **{
            **vars(artifact_source_bundle),
            "ecological_proof_reference_attestations": root_attestations,
        },
    )
    replay_bundle = builder.build(
        source_plan,
        source_tasks[root_proof.proof_ref],
        root_proof,
        relation_certificate,
        ecological_proof_reference_attestations=root_attestations,
    )
    assert replay_bundle.validate() == ()
    replay_payload = replay_bundle.to_payload()
    hydrated_bundle = ProofReplayInputBundle.from_payload(replay_payload)
    assert hydrated_bundle.validate() == ()
    assert hydrated_bundle.to_payload() == replay_payload
    assert hydrated_bundle.bundle_digest == replay_bundle.bundle_digest
    assert pinned_profile.verify_ecological_artifacts(hydrated_bundle) is True

    worker_decision = worker.check_with_bundle(
        source_plan,
        source_tasks[root_proof.proof_ref],
        root_proof,
        relation_certificate,
        replay_bundle,
        idempotency_key=source_tasks[root_proof.proof_ref].task_id,
        heartbeat=lambda: None,
    )
    assert worker_decision.status is ProofRevalidationStatus.INCONCLUSIVE
    assert worker_decision.input_bundle_digest == replay_bundle.bundle_digest


    def rehash_bundle(bundle):
        unsigned = replace(bundle, bundle_digest="")
        return replace(unsigned, bundle_digest=digest(unsigned.body()))

    tampered_c_receipt = replace(
        attestation_c.source_revalidation_receipt,
        signature="0" * len(attestation_c.source_revalidation_receipt.signature),
    )
    tampered_c_attestation = replace(
        attestation_c, source_revalidation_receipt=tampered_c_receipt,
    )
    tampered_c_attestations = tuple(
        tampered_c_attestation if item is attestation_c else item
        for item in root_attestations
    )
    tampered_c_bundle = rehash_bundle(replace(
        replay_bundle,
        ecological_proof_reference_attestations=tampered_c_attestations,
    ))
    assert tampered_c_bundle.validate() == ()
    tampered_c_decision = worker.check_with_bundle(
        source_plan,
        source_tasks[root_proof.proof_ref],
        root_proof,
        relation_certificate,
        tampered_c_bundle,
        idempotency_key=source_tasks[root_proof.proof_ref].task_id,
        heartbeat=lambda: None,
    )
    assert tampered_c_decision.status is ProofRevalidationStatus.FAIL
    assert tampered_c_decision.input_bundle_digest == tampered_c_bundle.bundle_digest

    p_id_attestation = next(
        item for item in attestations
        if item.binding.source_kind == "P_ID_RECEIPT"
        and item.binding.participant_ref == participants[0]
    )
    p_id_record = participant_records[participants[0]]
    p_id_receipt = replace(
        p_id_record.receipt,
        signature="0" * len(p_id_record.receipt.signature),
    )
    tampered_p_id_attestation = replace(
        p_id_attestation,
        identity_record=replace(p_id_record, receipt=p_id_receipt),
    )
    tampered_p_id_attestations = tuple(
        tampered_p_id_attestation if item is p_id_attestation else item
        for item in root_attestations
    )
    tampered_p_id_bundle = rehash_bundle(replace(
        replay_bundle,
        ecological_proof_reference_attestations=tampered_p_id_attestations,
    ))
    assert tampered_p_id_bundle.validate() == ()
    tampered_p_id_decision = worker.check_with_bundle(
        source_plan,
        source_tasks[root_proof.proof_ref],
        root_proof,
        relation_certificate,
        tampered_p_id_bundle,
        idempotency_key=source_tasks[root_proof.proof_ref].task_id,
        heartbeat=lambda: None,
    )
    assert tampered_p_id_decision.status is ProofRevalidationStatus.FAIL
    assert tampered_p_id_decision.input_bundle_digest == tampered_p_id_bundle.bundle_digest


    tampered_baseline_receipt = replace(
        baseline_record.receipt,
        signature="0" * len(baseline_record.receipt.signature),
    )
    tampered_baseline_attestation = replace(
        baseline_attestation,
        identity_record=replace(
            baseline_record, receipt=tampered_baseline_receipt,
        ),
    )
    tampered_baseline_attestations = tuple(
        tampered_baseline_attestation if item is baseline_attestation else item
        for item in root_attestations
    )
    tampered_baseline_bundle = rehash_bundle(replace(
        replay_bundle,
        ecological_proof_reference_attestations=tampered_baseline_attestations,
    ))
    assert tampered_baseline_bundle.validate() == ()
    tampered_baseline_decision = worker.check_with_bundle(
        source_plan,
        source_tasks[root_proof.proof_ref],
        root_proof,
        relation_certificate,
        tampered_baseline_bundle,
        idempotency_key=source_tasks[root_proof.proof_ref].task_id,
        heartbeat=lambda: None,
    )
    assert tampered_baseline_decision.status is ProofRevalidationStatus.FAIL
    assert tampered_baseline_decision.input_bundle_digest == tampered_baseline_bundle.bundle_digest

    tampered_target_contract = replace(
        replay_bundle.target_contract,
        signature="0" * len(replay_bundle.target_contract.signature),
    )
    tampered_target_bundle = rehash_bundle(replace(
        replay_bundle, target_contract=tampered_target_contract,
    ))
    assert tampered_target_bundle.validate() == ()
    tampered_target_decision = worker.check_with_bundle(
        source_plan,
        source_tasks[root_proof.proof_ref],
        root_proof,
        relation_certificate,
        tampered_target_bundle,
        idempotency_key=source_tasks[root_proof.proof_ref].task_id,
        heartbeat=lambda: None,
    )
    assert tampered_target_decision.status is ProofRevalidationStatus.FAIL
    assert tampered_target_decision.input_bundle_digest == tampered_target_bundle.bundle_digest

    wrong_rule_profile = dict(trust_profile)
    wrong_rule_profile["rule_authority_verifier"] = {
        "verifier_id": rule_authority_id,
        "key_b64": base64.b64encode(
            b"wrong-two-pid-v6-rule-authority-key-32-bytes"
        ).decode("ascii"),
    }
    wrong_rule_profile_path = tmp_path / "wrong-rule-authority-trust-profile.json"
    wrong_rule_profile_path.write_text(
        json.dumps(wrong_rule_profile, sort_keys=True), encoding="utf-8",
    )
    wrong_rule_profile_path.chmod(0o600)
    wrong_rule_worker = SubprocessIndependentProofChecker(
        command=(
            sys.executable, "-m", "lcse_nextgen.proof_checker_worker",
            "--trust-profile-file", str(wrong_rule_profile_path),
        ),
        timeout_seconds=15,
        heartbeat_interval_seconds=0.1,
        cpu_seconds=10,
        memory_bytes=512 * 1024 * 1024,
    )
    wrong_rule_decision = wrong_rule_worker.check_with_bundle(
        source_plan,
        source_tasks[root_proof.proof_ref],
        root_proof,
        relation_certificate,
        replay_bundle,
        idempotency_key=source_tasks[root_proof.proof_ref].task_id,
        heartbeat=lambda: None,
    )
    assert wrong_rule_decision.status is ProofRevalidationStatus.FAIL
    assert wrong_rule_decision.input_bundle_digest == replay_bundle.bundle_digest

    def bundle_with_attestations(items):
        return SimpleNamespace(
            **{
                **vars(artifact_source_bundle),
                "ecological_proof_reference_attestations": items,
            },
        )

    first_receipt = participant_records[participants[0]].receipt
    target_attestation = next(
        item for item in attestations
        if item.binding.source_receipt_ref == first_receipt.receipt_ref
    )
    forged_record = participant_records[participants[0]]
    forged_receipt = replace(
        forged_record.receipt,
        signature="0" * len(forged_record.receipt.signature),
    )
    forged_attestation = replace(
        target_attestation,
        identity_record=replace(forged_record, receipt=forged_receipt),
    )
    forged_set = tuple(
        forged_attestation if item is target_attestation else item
        for item in root_attestations
    )
    assert profile.verify_ecological_artifacts(
        bundle_with_attestations(forged_set),
    ) is False

    revoked_snapshot = revocation_signer.sign(
        tenant_ref=scope.tenant_ref, sequence=2,
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(minutes=2)).isoformat(),
        revoked_receipt_refs=(first_receipt.receipt_ref,),
    )
    revoked_attestation = replace(
        target_attestation, identity_revocation_snapshot=revoked_snapshot,
    )
    revoked_set = tuple(
        revoked_attestation if item is target_attestation else item
        for item in root_attestations
    )
    assert profile.verify_ecological_artifacts(
        bundle_with_attestations(revoked_set),
    ) is False

    forged_c_receipt = replace(
        attestation_c.source_revalidation_receipt,
        signature="0" * len(attestation_c.source_revalidation_receipt.signature),
    )
    forged_c = replace(
        attestation_c, source_revalidation_receipt=forged_c_receipt,
    )
    forged_c_set = tuple(
        forged_c if item is attestation_c else item for item in root_attestations
    )
    assert profile.verify_ecological_artifacts(
        bundle_with_attestations(forged_c_set),
    ) is False

    missing_leaf = tuple(item for item in root_attestations if item is not attestation_c)
    assert profile.verify_ecological_artifacts(
        bundle_with_attestations(missing_leaf),
    ) is False

    if integration_callback is not None:
        integration_callback({**locals(), "NOW": NOW})


def _run_v6_worker_replays_element_counterfactual_denial_from_bound_frame(tmp_path):
    from dataclasses import replace
    import pytest

    from lcse_nextgen.eag_ps import digest
    from lcse_nextgen.proof_certificate_v2 import (
        ProofCertificateV2,
        build_p_id_identity_certificate_v2,
        build_p_id_counterfactual_denial_certificate_v2,
    )
    from lcse_nextgen.proof_revalidation import (
        build_proof_revalidation_plan, ProofRevalidationStatus,
    )
    from lcse_nextgen.locality import LocalProofRecord, ProofKind, ScopeExpansionDelta
    from lcse_nextgen.proof_replay_bundle import (
        EcologicalRelationElementCounterfactualFrameV1, ProofReplayInputBundle,
    )
    from lcse_nextgen.ecological_relation_replay import (
    EcologicalProofReferenceBinding, derive_ecological_proof_obligation_bindings_v2,
)
    from lcse_nextgen.proof_certificate_v2 import P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
    from lcse_nextgen.ps_identity import (
        PIdIdentityProofNodeVerifier, SnapshotPSReductionProjector,
    )
    from lcse_nextgen.ps_identity_sources import (
        EvidenceBackedPSReductionSourceResolver,
        InMemoryPSIdentityTargetContractStore,
    )
    from lcse_nextgen.evidence_store import EvidenceStoreSnapshot

    from lcse_nextgen.ecological_relation_semantics import (
        EcologicalRelationElementDenialWitnessV1,
    )
    from test_ecological_environment_derivation import (
        EcologicalEnvironmentDenialWitnessV1, _world, _contract_for,
    )

    observed = {}

    def replay_counterfactual_source_task(state):
        # Reuse the real signed Γ0/Γ1 P_ID receipts already produced by this
        # shared source-attestation fixture. Its parent source proof is the
        # existing R01 source-A proof: these assertions validate the reusable
        # temporal identity mechanism only, not R02's source-core-breakage proof
        # or positive-artifact acceptance.
        from lcse_nextgen.ecological_relation_semantics import (
            _participant_projection, _projection_digest,
        )

        baseline = state["baseline_attestation"]
        assert baseline.validate() == ()
        assert baseline.parent_proof_ref == state["source_a"]["proof"].proof_ref
        baseline_scope = baseline.source_scope_snapshot
        baseline_evidence = baseline.source_evidence_snapshot
        baseline_universe = tuple(sorted(
            entry.object_ref for entry in baseline_scope.object_domain.entries
        ))
        source_projection = _participant_projection(
            "object:a", baseline.identity_contract, baseline.identity_record,
            baseline_scope, baseline_universe, baseline_evidence.snapshot_digest,
        )
        expanded_scope = state["scope"]
        expanded_universe = tuple(sorted(
            entry.object_ref for entry in expanded_scope.object_domain.entries
        ))
        successor_record = state["participant_records"]["object:b"]
        successor_projection = _participant_projection(
            "object:b", state["participant_contracts"]["object:b"],
            successor_record, expanded_scope, expanded_universe,
            state["evidence_snapshot"].snapshot_digest,
        )
        assert source_projection is not None and successor_projection is not None
        assert source_projection.extension == ("object:a",)
        assert successor_projection.extension == ("object:b",)
        assert baseline.identity_record.projection_digest != successor_record.projection_digest
        assert baseline_scope.relation_basis_digest != expanded_scope.relation_basis_digest

        args, support = _world(
            with_test_support=True,
            tenant_ref=state["relation_scope"].tenant_ref,
            relation_ref=state["constraint"].relation_ref,
        )
        now = state["NOW"]
        participant_ref = "object:a"
        denied_target_ref = "object:b"
        identity_record = state["participant_records"][participant_ref]
        identity_receipt = identity_record.receipt
        p_id_binding = next(
            item for item in state["participant_reference_bindings"]
            if item.source_kind == "P_ID_RECEIPT"
            and item.participant_ref == participant_ref
        )
        direct_attestation = next(
            item for item in state["p_id_attestations"]
            if item.binding.source_kind == "P_ID_RECEIPT"
            and item.binding.participant_ref == participant_ref
        )
        assert direct_attestation.binding.proof_ref == p_id_binding.proof_ref
        assert identity_receipt.receipt_ref == direct_attestation.binding.source_receipt_ref
        assert support["denial_witness"].candidate_language_digest == (
            identity_receipt.candidate_language_digest
        )

        source_claim_ref = next(
            item.claim_id for item in state["evidence_snapshot"].claims
            if item.subject_ref == participant_ref
        )
        source_identity_certificate = build_p_id_identity_certificate_v2(
            proof_ref="proof:p-id-certificate:" + digest(identity_receipt.body()),
            identity_proof_ref=p_id_binding.proof_ref,
            scope_digest=identity_receipt.scope_digest,
            claim_ref=source_claim_ref,
            evidence_refs=tuple(sorted(set(identity_record.certificate_payload["evidence_refs"]))),
            target_structure_ref=participant_ref,
            identity_contract_ref=identity_receipt.identity_contract_ref,
            receipt_ref=identity_receipt.receipt_ref,
            certificate_ref=identity_receipt.certificate_ref,
            certificate_digest=identity_receipt.certificate_digest,
            projection_digest=identity_record.projection_digest,
            source_evidence_snapshot_digest=identity_receipt.source_evidence_snapshot_digest,
            scope_evidence_snapshot_digest=identity_receipt.scope_evidence_snapshot_digest,
            rule_snapshot_ref=identity_receipt.rule_snapshot_ref,
            rule_snapshot_digest=identity_receipt.rule_snapshot_digest,
            candidate_language_digest=identity_receipt.candidate_language_digest,
            checker_version=identity_receipt.checker_version,
            created_at=now.isoformat(),
            selected_predicate_refs=tuple(sorted(set(
                identity_record.certificate_payload["selected"]
            ))),
        )

        base_scope_template = state["relation_scope"]
        # The relation-root frame must expose every participant as an identity
        # target; this is not a single-target task scope.
        base_scope_template = replace(
            base_scope_template,
            identity_target_refs=tuple(sorted(set(
                base_scope_template.identity_target_refs
                + (participant_ref, denied_target_ref)
            ))),
        )
        # The baseline P_ID receipt and expanded participant receipts must
        # bind distinct, immutable environment-parameter snapshots.
        environment_parameter_ref = state["environment_parameter_ref"]
        baseline_environment_scope = state["baseline_scope"]
        baseline_environment_value_digest = state["baseline_environment_value_digest"]
        expanded_environment_value_digest = state["expanded_environment_value_digest"]
        assert baseline_environment_scope.validate() == ()
        assert base_scope_template.validate() == ()
        assert (
            baseline_environment_scope.relation_basis_digest
            != base_scope_template.relation_basis_digest
        )
        counterfactual_scope = support["denial_scope"]
        counterfactual_snapshot = support["counterfactual_snapshot"]
        if (
            counterfactual_scope.tenant_ref != base_scope_template.tenant_ref
            or counterfactual_snapshot.tenant_ref != base_scope_template.tenant_ref
        ):
            raise AssertionError("counterfactual source frame must share the isolated relation tenant")

        relation_constraint = state["constraint"]
        if (
            relation_constraint not in base_scope_template.relation_constraints
            or relation_constraint.relation_kind.value != "ENVIRONMENT_DERIVATION"
            or participant_ref not in relation_constraint.participant_refs
            or denied_target_ref not in relation_constraint.participant_refs
        ):
            raise AssertionError(
                "R01 source denial must reuse the exact relation constraint "
                "committed by the fixture scope"
            )

        # Bind the element-denial test to the same live rule/evidence/scope
        # anchors as the existing V6 fixture. This remains a source-task
        # integration test, not a relation-root acceptance.
        from lcse_nextgen.relation_semantics import EcologicalEnvironmentParameterBoundaryV1
        denied_constraint_ref = "constraint:r01:element:delegated-agency"
        rule_snapshot = state["builder"].rule_store.snapshot()
        parameter_boundary = EcologicalEnvironmentParameterBoundaryV1.create(
            parameter_ref=environment_parameter_ref,
            baseline_value_digest=baseline_environment_value_digest,
            expanded_value_digest=expanded_environment_value_digest,
            baseline_scope_basis_digest=baseline_environment_scope.relation_basis_digest,
            expanded_scope_basis_digest=base_scope_template.relation_basis_digest,
            baseline_object_domain_digest=baseline_environment_scope.object_domain.snapshot_digest,
            expanded_object_domain_digest=base_scope_template.object_domain.snapshot_digest,
            baseline_evidence_snapshot_digest=state["bundle_evidence_snapshot"].snapshot_digest,
            expanded_evidence_snapshot_digest=state["bundle_evidence_snapshot"].snapshot_digest,
            baseline_rule_snapshot_digest=dict(baseline_environment_scope.parameter_digests)["rule_snapshot"],
            expanded_rule_snapshot_digest=dict(base_scope_template.parameter_digests)["rule_snapshot"],
            logic_layer_ref=base_scope_template.logic_layer_ref,
            precision_ref=base_scope_template.semantic_domain.precision_ref,
            limiting_standard_ref=base_scope_template.limiting_standard_ref,
            application_range_ref=base_scope_template.application_range_ref,
            time_window_ref=base_scope_template.time_window_ref,
            rank_ref=base_scope_template.rank_ref,
        )
        assert parameter_boundary.validate() == ()

        # Preserve the existing target-denial fixture for the environment
        # derivation binding. The element-denial frame gets a separate evidence
        # snapshot below; it must not inherit the target-removal semantics.
        denial_evidence_ref = support["denial_evidence_refs"][0]

        # Preserve the real relation scope and its artifact as the bundle base.
        # Only the counterfactual object/evidence domain is replaced; all
        # structural anchors and frozen rule/parameter snapshots are inherited
        # exactly from the real base scope.
        counterfactual_scope = replace(
            counterfactual_scope,
            tenant_ref=base_scope_template.tenant_ref,
            scope_id=base_scope_template.scope_id,
            anchor_ref=base_scope_template.anchor_ref,
            target_ref=base_scope_template.target_ref,
            target_contract_ref=base_scope_template.target_contract_ref,
            claim_ref=base_scope_template.claim_ref,
            related_claim_refs=counterfactual_scope.related_claim_refs,
            semantic_domain=base_scope_template.semantic_domain,
            rule_snapshot_ref=base_scope_template.rule_snapshot_ref,
            rule_version=base_scope_template.rule_version,
            assumptions=base_scope_template.assumptions,
            observation_limit_ref=base_scope_template.observation_limit_ref,
            maximum_converged_boundary_ref=base_scope_template.maximum_converged_boundary_ref,
            resource_budget_ref=base_scope_template.resource_budget_ref,
            parameter_digests=base_scope_template.parameter_digests,
            logic_layer_ref=base_scope_template.logic_layer_ref,
            limiting_standard_ref=base_scope_template.limiting_standard_ref,
            application_range_ref=base_scope_template.application_range_ref,
            time_window_ref=base_scope_template.time_window_ref,
            rank_ref=base_scope_template.rank_ref,
            scope_mode=base_scope_template.scope_mode,
        )
        # The source environment fixture signs its counterfactual-only denial
        # record and revocation receipt with a separate authority. The isolated
        # V6 checker trusts the authorities pinned in its own trust profile.
        # Re-attest this one denial fact under those exact configured trust
        # roots; leave the source P_ID evidence/receipt and all record payloads
        # unchanged. This ensures in-process and subprocess replay evaluate the
        # same frozen counterfactual evidence snapshot.
        from lcse_nextgen.evidence_store import EvidenceStoreSnapshot
        denial_record_for_target = next(
            item for item in counterfactual_snapshot.records
            if item.evidence_id == denial_evidence_ref
        )
        trusted_denial_evidence_receipt = state["pinned_profile"].evidence_verifier.sign(
            denial_record_for_target,
            verified_at=(now - timedelta(seconds=20)).isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
        )
        # The revocation receipt targets the original source evidence
        # removed by the counterfactual scope, not the newly added denial
        # record. Re-sign every revocation receipt in this isolated snapshot
        # under the exact verifier pinned by the V6 checker.
        # The revocation receipt targets the original source evidence
        # removed by the counterfactual scope, not the newly added denial
        # record. Re-sign every revocation receipt in this isolated snapshot
        # under the exact verifier pinned by the V6 checker.
        trusted_counterfactual_revocations = tuple(
            state["pinned_profile"].revocation_verifier.sign(
                item.evidence_id,
                item.reason_code,
                item.revoker_ref,
                item.revoked_at,
            )
            for item in counterfactual_snapshot.revocation_receipts
        )
        counterfactual_snapshot = replace(
            counterfactual_snapshot,
            verification_receipts=tuple(sorted(
                (
                    *(
                        item for item in counterfactual_snapshot.verification_receipts
                        if item.evidence_id != denial_evidence_ref
                    ),
                    trusted_denial_evidence_receipt,
                ),
                key=lambda item: item.evidence_id,
            )),
            revocation_receipts=trusted_counterfactual_revocations,
            snapshot_digest="",
        )
        counterfactual_snapshot = replace(
            counterfactual_snapshot,
            snapshot_digest=counterfactual_snapshot.computed_digest(),
        )
        assert counterfactual_snapshot.validate() == ()
        counterfactual_evidence_domain = type(
            counterfactual_scope.evidence_domain
        ).from_evidence_store_snapshot(
            counterfactual_snapshot,
            claim_ids=counterfactual_scope.claim_refs,
            scope_id=counterfactual_scope.scope_id,
        )
        counterfactual_scope = replace(
            counterfactual_scope,
            evidence_domain=counterfactual_evidence_domain,
        )
        assert counterfactual_scope.validate() == ()

        # Recompute the target-denial witness against the re-anchored target
        # frame; it remains separate from the participant-preserving A10-3
        # element-denial frame constructed immediately below.
        source_resolver = state["source_resolver"]
        target_denial_contract = _contract_for(
            counterfactual_scope,
            counterfactual_snapshot,
            state["participant_contracts"][participant_ref],
            state["contract_signer"],
            participant_ref,
        )
        target_denial_store = InMemoryPSIdentityTargetContractStore(
            counterfactual_scope.tenant_ref,
        )
        assert target_denial_store.put(target_denial_contract) is True
        target_denial_resolver = EvidenceBackedPSReductionSourceResolver(
            contract_store=target_denial_store,
            contract_verifier=source_resolver.contract_verifier,
            evidence_verifier=state["pinned_profile"].evidence_verifier,
            revocation_verifier=state["pinned_profile"].revocation_verifier,
            predicate_proposal_provider=getattr(
                source_resolver, "predicate_proposal_provider", None,
            ),
            proposal_batch_store=getattr(source_resolver, "proposal_batch_store", None),
        )
        target_denial_projector = SnapshotPSReductionProjector(target_denial_resolver)
        target_denial_projection = target_denial_projector.project(
            counterfactual_scope,
            counterfactual_snapshot,
            target_structure_ref=participant_ref,
            generation=None,
            now=now,
        )
        assert target_denial_projection.validate() == ()
        target_denial_generation = target_denial_projector.generation_for_projection(
            target_denial_projection,
        )
        target_denial_language_digest = digest({
            "language_ref": target_denial_projection.candidate_language_ref,
            "language_version": target_denial_projection.candidate_language_version,
            "manifest_digest": target_denial_generation.manifest.manifest_hash,
            "grammar_version": target_denial_generation.manifest.grammar_version,
            "generator_ref": target_denial_projection.candidate_generator_ref,
            "generator_version": target_denial_projection.candidate_generator_version,
            "complete": target_denial_projection.candidate_language_complete,
        })
        target_denial_selected_predicates = tuple(sorted(set(
            identity_record.certificate_payload["selected"]
        )))
        target_denial_universe = tuple(sorted(
            item.object_ref for item in counterfactual_scope.object_domain.entries
        ))
        target_denial_table = {
            candidate_ref: dict(values)
            for candidate_ref, values in target_denial_projection.truth_table
        }
        target_denial_truth_table = tuple(
            (
                candidate_ref,
                tuple(
                    (object_ref, target_denial_table[candidate_ref][object_ref])
                    for object_ref in target_denial_universe
                ),
            )
            for candidate_ref in target_denial_selected_predicates
        )
        target_denial_witness = EcologicalEnvironmentDenialWitnessV1.create(
            source_ref=participant_ref,
            target_ref=denied_target_ref,
            parameter_ref=parameter_boundary.parameter_ref,
            boundary_digest=parameter_boundary.boundary_digest,
            counterfactual_scope_digest=counterfactual_scope.scope_digest,
            counterfactual_evidence_snapshot_digest=counterfactual_snapshot.snapshot_digest,
            counterfactual_contract_ref=target_denial_contract.contract_ref,
            counterfactual_projection_digest=target_denial_projection.projection_digest,
            candidate_language_digest=target_denial_language_digest,
            selected_predicate_refs=target_denial_selected_predicates,
            universe=target_denial_universe,
            truth_table=target_denial_truth_table,
            denial_evidence_refs=tuple(sorted(set(
                support["denial_witness"].denial_evidence_refs
            ))),
        )
        assert target_denial_witness.validate() == ()

        # Construct a distinct A10-3 evidence frame. Unlike target denial, it
        # keeps every participant in the object universe and records denial of
        # this exact relation element as the cause of the source participant's
        # P_id collapse.
        target_denial_claim = next(
            item for item in counterfactual_snapshot.claims
            if item.claim_id == "claim:active:a-denied-by-b"
        )
        target_denial_record = next(
            item for item in counterfactual_snapshot.records
            if item.evidence_id == denial_evidence_ref
        )
        element_denial_claim = replace(
            target_denial_claim,
            claim_id="claim:active:a-denied-by-element",
        )
        element_denial_payload = dict(target_denial_record.payload)
        element_denial_payload.update({
            "claim_id": element_denial_claim.claim_id,
            "relation_ref": relation_constraint.relation_ref,
            "counterfactual_relation_ref": relation_constraint.relation_ref,
            "denied_target_ref": participant_ref,
            "denied_constraint_ref": denied_constraint_ref,
        })
        element_denial_record = replace(
            target_denial_record,
            evidence_id="evidence:a-denied-by-element",
            claim_id=element_denial_claim.claim_id,
            polarity="SUPPORTS",
            payload=element_denial_payload,
            payload_digest=digest(element_denial_payload),
            provenance_refs=tuple(target_denial_record.provenance_refs),
        )
        element_denial_receipt = state["source_resolver"].evidence_verifier.sign(
            element_denial_record,
            verified_at=next(
                item for item in counterfactual_snapshot.verification_receipts
                if item.evidence_id == denial_evidence_ref
            ).verified_at,
            expires_at=next(
                item for item in counterfactual_snapshot.verification_receipts
                if item.evidence_id == denial_evidence_ref
            ).expires_at,
        )
        original_source_record = next(
            item for item in state["bundle_evidence_snapshot"].records
            if item.evidence_id == "evidence:a"
        )
        original_target_revocation = next(
            item for item in counterfactual_snapshot.revocation_receipts
            if item.evidence_id == original_source_record.evidence_id
        )
        source_identity_evidence_refs = tuple(sorted({
            item.evidence_id for item in counterfactual_snapshot.revocation_receipts
        }))
        baseline_identity_evidence_refs = set(
            identity_record.certificate_payload["evidence_refs"]
        )
        if (
            not source_identity_evidence_refs
            or not set(source_identity_evidence_refs).issubset(baseline_identity_evidence_refs)
            or not set(source_identity_evidence_refs).issubset({
                item.evidence_id for item in state["bundle_evidence_snapshot"].records
            })
        ):
            raise AssertionError(
                "element denial must revoke an exact source P_id evidence subset"
            )
        from lcse_nextgen.evidence import HMACEvidenceRevocationVerifier
        element_revocation_authority = HMACEvidenceRevocationVerifier(
            b"two-pid-v6-evidence-revocation-key-32-bytes",
            "revocation-verifier:two-pid-v6",
        )
        element_revocations = tuple(
            element_revocation_authority.sign(
                evidence_ref,
                "COUNTERFACTUAL_RELATION_ELEMENT_DENIAL",
                original_target_revocation.revoker_ref,
                original_target_revocation.revoked_at,
            )
            for evidence_ref in source_identity_evidence_refs
        )
        element_counterfactual_snapshot = EvidenceStoreSnapshot(
            claims=tuple(sorted(
                (*counterfactual_snapshot.claims, element_denial_claim),
                key=lambda item: item.claim_id,
            )),
            records=tuple(sorted(
                (*counterfactual_snapshot.records, element_denial_record),
                key=lambda item: item.evidence_id,
            )),
            verification_receipts=tuple(sorted(
                (*counterfactual_snapshot.verification_receipts, element_denial_receipt),
                key=lambda item: item.evidence_id,
            )),
            snapshot_digest="",
            created_at=now.isoformat(),
            tenant_ref=base_scope_template.tenant_ref,
            revocation_receipts=element_revocations,
        )
        element_counterfactual_snapshot = replace(
            element_counterfactual_snapshot,
            snapshot_digest=element_counterfactual_snapshot.computed_digest(),
        )
        assert element_counterfactual_snapshot.validate() == ()
        element_counterfactual_scope = replace(
            base_scope_template,
            related_claim_refs=tuple(sorted(set(
                base_scope_template.related_claim_refs + (element_denial_claim.claim_id,)
            ))),
            relation_constraints=tuple(
                item for item in base_scope_template.relation_constraints
                if item.relation_ref != relation_constraint.relation_ref
            ),
        )
        element_evidence_domain = type(
            element_counterfactual_scope.evidence_domain
        ).from_evidence_store_snapshot(
            element_counterfactual_snapshot,
            claim_ids=element_counterfactual_scope.claim_refs,
            scope_id=element_counterfactual_scope.scope_id,
        )
        element_counterfactual_scope = replace(
            element_counterfactual_scope,
            evidence_domain=element_evidence_domain,
        )
        assert element_counterfactual_scope.validate() == ()

        from lcse_nextgen.relation_semantics import (
            EcologicalRelationConstraintElementProofInputV2,
            ecological_relation_assignment_digest,
            ecological_relation_precondition_basis_digest,
            ecological_relation_proof_obligation_kinds,
        )
        from lcse_nextgen.rules import rule_record_digest, rule_ref_for_record

        element_denial_proof_ref = "proof:counterfactual-denial:v6-element"
        element_constraint_proof_ref = "proof:rsn:element:derived:delegated-agency"
        element_minimality_proof_ref = "proof:00-rsn:element:minimal:delegated-agency"
        element_non_substitution_proof_ref = "proof:rsn:element:non-substitutable:delegated-agency"
        environment_parameter_proof_ref = "proof:environment-parameter:v6-element-replay"
        environment_target_denial_proof_ref = "proof:environment-target-denial:v6-element-replay"
        baseline_attestation = next(
            item for item in state["attestations"]
            if item.binding.source_kind == "P_ID_RECEIPT" and item.parent_proof_ref
        )
        baseline_parent_proof_ref = baseline_attestation.parent_proof_ref

        participant_refs = tuple(relation_constraint.participant_refs)
        participant_records = state["participant_records"]
        participant_identity_bindings = tuple(
            state["p_id_artifact"].participant_identity_bindings
        )
        participant_p_id_proof_refs = tuple(
            item.proof_ref for item in participant_identity_bindings
        )
        participant_projection_digests = tuple(sorted(
            (ref, participant_records[ref].projection_digest)
            for ref in participant_refs
        ))
        # This fixture exercises V6 frame transport/replay, not semantic
        # acceptance of exclusive participant boundaries. Reuse the actual
        # typed predicate declared in the frozen semantic snapshot; the
        # production role-binding unit must replace this shared fixture anchor
        # with independently proven participant-exclusive boundary mappings.
        boundary_predicate_refs = tuple(sorted(
            item.semantic_ref
            for item in base_scope_template.semantic_domain.bindings
            if item.kind == "PREDICATE"
            and item.semantic_ref.startswith("predicate:")
        ))
        if not boundary_predicate_refs:
            raise AssertionError("V6 element fixture requires a typed predicate anchor")
        source_boundary_bindings = tuple(
            (ref, boundary_predicate_refs[0]) for ref in participant_refs
        )

        local_rule = next(
            item for item in rule_snapshot.rules
            if rule_ref_for_record(item) == "rule:lcse.ecological.proof_reference.local"
        )
        local_rule_ref = rule_ref_for_record(local_rule)
        local_rule_digest = rule_record_digest(local_rule)
        counterfactual_relation_constraint_basis_digest = (
            ecological_relation_precondition_basis_digest(
                participant_refs=participant_refs,
                participant_p_id_proof_refs=participant_p_id_proof_refs,
                scope_digest=element_counterfactual_scope.relation_basis_digest,
                evidence_snapshot_digest=element_counterfactual_snapshot.snapshot_digest,
                domain_rule_snapshot_digest=rule_snapshot.snapshot_digest,
                parameter_boundary_digest=parameter_boundary.boundary_digest,
            )
        )
        element_binding = EcologicalRelationConstraintElementProofInputV2.create(
            relation_ref=relation_constraint.relation_ref,
            constraint_ref=denied_constraint_ref,
            constraint_rule_ref=local_rule_ref,
            constraint_rule_version=local_rule.version,
            constraint_rule_digest=local_rule_digest,
            participant_projection_digests=participant_projection_digests,
            source_boundary_bindings=source_boundary_bindings,
            constraint_proof_ref=element_constraint_proof_ref,
            minimality_proof_ref=element_minimality_proof_ref,
            non_substitution_proof_ref=element_non_substitution_proof_ref,
            candidate_language_digest=identity_receipt.candidate_language_digest,
            counterfactual_scope_digest=element_counterfactual_scope.scope_digest,
            counterfactual_evidence_snapshot_digest=element_counterfactual_snapshot.snapshot_digest,
            counterfactual_object_domain_digest=element_counterfactual_scope.object_domain.snapshot_digest,
            counterfactual_relation_constraint_basis_digest=counterfactual_relation_constraint_basis_digest,
            remaining_element_refs=(),
            ca_participant_refs=(participant_ref,),
            p_id_denial_proof_refs=(element_denial_proof_ref,),
            substitute_candidate_refs=(),
            p_id_denial_subject_bindings=((element_denial_proof_ref, participant_ref),),
        )
        assert element_binding.validate() == ()

        obligation_kinds = ecological_relation_proof_obligation_kinds(
            relation_constraint.relation_kind,
        )
        replaced_r01_roles = {
            "R01_RSN_ELEMENT_ESTABLISHMENT",
            "R01_RSN_ELEMENT_DENIAL_COLLAPSE",
            "R01_PARTICIPANT_P_ID_DENIAL",
            "R01_RSN_ELEMENT_NON_SUBSTITUTION",
            "R01_ENVIRONMENT_PARAMETER_ANCHOR",
            "R01_DERIVED_TARGET_P_ID_DENIAL",
        }
        r01_role_subject_refs = {
            key: value for key, value in state["local_refs_by_role_subject"].items()
            if key[0] not in replaced_r01_roles
        }
        r01_role_subject_refs.update({
            ("R01_SOURCE_CORE_PRESERVATION", participant_ref):
                baseline_parent_proof_ref,
            ("R01_RSN_ELEMENT_ESTABLISHMENT", element_binding.constraint_ref):
                element_constraint_proof_ref,
            ("R01_RSN_ELEMENT_DENIAL_COLLAPSE", element_binding.constraint_ref):
                element_minimality_proof_ref,
            ("R01_PARTICIPANT_P_ID_DENIAL", participant_ref):
                element_denial_proof_ref,
            ("R01_RSN_ELEMENT_NON_SUBSTITUTION", element_binding.constraint_ref):
                element_non_substitution_proof_ref,
            ("R01_ENVIRONMENT_PARAMETER_ANCHOR", parameter_boundary.parameter_ref):
                environment_parameter_proof_ref,
            ("R01_DERIVED_TARGET_P_ID_DENIAL", denied_target_ref):
                environment_target_denial_proof_ref,
        })
        required_proof_refs = tuple(sorted(set(
            r01_role_subject_refs.values()
        )))
        assert len(required_proof_refs) == 13
        new_constraint = replace(
            relation_constraint,
            proof_obligation_kinds=obligation_kinds,
            required_proof_refs=required_proof_refs,
            relation_constraint_element_bindings=(element_binding,),
            environment_parameter_ref=parameter_boundary.parameter_ref,
            environment_parameter_proof_ref=environment_parameter_proof_ref,
            parameter_boundary_digest=parameter_boundary.boundary_digest,
            environment_parameter_boundary=parameter_boundary,
            proof_target_assignment_digest="0" * 64,
        )
        new_constraint = replace(
            new_constraint,
            proof_target_assignment_digest=ecological_relation_assignment_digest(
                new_constraint.relation_kind,
                new_constraint.relation_constraint_basis_digest,
                new_constraint.proof_obligation_kinds,
                new_constraint.required_proof_refs,
                new_constraint.relation_constraint_element_bindings,
                new_constraint.environment_parameter_ref,
                new_constraint.environment_parameter_proof_ref,
                new_constraint.parameter_boundary_digest,
                new_constraint.environment_parameter_boundary,
            ),
        )
        base_scope_template = replace(
            base_scope_template,
            relation_constraints=(new_constraint,),
        )
        relation_constraint = new_constraint
        assert base_scope_template.validate() == ()

        denial_contract = _contract_for(
            element_counterfactual_scope,
            element_counterfactual_snapshot,
            state["participant_contracts"][participant_ref],
            state["contract_signer"],
            participant_ref,
        )
        denial_contract_store = InMemoryPSIdentityTargetContractStore(
            element_counterfactual_scope.tenant_ref,
        )
        assert denial_contract_store.put(denial_contract) is True
        source_resolver = state["source_resolver"]
        denial_resolver = EvidenceBackedPSReductionSourceResolver(
            contract_store=denial_contract_store,
            contract_verifier=source_resolver.contract_verifier,
            evidence_verifier=source_resolver.evidence_verifier,
            revocation_verifier=element_revocation_authority,
            predicate_proposal_provider=getattr(
                source_resolver, "predicate_proposal_provider", None,
            ),
            proposal_batch_store=getattr(source_resolver, "proposal_batch_store", None),
        )
        denial_projector = SnapshotPSReductionProjector(denial_resolver)
        denial_projection = denial_projector.project(
            element_counterfactual_scope,
            element_counterfactual_snapshot,
            target_structure_ref=participant_ref,
            generation=None,
            now=now,
        )
        assert denial_projection.validate() == ()
        denial_generation = denial_projector.generation_for_projection(
            denial_projection,
        )
        denial_language_digest = digest({
            "language_ref": denial_projection.candidate_language_ref,
            "language_version": denial_projection.candidate_language_version,
            "manifest_digest": denial_generation.manifest.manifest_hash,
            "grammar_version": denial_generation.manifest.grammar_version,
            "generator_ref": denial_projection.candidate_generator_ref,
            "generator_version": denial_projection.candidate_generator_version,
            "complete": denial_projection.candidate_language_complete,
        })
        selected_predicate_refs = tuple(sorted(set(
            identity_record.certificate_payload["selected"]
        )))
        assert denial_language_digest == identity_receipt.candidate_language_digest
        denial_universe = tuple(sorted(
            item.object_ref for item in element_counterfactual_scope.object_domain.entries
        ))
        denial_table = {
            candidate_ref: dict(values)
            for candidate_ref, values in denial_projection.truth_table
        }
        denial_truth_table = tuple(
            (
                candidate_ref,
                tuple(
                    (object_ref, denial_table[candidate_ref][object_ref])
                    for object_ref in denial_universe
                ),
            )
            for candidate_ref in selected_predicate_refs
        )
        denial_evidence_refs = (element_denial_record.evidence_id,)
        witness = EcologicalRelationElementDenialWitnessV1.create(
            source_ref=participant_ref,
            ca_participant_ref=participant_ref,
            relation_ref=relation_constraint.relation_ref,
            denied_constraint_ref=denied_constraint_ref,
            parameter_ref=parameter_boundary.parameter_ref,
            boundary_digest=parameter_boundary.boundary_digest,
            counterfactual_scope_digest=element_counterfactual_scope.scope_digest,
            counterfactual_evidence_snapshot_digest=element_counterfactual_snapshot.snapshot_digest,
            counterfactual_relation_constraint_basis_digest=(
                element_binding.counterfactual_relation_constraint_basis_digest
            ),
            counterfactual_relation_basis_digest=element_binding.counterfactual_relation_basis_digest,
            counterfactual_contract_ref=denial_contract.contract_ref,
            counterfactual_projection_digest=denial_projection.projection_digest,
            candidate_language_digest=denial_language_digest,
            selected_predicate_refs=selected_predicate_refs,
            universe=denial_universe,
            truth_table=denial_truth_table,
            denial_evidence_refs=denial_evidence_refs,
        )
        witness_issues = witness.validate()
        assert witness_issues == (), {
            "issues": witness_issues,
            "truth_table": [
                (candidate, [(obj, value.value) for obj, value in rows])
                for candidate, rows in denial_truth_table
            ],
            "selected_predicates": selected_predicate_refs,
            "records": [
                (
                    record.evidence_id, record.claim_id,
                    next(claim.subject_ref for claim in element_counterfactual_snapshot.claims
                         if claim.claim_id == record.claim_id),
                    next(claim.predicate_ref for claim in element_counterfactual_snapshot.claims
                         if claim.claim_id == record.claim_id),
                    getattr(record.polarity, "value", record.polarity), record.provenance_refs,
                )
                for record in element_counterfactual_snapshot.records
            ],
            "revocations": [
                (item.evidence_id, item.reason_code)
                for item in element_counterfactual_snapshot.revocation_receipts
            ],
            "denial_resolver_revocation_verifier": type(denial_resolver.revocation_verifier).__name__,
        }
        witness_body = witness.body()
        assert witness_body["counterfactual_contract_ref"] == denial_contract.contract_ref
        proof_ref = element_denial_proof_ref
        witness_payload = {
            key: value for key, value in witness_body.items()
            if key != "witness_digest"
        }
        witness_payload.update({
            "denied_constraint_ref": denied_constraint_ref,
            "counterfactual_relation_constraint_basis_digest":
                element_binding.counterfactual_relation_constraint_basis_digest,
            "counterfactual_relation_basis_digest":
                element_binding.counterfactual_relation_basis_digest,
        })
        witness_body = {
            **witness_payload,
            "witness_digest": digest(witness_payload),
        }

        preliminary_certificate = build_p_id_counterfactual_denial_certificate_v2(
            proof_ref=proof_ref,
            scope_digest=base_scope_template.to_local_scope().scope_digest,
            source_identity_certificate=source_identity_certificate,
            relation_ref=relation_constraint.relation_ref,
            denied_target_ref=participant_ref,
            counterfactual_contract_ref=denial_contract.contract_ref,
            counterfactual_contract_payload=denial_contract.to_payload(),
            counterfactual_scope_digest=element_counterfactual_scope.scope_digest,
            counterfactual_evidence_snapshot_digest=element_counterfactual_snapshot.snapshot_digest,
            counterfactual_projection_digest=denial_projection.projection_digest,
            candidate_language_digest=identity_receipt.candidate_language_digest,
            selected_predicate_refs=selected_predicate_refs,
            truth_table_digest=digest(witness_body["truth_table"]),
            denial_evidence_refs=denial_evidence_refs,
            evidence_refs=tuple(sorted(
                set(source_identity_certificate.evidence_refs)
                | set(witness.denial_evidence_refs)
            )),
            witness_body=witness_body,
            checker_version=identity_receipt.checker_version,
            p_id_reference_rule_digest=p_id_binding.rule_digest,
            created_at=now.isoformat(),
            denied_constraint_ref=denied_constraint_ref,
            counterfactual_relation_constraint_basis_digest=(
                element_binding.counterfactual_relation_constraint_basis_digest
            ),
            counterfactual_relation_basis_digest=(
                element_binding.counterfactual_relation_basis_digest
            ),
        )
        root_node = next(
            item for item in preliminary_certificate.nodes
            if item.node_ref == preliminary_certificate.root_node_ref
        )
        source_target_contract = state["local_authority"].sign(
            tenant_ref=base_scope_template.tenant_ref,
            scope_id=base_scope_template.scope_id,
            target_ref=base_scope_template.target_ref,
            semantic_version=base_scope_template.semantic_domain.semantic_version,
            expected_structure_ref=root_node.output_structure["structure_ref"],
            expected_effect=root_node.output_structure["effect"],
            expected_assignment_digest=digest(root_node.output_structure["assignment"]),
            required_assumption_refs=preliminary_certificate.assumption_refs,
            required_proof_refs=(),
            required_identity_target_refs=(participant_ref,),
            relation_constraint_assignment_digest=relation_constraint.proof_target_assignment_digest,
            ecological_relation_artifact_digest="",
            issued_at=(now - timedelta(minutes=1)).isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
        )
        source_parameters = dict(base_scope_template.parameter_digests)
        source_parameters["target_contract"] = digest(source_target_contract.contract_ref)
        source_scope_snapshot = replace(
            base_scope_template,
            target_contract_ref=source_target_contract.contract_ref,
            parameter_digests=tuple(sorted(source_parameters.items())),
        )
        new_scope_snapshot = None
        source_scope = source_scope_snapshot.to_local_scope()
        new_scope = None
        denial_certificate = replace(
            preliminary_certificate,
            scope_digest=source_scope.scope_digest,
        )
        assert denial_certificate.validate() == ()

        from lcse_nextgen.ecological_relation_replay import (
            EcologicalEnvironmentDenialProofBinding,
            EcologicalEnvironmentDerivationArtifactBinding,
            EcologicalProofObligationBinding,
            EcologicalProofReferenceBinding,
            EcologicalRelationProofArtifact,
            seal_ecological_relation_proof_artifact,
        )
        environment_witness = EcologicalEnvironmentDenialWitnessV1.create(
            source_ref=participant_ref,
            target_ref=denied_target_ref,
            parameter_ref=parameter_boundary.parameter_ref,
            boundary_digest=parameter_boundary.boundary_digest,
            counterfactual_scope_digest=target_denial_witness.counterfactual_scope_digest,
            counterfactual_evidence_snapshot_digest=(
                target_denial_witness.counterfactual_evidence_snapshot_digest
            ),
            counterfactual_contract_ref=target_denial_witness.counterfactual_contract_ref,
            counterfactual_projection_digest=target_denial_witness.counterfactual_projection_digest,
            candidate_language_digest=target_denial_witness.candidate_language_digest,
            selected_predicate_refs=target_denial_witness.selected_predicate_refs,
            universe=target_denial_witness.universe,
            truth_table=target_denial_witness.truth_table,
            denial_evidence_refs=target_denial_witness.denial_evidence_refs,
        )
        assert environment_witness.validate() == ()
        environment_binding = EcologicalEnvironmentDerivationArtifactBinding(
            source_ref=participant_ref,
            target_refs=(denied_target_ref,),
            parameter_boundary_body=parameter_boundary.body(),
            baseline_parent_proof_ref=baseline_parent_proof_ref,
            baseline_source_proof_ref=baseline_attestation.binding.proof_ref,
            baseline_source_receipt_ref=baseline_attestation.binding.source_receipt_ref,
            baseline_source_contract_ref=baseline_attestation.binding.source_contract_ref,
            baseline_source_scope_digest=baseline_attestation.binding.source_scope_digest,
            baseline_source_certificate_digest=baseline_attestation.binding.source_certificate_digest,
            baseline_candidate_language_digest=baseline_attestation.identity_record.receipt.candidate_language_digest,
            baseline_source_projection_digest=baseline_attestation.identity_record.projection_digest,
            expanded_source_projection_digest=participant_records[participant_ref].projection_digest,
            target_projection_digests=(
                (denied_target_ref, participant_records[denied_target_ref].projection_digest),
            ),
            denial_witness_bindings=(
                EcologicalEnvironmentDenialProofBinding(
                    target_ref=denied_target_ref,
                    proof_ref=environment_target_denial_proof_ref,
                    witness_body=environment_witness.body(),
                ),
            ),
        )

        from lcse_nextgen.ecological_relation_replay import (
            ecological_proof_reference_output_v2,
        )
        proof_reference_bindings = list(
            state["p_id_artifact"].proof_reference_bindings
        )
        existing_proof_refs = {
            item.proof_ref for item in proof_reference_bindings
        }
        role_subject_by_ref = {
            proof_ref: (role, subject)
            for (role, subject), proof_ref in r01_role_subject_refs.items()
        }
        role_subject_by_ref.update({
            item.proof_ref: ("PARTICIPANT_P_ID_IDENTITY", item.participant_ref)
            for item in participant_identity_bindings
        })
        for required_ref in required_proof_refs:
            if required_ref in existing_proof_refs:
                continue
            # The environment A→B denial is not the A10-3 element-denial
            # proof. Until the latter is independently built and replayed,
            # its relation-artifact reference stays explicitly pending.
            source_certificate_digest = digest({
                "proof_ref": required_ref,
                "scope": base_scope_template.scope_digest,
                "source_state": (
                    "pending-a10-3-element-denial"
                    if required_ref == element_denial_proof_ref
                    else "synthetic-local-role-fixture"
                ),
            })
            source_contract_ref = "proof-target-contract:" + digest({
                "proof_ref": required_ref,
                "scope": base_scope_template.scope_digest,
                "source_state": "pending-or-synthetic-test-binding",
            })
            role_subject = role_subject_by_ref.get(required_ref, ("", ""))
            provisional = EcologicalProofReferenceBinding(
                proof_ref=required_ref,
                source_kind="LOCAL_PROOF_CERTIFICATE",
                participant_ref="",
                source_scope_digest=base_scope_template.to_local_scope().scope_digest,
                source_certificate_digest=source_certificate_digest,
                source_contract_ref=source_contract_ref,
                source_receipt_ref="",
                certificate_node_ref=(
                    "proof-node:ecological-proof-reference:" + digest(required_ref)
                ),
                rule_ref=local_rule_ref,
                rule_version=local_rule.version,
                rule_digest=local_rule_digest,
                expected_output_digest="0" * 64,
                semantic_role=role_subject[0],
                subject_ref=role_subject[1],
            )
            proof_reference_bindings.append(replace(
                provisional,
                expected_output_digest=digest(
                    ecological_proof_reference_output_v2(provisional)
                ),
            ))
        # Existing P_ID/source-DAG references can overlap a role ref. Apply
        # the authoritative role/subject mapping after unioning both sources,
        # rather than allowing an earlier generic binding to shadow it.
        rebound_role_bindings = []
        for item in proof_reference_bindings:
            role_subject = role_subject_by_ref.get(item.proof_ref)
            if role_subject is None:
                rebound_role_bindings.append(item)
                continue
            provisional = replace(
                item,
                semantic_role=role_subject[0],
                subject_ref=role_subject[1],
                expected_output_digest="0" * 64,
            )
            rebound_role_bindings.append(replace(
                provisional,
                expected_output_digest=digest(
                    ecological_proof_reference_output_v2(provisional)
                ),
            ))
        proof_reference_bindings = rebound_role_bindings
        proof_reference_bindings = tuple(sorted(
            proof_reference_bindings, key=lambda item: item.proof_ref,
        ))

        element_obligation_refs = {
            "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": (element_constraint_proof_ref,),
            "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": (element_constraint_proof_ref,),
            "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": tuple(sorted((
                element_minimality_proof_ref, element_denial_proof_ref,
            ))),
            "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": (
                element_non_substitution_proof_ref,
            ),
        }
        element_refs = set().union(*(
            set(refs) for refs in element_obligation_refs.values()
        ))
        other_refs = tuple(sorted(set(required_proof_refs) - element_refs))
        other_obligation_kinds = tuple(
            kind for kind in obligation_kinds
            if kind not in element_obligation_refs
        )
        obligation_bindings = []
        for kind in obligation_kinds:
            refs = element_obligation_refs.get(
                kind,
                other_refs if other_obligation_kinds and kind == other_obligation_kinds[0] else (),
            )
            rule_ref = "rule:lcse.ecological.obligation:" + digest(kind)[:20]
            obligation_bindings.append(EcologicalProofObligationBinding(
                obligation_kind=kind,
                certificate_node_refs=(
                    "proof-node:r01-element-replay-obligation:" + kind.lower(),
                ),
                rule_refs=(rule_ref,),
                rule_versions=("1.0.0",),
                rule_digests=(digest({
                    "rule_ref": rule_ref, "rule_version": "1.0.0",
                }),),
                required_proof_refs=tuple(sorted(refs)),
                expected_effect="ECOLOGICAL_OBLIGATION:" + kind + ":PROVEN",
                expected_output_digests=(digest({
                    "obligation_kind": kind,
                    "required_proof_refs": tuple(sorted(refs)),
                }),),
            ))

        element_artifact = EcologicalRelationProofArtifact(
            tenant_ref=base_scope_template.tenant_ref,
            scope_id=base_scope_template.scope_id,
            relation_ref=relation_constraint.relation_ref,
            relation_kind=relation_constraint.relation_kind,
            participant_refs=participant_refs,
            relation_constraint_basis_digest=relation_constraint.relation_constraint_basis_digest,
            proof_target_assignment_digest=relation_constraint.proof_target_assignment_digest,
            proof_obligation_kinds=obligation_kinds,
            required_proof_refs=required_proof_refs,
            scope_basis_digest=base_scope_template.relation_basis_digest,
            evidence_snapshot_digest=state["bundle_evidence_snapshot"].snapshot_digest,
            rule_snapshot_digest=rule_snapshot.snapshot_digest,
            certificate_digest=digest({
                "schema": "r01-element-denial-source-task-artifact/1",
                "relation_ref": relation_constraint.relation_ref,
            }),
            obligation_bindings=tuple(obligation_bindings),
            participant_identity_bindings=tuple(
                state["p_id_artifact"].participant_identity_bindings
            ),
            proof_reference_bindings=proof_reference_bindings,
            scope_snapshot_digest="",
            schema_version="lcse-ecological-relation-proof/6",
            environment_derivation_binding=environment_binding,
            relation_constraint_element_bindings_digest=digest([
                element_binding.body()
            ]),
        )
        element_artifact = seal_ecological_relation_proof_artifact(element_artifact)
        assert element_artifact.validate() == ()

        relation_target_contract = state["local_authority"].sign(
            tenant_ref=base_scope_template.tenant_ref,
            scope_id=base_scope_template.scope_id,
            target_ref=base_scope_template.target_ref,
            semantic_version=base_scope_template.semantic_domain.semantic_version,
            expected_structure_ref=state["target_contract"].expected_structure_ref,
            expected_effect="ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN",
            expected_assignment_digest=state["target_contract"].expected_assignment_digest,
            required_assumption_refs=(),
            required_proof_refs=required_proof_refs,
            required_identity_target_refs=participant_refs,
            relation_constraint_assignment_digest=relation_constraint.proof_target_assignment_digest,
            ecological_relation_artifact_digest=element_artifact.content_digest,
            issued_at=(now - timedelta(minutes=1)).isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
        )
        state["builder"].target_contract_store.contracts[
            relation_target_contract.contract_ref
        ] = relation_target_contract
        state["builder"].ecological_relation_artifact_store = type(
            "ElementArtifactStore",
            (),
            {"get_by_digest": lambda self, value: (
                element_artifact if value == element_artifact.content_digest else None
            )},
        )()
        new_parameters = dict(base_scope_template.parameter_digests)
        new_parameters["target_contract"] = digest(relation_target_contract.contract_ref)
        new_scope_snapshot = replace(
            base_scope_template,
            target_contract_ref=relation_target_contract.contract_ref,
            parameter_digests=tuple(sorted(new_parameters.items())),
        )
        new_scope = new_scope_snapshot.to_local_scope()

        assert state["builder"].rule_store.snapshot().snapshot_digest == (
            dict(base_scope_template.parameter_digests)["rule_snapshot"]
        )

        state["builder"].target_contract_store.contracts[
            source_target_contract.contract_ref
        ] = source_target_contract
        state["builder"].scope_snapshot_provider.snapshots[
            "open-domain-scope-sha256:" + source_scope_snapshot.scope_digest
        ] = source_scope_snapshot
        state["builder"].scope_snapshot_provider.snapshots[
            "open-domain-scope-sha256:" + new_scope_snapshot.scope_digest
        ] = new_scope_snapshot
        state["builder"].evidence_store.scoped_snapshots[
            (new_scope_snapshot.scope_id, new_scope_snapshot.claim_refs)
        ] = state["bundle_evidence_snapshot"]

        frame = EcologicalRelationElementCounterfactualFrameV1(
            relation_ref=relation_constraint.relation_ref,
            denied_target_ref=participant_ref,
            base_scope_digest=new_scope_snapshot.scope_digest,
            scope_snapshot_ref=(
                "open-domain-scope-sha256:" + element_counterfactual_scope.scope_digest
            ),
            scope_snapshot=element_counterfactual_scope,
            evidence_snapshot=element_counterfactual_snapshot,
            denied_constraint_ref=denied_constraint_ref,
            remaining_element_refs=element_binding.remaining_element_refs,
            counterfactual_relation_constraint_basis_digest=(
                element_binding.counterfactual_relation_constraint_basis_digest
            ),
            counterfactual_relation_basis_digest=(
                element_binding.counterfactual_relation_basis_digest
            ),
        )
        assert frame.validate() == ()
        state["builder"].scope_snapshot_provider.snapshots[
            frame.scope_snapshot_ref
        ] = frame.scope_snapshot
        state["builder"].evidence_store.counterfactual_snapshots[
            (frame.scope_snapshot.scope_id, frame.scope_snapshot.claim_refs)
        ] = frame.evidence_snapshot

        denial_node = next(
            item for item in denial_certificate.nodes
            if item.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
        )
        parent_node = next(
            item for item in denial_certificate.nodes
            if item.node_ref in denial_node.input_node_refs
        )
        nested_binding = EcologicalProofReferenceBinding(
            proof_ref=direct_attestation.binding.proof_ref,
            source_kind="P_ID_RECEIPT",
            participant_ref=direct_attestation.binding.participant_ref,
            source_scope_digest=direct_attestation.binding.source_scope_digest,
            source_certificate_digest=direct_attestation.binding.source_certificate_digest,
            source_contract_ref=direct_attestation.binding.source_contract_ref,
            source_receipt_ref=direct_attestation.binding.source_receipt_ref,
            certificate_node_ref=parent_node.node_ref,
            rule_ref=parent_node.rule_ref,
            rule_version=parent_node.rule_version,
            rule_digest=parent_node.rule_digest,
            expected_output_digest=parent_node.output_digest,
        )
        assert state["scope"].to_identity_local_scope(
            participant_ref
        ).scope_digest == identity_receipt.scope_digest
        assert state["bundle_evidence_snapshot"].snapshot_digest == (
            identity_receipt.source_evidence_snapshot_digest
        )
        nested_attestation = replace(
            direct_attestation,
            schema_version="lcse-ecological-proof-reference-attestation/2",
            binding=nested_binding,
            parent_proof_ref=proof_ref,
            source_scope_snapshot=state["scope"],
            source_evidence_snapshot=state["bundle_evidence_snapshot"],
        )
        assert nested_attestation.validate() == ()

        proof = LocalProofRecord(
            proof_ref=proof_ref,
            scope=source_scope,
            proof_kind=ProofKind.STRUCTURAL_IDENTITY,
            dependency_refs=(),
            evidence_refs=denial_certificate.evidence_refs,
            assumption_refs=denial_certificate.assumption_refs,
            certificate_digest=denial_certificate.certificate_digest,
            checker_version=state["source_checker_version"],
            instance_ref=participant_ref,
        )
        plan = build_proof_revalidation_plan(
            (proof,),
            ScopeExpansionDelta(new_scope),
            now=now,
            force_revalidate_refs=(proof_ref,),
        )
        task = plan.tasks[0]
        artifact_constraint = next(
            item for item in new_scope_snapshot.relation_constraints
            if item.relation_ref == relation_constraint.relation_ref
        )
        boundary_diagnostics = {
            "constraint_boundary_equal": (
                artifact_constraint.environment_parameter_boundary.body()
                == dict(environment_binding.parameter_boundary_body)
            ),
            "constraint_parameter_ref_equal": (
                artifact_constraint.environment_parameter_ref
                == environment_binding.parameter_ref
            ),
            "constraint_boundary_digest_equal": (
                artifact_constraint.parameter_boundary_digest
                == environment_binding.parameter_boundary_digest
            ),
            "expanded_scope_basis_equal": (
                environment_binding.parameter_boundary_body["expanded_scope_basis_digest"]
                == element_artifact.scope_basis_digest
                == new_scope_snapshot.relation_basis_digest
            ),
            "expanded_evidence_equal": (
                environment_binding.parameter_boundary_body["expanded_evidence_snapshot_digest"]
                == element_artifact.evidence_snapshot_digest
                == state["bundle_evidence_snapshot"].snapshot_digest
            ),
            "expanded_rule_equal": (
                environment_binding.parameter_boundary_body["expanded_rule_snapshot_digest"]
                == element_artifact.rule_snapshot_digest
                == dict(new_scope_snapshot.parameter_digests)["rule_snapshot"]
            ),
        }
        assert all(boundary_diagnostics.values()), boundary_diagnostics
        bundle = state["builder"].build(
            plan,
            task,
            proof,
            denial_certificate,
            ecological_proof_reference_attestations=(nested_attestation,),
            ecological_counterfactual_frames=(frame,),
        )
        assert bundle.validate() == ()
        # Expose the exact independently replayed source bundle to downstream
        # coordinator integration by its immutable proof reference.
        state["source_bundles"][proof_ref] = bundle

        def _bundle_with_frame(frame_value):
            candidate = replace(
                bundle,
                ecological_counterfactual_frames=(frame_value,),
                bundle_digest="",
            )
            return replace(candidate, bundle_digest=digest(candidate.body()))

        tampered_constraint_ref = "constraint:r01:element:tampered"
        tampered_constraint_basis = digest({
            "schema": "lcse-rsn-counterfactual-relation-basis/1",
            "relation_ref": frame.relation_ref,
            "denied_constraint_ref": tampered_constraint_ref,
            "remaining_element_refs": frame.remaining_element_refs,
            "counterfactual_relation_constraint_basis_digest":
                frame.counterfactual_relation_constraint_basis_digest,
            "counterfactual_scope_digest": frame.scope_snapshot.scope_digest,
            "counterfactual_evidence_snapshot_digest":
                frame.evidence_snapshot.snapshot_digest,
        })
        tampered_constraint_frame = replace(
            frame,
            denied_constraint_ref=tampered_constraint_ref,
            counterfactual_relation_basis_digest=tampered_constraint_basis,
        )
        assert tampered_constraint_frame.validate() == ()
        assert "PROOF_REPLAY_BUNDLE_ELEMENT_FRAME_BINDING_MISMATCH" in (
            _bundle_with_frame(tampered_constraint_frame).validate()
        )

        tampered_constraint_basis_digest = "0" * 64
        tampered_relation_basis_digest = digest({
            "schema": "lcse-rsn-counterfactual-relation-basis/1",
            "relation_ref": frame.relation_ref,
            "denied_constraint_ref": frame.denied_constraint_ref,
            "remaining_element_refs": frame.remaining_element_refs,
            "counterfactual_relation_constraint_basis_digest":
                tampered_constraint_basis_digest,
            "counterfactual_scope_digest": frame.scope_snapshot.scope_digest,
            "counterfactual_evidence_snapshot_digest":
                frame.evidence_snapshot.snapshot_digest,
        })
        tampered_basis_frame = replace(
            frame,
            counterfactual_relation_constraint_basis_digest=(
                tampered_constraint_basis_digest
            ),
            counterfactual_relation_basis_digest=tampered_relation_basis_digest,
        )
        assert tampered_basis_frame.validate() == ()
        assert "PROOF_REPLAY_BUNDLE_ELEMENT_FRAME_BINDING_MISMATCH" in (
            _bundle_with_frame(tampered_basis_frame).validate()
        )

        tampered_evidence_snapshot = replace(
            frame.evidence_snapshot,
            snapshot_digest="0" * 64,
        )
        tampered_evidence_frame = replace(
            frame, evidence_snapshot=tampered_evidence_snapshot,
        )
        evidence_issues = _bundle_with_frame(tampered_evidence_frame).validate()
        assert "PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_FRAMES_INVALID" in evidence_issues

        roundtripped_bundle = ProofReplayInputBundle.from_payload(bundle.to_payload())
        assert isinstance(
            roundtripped_bundle.ecological_counterfactual_frames[0],
            EcologicalRelationElementCounterfactualFrameV1,
        )
        assert roundtripped_bundle.ecological_counterfactual_frames[0] == frame
        assert roundtripped_bundle.to_payload() == bundle.to_payload()
        assert roundtripped_bundle.validate() == ()
        import copy
        tampered_environment_binding = copy.deepcopy(bundle.to_payload())
        tampered_environment_binding["ecological_relation_artifacts"][0][
            "environment_derivation_binding"
        ]["parameter_boundary_digest"] = "0" * 64
        with pytest.raises(
            ValueError,
            match="PROOF_REPLAY_BUNDLE_ENVIRONMENT_BINDING_DERIVED_FIELD_MISMATCH",
        ):
            ProofReplayInputBundle.from_payload(tampered_environment_binding)
        profile = state["pinned_profile"]
        source_attestation_status = profile._verify_p_id_attestation(
            roundtripped_bundle, nested_attestation, now,
        )
        assert source_attestation_status is True, profile._last_p_id_attestation_error
        denial_node = denial_certificate.nodes[-1]
        source_reference_node = denial_certificate.nodes[0]
        source_proof_ref = denial_node.output_structure["assignment"][
            "source_identity_proof_ref"
        ]
        source_identity_service = profile._verified_p_id_identity_services[
            source_proof_ref
        ]
        direct_denial_result = PIdIdentityProofNodeVerifier(
            source_identity_service,
        ).verify_counterfactual_denial_node(
            denial_node,
            source_reference_node,
            scope_snapshot=frame.scope_snapshot,
            evidence_snapshot=frame.evidence_snapshot,
            claim=next(
                item for item in frame.evidence_snapshot.claims
                if item.claim_id == denial_node.claim_ref
            ),
            denied_constraint_ref=frame.denied_constraint_ref,
            counterfactual_relation_constraint_basis_digest=(
                frame.counterfactual_relation_constraint_basis_digest
            ),
            counterfactual_relation_basis_digest=(
                frame.counterfactual_relation_basis_digest
            ),
            now=now,
        )
        assert direct_denial_result.status == "PROVEN", direct_denial_result.issues
        decision = state["worker"].check_with_bundle(
            plan,
            task,
            proof,
            denial_certificate,
            bundle,
            idempotency_key=task.task_id,
            heartbeat=lambda: None,
        )
        assert decision.status is ProofRevalidationStatus.PASS, decision
        assert decision.input_bundle_digest == bundle.bundle_digest
        observed["decision"] = decision

        # Turn this exact independently replayed A10-3 participant-denial
        # certificate into a role/subject-bound source attestation, then feed
        # it through the production R01 element-denial verifier.
        from lcse_nextgen.ecological_proof_reference_attestations import (
            EcologicalProofReferenceAttestation,
        )
        from lcse_nextgen.ecological_relation_semantics import (
            _verify_r01_element_denial_source,
        )
        denial_root = next(
            item for item in denial_certificate.nodes
            if item.node_ref == denial_certificate.root_node_ref
        )
        local_denial_binding = EcologicalProofReferenceBinding(
            proof_ref=proof.proof_ref,
            source_kind="LOCAL_PROOF_CERTIFICATE",
            participant_ref="",
            source_scope_digest=proof.scope.scope_digest,
            source_certificate_digest=denial_certificate.certificate_digest,
            source_contract_ref=source_target_contract.contract_ref,
            source_receipt_ref="",
            certificate_node_ref=denial_root.node_ref,
            rule_ref=denial_root.rule_ref,
            rule_version=denial_root.rule_version,
            rule_digest=denial_root.rule_digest,
            expected_output_digest=denial_root.output_digest,
            source_root_output_digest=denial_root.output_digest,
            semantic_role="R01_PARTICIPANT_P_ID_DENIAL",
            subject_ref=participant_ref,
        )
        source_replay_receipt = state["source_signer"].sign(
            task,
            status=decision.status,
            checker_version=state["source_checker_version"],
            issued_at=(now - timedelta(minutes=1)).isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
            certificate_digest=proof.certificate_digest,
            dependency_refs=proof.dependency_refs,
            evidence_refs=proof.evidence_refs,
            assumption_refs=proof.assumption_refs,
            checker_ref=state["source_checker_ref"],
            input_bundle_digest=bundle.bundle_digest,
        )
        local_denial_attestation = EcologicalProofReferenceAttestation(
            relation_ref=relation_constraint.relation_ref,
            binding=local_denial_binding,
            parent_proof_ref="",
            source_proof=proof,
            source_certificate=denial_certificate,
            source_scope_snapshot=source_scope_snapshot,
            source_target_contract=source_target_contract,
            source_revalidation_task=task,
            source_revalidation_receipt=source_replay_receipt,
            source_revalidation_scope=plan.new_scope,
            source_replay_bundle_digest=bundle.bundle_digest,
            schema_version="lcse-ecological-proof-reference-attestation/4",
        )
        assert local_denial_attestation.validate() == ()
        identity_bindings_by_participant = {
            item.participant_ref: item for item in participant_identity_bindings
        }
        denial_verified, denial_issue = _verify_r01_element_denial_source(
            proof_ref=proof.proof_ref,
            participant_ref=participant_ref,
            element=element_binding,
            relation_ref=relation_constraint.relation_ref,
            constraint=relation_constraint,
            direct_attestations={proof.proof_ref: local_denial_attestation},
            verified_proof_refs={proof.proof_ref},
            participant_identity_bindings=identity_bindings_by_participant,
            participant_identity_evidence={
                participant_ref: (
                    state["participant_contracts"][participant_ref],
                    identity_record,
                ),
            },
        )
        assert denial_verified is True, denial_issue
        observed["element_denial_attestation"] = local_denial_attestation

        # Independently replay the derived-target P_ID denial against the
        # re-anchored environment witness. This is deliberately distinct from
        # the A10-3 element-denial proof above.
        from lcse_nextgen.proof_replay_bundle import EcologicalCounterfactualFrameV1

        target_denial_witness_body = environment_witness.body()
        target_denial_preliminary_certificate = (
            build_p_id_counterfactual_denial_certificate_v2(
                proof_ref=environment_target_denial_proof_ref,
                scope_digest=base_scope_template.to_local_scope().scope_digest,
                source_identity_certificate=source_identity_certificate,
                relation_ref=relation_constraint.relation_ref,
                denied_target_ref=denied_target_ref,
                counterfactual_contract_ref=target_denial_contract.contract_ref,
                counterfactual_contract_payload=target_denial_contract.to_payload(),
                counterfactual_scope_digest=counterfactual_scope.scope_digest,
                counterfactual_evidence_snapshot_digest=counterfactual_snapshot.snapshot_digest,
                counterfactual_projection_digest=environment_witness.counterfactual_projection_digest,
                candidate_language_digest=environment_witness.candidate_language_digest,
                selected_predicate_refs=environment_witness.selected_predicate_refs,
                truth_table_digest=digest(target_denial_witness_body["truth_table"]),
                denial_evidence_refs=environment_witness.denial_evidence_refs,
                evidence_refs=tuple(sorted(
                    set(source_identity_certificate.evidence_refs)
                    | set(environment_witness.denial_evidence_refs)
                )),
                witness_body=target_denial_witness_body,
                checker_version=identity_receipt.checker_version,
                p_id_reference_rule_digest=p_id_binding.rule_digest,
                created_at=now.isoformat(),
            )
        )
        target_denial_root = next(
            item for item in target_denial_preliminary_certificate.nodes
            if item.node_ref == target_denial_preliminary_certificate.root_node_ref
        )
        target_denial_source_contract = state["local_authority"].sign(
            tenant_ref=base_scope_template.tenant_ref,
            scope_id=base_scope_template.scope_id,
            target_ref=base_scope_template.target_ref,
            semantic_version=base_scope_template.semantic_domain.semantic_version,
            expected_structure_ref=target_denial_root.output_structure["structure_ref"],
            expected_effect=target_denial_root.output_structure["effect"],
            expected_assignment_digest=digest(target_denial_root.output_structure["assignment"]),
            required_assumption_refs=target_denial_preliminary_certificate.assumption_refs,
            required_proof_refs=(),
            required_identity_target_refs=(participant_ref,),
            relation_constraint_assignment_digest=relation_constraint.proof_target_assignment_digest,
            ecological_relation_artifact_digest="",
            issued_at=(now - timedelta(minutes=1)).isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
        )
        target_denial_source_parameters = dict(base_scope_template.parameter_digests)
        target_denial_source_parameters["target_contract"] = digest(
            target_denial_source_contract.contract_ref
        )
        target_denial_source_scope_snapshot = replace(
            base_scope_template,
            target_contract_ref=target_denial_source_contract.contract_ref,
            parameter_digests=tuple(sorted(target_denial_source_parameters.items())),
        )
        target_denial_source_scope = target_denial_source_scope_snapshot.to_local_scope()
        target_denial_certificate = replace(
            target_denial_preliminary_certificate,
            scope_digest=target_denial_source_scope.scope_digest,
        )
        assert target_denial_certificate.validate() == ()
        target_denial_source_proof = LocalProofRecord(
            proof_ref=environment_target_denial_proof_ref,
            scope=target_denial_source_scope,
            proof_kind=ProofKind.STRUCTURAL_IDENTITY,
            dependency_refs=(),
            evidence_refs=target_denial_certificate.evidence_refs,
            assumption_refs=target_denial_certificate.assumption_refs,
            certificate_digest=target_denial_certificate.certificate_digest,
            checker_version=state["source_checker_version"],
            instance_ref=participant_ref,
        )
        target_denial_plan = build_proof_revalidation_plan(
            (target_denial_source_proof,),
            ScopeExpansionDelta(new_scope),
            now=now,
            force_revalidate_refs=(environment_target_denial_proof_ref,),
        )
        target_denial_task = target_denial_plan.tasks[0]
        target_denial_frame = EcologicalCounterfactualFrameV1(
            relation_ref=relation_constraint.relation_ref,
            denied_target_ref=denied_target_ref,
            base_scope_digest=new_scope_snapshot.scope_digest,
            scope_snapshot_ref=(
                "open-domain-scope-sha256:" + counterfactual_scope.scope_digest
            ),
            scope_snapshot=counterfactual_scope,
            evidence_snapshot=counterfactual_snapshot,
        )
        assert target_denial_frame.validate() == ()
        state["builder"].target_contract_store.contracts[
            target_denial_source_contract.contract_ref
        ] = target_denial_source_contract
        state["builder"].scope_snapshot_provider.snapshots[
            "open-domain-scope-sha256:" + target_denial_source_scope_snapshot.scope_digest
        ] = target_denial_source_scope_snapshot
        state["builder"].scope_snapshot_provider.snapshots[
            target_denial_frame.scope_snapshot_ref
        ] = target_denial_frame.scope_snapshot
        state["builder"].evidence_store.counterfactual_snapshots[
            (
                target_denial_frame.scope_snapshot.scope_id,
                target_denial_frame.scope_snapshot.claim_refs,
            )
        ] = target_denial_frame.evidence_snapshot

        target_denial_node = next(
            item for item in target_denial_certificate.nodes
            if item.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
        )
        target_denial_parent_node = next(
            item for item in target_denial_certificate.nodes
            if item.node_ref in target_denial_node.input_node_refs
        )
        target_denial_nested_binding = EcologicalProofReferenceBinding(
            proof_ref=direct_attestation.binding.proof_ref,
            source_kind="P_ID_RECEIPT",
            participant_ref=direct_attestation.binding.participant_ref,
            source_scope_digest=direct_attestation.binding.source_scope_digest,
            source_certificate_digest=direct_attestation.binding.source_certificate_digest,
            source_contract_ref=direct_attestation.binding.source_contract_ref,
            source_receipt_ref=direct_attestation.binding.source_receipt_ref,
            certificate_node_ref=target_denial_parent_node.node_ref,
            rule_ref=target_denial_parent_node.rule_ref,
            rule_version=target_denial_parent_node.rule_version,
            rule_digest=target_denial_parent_node.rule_digest,
            expected_output_digest=target_denial_parent_node.output_digest,
        )
        target_denial_nested_attestation = replace(
            direct_attestation,
            schema_version="lcse-ecological-proof-reference-attestation/2",
            binding=target_denial_nested_binding,
            parent_proof_ref=environment_target_denial_proof_ref,
            source_scope_snapshot=state["scope"],
            source_evidence_snapshot=state["bundle_evidence_snapshot"],
        )
        assert target_denial_nested_attestation.validate() == ()
        target_denial_bundle = state["builder"].build(
            target_denial_plan,
            target_denial_task,
            target_denial_source_proof,
            target_denial_certificate,
            ecological_proof_reference_attestations=(target_denial_nested_attestation,),
            ecological_counterfactual_frames=(target_denial_frame,),
        )
        assert target_denial_bundle.validate() == ()
        state["source_bundles"][environment_target_denial_proof_ref] = target_denial_bundle
        target_denial_identity_proof_ref = target_denial_node.output_structure[
            "assignment"
        ]["source_identity_proof_ref"]
        target_denial_identity_service = (
            state["pinned_profile"]._verified_p_id_identity_services[
                target_denial_identity_proof_ref
            ]
        )
        # Preserve the independently verified participant receipt store
        # and receipt verifier. Rebind only its projector to the resolver built
        # from the checker trust profile's pinned evidence/revocation roots and
        # the state contract authority.
        from copy import copy as copy_identity_service
        target_denial_identity_service = copy_identity_service(
            target_denial_identity_service,
        )
        target_denial_identity_service.projector = target_denial_projector
        target_denial_claim_for_replay = next(
            item for item in target_denial_frame.evidence_snapshot.claims
            if item.claim_id == target_denial_node.claim_ref
        )
        target_denial_verification = PIdIdentityProofNodeVerifier(
            target_denial_identity_service
        ).verify_counterfactual_denial_node(
            target_denial_node,
            target_denial_parent_node,
            scope_snapshot=target_denial_frame.scope_snapshot,
            evidence_snapshot=target_denial_frame.evidence_snapshot,
            claim=target_denial_claim_for_replay,
            now=now,
        )
        assert target_denial_verification.status == "PROVEN", target_denial_verification.issues
        target_denial_decision = state["worker"].check_with_bundle(
            target_denial_plan,
            target_denial_task,
            target_denial_source_proof,
            target_denial_certificate,
            target_denial_bundle,
            idempotency_key=target_denial_task.task_id,
            heartbeat=lambda: None,
        )
        assert target_denial_decision.status is ProofRevalidationStatus.PASS, target_denial_decision
        assert target_denial_decision.input_bundle_digest == target_denial_bundle.bundle_digest
        target_denial_source_receipt = state["source_signer"].sign(
            target_denial_task,
            status=target_denial_decision.status,
            checker_version=state["source_checker_version"],
            issued_at=(now - timedelta(minutes=1)).isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
            certificate_digest=target_denial_source_proof.certificate_digest,
            dependency_refs=target_denial_source_proof.dependency_refs,
            evidence_refs=target_denial_source_proof.evidence_refs,
            assumption_refs=target_denial_source_proof.assumption_refs,
            checker_ref=state["source_checker_ref"],
            input_bundle_digest=target_denial_bundle.bundle_digest,
        )
        target_denial_root = next(
            item for item in target_denial_certificate.nodes
            if item.node_ref == target_denial_certificate.root_node_ref
        )
        environment_target_denial_binding = EcologicalProofReferenceBinding(
            proof_ref=environment_target_denial_proof_ref,
            source_kind="LOCAL_PROOF_CERTIFICATE",
            participant_ref="",
            source_scope_digest=target_denial_source_proof.scope.scope_digest,
            source_certificate_digest=target_denial_certificate.certificate_digest,
            source_contract_ref=target_denial_source_contract.contract_ref,
            source_receipt_ref="",
            certificate_node_ref=target_denial_root.node_ref,
            rule_ref=target_denial_root.rule_ref,
            rule_version=target_denial_root.rule_version,
            rule_digest=target_denial_root.rule_digest,
            expected_output_digest=target_denial_root.output_digest,
            source_root_output_digest=target_denial_root.output_digest,
            semantic_role="R01_DERIVED_TARGET_P_ID_DENIAL",
            subject_ref=denied_target_ref,
        )
        environment_target_denial_attestation = EcologicalProofReferenceAttestation(
            relation_ref=relation_constraint.relation_ref,
            binding=environment_target_denial_binding,
            parent_proof_ref="",
            source_proof=target_denial_source_proof,
            source_certificate=target_denial_certificate,
            source_scope_snapshot=target_denial_source_scope_snapshot,
            source_target_contract=target_denial_source_contract,
            source_revalidation_task=target_denial_task,
            source_revalidation_receipt=target_denial_source_receipt,
            source_revalidation_scope=new_scope,
            source_replay_bundle_digest=target_denial_bundle.bundle_digest,
            schema_version="lcse-ecological-proof-reference-attestation/4",
        )
        assert environment_target_denial_attestation.validate() == ()
        assert state["pinned_profile"]._verify_local_proof_attestation(
            target_denial_bundle, environment_target_denial_attestation, now,
        ) is True
        observed["environment_target_denial_decision"] = target_denial_decision
        observed["environment_target_denial_attestation"] = environment_target_denial_attestation

        # Assemble the same real V2 element + environment binding + witness
        # manifest into the existing schema/8 root path. The other local role
        # refs remain deliberately unverified; this is a same-artifact
        # integration checkpoint, not final R01 acceptance.
        from lcse_nextgen.ecological_relation_replay import (
            EcologicalRelationObligationNodeSpecV1,
            build_ecological_relation_root_certificate_from_published_rules_v3,
            build_ecological_relation_proof_artifact,
            ecological_proof_reference_output_v2,
        )
        from lcse_nextgen.ecological_relation_semantics import (
            EcologicalRelationSemanticStatus,
            _participant_projection,
            _verify_environment_obligation_witness,
            _environment_derivation_semantics,
            build_r01_obligation_witness_manifest,
        )
        from lcse_nextgen.relation_semantics import (
            EcologicalRelationConstraint,
            EcologicalRelationPreconditionResult,
            EcologicalRelationPreconditionStatus,
        )
        from lcse_nextgen.postgres_ecological_relation_proof_artifact_store import (
            PostgresEcologicalRelationProofArtifactStore,
        )

        integrated_evidence_digest = state["bundle_evidence_snapshot"].snapshot_digest
        integrated_rule_snapshot = state["rule_snapshot"]
        integrated_participants = tuple(sorted(base_scope_template.identity_target_refs))
        integrated_universe = tuple(sorted(state["participants"]))
        baseline_projection = _participant_projection(
            participant_ref,
            state["baseline_contract"],
            state["baseline_record"],
            state["baseline_scope"],
            integrated_universe,
            integrated_evidence_digest,
        )
        expanded_source_projection = _participant_projection(
            participant_ref,
            state["participant_contracts"][participant_ref],
            state["participant_records"][participant_ref],
            base_scope_template,
            integrated_universe,
            integrated_evidence_digest,
        )
        expanded_target_projection = _participant_projection(
            denied_target_ref,
            state["participant_contracts"][denied_target_ref],
            state["participant_records"][denied_target_ref],
            base_scope_template,
            integrated_universe,
            integrated_evidence_digest,
        )
        assert baseline_projection is not None
        assert expanded_source_projection is not None
        assert expanded_target_projection is not None
        assert baseline_projection.candidate_language_digest == (
            state["baseline_record"].receipt.candidate_language_digest
        )
        assert expanded_source_projection.candidate_language_digest == (
            state["participant_records"][participant_ref].receipt.candidate_language_digest
        )
        assert expanded_target_projection.candidate_language_digest == (
            state["participant_records"][denied_target_ref].receipt.candidate_language_digest
        )
        integrated_manifest = build_r01_obligation_witness_manifest(
            scope_snapshot=base_scope_template,
            constraint=relation_constraint,
            evidence_snapshot_digest=integrated_evidence_digest,
            rule_snapshot_digest=integrated_rule_snapshot.snapshot_digest,
            environment_derivation_binding=environment_binding,
            baseline_projection=baseline_projection,
            expanded_source_projection=expanded_source_projection,
            target_projections={denied_target_ref: expanded_target_projection},
            baseline_receipt_ref=state["baseline_record"].receipt.receipt_ref,
            participant_receipt_refs={
                ref: state["participant_records"][ref].receipt.receipt_ref
                for ref in integrated_participants
            },
        )
        assert integrated_manifest.validate() == ()

        source_core_attestation = next(
            (
                item for item in state["attestations"]
                if item.binding.proof_ref == baseline_parent_proof_ref
                and not item.parent_proof_ref
            ),
            None,
        )
        assert source_core_attestation is not None
        parameter_source_attestations = []
        for item in state["attestations"]:
            if (
                item.binding.proof_ref == environment_parameter_proof_ref
                and not item.parent_proof_ref
            ):
                parameter_binding = replace(
                    item.binding,
                    semantic_fact_digest=parameter_boundary.boundary_digest,
                    expected_output_digest="0" * 64,
                )
                parameter_binding = replace(
                    parameter_binding,
                    expected_output_digest=digest(
                        ecological_proof_reference_output_v2(parameter_binding)
                    ),
                )
                item = replace(item, binding=parameter_binding)
                assert item.validate() == ()
            parameter_source_attestations.append(item)
        state["attestations"] = tuple(sorted(
            parameter_source_attestations,
            key=lambda item: (
                item.relation_ref, item.parent_proof_ref, item.binding.proof_ref,
            ),
        ))
        participant_bindings_digest = digest([
            item.body() for item in participant_identity_bindings
        ])
        element_refs_digest = digest([element_binding.constraint_ref])
        element_bindings_digest = digest([element_binding.body()])
        integrated_reference_bindings = []
        schema8_allowed_proof_refs = set(required_proof_refs) | {
            item.proof_ref for item in participant_identity_bindings
        }
        assert schema8_allowed_proof_refs.issubset({
            item.proof_ref for item in proof_reference_bindings
        })
        source_attestation_binding_by_ref = {
            item.binding.proof_ref: item.binding
            for item in (
                *state["attestations"],
                local_denial_attestation,
                environment_target_denial_attestation,
            )
        }
        source_attestation_by_ref = {
            item.binding.proof_ref: item
            for item in (
                *state["attestations"],
                local_denial_attestation,
                environment_target_denial_attestation,
            )
        }
        for item in proof_reference_bindings:
            if item.proof_ref not in schema8_allowed_proof_refs:
                continue
            source_binding = source_attestation_binding_by_ref[item.proof_ref]
            source_attestation = source_attestation_by_ref[item.proof_ref]
            if source_binding.source_kind == "LOCAL_PROOF_CERTIFICATE":
                source_evidence_refs = tuple(sorted(set(
                    source_attestation.source_proof.evidence_refs
                )))
            else:
                source_evidence_refs = tuple(sorted(set(
                    source_attestation.identity_record.certificate_payload.get("evidence_refs", ())
                )))
            item = replace(
                item,
                source_kind=source_binding.source_kind,
                participant_ref=source_binding.participant_ref,
                source_scope_digest=source_binding.source_scope_digest,
                source_certificate_digest=source_binding.source_certificate_digest,
                source_evidence_refs=source_evidence_refs,
                source_contract_ref=source_binding.source_contract_ref,
                source_receipt_ref=source_binding.source_receipt_ref,
                **(
                    {
                        "semantic_role": source_binding.semantic_role,
                        "subject_ref": source_binding.subject_ref,
                        "semantic_fact_digest": source_binding.semantic_fact_digest,
                        "certificate_node_ref": source_binding.certificate_node_ref,
                        "rule_ref": source_binding.rule_ref,
                        "rule_version": source_binding.rule_version,
                        "rule_digest": source_binding.rule_digest,
                        "source_root_output_digest": source_binding.source_root_output_digest,
                    }
                    if source_binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
                    else {
                        "semantic_role": "PARTICIPANT_P_ID_IDENTITY",
                        "subject_ref": source_binding.participant_ref,
                        "semantic_fact_digest": "",
                    }
                ),
            )
            provisional = replace(
                item,
                relation_scope_basis_digest=base_scope_template.relation_basis_digest,
                relation_evidence_snapshot_digest=integrated_evidence_digest,
                relation_rule_snapshot_digest=integrated_rule_snapshot.snapshot_digest,
                relation_ref=relation_constraint.relation_ref,
                relation_constraint_basis_digest=relation_constraint.relation_constraint_basis_digest,
                proof_target_assignment_digest=relation_constraint.proof_target_assignment_digest,
                participant_refs_digest=digest(list(integrated_participants)),
                participant_identity_bindings_digest=participant_bindings_digest,
                environment_derivation_binding_digest=environment_binding.content_digest,
                environment_source_ref=environment_binding.source_ref,
                environment_target_refs_digest=digest(list(environment_binding.target_refs)),
                environment_parameter_boundary_digest=environment_binding.parameter_boundary_digest,
                relation_constraint_element_refs_digest=element_refs_digest,
                relation_constraint_element_bindings_digest=element_bindings_digest,
                obligation_witness_manifest_digest=integrated_manifest.content_digest,
                expected_output_digest="0" * 64,
            )
            integrated_reference_bindings.append(replace(
                provisional,
                expected_output_digest=digest(
                    ecological_proof_reference_output_v2(provisional)
                ),
            ))
        integrated_reference_bindings = tuple(sorted(
            integrated_reference_bindings, key=lambda item: item.proof_ref,
        ))
        integrated_binding_by_ref = {
            item.proof_ref: item for item in integrated_reference_bindings
        }
        # The root artifact and its direct source attestations must commit to
        # exactly the same relation frame and parameter-boundary digest.
        state["attestations"] = tuple(sorted((
            replace(
                item,
                binding=integrated_binding_by_ref[item.binding.proof_ref],
                schema_version=(
                    "lcse-ecological-proof-reference-attestation/4"
                    if item.binding.source_kind == "P_ID_RECEIPT"
                    else item.schema_version
                ),
            )
            if (
                not item.parent_proof_ref
                and item.binding.proof_ref in integrated_binding_by_ref
            ) else item
            for item in state["attestations"]
        ), key=lambda item: (
            item.relation_ref, item.parent_proof_ref, item.binding.proof_ref,
        )))
        local_denial_attestation = replace(
            local_denial_attestation,
            binding=integrated_binding_by_ref[element_denial_proof_ref],
        )
        environment_target_denial_attestation = replace(
            environment_target_denial_attestation,
            binding=integrated_binding_by_ref[environment_target_denial_proof_ref],
        )
        invalid_integrated_attestations = tuple(
            (
                item.binding.proof_ref,
                item.parent_proof_ref,
                item.validate(),
            )
            for item in (
                *state["attestations"],
                local_denial_attestation,
                environment_target_denial_attestation,
            )
            if item.validate()
        )
        assert not invalid_integrated_attestations, invalid_integrated_attestations
        assert len(integrated_reference_bindings) == 15
        integrated_local_role_bindings = tuple(
            item for item in integrated_reference_bindings
            if item.source_kind != "P_ID_RECEIPT"
        )
        assert len(integrated_local_role_bindings) == 13
        assert len({
            (item.semantic_role, item.subject_ref)
            for item in integrated_local_role_bindings
        }) == 13

        integrated_role_refs = r01_role_subject_refs
        integrated_refs_for = dict(state["refs_for"])
        integrated_refs_for.update({
            "PARTICIPANT_IDENTITY_INDEPENDENCE": tuple(sorted(
                integrated_role_refs[("R01_PARTICIPANT_IDENTITY_INDEPENDENCE", ref)]
                for ref in integrated_participants
            )),
            "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": (element_constraint_proof_ref,),
            "SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING": (
                integrated_role_refs[(
                    "R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING",
                    base_scope_template.scope_id,
                )],
            ),
            "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": (element_constraint_proof_ref,),
            "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": tuple(sorted((
                element_minimality_proof_ref, element_denial_proof_ref,
            ))),
            "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": (
                element_non_substitution_proof_ref,
            ),
            "ENVIRONMENT_PARAMETER_ANCHORED": (environment_parameter_proof_ref,),
            "SOURCE_CORE_PRESERVED": (
                integrated_role_refs[("R01_SOURCE_CORE_PRESERVATION", participant_ref)],
            ),
            "SOURCE_NON_ALIENATION": (
                integrated_role_refs[("R01_SOURCE_NON_ALIENATION", participant_ref)],
            ),
            "TARGETS_INDEPENDENT": tuple(sorted(
                integrated_role_refs[("R01_TARGET_IDENTITY_INDEPENDENCE", ref)]
                for ref in integrated_participants
            )),
            "TARGET_DENIAL_COLLAPSES_SOURCE_CORE": (
                environment_target_denial_proof_ref,
            ),
        })
        witness_source_refs = {
            "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": element_constraint_proof_ref,
            "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": element_constraint_proof_ref,
            "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": element_minimality_proof_ref,
            "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": element_non_substitution_proof_ref,
            "SOURCE_CORE_PRESERVED": integrated_role_refs[(
                "R01_SOURCE_CORE_PRESERVATION", participant_ref,
            )],
            "SOURCE_NON_ALIENATION": integrated_role_refs[(
                "R01_SOURCE_NON_ALIENATION", participant_ref,
            )],
        }
        integrated_obligation_specs = []
        integrated_obligation_index = 0
        for kind in state["r01_obligation_kinds"]:
            rule_ref = state["r01_schema8_obligation_rule_refs"][kind]
            if kind in {"PARTICIPANT_IDENTITY_INDEPENDENCE", "TARGETS_INDEPENDENT"}:
                role = (
                    "R01_PARTICIPANT_IDENTITY_INDEPENDENCE"
                    if kind == "PARTICIPANT_IDENTITY_INDEPENDENCE"
                    else "R01_TARGET_IDENTITY_INDEPENDENCE"
                )
                for subject in integrated_participants:
                    proof_ref = integrated_role_refs[(role, subject)]
                    integrated_obligation_specs.append(
                        EcologicalRelationObligationNodeSpecV1(
                            obligation_kind=kind,
                            node_ref=(
                                "proof-node:two-pid:r01:schema8:integrated:obligation:"
                                + f"{integrated_obligation_index:02d}"
                            ),
                            rule_ref=rule_ref,
                            rule_version="1.0.0",
                            proof_refs=(proof_ref,),
                            witness_source_proof_ref=proof_ref,
                        )
                    )
                    integrated_obligation_index += 1
            elif kind in witness_source_refs:
                source_ref = witness_source_refs[kind]
                proof_refs = (
                    tuple(sorted((element_minimality_proof_ref, element_denial_proof_ref)))
                    if kind == "RELATION_CONSTRAINT_ELEMENTS_MINIMAL"
                    else (source_ref,)
                )
                integrated_obligation_specs.append(
                    EcologicalRelationObligationNodeSpecV1(
                        obligation_kind=kind,
                        node_ref=(
                            "proof-node:two-pid:r01:schema8:integrated:obligation:"
                            + f"{integrated_obligation_index:02d}"
                        ),
                        rule_ref=rule_ref,
                        rule_version="1.0.0",
                        proof_refs=proof_refs,
                        witness_source_proof_ref=source_ref,
                    )
                )
                integrated_obligation_index += 1
            else:
                integrated_obligation_specs.append(
                    EcologicalRelationObligationNodeSpecV1(
                        obligation_kind=kind,
                        node_ref=(
                            "proof-node:two-pid:r01:schema8:integrated:obligation:"
                            + f"{integrated_obligation_index:02d}"
                        ),
                        rule_ref=rule_ref,
                        rule_version="1.0.0",
                        proof_refs=integrated_refs_for[kind],
                    )
                )
                integrated_obligation_index += 1
        integrated_obligation_specs = tuple(sorted(
            integrated_obligation_specs, key=lambda item: item.node_ref,
        ))
        integrated_witness_roles = {
            "PARTICIPANT_IDENTITY_INDEPENDENCE": "R01_PARTICIPANT_IDENTITY_INDEPENDENCE",
            "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": "R01_RSN_ELEMENT_ESTABLISHMENT",
            "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": "R01_RSN_ELEMENT_ESTABLISHMENT",
            "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": "R01_RSN_ELEMENT_DENIAL_COLLAPSE",
            "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": "R01_RSN_ELEMENT_NON_SUBSTITUTION",
            "SOURCE_CORE_PRESERVED": "R01_SOURCE_CORE_PRESERVATION",
            "SOURCE_NON_ALIENATION": "R01_SOURCE_NON_ALIENATION",
            "TARGETS_INDEPENDENT": "R01_TARGET_IDENTITY_INDEPENDENCE",
        }
        integrated_manifest_pairs = {
            (entry.obligation_kind, entry.subject_ref)
            for entry in integrated_manifest.entries
        }
        integrated_binding_by_ref = {
            item.proof_ref: item for item in integrated_reference_bindings
        }
        for spec in integrated_obligation_specs:
            if not spec.witness_source_proof_ref:
                continue
            witness_binding = integrated_binding_by_ref[spec.witness_source_proof_ref]
            assert witness_binding.semantic_role == integrated_witness_roles[spec.obligation_kind], (
                spec.obligation_kind, witness_binding.semantic_role,
            )
            assert (
                spec.obligation_kind, witness_binding.subject_ref
            ) in integrated_manifest_pairs, (
                spec.obligation_kind, witness_binding.semantic_role,
                witness_binding.subject_ref, spec.witness_source_proof_ref,
            )
        schema8_root_build = build_ecological_relation_root_certificate_from_published_rules_v3(
            proof_ref="proof:relation:two-pid:r01:schema8-integrated-a10-3",
            relation_ref=relation_constraint.relation_ref,
            scope_snapshot=base_scope_template,
            claim_ref=base_scope_template.claim_ref,
            rule_snapshot=integrated_rule_snapshot,
            expression_provider=state["published_expression_provider"],
            proof_reference_bindings=integrated_reference_bindings,
            participant_identity_bindings=participant_identity_bindings,
            relation_constraint_element_bindings=(element_binding,),
            environment_derivation_binding=environment_binding,
            obligation_specs=integrated_obligation_specs,
            obligation_witness_manifest=integrated_manifest,
            root_rule_ref=state["r01_schema8_root_rule_ref"],
            root_rule_version="1.0.0",
            root_node_ref="proof-node:two-pid:r01:schema8:integrated-a10-3-root",
            created_at=now.isoformat(),
        )
        assert schema8_root_build.certificate.validate() == ()
        assert len(schema8_root_build.obligation_nodes) == 14
        assert len(schema8_root_build.obligation_bindings) == 12
        integrated_obligation_bindings_by_kind = {
            item.obligation_kind: item
            for item in schema8_root_build.obligation_bindings
        }
        assert set(integrated_obligation_bindings_by_kind) == set(
            relation_constraint.proof_obligation_kinds
        )
        integrated_obligation_bindings = tuple(
            integrated_obligation_bindings_by_kind[kind]
            for kind in relation_constraint.proof_obligation_kinds
        )
        assert tuple(
            item.obligation_kind for item in integrated_obligation_bindings
        ) == relation_constraint.proof_obligation_kinds
        assert schema8_root_build.root_node.output_structure["assignment"][
            "obligation_witness_manifest_digest"
        ] == integrated_manifest.content_digest

        schema8_preconditions = EcologicalRelationPreconditionResult(
            status=EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK,
            relation_constraint_basis_digest=relation_constraint.relation_constraint_basis_digest,
            required_proof_refs=required_proof_refs,
            issues=(),
            relation_kind=relation_constraint.relation_kind,
            proof_obligation_kinds=relation_constraint.proof_obligation_kinds,
            relation_constraint_element_bindings=(element_binding,),
            environment_parameter_ref=parameter_boundary.parameter_ref,
            environment_parameter_proof_ref=environment_parameter_proof_ref,
            parameter_boundary_digest=parameter_boundary.boundary_digest,
            environment_parameter_boundary=parameter_boundary,
        )
        assert (
            schema8_preconditions.proof_target_assignment_digest
            == relation_constraint.proof_target_assignment_digest
        )
        integrated_schema8_artifact = build_ecological_relation_proof_artifact(
            schema8_preconditions,
            tenant_ref=base_scope_template.tenant_ref,
            scope_id=base_scope_template.scope_id,
            relation_ref=relation_constraint.relation_ref,
            participant_refs=integrated_participants,
            scope_basis_digest=base_scope_template.relation_basis_digest,
            evidence_snapshot_digest=integrated_evidence_digest,
            rule_snapshot_digest=integrated_rule_snapshot.snapshot_digest,
            certificate=schema8_root_build.certificate,
            obligation_bindings=integrated_obligation_bindings,
            participant_identity_bindings=participant_identity_bindings,
            proof_reference_bindings=integrated_reference_bindings,
            schema_version="lcse-ecological-relation-proof/8",
            environment_derivation_binding=environment_binding,
            obligation_witness_manifest=integrated_manifest,
        )
        assert integrated_schema8_artifact.validate() == ()
        hydrated_schema8_artifact = (
            PostgresEcologicalRelationProofArtifactStore._artifact_from_payload({
                **integrated_schema8_artifact.body(),
                "artifact_ref": integrated_schema8_artifact.artifact_ref,
            })
        )
        assert hydrated_schema8_artifact.validate() == ()
        assert hydrated_schema8_artifact.content_digest == integrated_schema8_artifact.content_digest
        for entry in integrated_manifest.entries:
            expected_witness = {
                "relation_ref": relation_constraint.relation_ref,
                "scope_basis_digest": base_scope_template.relation_basis_digest,
                "evidence_snapshot_digest": integrated_evidence_digest,
                "rule_snapshot_digest": integrated_rule_snapshot.snapshot_digest,
                "parameter_boundary_digest": environment_binding.parameter_boundary_digest,
                "source_ref": environment_binding.source_ref,
                "obligation_kind": entry.obligation_kind,
                "subject_ref": entry.subject_ref,
                **dict(entry.facts),
            }
            assert _verify_environment_obligation_witness(
                integrated_schema8_artifact,
                schema8_root_build.certificate,
                expected_witness,
            )
        verified_source_proof_refs = tuple(sorted(
            proof_ref
            for proof_ref, decision in state["source_worker_decisions"].items()
            if decision.status is ProofRevalidationStatus.PASS
        ))
        assert len(verified_source_proof_refs) == 13
        verified_proof_refs = tuple(sorted({
            *verified_source_proof_refs,
            element_denial_proof_ref,
            environment_target_denial_proof_ref,
        }))
        missing_verified_proof_refs = tuple(sorted(
            set(required_proof_refs) - set(verified_proof_refs)
        ))
        assert missing_verified_proof_refs == ()
        integrated_semantic_result = _environment_derivation_semantics(
            constraint=relation_constraint,
            scope_snapshot=base_scope_template,
            evidence_snapshot_digest=integrated_evidence_digest,
            participant_identity_evidence={
                ref: (
                    state["participant_contracts"][ref],
                    state["participant_records"][ref],
                )
                for ref in integrated_participants
            },
            artifact=integrated_schema8_artifact,
            proof_reference_attestations=tuple((
                *state["attestations"],
                local_denial_attestation,
                environment_target_denial_attestation,
            )),
            verified_proof_refs=verified_proof_refs,
            verified_p_id_receipt_refs=tuple(sorted({
                state["baseline_record"].receipt.receipt_ref,
                *(
                    state["participant_records"][ref].receipt.receipt_ref
                    for ref in integrated_participants
                ),
            })),
            relation_certificate=schema8_root_build.certificate,
            counterfactual_frames=(target_denial_frame,),
        )
        assert integrated_semantic_result.status is EcologicalRelationSemanticStatus.PROVEN, (
            integrated_semantic_result.status,
            integrated_semantic_result.issues,
            integrated_semantic_result.participant_extensions,
        )
        assert integrated_semantic_result.issues == ()

        # Revalidate the exact schema/8 root certificate through the existing
        # independent V6 worker. The target contract and artifact store resolve
        # this same content-addressed artifact; no parallel checker is created.
        schema8_root_certificate = schema8_root_build.certificate
        schema8_root_proof = LocalProofRecord(
            proof_ref=schema8_root_certificate.proof_ref,
            scope=base_scope_template.to_local_scope(),
            proof_kind=ProofKind.INSTANCE,
            dependency_refs=(),
            evidence_refs=schema8_root_certificate.evidence_refs,
            assumption_refs=schema8_root_certificate.assumption_refs,
            certificate_digest=schema8_root_certificate.certificate_digest,
            checker_version=state["source_checker_version"],
            instance_ref=base_scope_template.target_ref,
        )
        assert schema8_root_proof.validate() == ()
        schema8_root_node = schema8_root_build.root_node
        schema8_root_target_contract = state["local_authority"].sign(
            tenant_ref=base_scope_template.tenant_ref,
            scope_id=base_scope_template.scope_id,
            target_ref=base_scope_template.target_ref,
            semantic_version=base_scope_template.semantic_domain.semantic_version,
            expected_structure_ref=schema8_root_node.output_structure["structure_ref"],
            expected_effect=schema8_root_node.output_structure["effect"],
            expected_assignment_digest=digest(
                schema8_root_node.output_structure["assignment"]
            ),
            required_assumption_refs=tuple(schema8_root_certificate.assumption_refs),
            required_proof_refs=tuple(integrated_schema8_artifact.required_proof_refs),
            required_identity_target_refs=integrated_participants,
            relation_constraint_assignment_digest=(
                relation_constraint.proof_target_assignment_digest
            ),
            ecological_relation_artifact_digest=integrated_schema8_artifact.content_digest,
            issued_at=(now - timedelta(minutes=1)).isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
        )
        schema8_root_parameters = dict(base_scope_template.parameter_digests)
        schema8_root_parameters["target_contract"] = digest(
            schema8_root_target_contract.contract_ref
        )
        schema8_root_constraint = replace(
            relation_constraint,
            proof_target_contract_ref=schema8_root_target_contract.contract_ref,
        )
        schema8_root_scope_snapshot = replace(
            base_scope_template,
            target_contract_ref=schema8_root_target_contract.contract_ref,
            parameter_digests=tuple(sorted(schema8_root_parameters.items())),
            relation_constraints=(schema8_root_constraint,),
        )
        schema8_root_scope = schema8_root_scope_snapshot.to_local_scope()
        schema8_root_plan = build_proof_revalidation_plan(
            (schema8_root_proof,),
            ScopeExpansionDelta(schema8_root_scope),
            now=now,
            force_revalidate_refs=(schema8_root_proof.proof_ref,),
        )
        schema8_root_task = schema8_root_plan.tasks[0]
        schema8_builder = state["builder"]
        schema8_builder.target_contract_store.contracts[
            schema8_root_target_contract.contract_ref
        ] = schema8_root_target_contract
        schema8_builder.scope_snapshot_provider.snapshots[
            "open-domain-scope-sha256:" + base_scope_template.scope_digest
        ] = base_scope_template
        schema8_builder.scope_snapshot_provider.snapshots[
            "open-domain-scope-sha256:" + schema8_root_scope_snapshot.scope_digest
        ] = schema8_root_scope_snapshot
        schema8_builder.evidence_store.scoped_snapshots[
            (schema8_root_scope_snapshot.scope_id, schema8_root_scope_snapshot.claim_refs)
        ] = state["bundle_evidence_snapshot"]
        schema8_builder.ecological_relation_artifact_store = type(
            "Schema8ArtifactStore",
            (),
            {"get_by_digest": lambda self, value: (
                integrated_schema8_artifact
                if value == integrated_schema8_artifact.content_digest else None
            )},
        )()
        schema8_root_attestations = tuple(sorted((
            *state["attestations"],
            # The two counterfactual source certificates each contain a typed
            # P_ID_RECEIPT child-reference node. Carry the corresponding nested
            # receipt attestations into the root source-closure graph; they were
            # already independently verified in their source-task bundles.
            nested_attestation,
            target_denial_nested_attestation,
            local_denial_attestation,
            environment_target_denial_attestation,
        ), key=lambda item: (
            item.relation_ref, item.parent_proof_ref, item.binding.proof_ref,
        )))
        assert all(item.validate() == () for item in schema8_root_attestations)
        # These are source-local counterfactual frames. Their base digest
        # remains bound to each denial source task's own expanded scope
        # snapshot; the root relation bundle validates that source-scope edge
        # against the corresponding signed local-proof attestation.
        schema8_root_counterfactual_frames = tuple(sorted(
            (frame, target_denial_frame),
            key=lambda item: (
                item.relation_ref, item.denied_target_ref,
                getattr(item, "denied_constraint_ref", ""),
            ),
        ))
        schema8_root_bundle = schema8_builder.build(
            schema8_root_plan,
            schema8_root_task,
            schema8_root_proof,
            schema8_root_certificate,
            ecological_proof_reference_attestations=schema8_root_attestations,
            ecological_counterfactual_frames=schema8_root_counterfactual_frames,
        )
        assert schema8_root_bundle.validate() == ()
        assert integrated_schema8_artifact.certificate_digest == (
            schema8_root_certificate.certificate_digest
        )
        schema8_root_constraints = tuple(
            item for item in schema8_root_bundle.new_scope_snapshot.relation_constraints
            if isinstance(item, EcologicalRelationConstraint)
            and item.relation_ref == integrated_schema8_artifact.relation_ref
        )
        assert len(schema8_root_constraints) == 1
        schema8_relation_attestations = tuple(
            item for item in schema8_root_bundle.ecological_proof_reference_attestations
            if item.relation_ref == integrated_schema8_artifact.relation_ref
        )
        schema8_participant_identity_evidence = {
            item.binding.participant_ref: (
                item.identity_contract, item.identity_record,
            )
            for item in schema8_relation_attestations
            if item.binding.source_kind == "P_ID_RECEIPT"
            and not item.parent_proof_ref
        }
        schema8_verified_local_proof_refs = tuple(sorted({
            item.binding.proof_ref
            for item in schema8_relation_attestations
            if item.binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
        }))
        schema8_verified_p_id_receipt_refs = tuple(sorted({
            item.identity_record.receipt.receipt_ref
            for item in schema8_relation_attestations
            if item.binding.source_kind == "P_ID_RECEIPT"
            and item.identity_record is not None
            and item.identity_record.receipt is not None
        }))
        from lcse_nextgen.ecological_relation_semantics import (
            verify_ecological_relation_semantics,
        )
        schema8_worker_semantic_result = verify_ecological_relation_semantics(
            constraint=schema8_root_constraints[0],
            scope_snapshot=schema8_root_bundle.new_scope_snapshot,
            evidence_snapshot_digest=schema8_root_bundle.evidence_snapshot.snapshot_digest,
            participant_identity_evidence=schema8_participant_identity_evidence,
            artifact=integrated_schema8_artifact,
            proof_reference_attestations=schema8_relation_attestations,
            verified_proof_refs=schema8_verified_local_proof_refs,
            verified_p_id_receipt_refs=schema8_verified_p_id_receipt_refs,
            relation_certificate=schema8_root_bundle.certificate,
            allow_unformalized_candidate=True,
            counterfactual_frames=schema8_root_bundle.ecological_counterfactual_frames,
        )
        assert schema8_worker_semantic_result.status is EcologicalRelationSemanticStatus.PROVEN, (
            schema8_worker_semantic_result.status,
            schema8_worker_semantic_result.issues,
            schema8_worker_semantic_result.participant_extensions,
        )
        assert set(integrated_schema8_artifact.required_proof_refs).issubset(
            schema8_verified_local_proof_refs
        ), (
            schema8_verified_local_proof_refs,
            tuple(sorted(integrated_schema8_artifact.required_proof_refs)),
        )
        from lcse_nextgen.proof_replay_bundle import (
            ProofReplayInputBundle as _ProofReplayInputBundle,
        )
        hydrated_schema8_root_bundle = _ProofReplayInputBundle.from_payload(
            schema8_root_bundle.to_payload(),
        )
        assert hydrated_schema8_root_bundle.validate() == ()
        assert (
            hydrated_schema8_root_bundle.bundle_digest
            == schema8_root_bundle.bundle_digest
        )
        # Exercise the exact worker evaluator in-process before the isolated
        # adapter. This keeps Python exceptions actionable while confirming
        # that subprocess transport does not hide a semantic/replay failure.
        from lcse_nextgen.proof_checker_worker import evaluate_bundle
        direct_schema8_root_decision = evaluate_bundle(
            hydrated_schema8_root_bundle, state["pinned_profile"],
        )
        assert direct_schema8_root_decision.status is ProofRevalidationStatus.PASS, (
            direct_schema8_root_decision.status,
            getattr(state["pinned_profile"], "last_v6_failure_reason", ""),
        )
        schema8_root_decision = state["worker"].check_with_bundle(
            schema8_root_plan,
            schema8_root_task,
            schema8_root_proof,
            schema8_root_certificate,
            schema8_root_bundle,
            idempotency_key=schema8_root_task.task_id,
            heartbeat=lambda: None,
        )
        assert schema8_root_decision.status is ProofRevalidationStatus.PASS, (
            schema8_root_decision,
        )
        assert schema8_root_decision.input_bundle_digest == schema8_root_bundle.bundle_digest
        observed["schema8_full_root_v6"] = schema8_root_decision
        observed["schema8_full_root_bundle_digest"] = schema8_root_bundle.bundle_digest

        observed["schema8_integrated_artifact"] = integrated_schema8_artifact
        observed["schema8_integrated_semantic_result"] = integrated_semantic_result
        observed["schema8_verified_source_proof_refs"] = verified_proof_refs
        observed["schema8_missing_source_proof_refs"] = missing_verified_proof_refs
        observed["schema8_root_bundle"] = schema8_root_bundle
        observed["schema8_root_proof"] = schema8_root_proof
        observed["schema8_root_certificate"] = schema8_root_certificate
        observed["schema8_root_plan"] = schema8_root_plan
        observed["schema8_root_task"] = schema8_root_task
        observed["schema8_root_scope_snapshot"] = schema8_root_scope_snapshot
        observed["schema8_root_historical_scope_snapshot"] = base_scope_template
        observed["schema8_root_target_contract"] = schema8_root_target_contract
        observed["schema8_root_attestations"] = schema8_root_attestations
        observed["schema8_root_counterfactual_frames"] = schema8_root_counterfactual_frames
        observed["schema8_source_state"] = state

    _run_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding(
        tmp_path,
        integration_callback=replay_counterfactual_source_task,
        include_claim_predicate_binding=True,
        include_environment_parameter_binding=True,
    )
    assert observed["decision"].status is ProofRevalidationStatus.PASS
    assert observed["schema8_full_root_v6"].status is ProofRevalidationStatus.PASS
    assert len(observed["schema8_full_root_bundle_digest"]) == 64
    return observed


def test_v6_worker_replays_element_counterfactual_denial_from_bound_frame(tmp_path):
    _run_v6_worker_replays_element_counterfactual_denial_from_bound_frame(tmp_path)


def test_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding(tmp_path):
    _run_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding(
        tmp_path,
    )


def test_p_id_counterfactual_denial_certificate_binds_exact_rsn_frame_digests():
    from test_ps_identity import NOW
    from lcse_nextgen.proof_certificate_v2 import (
        P_ID_IDENTITY_NODE_KIND,
        P_ID_IDENTITY_RULE_REF,
        P_ID_IDENTITY_RULE_VERSION,
        P_ID_IDENTITY_RULE_DIGEST,
        ProofCertificateNodeV2,
        ProofCertificateV2,
        build_p_id_counterfactual_denial_certificate_v2,
        rule_protocol_digest_v2,
    )
    from lcse_nextgen.eag_ps import digest

    selected_predicates = ("predicate:a-core",)
    source_assignment = {
        "identity_proof_ref": "proof:p-id:source-a",
        "target_structure_ref": "object:a",
        "selected_predicate_refs_digest": digest(selected_predicates),
        "candidate_language_digest": "3" * 64,
        "scope_digest": "2" * 64,
        "certificate_ref": "ps-certificate-sha256:" + "4" * 64,
        "certificate_digest": "4" * 64,
        "projection_digest": "5" * 64,
        "identity_contract_ref": "ps-identity-contract-sha256:" + "6" * 64,
        "receipt_ref": "p-id-receipt-sha256:" + "7" * 64,
        "source_evidence_snapshot_digest": "8" * 64,
        "scope_evidence_snapshot_digest": "9" * 64,
        "rule_snapshot_ref": "rule-snapshot:source-a",
        "rule_snapshot_digest": "a" * 64,
        "checker_version": "checker:p-id:1",
    }
    source_output = {
        "structure_ref": "structure:object:a",
        "assignment": source_assignment,
        "effect": "P_ID_LOCKED_WITHIN_SCOPE",
    }
    source_node = ProofCertificateNodeV2(
        node_ref="proof-node:p-id:source-a",
        rule_ref=P_ID_IDENTITY_RULE_REF,
        rule_version=P_ID_IDENTITY_RULE_VERSION,
        rule_digest=P_ID_IDENTITY_RULE_DIGEST,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref="claim:object:a",
        evidence_refs=("evidence:identity",),
        assumption_refs=(),
        output_structure=source_output,
        output_digest=digest(source_output),
        node_kind=P_ID_IDENTITY_NODE_KIND,
    )
    source_certificate = ProofCertificateV2(
        proof_ref="proof:p-id:source-a",
        scope_digest="2" * 64,
        root_node_ref=source_node.node_ref,
        nodes=(source_node,),
        evidence_refs=("evidence:identity",),
        assumption_refs=(),
        created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_v2((source_node,)),
    )
    assert source_certificate.validate() == ()

    denied_constraint_ref = "constraint:r01:element:alpha"
    constraint_basis_digest = "8" * 64
    relation_basis_digest = "9" * 64
    contract_ref = "ps-identity-contract-sha256:" + "a" * 64
    denial_refs = ("evidence:denial:element-alpha",)
    truth_table = (("predicate:a-core", "FALSE"),)
    witness_payload = {
        "source_ref": "object:a",
        "target_ref": "object:b",
        "denied_constraint_ref": denied_constraint_ref,
        "counterfactual_contract_ref": contract_ref,
        "counterfactual_scope_digest": "b" * 64,
        "counterfactual_evidence_snapshot_digest": "c" * 64,
        "counterfactual_projection_digest": "d" * 64,
        "candidate_language_digest": source_assignment["candidate_language_digest"],
        "selected_predicate_refs": selected_predicates,
        "denial_evidence_refs": denial_refs,
        "truth_table": truth_table,
        "counterfactual_relation_constraint_basis_digest": constraint_basis_digest,
        "counterfactual_relation_basis_digest": relation_basis_digest,
    }
    witness_body = {
        **witness_payload,
        "witness_digest": digest(witness_payload),
    }
    certificate = build_p_id_counterfactual_denial_certificate_v2(
        proof_ref="proof:p-id:element-denial:alpha",
        scope_digest="e" * 64,
        denied_target_ref="object:b",
        relation_ref="relation:r01",
        source_identity_certificate=source_certificate,
        counterfactual_contract_ref=contract_ref,
        counterfactual_contract_payload={
            "contract_ref": contract_ref,
            "signature": "test-signature",
        },
        counterfactual_scope_digest="b" * 64,
        counterfactual_evidence_snapshot_digest="c" * 64,
        counterfactual_projection_digest="d" * 64,
        candidate_language_digest=source_assignment["candidate_language_digest"],
        selected_predicate_refs=selected_predicates,
        truth_table_digest=digest(truth_table),
        denial_evidence_refs=denial_refs,
        evidence_refs=("evidence:denial:element-alpha", "evidence:identity"),
        witness_body=witness_body,
        checker_version="v6",
        p_id_reference_rule_digest="f" * 64,
        created_at=NOW.isoformat(),
        denied_constraint_ref=denied_constraint_ref,
        counterfactual_relation_constraint_basis_digest=constraint_basis_digest,
        counterfactual_relation_basis_digest=relation_basis_digest,
    )
    assert certificate.validate() == ()
    denial_node = next(
        node for node in certificate.nodes
        if node.node_kind == "P_ID_COUNTERFACTUAL_DENIAL"
    )
    assignment = denial_node.output_structure["assignment"]
    assert assignment["denied_constraint_ref"] == denied_constraint_ref
    assert assignment["counterfactual_relation_constraint_basis_digest"] == constraint_basis_digest
    assert assignment["counterfactual_relation_basis_digest"] == relation_basis_digest


def test_r01_relation_root_node_v3_requires_all_twelve_canonical_obligations():
    import pytest

    from lcse_nextgen.eag_ps import digest
    from lcse_nextgen.ecological_relation_replay import (
        build_ecological_relation_root_expression_v3,
        build_ecological_relation_root_node_v3,
    )
    from lcse_nextgen.proof_certificate_v2 import (
        ProofCertificateNodeV2, build_p_id_counterfactual_denial_certificate_v2,
    )
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationKind, ecological_relation_proof_obligation_kinds,
    )

    kinds = ecological_relation_proof_obligation_kinds(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
    )
    frame = {
        "relation_ref": "relation:test:r01-root",
        "relation_constraint_basis_digest": "a" * 64,
        "proof_target_assignment_digest": "b" * 64,
        "scope_basis_digest": "c" * 64,
        "evidence_snapshot_digest": "d" * 64,
        "rule_snapshot_digest": "e" * 64,
        "participant_refs_digest": digest(["object:a", "object:b"]),
        "participant_identity_bindings_digest": digest(["identity:a", "identity:b"]),
        "environment_derivation_binding_digest": "f" * 64,
        "environment_source_ref": "object:a",
        "environment_target_refs_digest": digest(["object:b"]),
        "environment_parameter_boundary_digest": "1" * 64,
        "relation_constraint_element_refs_digest": digest(["constraint:test:r01"]),
        "relation_constraint_element_bindings_digest": "2" * 64,
    }
    obligation_nodes = []
    for index, kind in enumerate(kinds):
        member_refs = [f"proof:test:r01:{index:02d}"]
        assignment = {
            **frame,
            "obligation_kind": kind,
            "member_proof_refs": member_refs,
            "member_proof_refs_digest": digest(member_refs),
        }
        output = {
            "structure_ref": "structure:ecological-obligation:" + kind.lower(),
            "assignment": assignment,
            "effect": "ECOLOGICAL_OBLIGATION:" + kind + ":PROVEN",
        }
        obligation_nodes.append(ProofCertificateNodeV2(
            node_ref=f"proof-node:test:r01-obligation:{index:02d}",
            rule_ref=f"rule:test:r01-obligation:{index:02d}",
            rule_version="1.0.0",
            rule_digest=digest({"rule": kind}),
            input_node_refs=(),
            input_slot_refs=(),
            claim_ref="claim:test:r01-root",
            evidence_refs=(),
            assumption_refs=(),
            output_structure=output,
            output_digest=digest(output),
        ))
    obligation_nodes = tuple(sorted(
        obligation_nodes, key=lambda item: item.node_ref,
    ))
    expression = build_ecological_relation_root_expression_v3()
    root = build_ecological_relation_root_node_v3(
        node_ref="proof-node:test:r01-root",
        rule_ref="rule:test:r01-root",
        rule_version="1.0.0",
        rule_digest=digest({"rule": "r01-root"}),
        claim_ref="claim:test:r01-root",
        expression=expression,
        obligation_nodes=obligation_nodes,
    )
    assert root.validate() == ()
    assert root.input_node_refs == tuple(
        item.node_ref for item in obligation_nodes
    )
    root_assignment = root.output_structure["assignment"]
    assert all(root_assignment[key] == value for key, value in frame.items())
    assert root_assignment["member_proof_refs"] == sorted(
        ref for node in obligation_nodes
        for ref in node.output_structure["assignment"]["member_proof_refs"]
    )
    assert root_assignment["member_proof_refs_digest"] == digest(
        root_assignment["member_proof_refs"]
    )

    with pytest.raises(
        ValueError,
        match="ECOLOGICAL_RELATION_ROOT_NODE_V3_CANONICAL_OBLIGATION_SET_INCOMPLETE",
    ):
        build_ecological_relation_root_node_v3(
            node_ref="proof-node:test:r01-root:incomplete",
            rule_ref="rule:test:r01-root",
            rule_version="1.0.0",
            rule_digest=digest({"rule": "r01-root"}),
            claim_ref="claim:test:r01-root",
            expression=expression,
            obligation_nodes=obligation_nodes[:-1],
        )


def test_r01_obligation_expression_copies_frame_from_typed_source_without_rule_snapshot_cycle():
    from dataclasses import replace

    from lcse_nextgen.eag_ps import digest
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalProofReferenceBinding,
        build_ecological_proof_reference_nodes_v2,
        ecological_proof_reference_output_v2,
        build_ecological_relation_obligation_expression_v3,
        build_ecological_relation_obligation_node_v2,
    )
    from lcse_nextgen.finite_rule_v2 import finite_rule_v3_digest

    def make_binding(*, relation_ref, proof_ref, node_ref):
        binding = EcologicalProofReferenceBinding(
            proof_ref=proof_ref,
            source_kind="LOCAL_PROOF_CERTIFICATE",
            participant_ref="object:source",
            source_scope_digest="a" * 64,
            source_certificate_digest="b" * 64,
            source_contract_ref="proof-target-contract:" + "c" * 64,
            source_receipt_ref="",
            certificate_node_ref=node_ref,
            rule_ref="rule:lcse.ecological.proof_reference.local",
            rule_version="1.0.0",
            rule_digest="d" * 64,
            expected_output_digest="e" * 64,
            semantic_role="R01_SOURCE_CORE_PRESERVATION",
            subject_ref="object:source",
            relation_scope_basis_digest="1" * 64,
            relation_evidence_snapshot_digest="2" * 64,
            relation_rule_snapshot_digest="3" * 64,
            relation_ref=relation_ref,
            relation_constraint_basis_digest="4" * 64,
            proof_target_assignment_digest="5" * 64,
            participant_refs_digest=digest(["object:source", "object:target"]),
            participant_identity_bindings_digest=digest(["identity:source", "identity:target"]),
            environment_derivation_binding_digest="6" * 64,
            environment_source_ref="object:source",
            environment_target_refs_digest=digest(["object:target"]),
            environment_parameter_boundary_digest="7" * 64,
            relation_constraint_element_refs_digest=digest(["constraint:test:r01"]),
            relation_constraint_element_bindings_digest="8" * 64,
        )
        return replace(
            binding,
            expected_output_digest=digest(ecological_proof_reference_output_v2(binding)),
        )

    binding = make_binding(
        relation_ref="relation:test:r01-frame-a",
        proof_ref="proof:test:r01-frame-a",
        node_ref="proof-node:test:r01-frame-a",
    )
    proof_nodes = build_ecological_proof_reference_nodes_v2(
        proof_reference_bindings=(binding,),
        claim_ref="claim:test:r01-frame",
    )
    expression = build_ecological_relation_obligation_expression_v3(
        obligation_kind="SOURCE_CORE_PRESERVED",
        witness_assignment={},
        frame_from_first_input=True,
    )
    obligation_node = build_ecological_relation_obligation_node_v2(
        node_ref="proof-node:test:r01-source-core",
        rule_ref="rule:lcse.ecological.r01.obligation.source_core",
        rule_version="1.0.0",
        rule_digest="9" * 64,
        claim_ref="claim:test:r01-frame",
        expression=expression,
        proof_refs=(binding.proof_ref,),
        proof_reference_bindings=(binding,),
        proof_reference_nodes=proof_nodes,
    )
    assignment = obligation_node.output_structure["assignment"]
    assert assignment["relation_ref"] == binding.relation_ref
    assert assignment["relation_constraint_basis_digest"] == binding.relation_constraint_basis_digest
    assert assignment["proof_target_assignment_digest"] == binding.proof_target_assignment_digest
    assert assignment["scope_basis_digest"] == binding.relation_scope_basis_digest
    assert assignment["evidence_snapshot_digest"] == binding.relation_evidence_snapshot_digest
    assert assignment["rule_snapshot_digest"] == binding.relation_rule_snapshot_digest
    assert assignment["participant_refs_digest"] == binding.participant_refs_digest
    assert assignment["participant_identity_bindings_digest"] == binding.participant_identity_bindings_digest
    assert assignment["environment_derivation_binding_digest"] == binding.environment_derivation_binding_digest
    assert assignment["environment_source_ref"] == binding.environment_source_ref
    assert assignment["environment_target_refs_digest"] == binding.environment_target_refs_digest
    assert assignment["environment_parameter_boundary_digest"] == binding.environment_parameter_boundary_digest
    assert assignment["relation_constraint_element_refs_digest"] == binding.relation_constraint_element_refs_digest
    assert assignment["relation_constraint_element_bindings_digest"] == binding.relation_constraint_element_bindings_digest
    assert assignment["required_proof_refs_digest"] == digest([binding.proof_ref])

    other_binding = make_binding(
        relation_ref="relation:test:r01-frame-b",
        proof_ref="proof:test:r01-frame-b",
        node_ref="proof-node:test:r01-frame-b",
    )
    other_expression = build_ecological_relation_obligation_expression_v3(
        obligation_kind="SOURCE_CORE_PRESERVED",
        witness_assignment={},
        frame_from_first_input=True,
    )
    assert finite_rule_v3_digest(expression) == finite_rule_v3_digest(other_expression)
    assert other_binding.relation_ref != binding.relation_ref


def test_r01_obligation_witness_manifest_has_exact_subject_coverage():
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalRelationObligationWitnessEntryV1,
        EcologicalRelationObligationWitnessManifestV1,
    )
    from lcse_nextgen.relation_semantics import EcologicalRelationKind

    participants = ("object:a", "object:b")
    elements = ("constraint:r01:element-1",)
    pairs = []
    pairs.extend(
        ("PARTICIPANT_IDENTITY_INDEPENDENCE", subject)
        for subject in participants
    )
    for kind in (
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID",
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
    ):
        pairs.extend((kind, subject) for subject in elements)
    pairs.extend((
        ("SOURCE_CORE_PRESERVED", "object:a"),
        ("SOURCE_NON_ALIENATION", "object:a"),
    ))
    pairs.extend(("TARGETS_INDEPENDENT", subject) for subject in participants)
    entries = tuple(sorted((
        EcologicalRelationObligationWitnessEntryV1(
            obligation_kind=kind,
            subject_ref=subject,
            facts=(("witness_fact_digest", digest({"kind": kind, "subject": subject})),),
        )
        for kind, subject in pairs
    ), key=lambda item: (item.obligation_kind, item.subject_ref)))
    manifest = EcologicalRelationObligationWitnessManifestV1(
        relation_ref="relation:r01:environment-derivation",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        scope_basis_digest=digest({"scope": "r01"}),
        evidence_snapshot_digest=digest({"evidence": "r01"}),
        rule_snapshot_digest=digest({"rules": "r01"}),
        relation_constraint_basis_digest=digest({"basis": "r01"}),
        parameter_boundary_digest=digest({"parameter": "r01"}),
        source_ref="object:a",
        participant_refs=participants,
        element_refs=elements,
        entries=entries,
    )
    assert manifest.validate() == ()
    assert manifest.validate_r01_coverage() == ()
    assert EcologicalRelationObligationWitnessManifestV1.from_body(
        manifest.body()
    ) == manifest

    missing = EcologicalRelationObligationWitnessManifestV1(
        **{
            **manifest.__dict__,
            "entries": tuple(item for item in entries if item.obligation_kind != "SOURCE_CORE_PRESERVED"),
        }
    )
    assert missing.validate() == ()
    assert missing.validate_r01_coverage() == (
        "ECOLOGICAL_RELATION_WITNESS_MANIFEST_R01_COVERAGE_MISMATCH",
    )

    duplicate = EcologicalRelationObligationWitnessManifestV1(
        **{
            **manifest.__dict__,
            "entries": tuple(sorted(
                (*entries, entries[0]),
                key=lambda item: (item.obligation_kind, item.subject_ref),
            )),
        }
    )
    assert "ECOLOGICAL_RELATION_WITNESS_MANIFEST_ENTRIES_INVALID" in duplicate.validate()



def test_r02_source_core_breakage_attestation_nests_gamma0_identity_in_shared_v6_fixture(tmp_path):
    from lcse_nextgen.ecological_proof_reference_attestations import (
        EcologicalProofReferenceAttestation, validate_proof_source_closure_graph,
    )
    from lcse_nextgen.proof_replay_bundle import (
        EcologicalCounterfactualFrameV1,
        EcologicalSourceCoreCounterfactualFrameV1,
        _hydrate, _jsonable,
    )
    from lcse_nextgen.proof_certificate_v2 import (
        ProofCertificateNodeV2, build_p_id_counterfactual_denial_certificate_v2,
    )
    from lcse_nextgen.proof_revalidation import (
        ProofRevalidationStatus, build_proof_revalidation_plan,
    )
    from lcse_nextgen.locality import ScopeExpansionDelta
    from lcse_nextgen.relation_semantics import (
        EcologicalEnvironmentEvolutionSourceTransitionResultV1,
    )

    def inspect_r02_source_edge(state):
        relation_ref = state["r02_relation_ref"]
        source_ref = "object:a"
        core_proof_ref = "proof:two-pid-r02:source-core-breakage"
        category_proof_ref = "proof:two-pid-r02:source-category-alienation"
        from lcse_nextgen.ecological_relation_semantics import _participant_projection

        baseline = state["baseline_record"]
        baseline_scope = state["baseline_scope"]
        expanded_scope = state["scope"]
        baseline_universe = tuple(sorted(
            entry.object_ref for entry in baseline_scope.object_domain.entries
        ))
        baseline_projection = _participant_projection(
            source_ref, state["baseline_attestation"].identity_contract,
            baseline, baseline_scope, baseline_universe,
            state["baseline_attestation"].source_evidence_snapshot.snapshot_digest,
        )
        assert baseline_projection is not None
        baseline_projection_digest = baseline.projection_digest
        assert isinstance(baseline_projection_digest, str) and len(baseline_projection_digest) == 64

        # Build a real Γ1 counterfactual evidence frame. The Γ0 identity
        # receipt remains the source premise; only its source-core evidence is
        # revoked, while the R02 relation and source object remain in scope.
        from dataclasses import replace
        from lcse_nextgen.evidence import (
            ClaimRecord, EvidenceRecord, EvidenceVerification,
        )
        from lcse_nextgen.evidence_store import EvidenceStoreSnapshot
        from lcse_nextgen.open_domain_scope import EvidenceDomainSnapshot, SemanticBinding
        from lcse_nextgen.ps_identity import (
            PIdIdentityProofNodeVerifier, SnapshotPSReductionProjector,
        )
        from lcse_nextgen.ps_identity_sources import (
            EvidenceBackedPSReductionSourceResolver,
            InMemoryPSIdentityTargetContractStore,
        )
        from test_ecological_environment_derivation import _contract_for
        from lcse_nextgen.eag_ps import generate_finite_candidates
        from lcse_nextgen.relation_semantics import (
            EcologicalRelationConstraint, EcologicalRelationKind,
            ecological_relation_precondition_basis_digest,
            ecological_relation_assignment_digest,
        )

        boundary = state["environment_parameter_boundary"]
        original_scope = state["relation_scope"]
        # Relation constraints are isolated per semantic relation. Keep the
        # expanded base scope constraint-free, then place only the R02 scope
        # constraint in the counterfactual frame snapshot.
        basis_scope = replace(original_scope, relation_constraints=())
        if not any(
            item.semantic_ref == relation_ref and item.kind == "RELATION"
            for item in basis_scope.semantic_domain.bindings
        ):
            relation_template = next(
                item for item in basis_scope.semantic_domain.bindings
                if item.kind == "RELATION"
            )
            r02_semantic_binding = SemanticBinding(
                semantic_ref=relation_ref,
                kind="RELATION",
                version=relation_template.version,
                signature_digest=digest({
                    "schema": "lcse-r02-relation-semantic-binding/1",
                    "relation_ref": relation_ref,
                    "relation_kind": "ENVIRONMENT_EVOLUTION",
                    "participant_refs": list(sorted(state["participants"])),
                    "environment_parameter_boundary_digest": boundary.boundary_digest,
                }),
            )
            basis_scope = replace(
                basis_scope,
                semantic_domain=replace(
                    basis_scope.semantic_domain,
                    bindings=tuple(sorted(
                        (*basis_scope.semantic_domain.bindings, r02_semantic_binding),
                        key=lambda item: item.semantic_ref,
                    )),
                ),
            )
        base_rule_snapshot_digest = dict(basis_scope.parameter_digests)["rule_snapshot"]
        participant_refs = tuple(sorted(state["participants"]))
        participant_bindings = tuple(sorted(
            state["participant_bindings"],
            key=lambda item: item.participant_ref,
        ))
        participant_binding_by_ref = {
            item.participant_ref: item for item in participant_bindings
        }
        participant_p_id_proof_refs = tuple(
            participant_binding_by_ref[ref].proof_ref for ref in participant_refs
        )
        existing_r02_constraints = tuple(
            item for item in original_scope.relation_constraints
            if item.relation_ref == relation_ref
        )
        if existing_r02_constraints:
            assert len(existing_r02_constraints) == 1
            r02_scope_constraint = existing_r02_constraints[0]
            frame_scope = replace(
                basis_scope, relation_constraints=existing_r02_constraints
            )
        else:
            environment_parameter_proof_ref = state[
                "environment_parameter_proof_ref"
            ]
            partial_obligation_kinds = tuple(sorted((
                "ENVIRONMENT_PARAMETER_ANCHORED",
                "SOURCE_CORE_BREAKAGE",
            )))
            partial_required_proof_refs = tuple(sorted((
                environment_parameter_proof_ref,
                core_proof_ref,
            )))
            partial_basis_digest = ecological_relation_precondition_basis_digest(
                participant_refs=participant_refs,
                participant_p_id_proof_refs=participant_p_id_proof_refs,
                scope_digest=basis_scope.scope_digest,
                evidence_snapshot_digest=state["bundle_evidence_snapshot"].snapshot_digest,
                domain_rule_snapshot_digest=base_rule_snapshot_digest,
                parameter_boundary_digest=boundary.boundary_digest,
            )
            partial_assignment_digest = ecological_relation_assignment_digest(
                EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
                partial_basis_digest,
                partial_obligation_kinds,
                partial_required_proof_refs,
                (),
                boundary.parameter_ref,
                environment_parameter_proof_ref,
                boundary.boundary_digest,
                boundary,
                None,
            )
            # The shared base-scope contract must bind this exact R02
            # assignment. Reuse its target semantics and signer, but do not
            # borrow the R01 relation-assignment commitment.
            target_contract_store = state["builder"].target_contract_store
            prior_scope_contract = target_contract_store.get(
                state["constraint"].proof_target_contract_ref,
            )
            assert prior_scope_contract is not None and not prior_scope_contract.validate()
            r02_scope_contract = state["local_authority"].sign(
                tenant_ref=prior_scope_contract.tenant_ref,
                scope_id=prior_scope_contract.scope_id,
                target_ref=prior_scope_contract.target_ref,
                semantic_version=prior_scope_contract.semantic_version,
                expected_structure_ref=prior_scope_contract.expected_structure_ref,
                expected_effect="LOCAL_PROOF:PROVEN",
                expected_assignment_digest=prior_scope_contract.expected_assignment_digest,
                relation_constraint_assignment_digest=partial_assignment_digest,
                ecological_relation_artifact_digest="",
                required_assumption_refs=prior_scope_contract.required_assumption_refs,
                required_proof_refs=prior_scope_contract.required_proof_refs,
                required_identity_target_refs=prior_scope_contract.required_identity_target_refs,
                structure_preclassification_digest=(
                    prior_scope_contract.structure_preclassification_digest
                ),
                issued_at=prior_scope_contract.issued_at,
                expires_at=prior_scope_contract.expires_at,
            )
            target_contract_store.contracts[
                r02_scope_contract.contract_ref
            ] = r02_scope_contract
            r02_scope_constraint = EcologicalRelationConstraint(
                constraint_ref="constraint:r02:source-core-scope",
                relation_ref=relation_ref,
                relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
                participant_refs=participant_refs,
                relation_constraint_basis_digest=partial_basis_digest,
                proof_target_assignment_digest=partial_assignment_digest,
                proof_target_contract_ref=r02_scope_contract.contract_ref,
                proof_obligation_kinds=partial_obligation_kinds,
                required_proof_refs=partial_required_proof_refs,
                relation_constraint_element_bindings=(),
                environment_parameter_ref=boundary.parameter_ref,
                environment_parameter_proof_ref=environment_parameter_proof_ref,
                parameter_boundary_digest=boundary.boundary_digest,
                environment_parameter_boundary=boundary,
                environment_evolution_transition_frame=None,
            )
            frame_scope = replace(
                basis_scope,
                relation_constraints=(r02_scope_constraint,),
            )
        # The scoped R02 relation constraint owns the target contract for
        # this source-proof scope. Keep the snapshot and signed contract's
        # relation-assignment commitment on the same immutable boundary.
        frame_scope = replace(
            frame_scope,
            target_contract_ref=r02_scope_constraint.proof_target_contract_ref,
        )
        base_scope = frame_scope
        assert base_scope.validate() == ()
        state["builder"].scope_snapshot_provider.snapshots[
            "open-domain-scope-sha256:" + base_scope.scope_digest
        ] = base_scope
        state["builder"].evidence_store.scoped_snapshots[
            (base_scope.scope_id, base_scope.claim_refs)
        ] = state["bundle_evidence_snapshot"]
        selected_core_predicate_refs = tuple(sorted(set(
            baseline.certificate_payload["selected"]
        )))
        assert selected_core_predicate_refs
        baseline_contract = state["baseline_contract"]
        baseline_generation = generate_finite_candidates(
            dict(baseline_contract.schema),
            dict(baseline_contract.constants),
            max_nodes=state["baseline_identity_service"].projector.max_candidate_nodes,
            generator=baseline_contract.candidate_generator_ref,
            generator_version=baseline_contract.candidate_generator_version,
        )
        selected_candidates = tuple(
            item for item in baseline_generation.candidates
            if item.candidate_id in selected_core_predicate_refs
        )
        denied_candidate = next(
            (item for item in selected_candidates if item.op in {"EQ", "NE"}),
            None,
        )
        assert denied_candidate is not None, (
            "R02 Γ0 core has no selected falsifiable atom: "
            + repr(tuple(
                (item.candidate_id, item.op, item.field, item.field_type, item.value)
                for item in selected_candidates
            ))
        )
        denied_core_predicate_ref = denied_candidate.candidate_id
        denied_core_field_ref = denied_candidate.field
        if denied_candidate.op == "NE":
            denial_value = denied_candidate.value
        elif denied_candidate.field_type == "Bool":
            denial_value = not denied_candidate.value
        elif denied_candidate.field_type == "Int":
            denial_value = denied_candidate.value + 1
        elif denied_candidate.field_type == "Real":
            denial_value = float(denied_candidate.value) + 1.0
        else:
            denial_value = str(denied_candidate.value) + "-counterfactual"
        denial_object_ref = (
            str(denial_value).lower()
            if denied_candidate.field_type == "Bool" else str(denial_value)
        )
        base_evidence = state["bundle_evidence_snapshot"]
        base_claims = {item.claim_id: item for item in base_evidence.claims}
        baseline_evidence_refs = tuple(sorted(set(
            baseline.certificate_payload["evidence_refs"]
        )))
        base_records = {item.evidence_id: item for item in base_evidence.records}
        assert set(baseline_evidence_refs).issubset(base_records)
        source_identity_evidence_refs = tuple(sorted(
            evidence_ref for evidence_ref in baseline_evidence_refs
            if getattr(base_claims.get(base_records[evidence_ref].claim_id),
                       "subject_ref", None) == source_ref
        ))
        assert source_identity_evidence_refs

        source_claim = next(
            item for item in base_evidence.claims
            if item.subject_ref == source_ref
        )
        parameter_anchor_claim = ClaimRecord(
            "claim:r02:environment-parameter-anchor",
            source_ref,
            "environment-parameter-boundary",
            boundary.expanded_value_digest,
            frame_scope.scope_id,
            source_claim.semantics_version,
        )
        denied_core_claim = ClaimRecord(
            "claim:r02:source-core-denial",
            source_ref,
            denied_core_field_ref,
            denial_object_ref,
            frame_scope.scope_id,
            source_claim.semantics_version,
        )
        parameter_anchor_evidence_ref = "evidence:r02:environment-parameter-anchor"
        denial_evidence_ref = "evidence:r02:source-core-denial"
        parameter_anchor_payload = {
            "claim_id": parameter_anchor_claim.claim_id,
            "tenant_ref": frame_scope.tenant_ref,
            "scope_id": frame_scope.scope_id,
            "semantics_version": parameter_anchor_claim.semantics_version,
            "subject_ref": parameter_anchor_claim.subject_ref,
            "predicate_ref": parameter_anchor_claim.predicate_ref,
            "object_ref": parameter_anchor_claim.object_ref,
            "environment_parameter_anchor": True,
            "environment_parameter_ref": boundary.parameter_ref,
            "environment_parameter_boundary_digest": boundary.boundary_digest,
            "baseline_value_digest": boundary.baseline_value_digest,
            "expanded_value_digest": boundary.expanded_value_digest,
        }
        parameter_anchor_record = EvidenceRecord(
            evidence_id=parameter_anchor_evidence_ref,
            claim_id=parameter_anchor_claim.claim_id,
            polarity="SUPPORTS",
            source_ref="source:r02:environment-parameter-boundary",
            source_family="family:r02:environment-parameter-boundary",
            scope_id=frame_scope.scope_id,
            observed_at=(state["NOW"] - timedelta(seconds=30)).isoformat(),
            payload=parameter_anchor_payload,
            payload_digest=digest(parameter_anchor_payload),
            verification=EvidenceVerification.VERIFIED,
            valid_until=(state["NOW"] + timedelta(hours=1)).isoformat(),
        )
        source_core_semantic_fact_digest = digest({
            "schema": "lcse-r02-source-core-semantic-fact/1",
            "relation_ref": relation_ref,
            "source_ref": source_ref,
            "source_identity_receipt_ref": baseline.receipt.receipt_ref,
            "source_identity_projection_digest": baseline_projection_digest,
            "denied_core_predicate_ref": denied_core_predicate_ref,
            "denied_core_field_ref": denied_core_field_ref,
            "environment_parameter_boundary_digest": boundary.boundary_digest,
            "baseline_value_digest": boundary.baseline_value_digest,
            "expanded_value_digest": boundary.expanded_value_digest,
            "denial_evidence_facts": [{
                "evidence_ref": denial_evidence_ref,
                "field_ref": denied_core_field_ref,
                "object_ref": denial_object_ref,
            }],
        })
        denied_constraint_ref = EcologicalSourceCoreCounterfactualFrameV1.constraint_ref_for(
            relation_ref, source_ref, denied_core_predicate_ref,
        )
        denial_payload = {
            "claim_id": denied_core_claim.claim_id,
            "tenant_ref": frame_scope.tenant_ref,
            "scope_id": frame_scope.scope_id,
            "semantics_version": denied_core_claim.semantics_version,
            "subject_ref": denied_core_claim.subject_ref,
            "predicate_ref": denied_core_claim.predicate_ref,
            "object_ref": denied_core_claim.object_ref,
            "denied_core_field_ref": denied_core_field_ref,
            "relation_ref": relation_ref,
            "denied_target_ref": source_ref,
            "denied_constraint_ref": denied_constraint_ref,
            "denial_mode": "SOURCE_CORE_BREAKAGE",
            "denied_core_predicate_ref": denied_core_predicate_ref,
            "environment_parameter_boundary_digest": boundary.boundary_digest,
            "source_identity_proof_ref": state["baseline_attestation"].binding.proof_ref,
            "source_identity_scope_digest": baseline.receipt.scope_digest,
            "source_identity_certificate_digest": baseline.receipt.certificate_digest,
            "source_identity_contract_ref": baseline.receipt.identity_contract_ref,
            "source_identity_receipt_ref": baseline.receipt.receipt_ref,
            "source_identity_projection_digest": baseline_projection_digest,
            "source_core_semantic_fact_digest": source_core_semantic_fact_digest,
        }
        denial_record = EvidenceRecord(
            evidence_id=denial_evidence_ref,
            claim_id=denied_core_claim.claim_id,
            polarity="SUPPORTS",
            source_ref="source:r02:source-core-breakage",
            source_family="family:r02:source-core-breakage",
            scope_id=frame_scope.scope_id,
            observed_at=(state["NOW"] - timedelta(seconds=20)).isoformat(),
            payload=denial_payload,
            payload_digest=digest(denial_payload),
            verification=EvidenceVerification.VERIFIED,
            valid_until=(state["NOW"] + timedelta(hours=1)).isoformat(),
            provenance_refs=(parameter_anchor_evidence_ref,),
        )
        pinned_evidence_verifier = state["pinned_profile"].evidence_verifier
        pinned_revocation_verifier = state["pinned_profile"].revocation_verifier
        parameter_anchor_receipt = pinned_evidence_verifier.sign(
            parameter_anchor_record,
            verified_at=(state["NOW"] - timedelta(seconds=20)).isoformat(),
            expires_at=(state["NOW"] + timedelta(hours=1)).isoformat(),
        )
        denial_receipt = pinned_evidence_verifier.sign(
            denial_record,
            verified_at=(state["NOW"] - timedelta(seconds=10)).isoformat(),
            expires_at=(state["NOW"] + timedelta(hours=1)).isoformat(),
        )
        source_revocations = tuple(
            pinned_revocation_verifier.sign(
                evidence_ref,
                "COUNTERFACTUAL_SOURCE_CORE_BREAKAGE",
                "authority:r02:source-core-breakage",
                state["NOW"].isoformat(),
            )
            for evidence_ref in source_identity_evidence_refs
        )
        counterfactual_snapshot_candidate = EvidenceStoreSnapshot(
            claims=tuple(sorted(
                (*base_evidence.claims, parameter_anchor_claim, denied_core_claim),
                key=lambda item: item.claim_id,
            )),
            records=tuple(sorted(
                (*base_evidence.records, parameter_anchor_record, denial_record),
                key=lambda item: item.evidence_id,
            )),
            verification_receipts=tuple(sorted(
                (*base_evidence.verification_receipts,
                 parameter_anchor_receipt, denial_receipt),
                key=lambda item: item.evidence_id,
            )),
            snapshot_digest="",
            created_at=state["NOW"].isoformat(),
            tenant_ref=base_evidence.tenant_ref,
            revocation_receipts=tuple(sorted(
                (*base_evidence.revocation_receipts, *source_revocations),
                key=lambda item: item.evidence_id,
            )),
        )
        counterfactual_snapshot = replace(
            counterfactual_snapshot_candidate,
            snapshot_digest=counterfactual_snapshot_candidate.computed_digest(),
        )
        assert counterfactual_snapshot.validate() == ()

        counterfactual_scope = replace(
            frame_scope,
            identity_lock_required=True,
            identity_target_refs=tuple(sorted(set(
                frame_scope.identity_target_refs + (source_ref,)
            ))),
            related_claim_refs=tuple(sorted(set(
                frame_scope.related_claim_refs
                + (parameter_anchor_claim.claim_id, denied_core_claim.claim_id)
            ))),
        )
        counterfactual_evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
            counterfactual_snapshot,
            claim_ids=counterfactual_scope.claim_refs,
            scope_id=counterfactual_scope.scope_id,
        )
        counterfactual_scope = replace(
            counterfactual_scope,
            evidence_domain=counterfactual_evidence_domain,
        )
        assert counterfactual_scope.validate() == ()

        counterfactual_contract = _contract_for(
            counterfactual_scope,
            counterfactual_snapshot,
            state["baseline_contract"],
            state["contract_signer"],
            source_ref,
        )
        counterfactual_store = InMemoryPSIdentityTargetContractStore(
            counterfactual_scope.tenant_ref,
        )
        assert counterfactual_store.put(counterfactual_contract) is True
        baseline_resolver = state["baseline_resolver"]
        denial_resolver = EvidenceBackedPSReductionSourceResolver(
            contract_store=counterfactual_store,
            contract_verifier=baseline_resolver.contract_verifier,
            evidence_verifier=pinned_evidence_verifier,
            revocation_verifier=pinned_revocation_verifier,
            predicate_proposal_provider=getattr(
                baseline_resolver, "predicate_proposal_provider", None,
            ),
            proposal_batch_store=getattr(
                baseline_resolver, "proposal_batch_store", None,
            ),
        )
        denial_projector = SnapshotPSReductionProjector(denial_resolver)
        denial_projection = denial_projector.project(
            counterfactual_scope,
            counterfactual_snapshot,
            target_structure_ref=source_ref,
            generation=None,
            now=state["NOW"],
        )
        assert denial_projection.validate() == ()
        denial_generation = denial_projector.generation_for_projection(
            denial_projection,
        )
        counterfactual_language_digest = digest({
            "language_ref": denial_projection.candidate_language_ref,
            "language_version": denial_projection.candidate_language_version,
            "manifest_digest": denial_generation.manifest.manifest_hash,
            "grammar_version": denial_generation.manifest.grammar_version,
            "generator_ref": denial_projection.candidate_generator_ref,
            "generator_version": denial_projection.candidate_generator_version,
            "complete": denial_projection.candidate_language_complete,
        })
        assert counterfactual_language_digest == baseline.receipt.candidate_language_digest
        denial_universe = tuple(sorted(
            item.object_ref for item in counterfactual_scope.object_domain.entries
        ))
        denial_table = {
            candidate_ref: dict(values)
            for candidate_ref, values in denial_projection.truth_table
        }
        denial_truth_table = tuple(
            (
                candidate_ref,
                tuple(
                    (object_ref, denial_table[candidate_ref][object_ref])
                    for object_ref in denial_universe
                ),
            )
            for candidate_ref in selected_core_predicate_refs
        )
        assert denial_truth_table
        source_false_predicates = tuple(
            candidate_ref for candidate_ref in selected_core_predicate_refs
            if denial_table[candidate_ref][source_ref].value == "FALSE"
        )
        assert denied_core_predicate_ref in source_false_predicates

        source_core_frame = EcologicalSourceCoreCounterfactualFrameV1.create(
            relation_ref=relation_ref,
            denied_target_ref=source_ref,
            base_scope_digest=base_scope.scope_digest,
            scope_snapshot_ref=(
                "open-domain-scope-sha256:" + counterfactual_scope.scope_digest
            ),
            scope_snapshot=counterfactual_scope,
            evidence_snapshot=counterfactual_snapshot,
            source_ref=source_ref,
            denied_core_predicate_ref=denied_core_predicate_ref,
            source_identity_proof_ref=state["baseline_attestation"].binding.proof_ref,
            source_identity_scope_digest=baseline.receipt.scope_digest,
            source_identity_certificate_digest=baseline.receipt.certificate_digest,
            source_identity_contract_ref=baseline.receipt.identity_contract_ref,
            source_identity_receipt_ref=baseline.receipt.receipt_ref,
            source_identity_projection_digest=baseline_projection_digest,
            selected_core_predicate_refs=selected_core_predicate_refs,
            environment_parameter_boundary=boundary,
            counterfactual_projection_digest=denial_projection.projection_digest,
            counterfactual_truth_table_digest=digest(denial_truth_table),
            denial_evidence_refs=(denial_evidence_ref,),
            revoked_source_identity_evidence_refs=source_identity_evidence_refs,
            source_core_semantic_fact_digest=source_core_semantic_fact_digest,
        )
        assert source_core_frame.validate() == ()
        state["builder"].scope_snapshot_provider.snapshots[
            source_core_frame.scope_snapshot_ref
        ] = source_core_frame.scope_snapshot
        state["builder"].evidence_store.counterfactual_snapshots[
            (
                source_core_frame.scope_snapshot.scope_id,
                source_core_frame.scope_snapshot.claim_refs,
            )
        ] = source_core_frame.evidence_snapshot
        frame_payload = _jsonable(source_core_frame)
        roundtrip_frame = _hydrate(EcologicalCounterfactualFrameV1, frame_payload)
        assert isinstance(roundtrip_frame, EcologicalSourceCoreCounterfactualFrameV1)
        assert roundtrip_frame.validate() == ()

        truth_table = denial_truth_table
        source_core_witness_body = {
            "schema": "lcse-r02-source-core-denial-witness/1",
            "source_ref": source_ref,
            "target_ref": source_ref,
            "denied_constraint_ref": source_core_frame.denied_constraint_ref,
            "counterfactual_relation_constraint_basis_digest": "",
            "counterfactual_relation_basis_digest": "",
            "counterfactual_contract_ref": counterfactual_contract.contract_ref,
            "counterfactual_scope_digest": counterfactual_scope.scope_digest,
            "counterfactual_evidence_snapshot_digest": counterfactual_snapshot.snapshot_digest,
            "counterfactual_projection_digest": denial_projection.projection_digest,
            "candidate_language_digest": counterfactual_language_digest,
            "selected_predicate_refs": list(selected_core_predicate_refs),
            "denial_evidence_refs": [denial_evidence_ref],
            "truth_table": _jsonable(truth_table),
            "denial_mode": source_core_frame.denial_mode,
            "denied_core_predicate_ref": denied_core_predicate_ref,
            "source_identity_proof_ref": source_core_frame.source_identity_proof_ref,
            "source_identity_scope_digest": source_core_frame.source_identity_scope_digest,
            "source_identity_certificate_digest": source_core_frame.source_identity_certificate_digest,
            "source_identity_contract_ref": source_core_frame.source_identity_contract_ref,
            "source_identity_receipt_ref": source_core_frame.source_identity_receipt_ref,
            "source_identity_projection_digest": source_core_frame.source_identity_projection_digest,
            "environment_parameter_boundary_digest": boundary.boundary_digest,
            "counterfactual_core_basis_digest": source_core_frame.counterfactual_core_basis_digest,
            "source_core_semantic_fact_digest": source_core_semantic_fact_digest,
            "revoked_source_identity_evidence_refs": list(source_identity_evidence_refs),
        }
        source_core_witness_body["witness_digest"] = digest(source_core_witness_body)
        core_proof_ref = "proof:two-pid-r02:source-core-breakage"
        category_proof_ref = "proof:two-pid-r02:source-category-alienation"
        source_identity_certificate = state["baseline_p_id_certificate"]
        source_core_denial_certificate = build_p_id_counterfactual_denial_certificate_v2(
            proof_ref=core_proof_ref,
            scope_digest=frame_scope.scope_digest,
            source_identity_certificate=source_identity_certificate,
            relation_ref=relation_ref,
            denied_target_ref=source_ref,
            counterfactual_contract_ref=counterfactual_contract.contract_ref,
            counterfactual_contract_payload=counterfactual_contract.to_payload(),
            counterfactual_scope_digest=counterfactual_scope.scope_digest,
            counterfactual_evidence_snapshot_digest=counterfactual_snapshot.snapshot_digest,
            counterfactual_projection_digest=denial_projection.projection_digest,
            candidate_language_digest=counterfactual_language_digest,
            selected_predicate_refs=selected_core_predicate_refs,
            truth_table_digest=digest(truth_table),
            denial_evidence_refs=(denial_evidence_ref,),
            evidence_refs=tuple(sorted(
                set(source_identity_certificate.nodes[0].evidence_refs)
                | {parameter_anchor_evidence_ref, denial_evidence_ref}
            )),
            witness_body=source_core_witness_body,
            checker_version=baseline.receipt.checker_version,
            p_id_reference_rule_digest=state["rule_digests"][
                "rule:lcse.ecological.proof_reference.p_id"
            ],
            created_at=state["NOW"].isoformat(),
            denied_constraint_ref=source_core_frame.denied_constraint_ref,
            source_core_frame=source_core_frame,
        )
        assert source_core_denial_certificate.validate() == ()
        denial_assignment = source_core_denial_certificate.nodes[-1].output_structure[
            "assignment"
        ]
        assert denial_assignment["denial_mode"] == "SOURCE_CORE_BREAKAGE"
        assert denial_assignment["source_core_semantic_fact_digest"] == (
            source_core_frame.source_core_semantic_fact_digest
        )
        initial_denial_node_output_digest = (
            source_core_denial_certificate.nodes[-1].output_digest
        )

        # Independently replay the typed denial node against the stored Γ0
        # receipt, the signed Γ1 counterfactual contract, and the exact
        # evidence/revocation snapshot. This is not a synthetic truth-table pass.
        from copy import copy
        denial_service = copy(state["baseline_identity_service"])
        denial_service.projector = SnapshotPSReductionProjector(
            EvidenceBackedPSReductionSourceResolver(
                contract_store=state["baseline_resolver"].contract_store,
                contract_verifier=state["baseline_resolver"].contract_verifier,
                evidence_verifier=pinned_evidence_verifier,
                revocation_verifier=pinned_revocation_verifier,
                predicate_proposal_provider=getattr(
                    state["baseline_resolver"], "predicate_proposal_provider", None,
                ),
                proposal_batch_store=getattr(
                    state["baseline_resolver"], "proposal_batch_store", None,
                ),
            )
        )
        source_identity_claim = next(
            item for item in base_evidence.claims
            if item.claim_id == source_identity_certificate.nodes[0].claim_ref
        )
        denial_verification = PIdIdentityProofNodeVerifier(
            denial_service,
        ).verify_counterfactual_denial_node(
            source_core_denial_certificate.nodes[-1],
            source_core_denial_certificate.nodes[0],
            scope_snapshot=counterfactual_scope,
            evidence_snapshot=counterfactual_snapshot,
            claim=source_identity_claim,
            denied_constraint_ref=source_core_frame.denied_constraint_ref,
            counterfactual_frame=source_core_frame,
            now=state["NOW"],
        )
        assert denial_verification.status == "PROVEN", denial_verification

        # Deliberately do not read the shared helper's expanded-A receipt:
        # R02 source identity is fixed exclusively by the Γ0 P_ID receipt.
        # The counterfactual Γ1 projection above is recomputed from the signed
        # denial and environment-boundary evidence, then independently replayed
        # by the P_ID denial verifier and the V6 subprocess checker.
        source_core_after_digest = digest({
            "schema": "lcse-r02-counterfactual-source-core-after/1",
            "source_ref": source_ref,
            "counterfactual_projection_digest": source_core_frame.counterfactual_projection_digest,
            "counterfactual_truth_table_digest":
                source_core_frame.counterfactual_truth_table_digest,
            "false_predicate_refs": list(denial_verification.false_predicate_refs),
        })
        import json
        from lcse_nextgen.relation_semantics import (
            EcologicalSourceCategoryAlienationWitnessV1,
        )
        category_witness = EcologicalSourceCategoryAlienationWitnessV1.create(
            source_ref=source_ref,
            logic_layer_ref=state["scope"].logic_layer_ref,
            source_identity_before_digest=denial_assignment[
                "source_identity_projection_digest"
            ],
            source_identity_receipt_ref=denial_assignment[
                "source_identity_receipt_ref"
            ],
            source_core_predicate_refs_digest=denial_assignment[
                "counterfactual_selected_predicate_refs_digest"
            ],
            denied_constraint_ref=denial_assignment["denied_constraint_ref"],
            denied_core_predicate_ref=denial_assignment["denied_core_predicate_ref"],
            counterfactual_contract_ref=denial_assignment["counterfactual_contract_ref"],
            counterfactual_contract_payload_digest=denial_assignment[
                "counterfactual_contract_payload_digest"
            ],
            counterfactual_scope_digest=denial_assignment["counterfactual_scope_digest"],
            counterfactual_evidence_snapshot_digest=denial_assignment[
                "counterfactual_evidence_snapshot_digest"
            ],
            counterfactual_projection_digest=denial_assignment[
                "counterfactual_projection_digest"
            ],
            counterfactual_truth_table_digest=denial_assignment[
                "counterfactual_truth_table_digest"
            ],
            denial_evidence_refs_digest=denial_assignment[
                "denial_evidence_refs_digest"
            ],
            environment_parameter_boundary_digest=denial_assignment[
                "environment_parameter_boundary_digest"
            ],
            source_core_breakage_proof_ref=core_proof_ref,
            source_core_denial_node_output_digest=initial_denial_node_output_digest,
            source_category_alienation_proof_ref=category_proof_ref,
        )
        category_before_ref = category_witness.source_category_before_ref
        category_after_ref = category_witness.source_category_after_ref
        transition = EcologicalEnvironmentEvolutionSourceTransitionResultV1(
            source_ref=source_ref,
            source_identity_before_digest=baseline_projection_digest,
            source_core_before_digest=baseline_projection_digest,
            source_core_after_digest=source_core_after_digest,
            source_category_before_ref=category_before_ref,
            source_category_after_ref=category_after_ref,
            source_core_breakage_witness_digest=digest({
                "schema": "lcse-r02-source-core-breakage-witness/2",
                "source_core_frame_basis_digest":
                    source_core_frame.counterfactual_core_basis_digest,
                "source_identity_receipt_ref":
                    source_core_frame.source_identity_receipt_ref,
                "source_core_semantic_fact_digest":
                    source_core_frame.source_core_semantic_fact_digest,
                "environment_parameter_boundary_digest":
                    source_core_frame.environment_parameter_boundary_digest,
                "denial_node_output_digest":
                    source_core_denial_certificate.nodes[-1].output_digest,
                "denial_verification_status": denial_verification.status,
                "false_predicate_refs": list(denial_verification.false_predicate_refs),
                "source_core_after_digest": source_core_after_digest,
            }),
            source_category_transition_witness_digest=category_witness.content_digest,
            logic_layer_ref=state["scope"].logic_layer_ref,
            source_core_breakage_proof_ref=core_proof_ref,
            source_category_alienation_proof_ref=category_proof_ref,
        )
        assert transition.validate() == ()
        assert category_witness.validate() == ()
        assert category_witness.content_digest == (
            transition.source_category_transition_witness_digest
        )

        # This local source-proof frame is deliberately scoped to the R02
        # source-core subunit. The complete schema/9 relation artifact later
        # supplies the canonical R02 witness manifest and semantic binding.
        successor_refs = tuple(ref for ref in participant_refs if ref != source_ref)
        relation_frame_binding_fields = {
            "relation_scope_basis_digest": frame_scope.relation_basis_digest,
            "relation_evidence_snapshot_digest":
                state["bundle_evidence_snapshot"].snapshot_digest,
            "relation_rule_snapshot_digest": base_rule_snapshot_digest,
            "relation_ref": relation_ref,
            "relation_constraint_basis_digest":
                r02_scope_constraint.relation_constraint_basis_digest,
            "proof_target_assignment_digest":
                r02_scope_constraint.proof_target_assignment_digest,
            "participant_refs_digest": digest(list(participant_refs)),
            "participant_identity_bindings_digest": digest([
                item.body() for item in participant_bindings
            ]),
            # Schema/9 R02 binds the typed transition frame through the
            # semantic-binding digest; R01's environment-derivation frame
            # fields must remain absent on this discriminated path.
            "environment_parameter_boundary_digest": boundary.boundary_digest,
            "relation_constraint_element_refs_digest": digest([]),
            "relation_constraint_element_bindings_digest": digest([]),
            "source_core_breakage_fact_digest": transition.core_breakage_fact_digest,
            "source_category_alienation_fact_digest": transition.category_alienation_fact_digest,
            "obligation_witness_manifest_digest": digest({
                "schema": "lcse-r02-source-core-local-witness-manifest/1",
                "relation_ref": relation_ref,
                "source_ref": source_ref,
                "source_core_semantic_fact_digest":
                    source_core_frame.source_core_semantic_fact_digest,
                "source_core_breakage_witness_digest":
                    transition.source_core_breakage_witness_digest,
                "source_category_transition_witness_digest":
                    transition.source_category_transition_witness_digest,
                "source_category_witness_json": json.dumps(
                    category_witness.body(), sort_keys=True, separators=(",", ":"),
                    ensure_ascii=False,
                ),
                "parameter_boundary_digest": boundary.boundary_digest,
            }),
            "semantic_binding_digest": digest({
                "schema": "lcse-r02-source-core-local-semantic-binding/1",
                "relation_ref": relation_ref,
                "source_transition_result_digest": transition.content_digest,
                "parameter_boundary_digest": boundary.boundary_digest,
                "source_ref": source_ref,
                "successor_refs": list(successor_refs),
            }),
        }
        # The exact Γ0 receipt is a typed child node of the R02 source-core
        # proof. Its reference node also carries the frozen relation-frame
        # commitments consumed by the shared R02 obligation rule.
        baseline_binding_provisional = replace(
            state["baseline_binding"],
            semantic_role="PARTICIPANT_P_ID_IDENTITY",
            subject_ref=source_ref,
            semantic_fact_digest=baseline.projection_digest,
            certificate_node_ref="proof-node:000:r02-core-frame",
            source_evidence_refs=tuple(sorted(set(
                state["baseline_attestation"].identity_record.certificate_payload[
                    "evidence_refs"
                ]
            ))),
            **relation_frame_binding_fields,
            expected_output_digest="0" * 64,
        )
        baseline_binding = replace(
            baseline_binding_provisional,
            expected_output_digest=digest(_proof_reference_output(
                baseline_binding_provisional,
            )),
        )
        baseline_reference_node = ProofCertificateNodeV2(
            node_ref=baseline_binding.certificate_node_ref,
            rule_ref=baseline_binding.rule_ref,
            rule_version=baseline_binding.rule_version,
            rule_digest=baseline_binding.rule_digest,
            input_node_refs=(),
            input_slot_refs=(),
            claim_ref=state["scope"].claim_ref,
            evidence_refs=baseline_binding.source_evidence_refs,
            assumption_refs=(),
            output_structure=_proof_reference_output(baseline_binding),
            output_digest=baseline_binding.expected_output_digest,
        )
        source_core_denial_certificate = build_p_id_counterfactual_denial_certificate_v2(
            proof_ref=core_proof_ref,
            scope_digest=frame_scope.scope_digest,
            source_identity_certificate=source_identity_certificate,
            relation_ref=source_core_frame.relation_ref,
            denied_target_ref=source_ref,
            counterfactual_contract_ref=counterfactual_contract.contract_ref,
            counterfactual_contract_payload=counterfactual_contract.to_payload(),
            counterfactual_scope_digest=counterfactual_scope.scope_digest,
            counterfactual_evidence_snapshot_digest=counterfactual_snapshot.snapshot_digest,
            counterfactual_projection_digest=denial_projection.projection_digest,
            candidate_language_digest=counterfactual_language_digest,
            selected_predicate_refs=selected_core_predicate_refs,
            truth_table_digest=digest(truth_table),
            denial_evidence_refs=(denial_evidence_ref,),
            evidence_refs=tuple(sorted(
                set(source_identity_certificate.nodes[0].evidence_refs)
                | set(source_core_frame.denial_evidence_refs)
            )),
            witness_body=source_core_witness_body,
            checker_version=baseline.receipt.checker_version,
            p_id_reference_rule_digest=state["rule_digests"][
                "rule:lcse.ecological.proof_reference.p_id"
            ],
            created_at=state["NOW"].isoformat(),
            denied_constraint_ref=source_core_frame.denied_constraint_ref,
            source_core_frame=source_core_frame,
            source_reference_node=baseline_reference_node,
        )
        assert source_core_denial_certificate.validate() == ()
        assert source_core_denial_certificate.nodes[0] == baseline_reference_node
        assert source_core_denial_certificate.nodes[-1].output_digest == (
            initial_denial_node_output_digest
        )
        final_denial_verification = PIdIdentityProofNodeVerifier(
            state["baseline_identity_service"],
        ).verify_counterfactual_denial_node(
            source_core_denial_certificate.nodes[-1],
            source_core_denial_certificate.nodes[0],
            scope_snapshot=counterfactual_scope,
            evidence_snapshot=counterfactual_snapshot,
            claim=source_identity_claim,
            denied_constraint_ref=source_core_frame.denied_constraint_ref,
            counterfactual_frame=source_core_frame,
            now=state["NOW"],
        )
        assert final_denial_verification.status == denial_verification.status == "PROVEN"
        assert final_denial_verification.false_predicate_refs == (
            denial_verification.false_predicate_refs
        )

        core_source = _build_local_source(
            base_scope,
            core_proof_ref,
            (),
            (),
            state["local_authority"],
            state["NOW"],
            rule_digests=state["rule_digests"],
            claim_ref=base_scope.claim_ref,
            root_rule_ref=state["r02_local_source_root_rule_refs"]["SOURCE_CORE_BREAKAGE"],
            extra_nodes=source_core_denial_certificate.nodes,
            input_slot_refs=(
                "slot:ecological-obligation:000",
                "slot:ecological-obligation:001",
            ),
            root_expression=state["r02_local_source_root_expressions"][
                "SOURCE_CORE_BREAKAGE"
            ],
            evidence_refs=tuple(sorted(
                set(baseline_binding.source_evidence_refs)
                | {parameter_anchor_evidence_ref, denial_evidence_ref}
            )),
            semantic_role="R02_SOURCE_CORE_BREAKAGE",
            subject_ref=source_ref,
            semantic_fact_kind="R02_SOURCE_CORE_BREAKAGE",
            semantic_fact_ref=relation_ref,
            semantic_fact_digest=transition.core_breakage_fact_digest,
        )
        core_binding_provisional = _local_source_binding(
            core_source,
            "proof-node:two-pid-r02:relation-core-breakage",
            rule_digest=state["local_reference_digest"],
            rule_ref=state["local_reference_rule"],
            semantic_role="R02_SOURCE_CORE_BREAKAGE",
            subject_ref=source_ref,
            semantic_fact_digest=transition.core_breakage_fact_digest,
        )
        core_binding_frame_provisional = replace(
            core_binding_provisional,
            **relation_frame_binding_fields,
            expected_output_digest="0" * 64,
        )
        core_binding = replace(
            core_binding_frame_provisional,
            expected_output_digest=digest(_proof_reference_output(
                core_binding_frame_provisional,
            )),
        )
        category_source = _build_local_source(
            base_scope,
            category_proof_ref,
            (core_proof_ref,),
            (core_binding,),
            state["local_authority"],
            state["NOW"],
            rule_digests=state["rule_digests"],
            claim_ref=base_scope.claim_ref,
            root_rule_ref=state["r02_local_source_root_rule_refs"]["SOURCE_CATEGORICAL_ALIENATION"],
            input_slot_refs=("slot:ecological-obligation:000",),
            root_expression=state["r02_local_source_root_expressions"][
                "SOURCE_CATEGORICAL_ALIENATION"
            ],
            evidence_refs=tuple(sorted(set(core_source["proof"].evidence_refs))),
            semantic_role="R02_SOURCE_CATEGORICAL_ALIENATION",
            subject_ref=source_ref,
            semantic_fact_kind="R02_SOURCE_CATEGORICAL_ALIENATION",
            semantic_fact_ref=relation_ref,
            semantic_fact_digest=transition.category_alienation_fact_digest,
        )
        category_binding_provisional = _local_source_binding(
            category_source,
            "proof-node:two-pid-r02:relation-category-alienation",
            rule_digest=state["local_reference_digest"],
            rule_ref=state["local_reference_rule"],
            semantic_role="R02_SOURCE_CATEGORICAL_ALIENATION",
            subject_ref=source_ref,
            semantic_fact_digest=transition.category_alienation_fact_digest,
        )
        category_binding_frame_provisional = replace(
            category_binding_provisional,
            **relation_frame_binding_fields,
            expected_output_digest="0" * 64,
        )
        category_binding = replace(
            category_binding_frame_provisional,
            expected_output_digest=digest(_proof_reference_output(
                category_binding_frame_provisional,
            )),
        )

        historical = tuple(state["historical_proofs"])
        new_proofs = (core_source["proof"], category_source["proof"])
        plan = build_proof_revalidation_plan(
            (*historical, *new_proofs),
            ScopeExpansionDelta(base_scope.to_local_scope()),
            now=state["NOW"],
            force_revalidate_refs=tuple(sorted(
                item.proof_ref for item in (*historical, *new_proofs)
            )),
        )
        tasks = {item.proof_ref: item for item in plan.tasks}

        baseline_attestation = replace(
            state["baseline_attestation"],
            relation_ref=relation_ref,
            parent_proof_ref=core_proof_ref,
            binding=baseline_binding,
            schema_version="lcse-ecological-proof-reference-attestation/4",
        )
        def local_attestation(
            source, binding, *, nested_attestations=(), counterfactual_frames=(),
        ):
            proof = source["proof"]
            contract = source["contract"]
            task = tasks[proof.proof_ref]
            # Register the exact source-proof scope and contract in the existing
            # V6 stores; the source builder adds both to the parent scope.
            scope_provider = state["builder"].scope_snapshot_provider
            # Register both committed scope boundaries: the original
            # relation scope used by the replay plan and the narrower
            # local-proof scope carrying its signed source contract.
            scope_provider.snapshots[
                "open-domain-scope-sha256:" + base_scope.scope_digest
            ] = base_scope
            source_scope_snapshot = source["scope_snapshot"]
            scope_provider.snapshots[
                "open-domain-scope-sha256:" + source_scope_snapshot.scope_digest
            ] = source_scope_snapshot
            contract_store = state["builder"].target_contract_store
            contract_store.contracts[contract.contract_ref] = contract
            replay_bundle = state["builder"].build(
                plan,
                task,
                proof,
                source["certificate"],
                ecological_proof_reference_attestations=tuple(nested_attestations),
                ecological_counterfactual_frames=tuple(counterfactual_frames),
            )
            decision = state["worker"].check_with_bundle(
                plan,
                task,
                proof,
                source["certificate"],
                replay_bundle,
                idempotency_key=task.task_id,
                heartbeat=lambda: None,
            )
            if decision.status is not ProofRevalidationStatus.PASS:
                from lcse_nextgen.proof_checker_worker import evaluate_bundle
                diagnostic = evaluate_bundle(replay_bundle, state["pinned_profile"])
                raise AssertionError(
                    "R02_LOCAL_SOURCE_V6_REPLAY_FAILED|"
                    + proof.proof_ref + "|"
                    + getattr(state["pinned_profile"], "last_v6_failure_reason", "")
                    + "|ecological_reasons="
                    + str(getattr(
                        state["pinned_profile"],
                        "last_ecological_artifact_inconclusive_reasons",
                        (),
                    ))
                    + "|local_attestation_failure="
                    + str(getattr(
                        state["pinned_profile"],
                        "last_local_proof_attestation_failure",
                        "",
                    ))
                    + "|p_id_attestation_failure="
                    + str(getattr(
                        state["pinned_profile"],
                        "_last_p_id_attestation_error",
                        "",
                    ))
                    + "|" + str(diagnostic)
                )
            assert decision.input_bundle_digest == replay_bundle.bundle_digest
            replay_digest = replay_bundle.bundle_digest
            receipt = state["source_signer"].sign(
                task,
                status=decision.status,
                checker_version=state["source_checker_version"],
                issued_at=(state["NOW"] - timedelta(minutes=1)).isoformat(),
                expires_at=(state["NOW"] + timedelta(hours=1)).isoformat(),
                certificate_digest=proof.certificate_digest,
                dependency_refs=proof.dependency_refs,
                evidence_refs=proof.evidence_refs,
                assumption_refs=proof.assumption_refs,
                checker_ref=state["source_checker_ref"],
                input_bundle_digest=replay_digest,
            )
            return EcologicalProofReferenceAttestation(
                relation_ref=relation_ref,
                binding=binding,
                parent_proof_ref="",
                source_proof=proof,
                source_certificate=source["certificate"],
                source_scope_snapshot=source["scope_snapshot"],
                source_target_contract=contract,
                source_revalidation_task=task,
                source_revalidation_receipt=receipt,
                source_revalidation_scope=plan.new_scope,
                source_replay_bundle_digest=replay_digest,
                schema_version="lcse-ecological-proof-reference-attestation/4",
            )

        core_attestation = local_attestation(
            core_source,
            core_binding,
            nested_attestations=(baseline_attestation,),
            counterfactual_frames=(source_core_frame,),
        )
        nested_core_attestation = replace(
            core_attestation,
            parent_proof_ref=category_proof_ref,
        )
        category_attestation = local_attestation(
            category_source,
            category_binding,
            # The category proof consumes the already-attested core proof.
            # Γ0 P_ID is a grandchild beneath that core proof, not a duplicate
            # direct child of the category proof.
            nested_attestations=(nested_core_attestation,),
            counterfactual_frames=(),
        )
        attestations = tuple(sorted(
            (
                baseline_attestation, core_attestation,
                nested_core_attestation, category_attestation,
            ),
            key=lambda item: (
                item.relation_ref, item.parent_proof_ref, item.binding.proof_ref,
            ),
        ))
        for item in attestations:
            assert item.validate() == (), (
                item.binding.proof_ref, item.validate(),
            )
        assert core_proof_ref != state["source_a"]["proof"].proof_ref
        assert baseline_attestation.parent_proof_ref == core_proof_ref
        assert baseline_attestation.parent_proof_ref != state["source_a"]["proof"].proof_ref
        assert baseline.projection_digest == baseline_binding.semantic_fact_digest
        assert transition.core_breakage_fact_digest == core_binding.semantic_fact_digest
        assert transition.category_alienation_fact_digest == category_binding.semantic_fact_digest
        assert core_source["certificate"].root_node_ref != baseline_reference_node.node_ref
        assert core_source["certificate"].nodes[0].node_ref == baseline_reference_node.node_ref
        assert core_source["certificate"].nodes[1].node_kind == "P_ID_COUNTERFACTUAL_DENIAL"
        assert core_source["certificate"].nodes[-1].input_node_refs == (
            baseline_reference_node.node_ref,
            source_core_denial_certificate.nodes[-1].node_ref,
        )
        assert core_source["certificate"].nodes[-1].input_slot_refs == (
            "slot:ecological-obligation:000",
            "slot:ecological-obligation:001",
        )
        assert validate_proof_source_closure_graph(
            attestations,
            {
                core_binding.proof_ref: core_binding,
                category_binding.proof_ref: category_binding,
            },
            relation_ref,
        ) == ()

        # Verify the signed Γ0 identity and both role-bound local source
        # certificates through the same trust-profile verifiers used by V6.
        # This closes the earlier gap where shape-valid, fixture-signed
        # attestations were only checked structurally.
        verification_bundle = SimpleNamespace(
            proof=core_source["proof"],
            plan=plan,
            new_scope_snapshot=base_scope,
            evidence_snapshot=state["bundle_evidence_snapshot"],
            ecological_relation_artifacts=(),
            ecological_proof_reference_attestations=attestations,
            ecological_counterfactual_frames=(source_core_frame,),
        )
        category_verification_bundle = SimpleNamespace(
            **{
                **vars(verification_bundle),
                "proof": category_source["proof"],
            },
        )
        assert state["profile"]._verify_local_proof_attestation(
            verification_bundle, core_attestation, state["NOW"],
        ) is True, state["profile"].last_local_proof_attestation_failure
        assert state["profile"]._verify_p_id_attestation(
            verification_bundle, baseline_attestation, state["NOW"],
        ) is True, state["profile"]._last_p_id_attestation_error
        assert state["profile"]._verify_local_proof_attestation(
            category_verification_bundle, category_attestation, state["NOW"],
        ) is True, state["profile"].last_local_proof_attestation_failure
        assert state["profile"]._verify_local_proof_attestation(
            category_verification_bundle, nested_core_attestation, state["NOW"],
        ) is True, state["profile"].last_local_proof_attestation_failure
        assert state["profile"]._verify_p_id_attestation(
            category_verification_bundle, baseline_attestation, state["NOW"],
        ) is True, state["profile"]._last_p_id_attestation_error

        forged_baseline_record = replace(
            baseline_attestation.identity_record,
            receipt=replace(
                baseline_attestation.identity_record.receipt,
                signature="0" * len(baseline_attestation.identity_record.receipt.signature),
            ),
        )
        forged_baseline_attestation = replace(
            baseline_attestation, identity_record=forged_baseline_record,
        )
        assert state["profile"]._verify_p_id_attestation(
            verification_bundle, forged_baseline_attestation, state["NOW"],
        ) is False
        forged_core_receipt = replace(
            core_attestation.source_revalidation_receipt,
            signature="0" * len(core_attestation.source_revalidation_receipt.signature),
        )
        forged_core_attestation = replace(
            core_attestation, source_revalidation_receipt=forged_core_receipt,
        )
        assert state["profile"]._verify_local_proof_attestation(
            verification_bundle, forged_core_attestation, state["NOW"],
        ) is False
        forged_core_fact_binding = replace(
            core_attestation.binding,
            semantic_fact_digest="f" * 64,
            expected_output_digest="0" * 64,
        )
        forged_core_fact_binding = replace(
            forged_core_fact_binding,
            expected_output_digest=digest(_proof_reference_output(
                forged_core_fact_binding,
            )),
        )
        forged_core_fact_attestation = replace(
            core_attestation, binding=forged_core_fact_binding,
        )
        assert state["profile"]._verify_local_proof_attestation(
            verification_bundle, forged_core_fact_attestation, state["NOW"],
        ) is False

        expanded_receipt_substitution = replace(
            baseline_attestation,
            identity_contract=state["participant_contracts"][source_ref],
            identity_record=state["participant_records"][source_ref],
        )
        assert state["profile"]._verify_p_id_attestation(
            verification_bundle, expanded_receipt_substitution, state["NOW"],
        ) is False
        wrong_parent = replace(
            baseline_attestation,
            parent_proof_ref=state["source_a"]["proof"].proof_ref,
        )
        wrong_parent_bundle = SimpleNamespace(
            **{
                **vars(verification_bundle),
                "ecological_proof_reference_attestations": tuple(
                    wrong_parent if item is baseline_attestation else item
                    for item in attestations
                ),
            },
        )
        assert state["profile"]._verify_p_id_attestation(
            wrong_parent_bundle, wrong_parent, state["NOW"],
        ) is False

    _run_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding(
        tmp_path,
        integration_callback=inspect_r02_source_edge,
        include_environment_parameter_binding=True,
        include_r02_relation_profile=True,
    )


def test_shared_v6_fixture_registers_r02_evolution_profile_without_parallel_engine(tmp_path):
    def inspect_r02_profile(state):
        # Reuse the existing signed P_ID/V6 fixture as the temporal identity
        # substrate: A is independently issued in the nested Gamma0 baseline,
        # while B is independently issued in the expanded Gamma1 scope.
        baseline = state["baseline_record"]
        expanded_a = state["participant_records"]["object:a"]
        successor_b = state["participant_records"]["object:b"]
        assert state["baseline_scope"].identity_target_refs == ("object:a",)
        assert state["scope"].identity_target_refs == ("object:a", "object:b")
        assert baseline.receipt.scope_digest == (
            state["baseline_scope"].to_identity_local_scope("object:a").scope_digest
        )
        assert successor_b.receipt.scope_digest == (
            state["scope"].to_identity_local_scope("object:b").scope_digest
        )
        assert baseline.receipt.receipt_ref != expanded_a.receipt.receipt_ref
        assert baseline.projection_digest != successor_b.projection_digest
        assert baseline.projection_digest != expanded_a.projection_digest
        assert state["baseline_attestation"].identity_record.receipt.receipt_ref == (
            baseline.receipt.receipt_ref
        )
        assert any(
            item.binding.source_kind == "P_ID_RECEIPT"
            and item.binding.source_receipt_ref == baseline.receipt.receipt_ref
            for item in state["root_attestations"]
        )
        assert state["r02_relation_ref"] == "relation:environment-evolution:two-pid-artifact"
        assert any(
            binding.semantic_ref == state["r02_relation_ref"]
            and binding.kind == "RELATION"
            for binding in state["scope"].semantic_domain.bindings
        )
        published_refs = {"rule:" + rule.rule_id for rule in state["rule_snapshot"].rules}
        assert set(state["r02_obligation_rule_refs"].values()).issubset(published_refs)
        assert state["r02_root_rule_ref"] in published_refs
        assert set(state["r02_local_source_root_rule_refs"].values()).issubset(published_refs)
        assert set(state["r02_local_source_root_rule_refs"].values()).isdisjoint(
            set(state["r02_obligation_rule_refs"].values())
        )
        assert all(
            state["published_expression_by_rule"][rule_ref].effect == "LOCAL_PROOF:PROVEN"
            for rule_ref in state["r02_local_source_root_rule_refs"].values()
        )
        assert set(state["r02_obligation_kinds"]) == set(
            state["profile"].ecological_rule_profiles["ENVIRONMENT_EVOLUTION"]
        )
        assert all(
            state["published_expression_by_rule"][rule_ref].effect
            == "ECOLOGICAL_OBLIGATION:" + kind + ":PROVEN"
            for kind, rule_ref in state["r02_obligation_rule_refs"].items()
        )
        assert state["r02_root_expression"].effect == (
            "ECOLOGICAL_RELATION:ENVIRONMENT_EVOLUTION:PROVEN"
        )
        source_core_expression = state["r02_obligation_expressions"][
            state["r02_obligation_rule_refs"]["SOURCE_CORE_BREAKAGE"]
        ]
        source_core_slot = source_core_expression.input_slots[1]
        assert source_core_slot.required_effects == (
            "P_ID_COUNTERFACTUAL_DENIAL_PROVEN",
        )
        assert source_core_slot.required_proof_reference_source_kinds == ()
        assert source_core_slot.required_structure_refs == ("structure:object:a",)
        return True

    _run_two_real_participant_p_id_receipts_share_identity_scope_after_relation_target_binding(
        tmp_path,
        integration_callback=inspect_r02_profile,
        include_environment_parameter_binding=True,
        include_r02_relation_profile=True,
    )
