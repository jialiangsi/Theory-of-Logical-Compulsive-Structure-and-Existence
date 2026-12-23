"""Typed postcondition witnesses and candidate-only external readback contracts.

The witness proves a property of a proposed immutable StructureSnapshot. It is
not evidence that an external side effect has occurred. A ReadbackContract
records the later independent provider/verifier obligation; this module never
executes a provider or grants authorization.
"""
from __future__ import annotations

from dataclasses import asdict
from enum import Enum
from typing import Any, Mapping

from .eag_ps import digest
from .model import Nmind, PostconditionWitness, ReadbackContract, StructureSnapshot


def structure_snapshot_digest(snapshot: StructureSnapshot) -> str:
    if not isinstance(snapshot, StructureSnapshot):
        raise ValueError("OPERATION_POSTCONDITION_OUTPUT_TYPE_INVALID")
    return digest(asdict(snapshot))


def _witness_body(witness: PostconditionWitness) -> dict[str, Any]:
    body = {
        "condition_ref": witness.condition_ref,
        "output_structure_ref": witness.output_structure_ref,
        "scope_id": witness.scope_id,
        "attribute_path": witness.attribute_path,
        "expected_value": witness.expected_value,
        "output_digest": witness.output_digest,
        "evidence_refs": witness.evidence_refs,
        "rule_snapshot_ref": witness.rule_snapshot_ref,
        "rule_snapshot_digest": witness.rule_snapshot_digest,
        "checker_ref": witness.checker_ref,
        "checker_version": witness.checker_version,
    }
    # Preserve pre-operator EQ witness digests; non-default operators are explicit.
    if witness.comparison_operator != "EQ":
        body["comparison_operator"] = witness.comparison_operator
    return body


def build_postcondition_witness(
    *,
    condition_ref: str,
    output: StructureSnapshot,
    attribute_path: tuple[str, ...],
    expected_value: Any,
    evidence_refs: tuple[str, ...],
    rule_snapshot_ref: str,
    rule_snapshot_digest: str,
    checker_ref: str,
    checker_version: str,
    comparison_operator: str = "EQ",
) -> PostconditionWitness:
    if comparison_operator not in {"EQ", "NE", "LT", "LE", "GT", "GE"}:
        raise ValueError("OPERATION_POSTCONDITION_COMPARISON_OPERATOR_UNSUPPORTED")
    witness = PostconditionWitness(
        condition_ref, output.ref.structure_id, output.ref.scope_id,
        attribute_path, expected_value, structure_snapshot_digest(output),
        tuple(sorted(set(evidence_refs))), rule_snapshot_ref,
        rule_snapshot_digest, checker_ref, checker_version, "", comparison_operator,
    )
    return PostconditionWitness(
        **{**_witness_body(witness), "witness_digest": digest(_witness_body(witness))}
    )


def _read_output_value(output: StructureSnapshot, path: tuple[str, ...]) -> Any:
    if not isinstance(path, tuple) or not path or len(path) > 8:
        raise ValueError("OPERATION_POSTCONDITION_ATTRIBUTE_PATH_INVALID")
    if path[0] == "attributes":
        value: Any = output.attributes
        parts = path[1:]
        if not parts:
            raise ValueError("OPERATION_POSTCONDITION_ATTRIBUTE_PATH_INVALID")
        for part in parts:
            if not isinstance(value, Mapping) or part not in value:
                raise ValueError("OPERATION_POSTCONDITION_ATTRIBUTE_MISSING")
            value = value[part]
        return value
    if path == ("identity_state",):
        value = output.identity_state
        return value.value if isinstance(value, Enum) else value
    if path[0] == "ref" and len(path) == 2 and path[1] in {
        "structure_id", "structure_type", "scope_id", "version", "identity_contract_ref",
    }:
        value = getattr(output.ref, path[1])
        return value.value if isinstance(value, Enum) else value
    raise ValueError("OPERATION_POSTCONDITION_ATTRIBUTE_PATH_UNSUPPORTED")


def verify_postcondition_witness(
    witness: PostconditionWitness,
    output: StructureSnapshot,
    *,
    scope_id: str,
) -> tuple[str, ...]:
    if not isinstance(witness, PostconditionWitness) or not isinstance(output, StructureSnapshot):
        return ("OPERATION_POSTCONDITION_WITNESS_TYPE_INVALID",)
    issues: list[str] = []
    required = (
        witness.condition_ref, witness.output_structure_ref, witness.scope_id,
        witness.rule_snapshot_ref, witness.checker_ref, witness.checker_version,
    )
    if any(not isinstance(value, str) or not value.strip() for value in required):
        issues.append("OPERATION_POSTCONDITION_WITNESS_REQUIRED_REFERENCE_MISSING")
    if witness.scope_id != scope_id or output.ref.scope_id != scope_id:
        issues.append("OPERATION_POSTCONDITION_WITNESS_SCOPE_MISMATCH")
    if witness.output_structure_ref != output.ref.structure_id:
        issues.append("OPERATION_POSTCONDITION_WITNESS_OUTPUT_MISMATCH")
    if witness.output_digest != structure_snapshot_digest(output):
        issues.append("OPERATION_POSTCONDITION_WITNESS_OUTPUT_DIGEST_MISMATCH")
    if (
        not isinstance(witness.evidence_refs, tuple)
        or witness.evidence_refs != tuple(sorted(set(witness.evidence_refs)))
        or not set(witness.evidence_refs).issubset(set(output.evidence_refs))
    ):
        issues.append("OPERATION_POSTCONDITION_WITNESS_EVIDENCE_BINDING_INVALID")
    if (
        not isinstance(witness.rule_snapshot_digest, str)
        or len(witness.rule_snapshot_digest) != 64
        or any(ch not in "0123456789abcdef" for ch in witness.rule_snapshot_digest)
    ):
        issues.append("OPERATION_POSTCONDITION_WITNESS_RULE_DIGEST_INVALID")
    if witness.witness_digest != digest(_witness_body(witness)):
        issues.append("OPERATION_POSTCONDITION_WITNESS_DIGEST_MISMATCH")
    if witness.comparison_operator not in {"EQ", "NE", "LT", "LE", "GT", "GE"}:
        issues.append("OPERATION_POSTCONDITION_WITNESS_OPERATOR_INVALID")
    try:
        actual = _read_output_value(output, witness.attribute_path)
        operator = witness.comparison_operator
        if operator == "EQ":
            satisfied = actual == witness.expected_value
        elif operator == "NE":
            satisfied = actual != witness.expected_value
        elif actual is None or witness.expected_value is None:
            satisfied = None
        elif operator == "LT":
            satisfied = actual < witness.expected_value
        elif operator == "LE":
            satisfied = actual <= witness.expected_value
        elif operator == "GT":
            satisfied = actual > witness.expected_value
        elif operator == "GE":
            satisfied = actual >= witness.expected_value
        else:
            satisfied = None
        if satisfied is None:
            issues.append("OPERATION_POSTCONDITION_WITNESS_VALUE_UNVERIFIABLE")
        elif not satisfied:
            issues.append("OPERATION_POSTCONDITION_WITNESS_VALUE_MISMATCH")
    except (TypeError, ValueError, KeyError, AttributeError):
        issues.append("OPERATION_POSTCONDITION_WITNESS_VALUE_UNVERIFIABLE")
    return tuple(sorted(set(issues)))


def _readback_body(contract: ReadbackContract) -> dict[str, Any]:
    return {
        "result_contract_ref": contract.result_contract_ref,
        "scope_id": contract.scope_id,
        "target_ref": contract.target_ref,
        "output_structure_refs": contract.output_structure_refs,
        "postcondition_refs": contract.postcondition_refs,
        "provider_ref": contract.provider_ref,
        "verifier_ref": contract.verifier_ref,
        "mode": contract.mode,
    }


def build_readback_contract(
    *,
    result_contract_ref: str,
    scope_id: str,
    target_ref: str,
    output_structure_refs: tuple[str, ...],
    postcondition_refs: tuple[str, ...],
    provider_ref: str,
    verifier_ref: str,
) -> ReadbackContract:
    draft = ReadbackContract(
        "", result_contract_ref, scope_id, target_ref,
        tuple(sorted(set(output_structure_refs))),
        tuple(sorted(set(postcondition_refs))),
        provider_ref, verifier_ref, "EXTERNAL_READBACK_REQUIRED", "",
    )
    contract_digest = digest(_readback_body(draft))
    return ReadbackContract(
        "readback-contract-sha256:" + contract_digest,
        draft.result_contract_ref, draft.scope_id, draft.target_ref,
        draft.output_structure_refs, draft.postcondition_refs,
        draft.provider_ref, draft.verifier_ref, draft.mode, contract_digest,
    )


def validate_readback_contract(
    contract: ReadbackContract,
    *,
    result_contract_ref: str,
    scope_id: str,
    target_ref: str,
    output_structure_refs: tuple[str, ...],
    postcondition_refs: tuple[str, ...],
) -> tuple[str, ...]:
    if not isinstance(contract, ReadbackContract):
        return ("OPERATION_READBACK_CONTRACT_REQUIRED",)
    issues: list[str] = []
    if (
        contract.result_contract_ref != result_contract_ref
        or contract.scope_id != scope_id
        or contract.target_ref != target_ref
    ):
        issues.append("OPERATION_READBACK_CONTRACT_SCOPE_OR_TARGET_MISMATCH")
    if contract.output_structure_refs != tuple(sorted(set(output_structure_refs))):
        issues.append("OPERATION_READBACK_CONTRACT_OUTPUT_BINDING_MISMATCH")
    if contract.postcondition_refs != tuple(sorted(set(postcondition_refs))):
        issues.append("OPERATION_READBACK_CONTRACT_POSTCONDITION_BINDING_MISMATCH")
    if (
        not contract.provider_ref.strip()
        or not contract.verifier_ref.strip()
        or contract.mode != "EXTERNAL_READBACK_REQUIRED"
    ):
        issues.append("OPERATION_READBACK_CONTRACT_TRUST_BOUNDARY_INVALID")
    expected_digest = digest(_readback_body(contract))
    if (
        contract.contract_digest != expected_digest
        or contract.contract_ref != "readback-contract-sha256:" + expected_digest
    ):
        issues.append("OPERATION_READBACK_CONTRACT_DIGEST_MISMATCH")
    return tuple(sorted(set(issues)))


def validate_nmind_postconditions(nmind: Nmind) -> tuple[str, ...]:
    """Primary-kernel validation of typed postcondition witnesses and readback contract."""
    if not isinstance(nmind, Nmind):
        return ("OPERATION_POSTCONDITION_NMIND_INVALID",)
    operation = nmind.operation
    target = nmind.target_contract
    witnesses = nmind.postcondition_witnesses
    contract = nmind.readback_contract
    required = tuple(operation.postcondition_ids)
    typed_required = nmind.postcondition_contract_required
    if type(typed_required) is not bool:
        return ("OPERATION_POSTCONDITION_REQUIREMENT_FLAG_INVALID",)
    if not typed_required and not witnesses and contract is None:
        return ()
    issues: list[str] = []
    if (
        not isinstance(witnesses, tuple)
        or any(not isinstance(item, PostconditionWitness) for item in witnesses)
    ):
        return ("OPERATION_POSTCONDITION_WITNESS_COLLECTION_INVALID",)
    condition_refs = tuple(item.condition_ref for item in witnesses)
    if (
        len(condition_refs) != len(set(condition_refs))
        or tuple(sorted(condition_refs)) != tuple(sorted(required))
    ):
        issues.append("OPERATION_POSTCONDITION_WITNESS_COVERAGE_INVALID")
    outputs = {item.ref.structure_id: item for item in nmind.candidate_outputs}
    for witness in witnesses:
        output = outputs.get(witness.output_structure_ref)
        if output is None:
            issues.append("OPERATION_POSTCONDITION_WITNESS_OUTPUT_MISSING")
        else:
            issues.extend(verify_postcondition_witness(
                witness, output, scope_id=operation.scope_id,
            ))
    if typed_required and not target.result_contract_ref:
        issues.append("OPERATION_READBACK_RESULT_CONTRACT_REFERENCE_REQUIRED")
    if typed_required:
        issues.extend(validate_readback_contract(
            contract,
            result_contract_ref=target.result_contract_ref,
            scope_id=operation.scope_id,
            target_ref=target.target_ref,
            output_structure_refs=tuple(item.ref.structure_id for item in nmind.candidate_outputs),
            postcondition_refs=required,
        ))
    elif contract is not None:
        issues.append("OPERATION_READBACK_RESULT_CONTRACT_REFERENCE_REQUIRED")
    return tuple(sorted(set(issues)))


def independently_validate_nmind_postconditions(nmind: Nmind) -> tuple[str, ...]:
    """Independent-checker implementation; intentionally recomputes the witness conditions."""
    if not isinstance(nmind, Nmind):
        return ("INDEPENDENT_POSTCONDITION_NMIND_INVALID",)
    op = nmind.operation
    target = nmind.target_contract
    witnesses = nmind.postcondition_witnesses
    contract = nmind.readback_contract
    required = tuple(op.postcondition_ids)
    typed_required = getattr(nmind, "postcondition_contract_required", False)
    if type(typed_required) is not bool:
        return ("INDEPENDENT_POSTCONDITION_REQUIREMENT_FLAG_INVALID",)
    if not typed_required and not witnesses and contract is None:
        return ()
    issues: set[str] = set()
    if not isinstance(witnesses, tuple):
        return ("INDEPENDENT_POSTCONDITION_WITNESS_COLLECTION_INVALID",)
    refs = [getattr(item, "condition_ref", None) for item in witnesses]
    if len(refs) != len(set(refs)) or sorted(refs) != sorted(required):
        issues.add("OPERATION_POSTCONDITION_WITNESS_COVERAGE_INVALID")
    outputs = {item.ref.structure_id: item for item in nmind.candidate_outputs}
    for witness in witnesses:
        output = outputs.get(getattr(witness, "output_structure_ref", ""))
        if output is None:
            issues.add("OPERATION_POSTCONDITION_WITNESS_OUTPUT_MISSING")
            continue
        if getattr(witness, "scope_id", None) != op.scope_id or output.ref.scope_id != op.scope_id:
            issues.add("OPERATION_POSTCONDITION_WITNESS_SCOPE_MISMATCH")
        if getattr(witness, "output_digest", None) != digest(asdict(output)):
            issues.add("OPERATION_POSTCONDITION_WITNESS_OUTPUT_DIGEST_MISMATCH")
        evidence_refs = getattr(witness, "evidence_refs", None)
        if (
            not isinstance(evidence_refs, tuple)
            or evidence_refs != tuple(sorted(set(evidence_refs)))
            or not set(evidence_refs).issubset(set(output.evidence_refs))
        ):
            issues.add("OPERATION_POSTCONDITION_WITNESS_EVIDENCE_BINDING_INVALID")
        if getattr(witness, "witness_digest", None) != digest(_witness_body(witness)):
            issues.add("OPERATION_POSTCONDITION_WITNESS_DIGEST_MISMATCH")
        path = getattr(witness, "attribute_path", None)
        try:
            if not isinstance(path, tuple) or not path:
                raise ValueError("invalid path")
            if path[0] == "attributes":
                value: Any = output.attributes
                for key in path[1:]:
                    if not isinstance(value, Mapping) or key not in value:
                        raise ValueError("missing attribute")
                    value = value[key]
            elif path == ("identity_state",):
                value = output.identity_state.value if isinstance(output.identity_state, Enum) else output.identity_state
            elif path[0] == "ref" and len(path) == 2 and path[1] in {
                "structure_id", "structure_type", "scope_id", "version", "identity_contract_ref",
            }:
                value = getattr(output.ref, path[1])
            else:
                raise ValueError("unsupported path")
            operator = getattr(witness, "comparison_operator", "EQ")
            if operator == "EQ":
                satisfied = value == witness.expected_value
            elif operator == "NE":
                satisfied = value != witness.expected_value
            elif operator in {"LT", "LE", "GT", "GE"}:
                if value is None or witness.expected_value is None:
                    satisfied = None
                else:
                    satisfied = {
                        "LT": lambda: value < witness.expected_value,
                        "LE": lambda: value <= witness.expected_value,
                        "GT": lambda: value > witness.expected_value,
                        "GE": lambda: value >= witness.expected_value,
                    }[operator]()
            else:
                satisfied = None
            if satisfied is None:
                issues.add("OPERATION_POSTCONDITION_WITNESS_VALUE_UNVERIFIABLE")
            elif not satisfied:
                issues.add("OPERATION_POSTCONDITION_WITNESS_VALUE_MISMATCH")
        except (TypeError, ValueError, KeyError, AttributeError):
            issues.add("OPERATION_POSTCONDITION_WITNESS_VALUE_UNVERIFIABLE")
    if typed_required and not target.result_contract_ref:
        issues.add("OPERATION_READBACK_RESULT_CONTRACT_REFERENCE_REQUIRED")
    if typed_required:
        issues.update(validate_readback_contract(
            contract,
            result_contract_ref=target.result_contract_ref,
            scope_id=op.scope_id,
            target_ref=target.target_ref,
            output_structure_refs=tuple(item.ref.structure_id for item in nmind.candidate_outputs),
            postcondition_refs=required,
        ))
    elif contract is not None:
        issues.add("OPERATION_READBACK_RESULT_CONTRACT_REFERENCE_REQUIRED")
    return tuple(sorted(issues))
