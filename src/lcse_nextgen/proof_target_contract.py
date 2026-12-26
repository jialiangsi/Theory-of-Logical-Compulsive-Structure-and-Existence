"""Signed, content-addressed output target contracts for proof replay."""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
import hashlib
import hmac
from typing import Protocol

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey,
)

from .eag_ps import digest


def _ref(value: object, prefix: str | None = None) -> bool:
    if not isinstance(value, str) or not value.strip() or len(value) > 512:
        return False
    if any(ord(ch) < 32 or ch.isspace() for ch in value):
        return False
    return prefix is None or value.startswith(prefix)


def _sha256(value: object) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


@dataclass(frozen=True)
class ProofTargetContract:
    """Immutable target/output contract; its authority signature is external to the proof."""

    contract_ref: str
    tenant_ref: str
    scope_id: str
    target_ref: str
    semantic_version: str
    expected_structure_ref: str
    expected_effect: str
    expected_assignment_digest: str
    required_assumption_refs: tuple[str, ...]
    issuer_ref: str
    issued_at: str
    expires_at: str
    signature: str
    signature_algorithm: str = "hmac-sha256"
    relation_constraint_assignment_digest: str = ""
    ecological_relation_artifact_digest: str = ""
    required_proof_refs: tuple[str, ...] = ()
    required_identity_target_refs: tuple[str, ...] = ()
    structure_preclassification_digest: str = ""

    def body(self) -> dict:
        body = {
            "tenant_ref": self.tenant_ref,
            "scope_id": self.scope_id,
            "target_ref": self.target_ref,
            "semantic_version": self.semantic_version,
            "expected_structure_ref": self.expected_structure_ref,
            "expected_effect": self.expected_effect,
            "expected_assignment_digest": self.expected_assignment_digest,
            "relation_constraint_assignment_digest": self.relation_constraint_assignment_digest,
            "ecological_relation_artifact_digest": self.ecological_relation_artifact_digest,
            "required_assumption_refs": list(self.required_assumption_refs),
            "issuer_ref": self.issuer_ref,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
        }
        # Omit the new field when empty so historical contracts retain their
        # original content address and remain auditable without reinterpretation.
        if self.required_proof_refs:
            body["required_proof_refs"] = list(self.required_proof_refs)
        if self.required_identity_target_refs:
            body["required_identity_target_refs"] = list(self.required_identity_target_refs)
        if self.structure_preclassification_digest:
            body["structure_preclassification_digest"] = self.structure_preclassification_digest
        if self.signature_algorithm != "hmac-sha256":
            body["signature_algorithm"] = self.signature_algorithm
        return body

    @property
    def content_digest(self) -> str:
        return digest(self.body())

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if not _ref(self.contract_ref, "proof-target-contract:"):
            issues.append("PROOF_TARGET_CONTRACT_REF_INVALID")
        if self.contract_ref != "proof-target-contract:" + self.content_digest:
            issues.append("PROOF_TARGET_CONTRACT_CONTENT_ADDRESS_MISMATCH")
        if not all(_ref(x) for x in (
            self.tenant_ref, self.scope_id, self.target_ref, self.semantic_version,
            self.expected_effect, self.issuer_ref,
        )):
            issues.append("PROOF_TARGET_CONTRACT_REQUIRED_REFERENCE_MISSING")
        if not _ref(self.expected_structure_ref, "structure:"):
            issues.append("PROOF_TARGET_CONTRACT_STRUCTURE_REF_INVALID")
        if self.expected_assignment_digest and not _sha256(self.expected_assignment_digest):
            issues.append("PROOF_TARGET_CONTRACT_ASSIGNMENT_DIGEST_INVALID")
        if self.relation_constraint_assignment_digest and not _sha256(
            self.relation_constraint_assignment_digest
        ):
            issues.append("PROOF_TARGET_CONTRACT_RELATION_ASSIGNMENT_DIGEST_INVALID")
        if self.ecological_relation_artifact_digest and not _sha256(
            self.ecological_relation_artifact_digest
        ):
            issues.append("PROOF_TARGET_CONTRACT_ECOLOGICAL_ARTIFACT_DIGEST_INVALID")
        if self.structure_preclassification_digest and not _sha256(self.structure_preclassification_digest):
            issues.append("PROOF_TARGET_CONTRACT_STRUCTURE_PRECLASSIFICATION_DIGEST_INVALID")
        if (
            not isinstance(self.required_assumption_refs, tuple)
            or any(not _ref(x) for x in self.required_assumption_refs)
            or self.required_assumption_refs != tuple(sorted(set(self.required_assumption_refs)))
        ):
            issues.append("PROOF_TARGET_CONTRACT_ASSUMPTIONS_NOT_CANONICAL")
        if (
            not isinstance(self.required_proof_refs, tuple)
            or any(not _ref(x) for x in self.required_proof_refs)
            or self.required_proof_refs != tuple(sorted(set(self.required_proof_refs)))
            or set(self.required_proof_refs).intersection(self.required_assumption_refs)
        ):
            issues.append("PROOF_TARGET_CONTRACT_PROOF_REFS_NOT_CANONICAL_OR_SEPARATE")
        if (
            not isinstance(self.required_identity_target_refs, tuple)
            or any(not _ref(x) for x in self.required_identity_target_refs)
            or self.required_identity_target_refs
                != tuple(sorted(set(self.required_identity_target_refs)))
        ):
            issues.append("PROOF_TARGET_CONTRACT_IDENTITY_TARGETS_NOT_CANONICAL")
        try:
            issued = datetime.fromisoformat(self.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            if issued.tzinfo is None or expires.tzinfo is None or expires <= issued:
                issues.append("PROOF_TARGET_CONTRACT_VALIDITY_INTERVAL_INVALID")
        except (AttributeError, TypeError, ValueError):
            issues.append("PROOF_TARGET_CONTRACT_TIMESTAMP_INVALID")
        expected_signature_length = {
            "hmac-sha256": 64,
            "ed25519": 128,
        }.get(self.signature_algorithm)
        if expected_signature_length is None:
            issues.append("PROOF_TARGET_CONTRACT_SIGNATURE_ALGORITHM_INVALID")
        elif (
            not isinstance(self.signature, str)
            or len(self.signature) != expected_signature_length
            or any(ch not in "0123456789abcdef" for ch in self.signature)
        ):
            issues.append("PROOF_TARGET_CONTRACT_SIGNATURE_INVALID")
        return tuple(sorted(set(issues)))


class ProofTargetContractProvider(Protocol):
    def get(self, contract_ref: str) -> ProofTargetContract | None: ...


class ProofTargetContractVerifier(Protocol):
    def verify(self, contract: ProofTargetContract, *, now: datetime) -> bool: ...


class HMACProofTargetContractAuthority:
    """Reference authority. Production deployments must use KMS/HSM-backed signing."""

    def __init__(self, key: bytes, issuer_ref: str):
        if not isinstance(key, bytes) or len(key) < 32 or not _ref(issuer_ref):
            raise ValueError("PROOF_TARGET_CONTRACT_AUTHORITY_INVALID")
        self._key = key
        self.issuer_ref = issuer_ref

    def sign(
        self, *,
        tenant_ref: str,
        scope_id: str,
        target_ref: str,
        semantic_version: str,
        expected_structure_ref: str,
        expected_effect: str,
        expected_assignment_digest: str = "",
        relation_constraint_assignment_digest: str = "",
        ecological_relation_artifact_digest: str = "",
        required_assumption_refs: tuple[str, ...] = (),
        required_proof_refs: tuple[str, ...] = (),
        required_identity_target_refs: tuple[str, ...] = (),
        structure_preclassification_digest: str = "",
        issued_at: str,
        expires_at: str,
    ) -> ProofTargetContract:
        provisional = ProofTargetContract(
            contract_ref="",
            tenant_ref=tenant_ref,
            scope_id=scope_id,
            target_ref=target_ref,
            semantic_version=semantic_version,
            expected_structure_ref=expected_structure_ref,
            expected_effect=expected_effect,
            expected_assignment_digest=expected_assignment_digest,
            relation_constraint_assignment_digest=relation_constraint_assignment_digest,
            ecological_relation_artifact_digest=ecological_relation_artifact_digest,
            required_assumption_refs=tuple(required_assumption_refs),
            required_proof_refs=tuple(required_proof_refs),
            required_identity_target_refs=tuple(required_identity_target_refs),
            structure_preclassification_digest=structure_preclassification_digest,
            issuer_ref=self.issuer_ref,
            issued_at=issued_at,
            expires_at=expires_at,
            signature="0" * 64,
        )
        contract = replace(
            provisional,
            contract_ref="proof-target-contract:" + provisional.content_digest,
        )
        unsigned_issues = tuple(
            issue for issue in contract.validate()
            if issue != "PROOF_TARGET_CONTRACT_SIGNATURE_INVALID"
        )
        if unsigned_issues:
            raise ValueError("|".join(unsigned_issues))
        signature = hmac.new(
            self._key, digest(contract.body()).encode("ascii"), hashlib.sha256,
        ).hexdigest()
        signed = replace(contract, signature=signature)
        issues = signed.validate()
        if issues:
            raise ValueError("|".join(issues))
        return signed

    def verify(self, contract: ProofTargetContract, *, now: datetime) -> bool:
        if (
            not isinstance(contract, ProofTargetContract)
            or contract.signature_algorithm != "hmac-sha256"
            or contract.validate()
            or not isinstance(now, datetime)
            or now.tzinfo is None
            or contract.issuer_ref != self.issuer_ref
        ):
            return False
        try:
            issued = datetime.fromisoformat(contract.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(contract.expires_at.replace("Z", "+00:00"))
            current = now.astimezone(timezone.utc)
            if issued > current or expires <= current:
                return False
        except (AttributeError, TypeError, ValueError):
            return False
        expected = hmac.new(
            self._key, digest(contract.body()).encode("ascii"), hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, contract.signature)


class InMemoryProofTargetContractStore:
    """Immutable reference provider for tests and single-process deployments."""

    def __init__(self):
        self._contracts: dict[str, ProofTargetContract] = {}

    def put(self, contract: ProofTargetContract) -> bool:
        if not isinstance(contract, ProofTargetContract) or contract.validate():
            raise ValueError("PROOF_TARGET_CONTRACT_INVALID")
        existing = self._contracts.get(contract.contract_ref)
        if existing is not None:
            if existing != contract:
                raise ValueError("PROOF_TARGET_CONTRACT_REF_IMMUTABLE")
            return False
        self._contracts[contract.contract_ref] = contract
        return True

    def get(self, contract_ref: str) -> ProofTargetContract | None:
        return self._contracts.get(contract_ref)



class Ed25519ProofTargetContractSigner:
    """Asymmetric reference signer; private key custody belongs to KMS/HSM in production."""

    def __init__(self, private_key: Ed25519PrivateKey, issuer_ref: str):
        if not isinstance(private_key, Ed25519PrivateKey) or not _ref(issuer_ref):
            raise ValueError("ED25519_PROOF_TARGET_CONTRACT_SIGNER_INVALID")
        self._private_key = private_key
        self.issuer_ref = issuer_ref

    def sign(
        self, *,
        tenant_ref: str,
        scope_id: str,
        target_ref: str,
        semantic_version: str,
        expected_structure_ref: str,
        expected_effect: str,
        expected_assignment_digest: str = "",
        relation_constraint_assignment_digest: str = "",
        ecological_relation_artifact_digest: str = "",
        required_assumption_refs: tuple[str, ...] = (),
        required_proof_refs: tuple[str, ...] = (),
        required_identity_target_refs: tuple[str, ...] = (),
        structure_preclassification_digest: str = "",
        issued_at: str,
        expires_at: str,
    ) -> ProofTargetContract:
        provisional = ProofTargetContract(
            contract_ref="",
            tenant_ref=tenant_ref,
            scope_id=scope_id,
            target_ref=target_ref,
            semantic_version=semantic_version,
            expected_structure_ref=expected_structure_ref,
            expected_effect=expected_effect,
            expected_assignment_digest=expected_assignment_digest,
            relation_constraint_assignment_digest=relation_constraint_assignment_digest,
            ecological_relation_artifact_digest=ecological_relation_artifact_digest,
            required_assumption_refs=tuple(required_assumption_refs),
            required_proof_refs=tuple(required_proof_refs),
            required_identity_target_refs=tuple(required_identity_target_refs),
            structure_preclassification_digest=structure_preclassification_digest,
            issuer_ref=self.issuer_ref,
            issued_at=issued_at,
            expires_at=expires_at,
            signature="0" * 128,
            signature_algorithm="ed25519",
        )
        contract = replace(
            provisional,
            contract_ref="proof-target-contract:" + provisional.content_digest,
        )
        unsigned_issues = tuple(
            issue for issue in contract.validate()
            if issue != "PROOF_TARGET_CONTRACT_SIGNATURE_INVALID"
        )
        if unsigned_issues:
            raise ValueError("|".join(unsigned_issues))
        signature = self._private_key.sign(
            digest(contract.body()).encode("ascii"),
        ).hex()
        signed = replace(contract, signature=signature)
        issues = signed.validate()
        if issues:
            raise ValueError("|".join(issues))
        return signed


class Ed25519ProofTargetContractVerifier:
    """Public-key-only verifier; it has no signing capability."""

    def __init__(self, public_key: Ed25519PublicKey, issuer_ref: str):
        if not isinstance(public_key, Ed25519PublicKey) or not _ref(issuer_ref):
            raise ValueError("ED25519_PROOF_TARGET_CONTRACT_VERIFIER_INVALID")
        self._public_key = public_key
        self.issuer_ref = issuer_ref

    def verify(self, contract: ProofTargetContract, *, now: datetime) -> bool:
        if (
            not isinstance(contract, ProofTargetContract)
            or contract.signature_algorithm != "ed25519"
            or contract.validate()
            or not isinstance(now, datetime)
            or now.tzinfo is None
            or contract.issuer_ref != self.issuer_ref
        ):
            return False
        try:
            issued = datetime.fromisoformat(contract.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(contract.expires_at.replace("Z", "+00:00"))
            current = now.astimezone(timezone.utc)
            if issued > current or expires <= current:
                return False
            self._public_key.verify(
                bytes.fromhex(contract.signature),
                digest(contract.body()).encode("ascii"),
            )
            return True
        except (AttributeError, TypeError, ValueError, InvalidSignature):
            return False
