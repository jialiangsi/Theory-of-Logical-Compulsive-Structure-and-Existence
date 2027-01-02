"""Typed, content-addressed ecological-relation proof artifacts.

This module binds each source-grounded relation obligation to independently
replayed certificate nodes. It is a transport/validation contract, not a
standalone proof algorithm; callers must run the referenced certificate through
the independent checker under pinned evidence, rule and target-contract trust.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping

from .eag_ps import digest
from .proof_certificate_v2 import (
    ProofCertificateV2, ProofCertificateNodeV2, rule_protocol_digest_v2,
)
from .rules import rule_record_digest, rule_ref_for_record
from .relation_semantics import (
    EcologicalEnvironmentEvolutionTransitionFrameV2,
    EcologicalEnvironmentEvolutionTransitionFrameV3,
    EcologicalEnvironmentParameterBoundaryV1,
    EcologicalRelationConstraint, EcologicalRelationConstraintElementProofInput,
    EcologicalRelationConstraintElementProofInputV2, EcologicalRelationKind,
    ecological_relation_proof_obligation_kinds,
)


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
class EcologicalProofReferenceBinding:
    """Bind one required external proof to one typed node in the relation DAG."""

    proof_ref: str
    source_kind: str
    participant_ref: str
    source_scope_digest: str
    source_certificate_digest: str
    source_contract_ref: str
    source_receipt_ref: str
    certificate_node_ref: str
    rule_ref: str
    rule_version: str
    rule_digest: str
    expected_output_digest: str
    semantic_role: str = ""
    subject_ref: str = ""
    relation_scope_basis_digest: str = ""
    relation_evidence_snapshot_digest: str = ""
    relation_rule_snapshot_digest: str = ""
    relation_ref: str = ""
    relation_constraint_basis_digest: str = ""
    proof_target_assignment_digest: str = ""
    participant_refs_digest: str = ""
    participant_identity_bindings_digest: str = ""
    environment_derivation_binding_digest: str = ""
    environment_source_ref: str = ""
    environment_target_refs_digest: str = ""
    environment_parameter_boundary_digest: str = ""
    relation_constraint_element_refs_digest: str = ""
    relation_constraint_element_bindings_digest: str = ""
    obligation_witness_manifest_digest: str = ""
    # Appended to preserve positional construction compatibility for all
    # pre-existing proof-reference binding fields.
    semantic_fact_digest: str = ""
    source_root_output_digest: str = ""
    source_evidence_refs: tuple[str, ...] = ()
    semantic_binding_digest: str = ""
    source_core_breakage_fact_digest: str = ""
    source_category_alienation_fact_digest: str = ""

    def body(self) -> dict[str, Any]:
        body = {
            "proof_ref": self.proof_ref,
            "source_kind": self.source_kind,
            "participant_ref": self.participant_ref,
            "source_scope_digest": self.source_scope_digest,
            "source_certificate_digest": self.source_certificate_digest,
            "source_contract_ref": self.source_contract_ref,
            "source_receipt_ref": self.source_receipt_ref,
            "certificate_node_ref": self.certificate_node_ref,
            "rule_ref": self.rule_ref,
            "rule_version": self.rule_version,
            "rule_digest": self.rule_digest,
            "expected_output_digest": self.expected_output_digest,
        }
        if self.semantic_role or self.subject_ref:
            body["semantic_role"] = self.semantic_role
            body["subject_ref"] = self.subject_ref
        if self.semantic_fact_digest:
            body["semantic_fact_digest"] = self.semantic_fact_digest
        if self.source_root_output_digest:
            body["source_root_output_digest"] = self.source_root_output_digest
        if self.source_evidence_refs:
            body["source_evidence_refs"] = list(self.source_evidence_refs)
        if any((
            self.relation_scope_basis_digest,
            self.relation_evidence_snapshot_digest,
            self.relation_rule_snapshot_digest,
        )):
            body["relation_scope_basis_digest"] = self.relation_scope_basis_digest
            body["relation_evidence_snapshot_digest"] = self.relation_evidence_snapshot_digest
            body["relation_rule_snapshot_digest"] = self.relation_rule_snapshot_digest
        relation_frame = {
            "relation_ref": self.relation_ref,
            "relation_constraint_basis_digest": self.relation_constraint_basis_digest,
            "proof_target_assignment_digest": self.proof_target_assignment_digest,
            "participant_refs_digest": self.participant_refs_digest,
            "participant_identity_bindings_digest": self.participant_identity_bindings_digest,
            "environment_derivation_binding_digest": self.environment_derivation_binding_digest,
            "environment_source_ref": self.environment_source_ref,
            "environment_target_refs_digest": self.environment_target_refs_digest,
            "environment_parameter_boundary_digest": self.environment_parameter_boundary_digest,
            "relation_constraint_element_refs_digest": self.relation_constraint_element_refs_digest,
            "relation_constraint_element_bindings_digest": self.relation_constraint_element_bindings_digest,
        }
        if self.obligation_witness_manifest_digest:
            relation_frame["obligation_witness_manifest_digest"] = self.obligation_witness_manifest_digest
        if self.semantic_binding_digest:
            relation_frame["semantic_binding_digest"] = self.semantic_binding_digest
        if self.source_core_breakage_fact_digest:
            relation_frame["source_core_breakage_fact_digest"] = self.source_core_breakage_fact_digest
        if self.source_category_alienation_fact_digest:
            relation_frame["source_category_alienation_fact_digest"] = self.source_category_alienation_fact_digest
        if any(relation_frame.values()):
            body.update(relation_frame)
        return body

    @property
    def expected_effect(self) -> str:
        return "ECOLOGICAL_PROOF_REFERENCE:" + self.proof_ref + ":PROVEN"

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not _ref(self.proof_ref) or not self.proof_ref.startswith("proof:"):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_PROOF_REF_INVALID")
        if not isinstance(self.source_kind, str) or self.source_kind not in {"P_ID_RECEIPT", "LOCAL_PROOF_CERTIFICATE"}:
            issues.append("ECOLOGICAL_PROOF_REFERENCE_SOURCE_KIND_INVALID")
        if self.participant_ref and not _ref(self.participant_ref):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_PARTICIPANT_INVALID")
        if not _sha(self.source_scope_digest) or not _sha(self.source_certificate_digest):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_SOURCE_DIGEST_INVALID")
        if not _ref(self.certificate_node_ref) or not self.certificate_node_ref.startswith("proof-node:"):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_NODE_REF_INVALID")
        if not _ref(self.rule_ref) or not self.rule_ref.startswith("rule:") or not _ref(self.rule_version):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_RULE_BINDING_INVALID")
        if not _sha(self.rule_digest) or not _sha(self.expected_output_digest):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_OUTPUT_BINDING_INVALID")
        relation_digests = (
            self.relation_scope_basis_digest,
            self.relation_evidence_snapshot_digest,
            self.relation_rule_snapshot_digest,
        )
        if any(relation_digests) and (
            not all(_sha(item) for item in relation_digests)
        ):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_RELATION_SNAPSHOT_BINDING_INVALID")
        if self.semantic_fact_digest and not _sha(self.semantic_fact_digest):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_SEMANTIC_FACT_DIGEST_INVALID")
        if self.source_root_output_digest and not _sha(self.source_root_output_digest):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_SOURCE_ROOT_OUTPUT_DIGEST_INVALID")
        if (
            self.source_kind == "LOCAL_PROOF_CERTIFICATE"
            and self.semantic_role in {
                "R02_SOURCE_CORE_BREAKAGE",
                "R02_SOURCE_CATEGORICAL_ALIENATION",
            }
            and not _sha(self.source_root_output_digest)
        ):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_R02_SOURCE_ROOT_OUTPUT_DIGEST_REQUIRED")
        if (
            not isinstance(self.source_evidence_refs, tuple)
            or self.source_evidence_refs != tuple(sorted(set(self.source_evidence_refs)))
            or any(
                not _ref(item) or not item.startswith("evidence:")
                for item in self.source_evidence_refs
            )
        ):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_SOURCE_EVIDENCE_REFS_INVALID")
        if self.obligation_witness_manifest_digest and not _sha(self.obligation_witness_manifest_digest):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_WITNESS_MANIFEST_DIGEST_INVALID")
        if self.semantic_binding_digest and not _sha(self.semantic_binding_digest):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_SEMANTIC_BINDING_DIGEST_INVALID")
        if (
            self.source_core_breakage_fact_digest
            and not _sha(self.source_core_breakage_fact_digest)
        ):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_SOURCE_CORE_FACT_DIGEST_INVALID")
        if (
            self.source_category_alienation_fact_digest
            and not _sha(self.source_category_alienation_fact_digest)
        ):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_SOURCE_CATEGORY_FACT_DIGEST_INVALID")
        common_relation_frame = (
            self.relation_ref,
            self.relation_constraint_basis_digest,
            self.proof_target_assignment_digest,
            self.participant_refs_digest,
            self.participant_identity_bindings_digest,
            self.relation_constraint_element_refs_digest,
            self.relation_constraint_element_bindings_digest,
        )
        r01_environment_frame = (
            self.environment_derivation_binding_digest,
            self.environment_source_ref,
            self.environment_target_refs_digest,
        )
        schema9_semantic_frame = (
            self.semantic_binding_digest,
            self.obligation_witness_manifest_digest,
        )
        r02_source_fact_frame = (
            self.source_core_breakage_fact_digest,
            self.source_category_alienation_fact_digest,
        )
        if any(common_relation_frame) or any(r01_environment_frame) or self.semantic_binding_digest or self.environment_parameter_boundary_digest:
            r01_frame_present = any(r01_environment_frame)
            # Schema/8 R01 also carries a witness-manifest digest, but has no
            # semantic-binding digest. Only the latter discriminates schema/9.
            schema9_frame_present = bool(self.semantic_binding_digest)
            if (
                not all(common_relation_frame)
                or not (r01_frame_present or schema9_frame_present)
                or (r01_frame_present and not all(r01_environment_frame))
                or (schema9_frame_present and (
                    not all(schema9_semantic_frame)
                    or not _sha(self.environment_parameter_boundary_digest)
                    or (
                        bool(any(r02_source_fact_frame))
                        and not all(_sha(item) for item in r02_source_fact_frame)
                    )
                    or (
                        self.semantic_role in {
                            "R02_SOURCE_CORE_BREAKAGE",
                            "R02_SOURCE_CATEGORICAL_ALIENATION",
                        }
                        and not all(_sha(item) for item in r02_source_fact_frame)
                    )
                ))
                or (self.obligation_witness_manifest_digest and not (r01_frame_present or schema9_frame_present))
                or (r01_frame_present and schema9_frame_present)
                or not all(_sha(item) for item in (
                    self.relation_constraint_basis_digest,
                    self.proof_target_assignment_digest,
                    self.participant_refs_digest,
                    self.participant_identity_bindings_digest,
                    self.relation_constraint_element_refs_digest,
                    self.relation_constraint_element_bindings_digest,
                ))
                or (
                    self.environment_parameter_boundary_digest
                    and not _sha(self.environment_parameter_boundary_digest)
                )
                or (
                    r01_frame_present and (
                        not _sha(self.environment_derivation_binding_digest)
                        or not _sha(self.environment_target_refs_digest)
                        or not _ref(self.environment_source_ref)
                    )
                )
                or any(not _sha(item) for item in relation_digests)
                or not _ref(self.relation_ref)
                or not self.relation_ref.startswith("relation:")
            ):
                issues.append("ECOLOGICAL_PROOF_REFERENCE_RELATION_FRAME_BINDING_INVALID")
        allowed_roles = {
            "PARTICIPANT_P_ID_IDENTITY",
            "R01_SOURCE_CORE_PRESERVATION",
            "R01_SOURCE_NON_ALIENATION",
            "R01_PARTICIPANT_IDENTITY_INDEPENDENCE",
            "R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING",
            "R01_ENVIRONMENT_PARAMETER_ANCHOR",
            "R01_TARGET_IDENTITY_INDEPENDENCE",
            "R01_DERIVED_TARGET_P_ID_DENIAL",
            "R01_RSN_ELEMENT_ESTABLISHMENT",
            "R01_RSN_ELEMENT_DENIAL_COLLAPSE",
            "R01_RSN_ELEMENT_NON_SUBSTITUTION",
            "R01_PARTICIPANT_P_ID_DENIAL",
            "R01_RELATION_LEVEL_DENIAL",
            "R01_RELATION_CONSTRAINT_BASIS",
            "R01_RELATION_PROOF_OBLIGATION",
            "R01_GENERIC_REQUIRED_PROOF",
            "R02_PARTICIPANT_IDENTITY_INDEPENDENCE",
            "R02_RSN_ELEMENT_ESTABLISHMENT",
            "R02_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING",
            "R02_RSN_ELEMENT_DENIAL_COLLAPSE",
            "R02_PARTICIPANT_P_ID_DENIAL",
            "R02_RSN_ELEMENT_NON_SUBSTITUTION",
            "R02_ENVIRONMENT_PARAMETER_ANCHOR",
            "R02_SOURCE_CORE_BREAKAGE",
            "R02_SOURCE_CATEGORICAL_ALIENATION",
            "R02_TARGET_IDENTITY_NONINHERITANCE",
            "R02_TRANSITION_NECESSITY",
            "R02_TRANSITION_ORDER",
        }
        if not isinstance(self.semantic_role, str) or not isinstance(self.subject_ref, str):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_ROLE_SUBJECT_INVALID")
        elif bool(self.semantic_role) != bool(self.subject_ref):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_ROLE_SUBJECT_INCOMPLETE")
        elif self.semantic_role and (
            self.semantic_role not in allowed_roles or not _ref(self.subject_ref)
        ):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_ROLE_SUBJECT_INVALID")
        if isinstance(self.semantic_role, str) and self.semantic_role.startswith("R02_") and not _sha(self.semantic_fact_digest):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_R02_SEMANTIC_FACT_DIGEST_REQUIRED")
        if (
            self.semantic_role == "PARTICIPANT_P_ID_IDENTITY"
            and self.semantic_binding_digest
            and not _sha(self.semantic_fact_digest)
        ):
            issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_SEMANTIC_FACT_DIGEST_REQUIRED")
        if self.source_kind == "P_ID_RECEIPT":
            if (
                not self.participant_ref
                or not isinstance(self.source_contract_ref, str)
                or not self.source_contract_ref.startswith("ps-identity-contract-sha256:")
                or not isinstance(self.source_receipt_ref, str)
                or not self.source_receipt_ref.startswith("p-id-receipt-sha256:")
                or self.proof_ref != "proof:p-id:" + self.source_receipt_ref.removeprefix("p-id-receipt-sha256:")
                or not _sha(self.source_contract_ref.removeprefix("ps-identity-contract-sha256:"))
                or not _sha(self.source_receipt_ref.removeprefix("p-id-receipt-sha256:"))
            ):
                issues.append("ECOLOGICAL_PROOF_REFERENCE_P_ID_SOURCE_INVALID")
        elif self.source_kind == "LOCAL_PROOF_CERTIFICATE":
            if (
                not _ref(self.source_contract_ref) or not self.source_contract_ref.startswith("proof-target-contract:")
                or not isinstance(self.source_receipt_ref, str)
                or self.source_receipt_ref != ""
                or self.proof_ref.startswith("proof:p-id:")
            ):
                issues.append("ECOLOGICAL_PROOF_REFERENCE_LOCAL_SOURCE_INVALID")
        return tuple(sorted(set(issues)))


def ecological_proof_reference_output_v2(
    binding: EcologicalProofReferenceBinding,
) -> dict[str, Any]:
    if not isinstance(binding, EcologicalProofReferenceBinding) or binding.validate():
        raise ValueError("ECOLOGICAL_PROOF_REFERENCE_BINDING_INVALID")
    assignment = {
        "proof_ref": binding.proof_ref,
        "source_kind": binding.source_kind,
        "participant_ref": binding.participant_ref,
        "source_scope_digest": binding.source_scope_digest,
        "source_certificate_digest": binding.source_certificate_digest,
        "source_contract_ref": binding.source_contract_ref,
        "source_receipt_ref": binding.source_receipt_ref,
        "member_proof_refs": [binding.proof_ref],
    }
    if binding.relation_scope_basis_digest:
        assignment["relation_scope_basis_digest"] = binding.relation_scope_basis_digest
        assignment["relation_evidence_snapshot_digest"] = binding.relation_evidence_snapshot_digest
        assignment["relation_rule_snapshot_digest"] = binding.relation_rule_snapshot_digest
    if binding.semantic_role:
        assignment["semantic_role"] = binding.semantic_role
        assignment["subject_ref"] = binding.subject_ref
    if binding.semantic_fact_digest:
        assignment["semantic_fact_digest"] = binding.semantic_fact_digest
    if binding.source_root_output_digest:
        assignment["source_root_output_digest"] = binding.source_root_output_digest
    # Source evidence references are bound by the certificate node's
    # evidence_refs and the typed attestation, not duplicated as rule output
    # fields. This keeps the proof-reference rule independent of evidence data.
    if binding.relation_ref:
        assignment.update({
            "relation_ref": binding.relation_ref,
            "relation_constraint_basis_digest": binding.relation_constraint_basis_digest,
            "proof_target_assignment_digest": binding.proof_target_assignment_digest,
            "participant_refs_digest": binding.participant_refs_digest,
            "participant_identity_bindings_digest": binding.participant_identity_bindings_digest,
            "relation_constraint_element_refs_digest": binding.relation_constraint_element_refs_digest,
            "relation_constraint_element_bindings_digest": binding.relation_constraint_element_bindings_digest,
        })
        # R01's environment-derivation binding is a distinct schema variant.
        # Schema/9 R02 carries the parameter-boundary digest instead; emitting
        # empty R01 fields would turn an absent commitment into a malformed
        # digest and blur the relation-kind discriminator.
        if binding.environment_derivation_binding_digest:
            assignment.update({
                "environment_derivation_binding_digest": binding.environment_derivation_binding_digest,
                "environment_source_ref": binding.environment_source_ref,
                "environment_target_refs_digest": binding.environment_target_refs_digest,
            })
        if binding.environment_parameter_boundary_digest:
            assignment["environment_parameter_boundary_digest"] = (
                binding.environment_parameter_boundary_digest
            )
        if binding.obligation_witness_manifest_digest:
            assignment["obligation_witness_manifest_digest"] = binding.obligation_witness_manifest_digest
        if binding.semantic_binding_digest:
            assignment["semantic_binding_digest"] = binding.semantic_binding_digest
        if binding.source_core_breakage_fact_digest:
            assignment["source_core_breakage_fact_digest"] = binding.source_core_breakage_fact_digest
        if binding.source_category_alienation_fact_digest:
            assignment["source_category_alienation_fact_digest"] = binding.source_category_alienation_fact_digest
    return {
        "structure_ref": "structure:proof-reference",
        "assignment": assignment,
        "effect": binding.expected_effect,
    }


def build_ecological_proof_reference_nodes_v2(
    *,
    proof_reference_bindings: tuple[EcologicalProofReferenceBinding, ...],
    claim_ref: str,
) -> tuple[ProofCertificateNodeV2, ...]:
    if (
        not isinstance(proof_reference_bindings, tuple)
        or not proof_reference_bindings
        or any(
            not isinstance(item, EcologicalProofReferenceBinding) or item.validate()
            for item in proof_reference_bindings
        )
        or tuple(item.proof_ref for item in proof_reference_bindings)
            != tuple(sorted({item.proof_ref for item in proof_reference_bindings}))
        or not _ref(claim_ref)
    ):
        raise ValueError("ECOLOGICAL_PROOF_REFERENCE_NODE_BUILD_INPUT_INVALID")
    nodes = tuple(
        ProofCertificateNodeV2(
            node_ref=binding.certificate_node_ref,
            rule_ref=binding.rule_ref,
            rule_version=binding.rule_version,
            rule_digest=binding.rule_digest,
            input_node_refs=(),
            input_slot_refs=(),
            claim_ref=claim_ref,
            evidence_refs=binding.source_evidence_refs,
            assumption_refs=(),
            output_structure=ecological_proof_reference_output_v2(binding),
            output_digest=binding.expected_output_digest,
        )
        for binding in proof_reference_bindings
    )
    if any(item.validate() for item in nodes):
        raise ValueError("ECOLOGICAL_PROOF_REFERENCE_NODE_BUILD_FAILED")
    return tuple(sorted(nodes, key=lambda item: item.node_ref))


def build_ecological_relation_obligation_expression_v3(
    *,
    obligation_kind: str,
    witness_assignment: Mapping[str, Any],
    witness_input_bindings: Mapping[str, Mapping[str, str]] | None = None,
    max_input_slots: int = 128,
    frame_from_first_input: bool = False,
    include_witness_manifest: bool = False,
    witness_subject_from_first_input: bool = False,
    include_semantic_binding_digest: bool = False,
    include_environment_derivation_binding: bool = True,
    output_effect: str | None = None,
    output_structure_ref: str | None = None,
    input_slot_overrides: Mapping[int, Mapping[str, Any]] | None = None,
):
    """Build a bounded finite-rule/3 expression for one typed obligation kind.

    The expression accepts a sparse subset of typed proof-reference leaves;
    the V6 checker replays the rule and the R01 semantic verifier independently
    recomputes the witness carried in the output assignment.
    """
    from .finite_rule_v2 import (
        FiniteRuleExpressionV3, FiniteRuleInputSlotV3,
        FiniteRuleOutputBindingV3, validate_finite_rule_v3,
    )

    if (
        not _ref(obligation_kind)
        or not isinstance(witness_assignment, Mapping)
        or (
            witness_input_bindings is not None
            and (
                not isinstance(witness_input_bindings, Mapping)
                or set(witness_input_bindings).intersection(witness_assignment)
                or any(
                    not _ref(field)
                    or not isinstance(source, Mapping)
                    or set(source) != {"slot_ref", "path"}
                    or not isinstance(source.get("slot_ref"), str)
                    or not source["slot_ref"].startswith("slot:")
                    or not _ref(source["slot_ref"])
                    or not isinstance(source.get("path"), str)
                    or not source["path"].startswith("assignment.")
                    or not _ref(source["path"].removeprefix("assignment."))
                    for field, source in witness_input_bindings.items()
                )
            )
        )
        or type(max_input_slots) is not int
        or not 0 <= max_input_slots <= 128
        or type(frame_from_first_input) is not bool
        or type(include_witness_manifest) is not bool
        or type(witness_subject_from_first_input) is not bool
        or type(include_semantic_binding_digest) is not bool
        or type(include_environment_derivation_binding) is not bool
        or (output_effect is not None and not _ref(output_effect))
        or (
            output_structure_ref is not None
            and (not _ref(output_structure_ref) or not output_structure_ref.startswith("structure:"))
        )
        or (
            input_slot_overrides is not None
            and (
                not isinstance(input_slot_overrides, Mapping)
                or any(
                    type(index) is not int
                    or not 0 <= index < max_input_slots
                    or not isinstance(override, Mapping)
                    or set(override) - {
                        "required_effects",
                        "required_proof_reference_source_kinds",
                        "required_structure_refs",
                        "optional",
                    }
                    or (
                        "required_effects" in override
                        and (
                            not isinstance(override["required_effects"], tuple)
                            or any(
                                not _ref(item) for item in override["required_effects"]
                            )
                            or override["required_effects"]
                                != tuple(sorted(set(override["required_effects"])))
                        )
                    )
                    or (
                        "required_proof_reference_source_kinds" in override
                        and (
                            not isinstance(
                                override["required_proof_reference_source_kinds"], tuple
                            )
                            or any(
                                not _ref(item)
                                for item in override["required_proof_reference_source_kinds"]
                            )
                            or override["required_proof_reference_source_kinds"]
                                != tuple(sorted(set(
                                    override["required_proof_reference_source_kinds"]
                                )))
                        )
                    )
                    or (
                        "required_structure_refs" in override
                        and (
                            not isinstance(override["required_structure_refs"], tuple)
                            or any(
                                not _ref(item)
                                for item in override["required_structure_refs"]
                            )
                            or override["required_structure_refs"]
                                != tuple(sorted(set(override["required_structure_refs"])))
                        )
                    )
                    or (
                        "optional" in override
                        and type(override["optional"]) is not bool
                    )
                    for index, override in input_slot_overrides.items()
                )
            )
        )
        or (frame_from_first_input and max_input_slots < 1)
        or (include_witness_manifest and not frame_from_first_input)
        or (witness_subject_from_first_input and not include_witness_manifest)
        or (include_semantic_binding_digest and not include_witness_manifest)
        or any(
            not _ref(field) or field in {
                "condition_gate", "member_proof_refs", "member_proof_refs_digest",
                "obligation_kind", "required_proof_refs_digest",
                "relation_ref", "relation_constraint_basis_digest",
                "proof_target_assignment_digest", "scope_basis_digest",
                "evidence_snapshot_digest", "rule_snapshot_digest",
                "participant_refs_digest", "participant_identity_bindings_digest",
                "environment_derivation_binding_digest", "environment_source_ref",
                "environment_target_refs_digest", "environment_parameter_boundary_digest",
                "relation_constraint_element_refs_digest",
                "relation_constraint_element_bindings_digest",
            }
            or not (
                value is None or type(value) in (bool, int, str)
                or (type(value) is float and value == value and value not in (float("inf"), float("-inf")))
            )
            for field, value in witness_assignment.items()
        )
    ):
        raise ValueError("ECOLOGICAL_OBLIGATION_RULE_V3_INPUT_INVALID")

    slot_overrides = input_slot_overrides or {}
    slots = tuple(
        FiniteRuleInputSlotV3(
            slot_ref="slot:ecological-obligation:" + f"{index:03d}",
            required_effects=slot_overrides.get(index, {}).get("required_effects", ()),
            required_proof_reference_source_kinds=slot_overrides.get(
                index, {}
            ).get(
                "required_proof_reference_source_kinds",
                ("LOCAL_PROOF_CERTIFICATE", "P_ID_RECEIPT"),
            ),
            required_structure_refs=slot_overrides.get(
                index, {}
            ).get("required_structure_refs", ("structure:proof-reference",)),
            optional=slot_overrides.get(
                index, {}
            ).get("optional", not frame_from_first_input or index > 0),
        )
        for index in range(max_input_slots)
    )

    def value_type(value: Any) -> str:
        if type(value) is bool:
            return "boolean"
        if type(value) is int:
            return "integer"
        if type(value) is float:
            return "number"
        if isinstance(value, str):
            return "string"
        return "json"

    output_bindings = [
        FiniteRuleOutputBindingV3(
            "condition_gate", "boolean", {"op": "const", "value": True},
        ),
        FiniteRuleOutputBindingV3(
            "member_proof_refs", "string_list",
            {"op": "union", "path": "assignment.member_proof_refs"},
        ),
        FiniteRuleOutputBindingV3(
            "member_proof_refs_digest", "string",
            {
                "op": "digest",
                "source": {"op": "union", "path": "assignment.member_proof_refs"},
            },
        ),
        FiniteRuleOutputBindingV3(
            "obligation_kind", "string",
            {"op": "const", "value": obligation_kind},
        ),
    ]
    output_bindings.extend(
        FiniteRuleOutputBindingV3(
            field, value_type(value), {"op": "const", "value": value},
        )
        for field, value in witness_assignment.items()
    )
    output_bindings.extend(
        FiniteRuleOutputBindingV3(
            field, "string",
            {"op": "input", "slot_ref": source["slot_ref"], "path": source["path"]},
        )
        for field, source in (witness_input_bindings or {}).items()
    )
    if frame_from_first_input:
        first_slot = slots[0].slot_ref
        frame_sources = {
            "relation_ref": "relation_ref",
            "relation_constraint_basis_digest": "relation_constraint_basis_digest",
            "proof_target_assignment_digest": "proof_target_assignment_digest",
            "scope_basis_digest": "relation_scope_basis_digest",
            "evidence_snapshot_digest": "relation_evidence_snapshot_digest",
            "rule_snapshot_digest": "relation_rule_snapshot_digest",
            "participant_refs_digest": "participant_refs_digest",
            "participant_identity_bindings_digest": "participant_identity_bindings_digest",
            "environment_parameter_boundary_digest": "environment_parameter_boundary_digest",
            "relation_constraint_element_refs_digest": "relation_constraint_element_refs_digest",
            "relation_constraint_element_bindings_digest": "relation_constraint_element_bindings_digest",
        }
        if include_environment_derivation_binding:
            frame_sources.update({
                "environment_derivation_binding_digest": "environment_derivation_binding_digest",
                "environment_source_ref": "environment_source_ref",
                "environment_target_refs_digest": "environment_target_refs_digest",
            })
        if include_witness_manifest:
            frame_sources["obligation_witness_manifest_digest"] = "obligation_witness_manifest_digest"
        if include_semantic_binding_digest:
            frame_sources["relation_semantic_binding_digest"] = "semantic_binding_digest"
        output_bindings.extend(
            FiniteRuleOutputBindingV3(
                field, "string",
                {"op": "input", "slot_ref": first_slot, "path": "assignment." + source_field},
            )
            for field, source_field in frame_sources.items()
        )
        if witness_subject_from_first_input:
            output_bindings.extend((
                FiniteRuleOutputBindingV3(
                    "environment_obligation_witness_manifest_digest", "string",
                    {"op": "input", "slot_ref": first_slot, "path": "assignment.obligation_witness_manifest_digest"},
                ),
                FiniteRuleOutputBindingV3(
                    "environment_obligation_witness_subject_ref", "string",
                    {"op": "input", "slot_ref": first_slot, "path": "assignment.subject_ref"},
                ),
            ))
        output_bindings.append(FiniteRuleOutputBindingV3(
            "required_proof_refs_digest", "string",
            {
                "op": "digest",
                "source": {"op": "union", "path": "assignment.member_proof_refs"},
            },
        ))
    expression = FiniteRuleExpressionV3(
        schema_version="finite-rule/3",
        input_slots=slots,
        domains=(("condition_gate", (True,)),),
        structure_ref_binding={
            "op": "const",
            "value": output_structure_ref or (
                "structure:ecological-obligation:" + obligation_kind.lower()
            ),
        },
        output_bindings=tuple(sorted(output_bindings, key=lambda item: item.field)),
        condition={"op": "eq", "field": "condition_gate", "value": True},
        effect=output_effect or ("ECOLOGICAL_OBLIGATION:" + obligation_kind + ":PROVEN"),
    )
    issues = validate_finite_rule_v3(expression, max_input_slots=max_input_slots)
    if issues:
        raise ValueError("ECOLOGICAL_OBLIGATION_RULE_V3_INVALID|" + "|".join(issues))
    return expression


def build_ecological_relation_obligation_node_v2(
    *,
    node_ref: str,
    rule_ref: str,
    rule_version: str,
    rule_digest: str,
    claim_ref: str,
    expression,
    proof_refs: tuple[str, ...],
    proof_reference_bindings: tuple[EcologicalProofReferenceBinding, ...],
    proof_reference_nodes: tuple[ProofCertificateNodeV2, ...],
    witness_source_proof_ref: str = "",
) -> ProofCertificateNodeV2:
    """Instantiate one relation obligation node from typed proof-reference leaves."""
    from .finite_rule_v2 import (
        FiniteRuleExpressionV3, evaluate_finite_rule_v3,
    )

    if (
        not _ref(node_ref) or not node_ref.startswith("proof-node:")
        or not _ref(rule_ref) or not rule_ref.startswith("rule:")
        or not _ref(rule_version)
        or not _sha(rule_digest)
        or not _ref(claim_ref) or not claim_ref.startswith("claim:")
        or not isinstance(expression, FiniteRuleExpressionV3)
        or not isinstance(proof_refs, tuple)
        or proof_refs != tuple(sorted(set(proof_refs)))
        or any(not (_ref(item) and item.startswith("proof:")) for item in proof_refs)
        or not isinstance(proof_reference_bindings, tuple)
        or not isinstance(proof_reference_nodes, tuple)
        or (witness_source_proof_ref and (not _ref(witness_source_proof_ref) or witness_source_proof_ref not in proof_refs))
    ):
        raise ValueError("ECOLOGICAL_OBLIGATION_NODE_BUILD_INPUT_INVALID")

    binding_by_proof_ref = {
        item.proof_ref: item for item in proof_reference_bindings
        if isinstance(item, EcologicalProofReferenceBinding)
    }
    node_by_ref = {
        item.node_ref: item for item in proof_reference_nodes
        if isinstance(item, ProofCertificateNodeV2)
    }
    if (
        len(binding_by_proof_ref) != len(proof_reference_bindings)
        or len(node_by_ref) != len(proof_reference_nodes)
        or any(item not in binding_by_proof_ref for item in proof_refs)
        or len(proof_refs) > len(expression.input_slots)
    ):
        raise ValueError("ECOLOGICAL_OBLIGATION_NODE_PROOF_REFERENCE_SET_INVALID")

    selected_sorted = tuple(sorted(
        (
            (
                binding_by_proof_ref[proof_ref],
                node_by_ref.get(binding_by_proof_ref[proof_ref].certificate_node_ref),
            )
            for proof_ref in proof_refs
        ),
        key=lambda item: item[0].certificate_node_ref,
    ))
    if any(node is None for _binding, node in selected_sorted):
        raise ValueError("ECOLOGICAL_OBLIGATION_NODE_PROOF_REFERENCE_NODE_MISSING")
    if witness_source_proof_ref:
        witness_item = next(
            (item for item in selected_sorted if item[0].proof_ref == witness_source_proof_ref),
            None,
        )
        if witness_item is None:
            raise ValueError("ECOLOGICAL_OBLIGATION_NODE_WITNESS_SOURCE_MISSING")
        selected = (witness_item,) + tuple(item for item in selected_sorted if item != witness_item)
    else:
        selected = selected_sorted
    if any(node is None for _binding, node in selected):
        raise ValueError("ECOLOGICAL_OBLIGATION_NODE_PROOF_REFERENCE_NODE_MISSING")

    selected_slots = tuple(expression.input_slots[:len(selected)])
    input_outputs = {
        slot.slot_ref: node.output_structure
        for slot, (_binding, node) in zip(selected_slots, selected)
    }
    evaluation = evaluate_finite_rule_v3(expression, input_outputs)
    expected_kind = expression.effect.removeprefix(
        "ECOLOGICAL_OBLIGATION:"
    ).removesuffix(":PROVEN")
    if (
        evaluation.status.value != "PASS"
        or not isinstance(evaluation.output, Mapping)
        or evaluation.output.get("effect") != expression.effect
        or not isinstance(evaluation.output.get("assignment"), Mapping)
        or evaluation.output["assignment"].get("obligation_kind") != expected_kind
    ):
        raise ValueError("ECOLOGICAL_OBLIGATION_NODE_RULE_EVALUATION_FAILED")
    node = ProofCertificateNodeV2(
        node_ref=node_ref,
        rule_ref=rule_ref,
        rule_version=rule_version,
        rule_digest=rule_digest,
        input_node_refs=tuple(item.node_ref for _binding, item in selected),
        input_slot_refs=tuple(item.slot_ref for item in selected_slots),
        claim_ref=claim_ref,
        evidence_refs=(),
        assumption_refs=(),
        output_structure=evaluation.output,
        output_digest=evaluation.output_digest,
    )
    node_issues = node.validate()
    if node_issues:
        raise ValueError(
            "ECOLOGICAL_OBLIGATION_NODE_BUILD_FAILED|" + "|".join(node_issues)
        )
    return node


def derive_ecological_proof_obligation_bindings_v2(
    *,
    proof_reference_bindings: tuple[EcologicalProofReferenceBinding, ...],
    proof_reference_nodes: tuple[ProofCertificateNodeV2, ...],
    obligation_nodes: tuple[ProofCertificateNodeV2, ...],
    expected_obligation_kinds: tuple[str, ...] | None = None,
    identity_proof_refs_separate: bool = False,
) -> tuple[EcologicalProofObligationBinding, ...]:
    """Derive obligation bindings from the canonical certificate DAG nodes.

    This is the single metadata derivation owner; semantic role/subject and
    exact relation-edge validation remain in the relation artifact validator.
    """
    if (
        not isinstance(proof_reference_bindings, tuple)
        or not proof_reference_bindings
        or any(
            not isinstance(item, EcologicalProofReferenceBinding) or item.validate()
            for item in proof_reference_bindings
        )
        or tuple(item.proof_ref for item in proof_reference_bindings)
            != tuple(sorted({item.proof_ref for item in proof_reference_bindings}))
        or not isinstance(proof_reference_nodes, tuple)
        or any(
            not isinstance(item, ProofCertificateNodeV2) or item.validate()
            for item in proof_reference_nodes
        )
        or tuple(item.node_ref for item in proof_reference_nodes)
            != tuple(sorted({item.node_ref for item in proof_reference_nodes}))
        or len(proof_reference_nodes) != len(proof_reference_bindings)
        or {item.node_ref for item in proof_reference_nodes}
            != {item.certificate_node_ref for item in proof_reference_bindings}
        or not isinstance(obligation_nodes, tuple)
        or not obligation_nodes
        or any(
            not isinstance(item, ProofCertificateNodeV2) or item.validate()
            for item in obligation_nodes
        )
        or len({item.node_ref for item in obligation_nodes}) != len(obligation_nodes)
        or type(identity_proof_refs_separate) is not bool
        or (
            expected_obligation_kinds is not None
            and (
                not isinstance(expected_obligation_kinds, tuple)
                or any(not isinstance(item, str) or not item for item in expected_obligation_kinds)
            )
        )
    ):
        raise ValueError("ECOLOGICAL_PROOF_OBLIGATION_BINDING_DERIVATION_INPUT_INVALID")

    proof_binding_by_node_ref = {
        item.certificate_node_ref: item
        for item in proof_reference_bindings
    }
    for node in proof_reference_nodes:
        binding = proof_binding_by_node_ref[node.node_ref]
        if (
            node.rule_ref != binding.rule_ref
            or node.rule_version != binding.rule_version
            or node.rule_digest != binding.rule_digest
            or node.output_digest != binding.expected_output_digest
            or (
                identity_proof_refs_separate
                and node.output_structure != ecological_proof_reference_output_v2(binding)
            )
        ):
            raise ValueError("ECOLOGICAL_PROOF_REFERENCE_NODE_BINDING_MISMATCH")
    all_proof_refs = tuple(item.proof_ref for item in proof_reference_bindings)
    identity_proof_refs = tuple(sorted(
        item.proof_ref for item in proof_reference_bindings
        if item.source_kind == "P_ID_RECEIPT"
    ))
    local_proof_refs = tuple(sorted(
        item.proof_ref for item in proof_reference_bindings
        if item.source_kind == "LOCAL_PROOF_CERTIFICATE"
    ))
    grouped: dict[str, list[tuple[ProofCertificateNodeV2, tuple[str, ...]]]] = {}
    used_proof_refs_by_kind: dict[str, set[str]] = {}
    for node in obligation_nodes:
        effect = node.output_structure.get("effect")
        prefix = "ECOLOGICAL_OBLIGATION:"
        suffix = ":PROVEN"
        if (
            not isinstance(effect, str)
            or not effect.startswith(prefix)
            or not effect.endswith(suffix)
        ):
            raise ValueError("ECOLOGICAL_PROOF_OBLIGATION_NODE_EFFECT_INVALID")
        obligation_kind = effect[len(prefix):-len(suffix)]
        if not _ref(obligation_kind):
            raise ValueError("ECOLOGICAL_PROOF_OBLIGATION_KIND_INVALID")
        # Node/slot pairs are positional proof inputs. For witness-bearing
        # obligations the witness source is intentionally placed in the first
        # canonical slot; sorting node refs independently would destroy that
        # binding. The builder provides deterministic witness-first ordering,
        # while this boundary enforces uniqueness, canonical slot order and
        # exact membership in the declared proof-reference leaves.
        if (
            len(node.input_node_refs) != len(set(node.input_node_refs))
            or node.input_slot_refs != tuple(sorted(set(node.input_slot_refs)))
            or len(node.input_node_refs) != len(node.input_slot_refs)
            or any(ref not in proof_binding_by_node_ref for ref in node.input_node_refs)
        ):
            raise ValueError("ECOLOGICAL_PROOF_OBLIGATION_INPUT_NOT_A_CANONICAL_PROOF_REFERENCE_SET")
        input_bindings = tuple(
            proof_binding_by_node_ref[ref] for ref in node.input_node_refs
        )
        input_refs = tuple(item.proof_ref for item in input_bindings)
        if identity_proof_refs_separate and (
            not isinstance(node.output_structure.get("assignment"), Mapping)
            or tuple(node.output_structure["assignment"].get("member_proof_refs", ()))
                != tuple(sorted(input_refs))
            or node.output_structure["assignment"].get("member_proof_refs_digest")
                != digest(list(sorted(input_refs)))
        ):
            raise ValueError("ECOLOGICAL_PROOF_OBLIGATION_MEMBER_REFERENCE_BINDING_INVALID")
        used_proof_refs_by_kind.setdefault(obligation_kind, set()).update(input_refs)
        if identity_proof_refs_separate:
            identity_inputs = tuple(sorted(
                item.proof_ref for item in input_bindings
                if item.source_kind == "P_ID_RECEIPT"
            ))
            local_inputs = tuple(sorted(
                item.proof_ref for item in input_bindings
                if item.source_kind == "LOCAL_PROOF_CERTIFICATE"
            ))
            if obligation_kind == "PARTICIPANT_P_ID_VALID":
                if identity_inputs != identity_proof_refs or local_inputs:
                    raise ValueError(
                        "ECOLOGICAL_PROOF_OBLIGATION_PARTICIPANT_IDENTITY_INPUTS_INVALID"
                    )
            elif identity_inputs:
                raise ValueError(
                    "ECOLOGICAL_PROOF_OBLIGATION_IDENTITY_RECEIPT_SCOPE_INVALID"
                )
            required_proof_refs = local_inputs
        else:
            required_proof_refs = tuple(sorted(input_refs))
        grouped.setdefault(obligation_kind, []).append((node, required_proof_refs))

    derived = []
    for obligation_kind in sorted(grouped):
        items = sorted(grouped[obligation_kind], key=lambda item: item[0].node_ref)
        effects = {item[0].output_structure.get("effect") for item in items}
        if effects != {
            "ECOLOGICAL_OBLIGATION:" + obligation_kind + ":PROVEN"
        }:
            raise ValueError("ECOLOGICAL_PROOF_OBLIGATION_NODE_GROUP_INCONSISTENT")
        nodes = tuple(item[0] for item in items)
        required_proof_refs = tuple(sorted({
            proof_ref for _node, refs in items for proof_ref in refs
        }))
        binding = EcologicalProofObligationBinding(
            obligation_kind=obligation_kind,
            certificate_node_refs=tuple(item.node_ref for item in nodes),
            rule_refs=tuple(item.rule_ref for item in nodes),
            rule_versions=tuple(item.rule_version for item in nodes),
            rule_digests=tuple(item.rule_digest for item in nodes),
            required_proof_refs=required_proof_refs,
            expected_effect="ECOLOGICAL_OBLIGATION:" + obligation_kind + ":PROVEN",
            expected_output_digests=tuple(item.output_digest for item in nodes),
        )
        issues = binding.validate()
        if issues:
            raise ValueError(
                "ECOLOGICAL_PROOF_OBLIGATION_BINDING_DERIVED_INVALID|"
                + "|".join(issues)
            )
        derived.append(binding)

    derived_kinds = tuple(sorted(grouped))
    if (
        expected_obligation_kinds is not None
        and derived_kinds != tuple(sorted(set(expected_obligation_kinds)))
    ):
        raise ValueError("ECOLOGICAL_PROOF_OBLIGATION_KIND_COVERAGE_INVALID")
    used_refs = tuple(sorted({
        proof_ref for binding in derived for proof_ref in binding.required_proof_refs
    }))
    if identity_proof_refs_separate:
        identity_obligation_refs = tuple(sorted(
            used_proof_refs_by_kind.get("PARTICIPANT_P_ID_VALID", set())
        ))
        all_used_refs = tuple(sorted(set().union(
            *used_proof_refs_by_kind.values()
        ))) if used_proof_refs_by_kind else ()
        if (
            used_refs != local_proof_refs
            or identity_obligation_refs != identity_proof_refs
            or all_used_refs != tuple(sorted(all_proof_refs))
        ):
            raise ValueError("ECOLOGICAL_PROOF_OBLIGATION_PROOF_REFERENCE_COVERAGE_INVALID")
    elif used_refs != tuple(sorted(all_proof_refs)):
        raise ValueError("ECOLOGICAL_PROOF_OBLIGATION_PROOF_REFERENCE_COVERAGE_INVALID")
    return tuple(derived)


def validate_r01_role_subject_bindings(
    *,
    proof_reference_bindings: tuple[EcologicalProofReferenceBinding, ...],
    obligation_bindings: tuple[EcologicalProofObligationBinding, ...],
    element_bindings: tuple[EcologicalRelationConstraintElementProofInputV2, ...],
    environment_derivation_binding: EcologicalEnvironmentDerivationArtifactBinding | None,
    required_proof_refs: tuple[str, ...],
    relation_ref: str,
    scope_id: str,
    participant_refs: tuple[str, ...],
) -> tuple[str, ...]:
    """Check each R01 proof role/subject against its canonical obligation and typed relation frame."""
    if (
        not isinstance(proof_reference_bindings, tuple)
        or not isinstance(obligation_bindings, tuple)
        or not isinstance(element_bindings, tuple)
        or not isinstance(required_proof_refs, tuple)
        or not isinstance(participant_refs, tuple)
        or not _ref(relation_ref)
        or not _ref(scope_id)
        or any(not isinstance(item, EcologicalProofReferenceBinding)
               for item in proof_reference_bindings)
        or any(not isinstance(item, EcologicalProofObligationBinding)
               for item in obligation_bindings)
        or any(not isinstance(item, EcologicalRelationConstraintElementProofInputV2)
               for item in element_bindings)
    ):
        return ("ECOLOGICAL_PROOF_ARTIFACT_ROLE_SUBJECT_INPUT_INVALID",)
    role_by_proof_ref = {
        item.proof_ref: (item.semantic_role, item.subject_ref)
        for item in proof_reference_bindings
    }
    element_role_by_ref = {}
    issues = []
    for element in element_bindings:
        element_role_by_ref[element.constraint_proof_ref] = (
            "R01_RSN_ELEMENT_ESTABLISHMENT", element.constraint_ref,
        )
        element_role_by_ref[element.minimality_proof_ref] = (
            "R01_RSN_ELEMENT_DENIAL_COLLAPSE", element.constraint_ref,
        )
        element_role_by_ref[element.non_substitution_proof_ref] = (
            "R01_RSN_ELEMENT_NON_SUBSTITUTION", element.constraint_ref,
        )
        if element.schema_version != "lcse-rsn-element-proof-input/3":
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_RSN_DENIAL_SUBJECT_SCHEMA_REQUIRED")
            continue
        subject_bindings = tuple(element.p_id_denial_subject_bindings)
        if (
            len(subject_bindings) != len(element.p_id_denial_proof_refs)
            or tuple(sorted(proof_ref for proof_ref, _ in subject_bindings))
                != tuple(element.p_id_denial_proof_refs)
            or tuple(sorted(participant_ref for _, participant_ref in subject_bindings))
                != tuple(element.ca_participant_refs)
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_RSN_DENIAL_SUBJECT_COVERAGE_MISMATCH")
        for proof_ref, participant_ref in subject_bindings:
            element_role_by_ref[proof_ref] = (
                "R01_PARTICIPANT_P_ID_DENIAL", participant_ref,
            )

    environment = environment_derivation_binding
    source_ref = getattr(environment, "source_ref", "")
    target_refs = tuple(getattr(environment, "target_refs", ()))
    parameter_ref = getattr(environment, "parameter_ref", "")
    target_denial_by_ref = {
        item.proof_ref: item.target_ref
        for item in getattr(environment, "denial_witness_bindings", ())
    }
    for proof_ref, target_ref in target_denial_by_ref.items():
        if role_by_proof_ref.get(proof_ref) != (
            "R01_DERIVED_TARGET_P_ID_DENIAL", target_ref,
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_TARGET_DENIAL_ROLE_SUBJECT_MISMATCH")

    mapped_refs = tuple(sorted({
        proof_ref for item in obligation_bindings
        for proof_ref in item.required_proof_refs
    }))
    if mapped_refs != required_proof_refs:
        issues.append("ECOLOGICAL_PROOF_ARTIFACT_OBLIGATION_ROLE_REF_COVERAGE_MISMATCH")

    for obligation in obligation_bindings:
        kind = obligation.obligation_kind
        refs = tuple(obligation.required_proof_refs)
        if kind == "PARTICIPANT_P_ID_VALID":
            if refs:
                issues.append(
                    "ECOLOGICAL_PROOF_ARTIFACT_PARTICIPANT_IDENTITY_RECEIPTS_MUST_BE_SEPARATE"
                )
            identity_bindings = tuple(
                item for item in proof_reference_bindings
                if item.source_kind == "P_ID_RECEIPT"
            )
            if identity_bindings and (
                tuple(sorted(item.participant_ref for item in identity_bindings))
                    != tuple(sorted(participant_refs))
                or any(
                    role_by_proof_ref.get(item.proof_ref)
                        != ("PARTICIPANT_P_ID_IDENTITY", item.participant_ref)
                    for item in identity_bindings
                )
            ):
                issues.append(
                    "ECOLOGICAL_PROOF_ARTIFACT_PARTICIPANT_IDENTITY_ROLE_SUBJECT_MISMATCH"
                )
        elif kind == "PARTICIPANT_IDENTITY_INDEPENDENCE":
            subjects = []
            for proof_ref in refs:
                role, subject = role_by_proof_ref.get(proof_ref, ("", ""))
                if role != "R01_PARTICIPANT_IDENTITY_INDEPENDENCE" or subject not in participant_refs:
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_PARTICIPANT_INDEPENDENCE_ROLE_SUBJECT_MISMATCH")
                subjects.append(subject)
            if refs and (
                len(refs) != len(participant_refs)
                or tuple(sorted(subjects)) != tuple(sorted(participant_refs))
            ):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_PARTICIPANT_INDEPENDENCE_SUBJECT_COVERAGE_MISMATCH")
        elif kind == "R_SN_DERIVED_FROM_PARTICIPANT_P_ID":
            for proof_ref in refs:
                actual = role_by_proof_ref.get(proof_ref, ("", ""))
                if actual != element_role_by_ref.get(proof_ref):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_RSN_DERIVATION_ROLE_SUBJECT_MISMATCH")
        elif kind == "SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING":
            for proof_ref in refs:
                if role_by_proof_ref.get(proof_ref) != (
                    "R01_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING", scope_id,
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCOPE_BINDING_ROLE_SUBJECT_MISMATCH")
        elif kind == "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED":
            expected = {
                proof_ref: pair for proof_ref, pair in element_role_by_ref.items()
                if pair[0] == "R01_RSN_ELEMENT_ESTABLISHMENT"
            }
            if set(refs) != set(expected) or any(
                role_by_proof_ref.get(proof_ref) != expected[proof_ref]
                for proof_ref in refs if proof_ref in expected
            ):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_RSN_ESTABLISHMENT_ROLE_SUBJECT_MISMATCH")
        elif kind == "RELATION_CONSTRAINT_ELEMENTS_MINIMAL":
            expected = {
                proof_ref: pair for proof_ref, pair in element_role_by_ref.items()
                if pair[0] in {
                    "R01_RSN_ELEMENT_DENIAL_COLLAPSE",
                    "R01_PARTICIPANT_P_ID_DENIAL",
                }
            }
            if set(refs) != set(expected) or any(
                role_by_proof_ref.get(proof_ref) != expected[proof_ref]
                for proof_ref in refs if proof_ref in expected
            ):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_RSN_MINIMALITY_ROLE_SUBJECT_MISMATCH")
        elif kind == "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE":
            expected = {
                proof_ref: pair for proof_ref, pair in element_role_by_ref.items()
                if pair[0] == "R01_RSN_ELEMENT_NON_SUBSTITUTION"
            }
            if set(refs) != set(expected) or any(
                role_by_proof_ref.get(proof_ref) != expected[proof_ref]
                for proof_ref in refs if proof_ref in expected
            ):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_RSN_NON_SUBSTITUTION_ROLE_SUBJECT_MISMATCH")
        elif kind == "ENVIRONMENT_PARAMETER_ANCHORED":
            for proof_ref in refs:
                if role_by_proof_ref.get(proof_ref) != (
                    "R01_ENVIRONMENT_PARAMETER_ANCHOR", parameter_ref,
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_PARAMETER_ROLE_SUBJECT_MISMATCH")
        elif kind == "SOURCE_CORE_PRESERVED":
            for proof_ref in refs:
                if role_by_proof_ref.get(proof_ref) != (
                    "R01_SOURCE_CORE_PRESERVATION", source_ref,
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_SOURCE_CORE_ROLE_SUBJECT_MISMATCH")
        elif kind == "SOURCE_NON_ALIENATION":
            for proof_ref in refs:
                if role_by_proof_ref.get(proof_ref) != (
                    "R01_SOURCE_NON_ALIENATION", source_ref,
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_SOURCE_NON_ALIENATION_ROLE_SUBJECT_MISMATCH")
        elif kind == "TARGETS_INDEPENDENT":
            subjects = []
            for proof_ref in refs:
                role, subject = role_by_proof_ref.get(proof_ref, ("", ""))
                if role != "R01_TARGET_IDENTITY_INDEPENDENCE" or subject not in participant_refs:
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_TARGET_INDEPENDENCE_ROLE_SUBJECT_MISMATCH")
                subjects.append(subject)
            if (
                len(refs) != len(participant_refs)
                or tuple(sorted(subjects)) != tuple(sorted(participant_refs))
            ):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_TARGET_INDEPENDENCE_SUBJECT_COVERAGE_MISMATCH")
        elif kind == "TARGET_DENIAL_COLLAPSES_SOURCE_CORE":
            subjects = []
            for proof_ref in refs:
                role, subject = role_by_proof_ref.get(proof_ref, ("", ""))
                target_denial_role = (
                    role == "R01_DERIVED_TARGET_P_ID_DENIAL"
                    and target_denial_by_ref.get(proof_ref) == subject
                    and subject in target_refs
                )
                if not target_denial_role:
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_TARGET_COLLAPSE_ROLE_SUBJECT_MISMATCH")
                subjects.append(subject)
            if (
                len(refs) != len(target_refs)
                or tuple(sorted(subjects)) != tuple(sorted(target_refs))
            ):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_TARGET_COLLAPSE_SUBJECT_COVERAGE_MISMATCH")
        else:
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_OBLIGATION_ROLE_UNSUPPORTED")

    for proof_ref in required_proof_refs:
        role, subject = role_by_proof_ref.get(proof_ref, ("", ""))
        if not role or not subject or role in {
            "R01_RELATION_PROOF_OBLIGATION", "R01_GENERIC_REQUIRED_PROOF",
        }:
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_ROLE_SUBJECT_REQUIRED")
    return tuple(sorted(set(issues)))

@dataclass(frozen=True)
class EcologicalParticipantIdentityProofBinding:
    participant_ref: str
    proof_ref: str
    receipt_ref: str
    identity_contract_ref: str
    identity_scope_digest: str
    certificate_digest: str
    checker_version: str
    candidate_language_digest: str
    candidate_language_complete: str

    def body(self) -> dict[str, str]:
        return {
            "participant_ref": self.participant_ref,
            "proof_ref": self.proof_ref,
            "receipt_ref": self.receipt_ref,
            "identity_contract_ref": self.identity_contract_ref,
            "identity_scope_digest": self.identity_scope_digest,
            "certificate_digest": self.certificate_digest,
            "checker_version": self.checker_version,
            "candidate_language_digest": self.candidate_language_digest,
            "candidate_language_complete": self.candidate_language_complete,
        }

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not _ref(self.participant_ref):
            issues.append("ECOLOGICAL_P_ID_BINDING_PARTICIPANT_INVALID")
        if (not isinstance(self.receipt_ref, str)
            or not self.receipt_ref.startswith("p-id-receipt-sha256:")
            or not _sha(self.receipt_ref.removeprefix("p-id-receipt-sha256:"))):
            issues.append("ECOLOGICAL_P_ID_BINDING_RECEIPT_REF_INVALID")
        receipt_digest = (
            self.receipt_ref.removeprefix("p-id-receipt-sha256:")
            if isinstance(self.receipt_ref, str) else ""
        )
        if self.proof_ref != "proof:p-id:" + receipt_digest:
            issues.append("ECOLOGICAL_P_ID_BINDING_PROOF_REF_MISMATCH")
        if (not isinstance(self.identity_contract_ref, str)
            or not self.identity_contract_ref.startswith("ps-identity-contract-sha256:")
            or not _sha(self.identity_contract_ref.removeprefix("ps-identity-contract-sha256:"))):
            issues.append("ECOLOGICAL_P_ID_BINDING_CONTRACT_REF_INVALID")
        for name, value in (
            ("IDENTITY_SCOPE", self.identity_scope_digest),
            ("CERTIFICATE", self.certificate_digest),
            ("CANDIDATE_LANGUAGE", self.candidate_language_digest),
        ):
            if not _sha(value):
                issues.append("ECOLOGICAL_P_ID_BINDING_" + name + "_DIGEST_INVALID")
        if not _ref(self.checker_version):
            issues.append("ECOLOGICAL_P_ID_BINDING_CHECKER_VERSION_INVALID")
        if self.candidate_language_complete != "true":
            issues.append("ECOLOGICAL_P_ID_BINDING_LANGUAGE_NOT_COMPLETE")
        return tuple(sorted(set(issues)))


def build_ecological_participant_identity_bindings(
    identity_results: tuple[Any, ...], *, scope_snapshot,
    participant_refs: tuple[str, ...],
) -> tuple[EcologicalParticipantIdentityProofBinding, ...]:
    """Create non-circular artifact bindings from already locked participant P_id results."""
    if (not isinstance(identity_results, tuple) or not isinstance(participant_refs, tuple)
        or participant_refs != tuple(sorted(set(participant_refs)))
        or any(not _ref(item) for item in participant_refs)):
        raise ValueError("ECOLOGICAL_P_ID_BINDING_INPUT_INVALID")
    results_by_target = {}
    for result in identity_results:
        target_ref = getattr(result, "target_structure_ref", None)
        if not _ref(target_ref) or target_ref in results_by_target:
            raise ValueError("ECOLOGICAL_P_ID_BINDING_RESULT_DUPLICATE_OR_INVALID")
        results_by_target[target_ref] = result
    if set(results_by_target) != set(participant_refs):
        raise ValueError("ECOLOGICAL_P_ID_BINDING_PARTICIPANT_COVERAGE_MISMATCH")
    bindings = []
    for participant_ref in participant_refs:
        result = results_by_target[participant_ref]
        proof = getattr(result, "proof_record", None)
        receipt = getattr(result, "receipt", None)
        identity_scope = scope_snapshot.to_identity_local_scope(participant_ref)
        receipt_ref = getattr(receipt, "receipt_ref", "")
        binding = EcologicalParticipantIdentityProofBinding(
            participant_ref=participant_ref,
            proof_ref=getattr(proof, "proof_ref", ""),
            receipt_ref=receipt_ref,
            identity_contract_ref=getattr(receipt, "identity_contract_ref", ""),
            identity_scope_digest=getattr(receipt, "scope_digest", ""),
            certificate_digest=getattr(receipt, "certificate_digest", ""),
            checker_version=getattr(receipt, "checker_version", ""),
            candidate_language_digest=getattr(receipt, "candidate_language_digest", ""),
            candidate_language_complete=getattr(receipt, "candidate_language_complete", ""),
        )
        if (not getattr(result, "locked", False)
            or getattr(getattr(result, "status", None), "value", getattr(result, "status", None)) != "LOCKED_WITHIN_SCOPE"
            or getattr(proof, "instance_ref", None) != participant_ref
            or getattr(getattr(proof, "proof_kind", None), "value", None) != "STRUCTURAL_IDENTITY"
            or getattr(getattr(proof, "scope", None), "scope_digest", None) != identity_scope.scope_digest
            or getattr(result, "scope_digest", None) != identity_scope.scope_digest
            or getattr(receipt, "scope_digest", None) != identity_scope.scope_digest
            or getattr(receipt, "target_structure_ref", None) != participant_ref
            or getattr(proof, "certificate_digest", None) != binding.certificate_digest
            or getattr(proof, "checker_version", None) != binding.checker_version
            or getattr(receipt, "validate", lambda: ("INVALID",))()
            or binding.validate()):
            raise ValueError("ECOLOGICAL_P_ID_BINDING_RESULT_NOT_LOCKED")
        bindings.append(binding)
    return tuple(bindings)



@dataclass(frozen=True)
class EcologicalEnvironmentDenialProofBinding:
    """Content-addressed counterfactual witness for one independently derived target."""

    target_ref: str
    proof_ref: str
    witness_body: Mapping[str, Any]

    def body(self) -> dict[str, Any]:
        return {
            "target_ref": self.target_ref,
            "proof_ref": self.proof_ref,
            "witness_body": dict(self.witness_body),
        }

    @property
    def witness_digest(self) -> str:
        return str(self.witness_body.get("witness_digest", ""))

    def validate(
        self, *, source_ref: str, parameter_ref: str, boundary_digest: str,
    ) -> tuple[str, ...]:
        issues: list[str] = []
        if not _ref(self.target_ref) or self.target_ref == source_ref:
            issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_BINDING_TARGET_INVALID")
        if not _ref(self.proof_ref) or not self.proof_ref.startswith("proof:"):
            issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_BINDING_PROOF_REF_INVALID")
        if not isinstance(self.witness_body, Mapping):
            return tuple(sorted(set(issues + [
                "ECOLOGICAL_ENVIRONMENT_DENIAL_BINDING_WITNESS_INVALID",
            ])))
        witness = dict(self.witness_body)
        witness_digest = witness.pop("witness_digest", None)
        if (
            witness.get("schema") != "lcse-ecological-environment-denial-witness/1"
            or witness.get("source_ref") != source_ref
            or witness.get("target_ref") != self.target_ref
            or witness.get("parameter_ref") != parameter_ref
            or witness.get("boundary_digest") != boundary_digest
            or not _sha(witness_digest)
            or witness_digest != digest(witness)
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_BINDING_WITNESS_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalEnvironmentDerivationArtifactBinding:
    """Canonical R01 payload carried by the durable ecological relation artifact.

    The baseline P_id receipt is nested under the source-core proof edge; each
    derived target has its own independently replayable counterfactual denial
    proof. This payload binds those identities without conflating the baseline
    receipt with the current participant receipt set.
    """

    source_ref: str
    target_refs: tuple[str, ...]
    parameter_boundary_body: Mapping[str, Any]
    baseline_parent_proof_ref: str
    baseline_source_proof_ref: str
    baseline_source_receipt_ref: str
    baseline_source_contract_ref: str
    baseline_source_scope_digest: str
    baseline_source_certificate_digest: str
    baseline_candidate_language_digest: str
    baseline_source_projection_digest: str
    expanded_source_projection_digest: str
    target_projection_digests: tuple[tuple[str, str], ...]
    denial_witness_bindings: tuple[EcologicalEnvironmentDenialProofBinding, ...]

    @property
    def parameter_ref(self) -> str:
        return str(self.parameter_boundary_body.get("parameter_ref", ""))

    @property
    def parameter_boundary_digest(self) -> str:
        return digest(dict(self.parameter_boundary_body))

    def body(self) -> dict[str, Any]:
        return {
            "schema": "lcse-ecological-environment-derivation-artifact/1",
            "source_ref": self.source_ref,
            "target_refs": list(self.target_refs),
            "parameter_boundary_body": dict(self.parameter_boundary_body),
            "parameter_boundary_digest": self.parameter_boundary_digest,
            "baseline_parent_proof_ref": self.baseline_parent_proof_ref,
            "baseline_source_proof_ref": self.baseline_source_proof_ref,
            "baseline_source_receipt_ref": self.baseline_source_receipt_ref,
            "baseline_source_contract_ref": self.baseline_source_contract_ref,
            "baseline_source_scope_digest": self.baseline_source_scope_digest,
            "baseline_source_certificate_digest": self.baseline_source_certificate_digest,
            "baseline_candidate_language_digest": self.baseline_candidate_language_digest,
            "baseline_source_projection_digest": self.baseline_source_projection_digest,
            "expanded_source_projection_digest": self.expanded_source_projection_digest,
            "target_projection_digests": [
                [ref, value] for ref, value in self.target_projection_digests
            ],
            "denial_witness_bindings": [
                item.body() for item in self.denial_witness_bindings
            ],
        }

    @property
    def content_digest(self) -> str:
        return digest(self.body())

    def validate(
        self, *, participant_refs: tuple[str, ...], required_proof_refs: tuple[str, ...],
    ) -> tuple[str, ...]:
        issues: list[str] = []
        if not isinstance(participant_refs, tuple) or not isinstance(required_proof_refs, tuple):
            return ("ECOLOGICAL_ENVIRONMENT_ARTIFACT_REFERENCE_CONTEXT_INVALID",)

        boundary = (
            dict(self.parameter_boundary_body)
            if isinstance(self.parameter_boundary_body, Mapping) else {}
        )
        boundary_digest_fields = (
            "baseline_value_digest", "expanded_value_digest",
            "baseline_scope_basis_digest", "expanded_scope_basis_digest",
            "baseline_object_domain_digest", "expanded_object_domain_digest",
            "baseline_evidence_snapshot_digest", "expanded_evidence_snapshot_digest",
            "baseline_rule_snapshot_digest", "expanded_rule_snapshot_digest",
        )
        boundary_anchor_fields = (
            "logic_layer_ref", "precision_ref", "limiting_standard_ref",
            "application_range_ref", "time_window_ref", "rank_ref",
        )
        if (
            boundary.get("schema") != "lcse-ecological-environment-parameter-boundary/1"
            or not _ref(boundary.get("parameter_ref"))
            or any(not _sha(boundary.get(name)) for name in boundary_digest_fields)
            or any(not _ref(boundary.get(name)) for name in boundary_anchor_fields)
            or boundary.get("baseline_value_digest") == boundary.get("expanded_value_digest")
            or boundary.get("baseline_scope_basis_digest") == boundary.get("expanded_scope_basis_digest")
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_ARTIFACT_PARAMETER_BOUNDARY_INVALID")
        if not _ref(self.source_ref):
            issues.append("ECOLOGICAL_ENVIRONMENT_ARTIFACT_SOURCE_INVALID")

        if (
            not isinstance(self.target_refs, tuple)
            or not self.target_refs
            or self.target_refs != tuple(sorted(set(self.target_refs)))
            or any(not _ref(item) or item == self.source_ref for item in self.target_refs)
            or tuple(sorted((self.source_ref, *self.target_refs))) != participant_refs
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_ARTIFACT_TARGETS_INVALID")

        if (
            not _ref(self.parameter_ref)
            or self.parameter_ref != boundary.get("parameter_ref")
            or not _sha(self.parameter_boundary_digest)
            or self.parameter_boundary_digest != digest(boundary)
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_ARTIFACT_PARAMETER_BOUNDARY_DIGEST_MISMATCH")

        if (
            not _ref(self.baseline_parent_proof_ref)
            or self.baseline_parent_proof_ref not in required_proof_refs
            or not isinstance(self.baseline_source_proof_ref, str)
            or not self.baseline_source_proof_ref.startswith("proof:p-id:")
            or not isinstance(self.baseline_source_receipt_ref, str)
            or not self.baseline_source_receipt_ref.startswith("p-id-receipt-sha256:")
            or self.baseline_source_proof_ref != (
                "proof:p-id:" + self.baseline_source_receipt_ref.removeprefix("p-id-receipt-sha256:")
            )
            or not isinstance(self.baseline_source_contract_ref, str)
            or not self.baseline_source_contract_ref.startswith("ps-identity-contract-sha256:")
            or not _sha(self.baseline_source_contract_ref.removeprefix("ps-identity-contract-sha256:"))
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_ARTIFACT_BASELINE_SOURCE_BINDING_INVALID")

        for name, value in (
            ("SCOPE", self.baseline_source_scope_digest),
            ("CERTIFICATE", self.baseline_source_certificate_digest),
            ("CANDIDATE_LANGUAGE", self.baseline_candidate_language_digest),
            ("BASELINE_PROJECTION", self.baseline_source_projection_digest),
            ("EXPANDED_PROJECTION", self.expanded_source_projection_digest),
        ):
            if not _sha(value):
                issues.append("ECOLOGICAL_ENVIRONMENT_ARTIFACT_" + name + "_DIGEST_INVALID")

        projection_pairs = self.target_projection_digests
        if (
            not isinstance(projection_pairs, tuple)
            or any(
                not isinstance(item, tuple) or len(item) != 2
                or not _ref(item[0]) or not _sha(item[1])
                for item in projection_pairs
            )
            or tuple(item[0] for item in projection_pairs) != self.target_refs
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_ARTIFACT_TARGET_PROJECTIONS_INVALID")

        denial_bindings = self.denial_witness_bindings
        if (
            not isinstance(denial_bindings, tuple)
            or any(not isinstance(item, EcologicalEnvironmentDenialProofBinding) for item in denial_bindings)
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_ARTIFACT_DENIAL_COVERAGE_INVALID")
        else:
            denial_targets = tuple(item.target_ref for item in denial_bindings)
            denial_proof_refs = tuple(item.proof_ref for item in denial_bindings)
            if (
                denial_targets != self.target_refs
                or len(set(denial_proof_refs)) != len(denial_proof_refs)
                or any(item.proof_ref not in required_proof_refs for item in denial_bindings)
                or any(
                    item.validate(
                        source_ref=self.source_ref,
                        parameter_ref=self.parameter_ref,
                        boundary_digest=self.parameter_boundary_digest,
                    )
                    for item in denial_bindings
                )
            ):
                issues.append("ECOLOGICAL_ENVIRONMENT_ARTIFACT_DENIAL_COVERAGE_INVALID")
        return tuple(sorted(set(issues)))



@dataclass(frozen=True)
class EcologicalRelationObligationWitnessEntryV1:
    """One independently recomputable relation-obligation witness fact set."""

    obligation_kind: str
    subject_ref: str
    facts: tuple[tuple[str, str], ...]

    @property
    def facts_digest(self) -> str:
        return digest({key: value for key, value in self.facts})

    def body(self) -> dict[str, Any]:
        return {
            "obligation_kind": self.obligation_kind,
            "subject_ref": self.subject_ref,
            "facts": {key: value for key, value in self.facts},
            "facts_digest": self.facts_digest,
        }

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not _ref(self.obligation_kind):
            issues.append("ECOLOGICAL_RELATION_WITNESS_ENTRY_KIND_INVALID")
        if not _ref(self.subject_ref):
            issues.append("ECOLOGICAL_RELATION_WITNESS_ENTRY_SUBJECT_INVALID")
        reserved = {
            "schema", "relation_ref", "scope_basis_digest",
            "evidence_snapshot_digest", "rule_snapshot_digest",
            "parameter_boundary_digest", "source_ref",
            "relation_constraint_basis_digest", "proof_target_assignment_digest",
            "obligation_kind", "subject_ref",
        }
        if (
            not isinstance(self.facts, tuple)
            or not self.facts
            or self.facts != tuple(sorted(self.facts, key=lambda item: item[0]))
            or len({key for key, _ in self.facts}) != len(self.facts)
            or any(
                not isinstance(key, str) or not key or key in reserved
                or not isinstance(value, str) or not value
                for key, value in self.facts
            )
        ):
            issues.append("ECOLOGICAL_RELATION_WITNESS_ENTRY_FACTS_INVALID")
        return tuple(sorted(set(issues)))

    @classmethod
    def from_body(cls, value: Mapping[str, Any]):
        if not isinstance(value, Mapping):
            raise ValueError("ECOLOGICAL_RELATION_WITNESS_ENTRY_BODY_INVALID")
        facts = value.get("facts")
        if not isinstance(facts, Mapping):
            raise ValueError("ECOLOGICAL_RELATION_WITNESS_ENTRY_FACTS_INVALID")
        entry = cls(
            obligation_kind=value.get("obligation_kind", ""),
            subject_ref=value.get("subject_ref", ""),
            facts=tuple(sorted((str(key), str(item)) for key, item in facts.items())),
        )
        if value.get("facts_digest") not in (None, entry.facts_digest) or entry.validate():
            raise ValueError("ECOLOGICAL_RELATION_WITNESS_ENTRY_DIGEST_INVALID")
        return entry


@dataclass(frozen=True)
class EcologicalRelationObligationWitnessManifestV1:
    """Task-local witness facts bound to a relation artifact and proof graph."""

    relation_ref: str
    relation_kind: EcologicalRelationKind
    scope_basis_digest: str
    evidence_snapshot_digest: str
    rule_snapshot_digest: str
    relation_constraint_basis_digest: str
    parameter_boundary_digest: str
    source_ref: str
    participant_refs: tuple[str, ...]
    element_refs: tuple[str, ...]
    entries: tuple[EcologicalRelationObligationWitnessEntryV1, ...]
    schema_version: str = "lcse-ecological-relation-obligation-witness-manifest/1"

    def body(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "relation_ref": self.relation_ref,
            "relation_kind": self.relation_kind.value,
            "scope_basis_digest": self.scope_basis_digest,
            "evidence_snapshot_digest": self.evidence_snapshot_digest,
            "rule_snapshot_digest": self.rule_snapshot_digest,
            "relation_constraint_basis_digest": self.relation_constraint_basis_digest,
            "parameter_boundary_digest": self.parameter_boundary_digest,
            "source_ref": self.source_ref,
            "participant_refs": list(self.participant_refs),
            "element_refs": list(self.element_refs),
            "entries": [item.body() for item in self.entries],
        }

    @property
    def content_digest(self) -> str:
        return digest(self.body())

    def validate(self) -> tuple[str, ...]:
        issues = []
        if self.schema_version != "lcse-ecological-relation-obligation-witness-manifest/1":
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_SCHEMA_UNSUPPORTED")
        if not _ref(self.relation_ref) or not self.relation_ref.startswith("relation:"):
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_RELATION_INVALID")
        if not isinstance(self.relation_kind, EcologicalRelationKind):
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_KIND_INVALID")
        for name, value in (
            ("SCOPE", self.scope_basis_digest),
            ("EVIDENCE", self.evidence_snapshot_digest),
            ("RULE", self.rule_snapshot_digest),
            ("RELATION_BASIS", self.relation_constraint_basis_digest),
            ("PARAMETER_BOUNDARY", self.parameter_boundary_digest),
        ):
            if not _sha(value):
                issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_" + name + "_DIGEST_INVALID")
        if not _ref(self.source_ref):
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_SOURCE_INVALID")
        if (
            not isinstance(self.participant_refs, tuple)
            or len(self.participant_refs) < 2
            or self.participant_refs != tuple(sorted(set(self.participant_refs)))
            or any(not _ref(item) for item in self.participant_refs)
            or self.source_ref not in self.participant_refs
        ):
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_PARTICIPANTS_INVALID")
        if (
            not isinstance(self.element_refs, tuple)
            or not self.element_refs
            or self.element_refs != tuple(sorted(set(self.element_refs)))
            or any(not _ref(item) for item in self.element_refs)
        ):
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_ELEMENTS_INVALID")
        if (
            not isinstance(self.entries, tuple)
            or not self.entries
            or any(
                not isinstance(item, EcologicalRelationObligationWitnessEntryV1)
                or item.validate()
                for item in self.entries
            )
            or self.entries != tuple(sorted(
                self.entries, key=lambda item: (item.obligation_kind, item.subject_ref),
            ))
            or len({
                (item.obligation_kind, item.subject_ref)
                for item in self.entries
                if isinstance(item, EcologicalRelationObligationWitnessEntryV1)
            }) != len(self.entries)
        ):
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_ENTRIES_INVALID")
        return tuple(sorted(set(issues)))

    def validate_r01_coverage(self) -> tuple[str, ...]:
        if self.relation_kind is not EcologicalRelationKind.ENVIRONMENT_DERIVATION:
            return ("ECOLOGICAL_RELATION_WITNESS_MANIFEST_R01_KIND_REQUIRED",)
        expected = {
            *(
                ("PARTICIPANT_IDENTITY_INDEPENDENCE", participant)
                for participant in self.participant_refs
            ),
            *(
                (kind, element_ref)
                for kind in (
                    "R_SN_DERIVED_FROM_PARTICIPANT_P_ID",
                    "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
                    "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
                    "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
                )
                for element_ref in self.element_refs
            ),
            ("SOURCE_CORE_PRESERVED", self.source_ref),
            ("SOURCE_NON_ALIENATION", self.source_ref),
            *(
                ("TARGETS_INDEPENDENT", participant)
                for participant in self.participant_refs
            ),
        }
        actual = {
            (item.obligation_kind, item.subject_ref)
            for item in self.entries
        }
        return () if actual == expected else (
            "ECOLOGICAL_RELATION_WITNESS_MANIFEST_R01_COVERAGE_MISMATCH",
        )

    @classmethod
    def from_body(cls, value: Mapping[str, Any]):
        if not isinstance(value, Mapping):
            raise ValueError("ECOLOGICAL_RELATION_WITNESS_MANIFEST_BODY_INVALID")
        manifest = cls(
            relation_ref=value.get("relation_ref", ""),
            relation_kind=EcologicalRelationKind(value.get("relation_kind")),
            scope_basis_digest=value.get("scope_basis_digest", ""),
            evidence_snapshot_digest=value.get("evidence_snapshot_digest", ""),
            rule_snapshot_digest=value.get("rule_snapshot_digest", ""),
            relation_constraint_basis_digest=value.get("relation_constraint_basis_digest", ""),
            parameter_boundary_digest=value.get("parameter_boundary_digest", ""),
            source_ref=value.get("source_ref", ""),
            participant_refs=tuple(value.get("participant_refs", ())),
            element_refs=tuple(value.get("element_refs", ())),
            entries=tuple(sorted(
                (EcologicalRelationObligationWitnessEntryV1.from_body(item)
                 for item in value.get("entries", ())),
                key=lambda item: (item.obligation_kind, item.subject_ref),
            )),
            schema_version=value.get(
                "schema_version", "lcse-ecological-relation-obligation-witness-manifest/1",
            ),
        )
        if manifest.validate():
            raise ValueError("ECOLOGICAL_RELATION_WITNESS_MANIFEST_INVALID")
        return manifest



@dataclass(frozen=True)
class EcologicalRelationObligationWitnessManifestV2:
    """Generic, relation-discriminated witness manifest for schema/9 artifacts.

    Coverage is supplied by the active relation contract; this shared type
    deliberately contains no R01- or R02-specific obligation policy.
    """

    relation_ref: str
    relation_kind: EcologicalRelationKind
    scope_basis_digest: str
    evidence_snapshot_digest: str
    rule_snapshot_digest: str
    relation_constraint_basis_digest: str
    parameter_boundary_digest: str
    proof_target_assignment_digest: str
    semantic_binding_digest: str
    participant_refs: tuple[str, ...]
    element_refs: tuple[str, ...]
    entries: tuple[EcologicalRelationObligationWitnessEntryV1, ...]
    schema_version: str = "lcse-ecological-relation-obligation-witness-manifest/2"

    def body(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "relation_ref": self.relation_ref,
            "relation_kind": self.relation_kind.value,
            "scope_basis_digest": self.scope_basis_digest,
            "evidence_snapshot_digest": self.evidence_snapshot_digest,
            "rule_snapshot_digest": self.rule_snapshot_digest,
            "relation_constraint_basis_digest": self.relation_constraint_basis_digest,
            "parameter_boundary_digest": self.parameter_boundary_digest,
            "proof_target_assignment_digest": self.proof_target_assignment_digest,
            "semantic_binding_digest": self.semantic_binding_digest,
            "participant_refs": list(self.participant_refs),
            "element_refs": list(self.element_refs),
            "entries": [item.body() for item in self.entries],
        }

    @property
    def content_digest(self) -> str:
        return digest(self.body())

    def validate(self) -> tuple[str, ...]:
        issues = []
        if self.schema_version != "lcse-ecological-relation-obligation-witness-manifest/2":
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_SCHEMA_UNSUPPORTED")
        if not _ref(self.relation_ref) or not self.relation_ref.startswith("relation:"):
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_RELATION_INVALID")
        if not isinstance(self.relation_kind, EcologicalRelationKind):
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_KIND_INVALID")
        for name, value in (
            ("SCOPE", self.scope_basis_digest),
            ("EVIDENCE", self.evidence_snapshot_digest),
            ("RULE", self.rule_snapshot_digest),
            ("RELATION_BASIS", self.relation_constraint_basis_digest),
            ("PARAMETER_BOUNDARY", self.parameter_boundary_digest),
            ("ASSIGNMENT", self.proof_target_assignment_digest),
            ("SEMANTIC_BINDING", self.semantic_binding_digest),
        ):
            if not _sha(value):
                issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_" + name + "_DIGEST_INVALID")
        if (
            not isinstance(self.participant_refs, tuple)
            or len(self.participant_refs) < 2
            or self.participant_refs != tuple(sorted(set(self.participant_refs)))
            or any(not _ref(item) for item in self.participant_refs)
        ):
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_PARTICIPANTS_INVALID")
        if (
            not isinstance(self.element_refs, tuple)
            or self.element_refs != tuple(sorted(set(self.element_refs)))
            or any(not _ref(item) for item in self.element_refs)
        ):
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_ELEMENTS_INVALID")
        if (
            not isinstance(self.entries, tuple)
            or not self.entries
            or any(
                not isinstance(item, EcologicalRelationObligationWitnessEntryV1)
                or item.validate()
                for item in self.entries
            )
            or self.entries != tuple(sorted(
                self.entries, key=lambda item: (item.obligation_kind, item.subject_ref),
            ))
            or len({
                (item.obligation_kind, item.subject_ref)
                for item in self.entries
                if isinstance(item, EcologicalRelationObligationWitnessEntryV1)
            }) != len(self.entries)
        ):
            issues.append("ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_ENTRIES_INVALID")
        return tuple(sorted(set(issues)))

    def validate_coverage(
        self, expected_pairs: tuple[tuple[str, str], ...],
    ) -> tuple[str, ...]:
        if (
            not isinstance(expected_pairs, tuple)
            or not expected_pairs
            or any(
                not isinstance(item, tuple) or len(item) != 2
                or not _ref(item[0]) or not _ref(item[1])
                for item in expected_pairs
            )
            or expected_pairs != tuple(sorted(set(expected_pairs)))
        ):
            return ("ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_EXPECTED_COVERAGE_INVALID",)
        if self.validate():
            return ("ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_INVALID",)
        actual_pairs = tuple(
            (item.obligation_kind, item.subject_ref)
            for item in self.entries
        )
        return () if actual_pairs == expected_pairs else (
            "ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_COVERAGE_MISMATCH",
        )

    @classmethod
    def from_body(cls, value: Mapping[str, Any]):
        if not isinstance(value, Mapping):
            raise ValueError("ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_BODY_INVALID")
        raw_entries = tuple(
            EcologicalRelationObligationWitnessEntryV1.from_body(item)
            for item in value.get("entries", ())
        )
        manifest = cls(
            relation_ref=value.get("relation_ref", ""),
            relation_kind=EcologicalRelationKind(value.get("relation_kind")),
            scope_basis_digest=value.get("scope_basis_digest", ""),
            evidence_snapshot_digest=value.get("evidence_snapshot_digest", ""),
            rule_snapshot_digest=value.get("rule_snapshot_digest", ""),
            relation_constraint_basis_digest=value.get("relation_constraint_basis_digest", ""),
            parameter_boundary_digest=value.get("parameter_boundary_digest", ""),
            proof_target_assignment_digest=value.get("proof_target_assignment_digest", ""),
            semantic_binding_digest=value.get("semantic_binding_digest", ""),
            participant_refs=tuple(value.get("participant_refs", ())),
            element_refs=tuple(value.get("element_refs", ())),
            entries=raw_entries,
            schema_version=value.get(
                "schema_version", "lcse-ecological-relation-obligation-witness-manifest/2",
            ),
        )
        if manifest.validate():
            raise ValueError("ECOLOGICAL_RELATION_WITNESS_MANIFEST_V2_INVALID")
        return manifest



@dataclass(frozen=True)
class EcologicalRelationSemanticBindingV1:
    """One shared discriminated envelope for typed relation-semantic variants.

    The registry is intentionally strict: this increment registers only R02.
    Future relation variants extend this registry in the same owner when active.
    """

    relation_kind: EcologicalRelationKind
    variant_schema: str
    environment_evolution_frame: EcologicalEnvironmentEvolutionTransitionFrameV2 | EcologicalEnvironmentEvolutionTransitionFrameV3
    schema_version: str = "lcse-ecological-relation-semantic-binding/1"

    def variant_body(self) -> dict[str, Any]:
        return self.environment_evolution_frame.body()

    @property
    def variant_digest(self) -> str:
        return digest(self.variant_body())

    def body(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "relation_kind": self.relation_kind.value,
            "variant_schema": self.variant_schema,
            "variant_body": self.variant_body(),
            "variant_digest": self.variant_digest,
        }

    @property
    def content_digest(self) -> str:
        return digest(self.body())

    def validate(self, participant_refs: tuple[str, ...]) -> tuple[str, ...]:
        issues = []
        if self.schema_version != "lcse-ecological-relation-semantic-binding/1":
            issues.append("ECOLOGICAL_RELATION_SEMANTIC_BINDING_SCHEMA_UNSUPPORTED")
        if self.relation_kind is not EcologicalRelationKind.ENVIRONMENT_EVOLUTION:
            issues.append("ECOLOGICAL_RELATION_SEMANTIC_BINDING_KIND_UNSUPPORTED")
        supported_variant = (
            self.variant_schema == "lcse-r02-environment-evolution-frame/2"
            and isinstance(self.environment_evolution_frame, EcologicalEnvironmentEvolutionTransitionFrameV2)
        ) or (
            self.variant_schema == "lcse-r02-environment-evolution-frame/3"
            and isinstance(self.environment_evolution_frame, EcologicalEnvironmentEvolutionTransitionFrameV3)
        )
        if not supported_variant:
            issues.append("ECOLOGICAL_RELATION_SEMANTIC_BINDING_VARIANT_UNSUPPORTED")
        if (
            not supported_variant
            or self.environment_evolution_frame.schema_version != self.variant_schema
            or self.environment_evolution_frame.validate(participant_refs)
        ):
            issues.append("ECOLOGICAL_RELATION_SEMANTIC_BINDING_VARIANT_INVALID")
        return tuple(sorted(set(issues)))

    @classmethod
    def from_body(cls, value: Mapping[str, Any]):
        if not isinstance(value, Mapping) or value.get("schema_version") != "lcse-ecological-relation-semantic-binding/1":
            raise ValueError("ECOLOGICAL_RELATION_SEMANTIC_BINDING_BODY_INVALID")
        relation_kind = EcologicalRelationKind(value.get("relation_kind"))
        variant_schema = value.get("variant_schema", "")
        if relation_kind is not EcologicalRelationKind.ENVIRONMENT_EVOLUTION:
            raise ValueError("ECOLOGICAL_RELATION_SEMANTIC_BINDING_VARIANT_UNSUPPORTED")
        if variant_schema == "lcse-r02-environment-evolution-frame/2":
            frame = EcologicalEnvironmentEvolutionTransitionFrameV2.from_body(
                value.get("variant_body", {}),
            )
        elif variant_schema == "lcse-r02-environment-evolution-frame/3":
            frame = EcologicalEnvironmentEvolutionTransitionFrameV3.from_body(
                value.get("variant_body", {}),
            )
        else:
            raise ValueError("ECOLOGICAL_RELATION_SEMANTIC_BINDING_VARIANT_UNSUPPORTED")
        binding = cls(
            relation_kind=relation_kind,
            variant_schema=variant_schema,
            environment_evolution_frame=frame,
            schema_version=value.get("schema_version", ""),
        )
        if (
            binding.validate(tuple(sorted((frame.source_ref, *frame.successor_refs))))
            or value.get("variant_digest") != binding.variant_digest
        ):
            raise ValueError("ECOLOGICAL_RELATION_SEMANTIC_BINDING_DIGEST_OR_FRAME_INVALID")
        return binding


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
    participant_identity_bindings: tuple[EcologicalParticipantIdentityProofBinding, ...]
    proof_reference_bindings: tuple[EcologicalProofReferenceBinding, ...] = ()
    scope_snapshot_digest: str = ""
    schema_version: str = "lcse-ecological-relation-proof/3"
    artifact_ref: str = ""
    environment_derivation_binding: EcologicalEnvironmentDerivationArtifactBinding | None = None
    relation_constraint_element_bindings_digest: str = ""
    obligation_witness_manifest: EcologicalRelationObligationWitnessManifestV1 | EcologicalRelationObligationWitnessManifestV2 | None = None
    relation_semantic_binding: EcologicalRelationSemanticBindingV1 | None = None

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
            "participant_identity_bindings": [item.body() for item in self.participant_identity_bindings],
            **({
                "proof_reference_bindings": [item.body() for item in self.proof_reference_bindings],
            } if self.schema_version in {
                "lcse-ecological-relation-proof/3",
                "lcse-ecological-relation-proof/4",
                "lcse-ecological-relation-proof/5",
                "lcse-ecological-relation-proof/6",
                "lcse-ecological-relation-proof/7",
                "lcse-ecological-relation-proof/8",
                "lcse-ecological-relation-proof/9",
            } else {}),
            **({
                "environment_derivation_binding": self.environment_derivation_binding.body(),
            } if self.schema_version in {
                "lcse-ecological-relation-proof/5",
                "lcse-ecological-relation-proof/6",
                "lcse-ecological-relation-proof/7",
                "lcse-ecological-relation-proof/8",
            } and self.environment_derivation_binding is not None else {}),
            **({
                "relation_constraint_element_bindings_digest": self.relation_constraint_element_bindings_digest,
            } if self.schema_version in {"lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8", "lcse-ecological-relation-proof/9"} else {}),
            **({
                "obligation_witness_manifest": self.obligation_witness_manifest.body(),
                "obligation_witness_manifest_digest": self.obligation_witness_manifest.content_digest,
            } if self.schema_version == "lcse-ecological-relation-proof/8" and self.obligation_witness_manifest is not None else {}),
            **({
                "relation_semantic_binding": self.relation_semantic_binding.body(),
                "relation_semantic_binding_digest": self.relation_semantic_binding.content_digest,
                "obligation_witness_manifest": self.obligation_witness_manifest.body(),
                "obligation_witness_manifest_digest": self.obligation_witness_manifest.content_digest,
            } if self.schema_version == "lcse-ecological-relation-proof/9"
                and self.relation_semantic_binding is not None
                and self.obligation_witness_manifest is not None else {}),
            **({
                "scope_snapshot_digest": self.scope_snapshot_digest,
            } if self.schema_version == "lcse-ecological-relation-proof/3" else {}),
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
    def participant_identity_bindings_digest(self) -> str:
        return digest([item.body() for item in self.participant_identity_bindings])

    @property
    def expected_artifact_ref(self) -> str:
        return "ecological-relation-proof-sha256:" + self.content_digest

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if self.schema_version not in {
            "lcse-ecological-relation-proof/2",
            "lcse-ecological-relation-proof/3",
            "lcse-ecological-relation-proof/4",
            "lcse-ecological-relation-proof/5",
            "lcse-ecological-relation-proof/6",
            "lcse-ecological-relation-proof/7",
            "lcse-ecological-relation-proof/8",
            "lcse-ecological-relation-proof/9",
        }:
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
        if self.schema_version == "lcse-ecological-relation-proof/3" and not _sha(self.scope_snapshot_digest):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCOPE_SNAPSHOT_DIGEST_INVALID")
        if self.schema_version in {"lcse-ecological-relation-proof/4", "lcse-ecological-relation-proof/5", "lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8", "lcse-ecological-relation-proof/9"} and self.scope_snapshot_digest:
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_V4_MUST_NOT_BIND_CIRCULAR_SCOPE_SNAPSHOT_DIGEST")
        if self.schema_version in {"lcse-ecological-relation-proof/5", "lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}:
            if self.relation_kind is not EcologicalRelationKind.ENVIRONMENT_DERIVATION or not isinstance(self.environment_derivation_binding, EcologicalEnvironmentDerivationArtifactBinding):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_R01_BINDING_REQUIRED")
            else:
                issues.extend(self.environment_derivation_binding.validate(
                    participant_refs=self.participant_refs,
                    required_proof_refs=self.required_proof_refs,
                ))
        elif self.environment_derivation_binding is not None:
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_R01_BINDING_SCHEMA_MISMATCH")
        if self.schema_version in {"lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8", "lcse-ecological-relation-proof/9"}:
            if not _sha(self.relation_constraint_element_bindings_digest):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_RSN_ELEMENT_BINDINGS_DIGEST_INVALID")
        elif self.relation_constraint_element_bindings_digest:
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_RSN_ELEMENT_BINDINGS_SCHEMA_MISMATCH")
        if self.schema_version == "lcse-ecological-relation-proof/9":
            if self.relation_kind is not EcologicalRelationKind.ENVIRONMENT_EVOLUTION:
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCHEMA9_KIND_UNSUPPORTED")
            if self.environment_derivation_binding is not None:
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCHEMA9_R01_BINDING_FORBIDDEN")
            if not isinstance(self.relation_semantic_binding, EcologicalRelationSemanticBindingV1):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCHEMA9_SEMANTIC_BINDING_REQUIRED")
            else:
                issues.extend(self.relation_semantic_binding.validate(self.participant_refs))
                if not isinstance(
                    self.relation_semantic_binding.environment_evolution_frame,
                    EcologicalEnvironmentEvolutionTransitionFrameV3,
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCHEMA9_R02_SOURCE_TRANSITION_V3_REQUIRED")
                if (
                    self.relation_semantic_binding.relation_kind is not self.relation_kind
                    or tuple(sorted((self.relation_semantic_binding.environment_evolution_frame.source_ref,
                                     *self.relation_semantic_binding.environment_evolution_frame.successor_refs)))
                        != self.participant_refs
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCHEMA9_SEMANTIC_FRAME_MISMATCH")
            if not isinstance(self.obligation_witness_manifest, EcologicalRelationObligationWitnessManifestV2):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCHEMA9_WITNESS_MANIFEST_REQUIRED")
            else:
                issues.extend(self.obligation_witness_manifest.validate())
                manifest = self.obligation_witness_manifest
                if (
                    manifest.relation_ref != self.relation_ref
                    or manifest.relation_kind is not self.relation_kind
                    or manifest.scope_basis_digest != self.scope_basis_digest
                    or manifest.evidence_snapshot_digest != self.evidence_snapshot_digest
                    or manifest.rule_snapshot_digest != self.rule_snapshot_digest
                    or manifest.relation_constraint_basis_digest != self.relation_constraint_basis_digest
                    or manifest.proof_target_assignment_digest != self.proof_target_assignment_digest
                    or manifest.participant_refs != self.participant_refs
                    or self.relation_semantic_binding is None
                    or manifest.semantic_binding_digest != self.relation_semantic_binding.content_digest
                    or manifest.parameter_boundary_digest != self.relation_semantic_binding.environment_evolution_frame.environment_parameter_boundary.boundary_digest
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCHEMA9_WITNESS_FRAME_MISMATCH")
        elif self.schema_version == "lcse-ecological-relation-proof/8":
            if not isinstance(self.obligation_witness_manifest, EcologicalRelationObligationWitnessManifestV1):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_WITNESS_MANIFEST_REQUIRED")
            else:
                issues.extend(self.obligation_witness_manifest.validate())
                manifest = self.obligation_witness_manifest
                if (
                    manifest.relation_ref != self.relation_ref
                    or manifest.relation_kind is not self.relation_kind
                    or manifest.scope_basis_digest != self.scope_basis_digest
                    or manifest.evidence_snapshot_digest != self.evidence_snapshot_digest
                    or manifest.rule_snapshot_digest != self.rule_snapshot_digest
                    or manifest.relation_constraint_basis_digest != self.relation_constraint_basis_digest
                    or manifest.participant_refs != self.participant_refs
                    or self.environment_derivation_binding is None
                    or manifest.parameter_boundary_digest != self.environment_derivation_binding.parameter_boundary_digest
                    or manifest.source_ref != self.environment_derivation_binding.source_ref
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_WITNESS_MANIFEST_FRAME_MISMATCH")
                if manifest.relation_kind is EcologicalRelationKind.ENVIRONMENT_DERIVATION:
                    issues.extend(manifest.validate_r01_coverage())
        elif self.obligation_witness_manifest is not None:
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_WITNESS_MANIFEST_SCHEMA_MISMATCH")
        if self.schema_version == "lcse-ecological-relation-proof/9":
            if self.relation_semantic_binding is None or self.obligation_witness_manifest is None:
                pass
            else:
                expected_semantic_digest = self.relation_semantic_binding.content_digest
                expected_manifest_digest = self.obligation_witness_manifest.content_digest
                if any(
                    item.semantic_binding_digest != expected_semantic_digest
                    or item.obligation_witness_manifest_digest != expected_manifest_digest
                    for item in self.proof_reference_bindings
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_SCHEMA9_PROOF_REFERENCE_FRAME_MISMATCH")
        elif self.relation_semantic_binding is not None:
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_SEMANTIC_BINDING_SCHEMA_MISMATCH")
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
        if not isinstance(self.participant_identity_bindings, tuple):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_P_ID_BINDINGS_INVALID")
        else:
            if (any(not isinstance(item, EcologicalParticipantIdentityProofBinding)
                    for item in self.participant_identity_bindings)
                or tuple(item.participant_ref for item in self.participant_identity_bindings
                         if isinstance(item, EcologicalParticipantIdentityProofBinding))
                    != self.participant_refs):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_P_ID_BINDINGS_INVALID")
            else:
                for item in self.participant_identity_bindings:
                    issues.extend(item.validate())
        if not isinstance(self.proof_reference_bindings, tuple):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_PROOF_REFERENCE_BINDINGS_INVALID")
        elif self.schema_version in {
            "lcse-ecological-relation-proof/3",
            "lcse-ecological-relation-proof/4",
            "lcse-ecological-relation-proof/5",
            "lcse-ecological-relation-proof/6",
            "lcse-ecological-relation-proof/7",
            "lcse-ecological-relation-proof/8",
            "lcse-ecological-relation-proof/9",
        }:
            if any(not isinstance(item, EcologicalProofReferenceBinding)
                   for item in self.proof_reference_bindings):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_PROOF_REFERENCE_BINDINGS_INVALID")
            else:
                for item in self.proof_reference_bindings:
                    issues.extend(item.validate())
                proof_refs = tuple(item.proof_ref for item in self.proof_reference_bindings)
                node_refs = tuple(item.certificate_node_ref for item in self.proof_reference_bindings)
                p_id_refs = tuple(
                    item.proof_ref for item in self.proof_reference_bindings
                    if item.source_kind == "P_ID_RECEIPT"
                )
                identity_refs = tuple(sorted(item.proof_ref for item in self.participant_identity_bindings))
                expected_proof_refs = tuple(sorted(set(self.required_proof_refs).union(identity_refs)))
                if (
                    proof_refs != expected_proof_refs
                    or p_id_refs != identity_refs
                    or len(node_refs) != len(set(node_refs))
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_PROOF_REFERENCE_COVERAGE_MISMATCH")
                if self.schema_version in {"lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8", "lcse-ecological-relation-proof/9"}:
                    for binding in self.proof_reference_bindings:
                        if not binding.semantic_role or not binding.subject_ref:
                            issues.append("ECOLOGICAL_PROOF_ARTIFACT_ROLE_SUBJECT_BINDING_REQUIRED")
                    for binding in self.proof_reference_bindings:
                        if binding.source_kind == "P_ID_RECEIPT" and (
                            binding.semantic_role != "PARTICIPANT_P_ID_IDENTITY"
                            or binding.subject_ref != binding.participant_ref
                        ):
                            issues.append("ECOLOGICAL_PROOF_ARTIFACT_P_ID_ROLE_SUBJECT_MISMATCH")
                    if (
                        self.schema_version == "lcse-ecological-relation-proof/9"
                        and isinstance(self.relation_semantic_binding, EcologicalRelationSemanticBindingV1)
                        and isinstance(self.obligation_witness_manifest, EcologicalRelationObligationWitnessManifestV2)
                    ) or (
                        self.schema_version != "lcse-ecological-relation-proof/9"
                        and self.environment_derivation_binding is not None
                    ):
                        if self.schema_version == "lcse-ecological-relation-proof/9":
                            expected_frame = {
                                "relation_ref": self.relation_ref,
                                "relation_constraint_basis_digest": self.relation_constraint_basis_digest,
                                "proof_target_assignment_digest": self.proof_target_assignment_digest,
                                "relation_scope_basis_digest": self.scope_basis_digest,
                                "relation_evidence_snapshot_digest": self.evidence_snapshot_digest,
                                "relation_rule_snapshot_digest": self.rule_snapshot_digest,
                                "participant_refs_digest": digest(list(self.participant_refs)),
                                "participant_identity_bindings_digest": self.participant_identity_bindings_digest,
                                "environment_derivation_binding_digest": "",
                                "environment_source_ref": "",
                                "environment_target_refs_digest": "",
                                "environment_parameter_boundary_digest": self.relation_semantic_binding.environment_evolution_frame.environment_parameter_boundary.boundary_digest,
                                "relation_constraint_element_refs_digest": digest(list(self.obligation_witness_manifest.element_refs)),
                                "relation_constraint_element_bindings_digest": self.relation_constraint_element_bindings_digest,
                                "obligation_witness_manifest_digest": self.obligation_witness_manifest.content_digest,
                                "semantic_binding_digest": self.relation_semantic_binding.content_digest,
                            }
                        else:
                            expected_frame = {
                                "relation_ref": self.relation_ref,
                                "relation_constraint_basis_digest": self.relation_constraint_basis_digest,
                                "proof_target_assignment_digest": self.proof_target_assignment_digest,
                                "relation_scope_basis_digest": self.scope_basis_digest,
                                "relation_evidence_snapshot_digest": self.evidence_snapshot_digest,
                                "relation_rule_snapshot_digest": self.rule_snapshot_digest,
                                "participant_refs_digest": digest(list(self.participant_refs)),
                                "participant_identity_bindings_digest": self.participant_identity_bindings_digest,
                                "environment_derivation_binding_digest": self.environment_derivation_binding.content_digest,
                                "environment_source_ref": self.environment_derivation_binding.source_ref,
                                "environment_target_refs_digest": digest(list(self.environment_derivation_binding.target_refs)),
                                "environment_parameter_boundary_digest": self.environment_derivation_binding.parameter_boundary_digest,
                                "relation_constraint_element_bindings_digest": self.relation_constraint_element_bindings_digest,
                            }
                            if self.schema_version == "lcse-ecological-relation-proof/8" and self.obligation_witness_manifest is not None:
                                expected_frame["obligation_witness_manifest_digest"] = self.obligation_witness_manifest.content_digest
                        element_ref_digests = {
                            binding.relation_constraint_element_refs_digest
                            for binding in self.proof_reference_bindings
                        }
                        if (
                            len(element_ref_digests) != 1
                            or not _sha(next(iter(element_ref_digests), ""))
                            or any(
                                any(getattr(binding, field) != value for field, value in expected_frame.items())
                                for binding in self.proof_reference_bindings
                            )
                        ):
                            issues.append("ECOLOGICAL_PROOF_ARTIFACT_RELATION_FRAME_BINDING_MISMATCH")
                identity_by_proof_ref = {
                    item.proof_ref: item for item in self.participant_identity_bindings
                }
                for binding in self.proof_reference_bindings:
                    if binding.source_kind != "P_ID_RECEIPT":
                        continue
                    identity = identity_by_proof_ref.get(binding.proof_ref)
                    if identity is None or (
                        binding.participant_ref != identity.participant_ref
                        or binding.source_scope_digest != identity.identity_scope_digest
                        or binding.source_certificate_digest != identity.certificate_digest
                        or binding.source_contract_ref != identity.identity_contract_ref
                        or binding.source_receipt_ref != identity.receipt_ref
                    ):
                        issues.append("ECOLOGICAL_PROOF_ARTIFACT_P_ID_SOURCE_BINDING_MISMATCH")
        elif self.proof_reference_bindings:
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_V2_PROOF_REFERENCE_BINDINGS_FORBIDDEN")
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
        proof_reference_node_refs = tuple(
            item.certificate_node_ref
            for item in (
                self.proof_reference_bindings
                if isinstance(self.proof_reference_bindings, tuple) else ()
            )
            if isinstance(item, EcologicalProofReferenceBinding)
        )
        obligation_node_refs = tuple(
            ref for item in (
                self.obligation_bindings
                if isinstance(self.obligation_bindings, tuple) else ()
            )
            if isinstance(item, EcologicalProofObligationBinding)
            for ref in item.certificate_node_refs
        )
        all_bound_node_refs = (*proof_reference_node_refs, *obligation_node_refs)
        if len(all_bound_node_refs) != len(set(all_bound_node_refs)):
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
        certificate: ProofCertificateV2 | None,
        target_contract,
    ) -> tuple[str, ...]:
        issues = list(self.validate())
        if issues:
            return tuple(sorted(set(issues)))
        if certificate is not None and (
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
        if self.schema_version in {
            "lcse-ecological-relation-proof/5",
            "lcse-ecological-relation-proof/6",
            "lcse-ecological-relation-proof/7",
            "lcse-ecological-relation-proof/8",
        }:
            if (
                constraint.proof_obligation_kinds
                != ecological_relation_proof_obligation_kinds(
                    EcologicalRelationKind.ENVIRONMENT_DERIVATION,
                )
            ):
                issues.append(
                    "ECOLOGICAL_PROOF_ARTIFACT_R01_CANONICAL_OBLIGATION_SET_INCOMPLETE"
                )
            environment_binding = self.environment_derivation_binding
            constraint_boundary = getattr(
                constraint, "environment_parameter_boundary", None,
            )
            if (
                not isinstance(constraint_boundary, EcologicalEnvironmentParameterBoundaryV1)
                or environment_binding is None
                or constraint_boundary.body() != dict(environment_binding.parameter_boundary_body)
                or getattr(constraint, "environment_parameter_ref", None)
                    != environment_binding.parameter_ref
                or getattr(constraint, "parameter_boundary_digest", None)
                    != environment_binding.parameter_boundary_digest
                or environment_binding.parameter_boundary_body.get("expanded_scope_basis_digest")
                    != self.scope_basis_digest
                or environment_binding.parameter_boundary_body.get("expanded_evidence_snapshot_digest")
                    != self.evidence_snapshot_digest
                or environment_binding.parameter_boundary_body.get("expanded_rule_snapshot_digest")
                    != self.rule_snapshot_digest
            ):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_ENVIRONMENT_BOUNDARY_CONSTRAINT_MISMATCH")
        if self.schema_version == "lcse-ecological-relation-proof/9":
            frame = (
                self.relation_semantic_binding.environment_evolution_frame
                if self.relation_semantic_binding is not None else None
            )
            constraint_frame = getattr(constraint, "environment_evolution_transition_frame", None)
            if (
                frame is None or constraint_frame is None
                or frame.body() != constraint_frame.body()
                or getattr(constraint, "environment_parameter_boundary", None) is None
                or frame.environment_parameter_boundary.body()
                    != constraint.environment_parameter_boundary.body()
                or getattr(constraint, "parameter_boundary_digest", None)
                    != frame.environment_parameter_boundary.boundary_digest
                or frame.environment_parameter_boundary.expanded_scope_basis_digest
                    != self.scope_basis_digest
                or frame.environment_parameter_boundary.expanded_evidence_snapshot_digest
                    != self.evidence_snapshot_digest
                or frame.environment_parameter_boundary.expanded_rule_snapshot_digest
                    != self.rule_snapshot_digest
            ):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_R02_TRANSITION_FRAME_CONSTRAINT_MISMATCH")
        element_bindings = getattr(constraint, "relation_constraint_element_bindings", ())
        if self.schema_version in {"lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8", "lcse-ecological-relation-proof/9"}:
            expected_element_types = (EcologicalRelationConstraintElementProofInputV2,)
            element_obligation_kinds = {
                "R_SN_DERIVED_FROM_PARTICIPANT_P_ID",
                "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
                "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
                "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
            }
        else:
            expected_element_types = (EcologicalRelationConstraintElementProofInput,)
            element_obligation_kinds = {
                "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
                "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
                "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
            }
        if element_bindings and (
            not isinstance(element_bindings, tuple)
            or any(
                not isinstance(item, expected_element_types) or item.validate()
                for item in element_bindings
            )
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_CONSTRAINT_ELEMENT_BINDINGS_INVALID")
            element_bindings = ()
        if not element_bindings and element_obligation_kinds.intersection(self.proof_obligation_kinds):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_CONSTRAINT_ELEMENT_BINDINGS_REQUIRED")
        if element_bindings:
            element_refs = tuple(item.constraint_ref for item in element_bindings)
            if self.schema_version in {"lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8", "lcse-ecological-relation-proof/9"}:
                element_bindings_digest = digest([item.body() for item in element_bindings])
                if self.relation_constraint_element_bindings_digest != element_bindings_digest:
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_RSN_ELEMENT_BINDINGS_DIGEST_MISMATCH")
                rule_records = {
                    rule_ref_for_record(rule): rule
                    for rule in getattr(rule_snapshot, "rules", ())
                }
                for element in element_bindings:
                    rule = rule_records.get(element.constraint_rule_ref)
                    if (
                        rule is None
                        or getattr(rule, "version", None) != element.constraint_rule_version
                        or rule_record_digest(rule) != element.constraint_rule_digest
                    ):
                        issues.append("ECOLOGICAL_PROOF_ARTIFACT_RSN_ELEMENT_RULE_BINDING_MISMATCH")
                expected_element_proofs = {
                    "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": tuple(sorted(
                        item.constraint_proof_ref for item in element_bindings
                    )),
                    "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": tuple(sorted(
                        item.constraint_proof_ref for item in element_bindings
                    )),
                    "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": tuple(sorted(
                        ref for item in element_bindings
                        for ref in (item.minimality_proof_ref, *item.p_id_denial_proof_refs)
                    )),
                    "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": tuple(sorted(
                        item.non_substitution_proof_ref for item in element_bindings
                    )),
                }
            else:
                element_bindings_digest = digest([asdict(item) for item in element_bindings])
                expected_element_proofs = {
                    "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": tuple(sorted(
                        item.constraint_proof_ref for item in element_bindings
                    )),
                    "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": tuple(sorted(
                        item.minimality_proof_ref for item in element_bindings
                    )),
                    "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": tuple(sorted(
                        item.non_substitution_proof_ref for item in element_bindings
                    )),
                }
            if self.schema_version in {"lcse-ecological-relation-proof/8", "lcse-ecological-relation-proof/9"} and self.obligation_witness_manifest is not None and self.obligation_witness_manifest.element_refs != tuple(sorted(element_refs)):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_WITNESS_ELEMENT_SET_MISMATCH")
            actual_obligation_proofs = {}
            for obligation_binding in self.obligation_bindings:
                if (
                    not isinstance(obligation_binding, EcologicalProofObligationBinding)
                    or obligation_binding.validate()
                ):
                    continue
                actual_obligation_proofs[obligation_binding.obligation_kind] = tuple(
                    sorted(obligation_binding.required_proof_refs)
                )
            for obligation_kind, expected_refs in expected_element_proofs.items():
                if actual_obligation_proofs.get(obligation_kind) != expected_refs:
                    issues.append(
                        "ECOLOGICAL_PROOF_ARTIFACT_CONSTRAINT_ELEMENT_OBLIGATION_BINDING_MISMATCH"
                    )
            if self.schema_version in {"lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}:
                scope_object_digest = getattr(
                    getattr(scope_snapshot, "object_domain", None),
                    "snapshot_digest", "",
                )
                root_scope_digest = getattr(scope_snapshot, "scope_digest", "")
                root_evidence_digest = getattr(evidence_snapshot, "snapshot_digest", "")
                all_element_refs = tuple(sorted(element_refs))
                for element in element_bindings:
                    expected_remaining = tuple(
                        ref for ref in all_element_refs if ref != element.constraint_ref
                    )
                    if element.remaining_element_refs != expected_remaining:
                        issues.append(
                            "ECOLOGICAL_PROOF_ARTIFACT_RSN_ELEMENT_REMAINING_SET_MISMATCH"
                        )
                    if (
                        not scope_object_digest
                        or element.counterfactual_object_domain_digest != scope_object_digest
                    ):
                        issues.append(
                            "ECOLOGICAL_PROOF_ARTIFACT_RSN_ELEMENT_OBJECT_UNIVERSE_NOT_PRESERVED"
                        )
                    if (
                        not root_scope_digest
                        or element.counterfactual_scope_digest == root_scope_digest
                    ):
                        issues.append(
                            "ECOLOGICAL_PROOF_ARTIFACT_RSN_ELEMENT_COUNTERFACTUAL_SCOPE_NOT_DISTINCT"
                        )
                    if (
                        not root_evidence_digest
                        or element.counterfactual_evidence_snapshot_digest == root_evidence_digest
                    ):
                        issues.append(
                            "ECOLOGICAL_PROOF_ARTIFACT_RSN_ELEMENT_COUNTERFACTUAL_EVIDENCE_NOT_DISTINCT"
                        )
                    if not set(element.ca_participant_refs).issubset(set(self.participant_refs)):
                        issues.append(
                            "ECOLOGICAL_PROOF_ARTIFACT_RSN_ELEMENT_CA_PARTICIPANT_OUT_OF_SCOPE"
                        )
                if self.schema_version == "lcse-ecological-relation-proof/7" and any(
                    element.schema_version != "lcse-rsn-element-proof-input/3"
                    for element in element_bindings
                ):
                    issues.append(
                        "ECOLOGICAL_PROOF_ARTIFACT_RSN_ELEMENT_SUBJECT_BINDINGS_REQUIRED"
                    )
            if self.schema_version in {"lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}:
                issues.extend(validate_r01_role_subject_bindings(
                    proof_reference_bindings=self.proof_reference_bindings,
                    obligation_bindings=self.obligation_bindings,
                    element_bindings=element_bindings,
                    environment_derivation_binding=self.environment_derivation_binding,
                    required_proof_refs=self.required_proof_refs,
                    relation_ref=self.relation_ref,
                    scope_id=self.scope_id,
                    participant_refs=self.participant_refs,
                ))
        else:
            element_bindings_digest = ""
        if (
            getattr(scope_snapshot, "tenant_ref", None) != self.tenant_ref
            or getattr(scope_snapshot, "scope_id", None) != self.scope_id
            or getattr(scope_snapshot, "relation_basis_digest", None) != self.scope_basis_digest
            or (
                (
                    self.schema_version == "lcse-ecological-relation-proof/3"
                    and getattr(scope_snapshot, "scope_digest", None) != self.scope_snapshot_digest
                )
                
            )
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
        if certificate is not None and (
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
            or (
                getattr(target_contract, "required_proof_refs", ()) != self.required_proof_refs
                if self.schema_version in {
                    "lcse-ecological-relation-proof/3",
                    "lcse-ecological-relation-proof/4",
                    "lcse-ecological-relation-proof/5",
                    "lcse-ecological-relation-proof/6",
                    "lcse-ecological-relation-proof/7",
                    "lcse-ecological-relation-proof/8",
                    "lcse-ecological-relation-proof/9",
                }
                else getattr(target_contract, "required_assumption_refs", None) != self.required_proof_refs
            )
        ):
            issues.append("ECOLOGICAL_PROOF_ARTIFACT_TARGET_CONTRACT_BINDING_MISMATCH")
        all_bound_node_refs = tuple(
            item.certificate_node_ref for item in self.proof_reference_bindings
            if isinstance(item, EcologicalProofReferenceBinding)
        ) + tuple(
            node_ref for item in self.obligation_bindings
            if isinstance(item, EcologicalProofObligationBinding)
            for node_ref in item.certificate_node_refs
        )
        if isinstance(certificate, ProofCertificateV2):
            nodes = {node.node_ref: node for node in certificate.nodes}
            root = nodes.get(certificate.root_node_ref)
            if root is None or not isinstance(root.output_structure, Mapping):
                issues.append("ECOLOGICAL_PROOF_ARTIFACT_ROOT_NODE_INVALID")
            else:
                if certificate.root_node_ref in all_bound_node_refs:
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_ROOT_NODE_REUSE_FORBIDDEN")
                root_assignment = root.output_structure.get("assignment", {})
                required_root_assignment = {
                    "relation_ref": self.relation_ref,
                    "relation_constraint_basis_digest": self.relation_constraint_basis_digest,
                    "proof_target_assignment_digest": self.proof_target_assignment_digest,
                    "scope_basis_digest": self.scope_basis_digest,
                    "evidence_snapshot_digest": self.evidence_snapshot_digest,
                    "rule_snapshot_digest": self.rule_snapshot_digest,
                    "participant_refs_digest": digest(list(self.participant_refs)),
                    "participant_identity_bindings_digest": self.participant_identity_bindings_digest,
                }
                if self.schema_version in {"lcse-ecological-relation-proof/5", "lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"} and self.environment_derivation_binding is not None:
                    required_root_assignment.update({
                        "environment_derivation_binding_digest": self.environment_derivation_binding.content_digest,
                        "environment_source_ref": self.environment_derivation_binding.source_ref,
                        "environment_target_refs_digest": digest(list(self.environment_derivation_binding.target_refs)),
                        "environment_parameter_boundary_digest": self.environment_derivation_binding.parameter_boundary_digest,
                    })
                if self.schema_version in {"lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8", "lcse-ecological-relation-proof/9"}:
                    required_root_assignment["relation_constraint_element_bindings_digest"] = self.relation_constraint_element_bindings_digest
                if self.schema_version in {"lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}:
                    required_root_assignment["relation_constraint_element_refs_digest"] = digest(list(element_refs))
                if self.schema_version == "lcse-ecological-relation-proof/9" and self.obligation_witness_manifest is not None:
                    required_root_assignment["relation_constraint_element_refs_digest"] = digest(list(self.obligation_witness_manifest.element_refs))
                if self.schema_version == "lcse-ecological-relation-proof/8" and self.obligation_witness_manifest is not None:
                    required_root_assignment["obligation_witness_manifest_digest"] = self.obligation_witness_manifest.content_digest
                if self.schema_version == "lcse-ecological-relation-proof/9" and (
                    self.relation_semantic_binding is not None
                    and self.obligation_witness_manifest is not None
                ):
                    required_root_assignment["relation_semantic_binding_digest"] = self.relation_semantic_binding.content_digest
                    required_root_assignment["obligation_witness_manifest_digest"] = self.obligation_witness_manifest.content_digest
                if self.schema_version == "lcse-ecological-relation-proof/9" and (
                    self.relation_semantic_binding is not None
                    and self.obligation_witness_manifest is not None
                ):
                    required_root_assignment["relation_semantic_binding_digest"] = self.relation_semantic_binding.content_digest
                    required_root_assignment["obligation_witness_manifest_digest"] = self.obligation_witness_manifest.content_digest
                if self.schema_version == "lcse-ecological-relation-proof/3":
                    required_root_assignment["scope_snapshot_digest"] = self.scope_snapshot_digest
                if (
                    self.schema_version in {"lcse-ecological-relation-proof/4", "lcse-ecological-relation-proof/5", "lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}
                    and isinstance(root_assignment, Mapping)
                    and "scope_snapshot_digest" in root_assignment
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_V4_CIRCULAR_SCOPE_DIGEST_FORBIDDEN")
                if (
                    not isinstance(root_assignment, Mapping)
                    or root.output_structure.get("effect")
                        != "ECOLOGICAL_RELATION:" + self.relation_kind.value + ":PROVEN"
                    or any(root_assignment.get(key) != value
                           for key, value in required_root_assignment.items())
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_ROOT_BINDING_MISMATCH")
            proof_node_by_ref = {
                item.proof_ref: item.certificate_node_ref
                for item in self.proof_reference_bindings
                if isinstance(item, EcologicalProofReferenceBinding)
            }
            proof_ref_by_node = {node_ref: proof_ref for proof_ref, node_ref in proof_node_by_ref.items()}
            witness_node_pairs = set()
            witness_roles = {
                "PARTICIPANT_IDENTITY_INDEPENDENCE": "R01_PARTICIPANT_IDENTITY_INDEPENDENCE",
                "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": "R01_RSN_ELEMENT_ESTABLISHMENT",
                "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": "R01_RSN_ELEMENT_ESTABLISHMENT",
                "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": "R01_RSN_ELEMENT_DENIAL_COLLAPSE",
                "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": "R01_RSN_ELEMENT_NON_SUBSTITUTION",
                "SOURCE_CORE_PRESERVED": "R01_SOURCE_CORE_PRESERVATION",
                "SOURCE_NON_ALIENATION": "R01_SOURCE_NON_ALIENATION",
                "TARGETS_INDEPENDENT": "R01_TARGET_IDENTITY_INDEPENDENCE",
            }
            proof_binding_by_node = {
                item.certificate_node_ref: item for item in self.proof_reference_bindings
                if isinstance(item, EcologicalProofReferenceBinding)
            }
            for binding in self.obligation_bindings:
                used_proof_refs = set()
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
                        "participant_identity_bindings_digest": self.participant_identity_bindings_digest,
                    }
                    if self.schema_version == "lcse-ecological-relation-proof/3":
                        required_assignment["scope_snapshot_digest"] = self.scope_snapshot_digest
                    if binding.obligation_kind in element_obligation_kinds and element_bindings:
                        node_input_proof_refs = tuple(sorted(
                            proof_ref_by_node[input_node_ref]
                            for input_node_ref in node.input_node_refs
                            if input_node_ref in proof_ref_by_node
                        ))
                        required_assignment.update({
                            "obligation_kind": binding.obligation_kind,
                            "relation_constraint_element_refs_digest": digest(list(element_refs)),
                            "relation_constraint_element_bindings_digest": element_bindings_digest,
                            "required_proof_refs_digest": digest(list(
                                node_input_proof_refs if self.schema_version == "lcse-ecological-relation-proof/8"
                                else binding.required_proof_refs
                            )),
                        })
                        if self.schema_version in {"lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}:
                            required_assignment["relation_constraint_element_bindings_digest"] = self.relation_constraint_element_bindings_digest
                    if self.schema_version in {"lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}:
                        required_assignment.update({
                            "environment_derivation_binding_digest": self.environment_derivation_binding.content_digest,
                            "environment_source_ref": self.environment_derivation_binding.source_ref,
                            "environment_target_refs_digest": digest(list(self.environment_derivation_binding.target_refs)),
                            "environment_parameter_boundary_digest": self.environment_derivation_binding.parameter_boundary_digest,
                            "relation_constraint_element_refs_digest": digest(list(element_refs)),
                            "relation_constraint_element_bindings_digest": self.relation_constraint_element_bindings_digest,
                        })
                    if self.schema_version == "lcse-ecological-relation-proof/8" and self.obligation_witness_manifest is not None:
                        required_assignment["obligation_witness_manifest_digest"] = self.obligation_witness_manifest.content_digest
                        if binding.obligation_kind in witness_roles:
                            witness_subject = assignment.get("environment_obligation_witness_subject_ref") if isinstance(assignment, Mapping) else None
                            witness_pair = (binding.obligation_kind, witness_subject)
                            first_input_binding = proof_binding_by_node.get(node.input_node_refs[0]) if node.input_node_refs else None
                            if (
                                not _ref(witness_subject)
                                or witness_pair not in {
                                    (entry.obligation_kind, entry.subject_ref)
                                    for entry in self.obligation_witness_manifest.entries
                                }
                                or witness_pair in witness_node_pairs
                                or not isinstance(first_input_binding, EcologicalProofReferenceBinding)
                                or first_input_binding.semantic_role != witness_roles[binding.obligation_kind]
                                or first_input_binding.subject_ref != witness_subject
                                or first_input_binding.obligation_witness_manifest_digest != self.obligation_witness_manifest.content_digest
                            ):
                                issues.append("ECOLOGICAL_PROOF_ARTIFACT_WITNESS_SUBJECT_BINDING_MISMATCH")
                            else:
                                witness_node_pairs.add(witness_pair)
                                required_assignment["environment_obligation_witness_manifest_digest"] = self.obligation_witness_manifest.content_digest
                                required_assignment["environment_obligation_witness_subject_ref"] = witness_subject
                        elif isinstance(assignment, Mapping) and (
                            "environment_obligation_witness_manifest_digest" in assignment
                            or "environment_obligation_witness_subject_ref" in assignment
                        ):
                            issues.append("ECOLOGICAL_PROOF_ARTIFACT_UNEXPECTED_WITNESS_NODE_BINDING")
                    if (
                        self.schema_version in {"lcse-ecological-relation-proof/4", "lcse-ecological-relation-proof/5", "lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}
                        and isinstance(assignment, Mapping)
                        and "scope_snapshot_digest" in assignment
                    ):
                        issues.append("ECOLOGICAL_PROOF_ARTIFACT_V4_CIRCULAR_SCOPE_DIGEST_FORBIDDEN")
                    used_proof_refs.update(
                        proof_ref_by_node[input_node_ref]
                        for input_node_ref in node.input_node_refs
                        if input_node_ref in proof_ref_by_node
                    )
                    if (
                        node.output_digest != expected_digest
                        or node.rule_ref != rule_ref
                        or node.rule_version != rule_version
                        or node.rule_digest != rule_digest
                        or node.output_structure.get("effect") != binding.expected_effect
                        or not isinstance(assignment, Mapping)
                        or any(assignment.get(key) != value
                               for key, value in required_assignment.items())
                        or (
                            not set(binding.required_proof_refs).issubset(set(node.assumption_refs))
                            if self.schema_version == "lcse-ecological-relation-proof/2"
                            else (
                                (
                                    tuple(node.input_node_refs) != tuple(sorted(
                                        proof_node_by_ref[ref]
                                        for ref in binding.required_proof_refs
                                        if ref in proof_node_by_ref
                                    ))
                                    if self.schema_version != "lcse-ecological-relation-proof/8"
                                    else not set(node.input_node_refs).issubset({
                                        proof_node_by_ref[proof_ref]
                                        for proof_ref in (
                                            set(binding.required_proof_refs)
                                            | {
                                                item.proof_ref
                                                for item in self.participant_identity_bindings
                                            }
                                        )
                                        if proof_ref in proof_node_by_ref
                                    })
                                )
                                if self.schema_version in {"lcse-ecological-relation-proof/5", "lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}
                                else not set(
                                    proof_node_by_ref[ref] for ref in binding.required_proof_refs
                                    if ref in proof_node_by_ref
                                ).issubset(set(node.input_node_refs))
                            )
                        )
                    ):
                        issues.append("ECOLOGICAL_PROOF_ARTIFACT_CERTIFICATE_NODE_BINDING_MISMATCH")
                if self.schema_version == "lcse-ecological-relation-proof/8" and not set(binding.required_proof_refs).issubset(used_proof_refs):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_OBLIGATION_PROOF_REF_USAGE_INCOMPLETE")
            if self.schema_version == "lcse-ecological-relation-proof/8" and self.obligation_witness_manifest is not None:
                expected_witness_pairs = {
                    (entry.obligation_kind, entry.subject_ref)
                    for entry in self.obligation_witness_manifest.entries
                }
                if witness_node_pairs != expected_witness_pairs:
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_WITNESS_NODE_COVERAGE_MISMATCH")
            if self.schema_version in {
                "lcse-ecological-relation-proof/3",
                "lcse-ecological-relation-proof/4",
                "lcse-ecological-relation-proof/5",
                "lcse-ecological-relation-proof/6",
                "lcse-ecological-relation-proof/7",
                "lcse-ecological-relation-proof/8",
                "lcse-ecological-relation-proof/9",
            }:
                for proof_binding in self.proof_reference_bindings:
                    node = nodes.get(proof_binding.certificate_node_ref)
                    if not isinstance(node, ProofCertificateNodeV2):
                        issues.append("ECOLOGICAL_PROOF_ARTIFACT_PROOF_REFERENCE_NODE_MISSING")
                        continue
                    assignment = (
                        node.output_structure.get("assignment", {})
                        if isinstance(node.output_structure, Mapping) else {}
                    )
                    expected_assignment = {
                        "proof_ref": proof_binding.proof_ref,
                        "source_kind": proof_binding.source_kind,
                        "participant_ref": proof_binding.participant_ref,
                        "source_scope_digest": proof_binding.source_scope_digest,
                        "source_certificate_digest": proof_binding.source_certificate_digest,
                        "source_contract_ref": proof_binding.source_contract_ref,
                        "source_receipt_ref": proof_binding.source_receipt_ref,
                        "relation_scope_basis_digest": self.scope_basis_digest,
                        "relation_evidence_snapshot_digest": self.evidence_snapshot_digest,
                        "relation_rule_snapshot_digest": self.rule_snapshot_digest,
                    }
                    if self.schema_version in {"lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}:
                        expected_assignment.update({
                            "relation_ref": self.relation_ref,
                            "relation_constraint_basis_digest": self.relation_constraint_basis_digest,
                            "proof_target_assignment_digest": self.proof_target_assignment_digest,
                            "participant_refs_digest": digest(list(self.participant_refs)),
                            "participant_identity_bindings_digest": self.participant_identity_bindings_digest,
                            "environment_derivation_binding_digest": self.environment_derivation_binding.content_digest,
                            "environment_source_ref": self.environment_derivation_binding.source_ref,
                            "environment_target_refs_digest": digest(list(self.environment_derivation_binding.target_refs)),
                            "environment_parameter_boundary_digest": self.environment_derivation_binding.parameter_boundary_digest,
                            "relation_constraint_element_refs_digest": digest(list(element_refs)),
                            "relation_constraint_element_bindings_digest": self.relation_constraint_element_bindings_digest,
                        })
                        if self.schema_version == "lcse-ecological-relation-proof/8" and self.obligation_witness_manifest is not None:
                            expected_assignment["obligation_witness_manifest_digest"] = self.obligation_witness_manifest.content_digest
                    elif self.schema_version == "lcse-ecological-relation-proof/9":
                        expected_assignment.update({
                            "relation_ref": self.relation_ref,
                            "relation_constraint_basis_digest": self.relation_constraint_basis_digest,
                            "proof_target_assignment_digest": self.proof_target_assignment_digest,
                            "participant_refs_digest": digest(list(self.participant_refs)),
                            "participant_identity_bindings_digest": self.participant_identity_bindings_digest,
                            "environment_derivation_binding_digest": "",
                            "environment_source_ref": "",
                            "environment_target_refs_digest": "",
                            "environment_parameter_boundary_digest": self.relation_semantic_binding.environment_evolution_frame.environment_parameter_boundary.boundary_digest,
                            "relation_constraint_element_refs_digest": digest(list(element_refs)),
                            "relation_constraint_element_bindings_digest": self.relation_constraint_element_bindings_digest,
                            "obligation_witness_manifest_digest": self.obligation_witness_manifest.content_digest,
                            "semantic_binding_digest": self.relation_semantic_binding.content_digest,
                        })
                    if proof_binding.semantic_role:
                        expected_assignment["semantic_role"] = proof_binding.semantic_role
                        expected_assignment["subject_ref"] = proof_binding.subject_ref
                    if proof_binding.semantic_fact_digest:
                        expected_assignment["semantic_fact_digest"] = proof_binding.semantic_fact_digest
                    if proof_binding.source_root_output_digest:
                        expected_assignment["source_root_output_digest"] = proof_binding.source_root_output_digest
                    if proof_binding.source_core_breakage_fact_digest:
                        expected_assignment["source_core_breakage_fact_digest"] = (
                            proof_binding.source_core_breakage_fact_digest
                        )
                    if proof_binding.source_category_alienation_fact_digest:
                        expected_assignment["source_category_alienation_fact_digest"] = (
                            proof_binding.source_category_alienation_fact_digest
                        )
                    if self.schema_version in {"lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8", "lcse-ecological-relation-proof/9"} and (
                        proof_binding.relation_scope_basis_digest != self.scope_basis_digest
                        or proof_binding.relation_evidence_snapshot_digest != self.evidence_snapshot_digest
                        or proof_binding.relation_rule_snapshot_digest != self.rule_snapshot_digest
                    ):
                        issues.append("ECOLOGICAL_PROOF_ARTIFACT_PROOF_REFERENCE_RELATION_SNAPSHOT_BINDING_MISMATCH")
                    if self.schema_version == "lcse-ecological-relation-proof/3":
                        expected_assignment["relation_scope_snapshot_digest"] = self.scope_snapshot_digest
                    if (
                        self.schema_version in {"lcse-ecological-relation-proof/4", "lcse-ecological-relation-proof/5", "lcse-ecological-relation-proof/6", "lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}
                        and isinstance(assignment, Mapping)
                        and "relation_scope_snapshot_digest" in assignment
                    ):
                        issues.append("ECOLOGICAL_PROOF_ARTIFACT_V4_CIRCULAR_SCOPE_DIGEST_FORBIDDEN")
                    if isinstance(assignment, Mapping):
                        mismatched_assignment_fields = tuple(sorted(
                            key for key, value in expected_assignment.items()
                            if assignment.get(key) != value
                        ))
                        if mismatched_assignment_fields:
                            issues.append(
                                "ECOLOGICAL_PROOF_ARTIFACT_PROOF_REFERENCE_NODE_BINDING_FIELDS_MISMATCH:"
                                + ",".join(mismatched_assignment_fields)
                            )
                    else:
                        mismatched_assignment_fields = ("assignment",)
                    if (
                        node.output_digest != proof_binding.expected_output_digest
                        or node.rule_ref != proof_binding.rule_ref
                        or node.rule_version != proof_binding.rule_version
                        or node.rule_digest != proof_binding.rule_digest
                        or not isinstance(node.output_structure, Mapping)
                        or node.output_structure.get("effect") != proof_binding.expected_effect
                        or not isinstance(assignment, Mapping)
                        or bool(mismatched_assignment_fields)
                        or proof_binding.proof_ref in node.assumption_refs
                    ):
                        issues.append("ECOLOGICAL_PROOF_ARTIFACT_PROOF_REFERENCE_NODE_BINDING_MISMATCH")
                if set(self.required_proof_refs).intersection(certificate.assumption_refs) or any(
                    set(self.required_proof_refs).intersection(node.assumption_refs)
                    for node in certificate.nodes
                ):
                    issues.append("ECOLOGICAL_PROOF_ARTIFACT_PROOF_REFS_MUST_NOT_BE_ASSUMPTIONS")
            elif not set(self.required_proof_refs).issubset(set(certificate.assumption_refs)):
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
    participant_identity_bindings: tuple[EcologicalParticipantIdentityProofBinding, ...],
    proof_reference_bindings: tuple[EcologicalProofReferenceBinding, ...] = (),
    scope_snapshot_digest: str = "",
    schema_version: str = "lcse-ecological-relation-proof/4",
    environment_derivation_binding: EcologicalEnvironmentDerivationArtifactBinding | None = None,
    obligation_witness_manifest: EcologicalRelationObligationWitnessManifestV1 | EcologicalRelationObligationWitnessManifestV2 | None = None,
    relation_semantic_binding: EcologicalRelationSemanticBindingV1 | None = None,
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

    element_bindings_digest = ""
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
    if schema_version in {
        "lcse-ecological-relation-proof/6",
        "lcse-ecological-relation-proof/7",
        "lcse-ecological-relation-proof/8",
        "lcse-ecological-relation-proof/9",
    }:
        element_bindings = preconditions.relation_constraint_element_bindings
        if (
            not isinstance(element_bindings, tuple)
            or not element_bindings
            or any(
                not isinstance(item, EcologicalRelationConstraintElementProofInputV2)
                or item.validate()
                for item in element_bindings
            )
        ):
            raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_RSN_ELEMENT_BINDINGS_INVALID")
        element_bindings_digest = digest([item.body() for item in element_bindings])
    if schema_version == "lcse-ecological-relation-proof/9":
        frame = preconditions.environment_evolution_transition_frame
        if (
            preconditions.relation_kind is not EcologicalRelationKind.ENVIRONMENT_EVOLUTION
            or not isinstance(relation_semantic_binding, EcologicalRelationSemanticBindingV1)
            or relation_semantic_binding.validate(tuple(sorted(set(participant_refs))))
            or frame is None
            or frame.body() != relation_semantic_binding.environment_evolution_frame.body()
            or not isinstance(obligation_witness_manifest, EcologicalRelationObligationWitnessManifestV2)
            or obligation_witness_manifest.validate()
            or obligation_witness_manifest.relation_ref != relation_ref
            or obligation_witness_manifest.relation_kind is not preconditions.relation_kind
            or obligation_witness_manifest.participant_refs != tuple(sorted(set(participant_refs)))
            or obligation_witness_manifest.semantic_binding_digest != relation_semantic_binding.content_digest
            or obligation_witness_manifest.proof_target_assignment_digest != preconditions.proof_target_assignment_digest
            or obligation_witness_manifest.scope_basis_digest != scope_basis_digest
            or obligation_witness_manifest.evidence_snapshot_digest != evidence_snapshot_digest
            or obligation_witness_manifest.rule_snapshot_digest != rule_snapshot_digest
            or obligation_witness_manifest.relation_constraint_basis_digest != preconditions.relation_constraint_basis_digest
            or obligation_witness_manifest.parameter_boundary_digest
                != frame.environment_parameter_boundary.boundary_digest
        ):
            raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_SCHEMA9_BUILDER_FRAME_INVALID")
    elif relation_semantic_binding is not None:
        raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_SEMANTIC_BINDING_SCHEMA_MISMATCH")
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
        participant_identity_bindings=participant_identity_bindings,
        proof_reference_bindings=proof_reference_bindings,
        scope_snapshot_digest=scope_snapshot_digest,
        schema_version=schema_version,
        environment_derivation_binding=environment_derivation_binding,
        relation_constraint_element_bindings_digest=element_bindings_digest,
        obligation_witness_manifest=obligation_witness_manifest,
        relation_semantic_binding=relation_semantic_binding,
    )
    return seal_ecological_relation_proof_artifact(artifact)


def build_ecological_relation_root_certificate_v2(
    *,
    proof_ref: str,
    relation_ref: str,
    relation_kind: EcologicalRelationKind,
    scope_snapshot,
    claim_ref: str,
    rule_snapshot,
    proof_reference_bindings: tuple[EcologicalProofReferenceBinding, ...],
    participant_identity_bindings: tuple[EcologicalParticipantIdentityProofBinding, ...],
    proof_reference_nodes: tuple[ProofCertificateNodeV2, ...] | None = None,
    expected_obligation_kinds: tuple[str, ...],
    obligation_bindings: tuple[EcologicalProofObligationBinding, ...] | None,
    obligation_nodes: tuple[ProofCertificateNodeV2, ...],
    root_node: ProofCertificateNodeV2,
    created_at: str,
    identity_proof_refs_separate: bool | None = None,
    relation_semantic_binding_digest: str = "",
    obligation_witness_manifest_digest: str = "",
) -> ProofCertificateV2:
    """Assemble a canonical relation DAG from typed proof leaves and rule nodes.

    This function owns certificate ordering, participant identity-to-proof-ref
    linkage and RuleStore snapshot linkage. Callers must provide the exact
    canonical obligation-kind set for the artifact being assembled; a bounded
    fixture may declare its smaller test set explicitly. The artifact validator
    remains the single owner of relation-specific role/subject semantics; the
    V6 worker authenticates source attestations and replays finite-rule logic.
    """
    from .rules import RuleStatus, rule_record_digest, rule_ref_for_record
    from .rule_store import RuleStoreSnapshot
    from .open_domain_scope import OpenDomainScopeSnapshot

    if proof_reference_nodes is None:
        proof_reference_nodes = build_ecological_proof_reference_nodes_v2(
            proof_reference_bindings=proof_reference_bindings,
            claim_ref=claim_ref,
        )

    if identity_proof_refs_separate is None:
        identity_proof_refs_separate = (
            isinstance(proof_reference_bindings, tuple)
            and any(
                isinstance(item, EcologicalProofReferenceBinding)
                and item.source_kind == "P_ID_RECEIPT"
                and item.semantic_role == "PARTICIPANT_P_ID_IDENTITY"
                for item in proof_reference_bindings
            )
        )

    if (
        not isinstance(proof_ref, str) or not proof_ref.startswith("proof:")
        or not isinstance(relation_ref, str) or not relation_ref.startswith("relation:")
        or not isinstance(relation_kind, EcologicalRelationKind)
        or not isinstance(scope_snapshot, OpenDomainScopeSnapshot)
        or scope_snapshot.validate()
        or not isinstance(claim_ref, str) or claim_ref != scope_snapshot.claim_ref
        or not isinstance(rule_snapshot, RuleStoreSnapshot)
        or rule_snapshot.validate()
        or rule_snapshot.tenant_ref != scope_snapshot.tenant_ref
        or not isinstance(expected_obligation_kinds, tuple)
        or not expected_obligation_kinds
        or type(identity_proof_refs_separate) is not bool
        or any(not isinstance(item, str) or not _ref(item) for item in expected_obligation_kinds)
        or expected_obligation_kinds != tuple(sorted(set(expected_obligation_kinds)))
        or not isinstance(created_at, str)
        or not isinstance(root_node, ProofCertificateNodeV2)
        or root_node.validate()
        or bool(relation_semantic_binding_digest) != bool(obligation_witness_manifest_digest)
        or (relation_semantic_binding_digest and not _sha(relation_semantic_binding_digest))
        or (obligation_witness_manifest_digest and not _sha(obligation_witness_manifest_digest))
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_CERTIFICATE_INPUT_INVALID")

    local_scope = scope_snapshot.to_local_scope()
    if dict(scope_snapshot.parameter_digests).get("rule_snapshot") != rule_snapshot.snapshot_digest:
        raise ValueError("ECOLOGICAL_RELATION_ROOT_RULE_SNAPSHOT_SCOPE_MISMATCH")

    participant_refs = tuple(sorted(scope_snapshot.identity_target_refs))
    relation_bindings = tuple(
        item for item in scope_snapshot.semantic_domain.bindings
        if item.semantic_ref == relation_ref and item.kind == "RELATION"
    )
    root_assignment = root_node.output_structure.get("assignment")
    if (
        not participant_refs
        or len(relation_bindings) != 1
        or not isinstance(root_assignment, Mapping)
        or root_assignment.get("relation_ref") != relation_ref
        or root_assignment.get("scope_basis_digest") != scope_snapshot.relation_basis_digest
        or root_assignment.get("rule_snapshot_digest") != rule_snapshot.snapshot_digest
        or root_assignment.get("participant_refs_digest") != digest(list(participant_refs))
        or root_node.claim_ref != claim_ref
        or root_node.output_structure.get("effect")
            != "ECOLOGICAL_RELATION:" + relation_kind.value + ":PROVEN"
        or (
            relation_semantic_binding_digest
            and root_assignment.get("relation_semantic_binding_digest") != relation_semantic_binding_digest
        )
        or (
            obligation_witness_manifest_digest
            and root_assignment.get("obligation_witness_manifest_digest") != obligation_witness_manifest_digest
        )
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_FRAME_BINDING_INVALID")

    if (
        not isinstance(participant_identity_bindings, tuple)
        or any(
            not isinstance(item, EcologicalParticipantIdentityProofBinding) or item.validate()
            for item in participant_identity_bindings
        )
        or tuple(item.participant_ref for item in participant_identity_bindings) != participant_refs
        or root_assignment.get("participant_identity_bindings_digest")
            != digest([item.body() for item in participant_identity_bindings])
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_PARTICIPANT_BINDINGS_INVALID")

    if (
        not isinstance(proof_reference_bindings, tuple)
        or not proof_reference_bindings
        or any(
            not isinstance(item, EcologicalProofReferenceBinding) or item.validate()
            for item in proof_reference_bindings
        )
        or tuple(item.proof_ref for item in proof_reference_bindings)
            != tuple(sorted({item.proof_ref for item in proof_reference_bindings}))
        or not isinstance(proof_reference_nodes, tuple)
        or any(
            not isinstance(item, ProofCertificateNodeV2) or item.validate()
            for item in proof_reference_nodes
        )
        or tuple(item.node_ref for item in proof_reference_nodes)
            != tuple(sorted({item.node_ref for item in proof_reference_nodes}))
        or len(proof_reference_nodes) != len(proof_reference_bindings)
        or {item.node_ref for item in proof_reference_nodes}
            != {item.certificate_node_ref for item in proof_reference_bindings}
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_PROOF_REFERENCE_NODES_INVALID")

    identity_source_items = tuple(
        item for item in proof_reference_bindings
        if item.source_kind == "P_ID_RECEIPT"
    )
    identity_source_bindings = {
        item.participant_ref: item for item in identity_source_items
    }
    identity_by_participant = {
        item.participant_ref: item for item in participant_identity_bindings
    }
    if (
        len(identity_source_bindings) != len(identity_source_items)
        or set(identity_source_bindings) != set(participant_refs)
        or any(
            identity_source_bindings[participant].proof_ref
                != identity_by_participant[participant].proof_ref
            or identity_source_bindings[participant].source_scope_digest
                != identity_by_participant[participant].identity_scope_digest
            or identity_source_bindings[participant].source_certificate_digest
                != identity_by_participant[participant].certificate_digest
            or identity_source_bindings[participant].source_contract_ref
                != identity_by_participant[participant].identity_contract_ref
            or identity_source_bindings[participant].source_receipt_ref
                != identity_by_participant[participant].receipt_ref
            for participant in participant_refs
        )
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_PARTICIPANT_IDENTITY_PROOF_MISMATCH")

    derived_obligation_bindings = derive_ecological_proof_obligation_bindings_v2(
        proof_reference_bindings=proof_reference_bindings,
        proof_reference_nodes=proof_reference_nodes,
        obligation_nodes=obligation_nodes,
        expected_obligation_kinds=expected_obligation_kinds,
        identity_proof_refs_separate=identity_proof_refs_separate,
    )
    if obligation_bindings is not None and obligation_bindings != derived_obligation_bindings:
        raise ValueError("ECOLOGICAL_RELATION_ROOT_OBLIGATION_BINDINGS_NOT_CANONICAL")
    obligation_bindings = derived_obligation_bindings

    if (
        not isinstance(obligation_bindings, tuple)
        or not obligation_bindings
        or any(
            not isinstance(item, EcologicalProofObligationBinding) or item.validate()
            for item in obligation_bindings
        )
        or tuple(item.obligation_kind for item in obligation_bindings)
            != tuple(sorted({item.obligation_kind for item in obligation_bindings}))
        or not isinstance(obligation_nodes, tuple)
        or not obligation_nodes
        or any(
            not isinstance(item, ProofCertificateNodeV2) or item.validate()
            for item in obligation_nodes
        )
        or tuple(item.node_ref for item in obligation_nodes)
            != tuple(sorted({item.node_ref for item in obligation_nodes}))
        or {item.node_ref for item in obligation_nodes}
            != {
                node_ref for item in obligation_bindings
                for node_ref in item.certificate_node_refs
            }
        or tuple(sorted({
            proof_ref for item in obligation_bindings
            for proof_ref in item.required_proof_refs
        })) != tuple(
            item.proof_ref for item in proof_reference_bindings
            if not (
                identity_proof_refs_separate
                and item.source_kind == "P_ID_RECEIPT"
            )
        )
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_OBLIGATION_GRAPH_INVALID")

    expected_root_inputs = tuple(sorted(
        node_ref for item in obligation_bindings
        for node_ref in item.certificate_node_refs
    ))
    if (
        root_node.input_node_refs != expected_root_inputs
        or root_node.input_slot_refs != tuple(sorted(root_node.input_slot_refs))
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_OBLIGATION_EDGE_COVERAGE_INVALID")

    all_nodes = (*proof_reference_nodes, *obligation_nodes, root_node)
    if (
        len(all_nodes) > 256
        or len({item.node_ref for item in all_nodes}) != len(all_nodes)
        or any(
            item.node_kind != "FINITE_RULE" or item.claim_ref != claim_ref
            for item in all_nodes
        )
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_CERTIFICATE_NODE_BUDGET_OR_DUPLICATE")

    rule_by_key = {
        (rule_ref_for_record(rule), rule.version): rule
        for rule in rule_snapshot.rules
    }
    receipt_by_key = {
        (receipt.rule_id, receipt.rule_version): receipt
        for receipt in rule_snapshot.publication_receipts
    }
    for node in all_nodes:
        effect = node.output_structure.get("effect")
        if (
            isinstance(effect, str)
            and effect.startswith("ECOLOGICAL_PROOF_REFERENCE:")
        ):
            # A proof-reference leaf is not an executed RuleStore expression.
            # Its source rule/version/digest are provenance metadata from the
            # independently attested source certificate and are checked by
            # the V6 trust-profile proof-reference allowlist plus the source
            # attestation closure. Requiring that source rule to be republished
            # in this relation's RuleStore snapshot incorrectly rejects
            # canonical built-in P_ID identity/denial proof roots.
            continue
        rule = rule_by_key.get((node.rule_ref, node.rule_version))
        receipt = (
            receipt_by_key.get((rule.rule_id, rule.version))
            if rule is not None else None
        )
        if (
            rule is None or rule.status is not RuleStatus.ACTIVE
            or rule_record_digest(rule) != node.rule_digest
            or receipt is None or receipt.action != "PUBLISH"
            or receipt.rule_digest != node.rule_digest
        ):
            raise ValueError(
                "ECOLOGICAL_RELATION_ROOT_RULE_SNAPSHOT_BINDING_INVALID|"
                + node.rule_ref + "|" + node.rule_version
            )

    certificate = ProofCertificateV2(
        proof_ref=proof_ref,
        scope_digest=local_scope.scope_digest,
        root_node_ref=root_node.node_ref,
        nodes=tuple(all_nodes),
        evidence_refs=tuple(sorted({
            ref for node in all_nodes for ref in node.evidence_refs
        })),
        assumption_refs=tuple(sorted({
            ref for node in all_nodes for ref in node.assumption_refs
        })),
        created_at=created_at,
        rule_protocol_digest=rule_protocol_digest_v2(tuple(all_nodes)),
    )
    issues = certificate.validate()
    if issues:
        raise ValueError(
            "ECOLOGICAL_RELATION_ROOT_CERTIFICATE_INVALID|" + "|".join(issues)
        )
    return certificate


_R01_ROOT_FRAME_ASSIGNMENT_FIELDS = (
    "relation_ref",
    "relation_constraint_basis_digest",
    "proof_target_assignment_digest",
    "scope_basis_digest",
    "evidence_snapshot_digest",
    "rule_snapshot_digest",
    "participant_refs_digest",
    "participant_identity_bindings_digest",
    "environment_derivation_binding_digest",
    "environment_source_ref",
    "environment_target_refs_digest",
    "environment_parameter_boundary_digest",
    "relation_constraint_element_refs_digest",
    "relation_constraint_element_bindings_digest",
)


def build_ecological_relation_root_expression_v3(*, include_witness_manifest: bool = False):
    """Return the reusable finite-rule/3 root expression for canonical R01.

    The expression copies the frozen relation frame from the first typed
    obligation node and unions proof-reference membership across all consumed
    obligation nodes. Exact twelve-kind coverage and frame equality are checked
    by the node builder and the schema/7 artifact validator, not self-asserted
    by this transport expression.
    """
    from .finite_rule_v2 import (
        FiniteRuleExpressionV3, FiniteRuleInputSlotV3,
        FiniteRuleOutputBindingV3, validate_finite_rule_v3,
    )

    if type(include_witness_manifest) is not bool:
        raise ValueError("ECOLOGICAL_RELATION_ROOT_RULE_V3_INPUT_INVALID")
    kinds = ecological_relation_proof_obligation_kinds(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
    )
    effects = tuple(sorted(
        "ECOLOGICAL_OBLIGATION:" + kind + ":PROVEN" for kind in kinds
    ))
    structures = tuple(sorted(
        "structure:ecological-obligation:" + kind.lower() for kind in kinds
    ))
    slots = tuple(
        FiniteRuleInputSlotV3(
            slot_ref="slot:ecological-relation-root:" + f"{index:03d}",
            required_effects=effects,
            required_structure_refs=structures,
            optional=True,
        )
        for index in range(128)
    )
    first_slot = slots[0].slot_ref
    outputs = [
        FiniteRuleOutputBindingV3(
            "condition_gate", "boolean", {"op": "const", "value": True},
        ),
        FiniteRuleOutputBindingV3(
            "member_proof_refs", "string_list",
            {"op": "union", "path": "assignment.member_proof_refs"},
        ),
        FiniteRuleOutputBindingV3(
            "member_proof_refs_digest", "string",
            {
                "op": "digest",
                "source": {"op": "union", "path": "assignment.member_proof_refs"},
            },
        ),
    ]
    outputs.extend(
        FiniteRuleOutputBindingV3(
            field, "string",
            {"op": "input", "slot_ref": first_slot, "path": "assignment." + field},
        )
        for field in _R01_ROOT_FRAME_ASSIGNMENT_FIELDS
    )
    if include_witness_manifest:
        outputs.append(FiniteRuleOutputBindingV3(
            "obligation_witness_manifest_digest", "string",
            {"op": "input", "slot_ref": first_slot, "path": "assignment.obligation_witness_manifest_digest"},
        ))
    expression = FiniteRuleExpressionV3(
        schema_version="finite-rule/3",
        input_slots=slots,
        domains=(("condition_gate", (True,)),),
        structure_ref_binding={
            "op": "const", "value": "structure:ecological-relation",
        },
        output_bindings=tuple(sorted(outputs, key=lambda item: item.field)),
        condition={"op": "eq", "field": "condition_gate", "value": True},
        effect="ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN",
    )
    issues = validate_finite_rule_v3(expression, max_input_slots=128)
    if issues:
        raise ValueError(
            "ECOLOGICAL_RELATION_ROOT_RULE_V3_INVALID|" + "|".join(issues)
        )
    return expression


def build_ecological_relation_root_node_v3(
    *,
    node_ref: str,
    rule_ref: str,
    rule_version: str,
    rule_digest: str,
    claim_ref: str,
    expression,
    obligation_nodes: tuple[ProofCertificateNodeV2, ...],
    include_witness_manifest: bool = False,
) -> ProofCertificateNodeV2:
    """Build the single R01 root node from the complete twelve-kind obligation set."""
    from .finite_rule_v2 import (
        FiniteRuleExpressionV3, evaluate_finite_rule_v3, finite_rule_v3_digest,
    )

    expected_kinds = ecological_relation_proof_obligation_kinds(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
    )
    if (
        not _ref(node_ref) or not node_ref.startswith("proof-node:")
        or not _ref(rule_ref) or not rule_ref.startswith("rule:")
        or not _ref(rule_version) or not _sha(rule_digest)
        or not _ref(claim_ref) or not claim_ref.startswith("claim:")
        or not isinstance(expression, FiniteRuleExpressionV3)
        or type(include_witness_manifest) is not bool
        or finite_rule_v3_digest(expression)
            != finite_rule_v3_digest(build_ecological_relation_root_expression_v3(
                include_witness_manifest=include_witness_manifest,
            ))
        or not isinstance(obligation_nodes, tuple)
        or not obligation_nodes or len(obligation_nodes) > 128
        or any(
            not isinstance(item, ProofCertificateNodeV2) or item.validate()
            for item in obligation_nodes
        )
        or tuple(item.node_ref for item in obligation_nodes)
            != tuple(sorted({item.node_ref for item in obligation_nodes}))
        or any(item.claim_ref != claim_ref for item in obligation_nodes)
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_NODE_V3_INPUT_INVALID")

    nodes_by_kind: dict[str, list[ProofCertificateNodeV2]] = {}
    frame_assignment = None
    witness_manifest_digest = None
    for node in obligation_nodes:
        output = node.output_structure
        assignment = output.get("assignment") if isinstance(output, Mapping) else None
        effect = output.get("effect") if isinstance(output, Mapping) else None
        prefix = "ECOLOGICAL_OBLIGATION:"
        suffix = ":PROVEN"
        if (
            not isinstance(effect, str)
            or not effect.startswith(prefix)
            or not effect.endswith(suffix)
        ):
            raise ValueError("ECOLOGICAL_RELATION_ROOT_NODE_V3_OBLIGATION_EFFECT_INVALID")
        kind = effect[len(prefix):-len(suffix)]
        if kind not in expected_kinds or output.get("structure_ref") != (
            "structure:ecological-obligation:" + kind.lower()
        ) or node.node_kind != "FINITE_RULE":
            raise ValueError("ECOLOGICAL_RELATION_ROOT_NODE_V3_OBLIGATION_KIND_INVALID")
        if (
            not isinstance(assignment, Mapping)
            or any(field not in assignment for field in _R01_ROOT_FRAME_ASSIGNMENT_FIELDS)
            or not isinstance(assignment.get("member_proof_refs"), (tuple, list))
            or list(assignment.get("member_proof_refs", ()))
                != sorted(set(assignment.get("member_proof_refs", ())))
            or assignment.get("member_proof_refs_digest")
                != digest(list(assignment.get("member_proof_refs", ())))
            or any(
                not _ref(item) or not item.startswith("proof:")
                for item in assignment.get("member_proof_refs", ())
            )
            or assignment.get("obligation_kind") != kind
        ):
            raise ValueError("ECOLOGICAL_RELATION_ROOT_NODE_V3_OBLIGATION_FRAME_INVALID")
        current_frame = {
            field: assignment[field] for field in _R01_ROOT_FRAME_ASSIGNMENT_FIELDS
        }
        if frame_assignment is None:
            frame_assignment = current_frame
        elif current_frame != frame_assignment:
            raise ValueError("ECOLOGICAL_RELATION_ROOT_NODE_V3_FRAME_DISAGREEMENT")
        if include_witness_manifest:
            current_manifest_digest = assignment.get("obligation_witness_manifest_digest")
            if not _sha(current_manifest_digest):
                raise ValueError("ECOLOGICAL_RELATION_ROOT_NODE_V3_WITNESS_MANIFEST_BINDING_MISSING")
            if witness_manifest_digest is None:
                witness_manifest_digest = current_manifest_digest
            elif current_manifest_digest != witness_manifest_digest:
                raise ValueError("ECOLOGICAL_RELATION_ROOT_NODE_V3_WITNESS_MANIFEST_FRAME_DISAGREEMENT")
        nodes_by_kind.setdefault(kind, []).append(node)

    if tuple(sorted(nodes_by_kind)) != tuple(sorted(expected_kinds)):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_NODE_V3_CANONICAL_OBLIGATION_SET_INCOMPLETE")

    inputs = {
        expression.input_slots[index].slot_ref: node.output_structure
        for index, node in enumerate(obligation_nodes)
    }
    evaluation = evaluate_finite_rule_v3(expression, inputs, max_input_slots=128)
    if evaluation.status.value != "PASS" or not isinstance(evaluation.output, Mapping):
        raise ValueError(
            "ECOLOGICAL_RELATION_ROOT_NODE_V3_RULE_EVALUATION_FAILED|"
            + "|".join(evaluation.errors)
        )
    node = ProofCertificateNodeV2(
        node_ref=node_ref,
        rule_ref=rule_ref,
        rule_version=rule_version,
        rule_digest=rule_digest,
        input_node_refs=tuple(item.node_ref for item in obligation_nodes),
        input_slot_refs=tuple(sorted(inputs)),
        claim_ref=claim_ref,
        evidence_refs=(),
        assumption_refs=(),
        output_structure=evaluation.output,
        output_digest=evaluation.output_digest,
    )
    issues = node.validate()
    if issues:
        raise ValueError(
            "ECOLOGICAL_RELATION_ROOT_NODE_V3_BUILD_FAILED|" + "|".join(issues)
        )
    return node


@dataclass(frozen=True)
class EcologicalRelationObligationNodeSpecV1:
    obligation_kind: str
    node_ref: str
    rule_ref: str
    rule_version: str
    proof_refs: tuple[str, ...]
    witness_source_proof_ref: str = ""

    def validate(self) -> tuple[str, ...]:
        issues = []
        expected = ecological_relation_proof_obligation_kinds(
            EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        )
        if self.obligation_kind not in expected:
            issues.append("R01_OBLIGATION_SPEC_KIND_INVALID")
        if not _ref(self.node_ref) or not self.node_ref.startswith("proof-node:"):
            issues.append("R01_OBLIGATION_SPEC_NODE_REF_INVALID")
        if not _ref(self.rule_ref) or not self.rule_ref.startswith("rule:"):
            issues.append("R01_OBLIGATION_SPEC_RULE_REF_INVALID")
        if not _ref(self.rule_version):
            issues.append("R01_OBLIGATION_SPEC_RULE_VERSION_INVALID")
        if (
            not isinstance(self.proof_refs, tuple)
            or not self.proof_refs
            or self.proof_refs != tuple(sorted(set(self.proof_refs)))
            or any(not _ref(item) or not item.startswith("proof:") for item in self.proof_refs)
        ):
            issues.append("R01_OBLIGATION_SPEC_PROOF_REFS_INVALID")
        if self.witness_source_proof_ref and (
            not _ref(self.witness_source_proof_ref)
            or self.witness_source_proof_ref not in self.proof_refs
        ):
            issues.append("R01_OBLIGATION_SPEC_WITNESS_SOURCE_INVALID")
        return tuple(issues)


@dataclass(frozen=True)
class EcologicalRelationRootCertificateBuildV3:
    certificate: ProofCertificateV2
    proof_reference_nodes: tuple[ProofCertificateNodeV2, ...]
    obligation_nodes: tuple[ProofCertificateNodeV2, ...]
    obligation_bindings: tuple[EcologicalProofObligationBinding, ...]
    root_node: ProofCertificateNodeV2


def build_ecological_relation_root_certificate_from_published_rules_v3(
    *,
    proof_ref: str,
    relation_ref: str,
    scope_snapshot,
    claim_ref: str,
    rule_snapshot,
    expression_provider,
    proof_reference_bindings: tuple[EcologicalProofReferenceBinding, ...],
    participant_identity_bindings: tuple[EcologicalParticipantIdentityProofBinding, ...],
    relation_constraint_element_bindings: tuple[EcologicalRelationConstraintElementProofInputV2, ...],
    environment_derivation_binding: EcologicalEnvironmentDerivationArtifactBinding,
    obligation_specs: tuple[EcologicalRelationObligationNodeSpecV1, ...],
    obligation_witness_manifest: EcologicalRelationObligationWitnessManifestV1 | None = None,
    root_rule_ref: str,
    root_rule_version: str,
    root_node_ref: str,
    created_at: str,
) -> EcologicalRelationRootCertificateBuildV3:
    """Assemble a canonical R01 root DAG from published, frame-generic rules.

    This builds the proof-graph structure only. Typed element/environment
    contracts and the existing canonical role/subject validator are mandatory
    inputs; semantic witnesses are still independently recomputed by the R01
    semantic verifier before admission.
    """
    from .finite_rule_v2 import FiniteRuleExpressionV3, finite_rule_v3_digest
    from .open_domain_scope import OpenDomainScopeSnapshot
    from .rule_store import RuleStoreSnapshot
    from .rules import RuleStatus

    expected_kinds = tuple(sorted(ecological_relation_proof_obligation_kinds(
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
    )))
    if (
        not _ref(proof_ref) or not proof_ref.startswith("proof:")
        or not _ref(relation_ref) or not relation_ref.startswith("relation:")
        or not isinstance(scope_snapshot, OpenDomainScopeSnapshot)
        or not isinstance(rule_snapshot, RuleStoreSnapshot)
        or not _ref(claim_ref) or not claim_ref.startswith("claim:")
        or not _ref(root_rule_ref) or not root_rule_ref.startswith("rule:")
        or not _ref(root_rule_version) or not _ref(root_node_ref)
        or not root_node_ref.startswith("proof-node:")
        or not isinstance(created_at, str) or not created_at.strip()
        or not callable(getattr(expression_provider, "resolve", None))
        or not isinstance(proof_reference_bindings, tuple)
        or not proof_reference_bindings
        or proof_reference_bindings != tuple(sorted(
            proof_reference_bindings, key=lambda item: item.proof_ref,
        ))
        or not isinstance(participant_identity_bindings, tuple)
        or not isinstance(relation_constraint_element_bindings, tuple)
        or not relation_constraint_element_bindings
        or any(
            not isinstance(item, EcologicalRelationConstraintElementProofInputV2)
            or item.validate()
            or item.relation_ref != relation_ref
            for item in relation_constraint_element_bindings
        )
        or relation_constraint_element_bindings != tuple(sorted(
            relation_constraint_element_bindings, key=lambda item: item.constraint_ref,
        ))
        or len({item.constraint_ref for item in relation_constraint_element_bindings})
            != len(relation_constraint_element_bindings)
        or not isinstance(environment_derivation_binding, EcologicalEnvironmentDerivationArtifactBinding)
        or (obligation_witness_manifest is not None and (
            not isinstance(obligation_witness_manifest, EcologicalRelationObligationWitnessManifestV1)
            or obligation_witness_manifest.validate()
            or obligation_witness_manifest.validate_r01_coverage()
        ))
        or not isinstance(obligation_specs, tuple)
        or not obligation_specs
        or obligation_specs != tuple(sorted(
            obligation_specs, key=lambda item: item.node_ref,
        ))
        or len(obligation_specs) > 128
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_INPUT_INVALID")

    scope_issues = scope_snapshot.validate()
    rule_issues = rule_snapshot.validate()
    if scope_issues or rule_issues:
        raise ValueError(
            "ECOLOGICAL_RELATION_ROOT_V3_SNAPSHOT_INVALID|"
            + "|".join(scope_issues + rule_issues)
        )
    if (
        rule_snapshot.tenant_ref != scope_snapshot.tenant_ref
        or dict(scope_snapshot.parameter_digests).get("rule_snapshot")
            != rule_snapshot.snapshot_digest
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_SCOPE_RULE_SNAPSHOT_MISMATCH")

    participants = tuple(sorted(scope_snapshot.identity_target_refs))
    if (
        not participants
        or participant_identity_bindings != tuple(sorted(
            participant_identity_bindings, key=lambda item: item.participant_ref,
        ))
        or tuple(item.participant_ref for item in participant_identity_bindings)
            != participants
        or any(item.validate() for item in participant_identity_bindings)
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_PARTICIPANT_IDENTITY_BINDINGS_INVALID")

    relation_bindings = tuple(
        item for item in scope_snapshot.semantic_domain.bindings
        if item.kind == "RELATION" and item.semantic_ref == relation_ref
    )
    if len(relation_bindings) != 1:
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_SCOPE_RELATION_BINDING_INVALID")

    if any(item.validate() for item in proof_reference_bindings):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_PROOF_REFERENCE_BINDINGS_INVALID")
    proof_refs = tuple(item.proof_ref for item in proof_reference_bindings)
    if proof_refs != tuple(sorted(set(proof_refs))):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_PROOF_REFERENCE_SET_INVALID")

    identity_digest = digest([item.body() for item in participant_identity_bindings])
    participant_digest = digest(list(participants))
    frame_by_binding = []
    for binding in proof_reference_bindings:
        frame = {
            "relation_ref": binding.relation_ref,
            "relation_constraint_basis_digest": binding.relation_constraint_basis_digest,
            "proof_target_assignment_digest": binding.proof_target_assignment_digest,
            "scope_basis_digest": binding.relation_scope_basis_digest,
            "evidence_snapshot_digest": binding.relation_evidence_snapshot_digest,
            "rule_snapshot_digest": binding.relation_rule_snapshot_digest,
            "participant_refs_digest": binding.participant_refs_digest,
            "participant_identity_bindings_digest": binding.participant_identity_bindings_digest,
            "environment_derivation_binding_digest": binding.environment_derivation_binding_digest,
            "environment_source_ref": binding.environment_source_ref,
            "environment_target_refs_digest": binding.environment_target_refs_digest,
            "environment_parameter_boundary_digest": binding.environment_parameter_boundary_digest,
            "relation_constraint_element_refs_digest": binding.relation_constraint_element_refs_digest,
            "relation_constraint_element_bindings_digest": binding.relation_constraint_element_bindings_digest,
            "obligation_witness_manifest_digest": binding.obligation_witness_manifest_digest,
        }
        frame_by_binding.append(frame)
    expected_frame = frame_by_binding[0]
    expected_element_refs = tuple(sorted(
        item.constraint_ref for item in relation_constraint_element_bindings
    ))
    expected_element_refs_digest = digest(list(expected_element_refs))
    expected_element_bindings_digest = digest([
        item.body() for item in relation_constraint_element_bindings
    ])
    required_environment_proof_refs = tuple(sorted({
        item.proof_ref for item in proof_reference_bindings
        if item.source_kind == "LOCAL_PROOF_CERTIFICATE"
    }))
    environment_issues = environment_derivation_binding.validate(
        participant_refs=participants,
        required_proof_refs=required_environment_proof_refs,
    )
    if (
        environment_issues
        or any(frame != expected_frame for frame in frame_by_binding[1:])
        or expected_frame["relation_ref"] != relation_ref
        or expected_frame["scope_basis_digest"] != scope_snapshot.relation_basis_digest
        or expected_frame["rule_snapshot_digest"] != rule_snapshot.snapshot_digest
        or expected_frame["participant_refs_digest"] != participant_digest
        or expected_frame["participant_identity_bindings_digest"] != identity_digest
        or expected_frame["environment_derivation_binding_digest"]
            != environment_derivation_binding.content_digest
        or expected_frame["environment_source_ref"] != environment_derivation_binding.source_ref
        or expected_frame["environment_target_refs_digest"]
            != digest(list(environment_derivation_binding.target_refs))
        or expected_frame["environment_parameter_boundary_digest"]
            != environment_derivation_binding.parameter_boundary_digest
        or expected_frame["relation_constraint_element_refs_digest"]
            != expected_element_refs_digest
        or expected_frame["relation_constraint_element_bindings_digest"]
            != expected_element_bindings_digest
        or (obligation_witness_manifest is None and expected_frame["obligation_witness_manifest_digest"])
        or (obligation_witness_manifest is not None and (
            expected_frame["obligation_witness_manifest_digest"] != obligation_witness_manifest.content_digest
            or obligation_witness_manifest.relation_ref != relation_ref
            or obligation_witness_manifest.relation_kind is not EcologicalRelationKind.ENVIRONMENT_DERIVATION
            or obligation_witness_manifest.scope_basis_digest != scope_snapshot.relation_basis_digest
            or obligation_witness_manifest.evidence_snapshot_digest != expected_frame["evidence_snapshot_digest"]
            or obligation_witness_manifest.rule_snapshot_digest != rule_snapshot.snapshot_digest
            or obligation_witness_manifest.relation_constraint_basis_digest != expected_frame["relation_constraint_basis_digest"]
            or obligation_witness_manifest.parameter_boundary_digest != environment_derivation_binding.parameter_boundary_digest
            or obligation_witness_manifest.source_ref != environment_derivation_binding.source_ref
            or obligation_witness_manifest.participant_refs != participants
            or obligation_witness_manifest.element_refs != expected_element_refs
        ))
    ):
        raise ValueError(
            "ECOLOGICAL_RELATION_ROOT_V3_PROOF_REFERENCE_FRAME_MISMATCH"
            + ("|" + "|".join(environment_issues) if environment_issues else "")
        )

    proof_reference_nodes = build_ecological_proof_reference_nodes_v2(
        proof_reference_bindings=proof_reference_bindings,
        claim_ref=claim_ref,
    )

    rules_by_key = {
        (rule_ref_for_record(item), item.version): item
        for item in rule_snapshot.rules
    }
    receipts_by_key = {
        (item.rule_id, item.rule_version): item
        for item in rule_snapshot.publication_receipts
    }

    def resolve_published_expression(rule_ref: str, rule_version: str):
        rule = rules_by_key.get((rule_ref, rule_version))
        if rule is None or rule.status is not RuleStatus.ACTIVE:
            raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_RULE_NOT_ACTIVE|" + rule_ref)
        receipt = receipts_by_key.get((rule.rule_id, rule.version))
        if (
            receipt is None or receipt.action != "PUBLISH"
            or receipt.rule_digest != rule_record_digest(rule)
        ):
            raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_RULE_NOT_PUBLISHED|" + rule_ref)
        try:
            expression = expression_provider.resolve(rule.formal_expression_ref)
        except Exception as exc:
            raise ValueError(
                "ECOLOGICAL_RELATION_ROOT_V3_EXPRESSION_UNRESOLVED|" + rule_ref
            ) from exc
        if (
            not isinstance(expression, FiniteRuleExpressionV3)
            or finite_rule_v3_digest(expression) != rule.formal_expression_hash
        ):
            raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_EXPRESSION_HASH_MISMATCH|" + rule_ref)
        return rule, expression

    obligation_nodes = []
    seen_node_refs = set()
    seen_kinds = set()
    seen_witness_subjects = set()
    non_witness_node_counts = {}
    witness_roles = {
        "PARTICIPANT_IDENTITY_INDEPENDENCE": "R01_PARTICIPANT_IDENTITY_INDEPENDENCE",
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": "R01_RSN_ELEMENT_ESTABLISHMENT",
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": "R01_RSN_ELEMENT_ESTABLISHMENT",
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": "R01_RSN_ELEMENT_DENIAL_COLLAPSE",
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": "R01_RSN_ELEMENT_NON_SUBSTITUTION",
        "SOURCE_CORE_PRESERVED": "R01_SOURCE_CORE_PRESERVATION",
        "SOURCE_NON_ALIENATION": "R01_SOURCE_NON_ALIENATION",
        "TARGETS_INDEPENDENT": "R01_TARGET_IDENTITY_INDEPENDENCE",
    }
    binding_by_ref = {item.proof_ref: item for item in proof_reference_bindings}
    for spec in obligation_specs:
        if (
            not isinstance(spec, EcologicalRelationObligationNodeSpecV1)
            or spec.validate()
            or spec.node_ref in seen_node_refs
            or not set(spec.proof_refs).issubset(set(proof_refs))
        ):
            raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_OBLIGATION_SPEC_INVALID")
        seen_node_refs.add(spec.node_ref)
        seen_kinds.add(spec.obligation_kind)
        if obligation_witness_manifest is None:
            if spec.witness_source_proof_ref:
                raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_UNEXPECTED_WITNESS_SOURCE")
        else:
            required_role = witness_roles.get(spec.obligation_kind)
            if required_role is None:
                non_witness_node_counts[spec.obligation_kind] = non_witness_node_counts.get(spec.obligation_kind, 0) + 1
                if spec.witness_source_proof_ref:
                    raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_UNEXPECTED_WITNESS_SOURCE")
            else:
                witness_binding = binding_by_ref.get(spec.witness_source_proof_ref)
                if (
                    witness_binding is None
                    or witness_binding.semantic_role != required_role
                    or not witness_binding.subject_ref
                    or (spec.obligation_kind, witness_binding.subject_ref) not in {
                        (entry.obligation_kind, entry.subject_ref)
                        for entry in obligation_witness_manifest.entries
                    }
                    or (spec.obligation_kind, witness_binding.subject_ref) in seen_witness_subjects
                ):
                    raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_WITNESS_SOURCE_ROLE_SUBJECT_INVALID")
                seen_witness_subjects.add((spec.obligation_kind, witness_binding.subject_ref))
        rule, expression = resolve_published_expression(
            spec.rule_ref, spec.rule_version,
        )
        canonical_expression = build_ecological_relation_obligation_expression_v3(
            obligation_kind=spec.obligation_kind,
            witness_assignment={},
            frame_from_first_input=True,
            include_witness_manifest=obligation_witness_manifest is not None,
            witness_subject_from_first_input=bool(spec.witness_source_proof_ref),
        )
        if finite_rule_v3_digest(expression) != finite_rule_v3_digest(canonical_expression):
            raise ValueError(
                "ECOLOGICAL_RELATION_ROOT_V3_OBLIGATION_EXPRESSION_NOT_FRAME_GENERIC|"
                + spec.obligation_kind
            )
        obligation_nodes.append(build_ecological_relation_obligation_node_v2(
            node_ref=spec.node_ref,
            rule_ref=spec.rule_ref,
            rule_version=spec.rule_version,
            rule_digest=rule_record_digest(rule),
            claim_ref=claim_ref,
            expression=expression,
            proof_refs=spec.proof_refs,
            proof_reference_bindings=proof_reference_bindings,
            proof_reference_nodes=proof_reference_nodes,
            witness_source_proof_ref=spec.witness_source_proof_ref,
        ))
    if tuple(sorted(seen_kinds)) != tuple(sorted(expected_kinds)):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_CANONICAL_OBLIGATION_SET_INCOMPLETE")
    if obligation_witness_manifest is not None and any(
        non_witness_node_counts.get(kind, 0) != 1
        for kind in set(expected_kinds) - set(witness_roles)
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_NON_WITNESS_OBLIGATION_NODE_DUPLICATE")
    obligation_nodes = tuple(sorted(obligation_nodes, key=lambda item: item.node_ref))

    obligation_bindings = derive_ecological_proof_obligation_bindings_v2(
        obligation_nodes=obligation_nodes,
        proof_reference_bindings=proof_reference_bindings,
        proof_reference_nodes=proof_reference_nodes,
        expected_obligation_kinds=expected_kinds,
        identity_proof_refs_separate=True,
    )
    required_proof_refs = tuple(sorted({
        proof_ref for item in obligation_bindings
        for proof_ref in item.required_proof_refs
    }))
    role_issues = validate_r01_role_subject_bindings(
        proof_reference_bindings=proof_reference_bindings,
        obligation_bindings=obligation_bindings,
        element_bindings=relation_constraint_element_bindings,
        environment_derivation_binding=environment_derivation_binding,
        required_proof_refs=required_proof_refs,
        relation_ref=relation_ref,
        scope_id=scope_snapshot.scope_id,
        participant_refs=participants,
    )
    if role_issues:
        raise ValueError(
            "ECOLOGICAL_RELATION_ROOT_V3_ROLE_SUBJECT_COVERAGE_INVALID|"
            + "|".join(role_issues)
        )
    if obligation_witness_manifest is not None:
        manifest_pairs = {
            (entry.obligation_kind, entry.subject_ref)
            for entry in obligation_witness_manifest.entries
        }
        if seen_witness_subjects != manifest_pairs:
            raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_WITNESS_COVERAGE_INCOMPLETE")
    root_rule, root_expression = resolve_published_expression(
        root_rule_ref, root_rule_version,
    )
    canonical_root_expression = build_ecological_relation_root_expression_v3(
        include_witness_manifest=obligation_witness_manifest is not None,
    )
    if finite_rule_v3_digest(root_expression) != finite_rule_v3_digest(canonical_root_expression):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V3_ROOT_EXPRESSION_NOT_CANONICAL")
    root_node = build_ecological_relation_root_node_v3(
        node_ref=root_node_ref,
        rule_ref=root_rule_ref,
        rule_version=root_rule_version,
        rule_digest=rule_record_digest(root_rule),
        claim_ref=claim_ref,
        expression=root_expression,
        obligation_nodes=obligation_nodes,
        include_witness_manifest=obligation_witness_manifest is not None,
    )
    certificate = build_ecological_relation_root_certificate_v2(
        proof_ref=proof_ref,
        relation_ref=relation_ref,
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        scope_snapshot=scope_snapshot,
        claim_ref=claim_ref,
        rule_snapshot=rule_snapshot,
        proof_reference_bindings=proof_reference_bindings,
        participant_identity_bindings=participant_identity_bindings,
        proof_reference_nodes=proof_reference_nodes,
        expected_obligation_kinds=expected_kinds,
        obligation_bindings=obligation_bindings,
        obligation_nodes=obligation_nodes,
        root_node=root_node,
        created_at=created_at,
        identity_proof_refs_separate=True,
    )
    return EcologicalRelationRootCertificateBuildV3(
        certificate=certificate,
        proof_reference_nodes=proof_reference_nodes,
        obligation_nodes=obligation_nodes,
        obligation_bindings=obligation_bindings,
        root_node=root_node,
    )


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


_SCHEMA9_ROOT_FRAME_ASSIGNMENT_FIELDS = (
    "relation_ref",
    "relation_constraint_basis_digest",
    "proof_target_assignment_digest",
    "scope_basis_digest",
    "evidence_snapshot_digest",
    "rule_snapshot_digest",
    "participant_refs_digest",
    "participant_identity_bindings_digest",
    "relation_constraint_element_refs_digest",
    "relation_constraint_element_bindings_digest",
    "relation_semantic_binding_digest",
    "obligation_witness_manifest_digest",
)


def build_ecological_relation_root_expression_v4(
    *,
    relation_kind: EcologicalRelationKind,
    expected_obligation_kinds: tuple[str, ...],
):
    """Build the shared schema/9 root expression for the active relation contract.

    This generalizes the existing finite-rule root composition; it is not a
    second checker or relation-specific proof engine. The active relation
    contract supplies its exact finite obligation set.
    """
    from .finite_rule_v2 import (
        FiniteRuleExpressionV3, FiniteRuleInputSlotV3,
        FiniteRuleOutputBindingV3, validate_finite_rule_v3,
    )

    if (
        not isinstance(relation_kind, EcologicalRelationKind)
        or relation_kind is EcologicalRelationKind.ENVIRONMENT_DERIVATION
        or not relation_kind.is_same_rank_relation
        or not isinstance(expected_obligation_kinds, tuple)
        or not expected_obligation_kinds
        or any(not _ref(item) for item in expected_obligation_kinds)
        or expected_obligation_kinds != tuple(sorted(set(expected_obligation_kinds)))
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V4_INPUT_INVALID")
    effects = tuple(sorted(
        "ECOLOGICAL_OBLIGATION:" + kind + ":PROVEN"
        for kind in expected_obligation_kinds
    ))
    structures = tuple(sorted(
        "structure:ecological-obligation:" + kind.lower()
        for kind in expected_obligation_kinds
    ))
    slots = tuple(
        FiniteRuleInputSlotV3(
            slot_ref="slot:ecological-relation-root-v4:" + f"{index:03d}",
            required_effects=effects,
            required_structure_refs=structures,
            optional=True,
        )
        for index in range(128)
    )
    first_slot = slots[0].slot_ref
    outputs = [
        FiniteRuleOutputBindingV3(
            "condition_gate", "boolean", {"op": "const", "value": True},
        ),
        FiniteRuleOutputBindingV3(
            "member_proof_refs", "string_list",
            {"op": "union", "path": "assignment.member_proof_refs"},
        ),
        FiniteRuleOutputBindingV3(
            "member_proof_refs_digest", "string",
            {"op": "digest", "source": {"op": "union", "path": "assignment.member_proof_refs"}},
        ),
    ]
    outputs.extend(
        FiniteRuleOutputBindingV3(
            field, "string",
            {"op": "input", "slot_ref": first_slot, "path": "assignment." + field},
        )
        for field in _SCHEMA9_ROOT_FRAME_ASSIGNMENT_FIELDS
    )
    expression = FiniteRuleExpressionV3(
        schema_version="finite-rule/3",
        input_slots=slots,
        domains=(("condition_gate", (True,)),),
        structure_ref_binding={"op": "const", "value": "structure:ecological-relation"},
        output_bindings=tuple(sorted(outputs, key=lambda item: item.field)),
        condition={"op": "eq", "field": "condition_gate", "value": True},
        effect="ECOLOGICAL_RELATION:" + relation_kind.value + ":PROVEN",
    )
    issues = validate_finite_rule_v3(expression, max_input_slots=128)
    if issues:
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V4_RULE_INVALID|" + "|".join(issues))
    return expression


def build_ecological_relation_root_node_v4(
    *,
    node_ref: str,
    rule_ref: str,
    rule_version: str,
    rule_digest: str,
    claim_ref: str,
    relation_kind: EcologicalRelationKind,
    expected_obligation_kinds: tuple[str, ...],
    expression,
    obligation_nodes: tuple[ProofCertificateNodeV2, ...],
) -> ProofCertificateNodeV2:
    """Compose the active relation's exact schema/9 obligation set into one root."""
    from .finite_rule_v2 import (
        FiniteRuleExpressionV3, evaluate_finite_rule_v3, finite_rule_v3_digest,
    )

    canonical = build_ecological_relation_root_expression_v4(
        relation_kind=relation_kind,
        expected_obligation_kinds=expected_obligation_kinds,
    )
    if (
        not _ref(node_ref) or not node_ref.startswith("proof-node:")
        or not _ref(rule_ref) or not rule_ref.startswith("rule:")
        or not _ref(rule_version) or not _sha(rule_digest)
        or not _ref(claim_ref) or not claim_ref.startswith("claim:")
        or not isinstance(expression, FiniteRuleExpressionV3)
        or finite_rule_v3_digest(expression) != finite_rule_v3_digest(canonical)
        or not isinstance(obligation_nodes, tuple)
        or len(obligation_nodes) < len(expected_obligation_kinds)
        or len(obligation_nodes) > 128
        or any(not isinstance(item, ProofCertificateNodeV2) or item.validate() for item in obligation_nodes)
        or tuple(item.node_ref for item in obligation_nodes)
            != tuple(sorted({item.node_ref for item in obligation_nodes}))
        or any(item.claim_ref != claim_ref or item.node_kind != "FINITE_RULE" for item in obligation_nodes)
    ):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V4_NODE_INPUT_INVALID")

    frame = None
    seen_kinds = set()
    for node in obligation_nodes:
        output = node.output_structure
        assignment = output.get("assignment") if isinstance(output, Mapping) else None
        effect = output.get("effect") if isinstance(output, Mapping) else None
        prefix, suffix = "ECOLOGICAL_OBLIGATION:", ":PROVEN"
        if (
            not isinstance(effect, str) or not effect.startswith(prefix) or not effect.endswith(suffix)
            or not isinstance(assignment, Mapping)
        ):
            raise ValueError("ECOLOGICAL_RELATION_ROOT_V4_OBLIGATION_EFFECT_INVALID")
        kind = effect[len(prefix):-len(suffix)]
        if (
            kind not in expected_obligation_kinds
            or output.get("structure_ref") != "structure:ecological-obligation:" + kind.lower()
            or assignment.get("obligation_kind") != kind
            or any(field not in assignment for field in _SCHEMA9_ROOT_FRAME_ASSIGNMENT_FIELDS)
            or not _sha(assignment.get("relation_semantic_binding_digest"))
            or not _sha(assignment.get("obligation_witness_manifest_digest"))
            or not _sha(assignment.get("relation_constraint_element_refs_digest"))
            or not _sha(assignment.get("relation_constraint_element_bindings_digest"))
            or not isinstance(assignment.get("member_proof_refs"), (tuple, list))
            or list(assignment.get("member_proof_refs", ()))
                != sorted(set(assignment.get("member_proof_refs", ())))
            or assignment.get("member_proof_refs_digest")
                != digest(list(assignment.get("member_proof_refs", ())))
            or any(not _ref(ref) or not ref.startswith("proof:") for ref in assignment.get("member_proof_refs", ()))
        ):
            raise ValueError("ECOLOGICAL_RELATION_ROOT_V4_OBLIGATION_FRAME_INVALID")
        current = {field: assignment[field] for field in _SCHEMA9_ROOT_FRAME_ASSIGNMENT_FIELDS}
        if frame is None:
            frame = current
        elif current != frame:
            raise ValueError("ECOLOGICAL_RELATION_ROOT_V4_FRAME_DISAGREEMENT")
        seen_kinds.add(kind)
    if tuple(sorted(seen_kinds)) != expected_obligation_kinds:
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V4_OBLIGATION_COVERAGE_MISMATCH")

    inputs = {
        expression.input_slots[index].slot_ref: node.output_structure
        for index, node in enumerate(obligation_nodes)
    }
    evaluation = evaluate_finite_rule_v3(expression, inputs, max_input_slots=128)
    if evaluation.status.value != "PASS" or not isinstance(evaluation.output, Mapping):
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V4_RULE_EVALUATION_FAILED|" + "|".join(evaluation.errors))
    node = ProofCertificateNodeV2(
        node_ref=node_ref,
        rule_ref=rule_ref,
        rule_version=rule_version,
        rule_digest=rule_digest,
        input_node_refs=tuple(item.node_ref for item in obligation_nodes),
        input_slot_refs=tuple(sorted(inputs)),
        claim_ref=claim_ref,
        evidence_refs=(),
        assumption_refs=(),
        output_structure=evaluation.output,
        output_digest=evaluation.output_digest,
    )
    issues = node.validate()
    if issues:
        raise ValueError("ECOLOGICAL_RELATION_ROOT_V4_NODE_BUILD_FAILED|" + "|".join(issues))
    return node
