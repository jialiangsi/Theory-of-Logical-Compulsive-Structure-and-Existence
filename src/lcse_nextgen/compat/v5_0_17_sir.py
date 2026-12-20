"""Pinned V5.0 DEV-0.17 SIR/RuleProtocol compatibility validator.

Source: LCSE_Middleware_V5.0_GA_BASELINE_CANDIDATE_DEV_0.17.0.zip
Path: src/lcse_v5/sir.py
SHA-256: c235cc73ccd2e9452c95b7c005c7ad8435130c92db48735aaca6f57b440780da

This is a versioned compatibility snapshot. It is not the NGM validator and
must only be changed by introducing a new pinned compatibility version.
"""
from __future__ import annotations

from collections import defaultdict, deque
from hashlib import sha256
import json
from typing import Any

SIR_SCHEMA_VERSION = "LCSE-SIR/1.0.0"
ALLOWED_SIR_STATUSES = {"CANDIDATE"}
ALLOWED_NODE_FIELDS = {
    "node_id", "operation", "input_types", "output_type", "backend", "depends_on",
    "preconditions", "postconditions", "resource_scope", "action",
}
REQUIRED_SIR_FIELDS = {
    "sir_version", "sir_id", "status", "structure_type", "structure_ref",
    "structure_version", "identity_contract_ref", "task_constraints",
    "environment_constraints", "evidence_refs", "operation_nodes", "dependency_edges",
    "backend_capabilities", "proof_obligations", "expected_observation",
}

class SIRValidationError(ValueError):
    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}:{detail}")
        self.code, self.detail = code, detail


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def canonical_hash(value: Any) -> str:
    return sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _unique_strings(value: Any, code: str) -> list[str]:
    if not isinstance(value, list) or any(not _nonempty(x) for x in value):
        raise SIRValidationError(code, "expected_nonempty_string_list")
    if len(value) != len(set(value)):
        raise SIRValidationError(code, "duplicate_values")
    return value


def _check_verdict_refs(refs: list[str], verdicts: dict, label: str) -> None:
    for ref in refs:
        verdict = verdicts.get(ref)
        if verdict != "TRUE":
            raise SIRValidationError("SIR_PROOF_OBLIGATION_UNSATISFIED", f"{label}:{ref}:{verdict or 'MISSING'}")


def _topological_order(nodes: list[dict], edges: list[dict]) -> list[str]:
    ids = [n["node_id"] for n in nodes]
    if len(ids) != len(set(ids)):
        raise SIRValidationError("SIR_DUPLICATE_NODE_ID", "node_id_must_be_unique")
    known = set(ids)
    indegree = {node_id: 0 for node_id in ids}
    outgoing: dict[str, set[str]] = defaultdict(set)
    seen_edges: set[tuple[str, str]] = set()
    for edge in edges:
        if not isinstance(edge, dict) or set(edge) != {"from", "to"}:
            raise SIRValidationError("SIR_INVALID_EDGE", "edge_requires_from_to")
        src, dst = edge["from"], edge["to"]
        if src not in known or dst not in known or src == dst:
            raise SIRValidationError("SIR_DANGLING_EDGE", f"{src}->{dst}")
        if (src, dst) in seen_edges:
            raise SIRValidationError("SIR_DUPLICATE_EDGE", f"{src}->{dst}")
        seen_edges.add((src, dst))
        if dst not in outgoing[src]:
            outgoing[src].add(dst)
            indegree[dst] += 1
    declared = set(seen_edges)
    for node in nodes:
        deps = _unique_strings(node.get("depends_on", []), "SIR_INVALID_DEPENDENCIES")
        for dep in deps:
            if dep not in known:
                raise SIRValidationError("SIR_DANGLING_DEPENDENCY", f"{dep}->{node['node_id']}")
            if (dep, node["node_id"]) not in declared:
                raise SIRValidationError("SIR_DEPENDENCY_EDGE_MISMATCH", f"{dep}->{node['node_id']}")
    for src, dst in declared:
        if src not in next(n for n in nodes if n["node_id"] == dst).get("depends_on", []):
            raise SIRValidationError("SIR_DEPENDENCY_EDGE_MISMATCH", f"{src}->{dst}")
    queue = deque(sorted(k for k, v in indegree.items() if v == 0))
    order: list[str] = []
    while queue:
        cur = queue.popleft()
        order.append(cur)
        for nxt in sorted(outgoing[cur]):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)
    if len(order) != len(ids):
        raise SIRValidationError("SIR_DAG_CYCLE", "dependency_graph_contains_cycle")
    return order


def validate_sir(sir: dict, context: dict | None = None) -> dict:
    """Validate V5 SIR/1.0.0 against its explicit frozen validation context."""
    context = context or {}
    if not isinstance(sir, dict):
        raise SIRValidationError("SIR_INVALID", "root_must_be_object")
    missing = REQUIRED_SIR_FIELDS - set(sir)
    extra = set(sir) - REQUIRED_SIR_FIELDS
    if missing:
        raise SIRValidationError("SIR_MISSING_FIELDS", ",".join(sorted(missing)))
    if extra:
        raise SIRValidationError("SIR_UNKNOWN_FIELDS", ",".join(sorted(extra)))
    if sir["sir_version"] != SIR_SCHEMA_VERSION:
        raise SIRValidationError("SIR_VERSION_MISMATCH", str(sir["sir_version"]))
    if sir["status"] not in ALLOWED_SIR_STATUSES:
        raise SIRValidationError("SIR_CANDIDATE_STATUS_REQUIRED", str(sir["status"]))
    for key in ("sir_id", "structure_type", "structure_ref", "identity_contract_ref"):
        if not _nonempty(sir[key]):
            raise SIRValidationError("SIR_INVALID_FIELD", key)
    if type(sir["structure_version"]) is not int or sir["structure_version"] < 1:
        raise SIRValidationError("SIR_INVALID_STRUCTURE_VERSION", "must_be_positive_integer")
    for key in ("task_constraints", "environment_constraints", "expected_observation"):
        if not isinstance(sir[key], dict) or not sir[key]:
            raise SIRValidationError("SIR_INVALID_CONSTRAINT_BLOCK", key)
    evidence_refs = _unique_strings(sir["evidence_refs"], "SIR_INVALID_EVIDENCE_REFS")
    proof_refs = _unique_strings(sir["proof_obligations"], "SIR_INVALID_PROOF_OBLIGATIONS")
    nodes = sir["operation_nodes"]
    edges = sir["dependency_edges"]
    capabilities = sir["backend_capabilities"]
    if not isinstance(nodes, list) or not nodes:
        raise SIRValidationError("SIR_EMPTY_OPERATION_GRAPH", "at_least_one_operation_required")
    if not isinstance(edges, list):
        raise SIRValidationError("SIR_INVALID_EDGES", "expected_list")
    if not isinstance(capabilities, dict):
        raise SIRValidationError("SIR_INVALID_BACKEND_CAPABILITIES", "expected_object")
    for node in nodes:
        if not isinstance(node, dict) or set(node) != ALLOWED_NODE_FIELDS:
            raise SIRValidationError("SIR_INVALID_OPERATION_NODE", "node_fields_must_match_contract")
        for key in ("node_id", "operation", "output_type", "backend", "resource_scope", "action"):
            if not _nonempty(node[key]):
                raise SIRValidationError("SIR_INVALID_OPERATION_NODE", key)
        _unique_strings(node["input_types"], "SIR_INVALID_INPUT_TYPES")
        _unique_strings(node["preconditions"], "SIR_INVALID_PRECONDITIONS")
        _unique_strings(node["postconditions"], "SIR_INVALID_POSTCONDITIONS")
        _unique_strings(node["depends_on"], "SIR_INVALID_DEPENDENCIES")
        backend_ops = capabilities.get(node["backend"])
        if not isinstance(backend_ops, list) or node["operation"] not in backend_ops:
            raise SIRValidationError("SIR_BACKEND_CAPABILITY_MISMATCH", f"{node['backend']}:{node['operation']}")
    order = _topological_order(nodes, edges)
    structure_index = context.get("structure_index", {})
    if not isinstance(structure_index, dict):
        raise SIRValidationError("SIR_INVALID_CONTEXT", "structure_index_must_be_object")
    structure_snapshot = structure_index.get(sir["structure_ref"])
    if not isinstance(structure_snapshot, dict):
        raise SIRValidationError("SIR_STRUCTURE_UNRESOLVED", sir["structure_ref"])
    if structure_snapshot.get("structure_version") != sir["structure_version"]:
        raise SIRValidationError("SIR_STALE_STRUCTURE_VERSION", sir["structure_ref"])
    if structure_snapshot.get("identity_contract_ref") != sir["identity_contract_ref"]:
        raise SIRValidationError("SIR_IDENTITY_CONTRACT_MISMATCH", sir["identity_contract_ref"])
    evidence_index = context.get("evidence_index", {})
    if not isinstance(evidence_index, dict):
        raise SIRValidationError("SIR_INVALID_CONTEXT", "evidence_index_must_be_object")
    for ref in evidence_refs:
        entry = evidence_index.get(ref)
        if not isinstance(entry, dict) or entry.get("integrity") != "VALID":
            raise SIRValidationError("SIR_EVIDENCE_UNRESOLVED", ref)
        if entry.get("trust") not in {"SYNTHETIC_TEST", "VERIFIED_TEST_FIXTURE"}:
            raise SIRValidationError("SIR_EVIDENCE_TRUST_UNAVAILABLE", ref)
    verdicts = context.get("constraint_verdicts", {})
    if not isinstance(verdicts, dict):
        raise SIRValidationError("SIR_INVALID_CONTEXT", "constraint_verdicts_must_be_object")
    _check_verdict_refs(proof_refs, verdicts, "proof")
    all_constraints = []
    for block in (sir["task_constraints"], sir["environment_constraints"]):
        refs = block.get("constraint_refs")
        if not isinstance(refs, list) or not refs:
            raise SIRValidationError("SIR_CONSTRAINT_REFS_REQUIRED", "constraint_refs")
        all_constraints.extend(_unique_strings(refs, "SIR_INVALID_CONSTRAINT_REFS"))
    _check_verdict_refs(all_constraints, verdicts, "constraint")
    for node in nodes:
        _check_verdict_refs(node["preconditions"], verdicts, f"pre:{node['node_id']}")
        if not node["postconditions"]:
            raise SIRValidationError("SIR_POSTCONDITIONS_REQUIRED", node["node_id"])
    normalized = json.loads(canonical_json(sir))
    return {
        "verdict": "VALIDATED_CANDIDATE", "executable": False, "authorization": "NOT_GRANTED",
        "execution": "NOT_STARTED", "readback": "NOT_PERFORMED",
        "sir_hash": canonical_hash(normalized), "topological_order": order,
        "proof_obligations": {ref: verdicts[ref] for ref in proof_refs},
        "evidence_refs": evidence_refs, "scope": "FROZEN_SYNTHETIC_VALIDATION_CONTEXT_ONLY",
    }


def validate_rule_protocol(protocol: dict, sir: dict, sir_validation: dict) -> dict:
    """Check that a V5 RuleProtocol cannot weaken or drift from its validated SIR."""
    required = {
        "protocol_id", "sir_hash", "structure_ref", "structure_version",
        "identity_contract_ref", "preconditions", "postconditions",
        "evidence_refs", "proof_obligations", "operation_scope",
    }
    if not isinstance(protocol, dict) or set(protocol) != required:
        raise SIRValidationError("PROTOCOL_INVALID_FIELDS", "protocol_fields_must_match_contract")
    if sir_validation.get("verdict") != "VALIDATED_CANDIDATE":
        raise SIRValidationError("PROTOCOL_SIR_NOT_VALIDATED", "candidate_validation_required")
    if canonical_hash(sir) != sir_validation.get("sir_hash"):
        raise SIRValidationError("PROTOCOL_SIR_HASH_MISMATCH", "validation_result_not_bound_to_sir_payload")
    if protocol["sir_hash"] != sir_validation.get("sir_hash"):
        raise SIRValidationError("PROTOCOL_SIR_HASH_MISMATCH", "sir_hash")
    exact_bindings = {
        "structure_ref": sir.get("structure_ref"),
        "structure_version": sir.get("structure_version"),
        "identity_contract_ref": sir.get("identity_contract_ref"),
        "evidence_refs": sir.get("evidence_refs"),
        "proof_obligations": sir.get("proof_obligations"),
    }
    for key, expected in exact_bindings.items():
        if protocol.get(key) != expected:
            raise SIRValidationError("PROTOCOL_SIR_MISMATCH", key)
    sir_pre = sorted({x for node in sir["operation_nodes"] for x in node["preconditions"]})
    sir_post = sorted({x for node in sir["operation_nodes"] for x in node["postconditions"]})
    if protocol["preconditions"] != sir_pre:
        raise SIRValidationError("PROTOCOL_SIR_MISMATCH", "preconditions")
    if protocol["postconditions"] != sir_post:
        raise SIRValidationError("PROTOCOL_SIR_MISMATCH", "postconditions")
    expected_scope = sorted({(node["resource_scope"], node["action"]) for node in sir["operation_nodes"]})
    normalized_scope = sorted((x.get("resource_scope"), x.get("action")) for x in protocol["operation_scope"] if isinstance(x, dict)) if isinstance(protocol["operation_scope"], list) else None
    if normalized_scope != expected_scope or len(normalized_scope or []) != len(protocol["operation_scope"]):
        raise SIRValidationError("PROTOCOL_SIR_MISMATCH", "operation_scope")
    return {
        "verdict": "PROTOCOL_CONFORMS_TO_SIR", "authorization": "NOT_GRANTED",
        "execution": "NOT_STARTED", "protocol_hash": canonical_hash(protocol),
        "sir_hash": sir_validation["sir_hash"],
    }
