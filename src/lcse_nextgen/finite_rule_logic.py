"""Finite-domain formal rule logic for bounded refinement and conflict proofs.

This checker is deliberately incomplete outside its declared finite domains. It returns
UNKNOWN rather than extrapolating to open domains or unsupported expressions.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import product
import json
import math
from typing import Any, Mapping, Protocol

from .eag_ps import digest
from .model import CheckStatus
from .rules import RuleRecord


@dataclass(frozen=True)
class RuleExpressionDocument:
    schema_version: str
    domains: tuple[tuple[str, tuple[Any, ...]], ...]
    condition: Mapping[str, Any]
    effect: str


class RuleExpressionProvider(Protocol):
    def resolve(self, expression_ref: str) -> RuleExpressionDocument | None: ...


class InMemoryRuleExpressionProvider:
    def __init__(self, documents: Mapping[str, RuleExpressionDocument] | None = None):
        self._documents = dict(documents or {})

    def register(self, expression_ref: str, document: RuleExpressionDocument) -> None:
        if not isinstance(expression_ref, str) or not expression_ref.strip():
            raise ValueError("RULE_EXPRESSION_REF_INVALID")
        if expression_ref in self._documents and self._documents[expression_ref] != document:
            raise ValueError("RULE_EXPRESSION_REF_IMMUTABLE")
        self._documents[expression_ref] = document

    def resolve(self, expression_ref: str) -> RuleExpressionDocument | None:
        return self._documents.get(expression_ref)


def rule_expression_body(document: RuleExpressionDocument) -> dict[str, Any]:
    return {
        "schema_version": document.schema_version,
        "domains": [[field, list(values)] for field, values in document.domains],
        "condition": document.condition,
        "effect": document.effect,
    }


def rule_expression_digest(document: RuleExpressionDocument) -> str:
    return digest(rule_expression_body(document))


def _scalar(value: Any) -> bool:
    if value is None or isinstance(value, (str, bool, int)):
        return True
    return isinstance(value, float) and math.isfinite(value)


def _validate_expr(expr: Any, domains: Mapping[str, tuple[Any, ...]], *, depth: int = 0,
                   counter: list[int] | None = None) -> None:
    if counter is None:
        counter = [0]
    counter[0] += 1
    if depth > 32 or counter[0] > 256 or not isinstance(expr, Mapping):
        raise ValueError("RULE_EXPRESSION_AST_LIMIT_OR_TYPE_INVALID")
    op = expr.get("op")
    if op == "const":
        if set(expr) != {"op", "value"} or type(expr["value"]) is not bool:
            raise ValueError("RULE_EXPRESSION_CONST_INVALID")
        return
    if op in ("and", "or"):
        args = expr.get("args")
        if set(expr) != {"op", "args"} or not isinstance(args, (tuple, list)) or len(args) < 2:
            raise ValueError("RULE_EXPRESSION_BOOLEAN_ARITY_INVALID")
        for child in args:
            _validate_expr(child, domains, depth=depth+1, counter=counter)
        return
    if op == "not":
        if set(expr) != {"op", "arg"}:
            raise ValueError("RULE_EXPRESSION_NOT_INVALID")
        _validate_expr(expr["arg"], domains, depth=depth+1, counter=counter)
        return
    if op in ("eq", "ne", "lt", "lte", "gt", "gte"):
        if set(expr) != {"op", "field", "value"}:
            raise ValueError("RULE_EXPRESSION_COMPARISON_INVALID")
        field, value = expr["field"], expr["value"]
        if not isinstance(field, str) or field not in domains or not _scalar(value):
            raise ValueError("RULE_EXPRESSION_FIELD_OR_VALUE_OUT_OF_DOMAIN")
        if any(type(x) is not type(value) for x in domains[field]):
            raise ValueError("RULE_EXPRESSION_COMPARISON_TYPE_MISMATCH")
        if op in ("lt","lte","gt","gte") and (
            type(value) not in (int,float) or type(value) is bool
            or any(type(x) not in (int,float) or type(x) is bool for x in domains[field])
        ):
            raise ValueError("RULE_EXPRESSION_ORDERING_REQUIRES_NUMERIC_DOMAIN")
        return
    if op in ("in", "not_in"):
        if set(expr) != {"op", "field", "values"}:
            raise ValueError("RULE_EXPRESSION_MEMBERSHIP_INVALID")
        field, values = expr["field"], expr["values"]
        if (not isinstance(field, str) or field not in domains or not isinstance(values, (tuple, list))
            or not values or any(not _scalar(x) or any(type(x) is not type(y) for y in domains[field]) for x in values)):
            raise ValueError("RULE_EXPRESSION_MEMBERSHIP_OUT_OF_DOMAIN")
        return
    raise ValueError("RULE_EXPRESSION_OPERATOR_UNSUPPORTED")


def _evaluate(expr: Mapping[str, Any], env: Mapping[str, Any]) -> bool:
    op = expr["op"]
    if op == "const":
        return expr["value"]
    if op == "and":
        return all(_evaluate(x, env) for x in expr["args"])
    if op == "or":
        return any(_evaluate(x, env) for x in expr["args"])
    if op == "not":
        return not _evaluate(expr["arg"], env)
    left, right = env[expr["field"]], expr.get("value")
    if op == "eq": return left == right
    if op == "ne": return left != right
    if op == "lt": return left < right
    if op == "lte": return left <= right
    if op == "gt": return left > right
    if op == "gte": return left >= right
    if op == "in": return left in expr["values"]
    if op == "not_in": return left not in expr["values"]
    raise ValueError("RULE_EXPRESSION_OPERATOR_UNSUPPORTED")


class FiniteDomainRuleLogicChecker:
    def __init__(self, provider: RuleExpressionProvider, *, max_assignments: int = 10000):
        if type(max_assignments) is not int or max_assignments < 1:
            raise ValueError("RULE_EXPRESSION_ASSIGNMENT_LIMIT_INVALID")
        self.provider = provider
        self.max_assignments = max_assignments

    def _resolve(self, record: RuleRecord) -> tuple[RuleExpressionDocument | None, tuple[tuple[str, tuple[Any, ...]], ...] | None, CheckStatus]:
        if not isinstance(record, RuleRecord):
            return None, None, CheckStatus.UNKNOWN
        try:
            document = self.provider.resolve(record.formal_expression_ref)
        except Exception:
            return None, None, CheckStatus.UNKNOWN
        if not isinstance(document, RuleExpressionDocument):
            return None, None, CheckStatus.UNKNOWN
        try:
            if document.schema_version != "finite-rule/1":
                return None, None, CheckStatus.UNKNOWN
            if not isinstance(document.effect, str) or not document.effect.strip():
                return None, None, CheckStatus.FAIL
            if not isinstance(document.domains, tuple) or not document.domains:
                return None, None, CheckStatus.UNKNOWN
            normalized=[]
            domain_map={}
            for item in document.domains:
                if not isinstance(item,tuple) or len(item)!=2:
                    return None,None,CheckStatus.FAIL
                field,values=item
                if not isinstance(field,str) or not field.strip() or not isinstance(values,tuple) or not values:
                    return None,None,CheckStatus.FAIL
                if any(not _scalar(x) for x in values) or len({type(x) for x in values})!=1 or len(set(values))!=len(values):
                    return None,None,CheckStatus.FAIL
                domain_map[field]=values
                normalized.append((field,values))
            if len(domain_map)!=len(normalized) or normalized!=sorted(normalized,key=lambda x:x[0]):
                return None,None,CheckStatus.FAIL
            _validate_expr(document.condition,domain_map)
            assignments=1
            for _,values in normalized:
                assignments*=len(values)
                if assignments>self.max_assignments:
                    return None,None,CheckStatus.UNKNOWN
            if rule_expression_digest(document)!=record.formal_expression_hash:
                return None,None,CheckStatus.FAIL
            return document,tuple(normalized),CheckStatus.PASS
        except (TypeError,ValueError,KeyError,OverflowError):
            return None,None,CheckStatus.FAIL

    @staticmethod
    def _assignments(domains: tuple[tuple[str, tuple[Any, ...]], ...]):
        fields=[x[0] for x in domains]
        values=[x[1] for x in domains]
        for combo in product(*values):
            yield dict(zip(fields,combo))

    def evaluate_instance(
        self, record: RuleRecord, assignment: Mapping[str, Any], *,
        expected_effect: str | None = None, now: datetime | None = None,
    ) -> CheckStatus:
        """Evaluate one assignment inside the rule's declared finite domain only."""
        document, domains, status = self._resolve(record)
        if status is not CheckStatus.PASS or document is None or domains is None:
            return status
        if getattr(record.status, "value", record.status) != "ACTIVE":
            return CheckStatus.UNKNOWN
        instant = now or datetime.now(timezone.utc)
        if not isinstance(instant, datetime) or instant.tzinfo is None:
            return CheckStatus.UNKNOWN
        try:
            effective_from = datetime.fromisoformat(record.effective_from.replace("Z", "+00:00"))
            if effective_from.tzinfo is None or instant < effective_from:
                return CheckStatus.UNKNOWN
            if record.expires_at:
                expires_at = datetime.fromisoformat(record.expires_at.replace("Z", "+00:00"))
                if expires_at.tzinfo is None or instant >= expires_at:
                    return CheckStatus.UNKNOWN
        except (AttributeError, TypeError, ValueError):
            return CheckStatus.UNKNOWN
        if not isinstance(assignment, Mapping):
            return CheckStatus.FAIL
        domain_map = dict(domains)
        if set(assignment) != set(domain_map):
            return CheckStatus.UNKNOWN
        for field, allowed_values in domains:
            value = assignment[field]
            if not _scalar(value):
                return CheckStatus.FAIL
            if type(value) is not type(allowed_values[0]) or value not in allowed_values:
                return CheckStatus.UNKNOWN
        if expected_effect is not None:
            if not isinstance(expected_effect, str) or document.effect != expected_effect:
                return CheckStatus.FAIL
        try:
            return CheckStatus.PASS if _evaluate(document.condition, assignment) else CheckStatus.FAIL
        except (TypeError, ValueError, KeyError, OverflowError):
            return CheckStatus.UNKNOWN

    def proves_tightening(self, lower: RuleRecord, higher: RuleRecord, *, now=None) -> CheckStatus:
        low,low_domains,low_status=self._resolve(lower)
        high,high_domains,high_status=self._resolve(higher)
        if low_status is not CheckStatus.PASS or high_status is not CheckStatus.PASS:
            return CheckStatus.FAIL if CheckStatus.FAIL in (low_status,high_status) else CheckStatus.UNKNOWN
        if low_domains!=high_domains:
            return CheckStatus.UNKNOWN
        if low.effect != high.effect:
            return CheckStatus.UNKNOWN
        found_lower=False
        try:
            for assignment in self._assignments(low_domains):
                if _evaluate(low.condition,assignment):
                    found_lower=True
                    if not _evaluate(high.condition,assignment):
                        return CheckStatus.FAIL
            return CheckStatus.PASS if found_lower else CheckStatus.FAIL
        except (TypeError,ValueError,KeyError):
            return CheckStatus.UNKNOWN

    def compatible(self, left: RuleRecord, right: RuleRecord, *, now=None) -> CheckStatus:
        left_doc,left_domains,left_status=self._resolve(left)
        right_doc,right_domains,right_status=self._resolve(right)
        if left_status is not CheckStatus.PASS or right_status is not CheckStatus.PASS:
            return CheckStatus.FAIL if CheckStatus.FAIL in (left_status,right_status) else CheckStatus.UNKNOWN
        if left_domains!=right_domains:
            return CheckStatus.UNKNOWN
        try:
            for assignment in self._assignments(left_domains):
                if _evaluate(left_doc.condition,assignment) and _evaluate(right_doc.condition,assignment):
                    if left_doc.effect!=right_doc.effect:
                        return CheckStatus.FAIL
            return CheckStatus.PASS
        except (TypeError,ValueError,KeyError):
            return CheckStatus.UNKNOWN
