"""Fail-closed compatibility bridge from NGM SIR/0.1 to V5 SIR/1.0.

Only a deliberately restricted single-structure subset is mappable. The V5
validator is injected from the pinned V5 runtime; this package never silently
reimplements or guesses V5 conformance semantics.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping, Protocol

from .eag_ps import digest
from .model import CheckStatus, IdentityChangePolicy
from .sir import (
    ConstraintKind, RuleProtocolRequest, SIRModule, protocol_hash, sir_hash, validate_protocol_sir_alignment,
    validate_rule_protocol_request, validate_sir,
)
from .compat.v5_0_17_sir import (
    canonical_hash as _v5_canonical_hash,
    validate_sir as _v5_validate_sir,
    validate_rule_protocol as _v5_validate_rule_protocol,
)


class V5SIRValidationPort(Protocol):
    def canonical_hash(self, value: Any) -> str: ...
    def validate_sir(self, sir: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]: ...
    def validate_rule_protocol(self, protocol: dict[str, Any], sir: dict[str, Any],
                               validation: dict[str, Any]) -> dict[str, Any]: ...


class PinnedV5SIRValidationPort:
    """Adapter over the exact V5.0 DEV-0.17 SIR/RuleProtocol validator snapshot."""
    def canonical_hash(self, value: Any) -> str:
        return _v5_canonical_hash(value)

    def validate_sir(self, sir: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        return _v5_validate_sir(sir, context)

    def validate_rule_protocol(self, protocol: dict[str, Any], sir: dict[str, Any],
                               validation: dict[str, Any]) -> dict[str, Any]:
        return _v5_validate_rule_protocol(protocol, sir, validation)


@dataclass(frozen=True)
class V5BridgeArtifact:
    v5_sir: Mapping[str, Any]
    v5_protocol: Mapping[str, Any]
    v5_context: Mapping[str, Any]
    ngm_sir_hash: str
    ngm_protocol_hash: str
    v5_sir_hash: str
    mapping_ledger: tuple[Mapping[str, Any], ...]
    v5_sir_validation: Mapping[str, Any]
    v5_protocol_validation: Mapping[str, Any]
    bridge_digest: str
    semantic_equivalence_claim: bool = False
    authorization: str = "NOT_GRANTED"
    execution: str = "NOT_STARTED"


def bridge_ngm_to_v5(
    sir: SIRModule,
    protocol: RuleProtocolRequest,
    *,
    v5_port: V5SIRValidationPort | None = None,
    action_map: Mapping[str, str],
    resource_scope_map: Mapping[str, str],
    constraint_bucket_map: Mapping[str, str],
    evidence_index: Mapping[str, Mapping[str, Any]],
    constraint_verdicts: Mapping[str, str],
) -> V5BridgeArtifact:
    """Translate only the losslessly representable subset and validate both contracts."""
    if not isinstance(sir, SIRModule) or not isinstance(protocol, RuleProtocolRequest):
        raise TypeError("V5_BRIDGE_NGM_INPUT_TYPES_INVALID")
    if v5_port is None:
        v5_port = PinnedV5SIRValidationPort()
    if not all((action_map, resource_scope_map, constraint_bucket_map, evidence_index)):
        raise ValueError("V5_BRIDGE_EXPLICIT_MAPPING_AND_VALIDATION_PORT_REQUIRED")
    ngm_validation = validate_sir(sir)
    if not ngm_validation.valid:
        raise ValueError("V5_BRIDGE_NGM_SIR_INVALID:" + "|".join(ngm_validation.issues))
    protocol_issues = validate_rule_protocol_request(protocol)
    if protocol_issues:
        raise ValueError("V5_BRIDGE_NGM_PROTOCOL_INVALID:" + "|".join(protocol_issues))
    alignment = validate_protocol_sir_alignment(sir, protocol)
    if alignment:
        raise ValueError("V5_BRIDGE_NGM_PROTOCOL_ALIGNMENT_INVALID:" + "|".join(alignment))

    if sir.relations or any(node.relations for node in sir.think_graph.nodes):
        raise ValueError("V5_BRIDGE_RELATION_SEMANTICS_NOT_REPRESENTABLE")
    structure_ids = {x.ref.structure_id for x in sir.structures}
    if len(structure_ids) != 1 or sir.target_structure_ref not in structure_ids:
        raise ValueError("V5_BRIDGE_MULTI_STRUCTURE_NOT_SUPPORTED")
    target = next((x for x in sir.structures
        if x.ref.structure_id == sir.target_structure_ref and x.ref.version == sir.target_structure_version), None)
    if target is None:
        raise ValueError("V5_BRIDGE_TARGET_SNAPSHOT_MISSING")

    nodes = {x.nmind_id: x for x in sir.think_graph.nodes}
    if not nodes:
        raise ValueError("V5_BRIDGE_OPERATION_GRAPH_EMPTY")
    if any(len(n.inputs) != 1 or len(n.candidate_outputs) != 1 for n in nodes.values()):
        raise ValueError("V5_BRIDGE_ONLY_SINGLE_INPUT_SINGLE_OUTPUT_OPERATIONS_SUPPORTED")
    for node in nodes.values():
        source, output = node.inputs[0], node.candidate_outputs[0]
        if (source.ref.structure_id != output.ref.structure_id
            or source.ref.structure_id != sir.target_structure_ref
            or source.ref.identity_contract_ref != output.ref.identity_contract_ref
            or node.identity_policy not in {IdentityChangePolicy.PRESERVE, IdentityChangePolicy.TRANSFORM_CONTINUOUS}):
            raise ValueError("V5_BRIDGE_IDENTITY_CHANGE_POLICY_NOT_REPRESENTABLE")
        if node.precondition_status is not CheckStatus.PASS:
            raise ValueError("V5_BRIDGE_OPERATION_PRECONDITION_NOT_PROVED")
        if node.postcondition_status is not CheckStatus.PASS:
            raise ValueError("V5_BRIDGE_OPERATION_POSTCONDITION_NOT_PROVED")
        if node.operation.operation_id not in action_map or node.nmind_id not in resource_scope_map:
            raise ValueError("V5_BRIDGE_OPERATION_ACTION_OR_RESOURCE_MAPPING_MISSING")

    requirement_by_op: dict[str, set[str]] = {}
    for req in sir.backend_requirements:
        for op_ref in req.supported_operation_refs:
            requirement_by_op.setdefault(op_ref, set()).add(req.backend_family)
    operation_nodes = []
    backend_capabilities: dict[str, set[str]] = {}
    preconditions, postconditions = set(), set()
    operation_scope = set()
    for node in sorted(nodes.values(), key=lambda x: x.nmind_id):
        backends = requirement_by_op.get(node.operation.operation_id, set())
        if len(backends) != 1:
            raise ValueError("V5_BRIDGE_BACKEND_MAPPING_AMBIGUOUS_OR_MISSING:" + node.operation.operation_id)
        backend = next(iter(backends))
        action = action_map[node.operation.operation_id]
        resource_scope = resource_scope_map[node.nmind_id]
        if not all(isinstance(x, str) and x.strip() for x in (backend, action, resource_scope)):
            raise ValueError("V5_BRIDGE_OPERATION_MAPPING_VALUE_INVALID")
        deps = sorted(src for src, dst in sir.think_graph.edges if dst == node.nmind_id)
        pre = sorted(node.operation.precondition_ids)
        post = sorted(node.operation.postcondition_ids)
        operation_nodes.append({
            "node_id": node.nmind_id, "operation": node.operation.operation_id,
            "input_types": list(node.operation.input_types), "output_type": node.operation.output_type,
            "backend": backend, "depends_on": deps, "preconditions": pre, "postconditions": post,
            "resource_scope": resource_scope, "action": action,
        })
        backend_capabilities.setdefault(backend, set()).add(node.operation.operation_id)
        preconditions.update(pre); postconditions.update(post)
        operation_scope.add((resource_scope, action))

    expected_constraint_ids = {x.constraint_id for x in sir.constraints}
    provided_constraint_ids = set(constraint_bucket_map)
    missing_constraint_ids = expected_constraint_ids - provided_constraint_ids
    extra_constraint_ids = provided_constraint_ids - expected_constraint_ids
    if missing_constraint_ids:
        raise ValueError("V5_BRIDGE_CONSTRAINT_BUCKET_MAPPING_REQUIRED:" + "|".join(sorted(missing_constraint_ids)))
    if extra_constraint_ids:
        raise ValueError("V5_BRIDGE_CONSTRAINT_BUCKET_MAP_MUST_BE_EXACT:" + "|".join(sorted(extra_constraint_ids)))
    if set(action_map) != {x.operation.operation_id for x in nodes.values()}:
        raise ValueError("V5_BRIDGE_ACTION_MAP_MUST_BE_EXACT")
    if set(resource_scope_map) != set(nodes):
        raise ValueError("V5_BRIDGE_RESOURCE_SCOPE_MAP_MUST_BE_EXACT")
    bucketed: dict[str, list[str]] = {"task": [], "environment": []}
    kind_ledger = {}
    for constraint in sir.constraints:
        bucket = constraint_bucket_map.get(constraint.constraint_id)
        if constraint.kind in {ConstraintKind.P_ID, ConstraintKind.P_TASK} and bucket != "task":
            raise ValueError("V5_BRIDGE_P_ID_P_TASK_MUST_REMAIN_TASK_CONSTRAINTS")
        if constraint.kind is ConstraintKind.P_EXEC and bucket != "environment":
            raise ValueError("V5_BRIDGE_P_EXEC_MUST_REMAIN_ENVIRONMENT_CONSTRAINT")
        if bucket not in bucketed:
            raise ValueError("V5_BRIDGE_CONSTRAINT_BUCKET_MAPPING_REQUIRED:" + constraint.constraint_id)
        bucketed[bucket].append(constraint.constraint_id)
        kind_ledger[constraint.constraint_id] = constraint.kind.value
        if constraint.scope_id != sir.scope_id or constraint.semantic_version != sir.semantic_version:
            raise ValueError("V5_BRIDGE_CONSTRAINT_SCOPE_OR_VERSION_MISMATCH")
    if not bucketed["task"] or not bucketed["environment"]:
        raise ValueError("V5_BRIDGE_V5_REQUIRES_TASK_AND_ENVIRONMENT_CONSTRAINTS")

    evidence_refs = set()
    for snapshot in sir.structures:
        evidence_refs.update(snapshot.evidence_refs)
    for constraint in sir.constraints:
        evidence_refs.update(constraint.evidence_refs)
    for event in sir.events:
        evidence_refs.update(event.evidence_refs)
    evidence_refs = sorted(evidence_refs)
    if not evidence_refs:
        raise ValueError("V5_BRIDGE_EVIDENCE_REFERENCES_REQUIRED")
    missing_evidence = set(evidence_refs) - set(evidence_index)
    if missing_evidence:
        raise ValueError("V5_BRIDGE_EVIDENCE_INDEX_MISSING:" + "|".join(sorted(missing_evidence)))

    verdicts = dict(constraint_verdicts)
    for obligation in sir.proof_obligations:
        if obligation.status is not CheckStatus.PASS:
            raise ValueError("V5_BRIDGE_PROOF_OBLIGATION_NOT_PASS:" + obligation.obligation_id)
        verdicts[obligation.obligation_id] = "TRUE"
    for node in nodes.values():
        for ref in node.operation.precondition_ids:
            verdicts.setdefault(ref, "TRUE")
    required_constraint_refs = set(bucketed["task"]) | set(bucketed["environment"])
    if any(verdicts.get(ref) != "TRUE" for ref in required_constraint_refs):
        raise ValueError("V5_BRIDGE_CONSTRAINT_VERDICT_NOT_TRUE")

    readbacks = [x for x in sir.readback_contracts
        if x.target_structure_ref == sir.target_structure_ref
        and x.expected_structure_version == sir.target_structure_version]
    if len(readbacks) != 1:
        raise ValueError("V5_BRIDGE_EXACTLY_ONE_TARGET_READBACK_CONTRACT_REQUIRED")
    readback = readbacks[0]
    expected_observation = {
        "contract_id": readback.contract_id,
        "target_structure_ref": readback.target_structure_ref,
        "expected_structure_version": readback.expected_structure_version,
        "observation_method_ref": readback.observation_method_ref,
        "postcondition_refs": list(readback.postcondition_refs),
        "identity_contract_ref": readback.identity_contract_ref,
        "scope_id": readback.scope_id,
        "ngm_semantic_version": sir.semantic_version,
        "ngm_scope_id": sir.scope_id,
        "ngm_structure_axes_opaque": {
            "static_dynamic": target.ref.static_dynamic.value,
            "temporal_type": target.ref.temporal_type.value,
        },
        "ngm_source_refs": list(sir.source_refs),
        "ngm_events_opaque": [asdict(x) for x in sir.events],
        "ngm_schema_snapshots_opaque": [asdict(x) for x in sir.schema_snapshots],
        "ngm_protocol_hash": protocol_hash(protocol),
        "ngm_operation_metadata_opaque": [{
            "nmind_id": n.nmind_id, "identity_policy": n.identity_policy.value,
            "side_effect_class": n.operation.footprint.side_effect_class.value,
            "read_set": list(n.operation.footprint.read_set),
            "write_set": list(n.operation.footprint.write_set),
            "law_profile": asdict(n.operation.law_profile),
        } for n in sorted(nodes.values(), key=lambda x: x.nmind_id)],
    }
    v5_sir = {
        "sir_version": "LCSE-SIR/1.0.0", "sir_id": sir.sir_id, "status": "CANDIDATE",
        "structure_type": target.ref.structure_type, "structure_ref": target.ref.structure_id,
        "structure_version": target.ref.version, "identity_contract_ref": target.ref.identity_contract_ref,
        "task_constraints": {"constraint_refs": sorted(bucketed["task"]),
            "ngm_constraint_kinds": kind_ledger, "scope_id": sir.scope_id,
            "semantic_version": sir.semantic_version},
        "environment_constraints": {"constraint_refs": sorted(bucketed["environment"]),
            "ngm_constraint_kinds": kind_ledger, "scope_id": sir.scope_id,
            "semantic_version": sir.semantic_version},
        "evidence_refs": evidence_refs, "operation_nodes": operation_nodes,
        "dependency_edges": [{"from": src, "to": dst} for src, dst in sorted(sir.think_graph.edges)],
        "backend_capabilities": {k: sorted(v) for k, v in sorted(backend_capabilities.items())},
        "proof_obligations": sorted(x.obligation_id for x in sir.proof_obligations),
        "expected_observation": expected_observation,
    }
    v5_context = {
        "structure_index": {target.ref.structure_id: {
            "structure_version": target.ref.version,
            "identity_contract_ref": target.ref.identity_contract_ref,
            "scope_id": target.ref.scope_id,
        }},
        "evidence_index": dict(evidence_index),
        "constraint_verdicts": verdicts,
    }
    v5_validation = v5_port.validate_sir(v5_sir, v5_context)
    if v5_validation.get("verdict") != "VALIDATED_CANDIDATE" or v5_validation.get("executable") is not False:
        raise ValueError("V5_BRIDGE_V5_SIR_VALIDATION_FAILED")
    v5_hash = v5_port.canonical_hash(v5_sir)
    v5_protocol = {
        "protocol_id": protocol.protocol_id, "sir_hash": v5_hash,
        "structure_ref": target.ref.structure_id, "structure_version": target.ref.version,
        "identity_contract_ref": target.ref.identity_contract_ref,
        "preconditions": sorted(preconditions), "postconditions": sorted(postconditions),
        "evidence_refs": evidence_refs,
        "proof_obligations": sorted(x.obligation_id for x in sir.proof_obligations),
        "operation_scope": [{"resource_scope": x[0], "action": x[1]} for x in sorted(operation_scope)],
    }
    protocol_validation = v5_port.validate_rule_protocol(v5_protocol, v5_sir, v5_validation)
    if protocol_validation.get("verdict") != "PROTOCOL_CONFORMS_TO_SIR":
        raise ValueError("V5_BRIDGE_V5_PROTOCOL_VALIDATION_FAILED")
    ledger = (
        {"ngm_field":"sir.target_structure","v5_field":"structure_ref/version/type/identity_contract_ref","mapping":"EXACT"},
        {"ngm_field":"think_graph.nodes/edges","v5_field":"operation_nodes/dependency_edges","mapping":"EXACT_WITH_EXPLICIT_ACTION_AND_RESOURCE_MAPS"},
        {"ngm_field":"constraints","v5_field":"task_constraints/environment_constraints","mapping":"EXPLICIT_BUCKET_MAP_AND_VERDICT_BINDING"},
        {"ngm_field":"evidence_refs","v5_field":"evidence_refs","mapping":"EXACT_SET"},
        {"ngm_field":"events/schema_snapshots/source_refs/operation_law_metadata/structure_axes","v5_field":"expected_observation.ngm_*_opaque","mapping":"OPAQUE_PRESERVED_NOT_INTERPRETED"},
        {"ngm_field":"relations/multi_structure/split_merge","v5_field":None,"mapping":"REJECTED_NOT_REPRESENTABLE"},
    )
    bridge_digest = digest({"ngm_sir_hash":ngm_validation.sir_hash,
        "ngm_protocol_hash":protocol_hash(protocol), "v5_sir_hash":v5_hash,
        "v5_protocol_hash":v5_port.canonical_hash(v5_protocol), "mapping_ledger":ledger})
    return V5BridgeArtifact(v5_sir, v5_protocol, v5_context, ngm_validation.sir_hash,
        protocol_hash(protocol), v5_hash, ledger, v5_validation, protocol_validation, bridge_digest)
