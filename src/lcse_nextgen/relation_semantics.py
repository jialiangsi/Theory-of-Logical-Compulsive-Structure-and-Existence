"""Versioned typed relation contract registry.

This is a schema/typing layer, not a claim that domain relation semantics
have been fully formalized. Unknown relation kinds remain unresolved.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any, Mapping

from .eag_ps import digest


RELATION_CONTRACT_VERSION = "LCSE-RELATION-CONTRACT/0.1.0"


class RelationKind(str, Enum):
    COMPOSITION = "COMPOSITION"
    SUBORDINATION = "SUBORDINATION"
    DEPENDENCY = "DEPENDENCY"
    CONSTRAINT = "CONSTRAINT"
    MUTUAL_EXCLUSION = "MUTUAL_EXCLUSION"
    EQUIVALENCE = "EQUIVALENCE"
    SUBSTITUTION = "SUBSTITUTION"
    MAPPING = "MAPPING"
    COOPERATION = "COOPERATION"
    COMPETITION = "COMPETITION"
    CAUSALITY = "CAUSALITY"
    TEMPORAL = "TEMPORAL"
    SPATIAL = "SPATIAL"


class RelationResolution(str, Enum):
    RESOLVED_SCHEMA_ONLY = "RESOLVED_SCHEMA_ONLY"
    UNKNOWN_KIND = "UNKNOWN_KIND"
    INVALID_SIGNATURE = "INVALID_SIGNATURE"
    SCOPE_MISMATCH = "SCOPE_MISMATCH"


class EcologicalRelationKind(str, Enum):
    ENVIRONMENT_DERIVATION = "ENVIRONMENT_DERIVATION"
    ENVIRONMENT_EVOLUTION = "ENVIRONMENT_EVOLUTION"
    NECESSARY_CAUSAL_POSITION_GENERATION = "NECESSARY_CAUSAL_POSITION_GENERATION"
    SET = "SET"
    BOUNDARY_EXCLUSION = "BOUNDARY_EXCLUSION"
    BINARY_OPPOSITION = "BINARY_OPPOSITION"
    CORRESPONDENCE_MAPPING = "CORRESPONDENCE_MAPPING"
    ISOMORPHISM = "ISOMORPHISM"
    INTERACTION = "INTERACTION"
    SYMBIOSIS = "SYMBIOSIS"
    FAMILY_STRUCTURE = "FAMILY_STRUCTURE"
    PARASITISM_CONTROL = "PARASITISM_CONTROL"
    RECURSIVE_SELF_FEEDBACK = "RECURSIVE_SELF_FEEDBACK"
    LOGICAL_ABSOLUTE_DOMAIN = "LOGICAL_ABSOLUTE_DOMAIN"

    @property
    def global_id(self) -> int:
        """Stable source-taxonomy identifier; #14 is the separate rank boundary."""
        return _ECOLOGICAL_RELATION_GLOBAL_IDS[self]

    @property
    def odc05_work_unit_id(self) -> str | None:
        """ODC-05 maps #1-4 and #7-13; #5/#6 are already bounded, #14 is separate."""
        return _ODC05_RELATION_WORK_UNITS.get(self)

    @property
    def is_same_rank_relation(self) -> bool:
        return self is not self.LOGICAL_ABSOLUTE_DOMAIN


_COMMON_ECOLOGICAL_RELATION_PROOF_OBLIGATIONS = (
    "PARTICIPANT_P_ID_VALID",
    "PARTICIPANT_IDENTITY_INDEPENDENCE",
    "R_SN_DERIVED_FROM_PARTICIPANT_P_ID",
    "SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING",
    "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
    "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
    "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
)

_RELATION_SPECIFIC_PROOF_OBLIGATIONS = {
    EcologicalRelationKind.ENVIRONMENT_DERIVATION: (
        "ENVIRONMENT_PARAMETER_ANCHORED",
        "SOURCE_CORE_PRESERVED",
        "SOURCE_NON_ALIENATION",
        "TARGETS_INDEPENDENT",
        "TARGET_DENIAL_COLLAPSES_SOURCE_CORE",
    ),
    EcologicalRelationKind.ENVIRONMENT_EVOLUTION: (
        "ENVIRONMENT_PARAMETER_ANCHORED",
        "SOURCE_CORE_BREAKAGE",
        "SOURCE_CATEGORICAL_ALIENATION",
        "TARGET_IDENTITY_NONINHERITANCE",
        "TRANSITION_NECESSITY",
        "TRANSITION_ORDERED",
        "EVOLUTION_DENIAL_COLLAPSES_SOURCE_AND_TARGET_IDENTITY",
    ),
    EcologicalRelationKind.NECESSARY_CAUSAL_POSITION_GENERATION: (
        "NO_EXTERNAL_ENVIRONMENT",
        "SOURCE_PRECEDES_TARGET",
        "TARGET_DEPENDS_ON_SOURCE",
        "TARGET_CANNOT_PRECEDE_SOURCE",
        "SOURCE_UNIQUELY_GENERATES_TARGET",
        "TARGET_EMPIRICAL_FAILURE_DOES_NOT_FALSIFY_SOURCE",
    ),
    EcologicalRelationKind.SYMBIOSIS: (
        "BIDIRECTIONAL_NECESSITY",
        "SYNCHRONOUS_GENERATION",
        "SYNCHRONOUS_FAILURE",
        "SAME_LOGIC_LAYER",
        "SAME_GOAL",
        "SAME_BOUNDARY",
    ),
}


def ecological_relation_proof_obligation_kinds(
    kind: EcologicalRelationKind,
) -> tuple[str, ...]:
    """Return the canonical typed obligation set for supported relation preconditions.

    This is a normative schema helper, not evidence that a relation's semantic
    checker is complete or that its availability gate may be enabled.
    """
    if not isinstance(kind, EcologicalRelationKind):
        return ()
    specific = _RELATION_SPECIFIC_PROOF_OBLIGATIONS.get(kind)
    if specific is None:
        return ()
    return _COMMON_ECOLOGICAL_RELATION_PROOF_OBLIGATIONS + specific



# Stable global source IDs and the ODC-05 work-unit crosswalk.
# Global #5/#6 are retained in the taxonomy but are not R01-R11 work units;
# global #14 is the independent-rank LOGICAL_ABSOLUTE_DOMAIN boundary.
_ECOLOGICAL_RELATION_GLOBAL_IDS = {
    EcologicalRelationKind.ENVIRONMENT_DERIVATION: 1,
    EcologicalRelationKind.ENVIRONMENT_EVOLUTION: 2,
    EcologicalRelationKind.NECESSARY_CAUSAL_POSITION_GENERATION: 3,
    EcologicalRelationKind.SET: 4,
    EcologicalRelationKind.BOUNDARY_EXCLUSION: 5,
    EcologicalRelationKind.BINARY_OPPOSITION: 6,
    EcologicalRelationKind.CORRESPONDENCE_MAPPING: 7,
    EcologicalRelationKind.ISOMORPHISM: 8,
    EcologicalRelationKind.INTERACTION: 9,
    EcologicalRelationKind.SYMBIOSIS: 10,
    EcologicalRelationKind.FAMILY_STRUCTURE: 11,
    EcologicalRelationKind.PARASITISM_CONTROL: 12,
    EcologicalRelationKind.RECURSIVE_SELF_FEEDBACK: 13,
    EcologicalRelationKind.LOGICAL_ABSOLUTE_DOMAIN: 14,
}
_ODC05_RELATION_WORK_UNITS = {
    EcologicalRelationKind.ENVIRONMENT_DERIVATION: "R01",
    EcologicalRelationKind.ENVIRONMENT_EVOLUTION: "R02",
    EcologicalRelationKind.NECESSARY_CAUSAL_POSITION_GENERATION: "R03",
    EcologicalRelationKind.SET: "R04",
    EcologicalRelationKind.CORRESPONDENCE_MAPPING: "R05",
    EcologicalRelationKind.ISOMORPHISM: "R06",
    EcologicalRelationKind.INTERACTION: "R07",
    EcologicalRelationKind.SYMBIOSIS: "R08",
    EcologicalRelationKind.FAMILY_STRUCTURE: "R09",
    EcologicalRelationKind.PARASITISM_CONTROL: "R10",
    EcologicalRelationKind.RECURSIVE_SELF_FEEDBACK: "R11",
}
if (
    set(_ECOLOGICAL_RELATION_GLOBAL_IDS) != set(EcologicalRelationKind)
    or len(set(_ECOLOGICAL_RELATION_GLOBAL_IDS.values())) != len(EcologicalRelationKind)
):
    raise RuntimeError("ECOLOGICAL_RELATION_GLOBAL_ID_CATALOG_INVALID")


class EcologicalRelationAvailability(str, Enum):
    FORMALIZED = "FORMALIZED"
    DECLARED_NOT_FORMALIZED = "DECLARED_NOT_FORMALIZED"
    RESERVED_NON_OPERATIONAL = "RESERVED_NON_OPERATIONAL"


class BoundaryExclusionPreconditionStatus(str, Enum):
    PRECONDITIONS_READY_FOR_PROOF_CHECK = "PRECONDITIONS_READY_FOR_PROOF_CHECK"
    UNRESOLVED = "UNRESOLVED"
    INVALID = "INVALID"


@dataclass(frozen=True)
class BoundaryExclusionPreconditionResult:
    status: BoundaryExclusionPreconditionStatus
    category_refs: tuple[str, ...]
    proof_refs: tuple[str, ...]
    issues: tuple[str, ...]


def resolve_boundary_exclusion_preconditions(
    *,
    category_refs: tuple[str, ...],
    boundary_exclusion_proof_ref: str,
) -> BoundaryExclusionPreconditionResult:
    """Shape-gate the broader exclusion relation without assuming a closed universe."""
    issues: list[str] = []
    if not isinstance(category_refs, tuple) or (
        len(category_refs) < 2
        or any(not isinstance(ref, str) or not ref.strip() for ref in category_refs)
        or category_refs != tuple(sorted(set(category_refs)))
    ):
        issues.append("BOUNDARY_EXCLUSION_REQUIRES_TWO_OR_MORE_CANONICAL_CATEGORIES")
    if not isinstance(boundary_exclusion_proof_ref, str) or not boundary_exclusion_proof_ref.strip():
        issues.append("BOUNDARY_EXCLUSION_PROOF_REFERENCE_REQUIRED")
    if "BOUNDARY_EXCLUSION_REQUIRES_TWO_OR_MORE_CANONICAL_CATEGORIES" in issues:
        status = BoundaryExclusionPreconditionStatus.INVALID
    elif issues:
        status = BoundaryExclusionPreconditionStatus.UNRESOLVED
    else:
        status = BoundaryExclusionPreconditionStatus.PRECONDITIONS_READY_FOR_PROOF_CHECK
    return BoundaryExclusionPreconditionResult(
        status,
        category_refs if isinstance(category_refs, tuple) else (),
        (boundary_exclusion_proof_ref,) if isinstance(boundary_exclusion_proof_ref, str)
            and boundary_exclusion_proof_ref.strip() else (),
        tuple(sorted(set(issues))),
    )


class BinaryOppositionPreconditionStatus(str, Enum):
    PRECONDITIONS_READY_FOR_PROOF_CHECK = "PRECONDITIONS_READY_FOR_PROOF_CHECK"
    UNRESOLVED = "UNRESOLVED"
    INVALID = "INVALID"


@dataclass(frozen=True)
class BinaryOppositionPreconditionResult:
    status: BinaryOppositionPreconditionStatus
    object_domain_snapshot_digest: str
    closure_basis_digest: str
    category_refs: tuple[str, ...]
    required_proof_refs: tuple[str, ...]
    issues: tuple[str, ...]


def resolve_binary_opposition_preconditions(
    object_domain: object,
    *,
    category_refs: tuple[str, ...],
    exhaustive_partition_proof_ref: str,
    mutual_exclusion_proof_ref: str,
) -> BinaryOppositionPreconditionResult:
    """Shape-gate binary opposition; never treats a finite list as a closed universe.

    A READY result only means the exact proof inputs are present. The closure,
    exhaustive partition and mutual-exclusion certificates still require
    independent replay before the relation can become admissible.
    """
    from .open_domain_scope import ObjectDomainClosureStatus, ObjectDomainSnapshot

    issues: list[str] = []
    if not isinstance(object_domain, ObjectDomainSnapshot):
        return BinaryOppositionPreconditionResult(
            BinaryOppositionPreconditionStatus.INVALID, "", "", (), (),
            ("BINARY_OPPOSITION_OBJECT_DOMAIN_INVALID",),
        )
    issues.extend(object_domain.validate())
    if object_domain.closure_status is not ObjectDomainClosureStatus.CLOSED_PROVEN:
        issues.append("BINARY_OPPOSITION_CLOSED_UNIVERSE_UNPROVEN")
    if not isinstance(category_refs, tuple) or (
        len(category_refs) != 2
        or any(not isinstance(ref, str) or not ref.strip() for ref in category_refs)
        or category_refs != tuple(sorted(set(category_refs)))
    ):
        issues.append("BINARY_OPPOSITION_REQUIRES_EXACTLY_TWO_CANONICAL_CATEGORIES")
    required_proofs = (object_domain.closure_certificate_ref,
        exhaustive_partition_proof_ref, mutual_exclusion_proof_ref)
    if any(not isinstance(ref, str) or not ref.strip() for ref in required_proofs):
        issues.append("BINARY_OPPOSITION_PROOF_REFERENCES_REQUIRED")
    invalid_domain = any(
        issue.startswith("OBJECT_DOMAIN_") for issue in issues
    )
    if invalid_domain or "BINARY_OPPOSITION_REQUIRES_EXACTLY_TWO_CANONICAL_CATEGORIES" in issues:
        status = BinaryOppositionPreconditionStatus.INVALID
    elif issues:
        status = BinaryOppositionPreconditionStatus.UNRESOLVED
    else:
        status = BinaryOppositionPreconditionStatus.PRECONDITIONS_READY_FOR_PROOF_CHECK
    return BinaryOppositionPreconditionResult(
        status,
        object_domain.snapshot_digest,
        object_domain.closure_basis_digest,
        category_refs if isinstance(category_refs, tuple) else (),
        tuple(sorted(set(ref for ref in required_proofs if isinstance(ref, str) and ref.strip()))),
        tuple(sorted(set(issues))),
    )


class EcologicalRelationPreconditionStatus(str, Enum):
    READY_FOR_PROOF_CHECK = "READY_FOR_PROOF_CHECK"
    UNRESOLVED = "UNRESOLVED"
    INVALID = "INVALID"
    RESERVED_NON_OPERATIONAL = "RESERVED_NON_OPERATIONAL"


@dataclass(frozen=True)
class EcologicalRelationConstraintElementProofInput:
    constraint_ref: str
    constraint_proof_ref: str
    minimality_proof_ref: str
    non_substitution_proof_ref: str

    def validate(self) -> tuple[str, ...]:
        issues = []
        values = (
            self.constraint_ref, self.constraint_proof_ref,
            self.minimality_proof_ref, self.non_substitution_proof_ref,
        )
        if any(not isinstance(value, str) or not value.strip() for value in values):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDING_INVALID")
        proof_refs = values[1:]
        if any(not ref.startswith("proof:") for ref in proof_refs if isinstance(ref, str)):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_PROOF_REF_INVALID")
        if (
            all(isinstance(ref, str) for ref in proof_refs)
            and len(set(proof_refs)) != len(proof_refs)
        ):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_PROOF_REF_DUPLICATE")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalRelationConstraintElementProofInputV2:
    """A versioned R(S_n) element contract with boundary and A10-3 denial binding.

    The three source proof refs are not accepted as opaque labels: the enclosing
    schema/6 relation artifact must bind each source certificate to this exact
    element, its role, and the frozen counterfactual frame.
    """

    relation_ref: str
    constraint_ref: str
    constraint_rule_ref: str
    constraint_rule_version: str
    constraint_rule_digest: str
    participant_projection_digests: tuple[tuple[str, str], ...]
    source_boundary_bindings: tuple[tuple[str, str], ...]
    source_boundary_digest: str
    inter_structure_boundary_digest: str
    constraint_body_digest: str
    constraint_proof_ref: str
    minimality_proof_ref: str
    non_substitution_proof_ref: str
    candidate_language_digest: str
    counterfactual_scope_digest: str
    counterfactual_evidence_snapshot_digest: str
    counterfactual_object_domain_digest: str
    counterfactual_relation_constraint_basis_digest: str
    remaining_element_refs: tuple[str, ...]
    counterfactual_relation_basis_digest: str
    ca_participant_refs: tuple[str, ...]
    p_id_denial_proof_refs: tuple[str, ...]
    denial_witness_digest: str
    substitute_candidate_refs: tuple[str, ...]
    candidate_coverage_digest: str
    non_substitution_witness_digest: str
    schema_version: str = "lcse-rsn-element-proof-input/2"
    p_id_denial_subject_bindings: tuple[tuple[str, str], ...] = ()

    @classmethod
    def create(
        cls,
        *,
        relation_ref: str,
        constraint_ref: str,
        constraint_rule_ref: str,
        constraint_rule_version: str,
        constraint_rule_digest: str,
        participant_projection_digests: tuple[tuple[str, str], ...],
        source_boundary_bindings: tuple[tuple[str, str], ...],
        constraint_proof_ref: str,
        minimality_proof_ref: str,
        non_substitution_proof_ref: str,
        candidate_language_digest: str,
        counterfactual_scope_digest: str,
        counterfactual_evidence_snapshot_digest: str,
        counterfactual_object_domain_digest: str,
        counterfactual_relation_constraint_basis_digest: str,
        remaining_element_refs: tuple[str, ...],
        ca_participant_refs: tuple[str, ...],
        p_id_denial_proof_refs: tuple[str, ...],
        substitute_candidate_refs: tuple[str, ...],
        p_id_denial_subject_bindings: tuple[tuple[str, str], ...] = (),
    ) -> "EcologicalRelationConstraintElementProofInputV2":
        projections = tuple(sorted(participant_projection_digests))
        boundaries = tuple(sorted(source_boundary_bindings))
        ca_refs = tuple(sorted(set(ca_participant_refs)))
        denial_refs = tuple(sorted(set(p_id_denial_proof_refs)))
        subject_bindings = tuple(sorted(p_id_denial_subject_bindings))
        substitute_refs = tuple(sorted(set(substitute_candidate_refs)))
        remaining_refs = tuple(sorted(set(remaining_element_refs)))
        schema_version = (
            "lcse-rsn-element-proof-input/3"
            if subject_bindings else "lcse-rsn-element-proof-input/2"
        )
        counterfactual_relation_basis_digest = digest({
            "schema": "lcse-rsn-counterfactual-relation-basis/1",
            "relation_ref": relation_ref,
            "denied_constraint_ref": constraint_ref,
            "remaining_element_refs": remaining_refs,
            "counterfactual_relation_constraint_basis_digest": counterfactual_relation_constraint_basis_digest,
            "counterfactual_scope_digest": counterfactual_scope_digest,
            "counterfactual_evidence_snapshot_digest": counterfactual_evidence_snapshot_digest,
        })
        source_boundary_digest = digest({
            "schema": "lcse-rsn-source-boundary/1",
            "relation_ref": relation_ref,
            "participant_projection_digests": projections,
            "source_boundary_bindings": boundaries,
        })
        inter_structure_boundary_digest = digest({
            "schema": "lcse-rsn-inter-structure-boundary/1",
            "relation_ref": relation_ref,
            "participant_projection_digests": projections,
            "source_boundary_digest": source_boundary_digest,
        })
        constraint_body_digest = digest({
            "schema": "lcse-rsn-element-body/1",
            "constraint_ref": constraint_ref,
            "constraint_rule_ref": constraint_rule_ref,
            "constraint_rule_version": constraint_rule_version,
            "constraint_rule_digest": constraint_rule_digest,
            "source_boundary_digest": source_boundary_digest,
            "inter_structure_boundary_digest": inter_structure_boundary_digest,
        })
        denial_witness_digest = digest({
            "schema": "lcse-rsn-element-denial-witness/1",
            "relation_ref": relation_ref,
            "constraint_ref": constraint_ref,
            "counterfactual_scope_digest": counterfactual_scope_digest,
            "counterfactual_evidence_snapshot_digest": counterfactual_evidence_snapshot_digest,
            "counterfactual_object_domain_digest": counterfactual_object_domain_digest,
            "counterfactual_relation_basis_digest": counterfactual_relation_basis_digest,
            "ca_participant_refs": ca_refs,
            "p_id_denial_proof_refs": denial_refs,
            **({
                "p_id_denial_subject_bindings": subject_bindings,
            } if schema_version == "lcse-rsn-element-proof-input/3" else {}),
        })
        candidate_coverage_digest = digest({
            "schema": "lcse-rsn-candidate-coverage/1",
            "candidate_language_digest": candidate_language_digest,
            "source_boundary_digest": source_boundary_digest,
            "inter_structure_boundary_digest": inter_structure_boundary_digest,
            "candidate_refs": tuple(sorted({constraint_ref, *substitute_refs})),
        })
        non_substitution_witness_digest = digest({
            "schema": "lcse-rsn-non-substitution-witness/1",
            "constraint_ref": constraint_ref,
            "candidate_coverage_digest": candidate_coverage_digest,
            "substitute_candidate_refs": substitute_refs,
            "source_boundary_digest": source_boundary_digest,
        })
        return cls(
            relation_ref=relation_ref,
            constraint_ref=constraint_ref,
            constraint_rule_ref=constraint_rule_ref,
            constraint_rule_version=constraint_rule_version,
            constraint_rule_digest=constraint_rule_digest,
            participant_projection_digests=projections,
            source_boundary_bindings=boundaries,
            source_boundary_digest=source_boundary_digest,
            inter_structure_boundary_digest=inter_structure_boundary_digest,
            constraint_body_digest=constraint_body_digest,
            constraint_proof_ref=constraint_proof_ref,
            minimality_proof_ref=minimality_proof_ref,
            non_substitution_proof_ref=non_substitution_proof_ref,
            candidate_language_digest=candidate_language_digest,
            counterfactual_scope_digest=counterfactual_scope_digest,
            counterfactual_evidence_snapshot_digest=counterfactual_evidence_snapshot_digest,
            counterfactual_object_domain_digest=counterfactual_object_domain_digest,
            counterfactual_relation_constraint_basis_digest=counterfactual_relation_constraint_basis_digest,
            remaining_element_refs=remaining_refs,
            counterfactual_relation_basis_digest=counterfactual_relation_basis_digest,
            ca_participant_refs=ca_refs,
            p_id_denial_proof_refs=denial_refs,
            denial_witness_digest=denial_witness_digest,
            substitute_candidate_refs=substitute_refs,
            candidate_coverage_digest=candidate_coverage_digest,
            non_substitution_witness_digest=non_substitution_witness_digest,
            schema_version=schema_version,
            p_id_denial_subject_bindings=subject_bindings,
        )

    @staticmethod
    def _digest_valid(value: object) -> bool:
        return (
            isinstance(value, str) and len(value) == 64
            and all(char in "0123456789abcdef" for char in value)
        )

    def body(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "relation_ref": self.relation_ref,
            "constraint_ref": self.constraint_ref,
            "constraint_rule_ref": self.constraint_rule_ref,
            "constraint_rule_version": self.constraint_rule_version,
            "constraint_rule_digest": self.constraint_rule_digest,
            "participant_projection_digests": [
                [ref, value] for ref, value in self.participant_projection_digests
            ],
            "source_boundary_bindings": [
                [participant_ref, predicate_ref]
                for participant_ref, predicate_ref in self.source_boundary_bindings
            ],
            "source_boundary_digest": self.source_boundary_digest,
            "inter_structure_boundary_digest": self.inter_structure_boundary_digest,
            "constraint_body_digest": self.constraint_body_digest,
            "constraint_proof_ref": self.constraint_proof_ref,
            "minimality_proof_ref": self.minimality_proof_ref,
            "non_substitution_proof_ref": self.non_substitution_proof_ref,
            "candidate_language_digest": self.candidate_language_digest,
            "counterfactual_scope_digest": self.counterfactual_scope_digest,
            "counterfactual_evidence_snapshot_digest": self.counterfactual_evidence_snapshot_digest,
            "counterfactual_object_domain_digest": self.counterfactual_object_domain_digest,
            "counterfactual_relation_constraint_basis_digest": self.counterfactual_relation_constraint_basis_digest,
            "remaining_element_refs": list(self.remaining_element_refs),
            "counterfactual_relation_basis_digest": self.counterfactual_relation_basis_digest,
            "ca_participant_refs": list(self.ca_participant_refs),
            "p_id_denial_proof_refs": list(self.p_id_denial_proof_refs),
            **({
                "p_id_denial_subject_bindings": [
                    [proof_ref, participant_ref]
                    for proof_ref, participant_ref in self.p_id_denial_subject_bindings
                ],
            } if self.schema_version == "lcse-rsn-element-proof-input/3" else {}),
            "denial_witness_digest": self.denial_witness_digest,
            "substitute_candidate_refs": list(self.substitute_candidate_refs),
            "candidate_coverage_digest": self.candidate_coverage_digest,
            "non_substitution_witness_digest": self.non_substitution_witness_digest,
        }

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if self.schema_version not in {
            "lcse-rsn-element-proof-input/2",
            "lcse-rsn-element-proof-input/3",
        }:
            issues.append("ECOLOGICAL_RSN_ELEMENT_SCHEMA_VERSION_INVALID")
        for name, value, prefix in (
            ("RELATION_REF", self.relation_ref, "relation:"),
            ("CONSTRAINT_REF", self.constraint_ref, "constraint:"),
            ("CONSTRAINT_RULE_REF", self.constraint_rule_ref, "rule:"),
            ("CONSTRAINT_PROOF_REF", self.constraint_proof_ref, "proof:"),
            ("MINIMALITY_PROOF_REF", self.minimality_proof_ref, "proof:"),
            ("NON_SUBSTITUTION_PROOF_REF", self.non_substitution_proof_ref, "proof:"),
        ):
            if not isinstance(value, str) or not value.startswith(prefix) or not value.strip():
                issues.append("ECOLOGICAL_RSN_ELEMENT_" + name + "_INVALID")
        if not isinstance(self.constraint_rule_version, str) or not self.constraint_rule_version.strip():
            issues.append("ECOLOGICAL_RSN_ELEMENT_RULE_VERSION_INVALID")
        digest_fields = (
            self.constraint_rule_digest,
            self.source_boundary_digest,
            self.inter_structure_boundary_digest,
            self.constraint_body_digest,
            self.candidate_language_digest,
            self.counterfactual_scope_digest,
            self.counterfactual_evidence_snapshot_digest,
            self.counterfactual_object_domain_digest,
            self.counterfactual_relation_constraint_basis_digest,
            self.counterfactual_relation_basis_digest,
            self.denial_witness_digest,
            self.candidate_coverage_digest,
            self.non_substitution_witness_digest,
        )
        if any(not self._digest_valid(value) for value in digest_fields):
            issues.append("ECOLOGICAL_RSN_ELEMENT_DIGEST_INVALID")

        projection_pairs = self.participant_projection_digests
        boundary_pairs = self.source_boundary_bindings
        if (
            not isinstance(projection_pairs, tuple) or not projection_pairs
            or any(
                not isinstance(item, tuple) or len(item) != 2
                or not isinstance(item[0], str) or not item[0].startswith("object:")
                or not self._digest_valid(item[1])
                for item in projection_pairs
            )
            or projection_pairs != tuple(sorted(set(projection_pairs)))
        ):
            issues.append("ECOLOGICAL_RSN_ELEMENT_PARTICIPANT_PROJECTIONS_INVALID")
        if (
            not isinstance(boundary_pairs, tuple) or not boundary_pairs
            or any(
                not isinstance(item, tuple) or len(item) != 2
                or not isinstance(item[0], str) or not item[0].startswith("object:")
                or not isinstance(item[1], str) or not item[1].startswith("predicate:")
                for item in boundary_pairs
            )
            or boundary_pairs != tuple(sorted(set(boundary_pairs)))
        ):
            issues.append("ECOLOGICAL_RSN_ELEMENT_SOURCE_BOUNDARY_BINDINGS_INVALID")
        if (
            isinstance(projection_pairs, tuple) and isinstance(boundary_pairs, tuple)
            and projection_pairs and boundary_pairs
            and {item[0] for item in projection_pairs}
                != {item[0] for item in boundary_pairs}
        ):
            issues.append("ECOLOGICAL_RSN_ELEMENT_BOUNDARY_PARTICIPANT_COVERAGE_INVALID")

        if (
            not isinstance(self.remaining_element_refs, tuple)
            or self.remaining_element_refs != tuple(sorted(set(self.remaining_element_refs)))
            or any(not isinstance(ref, str) or not ref.startswith("constraint:") for ref in self.remaining_element_refs)
            or self.constraint_ref in self.remaining_element_refs
        ):
            issues.append("ECOLOGICAL_RSN_ELEMENT_COUNTERFACTUAL_REMAINING_SET_INVALID")
        proof_refs = (
            self.constraint_proof_ref,
            self.minimality_proof_ref,
            self.non_substitution_proof_ref,
            *self.p_id_denial_proof_refs,
        )
        if (
            not isinstance(self.p_id_denial_proof_refs, tuple)
            or not self.p_id_denial_proof_refs
            or self.p_id_denial_proof_refs != tuple(sorted(set(self.p_id_denial_proof_refs)))
            or any(not isinstance(ref, str) or not ref.startswith("proof:") for ref in self.p_id_denial_proof_refs)
            or len(set(proof_refs)) != len(proof_refs)
        ):
            issues.append("ECOLOGICAL_RSN_ELEMENT_PROOF_REFS_INVALID")
        if (
            not isinstance(self.ca_participant_refs, tuple)
            or not self.ca_participant_refs
            or self.ca_participant_refs != tuple(sorted(set(self.ca_participant_refs)))
            or any(not isinstance(ref, str) or not ref.startswith("object:") for ref in self.ca_participant_refs)
            or (
                isinstance(projection_pairs, tuple) and projection_pairs
                and not set(self.ca_participant_refs).issubset({ref for ref, _ in projection_pairs})
            )
        ):
            issues.append("ECOLOGICAL_RSN_ELEMENT_CA_PARTICIPANTS_INVALID")
        if (
            not isinstance(self.substitute_candidate_refs, tuple)
            or self.substitute_candidate_refs != tuple(sorted(set(self.substitute_candidate_refs)))
            or any(not isinstance(ref, str) or not ref.startswith("constraint:") for ref in self.substitute_candidate_refs)
            or self.constraint_ref in self.substitute_candidate_refs
        ):
            issues.append("ECOLOGICAL_RSN_ELEMENT_SUBSTITUTE_CANDIDATES_INVALID")
        if self.schema_version == "lcse-rsn-element-proof-input/3":
            bindings = self.p_id_denial_subject_bindings
            if (
                not isinstance(bindings, tuple)
                or not bindings
                or any(
                    not isinstance(item, tuple) or len(item) != 2
                    or not isinstance(item[0], str) or not item[0].startswith("proof:")
                    or not isinstance(item[1], str) or not item[1].startswith("object:")
                    for item in bindings
                )
                or bindings != tuple(sorted(set(bindings)))
                or tuple(sorted(item[0] for item in bindings)) != self.p_id_denial_proof_refs
                or tuple(sorted(item[1] for item in bindings)) != self.ca_participant_refs
                or len({item[0] for item in bindings}) != len(bindings)
                or len({item[1] for item in bindings}) != len(bindings)
            ):
                issues.append("ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SUBJECT_BINDINGS_INVALID")
        elif self.p_id_denial_subject_bindings:
            issues.append("ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SUBJECT_SCHEMA_MISMATCH")

        if (
            not issues
            and self._digest_valid(self.source_boundary_digest)
            and self._digest_valid(self.inter_structure_boundary_digest)
            and self._digest_valid(self.constraint_body_digest)
            and self._digest_valid(self.denial_witness_digest)
            and self._digest_valid(self.candidate_coverage_digest)
            and self._digest_valid(self.non_substitution_witness_digest)
        ):
            expected_source_boundary_digest = digest({
                "schema": "lcse-rsn-source-boundary/1",
                "relation_ref": self.relation_ref,
                "participant_projection_digests": self.participant_projection_digests,
                "source_boundary_bindings": self.source_boundary_bindings,
            })
            expected_inter_structure_digest = digest({
                "schema": "lcse-rsn-inter-structure-boundary/1",
                "relation_ref": self.relation_ref,
                "participant_projection_digests": self.participant_projection_digests,
                "source_boundary_digest": expected_source_boundary_digest,
            })
            expected_constraint_body_digest = digest({
                "schema": "lcse-rsn-element-body/1",
                "constraint_ref": self.constraint_ref,
                "constraint_rule_ref": self.constraint_rule_ref,
                "constraint_rule_version": self.constraint_rule_version,
                "constraint_rule_digest": self.constraint_rule_digest,
                "source_boundary_digest": expected_source_boundary_digest,
                "inter_structure_boundary_digest": expected_inter_structure_digest,
            })
            expected_counterfactual_relation_basis_digest = digest({
                "schema": "lcse-rsn-counterfactual-relation-basis/1",
                "relation_ref": self.relation_ref,
                "denied_constraint_ref": self.constraint_ref,
                "remaining_element_refs": self.remaining_element_refs,
                "counterfactual_relation_constraint_basis_digest": self.counterfactual_relation_constraint_basis_digest,
                "counterfactual_scope_digest": self.counterfactual_scope_digest,
                "counterfactual_evidence_snapshot_digest": self.counterfactual_evidence_snapshot_digest,
            })
            expected_denial_digest = digest({
                "schema": "lcse-rsn-element-denial-witness/1",
                "relation_ref": self.relation_ref,
                "constraint_ref": self.constraint_ref,
                "counterfactual_scope_digest": self.counterfactual_scope_digest,
                "counterfactual_evidence_snapshot_digest": self.counterfactual_evidence_snapshot_digest,
                "counterfactual_object_domain_digest": self.counterfactual_object_domain_digest,
                "counterfactual_relation_basis_digest": self.counterfactual_relation_basis_digest,
                "ca_participant_refs": self.ca_participant_refs,
                "p_id_denial_proof_refs": self.p_id_denial_proof_refs,
                **({
                    "p_id_denial_subject_bindings": self.p_id_denial_subject_bindings,
                } if self.schema_version == "lcse-rsn-element-proof-input/3" else {}),
            })
            expected_coverage_digest = digest({
                "schema": "lcse-rsn-candidate-coverage/1",
                "candidate_language_digest": self.candidate_language_digest,
                "source_boundary_digest": expected_source_boundary_digest,
                "inter_structure_boundary_digest": expected_inter_structure_digest,
                "candidate_refs": tuple(sorted({
                    self.constraint_ref, *self.substitute_candidate_refs,
                })),
            })
            expected_non_substitution_digest = digest({
                "schema": "lcse-rsn-non-substitution-witness/1",
                "constraint_ref": self.constraint_ref,
                "candidate_coverage_digest": expected_coverage_digest,
                "substitute_candidate_refs": self.substitute_candidate_refs,
                "source_boundary_digest": expected_source_boundary_digest,
            })
            if (
                self.source_boundary_digest != expected_source_boundary_digest
                or self.inter_structure_boundary_digest != expected_inter_structure_digest
                or self.constraint_body_digest != expected_constraint_body_digest
                or self.counterfactual_relation_basis_digest != expected_counterfactual_relation_basis_digest
                or self.denial_witness_digest != expected_denial_digest
                or self.candidate_coverage_digest != expected_coverage_digest
                or self.non_substitution_witness_digest != expected_non_substitution_digest
            ):
                issues.append("ECOLOGICAL_RSN_ELEMENT_DERIVED_DIGEST_MISMATCH")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalEnvironmentParameterBoundaryV1:
    """Frozen baseline→expanded environment parameter boundary.

    Scope basis digests deliberately exclude relation_constraints, avoiding a
    circular digest when this boundary is carried by an ecological relation.
    Value digests commit to canonical parameter-value sets, not free text.
    """
    parameter_ref: str
    baseline_value_digest: str
    expanded_value_digest: str
    baseline_scope_basis_digest: str
    expanded_scope_basis_digest: str
    baseline_object_domain_digest: str
    expanded_object_domain_digest: str
    baseline_evidence_snapshot_digest: str
    expanded_evidence_snapshot_digest: str
    baseline_rule_snapshot_digest: str
    expanded_rule_snapshot_digest: str
    logic_layer_ref: str
    precision_ref: str
    limiting_standard_ref: str
    application_range_ref: str
    time_window_ref: str
    rank_ref: str
    boundary_digest: str

    def body(self) -> dict:
        return {
            "schema": "lcse-ecological-environment-parameter-boundary/1",
            "parameter_ref": self.parameter_ref,
            "baseline_value_digest": self.baseline_value_digest,
            "expanded_value_digest": self.expanded_value_digest,
            "baseline_scope_basis_digest": self.baseline_scope_basis_digest,
            "expanded_scope_basis_digest": self.expanded_scope_basis_digest,
            "baseline_object_domain_digest": self.baseline_object_domain_digest,
            "expanded_object_domain_digest": self.expanded_object_domain_digest,
            "baseline_evidence_snapshot_digest": self.baseline_evidence_snapshot_digest,
            "expanded_evidence_snapshot_digest": self.expanded_evidence_snapshot_digest,
            "baseline_rule_snapshot_digest": self.baseline_rule_snapshot_digest,
            "expanded_rule_snapshot_digest": self.expanded_rule_snapshot_digest,
            "logic_layer_ref": self.logic_layer_ref,
            "precision_ref": self.precision_ref,
            "limiting_standard_ref": self.limiting_standard_ref,
            "application_range_ref": self.application_range_ref,
            "time_window_ref": self.time_window_ref,
            "rank_ref": self.rank_ref,
        }

    @classmethod
    def create(cls, **values):
        provisional = cls(**values, boundary_digest="")
        return cls(**values, boundary_digest=digest(provisional.body()))

    def validate(self) -> tuple[str, ...]:
        issues = []
        if (
            not isinstance(self.parameter_ref, str)
            or not self.parameter_ref.strip()
            or self.parameter_ref.startswith("proof:")
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_PARAMETER_REF_INVALID")
        digest_fields = (
            "baseline_value_digest", "expanded_value_digest",
            "baseline_scope_basis_digest", "expanded_scope_basis_digest",
            "baseline_object_domain_digest", "expanded_object_domain_digest",
            "baseline_evidence_snapshot_digest", "expanded_evidence_snapshot_digest",
            "baseline_rule_snapshot_digest", "expanded_rule_snapshot_digest",
        )
        for name in digest_fields:
            value = getattr(self, name)
            if (
                not isinstance(value, str) or len(value) != 64
                or any(ch not in "0123456789abcdef" for ch in value)
            ):
                issues.append("ECOLOGICAL_ENVIRONMENT_PARAMETER_" + name.upper() + "_INVALID")
        if self.baseline_value_digest == self.expanded_value_digest:
            issues.append("ECOLOGICAL_ENVIRONMENT_PARAMETER_VALUE_DID_NOT_CHANGE")
        if self.baseline_scope_basis_digest == self.expanded_scope_basis_digest:
            issues.append("ECOLOGICAL_ENVIRONMENT_PARAMETER_SCOPE_BASIS_DID_NOT_CHANGE")
        for name, value in (
            ("logic_layer_ref", self.logic_layer_ref),
            ("precision_ref", self.precision_ref),
            ("limiting_standard_ref", self.limiting_standard_ref),
            ("application_range_ref", self.application_range_ref),
            ("time_window_ref", self.time_window_ref),
            ("rank_ref", self.rank_ref),
        ):
            if not isinstance(value, str) or not value.strip():
                issues.append("ECOLOGICAL_ENVIRONMENT_PARAMETER_" + name.upper() + "_REQUIRED")
        if (
            not isinstance(self.boundary_digest, str)
            or len(self.boundary_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in self.boundary_digest)
            or self.boundary_digest != digest(self.body())
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_PARAMETER_BOUNDARY_DIGEST_INVALID")
        return tuple(sorted(set(issues)))



@dataclass(frozen=True)
class EcologicalEnvironmentEvolutionSuccessorProofBindingV1:
    successor_ref: str
    identity_noninheritance_proof_ref: str
    transition_necessity_proof_ref: str

    def body(self) -> dict[str, str]:
        return {
            "successor_ref": self.successor_ref,
            "identity_noninheritance_proof_ref": self.identity_noninheritance_proof_ref,
            "transition_necessity_proof_ref": self.transition_necessity_proof_ref,
        }

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not isinstance(self.successor_ref, str) or not self.successor_ref.strip():
            issues.append("ECOLOGICAL_R02_SUCCESSOR_PROOF_SUBJECT_INVALID")
        for name, value in (("NONINHERITANCE", self.identity_noninheritance_proof_ref), ("NECESSITY", self.transition_necessity_proof_ref)):
            if not isinstance(value, str) or not value.startswith("proof:") or not value.strip():
                issues.append("ECOLOGICAL_R02_SUCCESSOR_" + name + "_PROOF_REQUIRED")
        if self.identity_noninheritance_proof_ref == self.transition_necessity_proof_ref:
            issues.append("ECOLOGICAL_R02_SUCCESSOR_PROOF_REF_COLLISION")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalEnvironmentEvolutionSourceTransitionResultV1:
    """Typed, independently attested before/after source identity transition.

    The two proof roles are deliberately distinct: breaking the former P(S)
    core and proving category alienation are separate facts under A10-3.
    """

    source_ref: str
    source_identity_before_digest: str
    source_core_before_digest: str
    source_core_after_digest: str
    source_category_before_ref: str
    source_category_after_ref: str
    source_core_breakage_witness_digest: str
    source_category_transition_witness_digest: str
    logic_layer_ref: str
    source_core_breakage_proof_ref: str
    source_category_alienation_proof_ref: str
    schema_version: str = "lcse-r02-source-transition-result/1"

    def body(self) -> dict[str, str]:
        return {
            "schema_version": self.schema_version,
            "source_ref": self.source_ref,
            "source_identity_before_digest": self.source_identity_before_digest,
            "source_core_before_digest": self.source_core_before_digest,
            "source_core_after_digest": self.source_core_after_digest,
            "source_category_before_ref": self.source_category_before_ref,
            "source_category_after_ref": self.source_category_after_ref,
            "source_core_breakage_witness_digest": self.source_core_breakage_witness_digest,
            "source_category_transition_witness_digest": self.source_category_transition_witness_digest,
            "logic_layer_ref": self.logic_layer_ref,
            "source_core_breakage_proof_ref": self.source_core_breakage_proof_ref,
            "source_category_alienation_proof_ref": self.source_category_alienation_proof_ref,
        }

    @property
    def content_digest(self) -> str:
        return digest(self.body())

    @property
    def core_breakage_fact_digest(self) -> str:
        return digest({
            "schema": "lcse-r02-source-core-breakage-fact/1",
            "source_transition_result_digest": self.content_digest,
            "source_identity_before_digest": self.source_identity_before_digest,
            "source_core_before_digest": self.source_core_before_digest,
            "source_core_after_digest": self.source_core_after_digest,
            "witness_digest": self.source_core_breakage_witness_digest,
            "proof_ref": self.source_core_breakage_proof_ref,
        })

    @property
    def category_alienation_fact_digest(self) -> str:
        return digest({
            "schema": "lcse-r02-source-category-alienation-fact/1",
            "source_transition_result_digest": self.content_digest,
            "source_category_before_ref": self.source_category_before_ref,
            "source_category_after_ref": self.source_category_after_ref,
            "witness_digest": self.source_category_transition_witness_digest,
            "proof_ref": self.source_category_alienation_proof_ref,
        })

    @classmethod
    def from_body(cls, value: Mapping[str, Any]):
        if not isinstance(value, Mapping) or value.get("schema_version") != "lcse-r02-source-transition-result/1":
            raise ValueError("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_BODY_INVALID")
        fields = (
            "source_ref", "source_identity_before_digest", "source_core_before_digest",
            "source_core_after_digest", "source_category_before_ref",
            "source_category_after_ref", "source_core_breakage_witness_digest",
            "source_category_transition_witness_digest", "logic_layer_ref",
            "source_core_breakage_proof_ref", "source_category_alienation_proof_ref",
        )
        result = cls(**{name: value.get(name, "") for name in fields},
                     schema_version=value.get("schema_version", ""))
        if result.validate():
            raise ValueError("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_INVALID")
        return result

    def validate(self) -> tuple[str, ...]:
        issues = []
        if self.schema_version != "lcse-r02-source-transition-result/1":
            issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_SCHEMA_UNSUPPORTED")
        if not isinstance(self.source_ref, str) or not self.source_ref.strip():
            issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_SOURCE_INVALID")
        for name, value in (
            ("IDENTITY_BEFORE", self.source_identity_before_digest),
            ("CORE_BEFORE", self.source_core_before_digest),
            ("CORE_AFTER", self.source_core_after_digest),
            ("CORE_BREAKAGE_WITNESS", self.source_core_breakage_witness_digest),
            ("CATEGORY_TRANSITION_WITNESS", self.source_category_transition_witness_digest),
        ):
            if not isinstance(value, str) or len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value):
                issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_" + name + "_DIGEST_INVALID")
        if self.source_core_before_digest != self.source_identity_before_digest:
            issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_BEFORE_CORE_IDENTITY_MISMATCH")
        if self.source_core_before_digest == self.source_core_after_digest:
            issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_CORE_NOT_BROKEN")
        if (
            not isinstance(self.source_category_before_ref, str)
            or not self.source_category_before_ref.startswith("category:")
            or not isinstance(self.source_category_after_ref, str)
            or not self.source_category_after_ref.startswith("category:")
            or self.source_category_before_ref == self.source_category_after_ref
        ):
            issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_CATEGORY_NOT_ALIENATED")
        if self.source_core_breakage_witness_digest == self.source_category_transition_witness_digest:
            issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_WITNESS_ROLE_COLLISION")
        if not isinstance(self.logic_layer_ref, str) or not self.logic_layer_ref.strip():
            issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_LOGIC_LAYER_INVALID")
        for name, value in (
            ("CORE_BREAKAGE", self.source_core_breakage_proof_ref),
            ("CATEGORY_ALIENATION", self.source_category_alienation_proof_ref),
        ):
            if not isinstance(value, str) or not value.startswith("proof:") or not value.strip():
                issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_" + name + "_PROOF_REQUIRED")
        if self.source_core_breakage_proof_ref == self.source_category_alienation_proof_ref:
            issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_PROOF_ROLE_COLLISION")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalSourceCategoryAlienationWitnessV1:
    """Typed CA(S) consequence bound to the exact Γ0 receipt and Γ1 P_ID denial."""

    source_ref: str
    logic_layer_ref: str
    source_identity_before_digest: str
    source_identity_receipt_ref: str
    source_core_predicate_refs_digest: str
    denied_constraint_ref: str
    denied_core_predicate_ref: str
    counterfactual_contract_ref: str
    counterfactual_contract_payload_digest: str
    counterfactual_scope_digest: str
    counterfactual_evidence_snapshot_digest: str
    counterfactual_projection_digest: str
    counterfactual_truth_table_digest: str
    denial_evidence_refs_digest: str
    environment_parameter_boundary_digest: str
    source_core_breakage_proof_ref: str
    source_core_denial_node_output_digest: str
    source_category_alienation_proof_ref: str
    source_category_before_ref: str
    source_category_after_ref: str
    schema_version: str = "lcse-r02-source-category-alienation-witness/1"

    @staticmethod
    def expected_category_before_ref(
        *, source_ref: str, logic_layer_ref: str,
        source_identity_before_digest: str, source_core_predicate_refs_digest: str,
    ) -> str:
        return "category:ps-core:" + digest({
            "schema": "lcse-r02-source-category-before/1",
            "source_ref": source_ref,
            "logic_layer_ref": logic_layer_ref,
            "source_identity_before_digest": source_identity_before_digest,
            "source_core_predicate_refs_digest": source_core_predicate_refs_digest,
        })

    @staticmethod
    def expected_category_after_ref(
        *, source_category_before_ref: str, denied_constraint_ref: str,
        denied_core_predicate_ref: str, counterfactual_contract_ref: str,
        counterfactual_contract_payload_digest: str,
        counterfactual_scope_digest: str,
        counterfactual_evidence_snapshot_digest: str,
        counterfactual_projection_digest: str,
        counterfactual_truth_table_digest: str,
        denial_evidence_refs_digest: str,
        environment_parameter_boundary_digest: str,
        source_core_breakage_proof_ref: str,
        source_core_denial_node_output_digest: str,
    ) -> str:
        return "category:alienated:" + digest({
            "schema": "lcse-r02-source-category-after/1",
            "source_category_before_ref": source_category_before_ref,
            "denied_constraint_ref": denied_constraint_ref,
            "denied_core_predicate_ref": denied_core_predicate_ref,
            "counterfactual_contract_ref": counterfactual_contract_ref,
            "counterfactual_contract_payload_digest": counterfactual_contract_payload_digest,
            "counterfactual_scope_digest": counterfactual_scope_digest,
            "counterfactual_evidence_snapshot_digest": counterfactual_evidence_snapshot_digest,
            "counterfactual_projection_digest": counterfactual_projection_digest,
            "counterfactual_truth_table_digest": counterfactual_truth_table_digest,
            "denial_evidence_refs_digest": denial_evidence_refs_digest,
            "environment_parameter_boundary_digest": environment_parameter_boundary_digest,
            "source_core_breakage_proof_ref": source_core_breakage_proof_ref,
            "source_core_denial_node_output_digest": source_core_denial_node_output_digest,
        })

    @classmethod
    def create(cls, **values):
        before = cls.expected_category_before_ref(
            source_ref=values["source_ref"],
            logic_layer_ref=values["logic_layer_ref"],
            source_identity_before_digest=values["source_identity_before_digest"],
            source_core_predicate_refs_digest=values["source_core_predicate_refs_digest"],
        )
        after = cls.expected_category_after_ref(
            source_category_before_ref=before,
            **{
                key: values[key] for key in (
                    "denied_constraint_ref", "denied_core_predicate_ref",
                    "counterfactual_contract_ref", "counterfactual_contract_payload_digest",
                    "counterfactual_scope_digest", "counterfactual_evidence_snapshot_digest",
                    "counterfactual_projection_digest", "counterfactual_truth_table_digest",
                    "denial_evidence_refs_digest", "environment_parameter_boundary_digest",
                    "source_core_breakage_proof_ref", "source_core_denial_node_output_digest",
                )
            },
        )
        witness = cls(
            **values,
            source_category_before_ref=before,
            source_category_after_ref=after,
        )
        issues = witness.validate()
        if issues:
            raise ValueError(
                "ECOLOGICAL_R02_SOURCE_CATEGORY_WITNESS_INVALID|" + "|".join(issues)
            )
        return witness

    def body(self) -> dict[str, str]:
        return {
            "schema_version": self.schema_version,
            "source_ref": self.source_ref,
            "logic_layer_ref": self.logic_layer_ref,
            "source_identity_before_digest": self.source_identity_before_digest,
            "source_identity_receipt_ref": self.source_identity_receipt_ref,
            "source_core_predicate_refs_digest": self.source_core_predicate_refs_digest,
            "denied_constraint_ref": self.denied_constraint_ref,
            "denied_core_predicate_ref": self.denied_core_predicate_ref,
            "counterfactual_contract_ref": self.counterfactual_contract_ref,
            "counterfactual_contract_payload_digest": self.counterfactual_contract_payload_digest,
            "counterfactual_scope_digest": self.counterfactual_scope_digest,
            "counterfactual_evidence_snapshot_digest": self.counterfactual_evidence_snapshot_digest,
            "counterfactual_projection_digest": self.counterfactual_projection_digest,
            "counterfactual_truth_table_digest": self.counterfactual_truth_table_digest,
            "denial_evidence_refs_digest": self.denial_evidence_refs_digest,
            "environment_parameter_boundary_digest": self.environment_parameter_boundary_digest,
            "source_core_breakage_proof_ref": self.source_core_breakage_proof_ref,
            "source_core_denial_node_output_digest": self.source_core_denial_node_output_digest,
            "source_category_alienation_proof_ref": self.source_category_alienation_proof_ref,
            "source_category_before_ref": self.source_category_before_ref,
            "source_category_after_ref": self.source_category_after_ref,
        }

    @property
    def content_digest(self) -> str:
        return digest(self.body())

    @classmethod
    def from_body(cls, value: Mapping[str, Any]):
        if not isinstance(value, Mapping):
            raise ValueError("ECOLOGICAL_R02_SOURCE_CATEGORY_WITNESS_BODY_INVALID")
        fields = tuple(cls.__dataclass_fields__)
        if set(value) != set(fields):
            raise ValueError("ECOLOGICAL_R02_SOURCE_CATEGORY_WITNESS_FIELDS_INVALID")
        witness = cls(**{name: value[name] for name in fields})
        if witness.validate():
            raise ValueError("ECOLOGICAL_R02_SOURCE_CATEGORY_WITNESS_INVALID")
        return witness

    def validate(self) -> tuple[str, ...]:
        issues = []
        if self.schema_version != "lcse-r02-source-category-alienation-witness/1":
            issues.append("ECOLOGICAL_R02_SOURCE_CATEGORY_WITNESS_SCHEMA_UNSUPPORTED")
        for name, value, prefix in (
            ("SOURCE", self.source_ref, ""),
            ("LOGIC_LAYER", self.logic_layer_ref, "logic-layer:"),
            ("IDENTITY_RECEIPT", self.source_identity_receipt_ref, "p-id-receipt-sha256:"),
            ("DENIED_CONSTRAINT", self.denied_constraint_ref, "constraint:p-id-core:"),
            ("DENIED_PREDICATE", self.denied_core_predicate_ref, "predicate:"),
            ("COUNTERFACTUAL_CONTRACT", self.counterfactual_contract_ref, "ps-identity-contract-sha256:"),
            ("CORE_BREAKAGE_PROOF", self.source_core_breakage_proof_ref, "proof:"),
            ("CATEGORY_PROOF", self.source_category_alienation_proof_ref, "proof:"),
            ("CATEGORY_BEFORE", self.source_category_before_ref, "category:"),
            ("CATEGORY_AFTER", self.source_category_after_ref, "category:"),
        ):
            if (
                not isinstance(value, str) or not value.strip()
                or (prefix and not value.startswith(prefix))
            ):
                issues.append("ECOLOGICAL_R02_SOURCE_CATEGORY_WITNESS_" + name + "_INVALID")
        for name, value in (
            ("IDENTITY_BEFORE", self.source_identity_before_digest),
            ("CORE_PREDICATE_REFS", self.source_core_predicate_refs_digest),
            ("CONTRACT_PAYLOAD", self.counterfactual_contract_payload_digest),
            ("COUNTERFACTUAL_SCOPE", self.counterfactual_scope_digest),
            ("COUNTERFACTUAL_EVIDENCE", self.counterfactual_evidence_snapshot_digest),
            ("COUNTERFACTUAL_PROJECTION", self.counterfactual_projection_digest),
            ("COUNTERFACTUAL_TRUTH_TABLE", self.counterfactual_truth_table_digest),
            ("DENIAL_EVIDENCE", self.denial_evidence_refs_digest),
            ("PARAMETER_BOUNDARY", self.environment_parameter_boundary_digest),
            ("DENIAL_NODE_OUTPUT", self.source_core_denial_node_output_digest),
        ):
            if (
                not isinstance(value, str) or len(value) != 64
                or any(char not in "0123456789abcdef" for char in value)
            ):
                issues.append("ECOLOGICAL_R02_SOURCE_CATEGORY_WITNESS_" + name + "_DIGEST_INVALID")
        if self.source_core_breakage_proof_ref == self.source_category_alienation_proof_ref:
            issues.append("ECOLOGICAL_R02_SOURCE_CATEGORY_WITNESS_PROOF_ROLE_COLLISION")
        if (
            self.source_category_before_ref
            != self.expected_category_before_ref(
                source_ref=self.source_ref,
                logic_layer_ref=self.logic_layer_ref,
                source_identity_before_digest=self.source_identity_before_digest,
                source_core_predicate_refs_digest=self.source_core_predicate_refs_digest,
            )
            or self.source_category_after_ref
            != self.expected_category_after_ref(
                source_category_before_ref=self.source_category_before_ref,
                denied_constraint_ref=self.denied_constraint_ref,
                denied_core_predicate_ref=self.denied_core_predicate_ref,
                counterfactual_contract_ref=self.counterfactual_contract_ref,
                counterfactual_contract_payload_digest=self.counterfactual_contract_payload_digest,
                counterfactual_scope_digest=self.counterfactual_scope_digest,
                counterfactual_evidence_snapshot_digest=self.counterfactual_evidence_snapshot_digest,
                counterfactual_projection_digest=self.counterfactual_projection_digest,
                counterfactual_truth_table_digest=self.counterfactual_truth_table_digest,
                denial_evidence_refs_digest=self.denial_evidence_refs_digest,
                environment_parameter_boundary_digest=self.environment_parameter_boundary_digest,
                source_core_breakage_proof_ref=self.source_core_breakage_proof_ref,
                source_core_denial_node_output_digest=self.source_core_denial_node_output_digest,
            )
        ):
            issues.append("ECOLOGICAL_R02_SOURCE_CATEGORY_WITNESS_CATEGORY_DERIVATION_MISMATCH")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalEnvironmentEvolutionTransitionFrameV2:
    """Typed Γ0→Γ1 identity-transition frame for R02, not an R01 derivation."""

    source_ref: str
    successor_refs: tuple[str, ...]
    environment_parameter_boundary: EcologicalEnvironmentParameterBoundaryV1
    source_identity_before_digest: str
    source_transition_result_digest: str
    transition_order_digest: str
    successor_identity_projection_digests: tuple[tuple[str, str], ...]
    transition_order_proof_ref: str = ""
    successor_proof_bindings: tuple[EcologicalEnvironmentEvolutionSuccessorProofBindingV1, ...] = ()
    schema_version: str = "lcse-r02-environment-evolution-frame/2"

    def body(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "source_ref": self.source_ref,
            "successor_refs": list(self.successor_refs),
            "environment_parameter_boundary": self.environment_parameter_boundary.body(),
            "environment_parameter_boundary_digest": self.environment_parameter_boundary.boundary_digest,
            "source_identity_before_digest": self.source_identity_before_digest,
            "source_transition_result_digest": self.source_transition_result_digest,
            "transition_order_digest": self.transition_order_digest,
            "transition_order_proof_ref": self.transition_order_proof_ref,
            "successor_proof_bindings": [item.body() for item in self.successor_proof_bindings],
            "successor_identity_projection_digests": [
                {"successor_ref": ref, "identity_projection_digest": value}
                for ref, value in self.successor_identity_projection_digests
            ],
        }

    @classmethod
    def from_body(cls, value: Mapping[str, Any]):
        if not isinstance(value, Mapping) or value.get("schema_version") != "lcse-r02-environment-evolution-frame/2":
            raise ValueError("ECOLOGICAL_R02_TRANSITION_FRAME_BODY_INVALID")
        boundary_body = value.get("environment_parameter_boundary")
        if not isinstance(boundary_body, Mapping) or boundary_body.get("schema") != "lcse-ecological-environment-parameter-boundary/1":
            raise ValueError("ECOLOGICAL_R02_TRANSITION_FRAME_ENVIRONMENT_BOUNDARY_INVALID")
        boundary_fields = {
            key: item for key, item in boundary_body.items() if key != "schema"
        }
        boundary = EcologicalEnvironmentParameterBoundaryV1.create(**boundary_fields)
        if value.get("environment_parameter_boundary_digest") != boundary.boundary_digest:
            raise ValueError("ECOLOGICAL_R02_TRANSITION_FRAME_ENVIRONMENT_BOUNDARY_DIGEST_MISMATCH")
        proof_bindings = tuple(
            EcologicalEnvironmentEvolutionSuccessorProofBindingV1(**dict(item))
            for item in value.get("successor_proof_bindings", ())
            if isinstance(item, Mapping)
        )
        raw_proofs = value.get("successor_proof_bindings", ())
        if len(proof_bindings) != len(raw_proofs):
            raise ValueError("ECOLOGICAL_R02_TRANSITION_FRAME_SUCCESSOR_PROOF_BINDINGS_INVALID")
        raw_projections = value.get("successor_identity_projection_digests", ())
        projections = tuple(
            (item.get("successor_ref", ""), item.get("identity_projection_digest", ""))
            for item in raw_projections if isinstance(item, Mapping)
        )
        if len(projections) != len(raw_projections):
            raise ValueError("ECOLOGICAL_R02_TRANSITION_FRAME_SUCCESSOR_IDENTITY_COVERAGE_INVALID")
        frame = cls(
            source_ref=value.get("source_ref", ""),
            successor_refs=tuple(value.get("successor_refs", ())),
            environment_parameter_boundary=boundary,
            source_identity_before_digest=value.get("source_identity_before_digest", ""),
            source_transition_result_digest=value.get("source_transition_result_digest", ""),
            transition_order_digest=value.get("transition_order_digest", ""),
            successor_identity_projection_digests=projections,
            transition_order_proof_ref=value.get("transition_order_proof_ref", ""),
            successor_proof_bindings=proof_bindings,
            schema_version=value.get("schema_version", ""),
        )
        participants = tuple(sorted((frame.source_ref, *frame.successor_refs)))
        if frame.validate(participants):
            raise ValueError("ECOLOGICAL_R02_TRANSITION_FRAME_INVALID")
        return frame

    @property
    def content_digest(self) -> str:
        return digest(self.body())

    def validate(self, participant_refs: tuple[str, ...]) -> tuple[str, ...]:
        issues: list[str] = []
        if self.schema_version != "lcse-r02-environment-evolution-frame/2":
            issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_SCHEMA_UNSUPPORTED")
        if (
            not isinstance(participant_refs, tuple)
            or len(participant_refs) < 2
            or not isinstance(self.source_ref, str)
            or not self.source_ref.strip()
            or self.source_ref not in participant_refs
            or not isinstance(self.successor_refs, tuple)
            or not self.successor_refs
            or self.successor_refs != tuple(sorted(set(self.successor_refs)))
            or set(self.successor_refs) != set(participant_refs).difference({self.source_ref})
            or len(set(participant_refs)) != len(participant_refs)
        ):
            issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_PARTICIPANT_COVERAGE_INVALID")
        if (
            not isinstance(self.environment_parameter_boundary, EcologicalEnvironmentParameterBoundaryV1)
            or self.environment_parameter_boundary.validate()
        ):
            issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_ENVIRONMENT_BOUNDARY_INVALID")
        for name, value in (
            ("SOURCE_IDENTITY_BEFORE", self.source_identity_before_digest),
            ("SOURCE_TRANSITION_RESULT", self.source_transition_result_digest),
            ("TRANSITION_ORDER", self.transition_order_digest),
        ):
            if (
                not isinstance(value, str) or len(value) != 64
                or any(ch not in "0123456789abcdef" for ch in value)
            ):
                issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_" + name + "_DIGEST_INVALID")
        if not isinstance(self.transition_order_proof_ref, str) or not self.transition_order_proof_ref.startswith("proof:") or not self.transition_order_proof_ref.strip():
            issues.append("ECOLOGICAL_R02_TRANSITION_ORDER_PROOF_REQUIRED")
        proof_bindings = self.successor_proof_bindings
        if (
            not isinstance(proof_bindings, tuple)
            or tuple(item.successor_ref for item in proof_bindings if isinstance(item, EcologicalEnvironmentEvolutionSuccessorProofBindingV1)) != self.successor_refs
            or len(proof_bindings) != len(self.successor_refs)
            or any(not isinstance(item, EcologicalEnvironmentEvolutionSuccessorProofBindingV1) or item.validate() for item in proof_bindings)
            or len({item.identity_noninheritance_proof_ref for item in proof_bindings if isinstance(item, EcologicalEnvironmentEvolutionSuccessorProofBindingV1)}) != len(proof_bindings)
            or len({item.transition_necessity_proof_ref for item in proof_bindings if isinstance(item, EcologicalEnvironmentEvolutionSuccessorProofBindingV1)}) != len(proof_bindings)
        ):
            issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_SUCCESSOR_PROOF_BINDINGS_INVALID")
        all_successor_proof_refs = [
            ref for item in proof_bindings
            if isinstance(item, EcologicalEnvironmentEvolutionSuccessorProofBindingV1)
            for ref in (item.identity_noninheritance_proof_ref, item.transition_necessity_proof_ref)
        ]
        if len(set((self.transition_order_proof_ref, *all_successor_proof_refs))) != 1 + len(all_successor_proof_refs):
            issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_PROOF_REF_COLLISION")
        projections = self.successor_identity_projection_digests
        if (
            not isinstance(projections, tuple)
            or tuple(ref for ref, _ in projections) != self.successor_refs
            or len({ref for ref, _ in projections}) != len(projections)
            or any(
                not isinstance(value, str) or len(value) != 64
                or any(ch not in "0123456789abcdef" for ch in value)
                for _, value in projections
            )
        ):
            issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_SUCCESSOR_IDENTITY_COVERAGE_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalEnvironmentEvolutionTransitionFrameV3:
    """R02 frame with explicit source P(S)-breakage and category-alienation facts."""

    source_ref: str
    successor_refs: tuple[str, ...]
    environment_parameter_boundary: EcologicalEnvironmentParameterBoundaryV1
    source_identity_before_digest: str
    source_transition_result: EcologicalEnvironmentEvolutionSourceTransitionResultV1
    transition_order_digest: str
    successor_identity_projection_digests: tuple[tuple[str, str], ...]
    transition_order_proof_ref: str = ""
    successor_proof_bindings: tuple[EcologicalEnvironmentEvolutionSuccessorProofBindingV1, ...] = ()
    schema_version: str = "lcse-r02-environment-evolution-frame/3"

    @property
    def source_transition_result_digest(self) -> str:
        return self.source_transition_result.content_digest

    def body(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "source_ref": self.source_ref,
            "successor_refs": list(self.successor_refs),
            "environment_parameter_boundary": self.environment_parameter_boundary.body(),
            "environment_parameter_boundary_digest": self.environment_parameter_boundary.boundary_digest,
            "source_identity_before_digest": self.source_identity_before_digest,
            "source_transition_result": self.source_transition_result.body(),
            "source_transition_result_digest": self.source_transition_result_digest,
            "transition_order_digest": self.transition_order_digest,
            "transition_order_proof_ref": self.transition_order_proof_ref,
            "successor_proof_bindings": [item.body() for item in self.successor_proof_bindings],
            "successor_identity_projection_digests": [
                {"successor_ref": ref, "identity_projection_digest": value}
                for ref, value in self.successor_identity_projection_digests
            ],
        }

    @property
    def content_digest(self) -> str:
        return digest(self.body())

    @classmethod
    def from_body(cls, value: Mapping[str, Any]):
        if not isinstance(value, Mapping) or value.get("schema_version") != "lcse-r02-environment-evolution-frame/3":
            raise ValueError("ECOLOGICAL_R02_TRANSITION_FRAME_BODY_INVALID")
        transition = EcologicalEnvironmentEvolutionSourceTransitionResultV1.from_body(
            value.get("source_transition_result", {}),
        )
        if value.get("source_transition_result_digest") != transition.content_digest:
            raise ValueError("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_DIGEST_MISMATCH")
        base_body = dict(value)
        base_body["schema_version"] = "lcse-r02-environment-evolution-frame/2"
        base_body["source_transition_result_digest"] = transition.content_digest
        base = EcologicalEnvironmentEvolutionTransitionFrameV2.from_body(base_body)
        frame = cls(
            source_ref=base.source_ref,
            successor_refs=base.successor_refs,
            environment_parameter_boundary=base.environment_parameter_boundary,
            source_identity_before_digest=base.source_identity_before_digest,
            source_transition_result=transition,
            transition_order_digest=base.transition_order_digest,
            successor_identity_projection_digests=base.successor_identity_projection_digests,
            transition_order_proof_ref=base.transition_order_proof_ref,
            successor_proof_bindings=base.successor_proof_bindings,
            schema_version=value.get("schema_version", ""),
        )
        if frame.validate(tuple(sorted((frame.source_ref, *frame.successor_refs)))):
            raise ValueError("ECOLOGICAL_R02_TRANSITION_FRAME_INVALID")
        return frame

    def validate(self, participant_refs: tuple[str, ...]) -> tuple[str, ...]:
        if not isinstance(self.source_transition_result, EcologicalEnvironmentEvolutionSourceTransitionResultV1):
            return ("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_REQUIRED",)
        base = EcologicalEnvironmentEvolutionTransitionFrameV2(
            source_ref=self.source_ref,
            successor_refs=self.successor_refs,
            environment_parameter_boundary=self.environment_parameter_boundary,
            source_identity_before_digest=self.source_identity_before_digest,
            source_transition_result_digest=self.source_transition_result_digest,
            transition_order_digest=self.transition_order_digest,
            successor_identity_projection_digests=self.successor_identity_projection_digests,
            transition_order_proof_ref=self.transition_order_proof_ref,
            successor_proof_bindings=self.successor_proof_bindings,
            schema_version="lcse-r02-environment-evolution-frame/2",
        )
        issues = list(base.validate(participant_refs))
        transition = self.source_transition_result
        if self.schema_version != "lcse-r02-environment-evolution-frame/3":
            issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_SCHEMA_UNSUPPORTED")
        if not isinstance(transition, EcologicalEnvironmentEvolutionSourceTransitionResultV1):
            issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_REQUIRED")
        else:
            issues.extend(transition.validate())
            if (
                transition.source_ref != self.source_ref
                or transition.source_identity_before_digest != self.source_identity_before_digest
                or transition.logic_layer_ref != self.environment_parameter_boundary.logic_layer_ref
                or transition.content_digest != self.source_transition_result_digest
            ):
                issues.append("ECOLOGICAL_R02_SOURCE_TRANSITION_RESULT_FRAME_MISMATCH")
            proof_refs = (
                transition.source_core_breakage_proof_ref,
                transition.source_category_alienation_proof_ref,
                self.transition_order_proof_ref,
                *(
                    ref for item in self.successor_proof_bindings
                    for ref in (item.identity_noninheritance_proof_ref, item.transition_necessity_proof_ref)
                ),
            )
            if len(set(proof_refs)) != len(proof_refs):
                issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_PROOF_REF_COLLISION")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalRelationProofInputs:
    kind: EcologicalRelationKind
    participant_refs: tuple[str, ...]
    participant_p_id_proof_refs: tuple[str, ...]
    relation_constraint_proof_refs: tuple[str, ...]
    scope_digest: str
    evidence_snapshot_digest: str
    domain_rule_snapshot_digest: str
    parameter_boundary_digest: str
    environment_parameter_ref: str = ""
    environment_parameter_proof_ref: str = ""
    environment_parameter_boundary: EcologicalEnvironmentParameterBoundaryV1 | None = None
    environment_evolution_transition_frame: EcologicalEnvironmentEvolutionTransitionFrameV2 | EcologicalEnvironmentEvolutionTransitionFrameV3 | None = None
    participant_independence_proof_refs: tuple[str, ...] = ()
    target_independence_proof_refs: tuple[str, ...] = ()
    transition_necessity_proof_refs: tuple[str, ...] = ()
    source_core_preservation_proof_ref: str = ""
    source_non_alienation_proof_ref: str = ""
    source_core_breakage_proof_ref: str = ""
    source_categorical_alienation_proof_ref: str = ""
    target_identity_noninheritance_proof_refs: tuple[str, ...] = ()
    no_external_environment_proof_ref: str = ""
    source_precedence_proof_ref: str = ""
    target_dependency_proof_ref: str = ""
    target_nonreverse_precedence_proof_ref: str = ""
    source_unique_generation_proof_ref: str = ""
    target_empirical_failure_nonfalsifies_source_proof_ref: str = ""
    mutual_necessity_proof_refs: tuple[str, ...] = ()
    synchronous_generation_proof_ref: str = ""
    synchronous_failure_proof_ref: str = ""
    same_logic_layer_ref: str = ""
    same_goal_ref: str = ""
    same_boundary_ref: str = ""
    relation_constraint_element_bindings: tuple[EcologicalRelationConstraintElementProofInput | EcologicalRelationConstraintElementProofInputV2, ...] = ()
    # Required only for V2 element contracts, whose element-level denial frame
    # must be bound to the exact relation identity. It is deliberately not
    # part of the relation basis digest, avoiding circular derivation.
    relation_ref: str = ""


def ecological_relation_assignment_digest(
    relation_kind: EcologicalRelationKind,
    relation_constraint_basis_digest: str,
    proof_obligation_kinds: tuple[str, ...],
    required_proof_refs: tuple[str, ...],
    relation_constraint_element_bindings: tuple[EcologicalRelationConstraintElementProofInput | EcologicalRelationConstraintElementProofInputV2, ...] = (),
    environment_parameter_ref: str = "",
    environment_parameter_proof_ref: str = "",
    parameter_boundary_digest: str = "",
    environment_parameter_boundary: EcologicalEnvironmentParameterBoundaryV1 | None = None,
    environment_evolution_transition_frame: EcologicalEnvironmentEvolutionTransitionFrameV2 | EcologicalEnvironmentEvolutionTransitionFrameV3 | None = None,
) -> str:
    payload = {
        "relation_kind": relation_kind.value,
        "relation_constraint_basis_digest": relation_constraint_basis_digest,
        "proof_obligation_kinds": list(proof_obligation_kinds),
        "required_proof_refs": list(required_proof_refs),
    }
    if environment_parameter_boundary is not None:
        payload["environment_parameter"] = {
            "parameter_ref": environment_parameter_ref,
            "proof_ref": environment_parameter_proof_ref,
            "parameter_boundary_digest": parameter_boundary_digest,
            "boundary": environment_parameter_boundary.body(),
        }
    if environment_evolution_transition_frame is not None:
        payload["environment_evolution_transition_frame"] = environment_evolution_transition_frame.body()
    if relation_constraint_element_bindings:
        payload["relation_constraint_element_bindings"] = [
            asdict(item) for item in relation_constraint_element_bindings
        ]
    return digest(payload)


@dataclass(frozen=True)
class EcologicalRelationConstraint:
    constraint_ref: str
    relation_ref: str
    relation_kind: EcologicalRelationKind
    participant_refs: tuple[str, ...]
    relation_constraint_basis_digest: str
    proof_target_assignment_digest: str
    proof_target_contract_ref: str
    proof_obligation_kinds: tuple[str, ...]
    required_proof_refs: tuple[str, ...]
    relation_constraint_element_bindings: tuple[EcologicalRelationConstraintElementProofInput | EcologicalRelationConstraintElementProofInputV2, ...] = ()
    environment_parameter_ref: str = ""
    environment_parameter_proof_ref: str = ""
    parameter_boundary_digest: str = ""
    environment_parameter_boundary: EcologicalEnvironmentParameterBoundaryV1 | None = None
    environment_evolution_transition_frame: EcologicalEnvironmentEvolutionTransitionFrameV2 | EcologicalEnvironmentEvolutionTransitionFrameV3 | None = None

    def validate(self, graph_domain: object) -> tuple[str, ...]:
        issues: list[str] = []
        for name, value in (
            ("CONSTRAINT_REF", self.constraint_ref),
            ("RELATION_REF", self.relation_ref),
            ("PROOF_TARGET_CONTRACT_REF", self.proof_target_contract_ref),
        ):
            if not isinstance(value, str) or not value.strip():
                issues.append("ECOLOGICAL_RELATION_CONSTRAINT_" + name + "_REQUIRED")
        if not isinstance(self.relation_kind, EcologicalRelationKind):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_KIND_INVALID")
        participants_valid = (
            isinstance(self.participant_refs, tuple) and len(self.participant_refs) >= 2
            and all(isinstance(ref, str) and ref.strip() for ref in self.participant_refs)
        )
        if not participants_valid or len(set(self.participant_refs)) != len(self.participant_refs):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_PARTICIPANTS_INVALID")
        else:
            object_refs = getattr(graph_domain, "object_refs", frozenset())
            if not set(self.participant_refs).issubset(set(object_refs)):
                issues.append("ECOLOGICAL_RELATION_CONSTRAINT_PARTICIPANT_OUT_OF_SCOPE")
        relation_refs = getattr(graph_domain, "relation_refs", frozenset())
        if isinstance(self.relation_ref, str) and self.relation_ref not in relation_refs:
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_RELATION_OUT_OF_SCOPE")
        for name, value in (
            ("BASIS_DIGEST", self.relation_constraint_basis_digest),
            ("ASSIGNMENT_DIGEST", self.proof_target_assignment_digest),
        ):
            if (
                not isinstance(value, str) or len(value) != 64
                or any(char not in "0123456789abcdef" for char in value)
            ):
                issues.append("ECOLOGICAL_RELATION_CONSTRAINT_" + name + "_INVALID")
        obligations_valid = (
            isinstance(self.proof_obligation_kinds, tuple)
            and bool(self.proof_obligation_kinds)
            and all(isinstance(item, str) and item.strip() for item in self.proof_obligation_kinds)
        )
        if not obligations_valid or len(set(self.proof_obligation_kinds)) != len(self.proof_obligation_kinds):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_OBLIGATIONS_INVALID")
        proof_refs_valid = (
            isinstance(self.required_proof_refs, tuple)
            and all(isinstance(ref, str) and ref.strip() for ref in self.required_proof_refs)
        )
        if not proof_refs_valid or self.required_proof_refs != tuple(sorted(set(self.required_proof_refs))):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_PROOF_REFS_INVALID")
        bindings = self.relation_constraint_element_bindings
        element_obligations = {
            "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
            "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
            "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
        }
        if not isinstance(bindings, tuple):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_INVALID")
        elif not bindings:
            if obligations_valid and element_obligations.intersection(self.proof_obligation_kinds):
                issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_REQUIRED")
        elif any(
            not isinstance(
                item,
                (EcologicalRelationConstraintElementProofInput, EcologicalRelationConstraintElementProofInputV2),
            )
            or item.validate()
            for item in bindings
        ):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_INVALID")
        else:
            constraint_refs = tuple(item.constraint_ref for item in bindings)
            binding_proofs = tuple(
                ref for item in bindings for ref in (
                    item.constraint_proof_ref, item.minimality_proof_ref,
                    item.non_substitution_proof_ref,
                    *getattr(item, "p_id_denial_proof_refs", ()),
                )
            )
            if (
                constraint_refs != tuple(sorted(set(constraint_refs)))
                or not participants_valid
                or not isinstance(self.constraint_ref, str)
                or not isinstance(self.relation_ref, str)
                or set(constraint_refs).intersection({
                    self.constraint_ref, self.relation_ref, *self.participant_refs,
                })
                or len(binding_proofs) != len(set(binding_proofs))
                or not proof_refs_valid
                or not obligations_valid
                or not set(binding_proofs).issubset(set(self.required_proof_refs))
                or any(
                    isinstance(item, EcologicalRelationConstraintElementProofInputV2)
                    and (
                        item.relation_ref != self.relation_ref
                        or {ref for ref, _ in item.participant_projection_digests}
                            != set(self.participant_refs)
                        or not set(item.ca_participant_refs).issubset(set(self.participant_refs))
                    )
                    for item in bindings
                )
                or not element_obligations.issubset(set(self.proof_obligation_kinds))
            ):
                issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDING_COVERAGE_INVALID")
        environment_fields_present = bool(
            self.environment_parameter_ref
            or self.environment_parameter_proof_ref
            or self.parameter_boundary_digest
            or self.environment_parameter_boundary is not None
        )
        environment_kinds = {
            EcologicalRelationKind.ENVIRONMENT_DERIVATION,
            EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        }
        if environment_fields_present and self.relation_kind not in environment_kinds:
            issues.append("ECOLOGICAL_RELATION_ENVIRONMENT_PARAMETER_FIELDS_NOT_APPLICABLE")
        if self.relation_kind is EcologicalRelationKind.ENVIRONMENT_EVOLUTION:
            frame = self.environment_evolution_transition_frame
            canonical_r02 = ecological_relation_proof_obligation_kinds(
                EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
            )
            if self.proof_obligation_kinds == canonical_r02 and not isinstance(
                frame, EcologicalEnvironmentEvolutionTransitionFrameV3,
            ):
                issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_REQUIRED")
            elif frame is not None:
                if not isinstance(frame, EcologicalEnvironmentEvolutionTransitionFrameV3):
                    issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_INVALID")
                else:
                    issues.extend(frame.validate(self.participant_refs))
                    if (
                        not isinstance(self.environment_parameter_boundary, EcologicalEnvironmentParameterBoundaryV1)
                        or frame.environment_parameter_boundary.body() != self.environment_parameter_boundary.body()
                    ):
                        issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_BOUNDARY_MISMATCH")
                    frame_proof_refs = {frame.transition_order_proof_ref}
                    if isinstance(frame.source_transition_result, EcologicalEnvironmentEvolutionSourceTransitionResultV1):
                        frame_proof_refs.update((
                            frame.source_transition_result.source_core_breakage_proof_ref,
                            frame.source_transition_result.source_category_alienation_proof_ref,
                        ))
                    for item in frame.successor_proof_bindings:
                        if isinstance(item, EcologicalEnvironmentEvolutionSuccessorProofBindingV1):
                            frame_proof_refs.update((item.identity_noninheritance_proof_ref, item.transition_necessity_proof_ref))
                    if not frame_proof_refs.issubset(set(self.required_proof_refs)):
                        issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_PROOF_REFERENCE_COVERAGE_INVALID")
        elif self.environment_evolution_transition_frame is not None:
            issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_NOT_APPLICABLE")
        if self.environment_parameter_boundary is not None:
            boundary = self.environment_parameter_boundary
            if not isinstance(boundary, EcologicalEnvironmentParameterBoundaryV1):
                issues.append("ECOLOGICAL_RELATION_ENVIRONMENT_PARAMETER_BOUNDARY_INVALID")
            else:
                issues.extend(boundary.validate())
                if (
                    self.environment_parameter_ref != boundary.parameter_ref
                    or self.parameter_boundary_digest != boundary.boundary_digest
                    or not isinstance(self.environment_parameter_proof_ref, str)
                    or not self.environment_parameter_proof_ref.startswith("proof:")
                    or self.environment_parameter_proof_ref not in self.required_proof_refs
                    or "ENVIRONMENT_PARAMETER_ANCHORED" not in self.proof_obligation_kinds
                ):
                    issues.append("ECOLOGICAL_RELATION_ENVIRONMENT_PARAMETER_BINDING_MISMATCH")
        if (
            isinstance(self.relation_kind, EcologicalRelationKind)
            and isinstance(self.proof_obligation_kinds, tuple)
            and isinstance(self.required_proof_refs, tuple)
            and isinstance(self.relation_constraint_basis_digest, str)
            and len(self.relation_constraint_basis_digest) == 64
            and isinstance(self.proof_target_assignment_digest, str)
            and len(self.proof_target_assignment_digest) == 64
            and isinstance(bindings, tuple)
        ):
            expected = ecological_relation_assignment_digest(
                self.relation_kind, self.relation_constraint_basis_digest,
                self.proof_obligation_kinds, self.required_proof_refs, bindings,
                self.environment_parameter_ref, self.environment_parameter_proof_ref,
                self.parameter_boundary_digest, self.environment_parameter_boundary,
                self.environment_evolution_transition_frame,
            )
            if expected != self.proof_target_assignment_digest:
                issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ASSIGNMENT_DIGEST_MISMATCH")
        return tuple(sorted(set(issues)))


def build_ecological_relation_constraint(
    preconditions: "EcologicalRelationPreconditionResult",
    *,
    constraint_ref: str,
    relation_ref: str,
    participant_refs: tuple[str, ...],
    proof_target_contract_ref: str,
) -> EcologicalRelationConstraint:
    if (
        not isinstance(preconditions, EcologicalRelationPreconditionResult)
        or preconditions.status is not EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK
        or preconditions.relation_kind is None
    ):
        raise ValueError("ECOLOGICAL_RELATION_CONSTRAINT_PRECONDITIONS_NOT_READY")
    return EcologicalRelationConstraint(
        constraint_ref=constraint_ref,
        relation_ref=relation_ref,
        relation_kind=preconditions.relation_kind,
        participant_refs=participant_refs,
        relation_constraint_basis_digest=preconditions.relation_constraint_basis_digest,
        proof_target_assignment_digest=preconditions.proof_target_assignment_digest,
        proof_target_contract_ref=proof_target_contract_ref,
        proof_obligation_kinds=preconditions.proof_obligation_kinds,
        required_proof_refs=preconditions.required_proof_refs,
        relation_constraint_element_bindings=preconditions.relation_constraint_element_bindings,
        environment_parameter_ref=preconditions.environment_parameter_ref,
        environment_parameter_proof_ref=preconditions.environment_parameter_proof_ref,
        parameter_boundary_digest=preconditions.parameter_boundary_digest,
        environment_parameter_boundary=preconditions.environment_parameter_boundary,
        environment_evolution_transition_frame=preconditions.environment_evolution_transition_frame,
    )


@dataclass(frozen=True)
class EcologicalRelationPreconditionResult:
    status: EcologicalRelationPreconditionStatus
    relation_constraint_basis_digest: str
    required_proof_refs: tuple[str, ...]
    issues: tuple[str, ...]
    relation_kind: EcologicalRelationKind | None = None
    proof_obligation_kinds: tuple[str, ...] = ()
    relation_constraint_element_bindings: tuple[EcologicalRelationConstraintElementProofInput | EcologicalRelationConstraintElementProofInputV2, ...] = ()
    environment_parameter_ref: str = ""
    environment_parameter_proof_ref: str = ""
    parameter_boundary_digest: str = ""
    environment_parameter_boundary: EcologicalEnvironmentParameterBoundaryV1 | None = None
    environment_evolution_transition_frame: EcologicalEnvironmentEvolutionTransitionFrameV2 | EcologicalEnvironmentEvolutionTransitionFrameV3 | None = None

    @property
    def proof_target_assignment_digest(self) -> str:
        if self.relation_kind is None:
            return ""
        return ecological_relation_assignment_digest(
            self.relation_kind, self.relation_constraint_basis_digest,
            self.proof_obligation_kinds, self.required_proof_refs,
            self.relation_constraint_element_bindings,
            self.environment_parameter_ref, self.environment_parameter_proof_ref,
            self.parameter_boundary_digest, self.environment_parameter_boundary,
            self.environment_evolution_transition_frame,
        )


def ecological_relation_precondition_basis_digest(
    *,
    participant_refs: tuple[str, ...],
    participant_p_id_proof_refs: tuple[str, ...],
    scope_digest: str,
    evidence_snapshot_digest: str,
    domain_rule_snapshot_digest: str,
    parameter_boundary_digest: str,
) -> str:
    """Canonical digest shared by relation precondition resolution and replay."""
    return digest({
        "participant_refs": list(participant_refs),
        "participant_p_id_proof_refs": list(participant_p_id_proof_refs),
        "scope_digest": scope_digest,
        "evidence_snapshot_digest": evidence_snapshot_digest,
        "domain_rule_snapshot_digest": domain_rule_snapshot_digest,
        "parameter_boundary_digest": parameter_boundary_digest,
    })


def resolve_ecological_relation_preconditions(
    inputs: EcologicalRelationProofInputs,
) -> EcologicalRelationPreconditionResult:
    """Build source-derived proof obligations for four first-wave ecological forms.

    The relation-constraint basis is derived only from participant P_id proofs,
    scope/evidence/rule snapshots and parameter bounds. The relation label itself
    is deliberately excluded to avoid circularly deriving R(S_n) from R(S_n).
    READY_FOR_PROOF_CHECK is not an admissibility decision.
    """
    if not isinstance(inputs, EcologicalRelationProofInputs):
        return EcologicalRelationPreconditionResult(
            EcologicalRelationPreconditionStatus.INVALID, "", (),
            ("ECOLOGICAL_RELATION_INPUT_INVALID",),
        )
    if not isinstance(inputs.kind, EcologicalRelationKind):
        return EcologicalRelationPreconditionResult(
            EcologicalRelationPreconditionStatus.INVALID, "", (),
            ("ECOLOGICAL_RELATION_KIND_INVALID",),
        )
    if inputs.kind is EcologicalRelationKind.LOGICAL_ABSOLUTE_DOMAIN:
        return EcologicalRelationPreconditionResult(
            EcologicalRelationPreconditionStatus.RESERVED_NON_OPERATIONAL, "", (),
            ("LOGICAL_ABSOLUTE_DOMAIN_RESERVED",), inputs.kind, (),
        )
    supported = {
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
        EcologicalRelationKind.NECESSARY_CAUSAL_POSITION_GENERATION,
        EcologicalRelationKind.SYMBIOSIS,
    }
    if inputs.kind not in supported:
        return EcologicalRelationPreconditionResult(
            EcologicalRelationPreconditionStatus.UNRESOLVED, "", (),
            ("ECOLOGICAL_RELATION_SEMANTICS_NOT_FORMALIZED",), inputs.kind, (),
        )

    proof_obligation_kinds = ecological_relation_proof_obligation_kinds(inputs.kind)
    issues: list[str] = []
    participants = inputs.participant_refs if isinstance(inputs.participant_refs, tuple) else ()
    participants_valid = (
        len(participants) >= 2
        and all(isinstance(ref, str) and ref.strip() for ref in participants)
        and len(set(participants)) == len(participants)
    )
    if not participants_valid:
        issues.append("ECOLOGICAL_RELATION_PARTICIPANTS_INVALID")
    p_id_refs = (
        inputs.participant_p_id_proof_refs
        if isinstance(inputs.participant_p_id_proof_refs, tuple) else ()
    )
    p_id_valid = (
        len(p_id_refs) == len(participants)
        and all(isinstance(ref, str) and ref.strip() for ref in p_id_refs)
        and len(set(p_id_refs)) == len(p_id_refs)
    )
    if not p_id_valid:
        issues.append("ECOLOGICAL_RELATION_PARTICIPANT_P_ID_PROOFS_REQUIRED")
    if (
        not isinstance(inputs.relation_constraint_proof_refs, tuple)
        or not inputs.relation_constraint_proof_refs
        or any(not isinstance(ref, str) or not ref.strip()
               for ref in inputs.relation_constraint_proof_refs)
        or inputs.relation_constraint_proof_refs
            != tuple(sorted(set(inputs.relation_constraint_proof_refs)))
    ):
        issues.append("ECOLOGICAL_RELATION_R_SN_PROOFS_REQUIRED")
    relation_constraint_proof_refs = (
        inputs.relation_constraint_proof_refs
        if isinstance(inputs.relation_constraint_proof_refs, tuple) else ()
    )
    raw_constraint_bindings = (
        inputs.relation_constraint_element_bindings
        if isinstance(inputs.relation_constraint_element_bindings, tuple) else ()
    )
    if not isinstance(inputs.relation_constraint_element_bindings, tuple):
        issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_INVALID")
    valid_constraint_bindings = tuple(
        item for item in raw_constraint_bindings
        if isinstance(
            item,
            (EcologicalRelationConstraintElementProofInput, EcologicalRelationConstraintElementProofInputV2),
        )
        and not item.validate()
    )
    if (
        not raw_constraint_bindings
        or len(raw_constraint_bindings) != len(relation_constraint_proof_refs)
    ):
        issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_REQUIRED")
    elif len(valid_constraint_bindings) != len(raw_constraint_bindings):
        issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_INVALID")
    else:
        constraint_refs = tuple(item.constraint_ref for item in valid_constraint_bindings)
        bound_constraint_proofs = tuple(
            item.constraint_proof_ref for item in valid_constraint_bindings
        )
        all_element_proofs = tuple(
            ref for item in valid_constraint_bindings for ref in (
                item.constraint_proof_ref, item.minimality_proof_ref,
                item.non_substitution_proof_ref,
                *getattr(item, "p_id_denial_proof_refs", ()),
            )
        )
        if constraint_refs != tuple(sorted(set(constraint_refs))):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDING_ORDER_INVALID")
        v2_bindings = tuple(
            item for item in valid_constraint_bindings
            if isinstance(item, EcologicalRelationConstraintElementProofInputV2)
        )
        if v2_bindings and (
            not isinstance(inputs.relation_ref, str)
            or not inputs.relation_ref.startswith("relation:")
            or any(item.relation_ref != inputs.relation_ref for item in v2_bindings)
        ):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_RELATION_MISMATCH")
        if (
            participants_valid
            and set(constraint_refs).intersection(set(inputs.participant_refs))
        ):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_IDENTITY_COLLISION")
        if (
            not all(isinstance(ref, str) for ref in relation_constraint_proof_refs)
            or set(bound_constraint_proofs) != set(relation_constraint_proof_refs)
        ):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_PROOF_COVERAGE_MISMATCH")
        if len(all_element_proofs) != len(set(all_element_proofs)):
            issues.append("ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_PROOF_REF_DUPLICATE")
    for name, value in (
        ("scope_digest", inputs.scope_digest),
        ("evidence_snapshot_digest", inputs.evidence_snapshot_digest),
        ("domain_rule_snapshot_digest", inputs.domain_rule_snapshot_digest),
        ("parameter_boundary_digest", inputs.parameter_boundary_digest),
    ):
        if (
            not isinstance(value, str) or len(value) != 64
            or any(char not in "0123456789abcdef" for char in value)
        ):
            issues.append("ECOLOGICAL_RELATION_" + name.upper() + "_INVALID")
    targets = participants[1:] if isinstance(participants, tuple) else ()
    if inputs.kind is EcologicalRelationKind.ENVIRONMENT_EVOLUTION and isinstance(inputs.environment_evolution_transition_frame, EcologicalEnvironmentEvolutionTransitionFrameV3):
        targets = inputs.environment_evolution_transition_frame.successor_refs
    participant_independence_refs = (
        inputs.participant_independence_proof_refs
        if isinstance(inputs.participant_independence_proof_refs, tuple) else ()
    )
    if (
        len(participant_independence_refs) != len(participants)
        or any(not isinstance(ref, str) or not ref.strip()
               for ref in participant_independence_refs)
        or participant_independence_refs != tuple(sorted(set(participant_independence_refs)))
    ):
        issues.append("ECOLOGICAL_RELATION_PARTICIPANT_INDEPENDENCE_PROOFS_REQUIRED")

    target_independence_refs = (
        inputs.target_independence_proof_refs
        if isinstance(inputs.target_independence_proof_refs, tuple) else ()
    )
    if inputs.kind is EcologicalRelationKind.ENVIRONMENT_DERIVATION and (
        len(target_independence_refs) != len(participants)
        or any(not isinstance(ref, str) or not ref.strip()
               for ref in target_independence_refs)
        or target_independence_refs != tuple(sorted(set(target_independence_refs)))
        or set(target_independence_refs).intersection(participant_independence_refs)
    ):
        issues.append("ECOLOGICAL_RELATION_TARGET_INDEPENDENCE_PROOFS_REQUIRED")

    def require(name: str, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            issues.append("ECOLOGICAL_RELATION_PROOF_REQUIRED:" + name)

    if inputs.kind is EcologicalRelationKind.ENVIRONMENT_DERIVATION and (
        not isinstance(inputs.transition_necessity_proof_refs, tuple)
        or len(inputs.transition_necessity_proof_refs) != len(targets)
        or any(not isinstance(ref, str) or not ref.strip()
               for ref in inputs.transition_necessity_proof_refs)
    ):
        issues.append("ECOLOGICAL_RELATION_TRANSITION_NECESSITY_PROOFS_REQUIRED")

    if inputs.kind in {
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
    }:
        require("environment_parameter_proof_ref", inputs.environment_parameter_proof_ref)
        if (
            not isinstance(inputs.environment_parameter_ref, str)
            or not inputs.environment_parameter_ref.strip()
            or inputs.environment_parameter_ref.startswith("proof:")
        ):
            issues.append("ECOLOGICAL_RELATION_ENVIRONMENT_PARAMETER_REF_INVALID")
        boundary = inputs.environment_parameter_boundary
        if not isinstance(boundary, EcologicalEnvironmentParameterBoundaryV1):
            issues.append("ECOLOGICAL_RELATION_ENVIRONMENT_PARAMETER_BOUNDARY_REQUIRED")
        else:
            issues.extend(boundary.validate())
            if (
                boundary.parameter_ref != inputs.environment_parameter_ref
                or boundary.boundary_digest != inputs.parameter_boundary_digest
                or boundary.expanded_scope_basis_digest != inputs.scope_digest
                or boundary.expanded_evidence_snapshot_digest != inputs.evidence_snapshot_digest
                or boundary.expanded_rule_snapshot_digest != inputs.domain_rule_snapshot_digest
            ):
                issues.append("ECOLOGICAL_RELATION_ENVIRONMENT_PARAMETER_BOUNDARY_INPUT_MISMATCH")
    if inputs.kind is EcologicalRelationKind.ENVIRONMENT_DERIVATION:
        require("source_core_preservation_proof_ref", inputs.source_core_preservation_proof_ref)
        require("source_non_alienation_proof_ref", inputs.source_non_alienation_proof_ref)
    elif inputs.kind is EcologicalRelationKind.ENVIRONMENT_EVOLUTION:
        frame = inputs.environment_evolution_transition_frame
        if not isinstance(frame, EcologicalEnvironmentEvolutionTransitionFrameV3):
            issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_REQUIRED")
        else:
            issues.extend(frame.validate(participants))
            if (
                not isinstance(inputs.environment_parameter_boundary, EcologicalEnvironmentParameterBoundaryV1)
                or frame.environment_parameter_boundary.body() != inputs.environment_parameter_boundary.body()
            ):
                issues.append("ECOLOGICAL_R02_TRANSITION_FRAME_BOUNDARY_MISMATCH")
        require("source_core_breakage_proof_ref", inputs.source_core_breakage_proof_ref)
        require("source_categorical_alienation_proof_ref", inputs.source_categorical_alienation_proof_ref)
        r02_core_refs = (
            inputs.environment_parameter_proof_ref,
            inputs.source_core_breakage_proof_ref,
            inputs.source_categorical_alienation_proof_ref,
        )
        frame_refs = ()
        if isinstance(frame, EcologicalEnvironmentEvolutionTransitionFrameV3):
            frame_refs = (
                frame.transition_order_proof_ref,
                *(
                    ref for item in frame.successor_proof_bindings
                    if isinstance(item, EcologicalEnvironmentEvolutionSuccessorProofBindingV1)
                    for ref in (item.identity_noninheritance_proof_ref, item.transition_necessity_proof_ref)
                ),
            )
        if (
            not isinstance(frame, EcologicalEnvironmentEvolutionTransitionFrameV3)
            or not isinstance(frame.source_transition_result, EcologicalEnvironmentEvolutionSourceTransitionResultV1)
            or frame.source_transition_result.source_core_breakage_proof_ref != inputs.source_core_breakage_proof_ref
            or frame.source_transition_result.source_category_alienation_proof_ref != inputs.source_categorical_alienation_proof_ref
            or len({ref for ref in r02_core_refs if isinstance(ref, str) and ref.startswith("proof:")}) != 3
            or set(r02_core_refs).intersection(set(frame_refs))
        ):
            issues.append("ECOLOGICAL_R02_REQUIRED_PROOF_ROLE_COLLISION")
        if inputs.target_identity_noninheritance_proof_refs:
            issues.append("ECOLOGICAL_R02_LEGACY_UNBOUND_NONINHERITANCE_REFS_NOT_ALLOWED")
        if inputs.transition_necessity_proof_refs:
            issues.append("ECOLOGICAL_R02_LEGACY_UNBOUND_NECESSITY_REFS_NOT_ALLOWED")
        if not isinstance(frame, EcologicalEnvironmentEvolutionTransitionFrameV3) or not frame.successor_proof_bindings:
            issues.append("ECOLOGICAL_RELATION_TARGET_NONINHERITANCE_PROOFS_REQUIRED")
    elif inputs.kind is EcologicalRelationKind.NECESSARY_CAUSAL_POSITION_GENERATION:
        if len(participants) != 2:
            issues.append("CAUSAL_POSITION_REQUIRES_EXACTLY_TWO_PARTICIPANTS")
        require("no_external_environment_proof_ref", inputs.no_external_environment_proof_ref)
        require("source_precedence_proof_ref", inputs.source_precedence_proof_ref)
        require("target_dependency_proof_ref", inputs.target_dependency_proof_ref)
        require("target_nonreverse_precedence_proof_ref", inputs.target_nonreverse_precedence_proof_ref)
        require("source_unique_generation_proof_ref", inputs.source_unique_generation_proof_ref)
        require(
            "target_empirical_failure_nonfalsifies_source_proof_ref",
            inputs.target_empirical_failure_nonfalsifies_source_proof_ref,
        )
    elif inputs.kind is EcologicalRelationKind.SYMBIOSIS:
        if len(participants) != 2:
            issues.append("SYMBIOSIS_REQUIRES_EXACTLY_TWO_PARTICIPANTS")
        if (
            not isinstance(inputs.mutual_necessity_proof_refs, tuple)
            or len(inputs.mutual_necessity_proof_refs) != 2
            or any(not isinstance(ref, str) or not ref.strip()
                   for ref in inputs.mutual_necessity_proof_refs)
        ):
            issues.append("SYMBIOSIS_REQUIRES_BIDIRECTIONAL_NECESSITY_PROOFS")
        require("synchronous_generation_proof_ref", inputs.synchronous_generation_proof_ref)
        require("synchronous_failure_proof_ref", inputs.synchronous_failure_proof_ref)
        require("same_logic_layer_ref", inputs.same_logic_layer_ref)
        require("same_goal_ref", inputs.same_goal_ref)
        require("same_boundary_ref", inputs.same_boundary_ref)

    invalid = any(
        issue in {
            "ECOLOGICAL_RELATION_PARTICIPANTS_INVALID",
            "CAUSAL_POSITION_REQUIRES_EXACTLY_TWO_PARTICIPANTS",
            "SYMBIOSIS_REQUIRES_EXACTLY_TWO_PARTICIPANTS",
            "ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDINGS_INVALID",
            "ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_BINDING_ORDER_INVALID",
            "ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_PROOF_COVERAGE_MISMATCH",
            "ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_PROOF_REF_DUPLICATE",
            "ECOLOGICAL_RELATION_CONSTRAINT_ELEMENT_IDENTITY_COLLISION",
        } for issue in issues
    )
    status = (
        EcologicalRelationPreconditionStatus.INVALID if invalid
        else EcologicalRelationPreconditionStatus.UNRESOLVED if issues
        else EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK
    )
    basis_digest = ""
    if participants_valid and p_id_valid and not any(
        issue.endswith("_INVALID") for issue in issues
    ):
        basis_digest = ecological_relation_precondition_basis_digest(
            participant_refs=participants,
            participant_p_id_proof_refs=p_id_refs,
            scope_digest=inputs.scope_digest,
            evidence_snapshot_digest=inputs.evidence_snapshot_digest,
            domain_rule_snapshot_digest=inputs.domain_rule_snapshot_digest,
            parameter_boundary_digest=inputs.parameter_boundary_digest,
        )
    required_refs: set[str] = set()
    # Participant P_id proofs are a separate typed identity-proof class:
    # they are carried by participant_identity_bindings and P_ID_RECEIPT
    # proof-reference nodes in the artifact. They must not be duplicated into
    # required_proof_refs, which is the exact set of local relation-obligation
    # proofs replayed by the admission gate.
    for collection in (
        inputs.relation_constraint_proof_refs,
        participant_independence_refs,
        target_independence_refs,
        inputs.transition_necessity_proof_refs,
        inputs.target_identity_noninheritance_proof_refs,
        inputs.mutual_necessity_proof_refs,
    ):
        if isinstance(collection, tuple):
            required_refs.update(
                ref for ref in collection
                if isinstance(ref, str) and ref.strip()
            )
    for binding in valid_constraint_bindings:
        required_refs.update((
            binding.constraint_proof_ref,
            binding.minimality_proof_ref,
            binding.non_substitution_proof_ref,
            *getattr(binding, "p_id_denial_proof_refs", ()),
        ))
    for value in (
        inputs.environment_parameter_proof_ref, inputs.source_core_preservation_proof_ref,
        inputs.source_non_alienation_proof_ref, inputs.source_core_breakage_proof_ref,
        inputs.source_categorical_alienation_proof_ref,
        inputs.no_external_environment_proof_ref, inputs.source_precedence_proof_ref,
        inputs.target_dependency_proof_ref, inputs.target_nonreverse_precedence_proof_ref,
        inputs.source_unique_generation_proof_ref,
        inputs.target_empirical_failure_nonfalsifies_source_proof_ref,
        inputs.synchronous_generation_proof_ref,
        inputs.synchronous_failure_proof_ref, inputs.same_logic_layer_ref,
        inputs.same_goal_ref, inputs.same_boundary_ref,
    ):
        if isinstance(value, str) and value.strip():
            required_refs.add(value)
    if inputs.kind is EcologicalRelationKind.ENVIRONMENT_EVOLUTION:
        frame = inputs.environment_evolution_transition_frame
        if isinstance(frame, EcologicalEnvironmentEvolutionTransitionFrameV3):
            if frame.transition_order_proof_ref.strip():
                required_refs.add(frame.transition_order_proof_ref)
            for item in frame.successor_proof_bindings:
                if isinstance(item, EcologicalEnvironmentEvolutionSuccessorProofBindingV1):
                    required_refs.update((item.identity_noninheritance_proof_ref, item.transition_necessity_proof_ref))
    return EcologicalRelationPreconditionResult(
        status=status,
        relation_constraint_basis_digest=basis_digest,
        required_proof_refs=tuple(sorted(required_refs)),
        issues=tuple(sorted(set(issues))),
        relation_kind=inputs.kind,
        proof_obligation_kinds=proof_obligation_kinds,
        relation_constraint_element_bindings=valid_constraint_bindings,
        environment_parameter_ref=inputs.environment_parameter_ref,
        environment_parameter_proof_ref=inputs.environment_parameter_proof_ref,
        parameter_boundary_digest=inputs.parameter_boundary_digest,
        environment_parameter_boundary=inputs.environment_parameter_boundary,
        environment_evolution_transition_frame=inputs.environment_evolution_transition_frame,
    )


def build_ecological_relation_proof_target_contract(
    preconditions: EcologicalRelationPreconditionResult,
    *,
    authority: object,
    tenant_ref: str,
    scope_id: str,
    target_ref: str,
    expected_structure_ref: str,
    semantic_version: str,
    issued_at: str,
    expires_at: str,
    ecological_relation_artifact_digest: str = "",
):
    """Create a signed ProofTargetContract bound to this exact ecological obligation set."""
    from .proof_target_contract import ProofTargetContract

    if (
        not isinstance(preconditions, EcologicalRelationPreconditionResult)
        or preconditions.status is not EcologicalRelationPreconditionStatus.READY_FOR_PROOF_CHECK
        or preconditions.relation_kind is None
        or not preconditions.relation_constraint_basis_digest
        or not preconditions.proof_obligation_kinds
        or not callable(getattr(authority, "sign", None))
    ):
        raise ValueError("ECOLOGICAL_RELATION_PROOF_TARGET_PRECONDITIONS_NOT_READY")
    return authority.sign(
        tenant_ref=tenant_ref,
        scope_id=scope_id,
        target_ref=target_ref,
        semantic_version=semantic_version,
        expected_structure_ref=expected_structure_ref,
        expected_effect="ECOLOGICAL_RELATION:" + preconditions.relation_kind.value + ":PROVEN",
        relation_constraint_assignment_digest=preconditions.proof_target_assignment_digest,
        ecological_relation_artifact_digest=ecological_relation_artifact_digest,
        required_assumption_refs=preconditions.required_proof_refs,
        issued_at=issued_at,
        expires_at=expires_at,
    )


def ecological_relation_availability(
    kind: EcologicalRelationKind,
) -> EcologicalRelationAvailability:
    """Expose per-kind semantic formalization, distinct from runtime admission.

    FORMALIZED means the relation's finite semantic contract and independent
    proof obligations are established. Admission still requires the shared
    evidence, V6 replay, persistence, coordinator and SIR gates. The reserved
    LOGICAL_ABSOLUTE_DOMAIN is never a same-rank ecological edge.
    """
    if not isinstance(kind, EcologicalRelationKind):
        raise TypeError("ECOLOGICAL_RELATION_KIND_INVALID")
    if kind is EcologicalRelationKind.LOGICAL_ABSOLUTE_DOMAIN:
        return EcologicalRelationAvailability.RESERVED_NON_OPERATIONAL
    if kind in {
        EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        EcologicalRelationKind.BOUNDARY_EXCLUSION,
        EcologicalRelationKind.BINARY_OPPOSITION,
    }:
        # R01's finite semantic contract, A10-3 counterfactual obligations,
        # schema/8 witness coverage and independent V6 proof path are now
        # formally established. Operational admission remains independently
        # fail-closed until the coordinator/SIR acceptance path succeeds.
        return EcologicalRelationAvailability.FORMALIZED
    return EcologicalRelationAvailability.DECLARED_NOT_FORMALIZED


@dataclass(frozen=True)
class RelationSemanticContract:
    kind: RelationKind
    version: str
    source_min: int
    source_max: int | None
    target_min: int
    target_max: int | None
    directed: bool
    self_reference_allowed: bool
    required_context: tuple[str, ...]
    proof_obligation_kinds: tuple[str, ...]
    semantic_status: str = "SCHEMA_ONLY"

    @property
    def contract_digest(self) -> str:
        return digest(asdict(self))


@dataclass(frozen=True)
class RelationContractResolution:
    status: RelationResolution
    contract: RelationSemanticContract | None
    issues: tuple[str, ...]
    contract_digest: str = ""


# Cardinality and context are conservative structural signatures. They do
# not define the full truth conditions, causal laws, or composition semantics.
_CONTRACTS: Mapping[RelationKind, RelationSemanticContract] = {
    RelationKind.COMPOSITION: RelationSemanticContract(
        RelationKind.COMPOSITION, RELATION_CONTRACT_VERSION, 1, None, 1, 1,
        True, False, ("composition_boundary", "whole_part_identity"),
        ("PART_WHOLE_COVERAGE", "COMPOSITION_COHERENCE"),
    ),
    RelationKind.SUBORDINATION: RelationSemanticContract(
        RelationKind.SUBORDINATION, RELATION_CONTRACT_VERSION, 1, 1, 1, 1,
        True, False, ("category_hierarchy",),
        ("HIERARCHY_WELL_FOUNDEDNESS", "CATEGORY_COMPATIBILITY"),
    ),
    RelationKind.DEPENDENCY: RelationSemanticContract(
        RelationKind.DEPENDENCY, RELATION_CONTRACT_VERSION, 1, None, 1, None,
        True, False, ("dependency_context",),
        ("DEPENDENCY_CLOSURE", "DEPENDENCY_CYCLE_POLICY"),
    ),
    RelationKind.CONSTRAINT: RelationSemanticContract(
        RelationKind.CONSTRAINT, RELATION_CONTRACT_VERSION, 1, None, 1, None,
        True, False, ("constraint_scope",),
        ("CONSTRAINT_APPLICABILITY", "CONSTRAINT_CONSISTENCY"),
    ),
    RelationKind.MUTUAL_EXCLUSION: RelationSemanticContract(
        RelationKind.MUTUAL_EXCLUSION, RELATION_CONTRACT_VERSION, 1, None, 1, None,
        False, False, ("exclusion_universe",),
        ("EXCLUSION_SYMMETRY", "EXCLUSION_CONSISTENCY"),
    ),
    RelationKind.EQUIVALENCE: RelationSemanticContract(
        RelationKind.EQUIVALENCE, RELATION_CONTRACT_VERSION, 1, None, 1, None,
        False, True, ("equivalence_criterion",),
        ("EQUIVALENCE_REFLEXIVITY", "EQUIVALENCE_SYMMETRY", "EQUIVALENCE_TRANSITIVITY"),
    ),
    RelationKind.SUBSTITUTION: RelationSemanticContract(
        RelationKind.SUBSTITUTION, RELATION_CONTRACT_VERSION, 1, 1, 1, 1,
        True, False, ("substitution_context", "preserved_properties"),
        ("SUBSTITUTION_ADMISSIBILITY", "PROPERTY_PRESERVATION"),
    ),
    RelationKind.MAPPING: RelationSemanticContract(
        RelationKind.MAPPING, RELATION_CONTRACT_VERSION, 1, None, 1, None,
        True, False, ("mapping_domain", "mapping_codomain"),
        ("MAPPING_TOTALITY", "MAPPING_FUNCTIONALITY"),
    ),
    RelationKind.COOPERATION: RelationSemanticContract(
        RelationKind.COOPERATION, RELATION_CONTRACT_VERSION, 2, None, 1, None,
        False, False, ("shared_goal_or_task",),
        ("COOPERATION_PARTICIPATION", "GOAL_COMPATIBILITY"),
    ),
    RelationKind.COMPETITION: RelationSemanticContract(
        RelationKind.COMPETITION, RELATION_CONTRACT_VERSION, 2, None, 1, None,
        False, False, ("shared_resource_or_goal",),
        ("COMPETITION_PARTICIPATION", "RESOURCE_CONTENTION"),
    ),
    RelationKind.CAUSALITY: RelationSemanticContract(
        RelationKind.CAUSALITY, RELATION_CONTRACT_VERSION, 1, 1, 1, 1,
        True, False, ("causal_model", "temporal_or_mechanistic_basis"),
        ("CAUSAL_DIRECTION", "CAUSAL_IDENTIFICATION", "COUNTERFACTUAL_OR_MECHANISTIC_SUPPORT"),
    ),
    RelationKind.TEMPORAL: RelationSemanticContract(
        RelationKind.TEMPORAL, RELATION_CONTRACT_VERSION, 1, 1, 1, 1,
        True, False, ("time_scale", "temporal_reference"),
        ("TEMPORAL_ORDER_CONSISTENCY", "INTERVAL_COMPATIBILITY"),
    ),
    RelationKind.SPATIAL: RelationSemanticContract(
        RelationKind.SPATIAL, RELATION_CONTRACT_VERSION, 1, 1, 1, 1,
        False, True, ("coordinate_or_topological_frame",),
        ("SPATIAL_FRAME_COMPATIBILITY", "SPATIAL_RELATION_CONSISTENCY"),
    ),
}


def resolve_relation_contract(
    relation_type: str,
    *,
    source_refs: tuple[str, ...],
    target_refs: tuple[str, ...],
    scope_id: str,
    assertion_scope_id: str,
    context: Mapping[str, object] | None = None,
) -> RelationContractResolution:
    """Resolve a relation's typed schema; never upgrades schema to semantic proof."""
    try:
        kind = RelationKind(relation_type)
    except (TypeError, ValueError):
        return RelationContractResolution(
            RelationResolution.UNKNOWN_KIND, None,
            ("RELATION_KIND_UNREGISTERED",),
        )
    contract = _CONTRACTS[kind]
    issues: list[str] = []
    if assertion_scope_id != scope_id:
        issues.append("RELATION_SCOPE_MISMATCH")
    if not isinstance(source_refs, tuple) or not isinstance(target_refs, tuple):
        issues.append("RELATION_ENDPOINTS_MUST_BE_TUPLES")
    else:
        if not contract.source_min <= len(source_refs) or (
            contract.source_max is not None and len(source_refs) > contract.source_max
        ):
            issues.append("RELATION_SOURCE_CARDINALITY_INVALID")
        if not contract.target_min <= len(target_refs) or (
            contract.target_max is not None and len(target_refs) > contract.target_max
        ):
            issues.append("RELATION_TARGET_CARDINALITY_INVALID")
        if any(not isinstance(ref, str) or not ref.strip() for ref in (*source_refs, *target_refs)):
            issues.append("RELATION_ENDPOINT_REFERENCE_INVALID")
        if len(set(source_refs)) != len(source_refs) or len(set(target_refs)) != len(target_refs):
            issues.append("RELATION_ENDPOINT_DUPLICATE")
        if not contract.self_reference_allowed and set(source_refs) & set(target_refs):
            issues.append("RELATION_SELF_REFERENCE_FORBIDDEN")
    supplied_context = context or {}
    for key in contract.required_context:
        if key not in supplied_context or supplied_context[key] is None or supplied_context[key] == "":
            issues.append("RELATION_CONTEXT_REQUIRED:" + key)
    if issues:
        return RelationContractResolution(
            RelationResolution.SCOPE_MISMATCH if "RELATION_SCOPE_MISMATCH" in issues
            else RelationResolution.INVALID_SIGNATURE,
            contract, tuple(sorted(set(issues))), contract.contract_digest,
        )
    return RelationContractResolution(
        RelationResolution.RESOLVED_SCHEMA_ONLY, contract, (),
        contract.contract_digest,
    )
