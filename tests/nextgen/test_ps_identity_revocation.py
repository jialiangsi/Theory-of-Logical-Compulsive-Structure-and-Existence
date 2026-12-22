from __future__ import annotations

import base64
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile
from lcse_nextgen.ps_identity_revocation import (
    Ed25519PSIdentityRevocationSnapshotSigner,
    Ed25519PSIdentityRevocationSnapshotVerifier,
)


NOW = datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc)
ISSUER = "issuer:p-id-revocation:test"
VERIFIER_ID = "ed25519:p-id-revocation:test"
RECEIPT_A = "p-id-receipt-sha256:" + "a" * 64
RECEIPT_B = "p-id-receipt-sha256:" + "b" * 64


def make_snapshot(*, revoked=(), sequence=7, issued_delta=timedelta(minutes=1),
                  expires_delta=timedelta(minutes=2)):
    private = Ed25519PrivateKey.generate()
    signer = Ed25519PSIdentityRevocationSnapshotSigner(
        private, VERIFIER_ID, issuer_ref=ISSUER,
    )
    verifier = Ed25519PSIdentityRevocationSnapshotVerifier(
        private.public_key(), VERIFIER_ID, issuer_ref=ISSUER,
        max_age=timedelta(minutes=5), max_ttl=timedelta(minutes=10),
        minimum_sequence=5,
    )
    snapshot = signer.sign(
        tenant_ref="tenant:alpha",
        sequence=sequence,
        issued_at=(NOW - issued_delta).isoformat(),
        expires_at=(NOW + expires_delta).isoformat(),
        revoked_receipt_refs=tuple(sorted(revoked)),
    )
    return snapshot, verifier, private


def test_signed_p_id_revocation_snapshot_is_tenant_scoped_fresh_and_content_addressed():
    snapshot, verifier, _ = make_snapshot()
    assert snapshot.validate() == ()
    assert snapshot.snapshot_digest
    assert verifier.verify(snapshot, tenant_ref="tenant:alpha", now=NOW)
    assert not verifier.verify(snapshot, tenant_ref="tenant:other", now=NOW)


def test_p_id_revocation_snapshot_rejects_stale_expired_and_rollback_sequence():
    stale, verifier, _ = make_snapshot(issued_delta=timedelta(minutes=6))
    assert not verifier.verify(stale, tenant_ref="tenant:alpha", now=NOW)

    expired, verifier, _ = make_snapshot(expires_delta=timedelta(seconds=-1))
    assert not verifier.verify(expired, tenant_ref="tenant:alpha", now=NOW)

    rollback, verifier, _ = make_snapshot(sequence=4)
    assert not verifier.verify(rollback, tenant_ref="tenant:alpha", now=NOW)


def test_worker_p_id_revocation_gate_distinguishes_active_revoked_and_untrusted():
    active, verifier, _ = make_snapshot()
    revoked, _, _ = make_snapshot(revoked=(RECEIPT_A,))
    profile = object.__new__(HMACReferenceTrustProfile)
    profile.ps_identity_revocation_authorities = {
        (ISSUER, VERIFIER_ID): verifier,
    }

    assert profile._verify_p_id_revocation(
        active, RECEIPT_A, "tenant:alpha", NOW,
    ) is True
    assert profile._verify_p_id_revocation(
        revoked, RECEIPT_A, "tenant:alpha", NOW,
    ) is False
    assert profile._verify_p_id_revocation(
        active, RECEIPT_B, "tenant:alpha", NOW,
    ) is True

    profile.ps_identity_revocation_authorities = {}
    assert profile._verify_p_id_revocation(
        active, RECEIPT_A, "tenant:alpha", NOW,
    ) is None


def test_trust_profile_parser_pins_separate_p_id_revocation_authority():
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    profile = object.__new__(HMACReferenceTrustProfile)
    parsed = profile._parse_ps_identity_revocation_authorities([{
        "issuer_ref": ISSUER,
        "verifier_id": VERIFIER_ID,
        "key_b64": base64.b64encode(public).decode("ascii"),
        "max_age_seconds": 300,
        "max_ttl_seconds": 600,
        "minimum_sequence": 5,
    }])
    assert set(parsed) == {(ISSUER, VERIFIER_ID)}

    with pytest.raises(ValueError, match="DUPLICATE"):
        profile._parse_ps_identity_revocation_authorities([
            {
                "issuer_ref": ISSUER,
                "verifier_id": VERIFIER_ID,
                "key_b64": base64.b64encode(public).decode("ascii"),
                "max_age_seconds": 300,
                "max_ttl_seconds": 600,
                "minimum_sequence": 5,
            },
            {
                "issuer_ref": ISSUER,
                "verifier_id": VERIFIER_ID,
                "key_b64": base64.b64encode(public).decode("ascii"),
                "max_age_seconds": 300,
                "max_ttl_seconds": 600,
                "minimum_sequence": 5,
            },
        ])


def test_revocation_snapshot_rejects_noncanonical_and_malformed_receipt_refs():
    snapshot, _, _ = make_snapshot()
    assert snapshot.validate() == ()
    malformed = replace(snapshot, revoked_receipt_refs=("not-a-receipt-ref",))
    assert "P_ID_REVOCATION_RECEIPTS_NOT_CANONICAL" in malformed.validate()
