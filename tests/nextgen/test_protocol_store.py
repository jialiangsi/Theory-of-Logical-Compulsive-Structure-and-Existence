import json
import sqlite3
from datetime import datetime, timedelta, timezone
import pytest

from lcse_nextgen import (ProtocolLifecycle, ProtocolState, SQLiteProtocolStore, HMACAuthorizationVerifier, HMACExecutionVerifier, HMACReadbackVerifier)

def initial_record(protocol_id="rp:store", nonce="nonce:store:long-enough-for-protocol", idem="idem:store"):
    return ProtocolLifecycle(protocol_id, state=ProtocolState.DRAFT, version=1,
        request_hash="a" * 64, sir_hash="b" * 64, idempotency_key=idem,
        nonce=nonce, issued_at="2026-12-21T00:00:00Z",
        expires_at="2026-12-22T00:00:00Z")

def test_sqlite_protocol_store_persists_and_replays_idempotent_create(tmp_path):
    path = tmp_path / "protocol.db"
    store = SQLiteProtocolStore(path)
    record, created = store.create(initial_record())
    assert created and record.version == 1
    replay, created_again = store.create(initial_record())
    assert not created_again and replay == record
    reopened = SQLiteProtocolStore(path)
    assert reopened.get("rp:store") == record
    assert reopened.verify_audit_chain("rp:store")

def test_sqlite_protocol_store_uses_transactional_expected_version(tmp_path):
    path = tmp_path / "protocol.db"
    store = SQLiteProtocolStore(path)
    store.create(initial_record())
    updated = store.transition("rp:store", ProtocolState.VALIDATING, expected_version=1,
        now=datetime(2026, 12, 21, 1, 0, tzinfo=timezone.utc))
    assert updated.state is ProtocolState.VALIDATING and updated.version == 2
    with pytest.raises(ValueError, match="STALE_VERSION"):
        store.transition("rp:store", ProtocolState.VALIDATED, expected_version=1,
            validation_ref="validation:1")
    assert store.get("rp:store") == updated
    assert store.verify_audit_chain("rp:store")

def test_sqlite_protocol_store_rejects_nonce_and_idempotency_reuse(tmp_path):
    store = SQLiteProtocolStore(tmp_path / "protocol.db")
    store.create(initial_record())
    with pytest.raises(ValueError, match="IDEMPOTENCY_OR_NONCE_CONFLICT"):
        store.create(initial_record("rp:other", nonce="nonce:other:long-enough-for-protocol", idem="idem:store"))
    with pytest.raises(ValueError, match="IDEMPOTENCY_OR_NONCE_CONFLICT"):
        store.create(initial_record("rp:other", nonce="nonce:store:long-enough-for-protocol", idem="idem:other"))

def test_sqlite_protocol_store_rolls_back_invalid_transition(tmp_path):
    store = SQLiteProtocolStore(tmp_path / "protocol.db")
    store.create(initial_record())
    with pytest.raises(ValueError, match="TRANSITION_NOT_ALLOWED"):
        store.transition("rp:store", ProtocolState.AUTHORIZED, expected_version=1,
            authorization_ref="auth:1")
    assert store.get("rp:store").state is ProtocolState.DRAFT
    assert store.verify_audit_chain("rp:store")

def test_sqlite_protocol_store_detects_event_tampering(tmp_path):
    path = tmp_path / "protocol.db"
    store = SQLiteProtocolStore(path)
    store.create(initial_record())
    store.transition("rp:store", ProtocolState.VALIDATING, expected_version=1,
        now=datetime(2026, 12, 21, 1, 0, tzinfo=timezone.utc))
    assert store.verify_audit_chain("rp:store")
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE lcse_protocol_transition_event SET payload_json=? WHERE protocol_id=? AND version=2",
                           (json.dumps({"tampered": True}), "rp:store"))
    assert not store.verify_audit_chain("rp:store")

def test_sqlite_protocol_store_detects_lifecycle_column_tampering(tmp_path):
    path = tmp_path / "protocol.db"
    store = SQLiteProtocolStore(path)
    store.create(initial_record())
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE lcse_protocol_lifecycle SET nonce=? WHERE protocol_id=?",
            ("nonce:tampered", "rp:store"))
    assert not store.verify_audit_chain("rp:store")
    with pytest.raises(ValueError, match="STORE_INTEGRITY_FAILED"):
        store.create(initial_record())

def test_sqlite_protocol_store_cross_connection_cas_rejects_stale_writer(tmp_path):
    path = tmp_path / "protocol.db"
    first = SQLiteProtocolStore(path)
    second = SQLiteProtocolStore(path)
    first.create(initial_record())
    first.transition("rp:store", ProtocolState.VALIDATING, expected_version=1,
        now=datetime(2026, 12, 21, 1, 0, tzinfo=timezone.utc))
    with pytest.raises(ValueError, match="STALE_VERSION"):
        second.transition("rp:store", ProtocolState.VALIDATED, expected_version=1,
            validation_ref="validation:1", now=datetime(2026, 12, 21, 2, 0, tzinfo=timezone.utc))
    assert second.get("rp:store").version == 2
    assert second.verify_audit_chain("rp:store")

def test_protocol_store_persists_signed_authorization_execution_and_readback_digests(tmp_path):
    now = datetime.now(timezone.utc)
    record = ProtocolLifecycle("rp:signed-store", state=ProtocolState.DRAFT, version=1,
        request_hash="a"*64, sir_hash="b"*64, idempotency_key="idem:signed",
        nonce="nonce:signed-store-long", issued_at=(now-timedelta(minutes=1)).isoformat(),
        expires_at=(now+timedelta(hours=1)).isoformat())
    av = HMACAuthorizationVerifier(b"protocol-authorization-key-at-least-32-bytes!!", "auth:v1")
    ev = HMACExecutionVerifier(b"protocol-execution-key-at-least-32-bytes-long!!", "execution:v1")
    rv = HMACReadbackVerifier(b"protocol-readback-key-at-least-32-bytes-long!!", "readback:v1")
    store = SQLiteProtocolStore(tmp_path / "signed-protocol.db", authorization_verifier=av,
        execution_verifier=ev, readback_verifier=rv)
    store.create(record)
    record = store.transition(record.protocol_id, ProtocolState.VALIDATING, expected_version=1,
        validation_ref="validation:1", now=now)
    record = store.transition(record.protocol_id, ProtocolState.VALIDATED, expected_version=2,
        validation_ref="validation:1", now=now)
    record = store.transition(record.protocol_id, ProtocolState.AUTH_PENDING, expected_version=3, now=now)
    auth = av.sign(record, actor_ref="user:1", decision="ALLOW", capability_refs=("cap:read",),
        issued_at=now.isoformat(), expires_at=(now+timedelta(minutes=20)).isoformat(), receipt_id="auth:signed")
    record = store.transition(record.protocol_id, ProtocolState.AUTHORIZED, expected_version=4,
        authorization_receipt=auth, authorization_verifier=av, now=now)
    record = store.transition(record.protocol_id, ProtocolState.EXECUTION_PENDING, expected_version=5, now=now)
    started = ev.sign(record, execution_ref="exec:signed", provider_ref="provider:1",
        provider_request_id="request:start", outcome="STARTED", started_at=now.isoformat(),
        receipt_id="exec:start")
    record = store.transition(record.protocol_id, ProtocolState.EXECUTING, expected_version=6,
        execution_receipt=started, execution_verifier=ev, now=now)
    completed = ev.sign(record, execution_ref="exec:signed", provider_ref="provider:1",
        provider_request_id="request:complete", outcome="SUCCESS", started_at=now.isoformat(),
        completed_at=now.isoformat(), receipt_id="exec:complete")
    record = store.transition(record.protocol_id, ProtocolState.EXECUTED_UNVERIFIED, expected_version=7,
        execution_receipt=completed, execution_verifier=ev, now=now)
    record = store.transition(record.protocol_id, ProtocolState.READBACK_PENDING, expected_version=8, now=now)
    readback = rv.sign(record, readback_contract_ref="rb-contract:1", target_structure_ref="account:1",
        observed_version=2, observed_state_hash="c"*64, outcome="MATCH",
        observed_at=now.isoformat(), receipt_id="readback:signed")
    record = store.transition(record.protocol_id, ProtocolState.VERIFIED_COMMITTED, expected_version=9,
        readback_receipt=readback, readback_verifier=rv, now=now)
    persisted = store.get(record.protocol_id)
    assert persisted.state is ProtocolState.VERIFIED_COMMITTED and persisted.version == 10
    assert all(len(x)==64 for x in (persisted.authorization_receipt_digest,
        persisted.execution_receipt_digest, persisted.readback_receipt_digest))
    assert store.verify_audit_chain(record.protocol_id)
    unconfigured = SQLiteProtocolStore(tmp_path / "signed-protocol.db")
    with pytest.raises(ValueError, match="STORE_INTEGRITY_FAILED"):
        unconfigured.get(record.protocol_id)
    events = store.events(record.protocol_id)
    assert events[4]["payload"]["receipt_evidence"]["authorization_receipt"]["receipt_id"] == "auth:signed"
    assert events[6]["payload"]["receipt_evidence"]["execution_receipt"]["receipt_id"] == "exec:start"
    assert events[7]["payload"]["receipt_evidence"]["execution_receipt"]["receipt_id"] == "exec:complete"
    assert events[9]["payload"]["receipt_evidence"]["readback_receipt"]["receipt_id"] == "readback:signed"
    with sqlite3.connect(tmp_path / "signed-protocol.db") as connection:
        payload = json.loads(connection.execute(
            "SELECT payload_json FROM lcse_protocol_transition_event WHERE protocol_id=? AND version=5",
            (record.protocol_id,)).fetchone()[0])
        payload["receipt_evidence"]["authorization_receipt"]["signature"] = "0" * 64
        connection.execute("UPDATE lcse_protocol_transition_event SET payload_json=? WHERE protocol_id=? AND version=5",
            (json.dumps(payload, sort_keys=True, separators=(",", ":")), record.protocol_id))
    assert not store.verify_audit_chain(record.protocol_id)
