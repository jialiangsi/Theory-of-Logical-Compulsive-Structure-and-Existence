"""Authenticated application-to-RuleProtocol orchestration for OpenDomain.

The orchestration accepts no caller/model-authored SIR. A trusted deterministic
builder must derive and verify the SIR against the exact admitted candidate and
frozen OpenDomain result while the authenticated tenant context is bound.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Protocol

from .candidates import CandidateState
from .open_domain import OpenDomainRequest, OpenDomainRunResult
from .model import FourValue
from .open_domain_application import AuthenticatedPrincipal, TenantContextProvider
from .open_domain_protocol_bridge import (
    OpenDomainProtocolHandoffResult,
    OpenDomainProtocolHandoffService,
)
from .sir_v2 import SIRModuleV2


class TrustedOpenDomainSIRBuilder(Protocol):
    """Deterministic, policy-controlled SIR construction and binding verifier."""

    def build(
        self, principal: AuthenticatedPrincipal, request: OpenDomainRequest,
        result: OpenDomainRunResult, candidate_id: str,
    ) -> SIRModuleV2: ...

    def verify(
        self, sir: SIRModuleV2, principal: AuthenticatedPrincipal,
        request: OpenDomainRequest, result: OpenDomainRunResult,
        candidate_id: str,
    ) -> bool: ...


@dataclass(frozen=True)
class OpenDomainProtocolApplicationResult:
    open_domain_result: OpenDomainRunResult
    sir: SIRModuleV2
    handoff: OpenDomainProtocolHandoffResult


class OpenDomainProtocolApplicationService:
    """Compose authenticated OpenDomain admission with the fail-closed bridge."""

    def __init__(
        self, application: Any, handoff_service: OpenDomainProtocolHandoffService,
        sir_builder: TrustedOpenDomainSIRBuilder,
        *, clock: Callable[[], datetime] | None = None,
    ):
        application_service = getattr(application, "service", application)
        tenant_context = getattr(application, "tenant_context", None)
        if not callable(getattr(application_service, "execute", None)):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_APPLICATION_SERVICE_INVALID")
        if not isinstance(tenant_context, TenantContextProvider):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_TENANT_CONTEXT_INVALID")
        if not callable(getattr(handoff_service, "handoff", None)):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_HANDOFF_SERVICE_INVALID")
        if not callable(getattr(sir_builder, "build", None)) or not callable(
            getattr(sir_builder, "verify", None)
        ):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_TRUSTED_SIR_BUILDER_REQUIRED")
        if getattr(application_service, "tenant_context", tenant_context) is not tenant_context:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_TENANT_CONTEXT_MISMATCH")
        inherited_clock = getattr(application_service, "clock", None)
        resolved_clock = clock or inherited_clock or (lambda: datetime.now(timezone.utc))
        if not callable(resolved_clock):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CLOCK_INVALID")
        self.application_service = application_service
        self.tenant_context = tenant_context
        self.handoff_service = handoff_service
        self.sir_builder = sir_builder
        # Share the exact evaluation clock with OpenDomain so a frozen run
        # result and its protocol handoff are checked at one coherent instant.
        self.clock = resolved_clock

    def execute_and_handoff(
        self, principal: AuthenticatedPrincipal, request: OpenDomainRequest, *,
        idempotency_key: str, candidate_id: str,
    ) -> OpenDomainProtocolApplicationResult:
        if not isinstance(principal, AuthenticatedPrincipal):
            raise PermissionError("OPEN_DOMAIN_PRINCIPAL_REQUIRED")
        if not isinstance(request, OpenDomainRequest):
            raise ValueError("OPEN_DOMAIN_REQUEST_INVALID")
        if (
            not isinstance(candidate_id, str) or not candidate_id.startswith("candidate:")
            or len(candidate_id) > 512
            or any(ch.isspace() or ord(ch) < 32 for ch in candidate_id)
        ):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_ID_INVALID")

        # Authentication, claim authorization, quota and trusted scope resolution
        # happen inside the application service before a candidate is returned.
        result = self.application_service.execute(
            principal, request, idempotency_key=idempotency_key,
        )
        if not isinstance(result, OpenDomainRunResult):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_RUN_RESULT_INVALID")
        if (
            result.request_id != idempotency_key
            or result.claim_id != request.claim.claim_id
            or result.scope_id != request.scope_id
        ):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_RUN_BINDING_MISMATCH")
        closure = result.application_closure
        if closure is None or not getattr(closure, "application_closed", False):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_APPLICATION_NOT_CLOSED")
        if getattr(getattr(closure, "bound_result", None), "disposition", None) is not None and (
            closure.bound_result.disposition.value in {"REJECTED_OUT_OF_SCOPE", "SCOPE_EXPANSION_REQUESTED"}
        ):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_SCOPE_DISPOSITION_BLOCKED")
        # Non-terminal P_id search exhaustion is retryable under the same
        # frozen request/scope; it is not a candidate-selection failure.
        if result.overall_status == "IDENTITY_SEARCH_INCOMPLETE_RETRYABLE":
            raise RuntimeError(
                "OPEN_DOMAIN_PROTOCOL_IDENTITY_SEARCH_INCOMPLETE_RETRYABLE"
            )
        # Evaluate the relation gate before candidate lookup. A correctly
        # blocked relation-bearing run may have no candidates at all, and its
        # failure must remain the relation gate, not a misleading candidate error.
        if result.relation_value not in {"NOT_REQUIRED", "SATISFIED", "TRUE"}:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_RELATION_GATE_NOT_SATISFIED")
        if not getattr(closure, "deterministic_closed", False):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_APPLICATION_NOT_DETERMINISTICALLY_CLOSED")
        if result.overall_status != "COMPLETED":
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_NOT_EXECUTABLE")
        matches = [item for item in result.candidates if item.candidate_id == candidate_id]
        if len(matches) != 1:
            raise ValueError(
                "OPEN_DOMAIN_PROTOCOL_CANDIDATE_SELECTION_NOT_UNIQUE:"
                + str(len(matches))
            )
        candidate = matches[0]
        if (
            candidate.admissible is not True
            or candidate.state is not CandidateState.VALIDATED_WITHIN_SCOPE
            or candidate.evidence_value != FourValue.TRUE.value
            or result.scope_reduction_required
            or result.identity_revalidation_required
        ):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_NOT_EXECUTABLE")

        # The application boundary has already authenticated the principal. Rebind
        # its exact tenant while building/verifying SIR and invoking the bridge.
        with self.tenant_context.bind(principal.tenant_ref):
            if self.tenant_context.current() != principal.tenant_ref:
                raise RuntimeError("OPEN_DOMAIN_PROTOCOL_TENANT_BINDING_FAILED")
            sir = self.sir_builder.build(principal, request, result, candidate_id)
            if not isinstance(sir, SIRModuleV2):
                raise ValueError("OPEN_DOMAIN_PROTOCOL_SIR_BUILDER_OUTPUT_INVALID")
            if self.sir_builder.verify(
                sir, principal, request, result, candidate_id,
            ) is not True:
                raise PermissionError("OPEN_DOMAIN_PROTOCOL_SIR_BINDING_UNTRUSTED")
            instant = self.clock()
            if not isinstance(instant, datetime) or instant.tzinfo is None:
                raise ValueError("OPEN_DOMAIN_PROTOCOL_CLOCK_INVALID")
            handoff = self.handoff_service.handoff(
                result, candidate_id, sir, now=instant,
            )
            if (
                not isinstance(handoff, OpenDomainProtocolHandoffResult)
                or handoff.candidate_id != candidate_id
                or handoff.sir_hash == ""
                or handoff.protocol_hash == ""
            ):
                raise RuntimeError("OPEN_DOMAIN_PROTOCOL_HANDOFF_RESULT_INVALID")
            return OpenDomainProtocolApplicationResult(result, sir, handoff)
