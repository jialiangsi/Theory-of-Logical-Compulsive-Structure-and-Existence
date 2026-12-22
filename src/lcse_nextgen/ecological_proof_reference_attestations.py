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
from .locality import LocalProofRecord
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
    source_target_contract: ProofTargetContract | None = None
    source_revalidation_task: ProofRevalidationTask | None = None
    source_revalidation_receipt: ProofRevalidationReceipt | None = None
    source_replay_bundle_digest: str = ""

    def body(self) -> dict[str, Any]:
        def jsonable(value):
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

        return {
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

    @property
    def attestation_digest(self) -> str:
        return digest(self.body())

    def validate(self) -> tuple[str, ...]:
        issues = list(self.binding.validate()) if isinstance(
            self.binding, EcologicalProofReferenceBinding,
        ) else ["ECOLOGICAL_PROOF_REFERENCE_ATTESTATION_BINDING_INVALID"]
        if not isinstance(self.relation_ref, str) or not self.relation_ref.startswith("relation:"):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_ATTESTATION_RELATION_INVALID")
        if (not isinstance(self.parent_proof_ref, str)
            or (self.parent_proof_ref and (
                not self.parent_proof_ref.startswith("proof:")
                or self.parent_proof_ref == getattr(self.binding, "proof_ref", None)
            ))):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_PARENT_PROOF_REF_INVALID")

        if isinstance(self.binding, EcologicalProofReferenceBinding) and self.binding.source_kind == "P_ID_RECEIPT":
            if (
                not isinstance(self.identity_contract, PSIdentityTargetContractV1)
                or not isinstance(self.identity_record, PSIdentityRecord)
                or not isinstance(self.identity_revocation_snapshot, PSIdentityRevocationSnapshotV1)
                or any(value is not None for value in (
                    self.source_proof, self.source_certificate, self.source_scope_snapshot,
                    self.source_target_contract, self.source_revalidation_task,
                    self.source_revalidation_receipt,
                ))
                or self.source_replay_bundle_digest
            ):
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
                ):
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_ATTESTATION_BINDING_MISMATCH")
                elif not record_issues and receipt is None:
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_ATTESTATION_BINDING_MISMATCH")
        elif isinstance(self.binding, EcologicalProofReferenceBinding) and self.binding.source_kind == "LOCAL_PROOF_CERTIFICATE":
            required = (
                self.source_proof, self.source_certificate, self.source_scope_snapshot,
                self.source_target_contract, self.source_revalidation_task,
                self.source_revalidation_receipt,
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
                source_issues = (
                    proof.validate() + certificate.validate() + snapshot.validate()
                    + contract.validate() + task.validate() + receipt.validate()
                )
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
                    or snapshot.scope_digest != proof.scope.scope_digest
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
                    or receipt.status is not ProofRevalidationStatus.PASS
                    or receipt.certificate_digest != proof.certificate_digest
                    or receipt.input_bundle_digest != self.source_replay_bundle_digest
                    or receipt.dependency_refs != proof.dependency_refs
                    or receipt.evidence_refs != certificate.evidence_refs
                    or receipt.assumption_refs != certificate.assumption_refs
                ):
                    issues.append("ECOLOGICAL_PROOF_REFERENCE_LOCAL_ATTESTATION_BINDING_MISMATCH")
        else:
            issues.append("ECOLOGICAL_PROOF_REFERENCE_ATTESTATION_SOURCE_KIND_INVALID")
        return tuple(sorted(set(issues)))



def validate_nested_proof_source_edge(
    parent_certificate: ProofCertificateV2,
    child_binding: EcologicalProofReferenceBinding,
) -> tuple[str, ...]:
    """Verify that a parent certificate actually consumes one typed child-proof node."""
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
    }
    issues = []
    if (
        node.output_digest != child_binding.expected_output_digest
        or node.rule_ref != child_binding.rule_ref
        or node.rule_version != child_binding.rule_version
        or node.rule_digest != child_binding.rule_digest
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
