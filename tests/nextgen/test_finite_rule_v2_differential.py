"""Independent test oracle for the bounded finite-rule/2 boolean subset."""
from lcse_nextgen.finite_rule_v2 import (
    FiniteRuleExpressionV2, FiniteRuleOutputBindingV2, evaluate_finite_rule_v2,
)
from lcse_nextgen.model import CheckStatus


def oracle(expr, assignment):
    op = expr["op"]
    if op == "const":
        return expr["value"]
    if op == "and":
        return all(oracle(item, assignment) for item in expr["args"])
    if op == "or":
        return any(oracle(item, assignment) for item in expr["args"])
    if op == "not":
        return not oracle(expr["arg"], assignment)
    left = assignment[expr["field"]]
    if op == "eq":
        return left == expr["value"]
    if op == "ne":
        return left != expr["value"]
    if op == "lt":
        return left < expr["value"]
    if op == "lte":
        return left <= expr["value"]
    if op == "gt":
        return left > expr["value"]
    if op == "gte":
        return left >= expr["value"]
    if op == "in":
        return left in expr["values"]
    if op == "not_in":
        return left not in expr["values"]
    raise AssertionError("oracle does not implement unsupported operators")


def test_finite_rule_v2_matches_independent_boolean_oracle_for_fixed_vectors():
    conditions = (
        {"op": "eq", "field": "amount", "value": 0},
        {"op": "ne", "field": "amount", "value": 2},
        {"op": "lt", "field": "amount", "value": 3},
        {"op": "lte", "field": "amount", "value": 2},
        {"op": "gt", "field": "amount", "value": 1},
        {"op": "gte", "field": "amount", "value": 2},
        {"op": "in", "field": "amount", "values": [0, 3]},
        {"op": "not_in", "field": "amount", "values": [1, 2]},
        {"op": "and", "args": [
            {"op": "gt", "field": "amount", "value": 0},
            {"op": "lte", "field": "amount", "value": 3},
        ]},
        {"op": "or", "args": [
            {"op": "eq", "field": "amount", "value": 0},
            {"op": "eq", "field": "amount", "value": 3},
        ]},
        {"op": "not", "arg": {"op": "eq", "field": "amount", "value": 2}},
        {"op": "and", "args": [
            {"op": "not", "arg": {"op": "lt", "field": "amount", "value": 0}},
            {"op": "or", "args": [
                {"op": "eq", "field": "amount", "value": 1},
                {"op": "gte", "field": "amount", "value": 3},
            ]},
        ]},
    )
    for value in (0, 1, 2, 3):
        assignment = {"amount": value}
        for condition in conditions:
            document = FiniteRuleExpressionV2(
                "finite-rule/2",
                (),
                (("amount", (0, 1, 2, 3)),),
                {"op": "const", "value": "structure:oracle"},
                (FiniteRuleOutputBindingV2(
                    "amount", {"op": "const", "value": value},
                ),),
                condition,
                "ALLOW",
            )
            result = evaluate_finite_rule_v2(document, {})
            expected = oracle(condition, assignment)
            assert result.status is (
                CheckStatus.PASS if expected else CheckStatus.FAIL
            ), (value, condition, result)


def test_finite_rule_v2_reference_oracle_covers_boolean_constant_and_nested_not():
    document = FiniteRuleExpressionV2(
        "finite-rule/2",
        (),
        (("flag", (False, True)),),
        {"op": "const", "value": "structure:boolean"},
        (FiniteRuleOutputBindingV2(
            "flag", {"op": "const", "value": True},
        ),),
        {"op": "and", "args": [
            {"op": "const", "value": True},
            {"op": "not", "arg": {"op": "const", "value": False}},
        ]},
        "ALLOW",
    )
    result = evaluate_finite_rule_v2(document, {})
    assert result.status is CheckStatus.PASS
    assert oracle(document.condition, {"flag": True}) is True
