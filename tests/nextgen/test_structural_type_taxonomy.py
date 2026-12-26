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


def _assignment(type_ref, layer, **kwargs):
    return StructuralTypeAssignment(
        structure_ref="structure:one", task_ref="task:one", scope_digest="a" * 64,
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
        parent_structure_ref="structure:abstract", application_anchor_ref="anchor:application",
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
