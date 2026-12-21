from dataclasses import replace
from datetime import datetime,timedelta,timezone

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.finite_rule_logic import (
    FiniteDomainRuleLogicChecker,InMemoryRuleExpressionProvider,RuleExpressionDocument,
    rule_expression_digest,
)
from lcse_nextgen.model import CheckStatus
from lcse_nextgen.rules import (
    HMACRuleAuthorityVerifier,RuleConflictPolicy,RuleLevel,RuleRecord,RuleRegistry,
    RuleResolutionStatus,RuleStatus,
)

NOW=datetime.now(timezone.utc)
DOMAINS=(("amount",(0,50,100,200)),("region",("EU","US")))

def document(ref,condition,effect="ALLOW",domains=DOMAINS):
    return RuleExpressionDocument("finite-rule/1",domains,condition,effect)

def record(rule_id,level,doc,ref=None):
    return RuleRecord(rule_id,level,rule_id,{"tenant":"tenant-a"},"issuer:finite","role:rules",
        "approval:"+rule_id,"source:"+rule_id,"a"*64,"1.0.0",
        (NOW-timedelta(minutes=2)).isoformat(),"",RuleConflictPolicy.DENY,(),
        ("source-attestation",),RuleStatus.ACTIVE,ref or "expr:"+rule_id,
        rule_expression_digest(doc),"finite-rule/1",(NOW-timedelta(minutes=3)).isoformat())

def test_finite_checker_proves_lower_rule_is_strictly_tighter():
    higher_doc=document("higher",{"op":"gt","field":"amount","value":50})
    lower_doc=document("lower",{"op":"and","args":[
        {"op":"gt","field":"amount","value":100},{"op":"eq","field":"region","value":"EU"}]})
    provider=InMemoryRuleExpressionProvider({"expr:higher":higher_doc,"expr:lower":lower_doc})
    checker=FiniteDomainRuleLogicChecker(provider)
    assert checker.proves_tightening(record("lower",RuleLevel.L3,lower_doc),
        record("higher",RuleLevel.L2,higher_doc),now=NOW) is CheckStatus.PASS

def test_finite_checker_finds_counterexample_and_rejects_vacuous_unsatisfiable_lower_rule():
    higher_doc=document("higher",{"op":"gt","field":"amount","value":100})
    weaker_doc=document("lower",{"op":"gt","field":"amount","value":50})
    impossible_doc=document("impossible",{"op":"gt","field":"amount","value":200})
    provider=InMemoryRuleExpressionProvider({"expr:higher":higher_doc,
        "expr:lower":weaker_doc,"expr:impossible":impossible_doc})
    checker=FiniteDomainRuleLogicChecker(provider)
    assert checker.proves_tightening(record("lower",RuleLevel.L3,weaker_doc),
        record("higher",RuleLevel.L2,higher_doc),now=NOW) is CheckStatus.FAIL
    assert checker.proves_tightening(record("impossible",RuleLevel.L3,impossible_doc),
        record("higher",RuleLevel.L2,higher_doc),now=NOW) is CheckStatus.FAIL

def test_finite_checker_detects_conflicting_overlapping_effects():
    allow=document("allow",{"op":"eq","field":"region","value":"EU"},"ALLOW")
    deny=document("deny",{"op":"and","args":[
        {"op":"eq","field":"region","value":"EU"},{"op":"gt","field":"amount","value":100}]},"DENY")
    provider=InMemoryRuleExpressionProvider({"expr:allow":allow,"expr:deny":deny})
    checker=FiniteDomainRuleLogicChecker(provider)
    assert checker.compatible(record("allow",RuleLevel.L3,allow),
        record("deny",RuleLevel.L3,deny),now=NOW) is CheckStatus.FAIL

def test_finite_checker_accepts_disjoint_conditions_and_identical_effects():
    eu=document("eu",{"op":"eq","field":"region","value":"EU"},"ALLOW")
    us=document("us",{"op":"eq","field":"region","value":"US"},"DENY")
    same=document("same",{"op":"gt","field":"amount","value":100},"ALLOW")
    provider=InMemoryRuleExpressionProvider({"expr:eu":eu,"expr:us":us,"expr:same":same})
    checker=FiniteDomainRuleLogicChecker(provider)
    assert checker.compatible(record("eu",RuleLevel.L3,eu),record("us",RuleLevel.L3,us),now=NOW) is CheckStatus.PASS
    assert checker.compatible(record("eu",RuleLevel.L3,eu),record("same",RuleLevel.L3,same),now=NOW) is CheckStatus.PASS

def test_finite_checker_returns_unknown_for_open_or_oversized_domains_and_missing_documents():
    high=document("high",{"op":"const","value":True})
    huge=RuleExpressionDocument("finite-rule/1",(("x",tuple(range(1000))),),
        {"op":"eq","field":"x","value":1},"ALLOW")
    provider=InMemoryRuleExpressionProvider({"expr:high":high,"expr:huge":huge})
    checker=FiniteDomainRuleLogicChecker(provider,max_assignments=10)
    assert checker.proves_tightening(record("missing",RuleLevel.L3,high,ref="expr:missing"),
        record("high",RuleLevel.L2,high),now=NOW) is CheckStatus.UNKNOWN
    assert checker.proves_tightening(record("huge",RuleLevel.L3,huge),
        record("huge",RuleLevel.L2,huge),now=NOW) is CheckStatus.UNKNOWN

def test_finite_checker_rejects_expression_hash_tampering_and_domain_mismatch():
    higher=document("higher",{"op":"const","value":True})
    other=document("other",{"op":"const","value":True},
        domains=(("amount",(0,1)),("region",("EU","US"))))
    provider=InMemoryRuleExpressionProvider({"expr:higher":higher,"expr:other":other})
    checker=FiniteDomainRuleLogicChecker(provider)
    bad=replace(record("higher",RuleLevel.L2,higher),formal_expression_hash="0"*64)
    assert checker.proves_tightening(record("other",RuleLevel.L3,other),bad,now=NOW) is CheckStatus.FAIL
    assert checker.proves_tightening(record("other",RuleLevel.L3,other),
        record("higher",RuleLevel.L2,higher),now=NOW) is CheckStatus.UNKNOWN

def test_real_finite_checker_is_usable_as_rule_registry_refinement_and_conflict_checker():
    provider=InMemoryRuleExpressionProvider()
    verifier=HMACRuleAuthorityVerifier(b"finite-rule-authority-key-at-least-32-bytes!!","finite-rule:v1")
    checker=FiniteDomainRuleLogicChecker(provider)
    registry=RuleRegistry(authority_verifier=verifier,refinement_checker=checker,conflict_checker=checker)
    base_doc=document("base",{"op":"const","value":True},"ALLOW")
    narrow_doc=document("narrow",{"op":"gt","field":"amount","value":100},"ALLOW")
    for doc,rule_id,level in ((base_doc,"core:L0",RuleLevel.L0),
        (base_doc,"core:L1",RuleLevel.L1),(base_doc,"core:L2",RuleLevel.L2),
        (narrow_doc,"domain:L3",RuleLevel.L3)):
        ref="expr:"+rule_id
        provider.register(ref,doc)
        item=record(rule_id,level,doc,ref=ref)
        receipt=verifier.sign(item,action="PUBLISH",
            issued_at=(NOW-timedelta(minutes=2)).isoformat(),
            expires_at=(NOW+timedelta(hours=1)).isoformat())
        registry.register(item,receipt,now=NOW)
    result=registry.resolve({"tenant":"tenant-a"},now=NOW)
    assert result.status is RuleResolutionStatus.ACCEPTED
    assert "domain:L3" in result.selected_rule_ids

def test_finite_refinement_does_not_infer_effect_ordering_and_rejects_string_order():
    higher=document("higher",{"op":"gt","field":"amount","value":50},"ALLOW")
    lower=document("lower",{"op":"gt","field":"amount","value":100},"DENY")
    provider=InMemoryRuleExpressionProvider({"expr:higher":higher,"expr:lower":lower})
    checker=FiniteDomainRuleLogicChecker(provider)
    assert checker.proves_tightening(record("lower",RuleLevel.L3,lower),
        record("higher",RuleLevel.L2,higher),now=NOW) is CheckStatus.UNKNOWN
    string_order=RuleExpressionDocument("finite-rule/1",(("region",("EU","US")),),
        {"op":"lt","field":"region","value":"US"},"ALLOW")
    provider.register("expr:string-order",string_order)
    assert checker._resolve(record("string-order",RuleLevel.L3,string_order))[2] is CheckStatus.FAIL


def test_finite_checker_evaluates_one_instance_only_inside_declared_domain():
    doc = document("instance", {"op": "and", "args": [
        {"op": "gt", "field": "amount", "value": 100},
        {"op": "eq", "field": "region", "value": "EU"},
    ]}, effect="ALLOW")
    provider = InMemoryRuleExpressionProvider({"expr:instance": doc})
    checker = FiniteDomainRuleLogicChecker(provider)
    rule = record("instance", RuleLevel.L3, doc)
    assert checker.evaluate_instance(
        rule, {"amount": 200, "region": "EU"}, expected_effect="ALLOW", now=NOW,
    ) is CheckStatus.PASS
    assert checker.evaluate_instance(
        rule, {"amount": 50, "region": "EU"}, expected_effect="ALLOW", now=NOW,
    ) is CheckStatus.FAIL
    assert checker.evaluate_instance(
        rule, {"amount": 200, "region": "US"}, expected_effect="ALLOW", now=NOW,
    ) is CheckStatus.FAIL
    assert checker.evaluate_instance(
        rule, {"amount": 201, "region": "EU"}, expected_effect="ALLOW", now=NOW,
    ) is CheckStatus.UNKNOWN
    assert checker.evaluate_instance(
        rule, {"amount": 200}, expected_effect="ALLOW", now=NOW,
    ) is CheckStatus.UNKNOWN
    assert checker.evaluate_instance(
        rule, {"amount": 200, "region": "EU"}, expected_effect="DENY", now=NOW,
    ) is CheckStatus.FAIL


def test_finite_checker_instance_evaluation_fails_closed_for_inactive_or_expired_rules():
    doc = document("instance-status", {"op": "const", "value": True})
    provider = InMemoryRuleExpressionProvider({"expr:instance-status": doc})
    checker = FiniteDomainRuleLogicChecker(provider)
    rule = record("instance-status", RuleLevel.L3, doc)
    inactive = replace(rule, status=RuleStatus.SUSPENDED)
    expired = replace(rule, expires_at=(NOW - timedelta(seconds=1)).isoformat())
    assignment = {"amount": 100, "region": "EU"}
    assert checker.evaluate_instance(inactive, assignment, now=NOW) is CheckStatus.UNKNOWN
    assert checker.evaluate_instance(expired, assignment, now=NOW) is CheckStatus.UNKNOWN
