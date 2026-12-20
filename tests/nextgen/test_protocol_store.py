import json
import sqlite3
from datetime import datetime, timezone
import pytest

from lcse_nextgen import ProtocolLifecycle, ProtocolState, SQLiteProtocolStore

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
