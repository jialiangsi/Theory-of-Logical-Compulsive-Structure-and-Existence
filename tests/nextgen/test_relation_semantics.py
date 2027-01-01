from dataclasses import replace

import pytest

from lcse_nextgen.relation_semantics import (
    RELATION_CONTRACT_VERSION,
    BoundaryExclusionPreconditionStatus,
    BinaryOppositionPreconditionStatus,
    EcologicalEnvironmentParameterBoundaryV1,
    EcologicalEnvironmentEvolutionTransitionFrameV2,
    EcologicalEnvironmentEvolutionTransitionFrameV3,
    EcologicalEnvironmentEvolutionSourceTransitionResultV1,
    EcologicalEnvironmentEvolutionSuccessorProofBindingV1,
    EcologicalRelationAvailability,
    EcologicalRelationKind,
    EcologicalRelationPreconditionStatus,
    EcologicalRelationConstraintElementProofInput,
    EcologicalRelationProofInputs,
    RelationKind,
    ecological_relation_availability,
    RelationResolution,
    resolve_boundary_exclusion_preconditions,
    build_ecological_relation_proof_target_contract,
    resolve_ecological_relation_preconditions,
    resolve_binary_opposition_preconditions,
    resolve_relation_contract,
)


def test_registered_relation_contract_is_explicitly_schema_only():
    result = resolve_relation_contract(
        RelationKind.CAUSALITY.value,
        source_refs=("cause",),
        target_refs=("effect",),
        scope_id="scope:1",
        assertion_scope_id="scope:1",
        context={
            "causal_model": "model:1",
            "temporal_or_mechanistic_basis": "basis:1",
        },
    )
    assert result.status is RelationResolution.RESOLVED_SCHEMA_ONLY
    assert result.contract is not None
    assert result.contract.version == RELATION_CONTRACT_VERSION
    assert result.contract.semantic_status == "SCHEMA_ONLY"
    assert "CAUSAL_IDENTIFICATION" in result.contract.proof_obligation_kinds


def test_unknown_relation_kind_is_unresolved_not_silently_accepted():
    result = resolve_relation_contract(
        "LLM_INVENTED_RELATION",
        source_refs=("a",),
        target_refs=("b",),
        scope_id="scope:1",
        assertion_scope_id="scope:1",
    )
    assert result.status is RelationResolution.UNKNOWN_KIND
    assert result.contract is None
    assert result.issues == ("RELATION_KIND_UNREGISTERED",)


def test_relation_contract_rejects_invalid_scope_and_endpoint_signature():
    result = resolve_relation_contract(
        RelationKind.COOPERATION.value,
        source_refs=("only-one",),
        target_refs=("shared-goal",),
        scope_id="scope:1",
        assertion_scope_id="scope:other",
        context={"shared_goal_or_task": "goal:1"},
    )
    assert result.status is RelationResolution.SCOPE_MISMATCH
    assert "RELATION_SCOPE_MISMATCH" in result.issues
    assert "RELATION_SOURCE_CARDINALITY_INVALID" in result.issues


def test_relation_contract_requires_context_and_forbids_unapproved_self_reference():
    missing_context = resolve_relation_contract(
        RelationKind.SUBSTITUTION.value,
        source_refs=("old",),
        target_refs=("new",),
        scope_id="scope:1",
        assertion_scope_id="scope:1",
        context={},
    )
    assert missing_context.status is RelationResolution.INVALID_SIGNATURE
    assert any(x.startswith("RELATION_CONTEXT_REQUIRED:") for x in missing_context.issues)

    self_edge = resolve_relation_contract(
        RelationKind.CAUSALITY.value,
        source_refs=("same",),
        target_refs=("same",),
        scope_id="scope:1",
        assertion_scope_id="scope:1",
        context={
            "causal_model": "model:1",
            "temporal_or_mechanistic_basis": "basis:1",
        },
    )
    assert "RELATION_SELF_REFERENCE_FORBIDDEN" in self_edge.issues


def test_relation_contract_does_not_claim_full_relation_semantics():
    result = resolve_relation_contract(
        RelationKind.EQUIVALENCE.value,
        source_refs=("a",),
        target_refs=("b",),
        scope_id="scope:1",
        assertion_scope_id="scope:1",
        context={"equivalence_criterion": "criterion:1"},
    )
    assert result.contract.semantic_status == "SCHEMA_ONLY"
    assert result.status is RelationResolution.RESOLVED_SCHEMA_ONLY




def test_relation_catalog_has_stable_global_ids_and_odc05_crosswalk():
    expected = (
        (EcologicalRelationKind.ENVIRONMENT_DERIVATION, 1, "R01", True),
        (EcologicalRelationKind.ENVIRONMENT_EVOLUTION, 2, "R02", True),
        (EcologicalRelationKind.NECESSARY_CAUSAL_POSITION_GENERATION, 3, "R03", True),
        (EcologicalRelationKind.SET, 4, "R04", True),
        (EcologicalRelationKind.BOUNDARY_EXCLUSION, 5, None, True),
        (EcologicalRelationKind.BINARY_OPPOSITION, 6, None, True),
        (EcologicalRelationKind.CORRESPONDENCE_MAPPING, 7, "R05", True),
        (EcologicalRelationKind.ISOMORPHISM, 8, "R06", True),
        (EcologicalRelationKind.INTERACTION, 9, "R07", True),
        (EcologicalRelationKind.SYMBIOSIS, 10, "R08", True),
        (EcologicalRelationKind.FAMILY_STRUCTURE, 11, "R09", True),
        (EcologicalRelationKind.PARASITISM_CONTROL, 12, "R10", True),
        (EcologicalRelationKind.RECURSIVE_SELF_FEEDBACK, 13, "R11", True),
        (EcologicalRelationKind.LOGICAL_ABSOLUTE_DOMAIN, 14, None, False),
    )
    assert tuple(
        (kind, kind.global_id, kind.odc05_work_unit_id, kind.is_same_rank_relation)
        for kind in EcologicalRelationKind
    ) == expected
    assert len({kind.global_id for kind in EcologicalRelationKind}) == 14
    assert sum(kind.is_same_rank_relation for kind in EcologicalRelationKind) == 13


def test_source_ecological_taxonomy_has_fourteen_distinct_named_forms():
    assert len(EcologicalRelationKind) == 14
    assert EcologicalRelationKind.PARASITISM_CONTROL.value == "PARASITISM_CONTROL"
    assert EcologicalRelationKind.LOGICAL_ABSOLUTE_DOMAIN.value == "LOGICAL_ABSOLUTE_DOMAIN"


def test_logical_absolute_domain_remains_reserved_not_a_same_rank_relation():
    assert ecological_relation_availability(
        EcologicalRelationKind.LOGICAL_ABSOLUTE_DOMAIN
    ) is EcologicalRelationAvailability.RESERVED_NON_OPERATIONAL
    assert ecological_relation_availability(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION
    ) is EcologicalRelationAvailability.FORMALIZED



def test_binary_opposition_requires_closed_universe_and_two_categories():
    from dataclasses import replace
    from lcse_nextgen.open_domain_scope import (
        ObjectDomainClosureStatus,ObjectDomainEntry,ObjectDomainSnapshot,
    )

    object_domain=ObjectDomainSnapshot(
        "object-domain:1",
        (ObjectDomainEntry("object:a","v1","type:thing","a"*64),),
        "rule:include",
    )
    open_result=resolve_binary_opposition_preconditions(
        object_domain,category_refs=("category:a","category:b"),
        exhaustive_partition_proof_ref="proof:partition",
        mutual_exclusion_proof_ref="proof:mutual-exclusion")
    assert open_result.status is BinaryOppositionPreconditionStatus.UNRESOLVED
    assert "BINARY_OPPOSITION_CLOSED_UNIVERSE_UNPROVEN" in open_result.issues

    closed=replace(object_domain,
        closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
        closure_certificate_ref="proof:closure")
    invalid=resolve_binary_opposition_preconditions(
        closed,category_refs=("category:a",),
        exhaustive_partition_proof_ref="proof:partition",
        mutual_exclusion_proof_ref="proof:mutual-exclusion")
    assert invalid.status is BinaryOppositionPreconditionStatus.INVALID


def test_binary_opposition_ready_means_proof_check_ready_not_admissible():
    from dataclasses import replace
    from lcse_nextgen.open_domain_scope import (
        ObjectDomainClosureStatus,ObjectDomainEntry,ObjectDomainSnapshot,
    )

    closed=ObjectDomainSnapshot(
        "object-domain:1",
        (ObjectDomainEntry("object:a","v1","type:thing","a"*64),),
        "rule:include",
        closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
        closure_certificate_ref="proof:closure",
    )
    result=resolve_binary_opposition_preconditions(
        closed,category_refs=("category:a","category:b"),
        exhaustive_partition_proof_ref="proof:partition",
        mutual_exclusion_proof_ref="proof:mutual-exclusion")
    assert result.status is BinaryOppositionPreconditionStatus.PRECONDITIONS_READY_FOR_PROOF_CHECK
    assert result.object_domain_snapshot_digest==closed.snapshot_digest
    assert result.closure_basis_digest==closed.closure_basis_digest
    assert result.required_proof_refs==(
        "proof:closure","proof:mutual-exclusion","proof:partition")



def test_boundary_exclusion_does_not_require_closed_universe():
    result=resolve_boundary_exclusion_preconditions(
        category_refs=("category:a","category:b","category:c"),
        boundary_exclusion_proof_ref="proof:boundary-exclusion")
    assert result.status is BoundaryExclusionPreconditionStatus.PRECONDITIONS_READY_FOR_PROOF_CHECK
    assert result.category_refs==("category:a","category:b","category:c")
    assert result.proof_refs==("proof:boundary-exclusion",)


def test_boundary_exclusion_requires_multiple_categories_and_proof_reference():
    result=resolve_boundary_exclusion_preconditions(
        category_refs=("category:a",),boundary_exclusion_proof_ref="")
    assert result.status is BoundaryExclusionPreconditionStatus.INVALID
    assert "BOUNDARY_EXCLUSION_REQUIRES_TWO_OR_MORE_CANONICAL_CATEGORIES" in result.issues
    assert "BOUNDARY_EXCLUSION_PROOF_REFERENCE_REQUIRED" in result.issues



def ecological_inputs(kind, **changes):
    from dataclasses import replace
    environment_ref = changes.get("environment_parameter_ref", "environment:parameter")
    boundary = None
    if kind in {
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
    }:
        boundary = EcologicalEnvironmentParameterBoundaryV1.create(
            parameter_ref=environment_ref,
            baseline_value_digest="a"*64,
            expanded_value_digest="b"*64,
            baseline_scope_basis_digest="c"*64,
            expanded_scope_basis_digest="1"*64,
            baseline_object_domain_digest="d"*64,
            expanded_object_domain_digest="e"*64,
            baseline_evidence_snapshot_digest="f"*64,
            expanded_evidence_snapshot_digest="2"*64,
            baseline_rule_snapshot_digest="9"*64,
            expanded_rule_snapshot_digest="3"*64,
            logic_layer_ref="logic:lcse",
            precision_ref="precision:exact",
            limiting_standard_ref="standard:agency",
            application_range_ref="application:delegated-agency",
            time_window_ref="time:bounded",
            rank_ref="rank:core",
        )
    transition_frame = None
    if kind is EcologicalRelationKind.ENVIRONMENT_EVOLUTION:
        core_breakage_ref = changes.get("source_core_breakage_proof_ref", "proof:source-core-breakage")
        category_alienation_ref = changes.get("source_categorical_alienation_proof_ref", "proof:source-category-alienation")
        source_transition = EcologicalEnvironmentEvolutionSourceTransitionResultV1(
            source_ref="structure:A",
            source_identity_before_digest="4" * 64,
            source_core_before_digest="4" * 64,
            source_core_after_digest="8" * 64,
            source_category_before_ref="category:source:before",
            source_category_after_ref="category:source:after",
            source_core_breakage_witness_digest="9" * 64,
            source_category_transition_witness_digest="a" * 64,
            logic_layer_ref=boundary.logic_layer_ref,
            source_core_breakage_proof_ref=core_breakage_ref,
            source_category_alienation_proof_ref=category_alienation_ref,
        )
        transition_frame = EcologicalEnvironmentEvolutionTransitionFrameV3(
            source_ref="structure:A",
            successor_refs=("structure:B",),
            environment_parameter_boundary=boundary,
            source_identity_before_digest="4" * 64,
            source_transition_result=source_transition,
            transition_order_digest="6" * 64,
            successor_identity_projection_digests=(("structure:B", "7" * 64),),
            transition_order_proof_ref="proof:transition-order",
            successor_proof_bindings=(
                EcologicalEnvironmentEvolutionSuccessorProofBindingV1(
                    "structure:B",
                    tuple(changes.get("target_identity_noninheritance_proof_refs", ("proof:no-identity-inheritance",)))[0],
                    tuple(changes.get("transition_necessity_proof_refs", ("proof:transition-necessity",)))[0],
                ),
            ),
        )
    base=EcologicalRelationProofInputs(
        kind=kind,
        participant_refs=("structure:A","structure:B"),
        participant_p_id_proof_refs=("proof:P-id-A","proof:P-id-B"),
        relation_constraint_proof_refs=("proof:Rsn-1","proof:Rsn-2"),
        relation_constraint_element_bindings=(
            EcologicalRelationConstraintElementProofInput(
                "constraint:Rsn-1", "proof:Rsn-1",
                "proof:Rsn-minimal-1", "proof:Rsn-nonsubstitute-1",
            ),
            EcologicalRelationConstraintElementProofInput(
                "constraint:Rsn-2", "proof:Rsn-2",
                "proof:Rsn-minimal-2", "proof:Rsn-nonsubstitute-2",
            ),
        ),
        scope_digest="1"*64,
        evidence_snapshot_digest="2"*64,
        domain_rule_snapshot_digest="3"*64,
        parameter_boundary_digest=(
            boundary.boundary_digest if boundary is not None else "4"*64
        ),
        environment_parameter_ref=changes.get("environment_parameter_ref", ""),
        environment_parameter_proof_ref=(
            "proof:environment-parameter-anchor" if boundary is not None else ""
        ),
        environment_parameter_boundary=boundary,
        environment_evolution_transition_frame=transition_frame,
        source_core_breakage_proof_ref=(changes.get("source_core_breakage_proof_ref", "proof:source-core-breakage") if kind is EcologicalRelationKind.ENVIRONMENT_EVOLUTION else ""),
        source_categorical_alienation_proof_ref=(changes.get("source_categorical_alienation_proof_ref", "proof:source-category-alienation") if kind is EcologicalRelationKind.ENVIRONMENT_EVOLUTION else ""),
        participant_independence_proof_refs=("proof:independent-A","proof:independent-B"),
        target_independence_proof_refs=(
            ("proof:target-independent-A","proof:target-independent-B")
            if kind is EcologicalRelationKind.ENVIRONMENT_DERIVATION else ()
        ),
    )
    if kind is EcologicalRelationKind.ENVIRONMENT_EVOLUTION:
        changes = {
            key: value for key, value in changes.items()
            if key not in {"target_identity_noninheritance_proof_refs", "transition_necessity_proof_refs"}
        }
    return replace(base,**changes)


def test_environment_derivation_requires_preserved_source_and_independent_target():
    inputs=ecological_inputs(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        environment_parameter_ref="environment:delegated-agency",
        source_core_preservation_proof_ref="proof:source-core-intact",
        source_non_alienation_proof_ref="proof:no-category-alienation",
        transition_necessity_proof_refs=("proof:denying-B-collapses-A",),
    )
    result=resolve_ecological_relation_preconditions(inputs)
    assert result.status is EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK
    assert result.relation_constraint_basis_digest
    assert "proof:Rsn-1" in result.required_proof_refs
    assert "proof:environment-parameter-anchor" in result.required_proof_refs
    assert "environment:delegated-agency" not in result.required_proof_refs
    assert "proof:P-id-A" not in result.required_proof_refs
    assert result.environment_parameter_boundary is inputs.environment_parameter_boundary
    assert set(inputs.participant_p_id_proof_refs).isdisjoint(result.required_proof_refs)
    # P_id references remain bound by the relation basis digest, while the
    # relation-obligation proof set stays disjoint for the independent gate.
    changed_identity_inputs = replace(
        inputs,
        participant_p_id_proof_refs=("proof:P-id-A-v2", "proof:P-id-B"),
    )
    assert resolve_ecological_relation_preconditions(
        changed_identity_inputs,
    ).relation_constraint_basis_digest != result.relation_constraint_basis_digest
    assert "TARGET_DENIAL_COLLAPSES_SOURCE_CORE" in result.proof_obligation_kinds
    assert "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED" in result.proof_obligation_kinds
    assert "RELATION_CONSTRAINT_ELEMENTS_MINIMAL" in result.proof_obligation_kinds
    assert "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE" in result.proof_obligation_kinds
    assert "proof:Rsn-minimal-1" in result.required_proof_refs
    assert "proof:Rsn-nonsubstitute-2" in result.required_proof_refs
    assert len(result.relation_constraint_element_bindings) == 2

    missing=resolve_ecological_relation_preconditions(replace(
        inputs,source_non_alienation_proof_ref=""))
    assert missing.status is EcologicalRelationPreconditionStatus.UNRESOLVED
    assert "ECOLOGICAL_RELATION_PROOF_REQUIRED:source_non_alienation_proof_ref" in missing.issues


def test_environment_evolution_requires_core_breakage_alienation_and_no_identity_inheritance():
    inputs=ecological_inputs(
        EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        environment_parameter_ref="environment:threshold",
        source_core_breakage_proof_ref="proof:source-core-broken",
        source_categorical_alienation_proof_ref="proof:source-category-alienated",
        target_identity_noninheritance_proof_refs=("proof:no-identity-inheritance",),
        transition_necessity_proof_refs=("proof:denying-evolution-collapses-A-and-B",),
    )
    result=resolve_ecological_relation_preconditions(inputs)
    assert result.status is EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK
    assert result.relation_constraint_basis_digest
    assert "SOURCE_CORE_BREAKAGE" in result.proof_obligation_kinds
    assert "TRANSITION_NECESSITY" in result.proof_obligation_kinds
    assert "TRANSITION_ORDERED" in result.proof_obligation_kinds
    assert "proof:transition-order" in result.required_proof_refs
    assert result.environment_evolution_transition_frame is inputs.environment_evolution_transition_frame
    missing_frame = replace(
        inputs.environment_evolution_transition_frame,
        successor_proof_bindings=(),
    )
    missing=resolve_ecological_relation_preconditions(replace(
        inputs, environment_evolution_transition_frame=missing_frame,
    ))
    assert missing.status is EcologicalRelationPreconditionStatus.UNRESOLVED
    assert "ECOLOGICAL_RELATION_TARGET_NONINHERITANCE_PROOFS_REQUIRED" in missing.issues


def test_causal_position_generation_and_symbiosis_have_noninterchangeable_proofs():
    causal=ecological_inputs(
        EcologicalRelationKind.NECESSARY_CAUSAL_POSITION_GENERATION,
        no_external_environment_proof_ref="proof:no-external-environment",
        source_precedence_proof_ref="proof:A-before-B",
        target_dependency_proof_ref="proof:B-depends-on-A",
        target_nonreverse_precedence_proof_ref="proof:B-cannot-precede-A",
        source_unique_generation_proof_ref="proof:A-uniquely-generates-B",
        target_empirical_failure_nonfalsifies_source_proof_ref="proof:B-failure-does-not-refute-A",
    )
    causal_result=resolve_ecological_relation_preconditions(causal)
    assert causal_result.status is EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK
    assert "TARGET_EMPIRICAL_FAILURE_DOES_NOT_FALSIFY_SOURCE" in causal_result.proof_obligation_kinds

    symbiosis=ecological_inputs(
        EcologicalRelationKind.SYMBIOSIS,
        mutual_necessity_proof_refs=("proof:A-needs-B","proof:B-needs-A"),
        synchronous_generation_proof_ref="proof:synchronous-generation",
        synchronous_failure_proof_ref="proof:synchronous-failure",
        same_logic_layer_ref="layer:1",same_goal_ref="goal:1",
        same_boundary_ref="boundary:1",
    )
    symbiosis_result=resolve_ecological_relation_preconditions(symbiosis)
    assert symbiosis_result.status is EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK
    assert "BIDIRECTIONAL_NECESSITY" in symbiosis_result.proof_obligation_kinds
    missing=resolve_ecological_relation_preconditions(replace(
        symbiosis,mutual_necessity_proof_refs=("proof:A-needs-B",)))
    assert missing.status is EcologicalRelationPreconditionStatus.UNRESOLVED
    assert "SYMBIOSIS_REQUIRES_BIDIRECTIONAL_NECESSITY_PROOFS" in missing.issues


def test_relation_constraint_basis_excludes_relation_label_to_prevent_circularity():
    derivation=ecological_inputs(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        environment_parameter_ref="environment:1",
        source_core_preservation_proof_ref="proof:preserved",
        source_non_alienation_proof_ref="proof:not-alienated",
        transition_necessity_proof_refs=("proof:denial-collapses-source",),
    )
    evolution=ecological_inputs(
        EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        environment_parameter_ref="environment:1",
        source_core_breakage_proof_ref="proof:broken",
        source_categorical_alienation_proof_ref="proof:alienated",
        target_identity_noninheritance_proof_refs=("proof:no-inheritance",),
        transition_necessity_proof_refs=("proof:denial-collapses-both",),
    )
    left=resolve_ecological_relation_preconditions(derivation)
    right=resolve_ecological_relation_preconditions(evolution)
    assert left.relation_constraint_basis_digest==right.relation_constraint_basis_digest
    assert left.proof_target_assignment_digest!=right.proof_target_assignment_digest
    assert left.proof_target_assignment_digest==resolve_ecological_relation_preconditions(
        derivation).proof_target_assignment_digest


def test_logical_absolute_domain_has_no_same_rank_relation_precondition_path():
    result=resolve_ecological_relation_preconditions(ecological_inputs(
        EcologicalRelationKind.LOGICAL_ABSOLUTE_DOMAIN))
    assert result.status is EcologicalRelationPreconditionStatus.RESERVED_NON_OPERATIONAL
    assert result.relation_kind is EcologicalRelationKind.LOGICAL_ABSOLUTE_DOMAIN
    assert result.proof_obligation_kinds==()
    assert result.issues==("LOGICAL_ABSOLUTE_DOMAIN_RESERVED",)



def test_ecological_relation_precondition_gate_fails_closed_on_malformed_inputs():
    inputs=ecological_inputs(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        environment_parameter_ref="environment:1",
        source_core_preservation_proof_ref="proof:preserved",
        source_non_alienation_proof_ref="proof:not-alienated",
    )
    malformed=replace(inputs,participant_refs=None,
        participant_p_id_proof_refs=None,relation_constraint_proof_refs=None)
    result=resolve_ecological_relation_preconditions(malformed)
    assert result.status is EcologicalRelationPreconditionStatus.INVALID
    assert "ECOLOGICAL_RELATION_PARTICIPANTS_INVALID" in result.issues
    assert "ECOLOGICAL_RELATION_R_SN_PROOFS_REQUIRED" in result.issues



def test_environmental_transition_requires_necessity_of_each_generated_structure():
    inputs=ecological_inputs(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        environment_parameter_ref="environment:1",
        source_core_preservation_proof_ref="proof:preserved",
        source_non_alienation_proof_ref="proof:not-alienated",
        transition_necessity_proof_refs=("proof:denial-collapses-source",),
    )
    result=resolve_ecological_relation_preconditions(replace(
        inputs,transition_necessity_proof_refs=()))
    assert result.status is EcologicalRelationPreconditionStatus.UNRESOLVED
    assert "ECOLOGICAL_RELATION_TRANSITION_NECESSITY_PROOFS_REQUIRED" in result.issues



def test_ecological_relation_proof_target_contract_binds_obligations_and_scope():
    from datetime import datetime,timedelta,timezone
    from lcse_nextgen.proof_target_contract import (
        HMACProofTargetContractAuthority,InMemoryProofTargetContractStore,
    )

    inputs=ecological_inputs(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        environment_parameter_ref="environment:delegated-agency",
        source_core_preservation_proof_ref="proof:source-core-intact",
        source_non_alienation_proof_ref="proof:no-category-alienation",
        transition_necessity_proof_refs=("proof:denying-B-collapses-A",),
    )
    preconditions=resolve_ecological_relation_preconditions(inputs)
    now=datetime(2026,12,21,12,0,tzinfo=timezone.utc)
    now=datetime(2026,12,21,12,0,tzinfo=timezone.utc)
    authority=HMACProofTargetContractAuthority(
        b"ecological-proof-target-key-at-least-32-bytes!!",
        "issuer:ecological-relation",
    )
    contract=build_ecological_relation_proof_target_contract(
        preconditions,authority=authority,tenant_ref="tenant:ecology",
        scope_id="scope:ecology",target_ref="relation:derivation:A:B",
        expected_structure_ref="structure:relation:derivation:A:B",
        semantic_version="1.0.0",issued_at=now.isoformat(),
        expires_at=(now+timedelta(hours=1)).isoformat(),
    )
    assert contract.expected_assignment_digest==""
    assert contract.relation_constraint_assignment_digest==preconditions.proof_target_assignment_digest
    assert contract.expected_effect=="ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN"
    assert contract.required_assumption_refs==preconditions.required_proof_refs
    assert "proof:Rsn-minimal-1" in contract.required_assumption_refs
    assert "proof:Rsn-nonsubstitute-2" in contract.required_assumption_refs
    assert "proof:environment-parameter-anchor" in contract.required_assumption_refs
    assert "environment:delegated-agency" not in contract.required_assumption_refs
    store=InMemoryProofTargetContractStore()
    assert store.put(contract)
    assert store.get(contract.contract_ref)==contract
    from lcse_nextgen.proof_target_contract import HMACProofTargetContractAuthority as Authority
    assert Authority(
        b"ecological-proof-target-key-at-least-32-bytes!!",
        "issuer:ecological-relation",
    ).verify(contract,now=now)


def test_ecological_relation_proof_target_builder_rejects_unresolved_preconditions():
    from datetime import datetime,timedelta,timezone
    from lcse_nextgen.proof_target_contract import HMACProofTargetContractAuthority

    now=datetime(2026,12,21,12,0,tzinfo=timezone.utc)
    unresolved=resolve_ecological_relation_preconditions(ecological_inputs(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION))
    authority=HMACProofTargetContractAuthority(
        b"ecological-proof-target-key-at-least-32-bytes!!",
        "issuer:ecological-relation",
    )
    with pytest.raises(ValueError,match="ECOLOGICAL_RELATION_PROOF_TARGET_PRECONDITIONS_NOT_READY"):
        build_ecological_relation_proof_target_contract(
            unresolved,authority=authority,tenant_ref="tenant:ecology",
            scope_id="scope:ecology",target_ref="relation:unresolved",
            expected_structure_ref="structure:relation:unresolved",
            semantic_version="1.0.0",issued_at=now.isoformat(),
            expires_at=(now+timedelta(hours=1)).isoformat(),
        )


def test_relation_constraint_elements_require_per_element_minimality_and_non_substitution():
    inputs = ecological_inputs(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        environment_parameter_ref="environment:1",
        source_core_preservation_proof_ref="proof:preserved",
        source_non_alienation_proof_ref="proof:not-alienated",
        transition_necessity_proof_refs=("proof:denial-collapses-source",),
    )
    missing = resolve_ecological_relation_preconditions(replace(
        inputs, relation_constraint_element_bindings=(),
    ))
    assert missing.status is EcologicalRelationPreconditionStatus.UNRESOLVED
    assert "ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_REQUIRED" in missing.issues

    malformed_binding = EcologicalRelationConstraintElementProofInput(
        "constraint:Rsn-1", "proof:Rsn-1",
        "proof:Rsn-minimal-1", "",
    )
    malformed = resolve_ecological_relation_preconditions(replace(
        inputs,
        relation_constraint_element_bindings=(
            malformed_binding, inputs.relation_constraint_element_bindings[1],
        ),
    ))
    assert malformed.status is EcologicalRelationPreconditionStatus.INVALID
    assert "ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_INVALID" in malformed.issues

    mismatched = resolve_ecological_relation_preconditions(replace(
        inputs,
        relation_constraint_element_bindings=(
            replace(inputs.relation_constraint_element_bindings[0],
                    constraint_proof_ref="proof:unmapped"),
            inputs.relation_constraint_element_bindings[1],
        ),
    ))
    assert mismatched.status is EcologicalRelationPreconditionStatus.INVALID
    assert "ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_PROOF_COVERAGE_MISMATCH" in mismatched.issues

    collision = resolve_ecological_relation_preconditions(replace(
        inputs,
        relation_constraint_element_bindings=(
            replace(inputs.relation_constraint_element_bindings[0],
                    constraint_ref="structure:A"),
            inputs.relation_constraint_element_bindings[1],
        ),
    ))
    assert collision.status is EcologicalRelationPreconditionStatus.INVALID
    assert "ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_IDENTITY_COLLISION" in collision.issues

def test_environment_parameter_boundary_is_sealed_and_must_match_expanded_inputs():
    inputs = ecological_inputs(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        environment_parameter_ref="environment:delegated-agency",
        source_core_preservation_proof_ref="proof:source-core-intact",
        source_non_alienation_proof_ref="proof:no-category-alienation",
        transition_necessity_proof_refs=("proof:denying-B-collapses-A",),
    )
    assert inputs.environment_parameter_boundary.validate() == ()
    assert inputs.environment_parameter_boundary.boundary_digest == inputs.parameter_boundary_digest

    missing = resolve_ecological_relation_preconditions(replace(
        inputs, environment_parameter_boundary=None,
    ))
    assert missing.status is EcologicalRelationPreconditionStatus.UNRESOLVED
    assert "ECOLOGICAL_RELATION_ENVIRONMENT_PARAMETER_BOUNDARY_REQUIRED" in missing.issues

    mismatched = resolve_ecological_relation_preconditions(replace(
        inputs,
        parameter_boundary_digest="7"*64,
    ))
    assert mismatched.status is EcologicalRelationPreconditionStatus.UNRESOLVED
    assert "ECOLOGICAL_RELATION_ENVIRONMENT_PARAMETER_BOUNDARY_INPUT_MISMATCH" in mismatched.issues

    tampered_boundary = replace(
        inputs.environment_parameter_boundary,
        expanded_value_digest="8"*64,
    )
    assert "ECOLOGICAL_ENVIRONMENT_PARAMETER_BOUNDARY_DIGEST_INVALID" in tampered_boundary.validate()
