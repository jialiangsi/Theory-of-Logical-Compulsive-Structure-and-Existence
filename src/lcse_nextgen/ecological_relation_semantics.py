"""Bounded finite semantic verifiers for selected ecological relation kinds.

Boundary exclusion and binary opposition are publicly formalized within their
closed, frozen OpenDomain object universe. R01 is accepted/frozen and R02 has a
candidate evaluator under engineering acceptance; public availability and
admission remain fail-closed until each relation work unit is accepted. Other
relation kinds remain explicitly inconclusive.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from enum import Enum
from typing import Any, Mapping
from types import SimpleNamespace

from .eag_ps import digest
from .model import FourValue
from .relation_semantics import (
    EcologicalEnvironmentParameterBoundaryV1,
    EcologicalEnvironmentEvolutionTransitionFrameV2,
    EcologicalEnvironmentEvolutionTransitionFrameV3,
    EcologicalSourceCategoryAlienationWitnessV1,
    EcologicalRelationAvailability,
    EcologicalRelationKind,
    EcologicalRelationConstraint,
    EcologicalRelationConstraintElementProofInputV2,
    ecological_relation_availability,
    ecological_relation_proof_obligation_kinds,
)
from .ecological_relation_replay import (
    EcologicalRelationObligationWitnessEntryV1,
    EcologicalRelationObligationWitnessManifestV1,
    EcologicalRelationObligationWitnessManifestV2,
    EcologicalRelationSemanticBindingV1,
)

SEMANTICS_VERSION = "LCSE-ECOLOGICAL-RELATION-SEM/0.1.0"
BOUNDARY_RULE_REF = "rule:lcse.ecological.boundary-exclusion.finite-extensional/0.1.0"
BINARY_RULE_REF = "rule:lcse.ecological.binary-opposition.closed-complement/0.1.0"


class EcologicalRelationSemanticStatus(str, Enum):
    """Four-way relation judgment; REJECTED is a checked refutation, not missing evidence."""

    PROVEN = "PROVEN"
    REJECTED = "REJECTED"
    CONFLICT = "CONFLICT"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass(frozen=True)
class EcologicalRelationSemanticResult:
    status: EcologicalRelationSemanticStatus
    semantics_version: str
    rule_ref: str
    proof_digest: str
    participant_extensions: tuple[tuple[str, tuple[str, ...]], ...] = ()
    intersection_refs: tuple[str, ...] = ()
    uncovered_refs: tuple[str, ...] = ()
    issues: tuple[str, ...] = ()

@dataclass(frozen=True)
class EcologicalEnvironmentDenialWitnessV1:
    """Counterfactual P_id witness: denying one derived target falsifies A's core."""

    source_ref: str
    target_ref: str
    parameter_ref: str
    boundary_digest: str
    counterfactual_scope_digest: str
    counterfactual_evidence_snapshot_digest: str
    candidate_language_digest: str
    selected_predicate_refs: tuple[str, ...]
    universe: tuple[str, ...]
    truth_table: tuple[tuple[str, tuple[tuple[str, FourValue], ...]], ...]
    denial_evidence_refs: tuple[str, ...]
    witness_digest: str
    counterfactual_contract_ref: str = ""
    counterfactual_projection_digest: str = ""

    def payload(self) -> dict[str, Any]:
        payload = {
            "schema": "lcse-ecological-environment-denial-witness/1",
            "source_ref": self.source_ref,
            "target_ref": self.target_ref,
            "parameter_ref": self.parameter_ref,
            "boundary_digest": self.boundary_digest,
            "counterfactual_scope_digest": self.counterfactual_scope_digest,
            "counterfactual_evidence_snapshot_digest": self.counterfactual_evidence_snapshot_digest,
            "candidate_language_digest": self.candidate_language_digest,
            "selected_predicate_refs": list(self.selected_predicate_refs),
            "universe": list(self.universe),
            "truth_table": [
                [candidate_ref, [[object_ref, value.value] for object_ref, value in values]]
                for candidate_ref, values in self.truth_table
            ],
            "denial_evidence_refs": list(self.denial_evidence_refs),
        }
        # Optional extension preserves the digest of previously issued /1 bodies.
        if self.counterfactual_contract_ref:
            payload["counterfactual_contract_ref"] = self.counterfactual_contract_ref
        if self.counterfactual_projection_digest:
            payload["counterfactual_projection_digest"] = self.counterfactual_projection_digest
        return payload

    def body(self) -> dict[str, Any]:
        return {**self.payload(), "witness_digest": self.witness_digest}

    @classmethod
    def create(cls, **values):
        provisional = cls(**values, witness_digest="")
        return cls(**values, witness_digest=digest(provisional.payload()))

    @classmethod
    def from_body(cls, value: Any) -> "EcologicalEnvironmentDenialWitnessV1 | None":
        if not isinstance(value, Mapping) or value.get("schema") != "lcse-ecological-environment-denial-witness/1":
            return None
        try:
            truth_table = tuple(
                (
                    candidate_ref,
                    tuple((object_ref, _four(raw_value)) for object_ref, raw_value in rows),
                )
                for candidate_ref, rows in value["truth_table"]
            )
            if any(
                not isinstance(parsed, FourValue)
                for _, rows in truth_table for _, parsed in rows
            ):
                return None
            witness = cls(
                source_ref=value["source_ref"],
                target_ref=value["target_ref"],
                parameter_ref=value["parameter_ref"],
                boundary_digest=value["boundary_digest"],
                counterfactual_scope_digest=value["counterfactual_scope_digest"],
                counterfactual_evidence_snapshot_digest=value["counterfactual_evidence_snapshot_digest"],
                candidate_language_digest=value["candidate_language_digest"],
                selected_predicate_refs=tuple(value["selected_predicate_refs"]),
                universe=tuple(value["universe"]),
                truth_table=truth_table,
                denial_evidence_refs=tuple(value["denial_evidence_refs"]),
                witness_digest=value["witness_digest"],
                counterfactual_contract_ref=value.get("counterfactual_contract_ref", ""),
                counterfactual_projection_digest=value.get("counterfactual_projection_digest", ""),
            )
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):
            return None
        return witness

    def validate(self) -> tuple[str, ...]:
        issues = []
        for name, value in (
            ("SOURCE", self.source_ref), ("TARGET", self.target_ref),
            ("PARAMETER", self.parameter_ref),
        ):
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_" + name + "_REF_INVALID")
        for name, value in (
            ("BOUNDARY", self.boundary_digest),
            ("SCOPE", self.counterfactual_scope_digest),
            ("EVIDENCE", self.counterfactual_evidence_snapshot_digest),
            ("CANDIDATE_LANGUAGE", self.candidate_language_digest),
        ):
            if not isinstance(value, str) or len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value):
                issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_" + name + "_DIGEST_INVALID")
        if (
            bool(self.counterfactual_contract_ref) != bool(self.counterfactual_projection_digest)
            or (
                self.counterfactual_contract_ref
                and (
                    not isinstance(self.counterfactual_contract_ref, str)
                    or not self.counterfactual_contract_ref.strip()
                    or any(ch.isspace() or ord(ch) < 32 for ch in self.counterfactual_contract_ref)
                )
            )
            or (
                self.counterfactual_projection_digest
                and (
                    not isinstance(self.counterfactual_projection_digest, str)
                    or len(self.counterfactual_projection_digest) != 64
                    or any(ch not in "0123456789abcdef" for ch in self.counterfactual_projection_digest)
                )
            )
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_COUNTERFACTUAL_PROJECTION_BINDING_INVALID")
        if (
            not isinstance(self.selected_predicate_refs, tuple)
            or not self.selected_predicate_refs
            or len(set(self.selected_predicate_refs)) != len(self.selected_predicate_refs)
            or any(not isinstance(item, str) or not item for item in self.selected_predicate_refs)
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_SELECTED_PREDICATES_INVALID")
        if (
            not isinstance(self.universe, tuple) or not self.universe
            or self.universe != tuple(sorted(set(self.universe)))
            or any(not isinstance(item, str) or not item for item in self.universe)
            or self.source_ref not in self.universe or self.target_ref in self.universe
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_UNIVERSE_INVALID")
        if (
            not isinstance(self.truth_table, tuple)
            or tuple(item[0] for item in self.truth_table) != self.selected_predicate_refs
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_INVALID")
        else:
            source_values = []
            for candidate_ref, rows in self.truth_table:
                if (
                    not isinstance(rows, tuple)
                    or tuple(item[0] for item in rows) != self.universe
                    or any(not isinstance(value, FourValue) for _, value in rows)
                ):
                    issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_INVALID")
                    break
                source_values.append(dict(rows)[self.source_ref])
            if not issues and any(value is FourValue.CONFLICT for value in source_values):
                issues.extend((
                    "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_NOT_CLOSED",
                    "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_CONFLICT",
                ))
            elif not issues and any(value is FourValue.UNKNOWN for value in source_values):
                issues.extend((
                    "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_NOT_CLOSED",
                    "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_UNKNOWN",
                ))
            if not issues and not any(value is FourValue.FALSE for value in source_values):
                issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_DOES_NOT_BREAK_SOURCE_P_ID")
        if (
            not isinstance(self.denial_evidence_refs, tuple)
            or not self.denial_evidence_refs
            or self.denial_evidence_refs != tuple(sorted(set(self.denial_evidence_refs)))
            or any(not isinstance(item, str) or not item for item in self.denial_evidence_refs)
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_EVIDENCE_REFS_INVALID")
        if (
            not isinstance(self.witness_digest, str)
            or len(self.witness_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in self.witness_digest)
            or self.witness_digest != digest(self.payload())
        ):
            issues.append("ECOLOGICAL_ENVIRONMENT_DENIAL_WITNESS_DIGEST_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalRelationElementDenialWitnessV1:
    """Typed A10-3 witness: deny one R(S_n) element while retaining the CA participant."""

    source_ref: str
    ca_participant_ref: str
    relation_ref: str
    denied_constraint_ref: str
    parameter_ref: str
    boundary_digest: str
    counterfactual_scope_digest: str
    counterfactual_evidence_snapshot_digest: str
    counterfactual_relation_constraint_basis_digest: str
    counterfactual_relation_basis_digest: str
    counterfactual_contract_ref: str
    counterfactual_projection_digest: str
    candidate_language_digest: str
    selected_predicate_refs: tuple[str, ...]
    universe: tuple[str, ...]
    truth_table: tuple[tuple[str, tuple[tuple[str, FourValue], ...]], ...]
    denial_evidence_refs: tuple[str, ...]
    witness_digest: str

    def payload(self) -> dict[str, Any]:
        return {
            "schema": "lcse-ecological-relation-element-denial-witness/1",
            "source_ref": self.source_ref,
            "target_ref": self.ca_participant_ref,
            "ca_participant_ref": self.ca_participant_ref,
            "relation_ref": self.relation_ref,
            "denied_constraint_ref": self.denied_constraint_ref,
            "parameter_ref": self.parameter_ref,
            "boundary_digest": self.boundary_digest,
            "counterfactual_scope_digest": self.counterfactual_scope_digest,
            "counterfactual_evidence_snapshot_digest": self.counterfactual_evidence_snapshot_digest,
            "counterfactual_relation_constraint_basis_digest":
                self.counterfactual_relation_constraint_basis_digest,
            "counterfactual_relation_basis_digest": self.counterfactual_relation_basis_digest,
            "counterfactual_contract_ref": self.counterfactual_contract_ref,
            "counterfactual_projection_digest": self.counterfactual_projection_digest,
            "candidate_language_digest": self.candidate_language_digest,
            "selected_predicate_refs": list(self.selected_predicate_refs),
            "universe": list(self.universe),
            "truth_table": [
                [candidate_ref, [[object_ref, value.value] for object_ref, value in rows]]
                for candidate_ref, rows in self.truth_table
            ],
            "denial_evidence_refs": list(self.denial_evidence_refs),
        }

    def body(self) -> dict[str, Any]:
        return {**self.payload(), "witness_digest": self.witness_digest}

    @classmethod
    def create(cls, **values):
        provisional = cls(**values, witness_digest="")
        return cls(**values, witness_digest=digest(provisional.payload()))

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if (
            not isinstance(self.source_ref, str) or not self.source_ref.startswith("object:")
            or not isinstance(self.ca_participant_ref, str)
            or self.ca_participant_ref != self.source_ref
            or not isinstance(self.relation_ref, str) or not self.relation_ref.startswith("relation:")
            or not isinstance(self.denied_constraint_ref, str)
            or not self.denied_constraint_ref.startswith("constraint:")
            or not isinstance(self.parameter_ref, str) or not self.parameter_ref.strip()
        ):
            issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_IDENTITY_BINDING_INVALID")
        for name, value in (
            ("BOUNDARY", self.boundary_digest),
            ("SCOPE", self.counterfactual_scope_digest),
            ("EVIDENCE", self.counterfactual_evidence_snapshot_digest),
            ("RELATION_CONSTRAINT_BASIS", self.counterfactual_relation_constraint_basis_digest),
            ("RELATION_BASIS", self.counterfactual_relation_basis_digest),
            ("PROJECTION", self.counterfactual_projection_digest),
            ("CANDIDATE_LANGUAGE", self.candidate_language_digest),
        ):
            if not isinstance(value, str) or len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value):
                issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_" + name + "_DIGEST_INVALID")
        if (
            not isinstance(self.counterfactual_contract_ref, str)
            or not self.counterfactual_contract_ref.startswith("ps-identity-contract-sha256:")
            or not self.counterfactual_contract_ref.strip()
        ):
            issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_CONTRACT_REF_INVALID")
        if (
            not isinstance(self.selected_predicate_refs, tuple)
            or not self.selected_predicate_refs
            or self.selected_predicate_refs != tuple(sorted(set(self.selected_predicate_refs)))
            or any(not isinstance(item, str) or not item for item in self.selected_predicate_refs)
        ):
            issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_SELECTED_PREDICATES_INVALID")
        if (
            not isinstance(self.universe, tuple) or not self.universe
            or self.universe != tuple(sorted(set(self.universe)))
            or any(not isinstance(item, str) or not item.startswith("object:") for item in self.universe)
            or self.source_ref not in self.universe
            or self.ca_participant_ref not in self.universe
        ):
            issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_UNIVERSE_INVALID")
        if (
            not isinstance(self.truth_table, tuple)
            or tuple(item[0] for item in self.truth_table) != self.selected_predicate_refs
        ):
            issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_TRUTH_TABLE_INVALID")
        else:
            participant_values = []
            for candidate_ref, rows in self.truth_table:
                if (
                    not isinstance(rows, tuple)
                    or tuple(item[0] for item in rows) != self.universe
                    or any(not isinstance(value, FourValue) for _, value in rows)
                ):
                    issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_TRUTH_TABLE_INVALID")
                    break
                participant_values.append(
                    dict(rows).get(self.ca_participant_ref, FourValue.UNKNOWN)
                )
            if not issues and any(value is FourValue.CONFLICT for value in participant_values):
                issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_TRUTH_TABLE_CONFLICT")
            elif not issues and any(value is FourValue.UNKNOWN for value in participant_values):
                issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_TRUTH_TABLE_UNKNOWN")
            elif not issues and not any(value is FourValue.FALSE for value in participant_values):
                issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_DOES_NOT_BREAK_CA_P_ID")
        if (
            not isinstance(self.denial_evidence_refs, tuple)
            or not self.denial_evidence_refs
            or self.denial_evidence_refs != tuple(sorted(set(self.denial_evidence_refs)))
            or any(not isinstance(item, str) or not item for item in self.denial_evidence_refs)
        ):
            issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_EVIDENCE_REFS_INVALID")
        if (
            not isinstance(self.witness_digest, str)
            or len(self.witness_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in self.witness_digest)
            or self.witness_digest != digest(self.payload())
        ):
            issues.append("ECOLOGICAL_ELEMENT_DENIAL_WITNESS_DIGEST_INVALID")
        return tuple(sorted(set(issues)))


def _four(value: Any) -> FourValue | None:
    if isinstance(value, FourValue):
        return value
    if isinstance(value, str):
        try:
            return FourValue(value.upper())
        except ValueError:
            return None
    if isinstance(value, (tuple, list)) and len(value) == 2:
        return {
            (True, False): FourValue.TRUE,
            (False, True): FourValue.FALSE,
            (False, False): FourValue.UNKNOWN,
            (True, True): FourValue.CONFLICT,
        }.get(tuple(bool(item) for item in value))
    return None


def _strings(value: Any) -> tuple[str, ...] | None:
    if not isinstance(value, (tuple, list)):
        return None
    if any(not isinstance(item, str) or not item for item in value):
        return None
    return tuple(value)


def _make_result(
    status: EcologicalRelationSemanticStatus,
    rule_ref: str,
    constraint: EcologicalRelationConstraint,
    scope_snapshot: Any,
    evidence_snapshot_digest: str,
    *,
    extensions: tuple[tuple[str, tuple[str, ...]], ...] = (),
    intersection: tuple[str, ...] = (),
    uncovered: tuple[str, ...] = (),
    issues: tuple[str, ...] = (),
    proof_context: Mapping[str, Any] | None = None,
) -> EcologicalRelationSemanticResult:
    body = {
        "status": status.value,
        "semantics_version": SEMANTICS_VERSION,
        "rule_ref": rule_ref,
        "relation_ref": constraint.relation_ref,
        "relation_kind": getattr(constraint.relation_kind, "value", constraint.relation_kind),
        "scope_digest": scope_snapshot.scope_digest,
        "object_domain_digest": scope_snapshot.object_domain.snapshot_digest,
        "evidence_snapshot_digest": evidence_snapshot_digest,
        "participant_extensions": extensions,
        "intersection_refs": intersection,
        "uncovered_refs": uncovered,
        "issues": issues,
        "proof_context": dict(proof_context or {}),
    }
    return EcologicalRelationSemanticResult(
        status, SEMANTICS_VERSION, rule_ref, digest(body),
        extensions, intersection, uncovered, issues,
    )


@dataclass(frozen=True)
class _ParticipantProjection:
    extension: tuple[str, ...]
    selected: tuple[str, ...]
    candidate_language_digest: str
    truth_table: tuple[tuple[str, tuple[tuple[str, FourValue], ...]], ...]
    universe: tuple[str, ...]


def _participant_projection(
    participant_ref: str,
    contract: Any,
    record: Any,
    scope_snapshot: Any,
    universe: tuple[str, ...],
    evidence_snapshot_digest: str,
) -> _ParticipantProjection | None:
    if tuple(contract.validate()) or tuple(record.validate()):
        return None
    receipt = getattr(record, "receipt", None)
    certificate = getattr(record, "certificate_payload", None)
    if receipt is None or not isinstance(certificate, Mapping):
        return None
    identity_scope = scope_snapshot.to_identity_local_scope(participant_ref)
    expected_rule_digest = dict(scope_snapshot.parameter_digests).get("rule_snapshot")
    if (
        contract.tenant_ref != scope_snapshot.tenant_ref
        or contract.scope_id != scope_snapshot.scope_id
        or contract.target_structure_ref != participant_ref
        or contract.scope_digest != identity_scope.scope_digest
        or contract.object_domain_digest != scope_snapshot.object_domain.snapshot_digest
        or contract.semantic_version != scope_snapshot.semantic_domain.semantic_version
        or contract.logic_layer_ref != scope_snapshot.logic_layer_ref
        or contract.precision_ref != scope_snapshot.semantic_domain.precision_ref
        or contract.limiting_standard_ref != scope_snapshot.limiting_standard_ref
        or contract.application_range_ref != scope_snapshot.application_range_ref
        or contract.time_window_ref != scope_snapshot.time_window_ref
        or contract.rank_ref != scope_snapshot.rank_ref
        or contract.scope_evidence_snapshot_digest != scope_snapshot.evidence_domain.snapshot_digest
        or contract.source_evidence_snapshot_digest != evidence_snapshot_digest
        or contract.rule_snapshot_ref != scope_snapshot.rule_snapshot_ref
        or contract.rule_version != scope_snapshot.rule_version
        or contract.rule_snapshot_digest != expected_rule_digest
        or contract.candidate_language_complete is not True
        or participant_ref not in contract.target_extension
        or getattr(record, "tenant_ref", None) != scope_snapshot.tenant_ref
        or receipt.tenant_ref != scope_snapshot.tenant_ref
        or receipt.scope_id != scope_snapshot.scope_id
        or receipt.target_structure_ref != participant_ref
        or receipt.identity_contract_ref != contract.contract_ref
        or receipt.scope_digest != contract.scope_digest
        or receipt.semantic_version != contract.semantic_version
        or receipt.certificate_digest != digest(certificate)
        or receipt.source_evidence_snapshot_digest != evidence_snapshot_digest
        or receipt.scope_evidence_snapshot_digest != scope_snapshot.evidence_domain.snapshot_digest
        or receipt.rule_snapshot_ref != scope_snapshot.rule_snapshot_ref
        or receipt.rule_version != scope_snapshot.rule_version
        or receipt.rule_snapshot_digest != expected_rule_digest
        or receipt.candidate_language_ref != contract.candidate_language_ref
        or receipt.candidate_language_version != contract.candidate_language_version
        or receipt.generation_manifest_digest != (
            certificate.get("manifest", {}).get("manifest_hash")
            if isinstance(certificate.get("manifest"), Mapping) else None
        )
        or receipt.candidate_language_digest != digest({
            "language_ref": contract.candidate_language_ref,
            "language_version": contract.candidate_language_version,
            "manifest_digest": receipt.generation_manifest_digest,
            "grammar_version": (
                certificate.get("manifest", {}).get("grammar_version")
                if isinstance(certificate.get("manifest"), Mapping) else None
            ),
            "generator_ref": contract.candidate_generator_ref,
            "generator_version": contract.candidate_generator_version,
            "complete": contract.candidate_language_complete,
        })
    ):
        return None

    cert_universe = _strings(certificate.get("universe"))
    cert_target = _strings(certificate.get("target"))
    selected = _strings(certificate.get("selected"))
    candidate_ids = _strings(certificate.get("candidate_ids"))
    evidence_refs = _strings(certificate.get("evidence_refs"))
    expected_evidence_refs = tuple(sorted(
        entry.evidence_ref for entry in scope_snapshot.evidence_domain.entries
    ))
    if (
        certificate.get("schema") != "LCSE-EAG-PS-CERT/0.1.0"
        or not isinstance(certificate.get("manifest"), Mapping)
        or cert_universe != universe
        or cert_target != tuple(sorted(contract.target_extension))
        or certificate.get("scope_ref") != contract.scope_digest
        or certificate.get("anchor_ref") != scope_snapshot.anchor_ref
        or certificate.get("precision") != scope_snapshot.semantic_domain.precision_ref
        or evidence_refs != expected_evidence_refs
        or not candidate_ids
        or len(set(selected)) != len(selected)
        or len(set(candidate_ids)) != len(candidate_ids)
        or not set(selected).issubset(candidate_ids)
        or certificate.get("status") != "CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE"
        or certificate.get("generation_status") != "GENERATION_COMPLETE_WITHIN_BOUNDS"
    ):
        return None

    raw_table = certificate.get("truth_table")
    rows = tuple(raw_table.items()) if isinstance(raw_table, Mapping) else (
        tuple(raw_table) if isinstance(raw_table, (tuple, list)) else ()
    )
    table: dict[str, dict[str, FourValue]] = {}
    for row in rows:
        if not isinstance(row, (tuple, list)) or len(row) != 2:
            return None
        candidate_id, raw_values = row
        if not isinstance(candidate_id, str) or candidate_id in table:
            return None
        value_items = tuple(raw_values.items()) if isinstance(raw_values, Mapping) else (
            tuple(raw_values) if isinstance(raw_values, (tuple, list)) else ()
        )
        parsed: dict[str, FourValue] = {}
        for item in value_items:
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                return None
            object_ref, raw_value = item
            four = _four(raw_value)
            if not isinstance(object_ref, str) or object_ref in parsed or four is None:
                return None
            parsed[object_ref] = four
        if set(parsed) != set(universe):
            return None
        table[candidate_id] = parsed
    if set(table) != set(candidate_ids):
        return None

    extension: set[str] = set()
    for object_ref in universe:
        values = tuple(table[candidate][object_ref] for candidate in selected)
        if any(value is FourValue.CONFLICT for value in values):
            raise ValueError("ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_CONFLICT")
        if any(value is FourValue.UNKNOWN for value in values):
            raise ValueError("ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_UNKNOWN")
        if all(value is FourValue.TRUE for value in values):
            extension.add(object_ref)
    if extension != set(contract.target_extension):
        return None
    candidate_language_digest = getattr(receipt, "candidate_language_digest", "")
    if (
        not isinstance(candidate_language_digest, str)
        or len(candidate_language_digest) != 64
        or any(ch not in "0123456789abcdef" for ch in candidate_language_digest)
    ):
        return None
    selected_truth = tuple(
        (
            candidate_id,
            tuple((object_ref, table[candidate_id][object_ref]) for object_ref in universe),
        )
        for candidate_id in selected
    )
    return _ParticipantProjection(
        extension=tuple(sorted(extension)),
        selected=selected,
        candidate_language_digest=candidate_language_digest,
        truth_table=selected_truth,
        universe=universe,
    )


def _participant_extension(
    participant_ref: str,
    contract: Any,
    record: Any,
    scope_snapshot: Any,
    universe: tuple[str, ...],
    evidence_snapshot_digest: str,
) -> tuple[str, ...] | None:
    projection = _participant_projection(
        participant_ref, contract, record, scope_snapshot,
        universe, evidence_snapshot_digest,
    )
    return None if projection is None else projection.extension


def _projection_digest(projection: _ParticipantProjection) -> str:
    return digest({
        "extension": projection.extension,
        "selected": projection.selected,
        "candidate_language_digest": projection.candidate_language_digest,
        "universe": projection.universe,
        "truth_table": tuple(
            (
                candidate_id,
                tuple((object_ref, value.value) for object_ref, value in values),
            )
            for candidate_id, values in projection.truth_table
        ),
    })


def build_r01_obligation_witness_manifest(
    *,
    constraint: EcologicalRelationConstraint,
    scope_snapshot: Any,
    evidence_snapshot_digest: str,
    rule_snapshot_digest: str,
    environment_derivation_binding: Any,
    baseline_projection: _ParticipantProjection,
    expanded_source_projection: _ParticipantProjection,
    target_projections: Mapping[str, _ParticipantProjection],
    baseline_receipt_ref: str,
    participant_receipt_refs: Mapping[str, str],
) -> EcologicalRelationObligationWitnessManifestV1:
    """Build the finite R01 witness manifest from independently established P_id inputs.

    This constructs candidate witness facts only. The semantic verifier recomputes
    every fact from the frozen projections and checks it against the manifest.
    """
    participants = tuple(sorted(constraint.participant_refs))
    source_ref = environment_derivation_binding.source_ref
    targets = tuple(environment_derivation_binding.target_refs)
    elements = tuple(constraint.relation_constraint_element_bindings)
    element_refs = tuple(sorted(item.constraint_ref for item in elements))
    if (
        constraint.relation_kind is not EcologicalRelationKind.ENVIRONMENT_DERIVATION
        or not isinstance(baseline_projection, _ParticipantProjection)
        or not isinstance(expanded_source_projection, _ParticipantProjection)
        or not isinstance(target_projections, Mapping)
        or set(target_projections) != set(targets)
        or source_ref not in participants
        or set(participants) != {source_ref, *targets}
        or set(participant_receipt_refs) != set(participants)
        or any(not isinstance(value, str) or not value for value in participant_receipt_refs.values())
        or not baseline_receipt_ref
        or not evidence_snapshot_digest
        or not rule_snapshot_digest
    ):
        raise ValueError("ECOLOGICAL_R01_WITNESS_MANIFEST_INPUT_INVALID")
    scope_basis_digest = getattr(scope_snapshot, "relation_basis_digest", "")
    if (
        not isinstance(scope_basis_digest, str)
        or len(scope_basis_digest) != 64
        or any(char not in "0123456789abcdef" for char in scope_basis_digest)
    ):
        raise ValueError("ECOLOGICAL_R01_WITNESS_MANIFEST_SCOPE_INVALID")

    projections = {
        source_ref: expanded_source_projection,
        **dict(target_projections),
    }
    projection_digests = {
        participant_ref: _projection_digest(projection)
        for participant_ref, projection in projections.items()
    }
    extensions = {
        participant_ref: tuple(projection.extension)
        for participant_ref, projection in projections.items()
    }
    participant_receipt_pairs = [
        [participant_ref, participant_receipt_refs[participant_ref]]
        for participant_ref in participants
    ]
    participant_projection_facts = [
        [participant_ref, projection_digests[participant_ref]]
        for participant_ref in participants
    ]
    entries = []

    source_projection_facts = {
        "baseline_projection_digest": _projection_digest(baseline_projection),
        "expanded_projection_digest": projection_digests[source_ref],
        "baseline_receipt_ref": baseline_receipt_ref,
        "preserved_extension_digest": digest(list(baseline_projection.extension)),
    }
    for kind in ("SOURCE_CORE_PRESERVED", "SOURCE_NON_ALIENATION"):
        entries.append(EcologicalRelationObligationWitnessEntryV1(
            obligation_kind=kind,
            subject_ref=source_ref,
            facts=tuple(sorted(source_projection_facts.items())),
        ))

    for participant_ref in participants:
        counterpart_refs = tuple(item for item in participants if item != participant_ref)
        facts = {
            "counterpart_refs_digest": digest(list(counterpart_refs)),
            "participant_projection_digest": projection_digests[participant_ref],
            "counterpart_projection_digests_digest": digest([
                [item, projection_digests[item]] for item in counterpart_refs
            ]),
            "intersection_refs_digest": digest(sorted(
                set(extensions[participant_ref]).intersection(
                    *(set(extensions[item]) for item in counterpart_refs)
                )
            )) if counterpart_refs else digest([]),
        }
        entries.append(EcologicalRelationObligationWitnessEntryV1(
            obligation_kind="PARTICIPANT_IDENTITY_INDEPENDENCE",
            subject_ref=participant_ref,
            facts=tuple(sorted(facts.items())),
        ))

    target_projection_facts = [
        [target_ref, projection_digests[target_ref]]
        for target_ref in targets
    ]
    target_intersection_refs = sorted({
        object_ref
        for target_ref in targets
        for object_ref in set(extensions[source_ref]).intersection(extensions[target_ref])
    })
    for participant_ref in participants:
        role = "SOURCE_SIDE" if participant_ref == source_ref else "TARGET_SIDE"
        if len(targets) == 1:
            target_ref = targets[0]
            target_facts = {
                "target_projection_digest": projection_digests[target_ref],
                "intersection_refs_digest": digest(sorted(
                    set(extensions[source_ref]).intersection(extensions[target_ref])
                )),
            }
        else:
            target_facts = {
                "target_refs_digest": digest(list(targets)),
                "target_projection_digests_digest": digest(target_projection_facts),
                "intersection_refs_digest": digest(target_intersection_refs),
            }
        facts = {
            "role": role,
            "source_projection_digest": projection_digests[source_ref],
            **target_facts,
        }
        entries.append(EcologicalRelationObligationWitnessEntryV1(
            obligation_kind="TARGETS_INDEPENDENT",
            subject_ref=participant_ref,
            facts=tuple(sorted(facts.items())),
        ))

    participant_receipt_refs_digest = digest(participant_receipt_pairs)
    participant_projection_digests_digest = digest(participant_projection_facts)
    for element in elements:
        element_digest = digest({
            "constraint_ref": element.constraint_ref,
            "constraint_proof_ref": element.constraint_proof_ref,
            "minimality_proof_ref": element.minimality_proof_ref,
            "non_substitution_proof_ref": element.non_substitution_proof_ref,
        })
        base_facts = {
            "constraint_ref": element.constraint_ref,
            "constraint_element_digest": element_digest,
            "participant_identity_receipt_refs_digest": participant_receipt_refs_digest,
            "participant_projection_digests_digest": participant_projection_digests_digest,
            "remaining_element_refs_digest": digest(element.remaining_element_refs),
            "counterfactual_scope_digest": element.counterfactual_scope_digest,
            "counterfactual_evidence_snapshot_digest": element.counterfactual_evidence_snapshot_digest,
            "counterfactual_object_domain_digest": element.counterfactual_object_domain_digest,
            "counterfactual_relation_constraint_basis_digest": element.counterfactual_relation_constraint_basis_digest,
            "counterfactual_relation_basis_digest": element.counterfactual_relation_basis_digest,
            "ca_participant_refs_digest": digest(element.ca_participant_refs),
            "p_id_denial_proof_refs_digest": digest(element.p_id_denial_proof_refs),
            "p_id_denial_subject_bindings_digest": digest(element.p_id_denial_subject_bindings),
            "denial_witness_digest": element.denial_witness_digest,
            "candidate_coverage_digest": element.candidate_coverage_digest,
            "substitute_candidate_refs_digest": digest(element.substitute_candidate_refs),
            "non_substitution_witness_digest": element.non_substitution_witness_digest,
        }
        for kind, proof_role in (
            ("R_SN_DERIVED_FROM_PARTICIPANT_P_ID", "DERIVED_FROM_PARTICIPANT_P_ID"),
            ("RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED", "ESTABLISHED"),
            ("RELATION_CONSTRAINT_ELEMENTS_MINIMAL", "MINIMAL"),
            ("RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE", "NON_SUBSTITUTABLE"),
        ):
            facts = {**base_facts, "proof_role": proof_role}
            entries.append(EcologicalRelationObligationWitnessEntryV1(
                obligation_kind=kind,
                subject_ref=element.constraint_ref,
                facts=tuple(sorted(facts.items())),
            ))

    manifest = EcologicalRelationObligationWitnessManifestV1(
        relation_ref=constraint.relation_ref,
        relation_kind=constraint.relation_kind,
        scope_basis_digest=scope_basis_digest,
        evidence_snapshot_digest=evidence_snapshot_digest,
        rule_snapshot_digest=rule_snapshot_digest,
        relation_constraint_basis_digest=constraint.relation_constraint_basis_digest,
        parameter_boundary_digest=environment_derivation_binding.parameter_boundary_digest,
        source_ref=source_ref,
        participant_refs=participants,
        element_refs=element_refs,
        entries=tuple(sorted(entries, key=lambda item: (item.obligation_kind, item.subject_ref))),
    )
    issues = manifest.validate() + manifest.validate_r01_coverage()
    if issues:
        raise ValueError("ECOLOGICAL_R01_WITNESS_MANIFEST_INVALID:" + ",".join(issues))
    return manifest


def _verify_environment_denial_witness(
    attestation: Any,
    *,
    source_ref: str,
    target_ref: str,
    boundary: EcologicalEnvironmentParameterBoundaryV1,
    expanded_scope: Any,
    expanded_universe: tuple[str, ...],
    expanded_projection: _ParticipantProjection,
    relation_ref: str = "",
    counterfactual_frame: Any = None,
    witness_body: Mapping[str, Any] | None = None,
) -> tuple[bool | None, str]:
    source_scope = getattr(attestation, "source_scope_snapshot", None)
    source_evidence = getattr(attestation, "source_evidence_snapshot", None)
    source_certificate = getattr(attestation, "source_certificate", None)
    source_proof = getattr(attestation, "source_proof", None)
    source_receipt = getattr(attestation, "source_revalidation_receipt", None)
    source_replay_bundle_digest = getattr(attestation, "source_replay_bundle_digest", None)
    if source_scope is None or source_certificate is None:
        return None, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_CA_WITNESS_NOT_FORMALIZED"
    certificate_validator = getattr(source_certificate, "validate", None)
    if callable(certificate_validator) and certificate_validator():
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_CA_CERTIFICATE_INVALID"
    root_node_ref = getattr(source_certificate, "root_node_ref", "")
    nodes = tuple(getattr(source_certificate, "nodes", ()))
    roots = tuple(node for node in nodes if getattr(node, "node_ref", None) == root_node_ref)
    if len(roots) != 1:
        return None, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_CA_CERTIFICATE_ROOT_MISSING"
    output = getattr(roots[0], "output_structure", None)
    assignment = output.get("assignment") if isinstance(output, Mapping) else None
    if witness_body is not None:
        expected_witness_digest = (
            assignment.get("environment_denial_witness_digest")
            if isinstance(assignment, Mapping) else None
        )
        if expected_witness_digest != digest(dict(witness_body)):
            return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_CA_WITNESS_DIGEST_MISMATCH"
        raw_witness = dict(witness_body)
    else:
        raw_witness = assignment.get("environment_denial_witness") if isinstance(assignment, Mapping) else None
    if raw_witness is None:
        return None, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_CA_WITNESS_NOT_FORMALIZED"
    witness = EcologicalEnvironmentDenialWitnessV1.from_body(raw_witness)
    if witness is None:
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_CA_WITNESS_INVALID"
    witness_issues = witness.validate()
    if "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_CONFLICT" in witness_issues:
        return None, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_P_ID_TRUTH_TABLE_CONFLICT"
    if "ECOLOGICAL_ENVIRONMENT_DENIAL_TRUTH_TABLE_UNKNOWN" in witness_issues:
        return None, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_P_ID_TRUTH_TABLE_NOT_CLOSED_UNKNOWN"
    if witness_issues:
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_CA_WITNESS_INVALID"

    # The source proof's own scope and the counterfactual environment frame
    # are different typed objects. The former binds the LocalProofRecord and
    # target contract; the latter removes the derived target and is carried
    # in the exact V6 replay bundle. Conflating their digests creates a false
    # rejection (and would force a circular target-contract/scope digest).
    if counterfactual_frame is not None:
        frame_validator = getattr(counterfactual_frame, "validate", None)
        counterfactual_scope = getattr(counterfactual_frame, "scope_snapshot", None)
        counterfactual_evidence = getattr(counterfactual_frame, "evidence_snapshot", None)
        source_revalidation_scope = getattr(
            attestation, "source_revalidation_scope", None,
        )
        source_scope_snapshot = getattr(
            attestation, "source_scope_snapshot", None,
        )
        source_revalidation_snapshot_ref = getattr(
            source_revalidation_scope, "open_domain_scope_snapshot_ref", "",
        )
        expected_frame_base_scope_digest = (
            source_revalidation_snapshot_ref.removeprefix(
                "open-domain-scope-sha256:"
            )
            if isinstance(source_revalidation_snapshot_ref, str)
            and source_revalidation_snapshot_ref.startswith(
                "open-domain-scope-sha256:"
            )
            else getattr(expanded_scope, "scope_digest", None)
        )
        if (
            not callable(frame_validator) or frame_validator()
            or getattr(counterfactual_frame, "relation_ref", None) != relation_ref
            or getattr(counterfactual_frame, "denied_target_ref", None) != target_ref
            or getattr(counterfactual_frame, "base_scope_digest", None)
                != expected_frame_base_scope_digest
            or (
                source_scope_snapshot is not None
                and getattr(source_scope_snapshot, "relation_basis_digest", None)
                    != getattr(expanded_scope, "relation_basis_digest", None)
            )
        ):
            return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_FRAME_BINDING_INVALID"
    else:
        # Legacy source attestations may carry the counterfactual scope
        # directly. A local-proof attestation whose proof scope differs must
        # supply the frame from its V6 input bundle; missing data is UNKNOWN.
        counterfactual_scope = source_scope
        counterfactual_evidence = source_evidence
        if getattr(counterfactual_scope, "scope_digest", None) != witness.counterfactual_scope_digest:
            return None, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_FRAME_NOT_AVAILABLE"

    if (
        witness.source_ref != source_ref
        or witness.target_ref != target_ref
        or witness.parameter_ref != boundary.parameter_ref
        or witness.boundary_digest != boundary.boundary_digest
        or witness.counterfactual_scope_digest != getattr(counterfactual_scope, "scope_digest", None)
        or (
            counterfactual_evidence is not None
            and witness.counterfactual_evidence_snapshot_digest
                != getattr(counterfactual_evidence, "snapshot_digest", None)
        )
        or witness.candidate_language_digest != expanded_projection.candidate_language_digest
        or witness.selected_predicate_refs != expanded_projection.selected
    ):
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_CA_WITNESS_BINDING_MISMATCH"
    domain = getattr(counterfactual_scope, "object_domain", None)
    closure = getattr(getattr(domain, "closure_status", None), "value", getattr(domain, "closure_status", None))
    denial_universe = tuple(sorted(
        item.object_ref for item in getattr(domain, "entries", ())
    ))
    expected_universe = tuple(sorted(set(expanded_universe) - {target_ref}))
    if closure != "CLOSED_PROVEN" or not getattr(domain, "closure_certificate_ref", ""):
        return None, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_SCOPE_NOT_CLOSED"
    if (
        denial_universe != expected_universe
        or witness.universe != denial_universe
        or source_ref not in denial_universe
        or target_ref in denial_universe
    ):
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_TARGET_NOT_DENIED"
    expanded_entries = {
        item.object_ref: item for item in getattr(expanded_scope.object_domain, "entries", ())
    }
    denial_entries = {item.object_ref: item for item in getattr(domain, "entries", ())}
    if any(denial_entries.get(ref) != expanded_entries.get(ref) for ref in expected_universe):
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_EXISTING_OBJECT_MUTATED"
    for name in ("inclusion_rule_ref", "exclusion_rule_refs", "source_scope_id"):
        if getattr(domain, name, None) != getattr(expanded_scope.object_domain, name, None):
            return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_OBJECT_DOMAIN_RULE_DRIFT"
    if tuple(counterfactual_scope.semantic_domain.bindings) != tuple(expanded_scope.semantic_domain.bindings):
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_SEMANTIC_BINDING_DRIFT"
    expanded_evidence_refs = {
        item.evidence_ref for item in getattr(expanded_scope.evidence_domain, "entries", ())
    }
    denial_evidence_domain_refs = {
        item.evidence_ref for item in getattr(counterfactual_scope.evidence_domain, "entries", ())
    }
    source_proof_evidence_refs = set(
        getattr(source_proof, "evidence_refs", ())
    )
    # A target-denial frame is a source-local counterfactual projection, not
    # a byte-for-byte copy of every unrelated expanded-environment evidence
    # item. It must retain the exact evidence closure used by the independently
    # replayed source proof and denial witness, and may not introduce evidence
    # outside the expanded frame plus those explicit proof-bound refs.
    if not source_proof_evidence_refs.issubset(denial_evidence_domain_refs):
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_SOURCE_PROOF_EVIDENCE_OUT_OF_SCOPE"
    allowed_counterfactual_evidence_refs = (
        expanded_evidence_refs
        | source_proof_evidence_refs
        | set(witness.denial_evidence_refs)
    )
    if not denial_evidence_domain_refs.issubset(allowed_counterfactual_evidence_refs):
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_EVIDENCE_OUTSIDE_BOUND_SCOPE"
    for name in (
        "tenant_ref", "scope_id", "anchor_ref", "target_ref",
        "logic_layer_ref", "limiting_standard_ref", "application_range_ref",
        "time_window_ref", "rank_ref", "rule_snapshot_ref", "rule_version",
    ):
        if getattr(counterfactual_scope, name, None) != getattr(expanded_scope, name, None):
            return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_SCOPE_ANCHOR_MISMATCH"
    if (
        counterfactual_scope.semantic_domain.semantic_version != expanded_scope.semantic_domain.semantic_version
        or counterfactual_scope.semantic_domain.precision_ref != expanded_scope.semantic_domain.precision_ref
        or counterfactual_scope.semantic_domain.precision_ref != boundary.precision_ref
        or getattr(counterfactual_scope, "identity_target_refs", ()) != (source_ref,)
    ):
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_IDENTITY_OR_PRECISION_SCOPE_MISMATCH"
    parameter_bindings = tuple(
        item for item in counterfactual_scope.semantic_domain.bindings
        if item.semantic_ref == boundary.parameter_ref
    )
    if (
        len(parameter_bindings) != 1
        or parameter_bindings[0].kind != "CONSTRAINT"
        or parameter_bindings[0].signature_digest != boundary.expanded_value_digest
    ):
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_PARAMETER_BINDING_MISMATCH"
    evidence_refs = {
        item.evidence_ref for item in getattr(counterfactual_scope.evidence_domain, "entries", ())
    }
    if not set(witness.denial_evidence_refs).issubset(evidence_refs):
        return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_DENIAL_EVIDENCE_OUT_OF_SCOPE"

    if counterfactual_evidence is not None:
        snapshot_validator = getattr(counterfactual_evidence, "validate", None)
        if callable(snapshot_validator) and snapshot_validator():
            return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_EVIDENCE_SNAPSHOT_INVALID"
        snapshot_refs = {
            getattr(item, "evidence_id", "") for item in getattr(counterfactual_evidence, "records", ())
        }
        if (
            getattr(counterfactual_evidence, "snapshot_digest", None)
                != witness.counterfactual_evidence_snapshot_digest
            or not set(witness.denial_evidence_refs).issubset(snapshot_refs)
            or not source_proof_evidence_refs.issubset(snapshot_refs)
        ):
            return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_DENIAL_EVIDENCE_OUT_OF_SCOPE"
    if source_evidence is None:
        # Typed local-proof attestations deliberately do not embed a second
        # EvidenceStoreSnapshot. The independently replayed source task binds
        # its evidence through the signed V6 receipt and the source certificate.
        receipt_status = getattr(
            getattr(source_receipt, "status", None), "value",
            getattr(source_receipt, "status", None),
        )
        proof_scope = getattr(source_proof, "scope", None)
        proof_evidence_refs = tuple(getattr(source_proof, "evidence_refs", ()))
        certificate_evidence_refs = tuple(getattr(source_certificate, "evidence_refs", ()))
        try:
            expected_local_scope_digest = source_scope.to_local_scope().scope_digest
        except (AttributeError, TypeError, ValueError):
            expected_local_scope_digest = None
        receipt_checks = {
            "source_proof_missing": source_proof is not None,
            "source_receipt_missing": source_receipt is not None,
            "receipt_not_pass": receipt_status == "PASS",
            "bundle_digest_malformed": (
                isinstance(source_replay_bundle_digest, str)
                and len(source_replay_bundle_digest) == 64
                and all(ch in "0123456789abcdef" for ch in source_replay_bundle_digest)
            ),
            "proof_ref_mismatch": (
                getattr(source_proof, "proof_ref", None)
                == getattr(source_certificate, "proof_ref", None)
            ),
            "proof_certificate_digest_mismatch": (
                getattr(source_proof, "certificate_digest", None)
                == getattr(source_certificate, "certificate_digest", None)
            ),
            "proof_scope_mismatch": (
                expected_local_scope_digest is not None
                and getattr(proof_scope, "scope_digest", None) == expected_local_scope_digest
            ),
            "proof_evidence_refs_not_canonical": (
                tuple(sorted(set(proof_evidence_refs))) == proof_evidence_refs
            ),
            "proof_certificate_evidence_refs_mismatch": (
                proof_evidence_refs == certificate_evidence_refs
            ),
            "denial_evidence_not_in_source_proof": (
                set(witness.denial_evidence_refs).issubset(proof_evidence_refs)
            ),
            "receipt_certificate_digest_mismatch": (
                getattr(source_receipt, "certificate_digest", None)
                == getattr(source_certificate, "certificate_digest", None)
            ),
            "receipt_bundle_digest_mismatch": (
                getattr(source_receipt, "input_bundle_digest", None)
                == source_replay_bundle_digest
            ),
            "receipt_evidence_refs_mismatch": (
                tuple(getattr(source_receipt, "evidence_refs", ()))
                == certificate_evidence_refs
            ),
            "receipt_dependency_refs_mismatch": (
                tuple(getattr(source_receipt, "dependency_refs", ()))
                == tuple(getattr(source_proof, "dependency_refs", ()))
            ),
            "receipt_assumption_refs_mismatch": (
                tuple(getattr(source_receipt, "assumption_refs", ()))
                == tuple(getattr(source_certificate, "assumption_refs", ()))
            ),
        }
        failed_receipt_checks = tuple(
            name for name, passed in receipt_checks.items() if not passed
        )
        if failed_receipt_checks:
            return None, (
                "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_V6_SOURCE_RECEIPT_NOT_VERIFIED:"
                + ",".join(failed_receipt_checks)
            )
        assignment = output.get("assignment") if isinstance(output, Mapping) else None
        raw_truth_table = raw_witness.get("truth_table") if isinstance(raw_witness, Mapping) else None
        if not isinstance(assignment, Mapping) or (
            assignment.get("counterfactual_scope_digest") != witness.counterfactual_scope_digest
            or assignment.get("counterfactual_evidence_snapshot_digest")
                != witness.counterfactual_evidence_snapshot_digest
            or assignment.get("counterfactual_projection_digest")
                != witness.counterfactual_projection_digest
            or (
                witness.counterfactual_contract_ref
                and assignment.get("counterfactual_contract_ref")
                    != witness.counterfactual_contract_ref
            )
            or assignment.get("counterfactual_candidate_language_digest")
                != witness.candidate_language_digest
            or assignment.get("counterfactual_selected_predicate_refs_digest")
                != digest(witness.selected_predicate_refs)
            or assignment.get("counterfactual_truth_table_digest") != digest(raw_truth_table)
        ):
            return False, "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_V6_SOURCE_OUTPUT_BINDING_MISMATCH"
    return True, ""



def _verify_environment_obligation_witness(
    artifact: Any,
    relation_certificate: Any,
    expected_payload: Mapping[str, Any],
) -> bool | None:
    """Verify one typed R01 witness against the relation proof graph.

    Schema/8 stores candidate witness facts in one typed artifact manifest.
    The ProofCertificateV2 nodes bind the manifest digest and exact subject;
    this function independently recomputes and compares the witness facts.
    Older schema/5–7 artifacts retain their historical inline witness path.
    """
    if artifact is None or relation_certificate is None:
        return None
    obligation_kind = expected_payload.get("obligation_kind")
    subject_ref = expected_payload.get("subject_ref")
    if getattr(artifact, "schema_version", "") == "lcse-ecological-relation-proof/8":
        manifest = getattr(artifact, "obligation_witness_manifest", None)
        if (
            manifest is None
            or manifest.validate()
            or manifest.validate_r01_coverage()
            or manifest.content_digest == ""
            or manifest.relation_ref != expected_payload.get("relation_ref")
            or manifest.scope_basis_digest != expected_payload.get("scope_basis_digest")
            or manifest.evidence_snapshot_digest != expected_payload.get("evidence_snapshot_digest")
            or manifest.rule_snapshot_digest != expected_payload.get("rule_snapshot_digest")
            or manifest.parameter_boundary_digest != expected_payload.get("parameter_boundary_digest")
            or manifest.source_ref != expected_payload.get("source_ref")
            or manifest.relation_constraint_basis_digest != getattr(
                artifact, "relation_constraint_basis_digest", None,
            )
            or manifest.relation_ref != getattr(artifact, "relation_ref", None)
            or manifest.relation_kind is not getattr(artifact, "relation_kind", None)
            or manifest.participant_refs != getattr(artifact, "participant_refs", ())
        ):
            return False
        if (
            "relation_constraint_basis_digest" in expected_payload
            and expected_payload.get("relation_constraint_basis_digest")
                != manifest.relation_constraint_basis_digest
        ):
            return False
        if (
            "proof_target_assignment_digest" in expected_payload
            and expected_payload.get("proof_target_assignment_digest")
                != getattr(artifact, "proof_target_assignment_digest", None)
        ):
            return False
        entries = tuple(
            item for item in manifest.entries
            if item.obligation_kind == obligation_kind and item.subject_ref == subject_ref
        )
        if len(entries) != 1:
            return None
        frame_keys = {
            "schema", "relation_ref", "scope_basis_digest",
            "evidence_snapshot_digest", "rule_snapshot_digest",
            "parameter_boundary_digest", "source_ref",
            "relation_constraint_basis_digest", "proof_target_assignment_digest",
            "obligation_kind", "subject_ref",
        }
        expected_facts = {
            key: value for key, value in expected_payload.items()
            if key not in frame_keys
        }
        if dict(entries[0].facts) != expected_facts:
            return False

        bindings = tuple(
            item for item in getattr(artifact, "obligation_bindings", ())
            if getattr(item, "obligation_kind", None) == obligation_kind
        )
        if len(bindings) != 1:
            return None
        binding = bindings[0]
        nodes = {
            getattr(node, "node_ref", None): node
            for node in getattr(relation_certificate, "nodes", ())
        }
        proof_binding_by_node = {
            getattr(item, "certificate_node_ref", None): item
            for item in getattr(artifact, "proof_reference_bindings", ())
        }
        expected_roles = {
            "PARTICIPANT_IDENTITY_INDEPENDENCE": "R01_PARTICIPANT_IDENTITY_INDEPENDENCE",
            "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": "R01_RSN_ELEMENT_ESTABLISHMENT",
            "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": "R01_RSN_ELEMENT_ESTABLISHMENT",
            "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": "R01_RSN_ELEMENT_DENIAL_COLLAPSE",
            "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": "R01_RSN_ELEMENT_NON_SUBSTITUTION",
            "SOURCE_CORE_PRESERVED": "R01_SOURCE_CORE_PRESERVATION",
            "SOURCE_NON_ALIENATION": "R01_SOURCE_NON_ALIENATION",
            "TARGETS_INDEPENDENT": "R01_TARGET_IDENTITY_INDEPENDENCE",
        }
        matches = []
        for index, node_ref in enumerate(getattr(binding, "certificate_node_refs", ())):
            node = nodes.get(node_ref)
            if node is None:
                return None
            output = getattr(node, "output_structure", None)
            assignment = output.get("assignment") if isinstance(output, Mapping) else None
            if not isinstance(assignment, Mapping):
                return None
            if output.get("effect") != "ECOLOGICAL_OBLIGATION:" + obligation_kind + ":PROVEN":
                return False
            output_digest = getattr(node, "output_digest", "")
            if output_digest != digest(output):
                return False
            if (
                assignment.get("obligation_kind") != obligation_kind
                or assignment.get("environment_obligation_witness_manifest_digest") != manifest.content_digest
                or assignment.get("environment_obligation_witness_subject_ref") != subject_ref
            ):
                continue
            input_refs = tuple(getattr(node, "input_node_refs", ()))
            first_binding = proof_binding_by_node.get(input_refs[0]) if input_refs else None
            if (
                first_binding is None
                or getattr(first_binding, "semantic_role", None) != expected_roles.get(obligation_kind)
                or getattr(first_binding, "subject_ref", None) != subject_ref
                or getattr(first_binding, "obligation_witness_manifest_digest", None) != manifest.content_digest
            ):
                return False
            expected_output = (
                binding.expected_output_digests[index]
                if index < len(getattr(binding, "expected_output_digests", ()))
                else None
            )
            if expected_output != output_digest:
                return False
            matches.append(node)
        if len(matches) != 1:
            return None if not matches else False
        return True

    # Historical inline witness path for schema/5–7.
    bindings = tuple(
        item for item in getattr(artifact, "obligation_bindings", ())
        if getattr(item, "obligation_kind", None) == obligation_kind
    )
    if len(bindings) != 1:
        return None
    binding = bindings[0]
    node_refs = tuple(getattr(binding, "certificate_node_refs", ()))
    if not node_refs:
        return None
    nodes = {
        getattr(node, "node_ref", None): node
        for node in getattr(relation_certificate, "nodes", ())
    }
    matches = []
    for node_ref in node_refs:
        node = nodes.get(node_ref)
        if node is None:
            return None
        output = getattr(node, "output_structure", None)
        if not isinstance(output, Mapping):
            return None
        if output.get("effect") != "ECOLOGICAL_OBLIGATION:" + obligation_kind + ":PROVEN":
            return False
        output_digest = getattr(node, "output_digest", "")
        if output_digest and output_digest != digest(output):
            return False
        assignment = output.get("assignment")
        if not isinstance(assignment, Mapping):
            continue
        witness = {
            key.removeprefix("environment_obligation_witness_"): value
            for key, value in assignment.items()
            if isinstance(key, str)
            and key.startswith("environment_obligation_witness_")
        }
        if (
            witness.get("obligation_kind") == obligation_kind
            and witness.get("subject_ref") == expected_payload.get("subject_ref")
        ):
            matches.append(witness)
    if not matches:
        return None
    if len(matches) != 1:
        return False
    return dict(matches[0]) == dict(expected_payload)

def _environment_derivation_root_targets_match(
    assignment: Mapping[str, Any], targets: tuple[str, ...],
) -> bool:
    """Validate the relation-root target binding without collapsing target identities.

    The plural field is canonical for new certificates. The singular field is
    retained only for the historical one-target certificate shape.
    """
    if not isinstance(assignment, Mapping) or not targets:
        return False
    plural = assignment.get("derived_structure_ids")
    singular_present = "derived_structure_id" in assignment
    if plural is not None:
        return (
            isinstance(plural, (tuple, list))
            and tuple(plural) == targets
            and not singular_present
        )
    return len(targets) == 1 and assignment.get("derived_structure_id") == targets[0]


def _verify_r01_element_denial_source(
    *,
    proof_ref: str,
    participant_ref: str,
    element: Any,
    relation_ref: str,
    constraint: EcologicalRelationConstraint,
    direct_attestations: Mapping[str, Any],
    verified_proof_refs: set[str],
    participant_identity_bindings: Mapping[str, Any],
    participant_identity_evidence: Mapping[str, tuple[Any, Any]],
) -> tuple[bool | None, str]:
    """Verify one independently replayed P_id denial for an exact R(S_n) element."""
    from .proof_certificate_v2 import (
        FINITE_RULE_NODE_KIND, P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
    )
    import json

    if proof_ref not in verified_proof_refs:
        return None, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_NOT_REPLAYED"
    attestation = direct_attestations.get(proof_ref)
    if attestation is None:
        return None, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_ATTESTATION_MISSING"
    binding = getattr(attestation, "binding", None)
    if (
        getattr(attestation, "relation_ref", None) != relation_ref
        or getattr(attestation, "parent_proof_ref", "")
        or getattr(binding, "proof_ref", None) != proof_ref
        or getattr(binding, "source_kind", None) != "LOCAL_PROOF_CERTIFICATE"
        or getattr(binding, "semantic_role", None) != "R01_PARTICIPANT_P_ID_DENIAL"
        or getattr(binding, "subject_ref", None) != participant_ref
    ):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_ROLE_SUBJECT_MISMATCH"
    attestation_validator = getattr(attestation, "validate", None)
    if callable(attestation_validator) and attestation_validator():
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_ATTESTATION_INVALID"

    identity_binding = participant_identity_bindings.get(participant_ref)
    identity_pair = participant_identity_evidence.get(participant_ref)
    if identity_binding is None or identity_pair is None:
        return None, "ECOLOGICAL_RSN_ELEMENT_P_ID_IDENTITY_BINDING_MISSING"
    # participant_identity_evidence is canonically (contract, record),
    # matching _participant_extension and the relation verifier call sites.
    identity_contract, identity_record = identity_pair

    certificate = getattr(attestation, "source_certificate", None)
    proof = getattr(attestation, "source_proof", None)
    target_contract = getattr(attestation, "source_target_contract", None)
    receipt = getattr(attestation, "source_revalidation_receipt", None)
    replay_bundle_digest = getattr(attestation, "source_replay_bundle_digest", "")
    if certificate is None or proof is None or target_contract is None or receipt is None:
        return None, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_CLOSURE_INCOMPLETE"
    certificate_validator = getattr(certificate, "validate", None)
    if callable(certificate_validator) and certificate_validator():
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_CERTIFICATE_INVALID"
    roots = tuple(
        node for node in getattr(certificate, "nodes", ())
        if getattr(node, "node_ref", None) == getattr(certificate, "root_node_ref", None)
    )
    if len(roots) != 1:
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_ROOT_INVALID"
    root = roots[0]
    output = getattr(root, "output_structure", None)
    assignment = output.get("assignment") if isinstance(output, Mapping) else None
    if (
        getattr(root, "node_kind", None) != P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
        or not isinstance(output, Mapping)
        or output.get("effect") != "P_ID_COUNTERFACTUAL_DENIAL_PROVEN"
        or output.get("structure_ref") != "structure:" + participant_ref
        or not isinstance(assignment, Mapping)
    ):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_ROOT_EFFECT_INVALID"

    identity_selected_predicates = tuple(sorted(set(
        getattr(identity_record, "certificate_payload", {}).get("selected", ())
    )))
    if (
        not identity_selected_predicates
        or assignment.get("counterfactual_selected_predicate_refs_digest")
            != digest(identity_selected_predicates)
    ):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SELECTED_PREDICATES_MISMATCH"

    expected_assignment = {
        "source_ref": participant_ref,
        "denied_target_ref": participant_ref,
        "relation_ref": relation_ref,
        "denied_constraint_ref": element.constraint_ref,
        "counterfactual_scope_digest": element.counterfactual_scope_digest,
        "counterfactual_evidence_snapshot_digest": element.counterfactual_evidence_snapshot_digest,
        "counterfactual_relation_constraint_basis_digest":
            element.counterfactual_relation_constraint_basis_digest,
        "counterfactual_relation_basis_digest": element.counterfactual_relation_basis_digest,
        "source_identity_proof_ref": identity_binding.proof_ref,
        "source_identity_scope_digest": identity_binding.identity_scope_digest,
        "source_identity_certificate_digest": identity_binding.certificate_digest,
        "source_identity_contract_ref": identity_binding.identity_contract_ref,
        "source_identity_receipt_ref": identity_binding.receipt_ref,
        "counterfactual_candidate_language_digest": identity_binding.candidate_language_digest,
    }
    if any(assignment.get(key) != value for key, value in expected_assignment.items()):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_ASSIGNMENT_MISMATCH"
    for key in (
        "counterfactual_projection_digest",
        "counterfactual_selected_predicate_refs_digest",
        "counterfactual_truth_table_digest",
        "denial_evidence_refs_digest",
        "environment_denial_witness_digest",
        "witness_digest",
        "counterfactual_contract_payload_digest",
    ):
        value = assignment.get(key)
        if (
            not isinstance(value, str) or len(value) != 64
            or any(ch not in "0123456789abcdef" for ch in value)
        ):
            return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_DIGEST_INVALID:" + key
    raw_contract_payload = assignment.get("counterfactual_contract_payload")
    if (
        not isinstance(raw_contract_payload, str)
        or digest(raw_contract_payload)
            != assignment.get("counterfactual_contract_payload_digest")
    ):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID"
    try:
        contract_payload = json.loads(raw_contract_payload)
    except (TypeError, ValueError):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID"
    if (
        not isinstance(contract_payload, Mapping)
        or contract_payload.get("target_structure_ref") != participant_ref
        # The relation element binds the full counterfactual scope snapshot;
        # the P_id contract binds the participant-local identity scope derived
        # from that snapshot. The V6 source replay validates this projection,
        # so these two scope digests must not be compared as identical values.
        or not isinstance(contract_payload.get("scope_digest"), str)
        or len(contract_payload["scope_digest"]) != 64
        or any(ch not in "0123456789abcdef" for ch in contract_payload["scope_digest"])
        or contract_payload.get("source_evidence_snapshot_digest")
            != element.counterfactual_evidence_snapshot_digest
        # The source evidence snapshot and the scope's evidence-domain
        # snapshot are distinct typed inputs. The former is carried by the
        # R(S_n) element; the latter is committed by the counterfactual scope
        # digest and independently checked by the V6 P_id source replay.
        or not isinstance(contract_payload.get("scope_evidence_snapshot_digest"), str)
        or len(contract_payload["scope_evidence_snapshot_digest"]) != 64
        or any(
            ch not in "0123456789abcdef"
            for ch in contract_payload["scope_evidence_snapshot_digest"]
        )
        or contract_payload.get("object_domain_digest")
            != element.counterfactual_object_domain_digest
        or participant_ref not in tuple(contract_payload.get("target_extension", ()))
    ):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_COUNTERFACTUAL_CONTRACT_BINDING_MISMATCH"

    input_refs = tuple(getattr(root, "input_node_refs", ()))
    input_slots = tuple(getattr(root, "input_slot_refs", ()))
    if (
        len(input_refs) != 1
        or input_slots != ("slot:p-id-counterfactual-denial:source-identity",)
    ):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_EDGE_INVALID"
    parents = tuple(
        node for node in getattr(certificate, "nodes", ())
        if getattr(node, "node_ref", None) == input_refs[0]
    )
    if len(parents) != 1:
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_IDENTITY_NODE_MISSING"
    parent_output = getattr(parents[0], "output_structure", None)
    parent_assignment = (
        parent_output.get("assignment") if isinstance(parent_output, Mapping) else None
    )
    if (
        getattr(parents[0], "node_kind", None) != FINITE_RULE_NODE_KIND
        or getattr(parents[0], "rule_ref", None)
            != "rule:lcse.ecological.proof_reference.p_id"
        or not isinstance(parent_assignment, Mapping)
        or parent_assignment.get("source_kind") != "P_ID_RECEIPT"
        or parent_assignment.get("proof_ref") != identity_binding.proof_ref
        or parent_assignment.get("participant_ref") != participant_ref
        or parent_assignment.get("source_certificate_digest") != identity_binding.certificate_digest
        or parent_assignment.get("source_contract_ref") != identity_binding.identity_contract_ref
        or parent_assignment.get("source_receipt_ref") != identity_binding.receipt_ref
        or parent_assignment.get("source_scope_digest") != identity_binding.identity_scope_digest
    ):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_IDENTITY_EDGE_MISMATCH"

    source_scope = getattr(proof, "scope", None)
    source_scope_digest = getattr(source_scope, "scope_digest", "")
    certificate_digest = getattr(certificate, "certificate_digest", "")
    root_output_digest = getattr(root, "output_digest", "")
    if (
        not source_scope_digest
        or source_scope_digest != getattr(certificate, "scope_digest", None)
        or getattr(proof, "proof_ref", None) != proof_ref
        or getattr(binding, "source_scope_digest", None) != source_scope_digest
        or getattr(binding, "source_certificate_digest", None) != certificate_digest
        or getattr(binding, "source_contract_ref", None)
            != getattr(target_contract, "contract_ref", None)
        or getattr(binding, "certificate_node_ref", None) != root.node_ref
        or getattr(binding, "rule_ref", None) != root.rule_ref
        or getattr(binding, "rule_version", None) != root.rule_version
        or getattr(binding, "rule_digest", None) != root.rule_digest
        or (
            getattr(binding, "source_root_output_digest", "")
            or getattr(binding, "expected_output_digest", None)
        ) != root_output_digest
    ):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_ATTESTATION_BINDING_MISMATCH"

    receipt_status = getattr(getattr(receipt, "status", None), "value", getattr(receipt, "status", None))
    if receipt_status != "PASS":
        return None, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_REPLAY_NOT_PASS"
    if (
        not isinstance(replay_bundle_digest, str) or len(replay_bundle_digest) != 64
        or any(ch not in "0123456789abcdef" for ch in replay_bundle_digest)
        or getattr(receipt, "input_bundle_digest", None) != replay_bundle_digest
        or getattr(receipt, "certificate_digest", None) != certificate_digest
    ):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_SOURCE_REPLAY_RECEIPT_MISMATCH"

    contract_validator = getattr(target_contract, "validate", None)
    if callable(contract_validator) and contract_validator():
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_TARGET_CONTRACT_INVALID"
    if (
        getattr(target_contract, "expected_structure_ref", None) != output.get("structure_ref")
        or getattr(target_contract, "expected_effect", None) != output.get("effect")
        or getattr(target_contract, "expected_assignment_digest", None) != digest(dict(assignment))
        or getattr(target_contract, "relation_constraint_assignment_digest", None)
            != constraint.proof_target_assignment_digest
        or tuple(getattr(target_contract, "required_identity_target_refs", ()))
            != (participant_ref,)
    ):
        return False, "ECOLOGICAL_RSN_ELEMENT_P_ID_DENIAL_TARGET_CONTRACT_BINDING_MISMATCH"
    return True, ""


def _environment_derivation_semantics(
    *,
    constraint: EcologicalRelationConstraint,
    scope_snapshot: Any,
    evidence_snapshot_digest: str,
    participant_identity_evidence: Mapping[str, tuple[Any, Any]],
    artifact: Any,
    proof_reference_attestations: tuple[Any, ...],
    verified_proof_refs: tuple[str, ...],
    verified_p_id_receipt_refs: tuple[str, ...],
    relation_certificate: Any = None,
    counterfactual_frames: tuple[Any, ...] = (),
) -> EcologicalRelationSemanticResult:
    rule_ref = "rule:lcse.ecological.environment-derivation.p-id-preservation/0.1.0"
    boundary = getattr(constraint, "environment_parameter_boundary", None)

    def result(status, issue, *, extensions=(), proof_context=None):
        return _make_result(
            status, rule_ref, constraint, scope_snapshot, evidence_snapshot_digest,
            extensions=extensions, issues=(issue,) if issue else (),
            proof_context=proof_context,
        )

    if not isinstance(boundary, EcologicalEnvironmentParameterBoundaryV1):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_PARAMETER_BOUNDARY_REQUIRED",
        )
    boundary_issues = boundary.validate()
    if boundary_issues:
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_PARAMETER_BOUNDARY_INVALID",
            proof_context={"boundary_issues": boundary_issues},
        )
    if (
        constraint.environment_parameter_ref != boundary.parameter_ref
        or constraint.parameter_boundary_digest != boundary.boundary_digest
        or not constraint.environment_parameter_proof_ref
        or constraint.environment_parameter_proof_ref not in constraint.required_proof_refs
    ):
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_PARAMETER_CONSTRAINT_BINDING_MISMATCH",
        )

    participants = tuple(constraint.participant_refs)
    if (
        len(participants) < 2
        or participants != tuple(sorted(participants))
        or len(set(participants)) != len(participants)
        or set(participant_identity_evidence) != set(participants)
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_PARTICIPANT_IDENTITY_EVIDENCE_INCOMPLETE",
        )

    attestations = tuple(
        item for item in proof_reference_attestations
        if getattr(item, "relation_ref", None) == constraint.relation_ref
    )
    environment_binding = getattr(
        artifact, "environment_derivation_binding", None,
    )
    baseline_receipt_ref = getattr(
        environment_binding, "baseline_source_receipt_ref", "",
    )
    baseline_attestation_candidates = tuple(
        item for item in attestations
        if getattr(getattr(item, "binding", None), "source_kind", None) == "P_ID_RECEIPT"
        and getattr(item, "parent_proof_ref", "")
        and (
            not baseline_receipt_ref
            or (
                getattr(
                    getattr(getattr(item, "identity_record", None), "receipt", None),
                    "receipt_ref", "",
                ) == baseline_receipt_ref
                and getattr(item.binding, "source_receipt_ref", "") in {
                    "", baseline_receipt_ref,
                }
            )
        )
    )
    # One P_ID receipt can be nested beneath multiple independently verified
    # source-proof edges. Count the underlying identity source once, while
    # rejecting any disagreement in its contract, record, receipt or
    # revocation snapshot. Older schema-5/7 artifacts lack the explicit
    # environment binding receipt ref and retain their single-baseline fallback.
    baseline_attestations_by_identity = {}
    for item in baseline_attestation_candidates:
        receipt = getattr(item.identity_record, "receipt", None)
        identity_key = (
            getattr(item.identity_contract, "contract_ref", ""),
            getattr(item.identity_record, "projection_digest", ""),
            getattr(receipt, "receipt_ref", ""),
            getattr(
                getattr(item, "identity_revocation_snapshot", None),
                "snapshot_digest", "",
            ),
        )
        baseline_attestations_by_identity.setdefault(identity_key, item)
    baseline_attestations = tuple(
        baseline_attestations_by_identity[key]
        for key in sorted(baseline_attestations_by_identity)
    )
    if len(baseline_attestations) != 1:
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_BASELINE_P_ID_ATTESTATION_NOT_UNIQUE",
        )
    baseline_attestation = baseline_attestations[0]
    source_ref = baseline_attestation.binding.participant_ref
    if source_ref not in participants:
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_BASELINE_SOURCE_NOT_A_RELATION_PARTICIPANT",
        )
    # R01 permits one or more independently identified derived targets.
    # The source remains a single baseline identity; every target is checked
    # against that same frozen environment transition and receives its own
    # counterfactual denial witness.
    targets = tuple(item for item in participants if item != source_ref)
    if not targets:
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_DERIVATION_TARGET_SET_EMPTY",
        )
    baseline_scope = getattr(baseline_attestation, "source_scope_snapshot", None)
    baseline_evidence = getattr(baseline_attestation, "source_evidence_snapshot", None)
    baseline_record = getattr(baseline_attestation, "identity_record", None)
    baseline_contract = getattr(baseline_attestation, "identity_contract", None)
    baseline_evidence_digest = getattr(baseline_evidence, "snapshot_digest", "")
    baseline_receipt_ref = getattr(
        getattr(baseline_record, "receipt", None), "receipt_ref", "",
    )
    if (
        baseline_scope is None or baseline_evidence is None
        or baseline_record is None or baseline_contract is None
        or not baseline_evidence_digest
        or baseline_receipt_ref not in set(verified_p_id_receipt_refs)
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_BASELINE_P_ID_SOURCE_NOT_VERIFIED",
        )

    baseline_domain = getattr(baseline_scope, "object_domain", None)
    expanded_domain = getattr(scope_snapshot, "object_domain", None)
    baseline_closure = getattr(getattr(baseline_domain, "closure_status", None), "value",
                               getattr(baseline_domain, "closure_status", None))
    expanded_closure = getattr(getattr(expanded_domain, "closure_status", None), "value",
                               getattr(expanded_domain, "closure_status", None))
    if (
        baseline_closure != "CLOSED_PROVEN"
        or expanded_closure != "CLOSED_PROVEN"
        or not getattr(baseline_domain, "closure_certificate_ref", "")
        or not getattr(expanded_domain, "closure_certificate_ref", "")
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_OBJECT_DOMAIN_NOT_CLOSED",
        )
    baseline_universe = tuple(sorted(item.object_ref for item in baseline_domain.entries))
    expanded_universe = tuple(sorted(item.object_ref for item in expanded_domain.entries))
    if (
        not baseline_universe or not expanded_universe
        or not set(baseline_universe).issubset(set(expanded_universe))
    ):
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_OBJECT_DOMAIN_NOT_MONOTONIC",
        )

    # Validate the non-circular boundary against both frozen scope bases and snapshots.
    baseline_rule_digest = dict(baseline_scope.parameter_digests).get("rule_snapshot")
    expanded_rule_digest = dict(scope_snapshot.parameter_digests).get("rule_snapshot")
    if (
        baseline_scope.tenant_ref != scope_snapshot.tenant_ref
        or baseline_scope.scope_id != scope_snapshot.scope_id
        or baseline_scope.anchor_ref != scope_snapshot.anchor_ref
        or baseline_scope.target_ref != scope_snapshot.target_ref
        or baseline_scope.relation_basis_digest != boundary.baseline_scope_basis_digest
        or scope_snapshot.relation_basis_digest != boundary.expanded_scope_basis_digest
        or baseline_domain.snapshot_digest != boundary.baseline_object_domain_digest
        or expanded_domain.snapshot_digest != boundary.expanded_object_domain_digest
        or baseline_evidence_digest != boundary.baseline_evidence_snapshot_digest
        or evidence_snapshot_digest != boundary.expanded_evidence_snapshot_digest
        or baseline_rule_digest != boundary.baseline_rule_snapshot_digest
        or expanded_rule_digest != boundary.expanded_rule_snapshot_digest
    ):
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_PARAMETER_BOUNDARY_SNAPSHOT_MISMATCH",
        )

    structural_anchor_fields = (
        "logic_layer_ref", "limiting_standard_ref", "application_range_ref",
        "time_window_ref", "rank_ref",
    )
    for name in structural_anchor_fields:
        if (
            getattr(baseline_scope, name, None) != getattr(scope_snapshot, name, None)
            or getattr(scope_snapshot, name, None) != getattr(boundary, name, None)
        ):
            return result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "ECOLOGICAL_ENVIRONMENT_UNRELATED_STRUCTURAL_ANCHOR_CHANGED",
            )
    if (
        baseline_scope.semantic_domain.precision_ref != scope_snapshot.semantic_domain.precision_ref
        or scope_snapshot.semantic_domain.precision_ref != boundary.precision_ref
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_PRECISION_ANCHOR_CHANGED",
        )

    baseline_parameter_bindings = tuple(
        item for item in baseline_scope.semantic_domain.bindings
        if item.semantic_ref == boundary.parameter_ref
    )
    expanded_parameter_bindings = tuple(
        item for item in scope_snapshot.semantic_domain.bindings
        if item.semantic_ref == boundary.parameter_ref
    )
    if (
        len(baseline_parameter_bindings) != 1
        or len(expanded_parameter_bindings) != 1
        or baseline_parameter_bindings[0].kind != "CONSTRAINT"
        or expanded_parameter_bindings[0].kind != "CONSTRAINT"
        or baseline_parameter_bindings[0].signature_digest != boundary.baseline_value_digest
        or expanded_parameter_bindings[0].signature_digest != boundary.expanded_value_digest
    ):
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_PARAMETER_SEMANTIC_BINDING_MISMATCH",
        )

    # Only the anchored parameter and the relation being proved may be added or changed.
    def semantic_bindings_without_exemptions(snapshot):
        return tuple(sorted(
            (
                item.semantic_ref, item.kind, item.version, item.signature_digest,
            )
            for item in snapshot.semantic_domain.bindings
            if item.semantic_ref not in {boundary.parameter_ref, constraint.relation_ref}
        ))
    if semantic_bindings_without_exemptions(baseline_scope) != semantic_bindings_without_exemptions(scope_snapshot):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_UNRELATED_SEMANTIC_BINDINGS_CHANGED",
        )

    baseline_identity_targets = set(baseline_scope.identity_target_refs) or {baseline_scope.target_ref}
    expanded_identity_targets = set(scope_snapshot.identity_target_refs) or {scope_snapshot.target_ref}
    if (
        source_ref not in baseline_identity_targets
        or not set(participants).issubset(expanded_identity_targets)
        or not set(participants).issubset(set(expanded_universe))
    ):
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_IDENTITY_TARGET_SCOPE_MISMATCH",
        )

    # The root artifact must carry every environment-derivation obligation and its
    # independently replayed proof references.
    expected_obligations = {
        "PARTICIPANT_P_ID_VALID",
        "PARTICIPANT_IDENTITY_INDEPENDENCE",
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID",
        "SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING",
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED",
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL",
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE",
        "ENVIRONMENT_PARAMETER_ANCHORED",
        "SOURCE_CORE_PRESERVED",
        "SOURCE_NON_ALIENATION",
        "TARGETS_INDEPENDENT",
        "TARGET_DENIAL_COLLAPSES_SOURCE_CORE",
    }
    if (
        artifact is None
        or getattr(artifact, "relation_ref", None) != constraint.relation_ref
        or getattr(getattr(artifact, "relation_kind", None), "value", getattr(artifact, "relation_kind", None))
            != EcologicalRelationKind.ENVIRONMENT_DERIVATION.value
        or tuple(getattr(artifact, "participant_refs", ())) != participants
        or tuple(getattr(artifact, "proof_obligation_kinds", ())) != tuple(constraint.proof_obligation_kinds)
        or set(constraint.proof_obligation_kinds) != expected_obligations
        or tuple(getattr(artifact, "required_proof_refs", ())) != tuple(constraint.required_proof_refs)
        or tuple(getattr(
            artifact, "relation_constraint_element_bindings",
            constraint.relation_constraint_element_bindings,
        )) != tuple(constraint.relation_constraint_element_bindings)
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_RELATION_PROOF_ARTIFACT_INCOMPLETE",
        )

    obligation_map = {
        item.obligation_kind: item for item in artifact.obligation_bindings
    }
    if len(obligation_map) != len(artifact.obligation_bindings) or set(obligation_map) != expected_obligations:
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_PROOF_OBLIGATION_BINDINGS_INCOMPLETE",
        )
    obligation_proof_refs = set()
    for binding in artifact.obligation_bindings:
        refs = tuple(getattr(binding, "required_proof_refs", ()))
        if (
            any(not isinstance(ref, str) or not ref.strip() for ref in refs)
            or refs != tuple(sorted(set(refs)))
        ):
            return result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "ECOLOGICAL_ENVIRONMENT_PROOF_OBLIGATION_REFERENCE_SET_INVALID",
            )
        obligation_proof_refs.update(refs)
    environment_refs = tuple(obligation_map["ENVIRONMENT_PARAMETER_ANCHORED"].required_proof_refs)
    source_core_refs = tuple(obligation_map["SOURCE_CORE_PRESERVED"].required_proof_refs)
    non_alienation_refs = tuple(obligation_map["SOURCE_NON_ALIENATION"].required_proof_refs)
    participant_independence_refs = tuple(
        obligation_map["PARTICIPANT_IDENTITY_INDEPENDENCE"].required_proof_refs
    )
    independence_refs = tuple(obligation_map["TARGETS_INDEPENDENT"].required_proof_refs)
    transition_refs = tuple(obligation_map["TARGET_DENIAL_COLLAPSES_SOURCE_CORE"].required_proof_refs)
    if (
        environment_refs != (constraint.environment_parameter_proof_ref,)
        or len(source_core_refs) != 1
        or len(non_alienation_refs) != 1
        or len(participant_independence_refs) != len(participants)
        or len(independence_refs) != len(participants)
        or set(participant_independence_refs).intersection(independence_refs)
        or len(transition_refs) != len(targets)
        or baseline_attestation.parent_proof_ref != source_core_refs[0]
        or not constraint.relation_constraint_element_bindings
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_REQUIRED_PROOF_REFERENCES_INCOMPLETE",
        )

    required_proofs = set(artifact.required_proof_refs)
    verified_proofs = set(verified_proof_refs)
    if not required_proofs.issubset(verified_proofs):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_REQUIRED_PROOF_NOT_REPLAYED",
        )
    if obligation_proof_refs != required_proofs:
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_OBLIGATION_TO_PROOF_REFERENCE_COVERAGE_MISMATCH",
        )
    direct_p_id_attestations = tuple(
        item for item in attestations
        if getattr(getattr(item, "binding", None), "source_kind", None) == "P_ID_RECEIPT"
        and not getattr(item, "parent_proof_ref", "")
    )
    direct_p_id_participants = tuple(sorted(
        getattr(item.binding, "participant_ref", "")
        for item in direct_p_id_attestations
    ))
    direct_p_id_refs = tuple(
        getattr(item.binding, "proof_ref", "") for item in direct_p_id_attestations
    )
    if (
        direct_p_id_participants != tuple(sorted(participants))
        or len(set(direct_p_id_refs)) != len(direct_p_id_refs)
        or set(direct_p_id_refs).intersection(required_proofs)
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_DIRECT_P_ID_ATTESTATION_COVERAGE_MISMATCH",
        )
    direct_attestations = {
        item.binding.proof_ref: item for item in attestations
        if not getattr(item, "parent_proof_ref", "")
        and getattr(item.binding, "source_kind", None) == "LOCAL_PROOF_CERTIFICATE"
    }
    if not required_proofs.issubset(set(direct_attestations)):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_REQUIRED_PROOF_ATTESTATION_MISSING",
        )
    if len(direct_attestations) != sum(
        1 for item in attestations
        if not getattr(item, "parent_proof_ref", "")
        and getattr(getattr(item, "binding", None), "source_kind", None) == "LOCAL_PROOF_CERTIFICATE"
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_DUPLICATE_DIRECT_PROOF_ATTESTATION",
        )
    if set(direct_attestations) != required_proofs:
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_DIRECT_PROOF_ATTESTATION_COVERAGE_MISMATCH",
        )
    if any(
        getattr(direct_attestations[proof_ref], "source_certificate", None) is None
        for proof_ref in required_proofs
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_REQUIRED_PROOF_CERTIFICATE_MISSING",
        )

    parameter_proof = direct_attestations.get(constraint.environment_parameter_proof_ref)
    parameter_certificate = getattr(parameter_proof, "source_certificate", None)
    if parameter_certificate is None:
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_PARAMETER_PROOF_CERTIFICATE_MISSING",
        )
    parameter_binding = getattr(parameter_proof, "binding", None)
    if getattr(parameter_binding, "semantic_fact_digest", ""):
        # The relation artifact carries the full canonical boundary body. The
        # source proof-reference binding commits to its digest, avoiding a
        # self-referential rule-snapshot commitment inside the source certificate.
        parameter_binding_matches = (
            getattr(parameter_binding, "semantic_role", "")
                == "R01_ENVIRONMENT_PARAMETER_ANCHOR"
            and getattr(parameter_binding, "subject_ref", "") == boundary.parameter_ref
            and getattr(parameter_binding, "semantic_fact_digest", "")
                == boundary.boundary_digest
            and artifact.environment_derivation_binding.parameter_boundary_body
                == boundary.body()
            and artifact.environment_derivation_binding.parameter_boundary_digest
                == boundary.boundary_digest
        )
    else:
        # Backward-compatible verification for schema/5–7 artifacts whose
        # source certificate embeds the full parameter-boundary body.
        root_node = next(
            (node for node in parameter_certificate.nodes
             if node.node_ref == parameter_certificate.root_node_ref),
            None,
        )
        output = getattr(root_node, "output_structure", None)
        assignment = output.get("assignment") if isinstance(output, Mapping) else None
        parameter_binding_matches = (
            isinstance(assignment, Mapping)
            and assignment.get("environment_parameter_ref") == boundary.parameter_ref
            and assignment.get("parameter_boundary_digest") == boundary.boundary_digest
            and assignment.get("environment_parameter_boundary") == boundary.body()
        )
    if not parameter_binding_matches:
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_PARAMETER_PROOF_BOUNDARY_ASSIGNMENT_MISMATCH",
        )

    # Current participant P_id evidence is direct; the baseline source P_id is
    # a separately attested nested leaf under the source-core preservation proof.
    if baseline_receipt_ref not in set(verified_p_id_receipt_refs):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_BASELINE_P_ID_RECEIPT_NOT_REPLAYED",
        )
    try:
        baseline_projection = _participant_projection(
            source_ref, baseline_contract, baseline_record, baseline_scope,
            baseline_universe, baseline_evidence_digest,
        )
        current_source_contract, current_source_record = participant_identity_evidence[source_ref]
        expanded_source_projection = _participant_projection(
            source_ref, current_source_contract, current_source_record, scope_snapshot,
            expanded_universe, evidence_snapshot_digest,
        )
        target_projections = {}
        for target_ref in targets:
            contract, record = participant_identity_evidence[target_ref]
            target_projections[target_ref] = _participant_projection(
                target_ref, contract, record, scope_snapshot,
                expanded_universe, evidence_snapshot_digest,
            )
    except ValueError as exc:
        if str(exc) == "ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_CONFLICT":
            return result(
                EcologicalRelationSemanticStatus.CONFLICT,
                "ECOLOGICAL_ENVIRONMENT_P_ID_TRUTH_TABLE_CONFLICT",
            )
        if str(exc) == "ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_UNKNOWN":
            return result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "ECOLOGICAL_ENVIRONMENT_P_ID_TRUTH_TABLE_UNKNOWN",
            )
        raise
    if baseline_projection is None or expanded_source_projection is None or any(
        value is None for value in target_projections.values()
    ):
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_P_ID_PROJECTION_INVALID",
        )
    if (
        baseline_projection.candidate_language_digest != expanded_source_projection.candidate_language_digest
        or baseline_projection.selected != expanded_source_projection.selected
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_SOURCE_P_ID_BASIS_NOT_COMPARABLE",
        )
    if baseline_projection.extension != expanded_source_projection.extension:
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_SOURCE_P_ID_EXTENSION_CHANGED",
        )
    baseline_truth = {
        candidate_id: dict(values)
        for candidate_id, values in baseline_projection.truth_table
    }
    expanded_truth = {
        candidate_id: dict(values)
        for candidate_id, values in expanded_source_projection.truth_table
    }
    for candidate_id in baseline_projection.selected:
        for object_ref in baseline_universe:
            if baseline_truth[candidate_id][object_ref] is not expanded_truth[candidate_id][object_ref]:
                return result(
                    EcologicalRelationSemanticStatus.REJECTED,
                    "ECOLOGICAL_ENVIRONMENT_SOURCE_P_ID_PREDICATE_SEMANTICS_CHANGED",
                )

    extensions = {
        source_ref: expanded_source_projection.extension,
        **{
            target_ref: projection.extension
            for target_ref, projection in target_projections.items()
        },
    }
    overlap = set()
    refs = tuple(extensions)
    for index, left_ref in enumerate(refs):
        left = set(extensions[left_ref])
        for right_ref in refs[index + 1:]:
            overlap.update(left.intersection(extensions[right_ref]))
    if overlap:
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_TARGET_IDENTITY_INHERITS_SOURCE_CORE",
            extensions=tuple((key, value) for key, value in sorted(extensions.items())),
            proof_context={"overlap_refs": tuple(sorted(overlap))},
        )

    projection_digests = {
        source_ref: _projection_digest(expanded_source_projection),
        **{
            target_ref: _projection_digest(projection)
            for target_ref, projection in target_projections.items()
        },
    }
    witness_base = {
        "schema": "lcse-ecological-environment-obligation-witness/1",
        "relation_ref": constraint.relation_ref,
        "scope_basis_digest": scope_snapshot.relation_basis_digest,
        "evidence_snapshot_digest": evidence_snapshot_digest,
        "rule_snapshot_digest": expanded_rule_digest,
        "parameter_boundary_digest": boundary.boundary_digest,
        "source_ref": source_ref,
    }

    def verify_obligation_witness(obligation_kind, subject_ref, facts):
        expected = {
            **witness_base,
            "obligation_kind": obligation_kind,
            "subject_ref": subject_ref,
            **facts,
        }
        verified = _verify_environment_obligation_witness(
            artifact, relation_certificate, expected,
        )
        if verified is None:
            return EcologicalRelationSemanticStatus.INCONCLUSIVE
        if not verified:
            return EcologicalRelationSemanticStatus.REJECTED
        return EcologicalRelationSemanticStatus.PROVEN

    # Source-core preservation and non-alienation must be tied to the exact
    # independently replayed baseline/expanded P_id projections, not just
    # represented by opaque proof-reference strings.
    source_projection_facts = {
        "baseline_projection_digest": _projection_digest(baseline_projection),
        "expanded_projection_digest": projection_digests[source_ref],
        "baseline_receipt_ref": baseline_receipt_ref,
        "preserved_extension_digest": digest(list(baseline_projection.extension)),
    }
    for obligation_kind in (
        "SOURCE_CORE_PRESERVED",
        "SOURCE_NON_ALIENATION",
    ):
        status = verify_obligation_witness(
            obligation_kind, source_ref, source_projection_facts,
        )
        if status is not EcologicalRelationSemanticStatus.PROVEN:
            return result(
                status,
                "ECOLOGICAL_ENVIRONMENT_" + obligation_kind + "_WITNESS_" + status.value,
                extensions=tuple((key, value) for key, value in sorted(extensions.items())),
            )

    # Each participant's independence proof must bind its own P_id projection
    # and every counterpart projection; the target-specific proof is separate.
    for participant_ref in participants:
        counterpart_refs = tuple(item for item in participants if item != participant_ref)
        facts = {
            "counterpart_refs_digest": digest(list(counterpart_refs)),
            "participant_projection_digest": projection_digests[participant_ref],
            "counterpart_projection_digests_digest": digest([
                [item, projection_digests[item]] for item in counterpart_refs
            ]),
            "intersection_refs_digest": digest(sorted(
                set(extensions[participant_ref]).intersection(
                    *(set(extensions[item]) for item in counterpart_refs)
                )
            )) if counterpart_refs else digest([]),
        }
        status = verify_obligation_witness(
            "PARTICIPANT_IDENTITY_INDEPENDENCE", participant_ref, facts,
        )
        if status is not EcologicalRelationSemanticStatus.PROVEN:
            return result(
                status,
                "ECOLOGICAL_ENVIRONMENT_PARTICIPANT_INDEPENDENCE_WITNESS_" + status.value,
                extensions=tuple((key, value) for key, value in sorted(extensions.items())),
            )

    target_projection_facts = [
        [target_ref, projection_digests[target_ref]]
        for target_ref in targets
    ]
    target_intersection_refs = sorted({
        object_ref
        for target_ref in targets
        for object_ref in set(extensions[source_ref]).intersection(extensions[target_ref])
    })
    for participant_ref in participants:
        role = "SOURCE_SIDE" if participant_ref == source_ref else "TARGET_SIDE"
        if len(targets) == 1:
            target_ref = targets[0]
            target_facts = {
                "target_projection_digest": projection_digests[target_ref],
                "intersection_refs_digest": digest(sorted(
                    set(extensions[source_ref]).intersection(extensions[target_ref])
                )),
            }
        else:
            target_facts = {
                "target_refs_digest": digest(list(targets)),
                "target_projection_digests_digest": digest(target_projection_facts),
                "intersection_refs_digest": digest(target_intersection_refs),
            }
        facts = {
            "role": role,
            "source_projection_digest": projection_digests[source_ref],
            **target_facts,
        }
        status = verify_obligation_witness(
            "TARGETS_INDEPENDENT", participant_ref, facts,
        )
        if status is not EcologicalRelationSemanticStatus.PROVEN:
            return result(
                status,
                "ECOLOGICAL_ENVIRONMENT_TARGET_INDEPENDENCE_WITNESS_" + status.value,
                extensions=tuple((key, value) for key, value in sorted(extensions.items())),
            )

    elements = tuple(constraint.relation_constraint_element_bindings)
    expected_element_obligation_refs = {
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": tuple(sorted(
            item.constraint_proof_ref for item in elements
        )),
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": tuple(sorted(
            item.constraint_proof_ref for item in elements
        )),
        # A10-3 minimality is not only the local element-denial proof:
        # each participant P_id denial is also required to show that removing
        # this R(S_n) element collapses the participant identity boundary.
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": tuple(sorted(
            proof_ref
            for item in elements
            for proof_ref in (
                item.minimality_proof_ref,
                *(
                    proof_ref
                    for proof_ref, _participant_ref
                    in getattr(item, "p_id_denial_subject_bindings", ())
                ),
            )
        )),
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": tuple(sorted(
            item.non_substitution_proof_ref for item in elements
        )),
    }
    for obligation_kind, expected_refs in expected_element_obligation_refs.items():
        if tuple(obligation_map[obligation_kind].required_proof_refs) != expected_refs:
            return result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "ECOLOGICAL_ENVIRONMENT_R_SN_ELEMENT_PROOF_REFERENCE_MAPPING_MISMATCH",
            )

    participant_receipt_refs = []
    for participant_ref in participants:
        _, identity_record = participant_identity_evidence[participant_ref]
        receipt_ref = getattr(getattr(identity_record, "receipt", None), "receipt_ref", "")
        if not receipt_ref or receipt_ref not in set(verified_p_id_receipt_refs):
            return result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "ECOLOGICAL_ENVIRONMENT_R_SN_PARTICIPANT_P_ID_RECEIPT_NOT_VERIFIED",
            )
        participant_receipt_refs.append([participant_ref, receipt_ref])
    participant_projection_facts = [
        [participant_ref, projection_digests[participant_ref]]
        for participant_ref in participants
    ]
    participant_identity_bindings = {
        item.participant_ref: item
        for item in getattr(artifact, "participant_identity_bindings", ())
    }
    for element in elements:
        element_digest = digest({
            "constraint_ref": element.constraint_ref,
            "constraint_proof_ref": element.constraint_proof_ref,
            "minimality_proof_ref": element.minimality_proof_ref,
            "non_substitution_proof_ref": element.non_substitution_proof_ref,
        })
        element_facts = {
            "constraint_ref": element.constraint_ref,
            "constraint_element_digest": element_digest,
            "relation_constraint_basis_digest": constraint.relation_constraint_basis_digest,
            "proof_target_assignment_digest": constraint.proof_target_assignment_digest,
            "participant_identity_receipt_refs_digest": digest(participant_receipt_refs),
            "participant_projection_digests_digest": digest(participant_projection_facts),
        }
        if getattr(artifact, "schema_version", "") in {"lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}:
            element_facts.update({
                "remaining_element_refs_digest": digest(element.remaining_element_refs),
                "counterfactual_scope_digest": element.counterfactual_scope_digest,
                "counterfactual_evidence_snapshot_digest": (
                    element.counterfactual_evidence_snapshot_digest
                ),
                "counterfactual_object_domain_digest": element.counterfactual_object_domain_digest,
                "counterfactual_relation_constraint_basis_digest": (
                    element.counterfactual_relation_constraint_basis_digest
                ),
                "counterfactual_relation_basis_digest": element.counterfactual_relation_basis_digest,
                "ca_participant_refs_digest": digest(element.ca_participant_refs),
                "p_id_denial_proof_refs_digest": digest(element.p_id_denial_proof_refs),
                "p_id_denial_subject_bindings_digest": digest(
                    element.p_id_denial_subject_bindings
                ),
                "denial_witness_digest": element.denial_witness_digest,
                "candidate_coverage_digest": element.candidate_coverage_digest,
                "substitute_candidate_refs_digest": digest(element.substitute_candidate_refs),
                "non_substitution_witness_digest": element.non_substitution_witness_digest,
            })
        for obligation_kind, proof_role in (
            ("R_SN_DERIVED_FROM_PARTICIPANT_P_ID", "DERIVED_FROM_PARTICIPANT_P_ID"),
            ("RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED", "ESTABLISHED"),
            ("RELATION_CONSTRAINT_ELEMENTS_MINIMAL", "MINIMAL"),
            ("RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE", "NON_SUBSTITUTABLE"),
        ):
            status = verify_obligation_witness(
                obligation_kind, element.constraint_ref,
                {**element_facts, "proof_role": proof_role},
            )
            if status is not EcologicalRelationSemanticStatus.PROVEN:
                return result(
                    status,
                    "ECOLOGICAL_ENVIRONMENT_" + obligation_kind + "_WITNESS_" + status.value,
                    extensions=tuple((key, value) for key, value in sorted(extensions.items())),
                )
        if getattr(artifact, "schema_version", "") in {"lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}:
            expected_remaining = tuple(sorted(
                item.constraint_ref for item in elements
                if item.constraint_ref != element.constraint_ref
            ))
            if element.remaining_element_refs != expected_remaining:
                return result(
                    EcologicalRelationSemanticStatus.REJECTED,
                    "ECOLOGICAL_RSN_ELEMENT_REMAINING_SET_MISMATCH",
                )
            if (
                element.counterfactual_object_domain_digest
                    != scope_snapshot.object_domain.snapshot_digest
                or element.counterfactual_scope_digest == scope_snapshot.scope_digest
                or element.counterfactual_evidence_snapshot_digest == evidence_snapshot_digest
                or element.counterfactual_relation_constraint_basis_digest
                    == constraint.relation_constraint_basis_digest
            ):
                return result(
                    EcologicalRelationSemanticStatus.REJECTED,
                    "ECOLOGICAL_RSN_ELEMENT_COUNTERFACTUAL_FRAME_BINDING_MISMATCH",
                )
            if (
                not element.p_id_denial_subject_bindings
                or tuple(sorted(set(
                    subject for _, subject in element.p_id_denial_subject_bindings
                ))) != element.ca_participant_refs
            ):
                return result(
                    EcologicalRelationSemanticStatus.REJECTED,
                    "ECOLOGICAL_RSN_ELEMENT_CA_SUBJECT_BINDINGS_INCOMPLETE",
                )
            for proof_ref, ca_participant_ref in element.p_id_denial_subject_bindings:
                verified, issue = _verify_r01_element_denial_source(
                    proof_ref=proof_ref,
                    participant_ref=ca_participant_ref,
                    element=element,
                    relation_ref=constraint.relation_ref,
                    constraint=constraint,
                    direct_attestations=direct_attestations,
                    verified_proof_refs=verified_proofs,
                    participant_identity_bindings=participant_identity_bindings,
                    participant_identity_evidence=participant_identity_evidence,
                )
                if verified is None:
                    return result(EcologicalRelationSemanticStatus.INCONCLUSIVE, issue)
                if not verified:
                    return result(EcologicalRelationSemanticStatus.REJECTED, issue)
    
    
    # Each derived target must have an independently replayed counterfactual
    # witness showing that denying that target falsifies at least one selected
    # source P_id predicate under the same expanded environment parameter.
    if not isinstance(counterfactual_frames, tuple):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_FRAME_SET_INVALID",
        )
    verified_denial_targets = []
    for proof_ref in transition_refs:
        attestation = direct_attestations.get(proof_ref)
        source_certificate = getattr(attestation, "source_certificate", None)
        root_ref = getattr(source_certificate, "root_node_ref", "")
        root_nodes = tuple(
            node for node in getattr(source_certificate, "nodes", ())
            if getattr(node, "node_ref", None) == root_ref
        )
        if len(root_nodes) != 1:
            return result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_CA_CERTIFICATE_ROOT_MISSING",
            )
        output = getattr(root_nodes[0], "output_structure", None)
        assignment = output.get("assignment") if isinstance(output, Mapping) else None
        if getattr(artifact, "schema_version", "") in {
            "lcse-ecological-relation-proof/5",
            "lcse-ecological-relation-proof/6",
            "lcse-ecological-relation-proof/7",
            "lcse-ecological-relation-proof/8",
        }:
            durable_binding = getattr(artifact, "environment_derivation_binding", None)
            denial_binding = next((
                item for item in getattr(durable_binding, "denial_witness_bindings", ())
                if getattr(item, "proof_ref", None) == proof_ref
            ), None)
            raw_witness = getattr(denial_binding, "witness_body", None)
        else:
            raw_witness = assignment.get("environment_denial_witness") if isinstance(assignment, Mapping) else None
        if raw_witness is None:
            return result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_CA_WITNESS_NOT_FORMALIZED",
            )
        witness = EcologicalEnvironmentDenialWitnessV1.from_body(raw_witness)
        if witness is None:
            return result(
                EcologicalRelationSemanticStatus.REJECTED,
                "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_CA_WITNESS_INVALID",
            )
        if witness.target_ref in verified_denial_targets:
            return result(
                EcologicalRelationSemanticStatus.REJECTED,
                "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_TARGET_DUPLICATE",
            )
        matching_frames = tuple(
            frame for frame in counterfactual_frames
            if getattr(frame, "relation_ref", None) == constraint.relation_ref
            and getattr(frame, "denied_target_ref", None) == witness.target_ref
        )
        if len(matching_frames) > 1:
            return result(
                EcologicalRelationSemanticStatus.REJECTED,
                "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_FRAME_DUPLICATE",
            )
        if (
            not matching_frames
            and getattr(artifact, "schema_version", "")
                == "lcse-ecological-relation-proof/8"
        ):
            return result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_FRAME_NOT_AVAILABLE",
            )
        verified, issue = _verify_environment_denial_witness(
            attestation,
            source_ref=source_ref,
            target_ref=witness.target_ref,
            boundary=boundary,
            expanded_scope=scope_snapshot,
            expanded_universe=expanded_universe,
            expanded_projection=expanded_source_projection,
            relation_ref=constraint.relation_ref,
            counterfactual_frame=matching_frames[0] if matching_frames else None,
            witness_body=raw_witness if getattr(artifact, "schema_version", "") in {
            "lcse-ecological-relation-proof/5",
            "lcse-ecological-relation-proof/6",
            "lcse-ecological-relation-proof/7",
            "lcse-ecological-relation-proof/8",
        } else None,
        )
        if verified is None:
            status = (
                EcologicalRelationSemanticStatus.CONFLICT
                if "_CONFLICT" in issue
                else EcologicalRelationSemanticStatus.INCONCLUSIVE
            )
            return result(status, issue)
        if not verified:
            return result(EcologicalRelationSemanticStatus.REJECTED, issue)
        verified_denial_targets.append(witness.target_ref)
    if set(verified_denial_targets) != set(targets):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_COUNTERFACTUAL_TARGET_COVERAGE_INCOMPLETE",
        )

    # Schema/5 or schema/6 durable R01 artifact must be equivalent to the exact semantic
    # inputs just independently recomputed above. This prevents a valid private
    # semantic fixture from being paired with a different persisted witness set.
    if getattr(artifact, "schema_version", "") in {
            "lcse-ecological-relation-proof/5",
            "lcse-ecological-relation-proof/6",
            "lcse-ecological-relation-proof/7",
            "lcse-ecological-relation-proof/8",
        }:
        durable = getattr(artifact, "environment_derivation_binding", None)
        baseline_receipt = getattr(baseline_record, "receipt", None)
        baseline_proof_ref = (
            "proof:p-id:" + getattr(baseline_receipt, "receipt_ref", "").removeprefix(
                "p-id-receipt-sha256:"
            )
        )
        # Durable artifact fields bind the exact P_id identity-record
        # projection digests. The independently recomputed relation-local
        # projections are a separate semantic object and are checked by the
        # obligation witness manifest; do not conflate the two digest types.
        schema8_p_id_projection_contract = (
            getattr(artifact, "schema_version", "")
            == "lcse-ecological-relation-proof/8"
        )
        expected_target_digests = tuple(
            (
                target_ref,
                (
                    getattr(participant_identity_evidence[target_ref][1], "projection_digest", "")
                    if schema8_p_id_projection_contract
                    else _projection_digest(target_projections[target_ref])
                ),
            )
            for target_ref in targets
        )
        expected_denials = {
            item.binding.proof_ref: item
            for item in proof_reference_attestations
            if getattr(getattr(item, "binding", None), "source_kind", None)
                == "LOCAL_PROOF_CERTIFICATE"
            and getattr(item.binding, "proof_ref", None) in transition_refs
        }
        durable_denials = {
            item.proof_ref: item
            for item in getattr(durable, "denial_witness_bindings", ())
        }
        durable_mismatches = []
        if len(durable_denials) != len(transition_refs):
            durable_mismatches.append("DENIAL_BINDING_CARDINALITY")
        for proof_ref in transition_refs:
            attestation = expected_denials.get(proof_ref)
            durable_item = durable_denials.get(proof_ref)
            source_certificate = getattr(attestation, "source_certificate", None)
            root_ref = getattr(source_certificate, "root_node_ref", "")
            roots = tuple(
                node for node in getattr(source_certificate, "nodes", ())
                if getattr(node, "node_ref", None) == root_ref
            )
            assignment = (
                roots[0].output_structure.get("assignment", {})
                if len(roots) == 1 and isinstance(roots[0].output_structure, Mapping)
                else {}
            )
            witness_digest = assignment.get("environment_denial_witness_digest") if isinstance(
                assignment, Mapping
            ) else None
            if durable_item is None:
                durable_mismatches.append("DENIAL_BINDING_MISSING:" + proof_ref)
            elif witness_digest != digest(dict(durable_item.witness_body)):
                durable_mismatches.append("DENIAL_WITNESS_DIGEST:" + proof_ref)
        if durable is None:
            durable_mismatches.append("ARTIFACT_BINDING_MISSING")
        else:
            if durable.validate(
                participant_refs=tuple(constraint.participant_refs),
                required_proof_refs=tuple(constraint.required_proof_refs),
            ):
                durable_mismatches.append("ARTIFACT_BINDING_VALIDATION")
            checks = (
                ("SOURCE_REF", durable.source_ref == source_ref),
                ("TARGET_REFS", durable.target_refs == targets),
                ("PARAMETER_BOUNDARY", dict(durable.parameter_boundary_body) == boundary.body()),
                ("BASELINE_PARENT_PROOF_REF", durable.baseline_parent_proof_ref == source_core_refs[0]),
                ("BASELINE_SOURCE_PROOF_REF", durable.baseline_source_proof_ref == baseline_proof_ref),
                ("BASELINE_SOURCE_RECEIPT_REF", durable.baseline_source_receipt_ref == getattr(baseline_receipt, "receipt_ref", "")),
                ("BASELINE_SOURCE_CONTRACT_REF", durable.baseline_source_contract_ref == getattr(baseline_receipt, "identity_contract_ref", "")),
                ("BASELINE_SOURCE_SCOPE_DIGEST", durable.baseline_source_scope_digest == getattr(baseline_receipt, "scope_digest", "")),
                ("BASELINE_SOURCE_CERTIFICATE_DIGEST", durable.baseline_source_certificate_digest == getattr(baseline_receipt, "certificate_digest", "")),
                ("BASELINE_CANDIDATE_LANGUAGE_DIGEST", durable.baseline_candidate_language_digest == getattr(baseline_receipt, "candidate_language_digest", "")),
                (
                    "BASELINE_SOURCE_PROJECTION_DIGEST",
                    durable.baseline_source_projection_digest == (
                        getattr(baseline_record, "projection_digest", "")
                        if schema8_p_id_projection_contract
                        else _projection_digest(baseline_projection)
                    ),
                ),
                (
                    "EXPANDED_SOURCE_PROJECTION_DIGEST",
                    durable.expanded_source_projection_digest == (
                        getattr(current_source_record, "projection_digest", "")
                        if schema8_p_id_projection_contract
                        else _projection_digest(expanded_source_projection)
                    ),
                ),
                ("TARGET_PROJECTION_DIGESTS", durable.target_projection_digests == expected_target_digests),
            )
            durable_mismatches.extend(name for name, passed in checks if not passed)
        if durable_mismatches:
            extensions["durable_binding_mismatches"] = tuple(durable_mismatches)
            return result(
                EcologicalRelationSemanticStatus.REJECTED,
                "ECOLOGICAL_ENVIRONMENT_DURABLE_ARTIFACT_SEMANTIC_BINDING_MISMATCH",
                extensions=tuple((key, value) for key, value in sorted(extensions.items())),
            )

    # Relation constraints R(Sn) remain typed constraint elements, separate
    # from participant P_id identity extensions.
    if any(
        item.constraint_ref in set(participants) | {constraint.relation_ref}
        or not item.constraint_ref.startswith("constraint:")
        for item in constraint.relation_constraint_element_bindings
    ):
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_RELATION_CONSTRAINT_NOT_SEPARATE_FROM_P_ID",
            extensions=tuple((key, value) for key, value in sorted(extensions.items())),
        )

    # The canonical V3 root is a transport node over the twelve typed
    # obligation nodes. Its assignment intentionally contains only the frozen
    # relation frame; it does not repeat legacy prose/boolean claims such as
    # "original_ps_complete" or "relation_valid". Those predicates are
    # independently recomputed above from P_id, R(S_n), scope and witnesses.
    if relation_certificate is None or not callable(getattr(relation_certificate, "validate", None)):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_RELATION_ROOT_CERTIFICATE_REQUIRED",
        )
    certificate_issues = tuple(relation_certificate.validate())
    if certificate_issues:
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_RELATION_ROOT_CERTIFICATE_INVALID",
            proof_context={"certificate_issues": certificate_issues},
        )
    certificate_nodes = tuple(getattr(relation_certificate, "nodes", ()))
    root_nodes = tuple(
        node for node in certificate_nodes
        if getattr(node, "node_ref", None) == getattr(relation_certificate, "root_node_ref", None)
    )
    if len(root_nodes) != 1:
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_RELATION_ROOT_NODE_MISSING",
        )
    root_output = getattr(root_nodes[0], "output_structure", None)
    root_assignment = root_output.get("assignment") if isinstance(root_output, Mapping) else None
    if not isinstance(root_assignment, Mapping):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_ENVIRONMENT_RELATION_ROOT_ASSIGNMENT_MISSING",
        )
    schema_version = getattr(artifact, "schema_version", "")
    if schema_version in {
        "lcse-ecological-relation-proof/7",
        "lcse-ecological-relation-proof/8",
    }:
        durable_binding = getattr(artifact, "environment_derivation_binding", None)
        identity_bindings = tuple(getattr(artifact, "participant_identity_bindings", ()))
        element_bindings = tuple(constraint.relation_constraint_element_bindings)
        # Schema/8 carries a canonical digest of the typed V2 element bodies;
        # schema/7 binds its typed V1 element records directly.
        element_bindings_digest = getattr(
            artifact, "relation_constraint_element_bindings_digest", ""
        )
        manifest = getattr(artifact, "obligation_witness_manifest", None)
        expected_root_frame = {
            "relation_ref": constraint.relation_ref,
            "relation_constraint_basis_digest": constraint.relation_constraint_basis_digest,
            "proof_target_assignment_digest": constraint.proof_target_assignment_digest,
            "scope_basis_digest": scope_snapshot.relation_basis_digest,
            "evidence_snapshot_digest": evidence_snapshot_digest,
            "rule_snapshot_digest": dict(scope_snapshot.parameter_digests).get("rule_snapshot", ""),
            "participant_refs_digest": digest(list(sorted(participants))),
            "participant_identity_bindings_digest": digest([
                item.body() for item in identity_bindings
            ]),
            "environment_derivation_binding_digest": getattr(durable_binding, "content_digest", ""),
            "environment_source_ref": source_ref,
            "environment_target_refs_digest": digest(list(targets)),
            "environment_parameter_boundary_digest": boundary.boundary_digest,
            "relation_constraint_element_refs_digest": digest(sorted(
                item.constraint_ref for item in element_bindings
            )),
            "relation_constraint_element_bindings_digest": element_bindings_digest,
        }
        if manifest is not None:
            expected_root_frame["obligation_witness_manifest_digest"] = manifest.content_digest
        root_assignment_mismatches = [
            field.upper()
            for field, expected in expected_root_frame.items()
            if root_assignment.get(field) != expected
        ]
        if (
            getattr(artifact, "relation_ref", None) != constraint.relation_ref
            or getattr(getattr(artifact, "relation_kind", None), "value",
                       getattr(artifact, "relation_kind", None))
                != "ENVIRONMENT_DERIVATION"
            or tuple(getattr(artifact, "participant_refs", ())) != tuple(sorted(participants))
            or getattr(artifact, "relation_constraint_basis_digest", None)
                != constraint.relation_constraint_basis_digest
            or getattr(artifact, "proof_target_assignment_digest", None)
                != constraint.proof_target_assignment_digest
            or getattr(artifact, "scope_basis_digest", None)
                != scope_snapshot.relation_basis_digest
            or getattr(artifact, "evidence_snapshot_digest", None) != evidence_snapshot_digest
            or getattr(artifact, "rule_snapshot_digest", None)
                != dict(scope_snapshot.parameter_digests).get("rule_snapshot", "")
        ):
            root_assignment_mismatches.append("ARTIFACT_RELATION_FRAME")
    else:
        # Schema/5 is a legacy candidate envelope retained for compatibility
        # and negative regression coverage. It is not eligible for public
        # schema/7-or-later formalization; preserve its legacy root assertion
        # checks without requiring fields that did not exist in that schema.
        root_checks = (
            ("RELATION_TYPE", root_assignment.get("relation_type") == "env_derivation"),
            ("SOURCE_REF", root_assignment.get("original_structure_id") == source_ref),
            ("TARGETS", _environment_derivation_root_targets_match(root_assignment, targets)),
            ("PARAMETER_BOUNDARY", root_assignment.get("environment_parameter_boundary_digest") == boundary.boundary_digest),
            ("ORIGINAL_P_S_COMPLETE", root_assignment.get("original_ps_complete") is True),
            ("DERIVED_INDEPENDENT_ONTOLOGY", root_assignment.get("derived_independent_ontology") is True),
            ("NEGATION_TRIGGER", root_assignment.get("negation_derived_trigger_original_ca") is True),
            ("RELATION_VALID", root_assignment.get("relation_valid") is True),
        )
        root_assignment_mismatches = [
            name for name, passed in root_checks if not passed
        ]
    if getattr(root_output, "get", lambda *_: None)("effect") != (
        "ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN"
    ):
        root_assignment_mismatches.append("ROOT_EFFECT")
    if root_assignment_mismatches:
        extensions["root_assignment_mismatches"] = tuple(sorted(set(root_assignment_mismatches)))
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_ENVIRONMENT_RELATION_ROOT_CONCLUSION_MISMATCH",
            extensions=tuple((key, value) for key, value in sorted(extensions.items())),
        )

    proof_context = {
        "environment_parameter_boundary": boundary.body(),
        "boundary_digest": boundary.boundary_digest,
        "baseline_scope_basis_digest": baseline_scope.relation_basis_digest,
        "expanded_scope_basis_digest": scope_snapshot.relation_basis_digest,
        "baseline_evidence_snapshot_digest": baseline_evidence_digest,
        "expanded_evidence_snapshot_digest": evidence_snapshot_digest,
        "baseline_source_p_id_projection_digest": _projection_digest(baseline_projection),
        "expanded_source_p_id_projection_digest": _projection_digest(expanded_source_projection),
        "target_p_id_projection_digests": tuple(
            (key, _projection_digest(value))
            for key, value in sorted(target_projections.items())
        ),
        "verified_proof_refs": tuple(sorted(verified_proofs)),
        "verified_p_id_receipt_refs": tuple(sorted(set(verified_p_id_receipt_refs))),
        "obligation_proof_refs": tuple(sorted(
            (key, tuple(value.required_proof_refs))
            for key, value in obligation_map.items()
        )),
    }
    return _make_result(
        EcologicalRelationSemanticStatus.PROVEN,
        rule_ref, constraint, scope_snapshot, evidence_snapshot_digest,
        extensions=tuple((key, value) for key, value in sorted(extensions.items())),
        proof_context=proof_context,
    )



def _environment_evolution_semantics(
    *,
    constraint: EcologicalRelationConstraint,
    scope_snapshot: Any,
    evidence_snapshot_digest: str,
    participant_identity_evidence: Mapping[str, tuple[Any, Any]],
    artifact: Any,
    proof_reference_attestations: tuple[Any, ...],
    verified_proof_refs: tuple[str, ...],
    verified_p_id_receipt_refs: tuple[str, ...],
    relation_certificate: Any = None,
) -> EcologicalRelationSemanticResult:
    """Independently recompute R02 from Γ0 source and Γ1 successor P_id proofs.

    Cryptographic source-attestation closure and isolated V6 replay are required
    from the caller before this semantic evaluator is invoked.
    """
    rule_ref = "rule:lcse.ecological.environment-evolution.identity-transition/0.1.0"

    def result(status, issue, *, extensions=(), proof_context=None):
        return _make_result(
            status, rule_ref, constraint, scope_snapshot, evidence_snapshot_digest,
            extensions=extensions, issues=(issue,) if issue else (),
            proof_context=proof_context,
        )

    frame = getattr(constraint, "environment_evolution_transition_frame", None)
    participants = tuple(getattr(constraint, "participant_refs", ()))
    if not isinstance(frame, (EcologicalEnvironmentEvolutionTransitionFrameV2, EcologicalEnvironmentEvolutionTransitionFrameV3)):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_TRANSITION_FRAME_REQUIRED")
    frame_issues = frame.validate(participants)
    if frame_issues:
        return result(EcologicalRelationSemanticStatus.REJECTED,
                      "ECOLOGICAL_R02_TRANSITION_FRAME_INVALID",
                      proof_context={"frame_issues": frame_issues})
    source_ref, successors = frame.source_ref, tuple(frame.successor_refs)
    boundary = frame.environment_parameter_boundary
    if (
        constraint.relation_kind is not EcologicalRelationKind.ENVIRONMENT_EVOLUTION
        or constraint.environment_parameter_ref != boundary.parameter_ref
        or constraint.parameter_boundary_digest != boundary.boundary_digest
        or constraint.environment_parameter_proof_ref not in constraint.required_proof_refs
        or boundary.validate()
    ):
        return result(EcologicalRelationSemanticStatus.REJECTED,
                      "ECOLOGICAL_R02_PARAMETER_BOUNDARY_BINDING_INVALID")

    expected_kinds = ecological_relation_proof_obligation_kinds(
        EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
    )
    if (
        artifact is None
        or getattr(artifact, "schema_version", "") != "lcse-ecological-relation-proof/9"
        or getattr(artifact, "relation_kind", None) is not EcologicalRelationKind.ENVIRONMENT_EVOLUTION
        or getattr(artifact, "relation_ref", None) != constraint.relation_ref
        or tuple(getattr(artifact, "participant_refs", ())) != participants
        or tuple(getattr(artifact, "proof_obligation_kinds", ())) != tuple(constraint.proof_obligation_kinds)
        or tuple(constraint.proof_obligation_kinds) != expected_kinds
        or tuple(getattr(artifact, "required_proof_refs", ())) != tuple(constraint.required_proof_refs)
        or getattr(artifact, "relation_constraint_basis_digest", None) != constraint.relation_constraint_basis_digest
        or getattr(artifact, "proof_target_assignment_digest", None) != constraint.proof_target_assignment_digest
        or getattr(artifact, "scope_basis_digest", None) != getattr(scope_snapshot, "relation_basis_digest", None)
        or getattr(artifact, "evidence_snapshot_digest", None) != evidence_snapshot_digest
        or getattr(artifact, "rule_snapshot_digest", None) != dict(getattr(scope_snapshot, "parameter_digests", ())).get("rule_snapshot")
        or getattr(artifact, "relation_constraint_element_bindings_digest", None) != digest([
            item.body() for item in constraint.relation_constraint_element_bindings
        ])
        or getattr(artifact, "relation_semantic_binding", None) is None
        or getattr(artifact, "obligation_witness_manifest", None) is None
        or tuple(artifact.validate())
    ):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_SCHEMA9_ARTIFACT_INCOMPLETE")

    # The semantic verdict is not a substitute for source-proof closure or
    # the independently replayed relation root. Require every relation-local
    # proof edge to be present in the caller's verified closure before PROVEN.
    verified = set(verified_proof_refs)
    if not set(constraint.required_proof_refs).issubset(verified):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_REQUIRED_SOURCE_PROOFS_NOT_REPLAYED",
                      proof_context={"missing_proof_refs": tuple(sorted(set(constraint.required_proof_refs) - verified))})
    if (
        relation_certificate is None
        or not callable(getattr(relation_certificate, "validate", None))
        or tuple(relation_certificate.validate())
    ):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_RELATION_ROOT_CERTIFICATE_MISSING_OR_INVALID")
    root_nodes = tuple(
        node for node in getattr(relation_certificate, "nodes", ())
        if getattr(node, "node_ref", None) == getattr(relation_certificate, "root_node_ref", None)
    )
    if len(root_nodes) != 1:
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_RELATION_ROOT_NODE_MISSING")
    root_output = getattr(root_nodes[0], "output_structure", None)
    root_assignment = root_output.get("assignment") if isinstance(root_output, Mapping) else None
    if not isinstance(root_assignment, Mapping):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_RELATION_ROOT_ASSIGNMENT_MISSING")

    semantic_binding = artifact.relation_semantic_binding
    manifest = artifact.obligation_witness_manifest
    if (
        not isinstance(frame, EcologicalEnvironmentEvolutionTransitionFrameV3)
        or not isinstance(semantic_binding, EcologicalRelationSemanticBindingV1)
        or semantic_binding.variant_schema != "lcse-r02-environment-evolution-frame/3"
        or semantic_binding.validate(participants)
        or semantic_binding.environment_evolution_frame.body() != frame.body()
        or not isinstance(manifest, EcologicalRelationObligationWitnessManifestV2)
        or manifest.validate()
    ):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_SEMANTIC_BINDING_OR_MANIFEST_INVALID")

    from .ecological_relation_replay import _SCHEMA9_ROOT_FRAME_ASSIGNMENT_FIELDS
    expected_root_frame = {
        "relation_ref": constraint.relation_ref,
        "relation_constraint_basis_digest": constraint.relation_constraint_basis_digest,
        "proof_target_assignment_digest": constraint.proof_target_assignment_digest,
        "scope_basis_digest": scope_snapshot.relation_basis_digest,
        "evidence_snapshot_digest": evidence_snapshot_digest,
        "rule_snapshot_digest": dict(scope_snapshot.parameter_digests).get("rule_snapshot", ""),
        "participant_refs_digest": digest(list(participants)),
        "participant_identity_bindings_digest": artifact.participant_identity_bindings_digest,
        "relation_constraint_element_refs_digest": digest(sorted(
            item.constraint_ref for item in constraint.relation_constraint_element_bindings
        )),
        "relation_constraint_element_bindings_digest": getattr(
            artifact, "relation_constraint_element_bindings_digest", "",
        ),
        "relation_semantic_binding_digest": semantic_binding.content_digest,
        "obligation_witness_manifest_digest": manifest.content_digest,
    }
    if (
        any(root_assignment.get(field) != expected_root_frame[field]
            for field in _SCHEMA9_ROOT_FRAME_ASSIGNMENT_FIELDS)
        or getattr(root_output, "get", lambda *_: None)("effect")
            != "ECOLOGICAL_RELATION:ENVIRONMENT_EVOLUTION:PROVEN"
    ):
        return result(EcologicalRelationSemanticStatus.REJECTED,
                      "ECOLOGICAL_R02_RELATION_ROOT_FRAME_MISMATCH",
                      proof_context={"expected_root_frame": expected_root_frame})

    # Γ1 is the live expanded scope. Γ0 is recovered only from A's nested
    # baseline P_id attestation, never from participant order or a timestamp.
    parameter_digests = dict(getattr(scope_snapshot, "parameter_digests", ()))
    if (
        boundary.expanded_scope_basis_digest != getattr(scope_snapshot, "relation_basis_digest", "")
        or boundary.expanded_object_domain_digest != scope_snapshot.object_domain.snapshot_digest
        or boundary.expanded_evidence_snapshot_digest != evidence_snapshot_digest
        or boundary.expanded_rule_snapshot_digest != parameter_digests.get("rule_snapshot")
        or boundary.logic_layer_ref != scope_snapshot.logic_layer_ref
        or boundary.precision_ref != scope_snapshot.semantic_domain.precision_ref
        or boundary.limiting_standard_ref != scope_snapshot.limiting_standard_ref
        or boundary.application_range_ref != scope_snapshot.application_range_ref
        or boundary.time_window_ref != scope_snapshot.time_window_ref
        or boundary.rank_ref != scope_snapshot.rank_ref
    ):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_EXPANDED_SCOPE_ANCHOR_MISMATCH")

    obligation_map = {item.obligation_kind: item for item in artifact.obligation_bindings}
    if (
        len(obligation_map) != len(artifact.obligation_bindings)
        or set(obligation_map) != set(expected_kinds)
        or any(tuple(item.validate()) for item in artifact.obligation_bindings)
    ):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_OBLIGATION_BINDINGS_INCOMPLETE")
    source_breakage_refs = tuple(obligation_map["SOURCE_CORE_BREAKAGE"].required_proof_refs)
    source_alienation_refs = tuple(obligation_map["SOURCE_CATEGORICAL_ALIENATION"].required_proof_refs)
    if (
        len(source_breakage_refs) != 1
        or len(source_alienation_refs) != 1
        or source_breakage_refs[0] != frame.source_transition_result.source_core_breakage_proof_ref
        or source_alienation_refs[0] != frame.source_transition_result.source_category_alienation_proof_ref
        or constraint.environment_parameter_proof_ref not in obligation_map["ENVIRONMENT_PARAMETER_ANCHORED"].required_proof_refs
        or frame.transition_order_proof_ref not in obligation_map["TRANSITION_ORDERED"].required_proof_refs
    ):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_SOURCE_TRANSITION_PROOF_COVERAGE_INCOMPLETE")

    attestations = tuple(
        item for item in proof_reference_attestations
        if getattr(item, "relation_ref", None) == constraint.relation_ref
    )
    baseline_candidates = tuple(
        item for item in attestations
        if getattr(item, "parent_proof_ref", "") in source_breakage_refs
        and getattr(getattr(item, "binding", None), "source_kind", None) == "P_ID_RECEIPT"
        and getattr(item.binding, "participant_ref", None) == source_ref
        and getattr(item, "source_scope_snapshot", None) is not None
        and getattr(item, "source_evidence_snapshot", None) is not None
    )
    if len(baseline_candidates) != 1:
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_SOURCE_GAMMA0_IDENTITY_ATTESTATION_MISSING")
    baseline = baseline_candidates[0]
    if tuple(baseline.validate()):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_SOURCE_GAMMA0_IDENTITY_ATTESTATION_INVALID")
    baseline_scope, baseline_evidence = baseline.source_scope_snapshot, baseline.source_evidence_snapshot
    baseline_rule_digest = dict(getattr(baseline_scope, "parameter_digests", ())).get("rule_snapshot")
    if (
        baseline_scope.validate()
        or baseline_evidence.validate()
        or boundary.baseline_scope_basis_digest != getattr(baseline_scope, "relation_basis_digest", "")
        or boundary.baseline_object_domain_digest != baseline_scope.object_domain.snapshot_digest
        or boundary.baseline_evidence_snapshot_digest != baseline_evidence.snapshot_digest
        or boundary.baseline_rule_snapshot_digest != baseline_rule_digest
    ):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_BASELINE_SCOPE_ANCHOR_MISMATCH")

    baseline_universe = tuple(sorted(entry.object_ref for entry in baseline_scope.object_domain.entries))
    try:
        baseline_projection = _participant_projection(
            source_ref, baseline.identity_contract, baseline.identity_record,
            baseline_scope, baseline_universe, baseline_evidence.snapshot_digest,
        )
    except ValueError as exc:
        conflict = "CONFLICT" in str(exc)
        return result(
            EcologicalRelationSemanticStatus.CONFLICT if conflict else EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_R02_SOURCE_GAMMA0_IDENTITY_CONFLICT" if conflict else "ECOLOGICAL_R02_SOURCE_GAMMA0_IDENTITY_UNKNOWN",
        )
    if baseline_projection is None:
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_SOURCE_GAMMA0_IDENTITY_PROJECTION_INVALID")
    source_identity_digest = getattr(baseline.identity_record, "projection_digest", "")
    if not source_identity_digest or source_identity_digest != frame.source_identity_before_digest:
        return result(EcologicalRelationSemanticStatus.REJECTED,
                      "ECOLOGICAL_R02_SOURCE_BEFORE_IDENTITY_DIGEST_MISMATCH")

    # The source-category proof is a separate CA(S) derivation over the exact
    # source-core P_ID denial certificate. It may not substitute a second
    # baseline receipt or an untyped category digest.
    from .proof_certificate_v2 import P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND

    def direct_local_attestation(proof_ref):
        candidates = tuple(
            item for item in attestations
            if getattr(item, "parent_proof_ref", "") == ""
            and getattr(getattr(item, "binding", None), "proof_ref", None) == proof_ref
            and getattr(getattr(item, "binding", None), "source_kind", None)
                == "LOCAL_PROOF_CERTIFICATE"
        )
        return candidates[0] if len(candidates) == 1 else None

    source_core_attestation = direct_local_attestation(source_breakage_refs[0])
    source_category_attestation = direct_local_attestation(source_alienation_refs[0])
    if source_core_attestation is None or source_category_attestation is None:
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_R02_SOURCE_CORE_OR_CATEGORY_PROOF_ATTESTATION_MISSING",
        )
    if (
        tuple(source_core_attestation.validate())
        or tuple(source_category_attestation.validate())
        or getattr(source_core_attestation.binding, "semantic_role", "")
            != "R02_SOURCE_CORE_BREAKAGE"
        or getattr(source_core_attestation.binding, "subject_ref", "") != source_ref
        or getattr(source_core_attestation.binding, "semantic_fact_digest", "")
            != frame.source_transition_result.core_breakage_fact_digest
        or getattr(source_category_attestation.binding, "semantic_role", "")
            != "R02_SOURCE_CATEGORICAL_ALIENATION"
        or getattr(source_category_attestation.binding, "subject_ref", "") != source_ref
        or getattr(source_category_attestation.binding, "semantic_fact_digest", "")
            != frame.source_transition_result.category_alienation_fact_digest
        or getattr(getattr(source_core_attestation, "source_proof", None), "proof_ref", "")
            != source_breakage_refs[0]
        or getattr(getattr(source_category_attestation, "source_proof", None), "proof_ref", "")
            != source_alienation_refs[0]
        or tuple(getattr(source_category_attestation.source_proof, "dependency_refs", ()))
            != (source_breakage_refs[0],)
        or tuple(getattr(
            getattr(source_category_attestation, "source_target_contract", None),
            "required_proof_refs", (),
        )) != (source_breakage_refs[0],)
    ):
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_R02_SOURCE_CATEGORY_PROOF_DEPENDENCY_OR_ROLE_MISMATCH",
        )

    core_certificate = getattr(source_core_attestation, "source_certificate", None)
    category_certificate = getattr(source_category_attestation, "source_certificate", None)
    if (
        core_certificate is None or category_certificate is None
        or tuple(core_certificate.validate())
        or tuple(category_certificate.validate())
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_R02_SOURCE_CORE_OR_CATEGORY_CERTIFICATE_INVALID",
        )
    denial_nodes = tuple(
        node for node in core_certificate.nodes
        if getattr(node, "node_kind", "") == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
    )
    if len(denial_nodes) != 1:
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_R02_SOURCE_CORE_P_ID_DENIAL_NODE_MISSING",
        )
    source_core_denial_node = denial_nodes[0]
    denial_output = source_core_denial_node.output_structure
    denial_assignment = (
        denial_output.get("assignment") if isinstance(denial_output, Mapping) else None
    )
    if (
        not isinstance(denial_assignment, Mapping)
        or denial_output.get("effect") != "P_ID_COUNTERFACTUAL_DENIAL_PROVEN"
        or denial_output.get("structure_ref") != "structure:" + source_ref
        or denial_assignment.get("source_identity_proof_ref") != baseline.binding.proof_ref
        or denial_assignment.get("source_identity_receipt_ref")
            != baseline.binding.source_receipt_ref
        or denial_assignment.get("source_identity_projection_digest")
            != source_identity_digest
        or source_core_denial_node.output_digest != digest(denial_output)
    ):
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_R02_SOURCE_CORE_P_ID_DENIAL_NODE_BINDING_INVALID",
        )
    denial_parent_refs = tuple(getattr(source_core_denial_node, "input_node_refs", ()))
    denial_parent_nodes = tuple(
        node for node in core_certificate.nodes
        if getattr(node, "node_ref", None) in denial_parent_refs
    )
    if (
        len(denial_parent_refs) != 1 or len(denial_parent_nodes) != 1
        or getattr(denial_parent_nodes[0], "output_structure", {}).get("effect")
            != "ECOLOGICAL_PROOF_REFERENCE:" + baseline.binding.proof_ref + ":PROVEN"
        or getattr(denial_parent_nodes[0], "output_digest", "")
            != digest(denial_parent_nodes[0].output_structure)
        or getattr(denial_parent_nodes[0], "node_ref", "")
            != getattr(baseline.binding, "certificate_node_ref", "")
    ):
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_R02_SOURCE_CORE_DENIAL_NOT_BOUND_TO_GAMMA0_RECEIPT",
        )
    category_core_reference_nodes = tuple(
        node for node in category_certificate.nodes
        if isinstance(getattr(node, "output_structure", None), Mapping)
        and node.output_structure.get("effect")
            == "ECOLOGICAL_PROOF_REFERENCE:" + source_breakage_refs[0] + ":PROVEN"
    )
    if len(category_core_reference_nodes) != 1:
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_R02_CATEGORY_PROOF_CORE_DEPENDENCY_NODE_MISSING",
        )
    category_core_assignment = category_core_reference_nodes[0].output_structure.get(
        "assignment", {},
    )
    if (
        not isinstance(category_core_assignment, Mapping)
        or category_core_assignment.get("source_kind") != "LOCAL_PROOF_CERTIFICATE"
        or category_core_assignment.get("semantic_role") != "R02_SOURCE_CORE_BREAKAGE"
        or category_core_assignment.get("subject_ref") != source_ref
        or category_core_assignment.get("semantic_fact_digest")
            != frame.source_transition_result.core_breakage_fact_digest
        or category_core_assignment.get("source_core_breakage_fact_digest")
            != frame.source_transition_result.core_breakage_fact_digest
        or category_core_assignment.get("source_category_alienation_fact_digest")
            != frame.source_transition_result.category_alienation_fact_digest
        or category_core_assignment.get("source_certificate_digest")
            != source_core_attestation.binding.source_certificate_digest
        or category_core_assignment.get("source_root_output_digest")
            != source_core_attestation.binding.source_root_output_digest
        or category_core_reference_nodes[0].node_ref
            != source_core_attestation.binding.certificate_node_ref
    ):
        return result(
            EcologicalRelationSemanticStatus.REJECTED,
            "ECOLOGICAL_R02_CATEGORY_PROOF_CORE_DEPENDENCY_BINDING_MISMATCH",
        )
    nested_core_edges = tuple(
        item for item in attestations
        if getattr(item, "parent_proof_ref", "") == source_alienation_refs[0]
        and getattr(getattr(item, "binding", None), "proof_ref", None)
            == source_breakage_refs[0]
    )
    if (
        len(nested_core_edges) != 1
        or getattr(nested_core_edges[0], "source_certificate", None) is None
        or nested_core_edges[0].source_certificate.certificate_digest
            != core_certificate.certificate_digest
        or nested_core_edges[0].source_proof.certificate_digest
            != source_core_attestation.source_proof.certificate_digest
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_R02_CATEGORY_PROOF_CORE_ATTESTATION_EDGE_MISSING",
        )

    current_universe = tuple(sorted(entry.object_ref for entry in scope_snapshot.object_domain.entries))
    if not set(successors).issubset(set(participant_identity_evidence)):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_SUCCESSOR_GAMMA1_IDENTITY_EVIDENCE_MISSING")
    successor_projection_digests = dict(frame.successor_identity_projection_digests)
    successor_extensions, successor_receipts = [], {}
    for successor_ref in successors:
        pair = participant_identity_evidence.get(successor_ref)
        if not isinstance(pair, tuple) or len(pair) != 2:
            return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                          "ECOLOGICAL_R02_SUCCESSOR_GAMMA1_IDENTITY_EVIDENCE_INVALID")
        contract, record = pair
        try:
            projection = _participant_projection(
                successor_ref, contract, record, scope_snapshot,
                current_universe, evidence_snapshot_digest,
            )
        except ValueError as exc:
            conflict = "CONFLICT" in str(exc)
            return result(
                EcologicalRelationSemanticStatus.CONFLICT if conflict else EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "ECOLOGICAL_R02_SUCCESSOR_GAMMA1_IDENTITY_CONFLICT" if conflict else "ECOLOGICAL_R02_SUCCESSOR_GAMMA1_IDENTITY_UNKNOWN",
                extensions=tuple(successor_extensions),
            )
        if projection is None:
            return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                          "ECOLOGICAL_R02_SUCCESSOR_GAMMA1_IDENTITY_PROJECTION_INVALID",
                          extensions=tuple(successor_extensions))
        identity_digest = getattr(record, "projection_digest", "")
        if identity_digest != successor_projection_digests.get(successor_ref):
            return result(EcologicalRelationSemanticStatus.REJECTED,
                          "ECOLOGICAL_R02_SUCCESSOR_IDENTITY_DIGEST_MISMATCH",
                          extensions=tuple(successor_extensions))
        if identity_digest == source_identity_digest:
            return result(EcologicalRelationSemanticStatus.REJECTED,
                          "ECOLOGICAL_R02_SUCCESSOR_INHERITS_SOURCE_IDENTITY",
                          extensions=tuple(successor_extensions))
        successor_extensions.append((successor_ref, projection.extension))
        successor_receipts[successor_ref] = record.receipt

    if frame.source_transition_result_digest == source_identity_digest:
        return result(EcologicalRelationSemanticStatus.REJECTED,
                      "ECOLOGICAL_R02_SOURCE_IDENTITY_NOT_TRANSFORMED",
                      extensions=tuple(successor_extensions))

    identity_bindings = {item.participant_ref: item for item in artifact.participant_identity_bindings}
    if set(identity_bindings) != set(participants):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_PARTICIPANT_IDENTITY_BINDINGS_INCOMPLETE")
    source_identity_binding = identity_bindings[source_ref]
    source_receipt = baseline.identity_record.receipt
    if (
        source_identity_binding.proof_ref != baseline.binding.proof_ref
        or source_identity_binding.receipt_ref != source_receipt.receipt_ref
        or source_identity_binding.identity_scope_digest != source_receipt.scope_digest
    ):
        return result(EcologicalRelationSemanticStatus.REJECTED,
                      "ECOLOGICAL_R02_SOURCE_GAMMA0_IDENTITY_BINDING_MISMATCH")
    for successor_ref, receipt in successor_receipts.items():
        identity_binding = identity_bindings[successor_ref]
        if (
            identity_binding.receipt_ref != receipt.receipt_ref
            or identity_binding.identity_contract_ref != receipt.identity_contract_ref
            or identity_binding.identity_scope_digest != receipt.scope_digest
            or identity_binding.certificate_digest != receipt.certificate_digest
        ):
            return result(EcologicalRelationSemanticStatus.REJECTED,
                          "ECOLOGICAL_R02_SUCCESSOR_IDENTITY_BINDING_MISMATCH",
                          extensions=tuple(successor_extensions))

    # The worker supplies this set only after authenticating every P_ID
    # receipt/contract/revocation chain in the source-attestation closure.
    # Require the exact Γ0 source receipt and every independent Γ1 successor
    # receipt to be in that verified set before semantic PROVEN.
    verified_receipts = set(verified_p_id_receipt_refs)
    required_receipts = {
        source_receipt.receipt_ref,
        *(receipt.receipt_ref for receipt in successor_receipts.values()),
    }
    if (
        tuple(verified_p_id_receipt_refs) != tuple(sorted(verified_receipts))
        or not required_receipts.issubset(verified_receipts)
    ):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_R02_P_ID_RECEIPT_SOURCE_CLOSURE_INCOMPLETE",
            extensions=tuple(successor_extensions),
            proof_context={"missing_receipt_refs": tuple(sorted(required_receipts - verified_receipts))},
        )

    elements = tuple(constraint.relation_constraint_element_bindings)
    if not elements or any(
        not isinstance(item, EcologicalRelationConstraintElementProofInputV2)
        or getattr(item, "relation_ref", None) != constraint.relation_ref
        or tuple(item.validate())
        or not getattr(item, "ca_participant_refs", ())
        for item in elements
    ):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_RSN_ELEMENTS_OR_A10_3_IMPACT_INCOMPLETE")

    actual_participant_projection_digests = tuple(sorted(
        (ref, (
            source_identity_digest if ref == source_ref
            else successor_projection_digests[ref]
        ))
        for ref in participants
    ))
    if any(
        item.participant_projection_digests != actual_participant_projection_digests
        for item in elements
    ):
        return result(EcologicalRelationSemanticStatus.REJECTED,
                      "ECOLOGICAL_R02_RSN_ELEMENT_PARTICIPANT_PROJECTION_MISMATCH",
                      extensions=tuple(successor_extensions))

    if (
        manifest.relation_ref != constraint.relation_ref
        or manifest.relation_kind is not constraint.relation_kind
        or manifest.scope_basis_digest != scope_snapshot.relation_basis_digest
        or manifest.evidence_snapshot_digest != evidence_snapshot_digest
        or manifest.rule_snapshot_digest != dict(scope_snapshot.parameter_digests).get("rule_snapshot")
        or manifest.relation_constraint_basis_digest != constraint.relation_constraint_basis_digest
        or manifest.parameter_boundary_digest != boundary.boundary_digest
        or manifest.proof_target_assignment_digest != constraint.proof_target_assignment_digest
        or manifest.semantic_binding_digest != semantic_binding.content_digest
        or manifest.participant_refs != participants
        or manifest.element_refs != tuple(sorted(
            item.constraint_ref for item in constraint.relation_constraint_element_bindings
        ))
    ):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_WITNESS_MANIFEST_HEADER_BINDING_MISMATCH")

    expected_subjects = {
        "PARTICIPANT_P_ID_VALID": participants,
        "PARTICIPANT_IDENTITY_INDEPENDENCE": participants,
        "R_SN_DERIVED_FROM_PARTICIPANT_P_ID": (constraint.relation_ref,),
        "SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING": (constraint.relation_ref,),
        "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED": tuple(sorted(item.constraint_ref for item in elements)),
        "RELATION_CONSTRAINT_ELEMENTS_MINIMAL": tuple(sorted(item.constraint_ref for item in elements)),
        "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE": tuple(sorted(item.constraint_ref for item in elements)),
        "ENVIRONMENT_PARAMETER_ANCHORED": (boundary.parameter_ref,),
        "SOURCE_CORE_BREAKAGE": (source_ref,),
        "SOURCE_CATEGORICAL_ALIENATION": (source_ref,),
        "TARGET_IDENTITY_NONINHERITANCE": successors,
        "TRANSITION_NECESSITY": successors,
        "TRANSITION_ORDERED": (constraint.relation_ref,),
        "EVOLUTION_DENIAL_COLLAPSES_SOURCE_AND_TARGET_IDENTITY": tuple(sorted(item.constraint_ref for item in elements)),
    }
    expected_pairs = tuple(sorted(
        (kind, subject) for kind, subjects in expected_subjects.items() for subject in subjects
    ))
    coverage_issues = manifest.validate_coverage(expected_pairs)
    if coverage_issues:
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_WITNESS_COVERAGE_INCOMPLETE",
                      extensions=tuple(successor_extensions),
                      proof_context={"coverage_issues": coverage_issues})

    entries = {(item.obligation_kind, item.subject_ref): dict(item.facts) for item in manifest.entries}
    element_by_ref = {item.constraint_ref: item for item in elements}
    projection_by_ref = {
        source_ref: source_identity_digest,
        **{ref: successor_projection_digests[ref] for ref in successors},
    }
    for (kind, subject), facts in entries.items():
        if facts.get("frame_digest") != frame.content_digest:
            return result(EcologicalRelationSemanticStatus.REJECTED,
                          "ECOLOGICAL_R02_WITNESS_FRAME_FACT_MISMATCH",
                          extensions=tuple(successor_extensions))
        expected_facts = {}
        if kind in {"PARTICIPANT_P_ID_VALID", "PARTICIPANT_IDENTITY_INDEPENDENCE"}:
            expected_facts["identity_projection_digest"] = projection_by_ref[subject]
        elif kind == "R_SN_DERIVED_FROM_PARTICIPANT_P_ID":
            # Relation basis and assignment digests are manifest-header fields;
            # witness-entry facts must not duplicate reserved header keys.
            expected_facts["participant_projection_digests_digest"] = digest(
                tuple((ref, projection_by_ref[ref]) for ref in participants)
            )
        elif kind == "SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING":
            expected_facts.update({
                "baseline_scope_basis_digest": boundary.baseline_scope_basis_digest,
                "expanded_scope_basis_digest": boundary.expanded_scope_basis_digest,
                "baseline_evidence_snapshot_digest": boundary.baseline_evidence_snapshot_digest,
                "expanded_evidence_snapshot_digest": boundary.expanded_evidence_snapshot_digest,
                "baseline_rule_snapshot_digest": boundary.baseline_rule_snapshot_digest,
                "expanded_rule_snapshot_digest": boundary.expanded_rule_snapshot_digest,
            })
        elif kind in {"RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED", "RELATION_CONSTRAINT_ELEMENTS_MINIMAL", "RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE"}:
            element = element_by_ref[subject]
            expected_facts["element_binding_digest"] = digest(element.body())
            if kind == "RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED":
                expected_facts.update({"source_boundary_digest": element.source_boundary_digest, "inter_structure_boundary_digest": element.inter_structure_boundary_digest})
            elif kind == "RELATION_CONSTRAINT_ELEMENTS_MINIMAL":
                expected_facts.update({"denial_witness_digest": element.denial_witness_digest, "counterfactual_relation_basis_digest": element.counterfactual_relation_basis_digest})
            else:
                expected_facts.update({"candidate_coverage_digest": element.candidate_coverage_digest, "non_substitution_witness_digest": element.non_substitution_witness_digest})
        elif kind == "ENVIRONMENT_PARAMETER_ANCHORED":
            expected_facts["parameter_proof_ref"] = constraint.environment_parameter_proof_ref
        elif kind == "SOURCE_CORE_BREAKAGE":
            transition = frame.source_transition_result
            expected_facts.update({
                "source_identity_before_digest": source_identity_digest,
                "source_transition_result_digest": frame.source_transition_result_digest,
                "source_core_before_digest": transition.source_core_before_digest,
                "source_core_after_digest": transition.source_core_after_digest,
                "source_core_breakage_witness_digest": transition.source_core_breakage_witness_digest,
                "source_core_breakage_fact_digest": transition.core_breakage_fact_digest,
                "transition_order_digest": frame.transition_order_digest,
            })
        elif kind == "SOURCE_CATEGORICAL_ALIENATION":
            transition = frame.source_transition_result
            witness_json = facts.get("source_category_witness_json")
            if not isinstance(witness_json, str) or not witness_json:
                return result(
                    EcologicalRelationSemanticStatus.INCONCLUSIVE,
                    "ECOLOGICAL_R02_SOURCE_CATEGORY_TYPED_WITNESS_MISSING",
                )
            try:
                witness_body = json.loads(witness_json)
                category_witness = EcologicalSourceCategoryAlienationWitnessV1.from_body(
                    witness_body,
                )
                canonical_witness_json = json.dumps(
                    category_witness.body(), sort_keys=True, separators=(",", ":"),
                    ensure_ascii=False, allow_nan=False,
                )
            except (TypeError, ValueError, json.JSONDecodeError):
                return result(
                    EcologicalRelationSemanticStatus.REJECTED,
                    "ECOLOGICAL_R02_SOURCE_CATEGORY_TYPED_WITNESS_INVALID",
                )
            if (
                canonical_witness_json != witness_json
                or category_witness.content_digest
                    != transition.source_category_transition_witness_digest
                or category_witness.source_ref != source_ref
                or category_witness.logic_layer_ref != boundary.logic_layer_ref
                or category_witness.source_identity_before_digest != source_identity_digest
                or category_witness.source_identity_receipt_ref
                    != baseline.binding.source_receipt_ref
                or category_witness.source_identity_receipt_ref
                    != denial_assignment.get("source_identity_receipt_ref")
                or category_witness.source_core_breakage_proof_ref
                    != source_breakage_refs[0]
                or category_witness.source_category_alienation_proof_ref
                    != source_alienation_refs[0]
                or category_witness.source_core_denial_node_output_digest
                    != source_core_denial_node.output_digest
                or category_witness.source_category_before_ref
                    != transition.source_category_before_ref
                or category_witness.source_category_after_ref
                    != transition.source_category_after_ref
                or category_witness.source_core_predicate_refs_digest
                    != denial_assignment.get("counterfactual_selected_predicate_refs_digest")
                or category_witness.denied_constraint_ref
                    != denial_assignment.get("denied_constraint_ref")
                or category_witness.denied_core_predicate_ref
                    != denial_assignment.get("denied_core_predicate_ref")
                or category_witness.counterfactual_contract_ref
                    != denial_assignment.get("counterfactual_contract_ref")
                or category_witness.counterfactual_contract_payload_digest
                    != denial_assignment.get("counterfactual_contract_payload_digest")
                or category_witness.counterfactual_scope_digest
                    != denial_assignment.get("counterfactual_scope_digest")
                or category_witness.counterfactual_evidence_snapshot_digest
                    != denial_assignment.get("counterfactual_evidence_snapshot_digest")
                or category_witness.counterfactual_projection_digest
                    != denial_assignment.get("counterfactual_projection_digest")
                or category_witness.counterfactual_truth_table_digest
                    != denial_assignment.get("counterfactual_truth_table_digest")
                or category_witness.denial_evidence_refs_digest
                    != denial_assignment.get("denial_evidence_refs_digest")
                or category_witness.environment_parameter_boundary_digest
                    != denial_assignment.get("environment_parameter_boundary_digest")
                or category_witness.environment_parameter_boundary_digest
                    != boundary.boundary_digest
            ):
                return result(
                    EcologicalRelationSemanticStatus.REJECTED,
                    "ECOLOGICAL_R02_SOURCE_CATEGORY_WITNESS_DENIAL_BINDING_MISMATCH",
                )
            expected_facts.update({
                "source_identity_before_digest": source_identity_digest,
                "source_transition_result_digest": frame.source_transition_result_digest,
                "source_category_before_ref": transition.source_category_before_ref,
                "source_category_after_ref": transition.source_category_after_ref,
                "source_category_transition_witness_digest": transition.source_category_transition_witness_digest,
                "source_category_witness_json": canonical_witness_json,
                "source_category_witness_digest": category_witness.content_digest,
                "source_category_alienation_fact_digest": transition.category_alienation_fact_digest,
                "transition_order_digest": frame.transition_order_digest,
            })
        elif kind == "TARGET_IDENTITY_NONINHERITANCE":
            successor_binding = next(item for item in frame.successor_proof_bindings if item.successor_ref == subject)
            expected_facts.update({
                "source_identity_before_digest": source_identity_digest,
                "successor_identity_projection_digest": successor_projection_digests[subject],
                "noninheritance_proof_ref": successor_binding.identity_noninheritance_proof_ref,
            })
        elif kind == "TRANSITION_NECESSITY":
            successor_binding = next(item for item in frame.successor_proof_bindings if item.successor_ref == subject)
            expected_facts.update({
                "successor_identity_projection_digest": successor_projection_digests[subject],
                "transition_order_digest": frame.transition_order_digest,
                "necessity_proof_ref": successor_binding.transition_necessity_proof_ref,
            })
        elif kind == "TRANSITION_ORDERED":
            expected_facts.update({
                "transition_order_digest": frame.transition_order_digest,
                "transition_order_proof_ref": frame.transition_order_proof_ref,
                "baseline_scope_basis_digest": boundary.baseline_scope_basis_digest,
                "expanded_scope_basis_digest": boundary.expanded_scope_basis_digest,
            })
        elif kind == "EVOLUTION_DENIAL_COLLAPSES_SOURCE_AND_TARGET_IDENTITY":
            element = element_by_ref[subject]
            expected_facts.update({
                "element_binding_digest": digest(element.body()),
                "denial_witness_digest": element.denial_witness_digest,
                "counterfactual_relation_basis_digest": element.counterfactual_relation_basis_digest,
                "ca_participant_refs_digest": digest(element.ca_participant_refs),
                "p_id_denial_proof_refs_digest": digest(element.p_id_denial_proof_refs),
                "relation_collapse_digest": digest({
                    "schema": "lcse-r02-element-relation-collapse/1",
                    "relation_ref": constraint.relation_ref,
                    "element_ref": subject,
                    "counterfactual_relation_basis_digest": element.counterfactual_relation_basis_digest,
                    "proof_target_assignment_digest": constraint.proof_target_assignment_digest,
                    "effect": "RELATION_COLLAPSED",
                }),
            })
        expected_facts["frame_digest"] = frame.content_digest
        if facts != expected_facts:
            return result(EcologicalRelationSemanticStatus.REJECTED,
                          "ECOLOGICAL_R02_WITNESS_FACT_RECOMPUTATION_MISMATCH",
                          extensions=tuple(successor_extensions),
                          proof_context={
                              "witness": (kind, subject),
                              "expected_facts": expected_facts,
                              "actual_facts": facts,
                          })

    proof_bindings = {item.proof_ref: item for item in artifact.proof_reference_bindings}
    expected_role_subjects = {}
    expected_role_fact_digests = {}

    def add_role_subject(proof_ref, role, subject, semantic_fact_digest):
        if (
            proof_ref in expected_role_subjects
            or not isinstance(semantic_fact_digest, str)
            or len(semantic_fact_digest) != 64
            or any(char not in "0123456789abcdef" for char in semantic_fact_digest)
        ):
            return False
        expected_role_subjects[proof_ref] = (role, subject)
        expected_role_fact_digests[proof_ref] = semantic_fact_digest
        return True

    for identity_binding in artifact.participant_identity_bindings:
        projection_digest = projection_by_ref.get(identity_binding.participant_ref)
        if not add_role_subject(
            identity_binding.proof_ref, "PARTICIPANT_P_ID_IDENTITY",
            identity_binding.participant_ref, projection_digest,
        ):
            return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                          "ECOLOGICAL_R02_PROOF_ROLE_COLLISION")

    independence_refs = tuple(obligation_map["PARTICIPANT_IDENTITY_INDEPENDENCE"].required_proof_refs)
    independence_subjects = []
    for proof_ref in independence_refs:
        binding = proof_bindings.get(proof_ref)
        independence_fact_digest = (
            digest({
                "schema": "lcse-r02-participant-identity-independence-fact/1",
                "participant_ref": binding.subject_ref,
                "participant_projection_digest": projection_by_ref.get(binding.subject_ref),
                "other_participant_projection_digests": tuple(sorted(
                    (ref, projection_by_ref[ref])
                    for ref in participants if ref != binding.subject_ref
                )),
                "relation_constraint_basis_digest": constraint.relation_constraint_basis_digest,
            })
            if binding is not None and binding.subject_ref in participants else ""
        )
        if (
            binding is None
            or binding.semantic_role != "R02_PARTICIPANT_IDENTITY_INDEPENDENCE"
            or binding.subject_ref not in participants
            or not add_role_subject(
                proof_ref, "R02_PARTICIPANT_IDENTITY_INDEPENDENCE",
                binding.subject_ref, independence_fact_digest,
            )
        ):
            return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                          "ECOLOGICAL_R02_PARTICIPANT_INDEPENDENCE_ROLE_SUBJECT_INVALID")
        independence_subjects.append(binding.subject_ref)
    if (
        len(independence_refs) != len(participants)
        or tuple(sorted(independence_subjects)) != tuple(sorted(participants))
    ):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_PARTICIPANT_INDEPENDENCE_SUBJECT_COVERAGE_INVALID")

    element_establishment_refs = tuple(sorted(item.constraint_proof_ref for item in elements))
    if (
        tuple(sorted(obligation_map["R_SN_DERIVED_FROM_PARTICIPANT_P_ID"].required_proof_refs))
            != element_establishment_refs
        or tuple(sorted(obligation_map["RELATION_CONSTRAINT_ELEMENTS_ESTABLISHED"].required_proof_refs))
            != element_establishment_refs
    ):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_RSN_ESTABLISHMENT_PROOF_COVERAGE_INVALID")
    for element in elements:
        if not add_role_subject(
            element.constraint_proof_ref, "R02_RSN_ELEMENT_ESTABLISHMENT",
            element.constraint_ref, element.constraint_body_digest,
        ):
            return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                          "ECOLOGICAL_R02_PROOF_ROLE_COLLISION")

    scope_refs = tuple(obligation_map["SCOPE_EVIDENCE_DOMAIN_RULE_PARAMETER_SNAPSHOT_BINDING"].required_proof_refs)
    if not scope_refs:
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_SCOPE_BINDING_PROOF_MISSING")
    scope_binding_fact_digest = digest({
        "schema": "lcse-r02-scope-evidence-rule-parameter-binding-fact/1",
        "scope_id": scope_snapshot.scope_id,
        "scope_basis_digest": scope_snapshot.relation_basis_digest,
        "evidence_snapshot_digest": evidence_snapshot_digest,
        "rule_snapshot_digest": dict(scope_snapshot.parameter_digests).get("rule_snapshot", ""),
        "parameter_boundary_digest": boundary.boundary_digest,
    })
    for proof_ref in scope_refs:
        if not add_role_subject(
            proof_ref, "R02_SCOPE_EVIDENCE_RULE_PARAMETER_BINDING",
            scope_snapshot.scope_id, scope_binding_fact_digest,
        ):
            return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                          "ECOLOGICAL_R02_PROOF_ROLE_COLLISION")

    expected_minimality_refs = tuple(sorted(
        ref for item in elements
        for ref in (item.minimality_proof_ref, *item.p_id_denial_proof_refs)
    ))
    if tuple(sorted(obligation_map["RELATION_CONSTRAINT_ELEMENTS_MINIMAL"].required_proof_refs)) != expected_minimality_refs:
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_RSN_MINIMALITY_PROOF_COVERAGE_INVALID")
    for element in elements:
        if not add_role_subject(
            element.minimality_proof_ref, "R02_RSN_ELEMENT_DENIAL_COLLAPSE",
            element.constraint_ref, element.denial_witness_digest,
        ):
            return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                          "ECOLOGICAL_R02_PROOF_ROLE_COLLISION")
        for denial_proof_ref, participant_ref in element.p_id_denial_subject_bindings:
            denial_fact_digest = digest({
                "schema": "lcse-r02-participant-p-id-denial-fact/1",
                "relation_ref": constraint.relation_ref,
                "element_ref": element.constraint_ref,
                "participant_ref": participant_ref,
                "denial_witness_digest": element.denial_witness_digest,
                "counterfactual_scope_digest": element.counterfactual_scope_digest,
                "counterfactual_evidence_snapshot_digest": element.counterfactual_evidence_snapshot_digest,
                "counterfactual_object_domain_digest": element.counterfactual_object_domain_digest,
                "counterfactual_relation_basis_digest": element.counterfactual_relation_basis_digest,
                "effect": "PARTICIPANT_IDENTITY_COLLAPSED",
            })
            if not add_role_subject(
                denial_proof_ref, "R02_PARTICIPANT_P_ID_DENIAL",
                participant_ref, denial_fact_digest,
            ):
                return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                              "ECOLOGICAL_R02_PROOF_ROLE_COLLISION")

    expected_non_substitution_refs = tuple(sorted(item.non_substitution_proof_ref for item in elements))
    if tuple(sorted(obligation_map["RELATION_CONSTRAINT_ELEMENTS_NON_SUBSTITUTABLE"].required_proof_refs)) != expected_non_substitution_refs:
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_RSN_NON_SUBSTITUTION_PROOF_COVERAGE_INVALID")
    for element in elements:
        if not add_role_subject(
            element.non_substitution_proof_ref, "R02_RSN_ELEMENT_NON_SUBSTITUTION",
            element.constraint_ref, element.non_substitution_witness_digest,
        ):
            return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                          "ECOLOGICAL_R02_PROOF_ROLE_COLLISION")

    expected_specific_roles = (
        (constraint.environment_parameter_proof_ref,
         "R02_ENVIRONMENT_PARAMETER_ANCHOR", boundary.parameter_ref, boundary.boundary_digest),
        (source_breakage_refs[0], "R02_SOURCE_CORE_BREAKAGE", source_ref,
         frame.source_transition_result.core_breakage_fact_digest),
        (source_alienation_refs[0], "R02_SOURCE_CATEGORICAL_ALIENATION", source_ref,
         frame.source_transition_result.category_alienation_fact_digest),
        (frame.transition_order_proof_ref, "R02_TRANSITION_ORDER", constraint.relation_ref,
         frame.transition_order_digest),
    )
    for proof_ref, role, subject, semantic_fact_digest in expected_specific_roles:
        if not add_role_subject(proof_ref, role, subject, semantic_fact_digest):
            return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                          "ECOLOGICAL_R02_PROOF_ROLE_COLLISION")
    for successor_ref in successors:
        successor_binding = next(
            item for item in frame.successor_proof_bindings
            if item.successor_ref == successor_ref
        )
        noninheritance_fact_digest = digest({
            "schema": "lcse-r02-target-identity-noninheritance-fact/1",
            "source_identity_before_digest": source_identity_digest,
            "successor_ref": successor_ref,
            "successor_identity_projection_digest": successor_projection_digests[successor_ref],
            "noninheritance_proof_ref": successor_binding.identity_noninheritance_proof_ref,
        })
        necessity_fact_digest = digest({
            "schema": "lcse-r02-transition-necessity-fact/1",
            "successor_ref": successor_ref,
            "successor_identity_projection_digest": successor_projection_digests[successor_ref],
            "transition_order_digest": frame.transition_order_digest,
            "necessity_proof_ref": successor_binding.transition_necessity_proof_ref,
        })
        for proof_ref, role, semantic_fact_digest in (
            (successor_binding.identity_noninheritance_proof_ref,
             "R02_TARGET_IDENTITY_NONINHERITANCE", noninheritance_fact_digest),
            (successor_binding.transition_necessity_proof_ref,
             "R02_TRANSITION_NECESSITY", necessity_fact_digest),
        ):
            if not add_role_subject(proof_ref, role, successor_ref, semantic_fact_digest):
                return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                              "ECOLOGICAL_R02_PROOF_ROLE_COLLISION")

    expected_denial_refs = expected_minimality_refs
    if tuple(sorted(obligation_map["EVOLUTION_DENIAL_COLLAPSES_SOURCE_AND_TARGET_IDENTITY"].required_proof_refs)) != expected_denial_refs:
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_EVOLUTION_DENIAL_PROOF_COVERAGE_INVALID")

    if set(expected_role_subjects) != set(proof_bindings):
        return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                      "ECOLOGICAL_R02_PROOF_ROLE_REFERENCE_COVERAGE_INVALID",
                      proof_context={
                          "missing_role_refs": tuple(sorted(set(proof_bindings) - set(expected_role_subjects))),
                          "unbound_role_refs": tuple(sorted(set(expected_role_subjects) - set(proof_bindings))),
                      })
    for proof_ref, (expected_role, expected_subject) in expected_role_subjects.items():
        binding = proof_bindings[proof_ref]
        if (
            binding.semantic_role != expected_role
            or binding.subject_ref != expected_subject
        ):
            return result(EcologicalRelationSemanticStatus.INCONCLUSIVE,
                          "ECOLOGICAL_R02_SOURCE_PROOF_ROLE_SUBJECT_BINDING_MISSING",
                          extensions=tuple(successor_extensions),
                          proof_context={"proof_ref": proof_ref, "expected_role": expected_role, "expected_subject": expected_subject})

    if set(expected_role_fact_digests) != set(expected_role_subjects):
        return result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "ECOLOGICAL_R02_SOURCE_PROOF_FACT_BINDING_COVERAGE_INVALID",
        )
    for proof_ref, expected_digest in expected_role_fact_digests.items():
        binding = proof_bindings[proof_ref]
        if binding.semantic_fact_digest != expected_digest:
            return result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "ECOLOGICAL_R02_SOURCE_PROOF_FACT_BINDING_MISSING",
                extensions=tuple(successor_extensions),
                proof_context={"proof_ref": proof_ref, "expected_semantic_fact_digest": expected_digest},
            )

    return _make_result(
        EcologicalRelationSemanticStatus.PROVEN, rule_ref, constraint,
        scope_snapshot, evidence_snapshot_digest,
        extensions=tuple(successor_extensions),
        proof_context={
            "source_identity_before_digest": source_identity_digest,
            "source_transition_result_digest": frame.source_transition_result_digest,
            "transition_order_digest": frame.transition_order_digest,
            "environment_parameter_boundary_digest": boundary.boundary_digest,
            "successor_identity_projection_digests": tuple((ref, successor_projection_digests[ref]) for ref in successors),
            "witness_manifest_digest": manifest.content_digest,
            "verified_proof_refs": tuple(sorted(verified_proof_refs)),
        },
    )


def verify_ecological_relation_semantics(
    *,
    constraint: EcologicalRelationConstraint,
    scope_snapshot: Any,
    evidence_snapshot_digest: str,
    participant_identity_evidence: Mapping[str, tuple[Any, Any]],
    artifact: Any = None,
    proof_reference_attestations: tuple[Any, ...] = (),
    verified_proof_refs: tuple[str, ...] = (),
    verified_p_id_receipt_refs: tuple[str, ...] = (),
    relation_certificate: Any = None,
    allow_unformalized_candidate: bool = False,
    counterfactual_frames: tuple[Any, ...] = (),
) -> EcologicalRelationSemanticResult:
    """Recompute relation membership from independently verified P_id certificates.

    The caller must verify P_id receipt/contract signatures, revocation and
    source-proof closure before invoking this function.
    """
    kind = getattr(constraint.relation_kind, "value", constraint.relation_kind)
    if kind == EcologicalRelationKind.ENVIRONMENT_EVOLUTION.value:
        if (
            not allow_unformalized_candidate
            and ecological_relation_availability(
                EcologicalRelationKind.ENVIRONMENT_EVOLUTION
            ) is not EcologicalRelationAvailability.FORMALIZED
        ):
            return _make_result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "rule:lcse.ecological.unformalized",
                constraint, scope_snapshot, evidence_snapshot_digest,
                issues=("ECOLOGICAL_RELATION_KIND_NOT_FORMALIZED",),
            )
        return _environment_evolution_semantics(
            constraint=constraint,
            scope_snapshot=scope_snapshot,
            evidence_snapshot_digest=evidence_snapshot_digest,
            participant_identity_evidence=participant_identity_evidence,
            artifact=artifact,
            proof_reference_attestations=proof_reference_attestations,
            verified_proof_refs=verified_proof_refs,
            verified_p_id_receipt_refs=verified_p_id_receipt_refs,
            relation_certificate=relation_certificate,
        )
    if kind == EcologicalRelationKind.ENVIRONMENT_DERIVATION.value:
        # Candidate verification is opt-in for the independent V6 engineering
        # replay. Normal callers remain fail-closed until public availability
        # is formally promoted by the ODC-05 acceptance gate.
        if (
            not allow_unformalized_candidate
            and ecological_relation_availability(
                EcologicalRelationKind.ENVIRONMENT_DERIVATION
            ) is not EcologicalRelationAvailability.FORMALIZED
        ):
            return _make_result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "rule:lcse.ecological.unformalized",
                constraint, scope_snapshot, evidence_snapshot_digest,
                issues=("ECOLOGICAL_RELATION_KIND_NOT_FORMALIZED",),
            )
        if getattr(artifact, "schema_version", "") not in {"lcse-ecological-relation-proof/7", "lcse-ecological-relation-proof/8"}:
            return _make_result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE,
                "rule:lcse.ecological.r01.schema7-required",
                constraint, scope_snapshot, evidence_snapshot_digest,
                issues=("ECOLOGICAL_R01_SCHEMA7_ELEMENT_COUNTERFACTUAL_PROOFS_REQUIRED",),
            )
        return _environment_derivation_semantics(
            constraint=constraint,
            scope_snapshot=scope_snapshot,
            evidence_snapshot_digest=evidence_snapshot_digest,
            participant_identity_evidence=participant_identity_evidence,
            artifact=artifact,
            proof_reference_attestations=proof_reference_attestations,
            verified_proof_refs=verified_proof_refs,
            verified_p_id_receipt_refs=verified_p_id_receipt_refs,
            relation_certificate=relation_certificate,
            counterfactual_frames=counterfactual_frames,
        )
    if kind == EcologicalRelationKind.BOUNDARY_EXCLUSION.value:
        rule_ref = BOUNDARY_RULE_REF
    elif kind == EcologicalRelationKind.BINARY_OPPOSITION.value:
        rule_ref = BINARY_RULE_REF
    else:
        return _make_result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE,
            "rule:lcse.ecological.unformalized",
            constraint, scope_snapshot, evidence_snapshot_digest,
            issues=("ECOLOGICAL_RELATION_KIND_NOT_FORMALIZED",),
        )

    object_domain = scope_snapshot.object_domain
    closure_status = getattr(object_domain.closure_status, "value", object_domain.closure_status)
    if closure_status != "CLOSED_PROVEN" or not object_domain.closure_certificate_ref:
        return _make_result(
            EcologicalRelationSemanticStatus.INCONCLUSIVE, rule_ref,
            constraint, scope_snapshot, evidence_snapshot_digest,
            issues=("ECOLOGICAL_RELATION_OBJECT_DOMAIN_NOT_CLOSED",),
        )
    universe = tuple(sorted(entry.object_ref for entry in object_domain.entries))
    participants = tuple(constraint.participant_refs)
    if (
        not universe or len(set(universe)) != len(universe)
        or len(participants) < 2 or len(set(participants)) != len(participants)
        or participants != tuple(sorted(participants))
    ):
        return _make_result(
            EcologicalRelationSemanticStatus.REJECTED, rule_ref,
            constraint, scope_snapshot, evidence_snapshot_digest,
            issues=("ECOLOGICAL_RELATION_PARTICIPANT_OR_UNIVERSE_INVALID",),
        )
    if kind == EcologicalRelationKind.BINARY_OPPOSITION.value and len(participants) != 2:
        return _make_result(
            EcologicalRelationSemanticStatus.REJECTED, rule_ref,
            constraint, scope_snapshot, evidence_snapshot_digest,
            issues=("ECOLOGICAL_BINARY_OPPOSITION_REQUIRES_EXACTLY_TWO_PARTICIPANTS",),
        )
    identity_targets = tuple(scope_snapshot.identity_target_refs) or (scope_snapshot.target_ref,)
    relation_refs = {
        binding.semantic_ref for binding in scope_snapshot.semantic_domain.bindings
        if binding.kind == "RELATION"
    }
    graph_domain = SimpleNamespace(
        object_refs=frozenset(universe), relation_refs=frozenset(relation_refs),
    )
    if (
        not set(participants).issubset(set(identity_targets))
        or constraint.relation_ref not in relation_refs
        or tuple(constraint.validate(graph_domain))
    ):
        return _make_result(
            EcologicalRelationSemanticStatus.REJECTED, rule_ref,
            constraint, scope_snapshot, evidence_snapshot_digest,
            issues=("ECOLOGICAL_RELATION_SCOPE_OR_CONSTRAINT_INVALID",),
        )

    extensions: list[tuple[str, tuple[str, ...]]] = []
    for participant in participants:
        pair = participant_identity_evidence.get(participant)
        if pair is None or len(pair) != 2:
            return _make_result(
                EcologicalRelationSemanticStatus.INCONCLUSIVE, rule_ref,
                constraint, scope_snapshot, evidence_snapshot_digest,
                extensions=tuple(extensions),
                issues=("ECOLOGICAL_RELATION_PARTICIPANT_P_ID_EVIDENCE_MISSING",),
            )
        contract, record = pair
        try:
            extension = _participant_extension(
                participant, contract, record, scope_snapshot,
                universe, evidence_snapshot_digest,
            )
        except ValueError as exc:
            if str(exc) in {
                "ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_NOT_CLOSED",
                "ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_UNKNOWN",
            }:
                return _make_result(
                    EcologicalRelationSemanticStatus.INCONCLUSIVE, rule_ref,
                    constraint, scope_snapshot, evidence_snapshot_digest,
                    extensions=tuple(extensions),
                    issues=("ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_UNKNOWN",),
                )
            if str(exc) == "ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_CONFLICT":
                return _make_result(
                    EcologicalRelationSemanticStatus.CONFLICT, rule_ref,
                    constraint, scope_snapshot, evidence_snapshot_digest,
                    extensions=tuple(extensions),
                    issues=("ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_CONFLICT",),
                )
            raise
        if extension is None:
            return _make_result(
                EcologicalRelationSemanticStatus.REJECTED, rule_ref,
                constraint, scope_snapshot, evidence_snapshot_digest,
                extensions=tuple(extensions),
                issues=("ECOLOGICAL_RELATION_PARTICIPANT_P_ID_CERTIFICATE_BINDING_INVALID",),
            )
        extensions.append((participant, extension))

    sets = [set(extension) for _, extension in extensions]
    intersection: set[str] = set()
    for index, left in enumerate(sets):
        for right in sets[index + 1:]:
            intersection.update(left.intersection(right))
    uncovered = set(universe).difference(set().union(*sets))
    status = EcologicalRelationSemanticStatus.PROVEN
    issues: tuple[str, ...] = ()
    if intersection:
        status = EcologicalRelationSemanticStatus.REJECTED
        issues = ("ECOLOGICAL_RELATION_BOUNDARY_INTERSECTION_NONEMPTY",)
    elif kind == EcologicalRelationKind.BINARY_OPPOSITION.value and uncovered:
        status = EcologicalRelationSemanticStatus.REJECTED
        issues = ("ECOLOGICAL_BINARY_OPPOSITION_DOMAIN_NOT_EXHAUSTIVELY_PARTITIONED",)
    return _make_result(
        status, rule_ref, constraint, scope_snapshot, evidence_snapshot_digest,
        extensions=tuple(extensions),
        intersection=tuple(sorted(intersection)),
        uncovered=tuple(sorted(uncovered)),
        issues=issues,
    )
