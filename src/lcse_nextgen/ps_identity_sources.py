"""Signed P_id identity contracts and evidence-backed source projection."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import base64
import json
import math
import re
from typing import Any, Mapping, Protocol

from .eag_ps import GenerationStatus, digest
from .eag_ps_discovery import (
    EAGPSAnchorV1,
    PredicateProposalV1,
    compile_predicate_cards,
    formalize_predicate_proposal,
)
from .evidence import EvidenceGraph, EvidenceVerification


class PredicateProposalProvider(Protocol):
    """Untrusted, replaceable semantic proposal source; outputs are never proof."""

    def propose(
        self, anchor: EAGPSAnchorV1, *,
        schema: Mapping[str, str],
        constants: Mapping[str, tuple[Any, ...]],
        universe_refs: tuple[str, ...],
        rows: tuple[Mapping[str, Any], ...],
        now: datetime,
    ) -> tuple[PredicateProposalV1, ...]: ...
from .model import FourValue
from .open_domain_scope import OpenDomainScopeSnapshot
from .ps_identity import (
    PSIdentityTargetContractRenewalRequest,
    PSIdentityTargetContractRenewalRequired,
    PSReductionSourceSnapshot,
)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


@dataclass(frozen=True)
class PSIdentityTargetContractV1:
    tenant_ref: str
    scope_id: str
    scope_digest: str
    target_structure_ref: str
    object_domain_digest: str
    semantic_version: str
    precision_ref: str
    logic_layer_ref: str
    limiting_standard_ref: str
    application_range_ref: str
    time_window_ref: str
    rank_ref: str
    target_extension: tuple[str, ...]
    candidate_language_ref: str
    candidate_language_version: str
    candidate_generator_ref: str
    candidate_generator_version: str
    schema: tuple[tuple[str, str], ...]
    constants: tuple[tuple[str, tuple[Any, ...]], ...]
    candidate_language_complete: bool
    source_evidence_snapshot_digest: str
    scope_evidence_snapshot_digest: str
    rule_snapshot_ref: str
    rule_version: str
    rule_snapshot_digest: str
    issuer_ref: str
    verifier_id: str
    issued_at: str
    expires_at: str
    signature: str

    def body(self) -> dict[str, Any]:
        return {key: value for key, value in asdict(self).items() if key != "signature"}

    def to_payload(self) -> dict[str, Any]:
        payload = self.body()
        payload["signature"] = self.signature
        payload["contract_ref"] = self.contract_ref
        return payload

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> "PSIdentityTargetContractV1":
        if not isinstance(payload, Mapping):
            raise ValueError("PS_IDENTITY_CONTRACT_PAYLOAD_INVALID")
        values = dict(payload)
        contract_ref = values.pop("contract_ref", None)
        if set(values) != set(cls.__dataclass_fields__):
            raise ValueError("PS_IDENTITY_CONTRACT_PAYLOAD_FIELDS_INVALID")
        try:
            values["target_extension"] = tuple(values["target_extension"])
            values["schema"] = tuple(tuple(item) for item in values["schema"])
            values["constants"] = tuple((item[0], tuple(item[1])) for item in values["constants"])
            contract = cls(**values)
        except (TypeError, ValueError, KeyError):
            raise ValueError("PS_IDENTITY_CONTRACT_PAYLOAD_INVALID") from None
        if contract.validate() or contract.contract_ref != contract_ref:
            raise ValueError("PS_IDENTITY_CONTRACT_PAYLOAD_BINDING_INVALID")
        return contract


    @property
    def content_digest(self) -> str:
        return digest(self.body())

    @property
    def contract_ref(self) -> str:
        return "ps-identity-contract-sha256:" + self.content_digest

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        required = (
            self.tenant_ref, self.scope_id, self.scope_digest,
            self.target_structure_ref, self.object_domain_digest,
            self.semantic_version, self.precision_ref, self.logic_layer_ref,
            self.limiting_standard_ref, self.application_range_ref,
            self.time_window_ref, self.rank_ref, self.candidate_language_ref,
            self.candidate_language_version, self.candidate_generator_ref,
            self.candidate_generator_version, self.rule_snapshot_ref,
            self.rule_version, self.issuer_ref, self.verifier_id,
        )
        if any(not isinstance(value, str) or not value.strip() for value in required):
            issues.append("PS_IDENTITY_CONTRACT_REQUIRED_FIELD_INVALID")
        for name, value in (
            ("scope", self.scope_digest),
            ("object_domain", self.object_domain_digest),
            ("source_evidence", self.source_evidence_snapshot_digest),
            ("scope_evidence", self.scope_evidence_snapshot_digest),
            ("rule", self.rule_snapshot_digest),
        ):
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
                issues.append("PS_IDENTITY_CONTRACT_" + name.upper() + "_DIGEST_INVALID")
        if (not isinstance(self.target_extension, tuple) or not self.target_extension
            or self.target_extension != tuple(sorted(set(self.target_extension)))
            or any(not isinstance(value, str) or not value for value in self.target_extension)
            or self.target_structure_ref not in self.target_extension):
            issues.append("PS_IDENTITY_CONTRACT_TARGET_EXTENSION_INVALID")
        if (not isinstance(self.schema, tuple) or not self.schema
            or self.schema != tuple(sorted(self.schema))
            or any(not isinstance(item, tuple) or len(item) != 2
                   or not isinstance(item[0], str) or not item[0]
                   or not isinstance(item[1], str) or not item[1] for item in self.schema)
            or len({item[0] for item in self.schema if isinstance(item, tuple) and item}) != len(self.schema)):
            issues.append("PS_IDENTITY_CONTRACT_SCHEMA_INVALID")
        if (not isinstance(self.constants, tuple)
            or self.constants != tuple(sorted(self.constants, key=lambda item: item[0] if isinstance(item, tuple) and item else ""))
            or any(not isinstance(item, tuple) or len(item) != 2
                   or not isinstance(item[0], str) or not isinstance(item[1], tuple)
                   for item in self.constants)):
            issues.append("PS_IDENTITY_CONTRACT_CONSTANTS_INVALID")
        if (isinstance(self.schema, tuple) and isinstance(self.constants, tuple)
            and {item[0] for item in self.schema if isinstance(item, tuple) and item}
            != {item[0] for item in self.constants if isinstance(item, tuple) and item}):
            issues.append("PS_IDENTITY_CONTRACT_CONSTANTS_SCHEMA_MISMATCH")
        if type(self.candidate_language_complete) is not bool:
            issues.append("PS_IDENTITY_CONTRACT_LANGUAGE_COMPLETENESS_INVALID")
        try:
            issued = datetime.fromisoformat(self.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            if (issued.tzinfo is None or expires.tzinfo is None or expires <= issued
                or expires - issued > timedelta(days=30)):
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            issues.append("PS_IDENTITY_CONTRACT_TIME_WINDOW_INVALID")
        if not isinstance(self.signature, str) or not re.fullmatch(r"[A-Za-z0-9_-]{86}", self.signature):
            issues.append("PS_IDENTITY_CONTRACT_SIGNATURE_INVALID")
        return tuple(sorted(set(issues)))


class PSIdentityTargetContractSigner(Protocol):
    issuer_ref: str
    verifier_id: str
    def sign(self, body: Mapping[str, Any]) -> PSIdentityTargetContractV1: ...


class PSIdentityTargetContractVerifier(Protocol):
    def verify(
        self, contract: PSIdentityTargetContractV1, expected: Mapping[str, Any], *,
        now: datetime,
    ) -> bool: ...


class Ed25519PSIdentityTargetContractSigner:
    def __init__(self, signing_key: Any, verifier_id: str, *, issuer_ref: str):
        if not callable(getattr(signing_key, "sign", None)):
            raise ValueError("PS_IDENTITY_CONTRACT_SIGNING_KEY_INVALID")
        if not isinstance(verifier_id, str) or not verifier_id.startswith("ed25519:"):
            raise ValueError("PS_IDENTITY_CONTRACT_VERIFIER_ID_INVALID")
        if not isinstance(issuer_ref, str) or not issuer_ref.strip():
            raise ValueError("PS_IDENTITY_CONTRACT_ISSUER_REQUIRED")
        self.signing_key = signing_key
        self.verifier_id = verifier_id
        self.issuer_ref = issuer_ref

    def sign(self, body: Mapping[str, Any]) -> PSIdentityTargetContractV1:
        required = {
            field for field in PSIdentityTargetContractV1.__dataclass_fields__
            if field not in {"signature", "issuer_ref", "verifier_id"}
        }
        if not isinstance(body, Mapping) or set(body) != required:
            raise ValueError("PS_IDENTITY_CONTRACT_BODY_FIELDS_INVALID")
        values = dict(body)
        values.update({"issuer_ref": self.issuer_ref, "verifier_id": self.verifier_id, "signature": ""})
        unsigned = PSIdentityTargetContractV1(**values)
        if any(issue != "PS_IDENTITY_CONTRACT_SIGNATURE_INVALID" for issue in unsigned.validate()):
            raise ValueError("PS_IDENTITY_CONTRACT_BODY_INVALID")
        try:
            signature = self.signing_key.sign(_canonical(unsigned.body()).encode("utf-8"))
        except Exception:
            raise RuntimeError("PS_IDENTITY_CONTRACT_SIGNING_FAILED") from None
        if not isinstance(signature, bytes) or len(signature) != 64:
            raise RuntimeError("PS_IDENTITY_CONTRACT_SIGNER_SIGNATURE_INVALID")
        encoded = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
        signed = PSIdentityTargetContractV1(**{**values, "signature": encoded})
        if signed.validate():
            raise ValueError("PS_IDENTITY_CONTRACT_SIGNED_RECORD_INVALID")
        return signed


class Ed25519PSIdentityTargetContractVerifier:
    def __init__(self, verification_key: Any, verifier_id: str, *, issuer_ref: str):
        if not callable(getattr(verification_key, "verify", None)):
            raise ValueError("PS_IDENTITY_CONTRACT_VERIFICATION_KEY_INVALID")
        self.verification_key = verification_key
        self.verifier_id = verifier_id
        self.issuer_ref = issuer_ref

    def verify(self, contract, expected, *, now: datetime) -> bool:
        if (not isinstance(contract, PSIdentityTargetContractV1) or contract.validate()
            or not isinstance(now, datetime) or now.tzinfo is None
            or contract.verifier_id != self.verifier_id
            or contract.issuer_ref != self.issuer_ref
            or not isinstance(expected, Mapping)):
            return False
        body = contract.body()
        if any(body.get(key) != value for key, value in expected.items()):
            return False
        try:
            issued = datetime.fromisoformat(contract.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(contract.expires_at.replace("Z", "+00:00"))
            instant = now.astimezone(timezone.utc)
            if issued.tzinfo is None or expires.tzinfo is None or issued > instant or expires <= instant:
                return False
            signature = base64.urlsafe_b64decode(contract.signature + "==")
            self.verification_key.verify(signature, _canonical(body).encode("utf-8"))
            return True
        except Exception:
            return False


class PSIdentityTargetContractStore(Protocol):
    def tenant_context(self) -> str: ...
    def put(
        self, contract: PSIdentityTargetContractV1, *,
        now: datetime | None = None,
        approval_record: Mapping[str, Any] | None = None,
    ) -> bool: ...
    def get(
        self, tenant_ref: str, scope_id: str, target_ref: str,
        scope_digest: str | None = None, *,
        contract_ref: str | None = None,
        now: datetime | None = None,
    ) -> PSIdentityTargetContractV1 | None: ...
    def verify_integrity(self) -> bool: ...


class InMemoryPSIdentityTargetContractStore:
    """Test/reference store only; production must use the PostgreSQL adapter."""

    def __init__(self, tenant_ref: str):
        self._tenant_ref = tenant_ref
        self._contracts: dict[
            tuple[str, str, str, str, str], PSIdentityTargetContractV1
        ] = {}
        self._approval_records: dict[str, dict[str, Any]] = {}

    def tenant_context(self) -> str:
        return self._tenant_ref

    def put(
        self, contract: PSIdentityTargetContractV1, *,
        now: datetime | None = None,
        approval_record: Mapping[str, Any] | None = None,
    ) -> bool:
        if not isinstance(contract, PSIdentityTargetContractV1) or contract.validate():
            raise ValueError("PS_IDENTITY_CONTRACT_STORE_RECORD_INVALID")
        if contract.tenant_ref != self._tenant_ref:
            raise ValueError("PS_IDENTITY_CONTRACT_STORE_TENANT_MISMATCH")
        approval_payload = None
        if approval_record is not None:
            if not isinstance(approval_record, Mapping):
                raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_RECORD_INVALID")
            approval_payload = dict(approval_record)
            approval_body = {
                key: value for key, value in approval_payload.items()
                if key not in {"approval_ref", "approval_digest", "signature"}
            }
            approval_digest = digest(approval_body)
            if (
                approval_payload.get("approval_digest") != approval_digest
                or approval_payload.get("approval_ref")
                    != "ps-identity-contract-approval-sha256:" + approval_digest
                or not isinstance(approval_payload.get("signature"), str)
            ):
                raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_CONTENT_ADDRESS_INVALID")
        key = (
            contract.tenant_ref, contract.scope_id,
            contract.target_structure_ref, contract.scope_digest,
            contract.contract_ref,
        )
        existing = self._contracts.get(key)
        if existing is not None and existing != contract:
            raise ValueError("PS_IDENTITY_CONTRACT_STORE_IMMUTABLE_CONFLICT")
        existing_approval = self._approval_records.get(contract.contract_ref)
        if (
            approval_payload is not None
            and existing_approval is not None
            and existing_approval != approval_payload
        ):
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_AUDIT_IMMUTABLE_CONFLICT")
        if existing is not None and approval_payload is not None and existing_approval is None:
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_AUDIT_IMMUTABLE_CONFLICT")
        self._contracts[key] = contract
        if existing is None and approval_payload is not None:
            self._approval_records[contract.contract_ref] = approval_payload
        return existing is None

    def get(
        self, tenant_ref: str, scope_id: str, target_ref: str,
        scope_digest: str | None = None, *,
        contract_ref: str | None = None,
        now: datetime | None = None,
    ):
        if tenant_ref != self._tenant_ref:
            return None
        if now is not None and (not isinstance(now, datetime) or now.tzinfo is None):
            raise ValueError("PS_IDENTITY_CONTRACT_STORE_NOW_INVALID")
        matches = tuple(
            contract for key, contract in self._contracts.items()
            if key[:3] == (tenant_ref, scope_id, target_ref)
            and (scope_digest is None or key[3] == scope_digest)
            and (contract_ref is None or key[4] == contract_ref)
        )
        if now is not None:
            instant = now.astimezone(timezone.utc)
            matches = tuple(
                contract for contract in matches
                if datetime.fromisoformat(contract.issued_at.replace("Z", "+00:00")) <= instant
                and datetime.fromisoformat(contract.expires_at.replace("Z", "+00:00")) > instant
            )
        if not matches:
            return None
        if scope_digest is None and contract_ref is None:
            scope_digests = {contract.scope_digest for contract in matches}
            if len(scope_digests) > 1:
                raise ValueError("PS_IDENTITY_CONTRACT_SCOPE_DIGEST_REQUIRED")
        if contract_ref is not None:
            return matches[0] if len(matches) == 1 else None
        return max(
            matches,
            key=lambda contract: datetime.fromisoformat(
                contract.issued_at.replace("Z", "+00:00")
            ),
        )

    def verify_integrity(self) -> bool:
        contracts_valid = all(
            contract.validate() == ()
            and key == (
                contract.tenant_ref, contract.scope_id,
                contract.target_structure_ref, contract.scope_digest,
                contract.contract_ref,
            )
            and contract.contract_ref == "ps-identity-contract-sha256:" + digest(contract.body())
            for key, contract in self._contracts.items()
        )
        contracts_by_ref = {
            contract.contract_ref: contract for contract in self._contracts.values()
        }
        approvals_valid = all(
            contract_ref in contracts_by_ref
            and digest({
                key: value for key, value in payload.items()
                if key not in {"approval_ref", "approval_digest", "signature"}
            }) == payload.get("approval_digest")
            and payload.get("approval_ref")
                == "ps-identity-contract-approval-sha256:" + payload.get("approval_digest", "")
            and isinstance(payload.get("signature"), str)
            and bool(payload.get("signature"))
            for contract_ref, payload in self._approval_records.items()
        )
        return contracts_valid and approvals_valid


class PSIdentityContractRenewalApprovalVerifier(Protocol):
    """Verifies an independent authority's approval for one exact renewal request."""

    def verify(
        self, approval: Any, request: PSIdentityTargetContractRenewalRequest,
        contract_terms: Mapping[str, Any], *, now: datetime,
    ) -> bool: ...


class PSIdentityTargetContractRenewalService:
    """Authority-side issuer; deliberately separate from the P_id reduction service."""

    _TERM_FIELDS = frozenset({
        "target_extension", "candidate_language_ref", "candidate_language_version",
        "candidate_generator_ref", "candidate_generator_version", "schema",
        "constants", "candidate_language_complete",
    })

    def __init__(
        self, *, signer: PSIdentityTargetContractSigner,
        contract_verifier: PSIdentityTargetContractVerifier,
        approval_verifier: PSIdentityContractRenewalApprovalVerifier,
        contract_store: PSIdentityTargetContractStore,
        contract_ttl: timedelta = timedelta(days=7),
    ):
        for dependency, methods, label in (
            (signer, ("sign",), "SIGNER"),
            (contract_verifier, ("verify",), "CONTRACT_VERIFIER"),
            (approval_verifier, ("verify",), "APPROVAL_VERIFIER"),
            (contract_store, ("tenant_context", "put", "get", "verify_integrity"), "STORE"),
        ):
            if any(not callable(getattr(dependency, method, None)) for method in methods):
                raise ValueError("P_ID_CONTRACT_RENEWAL_" + label + "_INVALID")
        if (
            getattr(signer, "issuer_ref", None) != getattr(contract_verifier, "issuer_ref", None)
            or getattr(signer, "verifier_id", None) != getattr(contract_verifier, "verifier_id", None)
        ):
            raise ValueError("P_ID_CONTRACT_RENEWAL_SIGNER_VERIFIER_MISMATCH")
        if (
            not isinstance(contract_ttl, timedelta)
            or not timedelta(seconds=1) <= contract_ttl <= timedelta(days=30)
        ):
            raise ValueError("P_ID_CONTRACT_RENEWAL_TTL_INVALID")
        self.signer = signer
        self.contract_verifier = contract_verifier
        self.approval_verifier = approval_verifier
        self.contract_store = contract_store
        self.contract_ttl = contract_ttl

    def issue(
        self, request: PSIdentityTargetContractRenewalRequest, approval: Any,
        *, contract_terms: Mapping[str, Any], now: datetime,
    ) -> PSIdentityTargetContractV1:
        if (
            not isinstance(request, PSIdentityTargetContractRenewalRequest)
            or request.validate()
        ):
            raise ValueError("P_ID_CONTRACT_RENEWAL_REQUEST_INVALID")
        if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("P_ID_CONTRACT_RENEWAL_TIME_INVALID")
        instant = now.astimezone(timezone.utc)
        if self.contract_store.tenant_context() != request.tenant_ref:
            raise ValueError("P_ID_CONTRACT_RENEWAL_TENANT_CONTEXT_MISMATCH")
        if (
            not isinstance(contract_terms, Mapping)
            or set(contract_terms) != self._TERM_FIELDS
        ):
            raise ValueError("P_ID_CONTRACT_RENEWAL_TERMS_INVALID")
        if self.approval_verifier.verify(
            approval, request, contract_terms, now=instant,
        ) is not True:
            raise PermissionError("P_ID_CONTRACT_RENEWAL_AUTHORITY_APPROVAL_REQUIRED")

        body = request.expected_contract_binding()
        body.update(dict(contract_terms))
        body.update({
            "issued_at": instant.isoformat(),
            "expires_at": (instant + self.contract_ttl).isoformat(),
        })
        contract = self.signer.sign(body)
        if (
            not isinstance(contract, PSIdentityTargetContractV1)
            or contract.validate()
            or not self.contract_verifier.verify(
                contract, request.expected_contract_binding(), now=instant,
            )
        ):
            raise ValueError("P_ID_CONTRACT_RENEWAL_SIGNED_CONTRACT_INVALID")
        self.contract_store.put(contract)
        stored = self.contract_store.get(
            request.tenant_ref, request.scope_id, request.target_structure_ref,
            request.scope_digest,
        )
        if (
            stored != contract
            or stored.contract_ref != contract.contract_ref
            or stored.content_digest != contract.content_digest
            or self.contract_store.verify_integrity() is not True
        ):
            raise ValueError("P_ID_CONTRACT_RENEWAL_DURABLE_READBACK_FAILED")
        return stored


@dataclass(frozen=True)
class PSIdentityTargetContractTerms:
    """Authority-approved identity language terms; never generated by the AI reducer."""

    target_extension: tuple[str, ...]
    candidate_language_ref: str
    candidate_language_version: str
    candidate_generator_ref: str
    candidate_generator_version: str
    schema: tuple[tuple[str, str], ...]
    constants: tuple[tuple[str, tuple[Any, ...]], ...]
    candidate_language_complete: bool

    def body(self) -> dict[str, Any]:
        return asdict(self)

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if (not isinstance(self.target_extension, tuple) or not self.target_extension
            or self.target_extension != tuple(sorted(set(self.target_extension)))
            or any(not isinstance(value, str) or not value.strip() for value in self.target_extension)):
            issues.append("PS_IDENTITY_RENEWAL_TARGET_EXTENSION_INVALID")
        for name, value in (
            ("candidate_language_ref", self.candidate_language_ref),
            ("candidate_language_version", self.candidate_language_version),
            ("candidate_generator_ref", self.candidate_generator_ref),
            ("candidate_generator_version", self.candidate_generator_version),
        ):
            if not isinstance(value, str) or not value.strip():
                issues.append("PS_IDENTITY_RENEWAL_" + name.upper() + "_INVALID")
        if (not isinstance(self.schema, tuple) or not self.schema
            or self.schema != tuple(sorted(self.schema))
            or any(not isinstance(item, tuple) or len(item) != 2
                   or any(not isinstance(part, str) or not part.strip() for part in item)
                   for item in self.schema)
            or len({item[0] for item in self.schema if isinstance(item, tuple) and item}) != len(self.schema)):
            issues.append("PS_IDENTITY_RENEWAL_SCHEMA_INVALID")
        if (not isinstance(self.constants, tuple)
            or self.constants != tuple(sorted(self.constants, key=lambda item: item[0] if isinstance(item, tuple) and item else ""))
            or any(not isinstance(item, tuple) or len(item) != 2
                   or not isinstance(item[0], str) or not isinstance(item[1], tuple)
                   for item in self.constants)):
            issues.append("PS_IDENTITY_RENEWAL_CONSTANTS_INVALID")
        if ({item[0] for item in self.schema if isinstance(item, tuple) and item}
            != {item[0] for item in self.constants if isinstance(item, tuple) and item}):
            issues.append("PS_IDENTITY_RENEWAL_CONSTANTS_SCHEMA_MISMATCH")
        if type(self.candidate_language_complete) is not bool:
            issues.append("PS_IDENTITY_RENEWAL_LANGUAGE_COMPLETENESS_INVALID")
        return tuple(sorted(set(issues)))



@dataclass(frozen=True)
class PSIdentityTargetContractApprovalRequestV1:
    """Content-addressed request for an independent authority to approve new P_id terms."""

    tenant_ref: str
    scope_id: str
    target_structure_ref: str
    scope_digest: str
    object_domain_digest: str
    semantic_version: str
    precision_ref: str
    logic_layer_ref: str
    limiting_standard_ref: str
    application_range_ref: str
    time_window_ref: str
    rank_ref: str
    source_evidence_snapshot_digest: str
    scope_evidence_snapshot_digest: str
    rule_snapshot_ref: str
    rule_version: str
    rule_snapshot_digest: str
    requester_ref: str
    reason_codes: tuple[str, ...]
    requested_at: str
    expires_at: str

    def body(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def request_digest(self) -> str:
        return digest(self.body())

    @property
    def request_ref(self) -> str:
        return "ps-identity-contract-approval-request-sha256:" + self.request_digest

    def to_payload(self) -> dict[str, Any]:
        return {**self.body(), "request_digest": self.request_digest, "request_ref": self.request_ref}

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        required = (
            self.tenant_ref, self.scope_id, self.target_structure_ref,
            self.request_ref, self.semantic_version, self.precision_ref, self.logic_layer_ref,
            self.limiting_standard_ref, self.application_range_ref,
            self.time_window_ref, self.rank_ref, self.rule_snapshot_ref,
            self.rule_version, self.requester_ref,
        )
        if any(not isinstance(value, str) or not value.strip() for value in required):
            issues.append("PS_IDENTITY_CONTRACT_APPROVAL_REQUEST_REQUIRED_FIELD_INVALID")
        for name, value in (
            ("scope", self.scope_digest),
            ("object_domain", self.object_domain_digest),
            ("source_evidence", self.source_evidence_snapshot_digest),
            ("scope_evidence", self.scope_evidence_snapshot_digest),
            ("rule", self.rule_snapshot_digest),
        ):
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
                issues.append("PS_IDENTITY_CONTRACT_APPROVAL_REQUEST_" + name.upper() + "_DIGEST_INVALID")
        if (
            not isinstance(self.reason_codes, tuple) or not self.reason_codes
            or self.reason_codes != tuple(sorted(set(self.reason_codes)))
            or any(not isinstance(item, str) or not item.strip() for item in self.reason_codes)
        ):
            issues.append("PS_IDENTITY_CONTRACT_APPROVAL_REQUEST_REASONS_INVALID")
        try:
            requested = datetime.fromisoformat(self.requested_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            if requested.tzinfo is None or expires.tzinfo is None or expires <= requested:
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            issues.append("PS_IDENTITY_CONTRACT_APPROVAL_REQUEST_TIME_WINDOW_INVALID")
        return tuple(sorted(set(issues)))

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> "PSIdentityTargetContractApprovalRequestV1":
        if not isinstance(payload, Mapping):
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_REQUEST_PAYLOAD_INVALID")
        expected = set(cls.__dataclass_fields__) | {"request_digest", "request_ref"}
        if set(payload) != expected:
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_REQUEST_PAYLOAD_FIELDS_INVALID")
        values = {key: payload[key] for key in cls.__dataclass_fields__}
        values["reason_codes"] = tuple(values.get("reason_codes", ()))
        request = cls(**values)
        if (
            request.validate()
            or payload.get("request_digest") != request.request_digest
            or payload.get("request_ref") != request.request_ref
        ):
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_REQUEST_PAYLOAD_INTEGRITY_FAILED")
        return request

    @classmethod
    def create(
        cls, scope: OpenDomainScopeSnapshot, evidence_snapshot: Any, *,
        target_structure_ref: str, requester_ref: str,
        now: datetime | None = None,
        ttl: timedelta = timedelta(hours=24),
        reason_codes: tuple[str, ...] = ("P_ID_CONTRACT_RENEWAL_REQUIRED",),
    ) -> "PSIdentityTargetContractApprovalRequestV1":
        instant = now or datetime.now(timezone.utc)
        if (
            not isinstance(instant, datetime) or instant.tzinfo is None
            or not isinstance(ttl, timedelta)
            or not timedelta(minutes=1) <= ttl <= timedelta(days=7)
            or not isinstance(scope, OpenDomainScopeSnapshot) or scope.validate()
            or getattr(evidence_snapshot, "tenant_ref", "") != scope.tenant_ref
            or not re.fullmatch(r"[0-9a-f]{64}", getattr(evidence_snapshot, "snapshot_digest", ""))
        ):
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_REQUEST_INPUT_INVALID")
        identity_scope = scope.to_identity_local_scope(target_structure_ref)
        parameter_digests = dict(scope.parameter_digests)
        request = cls(
            tenant_ref=scope.tenant_ref,
            scope_id=scope.scope_id,
            target_structure_ref=target_structure_ref,
            scope_digest=identity_scope.scope_digest,
            object_domain_digest=scope.object_domain.snapshot_digest,
            semantic_version=scope.semantic_domain.semantic_version,
            precision_ref=scope.semantic_domain.precision_ref,
            logic_layer_ref=scope.logic_layer_ref,
            limiting_standard_ref=scope.limiting_standard_ref,
            application_range_ref=scope.application_range_ref,
            time_window_ref=scope.time_window_ref,
            rank_ref=scope.rank_ref,
            source_evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
            scope_evidence_snapshot_digest=scope.evidence_domain.snapshot_digest,
            rule_snapshot_ref=scope.rule_snapshot_ref,
            rule_version=scope.rule_version,
            rule_snapshot_digest=parameter_digests.get("rule_snapshot", ""),
            requester_ref=requester_ref,
            reason_codes=tuple(sorted(set(reason_codes))),
            requested_at=instant.astimezone(timezone.utc).isoformat(),
            expires_at=(instant.astimezone(timezone.utc) + ttl).isoformat(),
        )
        if request.validate():
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_REQUEST_INVALID")
        return request


@dataclass(frozen=True)
class PSIdentityTargetContractApprovalV1:
    tenant_ref: str
    scope_id: str
    target_structure_ref: str
    request_ref: str
    scope_digest: str
    object_domain_digest: str
    semantic_version: str
    precision_ref: str
    logic_layer_ref: str
    limiting_standard_ref: str
    application_range_ref: str
    time_window_ref: str
    rank_ref: str
    source_evidence_snapshot_digest: str
    scope_evidence_snapshot_digest: str
    rule_snapshot_ref: str
    rule_version: str
    rule_snapshot_digest: str
    terms_digest: str
    approver_ref: str
    issuer_ref: str
    verifier_id: str
    issued_at: str
    expires_at: str
    signature: str

    def body(self) -> dict[str, Any]:
        return {key: value for key, value in asdict(self).items() if key != "signature"}

    @property
    def approval_digest(self) -> str:
        return digest(self.body())

    @property
    def approval_ref(self) -> str:
        return "ps-identity-contract-approval-sha256:" + self.approval_digest

    def to_payload(self) -> dict[str, Any]:
        return {
            **self.body(),
            "approval_digest": self.approval_digest,
            "approval_ref": self.approval_ref,
            "signature": self.signature,
        }

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        required = (
            self.tenant_ref, self.scope_id, self.target_structure_ref,
            self.request_ref, self.semantic_version, self.precision_ref, self.logic_layer_ref,
            self.limiting_standard_ref, self.application_range_ref,
            self.time_window_ref, self.rank_ref, self.rule_snapshot_ref,
            self.rule_version, self.approver_ref, self.issuer_ref, self.verifier_id,
        )
        if any(not isinstance(value, str) or not value.strip() for value in required):
            issues.append("PS_IDENTITY_CONTRACT_APPROVAL_REQUIRED_FIELD_INVALID")
        if (
            not isinstance(self.request_ref, str)
            or not self.request_ref.startswith("ps-identity-contract-approval-request-sha256:")
            or len(self.request_ref) != len("ps-identity-contract-approval-request-sha256:") + 64
            or any(ch not in "0123456789abcdef" for ch in self.request_ref.split(":")[-1])
        ):
            issues.append("PS_IDENTITY_CONTRACT_APPROVAL_REQUEST_REF_INVALID")
        for name, value in (
            ("scope", self.scope_digest),
            ("object_domain", self.object_domain_digest),
            ("source_evidence", self.source_evidence_snapshot_digest),
            ("scope_evidence", self.scope_evidence_snapshot_digest),
            ("rule", self.rule_snapshot_digest),
            ("terms", self.terms_digest),
        ):
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
                issues.append("PS_IDENTITY_CONTRACT_APPROVAL_" + name.upper() + "_DIGEST_INVALID")
        try:
            issued = datetime.fromisoformat(self.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            if issued.tzinfo is None or expires.tzinfo is None or expires <= issued:
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            issues.append("PS_IDENTITY_CONTRACT_APPROVAL_TIME_WINDOW_INVALID")
        if not isinstance(self.signature, str) or not re.fullmatch(r"[A-Za-z0-9_-]{86}", self.signature):
            issues.append("PS_IDENTITY_CONTRACT_APPROVAL_SIGNATURE_INVALID")
        return tuple(sorted(set(issues)))


class PSIdentityTargetContractApprovalSigner:
    """Separate authority key; never injected into the AI semantic service or reducer."""

    def __init__(self, signing_key: Any, verifier_id: str, *, issuer_ref: str):
        if not callable(getattr(signing_key, "sign", None)):
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_SIGNING_KEY_INVALID")
        if not isinstance(verifier_id, str) or not verifier_id.startswith("ed25519:"):
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_VERIFIER_ID_INVALID")
        if not isinstance(issuer_ref, str) or not issuer_ref.strip():
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_ISSUER_REQUIRED")
        self.signing_key = signing_key
        self.verifier_id = verifier_id
        self.issuer_ref = issuer_ref

    def sign(self, body: Mapping[str, Any]) -> PSIdentityTargetContractApprovalV1:
        required = {
            field for field in PSIdentityTargetContractApprovalV1.__dataclass_fields__
            if field not in {"signature", "issuer_ref", "verifier_id"}
        }
        if not isinstance(body, Mapping) or set(body) != required:
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_BODY_FIELDS_INVALID")
        values = dict(body)
        values.update({"issuer_ref": self.issuer_ref, "verifier_id": self.verifier_id, "signature": ""})
        unsigned = PSIdentityTargetContractApprovalV1(**values)
        if any(issue != "PS_IDENTITY_CONTRACT_APPROVAL_SIGNATURE_INVALID" for issue in unsigned.validate()):
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_BODY_INVALID")
        signature = self.signing_key.sign(_canonical(unsigned.body()).encode("utf-8"))
        if not isinstance(signature, bytes) or len(signature) != 64:
            raise RuntimeError("PS_IDENTITY_CONTRACT_APPROVAL_SIGNER_SIGNATURE_INVALID")
        encoded = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
        signed = PSIdentityTargetContractApprovalV1(**{**values, "signature": encoded})
        if signed.validate():
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_SIGNED_RECORD_INVALID")
        return signed


class PSIdentityTargetContractApprovalVerifier(Protocol):
    def verify(
        self, approval: PSIdentityTargetContractApprovalV1,
        expected: Mapping[str, Any], *, now: datetime,
    ) -> bool: ...


class Ed25519PSIdentityTargetContractApprovalVerifier:
    def __init__(self, verification_key: Any, verifier_id: str, *, issuer_ref: str):
        if not callable(getattr(verification_key, "verify", None)):
            raise ValueError("PS_IDENTITY_CONTRACT_APPROVAL_VERIFICATION_KEY_INVALID")
        self.verification_key = verification_key
        self.verifier_id = verifier_id
        self.issuer_ref = issuer_ref

    def verify(self, approval: PSIdentityTargetContractApprovalV1,
               expected: Mapping[str, Any], *, now: datetime) -> bool:
        if (not isinstance(approval, PSIdentityTargetContractApprovalV1)
            or approval.validate() or not isinstance(expected, Mapping)
            or not isinstance(now, datetime) or now.tzinfo is None
            or approval.verifier_id != self.verifier_id
            or approval.issuer_ref != self.issuer_ref):
            return False
        body = approval.body()
        if any(body.get(key) != value for key, value in expected.items()):
            return False
        try:
            issued = datetime.fromisoformat(approval.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(approval.expires_at.replace("Z", "+00:00"))
            instant = now.astimezone(timezone.utc)
            if issued.tzinfo is None or expires.tzinfo is None or issued > instant or expires <= instant:
                return False
            signature = base64.urlsafe_b64decode(approval.signature + "==")
            self.verification_key.verify(signature, _canonical(body).encode("utf-8"))
            return True
        except Exception:
            return False


class PSIdentityTargetContractApprovalRenewalServiceV1:
    """Issues a new immutable P_id contract only after separate authority approval."""

    def __init__(
        self, *, contract_store: "PSIdentityTargetContractStore",
        contract_signer: PSIdentityTargetContractSigner,
        contract_verifier: PSIdentityTargetContractVerifier,
        approval_verifier: PSIdentityTargetContractApprovalVerifier,
        contract_ttl: timedelta = timedelta(days=7),
    ):
        if (not isinstance(contract_ttl, timedelta)
            or not timedelta(seconds=1) <= contract_ttl <= timedelta(days=30)):
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_TTL_INVALID")
        if (
            getattr(contract_signer, "verifier_id", None)
                == getattr(approval_verifier, "verifier_id", None)
            or getattr(contract_signer, "issuer_ref", None)
                == getattr(approval_verifier, "issuer_ref", None)
        ):
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_TRUST_ROOTS_NOT_SEPARATE")
        self.contract_store = contract_store
        self.contract_signer = contract_signer
        self.contract_verifier = contract_verifier
        self.approval_verifier = approval_verifier
        self.contract_ttl = contract_ttl

    def issue(
        self, scope: OpenDomainScopeSnapshot, evidence_snapshot: Any, *,
        target_structure_ref: str, terms: PSIdentityTargetContractTerms,
        approval_request: PSIdentityTargetContractApprovalRequestV1,
        approval: PSIdentityTargetContractApprovalV1, now: datetime | None = None,
    ) -> PSIdentityTargetContractV1:
        instant = now or datetime.now(timezone.utc)
        if not isinstance(instant, datetime) or instant.tzinfo is None:
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_NOW_INVALID")
        if not isinstance(scope, OpenDomainScopeSnapshot) or scope.validate():
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_SCOPE_INVALID")
        if not isinstance(terms, PSIdentityTargetContractTerms) or terms.validate():
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_TERMS_INVALID")
        if not isinstance(approval_request, PSIdentityTargetContractApprovalRequestV1) or approval_request.validate():
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_APPROVAL_REQUEST_INVALID")
        if not isinstance(approval, PSIdentityTargetContractApprovalV1) or approval.validate():
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_APPROVAL_INVALID")
        tenant = scope.tenant_ref
        if (self.contract_store.tenant_context() != tenant
            or self.contract_store.verify_integrity() is not True):
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_STORE_TENANT_OR_INTEGRITY_FAILED")
        if (getattr(evidence_snapshot, "tenant_ref", "") != tenant
            or not re.fullmatch(r"[0-9a-f]{64}", getattr(evidence_snapshot, "snapshot_digest", ""))):
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_EVIDENCE_SNAPSHOT_INVALID")
        identity_scope = scope.to_identity_local_scope(target_structure_ref)
        object_refs = {item.object_ref for item in scope.object_domain.entries}
        if (target_structure_ref not in object_refs
            or not set(terms.target_extension).issubset(object_refs)
            or target_structure_ref not in terms.target_extension):
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_TARGET_EXTENSION_OUTSIDE_SCOPE")
        parameter_digests = dict(scope.parameter_digests)
        expected = {
            "tenant_ref": tenant,
            "scope_id": scope.scope_id,
            "scope_digest": identity_scope.scope_digest,
            "target_structure_ref": target_structure_ref,
            "object_domain_digest": scope.object_domain.snapshot_digest,
            "semantic_version": scope.semantic_domain.semantic_version,
            "precision_ref": scope.semantic_domain.precision_ref,
            "logic_layer_ref": scope.logic_layer_ref,
            "limiting_standard_ref": scope.limiting_standard_ref,
            "application_range_ref": scope.application_range_ref,
            "time_window_ref": scope.time_window_ref,
            "rank_ref": scope.rank_ref,
            "source_evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
            "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
            "rule_snapshot_ref": scope.rule_snapshot_ref,
            "rule_version": scope.rule_version,
            "rule_snapshot_digest": parameter_digests.get("rule_snapshot"),
        }
        expected_request = PSIdentityTargetContractApprovalRequestV1.create(
            scope, evidence_snapshot, target_structure_ref=target_structure_ref,
            requester_ref=approval_request.requester_ref,
            now=datetime.fromisoformat(approval_request.requested_at.replace("Z", "+00:00")),
            ttl=datetime.fromisoformat(approval_request.expires_at.replace("Z", "+00:00"))
                - datetime.fromisoformat(approval_request.requested_at.replace("Z", "+00:00")),
            reason_codes=approval_request.reason_codes,
        )
        if expected_request != approval_request:
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_APPROVAL_REQUEST_BINDING_INVALID")
        approval_expected = {
            **expected,
            "request_ref": approval_request.request_ref,
            "terms_digest": digest(terms.body()),
        }
        approval_issued = datetime.fromisoformat(approval.issued_at.replace("Z", "+00:00"))
        approval_expires = datetime.fromisoformat(approval.expires_at.replace("Z", "+00:00"))
        request_issued = datetime.fromisoformat(approval_request.requested_at.replace("Z", "+00:00"))
        request_expires = datetime.fromisoformat(approval_request.expires_at.replace("Z", "+00:00"))
        if approval_issued < request_issued or approval_expires > request_expires:
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_APPROVAL_REQUEST_TIME_BINDING_INVALID")
        if not self.approval_verifier.verify(approval, approval_expected, now=instant):
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_APPROVAL_VERIFICATION_FAILED")
        issued_at = instant.astimezone(timezone.utc).isoformat()
        expires_at = (instant.astimezone(timezone.utc) + self.contract_ttl).isoformat()
        contract_body = {
            **expected,
            **terms.body(),
            "issued_at": issued_at,
            "expires_at": expires_at,
        }
        contract = self.contract_signer.sign(contract_body)
        if (contract.validate()
            or not self.contract_verifier.verify(contract, expected, now=instant)):
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_SIGNED_CONTRACT_INVALID")
        self.contract_store.put(
            contract, now=instant, approval_record=approval.to_payload(),
        )
        stored = self.contract_store.get(
            tenant, scope.scope_id, target_structure_ref, identity_scope.scope_digest,
        )
        if (not isinstance(stored, PSIdentityTargetContractV1)
            or digest(asdict(stored)) != digest(asdict(contract))
            or self.contract_store.verify_integrity() is not True
            or not self.contract_verifier.verify(stored, expected, now=instant)):
            raise ValueError("PS_IDENTITY_CONTRACT_RENEWAL_DURABLE_READBACK_FAILED")
        return stored




class EvidenceBackedPSReductionSourceResolver:
    """Builds typed P(S) rows from scope-bound claims and verified evidence."""

    def __init__(
        self, *, contract_store: PSIdentityTargetContractStore,
        contract_verifier: PSIdentityTargetContractVerifier,
        evidence_verifier: Any, revocation_verifier: Any,
        predicate_proposal_provider: PredicateProposalProvider | None = None,
        proposal_batch_store: Any | None = None,
    ):
        if predicate_proposal_provider is not None and not callable(
            getattr(predicate_proposal_provider, "propose", None)
        ):
            raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_PROVIDER_INVALID")
        if predicate_proposal_provider is not None and proposal_batch_store is None:
            raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_STORE_REQUIRED")
        if proposal_batch_store is not None and any(
            not callable(getattr(proposal_batch_store, method, None))
            for method in ("tenant_context", "put", "get_by_digest", "get_for_anchor", "verify_integrity")
        ):
            raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_STORE_INVALID")
        for dependency, methods, label in (
            (contract_store, ("tenant_context", "get", "verify_integrity"), "CONTRACT_STORE"),
            (contract_verifier, ("verify",), "CONTRACT_VERIFIER"),
            (evidence_verifier, ("verify",), "EVIDENCE_VERIFIER"),
            (revocation_verifier, ("verify",), "REVOCATION_VERIFIER"),
        ):
            if any(not callable(getattr(dependency, method, None)) for method in methods):
                raise ValueError("PS_SOURCE_" + label + "_DEPENDENCY_INVALID")
        self.contract_store = contract_store
        self.contract_verifier = contract_verifier
        self.evidence_verifier = evidence_verifier
        self.revocation_verifier = revocation_verifier
        self.predicate_proposal_provider = predicate_proposal_provider
        self.proposal_batch_store = proposal_batch_store

    def tenant_context(self) -> str:
        return self.contract_store.tenant_context()

    def verify_integrity(self) -> bool:
        return (
            self.contract_store.verify_integrity() is True
            and (
                self.proposal_batch_store is None
                or self.proposal_batch_store.verify_integrity() is True
            )
        )

    @staticmethod
    def _decode_value(value: str, field_type: str) -> Any:
        kind = field_type.lower()
        if kind in {"bool", "boolean"}:
            if value.lower() == "true":
                return True
            if value.lower() == "false":
                return False
            raise ValueError("PS_SOURCE_TYPED_BOOLEAN_INVALID")
        if kind in {"int", "integer"}:
            return int(value)
        if kind in {"number", "float", "decimal"}:
            number = float(value)
            if not math.isfinite(number):
                raise ValueError("PS_SOURCE_TYPED_NUMBER_INVALID")
            return number
        if kind in {"json", "object", "array"}:
            return json.loads(value)
        if kind in {"string", "text", "enum"}:
            return value
        raise ValueError("PS_SOURCE_UNSUPPORTED_FIELD_TYPE")

    def resolve(
        self, scope: OpenDomainScopeSnapshot, evidence_snapshot: Any, *,
        target_structure_ref: str, now: datetime,
        proposal_batch_digest: str | None = None,
    ) -> PSReductionSourceSnapshot:
        from .evidence import EvidenceGraph

        tenant = scope.tenant_ref
        if self.tenant_context() != tenant:
            raise ValueError("PS_SOURCE_TENANT_CONTEXT_MISMATCH")
        if self.contract_store.verify_integrity() is not True:
            raise ValueError("PS_SOURCE_IDENTITY_CONTRACT_STORE_INTEGRITY_FAILED")
        if self.proposal_batch_store is not None:
            if self.proposal_batch_store.verify_integrity() is not True:
                raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_STORE_INTEGRITY_FAILED")
            if self.proposal_batch_store.tenant_context() != tenant:
                raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_TENANT_CONTEXT_MISMATCH")
        if proposal_batch_digest is not None and self.proposal_batch_store is None:
            raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_STORE_REQUIRED")
        snapshot_validate = getattr(evidence_snapshot, "validate", None)
        if callable(snapshot_validate) and snapshot_validate():
            raise ValueError("PS_SOURCE_EVIDENCE_SNAPSHOT_INVALID")
        if getattr(evidence_snapshot, "tenant_ref", "") != tenant:
            raise ValueError("PS_SOURCE_EVIDENCE_TENANT_MISMATCH")
        identity_scope = scope.to_identity_local_scope(target_structure_ref)
        contract = self.contract_store.get(
            tenant, scope.scope_id, target_structure_ref, identity_scope.scope_digest,
            now=now,
        )
        if contract is None:
            raise PSIdentityTargetContractRenewalRequired(
                PSIdentityTargetContractRenewalRequest.from_scope(
                    scope, target_structure_ref,
                    evidence_snapshot.snapshot_digest,
                ),
            )
        if not isinstance(contract, PSIdentityTargetContractV1):
            raise ValueError("PS_SOURCE_IDENTITY_CONTRACT_RECORD_INVALID")
        parameter_digests = dict(scope.parameter_digests)
        expected = {
            "tenant_ref": tenant,
            "scope_id": scope.scope_id,
            "scope_digest": identity_scope.scope_digest,
            "target_structure_ref": target_structure_ref,
            "object_domain_digest": scope.object_domain.snapshot_digest,
            "semantic_version": scope.semantic_domain.semantic_version,
            "precision_ref": scope.semantic_domain.precision_ref,
            "logic_layer_ref": scope.logic_layer_ref,
            "limiting_standard_ref": scope.limiting_standard_ref,
            "application_range_ref": scope.application_range_ref,
            "time_window_ref": scope.time_window_ref,
            "rank_ref": scope.rank_ref,
            "source_evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
            "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
            "rule_snapshot_ref": scope.rule_snapshot_ref,
            "rule_version": scope.rule_version,
            "rule_snapshot_digest": parameter_digests.get("rule_snapshot"),
        }
        if not self.contract_verifier.verify(contract, expected, now=now):
            raise ValueError("PS_SOURCE_IDENTITY_CONTRACT_VERIFICATION_FAILED")
        object_refs = tuple(sorted(item.object_ref for item in scope.object_domain.entries))
        if (not set(contract.target_extension).issubset(set(object_refs))
            or target_structure_ref not in contract.target_extension):
            raise ValueError("PS_SOURCE_TARGET_EXTENSION_OUTSIDE_OBJECT_DOMAIN")
        graph = EvidenceGraph(
            evidence_snapshot.claims, evidence_snapshot.records,
            verification_receipts=evidence_snapshot.verification_receipts,
            revocation_receipts=evidence_snapshot.revocation_receipts,
            verifier=self.evidence_verifier,
            revocation_verifier=self.revocation_verifier,
            source_snapshot_digest=evidence_snapshot.snapshot_digest,
            source_tenant_ref=tenant,
        )
        domain_entries = {entry.evidence_ref: entry for entry in scope.evidence_domain.entries}
        claims_by_key: dict[tuple[str, str], list[Any]] = {}
        for claim in evidence_snapshot.claims:
            if claim.scope_id != scope.scope_id:
                continue
            if (claim.semantics_version != scope.semantic_domain.semantic_version
                or claim.claim_id not in set(scope.claim_refs)):
                continue
            if claim.subject_ref in object_refs:
                claims_by_key.setdefault((claim.subject_ref, claim.predicate_ref), []).append(claim)
        rows = []
        used_evidence_refs: set[str] = set()
        for object_ref in object_refs:
            fields = []
            for field_ref, field_type in contract.schema:
                supported_values: list[Any] = []
                conflict = False
                matching_claims = sorted(
                    claims_by_key.get((object_ref, field_ref), ()),
                    key=lambda claim: claim.claim_id,
                )
                for claim in matching_claims:
                    selected_records = tuple(sorted(
                        (record for record in evidence_snapshot.records
                         if record.claim_id == claim.claim_id and record.scope_id == scope.scope_id),
                        key=lambda record: record.evidence_id,
                    ))
                    evidence_ids = tuple(record.evidence_id for record in selected_records)
                    used_evidence_refs.update(evidence_ids)
                    for record in selected_records:
                        payload = record.payload
                        domain_entry = domain_entries.get(record.evidence_id)
                        if (domain_entry is None
                            or domain_entry.payload_digest != record.payload_digest
                            or domain_entry.source_family_ref != record.source_family
                            or (domain_entry.claim_ref and domain_entry.claim_ref != claim.claim_id)
                            or (domain_entry.scope_ref and domain_entry.scope_ref != scope.scope_id)):
                            raise ValueError("PS_SOURCE_EVIDENCE_DOMAIN_BINDING_MISMATCH")
                        if domain_entry.status == "REVOKED":
                            if record.verification is EvidenceVerification.REVOKED:
                                pass
                            elif record.verification is EvidenceVerification.VERIFIED:
                                revocation_receipt = next(
                                    (
                                        receipt for receipt in evidence_snapshot.revocation_receipts
                                        if receipt.evidence_id == record.evidence_id
                                    ),
                                    None,
                                )
                                if (
                                    revocation_receipt is None
                                    or self.revocation_verifier is None
                                    or not self.revocation_verifier.verify(
                                        revocation_receipt, now=now,
                                    )
                                ):
                                    raise ValueError("PS_SOURCE_EVIDENCE_REVOCATION_RECEIPT_INVALID")
                            else:
                                raise ValueError("PS_SOURCE_EVIDENCE_STATUS_MISMATCH")
                        else:
                            expected_verification = {
                                "ACTIVE": EvidenceVerification.VERIFIED,
                                "UNVERIFIED": EvidenceVerification.UNVERIFIED,
                                "INVALID": EvidenceVerification.INVALID,
                            }.get(domain_entry.status)
                            if expected_verification is not None and record.verification is not expected_verification:
                                raise ValueError("PS_SOURCE_EVIDENCE_STATUS_MISMATCH")
                        if (not isinstance(payload, Mapping)
                            or payload.get("claim_id") != claim.claim_id
                            or payload.get("tenant_ref") != tenant
                            or payload.get("scope_id") != scope.scope_id
                            or payload.get("subject_ref") != claim.subject_ref
                            or payload.get("predicate_ref") != claim.predicate_ref
                            or payload.get("object_ref") != claim.object_ref
                            or payload.get("semantics_version") != claim.semantics_version):
                            raise ValueError("PS_SOURCE_EVIDENCE_CLAIM_PAYLOAD_BINDING_MISMATCH")
                    assessment = graph.assess(
                        claim.claim_id, scope.scope_id, now=now,
                        evidence_ids=evidence_ids, subject_ref=object_ref,
                    )
                    if assessment.value is FourValue.CONFLICT:
                        conflict = True
                    elif assessment.value is FourValue.TRUE:
                        supported_values.append(self._decode_value(claim.object_ref, field_type))
                distinct_values = {_canonical_value(value) for value in supported_values}
                if conflict or len(distinct_values) > 1:
                    field_value: Any = FourValue.CONFLICT
                elif supported_values:
                    field_value = supported_values[0]
                else:
                    field_value = FourValue.UNKNOWN
                fields.append((field_ref, field_value))
            rows.append((object_ref, tuple(fields)))
        if not used_evidence_refs.issubset(set(domain_entries)):
            raise ValueError("PS_SOURCE_EVIDENCE_OUTSIDE_SCOPE_SNAPSHOT")
        record_by_id = {record.evidence_id: record for record in evidence_snapshot.records}
        positive_evidence_refs = tuple(sorted(
            evidence_id for evidence_id in used_evidence_refs
            if record_by_id[evidence_id].polarity == "SUPPORTS"
        ))
        negative_evidence_refs = tuple(sorted(
            evidence_id for evidence_id in used_evidence_refs
            if record_by_id[evidence_id].polarity == "DENIES"
        ))
        anchor = EAGPSAnchorV1(
            anchor_ref="p-id-anchor:" + contract.contract_ref,
            tenant_ref=tenant,
            scope_ref=identity_scope.scope_digest,
            precision_ref=contract.precision_ref,
            positive_evidence_refs=positive_evidence_refs,
            negative_evidence_refs=negative_evidence_refs,
            norm_refs=tuple(sorted({
                contract.logic_layer_ref, contract.limiting_standard_ref,
                contract.rule_snapshot_ref,
            })),
            context_digest=digest({
                "identity_scope_digest": identity_scope.scope_digest,
                "contract_digest": contract.content_digest,
                "source_evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
                "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
                "rule_snapshot_digest": contract.rule_snapshot_digest,
                "target_extension": contract.target_extension,
            }),
            version=contract.candidate_language_version,
        )
        if anchor.validate():
            raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_ANCHOR_INVALID")
        proposal_batch = None
        if proposal_batch_digest is not None:
            proposal_batch = self.proposal_batch_store.get_by_digest(proposal_batch_digest)
            if proposal_batch is None:
                raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_MISSING")
        elif self.proposal_batch_store is not None:
            universe_digest = digest(object_refs)
            list_attempts = getattr(self.proposal_batch_store, "list_for_anchor", None)
            if callable(list_attempts):
                existing_batches = list_attempts(
                    anchor.anchor_digest,
                    scope_ref=identity_scope.scope_digest,
                    universe_digest=universe_digest,
                    limit=17,
                )
                if not isinstance(existing_batches, tuple) or len(existing_batches) > 16:
                    raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_ATTEMPT_LIMIT")
            else:
                existing = self.proposal_batch_store.get_for_anchor(
                    anchor.anchor_digest,
                    scope_ref=identity_scope.scope_digest,
                    universe_digest=universe_digest,
                )
                existing_batches = (existing,) if existing is not None else ()

            existing_compilations = []
            for existing_batch in existing_batches:
                if (
                    existing_batch.validate()
                    or existing_batch.anchor != anchor
                    or existing_batch.tenant_ref != tenant
                    or existing_batch.scope_ref != identity_scope.scope_digest
                    or existing_batch.universe_digest != universe_digest
                    or any(
                        card.proposal.generator_ref != contract.candidate_generator_ref
                        or card.proposal.generator_version != contract.candidate_generator_version
                        for card in existing_batch.cards
                    )
                ):
                    raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_BINDING_MISMATCH")
                existing_compilation = compile_predicate_cards(
                    anchor, existing_batch.cards,
                    schema=dict(contract.schema), constants=dict(contract.constants),
                    universe_refs=object_refs,
                )
                if (
                    existing_compilation.batch != existing_batch
                    or existing_compilation.validate()
                ):
                    raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_REPLAY_FAILED")
                existing_compilations.append((existing_batch, existing_compilation))

            complete_attempts = tuple(
                item for item in existing_compilations
                if item[1].generation.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
            )
            if complete_attempts:
                # A complete attempt is never displaced by a later partial attempt.
                proposal_batch = complete_attempts[0][0]
            else:
                if (
                    self.predicate_proposal_provider is not None
                    and len(existing_batches) >= 16
                ):
                    raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_ATTEMPT_LIMIT")
                best_partial = max(
                    existing_compilations,
                    key=lambda item: len(item[0].cards),
                    default=None,
                )
                proposal_batch = best_partial[0] if best_partial is not None else None
                if self.predicate_proposal_provider is not None:
                    proposals = self.predicate_proposal_provider.propose(
                        anchor,
                        schema=dict(contract.schema),
                        constants=dict(contract.constants),
                        universe_refs=object_refs,
                        rows=tuple(rows),
                        now=now,
                    )
                    if (
                        not isinstance(proposals, tuple)
                        or len(proposals) > 10000
                        or any(not isinstance(item, PredicateProposalV1) for item in proposals)
                    ):
                        raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_OUTPUT_INVALID")
                    cards = []
                    for proposal in proposals:
                        if (
                            proposal.generator_ref != contract.candidate_generator_ref
                            or proposal.generator_version != contract.candidate_generator_version
                        ):
                            raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_GENERATOR_CONTRACT_MISMATCH")
                        cards.append(formalize_predicate_proposal(
                            proposal, anchor, schema=dict(contract.schema),
                            constants=dict(contract.constants), universe_refs=object_refs,
                        ))
                    new_compilation = compile_predicate_cards(
                        anchor, tuple(cards), schema=dict(contract.schema),
                        constants=dict(contract.constants), universe_refs=object_refs,
                    )
                    if self.proposal_batch_store.put(new_compilation.batch, now=now) not in {True, False}:
                        raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_STORE_FAILED")
                    persisted_batch = self.proposal_batch_store.get_by_digest(
                        new_compilation.batch.batch_digest,
                    )
                    if persisted_batch != new_compilation.batch:
                        raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_READBACK_FAILED")
                    if (
                        new_compilation.generation.status
                            is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
                        or best_partial is None
                        or len(new_compilation.batch.cards) >= len(best_partial[0].cards)
                    ):
                        proposal_batch = persisted_batch
        if proposal_batch is not None:
            if (
                proposal_batch.validate()
                or proposal_batch.anchor != anchor
                or proposal_batch.tenant_ref != tenant
                or proposal_batch.scope_ref != identity_scope.scope_digest
                or proposal_batch.universe_digest != digest(object_refs)
                or any(
                    card.proposal.generator_ref != contract.candidate_generator_ref
                    or card.proposal.generator_version != contract.candidate_generator_version
                    for card in proposal_batch.cards
                )
            ):
                raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_BINDING_MISMATCH")
            compilation = compile_predicate_cards(
                anchor, proposal_batch.cards,
                schema=dict(contract.schema), constants=dict(contract.constants),
                universe_refs=object_refs,
            )
            if compilation.batch != proposal_batch or compilation.validate():
                raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_REPLAY_FAILED")
        batch_digest = proposal_batch.batch_digest if proposal_batch is not None else ""
        candidate_language_complete = (
            contract.candidate_language_complete
            and (
                proposal_batch is None
                or compilation.generation.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
            )
        )
        source_ref = "ps-source-snapshot:" + digest({
            "scope": identity_scope.scope_digest,
            "target": target_structure_ref,
            "identity_contract": contract.contract_ref,
            "source_evidence": evidence_snapshot.snapshot_digest,
            "predicate_batch_digest": batch_digest,
        })
        source = PSReductionSourceSnapshot(
            source_snapshot_ref=source_ref,
            tenant_ref=tenant,
            scope_digest=identity_scope.scope_digest,
            target_structure_ref=target_structure_ref,
            identity_contract_ref=contract.contract_ref,
            logic_layer_ref=contract.logic_layer_ref,
            precision_ref=contract.precision_ref,
            limiting_standard_ref=contract.limiting_standard_ref,
            application_range_ref=contract.application_range_ref,
            time_window_ref=contract.time_window_ref,
            rank_ref=contract.rank_ref,
            candidate_language_ref=contract.candidate_language_ref,
            candidate_language_version=contract.candidate_language_version,
            candidate_generator_ref=contract.candidate_generator_ref,
            candidate_generator_version=contract.candidate_generator_version,
            schema=contract.schema, constants=contract.constants,
            candidate_language_complete=candidate_language_complete,
            universe=object_refs, target_extension=contract.target_extension,
            rows=tuple(rows), evidence_refs=tuple(sorted(used_evidence_refs)),
            source_evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
            scope_evidence_snapshot_digest=scope.evidence_domain.snapshot_digest,
            rule_snapshot_ref=contract.rule_snapshot_ref,
            rule_version=contract.rule_version,
            rule_snapshot_digest=contract.rule_snapshot_digest,
            predicate_batch_digest=batch_digest,
        )
        if source.validate():
            raise ValueError("PS_SOURCE_SNAPSHOT_INVALID")
        return source

    def verify(
        self, source: PSReductionSourceSnapshot, scope: OpenDomainScopeSnapshot,
        evidence_snapshot: Any, *, target_structure_ref: str, now: datetime,
    ) -> bool:
        try:
            return self.resolve(
                scope, evidence_snapshot, target_structure_ref=target_structure_ref,
                now=now,
                proposal_batch_digest=source.predicate_batch_digest or None,
            ) == source
        except (TypeError, ValueError, KeyError, AttributeError):
            return False


def _canonical_value(value: Any) -> str:
    if isinstance(value, FourValue):
        return "four:" + value.name
    return _canonical(value)
