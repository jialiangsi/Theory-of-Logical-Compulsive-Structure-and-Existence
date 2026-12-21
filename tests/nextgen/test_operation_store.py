from dataclasses import replace
from datetime import datetime,timedelta,timezone
import json
import sqlite3

import pytest

from lcse_nextgen.model import IdentityChangePolicy,OperationCategory,OperationContract,OperationFootprint,OperationLawProfile
from lcse_nextgen.operations import HMACOperationAuthorityVerifier,OperationDefinitionRecord,OperationResolutionStatus
from lcse_nextgen.operation_store import SQLiteOperationStore

NOW=datetime.now(timezone.utc)
VERIFIER=HMACOperationAuthorityVerifier(b"operation-store-authority-key-at-least-32-bytes!!","operation-store:v1")

def record(operation_id="operation.persist"):
    op=OperationContract(operation_id,"1.0.0",("Account",),"Account",
        (IdentityChangePolicy.PRESERVE,),("pre:account",),("post:account",),
        "domain:account","tenant-store","effect:account","error:account","resource:account",
        False,OperationLawProfile(),OperationFootprint(),OperationCategory.TRANSFORM)
    return OperationDefinitionRecord(op,"issuer:store","role:operations","approval:store",
        "source:operation","a"*64,(NOW-timedelta(minutes=2)).isoformat(),
        (NOW-timedelta(minutes=1)).isoformat(),(NOW+timedelta(hours=1)).isoformat())

def receipt(item,expires=None):
    return VERIFIER.sign(item,action="PUBLISH",issued_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=expires or (NOW+timedelta(hours=1)).isoformat())

def store(path):
    return SQLiteOperationStore(path,authority_verifier=VERIFIER)

def test_sqlite_operation_store_persists_and_resolves_signed_definition(tmp_path):
    path=tmp_path/"operations.db"
    first=store(path);item=record();signed=receipt(item)
    assert first.register(item,signed,now=NOW)
    assert first.verify_integrity()
    second=store(path)
    resolved=second.resolve("operation.persist","1.0.0","tenant-store",now=NOW)
    assert resolved.status is OperationResolutionStatus.ACCEPTED
    assert resolved.record.operation==item.operation
    assert len(resolved.snapshot_digest)==64
    assert second.snapshot().records==(item,)

def test_sqlite_operation_store_is_immutable_and_idempotent(tmp_path):
    target=store(tmp_path/"operations.db");item=record();signed=receipt(item)
    assert target.register(item,signed,now=NOW)
    assert not target.register(item,signed,now=NOW)
    changed=replace(item,operation=replace(item.operation,output_type="Other"))
    with pytest.raises(ValueError,match="IMMUTABLE_VERSION_CONFLICT"):
        target.register(changed,receipt(changed),now=NOW)

def test_sqlite_operation_store_detects_definition_and_event_tampering(tmp_path):
    path=tmp_path/"operations.db";target=store(path);item=record()
    target.register(item,receipt(item),now=NOW)
    assert target.verify_integrity()
    with sqlite3.connect(path) as db:
        db.execute("UPDATE lcse_operation_definition SET record_json=? WHERE operation_id=?",
            (json.dumps({"tampered":True}),item.operation.operation_id))
    assert not target.verify_integrity()
    with pytest.raises(ValueError,match="STORE_INTEGRITY_FAILED"):
        target.snapshot()

def test_sqlite_operation_store_rejects_expired_publication_receipt(tmp_path):
    target=store(tmp_path/"operations.db");item=record()
    target.register(item,receipt(item,(NOW+timedelta(seconds=1)).isoformat()),now=NOW)
    result=target.resolve(item.operation.operation_id,item.operation.semantic_version,
        item.operation.scope_id,now=NOW+timedelta(seconds=2))
    assert result.status is OperationResolutionStatus.DENIED
    assert result.reason=="OPERATION_PUBLICATION_ATTESTATION_INVALID"

def test_sqlite_operation_store_keeps_future_definition_inactive_until_effective(tmp_path):
    target=store(tmp_path/"future-operations.db")
    item=record("operation.future")
    item=replace(item,effective_at=(NOW+timedelta(hours=1)).isoformat(),
        expires_at=(NOW+timedelta(hours=2)).isoformat())
    signed=VERIFIER.sign(item,action="PUBLISH",issued_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=(NOW+timedelta(days=1)).isoformat())
    target.register(item,signed,now=NOW)
    result=target.resolve("operation.future","1.0.0","tenant-store",now=NOW)
    assert result.status is OperationResolutionStatus.UNRESOLVED
    assert result.reason=="OPERATION_NOT_YET_EFFECTIVE"
