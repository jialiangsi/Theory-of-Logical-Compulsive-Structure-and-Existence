from dataclasses import replace
import json
import sqlite3

import pytest

from lcse_nextgen.finite_rule_logic import (
    FiniteDomainRuleLogicChecker,RuleExpressionDocument,rule_expression_digest,
)
from lcse_nextgen.model import CheckStatus
from lcse_nextgen.rules import RuleLevel,RuleRecord,RuleConflictPolicy,RuleStatus
from lcse_nextgen.rule_expression_store import SQLiteRuleExpressionStore

DOMAINS=(("amount",(0,50,100,200)),)
def document(condition,effect="ALLOW"):
    return RuleExpressionDocument("finite-rule/1",DOMAINS,condition,effect)
def rule(doc,ref="expr:sqlite"):
    return RuleRecord("rule:sqlite",RuleLevel.L3,"SQLite rule",{"tenant":"tenant-a"},
        "issuer","role","approval","source","a"*64,"1.0.0","2026-01-01T00:00:00+00:00","",
        RuleConflictPolicy.DENY,(),("source",),RuleStatus.ACTIVE,ref,
        rule_expression_digest(doc),"finite-rule/1","2025-12-31T00:00:00+00:00")

def test_sqlite_rule_expression_store_persists_immutable_document(tmp_path):
    target=SQLiteRuleExpressionStore(tmp_path/"expressions.db")
    doc=document({"op":"gt","field":"amount","value":50})
    assert target.register("expr:sqlite",doc)
    assert not target.register("expr:sqlite",doc)
    reopened=SQLiteRuleExpressionStore(tmp_path/"expressions.db")
    assert reopened.resolve("expr:sqlite")==doc
    assert reopened.verify_integrity()
    assert reopened.snapshot().expression_refs==("expr:sqlite",)

def test_sqlite_rule_expression_store_rejects_ref_rewrite_and_detects_tampering(tmp_path):
    path=tmp_path/"expressions.db";target=SQLiteRuleExpressionStore(path)
    doc=document({"op":"gt","field":"amount","value":50})
    target.register("expr:sqlite",doc)
    changed=document({"op":"gt","field":"amount","value":100})
    with pytest.raises(ValueError,match="REF_IMMUTABLE"):
        target.register("expr:sqlite",changed)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE lcse_rule_expression SET document_json=? WHERE expression_ref=?",
            (json.dumps({"tampered":True}),"expr:sqlite"))
    assert not target.verify_integrity()
    assert target.resolve("expr:sqlite") is None

def test_finite_rule_checker_can_use_persistent_expression_provider(tmp_path):
    target=SQLiteRuleExpressionStore(tmp_path/"expressions.db")
    higher=document({"op":"gt","field":"amount","value":50})
    lower=document({"op":"gt","field":"amount","value":100})
    target.register("expr:higher",higher);target.register("expr:lower",lower)
    checker=FiniteDomainRuleLogicChecker(target)
    assert checker.proves_tightening(rule(lower,"expr:lower"),rule(higher,"expr:higher")) is CheckStatus.PASS
    assert checker.proves_tightening(rule(higher,"expr:higher"),rule(lower,"expr:lower")) is CheckStatus.FAIL


def test_sqlite_rule_expression_store_round_trips_finite_rule_v2(tmp_path):
    from lcse_nextgen.finite_rule_v2 import (
        FiniteRuleExpressionV2, FiniteRuleInputSlotV2,
        FiniteRuleOutputBindingV2, finite_rule_v2_digest,
    )
    path = tmp_path / "expressions-v2.db"
    target = SQLiteRuleExpressionStore(path)
    document = FiniteRuleExpressionV2(
        "finite-rule/2",
        (FiniteRuleInputSlotV2("slot:source", "ALLOW"),),
        (("amount", (0, 100)),),
        {"op": "input", "slot_ref": "slot:source", "path": "structure_ref"},
        (FiniteRuleOutputBindingV2(
            "amount", {"op": "input", "slot_ref": "slot:source", "path": "assignment.amount"},
        ),),
        {"op": "gt", "field": "amount", "value": 0},
        "ALLOW",
    )
    assert target.register("expr:v2", document)
    assert not target.register("expr:v2", document)
    reopened = SQLiteRuleExpressionStore(path)
    assert reopened.resolve("expr:v2") == document
    assert reopened.verify_integrity()
    assert finite_rule_v2_digest(reopened.resolve("expr:v2")) == finite_rule_v2_digest(document)


def test_sqlite_rule_expression_store_round_trips_finite_rule_v3(tmp_path):
    from lcse_nextgen.finite_rule_v2 import (
        FiniteRuleExpressionV3, FiniteRuleInputSlotV3,
        FiniteRuleOutputBindingV3, finite_rule_v3_digest,
    )
    target = SQLiteRuleExpressionStore(tmp_path / "expressions-v3.db")
    document = FiniteRuleExpressionV3(
        "finite-rule/3",
        (FiniteRuleInputSlotV3("slot:proof", required_proof_reference_source_kinds=("P_ID_RECEIPT",),
                               required_structure_refs=("structure:proof-reference",), optional=True),),
        (("condition_gate", (True,)),),
        {"op": "const", "value": "structure:proof-group"},
        (
            FiniteRuleOutputBindingV3("condition_gate", "boolean", {"op": "const", "value": True}),
            FiniteRuleOutputBindingV3("member_proof_refs", "string_list",
                                      {"op": "union", "path": "assignment.member_proof_refs"}),
        ),
        {"op": "eq", "field": "condition_gate", "value": True},
        "ECOLOGICAL_PROOF_REFERENCE_GROUP:PROVEN",
    )
    assert target.register("expr:v3", document)
    assert not target.register("expr:v3", document)
    reopened = SQLiteRuleExpressionStore(tmp_path / "expressions-v3.db")
    assert reopened.resolve("expr:v3") == document
    assert reopened.resolve("expr:v3").input_slots[0].optional is True
    assert reopened.verify_integrity()
    assert finite_rule_v3_digest(reopened.resolve("expr:v3")) == finite_rule_v3_digest(document)
