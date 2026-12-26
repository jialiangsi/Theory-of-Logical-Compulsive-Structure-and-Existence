from lcse_nextgen.structure_information_evaluator import (
    StructureInformationEvaluationStatus, StructureInformationTaskContract,
    evaluate_structure_information_task, verify_structure_information_task_evaluation,
)
from lcse_nextgen.structure_information_taxonomy import (
    StructureInformationAxisAssessment, StructureInformationAxisStatus,
    StructureInformationClassification, StructureInformationMetaClass,
    StructureInformationTaxonomyRegistry, StructureInformationType,
    StructuralElement, StructuralElementAssessment, StructuralElementStatus,
)

REGISTRY = StructureInformationTaxonomyRegistry()
TASK, STRUCTURE, SCOPE_ID, SCOPE_DIGEST = "task:alpha", "structure:alpha", "scope:alpha", "a" * 64


def _classification(type_refs=(), *, task_ref=TASK, structure_ref=STRUCTURE,
                    scope_digest=SCOPE_DIGEST, axis_overrides=None,
                    element_overrides=None, evidence=True):
    axis_overrides, element_overrides = axis_overrides or {}, element_overrides or {}
    selected = {
        meta: tuple(x for x in type_refs if REGISTRY.resolve(x).meta_class is meta)
        for meta in StructureInformationMetaClass
    }
    axes = tuple(
        StructureInformationAxisAssessment(
            meta,
            axis_overrides.get(meta, StructureInformationAxisStatus.CLASSIFIED if selected[meta]
                               else StructureInformationAxisStatus.NOT_APPLICABLE),
            "TASK_RELATIVE_CLASSIFICATION",
            (f"evidence:axis:{meta.value.lower()}",)
            if evidence and axis_overrides.get(meta, StructureInformationAxisStatus.CLASSIFIED if selected[meta]
                                               else StructureInformationAxisStatus.NOT_APPLICABLE)
            is StructureInformationAxisStatus.CLASSIFIED else (),
        ) for meta in StructureInformationMetaClass
    )
    elements = tuple(
        StructuralElementAssessment(
            element,
            element_overrides.get(element, StructuralElementStatus.REQUIRED
                                  if element is StructuralElement.BOUNDARY else StructuralElementStatus.IRRELEVANT),
            "TASK_RELATIVE_NECESSITY",
            (f"evidence:element:{element.value.lower()}",)
            if evidence and element_overrides.get(element, StructuralElementStatus.REQUIRED
                                                  if element is StructuralElement.BOUNDARY else StructuralElementStatus.IRRELEVANT)
            is StructuralElementStatus.REQUIRED else (),
        ) for element in StructuralElement
    )
    return StructureInformationClassification(
        structure_ref, task_ref, scope_digest, tuple(sorted(type_refs, key=lambda x: x.value)),
        axes, elements, taxonomy_version=REGISTRY.VERSION,
    )


def _contract(**kwargs):
    return StructureInformationTaskContract.create(
        task_ref=TASK, structure_ref=STRUCTURE, scope_id=SCOPE_ID,
        scope_digest=SCOPE_DIGEST, **kwargs,
    )


def test_four_axes_and_task_required_elements_have_deterministic_checker():
    types = (
        StructureInformationType.SAME_RANK,
        StructureInformationType.ONTOLOGICAL_LOGICAL_STRUCTURE,
        StructureInformationType.STATIC_STRUCTURE,
        StructureInformationType.STANDARD,
    )
    classification = _classification(
        types, element_overrides={StructuralElement.INTERNAL_RULES: StructuralElementStatus.REQUIRED},
    )
    contract = _contract(
        required_axes=tuple(StructureInformationMetaClass),
        required_elements=(StructuralElement.BOUNDARY, StructuralElement.INTERNAL_RULES),
    )
    evidence = lambda ref, **context: True
    proof = lambda ref, **context: True
    result = evaluate_structure_information_task(
        contract, classification, evidence_verifier=evidence,
        element_necessity_verifier=lambda ref, **context: True,
        type_selection_verifier=lambda ref, **context: True,
        proof_obligation_verifier=proof,
    )
    assert result.status is StructureInformationEvaluationStatus.DETERMINATE
    assert result.deterministic_closed and result.application_closed
    assert len(result.verified_proof_obligation_refs) == len(types)
    assert verify_structure_information_task_evaluation(
        contract, classification, result, evidence_verifier=evidence,
        element_necessity_verifier=lambda ref, **context: True,
        type_selection_verifier=lambda ref, **context: True,
        proof_obligation_verifier=proof,
    )


def test_unknown_required_axis_is_not_coerced_to_not_applicable():
    classification = _classification(
        (), axis_overrides={StructureInformationMetaClass.RANK: StructureInformationAxisStatus.UNKNOWN},
        evidence=False,
    )
    contract = _contract(
        required_axes=(StructureInformationMetaClass.RANK,),
        evidence_required=False, proof_obligations_required=False,
    )
    result = evaluate_structure_information_task(contract, classification)
    assert result.status is StructureInformationEvaluationStatus.UNKNOWN
    assert result.application_closed and not result.deterministic_closed
    assert "axis:" + StructureInformationMetaClass.RANK.value in result.unknown_refs


def test_mutually_exclusive_rank_types_preserve_conflict():
    classification = _classification(
        (StructureInformationType.SAME_RANK, StructureInformationType.INDEPENDENT_RANK),
        axis_overrides={StructureInformationMetaClass.RANK: StructureInformationAxisStatus.CONFLICT},
        evidence=False,
    )
    assert classification.validate(REGISTRY) == ()
    contract = _contract(
        required_axes=(StructureInformationMetaClass.RANK,),
        evidence_required=False, proof_obligations_required=False,
    )
    result = evaluate_structure_information_task(contract, classification)
    assert result.status is StructureInformationEvaluationStatus.CONFLICT
    assert result.application_closed and not result.deterministic_closed


def test_required_five_element_cannot_be_downgraded_to_optional():
    classification = _classification(
        (StructureInformationType.SAME_RANK,),
        element_overrides={StructuralElement.BOUNDARY: StructuralElementStatus.OPTIONAL},
        evidence=False,
    )
    contract = _contract(
        required_axes=(StructureInformationMetaClass.RANK,),
        evidence_required=False, proof_obligations_required=False,
    )
    result = evaluate_structure_information_task(contract, classification)
    assert result.status is StructureInformationEvaluationStatus.INVALID
    assert "element:" + StructuralElement.BOUNDARY.value in result.invalid_refs


def test_classification_from_another_task_is_out_of_scope():
    classification = _classification(task_ref="task:other", evidence=False)
    contract = _contract(evidence_required=False, proof_obligations_required=False)
    result = evaluate_structure_information_task(contract, classification)
    assert result.status is StructureInformationEvaluationStatus.OUT_OF_SCOPE
    assert result.application_closed and not result.deterministic_closed


def test_missing_trusted_evidence_verifier_preserves_unknown():
    classification = _classification((StructureInformationType.SAME_RANK,), evidence=True)
    contract = _contract(
        required_axes=(StructureInformationMetaClass.RANK,),
        evidence_required=True, proof_obligations_required=False,
    )
    result = evaluate_structure_information_task(contract, classification)
    assert result.status is StructureInformationEvaluationStatus.UNKNOWN
    assert result.unknown_refs


def test_failed_type_proof_obligation_invalidates_classification():
    classification = _classification((StructureInformationType.SAME_RANK,), evidence=True)
    contract = _contract(
        required_axes=(StructureInformationMetaClass.RANK,),
        evidence_required=True, proof_obligations_required=True,
    )
    result = evaluate_structure_information_task(
        contract, classification, evidence_verifier=lambda ref, **ctx: True,
        proof_obligation_verifier=lambda ref, **ctx: False,
    )
    assert result.status is StructureInformationEvaluationStatus.INVALID
    assert result.invalid_refs


def test_static_and_temporal_subaxes_are_orthogonal():
    classification = _classification(
        (StructureInformationType.STATIC_STRUCTURE, StructureInformationType.TEMPORALLY_BOUND),
        evidence=False,
    )
    assert classification.validate(REGISTRY) == ()


def test_standard_and_embedded_local_limit_scale_require_conflict():
    types = (StructureInformationType.STANDARD, StructureInformationType.EMBEDDED_LOCAL_LIMIT_SCALE)
    invalid = _classification(types, evidence=False)
    assert "STRUCTURE_INFORMATION_MUTUALLY_EXCLUSIVE_TYPES_REQUIRE_CONFLICT" in invalid.validate(REGISTRY)
    conflict = _classification(
        types, axis_overrides={
            StructureInformationMetaClass.COMPUTATION_ADAPTATION: StructureInformationAxisStatus.CONFLICT,
        }, evidence=False,
    )
    assert conflict.validate(REGISTRY) == ()
