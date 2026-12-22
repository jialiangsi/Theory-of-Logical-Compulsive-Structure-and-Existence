"""Authenticated resolver for immutable PostgreSQL-backed open-domain scope snapshots.

The resolver binds an API request to one exact committed scope digest and verifies
its signed target contract. It does not infer a scope from a mutable "latest" pointer.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from .open_domain import OpenDomainRequest
from .open_domain_application import AuthenticatedPrincipal
from .open_domain_scope import OpenDomainScopeMode, OpenDomainScopeSnapshot
from .proof_target_contract import ProofTargetContract


_SCOPE_REF_PREFIX = "open-domain-scope-sha256:"


class PostgresOpenDomainScopeResolver:
    """Resolve and authenticate one exact tenant-scoped committed scope snapshot."""

    def __init__(
        self, *, run_store: Any, target_contract_store: Any,
        target_contract_verifier: Any, tenant_context,
    ):
        for value, methods, code in (
            (run_store, ("get_scope_snapshot_by_ref", "verify_schema", "verify_integrity"),
             "OPEN_DOMAIN_SCOPE_RUN_STORE_INVALID"),
            (target_contract_store, ("get", "verify_schema", "verify_integrity"),
             "OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_STORE_INVALID"),
            (target_contract_verifier, ("verify",), "OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_VERIFIER_INVALID"),
        ):
            if any(not callable(getattr(value, method, None)) for method in methods):
                raise ValueError(code)
        if not callable(tenant_context):
            raise ValueError("OPEN_DOMAIN_SCOPE_TENANT_CONTEXT_REQUIRED")
        self.run_store = run_store
        self.target_contract_store = target_contract_store
        self.target_contract_verifier = target_contract_verifier
        self.tenant_context = tenant_context

    @staticmethod
    def _valid_snapshot_ref(value: object) -> bool:
        return (
            isinstance(value, str) and value.startswith(_SCOPE_REF_PREFIX)
            and len(value) == len(_SCOPE_REF_PREFIX) + 64
            and all(ch in "0123456789abcdef" for ch in value[len(_SCOPE_REF_PREFIX):])
        )

    def verify_schema(self) -> bool:
        return (
            self.run_store.verify_schema() is True
            and self.target_contract_store.verify_schema() is True
        )

    def verify_integrity(self) -> bool:
        return (
            self.run_store.verify_integrity() is True
            and self.target_contract_store.verify_integrity() is True
        )

    def resolve(
        self, principal: AuthenticatedPrincipal, request: OpenDomainRequest,
        *, now: datetime,
    ) -> OpenDomainScopeSnapshot:
        if (
            not isinstance(principal, AuthenticatedPrincipal)
            or not isinstance(request, OpenDomainRequest)
            or not isinstance(now, datetime) or now.tzinfo is None
            or self.tenant_context() != principal.tenant_ref
            or not self._valid_snapshot_ref(request.scope_snapshot_ref)
        ):
            raise ValueError("OPEN_DOMAIN_SCOPE_RESOLUTION_INPUT_INVALID")
        if not self.verify_integrity():
            raise RuntimeError("OPEN_DOMAIN_SCOPE_RESOLVER_STORE_INTEGRITY_FAILED")
        snapshot = self.run_store.get_scope_snapshot_by_ref(request.scope_snapshot_ref)
        if (
            not isinstance(snapshot, OpenDomainScopeSnapshot)
            or snapshot.validate()
            or snapshot.tenant_ref != principal.tenant_ref
            or snapshot.scope_id != request.scope_id
            or snapshot.claim_ref != request.claim.claim_id
            or snapshot.target_ref != request.claim.subject_ref
            or snapshot.scope_mode not in {OpenDomainScopeMode.TEMPORARY_LOCAL, OpenDomainScopeMode.CLOSED_PROVEN}
            or _SCOPE_REF_PREFIX + snapshot.scope_digest != request.scope_snapshot_ref
        ):
            raise PermissionError("OPEN_DOMAIN_SCOPE_SNAPSHOT_RESOLUTION_BINDING_MISMATCH")
        return snapshot

    def verify(
        self, snapshot: OpenDomainScopeSnapshot,
        principal: AuthenticatedPrincipal, *, now: datetime,
    ) -> bool:
        if (
            not isinstance(snapshot, OpenDomainScopeSnapshot)
            or snapshot.validate()
            or not isinstance(principal, AuthenticatedPrincipal)
            or not isinstance(now, datetime) or now.tzinfo is None
            or self.tenant_context() != principal.tenant_ref
            or snapshot.tenant_ref != principal.tenant_ref
            or snapshot.scope_mode not in {OpenDomainScopeMode.TEMPORARY_LOCAL, OpenDomainScopeMode.CLOSED_PROVEN}
            or not self.verify_integrity()
        ):
            return False
        snapshot_ref = _SCOPE_REF_PREFIX + snapshot.scope_digest
        committed = self.run_store.get_scope_snapshot_by_ref(snapshot_ref)
        if committed != snapshot:
            return False
        if snapshot.scope_mode is OpenDomainScopeMode.TEMPORARY_LOCAL:
            local_contract = snapshot.temporary_local_contract
            if (
                local_contract is None
                or not local_contract.validate()
                or datetime.fromisoformat(local_contract.expires_at.replace("Z", "+00:00")) <= now
            ):
                return False
        contract = self.target_contract_store.get(snapshot.target_contract_ref)
        if (
            not isinstance(contract, ProofTargetContract)
            or contract.validate()
            or contract.contract_ref != snapshot.target_contract_ref
            or contract.tenant_ref != snapshot.tenant_ref
            or contract.scope_id != snapshot.scope_id
            or contract.target_ref != snapshot.target_ref
            or contract.semantic_version != snapshot.semantic_domain.semantic_version
            or self.target_contract_verifier.verify(contract, now=now) is not True
        ):
            return False
        expected_assumptions = set(snapshot.assumptions)
        for item in snapshot.relation_constraints:
            expected_assumptions.update(getattr(item, "required_proof_refs", ()))
        if contract.required_assumption_refs != tuple(sorted(expected_assumptions)):
            return False
        ecological = tuple(snapshot.relation_constraints)
        if ecological:
            if len(ecological) != 1:
                return False
            constraint = ecological[0]
            if (
                contract.relation_constraint_assignment_digest
                    != constraint.proof_target_assignment_digest
                or not set(constraint.required_proof_refs).issubset(contract.required_assumption_refs)
                or not contract.ecological_relation_artifact_digest
            ):
                return False
        elif (
            contract.relation_constraint_assignment_digest
            or contract.ecological_relation_artifact_digest
        ):
            return False
        return True
