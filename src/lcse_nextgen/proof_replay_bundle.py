"""Canonical, replayable input package for an independently operated proof checker.

The bundle transports frozen proof inputs; it is not itself a proof and does not
supply trust roots. The receiving checker must verify all signatures against its
own pinned trust profile and independently replay the certificate.
"""
from __future__ import annotations

from collections.abc import Mapping as ABCMapping
from dataclasses import dataclass, fields, is_dataclass, replace
from threading import RLock
from datetime import datetime, timezone
from enum import Enum
import json
import math
import types
from typing import Any, Mapping, get_args, get_origin, get_type_hints

from .eag_ps import digest
from .evidence_store import EvidenceStoreSnapshot
from .finite_rule_v2 import (
    FiniteRuleExpressionV2, FiniteRuleExpressionV3,
    finite_rule_v2_digest, finite_rule_v3_digest,
    validate_finite_rule_v2, validate_finite_rule_v3,
)
from .locality import LocalProofRecord, LocalScope
from .open_domain_scope import EvidenceDomainSnapshot, OpenDomainScopeSnapshot
from .proof_certificate_v2 import (
    ProofCertificateV2, ProofCertificateNodeV2, P_ID_IDENTITY_NODE_KIND,
    P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
    P_ID_COUNTERFACTUAL_DENIAL_RULE_REF,
    P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION,
    P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST,
)
from .ecological_relation_replay import (
    EcologicalRelationProofArtifact, EcologicalProofReferenceBinding,
)
from .relation_semantics import (
    EcologicalEnvironmentParameterBoundaryV1,
    ecological_relation_precondition_basis_digest,
)
from .ecological_proof_reference_attestations import (
    EcologicalProofReferenceAttestation, validate_proof_source_closure_graph,
    validate_nested_proof_source_edge,
)
from .proof_revalidation import ProofRevalidationPlan, ProofRevalidationTask
from .proof_target_contract import ProofTargetContract
from .rules import RulePublicationReceipt, RuleRecord, rule_record_digest, rule_ref_for_record
from .rule_store import RuleStoreSnapshot


MAX_PROOF_REPLAY_BUNDLE_BYTES = 32 * 1024 * 1024
MAX_PROOF_REPLAY_RULE_ARTIFACTS = 256
MAX_ECOLOGICAL_PROOF_REFERENCE_ATTESTATIONS = 512
MAX_PROOF_SOURCE_CLOSURE_DEPTH = 32


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (bool, str)):
        return value
    if type(value) is int:
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("PROOF_REPLAY_BUNDLE_NONFINITE_NUMBER")
        return value
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, EcologicalRelationProofArtifact):
        return {
            **_jsonable(value.body()),
            "artifact_ref": value.artifact_ref,
        }
    if isinstance(value, EcologicalProofReferenceBinding):
        result = {
            field.name: _jsonable(getattr(value, field.name))
            for field in fields(value) if field.name != "source_evidence_refs"
        }
        if value.source_evidence_refs:
            result["source_evidence_refs"] = _jsonable(value.source_evidence_refs)
        return result
    if is_dataclass(value):
        return {field.name: _jsonable(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("PROOF_REPLAY_BUNDLE_MAPPING_KEY_INVALID")
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonable(item) for item in value]
    raise ValueError("PROOF_REPLAY_BUNDLE_VALUE_NOT_JSON")


def _canonical_bytes(value: Any) -> bytes:
    return json.dumps(
        _jsonable(value), sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def _hydrate(annotation: Any, value: Any) -> Any:
    if annotation is Any:
        return value
    if value is None:
        args = get_args(annotation)
        if annotation is type(None) or type(None) in args:
            return None
        raise ValueError("PROOF_REPLAY_BUNDLE_NULL_FOR_REQUIRED_FIELD")
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin in (types.UnionType, getattr(__import__("typing"), "Union")):
        last_error = None
        for candidate in args:
            if candidate is type(None):
                continue
            try:
                return _hydrate(candidate, value)
            except (TypeError, ValueError, KeyError) as exc:
                last_error = exc
        raise ValueError(
            "PROOF_REPLAY_BUNDLE_UNION_FIELD_INVALID:"
            + (str(last_error) if last_error is not None else "NO_UNION_CANDIDATE")
        ) from last_error
    if origin is tuple:
        if not isinstance(value, list):
            raise ValueError("PROOF_REPLAY_BUNDLE_TUPLE_FIELD_INVALID")
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(_hydrate(args[0], item) for item in value)
        if args and len(args) != len(value):
            raise ValueError("PROOF_REPLAY_BUNDLE_TUPLE_ARITY_INVALID")
        return tuple(_hydrate(kind, item) for kind, item in zip(args, value)) if args else tuple(value)
    if origin in (dict, Mapping, ABCMapping):
        if not isinstance(value, Mapping):
            raise ValueError("PROOF_REPLAY_BUNDLE_MAPPING_FIELD_INVALID")
        key_type, value_type = args if len(args) == 2 else (str, Any)
        result = {}
        for key, item in value.items():
            result[_hydrate(key_type, key)] = _hydrate(value_type, item)
        return result
    if origin is list:
        if not isinstance(value, list):
            raise ValueError("PROOF_REPLAY_BUNDLE_LIST_FIELD_INVALID")
        item_type = args[0] if args else Any
        return [_hydrate(item_type, item) for item in value]
    if origin in (set, frozenset):
        if not isinstance(value, list):
            raise ValueError("PROOF_REPLAY_BUNDLE_SET_FIELD_INVALID")
        item_type = args[0] if args else Any
        return origin(_hydrate(item_type, item) for item in value)
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        try:
            return annotation(value)
        except ValueError as exc:
            raise ValueError(
                "PROOF_REPLAY_BUNDLE_ENUM_HYDRATION_FAILED:"
                + annotation.__name__ + ":" + str(value)
            ) from exc
    if isinstance(annotation, type) and is_dataclass(annotation):
        if not isinstance(value, Mapping):
            raise ValueError("PROOF_REPLAY_BUNDLE_DATACLASS_FIELD_INVALID")
        if annotation.__name__ in {
            "EcologicalRelationSemanticBindingV1",
            "EcologicalRelationObligationWitnessManifestV1",
            "EcologicalRelationObligationWitnessManifestV2",
        }:
            return annotation.from_body(value)
        # Counterfactual frame collections retain the base-class annotation
        # for V6 backward compatibility. Dispatch the additive R(S_n)
        # extension by its exact typed fields before enforcing dataclass shape.
        if (
            annotation.__name__ == "EcologicalCounterfactualFrameV1"
            and "denied_core_predicate_ref" in value
        ):
            annotation = EcologicalSourceCoreCounterfactualFrameV1
        elif (
            annotation.__name__ == "EcologicalCounterfactualFrameV1"
            and "denied_constraint_ref" in value
        ):
            annotation = EcologicalRelationElementCounterfactualFrameV1
        hints = get_type_hints(annotation)
        declared = {field.name for field in fields(annotation) if field.init}
        value = dict(value)
        derived_payload = {}
        if annotation.__name__ in {
            "EcologicalRelationObligationWitnessEntryV1",
            "EcologicalRelationObligationWitnessManifestV1",
        }:
            return annotation.from_body(value)
        if annotation.__name__ == "EcologicalEnvironmentDerivationArtifactBinding":
            # body() includes a schema tag and a computed boundary digest that
            # are deliberately not constructor fields. Validate them against
            # the hydrated dataclass rather than dropping or trusting them.
            for derived_name in ("schema", "parameter_boundary_digest"):
                if derived_name not in value:
                    raise ValueError(
                        "PROOF_REPLAY_BUNDLE_ENVIRONMENT_BINDING_DERIVED_FIELD_MISSING:"
                        + derived_name
                    )
                derived_payload[derived_name] = value.pop(derived_name)
        # V6 adds an optional contract role without invalidating already
        # persisted canonical payloads. Keep every other dataclass exact-shape.
        if annotation.__name__ == "ProofReplayInputBundle":
            value.setdefault("source_proof_target_contract", None)
            value.setdefault("ecological_counterfactual_frames", [])
        if annotation.__name__ == "EcologicalProofReferenceAttestation":
            # Local-proof attestations bind the exact source replay scope in
            # schema v3. Older P_id attestations omit this optional field.
            value.setdefault("source_revalidation_scope", None)
        if annotation.__name__ == "EcologicalProofReferenceBinding":
            # Additive typed source evidence refs preserve old attestation and
            # relation-artifact payloads when the new field is absent.
            value.setdefault("source_evidence_refs", [])
            # Role/subject fields are additive; schema/1–3 source attestations
            # and relation artifacts predate their explicit binding.
            value.setdefault("semantic_role", "")
            value.setdefault("subject_ref", "")
            value.setdefault("semantic_fact_digest", "")
            value.setdefault("source_root_output_digest", "")
            value.setdefault("relation_scope_basis_digest", "")
            value.setdefault("relation_evidence_snapshot_digest", "")
            value.setdefault("relation_rule_snapshot_digest", "")
            value.setdefault("relation_ref", "")
            value.setdefault("relation_constraint_basis_digest", "")
            value.setdefault("proof_target_assignment_digest", "")
            value.setdefault("participant_refs_digest", "")
            value.setdefault("participant_identity_bindings_digest", "")
            value.setdefault("environment_derivation_binding_digest", "")
            value.setdefault("environment_source_ref", "")
            value.setdefault("environment_target_refs_digest", "")
            value.setdefault("environment_parameter_boundary_digest", "")
            value.setdefault("relation_constraint_element_refs_digest", "")
            value.setdefault("relation_constraint_element_bindings_digest", "")
            value.setdefault("obligation_witness_manifest_digest", "")
            value.setdefault("semantic_binding_digest", "")
            value.setdefault("source_core_breakage_fact_digest", "")
            value.setdefault("source_category_alienation_fact_digest", "")
        if annotation.__name__ == "EcologicalRelationConstraintElementProofInputV2":
            # Schema/2 element contracts predate the explicit participant
            # subject map introduced in schema/3.
            value.setdefault("p_id_denial_subject_bindings", [])
        if annotation.__name__ == "EcologicalRelationProofArtifact":
            # Relation artifact bodies are schema-versioned projections of
            # the dataclass. Restore omitted optional/derived fields from their
            # declared defaults; do not weaken exact-shape checks for any
            # serialized field.
            value.setdefault("proof_reference_bindings", [])
            value.setdefault("scope_snapshot_digest", "")
            value.setdefault("environment_derivation_binding", None)
            value.setdefault("relation_constraint_element_bindings_digest", "")
            value.setdefault("obligation_witness_manifest", None)
            value.setdefault("relation_semantic_binding", None)
            if "obligation_witness_manifest_digest" in value:
                derived_payload["obligation_witness_manifest_digest"] = value.pop(
                    "obligation_witness_manifest_digest"
                )
            if "relation_semantic_binding_digest" in value:
                derived_payload["relation_semantic_binding_digest"] = value.pop(
                    "relation_semantic_binding_digest"
                )
            # artifact_ref is content-addressed from body() and is never
            # serialized into that body.
            value.setdefault("artifact_ref", "")
        if set(value) != declared:
            missing = sorted(declared - set(value))
            unexpected = sorted(set(value) - declared)
            raise ValueError(
                "PROOF_REPLAY_BUNDLE_DATACLASS_FIELDS_INVALID:"
                + annotation.__name__
                + "|missing=" + ",".join(missing)
                + "|unexpected=" + ",".join(unexpected)
            )
        hydrated_fields = {}
        for field in fields(annotation):
            if not field.init:
                continue
            field_value = value[field.name]
            field_type = hints.get(field.name, Any)
            # OpenDomainScopeSnapshot intentionally types relation_constraints
            # as Any for package decoupling. The V6 JSON payload nevertheless
            # has a concrete, versioned relation-constraint contract; leaving
            # these as dicts makes a canonical V4/V6 roundtrip fail closed.
            if annotation.__name__ == "OpenDomainScopeSnapshot" and field.name == "relation_constraints":
                if not isinstance(field_value, list):
                    raise ValueError("PROOF_REPLAY_BUNDLE_RELATION_CONSTRAINTS_INVALID")
                from .relation_semantics import EcologicalRelationConstraint
                hydrated_fields[field.name] = tuple(
                    _hydrate(EcologicalRelationConstraint, item)
                    for item in field_value
                )
            else:
                try:
                    hydrated_fields[field.name] = _hydrate(field_type, field_value)
                except (TypeError, ValueError, KeyError) as exc:
                    raise ValueError(
                        "PROOF_REPLAY_BUNDLE_FIELD_HYDRATION_FAILED:"
                        + annotation.__name__ + "." + field.name + ":" + str(exc)
                    ) from exc
        instance = annotation(**hydrated_fields)
        if annotation.__name__ == "EcologicalEnvironmentDerivationArtifactBinding":
            if (
                derived_payload.get("schema")
                    != "lcse-ecological-environment-derivation-artifact/1"
                or derived_payload.get("parameter_boundary_digest")
                    != instance.parameter_boundary_digest
            ):
                raise ValueError("PROOF_REPLAY_BUNDLE_ENVIRONMENT_BINDING_DERIVED_FIELD_MISMATCH")
        if annotation.__name__ == "EcologicalRelationProofArtifact":
            manifest = instance.obligation_witness_manifest
            expected_manifest_digest = (
                manifest.content_digest if manifest is not None else ""
            )
            supplied_manifest_digest = derived_payload.get(
                "obligation_witness_manifest_digest", ""
            )
            if (
                instance.schema_version in {
                    "lcse-ecological-relation-proof/8",
                    "lcse-ecological-relation-proof/9",
                }
                and (
                    not supplied_manifest_digest
                    or supplied_manifest_digest != expected_manifest_digest
                )
            ) or (
                instance.schema_version not in {
                    "lcse-ecological-relation-proof/8",
                    "lcse-ecological-relation-proof/9",
                }
                and supplied_manifest_digest
            ):
                raise ValueError(
                    "PROOF_REPLAY_BUNDLE_WITNESS_MANIFEST_DERIVED_DIGEST_MISMATCH"
                )
            supplied_semantic_digest = derived_payload.get(
                "relation_semantic_binding_digest", "",
            )
            expected_semantic_digest = (
                instance.relation_semantic_binding.content_digest
                if instance.relation_semantic_binding is not None else ""
            )
            if (
                instance.schema_version == "lcse-ecological-relation-proof/9"
                and (
                    not supplied_semantic_digest
                    or supplied_semantic_digest != expected_semantic_digest
                )
            ) or (
                instance.schema_version != "lcse-ecological-relation-proof/9"
                and supplied_semantic_digest
            ):
                raise ValueError(
                    "PROOF_REPLAY_BUNDLE_SEMANTIC_BINDING_DERIVED_DIGEST_MISMATCH"
                )
            # Reconstruct the omitted content address from the canonical
            # hydrated body; never trust an independently supplied ref.
            instance = replace(instance, artifact_ref=instance.expected_artifact_ref)
        return instance
    return value


def _valid_digest(value: Any) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


@dataclass(frozen=True)
class ProofReplayRuleArtifact:
    rule: RuleRecord
    publication_receipt: RulePublicationReceipt
    expression: FiniteRuleExpressionV2 | FiniteRuleExpressionV3

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if not isinstance(self.rule, RuleRecord):
            return ("PROOF_REPLAY_RULE_ARTIFACT_RULE_INVALID",)
        if not isinstance(self.publication_receipt, RulePublicationReceipt):
            return ("PROOF_REPLAY_RULE_ARTIFACT_RECEIPT_INVALID",)
        if not isinstance(self.expression, (FiniteRuleExpressionV2, FiniteRuleExpressionV3)):
            return ("PROOF_REPLAY_RULE_ARTIFACT_EXPRESSION_INVALID",)
        try:
            if (
                validate_finite_rule_v3(self.expression)
                if isinstance(self.expression, FiniteRuleExpressionV3)
                else validate_finite_rule_v2(self.expression)
            ):
                issues.append("PROOF_REPLAY_RULE_ARTIFACT_EXPRESSION_INVALID")
            if self.publication_receipt.rule_id != self.rule.rule_id:
                issues.append("PROOF_REPLAY_RULE_ARTIFACT_RECEIPT_RULE_MISMATCH")
            if (
                self.publication_receipt.rule_version != self.rule.version
                or self.publication_receipt.rule_digest != rule_record_digest(self.rule)
                or self.publication_receipt.action != "PUBLISH"
                or not self.publication_receipt.signature
            ):
                issues.append("PROOF_REPLAY_RULE_ARTIFACT_RECEIPT_BINDING_INVALID")
            expression_digest = (
                finite_rule_v3_digest(self.expression)
                if isinstance(self.expression, FiniteRuleExpressionV3)
                else finite_rule_v2_digest(self.expression)
            )
            if self.rule.formal_expression_hash != expression_digest:
                issues.append("PROOF_REPLAY_RULE_ARTIFACT_EXPRESSION_DIGEST_MISMATCH")
        except (TypeError, ValueError, AttributeError):
            issues.append("PROOF_REPLAY_RULE_ARTIFACT_NOT_CANONICAL")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalCounterfactualFrameV1:
    """A separately frozen per-target denial frame carried inside a V6 replay bundle."""

    relation_ref: str
    denied_target_ref: str
    base_scope_digest: str
    scope_snapshot_ref: str
    scope_snapshot: OpenDomainScopeSnapshot
    evidence_snapshot: EvidenceStoreSnapshot

    @property
    def denial_mode(self) -> str:
        return "TARGET_REMOVAL"

    def _validate_common(self, *, target_must_be_absent: bool) -> tuple[str, ...]:
        issues: list[str] = []
        if not isinstance(self.relation_ref, str) or not self.relation_ref.startswith("relation:"):
            issues.append("ECOLOGICAL_COUNTERFACTUAL_FRAME_RELATION_REF_INVALID")
        if not isinstance(self.denied_target_ref, str) or not self.denied_target_ref.strip():
            issues.append("ECOLOGICAL_COUNTERFACTUAL_FRAME_TARGET_REF_INVALID")
        if not _valid_digest(self.base_scope_digest):
            issues.append("ECOLOGICAL_COUNTERFACTUAL_FRAME_BASE_SCOPE_DIGEST_INVALID")
        if not isinstance(self.scope_snapshot, OpenDomainScopeSnapshot) or self.scope_snapshot.validate():
            issues.append("ECOLOGICAL_COUNTERFACTUAL_FRAME_SCOPE_SNAPSHOT_INVALID")
        elif (
            self.scope_snapshot_ref
            != "open-domain-scope-sha256:" + self.scope_snapshot.scope_digest
        ):
            issues.append("ECOLOGICAL_COUNTERFACTUAL_FRAME_SCOPE_REF_MISMATCH")
        if not isinstance(self.evidence_snapshot, EvidenceStoreSnapshot) or self.evidence_snapshot.validate():
            issues.append("ECOLOGICAL_COUNTERFACTUAL_FRAME_EVIDENCE_SNAPSHOT_INVALID")
        elif isinstance(self.scope_snapshot, OpenDomainScopeSnapshot) and not self.scope_snapshot.validate():
            scope = self.scope_snapshot
            if self.evidence_snapshot.tenant_ref != scope.tenant_ref:
                issues.append("ECOLOGICAL_COUNTERFACTUAL_FRAME_EVIDENCE_TENANT_MISMATCH")
            try:
                projection = EvidenceDomainSnapshot.from_evidence_store_snapshot(
                    self.evidence_snapshot,
                    claim_ids=scope.claim_refs,
                    scope_id=scope.scope_id,
                )
                def evidence_entry_key(entry):
                    return (
                        entry.evidence_ref,
                        entry.source_family_ref,
                        entry.payload_digest,
                        entry.status,
                        entry.valid_from,
                        "",
                        entry.claim_ref,
                        entry.scope_ref,
                    )

                if (
                    projection.validate()
                    or tuple(map(evidence_entry_key, projection.entries))
                        != tuple(map(evidence_entry_key, scope.evidence_domain.entries))
                    or projection.evaluated_at != scope.evidence_domain.evaluated_at
                ):
                    issues.append("ECOLOGICAL_COUNTERFACTUAL_FRAME_EVIDENCE_SCOPE_MISMATCH")
            except (TypeError, ValueError, AttributeError):
                issues.append("ECOLOGICAL_COUNTERFACTUAL_FRAME_EVIDENCE_PROJECTION_INVALID")
        if isinstance(self.scope_snapshot, OpenDomainScopeSnapshot) and not self.scope_snapshot.validate():
            target_present = self.denied_target_ref in {
                item.object_ref for item in self.scope_snapshot.object_domain.entries
            }
            if target_must_be_absent and target_present:
                issues.append("ECOLOGICAL_COUNTERFACTUAL_FRAME_DENIED_TARGET_REMAINS")
            elif not target_must_be_absent and not target_present:
                issues.append("ECOLOGICAL_ELEMENT_COUNTERFACTUAL_CA_PARTICIPANT_MISSING")
        return tuple(sorted(set(issues)))

    def validate(self) -> tuple[str, ...]:
        # Target-denial frames remove the denied target from the object domain.
        return self._validate_common(target_must_be_absent=True)


@dataclass(frozen=True)
class EcologicalRelationElementCounterfactualFrameV1(EcologicalCounterfactualFrameV1):
    """A10-3 frame: preserve every participant, deny one exact R(S_n) element.

    denied_target_ref identifies the CA participant whose P_id is tested and
    MUST remain in the object and identity-target domains. denied_constraint_ref
    identifies the single relation element removed from the counterfactual
    relation scope. This differs from ordinary target-denial frames, which
    remove the denied object from the object domain.
    """

    @property
    def denial_mode(self) -> str:
        return "RELATION_ELEMENT_DENIAL"

    denied_constraint_ref: str
    remaining_element_refs: tuple[str, ...]
    counterfactual_relation_constraint_basis_digest: str
    counterfactual_relation_basis_digest: str

    def validate(self) -> tuple[str, ...]:
        # Unlike target-denial frames, an element-denial frame must retain the
        # CA participant in both the object domain and identity target set.
        issues = list(self._validate_common(target_must_be_absent=False))
        if (
            not isinstance(self.denied_constraint_ref, str)
            or not self.denied_constraint_ref.startswith("constraint:")
            or not self.denied_constraint_ref.strip()
        ):
            issues.append("ECOLOGICAL_ELEMENT_COUNTERFACTUAL_DENIED_CONSTRAINT_REF_INVALID")
        if (
            not isinstance(self.remaining_element_refs, tuple)
            or self.remaining_element_refs != tuple(sorted(set(self.remaining_element_refs)))
            or any(
                not isinstance(ref, str) or not ref.startswith("constraint:")
                or not ref.strip() for ref in self.remaining_element_refs
            )
            or self.denied_constraint_ref in self.remaining_element_refs
        ):
            issues.append("ECOLOGICAL_ELEMENT_COUNTERFACTUAL_REMAINING_ELEMENTS_INVALID")
        if (
            not _valid_digest(self.counterfactual_relation_constraint_basis_digest)
            or not _valid_digest(self.counterfactual_relation_basis_digest)
        ):
            issues.append("ECOLOGICAL_ELEMENT_COUNTERFACTUAL_RELATION_BASIS_DIGEST_INVALID")
        if (
            isinstance(self.scope_snapshot, OpenDomainScopeSnapshot)
            and not self.scope_snapshot.validate()
            and isinstance(self.evidence_snapshot, EvidenceStoreSnapshot)
            and not self.evidence_snapshot.validate()
        ):
            scope = self.scope_snapshot
            relation_refs = {
                item.semantic_ref for item in scope.semantic_domain.bindings
                if item.kind == "RELATION"
            }
            if self.relation_ref not in relation_refs:
                issues.append("ECOLOGICAL_ELEMENT_COUNTERFACTUAL_RELATION_IDENTITY_MISSING")
            if any(
                getattr(item, "relation_ref", None) == self.relation_ref
                for item in scope.relation_constraints
            ):
                issues.append("ECOLOGICAL_ELEMENT_COUNTERFACTUAL_RELATION_NOT_COLLAPSED")
            if self.denied_target_ref not in scope.identity_target_refs:
                issues.append("ECOLOGICAL_ELEMENT_COUNTERFACTUAL_CA_IDENTITY_TARGET_MISSING")
            expected_basis_digest = digest({
                "schema": "lcse-rsn-counterfactual-relation-basis/1",
                "relation_ref": self.relation_ref,
                "denied_constraint_ref": self.denied_constraint_ref,
                "remaining_element_refs": self.remaining_element_refs,
                "counterfactual_relation_constraint_basis_digest":
                    self.counterfactual_relation_constraint_basis_digest,
                "counterfactual_scope_digest": scope.scope_digest,
                "counterfactual_evidence_snapshot_digest":
                    self.evidence_snapshot.snapshot_digest,
            })
            if self.counterfactual_relation_basis_digest != expected_basis_digest:
                issues.append("ECOLOGICAL_ELEMENT_COUNTERFACTUAL_RELATION_BASIS_DIGEST_MISMATCH")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EcologicalSourceCoreCounterfactualFrameV1(EcologicalCounterfactualFrameV1):
    """R02 frame: keep source A and the R02 relation present while denying one
    predicate from A's exact Γ0 P(S) core under the expanded environment.

    This is deliberately distinct from A10-3 R(S_n)-element denial: the
    relation constraint remains in scope; the denied item is a Γ0 source-core
    candidate, and the frame is anchored to the Γ0 P_ID receipt plus the
    frozen environment-parameter boundary.

    The evidence record commits only pre-frame facts (candidate field,
    environment boundary, and Γ0 receipt). The frame's counterfactual snapshot
    digest and core-basis digest stay in the typed proof node/witness, never in
    that same evidence payload; this keeps the commitment graph acyclic.
    """

    source_ref: str
    denied_constraint_ref: str
    denied_core_predicate_ref: str
    source_identity_proof_ref: str
    source_identity_scope_digest: str
    source_identity_certificate_digest: str
    source_identity_contract_ref: str
    source_identity_receipt_ref: str
    source_identity_projection_digest: str
    selected_core_predicate_refs: tuple[str, ...]
    environment_parameter_boundary: EcologicalEnvironmentParameterBoundaryV1
    counterfactual_projection_digest: str
    counterfactual_truth_table_digest: str
    denial_evidence_refs: tuple[str, ...]
    revoked_source_identity_evidence_refs: tuple[str, ...]
    source_core_semantic_fact_digest: str
    counterfactual_core_basis_digest: str

    @property
    def denial_mode(self) -> str:
        return "SOURCE_CORE_BREAKAGE"

    @property
    def environment_parameter_boundary_digest(self) -> str:
        return self.environment_parameter_boundary.boundary_digest

    @property
    def expected_revocation_reason_code(self) -> str:
        return "COUNTERFACTUAL_SOURCE_CORE_BREAKAGE"

    @staticmethod
    def constraint_ref_for(relation_ref: str, source_ref: str, predicate_ref: str) -> str:
        return "constraint:p-id-core:" + digest({
            "schema": "lcse-r02-denied-source-core-predicate/1",
            "relation_ref": relation_ref,
            "source_ref": source_ref,
            "predicate_ref": predicate_ref,
        })

    def core_basis_body(self) -> dict[str, Any]:
        return {
            "schema": "lcse-r02-source-core-counterfactual-basis/1",
            "relation_ref": self.relation_ref,
            "source_ref": self.source_ref,
            "denied_target_ref": self.denied_target_ref,
            "denied_constraint_ref": self.denied_constraint_ref,
            "denied_core_predicate_ref": self.denied_core_predicate_ref,
            "source_identity_proof_ref": self.source_identity_proof_ref,
            "source_identity_scope_digest": self.source_identity_scope_digest,
            "source_identity_certificate_digest": self.source_identity_certificate_digest,
            "source_identity_contract_ref": self.source_identity_contract_ref,
            "source_identity_receipt_ref": self.source_identity_receipt_ref,
            "source_identity_projection_digest": self.source_identity_projection_digest,
            "selected_core_predicate_refs": list(self.selected_core_predicate_refs),
            "environment_parameter_boundary_digest":
                self.environment_parameter_boundary.boundary_digest,
            "counterfactual_projection_digest": self.counterfactual_projection_digest,
            "counterfactual_truth_table_digest": self.counterfactual_truth_table_digest,
            "denial_evidence_refs": list(self.denial_evidence_refs),
            "revoked_source_identity_evidence_refs":
                list(self.revoked_source_identity_evidence_refs),
            "source_core_semantic_fact_digest": self.source_core_semantic_fact_digest,
            "counterfactual_scope_digest": self.scope_snapshot.scope_digest,
            "counterfactual_evidence_snapshot_digest":
                self.evidence_snapshot.snapshot_digest,
        }

    @classmethod
    def create(cls, **values):
        values = dict(values)
        values.setdefault(
            "denied_constraint_ref",
            cls.constraint_ref_for(
                values["relation_ref"], values["source_ref"],
                values["denied_core_predicate_ref"],
            ),
        )
        provisional = cls(**values, counterfactual_core_basis_digest="")
        return cls(
            **values,
            counterfactual_core_basis_digest=digest(provisional.core_basis_body()),
        )

    def validate(self) -> tuple[str, ...]:
        issues = list(self._validate_common(target_must_be_absent=False))
        if (
            not isinstance(self.source_ref, str) or not self.source_ref.strip()
            or self.source_ref != self.denied_target_ref
        ):
            issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_SOURCE_REF_INVALID")
        if (
            not isinstance(self.denied_constraint_ref, str)
            or self.denied_constraint_ref != self.constraint_ref_for(
                self.relation_ref, self.source_ref, self.denied_core_predicate_ref,
            )
        ):
            issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_DENIED_CONSTRAINT_INVALID")
        if (
            not isinstance(self.denied_core_predicate_ref, str)
            or not self.denied_core_predicate_ref.strip()
            or not isinstance(self.selected_core_predicate_refs, tuple)
            or not self.selected_core_predicate_refs
            or self.selected_core_predicate_refs
                != tuple(sorted(set(self.selected_core_predicate_refs)))
            or any(
                not isinstance(item, str) or not item.strip()
                for item in self.selected_core_predicate_refs
            )
            or self.denied_core_predicate_ref not in self.selected_core_predicate_refs
        ):
            issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_PREDICATE_SET_INVALID")
        if (
            not isinstance(self.source_identity_proof_ref, str)
            or not self.source_identity_proof_ref.startswith("proof:")
            or not _valid_digest(self.source_identity_scope_digest)
            or not _valid_digest(self.source_identity_certificate_digest)
            or not isinstance(self.source_identity_contract_ref, str)
            or not self.source_identity_contract_ref.strip()
            or not isinstance(self.source_identity_receipt_ref, str)
            or not self.source_identity_receipt_ref.strip()
            or not _valid_digest(self.source_identity_projection_digest)
        ):
            issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_SOURCE_IDENTITY_INVALID")
        if (
            not _valid_digest(self.counterfactual_projection_digest)
            or not _valid_digest(self.counterfactual_truth_table_digest)
            or not _valid_digest(self.source_core_semantic_fact_digest)
            or not isinstance(self.denial_evidence_refs, tuple)
            or not self.denial_evidence_refs
            or self.denial_evidence_refs != tuple(sorted(set(self.denial_evidence_refs)))
            or any(not isinstance(item, str) or not item.strip() for item in self.denial_evidence_refs)
            or not isinstance(self.revoked_source_identity_evidence_refs, tuple)
            or not self.revoked_source_identity_evidence_refs
            or self.revoked_source_identity_evidence_refs
                != tuple(sorted(set(self.revoked_source_identity_evidence_refs)))
            or any(
                not isinstance(item, str) or not item.strip()
                for item in self.revoked_source_identity_evidence_refs
            )
            or set(self.denial_evidence_refs)
                & set(self.revoked_source_identity_evidence_refs)
        ):
            issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_EVIDENCE_BINDING_INVALID")
        if (
            not isinstance(self.environment_parameter_boundary, EcologicalEnvironmentParameterBoundaryV1)
            or self.environment_parameter_boundary.validate()
        ):
            issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_PARAMETER_BOUNDARY_INVALID")
        if not _valid_digest(self.counterfactual_core_basis_digest):
            issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_BASIS_DIGEST_INVALID")
        if (
            isinstance(self.scope_snapshot, OpenDomainScopeSnapshot)
            and not self.scope_snapshot.validate()
            and isinstance(self.evidence_snapshot, EvidenceStoreSnapshot)
            and not self.evidence_snapshot.validate()
            and isinstance(self.environment_parameter_boundary, EcologicalEnvironmentParameterBoundaryV1)
            and not self.environment_parameter_boundary.validate()
        ):
            scope = self.scope_snapshot
            relation_refs = {
                item.semantic_ref for item in scope.semantic_domain.bindings
                if item.kind == "RELATION"
            }
            if self.relation_ref not in relation_refs:
                issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_RELATION_IDENTITY_MISSING")
            if self.source_ref not in scope.identity_target_refs:
                issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_IDENTITY_TARGET_MISSING")
            matching_constraints = tuple(
                item for item in scope.relation_constraints
                if getattr(item, "relation_ref", None) == self.relation_ref
            )
            if len(matching_constraints) != 1:
                issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_RELATION_CONSTRAINT_MISSING")
            else:
                constraint = matching_constraints[0]
                boundary = getattr(constraint, "environment_parameter_boundary", None)
                constraint_parameter_ref = getattr(
                    constraint, "environment_parameter_ref", "",
                )
                constraint_boundary_digest = getattr(
                    constraint, "parameter_boundary_digest", "",
                )
                if (
                    isinstance(boundary, EcologicalEnvironmentParameterBoundaryV1)
                    and boundary.body() != self.environment_parameter_boundary.body()
                ) or (
                    boundary is not None
                    and not isinstance(boundary, EcologicalEnvironmentParameterBoundaryV1)
                ) or (
                    constraint_parameter_ref
                    and constraint_parameter_ref != self.environment_parameter_boundary.parameter_ref
                ) or (
                    constraint_boundary_digest
                    and constraint_boundary_digest != self.environment_parameter_boundary.boundary_digest
                ):
                    issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_BOUNDARY_MISMATCH")
            if scope.logic_layer_ref != self.environment_parameter_boundary.logic_layer_ref:
                issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_LOGIC_LAYER_MISMATCH")
            if self.counterfactual_core_basis_digest != digest(self.core_basis_body()):
                issues.append("ECOLOGICAL_SOURCE_CORE_COUNTERFACTUAL_BASIS_DIGEST_MISMATCH")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class ProofReplayInputBundle:
    trust_profile_ref: str
    created_at: str
    plan: ProofRevalidationPlan
    task: ProofRevalidationTask
    proof: LocalProofRecord
    certificate: ProofCertificateV2
    old_scope_snapshot: OpenDomainScopeSnapshot | None
    new_scope_snapshot: OpenDomainScopeSnapshot | None
    evidence_snapshot: EvidenceStoreSnapshot
    rule_snapshot: RuleStoreSnapshot
    rule_artifacts: tuple[ProofReplayRuleArtifact, ...]
    target_contract: ProofTargetContract
    ecological_relation_artifacts: tuple[EcologicalRelationProofArtifact, ...] = ()
    ecological_proof_reference_attestations: tuple[EcologicalProofReferenceAttestation, ...] = ()
    committed_scope_snapshots_required: bool = True
    schema_version: str = "lcse-proof-replay-input/6"
    source_proof_target_contract: ProofTargetContract | None = None
    ecological_counterfactual_frames: tuple[EcologicalCounterfactualFrameV1, ...] = ()
    bundle_digest: str = ""

    def body(self) -> dict[str, Any]:
        body = {
            "schema_version": self.schema_version,
            "trust_profile_ref": self.trust_profile_ref,
            "created_at": self.created_at,
            "plan": _jsonable(self.plan),
            "task": _jsonable(self.task),
            "proof": _jsonable(self.proof),
            "certificate": _jsonable(self.certificate),
            "old_scope_snapshot": _jsonable(self.old_scope_snapshot),
            "new_scope_snapshot": _jsonable(self.new_scope_snapshot),
            "evidence_snapshot": _jsonable(self.evidence_snapshot),
            "rule_snapshot": _jsonable(self.rule_snapshot),
            "rule_artifacts": _jsonable(self.rule_artifacts),
            "target_contract": _jsonable(self.target_contract),
            "ecological_relation_artifacts": _jsonable(self.ecological_relation_artifacts),
            "ecological_proof_reference_attestations": _jsonable(self.ecological_proof_reference_attestations),
            "committed_scope_snapshots_required": self.committed_scope_snapshots_required,
        }
        # Optional source-proof contract is additive: legacy V6 payloads that
        # omit it retain their original canonical body and digest.
        if self.source_proof_target_contract is not None:
            body["source_proof_target_contract"] = _jsonable(
                self.source_proof_target_contract,
            )
        if self.ecological_counterfactual_frames:
            body["ecological_counterfactual_frames"] = _jsonable(
                self.ecological_counterfactual_frames,
            )
        return body

    def to_payload(self) -> dict[str, Any]:
        return {**self.body(), "bundle_digest": self.bundle_digest}

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> "ProofReplayInputBundle":
        if not isinstance(payload, Mapping):
            raise ValueError("PROOF_REPLAY_BUNDLE_PAYLOAD_INVALID")
        expected = {
            "schema_version", "trust_profile_ref", "created_at", "plan", "task",
            "proof", "certificate", "old_scope_snapshot", "new_scope_snapshot",
            "evidence_snapshot", "rule_snapshot", "rule_artifacts", "target_contract",
            "ecological_relation_artifacts", "ecological_proof_reference_attestations",
            "committed_scope_snapshots_required", "bundle_digest",
        }
        extended = expected | {"source_proof_target_contract"}
        extended_frames = extended | {"ecological_counterfactual_frames"}
        frames_only = expected | {"ecological_counterfactual_frames"}
        if set(payload) not in (expected, extended, frames_only, extended_frames):
            raise ValueError("PROOF_REPLAY_BUNDLE_PAYLOAD_FIELDS_INVALID")
        hydration_payload = dict(payload)
        hydration_payload.setdefault("source_proof_target_contract", None)
        hydration_payload.setdefault("ecological_counterfactual_frames", [])
        bundle = _hydrate(cls, hydration_payload)
        if not isinstance(bundle, cls) or bundle.validate():
            raise ValueError("PROOF_REPLAY_BUNDLE_PAYLOAD_INVALID")
        if bundle.to_payload() != dict(payload):
            raise ValueError("PROOF_REPLAY_BUNDLE_PAYLOAD_NOT_CANONICAL")
        return bundle

    @property
    def canonical_size(self) -> int:
        return len(_canonical_bytes(self.to_payload()))

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if self.schema_version != "lcse-proof-replay-input/6":
            issues.append("PROOF_REPLAY_BUNDLE_SCHEMA_UNSUPPORTED")
        if (
            not isinstance(self.trust_profile_ref, str)
            or not self.trust_profile_ref.startswith("checker-trust-profile:")
            or len(self.trust_profile_ref) > 512
        ):
            issues.append("PROOF_REPLAY_BUNDLE_TRUST_PROFILE_REQUIRED")
        try:
            created = datetime.fromisoformat(self.created_at.replace("Z", "+00:00"))
            if created.tzinfo is None or created.utcoffset() is None:
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            issues.append("PROOF_REPLAY_BUNDLE_CREATED_AT_INVALID")
        if type(self.committed_scope_snapshots_required) is not bool:
            issues.append("PROOF_REPLAY_BUNDLE_SCOPE_SNAPSHOT_POLICY_INVALID")

        if not isinstance(self.plan, ProofRevalidationPlan) or self.plan.validate():
            issues.append("PROOF_REPLAY_BUNDLE_PLAN_INVALID")
        if not isinstance(self.task, ProofRevalidationTask) or self.task.validate():
            issues.append("PROOF_REPLAY_BUNDLE_TASK_INVALID")
        if not isinstance(self.proof, LocalProofRecord) or self.proof.validate():
            issues.append("PROOF_REPLAY_BUNDLE_PROOF_INVALID")
        if not isinstance(self.certificate, ProofCertificateV2) or self.certificate.validate():
            issues.append("PROOF_REPLAY_BUNDLE_CERTIFICATE_INVALID")

        if (
            isinstance(self.plan, ProofRevalidationPlan)
            and isinstance(self.task, ProofRevalidationTask)
            and isinstance(self.proof, LocalProofRecord)
            and isinstance(self.certificate, ProofCertificateV2)
        ):
            if self.task not in self.plan.tasks:
                issues.append("PROOF_REPLAY_BUNDLE_TASK_NOT_IN_PLAN")
            if (
                self.task.proof_ref != self.proof.proof_ref
                or self.task.old_scope_digest != self.proof.scope.scope_digest
                or self.task.new_scope_digest != self.plan.new_scope.scope_digest
                or self.certificate.proof_ref != self.proof.proof_ref
                or self.certificate.scope_digest != self.proof.scope.scope_digest
                or self.certificate.certificate_digest != self.proof.certificate_digest
            ):
                issues.append("PROOF_REPLAY_BUNDLE_PROOF_BINDING_MISMATCH")

            old_ref = self.proof.scope.open_domain_scope_snapshot_ref
            new_ref = self.plan.new_scope.open_domain_scope_snapshot_ref
            for name, snapshot, scope, ref in (
                ("OLD", self.old_scope_snapshot, self.proof.scope, old_ref),
                ("NEW", self.new_scope_snapshot, self.plan.new_scope, new_ref),
            ):
                if snapshot is None:
                    if self.committed_scope_snapshots_required or ref:
                        issues.append("PROOF_REPLAY_BUNDLE_" + name + "_SCOPE_SNAPSHOT_REQUIRED")
                    continue
                if (
                    not isinstance(snapshot, OpenDomainScopeSnapshot)
                    or snapshot.validate()
                    or not ref
                    or ("open-domain-scope-sha256:" + snapshot.scope_digest) != ref
                ):
                    issues.append("PROOF_REPLAY_BUNDLE_" + name + "_SCOPE_SNAPSHOT_INVALID")
                    continue
                try:
                    if snapshot.to_local_scope() != scope:
                        issues.append("PROOF_REPLAY_BUNDLE_" + name + "_SCOPE_SNAPSHOT_MISMATCH")
                except Exception:
                    issues.append("PROOF_REPLAY_BUNDLE_" + name + "_SCOPE_SNAPSHOT_INVALID")

        if not isinstance(self.evidence_snapshot, EvidenceStoreSnapshot):
            issues.append("PROOF_REPLAY_BUNDLE_EVIDENCE_SNAPSHOT_INVALID")
        elif self.evidence_snapshot.validate():
            issues.append("PROOF_REPLAY_BUNDLE_EVIDENCE_SNAPSHOT_CONTENT_INVALID")
        elif isinstance(self.plan, ProofRevalidationPlan):
            scope = self.plan.new_scope
            if self.evidence_snapshot.tenant_ref != scope.tenant_ref:
                issues.append("PROOF_REPLAY_BUNDLE_EVIDENCE_TENANT_MISMATCH")
            try:
                projection = EvidenceDomainSnapshot.from_evidence_store_snapshot(
                    self.evidence_snapshot,
                    claim_ids=scope.claim_refs,
                    scope_id=scope.scope_id,
                )
                if projection.validate():
                    issues.append("PROOF_REPLAY_BUNDLE_EVIDENCE_SCOPE_PROJECTION_INVALID")
                if (
                    not scope.evidence_domain_digest
                    or projection.snapshot_digest != scope.evidence_domain_digest
                ):
                    issues.append("PROOF_REPLAY_BUNDLE_EVIDENCE_DOMAIN_DIGEST_MISMATCH")
                if (
                    not scope.evidence_snapshot_digest
                    or projection.snapshot_digest != scope.evidence_snapshot_digest
                ):
                    issues.append("PROOF_REPLAY_BUNDLE_EVIDENCE_SNAPSHOT_DIGEST_MISMATCH")
                if (
                    projection.validate()
                    or not scope.evidence_domain_digest
                    or projection.snapshot_digest != scope.evidence_domain_digest
                    or projection.snapshot_digest != scope.evidence_snapshot_digest
                ):
                    issues.append("PROOF_REPLAY_BUNDLE_EVIDENCE_SCOPE_MISMATCH")
            except (TypeError, ValueError, AttributeError):
                issues.append("PROOF_REPLAY_BUNDLE_EVIDENCE_SNAPSHOT_INVALID")
            if isinstance(self.certificate, ProofCertificateV2):
                available_evidence = {item.evidence_id for item in self.evidence_snapshot.records}
                available_claims = {item.claim_id for item in self.evidence_snapshot.claims}
                frame_evidence = {
                    item.evidence_id
                    for frame in self.ecological_counterfactual_frames
                    for item in frame.evidence_snapshot.records
                }
                frame_claims = {
                    item.claim_id
                    for frame in self.ecological_counterfactual_frames
                    for item in frame.evidence_snapshot.claims
                }
                certificates = [self.certificate]
                certificates.extend(
                    item.source_certificate for item in self.ecological_proof_reference_attestations
                    if item.source_certificate is not None
                )
                for source_certificate in certificates:
                    if not set(source_certificate.evidence_refs).issubset(
                        available_evidence | frame_evidence
                    ):
                        issues.append("PROOF_REPLAY_BUNDLE_CERTIFICATE_EVIDENCE_MISSING")
                    if not set(node.claim_ref for node in source_certificate.nodes).issubset(
                        available_claims | frame_claims
                    ):
                        issues.append("PROOF_REPLAY_BUNDLE_CERTIFICATE_CLAIM_MISSING")
                if isinstance(self.certificate, ProofCertificateV2):
                    for denial_node in (
                        node for node in self.certificate.nodes
                        if node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
                    ):
                        assignment = denial_node.output_structure.get("assignment", {})
                        frame = next((
                            item for item in self.ecological_counterfactual_frames
                            if item.relation_ref == assignment.get("relation_ref")
                            and item.denied_target_ref == assignment.get("denied_target_ref")
                            and getattr(item, "denied_constraint_ref", "")
                                == assignment.get("denied_constraint_ref", "")
                        ), None)
                        if frame is None:
                            issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_NODE_FRAME_MISSING")
                            continue
                        if (
                            not set(denial_node.evidence_refs).issubset({
                                item.evidence_id for item in frame.evidence_snapshot.records
                            })
                            or denial_node.claim_ref not in {
                                item.claim_id for item in frame.evidence_snapshot.claims
                            }
                            or assignment.get("counterfactual_relation_constraint_basis_digest", "")
                                != getattr(frame, "counterfactual_relation_constraint_basis_digest", "")
                            or assignment.get("counterfactual_relation_basis_digest", "")
                                != getattr(frame, "counterfactual_relation_basis_digest", "")
                        ):
                            issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_NODE_EVIDENCE_MISSING")

        if (
            not isinstance(self.rule_snapshot, RuleStoreSnapshot)
            or self.rule_snapshot.validate()
        ):
            issues.append("PROOF_REPLAY_BUNDLE_RULE_SNAPSHOT_INVALID")
        elif isinstance(self.plan, ProofRevalidationPlan) and (
            self.rule_snapshot.tenant_ref != self.plan.new_scope.tenant_ref
        ):
            issues.append("PROOF_REPLAY_BUNDLE_RULE_SNAPSHOT_TENANT_MISMATCH")
        elif isinstance(self.rule_artifacts, tuple) and all(
            isinstance(item, ProofReplayRuleArtifact) for item in self.rule_artifacts
        ):
            snapshot_pairs = {
                (rule.rule_id, rule.version): (rule, receipt)
                for rule, receipt in zip(
                    self.rule_snapshot.rules, self.rule_snapshot.publication_receipts,
                )
            }
            for artifact in self.rule_artifacts:
                if snapshot_pairs.get((artifact.rule.rule_id, artifact.rule.version)) != (
                    artifact.rule, artifact.publication_receipt,
                ):
                    issues.append("PROOF_REPLAY_BUNDLE_RULE_SNAPSHOT_ARTIFACT_MISMATCH")

        if (
            not isinstance(self.rule_artifacts, tuple)
            or len(self.rule_artifacts) > MAX_PROOF_REPLAY_RULE_ARTIFACTS
            or any(not isinstance(item, ProofReplayRuleArtifact) for item in self.rule_artifacts)
        ):
            issues.append("PROOF_REPLAY_BUNDLE_RULE_ARTIFACTS_INVALID")
        else:
            certificates_for_rules = [self.certificate] if isinstance(
                self.certificate, ProofCertificateV2,
            ) else []
            certificates_for_rules.extend(
                item.source_certificate for item in self.ecological_proof_reference_attestations
                if item.source_certificate is not None
            )
            expected = {
                (node.rule_ref, node.rule_version, node.rule_digest)
                for source_certificate in certificates_for_rules
                for node in source_certificate.nodes
                if (
                    node.node_kind not in {
                        P_ID_IDENTITY_NODE_KIND, P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
                    }
                    and not (
                        node.rule_ref == P_ID_COUNTERFACTUAL_DENIAL_RULE_REF
                        and node.rule_version == P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION
                        and node.rule_digest == P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST
                    )
                )
            }
            actual = set()
            for artifact in self.rule_artifacts:
                issues.extend(artifact.validate())
                actual.add((
                    rule_ref_for_record(artifact.rule), artifact.rule.version,
                    rule_record_digest(artifact.rule),
                ))
                if isinstance(self.plan, ProofRevalidationPlan):
                    scope = self.plan.new_scope
                    rule_scope = artifact.rule.scope
                    if (
                        rule_scope.get("tenant") != scope.tenant_ref
                        or rule_scope.get("scope") != scope.scope_id
                        or rule_scope.get("target") != scope.target_ref
                        or rule_scope.get("anchor") != scope.anchor_ref
                        or rule_scope.get("semantic_version") != scope.semantic_version
                    ):
                        issues.append("PROOF_REPLAY_BUNDLE_RULE_SCOPE_MISMATCH")
            if actual != expected or len(actual) != len(self.rule_artifacts):
                issues.append("PROOF_REPLAY_BUNDLE_RULE_SET_MISMATCH")

        if not isinstance(self.target_contract, ProofTargetContract) or self.target_contract.validate():
            issues.append("PROOF_REPLAY_BUNDLE_TARGET_CONTRACT_INVALID")
        elif isinstance(self.plan, ProofRevalidationPlan):
            scope = self.plan.new_scope
            if (
                self.target_contract.contract_ref != scope.target_contract_ref
                or self.target_contract.tenant_ref != scope.tenant_ref
                or self.target_contract.scope_id != scope.scope_id
                or self.target_contract.target_ref != scope.target_ref
                or self.target_contract.semantic_version != scope.semantic_version
            ):
                issues.append("PROOF_REPLAY_BUNDLE_TARGET_CONTRACT_SCOPE_MISMATCH")
            if (
                scope.relation_constraints_digest
                and self.target_contract.relation_constraint_assignment_digest
                    != scope.relation_constraints_digest
            ):
                issues.append("PROOF_REPLAY_BUNDLE_RELATION_CONSTRAINT_TARGET_BINDING_MISMATCH")

        if (
            not isinstance(self.ecological_counterfactual_frames, tuple)
            or len(self.ecological_counterfactual_frames) > 32
            or any(
                not isinstance(item, EcologicalCounterfactualFrameV1) or item.validate()
                for item in self.ecological_counterfactual_frames
            )
        ):
            issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_FRAMES_INVALID")
        else:
            frames = self.ecological_counterfactual_frames
            frame_keys = tuple((
                item.relation_ref, item.denied_target_ref,
                getattr(item, "denied_constraint_ref", ""),
            ) for item in frames)
            if frame_keys != tuple(sorted(set(frame_keys))):
                issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_FRAMES_NOT_CANONICAL")
            if frames and not isinstance(self.new_scope_snapshot, OpenDomainScopeSnapshot):
                issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_BASE_SCOPE_REQUIRED")
            elif frames:
                base = self.new_scope_snapshot
                base_objects = {
                    item.object_ref for item in base.object_domain.entries
                }
                relation_refs = {
                    item.relation_ref for item in self.ecological_relation_artifacts
                }
                denial_relation_refs = {
                    node.output_structure.get("assignment", {}).get("relation_ref", "")
                    for node in self.certificate.nodes
                    if (
                        isinstance(node, ProofCertificateNodeV2)
                        and node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
                        and isinstance(node.output_structure, Mapping)
                    )
                }
                for frame in frames:
                    frame_scope = frame.scope_snapshot
                    element_frame = isinstance(
                        frame, EcologicalRelationElementCounterfactualFrameV1,
                    )
                    source_core_frame = isinstance(
                        frame, EcologicalSourceCoreCounterfactualFrameV1,
                    )
                    frame_relation_anchored = (
                        frame.relation_ref in relation_refs
                        or (
                            source_core_frame
                            and frame.relation_ref in denial_relation_refs
                        )
                    )
                    # R02 source-core denial is not target-removal: A remains
                    # present as the Γ0 source participant while one predicate
                    # from A's former P(S) core is denied under Γ1. Generic
                    # target-denial and R01 element-denial retain their own
                    # established domain semantics.
                    expected_identity_targets = (
                        base.identity_target_refs
                        if element_frame or source_core_frame else tuple(
                            ref for ref in base.identity_target_refs
                            if ref != frame.denied_target_ref
                        )
                    )
                    expected_objects = (
                        base_objects
                        if element_frame or source_core_frame
                        else base_objects - {frame.denied_target_ref}
                    )
                    target_anchor_valid = frame.denied_target_ref in base_objects
                    if element_frame or source_core_frame:
                        target_anchor_valid = (
                            target_anchor_valid
                            and frame.denied_target_ref in base.identity_target_refs
                        )
                    denial_role = (
                        "R01_PARTICIPANT_P_ID_DENIAL"
                        if element_frame else "R01_DERIVED_TARGET_P_ID_DENIAL"
                    )
                    source_attestations = tuple(
                        item for item in self.ecological_proof_reference_attestations
                        if item.relation_ref == frame.relation_ref
                        and item.binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
                        and item.binding.semantic_role == denial_role
                        and item.binding.subject_ref == frame.denied_target_ref
                    )
                    expected_frame_base_digest = base.scope_digest
                    if len(source_attestations) == 1:
                        source_revalidation_scope = getattr(
                            source_attestations[0], "source_revalidation_scope", None,
                        )
                        source_snapshot_ref = getattr(
                            source_revalidation_scope, "open_domain_scope_snapshot_ref", "",
                        )
                        if (
                            isinstance(source_snapshot_ref, str)
                            and source_snapshot_ref.startswith("open-domain-scope-sha256:")
                        ):
                            expected_frame_base_digest = source_snapshot_ref.removeprefix(
                                "open-domain-scope-sha256:"
                            )
                    if (
                        not frame_relation_anchored
                        or len(source_attestations) > 1
                        or frame.base_scope_digest != expected_frame_base_digest
                        or frame_scope.tenant_ref != base.tenant_ref
                        or frame_scope.scope_id != base.scope_id
                        or frame_scope.anchor_ref != base.anchor_ref
                        or frame_scope.logic_layer_ref != base.logic_layer_ref
                        or frame_scope.limiting_standard_ref != base.limiting_standard_ref
                        or frame_scope.application_range_ref != base.application_range_ref
                        or frame_scope.time_window_ref != base.time_window_ref
                        or frame_scope.rank_ref != base.rank_ref
                        or frame_scope.semantic_domain != base.semantic_domain
                        or frame_scope.target_ref != base.target_ref
                        or frame_scope.claim_ref != base.claim_ref
                        or not set(base.related_claim_refs).issubset(
                            set(frame_scope.related_claim_refs)
                        )
                        or frame_scope.rule_snapshot_ref != base.rule_snapshot_ref
                        or frame_scope.rule_version != base.rule_version
                        or frame_scope.assumptions != base.assumptions
                        or frame_scope.observation_limit_ref != base.observation_limit_ref
                        or frame_scope.maximum_converged_boundary_ref
                            != base.maximum_converged_boundary_ref
                        or frame_scope.resource_budget_ref != base.resource_budget_ref
                        or frame_scope.identity_lock_required != base.identity_lock_required
                        or frame_scope.scope_mode != base.scope_mode
                        or {
                            key: value for key, value in frame_scope.parameter_digests
                            if key != "target_contract"
                        } != {
                            key: value for key, value in base.parameter_digests
                            if key != "target_contract"
                        }
                        or not target_anchor_valid
                        or frame_scope.identity_target_refs != expected_identity_targets
                        or {
                            item.object_ref for item in frame_scope.object_domain.entries
                        } != expected_objects
                    ):
                        issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_FRAME_BASE_MISMATCH")
                    if isinstance(frame, EcologicalRelationElementCounterfactualFrameV1):
                        relation_constraints = tuple(
                            item for item in base.relation_constraints
                            if getattr(item, "relation_ref", None) == frame.relation_ref
                        )
                        if len(relation_constraints) != 1:
                            issues.append("PROOF_REPLAY_BUNDLE_ELEMENT_FRAME_BASE_RELATION_MISSING")
                            continue
                        base_constraint = relation_constraints[0]
                        base_elements = tuple(
                            getattr(base_constraint, "relation_constraint_element_bindings", ())
                        )
                        denied_elements = tuple(
                            item for item in base_elements
                            if getattr(item, "constraint_ref", None) == frame.denied_constraint_ref
                        )
                        remaining_refs = tuple(sorted(
                            getattr(item, "constraint_ref", "")
                            for item in base_elements
                            if getattr(item, "constraint_ref", None) != frame.denied_constraint_ref
                        ))
                        unrelated_constraints = tuple(
                            item for item in base.relation_constraints
                            if getattr(item, "relation_ref", None) != frame.relation_ref
                        )
                        if (
                            any(
                                getattr(item, "schema_version", "")
                                != "lcse-rsn-element-proof-input/3"
                                for item in base_elements
                            )
                            or len(denied_elements) != 1
                            or remaining_refs != frame.remaining_element_refs
                            or frame_scope.relation_constraints != unrelated_constraints
                            or frame.denied_target_ref not in tuple(base_constraint.participant_refs)
                            or frame.denied_target_ref not in tuple(denied_elements[0].ca_participant_refs)
                            or frame.denied_target_ref not in tuple(
                                subject for _, subject in denied_elements[0].p_id_denial_subject_bindings
                            )
                            or not set(denied_elements[0].ca_participant_refs).issubset(
                                set(frame_scope.identity_target_refs)
                            )
                            or getattr(denied_elements[0], "counterfactual_scope_digest", None)
                                != frame_scope.scope_digest
                            or getattr(denied_elements[0], "counterfactual_evidence_snapshot_digest", None)
                                != frame.evidence_snapshot.snapshot_digest
                            or getattr(denied_elements[0], "counterfactual_object_domain_digest", None)
                                != frame_scope.object_domain.snapshot_digest
                            or getattr(denied_elements[0], "counterfactual_relation_constraint_basis_digest", None)
                                != frame.counterfactual_relation_constraint_basis_digest
                            or getattr(denied_elements[0], "counterfactual_relation_basis_digest", None)
                                != frame.counterfactual_relation_basis_digest
                            or getattr(denied_elements[0], "remaining_element_refs", None)
                                != frame.remaining_element_refs
                        ):
                            issues.append("PROOF_REPLAY_BUNDLE_ELEMENT_FRAME_BINDING_MISMATCH")
                        else:
                            relation_artifact = next((
                                item for item in self.ecological_relation_artifacts
                                if item.relation_ref == frame.relation_ref
                            ), None)
                            if relation_artifact is None:
                                issues.append(
                                    "PROOF_REPLAY_BUNDLE_ELEMENT_FRAME_PARTICIPANT_ARTIFACT_MISSING"
                                )
                            else:
                                participant_bindings = tuple(
                                    relation_artifact.participant_identity_bindings
                                )
                                participant_refs = tuple(base_constraint.participant_refs)
                                participant_binding_refs = tuple(
                                    item.participant_ref for item in participant_bindings
                                )
                                participant_p_id_proof_refs = tuple(
                                    item.proof_ref for item in participant_bindings
                                )
                                rule_snapshot_digest = dict(
                                    frame_scope.parameter_digests
                                ).get("rule_snapshot", "")
                                expected_constraint_basis_digest = (
                                    ecological_relation_precondition_basis_digest(
                                        participant_refs=participant_refs,
                                        participant_p_id_proof_refs=participant_p_id_proof_refs,
                                        scope_digest=frame_scope.relation_basis_digest,
                                        evidence_snapshot_digest=frame.evidence_snapshot.snapshot_digest,
                                        domain_rule_snapshot_digest=rule_snapshot_digest,
                                        parameter_boundary_digest=base_constraint.parameter_boundary_digest,
                                    )
                                )
                                if (
                                    tuple(relation_artifact.participant_refs) != participant_refs
                                    or participant_binding_refs != participant_refs
                                    or len(participant_p_id_proof_refs) != len(participant_refs)
                                    or expected_constraint_basis_digest
                                        != frame.counterfactual_relation_constraint_basis_digest
                                ):
                                    issues.append(
                                        "PROOF_REPLAY_BUNDLE_ELEMENT_FRAME_COUNTERFACTUAL_RELATION_CONSTRAINT_BASIS_MISMATCH"
                                    )
            counterfactual_certificates = (
                [self.certificate]
                if isinstance(self.certificate, ProofCertificateV2) else []
            )
            counterfactual_certificates.extend(
                item.source_certificate
                for item in self.ecological_proof_reference_attestations
                if isinstance(item.source_certificate, ProofCertificateV2)
            )
            denial_nodes_by_ref = {}
            for source_certificate in counterfactual_certificates:
                for node in source_certificate.nodes:
                    if (
                        node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
                        or (
                            node.rule_ref == P_ID_COUNTERFACTUAL_DENIAL_RULE_REF
                            and node.rule_version == P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION
                            and node.rule_digest == P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST
                        )
                    ):
                        denial_nodes_by_ref[node.node_ref] = node
            denial_nodes = tuple(denial_nodes_by_ref[key] for key in sorted(denial_nodes_by_ref))
            expected_keys = tuple(sorted(
                (
                    node.output_structure.get("assignment", {}).get("relation_ref", ""),
                    node.output_structure.get("assignment", {}).get("denied_target_ref", ""),
                    node.output_structure.get("assignment", {}).get("denied_constraint_ref", ""),
                )
                for node in denial_nodes
            ))
            if (
                bool(denial_nodes) != bool(frames)
                or expected_keys != tuple(sorted(frame_keys))
                or len(expected_keys) != len(set(expected_keys))
            ):
                issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_FRAME_NODE_BINDING_MISMATCH")

        if self.source_proof_target_contract is not None:
            source_contract = self.source_proof_target_contract
            root = (
                next((node for node in self.certificate.nodes
                      if node.node_ref == self.certificate.root_node_ref), None)
                if isinstance(self.certificate, ProofCertificateV2) else None
            )
            root_output = getattr(root, "output_structure", None)
            root_assignment = (
                root_output.get("assignment")
                if isinstance(root_output, Mapping) else None
            )
            if (
                not isinstance(source_contract, ProofTargetContract)
                or source_contract.validate()
                or not isinstance(self.proof, LocalProofRecord)
                or not isinstance(self.certificate, ProofCertificateV2)
                or source_contract.contract_ref != self.proof.scope.target_contract_ref
                or source_contract.tenant_ref != self.proof.scope.tenant_ref
                or source_contract.scope_id != self.proof.scope.scope_id
                or source_contract.target_ref != self.proof.scope.target_ref
                or source_contract.semantic_version != self.proof.scope.semantic_version
                or not isinstance(root_output, Mapping)
                or not isinstance(root_assignment, Mapping)
                or source_contract.expected_structure_ref != root_output.get("structure_ref")
                or source_contract.expected_effect != root_output.get("effect")
                or source_contract.expected_assignment_digest != digest(root_assignment)
                or source_contract.required_proof_refs != self.proof.dependency_refs
                or source_contract.required_assumption_refs != self.certificate.assumption_refs
            ):
                issues.append("PROOF_REPLAY_BUNDLE_SOURCE_PROOF_TARGET_CONTRACT_BINDING_MISMATCH")
            if (
                isinstance(self.ecological_relation_artifacts, tuple)
                and len(self.ecological_relation_artifacts) == 1
                and isinstance(self.certificate, ProofCertificateV2)
                and isinstance(
                    self.ecological_relation_artifacts[0],
                    EcologicalRelationProofArtifact,
                )
                and self.certificate.certificate_digest
                    == self.ecological_relation_artifacts[0].certificate_digest
            ):
                issues.append("PROOF_REPLAY_BUNDLE_ROOT_SOURCE_TARGET_CONTRACT_FORBIDDEN")
        if (
            not isinstance(self.ecological_relation_artifacts, tuple)
            or any(not isinstance(item, EcologicalRelationProofArtifact)
                   or item.validate() for item in self.ecological_relation_artifacts)
        ):
            issues.append("PROOF_REPLAY_BUNDLE_ECOLOGICAL_ARTIFACTS_INVALID")
        elif (
            not isinstance(self.ecological_proof_reference_attestations, tuple)
            or len(self.ecological_proof_reference_attestations) > MAX_ECOLOGICAL_PROOF_REFERENCE_ATTESTATIONS
            or any(not isinstance(item, EcologicalProofReferenceAttestation)
                   or item.validate() for item in self.ecological_proof_reference_attestations)
        ):
            issues.append("PROOF_REPLAY_BUNDLE_PROOF_REFERENCE_ATTESTATIONS_INVALID")
        elif isinstance(self.new_scope_snapshot, OpenDomainScopeSnapshot):
            attestation_order = tuple(
                (item.relation_ref, item.parent_proof_ref, item.binding.proof_ref)
                for item in self.ecological_proof_reference_attestations
            )
            if attestation_order != tuple(sorted(attestation_order)):
                issues.append("PROOF_REPLAY_BUNDLE_PROOF_REFERENCE_ATTESTATIONS_NOT_CANONICAL")
            root_relation_bundle = (
                len(self.ecological_relation_artifacts) == 1
                and isinstance(self.certificate, ProofCertificateV2)
                and self.certificate.certificate_digest
                    == self.ecological_relation_artifacts[0].certificate_digest
            )
            denial_nodes = tuple(
                node for node in self.certificate.nodes
                if node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
            ) if isinstance(self.certificate, ProofCertificateV2) else ()
            counterfactual_source_bundle = (
                not root_relation_bundle
                and bool(denial_nodes)
                and isinstance(self.source_proof_target_contract, ProofTargetContract)
                and bool(self.ecological_counterfactual_frames)
            )
            local_proof_source_bundle = (
                not root_relation_bundle
                and not denial_nodes
                and isinstance(self.source_proof_target_contract, ProofTargetContract)
                and bool(self.ecological_proof_reference_attestations)
            )
            if root_relation_bundle:
                artifact = self.ecological_relation_artifacts[0]
                expected_direct_bindings = {
                    binding.proof_ref: binding
                    for binding in artifact.proof_reference_bindings
                }
                if len(expected_direct_bindings) != len(artifact.proof_reference_bindings):
                    issues.append("PROOF_REPLAY_BUNDLE_PROOF_REFERENCE_DIRECT_BINDINGS_DUPLICATE")
                issues.extend(validate_proof_source_closure_graph(
                    self.ecological_proof_reference_attestations,
                    expected_direct_bindings,
                    artifact.relation_ref,
                    max_nodes=MAX_ECOLOGICAL_PROOF_REFERENCE_ATTESTATIONS,
                    max_depth=MAX_PROOF_SOURCE_CLOSURE_DEPTH,
                ))
            elif counterfactual_source_bundle:
                expected_bindings = {}
                for denial_node in denial_nodes:
                    parent_ref = denial_node.input_node_refs[0] if len(denial_node.input_node_refs) == 1 else ""
                    parent_node = next((
                        node for node in self.certificate.nodes
                        if node.node_ref == parent_ref
                    ), None)
                    assignment = (
                        parent_node.output_structure.get("assignment", {})
                        if isinstance(parent_node, ProofCertificateNodeV2)
                            and isinstance(parent_node.output_structure, Mapping)
                        else {}
                    )
                    if not isinstance(assignment, Mapping) or assignment.get("source_kind") != "P_ID_RECEIPT":
                        issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_SOURCE_REFERENCE_INVALID")
                        continue
                    try:
                        binding = EcologicalProofReferenceBinding(
                            proof_ref=assignment["proof_ref"],
                            source_kind=assignment["source_kind"],
                            participant_ref=assignment["participant_ref"],
                            source_scope_digest=assignment["source_scope_digest"],
                            source_certificate_digest=assignment["source_certificate_digest"],
                            source_contract_ref=assignment["source_contract_ref"],
                            source_receipt_ref=assignment["source_receipt_ref"],
                            certificate_node_ref=parent_node.node_ref,
                            rule_ref=parent_node.rule_ref,
                            rule_version=parent_node.rule_version,
                            rule_digest=parent_node.rule_digest,
                            expected_output_digest=parent_node.output_digest,
                            semantic_role=assignment.get("semantic_role", ""),
                            subject_ref=assignment.get("subject_ref", ""),
                            relation_scope_basis_digest=assignment.get("relation_scope_basis_digest", ""),
                            relation_evidence_snapshot_digest=assignment.get("relation_evidence_snapshot_digest", ""),
                            relation_rule_snapshot_digest=assignment.get("relation_rule_snapshot_digest", ""),
                            relation_ref=assignment.get("relation_ref", ""),
                            relation_constraint_basis_digest=assignment.get("relation_constraint_basis_digest", ""),
                            proof_target_assignment_digest=assignment.get("proof_target_assignment_digest", ""),
                            participant_refs_digest=assignment.get("participant_refs_digest", ""),
                            participant_identity_bindings_digest=assignment.get("participant_identity_bindings_digest", ""),
                            environment_derivation_binding_digest=assignment.get("environment_derivation_binding_digest", ""),
                            environment_source_ref=assignment.get("environment_source_ref", ""),
                            environment_target_refs_digest=assignment.get("environment_target_refs_digest", ""),
                            environment_parameter_boundary_digest=assignment.get("environment_parameter_boundary_digest", ""),
                            relation_constraint_element_refs_digest=assignment.get("relation_constraint_element_refs_digest", ""),
                            relation_constraint_element_bindings_digest=assignment.get("relation_constraint_element_bindings_digest", ""),
                            obligation_witness_manifest_digest=assignment.get("obligation_witness_manifest_digest", ""),
                            semantic_fact_digest=assignment.get("semantic_fact_digest", ""),
                            semantic_binding_digest=assignment.get("semantic_binding_digest", ""),
                            source_core_breakage_fact_digest=assignment.get(
                                "source_core_breakage_fact_digest", "",
                            ),
                            source_category_alienation_fact_digest=assignment.get(
                                "source_category_alienation_fact_digest", "",
                            ),
                            source_root_output_digest=assignment.get("source_root_output_digest", ""),
                            source_evidence_refs=parent_node.evidence_refs,
                        )
                    except (KeyError, TypeError, ValueError):
                        issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_SOURCE_BINDING_INVALID")
                        continue
                    if binding.validate():
                        issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_SOURCE_BINDING_INVALID")
                    previous = expected_bindings.setdefault(binding.proof_ref, binding)
                    if previous != binding:
                        issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_SOURCE_BINDING_CONFLICT")
                expected_relation_refs = {
                    node.output_structure.get("assignment", {}).get("relation_ref", "")
                    for node in denial_nodes
                }
                source_attestations = tuple(
                    item for item in self.ecological_proof_reference_attestations
                    if item.binding.source_kind == "P_ID_RECEIPT"
                    and item.parent_proof_ref == self.proof.proof_ref
                )
                actual_source_bindings = {
                    item.binding.proof_ref: item.binding for item in source_attestations
                }
                if (
                    len(source_attestations) != len(actual_source_bindings)
                    or actual_source_bindings != expected_bindings
                    or any(item.relation_ref not in expected_relation_refs for item in source_attestations)
                    or any(item.parent_proof_ref != self.proof.proof_ref
                           for item in self.ecological_proof_reference_attestations)
                    or any(item.binding.source_kind != "P_ID_RECEIPT"
                           for item in self.ecological_proof_reference_attestations)
                ):
                    issues.append("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_SOURCE_ATTESTATION_MISMATCH")
                for item in source_attestations:
                    issues.extend(validate_nested_proof_source_edge(
                        self.certificate, item.binding,
                    ))
            elif local_proof_source_bundle:
                source_attestations = tuple(
                    item for item in self.ecological_proof_reference_attestations
                    if item.parent_proof_ref == self.proof.proof_ref
                    and item.binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
                )
                expected_direct_bindings = {
                    item.binding.proof_ref: item.binding for item in source_attestations
                }
                certificate_reference_nodes = {
                    node.node_ref for node in self.certificate.nodes
                    if isinstance(node.output_structure, Mapping)
                    and isinstance(node.output_structure.get("effect"), str)
                    and node.output_structure["effect"].startswith("ECOLOGICAL_PROOF_REFERENCE:")
                }
                if (
                    len(source_attestations) != len(expected_direct_bindings)
                    or tuple(sorted(expected_direct_bindings)) != self.proof.dependency_refs
                    or certificate_reference_nodes != {
                        item.certificate_node_ref for item in expected_direct_bindings.values()
                    }
                    or len({item.relation_ref for item in source_attestations}) != 1
                ):
                    issues.append("PROOF_REPLAY_BUNDLE_LOCAL_SOURCE_ATTESTATION_COVERAGE_MISMATCH")
                for item in source_attestations:
                    issues.extend(validate_nested_proof_source_edge(
                        self.certificate, item.binding,
                    ))
                if source_attestations:
                    issues.extend(validate_proof_source_closure_graph(
                        self.ecological_proof_reference_attestations,
                        expected_direct_bindings,
                        source_attestations[0].relation_ref,
                        root_proof_ref=self.proof.proof_ref,
                        max_nodes=MAX_ECOLOGICAL_PROOF_REFERENCE_ATTESTATIONS,
                        max_depth=MAX_PROOF_SOURCE_CLOSURE_DEPTH,
                    ))
            elif self.ecological_proof_reference_attestations:
                issues.append("PROOF_REPLAY_BUNDLE_NONROOT_ATTESTATIONS_FORBIDDEN")

            for attestation in (
                self.ecological_proof_reference_attestations
                if root_relation_bundle or counterfactual_source_bundle or local_proof_source_bundle else ()
            ):
                if attestation.binding.source_kind == "P_ID_RECEIPT":
                    if not isinstance(self.plan, ProofRevalidationPlan):
                        issues.append("PROOF_REPLAY_BUNDLE_P_ID_ATTESTATION_PLAN_INVALID")
                        continue
                    try:
                        nested_baseline = bool(attestation.parent_proof_ref)
                        source_scope = (
                            attestation.source_scope_snapshot
                            if nested_baseline else self.new_scope_snapshot
                        )
                        source_evidence = (
                            attestation.source_evidence_snapshot
                            if nested_baseline else self.evidence_snapshot
                        )
                        identity_scope = source_scope.to_identity_local_scope(
                            attestation.binding.participant_ref,
                        )
                        if (
                            attestation.identity_contract.tenant_ref != self.plan.new_scope.tenant_ref
                            or attestation.identity_record.tenant_ref != self.plan.new_scope.tenant_ref
                            or attestation.identity_revocation_snapshot.tenant_ref
                                != self.plan.new_scope.tenant_ref
                            or source_scope.tenant_ref != self.plan.new_scope.tenant_ref
                            or source_evidence.tenant_ref != self.plan.new_scope.tenant_ref
                            or identity_scope.scope_digest != attestation.binding.source_scope_digest
                            or attestation.identity_record.receipt.scope_digest != identity_scope.scope_digest
                            or source_evidence.snapshot_digest
                                != attestation.identity_record.receipt.source_evidence_snapshot_digest
                        ):
                            issues.append("PROOF_REPLAY_BUNDLE_P_ID_ATTESTATION_SCOPE_MISMATCH")
                    except (AttributeError, TypeError, ValueError):
                        issues.append("PROOF_REPLAY_BUNDLE_P_ID_ATTESTATION_SCOPE_INVALID")
                else:
                    source_scope = attestation.source_revalidation_scope
                    if (
                        not isinstance(self.plan, ProofRevalidationPlan)
                        or attestation.source_proof.scope.tenant_ref != self.plan.new_scope.tenant_ref
                        or source_scope.tenant_ref != self.plan.new_scope.tenant_ref
                    ):
                        # A root relation bundle carries independently replayed
                        # source-task attestations whose tasks belong to their own
                        # frozen source scopes, not to the root task's plan. The
                        # attestation's own validator already binds task, receipt,
                        # source proof and source_revalidation_scope digests.
                        issues.append("PROOF_REPLAY_BUNDLE_LOCAL_ATTESTATION_TASK_MISMATCH")
            from .relation_semantics import EcologicalRelationConstraint
            constraints = tuple(
                item for item in self.new_scope_snapshot.relation_constraints
                if isinstance(item, EcologicalRelationConstraint)
            )
            if constraints:
                if counterfactual_source_bundle or local_proof_source_bundle:
                    expected_relation_refs = (
                        {
                            node.output_structure.get("assignment", {}).get("relation_ref", "")
                            for node in denial_nodes
                        }
                        if counterfactual_source_bundle else
                        {item.relation_ref for item in self.ecological_proof_reference_attestations}
                    )
                    if len(constraints) != 1 or any(
                        item.relation_ref not in expected_relation_refs
                        for item in constraints
                    ):
                        issues.append("PROOF_REPLAY_BUNDLE_NONROOT_SOURCE_RELATION_BINDING_MISMATCH")
                    elif self.ecological_relation_artifacts:
                        if len(self.ecological_relation_artifacts) != 1:
                            issues.append("PROOF_REPLAY_BUNDLE_NONROOT_SOURCE_ARTIFACT_SET_INVALID")
                        else:
                            issues.extend(self.ecological_relation_artifacts[0].validate_against(
                                constraint=constraints[0],
                                scope_snapshot=self.new_scope_snapshot,
                                evidence_snapshot=self.evidence_snapshot,
                                rule_snapshot=self.rule_snapshot,
                                certificate=None,
                                target_contract=self.target_contract,
                            ))
                elif len(constraints) != 1 or len(self.ecological_relation_artifacts) != 1:
                    issues.append("PROOF_REPLAY_BUNDLE_ECOLOGICAL_ARTIFACT_SET_INCOMPLETE")
                else:
                    artifact_issues = self.ecological_relation_artifacts[0].validate_against(
                        constraint=constraints[0],
                        scope_snapshot=self.new_scope_snapshot,
                        evidence_snapshot=self.evidence_snapshot,
                        rule_snapshot=self.rule_snapshot,
                        certificate=(
                            self.certificate
                            if (
                                isinstance(self.certificate, ProofCertificateV2)
                                and self.certificate.certificate_digest
                                    == self.ecological_relation_artifacts[0].certificate_digest
                            )
                            else None
                        ),
                        target_contract=self.target_contract,
                    )
                    issues.extend(artifact_issues)
            elif self.ecological_relation_artifacts:
                issues.append("PROOF_REPLAY_BUNDLE_ECOLOGICAL_ARTIFACT_ORPHANED")
            elif self.ecological_proof_reference_attestations and not (
                counterfactual_source_bundle or local_proof_source_bundle
            ):
                issues.append("PROOF_REPLAY_BUNDLE_PROOF_REFERENCE_ATTESTATIONS_ORPHANED")
            if (
                not constraints
                and isinstance(self.target_contract, ProofTargetContract)
                and (
                    self.target_contract.ecological_relation_artifact_digest
                    or self.target_contract.expected_effect.startswith("ECOLOGICAL_RELATION:")
                )
            ):
                issues.append("PROOF_REPLAY_BUNDLE_ECOLOGICAL_TARGET_BINDING_ORPHANED")
        elif self.ecological_relation_artifacts or self.ecological_proof_reference_attestations:
            issues.append("PROOF_REPLAY_BUNDLE_ECOLOGICAL_SCOPE_SNAPSHOT_REQUIRED")
        elif (
            isinstance(self.target_contract, ProofTargetContract)
            and (
                self.target_contract.ecological_relation_artifact_digest
                or self.target_contract.expected_effect.startswith("ECOLOGICAL_RELATION:")
            )
        ):
            issues.append("PROOF_REPLAY_BUNDLE_ECOLOGICAL_ARTIFACT_REQUIRED")

        try:
            if not _valid_digest(self.bundle_digest) or digest(self.body()) != self.bundle_digest:
                issues.append("PROOF_REPLAY_BUNDLE_DIGEST_MISMATCH")
            if self.canonical_size > MAX_PROOF_REPLAY_BUNDLE_BYTES:
                issues.append("PROOF_REPLAY_BUNDLE_SIZE_EXCEEDED")
        except (TypeError, ValueError, OverflowError):
            issues.append("PROOF_REPLAY_BUNDLE_NOT_CANONICAL")
        return tuple(sorted(set(issues)))


class InMemoryProofReplayInputBundleStore:
    """Tenant-scoped immutable bundle readback store for reference/Alpha deployments.

    Production deployments must replace this adapter with a durable, access-
    controlled object store implementing the same methods.
    """

    def __init__(self, tenant_ref: str):
        if not isinstance(tenant_ref, str) or not tenant_ref.strip():
            raise ValueError("PROOF_REPLAY_BUNDLE_STORE_TENANT_REQUIRED")
        self._tenant_ref = tenant_ref.strip()
        self._by_task: dict[str, ProofReplayInputBundle] = {}
        self._by_digest: dict[str, ProofReplayInputBundle] = {}
        self._lock = RLock()

    def tenant_context(self) -> str:
        return self._tenant_ref

    def verify_integrity(self) -> bool:
        with self._lock:
            if len(self._by_task) != len(self._by_digest):
                return False
            for task_id, bundle in self._by_task.items():
                if (
                    not isinstance(bundle, ProofReplayInputBundle)
                    or bundle.validate()
                    or bundle.task.task_id != task_id
                    or bundle.plan.new_scope.tenant_ref != self._tenant_ref
                    or digest(bundle.body()) != bundle.bundle_digest
                    or self._by_digest.get(bundle.bundle_digest) != bundle
                ):
                    return False
            return True

    def put(self, bundle: ProofReplayInputBundle) -> bool:
        if (
            not isinstance(bundle, ProofReplayInputBundle)
            or bundle.validate()
            or bundle.plan.new_scope.tenant_ref != self._tenant_ref
            or digest(bundle.body()) != bundle.bundle_digest
        ):
            raise ValueError("PROOF_REPLAY_BUNDLE_STORE_INPUT_INVALID")
        with self._lock:
            task_id = bundle.task.task_id
            existing_task = self._by_task.get(task_id)
            existing_digest = self._by_digest.get(bundle.bundle_digest)
            if existing_task is not None and existing_task != bundle:
                raise ValueError("PROOF_REPLAY_BUNDLE_STORE_TASK_IMMUTABLE")
            if existing_digest is not None and existing_digest != bundle:
                raise ValueError("PROOF_REPLAY_BUNDLE_STORE_DIGEST_COLLISION")
            self._by_task[task_id] = bundle
            self._by_digest[bundle.bundle_digest] = bundle
            return True

    def get_by_task_id(self, task_id: str) -> ProofReplayInputBundle | None:
        with self._lock:
            return self._by_task.get(task_id)

    def get_by_digest(self, bundle_digest: str) -> ProofReplayInputBundle | None:
        with self._lock:
            return self._by_digest.get(bundle_digest)


class ProofReplayInputBundleBuilder:
    """Freeze every proof input needed for an offline independent replay."""

    def __init__(
        self,
        *,
        evidence_store: Any,
        rule_store: Any,
        rule_expression_provider: Any,
        target_contract_store: Any,
        scope_snapshot_provider: Any | None,
        trust_profile_ref: str,
        ecological_relation_artifact_store: Any | None = None,
        ecological_attestation_provider: Any | None = None,
        bundle_store: Any | None = None,
        clock=None,
        require_committed_scope_snapshots: bool = True,
        max_bundle_bytes: int = MAX_PROOF_REPLAY_BUNDLE_BYTES,
    ):
        for value, method, code in (
            (evidence_store, "snapshot_for_claims", "EVIDENCE_STORE_REQUIRED"),
            (rule_store, "get_rule_with_receipt", "RULE_STORE_ARTIFACT_LOOKUP_REQUIRED"),
            (rule_store, "snapshot", "RULE_STORE_SNAPSHOT_REQUIRED"),
            (rule_expression_provider, "resolve", "RULE_EXPRESSION_PROVIDER_REQUIRED"),
            (target_contract_store, "get", "TARGET_CONTRACT_STORE_REQUIRED"),
        ):
            if not callable(getattr(value, method, None)):
                raise ValueError("PROOF_REPLAY_BUNDLE_" + code)
        if require_committed_scope_snapshots and not callable(
            getattr(scope_snapshot_provider, "get_scope_snapshot_by_ref", None)
        ):
            raise ValueError("PROOF_REPLAY_BUNDLE_SCOPE_SNAPSHOT_PROVIDER_REQUIRED")
        if (
            not isinstance(trust_profile_ref, str)
            or not trust_profile_ref.startswith("checker-trust-profile:")
        ):
            raise ValueError("PROOF_REPLAY_BUNDLE_TRUST_PROFILE_REQUIRED")
        if type(require_committed_scope_snapshots) is not bool:
            raise ValueError("PROOF_REPLAY_BUNDLE_SCOPE_SNAPSHOT_POLICY_INVALID")
        if type(max_bundle_bytes) is not int or not 1024 <= max_bundle_bytes <= MAX_PROOF_REPLAY_BUNDLE_BYTES:
            raise ValueError("PROOF_REPLAY_BUNDLE_SIZE_LIMIT_INVALID")
        self.evidence_store = evidence_store
        self.rule_store = rule_store
        self.rule_expression_provider = rule_expression_provider
        self.target_contract_store = target_contract_store
        self.scope_snapshot_provider = scope_snapshot_provider
        if ecological_relation_artifact_store is not None and not callable(
            getattr(ecological_relation_artifact_store, "get_by_digest", None)
        ):
            raise ValueError("PROOF_REPLAY_BUNDLE_ECOLOGICAL_ARTIFACT_STORE_INVALID")
        self.ecological_relation_artifact_store = ecological_relation_artifact_store
        if ecological_attestation_provider is not None and not callable(
            getattr(ecological_attestation_provider, "resolve", None)
        ):
            raise ValueError("PROOF_REPLAY_BUNDLE_ECOLOGICAL_ATTESTATION_PROVIDER_INVALID")
        if bundle_store is not None and any(
            not callable(getattr(bundle_store, method, None))
            for method in ("put", "get_by_task_id", "get_by_digest", "verify_integrity", "tenant_context")
        ):
            raise ValueError("PROOF_REPLAY_BUNDLE_STORE_INVALID")
        self.ecological_attestation_provider = ecological_attestation_provider
        self.bundle_store = bundle_store
        self.trust_profile_ref = trust_profile_ref
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.require_committed_scope_snapshots = require_committed_scope_snapshots
        self.max_bundle_bytes = max_bundle_bytes

    def _scope_snapshot(self, scope: LocalScope):
        ref = scope.open_domain_scope_snapshot_ref
        if not ref:
            if self.require_committed_scope_snapshots:
                raise ValueError("PROOF_REPLAY_BUNDLE_COMMITTED_SCOPE_REQUIRED")
            return None
        provider = self.scope_snapshot_provider
        resolver = getattr(provider, "get_scope_snapshot_by_ref", None)
        if not callable(resolver):
            raise ValueError("PROOF_REPLAY_BUNDLE_SCOPE_SNAPSHOT_PROVIDER_REQUIRED")
        snapshot = resolver(ref)
        if (
            not isinstance(snapshot, OpenDomainScopeSnapshot)
            or snapshot.validate()
            or ("open-domain-scope-sha256:" + snapshot.scope_digest) != ref
            or snapshot.to_local_scope() != scope
        ):
            raise ValueError("PROOF_REPLAY_BUNDLE_SCOPE_SNAPSHOT_MISMATCH")
        return snapshot

    def build(
        self, plan: ProofRevalidationPlan, task: ProofRevalidationTask,
        proof: LocalProofRecord, certificate: ProofCertificateV2, *,
        ecological_proof_reference_attestations: tuple[EcologicalProofReferenceAttestation, ...] = (),
        ecological_counterfactual_frames: tuple[EcologicalCounterfactualFrameV1 | EcologicalRelationElementCounterfactualFrameV1, ...] = (),
    ) -> ProofReplayInputBundle:
        if (
            not isinstance(plan, ProofRevalidationPlan) or plan.validate()
            or not isinstance(task, ProofRevalidationTask) or task.validate()
            or task not in plan.tasks
            or not isinstance(proof, LocalProofRecord) or proof.validate()
            or not isinstance(certificate, ProofCertificateV2) or certificate.validate()
            or task.proof_ref != proof.proof_ref
            or task.old_scope_digest != proof.scope.scope_digest
            or task.new_scope_digest != plan.new_scope.scope_digest
            or certificate.proof_ref != proof.proof_ref
            or certificate.scope_digest != proof.scope.scope_digest
            or certificate.certificate_digest != proof.certificate_digest
        ):
            raise ValueError("PROOF_REPLAY_BUNDLE_INPUT_BINDING_INVALID")
        if self.bundle_store is not None:
            if (
                self.bundle_store.tenant_context() != plan.new_scope.tenant_ref
                or self.bundle_store.verify_integrity() is not True
            ):
                raise ValueError("PROOF_REPLAY_BUNDLE_STORE_INTEGRITY_FAILED")
            existing = self.bundle_store.get_by_task_id(task.task_id)
            if existing is not None:
                if (
                    not isinstance(existing, ProofReplayInputBundle)
                    or existing.validate()
                    or existing.plan != plan
                    or existing.task != task
                    or existing.proof != proof
                    or existing.certificate != certificate
                    or (
                        ecological_proof_reference_attestations
                        and existing.ecological_proof_reference_attestations
                            != ecological_proof_reference_attestations
                    )
                    or existing.ecological_counterfactual_frames
                        != tuple(sorted(
                            ecological_counterfactual_frames,
                            key=lambda item: (
                                item.relation_ref, item.denied_target_ref,
                                getattr(item, "denied_constraint_ref", ""),
                            ),
                        ))
                ):
                    raise ValueError("PROOF_REPLAY_BUNDLE_STORE_TASK_BINDING_MISMATCH")
                return existing
        now = self.clock()
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("PROOF_REPLAY_BUNDLE_CLOCK_INVALID")
        now = now.astimezone(timezone.utc)
        for store in (
            self.evidence_store, self.rule_store, self.rule_expression_provider,
            self.target_contract_store, self.scope_snapshot_provider,
            self.ecological_relation_artifact_store,
        ):
            verify = getattr(store, "verify_integrity", None)
            if callable(verify) and verify() is not True:
                raise ValueError("PROOF_REPLAY_BUNDLE_SOURCE_INTEGRITY_FAILED")
            tenant_context = getattr(store, "tenant_context", None)
            if callable(tenant_context) and tenant_context() != plan.new_scope.tenant_ref:
                raise ValueError("PROOF_REPLAY_BUNDLE_SOURCE_TENANT_MISMATCH")

        old_snapshot = self._scope_snapshot(proof.scope)
        new_snapshot = self._scope_snapshot(plan.new_scope)
        # Evidence-domain digests bind not only evidence rows and receipts but also
        # the evaluation instant used to derive ACTIVE/EXPIRED status. Rebuild the
        # slice at the exact instant frozen in the committed new-scope snapshot;
        # using wall-clock "now" would make an otherwise identical PostgreSQL
        # readback produce a different projection digest during replay.
        evidence_evaluated_at = (
            datetime.fromisoformat(
                new_snapshot.evidence_domain.evaluated_at.replace("Z", "+00:00"),
            )
            if new_snapshot is not None
            else now
        )
        evidence_snapshot = self.evidence_store.snapshot_for_claims(
            plan.new_scope.claim_refs,
            plan.new_scope.scope_id,
            now=evidence_evaluated_at,
        )
        rule_snapshot = self.rule_store.snapshot()
        if (
            not isinstance(rule_snapshot, RuleStoreSnapshot)
            or rule_snapshot.validate()
            or rule_snapshot.tenant_ref != plan.new_scope.tenant_ref
        ):
            raise ValueError("PROOF_REPLAY_BUNDLE_RULE_SNAPSHOT_INVALID")
        target_contract = self.target_contract_store.get(plan.new_scope.target_contract_ref)
        if not isinstance(target_contract, ProofTargetContract) or target_contract.validate():
            raise ValueError("PROOF_REPLAY_BUNDLE_TARGET_CONTRACT_UNAVAILABLE")
        ecological_relation_artifacts: tuple[EcologicalRelationProofArtifact, ...] = ()
        source_proof_target_contract = None
        if target_contract.ecological_relation_artifact_digest:
            artifact_store = self.ecological_relation_artifact_store
            if artifact_store is None:
                raise ValueError("PROOF_REPLAY_BUNDLE_ECOLOGICAL_ARTIFACT_STORE_REQUIRED")
            relation_artifact = artifact_store.get_by_digest(
                target_contract.ecological_relation_artifact_digest,
            )
            if (
                not isinstance(relation_artifact, EcologicalRelationProofArtifact)
                or relation_artifact.validate()
                or relation_artifact.content_digest != target_contract.ecological_relation_artifact_digest
                or relation_artifact.tenant_ref != plan.new_scope.tenant_ref
            ):
                raise ValueError("PROOF_REPLAY_BUNDLE_ECOLOGICAL_ARTIFACT_UNAVAILABLE")
            ecological_relation_artifacts = (relation_artifact,)
            is_relation_root_task = (
                certificate.certificate_digest == relation_artifact.certificate_digest
            )
            if is_relation_root_task and self.ecological_attestation_provider is not None:
                resolved = self.ecological_attestation_provider.resolve(
                    plan, task, proof, certificate,
                )
                if not isinstance(resolved, tuple):
                    raise ValueError("PROOF_REPLAY_BUNDLE_ECOLOGICAL_ATTESTATIONS_INVALID")
                if ecological_proof_reference_attestations and (
                    ecological_proof_reference_attestations != resolved
                ):
                    raise ValueError("PROOF_REPLAY_BUNDLE_ECOLOGICAL_ATTESTATIONS_MISMATCH")
                ecological_proof_reference_attestations = resolved
            elif not is_relation_root_task:
                has_denial_nodes = any(
                    node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
                    for node in certificate.nodes
                )
                if has_denial_nodes:
                    if any(
                        item.binding.source_kind != "P_ID_RECEIPT"
                        or item.parent_proof_ref != proof.proof_ref
                        for item in ecological_proof_reference_attestations
                    ):
                        raise ValueError("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_SOURCE_ATTESTATIONS_INVALID")
                elif ecological_proof_reference_attestations:
                    if any(
                        item.binding.source_kind != "LOCAL_PROOF_CERTIFICATE"
                        or item.parent_proof_ref != proof.proof_ref
                        for item in ecological_proof_reference_attestations
                    ):
                        raise ValueError("PROOF_REPLAY_BUNDLE_LOCAL_SOURCE_ATTESTATIONS_INVALID")
                source_proof_target_contract = self.target_contract_store.get(
                    proof.scope.target_contract_ref,
                )
                if (
                    not isinstance(source_proof_target_contract, ProofTargetContract)
                    or source_proof_target_contract.validate()
                    or source_proof_target_contract.contract_ref
                        != proof.scope.target_contract_ref
                ):
                    raise ValueError(
                        "PROOF_REPLAY_BUNDLE_SOURCE_PROOF_TARGET_CONTRACT_UNAVAILABLE"
                    )
        elif ecological_proof_reference_attestations:
            has_denial_nodes = any(
                node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
                for node in certificate.nodes
            )
            if has_denial_nodes:
                if any(
                    item.binding.source_kind != "P_ID_RECEIPT"
                    or item.parent_proof_ref != proof.proof_ref
                    for item in ecological_proof_reference_attestations
                ):
                    raise ValueError("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_SOURCE_ATTESTATIONS_INVALID")
            elif any(
                item.binding.source_kind != "LOCAL_PROOF_CERTIFICATE"
                or item.parent_proof_ref != proof.proof_ref
                for item in ecological_proof_reference_attestations
            ):
                raise ValueError("PROOF_REPLAY_BUNDLE_LOCAL_SOURCE_ATTESTATIONS_INVALID")
            source_proof_target_contract = self.target_contract_store.get(
                proof.scope.target_contract_ref,
            )
            if (
                not isinstance(source_proof_target_contract, ProofTargetContract)
                or source_proof_target_contract.validate()
                or source_proof_target_contract.contract_ref != proof.scope.target_contract_ref
            ):
                raise ValueError(
                    "PROOF_REPLAY_BUNDLE_SOURCE_PROOF_TARGET_CONTRACT_UNAVAILABLE"
                )
            if any(item.parent_proof_ref != proof.proof_ref for item in ecological_proof_reference_attestations):
                raise ValueError("PROOF_REPLAY_BUNDLE_SOURCE_ATTESTATION_PARENT_INVALID")

        artifacts = []
        seen = set()
        certificates_for_rules = [certificate]
        certificates_for_rules.extend(
            item.source_certificate for item in ecological_proof_reference_attestations
            if isinstance(item, EcologicalProofReferenceAttestation)
            and item.source_certificate is not None
        )
        for source_certificate in certificates_for_rules:
            for node in source_certificate.nodes:
                if (
                    node.node_kind in {
                        P_ID_IDENTITY_NODE_KIND,
                        P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
                    }
                    or (
                        node.rule_ref == P_ID_COUNTERFACTUAL_DENIAL_RULE_REF
                        and node.rule_version == P_ID_COUNTERFACTUAL_DENIAL_RULE_VERSION
                        and node.rule_digest == P_ID_COUNTERFACTUAL_DENIAL_RULE_DIGEST
                    )
                ):
                    # P_id identity and counterfactual-denial nodes are verified
                    # by the dedicated P_id trust-profile verifier, not by a
                    # published generic RuleStore expression. Keep the exact
                    # built-in rule binding excluded even when a legacy or
                    # hydrated certificate has lost its node_kind discriminator.
                    continue
                key = (node.rule_ref, node.rule_version)
                if key in seen:
                    continue
                seen.add(key)
                result = self.rule_store.get_rule_with_receipt(
                    node.rule_ref, node.rule_version, now=now,
                )
                if (
                    not isinstance(result, tuple) or len(result) != 2
                    or not isinstance(result[0], RuleRecord)
                    or not isinstance(result[1], RulePublicationReceipt)
                ):
                    raise ValueError(
                        "PROOF_REPLAY_BUNDLE_RULE_ARTIFACT_UNAVAILABLE|"
                        + node.rule_ref + "@" + node.rule_version
                    )
                rule, receipt = result
                expression = self.rule_expression_provider.resolve(rule.formal_expression_ref)
                if not isinstance(expression, (FiniteRuleExpressionV2, FiniteRuleExpressionV3)):
                    raise ValueError("PROOF_REPLAY_BUNDLE_RULE_EXPRESSION_UNAVAILABLE")
                artifact = ProofReplayRuleArtifact(rule, receipt, expression)
                if artifact.validate():
                    raise ValueError("PROOF_REPLAY_BUNDLE_RULE_ARTIFACT_INVALID")
                artifacts.append(artifact)
        trusted_counterfactual_frames = []
        for frame in ecological_counterfactual_frames:
            if not isinstance(frame, EcologicalCounterfactualFrameV1) or frame.validate():
                raise ValueError("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_FRAME_INPUT_INVALID")
            try:
                trusted_scope = self.scope_snapshot_provider.get_scope_snapshot_by_ref(
                    frame.scope_snapshot_ref,
                )
                trusted_evidence = self.evidence_store.snapshot_for_claims(
                    frame.scope_snapshot.claim_refs,
                    frame.scope_snapshot.scope_id,
                )
            except Exception:
                raise ValueError("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_FRAME_SOURCE_UNAVAILABLE") from None
            if (
                _jsonable(trusted_scope) != _jsonable(frame.scope_snapshot)
                or _jsonable(trusted_evidence) != _jsonable(frame.evidence_snapshot)
            ):
                raise ValueError("PROOF_REPLAY_BUNDLE_COUNTERFACTUAL_FRAME_SOURCE_MISMATCH")
            trusted_counterfactual_frames.append(frame)
        trusted_counterfactual_frames = tuple(sorted(
            trusted_counterfactual_frames,
            key=lambda item: (
                item.relation_ref, item.denied_target_ref,
                getattr(item, "denied_constraint_ref", ""),
            ),
        ))

        bundle = ProofReplayInputBundle(
            trust_profile_ref=self.trust_profile_ref,
            created_at=now.isoformat(),
            plan=plan,
            task=task,
            proof=proof,
            certificate=certificate,
            old_scope_snapshot=old_snapshot,
            new_scope_snapshot=new_snapshot,
            evidence_snapshot=evidence_snapshot,
            rule_snapshot=rule_snapshot,
            rule_artifacts=tuple(sorted(
                artifacts,
                key=lambda item: (rule_ref_for_record(item.rule), item.rule.version),
            )),
            target_contract=target_contract,
            ecological_relation_artifacts=ecological_relation_artifacts,
            ecological_proof_reference_attestations=ecological_proof_reference_attestations,
            committed_scope_snapshots_required=self.require_committed_scope_snapshots,
            source_proof_target_contract=source_proof_target_contract,
            ecological_counterfactual_frames=trusted_counterfactual_frames,
        )
        bundle = replace(bundle, bundle_digest=digest(bundle.body()))
        issues = bundle.validate()
        if issues or bundle.canonical_size > self.max_bundle_bytes:
            raise ValueError("PROOF_REPLAY_BUNDLE_INVALID|" + "|".join(issues or ("SIZE_EXCEEDED",)))
        if self.bundle_store is not None:
            if self.bundle_store.put(bundle) is not True:
                raise ValueError("PROOF_REPLAY_BUNDLE_STORE_WRITE_FAILED")
            stored = self.bundle_store.get_by_digest(bundle.bundle_digest)
            if (
                not isinstance(stored, ProofReplayInputBundle)
                or stored.validate()
                or stored.bundle_digest != bundle.bundle_digest
                or stored.to_payload() != bundle.to_payload()
                or self.bundle_store.verify_integrity() is not True
            ):
                raise ValueError("PROOF_REPLAY_BUNDLE_STORE_READBACK_MISMATCH")
        return bundle
