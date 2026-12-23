from dataclasses import replace
from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen.ed25519_protocol_receipts import (
    Ed25519AuthorizationVerifier, Ed25519CompensationVerifier,
    Ed25519ExecutionVerifier, Ed25519ProtocolReceiptSigner,
    Ed25519ReadbackVerifier,
)
from lcse_nextgen.protocol import ProtocolLifecycle, ProtocolState, transition_protocol


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
VERIFIER_ID = "ed25519:protocol-receipts:key-2026-01"


def start_record():
    return ProtocolLifecycle(
        "protocol:ed25519:001",
        request_hash="a" * 64,
        sir_hash="b" * 64,
        idempotency_key="idem:protocol:001",
        nonce="n" * 24,
        issued_at=NOW.isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
        target_structure_ref="structure:target:001",
        readback_contracts=((
            "readback:contract:001", "structure:target:001", 3,
            "identity:target:v1", "scope:tenant:alpha",
        ),),
    )


def dependencies():
    private = Ed25519PrivateKey.generate()
    signer = Ed25519ProtocolReceiptSigner(private, VERIFIER_ID)
    return (
        signer,
        Ed25519AuthorizationVerifier(private.public_key(), VERIFIER_ID),
        Ed25519ExecutionVerifier(
            private.public_key(), VERIFIER_ID, provider_ref="provider:target",
        ),
        Ed25519CompensationVerifier(
            private.public_key(), VERIFIER_ID, provider_ref="provider:target",
        ),
        Ed25519ReadbackVerifier(private.public_key(), VERIFIER_ID),
    )


def to_execution_pending(record, signer, auth_verifier, execution_verifier):
    record = transition_protocol(record, ProtocolState.VALIDATING, now=NOW)
    record = transition_protocol(
        record, ProtocolState.VALIDATED, now=NOW, validation_ref="validation:001",
    )
    record = transition_protocol(record, ProtocolState.AUTH_PENDING, now=NOW)
    auth = signer.sign_authorization(
        record, actor_ref="actor:operator", decision="ALLOW",
        capability_refs=("capability:execute:target",),
        issued_at=NOW.isoformat(),
        expires_at=(NOW + timedelta(minutes=5)).isoformat(),
        receipt_id="authorization:001",
    )
    record = transition_protocol(
        record, ProtocolState.AUTHORIZED, now=NOW,
        authorization_receipt=auth, authorization_verifier=auth_verifier,
    )
    record = transition_protocol(record, ProtocolState.EXECUTION_PENDING, now=NOW)
    started = signer.sign_execution(
        record, execution_ref="execution:001", provider_ref="provider:target",
        provider_request_id="provider-request:001", outcome="STARTED",
        started_at=NOW.isoformat(), receipt_id="execution-start:001",
    )
    record = transition_protocol(
        record, ProtocolState.EXECUTING, now=NOW,
        execution_receipt=started, execution_verifier=execution_verifier,
    )
    return record


def test_ed25519_receipts_drive_authorized_execution_and_verified_readback():
    signer, auth_verifier, execution_verifier, _, readback_verifier = dependencies()
    record = to_execution_pending(
        start_record(), signer, auth_verifier, execution_verifier,
    )
    success = signer.sign_execution(
        record, execution_ref="execution:001", provider_ref="provider:target",
        provider_request_id="provider-request:001", outcome="SUCCESS",
        started_at=NOW.isoformat(),
        completed_at=(NOW + timedelta(seconds=1)).isoformat(),
        receipt_id="execution-success:001",
    )
    record = transition_protocol(
        record, ProtocolState.EXECUTED_UNVERIFIED,
        now=NOW + timedelta(seconds=2),
        execution_receipt=success, execution_verifier=execution_verifier,
    )
    record = transition_protocol(
        record, ProtocolState.READBACK_PENDING, now=NOW + timedelta(seconds=2),
    )
    readback = signer.sign_readback(
        record, readback_contract_ref="readback:contract:001",
        target_structure_ref="structure:target:001", observed_version=3,
        observed_state_hash="c" * 64, outcome="MATCH",
        observed_at=(NOW + timedelta(seconds=3)).isoformat(),
        receipt_id="readback:001",
    )
    record = transition_protocol(
        record, ProtocolState.VERIFIED_COMMITTED,
        now=NOW + timedelta(seconds=4),
        readback_receipt=readback, readback_verifier=readback_verifier,
    )
    assert record.state is ProtocolState.VERIFIED_COMMITTED
    assert record.authorization_receipt_digest
    assert record.execution_receipt_digest
    assert record.readback_receipt_digest


def test_ed25519_readback_mismatch_requires_compensation_receipt():
    signer, auth_verifier, execution_verifier, compensation_verifier, readback_verifier = dependencies()
    record = to_execution_pending(
        start_record(), signer, auth_verifier, execution_verifier,
    )
    success = signer.sign_execution(
        record, execution_ref="execution:001", provider_ref="provider:target",
        provider_request_id="provider-request:002", outcome="SUCCESS",
        started_at=NOW.isoformat(),
        completed_at=(NOW + timedelta(seconds=1)).isoformat(),
        receipt_id="execution-success:002",
    )
    record = transition_protocol(
        record, ProtocolState.EXECUTED_UNVERIFIED,
        now=NOW + timedelta(seconds=2),
        execution_receipt=success, execution_verifier=execution_verifier,
    )
    record = transition_protocol(
        record, ProtocolState.READBACK_PENDING, now=NOW + timedelta(seconds=2),
    )
    mismatch = signer.sign_readback(
        record, readback_contract_ref="readback:contract:001",
        target_structure_ref="structure:target:001", observed_version=3,
        observed_state_hash="d" * 64, outcome="MISMATCH",
        observed_at=(NOW + timedelta(seconds=3)).isoformat(),
        receipt_id="readback:mismatch:002",
    )
    record = transition_protocol(
        record, ProtocolState.VERIFICATION_FAILED,
        now=NOW + timedelta(seconds=4), error_code="READBACK_MISMATCH",
        readback_receipt=mismatch, readback_verifier=readback_verifier,
    )
    record = transition_protocol(
        record, ProtocolState.COMPENSATION_PENDING, now=NOW + timedelta(seconds=4),
    )
    compensation = signer.sign_compensation(
        record, compensation_ref="compensation:002",
        provider_ref="provider:target", provider_request_id="provider-compensation:002",
        outcome="SUCCESS", completed_at=(NOW + timedelta(seconds=5)).isoformat(),
        receipt_id="compensation:002",
    )
    record = transition_protocol(
        record, ProtocolState.COMPENSATED, now=NOW + timedelta(seconds=6),
        compensation_receipt=compensation,
        compensation_verifier=compensation_verifier,
    )
    assert record.state is ProtocolState.COMPENSATED
    assert record.compensation_receipt_digest



def test_ed25519_readback_binds_typed_provider_and_observation_evidence_snapshot():
    signer, auth_verifier, execution_verifier, _, readback_verifier = dependencies()
    record = replace(
        start_record(),
        readback_contracts=((
            "readback:contract:001", "structure:target:001", 3,
            "identity:target:v1", "scope:tenant:alpha", "provider:target",
        ),),
    )
    record = to_execution_pending(record, signer, auth_verifier, execution_verifier)
    success = signer.sign_execution(
        record, execution_ref="execution:001", provider_ref="provider:target",
        provider_request_id="provider-request:typed-readback", outcome="SUCCESS",
        started_at=NOW.isoformat(),
        completed_at=(NOW + timedelta(seconds=1)).isoformat(),
        receipt_id="execution:typed-readback",
    )
    record = transition_protocol(
        record, ProtocolState.EXECUTED_UNVERIFIED,
        now=NOW + timedelta(seconds=2),
        execution_receipt=success, execution_verifier=execution_verifier,
    )
    record = transition_protocol(
        record, ProtocolState.READBACK_PENDING, now=NOW + timedelta(seconds=2),
    )
    receipt = signer.sign_readback(
        record, readback_contract_ref="readback:contract:001",
        target_structure_ref="structure:target:001", observed_version=3,
        observed_state_hash="c" * 64, outcome="MATCH",
        observed_at=(NOW + timedelta(seconds=3)).isoformat(),
        receipt_id="readback:typed:001", provider_ref="provider:target",
        observation_evidence_snapshot_digest="d" * 64,
    )
    assert readback_verifier.verify(
        receipt, record, now=NOW + timedelta(seconds=4),
    )
    assert not readback_verifier.verify(
        replace(receipt, provider_ref="provider:other"),
        record, now=NOW + timedelta(seconds=4),
    )
    assert not readback_verifier.verify(
        replace(receipt, observation_evidence_snapshot_digest="e" * 64),
        record, now=NOW + timedelta(seconds=4),
    )
    committed = transition_protocol(
        record, ProtocolState.VERIFIED_COMMITTED,
        now=NOW + timedelta(seconds=4),
        readback_receipt=receipt, readback_verifier=readback_verifier,
    )
    assert committed.state is ProtocolState.VERIFIED_COMMITTED

def test_ed25519_protocol_receipts_reject_signature_and_scope_tampering():
    signer, auth_verifier, execution_verifier, _, _ = dependencies()
    record = start_record()
    record = transition_protocol(record, ProtocolState.VALIDATING, now=NOW)
    record = transition_protocol(
        record, ProtocolState.VALIDATED, now=NOW, validation_ref="validation:003",
    )
    record = transition_protocol(record, ProtocolState.AUTH_PENDING, now=NOW)
    receipt = signer.sign_authorization(
        record, actor_ref="actor:operator", decision="ALLOW",
        capability_refs=("capability:execute:target",),
        issued_at=NOW.isoformat(),
        expires_at=(NOW + timedelta(minutes=5)).isoformat(),
        receipt_id="authorization:003",
    )
    assert auth_verifier.verify(receipt, record, now=NOW)
    assert not auth_verifier.verify(
        replace(receipt, signature="A" * 86), record, now=NOW,
    )
    assert not auth_verifier.verify(
        receipt, replace(record, idempotency_key="idem:other"), now=NOW,
    )


def test_ed25519_execution_and_compensation_verifiers_pin_provider_identity():
    signer, auth_verifier, execution_verifier, compensation_verifier, _ = dependencies()
    record = to_execution_pending(
        start_record(), signer, auth_verifier, execution_verifier,
    )
    success = signer.sign_execution(
        record, execution_ref="execution:001", provider_ref="provider:target",
        provider_request_id="provider-request:pin", outcome="SUCCESS",
        started_at=NOW.isoformat(),
        completed_at=(NOW + timedelta(seconds=1)).isoformat(),
        receipt_id="execution:pin",
    )
    wrong_execution_verifier = Ed25519ExecutionVerifier(
        execution_verifier.verification_key, VERIFIER_ID,
        provider_ref="provider:other",
    )
    assert not wrong_execution_verifier.verify(
        success, record, expected_execution_ref="execution:001",
        now=NOW + timedelta(seconds=2),
    )
    record = transition_protocol(
        record, ProtocolState.EXECUTED_UNVERIFIED,
        now=NOW + timedelta(seconds=2),
        execution_receipt=success, execution_verifier=execution_verifier,
    )
    record = transition_protocol(
        record, ProtocolState.READBACK_PENDING, now=NOW + timedelta(seconds=2),
    )
    record = transition_protocol(
        record, ProtocolState.VERIFICATION_FAILED, now=NOW + timedelta(seconds=3),
        error_code="READBACK_MISMATCH",
        readback_receipt=signer.sign_readback(
            record, readback_contract_ref="readback:contract:001",
            target_structure_ref="structure:target:001", observed_version=3,
            observed_state_hash="e" * 64, outcome="MISMATCH",
            observed_at=(NOW + timedelta(seconds=2)).isoformat(),
            receipt_id="readback:pin",
        ),
        readback_verifier=Ed25519ReadbackVerifier(
            execution_verifier.verification_key, VERIFIER_ID,
        ),
    )
    record = transition_protocol(
        record, ProtocolState.COMPENSATION_PENDING, now=NOW + timedelta(seconds=3),
    )
    compensation = signer.sign_compensation(
        record, compensation_ref="compensation:pin",
        provider_ref="provider:target", provider_request_id="provider-comp:pin",
        outcome="SUCCESS", completed_at=(NOW + timedelta(seconds=4)).isoformat(),
        receipt_id="compensation:pin",
    )
    wrong_compensation_verifier = Ed25519CompensationVerifier(
        compensation_verifier.verification_key, VERIFIER_ID,
        provider_ref="provider:other",
    )
    assert not wrong_compensation_verifier.verify(
        compensation, record, now=NOW + timedelta(seconds=5),
    )
