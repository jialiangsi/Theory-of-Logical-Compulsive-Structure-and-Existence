"""Signed registry for ThinkGraph resource budgets, termination and merge contracts."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import json
from typing import Any, Protocol

from .eag_ps import digest
from .model import ThinkGraph
from .planning_contracts import (
    PlanContextResolution, PlanContextSnapshot, PlanContextStatus,
    ResourceBudgetSnapshot, TerminationSnapshot, plan_context_digest, validate_plan_context_snapshot,
)


@dataclass(frozen=True)
class PlanContextDefinitionRecord:
    resource_budget: ResourceBudgetSnapshot
    termination: TerminationSnapshot
    merge_policy_refs: tuple[str, ...]
    resource_cost_catalog: tuple[tuple[str, int], ...]
    issuer: str
    role: str
    approval_ref: str
    source_ref: str
    source_content_hash: str
    created_at: str
    effective_at: str
    expires_at: str


@dataclass(frozen=True)
class PlanContextPublicationReceipt:
    definition_digest: str
    issuer: str
    role: str
    approval_ref: str
    action: str
    issued_at: str
    expires_at: str
    verifier_id: str
    signature: str


class PlanContextAuthorityVerifier(Protocol):
    def verify(self, receipt: PlanContextPublicationReceipt,
               record: PlanContextDefinitionRecord, *, now: datetime) -> bool: ...


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False)


def plan_context_definition_body(record: PlanContextDefinitionRecord) -> dict[str, Any]:
    return {
        "resource_budget": asdict(record.resource_budget),
        "termination": asdict(record.termination),
        "merge_policy_refs": list(record.merge_policy_refs),
        "resource_cost_catalog": [list(x) for x in record.resource_cost_catalog],
        "issuer": record.issuer, "role": record.role, "approval_ref": record.approval_ref,
        "source_ref": record.source_ref, "source_content_hash": record.source_content_hash,
        "created_at": record.created_at, "effective_at": record.effective_at,
        "expires_at": record.expires_at,
    }


def _aware(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("PLAN_CONTEXT_TIMESTAMP_MUST_BE_AWARE")
    return result.astimezone(timezone.utc)


class HMACPlanContextAuthorityVerifier:
    """Reference signer only. Production authority keys must be KMS/HSM-managed."""

    def __init__(self, key: bytes, verifier_id: str):
        if not isinstance(key, bytes) or len(key) < 32 or not verifier_id:
            raise ValueError("PLAN_CONTEXT_AUTHORITY_KEY_OR_ID_INVALID")
        self._key = key
        self.verifier_id = verifier_id

    def sign(self, record: PlanContextDefinitionRecord, *, issued_at: str,
             expires_at: str) -> PlanContextPublicationReceipt:
        body = {"definition_digest": digest(plan_context_definition_body(record)),
            "issuer": record.issuer, "role": record.role, "approval_ref": record.approval_ref,
            "action": "PUBLISH", "issued_at": issued_at, "expires_at": expires_at,
            "verifier_id": self.verifier_id}
        signature = hmac.new(self._key, _canonical(body).encode("utf-8"), hashlib.sha256).hexdigest()
        return PlanContextPublicationReceipt(body["definition_digest"], body["issuer"], body["role"],
            body["approval_ref"], body["action"], issued_at, expires_at, self.verifier_id, signature)

    def verify(self, receipt: PlanContextPublicationReceipt,
               record: PlanContextDefinitionRecord, *, now: datetime) -> bool:
        if not isinstance(receipt, PlanContextPublicationReceipt) or now.tzinfo is None:
            return False
        if receipt.verifier_id != self.verifier_id or receipt.action != "PUBLISH":
            return False
        if (receipt.definition_digest, receipt.issuer, receipt.role, receipt.approval_ref) != (
            digest(plan_context_definition_body(record)), record.issuer, record.role, record.approval_ref):
            return False
        try:
            issued, expires = _aware(receipt.issued_at), _aware(receipt.expires_at)
            current = now.astimezone(timezone.utc)
            if issued < _aware(record.created_at) or issued > current or expires <= current or expires <= issued:
                return False
            body = {"definition_digest": receipt.definition_digest, "issuer": receipt.issuer,
                "role": receipt.role, "approval_ref": receipt.approval_ref, "action": receipt.action,
                "issued_at": receipt.issued_at, "expires_at": receipt.expires_at,
                "verifier_id": receipt.verifier_id}
            expected = hmac.new(self._key, _canonical(body).encode("utf-8"), hashlib.sha256).hexdigest()
            return hmac.compare_digest(expected, receipt.signature)
        except (TypeError, ValueError, AttributeError):
            return False


class PlanContextRegistry:
    def __init__(self, authority_verifier: PlanContextAuthorityVerifier):
        self.authority_verifier = authority_verifier
        self._records: dict[tuple[str, str, str], tuple[PlanContextDefinitionRecord, PlanContextPublicationReceipt]] = {}

    @staticmethod
    def _validate(record: PlanContextDefinitionRecord) -> None:
        if not isinstance(record, PlanContextDefinitionRecord):
            raise TypeError("PLAN_CONTEXT_DEFINITION_REQUIRED")
        if not isinstance(record.resource_budget, ResourceBudgetSnapshot) or not isinstance(record.termination, TerminationSnapshot):
            raise ValueError("PLAN_CONTEXT_BUDGET_OR_TERMINATION_INVALID")
        if not isinstance(record.merge_policy_refs, tuple) or any(
            not isinstance(x,str) or not x.strip() for x in record.merge_policy_refs
        ) or len(set(record.merge_policy_refs)) != len(record.merge_policy_refs):
            raise ValueError("PLAN_CONTEXT_MERGE_POLICY_REFS_INVALID")
        if not isinstance(record.resource_cost_catalog, tuple) or any(
            not isinstance(x,tuple) or len(x)!=2 or not isinstance(x[0],str) or not x[0].strip()
            or type(x[1]) is not int or x[1] < 1 for x in record.resource_cost_catalog
        ) or len({x[0] for x in record.resource_cost_catalog}) != len(record.resource_cost_catalog):
            raise ValueError("PLAN_CONTEXT_RESOURCE_COST_CATALOG_INVALID")
        if any(not isinstance(x,str) or not x.strip() for x in (
            record.issuer,record.role,record.approval_ref,record.source_ref,record.created_at,record.effective_at)):
            raise ValueError("PLAN_CONTEXT_AUTHORITY_FIELDS_MISSING")
        if not isinstance(record.source_content_hash,str) or len(record.source_content_hash)!=64 or any(x not in "0123456789abcdef" for x in record.source_content_hash):
            raise ValueError("PLAN_CONTEXT_SOURCE_HASH_INVALID")
        if not isinstance(record.expires_at,str):
            raise ValueError("PLAN_CONTEXT_EXPIRY_INVALID")
        if not record.resource_budget.scope_id or record.resource_budget.scope_id!=record.termination.scope_id:
            raise ValueError("PLAN_CONTEXT_SCOPE_MISMATCH")
        if _aware(record.created_at)>_aware(record.effective_at):
            raise ValueError("PLAN_CONTEXT_EFFECTIVE_WINDOW_INVALID")
        if record.expires_at and _aware(record.expires_at)<=_aware(record.effective_at):
            raise ValueError("PLAN_CONTEXT_EFFECTIVE_WINDOW_INVALID")
        empty_snapshot=PlanContextSnapshot(record.resource_budget,record.termination,
            record.merge_policy_refs,plan_context_digest(record.resource_budget,record.termination,
                record.merge_policy_refs,()),())
        if not validate_plan_context_snapshot(empty_snapshot):
            raise ValueError("PLAN_CONTEXT_CONTRACT_SNAPSHOT_INVALID")

    def register(self, record: PlanContextDefinitionRecord, receipt: PlanContextPublicationReceipt,
                 *, now: datetime) -> bool:
        if not isinstance(now,datetime) or now.tzinfo is None:
            raise ValueError("PLAN_CONTEXT_REGISTRATION_TIME_INVALID")
        self._validate(record)
        if not self.authority_verifier.verify(receipt,record,now=now):
            raise ValueError("PLAN_CONTEXT_PUBLICATION_ATTESTATION_INVALID")
        key=(record.resource_budget.budget_ref,record.termination.condition_ref,record.resource_budget.scope_id)
        if key in self._records:
            old,old_receipt=self._records[key]
            if digest(plan_context_definition_body(old))!=digest(plan_context_definition_body(record)) or old_receipt!=receipt:
                raise ValueError("PLAN_CONTEXT_IMMUTABLE_VERSION_CONFLICT")
            return False
        self._records[key]=(record,receipt)
        return True

    def resolve(self, graph: ThinkGraph, scope_id: str, *, now: datetime) -> PlanContextResolution:
        if (not isinstance(graph,ThinkGraph) or not isinstance(now,datetime) or now.tzinfo is None
            or not isinstance(scope_id,str) or not scope_id.strip()
            or not isinstance(graph.resource_budget_ref,str) or not isinstance(graph.termination_condition_ref,str)):
            return PlanContextResolution(PlanContextStatus.REJECTED,None,("PLAN_CONTEXT_RESOLUTION_INPUT_INVALID",),())
        key=(graph.resource_budget_ref,graph.termination_condition_ref,scope_id)
        item=self._records.get(key)
        if item is None:
            return PlanContextResolution(PlanContextStatus.REJECTED,None,("PLAN_CONTEXT_NOT_FOUND",),())
        record,receipt=item
        if not self.authority_verifier.verify(receipt,record,now=now):
            return PlanContextResolution(PlanContextStatus.REJECTED,None,("PLAN_CONTEXT_ATTESTATION_INVALID",),())
        current=now.astimezone(timezone.utc)
        if _aware(record.effective_at)>current:
            return PlanContextResolution(PlanContextStatus.UNRESOLVED,None,(),("PLAN_CONTEXT_NOT_YET_EFFECTIVE",))
        if record.expires_at and _aware(record.expires_at)<=current:
            return PlanContextResolution(PlanContextStatus.REJECTED,None,("PLAN_CONTEXT_EXPIRED",),())
        if any(ref not in record.merge_policy_refs for ref in graph.merge_policy_refs):
            return PlanContextResolution(PlanContextStatus.REJECTED,None,("PLAN_CONTEXT_MERGE_POLICY_NOT_REGISTERED",),())
        catalog=dict(record.resource_cost_catalog)
        costs=[]
        for node in graph.nodes:
            ref=node.operation.resource_cost_ref
            if ref not in catalog:
                return PlanContextResolution(PlanContextStatus.UNRESOLVED,None,(),("PLAN_CONTEXT_OPERATION_COST_UNRESOLVED:"+ref,))
            costs.append((node.nmind_id,catalog[ref]))
        cost_tuple=tuple(sorted(costs))
        snapshot_digest=plan_context_digest(record.resource_budget,record.termination,
            graph.merge_policy_refs,cost_tuple)
        snapshot=PlanContextSnapshot(record.resource_budget,record.termination,
            graph.merge_policy_refs,snapshot_digest,cost_tuple)
        if not validate_plan_context_snapshot(snapshot):
            return PlanContextResolution(PlanContextStatus.REJECTED,None,("PLAN_CONTEXT_SNAPSHOT_INVALID",),())
        return PlanContextResolution(PlanContextStatus.ACCEPTED,snapshot)
