from dataclasses import replace
from datetime import datetime,timedelta,timezone
import sqlite3

import pytest

from lcse_nextgen.backend_registry import (
    BackendProfileRecord,BackendResolutionStatus,HMACBackendAuthorityVerifier,
)
from lcse_nextgen.backend_registry_store import SQLiteBackendRegistryStore
from lcse_nextgen.compiler import BackendCapabilityProfile
from lcse_nextgen.model import SideEffectClass

NOW=datetime.now(timezone.utc)
VERIFIER=HMACBackendAuthorityVerifier(b"sqlite-backend-authority-key-at-least-32-bytes!!","sqlite-backend:v1")

def profile():
    return BackendCapabilityProfile("backend:python","python","1.0.0","tenant-a",
        ("cap:structural",),("operation:one",),("Account",),("budget:one",),
        (SideEffectClass.PURE,),True,True)

def record(p=None,expires=None):
    now=NOW
    return BackendProfileRecord(p or profile(),"issuer:backend","role:backend-authority",
        "approval:backend","source:backend","a"*64,(now-timedelta(minutes=2)).isoformat(),
        (now-timedelta(minutes=1)).isoformat(),expires or (now+timedelta(hours=1)).isoformat())

def signed(item,expires=None):
    return VERIFIER.sign(item,issued_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=expires or (NOW+timedelta(hours=1)).isoformat())

def store(path):
    return SQLiteBackendRegistryStore(path,authority_verifier=VERIFIER)

def test_sqlite_backend_registry_store_persists_signed_profiles_and_snapshot(tmp_path):
    path=tmp_path/"backend-registry.db";first=store(path);item=record();receipt=signed(item)
    assert first.register(item,receipt,now=NOW)
    assert first.verify_integrity()
    second=store(path)
    resolved=second.resolve("tenant-a",now=NOW)
    assert resolved.status is BackendResolutionStatus.ACCEPTED
    assert resolved.profiles==(item.profile,)
    assert len(resolved.snapshot_digest)==64
    assert second.snapshot().records==(item,)

def test_sqlite_backend_registry_store_is_immutable_and_idempotent(tmp_path):
    target=store(tmp_path/"backend-registry.db");item=record();receipt=signed(item)
    assert target.register(item,receipt,now=NOW)
    assert not target.register(item,receipt,now=NOW)
    changed=record(replace(item.profile,capability_refs=("cap:changed",)))
    with pytest.raises(ValueError,match="IMMUTABLE_VERSION_CONFLICT"):
        target.register(changed,signed(changed),now=NOW)

def test_sqlite_backend_registry_store_detects_tampering(tmp_path):
    path=tmp_path/"backend-registry.db";target=store(path);item=record()
    target.register(item,signed(item),now=NOW)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE lcse_backend_profile SET record_json='{}' WHERE backend_id='backend:python'")
    assert not target.verify_integrity()
    assert target.resolve("tenant-a",now=NOW).status is BackendResolutionStatus.REJECTED
    with pytest.raises(ValueError,match="INTEGRITY_FAILED"):
        target.snapshot()

def test_sqlite_backend_registry_store_rejects_expired_publication_receipt(tmp_path):
    target=store(tmp_path/"expired-backend.db");item=record()
    receipt=signed(item,(NOW+timedelta(seconds=1)).isoformat())
    target.register(item,receipt,now=NOW)
    result=target.resolve("tenant-a",now=NOW+timedelta(seconds=2))
    assert result.status is BackendResolutionStatus.REJECTED
    assert any(x.startswith("BACKEND_PROFILE_ATTESTATION_INVALID:") for x in result.issues)
