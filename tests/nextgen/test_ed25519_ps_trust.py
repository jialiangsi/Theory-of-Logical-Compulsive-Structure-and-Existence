from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen.ed25519_ps_trust import (
    Ed25519PSTrustSigner, Ed25519PSTrustVerifier,
)


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
VERIFIER_ID = "ed25519:p-id-checker:key-2026-01"
CHECKER = "checker:independent-ps:v1"
ISSUER = "issuer:trust-control-plane:v1"


def issue(signer, *, issued_at=NOW, expires_at=None):
    return signer.sign(
        receipt_id="receipt:p-id:001",
        certificate_ref="certificate:p-id:001",
        certificate_digest="a" * 64,
        target_structure_ref="structure:account",
        identity_contract_ref="identity:account:v1",
        scope_id="tenant:alpha",
        semantic_version="sem:1",
        evidence_snapshot_ref="evidence:snapshot:001",
        evidence_snapshot_digest="b" * 64,
        checker_ref=CHECKER,
        issuer_ref=ISSUER,
        issued_at=issued_at.isoformat(),
        expires_at=(expires_at or issued_at + timedelta(minutes=10)).isoformat(),
    )


def test_ed25519_p_id_receipt_signs_and_verifies_all_scope_bindings():
    private = Ed25519PrivateKey.generate()
    signer = Ed25519PSTrustSigner(
        private, VERIFIER_ID, checker_ref=CHECKER, issuer_ref=ISSUER,
    )
    verifier = Ed25519PSTrustVerifier(
        private.public_key(), VERIFIER_ID, checker_ref=CHECKER, issuer_ref=ISSUER,
    )
    receipt = issue(signer)
    assert len(receipt.signature) == 86
    assert verifier.verify(
        receipt,
        target_structure_ref="structure:account",
        identity_contract_ref="identity:account:v1",
        scope_id="tenant:alpha",
        semantic_version="sem:1",
        evidence_snapshot_ref="evidence:snapshot:001",
        evidence_snapshot_digest="b" * 64,
        now=NOW,
    )
    assert not verifier.verify(
        receipt,
        target_structure_ref="structure:other",
        identity_contract_ref="identity:account:v1",
        scope_id="tenant:alpha",
        semantic_version="sem:1",
        evidence_snapshot_ref="evidence:snapshot:001",
        evidence_snapshot_digest="b" * 64,
        now=NOW,
    )


def test_ed25519_p_id_receipt_rejects_tampering_wrong_key_expiry_and_key_id():
    private = Ed25519PrivateKey.generate()
    signer = Ed25519PSTrustSigner(
        private, VERIFIER_ID, checker_ref=CHECKER, issuer_ref=ISSUER,
    )
    verifier = Ed25519PSTrustVerifier(
        private.public_key(), VERIFIER_ID, checker_ref=CHECKER, issuer_ref=ISSUER,
    )
    receipt = issue(signer)
    tampered = type(receipt)(
        receipt.receipt_id, receipt.certificate_ref, receipt.certificate_digest,
        receipt.target_structure_ref, receipt.identity_contract_ref, receipt.scope_id,
        receipt.semantic_version, receipt.evidence_snapshot_ref, "c" * 64,
        receipt.checker_ref, receipt.issuer_ref, receipt.issued_at, receipt.expires_at,
        receipt.verifier_id, receipt.signature,
    )
    args = dict(
        target_structure_ref="structure:account",
        identity_contract_ref="identity:account:v1",
        scope_id="tenant:alpha",
        semantic_version="sem:1",
        evidence_snapshot_ref="evidence:snapshot:001",
        evidence_snapshot_digest="c" * 64,
        now=NOW,
    )
    assert not verifier.verify(tampered, **args)
    expired = issue(
        signer, issued_at=NOW - timedelta(minutes=2),
        expires_at=NOW - timedelta(seconds=1),
    )
    assert not verifier.verify(
        expired, **{**args, "evidence_snapshot_digest": "b" * 64},
    )
    wrong_verifier = Ed25519PSTrustVerifier(
        private.public_key(), "ed25519:p-id-checker:key-rotated",
        checker_ref=CHECKER, issuer_ref=ISSUER,
    )
    assert not wrong_verifier.verify(
        receipt, **{**args, "evidence_snapshot_digest": "b" * 64},
    )


def test_ed25519_signer_can_delegate_to_external_kms_signing_port():
    private = Ed25519PrivateKey.generate()

    class KmsSigningPort:
        def sign(self, payload: bytes) -> bytes:
            return private.sign(payload)

    signer = Ed25519PSTrustSigner(
        KmsSigningPort(), VERIFIER_ID, checker_ref=CHECKER, issuer_ref=ISSUER,
    )
    verifier = Ed25519PSTrustVerifier(
        private.public_key(), VERIFIER_ID, checker_ref=CHECKER, issuer_ref=ISSUER,
    )
    receipt = issue(signer)
    assert verifier.verify(
        receipt,
        target_structure_ref="structure:account",
        identity_contract_ref="identity:account:v1",
        scope_id="tenant:alpha",
        semantic_version="sem:1",
        evidence_snapshot_ref="evidence:snapshot:001",
        evidence_snapshot_digest="b" * 64,
        now=NOW,
    )
