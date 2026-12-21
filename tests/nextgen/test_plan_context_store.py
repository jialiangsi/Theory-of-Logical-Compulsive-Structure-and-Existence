from dataclasses import replace
from datetime import datetime,timedelta,timezone
import json
import sqlite3

import pytest

from lcse_nextgen.model import ThinkGraph
from lcse_nextgen.planning_contracts import ResourceBudgetSnapshot,TerminationSnapshot,PlanContextStatus
from lcse_nextgen.plan_context_registry import HMACPlanContextAuthorityVerifier,PlanContextDefinitionRecord
from lcse_nextgen.plan_context_store import SQLitePlanContextStore

NOW=datetime.now(timezone.utc)
VERIFIER=HMACPlanContextAuthorityVerifier(b"plan-context-store-authority-key-at-least-32!!","plan-context-store:v1")

def record(*,effective=None,expires=None):
    budget=ResourceBudgetSnapshot("budget:store","tenant-store",10,4,10,60000,20,"1.0")
    termination=TerminationSnapshot("termination:store","tenant-store",10,"proof:termination","1.0")
    return PlanContextDefinitionRecord(budget,termination,("merge:union",),
        (("resource:one",2),),"issuer:store","role:planner","approval:store",
        "source:plan-context","a"*64,(NOW-timedelta(minutes=2)).isoformat(),
        effective or (NOW-timedelta(minutes=1)).isoformat(),
        expires or (NOW+timedelta(hours=1)).isoformat())

def sign(item,expires=None):
    return VERIFIER.sign(item,issued_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=expires or (NOW+timedelta(hours=1)).isoformat())

def store(path):
    return SQLitePlanContextStore(path,authority_verifier=VERIFIER)

def graph():
    return ThinkGraph("graph:store",(),(),(),0,"budget:store","termination:store")

def test_sqlite_plan_context_store_persists_and_resolves_signed_context(tmp_path):
    path=tmp_path/"plan-context.db";first=store(path);item=record();signed=sign(item)
    assert first.register(item,signed,now=NOW)
    assert first.verify_integrity()
    second=store(path)
    result=second.resolve(graph(),"tenant-store",now=NOW)
    assert result.status is PlanContextStatus.ACCEPTED
    assert result.snapshot.resource_budget==item.resource_budget
    assert second.snapshot().records==(item,)

def test_sqlite_plan_context_store_is_immutable_and_idempotent(tmp_path):
    target=store(tmp_path/"plan-context.db");item=record();signed=sign(item)
    assert target.register(item,signed,now=NOW)
    assert not target.register(item,signed,now=NOW)
    changed=replace(item,approval_ref="approval:changed")
    with pytest.raises(ValueError,match="IMMUTABLE_VERSION_CONFLICT"):
        target.register(changed,sign(changed),now=NOW)

def test_sqlite_plan_context_store_detects_record_and_event_tampering(tmp_path):
    path=tmp_path/"plan-context.db";target=store(path);item=record()
    target.register(item,sign(item),now=NOW)
    assert target.verify_integrity()
    with sqlite3.connect(path) as db:
        db.execute("UPDATE lcse_plan_context_definition SET record_json=? WHERE budget_ref=?",
            (json.dumps({"tampered":True}),item.resource_budget.budget_ref))
    assert not target.verify_integrity()
    with pytest.raises(ValueError,match="STORE_INTEGRITY_FAILED"):
        target.snapshot()

def test_sqlite_plan_context_store_future_context_is_inactive_until_effective(tmp_path):
    target=store(tmp_path/"future-plan-context.db")
    item=record(effective=(NOW+timedelta(hours=1)).isoformat(),
        expires=(NOW+timedelta(hours=2)).isoformat())
    target.register(item,sign(item),now=NOW)
    result=target.resolve(graph(),"tenant-store",now=NOW)
    assert result.status is PlanContextStatus.UNRESOLVED
    assert "PLAN_CONTEXT_NOT_YET_EFFECTIVE" in result.unresolved

def test_sqlite_plan_context_store_rejects_expired_publication_receipt(tmp_path):
    target=store(tmp_path/"expired-receipt.db");item=record()
    target.register(item,sign(item,(NOW+timedelta(seconds=1)).isoformat()),now=NOW)
    result=target.resolve(graph(),"tenant-store",now=NOW+timedelta(seconds=2))
    assert result.status is PlanContextStatus.REJECTED
    assert "PLAN_CONTEXT_ATTESTATION_INVALID" in result.issues
