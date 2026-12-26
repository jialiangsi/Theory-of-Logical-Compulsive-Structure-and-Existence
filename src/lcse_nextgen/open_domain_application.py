"""Framework-neutral authenticated tenant boundary for OpenDomain execution."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Any, Callable, Iterator, Protocol

from .open_domain import OpenDomainRequest, OpenDomainRunResult
from .open_domain_scope import OpenDomainScopeSnapshot
from .application_closure import OutsideScopePolicy
from .open_domain_application_closure import OpenDomainApplicationClosureAdapter
from .evidence import ClaimRecord


def _valid_ref(value: object, prefix: str) -> bool:
    return (
        isinstance(value, str) and value.startswith(prefix) and len(value) <= 512
        and not any(ch.isspace() or ord(ch) < 32 for ch in value)
    )


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    subject_ref: str
    tenant_ref: str
    issuer_ref: str
    token_id: str
    credential: str = field(repr=False, compare=False)
    capabilities: tuple[str, ...]
    issued_at: str
    expires_at: str

    def validate(self, *, now: datetime) -> tuple[str, ...]:
        if not isinstance(now, datetime) or now.tzinfo is None:
            return ("PRINCIPAL_CHECK_TIME_INVALID",)
        issues = []
        if not _valid_ref(self.subject_ref, "subject:"):
            issues.append("PRINCIPAL_SUBJECT_REF_INVALID")
        if not _valid_ref(self.tenant_ref, "tenant:"):
            issues.append("PRINCIPAL_TENANT_REF_INVALID")
        if not _valid_ref(self.issuer_ref, "issuer:"):
            issues.append("PRINCIPAL_ISSUER_REF_INVALID")
        if not _valid_ref(self.token_id, "token:"):
            issues.append("PRINCIPAL_TOKEN_ID_INVALID")
        if (
            not isinstance(self.credential, str) or not self.credential
            or len(self.credential) > 16384
            or any(ch.isspace() or ord(ch) < 33 or ord(ch) > 126 for ch in self.credential)
        ):
            issues.append("PRINCIPAL_CREDENTIAL_INVALID")
        if (
            not isinstance(self.capabilities, tuple)
            or any(not _valid_ref(value, "capability:") for value in self.capabilities)
            or self.capabilities != tuple(sorted(set(self.capabilities)))
        ):
            issues.append("PRINCIPAL_CAPABILITIES_INVALID")
        try:
            issued = datetime.fromisoformat(self.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            if issued.tzinfo is None or expires.tzinfo is None or expires <= issued:
                issues.append("PRINCIPAL_VALIDITY_INTERVAL_INVALID")
            elif now < issued or now >= expires:
                issues.append("PRINCIPAL_EXPIRED_OR_NOT_YET_VALID")
        except (AttributeError, TypeError, ValueError):
            issues.append("PRINCIPAL_VALIDITY_TIMESTAMP_INVALID")
        return tuple(sorted(set(issues)))


class PrincipalVerifier(Protocol):
    """Must validate issuer signature, audience, revocation and token binding."""

    def verify(self, principal: AuthenticatedPrincipal, *, now: datetime) -> bool: ...


class OpenDomainScopeResolver(Protocol):
    """Resolve the authoritative, tenant-bound scope snapshot for a request."""

    def resolve(
        self, principal: AuthenticatedPrincipal, request: OpenDomainRequest,
        *, now: datetime,
    ) -> OpenDomainScopeSnapshot: ...

    def verify(
        self, snapshot: OpenDomainScopeSnapshot,
        principal: AuthenticatedPrincipal, *, now: datetime,
    ) -> bool: ...

    def verify_schema(self) -> bool: ...

    def verify_integrity(self) -> bool: ...


class ClaimAuthorizer(Protocol):
    def authorize(
        self, principal: AuthenticatedPrincipal, *, claim_id: str,
        scope_id: str, action: str, now: datetime,
    ) -> bool: ...


class TenantRateLimiter(Protocol):
    def allow(
        self, *, tenant_ref: str, subject_ref: str, operation: str,
        cost: int, now: datetime,
    ) -> bool: ...


class TenantContextProvider:
    """ContextVar-backed tenant binding safe across concurrent async tasks."""

    def __init__(self):
        self._tenant: ContextVar[str | None] = ContextVar(
            "lcse_authenticated_tenant_context", default=None,
        )

    def current(self) -> str:
        tenant_ref = self._tenant.get()
        if not _valid_ref(tenant_ref, "tenant:"):
            raise RuntimeError("AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND")
        return tenant_ref

    @contextmanager
    def bind(self, tenant_ref: str) -> Iterator[None]:
        if not _valid_ref(tenant_ref, "tenant:"):
            raise ValueError("AUTHENTICATED_TENANT_CONTEXT_INVALID")
        token = self._tenant.set(tenant_ref)
        try:
            yield
        finally:
            self._tenant.reset(token)


class OpenDomainApplicationService:
    """Enforces identity, tenant, claim authorization and quotas before pipeline entry."""

    def __init__(
        self,
        pipeline: Any,
        tenant_context: TenantContextProvider,
        principal_verifier: PrincipalVerifier,
        claim_authorizer: ClaimAuthorizer,
        rate_limiter: TenantRateLimiter,
        *,
        scope_resolver: OpenDomainScopeResolver,
        clock: Callable[[], datetime] | None = None,
        outside_scope_policy: OutsideScopePolicy = OutsideScopePolicy.REPORT_OUT_OF_SCOPE,
        structure_information_evaluation_resolver: Callable[[OpenDomainRequest, OpenDomainScopeSnapshot, OpenDomainRunResult], Any | None] | None = None,
        structure_preclassification_evaluation_resolver: Callable[[OpenDomainRequest, OpenDomainScopeSnapshot, OpenDomainRunResult], Any | None] | None = None,
        structure_preclassification_preflight_resolver: Callable[[OpenDomainRequest, OpenDomainScopeSnapshot], Any] | None = None,
        manifest_verifier: Callable[[Any], bool] | None = None,
        manifest_verifier_ref: str = OpenDomainApplicationClosureAdapter.DEFAULT_MANIFEST_VERIFIER_REF,
    ):
        if not callable(getattr(pipeline, "run_scoped", None)):
            raise ValueError("OPEN_DOMAIN_APPLICATION_SCOPED_PIPELINE_REQUIRED")
        if not all(callable(getattr(scope_resolver, name, None)) for name in ("resolve", "verify")):
            raise ValueError("OPEN_DOMAIN_APPLICATION_SCOPE_RESOLVER_REQUIRED")
        if not isinstance(tenant_context, TenantContextProvider):
            raise ValueError("OPEN_DOMAIN_APPLICATION_TENANT_CONTEXT_INVALID")
        for name, dependency, method in (
            ("principal_verifier", principal_verifier, "verify"),
            ("claim_authorizer", claim_authorizer, "authorize"),
            ("rate_limiter", rate_limiter, "allow"),
        ):
            if dependency is None:
                raise ValueError("OPEN_DOMAIN_APPLICATION_" + name.upper() + "_REQUIRED")
            if not callable(getattr(dependency, method, None)):
                raise ValueError("OPEN_DOMAIN_APPLICATION_" + name.upper() + "_INVALID")
        self.pipeline = pipeline
        self.scope_resolver = scope_resolver
        self.tenant_context = tenant_context
        self.principal_verifier = principal_verifier
        self.claim_authorizer = claim_authorizer
        self.rate_limiter = rate_limiter
        if clock is not None and not callable(clock):
            raise ValueError("OPEN_DOMAIN_APPLICATION_CLOCK_INVALID")
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        if not isinstance(outside_scope_policy, OutsideScopePolicy):
            raise ValueError("OPEN_DOMAIN_APPLICATION_OUTSIDE_SCOPE_POLICY_INVALID")
        self.outside_scope_policy = outside_scope_policy
        if structure_information_evaluation_resolver is not None and not callable(structure_information_evaluation_resolver):
            raise ValueError("OPEN_DOMAIN_STRUCTURE_INFORMATION_EVALUATION_RESOLVER_INVALID")
        self.structure_information_evaluation_resolver = structure_information_evaluation_resolver
        if structure_preclassification_evaluation_resolver is not None and not callable(structure_preclassification_evaluation_resolver):
            raise ValueError("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_EVALUATION_RESOLVER_INVALID")
        self.structure_preclassification_evaluation_resolver = structure_preclassification_evaluation_resolver
        if structure_preclassification_preflight_resolver is not None and not callable(structure_preclassification_preflight_resolver):
            raise ValueError("OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_PREFLIGHT_RESOLVER_INVALID")
        self.structure_preclassification_preflight_resolver = structure_preclassification_preflight_resolver
        self.closure_adapter = OpenDomainApplicationClosureAdapter(
            manifest_verifier=manifest_verifier,
            manifest_verifier_ref=manifest_verifier_ref,
        )

    def execute(
        self,
        principal: AuthenticatedPrincipal,
        request: OpenDomainRequest,
        *,
        idempotency_key: str,
    ) -> OpenDomainRunResult:
        instant = self.clock()
        if not isinstance(instant, datetime) or instant.tzinfo is None:
            raise ValueError("OPEN_DOMAIN_APPLICATION_TIME_INVALID")
        if not isinstance(principal, AuthenticatedPrincipal):
            raise PermissionError("OPEN_DOMAIN_PRINCIPAL_REQUIRED")
        principal_issues = principal.validate(now=instant)
        verified = self.principal_verifier.verify(principal, now=instant)
        if principal_issues or type(verified) is not bool or not verified:
            raise PermissionError("OPEN_DOMAIN_PRINCIPAL_INVALID")
        if "capability:open-domain:execute" not in principal.capabilities:
            raise PermissionError("OPEN_DOMAIN_CAPABILITY_REQUIRED")
        if not isinstance(request, OpenDomainRequest):
            raise ValueError("OPEN_DOMAIN_REQUEST_INVALID")
        if (
            not isinstance(request.claim, ClaimRecord)
            or request.claim.scope_id != request.scope_id
            or not _valid_ref(request.claim.claim_id, "claim:")
            or not _valid_ref(request.scope_id, "scope:")
            or not _valid_ref(request.scope_snapshot_ref, "open-domain-scope-sha256:")
        ):
            raise ValueError("OPEN_DOMAIN_CLAIM_SCOPE_BINDING_INVALID")
        if (
            not isinstance(idempotency_key, str) or not idempotency_key.strip()
            or len(idempotency_key) > 256
            or any(ord(ch) < 33 or ord(ch) > 126 for ch in idempotency_key)
        ):
            raise ValueError("OPEN_DOMAIN_IDEMPOTENCY_KEY_INVALID")
        if type(request.max_candidates) is not int or not 1 <= request.max_candidates <= 64:
            raise ValueError("OPEN_DOMAIN_CANDIDATE_BUDGET_INVALID")
        # The authenticated idempotency key, not an untrusted body field, owns the run ID.
        normalized_request = replace(request, request_id=idempotency_key)
        with self.tenant_context.bind(principal.tenant_ref):
            if self.tenant_context.current() != principal.tenant_ref:
                raise RuntimeError("OPEN_DOMAIN_TENANT_CONTEXT_BINDING_FAILED")
            authorized = self.claim_authorizer.authorize(
                principal, claim_id=request.claim.claim_id,
                scope_id=request.scope_id, action="open_domain:execute", now=instant,
            )
            if type(authorized) is not bool or not authorized:
                raise PermissionError("OPEN_DOMAIN_CLAIM_ACCESS_DENIED")
            allowed = self.rate_limiter.allow(
                tenant_ref=principal.tenant_ref,
                subject_ref=principal.subject_ref,
                operation="open_domain:execute",
                cost=request.max_candidates,
                now=instant,
            )
            if type(allowed) is not bool or not allowed:
                raise RuntimeError("OPEN_DOMAIN_TENANT_QUOTA_EXCEEDED")
            scope_snapshot = self.scope_resolver.resolve(
                principal, normalized_request, now=instant,
            )
            if not isinstance(scope_snapshot, OpenDomainScopeSnapshot):
                raise ValueError("OPEN_DOMAIN_SCOPE_RESOLVER_RETURNED_INVALID_SNAPSHOT")
            scope_issues = scope_snapshot.validate()
            if scope_issues:
                raise ValueError(
                    "OPEN_DOMAIN_SCOPE_RESOLVER_SNAPSHOT_INVALID|" + "|".join(scope_issues)
                )
            if (
                scope_snapshot.tenant_ref != principal.tenant_ref
                or scope_snapshot.scope_id != normalized_request.scope_id
                or scope_snapshot.claim_ref != normalized_request.claim.claim_id
                or scope_snapshot.target_ref != normalized_request.claim.subject_ref
                or ("open-domain-scope-sha256:" + scope_snapshot.scope_digest)
                    != normalized_request.scope_snapshot_ref
            ):
                raise PermissionError("OPEN_DOMAIN_SCOPE_RESOLVER_BINDING_MISMATCH")
            trusted_scope = self.scope_resolver.verify(
                scope_snapshot, principal, now=instant,
            )
            if type(trusted_scope) is not bool or not trusted_scope:
                raise PermissionError("OPEN_DOMAIN_SCOPE_SNAPSHOT_UNTRUSTED")
            target_contract_resolver = getattr(self.scope_resolver, "resolve_verified_target_contract", None)
            target_contract = (
                target_contract_resolver(scope_snapshot, principal, now=instant)
                if callable(target_contract_resolver) else None
            )
            structure_preclassification_evaluation = None
            if scope_snapshot.structure_preclassification is not None:
                if self.structure_preclassification_preflight_resolver is None:
                    raise PermissionError(
                        "OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_PREFLIGHT_REQUIRED"
                    )
                from .structure_preclassification import (
                    StructurePreclassificationEvaluationResult,
                    StructurePreclassificationEvaluationStatus,
                )
                structure_preclassification_evaluation = (
                    self.structure_preclassification_preflight_resolver(
                        normalized_request, scope_snapshot,
                    )
                )
                if not isinstance(
                    structure_preclassification_evaluation,
                    StructurePreclassificationEvaluationResult,
                ):
                    raise ValueError(
                        "OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_PREFLIGHT_RESULT_INVALID"
                    )
                if (
                    structure_preclassification_evaluation.preclassification_digest
                    != scope_snapshot.structure_preclassification.preclassification_digest
                ):
                    raise PermissionError(
                        "OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_PREFLIGHT_BINDING_MISMATCH"
                    )
                if structure_preclassification_evaluation.status is StructurePreclassificationEvaluationStatus.DETERMINATE:
                    plan = structure_preclassification_evaluation.plan
                    expected_plan = scope_snapshot.structure_preclassification.derive_plan()
                    classification_digests = tuple(
                        structure_preclassification_evaluation.classification_digests
                    )
                    expected_assessments = {
                        "preclassification:" + item.dimension.value + ":" + item.value
                        for item in scope_snapshot.structure_preclassification.assessments
                        if item.status.value == "CLASSIFIED"
                    }
                    expected_evidence = {
                        evidence_ref
                        for item in scope_snapshot.structure_preclassification.assessments
                        for evidence_ref in item.evidence_refs
                    }
                    expected_triggers = set(getattr(plan, "trigger_refs", ())) if plan is not None else set()
                    expected_participant_proofs = (
                        set(getattr(plan, "participant_proof_refs", ())) if plan is not None else set()
                    )
                    plan_digest = getattr(plan, "plan_digest", "")
                    result_digest = getattr(structure_preclassification_evaluation, "result_digest", "")
                    if (
                        not structure_preclassification_evaluation.deterministic_closed
                        or plan is None
                        or expected_plan is None
                        or plan != expected_plan
                        or len(classification_digests) != len(scope_snapshot.structure_preclassification.structure_refs)
                        or any(
                            not isinstance(value, str) or len(value) != 64
                            or any(ch not in "0123456789abcdef" for ch in value)
                            for value in classification_digests
                        )
                        or getattr(plan, "preclassification_digest", "")
                            != scope_snapshot.structure_preclassification.preclassification_digest
                        or getattr(plan, "structure_refs", ())
                            != scope_snapshot.structure_preclassification.structure_refs
                        or not isinstance(plan_digest, str) or len(plan_digest) != 64
                        or any(ch not in "0123456789abcdef" for ch in plan_digest)
                        or not isinstance(result_digest, str) or len(result_digest) != 64
                        or any(ch not in "0123456789abcdef" for ch in result_digest)
                        or not expected_assessments.issubset(set(
                            structure_preclassification_evaluation.verified_assessment_refs
                        ))
                        or not expected_evidence.issubset(set(
                            structure_preclassification_evaluation.verified_evidence_refs
                        ))
                        or not expected_triggers.issubset(set(
                            structure_preclassification_evaluation.verified_trigger_refs
                        ))
                        or not expected_participant_proofs.issubset(set(
                            structure_preclassification_evaluation.verified_participant_proof_refs
                        ))
                    ):
                        raise PermissionError(
                            "OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_PREFLIGHT_NOT_VERIFIED"
                        )
                if structure_preclassification_evaluation.status is not StructurePreclassificationEvaluationStatus.DETERMINATE:
                    blocked_status = structure_preclassification_evaluation.status.value
                    blocked_result = OpenDomainRunResult(
                        request_id=normalized_request.request_id,
                        claim_id=normalized_request.claim.claim_id,
                        scope_id=normalized_request.scope_id,
                        candidates=(),
                        completed_at=instant.isoformat(),
                        input_scope_digest=scope_snapshot.scope_digest,
                        result_scope_digest=scope_snapshot.scope_digest,
                        overall_status="PRECLASSIFICATION_" + blocked_status,
                    )
                    closure = self.closure_adapter.evaluate(
                        normalized_request, scope_snapshot, blocked_result,
                        outside_scope_policy=self.outside_scope_policy,
                        target_contract=target_contract,
                        structure_preclassification_evaluation=structure_preclassification_evaluation,
                    )
                    return replace(
                        blocked_result,
                        application_closure=closure,
                        overall_status=(
                            "APPLICATION_NOT_CLOSED" if not closure.application_closed
                            else "PRECLASSIFICATION_" + blocked_status
                        ),
                    )
            run_result = self.pipeline.run_scoped(
                normalized_request, scope_snapshot,
                tenant_ref=principal.tenant_ref,
                proofs=(),
                now=instant,
            )
            if not isinstance(run_result, OpenDomainRunResult):
                return run_result
            structure_information_evaluation = (
                self.structure_information_evaluation_resolver(
                    normalized_request, scope_snapshot, run_result,
                ) if self.structure_information_evaluation_resolver is not None else None
            )
            if (
                scope_snapshot.structure_preclassification is not None
                and structure_preclassification_evaluation is None
                and self.structure_preclassification_evaluation_resolver is not None
            ):
                structure_preclassification_evaluation = (
                    self.structure_preclassification_evaluation_resolver(
                        normalized_request, scope_snapshot, run_result,
                    )
                )
            closure = self.closure_adapter.evaluate(
                normalized_request, scope_snapshot, run_result,
                outside_scope_policy=self.outside_scope_policy,
                target_contract=target_contract,
                structure_information_evaluation=structure_information_evaluation,
                structure_preclassification_evaluation=structure_preclassification_evaluation,
            )
            overall_status = run_result.overall_status
            if not closure.application_closed:
                overall_status = "APPLICATION_NOT_CLOSED"
            elif closure.bound_result.disposition.value == "REJECTED_OUT_OF_SCOPE":
                overall_status = "REJECTED_OUT_OF_SCOPE"
            elif closure.bound_result.disposition.value == "SCOPE_EXPANSION_REQUESTED":
                overall_status = "SCOPE_EXPANSION_REQUESTED"
            elif not closure.deterministic_closed:
                overall_status = closure.bound_result.closure.status.value
            return replace(
                run_result, application_closure=closure, overall_status=overall_status,
            )
