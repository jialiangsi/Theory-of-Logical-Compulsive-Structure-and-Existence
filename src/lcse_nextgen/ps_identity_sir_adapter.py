"""Bridge Ed25519 P_id identity receipts into the SIR/RuleProtocol trust port.

The adapter preserves the full PSIdentityReceiptV2 digest in the projected
PSTrustReceipt view. It re-loads the authoritative identity record and checks
the current signed revocation snapshot and evidence-snapshot reference before
allowing SIR/0.2 protocol compilation.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Protocol

from .eag_ps import digest
from .ps_identity import (
    PSIdentityReceiptV2, PSIdentityReceiptVerifier, PSIdentityRecordStore,
)
from .ps_identity_revocation import (
    PSIdentityRevocationSnapshotV1, PSIdentityRevocationSnapshotVerifier,
)
from .ps_trust import PSTrustReceipt


@dataclass(frozen=True)
class PSIdentityPSTrustReceipt(PSTrustReceipt):
    """Typed legacy-port view retaining a digest of the complete Ed25519 receipt."""

    identity_receipt_ref: str
    identity_receipt_digest: str
    identity_scope_digest: str
    identity_tenant_ref: str
    identity_rule_snapshot_digest: str


class PSIdentityRevocationSnapshotProvider(Protocol):
    def get_current(
        self, *, tenant_ref: str, issuer_ref: str,
    ) -> PSIdentityRevocationSnapshotV1 | None: ...


class EvidenceSnapshotBindingVerifier(Protocol):
    def verify_snapshot_ref(
        self, evidence_snapshot_ref: str, evidence_snapshot_digest: str,
        *, tenant_ref: str, now: datetime,
    ) -> bool: ...


def build_ps_identity_trust_receipt(
    receipt: PSIdentityReceiptV2, *, evidence_snapshot_ref: str,
) -> PSIdentityPSTrustReceipt:
    if not isinstance(receipt, PSIdentityReceiptV2) or receipt.validate():
        raise ValueError("SIR_P_ID_IDENTITY_RECEIPT_INVALID")
    if not isinstance(evidence_snapshot_ref, str) or not evidence_snapshot_ref.strip():
        raise ValueError("SIR_P_ID_EVIDENCE_SNAPSHOT_REFERENCE_REQUIRED")
    return PSIdentityPSTrustReceipt(
        receipt_id=receipt.receipt_ref,
        certificate_ref=receipt.certificate_ref,
        certificate_digest=receipt.certificate_digest,
        target_structure_ref=receipt.target_structure_ref,
        identity_contract_ref=receipt.identity_contract_ref,
        scope_id=receipt.scope_id,
        semantic_version=receipt.semantic_version,
        evidence_snapshot_ref=evidence_snapshot_ref,
        evidence_snapshot_digest=receipt.scope_evidence_snapshot_digest,
        checker_ref=receipt.checker_ref,
        issuer_ref=receipt.issuer_ref,
        issued_at=receipt.issued_at,
        expires_at=receipt.expires_at,
        verifier_id=receipt.verifier_id,
        signature=receipt.signature,
        identity_receipt_ref=receipt.receipt_ref,
        identity_receipt_digest=digest(asdict(receipt)),
        identity_scope_digest=receipt.scope_digest,
        identity_tenant_ref=receipt.tenant_ref,
        identity_rule_snapshot_digest=receipt.rule_snapshot_digest,
    )


class PSIdentityPSTrustVerifier:
    """Verify a SIR trust view against the full Ed25519 record and revocation state."""

    def __init__(
        self,
        record_store: PSIdentityRecordStore,
        identity_receipt_verifier: PSIdentityReceiptVerifier,
        revocation_snapshot_provider: PSIdentityRevocationSnapshotProvider,
        revocation_snapshot_verifier: PSIdentityRevocationSnapshotVerifier,
        evidence_snapshot_verifier: EvidenceSnapshotBindingVerifier,
        *,
        expected_scope_digest: str,
        verifier_id: str,
    ):
        if not callable(getattr(record_store, "get", None)):
            raise ValueError("SIR_P_ID_RECORD_STORE_INVALID")
        if not callable(getattr(identity_receipt_verifier, "verify", None)):
            raise ValueError("SIR_P_ID_RECEIPT_VERIFIER_INVALID")
        if not callable(getattr(revocation_snapshot_provider, "get_current", None)):
            raise ValueError("SIR_P_ID_REVOCATION_PROVIDER_INVALID")
        if not callable(getattr(revocation_snapshot_verifier, "verify", None)):
            raise ValueError("SIR_P_ID_REVOCATION_VERIFIER_INVALID")
        if not callable(getattr(evidence_snapshot_verifier, "verify_snapshot_ref", None)):
            raise ValueError("SIR_P_ID_EVIDENCE_SNAPSHOT_VERIFIER_INVALID")
        if (
            not isinstance(expected_scope_digest, str)
            or len(expected_scope_digest) != 64
            or any(char not in "0123456789abcdef" for char in expected_scope_digest)
        ):
            raise ValueError("SIR_P_ID_EXPECTED_SCOPE_DIGEST_INVALID")
        if not isinstance(verifier_id, str) or not verifier_id.strip():
            raise ValueError("SIR_P_ID_VERIFIER_ID_INVALID")
        self.record_store = record_store
        self.identity_receipt_verifier = identity_receipt_verifier
        self.revocation_snapshot_provider = revocation_snapshot_provider
        self.revocation_snapshot_verifier = revocation_snapshot_verifier
        self.evidence_snapshot_verifier = evidence_snapshot_verifier
        self.expected_scope_digest = expected_scope_digest
        self.verifier_id = verifier_id

    def verify(
        self,
        receipt: PSTrustReceipt,
        *,
        target_structure_ref: str,
        identity_contract_ref: str,
        scope_id: str,
        semantic_version: str,
        evidence_snapshot_ref: str,
        evidence_snapshot_digest: str,
        now: datetime,
    ) -> bool:
        if (
            not isinstance(receipt, PSIdentityPSTrustReceipt)
            or not isinstance(now, datetime) or now.tzinfo is None
            or receipt.verifier_id != self.verifier_id
            or receipt.identity_scope_digest != self.expected_scope_digest
            or receipt.target_structure_ref != target_structure_ref
            or receipt.identity_contract_ref != identity_contract_ref
            or receipt.scope_id != scope_id
            or receipt.semantic_version != semantic_version
            or receipt.evidence_snapshot_ref != evidence_snapshot_ref
            or receipt.evidence_snapshot_digest != evidence_snapshot_digest
            or receipt.identity_receipt_ref != receipt.receipt_id
        ):
            return False
        try:
            record = self.record_store.get(receipt.identity_receipt_ref)
            if record is None or record.validate():
                return False
            identity_receipt = record.receipt
            if (
                identity_receipt.receipt_ref != receipt.identity_receipt_ref
                or digest(asdict(identity_receipt)) != receipt.identity_receipt_digest
                or identity_receipt.scope_digest != self.expected_scope_digest
                or identity_receipt.tenant_ref != receipt.identity_tenant_ref
                or identity_receipt.rule_snapshot_digest != receipt.identity_rule_snapshot_digest
                or identity_receipt.target_structure_ref != target_structure_ref
                or identity_receipt.identity_contract_ref != identity_contract_ref
                or identity_receipt.scope_id != scope_id
                or identity_receipt.semantic_version != semantic_version
                or identity_receipt.scope_evidence_snapshot_digest != evidence_snapshot_digest
                or identity_receipt.certificate_ref != receipt.certificate_ref
                or identity_receipt.certificate_digest != receipt.certificate_digest
                or identity_receipt.checker_ref != receipt.checker_ref
                or identity_receipt.issuer_ref != receipt.issuer_ref
                or identity_receipt.issued_at != receipt.issued_at
                or identity_receipt.expires_at != receipt.expires_at
                or identity_receipt.verifier_id != receipt.verifier_id
                or identity_receipt.signature != receipt.signature
            ):
                return False
            expected = {
                "tenant_ref": identity_receipt.tenant_ref,
                "target_structure_ref": target_structure_ref,
                "identity_contract_ref": identity_contract_ref,
                "scope_id": scope_id,
                "scope_digest": self.expected_scope_digest,
                "semantic_version": semantic_version,
                "scope_evidence_snapshot_digest": evidence_snapshot_digest,
                "certificate_ref": receipt.certificate_ref,
                "certificate_digest": receipt.certificate_digest,
                "checker_ref": receipt.checker_ref,
                "rule_snapshot_digest": receipt.identity_rule_snapshot_digest,
            }
            if not self.identity_receipt_verifier.verify(
                identity_receipt, expected, now=now,
            ):
                return False
            if not self.evidence_snapshot_verifier.verify_snapshot_ref(
                evidence_snapshot_ref, evidence_snapshot_digest,
                tenant_ref=identity_receipt.tenant_ref, now=now,
            ):
                return False
            revocation_issuer_ref = getattr(
                self.revocation_snapshot_verifier, "issuer_ref", "",
            )
            if not isinstance(revocation_issuer_ref, str) or not revocation_issuer_ref:
                return False
            revocation = self.revocation_snapshot_provider.get_current(
                tenant_ref=identity_receipt.tenant_ref,
                issuer_ref=revocation_issuer_ref,
            )
            if (
                not isinstance(revocation, PSIdentityRevocationSnapshotV1)
                or not self.revocation_snapshot_verifier.verify(
                    revocation, tenant_ref=identity_receipt.tenant_ref, now=now,
                )
                or identity_receipt.receipt_ref in revocation.revoked_receipt_refs
            ):
                return False
            return True
        except Exception:
            return False
