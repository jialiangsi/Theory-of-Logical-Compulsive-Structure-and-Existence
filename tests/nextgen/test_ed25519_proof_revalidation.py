from dataclasses import replace
from datetime import timedelta

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen.proof_revalidation import (
    Ed25519ProofRevalidationSigner,
    Ed25519ProofRevalidationVerifier,
    HMACProofRevalidationVerifier,
    ProofRevalidationStatus,
)
from test_checker_executor import NOW, make_plan


SIGNER_ID = "signer:proof-revalidation-ed25519"
CHECKER_REF = "checker:isolated-proof-revalidation"


def _receipt():
    proof, plan, task = make_plan()
    private = Ed25519PrivateKey.generate()
    signer = Ed25519ProofRevalidationSigner(
        private, SIGNER_ID, checker_ref=CHECKER_REF,
    )
    receipt = signer.sign(
        task,
        status=ProofRevalidationStatus.INCONCLUSIVE,
        checker_version="checker:2.1",
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(minutes=5)).isoformat(),
        dependency_refs=tuple(sorted(proof.dependency_refs)),
        evidence_refs=("evidence:new-scope-observation",),
        assumption_refs=tuple(sorted(proof.assumption_refs)),
        checker_ref=CHECKER_REF,
    )
    verifier = Ed25519ProofRevalidationVerifier(
        private.public_key(), SIGNER_ID, checker_ref=CHECKER_REF,
    )
    return private, signer, verifier, proof, plan, task, receipt


def test_ed25519_proof_revalidation_receipt_is_verified_by_public_key_only():
    _private, signer, verifier, proof, plan, task, receipt = _receipt()
    assert len(receipt.signature) == 128
    assert receipt.validate() == ()
    assert verifier.verify(receipt, task, proof, plan.new_scope, now=NOW)
    assert not hasattr(verifier, "sign")
    assert signer.signer_id == verifier.signer_id


def test_ed25519_proof_revalidation_rejects_tampering_and_wrong_key():
    private, _signer, verifier, proof, plan, task, receipt = _receipt()
    forged = replace(receipt, evidence_refs=("evidence:forged",))
    assert not verifier.verify(forged, task, proof, plan.new_scope, now=NOW)
    assert not Ed25519ProofRevalidationVerifier(
        Ed25519PrivateKey.generate().public_key(), SIGNER_ID,
        checker_ref=CHECKER_REF,
    ).verify(receipt, task, proof, plan.new_scope, now=NOW)
    assert not HMACProofRevalidationVerifier(
        b"proof-revalidation-hmac-key-at-least-32-bytes", SIGNER_ID,
        checker_ref=CHECKER_REF,
    ).verify(receipt, task, proof, plan.new_scope, now=NOW)


def test_ed25519_proof_revalidation_enforces_checker_identity_and_expiry():
    _private, signer, verifier, proof, plan, task, receipt = _receipt()
    assert not Ed25519ProofRevalidationVerifier(
        Ed25519PrivateKey.generate().public_key(), SIGNER_ID,
        checker_ref="checker:other",
    ).verify(receipt, task, proof, plan.new_scope, now=NOW)
    assert not verifier.verify(
        receipt, task, proof, plan.new_scope, now=NOW + timedelta(hours=1),
    )
    try:
        signer.sign(
            task,
            status=ProofRevalidationStatus.INCONCLUSIVE,
            checker_version="checker:2.1",
            issued_at=(NOW - timedelta(minutes=1)).isoformat(),
            expires_at=(NOW + timedelta(minutes=5)).isoformat(),
            checker_ref="checker:other",
        )
    except ValueError as exc:
        assert "CHECKER_REF_NOT_TRUSTED" in str(exc)
    else:
        raise AssertionError("untrusted checker identity must be rejected")



def test_ed25519_receipt_signs_and_verifies_exact_input_bundle_digest():
    proof, plan, task = make_plan()
    private = Ed25519PrivateKey.generate()
    signer = Ed25519ProofRevalidationSigner(
        private, SIGNER_ID, checker_ref=CHECKER_REF,
    )
    verifier = Ed25519ProofRevalidationVerifier(
        private.public_key(), SIGNER_ID, checker_ref=CHECKER_REF,
    )
    receipt = signer.sign(
        task,
        status=ProofRevalidationStatus.INCONCLUSIVE,
        checker_version="checker:2.1",
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(minutes=5)).isoformat(),
        dependency_refs=tuple(sorted(proof.dependency_refs)),
        evidence_refs=tuple(sorted(proof.evidence_refs)),
        assumption_refs=tuple(sorted(proof.assumption_refs)),
        checker_ref=CHECKER_REF,
        input_bundle_digest="f" * 64,
    )
    assert receipt.input_bundle_digest == "f" * 64
    assert verifier.verify(receipt, task, proof, plan.new_scope, now=NOW)
    forged = replace(receipt, input_bundle_digest="0" * 64)
    assert not verifier.verify(forged, task, proof, plan.new_scope, now=NOW)
