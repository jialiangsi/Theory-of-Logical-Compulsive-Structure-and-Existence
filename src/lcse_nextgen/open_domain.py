"""Open-domain candidate admission orchestration.

The pipeline only generates, verifies, records and admits scoped candidates.
It deliberately has no execution capability.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Protocol

from .candidate_store import SQLiteCandidateStore
from .candidates import CandidateFormalReceipt, CandidateRecord, CandidateState
from .evidence import (
    ClaimRecord, EvidenceRecord, EvidenceVerificationReceipt,
)
from .evidence_store import SQLiteEvidenceStore
from .model import SemanticCandidate


@dataclass(frozen=True)
class OpenDomainRequest:
    request_id: str
    claim: ClaimRecord
    scope_id: str
    prompt: str
    max_candidates: int = 8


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


@dataclass(frozen=True)
class OpenDomainRunResult:
    request_id: str
    claim_id: str
    scope_id: str
    candidates: tuple[OpenDomainCandidateResult, ...]
    completed_at: str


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
                 formal_checker: FormalCandidateChecker, evidence_store: SQLiteEvidenceStore,
                 candidate_store: SQLiteCandidateStore):
        self.generator = generator
        self.evidence_provider = evidence_provider
        self.formal_checker = formal_checker
        self.evidence_store = evidence_store
        self.candidate_store = candidate_store

    def run(self, request: OpenDomainRequest, *, now: datetime | None = None) -> OpenDomainRunResult:
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None:
            raise ValueError("OPEN_DOMAIN_TIME_MUST_BE_AWARE")
        if (not isinstance(request, OpenDomainRequest) or not request.request_id or
            not request.prompt or not request.scope_id or not isinstance(request.claim, ClaimRecord)
            or request.claim.scope_id != request.scope_id):
            raise ValueError("OPEN_DOMAIN_REQUEST_INVALID")
        if type(request.max_candidates) is not int or not 1 <= request.max_candidates <= 100:
            raise ValueError("OPEN_DOMAIN_CANDIDATE_LIMIT_INVALID")
        self.evidence_store.register_claim(request.claim)
        generated = self.generator.generate(request)
        if not isinstance(generated, (tuple, list)) or len(generated) > request.max_candidates:
            raise ValueError("OPEN_DOMAIN_GENERATOR_OUTPUT_INVALID")
        if any(not isinstance(candidate, SemanticCandidate) for candidate in generated):
            raise ValueError("OPEN_DOMAIN_GENERATOR_CANDIDATE_TYPE_INVALID")
        ids = [candidate.candidate_id for candidate in generated]
        if len(set(ids)) != len(ids):
            raise ValueError("OPEN_DOMAIN_DUPLICATE_CANDIDATE_IDS")
        results = []
        for candidate in generated:
            errors = []
            try:
                if not isinstance(candidate, SemanticCandidate) or candidate.scope_id != request.scope_id:
                    raise ValueError("CANDIDATE_SCOPE_MISMATCH")
                bundles = self.evidence_provider.collect(candidate, request.claim, now=now)
                if not isinstance(bundles, (tuple, list)):
                    raise ValueError("EVIDENCE_PROVIDER_OUTPUT_INVALID")
                evidence_ids = tuple(sorted(bundle.record.evidence_id for bundle in bundles))
                if len(set(evidence_ids)) != len(evidence_ids):
                    raise ValueError("DUPLICATE_EVIDENCE_IDS")
                if candidate.source_refs and set(candidate.source_refs) != set(evidence_ids):
                    raise ValueError("CANDIDATE_SOURCE_REFERENCE_MISMATCH")
                final_candidate = replace(candidate, source_refs=evidence_ids)
                for bundle in bundles:
                    if (bundle.record.claim_id != request.claim.claim_id or
                        bundle.record.scope_id != request.scope_id):
                        raise ValueError("EVIDENCE_CLAIM_OR_SCOPE_MISMATCH")
                    self.evidence_store.append_evidence(bundle.record, receipt=bundle.receipt)
                record, created = self.candidate_store.register(final_candidate,
                    scope_id=request.scope_id, claim_id=request.claim.claim_id)
                if record.state is CandidateState.REJECTED:
                    snap = self.evidence_store.snapshot()
                    results.append(self._result(record, snap.snapshot_digest, (), False))
                    continue
                if record.state is CandidateState.VALIDATED_WITHIN_SCOPE:
                    if self.candidate_store.is_admissible(record.candidate.candidate_id, now=now):
                        snap = self.evidence_store.snapshot()
                        results.append(self._result(record, snap.snapshot_digest, (), True))
                        continue
                    formal_receipt = self.formal_checker.assess(final_candidate,
                        scope_id=request.scope_id, now=now)
                    record = self.candidate_store.mark_well_formed(record.candidate.candidate_id,
                        expected_version=record.version, receipt=formal_receipt, now=now)
                elif record.formal_status.value != "PASS":
                    if record.state not in {CandidateState.PROPOSED_UNVERIFIED, CandidateState.UNRESOLVED}:
                        snap = self.evidence_store.snapshot()
                        results.append(self._result(record, snap.snapshot_digest, (), False))
                        continue
                    formal_receipt = self.formal_checker.assess(final_candidate,
                        scope_id=request.scope_id, now=now)
                    record = self.candidate_store.mark_well_formed(record.candidate.candidate_id,
                        expected_version=record.version, receipt=formal_receipt, now=now)
                if record.formal_status.value != "PASS":
                    snap = self.evidence_store.snapshot()
                    results.append(self._result(record, snap.snapshot_digest, (), False))
                    continue
                graph = self.evidence_store.graph()
                assessment = graph.assess(request.claim.claim_id, request.scope_id, now=now,
                    evidence_ids=evidence_ids, subject_ref=record.candidate.candidate_id)
                record = self.candidate_store.assess(record.candidate.candidate_id,
                    expected_version=record.version, assessment=assessment, now=now)
                results.append(self._result(record, graph.snapshot_digest, assessment, 
                    self.candidate_store.is_admissible(record.candidate.candidate_id, now=now)))
            except Exception as exc:
                errors.append(str(exc) or type(exc).__name__)
                current = self.candidate_store.get(candidate.candidate_id) if isinstance(candidate, SemanticCandidate) else None
                if current is not None:
                    snap = self.evidence_store.snapshot()
                    results.append(self._result(current, snap.snapshot_digest, (), False, tuple(errors)))
                else:
                    results.append(OpenDomainCandidateResult(
                        getattr(candidate, "candidate_id", "unknown"), CandidateState.UNRESOLVED,
                        0, False, "UNKNOWN", "", "", tuple(errors)))
        return OpenDomainRunResult(request.request_id, request.claim.claim_id, request.scope_id,
            tuple(results), datetime.now(timezone.utc).isoformat())

    @staticmethod
    def _result(record: CandidateRecord, snapshot_digest: str, assessment,
                admissible: bool, errors: tuple[str, ...] = ()) -> OpenDomainCandidateResult:
        value = assessment.value.value if hasattr(assessment, "value") else record.evidence_value.value
        assessment_digest = assessment.assessment_digest if hasattr(assessment, "assessment_digest") else (
            record.evidence_assessment.assessment_digest if record.evidence_assessment else "")
        return OpenDomainCandidateResult(record.candidate.candidate_id, record.state, record.version,
            admissible, value, snapshot_digest, assessment_digest, errors)
