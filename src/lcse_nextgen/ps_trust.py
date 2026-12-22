"""Trusted attestation binding a P(S) certificate to a local identity frame.

HMAC is a reference/test verifier. Production issuers must use managed asymmetric
keys and an independently operated P(S) checker.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Mapping, Protocol

from .eag_ps import (CandidateGeneration, GenerationStatus, PSStatus, PSCheckStatus,
    PSResourceLimitError, check_ps_certificate, check_ps_certificate_detailed,
    validate_candidate_generation)
from .model import FourValue
from .evidence import EvidenceGraph
from .ps_evidence import PSEvidenceBinding, build_ps_evidence_bindings, derive_ps_truth_table

from .eag_ps import canonical_json, digest


@dataclass(frozen=True)
class PSTrustReceipt:
    receipt_id: str
    certificate_ref: str
    certificate_digest: str
    target_structure_ref: str
    identity_contract_ref: str
    scope_id: str
    semantic_version: str
    evidence_snapshot_ref: str
    evidence_snapshot_digest: str
    checker_ref: str
    issuer_ref: str
    issued_at: str
    expires_at: str
    verifier_id: str
    signature: str


class PSTrustAdmissionStatus(str, Enum):
    PASS="PASS"
    FAIL="FAIL"
    INCONCLUSIVE="INCONCLUSIVE"

@dataclass(frozen=True)
class PSTrustAdmissionResult:
    status:PSTrustAdmissionStatus
    issues:tuple[str,...]=()

class PSTrustVerifier(Protocol):
    verifier_id: str

    def verify(self, receipt: PSTrustReceipt, *, target_structure_ref: str,
               identity_contract_ref: str, scope_id: str, semantic_version: str,
               evidence_snapshot_ref: str, evidence_snapshot_digest: str,
               now: datetime) -> bool: ...


class HMACPSTrustVerifier:
    """Reference attestor. Keep the key outside application code in production."""

    def __init__(
        self, key: bytes, verifier_id: str, *,
        checker_ref: str | None = None, issuer_ref: str | None = None,
    ):
        if not isinstance(key, bytes) or len(key) < 32 or not isinstance(verifier_id, str) or not verifier_id.strip():
            raise ValueError("P_ID_TRUST_KEY_OR_VERIFIER_INVALID")
        if checker_ref is not None and (not isinstance(checker_ref,str) or not checker_ref.strip()):
            raise ValueError("P_ID_TRUST_CHECKER_REF_INVALID")
        if issuer_ref is not None and (not isinstance(issuer_ref,str) or not issuer_ref.strip()):
            raise ValueError("P_ID_TRUST_ISSUER_REF_INVALID")
        self._key = key
        self.verifier_id = verifier_id
        self.checker_ref = checker_ref
        self.issuer_ref = issuer_ref

    @staticmethod
    def _body(receipt_id: str, certificate_ref: str, certificate_digest: str,
              target_structure_ref: str, identity_contract_ref: str, scope_id: str,
              semantic_version: str, evidence_snapshot_ref: str,
              evidence_snapshot_digest: str, checker_ref: str, issuer_ref: str,
              issued_at: str, expires_at: str, verifier_id: str) -> dict:
        return {
            "receipt_id": receipt_id, "certificate_ref": certificate_ref,
            "certificate_digest": certificate_digest, "target_structure_ref": target_structure_ref,
            "identity_contract_ref": identity_contract_ref, "scope_id": scope_id,
            "semantic_version": semantic_version, "evidence_snapshot_ref": evidence_snapshot_ref,
            "evidence_snapshot_digest": evidence_snapshot_digest, "checker_ref": checker_ref,
            "issuer_ref": issuer_ref, "issued_at": issued_at, "expires_at": expires_at,
            "verifier_id": verifier_id,
        }

    def sign(self, *, receipt_id: str, certificate_ref: str, certificate_digest: str,
             target_structure_ref: str, identity_contract_ref: str, scope_id: str,
             semantic_version: str, evidence_snapshot_ref: str, evidence_snapshot_digest: str,
             checker_ref: str, issuer_ref: str, issued_at: str, expires_at: str) -> PSTrustReceipt:
        refs = (receipt_id, certificate_ref, target_structure_ref, identity_contract_ref,
            scope_id, semantic_version, evidence_snapshot_ref, checker_ref, issuer_ref,
            issued_at, expires_at)
        if any(not isinstance(x, str) or not x.strip() for x in refs):
            raise ValueError("P_ID_TRUST_RECEIPT_REQUIRED_FIELDS_INVALID")
        if self.checker_ref is not None and checker_ref != self.checker_ref:
            raise ValueError("P_ID_TRUST_CHECKER_REF_NOT_TRUSTED")
        if self.issuer_ref is not None and issuer_ref != self.issuer_ref:
            raise ValueError("P_ID_TRUST_ISSUER_REF_NOT_TRUSTED")
        for value in (certificate_digest, evidence_snapshot_digest):
            if not isinstance(value, str) or len(value) != 64 or any(x not in "0123456789abcdef" for x in value):
                raise ValueError("P_ID_TRUST_RECEIPT_DIGEST_INVALID")
        try:
            issued = datetime.fromisoformat(issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            if issued.tzinfo is None or expires.tzinfo is None or expires <= issued:
                raise ValueError
        except (TypeError, ValueError, AttributeError):
            raise ValueError("P_ID_TRUST_RECEIPT_TIME_WINDOW_INVALID") from None
        body = self._body(receipt_id, certificate_ref, certificate_digest,
            target_structure_ref, identity_contract_ref, scope_id, semantic_version,
            evidence_snapshot_ref, evidence_snapshot_digest, checker_ref, issuer_ref,
            issued_at, expires_at, self.verifier_id)
        signature = hmac.new(self._key, json.dumps(body, sort_keys=True,
            separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8"),
            hashlib.sha256).hexdigest()
        return PSTrustReceipt(receipt_id, certificate_ref, certificate_digest,
            target_structure_ref, identity_contract_ref, scope_id, semantic_version,
            evidence_snapshot_ref, evidence_snapshot_digest, checker_ref, issuer_ref,
            issued_at, expires_at, self.verifier_id, signature)

    def verify(self, receipt: PSTrustReceipt, *, target_structure_ref: str,
               identity_contract_ref: str, scope_id: str, semantic_version: str,
               evidence_snapshot_ref: str, evidence_snapshot_digest: str,
               now: datetime) -> bool:
        if not isinstance(receipt, PSTrustReceipt) or not isinstance(now, datetime) or now.tzinfo is None:
            return False
        expected_binding = (
            receipt.target_structure_ref, receipt.identity_contract_ref, receipt.scope_id,
            receipt.semantic_version, receipt.evidence_snapshot_ref, receipt.evidence_snapshot_digest)
        supplied_binding = (
            target_structure_ref, identity_contract_ref, scope_id, semantic_version,
            evidence_snapshot_ref, evidence_snapshot_digest)
        if expected_binding != supplied_binding or receipt.verifier_id != self.verifier_id:
            return False
        if self.checker_ref is not None and receipt.checker_ref != self.checker_ref:
            return False
        if self.issuer_ref is not None and receipt.issuer_ref != self.issuer_ref:
            return False
        try:
            issued = datetime.fromisoformat(receipt.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(receipt.expires_at.replace("Z", "+00:00"))
            if issued.tzinfo is None or expires.tzinfo is None:
                return False
            now_utc = now.astimezone(timezone.utc)
            if issued.astimezone(timezone.utc) > now_utc or expires.astimezone(timezone.utc) <= now_utc:
                return False
            body = self._body(receipt.receipt_id, receipt.certificate_ref,
                receipt.certificate_digest, receipt.target_structure_ref,
                receipt.identity_contract_ref, receipt.scope_id, receipt.semantic_version,
                receipt.evidence_snapshot_ref, receipt.evidence_snapshot_digest,
                receipt.checker_ref, receipt.issuer_ref, receipt.issued_at,
                receipt.expires_at, receipt.verifier_id)
            expected = hmac.new(self._key, json.dumps(body, sort_keys=True,
                separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8"),
                hashlib.sha256).hexdigest()
            return hmac.compare_digest(expected, receipt.signature)
        except (TypeError, ValueError, AttributeError):
            return False


def p_id_trust_receipt_digest(receipt: PSTrustReceipt) -> str:
    if not isinstance(receipt, PSTrustReceipt):
        raise TypeError("P_ID_TRUST_RECEIPT_TYPE_INVALID")
    return digest(asdict(receipt))


def _verify_ps_trust_admission_legacy(
    receipt: PSTrustReceipt,
    *,
    certificate: Mapping[str, object],
    generation: CandidateGeneration,
    universe: tuple[str, ...],
    target: tuple[str, ...],
    truth_table: Mapping[str, Mapping[str, object]],
    evidence_graph: EvidenceGraph,
    evidence_bindings: tuple[PSEvidenceBinding, ...],
    verifier: PSTrustVerifier,
    certificate_ref: str,
    target_structure_ref: str,
    identity_contract_ref: str,
    scope_id: str,
    semantic_version: str,
    evidence_snapshot_ref: str,
    anchor_ref: str,
    precision: str,
    claim_id: str,
    checker_ref: str,
    issuer_ref: str,
    now: datetime,
) -> bool:
    """Verify a P(S) certificate, its evidence closure, and its signed trust binding.

    This admits only a complete certificate within the frozen finite grammar.
    The receipt attests that the named checker independently bound the complete
    truth table to the supplied evidence snapshot; the local verifier additionally
    checks that every cited evidence record belongs to the target claim and is
    currently valid. It does not claim global/open-domain completeness.
    """
    try:
        if (
            not isinstance(receipt, PSTrustReceipt)
            or not isinstance(certificate, Mapping)
            or not isinstance(evidence_graph, EvidenceGraph)
            or not isinstance(now, datetime)
            or now.tzinfo is None
            or not validate_candidate_generation(generation)
            or generation.status is not GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
            or certificate.get("status") != PSStatus.CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE.value
        ):
            return False
        if not all(
            isinstance(value, str) and value.strip()
            for value in (
                certificate_ref, target_structure_ref, identity_contract_ref,
                scope_id, semantic_version, evidence_snapshot_ref, anchor_ref,
                precision, claim_id, checker_ref, issuer_ref,
            )
        ):
            return False
        if (
            receipt.certificate_ref != certificate_ref
            or receipt.certificate_digest != digest(dict(certificate))
            or receipt.checker_ref != checker_ref
            or receipt.issuer_ref != issuer_ref
            or evidence_graph.snapshot_digest != receipt.evidence_snapshot_digest
        ):
            return False
        claim = evidence_graph.claims.get(claim_id)
        if (
            claim is None
            or claim.subject_ref != target_structure_ref
            or claim.predicate_ref != identity_contract_ref
            or claim.object_ref != canonical_json({"universe": universe, "target": target})
            or claim.scope_id != scope_id
            or claim.semantics_version != semantic_version
        ):
            return False
        refs = tuple(certificate.get("evidence_refs", ()))
        if not refs or refs != tuple(sorted(set(refs))):
            return False
        for evidence_id in refs:
            record = evidence_graph.records.get(evidence_id)
            if (
                record is None
                or record.scope_id != scope_id
                or not evidence_graph.verify_record(evidence_id, scope_id, now=now)
            ):
                return False
        expected_bindings = build_ps_evidence_bindings(
            evidence_graph, universe=universe, schema=dict(generation.manifest.schema),
            scope_id=scope_id, semantic_version=semantic_version,
        )
        if evidence_bindings != expected_bindings:
            return False
        projection = derive_ps_truth_table(
            generation, universe=universe, evidence_graph=evidence_graph,
            bindings=expected_bindings, scope_id=scope_id,
            semantic_version=semantic_version, now=now,
            frame_claim_id=claim_id, target_structure_ref=target_structure_ref,
            identity_contract_ref=identity_contract_ref, target=target,
        )
        if projection.evidence_snapshot_digest != receipt.evidence_snapshot_digest:
            return inconclusive("P_ID_EVIDENCE_SNAPSHOT_CHANGED_REVALIDATION_REQUIRED")
        if (
            projection.evidence_refs != refs
            or dict(projection.truth_table) != {
                candidate_id: dict(row) for candidate_id, row in truth_table.items()
            }
        ):
            return False
        if not check_ps_certificate(
            certificate, generation=generation, universe=universe, target=target,
            truth_table=projection.truth_table, anchor_ref=anchor_ref, scope_ref=scope_id,
            evidence_refs=projection.evidence_refs, precision=precision,
        ):
            return False
        return verifier.verify(
            receipt, target_structure_ref=target_structure_ref,
            identity_contract_ref=identity_contract_ref, scope_id=scope_id,
            semantic_version=semantic_version,
            evidence_snapshot_ref=evidence_snapshot_ref,
            evidence_snapshot_digest=evidence_graph.snapshot_digest, now=now,
        )
    except (TypeError, ValueError, KeyError, AttributeError, IndexError):
        return False


def verify_ps_trust_admission_detailed(
    receipt: PSTrustReceipt,
    *,
    certificate: Mapping[str, object],
    generation: CandidateGeneration,
    universe: tuple[str, ...],
    target: tuple[str, ...],
    truth_table: Mapping[str, Mapping[str, object]],
    evidence_graph: EvidenceGraph,
    evidence_bindings: tuple[PSEvidenceBinding, ...],
    verifier: PSTrustVerifier,
    certificate_ref: str,
    target_structure_ref: str,
    identity_contract_ref: str,
    scope_id: str,
    semantic_version: str,
    evidence_snapshot_ref: str,
    anchor_ref: str,
    precision: str,
    claim_id: str,
    checker_ref: str,
    issuer_ref: str,
    now: datetime,
) -> PSTrustAdmissionResult:
    """Return PASS/FAIL/INCONCLUSIVE without collapsing epistemic or budget states."""
    def inconclusive(issue: str) -> PSTrustAdmissionResult:
        return PSTrustAdmissionResult(PSTrustAdmissionStatus.INCONCLUSIVE, (issue,))

    def rejected(issue: str) -> PSTrustAdmissionResult:
        return PSTrustAdmissionResult(PSTrustAdmissionStatus.FAIL, (issue,))

    try:
        if (
            not isinstance(receipt, PSTrustReceipt)
            or not isinstance(certificate, Mapping)
            or not isinstance(evidence_graph, EvidenceGraph)
            or not isinstance(now, datetime)
            or now.tzinfo is None
            or not isinstance(generation, CandidateGeneration)
        ):
            return rejected("P_ID_TRUST_INPUT_SHAPE_INVALID")
        if not validate_candidate_generation(generation):
            return rejected("P_ID_CANDIDATE_GENERATION_INVALID")
        if (
            generation.status is not GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
            or certificate.get("status") != PSStatus.CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE.value
        ):
            return inconclusive("P_ID_CANDIDATE_LANGUAGE_OR_CERTIFICATE_INCOMPLETE")

        issued = datetime.fromisoformat(receipt.issued_at.replace("Z", "+00:00"))
        expires = datetime.fromisoformat(receipt.expires_at.replace("Z", "+00:00"))
        if issued.tzinfo is None or expires.tzinfo is None:
            return rejected("P_ID_TRUST_RECEIPT_TIME_WINDOW_INVALID")
        now_utc = now.astimezone(timezone.utc)
        if expires.astimezone(timezone.utc) <= now_utc:
            return inconclusive("P_ID_TRUST_RECEIPT_EXPIRED")
        if issued.astimezone(timezone.utc) > now_utc:
            return rejected("P_ID_TRUST_RECEIPT_NOT_YET_VALID")

        if (
            receipt.certificate_ref != certificate_ref
            or receipt.certificate_digest != digest(dict(certificate))
            or receipt.target_structure_ref != target_structure_ref
            or receipt.identity_contract_ref != identity_contract_ref
            or receipt.scope_id != scope_id
            or receipt.semantic_version != semantic_version
            or receipt.evidence_snapshot_ref != evidence_snapshot_ref
            or receipt.checker_ref != checker_ref
            or receipt.issuer_ref != issuer_ref
        ):
            return rejected("P_ID_TRUST_RECEIPT_BINDING_MISMATCH")
        if not verifier.verify(
            receipt, target_structure_ref=target_structure_ref,
            identity_contract_ref=identity_contract_ref, scope_id=scope_id,
            semantic_version=semantic_version,
            evidence_snapshot_ref=evidence_snapshot_ref,
            evidence_snapshot_digest=receipt.evidence_snapshot_digest, now=now,
        ):
            return rejected("P_ID_TRUST_RECEIPT_SIGNATURE_INVALID")
        if evidence_graph.snapshot_digest != receipt.evidence_snapshot_digest:
            return inconclusive("P_ID_EVIDENCE_SNAPSHOT_CHANGED_REVALIDATION_REQUIRED")

        claim = evidence_graph.claims.get(claim_id)
        if claim is None:
            return inconclusive("P_ID_FRAME_CLAIM_MISSING")
        if (
            claim.subject_ref != target_structure_ref
            or claim.predicate_ref != identity_contract_ref
            or claim.object_ref != canonical_json({"universe": universe, "target": target})
            or claim.scope_id != scope_id
            or claim.semantics_version != semantic_version
        ):
            return rejected("P_ID_FRAME_CLAIM_BINDING_MISMATCH")
        frame_assessment = evidence_graph.assess(
            claim_id, scope_id, now=now, subject_ref=target_structure_ref,
        )
        if frame_assessment.value in {FourValue.UNKNOWN, FourValue.CONFLICT}:
            return inconclusive("P_ID_FRAME_CLAIM_EVIDENCE_INCONCLUSIVE")
        if frame_assessment.value is FourValue.FALSE:
            return rejected("P_ID_FRAME_CLAIM_REFUTED")
        if frame_assessment.value is not FourValue.TRUE:
            return inconclusive("P_ID_FRAME_CLAIM_NOT_ESTABLISHED")

        refs = tuple(certificate.get("evidence_refs", ()))
        if not refs or refs != tuple(sorted(set(refs))):
            return inconclusive("P_ID_EVIDENCE_REFERENCE_SET_INCOMPLETE")
        for evidence_id in refs:
            record = evidence_graph.records.get(evidence_id)
            if record is None:
                return inconclusive("P_ID_EVIDENCE_RECORD_MISSING:" + str(evidence_id))
            if record.scope_id != scope_id:
                return rejected("P_ID_EVIDENCE_SCOPE_MISMATCH:" + evidence_id)
            if record.valid_until:
                record_expires = datetime.fromisoformat(record.valid_until.replace("Z", "+00:00"))
                if record_expires.tzinfo is None:
                    return rejected("P_ID_EVIDENCE_EXPIRY_INVALID:" + evidence_id)
                if record_expires.astimezone(timezone.utc) <= now_utc:
                    return inconclusive("P_ID_EVIDENCE_EXPIRED:" + evidence_id)
            if not evidence_graph.verify_record(evidence_id, scope_id, now=now):
                return rejected("P_ID_EVIDENCE_VERIFICATION_FAILED:" + evidence_id)

        expected_bindings = build_ps_evidence_bindings(
            evidence_graph, universe=universe, schema=dict(generation.manifest.schema),
            scope_id=scope_id, semantic_version=semantic_version,
        )
        if evidence_bindings != expected_bindings:
            return rejected("P_ID_EVIDENCE_BINDING_SET_MISMATCH")
        projection = derive_ps_truth_table(
            generation, universe=universe, evidence_graph=evidence_graph,
            bindings=expected_bindings, scope_id=scope_id,
            semantic_version=semantic_version, now=now,
            frame_claim_id=claim_id, target_structure_ref=target_structure_ref,
            identity_contract_ref=identity_contract_ref, target=target,
        )
        if (
            projection.evidence_snapshot_digest != receipt.evidence_snapshot_digest
            or projection.evidence_refs != refs
            or dict(projection.truth_table) != {
                candidate_id: dict(row) for candidate_id, row in truth_table.items()
            }
        ):
            return rejected("P_ID_DERIVED_TRUTH_TABLE_BINDING_MISMATCH")
        if any(
            value in {FourValue.UNKNOWN, FourValue.CONFLICT}
            for row in projection.truth_table.values() for value in row.values()
        ):
            return inconclusive("P_ID_PREDICATE_EVIDENCE_UNKNOWN_OR_CONFLICT")
        if any(
            value not in {FourValue.TRUE, FourValue.FALSE}
            for row in projection.truth_table.values() for value in row.values()
        ):
            return rejected("P_ID_PREDICATE_TRUTH_VALUE_INVALID")

        checked = check_ps_certificate_detailed(
            certificate, generation=generation, universe=universe, target=target,
            truth_table=projection.truth_table, anchor_ref=anchor_ref,
            scope_ref=scope_id, evidence_refs=projection.evidence_refs,
            precision=precision,
        )
        if checked.status is PSCheckStatus.INCONCLUSIVE_RESOURCE_LIMIT:
            return inconclusive("P_ID_CERTIFICATE_CHECKER_RESOURCE_LIMIT:" + ",".join(checked.issues))
        if checked.status is PSCheckStatus.INCONCLUSIVE_EVIDENCE:
            return inconclusive("P_ID_CERTIFICATE_EVIDENCE_INCONCLUSIVE:" + ",".join(checked.issues))
        if checked.status is not PSCheckStatus.PASS:
            return rejected("P_ID_CERTIFICATE_CHECK_FAILED:" + ",".join(checked.issues))

        if not _verify_ps_trust_admission_legacy(
            receipt, certificate=certificate, generation=generation,
            universe=universe, target=target, truth_table=truth_table,
            evidence_graph=evidence_graph, evidence_bindings=evidence_bindings,
            verifier=verifier, certificate_ref=certificate_ref,
            target_structure_ref=target_structure_ref,
            identity_contract_ref=identity_contract_ref, scope_id=scope_id,
            semantic_version=semantic_version, evidence_snapshot_ref=evidence_snapshot_ref,
            anchor_ref=anchor_ref, precision=precision, claim_id=claim_id,
            checker_ref=checker_ref, issuer_ref=issuer_ref, now=now,
        ):
            return rejected("P_ID_TRUST_ADMISSION_LEGACY_BINDING_CHECK_FAILED")
        return PSTrustAdmissionResult(PSTrustAdmissionStatus.PASS, ())
    except PSResourceLimitError as exc:
        return inconclusive("P_ID_RESOURCE_LIMIT:" + str(exc))
    except (TypeError, ValueError, KeyError, AttributeError, IndexError):
        return rejected("P_ID_TRUST_ADMISSION_VALIDATION_ERROR")


def verify_ps_trust_admission(
    receipt: PSTrustReceipt,
    *,
    certificate: Mapping[str, object],
    generation: CandidateGeneration,
    universe: tuple[str, ...],
    target: tuple[str, ...],
    truth_table: Mapping[str, Mapping[str, object]],
    evidence_graph: EvidenceGraph,
    evidence_bindings: tuple[PSEvidenceBinding, ...],
    verifier: PSTrustVerifier,
    certificate_ref: str,
    target_structure_ref: str,
    identity_contract_ref: str,
    scope_id: str,
    semantic_version: str,
    evidence_snapshot_ref: str,
    anchor_ref: str,
    precision: str,
    claim_id: str,
    checker_ref: str,
    issuer_ref: str,
    now: datetime,
) -> bool:
    """Boolean compatibility wrapper; use detailed admission for epistemic status."""
    return verify_ps_trust_admission_detailed(
        receipt, certificate=certificate, generation=generation, universe=universe,
        target=target, truth_table=truth_table, evidence_graph=evidence_graph,
        evidence_bindings=evidence_bindings, verifier=verifier,
        certificate_ref=certificate_ref, target_structure_ref=target_structure_ref,
        identity_contract_ref=identity_contract_ref, scope_id=scope_id,
        semantic_version=semantic_version, evidence_snapshot_ref=evidence_snapshot_ref,
        anchor_ref=anchor_ref, precision=precision, claim_id=claim_id,
        checker_ref=checker_ref, issuer_ref=issuer_ref, now=now,
    ).status is PSTrustAdmissionStatus.PASS
