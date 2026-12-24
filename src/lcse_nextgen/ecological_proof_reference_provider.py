"""Bounded traversal adapter for complete ecological proof-reference attestations.

The callbacks resolve authoritative source records; this class only assembles and
checks the typed DAG. Cryptographic validation remains in the isolated checker.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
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
            [EcologicalProofReferenceBinding, str, Any],
            EcologicalProofReferenceAttestation,
        ],
        local_proof_attestation_resolver: Callable[
            [EcologicalProofReferenceBinding, str, Any],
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

    @staticmethod
    def bindings_from_certificate(certificate: Any) -> tuple[EcologicalProofReferenceBinding, ...]:
        nodes = getattr(certificate, "nodes", None)
        if not isinstance(nodes, tuple):
            raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_CERTIFICATE_NODES_INVALID")
        bindings = []
        for node in nodes:
            if not isinstance(node, ProofCertificateNodeV2) or node.validate():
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
            attestation = resolver(binding, parent_proof_ref, plan)
            if (
                not isinstance(attestation, EcologicalProofReferenceAttestation)
                or attestation.relation_ref != artifact.relation_ref
                or attestation.binding != binding
                or attestation.parent_proof_ref != parent_proof_ref
                or attestation.validate()
            ):
                raise ValueError("ECOLOGICAL_ATTESTATION_SOURCE_RECORD_INVALID")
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
