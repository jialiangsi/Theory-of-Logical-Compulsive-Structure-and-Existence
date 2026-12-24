from lcse_nextgen.finite_rule_v2 import (
    FiniteRuleExpressionV2,
    FiniteRuleInputSlotV2,
    FiniteRuleOutputBindingV2,
    evaluate_finite_rule_v2,
    finite_rule_v2_digest,
    validate_finite_rule_v2,
)
from lcse_nextgen.model import CheckStatus


def leaf_rule():
    return FiniteRuleExpressionV2(
        schema_version="finite-rule/2",
        input_slots=(),
        domains=(("amount", (0, 100, 200)), ("region", ("EU", "US"))),
        structure_ref_binding={"op": "const", "value": "structure:invoice"},
        output_bindings=(
            FiniteRuleOutputBindingV2("amount", {"op": "const", "value": 200}),
            FiniteRuleOutputBindingV2("region", {"op": "const", "value": "EU"}),
        ),
        condition={
            "op": "and",
            "args": [
                {"op": "gt", "field": "amount", "value": 100},
                {"op": "eq", "field": "region", "value": "EU"},
            ],
        },
        effect="ALLOW",
    )


def test_finite_rule_v2_leaf_evaluation_is_deterministic_and_content_addressed():
    document = leaf_rule()
    assert validate_finite_rule_v2(document) == ()
    first = evaluate_finite_rule_v2(document, {})
    second = evaluate_finite_rule_v2(document, {})
    assert first.status is CheckStatus.PASS
    assert first.output == {
        "structure_ref": "structure:invoice",
        "assignment": {"amount": 200, "region": "EU"},
        "effect": "ALLOW",
    }
    assert first.output_digest == second.output_digest
    assert finite_rule_v2_digest(document) == finite_rule_v2_digest(document)


def test_finite_rule_v2_composes_parent_output_through_typed_input_slot():
    parent = evaluate_finite_rule_v2(leaf_rule(), {})
    assert parent.status is CheckStatus.PASS
    child = FiniteRuleExpressionV2(
        schema_version="finite-rule/2",
        input_slots=(
            FiniteRuleInputSlotV2(
                "slot:invoice", "ALLOW", required_structure_ref="structure:invoice",
            ),
        ),
        domains=(("amount", (0, 100, 200)), ("region", ("EU", "US"))),
        structure_ref_binding={
            "op": "input", "slot_ref": "slot:invoice", "path": "structure_ref",
        },
        output_bindings=(
            FiniteRuleOutputBindingV2(
                "amount",
                {"op": "input", "slot_ref": "slot:invoice", "path": "assignment.amount"},
            ),
            FiniteRuleOutputBindingV2(
                "region",
                {"op": "const", "value": "EU"},
            ),
        ),
        condition={
            "op": "and",
            "args": [
                {"op": "gt", "field": "amount", "value": 100},
                {"op": "eq", "field": "region", "value": "EU"},
            ],
        },
        effect="ALLOW",
    )
    result = evaluate_finite_rule_v2(child, {"slot:invoice": parent.output})
    assert result.status is CheckStatus.PASS
    assert result.output["structure_ref"] == "structure:invoice"
    assert result.output["assignment"] == {"amount": 200, "region": "EU"}


def test_finite_rule_v2_matches_proof_reference_effect_by_typed_source_kind():
    for source_kind in ("P_ID_RECEIPT", "LOCAL_PROOF_CERTIFICATE"):
        proof_ref = "proof:typed-source:" + source_kind.lower()
        output = {
            "structure_ref": "structure:proof-reference",
            "assignment": {
                "proof_ref": proof_ref,
                "source_kind": source_kind,
            },
            "effect": "ECOLOGICAL_PROOF_REFERENCE:" + proof_ref + ":PROVEN",
        }
        document = FiniteRuleExpressionV2(
            schema_version="finite-rule/2",
            input_slots=(
                FiniteRuleInputSlotV2(
                    "slot:proof",
                    "ECOLOGICAL_PROOF_REFERENCE:" + source_kind,
                    required_structure_ref="structure:proof-reference",
                ),
            ),
            domains=(("proof_ref", (proof_ref,)),),
            structure_ref_binding={
                "op": "input", "slot_ref": "slot:proof", "path": "structure_ref",
            },
            output_bindings=(
                FiniteRuleOutputBindingV2(
                    "proof_ref",
                    {"op": "input", "slot_ref": "slot:proof", "path": "assignment.proof_ref"},
                ),
            ),
            condition={"op": "eq", "field": "proof_ref", "value": proof_ref},
            effect="PROOF_REFERENCE_CONSUMED",
        )
        result = evaluate_finite_rule_v2(document, {"slot:proof": output})
        assert result.status is CheckStatus.PASS
        assert result.output["assignment"]["proof_ref"] == proof_ref

        wrong_kind = {
            **output,
            "assignment": {**output["assignment"], "source_kind": "UNTRUSTED_KIND"},
        }
        rejected = evaluate_finite_rule_v2(document, {"slot:proof": wrong_kind})
        assert rejected.status is CheckStatus.FAIL

        wrong_effect = {
            **output,
            "effect": "ECOLOGICAL_PROOF_REFERENCE:proof:substituted:PROVEN",
        }
        rejected = evaluate_finite_rule_v2(document, {"slot:proof": wrong_effect})
        assert rejected.status is CheckStatus.FAIL


def test_finite_rule_v2_rejects_missing_or_reordered_input_slots():
    valid = FiniteRuleExpressionV2(
        schema_version="finite-rule/2",
        input_slots=(
            FiniteRuleInputSlotV2("slot:a", "ALLOW"),
            FiniteRuleInputSlotV2("slot:b", "ALLOW"),
        ),
        domains=(("amount", (0, 100)),),
        structure_ref_binding={"op": "input", "slot_ref": "slot:a", "path": "structure_ref"},
        output_bindings=(
            FiniteRuleOutputBindingV2(
                "amount", {"op": "input", "slot_ref": "slot:a", "path": "assignment.amount"},
            ),
        ),
        condition={"op": "const", "value": True},
        effect="ALLOW",
    )
    assert "FINITE_RULE_V2_INPUT_SLOTS_NOT_CANONICAL" in validate_finite_rule_v2(
        FiniteRuleExpressionV2(
            **{**valid.__dict__, "input_slots": tuple(reversed(valid.input_slots))}
        )
    )
    assert evaluate_finite_rule_v2(valid, {}).status is CheckStatus.FAIL


def test_finite_rule_v2_does_not_coerce_wrong_types_or_expand_domains():
    document = FiniteRuleExpressionV2(
        schema_version="finite-rule/2",
        input_slots=(),
        domains=(("amount", (0, 100)),),
        structure_ref_binding={"op": "const", "value": "structure:invoice"},
        output_bindings=(
            FiniteRuleOutputBindingV2("amount", {"op": "const", "value": True}),
        ),
        condition={"op": "const", "value": True},
        effect="ALLOW",
    )
    result = evaluate_finite_rule_v2(document, {})
    assert result.status is CheckStatus.FAIL
    assert result.errors == ("FINITE_RULE_V2_OUTPUT_VALUE_OUT_OF_DOMAIN",)


def test_finite_rule_v2_resource_exhaustion_is_unknown_not_false():
    document = FiniteRuleExpressionV2(
        schema_version="finite-rule/2",
        input_slots=(),
        domains=(("amount", tuple(range(101))),),
        structure_ref_binding={"op": "const", "value": "structure:invoice"},
        output_bindings=(
            FiniteRuleOutputBindingV2("amount", {"op": "const", "value": 100}),
        ),
        condition={"op": "const", "value": True},
        effect="ALLOW",
    )
    result = evaluate_finite_rule_v2(document, {}, max_assignments=100)
    assert result.status is CheckStatus.UNKNOWN
    assert "FINITE_RULE_V2_ASSIGNMENT_BUDGET_EXCEEDED" in result.errors


def test_finite_rule_v2_unsupported_condition_operator_is_unknown():
    document = FiniteRuleExpressionV2(
        schema_version="finite-rule/2",
        input_slots=(),
        domains=(("amount", (0, 100)),),
        structure_ref_binding={"op": "const", "value": "structure:invoice"},
        output_bindings=(
            FiniteRuleOutputBindingV2("amount", {"op": "const", "value": 100}),
        ),
        condition={"op": "custom-eval", "code": "anything"},
        effect="ALLOW",
    )
    result = evaluate_finite_rule_v2(document, {})
    assert result.status is CheckStatus.UNKNOWN
    assert "FINITE_RULE_V2_CONDITION_OPERATOR_UNSUPPORTED" in result.errors


def test_finite_rule_v2_rejects_unbounded_scalar_values():
    document = FiniteRuleExpressionV2(
        schema_version="finite-rule/2",
        input_slots=(),
        domains=(("amount", (1 << 5000,)),),
        structure_ref_binding={"op": "const", "value": "structure:invoice"},
        output_bindings=(
            FiniteRuleOutputBindingV2("amount", {"op": "const", "value": 1 << 5000}),
        ),
        condition={"op": "const", "value": True},
        effect="ALLOW",
    )
    assert "FINITE_RULE_V2_DOMAIN_VALUE_INVALID" in validate_finite_rule_v2(document)


def test_finite_rule_v2_field_budget_is_bounded_and_inconclusive():
    domains = tuple((f"field:{index:03d}", (0,)) for index in range(129))
    bindings = tuple(
        FiniteRuleOutputBindingV2(
            field, {"op": "const", "value": 0},
        )
        for field, _values in domains
    )
    document = FiniteRuleExpressionV2(
        "finite-rule/2", (), domains,
        {"op": "const", "value": "structure:budget"},
        bindings, {"op": "const", "value": True}, "ALLOW",
    )
    result = evaluate_finite_rule_v2(document, {})
    assert result.status is CheckStatus.UNKNOWN
    assert "FINITE_RULE_V2_FIELD_BUDGET_EXCEEDED" in result.errors
