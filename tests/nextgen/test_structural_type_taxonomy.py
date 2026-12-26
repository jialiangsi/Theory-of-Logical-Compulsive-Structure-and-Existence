from datetime import datetime, timezone
from lcse_nextgen.structural_type_taxonomy import (
    StructuralOntologyLayer, StructuralType, StructuralTypeAssignment,
    StructuralTypeRegistry, StructureOrthogonalClassification,
)
from lcse_nextgen.locality import StructureDynamics, TemporalBinding


def _orthogonal(static, temporal):
    return StructureOrthogonalClassification(
        StructureDynamics(static), TemporalBinding(temporal),
    )


def _assignment(
    type_ref, layer, *, structure_ref="structure:one", task_ref="task:one",
    scope_digest="a" * 64, **kwargs,
):
    return StructuralTypeAssignment(
        structure_ref=structure_ref, task_ref=task_ref, scope_digest=scope_digest,
        type_ref=type_ref,
        orthogonal_classification=_orthogonal("STATIC", "NON_TEMPORAL"),
        rank_ref="rank:logic:3", semantic_version="sem:v1",
        precision_ref="precision:functional", identity_proof_ref="proof:p-id:one",
        layer=layer, **kwargs,
    )


def test_registry_distinguishes_ontology_and_application_mapping():
    registry = StructuralTypeRegistry()
    assert len(registry.definitions) == 6
    assert registry.resolve(StructuralType.SAME_RANK_ABSTRACT).layer is StructuralOntologyLayer.ONTOLOGICAL
    assert registry.resolve(StructuralType.LOCAL_MAPPING).layer is StructuralOntologyLayer.APPLICATION_ADAPTATION
    assert registry.children_of(StructuralType.SAME_RANK_ABSTRACT) == (StructuralType.LOCAL_MAPPING,)
    assert registry.children_of(StructuralType.SAME_RANK_LOCAL) == (
        StructuralType.NON_TEMPORARY_LOCAL_ONTOLOGY,
        StructuralType.TEMPORARY_LOCAL_ONTOLOGY,
    )


def test_orthogonal_axes_accept_all_four_combinations():
    for static in ("STATIC", "DYNAMIC"):
        for temporal in ("NON_TEMPORAL", "TEMPORAL_BOUND"):
            assert _orthogonal(static, temporal).validate() == ()


def test_local_mapping_must_bind_abstract_parent_and_application_anchor():
    assignment = _assignment(
        StructuralType.LOCAL_MAPPING, StructuralOntologyLayer.APPLICATION_ADAPTATION,
        parent_structure_ref="structure:abstract", parent_assignment_digest="b" * 64,
        application_anchor_ref="anchor:application",
    )
    assert assignment.validate() == ()
    assert "STRUCTURAL_TYPE_LOCAL_MAPPING_PARENT_REQUIRED" in _assignment(
        StructuralType.LOCAL_MAPPING, StructuralOntologyLayer.APPLICATION_ADAPTATION,
        application_anchor_ref="anchor:application",
    ).validate()


def test_temporary_local_ontology_requires_expiry_and_falsification_boundary():
    assignment = _assignment(
        StructuralType.TEMPORARY_LOCAL_ONTOLOGY, StructuralOntologyLayer.ONTOLOGICAL,
        application_anchor_ref="anchor:local", expires_at="2027-01-01T00:00:00Z",
        falsification_condition_refs=("condition:scope-expanded",),
        objective_observation_limit_ref="observation:limit",
        maximum_converged_boundary_ref="boundary:maximum",
        update_policy_ref="update:policy",
    )
    assert assignment.validate() == ()
    assert "STRUCTURAL_TYPE_TEMPORARY_EXPIRY_REQUIRED" in _assignment(
        StructuralType.TEMPORARY_LOCAL_ONTOLOGY, StructuralOntologyLayer.ONTOLOGICAL,
        application_anchor_ref="anchor:local",
    ).validate()


def test_independent_rank_constant_remains_reserved_and_non_operational():
    assignment = _assignment(
        StructuralType.INDEPENDENT_RANK_CONSTANT, StructuralOntologyLayer.RESERVED,
    )
    issues = assignment.validate()
    assert "STRUCTURAL_TYPE_RESERVED_NON_OPERATIONAL" in issues
    assert "STRUCTURAL_TYPE_CATEGORY_NOT_ASSIGNABLE" in issues


def test_same_rank_abstract_cannot_be_misused_as_application_mapping():
    assignment = _assignment(
        StructuralType.SAME_RANK_ABSTRACT, StructuralOntologyLayer.ONTOLOGICAL,
        application_anchor_ref="anchor:application",
    )
    assert "STRUCTURAL_TYPE_ABSTRACT_MUST_NOT_BE_APPLICATION_MAPPING" in assignment.validate()


from lcse_nextgen.structure_information_taxonomy import (
    StructureInformationAxisAssessment, StructureInformationAxisStatus,
    StructureInformationClassification, StructureInformationMetaClass,
    StructureInformationTaxonomyRegistry, StructureInformationType,
    StructuralElement, StructuralElementAssessment, StructuralElementStatus,
)


def _information_classification(type_ref, structure_ref, task_ref, scope_digest):
    registry = StructureInformationTaxonomyRegistry()
    definition = registry.resolve(type_ref)
    axes = tuple(
        StructureInformationAxisAssessment(
            meta_class,
            StructureInformationAxisStatus.CLASSIFIED
            if meta_class is definition.meta_class
            else StructureInformationAxisStatus.NOT_APPLICABLE,
            "TASK_RELATIVE_TYPE_SELECTION",
        )
        for meta_class in StructureInformationMetaClass
    )
    elements = tuple(
        StructuralElementAssessment(
            element,
            StructuralElementStatus.REQUIRED
            if element is StructuralElement.BOUNDARY
            else StructuralElementStatus.IRRELEVANT,
            "TASK_RELATIVE_ELEMENT_NECESSITY",
        )
        for element in StructuralElement
    )
    return StructureInformationClassification(
        structure_ref, task_ref, scope_digest, (type_ref,), axes, elements,
        taxonomy_version=registry.VERSION,
    )


def test_structural_type_assignment_binds_task_local_information_classification_and_identity_proof():
    registry = StructuralTypeRegistry()
    classification = _information_classification(
        StructureInformationType.NON_TEMPORARY_LOCAL_ONTOLOGY,
        "structure:one", "task:one", "a" * 64,
    )
    assignment = _assignment(
        StructuralType.NON_TEMPORARY_LOCAL_ONTOLOGY, StructuralOntologyLayer.ONTOLOGICAL,
        application_anchor_ref="anchor:local",
        information_classification_digest=classification.classification_digest,
    )
    assert registry.validate_assignment_contextual(
        assignment, classification,
        identity_proof_verifier=lambda proof_ref, structure_ref, task_ref, scope_digest: True,
        selection_rule_verifier=lambda ref, **context: True,
        proof_obligation_verifier=lambda ref, **context: True,
    ) == ()


def test_local_mapping_contextual_validation_binds_exact_abstract_parent_assignment():
    registry = StructuralTypeRegistry()
    parent_classification = _information_classification(
        StructureInformationType.SAME_RANK_ABSTRACT,
        "structure:abstract", "task:one", "b" * 64,
    )
    parent_assignment = _assignment(
        StructuralType.SAME_RANK_ABSTRACT, StructuralOntologyLayer.ONTOLOGICAL,
        structure_ref="structure:abstract", scope_digest="b" * 64,
        information_classification_digest=parent_classification.classification_digest,
    )
    child_classification = _information_classification(
        StructureInformationType.LOCAL_MAPPING,
        "structure:one", "task:one", "a" * 64,
    )
    child_assignment = _assignment(
        StructuralType.LOCAL_MAPPING, StructuralOntologyLayer.APPLICATION_ADAPTATION,
        parent_structure_ref="structure:abstract",
        parent_assignment_digest=parent_assignment.assignment_digest,
        application_anchor_ref="anchor:application",
        information_classification_digest=child_classification.classification_digest,
    )
    verifier = lambda proof_ref, structure_ref, task_ref, scope_digest: True
    assert registry.validate_assignment_contextual(
        child_assignment, child_classification,
        identity_proof_verifier=verifier,
        selection_rule_verifier=lambda ref, **context: True,
        proof_obligation_verifier=lambda ref, **context: True,
        parent_assignment=parent_assignment,
        parent_classification=parent_classification,
    ) == ()


def test_local_mapping_rejects_parent_substitution_and_unverified_identity():
    registry = StructuralTypeRegistry()
    classification = _information_classification(
        StructureInformationType.LOCAL_MAPPING,
        "structure:one", "task:one", "a" * 64,
    )
    assignment = _assignment(
        StructuralType.LOCAL_MAPPING, StructuralOntologyLayer.APPLICATION_ADAPTATION,
        parent_structure_ref="structure:abstract",
        parent_assignment_digest="c" * 64,
        application_anchor_ref="anchor:application",
        information_classification_digest=classification.classification_digest,
    )
    issues = registry.validate_assignment_contextual(
        assignment, classification, identity_proof_verifier=lambda *args: False,
    )
    assert "STRUCTURAL_TYPE_PARENT_ASSIGNMENT_REQUIRED" in issues
    assert "STRUCTURAL_TYPE_IDENTITY_PROOF_NOT_VERIFIED" in issues


def test_temporary_local_ontology_expiry_is_checked_at_evaluation_time():
    registry = StructuralTypeRegistry()
    classification = _information_classification(
        StructureInformationType.TEMPORARY_LOCAL_ONTOLOGY,
        "structure:one", "task:one", "a" * 64,
    )
    assignment = _assignment(
        StructuralType.TEMPORARY_LOCAL_ONTOLOGY, StructuralOntologyLayer.ONTOLOGICAL,
        application_anchor_ref="anchor:local",
        expires_at="2026-12-25T00:00:00Z",
        falsification_condition_refs=("condition:scope-expanded",),
        objective_observation_limit_ref="observation:limit",
        maximum_converged_boundary_ref="boundary:maximum",
        update_policy_ref="update:policy",
        information_classification_digest=classification.classification_digest,
    )
    issues = registry.validate_assignment_contextual(
        assignment, classification,
        identity_proof_verifier=lambda *args: True,
        now=datetime(2026, 12, 26, tzinfo=timezone.utc),
    )
    assert "STRUCTURAL_TYPE_TEMPORARY_ASSIGNMENT_EXPIRED_OR_TIME_INVALID" in issues
