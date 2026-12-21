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
from typing import Protocol

from .eag_ps import digest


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


class PSTrustVerifier(Protocol):
    verifier_id: str

    def verify(self, receipt: PSTrustReceipt, *, target_structure_ref: str,
               identity_contract_ref: str, scope_id: str, semantic_version: str,
               evidence_snapshot_ref: str, evidence_snapshot_digest: str,
               now: datetime) -> bool: ...


class HMACPSTrustVerifier:
    """Reference attestor. Keep the key outside application code in production."""

    def __init__(self, key: bytes, verifier_id: str):
        if not isinstance(key, bytes) or len(key) < 32 or not isinstance(verifier_id, str) or not verifier_id.strip():
            raise ValueError("P_ID_TRUST_KEY_OR_VERIFIER_INVALID")
        self._key = key
        self.verifier_id = verifier_id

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
