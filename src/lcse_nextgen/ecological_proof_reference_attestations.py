"""Typed source attestations for ecological proof-reference DAG inputs.

The record is transport data only. Cryptographic verification is performed by
an independently configured checker trust profile.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Mapping

from .ecological_relation_replay import EcologicalProofReferenceBinding
from .eag_ps import digest
from .evidence_store import EvidenceStoreSnapshot
from .locality import LocalProofRecord, LocalScope
from .open_domain_scope import OpenDomainScopeSnapshot
from .proof_certificate_v2 import ProofCertificateV2, ProofCertificateNodeV2
from .proof_revalidation import ProofRevalidationReceipt, ProofRevalidationStatus, ProofRevalidationTask
from .proof_target_contract import ProofTargetContract
from .ps_identity import PSIdentityRecord
from .ps_identity_sources import PSIdentityTargetContractV1
from .ps_identity_revocation import PSIdentityRevocationSnapshotV1


@dataclass(frozen=True)
class EcologicalProofReferenceAttestation:
    relation_ref: str
    binding: EcologicalProofReferenceBinding
    parent_proof_ref: str = ""
    identity_contract: PSIdentityTargetContractV1 | None = None
    identity_record: PSIdentityRecord | None = None
    identity_revocation_snapshot: PSIdentityRevocationSnapshotV1 | None = None
    source_proof: LocalProofRecord | None = None
    source_certificate: ProofCertificateV2 | None = None
    source_scope_snapshot: OpenDomainScopeSnapshot | None = None
    source_evidence_snapshot: EvidenceStoreSnapshot | None = None
    source_target_contract: ProofTargetContract | None = None
    source_revalidation_task: ProofRevalidationTask | None = None
    source_revalidation_receipt: ProofRevalidationReceipt | None = None
    source_revalidation_scope: LocalScope | None = None
    source_replay_bundle_digest: str = ""
    schema_version: str = "lcse-ecological-proof-reference-attestation/1"

    def body(self) -> dict[str, Any]:
        def jsonable(value):
            if isinstance(value, EcologicalProofReferenceBinding):
                return value.body()
            if isinstance(value, Enum):
                return value.value
            if isinstance(value, datetime):
                if value.tzinfo is None:
                    raise ValueError("PROOF_REFERENCE_ATTESTATION_DATETIME_MUST_BE_AWARE")
                return value.isoformat()
            if is_dataclass(value):
                return {
                    field.name: jsonable(getattr(value, field.name))
                    for field in fields(value) if field.init
                }
            if isinstance(value, Mapping):
                if any(not isinstance(key, str) for key in value):
                    raise ValueError("PROOF_REFERENCE_ATTESTATION_MAPPING_KEY_INVALID")
                return {key: jsonable(item) for key, item in value.items()}
            if isinstance(value, (tuple, list)):
                return [jsonable(item) for item in value]
            if value is None or isinstance(value, (str, int, float, bool)):
                return value
            raise ValueError("PROOF_REFERENCE_ATTESTATION_VALUE_INVALID")

        body = {
            "relation_ref": self.relation_ref,
            "binding": jsonable(self.binding),
            "parent_proof_ref": self.parent_proof_ref,
            "identity_contract": jsonable(self.identity_contract),
            "identity_record": jsonable(self.identity_record),
            "identity_revocation_snapshot": jsonable(self.identity_revocation_snapshot),
            "source_proof": jsonable(self.source_proof),
            "source_certificate": jsonable(self.source_certificate),
            "source_scope_snapshot": jsonable(self.source_scope_snapshot),
            "source_target_contract": jsonable(self.source_target_contract),
            "source_revalidation_task": jsonable(self.source_revalidation_task),
            "source_revalidation_receipt": jsonable(self.source_revalidation_receipt),
            "source_replay_bundle_digest": self.source_replay_bundle_digest,
        }
        if self.schema_version != "lcse-ecological-proof-reference-attestation/1":
            body["schema_version"] = self.schema_version
        if self.source_evidence_snapshot is not None:
            body["source_evidence_snapshot"] = jsonable(self.source_evidence_snapshot)
        if self.source_revalidation_scope is not None:
            body["source_revalidation_scope"] = jsonable(self.source_revalidation_scope)
        return body

    @property
    def attestation_digest(self) -> str:
        return digest(self.body())

    def validate(self) -> tuple[str, ...]:
        issues = list(self.binding.validate()) if isinstance(
            self.binding, EcologicalProofReferenceBinding,
        ) else ["ECOLOGICAL_PROOF_REFERENCE_ATTESTATION_BINDING_INVALID"]
        if self.schema_version not in {
            "lcse-ecological-proof-reference-attestation/1",
            "lcse-ecological-proof-reference-attestation/2",
            "lcse-ecological-proof-reference-attestation/3",
            "lcse-ecological-proof-reference-attestation/4",
        }:
            issues.append("ECOLOGICAL_PROOF_REFERENCE_ATTESTATION_SCHEMA_UNSUPPORTED")
        if not isinstance(self.relation_ref, str) or not self.relation_ref.startswith("relation:"):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_ATTESTATION_RELATION_INVALID")
        if (not isinstance(self.parent_proof_ref, str)
            or (self.parent_proof_ref and (
                not self.parent_proof_ref.startswith("proof:")
                or self.parent_proof_ref == getattr(self.binding, "proof_ref", None)
            ))):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_PARENT_PROOF_REF_INVALID")

        if isinstance(self.binding, EcologicalProofReferenceBinding) and self.binding.source_kind == "P_ID_RECEIPT":
            nested_baseline = bool(self.parent_proof_ref)
            role_bound = bool(self.binding.semantic_role or self.binding.subject_ref)
            if role_bound:
                if (
                    self.schema_version != "lcse-ecological-proof-reference-attestation/4"
                    or self.binding.semantic_role != "PARTICIPANT_P_ID_IDENTITY"
                    or self.binding.subject_ref != self.binding.participant_ref
                ):
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_ROLE_SCHEMA_MISMATCH")
            elif (
                nested_baseline
                and self.schema_version != "lcse-ecological-proof-reference-attestation/2"
            ) or (
                not nested_baseline
                and self.schema_version != "lcse-ecological-proof-reference-attestation/1"
            ):
                issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_ATTESTATION_SCHEMA_MISMATCH")
            common_invalid = (
                not isinstance(self.identity_contract, PSIdentityTargetContractV1)
                or not isinstance(self.identity_record, PSIdentityRecord)
                or not isinstance(self.identity_revocation_snapshot, PSIdentityRevocationSnapshotV1)
                or any(value is not None for value in (
                    self.source_proof, self.source_certificate,
                    self.source_target_contract, self.source_revalidation_task,
                    self.source_revalidation_receipt,
                ))
                or self.source_replay_bundle_digest
            )
            baseline_invalid = (
                nested_baseline and (
                    not isinstance(self.source_scope_snapshot, OpenDomainScopeSnapshot)
                    or not isinstance(self.source_evidence_snapshot, EvidenceStoreSnapshot)
                )
            ) or (
                not nested_baseline and (
                    self.source_scope_snapshot is not None
                    or self.source_evidence_snapshot is not None
                )
            )
            if common_invalid or baseline_invalid:
                issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_ATTESTATION_SHAPE_INVALID")
            else:
                contract_issues = self.identity_contract.validate()
                record_issues = self.identity_record.validate()
                revocation_issues = self.identity_revocation_snapshot.validate()
                issues.extend(contract_issues)
                issues.extend(record_issues)
                issues.extend(revocation_issues)
                if self.identity_revocation_snapshot.tenant_ref != self.identity_contract.tenant_ref:
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_REVOCATION_TENANT_MISMATCH")
                receipt = self.identity_record.receipt
                if (
                    self.binding.semantic_fact_digest
                    and self.binding.semantic_fact_digest != self.identity_record.projection_digest
                ):
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_SEMANTIC_FACT_DIGEST_MISMATCH")
                raw_identity_evidence_refs = (
                    self.identity_record.certificate_payload.get("evidence_refs", ())
                    if isinstance(self.identity_record.certificate_payload, Mapping) else ()
                )
                identity_evidence_refs = (
                    tuple(sorted(set(raw_identity_evidence_refs)))
                    if isinstance(raw_identity_evidence_refs, (tuple, list))
                    and all(
                        isinstance(item, str) and item.startswith("evidence:")
                        for item in raw_identity_evidence_refs
                    ) else ()
                )
                if (
                    (self.binding.relation_ref or self.binding.source_evidence_refs)
                    and self.binding.source_evidence_refs != identity_evidence_refs
                ):
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_SOURCE_EVIDENCE_REFS_MISMATCH")
                if nested_baseline and not self.source_scope_snapshot.validate():
                    try:
                        identity_scope = self.source_scope_snapshot.to_identity_local_scope(
                            self.binding.participant_ref,
                        )
                        if (
                            self.source_scope_snapshot.tenant_ref != self.identity_contract.tenant_ref
                            or self.source_scope_snapshot.scope_id != self.identity_contract.scope_id
                            or identity_scope.scope_digest != self.binding.source_scope_digest
                            or self.source_evidence_snapshot.tenant_ref != self.identity_contract.tenant_ref
                            or not isinstance(self.source_evidence_snapshot.snapshot_digest, str)
                            or len(self.source_evidence_snapshot.snapshot_digest) != 64
                            or self.source_evidence_snapshot.snapshot_digest
                                != self.identity_contract.source_evidence_snapshot_digest
                            or self.source_evidence_snapshot.validate()
                            or self.source_scope_snapshot.evidence_domain.snapshot_digest
                                != self.identity_contract.scope_evidence_snapshot_digest
                        ):
                            issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_BASELINE_SNAPSHOT_BINDING_MISMATCH")
                    except (AttributeError, TypeError, ValueError):
                        issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_BASELINE_SNAPSHOT_INVALID")
                elif nested_baseline:
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_BASELINE_SCOPE_INVALID")
                if not contract_issues and not record_issues and receipt is not None and (
                    self.identity_contract.contract_ref != self.binding.source_contract_ref
                    or self.identity_contract.scope_digest != self.binding.source_scope_digest
                    or self.identity_contract.target_structure_ref != self.binding.participant_ref
                    or self.identity_record.tenant_ref != self.identity_contract.tenant_ref
                    or receipt.receipt_ref != self.binding.source_receipt_ref
                    or receipt.identity_contract_ref != self.binding.source_contract_ref
                    or receipt.target_structure_ref != self.binding.participant_ref
                    or receipt.scope_digest != self.binding.source_scope_digest
                    or receipt.certificate_digest != self.binding.source_certificate_digest
                    or (
                        nested_baseline
                        and receipt.source_evidence_snapshot_digest
                            != self.source_evidence_snapshot.snapshot_digest
                    )
                ):
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_ATTESTATION_BINDING_MISMATCH")
                elif not record_issues and receipt is None:
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_ATTESTATION_BINDING_MISMATCH")
        elif isinstance(self.binding, EcologicalProofReferenceBinding) and self.binding.source_kind == "LOCAL_PROOF_CERTIFICATE":
            role_bound = bool(self.binding.semantic_role or self.binding.subject_ref)
            expected_schema = (
                "lcse-ecological-proof-reference-attestation/4"
                if role_bound else "lcse-ecological-proof-reference-attestation/3"
            )
            if self.schema_version != expected_schema or self.source_evidence_snapshot is not None:
                issues.append("ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_SCHEMA_MISMATCH")
            required = (
                self.source_proof, self.source_certificate, self.source_scope_snapshot,
                self.source_target_contract, self.source_revalidation_task,
                self.source_revalidation_receipt, self.source_revalidation_scope,
            )
            if (
                self.identity_contract is not None or self.identity_record is not None
                or self.identity_revocation_snapshot is not None
                or any(value is None for value in required)
                or not isinstance(self.source_replay_bundle_digest, str)
                or len(self.source_replay_bundle_digest) != 64
                or any(ch not in "0123456789abcdef" for ch in self.source_replay_bundle_digest)
            ):
                issues.append("ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_SHAPE_INVALID")
            else:
                proof = self.source_proof
                certificate = self.source_certificate
                snapshot = self.source_scope_snapshot
                contract = self.source_target_contract
                task = self.source_revalidation_task
                receipt = self.source_revalidation_receipt
                source_revalidation_scope = self.source_revalidation_scope
                source_issues = (
                    proof.validate() + certificate.validate() + snapshot.validate()
                    + contract.validate() + task.validate() + receipt.validate()
                    + source_revalidation_scope.validate()
                )
                if (
                    (self.binding.relation_ref or self.binding.source_evidence_refs)
                    and self.binding.source_evidence_refs != proof.evidence_refs
                ):
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_LOCAL_SOURCE_EVIDENCE_REFS_MISMATCH")
                issues.extend(source_issues)
                try:
                    projected_scope = snapshot.to_local_scope() if not source_issues else None
                except Exception:
                    projected_scope = None
                if not source_issues and (
                    proof.proof_ref != self.binding.proof_ref
                    or proof.scope.scope_digest != self.binding.source_scope_digest
                    or proof.certificate_digest != self.binding.source_certificate_digest
                    or proof.scope.target_contract_ref != self.binding.source_contract_ref
                    or certificate.proof_ref != proof.proof_ref
                    or certificate.scope_digest != proof.scope.scope_digest
                    or certificate.certificate_digest != proof.certificate_digest
                    or ("open-domain-scope-sha256:" + snapshot.scope_digest)
                        != proof.scope.open_domain_scope_snapshot_ref
                    or projected_scope != proof.scope
                    or contract.contract_ref != proof.scope.target_contract_ref
                    or contract.tenant_ref != proof.scope.tenant_ref
                    or contract.scope_id != proof.scope.scope_id
                    or contract.target_ref != proof.scope.target_ref
                    or contract.semantic_version != proof.scope.semantic_version
                    or task.proof_ref != proof.proof_ref
                    or task.old_scope_digest != proof.scope.scope_digest
                    or task.task_id != receipt.task_id
                    or task.proof_ref != receipt.proof_ref
                    or task.new_scope_digest != receipt.new_scope_digest
                    or source_revalidation_scope.scope_digest != task.new_scope_digest
                    or source_revalidation_scope.tenant_ref != proof.scope.tenant_ref
                    or source_revalidation_scope.scope_id != proof.scope.scope_id
                    or receipt.status is not ProofRevalidationStatus.PASS
                    or receipt.certificate_digest != proof.certificate_digest
                    or receipt.input_bundle_digest != self.source_replay_bundle_digest
                    or receipt.dependency_refs != proof.dependency_refs
                    or receipt.evidence_refs != certificate.evidence_refs
                    or receipt.assumption_refs != certificate.assumption_refs
                ):
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_BINDING_MISMATCH")
                # A signed target contract must describe the exact source
                # certificate root, not merely share its tenant/scope/target.
                # This check is deliberately independent of source_issues so
                # a forged or stale contract cannot hide a root mismatch.
                root_node = next(
                    (
                        item for item in certificate.nodes
                        if item.node_ref == certificate.root_node_ref
                    ),
                    None,
                )
                root_output = (
                    root_node.output_structure
                    if isinstance(root_node, ProofCertificateNodeV2)
                    and isinstance(root_node.output_structure, Mapping)
                    else None
                )
                root_assignment = (
                    root_output.get("assignment", {})
                    if isinstance(root_output, Mapping) else None
                )
                source_root_output_digest = getattr(
                    self.binding, "source_root_output_digest", ""
                )
                is_r02_semantic_role = (
                    isinstance(self.binding.semantic_role, str)
                    and self.binding.semantic_role.startswith("R02_")
                )
                r02_semantic_fact_bound = (
                    not is_r02_semantic_role
                    or (
                        bool(self.binding.semantic_fact_digest)
                        and isinstance(root_assignment, Mapping)
                        and root_assignment.get("semantic_fact_digest")
                            == self.binding.semantic_fact_digest
                    )
                )
                if (
                    source_root_output_digest
                    and source_root_output_digest != getattr(root_node, "output_digest", "")
                ):
                    issues.append(
                        "ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_SOURCE_ROOT_OUTPUT_DIGEST_MISMATCH"
                    )
                role_subject_bound = (
                    isinstance(root_assignment, Mapping)
                    and root_assignment.get("semantic_role") == self.binding.semantic_role
                    and root_assignment.get("subject_ref") == self.binding.subject_ref
                )
                # A10-3 participant-denial certificates have a closed,
                # canonical assignment schema. Their source_ref and denied
                # target already encode the participant subject, so the
                # role/subject binding is validated against that typed proof
                # shape and the signed target contract rather than by adding
                # non-canonical fields to the ProofCertificateV2 node.
                if (
                    not role_subject_bound
                    and self.binding.semantic_role == "R01_PARTICIPANT_P_ID_DENIAL"
                    and isinstance(root_assignment, Mapping)
                    and root_output is not None
                ):
                    role_subject_bound = (
                        root_output.get("effect") == "P_ID_COUNTERFACTUAL_DENIAL_PROVEN"
                        and root_assignment.get("source_ref") == self.binding.subject_ref
                        and root_assignment.get("denied_target_ref") == self.binding.subject_ref
                        and root_assignment.get("relation_ref") == self.relation_ref
                        and isinstance(root_assignment.get("denied_constraint_ref"), str)
                        and root_assignment["denied_constraint_ref"].startswith("constraint:")
                        and tuple(contract.required_identity_target_refs)
                            == (self.binding.subject_ref,)
                    )
                if (
                    not role_subject_bound
                    and self.binding.semantic_role == "R01_DERIVED_TARGET_P_ID_DENIAL"
                    and isinstance(root_assignment, Mapping)
                    and root_output is not None
                ):
                    # Environment derivation denies the expanded target's P_id
                    # while preserving the distinct source participant's P_id.
                    # The role subject is therefore the denied target, whereas
                    # the certificate's source_ref and signed target contract
                    # identify the independently verified source participant.
                    source_ref = root_assignment.get("source_ref")
                    role_subject_bound = (
                        root_output.get("effect") == "P_ID_COUNTERFACTUAL_DENIAL_PROVEN"
                        and isinstance(source_ref, str)
                        and source_ref.startswith("object:")
                        and source_ref != self.binding.subject_ref
                        and root_assignment.get("denied_target_ref") == self.binding.subject_ref
                        and root_assignment.get("relation_ref") == self.relation_ref
                        and tuple(contract.required_identity_target_refs) == (source_ref,)
                    )
                if (
                    root_output is None
                    or not isinstance(root_assignment, Mapping)
                    or root_output.get("structure_ref") != contract.expected_structure_ref
                    or root_output.get("effect") != contract.expected_effect
                    or digest(root_assignment) != contract.expected_assignment_digest
                    or (bool(self.binding.semantic_role) and not role_subject_bound)
                    or (is_r02_semantic_role and not r02_semantic_fact_bound)
                ):
                    issues.append(
                        "ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_ROOT_TARGET_CONTRACT_MISMATCH"
                    )
        else:
            issues.append("ECOLOGICAL_PROOF_REFERENCE_ATTESTATION_SOURCE_KIND_INVALID")
        return tuple(sorted(set(issues)))



def validate_nested_proof_source_edge(
    parent_certificate: ProofCertificateV2,
    child_binding: EcologicalProofReferenceBinding,
) -> tuple[str, ...]:
    """Verify that a parent certificate actually consumes its typed child proof.

    P_ID receipts are represented by the existing P_ID_IDENTITY node kind;
    local proofs are represented by the canonical finite-rule proof-reference
    leaf. They are intentionally validated as distinct source forms.
    """
    if not isinstance(parent_certificate, ProofCertificateV2) or parent_certificate.validate():
        return ("PROOF_SOURCE_PARENT_CERTIFICATE_INVALID",)
    if not isinstance(child_binding, EcologicalProofReferenceBinding) or child_binding.validate():
        return ("PROOF_SOURCE_CHILD_BINDING_INVALID",)
    nodes = {node.node_ref: node for node in parent_certificate.nodes}
    node = nodes.get(child_binding.certificate_node_ref)
    if not isinstance(node, ProofCertificateNodeV2):
        return ("PROOF_SOURCE_CHILD_CERTIFICATE_NODE_MISSING",)
    if node.node_ref == parent_certificate.root_node_ref:
        return ("PROOF_SOURCE_CHILD_NODE_CANNOT_BE_ROOT",)

    issues = []
    if node.evidence_refs != child_binding.source_evidence_refs:
        issues.append("PROOF_SOURCE_CHILD_EVIDENCE_BINDING_MISMATCH")
    node_binding_mismatches = tuple(
        name for name, actual, expected in (
            ("RULE_REF", node.rule_ref, child_binding.rule_ref),
            ("RULE_VERSION", node.rule_version, child_binding.rule_version),
            ("RULE_DIGEST", node.rule_digest, child_binding.rule_digest),
            ("OUTPUT_DIGEST", node.output_digest, child_binding.expected_output_digest),
        )
        if actual != expected
    )
    if node_binding_mismatches:
        issues.append(
            "PROOF_SOURCE_CHILD_NODE_BINDING_MISMATCH:"
            + ",".join(node_binding_mismatches)
        )
    else:
        assignment = (
            node.output_structure.get("assignment", {})
            if isinstance(node.output_structure, Mapping) else {}
        )
        expected_assignment = {
            "proof_ref": child_binding.proof_ref,
            "source_kind": child_binding.source_kind,
            "participant_ref": child_binding.participant_ref,
            "source_scope_digest": child_binding.source_scope_digest,
            "source_certificate_digest": child_binding.source_certificate_digest,
            "source_contract_ref": child_binding.source_contract_ref,
            "source_receipt_ref": child_binding.source_receipt_ref,
            "member_proof_refs": [child_binding.proof_ref],
        }
        if child_binding.relation_scope_basis_digest:
            expected_assignment["relation_scope_basis_digest"] = child_binding.relation_scope_basis_digest
            expected_assignment["relation_evidence_snapshot_digest"] = child_binding.relation_evidence_snapshot_digest
            expected_assignment["relation_rule_snapshot_digest"] = child_binding.relation_rule_snapshot_digest
        if child_binding.relation_ref:
            expected_assignment.update({
                "relation_ref": child_binding.relation_ref,
                "relation_constraint_basis_digest": child_binding.relation_constraint_basis_digest,
                "proof_target_assignment_digest": child_binding.proof_target_assignment_digest,
                "participant_refs_digest": child_binding.participant_refs_digest,
                "participant_identity_bindings_digest": child_binding.participant_identity_bindings_digest,
                "relation_constraint_element_refs_digest": child_binding.relation_constraint_element_refs_digest,
                "relation_constraint_element_bindings_digest": child_binding.relation_constraint_element_bindings_digest,
            })
            if child_binding.environment_derivation_binding_digest:
                expected_assignment.update({
                    "environment_derivation_binding_digest":
                        child_binding.environment_derivation_binding_digest,
                    "environment_source_ref": child_binding.environment_source_ref,
                    "environment_target_refs_digest":
                        child_binding.environment_target_refs_digest,
                })
            if child_binding.environment_parameter_boundary_digest:
                expected_assignment["environment_parameter_boundary_digest"] = (
                    child_binding.environment_parameter_boundary_digest
                )
        if child_binding.semantic_role:
            expected_assignment["semantic_role"] = child_binding.semantic_role
            expected_assignment["subject_ref"] = child_binding.subject_ref
        if child_binding.semantic_fact_digest:
            expected_assignment["semantic_fact_digest"] = child_binding.semantic_fact_digest
        if child_binding.source_root_output_digest:
            expected_assignment["source_root_output_digest"] = child_binding.source_root_output_digest
        if child_binding.relation_ref and child_binding.obligation_witness_manifest_digest:
            expected_assignment["obligation_witness_manifest_digest"] = (
                child_binding.obligation_witness_manifest_digest
            )
        if child_binding.relation_ref and child_binding.semantic_binding_digest:
            expected_assignment["semantic_binding_digest"] = (
                child_binding.semantic_binding_digest
            )
        if (
            node.node_kind != "FINITE_RULE"
            or node.output_structure.get("effect") != child_binding.expected_effect
            or not isinstance(assignment, Mapping)
            or set(assignment) != set(expected_assignment)
            or any(assignment.get(key) != value for key, value in expected_assignment.items())
        ):
            issues.append("PROOF_SOURCE_CHILD_NODE_BINDING_MISMATCH")
    if not any(
        node.node_ref in downstream.input_node_refs
        for downstream in parent_certificate.nodes
        if downstream.node_ref != node.node_ref
    ):
        issues.append("PROOF_SOURCE_CHILD_NODE_NOT_CONSUMED")
    return tuple(sorted(set(issues)))


def validate_proof_source_closure_graph(
    attestations: tuple[EcologicalProofReferenceAttestation, ...],
    expected_direct_bindings: Mapping[str, EcologicalProofReferenceBinding],
    relation_ref: str,
    *,
    root_proof_ref: str = "",
    max_nodes: int = 512,
    max_depth: int = 32,
) -> tuple[str, ...]:
    """Validate exact direct/nested proof-source coverage and a bounded acyclic closure."""
    issues: list[str] = []
    if (
        not isinstance(attestations, tuple) or len(attestations) > max_nodes
        or not isinstance(expected_direct_bindings, Mapping)
        or not isinstance(relation_ref, str) or not relation_ref.startswith("relation:")
        or not isinstance(root_proof_ref, str)
        or (root_proof_ref and not root_proof_ref.startswith("proof:"))
        or type(max_depth) is not int or not 1 <= max_depth <= 64
    ):
        return ("PROOF_SOURCE_CLOSURE_INPUT_INVALID",)
    if any(
        not isinstance(item, EcologicalProofReferenceAttestation)
        for item in attestations
    ):
        return ("PROOF_SOURCE_CLOSURE_ATTESTATION_TYPE_INVALID",)
    order = tuple(
        (item.relation_ref, item.parent_proof_ref, item.binding.proof_ref)
        for item in attestations
    )
    if order != tuple(sorted(order)):
        issues.append("PROOF_SOURCE_CLOSURE_NOT_CANONICAL")
    if any(item.relation_ref != relation_ref for item in attestations):
        issues.append("PROOF_SOURCE_CLOSURE_RELATION_MISMATCH")

    by_edge = {}
    children_by_parent = {}
    source_digest_by_proof = {}
    for item in attestations:
        proof_ref = item.binding.proof_ref
        edge = (item.parent_proof_ref, proof_ref)
        if edge in by_edge:
            issues.append("PROOF_SOURCE_CLOSURE_DUPLICATE_EDGE")
            continue
        by_edge[edge] = item
        if item.parent_proof_ref:
            children_by_parent.setdefault(item.parent_proof_ref, []).append(item)
        try:
            body = item.body()
            if item.binding.source_kind == "P_ID_RECEIPT":
                # A P_id receipt may be referenced directly by the relation
                # root and nested beneath one or more counterfactual source
                # proofs. The nested edge additionally carries the frozen
                # source scope/evidence snapshots needed to replay that edge;
                # those edge-context snapshots do not change the underlying
                # identity source. Compare the canonical identity material,
                # while each attestation still validates its own required
                # direct/nested snapshot shape and digest bindings.
                source_body = {
                    key: body.get(key)
                    for key in (
                        "identity_contract",
                        "identity_record",
                        "identity_revocation_snapshot",
                    )
                }
            else:
                source_body = {
                    key: value for key, value in body.items()
                    if key not in {"relation_ref", "binding", "parent_proof_ref"}
                }
            source_digest = digest(source_body)
        except Exception:
            issues.append("PROOF_SOURCE_CLOSURE_SOURCE_NOT_CANONICAL")
            continue
        previous = source_digest_by_proof.setdefault(proof_ref, source_digest)
        if previous != source_digest:
            issues.append("PROOF_SOURCE_CLOSURE_SOURCE_CONFLICT")

    expected = dict(expected_direct_bindings)
    actual = {
        proof_ref: item.binding
        for (parent_ref, proof_ref), item in by_edge.items()
        if parent_ref == root_proof_ref
    }
    if actual != expected:
        issues.append("PROOF_SOURCE_CLOSURE_DIRECT_COVERAGE_MISMATCH")

    for item in attestations:
        proof_ref = item.binding.proof_ref
        children = children_by_parent.get(proof_ref, [])
        if item.binding.source_kind == "P_ID_RECEIPT":
            if children:
                issues.append("PROOF_SOURCE_CLOSURE_P_ID_SOURCE_NOT_LEAF")
            continue
        if item.binding.source_kind != "LOCAL_PROOF_CERTIFICATE":
            issues.append("PROOF_SOURCE_CLOSURE_SOURCE_KIND_INVALID")
            continue
        proof = item.source_proof
        contract = item.source_target_contract
        if proof is None or contract is None or item.source_certificate is None:
            issues.append("PROOF_SOURCE_CLOSURE_LOCAL_SOURCE_INCOMPLETE")
            continue
        dependencies = proof.dependency_refs
        child_local_refs = tuple(sorted(
            child.binding.proof_ref for child in children
            if child.binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
        ))
        if (
            not isinstance(dependencies, tuple)
            or dependencies != tuple(sorted(set(dependencies)))
            or contract.required_proof_refs != dependencies
            or child_local_refs != dependencies
        ):
            issues.append("PROOF_SOURCE_CLOSURE_LOCAL_DEPENDENCY_SET_MISMATCH")
        certificate_reference_nodes = {
            node.node_ref for node in item.source_certificate.nodes
            if isinstance(node.output_structure, Mapping)
            and isinstance(node.output_structure.get("effect"), str)
            and node.output_structure["effect"].startswith("ECOLOGICAL_PROOF_REFERENCE:")
        }
        attested_reference_nodes = {
            child.binding.certificate_node_ref for child in children
        }
        if certificate_reference_nodes != attested_reference_nodes:
            issues.append("PROOF_SOURCE_CLOSURE_CHILD_REFERENCE_NODE_COVERAGE_MISMATCH")
        for child in children:
            edge_issues = validate_nested_proof_source_edge(
                item.source_certificate, child.binding,
            )
            issues.extend(edge_issues)

    for item in attestations:
        if not item.parent_proof_ref or item.parent_proof_ref == root_proof_ref:
            continue
        parents = [
            candidate for candidate in attestations
            if candidate.binding.proof_ref == item.parent_proof_ref
            and candidate.binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
        ]
        if not parents:
            issues.append("PROOF_SOURCE_CLOSURE_PARENT_NOT_FOUND")

    visited = set()
    visiting = set()

    def visit(edge, depth):
        if depth > max_depth:
            issues.append("PROOF_SOURCE_CLOSURE_DEPTH_EXCEEDED")
            return
        item = by_edge.get(edge)
        if item is None:
            issues.append("PROOF_SOURCE_CLOSURE_DEPENDENCY_MISSING")
            return
        proof_ref = item.binding.proof_ref
        if proof_ref in visiting:
            issues.append("PROOF_SOURCE_CLOSURE_CYCLE")
            return
        if edge in visited:
            return
        visited.add(edge)
        visiting.add(proof_ref)
        for child in children_by_parent.get(proof_ref, []):
            visit((proof_ref, child.binding.proof_ref), depth + 1)
        visiting.remove(proof_ref)

    for edge in sorted(key for key in by_edge if key[0] == root_proof_ref):
        visit(edge, 1)
    if visited != set(by_edge):
        issues.append("PROOF_SOURCE_CLOSURE_ORPHAN_ATTESTATIONS")
    return tuple(sorted(set(issues)))
