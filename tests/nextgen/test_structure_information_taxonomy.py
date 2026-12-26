from dataclasses import replace

from lcse_nextgen.structure_information_taxonomy import (
    StructuralElement, StructuralElementAssessment, StructuralElementStatus,
    StructureInformationAxisAssessment, StructureInformationAxisStatus,
    StructureInformationClassification, StructureInformationMetaClass,
    StructureInformationTaxonomyRegistry, StructureInformationType,
)


def _classification(type_refs):
    registry = StructureInformationTaxonomyRegistry()
    selected = {registry.resolve(x).meta_class for x in type_refs}
    axes = tuple(
        StructureInformationAxisAssessment(
            axis,
            StructureInformationAxisStatus.CLASSIFIED if axis in selected else StructureInformationAxisStatus.NOT_APPLICABLE,
            "AXIS_CLASSIFIED" if axis in selected else "AXIS_NOT_REQUIRED",
        )
        for axis in StructureInformationMetaClass
    )
    elements = tuple(
        StructuralElementAssessment(
            element,
            StructuralElementStatus.REQUIRED if element is StructuralElement.BOUNDARY else StructuralElementStatus.OPTIONAL,
            "TASK_RELATIVE_NECESSITY_ASSESSED",
        )
        for element in StructuralElement
    )
    return StructureInformationClassification(
        "structure:one", "task:one", "a" * 64,
        tuple(sorted(type_refs, key=lambda x: x.value)), axes, elements,
    )


def test_registry_has_24_types_in_four_meta_classes():
    registry = StructureInformationTaxonomyRegistry()
    assert len(registry.definitions) == 24
    assert len({x.type for x in registry.definitions}) == 24
    assert {x.meta_class for x in registry.definitions} == set(StructureInformationMetaClass)
    assert sum(len(registry.types_for(m)) for m in StructureInformationMetaClass) == 24


def test_registry_digest_is_stable_and_every_type_has_rule_and_proof_obligation():
    registry = StructureInformationTaxonomyRegistry()
    assert registry.registry_digest == StructureInformationTaxonomyRegistry().registry_digest
    assert all(x.source_page.startswith("SRC-001:") for x in registry.definitions)
    assert all(x.selection_rule_ref and x.proof_obligation_refs for x in registry.definitions)


def test_classification_keeps_four_axes_and_five_elements_explicit():
    x = _classification((
        StructureInformationType.DYNAMIC_SYSTEM,
        StructureInformationType.NON_TEMPORAL,
        StructureInformationType.SAME_RANK,
    ))
    assert x.validate() == ()
    assert x.classification_digest == replace(x).classification_digest


def test_static_dynamic_and_temporal_axes_are_independent():
    x = _classification((
        StructureInformationType.STATIC_STRUCTURE,
        StructureInformationType.TEMPORALLY_BOUND,
    ))
    assert x.validate() == ()


def test_contradictory_axis_labels_must_be_explicitly_conflicted():
    x = _classification((
        StructureInformationType.STATIC_STRUCTURE,
        StructureInformationType.DYNAMIC_SYSTEM,
    ))
    assert "STRUCTURE_INFORMATION_MUTUALLY_EXCLUSIVE_TYPES_REQUIRE_CONFLICT" in x.validate()
    axes = tuple(
        replace(axis, status=StructureInformationAxisStatus.CONFLICT, reason_code="SOURCE_CONFLICT")
        if axis.meta_class is StructureInformationMetaClass.TEMPORAL_DYNAMIC else axis
        for axis in x.axis_assessments
    )
    assert replace(x, axis_assessments=axes).validate() == ()


def test_all_five_elements_must_be_task_relatively_accounted_for():
    x = _classification((StructureInformationType.SAME_RANK,))
    assert "STRUCTURE_INFORMATION_ALL_FIVE_ELEMENTS_MUST_BE_ACCOUNTED_FOR" in replace(
        x, element_assessments=x.element_assessments[:-1],
    ).validate()


def test_unknown_and_irrelevant_are_not_silently_promoted_to_required():
    x = _classification((StructureInformationType.SAME_RANK,))
    elements = tuple(
        replace(item, status=StructuralElementStatus.UNKNOWN, reason_code="INSUFFICIENT_EVIDENCE")
        if item.element is StructuralElement.FACTS_AND_SITUATIONS else item
        for item in x.element_assessments
    )
    assert replace(x, element_assessments=elements).validate() == ()


def test_duplicate_type_rejected():
    x = _classification((StructureInformationType.SAME_RANK,))
    duplicated = replace(x, type_refs=(StructureInformationType.SAME_RANK, StructureInformationType.SAME_RANK))
    assert "STRUCTURE_INFORMATION_TYPE_DUPLICATE" in duplicated.validate()


def test_every_axis_must_have_explicit_status_even_if_not_applicable():
    x = _classification((StructureInformationType.SAME_RANK,))
    assert "STRUCTURE_INFORMATION_ALL_FOUR_AXES_MUST_BE_ACCOUNTED_FOR" in replace(
        x, axis_assessments=x.axis_assessments[:-1],
    ).validate()
