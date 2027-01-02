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


def test_finite_rule_v3_copies_and_unions_dynamic_proof_reference_bindings():
    from lcse_nextgen.finite_rule_v2 import (
        FiniteRuleExpressionV3, FiniteRuleInputSlotV3, FiniteRuleOutputBindingV3,
        evaluate_finite_rule_v3, finite_rule_v3_digest, validate_finite_rule_v3,
    )
    from lcse_nextgen.eag_ps import digest

    proof_a, proof_b = "proof:source:a", "proof:source:b"
    def source_output(proof_ref):
        return {
            "structure_ref": "structure:proof-reference",
            "assignment": {
                "proof_ref": proof_ref, "source_kind": "P_ID_RECEIPT",
                "member_proof_refs": [proof_ref], "relation_ref": "relation:r01",
                "participant_refs_digest": "a" * 64,
            },
            "effect": "ECOLOGICAL_PROOF_REFERENCE:" + proof_ref + ":PROVEN",
        }
    document = FiniteRuleExpressionV3(
        "finite-rule/3",
        (
            FiniteRuleInputSlotV3("slot:a", required_proof_reference_source_kinds=("P_ID_RECEIPT",),
                                  required_structure_refs=("structure:proof-reference",)),
            FiniteRuleInputSlotV3("slot:b", required_proof_reference_source_kinds=("P_ID_RECEIPT",),
                                  required_structure_refs=("structure:proof-reference",)),
        ),
        (("condition_gate", (True,)),),
        {"op": "const", "value": "structure:ecological-proof-reference-group"},
        (
            FiniteRuleOutputBindingV3("condition_gate", "boolean", {"op": "const", "value": True}),
            FiniteRuleOutputBindingV3("member_proof_refs", "string_list",
                                      {"op": "union", "path": "assignment.member_proof_refs"}),
            FiniteRuleOutputBindingV3("member_proof_refs_digest", "string", {
                "op": "digest", "source": {"op": "union", "path": "assignment.member_proof_refs"},
            }),
            FiniteRuleOutputBindingV3("participant_refs_digest", "string",
                                      {"op": "input", "slot_ref": "slot:a", "path": "assignment.participant_refs_digest"}),
            FiniteRuleOutputBindingV3("relation_ref", "string",
                                      {"op": "input", "slot_ref": "slot:a", "path": "assignment.relation_ref"}),
        ),
        {"op": "eq", "field": "condition_gate", "value": True},
        "ECOLOGICAL_PROOF_REFERENCE_GROUP:PROVEN",
    )
    assert validate_finite_rule_v3(document) == ()
    inputs = {"slot:a": source_output(proof_a), "slot:b": source_output(proof_b)}
    first = evaluate_finite_rule_v3(document, inputs)
    second = evaluate_finite_rule_v3(document, inputs)
    assert first.status is CheckStatus.PASS
    assert first.output["assignment"]["member_proof_refs"] == [proof_a, proof_b]
    assert first.output["assignment"]["member_proof_refs_digest"] == digest([proof_a, proof_b])
    assert first.output["assignment"]["relation_ref"] == "relation:r01"
    assert first.output_digest == second.output_digest
    assert finite_rule_v3_digest(document) == finite_rule_v3_digest(document)


def test_finite_rule_v3_accepts_bounded_optional_input_slot_subsets():
    from lcse_nextgen.finite_rule_v2 import (
        FiniteRuleExpressionV3, FiniteRuleInputSlotV3, FiniteRuleOutputBindingV3,
        evaluate_finite_rule_v3, finite_rule_v3_body, validate_finite_rule_v3,
    )
    from lcse_nextgen.eag_ps import digest

    slots = tuple(
        FiniteRuleInputSlotV3(
            "slot:proof:" + f"{index:03d}",
            required_proof_reference_source_kinds=("LOCAL_PROOF_CERTIFICATE",),
            required_structure_refs=("structure:proof-reference",),
            optional=True,
        )
        for index in range(8)
    )
    document = FiniteRuleExpressionV3(
        "finite-rule/3",
        slots,
        (("condition_gate", (True,)),),
        {"op": "const", "value": "structure:r01:proof-reference-set"},
        (
            FiniteRuleOutputBindingV3(
                "condition_gate", "boolean", {"op": "const", "value": True},
            ),
            FiniteRuleOutputBindingV3(
                "member_proof_refs", "string_list",
                {"op": "union", "path": "assignment.member_proof_refs"},
            ),
            FiniteRuleOutputBindingV3(
                "member_proof_refs_digest", "string",
                {
                    "op": "digest",
                    "source": {"op": "union", "path": "assignment.member_proof_refs"},
                },
            ),
        ),
        {"op": "eq", "field": "condition_gate", "value": True},
        "ECOLOGICAL_PROOF_REFERENCE_SET:PROVEN",
    )
    assert validate_finite_rule_v3(document) == ()
    assert finite_rule_v3_body(document)["input_slots"][0]["optional"] is True

    def source(proof_ref):
        return {
            "structure_ref": "structure:proof-reference",
            "assignment": {
                "proof_ref": proof_ref,
                "source_kind": "LOCAL_PROOF_CERTIFICATE",
                "member_proof_refs": [proof_ref],
            },
            "effect": "ECOLOGICAL_PROOF_REFERENCE:" + proof_ref + ":PROVEN",
        }

    sparse_inputs = {
        "slot:proof:001": source("proof:r01:source"),
        "slot:proof:006": source("proof:r01:target"),
    }
    result = evaluate_finite_rule_v3(document, sparse_inputs)
    expected_refs = ["proof:r01:source", "proof:r01:target"]
    assert result.status is CheckStatus.PASS
    assert result.output["assignment"]["member_proof_refs"] == expected_refs
    assert result.output["assignment"]["member_proof_refs_digest"] == digest(expected_refs)

    empty = evaluate_finite_rule_v3(document, {})
    assert empty.status is CheckStatus.PASS
    assert empty.output["assignment"]["member_proof_refs"] == []

    assert evaluate_finite_rule_v3(
        document, {"slot:unknown": source("proof:r01:unknown")},
    ).status is CheckStatus.FAIL


def test_finite_rule_v3_rejects_untrusted_source_kind_and_malformed_member_refs():
    from lcse_nextgen.finite_rule_v2 import (
        FiniteRuleExpressionV3, FiniteRuleInputSlotV3, FiniteRuleOutputBindingV3,
        evaluate_finite_rule_v3,
    )
    document = FiniteRuleExpressionV3(
        "finite-rule/3",
        (FiniteRuleInputSlotV3("slot:source", required_proof_reference_source_kinds=("P_ID_RECEIPT",),
                               required_structure_refs=("structure:proof-reference",)),),
        (("condition_gate", (True,)),),
        {"op": "const", "value": "structure:group"},
        (
            FiniteRuleOutputBindingV3("condition_gate", "boolean", {"op": "const", "value": True}),
            FiniteRuleOutputBindingV3("member_proof_refs", "string_list",
                                      {"op": "union", "path": "assignment.member_proof_refs"}),
        ),
        {"op": "eq", "field": "condition_gate", "value": True},
        "ECOLOGICAL_PROOF_REFERENCE_GROUP:PROVEN",
    )
    base = {
        "structure_ref": "structure:proof-reference",
        "assignment": {"proof_ref": "proof:source:a", "source_kind": "LOCAL_PROOF_CERTIFICATE",
                       "member_proof_refs": ["proof:source:a"]},
        "effect": "ECOLOGICAL_PROOF_REFERENCE:proof:source:a:PROVEN",
    }
    assert evaluate_finite_rule_v3(document, {"slot:source": base}).status is CheckStatus.FAIL
    valid = {**base, "assignment": {**base["assignment"], "source_kind": "P_ID_RECEIPT"}}
    assert evaluate_finite_rule_v3(document, {"slot:source": valid}).status is CheckStatus.PASS
    malformed = {**valid, "assignment": {**valid["assignment"], "member_proof_refs": ["not-a-proof-ref"]}}
    assert evaluate_finite_rule_v3(document, {"slot:source": malformed}).status is CheckStatus.FAIL


def test_finite_rule_v3_unions_optional_member_refs_from_typed_proof_leaves():
    from lcse_nextgen.finite_rule_v2 import (
        FiniteRuleExpressionV3, FiniteRuleInputSlotV3, FiniteRuleOutputBindingV3,
        evaluate_finite_rule_v3,
    )
    document = FiniteRuleExpressionV3(
        "finite-rule/3",
        (
            FiniteRuleInputSlotV3(
                "slot:denial",
                required_effects=("P_ID_COUNTERFACTUAL_DENIAL_PROVEN",),
                required_structure_refs=("structure:object:a",),
            ),
            FiniteRuleInputSlotV3(
                "slot:identity",
                required_proof_reference_source_kinds=("P_ID_RECEIPT",),
                required_structure_refs=("structure:object:a",),
            ),
        ),
        (("condition_gate", (True,)),),
        {"op": "const", "value": "structure:relation:source-core"},
        (
            FiniteRuleOutputBindingV3(
                "condition_gate", "boolean", {"op": "const", "value": True},
            ),
            FiniteRuleOutputBindingV3(
                "member_proof_refs", "string_list",
                {"op": "union", "path": "assignment.member_proof_refs"},
            ),
        ),
        {"op": "eq", "field": "condition_gate", "value": True},
        "ECOLOGICAL_OBLIGATION:SOURCE_CORE_BREAKAGE:PROVEN",
    )
    inputs = {
        "slot:identity": {
            "structure_ref": "structure:object:a",
            "assignment": {
                "proof_ref": "proof:gamma0:source-a",
                "source_kind": "P_ID_RECEIPT",
                "member_proof_refs": ["proof:gamma0:source-a"],
            },
            "effect": "ECOLOGICAL_PROOF_REFERENCE:proof:gamma0:source-a:PROVEN",
        },
        "slot:denial": {
            "structure_ref": "structure:object:a",
            "assignment": {
                "denial_mode": "SOURCE_CORE_BREAKAGE",
                "denied_target_ref": "object:a",
            },
            "effect": "P_ID_COUNTERFACTUAL_DENIAL_PROVEN",
        },
    }
    result = evaluate_finite_rule_v3(document, inputs)
    assert result.status is CheckStatus.PASS
    assert result.output["assignment"]["member_proof_refs"] == [
        "proof:gamma0:source-a",
    ]
    malformed = {
        **inputs,
        "slot:denial": {
            **inputs["slot:denial"],
            "assignment": {"member_proof_refs": ["not-a-proof-ref"]},
        },
    }
    assert evaluate_finite_rule_v3(document, malformed).status is CheckStatus.FAIL
