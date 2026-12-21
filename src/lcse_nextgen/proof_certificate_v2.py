"""Typed, content-addressed compositional proof certificate schema v2."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .eag_ps import digest


def _ref(value: object, prefix: str | None = None) -> bool:
    if not isinstance(value, str) or not value.strip() or len(value) > 512:
        return False
    if any(ch.isspace() or ord(ch) < 32 for ch in value):
        return False
    return prefix is None or value.startswith(prefix)


def _sha256(value: object) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


def _json_value(value: Any) -> Any:
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        if len(value) > 4096:
            raise ValueError("PROOF_CERTIFICATE_V2_STRING_TOO_LARGE")
        return value
    if type(value) is int:
        if value.bit_length() > 4096:
            raise ValueError("PROOF_CERTIFICATE_V2_INTEGER_TOO_LARGE")
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("PROOF_CERTIFICATE_V2_NONFINITE_NUMBER")
        return value
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("PROOF_CERTIFICATE_V2_MAPPING_KEY_INVALID")
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    raise ValueError("PROOF_CERTIFICATE_V2_VALUE_NOT_JSON")


def _canonical_refs(values: object, prefix: str | None = None) -> bool:
    return (
        isinstance(values, tuple)
        and all(_ref(item, prefix) for item in values)
        and values == tuple(sorted(set(values)))
    )


@dataclass(frozen=True)
class ProofCertificateNodeV2:
    node_ref: str
    rule_ref: str
    rule_version: str
    rule_digest: str
    input_node_refs: tuple[str, ...]
    input_slot_refs: tuple[str, ...]
    claim_ref: str
    evidence_refs: tuple[str, ...]
    assumption_refs: tuple[str, ...]
    output_structure: Mapping[str, Any]
    output_digest: str

    def body(self) -> dict[str, Any]:
        return {
            "node_ref": self.node_ref,
            "rule_ref": self.rule_ref,
            "rule_version": self.rule_version,
            "rule_digest": self.rule_digest,
            "input_node_refs": list(self.input_node_refs),
            "input_slot_refs": list(self.input_slot_refs),
            "claim_ref": self.claim_ref,
            "evidence_refs": list(self.evidence_refs),
            "assumption_refs": list(self.assumption_refs),
            "output_structure": _json_value(self.output_structure),
            "output_digest": self.output_digest,
        }

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if not _ref(self.node_ref, "proof-node:"):
            issues.append("PROOF_CERTIFICATE_V2_NODE_REF_INVALID")
        if not _ref(self.rule_ref, "rule:") or not _ref(self.rule_version):
            issues.append("PROOF_CERTIFICATE_V2_RULE_BINDING_INVALID")
        if not _sha256(self.rule_digest):
            issues.append("PROOF_CERTIFICATE_V2_RULE_DIGEST_INVALID")
        if not _ref(self.claim_ref, "claim:"):
            issues.append("PROOF_CERTIFICATE_V2_CLAIM_REF_INVALID")
        if (
            not isinstance(self.input_node_refs, tuple)
            or any(not _ref(item, "proof-node:") for item in self.input_node_refs)
            or (
                all(isinstance(item, str) for item in self.input_node_refs)
                and len(self.input_node_refs) != len(set(self.input_node_refs))
            )
        ):
            issues.append("PROOF_CERTIFICATE_V2_INPUT_NODES_INVALID")
        if (
            not isinstance(self.input_slot_refs, tuple)
            or any(not _ref(item, "slot:") for item in self.input_slot_refs)
            or (
                all(isinstance(item, str) for item in self.input_slot_refs)
                and len(self.input_slot_refs) != len(set(self.input_slot_refs))
            )
        ):
            issues.append("PROOF_CERTIFICATE_V2_INPUT_SLOTS_INVALID")
        elif len(self.input_slot_refs) != len(self.input_node_refs):
            issues.append("PROOF_CERTIFICATE_V2_INPUT_SLOT_ARITY_MISMATCH")
        if not _canonical_refs(self.evidence_refs):
            issues.append("PROOF_CERTIFICATE_V2_EVIDENCE_REFS_INVALID")
        if not _canonical_refs(self.assumption_refs):
            issues.append("PROOF_CERTIFICATE_V2_ASSUMPTION_REFS_INVALID")
        if not isinstance(self.output_structure, Mapping) or set(self.output_structure) != {
            "structure_ref", "assignment", "effect",
        }:
            issues.append("PROOF_CERTIFICATE_V2_OUTPUT_INVALID")
        else:
            assignment = self.output_structure.get("assignment")
            if not _ref(self.output_structure.get("structure_ref"), "structure:"):
                issues.append("PROOF_CERTIFICATE_V2_OUTPUT_STRUCTURE_REF_INVALID")
            if not _ref(self.output_structure.get("effect")):
                issues.append("PROOF_CERTIFICATE_V2_OUTPUT_EFFECT_INVALID")
            if (
                not isinstance(assignment, Mapping) or not assignment
                or any(
                    not _ref(field) or not (
                        value is None or isinstance(value, bool)
                        or (isinstance(value, str) and len(value) <= 4096)
                        or (type(value) is int and value.bit_length() <= 4096)
                        or (isinstance(value, float) and value == value
                            and value not in (float("inf"), float("-inf")))
                    )
                    for field, value in assignment.items()
                )
            ):
                issues.append("PROOF_CERTIFICATE_V2_OUTPUT_ASSIGNMENT_INVALID")
            try:
                if not _sha256(self.output_digest) or digest(
                    _json_value(self.output_structure)
                ) != self.output_digest:
                    issues.append("PROOF_CERTIFICATE_V2_OUTPUT_DIGEST_MISMATCH")
            except (TypeError, ValueError):
                issues.append("PROOF_CERTIFICATE_V2_OUTPUT_NOT_CANONICAL")
        return tuple(sorted(set(issues)))


def rule_protocol_digest_v2(nodes: tuple[ProofCertificateNodeV2, ...]) -> str:
    if not isinstance(nodes, tuple) or not nodes or any(
        not isinstance(node, ProofCertificateNodeV2) or node.validate()
        for node in nodes
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_RULE_BINDINGS_INVALID")
    bindings = sorted({
        (node.rule_ref, node.rule_version, node.rule_digest) for node in nodes
    })
    return digest([
        {"rule_ref": rule_ref, "rule_version": version, "rule_digest": rule_digest}
        for rule_ref, version, rule_digest in bindings
    ])


@dataclass(frozen=True)
class ProofCertificateV2:
    proof_ref: str
    scope_digest: str
    root_node_ref: str
    nodes: tuple[ProofCertificateNodeV2, ...]
    evidence_refs: tuple[str, ...]
    assumption_refs: tuple[str, ...]
    created_at: str
    rule_protocol_digest: str
    dependency_refs: tuple[str, ...] = ()
    schema_version: str = "lcse-proof-cert/2"

    def body(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "proof_ref": self.proof_ref,
            "scope_digest": self.scope_digest,
            "rule_protocol_digest": self.rule_protocol_digest,
            "root_node_ref": self.root_node_ref,
            "nodes": [node.body() for node in self.nodes],
            "evidence_refs": list(self.evidence_refs),
            "assumption_refs": list(self.assumption_refs),
            "dependency_refs": list(self.dependency_refs),
            "created_at": self.created_at,
        }

    @property
    def certificate_digest(self) -> str:
        return digest(self.body())

    @property
    def certificate_ref(self) -> str:
        return "proof-cert:" + self.certificate_digest

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if self.schema_version != "lcse-proof-cert/2":
            issues.append("PROOF_CERTIFICATE_V2_SCHEMA_UNSUPPORTED")
        if not _ref(self.proof_ref, "proof:"):
            issues.append("PROOF_CERTIFICATE_V2_PROOF_REF_INVALID")
        if not _sha256(self.scope_digest):
            issues.append("PROOF_CERTIFICATE_V2_SCOPE_DIGEST_INVALID")
        if not _sha256(self.rule_protocol_digest):
            issues.append("PROOF_CERTIFICATE_V2_RULE_PROTOCOL_DIGEST_INVALID")
        if not isinstance(self.nodes, tuple) or not 1 <= len(self.nodes) <= 256:
            issues.append("PROOF_CERTIFICATE_V2_NODE_BUDGET_INVALID")
            nodes: tuple[ProofCertificateNodeV2, ...] = ()
        else:
            nodes = self.nodes
        refs = [
            node.node_ref for node in nodes
            if isinstance(node, ProofCertificateNodeV2) and isinstance(node.node_ref, str)
        ]
        if len(refs) != len(nodes) or len(refs) != len(set(refs)):
            issues.append("PROOF_CERTIFICATE_V2_NODE_REFS_NOT_UNIQUE")
        seen: set[str] = set()
        evidence: set[str] = set()
        assumptions: set[str] = set()
        depth: dict[str, int] = {}
        by_ref: dict[str, ProofCertificateNodeV2] = {}
        for node in nodes:
            if not isinstance(node, ProofCertificateNodeV2):
                issues.append("PROOF_CERTIFICATE_V2_NODE_TYPE_INVALID")
                continue
            issues.extend(node.validate())
            if len(node.input_node_refs) > 16:
                issues.append("PROOF_CERTIFICATE_V2_FAN_IN_EXCEEDED")
            if any(ref not in seen for ref in node.input_node_refs):
                issues.append("PROOF_CERTIFICATE_V2_DAG_NOT_TOPOLOGICAL")
            node_depth = 1 + max((depth.get(ref, 0) for ref in node.input_node_refs), default=0)
            depth[node.node_ref] = node_depth
            if node_depth > 64:
                issues.append("PROOF_CERTIFICATE_V2_DEPTH_EXCEEDED")
            if not isinstance(node.node_ref, str):
                continue
            seen.add(node.node_ref)
            by_ref[node.node_ref] = node
            evidence.update(node.evidence_refs)
            assumptions.update(node.assumption_refs)
        if _sha256(self.rule_protocol_digest) and nodes and all(
            isinstance(node, ProofCertificateNodeV2) and not node.validate()
            for node in nodes
        ):
            if self.rule_protocol_digest != rule_protocol_digest_v2(nodes):
                issues.append("PROOF_CERTIFICATE_V2_RULE_PROTOCOL_DIGEST_MISMATCH")
        if not _ref(self.root_node_ref, "proof-node:") or not nodes or self.root_node_ref not in seen:
            issues.append("PROOF_CERTIFICATE_V2_ROOT_INVALID")
        elif not all(isinstance(node, ProofCertificateNodeV2) for node in nodes):
            issues.append("PROOF_CERTIFICATE_V2_NODE_TYPE_INVALID")
        elif any(node.validate() for node in nodes):
            issues.append("PROOF_CERTIFICATE_V2_DAG_NODE_INVALID")
        elif nodes[-1].node_ref != self.root_node_ref:
            issues.append("PROOF_CERTIFICATE_V2_ROOT_MUST_BE_LAST")
        elif set(by_ref) != seen or any(
            ref not in by_ref
            for node in nodes for ref in node.input_node_refs
        ):
            issues.append("PROOF_CERTIFICATE_V2_DAG_INVALID")
        else:
            reachable: set[str] = set()
            pending = [self.root_node_ref]
            while pending:
                current = pending.pop()
                if current in reachable:
                    continue
                reachable.add(current)
                pending.extend(by_ref[current].input_node_refs)
            if reachable != seen:
                issues.append("PROOF_CERTIFICATE_V2_DAG_DISCONNECTED")
        if not _canonical_refs(self.evidence_refs):
            issues.append("PROOF_CERTIFICATE_V2_CERT_EVIDENCE_REFS_INVALID")
        elif set(self.evidence_refs) != evidence:
            issues.append("PROOF_CERTIFICATE_V2_EVIDENCE_SET_MISMATCH")
        if not _canonical_refs(self.assumption_refs):
            issues.append("PROOF_CERTIFICATE_V2_CERT_ASSUMPTION_REFS_INVALID")
        elif set(self.assumption_refs) != assumptions:
            issues.append("PROOF_CERTIFICATE_V2_ASSUMPTION_SET_MISMATCH")
        if not _canonical_refs(self.dependency_refs) or self.dependency_refs:
            issues.append("PROOF_CERTIFICATE_V2_EXTERNAL_DEPENDENCIES_UNSUPPORTED")
        try:
            created = datetime.fromisoformat(self.created_at.replace("Z", "+00:00"))
            if created.tzinfo is None:
                issues.append("PROOF_CERTIFICATE_V2_CREATED_AT_MUST_BE_AWARE")
        except (AttributeError, TypeError, ValueError):
            issues.append("PROOF_CERTIFICATE_V2_CREATED_AT_INVALID")
        return tuple(sorted(set(issues)))

    def to_payload(self) -> dict[str, Any]:
        issues = self.validate()
        if issues:
            raise ValueError("PROOF_CERTIFICATE_V2_INVALID|" + "|".join(issues))
        payload = self.body()
        payload["certificate_digest"] = self.certificate_digest
        payload["certificate_ref"] = self.certificate_ref
        return payload

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> "ProofCertificateV2":
        if not isinstance(payload, Mapping):
            raise ValueError("PROOF_CERTIFICATE_V2_PAYLOAD_INVALID")
        values = dict(payload)
        expected_digest = values.pop("certificate_digest", None)
        expected_ref = values.pop("certificate_ref", None)
        expected_fields = {
            "schema_version", "proof_ref", "scope_digest", "rule_protocol_digest",
            "root_node_ref", "nodes", "evidence_refs", "assumption_refs",
            "dependency_refs", "created_at",
        }
        if set(values) != expected_fields or not isinstance(values.get("nodes"), list):
            raise ValueError("PROOF_CERTIFICATE_V2_PAYLOAD_FIELDS_INVALID")
        nodes = []
        node_fields = {
            "node_ref", "rule_ref", "rule_version", "rule_digest",
            "input_node_refs", "input_slot_refs", "claim_ref", "evidence_refs",
            "assumption_refs", "output_structure", "output_digest",
        }
        for raw in values["nodes"]:
            if not isinstance(raw, Mapping) or set(raw) != node_fields:
                raise ValueError("PROOF_CERTIFICATE_V2_NODE_PAYLOAD_FIELDS_INVALID")
            node_values = dict(raw)
            for name in ("input_node_refs", "input_slot_refs", "evidence_refs", "assumption_refs"):
                if not isinstance(node_values.get(name), list):
                    raise ValueError("PROOF_CERTIFICATE_V2_NODE_PAYLOAD_ARRAY_INVALID")
                node_values[name] = tuple(node_values[name])
            nodes.append(ProofCertificateNodeV2(**node_values))
        values["nodes"] = tuple(nodes)
        for name in ("evidence_refs", "assumption_refs", "dependency_refs"):
            if not isinstance(values.get(name), list):
                raise ValueError("PROOF_CERTIFICATE_V2_PAYLOAD_ARRAY_INVALID")
            values[name] = tuple(values[name])
        certificate = cls(**values)
        issues = certificate.validate()
        if issues:
            raise ValueError("PROOF_CERTIFICATE_V2_INVALID|" + "|".join(issues))
        if expected_digest != certificate.certificate_digest or expected_ref != certificate.certificate_ref:
            raise ValueError("PROOF_CERTIFICATE_V2_CONTENT_ADDRESS_MISMATCH")
        return certificate
