from dataclasses import replace
from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.ps_identity import (
    Ed25519PSIdentityReceiptSigner,
    Ed25519PSIdentityReceiptVerifier,
    PSIdentityRecord,
)
from lcse_nextgen.ps_identity_revocation import (
    Ed25519PSIdentityRevocationSnapshotSigner,
    Ed25519PSIdentityRevocationSnapshotVerifier,
)
from lcse_nextgen.ps_identity_sir_adapter import (
    PSIdentityPSTrustVerifier,
    build_ps_identity_trust_receipt,
)


NOW = datetime(2026, 12, 24, 8, 0, tzinfo=timezone.utc)
TENANT = "tenant:sir-adapter"
SCOPE = "open-domain-scope-sha256:" + "a" * 64
SCOPE_DIGEST = "a" * 64
EVIDENCE_REF = "evidence-snapshot-sha256:" + "b" * 64
EVIDENCE_DIGEST = "b" * 64


class RecordStore:
    def __init__(self, record):
        self.record = record
    def get(self, receipt_ref):
        return self.record if receipt_ref == self.record.receipt.receipt_ref else None


class RevocationProvider:
    def __init__(self, snapshot):
        self.snapshot = snapshot
    def get_current(self, *, tenant_ref, issuer_ref):
        if tenant_ref != self.snapshot.tenant_ref or issuer_ref != self.snapshot.issuer_ref:
            return None
        return self.snapshot


class EvidenceVerifier:
    def __init__(
        self, ref=EVIDENCE_REF, digest_value=EVIDENCE_DIGEST, tenant_ref=TENANT,
        identity_scope_ref=None, identity_scope_digest=None,
    ):
        self.ref = ref
        self.digest_value = digest_value
        self.tenant_ref = tenant_ref
        self.identity_scope_ref = identity_scope_ref
        self.identity_scope_digest = identity_scope_digest
    def verify_snapshot_ref(self, ref, digest_value, *, tenant_ref, now):
        sir_snapshot_match = ref == self.ref and digest_value == self.digest_value
        identity_scope_match = (
            self.identity_scope_ref is not None
            and self.identity_scope_digest is not None
            and ref == self.identity_scope_ref
            and digest_value == self.identity_scope_digest
        )
        return (
            tenant_ref == self.tenant_ref
            and (sir_snapshot_match or identity_scope_match)
            and now.tzinfo is not None
        )


def build_receipt(
    revoke_self=False, *, target_structure_ref="structure:account:1",
    identity_contract_ref="identity-contract:sir-adapter:1",
    scope_id="scope:sir-adapter", scope_digest=SCOPE_DIGEST,
    semantic_version="lcse-semantic/1.0.0",
    tenant_ref=TENANT,
    evidence_snapshot_digest=EVIDENCE_DIGEST,
    now=None,
):
    instant = now or NOW
    identity_private = Ed25519PrivateKey.generate()
    identity_signer = Ed25519PSIdentityReceiptSigner(
        identity_private, "ed25519:sir-adapter-identity",
        issuer_ref="issuer:sir-adapter-identity",
        checker_ref="checker:sir-adapter",
    )
    certificate_payload = {"certificate": "p-id-identity"}
    certificate_digest = digest(certificate_payload)
    receipt = identity_signer.sign({
        "tenant_ref": tenant_ref,
        "target_structure_ref": target_structure_ref,
        "identity_contract_ref": identity_contract_ref,
        "scope_id": scope_id,
        "scope_digest": scope_digest,
        "anchor_ref": "open-domain-scope-sha256:" + scope_digest,
        "semantic_version": semantic_version,
        "logic_layer_ref": "logic-layer:core",
        "precision_ref": "precision:exact",
        "limiting_standard_ref": "standard:account/1",
        "application_range_ref": "range:account/current",
        "time_window_ref": "time-window:current",
        "rank_ref": "rank:instance",
        "candidate_language_ref": "candidate-language:ps/1",
        "candidate_language_version": "1.0.0",
        "candidate_language_digest": "c" * 64,
        "candidate_language_complete": "true",
        "generation_manifest_digest": "d" * 64,
        "projection_digest": "e" * 64,
        "source_evidence_snapshot_digest": "f" * 64,
        "scope_evidence_snapshot_digest": evidence_snapshot_digest,
        "rule_snapshot_ref": "rule-snapshot:sir-adapter",
        "rule_version": "1.0.0",
        "rule_snapshot_digest": "1" * 64,
        "certificate_ref": "ps-certificate-sha256:" + certificate_digest,
        "certificate_digest": certificate_digest,
        "checker_version": "1.0.0",
        "issued_at": (instant - timedelta(minutes=1)).isoformat(),
        "expires_at": (instant + timedelta(minutes=4)).isoformat(),
    })
    record = PSIdentityRecord(
        tenant_ref=tenant_ref,
        receipt=receipt,
        certificate_payload=certificate_payload,
        projection_digest=receipt.projection_digest,
        created_at=instant.isoformat(),
    )
    revocation_private = Ed25519PrivateKey.generate()
    revocation_signer = Ed25519PSIdentityRevocationSnapshotSigner(
        revocation_private, "ed25519:sir-adapter-revocation",
        issuer_ref="issuer:sir-adapter-revocation",
    )
    snapshot = revocation_signer.sign(
        tenant_ref=tenant_ref,
        sequence=1,
        issued_at=(instant - timedelta(minutes=1)).isoformat(),
        expires_at=(instant + timedelta(minutes=4)).isoformat(),
        revoked_receipt_refs=(receipt.receipt_ref,) if revoke_self else (),
    )
    receipt_verifier = Ed25519PSIdentityReceiptVerifier(
        identity_private.public_key(), receipt.verifier_id,
        issuer_ref=receipt.issuer_ref, checker_ref=receipt.checker_ref,
    )
    revocation_verifier = Ed25519PSIdentityRevocationSnapshotVerifier(
        revocation_private.public_key(), snapshot.verifier_id,
        issuer_ref=snapshot.issuer_ref,
        max_age=timedelta(minutes=5),
        max_ttl=timedelta(minutes=10),
        minimum_sequence=1,
    )
    return record, receipt_verifier, snapshot, revocation_verifier


def make_verifier(
    record, receipt_verifier, snapshot, revocation_verifier,
    *, evidence_snapshot_verifier=None,
):
    return PSIdentityPSTrustVerifier(
        RecordStore(record),
        receipt_verifier,
        RevocationProvider(snapshot),
        revocation_verifier,
        evidence_snapshot_verifier or EvidenceVerifier(),
        expected_scope_digest=record.receipt.scope_digest,
        verifier_id=record.receipt.verifier_id,
    )


def test_ed25519_identity_receipt_is_preserved_and_revocation_checked_for_sir():
    record, receipt_verifier, snapshot, revocation_verifier = build_receipt()
    trust_receipt = build_ps_identity_trust_receipt(
        record.receipt, evidence_snapshot_ref=EVIDENCE_REF,
    )
    verifier = make_verifier(record, receipt_verifier, snapshot, revocation_verifier)
    assert trust_receipt.identity_receipt_ref == record.receipt.receipt_ref
    assert trust_receipt.identity_receipt_digest == digest(
        __import__("dataclasses").asdict(record.receipt)
    )
    assert verifier.verify(
        trust_receipt,
        target_structure_ref=record.receipt.target_structure_ref,
        identity_contract_ref=record.receipt.identity_contract_ref,
        scope_id=record.receipt.scope_id,
        semantic_version=record.receipt.semantic_version,
        evidence_snapshot_ref=EVIDENCE_REF,
        evidence_snapshot_digest=record.receipt.scope_evidence_snapshot_digest,
        now=NOW,
    )


def test_sir_identity_trust_adapter_rejects_receipt_scope_evidence_and_signature_drift():
    record, receipt_verifier, snapshot, revocation_verifier = build_receipt()
    trust_receipt = build_ps_identity_trust_receipt(
        record.receipt, evidence_snapshot_ref=EVIDENCE_REF,
    )
    verifier = make_verifier(record, receipt_verifier, snapshot, revocation_verifier)
    common = dict(
        target_structure_ref=record.receipt.target_structure_ref,
        identity_contract_ref=record.receipt.identity_contract_ref,
        scope_id=record.receipt.scope_id,
        semantic_version=record.receipt.semantic_version,
        evidence_snapshot_ref=EVIDENCE_REF,
        evidence_snapshot_digest=EVIDENCE_DIGEST,
        now=NOW,
    )
    assert not verifier.verify(replace(trust_receipt, identity_scope_digest="0" * 64), **common)
    assert not verifier.verify(replace(trust_receipt, signature="0" * len(trust_receipt.signature)), **common)
    assert not verifier.verify(trust_receipt, **{**common, "evidence_snapshot_digest": "0" * 64})


def test_sir_identity_trust_adapter_rejects_revoked_receipt():
    record, receipt_verifier, revoked_snapshot, revocation_verifier = build_receipt(
        revoke_self=True,
    )
    # The provider returns a validly signed snapshot whose revocation list
    # contains the exact receipt being presented.
    verifier = make_verifier(
        record, receipt_verifier, revoked_snapshot, revocation_verifier,
    )
    trust_receipt = build_ps_identity_trust_receipt(
        record.receipt, evidence_snapshot_ref=EVIDENCE_REF,
    )
    assert not verifier.verify(
        trust_receipt,
        target_structure_ref=record.receipt.target_structure_ref,
        identity_contract_ref=record.receipt.identity_contract_ref,
        scope_id=record.receipt.scope_id,
        semantic_version=record.receipt.semantic_version,
        evidence_snapshot_ref=EVIDENCE_REF,
        evidence_snapshot_digest=EVIDENCE_DIGEST,
        now=NOW,
    )
