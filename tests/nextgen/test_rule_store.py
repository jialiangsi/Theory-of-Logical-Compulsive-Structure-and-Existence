from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import sqlite3

import pytest

from lcse_nextgen.model import CheckStatus
from lcse_nextgen.rules import (
    HMACRuleAuthorityVerifier, RuleConflictPolicy, RuleLevel, RuleRecord,
    RuleResolutionStatus, RuleStatus,
)
from lcse_nextgen.rule_store import SQLiteRuleStore

NOW = datetime.now(timezone.utc)
VERIFIER = HMACRuleAuthorityVerifier(b"rule-store-authority-key-at-least-32-bytes!!", "rule-store-authority:v1")

class Refinement:
    def proves_tightening(self, lower_rule, higher_rule, *, now):
        return CheckStatus.PASS

class Conflict:
    def compatible(self, left, right, *, now):
        return CheckStatus.PASS

def make_rule(rule_id, level):
    return RuleRecord(rule_id, level, "rule "+rule_id, {"tenant":"tenant-store"},
        "issuer:"+level.value, "role:"+level.value, "approval:"+rule_id,
        "source:"+rule_id, "a"*64, "1.0.0", (NOW-timedelta(minutes=1)).isoformat(), "",
        RuleConflictPolicy.DENY, (), ("source-attestation",), RuleStatus.ACTIVE,
        "dsl:"+rule_id, "b"*64, "sem:1", (NOW-timedelta(minutes=2)).isoformat())

def receipt(rule, *, expires=None):
    return VERIFIER.sign(rule, action="PUBLISH",
        issued_at=(NOW-timedelta(seconds=30)).isoformat(),
        expires_at=expires or (NOW+timedelta(hours=1)).isoformat())

def store(path):
    return SQLiteRuleStore(path, authority_verifier=VERIFIER,
        refinement_checker=Refinement(), conflict_checker=Conflict())

def register_core(target):
    for level in (RuleLevel.L0, RuleLevel.L1, RuleLevel.L2):
        rule=make_rule("core:"+level.value,level)
        target.register(rule,receipt(rule),now=NOW)

def test_sqlite_rule_store_persists_attested_rules_and_resolves_after_reopen(tmp_path):
    path=tmp_path/"rules.db"
    first=store(path)
    register_core(first)
    assert first.verify_integrity()
    second=store(path)
    result=second.resolve({"tenant":"tenant-store"},now=NOW)
    assert result.status is RuleResolutionStatus.ACCEPTED
    assert result.selected_rule_ids==("core:L0","core:L1","core:L2")
    assert len(result.snapshot.snapshot_digest)==64
    assert first.snapshot().validate() == ()
    assert len(first.snapshot().publication_receipts) == 1
    assert second.snapshot().snapshot_digest==first.snapshot().snapshot_digest

def test_sqlite_rule_store_registration_is_idempotent_and_versions_are_immutable(tmp_path):
    target=store(tmp_path/"rules.db")
    rule=make_rule("core:L0",RuleLevel.L0)
    signed=receipt(rule)
    assert target.register(rule,signed,now=NOW)
    assert not target.register(rule,signed,now=NOW)
    changed=replace(rule,name="changed")
    with pytest.raises(ValueError,match="IMMUTABLE_VERSION_CONFLICT"):
        target.register(changed,receipt(changed),now=NOW)

def test_sqlite_rule_store_rejects_forged_publication_receipt(tmp_path):
    target=store(tmp_path/"rules.db")
    rule=make_rule("core:L0",RuleLevel.L0)
    forged=replace(receipt(rule),signature="0"*64)
    with pytest.raises(ValueError,match="ATTESTATION_INVALID"):
        target.register(rule,forged,now=NOW)
    assert target.verify_integrity() and target.snapshot().rules==()

def test_sqlite_rule_store_detects_rule_record_and_audit_event_tampering(tmp_path):
    path=tmp_path/"rules.db"
    target=store(path)
    rule=make_rule("core:L0",RuleLevel.L0)
    target.register(rule,receipt(rule),now=NOW)
    assert target.verify_integrity()
    with sqlite3.connect(path) as db:
        db.execute("UPDATE lcse_rule_record SET rule_json=? WHERE rule_id=?",
            (json.dumps({"tampered":True}),rule.rule_id))
    assert not target.verify_integrity()
    with pytest.raises(ValueError,match="STORE_INTEGRITY_FAILED"):
        target.snapshot()

def test_sqlite_rule_store_skips_expired_rule_versions_without_treating_them_as_corruption(tmp_path):
    target=store(tmp_path/"rules.db")
    register_core(target)
    expired=make_rule("old:expired",RuleLevel.L4)
    expired=replace(expired,expires_at=(NOW+timedelta(minutes=1)).isoformat())
    target.register(expired,receipt(expired),now=NOW)
    result=target.resolve({"tenant":"tenant-store"},now=NOW+timedelta(minutes=2))
    assert result.status is RuleResolutionStatus.ACCEPTED
    assert "old:expired" not in result.applicable_rule_ids

def test_sqlite_rule_store_fails_closed_when_publication_attestation_expires(tmp_path):
    target=store(tmp_path/"rules.db")
    rule=make_rule("core:L0",RuleLevel.L0)
    target.register(rule,receipt(rule,expires=(NOW+timedelta(minutes=1)).isoformat()),now=NOW)
    result=target.resolve({"tenant":"tenant-store"},now=NOW+timedelta(minutes=2))
    assert result.status is RuleResolutionStatus.DENIED
    assert any(x.startswith("RULE_AUTHORITY_ATTESTATION_INVALID:") for x in result.unresolved)
