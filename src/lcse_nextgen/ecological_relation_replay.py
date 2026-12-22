"""Typed, content-addressed ecological-relation proof artifacts.

This module binds each source-grounded relation obligation to independently
replayed certificate nodes. It is a transport/validation contract, not a
standalone proof algorithm; callers must run the referenced certificate through
the independent checker under pinned evidence, rule and target-contract trust.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .eag_ps import digest
from .proof_certificate_v2 import ProofCertificateV2, ProofCertificateNodeV2
from .relation_semantics import EcologicalRelationConstraint, EcologicalRelationKind


def _ref(value: Any) -> bool:
    return (
        isinstance(value, str) and bool(value.strip()) and value == value.strip()
        and len(value) <= 512 and not any(ch.isspace() or ord(ch) < 32 for ch in value)
    )


def _sha(value: Any) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


@dataclass(frozen=True)
class EcologicalProofObligationBinding:
    obligation_kind: str
    certificate_node_refs: tuple[str, ...]
    rule_refs: tuple[str, ...]
    rule_versions: tuple[str, ...]
    rule_digests: tuple[str, ...]
    required_proof_refs: tuple[str, ...]
    expected_effect: str
    expected_output_digests: tuple[str, ...]

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        node_count = len(self.certificate_node_refs) if isinstance(
            self.certificate_node_refs, tuple
        ) else -1
        if not _ref(self.obligation_kind):
            issues.append("ECOLOGICAL_PROOF_BINDING_OBLIGATION_INVALID")
        if (
            not isinstance(self.certificate_node_refs, tuple)
            or not self.certificate_node_refs
            or any(not _ref(ref) or not ref.startswith("proof-node:") for ref in self.certificate_node_refs)
            or self.certificate_node_refs != tuple(sorted(set(self.certificate_node_refs)))
        ):
            issues.append("ECOLOGICAL_PROOF_BINDING_NODE_REFS_INVALID")
        if (
            not isinstance(self.rule_refs, tuple)
            or len(self.rule_refs) != node_count
            or any(not _ref(ref) or not ref.startswith("rule:") for ref in self.rule_refs)
        ):
            issues.append("ECOLOGICAL_PROOF_BINDING_RULE_REFS_INVALID")
        if (
            not isinstance(self.rule_versions, tuple)
            or len(self.rule_versions) != node_count
            or any(not _ref(version) for version in self.rule_versions)
        ):
            issues.append("ECOLOGICAL_PROOF_BINDING_RULE_VERSIONS_INVALID")
        if (
            not isinstance(self.rule_digests, tuple)
            or len(self.rule_digests) != node_count
            or any(not _sha(value) for value in self.rule_digests)
        ):
            issues.append("ECOLOGICAL_PROOF_BINDING_RULE_DIGESTS_INVALID")
        if (
            not isinstance(self.required_proof_refs, tuple)
            or any(not _ref(ref) for ref in self.required_proof_refs)
            or self.required_proof_refs != tuple(sorted(set(self.required_proof_refs)))
        ):
            issues.append("ECOLOGICAL_PROOF_BINDING_PROOF_REFS_INVALID")
        if (
            not isinstance(self.obligation_kind, str)
            or self.expected_effect != "ECOLOGICAL_OBLIGATION:" + self.obligation_kind + ":PROVEN"
        ):
            issues.append("ECOLOGICAL_PROOF_BINDING_EFFECT_INVALID")
        if (
            not isinstance(self.expected_output_digests, tuple)
            or len(self.expected_output_digests) != node_count
            or any(not _sha(value) for value in self.expected_output_digests)
        ):
            issues.append("ECOLOGICAL_PROOF_BINDING_OUTPUT_DIGESTS_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalRelationProofArtifact:
    tenant_ref: str
    scope_id: str
    relation_ref: str
    relation_kind: EcologicalRelationKind
    participant_refs: tuple[str, ...]
    relation_constraint_basis_digest: str
    proof_target_assignment_digest: str
    proof_obligation_kinds: tuple[str, ...]
    required_proof_refs: tuple[str, ...]
    scope_basis_digest: str
    evidence_snapshot_digest: str
    rule_snapshot_digest: str
    certificate_digest: str
    obligation_bindings: tuple[EcologicalProofObligationBinding, ...]
    schema_version: str = "lcse-ecological-relation-proof/1"
    artifact_ref: str = ""

    def body(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "tenant_ref": self.tenant_ref,
            "scope_id": self.scope_id,
            "relation_ref": self.relation_ref,
            "relation_kind": self.relation_kind.value,
            "participant_refs": list(self.participant_refs),
            "relation_constraint_basis_digest": self.relation_constraint_basis_digest,
            "proof_target_assignment_digest": self.proof_target_assignment_digest,
            "proof_obligation_kinds": list(self.proof_obligation_kinds),
            "required_proof_refs": list(self.required_proof_refs),
            "scope_basis_digest": self.scope_basis_digest,
            "evidence_snapshot_digest": self.evidence_snapshot_digest,
            "rule_snapshot_digest": self.rule_snapshot_digest,
            "certificate_digest": self.certificate_digest,
            "obligation_bindings": [
                {
                    "obligation_kind": item.obligation_kind,
                    "certificate_node_refs": list(item.certificate_node_refs),
                    "rule_refs": list(item.rule_refs),
                    "rule_versions": list(item.rule_versions),
                    "rule_digests": list(item.rule_digests),
                    "required_proof_refs": list(item.required_proof_refs),
                    "expected_effect": item.expected_effect,
                    "expected_output_digests": list(item.expected_output_digests),
                }
                for item in self.obligation_bindings
            ],
        }

    @property
    def content_digest(self) -> str:
        return digest(self.body())

    @property
    def expected_artifact_ref(self) -> str:
        return "ecological-relation-proof-sha256:" + self.content_digest

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if self.schema_version != "lcse-ecological-relation-proof/1":
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCHEMA_UNSUPPORTED")
        if not all(_ref(value) for value in (self.tenant_ref, self.scope_id, self.relation_ref)):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_IDENTITY_INVALID")
        if not isinstance(self.relation_kind, EcologicalRelationKind):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_KIND_INVALID")
        if (
            not isinstance(self.participant_refs, tuple) or len(self.participant_refs) < 2
            or any(not _ref(ref) for ref in self.participant_refs)
            or self.participant_refs != tuple(sorted(set(self.participant_refs)))
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_PARTICIPANTS_INVALID")
        for name, value in (
            ("BASIS", self.relation_constraint_basis_digest),
            ("ASSIGNMENT", self.proof_target_assignment_digest),
            ("SCOPE_BASIS", self.scope_basis_digest),
            ("EVIDENCE", self.evidence_snapshot_digest),
            ("RULE", self.rule_snapshot_digest),
            ("CERTIFICATE", self.certificate_digest),
        ):
            if not _sha(value):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_" + name + "_DIGEST_INVALID")
        if (
            not isinstance(self.proof_obligation_kinds, tuple)
            or not self.proof_obligation_kinds
            or any(not _ref(item) for item in self.proof_obligation_kinds)
            or len(set(self.proof_obligation_kinds)) != len(self.proof_obligation_kinds)
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_OBLIGATIONS_INVALID")
        if (
            not isinstance(self.required_proof_refs, tuple)
            or any(not _ref(ref) for ref in self.required_proof_refs)
            or self.required_proof_refs != tuple(sorted(set(self.required_proof_refs)))
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_REQUIRED_REFS_INVALID")
        if not isinstance(self.obligation_bindings, tuple):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_BINDINGS_INVALID")
        else:
            all_bindings_valid_type = all(
                isinstance(item, EcologicalProofObligationBinding)
                for item in self.obligation_bindings
            )
            if not all_bindings_valid_type:
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_BINDINGS_INVALID")
            else:
                for item in self.obligation_bindings:
                    issues.extend(item.validate())
                if (
                    tuple(item.obligation_kind for item in self.obligation_bindings)
                    != self.proof_obligation_kinds
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_BINDINGS_INVALID")
                mapped_refs = tuple(sorted({
                    ref for item in self.obligation_bindings
                    for ref in item.required_proof_refs
                }))
                if mapped_refs != self.required_proof_refs:
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_PROOF_REF_COVERAGE_MISMATCH")
                node_refs = [
                    ref for item in self.obligation_bindings
                    for ref in item.certificate_node_refs
                ]
                if len(node_refs) != len(set(node_refs)):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_NODE_REUSE_FORBIDDEN")
        try:
            expected_ref = self.expected_artifact_ref
        except (AttributeError, TypeError, ValueError):
            expected_ref = ""
        if not expected_ref or self.artifact_ref != expected_ref:
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_CONTENT_ADDRESS_MISMATCH")
        return tuple(sorted(set(issues)))

    def validate_against(
        self,
        *,
        constraint: EcologicalRelationConstraint,
        scope_snapshot,
        evidence_snapshot,
        rule_snapshot,
        certificate: ProofCertificateV2,
        target_contract,
    ) -> tuple[str, ...]:
        issues = list(self.validate())
        if issues:
            return tuple(sorted(set(issues)))
        if (
            not isinstance(certificate, ProofCertificateV2)
            or certificate.validate()
        ):
            return ("ECOLOGICAL_PROOF_ARTIFACT_CERTIFICATE_BINDING_MISMATCH",)
        if not isinstance(constraint, EcologicalRelationConstraint):
            return tuple(sorted(set(issues + ["ECOLOGICAL_PROOF_ARTIFACT_CONSTRAINT_INVALID"])))
        if (
            constraint.relation_ref != self.relation_ref
            or constraint.relation_kind is not self.relation_kind
            or constraint.participant_refs != self.participant_refs
            or constraint.relation_constraint_basis_digest != self.relation_constraint_basis_digest
            or constraint.proof_target_assignment_digest != self.proof_target_assignment_digest
            or constraint.proof_obligation_kinds != self.proof_obligation_kinds
            or constraint.required_proof_refs != self.required_proof_refs
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_CONSTRAINT_BINDING_MISMATCH")
        if (
            getattr(scope_snapshot, "tenant_ref", None) != self.tenant_ref
            or getattr(scope_snapshot, "scope_id", None) != self.scope_id
            or getattr(scope_snapshot, "relation_basis_digest", None) != self.scope_basis_digest
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCOPE_BINDING_MISMATCH")
        if (
            getattr(evidence_snapshot, "tenant_ref", None) != self.tenant_ref
            or getattr(evidence_snapshot, "snapshot_digest", None) != self.evidence_snapshot_digest
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_EVIDENCE_BINDING_MISMATCH")
        if (
            getattr(rule_snapshot, "tenant_ref", None) != self.tenant_ref
            or getattr(rule_snapshot, "snapshot_digest", None) != self.rule_snapshot_digest
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_RULE_BINDING_MISMATCH")
        if (
            not isinstance(certificate, ProofCertificateV2)
            or certificate.certificate_digest != self.certificate_digest
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_CERTIFICATE_BINDING_MISMATCH")
        if (
            getattr(target_contract, "ecological_relation_artifact_digest", None)
            != self.content_digest
            or getattr(target_contract, "relation_constraint_assignment_digest", None)
            != self.proof_target_assignment_digest
            or getattr(target_contract, "expected_effect", None)
            != "ECOLOGICAL_RELATION:" + self.relation_kind.value + ":PROVEN"
            or getattr(target_contract, "required_assumption_refs", None)
            != self.required_proof_refs
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_TARGET_CONTRACT_BINDING_MISMATCH")
        if isinstance(certificate, ProofCertificateV2):
            nodes = {node.node_ref: node for node in certificate.nodes}
            root = nodes.get(certificate.root_node_ref)
            if root is None or not isinstance(root.output_structure, Mapping):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_ROOT_NODE_INVALID")
            else:
                root_assignment = root.output_structure.get("assignment", {})
                required_root_assignment = {
                    "relation_ref": self.relation_ref,
                    "relation_constraint_basis_digest": self.relation_constraint_basis_digest,
                    "proof_target_assignment_digest": self.proof_target_assignment_digest,
                    "scope_basis_digest": self.scope_basis_digest,
                    "evidence_snapshot_digest": self.evidence_snapshot_digest,
                    "rule_snapshot_digest": self.rule_snapshot_digest,
                    "participant_refs_digest": digest(list(self.participant_refs)),
                }
                if (
                    not isinstance(root_assignment, Mapping)
                    or root.output_structure.get("effect")
                        != "ECOLOGICAL_RELATION:" + self.relation_kind.value + ":PROVEN"
                    or any(root_assignment.get(key) != value
                           for key, value in required_root_assignment.items())
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_ROOT_BINDING_MISMATCH")
            for binding in self.obligation_bindings:
                for node_ref, rule_ref, rule_version, rule_digest, expected_digest in zip(
                    binding.certificate_node_refs, binding.rule_refs,
                    binding.rule_versions, binding.rule_digests,
                    binding.expected_output_digests,
                ):
                    node = nodes.get(node_ref)
                    if not isinstance(node, ProofCertificateNodeV2):
                        issues.append("ECOLOGICAL_PROOF_ARTIFACT_CERTIFICATE_NODE_MISSING")
                        continue
                    if not isinstance(node.output_structure, Mapping):
                        issues.append("ECOLOGICAL_PROOF_ARTIFACT_CERTIFICATE_NODE_BINDING_MISMATCH")
                        continue
                    assignment = node.output_structure.get("assignment", {})
                    required_assignment = {
                        "relation_ref": self.relation_ref,
                        "relation_constraint_basis_digest": self.relation_constraint_basis_digest,
                        "proof_target_assignment_digest": self.proof_target_assignment_digest,
                        "scope_basis_digest": self.scope_basis_digest,
                        "evidence_snapshot_digest": self.evidence_snapshot_digest,
                        "rule_snapshot_digest": self.rule_snapshot_digest,
                        "participant_refs_digest": digest(list(self.participant_refs)),
                    }
                    if (
                        node.output_digest != expected_digest
                        or node.rule_ref != rule_ref
                        or node.rule_version != rule_version
                        or node.rule_digest != rule_digest
                        or node.output_structure.get("effect") != binding.expected_effect
                        or not isinstance(assignment, Mapping)
                        or any(assignment.get(key) != value
                               for key, value in required_assignment.items())
                        or not set(binding.required_proof_refs).issubset(
                            set(node.assumption_refs)
                        )
                    ):
                        issues.append("ECOLOGICAL_PROOF_ARTIFACT_CERTIFICATE_NODE_BINDING_MISMATCH")
            if not set(self.required_proof_refs).issubset(set(certificate.assumption_refs)):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_CERTIFICATE_ASSUMPTIONS_MISSING")
        return tuple(sorted(set(issues)))


def seal_ecological_relation_proof_artifact(
    artifact: EcologicalRelationProofArtifact,
) -> EcologicalRelationProofArtifact:
    from dataclasses import replace

    if not isinstance(artifact, EcologicalRelationProofArtifact):
        raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_TYPE_INVALID")
    sealed = replace(artifact, artifact_ref=artifact.expected_artifact_ref)
    issues = sealed.validate()
    if issues:
        raise ValueError("|".join(issues))
    return sealed


def build_ecological_relation_proof_artifact(
    preconditions,
    *,
    tenant_ref: str,
    scope_id: str,
    relation_ref: str,
    participant_refs: tuple[str, ...],
    scope_basis_digest: str,
    evidence_snapshot_digest: str,
    rule_snapshot_digest: str,
    certificate: ProofCertificateV2,
    obligation_bindings: tuple[EcologicalProofObligationBinding, ...],
) -> EcologicalRelationProofArtifact:
    """Bind preconditions to certificate nodes before signing the target contract.

    The scope basis deliberately excludes the relation constraint and target
    contract reference, avoiding a content-addressing cycle. The bundle later
    binds the complete immutable scope snapshot independently.
    """
    from .relation_semantics import (
        EcologicalRelationPreconditionResult,
        EcologicalRelationPreconditionStatus,
    )

    if (
        not isinstance(preconditions, EcologicalRelationPreconditionResult)
        or preconditions.status is not EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK
        or preconditions.relation_kind is None
        or not isinstance(certificate, ProofCertificateV2)
        or certificate.validate()
        or not isinstance(participant_refs, tuple)
        or any(not isinstance(ref, str) or not ref.strip() for ref in participant_refs)
    ):
        raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_PRECONDITIONS_INVALID")
    artifact = EcologicalRelationProofArtifact(
        tenant_ref=tenant_ref,
        scope_id=scope_id,
        relation_ref=relation_ref,
        relation_kind=preconditions.relation_kind,
        participant_refs=tuple(sorted(set(participant_refs))),
        relation_constraint_basis_digest=preconditions.relation_constraint_basis_digest,
        proof_target_assignment_digest=preconditions.proof_target_assignment_digest,
        proof_obligation_kinds=preconditions.proof_obligation_kinds,
        required_proof_refs=preconditions.required_proof_refs,
        scope_basis_digest=scope_basis_digest,
        evidence_snapshot_digest=evidence_snapshot_digest,
        rule_snapshot_digest=rule_snapshot_digest,
        certificate_digest=certificate.certificate_digest,
        obligation_bindings=obligation_bindings,
    )
    return seal_ecological_relation_proof_artifact(artifact)


class InMemoryEcologicalRelationProofArtifactStore:
    """Immutable tenant-scoped reference store; production requires durable PostgreSQL."""

    def __init__(self, tenant_ref: str):
        if not _ref(tenant_ref):
            raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_STORE_TENANT_INVALID")
        self._tenant_ref = tenant_ref
        self._artifacts: dict[str, EcologicalRelationProofArtifact] = {}

    def tenant_context(self) -> str:
        return self._tenant_ref

    def put(self, artifact: EcologicalRelationProofArtifact) -> bool:
        if (
            not isinstance(artifact, EcologicalRelationProofArtifact)
            or artifact.validate()
        ):
            raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_STORE_ARTIFACT_INVALID")
        if artifact.tenant_ref != self._tenant_ref:
            raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_STORE_TENANT_MISMATCH")
        existing = self._artifacts.get(artifact.content_digest)
        if existing is not None:
            if existing != artifact:
                raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_STORE_IMMUTABLE_CONFLICT")
            return False
        self._artifacts[artifact.content_digest] = artifact
        return True

    def get_by_digest(self, content_digest: str) -> EcologicalRelationProofArtifact | None:
        if not _sha(content_digest):
            raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_STORE_DIGEST_INVALID")
        artifact = self._artifacts.get(content_digest)
        if artifact is not None and artifact.tenant_ref != self._tenant_ref:
            raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_STORE_TENANT_MISMATCH")
        return artifact

    def verify_integrity(self) -> bool:
        return all(
            artifact.tenant_ref == self._tenant_ref
            and not artifact.validate()
            and artifact.content_digest == key
            for key, artifact in self._artifacts.items()
        )
