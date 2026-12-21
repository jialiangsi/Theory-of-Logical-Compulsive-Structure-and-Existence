"""Evidence-bound derivation of finite P(S) candidate truth tables.

Field/value claims are explicit bindings into an immutable EvidenceGraph. Missing
claims remain UNKNOWN; no closed-world or semantic truth is inferred from absence.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from types import MappingProxyType
from datetime import datetime
from typing import Mapping

from .eag_ps import (
    CandidateGeneration, CandidateAtom, canonical_json, digest, validate_candidate_generation,
    _valid_value,
)
from .evidence import EvidenceGraph
from .model import FourValue


@dataclass(frozen=True)
class PSEvidenceBinding:
    object_ref: str
    field: str
    presence_claim_id: str
    value_claim_ids: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class PSEvidenceProjection:
    truth_table: Mapping[str, Mapping[str, FourValue]]
    evidence_refs: tuple[str, ...]
    evidence_snapshot_digest: str
    bindings_digest: str


def build_ps_evidence_bindings(
    evidence_graph: EvidenceGraph,
    *,
    universe: tuple[str, ...],
    schema: Mapping[str, str],
    scope_id: str,
    semantic_version: str,
) -> tuple[PSEvidenceBinding, ...]:
    """Build deterministic object/field bindings from explicit graph claims.

    Presence claims use predicate_ref="exists:<field>" and object_ref="true".
    Value claims use predicate_ref=<field> and object_ref=<canonical JSON value>.
    A missing presence/value claim is deliberately left unbound and later yields
    UNKNOWN; absence is never treated as FALSE by this adapter.
    """
    if not isinstance(evidence_graph, EvidenceGraph):
        raise ValueError("PS_EVIDENCE_GRAPH_REQUIRED")
    if (
        not isinstance(universe, tuple) or not universe
        or any(not isinstance(x, str) or not x for x in universe)
        or len(universe) != len(set(universe))
    ):
        raise ValueError("PS_EVIDENCE_UNIVERSE_INVALID")
    if not isinstance(schema, Mapping) or not schema:
        raise ValueError("PS_EVIDENCE_SCHEMA_INVALID")
    if (
        not isinstance(scope_id, str) or not scope_id
        or not isinstance(semantic_version, str) or not semantic_version
    ):
        raise ValueError("PS_EVIDENCE_CONTEXT_REQUIRED")
    supported_types={"Bool","Int","Real","String","Entity","Event","State","Relation","Time","Space"}
    if any(
        not isinstance(field,str) or not field.strip()
        or not isinstance(field_type,str) or field_type not in supported_types
        for field,field_type in schema.items()
    ):
        raise ValueError("PS_EVIDENCE_SCHEMA_FIELD_INVALID")
    fields = tuple(sorted(schema))

    claims_by_subject: dict[str, list] = {}
    for claim in evidence_graph.claims.values():
        if claim.scope_id == scope_id and claim.semantics_version == semantic_version:
            claims_by_subject.setdefault(claim.subject_ref, []).append(claim)

    bindings = []
    for object_ref in sorted(universe):
        claims = claims_by_subject.get(object_ref, ())
        for field in fields:
            presence_claim_id = ""
            values: dict[str, str] = {}
            for claim in claims:
                if claim.predicate_ref == "exists:" + field:
                    if claim.object_ref != "true":
                        raise ValueError("PS_EVIDENCE_PRESENCE_OBJECT_INVALID")
                    if presence_claim_id:
                        raise ValueError("PS_EVIDENCE_DUPLICATE_PRESENCE_CLAIM")
                    presence_claim_id = claim.claim_id
                elif claim.predicate_ref == field:
                    try:
                        parsed_value = json.loads(claim.object_ref)
                        if canonical_json(parsed_value) != claim.object_ref:
                            raise ValueError
                    except (TypeError, ValueError):
                        raise ValueError("PS_EVIDENCE_VALUE_OBJECT_NOT_CANONICAL_JSON") from None
                    if claim.object_ref in values:
                        raise ValueError("PS_EVIDENCE_DUPLICATE_VALUE_CLAIM")
                    values[claim.object_ref] = claim.claim_id
            bindings.append(PSEvidenceBinding(
                object_ref, field, presence_claim_id, tuple(sorted(values.items())),
            ))
    return tuple(bindings)


def derive_ps_truth_table(
    generation: CandidateGeneration,
    *,
    universe: tuple[str, ...],
    evidence_graph: EvidenceGraph,
    bindings: tuple[PSEvidenceBinding, ...],
    scope_id: str,
    semantic_version: str,
    now: datetime,
    frame_claim_id: str | None = None,
    target_structure_ref: str | None = None,
    identity_contract_ref: str | None = None,
    target: tuple[str, ...] | None = None,
) -> PSEvidenceProjection:
    """Derive every candidate/object cell from verified, claim-bound evidence."""
    if not validate_candidate_generation(generation):
        raise ValueError("PS_EVIDENCE_CANDIDATE_GENERATION_INVALID")
    if not isinstance(evidence_graph, EvidenceGraph):
        raise ValueError("PS_EVIDENCE_GRAPH_REQUIRED")
    if (
        not isinstance(now, datetime) or now.tzinfo is None
        or not isinstance(scope_id, str) or not scope_id
        or not isinstance(semantic_version, str) or not semantic_version
    ):
        raise ValueError("PS_EVIDENCE_CONTEXT_INVALID")
    if (
        not isinstance(universe, tuple) or not universe
        or any(not isinstance(x, str) or not x for x in universe)
        or len(universe) != len(set(universe))
    ):
        raise ValueError("PS_EVIDENCE_UNIVERSE_INVALID")
    if not isinstance(bindings, tuple) or any(not isinstance(x, PSEvidenceBinding) for x in bindings):
        raise ValueError("PS_EVIDENCE_BINDINGS_INVALID")

    fields = {atom.field for atom in generation.candidates}
    expected_keys = {(object_ref, field) for object_ref in universe for field in fields}
    binding_map = {(item.object_ref, item.field): item for item in bindings}
    if len(binding_map) != len(bindings) or set(binding_map) != expected_keys:
        raise ValueError("PS_EVIDENCE_BINDING_COVERAGE_MISMATCH")
    field_types = {atom.field: atom.field_type for atom in generation.candidates}
    for item in bindings:
        if (
            not isinstance(item.object_ref,str) or not item.object_ref
            or not isinstance(item.field,str) or item.field not in field_types
            or not isinstance(item.presence_claim_id,str)
            or not isinstance(item.value_claim_ids,tuple)
        ):
            raise ValueError("PS_EVIDENCE_BINDING_SHAPE_INVALID")
        value_keys=[]
        for pair in item.value_claim_ids:
            if (
                not isinstance(pair,tuple) or len(pair)!=2
                or not isinstance(pair[0],str) or not isinstance(pair[1],str) or not pair[1]
            ):
                raise ValueError("PS_EVIDENCE_VALUE_BINDING_SHAPE_INVALID")
            try:
                parsed_value=json.loads(pair[0])
                if canonical_json(parsed_value)!=pair[0]:
                    raise ValueError
            except (TypeError,ValueError):
                raise ValueError("PS_EVIDENCE_VALUE_BINDING_NOT_CANONICAL_JSON") from None
            if parsed_value is not None and not _valid_value(parsed_value,field_types[item.field]):
                raise ValueError("PS_EVIDENCE_VALUE_BINDING_TYPE_INVALID")
            value_keys.append(pair[0])
        if value_keys!=sorted(value_keys) or len(value_keys)!=len(set(value_keys)):
            raise ValueError("PS_EVIDENCE_VALUE_BINDING_ORDER_INVALID")

    assessment_cache = {}
    evidence_refs: set[str] = set()
    frame_args=(frame_claim_id,target_structure_ref,identity_contract_ref,target)
    if any(value is not None for value in frame_args):
        if (
            not isinstance(frame_claim_id,str) or not frame_claim_id
            or not isinstance(target_structure_ref,str) or not target_structure_ref
            or not isinstance(identity_contract_ref,str) or not identity_contract_ref
            or not isinstance(target,tuple)
            or any(not isinstance(x,str) or not x for x in target)
            or len(target)!=len(set(target))
            or not set(target).issubset(set(universe))
        ):
            raise ValueError("PS_EVIDENCE_FRAME_CONTEXT_INVALID")
        frame_claim=evidence_graph.claims.get(frame_claim_id)
        expected_frame=canonical_json({"universe":universe,"target":target})
        if (
            frame_claim is None
            or frame_claim.subject_ref!=target_structure_ref
            or frame_claim.predicate_ref!=identity_contract_ref
            or frame_claim.object_ref!=expected_frame
            or frame_claim.scope_id!=scope_id
            or frame_claim.semantics_version!=semantic_version
        ):
            raise ValueError("PS_EVIDENCE_FRAME_CLAIM_BINDING_MISMATCH")
        frame_assessment=evidence_graph.assess(
            frame_claim_id,scope_id,now=now,subject_ref=target_structure_ref,
        )
        if frame_assessment.value is not FourValue.TRUE:
            raise ValueError("PS_EVIDENCE_FRAME_CLAIM_NOT_SUPPORTED")
        evidence_refs.update(frame_assessment.supporting_refs)
        evidence_refs.update(frame_assessment.refuting_refs)

    def assess_claim(claim_id: str, object_ref: str, predicate_ref: str, object_value: str) -> FourValue:
        claim = evidence_graph.claims.get(claim_id)
        if (
            claim is None
            or claim.subject_ref != object_ref
            or claim.predicate_ref != predicate_ref
            or claim.object_ref != object_value
            or claim.scope_id != scope_id
            or claim.semantics_version != semantic_version
        ):
            raise ValueError("PS_EVIDENCE_CLAIM_BINDING_MISMATCH")
        if claim_id not in assessment_cache:
            assessment_cache[claim_id] = evidence_graph.assess(
                claim_id, scope_id, now=now, subject_ref=object_ref,
            )
        assessment = assessment_cache[claim_id]
        evidence_refs.update(assessment.supporting_refs)
        evidence_refs.update(assessment.refuting_refs)
        return assessment.value

    def negate(value: FourValue) -> FourValue:
        return {
            FourValue.TRUE: FourValue.FALSE,
            FourValue.FALSE: FourValue.TRUE,
            FourValue.UNKNOWN: FourValue.UNKNOWN,
            FourValue.CONFLICT: FourValue.CONFLICT,
        }[value]

    table: dict[str, dict[str, FourValue]] = {
        atom.candidate_id: {} for atom in generation.candidates
    }
    for atom in generation.candidates:
        for object_ref in universe:
            binding = binding_map[(object_ref, atom.field)]
            if atom.op == "EXISTS":
                if not binding.presence_claim_id:
                    value = FourValue.UNKNOWN
                else:
                    value = assess_claim(
                        binding.presence_claim_id, object_ref,
                        "exists:" + atom.field, "true",
                    )
            else:
                value_map = dict(binding.value_claim_ids)
                value_key = canonical_json(atom.value)
                claim_id = value_map.get(value_key)
                if not claim_id:
                    value = FourValue.UNKNOWN
                else:
                    value = assess_claim(claim_id, object_ref, atom.field, value_key)
                    if atom.op == "NE":
                        value = negate(value)
            table[atom.candidate_id][object_ref] = value

    frozen_table = MappingProxyType({
        candidate_id: MappingProxyType(dict(row))
        for candidate_id, row in table.items()
    })
    ordered_bindings = tuple(sorted(bindings, key=lambda x: (x.object_ref, x.field)))
    return PSEvidenceProjection(
        frozen_table, tuple(sorted(evidence_refs)), evidence_graph.snapshot_digest,
        digest([asdict(item) for item in ordered_bindings]),
    )
