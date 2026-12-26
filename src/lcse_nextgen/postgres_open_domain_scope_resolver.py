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

    def verification_issues(
        self, snapshot: OpenDomainScopeSnapshot,
        principal: AuthenticatedPrincipal, *, now: datetime,
    ) -> tuple[str, ...]:
        issues = []
        if not isinstance(snapshot, OpenDomainScopeSnapshot):
            return ("OPEN_DOMAIN_SCOPE_SNAPSHOT_TYPE_INVALID",)
        issues.extend(snapshot.validate())
        if not isinstance(principal, AuthenticatedPrincipal):
            issues.append("OPEN_DOMAIN_SCOPE_PRINCIPAL_TYPE_INVALID")
            return tuple(sorted(set(issues)))
        if not isinstance(now, datetime) or now.tzinfo is None:
            issues.append("OPEN_DOMAIN_SCOPE_VERIFICATION_TIME_INVALID")
            return tuple(sorted(set(issues)))
        if self.tenant_context() != principal.tenant_ref or snapshot.tenant_ref != principal.tenant_ref:
            issues.append("OPEN_DOMAIN_SCOPE_TENANT_CONTEXT_MISMATCH")
        if snapshot.scope_mode not in {OpenDomainScopeMode.TEMPORARY_LOCAL, OpenDomainScopeMode.CLOSED_PROVEN}:
            issues.append("OPEN_DOMAIN_SCOPE_MODE_NOT_ADMISSIBLE")
        if not self.verify_integrity():
            issues.append("OPEN_DOMAIN_SCOPE_STORE_INTEGRITY_FAILED")
        snapshot_ref = _SCOPE_REF_PREFIX + snapshot.scope_digest
        committed = self.run_store.get_scope_snapshot_by_ref(snapshot_ref)
        if committed != snapshot:
            issues.append("OPEN_DOMAIN_SCOPE_SNAPSHOT_READBACK_MISMATCH")
        if snapshot.scope_mode is OpenDomainScopeMode.TEMPORARY_LOCAL:
            local_contract = snapshot.temporary_local_contract
            if local_contract is None:
                issues.append("OPEN_DOMAIN_TEMPORARY_LOCAL_CONTRACT_REQUIRED")
            else:
                if local_contract.validate():
                    issues.append("OPEN_DOMAIN_TEMPORARY_LOCAL_CONTRACT_INVALID")
                try:
                    expiry = datetime.fromisoformat(local_contract.expires_at.replace("Z", "+00:00"))
                    if expiry <= now:
                        issues.append("OPEN_DOMAIN_TEMPORARY_LOCAL_CONTRACT_EXPIRED")
                except (AttributeError, TypeError, ValueError):
                    issues.append("OPEN_DOMAIN_TEMPORARY_LOCAL_EXPIRY_INVALID")
        contract = self.target_contract_store.get(snapshot.target_contract_ref)
        if not isinstance(contract, ProofTargetContract):
            issues.append("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_MISSING")
            return tuple(sorted(set(issues)))
        if contract.validate():
            issues.append("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_INVALID")
        if contract.contract_ref != snapshot.target_contract_ref:
            issues.append("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_REF_MISMATCH")
        if contract.tenant_ref != snapshot.tenant_ref:
            issues.append("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_TENANT_MISMATCH")
        if contract.scope_id != snapshot.scope_id:
            issues.append("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_SCOPE_MISMATCH")
        if contract.target_ref != snapshot.target_ref:
            issues.append("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_TARGET_MISMATCH")
        if contract.semantic_version != snapshot.semantic_domain.semantic_version:
            issues.append("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_SEMANTICS_MISMATCH")
        required_identity_targets = contract.required_identity_target_refs
        snapshot_identity_targets = tuple(sorted(
            snapshot.identity_target_refs or (snapshot.target_ref,)
        ))
        if required_identity_targets:
            if not snapshot.identity_lock_required:
                issues.append("OPEN_DOMAIN_SCOPE_P_ID_LOCK_REQUIRED_BY_TARGET_CONTRACT")
            if snapshot_identity_targets != required_identity_targets:
                issues.append("OPEN_DOMAIN_SCOPE_P_ID_TARGET_COVERAGE_MISMATCH")
        elif snapshot.identity_lock_required or snapshot.identity_target_refs:
            issues.append("OPEN_DOMAIN_SCOPE_P_ID_AUTHORITY_MISSING_FROM_TARGET_CONTRACT")
        preclassification = snapshot.structure_preclassification
        if preclassification is not None:
            if contract.structure_preclassification_digest != preclassification.preclassification_digest:
                issues.append("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_STRUCTURE_PRECLASSIFICATION_BINDING_MISMATCH")
        elif contract.structure_preclassification_digest:
            issues.append("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_UNEXPECTED_STRUCTURE_PRECLASSIFICATION")
        if self.target_contract_verifier.verify(contract, now=now) is not True:
            issues.append("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_SIGNATURE_OR_VALIDITY_FAILED")
        expected_assumptions = set(snapshot.assumptions)
        for item in snapshot.relation_constraints:
            expected_assumptions.update(getattr(item, "required_proof_refs", ()))
        if contract.required_assumption_refs != tuple(sorted(expected_assumptions)):
            issues.append("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_ASSUMPTION_BINDING_MISMATCH")
        ecological = tuple(snapshot.relation_constraints)
        if ecological:
            if len(ecological) != 1:
                issues.append("OPEN_DOMAIN_SCOPE_RELATION_CONSTRAINT_CARDINALITY_INVALID")
            else:
                constraint = ecological[0]
                if contract.relation_constraint_assignment_digest != constraint.proof_target_assignment_digest:
                    issues.append("OPEN_DOMAIN_SCOPE_RELATION_ASSIGNMENT_BINDING_MISMATCH")
                if not set(constraint.required_proof_refs).issubset(contract.required_assumption_refs):
                    issues.append("OPEN_DOMAIN_SCOPE_RELATION_PROOF_BINDING_MISMATCH")
                raw_relation_participants = getattr(constraint, "participant_refs", ())
                if (
                    not isinstance(raw_relation_participants, tuple)
                    or not raw_relation_participants
                    or any(not isinstance(item, str) or not item.strip()
                           for item in raw_relation_participants)
                    or len(raw_relation_participants) != len(set(raw_relation_participants))
                ):
                    issues.append("OPEN_DOMAIN_SCOPE_RELATION_P_ID_PARTICIPANTS_INVALID")
                elif not set(raw_relation_participants).issubset(
                    set(contract.required_identity_target_refs)
                ):
                    issues.append("OPEN_DOMAIN_SCOPE_RELATION_P_ID_PARTICIPANTS_NOT_AUTHORIZED")
                if not contract.ecological_relation_artifact_digest:
                    issues.append("OPEN_DOMAIN_SCOPE_RELATION_ARTIFACT_DIGEST_REQUIRED")
        elif contract.relation_constraint_assignment_digest or contract.ecological_relation_artifact_digest:
            issues.append("OPEN_DOMAIN_SCOPE_UNEXPECTED_RELATION_AUTHORITY")
        return tuple(sorted(set(issues)))

    def resolve_verified_target_contract(
        self, snapshot: OpenDomainScopeSnapshot,
        principal: AuthenticatedPrincipal, *, now: datetime,
    ) -> ProofTargetContract:
        """Return the exact signed contract only after re-verifying its full scope binding."""
        issues = self.verification_issues(snapshot, principal, now=now)
        if issues:
            raise PermissionError("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_NOT_VERIFIED|" + "|".join(issues))
        contract = self.target_contract_store.get(snapshot.target_contract_ref)
        if not isinstance(contract, ProofTargetContract):
            raise PermissionError("OPEN_DOMAIN_SCOPE_TARGET_CONTRACT_MISSING")
        return contract

    def verify(
        self, snapshot: OpenDomainScopeSnapshot,
        principal: AuthenticatedPrincipal, *, now: datetime,
    ) -> bool:
        return not self.verification_issues(snapshot, principal, now=now)
