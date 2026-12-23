"""Independent resolution and semantic verification of live readback evidence."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict
from datetime import datetime, timezone
from math import isfinite
from typing import Any

from .eag_ps import digest
from .evidence import EvidenceGraph
from .model import FourValue


def _aware(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("READBACK_EVIDENCE_TIMESTAMP_MUST_BE_AWARE")
    return parsed.astimezone(timezone.utc)


def _valid_hash(value: Any) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


def _read_path(root: Any, path: tuple[str, ...]) -> Any:
    current = root
    for part in path:
        if not isinstance(current, Mapping) or part not in current:
            raise ValueError("READBACK_OBSERVED_ATTRIBUTE_PATH_MISSING")
        current = current[part]
    return current


def _satisfies(actual: Any, expected: Any, operator: str) -> bool:
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, float) and not isfinite(actual):
        return False
    if isinstance(expected, float) and not isfinite(expected):
        return False
    if operator == "EQ":
        return actual == expected
    if operator == "NE":
        return actual != expected
    if isinstance(actual, bool) or not isinstance(actual, (int, float, str)):
        return False
    try:
        if operator == "LT":
            return actual < expected
        if operator == "LE":
            return actual <= expected
        if operator == "GT":
            return actual > expected
        if operator == "GE":
            return actual >= expected
    except TypeError:
        return False
    return False


class EvidenceStoreReadbackResolver:
    """Rebuild and independently evaluate contract-local live observation evidence.

    The receipt digest is recomputed from the exact fresh evidence subset for the
    observed target/version/provider/state. Each typed postcondition witness is
    digest-checked and evaluated against observed attributes. The signed evidence
    graph must agree in four-valued logic: TRUE for a satisfied condition and
    FALSE for a failed condition. UNKNOWN and CONFLICT never authorize a commit.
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
        if not isinstance(contract, tuple) or len(contract) != 8:
            return False
        try:
            (
                _, target_ref, expected_version, _, scope_id, provider_ref,
                postcondition_refs, postcondition_specs,
            ) = contract
            if (
                not isinstance(postcondition_refs, tuple) or not postcondition_refs
                or postcondition_refs != tuple(sorted(set(postcondition_refs)))
                or not all(isinstance(ref, str) and ref.strip() for ref in postcondition_refs)
                or not isinstance(postcondition_specs, tuple)
                or len(postcondition_specs) != len(postcondition_refs)
                or receipt.provider_ref != provider_ref
                or receipt.outcome not in {"MATCH", "MISMATCH"}
                or not _valid_hash(receipt.observation_evidence_snapshot_digest)
                or not _valid_hash(receipt.observed_state_hash)
            ):
                return False

            specs_by_ref: dict[str, Mapping[str, Any]] = {}
            required_spec_keys = {
                "condition_ref", "output_structure_ref", "scope_id", "attribute_path",
                "expected_value", "output_digest", "evidence_refs", "rule_snapshot_ref",
                "rule_snapshot_digest", "checker_ref", "checker_version",
                "comparison_operator", "witness_digest",
            }
            for raw_spec in postcondition_specs:
                if not isinstance(raw_spec, Mapping) or set(raw_spec) != required_spec_keys:
                    return False
                spec = dict(raw_spec)
                condition_ref = spec["condition_ref"]
                attribute_path = spec["attribute_path"]
                evidence_refs = spec["evidence_refs"]
                operator = spec["comparison_operator"]
                expected = spec["expected_value"]
                if (
                    not isinstance(condition_ref, str) or condition_ref not in postcondition_refs
                    or condition_ref in specs_by_ref
                    or spec["output_structure_ref"] != target_ref
                    or spec["scope_id"] != scope_id
                    or not isinstance(attribute_path, (list, tuple)) or not attribute_path
                    or not all(isinstance(part, str) and part.strip() for part in attribute_path)
                    or not isinstance(evidence_refs, (list, tuple))
                    or not all(isinstance(ref, str) and ref.strip() for ref in evidence_refs)
                    or operator not in {"EQ", "NE", "LT", "LE", "GT", "GE"}
                    or not (expected is None or isinstance(expected, (str, bool, int, float)))
                    or not _valid_hash(spec["output_digest"])
                    or not _valid_hash(spec["rule_snapshot_digest"])
                    or not _valid_hash(spec["witness_digest"])
                    or not all(isinstance(spec[key], str) and spec[key].strip() for key in (
                        "rule_snapshot_ref", "checker_ref", "checker_version",
                    ))
                ):
                    return False
                body = dict(spec)
                witness_digest = body.pop("witness_digest")
                if operator == "EQ":
                    body.pop("comparison_operator", None)
                if digest(body) != witness_digest:
                    return False
                specs_by_ref[condition_ref] = spec
            if tuple(sorted(specs_by_ref)) != postcondition_refs:
                return False

            current = now.astimezone(timezone.utc)
            receipt_time = _aware(receipt.observed_at)
            if (
                receipt_time > current
                or (current - receipt_time).total_seconds() > self.max_observation_age_seconds
            ):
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
                claim = next(item for item in selected_claims if item.claim_id == record.claim_id)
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
            predicate_results: dict[str, bool] = {}
            for predicate_ref, claim in claims_by_predicate.items():
                spec = specs_by_ref[predicate_ref]
                selected = tuple(record for record in selected_records if record.claim_id == claim.claim_id)
                if not selected:
                    return False
                outcomes = []
                for record in selected:
                    attributes = record.payload.get("observed_attributes")
                    if not isinstance(attributes, Mapping) or digest(attributes) != receipt.observed_state_hash:
                        return False
                    actual = _read_path(attributes, tuple(spec["attribute_path"]))
                    outcomes.append(_satisfies(actual, spec["expected_value"], spec["comparison_operator"]))
                if not outcomes or len(set(outcomes)) != 1:
                    return False
                satisfied = outcomes[0]
                assessment = graph.assess(
                    claim.claim_id, scope_id, now=now, subject_ref=target_ref,
                )
                if satisfied and assessment.value is not FourValue.TRUE:
                    return False
                if not satisfied and assessment.value is not FourValue.FALSE:
                    return False
                predicate_results[predicate_ref] = satisfied
            if receipt.outcome == "MATCH":
                return all(predicate_results.values())
            return any(not value for value in predicate_results.values())
        except Exception:
            return False
