"""Versioned three-axis scope contracts for open-domain structural computation.

These immutable snapshots make object, semantic and evidence expansion explicit.
They do not claim global-world completeness or automatically validate domain truth.
Parameter digests must be resolved from trusted, immutable server-side snapshots;
shape validation alone does not establish source authenticity.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from datetime import datetime
from enum import Enum
from typing import Any

from .structure_preclassification import (
    StructurePreclassification, PreclassificationDimension, PreclassificationStatus,
    EcologicalMode, CriterionMode, TemporalBindingMode,
)


def _valid_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.tzinfo is not None and parsed.utcoffset() is not None
    except (TypeError, ValueError, OverflowError):
        return False


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value: Any) -> str:
    return sha256(_canonical(value).encode("utf-8")).hexdigest()


def _valid_ref(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value == value.strip() and "\x00" not in value


def _unique_refs(values: Any) -> bool:
    return isinstance(values, tuple) and all(_valid_ref(x) for x in values) and len(values) == len(set(values))


@dataclass(frozen=True, order=True)
class ObjectDomainEntry:
    object_ref: str
    object_version: str
    type_ref: str
    content_digest: str
    source_refs: tuple[str, ...] = ()

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not all(_valid_ref(x) for x in (self.object_ref, self.object_version, self.type_ref)):
            issues.append("OBJECT_DOMAIN_ENTRY_REFERENCE_INVALID")
        if not isinstance(self.content_digest, str) or len(self.content_digest) != 64:
            issues.append("OBJECT_DOMAIN_CONTENT_DIGEST_INVALID")
        elif any(ch not in "0123456789abcdef" for ch in self.content_digest):
            issues.append("OBJECT_DOMAIN_CONTENT_DIGEST_INVALID")
        if not _unique_refs(self.source_refs) or self.source_refs != tuple(sorted(self.source_refs)):
            issues.append("OBJECT_DOMAIN_SOURCE_REFS_INVALID")
        return tuple(sorted(set(issues)))


class ObjectDomainClosureStatus(str, Enum):
    OPEN = "OPEN"
    UNKNOWN = "UNKNOWN"
    CLOSED_PROVEN = "CLOSED_PROVEN"


@dataclass(frozen=True)
class ObjectDomainSnapshot:
    snapshot_ref: str
    entries: tuple[ObjectDomainEntry, ...]
    inclusion_rule_ref: str
    exclusion_rule_refs: tuple[str, ...] = ()
    source_scope_id: str = ""
    closure_status: ObjectDomainClosureStatus = ObjectDomainClosureStatus.OPEN
    closure_certificate_ref: str = ""

    def __post_init__(self) -> None:
        if isinstance(self.closure_status, str) and not isinstance(
            self.closure_status, ObjectDomainClosureStatus
        ):
            try:
                object.__setattr__(
                    self, "closure_status", ObjectDomainClosureStatus(self.closure_status),
                )
            except ValueError:
                pass

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not _valid_ref(self.snapshot_ref) or not _valid_ref(self.inclusion_rule_ref):
            issues.append("OBJECT_DOMAIN_SNAPSHOT_ANCHOR_REQUIRED")
        if self.source_scope_id and not _valid_ref(self.source_scope_id):
            issues.append("OBJECT_DOMAIN_SOURCE_SCOPE_INVALID")
        if not isinstance(self.closure_status, ObjectDomainClosureStatus):
            issues.append("OBJECT_DOMAIN_CLOSURE_STATUS_INVALID")
        elif self.closure_status is ObjectDomainClosureStatus.CLOSED_PROVEN:
            if not _valid_ref(self.closure_certificate_ref):
                issues.append("OBJECT_DOMAIN_CLOSURE_CERTIFICATE_REQUIRED")
        elif self.closure_certificate_ref:
            issues.append("OBJECT_DOMAIN_CLOSURE_CERTIFICATE_UNEXPECTED")
        if not isinstance(self.entries, tuple) or any(not isinstance(x, ObjectDomainEntry) for x in self.entries):
            issues.append("OBJECT_DOMAIN_ENTRIES_INVALID")
        else:
            for entry in self.entries:
                issues.extend(entry.validate())
            refs = [x.object_ref for x in self.entries]
            if all(_valid_ref(ref) for ref in refs):
                if len(refs) != len(set(refs)):
                    issues.append("OBJECT_DOMAIN_DUPLICATE_OBJECT_REF")
                if refs != sorted(refs):
                    issues.append("OBJECT_DOMAIN_ENTRIES_NOT_CANONICAL")
        if (not _unique_refs(self.exclusion_rule_refs)
            or self.exclusion_rule_refs != tuple(sorted(self.exclusion_rule_refs))):
            issues.append("OBJECT_DOMAIN_EXCLUSION_RULE_REFS_INVALID")
        return tuple(sorted(set(issues)))

    @property
    def is_closed_proven(self) -> bool:
        return self.closure_status is ObjectDomainClosureStatus.CLOSED_PROVEN

    @property
    def closure_basis_digest(self) -> str:
        return _digest({
            "snapshot_ref": self.snapshot_ref,
            "entries": [asdict(item) for item in self.entries],
            "inclusion_rule_ref": self.inclusion_rule_ref,
            "exclusion_rule_refs": list(self.exclusion_rule_refs),
            "source_scope_id": self.source_scope_id,
        })

    @property
    def snapshot_digest(self) -> str:
        return _digest(asdict(self))

    @classmethod
    def from_structure_snapshots(
        cls, snapshots: tuple[Any, ...], *, inclusion_rule_ref: str,
        exclusion_rule_refs: tuple[str, ...] = (),
        closure_status: ObjectDomainClosureStatus = ObjectDomainClosureStatus.OPEN,
        closure_certificate_ref: str = "",
    ) -> "ObjectDomainSnapshot":
        """Create an object-domain snapshot from immutable NGM StructureSnapshot records."""
        from .eag_ps import digest
        from .model import StructureRef, StructureSnapshot
        if not isinstance(snapshots, tuple) or any(not isinstance(x, StructureSnapshot) for x in snapshots):
            raise ValueError("OBJECT_DOMAIN_STRUCTURE_SNAPSHOTS_INVALID")
        if any(not isinstance(item.ref, StructureRef) for item in snapshots):
            raise ValueError("OBJECT_DOMAIN_STRUCTURE_REFERENCE_INVALID")
        scope_values = tuple(item.ref.scope_id for item in snapshots)
        if any(not _valid_ref(scope_id) for scope_id in scope_values):
            raise ValueError("OBJECT_DOMAIN_STRUCTURE_SCOPE_INVALID")
        scope_ids = set(scope_values)
        if len(scope_ids) > 1:
            raise ValueError("OBJECT_DOMAIN_STRUCTURE_SCOPE_MISMATCH")
        entries = []
        for item in snapshots:
            if (not _valid_ref(item.ref.structure_id) or type(item.ref.version) is not int
                or item.ref.version < 1 or not _valid_ref(item.ref.structure_type)
                or not _valid_ref(item.ref.identity_contract_ref)):
                raise ValueError("OBJECT_DOMAIN_STRUCTURE_REFERENCE_INVALID")
            if (not isinstance(item.evidence_refs, tuple) or not isinstance(item.lineage, tuple)
                or any(not _valid_ref(ref) for ref in item.evidence_refs + item.lineage)
                or (item.history_ref and not _valid_ref(item.history_ref))):
                raise ValueError("OBJECT_DOMAIN_STRUCTURE_SOURCE_REFS_INVALID")
            source_refs = set(item.evidence_refs)
            if item.history_ref:
                source_refs.add(item.history_ref)
            source_refs.update(item.lineage)
            entries.append(ObjectDomainEntry(
                object_ref=item.ref.structure_id,
                object_version=str(item.ref.version),
                type_ref=item.ref.structure_type,
                content_digest=digest(asdict(item)),
                source_refs=tuple(sorted(source_refs)),
            ))
        entries.sort(key=lambda entry: entry.object_ref)
        snapshot_body = [asdict(item) for item in sorted(snapshots, key=lambda item: item.ref.structure_id)]
        source_scope_id = next(iter(scope_ids), "")
        result = cls(
            snapshot_ref="structure-domain-sha256:" + digest(snapshot_body),
            entries=tuple(entries),
            inclusion_rule_ref=inclusion_rule_ref,
            exclusion_rule_refs=exclusion_rule_refs,
            source_scope_id=source_scope_id,
            closure_status=closure_status,
            closure_certificate_ref=closure_certificate_ref,
        )
        issues = result.validate()
        if issues:
            raise ValueError("|".join(issues))
        return result


class OpenDomainScopeMode(str, Enum):
    UNCLASSIFIED = "UNCLASSIFIED"
    TEMPORARY_LOCAL = "TEMPORARY_LOCAL"
    CLOSED_PROVEN = "CLOSED_PROVEN"


@dataclass(frozen=True)
class TemporaryLocalOntologyContract:
    """Falsifiable, expiring local ontology boundary; never a global-closure claim."""

    generation: int
    objective_limit_evidence_refs: tuple[str, ...]
    maximum_converged_boundary_ref: str
    transitional_ps_ref: str
    falsifiable_condition_refs: tuple[str, ...]
    update_trigger_rule_ref: str
    promotion_rule_ref: str
    expires_at: str
    marked_as_temporary: bool = True
    update_on_boundary_exceeded: bool = True
    update_on_falsification: bool = True
    contract_ref: str = ""

    def digest_body(self) -> dict[str, Any]:
        return {
            "generation": self.generation,
            "objective_limit_evidence_refs": self.objective_limit_evidence_refs,
            "maximum_converged_boundary_ref": self.maximum_converged_boundary_ref,
            "transitional_ps_ref": self.transitional_ps_ref,
            "falsifiable_condition_refs": self.falsifiable_condition_refs,
            "update_trigger_rule_ref": self.update_trigger_rule_ref,
            "promotion_rule_ref": self.promotion_rule_ref,
            "expires_at": self.expires_at,
            "marked_as_temporary": self.marked_as_temporary,
            "update_on_boundary_exceeded": self.update_on_boundary_exceeded,
            "update_on_falsification": self.update_on_falsification,
        }

    @property
    def expected_contract_ref(self) -> str:
        return "temporary-local-ontology-sha256:" + _digest(self.digest_body())

    def validate(self) -> tuple[str, ...]:
        issues = []
        if type(self.generation) is not int or self.generation < 1:
            issues.append("TEMPORARY_LOCAL_GENERATION_INVALID")
        if (
            not _unique_refs(self.objective_limit_evidence_refs)
            or self.objective_limit_evidence_refs != tuple(sorted(self.objective_limit_evidence_refs))
            or not self.objective_limit_evidence_refs
        ):
            issues.append("TEMPORARY_LOCAL_OBJECTIVE_LIMIT_EVIDENCE_REQUIRED")
        if not _valid_ref(self.maximum_converged_boundary_ref):
            issues.append("TEMPORARY_LOCAL_MAXIMUM_BOUNDARY_REQUIRED")
        if not _valid_ref(self.transitional_ps_ref) or not self.transitional_ps_ref.startswith("ps-candidate:"):
            issues.append("TEMPORARY_LOCAL_TRANSITIONAL_PS_REQUIRED")
        if (
            not _unique_refs(self.falsifiable_condition_refs)
            or self.falsifiable_condition_refs != tuple(sorted(self.falsifiable_condition_refs))
            or not self.falsifiable_condition_refs
        ):
            issues.append("TEMPORARY_LOCAL_FALSIFIABLE_CONDITIONS_REQUIRED")
        if not _valid_ref(self.update_trigger_rule_ref) or not _valid_ref(self.promotion_rule_ref):
            issues.append("TEMPORARY_LOCAL_UPDATE_AND_PROMOTION_RULES_REQUIRED")
        if not _valid_timestamp(self.expires_at):
            issues.append("TEMPORARY_LOCAL_EXPIRY_INVALID")
        if (
            type(self.marked_as_temporary) is not bool or not self.marked_as_temporary
            or type(self.update_on_boundary_exceeded) is not bool
            or not self.update_on_boundary_exceeded
            or type(self.update_on_falsification) is not bool
            or not self.update_on_falsification
        ):
            issues.append("TEMPORARY_LOCAL_FALSIFIABILITY_AND_UPDATE_POLICY_REQUIRED")
        if self.contract_ref != self.expected_contract_ref:
            issues.append("TEMPORARY_LOCAL_CONTRACT_DIGEST_MISMATCH")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True, order=True)
class SemanticBinding:
    semantic_ref: str
    kind: str
    version: str
    signature_digest: str

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not all(_valid_ref(x) for x in (self.semantic_ref, self.kind, self.version)):
            issues.append("SEMANTIC_BINDING_REFERENCE_INVALID")
        if not isinstance(self.kind, str) or self.kind not in {"TYPE", "PREDICATE", "RELATION", "OPERATION", "CONSTRAINT"}:
            issues.append("SEMANTIC_BINDING_KIND_INVALID")
        if not isinstance(self.signature_digest, str) or len(self.signature_digest) != 64:
            issues.append("SEMANTIC_BINDING_SIGNATURE_DIGEST_INVALID")
        elif any(ch not in "0123456789abcdef" for ch in self.signature_digest):
            issues.append("SEMANTIC_BINDING_SIGNATURE_DIGEST_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class SemanticDomainSnapshot:
    snapshot_ref: str
    semantic_version: str
    dsl_version: str
    type_system_ref: str
    precision_ref: str
    bindings: tuple[SemanticBinding, ...]

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not all(_valid_ref(x) for x in
                   (self.snapshot_ref, self.semantic_version, self.dsl_version,
                    self.type_system_ref, self.precision_ref)):
            issues.append("SEMANTIC_DOMAIN_ANCHOR_REQUIRED")
        if not isinstance(self.bindings, tuple) or any(not isinstance(x, SemanticBinding) for x in self.bindings):
            issues.append("SEMANTIC_DOMAIN_BINDINGS_INVALID")
        else:
            for binding in self.bindings:
                issues.extend(binding.validate())
            refs = [x.semantic_ref for x in self.bindings]
            if all(_valid_ref(ref) for ref in refs):
                if len(refs) != len(set(refs)):
                    issues.append("SEMANTIC_DOMAIN_DUPLICATE_SEMANTIC_REF")
                if refs != sorted(refs):
                    issues.append("SEMANTIC_DOMAIN_BINDINGS_NOT_CANONICAL")
        return tuple(sorted(set(issues)))

    @property
    def snapshot_digest(self) -> str:
        return _digest(asdict(self))


@dataclass(frozen=True, order=True)
class EvidenceDomainEntry:
    evidence_ref: str
    source_family_ref: str
    payload_digest: str
    status: str
    valid_from: str
    valid_to: str = ""
    claim_ref: str = ""
    scope_ref: str = ""

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not all(_valid_ref(x) for x in (self.evidence_ref, self.source_family_ref)):
            issues.append("EVIDENCE_DOMAIN_ENTRY_REFERENCE_INVALID")
        if not _valid_timestamp(self.valid_from):
            issues.append("EVIDENCE_DOMAIN_VALID_FROM_INVALID")
        if not isinstance(self.status, str) or self.status not in {"ACTIVE", "REVOKED", "EXPIRED", "CONFLICT", "UNVERIFIED", "INVALID"}:
            issues.append("EVIDENCE_DOMAIN_STATUS_INVALID")
        if self.valid_to and not _valid_timestamp(self.valid_to):
            issues.append("EVIDENCE_DOMAIN_VALID_TO_INVALID")
        if self.valid_to and _valid_timestamp(self.valid_from) and _valid_timestamp(self.valid_to):
            start = datetime.fromisoformat(self.valid_from.replace("Z", "+00:00"))
            end = datetime.fromisoformat(self.valid_to.replace("Z", "+00:00"))
            if end < start:
                issues.append("EVIDENCE_DOMAIN_VALIDITY_INTERVAL_INVALID")
        if self.claim_ref and not _valid_ref(self.claim_ref):
            issues.append("EVIDENCE_DOMAIN_CLAIM_REF_INVALID")
        if self.scope_ref and not _valid_ref(self.scope_ref):
            issues.append("EVIDENCE_DOMAIN_SCOPE_REF_INVALID")
        if not isinstance(self.payload_digest, str) or len(self.payload_digest) != 64:
            issues.append("EVIDENCE_DOMAIN_PAYLOAD_DIGEST_INVALID")
        elif any(ch not in "0123456789abcdef" for ch in self.payload_digest):
            issues.append("EVIDENCE_DOMAIN_PAYLOAD_DIGEST_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EvidenceDomainSnapshot:
    snapshot_ref: str
    evaluated_at: str
    entries: tuple[EvidenceDomainEntry, ...]

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not _valid_ref(self.snapshot_ref):
            issues.append("EVIDENCE_DOMAIN_SNAPSHOT_ANCHOR_REQUIRED")
        if not _valid_timestamp(self.evaluated_at):
            issues.append("EVIDENCE_DOMAIN_EVALUATED_AT_INVALID")
        if not isinstance(self.entries, tuple) or any(not isinstance(x, EvidenceDomainEntry) for x in self.entries):
            issues.append("EVIDENCE_DOMAIN_ENTRIES_INVALID")
        else:
            evaluated_at = datetime.fromisoformat(self.evaluated_at.replace("Z", "+00:00")) if _valid_timestamp(self.evaluated_at) else None
            for entry in self.entries:
                issues.extend(entry.validate())
                if evaluated_at is not None and _valid_timestamp(entry.valid_from):
                    valid_from = datetime.fromisoformat(entry.valid_from.replace("Z", "+00:00"))
                    valid_to = (datetime.fromisoformat(entry.valid_to.replace("Z", "+00:00"))
                                if entry.valid_to and _valid_timestamp(entry.valid_to) else None)
                    if entry.status == "ACTIVE" and (
                        evaluated_at < valid_from or (valid_to is not None and evaluated_at > valid_to)
                    ):
                        issues.append("EVIDENCE_DOMAIN_ACTIVE_STATUS_OUTSIDE_VALIDITY")
                    if entry.status == "EXPIRED" and (
                        valid_to is None or evaluated_at <= valid_to
                    ):
                        issues.append("EVIDENCE_DOMAIN_EXPIRED_STATUS_INVALID")
            refs = [x.evidence_ref for x in self.entries]
            if all(_valid_ref(ref) for ref in refs):
                if len(refs) != len(set(refs)):
                    issues.append("EVIDENCE_DOMAIN_DUPLICATE_EVIDENCE_REF")
                if refs != sorted(refs):
                    issues.append("EVIDENCE_DOMAIN_ENTRIES_NOT_CANONICAL")
        return tuple(sorted(set(issues)))

    @property
    def snapshot_digest(self) -> str:
        return _digest(asdict(self))

    @property
    def claim_refs(self) -> tuple[str, ...]:
        """Canonical claim projection for this evidence-domain snapshot."""
        return tuple(sorted({
            entry.claim_ref for entry in self.entries if entry.claim_ref
        }))

    @classmethod
    def from_evidence_store_snapshot(
        cls, snapshot: Any, *, claim_id: str | None = None,
        claim_ids: tuple[str, ...] | None = None, scope_id: str | None = None,
    ) -> "EvidenceDomainSnapshot":
        """Adapt an immutable evidence snapshot, optionally over a closed set of claims."""
        from .eag_ps import digest
        if claim_id is not None and claim_ids is not None:
            raise ValueError("EVIDENCE_DOMAIN_FILTER_AMBIGUOUS")
        requested_claim_ids = (claim_id,) if claim_id is not None else claim_ids
        if (requested_claim_ids is None) != (scope_id is None):
            raise ValueError("EVIDENCE_DOMAIN_FILTER_REQUIRES_CLAIM_AND_SCOPE")
        if requested_claim_ids is not None and (
            not isinstance(requested_claim_ids, tuple) or not requested_claim_ids
            or any(not _valid_ref(ref) for ref in requested_claim_ids)
            or requested_claim_ids != tuple(sorted(set(requested_claim_ids)))
            or not _valid_ref(scope_id)
        ):
            raise ValueError("EVIDENCE_DOMAIN_FILTER_INVALID")
        required = ("claims", "records", "verification_receipts", "snapshot_digest", "created_at")
        if any(not hasattr(snapshot, name) for name in required):
            raise ValueError("EVIDENCE_DOMAIN_SOURCE_SNAPSHOT_INVALID")
        revocation_receipts = getattr(snapshot, "revocation_receipts", ())
        if (
            not isinstance(snapshot.claims, tuple) or not isinstance(snapshot.records, tuple)
            or not isinstance(snapshot.verification_receipts, tuple)
            or not isinstance(revocation_receipts, tuple)
        ):
            raise ValueError("EVIDENCE_DOMAIN_SOURCE_SNAPSHOT_INVALID")
        if (not isinstance(snapshot.snapshot_digest, str) or len(snapshot.snapshot_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in snapshot.snapshot_digest)
            or not _valid_timestamp(snapshot.created_at)):
            raise ValueError("EVIDENCE_DOMAIN_SOURCE_SNAPSHOT_METADATA_INVALID")
        try:
            source_body = {
                "claims": [asdict(item) for item in snapshot.claims],
                "records": [asdict(item) for item in snapshot.records],
                "verification_receipts": [asdict(item) for item in snapshot.verification_receipts],
            }
            if revocation_receipts:
                source_body["revocation_receipts"] = [asdict(item) for item in revocation_receipts]
            tenant_ref = getattr(snapshot, "tenant_ref", "")
            if tenant_ref and (
                not isinstance(tenant_ref, str) or not tenant_ref.startswith("tenant:")
            ):
                raise ValueError("EVIDENCE_DOMAIN_TENANT_REF_INVALID")
            if tenant_ref:
                source_body["tenant_ref"] = tenant_ref
            if digest(source_body) != snapshot.snapshot_digest:
                raise ValueError("EVIDENCE_DOMAIN_SOURCE_SNAPSHOT_DIGEST_MISMATCH")
            entries = []
            evaluated_at = datetime.fromisoformat(snapshot.created_at.replace("Z", "+00:00"))
            source_records = snapshot.records
            source_claims = snapshot.claims
            if requested_claim_ids is not None:
                requested = set(requested_claim_ids)
                source_records = tuple(
                    record for record in snapshot.records
                    if record.claim_id in requested and record.scope_id == scope_id
                )
                source_claims = tuple(
                    claim for claim in snapshot.claims
                    if claim.claim_id in requested and claim.scope_id == scope_id
                )
                if {claim.claim_id for claim in source_claims} != requested:
                    raise ValueError("EVIDENCE_DOMAIN_FILTER_CLAIM_NOT_FOUND")
            source_evidence_ids = {record.evidence_id for record in source_records}
            source_receipts = tuple(
                receipt for receipt in snapshot.verification_receipts
                if receipt.evidence_id in source_evidence_ids
            )
            source_revocations = tuple(
                receipt for receipt in revocation_receipts
                if receipt.evidence_id in source_evidence_ids
            )
            revoked_evidence_ids = {receipt.evidence_id for receipt in source_revocations}
            for record in source_records:
                verification = getattr(record.verification, "value", record.verification)
                if record.evidence_id in revoked_evidence_ids or verification == "REVOKED":
                    status = "REVOKED"
                elif verification == "VERIFIED":
                    status = "ACTIVE"
                    if record.valid_until:
                        valid_to = datetime.fromisoformat(record.valid_until.replace("Z", "+00:00"))
                        if evaluated_at > valid_to:
                            status = "EXPIRED"
                elif verification == "INVALID":
                    status = "INVALID"
                else:
                    status = "UNVERIFIED"
                entries.append(EvidenceDomainEntry(
                    evidence_ref=record.evidence_id,
                    source_family_ref=record.source_family,
                    payload_digest=record.payload_digest,
                    status=status,
                    valid_from=record.observed_at,
                    valid_to=record.valid_until,
                    claim_ref=record.claim_id,
                    scope_ref=record.scope_id,
                ))
            projection_body = {
                "claims": [asdict(item) for item in source_claims],
                "records": [asdict(item) for item in source_records],
                "verification_receipts": [asdict(item) for item in source_receipts],
                **({"revocation_receipts": [asdict(item) for item in source_revocations]} if source_revocations else {}),
                **({"tenant_ref": tenant_ref} if tenant_ref else {}),
                "claim_id": claim_id,
                "scope_id": scope_id,
            }
            if claim_ids is not None:
                if len(claim_ids) == 1:
                    projection_body["claim_id"] = claim_ids[0]
                else:
                    projection_body["claim_ids"] = list(claim_ids)
            result = cls(
                snapshot_ref="evidence-projection-sha256:" + digest(projection_body),
                evaluated_at=snapshot.created_at,
                entries=tuple(sorted(entries, key=lambda item: item.evidence_ref)),
            )
            issues = result.validate()
            if issues:
                raise ValueError("EVIDENCE_DOMAIN_SOURCE_SNAPSHOT_INVALID|" + "|".join(issues))
            return result
        except (AttributeError, TypeError, ValueError, KeyError, OverflowError) as exc:
            if isinstance(exc, ValueError) and str(exc).startswith("EVIDENCE_DOMAIN_"):
                raise
            raise ValueError("EVIDENCE_DOMAIN_SOURCE_SNAPSHOT_INVALID") from exc


@dataclass(frozen=True)
class OpenDomainScopeSnapshot:
    tenant_ref: str
    scope_id: str
    anchor_ref: str
    target_ref: str
    target_contract_ref: str
    claim_ref: str
    object_domain: ObjectDomainSnapshot
    semantic_domain: SemanticDomainSnapshot
    evidence_domain: EvidenceDomainSnapshot
    rule_snapshot_ref: str
    rule_version: str
    assumptions: tuple[str, ...]
    observation_limit_ref: str
    maximum_converged_boundary_ref: str
    resource_budget_ref: str
    parameter_digests: tuple[tuple[str, str], ...]
    related_claim_refs: tuple[str, ...] = ()
    relation_constraints: tuple[Any, ...] = ()
    # First-class LCSE structural parameters. Empty values preserve claim-only
    # workflows; structural identity/relation proof admission must require all five.
    logic_layer_ref: str = ""
    limiting_standard_ref: str = ""
    application_range_ref: str = ""
    time_window_ref: str = ""
    rank_ref: str = ""
    identity_lock_required: bool = False
    identity_target_refs: tuple[str, ...] = ()
    scope_mode: OpenDomainScopeMode = OpenDomainScopeMode.UNCLASSIFIED
    temporary_local_contract: TemporaryLocalOntologyContract | None = None
    structure_preclassification: StructurePreclassification | None = None

    def __post_init__(self) -> None:
        if isinstance(self.scope_mode, str) and not isinstance(self.scope_mode, OpenDomainScopeMode):
            try:
                object.__setattr__(self, "scope_mode", OpenDomainScopeMode(self.scope_mode))
            except ValueError:
                pass

    @property
    def claim_refs(self) -> tuple[str, ...]:
        return tuple(sorted((self.claim_ref, *self.related_claim_refs)))

    def validate(self) -> tuple[str, ...]:
        issues = []
        required = (self.tenant_ref, self.scope_id, self.anchor_ref, self.target_ref,
                    self.target_contract_ref, self.claim_ref, self.rule_snapshot_ref, self.rule_version,
                    self.observation_limit_ref, self.maximum_converged_boundary_ref,
                    self.resource_budget_ref)
        if not all(_valid_ref(x) for x in required):
            issues.append("OPEN_DOMAIN_SCOPE_REQUIRED_REFERENCE_MISSING")
        if not _unique_refs(self.assumptions):
            issues.append("OPEN_DOMAIN_SCOPE_ASSUMPTIONS_INVALID")
        if type(self.identity_lock_required) is not bool:
            issues.append("OPEN_DOMAIN_IDENTITY_LOCK_FLAG_INVALID")
        if (not isinstance(self.identity_target_refs, tuple)
            or not _unique_refs(self.identity_target_refs)
            or self.identity_target_refs != tuple(sorted(self.identity_target_refs))):
            issues.append("OPEN_DOMAIN_IDENTITY_TARGET_REFS_INVALID")
        elif self.identity_target_refs and not self.identity_lock_required:
            issues.append("OPEN_DOMAIN_IDENTITY_TARGETS_WITHOUT_IDENTITY_LOCK")
        elif self.identity_target_refs and not set(self.identity_target_refs).issubset(
            {item.object_ref for item in self.object_domain.entries}
        ):
            issues.append("OPEN_DOMAIN_IDENTITY_TARGET_OUTSIDE_OBJECT_DOMAIN")
        if (self.identity_lock_required and self.identity_target_refs
            and self.target_ref not in self.identity_target_refs):
            issues.append("OPEN_DOMAIN_IDENTITY_TARGETS_MUST_INCLUDE_SCOPE_TARGET")
        structural_refs = (
            self.logic_layer_ref, self.limiting_standard_ref,
            self.application_range_ref, self.time_window_ref, self.rank_ref,
        )
        if self.identity_lock_required and not all(_valid_ref(value) for value in structural_refs):
            issues.append("OPEN_DOMAIN_IDENTITY_LOCK_STRUCTURAL_PARAMETERS_REQUIRED")
        if any(structural_refs) and not all(_valid_ref(value) for value in structural_refs):
            issues.append("OPEN_DOMAIN_STRUCTURAL_PARAMETERS_INCOMPLETE")
        if (
            not _unique_refs(self.related_claim_refs)
            or self.related_claim_refs != tuple(sorted(self.related_claim_refs))
            or self.claim_ref in self.related_claim_refs
        ):
            issues.append("OPEN_DOMAIN_SCOPE_RELATED_CLAIMS_INVALID")
        required_parameter_keys = {
            "anchor", "target", "target_contract", "rule_snapshot", "precision",
            "observation_limit", "maximum_converged_boundary", "resource_budget",
        }
        if (not isinstance(self.parameter_digests, tuple)
            or any(not isinstance(item, tuple) or len(item) != 2 for item in self.parameter_digests)):
            issues.append("OPEN_DOMAIN_SCOPE_PARAMETER_DIGESTS_INVALID")
        else:
            keys = [item[0] for item in self.parameter_digests]
            if any(not _valid_ref(key) for key in keys):
                issues.append("OPEN_DOMAIN_SCOPE_PARAMETER_DIGEST_KEYS_INVALID")
            elif (len(keys) != len(set(keys)) or set(keys) != required_parameter_keys
                  or keys != sorted(keys)):
                issues.append("OPEN_DOMAIN_SCOPE_PARAMETER_DIGEST_KEYS_INVALID")
            for key, value in self.parameter_digests:
                if (not _valid_ref(key) or not isinstance(value, str) or len(value) != 64
                    or any(ch not in "0123456789abcdef" for ch in value)):
                    issues.append("OPEN_DOMAIN_SCOPE_PARAMETER_DIGEST_VALUE_INVALID")
        expected_types = (
            ("object", self.object_domain, ObjectDomainSnapshot),
            ("semantic", self.semantic_domain, SemanticDomainSnapshot),
            ("evidence", self.evidence_domain, EvidenceDomainSnapshot),
        )
        for name, snapshot, expected_type in expected_types:
            if not isinstance(snapshot, expected_type):
                issues.append("OPEN_DOMAIN_" + name.upper() + "_SNAPSHOT_INVALID")
            else:
                issues.extend(snapshot.validate())
        if (isinstance(self.object_domain, ObjectDomainSnapshot)
            and self.object_domain.source_scope_id
            and self.object_domain.source_scope_id != self.scope_id):
            issues.append("OPEN_DOMAIN_OBJECT_SCOPE_ID_MISMATCH")
        if (
            not isinstance(self.relation_constraints, tuple)
            or len(self.relation_constraints) > 512
        ):
            issues.append("OPEN_DOMAIN_RELATION_CONSTRAINTS_INVALID")
        elif self.relation_constraints:
            if not all(_valid_ref(value) for value in (
                self.logic_layer_ref, self.limiting_standard_ref,
                self.application_range_ref, self.time_window_ref, self.rank_ref,
            )):
                issues.append("OPEN_DOMAIN_RELATION_STRUCTURAL_PARAMETERS_REQUIRED")
            from types import SimpleNamespace
            from .relation_constraints import RelationConstraint
            from .relation_semantics import EcologicalRelationConstraint
            if not isinstance(self.semantic_domain, SemanticDomainSnapshot) or not isinstance(
                self.object_domain, ObjectDomainSnapshot
            ):
                issues.append("OPEN_DOMAIN_RELATION_CONSTRAINTS_DOMAIN_REQUIRED")
            else:
                relation_refs = frozenset(
                    item.semantic_ref for item in self.semantic_domain.bindings
                    if item.kind == "RELATION"
                )
                object_refs = frozenset(item.object_ref for item in self.object_domain.entries)
                graph_domain = SimpleNamespace(
                    relation_refs=relation_refs, object_refs=object_refs,
                )
                constraint_refs = []
                ecological_constraints = []
                for constraint in self.relation_constraints:
                    if isinstance(constraint, RelationConstraint):
                        issues.extend(constraint.validate(graph_domain))
                        if isinstance(constraint.constraint_ref, str):
                            constraint_refs.append(constraint.constraint_ref)
                    elif isinstance(constraint, EcologicalRelationConstraint):
                        issues.extend(constraint.validate(graph_domain))
                        if isinstance(constraint.constraint_ref, str):
                            constraint_refs.append(constraint.constraint_ref)
                        ecological_constraints.append(constraint)
                    else:
                        issues.append("OPEN_DOMAIN_RELATION_CONSTRAINT_TYPE_INVALID")
                if ecological_constraints and (
                    len(ecological_constraints) != 1 or len(self.relation_constraints) != 1
                ):
                    issues.append("OPEN_DOMAIN_ECOLOGICAL_RELATION_CONSTRAINT_SCOPE_MUST_BE_ISOLATED")
                if ecological_constraints:
                    if not self.identity_lock_required:
                        issues.append("OPEN_DOMAIN_ECOLOGICAL_RELATION_P_ID_LOCK_REQUIRED")
                    declared_identity_targets = set(
                        self.identity_target_refs or (self.target_ref,)
                    )
                    required_identity_targets = set(ecological_constraints[0].participant_refs)
                    if not required_identity_targets.issubset(declared_identity_targets):
                        issues.append("OPEN_DOMAIN_ECOLOGICAL_RELATION_PARTICIPANT_P_ID_TARGETS_INCOMPLETE")
                if (
                    len(constraint_refs) != len(set(constraint_refs))
                    or constraint_refs != sorted(constraint_refs)
                ):
                    issues.append("OPEN_DOMAIN_RELATION_CONSTRAINT_ORDER_INVALID")
        if isinstance(self.evidence_domain, EvidenceDomainSnapshot):
            for entry in self.evidence_domain.entries:
                if not entry.claim_ref or not entry.scope_ref:
                    issues.append("OPEN_DOMAIN_EVIDENCE_SCOPE_BINDING_REQUIRED")
                elif entry.claim_ref not in self.claim_refs or entry.scope_ref != self.scope_id:
                    issues.append("OPEN_DOMAIN_EVIDENCE_SCOPE_BINDING_MISMATCH")
        if not isinstance(self.scope_mode, OpenDomainScopeMode):
            issues.append("OPEN_DOMAIN_SCOPE_MODE_INVALID")
        if self.structure_preclassification is not None:
            preclassification = self.structure_preclassification
            if not isinstance(preclassification, StructurePreclassification):
                issues.append("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_INVALID")
            else:
                pre_issues = preclassification.validate()
                issues.extend(pre_issues)
                if not pre_issues:
                    if preclassification.scope_id != self.scope_id or preclassification.claim_ref != self.claim_ref:
                        issues.append("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_SCOPE_BINDING_MISMATCH")
                    object_refs = {
                        getattr(item, "object_ref", "")
                        for item in getattr(self.object_domain, "entries", ())
                    }
                    if not set(preclassification.structure_refs).issubset(object_refs):
                        issues.append("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_OBJECTS_OUT_OF_SCOPE")
                    evidence_refs = {
                        getattr(item, "evidence_ref", "")
                        for item in getattr(self.evidence_domain, "entries", ())
                    }
                    required_preclassification_evidence = {
                        evidence_ref
                        for assessment in preclassification.assessments
                        for evidence_ref in assessment.evidence_refs
                    }
                    if not required_preclassification_evidence.issubset(evidence_refs):
                        issues.append("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_EVIDENCE_OUTSIDE_SNAPSHOT")
                    identity_targets = (
                        self.identity_target_refs
                        if isinstance(self.identity_target_refs, tuple) and self.identity_target_refs
                        else (self.target_ref,)
                    )
                    if not set(preclassification.structure_refs).issubset(set(identity_targets)):
                        issues.append("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_IDENTITY_TARGETS_INCOMPLETE")
                    relation_refs = {
                        getattr(item, "constraint_ref", "") for item in self.relation_constraints
                    }
                    if not set(preclassification.relation_constraint_refs).issubset(relation_refs):
                        issues.append("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_RELATION_BINDING_MISMATCH")
                    if preclassification.temporary_local_contract_ref:
                        if (
                            self.temporary_local_contract is None
                            or self.temporary_local_contract.contract_ref != preclassification.temporary_local_contract_ref
                        ):
                            issues.append("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_TEMPORARY_CONTRACT_MISMATCH")
                    classified = {
                        item.dimension: item.value for item in preclassification.assessments
                        if item.status is PreclassificationStatus.CLASSIFIED
                    }
                    if (
                        classified.get(PreclassificationDimension.TEMPORAL_BINDING)
                        == TemporalBindingMode.TEMPORALLY_BOUND.value and not self.time_window_ref
                    ):
                        issues.append("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_TIME_WINDOW_REQUIRED")
                    if (
                        classified.get(PreclassificationDimension.CRITERION_MODE)
                        == CriterionMode.EMBEDDED_LOCAL_LIMIT_SCALE.value
                        and not (self.limiting_standard_ref and self.application_range_ref)
                    ):
                        issues.append("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_LIMIT_SCALE_REQUIRED")
                    if (
                        classified.get(PreclassificationDimension.ECOLOGICAL_MODE)
                        == EcologicalMode.MULTI_STRUCTURE_SYNCHRONOUS.value
                        and not preclassification.relation_constraint_refs
                    ):
                        issues.append("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_SYNCHRONOUS_RELATION_REQUIRED")
        if self.scope_mode is OpenDomainScopeMode.TEMPORARY_LOCAL:
            if not isinstance(self.temporary_local_contract, TemporaryLocalOntologyContract):
                issues.append("OPEN_DOMAIN_TEMPORARY_LOCAL_CONTRACT_REQUIRED")
            else:
                issues.extend(self.temporary_local_contract.validate())
                evidence_refs = (
                    {entry.evidence_ref for entry in self.evidence_domain.entries}
                    if isinstance(self.evidence_domain, EvidenceDomainSnapshot) else set()
                )
                semantic_refs = (
                    {binding.semantic_ref for binding in self.semantic_domain.bindings}
                    if isinstance(self.semantic_domain, SemanticDomainSnapshot) else set()
                )
                if not isinstance(self.object_domain, ObjectDomainSnapshot):
                    issues.append("OPEN_DOMAIN_TEMPORARY_LOCAL_OBJECT_DOMAIN_REQUIRED")
                elif self.object_domain.is_closed_proven:
                    issues.append("OPEN_DOMAIN_TEMPORARY_LOCAL_CANNOT_CLAIM_GLOBAL_CLOSURE")
                if self.temporary_local_contract.maximum_converged_boundary_ref != self.maximum_converged_boundary_ref:
                    issues.append("OPEN_DOMAIN_TEMPORARY_LOCAL_BOUNDARY_BINDING_MISMATCH")
                if not set(self.temporary_local_contract.objective_limit_evidence_refs).issubset(evidence_refs):
                    issues.append("OPEN_DOMAIN_TEMPORARY_LOCAL_LIMIT_EVIDENCE_OUTSIDE_SNAPSHOT")
                if not set(self.temporary_local_contract.falsifiable_condition_refs).issubset(semantic_refs):
                    issues.append("OPEN_DOMAIN_TEMPORARY_LOCAL_FALSIFIABLE_CONDITION_OUTSIDE_SEMANTIC_DOMAIN")
        elif self.scope_mode is OpenDomainScopeMode.CLOSED_PROVEN:
            if not self.object_domain.is_closed_proven:
                issues.append("OPEN_DOMAIN_CLOSED_MODE_REQUIRES_CLOSURE_CERTIFICATE")
            if self.temporary_local_contract is not None:
                issues.append("OPEN_DOMAIN_CLOSED_MODE_CANNOT_CARRY_TEMPORARY_LOCAL_CONTRACT")
        elif self.temporary_local_contract is not None:
            issues.append("OPEN_DOMAIN_UNCLASSIFIED_SCOPE_CANNOT_CARRY_LOCAL_CONTRACT")
        return tuple(sorted(set(issues)))

    def digest_body(self) -> dict[str, Any]:
        return {
            "tenant_ref": self.tenant_ref,
            "scope_id": self.scope_id,
            "anchor_ref": self.anchor_ref,
            "target_ref": self.target_ref,
            "target_contract_ref": self.target_contract_ref,
            "claim_ref": self.claim_ref,
            "scope_mode": self.scope_mode.value if isinstance(self.scope_mode, OpenDomainScopeMode) else str(self.scope_mode),
            "temporary_local_contract": (
                asdict(self.temporary_local_contract)
                if isinstance(self.temporary_local_contract, TemporaryLocalOntologyContract) else None
            ),
            "object_domain_digest": self.object_domain.snapshot_digest,
            "semantic_domain_digest": self.semantic_domain.snapshot_digest,
            "evidence_domain_digest": self.evidence_domain.snapshot_digest,
            "rule_snapshot_ref": self.rule_snapshot_ref,
            "rule_version": self.rule_version,
            "observation_limit_ref": self.observation_limit_ref,
            "maximum_converged_boundary_ref": self.maximum_converged_boundary_ref,
            "resource_budget_ref": self.resource_budget_ref,
            "assumptions": tuple(sorted(self.assumptions)),
            "parameter_digests": self.parameter_digests,
            "structural_parameters": {
                "logic_layer_ref": self.logic_layer_ref,
                "precision_ref": self.semantic_domain.precision_ref,
                "limiting_standard_ref": self.limiting_standard_ref,
                "application_range_ref": self.application_range_ref,
                "time_window_ref": self.time_window_ref,
                "rank_ref": self.rank_ref,
                "identity_lock_required": self.identity_lock_required,
                "identity_target_refs": self.identity_target_refs,
            },
            **({"related_claim_refs": self.related_claim_refs} if self.related_claim_refs else {}),
            **({
                "relation_constraints": [
                    ({
                        "constraint_ref": item.constraint_ref,
                        "relation_ref": item.relation_ref,
                        "relation_kind": item.relation_kind.value,
                        "participant_refs": item.participant_refs,
                        "relation_constraint_basis_digest": item.relation_constraint_basis_digest,
                        "proof_target_assignment_digest": item.proof_target_assignment_digest,
                        "proof_target_contract_ref": item.proof_target_contract_ref,
                        "proof_obligation_kinds": item.proof_obligation_kinds,
                        "required_proof_refs": item.required_proof_refs,
                        **({
                            "environment_parameter_ref": item.environment_parameter_ref,
                            "environment_parameter_proof_ref": item.environment_parameter_proof_ref,
                            "parameter_boundary_digest": item.parameter_boundary_digest,
                            "environment_parameter_boundary": (
                                item.environment_parameter_boundary.body()
                                if item.environment_parameter_boundary is not None else None
                            ),
                        } if (
                            getattr(item, "environment_parameter_boundary", None) is not None
                            or getattr(item, "environment_parameter_ref", "")
                            or getattr(item, "environment_parameter_proof_ref", "")
                            or getattr(item, "parameter_boundary_digest", "")
                        ) else {}),
                    } if hasattr(item, "relation_kind") else {
                        "constraint_ref": item.constraint_ref,
                        "relation_ref": item.relation_ref,
                        "kind": item.kind.value,
                        "source_ref": item.source_ref,
                        "target_ref": item.target_ref,
                    })
                    for item in self.relation_constraints
                ]
            } if self.relation_constraints else {}),
            **({
                "structure_preclassification": {
                    "preclassification_ref": self.structure_preclassification.preclassification_ref,
                    **self.structure_preclassification.body(),
                }
            } if self.structure_preclassification is not None else {}),
        }

    @property
    def relation_constraints_digest(self) -> str:
        if not self.relation_constraints:
            return ""
        if len(self.relation_constraints) == 1 and hasattr(
            self.relation_constraints[0], "proof_target_assignment_digest"
        ):
            return self.relation_constraints[0].proof_target_assignment_digest
        return _digest([
            {
                "constraint_ref": item.constraint_ref,
                "relation_ref": item.relation_ref,
                "kind": item.kind.value,
                "source_ref": item.source_ref,
                "target_ref": item.target_ref,
            }
            for item in self.relation_constraints
        ])

    @property
    def relation_basis_digest(self) -> str:
        """Digest the anchored scope before adding the ecological relation constraint."""
        body = self.digest_body()
        body.pop("relation_constraints", None)
        body.pop("target_contract_ref", None)
        # The target-contract parameter digest is itself derived from the
        # relation target contract in an ecological scope. Including it here
        # would recreate the artifact -> target contract -> scope-basis cycle.
        body["parameter_digests"] = tuple(
            (key, value) for key, value in self.parameter_digests
            if key != "target_contract"
        )
        return _digest(body)

    @property
    def scope_digest(self) -> str:
        issues = self.validate()
        if issues:
            raise ValueError("|".join(issues))
        return _digest(self.digest_body())

    def to_local_scope(self):
        """Project the three-axis snapshot into the existing proof-impact scope contract."""
        from .locality import LocalScope
        issues = self.validate()
        if issues:
            raise ValueError("|".join(issues))
        evidence_digest = self.evidence_domain.snapshot_digest
        scope_assumptions = set(self.assumptions)
        for constraint in self.relation_constraints:
            required_refs = getattr(constraint, "required_proof_refs", ())
            if isinstance(required_refs, tuple):
                scope_assumptions.update(
                    ref for ref in required_refs
                    if isinstance(ref, str) and ref.strip()
                )
        return LocalScope(
            scope_id=self.scope_id,
            target_ref=self.target_ref,
            anchor_ref=self.anchor_ref,
            universe_ref=self.object_domain.snapshot_ref,
            target_contract_ref=self.target_contract_ref,
            claim_ref=self.claim_ref,
            semantic_version=self.semantic_domain.semantic_version,
            rule_version=self.rule_version,
            evidence_snapshot_digest=evidence_digest,
            precision_ref=self.semantic_domain.precision_ref,
            assumptions=tuple(sorted(scope_assumptions)),
            object_domain_digest=self.object_domain.snapshot_digest,
            semantic_domain_digest=self.semantic_domain.snapshot_digest,
            evidence_domain_digest=evidence_digest,
            tenant_ref=self.tenant_ref,
            rule_snapshot_ref=self.rule_snapshot_ref,
            observation_limit_ref=self.observation_limit_ref,
            maximum_converged_boundary_ref=self.maximum_converged_boundary_ref,
            resource_budget_ref=self.resource_budget_ref,
            parameter_snapshot_digest=_digest({
                # The consuming target contract is independently signed and
                # bound through target_contract_ref. It must not mutate the
                # structural parameter snapshot used to replay source proofs.
                "parameter_digests": tuple(
                    (key, value) for key, value in self.parameter_digests
                    if key != "target_contract"
                ),
                "structural_parameters": {
                    "logic_layer_ref": self.logic_layer_ref,
                    "precision_ref": self.semantic_domain.precision_ref,
                    "limiting_standard_ref": self.limiting_standard_ref,
                    "application_range_ref": self.application_range_ref,
                    "time_window_ref": self.time_window_ref,
                    "rank_ref": self.rank_ref,
                    "identity_lock_required": self.identity_lock_required,
                    "identity_target_refs": self.identity_target_refs,
                    "scope_mode": self.scope_mode.value if isinstance(self.scope_mode, OpenDomainScopeMode) else str(self.scope_mode),
                    "temporary_local_contract_ref": (
                        self.temporary_local_contract.contract_ref
                        if isinstance(self.temporary_local_contract, TemporaryLocalOntologyContract) else ""
                    ),
                },
            }),
            related_claim_refs=self.related_claim_refs,
            relation_constraints_digest=self.relation_constraints_digest,
            open_domain_scope_snapshot_ref="open-domain-scope-sha256:" + self.scope_digest,
        )


    def to_identity_local_scope(self, target_ref: str):
        """Project the identity-relevant local scope, excluding task/relation contracts.

        P_id receipts must not depend on a relation artifact or task target contract:
        those artifacts may themselves consume P_id receipts. This stable identity
        scope is participant-specific and binds the object, semantic, evidence,
        rule and structural-parameter snapshots without that circular dependency.
        """
        from .locality import LocalScope
        issues = self.validate()
        if issues:
            raise ValueError("|".join(issues))
        if not _valid_ref(target_ref):
            raise ValueError("OPEN_DOMAIN_P_ID_TARGET_REFERENCE_INVALID")
        identity_policy_ref = "identity-contract-policy:v1"
        evidence_digest = self.evidence_domain.snapshot_digest
        identity_parameter_digests = tuple(
            (key, value) for key, value in self.parameter_digests
            if key != "target_contract"
        )
        parameter_digest = _digest({
            # P_id is a prerequisite for task/relation target contracts; it
            # must not be invalidated by the contract that consumes its proof.
            "parameter_digests": identity_parameter_digests,
            "structural_parameters": {
                "logic_layer_ref": self.logic_layer_ref,
                "precision_ref": self.semantic_domain.precision_ref,
                "limiting_standard_ref": self.limiting_standard_ref,
                "application_range_ref": self.application_range_ref,
                "time_window_ref": self.time_window_ref,
                "rank_ref": self.rank_ref,
                "identity_lock_required": self.identity_lock_required,
                "identity_target_refs": self.identity_target_refs,
            },
        })
        return LocalScope(
            scope_id=self.scope_id,
            target_ref=target_ref,
            anchor_ref=self.anchor_ref,
            universe_ref=self.object_domain.snapshot_ref,
            target_contract_ref=identity_policy_ref,
            claim_ref=self.claim_ref,
            semantic_version=self.semantic_domain.semantic_version,
            rule_version=self.rule_version,
            evidence_snapshot_digest=evidence_digest,
            precision_ref=self.semantic_domain.precision_ref,
            assumptions=tuple(sorted(set(self.assumptions))),
            object_domain_digest=self.object_domain.snapshot_digest,
            semantic_domain_digest=self.semantic_domain.snapshot_digest,
            evidence_domain_digest=evidence_digest,
            tenant_ref=self.tenant_ref,
            rule_snapshot_ref=self.rule_snapshot_ref,
            observation_limit_ref=self.observation_limit_ref,
            maximum_converged_boundary_ref=self.maximum_converged_boundary_ref,
            resource_budget_ref=self.resource_budget_ref,
            parameter_snapshot_digest=parameter_digest,
            related_claim_refs=self.related_claim_refs,
        )


@dataclass(frozen=True)
class ScopeExpansionDelta:
    previous_scope_digest: str
    new_scope: OpenDomainScopeSnapshot
    added_object_refs: tuple[str, ...]
    changed_object_refs: tuple[str, ...]
    removed_object_refs: tuple[str, ...]
    added_semantic_refs: tuple[str, ...]
    changed_semantic_refs: tuple[str, ...]
    removed_semantic_refs: tuple[str, ...]
    added_evidence_refs: tuple[str, ...]
    changed_evidence_refs: tuple[str, ...]
    revoked_evidence_refs: tuple[str, ...]
    removed_evidence_refs: tuple[str, ...]
    rules_changed: bool
    assumptions_changed: bool
    anchor_changed: bool
    target_changed: bool
    target_contract_changed: bool
    precision_changed: bool
    semantic_version_changed: bool
    object_snapshot_changed: bool
    object_selection_rules_changed: bool
    semantic_snapshot_changed: bool
    semantic_type_system_changed: bool
    evidence_snapshot_changed: bool
    evidence_evaluation_time_changed: bool
    observation_limit_changed: bool
    maximum_converged_boundary_changed: bool
    resource_budget_changed: bool
    parameters_changed: bool
    related_claims_changed: bool = False
    relation_constraints_changed: bool = False
    scope_mode_changed: bool = False
    temporary_local_contract_changed: bool = False

    @property
    def scope_digest_changed(self) -> bool:
        return self.new_scope.scope_digest != self.previous_scope_digest

    def validate(self) -> tuple[str, ...]:
        issues = list(self.new_scope.validate()) if isinstance(self.new_scope, OpenDomainScopeSnapshot) else [
            "OPEN_DOMAIN_SCOPE_DELTA_SCOPE_INVALID"]
        if (not _valid_ref(self.previous_scope_digest) or len(self.previous_scope_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in self.previous_scope_digest)):
            issues.append("OPEN_DOMAIN_SCOPE_DELTA_BASE_DIGEST_INVALID")
        bool_fields = (
            self.rules_changed, self.assumptions_changed, self.anchor_changed,
            self.target_changed, self.target_contract_changed, self.precision_changed,
            self.semantic_version_changed, self.object_snapshot_changed,
            self.object_selection_rules_changed, self.semantic_snapshot_changed,
            self.semantic_type_system_changed, self.evidence_snapshot_changed,
            self.evidence_evaluation_time_changed, self.observation_limit_changed,
            self.maximum_converged_boundary_changed, self.resource_budget_changed,
            self.parameters_changed, self.related_claims_changed,
            self.relation_constraints_changed, self.scope_mode_changed,
            self.temporary_local_contract_changed,
        )
        if any(type(value) is not bool for value in bool_fields):
            issues.append("OPEN_DOMAIN_SCOPE_DELTA_FLAGS_INVALID")
        ref_fields = (
            self.added_object_refs, self.changed_object_refs, self.removed_object_refs,
            self.added_semantic_refs, self.changed_semantic_refs, self.removed_semantic_refs,
            self.added_evidence_refs, self.changed_evidence_refs, self.revoked_evidence_refs,
            self.removed_evidence_refs,
        )
        if any(not _unique_refs(values) or values != tuple(sorted(values)) for values in ref_fields):
            issues.append("OPEN_DOMAIN_SCOPE_DELTA_REFERENCE_SETS_INVALID")
        return tuple(sorted(set(issues)))

    @classmethod
    def between(cls, previous: OpenDomainScopeSnapshot,
                new_scope: OpenDomainScopeSnapshot) -> "ScopeExpansionDelta":
        if not isinstance(previous, OpenDomainScopeSnapshot) or not isinstance(new_scope, OpenDomainScopeSnapshot):
            raise TypeError("OPEN_DOMAIN_SCOPE_DELTA_INPUT_INVALID")
        if previous.validate() or new_scope.validate():
            raise ValueError("OPEN_DOMAIN_SCOPE_DELTA_SCOPE_INVALID")
        if previous.scope_id != new_scope.scope_id or previous.tenant_ref != new_scope.tenant_ref:
            raise ValueError("OPEN_DOMAIN_SCOPE_ID_OR_TENANT_CANNOT_CHANGE")
        if previous.claim_ref != new_scope.claim_ref:
            raise ValueError("OPEN_DOMAIN_SCOPE_CLAIM_CANNOT_CHANGE")

        old_objects = {x.object_ref: x for x in previous.object_domain.entries}
        new_objects = {x.object_ref: x for x in new_scope.object_domain.entries}
        old_semantics = {x.semantic_ref: x for x in previous.semantic_domain.bindings}
        new_semantics = {x.semantic_ref: x for x in new_scope.semantic_domain.bindings}
        old_evidence = {x.evidence_ref: x for x in previous.evidence_domain.entries}
        new_evidence = {x.evidence_ref: x for x in new_scope.evidence_domain.entries}

        added_evidence = set(new_evidence) - set(old_evidence)
        changed_evidence = {ref for ref in set(old_evidence) & set(new_evidence)
                            if old_evidence[ref] != new_evidence[ref]}
        revoked_evidence = {ref for ref in set(old_evidence) & set(new_evidence)
                            if old_evidence[ref].status == "ACTIVE"
                            and new_evidence[ref].status in {"REVOKED", "EXPIRED"}}
        old_parameters = dict(previous.parameter_digests)
        new_parameters = dict(new_scope.parameter_digests)

        return cls(
            previous.scope_digest, new_scope,
            tuple(sorted(set(new_objects) - set(old_objects))),
            tuple(sorted(ref for ref in set(old_objects) & set(new_objects)
                         if old_objects[ref] != new_objects[ref])),
            tuple(sorted(set(old_objects) - set(new_objects))),
            tuple(sorted(set(new_semantics) - set(old_semantics))),
            tuple(sorted(ref for ref in set(old_semantics) & set(new_semantics)
                         if old_semantics[ref] != new_semantics[ref])),
            tuple(sorted(set(old_semantics) - set(new_semantics))),
            tuple(sorted(added_evidence)),
            tuple(sorted(changed_evidence)),
            tuple(sorted(revoked_evidence)),
            tuple(sorted(set(old_evidence) - set(new_evidence))),
            previous.rule_snapshot_ref != new_scope.rule_snapshot_ref
                or previous.rule_version != new_scope.rule_version
                or old_parameters["rule_snapshot"] != new_parameters["rule_snapshot"],
            set(previous.assumptions) != set(new_scope.assumptions),
            previous.anchor_ref != new_scope.anchor_ref
                or old_parameters["anchor"] != new_parameters["anchor"],
            previous.target_ref != new_scope.target_ref
                or old_parameters["target"] != new_parameters["target"],
            previous.target_contract_ref != new_scope.target_contract_ref
                or old_parameters["target_contract"] != new_parameters["target_contract"],
            previous.semantic_domain.precision_ref != new_scope.semantic_domain.precision_ref
                or old_parameters["precision"] != new_parameters["precision"],
            previous.semantic_domain.semantic_version != new_scope.semantic_domain.semantic_version
                or previous.semantic_domain.dsl_version != new_scope.semantic_domain.dsl_version,
            previous.object_domain.snapshot_digest != new_scope.object_domain.snapshot_digest,
            (previous.object_domain.inclusion_rule_ref != new_scope.object_domain.inclusion_rule_ref
             or previous.object_domain.exclusion_rule_refs != new_scope.object_domain.exclusion_rule_refs),
            previous.semantic_domain.snapshot_digest != new_scope.semantic_domain.snapshot_digest,
            previous.semantic_domain.type_system_ref != new_scope.semantic_domain.type_system_ref,
            previous.evidence_domain.snapshot_digest != new_scope.evidence_domain.snapshot_digest,
            previous.evidence_domain.evaluated_at != new_scope.evidence_domain.evaluated_at,
            previous.observation_limit_ref != new_scope.observation_limit_ref
                or old_parameters["observation_limit"] != new_parameters["observation_limit"],
            previous.maximum_converged_boundary_ref != new_scope.maximum_converged_boundary_ref
                or old_parameters["maximum_converged_boundary"] != new_parameters["maximum_converged_boundary"],
            previous.resource_budget_ref != new_scope.resource_budget_ref
                or old_parameters["resource_budget"] != new_parameters["resource_budget"],
            previous.parameter_digests != new_scope.parameter_digests
                or (
                    previous.logic_layer_ref, previous.limiting_standard_ref,
                    previous.application_range_ref, previous.time_window_ref,
                    previous.rank_ref, previous.identity_lock_required,
                    previous.identity_target_refs,
                ) != (
                    new_scope.logic_layer_ref, new_scope.limiting_standard_ref,
                    new_scope.application_range_ref, new_scope.time_window_ref,
                    new_scope.rank_ref, new_scope.identity_lock_required,
                    new_scope.identity_target_refs,
                ),
            previous.related_claim_refs != new_scope.related_claim_refs,
            previous.relation_constraints != new_scope.relation_constraints,
            previous.scope_mode != new_scope.scope_mode,
            previous.temporary_local_contract != new_scope.temporary_local_contract,
        )

    def validate_against(self, previous: OpenDomainScopeSnapshot) -> tuple[str, ...]:
        if not isinstance(previous, OpenDomainScopeSnapshot) or previous.validate():
            return ("OPEN_DOMAIN_SCOPE_DELTA_INPUT_INVALID",)
        if self.validate():
            return ("OPEN_DOMAIN_SCOPE_DELTA_INPUT_INVALID",)
        if self.previous_scope_digest != previous.scope_digest:
            return ("OPEN_DOMAIN_SCOPE_DELTA_BASE_MISMATCH",)
        try:
            expected = ScopeExpansionDelta.between(previous, self.new_scope)
        except (TypeError, ValueError):
            return ("OPEN_DOMAIN_SCOPE_DELTA_NOT_REPRODUCIBLE",)
        if self != expected:
            return ("OPEN_DOMAIN_SCOPE_DELTA_NOT_REPRODUCIBLE",)
        return ()

    def to_locality_delta(self, previous: OpenDomainScopeSnapshot):
        """Adapt the verified three-axis delta to the existing proof-impact classifier."""
        from .locality import ScopeExpansionDelta as LocalityScopeExpansionDelta
        issues = self.validate_against(previous)
        if issues:
            raise ValueError("|".join(issues))
        changed_semantics = tuple(sorted(
            set(self.added_semantic_refs) | set(self.changed_semantic_refs)
            | set(self.removed_semantic_refs)
            | (set(previous.claim_refs) ^ set(self.new_scope.claim_refs))
        ))
        changed_assumptions = tuple(sorted(
            set(previous.assumptions) ^ set(self.new_scope.assumptions)
        ))
        changed_evidence = tuple(sorted(
            set(self.changed_evidence_refs) | set(self.removed_evidence_refs)
        ))
        changed_dependencies = set(changed_semantics)
        if self.relation_constraints_changed:
            changed_dependencies.update(
                item.constraint_ref for item in previous.relation_constraints
            )
            changed_dependencies.update(
                item.constraint_ref for item in self.new_scope.relation_constraints
            )
        if self.scope_mode_changed:
            changed_dependencies.add(
                "scope-mode:" + previous.scope_mode.value
                if isinstance(previous.scope_mode, OpenDomainScopeMode)
                else "scope-mode:invalid"
            )
            changed_dependencies.add(
                "scope-mode:" + self.new_scope.scope_mode.value
                if isinstance(self.new_scope.scope_mode, OpenDomainScopeMode)
                else "scope-mode:invalid"
            )
        if self.temporary_local_contract_changed:
            previous_contract = previous.temporary_local_contract
            next_contract = self.new_scope.temporary_local_contract
            if previous_contract is not None:
                changed_dependencies.add(previous_contract.contract_ref)
            if next_contract is not None:
                changed_dependencies.add(next_contract.contract_ref)
        return LocalityScopeExpansionDelta(
            new_scope=self.new_scope.to_local_scope(),
            added_object_refs=self.added_object_refs,
            changed_object_refs=self.changed_object_refs,
            removed_object_refs=self.removed_object_refs,
            changed_dependency_refs=tuple(sorted(changed_dependencies)),
            added_evidence_refs=self.added_evidence_refs,
            changed_evidence_refs=changed_evidence,
            revoked_evidence_refs=self.revoked_evidence_refs,
            changed_assumption_refs=changed_assumptions,
            rules_changed=self.rules_changed,
            semantic_version_changed=(
                self.semantic_version_changed or self.semantic_snapshot_changed
                or self.semantic_type_system_changed
            ),
        )
