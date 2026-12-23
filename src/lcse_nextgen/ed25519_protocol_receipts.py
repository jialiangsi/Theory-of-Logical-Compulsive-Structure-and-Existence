"""Ed25519 authorization, execution, compensation and readback receipts.

Signing keys may be KMS/HSM adapters exposing sign(bytes). Verifier objects
implement the existing RuleProtocol receipt protocols and are fail-closed.
"""
from __future__ import annotations

import base64
from dataclasses import asdict
from datetime import datetime, timezone
import json
import re
from typing import Any

from .protocol import (
    AuthorizationReceipt, CompensationReceipt, ExecutionReceipt,
    ProtocolLifecycle, ProtocolState, ReadbackReceipt,
)


def _payload(receipt: Any) -> bytes:
    body = asdict(receipt)
    body.pop("signature", None)
    if not body.get("provider_ref") and not body.get("observation_evidence_snapshot_digest"):
        body.pop("provider_ref", None)
        body.pop("observation_evidence_snapshot_digest", None)
    return json.dumps(
        body, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def _aware(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("PROTOCOL_RECEIPT_TIMESTAMP_INVALID")
    return parsed.astimezone(timezone.utc)


def _valid_hash(value: Any) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


class Ed25519ProtocolReceiptSigner:
    """Issue the four RuleProtocol receipt types using one externally managed key."""

    def __init__(self, signing_key: Any, verifier_id: str):
        if not callable(getattr(signing_key, "sign", None)):
            raise ValueError("PROTOCOL_ED25519_SIGNER_INVALID")
        if not isinstance(verifier_id, str) or not verifier_id.startswith("ed25519:"):
            raise ValueError("PROTOCOL_ED25519_VERIFIER_ID_INVALID")
        self.signing_key = signing_key
        self.verifier_id = verifier_id

    def _seal(self, receipt):
        try:
            signature = self.signing_key.sign(_payload(receipt))
        except Exception:
            raise RuntimeError("PROTOCOL_RECEIPT_SIGNING_FAILED") from None
        if not isinstance(signature, bytes) or len(signature) != 64:
            raise RuntimeError("PROTOCOL_RECEIPT_SIGNATURE_INVALID")
        encoded = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
        return type(receipt)(**{**asdict(receipt), "signature": encoded})

    def sign_authorization(
        self, record: ProtocolLifecycle, *, actor_ref: str, decision: str,
        capability_refs: tuple[str, ...], issued_at: str, expires_at: str,
        receipt_id: str,
    ) -> AuthorizationReceipt:
        if (
            not isinstance(record, ProtocolLifecycle)
            or decision not in {"ALLOW", "DENY"}
            or not all(isinstance(x, str) and x.strip() for x in
                       (actor_ref, issued_at, expires_at, receipt_id))
            or not isinstance(capability_refs, tuple)
            or any(not isinstance(x, str) or not x.strip() for x in capability_refs)
            or len(capability_refs) != len(set(capability_refs))
        ):
            raise ValueError("AUTHORIZATION_RECEIPT_FIELDS_INVALID")
        issued, expiry = _aware(issued_at), _aware(expires_at)
        protocol_expiry = _aware(record.expires_at)
        if expiry <= issued or expiry > protocol_expiry:
            raise ValueError("AUTHORIZATION_RECEIPT_TIME_WINDOW_INVALID")
        return self._seal(AuthorizationReceipt(
            receipt_id, record.protocol_id, record.request_hash, record.sir_hash,
            record.idempotency_key, actor_ref, decision, capability_refs,
            issued_at, expires_at, self.verifier_id, "",
        ))

    def sign_execution(
        self, record: ProtocolLifecycle, *, execution_ref: str, provider_ref: str,
        provider_request_id: str, outcome: str, started_at: str,
        completed_at: str = "", reconciliation_ref: str = "", receipt_id: str,
    ) -> ExecutionReceipt:
        if (
            not isinstance(record, ProtocolLifecycle)
            or not all(isinstance(x, str) and x.strip() for x in
                       (execution_ref, provider_ref, provider_request_id, started_at, receipt_id))
            or not isinstance(completed_at, str) or not isinstance(reconciliation_ref, str)
            or outcome not in {"STARTED", "SUCCESS", "FAILED", "UNKNOWN"}
        ):
            raise ValueError("EXECUTION_RECEIPT_FIELDS_INVALID")
        _aware(started_at)
        if outcome == "STARTED":
            if completed_at:
                raise ValueError("EXECUTION_RECEIPT_TIME_WINDOW_INVALID")
        else:
            if not completed_at or _aware(completed_at) < _aware(started_at):
                raise ValueError("EXECUTION_RECEIPT_TIME_WINDOW_INVALID")
        return self._seal(ExecutionReceipt(
            receipt_id, record.protocol_id, record.request_hash, record.sir_hash,
            record.idempotency_key, execution_ref, provider_ref, provider_request_id,
            outcome, started_at, completed_at, reconciliation_ref, self.verifier_id, "",
        ))

    def sign_compensation(
        self, record: ProtocolLifecycle, *, compensation_ref: str, provider_ref: str,
        provider_request_id: str, outcome: str, completed_at: str, receipt_id: str,
    ) -> CompensationReceipt:
        if (
            not isinstance(record, ProtocolLifecycle)
            or not all(isinstance(x, str) and x.strip() for x in
                       (compensation_ref, provider_ref, provider_request_id, completed_at, receipt_id))
            or outcome not in {"SUCCESS", "FAILED"}
        ):
            raise ValueError("COMPENSATION_RECEIPT_FIELDS_INVALID")
        _aware(completed_at)
        return self._seal(CompensationReceipt(
            receipt_id, record.protocol_id, record.request_hash, record.sir_hash,
            record.execution_ref, compensation_ref, provider_ref, provider_request_id,
            outcome, completed_at, self.verifier_id, "",
        ))

    def sign_readback(
        self, record: ProtocolLifecycle, *, readback_contract_ref: str,
        target_structure_ref: str, observed_version: int, observed_state_hash: str,
        outcome: str, observed_at: str, receipt_id: str, provider_ref: str = "",
        observation_evidence_snapshot_digest: str = "",
    ) -> ReadbackReceipt:
        if (
            not isinstance(record, ProtocolLifecycle)
            or not all(isinstance(x, str) and x.strip() for x in
                       (readback_contract_ref, target_structure_ref, observed_state_hash, observed_at, receipt_id))
            or type(observed_version) is not int or observed_version < 1
            or not _valid_hash(observed_state_hash)
            or outcome not in {"MATCH", "MISMATCH"}
            or not isinstance(provider_ref, str)
            or not isinstance(observation_evidence_snapshot_digest, str)
            or bool(provider_ref) != bool(observation_evidence_snapshot_digest)
            or (observation_evidence_snapshot_digest and not _valid_hash(observation_evidence_snapshot_digest))
        ):
            raise ValueError("READBACK_RECEIPT_FIELDS_INVALID")
        matching = [item for item in record.readback_contracts if item[0] == readback_contract_ref]
        if len(matching) == 1 and len(matching[0]) in {6, 7, 8}:
            if provider_ref != matching[0][5] or not observation_evidence_snapshot_digest:
                raise ValueError("READBACK_RECEIPT_PROVIDER_OR_EVIDENCE_BINDING_REQUIRED")
        elif provider_ref or observation_evidence_snapshot_digest:
            raise ValueError("READBACK_RECEIPT_TYPED_BINDING_UNEXPECTED")
        _aware(observed_at)
        return self._seal(ReadbackReceipt(
            receipt_id, record.protocol_id, record.request_hash, record.sir_hash,
            record.execution_ref, readback_contract_ref, target_structure_ref,
            observed_version, observed_state_hash, outcome, observed_at,
            self.verifier_id, "", provider_ref, observation_evidence_snapshot_digest,
        ))


class _Ed25519Verifier:
    def __init__(self, verification_key: Any, verifier_id: str):
        if not callable(getattr(verification_key, "verify", None)):
            raise ValueError("PROTOCOL_ED25519_VERIFIER_INVALID")
        if not isinstance(verifier_id, str) or not verifier_id.startswith("ed25519:"):
            raise ValueError("PROTOCOL_ED25519_VERIFIER_ID_INVALID")
        self.verification_key = verification_key
        self.verifier_id = verifier_id

    def _verify_signature(self, receipt: Any) -> bool:
        if (
            getattr(receipt, "verifier_id", None) != self.verifier_id
            or not re.fullmatch(r"[A-Za-z0-9_-]{86}", getattr(receipt, "signature", "") or "")
        ):
            return False
        try:
            signature = base64.urlsafe_b64decode(receipt.signature + "==")
            self.verification_key.verify(signature, _payload(receipt))
            return True
        except Exception:
            return False


class Ed25519AuthorizationVerifier(_Ed25519Verifier):
    def verify(self, receipt: AuthorizationReceipt, record: ProtocolLifecycle, *, now: datetime) -> bool:
        if (
            not isinstance(receipt, AuthorizationReceipt)
            or not isinstance(record, ProtocolLifecycle)
            or not isinstance(now, datetime) or now.tzinfo is None
            or receipt.decision not in {"ALLOW", "DENY"}
            or (receipt.protocol_id, receipt.request_hash, receipt.sir_hash, receipt.idempotency_key) !=
               (record.protocol_id, record.request_hash, record.sir_hash, record.idempotency_key)
            or not all(isinstance(x, str) and x.strip() for x in
                       (receipt.receipt_id, receipt.actor_ref))
            or not isinstance(receipt.capability_refs, tuple)
            or any(not isinstance(x, str) or not x.strip() for x in receipt.capability_refs)
            or len(receipt.capability_refs) != len(set(receipt.capability_refs))
        ):
            return False
        try:
            issued, expiry = _aware(receipt.issued_at), _aware(receipt.expires_at)
            protocol_expiry = _aware(record.expires_at)
            current = now.astimezone(timezone.utc)
            if issued > current or expiry <= current or expiry <= issued or expiry > protocol_expiry:
                return False
            return self._verify_signature(receipt)
        except Exception:
            return False


class Ed25519ExecutionVerifier(_Ed25519Verifier):
    def __init__(self, verification_key: Any, verifier_id: str, *, provider_ref: str):
        super().__init__(verification_key, verifier_id)
        if not isinstance(provider_ref, str) or not provider_ref.strip():
            raise ValueError("PROTOCOL_EXECUTION_PROVIDER_REF_REQUIRED")
        self.provider_ref = provider_ref

    def verify(
        self, receipt: ExecutionReceipt, record: ProtocolLifecycle, *,
        expected_execution_ref: str, now: datetime,
    ) -> bool:
        if (
            not isinstance(receipt, ExecutionReceipt)
            or not isinstance(record, ProtocolLifecycle)
            or not isinstance(now, datetime) or now.tzinfo is None
            or receipt.outcome not in {"STARTED", "SUCCESS", "FAILED", "UNKNOWN"}
            or (receipt.protocol_id, receipt.request_hash, receipt.sir_hash,
                receipt.idempotency_key, receipt.execution_ref) !=
               (record.protocol_id, record.request_hash, record.sir_hash,
                record.idempotency_key, expected_execution_ref)
            or receipt.provider_ref != self.provider_ref
            or not all(isinstance(x, str) and x.strip() for x in
                       (receipt.receipt_id, receipt.provider_ref, receipt.provider_request_id))
        ):
            return False
        if record.state is ProtocolState.RECONCILIATION_PENDING:
            if not receipt.reconciliation_ref or receipt.reconciliation_ref != record.reconciliation_ref:
                return False
        elif receipt.reconciliation_ref:
            return False
        try:
            started = _aware(receipt.started_at)
            current = now.astimezone(timezone.utc)
            if started > current:
                return False
            if receipt.outcome == "STARTED":
                if receipt.completed_at:
                    return False
            else:
                if not receipt.completed_at:
                    return False
                completed = _aware(receipt.completed_at)
                if completed < started or completed > current:
                    return False
            return self._verify_signature(receipt)
        except Exception:
            return False


class Ed25519CompensationVerifier(_Ed25519Verifier):
    def __init__(self, verification_key: Any, verifier_id: str, *, provider_ref: str):
        super().__init__(verification_key, verifier_id)
        if not isinstance(provider_ref, str) or not provider_ref.strip():
            raise ValueError("PROTOCOL_COMPENSATION_PROVIDER_REF_REQUIRED")
        self.provider_ref = provider_ref

    def verify(self, receipt: CompensationReceipt, record: ProtocolLifecycle, *, now: datetime) -> bool:
        if (
            not isinstance(receipt, CompensationReceipt)
            or not isinstance(record, ProtocolLifecycle)
            or not isinstance(now, datetime) or now.tzinfo is None
            or receipt.outcome not in {"SUCCESS", "FAILED"}
            or (receipt.protocol_id, receipt.request_hash, receipt.sir_hash, receipt.execution_ref) !=
               (record.protocol_id, record.request_hash, record.sir_hash, record.execution_ref)
            or receipt.provider_ref != self.provider_ref
            or not all(isinstance(x, str) and x.strip() for x in
                       (receipt.receipt_id, receipt.compensation_ref,
                        receipt.provider_ref, receipt.provider_request_id))
        ):
            return False
        try:
            if _aware(receipt.completed_at) > now.astimezone(timezone.utc):
                return False
            return self._verify_signature(receipt)
        except Exception:
            return False


class Ed25519ReadbackVerifier(_Ed25519Verifier):
    def __init__(self, verification_key: Any, verifier_id: str, *, evidence_resolver: Any = None):
        super().__init__(verification_key, verifier_id)
        if evidence_resolver is not None and not callable(getattr(evidence_resolver, "verify", None)):
            raise ValueError("READBACK_EVIDENCE_RESOLVER_INVALID")
        self.evidence_resolver = evidence_resolver

    def verify(self, receipt: ReadbackReceipt, record: ProtocolLifecycle, *, now: datetime) -> bool:
        if (
            not isinstance(receipt, ReadbackReceipt)
            or not isinstance(record, ProtocolLifecycle)
            or not isinstance(now, datetime) or now.tzinfo is None
            or receipt.outcome not in {"MATCH", "MISMATCH"}
            or (receipt.protocol_id, receipt.request_hash, receipt.sir_hash, receipt.execution_ref) !=
               (record.protocol_id, record.request_hash, record.sir_hash, record.execution_ref)
            or not all(isinstance(x, str) and x.strip() for x in
                       (receipt.receipt_id, receipt.readback_contract_ref,
                        receipt.target_structure_ref))
            or type(receipt.observed_version) is not int or receipt.observed_version < 1
            or not _valid_hash(receipt.observed_state_hash)
        ):
            return False
        if record.target_structure_ref and receipt.target_structure_ref != record.target_structure_ref:
            return False
        matched_contract = None
        if record.readback_contracts:
            matching = [item for item in record.readback_contracts if item[0] == receipt.readback_contract_ref]
            if len(matching) != 1:
                return False
            contract = matching[0]
            matched_contract = contract
            if receipt.target_structure_ref != contract[1] or receipt.observed_version != contract[2]:
                return False
            if len(contract) in {6, 7, 8}:
                if (
                    receipt.provider_ref != contract[5]
                    or not _valid_hash(receipt.observation_evidence_snapshot_digest)
                ):
                    return False
            elif receipt.provider_ref or receipt.observation_evidence_snapshot_digest:
                return False
        elif receipt.provider_ref or receipt.observation_evidence_snapshot_digest:
            return False
        try:
            if _aware(receipt.observed_at) > now.astimezone(timezone.utc):
                return False
            if not self._verify_signature(receipt):
                return False
            if matched_contract is not None and len(matched_contract) == 8:
                resolver = self.evidence_resolver
                if resolver is None:
                    return False
                return bool(resolver.verify(receipt, matched_contract, now=now))
            return True
        except Exception:
            return False
