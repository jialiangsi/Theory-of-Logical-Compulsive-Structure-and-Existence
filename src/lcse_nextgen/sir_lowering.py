"""Adjacent-layer SIR lowering contract and independent preservation gate.

This module validates compiler-pass claims. It does not invent lowering semantics:
a concrete pass and an independent certificate verifier must be injected.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Mapping, Protocol

from .eag_ps import digest
from .model import CheckStatus
from .sir_v2 import AbstractionLayer, SIRModuleV2, sir_v2_hash


LAYER_ORDER = (
    AbstractionLayer.INTENT,
    AbstractionLayer.COGNITION,
    AbstractionLayer.SCHEDULING,
    AbstractionLayer.COMPUTE_PRIMITIVE,
    AbstractionLayer.HARDWARE_PRIMITIVE,
)


@dataclass(frozen=True)
class SIRTransformation:
    transformation_id: str
    source_sir_hash: str
    target_sir_hash: str
    source_layer: AbstractionLayer
    target_layer: AbstractionLayer
    rule_ref: str
    rule_version: str
    structure_map: Mapping[str, tuple[str, ...]]
    relation_map: Mapping[str, tuple[str, ...]]
    constraint_map: Mapping[str, tuple[str, ...]]
    operation_map: Mapping[str, tuple[str, ...]]
    event_map: Mapping[str, tuple[str, ...]]
    source_map_ref: str
    proof_obligation_refs: tuple[str, ...]
    preservation_certificate_ref: str
    checker_ref: str

    def payload(self) -> dict:
        return {
            "transformation_id": self.transformation_id,
            "source_sir_hash": self.source_sir_hash,
            "target_sir_hash": self.target_sir_hash,
            "source_layer": self.source_layer.value,
            "target_layer": self.target_layer.value,
            "rule_ref": self.rule_ref,
            "rule_version": self.rule_version,
            "structure_map": {k: list(v) for k, v in sorted(self.structure_map.items())},
            "relation_map": {k: list(v) for k, v in sorted(self.relation_map.items())},
            "constraint_map": {k: list(v) for k, v in sorted(self.constraint_map.items())},
            "operation_map": {k: list(v) for k, v in sorted(self.operation_map.items())},
            "event_map": {k: list(v) for k, v in sorted(self.event_map.items())},
            "source_map_ref": self.source_map_ref,
            "proof_obligation_refs": list(self.proof_obligation_refs),
            "preservation_certificate_ref": self.preservation_certificate_ref,
            "checker_ref": self.checker_ref,
        }

    @property
    def transformation_digest(self) -> str:
        return digest(self.payload())


@dataclass(frozen=True)
class TransformationValidation:
    valid: bool
    issues: tuple[str, ...]
    source_sir_hash: str
    target_sir_hash: str
    transformation_digest: str


class SIRTransformationCertificateVerifier(Protocol):
    checker_id: str

    def verify(self, transformation: SIRTransformation, source: SIRModuleV2,
               target: SIRModuleV2, *, now: datetime) -> bool: ...


def next_layer(layer: AbstractionLayer) -> AbstractionLayer | None:
    if not isinstance(layer, AbstractionLayer):
        raise ValueError("SIR_LAYER_INVALID")
    index = LAYER_ORDER.index(layer)
    return LAYER_ORDER[index + 1] if index + 1 < len(LAYER_ORDER) else None


def validate_sir_transformation(
    source: SIRModuleV2,
    target: SIRModuleV2,
    transformation: SIRTransformation,
    *,
    verifier: SIRTransformationCertificateVerifier | None,
    now: datetime,
) -> TransformationValidation:
    """Fail closed unless a complete adjacent-layer mapping is independently attested."""
    issues: list[str] = []
    try:
        source_hash = sir_v2_hash(source) if isinstance(source, SIRModuleV2) else ""
    except (TypeError, ValueError, AttributeError, KeyError):
        source_hash = ""
    try:
        target_hash = sir_v2_hash(target) if isinstance(target, SIRModuleV2) else ""
    except (TypeError, ValueError, AttributeError, KeyError):
        target_hash = ""

    if not isinstance(source, SIRModuleV2) or not isinstance(target, SIRModuleV2):
        issues.append("SIR_TRANSFORMATION_MODULE_TYPES_INVALID")
    if not isinstance(transformation, SIRTransformation):
        issues.append("SIR_TRANSFORMATION_CONTRACT_REQUIRED")
        return TransformationValidation(False, tuple(issues), source_hash, target_hash, "")
    if not isinstance(now, datetime) or now.tzinfo is None:
        issues.append("SIR_TRANSFORMATION_TIME_MUST_BE_AWARE")

    required = (
        transformation.transformation_id, transformation.rule_ref,
        transformation.rule_version, transformation.source_map_ref,
        transformation.preservation_certificate_ref, transformation.checker_ref,
    )
    if any(not isinstance(x, str) or not x.strip() for x in required):
        issues.append("SIR_TRANSFORMATION_REQUIRED_REFERENCE_MISSING")
    for value in (transformation.source_sir_hash, transformation.target_sir_hash):
        if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            issues.append("SIR_TRANSFORMATION_HASH_INVALID")
    if transformation.source_sir_hash != source_hash or transformation.target_sir_hash != target_hash:
        issues.append("SIR_TRANSFORMATION_HASH_MISMATCH")

    if isinstance(source, SIRModuleV2) and isinstance(target, SIRModuleV2):
        expected_next = next_layer(source.abstraction_layer)
        if transformation.source_layer is not source.abstraction_layer:
            issues.append("SIR_TRANSFORMATION_SOURCE_LAYER_MISMATCH")
        if transformation.target_layer is not target.abstraction_layer:
            issues.append("SIR_TRANSFORMATION_TARGET_LAYER_MISMATCH")
        if expected_next is None or target.abstraction_layer is not expected_next:
            issues.append("SIR_LOWERING_MUST_ADVANCE_ONE_ADJACENT_LAYER")
        if source.abstraction_layer is not transformation.source_layer or target.abstraction_layer is not transformation.target_layer:
            issues.append("SIR_TRANSFORMATION_LAYER_BINDING_MISMATCH")
        stable_fields = (
            ("sir_version", source.sir_version, target.sir_version),
            ("semantic_version", source.semantic_version, target.semantic_version),
            ("scope_id", source.scope_id, target.scope_id),
            ("anchor_reference", source.anchor.reference_ref, target.anchor.reference_ref),
            ("anchor_scope", source.anchor.scope_id, target.anchor.scope_id),
            ("anchor_version", source.anchor.version, target.anchor.version),
            ("target_structure", source.target_structure_ref, target.target_structure_ref),
            ("target_structure_version", source.target_structure_version, target.target_structure_version),
            ("identity_contract", source.identity_contract_ref, target.identity_contract_ref),
            ("evidence_graph_ref", source.evidence_graph_ref, target.evidence_graph_ref),
            ("evidence_snapshot_ref", source.evidence_snapshot_ref, target.evidence_snapshot_ref),
            ("evidence_snapshot_digest", source.evidence_snapshot_digest, target.evidence_snapshot_digest),
            ("precision", source.precision, target.precision),
            ("computation_precision", source.computation_precision, target.computation_precision),
        )
        for label, left, right in stable_fields:
            if left != right:
                issues.append("SIR_TRANSFORMATION_UNPRESERVED_" + label.upper())

        def check_total_map(label, mapping, source_ids, target_ids):
            if not isinstance(mapping, Mapping) or set(mapping) != source_ids:
                issues.append("SIR_TRANSFORMATION_" + label + "_MAP_NOT_TOTAL")
                return
            for source_id, targets in mapping.items():
                if (not isinstance(targets, tuple) or not targets
                    or any(not isinstance(x, str) or x not in target_ids for x in targets)
                    or len(set(targets)) != len(targets)):
                    issues.append("SIR_TRANSFORMATION_" + label + "_MAP_TARGET_INVALID:" + str(source_id))
        source_structures = {f"{x.ref.structure_id}@{x.ref.version}" for x in source.structures}
        target_structures = {f"{x.ref.structure_id}@{x.ref.version}" for x in target.structures}
        source_relations = {x.relation_id for x in source.relations}
        target_relations = {x.relation_id for x in target.relations}
        source_constraints = {x.constraint_id for x in source.constraints}
        target_constraints = {x.constraint_id for x in target.constraints}
        source_operations = {x.nmind_id for x in source.think_graph.nodes}
        target_operations = {x.nmind_id for x in target.think_graph.nodes}
        source_events = {x.event_id for x in source.events}
        target_events = {x.event_id for x in target.events}
        check_total_map("STRUCTURE", transformation.structure_map, source_structures, target_structures)
        check_total_map("RELATION", transformation.relation_map, source_relations, target_relations)
        check_total_map("CONSTRAINT", transformation.constraint_map, source_constraints, target_constraints)
        check_total_map("OPERATION", transformation.operation_map, source_operations, target_operations)
        check_total_map("EVENT", transformation.event_map, source_events, target_events)
        if isinstance(transformation.constraint_map, Mapping):
            source_by_id = {x.constraint_id: x for x in source.constraints}
            target_by_id = {x.constraint_id: x for x in target.constraints}
            for source_id, targets in transformation.constraint_map.items():
                if source_id in source_by_id and isinstance(targets, tuple):
                    for target_id in targets:
                        if target_id in target_by_id and target_by_id[target_id].kind is not source_by_id[source_id].kind:
                            issues.append("SIR_TRANSFORMATION_CONSTRAINT_CLASSIFICATION_CHANGED:" + str(source_id))
        if isinstance(transformation.structure_map, Mapping):
            source_by_key = {f"{x.ref.structure_id}@{x.ref.version}": x for x in source.structures}
            target_by_key = {f"{x.ref.structure_id}@{x.ref.version}": x for x in target.structures}
            for source_key, targets in transformation.structure_map.items():
                original = source_by_key.get(source_key)
                if original is None or not isinstance(targets, tuple):
                    continue
                for target_key in targets:
                    lowered = target_by_key.get(target_key)
                    if lowered is None:
                        continue
                    if (lowered.ref.structure_type != original.ref.structure_type
                        or lowered.ref.scope_id != original.ref.scope_id
                        or lowered.ref.identity_contract_ref != original.ref.identity_contract_ref
                        or lowered.ref.static_dynamic is not original.ref.static_dynamic
                        or lowered.ref.temporal_type is not original.ref.temporal_type
                        or lowered.identity_state is not original.identity_state):
                        issues.append("SIR_TRANSFORMATION_STRUCTURE_SEMANTICS_CHANGED:" + str(source_key))
        if isinstance(transformation.relation_map, Mapping):
            source_rel_by_id = {x.relation_id: x for x in source.relations}
            target_rel_by_id = {x.relation_id: x for x in target.relations}
            source_struct_by_key = {f"{x.ref.structure_id}@{x.ref.version}": x for x in source.structures}
            for source_id, targets in transformation.relation_map.items():
                original = source_rel_by_id.get(source_id)
                if original is None or not isinstance(targets, tuple):
                    continue
                mapped_source_ids = set()
                mapped_target_ids = set()
                for endpoint in original.source_structure_refs:
                    matches = [key for key in source_struct_by_key if key.startswith(endpoint + "@")]
                    for key in matches:
                        mapped = transformation.structure_map.get(key, ())
                        if isinstance(mapped, tuple):
                            mapped_source_ids.update(x.split("@", 1)[0] for x in mapped if isinstance(x, str))
                for endpoint in original.target_structure_refs:
                    matches = [key for key in source_struct_by_key if key.startswith(endpoint + "@")]
                    for key in matches:
                        mapped = transformation.structure_map.get(key, ())
                        if isinstance(mapped, tuple):
                            mapped_target_ids.update(x.split("@", 1)[0] for x in mapped if isinstance(x, str))
                for target_id in targets:
                    lowered = target_rel_by_id.get(target_id)
                    if not isinstance(target_id, str) or (lowered := target_rel_by_id.get(target_id)) is None:
                        continue
                    if (not mapped_source_ids or not mapped_target_ids
                        or lowered.relation_type != original.relation_type
                        or lowered.scope_id != original.scope_id
                        or lowered.validity is not original.validity
                        or lowered.evidence_refs != original.evidence_refs
                        or lowered.parameters != original.parameters
                        or not set(lowered.source_structure_refs).issubset(mapped_source_ids)
                        or not set(lowered.target_structure_refs).issubset(mapped_target_ids)):
                        issues.append("SIR_TRANSFORMATION_RELATION_SEMANTICS_CHANGED:" + str(source_id))
        if isinstance(transformation.event_map, Mapping):
            source_event_by_id = {x.event_id: x for x in source.events}
            target_event_by_id = {x.event_id: x for x in target.events}
            for source_id, targets in transformation.event_map.items():
                original = source_event_by_id.get(source_id)
                if original is None or not isinstance(targets, tuple):
                    continue
                for target_id in targets:
                    lowered = target_event_by_id.get(target_id)
                    if not isinstance(target_id, str) or (lowered := target_event_by_id.get(target_id)) is None:
                        continue
                    if (lowered.goal_ref != original.goal_ref
                        or lowered.status is not original.status
                        or lowered.think_graph_ref != original.think_graph_ref
                        or lowered.evidence_refs != original.evidence_refs
                        or lowered.result_ref != original.result_ref
                        or lowered.version != original.version):
                        issues.append("SIR_TRANSFORMATION_EVENT_SEMANTICS_CHANGED:" + str(source_id))
        if source.anchor != target.anchor:
            issues.append("SIR_TRANSFORMATION_ANCHOR_CONTENT_CHANGED")
        if source.readback_contracts != target.readback_contracts:
            issues.append("SIR_TRANSFORMATION_READBACK_CONTRACT_CHANGED")
        if not set(source.source_refs).issubset(set(target.source_refs)):
            issues.append("SIR_TRANSFORMATION_SOURCE_PROVENANCE_DROPPED")

        target_source_refs = set(target.source_refs)
        target_map_refs = {x.map_id for x in target.source_map} | {x.source_ref for x in target.source_map}
        if transformation.source_map_ref not in target_source_refs | target_map_refs:
            issues.append("SIR_TRANSFORMATION_SOURCE_MAP_REFERENCE_UNBOUND")
        if (not isinstance(transformation.proof_obligation_refs, tuple)
            or not transformation.proof_obligation_refs
            or any(not isinstance(x, str) or not x.strip() for x in transformation.proof_obligation_refs)
            or len(set(transformation.proof_obligation_refs)) != len(transformation.proof_obligation_refs)):
            issues.append("SIR_TRANSFORMATION_PROOF_OBLIGATIONS_REQUIRED")
        else:
            obligations = {x.obligation_id: x for x in target.proof_obligations}
            for ref in transformation.proof_obligation_refs:
                item = obligations.get(ref)
                if item is None or item.status is not CheckStatus.PASS:
                    issues.append("SIR_TRANSFORMATION_PROOF_OBLIGATION_NOT_PASSED:" + str(ref))

    if verifier is None or not callable(getattr(verifier, "verify", None)):
        issues.append("SIR_TRANSFORMATION_INDEPENDENT_VERIFIER_REQUIRED")
    elif isinstance(source, SIRModuleV2) and isinstance(target, SIRModuleV2):
        if transformation.checker_ref != getattr(verifier, "checker_id", None):
            issues.append("SIR_TRANSFORMATION_CHECKER_ID_MISMATCH")
        elif not issues:
            try:
                if verifier.verify(transformation, source, target, now=now) is not True:
                    issues.append("SIR_TRANSFORMATION_PRESERVATION_CERTIFICATE_INVALID")
            except Exception:
                issues.append("SIR_TRANSFORMATION_PRESERVATION_VERIFIER_ERROR")

    try:
        transformation_digest = transformation.transformation_digest
    except (TypeError, ValueError, AttributeError):
        transformation_digest = ""
        issues.append("SIR_TRANSFORMATION_CANONICALIZATION_FAILED")
    return TransformationValidation(not issues, tuple(sorted(set(issues))),
        source_hash, target_hash, transformation_digest)
