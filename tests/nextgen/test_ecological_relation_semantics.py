from dataclasses import replace
from types import SimpleNamespace

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence_store import EvidenceStoreSnapshot
from lcse_nextgen.ecological_relation_semantics import (
    EcologicalEnvironmentDenialWitnessV1,
    EcologicalRelationSemanticStatus,
    verify_ecological_relation_semantics,
)
from lcse_nextgen.model import FourValue
from lcse_nextgen.proof_replay_bundle import EcologicalRelationElementCounterfactualFrameV1
from lcse_nextgen.open_domain_scope import SemanticBinding
from lcse_nextgen.relation_semantics import (
    EcologicalRelationConstraint,
    EcologicalRelationConstraintElementProofInputV2,
    EcologicalRelationKind,
    EcologicalRelationProofInputs,
    EcologicalEnvironmentParameterBoundaryV1,
    EcologicalEnvironmentEvolutionTransitionFrameV2,
    EcologicalEnvironmentEvolutionTransitionFrameV3,
    EcologicalEnvironmentEvolutionSourceTransitionResultV1,
    EcologicalEnvironmentEvolutionSuccessorProofBindingV1,
    ecological_relation_assignment_digest,
    ecological_relation_precondition_basis_digest,
    ecological_relation_proof_obligation_kinds,
    ecological_relation_availability,
    resolve_ecological_relation_preconditions,
)
from test_ps_identity import (
    NOW, MemoryIdentityStore, SnapshotPSReductionProjector,
    _evidence_backed_fixture, make_service,
)


def _relation_fixture(kind, *, target_extensions=None):
    scope, evidence_snapshot, resolver, base_contract, _contract_verifier, contract_signer = (
        _evidence_backed_fixture()
    )
    participants = ("object:a", "object:b")
    relation_ref = "relation:semantic-test:" + kind.value.lower()
    scope = replace(
        scope,
        identity_lock_required=True,
        identity_target_refs=participants,
        semantic_domain=replace(
            scope.semantic_domain,
            bindings=tuple(sorted((
                *scope.semantic_domain.bindings,
                SemanticBinding(
                    relation_ref, "RELATION", "v1",
                    digest({"relation_ref": relation_ref, "kind": kind.value}),
                ),
            ), key=lambda item: item.semantic_ref)),
        ),
    )
    target_extensions = target_extensions or {
        "object:a": ("object:a",),
        "object:b": ("object:b",),
    }
    contracts = {}
    for participant in participants:
        body = {
            key: value for key, value in base_contract.body().items()
            if key not in {"issuer_ref", "verifier_id"}
        }
        body.update({
            "scope_digest": scope.to_identity_local_scope(participant).scope_digest,
            "target_structure_ref": participant,
            "target_extension": tuple(sorted(target_extensions[participant])),
        })
        contract = contract_signer.sign(body)
        assert resolver.contract_store.put(contract) is True
        contracts[participant] = contract

    store = MemoryIdentityStore()
    service, receipt_verifier = make_service(
        projector=SnapshotPSReductionProjector(resolver), store=store,
    )
    records = {}
    for participant in participants:
        result = service.reduce(
            scope, evidence_snapshot, target_structure_ref=participant, now=NOW,
        )
        assert result.locked is True, result.issues
        records[participant] = store.get(result.receipt_ref)
        assert records[participant] is not None
        assert records[participant].validate() == ()

    proof_refs = tuple(sorted(
        records[item].receipt.receipt_ref.replace(
            "p-id-receipt-sha256:", "proof:p-id:"
        )
        for item in participants
    ))
    obligation_kinds = ("RELATION_SEMANTIC_PROOF",)
    basis = digest({
        "relation_ref": relation_ref,
        "kind": kind.value,
        "participants": participants,
        "scope_digest": scope.scope_digest,
    })
    assignment = ecological_relation_assignment_digest(
        kind, basis, obligation_kinds, proof_refs, (),
    )
    constraint = EcologicalRelationConstraint(
        constraint_ref="constraint:" + relation_ref,
        relation_ref=relation_ref,
        relation_kind=kind,
        participant_refs=participants,
        relation_constraint_basis_digest=basis,
        proof_target_assignment_digest=assignment,
        proof_target_contract_ref="proof-target-contract:" + relation_ref,
        proof_obligation_kinds=obligation_kinds,
        required_proof_refs=proof_refs,
        relation_constraint_element_bindings=(),
    )
    scope = replace(scope, relation_constraints=(constraint,))
    assert scope.validate() == ()
    identity_evidence = {
        participant: (contracts[participant], records[participant])
        for participant in participants
    }
    return scope, evidence_snapshot, constraint, identity_evidence




def _r02_temporal_identity_fixture():
    baseline_scope, evidence_snapshot, resolver, base_contract, contract_verifier, contract_signer = _evidence_backed_fixture()
    # The lightweight evidence fixture is a snapshot-shaped test double; give it
    # the same explicit validation surface as the persisted evidence snapshot.
    evidence_snapshot.validate = lambda: ()
    relation_ref = "relation:r02:gamma0-gamma1-fixture"
    parameter_ref = "parameter:r02:environment-state"
    baseline_value_digest = digest({"environment_parameter": "gamma0"})
    expanded_value_digest = digest({"environment_parameter": "gamma1"})
    baseline_domain = replace(
        baseline_scope.semantic_domain,
        bindings=tuple(sorted((
            *baseline_scope.semantic_domain.bindings,
            SemanticBinding(parameter_ref, "CONSTRAINT", "v1", baseline_value_digest),
        ), key=lambda item: item.semantic_ref)),
    )
    expanded_domain = replace(
        baseline_scope.semantic_domain,
        bindings=tuple(sorted((
            *baseline_scope.semantic_domain.bindings,
            SemanticBinding(parameter_ref, "CONSTRAINT", "v1", expanded_value_digest),
            SemanticBinding(
                relation_ref, "RELATION", "v1",
                digest({"relation_ref": relation_ref, "kind": "ENVIRONMENT_EVOLUTION"}),
            ),
        ), key=lambda item: item.semantic_ref)),
    )
    baseline_scope = replace(
        baseline_scope,
        identity_lock_required=True,
        identity_target_refs=("object:a",),
        semantic_domain=baseline_domain,
    )
    expanded_scope = replace(
        baseline_scope,
        identity_target_refs=("object:a", "object:b"),
        semantic_domain=expanded_domain,
    )
    assert baseline_scope.validate() == ()
    assert expanded_scope.validate() == ()

    store = MemoryIdentityStore()
    service, receipt_verifier = make_service(
        projector=SnapshotPSReductionProjector(resolver), store=store,
    )
    contracts, records = {}, {}
    for participant, participant_scope in (
        ("object:a", baseline_scope),
        ("object:b", expanded_scope),
    ):
        body = {
            key: value for key, value in base_contract.body().items()
            if key not in {"issuer_ref", "verifier_id"}
        }
        body.update({
            "scope_digest": participant_scope.to_identity_local_scope(participant).scope_digest,
            "target_structure_ref": participant,
            "target_extension": (participant,),
        })
        contract = contract_signer.sign(body)
        assert resolver.contract_store.put(contract) is True
        result = service.reduce(
            participant_scope, evidence_snapshot,
            target_structure_ref=participant, now=NOW,
        )
        assert result.locked is True, result.issues
        record = store.get(result.receipt_ref)
        assert record is not None and record.validate() == ()
        contracts[participant], records[participant] = contract, record
    return (
        relation_ref, parameter_ref, baseline_scope, expanded_scope,
        evidence_snapshot, contracts, records,
        baseline_value_digest, expanded_value_digest,
        resolver, store, contract_verifier, receipt_verifier,
    )


def test_r02_source_identity_is_reconstructed_at_gamma0_and_successor_at_gamma1():
    (
        _relation_ref, _parameter_ref, baseline_scope, expanded_scope,
        evidence_snapshot, contracts, records, _baseline_value, _expanded_value,
        _resolver, _store, _contract_verifier, _receipt_verifier,
    ) = _r02_temporal_identity_fixture()
    from lcse_nextgen.ecological_relation_semantics import _participant_projection

    source = _participant_projection(
        "object:a", contracts["object:a"], records["object:a"],
        baseline_scope,
        tuple(sorted(entry.object_ref for entry in baseline_scope.object_domain.entries)),
        evidence_snapshot.snapshot_digest,
    )
    successor = _participant_projection(
        "object:b", contracts["object:b"], records["object:b"],
        expanded_scope,
        tuple(sorted(entry.object_ref for entry in expanded_scope.object_domain.entries)),
        evidence_snapshot.snapshot_digest,
    )
    assert source is not None
    assert successor is not None
    assert source.extension == ("object:a",)
    assert successor.extension == ("object:b",)
    assert source.universe == successor.universe
    assert records["object:a"].projection_digest != records["object:b"].projection_digest

def test_rsn_element_proof_v2_binds_boundaries_counterfactual_denial_and_non_substitution():
    relation_ref = "relation:r01:element-contract-test"
    participants = ("object:a", "object:b")
    element = EcologicalRelationConstraintElementProofInputV2.create(
        relation_ref=relation_ref,
        constraint_ref="constraint:r01:element:alpha",
        constraint_rule_ref="rule:lcse.r01.element.alpha",
        constraint_rule_version="1.0.0",
        constraint_rule_digest="f" * 64,
        participant_projection_digests=(
            ("object:a", "a" * 64),
            ("object:b", "b" * 64),
        ),
        source_boundary_bindings=(
            ("object:a", "predicate:a-core"),
            ("object:b", "predicate:b-core"),
        ),
        constraint_proof_ref="proof:r01:element:alpha:derived",
        minimality_proof_ref="proof:r01:element:alpha:denial",
        non_substitution_proof_ref="proof:r01:element:alpha:non-substitution",
        candidate_language_digest="c" * 64,
        counterfactual_scope_digest="d" * 64,
        counterfactual_evidence_snapshot_digest="e" * 64,
        counterfactual_object_domain_digest="1" * 64,
        counterfactual_relation_constraint_basis_digest="2" * 64,
        remaining_element_refs=("constraint:r01:element:beta",),
        ca_participant_refs=("object:a",),
        p_id_denial_proof_refs=("proof:p-id:element-alpha-denial",),
        substitute_candidate_refs=("constraint:r01:element:beta",),
    )
    assert element.validate() == ()
    assert element.body()["remaining_element_refs"] == ["constraint:r01:element:beta"]
    assert len(element.body()["counterfactual_relation_basis_digest"]) == 64
    assert "ECOLOGICAL_RSN_ELEMENT_DERIVED_DIGEST_MISMATCH" in replace(
        element,
        counterfactual_relation_basis_digest="3" * 64,
    ).validate()

    obligations = tuple(sorted((
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID",
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
    )))
    proof_refs = tuple(sorted((
        element.constraint_proof_ref,
        element.minimality_proof_ref,
        element.non_substitution_proof_ref,
        *element.p_id_denial_proof_refs,
    )))
    basis = "4" * 64
    assignment = ecological_relation_assignment_digest(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        basis,
        obligations,
        proof_refs,
        (element,),
    )
    constraint = EcologicalRelationConstraint(
        constraint_ref="constraint:r01:root",
        relation_ref=relation_ref,
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=participants,
        relation_constraint_basis_digest=basis,
        proof_target_assignment_digest=assignment,
        proof_target_contract_ref="proof-target-contract:r01:root",
        proof_obligation_kinds=obligations,
        required_proof_refs=proof_refs,
        relation_constraint_element_bindings=(element,),
    )
    graph_domain = SimpleNamespace(
        object_refs=frozenset(participants),
        relation_refs=frozenset((relation_ref,)),
    )
    assert constraint.validate(graph_domain) == ()

    common_inputs = dict(
        kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=participants,
        participant_p_id_proof_refs=("proof:p-id:a", "proof:p-id:b"),
        relation_constraint_proof_refs=(element.constraint_proof_ref,),
        scope_digest="1" * 64,
        evidence_snapshot_digest="2" * 64,
        domain_rule_snapshot_digest="3" * 64,
        parameter_boundary_digest="4" * 64,
        relation_constraint_element_bindings=(element,),
    )
    matching = resolve_ecological_relation_preconditions(
        EcologicalRelationProofInputs(**common_inputs, relation_ref=relation_ref),
    )
    assert "ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_RELATION_MISMATCH" not in matching.issues
    mismatched = resolve_ecological_relation_preconditions(
        EcologicalRelationProofInputs(
            **common_inputs, relation_ref="relation:r01:other",
        ),
    )
    assert "ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_RELATION_MISMATCH" in mismatched.issues


def test_r01_element_denial_witness_preserves_and_breaks_ca_participant_p_id():
    from lcse_nextgen.ecological_relation_semantics import (
        EcologicalRelationElementDenialWitnessV1,
    )
    from lcse_nextgen.model import FourValue

    base = {
        "source_ref": "object:a",
        "ca_participant_ref": "object:a",
        "relation_ref": "relation:r01:element",
        "denied_constraint_ref": "constraint:r01:element:alpha",
        "parameter_ref": "parameter:r01:environment",
        "boundary_digest": "a" * 64,
        "counterfactual_scope_digest": "b" * 64,
        "counterfactual_evidence_snapshot_digest": "c" * 64,
        "counterfactual_relation_constraint_basis_digest": "d" * 64,
        "counterfactual_relation_basis_digest": "e" * 64,
        "counterfactual_contract_ref": "ps-identity-contract-sha256:" + "f" * 64,
        "counterfactual_projection_digest": "1" * 64,
        "candidate_language_digest": "2" * 64,
        "selected_predicate_refs": ("predicate:active",),
        "universe": ("object:a", "object:b"),
        "truth_table": ((
            "predicate:active",
            (("object:a", FourValue.FALSE), ("object:b", FourValue.TRUE)),
        ),),
        "denial_evidence_refs": ("evidence:r01:element-denial",),
    }
    witness = EcologicalRelationElementDenialWitnessV1.create(**base)
    assert witness.validate() == ()
    assert witness.body()["target_ref"] == "object:a"
    assert witness.body()["denied_constraint_ref"] == "constraint:r01:element:alpha"

    no_collapse = EcologicalRelationElementDenialWitnessV1.create(
        **{
            **base,
            "truth_table": ((
                "predicate:active",
                (("object:a", FourValue.TRUE), ("object:b", FourValue.TRUE)),
            ),),
        }
    )
    assert "ECOLOGICAL_ELEMENT_DENIAL_WITNESS_DOES_NOT_BREAK_CA_P_ID" in (
        no_collapse.validate()
    )

    removed_participant = EcologicalRelationElementDenialWitnessV1.create(
        **{
            **base,
            "universe": ("object:b",),
            "truth_table": ((
                "predicate:active",
                (("object:b", FourValue.TRUE),),
            ),),
        }
    )
    assert "ECOLOGICAL_ELEMENT_DENIAL_WITNESS_UNIVERSE_INVALID" in (
        removed_participant.validate()
    )


def test_schema6_and_incomplete_schema7_r01_artifacts_remain_fail_closed():
    scope, snapshot, constraint, identity_evidence = _relation_fixture(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
    )
    for schema_version in (
        "lcse-ecological-relation-proof/6",
        "lcse-ecological-relation-proof/7",
    ):
        result = verify_ecological_relation_semantics(
            constraint=constraint,
            scope_snapshot=scope,
            evidence_snapshot_digest=snapshot.snapshot_digest,
            participant_identity_evidence=identity_evidence,
            artifact=type("CandidateArtifact", (), {
                "schema_version": schema_version,
            })(),
            allow_unformalized_candidate=True,
        )
        assert result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
        if schema_version.endswith("/6"):
            assert "ECOLOGICAL_R01_SCHEMA7_ELEMENT_COUNTERFACTUAL_PROOFS_REQUIRED" in result.issues
        else:
            assert result.issues


def test_boundary_exclusion_semantics_recomputes_disjoint_p_id_extensions():
    scope, snapshot, constraint, identity_evidence = _relation_fixture(
        EcologicalRelationKind.BOUNDARY_EXCLUSION,
    )
    result = verify_ecological_relation_semantics(
        constraint=constraint,
        scope_snapshot=scope,
        evidence_snapshot_digest=snapshot.snapshot_digest,
        participant_identity_evidence=identity_evidence,
    )
    assert result.status is EcologicalRelationSemanticStatus.PROVEN
    assert result.participant_extensions == (
        ("object:a", ("object:a",)),
        ("object:b", ("object:b",)),
    )
    assert result.intersection_refs == ()
    assert result.proof_digest


def test_boundary_exclusion_rejects_overlapping_p_id_extensions():
    scope, snapshot, constraint, identity_evidence = _relation_fixture(
        EcologicalRelationKind.BOUNDARY_EXCLUSION,
        target_extensions={
            "object:a": ("object:a", "object:b"),
            "object:b": ("object:b",),
        },
    )
    result = verify_ecological_relation_semantics(
        constraint=constraint,
        scope_snapshot=scope,
        evidence_snapshot_digest=snapshot.snapshot_digest,
        participant_identity_evidence=identity_evidence,
    )
    assert result.status is EcologicalRelationSemanticStatus.REJECTED
    assert result.intersection_refs == ("object:b",)
    assert result.issues == ("ECOLOGICAL_RELATION_BOUNDARY_INTERSECTION_NONEMPTY",)


def test_binary_opposition_requires_exact_exhaustive_two_way_partition():
    scope, snapshot, constraint, identity_evidence = _relation_fixture(
        EcologicalRelationKind.BINARY_OPPOSITION,
    )
    result = verify_ecological_relation_semantics(
        constraint=constraint,
        scope_snapshot=scope,
        evidence_snapshot_digest=snapshot.snapshot_digest,
        participant_identity_evidence=identity_evidence,
    )
    assert result.status is EcologicalRelationSemanticStatus.PROVEN
    assert result.uncovered_refs == ()


def test_ecological_relation_semantics_keeps_missing_identity_evidence_inconclusive():
    scope, snapshot, constraint, identity_evidence = _relation_fixture(
        EcologicalRelationKind.BOUNDARY_EXCLUSION,
    )
    identity_evidence.pop("object:b")
    result = verify_ecological_relation_semantics(
        constraint=constraint,
        scope_snapshot=scope,
        evidence_snapshot_digest=snapshot.snapshot_digest,
        participant_identity_evidence=identity_evidence,
    )
    assert result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert result.issues == ("ECOLOGICAL_RELATION_PARTICIPANT_P_ID_EVIDENCE_MISSING",)


def test_isolated_worker_fails_when_formalized_relation_semantics_refutes(monkeypatch):
    from lcse_nextgen import proof_checker_worker
    from lcse_nextgen.ecological_relation_semantics import EcologicalRelationSemanticResult
    from lcse_nextgen.proof_revalidation import ProofRevalidationStatus

    scope, snapshot, constraint, identity_evidence = _relation_fixture(
        EcologicalRelationKind.BOUNDARY_EXCLUSION,
    )
    artifact = SimpleNamespace(
        relation_ref=constraint.relation_ref,
        relation_kind=constraint.relation_kind,
    )
    attestations = tuple(
        SimpleNamespace(
            relation_ref=constraint.relation_ref,
            binding=SimpleNamespace(
                source_kind="P_ID_RECEIPT", participant_ref=participant,
            ),
            identity_contract=pair[0],
            identity_record=pair[1],
        )
        for participant, pair in identity_evidence.items()
    )
    profile = SimpleNamespace(
        trust_profile_ref="trust-profile:semantic-worker-test",
        allow_legacy_scope_snapshots=False,
        checker_ref="checker:semantic-worker-test",
        checker_version="1.0.0",
        now=lambda: NOW,
        target_contract_verifier=SimpleNamespace(verify=lambda *_a, **_k: True),
        rule_authority_verifier=SimpleNamespace(verify=lambda *_a, **_k: True),
        verify_ecological_artifacts=lambda _bundle: True,
    )
    bundle = SimpleNamespace(
        trust_profile_ref=profile.trust_profile_ref,
        committed_scope_snapshots_required=True,
        validate=lambda: (),
        target_contract=SimpleNamespace(),
        rule_snapshot=SimpleNamespace(rules=(), publication_receipts=()),
        certificate=SimpleNamespace(certificate_digest="c" * 64),
        proof=SimpleNamespace(
            dependency_refs=(), evidence_refs=(), assumption_refs=(),
        ),
        bundle_digest="b" * 64,
        ecological_relation_artifacts=(artifact,),
        new_scope_snapshot=scope,
        evidence_snapshot=SimpleNamespace(snapshot_digest=snapshot.snapshot_digest),
        ecological_proof_reference_attestations=attestations,
        plan=SimpleNamespace(),
        task=SimpleNamespace(),
    )

    monkeypatch.setattr(
        proof_checker_worker,
        "verify_ecological_relation_semantics",
        lambda **_kwargs: SimpleNamespace(
            status=EcologicalRelationSemanticStatus.REJECTED,
            proof_digest="f" * 64,
        ),
    )
    monkeypatch.setattr(
        proof_checker_worker,
        "FiniteRuleCompositionalCertificateChecker",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("generic checker must not override a semantic refutation")
        ),
    )
    decision = proof_checker_worker.evaluate_bundle(bundle, profile)
    assert decision.status is ProofRevalidationStatus.FAIL
    assert decision.input_bundle_digest == bundle.bundle_digest


def test_relation_root_worker_does_not_trust_artifact_declared_proof_refs(monkeypatch):
    from lcse_nextgen import proof_checker_worker
    from lcse_nextgen.proof_revalidation import ProofRevalidationStatus
    from lcse_nextgen.relation_semantics import EcologicalRelationAvailability

    scope, snapshot, constraint, _identity_evidence = _relation_fixture(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
    )
    artifact = SimpleNamespace(
        relation_ref=constraint.relation_ref,
        relation_kind=constraint.relation_kind,
        schema_version="lcse-ecological-relation-proof/4",
        certificate_digest="c" * 64,
        required_proof_refs=("proof:declared-but-not-attested",),
    )
    attestation = SimpleNamespace(
        relation_ref=constraint.relation_ref,
        parent_proof_ref="",
        binding=SimpleNamespace(
            source_kind="LOCAL_PROOF_CERTIFICATE",
            proof_ref="proof:actually-attested",
            participant_ref="",
        ),
    )
    profile = SimpleNamespace(
        trust_profile_ref="trust-profile:verified-ref-set",
        allow_legacy_scope_snapshots=False,
        checker_ref="checker:verified-ref-set",
        checker_version="1.0.0",
        now=lambda: NOW,
        target_contract_verifier=SimpleNamespace(verify=lambda *_a, **_k: True),
        rule_authority_verifier=SimpleNamespace(verify=lambda *_a, **_k: True),
        verify_ecological_artifacts=lambda _bundle: True,
    )
    bundle = SimpleNamespace(
        trust_profile_ref=profile.trust_profile_ref,
        committed_scope_snapshots_required=True,
        validate=lambda: (),
        target_contract=SimpleNamespace(),
        rule_snapshot=SimpleNamespace(rules=(), publication_receipts=()),
        certificate=SimpleNamespace(certificate_digest="c" * 64),
        proof=SimpleNamespace(
            dependency_refs=(), evidence_refs=(), assumption_refs=(),
        ),
        bundle_digest="b" * 64,
        ecological_relation_artifacts=(artifact,),
        new_scope_snapshot=scope,
        evidence_snapshot=SimpleNamespace(snapshot_digest=snapshot.snapshot_digest),
        ecological_proof_reference_attestations=(attestation,),
        plan=SimpleNamespace(),
        task=SimpleNamespace(),
    )
    monkeypatch.setattr(
        proof_checker_worker,
        "ecological_relation_availability",
        lambda _kind: EcologicalRelationAvailability.FORMALIZED,
    )
    monkeypatch.setattr(
        proof_checker_worker,
        "verify_ecological_relation_semantics",
        lambda **_kwargs: (_ for _ in ()).throw(
            AssertionError("semantic kernel must not receive an unverified proof-ref set")
        ),
    )
    decision = proof_checker_worker.evaluate_bundle(bundle, profile)
    assert decision.status is ProofRevalidationStatus.INCONCLUSIVE
    assert decision.input_bundle_digest == bundle.bundle_digest


def test_nested_baseline_p_id_attestation_roundtrips_its_own_scope_and_evidence_snapshot():
    from datetime import timedelta
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from lcse_nextgen.ecological_proof_reference_attestations import (
        EcologicalProofReferenceAttestation,
    )
    from lcse_nextgen.ecological_relation_replay import EcologicalProofReferenceBinding
    from lcse_nextgen.proof_replay_bundle import _hydrate
    from lcse_nextgen.ps_identity_revocation import Ed25519PSIdentityRevocationSnapshotSigner

    scope, evidence_snapshot, resolver, contract, _contract_verifier, _contract_signer = (
        _evidence_backed_fixture()
    )
    from lcse_nextgen.evidence_store import EvidenceStoreSnapshot
    baseline_snapshot = EvidenceStoreSnapshot(
        claims=evidence_snapshot.claims,
        records=evidence_snapshot.records,
        verification_receipts=evidence_snapshot.verification_receipts,
        snapshot_digest=evidence_snapshot.snapshot_digest,
        created_at=NOW.isoformat(),
        tenant_ref=evidence_snapshot.tenant_ref,
        revocation_receipts=evidence_snapshot.revocation_receipts,
    )
    store = MemoryIdentityStore()
    service, _receipt_verifier = make_service(
        projector=SnapshotPSReductionProjector(resolver), store=store,
    )
    result = service.reduce(
        scope, evidence_snapshot, target_structure_ref="object:a", now=NOW,
    )
    assert result.locked is True, result.issues
    record = store.get(result.receipt_ref)
    assert record is not None

    proof_ref = "proof:p-id:" + record.receipt.receipt_ref.removeprefix(
        "p-id-receipt-sha256:"
    )
    binding_output = {
        "structure_ref": "structure:object:a",
        "assignment": {
            "proof_ref": proof_ref,
            "participant_ref": "object:a",
            "source_kind": "P_ID_RECEIPT",
            "source_scope_digest": contract.scope_digest,
            "source_certificate_digest": record.receipt.certificate_digest,
            "source_contract_ref": contract.contract_ref,
            "source_receipt_ref": record.receipt.receipt_ref,
        },
        "effect": "ECOLOGICAL_PROOF_REFERENCE:" + proof_ref + ":PROVEN",
    }
    binding = EcologicalProofReferenceBinding(
        proof_ref=proof_ref,
        source_kind="P_ID_RECEIPT",
        participant_ref="object:a",
        source_scope_digest=contract.scope_digest,
        source_certificate_digest=record.receipt.certificate_digest,
        source_contract_ref=contract.contract_ref,
        source_receipt_ref=record.receipt.receipt_ref,
        certificate_node_ref="proof-node:baseline-p-id:" + "a" * 64,
        rule_ref="rule:lcse.ecological.proof_reference.p_id",
        rule_version="1.0.0",
        rule_digest="b" * 64,
        expected_output_digest=digest(binding_output),
    )
    revocation_signer = Ed25519PSIdentityRevocationSnapshotSigner(
        Ed25519PrivateKey.generate(),
        "ed25519:baseline-p-id-revocation",
        issuer_ref="issuer:baseline-p-id-revocation",
    )
    revocation = revocation_signer.sign(
        tenant_ref=scope.tenant_ref,
        sequence=1,
        issued_at=NOW.isoformat(),
        expires_at=(NOW + timedelta(minutes=5)).isoformat(),
        revoked_receipt_refs=(),
    )
    attestation = EcologicalProofReferenceAttestation(
        relation_ref="relation:baseline-p-id-test",
        binding=binding,
        parent_proof_ref="proof:local:source-core-preservation",
        identity_contract=contract,
        identity_record=record,
        identity_revocation_snapshot=revocation,
        source_scope_snapshot=scope,
        source_evidence_snapshot=baseline_snapshot,
        schema_version="lcse-ecological-proof-reference-attestation/2",
    )
    assert attestation.validate() == ()
    payload = attestation.body()
    assert payload["schema_version"] == "lcse-ecological-proof-reference-attestation/2"
    assert payload["source_evidence_snapshot"]["snapshot_digest"] == baseline_snapshot.snapshot_digest

    hydrated = _hydrate(EcologicalProofReferenceAttestation, payload)
    assert hydrated.validate() == ()
    assert hydrated.source_scope_snapshot.scope_digest == scope.scope_digest
    assert hydrated.source_evidence_snapshot.snapshot_digest == baseline_snapshot.snapshot_digest


def test_nested_baseline_p_id_attestation_is_independently_replayed_by_worker():
    from datetime import timedelta
    from dataclasses import replace
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from lcse_nextgen.evidence_store import EvidenceStoreSnapshot
    from lcse_nextgen.ecological_proof_reference_attestations import (
        EcologicalProofReferenceAttestation,
    )
    from lcse_nextgen.ecological_relation_replay import EcologicalProofReferenceBinding
    from lcse_nextgen.proof_certificate_v2 import (
        ProofCertificateNodeV2,
        ProofCertificateV2,
        build_p_id_identity_certificate_v2,
        rule_protocol_digest_v2,
    )
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile
    from lcse_nextgen.ps_identity_revocation import (
        Ed25519PSIdentityRevocationSnapshotSigner,
        Ed25519PSIdentityRevocationSnapshotVerifier,
    )
    from test_ps_identity import (
        MemoryIdentityStore, SnapshotPSReductionProjector,
        _evidence_backed_fixture, make_service,
    )

    scope, source_snapshot, resolver, contract, contract_verifier, _contract_signer = (
        _evidence_backed_fixture()
    )
    baseline_snapshot = EvidenceStoreSnapshot(
        claims=source_snapshot.claims,
        records=source_snapshot.records,
        verification_receipts=source_snapshot.verification_receipts,
        snapshot_digest=source_snapshot.snapshot_digest,
        created_at=NOW.isoformat(),
        tenant_ref=source_snapshot.tenant_ref,
        revocation_receipts=source_snapshot.revocation_receipts,
    )
    identity_store = MemoryIdentityStore()
    identity_service, receipt_verifier = make_service(
        projector=SnapshotPSReductionProjector(resolver),
        store=identity_store,
    )
    locked = identity_service.reduce(
        scope, source_snapshot, target_structure_ref="object:a", now=NOW,
    )
    assert locked.locked is True, locked.issues
    record = identity_store.get(locked.receipt_ref)
    assert record is not None and record.validate() == ()
    receipt = record.receipt
    evidence_refs = tuple(record.certificate_payload["evidence_refs"])
    claim = next(
        item for item in baseline_snapshot.claims
        if item.claim_id == "claim:active:a"
    )

    p_id_certificate = build_p_id_identity_certificate_v2(
        proof_ref="proof:p-id:" + receipt.receipt_ref.removeprefix("p-id-receipt-sha256:"),
        identity_proof_ref="proof:p-id:" + receipt.receipt_ref.removeprefix("p-id-receipt-sha256:"),
        scope_digest=receipt.scope_digest,
        claim_ref=claim.claim_id,
        evidence_refs=evidence_refs,
        target_structure_ref=receipt.target_structure_ref,
        identity_contract_ref=receipt.identity_contract_ref,
        receipt_ref=receipt.receipt_ref,
        certificate_ref="ps-certificate-sha256:" + receipt.certificate_digest,
        certificate_digest=receipt.certificate_digest,
        projection_digest=receipt.projection_digest,
        source_evidence_snapshot_digest=receipt.source_evidence_snapshot_digest,
        scope_evidence_snapshot_digest=receipt.scope_evidence_snapshot_digest,
        rule_snapshot_ref=receipt.rule_snapshot_ref,
        rule_snapshot_digest=receipt.rule_snapshot_digest,
        candidate_language_digest=receipt.candidate_language_digest,
        checker_version=receipt.checker_version,
        created_at=NOW.isoformat(),
    )
    p_id_node = p_id_certificate.nodes[0]
    source_root_output = {
        "structure_ref": "structure:source-core:object-a",
        "assignment": {"source_core_preserved": True},
        "effect": "SOURCE_CORE_PRESERVATION_WITNESS",
    }
    source_root = ProofCertificateNodeV2(
        node_ref="proof-node:source-core:object-a",
        rule_ref="rule:source-core:preservation-witness",
        rule_version="1.0.0",
        rule_digest="a" * 64,
        input_node_refs=(p_id_node.node_ref,),
        input_slot_refs=("slot:source-core:p-id",),
        claim_ref=claim.claim_id,
        evidence_refs=evidence_refs,
        assumption_refs=(),
        output_structure=source_root_output,
        output_digest=digest(source_root_output),
    )
    source_nodes = tuple(sorted((p_id_node, source_root), key=lambda item: item.node_ref))
    source_certificate = ProofCertificateV2(
        proof_ref="proof:source-core:object-a",
        scope_digest=scope.to_local_scope().scope_digest,
        root_node_ref=source_root.node_ref,
        nodes=source_nodes,
        evidence_refs=evidence_refs,
        assumption_refs=(),
        created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_v2(source_nodes),
    )
    assert source_certificate.validate() == ()

    revocation_private = Ed25519PrivateKey.generate()
    revocation_id = "ed25519:baseline-p-id-revocation"
    revocation_issuer = "issuer:baseline-p-id-revocation"
    revocation_signer = Ed25519PSIdentityRevocationSnapshotSigner(
        revocation_private, revocation_id, issuer_ref=revocation_issuer,
    )
    revocation_verifier = Ed25519PSIdentityRevocationSnapshotVerifier(
        revocation_private.public_key(), revocation_id,
        issuer_ref=revocation_issuer,
        max_age=timedelta(minutes=5), max_ttl=timedelta(minutes=10),
    )
    revocation = revocation_signer.sign(
        tenant_ref=scope.tenant_ref,
        sequence=1,
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(minutes=2)).isoformat(),
        revoked_receipt_refs=(),
    )

    proof_ref = "proof:p-id:" + receipt.receipt_ref.removeprefix("p-id-receipt-sha256:")
    identity_scope = scope.to_identity_local_scope("object:a")
    binding = EcologicalProofReferenceBinding(
        proof_ref=proof_ref,
        source_kind="P_ID_RECEIPT",
        participant_ref="object:a",
        source_scope_digest=identity_scope.scope_digest,
        source_certificate_digest=receipt.certificate_digest,
        source_contract_ref=contract.contract_ref,
        source_receipt_ref=receipt.receipt_ref,
        certificate_node_ref=p_id_node.node_ref,
        rule_ref="rule:lcse.ecological.proof_reference.p_id",
        rule_version="1.0.0",
        rule_digest="b" * 64,
        expected_output_digest=p_id_node.output_digest,
    )
    attestation = EcologicalProofReferenceAttestation(
        relation_ref="relation:environment-derivation:baseline-test",
        binding=binding,
        parent_proof_ref="proof:source-core:object-a",
        identity_contract=contract,
        identity_record=record,
        identity_revocation_snapshot=revocation,
        source_scope_snapshot=scope,
        source_evidence_snapshot=baseline_snapshot,
        schema_version="lcse-ecological-proof-reference-attestation/2",
    )
    assert attestation.validate() == ()

    parent_binding = SimpleNamespace(
        proof_ref="proof:source-core:object-a",
        source_kind="LOCAL_PROOF_CERTIFICATE",
    )
    parent = SimpleNamespace(
        relation_ref=attestation.relation_ref,
        parent_proof_ref="",
        binding=parent_binding,
        source_scope_snapshot=scope,
        source_certificate=source_certificate,
    )
    bundle = SimpleNamespace(
        ecological_relation_artifacts=(
            SimpleNamespace(relation_ref=attestation.relation_ref),
        ),
        ecological_proof_reference_attestations=(parent, attestation),
    )
    profile = object.__new__(HMACReferenceTrustProfile)
    profile.ps_identity_authorities = {
        (
            receipt.issuer_ref, receipt.verifier_id, receipt.checker_ref,
            contract.issuer_ref, contract.verifier_id,
        ): (receipt_verifier, contract_verifier),
    }
    profile.ps_identity_revocation_authorities = {
        (revocation_issuer, revocation_id): revocation_verifier,
    }
    profile.evidence_verifier = resolver.evidence_verifier
    profile.revocation_verifier = resolver.revocation_verifier

    assert profile._verify_p_id_attestation(bundle, attestation, NOW) is True

    # A baseline evidence payload that no longer matches its content digest
    # must fail before the worker can replay the source P_id certificate.
    tampered_snapshot = replace(
        baseline_snapshot,
        records=tuple(reversed(baseline_snapshot.records)),
    )
    tampered_attestation = replace(
        attestation, source_evidence_snapshot=tampered_snapshot,
    )
    assert profile._verify_p_id_attestation(
        bundle, tampered_attestation, NOW,
    ) is False


def test_thirteen_relation_taxonomy_keeps_three_formalized_and_ten_fail_closed():
    # The taxonomy has thirteen same-rank ecological relations. The separate-rank
    # LOGICAL_ABSOLUTE_DOMAIN placeholder is deliberately not part of this count.
    expected_formalized = {
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        EcologicalRelationKind.BOUNDARY_EXCLUSION,
        EcologicalRelationKind.BINARY_OPPOSITION,
    }
    expected_unformalized = {
        EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        EcologicalRelationKind.NECESSARY_CAUSAL_POSITION_GENERATION,
        EcologicalRelationKind.SET,
        EcologicalRelationKind.CORRESPONDENCE_MAPPING,
        EcologicalRelationKind.ISOMORPHISM,
        EcologicalRelationKind.INTERACTION,
        EcologicalRelationKind.SYMBIOSIS,
        EcologicalRelationKind.FAMILY_STRUCTURE,
        EcologicalRelationKind.PARASITISM_CONTROL,
        EcologicalRelationKind.RECURSIVE_SELF_FEEDBACK,
    }
    ecological_kinds = set(EcologicalRelationKind) - {
        EcologicalRelationKind.LOGICAL_ABSOLUTE_DOMAIN,
    }
    assert len(ecological_kinds) == 13
    assert len(expected_formalized) == 3
    assert len(expected_unformalized) == 10
    assert expected_formalized.isdisjoint(expected_unformalized)
    assert expected_formalized | expected_unformalized == ecological_kinds

    for kind in expected_formalized:
        assert ecological_relation_availability(kind).value == "FORMALIZED"
    for kind in expected_unformalized:
        assert ecological_relation_availability(kind).value == "DECLARED_NOT_FORMALIZED"
        scope, snapshot, constraint, identity_evidence = _relation_fixture(kind)
        result = verify_ecological_relation_semantics(
            constraint=constraint,
            scope_snapshot=scope,
            evidence_snapshot_digest=snapshot.snapshot_digest,
            participant_identity_evidence=identity_evidence,
        )
        assert result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
        assert result.issues == ("ECOLOGICAL_RELATION_KIND_NOT_FORMALIZED",)

    assert ecological_relation_availability(
        EcologicalRelationKind.LOGICAL_ABSOLUTE_DOMAIN
    ).value == "RESERVED_NON_OPERATIONAL"


def test_relation_semantic_judgment_preserves_conflict_as_distinct_from_refutation():
    assert EcologicalRelationSemanticStatus.PROVEN.value == "PROVEN"
    assert EcologicalRelationSemanticStatus.REJECTED.value == "REJECTED"
    assert EcologicalRelationSemanticStatus.CONFLICT.value == "CONFLICT"
    assert EcologicalRelationSemanticStatus.INCONCLUSIVE.value == "INCONCLUSIVE"
    assert EcologicalRelationSemanticStatus.CONFLICT is not EcologicalRelationSemanticStatus.REJECTED


def test_environment_derivation_root_target_binding_supports_multiple_independent_targets():
    from lcse_nextgen.ecological_relation_semantics import (
        _environment_derivation_root_targets_match,
    )

    targets = ("structure:derived-a", "structure:derived-b")
    assert _environment_derivation_root_targets_match(
        {"derived_structure_ids": list(targets)}, targets,
    )
    assert not _environment_derivation_root_targets_match(
        {"derived_structure_id": targets[0]}, targets,
    )
    assert not _environment_derivation_root_targets_match(
        {"derived_structure_ids": list(reversed(targets))}, targets,
    )
    assert not _environment_derivation_root_targets_match(
        {"derived_structure_ids": list(targets), "derived_structure_id": targets[0]},
        targets,
    )
    assert _environment_derivation_root_targets_match(
        {"derived_structure_id": "structure:derived-a"},
        ("structure:derived-a",),
    )
    assert not _environment_derivation_root_targets_match(
        {"derived_structure_id": "structure:derived-a"},
        targets,
    )



def test_environment_denial_witness_distinguishes_conflict_from_unknown():
    common = {
        "source_ref": "object:source",
        "target_ref": "object:derived",
        "parameter_ref": "parameter:environment",
        "boundary_digest": "a" * 64,
        "counterfactual_scope_digest": "b" * 64,
        "counterfactual_evidence_snapshot_digest": "c" * 64,
        "candidate_language_digest": "d" * 64,
        "selected_predicate_refs": ("predicate:source-core",),
        "universe": ("object:source",),
        "denial_evidence_refs": ("evidence:denial",),
    }
    conflict = EcologicalEnvironmentDenialWitnessV1.create(
        **common,
        truth_table=((
            "predicate:source-core",
            (("object:source", FourValue.CONFLICT),),
        ),),
    )
    unknown = EcologicalEnvironmentDenialWitnessV1.create(
        **common,
        truth_table=((
            "predicate:source-core",
            (("object:source", FourValue.UNKNOWN),),
        ),),
    )

    assert "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_CONFLICT" in conflict.validate()
    assert "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_UNKNOWN" in unknown.validate()
    assert "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_NOT_CLOSED" in conflict.validate()
    assert "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_NOT_CLOSED" in unknown.validate()



def test_r01_element_counterfactual_frame_binds_one_element_and_collapsed_relation_scope():
    scope, evidence_snapshot, constraint, identity_evidence = _relation_fixture(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
    )
    participants = tuple(constraint.participant_refs)
    assert participants == ("object:a", "object:b")
    assert "object:b" in {
        item.object_ref for item in scope.object_domain.entries
    }

    semantic_bindings = {
        item.semantic_ref: item for item in scope.semantic_domain.bindings
    }
    semantic_bindings[constraint.relation_ref] = SemanticBinding(
        semantic_ref=constraint.relation_ref,
        kind="RELATION",
        version="v1",
        signature_digest=digest({"relation": constraint.relation_ref}),
    )
    semantic_domain = replace(
        scope.semantic_domain,
        bindings=tuple(sorted(
            semantic_bindings.values(), key=lambda item: item.semantic_ref,
        )),
    )
    frame_scope = replace(
        scope,
        semantic_domain=semantic_domain,
        # Element denial is not target denial: preserve the entire participant
        # object universe and identity targets, removing only the relation edge.
        object_domain=scope.object_domain,
        identity_target_refs=scope.identity_target_refs,
        relation_constraints=(),
    )
    assert frame_scope.validate() == ()

    participant_p_id_proof_refs = tuple(
        "proof:p-id:" + identity_evidence[participant][1].receipt.receipt_ref.removeprefix(
            "p-id-receipt-sha256:"
        )
        for participant in participants
    )
    parameter_boundary_digest = digest({"r01": "counterfactual-parameter-boundary"})
    counterfactual_relation_constraint_basis_digest = (
        ecological_relation_precondition_basis_digest(
            participant_refs=participants,
            participant_p_id_proof_refs=participant_p_id_proof_refs,
            scope_digest=frame_scope.relation_basis_digest,
            evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
            domain_rule_snapshot_digest=dict(frame_scope.parameter_digests)["rule_snapshot"],
            parameter_boundary_digest=parameter_boundary_digest,
        )
    )
    element = EcologicalRelationConstraintElementProofInputV2.create(
        relation_ref=constraint.relation_ref,
        constraint_ref="constraint:r01:element:alpha",
        constraint_rule_ref="rule:lcse.r01.element.alpha",
        constraint_rule_version="1.0.0",
        constraint_rule_digest="f" * 64,
        participant_projection_digests=(
            ("object:a", "a" * 64),
            ("object:b", "b" * 64),
        ),
        source_boundary_bindings=(
            ("object:a", "predicate:a-core"),
            ("object:b", "predicate:b-core"),
        ),
        constraint_proof_ref="proof:r01:element:alpha:derived",
        minimality_proof_ref="proof:r01:element:alpha:denial",
        non_substitution_proof_ref="proof:r01:element:alpha:non-substitution",
        candidate_language_digest="c" * 64,
        counterfactual_scope_digest=frame_scope.scope_digest,
        counterfactual_evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
        counterfactual_object_domain_digest=frame_scope.object_domain.snapshot_digest,
        counterfactual_relation_constraint_basis_digest=counterfactual_relation_constraint_basis_digest,
        remaining_element_refs=(),
        ca_participant_refs=("object:a",),
        p_id_denial_proof_refs=("proof:p-id:r01-element-alpha-denial",),
        substitute_candidate_refs=("constraint:r01:element:beta",),
        p_id_denial_subject_bindings=(
            ("proof:p-id:r01-element-alpha-denial", "object:a"),
        ),
    )
    assert element.validate() == ()

    proof_obligations = tuple(sorted((
        *constraint.proof_obligation_kinds,
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID",
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
    )))
    required_proof_refs = tuple(sorted((
        element.constraint_proof_ref,
        element.minimality_proof_ref,
        element.non_substitution_proof_ref,
        *element.p_id_denial_proof_refs,
    )))
    relation_basis = digest({"r01": "base-relation-basis"})
    assignment_digest = ecological_relation_assignment_digest(
        constraint.relation_kind,
        relation_basis,
        proof_obligations,
        required_proof_refs,
        (element,),
        constraint.environment_parameter_ref,
        constraint.environment_parameter_proof_ref,
        parameter_boundary_digest,
        constraint.environment_parameter_boundary,
    )
    base_constraint = replace(
        constraint,
        relation_constraint_basis_digest=relation_basis,
        proof_target_assignment_digest=assignment_digest,
        proof_obligation_kinds=proof_obligations,
        required_proof_refs=required_proof_refs,
        relation_constraint_element_bindings=(element,),
        parameter_boundary_digest=parameter_boundary_digest,
    )
    base_scope = replace(
        scope, semantic_domain=semantic_domain,
        relation_constraints=(base_constraint,),
    )
    assert base_scope.validate() == ()

    evidence_snapshot = EvidenceStoreSnapshot(
        claims=tuple(evidence_snapshot.claims),
        records=tuple(evidence_snapshot.records),
        verification_receipts=tuple(evidence_snapshot.verification_receipts),
        snapshot_digest=evidence_snapshot.snapshot_digest,
        created_at=NOW.isoformat(),
        tenant_ref=evidence_snapshot.tenant_ref,
        revocation_receipts=tuple(getattr(evidence_snapshot, "revocation_receipts", ())),
    )
    assert evidence_snapshot.validate() == ()

    frame = EcologicalRelationElementCounterfactualFrameV1(
        relation_ref=constraint.relation_ref,
        denied_target_ref="object:a",
        base_scope_digest=base_scope.scope_digest,
        scope_snapshot_ref="open-domain-scope-sha256:" + frame_scope.scope_digest,
        scope_snapshot=frame_scope,
        evidence_snapshot=evidence_snapshot,
        denied_constraint_ref=element.constraint_ref,
        remaining_element_refs=element.remaining_element_refs,
        counterfactual_relation_constraint_basis_digest=(
            element.counterfactual_relation_constraint_basis_digest
        ),
        counterfactual_relation_basis_digest=element.counterfactual_relation_basis_digest,
    )
    assert frame.validate() == ()

    invalid = replace(frame, remaining_element_refs=("constraint:r01:element:beta",))
    assert "ECOLOGICAL_ELEMENT_COUNTERFACTUAL_RELATION_BASIS_DIGEST_MISMATCH" in invalid.validate()
    invalid_shape = replace(frame, remaining_element_refs=("not-a-constraint-ref",))
    assert "ECOLOGICAL_ELEMENT_COUNTERFACTUAL_REMAINING_ELEMENTS_INVALID" in invalid_shape.validate()



def test_ecological_proof_reference_role_subject_binding_is_typed_and_fail_closed():
    from dataclasses import replace
    from lcse_nextgen.ecological_relation_replay import EcologicalProofReferenceBinding

    binding = EcologicalProofReferenceBinding(
        proof_ref="proof:r01:element:established",
        source_kind="LOCAL_PROOF_CERTIFICATE",
        participant_ref="",
        source_scope_digest="1" * 64,
        source_certificate_digest="2" * 64,
        source_contract_ref="proof-target-contract:r01:element",
        source_receipt_ref="",
        certificate_node_ref="proof-node:r01:element:established",
        rule_ref="rule:lcse.ecological.proof_reference.local",
        rule_version="1.0.0",
        rule_digest="3" * 64,
        expected_output_digest="4" * 64,
        semantic_role="R01_RSN_ELEMENT_ESTABLISHMENT",
        subject_ref="constraint:r01:element:alpha",
    )
    assert binding.validate() == ()
    assert binding.body()["semantic_role"] == "R01_RSN_ELEMENT_ESTABLISHMENT"
    assert binding.body()["subject_ref"] == "constraint:r01:element:alpha"
    assert (
        "ECOLOGICAL_PROOF_REFERENCE_ROLE_SUBJECT_INCOMPLETE"
        in replace(binding, subject_ref="").validate()
    )
    assert (
        "ECOLOGICAL_PROOF_REFERENCE_ROLE_SUBJECT_INVALID"
        in replace(binding, semantic_role="R01_UNTRUSTED_ROLE").validate()
    )


def test_r01_element_denial_reads_record_from_canonical_contract_record_pair():
    import json
    from lcse_nextgen.ecological_relation_semantics import (
        _verify_r01_element_denial_source,
    )
    from lcse_nextgen.proof_certificate_v2 import (
        FINITE_RULE_NODE_KIND, P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
    )

    participant = "object:a"
    relation_ref = "relation:r01:identity-pair-regression"
    proof_ref = "proof:r01:element-p-id-denial:object-a"
    source_scope_digest = digest({"scope": "source"})
    source_certificate_digest = "a" * 64
    source_contract_ref = "proof-target-contract:r01-element-denial"
    source_receipt_ref = "p-id-receipt-sha256:" + "b" * 64
    identity_proof_ref = "proof:p-id:" + "b" * 64
    identity_scope_digest = digest({"scope": "identity"})
    identity_certificate_digest = "c" * 64
    identity_contract_ref = "ps-identity-contract-sha256:" + "d" * 64
    candidate_language_digest = "e" * 64
    replay_bundle_digest = digest({"bundle": "replayed"})

    identity_binding = SimpleNamespace(
        proof_ref=identity_proof_ref,
        identity_scope_digest=identity_scope_digest,
        certificate_digest=identity_certificate_digest,
        identity_contract_ref=identity_contract_ref,
        receipt_ref=source_receipt_ref,
        candidate_language_digest=candidate_language_digest,
    )
    selected_predicates = ("predicate:participant-core",)
    identity_record = SimpleNamespace(
        certificate_payload={"selected": selected_predicates},
    )
    # The public contract is first and the independently produced identity
    # record is second, exactly as _participant_extension receives it.
    identity_contract = SimpleNamespace(contract_ref=identity_contract_ref)

    counterfactual_scope_digest = digest({"scope": "counterfactual"})
    counterfactual_evidence_digest = digest({"evidence": "counterfactual"})
    counterfactual_object_domain_digest = digest({"objects": [participant]})
    counterfactual_constraint_basis_digest = digest({"constraint": "denied"})
    counterfactual_relation_basis_digest = digest({"relation": "denied"})
    constraint_ref = "constraint:r01:element:alpha"
    constraint = SimpleNamespace(
        proof_target_assignment_digest=digest({"assignment": "r01"}),
    )
    element = SimpleNamespace(
        constraint_ref=constraint_ref,
        counterfactual_scope_digest=counterfactual_scope_digest,
        counterfactual_evidence_snapshot_digest=counterfactual_evidence_digest,
        counterfactual_object_domain_digest=counterfactual_object_domain_digest,
        counterfactual_relation_constraint_basis_digest=counterfactual_constraint_basis_digest,
        counterfactual_relation_basis_digest=counterfactual_relation_basis_digest,
    )

    contract_payload = json.dumps({
        "target_structure_ref": participant,
        "scope_digest": counterfactual_scope_digest,
        "source_evidence_snapshot_digest": counterfactual_evidence_digest,
        "scope_evidence_snapshot_digest": counterfactual_evidence_digest,
        "object_domain_digest": counterfactual_object_domain_digest,
        "target_extension": [participant],
    }, sort_keys=True, separators=(",", ":"))
    assignment = {
        "source_ref": participant,
        "denied_target_ref": participant,
        "relation_ref": relation_ref,
        "denied_constraint_ref": constraint_ref,
        "counterfactual_scope_digest": counterfactual_scope_digest,
        "counterfactual_evidence_snapshot_digest": counterfactual_evidence_digest,
        "counterfactual_relation_constraint_basis_digest": counterfactual_constraint_basis_digest,
        "counterfactual_relation_basis_digest": counterfactual_relation_basis_digest,
        "source_identity_proof_ref": identity_proof_ref,
        "source_identity_scope_digest": identity_scope_digest,
        "source_identity_certificate_digest": identity_certificate_digest,
        "source_identity_contract_ref": identity_contract_ref,
        "source_identity_receipt_ref": source_receipt_ref,
        "counterfactual_candidate_language_digest": candidate_language_digest,
        "counterfactual_projection_digest": digest({"projection": 1}),
        "counterfactual_selected_predicate_refs_digest": digest(list(selected_predicates)),
        "counterfactual_truth_table_digest": digest({"truth": 1}),
        "denial_evidence_refs_digest": digest(["evidence:denial"]),
        "environment_denial_witness_digest": digest({"environment": "denial"}),
        "witness_digest": digest({"witness": "denial"}),
        "counterfactual_contract_payload": contract_payload,
        "counterfactual_contract_payload_digest": digest(contract_payload),
    }
    root_output = {
        "structure_ref": "structure:" + participant,
        "assignment": assignment,
        "effect": "P_ID_COUNTERFACTUAL_DENIAL_PROVEN",
    }
    root = SimpleNamespace(
        node_ref="proof-node:r01:denial-root",
        node_kind=P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
        rule_ref="rule:r01:denial",
        rule_version="1.0.0",
        rule_digest=digest({"rule": "denial"}),
        input_node_refs=("proof-node:r01:identity-source",),
        input_slot_refs=("slot:p-id-counterfactual-denial:source-identity",),
        output_structure=root_output,
        output_digest=digest(root_output),
    )
    parent_output = {
        "structure_ref": "structure:proof-reference",
        "assignment": {
            "source_kind": "P_ID_RECEIPT",
            "proof_ref": identity_proof_ref,
            "participant_ref": participant,
            "source_certificate_digest": identity_certificate_digest,
            "source_contract_ref": identity_contract_ref,
            "source_receipt_ref": source_receipt_ref,
            "source_scope_digest": identity_scope_digest,
        },
        "effect": "P_ID_IDENTITY_PROVEN",
    }
    parent = SimpleNamespace(
        node_ref="proof-node:r01:identity-source",
        node_kind=FINITE_RULE_NODE_KIND,
        rule_ref="rule:lcse.ecological.proof_reference.p_id",
        output_structure=parent_output,
    )
    certificate = SimpleNamespace(
        root_node_ref=root.node_ref,
        nodes=(parent, root),
        scope_digest=source_scope_digest,
        certificate_digest=source_certificate_digest,
        validate=lambda: (),
    )
    proof = SimpleNamespace(
        proof_ref=proof_ref,
        scope=SimpleNamespace(scope_digest=source_scope_digest),
    )
    source_contract = SimpleNamespace(
        contract_ref=source_contract_ref,
        validate=lambda: (),
        expected_structure_ref=root_output["structure_ref"],
        expected_effect=root_output["effect"],
        expected_assignment_digest=digest(assignment),
        relation_constraint_assignment_digest=constraint.proof_target_assignment_digest,
        required_identity_target_refs=(participant,),
    )
    replay_receipt = SimpleNamespace(
        status="PASS",
        input_bundle_digest=replay_bundle_digest,
        certificate_digest=source_certificate_digest,
    )
    binding = SimpleNamespace(
        proof_ref=proof_ref,
        source_kind="LOCAL_PROOF_CERTIFICATE",
        semantic_role="R01_PARTICIPANT_P_ID_DENIAL",
        subject_ref=participant,
        source_scope_digest=source_scope_digest,
        source_certificate_digest=source_certificate_digest,
        source_contract_ref=source_contract_ref,
        certificate_node_ref=root.node_ref,
        rule_ref=root.rule_ref,
        rule_version=root.rule_version,
        rule_digest=root.rule_digest,
        expected_output_digest=root.output_digest,
    )
    attestation = SimpleNamespace(
        relation_ref=relation_ref,
        parent_proof_ref="",
        binding=binding,
        validate=lambda: (),
        source_certificate=certificate,
        source_proof=proof,
        source_target_contract=source_contract,
        source_revalidation_receipt=replay_receipt,
        source_replay_bundle_digest=replay_bundle_digest,
    )

    verified, issue = _verify_r01_element_denial_source(
        proof_ref=proof_ref,
        participant_ref=participant,
        element=element,
        relation_ref=relation_ref,
        constraint=constraint,
        direct_attestations={proof_ref: attestation},
        verified_proof_refs={proof_ref},
        participant_identity_bindings={participant: identity_binding},
        participant_identity_evidence={
            participant: (identity_contract, identity_record),
        },
    )
    assert (verified, issue) == (True, "")


def test_r01_role_subject_coverage_is_derived_from_typed_element_contract():
    from types import SimpleNamespace
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalProofObligationBinding,
        EcologicalProofReferenceBinding,
        validate_r01_role_subject_bindings,
    )

    element = EcologicalRelationConstraintElementProofInputV2.create(
        relation_ref="relation:r01:role-subject",
        constraint_ref="constraint:r01:role-subject:alpha",
        constraint_rule_ref="rule:lcse.r01.element.alpha",
        constraint_rule_version="1.0.0",
        constraint_rule_digest="1" * 64,
        participant_projection_digests=(
            ("object:a", "2" * 64),
            ("object:b", "3" * 64),
        ),
        source_boundary_bindings=(
            ("object:a", "predicate:exclusive:a"),
            ("object:b", "predicate:exclusive:b"),
        ),
        constraint_proof_ref="proof:r01:element:established",
        minimality_proof_ref="proof:r01:element:denial-collapse",
        non_substitution_proof_ref="proof:r01:element:non-substitution",
        candidate_language_digest="4" * 64,
        counterfactual_scope_digest="5" * 64,
        counterfactual_evidence_snapshot_digest="6" * 64,
        counterfactual_object_domain_digest="7" * 64,
        counterfactual_relation_constraint_basis_digest="8" * 64,
        remaining_element_refs=(),
        ca_participant_refs=("object:a",),
        p_id_denial_proof_refs=("proof:r01:element:p-id-denial:a",),
        substitute_candidate_refs=(),
        p_id_denial_subject_bindings=(
            ("proof:r01:element:p-id-denial:a", "object:a"),
        ),
    )
    assert element.schema_version == "lcse-rsn-element-proof-input/3"
    assert element.validate() == ()
    role_subjects = (
        ("proof:r01:element:established", "R01_RSN_ELEMENT_ESTABLISHMENT", element.constraint_ref),
        ("proof:r01:element:denial-collapse", "R01_RSN_ELEMENT_DENIAL_COLLAPSE", element.constraint_ref),
        ("proof:r01:element:non-substitution", "R01_RSN_ELEMENT_NON_SUBSTITUTION", element.constraint_ref),
        ("proof:r01:element:p-id-denial:a", "R01_PARTICIPANT_P_ID_DENIAL", "object:a"),
        ("proof:r01:participant-independence:a", "R01_PARTICIPANT_IDENTITY_INDEPENDENCE", "object:a"),
        ("proof:r01:participant-independence:b", "R01_PARTICIPANT_IDENTITY_INDEPENDENCE", "object:b"),
        ("proof:r01:scope-binding", "R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING", "scope:r01:role-subject"),
        ("proof:r01:parameter-anchor", "R01_ENVIRONMENT_PARAMETER_ANCHOR", "parameter:r01:environment"),
        ("proof:r01:source-core", "R01_SOURCE_CORE_PRESERVATION", "object:a"),
        ("proof:r01:source-non-alienation", "R01_SOURCE_NON_ALIENATION", "object:a"),
        ("proof:r01:target-independence:a", "R01_TARGET_IDENTITY_INDEPENDENCE", "object:a"),
        ("proof:r01:target-independence:b", "R01_TARGET_IDENTITY_INDEPENDENCE", "object:b"),
        ("proof:r01:target-denial:b", "R01_DERIVED_TARGET_P_ID_DENIAL", "object:b"),
    )
    local_bindings = tuple(
        EcologicalProofReferenceBinding(
            proof_ref=proof_ref,
            source_kind="LOCAL_PROOF_CERTIFICATE",
            participant_ref="",
            source_scope_digest="9" * 64,
            source_certificate_digest="a" * 64,
            source_contract_ref="proof-target-contract:" + proof_ref,
            source_receipt_ref="",
            certificate_node_ref="proof-node:" + proof_ref,
            rule_ref="rule:lcse.ecological.proof_reference.local",
            rule_version="1.0.0",
            rule_digest="b" * 64,
            expected_output_digest="c" * 64,
            semantic_role=role,
            subject_ref=subject,
        )
        for proof_ref, role, subject in role_subjects
    )
    identity_bindings = tuple(
        EcologicalProofReferenceBinding(
            proof_ref="proof:p-id:" + marker * 64,
            source_kind="P_ID_RECEIPT",
            participant_ref=participant_ref,
            source_scope_digest="1" * 64,
            source_certificate_digest="2" * 64,
            source_contract_ref="ps-identity-contract-sha256:" + "3" * 64,
            source_receipt_ref="p-id-receipt-sha256:" + marker * 64,
            certificate_node_ref="proof-node:p-id:" + participant_ref.rsplit(":", 1)[-1],
            rule_ref="rule:lcse.ecological.proof_reference.p_id",
            rule_version="1.0.0",
            rule_digest="4" * 64,
            expected_output_digest="5" * 64,
            semantic_role="PARTICIPANT_P_ID_IDENTITY",
            subject_ref=participant_ref,
        )
        for participant_ref, marker in (("object:a", "a"), ("object:b", "b"))
    )
    bindings = tuple(sorted(
        (*identity_bindings, *local_bindings),
        key=lambda item: item.proof_ref,
    ))
    proof_refs = tuple(sorted(
        item.proof_ref for item in bindings
        if item.source_kind == "LOCAL_PROOF_CERTIFICATE"
    ))
    def obligation(kind, refs):
        return EcologicalProofObligationBinding(
            obligation_kind=kind,
            certificate_node_refs=("proof-node:r01-role-subject:" + kind.lower(),),
            rule_refs=("rule:lcse.r01.obligation." + kind.lower(),),
            rule_versions=("1.0.0",),
            rule_digests=("d" * 64,),
            required_proof_refs=tuple(sorted(refs)),
            expected_effect="ECOLOGICAL_OBLIGATION:" + kind + ":PROVEN",
            expected_output_digests=("e" * 64,),
        )
    obligations = (
        obligation("PARTICIPANT_P_ID_VALID", ()),
        obligation("PARTICIPANT_IDENTITY_INDEPENDENCE", (
            "proof:r01:participant-independence:a",
            "proof:r01:participant-independence:b",
        )),
        obligation("R_SN_DERIVED_FROM_PARTICIPANT_P_ID", (
            "proof:r01:element:established",
        )),
        obligation("SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING", (
            "proof:r01:scope-binding",
        )),
        obligation("RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED", (
            "proof:r01:element:established",
        )),
        obligation("RELATION_CONSTRAINT_ELEMENTS_MINIMAL", (
            "proof:r01:element:denial-collapse",
            "proof:r01:element:p-id-denial:a",
        )),
        obligation("RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE", (
            "proof:r01:element:non-substitution",
        )),
        obligation("ENVIRONMENT_PARAMETER_ANCHORED", (
            "proof:r01:parameter-anchor",
        )),
        obligation("SOURCE_CORE_PRESERVED", ("proof:r01:source-core",)),
        obligation("SOURCE_NON_ALIENATION", ("proof:r01:source-non-alienation",)),
        obligation("TARGETS_INDEPENDENT", (
            "proof:r01:target-independence:a",
            "proof:r01:target-independence:b",
        )),
        obligation("TARGET_DENIAL_COLLAPSES_SOURCE_CORE", ("proof:r01:target-denial:b",)),
    )
    assert validate_r01_role_subject_bindings(
        proof_reference_bindings=bindings,
        obligation_bindings=obligations,
        element_bindings=(element,),
        environment_derivation_binding=SimpleNamespace(
            source_ref="object:a",
            target_refs=("object:b",),
            parameter_ref="parameter:r01:environment",
            denial_witness_bindings=(
                SimpleNamespace(
                    proof_ref="proof:r01:target-denial:b",
                    target_ref="object:b",
                ),
            ),
        ),
        required_proof_refs=proof_refs,
        relation_ref=element.relation_ref,
        scope_id="scope:r01:role-subject",
        participant_refs=("object:a", "object:b"),
    ) == ()
    forged = tuple(
        replace(item, subject_ref="constraint:r01:wrong")
        if item.semantic_role == "R01_RSN_ELEMENT_DENIAL_COLLAPSE" else item
        for item in bindings
    )
    assert "ECOLOGICAL_PROOF_ARTIFACT_RSN_MINIMALITY_ROLE_SUBJECT_MISMATCH" in (
        validate_r01_role_subject_bindings(
            proof_reference_bindings=forged,
            obligation_bindings=obligations,
            element_bindings=(element,),
            environment_derivation_binding=SimpleNamespace(
                source_ref="object:a",
                target_refs=("object:b",),
                parameter_ref="parameter:r01:environment",
                denial_witness_bindings=(
                    SimpleNamespace(
                        proof_ref="proof:r01:target-denial:b",
                        target_ref="object:b",
                    ),
                ),
            ),
            required_proof_refs=proof_refs,
            relation_ref=element.relation_ref,
            scope_id="scope:r01:role-subject",
            participant_refs=("object:a", "object:b"),
        )
    )
    forged_element = replace(
        element,
        p_id_denial_subject_bindings=(
            ("proof:r01:element:p-id-denial:a", "object:b"),
        ),
    )
    assert "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SUBJECT_BINDINGS_INVALID" in (
        forged_element.validate()
    )
    forged_identity = tuple(
        replace(item, subject_ref="object:b")
        if item.source_kind == "P_ID_RECEIPT" and item.participant_ref == "object:a"
        else item
        for item in bindings
    )
    assert "ECOLOGICAL_PROOF_ARTIFACT_PARTICIPANT_IDENTITY_ROLE_SUBJECT_MISMATCH" in (
        validate_r01_role_subject_bindings(
            proof_reference_bindings=forged_identity,
            obligation_bindings=obligations,
            element_bindings=(element,),
            environment_derivation_binding=SimpleNamespace(
                source_ref="object:a",
                target_refs=("object:b",),
                parameter_ref="parameter:r01:environment",
                denial_witness_bindings=(
                    SimpleNamespace(
                        proof_ref="proof:r01:target-denial:b",
                        target_ref="object:b",
                    ),
                ),
            ),
            required_proof_refs=proof_refs,
            relation_ref=element.relation_ref,
            scope_id="scope:r01:role-subject",
            participant_refs=("object:a", "object:b"),
        )
    )





def _r02_source_category_witness_fixture(
    source_ref, source_identity_digest, boundary, core_breakage_ref,
    category_alienation_ref, source_identity_receipt_ref=None,
):
    from lcse_nextgen.relation_semantics import EcologicalSourceCategoryAlienationWitnessV1

    receipt_ref = source_identity_receipt_ref or (
        "p-id-receipt-sha256:" + digest({
            "source_ref": source_ref,
            "source_identity_digest": source_identity_digest,
        })
    )
    source_identity_proof_ref = (
        "proof:p-id:" + receipt_ref.removeprefix("p-id-receipt-sha256:")
    )
    contract_ref = "ps-identity-contract-sha256:" + digest({
        "source_ref": source_ref,
        "boundary_digest": boundary.boundary_digest,
    })
    assignment = {
        "source_identity_proof_ref": source_identity_proof_ref,
        "source_identity_receipt_ref": receipt_ref,
        "source_identity_projection_digest": source_identity_digest,
        "counterfactual_selected_predicate_refs_digest": digest((
            "predicate:r02:source-core",
            "predicate:r02:source-support",
        )),
        "denied_constraint_ref": "constraint:p-id-core:" + digest({
            "source_ref": source_ref,
        }),
        "denied_core_predicate_ref": "predicate:r02:source-core",
        "counterfactual_contract_ref": contract_ref,
        "counterfactual_contract_payload_digest": digest({
            "contract_ref": contract_ref,
            "signature": "semantic-fixture-signature",
        }),
        "counterfactual_scope_digest": digest({
            "schema": "r02-fixture-counterfactual-scope/1",
            "source_ref": source_ref,
        }),
        "counterfactual_evidence_snapshot_digest":
            boundary.expanded_evidence_snapshot_digest,
        "counterfactual_projection_digest": digest({
            "schema": "r02-fixture-counterfactual-projection/1",
            "source_ref": source_ref,
        }),
        "counterfactual_truth_table_digest": digest({
            "schema": "r02-fixture-counterfactual-truth-table/1",
            "source_ref": source_ref,
        }),
        "denial_evidence_refs_digest": digest((
            "evidence:r02:source-core-denial",
        )),
        "environment_parameter_boundary_digest": boundary.boundary_digest,
    }
    denial_output = {
        "structure_ref": "structure:" + source_ref,
        "assignment": assignment,
        "effect": "P_ID_COUNTERFACTUAL_DENIAL_PROVEN",
    }
    witness = EcologicalSourceCategoryAlienationWitnessV1.create(
        source_ref=source_ref,
        logic_layer_ref=boundary.logic_layer_ref,
        source_identity_before_digest=source_identity_digest,
        source_identity_receipt_ref=receipt_ref,
        source_core_predicate_refs_digest=
            assignment["counterfactual_selected_predicate_refs_digest"],
        denied_constraint_ref=assignment["denied_constraint_ref"],
        denied_core_predicate_ref=assignment["denied_core_predicate_ref"],
        counterfactual_contract_ref=contract_ref,
        counterfactual_contract_payload_digest=
            assignment["counterfactual_contract_payload_digest"],
        counterfactual_scope_digest=assignment["counterfactual_scope_digest"],
        counterfactual_evidence_snapshot_digest=
            assignment["counterfactual_evidence_snapshot_digest"],
        counterfactual_projection_digest=assignment["counterfactual_projection_digest"],
        counterfactual_truth_table_digest=assignment["counterfactual_truth_table_digest"],
        denial_evidence_refs_digest=assignment["denial_evidence_refs_digest"],
        environment_parameter_boundary_digest=boundary.boundary_digest,
        source_core_breakage_proof_ref=core_breakage_ref,
        source_core_denial_node_output_digest=digest(denial_output),
        source_category_alienation_proof_ref=category_alienation_ref,
    )
    return witness, denial_output, receipt_ref


def _r02_source_transition_result(
    source_ref, source_identity_digest, boundary, core_breakage_ref,
    category_alienation_ref, source_identity_receipt_ref=None,
):
    witness, denial_output, _receipt_ref = _r02_source_category_witness_fixture(
        source_ref, source_identity_digest, boundary, core_breakage_ref,
        category_alienation_ref, source_identity_receipt_ref,
    )
    return EcologicalEnvironmentEvolutionSourceTransitionResultV1(
        source_ref=source_ref,
        source_identity_before_digest=source_identity_digest,
        source_core_before_digest=source_identity_digest,
        source_core_after_digest=digest({
            "schema": "lcse-r02-source-core-after/1",
            "source_ref": source_ref,
            "counterfactual_projection_digest":
                denial_output["assignment"]["counterfactual_projection_digest"],
            "denied_core_predicate_ref":
                denial_output["assignment"]["denied_core_predicate_ref"],
        }),
        source_category_before_ref=witness.source_category_before_ref,
        source_category_after_ref=witness.source_category_after_ref,
        source_core_breakage_witness_digest=digest({
            "schema": "lcse-r02-source-core-breakage-witness/1",
            "source_ref": source_ref,
            "denial_node_output_digest": witness.source_core_denial_node_output_digest,
            "environment_parameter_boundary_digest": boundary.boundary_digest,
        }),
        source_category_transition_witness_digest=witness.content_digest,
        logic_layer_ref=boundary.logic_layer_ref,
        source_core_breakage_proof_ref=core_breakage_ref,
        source_category_alienation_proof_ref=category_alienation_ref,
    )


def test_r02_source_transition_result_separates_core_breakage_from_category_alienation():
    source_digest = "a" * 64
    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref="parameter:r02:typed-transition",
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
        limiting_standard_ref="standard:finite",
        application_range_ref="range:local",
        time_window_ref="time:transition",
        rank_ref="rank:structural",
    )
    result = _r02_source_transition_result(
        "object:a", source_digest, boundary,
        "proof:r02:core-breakage", "proof:r02:category-alienation",
    )
    assert result.validate() == ()
    assert result.core_breakage_fact_digest != result.category_alienation_fact_digest
    assert "ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_CORE_NOT_BROKEN" in replace(
        result, source_core_after_digest=source_digest,
    ).validate()
    assert "ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_CATEGORY_NOT_ALIENATED" in replace(
        result, source_category_after_ref=result.source_category_before_ref,
    ).validate()
    assert "ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_PROOF_ROLE_COLLISION" in replace(
        result, source_category_alienation_proof_ref=result.source_core_breakage_proof_ref,
    ).validate()
    assert "ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_WITNESS_ROLE_COLLISION" in replace(
        result,
        source_category_transition_witness_digest=result.source_core_breakage_witness_digest,
    ).validate()

def test_r02_source_category_witness_is_derived_from_the_gamma1_core_denial():
    from lcse_nextgen.relation_semantics import EcologicalSourceCategoryAlienationWitnessV1

    values = {
        "source_ref": "object:a",
        "logic_layer_ref": "logic-layer:r02",
        "source_identity_before_digest": "1" * 64,
        "source_identity_receipt_ref": "p-id-receipt-sha256:" + "2" * 64,
        "source_core_predicate_refs_digest": "3" * 64,
        "denied_constraint_ref": "constraint:p-id-core:source",
        "denied_core_predicate_ref": "predicate:source:core",
        "counterfactual_contract_ref": "ps-identity-contract-sha256:" + "4" * 64,
        "counterfactual_contract_payload_digest": "5" * 64,
        "counterfactual_scope_digest": "6" * 64,
        "counterfactual_evidence_snapshot_digest": "7" * 64,
        "counterfactual_projection_digest": "8" * 64,
        "counterfactual_truth_table_digest": "9" * 64,
        "denial_evidence_refs_digest": "a" * 64,
        "environment_parameter_boundary_digest": "b" * 64,
        "source_core_breakage_proof_ref": "proof:r02:source-core-breakage",
        "source_core_denial_node_output_digest": "c" * 64,
        "source_category_alienation_proof_ref": "proof:r02:source-category-alienation",
    }
    witness = EcologicalSourceCategoryAlienationWitnessV1.create(**values)
    assert witness.validate() == ()
    assert witness.source_category_before_ref.startswith("category:ps-core:")
    assert witness.source_category_after_ref.startswith("category:alienated:")
    assert witness.source_category_before_ref != witness.source_category_after_ref
    assert EcologicalSourceCategoryAlienationWitnessV1.from_body(witness.body()) == witness
    forged = replace(witness, denied_core_predicate_ref="predicate:unrelated")
    assert "ECOLOGICAL_R02_SOURCE_CATEGORY_WITNESS_CATEGORY_DERIVATION_MISMATCH" in (
        forged.validate()
    )


def test_r02_environment_evolution_transition_frame_is_typed_and_exactly_participant_bound():
    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref="parameter:environment:load",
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
        logic_layer_ref="logic-layer:distributed-system",
        precision_ref="precision:exact",
        limiting_standard_ref="standard:finite-model",
        application_range_ref="range:cluster",
        time_window_ref="time-window:transition",
        rank_ref="rank:structural",
    )
    frame = EcologicalEnvironmentEvolutionTransitionFrameV2(
        source_ref="structure:sync-communication",
        successor_refs=("structure:async-stream", "structure:partitioned-stream"),
        environment_parameter_boundary=boundary,
        source_identity_before_digest="b" * 64,
        source_transition_result_digest="c" * 64,
        transition_order_digest="d" * 64,
        successor_identity_projection_digests=(
            ("structure:async-stream", "e" * 64),
            ("structure:partitioned-stream", "f" * 64),
        ),
        transition_order_proof_ref="proof:r02:transition-order",
        successor_proof_bindings=(
            EcologicalEnvironmentEvolutionSuccessorProofBindingV1(
                "structure:async-stream", "proof:r02:async:no-inheritance",
                "proof:r02:async:necessity",
            ),
            EcologicalEnvironmentEvolutionSuccessorProofBindingV1(
                "structure:partitioned-stream", "proof:r02:partitioned:no-inheritance",
                "proof:r02:partitioned:necessity",
            ),
        ),
    )
    participants = (
        "structure:async-stream",
        "structure:partitioned-stream",
        "structure:sync-communication",
    )
    assert frame.validate(participants) == ()
    assert "ECOLOGICAL_R02_TRANSITION_FRAME_PROOF_REF_COLLISION" in replace(
        frame, transition_order_proof_ref=frame.successor_proof_bindings[0].identity_noninheritance_proof_ref,
    ).validate(participants)
    assert "ECOLOGICAL_R02_TRANSITION_FRAME_SCHEMA_UNSUPPORTED" in replace(
        frame, schema_version="lcse-r02-environment-evolution-frame/1",
    ).validate(participants)
    assert "ECOLOGICAL_R02_TRANSITION_FRAME_SUCCESSOR_PROOF_BINDINGS_INVALID" in replace(
        frame, successor_proof_bindings=(),
    ).validate(participants)
    assert "ECOLOGICAL_R02_TRANSITION_FRAME_PARTICIPANT_COVERAGE_INVALID" in frame.validate(
        ("structure:sync-communication", "structure:async-stream")
    )
    assert "ECOLOGICAL_R02_TRANSITION_FRAME_SUCCESSOR_IDENTITY_COVERAGE_INVALID" in replace(
        frame,
        successor_identity_projection_digests=frame.successor_identity_projection_digests[:1],
    ).validate(participants)



def test_r02_semantic_dispatch_remains_fail_closed_without_schema9_artifact():
    scope, snapshot, base_constraint, identity_evidence = _relation_fixture(
        EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
    )
    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref="parameter:r02-semantic-dispatch",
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
        limiting_standard_ref="standard:finite",
        application_range_ref="range:local",
        time_window_ref="time-window:transition",
        rank_ref="rank:structural",
    )
    frame = EcologicalEnvironmentEvolutionTransitionFrameV2(
        source_ref="object:a",
        successor_refs=("object:b",),
        environment_parameter_boundary=boundary,
        source_identity_before_digest="b" * 64,
        source_transition_result_digest="c" * 64,
        transition_order_digest="d" * 64,
        successor_identity_projection_digests=(("object:b", "e" * 64),),
        transition_order_proof_ref="proof:r02:transition-order",
        successor_proof_bindings=(
            EcologicalEnvironmentEvolutionSuccessorProofBindingV1(
                "object:b", "proof:r02:no-inheritance", "proof:r02:necessity",
            ),
        ),
    )
    proof_refs = tuple(sorted((
        *base_constraint.required_proof_refs,
        "proof:r02:environment-parameter",
    )))
    constraint = replace(
        base_constraint,
        required_proof_refs=proof_refs,
        environment_parameter_ref=boundary.parameter_ref,
        environment_parameter_proof_ref="proof:r02:environment-parameter",
        parameter_boundary_digest=boundary.boundary_digest,
        environment_parameter_boundary=boundary,
        environment_evolution_transition_frame=frame,
    )
    result = verify_ecological_relation_semantics(
        constraint=constraint,
        scope_snapshot=scope,
        evidence_snapshot_digest=snapshot.snapshot_digest,
        participant_identity_evidence=identity_evidence,
        allow_unformalized_candidate=True,
    )
    assert result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert result.issues == ("ECOLOGICAL_R02_SCHEMA9_ARTIFACT_INCOMPLETE",)



def test_r02_semantic_evaluator_proves_typed_manifest_from_gamma0_and_gamma1_p_id():
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalParticipantIdentityProofBinding,
        EcologicalRelationObligationWitnessEntryV1,
        EcologicalRelationObligationWitnessManifestV2,
        EcologicalRelationSemanticBindingV1,
    )
    from lcse_nextgen.ecological_relation_semantics import verify_ecological_relation_semantics

    (
        relation_ref, parameter_ref, baseline_scope, expanded_scope,
        evidence_snapshot, contracts, records,
        baseline_value_digest, expanded_value_digest,
        _resolver, _store, _contract_verifier, _receipt_verifier,
    ) = _r02_temporal_identity_fixture()
    participants = ("object:a", "object:b")
    source_ref, successor_ref = participants
    kind = EcologicalRelationKind.ENVIRONMENT_EVOLUTION
    rule_digest = dict(expanded_scope.parameter_digests)["rule_snapshot"]

    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref=parameter_ref,
        baseline_value_digest=baseline_value_digest,
        expanded_value_digest=expanded_value_digest,
        baseline_scope_basis_digest=baseline_scope.relation_basis_digest,
        expanded_scope_basis_digest=expanded_scope.relation_basis_digest,
        baseline_object_domain_digest=baseline_scope.object_domain.snapshot_digest,
        expanded_object_domain_digest=expanded_scope.object_domain.snapshot_digest,
        baseline_evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
        expanded_evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
        baseline_rule_snapshot_digest=dict(baseline_scope.parameter_digests)["rule_snapshot"],
        expanded_rule_snapshot_digest=rule_digest,
        logic_layer_ref=expanded_scope.logic_layer_ref,
        precision_ref=expanded_scope.semantic_domain.precision_ref,
        limiting_standard_ref=expanded_scope.limiting_standard_ref,
        application_range_ref=expanded_scope.application_range_ref,
        time_window_ref=expanded_scope.time_window_ref,
        rank_ref=expanded_scope.rank_ref,
    )
    refs = {
        "identity_independence_a": "proof:r02:identity-independence:object-a",
        "identity_independence_b": "proof:r02:identity-independence:object-b",
        "element_establishment": "proof:r02:rsn:element-establishment",
        "element_denial": "proof:r02:rsn:element-denial",
        "participant_denial": "proof:r02:p-id-denial:object-a",
        "element_non_substitution": "proof:r02:rsn:element-non-substitution",
        "scope_binding": "proof:r02:scope-binding",
        "parameter": "proof:r02:environment-parameter",
        "source_breakage": "proof:r02:source-core-breakage",
        "source_alienation": "proof:r02:source-categorical-alienation",
        "transition_order": "proof:r02:transition-order",
        "target_noninheritance": "proof:r02:target-noninheritance:object-b",
        "transition_necessity": "proof:r02:transition-necessity:object-b",
    }
    source_proof_ref = records[source_ref].receipt.receipt_ref.replace(
        "p-id-receipt-sha256:", "proof:p-id:",
    )
    successor_proof_ref = records[successor_ref].receipt.receipt_ref.replace(
        "p-id-receipt-sha256:", "proof:p-id:",
    )
    identity_bindings = tuple(
        EcologicalParticipantIdentityProofBinding(
            participant_ref=participant,
            proof_ref=record.receipt.receipt_ref.replace(
                "p-id-receipt-sha256:", "proof:p-id:",
            ),
            receipt_ref=record.receipt.receipt_ref,
            identity_contract_ref=contracts[participant].contract_ref,
            identity_scope_digest=(
                baseline_scope if participant == source_ref else expanded_scope
            ).to_identity_local_scope(participant).scope_digest,
            certificate_digest=record.receipt.certificate_digest,
            checker_version=record.receipt.checker_version,
            candidate_language_digest=record.receipt.candidate_language_digest,
            candidate_language_complete="true",
        )
        for participant, record in (
            (source_ref, records[source_ref]),
            (successor_ref, records[successor_ref]),
        )
    )
    source_transition_result = _r02_source_transition_result(
        source_ref, records[source_ref].projection_digest, boundary,
        refs["source_breakage"], refs["source_alienation"],
        source_identity_receipt_ref=records[source_ref].receipt.receipt_ref,
    )
    category_witness, category_denial_output, category_source_receipt_ref = (
        _r02_source_category_witness_fixture(
            source_ref, records[source_ref].projection_digest, boundary,
            refs["source_breakage"], refs["source_alienation"],
            records[source_ref].receipt.receipt_ref,
        )
    )
    frame = EcologicalEnvironmentEvolutionTransitionFrameV3(
        source_ref=source_ref,
        successor_refs=(successor_ref,),
        environment_parameter_boundary=boundary,
        source_identity_before_digest=records[source_ref].projection_digest,
        source_transition_result=source_transition_result,
        transition_order_digest=digest({
            "source_ref": source_ref,
            "successor_refs": (successor_ref,),
            "order": "gamma0-before-gamma1",
        }),
        successor_identity_projection_digests=(
            (successor_ref, records[successor_ref].projection_digest),
        ),
        transition_order_proof_ref=refs["transition_order"],
        successor_proof_bindings=(
            EcologicalEnvironmentEvolutionSuccessorProofBindingV1(
                successor_ref=successor_ref,
                identity_noninheritance_proof_ref=refs["target_noninheritance"],
                transition_necessity_proof_ref=refs["transition_necessity"],
            ),
        ),
    )
    assert frame.validate(participants) == ()
    semantic_binding = EcologicalRelationSemanticBindingV1(
        relation_kind=kind,
        variant_schema="lcse-r02-environment-evolution-frame/3",
        environment_evolution_frame=frame,
    )
    assert semantic_binding.validate(participants) == ()

    element = EcologicalRelationConstraintElementProofInputV2.create(
        relation_ref=relation_ref,
        constraint_ref="constraint:r02:element:alpha",
        constraint_rule_ref="rule:lcse.r02.rsn.alpha",
        constraint_rule_version="1.0.0",
        constraint_rule_digest=digest({"rule": "r02-rsn-alpha"}),
        participant_projection_digests=(
            (source_ref, records[source_ref].projection_digest),
            (successor_ref, records[successor_ref].projection_digest),
        ),
        source_boundary_bindings=(
            (source_ref, "predicate:r02:source-boundary"),
            (successor_ref, "predicate:r02:successor-boundary"),
        ),
        constraint_proof_ref=refs["element_establishment"],
        minimality_proof_ref=refs["element_denial"],
        non_substitution_proof_ref=refs["element_non_substitution"],
        candidate_language_digest=records[successor_ref].receipt.candidate_language_digest,
        counterfactual_scope_digest=digest({"counterfactual_scope": relation_ref}),
        counterfactual_evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
        counterfactual_object_domain_digest=expanded_scope.object_domain.snapshot_digest,
        counterfactual_relation_constraint_basis_digest=digest({
            "counterfactual_relation": relation_ref,
        }),
        remaining_element_refs=(),
        ca_participant_refs=(source_ref,),
        p_id_denial_proof_refs=(refs["participant_denial"],),
        substitute_candidate_refs=(),
        p_id_denial_subject_bindings=((refs["participant_denial"], source_ref),),
    )
    assert element.validate() == ()

    obligation_kinds = ecological_relation_proof_obligation_kinds(kind)
    local_refs = tuple(sorted(refs.values()))
    basis_digest = ecological_relation_precondition_basis_digest(
        participant_refs=participants,
        participant_p_id_proof_refs=tuple(sorted((
            source_proof_ref, successor_proof_ref,
        ))),
        scope_digest=expanded_scope.relation_basis_digest,
        evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
        domain_rule_snapshot_digest=rule_digest,
        parameter_boundary_digest=boundary.boundary_digest,
    )
    assignment_digest = ecological_relation_assignment_digest(
        kind, basis_digest, obligation_kinds, local_refs, (element,),
        environment_parameter_ref=parameter_ref,
        environment_parameter_proof_ref=refs["parameter"],
        parameter_boundary_digest=boundary.boundary_digest,
        environment_parameter_boundary=boundary,
        environment_evolution_transition_frame=frame,
    )
    constraint = EcologicalRelationConstraint(
        constraint_ref="constraint:" + relation_ref,
        relation_ref=relation_ref,
        relation_kind=kind,
        participant_refs=participants,
        relation_constraint_basis_digest=basis_digest,
        proof_target_assignment_digest=assignment_digest,
        proof_target_contract_ref="proof-target-contract:" + relation_ref,
        proof_obligation_kinds=obligation_kinds,
        required_proof_refs=local_refs,
        relation_constraint_element_bindings=(element,),
        environment_parameter_ref=parameter_ref,
        environment_parameter_proof_ref=refs["parameter"],
        parameter_boundary_digest=boundary.boundary_digest,
        environment_parameter_boundary=boundary,
        environment_evolution_transition_frame=frame,
    )

    obligation_refs = {
        "PARTICIPANT_P_ID_VALID": (),
        "PARTICIPANT_IDENTITY_INDEPENDENCE": (
            refs["identity_independence_a"], refs["identity_independence_b"],
        ),
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": (refs["element_establishment"],),
        "SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING": (refs["scope_binding"],),
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": (refs["element_establishment"],),
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": (
            refs["element_denial"], refs["participant_denial"],
        ),
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": (
            refs["element_non_substitution"],
        ),
        "ENVIRONMENT_PARAMETER_ANCHORED": (refs["parameter"],),
        "SOURCE_CORE_BREAKAGE": (refs["source_breakage"],),
        "SOURCE_CATEGORICAL_ALIENATION": (refs["source_alienation"],),
        "TARGET_IDENTITY_NONINHERITANCE": (refs["target_noninheritance"],),
        "TRANSITION_NECESSITY": (refs["transition_necessity"],),
        "TRANSITION_ORDERED": (refs["transition_order"],),
        "EVOLUTION_DENIAL_COLLAPSES_SOURCE_AND_TARGET_IDENTITY": (
            refs["element_denial"], refs["participant_denial"],
        ),
    }
    obligation_bindings = tuple(
        SimpleNamespace(
            obligation_kind=obligation_kind,
            required_proof_refs=tuple(sorted(obligation_refs[obligation_kind])),
            validate=lambda: (),
        )
        for obligation_kind in obligation_kinds
    )

    element_by_ref = {element.constraint_ref: element}
    projection_by_ref = {
        source_ref: records[source_ref].projection_digest,
        successor_ref: records[successor_ref].projection_digest,
    }
    expected_subjects = {
        "PARTICIPANT_P_ID_VALID": participants,
        "PARTICIPANT_IDENTITY_INDEPENDENCE": participants,
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": (relation_ref,),
        "SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING": (relation_ref,),
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": (element.constraint_ref,),
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": (element.constraint_ref,),
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": (element.constraint_ref,),
        "ENVIRONMENT_PARAMETER_ANCHORED": (parameter_ref,),
        "SOURCE_CORE_BREAKAGE": (source_ref,),
        "SOURCE_CATEGORICAL_ALIENATION": (source_ref,),
        "TARGET_IDENTITY_NONINHERITANCE": (successor_ref,),
        "TRANSITION_NECESSITY": (successor_ref,),
        "TRANSITION_ORDERED": (relation_ref,),
        "EVOLUTION_DENIAL_COLLAPSES_SOURCE_AND_TARGET_IDENTITY": (element.constraint_ref,),
    }
    entries = []
    for obligation_kind, subjects in expected_subjects.items():
        for subject_ref in subjects:
            facts = {"frame_digest": frame.content_digest}
            if obligation_kind in {"PARTICIPANT_P_ID_VALID", "PARTICIPANT_IDENTITY_INDEPENDENCE"}:
                facts["identity_projection_digest"] = projection_by_ref[subject_ref]
            elif obligation_kind == "R_SN_DERIVED_FROM_PARTICIPANT_P_ID":
                facts["participant_projection_digests_digest"] = digest(tuple(
                    (ref, projection_by_ref[ref]) for ref in participants
                ))
            elif obligation_kind == "SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING":
                facts.update({
                    "baseline_scope_basis_digest": boundary.baseline_scope_basis_digest,
                    "expanded_scope_basis_digest": boundary.expanded_scope_basis_digest,
                    "baseline_evidence_snapshot_digest": boundary.baseline_evidence_snapshot_digest,
                    "expanded_evidence_snapshot_digest": boundary.expanded_evidence_snapshot_digest,
                    "baseline_rule_snapshot_digest": boundary.baseline_rule_snapshot_digest,
                    "expanded_rule_snapshot_digest": boundary.expanded_rule_snapshot_digest,
                })
            elif obligation_kind == "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED":
                facts.update({
                    "element_binding_digest": digest(element.body()),
                    "source_boundary_digest": element.source_boundary_digest,
                    "inter_structure_boundary_digest": element.inter_structure_boundary_digest,
                })
            elif obligation_kind == "RELATION_CONSTRAINT_ELEMENTS_MINIMAL":
                facts.update({
                    "element_binding_digest": digest(element.body()),
                    "denial_witness_digest": element.denial_witness_digest,
                    "counterfactual_relation_basis_digest": element.counterfactual_relation_basis_digest,
                })
            elif obligation_kind == "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE":
                facts.update({
                    "element_binding_digest": digest(element.body()),
                    "candidate_coverage_digest": element.candidate_coverage_digest,
                    "non_substitution_witness_digest": element.non_substitution_witness_digest,
                })
            elif obligation_kind == "ENVIRONMENT_PARAMETER_ANCHORED":
                facts["parameter_proof_ref"] = refs["parameter"]
            elif obligation_kind == "SOURCE_CORE_BREAKAGE":
                transition = frame.source_transition_result
                facts.update({
                    "source_identity_before_digest": records[source_ref].projection_digest,
                    "source_transition_result_digest": frame.source_transition_result_digest,
                    "source_core_before_digest": transition.source_core_before_digest,
                    "source_core_after_digest": transition.source_core_after_digest,
                    "source_core_breakage_witness_digest": transition.source_core_breakage_witness_digest,
                    "source_core_breakage_fact_digest": transition.core_breakage_fact_digest,
                    "transition_order_digest": frame.transition_order_digest,
                })
            elif obligation_kind == "SOURCE_CATEGORICAL_ALIENATION":
                transition = frame.source_transition_result
                import json
                facts.update({
                    "source_identity_before_digest": records[source_ref].projection_digest,
                    "source_transition_result_digest": frame.source_transition_result_digest,
                    "source_category_before_ref": transition.source_category_before_ref,
                    "source_category_after_ref": transition.source_category_after_ref,
                    "source_category_transition_witness_digest": transition.source_category_transition_witness_digest,
                    "source_category_witness_json": json.dumps(
                        category_witness.body(), sort_keys=True, separators=(",", ":"),
                        ensure_ascii=False,
                    ),
                    "source_category_witness_digest": category_witness.content_digest,
                    "source_category_alienation_fact_digest": transition.category_alienation_fact_digest,
                    "transition_order_digest": frame.transition_order_digest,
                })
            elif obligation_kind == "TARGET_IDENTITY_NONINHERITANCE":
                facts.update({
                    "source_identity_before_digest": records[source_ref].projection_digest,
                    "successor_identity_projection_digest": records[successor_ref].projection_digest,
                    "noninheritance_proof_ref": refs["target_noninheritance"],
                })
            elif obligation_kind == "TRANSITION_NECESSITY":
                facts.update({
                    "successor_identity_projection_digest": records[successor_ref].projection_digest,
                    "transition_order_digest": frame.transition_order_digest,
                    "necessity_proof_ref": refs["transition_necessity"],
                })
            elif obligation_kind == "TRANSITION_ORDERED":
                facts.update({
                    "transition_order_digest": frame.transition_order_digest,
                    "transition_order_proof_ref": refs["transition_order"],
                    "baseline_scope_basis_digest": boundary.baseline_scope_basis_digest,
                    "expanded_scope_basis_digest": boundary.expanded_scope_basis_digest,
                })
            elif obligation_kind == "EVOLUTION_DENIAL_COLLAPSES_SOURCE_AND_TARGET_IDENTITY":
                facts.update({
                    "element_binding_digest": digest(element.body()),
                    "denial_witness_digest": element.denial_witness_digest,
                    "counterfactual_relation_basis_digest": element.counterfactual_relation_basis_digest,
                    "ca_participant_refs_digest": digest(element.ca_participant_refs),
                    "p_id_denial_proof_refs_digest": digest(element.p_id_denial_proof_refs),
                    "relation_collapse_digest": digest({
                        "schema": "lcse-r02-element-relation-collapse/1",
                        "relation_ref": relation_ref,
                        "element_ref": element.constraint_ref,
                        "counterfactual_relation_basis_digest": element.counterfactual_relation_basis_digest,
                        "proof_target_assignment_digest": assignment_digest,
                        "effect": "RELATION_COLLAPSED",
                    }),
                })
            entries.append(EcologicalRelationObligationWitnessEntryV1(
                obligation_kind=obligation_kind,
                subject_ref=subject_ref,
                facts=tuple(sorted(facts.items())),
            ))
    manifest = EcologicalRelationObligationWitnessManifestV2(
        relation_ref=relation_ref,
        relation_kind=kind,
        scope_basis_digest=expanded_scope.relation_basis_digest,
        evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
        rule_snapshot_digest=rule_digest,
        relation_constraint_basis_digest=basis_digest,
        parameter_boundary_digest=boundary.boundary_digest,
        proof_target_assignment_digest=assignment_digest,
        semantic_binding_digest=semantic_binding.content_digest,
        participant_refs=participants,
        element_refs=(element.constraint_ref,),
        entries=tuple(sorted(entries, key=lambda item: (item.obligation_kind, item.subject_ref))),
    )
    assert manifest.validate() == ()

    def proof_binding(proof_ref, semantic_role, subject_ref, semantic_fact_digest=""):
        return SimpleNamespace(
            proof_ref=proof_ref,
            semantic_role=semantic_role,
            subject_ref=subject_ref,
            semantic_fact_digest=semantic_fact_digest or digest({
                "proof_ref": proof_ref, "subject_ref": subject_ref,
            }),
        )

    other_projection_digests_a = ((successor_ref, records[successor_ref].projection_digest),)
    other_projection_digests_b = ((source_ref, records[source_ref].projection_digest),)
    independence_fact_a = digest({
        "schema": "lcse-r02-participant-identity-independence-fact/1",
        "participant_ref": source_ref,
        "participant_projection_digest": records[source_ref].projection_digest,
        "other_participant_projection_digests": other_projection_digests_a,
        "relation_constraint_basis_digest": basis_digest,
    })
    independence_fact_b = digest({
        "schema": "lcse-r02-participant-identity-independence-fact/1",
        "participant_ref": successor_ref,
        "participant_projection_digest": records[successor_ref].projection_digest,
        "other_participant_projection_digests": other_projection_digests_b,
        "relation_constraint_basis_digest": basis_digest,
    })
    scope_binding_fact = digest({
        "schema": "lcse-r02-scope-evidence-rule-parameter-binding-fact/1",
        "scope_id": expanded_scope.scope_id,
        "scope_basis_digest": expanded_scope.relation_basis_digest,
        "evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
        "rule_snapshot_digest": dict(expanded_scope.parameter_digests)["rule_snapshot"],
        "parameter_boundary_digest": boundary.boundary_digest,
    })
    participant_denial_fact = digest({
        "schema": "lcse-r02-participant-p-id-denial-fact/1",
        "relation_ref": relation_ref,
        "element_ref": element.constraint_ref,
        "participant_ref": source_ref,
        "denial_witness_digest": element.denial_witness_digest,
        "counterfactual_scope_digest": element.counterfactual_scope_digest,
        "counterfactual_evidence_snapshot_digest": element.counterfactual_evidence_snapshot_digest,
        "counterfactual_object_domain_digest": element.counterfactual_object_domain_digest,
        "counterfactual_relation_basis_digest": element.counterfactual_relation_basis_digest,
        "effect": "PARTICIPANT_IDENTITY_COLLAPSED",
    })
    successor_binding = frame.successor_proof_bindings[0]
    noninheritance_fact = digest({
        "schema": "lcse-r02-target-identity-noninheritance-fact/1",
        "source_identity_before_digest": records[source_ref].projection_digest,
        "successor_ref": successor_ref,
        "successor_identity_projection_digest": records[successor_ref].projection_digest,
        "noninheritance_proof_ref": successor_binding.identity_noninheritance_proof_ref,
    })
    necessity_fact = digest({
        "schema": "lcse-r02-transition-necessity-fact/1",
        "successor_ref": successor_ref,
        "successor_identity_projection_digest": records[successor_ref].projection_digest,
        "transition_order_digest": frame.transition_order_digest,
        "necessity_proof_ref": successor_binding.transition_necessity_proof_ref,
    })
    proof_bindings = [
        proof_binding(source_proof_ref, "PARTICIPANT_P_ID_IDENTITY", source_ref,
                      records[source_ref].projection_digest),
        proof_binding(successor_proof_ref, "PARTICIPANT_P_ID_IDENTITY", successor_ref,
                      records[successor_ref].projection_digest),
        proof_binding(refs["identity_independence_a"], "R02_PARTICIPANT_IDENTITY_INDEPENDENCE", source_ref,
                      independence_fact_a),
        proof_binding(refs["identity_independence_b"], "R02_PARTICIPANT_IDENTITY_INDEPENDENCE", successor_ref,
                      independence_fact_b),
        proof_binding(refs["element_establishment"], "R02_RSN_ELEMENT_ESTABLISHMENT", element.constraint_ref,
                      element.constraint_body_digest),
        proof_binding(refs["scope_binding"], "R02_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING", expanded_scope.scope_id,
                      scope_binding_fact),
        proof_binding(refs["element_denial"], "R02_RSN_ELEMENT_DENIAL_COLLAPSE", element.constraint_ref,
                      element.denial_witness_digest),
        proof_binding(refs["participant_denial"], "R02_PARTICIPANT_P_ID_DENIAL", source_ref,
                      participant_denial_fact),
        proof_binding(refs["element_non_substitution"], "R02_RSN_ELEMENT_NON_SUBSTITUTION", element.constraint_ref,
                      element.non_substitution_witness_digest),
        proof_binding(refs["parameter"], "R02_ENVIRONMENT_PARAMETER_ANCHOR", parameter_ref,
                      boundary.boundary_digest),
        proof_binding(refs["source_breakage"], "R02_SOURCE_CORE_BREAKAGE", source_ref,
                      frame.source_transition_result.core_breakage_fact_digest),
        proof_binding(refs["source_alienation"], "R02_SOURCE_CATEGORICAL_ALIENATION", source_ref,
                      frame.source_transition_result.category_alienation_fact_digest),
        proof_binding(refs["transition_order"], "R02_TRANSITION_ORDER", relation_ref,
                      frame.transition_order_digest),
        proof_binding(refs["target_noninheritance"], "R02_TARGET_IDENTITY_NONINHERITANCE", successor_ref,
                      noninheritance_fact),
        proof_binding(refs["transition_necessity"], "R02_TRANSITION_NECESSITY", successor_ref,
                      necessity_fact),
    ]
    proof_bindings = tuple(sorted(proof_bindings, key=lambda item: item.proof_ref))
    artifact = SimpleNamespace(
        schema_version="lcse-ecological-relation-proof/9",
        relation_kind=kind,
        relation_ref=relation_ref,
        participant_refs=participants,
        proof_obligation_kinds=obligation_kinds,
        required_proof_refs=local_refs,
        relation_constraint_basis_digest=basis_digest,
        proof_target_assignment_digest=assignment_digest,
        scope_basis_digest=expanded_scope.relation_basis_digest,
        evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
        rule_snapshot_digest=rule_digest,
        relation_constraint_element_bindings_digest=digest([element.body()]),
        relation_semantic_binding=semantic_binding,
        obligation_witness_manifest=manifest,
        obligation_bindings=obligation_bindings,
        participant_identity_bindings=identity_bindings,
        participant_identity_bindings_digest=digest([
            item.body() for item in identity_bindings
        ]),
        proof_reference_bindings=proof_bindings,
        validate=lambda: (),
    )
    root_assignment = {
        "relation_ref": relation_ref,
        "relation_constraint_basis_digest": basis_digest,
        "proof_target_assignment_digest": assignment_digest,
        "scope_basis_digest": expanded_scope.relation_basis_digest,
        "evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
        "rule_snapshot_digest": rule_digest,
        "participant_refs_digest": digest(list(participants)),
        "participant_identity_bindings_digest": artifact.participant_identity_bindings_digest,
        "relation_constraint_element_refs_digest": digest([element.constraint_ref]),
        "relation_constraint_element_bindings_digest": artifact.relation_constraint_element_bindings_digest,
        "relation_semantic_binding_digest": semantic_binding.content_digest,
        "obligation_witness_manifest_digest": manifest.content_digest,
    }
    root_node = SimpleNamespace(
        node_ref="certificate-node:r02-root",
        output_structure={
            "assignment": root_assignment,
            "effect": "ECOLOGICAL_RELATION:ENVIRONMENT_EVOLUTION:PROVEN",
        },
    )
    relation_certificate = SimpleNamespace(
        root_node_ref=root_node.node_ref,
        nodes=(root_node,),
        validate=lambda: (),
    )
    baseline_reference_node_ref = "proof-node:semantic-r02-baseline-reference"
    baseline_reference_output = {
        "structure_ref": "structure:proof-reference",
        "assignment": {
            "proof_ref": source_proof_ref,
            "source_kind": "P_ID_RECEIPT",
            "participant_ref": source_ref,
            "source_receipt_ref": category_source_receipt_ref,
        },
        "effect": "ECOLOGICAL_PROOF_REFERENCE:" + source_proof_ref + ":PROVEN",
    }
    baseline_reference_node = SimpleNamespace(
        node_ref=baseline_reference_node_ref,
        node_kind="FINITE_RULE",
        input_node_refs=(),
        output_structure=baseline_reference_output,
        output_digest=digest(baseline_reference_output),
    )
    baseline_attestation = SimpleNamespace(
        relation_ref=relation_ref,
        parent_proof_ref=refs["source_breakage"],
        binding=SimpleNamespace(
            source_kind="P_ID_RECEIPT",
            participant_ref=source_ref,
            semantic_role="PARTICIPANT_P_ID_IDENTITY",
            subject_ref=source_ref,
            proof_ref=source_proof_ref,
            source_receipt_ref=category_source_receipt_ref,
            certificate_node_ref=baseline_reference_node_ref,
        ),
        source_scope_snapshot=baseline_scope,
        source_evidence_snapshot=evidence_snapshot,
        identity_contract=contracts[source_ref],
        identity_record=records[source_ref],
        validate=lambda: (),
    )

    core_root_output = {
        "assignment": {
            "semantic_role": "R02_SOURCE_CORE_BREAKAGE",
            "semantic_fact_digest":
                frame.source_transition_result.core_breakage_fact_digest,
        },
        "effect": "LOCAL_PROOF:PROVEN",
    }
    core_root_node = SimpleNamespace(
        node_ref="proof-node:semantic-r02-core-root",
        node_kind="FINITE_RULE",
        input_node_refs=(baseline_reference_node_ref, "proof-node:semantic-r02-denial"),
        output_structure=core_root_output,
        output_digest=digest(core_root_output),
    )
    source_core_denial_node = SimpleNamespace(
        node_ref="proof-node:semantic-r02-denial",
        node_kind="P_ID_COUNTERFACTUAL_DENIAL",
        input_node_refs=(baseline_reference_node_ref,),
        output_structure=category_denial_output,
        output_digest=digest(category_denial_output),
    )
    core_certificate_digest = digest({
        "proof_ref": refs["source_breakage"],
        "node_output_digests": (
            baseline_reference_node.output_digest,
            source_core_denial_node.output_digest,
            core_root_node.output_digest,
        ),
    })
    core_certificate = SimpleNamespace(
        proof_ref=refs["source_breakage"],
        nodes=(baseline_reference_node, source_core_denial_node, core_root_node),
        root_node_ref=core_root_node.node_ref,
        certificate_digest=core_certificate_digest,
        validate=lambda: (),
    )
    category_core_reference_node_ref = "proof-node:semantic-r02-category-core-reference"
    core_attestation_binding = SimpleNamespace(
        proof_ref=refs["source_breakage"],
        source_kind="LOCAL_PROOF_CERTIFICATE",
        semantic_role="R02_SOURCE_CORE_BREAKAGE",
        subject_ref=source_ref,
        semantic_fact_digest=frame.source_transition_result.core_breakage_fact_digest,
        source_certificate_digest=core_certificate_digest,
        source_root_output_digest=core_root_node.output_digest,
        certificate_node_ref=category_core_reference_node_ref,
    )
    core_source_proof = SimpleNamespace(
        proof_ref=refs["source_breakage"],
        dependency_refs=(),
        certificate_digest=core_certificate_digest,
    )
    core_attestation = SimpleNamespace(
        relation_ref=relation_ref,
        parent_proof_ref="",
        binding=core_attestation_binding,
        source_proof=core_source_proof,
        source_certificate=core_certificate,
        source_target_contract=SimpleNamespace(required_proof_refs=()),
        validate=lambda: (),
    )
    nested_core_attestation = SimpleNamespace(
        relation_ref=relation_ref,
        parent_proof_ref=refs["source_alienation"],
        binding=core_attestation_binding,
        source_proof=core_source_proof,
        source_certificate=core_certificate,
        source_target_contract=SimpleNamespace(required_proof_refs=()),
        validate=lambda: (),
    )
    category_core_reference_output = {
        "structure_ref": "structure:proof-reference",
        "assignment": {
            "proof_ref": refs["source_breakage"],
            "source_kind": "LOCAL_PROOF_CERTIFICATE",
            "semantic_role": "R02_SOURCE_CORE_BREAKAGE",
            "subject_ref": source_ref,
            "semantic_fact_digest":
                frame.source_transition_result.core_breakage_fact_digest,
            "source_core_breakage_fact_digest":
                frame.source_transition_result.core_breakage_fact_digest,
            "source_category_alienation_fact_digest":
                frame.source_transition_result.category_alienation_fact_digest,
            "source_certificate_digest": core_certificate_digest,
            "source_root_output_digest": core_root_node.output_digest,
        },
        "effect": "ECOLOGICAL_PROOF_REFERENCE:"
            + refs["source_breakage"] + ":PROVEN",
    }
    category_core_reference_node = SimpleNamespace(
        node_ref=category_core_reference_node_ref,
        node_kind="FINITE_RULE",
        input_node_refs=(),
        output_structure=category_core_reference_output,
        output_digest=digest(category_core_reference_output),
    )
    category_root_output = {
        "assignment": {
            "semantic_role": "R02_SOURCE_CATEGORICAL_ALIENATION",
            "semantic_fact_digest":
                frame.source_transition_result.category_alienation_fact_digest,
        },
        "effect": "LOCAL_PROOF:PROVEN",
    }
    category_root_node = SimpleNamespace(
        node_ref="proof-node:semantic-r02-category-root",
        node_kind="FINITE_RULE",
        input_node_refs=(category_core_reference_node_ref,),
        output_structure=category_root_output,
        output_digest=digest(category_root_output),
    )
    category_certificate_digest = digest({
        "proof_ref": refs["source_alienation"],
        "node_output_digests": (
            category_core_reference_node.output_digest,
            category_root_node.output_digest,
        ),
    })
    category_certificate = SimpleNamespace(
        proof_ref=refs["source_alienation"],
        nodes=(category_core_reference_node, category_root_node),
        root_node_ref=category_root_node.node_ref,
        certificate_digest=category_certificate_digest,
        validate=lambda: (),
    )
    category_attestation = SimpleNamespace(
        relation_ref=relation_ref,
        parent_proof_ref="",
        binding=SimpleNamespace(
            proof_ref=refs["source_alienation"],
            source_kind="LOCAL_PROOF_CERTIFICATE",
            semantic_role="R02_SOURCE_CATEGORICAL_ALIENATION",
            subject_ref=source_ref,
            semantic_fact_digest=
                frame.source_transition_result.category_alienation_fact_digest,
            source_certificate_digest=category_certificate_digest,
            source_root_output_digest=category_root_node.output_digest,
            certificate_node_ref="proof-node:semantic-r02-category-binding",
        ),
        source_proof=SimpleNamespace(
            proof_ref=refs["source_alienation"],
            dependency_refs=(refs["source_breakage"],),
            certificate_digest=category_certificate_digest,
        ),
        source_certificate=category_certificate,
        source_target_contract=SimpleNamespace(
            required_proof_refs=(refs["source_breakage"],),
        ),
        validate=lambda: (),
    )
    attestations = (
        baseline_attestation,
        core_attestation,
        nested_core_attestation,
        category_attestation,
    )

    # This is a semantic-unit fixture: the relation-local refs/root are
    # test doubles. Full acceptance separately requires the real V6 source
    # closure and signed attestation graph.
    verification_inputs = {
        "constraint": constraint,
        "scope_snapshot": expanded_scope,
        "evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
        "participant_identity_evidence": {
            successor_ref: (contracts[successor_ref], records[successor_ref]),
        },
        "artifact": artifact,
        "proof_reference_attestations": attestations,
        "verified_proof_refs": local_refs,
        "verified_p_id_receipt_refs": tuple(sorted((
            records[source_ref].receipt.receipt_ref,
            records[successor_ref].receipt.receipt_ref,
        ))),
        "relation_certificate": relation_certificate,
        "allow_unformalized_candidate": True,
    }
    result = verify_ecological_relation_semantics(**verification_inputs)
    assert result.status is EcologicalRelationSemanticStatus.PROVEN, result

    tampered_artifact = type(artifact)(**vars(artifact))
    tampered_artifact.proof_reference_bindings = tuple(
        type(item)(**{
            **vars(item),
            **({"semantic_fact_digest": "f" * 64}
               if item.proof_ref == refs["element_non_substitution"] else {}),
        })
        for item in artifact.proof_reference_bindings
    )
    tampered_fact_result = verify_ecological_relation_semantics(
        **{**verification_inputs, "artifact": tampered_artifact},
    )
    assert tampered_fact_result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert "ECOLOGICAL_R02_SOURCE_PROOF_FACT_BINDING_MISSING" in tampered_fact_result.issues

    missing_source_receipt = verify_ecological_relation_semantics(
        **{
            **verification_inputs,
            "verified_p_id_receipt_refs": (
                records[successor_ref].receipt.receipt_ref,
            ),
        },
    )
    assert missing_source_receipt.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert missing_source_receipt.issues == (
        "ECOLOGICAL_R02_P_ID_RECEIPT_SOURCE_CLOSURE_INCOMPLETE",
    )



def test_r02_admission_reads_source_p_id_at_gamma0_and_successor_at_gamma1():
    from lcse_nextgen.ecological_relation_admission import EcologicalRelationAdmissionGate
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalParticipantIdentityProofBinding,
        EcologicalRelationSemanticBindingV1,
    )

    (
        relation_ref, parameter_ref, baseline_scope, expanded_scope,
        evidence_snapshot, contracts, records, baseline_value_digest, expanded_value_digest,
        resolver, identity_store, contract_verifier, receipt_verifier,
    ) = _r02_temporal_identity_fixture()
    participants = ("object:a", "object:b")
    source_ref, successor_ref = participants
    source_breakage_ref = "proof:r02:source-core-breakage"
    transition_order_ref = "proof:r02:transition-order"
    noninheritance_ref = "proof:r02:target-noninheritance:object-b"
    necessity_ref = "proof:r02:transition-necessity:object-b"
    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref=parameter_ref,
        baseline_value_digest=baseline_value_digest,
        expanded_value_digest=expanded_value_digest,
        baseline_scope_basis_digest=baseline_scope.relation_basis_digest,
        expanded_scope_basis_digest=expanded_scope.relation_basis_digest,
        baseline_object_domain_digest=baseline_scope.object_domain.snapshot_digest,
        expanded_object_domain_digest=expanded_scope.object_domain.snapshot_digest,
        baseline_evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
        expanded_evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
        baseline_rule_snapshot_digest=dict(baseline_scope.parameter_digests)["rule_snapshot"],
        expanded_rule_snapshot_digest=dict(expanded_scope.parameter_digests)["rule_snapshot"],
        logic_layer_ref=expanded_scope.logic_layer_ref,
        precision_ref=expanded_scope.semantic_domain.precision_ref,
        limiting_standard_ref=expanded_scope.limiting_standard_ref,
        application_range_ref=expanded_scope.application_range_ref,
        time_window_ref=expanded_scope.time_window_ref,
        rank_ref=expanded_scope.rank_ref,
    )
    source_category_alienation_ref = "proof:r02:source-category-alienation"
    source_transition_result = _r02_source_transition_result(
        source_ref, records[source_ref].projection_digest, boundary,
        source_breakage_ref, source_category_alienation_ref,
    )
    frame = EcologicalEnvironmentEvolutionTransitionFrameV3(
        source_ref=source_ref,
        successor_refs=(successor_ref,),
        environment_parameter_boundary=boundary,
        source_identity_before_digest=records[source_ref].projection_digest,
        source_transition_result=source_transition_result,
        transition_order_digest=digest({
            "source_ref": source_ref,
            "successor_refs": (successor_ref,),
            "order": "gamma0-before-gamma1",
        }),
        successor_identity_projection_digests=(
            (successor_ref, records[successor_ref].projection_digest),
        ),
        transition_order_proof_ref=transition_order_ref,
        successor_proof_bindings=(
            EcologicalEnvironmentEvolutionSuccessorProofBindingV1(
                successor_ref=successor_ref,
                identity_noninheritance_proof_ref=noninheritance_ref,
                transition_necessity_proof_ref=necessity_ref,
            ),
        ),
    )
    assert frame.validate(participants) == ()
    semantic_binding = EcologicalRelationSemanticBindingV1(
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        variant_schema="lcse-r02-environment-evolution-frame/3",
        environment_evolution_frame=frame,
    )
    assert semantic_binding.validate(participants) == ()

    identity_bindings = tuple(
        EcologicalParticipantIdentityProofBinding(
            participant_ref=participant,
            proof_ref=record.receipt.receipt_ref.replace(
                "p-id-receipt-sha256:", "proof:p-id:",
            ),
            receipt_ref=record.receipt.receipt_ref,
            identity_contract_ref=contracts[participant].contract_ref,
            identity_scope_digest=(
                baseline_scope if participant == source_ref else expanded_scope
            ).to_identity_local_scope(participant).scope_digest,
            certificate_digest=record.receipt.certificate_digest,
            checker_version=record.receipt.checker_version,
            candidate_language_digest=record.receipt.candidate_language_digest,
            candidate_language_complete="true",
        )
        for participant, record in (
            (source_ref, records[source_ref]),
            (successor_ref, records[successor_ref]),
        )
    )
    source_binding = identity_bindings[0]
    baseline_attestation = SimpleNamespace(
        relation_ref=relation_ref,
        parent_proof_ref=source_breakage_ref,
        binding=SimpleNamespace(
            source_kind="P_ID_RECEIPT",
            participant_ref=source_ref,
            semantic_role="PARTICIPANT_P_ID_IDENTITY",
            subject_ref=source_ref,
            proof_ref=source_binding.proof_ref,
            source_scope_digest=source_binding.identity_scope_digest,
        ),
        source_scope_snapshot=baseline_scope,
        source_evidence_snapshot=evidence_snapshot,
        identity_contract=contracts[source_ref],
        identity_record=records[source_ref],
        validate=lambda: (),
    )
    artifact = SimpleNamespace(
        schema_version="lcse-ecological-relation-proof/9",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        relation_ref=relation_ref,
        participant_refs=participants,
        participant_identity_bindings=identity_bindings,
        relation_semantic_binding=semantic_binding,
        obligation_bindings=(
            SimpleNamespace(
                obligation_kind="SOURCE_CORE_BREAKAGE",
                required_proof_refs=(source_breakage_ref,),
            ),
            SimpleNamespace(
                obligation_kind="SOURCE_CATEGORICAL_ALIENATION",
                required_proof_refs=(source_category_alienation_ref,),
            ),
        ),
    )

    def _noop(*_args, **_kwargs):
        return None

    dummy = SimpleNamespace(
        get=_noop,
        get_by_digest=_noop,
        get_plan=_noop,
        get_task_record=_noop,
        get_receipt=_noop,
        get_proof=_noop,
        get_scope=_noop,
        snapshot=_noop,
        verify=_noop,
        verify_integrity=lambda *_args, **_kwargs: True,
    )
    identity_record_store = SimpleNamespace(
        get=identity_store.get,
        verify_integrity=lambda *_args, **_kwargs: True,
    )
    identity_contract_store = SimpleNamespace(
        get=resolver.contract_store.get,
        verify_integrity=lambda *_args, **_kwargs: True,
    )
    gate = EcologicalRelationAdmissionGate(
        target_contract_store=dummy,
        target_contract_verifier=dummy,
        artifact_store=dummy,
        certificate_store=dummy,
        revalidation_store=dummy,
        receipt_verifier=dummy,
        local_scope_store=dummy,
        evidence_store=dummy,
        rule_store=dummy,
        identity_record_store=identity_record_store,
        identity_receipt_verifier=receipt_verifier,
        identity_contract_store=identity_contract_store,
        identity_contract_verifier=contract_verifier,
        allow_unformalized_candidate=True,
    )
    verified, identity_evidence = gate._verify_participant_identity_bindings(
        artifact,
        expanded_scope,
        expanded_scope.tenant_ref,
        NOW,
        proof_reference_attestations=(baseline_attestation,),
    )
    expected_refs = tuple(sorted(item.proof_ref for item in identity_bindings))
    assert verified == expected_refs
    assert identity_evidence[source_ref] == (contracts[source_ref], records[source_ref])
    assert identity_evidence[successor_ref] == (contracts[successor_ref], records[successor_ref])
