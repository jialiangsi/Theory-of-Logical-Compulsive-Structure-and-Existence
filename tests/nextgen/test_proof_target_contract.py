from dataclasses import replace
from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen.proof_target_contract import (
    Ed25519ProofTargetContractSigner,
    Ed25519ProofTargetContractVerifier,
    HMACProofTargetContractAuthority,
)


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
ISSUER = "issuer:target-contract-test"


def _signer():
    private = Ed25519PrivateKey.generate()
    return private, Ed25519ProofTargetContractSigner(private, ISSUER)


def _arguments():
    return {
        "tenant_ref": "tenant:target-contract",
        "scope_id": "scope:target-contract",
        "target_ref": "target:target-contract",
        "semantic_version": "sem:target-contract:1",
        "expected_structure_ref": "structure:target-contract",
        "expected_effect": "ALLOW",
        "expected_assignment_digest": "a" * 64,
        "relation_constraint_assignment_digest": "b" * 64,
        "ecological_relation_artifact_digest": "c" * 64,
        "required_assumption_refs": ("assumption:a", "assumption:b"),
        "required_proof_refs": ("proof:dependency:a", "proof:dependency:b"),
        "required_identity_target_refs": ("subject:alpha", "subject:beta"),
        "issued_at": (NOW - timedelta(minutes=1)).isoformat(),
        "expires_at": (NOW + timedelta(hours=1)).isoformat(),
    }


def test_ed25519_target_contract_signer_and_public_verifier_are_separate():
    private, signer = _signer()
    contract = signer.sign(**_arguments())
    verifier = Ed25519ProofTargetContractVerifier(private.public_key(), ISSUER)
    assert contract.signature_algorithm == "ed25519"
    assert len(contract.signature) == 128
    assert contract.contract_ref == "proof-target-contract:" + contract.content_digest
    assert verifier.verify(contract, now=NOW)
    assert contract.required_proof_refs == ("proof:dependency:a", "proof:dependency:b")
    assert contract.required_assumption_refs == ("assumption:a", "assumption:b")
    assert contract.required_identity_target_refs == ("subject:alpha", "subject:beta")
    assert "required_proof_refs" in contract.body()
    assert "required_identity_target_refs" in contract.body()
    assert not Ed25519ProofTargetContractVerifier(
        Ed25519PrivateKey.generate().public_key(), ISSUER,
    ).verify(contract, now=NOW)


def test_ed25519_target_contract_rejects_tampered_body_or_signature():
    private, signer = _signer()
    contract = signer.sign(**_arguments())
    verifier = Ed25519ProofTargetContractVerifier(private.public_key(), ISSUER)
    tampered_body = replace(contract, expected_effect="DENY")
    tampered_relation_binding = replace(
        contract, relation_constraint_assignment_digest="d" * 64,
    )
    tampered_ecological_artifact = replace(
        contract, ecological_relation_artifact_digest="e" * 64,
    )
    tampered_proof_refs = replace(
        contract, required_proof_refs=("proof:dependency:substituted",),
    )
    tampered_identity_targets = replace(
        contract, required_identity_target_refs=("subject:substituted",),
    )
    tampered_signature = replace(contract, signature="0" * 128)
    assert not verifier.verify(tampered_body, now=NOW)
    assert not verifier.verify(tampered_relation_binding, now=NOW)
    assert not verifier.verify(tampered_ecological_artifact, now=NOW)
    assert not verifier.verify(tampered_proof_refs, now=NOW)
    assert not verifier.verify(tampered_identity_targets, now=NOW)
    assert not verifier.verify(tampered_signature, now=NOW)


def test_ed25519_target_contract_enforces_issuer_and_validity_window():
    private, signer = _signer()
    contract = signer.sign(**_arguments())
    assert not Ed25519ProofTargetContractVerifier(
        private.public_key(), "issuer:other",
    ).verify(contract, now=NOW)
    assert not Ed25519ProofTargetContractVerifier(
        private.public_key(), ISSUER,
    ).verify(contract, now=NOW + timedelta(hours=2))


def test_hmac_target_contract_remains_reference_compatible_and_algorithm_pinned():
    authority = HMACProofTargetContractAuthority(
        b"hmac-target-contract-authority-key-at-least-32-bytes", ISSUER,
    )
    contract = authority.sign(**_arguments())
    assert contract.signature_algorithm == "hmac-sha256"
    assert authority.verify(contract, now=NOW)
    private, signer = _signer()
    asymmetric = signer.sign(**_arguments())
    assert not authority.verify(asymmetric, now=NOW)



def test_target_contract_validates_relation_constraint_digest_separately():
    authority = HMACProofTargetContractAuthority(
        b"hmac-target-contract-authority-key-at-least-32-bytes", ISSUER,
    )
    args = _arguments()
    args["relation_constraint_assignment_digest"] = "not-a-sha256"
    try:
        authority.sign(**args)
    except ValueError as exc:
        assert "PROOF_TARGET_CONTRACT_RELATION_ASSIGNMENT_DIGEST_INVALID" in str(exc)
    else:
        raise AssertionError("invalid relation constraint digest was signed")



def test_target_contract_keeps_proof_references_separate_from_assumptions():
    authority = HMACProofTargetContractAuthority(
        b"hmac-target-contract-authority-key-at-least-32-bytes", ISSUER,
    )
    args = _arguments()
    contract = authority.sign(**args)
    assert contract.required_assumption_refs == args["required_assumption_refs"]
    assert contract.required_proof_refs == args["required_proof_refs"]
    assert not set(contract.required_assumption_refs).intersection(contract.required_proof_refs)
    invalid = dict(args)
    invalid["required_proof_refs"] = ("assumption:a",)
    try:
        authority.sign(**invalid)
    except ValueError as exc:
        assert "PROOF_TARGET_CONTRACT_PROOF_REFS_NOT_CANONICAL_OR_SEPARATE" in str(exc)
    else:
        raise AssertionError("proof refs were accepted as generic assumptions")


def test_target_contract_requires_canonical_identity_target_set_and_preserves_legacy_empty_digest():
    authority = HMACProofTargetContractAuthority(
        b"hmac-target-contract-authority-key-at-least-32-bytes", ISSUER,
    )
    args = _arguments()
    args.pop("required_identity_target_refs")
    legacy = authority.sign(**args)
    assert "required_identity_target_refs" not in legacy.body()
    assert legacy.required_identity_target_refs == ()

    invalid = dict(args)
    invalid["required_identity_target_refs"] = ("subject:b", "subject:a")
    try:
        authority.sign(**invalid)
    except ValueError as exc:
        assert "PROOF_TARGET_CONTRACT_IDENTITY_TARGETS_NOT_CANONICAL" in str(exc)
    else:
        raise AssertionError("noncanonical P_id targets were signed")
