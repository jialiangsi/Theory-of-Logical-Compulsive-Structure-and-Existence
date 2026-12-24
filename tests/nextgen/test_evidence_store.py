from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import sqlite3
import pytest

from lcse_nextgen import (
    ClaimRecord, EvidenceRecord, EvidenceVerification, EvidenceGraph,
    HMACEvidenceVerifier, HMACEvidenceRevocationVerifier, SQLiteEvidenceStore, FourValue,
)
from lcse_nextgen.eag_ps import digest

NOW = datetime.now(timezone.utc)
CLAIM = ClaimRecord("claim:store", "entity:store", "predicate:status", "active", "tenant-a", "sem:1")
VERIFIER = HMACEvidenceVerifier(b"evidence-store-test-key-at-least-32-bytes-long!!", "test-verifier:store:v1")
REVOCATION_VERIFIER = HMACEvidenceRevocationVerifier(b"evidence-revocation-test-key-at-least-32-bytes!!", "test-revoker:store:v1")

def make_record(evidence_id="evidence:store", polarity="SUPPORTS"):
    payload = {"source": evidence_id, "polarity": polarity}
    return EvidenceRecord(evidence_id, CLAIM.claim_id, polarity, "source:" + evidence_id,
        "family:store", CLAIM.scope_id, (NOW - timedelta(hours=1)).isoformat(),
        payload, digest(payload), EvidenceVerification.VERIFIED,
        (NOW + timedelta(days=1)).isoformat(), ("source-document:1",))

def make_receipt(record):
    return VERIFIER.sign(record, verified_at=NOW.isoformat(),
        expires_at=(NOW + timedelta(hours=2)).isoformat())

def test_sqlite_evidence_store_persists_immutable_records_and_verified_snapshot(tmp_path):
    path = tmp_path / "evidence.db"
    store = SQLiteEvidenceStore(path, verifier=VERIFIER)
    assert store.register_claim(CLAIM)
    assert not store.register_claim(CLAIM)
    record = make_record()
    receipt = make_receipt(record)
    assert store.append_evidence(record, receipt=receipt)
    assert not store.append_evidence(record, receipt=receipt)
    snap = store.snapshot()
    assert len(snap.claims) == 1 and len(snap.records) == 1 and len(snap.verification_receipts) == 1
    graph = store.graph()
    assert graph.snapshot_digest == snap.snapshot_digest
    result = graph.assess(CLAIM.claim_id, CLAIM.scope_id, now=NOW)
    assert result.value is FourValue.TRUE
    reopened = SQLiteEvidenceStore(path, verifier=VERIFIER)
    assert reopened.snapshot().snapshot_digest == snap.snapshot_digest
    assert reopened.verify_integrity()



def test_tenant_scoped_evidence_graph_digest_matches_authoritative_store_snapshot(tmp_path):
    tenant_ref = "tenant:evidence-snapshot-binding"
    store = SQLiteEvidenceStore(
        tmp_path / "tenant-evidence.db", verifier=VERIFIER, tenant_ref=tenant_ref,
    )
    store.register_claim(CLAIM)
    record = make_record("evidence:tenant-snapshot")
    store.append_evidence(record, receipt=make_receipt(record))
    snapshot = store.snapshot_for_claims((CLAIM.claim_id,), CLAIM.scope_id, now=NOW)
    graph = EvidenceGraph(
        snapshot.claims, snapshot.records,
        verification_receipts=snapshot.verification_receipts,
        revocation_receipts=snapshot.revocation_receipts,
        verifier=VERIFIER,
        source_snapshot_digest=snapshot.snapshot_digest,
        source_tenant_ref=snapshot.tenant_ref,
    )
    assert graph.source_snapshot_digest == snapshot.snapshot_digest
    assert graph.snapshot_digest == snapshot.snapshot_digest

def test_sqlite_evidence_store_rejects_invalid_receipt_and_payload(tmp_path):
    store = SQLiteEvidenceStore(tmp_path / "evidence.db", verifier=VERIFIER)
    store.register_claim(CLAIM)
    record = make_record()
    bad_receipt = replace(make_receipt(record), signature="0" * 64)
    with pytest.raises(ValueError, match="RECEIPT_INVALID"):
        store.append_evidence(record, receipt=bad_receipt)
    bad_record = replace(record, payload={"tampered": True})
    with pytest.raises(ValueError, match="PAYLOAD_DIGEST_MISMATCH"):
        store.append_evidence(bad_record)

def test_sqlite_evidence_store_requires_claim_before_evidence(tmp_path):
    store = SQLiteEvidenceStore(tmp_path / "evidence.db", verifier=VERIFIER)
    record = make_record()
    with pytest.raises(ValueError, match="CLAIM_NOT_REGISTERED"):
        store.append_evidence(record, receipt=make_receipt(record))

def test_sqlite_evidence_revocation_is_append_only_and_effective(tmp_path):
    store = SQLiteEvidenceStore(tmp_path / "evidence.db", verifier=VERIFIER,
        revocation_verifier=REVOCATION_VERIFIER)
    store.register_claim(CLAIM)
    record = make_record()
    store.append_evidence(record, receipt=make_receipt(record))
    revocation = REVOCATION_VERIFIER.sign(record.evidence_id, "SOURCE_WITHDRAWN",
        "verifier:1", NOW.isoformat())
    assert store.revoke_evidence(record.evidence_id, receipt=revocation)
    assert not store.revoke_evidence(record.evidence_id, receipt=revocation)
    conflicting = REVOCATION_VERIFIER.sign(record.evidence_id, "OTHER", "verifier:1",
        NOW.isoformat())
    with pytest.raises(ValueError, match="REVOCATION_IMMUTABLE_CONFLICT"):
        store.revoke_evidence(record.evidence_id, receipt=conflicting)
    snapshot = store.snapshot()
    assert snapshot.revocation_receipts == (revocation,)
    from lcse_nextgen.open_domain_scope import EvidenceDomainSnapshot
    projected = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        snapshot, claim_id=CLAIM.claim_id, scope_id=CLAIM.scope_id,
    )
    assert projected.entries[0].status == "REVOKED"
    graph = store.graph()
    assert graph.verify_revocation(record.evidence_id, now=NOW)
    result = graph.assess(CLAIM.claim_id, CLAIM.scope_id, now=NOW)
    assert result.value is FourValue.UNKNOWN and result.excluded[0][1] == "REVOKED"

    # A stale/forged record status cannot erase the signed revocation from the
    # immutable snapshot: the graph still rejects that evidence reference.
    restored_record = replace(snapshot.records[0], verification=EvidenceVerification.VERIFIED)
    tampered_graph = EvidenceGraph(
        snapshot.claims, (restored_record,),
        verification_receipts=snapshot.verification_receipts,
        revocation_receipts=snapshot.revocation_receipts,
        verifier=VERIFIER, revocation_verifier=REVOCATION_VERIFIER,
    )
    assert not tampered_graph.verify_record(record.evidence_id, CLAIM.scope_id, now=NOW)
    assert store.verify_integrity()

def test_sqlite_evidence_store_detects_record_and_event_tampering(tmp_path):
    path = tmp_path / "evidence.db"
    store = SQLiteEvidenceStore(path, verifier=VERIFIER)
    store.register_claim(CLAIM)
    record = make_record()
    store.append_evidence(record, receipt=make_receipt(record))
    assert store.verify_integrity()
    with sqlite3.connect(path) as c:
        c.execute("UPDATE lcse_evidence SET record_json=? WHERE evidence_id=?",
            (json.dumps({"tampered": True}), record.evidence_id))
    assert not store.verify_integrity()
    with pytest.raises(ValueError, match="STORE_INTEGRITY_FAILED"):
        store.graph()

def test_sqlite_evidence_store_detects_audit_event_tampering(tmp_path):
    path = tmp_path / "evidence.db"
    store = SQLiteEvidenceStore(path, verifier=VERIFIER)
    store.register_claim(CLAIM)
    with sqlite3.connect(path) as c:
        c.execute("UPDATE lcse_evidence_event SET payload_json=? WHERE action='CLAIM_REGISTERED'",
            (json.dumps({"record_digest": "0" * 64}),))
    assert not store.verify_integrity()

def test_sqlite_evidence_store_rejects_immutable_id_rebinding(tmp_path):
    store = SQLiteEvidenceStore(tmp_path / "evidence.db", verifier=VERIFIER)
    store.register_claim(CLAIM)
    with pytest.raises(ValueError, match="CLAIM_IMMUTABLE_CONFLICT"):
        store.register_claim(replace(CLAIM, object_ref="inactive"))
    record = make_record()
    store.append_evidence(record, receipt=make_receipt(record))
    changed = replace(record, polarity="REFUTES")
    with pytest.raises(ValueError, match="RECORD_IMMUTABLE_CONFLICT"):
        store.append_evidence(changed)

def test_sqlite_evidence_store_rejects_noncanonical_duplicate_key_json(tmp_path):
    path = tmp_path / "evidence.db"
    store = SQLiteEvidenceStore(path, verifier=VERIFIER)
    store.register_claim(CLAIM)
    record = make_record()
    store.append_evidence(record, receipt=make_receipt(record))
    with sqlite3.connect(path) as c:
        row = c.execute("SELECT record_json FROM lcse_evidence WHERE evidence_id=?",
            (record.evidence_id,)).fetchone()
        raw = row[0].replace('"evidence_id":"evidence:store"',
            '"evidence_id":"other","evidence_id":"evidence:store"')
        c.execute("UPDATE lcse_evidence SET record_json=? WHERE evidence_id=?", (raw, record.evidence_id))
    assert not store.verify_integrity()

def test_sqlite_evidence_store_rejects_unsigned_revocation(tmp_path):
    store = SQLiteEvidenceStore(tmp_path / "evidence.db", verifier=VERIFIER, revocation_verifier=REVOCATION_VERIFIER)
    store.register_claim(CLAIM)
    record = make_record()
    store.append_evidence(record, receipt=make_receipt(record))
    forged = REVOCATION_VERIFIER.sign(record.evidence_id, "WITHDRAWN", "revoker:1", NOW.isoformat())
    forged = replace(forged, signature="0" * 64)
    with pytest.raises(ValueError, match="REVOCATION_RECEIPT_INVALID"):
        store.revoke_evidence(record.evidence_id, receipt=forged)
    assert store.verify_integrity()

def test_evidence_store_requires_separate_revocation_authority(tmp_path):
    store = SQLiteEvidenceStore(tmp_path / "evidence.db", verifier=VERIFIER)
    store.register_claim(CLAIM)
    record = make_record()
    store.append_evidence(record, receipt=make_receipt(record))
    receipt = REVOCATION_VERIFIER.sign(record.evidence_id, "WITHDRAWN", "admin:1", NOW.isoformat())
    with pytest.raises(ValueError, match="REVOCATION_RECEIPT_INVALID"):
        store.revoke_evidence(record.evidence_id, receipt=receipt)


def test_sqlite_evidence_claim_registration_can_use_a_fixed_aware_timestamp(tmp_path):
    store = SQLiteEvidenceStore(tmp_path / "fixed-time-evidence.db", verifier=VERIFIER)
    fixed = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
    assert store.register_claim(CLAIM, now=fixed)
    with sqlite3.connect(store.path) as connection:
        claim_created_at = connection.execute(
            "SELECT created_at FROM lcse_claim WHERE claim_id=?",
            (CLAIM.claim_id,),
        ).fetchone()[0]
        event_occurred_at = connection.execute(
            "SELECT occurred_at FROM lcse_evidence_event WHERE entity_id=?",
            (CLAIM.claim_id,),
        ).fetchone()[0]
    assert claim_created_at == fixed.isoformat()
    assert event_occurred_at == fixed.isoformat()
    assert store.snapshot(now=fixed).created_at == fixed.isoformat()
    assert store.snapshot_for_claims((CLAIM.claim_id,), CLAIM.scope_id, now=fixed).created_at == fixed.isoformat()
    assert store.verify_integrity()
