from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from lcse_nextgen.model import CheckStatus
from lcse_nextgen.rules import (
    HMACRuleAuthorityVerifier, RuleConflictPolicy, RuleLevel, RuleRecord,
    RuleRegistry, RuleResolutionStatus, RuleStatus, validate_rule_snapshot,
)

NOW = datetime.now(timezone.utc)
VERIFIER = HMACRuleAuthorityVerifier(b"rule-authority-key-at-least-32-bytes-long!!", "rule-authority:v1")

class Refinement:
    def __init__(self, status=CheckStatus.PASS):
        self.status = status
        self.calls = []
    def proves_tightening(self, lower_rule, higher_rule, *, now):
        self.calls.append((lower_rule.rule_id, higher_rule.rule_id))
        return self.status

class Conflict:
    def __init__(self, status=CheckStatus.PASS):
        self.status = status
        self.calls = []
    def compatible(self, left, right, *, now):
        self.calls.append((left.rule_id, right.rule_id))
        return self.status

def make_rule(rule_id, level, scope=None, *, policy=RuleConflictPolicy.DENY,
              permissions=(), created=None, effective=None, expires=""):
    created = created or (NOW-timedelta(minutes=2)).isoformat()
    effective = effective or (NOW-timedelta(minutes=1)).isoformat()
    return RuleRecord(rule_id, level, "rule "+rule_id, scope or {"tenant":"tenant-a"},
        "issuer:"+level.value, "role:"+level.value, "approval:"+rule_id,
        "source:"+rule_id, "a"*64, "1.0.0", effective, expires, policy,
        tuple(permissions), ("source-attestation",), RuleStatus.ACTIVE,
        "dsl:"+rule_id, "b"*64, "sem:1", created)

def register(registry, rule, *, issued=None, expires=None):
    receipt = VERIFIER.sign(rule, action="PUBLISH",
        issued_at=issued or (NOW-timedelta(minutes=1)).isoformat(),
        expires_at=expires or (NOW+timedelta(hours=1)).isoformat())
    assert registry.register(rule, receipt, now=NOW)
    return receipt

def base_registry(refinement=None, conflict=None):
    return RuleRegistry(authority_verifier=VERIFIER, refinement_checker=refinement,
        conflict_checker=conflict)

def add_core_rules(registry):
    for level in (RuleLevel.L0, RuleLevel.L1, RuleLevel.L2):
        register(registry, make_rule("core:"+level.value, level))

def test_rule_registry_resolves_five_level_hierarchy_only_with_formal_refinement():
    refinement = Refinement()
    registry = base_registry(refinement, Conflict())
    add_core_rules(registry)
    register(registry, make_rule("domain:payments", RuleLevel.L3,
        {"tenant":"tenant-a","domain":"payments"}))
    register(registry, make_rule("task:refund", RuleLevel.L4,
        {"tenant":"tenant-a","domain":"payments","task_type":"refund"}))
    result = registry.resolve({"tenant":"tenant-a","domain":"payments","task_type":"refund"}, now=NOW)
    assert result.status is RuleResolutionStatus.ACCEPTED
    assert len(result.applicable_rule_ids) == 5
    assert result.selected_rule_ids == tuple(sorted(result.applicable_rule_ids))
    assert ("task:refund","core:L0") in refinement.calls
    assert result.snapshot is not None and len(result.snapshot.snapshot_digest) == 64

def test_rule_registry_requires_core_levels_and_never_assumes_missing_rules():
    registry = base_registry(Refinement(), Conflict())
    register(registry, make_rule("core:L0", RuleLevel.L0))
    result = registry.resolve({"tenant":"tenant-a"}, now=NOW)
    assert result.status is RuleResolutionStatus.UNRESOLVED
    assert "REQUIRED_RULE_LEVEL_MISSING:L1" in result.unresolved
    assert "REQUIRED_RULE_LEVEL_MISSING:L2" in result.unresolved

def test_lower_level_rule_cannot_relax_higher_level_rule():
    registry = base_registry(Refinement(CheckStatus.FAIL), Conflict())
    add_core_rules(registry)
    register(registry, make_rule("domain:relax", RuleLevel.L3,
        {"tenant":"tenant-a","domain":"payments"}))
    result = registry.resolve({"tenant":"tenant-a","domain":"payments"}, now=NOW)
    assert result.status is RuleResolutionStatus.DENIED
    assert any(x.startswith("LOWER_RULE_RELAXES_HIGHER_RULE:") for x in result.unresolved)

def test_rule_registry_does_not_infer_refinement_when_checker_missing():
    registry = base_registry(None, Conflict())
    add_core_rules(registry)
    register(registry, make_rule("domain:no-checker", RuleLevel.L3,
        {"tenant":"tenant-a","domain":"payments"}))
    result = registry.resolve({"tenant":"tenant-a","domain":"payments"}, now=NOW)
    assert result.status is RuleResolutionStatus.UNRESOLVED
    assert any(x.startswith("RULE_REFINEMENT_CHECKER_REQUIRED:") for x in result.unresolved)

def test_lower_level_rule_with_broader_scope_is_not_allowed_to_relax_higher_scope():
    registry = base_registry(Refinement(), Conflict())
    for level in (RuleLevel.L0, RuleLevel.L1, RuleLevel.L2):
        register(registry, make_rule("scoped:"+level.value, level,
            {"tenant":"tenant-a","domain":"payments"}))
    register(registry, make_rule("broad:domain", RuleLevel.L3, {"tenant":"tenant-a"}))
    result = registry.resolve({"tenant":"tenant-a","domain":"payments"}, now=NOW)
    assert result.status is RuleResolutionStatus.UNRESOLVED
    assert any(x.startswith("LOWER_RULE_SCOPE_NOT_NARROWER:") for x in result.unresolved)

def test_same_level_conflict_deny_is_default_fail_closed():
    registry = base_registry(Refinement(), Conflict(CheckStatus.FAIL))
    add_core_rules(registry)
    register(registry, make_rule("domain:one", RuleLevel.L3,
        {"tenant":"tenant-a","domain":"payments"}))
    register(registry, make_rule("domain:two", RuleLevel.L3,
        {"tenant":"tenant-a","domain":"payments"}))
    result = registry.resolve({"tenant":"tenant-a","domain":"payments"}, now=NOW)
    assert result.status is RuleResolutionStatus.DENIED
    assert result.conflicts == (("domain:one","domain:two"),)

def test_same_level_most_specific_conflict_policy_selects_narrowest_rule():
    registry = base_registry(Refinement(), Conflict(CheckStatus.FAIL))
    add_core_rules(registry)
    register(registry, make_rule("domain:wide", RuleLevel.L3,
        {"tenant":"tenant-a"}, policy=RuleConflictPolicy.MOST_SPECIFIC))
    register(registry, make_rule("domain:narrow", RuleLevel.L3,
        {"tenant":"tenant-a","domain":"payments"}, policy=RuleConflictPolicy.MOST_SPECIFIC))
    result = registry.resolve({"tenant":"tenant-a","domain":"payments"}, now=NOW)
    assert result.status is RuleResolutionStatus.ACCEPTED
    assert "domain:narrow" in result.selected_rule_ids
    assert "domain:wide" not in result.selected_rule_ids
    assert result.conflicts == (("domain:narrow","domain:wide"),)

def test_rule_publication_requires_signed_authority_and_immutable_version():
    registry = base_registry(Refinement(), Conflict())
    rule = make_rule("rule:immutable", RuleLevel.L0)
    receipt = VERIFIER.sign(rule, action="PUBLISH",
        issued_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=(NOW+timedelta(hours=1)).isoformat())
    with pytest.raises(ValueError, match="ATTESTATION_INVALID"):
        registry.register(rule, replace(receipt, signature="0"*64), now=NOW)
    assert registry.register(rule, receipt, now=NOW)
    assert not registry.register(rule, receipt, now=NOW)
    changed = replace(rule, name="tampered")
    changed_receipt = VERIFIER.sign(changed, action="PUBLISH",
        issued_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=(NOW+timedelta(hours=1)).isoformat())
    with pytest.raises(ValueError, match="VERSION_CONFLICT"):
        registry.register(changed, changed_receipt, now=NOW)

def test_rule_registration_rejects_lower_level_modification_of_higher_tier():
    registry = base_registry(Refinement(), Conflict())
    invalid = make_rule("rule:illicit", RuleLevel.L4, permissions=(RuleLevel.L0,))
    receipt = VERIFIER.sign(invalid, action="PUBLISH",
        issued_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=(NOW+timedelta(hours=1)).isoformat())
    with pytest.raises(ValueError, match="LOWER_LEVEL_CANNOT_MODIFY_HIGHER_LEVEL"):
        registry.register(invalid, receipt, now=NOW)

def test_expired_authority_receipt_invalidates_rule_resolution():
    registry = base_registry(Refinement(), Conflict())
    for level in (RuleLevel.L0, RuleLevel.L1, RuleLevel.L2):
        rule = make_rule("expired:"+level.value, level)
        register(registry, rule, expires=(NOW+timedelta(minutes=1)).isoformat())
    later = NOW+timedelta(minutes=2)
    result = registry.resolve({"tenant":"tenant-a"}, now=later)
    assert result.status is RuleResolutionStatus.DENIED
    assert any(x.startswith("RULE_AUTHORITY_ATTESTATION_INVALID:") for x in result.unresolved)

def test_rule_snapshot_digest_binds_selected_rules_and_scope():
    registry = base_registry(Refinement(), Conflict())
    add_core_rules(registry)
    result = registry.resolve({"tenant":"tenant-a"}, now=NOW)
    assert result.snapshot is not None and validate_rule_snapshot(result.snapshot)
    tampered = replace(result.snapshot, selected_rule_ids=("core:L0",))
    assert not validate_rule_snapshot(tampered)
    wrong_scope = replace(result.snapshot, scope_context=(("tenant","tenant-b"),))
    assert not validate_rule_snapshot(wrong_scope)

def test_future_effective_rule_is_published_but_not_resolved_early():
    registry = base_registry(Refinement(), Conflict())
    add_core_rules(registry)
    future = make_rule("future:domain", RuleLevel.L3,
        {"tenant":"tenant-a","domain":"payments"},
        effective=(NOW+timedelta(hours=1)).isoformat())
    register(registry, future)
    result = registry.resolve({"tenant":"tenant-a","domain":"payments"}, now=NOW)
    assert result.status is RuleResolutionStatus.ACCEPTED
    assert "future:domain" not in result.applicable_rule_ids
