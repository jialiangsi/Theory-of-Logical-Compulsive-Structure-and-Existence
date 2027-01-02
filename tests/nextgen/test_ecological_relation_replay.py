from dataclasses import dataclass, replace
from datetime import datetime, timezone
from types import SimpleNamespace
import hashlib

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.proof_certificate_v2 import (
    ProofCertificateNodeV2, ProofCertificateV2, rule_protocol_digest_v2,
)
from lcse_nextgen.ecological_proof_reference_attestations import (
    EcologicalProofReferenceAttestation, validate_nested_proof_source_edge,
    validate_proof_source_closure_graph,
)
from lcse_nextgen.ecological_relation_replay import (
    EcologicalProofObligationBinding,
    EcologicalParticipantIdentityProofBinding,
    EcologicalProofReferenceBinding,
    EcologicalRelationProofArtifact,
    InMemoryEcologicalRelationProofArtifactStore,
    seal_ecological_relation_proof_artifact,
)
from lcse_nextgen.relation_semantics import EcologicalRelationKind



def _p_id_bindings(participants):
    return tuple(
        EcologicalParticipantIdentityProofBinding(
            participant_ref=participant,
            proof_ref="proof:p-id:" + hashlib.sha256(participant.encode()).hexdigest(),
            receipt_ref="p-id-receipt-sha256:" + hashlib.sha256(participant.encode()).hexdigest(),
            identity_contract_ref="ps-identity-contract-sha256:" + hashlib.sha256((participant + ":contract").encode()).hexdigest(),
            identity_scope_digest=hashlib.sha256((participant + ":scope").encode()).hexdigest(),
            certificate_digest=hashlib.sha256((participant + ":certificate").encode()).hexdigest(),
            checker_version="eag-ps-checker:0.2.0",
            candidate_language_digest=hashlib.sha256((participant + ":language").encode()).hexdigest(),
            candidate_language_complete="true",
        )
        for participant in sorted(participants)
    )

def _artifact():
    participants = ("structure:A", "structure:B")
    identity_bindings = _p_id_bindings(participants)
    local_proof_ref = "proof:source-core-preserved"
    proof_reference_bindings = [
        EcologicalProofReferenceBinding(
            proof_ref=local_proof_ref,
            source_kind="LOCAL_PROOF_CERTIFICATE",
            participant_ref="",
            source_scope_digest="9" * 64,
            source_certificate_digest="8" * 64,
            source_contract_ref="proof-target-contract:" + "7" * 64,
            source_receipt_ref="",
            certificate_node_ref="proof-node:source-core-ref",
            rule_ref="rule:lcse.ecological.proof_reference.local",
            rule_version="1.0.0",
            rule_digest="5" * 64,
            expected_output_digest="b" * 64,
        )
    ]
    for identity in identity_bindings:
        proof_reference_bindings.append(EcologicalProofReferenceBinding(
            proof_ref=identity.proof_ref,
            source_kind="P_ID_RECEIPT",
            participant_ref=identity.participant_ref,
            source_scope_digest=identity.identity_scope_digest,
            source_certificate_digest=identity.certificate_digest,
            source_contract_ref=identity.identity_contract_ref,
            source_receipt_ref=identity.receipt_ref,
            certificate_node_ref="proof-node:p-id:" + identity.participant_ref.rsplit(":", 1)[-1],
            rule_ref="rule:lcse.ecological.proof_reference.p_id",
            rule_version="1.0.0",
            rule_digest="6" * 64,
            expected_output_digest="c" * 64,
        ))
    proof_reference_bindings = tuple(sorted(proof_reference_bindings, key=lambda item: item.proof_ref))
    required_refs = (local_proof_ref,)
    obligation = EcologicalProofObligationBinding(
        obligation_kind="SOURCE_CORE_PRESERVED",
        certificate_node_refs=("proof-node:source-core",),
        rule_refs=("rule:lcse.ecological.environment_derivation.source_core_preserved",),
        rule_versions=("1.0.0",),
        rule_digests=("2" * 64,),
        required_proof_refs=required_refs,
        expected_effect="ECOLOGICAL_OBLIGATION:SOURCE_CORE_PRESERVED:PROVEN",
        expected_output_digests=("a" * 64,),
    )
    return EcologicalRelationProofArtifact(
        tenant_ref="tenant:ecology",
        scope_id="scope:ecology",
        relation_ref="relation:derivation:A:B",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=participants,
        relation_constraint_basis_digest="b" * 64,
        proof_target_assignment_digest="c" * 64,
        proof_obligation_kinds=("SOURCE_CORE_PRESERVED",),
        required_proof_refs=required_refs,
        scope_basis_digest="d" * 64,
        evidence_snapshot_digest="e" * 64,
        rule_snapshot_digest="f" * 64,
        certificate_digest="1" * 64,
        obligation_bindings=(obligation,),
        participant_identity_bindings=identity_bindings,
        proof_reference_bindings=proof_reference_bindings,
        scope_snapshot_digest="9" * 64,
    )


def test_ecological_relation_artifact_is_content_addressed_and_covers_obligations():
    artifact = seal_ecological_relation_proof_artifact(_artifact())
    assert artifact.validate() == ()
    assert artifact.artifact_ref == artifact.expected_artifact_ref
    assert artifact.content_digest in artifact.artifact_ref


def test_ecological_relation_artifact_rejects_missing_obligation_proof_refs():
    artifact = seal_ecological_relation_proof_artifact(_artifact())
    tampered = replace(artifact, required_proof_refs=())
    issues = tampered.validate()
    assert "ECOLOGICAL_PROOF_ARTIFACT_PROOF_REF_COVERAGE_MISMATCH" in issues
    assert "ECOLOGICAL_PROOF_ARTIFACT_CONTENT_ADDRESS_MISMATCH" in issues


def test_ecological_relation_artifact_rejects_node_reuse_between_obligations():
    artifact = _artifact()
    second = EcologicalProofObligationBinding(
        obligation_kind="TARGET_INDEPENDENT_IDENTITY",
        certificate_node_refs=("proof-node:source-core",),
        rule_refs=("rule:lcse.ecological.environment_derivation.target_independent",),
        rule_versions=("1.0.0",),
        rule_digests=("3" * 64,),
        required_proof_refs=("proof:target-independent",),
        expected_effect="ECOLOGICAL_OBLIGATION:TARGET_INDEPENDENT_IDENTITY:PROVEN",
        expected_output_digests=("2" * 64,),
    )
    malformed = replace(
        artifact,
        proof_obligation_kinds=(
            "SOURCE_CORE_PRESERVED", "TARGET_INDEPENDENT_IDENTITY",
        ),
        required_proof_refs=(
            "proof:source-core-preserved", "proof:target-independent",
        ),
        obligation_bindings=(artifact.obligation_bindings[0], second),
    )
    try:
        seal_ecological_relation_proof_artifact(replace(malformed, artifact_ref=""))
    except ValueError as exc:
        assert "ECOLOGICAL_PROOF_ARTIFACT_NODE_REUSE_FORBIDDEN" in str(exc)
    else:
        raise AssertionError("reused proof node was accepted")


def test_ecological_relation_artifact_rejects_wrong_obligation_effect():
    binding = replace(
        _artifact().obligation_bindings[0],
        expected_effect="ALLOW",
    )
    malformed = replace(_artifact(), obligation_bindings=(binding,))
    try:
        seal_ecological_relation_proof_artifact(malformed)
    except ValueError as exc:
        assert "ECOLOGICAL_PROOF_BINDING_EFFECT_INVALID" in str(exc)
    else:
        raise AssertionError("invalid ecological proof effect was sealed")



def test_ecological_relation_artifact_binds_typed_proof_reference_nodes_and_all_snapshots():
    from types import SimpleNamespace
    from lcse_nextgen.eag_ps import digest
    from lcse_nextgen.proof_certificate_v2 import (
        ProofCertificateNodeV2, ProofCertificateV2, rule_protocol_digest_v2,
    )
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationConstraint, EcologicalRelationConstraintElementProofInput,
        ecological_relation_assignment_digest,
    )

    kind = EcologicalRelationKind.ENVIRONMENT_DERIVATION
    participants = ("structure:A", "structure:B")
    identity_bindings = _p_id_bindings(participants)
    local_proof_ref = "proof:source-core-preserved"
    basis = "b" * 64
    assignment_digest = ecological_relation_assignment_digest(
        kind, basis, ("SOURCE_CORE_PRESERVED",),
        (local_proof_ref,),
    )
    scope_basis = "d" * 64
    evidence_digest = "e" * 64
    rule_snapshot_digest = "f" * 64
    participant_identity_bindings_digest = digest([item.body() for item in identity_bindings])
    relation_ref = "relation:derivation:A:B"
    proof_reference_sources = [
        {
            "proof_ref": local_proof_ref,
            "source_kind": "LOCAL_PROOF_CERTIFICATE",
            "participant_ref": "",
            "source_scope_digest": "9" * 64,
            "source_certificate_digest": "8" * 64,
            "source_contract_ref": "proof-target-contract:" + "7" * 64,
            "source_receipt_ref": "",
            "rule_ref": "rule:lcse.ecological.proof_reference.local",
            "rule_version": "1.0.0",
            "rule_digest": "5" * 64,
        }
    ]
    for identity in identity_bindings:
        proof_reference_sources.append({
            "proof_ref": identity.proof_ref,
            "source_kind": "P_ID_RECEIPT",
            "participant_ref": identity.participant_ref,
            "source_scope_digest": identity.identity_scope_digest,
            "source_certificate_digest": identity.certificate_digest,
            "source_contract_ref": identity.identity_contract_ref,
            "source_receipt_ref": identity.receipt_ref,
            "rule_ref": "rule:lcse.ecological.proof_reference.p_id",
            "rule_version": "1.0.0",
            "rule_digest": "6" * 64,
        })
    proof_reference_sources = sorted(proof_reference_sources, key=lambda item: item["proof_ref"])
    proof_reference_nodes = []
    proof_reference_bindings = []
    for index, source in enumerate(proof_reference_sources):
        node_ref = "proof-node:proof-reference:" + str(index)
        output = {
            "structure_ref": source["participant_ref"] or "structure:A",
            "assignment": {
                "proof_ref": source["proof_ref"],
                "source_kind": source["source_kind"],
                "participant_ref": source["participant_ref"],
                "source_scope_digest": source["source_scope_digest"],
                "source_certificate_digest": source["source_certificate_digest"],
                "source_contract_ref": source["source_contract_ref"],
                "source_receipt_ref": source["source_receipt_ref"],
                "relation_scope_basis_digest": scope_basis,
                "relation_scope_snapshot_digest": "a" * 64,
                "relation_evidence_snapshot_digest": evidence_digest,
                "relation_rule_snapshot_digest": rule_snapshot_digest,
            },
            "effect": "ECOLOGICAL_PROOF_REFERENCE:" + source["proof_ref"] + ":PROVEN",
        }
        node = ProofCertificateNodeV2(
            node_ref=node_ref,
            rule_ref=source["rule_ref"],
            rule_version=source["rule_version"],
            rule_digest=source["rule_digest"],
            input_node_refs=(),
            input_slot_refs=(),
            claim_ref="claim:root",
            evidence_refs=(),
            assumption_refs=(),
            output_structure=output,
            output_digest=digest(output),
        )
        proof_reference_nodes.append(node)
        proof_reference_bindings.append(EcologicalProofReferenceBinding(
            proof_ref=source["proof_ref"],
            source_kind=source["source_kind"],
            participant_ref=source["participant_ref"],
            source_scope_digest=source["source_scope_digest"],
            source_certificate_digest=source["source_certificate_digest"],
            source_contract_ref=source["source_contract_ref"],
            source_receipt_ref=source["source_receipt_ref"],
            certificate_node_ref=node_ref,
            rule_ref=source["rule_ref"],
            rule_version=source["rule_version"],
            rule_digest=source["rule_digest"],
            expected_output_digest=node.output_digest,
        ))
    proof_reference_bindings = tuple(proof_reference_bindings)
    required_refs = (local_proof_ref,)
    proof_node_refs = tuple(item.certificate_node_ref for item in proof_reference_bindings)

    obligation_rule_ref = "rule:lcse.ecological.environment_derivation.source_core_preserved"
    obligation_output = {
        "structure_ref": "structure:A",
        "assignment": {
            "relation_ref": relation_ref,
            "relation_constraint_basis_digest": basis,
            "proof_target_assignment_digest": assignment_digest,
            "scope_basis_digest": scope_basis,
            "scope_snapshot_digest": "a" * 64,
            "evidence_snapshot_digest": evidence_digest,
            "rule_snapshot_digest": rule_snapshot_digest,
            "participant_refs_digest": digest(list(participants)),
            "participant_identity_bindings_digest": participant_identity_bindings_digest,
            "source_core_preserved": True,
        },
        "effect": "ECOLOGICAL_OBLIGATION:SOURCE_CORE_PRESERVED:PROVEN",
    }
    obligation_node = ProofCertificateNodeV2(
        node_ref="proof-node:source-core-obligation",
        rule_ref=obligation_rule_ref,
        rule_version="1.0.0",
        rule_digest="2" * 64,
        input_node_refs=proof_node_refs,
        input_slot_refs=tuple("slot:proof-reference:" + str(index) for index in range(len(proof_node_refs))),
        claim_ref="claim:root",
        evidence_refs=(),
        assumption_refs=(),
        output_structure=obligation_output,
        output_digest=digest(obligation_output),
    )
    root_output = {
        "structure_ref": "structure:A",
        "assignment": {
            "relation_ref": relation_ref,
            "relation_constraint_basis_digest": basis,
            "proof_target_assignment_digest": assignment_digest,
            "scope_basis_digest": scope_basis,
            "scope_snapshot_digest": "a" * 64,
            "evidence_snapshot_digest": evidence_digest,
            "rule_snapshot_digest": rule_snapshot_digest,
            "participant_refs_digest": digest(list(participants)),
            "participant_identity_bindings_digest": participant_identity_bindings_digest,
            "obligation_node_digest": obligation_node.output_digest,
        },
        "effect": "ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN",
    }
    root = ProofCertificateNodeV2(
        node_ref="proof-node:relation-conclusion",
        rule_ref="rule:lcse.ecological.environment_derivation.relation_conclusion",
        rule_version="1.0.0",
        rule_digest="4" * 64,
        input_node_refs=(obligation_node.node_ref,),
        input_slot_refs=("slot:source-core-obligation",),
        claim_ref="claim:root",
        evidence_refs=(),
        assumption_refs=(),
        output_structure=root_output,
        output_digest=digest(root_output),
    )
    nodes = (*proof_reference_nodes, obligation_node, root)
    certificate = ProofCertificateV2(
        proof_ref="proof:ecological",
        scope_digest="9" * 64,
        root_node_ref=root.node_ref,
        nodes=nodes,
        evidence_refs=(),
        assumption_refs=(),
        created_at="2026-12-22T00:00:00+00:00",
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )
    assert certificate.validate() == ()
    obligation_binding = EcologicalProofObligationBinding(
        obligation_kind="SOURCE_CORE_PRESERVED",
        certificate_node_refs=(obligation_node.node_ref,),
        rule_refs=(obligation_rule_ref,),
        rule_versions=("1.0.0",),
        rule_digests=("2" * 64,),
        required_proof_refs=required_refs,
        expected_effect=obligation_output["effect"],
        expected_output_digests=(obligation_node.output_digest,),
    )
    artifact = seal_ecological_relation_proof_artifact(
        EcologicalRelationProofArtifact(
            tenant_ref="tenant:ecology",
            scope_id="scope:ecology",
            relation_ref=relation_ref,
            relation_kind=kind,
            participant_refs=participants,
            relation_constraint_basis_digest=basis,
            proof_target_assignment_digest=assignment_digest,
            proof_obligation_kinds=("SOURCE_CORE_PRESERVED",),
            required_proof_refs=required_refs,
            scope_basis_digest=scope_basis,
            evidence_snapshot_digest=evidence_digest,
            rule_snapshot_digest=rule_snapshot_digest,
            certificate_digest=certificate.certificate_digest,
            obligation_bindings=(obligation_binding,),
            participant_identity_bindings=identity_bindings,
            proof_reference_bindings=proof_reference_bindings,
            scope_snapshot_digest="a" * 64,
        )
    )
    constraint = EcologicalRelationConstraint(
        constraint_ref="constraint:ecological:derivation",
        relation_ref=relation_ref,
        relation_kind=kind,
        participant_refs=participants,
        relation_constraint_basis_digest=basis,
        proof_target_assignment_digest=assignment_digest,
        proof_target_contract_ref="proof-target-contract:ecological",
        proof_obligation_kinds=("SOURCE_CORE_PRESERVED",),
        required_proof_refs=required_refs,
    )
    target = SimpleNamespace(
        ecological_relation_artifact_digest=artifact.content_digest,
        relation_constraint_assignment_digest=assignment_digest,
        expected_effect="ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN",
        required_proof_refs=required_refs,
        required_assumption_refs=(),
    )
    snapshots = {
        "scope_snapshot": SimpleNamespace(
            tenant_ref="tenant:ecology", scope_id="scope:ecology",
            relation_basis_digest=scope_basis, scope_digest="a" * 64,
        ),
        "evidence_snapshot": SimpleNamespace(
            tenant_ref="tenant:ecology", snapshot_digest=evidence_digest,
        ),
        "rule_snapshot": SimpleNamespace(
            tenant_ref="tenant:ecology", snapshot_digest=rule_snapshot_digest,
        ),
    }
    assert artifact.validate_against(
        constraint=constraint, certificate=certificate,
        target_contract=target, **snapshots,
    ) == ()

    element_binding = EcologicalRelationConstraintElementProofInput(
        "constraint-element:1", "proof:constraint-element:1",
        "proof:minimality:1", "proof:non-substitution:1",
    )
    expanded_obligations = (
        "SOURCE_CORE_PRESERVED",
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
    )
    expanded_refs = tuple(sorted((
        *required_refs, "proof:constraint-element:1",
        "proof:minimality:1", "proof:non-substitution:1",
    )))
    expanded_assignment = ecological_relation_assignment_digest(
        kind, basis, expanded_obligations, expanded_refs, (element_binding,),
    )
    expanded_constraint = replace(
        constraint,
        proof_target_assignment_digest=expanded_assignment,
        proof_obligation_kinds=expanded_obligations,
        required_proof_refs=expanded_refs,
        relation_constraint_element_bindings=(element_binding,),
    )
    expanded_target = SimpleNamespace(
        ecological_relation_artifact_digest=artifact.content_digest,
        relation_constraint_assignment_digest=expanded_assignment,
        expected_effect="ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN",
        required_proof_refs=expanded_refs,
        required_assumption_refs=(),
    )
    expanded_issues = artifact.validate_against(
        constraint=expanded_constraint, certificate=certificate,
        target_contract=expanded_target, **snapshots,
    )
    assert "ECOLOGICAL_PROOF_ARTIFACT_CONSTRAINT_ELEMENT_OBLIGATION_BINDING_MISMATCH" in expanded_issues

    tampered = replace(proof_reference_nodes[0], rule_digest="3" * 64)
    tampered_nodes = (tampered, *proof_reference_nodes[1:], obligation_node, root)
    tampered_certificate = replace(
        certificate, nodes=tampered_nodes,
        rule_protocol_digest=rule_protocol_digest_v2(tampered_nodes),
    )
    assert "ECOLOGICAL_PROOF_ARTIFACT_PROOF_REFERENCE_NODE_BINDING_MISMATCH" in (
        artifact.validate_against(
            constraint=constraint, certificate=tampered_certificate,
            target_contract=target, **snapshots,
        )
    )

    # V4 removes the full-scope snapshot digest from the content-addressed
    # artifact, breaking the artifact -> target contract -> scope snapshot
    # -> artifact digest cycle without weakening the scope-basis binding.
    v4_nodes = []
    v4_node_by_ref = {}
    for node in nodes:
        output = dict(node.output_structure)
        assignment = dict(output["assignment"])
        assignment.pop("scope_snapshot_digest", None)
        assignment.pop("relation_scope_snapshot_digest", None)
        output["assignment"] = assignment
        updated = replace(node, output_structure=output, output_digest=digest(output))
        v4_nodes.append(updated)
        v4_node_by_ref[updated.node_ref] = updated
    v4_nodes = tuple(v4_nodes)
    v4_certificate = replace(
        certificate, nodes=v4_nodes,
        rule_protocol_digest=rule_protocol_digest_v2(v4_nodes),
    )
    v4_proof_reference_bindings = tuple(
        replace(
            item,
            expected_output_digest=v4_node_by_ref[item.certificate_node_ref].output_digest,
        )
        for item in artifact.proof_reference_bindings
    )
    v4_obligation_bindings = tuple(
        replace(
            item,
            expected_output_digests=tuple(
                v4_node_by_ref[ref].output_digest for ref in item.certificate_node_refs
            ),
        )
        for item in artifact.obligation_bindings
    )
    v4_artifact = seal_ecological_relation_proof_artifact(replace(
        artifact,
        schema_version="lcse-ecological-relation-proof/4",
        scope_snapshot_digest="",
        certificate_digest=v4_certificate.certificate_digest,
        proof_reference_bindings=v4_proof_reference_bindings,
        obligation_bindings=v4_obligation_bindings,
        artifact_ref="",
    ))
    v4_target = SimpleNamespace(
        **{
            **vars(target),
            "ecological_relation_artifact_digest": v4_artifact.content_digest,
        }
    )
    assert "scope_snapshot_digest" not in v4_artifact.body()
    assert v4_artifact.validate() == ()
    assert v4_certificate.validate() == ()
    from lcse_nextgen.proof_replay_bundle import _hydrate, _jsonable
    hydrated_v4_artifact = _hydrate(EcologicalRelationProofArtifact, _jsonable(v4_artifact))
    assert hydrated_v4_artifact == v4_artifact
    assert hydrated_v4_artifact.validate() == ()

    reused_reference = replace(
        v4_artifact.proof_reference_bindings[0],
        certificate_node_ref=v4_artifact.obligation_bindings[0].certificate_node_refs[0],
    )
    reused_node_artifact = replace(
        v4_artifact,
        proof_reference_bindings=(reused_reference, *v4_artifact.proof_reference_bindings[1:]),
        artifact_ref="",
    )
    reused_node_artifact = replace(
        reused_node_artifact, artifact_ref=reused_node_artifact.expected_artifact_ref,
    )
    assert "ECOLOGICAL_PROOF_ARTIFACT_NODE_REUSE_FORBIDDEN" in reused_node_artifact.validate()

    root_reuse_reference = replace(
        v4_artifact.proof_reference_bindings[0],
        certificate_node_ref=v4_certificate.root_node_ref,
    )
    root_reuse_artifact = replace(
        v4_artifact,
        proof_reference_bindings=(root_reuse_reference, *v4_artifact.proof_reference_bindings[1:]),
        artifact_ref="",
    )
    root_reuse_artifact = replace(
        root_reuse_artifact, artifact_ref=root_reuse_artifact.expected_artifact_ref,
    )
    root_reuse_issues = root_reuse_artifact.validate_against(
        constraint=constraint, certificate=v4_certificate,
        target_contract=v4_target, **snapshots,
    )
    assert "ECOLOGICAL_PROOF_ARTIFACT_ROOT_NODE_REUSE_FORBIDDEN" in root_reuse_issues

    assert v4_artifact.validate_against(
        constraint=constraint, certificate=v4_certificate,
        target_contract=v4_target, **snapshots,
    ) == ()

    for node_index, forbidden_field in (
        (0, "relation_scope_snapshot_digest"),
        (-2, "scope_snapshot_digest"),
        (-1, "scope_snapshot_digest"),
    ):
        cyclic_output = dict(v4_nodes[node_index].output_structure)
        cyclic_assignment = dict(cyclic_output["assignment"])
        cyclic_assignment[forbidden_field] = "a" * 64
        cyclic_output["assignment"] = cyclic_assignment
        cyclic_node = replace(
            v4_nodes[node_index], output_structure=cyclic_output,
            output_digest=digest(cyclic_output),
        )
        cyclic_nodes_list = list(v4_nodes)
        cyclic_nodes_list[node_index] = cyclic_node
        cyclic_nodes = tuple(cyclic_nodes_list)
        cyclic_certificate = replace(
            v4_certificate, nodes=cyclic_nodes,
            rule_protocol_digest=rule_protocol_digest_v2(cyclic_nodes),
        )
        cyclic_issues = v4_artifact.validate_against(
            constraint=constraint, certificate=cyclic_certificate,
            target_contract=v4_target, **snapshots,
        )
        assert "ECOLOGICAL_PROOF_ARTIFACT_V4_CIRCULAR_SCOPE_DIGEST_FORBIDDEN" in cyclic_issues


def test_ecological_relation_artifact_store_is_tenant_scoped_immutable_and_content_addressed():
    artifact = seal_ecological_relation_proof_artifact(_artifact())
    store = InMemoryEcologicalRelationProofArtifactStore("tenant:ecology")
    assert store.put(artifact) is True
    assert store.put(artifact) is False
    assert store.get_by_digest(artifact.content_digest) == artifact
    assert store.verify_integrity() is True

    other_tenant = InMemoryEcologicalRelationProofArtifactStore("tenant:other")
    try:
        other_tenant.put(artifact)
    except ValueError as exc:
        assert "ECOLOGICAL_PROOF_ARTIFACT_STORE_TENANT_MISMATCH" in str(exc)
    else:
        raise AssertionError("cross-tenant artifact write was accepted")



def test_ecological_relation_artifact_rejects_p_id_source_substitution():
    artifact = _artifact()
    index = next(
        i for i, binding in enumerate(artifact.proof_reference_bindings)
        if binding.source_kind == "P_ID_RECEIPT"
    )
    bindings = list(artifact.proof_reference_bindings)
    bindings[index] = replace(bindings[index], source_certificate_digest="d" * 64)
    malformed = replace(artifact, proof_reference_bindings=tuple(bindings), artifact_ref="")
    try:
        seal_ecological_relation_proof_artifact(malformed)
    except ValueError as exc:
        assert "ECOLOGICAL_PROOF_ARTIFACT_P_ID_SOURCE_BINDING_MISMATCH" in str(exc)
    else:
        raise AssertionError("P_id source substitution was accepted")



def _nested_source_binding():
    return EcologicalProofReferenceBinding(
        proof_ref="proof:child-source",
        source_kind="LOCAL_PROOF_CERTIFICATE",
        participant_ref="",
        source_scope_digest="a" * 64,
        source_certificate_digest="b" * 64,
        source_contract_ref="proof-target-contract:" + "c" * 64,
        source_receipt_ref="",
        certificate_node_ref="proof-node:child-source",
        rule_ref="rule:source:proof-reference",
        rule_version="1.0.0",
        rule_digest="d" * 64,
        expected_output_digest="",
    )


def _parent_certificate_for_nested_binding(binding):
    child_output = {
        "structure_ref": "structure:proof-reference",
        "assignment": {
            "proof_ref": binding.proof_ref,
            "source_kind": binding.source_kind,
            "participant_ref": binding.participant_ref,
            "source_scope_digest": binding.source_scope_digest,
            "source_certificate_digest": binding.source_certificate_digest,
            "source_contract_ref": binding.source_contract_ref,
            "source_receipt_ref": binding.source_receipt_ref,
            "member_proof_refs": [binding.proof_ref],
        },
        "effect": binding.expected_effect,
    }
    child = ProofCertificateNodeV2(
        node_ref=binding.certificate_node_ref,
        rule_ref=binding.rule_ref,
        rule_version=binding.rule_version,
        rule_digest=binding.rule_digest,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref="claim:child-source",
        evidence_refs=(),
        assumption_refs=(),
        output_structure=child_output,
        output_digest=digest(child_output),
    )
    root_output = {
        "structure_ref": "structure:parent-proof",
        "assignment": {"closed": True},
        "effect": "LOCAL_PROOF:PROVEN",
    }
    root = ProofCertificateNodeV2(
        node_ref="proof-node:parent-root",
        rule_ref="rule:source:parent-root",
        rule_version="1.0.0",
        rule_digest="e" * 64,
        input_node_refs=(child.node_ref,),
        input_slot_refs=("slot:child-proof",),
        claim_ref="claim:parent-source",
        evidence_refs=(),
        assumption_refs=(),
        output_structure=root_output,
        output_digest=digest(root_output),
    )
    nodes = (child, root)
    return ProofCertificateV2(
        proof_ref="proof:parent-source",
        scope_digest="f" * 64,
        root_node_ref=root.node_ref,
        nodes=nodes,
        evidence_refs=(),
        assumption_refs=(),
        created_at="2026-12-23T00:00:00+00:00",
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )


def test_nested_source_edge_requires_typed_node_consumed_by_parent_certificate():
    binding = _nested_source_binding()
    child_output_digest = None
    # Rebuild the node with the digest of the exact typed output assignment.
    provisional = _parent_certificate_for_nested_binding(binding)
    child_node = provisional.nodes[0]
    binding = replace(binding, expected_output_digest=child_node.output_digest)
    certificate = _parent_certificate_for_nested_binding(binding)
    assert certificate.validate() == ()
    assert validate_nested_proof_source_edge(certificate, binding) == ()


def test_nested_source_edge_rejects_output_substitution_and_unconsumed_nodes():
    binding = _nested_source_binding()
    provisional = _parent_certificate_for_nested_binding(binding)
    binding = replace(binding, expected_output_digest=provisional.nodes[0].output_digest)
    certificate = _parent_certificate_for_nested_binding(binding)

    substituted = replace(binding, source_certificate_digest="9" * 64)
    assert "PROOF_SOURCE_CHILD_NODE_BINDING_MISMATCH" in validate_nested_proof_source_edge(
        certificate, substituted,
    )

    disconnected_root = replace(certificate.nodes[-1], input_node_refs=(), input_slot_refs=())
    disconnected_nodes = (certificate.nodes[0], disconnected_root)
    disconnected = replace(
        certificate,
        nodes=disconnected_nodes,
        rule_protocol_digest=rule_protocol_digest_v2(disconnected_nodes),
    )
    assert "PROOF_SOURCE_PARENT_CERTIFICATE_INVALID" in validate_nested_proof_source_edge(
        disconnected, binding,
    )


def test_nested_source_attestation_rejects_self_parent_reference():
    binding = _nested_source_binding()
    attestation = EcologicalProofReferenceAttestation(
        relation_ref="relation:test:source-closure",
        binding=binding,
        parent_proof_ref=binding.proof_ref,
    )
    assert "ECOLOGICAL_PROOF_REFERENCE_PARENT_PROOF_REF_INVALID" in attestation.validate()



@dataclass(frozen=True)
class _ProofSourceFixture:
    proof_ref: str
    dependency_refs: tuple[str, ...]


@dataclass(frozen=True)
class _ProofSourceContractFixture:
    required_proof_refs: tuple[str, ...]


def _closure_binding(proof_ref, *, source_kind="LOCAL_PROOF_CERTIFICATE", marker="1"):
    if source_kind == "P_ID_RECEIPT":
        receipt_ref = "p-id-receipt-sha256:" + marker * 64
        return EcologicalProofReferenceBinding(
            proof_ref="proof:p-id:" + marker * 64,
            source_kind=source_kind,
            participant_ref="structure:participant:" + marker,
            source_scope_digest="a" * 64,
            source_certificate_digest="b" * 64,
            source_contract_ref="ps-identity-contract-sha256:" + "c" * 64,
            source_receipt_ref=receipt_ref,
            certificate_node_ref="proof-node:" + marker + ":child",
            rule_ref="rule:source:proof-reference",
            rule_version="1.0.0",
            rule_digest="d" * 64,
            expected_output_digest="e" * 64,
        )
    return EcologicalProofReferenceBinding(
        proof_ref=proof_ref,
        source_kind=source_kind,
        participant_ref="",
        source_scope_digest="a" * 64,
        source_certificate_digest="b" * 64,
        source_contract_ref="proof-target-contract:" + "c" * 64,
        source_receipt_ref="",
        certificate_node_ref="proof-node:" + marker + ":child",
        rule_ref="rule:source:proof-reference",
        rule_version="1.0.0",
        rule_digest="d" * 64,
        expected_output_digest="e" * 64,
    )


def _attestation_for_source(
    relation_ref, binding, *, parent_ref="", dependencies=(),
    certificate=None, marker="1",
):
    return EcologicalProofReferenceAttestation(
        relation_ref=relation_ref,
        binding=binding,
        parent_proof_ref=parent_ref,
        source_proof=(
            _ProofSourceFixture(binding.proof_ref, tuple(dependencies))
            if binding.source_kind == "LOCAL_PROOF_CERTIFICATE" else None
        ),
        source_certificate=certificate,
        source_target_contract=(
            _ProofSourceContractFixture(tuple(dependencies))
            if binding.source_kind == "LOCAL_PROOF_CERTIFICATE" else None
        ),
    )


def _bind_expected_output(binding):
    provisional = _parent_certificate_for_nested_binding(binding)
    binding = replace(binding, expected_output_digest=provisional.nodes[0].output_digest)
    return binding, _parent_certificate_for_nested_binding(binding)


def test_proof_source_closure_graph_accepts_exact_nested_leaf_coverage():
    relation_ref = "relation:test:closure"
    child_binding, parent_certificate = _bind_expected_output(
        _closure_binding("proof:p-id:" + "1" * 64, source_kind="P_ID_RECEIPT"),
    )
    parent_proof_ref = "proof:parent-source"
    parent_binding = _closure_binding(parent_proof_ref, marker="2")
    direct = _attestation_for_source(
        relation_ref, parent_binding,
        dependencies=(), certificate=parent_certificate,
    )
    child = _attestation_for_source(
        relation_ref, child_binding, parent_ref=parent_proof_ref,
    )
    attestations = tuple(sorted(
        (direct, child),
        key=lambda item: (item.relation_ref, item.parent_proof_ref, item.binding.proof_ref),
    ))
    assert validate_proof_source_closure_graph(
        attestations, {parent_proof_ref: parent_binding}, relation_ref,
    ) == ()


def test_proof_source_closure_graph_rejects_missing_and_orphan_sources():
    relation_ref = "relation:test:closure"
    child_binding, parent_certificate = _bind_expected_output(
        _closure_binding("proof:p-id:" + "1" * 64, source_kind="P_ID_RECEIPT"),
    )
    parent_ref = "proof:parent-source"
    parent_binding = _closure_binding(parent_ref, marker="2")
    direct = _attestation_for_source(
        relation_ref, parent_binding,
        dependencies=(child_binding.proof_ref,), certificate=parent_certificate,
    )
    missing = validate_proof_source_closure_graph(
        (direct,), {parent_ref: parent_binding}, relation_ref,
    )
    assert "PROOF_SOURCE_CLOSURE_LOCAL_DEPENDENCY_SET_MISMATCH" in missing

    orphan = _attestation_for_source(
        relation_ref, child_binding, parent_ref="proof:unknown-parent",
    )
    result = validate_proof_source_closure_graph(
        tuple(sorted(
            (direct, orphan),
            key=lambda item: (item.relation_ref, item.parent_proof_ref, item.binding.proof_ref),
        )),
        {parent_ref: parent_binding}, relation_ref,
    )
    assert "PROOF_SOURCE_CLOSURE_PARENT_NOT_FOUND" in result
    assert "PROOF_SOURCE_CLOSURE_ORPHAN_ATTESTATIONS" in result


def test_proof_source_closure_graph_detects_transitive_dependency_cycle():
    relation_ref = "relation:test:closure"
    proof_a = "proof:source:a"
    proof_b = "proof:source:b"
    binding_b, cert_a = _bind_expected_output(_closure_binding(proof_b, marker="3"))
    binding_a, cert_b = _bind_expected_output(_closure_binding(proof_a, marker="4"))
    direct_binding = _closure_binding(proof_a, marker="5")
    direct_a = _attestation_for_source(
        relation_ref, direct_binding,
        dependencies=(proof_b,), certificate=cert_a,
    )
    nested_b = _attestation_for_source(
        relation_ref, binding_b, parent_ref=proof_a,
        dependencies=(proof_a,), certificate=cert_b,
    )
    nested_a = _attestation_for_source(
        relation_ref, binding_a, parent_ref=proof_b,
        dependencies=(proof_b,), certificate=cert_a,
    )
    attestations = tuple(sorted(
        (direct_a, nested_b, nested_a),
        key=lambda item: (item.relation_ref, item.parent_proof_ref, item.binding.proof_ref),
    ))
    result = validate_proof_source_closure_graph(
        attestations, {proof_a: direct_binding}, relation_ref,
    )
    assert "PROOF_SOURCE_CLOSURE_CYCLE" in result



from lcse_nextgen.ecological_proof_reference_attestations import (
    EcologicalProofReferenceAttestation,
)


@dataclass(frozen=True)
class _WorkerAttestationFixture(EcologicalProofReferenceAttestation):
    # Keep this small recursive-closure fixture typed as the production
    # attestation record. Only its cryptographic payload is stubbed; the shared
    # closure validator still exercises the same field/body contract.
    def validate(self):
        return ()


def test_independent_worker_recursively_verifies_nested_proof_source_attestations():
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile

    relation_ref = "relation:test:worker-closure"
    child_binding, parent_certificate = _bind_expected_output(
        _closure_binding("proof:p-id:" + "1" * 64, source_kind="P_ID_RECEIPT"),
    )
    parent_ref = "proof:parent-worker"
    parent_binding = _closure_binding(parent_ref, marker="2")
    parent_source = _attestation_for_source(
        relation_ref, parent_binding,
        dependencies=(), certificate=parent_certificate,
    )
    child_source = _attestation_for_source(
        relation_ref, child_binding, parent_ref=parent_ref,
    )
    parent_attestation = _WorkerAttestationFixture(
        relation_ref=parent_source.relation_ref,
        binding=parent_source.binding,
        parent_proof_ref=parent_source.parent_proof_ref,
        source_proof=parent_source.source_proof,
        source_certificate=parent_source.source_certificate,
        source_target_contract=parent_source.source_target_contract,
    )
    child_attestation = _WorkerAttestationFixture(
        relation_ref=child_source.relation_ref,
        binding=child_source.binding,
        parent_proof_ref=child_source.parent_proof_ref,
    )
    artifact = SimpleNamespace(
        schema_version="lcse-ecological-relation-proof/3",
        relation_ref=relation_ref,
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        proof_obligation_kinds=(),
        obligation_bindings=(),
        proof_reference_bindings=(parent_binding,),
    )
    bundle = SimpleNamespace(
        ecological_relation_artifacts=(artifact,),
        ecological_proof_reference_attestations=tuple(sorted(
            (parent_attestation, child_attestation),
            key=lambda item: (item.relation_ref, item.parent_proof_ref, item.binding.proof_ref),
        )),
    )
    profile = object.__new__(HMACReferenceTrustProfile)
    profile.ecological_rule_profiles = {"ENVIRONMENT_DERIVATION": {}}
    profile.ecological_proof_reference_rules = {"ENVIRONMENT_DERIVATION": {
        "LOCAL_PROOF_CERTIFICATE": {
            (parent_binding.rule_ref, parent_binding.rule_version, parent_binding.rule_digest),
        },
        "P_ID_RECEIPT": {
            (child_binding.rule_ref, child_binding.rule_version, child_binding.rule_digest),
        },
    }}
    profile.now = lambda: datetime(2026, 12, 23, tzinfo=timezone.utc)
    profile._verify_local_proof_attestation = lambda *_args: True
    profile._verify_p_id_attestation = lambda *_args: True

    assert profile.verify_ecological_artifacts(bundle) is True
    incomplete = SimpleNamespace(
        ecological_relation_artifacts=(artifact,),
        ecological_proof_reference_attestations=(parent_attestation,),
    )
    assert profile.verify_ecological_artifacts(incomplete) is False
    # A typed legacy artifact that exposes validation must still have it
    # enforced. Schema/5 makes the validator mandatory; earlier typed schemas
    # must not silently bypass it merely for compatibility with old fixtures.
    rejected_legacy = SimpleNamespace(
        **{key: value for key, value in artifact.__dict__.items()},
        validate=lambda: ("LEGACY_ARTIFACT_TAMPERED",),
    )
    rejected_bundle = SimpleNamespace(
        ecological_relation_artifacts=(rejected_legacy,),
        ecological_proof_reference_attestations=(),
    )
    assert profile.verify_ecological_artifacts(rejected_bundle) is False



def test_schema9_generic_witness_manifest_v2_binds_frame_and_exact_relation_coverage():
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalRelationObligationWitnessEntryV1,
        EcologicalRelationObligationWitnessManifestV2,
    )

    entries = tuple(sorted((
        EcologicalRelationObligationWitnessEntryV1(
            obligation_kind="R02_SOURCE_CORE_BREAKAGE",
            subject_ref="structure:A",
            facts=(("transition_digest", "a" * 64),),
        ),
        EcologicalRelationObligationWitnessEntryV1(
            obligation_kind="R02_SUCCESSOR_NON_INHERITANCE",
            subject_ref="structure:B",
            facts=(("identity_projection_digest", "b" * 64),),
        ),
    ), key=lambda item: (item.obligation_kind, item.subject_ref)))
    manifest = EcologicalRelationObligationWitnessManifestV2(
        relation_ref="relation:evolution:A:B",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        scope_basis_digest="1" * 64,
        evidence_snapshot_digest="2" * 64,
        rule_snapshot_digest="3" * 64,
        relation_constraint_basis_digest="4" * 64,
        parameter_boundary_digest="5" * 64,
        proof_target_assignment_digest="6" * 64,
        semantic_binding_digest="7" * 64,
        participant_refs=("structure:A", "structure:B"),
        element_refs=("rsn:environment-transition",),
        entries=entries,
    )
    assert manifest.validate() == ()
    expected = (
        ("R02_SOURCE_CORE_BREAKAGE", "structure:A"),
        ("R02_SUCCESSOR_NON_INHERITANCE", "structure:B"),
    )
    assert manifest.validate_coverage(expected) == ()
    assert manifest.validate_coverage(expected[:-1]) == (
        "ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_COVERAGE_MISMATCH",
    )
    restored = EcologicalRelationObligationWitnessManifestV2.from_body(manifest.body())
    assert restored.body() == manifest.body()
    assert restored.content_digest == manifest.content_digest


def test_schema9_generic_witness_manifest_v2_rejects_duplicate_or_unsorted_coverage():
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalRelationObligationWitnessEntryV1,
        EcologicalRelationObligationWitnessManifestV2,
    )

    entry = EcologicalRelationObligationWitnessEntryV1(
        obligation_kind="R02_SOURCE_CORE_BREAKAGE",
        subject_ref="structure:A",
        facts=(("transition_digest", "a" * 64),),
    )
    manifest = EcologicalRelationObligationWitnessManifestV2(
        relation_ref="relation:evolution:A:B",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        scope_basis_digest="1" * 64,
        evidence_snapshot_digest="2" * 64,
        rule_snapshot_digest="3" * 64,
        relation_constraint_basis_digest="4" * 64,
        parameter_boundary_digest="5" * 64,
        proof_target_assignment_digest="6" * 64,
        semantic_binding_digest="7" * 64,
        participant_refs=("structure:A", "structure:B"),
        element_refs=("rsn:environment-transition",),
        entries=(entry, entry),
    )
    assert "ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_ENTRIES_INVALID" in manifest.validate()


def test_schema9_generic_witness_manifest_v2_rejects_noncanonical_entry_order_on_hydration():
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalRelationObligationWitnessEntryV1,
        EcologicalRelationObligationWitnessManifestV2,
    )

    first = EcologicalRelationObligationWitnessEntryV1(
        obligation_kind="R02_A_SOURCE",
        subject_ref="structure:A",
        facts=(("proof_digest", "a" * 64),),
    )
    second = EcologicalRelationObligationWitnessEntryV1(
        obligation_kind="R02_B_SUCCESSOR",
        subject_ref="structure:B",
        facts=(("proof_digest", "b" * 64),),
    )
    manifest = EcologicalRelationObligationWitnessManifestV2(
        relation_ref="relation:evolution:A:B",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        scope_basis_digest="1" * 64,
        evidence_snapshot_digest="2" * 64,
        rule_snapshot_digest="3" * 64,
        relation_constraint_basis_digest="4" * 64,
        parameter_boundary_digest="5" * 64,
        proof_target_assignment_digest="6" * 64,
        semantic_binding_digest="7" * 64,
        participant_refs=("structure:A", "structure:B"),
        element_refs=(),
        entries=(first, second),
    )
    payload = manifest.body()
    payload["entries"] = list(reversed(payload["entries"]))
    try:
        EcologicalRelationObligationWitnessManifestV2.from_body(payload)
    except ValueError as exc:
        assert "ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_INVALID" in str(exc)
    else:
        raise AssertionError("noncanonical witness order was normalized and accepted")




def test_r02_source_proof_binding_accepts_schema9_frame_and_requires_semantic_fact():
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalProofReferenceBinding, ecological_proof_reference_output_v2,
    )

    values = dict(
        proof_ref="proof:r02:source-core-breakage",
        source_kind="LOCAL_PROOF_CERTIFICATE",
        participant_ref="",
        source_scope_digest="1" * 64,
        source_certificate_digest="2" * 64,
        source_contract_ref="proof-target-contract:" + "3" * 64,
        source_receipt_ref="",
        certificate_node_ref="proof-node:r02-source-core",
        rule_ref="rule:lcse.r02.source-core-breakage",
        rule_version="1.0.0",
        rule_digest="4" * 64,
        expected_output_digest="5" * 64,
        semantic_role="R02_SOURCE_CORE_BREAKAGE",
        subject_ref="object:a",
        relation_scope_basis_digest="6" * 64,
        relation_evidence_snapshot_digest="7" * 64,
        relation_rule_snapshot_digest="8" * 64,
        relation_ref="relation:r02:source-transition",
        relation_constraint_basis_digest="9" * 64,
        proof_target_assignment_digest="a" * 64,
        participant_refs_digest="b" * 64,
        participant_identity_bindings_digest="c" * 64,
        environment_parameter_boundary_digest="d" * 64,
        relation_constraint_element_refs_digest="e" * 64,
        relation_constraint_element_bindings_digest="f" * 64,
        semantic_binding_digest="1" * 64,
        obligation_witness_manifest_digest="2" * 64,
        semantic_fact_digest="3" * 64,
        source_root_output_digest="6" * 64,
        source_core_breakage_fact_digest="4" * 64,
        source_category_alienation_fact_digest="5" * 64,
    )
    binding = EcologicalProofReferenceBinding(**values)
    assert binding.validate() == ()
    output = ecological_proof_reference_output_v2(binding)
    assert output["assignment"]["semantic_binding_digest"] == values["semantic_binding_digest"]
    assert output["assignment"]["obligation_witness_manifest_digest"] == values["obligation_witness_manifest_digest"]
    assert output["assignment"]["source_core_breakage_fact_digest"] == values["source_core_breakage_fact_digest"]
    assert output["assignment"]["source_category_alienation_fact_digest"] == values["source_category_alienation_fact_digest"]
    missing_fact = EcologicalProofReferenceBinding(
        **{**values, "semantic_fact_digest": ""},
    )
    assert "ECOLOGICAL_PROOF_REFERENCE_R02_SEMANTIC_FACT_DIGEST_REQUIRED" in missing_fact.validate()
    unknown_role = EcologicalProofReferenceBinding(
        **{**values, "semantic_role": "R02_UNREGISTERED_ROLE"},
    )
    assert "ECOLOGICAL_PROOF_REFERENCE_ROLE_SUBJECT_INVALID" in unknown_role.validate()



def test_r02_schema9_p_id_reference_requires_exact_projection_fact_digest():
    from lcse_nextgen.ecological_relation_replay import EcologicalProofReferenceBinding

    receipt_digest = "6" * 64
    values = dict(
        proof_ref="proof:p-id:" + receipt_digest,
        source_kind="P_ID_RECEIPT",
        participant_ref="object:a",
        source_scope_digest="1" * 64,
        source_certificate_digest="2" * 64,
        source_contract_ref="ps-identity-contract-sha256:" + "3" * 64,
        source_receipt_ref="p-id-receipt-sha256:" + receipt_digest,
        certificate_node_ref="proof-node:p-id-source-a",
        rule_ref="rule:p-id-identity",
        rule_version="1.0.0",
        rule_digest="4" * 64,
        expected_output_digest="5" * 64,
        semantic_role="PARTICIPANT_P_ID_IDENTITY",
        subject_ref="object:a",
        relation_scope_basis_digest="7" * 64,
        relation_evidence_snapshot_digest="8" * 64,
        relation_rule_snapshot_digest="9" * 64,
        relation_ref="relation:r02:source-transition",
        relation_constraint_basis_digest="a" * 64,
        proof_target_assignment_digest="b" * 64,
        participant_refs_digest="c" * 64,
        participant_identity_bindings_digest="d" * 64,
        environment_parameter_boundary_digest="e" * 64,
        relation_constraint_element_refs_digest="f" * 64,
        relation_constraint_element_bindings_digest="1" * 64,
        semantic_binding_digest="2" * 64,
        obligation_witness_manifest_digest="3" * 64,
        semantic_fact_digest="",
    )
    missing = EcologicalProofReferenceBinding(**values)
    assert "ECOLOGICAL_PROOF_REFERENCE_P_ID_SEMANTIC_FACT_DIGEST_REQUIRED" in missing.validate()
    bound = EcologicalProofReferenceBinding(
        **{**values, "semantic_fact_digest": "4" * 64},
    )
    assert bound.validate() == ()

def test_r02_semantic_binding_envelope_roundtrips_typed_transition_frame():
    from lcse_nextgen.ecological_relation_replay import EcologicalRelationSemanticBindingV1
    from lcse_nextgen.relation_semantics import (
        EcologicalEnvironmentEvolutionSuccessorProofBindingV1,
        EcologicalEnvironmentEvolutionTransitionFrameV2,
        EcologicalEnvironmentParameterBoundaryV1,
    )

    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref="parameter:cluster-topology",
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
        logic_layer_ref="logic-layer:application",
        precision_ref="precision:exact",
        limiting_standard_ref="limit:finite",
        application_range_ref="range:distributed-system",
        time_window_ref="time:transition",
        rank_ref="rank:same",
    )
    frame = EcologicalEnvironmentEvolutionTransitionFrameV2(
        source_ref="structure:A",
        successor_refs=("structure:B",),
        environment_parameter_boundary=boundary,
        source_identity_before_digest="b" * 64,
        source_transition_result_digest="c" * 64,
        transition_order_digest="d" * 64,
        successor_identity_projection_digests=(("structure:B", "e" * 64),),
        transition_order_proof_ref="proof:transition-order",
        successor_proof_bindings=(
            EcologicalEnvironmentEvolutionSuccessorProofBindingV1(
                successor_ref="structure:B",
                identity_noninheritance_proof_ref="proof:no-inheritance:B",
                transition_necessity_proof_ref="proof:necessity:B",
            ),
        ),
    )
    binding = EcologicalRelationSemanticBindingV1(
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        variant_schema="lcse-r02-environment-evolution-frame/2",
        environment_evolution_frame=frame,
    )
    assert binding.validate(("structure:A", "structure:B")) == ()
    restored = EcologicalRelationSemanticBindingV1.from_body(binding.body())
    assert restored.body() == binding.body()
    assert restored.content_digest == binding.content_digest




def test_r02_typed_source_transition_frame_v3_roundtrips_with_distinct_proof_facts():
    from lcse_nextgen.ecological_relation_replay import EcologicalRelationSemanticBindingV1
    from lcse_nextgen.relation_semantics import (
        EcologicalEnvironmentEvolutionSourceTransitionResultV1,
        EcologicalEnvironmentEvolutionSuccessorProofBindingV1,
        EcologicalEnvironmentEvolutionTransitionFrameV3,
        EcologicalEnvironmentParameterBoundaryV1,
    )

    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref="parameter:r02:source-transition",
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
        application_range_ref="range:cluster",
        time_window_ref="time:transition",
        rank_ref="rank:same",
    )
    source_digest = "b" * 64
    transition = EcologicalEnvironmentEvolutionSourceTransitionResultV1(
        source_ref="structure:A",
        source_identity_before_digest=source_digest,
        source_core_before_digest=source_digest,
        source_core_after_digest="c" * 64,
        source_category_before_ref="category:sync",
        source_category_after_ref="category:async",
        source_core_breakage_witness_digest="d" * 64,
        source_category_transition_witness_digest="e" * 64,
        logic_layer_ref=boundary.logic_layer_ref,
        source_core_breakage_proof_ref="proof:source-core-breakage",
        source_category_alienation_proof_ref="proof:source-category-alienation",
    )
    frame = EcologicalEnvironmentEvolutionTransitionFrameV3(
        source_ref="structure:A",
        successor_refs=("structure:B",),
        environment_parameter_boundary=boundary,
        source_identity_before_digest=source_digest,
        source_transition_result=transition,
        transition_order_digest="f" * 64,
        successor_identity_projection_digests=(("structure:B", "1" * 64),),
        transition_order_proof_ref="proof:transition-order",
        successor_proof_bindings=(
            EcologicalEnvironmentEvolutionSuccessorProofBindingV1(
                "structure:B", "proof:no-inheritance", "proof:necessity",
            ),
        ),
    )
    assert frame.validate(("structure:A", "structure:B")) == ()
    binding = EcologicalRelationSemanticBindingV1(
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        variant_schema="lcse-r02-environment-evolution-frame/3",
        environment_evolution_frame=frame,
    )
    assert binding.validate(("structure:A", "structure:B")) == ()
    restored = EcologicalRelationSemanticBindingV1.from_body(binding.body())
    assert restored.body() == binding.body()
    assert restored.environment_evolution_frame.source_transition_result.core_breakage_fact_digest == transition.core_breakage_fact_digest
    assert restored.environment_evolution_frame.source_transition_result.category_alienation_fact_digest == transition.category_alienation_fact_digest

def test_r02_semantic_binding_envelope_rejects_variant_or_digest_mismatch():
    from lcse_nextgen.ecological_relation_replay import EcologicalRelationSemanticBindingV1
    from lcse_nextgen.relation_semantics import (
        EcologicalEnvironmentEvolutionSuccessorProofBindingV1,
        EcologicalEnvironmentEvolutionTransitionFrameV2,
        EcologicalEnvironmentParameterBoundaryV1,
    )

    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref="parameter:topology",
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
        logic_layer_ref="logic-layer:application",
        precision_ref="precision:exact",
        limiting_standard_ref="limit:finite",
        application_range_ref="range:distributed",
        time_window_ref="time:transition",
        rank_ref="rank:same",
    )
    frame = EcologicalEnvironmentEvolutionTransitionFrameV2(
        source_ref="structure:A",
        successor_refs=("structure:B",),
        environment_parameter_boundary=boundary,
        source_identity_before_digest="b" * 64,
        source_transition_result_digest="c" * 64,
        transition_order_digest="d" * 64,
        successor_identity_projection_digests=(("structure:B", "e" * 64),),
        transition_order_proof_ref="proof:order",
        successor_proof_bindings=(
            EcologicalEnvironmentEvolutionSuccessorProofBindingV1(
                successor_ref="structure:B",
                identity_noninheritance_proof_ref="proof:no-inherit",
                transition_necessity_proof_ref="proof:necessary",
            ),
        ),
    )
    binding = EcologicalRelationSemanticBindingV1(
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        variant_schema="lcse-r02-environment-evolution-frame/2",
        environment_evolution_frame=frame,
    )
    payload = binding.body()
    payload["variant_digest"] = "f" * 64
    try:
        EcologicalRelationSemanticBindingV1.from_body(payload)
    except ValueError as exc:
        assert "ECOLOGICAL_RELATION_SEMANTIC_BINDING_DIGEST_OR_FRAME_INVALID" in str(exc)
    else:
        raise AssertionError("tampered R02 variant digest was accepted")


def test_schema9_semantic_binding_hydration_uses_strict_discriminated_parser():
    from lcse_nextgen.ecological_relation_replay import EcologicalRelationSemanticBindingV1
    from lcse_nextgen.proof_replay_bundle import _hydrate

    try:
        _hydrate(EcologicalRelationSemanticBindingV1, {
            "schema_version": "lcse-ecological-relation-semantic-binding/1",
            "relation_kind": "ENVIRONMENT_EVOLUTION",
            "variant_schema": "lcse-r02-environment-evolution-frame/2",
            "variant_body": {},
            "variant_digest": "0" * 64,
        })
    except ValueError as exc:
        assert "ECOLOGICAL_R02_TRANSITION_FRAME_BODY_INVALID" in str(exc)
    else:
        raise AssertionError("replay hydration bypassed the strict semantic-binding parser")


def test_schema9_shared_relation_root_composes_exact_obligations_and_common_frame():
    from lcse_nextgen.ecological_relation_replay import (
        _SCHEMA9_ROOT_FRAME_ASSIGNMENT_FIELDS,
        build_ecological_relation_root_expression_v4,
        build_ecological_relation_root_node_v4,
    )

    kinds = tuple(sorted((
        "R02_PARTICIPANT_IDENTITY_INDEPENDENCE",
        "R02_SOURCE_CORE_BREAKAGE",
        "R02_TRANSITION_ORDERED",
    )))
    frame = {
        field: ("relation:environment-evolution" if field == "relation_ref" else "a" * 64)
        for field in _SCHEMA9_ROOT_FRAME_ASSIGNMENT_FIELDS
    }
    subjects = (
        ("R02_PARTICIPANT_IDENTITY_INDEPENDENCE", "object:a", "proof:r02:identity:a"),
        ("R02_PARTICIPANT_IDENTITY_INDEPENDENCE", "object:b", "proof:r02:identity:b"),
        ("R02_SOURCE_CORE_BREAKAGE", "object:a", "proof:r02:source-core"),
        ("R02_TRANSITION_ORDERED", "relation:environment-evolution", "proof:r02:transition-order"),
    )
    nodes = []
    for index, (kind, subject, proof_ref) in enumerate(subjects):
        assignment = {
            **frame,
            "obligation_kind": kind,
            "subject_ref": subject,
            "member_proof_refs": [proof_ref],
            "member_proof_refs_digest": digest([proof_ref]),
        }
        output = {
            "structure_ref": "structure:ecological-obligation:" + kind.lower(),
            "assignment": assignment,
            "effect": "ECOLOGICAL_OBLIGATION:" + kind + ":PROVEN",
        }
        nodes.append(ProofCertificateNodeV2(
            node_ref=f"proof-node:r02-obligation:{index:02d}",
            rule_ref="rule:lcse.ecological.r02.obligation",
            rule_version="1.0.0",
            rule_digest="b" * 64,
            input_node_refs=(),
            input_slot_refs=(),
            claim_ref="claim:r02",
            evidence_refs=(),
            assumption_refs=(),
            output_structure=output,
            output_digest=digest(output),
        ))
    expression = build_ecological_relation_root_expression_v4(
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        expected_obligation_kinds=kinds,
    )
    root = build_ecological_relation_root_node_v4(
        node_ref="proof-node:r02-root",
        rule_ref="rule:lcse.ecological.r02.root",
        rule_version="1.0.0",
        rule_digest="c" * 64,
        claim_ref="claim:r02",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        expected_obligation_kinds=kinds,
        expression=expression,
        obligation_nodes=tuple(nodes),
    )
    assert root.output_structure["effect"] == (
        "ECOLOGICAL_RELATION:ENVIRONMENT_EVOLUTION:PROVEN"
    )
    assert root.output_structure["assignment"]["relation_semantic_binding_digest"] == "a" * 64
    assert root.output_structure["assignment"]["obligation_witness_manifest_digest"] == "a" * 64
    assert root.output_structure["assignment"]["member_proof_refs"] == sorted(
        proof_ref for _kind, _subject, proof_ref in subjects
    )

    changed = dict(nodes[3].output_structure)
    changed_assignment = dict(changed["assignment"])
    changed_assignment["relation_semantic_binding_digest"] = "d" * 64
    changed["assignment"] = changed_assignment
    tampered = replace(nodes[3], output_structure=changed, output_digest=digest(changed))
    try:
        build_ecological_relation_root_node_v4(
            node_ref="proof-node:r02-root-tampered",
            rule_ref="rule:lcse.ecological.r02.root",
            rule_version="1.0.0",
            rule_digest="c" * 64,
            claim_ref="claim:r02",
            relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
            expected_obligation_kinds=kinds,
            expression=expression,
            obligation_nodes=(*nodes[:3], tampered),
        )
    except ValueError as exc:
        assert "ECOLOGICAL_RELATION_ROOT_V4_FRAME_DISAGREEMENT" in str(exc)
    else:
        raise AssertionError("root accepted obligation nodes with divergent semantic frame")



def test_schema9_obligation_expression_copies_semantic_binding_digest_from_source_leaf():
    from lcse_nextgen.ecological_relation_replay import (
        build_ecological_relation_obligation_expression_v3,
    )

    expression = build_ecological_relation_obligation_expression_v3(
        obligation_kind="R02_SOURCE_CORE_BREAKAGE",
        witness_assignment={},
        frame_from_first_input=True,
        include_witness_manifest=True,
        witness_subject_from_first_input=True,
        include_semantic_binding_digest=True,
    )
    binding = next(
        item for item in expression.output_bindings
        if item.field == "relation_semantic_binding_digest"
    )
    assert binding.value_type == "string"
    assert binding.source == {
        "op": "input",
        "slot_ref": expression.input_slots[0].slot_ref,
        "path": "assignment.semantic_binding_digest",
    }


def test_schema9_postgres_payload_hydrates_typed_binding_and_manifest_v2():
    from lcse_nextgen.postgres_ecological_relation_proof_artifact_store import (
        PostgresEcologicalRelationProofArtifactStore,
    )
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalRelationObligationWitnessEntryV1,
        EcologicalRelationObligationWitnessManifestV2,
        EcologicalRelationSemanticBindingV1,
    )
    from lcse_nextgen.relation_semantics import (
        EcologicalEnvironmentEvolutionSuccessorProofBindingV1,
        EcologicalEnvironmentEvolutionTransitionFrameV3,
        EcologicalEnvironmentEvolutionSourceTransitionResultV1,
        EcologicalEnvironmentParameterBoundaryV1,
    )

    base_artifact = _artifact()
    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref="parameter:r02-postgres",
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
        logic_layer_ref="logic-layer:application",
        precision_ref="precision:exact",
        limiting_standard_ref="limit:finite",
        application_range_ref="range:transition",
        time_window_ref="time:r02",
        rank_ref="rank:same",
    )
    transition = EcologicalEnvironmentEvolutionSourceTransitionResultV1(
        source_ref="structure:A",
        source_identity_before_digest="b" * 64,
        source_core_before_digest="b" * 64,
        source_core_after_digest="c" * 64,
        source_category_before_ref="category:sync",
        source_category_after_ref="category:async",
        source_core_breakage_witness_digest="d" * 64,
        source_category_transition_witness_digest="e" * 64,
        logic_layer_ref=boundary.logic_layer_ref,
        source_core_breakage_proof_ref="proof:source-core-breakage",
        source_category_alienation_proof_ref="proof:source-category-alienation",
    )
    frame = EcologicalEnvironmentEvolutionTransitionFrameV3(
        source_ref="structure:A",
        successor_refs=("structure:B",),
        environment_parameter_boundary=boundary,
        source_identity_before_digest="b" * 64,
        source_transition_result=transition,
        transition_order_digest="f" * 64,
        successor_identity_projection_digests=(("structure:B", "1" * 64),),
        transition_order_proof_ref="proof:transition-order",
        successor_proof_bindings=(
            EcologicalEnvironmentEvolutionSuccessorProofBindingV1(
                successor_ref="structure:B",
                identity_noninheritance_proof_ref="proof:no-inheritance",
                transition_necessity_proof_ref="proof:necessity",
            ),
        ),
    )
    semantic_binding = EcologicalRelationSemanticBindingV1(
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        variant_schema="lcse-r02-environment-evolution-frame/3",
        environment_evolution_frame=frame,
    )
    manifest = EcologicalRelationObligationWitnessManifestV2(
        relation_ref="relation:evolution:A:B",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        scope_basis_digest="1" * 64,
        evidence_snapshot_digest="2" * 64,
        rule_snapshot_digest="3" * 64,
        relation_constraint_basis_digest="4" * 64,
        parameter_boundary_digest=boundary.boundary_digest,
        proof_target_assignment_digest="5" * 64,
        semantic_binding_digest=semantic_binding.content_digest,
        participant_refs=("structure:A", "structure:B"),
        element_refs=("rsn:transition",),
        entries=(EcologicalRelationObligationWitnessEntryV1(
            obligation_kind="R02_TRANSITION_ORDERED",
            subject_ref="relation:evolution:A:B",
            facts=(("transition_order_digest", "d" * 64),),
        ),),
    )
    payload = base_artifact.body()
    payload.update({
        "schema_version": "lcse-ecological-relation-proof/9",
        "relation_kind": EcologicalRelationKind.ENVIRONMENT_EVOLUTION.value,
        "relation_constraint_element_bindings_digest": "f" * 64,
        "relation_semantic_binding": semantic_binding.body(),
        "relation_semantic_binding_digest": semantic_binding.content_digest,
        "obligation_witness_manifest": manifest.body(),
        "obligation_witness_manifest_digest": manifest.content_digest,
    })
    payload.pop("environment_derivation_binding", None)
    for item in payload["proof_reference_bindings"]:
        item["semantic_binding_digest"] = semantic_binding.content_digest
        item["obligation_witness_manifest_digest"] = manifest.content_digest

    restored = PostgresEcologicalRelationProofArtifactStore._artifact_from_payload(payload)
    assert restored.relation_semantic_binding.body() == semantic_binding.body()
    assert restored.obligation_witness_manifest.body() == manifest.body()

    tampered = dict(payload)
    tampered["relation_semantic_binding_digest"] = "0" * 64
    try:
        PostgresEcologicalRelationProofArtifactStore._artifact_from_payload(tampered)
    except ValueError as exc:
        assert "POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_SEMANTIC_BINDING_DIGEST_MISMATCH" in str(exc)
    else:
        raise AssertionError("PostgreSQL hydration accepted a tampered schema/9 semantic digest")


def test_schema9_shared_root_excludes_independent_rank_logical_absolute_domain():
    from lcse_nextgen.ecological_relation_replay import build_ecological_relation_root_expression_v4

    try:
        build_ecological_relation_root_expression_v4(
            relation_kind=EcologicalRelationKind.LOGICAL_ABSOLUTE_DOMAIN,
            expected_obligation_kinds=("RESERVED_BOUNDARY",),
        )
    except ValueError as exc:
        assert "ECOLOGICAL_RELATION_ROOT_V4_INPUT_INVALID" in str(exc)
    else:
        raise AssertionError("independent-rank #14 entered the same-rank relation root composer")



def test_v6_trust_profile_recognizes_schema9_and_fails_inconclusive_without_r02_rule_profile():
    from types import SimpleNamespace

    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile
    from lcse_nextgen.relation_semantics import EcologicalRelationKind

    profile = object.__new__(HMACReferenceTrustProfile)
    profile.ecological_rule_profiles = {}
    profile.ecological_proof_reference_rules = {}
    profile.last_ecological_artifact_inconclusive_reasons = ()
    artifact = SimpleNamespace(
        schema_version="lcse-ecological-relation-proof/9",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        certificate_digest="a" * 64,
        validate=lambda: (),
    )
    bundle = SimpleNamespace(
        ecological_relation_artifacts=(artifact,),
        certificate=SimpleNamespace(certificate_digest="a" * 64),
        ecological_proof_reference_attestations=(),
    )
    assert profile.verify_ecological_artifacts(bundle) is None
    assert profile.last_ecological_artifact_inconclusive_reasons == (
        "ECOLOGICAL_RULE_PROFILE_MISSING:lcse-ecological-relation-proof/9",
    )
