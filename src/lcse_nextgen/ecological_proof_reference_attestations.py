"""Typed source attestations for ecological proof-reference DAG inputs.

The record is transport data only. Cryptographic verification is performed by
an independently configured checker trust profile.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .ecological_relation_replay import EcologicalProofReferenceBinding
from .eag_ps import digest
from .locality import LocalProofRecord
from .open_domain_scope import OpenDomainScopeSnapshot
from .proof_certificate_v2 import ProofCertificateV2
from .proof_revalidation import ProofRevalidationReceipt, ProofRevalidationStatus, ProofRevalidationTask
from .proof_target_contract import ProofTargetContract
from .ps_identity import PSIdentityRecord
from .ps_identity_sources import PSIdentityTargetContractV1


@dataclass(frozen=True)
class EcologicalProofReferenceAttestation:
    relation_ref: str
    binding: EcologicalProofReferenceBinding
    identity_contract: PSIdentityTargetContractV1 | None = None
    identity_record: PSIdentityRecord | None = None
    source_proof: LocalProofRecord | None = None
    source_certificate: ProofCertificateV2 | None = None
    source_scope_snapshot: OpenDomainScopeSnapshot | None = None
    source_target_contract: ProofTargetContract | None = None
    source_revalidation_task: ProofRevalidationTask | None = None
    source_revalidation_receipt: ProofRevalidationReceipt | None = None
    source_replay_bundle_digest: str = ""

    def body(self) -> dict[str, Any]:
        return {
            "relation_ref": self.relation_ref,
            "binding": self.binding.body(),
            "identity_contract": asdict(self.identity_contract) if self.identity_contract else None,
            "identity_record": asdict(self.identity_record) if self.identity_record else None,
            "source_proof": asdict(self.source_proof) if self.source_proof else None,
            "source_certificate": asdict(self.source_certificate) if self.source_certificate else None,
            "source_scope_snapshot": asdict(self.source_scope_snapshot) if self.source_scope_snapshot else None,
            "source_target_contract": asdict(self.source_target_contract) if self.source_target_contract else None,
            "source_revalidation_task": asdict(self.source_revalidation_task) if self.source_revalidation_task else None,
            "source_revalidation_receipt": asdict(self.source_revalidation_receipt) if self.source_revalidation_receipt else None,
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

        if isinstance(self.binding, EcologicalProofReferenceBinding) and self.binding.source_kind == "P_ID_RECEIPT":
            if (
                not isinstance(self.identity_contract, PSIdentityTargetContractV1)
                or not isinstance(self.identity_record, PSIdentityRecord)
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
                issues.extend(contract_issues)
                issues.extend(record_issues)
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
