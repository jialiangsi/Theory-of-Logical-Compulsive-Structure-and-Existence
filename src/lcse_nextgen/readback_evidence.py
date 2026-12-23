"""Independent resolution and validation of live readback evidence snapshots."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .evidence import EvidenceGraph
from .model import FourValue


def _aware(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("READBACK_EVIDENCE_TIMESTAMP_MUST_BE_AWARE")
    return parsed.astimezone(timezone.utc)


class EvidenceStoreReadbackResolver:
    """Rebuild a contract-local evidence graph from the tenant evidence store.

    A typed readback is accepted only when every declared postcondition has one
    unambiguous claim and its scoped evidence evaluates to TRUE. UNKNOWN and
    CONFLICT are rejected. The signed snapshot digest is recomputed from the
    immutable evidence store rather than trusted as a provider assertion.
    """

    def __init__(self, evidence_store: Any, *, max_observation_age_seconds: int = 300):
        if (
            not callable(getattr(evidence_store, "snapshot", None))
            or not callable(getattr(evidence_store, "snapshot_for_claims", None))
            or getattr(evidence_store, "verifier", None) is None
            or type(max_observation_age_seconds) is not int
            or not 1 <= max_observation_age_seconds <= 86400
        ):
            raise ValueError("READBACK_EVIDENCE_STORE_OR_FRESHNESS_INVALID")
        self.evidence_store = evidence_store
        self.max_observation_age_seconds = max_observation_age_seconds

    def verify(self, receipt: Any, contract: tuple[Any, ...], *, now: datetime) -> bool:
        if not isinstance(now, datetime) or now.tzinfo is None:
            return False
        if not isinstance(contract, tuple) or len(contract) != 7:
            return False
        try:
            _, target_ref, expected_version, _, scope_id, provider_ref, postcondition_refs = contract
            if (
                not isinstance(postcondition_refs, tuple) or not postcondition_refs
                or postcondition_refs != tuple(sorted(set(postcondition_refs)))
                or not all(isinstance(ref, str) and ref.strip() for ref in postcondition_refs)
                or receipt.provider_ref != provider_ref
                or not isinstance(receipt.observation_evidence_snapshot_digest, str)
                or len(receipt.observation_evidence_snapshot_digest) != 64
                or not isinstance(receipt.observed_state_hash, str)
                or len(receipt.observed_state_hash) != 64
            ):
                return False
            current = now.astimezone(timezone.utc)
            source = self.evidence_store.snapshot(now=now)
            if not isinstance(source.tenant_ref, str) or not source.tenant_ref.strip():
                return False
            matches: dict[str, list[Any]] = {ref: [] for ref in postcondition_refs}
            for claim in source.claims:
                if (
                    claim.scope_id == scope_id and claim.subject_ref == target_ref
                    and claim.predicate_ref in matches
                ):
                    matches[claim.predicate_ref].append(claim)
            if any(len(items) != 1 for items in matches.values()):
                return False
            claims_by_predicate = {ref: items[0] for ref, items in matches.items()}
            claim_ids = tuple(sorted(claim.claim_id for claim in claims_by_predicate.values()))
            scoped = self.evidence_store.snapshot_for_claims(
                claim_ids, scope_id, now=now,
            )
            if (
                scoped.snapshot_digest != receipt.observation_evidence_snapshot_digest
                or scoped.tenant_ref != source.tenant_ref
            ):
                return False
            graph = EvidenceGraph(
                scoped.claims, scoped.records,
                verification_receipts=scoped.verification_receipts,
                revocation_receipts=scoped.revocation_receipts,
                verifier=self.evidence_store.verifier,
                revocation_verifier=getattr(self.evidence_store, "revocation_verifier", None),
                source_snapshot_digest=scoped.snapshot_digest,
                source_tenant_ref=scoped.tenant_ref,
            )
            for predicate_ref, claim in claims_by_predicate.items():
                selected = tuple(record for record in scoped.records if record.claim_id == claim.claim_id)
                if not selected:
                    return False
                for record in selected:
                    payload = record.payload
                    if (
                        payload.get("claim_id") != claim.claim_id
                        or payload.get("subject_ref") != target_ref
                        or payload.get("predicate_ref") != predicate_ref
                        or payload.get("scope_id") != scope_id
                        or payload.get("target_structure_ref") != target_ref
                        or payload.get("observed_version") != expected_version
                        or payload.get("provider_ref") != provider_ref
                        or payload.get("observed_state_hash") != receipt.observed_state_hash
                    ):
                        return False
                    observed_at = _aware(record.observed_at)
                    if observed_at > current or (current - observed_at).total_seconds() > self.max_observation_age_seconds:
                        return False
                assessment = graph.assess(
                    claim.claim_id, scope_id, now=now, subject_ref=target_ref,
                )
                if assessment.value is not FourValue.TRUE:
                    return False
            return graph.source_snapshot_digest == receipt.observation_evidence_snapshot_digest
        except Exception:
            return False
