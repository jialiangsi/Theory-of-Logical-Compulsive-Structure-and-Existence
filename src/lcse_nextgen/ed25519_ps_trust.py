"""Asymmetric Ed25519 P(S) trust receipts for production trust boundaries.

The signer accepts a key object exposing sign(bytes), allowing an HSM/KMS
adapter to keep private key material outside the application process.
"""
from __future__ import annotations

import base64
import json
import re
from datetime import datetime, timezone
from typing import Any

from .ps_trust import PSTrustReceipt


def _body(
    receipt_id: str, certificate_ref: str, certificate_digest: str,
    target_structure_ref: str, identity_contract_ref: str, scope_id: str,
    semantic_version: str, evidence_snapshot_ref: str,
    evidence_snapshot_digest: str, checker_ref: str, issuer_ref: str,
    issued_at: str, expires_at: str, verifier_id: str,
) -> dict[str, str]:
    return {
        "receipt_id": receipt_id,
        "certificate_ref": certificate_ref,
        "certificate_digest": certificate_digest,
        "target_structure_ref": target_structure_ref,
        "identity_contract_ref": identity_contract_ref,
        "scope_id": scope_id,
        "semantic_version": semantic_version,
        "evidence_snapshot_ref": evidence_snapshot_ref,
        "evidence_snapshot_digest": evidence_snapshot_digest,
        "checker_ref": checker_ref,
        "issuer_ref": issuer_ref,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "verifier_id": verifier_id,
    }


def _payload(receipt: PSTrustReceipt) -> bytes:
    return json.dumps(
        _body(
            receipt.receipt_id, receipt.certificate_ref, receipt.certificate_digest,
            receipt.target_structure_ref, receipt.identity_contract_ref, receipt.scope_id,
            receipt.semantic_version, receipt.evidence_snapshot_ref,
            receipt.evidence_snapshot_digest, receipt.checker_ref, receipt.issuer_ref,
            receipt.issued_at, receipt.expires_at, receipt.verifier_id,
        ),
        sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def _valid_digest(value: Any) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(char in "0123456789abcdef" for char in value)
    )


def _time_window(issued_at: str, expires_at: str):
    issued = datetime.fromisoformat(issued_at.replace("Z", "+00:00"))
    expires = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    if issued.tzinfo is None or expires.tzinfo is None or expires <= issued:
        raise ValueError("P_ID_TRUST_RECEIPT_TIME_WINDOW_INVALID")
    return issued.astimezone(timezone.utc), expires.astimezone(timezone.utc)


class Ed25519PSTrustSigner:
    """Create Ed25519 receipts; signing_key may be an HSM/KMS adapter."""

    def __init__(
        self, signing_key: Any, verifier_id: str, *,
        checker_ref: str, issuer_ref: str,
    ):
        if not callable(getattr(signing_key, "sign", None)):
            raise ValueError("P_ID_TRUST_ED25519_SIGNER_INVALID")
        if not isinstance(verifier_id, str) or not verifier_id.startswith("ed25519:"):
            raise ValueError("P_ID_TRUST_ED25519_VERIFIER_ID_INVALID")
        if not isinstance(checker_ref, str) or not checker_ref.strip():
            raise ValueError("P_ID_TRUST_CHECKER_REF_INVALID")
        if not isinstance(issuer_ref, str) or not issuer_ref.strip():
            raise ValueError("P_ID_TRUST_ISSUER_REF_INVALID")
        self.signing_key = signing_key
        self.verifier_id = verifier_id
        self.checker_ref = checker_ref
        self.issuer_ref = issuer_ref

    def sign(
        self, *, receipt_id: str, certificate_ref: str, certificate_digest: str,
        target_structure_ref: str, identity_contract_ref: str, scope_id: str,
        semantic_version: str, evidence_snapshot_ref: str,
        evidence_snapshot_digest: str, checker_ref: str, issuer_ref: str,
        issued_at: str, expires_at: str,
    ) -> PSTrustReceipt:
        refs = (
            receipt_id, certificate_ref, target_structure_ref, identity_contract_ref,
            scope_id, semantic_version, evidence_snapshot_ref, checker_ref, issuer_ref,
            issued_at, expires_at,
        )
        if any(not isinstance(value, str) or not value.strip() for value in refs):
            raise ValueError("P_ID_TRUST_RECEIPT_REQUIRED_FIELDS_INVALID")
        if checker_ref != self.checker_ref or issuer_ref != self.issuer_ref:
            raise ValueError("P_ID_TRUST_ISSUER_OR_CHECKER_NOT_TRUSTED")
        if not _valid_digest(certificate_digest) or not _valid_digest(evidence_snapshot_digest):
            raise ValueError("P_ID_TRUST_RECEIPT_DIGEST_INVALID")
        _time_window(issued_at, expires_at)
        unsigned = PSTrustReceipt(
            receipt_id, certificate_ref, certificate_digest, target_structure_ref,
            identity_contract_ref, scope_id, semantic_version, evidence_snapshot_ref,
            evidence_snapshot_digest, checker_ref, issuer_ref, issued_at, expires_at,
            self.verifier_id, "",
        )
        try:
            signature = self.signing_key.sign(_payload(unsigned))
        except Exception:
            raise RuntimeError("P_ID_TRUST_SIGNING_FAILED") from None
        if not isinstance(signature, bytes) or len(signature) != 64:
            raise RuntimeError("P_ID_TRUST_SIGNER_RETURNED_INVALID_SIGNATURE")
        encoded = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
        return PSTrustReceipt(
            receipt_id, certificate_ref, certificate_digest, target_structure_ref,
            identity_contract_ref, scope_id, semantic_version, evidence_snapshot_ref,
            evidence_snapshot_digest, checker_ref, issuer_ref, issued_at, expires_at,
            self.verifier_id, encoded,
        )


class Ed25519PSTrustVerifier:
    """Verify Ed25519 P(S) receipts using a pinned public key."""

    def __init__(
        self, verification_key: Any, verifier_id: str, *,
        checker_ref: str, issuer_ref: str,
    ):
        if not callable(getattr(verification_key, "verify", None)):
            raise ValueError("P_ID_TRUST_ED25519_VERIFIER_INVALID")
        if not isinstance(verifier_id, str) or not verifier_id.startswith("ed25519:"):
            raise ValueError("P_ID_TRUST_ED25519_VERIFIER_ID_INVALID")
        if not isinstance(checker_ref, str) or not checker_ref.strip():
            raise ValueError("P_ID_TRUST_CHECKER_REF_INVALID")
        if not isinstance(issuer_ref, str) or not issuer_ref.strip():
            raise ValueError("P_ID_TRUST_ISSUER_REF_INVALID")
        self.verification_key = verification_key
        self.verifier_id = verifier_id
        self.checker_ref = checker_ref
        self.issuer_ref = issuer_ref

    def verify(
        self, receipt: PSTrustReceipt, *, target_structure_ref: str,
        identity_contract_ref: str, scope_id: str, semantic_version: str,
        evidence_snapshot_ref: str, evidence_snapshot_digest: str,
        now: datetime,
    ) -> bool:
        if (
            not isinstance(receipt, PSTrustReceipt)
            or not isinstance(now, datetime) or now.tzinfo is None
            or receipt.verifier_id != self.verifier_id
            or receipt.checker_ref != self.checker_ref
            or receipt.issuer_ref != self.issuer_ref
        ):
            return False
        if (
            receipt.target_structure_ref != target_structure_ref
            or receipt.identity_contract_ref != identity_contract_ref
            or receipt.scope_id != scope_id
            or receipt.semantic_version != semantic_version
            or receipt.evidence_snapshot_ref != evidence_snapshot_ref
            or receipt.evidence_snapshot_digest != evidence_snapshot_digest
            or not _valid_digest(receipt.certificate_digest)
            or not _valid_digest(receipt.evidence_snapshot_digest)
            or not re.fullmatch(r"[A-Za-z0-9_-]{86}", receipt.signature or "")
        ):
            return False
        try:
            issued, expires = _time_window(receipt.issued_at, receipt.expires_at)
            instant = now.astimezone(timezone.utc)
            if issued > instant or expires <= instant:
                return False
            signature = base64.urlsafe_b64decode(receipt.signature + "==")
            self.verification_key.verify(signature, _payload(receipt))
            return True
        except Exception:
            return False
