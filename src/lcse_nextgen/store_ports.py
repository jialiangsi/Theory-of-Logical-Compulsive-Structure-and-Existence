"""Storage ports shared by local reference and production persistence adapters."""
from __future__ import annotations

from datetime import datetime
from typing import Protocol

from .candidate_store import CandidateStoreSnapshot
from .candidates import CandidateFormalReceipt, CandidateRecord, CandidateFormalVerifier
from .evidence import (
    ClaimRecord, EvidenceAssessment, EvidenceGraph, EvidenceRecord,
    EvidenceVerificationReceipt, EvidenceRevocationReceipt, EvidenceVerifier,
)
from .evidence_store import EvidenceStoreSnapshot


class EvidenceStorePort(Protocol):
    verifier: EvidenceVerifier | None

    def register_claim(self, claim: ClaimRecord) -> bool: ...
    def append_evidence(
        self, record: EvidenceRecord, *,
        receipt: EvidenceVerificationReceipt | None = None,
        now: datetime | None = None,
    ) -> bool: ...
    def revoke_evidence(self, evidence_id: str, *, receipt: EvidenceRevocationReceipt) -> bool: ...
    def snapshot(self) -> EvidenceStoreSnapshot: ...
    def graph(self) -> EvidenceGraph: ...
    def verify_integrity(self) -> bool: ...


class CandidateStorePort(Protocol):
    verifier: EvidenceVerifier | None
    formal_verifier: CandidateFormalVerifier | None

    def register(
        self, candidate, *, scope_id: str, claim_id: str,
    ) -> CandidateRecord | tuple[CandidateRecord, bool]: ...
    def mark_well_formed(
        self, candidate_id: str, *, expected_version: int,
        receipt: CandidateFormalReceipt, now: datetime | None = None,
    ) -> CandidateRecord: ...
    def assess(
        self, candidate_id: str, *, expected_version: int,
        assessment: EvidenceAssessment, now: datetime | None = None,
    ) -> CandidateRecord: ...
    def get(self, candidate_id: str) -> CandidateRecord | None: ...
    def is_formally_well_formed(self, candidate_id: str, *, now: datetime | None = None) -> bool: ...
    def is_admissible(self, candidate_id: str, *, now: datetime | None = None) -> bool: ...
    def snapshot(self) -> CandidateStoreSnapshot: ...
    def verify_integrity(self) -> bool: ...
