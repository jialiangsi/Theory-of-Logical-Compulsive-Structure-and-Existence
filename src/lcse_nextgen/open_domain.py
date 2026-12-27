"""Open-domain candidate admission orchestration.

The pipeline only generates, verifies, records and admits scoped candidates.
It deliberately has no execution capability.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields, is_dataclass, replace
from enum import Enum
from datetime import datetime, timezone
from collections.abc import Mapping
from typing import Any, Protocol

from .candidates import CandidateFormalReceipt, CandidateRecord, CandidateState
from .evidence import (
    ClaimRecord, EvidenceAssessment, EvidenceRecord, EvidenceRevocationReceipt,
    EvidenceVerification, EvidenceVerificationReceipt,
)
from .evidence_store import EvidenceStoreSnapshot
from .model import CheckStatus, FourValue, SemanticCandidate
from .open_domain_scope import (
    EvidenceDomainEntry, EvidenceDomainSnapshot, ObjectDomainEntry, ObjectDomainSnapshot,
    OpenDomainScopeSnapshot, OpenDomainScopeMode, TemporaryLocalOntologyContract,
    SemanticBinding, SemanticDomainSnapshot,
    ScopeExpansionDelta as OpenDomainScopeExpansionDelta,
)
from .locality import LocalProofRecord, LocalScope, ProofKind
from .proof_revalidation import (
    ProofRevalidationOutcome, ProofRevalidationPlan, ProofRevalidationStatus,
    build_proof_revalidation_plan,
)
from .proof_certificate_v2 import (
    ProofCertificateV2, build_p_id_identity_certificate_v2,
)
from .ps_identity import (
    PIdIdentityProofNodeVerifier, PSIdentityReductionService,
    PSIdentityTargetContractRenewalRequest,
)
from .ps_identity_sources import PSIdentityTargetContractApprovalRequestV1
from .eag_ps import digest
from .relation_constraints import RelationGraphSnapshot, evaluate_relation_constraints
from .store_ports import (
    CandidateStorePort, EvidenceStorePort, LocalScopeStorePort, OpenDomainRunStorePort,
)


@dataclass(frozen=True)
class OpenDomainRequest:
    request_id: str
    claim: ClaimRecord
    scope_id: str
    prompt: str
    max_candidates: int = 8
    scope_snapshot_ref: str = ""


@dataclass(frozen=True)
class EvidenceBundle:
    record: EvidenceRecord
    receipt: EvidenceVerificationReceipt


@dataclass(frozen=True)
class OpenDomainCandidateResult:
    candidate_id: str
    state: CandidateState
    version: int
    admissible: bool
    evidence_value: str
    evidence_snapshot_digest: str
    assessment_digest: str
    errors: tuple[str, ...] = ()
    reason: str = ""

    @property
    def presentation_status(self) -> str:
        if self.admissible:
            return "ADMISSIBLE"
        error_codes = tuple(item.upper() for item in self.errors)
        if self.state is CandidateState.EVIDENCE_CONFLICT or self.evidence_value == "CONFLICT":
            return "CONFLICT"
        if any(
            "OUT_OF_SCOPE" in item
            or ("SCOPE" in item and "MISMATCH" in item)
            for item in error_codes
        ):
            return "OUT_OF_SCOPE"
        if any("RESOURCE_LIMIT" in item or "BUDGET_EXCEEDED" in item for item in error_codes):
            return "RESOURCE_LIMIT"
        if self.reason == "FORMAL_CHECK_FAILED" or any(
            "INVALID" in item or "UNTRUSTED" in item
            or item.startswith("CANDIDATE_")
            for item in error_codes
        ):
            return "INVALID"
        if self.reason == "EVIDENCE_REFUTES_CANDIDATE" or self.evidence_value == "FALSE":
            return "FALSE"
        if self.state is CandidateState.UNRESOLVED or self.evidence_value == "UNKNOWN":
            return "UNKNOWN"
        if self.state is CandidateState.REJECTED:
            return "INVALID"
        return "UNKNOWN"


@dataclass(frozen=True)
class PIdIdentityProofBinding:
    """Public, content-addressed summary of a verified participant identity lock."""

    target_structure_ref: str
    proof_ref: str
    receipt_ref: str
    certificate_ref: str
    certificate_digest: str
    identity_contract_ref: str
    scope_digest: str
    checker_version: str
    compositional_proof_ref: str = ""
    compositional_certificate_ref: str = ""
    compositional_certificate_digest: str = ""

    def validate(self) -> tuple[str, ...]:
        issues = []
        required = (
            self.target_structure_ref, self.identity_contract_ref,
            self.checker_version,
        )
        if any(not isinstance(value, str) or not value.strip() for value in required):
            issues.append("OPEN_DOMAIN_P_ID_BINDING_REQUIRED_FIELD_INVALID")
        if (
            not isinstance(self.proof_ref, str)
            or not self.proof_ref.startswith("proof:p-id:")
            or len(self.proof_ref) <= len("proof:p-id:")
        ):
            issues.append("OPEN_DOMAIN_P_ID_BINDING_PROOF_REF_INVALID")
        suffix = self.proof_ref[len("proof:p-id:"):] if isinstance(self.proof_ref, str) else ""
        if (
            not isinstance(self.receipt_ref, str)
            or self.receipt_ref != "p-id-receipt-sha256:" + suffix
        ):
            issues.append("OPEN_DOMAIN_P_ID_BINDING_RECEIPT_REF_INVALID")
        if (
            not isinstance(self.certificate_digest, str)
            or len(self.certificate_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in self.certificate_digest)
        ):
            issues.append("OPEN_DOMAIN_P_ID_BINDING_CERTIFICATE_DIGEST_INVALID")
        if (
            not isinstance(self.certificate_ref, str)
            or not isinstance(self.certificate_digest, str)
            or self.certificate_ref != "ps-certificate-sha256:" + self.certificate_digest
        ):
            issues.append("OPEN_DOMAIN_P_ID_BINDING_CERTIFICATE_REF_INVALID")
        if (
            not isinstance(self.scope_digest, str) or len(self.scope_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in self.scope_digest)
        ):
            issues.append("OPEN_DOMAIN_P_ID_BINDING_SCOPE_DIGEST_INVALID")
        composition = (
            self.compositional_proof_ref,
            self.compositional_certificate_ref,
            self.compositional_certificate_digest,
        )
        if any(not isinstance(value, str) for value in composition):
            issues.append("OPEN_DOMAIN_P_ID_COMPOSITIONAL_BINDING_TYPE_INVALID")
        if any(composition) and not all(composition):
            issues.append("OPEN_DOMAIN_P_ID_COMPOSITIONAL_BINDING_INCOMPLETE")
        if all(isinstance(value, str) and value for value in composition):
            expected_composed_proof_ref = "proof:p-id-composed:" + digest({
                "identity_proof_ref": self.proof_ref,
                "receipt_ref": self.receipt_ref,
                "scope_digest": self.scope_digest,
                "certificate_digest": self.certificate_digest,
            })
            if self.compositional_proof_ref != expected_composed_proof_ref:
                issues.append("OPEN_DOMAIN_P_ID_COMPOSITIONAL_PROOF_REF_INVALID")
            if (
                len(self.compositional_certificate_digest) != 64
                or any(ch not in "0123456789abcdef"
                       for ch in self.compositional_certificate_digest)
            ):
                issues.append("OPEN_DOMAIN_P_ID_COMPOSITIONAL_CERTIFICATE_DIGEST_INVALID")
            if self.compositional_certificate_ref != (
                "proof-certificate-sha256:" + self.compositional_certificate_digest
            ):
                issues.append("OPEN_DOMAIN_P_ID_COMPOSITIONAL_CERTIFICATE_REF_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class OpenDomainRunResult:
    request_id: str
    claim_id: str
    scope_id: str
    candidates: tuple[OpenDomainCandidateResult, ...]
    completed_at: str
    evidence_snapshot_digest: str = ""
    input_scope_digest: str = ""
    result_scope_digest: str = ""
    scope_expansion_delta: OpenDomainScopeExpansionDelta | None = None
    proof_revalidation_plan: ProofRevalidationPlan | None = None
    overall_status: str = "COMPLETED"
    relation_value: str = "NOT_REQUIRED"
    relation_graph_digest: str = ""
    relation_evaluation_digest: str = ""
    local_ontology_assessment_digest: str = ""
    local_ontology_assessment_decision: str = "NOT_REQUIRED"
    local_ontology_triggered_condition_refs: tuple[str, ...] = ()
    local_ontology_undetermined_condition_refs: tuple[str, ...] = ()
    local_ontology_outside_object_refs: tuple[str, ...] = ()
    local_ontology_outside_semantic_refs: tuple[str, ...] = ()
    local_ontology_unbound_claim_refs: tuple[str, ...] = ()
    local_ontology_unbound_evidence_refs: tuple[str, ...] = ()
    scope_reduction_required: bool = False
    proposed_scope_digest: str = ""
    identity_lock_status: str = "NOT_REQUIRED"
    identity_bindings: tuple[PIdIdentityProofBinding, ...] = ()
    identity_revalidation_required: bool = False
    identity_revalidation_target_refs: tuple[str, ...] = ()
    identity_revalidation_scope_digests: tuple[tuple[str, str], ...] = ()
    identity_revalidation_scope_evidence_digest: str = ""
    identity_revalidation_source_evidence_snapshot_digest: str = ""
    identity_issues: tuple[str, ...] = ()
    identity_ps_status: str = ""
    identity_checker_status: str = ""
    identity_contract_renewal_requests: tuple[PSIdentityTargetContractRenewalRequest, ...] = ()
    identity_renewal_request_ref: str = ""
    identity_renewal_request_digest: str = ""
    identity_renewal_request: PSIdentityTargetContractApprovalRequestV1 | None = None
    # Derived by the authenticated application boundary from the verified scope and run result.
    application_closure: Any | None = None


def _to_jsonable(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("OPEN_DOMAIN_JOURNAL_DATETIME_MUST_BE_AWARE")
        return value.isoformat()
    if is_dataclass(value):
        return {item.name: _to_jsonable(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("OPEN_DOMAIN_JOURNAL_MAPPING_KEY_INVALID")
        return {key: _to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_to_jsonable(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError("OPEN_DOMAIN_JOURNAL_VALUE_NOT_JSON_SERIALIZABLE")


def _candidate_from_payload(payload: dict) -> SemanticCandidate:
    values = dict(payload)
    values["source_refs"] = tuple(values.get("source_refs", ()))
    return SemanticCandidate(**values)


def _local_proof_from_payload(payload: dict) -> LocalProofRecord:
    if not isinstance(payload, dict):
        raise ValueError("OPEN_DOMAIN_JOURNAL_IDENTITY_PROOF_PAYLOAD_INVALID")
    values = dict(payload)
    scope_values = values.get("scope")
    if not isinstance(scope_values, dict):
        raise ValueError("OPEN_DOMAIN_JOURNAL_IDENTITY_PROOF_SCOPE_INVALID")
    scope_values = dict(scope_values)
    for key in ("assumptions", "related_claim_refs"):
        scope_values[key] = tuple(scope_values.get(key, ()))
    values["scope"] = LocalScope(**scope_values)
    values["proof_kind"] = ProofKind(values["proof_kind"])
    for key in ("dependency_refs", "evidence_refs", "assumption_refs"):
        values[key] = tuple(values.get(key, ()))
    proof = LocalProofRecord(**values)
    if proof.validate():
        raise ValueError("OPEN_DOMAIN_JOURNAL_IDENTITY_PROOF_INVALID")
    return proof


def _evidence_record_from_payload(payload: dict) -> EvidenceRecord:
    values = dict(payload)
    values["verification"] = EvidenceVerification(values["verification"])
    values["provenance_refs"] = tuple(values.get("provenance_refs", ()))
    return EvidenceRecord(**values)


def _evidence_receipt_from_payload(payload: dict) -> EvidenceVerificationReceipt:
    values = dict(payload)
    values["provenance_refs"] = tuple(values.get("provenance_refs", ()))
    return EvidenceVerificationReceipt(**values)


def _evidence_snapshot_to_payload(snapshot: EvidenceStoreSnapshot) -> dict:
    if not isinstance(snapshot, EvidenceStoreSnapshot):
        raise ValueError("OPEN_DOMAIN_IDENTITY_EVIDENCE_SNAPSHOT_INVALID")
    return _to_jsonable(snapshot)


def _evidence_snapshot_from_payload(payload: Mapping[str, Any]) -> EvidenceStoreSnapshot:
    if not isinstance(payload, Mapping):
        raise ValueError("OPEN_DOMAIN_IDENTITY_EVIDENCE_SNAPSHOT_PAYLOAD_INVALID")
    try:
        claims = tuple(ClaimRecord(**item) for item in payload["claims"])
        records = tuple(_evidence_record_from_payload(item) for item in payload["records"])
        receipts = tuple(
            _evidence_receipt_from_payload(item)
            for item in payload.get("receipts", payload.get("verification_receipts", ()))
        )
        revocations = tuple(
            EvidenceRevocationReceipt(**item)
            for item in payload.get("revocation_receipts", ())
        )
        snapshot = EvidenceStoreSnapshot(
            claims,
            records,
            receipts,
            payload["snapshot_digest"],
            payload["created_at"],
            payload.get("tenant_ref", ""),
            revocations,
        )
    except (KeyError, TypeError, ValueError):
        raise ValueError("OPEN_DOMAIN_IDENTITY_EVIDENCE_SNAPSHOT_PAYLOAD_INVALID") from None
    body = {
        "claims": [asdict(item) for item in snapshot.claims],
        "records": [asdict(item) for item in snapshot.records],
        "verification_receipts": [asdict(item) for item in snapshot.verification_receipts],
    }
    if snapshot.revocation_receipts:
        body["revocation_receipts"] = [
            asdict(item) for item in snapshot.revocation_receipts
        ]
    if snapshot.tenant_ref:
        body["tenant_ref"] = snapshot.tenant_ref
    if digest(body) != snapshot.snapshot_digest:
        raise ValueError("OPEN_DOMAIN_IDENTITY_EVIDENCE_SNAPSHOT_DIGEST_MISMATCH")
    return snapshot


def _prepared_to_payload(prepared) -> list[dict]:
    return [
        {
            "candidate": _to_jsonable(candidate),
            "final_candidate": _to_jsonable(final_candidate),
            "evidence_ids": list(evidence_ids),
            "errors": list(errors),
            "bundles": [
                {"record": _to_jsonable(bundle.record), "receipt": _to_jsonable(bundle.receipt)}
                for bundle in bundles
            ],
        }
        for candidate, final_candidate, evidence_ids, errors, bundles in prepared
    ]


def _prepared_from_payload(payload: list[dict]):
    prepared = []
    for item in payload:
        bundles = tuple(
            EvidenceBundle(
                _evidence_record_from_payload(bundle["record"]),
                _evidence_receipt_from_payload(bundle["receipt"]),
            )
            for bundle in item.get("bundles", ())
        )
        prepared.append((
            _candidate_from_payload(item["candidate"]),
            _candidate_from_payload(item["final_candidate"]),
            tuple(item.get("evidence_ids", ())),
            tuple(item.get("errors", ())),
            bundles,
        ))
    return prepared


def _run_result_to_payload(result: OpenDomainRunResult) -> dict:
    return {
        "request_id": result.request_id,
        "claim_id": result.claim_id,
        "scope_id": result.scope_id,
        "candidates": [
            {
                "candidate_id": item.candidate_id,
                "state": item.state.value,
                "version": item.version,
                "admissible": item.admissible,
                "evidence_value": item.evidence_value,
                "evidence_snapshot_digest": item.evidence_snapshot_digest,
                "assessment_digest": item.assessment_digest,
                "errors": list(item.errors),
                "reason": item.reason,
                "presentation_status": item.presentation_status,
            }
            for item in result.candidates
        ],
        "completed_at": result.completed_at,
        "evidence_snapshot_digest": result.evidence_snapshot_digest,
        "input_scope_digest": result.input_scope_digest,
        "result_scope_digest": result.result_scope_digest,
        "overall_status": result.overall_status,
        "relation_value": result.relation_value,
        "relation_graph_digest": result.relation_graph_digest,
        "relation_evaluation_digest": result.relation_evaluation_digest,
        "local_ontology_assessment_digest": result.local_ontology_assessment_digest,
        "local_ontology_assessment_decision": result.local_ontology_assessment_decision,
        "local_ontology_triggered_condition_refs": list(result.local_ontology_triggered_condition_refs),
        "local_ontology_undetermined_condition_refs": list(result.local_ontology_undetermined_condition_refs),
        "local_ontology_outside_object_refs": list(result.local_ontology_outside_object_refs),
        "local_ontology_outside_semantic_refs": list(result.local_ontology_outside_semantic_refs),
        "local_ontology_unbound_claim_refs": list(result.local_ontology_unbound_claim_refs),
        "local_ontology_unbound_evidence_refs": list(result.local_ontology_unbound_evidence_refs),
        "scope_reduction_required": result.scope_reduction_required,
        "proposed_scope_digest": result.proposed_scope_digest,
        "identity_lock_status": result.identity_lock_status,
        "identity_issues": list(result.identity_issues),
        "identity_ps_status": result.identity_ps_status,
        "identity_checker_status": result.identity_checker_status,
        "identity_renewal_request_ref": result.identity_renewal_request_ref,
        "identity_renewal_request_digest": result.identity_renewal_request_digest,
        "identity_renewal_request": (
            result.identity_renewal_request.to_payload()
            if result.identity_renewal_request is not None else None
        ),
        "identity_contract_renewal_requests": [
            asdict(item) for item in result.identity_contract_renewal_requests
        ],
        "identity_revalidation_required": result.identity_revalidation_required,
        "identity_revalidation_target_refs": list(result.identity_revalidation_target_refs),
        "identity_revalidation_scope_digests": [
            [target_ref, scope_digest]
            for target_ref, scope_digest in result.identity_revalidation_scope_digests
        ],
        "identity_revalidation_scope_evidence_digest": result.identity_revalidation_scope_evidence_digest,
        "identity_revalidation_source_evidence_snapshot_digest": result.identity_revalidation_source_evidence_snapshot_digest,
        "identity_bindings": [
            {
                "target_structure_ref": item.target_structure_ref,
                "proof_ref": item.proof_ref,
                "receipt_ref": item.receipt_ref,
                "certificate_ref": item.certificate_ref,
                "certificate_digest": item.certificate_digest,
                "identity_contract_ref": item.identity_contract_ref,
                "scope_digest": item.scope_digest,
                "checker_version": item.checker_version,
                "compositional_proof_ref": item.compositional_proof_ref,
                "compositional_certificate_ref": item.compositional_certificate_ref,
                "compositional_certificate_digest": item.compositional_certificate_digest,
            }
            for item in result.identity_bindings
        ],
    }


def _latest_versioned_payload(payload: Mapping[str, Any], prefix: str):
    if prefix in payload:
        return payload[prefix]
    candidates = []
    version_prefix = prefix + "_v"
    for key, value in payload.items():
        if isinstance(key, str) and key.startswith(version_prefix):
            suffix = key[len(version_prefix):]
            if suffix.isdigit():
                candidates.append((int(suffix), value))
    if candidates:
        return max(candidates, key=lambda item: item[0])[1]
    return None


def _run_result_from_payload(payload: dict) -> OpenDomainRunResult:
    candidate_results = []
    for item in payload["candidates"]:
        if not isinstance(item, dict):
            raise ValueError("OPEN_DOMAIN_RUN_RESULT_CANDIDATE_INVALID")
        reason = item.get("reason", "")
        if not isinstance(reason, str):
            raise ValueError("OPEN_DOMAIN_RUN_RESULT_CANDIDATE_REASON_INVALID")
        candidate_result = OpenDomainCandidateResult(
            item["candidate_id"], CandidateState(item["state"]), item["version"],
            item["admissible"], item["evidence_value"], item["evidence_snapshot_digest"],
            item["assessment_digest"], tuple(item.get("errors", ())), reason,
        )
        supplied_presentation = item.get("presentation_status")
        if supplied_presentation is not None and supplied_presentation != candidate_result.presentation_status:
            raise ValueError("OPEN_DOMAIN_RUN_RESULT_CANDIDATE_PRESENTATION_MISMATCH")
        candidate_results.append(candidate_result)
    candidates = tuple(candidate_results)
    raw_identity_bindings = payload.get("identity_bindings", ())
    if not isinstance(raw_identity_bindings, (list, tuple)):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_BINDINGS_INVALID")
    try:
        identity_bindings = tuple(
            PIdIdentityProofBinding(**item) for item in raw_identity_bindings
        )
    except (TypeError, ValueError):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_BINDINGS_INVALID") from None
    if (
        any(item.validate() for item in identity_bindings)
        or tuple(item.target_structure_ref for item in identity_bindings)
            != tuple(sorted({item.target_structure_ref for item in identity_bindings}))
    ):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_BINDINGS_INVALID")
    identity_lock_status = payload.get(
        "identity_lock_status",
        "LOCKED_WITHIN_SCOPE" if identity_bindings else "NOT_REQUIRED",
    )
    identity_revalidation_required = payload.get("identity_revalidation_required", False)
    raw_revalidation_targets = payload.get("identity_revalidation_target_refs", ())
    raw_revalidation_scopes = payload.get("identity_revalidation_scope_digests", ())
    if (
        type(identity_revalidation_required) is not bool
        or not isinstance(raw_revalidation_targets, (list, tuple))
        or not isinstance(raw_revalidation_scopes, (list, tuple))
    ):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_REVALIDATION_FIELDS_INVALID")
    revalidation_targets = tuple(raw_revalidation_targets)
    try:
        revalidation_scopes = tuple((item[0], item[1]) for item in raw_revalidation_scopes)
    except (TypeError, IndexError):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_REVALIDATION_FIELDS_INVALID") from None
    scope_evidence_digest = payload.get("identity_revalidation_scope_evidence_digest", "")
    source_evidence_digest = payload.get("identity_revalidation_source_evidence_snapshot_digest", "")
    identity_issues = payload.get("identity_issues", ())
    identity_ps_status = payload.get("identity_ps_status", "")
    identity_checker_status = payload.get("identity_checker_status", "")
    renewal_request_ref = payload.get("identity_renewal_request_ref", "")
    renewal_request_digest = payload.get("identity_renewal_request_digest", "")
    raw_renewal_request = payload.get("identity_renewal_request")
    if raw_renewal_request is None:
        renewal_request = None
    else:
        renewal_request = PSIdentityTargetContractApprovalRequestV1.from_payload(
            raw_renewal_request,
        )
    raw_contract_renewal_requests = payload.get("identity_contract_renewal_requests", ())
    if not isinstance(raw_contract_renewal_requests, (list, tuple)):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_CONTRACT_RENEWAL_REQUESTS_INVALID")
    try:
        contract_renewal_requests = tuple(
            PSIdentityTargetContractRenewalRequest(**item)
            for item in raw_contract_renewal_requests
        )
    except (TypeError, ValueError):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_CONTRACT_RENEWAL_REQUESTS_INVALID") from None
    if (
        any(item.validate() for item in contract_renewal_requests)
        or any(item.scope_id != payload.get("scope_id") for item in contract_renewal_requests)
        or tuple(item.request_ref for item in contract_renewal_requests)
            != tuple(sorted({item.request_ref for item in contract_renewal_requests}))
    ):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_CONTRACT_RENEWAL_REQUESTS_INVALID")
    if (
        not isinstance(identity_issues, (list, tuple))
        or any(not isinstance(item, str) or not item.strip() for item in identity_issues)
        or tuple(identity_issues) != tuple(sorted(set(identity_issues)))
        or not isinstance(identity_ps_status, str)
        or not isinstance(identity_checker_status, str)
    ):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_OUTCOME_INVALID")
    if identity_lock_status not in {
        "NOT_REQUIRED", "LOCKED_WITHIN_SCOPE", "REVALIDATION_REQUIRED",
        "INCONCLUSIVE", "REJECTED", "BOUNDED_ONLY",
        "NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE", "CONTRACT_RENEWAL_REQUIRED",
        "PENDING_AUTHORITY_APPROVAL",
    }:
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_STATUS_INVALID")
    if identity_lock_status == "NOT_REQUIRED" and identity_bindings:
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_STATUS_BINDING_INVALID")
    if identity_lock_status == "LOCKED_WITHIN_SCOPE" and not identity_bindings:
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_STATUS_BINDING_INVALID")
    if bool(renewal_request_ref) != bool(renewal_request_digest):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_RENEWAL_BINDING_INVALID")
    if renewal_request_ref and (
        not isinstance(renewal_request_ref, str)
        or not renewal_request_ref.startswith(
            "ps-identity-contract-approval-request-sha256:"
        )
        or renewal_request_ref.split(":")[-1] != renewal_request_digest
        or not isinstance(renewal_request_digest, str)
        or len(renewal_request_digest) != 64
        or any(ch not in "0123456789abcdef" for ch in renewal_request_digest)
        or renewal_request is None
        or renewal_request.request_ref != renewal_request_ref
        or renewal_request.request_digest != renewal_request_digest
        or renewal_request.scope_id != payload.get("scope_id")
    ):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_RENEWAL_BINDING_INVALID")
    if renewal_request is not None and not renewal_request_ref:
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_RENEWAL_BINDING_INVALID")
    if identity_lock_status == "PENDING_AUTHORITY_APPROVAL":
        if (
            "P_ID_CONTRACT_RENEWAL_REQUIRED" not in identity_issues
            or not renewal_request_ref or not renewal_request_digest
            or candidates or identity_revalidation_required
            or payload.get("overall_status") != "IDENTITY_PENDING_AUTHORITY_APPROVAL"
            or identity_ps_status != "INCONCLUSIVE"
            or not all(
                isinstance(value, str) and len(value) == 64
                and all(ch in "0123456789abcdef" for ch in value)
                for value in (
                    payload.get("input_scope_digest", ""),
                    payload.get("result_scope_digest", ""),
                )
            )
        ):
            raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_RENEWAL_PRESENTATION_INVALID")
    elif identity_lock_status == "CONTRACT_RENEWAL_REQUIRED":
        expected_renewal_issue_refs = tuple(sorted(
            "P_ID_TARGET_CONTRACT_RENEWAL_REQUIRED:" + item.request_ref
            for item in contract_renewal_requests
        ))
        if (
            not contract_renewal_requests
            or not set(expected_renewal_issue_refs).issubset(set(identity_issues))
        ):
            raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_CONTRACT_RENEWAL_REQUESTS_MISSING")
    elif contract_renewal_requests:
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_CONTRACT_RENEWAL_REQUESTS_UNEXPECTED")
    if identity_lock_status in {
        "INCONCLUSIVE", "REJECTED", "BOUNDED_ONLY",
        "NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE", "CONTRACT_RENEWAL_REQUIRED",
    } and (
        identity_bindings or not identity_issues or candidates
        or identity_revalidation_required
        or payload.get("overall_status") != "IDENTITY_" + identity_lock_status
        or not all(
            isinstance(value, str) and len(value) == 64
            and all(ch in "0123456789abcdef" for ch in value)
            for value in (
                payload.get("input_scope_digest", ""),
                payload.get("result_scope_digest", ""),
            )
        )
    ):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_FAILURE_PRESENTATION_INVALID")
    if renewal_request_ref and identity_lock_status not in {
        "PENDING_AUTHORITY_APPROVAL", "LOCKED_WITHIN_SCOPE",
    }:
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_RENEWAL_STATUS_INVALID")
    if identity_lock_status in {
        "NOT_REQUIRED", "LOCKED_WITHIN_SCOPE", "REVALIDATION_REQUIRED",
    } and (identity_issues or identity_ps_status or identity_checker_status):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_OUTCOME_UNEXPECTED")
    if identity_lock_status == "REVALIDATION_REQUIRED":
        expected_targets = tuple(sorted(set(revalidation_targets)))
        if (
            not identity_revalidation_required
            or not identity_bindings
            or revalidation_targets != expected_targets
            or not revalidation_targets
            or tuple(target for target, _ in revalidation_scopes) != revalidation_targets
            or not set(revalidation_targets).issubset(
                {item.target_structure_ref for item in identity_bindings}
            )
            or any(not isinstance(value, str) or len(value) != 64
                   or any(ch not in "0123456789abcdef" for ch in value)
                   for _, value in revalidation_scopes)
            or not all(
                isinstance(value, str) and len(value) == 64
                and all(ch in "0123456789abcdef" for ch in value)
                for value in (scope_evidence_digest, source_evidence_digest)
            )
        ):
            raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_REVALIDATION_BINDING_INVALID")
    elif (
        identity_revalidation_required or revalidation_targets or revalidation_scopes
        or scope_evidence_digest or source_evidence_digest
    ):
        raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_REVALIDATION_UNEXPECTED")
    return OpenDomainRunResult(
        payload["request_id"], payload["claim_id"], payload["scope_id"], candidates,
        payload["completed_at"], payload.get("evidence_snapshot_digest", ""),
        input_scope_digest=payload.get("input_scope_digest", ""),
        result_scope_digest=payload.get("result_scope_digest", ""),
        overall_status=payload.get("overall_status", "COMPLETED"),
        relation_value=payload.get("relation_value", "NOT_REQUIRED"),
        relation_graph_digest=payload.get("relation_graph_digest", ""),
        relation_evaluation_digest=payload.get("relation_evaluation_digest", ""),
        local_ontology_assessment_digest=payload.get("local_ontology_assessment_digest", ""),
        local_ontology_assessment_decision=payload.get("local_ontology_assessment_decision", "NOT_REQUIRED"),
        local_ontology_triggered_condition_refs=tuple(payload.get("local_ontology_triggered_condition_refs", ())),
        local_ontology_undetermined_condition_refs=tuple(payload.get("local_ontology_undetermined_condition_refs", ())),
        local_ontology_outside_object_refs=tuple(payload.get("local_ontology_outside_object_refs", ())),
        local_ontology_outside_semantic_refs=tuple(payload.get("local_ontology_outside_semantic_refs", ())),
        local_ontology_unbound_claim_refs=tuple(payload.get("local_ontology_unbound_claim_refs", ())),
        local_ontology_unbound_evidence_refs=tuple(payload.get("local_ontology_unbound_evidence_refs", ())),
        scope_reduction_required=payload.get("scope_reduction_required", False),
        proposed_scope_digest=payload.get("proposed_scope_digest", ""),
        identity_lock_status=identity_lock_status,
        identity_bindings=identity_bindings,
        identity_revalidation_required=identity_revalidation_required,
        identity_revalidation_target_refs=revalidation_targets,
        identity_revalidation_scope_digests=revalidation_scopes,
        identity_revalidation_scope_evidence_digest=scope_evidence_digest,
        identity_revalidation_source_evidence_snapshot_digest=source_evidence_digest,
        identity_issues=tuple(identity_issues),
        identity_ps_status=identity_ps_status,
        identity_checker_status=identity_checker_status,
        identity_contract_renewal_requests=contract_renewal_requests,
        identity_renewal_request_ref=renewal_request_ref,
        identity_renewal_request_digest=renewal_request_digest,
        identity_renewal_request=renewal_request,
    )



def _temporary_local_assessment_from_payload(payload: Mapping[str, Any]) -> TemporaryLocalOntologyAssessment:
    values = dict(payload)
    for key in (
        "triggered_condition_refs", "undetermined_condition_refs",
        "outside_object_refs", "outside_semantic_refs",
        "unbound_claim_refs", "unbound_evidence_refs",
    ):
        values[key] = tuple(values.get(key, ()))
    return TemporaryLocalOntologyAssessment(**values)


def _local_ontology_result_fields(
    assessment: TemporaryLocalOntologyAssessment | None, *,
    reduction_required: bool = False, proposed_scope_digest: str = "",
) -> dict[str, Any]:
    if assessment is None:
        return {
            "scope_reduction_required": reduction_required,
            "proposed_scope_digest": proposed_scope_digest,
        }
    return {
        "local_ontology_assessment_digest": assessment.assessment_digest,
        "local_ontology_assessment_decision": assessment.decision,
        "local_ontology_triggered_condition_refs": assessment.triggered_condition_refs,
        "local_ontology_undetermined_condition_refs": assessment.undetermined_condition_refs,
        "local_ontology_outside_object_refs": assessment.outside_object_refs,
        "local_ontology_outside_semantic_refs": assessment.outside_semantic_refs,
        "local_ontology_unbound_claim_refs": assessment.unbound_claim_refs,
        "local_ontology_unbound_evidence_refs": assessment.unbound_evidence_refs,
        "scope_reduction_required": reduction_required,
        "proposed_scope_digest": proposed_scope_digest,
    }


def _scope_snapshot_from_payload(payload: dict) -> OpenDomainScopeSnapshot:
    semantic = dict(payload["semantic_domain"])
    semantic["bindings"] = tuple(SemanticBinding(**item) for item in semantic["bindings"])
    object_domain = dict(payload["object_domain"])
    object_domain["entries"] = tuple(
        ObjectDomainEntry(
            **{**item, "source_refs": tuple(item.get("source_refs", ()))}
        )
        for item in object_domain["entries"]
    )
    object_domain["exclusion_rule_refs"] = tuple(object_domain.get("exclusion_rule_refs", ()))
    evidence_domain = dict(payload["evidence_domain"])
    evidence_domain["entries"] = tuple(
        EvidenceDomainEntry(**item) for item in evidence_domain["entries"]
    )
    from .relation_constraints import RelationConstraint, RelationConstraintKind
    from .relation_semantics import (
        EcologicalEnvironmentParameterBoundaryV1,
        EcologicalRelationConstraint, EcologicalRelationConstraintElementProofInput,
        EcologicalRelationConstraintElementProofInputV2, EcologicalRelationKind,
    )
    from .structure_preclassification import (
        StructurePreclassification, StructurePreclassificationAssessment,
        PreclassificationDimension, PreclassificationStatus, LogicProtocolMode,
    )
    preclassification_payload = payload.get("structure_preclassification")
    structure_preclassification = None
    if isinstance(preclassification_payload, Mapping):
        pre = dict(preclassification_payload)
        pre["structure_refs"] = tuple(pre.get("structure_refs", ()))
        pre["assessments"] = tuple(
            StructurePreclassificationAssessment(
                PreclassificationDimension(item["dimension"]),
                PreclassificationStatus(item["status"]),
                item.get("value", ""),
                tuple(item.get("candidate_values", ())),
                item.get("reason_code", ""),
                tuple(item.get("evidence_refs", ())),
            )
            for item in pre.get("assessments", ())
        )
        pre["logic_protocol_mode"] = LogicProtocolMode(pre.get("logic_protocol_mode", "CLASSICAL_BINARY"))
        for field_name in (
            "protocol_trigger_refs", "paradox_trigger_refs", "relation_constraint_refs",
        ):
            pre[field_name] = tuple(pre.get(field_name, ()))
        pre["participant_reduction_proof_bindings"] = tuple(
            tuple(item) for item in pre.get("participant_reduction_proof_bindings", ())
        )
        structure_preclassification = StructurePreclassification(**pre)
    def relation_element_binding_from_payload(binding_payload):
        if not isinstance(binding_payload, Mapping):
            raise ValueError("OPEN_DOMAIN_RELATION_ELEMENT_BINDING_PAYLOAD_INVALID")
        values = dict(binding_payload)
        if values.get("schema_version") in {
            "lcse-rsn-element-proof-input/2",
            "lcse-rsn-element-proof-input/3",
        }:
            for name in (
                "participant_projection_digests",
                "source_boundary_bindings",
                "p_id_denial_subject_bindings",
            ):
                if name in values:
                    values[name] = tuple(tuple(item) for item in values.get(name, ()))
            for name in (
                "remaining_element_refs", "ca_participant_refs",
                "p_id_denial_proof_refs", "substitute_candidate_refs",
            ):
                if name in values:
                    values[name] = tuple(values.get(name, ()))
            return EcologicalRelationConstraintElementProofInputV2(**values)
        return EcologicalRelationConstraintElementProofInput(**values)

    relation_constraints = tuple(
        (
            EcologicalRelationConstraint(
                constraint_ref=item["constraint_ref"],
                relation_ref=item["relation_ref"],
                relation_kind=EcologicalRelationKind(item["relation_kind"]),
                participant_refs=tuple(item.get("participant_refs", ())),
                relation_constraint_basis_digest=item["relation_constraint_basis_digest"],
                proof_target_assignment_digest=item["proof_target_assignment_digest"],
                proof_target_contract_ref=item["proof_target_contract_ref"],
                proof_obligation_kinds=tuple(item.get("proof_obligation_kinds", ())),
                required_proof_refs=tuple(item.get("required_proof_refs", ())),
                relation_constraint_element_bindings=tuple(
                    relation_element_binding_from_payload(binding)
                    for binding in item.get("relation_constraint_element_bindings", ())
                ),
                environment_parameter_ref=item.get("environment_parameter_ref", ""),
                environment_parameter_proof_ref=item.get("environment_parameter_proof_ref", ""),
                parameter_boundary_digest=item.get("parameter_boundary_digest", ""),
                environment_parameter_boundary=(
                    EcologicalEnvironmentParameterBoundaryV1(**item["environment_parameter_boundary"])
                    if isinstance(item.get("environment_parameter_boundary"), Mapping) else None
                ),
            ) if "relation_kind" in item else RelationConstraint(
                item["constraint_ref"], item["relation_ref"],
                RelationConstraintKind(item["kind"]),
                item.get("source_ref", ""), item.get("target_ref", ""),
            )
        )
        for item in payload.get("relation_constraints", ())
    )
    return OpenDomainScopeSnapshot(
        **{
            **payload,
            "semantic_domain": SemanticDomainSnapshot(**semantic),
            "object_domain": ObjectDomainSnapshot(**object_domain),
            "evidence_domain": EvidenceDomainSnapshot(**evidence_domain),
            "assumptions": tuple(payload.get("assumptions", ())),
            "parameter_digests": tuple(tuple(item) for item in payload.get("parameter_digests", ())),
            "related_claim_refs": tuple(payload.get("related_claim_refs", ())),
            "relation_constraints": relation_constraints,
            "identity_target_refs": tuple(payload.get("identity_target_refs", ())),
            "scope_mode": OpenDomainScopeMode(payload.get("scope_mode", "UNCLASSIFIED")),
            "structure_preclassification": structure_preclassification,
            "temporary_local_contract": (
                TemporaryLocalOntologyContract(**{
                    **payload["temporary_local_contract"],
                    "objective_limit_evidence_refs": tuple(payload["temporary_local_contract"].get("objective_limit_evidence_refs", ())),
                    "falsifiable_condition_refs": tuple(payload["temporary_local_contract"].get("falsifiable_condition_refs", ())),
                }) if isinstance(payload.get("temporary_local_contract"), Mapping) else None
            ),
        }
    )


class CandidateGenerator(Protocol):
    def generate(self, request: OpenDomainRequest) -> tuple[SemanticCandidate, ...]: ...


class EvidenceProvider(Protocol):
    def collect(self, candidate: SemanticCandidate, claim: ClaimRecord,
                *, now: datetime) -> tuple[EvidenceBundle, ...]: ...


class FormalCandidateChecker(Protocol):
    def assess(self, candidate: SemanticCandidate, *, scope_id: str,
               now: datetime) -> CandidateFormalReceipt: ...


class OpenDomainPipeline:
    """Coordinates independent generator, evidence and formal-checker adapters."""

    def __init__(self, *, generator: CandidateGenerator, evidence_provider: EvidenceProvider,
                 formal_checker: FormalCandidateChecker, evidence_store: EvidenceStorePort,
                 candidate_store: CandidateStorePort,
                 local_scope_store: LocalScopeStorePort | None = None,
                 run_store: OpenDomainRunStorePort | None = None,
                 require_durable_journal: bool = False,
                 identity_reducer: Any | None = None,
                 ecological_relation_admission_coordinator: Any | None = None,
                 proof_certificate_store: Any | None = None,
                 proof_revalidation_store: Any | None = None,
                 require_p_id_compositional_certificate: bool = False,
                 require_durable_revalidation: bool = False):
        if (evidence_store.verifier is None
            or candidate_store.verifier is not evidence_store.verifier
            or candidate_store.formal_verifier is None):
            raise ValueError("OPEN_DOMAIN_TRUST_VERIFIERS_MUST_BE_CONFIGURED_AND_SHARED")
        self.generator = generator
        self.evidence_provider = evidence_provider
        self.formal_checker = formal_checker
        self.evidence_store = evidence_store
        self.candidate_store = candidate_store
        self.local_scope_store = local_scope_store
        if identity_reducer is not None and not callable(getattr(identity_reducer, "reduce", None)):
            raise ValueError("OPEN_DOMAIN_P_ID_REDUCER_INVALID")
        self.identity_reducer = identity_reducer
        if proof_certificate_store is not None and not all(
            callable(getattr(proof_certificate_store, name, None))
            for name in ("put", "get", "verify_integrity")
        ):
            raise ValueError("OPEN_DOMAIN_PROOF_CERTIFICATE_STORE_INVALID")
        if type(require_p_id_compositional_certificate) is not bool:
            raise ValueError("OPEN_DOMAIN_P_ID_COMPOSITION_REQUIREMENT_INVALID")
        if require_p_id_compositional_certificate and (
            proof_certificate_store is None
            or not isinstance(identity_reducer, PSIdentityReductionService)
        ):
            raise ValueError("OPEN_DOMAIN_P_ID_COMPOSITION_DEPENDENCIES_REQUIRED")
        self.proof_certificate_store = proof_certificate_store
        if proof_revalidation_store is not None and not callable(
            getattr(proof_revalidation_store, "register_plan", None)
        ):
            raise ValueError("OPEN_DOMAIN_PROOF_REVALIDATION_STORE_INVALID")
        if type(require_durable_revalidation) is not bool:
            raise ValueError("OPEN_DOMAIN_DURABLE_REVALIDATION_REQUIREMENT_INVALID")
        if require_durable_revalidation and (
            proof_revalidation_store is None
            or not callable(getattr(proof_revalidation_store, "list_outcomes_for_scope", None))
        ):
            raise ValueError("OPEN_DOMAIN_DURABLE_PROOF_REVALIDATION_STORE_REQUIRED")
        self.proof_revalidation_store = proof_revalidation_store
        self.require_durable_revalidation = require_durable_revalidation
        self.require_p_id_compositional_certificate = require_p_id_compositional_certificate
        if (
            ecological_relation_admission_coordinator is not None
            and not callable(getattr(ecological_relation_admission_coordinator, "evaluate", None))
        ):
            raise ValueError("OPEN_DOMAIN_ECOLOGICAL_ADMISSION_COORDINATOR_INVALID")
        self.ecological_relation_admission_coordinator = ecological_relation_admission_coordinator
        if type(require_durable_journal) is not bool:
            raise ValueError("OPEN_DOMAIN_DURABLE_JOURNAL_REQUIREMENT_INVALID")
        if run_store is not None and not all(
            callable(getattr(run_store, name, None)) for name in ("begin", "get", "advance")
        ):
            raise ValueError("OPEN_DOMAIN_RUN_STORE_PORT_INVALID")
        if require_durable_journal and run_store is None:
            raise ValueError("OPEN_DOMAIN_DURABLE_RUN_STORE_REQUIRED")
        self.run_store = run_store
        self.require_durable_journal = require_durable_journal

    def _overlay_revalidated_local_proofs(
        self, scope_id: str, scope_digest: str,
        proofs: tuple[LocalProofRecord, ...], *, now: datetime,
    ) -> tuple[LocalProofRecord, ...]:
        if self.proof_revalidation_store is None:
            return proofs
        list_outcomes = getattr(
            self.proof_revalidation_store, "list_outcomes_for_scope", None,
        )
        if not callable(list_outcomes):
            if self.require_durable_revalidation:
                raise ValueError("OPEN_DOMAIN_REVALIDATION_OUTCOME_PROJECTION_REQUIRED")
            return proofs
        outcomes = list_outcomes(scope_id, scope_digest)
        latest_by_historical: dict[str, Any] = {}
        for outcome in outcomes:
            if (
                not isinstance(outcome, ProofRevalidationOutcome)
                or outcome.validate()
                or outcome.status not in set(ProofRevalidationStatus)
            ):
                raise ValueError("OPEN_DOMAIN_REVALIDATION_OUTCOME_INVALID")
            latest_by_historical[outcome.historical_proof_ref] = outcome

        # PASS creates a new proof under the exact committed scope. Persist it
        # into the local-scope ledger before the next expansion so it receives
        # its own impact record. record_proof is immutable/idempotent, making
        # this projection safe to replay after a crash.
        for outcome in latest_by_historical.values():
            if (
                outcome.status is ProofRevalidationStatus.PASS
                and isinstance(outcome.new_proof, LocalProofRecord)
            ):
                if self.local_scope_store is not None:
                    existing = self.local_scope_store.get_proof(outcome.new_proof.proof_ref)
                    if existing is None:
                        current = self.local_scope_store.get_scope(scope_id)
                        if current is None or current.scope.scope_digest != scope_digest:
                            raise ValueError("OPEN_DOMAIN_REVALIDATED_PROOF_PROJECTION_SCOPE_CONFLICT")
                        self.local_scope_store.record_proof(outcome.new_proof, now=now)
                    elif existing.proof != outcome.new_proof:
                        raise ValueError("OPEN_DOMAIN_REVALIDATED_PROOF_PROJECTION_IMMUTABLE_CONFLICT")

        superseded = {
            proof_ref for proof_ref, outcome in latest_by_historical.items()
            if outcome.status in {
                ProofRevalidationStatus.PASS, ProofRevalidationStatus.FAIL,
            }
        }
        active = {
            proof.proof_ref: proof for proof in proofs
            if proof.proof_ref not in superseded
        }
        for outcome in latest_by_historical.values():
            if (
                outcome.status is ProofRevalidationStatus.PASS
                and isinstance(outcome.new_proof, LocalProofRecord)
                and outcome.new_proof.proof_ref not in superseded
            ):
                active[outcome.new_proof.proof_ref] = outcome.new_proof
        return tuple(active[key] for key in sorted(active))

    def run(
        self, request: OpenDomainRequest, *, now: datetime | None = None,
        scope_digest: str = "",
    ) -> OpenDomainRunResult:
        """Run an unscoped candidate workflow; callers cannot assert a relation-gate result."""
        return self._run_internal(
            request, now=now, scope_digest=scope_digest,
            _relation_gate_status="NOT_REQUIRED",
        )

    def _run_internal(
        self, request: OpenDomainRequest, *, now: datetime | None = None,
        scope_digest: str = "", _journal_request_digest: str = "",
        _journal_complete: bool = True, _journal_run_id: str = "",
        _relation_gate_status: str = "NOT_REQUIRED",
        _relation_value: str = "NOT_REQUIRED",
        _relation_graph_digest: str = "",
        _relation_evaluation_digest: str = "",
        _identity_proofs: tuple[LocalProofRecord, ...] = (),
        _identity_bindings: tuple[PIdIdentityProofBinding, ...] = (),
        _input_evidence_snapshot_digest: str = "",
        _identity_evidence_snapshot_digest: str = "",
        _identity_evidence_snapshot: EvidenceStoreSnapshot | None = None,
        _identity_renewal_request_ref: str = "",
        _identity_renewal_request_digest: str = "",
        _identity_renewal_request: PSIdentityTargetContractApprovalRequestV1 | None = None,
    ) -> OpenDomainRunResult:
        now = datetime.now(timezone.utc) if now is None else now
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("OPEN_DOMAIN_NOW_MUST_BE_TIMEZONE_AWARE")
        if not isinstance(request, OpenDomainRequest) or not isinstance(request.claim, ClaimRecord):
            raise ValueError("OPEN_DOMAIN_REQUEST_INVALID")
        if (
            not isinstance(request.request_id, str) or not request.request_id.strip()
            or not isinstance(request.scope_id, str) or not request.scope_id.strip()
            or not isinstance(request.prompt, str) or not request.prompt.strip()
            or not isinstance(request.claim.claim_id, str) or not request.claim.claim_id.strip()
            or type(request.max_candidates) is not int
            or not 1 <= request.max_candidates <= 256
        ):
            raise ValueError("OPEN_DOMAIN_REQUEST_IDENTITY_OR_BUDGET_INVALID")
        if request.claim.scope_id != request.scope_id:
            raise ValueError("OPEN_DOMAIN_REQUEST_SCOPE_MISMATCH")
        if scope_digest and (
            not isinstance(scope_digest, str) or len(scope_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in scope_digest)
        ):
            raise ValueError("OPEN_DOMAIN_SCOPE_DIGEST_INVALID")
        if self.require_durable_journal and self.run_store is None:
            raise ValueError("OPEN_DOMAIN_DURABLE_RUN_STORE_REQUIRED")
        if not isinstance(_relation_gate_status, str) or _relation_gate_status not in {
            "NOT_REQUIRED", "SATISFIED", "BLOCKED_FALSE",
            "INCONCLUSIVE_UNKNOWN", "INCONCLUSIVE_CONFLICT",
            "INCONCLUSIVE_GRAPH_INVALID", "INCONCLUSIVE_PROOF_REPLAY_REQUIRED",
        }:
            raise ValueError("OPEN_DOMAIN_RELATION_GATE_STATUS_INVALID")
        if (
            not isinstance(_identity_proofs, tuple)
            or any(
                not isinstance(proof, LocalProofRecord)
                or proof.proof_kind is not ProofKind.STRUCTURAL_IDENTITY
                for proof in _identity_proofs
            )
            or not isinstance(_identity_bindings, tuple)
            or any(
                not isinstance(binding, PIdIdentityProofBinding) or binding.validate()
                for binding in _identity_bindings
            )
            or (
                tuple(sorted((item.target_structure_ref for item in _identity_bindings)))
                != tuple(sorted((item.instance_ref for item in _identity_proofs)))
            )
            or len({item.target_structure_ref for item in _identity_bindings})
                != len(_identity_bindings)
            or any(
                binding.proof_ref != proof.proof_ref
                or binding.certificate_digest != proof.certificate_digest
                or binding.scope_digest != proof.scope.scope_digest
                or binding.checker_version != proof.checker_version
                for binding in _identity_bindings
                for proof in _identity_proofs
                if binding.target_structure_ref == proof.instance_ref
            )
            or not isinstance(_input_evidence_snapshot_digest, str)
            or (
                _input_evidence_snapshot_digest
                and (
                    len(_input_evidence_snapshot_digest) != 64
                    or any(ch not in "0123456789abcdef" for ch in _input_evidence_snapshot_digest)
                )
            )
            or not isinstance(_identity_evidence_snapshot_digest, str)
            or (
                _identity_proofs
                and (
                    len(_identity_evidence_snapshot_digest) != 64
                    or any(ch not in "0123456789abcdef"
                           for ch in _identity_evidence_snapshot_digest)
                )
            )
            or (
                not _identity_proofs and _identity_evidence_snapshot_digest
                and (
                    len(_identity_evidence_snapshot_digest) != 64
                    or any(ch not in "0123456789abcdef"
                           for ch in _identity_evidence_snapshot_digest)
                )
            )
        ):
            raise ValueError("OPEN_DOMAIN_IDENTITY_JOURNAL_BINDING_INVALID")
        if _identity_bindings:
            if (
                not isinstance(_identity_evidence_snapshot, EvidenceStoreSnapshot)
                or _identity_evidence_snapshot.snapshot_digest != _identity_evidence_snapshot_digest
            ):
                raise ValueError("OPEN_DOMAIN_IDENTITY_EVIDENCE_SNAPSHOT_REQUIRED")
        elif _identity_evidence_snapshot is not None:
            raise ValueError("OPEN_DOMAIN_IDENTITY_EVIDENCE_SNAPSHOT_UNEXPECTED")

        journal = None
        journal_run_id = _journal_run_id or request.request_id
        if self.run_store is not None:
            request_digest = _journal_request_digest or digest({
                "request": asdict(request), "scope_digest": scope_digest,
            })
            journal = self.run_store.begin(
                journal_run_id, request.scope_id, request_digest, now=now,
            )
            if journal.state in {
                "ADMISSION_COMPLETE", "SCOPE_PLANNED", "SCOPE_COMMITTED", "REVALIDATION_ENQUEUED", "COMPLETED",
            }:
                result_payload = journal.payload.get("run_result")
                if not isinstance(result_payload, dict):
                    raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_RESULT_MISSING")
                if digest(result_payload) != journal.payload.get("result_digest"):
                    raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_RESULT_DIGEST_MISMATCH")
                result = _run_result_from_payload(result_payload)
                if (
                    result.identity_bindings != _identity_bindings
                    or result.identity_lock_status != (
                        "REVALIDATION_REQUIRED" if result.identity_revalidation_required
                        else ("LOCKED_WITHIN_SCOPE" if _identity_bindings else "NOT_REQUIRED")
                    )
                ):
                    raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_BINDING_MISMATCH")
                if (
                    journal.state == "ADMISSION_COMPLETE"
                    and self.evidence_store.snapshot().snapshot_digest != result.evidence_snapshot_digest
                ):
                    raise ValueError("OPEN_DOMAIN_RUN_EVIDENCE_SNAPSHOT_CHANGED")
                if journal.state == "ADMISSION_COMPLETE" and _journal_complete:
                    journal = self.run_store.advance(
                        journal_run_id, expected_version=journal.version,
                        new_state="COMPLETED",
                        payload_delta={"completion_marker": result.completed_at},
                        now=now,
                    )
                return result

        if journal is not None and journal.state == "PREPARED":
            generated = (
                self.generator.generate(request)
                if _relation_gate_status in {"NOT_REQUIRED", "SATISFIED"} else ()
            )
            if not isinstance(generated, tuple) or any(not isinstance(x, SemanticCandidate) for x in generated):
                raise ValueError("OPEN_DOMAIN_GENERATOR_OUTPUT_INVALID")
            if len(generated) > request.max_candidates:
                raise ValueError("OPEN_DOMAIN_GENERATOR_EXCEEDED_MAX_CANDIDATES")
            if scope_digest:
                bound = []
                for candidate in generated:
                    if not isinstance(candidate.scope_digest, str):
                        raise ValueError("OPEN_DOMAIN_CANDIDATE_SCOPE_DIGEST_INVALID")
                    if candidate.scope_digest and candidate.scope_digest != scope_digest:
                        raise ValueError("OPEN_DOMAIN_CANDIDATE_SCOPE_DIGEST_MISMATCH")
                    bound.append(replace(candidate, scope_digest=scope_digest))
                generated = tuple(bound)
            candidate_ids = [candidate.candidate_id for candidate in generated]
            if any(not isinstance(value, str) or not value.strip() for value in candidate_ids):
                raise ValueError("OPEN_DOMAIN_CANDIDATE_IDS_INVALID")
            if len(candidate_ids) != len(set(candidate_ids)):
                raise ValueError("DUPLICATE_CANDIDATE_IDS")
            journal = self.run_store.advance(
                journal_run_id, expected_version=journal.version,
                new_state="GENERATED",
                payload_delta={
                    "generated_candidates": [_to_jsonable(item) for item in generated],
                    "identity_proofs": [_to_jsonable(item) for item in _identity_proofs],
                    "identity_bindings": [_to_jsonable(item) for item in _identity_bindings],
                    "input_evidence_snapshot_digest": _input_evidence_snapshot_digest,
                    "identity_evidence_snapshot_digest": _identity_evidence_snapshot_digest,
                    "identity_evidence_snapshot": (
                        _evidence_snapshot_to_payload(_identity_evidence_snapshot)
                        if _identity_evidence_snapshot is not None else None
                    ),
                    "relation_gate": {
                        "status": _relation_gate_status,
                        "value": _relation_value,
                        "graph_digest": _relation_graph_digest,
                        "evaluation_digest": _relation_evaluation_digest,
                        "scope_digest": (
                            scope_digest if _relation_gate_status != "NOT_REQUIRED" else ""
                        ),
                    },
                },
                now=now,
            )
        elif journal is not None:
            expected_identity_proofs = [_to_jsonable(item) for item in _identity_proofs]
            expected_identity_bindings = [_to_jsonable(item) for item in _identity_bindings]
            if (
                journal.payload.get("identity_proofs", []) != expected_identity_proofs
                or journal.payload.get("identity_bindings", []) != expected_identity_bindings
                or journal.payload.get("input_evidence_snapshot_digest", "")
                != _input_evidence_snapshot_digest
                or journal.payload.get("identity_evidence_snapshot_digest", "")
                != _identity_evidence_snapshot_digest
                or (
                    _identity_evidence_snapshot is not None
                    and journal.payload.get("identity_evidence_snapshot") is not None
                    and journal.payload.get("identity_evidence_snapshot")
                    != _evidence_snapshot_to_payload(_identity_evidence_snapshot)
                )
            ):
                raise ValueError("OPEN_DOMAIN_RUN_IDENTITY_PROOF_REPLAY_MISMATCH")
            expected_gate = {
                "status": _relation_gate_status,
                "value": _relation_value,
                "graph_digest": _relation_graph_digest,
                "evaluation_digest": _relation_evaluation_digest,
                "scope_digest": (
                    scope_digest if _relation_gate_status != "NOT_REQUIRED" else ""
                ),
            }
            if journal.payload.get("relation_gate", {
                "status": "NOT_REQUIRED", "value": "NOT_REQUIRED",
                "graph_digest": "", "evaluation_digest": "", "scope_digest": "",
            }) != expected_gate:
                raise ValueError("OPEN_DOMAIN_RUN_RELATION_GATE_REPLAY_MISMATCH")
            raw_candidates = journal.payload.get("generated_candidates")
            if not isinstance(raw_candidates, list):
                raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_GENERATED_CANDIDATES_MISSING")
            generated = tuple(_candidate_from_payload(item) for item in raw_candidates)
        else:
            generated = (
                self.generator.generate(request)
                if _relation_gate_status in {"NOT_REQUIRED", "SATISFIED"} else ()
            )
            if not isinstance(generated, tuple) or any(not isinstance(x, SemanticCandidate) for x in generated):
                raise ValueError("OPEN_DOMAIN_GENERATOR_OUTPUT_INVALID")
            if len(generated) > request.max_candidates:
                raise ValueError("OPEN_DOMAIN_GENERATOR_EXCEEDED_MAX_CANDIDATES")
            if scope_digest:
                bound = []
                for candidate in generated:
                    if not isinstance(candidate.scope_digest, str):
                        raise ValueError("OPEN_DOMAIN_CANDIDATE_SCOPE_DIGEST_INVALID")
                    if candidate.scope_digest and candidate.scope_digest != scope_digest:
                        raise ValueError("OPEN_DOMAIN_CANDIDATE_SCOPE_DIGEST_MISMATCH")
                    bound.append(replace(candidate, scope_digest=scope_digest))
                generated = tuple(bound)

        candidate_ids = [candidate.candidate_id for candidate in generated]
        if any(not isinstance(value, str) or not value.strip() for value in candidate_ids):
            raise ValueError("OPEN_DOMAIN_CANDIDATE_IDS_INVALID")
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("DUPLICATE_CANDIDATE_IDS")
        self.evidence_store.register_claim(request.claim)

        # Persist the exact provider bundles before the first evidence write. A
        # crash halfway through appends therefore replays the same signed bundle,
        # not a fresh provider response with a potentially different receipt.
        if journal is not None and journal.state == "EVIDENCE_PREPARED":
            raw_prepared = journal.payload.get("prepared_bundles")
            if not isinstance(raw_prepared, list):
                raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_PREPARED_EVIDENCE_MISSING")
            if digest(raw_prepared) != journal.payload.get("prepared_bundles_digest"):
                raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_PREPARED_EVIDENCE_DIGEST_MISMATCH")
            prepared = _prepared_from_payload(raw_prepared)
        elif journal is not None and journal.state == "EVIDENCE_APPENDED":
            raw_prepared = journal.payload.get("prepared_results")
            if not isinstance(raw_prepared, list):
                raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_APPENDED_EVIDENCE_MISSING")
            if digest(raw_prepared) != journal.payload.get("prepared_results_digest"):
                raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_APPENDED_EVIDENCE_DIGEST_MISMATCH")
            prepared = _prepared_from_payload(raw_prepared)
        elif journal is None or journal.state == "GENERATED":
            prepared = []
            for candidate in generated:
                final_candidate = candidate
                evidence_ids: tuple[str, ...] = ()
                errors: list[str] = []
                bundles: tuple[EvidenceBundle, ...] = ()
                try:
                    if candidate.scope_id != request.scope_id:
                        raise ValueError("CANDIDATE_SCOPE_MISMATCH")
                    collected = self.evidence_provider.collect(candidate, request.claim, now=now)
                    if not isinstance(collected, (tuple, list)) or any(
                        not isinstance(bundle, EvidenceBundle) for bundle in collected
                    ):
                        raise ValueError("EVIDENCE_PROVIDER_OUTPUT_INVALID")
                    bundles = tuple(collected)
                    evidence_ids = tuple(sorted(bundle.record.evidence_id for bundle in bundles))
                    if len(evidence_ids) != len(set(evidence_ids)):
                        raise ValueError("DUPLICATE_EVIDENCE_ID_IN_CANDIDATE_BUNDLE")
                    if candidate.source_refs and set(candidate.source_refs) != set(evidence_ids):
                        raise ValueError("CANDIDATE_SOURCE_REFS_MISMATCH")
                    final_candidate = replace(candidate, source_refs=evidence_ids)
                    for bundle in bundles:
                        if bundle.record.claim_id != request.claim.claim_id:
                            raise ValueError("EVIDENCE_CLAIM_MISMATCH")
                        if bundle.record.scope_id != request.scope_id:
                            raise ValueError("EVIDENCE_SCOPE_MISMATCH")
                except Exception as exc:
                    errors.append(str(exc))
                    bundles = ()
                    evidence_ids = ()
                    final_candidate = candidate
                prepared.append((candidate, final_candidate, evidence_ids, tuple(errors), bundles))
            if journal is not None:
                prepared_payload = _prepared_to_payload(prepared)
                journal = self.run_store.advance(
                    journal_run_id, expected_version=journal.version,
                    new_state="EVIDENCE_PREPARED",
                    payload_delta={
                        "prepared_bundles": prepared_payload,
                        "prepared_bundles_digest": digest(prepared_payload),
                    },
                    now=now,
                )
        else:
            raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_STATE_UNSUPPORTED")

        if journal is None or journal.state == "EVIDENCE_PREPARED":
            updated_prepared = []
            for candidate, final_candidate, evidence_ids, preparation_errors, bundles in prepared:
                errors = list(preparation_errors)
                if not errors:
                    for bundle in bundles:
                        try:
                            self.evidence_store.append_evidence(
                                bundle.record, receipt=bundle.receipt, now=now,
                            )
                        except Exception as exc:
                            errors.append(str(exc))
                            break
                updated_prepared.append((
                    candidate, final_candidate, evidence_ids, tuple(errors), bundles,
                ))
            prepared = updated_prepared
            graph = self.evidence_store.graph()
            run_evidence_snapshot_digest = (
                graph.source_snapshot_digest
                or self.evidence_store.snapshot().snapshot_digest
            )
            if journal is not None:
                prepared_payload = _prepared_to_payload(prepared)
                journal = self.run_store.advance(
                    journal_run_id, expected_version=journal.version,
                    new_state="EVIDENCE_APPENDED",
                    payload_delta={
                        "prepared_results": prepared_payload,
                        "prepared_results_digest": digest(prepared_payload),
                        "evidence_snapshot_digest": run_evidence_snapshot_digest,
                    },
                    now=now,
                )
        elif journal is not None and journal.state == "EVIDENCE_APPENDED":
            graph = self.evidence_store.graph()
            run_evidence_snapshot_digest = (
                graph.source_snapshot_digest
                or self.evidence_store.snapshot().snapshot_digest
            )
            if run_evidence_snapshot_digest != journal.payload.get("evidence_snapshot_digest"):
                raise ValueError("OPEN_DOMAIN_RUN_EVIDENCE_SNAPSHOT_CHANGED")
        else:
            graph = self.evidence_store.graph()
            run_evidence_snapshot_digest = (
                graph.source_snapshot_digest
                or self.evidence_store.snapshot().snapshot_digest
            )

        # Formal admission and evidence assessment all read the same immutable
        # graph snapshot. Replaying after EVIDENCE_APPENDED reuses exact bundles.
        results: list[OpenDomainCandidateResult] = []
        for candidate, final_candidate, evidence_ids, preparation_errors, _bundles in prepared:
            if preparation_errors:
                current = self._get_candidate(candidate.candidate_id)
                results.append(self._result(
                    current.candidate if current else candidate,
                    current.state if current else CandidateState.UNRESOLVED,
                    False,
                    current.evidence_value if current else FourValue.UNKNOWN,
                    self._assessment_digest(current) if current else "",
                    run_evidence_snapshot_digest,
                    preparation_errors,
                    version=current.version if current else 0,
                    reason=current.reason if current else (preparation_errors[0] if preparation_errors else ""),
                ))
                continue
            try:
                registration = self.candidate_store.register(
                    final_candidate, scope_id=request.scope_id, claim_id=request.claim.claim_id
                )
                record = registration[0] if isinstance(registration, tuple) else registration
                if record.state is CandidateState.REJECTED:
                    results.append(self._result(
                        record.candidate, record.state, False, record.evidence_value,
                        self._assessment_digest(record), run_evidence_snapshot_digest, (),
                        version=record.version, reason=record.reason,
                    ))
                    continue

                if not self.candidate_store.is_formally_well_formed(candidate.candidate_id, now=now):
                    formal_receipt = self.formal_checker.assess(final_candidate, scope_id=request.scope_id, now=now)
                    record = self._mark_formal_receipt(
                        candidate.candidate_id, formal_receipt, now=now
                    )
                if record.formal_status.value != "PASS":
                    results.append(self._result(
                        record.candidate, record.state, False, record.evidence_value,
                        self._assessment_digest(record), run_evidence_snapshot_digest, (),
                        version=record.version, reason=record.reason,
                    ))
                    continue

                assessment = graph.assess(
                    request.claim.claim_id, request.scope_id,
                    evidence_ids=evidence_ids, subject_ref=candidate.candidate_id, now=now,
                )
                record = self._assess_evidence(
                    candidate.candidate_id, assessment, now=now
                )
                results.append(self._result(
                    record.candidate, record.state, self.candidate_store.is_admissible(
                        candidate.candidate_id, now=now
                    ), record.evidence_value, self._assessment_digest(record),
                    run_evidence_snapshot_digest, (),
                    version=record.version, reason=record.reason,
                ))
            except Exception as exc:
                current = self._get_candidate(candidate.candidate_id)
                results.append(self._result(
                    current.candidate if current else candidate,
                    current.state if current else CandidateState.UNRESOLVED,
                    False,
                    current.evidence_value if current else FourValue.UNKNOWN,
                    self._assessment_digest(current) if current else "",
                    run_evidence_snapshot_digest,
                    (str(exc),),
                    version=current.version if current else 0,
                    reason=current.reason if current else str(exc),
                ))
        # Final readback closes the in-flight revocation window between the
        # frozen assessment graph and admission completion. If the evidence store
        # advanced during formal admission, reassess every previously assessed
        # candidate against the latest immutable graph before publishing results.
        latest_graph = self.evidence_store.graph()
        latest_snapshot_digest = (
            latest_graph.source_snapshot_digest
            or self.evidence_store.snapshot().snapshot_digest
        )
        if latest_snapshot_digest != run_evidence_snapshot_digest:
            run_evidence_snapshot_digest = latest_snapshot_digest
            prepared_by_id = {
                candidate.candidate_id: (evidence_ids, preparation_errors)
                for candidate, _final, evidence_ids, preparation_errors, _bundles in prepared
            }
            refreshed_results = []
            for item in results:
                evidence_ids, preparation_errors = prepared_by_id.get(
                    item.candidate_id, ((), ("OPEN_DOMAIN_PREPARED_CANDIDATE_MISSING",))
                )
                if preparation_errors or not item.assessment_digest:
                    refreshed_results.append(replace(
                        item, evidence_snapshot_digest=run_evidence_snapshot_digest,
                    ))
                    continue
                assessment = latest_graph.assess(
                    request.claim.claim_id, request.scope_id,
                    evidence_ids=evidence_ids,
                    subject_ref=item.candidate_id,
                    now=now,
                )
                record = self._assess_evidence(
                    item.candidate_id, assessment, now=now,
                )
                refreshed_results.append(self._result(
                    record.candidate, record.state,
                    self.candidate_store.is_admissible(item.candidate_id, now=now),
                    record.evidence_value, self._assessment_digest(record),
                    run_evidence_snapshot_digest, item.errors,
                    version=record.version, reason=record.reason,
                ))
            results = refreshed_results

        overall_status = {
            "NOT_REQUIRED": "COMPLETED",
            "SATISFIED": "COMPLETED",
            "BLOCKED_FALSE": "BLOCKED_RELATION_FALSE",
            "INCONCLUSIVE_UNKNOWN": "INCONCLUSIVE_RELATION_UNKNOWN",
            "INCONCLUSIVE_CONFLICT": "INCONCLUSIVE_RELATION_CONFLICT",
            "INCONCLUSIVE_GRAPH_INVALID": "INCONCLUSIVE_RELATION_GRAPH_INVALID",
            "INCONCLUSIVE_PROOF_REPLAY_REQUIRED": "INCONCLUSIVE_RELATION_PROOF_REPLAY_REQUIRED",
        }[_relation_gate_status]
        result = OpenDomainRunResult(
            request.request_id, request.claim.claim_id, request.scope_id, tuple(results),
            now.isoformat(), run_evidence_snapshot_digest,
            overall_status=overall_status,
            relation_value=_relation_value,
            relation_graph_digest=_relation_graph_digest,
            relation_evaluation_digest=_relation_evaluation_digest,
            identity_lock_status=(
                "LOCKED_WITHIN_SCOPE" if _identity_bindings else "NOT_REQUIRED"
            ),
            identity_bindings=_identity_bindings,
            identity_renewal_request_ref=_identity_renewal_request_ref,
            identity_renewal_request_digest=_identity_renewal_request_digest,
            identity_renewal_request=_identity_renewal_request,
        )
        if journal is not None:
            result_payload = _run_result_to_payload(result)
            journal = self.run_store.advance(
                journal_run_id, expected_version=journal.version,
                new_state="ADMISSION_COMPLETE",
                payload_delta={
                    "run_result": result_payload,
                    "result_digest": digest(result_payload),
                },
                now=now,
            )
            if _journal_complete:
                self.run_store.advance(
                    journal_run_id, expected_version=journal.version,
                    new_state="COMPLETED",
                    payload_delta={"completion_marker": result.completed_at},
                    now=now,
                )
        return result

    def _recover_scoped_run(
        self, journal, scope_snapshot: OpenDomainScopeSnapshot,
        input_local_scope, proofs: tuple[LocalProofRecord, ...], *, now: datetime,
    ) -> OpenDomainRunResult:
        if self.run_store is None:
            raise ValueError("OPEN_DOMAIN_RUN_STORE_REQUIRED_FOR_RECOVERY")
        run_result_payload = journal.payload.get("run_result")
        relation_gate = journal.payload.get("relation_gate")
        if (
            journal.state == "COMPLETED"
            and journal.payload.get("identity_revalidation_required") is True
        ):
            if (
                not isinstance(run_result_payload, Mapping)
                or digest(run_result_payload) != journal.payload.get("result_digest")
            ):
                raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_RESULT_DIGEST_MISMATCH")
            raw_scope = journal.payload.get("identity_revalidation_scope")
            if not isinstance(raw_scope, Mapping):
                raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_SCOPE_MISSING")
            result_scope = _scope_snapshot_from_payload(dict(raw_scope))
            if (
                result_scope.validate()
                or result_scope.scope_id != scope_snapshot.scope_id
                or result_scope.tenant_ref != scope_snapshot.tenant_ref
                or result_scope.scope_digest
                    != journal.payload.get("identity_revalidation_scope_digest")
                or result_scope.evidence_domain.snapshot_digest
                    != journal.payload.get("identity_revalidation_scope_evidence_digest")
            ):
                raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_SCOPE_BINDING_INVALID")
            raw_targets = journal.payload.get("identity_revalidation_target_refs")
            raw_scopes = journal.payload.get("identity_revalidation_scope_digests")
            if not isinstance(raw_targets, list) or not isinstance(raw_scopes, list):
                raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_TARGETS_INVALID")
            target_refs = tuple(raw_targets)
            scope_digests = tuple((item[0], item[1]) for item in raw_scopes)
            if (
                not target_refs
                or target_refs != tuple(sorted(set(target_refs)))
                or tuple(target for target, _ in scope_digests) != target_refs
            ):
                raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_TARGETS_INVALID")
            base_result = _run_result_from_payload(dict(run_result_payload))
            bindings = {
                item.target_structure_ref: item for item in base_result.identity_bindings
            }
            for target_ref, expected_digest in scope_digests:
                binding = bindings.get(target_ref)
                current_digest = result_scope.to_identity_local_scope(
                    target_ref,
                ).scope_digest
                if (
                    binding is None
                    or current_digest != expected_digest
                    or current_digest == binding.scope_digest
                ):
                    raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_SCOPE_DIGEST_INVALID")
            current_identity_snapshot = self.evidence_store.snapshot_for_claims(
                tuple(sorted(set(result_scope.claim_refs))),
                result_scope.scope_id,
                now=now,
            )
            if (
                current_identity_snapshot.snapshot_digest
                != journal.payload.get("identity_revalidation_source_evidence_snapshot_digest")
            ):
                raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_SOURCE_SNAPSHOT_DRIFT")
            delta = OpenDomainScopeExpansionDelta.between(
                scope_snapshot, result_scope,
            )
            if digest(_to_jsonable(delta)) != journal.payload.get(
                "identity_revalidation_scope_delta_digest"
            ):
                raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_SCOPE_DELTA_DIGEST_MISMATCH")
            try:
                plan_time = datetime.fromisoformat(
                    base_result.completed_at.replace("Z", "+00:00")
                )
            except (AttributeError, ValueError):
                raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_COMPLETION_TIME_INVALID") from None
            if plan_time.tzinfo is None:
                raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_COMPLETION_TIME_INVALID")
            local_delta = delta.to_locality_delta(scope_snapshot)
            local_proofs = tuple(
                proof for proof in proofs
                if proof.proof_kind is not ProofKind.STRUCTURAL_IDENTITY
            )
            proof_plan = build_proof_revalidation_plan(
                local_proofs, local_delta, now=plan_time,
            )
            if (
                proof_plan.plan_digest != journal.payload.get(
                    "identity_revalidation_proof_plan_digest"
                )
                or journal.payload.get(
                    "identity_revalidation_proof_plan_id", proof_plan.plan_id,
                ) != proof_plan.plan_id
            ):
                raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_PROOF_PLAN_DIGEST_MISMATCH")
            if self.proof_revalidation_store is not None:
                self.proof_revalidation_store.register_plan(
                    proof_plan, local_proofs, now=plan_time,
                )
            recovered_candidates = []
            for item in base_result.candidates:
                current = self.candidate_store.get(item.candidate_id)
                errors = tuple(sorted(set(item.errors + ("P_ID_REVALIDATION_REQUIRED",))))
                if current is None:
                    recovered_candidates.append(replace(
                        item,
                        state=CandidateState.UNRESOLVED,
                        admissible=False,
                        evidence_value=FourValue.UNKNOWN.value,
                        errors=errors,
                        reason="P_ID_REVALIDATION_REQUIRED",
                    ))
                    continue
                if current.state not in {
                    CandidateState.UNRESOLVED,
                    CandidateState.REJECTED,
                    CandidateState.EVIDENCE_CONFLICT,
                }:
                    raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_CANDIDATE_STATE_INVALID")
                recovered_candidates.append(self._result(
                    current.candidate, current.state, False, current.evidence_value,
                    self._assessment_digest(current),
                    base_result.evidence_snapshot_digest, errors,
                    version=current.version, reason="P_ID_REVALIDATION_REQUIRED",
                ))
            return replace(
                base_result,
                candidates=tuple(recovered_candidates),
                overall_status="IDENTITY_REVALIDATION_REQUIRED",
                input_scope_digest=scope_snapshot.scope_digest,
                result_scope_digest=result_scope.scope_digest,
                scope_expansion_delta=delta,
                proof_revalidation_plan=proof_plan,
                identity_lock_status="REVALIDATION_REQUIRED",
                identity_revalidation_required=True,
                identity_revalidation_target_refs=target_refs,
                identity_revalidation_scope_digests=scope_digests,
                identity_revalidation_scope_evidence_digest=(
                    result_scope.evidence_domain.snapshot_digest
                ),
                identity_revalidation_source_evidence_snapshot_digest=(
                    current_identity_snapshot.snapshot_digest
                ),
            )
        if journal.state == "COMPLETED" and journal.payload.get("local_ontology_reduction_required") is True:
            if not isinstance(run_result_payload, Mapping) or digest(run_result_payload) != journal.payload.get("result_digest"):
                raise ValueError("OPEN_DOMAIN_LOCAL_ONTOLOGY_RESULT_DIGEST_MISMATCH")
            assessment_payload = journal.payload.get("local_ontology_assessment")
            proposed_scope_payload = journal.payload.get("local_ontology_proposed_scope")
            if not isinstance(assessment_payload, Mapping) or not isinstance(proposed_scope_payload, Mapping):
                raise ValueError("OPEN_DOMAIN_LOCAL_ONTOLOGY_REDUCTION_PAYLOAD_MISSING")
            assessment = _temporary_local_assessment_from_payload(assessment_payload)
            proposed_scope = _scope_snapshot_from_payload(dict(proposed_scope_payload))
            if (
                assessment.validate()
                or proposed_scope.validate()
                or proposed_scope.scope_digest != journal.payload.get("local_ontology_proposed_scope_digest")
                or assessment.scope_digest != proposed_scope.scope_digest
                or assessment.evidence_snapshot_digest != run_result_payload.get("evidence_snapshot_digest")
                or assessment.decision not in {"REOPEN_REQUIRED", "UNDETERMINED"}
                or proposed_scope.scope_id != scope_snapshot.scope_id
                or proposed_scope.tenant_ref != scope_snapshot.tenant_ref
            ):
                raise ValueError("OPEN_DOMAIN_LOCAL_ONTOLOGY_REDUCTION_BINDING_INVALID")
            base_result = _run_result_from_payload(dict(run_result_payload))
            return replace(
                base_result,
                overall_status=assessment.decision,
                input_scope_digest=scope_snapshot.scope_digest,
                result_scope_digest=scope_snapshot.scope_digest,
                **_local_ontology_result_fields(
                    assessment, reduction_required=True,
                    proposed_scope_digest=proposed_scope.scope_digest,
                ),
            )
        if isinstance(relation_gate, Mapping) and relation_gate.get("status") not in {
            "NOT_REQUIRED", "SATISFIED",
        }:
            if journal.state != "COMPLETED":
                if journal.state != "ADMISSION_COMPLETE":
                    raise ValueError("OPEN_DOMAIN_BLOCKED_RELATION_JOURNAL_STATE_INVALID")
                run_payload = journal.payload.get("run_result")
                if not isinstance(run_payload, Mapping) or digest(run_payload) != journal.payload.get("result_digest"):
                    raise ValueError("OPEN_DOMAIN_BLOCKED_RELATION_RESULT_DIGEST_MISMATCH")
                journal = self.run_store.advance(
                    journal.run_id, expected_version=journal.version,
                    new_state="COMPLETED",
                    payload_delta={
                        "relation_gate_terminal": True,
                        "completion_marker": run_payload["completed_at"],
                    },
                    now=now,
                )
            run_payload = journal.payload.get("run_result")
            if not isinstance(run_payload, Mapping) or digest(run_payload) != journal.payload.get("result_digest"):
                raise ValueError("OPEN_DOMAIN_BLOCKED_RELATION_RESULT_DIGEST_MISMATCH")
            blocked_result = _run_result_from_payload(dict(run_payload))
            if (
                blocked_result.relation_value != relation_gate.get("value")
                or relation_gate.get("scope_digest") != scope_snapshot.scope_digest
            ):
                raise ValueError("OPEN_DOMAIN_BLOCKED_RELATION_RESULT_BINDING_MISMATCH")
            local_fields = {}
            assessment_payload = journal.payload.get("local_ontology_assessment")
            if isinstance(assessment_payload, Mapping):
                proposed_scope_payload = journal.payload.get("local_ontology_proposed_scope")
                if not isinstance(proposed_scope_payload, Mapping):
                    raise ValueError("OPEN_DOMAIN_BLOCKED_RELATION_LOCAL_SCOPE_PAYLOAD_MISSING")
                assessment = _temporary_local_assessment_from_payload(assessment_payload)
                proposed_scope = _scope_snapshot_from_payload(dict(proposed_scope_payload))
                if (
                    assessment.validate() or proposed_scope.validate()
                    or assessment.scope_digest != proposed_scope.scope_digest
                    or proposed_scope.scope_digest != journal.payload.get("local_ontology_proposed_scope_digest")
                    or assessment.evidence_snapshot_digest != run_payload.get("evidence_snapshot_digest")
                ):
                    raise ValueError("OPEN_DOMAIN_BLOCKED_RELATION_LOCAL_SCOPE_BINDING_INVALID")
                local_fields = _local_ontology_result_fields(
                    assessment,
                    proposed_scope_digest=(
                        proposed_scope.scope_digest
                        if proposed_scope.scope_digest != scope_snapshot.scope_digest else ""
                    ),
                )
            return replace(
                blocked_result,
                input_scope_digest=scope_snapshot.scope_digest,
                result_scope_digest=scope_snapshot.scope_digest,
                **local_fields,
            )
        result_scope_payload = journal.payload.get("result_scope")
        if not isinstance(run_result_payload, dict) or not isinstance(result_scope_payload, dict):
            raise ValueError("OPEN_DOMAIN_SCOPED_RUN_RECOVERY_PAYLOAD_MISSING")
        base_result = _run_result_from_payload(run_result_payload)
        if journal.state != "COMPLETED":
            if self.evidence_store.snapshot().snapshot_digest != base_result.evidence_snapshot_digest:
                raise ValueError("OPEN_DOMAIN_RUN_EVIDENCE_SNAPSHOT_CHANGED")
        result_scope = _scope_snapshot_from_payload(result_scope_payload)
        issues = result_scope.validate()
        if issues:
            raise ValueError("OPEN_DOMAIN_RECOVERY_SCOPE_INVALID|" + "|".join(issues))
        if (
            result_scope.scope_id != scope_snapshot.scope_id
            or result_scope.tenant_ref != scope_snapshot.tenant_ref
            or journal.payload.get("input_scope_digest") != scope_snapshot.scope_digest
        ):
            raise ValueError("OPEN_DOMAIN_SCOPED_RUN_RECOVERY_SCOPE_BINDING_INVALID")

        if result_scope.scope_digest != journal.payload.get("result_scope_digest"):
            raise ValueError("OPEN_DOMAIN_RECOVERY_RESULT_SCOPE_DIGEST_MISMATCH")
        recovered_local_assessment = None
        assessment_payload = journal.payload.get("local_ontology_assessment")
        if isinstance(assessment_payload, Mapping):
            recovered_local_assessment = _temporary_local_assessment_from_payload(assessment_payload)
            if (
                recovered_local_assessment.validate()
                or recovered_local_assessment.scope_digest != result_scope.scope_digest
                or recovered_local_assessment.evidence_snapshot_digest != base_result.evidence_snapshot_digest
                or recovered_local_assessment.decision != "STABLE_WITHIN_LOCAL_SCOPE"
            ):
                raise ValueError("OPEN_DOMAIN_RECOVERY_LOCAL_ONTOLOGY_ASSESSMENT_BINDING_INVALID")
        delta = OpenDomainScopeExpansionDelta.between(scope_snapshot, result_scope)
        if digest(_to_jsonable(delta)) != journal.payload.get("scope_delta_digest"):
            raise ValueError("OPEN_DOMAIN_RECOVERY_SCOPE_DELTA_DIGEST_MISMATCH")
        if (
            journal.state in {"SCOPE_COMMITTED", "REVALIDATION_ENQUEUED", "COMPLETED"}
            and journal.payload.get("committed_scope_digest") != result_scope.scope_digest
        ):
            raise ValueError("OPEN_DOMAIN_RECOVERY_COMMITTED_SCOPE_DIGEST_MISMATCH")
        local_delta = delta.to_locality_delta(scope_snapshot)
        if self.local_scope_store is not None:
            if not self.local_scope_store.verify_integrity():
                raise ValueError("OPEN_DOMAIN_LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
            current_scope = self.local_scope_store.get_scope(scope_snapshot.scope_id)
            if current_scope is None:
                raise ValueError("OPEN_DOMAIN_RECOVERY_LOCAL_SCOPE_MISSING")
            proofs = self._overlay_revalidated_local_proofs(
                scope_snapshot.scope_id, input_local_scope.scope_digest, proofs, now=now,
            )
            result_local_digest = result_scope.to_local_scope().scope_digest
            if journal.state == "SCOPE_PLANNED":
                if current_scope.scope.scope_digest == input_local_scope.scope_digest:
                    expected_version = journal.payload.get("local_scope_expected_version")
                    if type(expected_version) is not int or current_scope.version != expected_version:
                        raise ValueError("OPEN_DOMAIN_RECOVERY_SCOPE_VERSION_CONFLICT")
                    if result_local_digest != input_local_scope.scope_digest:
                        expanded = self.local_scope_store.expand_scope(
                            local_delta, expected_version=current_scope.version, now=now,
                        )
                        if expanded.scope.scope_digest != result_local_digest:
                            raise ValueError("OPEN_DOMAIN_RECOVERY_SCOPE_READBACK_MISMATCH")
                elif current_scope.scope.scope_digest != result_local_digest:
                    raise ValueError("OPEN_DOMAIN_RECOVERY_SCOPE_HEAD_CONFLICT")
            elif current_scope.scope.scope_digest != result_local_digest:
                raise ValueError("OPEN_DOMAIN_RECOVERY_SCOPE_HEAD_CONFLICT")

            stored_proofs = self.local_scope_store.list_proofs(
                scope_snapshot.scope_id, scope_digest=input_local_scope.scope_digest,
            )
            recovered_proof_map = {proof.proof_ref: proof for proof in proofs}
            for stored_item in stored_proofs:
                stored_proof = stored_item.proof
                previous = recovered_proof_map.get(stored_proof.proof_ref)
                if previous is not None and previous != stored_proof:
                    raise ValueError("OPEN_DOMAIN_RECOVERY_PROOF_IMMUTABLE_CONFLICT")
                recovered_proof_map[stored_proof.proof_ref] = stored_proof
            proofs = tuple(
                recovered_proof_map[key] for key in sorted(recovered_proof_map)
            )
            proofs = self._overlay_revalidated_local_proofs(
                scope_snapshot.scope_id, input_local_scope.scope_digest, proofs, now=now,
            )
            for proof in proofs:
                impact = self.local_scope_store.get_proof_impact(
                    proof.proof_ref, result_local_digest,
                )
                if (
                    proof.proof_kind is not ProofKind.STRUCTURAL_IDENTITY
                    and result_local_digest != input_local_scope.scope_digest
                    and impact is None
                ):
                    raise ValueError("OPEN_DOMAIN_RECOVERY_PERSISTED_PROOF_IMPACT_MISSING")
            if not self.local_scope_store.verify_integrity():
                raise ValueError("OPEN_DOMAIN_LOCAL_SCOPE_STORE_INTEGRITY_FAILED")

        plan_time = datetime.fromisoformat(journal.payload["scope_plan_created_at"].replace("Z", "+00:00"))
        if plan_time.tzinfo is None:
            raise ValueError("OPEN_DOMAIN_RECOVERY_PLAN_TIME_INVALID")
        local_proofs = tuple(
            proof for proof in proofs
            if proof.proof_kind is not ProofKind.STRUCTURAL_IDENTITY
        )
        proof_plan = build_proof_revalidation_plan(
            local_proofs, local_delta, now=plan_time,
        )
        if journal.state == "SCOPE_PLANNED":
            journal = self.run_store.advance(
                journal.run_id, expected_version=journal.version,
                new_state="SCOPE_COMMITTED",
                payload_delta={
                    "committed_scope_digest": result_scope.scope_digest,
                    "proof_plan_id": proof_plan.plan_id,
                    "proof_plan_digest": proof_plan.plan_digest,
                },
                now=now,
            )
        elif journal.state in {"SCOPE_COMMITTED", "REVALIDATION_ENQUEUED", "COMPLETED"} and (
            journal.payload.get("proof_plan_digest") != proof_plan.plan_digest
            or journal.payload.get("proof_plan_id", proof_plan.plan_id) != proof_plan.plan_id
        ):
            raise ValueError("OPEN_DOMAIN_RECOVERY_COMPLETED_PLAN_DIGEST_MISMATCH")

        if self.proof_revalidation_store is not None:
            # Replaying a committed journal row may occur after a crash between
            # enqueue and journal acknowledgement. The durable store guarantees
            # idempotency for the exact plan and immutable proof set.
            self.proof_revalidation_store.register_plan(
                proof_plan, local_proofs, now=now,
            )
            if journal.state == "SCOPE_COMMITTED":
                journal = self.run_store.advance(
                    journal.run_id, expected_version=journal.version,
                    new_state="REVALIDATION_ENQUEUED",
                    payload_delta={
                        "revalidation_enqueue_status": "REGISTERED",
                        "revalidation_plan_id": proof_plan.plan_id,
                        "revalidation_plan_digest": proof_plan.plan_digest,
                    },
                    now=now,
                )
            elif journal.state == "REVALIDATION_ENQUEUED" and (
                journal.payload.get("revalidation_enqueue_status") != "REGISTERED"
                or journal.payload.get("revalidation_plan_digest") != proof_plan.plan_digest
            ):
                raise ValueError("OPEN_DOMAIN_RECOVERY_REVALIDATION_ENQUEUE_BINDING_INVALID")
        elif journal.state == "REVALIDATION_ENQUEUED":
            raise ValueError("OPEN_DOMAIN_RECOVERY_REVALIDATION_STORE_REQUIRED")

        if journal.state in {"SCOPE_COMMITTED", "REVALIDATION_ENQUEUED"}:
            self.run_store.advance(
                journal.run_id, expected_version=journal.version,
                new_state="COMPLETED",
                payload_delta={
                    "result_scope_digest": result_scope.scope_digest,
                    "proof_plan_digest": proof_plan.plan_digest,
                    "completion_marker": base_result.completed_at,
                },
                now=now,
            )
        elif journal.state == "COMPLETED" and (
            journal.payload.get("result_scope_digest") != result_scope.scope_digest
            or journal.payload.get("proof_plan_digest") != proof_plan.plan_digest
        ):
            raise ValueError("OPEN_DOMAIN_RECOVERY_COMPLETED_PLAN_DIGEST_MISMATCH")
        return replace(
            base_result,
            input_scope_digest=scope_snapshot.scope_digest,
            result_scope_digest=result_scope.scope_digest,
            scope_expansion_delta=delta,
            proof_revalidation_plan=proof_plan,
            **_local_ontology_result_fields(recovered_local_assessment),
        )

    def _verify_scoped_evidence_replay_snapshot(
        self, journal, scope_snapshot: OpenDomainScopeSnapshot,
        request: OpenDomainRequest, *, evidence_snapshot: Any | None = None,
        now: datetime,
    ) -> None:
        if journal is None:
            return
        if journal.state not in {
            "EVIDENCE_PREPARED", "EVIDENCE_APPENDED", "ADMISSION_COMPLETE",
            "SCOPE_PLANNED", "SCOPE_COMMITTED", "REVALIDATION_ENQUEUED", "COMPLETED",
        }:
            return
        payload_key = (
            "prepared_bundles" if journal.state == "EVIDENCE_PREPARED"
            else "prepared_results"
        )
        prepared = journal.payload.get(payload_key)
        if not isinstance(prepared, list):
            raise ValueError("OPEN_DOMAIN_REPLAY_EVIDENCE_PAYLOAD_MISSING")
        allowed_refs = {
            evidence_ref
            for item in prepared if isinstance(item, dict)
            for evidence_ref in item.get("evidence_ids", ())
            if isinstance(evidence_ref, str)
        }
        current_snapshot = evidence_snapshot or self.evidence_store.snapshot(now=now)
        current_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
            current_snapshot,
            claim_ids=scope_snapshot.claim_refs,
            scope_id=request.scope_id,
        )
        baseline = {item.evidence_ref: item for item in scope_snapshot.evidence_domain.entries}
        current = {item.evidence_ref: item for item in current_domain.entries}
        for evidence_ref, entry in baseline.items():
            current_entry = current.get(evidence_ref)
            if current_entry == entry:
                continue
            if (
                scope_snapshot.identity_lock_required
                and current_entry is not None
                and entry.status == "ACTIVE"
                and current_entry.status in {"REVOKED", "EXPIRED"}
                and replace(current_entry, status=entry.status) == entry
            ):
                if current_entry.status == "REVOKED":
                    receipt = next(
                        (
                            item for item in current_snapshot.revocation_receipts
                            if item.evidence_id == evidence_ref
                        ),
                        None,
                    )
                    record = next(
                        (
                            item for item in current_snapshot.records
                            if item.evidence_id == evidence_ref
                        ),
                        None,
                    )
                    revocation_verifier = getattr(
                        self.evidence_store, "revocation_verifier", None,
                    )
                    verification = getattr(
                        getattr(record, "verification", None), "value",
                        getattr(record, "verification", None),
                    )
                    if (
                        receipt is not None
                        and record is not None
                        and verification == "REVOKED"
                        and revocation_verifier is not None
                        and revocation_verifier.verify(receipt, now=now)
                    ):
                        continue
                else:
                    valid_to = current_entry.valid_to
                    try:
                        expiry = datetime.fromisoformat(
                            valid_to.replace("Z", "+00:00"),
                        ) if isinstance(valid_to, str) else None
                    except ValueError:
                        expiry = None
                    if expiry is not None and expiry.tzinfo is not None and expiry <= now:
                        continue
            raise ValueError("OPEN_DOMAIN_REPLAY_BASELINE_EVIDENCE_DRIFT")
        unexpected = set(current) - set(baseline) - allowed_refs
        if unexpected:
            raise ValueError("OPEN_DOMAIN_REPLAY_UNRELATED_EVIDENCE_DRIFT")

    def _verify_journal_identity_proof(
        self, proof: LocalProofRecord, scope_snapshot: OpenDomainScopeSnapshot,
        journal: Any, *, now: datetime,
    ) -> None:
        reducer = self.identity_reducer
        record_store = getattr(reducer, "record_store", None)
        if record_store is None:
            return
        if not callable(getattr(record_store, "get", None)) or not record_store.verify_integrity():
            raise ValueError("OPEN_DOMAIN_P_ID_RECORD_STORE_INTEGRITY_FAILED")
        if not proof.proof_ref.startswith("proof:p-id:"):
            raise ValueError("OPEN_DOMAIN_P_ID_JOURNAL_PROOF_REF_INVALID")
        receipt_ref = "p-id-receipt-sha256:" + proof.proof_ref[len("proof:p-id:"):]
        record = record_store.get(receipt_ref)
        if record is None or record.validate():
            raise ValueError("OPEN_DOMAIN_P_ID_JOURNAL_RECORD_MISSING")
        receipt = getattr(record, "receipt", None)
        if receipt is None or receipt.validate():
            raise ValueError("OPEN_DOMAIN_P_ID_JOURNAL_RECEIPT_INVALID")
        identity_scope = scope_snapshot.to_identity_local_scope(proof.instance_ref)
        expected_evidence_digest = journal.payload.get(
            "identity_evidence_snapshot_digest",
            journal.payload.get("input_evidence_snapshot_digest", ""),
        )
        certificate_payload = getattr(record, "certificate_payload", {})
        certificate_evidence_refs = tuple(sorted(
            certificate_payload.get("evidence_refs", ())
            if isinstance(certificate_payload, Mapping) else ()
        ))
        if (
            record.tenant_ref != scope_snapshot.tenant_ref
            or receipt.receipt_ref != receipt_ref
            or receipt.tenant_ref != scope_snapshot.tenant_ref
            or receipt.target_structure_ref != proof.instance_ref
            or receipt.scope_id != scope_snapshot.scope_id
            or receipt.scope_digest != identity_scope.scope_digest
            or proof.scope.scope_digest != identity_scope.scope_digest
            or receipt.certificate_digest != proof.certificate_digest
            or receipt.checker_version != proof.checker_version
            or record.projection_digest != receipt.projection_digest
            or tuple(sorted(proof.evidence_refs)) != certificate_evidence_refs
            or (
                expected_evidence_digest
                and receipt.source_evidence_snapshot_digest != expected_evidence_digest
            )
            or receipt.scope_evidence_snapshot_digest != scope_snapshot.evidence_domain.snapshot_digest
            or receipt.rule_snapshot_ref != scope_snapshot.rule_snapshot_ref
            or receipt.rule_version != scope_snapshot.rule_version
            or receipt.semantic_version != scope_snapshot.semantic_domain.semantic_version
            or receipt.logic_layer_ref != scope_snapshot.logic_layer_ref
            or receipt.precision_ref != scope_snapshot.semantic_domain.precision_ref
            or receipt.limiting_standard_ref != scope_snapshot.limiting_standard_ref
            or receipt.application_range_ref != scope_snapshot.application_range_ref
            or receipt.time_window_ref != scope_snapshot.time_window_ref
            or receipt.rank_ref != scope_snapshot.rank_ref
            or not receipt.identity_contract_ref
        ):
            raise ValueError("OPEN_DOMAIN_P_ID_JOURNAL_RECEIPT_BINDING_INVALID")
        signer = getattr(reducer, "signer", None)
        verifier = getattr(reducer, "receipt_verifier", None)
        if (
            signer is None or verifier is None
            or not callable(getattr(verifier, "verify", None))
        ):
            raise ValueError("OPEN_DOMAIN_P_ID_JOURNAL_VERIFIER_MISSING")
        expected = dict(receipt.body())
        expected.update({
            "checker_ref": signer.checker_ref,
            "issuer_ref": signer.issuer_ref,
            "verifier_id": signer.verifier_id,
        })
        if journal.state in {"ADMISSION_COMPLETE", "SCOPE_PLANNED", "SCOPE_COMMITTED", "COMPLETED"}:
            verification_time = datetime.fromisoformat(receipt.issued_at.replace("Z", "+00:00"))
        else:
            verification_time = now
        if (
            verification_time.tzinfo is None
            or not verifier.verify(receipt, expected, now=verification_time)
        ):
            raise ValueError("OPEN_DOMAIN_P_ID_JOURNAL_RECEIPT_SIGNATURE_OR_FRESHNESS_INVALID")

    def _build_p_id_compositional_binding(
        self, *, scope_snapshot: OpenDomainScopeSnapshot,
        evidence_snapshot: Any, proof: LocalProofRecord, receipt: Any, now: datetime,
    ) -> PIdIdentityProofBinding:
        base = {
            "target_structure_ref": proof.instance_ref,
            "proof_ref": proof.proof_ref,
            "receipt_ref": receipt.receipt_ref,
            "certificate_ref": (
                getattr(receipt, "certificate_ref", "")
                or "ps-certificate-sha256:" + receipt.certificate_digest
            ),
            "certificate_digest": receipt.certificate_digest,
            "identity_contract_ref": receipt.identity_contract_ref,
            "scope_digest": proof.scope.scope_digest,
            "checker_version": receipt.checker_version,
        }
        if (
            self.proof_certificate_store is None
            or not isinstance(self.identity_reducer, PSIdentityReductionService)
        ):
            if self.require_p_id_compositional_certificate:
                raise ValueError("OPEN_DOMAIN_P_ID_COMPOSITION_STORE_REQUIRED")
            binding = PIdIdentityProofBinding(**base)
            if binding.validate():
                raise ValueError(
                    "OPEN_DOMAIN_P_ID_RESULT_BINDING_INVALID|"
                    + "|".join(binding.validate())
                )
            return binding
        target_claims = tuple(sorted(
            (
                claim for claim in evidence_snapshot.claims
                if claim.subject_ref == proof.instance_ref
                and claim.scope_id == scope_snapshot.scope_id
                and claim.claim_id in scope_snapshot.claim_refs
            ),
            key=lambda claim: claim.claim_id,
        ))
        if not target_claims:
            raise ValueError("OPEN_DOMAIN_P_ID_COMPOSITION_TARGET_CLAIM_REQUIRED")
        composed_proof_ref = "proof:p-id-composed:" + digest({
            "identity_proof_ref": proof.proof_ref,
            "receipt_ref": receipt.receipt_ref,
            "scope_digest": proof.scope.scope_digest,
            "certificate_digest": receipt.certificate_digest,
        })
        certificate = build_p_id_identity_certificate_v2(
            proof_ref=composed_proof_ref,
            identity_proof_ref=proof.proof_ref,
            scope_digest=proof.scope.scope_digest,
            claim_ref=target_claims[0].claim_id,
            evidence_refs=proof.evidence_refs,
            target_structure_ref=proof.instance_ref,
            identity_contract_ref=receipt.identity_contract_ref,
            receipt_ref=receipt.receipt_ref,
            certificate_ref=base["certificate_ref"],
            certificate_digest=receipt.certificate_digest,
            projection_digest=receipt.projection_digest,
            source_evidence_snapshot_digest=receipt.source_evidence_snapshot_digest,
            scope_evidence_snapshot_digest=receipt.scope_evidence_snapshot_digest,
            rule_snapshot_ref=receipt.rule_snapshot_ref,
            rule_snapshot_digest=receipt.rule_snapshot_digest,
            candidate_language_digest=receipt.candidate_language_digest,
            checker_version=receipt.checker_version,
            created_at=receipt.issued_at,
        )
        stored = self.proof_certificate_store.put(certificate, now=now)
        readback = self.proof_certificate_store.get(certificate.certificate_digest)
        if (
            not isinstance(stored, ProofCertificateV2)
            or not isinstance(readback, ProofCertificateV2)
            or stored != certificate or readback != certificate
            or self.proof_certificate_store.verify_integrity() is not True
        ):
            raise ValueError("OPEN_DOMAIN_P_ID_COMPOSITION_CERTIFICATE_READBACK_FAILED")
        verifier = PIdIdentityProofNodeVerifier(self.identity_reducer)
        verification = verifier.verify_node(
            certificate.nodes[0], scope_snapshot=scope_snapshot,
            evidence_snapshot=evidence_snapshot, claim=target_claims[0], now=now,
        )
        if verification.status != "PASS":
            raise ValueError(
                "OPEN_DOMAIN_P_ID_COMPOSITION_REPLAY_FAILED|"
                + "|".join(verification.issues)
            )
        binding = PIdIdentityProofBinding(
            **base,
            compositional_proof_ref=certificate.proof_ref,
            compositional_certificate_ref=(
                "proof-certificate-sha256:" + certificate.certificate_digest
            ),
            compositional_certificate_digest=certificate.certificate_digest,
        )
        if binding.validate():
            raise ValueError(
                "OPEN_DOMAIN_P_ID_RESULT_BINDING_INVALID|"
                + "|".join(binding.validate())
            )
        return binding

    def _load_journal_identity_renewal_request(
        self, journal: Any, scope_snapshot: OpenDomainScopeSnapshot, *,
        evidence_snapshot: EvidenceStoreSnapshot,
    ) -> PSIdentityTargetContractApprovalRequestV1:
        raw = _latest_versioned_payload(journal.payload, "identity_renewal_request")
        if not isinstance(raw, Mapping):
            raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_RENEWAL_REQUEST_MISSING")
        request = PSIdentityTargetContractApprovalRequestV1.from_payload(raw)
        requested_at = datetime.fromisoformat(
            request.requested_at.replace("Z", "+00:00")
        )
        expires_at = datetime.fromisoformat(
            request.expires_at.replace("Z", "+00:00")
        )
        expected_request = PSIdentityTargetContractApprovalRequestV1.create(
            scope_snapshot, evidence_snapshot,
            target_structure_ref=request.target_structure_ref,
            requester_ref=request.requester_ref,
            now=requested_at,
            ttl=expires_at - requested_at,
            reason_codes=request.reason_codes,
        )
        if (
            request.target_structure_ref not in (
                scope_snapshot.identity_target_refs or (scope_snapshot.target_ref,)
            )
            or expected_request != request
        ):
            raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_RENEWAL_REQUEST_BINDING_INVALID")
        return request

    def _load_journal_identity_proofs(
        self, journal: Any, scope_snapshot: OpenDomainScopeSnapshot, *,
        now: datetime, allow_partial: bool = False,
    ) -> tuple[LocalProofRecord, ...]:
        raw = _latest_versioned_payload(journal.payload, "identity_proofs")
        if not isinstance(raw, list):
            raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_IDENTITY_PROOFS_MISSING")
        proofs = tuple(_local_proof_from_payload(item) for item in raw)
        targets = tuple(sorted(
            scope_snapshot.identity_target_refs or (scope_snapshot.target_ref,)
        ))
        actual_targets = tuple(sorted(proof.instance_ref for proof in proofs))
        coverage_valid = (
            set(actual_targets).issubset(set(targets))
            if allow_partial else actual_targets == targets
        )
        if (
            len(actual_targets) != len(set(actual_targets))
            or len({proof.proof_ref for proof in proofs}) != len(proofs)
            or not coverage_valid
            or any(proof.proof_kind is not ProofKind.STRUCTURAL_IDENTITY for proof in proofs)
        ):
            raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_IDENTITY_PROOF_COVERAGE_INVALID")
        for proof in proofs:
            expected_identity_scope = scope_snapshot.to_identity_local_scope(
                proof.instance_ref,
            )
            if proof.scope.scope_digest != expected_identity_scope.scope_digest:
                raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_IDENTITY_SCOPE_BINDING_INVALID")
            self._verify_journal_identity_proof(proof, scope_snapshot, journal, now=now)
        return tuple(sorted(proofs, key=lambda proof: proof.proof_ref))

    def _load_journal_identity_bindings(
        self, journal: Any, proofs: tuple[LocalProofRecord, ...],
        scope_snapshot: OpenDomainScopeSnapshot, *, now: datetime,
        evidence_snapshot: EvidenceStoreSnapshot | None = None,
        allow_partial: bool = False,
    ) -> tuple[PIdIdentityProofBinding, ...]:
        raw = _latest_versioned_payload(journal.payload, "identity_bindings")
        if not isinstance(raw, list):
            raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_BINDINGS_MISSING")
        try:
            bindings = tuple(PIdIdentityProofBinding(**item) for item in raw)
        except (TypeError, ValueError):
            raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_BINDINGS_INVALID") from None
        if (
            any(binding.validate() for binding in bindings)
            or tuple(sorted(item.target_structure_ref for item in bindings))
                != tuple(sorted(item.instance_ref for item in proofs))
            or len({item.target_structure_ref for item in bindings}) != len(bindings)
            or (
                not allow_partial
                and tuple(sorted(item.target_structure_ref for item in bindings))
                    != tuple(sorted(
                        scope_snapshot.identity_target_refs or (scope_snapshot.target_ref,)
                    ))
            )
        ):
            raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_BINDINGS_INVALID")
        proof_by_target = {proof.instance_ref: proof for proof in proofs}
        for binding in bindings:
            proof = proof_by_target.get(binding.target_structure_ref)
            if (
                proof is None
                or binding.proof_ref != proof.proof_ref
                or binding.certificate_digest != proof.certificate_digest
                or binding.scope_digest != proof.scope.scope_digest
                or binding.checker_version != proof.checker_version
            ):
                raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_BINDING_MISMATCH")
            if self.require_p_id_compositional_certificate and not binding.compositional_certificate_digest:
                raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_COMPOSITION_REQUIRED")
            if binding.compositional_certificate_digest:
                if self.proof_certificate_store is None:
                    raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_COMPOSITION_STORE_MISSING")
                if self.proof_certificate_store.verify_integrity() is not True:
                    raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_COMPOSITION_STORE_INTEGRITY_FAILED")
                certificate = self.proof_certificate_store.get(
                    binding.compositional_certificate_digest,
                )
                if (
                    not isinstance(certificate, ProofCertificateV2)
                    or certificate.validate()
                    or certificate.certificate_digest != binding.compositional_certificate_digest
                    or certificate.proof_ref != binding.compositional_proof_ref
                    or certificate.scope_digest != proof.scope.scope_digest
                ):
                    raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_COMPOSITION_CERTIFICATE_INVALID")
                root_node = next(
                    (node for node in certificate.nodes
                     if node.node_ref == certificate.root_node_ref),
                    None,
                )
                if root_node is None or root_node.node_kind != "P_ID_IDENTITY":
                    raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_COMPOSITION_NODE_MISSING")
                assignment = root_node.output_structure.get("assignment", {})
                identity_record = self.identity_reducer.record_store.get(binding.receipt_ref)
                receipt = getattr(identity_record, "receipt", None)
                record_issues = (
                    identity_record.validate()
                    if callable(getattr(identity_record, "validate", None)) else
                    ("OPEN_DOMAIN_RUN_JOURNAL_P_ID_RECORD_INVALID",)
                )
                if (
                    record_issues or receipt is None
                    or getattr(identity_record, "tenant_ref", None) != scope_snapshot.tenant_ref
                    or receipt.receipt_ref != binding.receipt_ref
                    or receipt.certificate_digest != binding.certificate_digest
                    or receipt.identity_contract_ref != binding.identity_contract_ref
                    or receipt.target_structure_ref != binding.target_structure_ref
                ):
                    raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_COMPOSITION_IDENTITY_RECORD_INVALID")
                if (
                    assignment.get("identity_proof_ref") != binding.proof_ref
                    or assignment.get("target_structure_ref") != binding.target_structure_ref
                    or assignment.get("identity_contract_ref") != binding.identity_contract_ref
                    or assignment.get("receipt_ref") != binding.receipt_ref
                    or assignment.get("certificate_ref") != binding.certificate_ref
                    or assignment.get("certificate_digest") != binding.certificate_digest
                    or assignment.get("projection_digest") != receipt.projection_digest
                    or assignment.get("scope_digest") != binding.scope_digest
                    or assignment.get("source_evidence_snapshot_digest") != receipt.source_evidence_snapshot_digest
                    or assignment.get("scope_evidence_snapshot_digest") != receipt.scope_evidence_snapshot_digest
                    or assignment.get("rule_snapshot_ref") != receipt.rule_snapshot_ref
                    or assignment.get("rule_snapshot_digest") != receipt.rule_snapshot_digest
                    or assignment.get("candidate_language_digest") != receipt.candidate_language_digest
                    or assignment.get("checker_version") != binding.checker_version
                    or tuple(root_node.evidence_refs)
                        != tuple(identity_record.certificate_payload.get("evidence_refs", ()))
                ):
                    raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_COMPOSITION_BINDING_MISMATCH")
                frozen_snapshot = evidence_snapshot
                if frozen_snapshot is None:
                    raw_frozen_snapshot = journal.payload.get("identity_evidence_snapshot")
                    if raw_frozen_snapshot is not None:
                        frozen_snapshot = _evidence_snapshot_from_payload(raw_frozen_snapshot)
                    else:
                        frozen_snapshot = self.evidence_store.snapshot_for_claims(
                            tuple(sorted(set(scope_snapshot.claim_refs))),
                            scope_snapshot.scope_id, now=now,
                        )
                frozen_digest = journal.payload.get(
                    "identity_evidence_snapshot_digest",
                    journal.payload.get("input_evidence_snapshot_digest"),
                )
                if (
                    not isinstance(frozen_snapshot, EvidenceStoreSnapshot)
                    or frozen_snapshot.snapshot_digest != frozen_digest
                ):
                    raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_COMPOSITION_FROZEN_SNAPSHOT_INVALID")
                target_claims = tuple(sorted(
                    (
                        claim for claim in frozen_snapshot.claims
                        if claim.subject_ref == binding.target_structure_ref
                        and claim.scope_id == scope_snapshot.scope_id
                        and claim.claim_id in scope_snapshot.claim_refs
                    ),
                    key=lambda claim: claim.claim_id,
                ))
                if not target_claims or root_node.claim_ref != target_claims[0].claim_id:
                    raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_P_ID_COMPOSITION_CLAIM_MISSING")
                verification = PIdIdentityProofNodeVerifier(self.identity_reducer).verify_node(
                    root_node, scope_snapshot=scope_snapshot,
                    evidence_snapshot=frozen_snapshot, claim=target_claims[0], now=now,
                )
                if verification.status != "PASS":
                    raise ValueError(
                        "OPEN_DOMAIN_RUN_JOURNAL_P_ID_COMPOSITION_REPLAY_FAILED|"
                        + "|".join(verification.issues)
                    )
        return tuple(sorted(bindings, key=lambda item: item.target_structure_ref))

    def run_scoped(
        self, request: OpenDomainRequest, scope_snapshot: OpenDomainScopeSnapshot,
        *, tenant_ref: str, proofs: tuple[LocalProofRecord, ...] = (),
        now: datetime | None = None,
    ) -> OpenDomainRunResult:
        """Run in a frozen three-axis scope and durably journal every saga phase."""
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("OPEN_DOMAIN_NOW_MUST_BE_TIMEZONE_AWARE")
        if not isinstance(proofs, tuple) or any(not isinstance(proof, LocalProofRecord) for proof in proofs):
            raise ValueError("OPEN_DOMAIN_PROOF_RECORDS_INVALID")
        if (
            isinstance(scope_snapshot, OpenDomainScopeSnapshot)
            and not scope_snapshot.identity_lock_required
            and any(proof.proof_kind is ProofKind.STRUCTURAL_IDENTITY for proof in proofs)
        ):
            raise ValueError("OPEN_DOMAIN_P_ID_PROOFS_REQUIRE_IDENTITY_LOCK_SCOPE")
        if not isinstance(request, OpenDomainRequest) or not isinstance(request.claim, ClaimRecord):
            raise ValueError("OPEN_DOMAIN_REQUEST_INVALID")
        if not isinstance(scope_snapshot, OpenDomainScopeSnapshot):
            raise ValueError("OPEN_DOMAIN_SCOPE_SNAPSHOT_INVALID")
        issues = scope_snapshot.validate()
        if issues:
            raise ValueError("OPEN_DOMAIN_SCOPE_SNAPSHOT_INVALID|" + "|".join(issues))
        if scope_snapshot.scope_id != request.scope_id or request.claim.scope_id != request.scope_id:
            raise ValueError("OPEN_DOMAIN_SCOPE_ID_MISMATCH")
        if scope_snapshot.claim_ref != request.claim.claim_id:
            raise ValueError("OPEN_DOMAIN_CLAIM_MISMATCH")
        if not isinstance(tenant_ref, str) or tenant_ref != scope_snapshot.tenant_ref:
            raise ValueError("OPEN_DOMAIN_TENANT_MISMATCH")
        if self.require_durable_journal and self.run_store is None:
            raise ValueError("OPEN_DOMAIN_DURABLE_RUN_STORE_REQUIRED")
        if scope_snapshot.target_ref != request.claim.subject_ref:
            raise ValueError("OPEN_DOMAIN_TARGET_MISMATCH")
        if scope_snapshot.semantic_domain.semantic_version != request.claim.semantics_version:
            raise ValueError("OPEN_DOMAIN_SEMANTIC_VERSION_MISMATCH")
        if not any(
            binding.semantic_ref == request.claim.predicate_ref and binding.kind == "PREDICATE"
            for binding in scope_snapshot.semantic_domain.bindings
        ):
            raise ValueError("OPEN_DOMAIN_PREDICATE_OUTSIDE_SEMANTIC_DOMAIN")
        object_refs = {entry.object_ref for entry in scope_snapshot.object_domain.entries}
        if request.claim.subject_ref not in object_refs:
            raise ValueError("OPEN_DOMAIN_TARGET_OUTSIDE_OBJECT_DOMAIN")

        # Freeze and authenticate the evidence snapshot before deriving any P_id
        # proof or beginning the durable saga. This makes the identity proof part
        # of the idempotency digest and prevents post-admission evidence drift.
        input_snapshot = self.evidence_store.snapshot(now=now)
        evidence_tenant_ref = getattr(input_snapshot, "tenant_ref", "")
        if (
            evidence_tenant_ref and evidence_tenant_ref != scope_snapshot.tenant_ref
        ) or (
            callable(getattr(self.evidence_store, "tenant_context", None))
            and evidence_tenant_ref != scope_snapshot.tenant_ref
        ):
            raise ValueError("OPEN_DOMAIN_EVIDENCE_TENANT_MISMATCH")
        input_claim_ids = {
            item.claim_id for item in input_snapshot.claims
            if item.scope_id == request.scope_id
        }
        if not set(scope_snapshot.claim_refs).issubset(input_claim_ids):
            raise ValueError("OPEN_DOMAIN_CLAIM_NOT_IN_INPUT_EVIDENCE_SNAPSHOT")
        input_evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
            input_snapshot, claim_ids=scope_snapshot.claim_refs, scope_id=request.scope_id
        )
        if scope_snapshot.evidence_domain.snapshot_ref != input_evidence_domain.snapshot_ref:
            replay_record = (
                self.run_store.get(request.request_id)
                if self.run_store is not None else None
            )
            if replay_record is None or replay_record.state not in {
                "EVIDENCE_PREPARED", "EVIDENCE_APPENDED", "ADMISSION_COMPLETE",
                "SCOPE_PLANNED", "SCOPE_COMMITTED", "COMPLETED",
            }:
                raise ValueError("OPEN_DOMAIN_INPUT_EVIDENCE_SNAPSHOT_MISMATCH")
            # A scope expansion can commit after the evidence append but before
            # the journal advances. On replay, accept only the original frozen
            # evidence baseline plus evidence IDs explicitly journaled for this
            # run; never accept unrelated additions or mutation of baseline data.
            self._verify_scoped_evidence_replay_snapshot(
                replay_record, scope_snapshot, request, evidence_snapshot=input_snapshot,
                now=now,
            )
        initial_local_assessment = None
        if scope_snapshot.scope_mode is OpenDomainScopeMode.TEMPORARY_LOCAL:
            initial_local_assessment = assess_temporary_local_ontology(
                scope_snapshot, input_snapshot,
                evidence_verifier=self.evidence_store.verifier,
                revocation_verifier=getattr(self.evidence_store, "revocation_verifier", None),
                now=now,
            )
            if initial_local_assessment.decision != "STABLE_WITHIN_LOCAL_SCOPE":
                raise ValueError(
                    "OPEN_DOMAIN_TEMPORARY_LOCAL_" + initial_local_assessment.decision
                    + "|" + initial_local_assessment.assessment_digest
                )
        frozen_input_evidence_snapshot_digest = input_snapshot.snapshot_digest
        identity_input_snapshot = None
        identity_evidence_snapshot_digest = ""
        if scope_snapshot.identity_lock_required:
            if self.identity_reducer is None:
                raise ValueError("OPEN_DOMAIN_P_ID_REDUCER_REQUIRED")
            identity_claim_refs = tuple(sorted(set(scope_snapshot.claim_refs)))
            identity_input_snapshot = self.evidence_store.snapshot_for_claims(
                identity_claim_refs, scope_snapshot.scope_id, now=now,
            )
            identity_evidence_snapshot_digest = identity_input_snapshot.snapshot_digest
        journal_request_digest = ""
        existing_journal = None
        pending_renewal_request = None
        if self.run_store is not None:
            run_store_tenant = getattr(self.run_store, "tenant_context", None)
            if callable(run_store_tenant) and run_store_tenant() != tenant_ref:
                raise ValueError("OPEN_DOMAIN_RUN_STORE_TENANT_CONTEXT_MISMATCH")
            existing_journal = self.run_store.get(request.request_id)
            if existing_journal is not None and existing_journal.state != "PREPARED":
                persisted_input_digest = existing_journal.payload.get(
                    "input_evidence_snapshot_digest",
                )
                if (
                    not isinstance(persisted_input_digest, str)
                    or len(persisted_input_digest) != 64
                    or any(ch not in "0123456789abcdef" for ch in persisted_input_digest)
                ):
                    raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_INPUT_EVIDENCE_DIGEST_MISSING")
                frozen_input_evidence_snapshot_digest = persisted_input_digest
                if scope_snapshot.identity_lock_required:
                    persisted_identity_digest = existing_journal.payload.get(
                        "identity_evidence_snapshot_digest",
                        persisted_input_digest,
                    )
                    if (
                        not isinstance(persisted_identity_digest, str)
                        or len(persisted_identity_digest) != 64
                        or any(ch not in "0123456789abcdef" for ch in persisted_identity_digest)
                    ):
                        raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_IDENTITY_EVIDENCE_DIGEST_MISSING")
                    identity_evidence_snapshot_digest = persisted_identity_digest
                    raw_identity_snapshot = existing_journal.payload.get(
                        "identity_evidence_snapshot",
                    )
                    if raw_identity_snapshot is not None:
                        identity_input_snapshot = _evidence_snapshot_from_payload(
                            raw_identity_snapshot,
                        )
                        if identity_input_snapshot.snapshot_digest != persisted_identity_digest:
                            raise ValueError(
                                "OPEN_DOMAIN_RUN_JOURNAL_IDENTITY_EVIDENCE_SNAPSHOT_MISMATCH"
                            )
                    elif (
                        identity_input_snapshot is None
                        or identity_input_snapshot.snapshot_digest != persisted_identity_digest
                    ):
                        raise ValueError(
                            "OPEN_DOMAIN_RUN_JOURNAL_IDENTITY_EVIDENCE_SNAPSHOT_MISSING"
                        )
            journal_request_digest = digest({
                "request": asdict(request),
                "tenant_ref": tenant_ref,
                "input_scope_digest": scope_snapshot.scope_digest,
                "input_evidence_snapshot_digest": frozen_input_evidence_snapshot_digest,
                "identity_evidence_snapshot_digest": identity_evidence_snapshot_digest,
                "proofs": [
                    _to_jsonable(proof) for proof in proofs
                    if proof.proof_kind is not ProofKind.STRUCTURAL_IDENTITY
                ],
            })
            begin_with_scope_snapshot = getattr(
                self.run_store, "begin_with_scope_snapshot", None,
            )
            scope_snapshot_journaled = callable(begin_with_scope_snapshot)
            if existing_journal is None:
                if scope_snapshot_journaled:
                    existing_journal = begin_with_scope_snapshot(
                        request.request_id,
                        request.scope_id,
                        journal_request_digest,
                        input_scope_snapshot=scope_snapshot,
                        now=now,
                    )
                else:
                    existing_journal = self.run_store.begin(
                        request.request_id,
                        request.scope_id,
                        journal_request_digest,
                        now=now,
                    )
            elif existing_journal.request_digest != journal_request_digest:
                raise ValueError("OPEN_DOMAIN_RUN_IDEMPOTENCY_DIGEST_CONFLICT")
            if existing_journal is not None and scope_snapshot_journaled:
                persisted_scope_digest = existing_journal.payload.get(
                    "input_scope_snapshot_digest",
                )
                if (
                    persisted_scope_digest
                    and persisted_scope_digest != scope_snapshot.scope_digest
                ):
                    raise ValueError("OPEN_DOMAIN_RUN_INPUT_SCOPE_SNAPSHOT_MISMATCH")
                if (
                    not persisted_scope_digest
                    and existing_journal.state not in {
                        "SCOPE_COMMITTED", "REVALIDATION_ENQUEUED", "COMPLETED",
                        "IDENTITY_BLOCKED", "IDENTITY_RENEWAL_PENDING",
                    }
                ):
                    raise ValueError("OPEN_DOMAIN_RUN_INPUT_SCOPE_SNAPSHOT_MISSING")
            if existing_journal.state == "IDENTITY_BLOCKED":
                blocked_payload = existing_journal.payload.get("run_result")
                if (
                    not isinstance(blocked_payload, dict)
                    or digest(blocked_payload) != existing_journal.payload.get("result_digest")
                ):
                    raise ValueError("OPEN_DOMAIN_P_ID_BLOCKED_RESULT_DIGEST_MISMATCH")
                blocked_result = _run_result_from_payload(blocked_payload)
                if (
                    blocked_result.request_id != request.request_id
                    or blocked_result.claim_id != request.claim.claim_id
                    or blocked_result.scope_id != request.scope_id
                    or blocked_result.input_scope_digest != scope_snapshot.scope_digest
                    or blocked_result.identity_lock_status not in {
                        "INCONCLUSIVE", "REJECTED", "BOUNDED_ONLY",
                        "NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE", "CONTRACT_RENEWAL_REQUIRED",
                    }
                ):
                    raise ValueError("OPEN_DOMAIN_P_ID_BLOCKED_RESULT_BINDING_MISMATCH")
                return blocked_result
        if (
            existing_journal is not None
            and existing_journal.state == "IDENTITY_RENEWAL_PENDING"
        ):
            raw_pending_result = _latest_versioned_payload(
                existing_journal.payload, "run_result",
            )
            pending_result_digest = _latest_versioned_payload(
                existing_journal.payload, "result_digest",
            )
            if (
                not isinstance(raw_pending_result, dict)
                or digest(raw_pending_result) != pending_result_digest
            ):
                raise ValueError("OPEN_DOMAIN_P_ID_RENEWAL_RESULT_DIGEST_MISMATCH")
            pending_result = _run_result_from_payload(raw_pending_result)
            pending_renewal_request = self._load_journal_identity_renewal_request(
                existing_journal, scope_snapshot,
                evidence_snapshot=identity_input_snapshot,
            )
            if (
                pending_result.request_id != request.request_id
                or pending_result.claim_id != request.claim.claim_id
                or pending_result.scope_id != request.scope_id
                or pending_result.identity_lock_status != "PENDING_AUTHORITY_APPROVAL"
                or pending_result.identity_renewal_request_ref != pending_renewal_request.request_ref
                or pending_result.identity_renewal_request_digest != pending_renewal_request.request_digest
            ):
                raise ValueError("OPEN_DOMAIN_P_ID_RENEWAL_RESULT_BINDING_MISMATCH")
            request_expires = datetime.fromisoformat(
                pending_renewal_request.expires_at.replace("Z", "+00:00")
            )
            if request_expires.tzinfo is None:
                raise ValueError("OPEN_DOMAIN_P_ID_RENEWAL_REQUEST_TIME_INVALID")
            contract_available = False
            if now < request_expires:
                availability_check = getattr(
                    self.identity_reducer, "has_current_contract", None,
                )
                if not callable(availability_check):
                    raise ValueError("OPEN_DOMAIN_P_ID_RENEWAL_AVAILABILITY_CHECK_REQUIRED")
                contract_available = availability_check(
                    scope_snapshot, identity_input_snapshot,
                    target_structure_ref=pending_renewal_request.target_structure_ref,
                    now=now,
                )
                if not contract_available:
                    return pending_result
            next_version = existing_journal.version + 1
            existing_journal = self.run_store.advance(
                request.request_id,
                expected_version=existing_journal.version,
                new_state="PREPARED",
                payload_delta={
                    f"identity_reduction_started_at_v{next_version}": now.isoformat(),
                },
                now=now,
            )
        if (
            existing_journal is not None
            and pending_renewal_request is None
            and _latest_versioned_payload(
                existing_journal.payload, "identity_renewal_request",
            ) is not None
        ):
            pending_renewal_request = self._load_journal_identity_renewal_request(
                existing_journal, scope_snapshot,
                evidence_snapshot=identity_input_snapshot,
            )
        identity_proofs: tuple[LocalProofRecord, ...] = ()
        identity_bindings: tuple[PIdIdentityProofBinding, ...] = ()
        if scope_snapshot.identity_lock_required:
            if self.identity_reducer is None:
                raise ValueError("OPEN_DOMAIN_P_ID_REDUCER_REQUIRED")
            identity_targets = tuple(sorted(
                scope_snapshot.identity_target_refs or (scope_snapshot.target_ref,)
            ))
            resume_identity_renewal = (
                existing_journal is not None
                and _latest_versioned_payload(
                    existing_journal.payload, "identity_renewal_request",
                ) is not None
            )
            if existing_journal is not None and existing_journal.state != "PREPARED":
                identity_proofs = self._load_journal_identity_proofs(
                    existing_journal, scope_snapshot, now=now,
                )
                identity_bindings = self._load_journal_identity_bindings(
                    existing_journal, identity_proofs, scope_snapshot, now=now,
                    evidence_snapshot=identity_input_snapshot,
                )
            else:
                if resume_identity_renewal:
                    identity_proofs = self._load_journal_identity_proofs(
                        existing_journal, scope_snapshot, now=now, allow_partial=True,
                    )
                    identity_bindings = self._load_journal_identity_bindings(
                        existing_journal, identity_proofs, scope_snapshot, now=now,
                        evidence_snapshot=identity_input_snapshot, allow_partial=True,
                    )
                identity_now = now
                if existing_journal is not None:
                    stored_identity_now = _latest_versioned_payload(
                        existing_journal.payload, "identity_reduction_started_at",
                    )
                    if isinstance(stored_identity_now, str) and stored_identity_now:
                        try:
                            identity_now = datetime.fromisoformat(
                                stored_identity_now.replace("Z", "+00:00")
                            )
                        except ValueError:
                            raise ValueError("OPEN_DOMAIN_P_ID_REDUCTION_TIME_INVALID") from None
                    else:
                        created_at = getattr(existing_journal, "created_at", None)
                        if isinstance(created_at, str) and created_at:
                            try:
                                identity_now = datetime.fromisoformat(
                                    created_at.replace("Z", "+00:00")
                                )
                            except ValueError:
                                raise ValueError("OPEN_DOMAIN_RUN_CREATED_AT_INVALID") from None
                        elif self.require_durable_journal:
                            raise ValueError("OPEN_DOMAIN_RUN_CREATED_AT_REQUIRED_FOR_P_ID_RECOVERY")
                    if identity_now.tzinfo is None:
                        raise ValueError("OPEN_DOMAIN_RUN_CREATED_AT_MUST_BE_AWARE")
                derived_identity_proofs = list(identity_proofs)
                derived_identity_bindings = list(identity_bindings)
                covered_identity_targets = {
                    proof.instance_ref for proof in derived_identity_proofs
                }
                for identity_target_ref in identity_targets:
                    if identity_target_ref in covered_identity_targets:
                        continue
                    identity_result = self.identity_reducer.reduce(
                        scope_snapshot, identity_input_snapshot,
                        target_structure_ref=identity_target_ref, now=identity_now,
                    )
                    if (
                        getattr(identity_result, "scope_digest", "")
                            != scope_snapshot.to_identity_local_scope(
                                identity_target_ref,
                            ).scope_digest
                        or getattr(
                            identity_result, "target_structure_ref", identity_target_ref,
                        ) != identity_target_ref
                    ):
                        raise ValueError("OPEN_DOMAIN_P_ID_RESULT_SCOPE_BINDING_INVALID")
                    if not getattr(identity_result, "locked", False):
                        status = getattr(identity_result, "status", "INCONCLUSIVE")
                        issues = tuple(sorted(set(
                            str(item) for item in getattr(identity_result, "issues", ())
                            if isinstance(item, str) and item.strip()
                        )))
                        renewal_request = getattr(
                            identity_result, "contract_renewal_request", None,
                        )
                        renewal_required = (
                            status == "CONTRACT_RENEWAL_REQUIRED"
                            or "P_ID_CONTRACT_RENEWAL_REQUIRED" in issues
                            or renewal_request is not None
                        )
                        if renewal_required:
                            if self.run_store is None:
                                raise ValueError(
                                    "OPEN_DOMAIN_P_ID_RENEWAL_DURABLE_JOURNAL_REQUIRED"
                                )
                            if renewal_request is not None and (
                                not isinstance(
                                    renewal_request, PSIdentityTargetContractRenewalRequest,
                                )
                                or renewal_request.validate()
                                or renewal_request.tenant_ref != tenant_ref
                                or renewal_request.scope_id != scope_snapshot.scope_id
                                or renewal_request.target_structure_ref != identity_target_ref
                                or (
                                    "P_ID_TARGET_CONTRACT_RENEWAL_REQUIRED:"
                                    + renewal_request.request_ref
                                ) not in issues
                            ):
                                raise ValueError(
                                    "OPEN_DOMAIN_P_ID_CONTRACT_RENEWAL_REQUEST_BINDING_INVALID"
                                )
                            reusable_request = pending_renewal_request
                            if (
                                reusable_request is None
                                or reusable_request.target_structure_ref != identity_target_ref
                                or reusable_request.scope_digest != scope_snapshot.to_identity_local_scope(
                                    identity_target_ref,
                                ).scope_digest
                                or reusable_request.source_evidence_snapshot_digest
                                    != identity_input_snapshot.snapshot_digest
                                or datetime.fromisoformat(
                                    reusable_request.expires_at.replace("Z", "+00:00")
                                ) <= now
                            ):
                                reusable_request = PSIdentityTargetContractApprovalRequestV1.create(
                                    scope_snapshot, identity_input_snapshot,
                                    target_structure_ref=identity_target_ref,
                                    requester_ref="service:open-domain-pipeline",
                                    now=now,
                                )
                            issues = tuple(sorted(set(
                                (*issues, "P_ID_CONTRACT_RENEWAL_REQUIRED")
                            )))
                            pending_result = OpenDomainRunResult(
                                request.request_id,
                                request.claim.claim_id,
                                request.scope_id,
                                (),
                                now.isoformat(),
                                frozen_input_evidence_snapshot_digest,
                                input_scope_digest=scope_snapshot.scope_digest,
                                result_scope_digest=scope_snapshot.scope_digest,
                                overall_status="IDENTITY_PENDING_AUTHORITY_APPROVAL",
                                identity_lock_status="PENDING_AUTHORITY_APPROVAL",
                                identity_bindings=tuple(sorted(
                                    derived_identity_bindings,
                                    key=lambda binding: binding.target_structure_ref,
                                )),
                                identity_issues=issues,
                                identity_ps_status="INCONCLUSIVE",
                                identity_checker_status=str(
                                    getattr(identity_result, "checker_status", ""),
                                ),
                                identity_renewal_request_ref=reusable_request.request_ref,
                                identity_renewal_request_digest=reusable_request.request_digest,
                                identity_renewal_request=reusable_request,
                            )
                            journal = self.run_store.get(request.request_id)
                            if journal is None or journal.state != "PREPARED":
                                raise ValueError("OPEN_DOMAIN_P_ID_RENEWAL_JOURNAL_STATE_INVALID")
                            next_version = journal.version + 1
                            result_payload = _run_result_to_payload(pending_result)
                            payload_delta = {
                                "input_evidence_snapshot_digest": frozen_input_evidence_snapshot_digest,
                                "identity_evidence_snapshot_digest": identity_evidence_snapshot_digest,
                                "identity_evidence_snapshot": (
                                    _evidence_snapshot_to_payload(identity_input_snapshot)
                                    if identity_input_snapshot is not None else None
                                ),
                                f"identity_proofs_v{next_version}": [
                                    _to_jsonable(proof) for proof in derived_identity_proofs
                                ],
                                f"identity_bindings_v{next_version}": [
                                    _to_jsonable(binding) for binding in derived_identity_bindings
                                ],
                                f"identity_renewal_request_v{next_version}": reusable_request.to_payload(),
                                f"identity_renewal_request_ref_v{next_version}": reusable_request.request_ref,
                                f"identity_renewal_request_digest_v{next_version}": reusable_request.request_digest,
                                f"identity_renewal_request_target_ref_v{next_version}": identity_target_ref,
                                f"identity_renewal_request_status_v{next_version}": "PENDING_AUTHORITY_APPROVAL",
                                f"run_result_v{next_version}": result_payload,
                                f"result_digest_v{next_version}": digest(result_payload),
                            }
                            self.run_store.advance(
                                request.request_id,
                                expected_version=journal.version,
                                new_state="IDENTITY_RENEWAL_PENDING",
                                payload_delta=payload_delta,
                                now=now,
                            )
                            return pending_result

                        if (
                            status == "INCONCLUSIVE"
                            and getattr(identity_result, "ps_status", "") == "SEARCH_INCOMPLETE"
                        ):
                            # The provider could not complete this attempt before
                            # producing a durable proposal batch. This is not a
                            # negative identity judgment. Leave PREPARED intact so
                            # the exact frozen request/scope can be retried. A
                            # persisted partial batch is BOUNDED_ONLY and remains
                            # terminal for this run until an explicit refresh path
                            # exists; never silently replace its replay evidence.
                            return OpenDomainRunResult(
                                request.request_id,
                                request.claim.claim_id,
                                request.scope_id,
                                (),
                                identity_now.isoformat(),
                                frozen_input_evidence_snapshot_digest,
                                input_scope_digest=scope_snapshot.scope_digest,
                                result_scope_digest=scope_snapshot.scope_digest,
                                overall_status="IDENTITY_SEARCH_INCOMPLETE_RETRYABLE",
                                identity_lock_status="SEARCH_INCOMPLETE",
                                identity_bindings=tuple(sorted(
                                    derived_identity_bindings,
                                    key=lambda binding: binding.target_structure_ref,
                                )),
                                identity_issues=issues,
                                identity_ps_status="SEARCH_INCOMPLETE",
                                identity_checker_status=str(
                                    getattr(identity_result, "checker_status", ""),
                                ),
                            )
                        allowed_failure_statuses = {
                            "INCONCLUSIVE", "REJECTED", "BOUNDED_ONLY",
                            "NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE",
                        }
                        if status not in allowed_failure_statuses:
                            status = "REJECTED"
                        if not issues:
                            issues = ("P_ID_IDENTITY_LOCK_NOT_ESTABLISHED",)
                        blocked_result = OpenDomainRunResult(
                            request.request_id,
                            request.claim.claim_id,
                            request.scope_id,
                            (),
                            identity_now.isoformat(),
                            frozen_input_evidence_snapshot_digest,
                            input_scope_digest=scope_snapshot.scope_digest,
                            result_scope_digest=scope_snapshot.scope_digest,
                            overall_status="IDENTITY_" + status,
                            identity_lock_status=status,
                            identity_issues=issues,
                            identity_ps_status=str(getattr(identity_result, "ps_status", "")),
                            identity_checker_status=str(getattr(identity_result, "checker_status", "")),
                        )
                        if self.run_store is not None:
                            journal = self.run_store.get(request.request_id)
                            if journal is None or journal.state != "PREPARED":
                                raise ValueError("OPEN_DOMAIN_P_ID_BLOCKED_JOURNAL_STATE_INVALID")
                            result_payload = _run_result_to_payload(blocked_result)
                            self.run_store.advance(
                                request.request_id,
                                expected_version=journal.version,
                                new_state="IDENTITY_BLOCKED",
                                payload_delta={
                                    "input_evidence_snapshot_digest": frozen_input_evidence_snapshot_digest,
                                    "identity_evidence_snapshot_digest": identity_evidence_snapshot_digest,
                                    "identity_evidence_snapshot": (
                                        _evidence_snapshot_to_payload(identity_input_snapshot)
                                        if identity_input_snapshot is not None else None
                                    ),
                                    "identity_blocked_target_ref": identity_target_ref,
                                    "identity_blocked_status": status,
                                    "run_result": result_payload,
                                    "result_digest": digest(result_payload),
                                },
                                now=now,
                            )
                        return blocked_result
                    identity_proof = getattr(identity_result, "proof_record", None)
                    receipt = getattr(identity_result, "receipt", None)
                    expected_identity_scope = scope_snapshot.to_identity_local_scope(
                        identity_target_ref,
                    )
                    if (
                        not isinstance(identity_proof, LocalProofRecord)
                        or identity_proof.proof_kind is not ProofKind.STRUCTURAL_IDENTITY
                        or identity_proof.instance_ref != identity_target_ref
                        or identity_proof.scope.scope_digest != expected_identity_scope.scope_digest
                        or identity_result.scope_digest != expected_identity_scope.scope_digest
                        or receipt is None
                        or receipt.scope_digest != expected_identity_scope.scope_digest
                        or receipt.target_structure_ref != identity_target_ref
                        or not getattr(receipt, "identity_contract_ref", "")
                        or identity_proof.certificate_digest != receipt.certificate_digest
                        or identity_proof.checker_version != receipt.checker_version
                        or identity_proof.proof_ref != "proof:p-id:" + receipt.receipt_ref.rsplit(":", 1)[-1]
                    ):
                        raise ValueError("OPEN_DOMAIN_P_ID_PROOF_BINDING_INVALID")
                    if getattr(receipt, "expires_at", ""):
                        expires_at = datetime.fromisoformat(
                            receipt.expires_at.replace("Z", "+00:00")
                        )
                        if expires_at.tzinfo is None or expires_at <= now:
                            raise ValueError("OPEN_DOMAIN_P_ID_RECEIPT_EXPIRED")
                    existing_identity_proof = next(
                        (proof for proof in proofs if proof.proof_ref == identity_proof.proof_ref),
                        None,
                    )
                    if existing_identity_proof is not None and existing_identity_proof != identity_proof:
                        raise ValueError("OPEN_DOMAIN_P_ID_PROOF_IMMUTABLE_CONFLICT")
                    derived_identity_proofs.append(identity_proof)
                    identity_binding = self._build_p_id_compositional_binding(
                        scope_snapshot=scope_snapshot,
                        evidence_snapshot=identity_input_snapshot,
                        proof=identity_proof,
                        receipt=receipt,
                        now=now,
                    )
                    if identity_binding.validate():
                        raise ValueError(
                            "OPEN_DOMAIN_P_ID_RESULT_BINDING_INVALID|"
                            + "|".join(identity_binding.validate())
                        )
                    derived_identity_bindings.append(identity_binding)
                identity_proofs = tuple(sorted(
                    derived_identity_proofs, key=lambda proof: proof.proof_ref,
                ))
                identity_bindings = tuple(sorted(
                    derived_identity_bindings,
                    key=lambda binding: binding.target_structure_ref,
                ))
            proof_map = {proof.proof_ref: proof for proof in proofs}
            for identity_proof in identity_proofs:
                previous = proof_map.get(identity_proof.proof_ref)
                if previous is not None and previous != identity_proof:
                    raise ValueError("OPEN_DOMAIN_P_ID_PROOF_IMMUTABLE_CONFLICT")
                proof_map[identity_proof.proof_ref] = identity_proof
            proofs = tuple(proof_map[key] for key in sorted(proof_map))

        identity_proofs = tuple(sorted(
            (
                proof for proof in proofs
                if proof.proof_kind is ProofKind.STRUCTURAL_IDENTITY
            ),
            key=lambda proof: proof.proof_ref,
        ))
        if scope_snapshot.identity_lock_required:
            identity_targets = tuple(sorted(
                scope_snapshot.identity_target_refs or (scope_snapshot.target_ref,)
            ))
            actual_identity_targets = tuple(sorted(
                proof.instance_ref for proof in identity_proofs
            ))
            if (
                len(actual_identity_targets) != len(set(actual_identity_targets))
                or actual_identity_targets != identity_targets
                or tuple(sorted(item.target_structure_ref for item in identity_bindings))
                    != identity_targets
            ):
                raise ValueError("OPEN_DOMAIN_P_ID_PROOF_TARGET_COVERAGE_INVALID")
        elif identity_proofs or identity_bindings:
            raise ValueError("OPEN_DOMAIN_P_ID_PROOFS_REQUIRE_IDENTITY_LOCK_SCOPE")

        input_local_scope = scope_snapshot.to_local_scope()
        for proof in proofs:
            proof_issues = proof.validate()
            if proof_issues:
                raise ValueError("OPEN_DOMAIN_PROOF_RECORD_INVALID|" + "|".join(proof_issues))
            if proof.proof_kind is ProofKind.STRUCTURAL_IDENTITY:
                expected_proof_scope = scope_snapshot.to_identity_local_scope(proof.instance_ref)
                if proof.scope.scope_digest != expected_proof_scope.scope_digest:
                    raise ValueError("OPEN_DOMAIN_P_ID_PROOF_SCOPE_MISMATCH")
            elif proof.scope.scope_digest != input_local_scope.scope_digest:
                raise ValueError("OPEN_DOMAIN_PROOF_SCOPE_MISMATCH")
        proofs = tuple(sorted(proofs, key=lambda proof: proof.proof_ref))
        proof_refs = [proof.proof_ref for proof in proofs]
        if len(proof_refs) != len(set(proof_refs)):
            raise ValueError("OPEN_DOMAIN_DUPLICATE_PROOF_REF")

        # Read the old-scope proof set before checking the current scope head. This
        # remains available after an expansion commit and is required for recovery.
        if self.local_scope_store is not None:
            if not self.local_scope_store.verify_integrity():
                raise ValueError("OPEN_DOMAIN_LOCAL_SCOPE_STORE_INTEGRITY_FAILED")
            stored_proofs = self.local_scope_store.list_proofs(
                scope_snapshot.scope_id, scope_digest=input_local_scope.scope_digest,
            )
            proof_map = {item.proof.proof_ref: item.proof for item in stored_proofs}
            for proof in proofs:
                previous = proof_map.get(proof.proof_ref)
                if previous is not None and previous != proof:
                    raise ValueError("OPEN_DOMAIN_LOCAL_PROOF_IMMUTABLE_CONFLICT")
                proof_map[proof.proof_ref] = proof
            proofs = tuple(proof_map[key] for key in sorted(proof_map))

        journal = existing_journal
        if journal is not None and journal.state in {"SCOPE_PLANNED", "SCOPE_COMMITTED", "REVALIDATION_ENQUEUED", "COMPLETED"}:
            recovered = self._recover_scoped_run(
                journal, scope_snapshot, input_local_scope, proofs, now=now,
            )
            if recovered.identity_bindings != identity_bindings or recovered.identity_lock_status != (
                "REVALIDATION_REQUIRED" if recovered.identity_revalidation_required
                else ("LOCKED_WITHIN_SCOPE" if identity_bindings else "NOT_REQUIRED")
            ):
                raise ValueError("OPEN_DOMAIN_RUN_RESULT_P_ID_BINDING_MISMATCH")
            return recovered

        local_scope_version = None
        if self.local_scope_store is not None:
            existing_scope = self.local_scope_store.get_scope(scope_snapshot.scope_id)
            if existing_scope is None:
                local_scope_version = self.local_scope_store.create_scope(input_local_scope, now=now)
            elif existing_scope.scope.scope_digest != input_local_scope.scope_digest:
                raise ValueError("OPEN_DOMAIN_LOCAL_SCOPE_HEAD_MISMATCH")
            else:
                local_scope_version = existing_scope
            for proof in proofs:
                if proof.proof_kind is not ProofKind.STRUCTURAL_IDENTITY:
                    self.local_scope_store.record_proof(proof, now=now)

        self._verify_scoped_evidence_replay_snapshot(
            journal, scope_snapshot, request, evidence_snapshot=input_snapshot, now=now,
        )
        relation_gate_status = "NOT_REQUIRED"
        relation_value = "NOT_REQUIRED"
        relation_graph_digest = ""
        relation_evaluation_digest = ""
        from .relation_semantics import EcologicalRelationConstraint
        saved_gate = None
        persisted_gate = None
        recheck_ecological_gate = False
        if journal is not None and journal.state != "PREPARED":
            persisted_gate = journal.payload.get("relation_gate")
            if not isinstance(persisted_gate, dict):
                raise ValueError("OPEN_DOMAIN_RUN_RELATION_GATE_MISSING")
            persisted_status = persisted_gate.get("status", "")
            expected_scope_digest = (
                scope_snapshot.scope_digest if persisted_status != "NOT_REQUIRED" else ""
            )
            if (
                persisted_status not in {
                    "NOT_REQUIRED", "SATISFIED", "BLOCKED_FALSE",
                    "INCONCLUSIVE_UNKNOWN", "INCONCLUSIVE_CONFLICT",
                    "INCONCLUSIVE_GRAPH_INVALID", "INCONCLUSIVE_PROOF_REPLAY_REQUIRED",
                }
                or persisted_gate.get("scope_digest", "") != expected_scope_digest
            ):
                raise ValueError("OPEN_DOMAIN_RUN_RELATION_GATE_BINDING_INVALID")
            recheck_ecological_gate = (
                journal.state in {"GENERATED", "EVIDENCE_PREPARED", "EVIDENCE_APPENDED"}
                and self.ecological_relation_admission_coordinator is not None
                and any(
                    isinstance(item, EcologicalRelationConstraint)
                    for item in scope_snapshot.relation_constraints
                )
            )
            if not recheck_ecological_gate:
                saved_gate = persisted_gate
                relation_gate_status = persisted_gate.get("status", "")
                relation_value = persisted_gate.get("value", "")
                relation_graph_digest = persisted_gate.get("graph_digest", "")
                relation_evaluation_digest = persisted_gate.get("evaluation_digest", "")
        if saved_gate is None:
            if scope_snapshot.relation_constraints and any(
                isinstance(item, EcologicalRelationConstraint)
                for item in scope_snapshot.relation_constraints
            ):
                ecological_constraint = scope_snapshot.relation_constraints[0]
                relation_graph_digest = scope_snapshot.relation_constraints_digest
                decision_payload = {
                    "constraint_ref": ecological_constraint.constraint_ref,
                    "relation_ref": ecological_constraint.relation_ref,
                    "proof_target_contract_ref": ecological_constraint.proof_target_contract_ref,
                    "proof_target_assignment_digest": ecological_constraint.proof_target_assignment_digest,
                }
                coordinator = self.ecological_relation_admission_coordinator
                if coordinator is not None:
                    plan_created_at = now
                    journal_created_at = getattr(journal, "created_at", None)
                    if isinstance(journal_created_at, str) and journal_created_at:
                        try:
                            plan_created_at = datetime.fromisoformat(
                                journal_created_at.replace("Z", "+00:00")
                            )
                            if plan_created_at.tzinfo is None:
                                raise ValueError("OPEN_DOMAIN_RUN_CREATED_AT_MUST_BE_AWARE")
                        except (TypeError, ValueError):
                            plan_created_at = None
                    elif self.require_durable_journal:
                        plan_created_at = None
                    if plan_created_at is not None:
                        try:
                            decision = coordinator.evaluate(
                                scope_snapshot, now=now, plan_created_at=plan_created_at,
                                evidence_snapshot_digest=frozen_input_evidence_snapshot_digest,
                                rule_snapshot_digest=dict(scope_snapshot.parameter_digests)["rule_snapshot"],
                            )
                            from .ecological_relation_admission import EcologicalRelationAdmissionDecision
                            decision_valid = (
                                isinstance(decision, EcologicalRelationAdmissionDecision)
                                and decision.relation_ref == ecological_constraint.relation_ref
                                and decision.scope_digest == scope_snapshot.scope_digest
                                and isinstance(decision.artifact_digest, str)
                                and len(decision.artifact_digest) == 64
                                and all(ch in "0123456789abcdef" for ch in decision.artifact_digest)
                                and isinstance(decision.replay_plan_id, str)
                                and decision.replay_plan_id.startswith("proof-revalidation-plan:")
                                and bool(decision.verified_proof_refs)
                            )
                            decision_payload.update({
                                "decision_status": getattr(decision, "status", "INVALID"),
                                "decision_artifact_digest": getattr(decision, "artifact_digest", ""),
                                "decision_plan_id": getattr(decision, "replay_plan_id", ""),
                                "decision_issues": list(getattr(decision, "issues", ())),
                                "verified_proof_refs": list(getattr(decision, "verified_proof_refs", ())),
                                "decision_valid": decision_valid,
                            })
                            if decision_valid and decision.satisfied:
                                relation_gate_status = "SATISFIED"
                                relation_value = "TRUE"
                            else:
                                relation_gate_status = "INCONCLUSIVE_PROOF_REPLAY_REQUIRED"
                                relation_value = "UNKNOWN"
                        except Exception as exc:
                            relation_gate_status = "INCONCLUSIVE_PROOF_REPLAY_REQUIRED"
                            relation_value = "UNKNOWN"
                            decision_payload["coordinator_error"] = type(exc).__name__
                    else:
                        relation_gate_status = "INCONCLUSIVE_PROOF_REPLAY_REQUIRED"
                        relation_value = "UNKNOWN"
                        decision_payload["coordinator_error"] = "DURABLE_PLAN_TIMESTAMP_UNAVAILABLE"
                else:
                    relation_gate_status = "INCONCLUSIVE_PROOF_REPLAY_REQUIRED"
                    relation_value = "UNKNOWN"
                    decision_payload["status"] = relation_gate_status
                relation_evaluation_digest = digest({
                    **decision_payload,
                    "status": relation_gate_status,
                    "value": relation_value,
                    "scope_digest": scope_snapshot.scope_digest,
                })
            elif scope_snapshot.relation_constraints:
                evidence_verifier = getattr(self.evidence_store, "verifier", None)
                if not callable(getattr(evidence_verifier, "verify", None)):
                    relation_gate_status = "INCONCLUSIVE_GRAPH_INVALID"
                    relation_value = "UNKNOWN"
                    relation_evaluation_digest = digest({
                        "error": "RELATION_GRAPH_EVIDENCE_VERIFIER_REQUIRED",
                        "scope_digest": scope_snapshot.scope_digest,
                    })
                else:
                    try:
                        relation_graph = RelationGraphSnapshot.from_scope_and_evidence_snapshot(
                            scope_snapshot, input_snapshot,
                            evidence_verifier=evidence_verifier, now=now,
                        )
                        relation_evaluation = evaluate_relation_constraints(
                            relation_graph, scope_snapshot.relation_constraints,
                        )
                        relation_value = relation_evaluation.overall.value
                        relation_graph_digest = relation_graph.snapshot_digest
                        relation_evaluation_digest = digest({
                            "graph_digest": relation_graph.snapshot_digest,
                            "overall": relation_evaluation.overall.value,
                            "results": [
                                {"constraint_ref": item.constraint_ref, "value": item.value.value}
                                for item in relation_evaluation.results
                            ],
                        })
                        relation_gate_status = {
                            "TRUE": "SATISFIED",
                            "FALSE": "BLOCKED_FALSE",
                            "UNKNOWN": "INCONCLUSIVE_UNKNOWN",
                            "CONFLICT": "INCONCLUSIVE_CONFLICT",
                        }[relation_value]
                    except ValueError as exc:
                        code = str(exc)
                        if "TENANT_MISMATCH" in code:
                            raise
                        relation_value = (
                            "FALSE" if any(marker in code for marker in (
                                "OUTSIDE_OBJECT_DOMAIN", "SEMANTIC_VERSION_MISMATCH",
                                "CLAIM_NOT_BOUND_TO_SCOPE",
                            )) else "UNKNOWN"
                        )
                        relation_gate_status = (
                            "BLOCKED_FALSE" if relation_value == "FALSE"
                            else "INCONCLUSIVE_GRAPH_INVALID"
                        )
                        relation_evaluation_digest = digest({
                            "error": code, "scope_digest": scope_snapshot.scope_digest,
                        })
        if persisted_gate is not None and recheck_ecological_gate:
            recomputed_gate = {
                "status": relation_gate_status,
                "value": relation_value,
                "graph_digest": relation_graph_digest,
                "evaluation_digest": relation_evaluation_digest,
                "scope_digest": (
                    scope_snapshot.scope_digest
                    if relation_gate_status != "NOT_REQUIRED" else ""
                ),
            }
            if recomputed_gate != persisted_gate:
                raise ValueError("OPEN_DOMAIN_RUN_RELATION_GATE_REVALIDATION_MISMATCH")
        if (
            (journal is None or journal.state in {"PREPARED", "GENERATED"})
            and scope_snapshot.evidence_domain.snapshot_ref != input_evidence_domain.snapshot_ref
        ):
            raise ValueError("OPEN_DOMAIN_INPUT_EVIDENCE_SNAPSHOT_MISMATCH")
        if journal is not None:
            self._verify_scoped_evidence_replay_snapshot(
                journal, scope_snapshot, request, now=now,
            )

        frozen_scope_digest = scope_snapshot.scope_digest
        result = self._run_internal(
            request, now=now, scope_digest=frozen_scope_digest,
            _journal_request_digest=journal_request_digest,
            _journal_complete=False,
            _journal_run_id=request.request_id,
            _relation_gate_status=relation_gate_status,
            _relation_value=relation_value,
            _relation_graph_digest=relation_graph_digest,
            _relation_evaluation_digest=relation_evaluation_digest,
            _identity_proofs=identity_proofs,
            _identity_bindings=identity_bindings,
            _input_evidence_snapshot_digest=frozen_input_evidence_snapshot_digest,
            _identity_evidence_snapshot_digest=identity_evidence_snapshot_digest,
            _identity_evidence_snapshot=identity_input_snapshot,
            _identity_renewal_request_ref=(
                pending_renewal_request.request_ref
                if pending_renewal_request is not None else ""
            ),
            _identity_renewal_request_digest=(
                pending_renewal_request.request_digest
                if pending_renewal_request is not None else ""
            ),
            _identity_renewal_request=pending_renewal_request,
        )
        if self.run_store is not None:
            journal = self.run_store.get(request.request_id)
            if journal is None:
                raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_READBACK_MISSING")
            self._verify_scoped_evidence_replay_snapshot(
                journal, scope_snapshot, request, now=now,
            )
        final_evidence_snapshot = self.evidence_store.snapshot(now=now)
        final_evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
            final_evidence_snapshot, claim_ids=scope_snapshot.claim_refs, scope_id=request.scope_id,
        )
        if (
            final_evidence_domain.entries == scope_snapshot.evidence_domain.entries
            and final_evidence_domain.snapshot_ref == scope_snapshot.evidence_domain.snapshot_ref
        ):
            # Ignore only a later wall-clock evaluation when the full evidence
            # projection (records, receipts and revocations) is unchanged.
            final_evidence_domain = scope_snapshot.evidence_domain
        result_scope = replace(scope_snapshot, evidence_domain=final_evidence_domain)

        identity_revalidation_scope_digests: list[tuple[str, str]] = []
        identity_revalidation_target_refs: list[str] = []
        for binding in result.identity_bindings:
            identity_scope = result_scope.to_identity_local_scope(
                binding.target_structure_ref,
            )
            identity_revalidation_scope_digests.append(
                (binding.target_structure_ref, identity_scope.scope_digest)
            )
            if identity_scope.scope_digest != binding.scope_digest:
                identity_revalidation_target_refs.append(binding.target_structure_ref)

        if identity_revalidation_target_refs:
            stale_targets = tuple(sorted(set(identity_revalidation_target_refs)))
            stale_scope_digests = tuple(sorted(
                (target_ref, scope_digest)
                for target_ref, scope_digest in identity_revalidation_scope_digests
                if target_ref in stale_targets
            ))
            final_identity_snapshot = self.evidence_store.snapshot_for_claims(
                tuple(sorted(set(scope_snapshot.claim_refs))),
                scope_snapshot.scope_id,
                now=now,
            )
            candidate_results = tuple(
                self._mark_candidate_identity_revalidation_required(
                    item, request, now=now,
                    snapshot_digest=final_evidence_snapshot.snapshot_digest,
                )
                for item in result.candidates
            )
            scope_delta = OpenDomainScopeExpansionDelta.between(
                scope_snapshot, result_scope,
            )
            local_delta = scope_delta.to_locality_delta(scope_snapshot)
            local_proofs = tuple(
                proof for proof in proofs
                if proof.proof_kind is not ProofKind.STRUCTURAL_IDENTITY
            )
            proof_plan = build_proof_revalidation_plan(
                local_proofs, local_delta, now=now,
            )
            result = replace(
                result,
                candidates=candidate_results,
                completed_at=now.isoformat(),
                evidence_snapshot_digest=final_evidence_snapshot.snapshot_digest,
                input_scope_digest=frozen_scope_digest,
                result_scope_digest=result_scope.scope_digest,
                scope_expansion_delta=scope_delta,
                proof_revalidation_plan=proof_plan,
                overall_status="IDENTITY_REVALIDATION_REQUIRED",
                identity_lock_status="REVALIDATION_REQUIRED",
                identity_revalidation_required=True,
                identity_revalidation_target_refs=stale_targets,
                identity_revalidation_scope_digests=stale_scope_digests,
                identity_revalidation_scope_evidence_digest=(
                    result_scope.evidence_domain.snapshot_digest
                ),
                identity_revalidation_source_evidence_snapshot_digest=(
                    final_identity_snapshot.snapshot_digest
                ),
            )
            if self.run_store is not None:
                journal = self.run_store.get(request.request_id)
                if journal is None or journal.state != "ADMISSION_COMPLETE":
                    raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_JOURNAL_STATE_INVALID")
                self.run_store.advance(
                    request.request_id,
                    expected_version=journal.version,
                    new_state="COMPLETED",
                    payload_delta={
                        "identity_revalidation_required": True,
                        "identity_revalidation_target_refs": list(stale_targets),
                        "identity_revalidation_scope_digests": [
                            [target_ref, scope_digest]
                            for target_ref, scope_digest in stale_scope_digests
                        ],
                        "identity_revalidation_scope_evidence_digest": (
                            result_scope.evidence_domain.snapshot_digest
                        ),
                        "identity_revalidation_source_evidence_snapshot_digest": (
                            final_identity_snapshot.snapshot_digest
                        ),
                        "identity_revalidation_scope": _to_jsonable(result_scope),
                        "identity_revalidation_scope_digest": result_scope.scope_digest,
                        "identity_revalidation_scope_delta_digest": digest(
                            _to_jsonable(scope_delta)
                        ),
                        "identity_revalidation_proof_plan_id": proof_plan.plan_id,
                        "identity_revalidation_proof_plan_digest": proof_plan.plan_digest,
                        "completion_marker": result.completed_at,
                    },
                    now=now,
                )
            if self.proof_revalidation_store is not None:
                self.proof_revalidation_store.register_plan(
                    proof_plan, local_proofs, now=now,
                )
            return result

        final_local_assessment = None
        if scope_snapshot.scope_mode is OpenDomainScopeMode.TEMPORARY_LOCAL:
            final_local_assessment = assess_temporary_local_ontology(
                result_scope, final_evidence_snapshot,
                evidence_verifier=self.evidence_store.verifier,
                revocation_verifier=getattr(self.evidence_store, "revocation_verifier", None),
                now=now,
            )
            if final_local_assessment.decision != "STABLE_WITHIN_LOCAL_SCOPE":
                if self.run_store is not None:
                    journal = self.run_store.get(request.request_id)
                    if journal is None or journal.state != "ADMISSION_COMPLETE":
                        raise ValueError("OPEN_DOMAIN_TEMPORARY_LOCAL_REDUCTION_JOURNAL_STATE_INVALID")
                    self.run_store.advance(
                        request.request_id, expected_version=journal.version,
                        new_state="COMPLETED",
                        payload_delta={
                            "local_ontology_assessment": _to_jsonable(final_local_assessment),
                            "local_ontology_proposed_scope": _to_jsonable(result_scope),
                            "local_ontology_proposed_scope_digest": result_scope.scope_digest,
                            "local_ontology_reduction_required": True,
                            "completion_marker": result.completed_at,
                        },
                        now=now,
                    )
                return replace(
                    result,
                    overall_status=final_local_assessment.decision,
                    input_scope_digest=frozen_scope_digest,
                    result_scope_digest=frozen_scope_digest,
                    **_local_ontology_result_fields(
                        final_local_assessment, reduction_required=True,
                        proposed_scope_digest=result_scope.scope_digest,
                    ),
                )
        local_assessment_payload_delta = {}
        if final_local_assessment is not None:
            local_assessment_payload_delta = {
                "local_ontology_assessment": _to_jsonable(final_local_assessment),
                "local_ontology_proposed_scope": _to_jsonable(result_scope),
                "local_ontology_proposed_scope_digest": result_scope.scope_digest,
            }
        if relation_gate_status not in {"NOT_REQUIRED", "SATISFIED"}:
            if self.run_store is not None:
                journal = self.run_store.get(request.request_id)
                if journal is None or journal.state != "ADMISSION_COMPLETE":
                    raise ValueError("OPEN_DOMAIN_RELATION_GATE_JOURNAL_STATE_INVALID")
                self.run_store.advance(
                    request.request_id, expected_version=journal.version,
                    new_state="COMPLETED",
                    payload_delta={
                        "relation_gate_terminal": True,
                        "completion_marker": result.completed_at,
                        **local_assessment_payload_delta,
                    },
                    now=now,
                )
            return replace(
                result,
                input_scope_digest=frozen_scope_digest,
                result_scope_digest=frozen_scope_digest,
                **_local_ontology_result_fields(
                    final_local_assessment,
                    proposed_scope_digest=(
                        result_scope.scope_digest if result_scope.scope_digest != frozen_scope_digest else ""
                    ),
                ),
            )
        delta = OpenDomainScopeExpansionDelta.between(scope_snapshot, result_scope)
        local_delta = delta.to_locality_delta(scope_snapshot)

        if self.run_store is not None:
            journal = self.run_store.get(request.request_id)
            if journal is None or journal.state != "ADMISSION_COMPLETE":
                raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_ADMISSION_PHASE_MISSING")
            journal = self.run_store.advance(
                request.request_id, expected_version=journal.version,
                new_state="SCOPE_PLANNED",
                payload_delta={
                    "input_scope_digest": frozen_scope_digest,
                    "result_scope": _to_jsonable(result_scope),
                    "result_scope_digest": result_scope.scope_digest,
                    "local_scope_expected_version": (
                        local_scope_version.version if local_scope_version is not None else 0
                    ),
                    "scope_delta_digest": digest(_to_jsonable(delta)),
                    "scope_plan_created_at": now.isoformat(),
                    **local_assessment_payload_delta,
                },
                now=now,
            )

        if self.local_scope_store is not None and local_scope_version is not None:
            proofs = self._overlay_revalidated_local_proofs(
                scope_snapshot.scope_id, input_local_scope.scope_digest, proofs, now=now,
            )
            if result_scope.scope_digest != frozen_scope_digest:
                expanded = self.local_scope_store.expand_scope(
                    local_delta, expected_version=local_scope_version.version, now=now,
                )
                if expanded.scope.scope_digest != result_scope.to_local_scope().scope_digest:
                    raise ValueError("OPEN_DOMAIN_SCOPE_EXPANSION_READBACK_MISMATCH")
            # Scope expansion and proof registration serialize on the scope head.
            stored_proofs = self.local_scope_store.list_proofs(
                scope_snapshot.scope_id, scope_digest=input_local_scope.scope_digest,
            )
            persisted_proof_map = {proof.proof_ref: proof for proof in proofs}
            for stored_item in stored_proofs:
                stored_proof = stored_item.proof
                previous = persisted_proof_map.get(stored_proof.proof_ref)
                if previous is not None and previous != stored_proof:
                    raise ValueError("OPEN_DOMAIN_LOCAL_PROOF_IMMUTABLE_CONFLICT")
                persisted_proof_map[stored_proof.proof_ref] = stored_proof
            proofs = tuple(
                persisted_proof_map[key] for key in sorted(persisted_proof_map)
            )
            proofs = self._overlay_revalidated_local_proofs(
                scope_snapshot.scope_id, input_local_scope.scope_digest, proofs, now=now,
            )
            for proof in proofs:
                impact = self.local_scope_store.get_proof_impact(
                    proof.proof_ref, result_scope.to_local_scope().scope_digest,
                )
                if (
                    proof.proof_kind is not ProofKind.STRUCTURAL_IDENTITY
                    and result_scope.scope_digest != frozen_scope_digest
                    and impact is None
                ):
                    raise ValueError("OPEN_DOMAIN_PERSISTED_PROOF_IMPACT_MISSING")
            if not self.local_scope_store.verify_integrity():
                raise ValueError("OPEN_DOMAIN_LOCAL_SCOPE_STORE_INTEGRITY_FAILED")

        local_proofs = tuple(
            proof for proof in proofs
            if proof.proof_kind is not ProofKind.STRUCTURAL_IDENTITY
        )
        proof_plan = build_proof_revalidation_plan(
            local_proofs, local_delta, now=now,
        )
        if self.run_store is not None:
            journal = self.run_store.get(request.request_id)
            if journal is None or journal.state != "SCOPE_PLANNED":
                raise ValueError("OPEN_DOMAIN_RUN_JOURNAL_SCOPE_PLAN_MISSING")
            journal = self.run_store.advance(
                request.request_id, expected_version=journal.version,
                new_state="SCOPE_COMMITTED",
                payload_delta={
                    "committed_scope_digest": result_scope.scope_digest,
                    "proof_plan_id": proof_plan.plan_id,
                    "proof_plan_digest": proof_plan.plan_digest,
                },
                now=now,
            )
            if self.proof_revalidation_store is not None:
                # The committed scope and immutable plan digest are journaled
                # before enqueue. A crash before/after register_plan is replay-safe:
                # register_plan is idempotent on plan_id + plan_digest + proof payloads.
                self.proof_revalidation_store.register_plan(
                    proof_plan, local_proofs, now=now,
                )
                journal = self.run_store.advance(
                    request.request_id, expected_version=journal.version,
                    new_state="REVALIDATION_ENQUEUED",
                    payload_delta={
                        "revalidation_enqueue_status": "REGISTERED",
                        "revalidation_plan_id": proof_plan.plan_id,
                        "revalidation_plan_digest": proof_plan.plan_digest,
                    },
                    now=now,
                )
            self.run_store.advance(
                request.request_id, expected_version=journal.version,
                new_state="COMPLETED",
                payload_delta={
                    "result_scope_digest": result_scope.scope_digest,
                    "proof_plan_digest": proof_plan.plan_digest,
                    "completion_marker": result.completed_at,
                    **({
                        "local_ontology_assessment_digest": final_local_assessment.assessment_digest,
                        "local_ontology_assessment_decision": final_local_assessment.decision,
                    } if final_local_assessment is not None else {}),
                },
                now=now,
            )
        elif self.proof_revalidation_store is not None:
            self.proof_revalidation_store.register_plan(
                proof_plan, local_proofs, now=now,
            )
        return replace(
            result,
            input_scope_digest=frozen_scope_digest,
            result_scope_digest=result_scope.scope_digest,
            scope_expansion_delta=delta,
            proof_revalidation_plan=proof_plan,
            **_local_ontology_result_fields(final_local_assessment),
        )

    def _get_candidate(self, candidate_id: str) -> CandidateRecord | None:
        try:
            return self.candidate_store.get(candidate_id)
        except KeyError:
            return None

    def _mark_formal_receipt(self, candidate_id: str, receipt, *, now: datetime) -> CandidateRecord:
        current = self._get_candidate(candidate_id)
        if current is None:
            raise KeyError("CANDIDATE_NOT_FOUND")
        return self.candidate_store.mark_well_formed(
            candidate_id, expected_version=current.version, receipt=receipt, now=now
        )

    def _assess_evidence(self, candidate_id: str, assessment, *, now: datetime) -> CandidateRecord:
        current = self._get_candidate(candidate_id)
        if current is None:
            raise KeyError("CANDIDATE_NOT_FOUND")
        return self.candidate_store.assess(
            candidate_id, expected_version=current.version, assessment=assessment, now=now
        )

    @staticmethod
    def _assessment_digest(record: CandidateRecord) -> str:
        return (
            record.evidence_assessment.assessment_digest
            if record.evidence_assessment is not None else ""
        )

    @staticmethod
    def _result(candidate: SemanticCandidate, state: CandidateState, admissible: bool,
                evidence_value: FourValue, assessment_digest: str, snapshot_digest: str,
                errors: tuple[str, ...] = (), *, version: int = 0,
                reason: str = "") -> OpenDomainCandidateResult:
        value = evidence_value.value if isinstance(evidence_value, FourValue) else str(evidence_value)
        return OpenDomainCandidateResult(
            candidate.candidate_id, state, version, admissible, value,
            snapshot_digest, assessment_digest, errors, reason,
        )

    def _mark_candidate_identity_revalidation_required(
        self, item: OpenDomainCandidateResult, request: OpenDomainRequest, *,
        now: datetime, snapshot_digest: str,
    ) -> OpenDomainCandidateResult:
        errors = tuple(sorted(set(item.errors + ("P_ID_REVALIDATION_REQUIRED",))))
        current = self.candidate_store.get(item.candidate_id)
        if current is None:
            return replace(
                item, state=CandidateState.UNRESOLVED, admissible=False,
                evidence_value=FourValue.UNKNOWN.value,
                evidence_snapshot_digest=snapshot_digest, errors=errors,
                reason="P_ID_REVALIDATION_REQUIRED",
            )
        if (
            current.state in {
                CandidateState.WELL_FORMED,
                CandidateState.UNRESOLVED,
                CandidateState.VALIDATED_WITHIN_SCOPE,
                CandidateState.EVIDENCE_CONFLICT,
            }
            and current.formal_status == CheckStatus.PASS
        ):
            assessment_body = {
                "claim_id": request.claim.claim_id,
                "subject_ref": item.candidate_id,
                "scope_id": request.scope_id,
                "value": FourValue.UNKNOWN.value,
                "supporting_refs": [],
                "refuting_refs": [],
                "source_families": [],
                "excluded": [],
                "assessed_at": now.isoformat(),
                "snapshot_digest": snapshot_digest,
            }
            assessment = EvidenceAssessment(
                value=FourValue.UNKNOWN,
                supporting_refs=(),
                refuting_refs=(),
                source_families=(),
                excluded=(),
                claim_id=request.claim.claim_id,
                subject_ref=item.candidate_id,
                scope_id=request.scope_id,
                assessed_at=now.isoformat(),
                snapshot_digest=snapshot_digest,
                assessment_digest=digest(assessment_body),
            )
            signer = getattr(self.evidence_store.verifier, "sign_assessment", None)
            if not callable(signer):
                raise ValueError("OPEN_DOMAIN_P_ID_REVALIDATION_ASSESSMENT_SIGNER_REQUIRED")
            assessment = replace(assessment, receipt=signer(assessment))
            updated = self.candidate_store.assess(
                item.candidate_id,
                expected_version=current.version,
                assessment=assessment,
                now=now,
            )
            return self._result(
                updated.candidate, updated.state, False, updated.evidence_value,
                self._assessment_digest(updated), snapshot_digest, errors,
                version=updated.version, reason="P_ID_REVALIDATION_REQUIRED",
            )
        return replace(
            item,
            state=current.state,
            admissible=False,
            evidence_value=current.evidence_value.value,
            evidence_snapshot_digest=snapshot_digest,
            assessment_digest=self._assessment_digest(current),
            errors=errors,
            version=current.version,
            reason="P_ID_REVALIDATION_REQUIRED",
        )
