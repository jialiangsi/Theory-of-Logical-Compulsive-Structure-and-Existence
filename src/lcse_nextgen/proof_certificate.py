"""Content-addressed structural proof certificate model (lcse-proof-cert/1)."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
import json
from typing import Any

from .eag_ps import digest


def _is_ref(value: object, prefix: str | None = None) -> bool:
    if not isinstance(value, str) or not value.strip() or len(value) > 512:
        return False
    if any(ord(ch) < 32 for ch in value) or any(ch.isspace() for ch in value):
        return False
    return prefix is None or value.startswith(prefix)


def _json_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("PROOF_CERTIFICATE_NONFINITE_NUMBER")
        return value
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("PROOF_CERTIFICATE_MAPPING_KEY_INVALID")
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    raise ValueError("PROOF_CERTIFICATE_VALUE_NOT_JSON")


def _valid_digest(value: object) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


def _canonical_refs(values: object) -> bool:
    return (
        isinstance(values, tuple)
        and all(_is_ref(item) for item in values)
        and values == tuple(sorted(set(values)))
    )


def rule_protocol_digest_for_nodes(nodes: tuple["ProofCertificateNode", ...]) -> str:
    if not isinstance(nodes, tuple) or not nodes or any(
        not isinstance(node, ProofCertificateNode) or node.validate()
        for node in nodes
    ):
        raise ValueError("PROOF_CERTIFICATE_RULE_BINDINGS_INVALID")
    bindings = sorted({
        (node.rule_ref, node.rule_version, node.rule_digest) for node in nodes
    })
    return digest([
        {"rule_ref": rule_ref, "rule_version": rule_version, "rule_digest": rule_digest}
        for rule_ref, rule_version, rule_digest in bindings
    ])


@dataclass(frozen=True)
class ProofCertificateNode:
    node_ref: str
    rule_ref: str
    rule_version: str
    input_node_refs: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    assumption_refs: tuple[str, ...]
    output_structure: Mapping[str, Any]
    output_digest: str
    rule_digest: str = ""

    def body(self) -> dict:
        return {
            "node_ref": self.node_ref,
            "rule_ref": self.rule_ref,
            "rule_version": self.rule_version,
            "rule_digest": self.rule_digest,
            "input_node_refs": list(self.input_node_refs),
            "evidence_refs": list(self.evidence_refs),
            "assumption_refs": list(self.assumption_refs),
            "output_structure": _json_value(self.output_structure),
            "output_digest": self.output_digest,
        }

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not _is_ref(self.node_ref, "proof-node:"):
            issues.append("PROOF_CERTIFICATE_NODE_REF_INVALID")
        if not _is_ref(self.rule_ref, "rule:") or not _is_ref(self.rule_version):
            issues.append("PROOF_CERTIFICATE_RULE_BINDING_INVALID")
        if not _valid_digest(self.rule_digest):
            issues.append("PROOF_CERTIFICATE_RULE_DIGEST_INVALID")
        if (
            not isinstance(self.input_node_refs, tuple)
            or any(not _is_ref(ref, "proof-node:") for ref in self.input_node_refs)
            or len(self.input_node_refs) != len(set(self.input_node_refs))
        ):
            issues.append("PROOF_CERTIFICATE_INPUT_NODE_REFS_INVALID")
        if not _canonical_refs(self.evidence_refs):
            issues.append("PROOF_CERTIFICATE_NODE_EVIDENCE_REFS_INVALID")
        if not _canonical_refs(self.assumption_refs):
            issues.append("PROOF_CERTIFICATE_NODE_ASSUMPTION_REFS_INVALID")
        if not isinstance(self.output_structure, Mapping) or not self.output_structure:
            issues.append("PROOF_CERTIFICATE_OUTPUT_STRUCTURE_REQUIRED")
        else:
            try:
                output = _json_value(self.output_structure)
                if not _valid_digest(self.output_digest) or digest(output) != self.output_digest:
                    issues.append("PROOF_CERTIFICATE_OUTPUT_DIGEST_MISMATCH")
            except (TypeError, ValueError):
                issues.append("PROOF_CERTIFICATE_OUTPUT_STRUCTURE_NOT_CANONICAL")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class ProofCertificate:
    proof_ref: str
    scope_digest: str
    root_node_ref: str
    nodes: tuple[ProofCertificateNode, ...]
    evidence_refs: tuple[str, ...]
    assumption_refs: tuple[str, ...]
    created_at: str
    dependency_refs: tuple[str, ...] = ()
    rule_protocol_digest: str = ""
    schema_version: str = "lcse-proof-cert/1"

    def body(self) -> dict:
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
        issues = []
        if self.schema_version != "lcse-proof-cert/1":
            issues.append("PROOF_CERTIFICATE_SCHEMA_UNSUPPORTED")
        if not _is_ref(self.proof_ref, "proof:"):
            issues.append("PROOF_CERTIFICATE_PROOF_REF_INVALID")
        if not _valid_digest(self.scope_digest):
            issues.append("PROOF_CERTIFICATE_SCOPE_DIGEST_INVALID")
        if not _valid_digest(self.rule_protocol_digest):
            issues.append("PROOF_CERTIFICATE_RULE_PROTOCOL_DIGEST_INVALID")
        if not isinstance(self.nodes, tuple) or not 1 <= len(self.nodes) <= 10000:
            issues.append("PROOF_CERTIFICATE_NODE_BUDGET_INVALID")
            nodes = ()
        else:
            nodes = self.nodes
        node_refs = [node.node_ref for node in nodes if isinstance(node, ProofCertificateNode)]
        if len(node_refs) != len(nodes) or len(node_refs) != len(set(node_refs)):
            issues.append("PROOF_CERTIFICATE_NODE_REFS_NOT_UNIQUE")
        seen = set()
        node_evidence = set()
        node_assumptions = set()
        for node in nodes:
            if not isinstance(node, ProofCertificateNode):
                issues.append("PROOF_CERTIFICATE_NODE_TYPE_INVALID")
                continue
            issues.extend(node.validate())
            if any(ref not in seen for ref in node.input_node_refs):
                issues.append("PROOF_CERTIFICATE_DAG_NOT_TOPOLOGICAL")
            seen.add(node.node_ref)
            node_evidence.update(node.evidence_refs)
            node_assumptions.update(node.assumption_refs)
        if _valid_digest(self.rule_protocol_digest) and nodes and all(
            isinstance(node, ProofCertificateNode) and not node.validate()
            for node in nodes
        ):
            if self.rule_protocol_digest != rule_protocol_digest_for_nodes(nodes):
                issues.append("PROOF_CERTIFICATE_RULE_PROTOCOL_DIGEST_MISMATCH")
        if not _is_ref(self.root_node_ref, "proof-node:") or not nodes or self.root_node_ref not in seen:
            issues.append("PROOF_CERTIFICATE_ROOT_NODE_INVALID")
        elif not all(isinstance(node, ProofCertificateNode) for node in nodes):
            issues.append("PROOF_CERTIFICATE_NODE_TYPE_INVALID")
        elif nodes[-1].node_ref != self.root_node_ref:
            issues.append("PROOF_CERTIFICATE_ROOT_MUST_BE_LAST")
        else:
            by_ref = {node.node_ref: node for node in nodes}
            reachable = set()
            pending = [self.root_node_ref]
            while pending:
                current = pending.pop()
                if current in reachable:
                    continue
                reachable.add(current)
                pending.extend(by_ref[current].input_node_refs)
            if reachable != seen:
                issues.append("PROOF_CERTIFICATE_DAG_HAS_DISCONNECTED_NODES")
        if not _canonical_refs(self.evidence_refs):
            issues.append("PROOF_CERTIFICATE_EVIDENCE_REFS_INVALID")
        elif set(self.evidence_refs) != node_evidence:
            issues.append("PROOF_CERTIFICATE_EVIDENCE_SET_MISMATCH")
        if not _canonical_refs(self.assumption_refs):
            issues.append("PROOF_CERTIFICATE_ASSUMPTION_REFS_INVALID")
        elif set(self.assumption_refs) != node_assumptions:
            issues.append("PROOF_CERTIFICATE_ASSUMPTION_SET_MISMATCH")
        if not _canonical_refs(self.dependency_refs):
            issues.append("PROOF_CERTIFICATE_DEPENDENCY_REFS_INVALID")
        try:
            created = datetime.fromisoformat(self.created_at.replace("Z", "+00:00"))
            if created.tzinfo is None:
                issues.append("PROOF_CERTIFICATE_CREATED_AT_MUST_BE_AWARE")
        except (AttributeError, TypeError, ValueError):
            issues.append("PROOF_CERTIFICATE_CREATED_AT_INVALID")
        return tuple(sorted(set(issues)))

    def to_payload(self) -> dict:
        issues = self.validate()
        if issues:
            raise ValueError("PROOF_CERTIFICATE_INVALID|" + "|".join(issues))
        payload = self.body()
        payload["certificate_digest"] = self.certificate_digest
        payload["certificate_ref"] = self.certificate_ref
        return payload

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> "ProofCertificate":
        if not isinstance(payload, Mapping):
            raise ValueError("PROOF_CERTIFICATE_PAYLOAD_INVALID")
        values = dict(payload)
        expected_digest = values.pop("certificate_digest", None)
        expected_ref = values.pop("certificate_ref", None)
        nodes = values.get("nodes")
        if not isinstance(nodes, list):
            raise ValueError("PROOF_CERTIFICATE_NODES_INVALID")
        values["nodes"] = tuple(
            ProofCertificateNode(
                **{
                    **node,
                    "input_node_refs": tuple(node.get("input_node_refs", ())),
                    "evidence_refs": tuple(node.get("evidence_refs", ())),
                    "assumption_refs": tuple(node.get("assumption_refs", ())),
                }
            )
            for node in nodes if isinstance(node, dict)
        )
        values["evidence_refs"] = tuple(values.get("evidence_refs", ()))
        values["assumption_refs"] = tuple(values.get("assumption_refs", ()))
        values["dependency_refs"] = tuple(values.get("dependency_refs", ()))
        certificate = cls(**values)
        issues = certificate.validate()
        if issues:
            raise ValueError("PROOF_CERTIFICATE_INVALID|" + "|".join(issues))
        if expected_digest != certificate.certificate_digest or expected_ref != certificate.certificate_ref:
            raise ValueError("PROOF_CERTIFICATE_CONTENT_ADDRESS_MISMATCH")
        return certificate


def proof_certificate_from_payload(payload: Mapping[str, Any]):
    """Decode a versioned proof certificate without weakening version validation."""
    if not isinstance(payload, Mapping):
        raise ValueError("PROOF_CERTIFICATE_PAYLOAD_INVALID")
    version = payload.get("schema_version")
    if version == "lcse-proof-cert/2":
        from .proof_certificate_v2 import ProofCertificateV2
        return ProofCertificateV2.from_payload(payload)
    if version == "lcse-proof-cert/1":
        return ProofCertificate.from_payload(payload)
    raise ValueError("PROOF_CERTIFICATE_SCHEMA_UNSUPPORTED")
