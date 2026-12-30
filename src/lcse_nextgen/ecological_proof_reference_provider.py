"""Bounded traversal adapter for complete ecological proof-reference attestations.

The callbacks resolve authoritative source records; this class only assembles and
checks the typed DAG. Cryptographic validation remains in the isolated checker.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from typing import Any

from .eag_ps import digest
from .ecological_proof_reference_attestations import EcologicalProofReferenceAttestation
from .ecological_relation_replay import (
    EcologicalProofReferenceBinding,
    EcologicalRelationProofArtifact,
)
from .proof_certificate_v2 import ProofCertificateNodeV2, ProofCertificateV2


class EcologicalProofReferenceAttestationProvider:
    """Resolve the relation-root proof's direct and transitive source attestation DAG.

    `artifact_resolver` returns the immutable relation artifact for the plan's
    target contract. The P_id and local-proof resolvers must load authoritative
    records from their respective stores and return complete typed attestations.
    For nested P_id edges they must also attach the exact baseline scope and
    evidence snapshots required by attestation schema v2.
    """

    def __init__(
        self,
        *,
        artifact_resolver: Callable[..., EcologicalRelationProofArtifact | None],
        p_id_attestation_resolver: Callable[
            [EcologicalProofReferenceBinding, str, Any, EcologicalRelationProofArtifact],
            EcologicalProofReferenceAttestation,
        ],
        local_proof_attestation_resolver: Callable[
            [EcologicalProofReferenceBinding, str, Any, EcologicalRelationProofArtifact],
            EcologicalProofReferenceAttestation,
        ],
        max_nodes: int = 512,
        max_depth: int = 32,
    ):
        for resolver in (
            artifact_resolver, p_id_attestation_resolver,
            local_proof_attestation_resolver,
        ):
            if not callable(resolver):
                raise ValueError("ECOLOGICAL_ATTESTATION_PROVIDER_RESOLVER_INVALID")
        if type(max_nodes) is not int or not 1 <= max_nodes <= 512:
            raise ValueError("ECOLOGICAL_ATTESTATION_PROVIDER_NODE_LIMIT_INVALID")
        if type(max_depth) is not int or not 1 <= max_depth <= 32:
            raise ValueError("ECOLOGICAL_ATTESTATION_PROVIDER_DEPTH_LIMIT_INVALID")
        self.artifact_resolver = artifact_resolver
        self.p_id_attestation_resolver = p_id_attestation_resolver
        self.local_proof_attestation_resolver = local_proof_attestation_resolver
        self.max_nodes = max_nodes
        self.max_depth = max_depth

    @classmethod
    def from_stores(
        cls,
        *,
        artifact_store: Any,
        target_contract_store: Any,
        identity_contract_store: Any,
        identity_record_store: Any,
        identity_revocation_snapshot_resolver: Callable[[Any, Any], Any],
        baseline_scope_snapshot_resolver: Callable[[str, str, Any], Any],
        baseline_evidence_snapshot_resolver: Callable[[str, str], Any],
        revalidation_store: Any,
        certificate_store: Any,
        scope_snapshot_store: Any,
        bundle_store: Any,
        clock: Callable[[], datetime] | None = None,
        max_nodes: int = 512,
        max_depth: int = 32,
    ) -> "EcologicalProofReferenceAttestationProvider":
        """Build resolvers over the durable LCSE stores.

        Historical baseline scope/evidence snapshots and signed revocation snapshots
        remain explicit callbacks because they must be retrieved by their exact
        immutable digests, not reconstructed from current mutable state.
        """
        for resolver in (
            identity_revocation_snapshot_resolver,
            baseline_scope_snapshot_resolver,
            baseline_evidence_snapshot_resolver,
        ):
            if not callable(resolver):
                raise ValueError("ECOLOGICAL_ATTESTATION_PROVIDER_SNAPSHOT_RESOLVER_INVALID")

        if clock is not None and not callable(clock):
            raise ValueError("ECOLOGICAL_ATTESTATION_PROVIDER_CLOCK_INVALID")

        def resolve_artifact(plan, task, proof, certificate):
            target_contract = target_contract_store.get(
                plan.new_scope.target_contract_ref,
            )
            if (
                target_contract is None
                or not getattr(target_contract, "ecological_relation_artifact_digest", "")
            ):
                return None
            return artifact_store.get_by_digest(
                target_contract.ecological_relation_artifact_digest,
            )

        def resolve_p_id(binding, parent_proof_ref, plan, artifact):
            # Relation replay must hydrate the exact immutable contract named by
            # the historical P_id receipt. Resolving only by scope could select a
            # later renewal (or a currently valid version) and silently substitute
            # the source proof's authority basis.
            identity_record = identity_record_store.get(binding.source_receipt_ref)
            if identity_record is None:
                raise ValueError("ECOLOGICAL_ATTESTATION_P_ID_SOURCE_NOT_FOUND")
            receipt = getattr(identity_record, "receipt", None)
            if (
                receipt is None
                or receipt.receipt_ref != binding.source_receipt_ref
                or receipt.identity_contract_ref != binding.source_contract_ref
            ):
                raise ValueError("ECOLOGICAL_ATTESTATION_P_ID_RECEIPT_CONTRACT_REF_MISMATCH")
            identity_contract = identity_contract_store.get(
                plan.new_scope.tenant_ref,
                plan.new_scope.scope_id,
                binding.participant_ref,
                binding.source_scope_digest,
                contract_ref=binding.source_contract_ref,
            )
            if identity_contract is None:
                raise ValueError("ECOLOGICAL_ATTESTATION_P_ID_SOURCE_CONTRACT_NOT_FOUND")
            revocation_snapshot = identity_revocation_snapshot_resolver(
                identity_contract, identity_record,
            )
            baseline_scope_snapshot = None
            baseline_evidence_snapshot = None
            role_bound = bool(binding.semantic_role or binding.subject_ref)
            schema_version = "lcse-ecological-proof-reference-attestation/4" if role_bound else (
                "lcse-ecological-proof-reference-attestation/1"
            )
            if parent_proof_ref:
                baseline_scope_snapshot = baseline_scope_snapshot_resolver(
                    binding.participant_ref, binding.source_scope_digest,
                    identity_contract,
                )
                baseline_evidence_snapshot = baseline_evidence_snapshot_resolver(
                    identity_contract.source_evidence_snapshot_digest,
                    plan.new_scope.tenant_ref,
                )
                if not role_bound:
                    schema_version = "lcse-ecological-proof-reference-attestation/2"
            return EcologicalProofReferenceAttestation(
                relation_ref=artifact.relation_ref,
                binding=binding,
                parent_proof_ref=parent_proof_ref,
                identity_contract=identity_contract,
                identity_record=identity_record,
                identity_revocation_snapshot=revocation_snapshot,
                source_scope_snapshot=baseline_scope_snapshot,
                source_evidence_snapshot=baseline_evidence_snapshot,
                schema_version=schema_version,
            )

        def resolve_local(binding, parent_proof_ref, plan, artifact):
            source_proof = revalidation_store.get_proof(binding.proof_ref)
            if source_proof is None:
                raise ValueError("ECOLOGICAL_ATTESTATION_LOCAL_SOURCE_PROOF_NOT_FOUND")
            source_certificate = certificate_store.get(source_proof.certificate_digest)
            source_scope_snapshot = scope_snapshot_store.get_scope_snapshot_by_ref(
                source_proof.scope.open_domain_scope_snapshot_ref,
            )
            source_target_contract = target_contract_store.get(
                source_proof.scope.target_contract_ref,
            )
            source_task = next(
                (item for item in plan.tasks if item.proof_ref == binding.proof_ref),
                None,
            )
            if (
                source_certificate is None or source_scope_snapshot is None
                or source_target_contract is None or source_task is None
            ):
                raise ValueError("ECOLOGICAL_ATTESTATION_LOCAL_SOURCE_CONTEXT_NOT_FOUND")
            task_record = revalidation_store.get_task_record(source_task.task_id)
            if (
                task_record is None
                or getattr(getattr(task_record, "status", None), "value",
                            getattr(task_record, "status", None)) != "PASS"
                or not getattr(task_record, "receipt_digest", "")
            ):
                raise ValueError("ECOLOGICAL_ATTESTATION_LOCAL_SOURCE_TASK_NOT_PROVEN")
            source_receipt = revalidation_store.get_receipt(task_record.receipt_digest)
            bundle_digest = getattr(source_receipt, "input_bundle_digest", "")
            source_bundle = bundle_store.get_by_digest(bundle_digest) if bundle_digest else None
            if (
                source_receipt is None
                or not bundle_digest
                or source_bundle is None
                or source_bundle.bundle_digest != bundle_digest
                or source_bundle.validate()
                or source_bundle.plan.plan_id != plan.plan_id
                or source_bundle.task != source_task
                or source_bundle.proof != source_proof
                or source_bundle.certificate.certificate_digest
                    != source_certificate.certificate_digest
                or source_bundle.source_proof_target_contract != source_target_contract
            ):
                raise ValueError("ECOLOGICAL_ATTESTATION_LOCAL_SOURCE_BUNDLE_READBACK_MISMATCH")
            return EcologicalProofReferenceAttestation(
                relation_ref=artifact.relation_ref,
                binding=binding,
                parent_proof_ref=parent_proof_ref,
                source_proof=source_proof,
                source_certificate=source_certificate,
                source_scope_snapshot=source_scope_snapshot,
                source_target_contract=source_target_contract,
                source_revalidation_task=source_task,
                source_revalidation_receipt=source_receipt,
                source_revalidation_scope=source_bundle.plan.new_scope,
                source_replay_bundle_digest=bundle_digest,
                schema_version=(
                    "lcse-ecological-proof-reference-attestation/4"
                    if binding.semantic_role or binding.subject_ref
                    else "lcse-ecological-proof-reference-attestation/3"
                ),
            )

        return cls(
            artifact_resolver=resolve_artifact,
            p_id_attestation_resolver=resolve_p_id,
            local_proof_attestation_resolver=resolve_local,
            max_nodes=max_nodes,
            max_depth=max_depth,
        )

    @staticmethod
    def bindings_from_certificate(certificate: Any) -> tuple[EcologicalProofReferenceBinding, ...]:
        nodes = getattr(certificate, "nodes", None)
        if not isinstance(nodes, tuple):
            raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_CERTIFICATE_NODES_INVALID")
        bindings = []
        for node in nodes:
            if not isinstance(node, ProofCertificateNodeV2):
                raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_CERTIFICATE_NODE_INVALID")
            output = node.output_structure
            if not isinstance(output, Mapping):
                continue
            effect = output.get("effect")
            if not isinstance(effect, str) or not effect.startswith(
                "ECOLOGICAL_PROOF_REFERENCE:"
            ):
                continue
            assignment = output.get("assignment")
            if not isinstance(assignment, Mapping):
                raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_REFERENCE_ASSIGNMENT_INVALID")
            binding = EcologicalProofReferenceBinding(
                proof_ref=assignment.get("proof_ref", ""),
                source_kind=assignment.get("source_kind", ""),
                participant_ref=assignment.get("participant_ref", ""),
                source_scope_digest=assignment.get("source_scope_digest", ""),
                source_certificate_digest=assignment.get("source_certificate_digest", ""),
                source_contract_ref=assignment.get("source_contract_ref", ""),
                source_receipt_ref=assignment.get("source_receipt_ref", ""),
                certificate_node_ref=node.node_ref,
                rule_ref=node.rule_ref,
                rule_version=node.rule_version,
                rule_digest=node.rule_digest,
                expected_output_digest=node.output_digest,
                semantic_role=assignment.get("semantic_role", ""),
                subject_ref=assignment.get("subject_ref", ""),
                semantic_fact_digest=assignment.get("semantic_fact_digest", ""),
                source_root_output_digest=assignment.get("source_root_output_digest", ""),
                relation_scope_basis_digest=assignment.get("relation_scope_basis_digest", ""),
                relation_evidence_snapshot_digest=assignment.get(
                    "relation_evidence_snapshot_digest", "",
                ),
                relation_rule_snapshot_digest=assignment.get(
                    "relation_rule_snapshot_digest", "",
                ),
                relation_ref=assignment.get("relation_ref", ""),
                relation_constraint_basis_digest=assignment.get(
                    "relation_constraint_basis_digest", "",
                ),
                proof_target_assignment_digest=assignment.get(
                    "proof_target_assignment_digest", "",
                ),
                participant_refs_digest=assignment.get("participant_refs_digest", ""),
                participant_identity_bindings_digest=assignment.get(
                    "participant_identity_bindings_digest", "",
                ),
                environment_derivation_binding_digest=assignment.get(
                    "environment_derivation_binding_digest", "",
                ),
                environment_source_ref=assignment.get("environment_source_ref", ""),
                environment_target_refs_digest=assignment.get(
                    "environment_target_refs_digest", "",
                ),
                environment_parameter_boundary_digest=assignment.get(
                    "environment_parameter_boundary_digest", "",
                ),
                relation_constraint_element_refs_digest=assignment.get(
                    "relation_constraint_element_refs_digest", "",
                ),
                relation_constraint_element_bindings_digest=assignment.get(
                    "relation_constraint_element_bindings_digest", "",
                ),
                obligation_witness_manifest_digest=assignment.get(
                    "obligation_witness_manifest_digest", "",
                ),
                source_evidence_refs=node.evidence_refs,
            )
            if (
                binding.validate()
                or effect != binding.expected_effect
                or digest(output) != node.output_digest
            ):
                raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_REFERENCE_BINDING_INVALID")
            bindings.append(binding)
        if len({item.proof_ref for item in bindings}) != len(bindings):
            raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_REFERENCE_DUPLICATE")
        return tuple(sorted(
            bindings, key=lambda item: (item.proof_ref, item.certificate_node_ref),
        ))

    def resolve(
        self, plan, task, proof, certificate,
    ) -> tuple[EcologicalProofReferenceAttestation, ...]:
        artifact = self.artifact_resolver(plan, task, proof, certificate)
        if artifact is None:
            return ()
        if (
            not isinstance(artifact, EcologicalRelationProofArtifact)
            or artifact.validate()
        ):
            raise ValueError("ECOLOGICAL_ATTESTATION_RELATION_ARTIFACT_INVALID")
        if (
            getattr(certificate, "certificate_digest", None)
            != artifact.certificate_digest
        ):
            # Dependency tasks get V6 bundles without the relation-root attestation
            # graph. Their own certificates are replayed first; the root task later
            # consumes their signed receipts and bundle digests in this full closure.
            return ()
        if (
            getattr(certificate, "proof_ref", None) != getattr(proof, "proof_ref", None)
            or getattr(proof, "certificate_digest", None) != artifact.certificate_digest
        ):
            raise ValueError("ECOLOGICAL_ATTESTATION_RELATION_ROOT_BINDING_MISMATCH")

        attestations: list[EcologicalProofReferenceAttestation] = []
        seen_edges: set[tuple[str, str]] = set()
        visiting: set[str] = set()

        def visit(
            binding: EcologicalProofReferenceBinding,
            parent_proof_ref: str,
            depth: int,
        ) -> None:
            if depth > self.max_depth or len(attestations) >= self.max_nodes:
                raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_CLOSURE_BUDGET_EXCEEDED")
            if binding.validate():
                raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_BINDING_INVALID")
            edge = (parent_proof_ref, binding.proof_ref)
            if edge in seen_edges:
                raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_EDGE_DUPLICATE")
            if binding.proof_ref in visiting:
                raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_CYCLE")
            resolver = (
                self.p_id_attestation_resolver
                if binding.source_kind == "P_ID_RECEIPT"
                else self.local_proof_attestation_resolver
            )
            attestation = resolver(binding, parent_proof_ref, plan, artifact)
            if not isinstance(attestation, EcologicalProofReferenceAttestation):
                raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_RECORD_TYPE_INVALID")
            attestation_issues = attestation.validate()
            if (
                attestation.relation_ref != artifact.relation_ref
                or attestation.binding != binding
                or attestation.parent_proof_ref != parent_proof_ref
                or attestation_issues
            ):
                details = list(attestation_issues)
                if (
                    isinstance(binding, EcologicalProofReferenceBinding)
                    and binding.source_kind == "P_ID_RECEIPT"
                ):
                    receipt = attestation.identity_record.receipt if attestation.identity_record is not None else None
                    if attestation.identity_contract is not None:
                        if attestation.identity_contract.contract_ref != binding.source_contract_ref:
                            details.append("IDENTITY_CONTRACT_REF_MISMATCH")
                        if attestation.identity_contract.scope_digest != binding.source_scope_digest:
                            details.append("IDENTITY_CONTRACT_SCOPE_DIGEST_MISMATCH")
                        if attestation.identity_contract.target_structure_ref != binding.participant_ref:
                            details.append("IDENTITY_CONTRACT_TARGET_MISMATCH")
                    if attestation.identity_record is not None and attestation.identity_contract is not None:
                        if attestation.identity_record.tenant_ref != attestation.identity_contract.tenant_ref:
                            details.append("IDENTITY_RECORD_TENANT_MISMATCH")
                    if receipt is None:
                        details.append("IDENTITY_RECEIPT_MISSING")
                    else:
                        if receipt.receipt_ref != binding.source_receipt_ref:
                            details.append("IDENTITY_RECEIPT_REF_MISMATCH")
                        if receipt.identity_contract_ref != binding.source_contract_ref:
                            details.append("IDENTITY_RECEIPT_CONTRACT_REF_MISMATCH")
                        if receipt.target_structure_ref != binding.participant_ref:
                            details.append("IDENTITY_RECEIPT_TARGET_MISMATCH")
                        if receipt.scope_digest != binding.source_scope_digest:
                            details.append("IDENTITY_RECEIPT_SCOPE_DIGEST_MISMATCH")
                        if receipt.certificate_digest != binding.source_certificate_digest:
                            details.append("IDENTITY_RECEIPT_CERTIFICATE_DIGEST_MISMATCH")
                        if (
                            attestation.source_evidence_snapshot is not None
                            and receipt.source_evidence_snapshot_digest
                                != attestation.source_evidence_snapshot.snapshot_digest
                        ):
                            details.append("IDENTITY_RECEIPT_SOURCE_EVIDENCE_DIGEST_MISMATCH")
                if attestation.relation_ref != artifact.relation_ref:
                    details.append("RELATION_REF_MISMATCH")
                if attestation.binding != binding:
                    details.append("BINDING_MISMATCH")
                if attestation.parent_proof_ref != parent_proof_ref:
                    details.append("PARENT_PROOF_REF_MISMATCH")
                raise ValueError(
                    "ECOLOGICAL_ATTESTATION_SOURCE_RECORD_INVALID|"
                    + "|".join(sorted(set(details)))
                )
            seen_edges.add(edge)
            attestations.append(attestation)
            if binding.source_kind == "P_ID_RECEIPT":
                return

            source_proof = attestation.source_proof
            source_certificate = attestation.source_certificate
            if (
                source_proof is None or source_certificate is None
                or source_proof.proof_ref != binding.proof_ref
                or source_proof.certificate_digest != binding.source_certificate_digest
                or source_certificate.proof_ref != source_proof.proof_ref
                or source_certificate.certificate_digest != source_proof.certificate_digest
            ):
                raise ValueError("ECOLOGICAL_ATTESTATION_LOCAL_SOURCE_BINDING_INVALID")
            children = self.bindings_from_certificate(source_certificate)
            child_local_refs = tuple(sorted(
                item.proof_ref for item in children
                if item.source_kind == "LOCAL_PROOF_CERTIFICATE"
            ))
            if child_local_refs != source_proof.dependency_refs:
                raise ValueError("ECOLOGICAL_ATTESTATION_LOCAL_DEPENDENCY_COVERAGE_MISMATCH")
            visiting.add(binding.proof_ref)
            try:
                for child in children:
                    visit(child, binding.proof_ref, depth + 1)
            finally:
                visiting.remove(binding.proof_ref)

        for binding in artifact.proof_reference_bindings:
            visit(binding, "", 1)
        return tuple(sorted(
            attestations,
            key=lambda item: (
                item.relation_ref, item.parent_proof_ref, item.binding.proof_ref,
            ),
        ))
