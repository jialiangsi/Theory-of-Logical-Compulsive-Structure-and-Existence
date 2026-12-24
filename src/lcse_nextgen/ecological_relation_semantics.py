"""Bounded finite semantics for selected ecological relation kinds.

Only boundary exclusion and binary opposition are formalized here. Their
claims are limited to a closed, frozen OpenDomain object universe. All other
ecological relation kinds remain explicitly inconclusive.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping
from types import SimpleNamespace

from .eag_ps import digest
from .model import FourValue
from .relation_semantics import EcologicalRelationKind, EcologicalRelationConstraint

SEMANTICS_VERSION = "LCSE-ECOLOGICAL-RELATION-SEM/0.1.0"
BOUNDARY_RULE_REF = "rule:lcse.ecological.boundary-exclusion.finite-extensional/0.1.0"
BINARY_RULE_REF = "rule:lcse.ecological.binary-opposition.closed-complement/0.1.0"


class EcologicalRelationSemanticStatus(str, Enum):
    PROVEN = "PROVEN"
    REJECTED = "REJECTED"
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
        if any(value in {FourValue.UNKNOWN, FourValue.CONFLICT} for value in values):
            raise ValueError("ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_NOT_CLOSED")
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
            tuple((object_ref, truth[candidate_id][object_ref]) for object_ref in universe),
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


def verify_ecological_relation_semantics(
    *,
    constraint: EcologicalRelationConstraint,
    scope_snapshot: Any,
    evidence_snapshot_digest: str,
    participant_identity_evidence: Mapping[str, tuple[Any, Any]],
) -> EcologicalRelationSemanticResult:
    """Recompute relation membership from independently verified P_id certificates.

    The caller must verify P_id receipt/contract signatures, revocation and
    source-proof closure before invoking this function.
    """
    kind = getattr(constraint.relation_kind, "value", constraint.relation_kind)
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
            if str(exc) == "ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_NOT_CLOSED":
                return _make_result(
                    EcologicalRelationSemanticStatus.INCONCLUSIVE, rule_ref,
                    constraint, scope_snapshot, evidence_snapshot_digest,
                    extensions=tuple(extensions),
                    issues=("ECOLOGICAL_RELATION_P_ID_TRUTH_TABLE_NOT_CLOSED",),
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
