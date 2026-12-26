from dataclasses import replace

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.model import TargetStructureContract
from lcse_nextgen.structure_information_taxonomy import StructureInformationType
from lcse_nextgen.target_stabilizer import (
    TargetElement, TargetElementAssessment, TargetElementStatus,
    TargetStabilityRequest, TargetStabilityStatus, apply_target_stability_lock,
    evaluate_target_stability, verify_target_stability_result,
)


def _request(*, status=TargetElementStatus.STABLE):
    target = TargetStructureContract(
        target_ref="target:invoice",
        intent_ref="intent:reconcile",
        required_conditions=("condition:authorized", "condition:balanced"),
        method_path_ref="path:reconcile:v1",
        completion_contract_ref="completion:invoice:v1",
        scope_id="scope:finance",
        result_contract_ref="result:invoice:v1",
    )
    assessments = []
    for element in TargetElement:
        if element is TargetElement.INTENT:
            value = digest({"element": element.value, "value_ref": target.intent_ref})
        elif element is TargetElement.CONDITIONS:
            value = digest({"element": element.value, "value_refs": target.required_conditions})
        elif element is TargetElement.PATH:
            value = digest({"element": element.value, "value_ref": target.method_path_ref})
        else:
            value = digest({
                "element": element.value,
                "result_contract_ref": target.result_contract_ref,
                "completion_contract_ref": target.completion_contract_ref,
            })
        assessments.append(TargetElementAssessment(
            element=element,
            status=status,
            candidate_value_digests=(value,) if status is TargetElementStatus.STABLE else (),
            source_refs=("request:finance:target",) if status is TargetElementStatus.STABLE else (),
            reason_code="" if status is TargetElementStatus.STABLE else "NEEDS_CLARIFICATION",
            clarification_refs=() if status is TargetElementStatus.STABLE else ("clarification:finance:target",),
        ))
    return TargetStabilityRequest(
        target_contract=target,
        task_ref="task:finance:reconcile",
        scope_digest="a" * 64,
        semantic_version="semantic:finance:v1",
        rule_version="rules:finance:v1",
        precision_ref="precision:ledger:v1",
        evidence_snapshot_digest="b" * 64,
        assessments=tuple(assessments),
    )


def _true(ref, **context):
    return True


def test_four_stable_elements_issue_si22_and_full_lock():
    request = _request()
    result = evaluate_target_stability(request, source_verifier=_true)
    assert result.status is TargetStabilityStatus.STABLE
    assert result.fully_stable
    assert result.output_type_ref == StructureInformationType.FULLY_STABLE_TARGET_OUTPUT.value
    assert verify_target_stability_result(request, result, source_verifier=_true) == ()
    locked = apply_target_stability_lock(request, result, source_verifier=_true)
    assert locked.lock_statuses["AGGREGATE"] == "STABLE"
    assert locked.lock_statuses["CERTIFICATE_DIGEST"] == result.stable_lock_digest
    assert all(locked.lock_statuses[element.value] == "STABLE" for element in TargetElement)


def test_unknown_source_prevents_full_stability_lock():
    request = _request()
    result = evaluate_target_stability(
        request,
        source_verifier=lambda ref, **context: "UNKNOWN",
    )
    assert result.status is TargetStabilityStatus.PARTIALLY_STABLE
    assert not result.fully_stable
    assert result.output_type_ref == ""
    assert verify_target_stability_result(request, result) == ()


def test_ambiguous_element_is_not_misreported_as_stable():
    request = _request()
    assessments = list(request.assessments)
    first = assessments[0]
    assessments[0] = replace(
        first,
        status=TargetElementStatus.PARTIALLY_STABLE,
        candidate_value_digests=tuple(sorted((first.candidate_value_digests[0], "c" * 64))),
        reason_code="INTENT_HAS_TWO_INTERPRETATIONS",
        clarification_refs=("clarification:intent:choose",),
    )
    request = replace(request, assessments=tuple(assessments))
    result = evaluate_target_stability(request, source_verifier=_true)
    assert result.status is TargetStabilityStatus.AMBIGUOUS
    assert not result.fully_stable


def test_conflict_propagates_to_conflicted_aggregate():
    request = _request()
    assessments = list(request.assessments)
    first = assessments[0]
    assessments[0] = replace(
        first,
        status=TargetElementStatus.CONFLICT,
        candidate_value_digests=("c" * 64, "d" * 64),
        source_refs=("source:intent:a", "source:intent:b"),
        reason_code="INTENT_SOURCE_CONFLICT",
    )
    request = replace(request, assessments=tuple(assessments))
    result = evaluate_target_stability(request, source_verifier=_true)
    assert result.status is TargetStabilityStatus.CONFLICTED
    assert not result.stable_lock_digest


def test_false_source_verification_invalidates_target_element():
    request = _request()
    result = evaluate_target_stability(
        request,
        source_verifier=lambda ref, **context: "FALSE",
    )
    assert result.status is TargetStabilityStatus.INVALID
    assert result.elements[0].invalid_refs == ("request:finance:target",)


def test_stable_claim_with_wrong_candidate_digest_is_invalid_request():
    request = _request()
    assessments = list(request.assessments)
    assessments[0] = replace(
        assessments[0], candidate_value_digests=("f" * 64,),
    )
    request = replace(request, assessments=tuple(assessments))
    result = evaluate_target_stability(request, source_verifier=_true)
    assert result.status is TargetStabilityStatus.INVALID
    assert "TARGET_STABILITY_STABLE_VALUE_DIGEST_MISMATCH" in result.issues



def test_forged_verified_source_list_cannot_pass_independent_replay():
    request = _request()
    result = evaluate_target_stability(request, source_verifier=_true)
    forged_element = replace(
        result.elements[0],
        verified_source_refs=("source:forged",),
    )
    forged_elements = (forged_element,) + result.elements[1:]
    from lcse_nextgen.target_stabilizer import _stable_lock_digest
    forged = replace(
        result,
        elements=forged_elements,
        stable_lock_digest=_stable_lock_digest(request, forged_elements),
    )
    assert "TARGET_STABILITY_VERIFIER_REPLAY_MISMATCH" in verify_target_stability_result(
        request, forged, source_verifier=_true,
    )


def test_full_stability_lock_requires_independent_source_replay():
    request = _request()
    result = evaluate_target_stability(request, source_verifier=_true)
    assert "TARGET_STABILITY_INDEPENDENT_SOURCE_REPLAY_REQUIRED" in verify_target_stability_result(
        request, result,
    )
    try:
        apply_target_stability_lock(request, result)
    except ValueError as exc:
        assert "TARGET_STABILITY_INDEPENDENT_SOURCE_REPLAY_REQUIRED" in str(exc)
    else:
        raise AssertionError("lock must require independent source replay")



def test_evidence_and_proof_references_are_replayed_by_their_own_verifiers():
    request = _request()
    assessments = list(request.assessments)
    assessments[0] = replace(
        assessments[0],
        evidence_refs=("evidence:intent:1",),
        proof_refs=("proof:intent:1",),
    )
    request = replace(request, assessments=tuple(assessments))
    result = evaluate_target_stability(
        request,
        source_verifier=_true,
        evidence_verifier=lambda ref, **context: "UNKNOWN",
        proof_verifier=lambda ref, **context: "TRUE",
    )
    assert result.status is TargetStabilityStatus.PARTIALLY_STABLE
    assert "evidence:intent:1" in result.elements[0].unknown_refs
    assert not result.fully_stable


def test_conflicting_component_proof_prevents_si22():
    request = _request()
    assessments = list(request.assessments)
    assessments[0] = replace(
        assessments[0],
        proof_refs=("proof:intent:conflict",),
    )
    request = replace(request, assessments=tuple(assessments))
    result = evaluate_target_stability(
        request,
        source_verifier=_true,
        proof_verifier=lambda ref, **context: "CONFLICT",
    )
    assert result.status is TargetStabilityStatus.CONFLICTED
    assert result.elements[0].conflict_refs == ("proof:intent:conflict",)
    assert not result.stable_lock_digest
