"""Untrusted open-domain candidate registry and attested admission lifecycle."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
import hashlib
import hmac
import json
from typing import Protocol

from .eag_ps import digest
from .evidence import EvidenceAssessment, EvidenceVerifier
from .model import CheckStatus, FourValue, SemanticCandidate


class CandidateState(str, Enum):
    PROPOSED_UNVERIFIED = "PROPOSED_UNVERIFIED"
    WELL_FORMED = "WELL_FORMED"
    VALIDATED_WITHIN_SCOPE = "VALIDATED_WITHIN_SCOPE"
    UNRESOLVED = "UNRESOLVED"
    EVIDENCE_CONFLICT = "EVIDENCE_CONFLICT"
    REJECTED = "REJECTED"


@dataclass(frozen=True)
class CandidateFormalReceipt:
    candidate_id: str
    candidate_digest: str
    scope_id: str
    status: CheckStatus
    checker_id: str
    checked_at: str
    expires_at: str
    signature: str
    scope_digest: str = ""


class CandidateFormalVerifier(Protocol):
    def verify(self, receipt: CandidateFormalReceipt, candidate: SemanticCandidate,
               *, scope_id: str, now: datetime) -> bool: ...


class HMACCandidateFormalVerifier:
    """Reference receipt verifier; production checker identity and key custody are external."""

    def __init__(self, key: bytes, checker_id: str):
        if not isinstance(key, bytes) or len(key) < 32 or not checker_id:
            raise ValueError("CANDIDATE_FORMAL_VERIFIER_KEY_OR_ID_INVALID")
        self._key = key
        self.checker_id = checker_id

    @staticmethod
    def _body(candidate_id: str, candidate_digest: str, scope_id: str, scope_digest: str,
              status: CheckStatus, checker_id: str, checked_at: str, expires_at: str) -> dict[str, str]:
        return {"candidate_id": candidate_id, "candidate_digest": candidate_digest,
            "scope_id": scope_id, "scope_digest": scope_digest, "status": status.value,
            "checker_id": checker_id, "checked_at": checked_at, "expires_at": expires_at}

    def sign(self, candidate: SemanticCandidate, *, scope_id: str, status: CheckStatus,
             checked_at: str, expires_at: str) -> CandidateFormalReceipt:
        if not isinstance(status, CheckStatus):
            status = CheckStatus(status)
        if not isinstance(candidate.scope_digest, str):
            raise ValueError("CANDIDATE_SCOPE_DIGEST_INVALID")
        if candidate.scope_digest and (
            len(candidate.scope_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in candidate.scope_digest)
        ):
            raise ValueError("CANDIDATE_SCOPE_DIGEST_INVALID")
        body = self._body(candidate.candidate_id, digest(asdict(candidate)), scope_id,
            candidate.scope_digest, status, self.checker_id, checked_at, expires_at)
        signature = hmac.new(self._key, json.dumps(body, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8"), hashlib.sha256).hexdigest()
        return CandidateFormalReceipt(candidate.candidate_id, body["candidate_digest"], scope_id,
            status, self.checker_id, checked_at, expires_at, signature, candidate.scope_digest)

    def verify(self, receipt: CandidateFormalReceipt, candidate: SemanticCandidate, *,
               scope_id: str, now: datetime) -> bool:
        if not isinstance(receipt, CandidateFormalReceipt) or not isinstance(candidate, SemanticCandidate):
            return False
        if now.tzinfo is None or receipt.checker_id != self.checker_id or receipt.scope_id != scope_id:
            return False
        if (not isinstance(receipt.scope_digest, str)
            or not isinstance(candidate.scope_digest, str)
            or receipt.candidate_id != candidate.candidate_id
            or receipt.candidate_digest != digest(asdict(candidate))
            or receipt.scope_digest != candidate.scope_digest
            or (candidate.scope_digest and (
                len(candidate.scope_digest) != 64
                or any(ch not in "0123456789abcdef" for ch in candidate.scope_digest)
            ))):
            return False
        try:
            checked_at = datetime.fromisoformat(receipt.checked_at.replace("Z", "+00:00"))
            expires_at = datetime.fromisoformat(receipt.expires_at.replace("Z", "+00:00"))
            if checked_at.tzinfo is None or expires_at.tzinfo is None:
                return False
            current = now.astimezone(timezone.utc)
            if checked_at.astimezone(timezone.utc) > current or expires_at.astimezone(timezone.utc) <= current:
                return False
            if expires_at.astimezone(timezone.utc) <= checked_at.astimezone(timezone.utc):
                return False
            body = self._body(receipt.candidate_id, receipt.candidate_digest, receipt.scope_id,
                receipt.scope_digest, receipt.status, receipt.checker_id, receipt.checked_at, receipt.expires_at)
            expected = hmac.new(self._key, json.dumps(body, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False).encode("utf-8"), hashlib.sha256).hexdigest()
            return hmac.compare_digest(expected, receipt.signature)
        except (TypeError, ValueError, AttributeError):
            return False


@dataclass(frozen=True)
class CandidateRecord:
    candidate: SemanticCandidate
    state: CandidateState
    scope_id: str
    claim_id: str
    evidence_value: FourValue = FourValue.UNKNOWN
    formal_status: CheckStatus = CheckStatus.UNKNOWN
    reason: str = ""
    version: int = 1
    formal_receipt: CandidateFormalReceipt | None = None
    evidence_assessment: EvidenceAssessment | None = None


class CandidateRegistry:
    def __init__(self, *, verifier: EvidenceVerifier | None = None,
                 formal_verifier: CandidateFormalVerifier | None = None):
        self._items: dict[str, CandidateRecord] = {}
        self.verifier = verifier
        self.formal_verifier = formal_verifier

    def register(self, candidate: SemanticCandidate, *, scope_id: str, claim_id: str) -> CandidateRecord:
        if not isinstance(candidate, SemanticCandidate):
            raise TypeError("SEMANTIC_CANDIDATE_REQUIRED")
        if not all((candidate.candidate_id, candidate.kind, candidate.generator,
                    candidate.generator_version, candidate.scope_id, scope_id, claim_id)):
            raise ValueError("CANDIDATE_PROVENANCE_FIELDS_REQUIRED")
        if candidate.candidate_id in self._items:
            raise ValueError("CANDIDATE_ID_ALREADY_REGISTERED")
        if candidate.scope_id != scope_id:
            raise ValueError("CANDIDATE_SCOPE_MISMATCH")
        if not isinstance(candidate.scope_digest, str):
            raise ValueError("CANDIDATE_SCOPE_DIGEST_INVALID")
        if candidate.scope_digest and (
            len(candidate.scope_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in candidate.scope_digest)
        ):
            raise ValueError("CANDIDATE_SCOPE_DIGEST_INVALID")
        if not isinstance(candidate.payload, dict):
            raise ValueError("CANDIDATE_PAYLOAD_MUST_BE_OBJECT")
        if not isinstance(candidate.source_refs, tuple) or any(not isinstance(x, str) or not x for x in candidate.source_refs):
            raise ValueError("CANDIDATE_SOURCE_REFERENCES_INVALID")
        record = CandidateRecord(candidate, CandidateState.PROPOSED_UNVERIFIED, scope_id, claim_id)
        self._items[candidate.candidate_id] = record
        return record

    def mark_well_formed(self, candidate_id: str, *, receipt: CandidateFormalReceipt,
                         expected_version: int | None = None,
                         now: datetime | None = None) -> CandidateRecord:
        current = self._get(candidate_id)
        if expected_version is not None:
            if type(expected_version) is not int or expected_version < 1:
                raise ValueError("CANDIDATE_EXPECTED_VERSION_INVALID")
            if current.version != expected_version:
                raise ValueError("CANDIDATE_STALE_VERSION")
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None:
            raise ValueError("CANDIDATE_VALIDATION_TIME_MUST_BE_AWARE")
        retryable = current.state is CandidateState.UNRESOLVED and current.formal_status is CheckStatus.UNKNOWN
        refreshable = (
            current.formal_status is CheckStatus.PASS
            and current.state in {
                CandidateState.WELL_FORMED, CandidateState.UNRESOLVED,
                CandidateState.EVIDENCE_CONFLICT, CandidateState.VALIDATED_WITHIN_SCOPE,
            }
        )
        if current.state is not CandidateState.PROPOSED_UNVERIFIED and not retryable and not refreshable:
            raise ValueError("CANDIDATE_INVALID_STATE_TRANSITION")
        try:
            formal_valid = self.formal_verifier is not None and self.formal_verifier.verify(
                receipt, current.candidate, scope_id=current.scope_id, now=now
            )
        except Exception:
            formal_valid = False
        if not formal_valid:
            raise ValueError("CANDIDATE_FORMAL_ASSESSMENT_UNTRUSTED")
        formal_status = receipt.status
        if formal_status is CheckStatus.PASS:
            record = CandidateRecord(current.candidate, CandidateState.WELL_FORMED,
                current.scope_id, current.claim_id, FourValue.UNKNOWN, formal_status, "", current.version + 1, receipt, None if refreshable else current.evidence_assessment)
        elif formal_status is CheckStatus.UNKNOWN:
            record = CandidateRecord(current.candidate, CandidateState.UNRESOLVED,
                current.scope_id, current.claim_id, FourValue.UNKNOWN, formal_status, "FORMAL_CHECK_UNKNOWN", current.version + 1, receipt, current.evidence_assessment)
        elif formal_status is CheckStatus.CONFLICT:
            record = CandidateRecord(current.candidate, CandidateState.EVIDENCE_CONFLICT,
                current.scope_id, current.claim_id, FourValue.CONFLICT, formal_status, "FORMAL_CHECK_CONFLICT", current.version + 1, receipt, current.evidence_assessment)
        else:
            record = CandidateRecord(current.candidate, CandidateState.REJECTED,
                current.scope_id, current.claim_id, FourValue.FALSE, formal_status, "FORMAL_CHECK_FAILED", current.version + 1, receipt, current.evidence_assessment)
        self._items[candidate_id] = record
        return record

    def assess(self, candidate_id: str, assessment: EvidenceAssessment, *,
               expected_version: int | None = None,
               now: datetime | None = None) -> CandidateRecord:
        current = self._get(candidate_id)
        if expected_version is not None:
            if type(expected_version) is not int or expected_version < 1:
                raise ValueError("CANDIDATE_EXPECTED_VERSION_INVALID")
            if current.version != expected_version:
                raise ValueError("CANDIDATE_STALE_VERSION")
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None:
            raise ValueError("CANDIDATE_ASSESSMENT_TIME_MUST_BE_AWARE")
        try:
            formal_still_valid = (self.formal_verifier is not None and current.formal_receipt is not None
                and self.formal_verifier.verify(current.formal_receipt, current.candidate,
                    scope_id=current.scope_id, now=now))
        except Exception:
            formal_still_valid = False
        if not formal_still_valid:
            raise ValueError("CANDIDATE_FORMAL_ASSESSMENT_UNTRUSTED")
        if not isinstance(assessment, EvidenceAssessment):
            raise TypeError("CANDIDATE_EVIDENCE_ASSESSMENT_REQUIRED")
        if (assessment.claim_id != current.claim_id or assessment.scope_id != current.scope_id
            or assessment.subject_ref != current.candidate.candidate_id):
            raise ValueError("CANDIDATE_EVIDENCE_ASSESSMENT_SCOPE_OR_CLAIM_MISMATCH")
        if self.verifier is None or assessment.receipt is None:
            raise ValueError("CANDIDATE_EVIDENCE_ASSESSMENT_UNTRUSTED")
        try:
            evidence_valid = self.verifier.verify_assessment(
                assessment.receipt, assessment, now=now
            )
        except Exception:
            evidence_valid = False
        if not evidence_valid:
            raise ValueError("CANDIDATE_EVIDENCE_ASSESSMENT_UNTRUSTED")
        evidence_refs = (set(assessment.supporting_refs) | set(assessment.refuting_refs)
            | {ref for ref, _reason in assessment.excluded})
        if not evidence_refs.issubset(set(current.candidate.source_refs)):
            raise ValueError("CANDIDATE_EVIDENCE_REFERENCE_MISMATCH")
        if current.state not in {CandidateState.WELL_FORMED, CandidateState.UNRESOLVED,
                CandidateState.VALIDATED_WITHIN_SCOPE, CandidateState.EVIDENCE_CONFLICT}:
            raise ValueError("CANDIDATE_INVALID_STATE_TRANSITION")
        if current.state is CandidateState.UNRESOLVED and current.formal_status is not CheckStatus.PASS:
            return current
        if assessment.value is FourValue.CONFLICT:
            state, reason = CandidateState.EVIDENCE_CONFLICT, "EVIDENCE_CONFLICT"
        elif assessment.value is FourValue.UNKNOWN:
            state, reason = CandidateState.UNRESOLVED, "EVIDENCE_INSUFFICIENT"
        elif assessment.value is FourValue.FALSE:
            state, reason = CandidateState.REJECTED, "EVIDENCE_REFUTES_CANDIDATE"
        else:
            state, reason = CandidateState.VALIDATED_WITHIN_SCOPE, "FORMALLY_WELL_FORMED_AND_EVIDENCE_SUPPORTED_WITHIN_SCOPE"
        record = CandidateRecord(current.candidate, state, current.scope_id, current.claim_id,
            assessment.value, current.formal_status, reason, current.version + 1,
            current.formal_receipt, assessment)
        self._items[candidate_id] = record
        return record


    def is_formally_well_formed(self, candidate_id: str, *, now: datetime | None = None) -> bool:
        """Verify the formal receipt independently of any possibly stale evidence assessment."""
        current = self._get(candidate_id)
        now = now or datetime.now(timezone.utc)
        if (now.tzinfo is None or current.formal_status is not CheckStatus.PASS
            or current.formal_receipt is None or self.formal_verifier is None):
            return False
        try:
            return self.formal_verifier.verify(
                current.formal_receipt, current.candidate, scope_id=current.scope_id, now=now
            )
        except Exception:
            return False

    def is_admissible(self, candidate_id: str, *, now: datetime | None = None) -> bool:
        current = self._get(candidate_id)
        if current.state is not CandidateState.VALIDATED_WITHIN_SCOPE:
            return False
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None or self.formal_verifier is None or self.verifier is None:
            return False
        if current.formal_receipt is None or current.evidence_assessment is None:
            return False
        try:
            return (
                self.formal_verifier.verify(current.formal_receipt, current.candidate,
                    scope_id=current.scope_id, now=now)
                and current.evidence_assessment.receipt is not None
                and current.evidence_assessment.value is FourValue.TRUE
                and current.evidence_assessment.claim_id == current.claim_id
                and current.evidence_assessment.subject_ref == current.candidate.candidate_id
                and current.evidence_assessment.scope_id == current.scope_id
                and (set(current.evidence_assessment.supporting_refs) | set(current.evidence_assessment.refuting_refs)
                    | {ref for ref, _reason in current.evidence_assessment.excluded}).issubset(set(current.candidate.source_refs))
                and self.verifier.verify_assessment(current.evidence_assessment.receipt,
                    current.evidence_assessment, now=now)
            )
        except Exception:
            return False

    def get(self, candidate_id: str) -> CandidateRecord:
        return self._get(candidate_id)

    def _get(self, candidate_id: str) -> CandidateRecord:
        if candidate_id not in self._items:
            raise KeyError("CANDIDATE_NOT_FOUND")
        return self._items[candidate_id]
