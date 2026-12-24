"""Evidence provenance graph with attested verification and four-valued assessment."""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from enum import Enum
import hashlib
import hmac
import json
from typing import Any, Mapping, Protocol
from types import MappingProxyType

from .eag_ps import digest
from dataclasses import asdict
from .model import FourValue


class EvidenceVerification(str, Enum):
    VERIFIED = "VERIFIED"
    UNVERIFIED = "UNVERIFIED"
    INVALID = "INVALID"
    REVOKED = "REVOKED"


@dataclass(frozen=True)
class ClaimRecord:
    claim_id: str
    subject_ref: str
    predicate_ref: str
    object_ref: str
    scope_id: str
    semantics_version: str


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    claim_id: str
    polarity: str
    source_ref: str
    source_family: str
    scope_id: str
    observed_at: str
    payload: Mapping[str, Any]
    payload_digest: str
    verification: EvidenceVerification
    valid_until: str = ""
    provenance_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class EvidenceAssessmentReceipt:
    assessment_digest: str
    subject_ref: str
    claim_id: str
    scope_id: str
    snapshot_digest: str
    assessed_at: str
    expires_at: str
    verifier_id: str
    signature: str


@dataclass(frozen=True)
class EvidenceRevocationReceipt:
    evidence_id: str
    reason_code: str
    revoker_ref: str
    revoked_at: str
    verifier_id: str
    signature: str


@dataclass(frozen=True)
class EvidenceVerificationReceipt:
    evidence_id: str
    claim_id: str
    polarity: str
    payload_digest: str
    provenance_refs: tuple[str, ...]
    source_ref: str
    source_family: str
    scope_id: str
    observed_at: str
    valid_until: str
    verifier_id: str
    verified_at: str
    expires_at: str
    signature: str


class EvidenceVerifier(Protocol):
    def verify(self, receipt: EvidenceVerificationReceipt, record: EvidenceRecord,
               *, now: datetime) -> bool: ...
    def sign_assessment(self, assessment: EvidenceAssessment) -> EvidenceAssessmentReceipt: ...
    def verify_assessment(self, receipt: EvidenceAssessmentReceipt, assessment: EvidenceAssessment,
                          *, now: datetime) -> bool: ...



class HMACEvidenceVerifier:
    """Reference verifier; production key custody must be delegated to KMS/HSM."""

    def __init__(self, key: bytes, verifier_id: str, *, assessment_ttl_seconds: int = 300):
        if not isinstance(key, bytes) or len(key) < 32 or not verifier_id:
            raise ValueError("EVIDENCE_VERIFIER_KEY_OR_ID_INVALID")
        if type(assessment_ttl_seconds) is not int or assessment_ttl_seconds < 1:
            raise ValueError("EVIDENCE_ASSESSMENT_TTL_INVALID")
        self._key = key
        self.verifier_id = verifier_id
        self.assessment_ttl_seconds = assessment_ttl_seconds

    @staticmethod
    def _body(*, evidence_id: str, claim_id: str, polarity: str, payload_digest: str,
              provenance_refs: tuple[str, ...], source_ref: str, source_family: str,
              scope_id: str, observed_at: str, valid_until: str, verifier_id: str,
              verified_at: str, expires_at: str) -> dict[str, Any]:
        return {
            "evidence_id": evidence_id, "claim_id": claim_id, "polarity": polarity,
            "payload_digest": payload_digest, "provenance_refs": list(provenance_refs),
            "source_ref": source_ref, "source_family": source_family, "scope_id": scope_id,
            "observed_at": observed_at, "valid_until": valid_until,
            "verifier_id": verifier_id, "verified_at": verified_at, "expires_at": expires_at,
        }

    def sign(self, record: EvidenceRecord, *, verified_at: str, expires_at: str) -> EvidenceVerificationReceipt:
        body = self._body(evidence_id=record.evidence_id, claim_id=record.claim_id, polarity=record.polarity,
            payload_digest=record.payload_digest, provenance_refs=record.provenance_refs,
            source_ref=record.source_ref, source_family=record.source_family, scope_id=record.scope_id,
            observed_at=record.observed_at, valid_until=record.valid_until, verifier_id=self.verifier_id,
            verified_at=verified_at, expires_at=expires_at)
        signature = hmac.new(self._key, json.dumps(body, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8"), hashlib.sha256).hexdigest()
        receipt_body = dict(body)
        receipt_body["provenance_refs"] = record.provenance_refs
        return EvidenceVerificationReceipt(**receipt_body, signature=signature)

    def sign_assessment(self, assessment: EvidenceAssessment) -> EvidenceAssessmentReceipt:
        body = _assessment_body(assessment)
        expires_at = (_dt(assessment.assessed_at) + timedelta(seconds=self.assessment_ttl_seconds)).isoformat()
        signed_body = {"assessment": body, "expires_at": expires_at, "verifier_id": self.verifier_id}
        signature = hmac.new(self._key, json.dumps(signed_body, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8"), hashlib.sha256).hexdigest()
        return EvidenceAssessmentReceipt(assessment.assessment_digest, assessment.subject_ref,
            assessment.claim_id, assessment.scope_id, assessment.snapshot_digest, assessment.assessed_at,
            expires_at, self.verifier_id, signature)

    def verify_assessment(self, receipt: EvidenceAssessmentReceipt, assessment: EvidenceAssessment, *,
                          now: datetime) -> bool:
        if not isinstance(receipt, EvidenceAssessmentReceipt) or not isinstance(assessment, EvidenceAssessment):
            return False
        if now.tzinfo is None or receipt.verifier_id != self.verifier_id:
            return False
        body = _assessment_body(assessment)
        if digest(body) != assessment.assessment_digest:
            return False
        if (receipt.assessment_digest, receipt.subject_ref, receipt.claim_id, receipt.scope_id, receipt.snapshot_digest,
            receipt.assessed_at) != (assessment.assessment_digest, assessment.subject_ref, assessment.claim_id,
            assessment.scope_id, assessment.snapshot_digest, assessment.assessed_at):
            return False
        try:
            assessed_at = _dt(assessment.assessed_at)
            expires_at = _dt(receipt.expires_at)
            current = now.astimezone(timezone.utc)
            if assessed_at > current or expires_at <= current or expires_at <= assessed_at:
                return False
        except (TypeError, ValueError, AttributeError):
            return False
        signed_body = {"assessment": body, "expires_at": receipt.expires_at, "verifier_id": receipt.verifier_id}
        expected = hmac.new(self._key, json.dumps(signed_body, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8"), hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, receipt.signature)


    def verify(self, receipt: EvidenceVerificationReceipt, record: EvidenceRecord, *,
               now: datetime) -> bool:
        if not isinstance(receipt, EvidenceVerificationReceipt) or not isinstance(record, EvidenceRecord):
            return False
        if now.tzinfo is None or receipt.verifier_id != self.verifier_id:
            return False
        expected_fields = (record.evidence_id, record.claim_id, record.polarity, record.payload_digest,
            record.provenance_refs, record.source_ref, record.source_family, record.scope_id,
            record.observed_at, record.valid_until)
        receipt_fields = (receipt.evidence_id, receipt.claim_id, receipt.polarity, receipt.payload_digest,
            receipt.provenance_refs, receipt.source_ref, receipt.source_family, receipt.scope_id,
            receipt.observed_at, receipt.valid_until)
        if expected_fields != receipt_fields:
            return False
        try:
            verified_at = _dt(receipt.verified_at)
            expires_at = _dt(receipt.expires_at)
            current = now.astimezone(timezone.utc)
            if verified_at > current or expires_at <= current or expires_at <= verified_at:
                return False
            body = self._body(evidence_id=receipt.evidence_id, claim_id=receipt.claim_id, polarity=receipt.polarity,
                payload_digest=receipt.payload_digest, provenance_refs=receipt.provenance_refs,
                source_ref=receipt.source_ref, source_family=receipt.source_family, scope_id=receipt.scope_id,
                observed_at=receipt.observed_at, valid_until=receipt.valid_until,
                verifier_id=receipt.verifier_id, verified_at=receipt.verified_at, expires_at=receipt.expires_at)
            expected = hmac.new(self._key, json.dumps(body, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False).encode("utf-8"), hashlib.sha256).hexdigest()
            return hmac.compare_digest(expected, receipt.signature)
        except (TypeError, ValueError, AttributeError):
            return False



class EvidenceRevocationVerifier(Protocol):
    def verify(self, receipt: EvidenceRevocationReceipt, *, now: datetime) -> bool: ...


class HMACEvidenceRevocationVerifier:
    """Separate revocation trust domain; key custody belongs to an external revocation authority."""

    def __init__(self, key: bytes, verifier_id: str):
        if not isinstance(key, bytes) or len(key) < 32 or not verifier_id:
            raise ValueError("EVIDENCE_REVOCATION_VERIFIER_KEY_OR_ID_INVALID")
        self._key = key
        self.verifier_id = verifier_id

    def sign(self, evidence_id: str, reason_code: str, revoker_ref: str,
             revoked_at: str) -> EvidenceRevocationReceipt:
        body = {"evidence_id": evidence_id, "reason_code": reason_code,
            "revoker_ref": revoker_ref, "revoked_at": revoked_at, "verifier_id": self.verifier_id}
        signature = hmac.new(self._key, json.dumps(body, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8"), hashlib.sha256).hexdigest()
        return EvidenceRevocationReceipt(evidence_id, reason_code, revoker_ref,
            revoked_at, self.verifier_id, signature)

    def verify(self, receipt: EvidenceRevocationReceipt, *, now: datetime) -> bool:
        if not isinstance(receipt, EvidenceRevocationReceipt) or now.tzinfo is None:
            return False
        if receipt.verifier_id != self.verifier_id:
            return False
        try:
            revoked_at = _dt(receipt.revoked_at)
            if revoked_at > now.astimezone(timezone.utc):
                return False
            body = {"evidence_id": receipt.evidence_id, "reason_code": receipt.reason_code,
                "revoker_ref": receipt.revoker_ref, "revoked_at": receipt.revoked_at,
                "verifier_id": receipt.verifier_id}
            expected = hmac.new(self._key, json.dumps(body, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False).encode("utf-8"), hashlib.sha256).hexdigest()
            return hmac.compare_digest(expected, receipt.signature)
        except (TypeError, ValueError, AttributeError):
            return False


@dataclass(frozen=True)
class EvidenceAssessment:
    value: FourValue
    supporting_refs: tuple[str, ...]
    refuting_refs: tuple[str, ...]
    source_families: tuple[str, ...]
    excluded: tuple[tuple[str, str], ...]
    claim_id: str = ""
    subject_ref: str = ""
    scope_id: str = ""
    assessed_at: str = ""
    snapshot_digest: str = ""
    assessment_digest: str = ""
    receipt: EvidenceAssessmentReceipt | None = None



def _assessment_body(assessment: EvidenceAssessment) -> dict[str, Any]:
    return {
        "claim_id": assessment.claim_id, "subject_ref": assessment.subject_ref, "scope_id": assessment.scope_id,
        "value": assessment.value.value, "supporting_refs": list(assessment.supporting_refs),
        "refuting_refs": list(assessment.refuting_refs), "source_families": list(assessment.source_families),
        "excluded": [list(x) for x in assessment.excluded], "assessed_at": assessment.assessed_at,
        "snapshot_digest": assessment.snapshot_digest,
    }


def _dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("EVIDENCE_TIMESTAMP_MUST_BE_TIMEZONE_AWARE")
    return dt.astimezone(timezone.utc)



class _FrozenDict(dict):
    def _immutable(self, *args, **kwargs):
        raise TypeError("EVIDENCE_GRAPH_SNAPSHOT_IMMUTABLE")
    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = __ior__ = _immutable
    def __deepcopy__(self, memo):
        import copy
        return {copy.deepcopy(k, memo): copy.deepcopy(v, memo) for k, v in self.items()}


def _freeze_json(value: Any) -> Any:
    if isinstance(value, Mapping):
        return _FrozenDict({k: _freeze_json(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(_freeze_json(v) for v in value)
    if isinstance(value, tuple):
        return tuple(_freeze_json(v) for v in value)
    return value


class EvidenceGraph:
    def __init__(self, claims: tuple[ClaimRecord, ...], records: tuple[EvidenceRecord, ...], *,
                 verification_receipts: tuple[EvidenceVerificationReceipt, ...] = (),
                 revocation_receipts: tuple[EvidenceRevocationReceipt, ...] = (),
                 verifier: EvidenceVerifier | None = None,
                 revocation_verifier: EvidenceRevocationVerifier | None = None,
                 source_snapshot_digest: str = "",
                 source_tenant_ref: str = ""):
        if any(not isinstance(x, ClaimRecord) for x in claims):
            raise ValueError("EVIDENCE_CLAIM_TYPE_INVALID")
        if any(not isinstance(x, EvidenceRecord) for x in records):
            raise ValueError("EVIDENCE_RECORD_TYPE_INVALID")
        if any(not isinstance(x, EvidenceVerificationReceipt) for x in verification_receipts):
            raise ValueError("EVIDENCE_RECEIPT_TYPE_INVALID")
        if any(not isinstance(x, EvidenceRevocationReceipt) for x in revocation_receipts):
            raise ValueError("EVIDENCE_REVOCATION_RECEIPT_TYPE_INVALID")
        claim_map = {c.claim_id: c for c in claims}
        record_map = {r.evidence_id: replace(r, payload=_freeze_json(r.payload)) for r in records}
        receipt_map = {r.evidence_id: r for r in verification_receipts}
        revocation_map = {r.evidence_id: r for r in revocation_receipts}
        self.claims = MappingProxyType(claim_map)
        self.records = MappingProxyType(record_map)
        self.receipts = MappingProxyType(receipt_map)
        self.revocations = MappingProxyType(revocation_map)
        self.verifier = verifier
        self.revocation_verifier = revocation_verifier
        if source_snapshot_digest and (
            not isinstance(source_snapshot_digest, str)
            or len(source_snapshot_digest) != 64
            or any(char not in "0123456789abcdef" for char in source_snapshot_digest)
        ):
            raise ValueError("EVIDENCE_GRAPH_SOURCE_SNAPSHOT_DIGEST_INVALID")
        if not isinstance(source_tenant_ref, str):
            raise ValueError("EVIDENCE_GRAPH_SOURCE_TENANT_INVALID")
        self.source_snapshot_digest = source_snapshot_digest
        self.source_tenant_ref = source_tenant_ref
        snapshot_body = {
            "claims": [asdict(x) for x in sorted(self.claims.values(), key=lambda x: x.claim_id)],
            "records": [asdict(x) for x in sorted(self.records.values(), key=lambda x: x.evidence_id)],
            "verification_receipts": [asdict(x) for x in sorted(self.receipts.values(), key=lambda x: x.evidence_id)],
        }
        if self.revocations:
            snapshot_body["revocation_receipts"] = [
                asdict(x) for x in sorted(self.revocations.values(), key=lambda x: x.evidence_id)
            ]
        # Tenant identity is part of a tenant-scoped evidence snapshot. Match the
        # authoritative store snapshot digest so SIR/0.2 can bind the exact slice.
        if source_tenant_ref:
            snapshot_body["tenant_ref"] = source_tenant_ref
        self.snapshot_digest = digest(snapshot_body)
        if (
            len(self.claims) != len(claims) or len(self.records) != len(records)
            or len(self.receipts) != len(verification_receipts)
            or len(self.revocations) != len(revocation_receipts)
        ):
            raise ValueError("EVIDENCE_GRAPH_DUPLICATE_IDS")
        if any(not all((c.claim_id, c.subject_ref, c.predicate_ref, c.object_ref, c.scope_id, c.semantics_version)) for c in claims):
            raise ValueError("EVIDENCE_CLAIM_FIELDS_REQUIRED")
        if any(r.claim_id not in self.claims or not r.evidence_id for r in records):
            raise ValueError("EVIDENCE_RECORD_CLAIM_REFERENCE_INVALID")
        if any(ref not in self.records for ref in self.receipts):
            raise ValueError("EVIDENCE_RECEIPT_RECORD_REFERENCE_INVALID")
        if any(ref not in self.records for ref in self.revocations):
            raise ValueError("EVIDENCE_REVOCATION_RECORD_REFERENCE_INVALID")

    def verify_record(self, evidence_id: str, scope_id: str, *, now: datetime) -> bool:
        """Verify one evidence record without aggregating its semantic polarity."""
        if not isinstance(evidence_id, str) or not evidence_id or not isinstance(scope_id, str) or not scope_id:
            return False
        if not isinstance(now, datetime) or now.tzinfo is None:
            return False
        record = self.records.get(evidence_id)
        receipt = self.receipts.get(evidence_id)
        if record is None or receipt is None or self.verifier is None:
            return False
        if evidence_id in self.revocations:
            return False
        if record.scope_id != scope_id or record.verification is not EvidenceVerification.VERIFIED:
            return False
        if not all((record.source_ref, record.source_family, record.payload_digest)):
            return False
        try:
            if digest(dict(record.payload)) != record.payload_digest:
                return False
            observed = _dt(record.observed_at)
            current = now.astimezone(timezone.utc)
            if observed > current or (record.valid_until and current > _dt(record.valid_until)):
                return False
            return bool(self.verifier.verify(receipt, record, now=now))
        except Exception:
            return False

    def verify_revocation(self, evidence_id: str, *, now: datetime) -> bool:
        receipt = self.revocations.get(evidence_id)
        verifier = self.revocation_verifier
        if receipt is None or verifier is None or not isinstance(now, datetime) or now.tzinfo is None:
            return False
        try:
            return bool(verifier.verify(receipt, now=now))
        except Exception:
            return False

    def assess(self, claim_id: str, scope_id: str, *, now: datetime,
               evidence_ids: tuple[str, ...] | None = None, subject_ref: str = ""):
        if claim_id not in self.claims:
            raise KeyError("EVIDENCE_CLAIM_NOT_FOUND")
        if now.tzinfo is None:
            raise ValueError("EVIDENCE_ASSESSMENT_TIME_MUST_BE_AWARE")
        if self.claims[claim_id].scope_id != scope_id:
            raise ValueError("EVIDENCE_CLAIM_SCOPE_MISMATCH")
        if not isinstance(subject_ref, str):
            raise ValueError("EVIDENCE_ASSESSMENT_SUBJECT_INVALID")
        if evidence_ids is None:
            selected = tuple(r for r in self.records.values() if r.claim_id == claim_id)
        else:
            if len(set(evidence_ids)) != len(evidence_ids):
                raise ValueError("EVIDENCE_ASSESSMENT_DUPLICATE_EVIDENCE_IDS")
            missing = set(evidence_ids) - set(self.records)
            if missing:
                raise KeyError("EVIDENCE_ASSESSMENT_RECORD_NOT_FOUND")
            selected = tuple(self.records[eid] for eid in sorted(evidence_ids))
            if any(r.claim_id != claim_id for r in selected):
                raise ValueError("EVIDENCE_ASSESSMENT_CLAIM_MISMATCH")
        selected = tuple(sorted(selected, key=lambda x: x.evidence_id))
        scoped_snapshot_body = {
            "claim": asdict(self.claims[claim_id]),
            "records": [asdict(r) for r in selected],
            "receipts": [asdict(self.receipts[r.evidence_id]) for r in selected if r.evidence_id in self.receipts],
        }
        selected_revocations = [
            asdict(self.revocations[r.evidence_id]) for r in selected
            if r.evidence_id in self.revocations
        ]
        if selected_revocations:
            scoped_snapshot_body["revocation_receipts"] = selected_revocations
        scoped_snapshot_digest = digest(scoped_snapshot_body)
        supports: dict[str, str] = {}
        refutes: dict[str, str] = {}
        excluded: list[tuple[str, str]] = []
        for rec in selected:
            reason = ""
            if rec.scope_id != scope_id:
                reason = "SCOPE_MISMATCH"
            elif rec.verification is EvidenceVerification.REVOKED or rec.evidence_id in self.revocations:
                reason = "REVOKED"
            elif rec.verification is EvidenceVerification.INVALID:
                reason = "INVALID_VERIFICATION"
            elif rec.verification is not EvidenceVerification.VERIFIED:
                reason = "UNVERIFIED_SOURCE"
            elif rec.polarity not in {"SUPPORTS", "REFUTES"}:
                reason = "INVALID_POLARITY"
            elif not all((rec.source_ref, rec.source_family, rec.payload_digest)):
                reason = "SOURCE_PROVENANCE_MISSING"
            elif not isinstance(rec.payload, Mapping):
                reason = "INVALID_PAYLOAD"
            else:
                try:
                    if digest(dict(rec.payload)) != rec.payload_digest:
                        reason = "PAYLOAD_DIGEST_MISMATCH"
                except (TypeError, ValueError):
                    reason = "INVALID_PAYLOAD"
                if not reason:
                    try:
                        observed = _dt(rec.observed_at)
                        current = now.astimezone(timezone.utc)
                        if observed > current:
                            reason = "FUTURE_EVIDENCE"
                        elif rec.valid_until and current > _dt(rec.valid_until):
                            reason = "EXPIRED"
                    except (ValueError, TypeError):
                        reason = "INVALID_TIMESTAMP"
                if not reason:
                    receipt = self.receipts.get(rec.evidence_id)
                    if receipt is None:
                        reason = "VERIFICATION_ATTESTATION_REQUIRED"
                    elif self.verifier is None:
                        reason = "VERIFIER_UNAVAILABLE"
                    else:
                        try:
                            if not self.verifier.verify(receipt, rec, now=now):
                                reason = "VERIFICATION_ATTESTATION_INVALID"
                        except Exception:
                            reason = "VERIFICATION_ATTESTATION_INVALID"
            if reason:
                excluded.append((rec.evidence_id, reason))
                continue
            (supports if rec.polarity == "SUPPORTS" else refutes).setdefault(rec.source_family, rec.evidence_id)
        value = FourValue.from_bits(bool(supports), bool(refutes))
        assessed_at = now.astimezone(timezone.utc).isoformat()
        base = EvidenceAssessment(value, tuple(sorted(supports.values())), tuple(sorted(refutes.values())),
            tuple(sorted(set(supports) | set(refutes))), tuple(sorted(excluded)),
            claim_id, subject_ref, scope_id, assessed_at, scoped_snapshot_digest, "")
        assessment_digest = digest(_assessment_body(base))
        base = replace(base, assessment_digest=assessment_digest)
        receipt = None
        if self.verifier is not None and hasattr(self.verifier, "sign_assessment"):
            try:
                receipt = self.verifier.sign_assessment(base)
            except Exception:
                receipt = None
        return replace(base, receipt=receipt)
