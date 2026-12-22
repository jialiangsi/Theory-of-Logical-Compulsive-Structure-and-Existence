"""Signed, tenant-scoped P_id revocation snapshots for independent proof replay.

A snapshot is a bounded-time assertion from a separately pinned revocation
authority. It is not a global transparency log; rollback/freshness guarantees
are limited by the configured minimum sequence and maximum snapshot age.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
import json
import re
from typing import Any, Mapping, Protocol


from .eag_ps import digest


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def _ref(value: Any) -> bool:
    return (
        isinstance(value, str) and bool(value.strip())
        and value == value.strip() and len(value) <= 512
        and not any(ch.isspace() or ord(ch) < 32 for ch in value)
    )


def _receipt_ref(value: Any) -> bool:
    return (
        isinstance(value, str)
        and re.fullmatch(r"p-id-receipt-sha256:[0-9a-f]{64}", value) is not None
    )


@dataclass(frozen=True)
class PSIdentityRevocationSnapshotV1:
    tenant_ref: str
    issuer_ref: str
    verifier_id: str
    sequence: int
    issued_at: str
    expires_at: str
    revoked_receipt_refs: tuple[str, ...]
    signature: str
    schema_version: str = "lcse-p-id-revocation-snapshot/1"

    def body(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "tenant_ref": self.tenant_ref,
            "issuer_ref": self.issuer_ref,
            "verifier_id": self.verifier_id,
            "sequence": self.sequence,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "revoked_receipt_refs": list(self.revoked_receipt_refs),
        }

    @property
    def snapshot_digest(self) -> str:
        return digest(self.body())

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if self.schema_version != "lcse-p-id-revocation-snapshot/1":
            issues.append("P_ID_REVOCATION_SCHEMA_UNSUPPORTED")
        if not all(_ref(value) for value in (
            self.tenant_ref, self.issuer_ref, self.verifier_id,
        )):
            issues.append("P_ID_REVOCATION_IDENTITY_INVALID")
        if not self.verifier_id.startswith("ed25519:"):
            issues.append("P_ID_REVOCATION_VERIFIER_ID_INVALID")
        if type(self.sequence) is not int or self.sequence < 1:
            issues.append("P_ID_REVOCATION_SEQUENCE_INVALID")
        if (
            not isinstance(self.revoked_receipt_refs, tuple)
            or self.revoked_receipt_refs != tuple(sorted(set(self.revoked_receipt_refs)))
            or any(not _receipt_ref(value) for value in self.revoked_receipt_refs)
        ):
            issues.append("P_ID_REVOCATION_RECEIPTS_NOT_CANONICAL")
        try:
            issued = datetime.fromisoformat(self.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            if (
                issued.tzinfo is None or expires.tzinfo is None
                or issued.utcoffset() is None or expires.utcoffset() is None
                or expires <= issued
            ):
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            issues.append("P_ID_REVOCATION_TIME_WINDOW_INVALID")
        if not isinstance(self.signature, str) or not re.fullmatch(r"[A-Za-z0-9_-]{86}", self.signature):
            issues.append("P_ID_REVOCATION_SIGNATURE_INVALID")
        return tuple(sorted(set(issues)))


class PSIdentityRevocationSnapshotSigner(Protocol):
    def sign(
        self, *, tenant_ref: str, sequence: int, issued_at: str,
        expires_at: str, revoked_receipt_refs: tuple[str, ...],
    ) -> PSIdentityRevocationSnapshotV1: ...


class PSIdentityRevocationSnapshotVerifier(Protocol):
    def verify(
        self, snapshot: PSIdentityRevocationSnapshotV1, *,
        tenant_ref: str, now: datetime,
    ) -> bool: ...


class Ed25519PSIdentityRevocationSnapshotSigner:
    def __init__(self, signing_key: Any, verifier_id: str, *, issuer_ref: str):
        if not callable(getattr(signing_key, "sign", None)):
            raise ValueError("P_ID_REVOCATION_SIGNING_KEY_INVALID")
        if not isinstance(verifier_id, str) or not verifier_id.startswith("ed25519:"):
            raise ValueError("P_ID_REVOCATION_VERIFIER_ID_INVALID")
        if not _ref(issuer_ref):
            raise ValueError("P_ID_REVOCATION_ISSUER_REF_INVALID")
        self.signing_key = signing_key
        self.verifier_id = verifier_id
        self.issuer_ref = issuer_ref

    def sign(
        self, *, tenant_ref: str, sequence: int, issued_at: str,
        expires_at: str, revoked_receipt_refs: tuple[str, ...],
    ) -> PSIdentityRevocationSnapshotV1:
        unsigned = PSIdentityRevocationSnapshotV1(
            tenant_ref=tenant_ref,
            issuer_ref=self.issuer_ref,
            verifier_id=self.verifier_id,
            sequence=sequence,
            issued_at=issued_at,
            expires_at=expires_at,
            revoked_receipt_refs=revoked_receipt_refs,
            signature="",
        )
        # Validate every field except the signature, which is populated below.
        if unsigned.validate() != ("P_ID_REVOCATION_SIGNATURE_INVALID",):
            raise ValueError("P_ID_REVOCATION_SNAPSHOT_BODY_INVALID")
        try:
            signature = self.signing_key.sign(_canonical(unsigned.body()))
        except Exception:
            raise RuntimeError("P_ID_REVOCATION_SIGNING_FAILED") from None
        if not isinstance(signature, bytes) or len(signature) != 64:
            raise RuntimeError("P_ID_REVOCATION_SIGNER_SIGNATURE_INVALID")
        encoded = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
        signed = PSIdentityRevocationSnapshotV1(
            **{**unsigned.__dict__, "signature": encoded},
        )
        if signed.validate():
            raise ValueError("P_ID_REVOCATION_SIGNED_SNAPSHOT_INVALID")
        return signed


class Ed25519PSIdentityRevocationSnapshotVerifier:
    def __init__(
        self, verification_key: Any, verifier_id: str, *, issuer_ref: str,
        max_age: timedelta = timedelta(minutes=5),
        max_ttl: timedelta = timedelta(minutes=10),
        minimum_sequence: int = 1,
    ):
        if not callable(getattr(verification_key, "verify", None)):
            raise ValueError("P_ID_REVOCATION_VERIFICATION_KEY_INVALID")
        if not isinstance(verifier_id, str) or not verifier_id.startswith("ed25519:"):
            raise ValueError("P_ID_REVOCATION_VERIFIER_ID_INVALID")
        if not _ref(issuer_ref):
            raise ValueError("P_ID_REVOCATION_ISSUER_REF_INVALID")
        if not isinstance(max_age, timedelta) or not timedelta(seconds=1) <= max_age <= timedelta(hours=1):
            raise ValueError("P_ID_REVOCATION_MAX_AGE_INVALID")
        if not isinstance(max_ttl, timedelta) or not timedelta(seconds=1) <= max_ttl <= timedelta(hours=1):
            raise ValueError("P_ID_REVOCATION_MAX_TTL_INVALID")
        if type(minimum_sequence) is not int or minimum_sequence < 1:
            raise ValueError("P_ID_REVOCATION_MINIMUM_SEQUENCE_INVALID")
        self.verification_key = verification_key
        self.verifier_id = verifier_id
        self.issuer_ref = issuer_ref
        self.max_age = max_age
        self.max_ttl = max_ttl
        self.minimum_sequence = minimum_sequence

    def verify(
        self, snapshot: PSIdentityRevocationSnapshotV1, *,
        tenant_ref: str, now: datetime,
    ) -> bool:
        if (
            not isinstance(snapshot, PSIdentityRevocationSnapshotV1)
            or snapshot.validate()
            or not isinstance(now, datetime) or now.tzinfo is None
            or not _ref(tenant_ref)
            or snapshot.tenant_ref != tenant_ref
            or snapshot.issuer_ref != self.issuer_ref
            or snapshot.verifier_id != self.verifier_id
            or snapshot.sequence < self.minimum_sequence
        ):
            return False
        try:
            issued = datetime.fromisoformat(snapshot.issued_at.replace("Z", "+00:00")).astimezone(timezone.utc)
            expires = datetime.fromisoformat(snapshot.expires_at.replace("Z", "+00:00")).astimezone(timezone.utc)
            instant = now.astimezone(timezone.utc)
            if (
                issued > instant or expires < instant
                or instant - issued > self.max_age
                or expires - issued > self.max_ttl
            ):
                return False
            signature = base64.urlsafe_b64decode(snapshot.signature + "=" * (-len(snapshot.signature) % 4))
            if len(signature) != 64:
                return False
            self.verification_key.verify(signature, _canonical(snapshot.body()))
            return True
        except Exception:
            return False
