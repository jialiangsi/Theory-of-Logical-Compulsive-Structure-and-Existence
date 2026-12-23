"""Independent resolution and validation of live readback evidence snapshots."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any

from .eag_ps import digest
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

    def __init__(
        self, evidence_store: Any, *,
        expected_tenant_ref: str | Any | None = None,
        max_observation_age_seconds: int = 300,
    ):
        tenant_source = expected_tenant_ref
        if tenant_source is None:
            tenant_context = getattr(evidence_store, "tenant_context", None)
            tenant_ref = getattr(evidence_store, "tenant_ref", None)
            tenant_source = tenant_context if callable(tenant_context) else tenant_ref
        if (
            not callable(getattr(evidence_store, "snapshot", None))
            or not callable(getattr(evidence_store, "snapshot_for_claims", None))
            or getattr(evidence_store, "verifier", None) is None
            or not (callable(tenant_source) or (
                isinstance(tenant_source, str) and tenant_source.strip()
            ))
            or type(max_observation_age_seconds) is not int
            or not 1 <= max_observation_age_seconds <= 86400
        ):
            raise ValueError("READBACK_EVIDENCE_STORE_OR_TENANT_OR_FRESHNESS_INVALID")
        self.evidence_store = evidence_store
        self.expected_tenant_ref = tenant_source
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
            receipt_time = _aware(receipt.observed_at)
            if receipt_time > current or (current - receipt_time).total_seconds() > self.max_observation_age_seconds:
                return False
            integrity_check = getattr(self.evidence_store, "verify_integrity", None)
            if callable(integrity_check) and not integrity_check():
                return False
            source = self.evidence_store.snapshot(now=now)
            expected_tenant_ref = (
                self.expected_tenant_ref()
                if callable(self.expected_tenant_ref) else self.expected_tenant_ref
            )
            if (
                not isinstance(source.tenant_ref, str) or not source.tenant_ref.strip()
                or source.tenant_ref != expected_tenant_ref
            ):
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
            selected_claims = tuple(sorted(
                claims_by_predicate.values(), key=lambda item: item.claim_id,
            ))
            selected_claim_ids = {claim.claim_id for claim in selected_claims}
            selected_records = []
            for record in source.records:
                if record.claim_id not in selected_claim_ids or record.scope_id != scope_id:
                    continue
                payload = record.payload
                claim = next(
                    item for item in selected_claims if item.claim_id == record.claim_id
                )
                if (
                    payload.get("claim_id") != claim.claim_id
                    or payload.get("subject_ref") != target_ref
                    or payload.get("predicate_ref") != claim.predicate_ref
                    or payload.get("scope_id") != scope_id
                    or payload.get("target_structure_ref") != target_ref
                    or payload.get("observed_version") != expected_version
                    or payload.get("provider_ref") != provider_ref
                    or payload.get("observed_state_hash") != receipt.observed_state_hash
                ):
                    continue
                observed_at = _aware(record.observed_at)
                if (
                    observed_at > receipt_time
                    or (receipt_time - observed_at).total_seconds() > self.max_observation_age_seconds
                ):
                    continue
                selected_records.append(record)
            selected_records = tuple(sorted(selected_records, key=lambda item: item.evidence_id))
            if not selected_records:
                return False
            evidence_ids = {record.evidence_id for record in selected_records}
            selected_receipts = tuple(sorted(
                (item for item in source.verification_receipts if item.evidence_id in evidence_ids),
                key=lambda item: item.evidence_id,
            ))
            if len(selected_receipts) != len(selected_records):
                return False
            selected_revocations = tuple(sorted(
                (item for item in source.revocation_receipts if item.evidence_id in evidence_ids),
                key=lambda item: item.evidence_id,
            ))
            snapshot_body = {
                "claims": [asdict(item) for item in selected_claims],
                "records": [asdict(item) for item in selected_records],
                "verification_receipts": [asdict(item) for item in selected_receipts],
            }
            if selected_revocations:
                snapshot_body["revocation_receipts"] = [
                    asdict(item) for item in selected_revocations
                ]
            if source.tenant_ref:
                snapshot_body["tenant_ref"] = source.tenant_ref
            snapshot_digest = digest(snapshot_body)
            if snapshot_digest != receipt.observation_evidence_snapshot_digest:
                return False
            graph = EvidenceGraph(
                selected_claims, selected_records,
                verification_receipts=selected_receipts,
                revocation_receipts=selected_revocations,
                verifier=self.evidence_store.verifier,
                revocation_verifier=getattr(self.evidence_store, "revocation_verifier", None),
                source_snapshot_digest=snapshot_digest,
                source_tenant_ref=source.tenant_ref,
            )
            for claim in selected_claims:
                assessment = graph.assess(
                    claim.claim_id, scope_id, now=now, subject_ref=target_ref,
                )
                if assessment.value is not FourValue.TRUE:
                    return False
            return graph.source_snapshot_digest == receipt.observation_evidence_snapshot_digest
        except Exception:
            return False
