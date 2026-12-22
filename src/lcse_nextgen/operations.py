"""Attested, versioned registry for complete structural operation contracts."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
import hashlib
import hmac
import json
from typing import Any, Protocol

from .eag_ps import digest
from .model import (
    IdentityChangePolicy, OperationCategory, OperationContract, OperationLawProfile, OperationFootprint, SideEffectClass,
)


class OperationDefinitionStatus(str, Enum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    REVOKED = "REVOKED"


class OperationResolutionStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    NOT_FOUND = "NOT_FOUND"
    DENIED = "DENIED"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True)
class OperationDefinitionRecord:
    operation: OperationContract
    issuer: str
    role: str
    approval_ref: str
    source_ref: str
    source_content_hash: str
    created_at: str
    effective_at: str
    expires_at: str
    status: OperationDefinitionStatus = OperationDefinitionStatus.ACTIVE


@dataclass(frozen=True)
class OperationPublicationReceipt:
    operation_id: str
    semantic_version: str
    definition_digest: str
    issuer: str
    role: str
    approval_ref: str
    action: str
    issued_at: str
    expires_at: str
    verifier_id: str
    signature: str


class OperationAuthorityVerifier(Protocol):
    def verify(self, receipt: OperationPublicationReceipt, record: OperationDefinitionRecord,
               *, now: datetime) -> bool: ...


class OperationLawVerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    UNRESOLVED = "UNRESOLVED"
    REJECTED = "REJECTED"


@dataclass(frozen=True)
class OperationLawVerificationReceipt:
    operation_id: str
    semantic_version: str
    scope_id: str
    operation_definition_digest: str
    verifier_ref: str
    verifier_version: str
    proof_refs: tuple[str, ...]
    proof_snapshot_digest: str
    verified_at: str
    status: OperationLawVerificationStatus
    issues: tuple[str, ...] = ()

    def body(self) -> dict[str, Any]:
        return {
            "operation_id": self.operation_id,
            "semantic_version": self.semantic_version,
            "scope_id": self.scope_id,
            "operation_definition_digest": self.operation_definition_digest,
            "verifier_ref": self.verifier_ref,
            "verifier_version": self.verifier_version,
            "proof_refs": list(self.proof_refs),
            "proof_snapshot_digest": self.proof_snapshot_digest,
            "verified_at": self.verified_at,
            "status": self.status.value,
            "issues": list(self.issues),
        }

    def validate_for(
        self, record: OperationDefinitionRecord, *, now: datetime,
    ) -> tuple[str, ...]:
        issues: list[str] = []
        if not isinstance(self.status, OperationLawVerificationStatus):
            issues.append("OPERATION_LAW_VERIFICATION_STATUS_INVALID")
        if (self.operation_id, self.semantic_version, self.scope_id) != (
            record.operation.operation_id,
            record.operation.semantic_version,
            record.operation.scope_id,
        ):
            issues.append("OPERATION_LAW_VERIFICATION_BINDING_MISMATCH")
        if self.operation_definition_digest != digest(operation_definition_body(record)):
            issues.append("OPERATION_LAW_VERIFICATION_DEFINITION_DIGEST_MISMATCH")
        if not all(isinstance(value, str) and value.strip() for value in (
            self.verifier_ref, self.verifier_version,
        )):
            issues.append("OPERATION_LAW_VERIFIER_IDENTITY_INVALID")
        expected_refs = tuple(sorted(set(record.operation.law_profile.proof_refs)))
        if (
            not isinstance(self.proof_refs, tuple)
            or self.proof_refs != expected_refs
            or any(not isinstance(value, str) or not value.strip() for value in self.proof_refs)
        ):
            issues.append("OPERATION_LAW_VERIFICATION_PROOF_REFS_MISMATCH")
        if (
            not isinstance(self.proof_snapshot_digest, str)
            or len(self.proof_snapshot_digest) != 64
            or any(char not in "0123456789abcdef" for char in self.proof_snapshot_digest)
        ):
            issues.append("OPERATION_LAW_PROOF_SNAPSHOT_DIGEST_INVALID")
        try:
            verified_at = _aware(self.verified_at)
            if not isinstance(now, datetime) or now.tzinfo is None or verified_at > now.astimezone(timezone.utc):
                issues.append("OPERATION_LAW_VERIFICATION_TIME_INVALID")
        except (TypeError, ValueError, AttributeError):
            issues.append("OPERATION_LAW_VERIFICATION_TIME_INVALID")
        if not isinstance(self.issues, tuple) or any(
            not isinstance(issue, str) or not issue.strip() for issue in self.issues
        ):
            issues.append("OPERATION_LAW_VERIFICATION_ISSUES_INVALID")
        return tuple(sorted(set(issues)))


class OperationLawProofVerifier(Protocol):
    """Trusted independent verifier returning a content-addressed verification receipt."""

    def verify(
        self, record: OperationDefinitionRecord, *, now: datetime,
    ) -> OperationLawVerificationReceipt: ...


def _has_law_claims(operation: OperationContract) -> bool:
    law = operation.law_profile
    return any((law.commutative, law.associative, law.idempotent, law.invertible,
        law.monotone, law.parallel_safe, law.deterministic))


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False)


def operation_definition_body(record: OperationDefinitionRecord) -> dict[str, Any]:
    op = record.operation
    return {
        "operation": {
            "operation_id": op.operation_id, "semantic_version": op.semantic_version,
            "input_types": list(op.input_types), "output_type": op.output_type,
            "allowed_identity_policies": [x.value for x in op.allowed_identity_policies],
            "precondition_ids": list(op.precondition_ids), "postcondition_ids": list(op.postcondition_ids),
            "domain_rule_ref": op.domain_rule_ref, "scope_id": op.scope_id,
            "effect_ref": op.effect_ref, "error_model_ref": op.error_model_ref,
            "resource_cost_ref": op.resource_cost_ref, "reversible": op.reversible,
            "law_profile": asdict(op.law_profile),
            "footprint": {
                "read_set": list(op.footprint.read_set), "write_set": list(op.footprint.write_set),
                "side_effect_class": op.footprint.side_effect_class.value,
                "idempotency_scope": op.footprint.idempotency_scope,
                "idempotency_key_ref": op.footprint.idempotency_key_ref,
                "compensation_ref": op.footprint.compensation_ref,
            },
            "category": op.category.value,
        },
        "issuer": record.issuer, "role": record.role, "approval_ref": record.approval_ref,
        "source_ref": record.source_ref, "source_content_hash": record.source_content_hash,
        "created_at": record.created_at, "effective_at": record.effective_at,
        "expires_at": record.expires_at, "status": record.status.value,
    }


def _aware(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("OPERATION_TIMESTAMP_MUST_BE_AWARE")
    return result.astimezone(timezone.utc)


class HMACOperationAuthorityVerifier:
    """Reference signer only. Production operation authority keys belong in KMS/HSM."""

    def __init__(self, key: bytes, verifier_id: str):
        if not isinstance(key, bytes) or len(key) < 32 or not verifier_id:
            raise ValueError("OPERATION_AUTHORITY_KEY_OR_ID_INVALID")
        self._key = key
        self.verifier_id = verifier_id

    @staticmethod
    def _body(operation_id, semantic_version, definition_digest, issuer, role,
              approval_ref, action, issued_at, expires_at, verifier_id):
        return {"operation_id": operation_id, "semantic_version": semantic_version,
            "definition_digest": definition_digest, "issuer": issuer, "role": role,
            "approval_ref": approval_ref, "action": action, "issued_at": issued_at,
            "expires_at": expires_at, "verifier_id": verifier_id}

    def sign(self, record: OperationDefinitionRecord, *, action: str,
             issued_at: str, expires_at: str) -> OperationPublicationReceipt:
        if action != "PUBLISH":
            raise ValueError("OPERATION_PUBLICATION_ACTION_INVALID")
        body = self._body(record.operation.operation_id, record.operation.semantic_version,
            digest(operation_definition_body(record)), record.issuer, record.role,
            record.approval_ref, action, issued_at, expires_at, self.verifier_id)
        signature = hmac.new(self._key, _canonical(body).encode("utf-8"), hashlib.sha256).hexdigest()
        return OperationPublicationReceipt(record.operation.operation_id, record.operation.semantic_version,
            body["definition_digest"], record.issuer, record.role, record.approval_ref,
            action, issued_at, expires_at, self.verifier_id, signature)

    def verify(self, receipt: OperationPublicationReceipt, record: OperationDefinitionRecord,
               *, now: datetime) -> bool:
        if not isinstance(receipt, OperationPublicationReceipt) or not isinstance(record, OperationDefinitionRecord):
            return False
        if now.tzinfo is None or receipt.verifier_id != self.verifier_id or receipt.action != "PUBLISH":
            return False
        if (receipt.operation_id, receipt.semantic_version, receipt.definition_digest,
            receipt.issuer, receipt.role, receipt.approval_ref) != (
            record.operation.operation_id, record.operation.semantic_version,
            digest(operation_definition_body(record)), record.issuer, record.role, record.approval_ref):
            return False
        try:
            issued = _aware(receipt.issued_at)
            expires = _aware(receipt.expires_at)
            if issued < _aware(record.created_at) or issued > now.astimezone(timezone.utc) or expires <= now.astimezone(timezone.utc) or expires <= issued:
                return False
            body = self._body(receipt.operation_id, receipt.semantic_version, receipt.definition_digest,
                receipt.issuer, receipt.role, receipt.approval_ref, receipt.action,
                receipt.issued_at, receipt.expires_at, receipt.verifier_id)
            expected = hmac.new(self._key, _canonical(body).encode("utf-8"), hashlib.sha256).hexdigest()
            return hmac.compare_digest(expected, receipt.signature)
        except (TypeError, ValueError, AttributeError):
            return False


@dataclass(frozen=True)
class OperationResolution:
    status: OperationResolutionStatus
    record: OperationDefinitionRecord | None
    snapshot_digest: str
    reason: str
    law_verification: OperationLawVerificationReceipt | None = None


class OperationRegistry:
    def __init__(
        self,
        authority_verifier: OperationAuthorityVerifier,
        law_proof_verifier: OperationLawProofVerifier | None = None,
    ):
        self.authority_verifier = authority_verifier
        self.law_proof_verifier = law_proof_verifier
        self._records: dict[tuple[str, str], tuple[OperationDefinitionRecord, OperationPublicationReceipt]] = {}

    @staticmethod
    def _validate(record: OperationDefinitionRecord) -> None:
        if not isinstance(record, OperationDefinitionRecord) or not isinstance(record.operation, OperationContract):
            raise TypeError("OPERATION_DEFINITION_RECORD_REQUIRED")
        op = record.operation
        if not isinstance(record.status, OperationDefinitionStatus) or record.status is not OperationDefinitionStatus.ACTIVE:
            raise ValueError("OPERATION_DEFINITION_NOT_ACTIVE")
        if not isinstance(op.category, OperationCategory):
            raise ValueError("OPERATION_CATEGORY_INVALID")
        required = (op.operation_id, op.semantic_version, op.output_type, op.domain_rule_ref,
            op.scope_id, op.effect_ref, op.error_model_ref, op.resource_cost_ref,
            record.issuer, record.role, record.approval_ref, record.source_ref,
            record.created_at, record.effective_at)
        if any(not isinstance(x, str) or not x.strip() for x in required):
            raise ValueError("OPERATION_DEFINITION_REQUIRED_FIELDS_MISSING")
        if not isinstance(op.input_types, tuple) or not op.input_types or any(
            not isinstance(x, str) or not x.strip() for x in op.input_types):
            raise ValueError("OPERATION_INPUT_TYPES_INVALID")
        if not isinstance(op.allowed_identity_policies, tuple) or not op.allowed_identity_policies or any(
            not isinstance(x, IdentityChangePolicy) for x in op.allowed_identity_policies):
            raise ValueError("OPERATION_IDENTITY_POLICY_INVALID")
        if len(set(op.allowed_identity_policies)) != len(op.allowed_identity_policies):
            raise ValueError("OPERATION_IDENTITY_POLICY_DUPLICATE")
        if not isinstance(op.precondition_ids, tuple) or not isinstance(op.postcondition_ids, tuple) or not op.precondition_ids or not op.postcondition_ids:
            raise ValueError("OPERATION_PRE_POSTCONDITIONS_REQUIRED")
        if any(not isinstance(x, str) or not x.strip() for x in op.precondition_ids + op.postcondition_ids):
            raise ValueError("OPERATION_CONDITION_REFERENCE_INVALID")
        if not isinstance(op.law_profile, OperationLawProfile) or not isinstance(op.footprint, OperationFootprint):
            raise ValueError("OPERATION_LAW_OR_FOOTPRINT_INVALID")
        if type(op.reversible) is not bool or type(op.law_profile.deterministic) is not bool:
            raise ValueError("OPERATION_BOOLEAN_CONTRACT_INVALID")
        if (
            not isinstance(op.law_profile.proof_refs, tuple)
            or any(
                not isinstance(ref, str) or not ref.strip()
                or len(ref) > 512 or any(char.isspace() or ord(char) < 32 for char in ref)
                for ref in op.law_profile.proof_refs
            )
            or len(set(op.law_profile.proof_refs)) != len(op.law_profile.proof_refs)
            or op.law_profile.proof_refs != tuple(sorted(op.law_profile.proof_refs))
        ):
            raise ValueError("OPERATION_LAW_PROOF_REFERENCES_INVALID")
        law_flags = (op.law_profile.commutative, op.law_profile.associative, op.law_profile.idempotent,
            op.law_profile.invertible, op.law_profile.monotone, op.law_profile.parallel_safe,
            op.law_profile.deterministic)
        if any(type(x) is not bool for x in law_flags):
            raise ValueError("OPERATION_LAW_PROFILE_INVALID")
        if any(law_flags) and not op.law_profile.proof_refs:
            raise ValueError("OPERATION_LAW_PROOF_REQUIRED")
        footprint = op.footprint
        if (not isinstance(footprint.read_set, tuple) or not isinstance(footprint.write_set, tuple)
            or not isinstance(footprint.idempotency_scope, str)
            or not isinstance(footprint.idempotency_key_ref, str)
            or not isinstance(footprint.compensation_ref, str)):
            raise ValueError("OPERATION_FOOTPRINT_INVALID")
        if not isinstance(footprint.side_effect_class, SideEffectClass):
            raise ValueError("OPERATION_SIDE_EFFECT_CLASS_INVALID")
        if any(not isinstance(x, str) or not x.strip() for x in footprint.read_set + footprint.write_set):
            raise ValueError("OPERATION_FOOTPRINT_REFERENCE_INVALID")
        if len(set(footprint.read_set)) != len(footprint.read_set) or len(set(footprint.write_set)) != len(footprint.write_set):
            raise ValueError("OPERATION_FOOTPRINT_DUPLICATE")
        if footprint.side_effect_class is not SideEffectClass.PURE and not all(
            (footprint.idempotency_scope, footprint.idempotency_key_ref)):
            raise ValueError("OPERATION_SIDE_EFFECT_IDEMPOTENCY_REQUIRED")
        if footprint.side_effect_class is SideEffectClass.IDEMPOTENT and not op.law_profile.idempotent:
            raise ValueError("OPERATION_IDEMPOTENT_EFFECT_REQUIRES_IDEMPOTENT_LAW")
        if footprint.side_effect_class is SideEffectClass.COMPENSATABLE and not footprint.compensation_ref:
            raise ValueError("OPERATION_COMPENSATABLE_EFFECT_REQUIRES_COMPENSATION")
        if op.law_profile.parallel_safe and not op.law_profile.deterministic:
            raise ValueError("OPERATION_PARALLEL_SAFE_REQUIRES_DETERMINISM")
        if footprint.side_effect_class is SideEffectClass.NON_COMPENSATABLE and op.law_profile.parallel_safe:
            raise ValueError("OPERATION_NON_COMPENSATABLE_CANNOT_BE_PARALLEL_SAFE")
        if op.reversible and not footprint.compensation_ref:
            raise ValueError("OPERATION_COMPENSATION_REFERENCE_REQUIRED")
        if not isinstance(record.source_content_hash, str) or len(record.source_content_hash) != 64 or any(
            x not in "0123456789abcdef" for x in record.source_content_hash):
            raise ValueError("OPERATION_SOURCE_HASH_INVALID")
        _aware(record.created_at)
        if _aware(record.created_at) > _aware(record.effective_at):
            raise ValueError("OPERATION_EFFECTIVE_WINDOW_INVALID")
        if record.expires_at and _aware(record.expires_at) <= _aware(record.effective_at):
            raise ValueError("OPERATION_EFFECTIVE_WINDOW_INVALID")

    def register(self, record: OperationDefinitionRecord, receipt: OperationPublicationReceipt,
                 *, now: datetime) -> bool:
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("OPERATION_REGISTRATION_TIME_INVALID")
        self._validate(record)
        if self.authority_verifier is None or not self.authority_verifier.verify(receipt, record, now=now):
            raise ValueError("OPERATION_PUBLICATION_ATTESTATION_INVALID")
        if record.expires_at and _aware(record.expires_at) <= now.astimezone(timezone.utc):
            raise ValueError("OPERATION_EXPIRED")
        key = (record.operation.operation_id, record.operation.semantic_version)
        if key in self._records:
            old, old_receipt = self._records[key]
            if digest(operation_definition_body(old)) != digest(operation_definition_body(record)) or old_receipt != receipt:
                raise ValueError("OPERATION_IMMUTABLE_VERSION_CONFLICT")
            return False
        self._records[key] = (record, receipt)
        return True

    def resolve(self, operation_id: str, semantic_version: str, scope_id: str,
                *, now: datetime) -> OperationResolution:
        if not all(isinstance(x, str) and x.strip() for x in (operation_id, semantic_version, scope_id)):
            return OperationResolution(OperationResolutionStatus.DENIED, None, "", "OPERATION_RESOLUTION_INPUT_INVALID")
        if not isinstance(now, datetime) or now.tzinfo is None:
            return OperationResolution(OperationResolutionStatus.DENIED, None, "", "OPERATION_RESOLUTION_TIME_INVALID")
        item = self._records.get((operation_id, semantic_version))
        if item is None:
            return OperationResolution(OperationResolutionStatus.NOT_FOUND, None, "", "OPERATION_DEFINITION_NOT_FOUND")
        record, receipt = item
        if record.operation.scope_id != scope_id:
            return OperationResolution(OperationResolutionStatus.DENIED, None, "", "OPERATION_SCOPE_MISMATCH")
        if _aware(record.effective_at) > now.astimezone(timezone.utc):
            return OperationResolution(OperationResolutionStatus.UNRESOLVED, None, "", "OPERATION_NOT_YET_EFFECTIVE")
        if record.expires_at and _aware(record.expires_at) <= now.astimezone(timezone.utc):
            return OperationResolution(OperationResolutionStatus.DENIED, None, "", "OPERATION_EXPIRED")
        if not self.authority_verifier.verify(receipt, record, now=now):
            return OperationResolution(OperationResolutionStatus.DENIED, None, "", "OPERATION_PUBLICATION_ATTESTATION_INVALID")
        law_verification = None
        if _has_law_claims(record.operation):
            if self.law_proof_verifier is None:
                return OperationResolution(
                    OperationResolutionStatus.UNRESOLVED, None, "",
                    "OPERATION_LAW_PROOF_VERIFIER_REQUIRED",
                )
            try:
                law_verification = self.law_proof_verifier.verify(record, now=now)
            except Exception:
                return OperationResolution(
                    OperationResolutionStatus.UNRESOLVED, None, "",
                    "OPERATION_LAW_PROOF_VERIFIER_UNAVAILABLE",
                )
            if not isinstance(law_verification, OperationLawVerificationReceipt):
                return OperationResolution(
                    OperationResolutionStatus.DENIED, None, "",
                    "OPERATION_LAW_VERIFICATION_RECEIPT_INVALID",
                )
            receipt_issues = law_verification.validate_for(record, now=now)
            if receipt_issues:
                return OperationResolution(
                    OperationResolutionStatus.DENIED, None, "",
                    "OPERATION_LAW_VERIFICATION_RECEIPT_INVALID",
                )
            if law_verification.status is OperationLawVerificationStatus.UNRESOLVED:
                return OperationResolution(
                    OperationResolutionStatus.UNRESOLVED, None, "",
                    "OPERATION_LAW_PROOF_UNRESOLVED",
                    law_verification,
                )
            if law_verification.status is OperationLawVerificationStatus.REJECTED:
                return OperationResolution(
                    OperationResolutionStatus.DENIED, None, "",
                    "OPERATION_LAW_PROOF_REJECTED",
                    law_verification,
                )
        snapshot = digest({
            "definition_digest": digest(operation_definition_body(record)),
            "receipt_digest": digest(asdict(receipt)),
            "scope_id": scope_id,
            "law_verification": law_verification.body() if law_verification else None,
        })
        return OperationResolution(
            OperationResolutionStatus.ACCEPTED, record, snapshot, "",
            law_verification,
        )
