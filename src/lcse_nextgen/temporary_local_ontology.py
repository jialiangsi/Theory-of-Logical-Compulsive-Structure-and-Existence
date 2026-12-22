"""Falsifiability monitoring for temporary local ontology scopes.

A temporary local ontology is a bounded, expiring hypothesis. This module checks
whether new observations exceed its object/semantic boundary or activate one of
its declared falsification predicates. It never upgrades a local hypothesis to a
global closure claim.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from .evidence import EvidenceGraph
from .model import FourValue
from .open_domain_scope import OpenDomainScopeMode, OpenDomainScopeSnapshot
from .eag_ps import digest


@dataclass(frozen=True)
class TemporaryLocalOntologyAssessment:
    scope_digest: str
    evidence_snapshot_digest: str
    evaluated_at: str
    triggered_condition_refs: tuple[str, ...]
    undetermined_condition_refs: tuple[str, ...]
    outside_object_refs: tuple[str, ...]
    outside_semantic_refs: tuple[str, ...]
    unbound_claim_refs: tuple[str, ...]
    unbound_evidence_refs: tuple[str, ...]
    decision: str
    assessment_digest: str

    def digest_body(self) -> dict[str, Any]:
        return {
            "scope_digest": self.scope_digest,
            "evidence_snapshot_digest": self.evidence_snapshot_digest,
            "evaluated_at": self.evaluated_at,
            "triggered_condition_refs": self.triggered_condition_refs,
            "undetermined_condition_refs": self.undetermined_condition_refs,
            "outside_object_refs": self.outside_object_refs,
            "outside_semantic_refs": self.outside_semantic_refs,
            "unbound_claim_refs": self.unbound_claim_refs,
            "unbound_evidence_refs": self.unbound_evidence_refs,
            "decision": self.decision,
        }

    def validate(self) -> tuple[str, ...]:
        issues = []
        for name in ("scope_digest", "evidence_snapshot_digest", "assessment_digest"):
            value = getattr(self, name)
            if (
                not isinstance(value, str) or len(value) != 64
                or any(char not in "0123456789abcdef" for char in value)
            ):
                issues.append("TEMPORARY_LOCAL_ASSESSMENT_" + name.upper() + "_INVALID")
        try:
            parsed = datetime.fromisoformat(self.evaluated_at.replace("Z", "+00:00"))
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            issues.append("TEMPORARY_LOCAL_ASSESSMENT_TIME_INVALID")
        for values in (
            self.triggered_condition_refs, self.undetermined_condition_refs,
            self.outside_object_refs, self.outside_semantic_refs, self.unbound_claim_refs,
            self.unbound_evidence_refs,
        ):
            if (
                not isinstance(values, tuple) or values != tuple(sorted(set(values)))
                or any(not isinstance(value, str) or not value for value in values)
            ):
                issues.append("TEMPORARY_LOCAL_ASSESSMENT_REFERENCE_SET_INVALID")
        expected = (
            "REOPEN_REQUIRED" if (
                self.triggered_condition_refs or self.outside_object_refs
                or self.outside_semantic_refs or self.unbound_claim_refs
                or self.unbound_evidence_refs
            ) else "UNDETERMINED" if self.undetermined_condition_refs
            else "STABLE_WITHIN_LOCAL_SCOPE"
        )
        if self.decision != expected:
            issues.append("TEMPORARY_LOCAL_ASSESSMENT_DECISION_MISMATCH")
        if self.assessment_digest != digest(self.digest_body()):
            issues.append("TEMPORARY_LOCAL_ASSESSMENT_DIGEST_MISMATCH")
        return tuple(sorted(set(issues)))


def assess_temporary_local_ontology(
    scope: OpenDomainScopeSnapshot, evidence_snapshot: Any, *,
    evidence_verifier: Any, revocation_verifier: Any = None,
    now: datetime,
) -> TemporaryLocalOntologyAssessment:
    """Return REOPEN_REQUIRED, UNDETERMINED or STABLE_WITHIN_LOCAL_SCOPE.

    A declared falsification predicate is considered activated by TRUE or CONFLICT.
    UNKNOWN remains unresolved; it is never treated as FALSE. A claim outside the
    scope's anchored claim set, object domain or semantic domain requires reduction.
    """
    if (
        not isinstance(scope, OpenDomainScopeSnapshot) or scope.validate()
        or scope.scope_mode is not OpenDomainScopeMode.TEMPORARY_LOCAL
        or scope.temporary_local_contract is None
        or not isinstance(now, datetime) or now.tzinfo is None
    ):
        raise ValueError("TEMPORARY_LOCAL_ASSESSMENT_SCOPE_INVALID")
    required_snapshot_fields = (
        "claims", "records", "verification_receipts", "revocation_receipts",
        "snapshot_digest", "tenant_ref",
    )
    if any(not hasattr(evidence_snapshot, field) for field in required_snapshot_fields):
        raise ValueError("TEMPORARY_LOCAL_ASSESSMENT_EVIDENCE_SNAPSHOT_INVALID")
    if evidence_snapshot.tenant_ref != scope.tenant_ref:
        raise ValueError("TEMPORARY_LOCAL_ASSESSMENT_TENANT_MISMATCH")
    graph = EvidenceGraph(
        tuple(evidence_snapshot.claims), tuple(evidence_snapshot.records),
        verification_receipts=tuple(evidence_snapshot.verification_receipts),
        revocation_receipts=tuple(evidence_snapshot.revocation_receipts),
        verifier=evidence_verifier, revocation_verifier=revocation_verifier,
        source_snapshot_digest=evidence_snapshot.snapshot_digest,
        source_tenant_ref=evidence_snapshot.tenant_ref,
    )
    contract = scope.temporary_local_contract
    try:
        contract_expiry = datetime.fromisoformat(contract.expires_at.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        raise ValueError("TEMPORARY_LOCAL_CONTRACT_EXPIRY_INVALID") from None
    if contract_expiry <= now:
        raise ValueError("TEMPORARY_LOCAL_CONTRACT_EXPIRED")
    evidence_entries = {entry.evidence_ref: entry for entry in scope.evidence_domain.entries}
    for evidence_ref in contract.objective_limit_evidence_refs:
        entry = evidence_entries.get(evidence_ref)
        record = graph.records.get(evidence_ref)
        if (
            entry is None or record is None
            or entry.status != "ACTIVE"
            or entry.payload_digest != record.payload_digest
            or entry.source_family_ref != record.source_family
            or entry.claim_ref != record.claim_id
            or entry.scope_ref != record.scope_id
            or record.scope_id != scope.scope_id
            or not graph.verify_record(evidence_ref, scope.scope_id, now=now)
        ):
            raise ValueError("TEMPORARY_LOCAL_OBJECTIVE_LIMIT_EVIDENCE_NOT_VERIFIED")
    for evidence_ref, entry in evidence_entries.items():
        if entry.status == "ACTIVE":
            record = graph.records.get(evidence_ref)
            if (
                record is None or entry.payload_digest != record.payload_digest
                or entry.source_family_ref != record.source_family
                or entry.claim_ref != record.claim_id or entry.scope_ref != record.scope_id
                or not graph.verify_record(evidence_ref, scope.scope_id, now=now)
            ):
                raise ValueError("TEMPORARY_LOCAL_ACTIVE_EVIDENCE_NOT_VERIFIED")
    object_refs = {entry.object_ref for entry in scope.object_domain.entries}
    semantic_refs = {binding.semantic_ref for binding in scope.semantic_domain.bindings}
    scoped_claims = tuple(
        claim for claim in graph.claims.values() if claim.scope_id == scope.scope_id
    )
    known_claim_refs = set(scope.claim_refs)
    unbound_claim_refs = {
        claim.claim_id for claim in scoped_claims if claim.claim_id not in known_claim_refs
    }
    domain_evidence_refs = set(evidence_entries)
    unbound_evidence_refs = {
        record.evidence_id for record in graph.records.values()
        if record.scope_id == scope.scope_id and record.evidence_id not in domain_evidence_refs
    }
    outside_object_refs = {
        claim.subject_ref for claim in scoped_claims if claim.subject_ref not in object_refs
    }
    outside_semantic_refs = {
        claim.predicate_ref for claim in scoped_claims if claim.predicate_ref not in semantic_refs
    }
    triggered = set()
    undetermined = set()
    for condition_ref in contract.falsifiable_condition_refs:
        condition_claims = tuple(
            claim for claim in scoped_claims if claim.predicate_ref == condition_ref
        )
        if not condition_claims:
            undetermined.add(condition_ref)
            continue
        values = []
        for claim in condition_claims:
            assessment = graph.assess(claim.claim_id, scope.scope_id, now=now)
            values.append(assessment.value)
        if any(value in {FourValue.TRUE, FourValue.CONFLICT} for value in values):
            triggered.add(condition_ref)
        elif any(value is FourValue.UNKNOWN for value in values):
            undetermined.add(condition_ref)

    decision = (
        "REOPEN_REQUIRED" if (
            triggered or outside_object_refs or outside_semantic_refs
            or unbound_claim_refs or unbound_evidence_refs
        ) else "UNDETERMINED" if undetermined else "STABLE_WITHIN_LOCAL_SCOPE"
    )
    provisional = TemporaryLocalOntologyAssessment(
        scope.scope_digest, evidence_snapshot.snapshot_digest,
        now.astimezone(timezone.utc).isoformat(),
        tuple(sorted(triggered)), tuple(sorted(undetermined)),
        tuple(sorted(outside_object_refs)), tuple(sorted(outside_semantic_refs)),
        tuple(sorted(unbound_claim_refs)), tuple(sorted(unbound_evidence_refs)), decision, "",
    )
    return TemporaryLocalOntologyAssessment(
        **{**provisional.__dict__, "assessment_digest": digest(provisional.digest_body())}
    )
