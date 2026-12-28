"""Runtime LCSE-SIR/0.2.0: full-operation IR with explicit anchor, scope and provenance."""
from __future__ import annotations

from collections.abc import Mapping as ABCMapping
from dataclasses import MISSING, asdict, dataclass, fields, is_dataclass
from enum import Enum
import math
import types
from typing import Any, Mapping, Union, get_args, get_origin, get_type_hints

from .checker import IndependentStructuralChecker
from .dsl import DSL_VERSION, SEMANTIC_VERSION, canonical_hash, typecheck
from .eag_ps import digest
from .evidence import EvidenceGraph
from .kernel import validate_nmind, validate_think_graph
from .model import (
    CheckStatus, Event, FourValue, IdentityState, MetaLogicContext, Nmind,
    OperationCategory, ProtocolMode, RelationAssertion, SideEffectClass, StructureDynamics, StructureSnapshot,
    ThinkGraph, TemporalBinding,
)
from .sir import ConstraintKind, SIRBackendRequirement, SIRConstraint, SIRProofObligation, SIRReadbackContract
from .relation_semantics import (
    EcologicalEnvironmentParameterBoundaryV1,
    EcologicalRelationConstraint, EcologicalRelationKind,
    EcologicalRelationConstraintElementProofInput,
    EcologicalRelationPreconditionStatus, EcologicalRelationProofInputs,
    RelationResolution,
    resolve_ecological_relation_preconditions, resolve_relation_contract,
)
from .proof_target_contract import ProofTargetContract


SIR_V2_VERSION = "LCSE-SIR/0.2.0"


class AbstractionLayer(str, Enum):
    INTENT = "INTENT"
    COGNITION = "COGNITION"
    SCHEDULING = "SCHEDULING"
    COMPUTE_PRIMITIVE = "COMPUTE_PRIMITIVE"
    HARDWARE_PRIMITIVE = "HARDWARE_PRIMITIVE"


class StructuralPrecision(str, Enum):
    EXISTENCE = "EXISTENCE"
    FUNCTIONAL = "FUNCTIONAL"
    FULL_ATTRIBUTE = "FULL_ATTRIBUTE"


class ComputationPrecision(str, Enum):
    DEFAULT_BASIC = "DEFAULT_BASIC"
    MAX_PRECISION = "MAX_PRECISION"
    EFFICIENCY_PRIORITY = "EFFICIENCY_PRIORITY"
    NUMERIC_PRECISION = "NUMERIC_PRECISION"


@dataclass(frozen=True)
class SIRAnchor:
    anchor_id: str
    reference_ref: str
    scope_id: str
    version: int
    precision: StructuralPrecision
    positive_evidence_refs: tuple[str, ...]
    negative_evidence_refs: tuple[str, ...]
    unknown_evidence_refs: tuple[str, ...]
    conflict_evidence_refs: tuple[str, ...]
    context_ref: str
    status: FourValue


@dataclass(frozen=True)
class SIRAtomAST:
    atom_id: str
    constraint_id: str
    ast: Mapping[str, Any]
    ast_hash: str
    schema_ref: str
    schema_hash: str
    semantic_version: str


@dataclass(frozen=True)
class SIRSourceMapEntry:
    map_id: str
    target_ref: str
    source_ref: str
    start_page: int
    end_page: int
    content_hash: str


@dataclass(frozen=True)
class SIRModuleV2:
    sir_id: str
    sir_version: str
    semantic_version: str
    scope_id: str
    abstraction_layer: AbstractionLayer
    precision: StructuralPrecision
    computation_precision: ComputationPrecision
    anchor: SIRAnchor
    identity_constraint_refs: tuple[str, ...]
    task_constraint_refs: tuple[str, ...]
    environment_constraint_refs: tuple[str, ...]
    atom_asts: tuple[SIRAtomAST, ...]
    source_map: tuple[SIRSourceMapEntry, ...]
    evidence_graph_ref: str
    target_structure_ref: str
    target_structure_version: int
    identity_contract_ref: str
    structures: tuple[StructureSnapshot, ...]
    relations: tuple[RelationAssertion, ...]
    constraints: tuple[SIRConstraint, ...]
    think_graph: ThinkGraph
    events: tuple[Event, ...]
    evidence_snapshot_ref: str
    evidence_snapshot_digest: str
    execution_plan_digest: str
    plan_context_digest: str
    operation_snapshot_digest: str
    proof_obligations: tuple[SIRProofObligation, ...]
    backend_requirements: tuple[SIRBackendRequirement, ...]
    readback_contracts: tuple[SIRReadbackContract, ...]
    source_refs: tuple[str, ...]
    postcondition_constraint_refs: tuple[str, ...] = ()
    application_closure_digest: str = ""


@dataclass(frozen=True)
class SIRValidationV2:
    valid: bool
    admissible: bool
    issues: tuple[str, ...]
    unresolved: tuple[str, ...]
    sir_hash: str
    execution_plan_digest: str = ""
    ecological_relation_constraints: tuple[EcologicalRelationConstraint, ...] = ()


def sir_v2_payload(sir: SIRModuleV2) -> dict[str, Any]:
    payload = asdict(sir)
    if not payload.get("application_closure_digest"):
        payload.pop("application_closure_digest", None)
    # Omit the default EQ operator from canonical payloads so pre-extension
    # SIR/0.2 hashes remain stable; non-EQ semantics are hash-bound explicitly.
    for node in payload.get("think_graph", {}).get("nodes", ()):
        for witness in node.get("postcondition_witnesses", ()):
            if witness.get("comparison_operator", "EQ") == "EQ":
                witness.pop("comparison_operator", None)
    payload["structures"] = sorted(payload["structures"],
        key=lambda x: (x["ref"]["structure_id"], x["ref"]["version"]))
    payload["relations"] = sorted(payload["relations"], key=lambda x: x["relation_id"])
    payload["constraints"] = sorted(payload["constraints"], key=lambda x: x["constraint_id"])
    payload["events"] = sorted(payload["events"], key=lambda x: x["event_id"])
    payload["proof_obligations"] = sorted(payload["proof_obligations"], key=lambda x: x["obligation_id"])
    payload["backend_requirements"] = sorted(payload["backend_requirements"],
        key=lambda x: (x["backend_family"], tuple(x["supported_operation_refs"])))
    payload["readback_contracts"] = sorted(payload["readback_contracts"], key=lambda x: x["contract_id"])
    payload["atom_asts"] = sorted(payload["atom_asts"], key=lambda x: x["atom_id"])
    payload["source_map"] = sorted(payload["source_map"], key=lambda x: x["map_id"])
    payload["source_refs"] = sorted(payload["source_refs"])
    payload["postcondition_constraint_refs"] = sorted(payload["postcondition_constraint_refs"])
    payload["think_graph"]["nodes"] = sorted(payload["think_graph"]["nodes"], key=lambda x: x["nmind_id"])
    payload["think_graph"]["edges"] = sorted(payload["think_graph"]["edges"])
    return payload


def sir_v2_hash(sir: SIRModuleV2) -> str:
    return digest(sir_v2_payload(sir))


def _decode_typed_value(value: Any, annotation: Any) -> Any:
    """Strictly reconstruct JSON-compatible typed dataclasses without coercion."""
    if annotation is Any:
        return value
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin in (Union, types.UnionType):
        failures = []
        for option in args:
            if option is type(None) and value is None:
                return None
            try:
                return _decode_typed_value(value, option)
            except (TypeError, ValueError):
                failures.append(option)
        raise ValueError("SIR_V2_DECODE_UNION_MISMATCH")
    if origin is tuple:
        if not isinstance(value, (list, tuple)):
            raise ValueError("SIR_V2_DECODE_TUPLE_REQUIRED")
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(_decode_typed_value(item, args[0]) for item in value)
        if len(value) != len(args):
            raise ValueError("SIR_V2_DECODE_TUPLE_ARITY_MISMATCH")
        return tuple(_decode_typed_value(item, item_type) for item, item_type in zip(value, args))
    if origin in (dict, Mapping, ABCMapping):
        if not isinstance(value, Mapping):
            raise ValueError("SIR_V2_DECODE_MAPPING_REQUIRED")
        key_type, value_type = args if len(args) == 2 else (Any, Any)
        return {
            _decode_typed_value(key, key_type): _decode_typed_value(item, value_type)
            for key, item in value.items()
        }
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        try:
            return annotation(value)
        except (TypeError, ValueError):
            raise ValueError("SIR_V2_DECODE_ENUM_INVALID") from None
    if isinstance(annotation, type) and is_dataclass(annotation):
        if not isinstance(value, Mapping):
            raise ValueError("SIR_V2_DECODE_DATACLASS_MAPPING_REQUIRED")
        declared_fields = {field.name: field for field in fields(annotation)}
        if not set(value).issubset(set(declared_fields)):
            raise ValueError("SIR_V2_DECODE_DATACLASS_FIELDS_MISMATCH")
        missing_required = {
            name for name, field in declared_fields.items()
            if name not in value and field.default is MISSING and field.default_factory is MISSING
        }
        if missing_required:
            raise ValueError("SIR_V2_DECODE_DATACLASS_FIELDS_MISMATCH")
        hints = get_type_hints(annotation)
        decoded = {}
        for name, field in declared_fields.items():
            if name in value:
                decoded[name] = _decode_typed_value(value[name], hints[name])
            elif field.default is not MISSING:
                decoded[name] = field.default
            elif field.default_factory is not MISSING:
                decoded[name] = field.default_factory()
        try:
            return annotation(**decoded)
        except (TypeError, ValueError):
            raise ValueError("SIR_V2_DECODE_DATACLASS_INVALID") from None
    if annotation is bool:
        if type(value) is not bool:
            raise ValueError("SIR_V2_DECODE_BOOL_INVALID")
        return value
    if annotation is int:
        if type(value) is not int:
            raise ValueError("SIR_V2_DECODE_INT_INVALID")
        return value
    if annotation is float:
        if type(value) not in (int, float):
            raise ValueError("SIR_V2_DECODE_FLOAT_INVALID")
        result = float(value)
        if not math.isfinite(result):
            raise ValueError("SIR_V2_DECODE_FLOAT_NONFINITE")
        return result
    if annotation is str:
        if not isinstance(value, str):
            raise ValueError("SIR_V2_DECODE_STRING_INVALID")
        return value
    if annotation is type(None):
        if value is not None:
            raise ValueError("SIR_V2_DECODE_NULL_INVALID")
        return None
    if isinstance(annotation, type) and not isinstance(value, annotation):
        raise ValueError("SIR_V2_DECODE_VALUE_TYPE_MISMATCH")
    return value


def sir_v2_from_mapping(payload: Mapping[str, Any]) -> SIRModuleV2:
    """Decode a persisted SIR/0.2 JSON object into its exact typed dataclass.

    This reconstructs types only; callers must still run validate_sir_v2 with
    the current trusted validation context before authorizing execution.
    """
    if not isinstance(payload, Mapping):
        raise ValueError("SIR_V2_PAYLOAD_MUST_BE_MAPPING")
    expected = {field.name for field in fields(SIRModuleV2)}
    if set(payload) != expected:
        raise ValueError("SIR_V2_PAYLOAD_FIELDS_MISMATCH")
    decoded = _decode_typed_value(payload, SIRModuleV2)
    if not isinstance(decoded, SIRModuleV2) or decoded.sir_version != SIR_V2_VERSION:
        raise ValueError("SIR_V2_PAYLOAD_VERSION_INVALID")
    return decoded


def _unique(values: tuple[str, ...], label: str, issues: list[str]) -> set[str]:
    if not isinstance(values, tuple):
        issues.append(label + "_MUST_BE_TUPLE")
        return set()
    if any(not isinstance(x, str) or not x.strip() for x in values):
        issues.append(label + "_INVALID_REFERENCE")
        return set()
    if len(set(values)) != len(values):
        issues.append(label + "_DUPLICATE_REFERENCE")
    return set(values)


def _status(status: CheckStatus, label: str, issues: list[str], unresolved: list[str]) -> None:
    if status is CheckStatus.PASS:
        return
    if status in {CheckStatus.UNKNOWN, CheckStatus.CONFLICT}:
        unresolved.append(label + ":" + status.value)
    else:
        issues.append(label + ":FAIL")


def _ecological_relation_inputs(
    relation: RelationAssertion, sir: SIRModuleV2,
) -> tuple[EcologicalRelationProofInputs | None, tuple[str, ...]]:
    if not isinstance(relation.parameters, Mapping):
        return None, ("SIR_V2_ECOLOGICAL_RELATION_PARAMETERS_INVALID",)
    parameters = relation.parameters
    supplied_snapshot = parameters.get("evidence_snapshot_digest")
    if supplied_snapshot is not None and supplied_snapshot != sir.evidence_snapshot_digest:
        return None, ("SIR_V2_ECOLOGICAL_RELATION_EVIDENCE_SNAPSHOT_MISMATCH",)
    tuple_fields = {
        "participant_p_id_proof_refs", "participant_independence_proof_refs",
        "target_independence_proof_refs",
        "relation_constraint_proof_refs", "transition_necessity_proof_refs",
        "target_identity_noninheritance_proof_refs", "mutual_necessity_proof_refs",
    }
    values: dict[str, Any] = {
        "kind": EcologicalRelationKind(relation.relation_type),
        "participant_refs": relation.source_structure_refs + relation.target_structure_refs,
        "participant_p_id_proof_refs": (),
        "participant_independence_proof_refs": (),
        "target_independence_proof_refs": (),
        "relation_constraint_proof_refs": (),
        "scope_digest": "",
        "evidence_snapshot_digest": sir.evidence_snapshot_digest,
        "domain_rule_snapshot_digest": "",
        "parameter_boundary_digest": "",
    }
    for name in tuple_fields:
        if name in parameters:
            value = parameters[name]
            if isinstance(value, list):
                value = tuple(value)
            values[name] = value
    if "relation_constraint_element_bindings" in parameters:
        raw_bindings = parameters["relation_constraint_element_bindings"]
        if not isinstance(raw_bindings, (tuple, list)):
            return None, ("SIR_V2_ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_INVALID",)
        parsed_bindings = []
        for item in raw_bindings:
            if isinstance(item, EcologicalRelationConstraintElementProofInput):
                parsed_bindings.append(item)
            elif isinstance(item, Mapping):
                try:
                    parsed_bindings.append(EcologicalRelationConstraintElementProofInput(**item))
                except (TypeError, ValueError):
                    return None, ("SIR_V2_ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_INVALID",)
            else:
                return None, ("SIR_V2_ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_INVALID",)
        values["relation_constraint_element_bindings"] = tuple(parsed_bindings)
    if "environment_parameter_boundary" in parameters:
        raw_boundary = parameters["environment_parameter_boundary"]
        if isinstance(raw_boundary, EcologicalEnvironmentParameterBoundaryV1):
            values["environment_parameter_boundary"] = raw_boundary
        elif isinstance(raw_boundary, Mapping):
            try:
                values["environment_parameter_boundary"] = EcologicalEnvironmentParameterBoundaryV1(
                    **dict(raw_boundary)
                )
            except (TypeError, ValueError):
                return None, ("SIR_V2_ECOLOGICAL_RELATION_ENVIRONMENT_PARAMETER_BOUNDARY_INVALID",)
        else:
            return None, ("SIR_V2_ECOLOGICAL_RELATION_ENVIRONMENT_PARAMETER_BOUNDARY_INVALID",)
    for name in (
        "scope_digest", "domain_rule_snapshot_digest", "parameter_boundary_digest",
        "environment_parameter_ref", "environment_parameter_proof_ref",
        "source_core_preservation_proof_ref",
        "source_non_alienation_proof_ref", "source_core_breakage_proof_ref",
        "source_categorical_alienation_proof_ref", "no_external_environment_proof_ref",
        "source_precedence_proof_ref", "target_dependency_proof_ref",
        "target_nonreverse_precedence_proof_ref", "source_unique_generation_proof_ref",
        "target_empirical_failure_nonfalsifies_source_proof_ref",
        "synchronous_generation_proof_ref", "synchronous_failure_proof_ref",
        "same_logic_layer_ref", "same_goal_ref", "same_boundary_ref",
    ):
        if name in parameters:
            values[name] = parameters[name]
    try:
        return EcologicalRelationProofInputs(**values), ()
    except (TypeError, ValueError):
        return None, ("SIR_V2_ECOLOGICAL_RELATION_INPUT_CONSTRUCTION_FAILED",)


def _validate_ecological_relation_assertion(
    relation: RelationAssertion,
    sir: SIRModuleV2,
    *,
    context: Mapping[str, Any],
) -> tuple[tuple[str, ...], tuple[str, ...], EcologicalRelationConstraint | None]:
    issues: list[str] = []
    unresolved: list[str] = []
    try:
        kind = EcologicalRelationKind(relation.relation_type)
    except (TypeError, ValueError):
        return (), ("SIR_V2_ECOLOGICAL_RELATION_KIND_UNSUPPORTED:" + relation.relation_id,), None
    inputs, input_issues = _ecological_relation_inputs(relation, sir)
    if input_issues or inputs is None:
        return tuple(input_issues), (), None
    preconditions = resolve_ecological_relation_preconditions(inputs)
    if preconditions.status is EcologicalRelationPreconditionStatus.INVALID:
        issues.extend(
            "SIR_V2_ECOLOGICAL_RELATION_PRECONDITION:" + relation.relation_id + ":" + issue
            for issue in preconditions.issues
        )
        return tuple(issues), (), None
    if preconditions.status is EcologicalRelationPreconditionStatus.RESERVED_NON_OPERATIONAL:
        return (), ("SIR_V2_ECOLOGICAL_RELATION_RESERVED:" + relation.relation_id,), None
    if preconditions.status is EcologicalRelationPreconditionStatus.UNRESOLVED:
        unresolved.extend(
            "SIR_V2_ECOLOGICAL_RELATION_PRECONDITION:" + relation.relation_id + ":" + issue
            for issue in preconditions.issues
        )
        return (), tuple(unresolved), None

    parameters = relation.parameters
    snapshot_bindings = (
        ("scope_digest", context.get("scope_basis_digest"), inputs.scope_digest),
        ("domain_rule_snapshot_digest", context.get("domain_rule_snapshot_digest"),
         inputs.domain_rule_snapshot_digest),
        ("parameter_boundary_digest", context.get("parameter_boundary_digest"),
         inputs.parameter_boundary_digest),
    )
    if any(not isinstance(expected, str) or not expected.strip()
           for _name, expected, _actual in snapshot_bindings):
        unresolved.append("SIR_V2_ECOLOGICAL_RELATION_SNAPSHOT_CONTEXT_REQUIRED:" + relation.relation_id)
        return (), tuple(unresolved), None
    for name, expected, actual in snapshot_bindings:
        if expected != actual:
            issues.append("SIR_V2_ECOLOGICAL_RELATION_SNAPSHOT_BINDING_MISMATCH:"
                          + relation.relation_id + ":" + name)
    if issues:
        return tuple(issues), (), None
    context_evidence_digest = context.get("evidence_snapshot_digest", sir.evidence_snapshot_digest)
    if context_evidence_digest != sir.evidence_snapshot_digest:
        issues.append("SIR_V2_ECOLOGICAL_RELATION_EVIDENCE_CONTEXT_MISMATCH:" + relation.relation_id)
        return tuple(issues), (), None
    contract_ref = parameters.get("proof_target_contract_ref")
    expected_structure_ref = parameters.get("expected_structure_ref")
    tenant_ref = context.get("tenant_ref")
    provider = context.get("proof_target_contract_provider")
    verifier = context.get("proof_target_contract_verifier")
    now = context.get("now")
    if not all((isinstance(contract_ref, str) and contract_ref.strip(),
                isinstance(expected_structure_ref, str) and expected_structure_ref.strip(),
                isinstance(tenant_ref, str) and tenant_ref.strip(),
                provider is not None, verifier is not None, now is not None)):
        unresolved.append("SIR_V2_ECOLOGICAL_RELATION_PROOF_TARGET_CONTEXT_REQUIRED:" + relation.relation_id)
        return (), tuple(unresolved), None
    if expected_structure_ref not in relation.target_structure_refs:
        issues.append("SIR_V2_ECOLOGICAL_RELATION_TARGET_STRUCTURE_BINDING_INVALID:" + relation.relation_id)
        return tuple(issues), (), None
    try:
        contract = provider.get(contract_ref)
    except Exception:
        contract = None
    if not isinstance(contract, ProofTargetContract):
        unresolved.append("SIR_V2_ECOLOGICAL_RELATION_PROOF_TARGET_NOT_FOUND:" + relation.relation_id)
        return (), tuple(unresolved), None
    if contract.validate():
        issues.append("SIR_V2_ECOLOGICAL_RELATION_PROOF_TARGET_INVALID:" + relation.relation_id)
        return tuple(issues), (), None
    try:
        verified = verifier.verify(contract, now=now)
    except Exception:
        verified = False
    if verified is not True:
        issues.append("SIR_V2_ECOLOGICAL_RELATION_PROOF_TARGET_SIGNATURE_INVALID:" + relation.relation_id)
        return tuple(issues), (), None
    expected_effect = "ECOLOGICAL_RELATION:" + kind.value + ":PROVEN"
    if (
        contract.tenant_ref != tenant_ref
        or contract.scope_id != sir.scope_id
        or contract.target_ref != relation.relation_id
        or contract.semantic_version != sir.semantic_version
        or contract.expected_structure_ref != expected_structure_ref
        or contract.expected_effect != expected_effect
        or contract.relation_constraint_assignment_digest != preconditions.proof_target_assignment_digest
        or contract.required_assumption_refs != preconditions.required_proof_refs
    ):
        issues.append("SIR_V2_ECOLOGICAL_RELATION_PROOF_TARGET_BINDING_MISMATCH:" + relation.relation_id)
        return tuple(issues), (), None
    unresolved.append("SIR_V2_ECOLOGICAL_RELATION_PROOF_REPLAY_REQUIRED:" + relation.relation_id)
    ecological_constraint = EcologicalRelationConstraint(
        constraint_ref="constraint:" + relation.relation_id,
        relation_ref=relation.relation_id,
        relation_kind=kind,
        participant_refs=inputs.participant_refs,
        relation_constraint_basis_digest=preconditions.relation_constraint_basis_digest,
        proof_target_assignment_digest=preconditions.proof_target_assignment_digest,
        proof_target_contract_ref=contract.contract_ref,
        proof_obligation_kinds=preconditions.proof_obligation_kinds,
        required_proof_refs=preconditions.required_proof_refs,
    )
    return (), tuple(unresolved), ecological_constraint


def validate_sir_v2(sir: SIRModuleV2, *, context: Mapping[str, Any]) -> SIRValidationV2:
    """Validate full SIR/0.2 structure; unresolved truth remains valid but non-admissible."""
    if not isinstance(sir, SIRModuleV2) or not isinstance(context, Mapping):
        return SIRValidationV2(False, False, ("SIR_V2_INPUT_TYPE_INVALID",), (), "")
    issues: list[str] = []
    unresolved: list[str] = []
    ecological_relation_constraints: list[EcologicalRelationConstraint] = []
    if sir.sir_version != SIR_V2_VERSION:
        issues.append("SIR_V2_VERSION_UNSUPPORTED")
    required = (sir.sir_id, sir.semantic_version, sir.scope_id, sir.evidence_graph_ref,
        sir.evidence_snapshot_ref, sir.evidence_snapshot_digest, sir.target_structure_ref, sir.identity_contract_ref)
    if any(not isinstance(x, str) or not x.strip() for x in required):
        issues.append("SIR_V2_REQUIRED_HEADER_FIELD_MISSING")
    if (not isinstance(sir.evidence_snapshot_digest,str) or len(sir.evidence_snapshot_digest)!=64
        or any(ch not in "0123456789abcdef" for ch in sir.evidence_snapshot_digest)):
        issues.append("SIR_V2_EVIDENCE_SNAPSHOT_DIGEST_INVALID")
    for name,value in (("execution_plan",sir.execution_plan_digest),
        ("plan_context",sir.plan_context_digest),("operation_snapshot",sir.operation_snapshot_digest),
        ("application_closure",sir.application_closure_digest)):
        if value and (not isinstance(value,str) or len(value)!=64 or any(ch not in "0123456789abcdef" for ch in value)):
            issues.append("SIR_V2_"+name.upper()+"_DIGEST_INVALID")
    if not isinstance(sir.abstraction_layer, AbstractionLayer):
        issues.append("SIR_V2_ABSTRACTION_LAYER_INVALID")
    if not isinstance(sir.anchor, SIRAnchor):
        return SIRValidationV2(False, False, ("SIR_V2_ANCHOR_TYPE_INVALID",), (), "")
    anchor = sir.anchor
    if not isinstance(sir.precision, StructuralPrecision) or not isinstance(anchor.precision, StructuralPrecision):
        issues.append("SIR_V2_PRECISION_INVALID")
    elif sir.precision is not anchor.precision:
        issues.append("SIR_V2_ANCHOR_PRECISION_MISMATCH")
    if not isinstance(sir.computation_precision, ComputationPrecision):
        issues.append("SIR_V2_COMPUTATION_PRECISION_INVALID")
    if not isinstance(anchor.status, FourValue):
        issues.append("SIR_V2_ANCHOR_STATUS_INVALID")
    if not all((anchor.anchor_id, anchor.reference_ref, anchor.scope_id, anchor.context_ref)):
        issues.append("SIR_V2_ANCHOR_REQUIRED_FIELDS_MISSING")
    if anchor.scope_id != sir.scope_id or anchor.reference_ref != sir.target_structure_ref:
        issues.append("SIR_V2_ANCHOR_SCOPE_OR_TARGET_MISMATCH")
    if type(anchor.version) is not int or anchor.version != sir.target_structure_version or anchor.version < 1:
        issues.append("SIR_V2_ANCHOR_VERSION_MISMATCH")
    for name, values in (
        ("ANCHOR_POSITIVE", anchor.positive_evidence_refs),
        ("ANCHOR_NEGATIVE", anchor.negative_evidence_refs),
        ("ANCHOR_UNKNOWN", anchor.unknown_evidence_refs),
        ("ANCHOR_CONFLICT", anchor.conflict_evidence_refs),
    ):
        _unique(values, name, issues)
    support = bool(anchor.positive_evidence_refs or anchor.conflict_evidence_refs)
    refute = bool(anchor.negative_evidence_refs or anchor.conflict_evidence_refs)
    if isinstance(anchor.status, FourValue) and anchor.status is not FourValue.from_bits(support, refute):
        issues.append("SIR_V2_ANCHOR_FOUR_VALUE_BUCKET_MISMATCH")
    if anchor.status is FourValue.UNKNOWN:
        unresolved.append("ANCHOR_STATUS_UNKNOWN")
    elif anchor.status is FourValue.CONFLICT:
        unresolved.append("ANCHOR_STATUS_CONFLICT")

    if type(sir.target_structure_version) is not int or sir.target_structure_version < 1:
        issues.append("SIR_V2_TARGET_VERSION_INVALID")
    if not isinstance(sir.structures, tuple) or not sir.structures:
        issues.append("SIR_V2_STRUCTURE_TABLE_REQUIRED")
        structures = ()
    else:
        structures = sir.structures
    structure_keys = []
    structure_ids = set()
    target = None
    for snapshot in structures:
        if not isinstance(snapshot, StructureSnapshot):
            issues.append("SIR_V2_STRUCTURE_RECORD_TYPE_INVALID")
            continue
        ref = snapshot.ref
        structure_keys.append((ref.structure_id, ref.version))
        structure_ids.add(ref.structure_id)
        if ref.scope_id != sir.scope_id:
            issues.append("SIR_V2_STRUCTURE_SCOPE_MISMATCH")
        if not all((ref.structure_id, ref.structure_type, ref.identity_contract_ref)):
            issues.append("SIR_V2_STRUCTURE_REFERENCE_INCOMPLETE")
        if not isinstance(ref.static_dynamic, StructureDynamics) or not isinstance(ref.temporal_type, TemporalBinding):
            issues.append("SIR_V2_STRUCTURE_AXES_INVALID")
        if snapshot.identity_state is IdentityState.UNKNOWN:
            unresolved.append("STRUCTURE_IDENTITY_UNKNOWN:" + ref.structure_id)
        elif not isinstance(snapshot.identity_state, IdentityState):
            issues.append("SIR_V2_IDENTITY_STATE_INVALID")
        if ref.temporal_type is TemporalBinding.TEMPORAL_BOUND and snapshot.identity_state is IdentityState.RESTORED_EQUIVALENT:
            issues.append("SIR_V2_TEMPORAL_STRUCTURE_IDENTITY_CANNOT_BE_RESTORED")
        if ref.structure_id == sir.target_structure_ref and ref.version == sir.target_structure_version:
            target = snapshot
    if len(structure_keys) != len(set(structure_keys)):
        issues.append("SIR_V2_DUPLICATE_STRUCTURE_SNAPSHOT")
    if target is None:
        issues.append("SIR_V2_TARGET_STRUCTURE_NOT_FOUND")
    elif target.ref.identity_contract_ref != sir.identity_contract_ref:
        issues.append("SIR_V2_TARGET_IDENTITY_CONTRACT_MISMATCH")

    if not isinstance(sir.constraints, tuple) or len(sir.constraints) < 2:
        issues.append("SIR_V2_CONSTRAINT_TABLE_REQUIRED")
    constraints = {}
    for item in sir.constraints if isinstance(sir.constraints, tuple) else ():
        if not isinstance(item, SIRConstraint) or not item.constraint_id or not isinstance(item.kind, ConstraintKind):
            issues.append("SIR_V2_CONSTRAINT_RECORD_INVALID")
            continue
        if item.constraint_id in constraints:
            issues.append("SIR_V2_DUPLICATE_CONSTRAINT_ID")
        constraints[item.constraint_id] = item
        if item.scope_id != sir.scope_id or item.semantic_version != sir.semantic_version:
            issues.append("SIR_V2_CONSTRAINT_SCOPE_OR_SEMANTIC_VERSION_MISMATCH")
    expected_by_kind = {
        "P_ID": {k for k, v in constraints.items() if v.kind.value == "P_ID"},
        "P_TASK": {k for k, v in constraints.items() if v.kind.value == "P_TASK"},
        "P_EXEC": {k for k, v in constraints.items() if v.kind.value == "P_EXEC"},
        "POSTCONDITION": {k for k, v in constraints.items() if v.kind.value == "POSTCONDITION"},
    }
    declared = {
        "P_ID": _unique(sir.identity_constraint_refs, "SIR_V2_IDENTITY_CONSTRAINT_REFS", issues),
        "P_TASK": _unique(sir.task_constraint_refs, "SIR_V2_TASK_CONSTRAINT_REFS", issues),
        "P_EXEC": _unique(sir.environment_constraint_refs, "SIR_V2_ENVIRONMENT_CONSTRAINT_REFS", issues),
        "POSTCONDITION": _unique(
            sir.postcondition_constraint_refs, "SIR_V2_POSTCONDITION_CONSTRAINT_REFS", issues,
        ),
    }
    for kind in expected_by_kind:
        if declared[kind] != expected_by_kind[kind]:
            issues.append("SIR_V2_" + kind + "_CONSTRAINT_INDEX_MISMATCH")

    schema_registry = context.get("schema_registry", {})
    if not isinstance(schema_registry, Mapping):
        issues.append("SIR_V2_SCHEMA_REGISTRY_INVALID")
        schema_registry = {}
    if not isinstance(sir.atom_asts, tuple) or not sir.atom_asts:
        issues.append("SIR_V2_ATOM_AST_TABLE_REQUIRED")
    atom_ids, atom_constraints = set(), set()
    for atom in sir.atom_asts if isinstance(sir.atom_asts, tuple) else ():
        if not isinstance(atom, SIRAtomAST):
            issues.append("SIR_V2_ATOM_AST_TYPE_INVALID")
            continue
        if atom.atom_id in atom_ids or atom.constraint_id in atom_constraints:
            issues.append("SIR_V2_ATOM_AST_DUPLICATE_ID")
        atom_ids.add(atom.atom_id); atom_constraints.add(atom.constraint_id)
        constraint = constraints.get(atom.constraint_id)
        if constraint is None:
            issues.append("SIR_V2_ATOM_CONSTRAINT_NOT_FOUND")
            continue
        try:
            ast_hash = canonical_hash(atom.ast)
        except Exception:
            ast_hash = ""
        if not ast_hash or atom.ast_hash != ast_hash:
            issues.append("SIR_V2_ATOM_AST_HASH_MISMATCH")
        schema = schema_registry.get(atom.schema_ref)
        if not isinstance(schema, Mapping):
            issues.append("SIR_V2_SCHEMA_SNAPSHOT_NOT_RESOLVED")
            continue
        if canonical_hash(schema) != atom.schema_hash:
            issues.append("SIR_V2_SCHEMA_HASH_MISMATCH")
        if (constraint.formal_expression_ast != atom.ast or constraint.formal_expression_hash != atom.ast_hash
            or constraint.schema_ref != atom.schema_ref or constraint.schema_hash != atom.schema_hash
            or constraint.formal_semantic_version != atom.semantic_version):
            issues.append("SIR_V2_ATOM_CONSTRAINT_BINDING_MISMATCH")
        if atom.semantic_version != SEMANTIC_VERSION:
            issues.append("SIR_V2_DSL_SEMANTIC_VERSION_UNSUPPORTED")
        try:
            typecheck({"dsl_version": DSL_VERSION, "semantic_version": atom.semantic_version,
                "schema_ref": atom.schema_ref, "expr": atom.ast}, schema)
        except Exception:
            issues.append("SIR_V2_ATOM_DSL_TYPECHECK_FAILED")
    if atom_constraints != set(constraints):
        issues.append("SIR_V2_ATOM_CONSTRAINT_COVERAGE_INCOMPLETE")

    source_refs = _unique(sir.source_refs, "SIR_V2_SOURCE_REFS", issues)
    if not source_refs:
        issues.append("SIR_V2_SOURCE_REFS_REQUIRED")
    if not isinstance(sir.source_map, tuple) or not sir.source_map:
        issues.append("SIR_V2_SOURCE_MAP_REQUIRED")
    map_ids = set()
    for entry in sir.source_map if isinstance(sir.source_map, tuple) else ():
        if not isinstance(entry, SIRSourceMapEntry):
            issues.append("SIR_V2_SOURCE_MAP_ENTRY_INVALID")
            continue
        if entry.map_id in map_ids:
            issues.append("SIR_V2_SOURCE_MAP_DUPLICATE_ID")
        map_ids.add(entry.map_id)
        if (not entry.target_ref or entry.source_ref not in source_refs
            or type(entry.start_page) is not int or type(entry.end_page) is not int
            or entry.start_page < 1 or entry.end_page < entry.start_page
            or len(entry.content_hash) != 64
            or any(ch not in "0123456789abcdef" for ch in entry.content_hash)):
            issues.append("SIR_V2_SOURCE_MAP_ENTRY_INVALID")

    evidence_graph = context.get("evidence_graph")
    if not isinstance(evidence_graph, EvidenceGraph):
        issues.append("SIR_V2_TRUSTED_EVIDENCE_GRAPH_REQUIRED")
        evidence_graph = None
    if context.get("evidence_graph_ref") != sir.evidence_graph_ref:
        issues.append("SIR_V2_EVIDENCE_GRAPH_REFERENCE_MISMATCH")
    if context.get("evidence_snapshot_ref") != sir.evidence_snapshot_ref:
        issues.append("SIR_V2_EVIDENCE_SNAPSHOT_REFERENCE_MISMATCH")
    if evidence_graph is not None:
        expected_snapshot_digest = (
            evidence_graph.source_snapshot_digest or evidence_graph.snapshot_digest
        )
        if context.get("evidence_snapshot_digest") != expected_snapshot_digest:
            issues.append("SIR_V2_EVIDENCE_SNAPSHOT_DIGEST_MISMATCH")
        if sir.evidence_snapshot_digest != expected_snapshot_digest:
            issues.append("SIR_V2_MODULE_EVIDENCE_SNAPSHOT_DIGEST_MISMATCH")
    evidence_refs = set()
    for bucket in (anchor.positive_evidence_refs, anchor.negative_evidence_refs,
        anchor.unknown_evidence_refs, anchor.conflict_evidence_refs):
        if isinstance(bucket, tuple):
            evidence_refs.update(bucket)
    for snapshot in structures:
        if isinstance(snapshot, StructureSnapshot) and isinstance(snapshot.evidence_refs, tuple):
            evidence_refs.update(snapshot.evidence_refs)
    for constraint in constraints.values():
        if isinstance(constraint.evidence_refs, tuple):
            evidence_refs.update(constraint.evidence_refs)
    for relation in sir.relations if isinstance(sir.relations, tuple) else ():
        if isinstance(relation, RelationAssertion) and isinstance(relation.evidence_refs, tuple):
            evidence_refs.update(relation.evidence_refs)
    for event in sir.events if isinstance(sir.events, tuple) else ():
        if isinstance(event, Event) and isinstance(event.evidence_refs, tuple):
            evidence_refs.update(event.evidence_refs)
    if evidence_graph is not None:
        for ref in evidence_refs:
            if not evidence_graph.verify_record(ref, sir.scope_id, now=context.get("now")):
                issues.append("SIR_V2_EVIDENCE_ATTESTATION_INVALID:" + ref)

    if not isinstance(sir.relations, tuple) or not isinstance(sir.events, tuple):
        issues.append("SIR_V2_RELATION_OR_EVENT_COLLECTION_INVALID")
    valid_relation_ids = set()
    for relation in sir.relations if isinstance(sir.relations, tuple) else ():
        if not isinstance(relation, RelationAssertion) or not relation.relation_id:
            issues.append("SIR_V2_RELATION_INVALID")
            continue
        if relation.relation_id in valid_relation_ids:
            issues.append("SIR_V2_RELATION_DUPLICATE_ID")
        valid_relation_ids.add(relation.relation_id)
        if relation.scope_id != sir.scope_id:
            issues.append("SIR_V2_RELATION_SCOPE_MISMATCH")
        endpoints = set(relation.source_structure_refs) | set(relation.target_structure_refs)
        if not endpoints or not endpoints.issubset(structure_ids):
            issues.append("SIR_V2_RELATION_ENDPOINT_MISSING")
        try:
            ecological_kind = EcologicalRelationKind(relation.relation_type)
        except (TypeError, ValueError):
            ecological_kind = None
        if ecological_kind is not None:
            ecological_issues, ecological_unresolved, ecological_constraint = (
                _validate_ecological_relation_assertion(relation, sir, context=context)
            )
            issues.extend(ecological_issues)
            unresolved.extend(ecological_unresolved)
            if ecological_constraint is not None:
                ecological_relation_constraints.append(ecological_constraint)
            continue
        resolution = resolve_relation_contract(
            relation.relation_type,
            source_refs=relation.source_structure_refs,
            target_refs=relation.target_structure_refs,
            scope_id=sir.scope_id,
            assertion_scope_id=relation.scope_id,
            context=relation.parameters,
        )
        if resolution.status is RelationResolution.UNKNOWN_KIND:
            unresolved.append("SIR_V2_RELATION_KIND_UNREGISTERED:" + relation.relation_id)
        else:
            context_missing = tuple(
                issue for issue in resolution.issues
                if issue.startswith("RELATION_CONTEXT_REQUIRED:")
            )
            structural_issues = tuple(
                issue for issue in resolution.issues if issue not in context_missing
            )
            if structural_issues:
                issues.extend("SIR_V2_RELATION_CONTRACT:" + relation.relation_id + ":" + issue
                    for issue in structural_issues)
            if context_missing:
                unresolved.extend("SIR_V2_RELATION_CONTEXT:" + relation.relation_id + ":" + issue
                    for issue in context_missing)
            if resolution.status is RelationResolution.RESOLVED_SCHEMA_ONLY:
                unresolved.append("SIR_V2_RELATION_SEMANTICS_NOT_FORMALIZED:" + relation.relation_id)

    if not isinstance(sir.think_graph, ThinkGraph):
        issues.append("SIR_V2_THINK_GRAPH_INVALID")
        nodes = ()
    else:
        try:
            validate_think_graph(sir.think_graph)
        except Exception:
            issues.append("SIR_V2_THINK_GRAPH_INVALID")
            nodes = ()
        else:
            nodes = sir.think_graph.nodes
    independent = IndependentStructuralChecker()
    modes = set()
    for node in nodes:
        if not isinstance(node, Nmind):
            issues.append("SIR_V2_NMIND_NODE_INVALID")
            continue
        if isinstance(node.meta_logic.protocol_mode, ProtocolMode):
            modes.add(node.meta_logic.protocol_mode)
        else:
            issues.append("SIR_V2_PROTOCOL_MODE_INVALID:" + node.nmind_id)
        if not isinstance(node.operation.category, OperationCategory):
            issues.append("SIR_V2_OPERATION_CATEGORY_INVALID:" + node.nmind_id)
        if node.target_contract.scope_id != sir.scope_id:
            issues.append("SIR_V2_TARGET_CONTRACT_SCOPE_MISMATCH")
        locks = node.target_contract.lock_statuses
        required_locks = {"intent", "required_conditions", "method_path", "result_contract"}
        if (not node.target_contract.result_contract_ref or not isinstance(locks, Mapping)
            or set(locks) != required_locks
            or any(locks.get(k) not in {"LOCKED", "PASS"} for k in required_locks)):
            issues.append("SIR_V2_TARGET_FOUR_ELEMENT_LOCK_REQUIRED")
        for name, status in (("M1", node.meta_logic.m1_identity), ("M2", node.meta_logic.m2_noncontradiction)):
            _status(status, node.nmind_id + ":" + name, issues, unresolved)
        if node.meta_logic.protocol_mode is ProtocolMode.CLASSICAL_BIVALENT:
            _status(node.meta_logic.m3_excluded_middle, node.nmind_id + ":M3", issues, unresolved)
            if node.meta_logic.protocol_switch_anchored or node.meta_logic.protocol_switch_scope_ref:
                issues.append("SIR_V2_CLASSICAL_MODE_CANNOT_HAVE_SPECIAL_SWITCH")
        elif node.meta_logic.protocol_mode in {ProtocolMode.NON_JUDGMENTAL_SINGLE_STRUCTURE, ProtocolMode.PROBABILISTIC_SINGLE_STRUCTURE, ProtocolMode.PARADOX_SPECIAL}:
            if not node.meta_logic.protocol_switch_anchored or node.meta_logic.protocol_switch_scope_ref != sir.scope_id:
                issues.append("SIR_V2_SPECIAL_PROTOCOL_SWITCH_NOT_ANCHORED")
            if node.meta_logic.protocol_mode in {ProtocolMode.NON_JUDGMENTAL_SINGLE_STRUCTURE, ProtocolMode.PROBABILISTIC_SINGLE_STRUCTURE} and len(structure_ids) != 1:
                issues.append("SIR_V2_SINGLE_STRUCTURE_PROTOCOL_HAS_MULTIPLE_STRUCTURES")
            if node.meta_logic.protocol_mode is ProtocolMode.PARADOX_SPECIAL:
                if not anchor.conflict_evidence_refs or anchor.status is not FourValue.CONFLICT:
                    issues.append("SIR_V2_PARADOX_MODE_REQUIRES_CONFLICT_ANCHOR")
        else:
            issues.append("SIR_V2_PROTOCOL_MODE_INVALID")
        try:
            primary = validate_nmind(node)
            secondary = independent.verify(node)
        except Exception:
            issues.append("SIR_V2_NMIND_CHECKER_ERROR:" + node.nmind_id)
        else:
            if primary.verdict.value == "REJECTED" or secondary.verdict.value == "REJECTED":
                issues.append("SIR_V2_NMIND_REJECTED:" + node.nmind_id)
            elif primary.verdict.value != "ACCEPT_CANDIDATE" or secondary.verdict.value != "ACCEPT_CANDIDATE":
                unresolved.append("SIR_V2_NMIND_UNRESOLVED:" + node.nmind_id)
            if primary.verdict is not secondary.verdict:
                issues.append("SIR_V2_NMIND_CHECKER_DIVERGENCE:" + node.nmind_id)
    if len(modes) > 1:
        issues.append("SIR_V2_MIXED_PROTOCOL_MODES_IN_ONE_GRAPH")

    execution_plan_digest = ""
    operation_registry = context.get("operation_registry")
    plan_context_resolver = context.get("plan_context_resolver")
    if operation_registry is None or plan_context_resolver is None:
        unresolved.append("SIR_V2_TRUSTED_EXECUTION_PLAN_REQUIRED")
        if not (sir.execution_plan_digest==sir.plan_context_digest==sir.operation_snapshot_digest==""):
            issues.append("SIR_V2_UNVERIFIED_EXECUTION_PLAN_DIGESTS_PRESENT")
    else:
        try:
            from .thinkgraph import PlanStatus, ThinkGraphPlanner
            plan_result = ThinkGraphPlanner(operation_registry=operation_registry,
                context_resolver=plan_context_resolver, independent_checker=independent).plan(
                    sir.think_graph, now=context.get("now"))
        except Exception:
            unresolved.append("SIR_V2_EXECUTION_PLAN_RESOLUTION_FAILURE")
        else:
            if plan_result.status is PlanStatus.REJECTED:
                issues.extend(plan_result.issues)
            elif plan_result.status is PlanStatus.UNRESOLVED:
                unresolved.extend(plan_result.unresolved or ("SIR_V2_EXECUTION_PLAN_UNRESOLVED",))
            elif plan_result.plan is not None:
                execution_plan_digest = plan_result.plan.plan_digest
                operation_snapshot_digest = digest([list(x) for x in plan_result.plan.operation_snapshot_digests])
                if sir.execution_plan_digest != plan_result.plan.plan_digest:
                    issues.append("SIR_V2_EXECUTION_PLAN_DIGEST_MISMATCH")
                if sir.plan_context_digest != plan_result.plan.plan_context_digest:
                    issues.append("SIR_V2_PLAN_CONTEXT_DIGEST_MISMATCH")
                if sir.operation_snapshot_digest != operation_snapshot_digest:
                    issues.append("SIR_V2_OPERATION_SNAPSHOT_DIGEST_MISMATCH")
            else:
                unresolved.append("SIR_V2_EXECUTION_PLAN_MISSING")

    if not sir.proof_obligations or not sir.backend_requirements:
        issues.append("SIR_V2_PROOF_OR_BACKEND_REQUIREMENTS_REQUIRED")
    for obligation in sir.proof_obligations:
        if not isinstance(obligation, SIRProofObligation):
            issues.append("SIR_V2_PROOF_OBLIGATION_INVALID")
        elif obligation.scope_id != sir.scope_id:
            issues.append("SIR_V2_PROOF_OBLIGATION_SCOPE_MISMATCH")
        elif not isinstance(obligation.status, CheckStatus):
            issues.append("SIR_V2_PROOF_OBLIGATION_STATUS_INVALID")
        elif obligation.status is not CheckStatus.PASS:
            unresolved.append("PROOF_OBLIGATION:" + obligation.obligation_id + ":" + obligation.status.value)
    if any(not isinstance(x, SIRBackendRequirement) for x in sir.backend_requirements):
        issues.append("SIR_V2_BACKEND_REQUIREMENT_INVALID")
    if not isinstance(sir.readback_contracts, tuple) or any(
        not isinstance(x, SIRReadbackContract) for x in sir.readback_contracts
    ):
        issues.append("SIR_V2_READBACK_CONTRACT_INVALID")
        readback_contracts = ()
    else:
        readback_contracts = sir.readback_contracts
    if not readback_contracts:
        unresolved.append("SIR_V2_READBACK_CONTRACT_NOT_PROVIDED")
    readback_ids = set()
    readback_contract_ids = set()
    for readback in readback_contracts:
        if readback.contract_id in readback_contract_ids:
            issues.append("SIR_V2_READBACK_CONTRACT_DUPLICATE")
        readback_contract_ids.add(readback.contract_id)
        if (
            not all((readback.contract_id, readback.target_structure_ref,
                readback.observation_method_ref, readback.identity_contract_ref,
                readback.scope_id))
            or type(readback.expected_structure_version) is not int
            or readback.expected_structure_version < 1
            or not readback.postcondition_refs
            or len(readback.postcondition_refs) != len(set(readback.postcondition_refs))
        ):
            issues.append("SIR_V2_READBACK_CONTRACT_FIELDS_INVALID")
        if readback.scope_id != sir.scope_id or readback.target_structure_ref not in structure_ids:
            issues.append("SIR_V2_READBACK_SCOPE_OR_TARGET_MISMATCH")
        matches = [
            item for item in structures
            if item.ref.structure_id == readback.target_structure_ref
            and item.ref.version == readback.expected_structure_version
        ]
        if len(matches) != 1 or matches[0].ref.identity_contract_ref != readback.identity_contract_ref:
            issues.append("SIR_V2_READBACK_IDENTITY_OR_VERSION_MISMATCH")
        readback_ids.add((readback.target_structure_ref, readback.expected_structure_version))

    for node in sir.think_graph.nodes:
        requires_readback = (
            node.operation.footprint.side_effect_class is not SideEffectClass.PURE
            or any(
                requirement.requires_readback
                and node.operation.operation_id in requirement.supported_operation_refs
                for requirement in sir.backend_requirements
                if isinstance(requirement, SIRBackendRequirement)
            )
        )
        if (
            requires_readback
            and node.target_contract.result_contract_ref
            and not getattr(node, "postcondition_contract_required", False)
        ):
            issues.append("SIR_V2_TYPED_POSTCONDITION_REQUIRED")
        for output in node.candidate_outputs:
            if requires_readback and (
                output.ref.structure_id, output.ref.version
            ) not in readback_ids:
                issues.append("SIR_V2_SIDE_EFFECT_REQUIRES_READBACK")
        if not getattr(node, "postcondition_contract_required", False):
            continue
        typed_contract = getattr(node, "readback_contract", None)
        if typed_contract is None:
            issues.append("SIR_V2_TYPED_READBACK_CONTRACT_MISSING")
            continue
        matches = [
            item for item in readback_contracts
            if item.contract_id == typed_contract.contract_ref
        ]
        if len(matches) != 1:
            issues.append("SIR_V2_TYPED_READBACK_CONTRACT_REFERENCE_MISMATCH")
            continue
        readback = matches[0]
        if len(typed_contract.output_structure_refs) != 1:
            issues.append("SIR_V2_TYPED_READBACK_SINGLE_OUTPUT_REQUIRED")
            continue
        output_ref = typed_contract.output_structure_refs[0]
        output_matches = [
            item for item in node.candidate_outputs
            if item.ref.structure_id == output_ref
        ]
        if len(output_matches) != 1:
            issues.append("SIR_V2_TYPED_READBACK_OUTPUT_MISMATCH")
            continue
        output = output_matches[0]
        if (
            readback.target_structure_ref != output_ref
            or readback.expected_structure_version != output.ref.version
            or readback.observation_method_ref != typed_contract.provider_ref
            or tuple(sorted(readback.postcondition_refs)) != tuple(sorted(typed_contract.postcondition_refs))
            or readback.identity_contract_ref != output.ref.identity_contract_ref
            or readback.scope_id != node.operation.scope_id
            or not typed_contract.result_contract_ref
            or typed_contract.result_contract_ref != node.target_contract.result_contract_ref
        ):
            issues.append("SIR_V2_TYPED_READBACK_CONTRACT_BINDING_MISMATCH")
        for condition_ref in typed_contract.postcondition_refs:
            condition_constraint = constraints.get(condition_ref)
            if (
                condition_constraint is None
                or condition_constraint.kind is not ConstraintKind.POSTCONDITION
            ):
                issues.append("SIR_V2_TYPED_POSTCONDITION_CONSTRAINT_MISSING:" + condition_ref)
            obligations = [
                item for item in sir.proof_obligations
                if item.obligation_id == condition_ref
            ]
            if (
                len(obligations) != 1
                or obligations[0].kind != "POSTCONDITION"
                or obligations[0].subject_ref != output_ref
                or obligations[0].checker_ref != typed_contract.verifier_ref
                or obligations[0].scope_id != node.operation.scope_id
                or obligations[0].status is not CheckStatus.PASS
            ):
                issues.append("SIR_V2_TYPED_POSTCONDITION_PROOF_OBLIGATION_MISMATCH:" + condition_ref)

    try:
        hashed = sir_v2_hash(sir)
    except Exception:
        hashed = ""
        issues.append("SIR_V2_CANONICAL_HASH_FAILED")
    valid = not issues
    admissible = valid and not unresolved and anchor.status is FourValue.TRUE
    return SIRValidationV2(valid, admissible, tuple(sorted(set(issues))),
        tuple(sorted(set(unresolved))), hashed, execution_plan_digest,
        tuple(ecological_relation_constraints))
