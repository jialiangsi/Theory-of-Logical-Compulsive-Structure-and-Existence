"""Versioned five-level rule governance with attested publication and fail-closed resolution.

L0-L4 are semantic authority tiers, not a numeric score. The resolver never
infers refinement from names or prose: lower-level rules require an injected
formal refinement checker against every applicable higher-level rule.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from enum import Enum
import hashlib
import hmac
import json
from typing import Any, Mapping, Protocol


from .eag_ps import digest
from .model import CheckStatus


class RuleLevel(str, Enum):
    L0 = "L0"
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"
    L4 = "L4"


RULE_LEVEL_ORDER = (RuleLevel.L0, RuleLevel.L1, RuleLevel.L2, RuleLevel.L3, RuleLevel.L4)


class RuleStatus(str, Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


class RuleConflictPolicy(str, Enum):
    DENY = "DENY"
    REQUIRE_HUMAN = "REQUIRE_HUMAN"
    MOST_SPECIFIC = "MOST_SPECIFIC"
    LATEST_AUTHORIZED = "LATEST_AUTHORIZED"


class RuleResolutionStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    DENIED = "DENIED"
    REQUIRES_HUMAN = "REQUIRES_HUMAN"
    UNRESOLVED = "UNRESOLVED"
    CONFLICT = "CONFLICT"


class _FrozenDict(dict):
    def _immutable(self, *args, **kwargs):
        raise TypeError("RULE_SCOPE_IMMUTABLE")
    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = __ior__ = _immutable


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False)


def _rule_body(rule: "RuleRecord") -> dict[str, Any]:
    return {
        "rule_id": rule.rule_id, "rule_level": rule.rule_level.value, "name": rule.name,
        "scope": dict(rule.scope), "issuer": rule.issuer, "role": rule.role,
        "approval_ref": rule.approval_ref, "source_ref": rule.source_ref,
        "source_content_hash": rule.source_content_hash, "version": rule.version,
        "effective_at": rule.effective_at, "expires_at": rule.expires_at,
        "conflict_policy": rule.conflict_policy.value,
        "modification_permissions": [x.value for x in rule.modification_permissions],
        "evidence_requirements": list(rule.evidence_requirements),
        "status": rule.status.value, "formal_expression_ref": rule.formal_expression_ref,
        "formal_expression_hash": rule.formal_expression_hash,
        "semantic_version": rule.semantic_version, "created_at": rule.created_at,
    }


@dataclass(frozen=True)
class RuleRecord:
    rule_id: str
    rule_level: RuleLevel
    name: str
    scope: Mapping[str, str]
    issuer: str
    role: str
    approval_ref: str
    source_ref: str
    source_content_hash: str
    version: str
    effective_at: str
    expires_at: str
    conflict_policy: RuleConflictPolicy
    modification_permissions: tuple[RuleLevel, ...]
    evidence_requirements: tuple[str, ...]
    status: RuleStatus
    formal_expression_ref: str
    formal_expression_hash: str
    semantic_version: str
    created_at: str


@dataclass(frozen=True)
class RulePublicationReceipt:
    rule_id: str
    rule_version: str
    rule_digest: str
    issuer: str
    role: str
    approval_ref: str
    action: str
    issued_at: str
    expires_at: str
    verifier_id: str
    signature: str


class RuleAuthorityVerifier(Protocol):
    def verify(self, receipt: RulePublicationReceipt, rule: RuleRecord, *, now: datetime) -> bool: ...


class HMACRuleAuthorityVerifier:
    """Reference signer only. Production authority keys must be KMS/HSM-managed."""

    def __init__(self, key: bytes, verifier_id: str):
        if not isinstance(key, bytes) or len(key) < 32 or not verifier_id:
            raise ValueError("RULE_AUTHORITY_KEY_OR_ID_INVALID")
        self._key = key
        self.verifier_id = verifier_id

    @staticmethod
    def _body(rule_id: str, rule_version: str, rule_digest: str, issuer: str,
              role: str, approval_ref: str, action: str, issued_at: str,
              expires_at: str, verifier_id: str) -> dict[str, str]:
        return {"rule_id": rule_id, "rule_version": rule_version, "rule_digest": rule_digest,
            "issuer": issuer, "role": role, "approval_ref": approval_ref, "action": action,
            "issued_at": issued_at, "expires_at": expires_at, "verifier_id": verifier_id}

    def sign(self, rule: RuleRecord, *, action: str, issued_at: str,
             expires_at: str) -> RulePublicationReceipt:
        if action not in {"PUBLISH", "SUSPEND", "REVOKE"}:
            raise ValueError("RULE_PUBLICATION_ACTION_INVALID")
        body = self._body(rule.rule_id, rule.version, digest(_rule_body(rule)), rule.issuer,
            rule.role, rule.approval_ref, action, issued_at, expires_at, self.verifier_id)
        signature = hmac.new(self._key, _canonical(body).encode("utf-8"), hashlib.sha256).hexdigest()
        return RulePublicationReceipt(rule.rule_id, rule.version, body["rule_digest"], rule.issuer,
            rule.role, rule.approval_ref, action, issued_at, expires_at, self.verifier_id, signature)

    def verify(self, receipt: RulePublicationReceipt, rule: RuleRecord, *, now: datetime) -> bool:
        if not isinstance(receipt, RulePublicationReceipt) or not isinstance(rule, RuleRecord):
            return False
        if now.tzinfo is None or receipt.verifier_id != self.verifier_id or receipt.action != "PUBLISH":
            return False
        if (receipt.rule_id, receipt.rule_version, receipt.rule_digest, receipt.issuer,
            receipt.role, receipt.approval_ref) != (
            rule.rule_id, rule.version, digest(_rule_body(rule)), rule.issuer, rule.role, rule.approval_ref):
            return False
        try:
            issued = datetime.fromisoformat(receipt.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(receipt.expires_at.replace("Z", "+00:00"))
            created = _aware(rule.created_at)
            current = now.astimezone(timezone.utc)
            if issued.tzinfo is None or expires.tzinfo is None or issued < created or issued > current or expires <= current or expires <= issued:
                return False
            body = self._body(receipt.rule_id, receipt.rule_version, receipt.rule_digest,
                receipt.issuer, receipt.role, receipt.approval_ref, receipt.action,
                receipt.issued_at, receipt.expires_at, receipt.verifier_id)
            expected = hmac.new(self._key, _canonical(body).encode("utf-8"), hashlib.sha256).hexdigest()
            return hmac.compare_digest(expected, receipt.signature)
        except (TypeError, ValueError, AttributeError):
            return False


    def verify_transition(
        self, receipt: RulePublicationReceipt, rule: RuleRecord, *, now: datetime,
    ) -> bool:
        """Verify historical publication, suspension or revocation attestation."""
        if (
            not isinstance(receipt, RulePublicationReceipt)
            or not isinstance(rule, RuleRecord)
            or not isinstance(now, datetime) or now.tzinfo is None
            or receipt.verifier_id != self.verifier_id
            or receipt.action not in {"PUBLISH", "SUSPEND", "REVOKE"}
        ):
            return False
        if (receipt.rule_id, receipt.rule_version, receipt.rule_digest, receipt.issuer,
            receipt.role, receipt.approval_ref) != (
            rule.rule_id, rule.version, digest(_rule_body(rule)), rule.issuer,
            rule.role, rule.approval_ref,
        ):
            return False
        try:
            issued = datetime.fromisoformat(receipt.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(receipt.expires_at.replace("Z", "+00:00"))
            created = _aware(rule.created_at)
            current = now.astimezone(timezone.utc)
            if (
                issued.tzinfo is None or expires.tzinfo is None
                or issued < created or issued > current or expires <= issued
            ):
                return False
            body = self._body(
                receipt.rule_id, receipt.rule_version, receipt.rule_digest,
                receipt.issuer, receipt.role, receipt.approval_ref, receipt.action,
                receipt.issued_at, receipt.expires_at, receipt.verifier_id,
            )
            expected = hmac.new(
                self._key, _canonical(body).encode("utf-8"), hashlib.sha256,
            ).hexdigest()
            return hmac.compare_digest(expected, receipt.signature)
        except (TypeError, ValueError, AttributeError):
            return False


class RuleRefinementChecker(Protocol):
    def proves_tightening(self, lower_rule: RuleRecord, higher_rule: RuleRecord,
                          *, now: datetime) -> CheckStatus: ...


class RuleConflictChecker(Protocol):
    def compatible(self, left: RuleRecord, right: RuleRecord, *, now: datetime) -> CheckStatus: ...


@dataclass(frozen=True)
class RuleSnapshot:
    rules: tuple[RuleRecord, ...]
    receipt_digests: tuple[str, ...]
    scope_context: tuple[tuple[str, str], ...]
    snapshot_digest: str
    resolved_at: str
    selected_rule_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class RuleResolution:
    status: RuleResolutionStatus
    snapshot: RuleSnapshot | None
    applicable_rule_ids: tuple[str, ...]
    selected_rule_ids: tuple[str, ...]
    refinement_proofs: tuple[tuple[str, str], ...]
    conflicts: tuple[tuple[str, str], ...]
    unresolved: tuple[str, ...]
    requires_human: bool


def _aware(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("RULE_TIMESTAMP_MUST_BE_AWARE")
    return result.astimezone(timezone.utc)


def validate_rule_snapshot(snapshot: RuleSnapshot) -> bool:
    if not isinstance(snapshot, RuleSnapshot):
        return False
    try:
        if (not isinstance(snapshot.rules, tuple) or not isinstance(snapshot.receipt_digests, tuple)
            or not isinstance(snapshot.selected_rule_ids, tuple)
            or len(snapshot.rules) != len(snapshot.receipt_digests)
            or not snapshot.rules or not snapshot.selected_rule_ids):
            return False
        rule_ids = [rule.rule_id for rule in snapshot.rules]
        if len(rule_ids) != len(set(rule_ids)):
            return False
        if not set(snapshot.selected_rule_ids).issubset(set(rule_ids)):
            return False
        if snapshot.selected_rule_ids != tuple(sorted(set(snapshot.selected_rule_ids))):
            return False
        if snapshot.scope_context != tuple(sorted(set(snapshot.scope_context))):
            return False
        if any(not isinstance(x, str) or len(x) != 64 or any(ch not in "0123456789abcdef" for ch in x)
            for x in snapshot.receipt_digests):
            return False
        resolved = _aware(snapshot.resolved_at)
        body = {"rules": [_rule_body(x) for x in snapshot.rules],
            "receipt_digests": list(snapshot.receipt_digests),
            "scope_context": list(snapshot.scope_context),
            "resolved_at": resolved.isoformat(),
            "selected_rule_ids": list(snapshot.selected_rule_ids)}
        return digest(body) == snapshot.snapshot_digest
    except (TypeError, ValueError, KeyError, AttributeError):
        return False


def _scope_matches(rule_scope: Mapping[str, str], context: Mapping[str, str]) -> bool:
    return all(context.get(key) == value for key, value in rule_scope.items())


def _scope_is_at_least_as_specific(lower: RuleRecord, higher: RuleRecord) -> bool:
    return len(lower.scope) >= len(higher.scope) and all(
        lower.scope.get(key) == value for key, value in higher.scope.items()
    )


class RuleRegistry:
    def __init__(self, *, authority_verifier: RuleAuthorityVerifier,
                 refinement_checker: RuleRefinementChecker | None,
                 conflict_checker: RuleConflictChecker | None,
                 required_levels: tuple[RuleLevel, ...] = (RuleLevel.L0, RuleLevel.L1, RuleLevel.L2)):
        self.authority_verifier = authority_verifier
        self.refinement_checker = refinement_checker
        self.conflict_checker = conflict_checker
        if not isinstance(required_levels, tuple) or any(not isinstance(x, RuleLevel) for x in required_levels):
            raise ValueError("RULE_REQUIRED_LEVELS_INVALID")
        self.required_levels = tuple(dict.fromkeys(required_levels))
        self._records: dict[tuple[str, str], tuple[RuleRecord, RulePublicationReceipt]] = {}

    @staticmethod
    def _validate_record(rule: RuleRecord) -> None:
        if not isinstance(rule, RuleRecord):
            raise TypeError("RULE_RECORD_REQUIRED")
        if (not isinstance(rule.rule_level, RuleLevel) or not isinstance(rule.status, RuleStatus)
            or not isinstance(rule.conflict_policy, RuleConflictPolicy)):
            raise ValueError("RULE_ENUM_FIELDS_INVALID")
        required = (rule.rule_id, rule.name, rule.issuer, rule.role, rule.approval_ref,
            rule.source_ref, rule.version, rule.effective_at, rule.formal_expression_ref,
            rule.semantic_version, rule.created_at)
        if any(not isinstance(x, str) or not x.strip() for x in required):
            raise ValueError("RULE_REQUIRED_FIELDS_MISSING")
        if not isinstance(rule.scope, Mapping) or any(
            not isinstance(k, str) or not k.strip() or not isinstance(v, str) or not v.strip()
            for k, v in rule.scope.items()
        ):
            raise ValueError("RULE_SCOPE_INVALID")
        if not isinstance(rule.source_content_hash, str) or len(rule.source_content_hash) != 64:
            raise ValueError("RULE_SOURCE_HASH_INVALID")
        if any(ch not in "0123456789abcdef" for ch in rule.source_content_hash):
            raise ValueError("RULE_SOURCE_HASH_INVALID")
        if not isinstance(rule.formal_expression_hash, str) or len(rule.formal_expression_hash) != 64:
            raise ValueError("RULE_FORMAL_HASH_INVALID")
        if any(ch not in "0123456789abcdef" for ch in rule.formal_expression_hash):
            raise ValueError("RULE_FORMAL_HASH_INVALID")
        if not isinstance(rule.modification_permissions, tuple) or any(
            not isinstance(x, RuleLevel) for x in rule.modification_permissions
        ):
            raise ValueError("RULE_MODIFICATION_PERMISSIONS_INVALID")
        if not isinstance(rule.evidence_requirements, tuple) or any(
            not isinstance(x, str) or not x.strip() for x in rule.evidence_requirements
        ):
            raise ValueError("RULE_EVIDENCE_REQUIREMENTS_INVALID")
        if len(set(rule.modification_permissions)) != len(rule.modification_permissions):
            raise ValueError("RULE_MODIFICATION_PERMISSIONS_DUPLICATE")
        if len(set(rule.evidence_requirements)) != len(rule.evidence_requirements):
            raise ValueError("RULE_EVIDENCE_REQUIREMENTS_DUPLICATE")
        level_index = RULE_LEVEL_ORDER.index(rule.rule_level)
        if any(RULE_LEVEL_ORDER.index(target) < level_index for target in rule.modification_permissions):
            raise ValueError("RULE_LOWER_LEVEL_CANNOT_MODIFY_HIGHER_LEVEL")
        effective = _aware(rule.effective_at)
        if rule.expires_at:
            if _aware(rule.expires_at) <= effective:
                raise ValueError("RULE_EFFECTIVE_WINDOW_INVALID")
        if _aware(rule.created_at) > effective:
            raise ValueError("RULE_CREATED_AFTER_EFFECTIVE_TIME")
        if rule.status is not RuleStatus.ACTIVE:
            raise ValueError("RULE_NOT_ACTIVE_FOR_PUBLICATION")

    def register(self, rule: RuleRecord, receipt: RulePublicationReceipt, *, now: datetime) -> bool:
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("RULE_REGISTRATION_TIME_INVALID")
        self._validate_record(rule)
        if self.authority_verifier is None or not self.authority_verifier.verify(receipt, rule, now=now):
            raise ValueError("RULE_AUTHORITY_ATTESTATION_INVALID")
        if rule.expires_at and _aware(rule.expires_at) <= now.astimezone(timezone.utc):
            raise ValueError("RULE_EXPIRED")
        key = (rule.rule_id, rule.version)
        raw = replace(rule, scope=_FrozenDict(dict(rule.scope)))
        if key in self._records:
            old, old_receipt = self._records[key]
            if digest(_rule_body(old)) != digest(_rule_body(raw)) or old_receipt != receipt:
                raise ValueError("RULE_IMMUTABLE_VERSION_CONFLICT")
            return False
        for existing, _ in self._records.values():
            if existing.rule_id == rule.rule_id:
                old_start = _aware(existing.effective_at)
                old_end = _aware(existing.expires_at) if existing.expires_at else None
                new_start = _aware(rule.effective_at)
                new_end = _aware(rule.expires_at) if rule.expires_at else None
                overlaps = (old_end is None or new_start < old_end) and (new_end is None or old_start < new_end)
                if overlaps:
                    raise ValueError("RULE_ACTIVE_VERSION_WINDOW_OVERLAP")
        self._records[key] = (raw, receipt)
        return True

    def resolve(self, context: Mapping[str, str], *, now: datetime) -> RuleResolution:
        if not isinstance(context, Mapping) or any(
            not isinstance(k, str) or not k.strip() or not isinstance(v, str) or not v.strip()
            for k, v in context.items()
        ) or not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("RULE_RESOLUTION_CONTEXT_INVALID")
        current = now.astimezone(timezone.utc)
        matching = []
        invalid = []
        for rule, receipt in self._records.values():
            if rule.status is not RuleStatus.ACTIVE or not _scope_matches(rule.scope, context):
                continue
            if _aware(rule.effective_at) > current or (rule.expires_at and _aware(rule.expires_at) <= current):
                continue
            if not self.authority_verifier.verify(receipt, rule, now=now):
                invalid.append("RULE_AUTHORITY_ATTESTATION_INVALID:" + rule.rule_id)
                continue
            matching.append((rule, receipt))
        if invalid:
            return self._result(RuleResolutionStatus.DENIED, matching, (), (), tuple(invalid), True, context, now)
        levels = {rule.rule_level for rule, _ in matching}
        missing = [level.value for level in self.required_levels if level not in levels]
        if missing:
            return self._result(RuleResolutionStatus.UNRESOLVED, matching, (), (), 
                tuple("REQUIRED_RULE_LEVEL_MISSING:" + x for x in missing), False, context, now)
        selected = list(matching)
        refinement_proofs: list[tuple[str, str]] = []
        conflicts: list[tuple[str, str]] = []
        denials: list[str] = []
        hard_conflicts: list[str] = []
        unresolved: list[str] = []

        for higher_level in RULE_LEVEL_ORDER:
            higher_rules = [x for x, _ in selected if x.rule_level is higher_level]
            for lower_level in RULE_LEVEL_ORDER[RULE_LEVEL_ORDER.index(higher_level)+1:]:
                lower_rules = [x for x, _ in selected if x.rule_level is lower_level]
                for higher in higher_rules:
                    for lower in lower_rules:
                        if not _scope_is_at_least_as_specific(lower, higher):
                            unresolved.append("LOWER_RULE_SCOPE_NOT_NARROWER:" + lower.rule_id + ":" + higher.rule_id)
                            continue
                        if self.refinement_checker is None:
                            unresolved.append("RULE_REFINEMENT_CHECKER_REQUIRED:" + lower.rule_id + ":" + higher.rule_id)
                            continue
                        try:
                            status = self.refinement_checker.proves_tightening(lower, higher, now=now)
                        except Exception:
                            status = CheckStatus.UNKNOWN
                        if status is CheckStatus.PASS:
                            refinement_proofs.append((lower.rule_id, higher.rule_id))
                        elif status is CheckStatus.FAIL:
                            denials.append("LOWER_RULE_RELAXES_HIGHER_RULE:" + lower.rule_id + ":" + higher.rule_id)
                        elif status is CheckStatus.CONFLICT:
                            conflicts.append((lower.rule_id, higher.rule_id))
                            hard_conflicts.append("RULE_HIERARCHY_CONFLICT:" + lower.rule_id + ":" + higher.rule_id)
                        else:
                            unresolved.append("RULE_REFINEMENT_UNRESOLVED:" + lower.rule_id + ":" + higher.rule_id)

        by_level: dict[RuleLevel, list[tuple[RuleRecord, RulePublicationReceipt]]] = {}
        for item in selected:
            by_level.setdefault(item[0].rule_level, []).append(item)
        for level, items in by_level.items():
            for index, (left, left_receipt) in enumerate(items):
                for right, right_receipt in items[index+1:]:
                    selected_ids_now = {x.rule_id for x, _ in selected}
                    if left.rule_id not in selected_ids_now or right.rule_id not in selected_ids_now:
                        continue
                    if self.conflict_checker is None:
                        unresolved.append("RULE_CONFLICT_CHECKER_REQUIRED:" + left.rule_id + ":" + right.rule_id)
                        continue
                    try:
                        compatibility = self.conflict_checker.compatible(left, right, now=now)
                    except Exception:
                        compatibility = CheckStatus.UNKNOWN
                    if compatibility is CheckStatus.PASS:
                        continue
                    if compatibility is CheckStatus.UNKNOWN:
                        unresolved.append("RULE_COMPATIBILITY_UNRESOLVED:" + left.rule_id + ":" + right.rule_id)
                        continue
                    conflicts.append(tuple(sorted((left.rule_id, right.rule_id))))
                    if left.conflict_policy is not right.conflict_policy:
                        unresolved.append("RULE_CONFLICT_POLICY_MISMATCH:" + left.rule_id + ":" + right.rule_id)
                    elif left.conflict_policy is RuleConflictPolicy.DENY:
                        return self._result(RuleResolutionStatus.DENIED, matching, (), refinement_proofs,
                            tuple(unresolved + denials), False, context, now, tuple(conflicts))
                    elif left.conflict_policy is RuleConflictPolicy.REQUIRE_HUMAN:
                        return self._result(RuleResolutionStatus.REQUIRES_HUMAN, matching, (), refinement_proofs,
                            tuple(unresolved), True, context, now, tuple(conflicts))
                    elif left.conflict_policy is RuleConflictPolicy.MOST_SPECIFIC:
                        if len(left.scope) == len(right.scope):
                            unresolved.append("RULE_SPECIFICITY_TIE:" + left.rule_id + ":" + right.rule_id)
                        else:
                            loser = left if len(left.scope) < len(right.scope) else right
                            selected = [x for x in selected if x[0].rule_id != loser.rule_id]
                    elif left.conflict_policy is RuleConflictPolicy.LATEST_AUTHORIZED:
                        left_time = _aware(left_receipt.issued_at)
                        right_time = _aware(right_receipt.issued_at)
                        if left_time == right_time:
                            unresolved.append("RULE_AUTHORIZATION_TIME_TIE:" + left.rule_id + ":" + right.rule_id)
                        else:
                            loser = left if left_time < right_time else right
                            selected = [x for x in selected if x[0].rule_id != loser.rule_id]

        if denials:
            status = RuleResolutionStatus.DENIED
        elif hard_conflicts:
            status = RuleResolutionStatus.CONFLICT
        elif unresolved:
            status = RuleResolutionStatus.UNRESOLVED
        else:
            status = RuleResolutionStatus.ACCEPTED
        selected_ids = tuple(sorted(x.rule_id for x, _ in selected))
        return self._result(status, matching, selected_ids, refinement_proofs,
            tuple(unresolved + denials + hard_conflicts), status is RuleResolutionStatus.REQUIRES_HUMAN,
            context, now, tuple(conflicts))

    @staticmethod
    def _result(status: RuleResolutionStatus, matching, selected_ids, proofs, unresolved,
                requires_human, context, now, conflicts=()) -> RuleResolution:
        ordered = sorted(matching, key=lambda x: (RULE_LEVEL_ORDER.index(x[0].rule_level), x[0].rule_id))
        rules = tuple(x[0] for x in ordered)
        receipt_digests = tuple(digest(asdict(x[1])) for x in ordered)
        snapshot_body = {"rules": [_rule_body(x) for x in rules],
            "receipt_digests": list(receipt_digests),
            "scope_context": sorted((str(k), str(v)) for k, v in context.items()),
            "resolved_at": now.astimezone(timezone.utc).isoformat(),
            "selected_rule_ids": list(selected_ids)}
        snapshot = RuleSnapshot(rules, receipt_digests, tuple(snapshot_body["scope_context"]),
            digest(snapshot_body), snapshot_body["resolved_at"], tuple(sorted(selected_ids))) if rules else None
        return RuleResolution(status, snapshot, tuple(sorted(x.rule_id for x, _ in matching)),
            tuple(selected_ids), tuple(sorted(proofs)), tuple(sorted(conflicts)),
            tuple(sorted(unresolved)), requires_human)


def rule_ref_for_record(rule: RuleRecord) -> str:
    if not isinstance(rule, RuleRecord) or not isinstance(rule.rule_id, str) or not rule.rule_id.strip():
        raise ValueError("RULE_RECORD_REFERENCE_INVALID")
    return "rule:" + rule.rule_id


def rule_record_digest(rule: RuleRecord) -> str:
    if not isinstance(rule, RuleRecord):
        raise ValueError("RULE_RECORD_TYPE_INVALID")
    return digest(_rule_body(rule))
