from dataclasses import replace
from types import SimpleNamespace

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.ecological_relation_semantics import (
    EcologicalRelationSemanticStatus,
    verify_ecological_relation_semantics,
)
from lcse_nextgen.open_domain_scope import SemanticBinding
from lcse_nextgen.relation_semantics import (
    EcologicalRelationConstraint,
    EcologicalRelationKind,
    ecological_relation_assignment_digest,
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
    service, _receipt_verifier = make_service(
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
