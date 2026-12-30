from dataclasses import asdict, replace
from datetime import timedelta
from types import SimpleNamespace

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.ecological_relation_semantics import (
    EcologicalEnvironmentDenialWitnessV1,
    EcologicalRelationSemanticStatus,
    _environment_derivation_semantics,
    _participant_projection,
    _projection_digest,
    _verify_environment_denial_witness,
)
from lcse_nextgen.ecological_relation_replay import (
    EcologicalEnvironmentDenialProofBinding,
    EcologicalEnvironmentDerivationArtifactBinding,
    EcologicalParticipantIdentityProofBinding,
    EcologicalProofObligationBinding,
    EcologicalProofReferenceBinding,
    EcologicalRelationProofArtifact,
    seal_ecological_relation_proof_artifact,
)
from lcse_nextgen.postgres_ecological_relation_proof_artifact_store import (
    PostgresEcologicalRelationProofArtifactStore,
)
from lcse_nextgen.proof_certificate_v2 import (
    ProofCertificateNodeV2,
    ProofCertificateV2,
    build_p_id_identity_certificate_v2,
    build_p_id_counterfactual_denial_certificate_v2,
    rule_protocol_digest_v2,
)
from lcse_nextgen.model import FourValue
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceRecord, EvidenceVerification, HMACEvidenceRevocationVerifier,
)
from lcse_nextgen.evidence_store import EvidenceStoreSnapshot
from lcse_nextgen.open_domain_scope import EvidenceDomainEntry, EvidenceDomainSnapshot
from lcse_nextgen.open_domain_scope import SemanticBinding
from lcse_nextgen.ps_identity import (
    PIdIdentityProofNodeVerifier, PSIdentityLockStatus,
    PSIdentityReductionService, SnapshotPSReductionProjector,
)
from lcse_nextgen.ps_identity_sources import (
    EvidenceBackedPSReductionSourceResolver,
    InMemoryPSIdentityTargetContractStore,
)
from lcse_nextgen.relation_semantics import (
    EcologicalEnvironmentParameterBoundaryV1,
    EcologicalRelationConstraintElementProofInput,
    EcologicalRelationKind,
    EcologicalRelationPreconditionStatus,
    build_ecological_relation_constraint,
    resolve_ecological_relation_preconditions,
)
from test_ps_identity import (
    NOW, MemoryIdentityStore, _evidence_backed_fixture, make_service,
)


RELATION_REF = "relation:delegated-agency:test"
PARAMETER_REF = "environment:delegated-agency:test"
SOURCE_CORE_REF = "proof:source-core-preservation:test"
ENV_PARAMETER_PROOF_REF = "proof:environment-parameter-anchor:test"
NON_ALIENATION_REF = "proof:source-non-alienation:test"
INDEPENDENCE_REFS = (
    "proof:participant-independent-A:test",
    "proof:participant-independent-B:test",
)
TARGET_INDEPENDENCE_REFS = (
    "proof:target-independent-A:test",
    "proof:target-independent-B:test",
)
TRANSITION_REFS = ("proof:deny-B-collapses-A:test",)


def _contract_for(scope, snapshot, template, signer, target_ref):
    body = {
        key: value for key, value in template.body().items()
        if key not in {"issuer_ref", "verifier_id"}
    }
    body.update({
        "scope_digest": scope.to_identity_local_scope(target_ref).scope_digest,
        "target_structure_ref": target_ref,
        "object_domain_digest": scope.object_domain.snapshot_digest,
        "semantic_version": scope.semantic_domain.semantic_version,
        "precision_ref": scope.semantic_domain.precision_ref,
        "logic_layer_ref": scope.logic_layer_ref,
        "limiting_standard_ref": scope.limiting_standard_ref,
        "application_range_ref": scope.application_range_ref,
        "time_window_ref": scope.time_window_ref,
        "rank_ref": scope.rank_ref,
        "target_extension": (target_ref,),
        "source_evidence_snapshot_digest": snapshot.snapshot_digest,
        "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
        "rule_snapshot_ref": scope.rule_snapshot_ref,
        "rule_version": scope.rule_version,
        "rule_snapshot_digest": dict(scope.parameter_digests)["rule_snapshot"],
    })
    return signer.sign(body)


def _resolver(scope, contracts, contract_verifier, evidence_verifier, revocation_verifier):
    store = InMemoryPSIdentityTargetContractStore(scope.tenant_ref)
    for contract in contracts:
        assert store.put(contract)
    return EvidenceBackedPSReductionSourceResolver(
        contract_store=store,
        contract_verifier=contract_verifier,
        evidence_verifier=evidence_verifier,
        revocation_verifier=revocation_verifier,
    )


def _world(*, with_test_support=False, tenant_ref=None, relation_ref=None):
    # A fixture may be embedded in a larger relation proof. All semantic,
    # evidence-payload and certificate bindings must then use that exact
    # relation identity rather than this module's standalone test constant.
    world_relation_ref = relation_ref or RELATION_REF
    original_scope, evidence_snapshot, original_resolver, template, contract_verifier, contract_signer = (
        _evidence_backed_fixture(tenant_ref=tenant_ref)
    )
    baseline_value = digest({"parameter": PARAMETER_REF, "value": "baseline"})
    expanded_value = digest({"parameter": PARAMETER_REF, "value": "expanded"})
    baseline_binding = SemanticBinding(
        PARAMETER_REF, "CONSTRAINT", "v1", baseline_value,
    )
    expanded_binding = SemanticBinding(
        PARAMETER_REF, "CONSTRAINT", "v2", expanded_value,
    )
    relation_binding = SemanticBinding(
        world_relation_ref, "RELATION", "v1",
        digest({"relation_ref": world_relation_ref, "kind": "ENVIRONMENT_DERIVATION"}),
    )
    baseline_semantics = replace(
        original_scope.semantic_domain,
        bindings=tuple(sorted(
            (*original_scope.semantic_domain.bindings, baseline_binding),
            key=lambda item: item.semantic_ref,
        )),
    )
    expanded_semantics = replace(
        original_scope.semantic_domain,
        bindings=tuple(sorted(
            (*original_scope.semantic_domain.bindings, expanded_binding, relation_binding),
            key=lambda item: item.semantic_ref,
        )),
    )
    baseline_scope = replace(
        original_scope,
        identity_lock_required=True,
        identity_target_refs=("object:a",),
        semantic_domain=baseline_semantics,
    )
    expanded_scope = replace(
        original_scope,
        identity_lock_required=True,
        identity_target_refs=("object:a", "object:b"),
        semantic_domain=expanded_semantics,
    )
    rule_digest = dict(expanded_scope.parameter_digests)["rule_snapshot"]
    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref=PARAMETER_REF,
        baseline_value_digest=baseline_value,
        expanded_value_digest=expanded_value,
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
    assert boundary.validate() == ()
    assert baseline_scope.relation_basis_digest != expanded_scope.relation_basis_digest

    baseline_contract = _contract_for(
        baseline_scope, evidence_snapshot, template, contract_signer, "object:a",
    )
    expanded_contract_a = _contract_for(
        expanded_scope, evidence_snapshot, template, contract_signer, "object:a",
    )
    expanded_contract_b = _contract_for(
        expanded_scope, evidence_snapshot, template, contract_signer, "object:b",
    )

    receipt_seed, receipt_verifier = make_service(
        projector=SnapshotPSReductionProjector(original_resolver),
    )
    baseline_resolver = _resolver(
        baseline_scope, (baseline_contract,), contract_verifier,
        original_resolver.evidence_verifier, original_resolver.revocation_verifier,
    )
    expanded_resolver = _resolver(
        expanded_scope, (expanded_contract_a, expanded_contract_b), contract_verifier,
        original_resolver.evidence_verifier, original_resolver.revocation_verifier,
    )
    baseline_store = MemoryIdentityStore(original_scope.tenant_ref)
    expanded_store = MemoryIdentityStore(original_scope.tenant_ref)
    baseline_service = PSIdentityReductionService(
        projector=SnapshotPSReductionProjector(baseline_resolver),
        signer=receipt_seed.signer,
        receipt_verifier=receipt_verifier,
        record_store=baseline_store,
        checker_version=receipt_seed.checker_version,
    )
    expanded_service = PSIdentityReductionService(
        projector=SnapshotPSReductionProjector(expanded_resolver),
        signer=receipt_seed.signer,
        receipt_verifier=receipt_verifier,
        record_store=expanded_store,
        checker_version=receipt_seed.checker_version,
    )
    baseline_result = baseline_service.reduce(
        baseline_scope, evidence_snapshot, target_structure_ref="object:a", now=NOW,
    )
    expanded_a_result = expanded_service.reduce(
        expanded_scope, evidence_snapshot, target_structure_ref="object:a", now=NOW,
    )
    expanded_b_result = expanded_service.reduce(
        expanded_scope, evidence_snapshot, target_structure_ref="object:b", now=NOW,
    )
    assert baseline_result.status is PSIdentityLockStatus.LOCKED_WITHIN_SCOPE
    assert expanded_a_result.status is PSIdentityLockStatus.LOCKED_WITHIN_SCOPE
    assert expanded_b_result.status is PSIdentityLockStatus.LOCKED_WITHIN_SCOPE
    baseline_identity_record = baseline_store.get(baseline_result.receipt_ref)
    expanded_identity_record_a = expanded_store.get(expanded_a_result.receipt_ref)
    expanded_identity_record_b = expanded_store.get(expanded_b_result.receipt_ref)
    assert baseline_identity_record is not None
    assert expanded_identity_record_a is not None
    assert expanded_identity_record_b is not None

    participant_p_id_proof_refs = tuple(sorted((
        "proof:p-id:" + expanded_identity_record_a.receipt.receipt_ref.removeprefix("p-id-receipt-sha256:"),
        "proof:p-id:" + expanded_identity_record_b.receipt.receipt_ref.removeprefix("p-id-receipt-sha256:"),
    )))
    element = EcologicalRelationConstraintElementProofInput(
        constraint_ref="constraint:delegated-agency:boundary",
        constraint_proof_ref="proof:Rsn:established:test",
        minimality_proof_ref="proof:Rsn:minimal:test",
        non_substitution_proof_ref="proof:Rsn:non-substitutable:test",
    )
    relation_inputs = {
        "kind": EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        "participant_refs": ("object:a", "object:b"),
        "participant_p_id_proof_refs": participant_p_id_proof_refs,
        "participant_independence_proof_refs": INDEPENDENCE_REFS,
        "target_independence_proof_refs": TARGET_INDEPENDENCE_REFS,
        "relation_constraint_proof_refs": (element.constraint_proof_ref,),
        "relation_constraint_element_bindings": (element,),
        "scope_digest": expanded_scope.relation_basis_digest,
        "evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
        "domain_rule_snapshot_digest": rule_digest,
        "parameter_boundary_digest": boundary.boundary_digest,
        "environment_parameter_ref": PARAMETER_REF,
        "environment_parameter_proof_ref": ENV_PARAMETER_PROOF_REF,
        "environment_parameter_boundary": boundary,
        "source_core_preservation_proof_ref": SOURCE_CORE_REF,
        "source_non_alienation_proof_ref": NON_ALIENATION_REF,
        "transition_necessity_proof_refs": TRANSITION_REFS,
    }
    from lcse_nextgen.relation_semantics import EcologicalRelationProofInputs
    preconditions = resolve_ecological_relation_preconditions(
        EcologicalRelationProofInputs(**relation_inputs)
    )
    assert preconditions.status is EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK, preconditions.issues
    shared_independence_preconditions = resolve_ecological_relation_preconditions(
        EcologicalRelationProofInputs(**{
            **relation_inputs,
            "target_independence_proof_refs": INDEPENDENCE_REFS,
        })
    )
    assert (
        "ECOLOGICAL_RELATION_TARGET_INDEPENDENCE_PROOFS_REQUIRED"
        in shared_independence_preconditions.issues
    )
    constraint = build_ecological_relation_constraint(
        preconditions,
        constraint_ref="ecological-relation:delegated-agency:test",
        relation_ref=world_relation_ref,
        participant_refs=("object:a", "object:b"),
        proof_target_contract_ref="proof-target-contract:delegated-agency:test",
    )
    expanded_scope = replace(expanded_scope, relation_constraints=(constraint,))

    obligation_refs = {
        "PARTICIPANT_P_ID_VALID": (),
        "PARTICIPANT_IDENTITY_INDEPENDENCE": INDEPENDENCE_REFS,
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": (element.constraint_proof_ref,),
        "SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING": (),
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": (element.constraint_proof_ref,),
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": (element.minimality_proof_ref,),
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": (element.non_substitution_proof_ref,),
        "ENVIRONMENT_PARAMETER_ANCHORED": (ENV_PARAMETER_PROOF_REF,),
        "SOURCE_CORE_PRESERVED": (SOURCE_CORE_REF,),
        "SOURCE_NON_ALIENATION": (NON_ALIENATION_REF,),
        "TARGETS_INDEPENDENT": TARGET_INDEPENDENCE_REFS,
        "TARGET_DENIAL_COLLAPSES_SOURCE_CORE": TRANSITION_REFS,
    }
    root = SimpleNamespace(
        node_ref="proof-node:environment-parameter:test",
        output_structure={
            "assignment": {
                "environment_parameter_ref": PARAMETER_REF,
                "parameter_boundary_digest": boundary.boundary_digest,
                "environment_parameter_boundary": boundary.body(),
            }
        },
    )
    parameter_certificate = SimpleNamespace(
        root_node_ref=root.node_ref, nodes=(root,),
    )

    # Construct a real counterfactual evidence frame: the original source
    # evidence is explicitly revoked and a signed false-state claim ties the
    # changed source predicate to denial of object:b. The counterfactual
    # P_id projection is recomputed by the existing evidence-backed projector;
    # the witness table is never hand-authored.
    original_a_record = next(
        item for item in evidence_snapshot.records
        if item.evidence_id == "evidence:a"
    )
    evidence_verifier = original_resolver.evidence_verifier
    denial_revocation_verifier = HMACEvidenceRevocationVerifier(
        b"environment-denial-revocation-key-32-bytes",
        "revocation-verifier:environment-denial:test",
    )
    counterfactual_claim = ClaimRecord(
        "claim:active:a-denied-by-b",
        "object:a",
        "active",
        "false",
        expanded_scope.scope_id,
        next(
            item.semantics_version for item in evidence_snapshot.claims
            if item.claim_id == original_a_record.claim_id
        ),
    )
    denial_payload = {
        "claim_id": counterfactual_claim.claim_id,
        "tenant_ref": expanded_scope.tenant_ref,
        "scope_id": expanded_scope.scope_id,
        "semantics_version": counterfactual_claim.semantics_version,
        "subject_ref": counterfactual_claim.subject_ref,
        "predicate_ref": counterfactual_claim.predicate_ref,
        "object_ref": counterfactual_claim.object_ref,
        "denied_target_ref": "object:b",
        "relation_ref": world_relation_ref,
        "counterfactual_relation_ref": world_relation_ref,
    }
    denial_record = EvidenceRecord(
        evidence_id="evidence:a-denied-by-b",
        claim_id=counterfactual_claim.claim_id,
        polarity="SUPPORTS",
        source_ref="source:environment-denial:object-b",
        source_family="family:environment-denial",
        scope_id=expanded_scope.scope_id,
        observed_at=(NOW - timedelta(seconds=30)).isoformat(),
        payload=denial_payload,
        payload_digest=digest(denial_payload),
        verification=EvidenceVerification.VERIFIED,
        valid_until=(NOW + timedelta(hours=1)).isoformat(),
        provenance_refs=("evidence:b",),
    )
    denial_receipt = evidence_verifier.sign(
        denial_record,
        verified_at=(NOW - timedelta(seconds=20)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    revocation_receipt = denial_revocation_verifier.sign(
        original_a_record.evidence_id,
        "COUNTERFACTUAL_TARGET_DENIAL",
        "authority:environment-denial:test",
        NOW.isoformat(),
    )
    counterfactual_records = tuple(sorted(
        (*evidence_snapshot.records, denial_record),
        key=lambda item: item.evidence_id,
    ))
    counterfactual_receipts = tuple(sorted(
        (*evidence_snapshot.verification_receipts, denial_receipt),
        key=lambda item: item.evidence_id,
    ))
    counterfactual_snapshot = EvidenceStoreSnapshot(
        claims=tuple(sorted(
            (*evidence_snapshot.claims, counterfactual_claim),
            key=lambda item: item.claim_id,
        )),
        records=counterfactual_records,
        verification_receipts=counterfactual_receipts,
        snapshot_digest="",
        created_at=NOW.isoformat(),
        tenant_ref=expanded_scope.tenant_ref,
        revocation_receipts=(revocation_receipt,),
    )
    counterfactual_snapshot = replace(
        counterfactual_snapshot,
        snapshot_digest=counterfactual_snapshot.computed_digest(),
    )
    assert counterfactual_snapshot.validate() == ()

    denial_domain = replace(
        expanded_scope.object_domain,
        snapshot_ref="object-domain:environment-denial:test",
        entries=tuple(
            item for item in expanded_scope.object_domain.entries
            if item.object_ref != "object:b"
        ),
        closure_certificate_ref="object-domain-closure:environment-denial:test",
    )
    evidence_entries = []
    for item in expanded_scope.evidence_domain.entries:
        evidence_entries.append(
            replace(item, status="REVOKED")
            if item.evidence_ref == original_a_record.evidence_id else item
        )
    evidence_entries.append(EvidenceDomainEntry(
        denial_record.evidence_id,
        denial_record.source_family,
        denial_record.payload_digest,
        "ACTIVE",
        denial_record.observed_at,
        denial_record.valid_until,
        claim_ref=denial_record.claim_id,
        scope_ref=expanded_scope.scope_id,
    ))
    denial_evidence_domain = EvidenceDomainSnapshot(
        "evidence-domain:environment-denial:test",
        NOW.isoformat(),
        tuple(sorted(evidence_entries, key=lambda item: item.evidence_ref)),
    )
    assert denial_evidence_domain.validate() == ()
    denial_scope = replace(
        expanded_scope,
        object_domain=denial_domain,
        evidence_domain=denial_evidence_domain,
        identity_target_refs=("object:a",),
        related_claim_refs=tuple(sorted(
            (*expanded_scope.related_claim_refs, counterfactual_claim.claim_id),
        )),
        relation_constraints=(),
    )
    assert denial_scope.validate() == ()
    denial_scope_digest = denial_scope.scope_digest

    denial_contract = _contract_for(
        denial_scope, counterfactual_snapshot, template, contract_signer, "object:a",
    )
    denial_resolver = _resolver(
        denial_scope, (denial_contract,), contract_verifier,
        evidence_verifier, denial_revocation_verifier,
    )
    denial_projector = SnapshotPSReductionProjector(denial_resolver)
    denial_projection = denial_projector.project(
        denial_scope, counterfactual_snapshot,
        target_structure_ref="object:a", generation=None, now=NOW,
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
    selected_predicates = tuple(
        expanded_identity_record_a.certificate_payload["selected"]
    )
    assert denial_language_digest == expanded_identity_record_a.receipt.candidate_language_digest
    denial_universe = tuple(sorted(
        item.object_ref for item in denial_scope.object_domain.entries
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
        for candidate_ref in selected_predicates
    )
    assert denial_truth_table
    assert all(
        value in {FourValue.TRUE, FourValue.FALSE}
        for _, rows in denial_truth_table for _, value in rows
    )
    assert any(
        dict(rows)["object:a"] is FourValue.FALSE
        for _, rows in denial_truth_table
    )
    denial_evidence_refs = (denial_record.evidence_id,)
    denial_source_evidence_refs = tuple(sorted((
        original_a_record.evidence_id, denial_record.evidence_id, "evidence:b",
    )))
    denial_witness = EcologicalEnvironmentDenialWitnessV1.create(
        source_ref="object:a",
        target_ref="object:b",
        parameter_ref=PARAMETER_REF,
        boundary_digest=boundary.boundary_digest,
        counterfactual_scope_digest=denial_scope_digest,
        counterfactual_evidence_snapshot_digest=counterfactual_snapshot.snapshot_digest,
        counterfactual_contract_ref=denial_contract.contract_ref,
        counterfactual_projection_digest=denial_projection.projection_digest,
        candidate_language_digest=denial_language_digest,
        selected_predicate_refs=selected_predicates,
        universe=denial_universe,
        truth_table=denial_truth_table,
        denial_evidence_refs=denial_evidence_refs,
    )
    assert denial_witness.validate() == ()

    source_claim_ref = next(
        item.claim_id for item in evidence_snapshot.claims
        if item.subject_ref == "object:a"
    )
    source_identity_receipt = expanded_identity_record_a.receipt
    source_identity_proof_ref = expanded_a_result.proof_record.proof_ref
    source_identity_certificate = build_p_id_identity_certificate_v2(
        proof_ref="proof:p-id-certificate:" + digest(source_identity_receipt.body()),
        identity_proof_ref=source_identity_proof_ref,
        scope_digest=source_identity_receipt.scope_digest,
        claim_ref=source_claim_ref,
        evidence_refs=tuple(sorted(
            set(expanded_identity_record_a.certificate_payload["evidence_refs"])
        )),
        target_structure_ref="object:a",
        identity_contract_ref=source_identity_receipt.identity_contract_ref,
        receipt_ref=source_identity_receipt.receipt_ref,
        certificate_ref=source_identity_receipt.certificate_ref,
        certificate_digest=source_identity_receipt.certificate_digest,
        projection_digest=expanded_identity_record_a.projection_digest,
        source_evidence_snapshot_digest=source_identity_receipt.source_evidence_snapshot_digest,
        scope_evidence_snapshot_digest=source_identity_receipt.scope_evidence_snapshot_digest,
        rule_snapshot_ref=source_identity_receipt.rule_snapshot_ref,
        rule_snapshot_digest=source_identity_receipt.rule_snapshot_digest,
        candidate_language_digest=source_identity_receipt.candidate_language_digest,
        checker_version=source_identity_receipt.checker_version,
        created_at=NOW.isoformat(),
        selected_predicate_refs=tuple(sorted(
            set(expanded_identity_record_a.certificate_payload["selected"])
        )),
    )
    assert source_identity_certificate.validate() == ()
    denial_certificate = build_p_id_counterfactual_denial_certificate_v2(
        proof_ref=TRANSITION_REFS[0],
        scope_digest=denial_scope.to_local_scope().scope_digest,
        source_identity_certificate=source_identity_certificate,
        relation_ref=world_relation_ref,
        denied_target_ref="object:b",
        counterfactual_contract_ref=denial_contract.contract_ref,
        counterfactual_contract_payload=denial_contract.to_payload(),
        counterfactual_scope_digest=denial_scope_digest,
        counterfactual_evidence_snapshot_digest=counterfactual_snapshot.snapshot_digest,
        counterfactual_projection_digest=denial_projection.projection_digest,
        candidate_language_digest=denial_language_digest,
        selected_predicate_refs=selected_predicates,
        truth_table_digest=digest(denial_witness.body()["truth_table"]),
        denial_evidence_refs=denial_evidence_refs,
        evidence_refs=denial_source_evidence_refs,
        witness_body=denial_witness.body(),
        checker_version=source_identity_receipt.checker_version,
        p_id_reference_rule_digest="a" * 64,
        created_at=NOW.isoformat(),
    )
    assert denial_certificate.validate() == ()

    baseline_projection = _participant_projection(
        "object:a", baseline_contract, baseline_identity_record,
        baseline_scope,
        tuple(sorted(item.object_ref for item in baseline_scope.object_domain.entries)),
        evidence_snapshot.snapshot_digest,
    )
    expanded_source_projection = _participant_projection(
        "object:a", expanded_contract_a, expanded_identity_record_a,
        expanded_scope,
        tuple(sorted(item.object_ref for item in expanded_scope.object_domain.entries)),
        evidence_snapshot.snapshot_digest,
    )
    expanded_target_projection = _participant_projection(
        "object:b", expanded_contract_b, expanded_identity_record_b,
        expanded_scope,
        tuple(sorted(item.object_ref for item in expanded_scope.object_domain.entries)),
        evidence_snapshot.snapshot_digest,
    )
    assert baseline_projection and expanded_source_projection and expanded_target_projection
    projection_digests = {
        "object:a": _projection_digest(expanded_source_projection),
        "object:b": _projection_digest(expanded_target_projection),
    }
    baseline_receipt = baseline_identity_record.receipt
    environment_binding = EcologicalEnvironmentDerivationArtifactBinding(
        source_ref="object:a",
        target_refs=("object:b",),
        parameter_boundary_body=boundary.body(),
        baseline_parent_proof_ref=SOURCE_CORE_REF,
        baseline_source_proof_ref=(
            "proof:p-id:" + baseline_receipt.receipt_ref.removeprefix("p-id-receipt-sha256:")
        ),
        baseline_source_receipt_ref=baseline_receipt.receipt_ref,
        baseline_source_contract_ref=baseline_receipt.identity_contract_ref,
        baseline_source_scope_digest=baseline_receipt.scope_digest,
        baseline_source_certificate_digest=baseline_receipt.certificate_digest,
        baseline_candidate_language_digest=baseline_receipt.candidate_language_digest,
        baseline_source_projection_digest=_projection_digest(baseline_projection),
        expanded_source_projection_digest=_projection_digest(expanded_source_projection),
        target_projection_digests=(("object:b", _projection_digest(expanded_target_projection)),),
        denial_witness_bindings=(
            EcologicalEnvironmentDenialProofBinding(
                target_ref="object:b",
                proof_ref=TRANSITION_REFS[0],
                witness_body=denial_witness.body(),
            ),
        ),
    )
    witness_base = {
        "schema": "lcse-ecological-environment-obligation-witness/1",
        "relation_ref": world_relation_ref,
        "scope_basis_digest": expanded_scope.relation_basis_digest,
        "evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
        "rule_snapshot_digest": dict(expanded_scope.parameter_digests)["rule_snapshot"],
        "parameter_boundary_digest": boundary.boundary_digest,
        "source_ref": "object:a",
    }
    def obligation_witness(obligation_kind, subject_ref, facts):
        return {
            **witness_base,
            "obligation_kind": obligation_kind,
            "subject_ref": subject_ref,
            **facts,
        }

    element_digest = digest({
        "constraint_ref": element.constraint_ref,
        "constraint_proof_ref": element.constraint_proof_ref,
        "minimality_proof_ref": element.minimality_proof_ref,
        "non_substitution_proof_ref": element.non_substitution_proof_ref,
    })
    element_facts = {
        "constraint_ref": element.constraint_ref,
        "constraint_element_digest": element_digest,
        "relation_constraint_basis_digest": constraint.relation_constraint_basis_digest,
        "proof_target_assignment_digest": constraint.proof_target_assignment_digest,
        "participant_identity_receipt_refs_digest": digest([
            ["object:a", expanded_identity_record_a.receipt.receipt_ref],
            ["object:b", expanded_identity_record_b.receipt.receipt_ref],
        ]),
        "participant_projection_digests_digest": digest([
            ["object:a", projection_digests["object:a"]],
            ["object:b", projection_digests["object:b"]],
        ]),
    }
    obligation_witnesses = {
        SOURCE_CORE_REF: [obligation_witness(
            "SOURCE_CORE_PRESERVED", "object:a", {
                "baseline_projection_digest": _projection_digest(baseline_projection),
                "expanded_projection_digest": projection_digests["object:a"],
                "baseline_receipt_ref": baseline_identity_record.receipt.receipt_ref,
                "preserved_extension_digest": digest(list(baseline_projection.extension)),
            },
        )],
        NON_ALIENATION_REF: [obligation_witness(
            "SOURCE_NON_ALIENATION", "object:a", {
                "baseline_projection_digest": _projection_digest(baseline_projection),
                "expanded_projection_digest": projection_digests["object:a"],
                "baseline_receipt_ref": baseline_identity_record.receipt.receipt_ref,
                "preserved_extension_digest": digest(list(baseline_projection.extension)),
            },
        )],
        INDEPENDENCE_REFS[0]: [
            obligation_witness(
                "PARTICIPANT_IDENTITY_INDEPENDENCE", "object:a", {
                    "counterpart_refs_digest": digest(["object:b"]),
                    "participant_projection_digest": projection_digests["object:a"],
                    "counterpart_projection_digests_digest": digest([["object:b", projection_digests["object:b"]]]),
                    "intersection_refs_digest": digest([]),
                },
            ),
            obligation_witness(
                "TARGETS_INDEPENDENT", "object:a", {
                    "role": "SOURCE_SIDE",
                    "source_projection_digest": projection_digests["object:a"],
                    "target_projection_digest": projection_digests["object:b"],
                    "intersection_refs_digest": digest([]),
                },
            ),
        ],
        element.constraint_proof_ref: [
            obligation_witness(
                "R_SN_DERIVED_FROM_PARTICIPANT_P_ID",
                element.constraint_ref,
                {**element_facts, "proof_role": "DERIVED_FROM_PARTICIPANT_P_ID"},
            ),
            obligation_witness(
                "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
                element.constraint_ref,
                {**element_facts, "proof_role": "ESTABLISHED"},
            ),
        ],
        element.minimality_proof_ref: [obligation_witness(
            "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
            element.constraint_ref,
            {**element_facts, "proof_role": "MINIMAL"},
        )],
        element.non_substitution_proof_ref: [obligation_witness(
            "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
            element.constraint_ref,
            {**element_facts, "proof_role": "NON_SUBSTITUTABLE"},
        )],
        INDEPENDENCE_REFS[1]: [
            obligation_witness(
                "PARTICIPANT_IDENTITY_INDEPENDENCE", "object:b", {
                    "counterpart_refs_digest": digest(["object:a"]),
                    "participant_projection_digest": projection_digests["object:b"],
                    "counterpart_projection_digests_digest": digest([["object:a", projection_digests["object:a"]]]),
                    "intersection_refs_digest": digest([]),
                },
            ),
            obligation_witness(
                "TARGETS_INDEPENDENT", "object:b", {
                    "role": "TARGET_SIDE",
                    "source_projection_digest": projection_digests["object:a"],
                    "target_projection_digest": projection_digests["object:b"],
                    "intersection_refs_digest": digest([]),
                },
            ),
        ],
    }

    def local_attestation(
        proof_ref, source_certificate=None, source_scope=None, source_evidence=None,
    ):
        if source_certificate is None:
            assignment = {
                "proof_ref": proof_ref, "relation_ref": world_relation_ref,
            }
            generic_root = SimpleNamespace(
                node_ref="proof-node:local-proof:" + proof_ref.split(":")[-1],
                output_structure={"assignment": assignment},
            )
            source_certificate = SimpleNamespace(
                root_node_ref=generic_root.node_ref, nodes=(generic_root,),
            )
        source_proof = None
        source_revalidation_receipt = None
        source_replay_bundle_digest = ""
        if source_scope is not None:
            local_scope = source_scope.to_local_scope()
            source_replay_bundle_digest = digest({
                "proof_ref": proof_ref,
                "certificate_digest": source_certificate.certificate_digest,
                "scope_digest": local_scope.scope_digest,
                "evidence_snapshot_digest": source_evidence.snapshot_digest,
            })
            source_proof = SimpleNamespace(
                proof_ref=proof_ref,
                scope=local_scope,
                certificate_digest=source_certificate.certificate_digest,
                evidence_refs=source_certificate.evidence_refs,
                assumption_refs=source_certificate.assumption_refs,
                dependency_refs=(),
            )
            source_revalidation_receipt = SimpleNamespace(
                status="PASS",
                certificate_digest=source_certificate.certificate_digest,
                input_bundle_digest=source_replay_bundle_digest,
                evidence_refs=source_certificate.evidence_refs,
                assumption_refs=source_certificate.assumption_refs,
                dependency_refs=(),
            )
        return SimpleNamespace(
            relation_ref=world_relation_ref,
            binding=SimpleNamespace(
                source_kind="LOCAL_PROOF_CERTIFICATE", proof_ref=proof_ref,
            ),
            parent_proof_ref="",
            source_proof=source_proof,
            source_certificate=source_certificate,
            source_scope_snapshot=source_scope,
            source_evidence_snapshot=source_evidence,
            source_revalidation_receipt=source_revalidation_receipt,
            source_replay_bundle_digest=source_replay_bundle_digest,
        )

    direct_participant_p_id_refs = set(participant_p_id_proof_refs)
    local_proofs = tuple(
        local_attestation(
            proof_ref,
            parameter_certificate if proof_ref == ENV_PARAMETER_PROOF_REF
            else denial_certificate if proof_ref in TRANSITION_REFS else None,
            denial_scope if proof_ref in TRANSITION_REFS else None,
            counterfactual_snapshot if proof_ref in TRANSITION_REFS else None,
        )
        for proof_ref in constraint.required_proof_refs
        if proof_ref not in direct_participant_p_id_refs
    )
    relation_root_assignment = {
        "relation_type": "env_derivation",
        "original_structure_id": "object:a",
        "derived_structure_id": "object:b",
        "environment_parameter_boundary_digest": boundary.boundary_digest,
        "original_ps_complete": True,
        "derived_independent_ontology": True,
        "negation_derived_trigger_original_ca": True,
        "relation_valid": True,
    }
    witnesses_by_kind = {}
    for witness_list in obligation_witnesses.values():
        for witness in witness_list:
            witnesses_by_kind.setdefault(witness["obligation_kind"], []).append(witness)
    obligation_nodes = []
    obligation_bindings = []
    for obligation_kind in constraint.proof_obligation_kinds:
        witnesses = sorted(
            witnesses_by_kind.get(obligation_kind, ()),
            key=lambda item: item["subject_ref"],
        )
        node_witnesses = witnesses or (None,)
        node_refs = []
        output_digests = []
        for index, witness in enumerate(node_witnesses):
            node_ref = (
                "proof-node:environment-obligation:"
                + obligation_kind.lower() + ":" + str(index)
            )
            assignment = {
                "obligation_kind": obligation_kind,
                "required_proof_refs_digest": digest(list(obligation_refs[obligation_kind])),
            }
            if witness is not None:
                assignment.update({
                    "environment_obligation_witness_" + key: value
                    for key, value in witness.items()
                })
            output = {
                "structure_ref": "structure:environment-obligation:" + obligation_kind.lower(),
                "assignment": assignment,
                "effect": "ECOLOGICAL_OBLIGATION:" + obligation_kind + ":PROVEN",
            }
            output_digest = digest(output)
            obligation_nodes.append(SimpleNamespace(
                node_ref=node_ref,
                input_node_refs=(),
                output_structure=output,
                output_digest=output_digest,
            ))
            node_refs.append(node_ref)
            output_digests.append(output_digest)
        obligation_bindings.append(SimpleNamespace(
            obligation_kind=obligation_kind,
            required_proof_refs=obligation_refs[obligation_kind],
            certificate_node_refs=tuple(node_refs),
            expected_effect="ECOLOGICAL_OBLIGATION:" + obligation_kind + ":PROVEN",
            expected_output_digests=tuple(output_digests),
        ))
    artifact = SimpleNamespace(
        relation_ref=world_relation_ref,
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION.value,
        participant_refs=("object:a", "object:b"),
        proof_obligation_kinds=constraint.proof_obligation_kinds,
        required_proof_refs=constraint.required_proof_refs,
        relation_constraint_element_bindings=constraint.relation_constraint_element_bindings,
        obligation_bindings=tuple(obligation_bindings),
        schema_version="lcse-ecological-relation-proof/5",
        environment_derivation_binding=environment_binding,
    )
    artifact.obligation_witness_payloads = tuple(
        witness
        for witness_list in obligation_witnesses.values()
        for witness in witness_list
    )
    relation_root_output = {
        "structure_ref": "structure:environment-derivation",
        "assignment": relation_root_assignment,
        "effect": "ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN",
    }
    relation_root = SimpleNamespace(
        node_ref="proof-node:environment-derivation:root",
        input_node_refs=tuple(item.node_ref for item in obligation_nodes),
        output_structure=relation_root_output,
        output_digest=digest(relation_root_output),
    )
    relation_certificate = SimpleNamespace(
        root_node_ref=relation_root.node_ref,
        nodes=(relation_root, *obligation_nodes),
        validate=lambda: (),
    )
    def p_id_attestation(participant_ref, contract, record, parent_proof_ref="",
                         source_scope=None):
        return SimpleNamespace(
            relation_ref=world_relation_ref,
            binding=SimpleNamespace(
                source_kind="P_ID_RECEIPT",
                participant_ref=participant_ref,
                proof_ref=(
                    "proof:p-id:" + record.receipt.receipt_ref.removeprefix("p-id-receipt-sha256:")
                ),
            ),
            parent_proof_ref=parent_proof_ref,
            identity_contract=contract,
            identity_record=record,
            source_scope_snapshot=source_scope,
            source_evidence_snapshot=evidence_snapshot if source_scope is not None else None,
        )

    baseline_attestation = p_id_attestation(
        "object:a", baseline_contract, baseline_identity_record,
        SOURCE_CORE_REF, baseline_scope,
    )
    direct_a_attestation = p_id_attestation(
        "object:a", expanded_contract_a, expanded_identity_record_a,
    )
    direct_b_attestation = p_id_attestation(
        "object:b", expanded_contract_b, expanded_identity_record_b,
    )
    attestations = (
        baseline_attestation, direct_a_attestation, direct_b_attestation, *local_proofs,
    )
    current_evidence = {
        "object:a": (expanded_contract_a, expanded_identity_record_a),
        "object:b": (expanded_contract_b, expanded_identity_record_b),
    }
    verified_receipts = tuple(sorted({
        baseline_identity_record.receipt.receipt_ref,
        expanded_identity_record_a.receipt.receipt_ref,
        expanded_identity_record_b.receipt.receipt_ref,
    }))
    result = {
        "constraint": constraint,
        "scope_snapshot": expanded_scope,
        "evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
        "participant_identity_evidence": current_evidence,
        "artifact": artifact,
        "proof_reference_attestations": attestations,
        "verified_proof_refs": constraint.required_proof_refs,
        "verified_p_id_receipt_refs": verified_receipts,
        "relation_certificate": relation_certificate,
    }
    if with_test_support:
        return result, {
            "boundary": boundary,
            "expanded_universe": tuple(sorted(
                item.object_ref for item in expanded_scope.object_domain.entries
            )),
            "expanded_projection": expanded_source_projection,
            "witness_body": denial_witness.body(),
            "denial_service": make_service(projector=denial_projector)[0],
            "expanded_service": expanded_service,
            "expanded_identity_record_a": expanded_identity_record_a,
            "expanded_a_result": expanded_a_result,
            "evidence_snapshot": evidence_snapshot,
            "denial_certificate": denial_certificate,
            "denial_witness": denial_witness,
            "denial_evidence_refs": denial_evidence_refs,
            "denial_source_evidence_refs": denial_source_evidence_refs,
            "denial_scope": denial_scope,
            "counterfactual_snapshot": counterfactual_snapshot,
            "denial_projection": denial_projection,
            "denial_contract": denial_contract,
            "denial_revocation_verifier": denial_revocation_verifier,
            "selected_predicate_refs": selected_predicates,
            "baseline_projection": baseline_projection,
            "expanded_source_projection": expanded_source_projection,
            "expanded_target_projection": expanded_target_projection,
            "baseline_identity_record": baseline_identity_record,
            "expanded_identity_record_a": expanded_identity_record_a,
            "expanded_identity_record_b": expanded_identity_record_b,
            "baseline_scope": baseline_scope,
            "expanded_scope": expanded_scope,
            "environment_binding": environment_binding,
            "relation_inputs": relation_inputs,
            "preconditions": preconditions,
            "denial_language_digest": denial_language_digest,
            "rule_snapshot_digest": rule_digest,
        }
    return result



def _build_typed_r01_artifact(args):
    constraint = args["constraint"]
    scope = args["scope_snapshot"]
    evidence_digest = args["evidence_snapshot_digest"]
    rule_snapshot_digest = dict(scope.parameter_digests)["rule_snapshot"]
    participant_refs = tuple(constraint.participant_refs)

    participant_identity_bindings = []
    for participant_ref in participant_refs:
        _, identity_record = args["participant_identity_evidence"][participant_ref]
        receipt = identity_record.receipt
        participant_identity_bindings.append(
            EcologicalParticipantIdentityProofBinding(
                participant_ref=participant_ref,
                proof_ref="proof:p-id:" + receipt.receipt_ref.removeprefix("p-id-receipt-sha256:"),
                receipt_ref=receipt.receipt_ref,
                identity_contract_ref=receipt.identity_contract_ref,
                identity_scope_digest=receipt.scope_digest,
                certificate_digest=receipt.certificate_digest,
                candidate_language_digest=receipt.candidate_language_digest,
                checker_version=receipt.checker_version,
                candidate_language_complete=str(receipt.candidate_language_complete).lower(),
            )
        )
    participant_identity_bindings = tuple(sorted(
        participant_identity_bindings, key=lambda item: item.participant_ref,
    ))
    participant_identity_digest = digest([item.body() for item in participant_identity_bindings])

    attestation_by_ref = {
        item.binding.proof_ref: item for item in args["proof_reference_attestations"]
    }
    expected_proof_refs = tuple(sorted(
        set(constraint.required_proof_refs)
        | {item.proof_ref for item in participant_identity_bindings}
    ))
    proof_reference_bindings = []
    proof_reference_nodes = []
    proof_reference_node_by_ref = {}
    for proof_ref in expected_proof_refs:
        attestation = attestation_by_ref.get(proof_ref)
        if attestation is None:
            raise AssertionError("missing proof-reference attestation: " + proof_ref)
        source_kind = attestation.binding.source_kind
        if source_kind == "P_ID_RECEIPT":
            receipt = attestation.identity_record.receipt
            participant_ref = attestation.binding.participant_ref
            source_scope_digest = receipt.scope_digest
            source_certificate_digest = receipt.certificate_digest
            source_contract_ref = receipt.identity_contract_ref
            source_receipt_ref = receipt.receipt_ref
        else:
            source_kind = "LOCAL_PROOF_CERTIFICATE"
            participant_ref = ""
            source_scope = getattr(attestation, "source_scope_snapshot", None)
            source_scope_digest = getattr(source_scope, "scope_digest", scope.scope_digest)
            source_certificate = attestation.source_certificate
            source_nodes = tuple(getattr(source_certificate, "nodes", ()))
            source_certificate_digest = getattr(source_certificate, "certificate_digest", None) or digest({
                "proof_ref": proof_ref,
                "root_node_ref": getattr(source_certificate, "root_node_ref", ""),
                "nodes": [
                    {"node_ref": node.node_ref, "output_structure": node.output_structure}
                    for node in source_nodes
                ],
            })
            source_contract_ref = "proof-target-contract:" + digest({
                "proof_ref": proof_ref,
                "source_scope_digest": source_scope_digest,
                "source_certificate_digest": source_certificate_digest,
            })
            source_receipt_ref = ""

        rule_ref = (
            "rule:lcse.ecological.proof-reference.p-id"
            if source_kind == "P_ID_RECEIPT"
            else "rule:lcse.ecological.proof-reference.local"
        )
        rule_version = "1.0.0"
        rule_digest = digest({"rule_ref": rule_ref, "rule_version": rule_version})
        node_ref = "proof-node:ecological-proof-reference:" + digest(proof_ref)
        assignment = {
            "proof_ref": proof_ref,
            "source_kind": source_kind,
            "participant_ref": participant_ref,
            "source_scope_digest": source_scope_digest,
            "source_certificate_digest": source_certificate_digest,
            "source_contract_ref": source_contract_ref,
            "source_receipt_ref": source_receipt_ref,
            "relation_scope_basis_digest": scope.relation_basis_digest,
            "relation_evidence_snapshot_digest": evidence_digest,
            "relation_rule_snapshot_digest": rule_snapshot_digest,
        }
        output = {
            "structure_ref": "structure:ecological-proof-reference:" + digest(proof_ref),
            "assignment": assignment,
            "effect": "ECOLOGICAL_PROOF_REFERENCE:" + proof_ref + ":PROVEN",
        }
        output_digest = digest(output)
        binding = EcologicalProofReferenceBinding(
            proof_ref=proof_ref,
            source_kind=source_kind,
            participant_ref=participant_ref,
            source_scope_digest=source_scope_digest,
            source_certificate_digest=source_certificate_digest,
            source_contract_ref=source_contract_ref,
            source_receipt_ref=source_receipt_ref,
            certificate_node_ref=node_ref,
            rule_ref=rule_ref,
            rule_version=rule_version,
            rule_digest=rule_digest,
            expected_output_digest=output_digest,
        )
        proof_reference_bindings.append(binding)
        proof_reference_node_by_ref[proof_ref] = node_ref
        proof_reference_nodes.append(ProofCertificateNodeV2(
            node_ref=node_ref,
            rule_ref=rule_ref,
            rule_version=rule_version,
            rule_digest=rule_digest,
            input_node_refs=(),
            input_slot_refs=(),
            claim_ref="claim:ecological-proof-reference:" + digest(proof_ref),
            evidence_refs=(),
            assumption_refs=(),
            output_structure=output,
            output_digest=output_digest,
        ))
    proof_reference_bindings = tuple(sorted(
        proof_reference_bindings, key=lambda item: item.proof_ref,
    ))
    proof_reference_nodes = tuple(sorted(
        proof_reference_nodes, key=lambda item: item.node_ref,
    ))

    relation_nodes_by_ref = {
        node.node_ref: node for node in args["relation_certificate"].nodes
    }
    element_bindings = tuple(constraint.relation_constraint_element_bindings)
    element_refs = tuple(sorted(item.constraint_ref for item in element_bindings))
    element_bindings_digest = digest([asdict(item) for item in element_bindings])
    generic_assignment = {
        "relation_ref": constraint.relation_ref,
        "relation_constraint_basis_digest": constraint.relation_constraint_basis_digest,
        "proof_target_assignment_digest": constraint.proof_target_assignment_digest,
        "scope_basis_digest": scope.relation_basis_digest,
        "evidence_snapshot_digest": evidence_digest,
        "rule_snapshot_digest": rule_snapshot_digest,
        "participant_refs_digest": digest(list(participant_refs)),
        "participant_identity_bindings_digest": participant_identity_digest,
    }

    obligation_bindings = []
    obligation_nodes = []
    element_obligation_kinds = {
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
    }
    for template in args["artifact"].obligation_bindings:
        kind = template.obligation_kind
        node_refs = tuple(template.certificate_node_refs)
        rule_refs, rule_versions, rule_digests, output_digests = [], [], [], []
        for node_ref in node_refs:
            source_node = relation_nodes_by_ref[node_ref]
            output = dict(source_node.output_structure)
            assignment = dict(output["assignment"])
            assignment.update(generic_assignment)
            if kind in element_obligation_kinds:
                assignment.update({
                    "obligation_kind": kind,
                    "relation_constraint_element_refs_digest": digest(list(element_refs)),
                    "relation_constraint_element_bindings_digest": element_bindings_digest,
                    "required_proof_refs_digest": digest(list(template.required_proof_refs)),
                })
            output["assignment"] = assignment
            required_node_refs = tuple(sorted(
                proof_reference_node_by_ref[proof_ref]
                for proof_ref in template.required_proof_refs
            ))
            input_slots = tuple(
                "slot:ecological-obligation:" + digest({
                    "kind": kind, "node_ref": node_ref, "input_index": index,
                })
                for index, _ in enumerate(required_node_refs)
            )
            rule_ref = "rule:lcse.ecological.obligation:" + digest({
                "kind": kind, "node_ref": node_ref,
            })[:20]
            rule_version = "1.0.0"
            rule_digest = digest({"rule_ref": rule_ref, "rule_version": rule_version})
            output_digest = digest(output)
            obligation_nodes.append(ProofCertificateNodeV2(
                node_ref=node_ref,
                rule_ref=rule_ref,
                rule_version=rule_version,
                rule_digest=rule_digest,
                input_node_refs=required_node_refs,
                input_slot_refs=input_slots,
                claim_ref="claim:ecological-obligation:" + digest(node_ref),
                evidence_refs=(),
                assumption_refs=(),
                output_structure=output,
                output_digest=output_digest,
            ))
            rule_refs.append(rule_ref)
            rule_versions.append(rule_version)
            rule_digests.append(rule_digest)
            output_digests.append(output_digest)
        obligation_bindings.append(EcologicalProofObligationBinding(
            obligation_kind=kind,
            certificate_node_refs=node_refs,
            rule_refs=tuple(rule_refs),
            rule_versions=tuple(rule_versions),
            rule_digests=tuple(rule_digests),
            required_proof_refs=tuple(template.required_proof_refs),
            expected_effect=template.expected_effect,
            expected_output_digests=tuple(output_digests),
        ))

    bound_nodes = tuple(proof_reference_nodes) + tuple(obligation_nodes)
    frontier = bound_nodes
    group_nodes = []
    group_level = 0
    group_rule_ref = "rule:lcse.ecological.relation.group"
    group_rule_version = "1.0.0"
    group_rule_digest = digest({"rule_ref": group_rule_ref, "rule_version": group_rule_version})
    while len(frontier) > 16:
        next_frontier = []
        for group_index, offset in enumerate(range(0, len(frontier), 16)):
            members = frontier[offset:offset + 16]
            member_refs = tuple(item.node_ref for item in members)
            node_ref = "proof-node:ecological-relation-group:" + str(group_level) + ":" + str(group_index)
            output = {
                "structure_ref": "structure:ecological-relation-group:" + str(group_level) + ":" + str(group_index),
                "assignment": {
                    "group_level": str(group_level),
                    "group_index": str(group_index),
                    "member_node_refs_digest": digest(list(member_refs)),
                },
                "effect": "ECOLOGICAL_RELATION_ARTIFACT_GROUP:PROVEN",
            }
            group_node = ProofCertificateNodeV2(
                node_ref=node_ref,
                rule_ref=group_rule_ref,
                rule_version=group_rule_version,
                rule_digest=group_rule_digest,
                input_node_refs=member_refs,
                input_slot_refs=tuple(
                    "slot:ecological-relation-group:" + str(group_level) + ":" + str(group_index) + ":" + str(i)
                    for i, _ in enumerate(member_refs)
                ),
                claim_ref="claim:ecological-relation-group:" + str(group_level) + ":" + str(group_index),
                evidence_refs=(),
                assumption_refs=(),
                output_structure=output,
                output_digest=digest(output),
            )
            group_nodes.append(group_node)
            next_frontier.append(group_node)
        frontier = tuple(next_frontier)
        group_level += 1

    relation_root = next(
        node for node in args["relation_certificate"].nodes
        if node.node_ref == args["relation_certificate"].root_node_ref
    )
    root_output = dict(relation_root.output_structure)
    root_assignment = dict(root_output["assignment"])
    root_assignment.update(generic_assignment)
    environment_binding = args["artifact"].environment_derivation_binding
    root_assignment.update({
        "environment_derivation_binding_digest": environment_binding.content_digest,
        "environment_source_ref": environment_binding.source_ref,
        "environment_target_refs_digest": digest(list(environment_binding.target_refs)),
        "environment_parameter_boundary_digest": environment_binding.parameter_boundary_digest,
    })
    root_output["assignment"] = root_assignment
    root_rule_ref = "rule:lcse.ecological.relation.root"
    root_rule_version = "1.0.0"
    root_rule_digest = digest({"rule_ref": root_rule_ref, "rule_version": root_rule_version})
    root_node = ProofCertificateNodeV2(
        node_ref=relation_root.node_ref,
        rule_ref=root_rule_ref,
        rule_version=root_rule_version,
        rule_digest=root_rule_digest,
        input_node_refs=tuple(item.node_ref for item in frontier),
        input_slot_refs=tuple("slot:ecological-relation-root:" + str(i) for i, _ in enumerate(frontier)),
        claim_ref="claim:ecological-relation-root:" + digest(constraint.relation_ref),
        evidence_refs=(),
        assumption_refs=(),
        output_structure=root_output,
        output_digest=digest(root_output),
    )
    certificate_nodes = tuple(proof_reference_nodes) + tuple(obligation_nodes) + tuple(group_nodes) + (root_node,)
    certificate = ProofCertificateV2(
        proof_ref="proof:ecological-relation:" + digest(constraint.relation_ref),
        scope_digest=scope.scope_digest,
        root_node_ref=root_node.node_ref,
        nodes=certificate_nodes,
        evidence_refs=(),
        assumption_refs=(),
        created_at=NOW.isoformat(),
        rule_protocol_digest=rule_protocol_digest_v2(certificate_nodes),
    )
    assert certificate.validate() == ()

    artifact = EcologicalRelationProofArtifact(
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        relation_ref=constraint.relation_ref,
        relation_kind=constraint.relation_kind,
        participant_refs=participant_refs,
        relation_constraint_basis_digest=constraint.relation_constraint_basis_digest,
        proof_target_assignment_digest=constraint.proof_target_assignment_digest,
        proof_obligation_kinds=tuple(constraint.proof_obligation_kinds),
        required_proof_refs=tuple(constraint.required_proof_refs),
        scope_basis_digest=scope.relation_basis_digest,
        evidence_snapshot_digest=evidence_digest,
        rule_snapshot_digest=rule_snapshot_digest,
        certificate_digest=certificate.certificate_digest,
        obligation_bindings=tuple(obligation_bindings),
        participant_identity_bindings=participant_identity_bindings,
        proof_reference_bindings=proof_reference_bindings,
        schema_version="lcse-ecological-relation-proof/5",
        environment_derivation_binding=environment_binding,
    )
    artifact = seal_ecological_relation_proof_artifact(artifact)
    target_contract = SimpleNamespace(
        tenant_ref=scope.tenant_ref,
        scope_id=scope.scope_id,
        relation_ref=constraint.relation_ref,
        participant_refs=participant_refs,
        ecological_relation_artifact_digest=artifact.content_digest,
        relation_constraint_assignment_digest=constraint.proof_target_assignment_digest,
        expected_effect="ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN",
        required_proof_refs=tuple(constraint.required_proof_refs),
        scope_basis_digest=scope.relation_basis_digest,
        evidence_snapshot_digest=evidence_digest,
        rule_snapshot_digest=rule_snapshot_digest,
    )
    evidence_snapshot = SimpleNamespace(tenant_ref=scope.tenant_ref, snapshot_digest=evidence_digest)
    rule_snapshot = SimpleNamespace(tenant_ref=scope.tenant_ref, snapshot_digest=rule_snapshot_digest)
    issues = artifact.validate_against(
        certificate=certificate,
        constraint=constraint,
        scope_snapshot=scope,
        evidence_snapshot=evidence_snapshot,
        rule_snapshot=rule_snapshot,
        target_contract=target_contract,
    )
    if issues:
        raise AssertionError("|".join(issues))
    return artifact, certificate, target_contract, evidence_snapshot, rule_snapshot


def test_environment_derivation_schema5_artifact_is_a_complete_typed_certificate_graph():
    args = _world()
    artifact, certificate, target_contract, evidence_snapshot, rule_snapshot = _build_typed_r01_artifact(args)
    assert len(artifact.obligation_bindings) == 12
    assert artifact.schema_version == "lcse-ecological-relation-proof/5"
    denial_attestation = next(
        item for item in args["proof_reference_attestations"]
        if item.binding.proof_ref == TRANSITION_REFS[0]
    )
    denial_binding = next(
        item for item in artifact.proof_reference_bindings
        if item.proof_ref == TRANSITION_REFS[0]
    )
    assert denial_attestation.source_certificate.validate() == ()
    assert denial_binding.source_certificate_digest == denial_attestation.source_certificate.certificate_digest
    assert certificate.validate() == ()
    assert artifact.validate() == ()
    payload = {**artifact.body(), "artifact_ref": artifact.artifact_ref}
    hydrated = PostgresEcologicalRelationProofArtifactStore._artifact_from_payload(payload)
    assert hydrated.validate() == ()
    assert hydrated.content_digest == artifact.content_digest
    assert hydrated.artifact_ref == artifact.artifact_ref
    assert hydrated.environment_derivation_binding.body() == (
        artifact.environment_derivation_binding.body()
    )
    assert artifact.validate_against(
        certificate=certificate,
        constraint=args["constraint"],
        scope_snapshot=args["scope_snapshot"],
        evidence_snapshot=evidence_snapshot,
        rule_snapshot=rule_snapshot,
        target_contract=target_contract,
    ) == ()

    # The independent V6 worker must reject a schema/5 artifact whose
    # durable witness binding is tampered, before attempting source replay.
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile
    worker_profile = object.__new__(HMACReferenceTrustProfile)
    worker_profile.ecological_rule_profiles = {}
    worker_profile.ecological_proof_reference_rules = {}
    tampered_binding = replace(
        artifact.environment_derivation_binding,
        expanded_source_projection_digest="0" * 64,
    )
    tampered_artifact = replace(
        artifact, environment_derivation_binding=tampered_binding,
    )
    worker_bundle = SimpleNamespace(
        ecological_relation_artifacts=(tampered_artifact,),
        ecological_proof_reference_attestations=(),
    )
    assert worker_profile.verify_ecological_artifacts(worker_bundle) is False
    assert all(
        isinstance(value, (str, bool, int, float))
        for node in certificate.nodes
        for value in node.output_structure["assignment"].values()
    )
    args["artifact"] = artifact
    args["relation_certificate"] = certificate
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.PROVEN



def test_schema5_obligation_node_rejects_extra_unbound_proof_reference_input():
    from types import SimpleNamespace
    from lcse_nextgen.ecological_relation_replay import seal_ecological_relation_proof_artifact

    args = _world()
    artifact, certificate, target_contract, evidence_snapshot, rule_snapshot = (
        _build_typed_r01_artifact(args)
    )
    obligation = next(
        item for item in artifact.obligation_bindings
        if item.required_proof_refs
    )
    proof_node_by_ref = {
        item.proof_ref: item.certificate_node_ref
        for item in artifact.proof_reference_bindings
    }
    extra_proof_ref = next(
        ref for ref in artifact.required_proof_refs
        if ref not in obligation.required_proof_refs
    )
    extra_node_ref = proof_node_by_ref[extra_proof_ref]
    target_node_ref = obligation.certificate_node_refs[0]
    target_node = next(
        item for item in certificate.nodes if item.node_ref == target_node_ref
    )
    tampered_node = replace(
        target_node,
        input_node_refs=tuple(sorted((*target_node.input_node_refs, extra_node_ref))),
        input_slot_refs=tuple(
            "slot:tampered-obligation-input:" + str(index)
            for index in range(len(target_node.input_node_refs) + 1)
        ),
    )
    tampered_nodes = tuple(
        tampered_node if item.node_ref == target_node_ref else item
        for item in certificate.nodes
    )
    tampered_certificate = replace(
        certificate,
        nodes=tampered_nodes,
        rule_protocol_digest=rule_protocol_digest_v2(tampered_nodes),
    )
    tampered_artifact = seal_ecological_relation_proof_artifact(replace(
        artifact,
        certificate_digest=tampered_certificate.certificate_digest,
        artifact_ref="",
    ))
    tampered_target_contract = SimpleNamespace(
        **{
            **vars(target_contract),
            "ecological_relation_artifact_digest": tampered_artifact.content_digest,
        }
    )
    issues = tampered_artifact.validate_against(
        certificate=tampered_certificate,
        constraint=args["constraint"],
        scope_snapshot=args["scope_snapshot"],
        evidence_snapshot=evidence_snapshot,
        rule_snapshot=rule_snapshot,
        target_contract=tampered_target_contract,
    )
    assert "ECOLOGICAL_PROOF_ARTIFACT_CERTIFICATE_NODE_BINDING_MISMATCH" in issues


def test_candidate_r01_schema5_stays_inconclusive_until_schema7_element_proofs():
    """Legacy R01 artifacts cannot pass candidate replay without A10-3 evidence."""
    from lcse_nextgen.ecological_relation_semantics import (
        verify_ecological_relation_semantics,
    )
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationAvailability, ecological_relation_availability,
    )

    args = _world()
    artifact, certificate, _target_contract, _evidence_snapshot, _rule_snapshot = (
        _build_typed_r01_artifact(args)
    )
    args["artifact"] = artifact
    args["relation_certificate"] = certificate

    # The same typed artifact is sufficient for the private semantic kernel
    # to establish its bounded fixture result; this is deliberately not a
    # public availability decision.
    private_result = _environment_derivation_semantics(**args)
    assert private_result.status is EcologicalRelationSemanticStatus.PROVEN

    # The legacy schema5 private evaluator is not an acceptance result.
    # Candidate verification requires schema7 element-denial attestations;
    # public verification additionally requires formalized availability.
    candidate_result = verify_ecological_relation_semantics(
        **args, allow_unformalized_candidate=True,
    )
    assert candidate_result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert candidate_result.issues == (
        "ECOLOGICAL_R01_SCHEMA7_ELEMENT_COUNTERFACTUAL_PROOFS_REQUIRED",
    )
    public_result = verify_ecological_relation_semantics(**args)
    assert public_result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert public_result.issues == (
        "ECOLOGICAL_R01_SCHEMA7_ELEMENT_COUNTERFACTUAL_PROOFS_REQUIRED",
    )
    # R01 is formally registered, but the legacy schema5 artifact remains
    # inadmissible because it lacks the complete A10-3 element-denial proof set.
    assert ecological_relation_availability(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION
    ) is EcologicalRelationAvailability.FORMALIZED




def test_counterfactual_frame_binds_exact_denied_target_and_evidence_projection():
    from lcse_nextgen.proof_replay_bundle import EcologicalCounterfactualFrameV1

    args, support = _world(with_test_support=True)
    base_scope = args["scope_snapshot"]
    counterfactual_scope = support["denial_scope"]
    evidence_snapshot = support["counterfactual_snapshot"]
    projection = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        evidence_snapshot,
        claim_ids=counterfactual_scope.claim_refs,
        scope_id=counterfactual_scope.scope_id,
    )
    assert projection.validate() == ()
    assert tuple(
        (item.evidence_ref, item.status, item.valid_from,
         "",
         item.claim_ref, item.scope_ref)
        for item in projection.entries
    ) == tuple(
        (item.evidence_ref, item.status, item.valid_from,
         "",
         item.claim_ref, item.scope_ref)
        for item in counterfactual_scope.evidence_domain.entries
    )
    assert projection.evaluated_at == counterfactual_scope.evidence_domain.evaluated_at
    frame = EcologicalCounterfactualFrameV1(
        relation_ref=RELATION_REF,
        denied_target_ref="object:b",
        base_scope_digest=base_scope.scope_digest,
        scope_snapshot_ref="open-domain-scope-sha256:" + counterfactual_scope.scope_digest,
        scope_snapshot=counterfactual_scope,
        evidence_snapshot=evidence_snapshot,
    )

    assert frame.validate() == ()
    assert "object:b" in {
        item.object_ref for item in base_scope.object_domain.entries
    }
    assert "object:b" not in {
        item.object_ref for item in counterfactual_scope.object_domain.entries
    }

    target_not_removed = replace(
        frame,
        scope_snapshot=base_scope,
        scope_snapshot_ref="open-domain-scope-sha256:" + base_scope.scope_digest,
    )
    assert "ECOLOGICAL_COUNTERFACTUAL_FRAME_DENIED_TARGET_REMAINS" in (
        target_not_removed.validate()
    )

    wrong_relation_frame = replace(frame, relation_ref="not-a-relation")
    assert "ECOLOGICAL_COUNTERFACTUAL_FRAME_RELATION_REF_INVALID" in (
        wrong_relation_frame.validate()
    )



def test_schema5_artifact_rejects_noncanonical_partial_r01_constraint():
    args = _world()
    artifact, certificate, target_contract, evidence_snapshot, rule_snapshot = (
        _build_typed_r01_artifact(args)
    )
    from lcse_nextgen.relation_semantics import ecological_relation_assignment_digest

    partial_obligations = ("PARTICIPANT_P_ID_VALID",)
    constraint = args["constraint"]
    forged_constraint = replace(
        constraint,
        proof_obligation_kinds=partial_obligations,
        proof_target_assignment_digest=ecological_relation_assignment_digest(
            constraint.relation_kind,
            constraint.relation_constraint_basis_digest,
            partial_obligations,
            constraint.required_proof_refs,
            constraint.relation_constraint_element_bindings,
            constraint.environment_parameter_ref,
            constraint.environment_parameter_proof_ref,
            constraint.parameter_boundary_digest,
            constraint.environment_parameter_boundary,
        ),
    )
    issues = artifact.validate_against(
        certificate=certificate,
        constraint=forged_constraint,
        scope_snapshot=args["scope_snapshot"],
        evidence_snapshot=evidence_snapshot,
        rule_snapshot=rule_snapshot,
        target_contract=target_contract,
    )
    assert (
        "ECOLOGICAL_PROOF_ARTIFACT_R01_CANONICAL_OBLIGATION_SET_INCOMPLETE"
        in issues
    )


def _replace_relation_obligation_witness(args, obligation_kind, subject_ref, mutate):
    artifact = args["artifact"]
    certificate = args["relation_certificate"]
    binding = next(
        item for item in artifact.obligation_bindings
        if item.obligation_kind == obligation_kind
    )
    nodes = list(certificate.nodes)
    node_index = next(
        index for index, node in enumerate(nodes)
        if node.node_ref in binding.certificate_node_refs
        and {
            key.removeprefix("environment_obligation_witness_"): value
            for key, value in node.output_structure["assignment"].items()
            if key.startswith("environment_obligation_witness_")
        }.get("subject_ref") == subject_ref
    )
    node = nodes[node_index]
    output = dict(node.output_structure)
    assignment = dict(output["assignment"])
    witness = {
        key.removeprefix("environment_obligation_witness_"): value
        for key, value in assignment.items()
        if key.startswith("environment_obligation_witness_")
    }
    for key in tuple(assignment):
        if key.startswith("environment_obligation_witness_"):
            assignment.pop(key)
    mutate(witness)
    assignment.update({
        "environment_obligation_witness_" + key: value
        for key, value in witness.items()
    })
    output["assignment"] = assignment
    nodes[node_index] = SimpleNamespace(
        node_ref=node.node_ref,
        input_node_refs=getattr(node, "input_node_refs", ()),
        output_structure=output,
        output_digest=digest(output),
    )
    args["relation_certificate"] = SimpleNamespace(
        root_node_ref=certificate.root_node_ref,
        nodes=tuple(nodes),
        validate=certificate.validate,
    )


def test_environment_denial_certificate_references_signed_identity_and_replays_counterfactual():
    args, support = _world(with_test_support=True)
    certificate = support["denial_certificate"]
    assert certificate.validate() == ()
    identity_reference_node, denial_node = certificate.nodes
    assert identity_reference_node.output_structure["assignment"]["source_kind"] == "P_ID_RECEIPT"
    assert identity_reference_node.output_structure["assignment"]["proof_ref"] == (
        "proof:p-id:" + support["expanded_identity_record_a"].receipt.receipt_ref.removeprefix(
            "p-id-receipt-sha256:"
        )
    )
    assert denial_node.node_kind == "P_ID_COUNTERFACTUAL_DENIAL"
    assert denial_node.input_node_refs == (identity_reference_node.node_ref,)

    # The original identity is independently replayed in its own frozen frame;
    # the denial certificate carries a typed receipt reference, not an identity
    # leaf that would be incorrectly re-run under the counterfactual scope.
    identity_issues = support["expanded_service"].verify_record(
        scope=args["scope_snapshot"],
        evidence_snapshot=support["evidence_snapshot"],
        receipt_ref=support["expanded_identity_record_a"].receipt.receipt_ref,
        now=NOW,
    )
    assert identity_issues == ()

    denial_verifier = PIdIdentityProofNodeVerifier(support["denial_service"])
    witness = support["denial_witness"]
    denial_result = denial_verifier.verify_counterfactual_denial(
        scope_snapshot=support["denial_scope"],
        evidence_snapshot=support["counterfactual_snapshot"],
        source_ref="object:a",
        denied_target_ref="object:b",
        denial_evidence_refs=support["denial_evidence_refs"],
        selected_predicate_refs=support["selected_predicate_refs"],
        expected_candidate_language_digest=(
            support["expanded_identity_record_a"].receipt.candidate_language_digest
        ),
        expected_projection_digest=support["denial_projection"].projection_digest,
        expected_truth_table_digest=digest(witness.body()["truth_table"]),
        expected_contract_ref=support["denial_contract"].contract_ref,
        expected_relation_ref=RELATION_REF,
        now=NOW,
    )
    assert denial_result.status == "PROVEN", denial_result

    from copy import copy
    node_identity_service = copy(support["expanded_service"])
    node_identity_service.projector = support["denial_service"].projector
    source_identity_verifier = PIdIdentityProofNodeVerifier(node_identity_service)
    source_claim = next(
        item for item in support["counterfactual_snapshot"].claims
        if item.claim_id == denial_node.claim_ref
    )
    typed_node_result = source_identity_verifier.verify_counterfactual_denial_node(
        denial_node,
        identity_reference_node,
        scope_snapshot=support["denial_scope"],
        evidence_snapshot=support["counterfactual_snapshot"],
        claim=source_claim,
        now=NOW,
    )
    assert typed_node_result.status == "PROVEN", typed_node_result



def test_counterfactual_denial_recomputes_with_existing_p_id_projector():
    args, support = _world(with_test_support=True)
    verifier = PIdIdentityProofNodeVerifier(support["denial_service"])
    witness = args["artifact"].environment_derivation_binding.denial_witness_bindings[0]
    result = verifier.verify_counterfactual_denial(
        scope_snapshot=support["denial_scope"],
        evidence_snapshot=support["counterfactual_snapshot"],
        source_ref="object:a",
        denied_target_ref="object:b",
        denial_evidence_refs=support["denial_evidence_refs"],
        selected_predicate_refs=support["selected_predicate_refs"],
        expected_candidate_language_digest=support["expanded_projection"].candidate_language_digest,
        expected_projection_digest=support["denial_projection"].projection_digest,
        expected_truth_table_digest=digest(witness.witness_body["truth_table"]),
        expected_contract_ref=support["denial_contract"].contract_ref,
        now=NOW,
    )
    assert result.status == "PROVEN", result
    assert result.false_predicate_refs
    assert result.projection_digest == support["denial_projection"].projection_digest


def test_counterfactual_denial_rejects_wrong_target_provenance():
    _args, support = _world(with_test_support=True)
    verifier = PIdIdentityProofNodeVerifier(support["denial_service"])
    result = verifier.verify_counterfactual_denial(
        scope_snapshot=support["denial_scope"],
        evidence_snapshot=support["counterfactual_snapshot"],
        source_ref="object:a",
        denied_target_ref="object:other",
        denial_evidence_refs=support["denial_evidence_refs"],
        selected_predicate_refs=support["selected_predicate_refs"],
        expected_candidate_language_digest=support["expanded_projection"].candidate_language_digest,
        expected_projection_digest=support["denial_projection"].projection_digest,
        expected_truth_table_digest=digest(support["witness_body"]["truth_table"]),
        expected_contract_ref=support["denial_contract"].contract_ref,
        now=NOW,
    )
    assert result.status == "REJECTED", result


def test_environment_denial_witness_uses_v6_source_receipt_without_embedded_snapshot():
    args, support = _world(with_test_support=True)
    attestation = _transition_attestation(args)
    typed_fields = dict(vars(attestation))
    # Schema/3 local proof attestations intentionally do not duplicate the
    # source EvidenceStoreSnapshot; the V6 PASS receipt and certificate bind it.
    typed_fields["source_evidence_snapshot"] = None
    typed_attestation = SimpleNamespace(**typed_fields)
    witness_body = (
        args["artifact"].environment_derivation_binding
        .denial_witness_bindings[0].witness_body
    )
    verified, issue = _verify_environment_denial_witness(
        typed_attestation,
        source_ref="object:a",
        target_ref="object:b",
        boundary=support["boundary"],
        expanded_scope=args["scope_snapshot"],
        expanded_universe=support["expanded_universe"],
        expanded_projection=support["expanded_projection"],
        witness_body=witness_body,
    )
    assert (verified, issue) == (True, "")






def _build_candidate_r01_v2_element_with_real_projections(args, support):
    from lcse_nextgen.ecological_relation_semantics import _projection_digest
    from lcse_nextgen.relation_semantics import EcologicalRelationConstraintElementProofInputV2

    constraint = args["constraint"]
    original_element = constraint.relation_constraint_element_bindings[0]
    participant_projections = {
        "object:a": support["expanded_source_projection"],
        "object:b": support["expanded_target_projection"],
    }
    projection_digests = tuple(sorted(
        (participant_ref, _projection_digest(projection))
        for participant_ref, projection in participant_projections.items()
    ))
    boundary_bindings = tuple(sorted({
        (
            participant_ref,
            predicate_ref if predicate_ref.startswith("predicate:")
            else "predicate:" + predicate_ref,
        )
        for participant_ref, projection in participant_projections.items()
        for predicate_ref in projection.selected
    }))
    # Neither the existing target-removal frame nor its denial certificate is
    # an element-denial frame. Keep explicit, domain-separated pending digests
    # until the A10-3 counterfactual frame and its independent P_id replay exist.
    # These placeholders are structural inputs only and cannot satisfy semantic
    # recomputation or source-attestation closure.
    element_denial_frame_ref = digest({
        "schema": "r01-element-denial-frame-pending/1",
        "relation_ref": constraint.relation_ref,
        "constraint_ref": original_element.constraint_ref,
        "ca_participant_refs": [support["denial_witness"].source_ref],
        "participant_projection_digests": list(projection_digests),
    })
    counterfactual_scope_digest = digest({
        "schema": "r01-element-denial-scope-pending/1",
        "frame_ref": element_denial_frame_ref,
    })
    counterfactual_evidence_digest = digest({
        "schema": "r01-element-denial-evidence-pending/1",
        "frame_ref": element_denial_frame_ref,
    })
    counterfactual_object_domain_digest = digest({
        "schema": "r01-element-denial-object-domain-pending/1",
        "frame_ref": element_denial_frame_ref,
    })
    counterfactual_constraint_basis_digest = digest({
        "schema": "r01-element-denial-constraint-basis-pending/1",
        "frame_ref": element_denial_frame_ref,
    })
    # The environment-transition denial (A denies derived target B) is a
    # separate obligation from A10-3 element denial (deny this exact R(S_n)
    # element and independently collapse participant A's P_id identity).
    element_p_id_denial_proof_ref = "proof:r01:element-p-id-denial:object-a"
    return EcologicalRelationConstraintElementProofInputV2.create(
        relation_ref=constraint.relation_ref,
        constraint_ref=original_element.constraint_ref,
        constraint_rule_ref="rule:lcse.r01.environment-derivation.element",
        constraint_rule_version="1.0.0",
        constraint_rule_digest=digest({
            "rule_ref": "rule:lcse.r01.environment-derivation.element",
            "rule_snapshot_digest": support["rule_snapshot_digest"],
        }),
        participant_projection_digests=projection_digests,
        source_boundary_bindings=boundary_bindings,
        constraint_proof_ref=original_element.constraint_proof_ref,
        minimality_proof_ref=original_element.minimality_proof_ref,
        non_substitution_proof_ref=original_element.non_substitution_proof_ref,
        candidate_language_digest=support["expanded_source_projection"].candidate_language_digest,
        counterfactual_scope_digest=counterfactual_scope_digest,
        counterfactual_evidence_snapshot_digest=counterfactual_evidence_digest,
        counterfactual_object_domain_digest=counterfactual_object_domain_digest,
        counterfactual_relation_constraint_basis_digest=(
            counterfactual_constraint_basis_digest
        ),
        remaining_element_refs=(),
        ca_participant_refs=(support["denial_witness"].source_ref,),
        p_id_denial_proof_refs=(element_p_id_denial_proof_ref,),
        substitute_candidate_refs=(),
        p_id_denial_subject_bindings=((
            element_p_id_denial_proof_ref,
            support["denial_witness"].source_ref,
        ),),
    )


def test_r01_v2_element_contract_uses_real_projections_and_separates_denial_obligations():
    from lcse_nextgen.ecological_relation_semantics import _projection_digest
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationProofInputs,
        EcologicalRelationPreconditionStatus,
        build_ecological_relation_constraint,
        resolve_ecological_relation_preconditions,
    )

    args, support = _world(with_test_support=True)
    element = _build_candidate_r01_v2_element_with_real_projections(args, support)
    assert element.validate() == ()
    assert element.participant_projection_digests == tuple(sorted((
        ("object:a", _projection_digest(support["expanded_source_projection"])),
        ("object:b", _projection_digest(support["expanded_target_projection"])),
    )))
    assert element.counterfactual_scope_digest != support["denial_scope"].scope_digest
    assert element.counterfactual_evidence_snapshot_digest != (
        support["counterfactual_snapshot"].snapshot_digest
    )
    assert element.counterfactual_relation_constraint_basis_digest != (
        args["constraint"].relation_constraint_basis_digest
    )
    environment_denial_root = next(
        item for item in support["denial_certificate"].nodes
        if item.node_ref == support["denial_certificate"].root_node_ref
    )
    environment_denial_assignment = environment_denial_root.output_structure["assignment"]
    assert environment_denial_assignment["source_ref"] == "object:a"
    assert environment_denial_assignment["denied_target_ref"] == "object:b"
    assert element.p_id_denial_proof_refs == (
        "proof:r01:element-p-id-denial:object-a",
    )
    assert element.p_id_denial_proof_refs != (
        support["denial_certificate"].proof_ref,
    )
    assert element.p_id_denial_subject_bindings == ((
        "proof:r01:element-p-id-denial:object-a",
        "object:a",
    ),)

    relation_inputs = {
        **support["relation_inputs"],
        "relation_ref": args["constraint"].relation_ref,
        "relation_constraint_element_bindings": (element,),
        "relation_constraint_proof_refs": (element.constraint_proof_ref,),
    }
    preconditions = resolve_ecological_relation_preconditions(
        EcologicalRelationProofInputs(**relation_inputs)
    )
    assert preconditions.status is EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK, (
        preconditions.issues,
    )
    upgraded_constraint = build_ecological_relation_constraint(
        preconditions,
        constraint_ref=args["constraint"].constraint_ref,
        relation_ref=args["constraint"].relation_ref,
        participant_refs=args["constraint"].participant_refs,
        proof_target_contract_ref=args["constraint"].proof_target_contract_ref,
    )
    upgraded_scope = replace(
        args["scope_snapshot"],
        relation_constraints=(upgraded_constraint,),
    )
    # Scope validation passes the canonical graph domain into the constraint
    # validator; do not call EcologicalRelationConstraint.validate without it.
    assert upgraded_scope.validate() == ()


def test_schema8_witness_manifest_verifier_binds_each_subject_to_its_proof_node():
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalRelationObligationWitnessEntryV1,
        EcologicalRelationObligationWitnessManifestV1,
    )
    from lcse_nextgen.ecological_relation_semantics import (
        _verify_environment_obligation_witness,
    )

    args = _world()
    constraint = args["constraint"]
    scope = args["scope_snapshot"]
    environment_binding = args["artifact"].environment_derivation_binding
    participants = tuple(sorted(constraint.participant_refs))
    elements = tuple(sorted(
        item.constraint_ref for item in constraint.relation_constraint_element_bindings
    ))
    raw_witnesses = args["artifact"].obligation_witness_payloads
    frame_keys = {
        "schema", "relation_ref", "scope_basis_digest",
        "evidence_snapshot_digest", "rule_snapshot_digest",
        "parameter_boundary_digest", "source_ref",
        "relation_constraint_basis_digest", "proof_target_assignment_digest",
        "obligation_kind", "subject_ref",
    }
    entries = tuple(sorted((
        EcologicalRelationObligationWitnessEntryV1(
            obligation_kind=witness["obligation_kind"],
            subject_ref=witness["subject_ref"],
            facts=tuple(sorted(
                (key, value) for key, value in witness.items()
                if key not in frame_keys
            )),
        )
        for witness in raw_witnesses
    ), key=lambda item: (item.obligation_kind, item.subject_ref)))
    manifest = EcologicalRelationObligationWitnessManifestV1(
        relation_ref=constraint.relation_ref,
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        scope_basis_digest=scope.relation_basis_digest,
        evidence_snapshot_digest=args["evidence_snapshot_digest"],
        rule_snapshot_digest=dict(scope.parameter_digests)["rule_snapshot"],
        relation_constraint_basis_digest=constraint.relation_constraint_basis_digest,
        parameter_boundary_digest=constraint.parameter_boundary_digest,
        source_ref=environment_binding.source_ref,
        participant_refs=participants,
        element_refs=elements,
        entries=entries,
    )
    assert manifest.validate() == ()
    assert manifest.validate_r01_coverage() == ()

    element = constraint.relation_constraint_element_bindings[0]
    proof_role_subject = {}
    for participant_ref, proof_ref in zip(participants, INDEPENDENCE_REFS):
        proof_role_subject[("PARTICIPANT_IDENTITY_INDEPENDENCE", participant_ref)] = (
            proof_ref, "R01_PARTICIPANT_IDENTITY_INDEPENDENCE",
        )
    for participant_ref, proof_ref in zip(participants, TARGET_INDEPENDENCE_REFS):
        proof_role_subject[("TARGETS_INDEPENDENT", participant_ref)] = (
            proof_ref, "R01_TARGET_IDENTITY_INDEPENDENCE",
        )
    proof_role_subject.update({
        ("R_SN_DERIVED_FROM_PARTICIPANT_P_ID", element.constraint_ref): (
            element.constraint_proof_ref, "R01_RSN_ELEMENT_ESTABLISHMENT",
        ),
        ("RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED", element.constraint_ref): (
            element.constraint_proof_ref, "R01_RSN_ELEMENT_ESTABLISHMENT",
        ),
        ("RELATION_CONSTRAINT_ELEMENTS_MINIMAL", element.constraint_ref): (
            element.minimality_proof_ref, "R01_RSN_ELEMENT_DENIAL_COLLAPSE",
        ),
        ("RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE", element.constraint_ref): (
            element.non_substitution_proof_ref, "R01_RSN_ELEMENT_NON_SUBSTITUTION",
        ),
        ("SOURCE_CORE_PRESERVED", environment_binding.source_ref): (
            SOURCE_CORE_REF, "R01_SOURCE_CORE_PRESERVATION",
        ),
        ("SOURCE_NON_ALIENATION", environment_binding.source_ref): (
            NON_ALIENATION_REF, "R01_SOURCE_NON_ALIENATION",
        ),
    })

    proof_bindings = []
    nodes_by_kind = {}
    expected_digests_by_kind = {}
    for index, witness in enumerate(sorted(
        raw_witnesses,
        key=lambda item: (item["obligation_kind"], item["subject_ref"]),
    )):
        key = (witness["obligation_kind"], witness["subject_ref"])
        proof_ref, role = proof_role_subject[key]
        proof_node_ref = "proof-node:schema8:witness-source:" + digest(proof_ref)[:20]
        node_ref = "proof-node:schema8:witness:" + f"{index:02d}"
        proof_bindings.append(SimpleNamespace(
            proof_ref=proof_ref,
            certificate_node_ref=proof_node_ref,
            semantic_role=role,
            subject_ref=witness["subject_ref"],
            obligation_witness_manifest_digest=manifest.content_digest,
        ))
        output = {
            "structure_ref": "structure:ecological-obligation:" + witness["obligation_kind"].lower(),
            "assignment": {
                "obligation_kind": witness["obligation_kind"],
                "environment_obligation_witness_manifest_digest": manifest.content_digest,
                "environment_obligation_witness_subject_ref": witness["subject_ref"],
            },
            "effect": "ECOLOGICAL_OBLIGATION:" + witness["obligation_kind"] + ":PROVEN",
        }
        node = SimpleNamespace(
            node_ref=node_ref,
            input_node_refs=(proof_node_ref,),
            output_structure=output,
            output_digest=digest(output),
        )
        nodes_by_kind.setdefault(witness["obligation_kind"], []).append(node)
        expected_digests_by_kind.setdefault(witness["obligation_kind"], []).append(node.output_digest)

    obligation_bindings = tuple(
        SimpleNamespace(
            obligation_kind=kind,
            certificate_node_refs=tuple(item.node_ref for item in nodes),
            expected_output_digests=tuple(expected_digests_by_kind[kind]),
        )
        for kind, nodes in sorted(nodes_by_kind.items())
    )
    artifact = SimpleNamespace(
        schema_version="lcse-ecological-relation-proof/8",
        relation_ref=constraint.relation_ref,
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        scope_basis_digest=scope.relation_basis_digest,
        evidence_snapshot_digest=args["evidence_snapshot_digest"],
        rule_snapshot_digest=dict(scope.parameter_digests)["rule_snapshot"],
        relation_constraint_basis_digest=constraint.relation_constraint_basis_digest,
        proof_target_assignment_digest=constraint.proof_target_assignment_digest,
        participant_refs=participants,
        obligation_witness_manifest=manifest,
        obligation_bindings=obligation_bindings,
        proof_reference_bindings=tuple(proof_bindings),
    )
    certificate = SimpleNamespace(nodes=tuple(
        node for nodes in nodes_by_kind.values() for node in nodes
    ))

    for witness in raw_witnesses:
        assert _verify_environment_obligation_witness(
            artifact, certificate, witness,
        ) is True

    first_entry = manifest.entries[0]
    changed_facts = dict(first_entry.facts)
    changed_key = next(iter(changed_facts))
    changed_facts[changed_key] = digest({"tampered": changed_facts[changed_key]})
    changed_entry = replace(first_entry, facts=tuple(sorted(changed_facts.items())))
    tampered_manifest = replace(
        manifest,
        entries=tuple(sorted(
            (changed_entry, *manifest.entries[1:]),
            key=lambda item: (item.obligation_kind, item.subject_ref),
        )),
    )
    tampered_artifact = SimpleNamespace(
        **{
            **vars(artifact),
            "obligation_witness_manifest": tampered_manifest,
        }
    )
    # A manifest-only mutation no longer matches any node bound to the old
    # digest, so the verifier returns INCONCLUSIVE (None), never PROVEN.
    assert _verify_environment_obligation_witness(
        tampered_artifact, certificate, raw_witnesses[0],
    ) is None

    # Even if an attacker recomputes every outer digest and rebinds the graph
    # to the forged manifest, the independently supplied expected witness facts
    # still disagree and the verifier must reject it.
    tampered_bindings = tuple(
        SimpleNamespace(
            **{
                **vars(item),
                "obligation_witness_manifest_digest": tampered_manifest.content_digest,
            }
        )
        for item in artifact.proof_reference_bindings
    )
    tampered_nodes = []
    tampered_node_digests = {}
    for node in certificate.nodes:
        output = dict(node.output_structure)
        assignment = dict(output["assignment"])
        assignment["environment_obligation_witness_manifest_digest"] = (
            tampered_manifest.content_digest
        )
        output["assignment"] = assignment
        node_digest = digest(output)
        tampered_nodes.append(SimpleNamespace(
            node_ref=node.node_ref,
            input_node_refs=node.input_node_refs,
            output_structure=output,
            output_digest=node_digest,
        ))
        tampered_node_digests[node.node_ref] = node_digest
    tampered_obligation_bindings = tuple(
        SimpleNamespace(
            obligation_kind=item.obligation_kind,
            certificate_node_refs=item.certificate_node_refs,
            expected_output_digests=tuple(
                tampered_node_digests[node_ref]
                for node_ref in item.certificate_node_refs
            ),
        )
        for item in artifact.obligation_bindings
    )
    fully_rebound_artifact = SimpleNamespace(
        **{
            **vars(artifact),
            "obligation_witness_manifest": tampered_manifest,
            "proof_reference_bindings": tampered_bindings,
            "obligation_bindings": tampered_obligation_bindings,
        }
    )
    fully_rebound_certificate = SimpleNamespace(nodes=tuple(tampered_nodes))
    tampered_expected_witness = next(
        item for item in raw_witnesses
        if item["obligation_kind"] == first_entry.obligation_kind
        and item["subject_ref"] == first_entry.subject_ref
    )
    assert _verify_environment_obligation_witness(
        fully_rebound_artifact,
        fully_rebound_certificate,
        tampered_expected_witness,
    ) is False


def test_environment_derivation_recomputes_source_p_id_preservation_and_target_independence():
    args = _world()
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.PROVEN, result.issues
    assert dict(result.participant_extensions) == {
        "object:a": ("object:a",),
        "object:b": ("object:b",),
    }
    assert len(result.proof_digest) == 64


def test_environment_derivation_is_inconclusive_without_baseline_attestation():
    args = _world()
    args["proof_reference_attestations"] = tuple(
        item for item in args["proof_reference_attestations"]
        if not item.parent_proof_ref
    )
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert "BASELINE_P_ID_ATTESTATION_NOT_UNIQUE" in result.issues[0]


def test_environment_derivation_rejects_a_tampered_environment_parameter_proof():
    args = _world()
    attestations = list(args["proof_reference_attestations"])
    env = next(
        item for item in attestations
        if item.binding.proof_ref == ENV_PARAMETER_PROOF_REF
    )
    root = env.source_certificate.nodes[0]
    bad_assignment = dict(root.output_structure["assignment"])
    bad_assignment["parameter_boundary_digest"] = "0"*64
    bad_root = SimpleNamespace(
        node_ref=root.node_ref,
        output_structure={"assignment": bad_assignment},
    )
    env.source_certificate = SimpleNamespace(
        root_node_ref=bad_root.node_ref, nodes=(bad_root,),
    )
    args["proof_reference_attestations"] = tuple(attestations)
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.REJECTED
    assert "PARAMETER_PROOF_BOUNDARY_ASSIGNMENT_MISMATCH" in result.issues[0]


def _transition_attestation(args):
    return next(
        item for item in args["proof_reference_attestations"]
        if item.binding.proof_ref == TRANSITION_REFS[0]
    )


def _replace_transition_witness(args, witness, *, source_scope=None):
    attestation = _transition_attestation(args)
    root = attestation.source_certificate.nodes[0]
    assignment = dict(root.output_structure["assignment"])
    assignment["environment_denial_witness_digest"] = digest(witness.body())
    durable = args["artifact"].environment_derivation_binding
    args["artifact"].environment_derivation_binding = replace(
        durable,
        denial_witness_bindings=(
            EcologicalEnvironmentDenialProofBinding(
                target_ref="object:b",
                proof_ref=TRANSITION_REFS[0],
                witness_body=witness.body(),
            ),
        ),
    )
    replacement_root = SimpleNamespace(
        node_ref=root.node_ref,
        output_structure={"assignment": assignment},
    )
    replacement = SimpleNamespace(
        **{
            **vars(attestation),
            "source_certificate": SimpleNamespace(
                root_node_ref=replacement_root.node_ref,
                nodes=(replacement_root,),
            ),
            "source_scope_snapshot": source_scope or attestation.source_scope_snapshot,
        }
    )
    args["proof_reference_attestations"] = tuple(
        replacement if item is attestation else item
        for item in args["proof_reference_attestations"]
    )


def _rebuild_denial_witness(witness, **changes):
    fields = (
        "source_ref", "target_ref", "parameter_ref", "boundary_digest",
        "counterfactual_scope_digest", "counterfactual_evidence_snapshot_digest",
        "candidate_language_digest", "selected_predicate_refs", "universe",
        "truth_table", "denial_evidence_refs",
    )
    values = {name: getattr(witness, name) for name in fields}
    values.update(changes)
    return EcologicalEnvironmentDenialWitnessV1.create(**values)


def test_environment_derivation_rejects_counterfactual_witness_digest_tampering():
    args = _world()
    attestation = _transition_attestation(args)
    root = attestation.source_certificate.nodes[0]
    witness = EcologicalEnvironmentDenialWitnessV1.from_body(
        args["artifact"].environment_derivation_binding.denial_witness_bindings[0].witness_body
    )
    _replace_transition_witness(
        args, replace(witness, witness_digest="0" * 64),
    )
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.REJECTED
    assert "COUNTERFACTUAL_CA_WITNESS_INVALID" in result.issues[0]


def test_environment_derivation_keeps_unknown_counterfactual_truth_inconclusive():
    args = _world()
    attestation = _transition_attestation(args)
    root = attestation.source_certificate.nodes[0]
    witness = EcologicalEnvironmentDenialWitnessV1.from_body(
        args["artifact"].environment_derivation_binding.denial_witness_bindings[0].witness_body
    )
    rows = []
    for candidate_ref, values in witness.truth_table:
        table = dict(values)
        if candidate_ref == witness.selected_predicate_refs[0]:
            table[witness.source_ref] = FourValue.UNKNOWN
        rows.append((candidate_ref, tuple((ref, table[ref]) for ref in witness.universe)))
    unknown_witness = _rebuild_denial_witness(
        witness, truth_table=tuple(rows),
    )
    _replace_transition_witness(args, unknown_witness)
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert "COUNTERFACTUAL_P_ID_TRUTH_TABLE_NOT_CLOSED" in result.issues[0]


def test_environment_derivation_reports_conflict_for_counterfactual_truth_conflict():
    args = _world()
    attestation = _transition_attestation(args)
    root = attestation.source_certificate.nodes[0]
    witness = EcologicalEnvironmentDenialWitnessV1.from_body(
        args["artifact"].environment_derivation_binding.denial_witness_bindings[0].witness_body
    )
    rows = []
    for candidate_ref, values in witness.truth_table:
        table = dict(values)
        if candidate_ref == witness.selected_predicate_refs[0]:
            table[witness.source_ref] = FourValue.CONFLICT
        rows.append((candidate_ref, tuple((ref, table[ref]) for ref in witness.universe)))
    conflict_witness = _rebuild_denial_witness(
        witness, truth_table=tuple(rows),
    )
    _replace_transition_witness(args, conflict_witness)

    result = _environment_derivation_semantics(**args)

    assert result.status is EcologicalRelationSemanticStatus.CONFLICT
    assert "COUNTERFACTUAL_P_ID_TRUTH_TABLE_CONFLICT" in result.issues[0]


def test_environment_derivation_rejects_counterfactual_scope_anchor_drift():
    args = _world()
    attestation = _transition_attestation(args)
    root = attestation.source_certificate.nodes[0]
    witness = EcologicalEnvironmentDenialWitnessV1.from_body(
        args["artifact"].environment_derivation_binding.denial_witness_bindings[0].witness_body
    )
    drifted_scope = SimpleNamespace(
        **{
            **vars(attestation.source_scope_snapshot),
            "rank_ref": "rank:counterfactual-drift",
            "scope_digest": digest({
                "prior_scope_digest": attestation.source_scope_snapshot.scope_digest,
                "rank_ref": "rank:counterfactual-drift",
            }),
        }
    )
    drifted_witness = _rebuild_denial_witness(
        witness, counterfactual_scope_digest=drifted_scope.scope_digest,
    )
    _replace_transition_witness(
        args, drifted_witness, source_scope=drifted_scope,
    )
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.REJECTED
    assert "COUNTERFACTUAL_SCOPE_ANCHOR_MISMATCH" in result.issues[0]


def test_environment_derivation_rejects_counterfactual_denial_evidence_out_of_snapshot():
    args = _world()
    attestation = _transition_attestation(args)
    root = attestation.source_certificate.nodes[0]
    witness = EcologicalEnvironmentDenialWitnessV1.from_body(
        args["artifact"].environment_derivation_binding.denial_witness_bindings[0].witness_body
    )
    forged_witness = _rebuild_denial_witness(
        witness, denial_evidence_refs=("evidence:not-in-frozen-snapshot",),
    )
    _replace_transition_witness(args, forged_witness)
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.REJECTED
    assert "COUNTERFACTUAL_DENIAL_EVIDENCE_OUT_OF_SCOPE" in result.issues[0]


def test_environment_derivation_rejects_root_certificate_claim_not_matching_recomputed_relation():
    args = _world()
    certificate = args["relation_certificate"]
    root = certificate.nodes[0]
    assignment = dict(root.output_structure["assignment"])
    assignment["relation_valid"] = False
    forged_root = SimpleNamespace(
        node_ref=root.node_ref,
        input_node_refs=getattr(root, "input_node_refs", ()),
        output_structure={
            **root.output_structure,
            "assignment": assignment,
        },
        output_digest=digest({
            **root.output_structure,
            "assignment": assignment,
        }),
    )
    nodes = list(certificate.nodes)
    nodes[0] = forged_root
    args["relation_certificate"] = SimpleNamespace(
        root_node_ref=certificate.root_node_ref,
        nodes=tuple(nodes),
        validate=certificate.validate,
    )
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.REJECTED
    assert "RELATION_ROOT_CONCLUSION_MISMATCH" in result.issues[0]


def test_environment_derivation_requires_exact_obligation_to_proof_reference_coverage():
    args = _world()
    artifact = args["artifact"]
    bindings = tuple(
        SimpleNamespace(
            obligation_kind=item.obligation_kind,
            required_proof_refs=(
                ()
                if item.obligation_kind == "RELATION_CONSTRAINT_ELEMENTS_MINIMAL"
                else item.required_proof_refs
            ),
        )
        for item in artifact.obligation_bindings
    )
    args["artifact"] = SimpleNamespace(
        relation_ref=artifact.relation_ref,
        relation_kind=artifact.relation_kind,
        participant_refs=artifact.participant_refs,
        proof_obligation_kinds=artifact.proof_obligation_kinds,
        required_proof_refs=artifact.required_proof_refs,
        relation_constraint_element_bindings=artifact.relation_constraint_element_bindings,
        obligation_bindings=bindings,
    )
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert "OBLIGATION_TO_PROOF_REFERENCE_COVERAGE_MISMATCH" in result.issues[0]


def test_environment_derivation_rejects_unbound_direct_proof_attestation():
    args = _world()
    extra = SimpleNamespace(
        relation_ref=RELATION_REF,
        binding=SimpleNamespace(
            source_kind="LOCAL_PROOF_CERTIFICATE",
            proof_ref="proof:unbound-extra:test",
        ),
        parent_proof_ref="",
        source_certificate=SimpleNamespace(root_node_ref="root", nodes=()),
    )
    args["proof_reference_attestations"] = (
        *args["proof_reference_attestations"], extra,
    )
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert "DIRECT_PROOF_ATTESTATION_COVERAGE_MISMATCH" in result.issues[0]


def test_environment_derivation_is_inconclusive_when_non_alienation_witness_is_missing():
    args = _world()
    _replace_relation_obligation_witness(
        args, "SOURCE_NON_ALIENATION", "object:a",
        lambda witness: witness.clear(),
    )
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert "SOURCE_NON_ALIENATION_WITNESS_INCONCLUSIVE" in result.issues[0]


def test_environment_derivation_rejects_r_sn_minimality_witness_for_another_element():
    args = _world()
    def tamper(witness):
        witness["constraint_element_digest"] = "0" * 64
    _replace_relation_obligation_witness(
        args, "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
        "constraint:delegated-agency:boundary", tamper,
    )
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.REJECTED
    assert "RELATION_CONSTRAINT_ELEMENTS_MINIMAL_WITNESS_REJECTED" in result.issues[0]


def test_environment_derivation_is_inconclusive_without_r_sn_non_substitutability_witness():
    args = _world()
    _replace_relation_obligation_witness(
        args, "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
        "constraint:delegated-agency:boundary",
        lambda witness: witness.clear(),
    )
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE_WITNESS_INCONCLUSIVE" in result.issues[0]


def test_environment_derivation_rejects_target_independence_witness_with_wrong_side_role():
    args = _world()
    def tamper(assignment):
        assignment["environment_obligation_witness_role"] = "SOURCE_SIDE"
    _replace_relation_obligation_witness(
        args, "TARGETS_INDEPENDENT", "object:b", tamper,
    )
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.REJECTED
    assert "TARGET_INDEPENDENCE_WITNESS_REJECTED" in result.issues[0]


def test_environment_derivation_is_inconclusive_without_target_independence_witness():
    args = _world()
    _replace_relation_obligation_witness(
        args, "TARGETS_INDEPENDENT", "object:b",
        lambda witness: witness.clear(),
    )
    result = _environment_derivation_semantics(**args)
    assert result.status is EcologicalRelationSemanticStatus.INCONCLUSIVE
    assert "TARGET_INDEPENDENCE_WITNESS_INCONCLUSIVE" in result.issues[0]



def test_environment_derivation_artifact_binding_is_canonical_and_target_complete():
    args = _world()
    constraint = args["constraint"]
    baseline = next(
        item for item in args["proof_reference_attestations"]
        if item.binding.source_kind == "P_ID_RECEIPT"
        and item.parent_proof_ref == SOURCE_CORE_REF
    )
    baseline_record = baseline.identity_record
    baseline_projection = _participant_projection(
        "object:a",
        baseline.identity_contract,
        baseline_record,
        baseline.source_scope_snapshot,
        tuple(sorted(item.object_ref for item in baseline.source_scope_snapshot.object_domain.entries)),
        args["evidence_snapshot_digest"],
    )
    expanded_contract, expanded_record = args["participant_identity_evidence"]["object:a"]
    expanded_projection = _participant_projection(
        "object:a",
        expanded_contract,
        expanded_record,
        args["scope_snapshot"],
        tuple(sorted(item.object_ref for item in args["scope_snapshot"].object_domain.entries)),
        args["evidence_snapshot_digest"],
    )
    target_digests = []
    for target_ref in ("object:b",):
        contract, record = args["participant_identity_evidence"][target_ref]
        projection = _participant_projection(
            target_ref,
            contract,
            record,
            args["scope_snapshot"],
            tuple(sorted(item.object_ref for item in args["scope_snapshot"].object_domain.entries)),
            args["evidence_snapshot_digest"],
        )
        target_digests.append((target_ref, _projection_digest(projection)))
    denial = next(
        item for item in args["proof_reference_attestations"]
        if item.binding.proof_ref == TRANSITION_REFS[0]
    )
    denial_root = next(
        node for node in denial.source_certificate.nodes
        if node.node_ref == denial.source_certificate.root_node_ref
    )
    witness_body = args["artifact"].environment_derivation_binding.denial_witness_bindings[0].witness_body
    baseline_receipt = baseline_record.receipt
    binding = EcologicalEnvironmentDerivationArtifactBinding(
        source_ref="object:a",
        target_refs=("object:b",),
        parameter_boundary_body=constraint.environment_parameter_boundary.body(),
        baseline_parent_proof_ref=SOURCE_CORE_REF,
        baseline_source_proof_ref=(
            "proof:p-id:" + baseline_receipt.receipt_ref.removeprefix("p-id-receipt-sha256:")
        ),
        baseline_source_receipt_ref=baseline_receipt.receipt_ref,
        baseline_source_contract_ref=baseline_receipt.identity_contract_ref,
        baseline_source_scope_digest=baseline_receipt.scope_digest,
        baseline_source_certificate_digest=baseline_receipt.certificate_digest,
        baseline_candidate_language_digest=baseline_receipt.candidate_language_digest,
        baseline_source_projection_digest=_projection_digest(baseline_projection),
        expanded_source_projection_digest=_projection_digest(expanded_projection),
        target_projection_digests=tuple(target_digests),
        denial_witness_bindings=(
            EcologicalEnvironmentDenialProofBinding(
                target_ref="object:b",
                proof_ref=TRANSITION_REFS[0],
                witness_body=witness_body,
            ),
        ),
    )
    assert binding.validate(
        participant_refs=constraint.participant_refs,
        required_proof_refs=constraint.required_proof_refs,
    ) == ()
    body = binding.body()
    assert body["schema"] == "lcse-ecological-environment-derivation-artifact/1"
    assert body["parameter_boundary_digest"] == constraint.environment_parameter_boundary.boundary_digest
    assert body["denial_witness_bindings"][0]["witness_body"] == witness_body

    tampered_witness = dict(witness_body)
    tampered_witness["boundary_digest"] = "0" * 64
    tampered = replace(
        binding,
        denial_witness_bindings=(
            EcologicalEnvironmentDenialProofBinding(
                target_ref="object:b",
                proof_ref=TRANSITION_REFS[0],
                witness_body=tampered_witness,
            ),
        ),
    )
    assert "ECOLOGICAL_ENVIRONMENT_ARTIFACT_DENIAL_COVERAGE_INVALID" in tampered.validate(
        participant_refs=constraint.participant_refs,
        required_proof_refs=constraint.required_proof_refs,
    )
    assert "ECOLOGICAL_ENVIRONMENT_ARTIFACT_TARGET_PROJECTIONS_INVALID" in replace(
        binding, target_projection_digests=(("object:b", "not-a-digest"),),
    ).validate(
        participant_refs=constraint.participant_refs,
        required_proof_refs=constraint.required_proof_refs,
    )
    assert "ECOLOGICAL_ENVIRONMENT_ARTIFACT_DENIAL_COVERAGE_INVALID" in replace(
        binding, denial_witness_bindings=(),
    ).validate(
        participant_refs=constraint.participant_refs,
        required_proof_refs=constraint.required_proof_refs,
    )
