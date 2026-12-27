"""Typed, content-addressed compositional proof certificate schema v2."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
import json
from typing import Any

from .eag_ps import digest


P_ID_IDENTITY_NODE_KIND = "P_ID_IDENTITY"
P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND = "P_ID_COUNTERFACTUAL_DENIAL"
FINITE_RULE_NODE_KIND = "FINITE_RULE"
P_ID_IDENTITY_RULE_REF = "rule:lcse.p_id.identity_lock"
P_ID_COUNTERFACTUAL_DENIAL_RULE_REF = "rule:lcse.p_id.counterfactual_denial"
P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION = "1"
P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST = digest({
    "rule_ref": P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
    "rule_version": P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
    "semantics": (
        "recompute target-specific counterfactual P_id projection, verify signed "
        "denial evidence and source revocation, and require a decisive FALSE "
        "source-core predicate using the existing P_id projector"
    ),
})
P_ID_IDENTITY_RULE_VERSION = "1"
P_ID_IDENTITY_RULE_DIGEST = digest({
    "rule_ref": P_ID_IDENTITY_RULE_REF,
    "rule_version": P_ID_IDENTITY_RULE_VERSION,
    "semantics": "verify signed P_id receipt and independently replay its frozen EAG-PS certificate",
})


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
        if len(value) > 16384:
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
    node_kind: str = FINITE_RULE_NODE_KIND

    def body(self) -> dict[str, Any]:
        body = {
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
        if self.node_kind != FINITE_RULE_NODE_KIND:
            body["node_kind"] = self.node_kind
        return body

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if not _ref(self.node_ref, "proof-node:"):
            issues.append("PROOF_CERTIFICATE_V2_NODE_REF_INVALID")
        if not _ref(self.rule_ref, "rule:") or not _ref(self.rule_version):
            issues.append("PROOF_CERTIFICATE_V2_RULE_BINDING_INVALID")
        if not _sha256(self.rule_digest):
            issues.append("PROOF_CERTIFICATE_V2_RULE_DIGEST_INVALID")
        if (
            not isinstance(self.node_kind, str)
            or self.node_kind not in {
                FINITE_RULE_NODE_KIND, P_ID_IDENTITY_NODE_KIND,
                P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
            }
        ):
            issues.append("PROOF_CERTIFICATE_V2_NODE_KIND_UNSUPPORTED")
        if self.node_kind == P_ID_IDENTITY_NODE_KIND:
            if (
                self.rule_ref != P_ID_IDENTITY_RULE_REF
                or self.rule_version != P_ID_IDENTITY_RULE_VERSION
                or self.rule_digest != P_ID_IDENTITY_RULE_DIGEST
                or self.input_node_refs or self.input_slot_refs
                or self.assumption_refs
            ):
                issues.append("PROOF_CERTIFICATE_V2_P_ID_NODE_RULE_BINDING_INVALID")
        if self.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND:
            if (
                self.rule_ref != P_ID_COUNTERFACTUAL_DENIAL_RULE_REF
                or self.rule_version != P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION
                or self.rule_digest != P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST
                or len(self.input_node_refs) != 1 or len(self.input_slot_refs) != 1
                or self.assumption_refs or not self.evidence_refs
            ):
                issues.append("PROOF_CERTIFICATE_V2_P_ID_COUNTERFACTUAL_DENIAL_RULE_BINDING_INVALID")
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
                        or (isinstance(value, str) and len(value) <= (16384 if field == 'counterfactual_contract_payload' else 4096))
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
            if self.node_kind == P_ID_IDENTITY_NODE_KIND:
                assignment = self.output_structure.get("assignment", {})
                required = {
                    "identity_proof_ref", "target_structure_ref", "identity_contract_ref", "receipt_ref",
                    "certificate_ref", "certificate_digest", "projection_digest",
                    "scope_digest", "source_evidence_snapshot_digest",
                    "scope_evidence_snapshot_digest", "rule_snapshot_ref",
                    "rule_snapshot_digest", "candidate_language_digest",
                    "checker_version",
                }
                extended = required | {"selected_predicate_refs_digest"}
                if (
                    not isinstance(assignment, Mapping)
                    or frozenset(assignment) not in {frozenset(required), frozenset(extended)}
                    or (
                        "selected_predicate_refs_digest" in assignment
                        and not _sha256(assignment.get("selected_predicate_refs_digest"))
                    )
                    or self.output_structure.get("effect") != "P_ID_LOCKED_WITHIN_SCOPE"
                    or self.output_structure.get("structure_ref")
                        != "structure:" + str(assignment.get("target_structure_ref", ""))
                    or not _ref(assignment.get("identity_proof_ref"), "proof:p-id:")
                    or not _ref(assignment.get("target_structure_ref"))
                    or not _ref(assignment.get("identity_contract_ref"))
                    or not _ref(assignment.get("receipt_ref"), "p-id-receipt-sha256:")
                    or not _ref(assignment.get("certificate_ref"), "ps-certificate-sha256:")
                    or not _sha256(assignment.get("certificate_digest"))
                    or assignment.get("certificate_ref")
                        != "ps-certificate-sha256:" + str(assignment.get("certificate_digest"))
                    or not _sha256(assignment.get("projection_digest"))
                    or not _sha256(assignment.get("scope_digest"))
                    or not _sha256(assignment.get("source_evidence_snapshot_digest"))
                    or not _sha256(assignment.get("scope_evidence_snapshot_digest"))
                    or not _ref(assignment.get("rule_snapshot_ref"))
                    or not _sha256(assignment.get("rule_snapshot_digest"))
                    or not _sha256(assignment.get("candidate_language_digest"))
                    or not _ref(assignment.get("checker_version"))
                    or not self.evidence_refs
                ):
                    issues.append("PROOF_CERTIFICATE_V2_P_ID_NODE_BINDING_INVALID")
            if self.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND:
                assignment = self.output_structure.get("assignment", {})
                required = {
                    "source_identity_proof_ref", "source_identity_scope_digest",
                    "source_identity_certificate_digest", "source_identity_contract_ref",
                    "source_identity_receipt_ref", "source_ref", "denied_target_ref",
                    "relation_ref", "counterfactual_contract_ref",
                    "counterfactual_contract_payload", "counterfactual_contract_payload_digest",
                    "counterfactual_scope_digest", "counterfactual_evidence_snapshot_digest",
                    "counterfactual_projection_digest", "counterfactual_candidate_language_digest",
                    "counterfactual_selected_predicate_refs_digest",
                    "counterfactual_truth_table_digest", "denial_evidence_refs_digest",
                    "environment_denial_witness_digest", "witness_digest", "checker_version",
                }
                if (
                    not isinstance(assignment, Mapping)
                    or frozenset(assignment) != frozenset(required)
                    or self.output_structure.get("effect") != "P_ID_COUNTERFACTUAL_DENIAL_PROVEN"
                    or assignment.get("source_ref") == assignment.get("denied_target_ref")
                    or self.output_structure.get("structure_ref")
                        != "structure:" + str(assignment.get("source_ref", ""))
                    or not _ref(assignment.get("source_identity_proof_ref"), "proof:p-id:")
                    or not _sha256(assignment.get("source_identity_scope_digest"))
                    or not _sha256(assignment.get("source_identity_certificate_digest"))
                    or not _ref(assignment.get("source_identity_contract_ref"), "ps-identity-contract-sha256:")
                    or not _ref(assignment.get("source_identity_receipt_ref"), "p-id-receipt-sha256:")
                    or not _ref(assignment.get("source_ref"))
                    or not _ref(assignment.get("denied_target_ref"))
                    or not _ref(assignment.get("relation_ref"), "relation:")
                    or not _ref(assignment.get("counterfactual_contract_ref"), "ps-identity-contract-sha256:")
                    or not _sha256(assignment.get("counterfactual_contract_payload_digest"))
                    or digest(assignment.get("counterfactual_contract_payload", ""))
                        != assignment.get("counterfactual_contract_payload_digest")
                    or not _sha256(assignment.get("counterfactual_scope_digest"))
                    or not _sha256(assignment.get("counterfactual_evidence_snapshot_digest"))
                    or not _sha256(assignment.get("counterfactual_projection_digest"))
                    or not _sha256(assignment.get("counterfactual_candidate_language_digest"))
                    or not _sha256(assignment.get("counterfactual_selected_predicate_refs_digest"))
                    or not _sha256(assignment.get("counterfactual_truth_table_digest"))
                    or not _sha256(assignment.get("denial_evidence_refs_digest"))
                    or not _sha256(assignment.get("environment_denial_witness_digest"))
                    or not _sha256(assignment.get("witness_digest"))
                    or not _ref(assignment.get("checker_version"))
                ):
                    issues.append("PROOF_CERTIFICATE_V2_P_ID_COUNTERFACTUAL_DENIAL_BINDING_INVALID")
                else:
                    try:
                        contract_payload = json.loads(assignment.get("counterfactual_contract_payload", ""))
                        canonical_payload = json.dumps(
                            contract_payload, sort_keys=True, separators=(",", ":"),
                            ensure_ascii=False, allow_nan=False,
                        )
                    except (TypeError, ValueError):
                        contract_payload = None
                        canonical_payload = ""
                    if (
                        not isinstance(contract_payload, Mapping)
                        or canonical_payload != assignment.get("counterfactual_contract_payload")
                        or contract_payload.get("contract_ref") != assignment.get("counterfactual_contract_ref")
                        or not isinstance(contract_payload.get("signature"), str)
                        or not contract_payload.get("signature")
                    ):
                        issues.append("PROOF_CERTIFICATE_V2_P_ID_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID")
        return tuple(sorted(set(issues)))


def rule_protocol_digest_v2(nodes: tuple[ProofCertificateNodeV2, ...]) -> str:
    if not isinstance(nodes, tuple) or not nodes or any(
        not isinstance(node, ProofCertificateNodeV2) or node.validate()
        for node in nodes
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_RULE_BINDINGS_INVALID")
    include_node_kind = any(node.node_kind != FINITE_RULE_NODE_KIND for node in nodes)
    bindings = sorted({
        (
            node.node_kind, node.rule_ref, node.rule_version, node.rule_digest,
        ) if include_node_kind else (
            node.rule_ref, node.rule_version, node.rule_digest,
        )
        for node in nodes
    })
    if include_node_kind:
        return digest([
            {
                "node_kind": node_kind, "rule_ref": rule_ref,
                "rule_version": version, "rule_digest": rule_digest,
            }
            for node_kind, rule_ref, version, rule_digest in bindings
        ])
    return digest([
        {"rule_ref": rule_ref, "rule_version": version, "rule_digest": rule_digest}
        for rule_ref, version, rule_digest in bindings
    ])





def build_p_id_identity_certificate_v2(
    *,
    proof_ref: str,
    identity_proof_ref: str,
    scope_digest: str,
    claim_ref: str,
    evidence_refs: tuple[str, ...],
    target_structure_ref: str,
    identity_contract_ref: str,
    receipt_ref: str,
    certificate_ref: str,
    certificate_digest: str,
    projection_digest: str,
    source_evidence_snapshot_digest: str,
    scope_evidence_snapshot_digest: str,
    rule_snapshot_ref: str,
    rule_snapshot_digest: str,
    candidate_language_digest: str,
    checker_version: str,
    created_at: str,
    selected_predicate_refs: tuple[str, ...] | None = None,
) -> ProofCertificateV2:
    """Wrap a separately certified P_id proof as a typed compositional DAG leaf.

    The node is only a typed binding. Its truth is established by the dedicated
    P_id replay verifier, never by trusting the output assignment.
    """
    if not _canonical_refs(evidence_refs) or not evidence_refs:
        raise ValueError("PROOF_CERTIFICATE_V2_P_ID_EVIDENCE_REFS_INVALID")
    assignment = {
        "identity_proof_ref": identity_proof_ref,
        "target_structure_ref": target_structure_ref,
        "identity_contract_ref": identity_contract_ref,
        "receipt_ref": receipt_ref,
        "certificate_ref": certificate_ref,
        "certificate_digest": certificate_digest,
        "projection_digest": projection_digest,
        "scope_digest": scope_digest,
        "source_evidence_snapshot_digest": source_evidence_snapshot_digest,
        "scope_evidence_snapshot_digest": scope_evidence_snapshot_digest,
        "rule_snapshot_ref": rule_snapshot_ref,
        "rule_snapshot_digest": rule_snapshot_digest,
        "candidate_language_digest": candidate_language_digest,
        "checker_version": checker_version,
    }
    if selected_predicate_refs is not None:
        if not _canonical_refs(selected_predicate_refs) or not selected_predicate_refs:
            raise ValueError("PROOF_CERTIFICATE_V2_P_ID_SELECTED_PREDICATES_INVALID")
        assignment["selected_predicate_refs_digest"] = digest(selected_predicate_refs)
    output = {
        "structure_ref": "structure:" + target_structure_ref,
        "assignment": assignment,
        "effect": "P_ID_LOCKED_WITHIN_SCOPE",
    }
    node_material = {
        "node_kind": P_ID_IDENTITY_NODE_KIND,
        "rule_ref": P_ID_IDENTITY_RULE_REF,
        "rule_version": P_ID_IDENTITY_RULE_VERSION,
        "rule_digest": P_ID_IDENTITY_RULE_DIGEST,
        "claim_ref": claim_ref,
        "evidence_refs": list(denial_evidence_refs),
        "output_structure": _json_value(output),
    }
    node_ref = "proof-node:p-id:" + digest(node_material)
    node = ProofCertificateNodeV2(
        node_ref=node_ref,
        rule_ref=P_ID_IDENTITY_RULE_REF,
        rule_version=P_ID_IDENTITY_RULE_VERSION,
        rule_digest=P_ID_IDENTITY_RULE_DIGEST,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref=claim_ref,
        evidence_refs=denial_evidence_refs,
        assumption_refs=(),
        output_structure=output,
        output_digest=digest(output),
        node_kind=P_ID_IDENTITY_NODE_KIND,
    )
    nodes = (node,)
    certificate = ProofCertificateV2(
        proof_ref=proof_ref,
        scope_digest=scope_digest,
        root_node_ref=node_ref,
        nodes=nodes,
        evidence_refs=node.evidence_refs,
        assumption_refs=(),
        created_at=created_at,
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )
    issues = certificate.validate()
    if issues:
        raise ValueError("PROOF_CERTIFICATE_V2_P_ID_BUILD_INVALID|" + "|".join(issues))
    return certificate


def build_p_id_counterfactual_denial_certificate_v2(
    *,
    proof_ref: str,
    scope_digest: str,
    source_identity_certificate: ProofCertificateV2,
    relation_ref: str,
    denied_target_ref: str,
    counterfactual_contract_ref: str,
    counterfactual_contract_payload: Mapping[str, Any],
    counterfactual_scope_digest: str,
    counterfactual_evidence_snapshot_digest: str,
    counterfactual_projection_digest: str,
    candidate_language_digest: str,
    selected_predicate_refs: tuple[str, ...],
    truth_table_digest: str,
    denial_evidence_refs: tuple[str, ...],
    evidence_refs: tuple[str, ...],
    witness_body: Mapping[str, Any],
    checker_version: str,
    p_id_reference_rule_digest: str,
    created_at: str,
) -> ProofCertificateV2:
    """Build a counterfactual-denial root over an independently referenced P_id receipt."""
    source_issues = source_identity_certificate.validate()
    if source_issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_CERTIFICATE_INVALID|"
            + "|".join(source_issues)
        )
    if (
        len(source_identity_certificate.nodes) != 1
        or source_identity_certificate.nodes[0].node_kind != P_ID_IDENTITY_NODE_KIND
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_IDENTITY_NODE_REQUIRED")
    identity_node = source_identity_certificate.nodes[0]
    identity_assignment = identity_node.output_structure["assignment"]
    if "selected_predicate_refs_digest" not in identity_assignment:
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_SELECTION_DIGEST_REQUIRED")
    if (
        not _canonical_refs(selected_predicate_refs) or not selected_predicate_refs
        or digest(selected_predicate_refs) != identity_assignment["selected_predicate_refs_digest"]
        or candidate_language_digest != identity_assignment["candidate_language_digest"]
        or not _canonical_refs(denial_evidence_refs) or not denial_evidence_refs
        or not _canonical_refs(evidence_refs) or not evidence_refs
        or not set(identity_node.evidence_refs).issubset(evidence_refs)
        or not set(denial_evidence_refs).issubset(evidence_refs)
        or not isinstance(witness_body, Mapping)
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_BINDING_INVALID")
    witness_payload = {
        key: value for key, value in witness_body.items() if key != "witness_digest"
    }
    if (
        digest(witness_payload) != witness_body.get("witness_digest")
        or witness_body.get("source_ref") != identity_assignment["target_structure_ref"]
        or witness_body.get("target_ref") != denied_target_ref
        or witness_body.get("counterfactual_contract_ref") != counterfactual_contract_ref
        or witness_body.get("counterfactual_scope_digest") != counterfactual_scope_digest
        or witness_body.get("counterfactual_evidence_snapshot_digest")
            != counterfactual_evidence_snapshot_digest
        or witness_body.get("counterfactual_projection_digest")
            != counterfactual_projection_digest
        or witness_body.get("candidate_language_digest") != candidate_language_digest
        or tuple(witness_body.get("selected_predicate_refs", ())) != selected_predicate_refs
        or tuple(witness_body.get("denial_evidence_refs", ())) != denial_evidence_refs
        or digest(witness_body.get("truth_table", ())) != truth_table_digest
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_WITNESS_BINDING_INVALID")
    source_ref = identity_assignment["target_structure_ref"]
    selected_digest = identity_assignment["selected_predicate_refs_digest"]
    if not _sha256(p_id_reference_rule_digest):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_P_ID_REFERENCE_RULE_DIGEST_INVALID")
    if not _ref(identity_assignment.get("identity_contract_ref"), "ps-identity-contract-sha256:"):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_CONTRACT_REF_INVALID")
    if not _ref(counterfactual_contract_ref, "ps-identity-contract-sha256:"):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_REF_INVALID")
    if (
        not isinstance(counterfactual_contract_payload, Mapping)
        or counterfactual_contract_payload.get("contract_ref") != counterfactual_contract_ref
        or not isinstance(counterfactual_contract_payload.get("signature"), str)
        or not counterfactual_contract_payload.get("signature")
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID")
    try:
        counterfactual_contract_payload_json = json.dumps(
            dict(counterfactual_contract_payload), sort_keys=True,
            separators=(",", ":"), ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID") from None
    if len(counterfactual_contract_payload_json) > 16384:
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_TOO_LARGE")
    reference_assignment = {
        "proof_ref": identity_assignment["identity_proof_ref"],
        "source_kind": "P_ID_RECEIPT",
        "participant_ref": source_ref,
        "source_scope_digest": identity_assignment["scope_digest"],
        "source_certificate_digest": identity_assignment["certificate_digest"],
        "source_contract_ref": identity_assignment["identity_contract_ref"],
        "source_receipt_ref": identity_assignment["receipt_ref"],
    }
    reference_output = {
        "structure_ref": "structure:proof-reference",
        "assignment": reference_assignment,
        "effect": "ECOLOGICAL_PROOF_REFERENCE:" + identity_assignment["identity_proof_ref"] + ":PROVEN",
    }
    reference_material = {
        "rule_ref": "rule:lcse.ecological.proof_reference.p_id",
        "rule_version": "1.0.0",
        "rule_digest": p_id_reference_rule_digest,
        "input_node_refs": [],
        "input_slot_refs": [],
        "claim_ref": identity_node.claim_ref,
        "evidence_refs": [],
        "assumption_refs": [],
        "output_structure": _json_value(reference_output),
        "node_kind": FINITE_RULE_NODE_KIND,
    }
    reference_node_ref = "proof-node:p-id-reference:" + digest(reference_material)
    reference_node = ProofCertificateNodeV2(
        node_ref=reference_node_ref,
        rule_ref="rule:lcse.ecological.proof_reference.p_id",
        rule_version="1.0.0",
        rule_digest=p_id_reference_rule_digest,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref=identity_node.claim_ref,
        evidence_refs=(),
        assumption_refs=(),
        output_structure=reference_output,
        output_digest=digest(reference_output),
        node_kind=FINITE_RULE_NODE_KIND,
    )
    assignment = {
        "source_identity_proof_ref": identity_assignment["identity_proof_ref"],
        "source_identity_scope_digest": identity_assignment["scope_digest"],
        "source_identity_certificate_digest": identity_assignment["certificate_digest"],
        "source_identity_contract_ref": identity_assignment["identity_contract_ref"],
        "source_identity_receipt_ref": identity_assignment["receipt_ref"],
        "source_ref": source_ref,
        "denied_target_ref": denied_target_ref,
        "relation_ref": relation_ref,
        "counterfactual_contract_ref": counterfactual_contract_ref,
        "counterfactual_contract_payload": counterfactual_contract_payload_json,
        "counterfactual_contract_payload_digest": digest(counterfactual_contract_payload_json),
        "counterfactual_scope_digest": counterfactual_scope_digest,
        "counterfactual_evidence_snapshot_digest": counterfactual_evidence_snapshot_digest,
        "counterfactual_projection_digest": counterfactual_projection_digest,
        "counterfactual_candidate_language_digest": candidate_language_digest,
        "counterfactual_selected_predicate_refs_digest": selected_digest,
        "counterfactual_truth_table_digest": truth_table_digest,
        "denial_evidence_refs_digest": digest(denial_evidence_refs),
        "environment_denial_witness_digest": digest(dict(witness_body)),
        "witness_digest": witness_body["witness_digest"],
        "checker_version": checker_version,
    }
    output = {
        "structure_ref": "structure:" + source_ref,
        "assignment": assignment,
        "effect": "P_ID_COUNTERFACTUAL_DENIAL_PROVEN",
    }
    node_material = {
        "node_kind": P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
        "rule_ref": P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
        "rule_version": P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
        "rule_digest": P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
        "input_node_refs": [reference_node.node_ref],
        "input_slot_refs": ["slot:p-id-counterfactual-denial:source-identity"],
        "claim_ref": identity_node.claim_ref,
        "evidence_refs": list(evidence_refs),
        "output_structure": _json_value(output),
    }
    node_ref = "proof-node:p-id-counterfactual-denial:" + digest(node_material)
    node = ProofCertificateNodeV2(
        node_ref=node_ref,
        rule_ref=P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
        rule_version=P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
        rule_digest=P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
        input_node_refs=(reference_node.node_ref,),
        input_slot_refs=("slot:p-id-counterfactual-denial:source-identity",),
        claim_ref=identity_node.claim_ref,
        evidence_refs=evidence_refs,
        assumption_refs=(),
        output_structure=output,
        output_digest=digest(output),
        node_kind=P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
    )
    nodes = (reference_node, node)
    node_issues = tuple(
        f"{item.node_ref}:{','.join(item.validate())}"
        for item in nodes if item.validate()
    )
    if node_issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_NODE_INVALID|" + "|".join(node_issues)
        )
    certificate = ProofCertificateV2(
        proof_ref=proof_ref,
        scope_digest=scope_digest,
        root_node_ref=node_ref,
        nodes=nodes,
        evidence_refs=evidence_refs,
        assumption_refs=(),
        created_at=created_at,
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )
    issues = certificate.validate()
    if issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_DENIAL_BUILD_INVALID|"
            + "|".join(issues)
        )
    return certificate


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
        for node in nodes:
            if not isinstance(node, ProofCertificateNodeV2) or node.node_kind != P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND:
                continue
            parent = by_ref.get(node.input_node_refs[0]) if node.input_node_refs else None
            parent_assignment = (
                parent.output_structure.get("assignment", {})
                if parent is not None else {}
            )
            assignment = node.output_structure.get("assignment", {})
            if (
                parent is None
                or parent.node_kind != FINITE_RULE_NODE_KIND
                or parent.rule_ref != "rule:lcse.ecological.proof_reference.p_id"
                or parent.output_structure.get("structure_ref") != "structure:proof-reference"
                or parent.output_structure.get("effect")
                    != "ECOLOGICAL_PROOF_REFERENCE:" + assignment.get("source_identity_proof_ref", "") + ":PROVEN"
                or parent_assignment.get("source_kind") != "P_ID_RECEIPT"
                or parent_assignment.get("proof_ref") != assignment.get("source_identity_proof_ref")
                or parent_assignment.get("participant_ref") != assignment.get("source_ref")
                or parent_assignment.get("source_contract_ref") == ""
                or parent_assignment.get("source_receipt_ref") == ""
                or parent_assignment.get("source_scope_digest")
                    != assignment.get("source_identity_scope_digest")
                or parent_assignment.get("source_certificate_digest")
                    != assignment.get("source_identity_certificate_digest")
                or parent_assignment.get("source_contract_ref")
                    != assignment.get("source_identity_contract_ref")
                or parent_assignment.get("source_receipt_ref")
                    != assignment.get("source_identity_receipt_ref")
            ):
                issues.append("PROOF_CERTIFICATE_V2_P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_INPUT_INVALID")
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
            if (
                not isinstance(raw, Mapping)
                or set(raw) not in (node_fields, node_fields | {"node_kind"})
            ):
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
        return certificatedef build_p_id_counterfactual_denial_certificate_v2(
    *,
    proof_ref: str,
    scope_digest: str,
    source_identity_certificate: ProofCertificateV2,
    relation_ref: str,
    denied_target_ref: str,
    counterfactual_contract_ref: str,
    counterfactual_contract_payload: Mapping[str, Any],
    counterfactual_scope_digest: str,
    counterfactual_evidence_snapshot_digest: str,
    counterfactual_projection_digest: str,
    candidate_language_digest: str,
    selected_predicate_refs: tuple[str, ...],
    truth_table_digest: str,
    denial_evidence_refs: tuple[str, ...],
    evidence_refs: tuple[str, ...],
    witness_body: Mapping[str, Any],
    checker_version: str,
    p_id_reference_rule_digest: str,
    created_at: str,
) -> ProofCertificateV2:
    """Build a counterfactual-denial root over an independently referenced P_id receipt."""
    source_issues = source_identity_certificate.validate()
    if source_issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_CERTIFICATE_INVALID|"
            + "|".join(source_issues)
        )
    if (
        len(source_identity_certificate.nodes) != 1
        or source_identity_certificate.nodes[0].node_kind != P_ID_IDENTITY_NODE_KIND
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_IDENTITY_NODE_REQUIRED")
    identity_node = source_identity_certificate.nodes[0]
    identity_assignment = identity_node.output_structure["assignment"]
    if "selected_predicate_refs_digest" not in identity_assignment:
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_SELECTION_DIGEST_REQUIRED")
    if (
        not _canonical_refs(selected_predicate_refs) or not selected_predicate_refs
        or digest(selected_predicate_refs) != identity_assignment["selected_predicate_refs_digest"]
        or candidate_language_digest != identity_assignment["candidate_language_digest"]
        or not _canonical_refs(denial_evidence_refs) or not denial_evidence_refs
        or not _canonical_refs(evidence_refs) or not evidence_refs
        or not set(identity_node.evidence_refs).issubset(evidence_refs)
        or not set(denial_evidence_refs).issubset(evidence_refs)
        or not isinstance(witness_body, Mapping)
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_BINDING_INVALID")
    witness_payload = {
        key: value for key, value in witness_body.items() if key != "witness_digest"
    }
    if (
        digest(witness_payload) != witness_body.get("witness_digest")
        or witness_body.get("source_ref") != identity_assignment["target_structure_ref"]
        or witness_body.get("target_ref") != denied_target_ref
        or witness_body.get("counterfactual_contract_ref") != counterfactual_contract_ref
        or witness_body.get("counterfactual_scope_digest") != counterfactual_scope_digest
        or witness_body.get("counterfactual_evidence_snapshot_digest")
            != counterfactual_evidence_snapshot_digest
        or witness_body.get("counterfactual_projection_digest")
            != counterfactual_projection_digest
        or witness_body.get("candidate_language_digest") != candidate_language_digest
        or tuple(witness_body.get("selected_predicate_refs", ())) != selected_predicate_refs
        or tuple(witness_body.get("denial_evidence_refs", ())) != denial_evidence_refs
        or digest(witness_body.get("truth_table", ())) != truth_table_digest
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_WITNESS_BINDING_INVALID")
    source_ref = identity_assignment["target_structure_ref"]
    selected_digest = identity_assignment["selected_predicate_refs_digest"]
    if not _sha256(p_id_reference_rule_digest):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_P_ID_REFERENCE_RULE_DIGEST_INVALID")
    if not _ref(identity_assignment.get("identity_contract_ref"), "ps-identity-contract-sha256:"):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_CONTRACT_REF_INVALID")
    if not _ref(counterfactual_contract_ref, "ps-identity-contract-sha256:"):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_REF_INVALID")
    if (
        not isinstance(counterfactual_contract_payload, Mapping)
        or counterfactual_contract_payload.get("contract_ref") != counterfactual_contract_ref
        or not isinstance(counterfactual_contract_payload.get("signature"), str)
        or not counterfactual_contract_payload.get("signature")
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID")
    try:
        counterfactual_contract_payload_json = json.dumps(
            dict(counterfactual_contract_payload), sort_keys=True,
            separators=(",", ":"), ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID") from None
    if len(counterfactual_contract_payload_json) > 16384:
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_TOO_LARGE")
    reference_assignment = {
        "proof_ref": identity_assignment["identity_proof_ref"],
        "source_kind": "P_ID_RECEIPT",
        "participant_ref": source_ref,
        "source_scope_digest": identity_assignment["scope_digest"],
        "source_certificate_digest": identity_assignment["certificate_digest"],
        "source_contract_ref": identity_assignment["identity_contract_ref"],
        "source_receipt_ref": identity_assignment["receipt_ref"],
    }
    reference_output = {
        "structure_ref": "structure:proof-reference",
        "assignment": reference_assignment,
        "effect": "ECOLOGICAL_PROOF_REFERENCE:" + identity_assignment["identity_proof_ref"] + ":PROVEN",
    }
    reference_material = {
        "rule_ref": "rule:lcse.ecological.proof_reference.p_id",
        "rule_version": "1.0.0",
        "rule_digest": p_id_reference_rule_digest,
        "input_node_refs": [],
        "input_slot_refs": [],
        "claim_ref": identity_node.claim_ref,
        "evidence_refs": [],
        "assumption_refs": [],
        "output_structure": _json_value(reference_output),
        "node_kind": FINITE_RULE_NODE_KIND,
    }
    reference_node_ref = "proof-node:p-id-reference:" + digest(reference_material)
    reference_node = ProofCertificateNodeV2(
        node_ref=reference_node_ref,
        rule_ref="rule:lcse.ecological.proof_reference.p_id",
        rule_version="1.0.0",
        rule_digest=p_id_reference_rule_digest,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref=identity_node.claim_ref,
        evidence_refs=(),
        assumption_refs=(),
        output_structure=reference_output,
        output_digest=digest(reference_output),
        node_kind=FINITE_RULE_NODE_KIND,
    )
    assignment = {
        "source_identity_proof_ref": identity_assignment["identity_proof_ref"],
        "source_identity_scope_digest": identity_assignment["scope_digest"],
        "source_identity_certificate_digest": identity_assignment["certificate_digest"],
        "source_identity_contract_ref": identity_assignment["identity_contract_ref"],
        "source_identity_receipt_ref": identity_assignment["receipt_ref"],
        "source_ref": source_ref,
        "denied_target_ref": denied_target_ref,
        "relation_ref": relation_ref,
        "counterfactual_contract_ref": counterfactual_contract_ref,
        "counterfactual_contract_payload": counterfactual_contract_payload_json,
        "counterfactual_contract_payload_digest": digest(counterfactual_contract_payload_json),
        "counterfactual_scope_digest": counterfactual_scope_digest,
        "counterfactual_evidence_snapshot_digest": counterfactual_evidence_snapshot_digest,
        "counterfactual_projection_digest": counterfactual_projection_digest,
        "counterfactual_candidate_language_digest": candidate_language_digest,
        "counterfactual_selected_predicate_refs_digest": selected_digest,
        "counterfactual_truth_table_digest": truth_table_digest,
        "denial_evidence_refs_digest": digest(denial_evidence_refs),
        "environment_denial_witness_digest": digest(dict(witness_body)),
        "witness_digest": witness_body["witness_digest"],
        "checker_version": checker_version,
    }
    output = {
        "structure_ref": "structure:" + source_ref,
        "assignment": assignment,
        "effect": "P_ID_COUNTERFACTUAL_DENIAL_PROVEN",
    }
    node_material = {
        "node_kind": P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
        "rule_ref": P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
        "rule_version": P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
        "rule_digest": P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
        "input_node_refs": [reference_node.node_ref],
        "input_slot_refs": ["slot:p-id-counterfactual-denial:source-identity"],
        "claim_ref": identity_node.claim_ref,
        "evidence_refs": list(evidence_refs),
        "output_structure": _json_value(output),
    }
    node_ref = "proof-node:p-id-counterfactual-denial:" + digest(node_material)
    node = ProofCertificateNodeV2(
        node_ref=node_ref,
        rule_ref=P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
        rule_version=P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
        rule_digest=P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
        input_node_refs=(reference_node.node_ref,),
        input_slot_refs=("slot:p-id-counterfactual-denial:source-identity",),
        claim_ref=identity_node.claim_ref,
        evidence_refs=evidence_refs,
        assumption_refs=(),
        output_structure=output,
        output_digest=digest(output),
        node_kind=P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
    )
    nodes = (reference_node, node)
    node_issues = tuple(
        f"{item.node_ref}:{','.join(item.validate())}"
        for item in nodes if item.validate()
    )
    if node_issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_NODE_INVALID|" + "|".join(node_issues)
        )
    certificate = ProofCertificateV2(
        proof_ref=proof_ref,
        scope_digest=scope_digest,
        root_node_ref=node_ref,
        nodes=nodes,
        evidence_refs=evidence_refs,
        assumption_refs=(),
        created_at=created_at,
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )
    issues = certificate.validate()
    if issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_DENIAL_BUILD_INVALID|"
            + "|".join(issues)
        )
    return certificate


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
        for node in nodes:
            if not isinstance(node, ProofCertificateNodeV2) or node.node_kind != P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND:
                continue
            parent = by_ref.get(node.input_node_refs[0]) if node.input_node_refs else None
            parent_assignment = (
                parent.output_structure.get("assignment", {})
                if parent is not None else {}
            )
            assignment = node.output_structure.get("assignment", {})
            if (
                parent is None
                or parent.node_kind != FINITE_RULE_NODE_KIND
                or parent.rule_ref != "rule:lcse.ecological.proof_reference.p_id"
                or parent.output_structure.get("structure_ref") != "structure:proof-reference"
                or parent.output_structure.get("effect")
                    != "ECOLOGICAL_PROOF_REFERENCE:" + assignment.get("source_identity_proof_ref", "") + ":PROVEN"
                or parent_assignment.get("source_kind") != "P_ID_RECEIPT"
                or parent_assignment.get("proof_ref") != assignment.get("source_identity_proof_ref")
                or parent_assignment.get("participant_ref") != assignment.get("source_ref")
                or parent_assignment.get("source_contract_ref") == ""
                or parent_assignment.get("source_receipt_ref") == ""
                or parent_assignment.get("source_scope_digest")
                    != assignment.get("source_identity_scope_digest")
                or parent_assignment.get("source_certificate_digest")
                    != assignment.get("source_identity_certificate_digest")
                or parent_assignment.get("source_contract_ref")
                    != assignment.get("source_identity_contract_ref")
                or parent_assignment.get("source_receipt_ref")
                    != assignment.get("source_identity_receipt_ref")
            ):
                issues.append("PROOF_CERTIFICATE_V2_P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_INPUT_INVALID")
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
            if (
                not isinstance(raw, Mapping)
                or set(raw) not in (node_fields, node_fields | {"node_kind"})
            ):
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
        return certificate@dataclass(frozen=True)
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
    node_kind: str = FINITE_RULE_NODE_KIND

    def body(self) -> dict[str, Any]:
        body = {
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
        if self.node_kind != FINITE_RULE_NODE_KIND:
            body["node_kind"] = self.node_kind
        return body

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if not _ref(self.node_ref, "proof-node:"):
            issues.append("PROOF_CERTIFICATE_V2_NODE_REF_INVALID")
        if not _ref(self.rule_ref, "rule:") or not _ref(self.rule_version):
            issues.append("PROOF_CERTIFICATE_V2_RULE_BINDING_INVALID")
        if not _sha256(self.rule_digest):
            issues.append("PROOF_CERTIFICATE_V2_RULE_DIGEST_INVALID")
        if (
            not isinstance(self.node_kind, str)
            or self.node_kind not in {
                FINITE_RULE_NODE_KIND, P_ID_IDENTITY_NODE_KIND,
                P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
            }
        ):
            issues.append("PROOF_CERTIFICATE_V2_NODE_KIND_UNSUPPORTED")
        if self.node_kind == P_ID_IDENTITY_NODE_KIND:
            if (
                self.rule_ref != P_ID_IDENTITY_RULE_REF
                or self.rule_version != P_ID_IDENTITY_RULE_VERSION
                or self.rule_digest != P_ID_IDENTITY_RULE_DIGEST
                or self.input_node_refs or self.input_slot_refs
                or self.assumption_refs
            ):
                issues.append("PROOF_CERTIFICATE_V2_P_ID_NODE_RULE_BINDING_INVALID")
        if self.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND:
            if (
                self.rule_ref != P_ID_COUNTERFACTUAL_DENIAL_RULE_REF
                or self.rule_version != P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION
                or self.rule_digest != P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST
                or len(self.input_node_refs) != 1 or len(self.input_slot_refs) != 1
                or self.assumption_refs or not self.evidence_refs
            ):
                issues.append("PROOF_CERTIFICATE_V2_P_ID_COUNTERFACTUAL_DENIAL_RULE_BINDING_INVALID")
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
                        or (isinstance(value, str) and len(value) <= (16384 if field == 'counterfactual_contract_payload' else 4096))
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
            if self.node_kind == P_ID_IDENTITY_NODE_KIND:
                assignment = self.output_structure.get("assignment", {})
                required = {
                    "identity_proof_ref", "target_structure_ref", "identity_contract_ref", "receipt_ref",
                    "certificate_ref", "certificate_digest", "projection_digest",
                    "scope_digest", "source_evidence_snapshot_digest",
                    "scope_evidence_snapshot_digest", "rule_snapshot_ref",
                    "rule_snapshot_digest", "candidate_language_digest",
                    "checker_version",
                }
                extended = required | {"selected_predicate_refs_digest"}
                if (
                    not isinstance(assignment, Mapping)
                    or frozenset(assignment) not in {frozenset(required), frozenset(extended)}
                    or (
                        "selected_predicate_refs_digest" in assignment
                        and not _sha256(assignment.get("selected_predicate_refs_digest"))
                    )
                    or self.output_structure.get("effect") != "P_ID_LOCKED_WITHIN_SCOPE"
                    or self.output_structure.get("structure_ref")
                        != "structure:" + str(assignment.get("target_structure_ref", ""))
                    or not _ref(assignment.get("identity_proof_ref"), "proof:p-id:")
                    or not _ref(assignment.get("target_structure_ref"))
                    or not _ref(assignment.get("identity_contract_ref"))
                    or not _ref(assignment.get("receipt_ref"), "p-id-receipt-sha256:")
                    or not _ref(assignment.get("certificate_ref"), "ps-certificate-sha256:")
                    or not _sha256(assignment.get("certificate_digest"))
                    or assignment.get("certificate_ref")
                        != "ps-certificate-sha256:" + str(assignment.get("certificate_digest"))
                    or not _sha256(assignment.get("projection_digest"))
                    or not _sha256(assignment.get("scope_digest"))
                    or not _sha256(assignment.get("source_evidence_snapshot_digest"))
                    or not _sha256(assignment.get("scope_evidence_snapshot_digest"))
                    or not _ref(assignment.get("rule_snapshot_ref"))
                    or not _sha256(assignment.get("rule_snapshot_digest"))
                    or not _sha256(assignment.get("candidate_language_digest"))
                    or not _ref(assignment.get("checker_version"))
                    or not self.evidence_refs
                ):
                    issues.append("PROOF_CERTIFICATE_V2_P_ID_NODE_BINDING_INVALID")
            if self.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND:
                assignment = self.output_structure.get("assignment", {})
                required = {
                    "source_identity_proof_ref", "source_identity_scope_digest",
                    "source_identity_certificate_digest", "source_identity_contract_ref",
                    "source_identity_receipt_ref", "source_ref", "denied_target_ref",
                    "relation_ref", "counterfactual_contract_ref",
                    "counterfactual_contract_payload", "counterfactual_contract_payload_digest",
                    "counterfactual_scope_digest", "counterfactual_evidence_snapshot_digest",
                    "counterfactual_projection_digest", "counterfactual_candidate_language_digest",
                    "counterfactual_selected_predicate_refs_digest",
                    "counterfactual_truth_table_digest", "denial_evidence_refs_digest",
                    "environment_denial_witness_digest", "witness_digest", "checker_version",
                }
                if (
                    not isinstance(assignment, Mapping)
                    or frozenset(assignment) != frozenset(required)
                    or self.output_structure.get("effect") != "P_ID_COUNTERFACTUAL_DENIAL_PROVEN"
                    or assignment.get("source_ref") == assignment.get("denied_target_ref")
                    or self.output_structure.get("structure_ref")
                        != "structure:" + str(assignment.get("source_ref", ""))
                    or not _ref(assignment.get("source_identity_proof_ref"), "proof:p-id:")
                    or not _sha256(assignment.get("source_identity_scope_digest"))
                    or not _sha256(assignment.get("source_identity_certificate_digest"))
                    or not _ref(assignment.get("source_identity_contract_ref"), "ps-identity-contract-sha256:")
                    or not _ref(assignment.get("source_identity_receipt_ref"), "p-id-receipt-sha256:")
                    or not _ref(assignment.get("source_ref"))
                    or not _ref(assignment.get("denied_target_ref"))
                    or not _ref(assignment.get("relation_ref"), "relation:")
                    or not _ref(assignment.get("counterfactual_contract_ref"), "ps-identity-contract-sha256:")
                    or not _sha256(assignment.get("counterfactual_contract_payload_digest"))
                    or digest(assignment.get("counterfactual_contract_payload", ""))
                        != assignment.get("counterfactual_contract_payload_digest")
                    or not _sha256(assignment.get("counterfactual_scope_digest"))
                    or not _sha256(assignment.get("counterfactual_evidence_snapshot_digest"))
                    or not _sha256(assignment.get("counterfactual_projection_digest"))
                    or not _sha256(assignment.get("counterfactual_candidate_language_digest"))
                    or not _sha256(assignment.get("counterfactual_selected_predicate_refs_digest"))
                    or not _sha256(assignment.get("counterfactual_truth_table_digest"))
                    or not _sha256(assignment.get("denial_evidence_refs_digest"))
                    or not _sha256(assignment.get("environment_denial_witness_digest"))
                    or not _sha256(assignment.get("witness_digest"))
                    or not _ref(assignment.get("checker_version"))
                ):
                    issues.append("PROOF_CERTIFICATE_V2_P_ID_COUNTERFACTUAL_DENIAL_BINDING_INVALID")
                else:
                    try:
                        contract_payload = json.loads(assignment.get("counterfactual_contract_payload", ""))
                        canonical_payload = json.dumps(
                            contract_payload, sort_keys=True, separators=(",", ":"),
                            ensure_ascii=False, allow_nan=False,
                        )
                    except (TypeError, ValueError):
                        contract_payload = None
                        canonical_payload = ""
                    if (
                        not isinstance(contract_payload, Mapping)
                        or canonical_payload != assignment.get("counterfactual_contract_payload")
                        or contract_payload.get("contract_ref") != assignment.get("counterfactual_contract_ref")
                        or not isinstance(contract_payload.get("signature"), str)
                        or not contract_payload.get("signature")
                    ):
                        issues.append("PROOF_CERTIFICATE_V2_P_ID_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID")
        return tuple(sorted(set(issues)))


def rule_protocol_digest_v2(nodes: tuple[ProofCertificateNodeV2, ...]) -> str:
    if not isinstance(nodes, tuple) or not nodes or any(
        not isinstance(node, ProofCertificateNodeV2) or node.validate()
        for node in nodes
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_RULE_BINDINGS_INVALID")
    include_node_kind = any(node.node_kind != FINITE_RULE_NODE_KIND for node in nodes)
    bindings = sorted({
        (
            node.node_kind, node.rule_ref, node.rule_version, node.rule_digest,
        ) if include_node_kind else (
            node.rule_ref, node.rule_version, node.rule_digest,
        )
        for node in nodes
    })
    if include_node_kind:
        return digest([
            {
                "node_kind": node_kind, "rule_ref": rule_ref,
                "rule_version": version, "rule_digest": rule_digest,
            }
            for node_kind, rule_ref, version, rule_digest in bindings
        ])
    return digest([
        {"rule_ref": rule_ref, "rule_version": version, "rule_digest": rule_digest}
        for rule_ref, version, rule_digest in bindings
    ])





def build_p_id_identity_certificate_v2(
    *,
    proof_ref: str,
    identity_proof_ref: str,
    scope_digest: str,
    claim_ref: str,
    evidence_refs: tuple[str, ...],
    target_structure_ref: str,
    identity_contract_ref: str,
    receipt_ref: str,
    certificate_ref: str,
    certificate_digest: str,
    projection_digest: str,
    source_evidence_snapshot_digest: str,
    scope_evidence_snapshot_digest: str,
    rule_snapshot_ref: str,
    rule_snapshot_digest: str,
    candidate_language_digest: str,
    checker_version: str,
    created_at: str,
    selected_predicate_refs: tuple[str, ...] | None = None,
) -> ProofCertificateV2:
    """Wrap a separately certified P_id proof as a typed compositional DAG leaf.

    The node is only a typed binding. Its truth is established by the dedicated
    P_id replay verifier, never by trusting the output assignment.
    """
    if not _canonical_refs(evidence_refs) or not evidence_refs:
        raise ValueError("PROOF_CERTIFICATE_V2_P_ID_EVIDENCE_REFS_INVALID")
    assignment = {
        "identity_proof_ref": identity_proof_ref,
        "target_structure_ref": target_structure_ref,
        "identity_contract_ref": identity_contract_ref,
        "receipt_ref": receipt_ref,
        "certificate_ref": certificate_ref,
        "certificate_digest": certificate_digest,
        "projection_digest": projection_digest,
        "scope_digest": scope_digest,
        "source_evidence_snapshot_digest": source_evidence_snapshot_digest,
        "scope_evidence_snapshot_digest": scope_evidence_snapshot_digest,
        "rule_snapshot_ref": rule_snapshot_ref,
        "rule_snapshot_digest": rule_snapshot_digest,
        "candidate_language_digest": candidate_language_digest,
        "checker_version": checker_version,
    }
    if selected_predicate_refs is not None:
        if not _canonical_refs(selected_predicate_refs) or not selected_predicate_refs:
            raise ValueError("PROOF_CERTIFICATE_V2_P_ID_SELECTED_PREDICATES_INVALID")
        assignment["selected_predicate_refs_digest"] = digest(selected_predicate_refs)
    output = {
        "structure_ref": "structure:" + target_structure_ref,
        "assignment": assignment,
        "effect": "P_ID_LOCKED_WITHIN_SCOPE",
    }
    node_material = {
        "node_kind": P_ID_IDENTITY_NODE_KIND,
        "rule_ref": P_ID_IDENTITY_RULE_REF,
        "rule_version": P_ID_IDENTITY_RULE_VERSION,
        "rule_digest": P_ID_IDENTITY_RULE_DIGEST,
        "claim_ref": claim_ref,
        "evidence_refs": list(denial_evidence_refs),
        "output_structure": _json_value(output),
    }
    node_ref = "proof-node:p-id:" + digest(node_material)
    node = ProofCertificateNodeV2(
        node_ref=node_ref,
        rule_ref=P_ID_IDENTITY_RULE_REF,
        rule_version=P_ID_IDENTITY_RULE_VERSION,
        rule_digest=P_ID_IDENTITY_RULE_DIGEST,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref=claim_ref,
        evidence_refs=denial_evidence_refs,
        assumption_refs=(),
        output_structure=output,
        output_digest=digest(output),
        node_kind=P_ID_IDENTITY_NODE_KIND,
    )
    nodes = (node,)
    certificate = ProofCertificateV2(
        proof_ref=proof_ref,
        scope_digest=scope_digest,
        root_node_ref=node_ref,
        nodes=nodes,
        evidence_refs=node.evidence_refs,
        assumption_refs=(),
        created_at=created_at,
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )
    issues = certificate.validate()
    if issues:
        raise ValueError("PROOF_CERTIFICATE_V2_P_ID_BUILD_INVALID|" + "|".join(issues))
    return certificate


def build_p_id_counterfactual_denial_certificate_v2(
    *,
    proof_ref: str,
    scope_digest: str,
    source_identity_certificate: ProofCertificateV2,
    relation_ref: str,
    denied_target_ref: str,
    counterfactual_contract_ref: str,
    counterfactual_contract_payload: Mapping[str, Any],
    counterfactual_scope_digest: str,
    counterfactual_evidence_snapshot_digest: str,
    counterfactual_projection_digest: str,
    candidate_language_digest: str,
    selected_predicate_refs: tuple[str, ...],
    truth_table_digest: str,
    denial_evidence_refs: tuple[str, ...],
    evidence_refs: tuple[str, ...],
    witness_body: Mapping[str, Any],
    checker_version: str,
    p_id_reference_rule_digest: str,
    created_at: str,
) -> ProofCertificateV2:
    """Build a counterfactual-denial root over an independently referenced P_id receipt."""
    source_issues = source_identity_certificate.validate()
    if source_issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_CERTIFICATE_INVALID|"
            + "|".join(source_issues)
        )
    if (
        len(source_identity_certificate.nodes) != 1
        or source_identity_certificate.nodes[0].node_kind != P_ID_IDENTITY_NODE_KIND
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_IDENTITY_NODE_REQUIRED")
    identity_node = source_identity_certificate.nodes[0]
    identity_assignment = identity_node.output_structure["assignment"]
    if "selected_predicate_refs_digest" not in identity_assignment:
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_SELECTION_DIGEST_REQUIRED")
    if (
        not _canonical_refs(selected_predicate_refs) or not selected_predicate_refs
        or digest(selected_predicate_refs) != identity_assignment["selected_predicate_refs_digest"]
        or candidate_language_digest != identity_assignment["candidate_language_digest"]
        or not _canonical_refs(denial_evidence_refs) or not denial_evidence_refs
        or not _canonical_refs(evidence_refs) or not evidence_refs
        or not set(identity_node.evidence_refs).issubset(evidence_refs)
        or not set(denial_evidence_refs).issubset(evidence_refs)
        or not isinstance(witness_body, Mapping)
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_BINDING_INVALID")
    witness_payload = {
        key: value for key, value in witness_body.items() if key != "witness_digest"
    }
    if (
        digest(witness_payload) != witness_body.get("witness_digest")
        or witness_body.get("source_ref") != identity_assignment["target_structure_ref"]
        or witness_body.get("target_ref") != denied_target_ref
        or witness_body.get("counterfactual_contract_ref") != counterfactual_contract_ref
        or witness_body.get("counterfactual_scope_digest") != counterfactual_scope_digest
        or witness_body.get("counterfactual_evidence_snapshot_digest")
            != counterfactual_evidence_snapshot_digest
        or witness_body.get("counterfactual_projection_digest")
            != counterfactual_projection_digest
        or witness_body.get("candidate_language_digest") != candidate_language_digest
        or tuple(witness_body.get("selected_predicate_refs", ())) != selected_predicate_refs
        or tuple(witness_body.get("denial_evidence_refs", ())) != denial_evidence_refs
        or digest(witness_body.get("truth_table", ())) != truth_table_digest
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_WITNESS_BINDING_INVALID")
    source_ref = identity_assignment["target_structure_ref"]
    selected_digest = identity_assignment["selected_predicate_refs_digest"]
    if not _sha256(p_id_reference_rule_digest):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_P_ID_REFERENCE_RULE_DIGEST_INVALID")
    if not _ref(identity_assignment.get("identity_contract_ref"), "ps-identity-contract-sha256:"):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_CONTRACT_REF_INVALID")
    if not _ref(counterfactual_contract_ref, "ps-identity-contract-sha256:"):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_REF_INVALID")
    if (
        not isinstance(counterfactual_contract_payload, Mapping)
        or counterfactual_contract_payload.get("contract_ref") != counterfactual_contract_ref
        or not isinstance(counterfactual_contract_payload.get("signature"), str)
        or not counterfactual_contract_payload.get("signature")
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID")
    try:
        counterfactual_contract_payload_json = json.dumps(
            dict(counterfactual_contract_payload), sort_keys=True,
            separators=(",", ":"), ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID") from None
    if len(counterfactual_contract_payload_json) > 16384:
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_TOO_LARGE")
    reference_assignment = {
        "proof_ref": identity_assignment["identity_proof_ref"],
        "source_kind": "P_ID_RECEIPT",
        "participant_ref": source_ref,
        "source_scope_digest": identity_assignment["scope_digest"],
        "source_certificate_digest": identity_assignment["certificate_digest"],
        "source_contract_ref": identity_assignment["identity_contract_ref"],
        "source_receipt_ref": identity_assignment["receipt_ref"],
    }
    reference_output = {
        "structure_ref": "structure:proof-reference",
        "assignment": reference_assignment,
        "effect": "ECOLOGICAL_PROOF_REFERENCE:" + identity_assignment["identity_proof_ref"] + ":PROVEN",
    }
    reference_material = {
        "rule_ref": "rule:lcse.ecological.proof_reference.p_id",
        "rule_version": "1.0.0",
        "rule_digest": p_id_reference_rule_digest,
        "input_node_refs": [],
        "input_slot_refs": [],
        "claim_ref": identity_node.claim_ref,
        "evidence_refs": [],
        "assumption_refs": [],
        "output_structure": _json_value(reference_output),
        "node_kind": FINITE_RULE_NODE_KIND,
    }
    reference_node_ref = "proof-node:p-id-reference:" + digest(reference_material)
    reference_node = ProofCertificateNodeV2(
        node_ref=reference_node_ref,
        rule_ref="rule:lcse.ecological.proof_reference.p_id",
        rule_version="1.0.0",
        rule_digest=p_id_reference_rule_digest,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref=identity_node.claim_ref,
        evidence_refs=(),
        assumption_refs=(),
        output_structure=reference_output,
        output_digest=digest(reference_output),
        node_kind=FINITE_RULE_NODE_KIND,
    )
    assignment = {
        "source_identity_proof_ref": identity_assignment["identity_proof_ref"],
        "source_identity_scope_digest": identity_assignment["scope_digest"],
        "source_identity_certificate_digest": identity_assignment["certificate_digest"],
        "source_identity_contract_ref": identity_assignment["identity_contract_ref"],
        "source_identity_receipt_ref": identity_assignment["receipt_ref"],
        "source_ref": source_ref,
        "denied_target_ref": denied_target_ref,
        "relation_ref": relation_ref,
        "counterfactual_contract_ref": counterfactual_contract_ref,
        "counterfactual_contract_payload": counterfactual_contract_payload_json,
        "counterfactual_contract_payload_digest": digest(counterfactual_contract_payload_json),
        "counterfactual_scope_digest": counterfactual_scope_digest,
        "counterfactual_evidence_snapshot_digest": counterfactual_evidence_snapshot_digest,
        "counterfactual_projection_digest": counterfactual_projection_digest,
        "counterfactual_candidate_language_digest": candidate_language_digest,
        "counterfactual_selected_predicate_refs_digest": selected_digest,
        "counterfactual_truth_table_digest": truth_table_digest,
        "denial_evidence_refs_digest": digest(denial_evidence_refs),
        "environment_denial_witness_digest": digest(dict(witness_body)),
        "witness_digest": witness_body["witness_digest"],
        "checker_version": checker_version,
    }
    output = {
        "structure_ref": "structure:" + source_ref,
        "assignment": assignment,
        "effect": "P_ID_COUNTERFACTUAL_DENIAL_PROVEN",
    }
    node_material = {
        "node_kind": P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
        "rule_ref": P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
        "rule_version": P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
        "rule_digest": P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
        "input_node_refs": [reference_node.node_ref],
        "input_slot_refs": ["slot:p-id-counterfactual-denial:source-identity"],
        "claim_ref": identity_node.claim_ref,
        "evidence_refs": list(evidence_refs),
        "output_structure": _json_value(output),
    }
    node_ref = "proof-node:p-id-counterfactual-denial:" + digest(node_material)
    node = ProofCertificateNodeV2(
        node_ref=node_ref,
        rule_ref=P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
        rule_version=P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
        rule_digest=P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
        input_node_refs=(reference_node.node_ref,),
        input_slot_refs=("slot:p-id-counterfactual-denial:source-identity",),
        claim_ref=identity_node.claim_ref,
        evidence_refs=evidence_refs,
        assumption_refs=(),
        output_structure=output,
        output_digest=digest(output),
        node_kind=P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
    )
    nodes = (reference_node, node)
    node_issues = tuple(
        f"{item.node_ref}:{','.join(item.validate())}"
        for item in nodes if item.validate()
    )
    if node_issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_NODE_INVALID|" + "|".join(node_issues)
        )
    certificate = ProofCertificateV2(
        proof_ref=proof_ref,
        scope_digest=scope_digest,
        root_node_ref=node_ref,
        nodes=nodes,
        evidence_refs=evidence_refs,
        assumption_refs=(),
        created_at=created_at,
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )
    issues = certificate.validate()
    if issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_DENIAL_BUILD_INVALID|"
            + "|".join(issues)
        )
    return certificate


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
        for node in nodes:
            if not isinstance(node, ProofCertificateNodeV2) or node.node_kind != P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND:
                continue
            parent = by_ref.get(node.input_node_refs[0]) if node.input_node_refs else None
            parent_assignment = (
                parent.output_structure.get("assignment", {})
                if parent is not None else {}
            )
            assignment = node.output_structure.get("assignment", {})
            if (
                parent is None
                or parent.node_kind != FINITE_RULE_NODE_KIND
                or parent.rule_ref != "rule:lcse.ecological.proof_reference.p_id"
                or parent.output_structure.get("structure_ref") != "structure:proof-reference"
                or parent.output_structure.get("effect")
                    != "ECOLOGICAL_PROOF_REFERENCE:" + assignment.get("source_identity_proof_ref", "") + ":PROVEN"
                or parent_assignment.get("source_kind") != "P_ID_RECEIPT"
                or parent_assignment.get("proof_ref") != assignment.get("source_identity_proof_ref")
                or parent_assignment.get("participant_ref") != assignment.get("source_ref")
                or parent_assignment.get("source_contract_ref") == ""
                or parent_assignment.get("source_receipt_ref") == ""
                or parent_assignment.get("source_scope_digest")
                    != assignment.get("source_identity_scope_digest")
                or parent_assignment.get("source_certificate_digest")
                    != assignment.get("source_identity_certificate_digest")
                or parent_assignment.get("source_contract_ref")
                    != assignment.get("source_identity_contract_ref")
                or parent_assignment.get("source_receipt_ref")
                    != assignment.get("source_identity_receipt_ref")
            ):
                issues.append("PROOF_CERTIFICATE_V2_P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_INPUT_INVALID")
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
            if (
                not isinstance(raw, Mapping)
                or set(raw) not in (node_fields, node_fields | {"node_kind"})
            ):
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
        return certificatedef build_p_id_counterfactual_denial_certificate_v2(
    *,
    proof_ref: str,
    scope_digest: str,
    source_identity_certificate: ProofCertificateV2,
    relation_ref: str,
    denied_target_ref: str,
    counterfactual_contract_ref: str,
    counterfactual_contract_payload: Mapping[str, Any],
    counterfactual_scope_digest: str,
    counterfactual_evidence_snapshot_digest: str,
    counterfactual_projection_digest: str,
    candidate_language_digest: str,
    selected_predicate_refs: tuple[str, ...],
    truth_table_digest: str,
    denial_evidence_refs: tuple[str, ...],
    evidence_refs: tuple[str, ...],
    witness_body: Mapping[str, Any],
    checker_version: str,
    p_id_reference_rule_digest: str,
    created_at: str,
) -> ProofCertificateV2:
    """Build a counterfactual-denial root over an independently referenced P_id receipt."""
    source_issues = source_identity_certificate.validate()
    if source_issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_CERTIFICATE_INVALID|"
            + "|".join(source_issues)
        )
    if (
        len(source_identity_certificate.nodes) != 1
        or source_identity_certificate.nodes[0].node_kind != P_ID_IDENTITY_NODE_KIND
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_IDENTITY_NODE_REQUIRED")
    identity_node = source_identity_certificate.nodes[0]
    identity_assignment = identity_node.output_structure["assignment"]
    if "selected_predicate_refs_digest" not in identity_assignment:
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_SELECTION_DIGEST_REQUIRED")
    if (
        not _canonical_refs(selected_predicate_refs) or not selected_predicate_refs
        or digest(selected_predicate_refs) != identity_assignment["selected_predicate_refs_digest"]
        or candidate_language_digest != identity_assignment["candidate_language_digest"]
        or not _canonical_refs(denial_evidence_refs) or not denial_evidence_refs
        or not _canonical_refs(evidence_refs) or not evidence_refs
        or not set(identity_node.evidence_refs).issubset(evidence_refs)
        or not set(denial_evidence_refs).issubset(evidence_refs)
        or not isinstance(witness_body, Mapping)
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_BINDING_INVALID")
    witness_payload = {
        key: value for key, value in witness_body.items() if key != "witness_digest"
    }
    if (
        digest(witness_payload) != witness_body.get("witness_digest")
        or witness_body.get("source_ref") != identity_assignment["target_structure_ref"]
        or witness_body.get("target_ref") != denied_target_ref
        or witness_body.get("counterfactual_contract_ref") != counterfactual_contract_ref
        or witness_body.get("counterfactual_scope_digest") != counterfactual_scope_digest
        or witness_body.get("counterfactual_evidence_snapshot_digest")
            != counterfactual_evidence_snapshot_digest
        or witness_body.get("counterfactual_projection_digest")
            != counterfactual_projection_digest
        or witness_body.get("candidate_language_digest") != candidate_language_digest
        or tuple(witness_body.get("selected_predicate_refs", ())) != selected_predicate_refs
        or tuple(witness_body.get("denial_evidence_refs", ())) != denial_evidence_refs
        or digest(witness_body.get("truth_table", ())) != truth_table_digest
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_WITNESS_BINDING_INVALID")
    source_ref = identity_assignment["target_structure_ref"]
    selected_digest = identity_assignment["selected_predicate_refs_digest"]
    if not _sha256(p_id_reference_rule_digest):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_P_ID_REFERENCE_RULE_DIGEST_INVALID")
    if not _ref(identity_assignment.get("identity_contract_ref"), "ps-identity-contract-sha256:"):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_SOURCE_CONTRACT_REF_INVALID")
    if not _ref(counterfactual_contract_ref, "ps-identity-contract-sha256:"):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_REF_INVALID")
    if (
        not isinstance(counterfactual_contract_payload, Mapping)
        or counterfactual_contract_payload.get("contract_ref") != counterfactual_contract_ref
        or not isinstance(counterfactual_contract_payload.get("signature"), str)
        or not counterfactual_contract_payload.get("signature")
    ):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID")
    try:
        counterfactual_contract_payload_json = json.dumps(
            dict(counterfactual_contract_payload), sort_keys=True,
            separators=(",", ":"), ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError):
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID") from None
    if len(counterfactual_contract_payload_json) > 16384:
        raise ValueError("PROOF_CERTIFICATE_V2_COUNTERFACTUAL_CONTRACT_PAYLOAD_TOO_LARGE")
    reference_assignment = {
        "proof_ref": identity_assignment["identity_proof_ref"],
        "source_kind": "P_ID_RECEIPT",
        "participant_ref": source_ref,
        "source_scope_digest": identity_assignment["scope_digest"],
        "source_certificate_digest": identity_assignment["certificate_digest"],
        "source_contract_ref": identity_assignment["identity_contract_ref"],
        "source_receipt_ref": identity_assignment["receipt_ref"],
    }
    reference_output = {
        "structure_ref": "structure:proof-reference",
        "assignment": reference_assignment,
        "effect": "ECOLOGICAL_PROOF_REFERENCE:" + identity_assignment["identity_proof_ref"] + ":PROVEN",
    }
    reference_material = {
        "rule_ref": "rule:lcse.ecological.proof_reference.p_id",
        "rule_version": "1.0.0",
        "rule_digest": p_id_reference_rule_digest,
        "input_node_refs": [],
        "input_slot_refs": [],
        "claim_ref": identity_node.claim_ref,
        "evidence_refs": [],
        "assumption_refs": [],
        "output_structure": _json_value(reference_output),
        "node_kind": FINITE_RULE_NODE_KIND,
    }
    reference_node_ref = "proof-node:p-id-reference:" + digest(reference_material)
    reference_node = ProofCertificateNodeV2(
        node_ref=reference_node_ref,
        rule_ref="rule:lcse.ecological.proof_reference.p_id",
        rule_version="1.0.0",
        rule_digest=p_id_reference_rule_digest,
        input_node_refs=(),
        input_slot_refs=(),
        claim_ref=identity_node.claim_ref,
        evidence_refs=(),
        assumption_refs=(),
        output_structure=reference_output,
        output_digest=digest(reference_output),
        node_kind=FINITE_RULE_NODE_KIND,
    )
    assignment = {
        "source_identity_proof_ref": identity_assignment["identity_proof_ref"],
        "source_identity_scope_digest": identity_assignment["scope_digest"],
        "source_identity_certificate_digest": identity_assignment["certificate_digest"],
        "source_identity_contract_ref": identity_assignment["identity_contract_ref"],
        "source_identity_receipt_ref": identity_assignment["receipt_ref"],
        "source_ref": source_ref,
        "denied_target_ref": denied_target_ref,
        "relation_ref": relation_ref,
        "counterfactual_contract_ref": counterfactual_contract_ref,
        "counterfactual_contract_payload": counterfactual_contract_payload_json,
        "counterfactual_contract_payload_digest": digest(counterfactual_contract_payload_json),
        "counterfactual_scope_digest": counterfactual_scope_digest,
        "counterfactual_evidence_snapshot_digest": counterfactual_evidence_snapshot_digest,
        "counterfactual_projection_digest": counterfactual_projection_digest,
        "counterfactual_candidate_language_digest": candidate_language_digest,
        "counterfactual_selected_predicate_refs_digest": selected_digest,
        "counterfactual_truth_table_digest": truth_table_digest,
        "denial_evidence_refs_digest": digest(denial_evidence_refs),
        "environment_denial_witness_digest": digest(dict(witness_body)),
        "witness_digest": witness_body["witness_digest"],
        "checker_version": checker_version,
    }
    output = {
        "structure_ref": "structure:" + source_ref,
        "assignment": assignment,
        "effect": "P_ID_COUNTERFACTUAL_DENIAL_PROVEN",
    }
    node_material = {
        "node_kind": P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
        "rule_ref": P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
        "rule_version": P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
        "rule_digest": P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
        "input_node_refs": [reference_node.node_ref],
        "input_slot_refs": ["slot:p-id-counterfactual-denial:source-identity"],
        "claim_ref": identity_node.claim_ref,
        "evidence_refs": list(evidence_refs),
        "output_structure": _json_value(output),
    }
    node_ref = "proof-node:p-id-counterfactual-denial:" + digest(node_material)
    node = ProofCertificateNodeV2(
        node_ref=node_ref,
        rule_ref=P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
        rule_version=P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
        rule_digest=P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
        input_node_refs=(reference_node.node_ref,),
        input_slot_refs=("slot:p-id-counterfactual-denial:source-identity",),
        claim_ref=identity_node.claim_ref,
        evidence_refs=evidence_refs,
        assumption_refs=(),
        output_structure=output,
        output_digest=digest(output),
        node_kind=P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
    )
    nodes = (reference_node, node)
    node_issues = tuple(
        f"{item.node_ref}:{','.join(item.validate())}"
        for item in nodes if item.validate()
    )
    if node_issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_NODE_INVALID|" + "|".join(node_issues)
        )
    certificate = ProofCertificateV2(
        proof_ref=proof_ref,
        scope_digest=scope_digest,
        root_node_ref=node_ref,
        nodes=nodes,
        evidence_refs=evidence_refs,
        assumption_refs=(),
        created_at=created_at,
        rule_protocol_digest=rule_protocol_digest_v2(nodes),
    )
    issues = certificate.validate()
    if issues:
        raise ValueError(
            "PROOF_CERTIFICATE_V2_COUNTERFACTUAL_DENIAL_BUILD_INVALID|"
            + "|".join(issues)
        )
    return certificate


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
        for node in nodes:
            if not isinstance(node, ProofCertificateNodeV2) or node.node_kind != P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND:
                continue
            parent = by_ref.get(node.input_node_refs[0]) if node.input_node_refs else None
            parent_assignment = (
                parent.output_structure.get("assignment", {})
                if parent is not None else {}
            )
            assignment = node.output_structure.get("assignment", {})
            if (
                parent is None
                or parent.node_kind != FINITE_RULE_NODE_KIND
                or parent.rule_ref != "rule:lcse.ecological.proof_reference.p_id"
                or parent.output_structure.get("structure_ref") != "structure:proof-reference"
                or parent.output_structure.get("effect")
                    != "ECOLOGICAL_PROOF_REFERENCE:" + assignment.get("source_identity_proof_ref", "") + ":PROVEN"
                or parent_assignment.get("source_kind") != "P_ID_RECEIPT"
                or parent_assignment.get("proof_ref") != assignment.get("source_identity_proof_ref")
                or parent_assignment.get("participant_ref") != assignment.get("source_ref")
                or parent_assignment.get("source_contract_ref") == ""
                or parent_assignment.get("source_receipt_ref") == ""
                or parent_assignment.get("source_scope_digest")
                    != assignment.get("source_identity_scope_digest")
                or parent_assignment.get("source_certificate_digest")
                    != assignment.get("source_identity_certificate_digest")
                or parent_assignment.get("source_contract_ref")
                    != assignment.get("source_identity_contract_ref")
                or parent_assignment.get("source_receipt_ref")
                    != assignment.get("source_identity_receipt_ref")
            ):
                issues.append("PROOF_CERTIFICATE_V2_P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_INPUT_INVALID")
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
            if (
                not isinstance(raw, Mapping)
                or set(raw) not in (node_fields, node_fields | {"node_kind"})
            ):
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
