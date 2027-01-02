"""Deterministic finite-rule/2 expression bindings for compositional proof replay.

This module evaluates one typed rule node against already replayed predecessor
outputs. It does not authenticate those outputs; the certificate checker must
verify every predecessor independently before calling this evaluator.
"""
from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping
import json
from math import isfinite
from typing import Any

from .eag_ps import digest
from .finite_rule_logic import _evaluate, _validate_expr
from .model import CheckStatus


@dataclass(frozen=True)
class FiniteRuleInputSlotV2:
    slot_ref: str
    required_effect: str
    required_structure_ref: str = ""


@dataclass(frozen=True)
class FiniteRuleOutputBindingV2:
    field: str
    source: Mapping[str, Any]


@dataclass(frozen=True)
class FiniteRuleExpressionV2:
    schema_version: str
    input_slots: tuple[FiniteRuleInputSlotV2, ...]
    domains: tuple[tuple[str, tuple[Any, ...]], ...]
    structure_ref_binding: Mapping[str, Any]
    output_bindings: tuple[FiniteRuleOutputBindingV2, ...]
    condition: Mapping[str, Any]
    effect: str


@dataclass(frozen=True)
class FiniteRuleV2Evaluation:
    status: CheckStatus
    output: Mapping[str, Any] | None = None
    output_digest: str = ""
    errors: tuple[str, ...] = ()


def _ref(value: object, prefix: str | None = None) -> bool:
    if not isinstance(value, str) or not value.strip() or len(value) > 512:
        return False
    if any(ch.isspace() or ord(ch) < 32 for ch in value):
        return False
    return prefix is None or value.startswith(prefix)


def _scalar(value: Any) -> bool:
    if value is None or isinstance(value, bool):
        return True
    if isinstance(value, str):
        return len(value) <= 4096
    if type(value) is int:
        return value.bit_length() <= 4096
    return isinstance(value, float) and isfinite(value)


def _json_value(value: Any) -> Any:
    if _scalar(value):
        return value
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("FINITE_RULE_V2_MAPPING_KEY_INVALID")
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    raise ValueError("FINITE_RULE_V2_VALUE_NOT_JSON")


def finite_rule_v2_body(document: FiniteRuleExpressionV2) -> dict[str, Any]:
    return {
        "schema_version": document.schema_version,
        "input_slots": [
            {
                "slot_ref": slot.slot_ref,
                "required_effect": slot.required_effect,
                **({"required_structure_ref": slot.required_structure_ref}
                   if slot.required_structure_ref else {}),
            }
            for slot in document.input_slots
        ],
        "domains": [[field, [_json_value(value) for value in values]]
                    for field, values in document.domains],
        "structure_ref_binding": _json_value(document.structure_ref_binding),
        "output_bindings": [
            {"field": binding.field, "source": _json_value(binding.source)}
            for binding in document.output_bindings
        ],
        "condition": _json_value(document.condition),
        "effect": document.effect,
    }


def finite_rule_v2_digest(document: FiniteRuleExpressionV2) -> str:
    return digest(finite_rule_v2_body(document))


def validate_finite_rule_v2(
    document: FiniteRuleExpressionV2,
    *,
    max_assignments: int = 10_000,
    max_input_slots: int = 32,
    max_fields: int = 128,
) -> tuple[str, ...]:
    issues: list[str] = []
    if not isinstance(document, FiniteRuleExpressionV2):
        return ("FINITE_RULE_V2_DOCUMENT_TYPE_INVALID",)
    if document.schema_version != "finite-rule/2":
        issues.append("FINITE_RULE_V2_SCHEMA_UNSUPPORTED")
    if not _ref(document.effect):
        issues.append("FINITE_RULE_V2_EFFECT_INVALID")
    if type(max_assignments) is not int or not 1 <= max_assignments <= 100_000:
        issues.append("FINITE_RULE_V2_ASSIGNMENT_BUDGET_INVALID")
    if type(max_input_slots) is not int or not 0 <= max_input_slots <= 32:
        issues.append("FINITE_RULE_V2_INPUT_SLOT_BUDGET_INVALID")
    if type(max_fields) is not int or not 1 <= max_fields <= 128:
        issues.append("FINITE_RULE_V2_FIELD_BUDGET_INVALID")

    slots = document.input_slots
    if not isinstance(slots, tuple) or len(slots) > max_input_slots:
        issues.append("FINITE_RULE_V2_INPUT_SLOTS_INVALID")
        slots = ()
    slot_refs: list[str] = []
    for slot in slots:
        if not isinstance(slot, FiniteRuleInputSlotV2):
            issues.append("FINITE_RULE_V2_INPUT_SLOT_TYPE_INVALID")
            continue
        if not _ref(slot.slot_ref, "slot:") or not _ref(slot.required_effect):
            issues.append("FINITE_RULE_V2_INPUT_SLOT_BINDING_INVALID")
        if slot.required_structure_ref and not _ref(slot.required_structure_ref, "structure:"):
            issues.append("FINITE_RULE_V2_INPUT_SLOT_STRUCTURE_REF_INVALID")
        if isinstance(slot.slot_ref, str):
            slot_refs.append(slot.slot_ref)
    if slot_refs != sorted(set(slot_refs)) or len(slot_refs) != len(slots):
        issues.append("FINITE_RULE_V2_INPUT_SLOTS_NOT_CANONICAL")

    domains = document.domains
    domain_map: dict[str, tuple[Any, ...]] = {}
    if not isinstance(domains, tuple) or not domains:
        issues.append("FINITE_RULE_V2_DOMAINS_REQUIRED")
        domains = ()
    elif len(domains) > max_fields:
        issues.append("FINITE_RULE_V2_FIELD_BUDGET_EXCEEDED")
        domains = domains[:max_fields]
    assignments = 1
    domain_names: list[str] = []
    for item in domains:
        if not isinstance(item, tuple) or len(item) != 2:
            issues.append("FINITE_RULE_V2_DOMAIN_SHAPE_INVALID")
            continue
        field, values = item
        if not _ref(field) or not isinstance(values, tuple) or not values:
            issues.append("FINITE_RULE_V2_DOMAIN_EMPTY_OR_INVALID")
            continue
        if any(not _scalar(value) for value in values):
            issues.append("FINITE_RULE_V2_DOMAIN_VALUE_INVALID")
            continue
        if len({type(value) for value in values}) != 1 or len(set(values)) != len(values):
            issues.append("FINITE_RULE_V2_DOMAIN_VALUES_NOT_HOMOGENEOUS_UNIQUE")
        domain_map[field] = values
        domain_names.append(field)
        assignments *= len(values)
        if type(max_assignments) is int and assignments > max_assignments:
            issues.append("FINITE_RULE_V2_ASSIGNMENT_BUDGET_EXCEEDED")
            break
    if domain_names != sorted(set(domain_names)) or len(domain_map) != len(domain_names):
        issues.append("FINITE_RULE_V2_DOMAINS_NOT_CANONICAL")

    binding = document.structure_ref_binding
    if not isinstance(binding, Mapping):
        issues.append("FINITE_RULE_V2_STRUCTURE_BINDING_INVALID")
    elif binding.get("op") == "const":
        if set(binding) != {"op", "value"} or not _ref(binding.get("value"), "structure:"):
            issues.append("FINITE_RULE_V2_STRUCTURE_CONSTANT_INVALID")
    elif binding.get("op") == "input":
        if (
            set(binding) != {"op", "slot_ref", "path"}
            or binding.get("slot_ref") not in slot_refs
            or binding.get("path") != "structure_ref"
        ):
            issues.append("FINITE_RULE_V2_STRUCTURE_INPUT_BINDING_INVALID")
    else:
        issues.append("FINITE_RULE_V2_STRUCTURE_BINDING_UNSUPPORTED")

    output_bindings = document.output_bindings
    output_fields: list[str] = []
    if not isinstance(output_bindings, tuple):
        issues.append("FINITE_RULE_V2_OUTPUT_BINDINGS_INVALID")
        output_bindings = ()
    elif len(output_bindings) > max_fields:
        issues.append("FINITE_RULE_V2_FIELD_BUDGET_EXCEEDED")
        output_bindings = output_bindings[:max_fields]
    for item in output_bindings:
        if not isinstance(item, FiniteRuleOutputBindingV2):
            issues.append("FINITE_RULE_V2_OUTPUT_BINDING_TYPE_INVALID")
            continue
        if not _ref(item.field) or item.field not in domain_map:
            issues.append("FINITE_RULE_V2_OUTPUT_FIELD_INVALID")
        if isinstance(item.field, str):
            output_fields.append(item.field)
        source = item.source
        if not isinstance(source, Mapping):
            issues.append("FINITE_RULE_V2_OUTPUT_SOURCE_INVALID")
        elif source.get("op") == "const":
            if set(source) != {"op", "value"} or not _scalar(source.get("value")):
                issues.append("FINITE_RULE_V2_OUTPUT_CONSTANT_INVALID")
        elif source.get("op") == "input":
            path = source.get("path")
            valid_path = path == "structure_ref" or path == "effect"
            if isinstance(path, str) and path.startswith("assignment."):
                valid_path = _ref(path.removeprefix("assignment."))
            if (
                set(source) != {"op", "slot_ref", "path"}
                or source.get("slot_ref") not in slot_refs
                or not valid_path
            ):
                issues.append("FINITE_RULE_V2_OUTPUT_INPUT_BINDING_UNSUPPORTED")
        else:
            issues.append("FINITE_RULE_V2_OUTPUT_SOURCE_UNSUPPORTED")
    if output_fields != sorted(set(output_fields)) or set(output_fields) != set(domain_map):
        issues.append("FINITE_RULE_V2_OUTPUT_FIELDS_NOT_EXACT")

    try:
        _validate_expr(document.condition, domain_map)
    except ValueError as exc:
        code = str(exc)
        if code == "RULE_EXPRESSION_OPERATOR_UNSUPPORTED":
            issues.append("FINITE_RULE_V2_CONDITION_OPERATOR_UNSUPPORTED")
        else:
            issues.append("FINITE_RULE_V2_CONDITION_INVALID")
    except (TypeError, KeyError):
        issues.append("FINITE_RULE_V2_CONDITION_INVALID")

    return tuple(sorted(set(issues)))


def _resolve_source(source: Mapping[str, Any], inputs: Mapping[str, Mapping[str, Any]]) -> Any:
    if source["op"] == "const":
        return source["value"]
    slot_output = inputs[source["slot_ref"]]
    path = source["path"]
    if path == "structure_ref":
        return slot_output["structure_ref"]
    if path == "effect":
        return slot_output["effect"]
    if path.startswith("assignment."):
        return slot_output["assignment"][path.removeprefix("assignment.")]
    raise ValueError("FINITE_RULE_V2_SOURCE_PATH_UNSUPPORTED")


def evaluate_finite_rule_v2(
    document: FiniteRuleExpressionV2,
    inputs: Mapping[str, Mapping[str, Any]],
    *,
    max_assignments: int = 10_000,
) -> FiniteRuleV2Evaluation:
    """Recompute one node output from verified predecessor outputs and its finite rule."""
    issues = validate_finite_rule_v2(document, max_assignments=max_assignments)
    if issues:
        unsupported = {
            "FINITE_RULE_V2_SCHEMA_UNSUPPORTED",
            "FINITE_RULE_V2_STRUCTURE_BINDING_UNSUPPORTED",
            "FINITE_RULE_V2_OUTPUT_SOURCE_UNSUPPORTED",
            "FINITE_RULE_V2_OUTPUT_INPUT_BINDING_UNSUPPORTED",
            "FINITE_RULE_V2_CONDITION_OPERATOR_UNSUPPORTED",
        }
        if any(issue in unsupported or "BUDGET_EXCEEDED" in issue for issue in issues):
            return FiniteRuleV2Evaluation(CheckStatus.UNKNOWN, errors=issues)
        return FiniteRuleV2Evaluation(CheckStatus.FAIL, errors=issues)
    if not isinstance(inputs, Mapping) or set(inputs) != {
        slot.slot_ref for slot in document.input_slots
    }:
        return FiniteRuleV2Evaluation(
            CheckStatus.FAIL, errors=("FINITE_RULE_V2_INPUT_SLOT_SET_MISMATCH",),
        )

    normalized_inputs: dict[str, Mapping[str, Any]] = {}
    for slot in document.input_slots:
        output = inputs.get(slot.slot_ref)
        if (
            not isinstance(output, Mapping)
            or set(output) != {"structure_ref", "assignment", "effect"}
            or not _ref(output.get("structure_ref"), "structure:")
            or not isinstance(output.get("assignment"), Mapping)
            or not isinstance(output.get("effect"), str)
        ):
            return FiniteRuleV2Evaluation(
                CheckStatus.FAIL, errors=("FINITE_RULE_V2_PREDECESSOR_OUTPUT_INVALID",),
            )
        if output["effect"] != slot.required_effect:
            assignment = output["assignment"]
            proof_ref = assignment.get("proof_ref")
            source_kind = assignment.get("source_kind")
            typed_proof_reference = (
                source_kind in {"P_ID_RECEIPT", "LOCAL_PROOF_CERTIFICATE"}
                and isinstance(proof_ref, str)
                and proof_ref.startswith("proof:")
                and output["effect"] == (
                    "ECOLOGICAL_PROOF_REFERENCE:" + proof_ref + ":PROVEN"
                )
                and slot.required_effect == (
                    "ECOLOGICAL_PROOF_REFERENCE:" + source_kind
                )
            )
            if not typed_proof_reference:
                return FiniteRuleV2Evaluation(
                    CheckStatus.FAIL, errors=("FINITE_RULE_V2_PREDECESSOR_EFFECT_MISMATCH",),
                )
        if slot.required_structure_ref and output["structure_ref"] != slot.required_structure_ref:
            return FiniteRuleV2Evaluation(
                CheckStatus.FAIL, errors=("FINITE_RULE_V2_PREDECESSOR_STRUCTURE_MISMATCH",),
            )
        normalized_inputs[slot.slot_ref] = output

    try:
        binding = document.structure_ref_binding
        structure_ref = (
            binding["value"] if binding["op"] == "const"
            else normalized_inputs[binding["slot_ref"]]["structure_ref"]
        )
        assignment = {
            item.field: _resolve_source(item.source, normalized_inputs)
            for item in document.output_bindings
        }
        if set(assignment) != {field for field, _ in document.domains}:
            raise ValueError("FINITE_RULE_V2_OUTPUT_ASSIGNMENT_FIELDS_MISMATCH")
        for field, values in document.domains:
            value = assignment[field]
            if not _scalar(value) or type(value) is not type(values[0]) or value not in values:
                return FiniteRuleV2Evaluation(
                    CheckStatus.FAIL,
                    errors=("FINITE_RULE_V2_OUTPUT_VALUE_OUT_OF_DOMAIN",),
                )
        if not _evaluate(document.condition, assignment):
            return FiniteRuleV2Evaluation(
                CheckStatus.FAIL, errors=("FINITE_RULE_V2_CONDITION_FALSE",),
            )
        output = {
            "structure_ref": structure_ref,
            "assignment": assignment,
            "effect": document.effect,
        }
        output_digest = digest(_json_value(output))
        return FiniteRuleV2Evaluation(CheckStatus.PASS, output, output_digest)
    except (KeyError, TypeError, ValueError, OverflowError):
        return FiniteRuleV2Evaluation(
            CheckStatus.FAIL, errors=("FINITE_RULE_V2_BINDING_CONTRADICTION",),
        )


@dataclass(frozen=True)
class FiniteRuleInputSlotV3:
    slot_ref: str
    required_effects: tuple[str, ...] = ()
    required_proof_reference_source_kinds: tuple[str, ...] = ()
    required_structure_refs: tuple[str, ...] = ()
    optional: bool = False


@dataclass(frozen=True)
class FiniteRuleOutputBindingV3:
    field: str
    value_type: str
    source: Mapping[str, Any]


@dataclass(frozen=True)
class FiniteRuleExpressionV3:
    """Finite predicate domains with typed, dynamically bound compositional outputs."""
    schema_version: str
    input_slots: tuple[FiniteRuleInputSlotV3, ...]
    domains: tuple[tuple[str, tuple[Any, ...]], ...]
    structure_ref_binding: Mapping[str, Any]
    output_bindings: tuple[FiniteRuleOutputBindingV3, ...]
    condition: Mapping[str, Any]
    effect: str


def finite_rule_v3_body(document: FiniteRuleExpressionV3) -> dict[str, Any]:
    return {
        "schema_version": document.schema_version,
        "input_slots": [
            {
                "slot_ref": slot.slot_ref,
                "required_effects": list(slot.required_effects),
                "required_proof_reference_source_kinds": list(slot.required_proof_reference_source_kinds),
                "required_structure_refs": list(slot.required_structure_refs),
                **({"optional": True} if slot.optional else {}),
            }
            for slot in document.input_slots
        ],
        "domains": [[field, [_json_value(value) for value in values]]
                    for field, values in document.domains],
        "structure_ref_binding": _json_value(document.structure_ref_binding),
        "output_bindings": [
            {"field": item.field, "value_type": item.value_type, "source": _json_value(item.source)}
            for item in document.output_bindings
        ],
        "condition": _json_value(document.condition),
        "effect": document.effect,
    }


def finite_rule_v3_digest(document: FiniteRuleExpressionV3) -> str:
    return digest(finite_rule_v3_body(document))


def _finite_rule_v3_value_matches(value: Any, value_type: str) -> bool:
    if value_type == "string":
        return isinstance(value, str) and len(value) <= 4096 and not any(ord(ch) < 32 for ch in value)
    if value_type == "string_list":
        return (
            isinstance(value, (tuple, list)) and len(value) <= 256
            and all(isinstance(item, str) and 0 < len(item) <= 512
                    and not any(ord(ch) < 32 for ch in item) for item in value)
            and list(value) == sorted(set(value))
        )
    if value_type == "boolean":
        return type(value) is bool
    if value_type == "integer":
        return type(value) is int and value.bit_length() <= 4096
    if value_type == "number":
        return type(value) in (int, float) and (type(value) is int or isfinite(value))
    if value_type == "json":
        try:
            encoded = json.dumps(_json_value(value), sort_keys=True, separators=(",", ":"),
                                 ensure_ascii=False, allow_nan=False).encode("utf-8")
            return len(encoded) <= 1024 * 1024
        except (TypeError, ValueError, OverflowError):
            return False
    return False


def _validate_finite_rule_v3_source(source: Any, *, slots: set[str], value_type: str,
                                    depth: int = 0) -> bool:
    if depth > 8 or not isinstance(source, Mapping):
        return False
    op = source.get("op")
    if op == "const":
        return set(source) == {"op", "value"} and _finite_rule_v3_value_matches(source.get("value"), value_type)
    if op == "input":
        path = source.get("path")
        return (
            set(source) == {"op", "slot_ref", "path"}
            and source.get("slot_ref") in slots
            and isinstance(path, str)
            and (path in {"structure_ref", "effect"}
                 or (path.startswith("assignment.") and _ref(path.removeprefix("assignment."))))
        )
    if op == "union":
        return value_type == "string_list" and set(source) == {"op", "path"} and source.get("path") == "assignment.member_proof_refs"
    if op == "digest":
        return (
            value_type == "string" and set(source) == {"op", "source"}
            and _validate_finite_rule_v3_source(source.get("source"), slots=slots,
                                                value_type="string_list", depth=depth + 1)
        )
    return False


def validate_finite_rule_v3(document: FiniteRuleExpressionV3, *, max_assignments: int = 10_000,
                            max_input_slots: int = 128, max_fields: int = 128) -> tuple[str, ...]:
    issues: list[str] = []
    if not isinstance(document, FiniteRuleExpressionV3):
        return ("FINITE_RULE_V3_DOCUMENT_TYPE_INVALID",)
    if document.schema_version != "finite-rule/3":
        issues.append("FINITE_RULE_V3_SCHEMA_UNSUPPORTED")
    if not _ref(document.effect):
        issues.append("FINITE_RULE_V3_EFFECT_INVALID")
    if type(max_assignments) is not int or not 1 <= max_assignments <= 100_000:
        issues.append("FINITE_RULE_V3_ASSIGNMENT_BUDGET_INVALID")
    if type(max_input_slots) is not int or not 0 <= max_input_slots <= 128:
        issues.append("FINITE_RULE_V3_INPUT_SLOT_BUDGET_INVALID")
    if type(max_fields) is not int or not 1 <= max_fields <= 128:
        issues.append("FINITE_RULE_V3_FIELD_BUDGET_INVALID")
    slots = document.input_slots
    if not isinstance(slots, tuple) or len(slots) > max_input_slots:
        issues.append("FINITE_RULE_V3_INPUT_SLOTS_INVALID")
        slots = ()
    slot_refs: list[str] = []
    for slot in slots:
        if not isinstance(slot, FiniteRuleInputSlotV3):
            issues.append("FINITE_RULE_V3_INPUT_SLOT_TYPE_INVALID")
            continue
        if not _ref(slot.slot_ref, "slot:"):
            issues.append("FINITE_RULE_V3_INPUT_SLOT_REF_INVALID")
        if (
            not isinstance(slot.required_effects, tuple)
            or any(not _ref(item) for item in slot.required_effects)
            or slot.required_effects != tuple(sorted(set(slot.required_effects)))
        ):
            issues.append("FINITE_RULE_V3_INPUT_EFFECTS_INVALID")
        if (
            not isinstance(slot.required_proof_reference_source_kinds, tuple)
            or any(item not in {"P_ID_RECEIPT", "LOCAL_PROOF_CERTIFICATE"}
                   for item in slot.required_proof_reference_source_kinds)
            or slot.required_proof_reference_source_kinds
                != tuple(sorted(set(slot.required_proof_reference_source_kinds)))
        ):
            issues.append("FINITE_RULE_V3_INPUT_PROOF_SOURCE_KINDS_INVALID")
        if not slot.required_effects and not slot.required_proof_reference_source_kinds:
            issues.append("FINITE_RULE_V3_INPUT_EFFECT_CONTRACT_REQUIRED")
        if (
            not isinstance(slot.required_structure_refs, tuple)
            or any(not _ref(item, "structure:") for item in slot.required_structure_refs)
            or slot.required_structure_refs != tuple(sorted(set(slot.required_structure_refs)))
        ):
            issues.append("FINITE_RULE_V3_INPUT_STRUCTURE_REFS_INVALID")
        if type(slot.optional) is not bool:
            issues.append("FINITE_RULE_V3_INPUT_OPTIONAL_FLAG_INVALID")
        slot_refs.append(slot.slot_ref)
    if slot_refs != sorted(set(slot_refs)) or len(slot_refs) != len(slots):
        issues.append("FINITE_RULE_V3_INPUT_SLOTS_NOT_CANONICAL")

    domains = document.domains
    domain_map: dict[str, tuple[Any, ...]] = {}
    if not isinstance(domains, tuple) or not domains:
        issues.append("FINITE_RULE_V3_DOMAINS_REQUIRED")
        domains = ()
    elif len(domains) > max_fields:
        issues.append("FINITE_RULE_V3_FIELD_BUDGET_EXCEEDED")
        domains = domains[:max_fields]
    assignments = 1
    domain_names: list[str] = []
    for item in domains:
        if not isinstance(item, tuple) or len(item) != 2:
            issues.append("FINITE_RULE_V3_DOMAIN_SHAPE_INVALID")
            continue
        field, values = item
        if not _ref(field) or not isinstance(values, tuple) or not values:
            issues.append("FINITE_RULE_V3_DOMAIN_EMPTY_OR_INVALID")
            continue
        if any(not _scalar(value) for value in values):
            issues.append("FINITE_RULE_V3_DOMAIN_VALUE_INVALID")
            continue
        if len({type(value) for value in values}) != 1 or len(set(values)) != len(values):
            issues.append("FINITE_RULE_V3_DOMAIN_VALUES_NOT_HOMOGENEOUS_UNIQUE")
        domain_map[field] = values
        domain_names.append(field)
        assignments *= len(values)
        if type(max_assignments) is int and assignments > max_assignments:
            issues.append("FINITE_RULE_V3_ASSIGNMENT_BUDGET_EXCEEDED")
            break
    if domain_names != sorted(set(domain_names)) or len(domain_map) != len(domain_names):
        issues.append("FINITE_RULE_V3_DOMAINS_NOT_CANONICAL")

    binding = document.structure_ref_binding
    if not isinstance(binding, Mapping):
        issues.append("FINITE_RULE_V3_STRUCTURE_BINDING_INVALID")
    elif binding.get("op") == "const":
        if set(binding) != {"op", "value"} or not _ref(binding.get("value"), "structure:"):
            issues.append("FINITE_RULE_V3_STRUCTURE_CONSTANT_INVALID")
    elif binding.get("op") == "input":
        if set(binding) != {"op", "slot_ref", "path"} or binding.get("slot_ref") not in slot_refs or binding.get("path") != "structure_ref":
            issues.append("FINITE_RULE_V3_STRUCTURE_INPUT_BINDING_INVALID")
    else:
        issues.append("FINITE_RULE_V3_STRUCTURE_BINDING_UNSUPPORTED")

    output_bindings = document.output_bindings
    output_fields: list[str] = []
    if not isinstance(output_bindings, tuple) or not output_bindings:
        issues.append("FINITE_RULE_V3_OUTPUT_BINDINGS_REQUIRED")
        output_bindings = ()
    elif len(output_bindings) > max_fields:
        issues.append("FINITE_RULE_V3_FIELD_BUDGET_EXCEEDED")
        output_bindings = output_bindings[:max_fields]
    for item in output_bindings:
        if not isinstance(item, FiniteRuleOutputBindingV3):
            issues.append("FINITE_RULE_V3_OUTPUT_BINDING_TYPE_INVALID")
            continue
        if not _ref(item.field) or item.value_type not in {"string", "string_list", "boolean", "integer", "number", "json"}:
            issues.append("FINITE_RULE_V3_OUTPUT_FIELD_OR_TYPE_INVALID")
        if isinstance(item.field, str):
            output_fields.append(item.field)
        if not _validate_finite_rule_v3_source(item.source, slots=set(slot_refs), value_type=item.value_type):
            issues.append("FINITE_RULE_V3_OUTPUT_SOURCE_INVALID")
    if output_fields != sorted(set(output_fields)) or len(output_fields) != len(output_bindings) or not set(domain_map).issubset(set(output_fields)):
        issues.append("FINITE_RULE_V3_OUTPUT_FIELDS_NOT_CANONICAL_OR_DOMAIN_INCOMPLETE")
    try:
        _validate_expr(document.condition, domain_map)
    except ValueError as exc:
        issues.append(
            "FINITE_RULE_V3_CONDITION_OPERATOR_UNSUPPORTED"
            if str(exc) == "RULE_EXPRESSION_OPERATOR_UNSUPPORTED"
            else "FINITE_RULE_V3_CONDITION_INVALID"
        )
    except (TypeError, KeyError):
        issues.append("FINITE_RULE_V3_CONDITION_INVALID")
    return tuple(sorted(set(issues)))


def _resolve_finite_rule_v3_source(source: Mapping[str, Any], inputs: Mapping[str, Mapping[str, Any]],
                                  slots: tuple[FiniteRuleInputSlotV3, ...]) -> Any:
    op = source["op"]
    if op == "const":
        return source["value"]
    if op == "input":
        output = inputs[source["slot_ref"]]
        path = source["path"]
        if path == "structure_ref":
            return output["structure_ref"]
        if path == "effect":
            return output["effect"]
        return output["assignment"][path.removeprefix("assignment.")]
    if op == "union":
        values: list[str] = []
        for slot in slots:
            if slot.slot_ref not in inputs:
                continue
            # Typed proof leaves that are not proof-reference aggregates
            # (for example a P_ID counterfactual-denial node) contribute no
            # nested member refs. A present field remains strictly validated.
            member_refs = inputs[slot.slot_ref]["assignment"].get("member_proof_refs", ())
            if not isinstance(member_refs, (tuple, list)) or any(
                not isinstance(item, str) or not item.startswith("proof:") for item in member_refs
            ):
                raise ValueError("FINITE_RULE_V3_MEMBER_PROOF_REFS_INVALID")
            values.extend(member_refs)
        return sorted(set(values))
    if op == "digest":
        return digest(_resolve_finite_rule_v3_source(source["source"], inputs, slots))
    raise ValueError("FINITE_RULE_V3_OUTPUT_SOURCE_UNSUPPORTED")


def evaluate_finite_rule_v3(document: FiniteRuleExpressionV3, inputs: Mapping[str, Mapping[str, Any]],
                            *, max_assignments: int = 10_000,
                            max_input_slots: int = 128) -> FiniteRuleV2Evaluation:
    issues = validate_finite_rule_v3(
        document, max_assignments=max_assignments, max_input_slots=max_input_slots,
    )
    if issues:
        unsupported = {"FINITE_RULE_V3_SCHEMA_UNSUPPORTED", "FINITE_RULE_V3_STRUCTURE_BINDING_UNSUPPORTED",
                       "FINITE_RULE_V3_OUTPUT_SOURCE_INVALID", "FINITE_RULE_V3_CONDITION_OPERATOR_UNSUPPORTED"}
        if any(issue in unsupported or "BUDGET_EXCEEDED" in issue for issue in issues):
            return FiniteRuleV2Evaluation(CheckStatus.UNKNOWN, errors=issues)
        return FiniteRuleV2Evaluation(CheckStatus.FAIL, errors=issues)
    allowed_slot_refs = {slot.slot_ref for slot in document.input_slots}
    required_slot_refs = {
        slot.slot_ref for slot in document.input_slots if not slot.optional
    }
    if (
        not isinstance(inputs, Mapping)
        or not required_slot_refs.issubset(set(inputs))
        or not set(inputs).issubset(allowed_slot_refs)
    ):
        return FiniteRuleV2Evaluation(CheckStatus.FAIL, errors=("FINITE_RULE_V3_INPUT_SLOT_SET_MISMATCH",))
    normalized: dict[str, Mapping[str, Any]] = {}
    for slot in document.input_slots:
        if slot.slot_ref not in inputs:
            continue
        output = inputs.get(slot.slot_ref)
        if (not isinstance(output, Mapping) or set(output) != {"structure_ref", "assignment", "effect"}
            or not _ref(output.get("structure_ref"), "structure:")
            or not isinstance(output.get("assignment"), Mapping)
            or not isinstance(output.get("effect"), str)):
            return FiniteRuleV2Evaluation(CheckStatus.FAIL, errors=("FINITE_RULE_V3_PREDECESSOR_OUTPUT_INVALID",))
        assignment = output["assignment"]
        effect_ok = output["effect"] in slot.required_effects
        proof_ref, source_kind = assignment.get("proof_ref"), assignment.get("source_kind")
        if (not effect_ok and source_kind in slot.required_proof_reference_source_kinds
            and isinstance(proof_ref, str) and proof_ref.startswith("proof:")
            and output["effect"] == "ECOLOGICAL_PROOF_REFERENCE:" + proof_ref + ":PROVEN"):
            effect_ok = True
        if not effect_ok:
            return FiniteRuleV2Evaluation(CheckStatus.FAIL, errors=("FINITE_RULE_V3_PREDECESSOR_EFFECT_MISMATCH",))
        if slot.required_structure_refs and output["structure_ref"] not in slot.required_structure_refs:
            return FiniteRuleV2Evaluation(CheckStatus.FAIL, errors=("FINITE_RULE_V3_PREDECESSOR_STRUCTURE_MISMATCH",))
        normalized[slot.slot_ref] = output
    try:
        binding = document.structure_ref_binding
        structure_ref = binding["value"] if binding["op"] == "const" else normalized[binding["slot_ref"]]["structure_ref"]
        assignment = {
            item.field: _resolve_finite_rule_v3_source(item.source, normalized, document.input_slots)
            for item in document.output_bindings
        }
        domain_map = dict(document.domains)
        if not set(domain_map).issubset(set(assignment)):
            raise ValueError("FINITE_RULE_V3_OUTPUT_DOMAIN_FIELDS_MISSING")
        for item in document.output_bindings:
            if not _finite_rule_v3_value_matches(assignment[item.field], item.value_type):
                return FiniteRuleV2Evaluation(CheckStatus.FAIL, errors=("FINITE_RULE_V3_OUTPUT_VALUE_TYPE_INVALID",))
        condition_assignment = {field: assignment[field] for field in domain_map}
        for field, values in document.domains:
            if type(condition_assignment[field]) is not type(values[0]) or condition_assignment[field] not in values:
                return FiniteRuleV2Evaluation(CheckStatus.FAIL, errors=("FINITE_RULE_V3_CONDITION_VALUE_OUT_OF_DOMAIN",))
        if not _evaluate(document.condition, condition_assignment):
            return FiniteRuleV2Evaluation(CheckStatus.FAIL, errors=("FINITE_RULE_V3_CONDITION_FALSE",))
        output = {"structure_ref": structure_ref, "assignment": assignment, "effect": document.effect}
        return FiniteRuleV2Evaluation(CheckStatus.PASS, output, digest(_json_value(output)))
    except (KeyError, TypeError, ValueError, OverflowError):
        return FiniteRuleV2Evaluation(CheckStatus.FAIL, errors=("FINITE_RULE_V3_BINDING_CONTRADICTION",))
