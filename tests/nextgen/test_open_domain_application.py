import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from lcse_nextgen.evidence import ClaimRecord
from lcse_nextgen.open_domain import OpenDomainRequest
from lcse_nextgen.open_domain_application import (
    AuthenticatedPrincipal, OpenDomainApplicationService, TenantContextProvider,
)


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)


def principal(**overrides):
    values = {
        "subject_ref": "subject:alice",
        "tenant_ref": "tenant:alpha",
        "issuer_ref": "issuer:corp",
        "token_id": "token:abc123",
        "credential": "eyJhbGciOiJFZERTQSJ9.eyJzdWIiOiJhbGljZSJ9.signature",
        "capabilities": ("capability:open-domain:execute",),
        "issued_at": (NOW - timedelta(minutes=1)).isoformat(),
        "expires_at": (NOW + timedelta(minutes=10)).isoformat(),
    }
    values.update(overrides)
    return AuthenticatedPrincipal(**values)


def request(**overrides):
    claim = ClaimRecord(
        "claim:alpha", "subject:alpha", "predicate:valid", "object:alpha",
        "scope:alpha", "sem:1",
    )
    values = {
        "request_id": "untrusted-body-request-id",
        "claim": claim,
        "scope_id": claim.scope_id,
        "prompt": "Resolve this bounded claim",
        "max_candidates": 4,
    }
    values.update(overrides)
    return OpenDomainRequest(**values)


class PrincipalVerifier:
    def __init__(self, valid=True):
        self.valid = valid
    def verify(self, principal, *, now):
        return self.valid


class ClaimAuthorizer:
    def __init__(self, allowed=True):
        self.allowed = allowed
        self.calls = []
    def authorize(self, principal, *, claim_id, scope_id, action, now):
        self.calls.append((principal.tenant_ref, claim_id, scope_id, action))
        return self.allowed


class RateLimiter:
    def __init__(self, allowed=True):
        self.allowed = allowed
        self.calls = []
    def allow(self, **kwargs):
        self.calls.append(kwargs)
        return self.allowed


class Pipeline:
    def __init__(self, tenant_context):
        self.tenant_context = tenant_context
        self.calls = []
    def run(self, request, *, now):
        self.calls.append((request, now, self.tenant_context.current()))
        return SimpleNamespace(request_id=request.request_id)


def service(*, principal_valid=True, claim_allowed=True, quota_allowed=True):
    tenant_context = TenantContextProvider()
    pipeline = Pipeline(tenant_context)
    authorizer = ClaimAuthorizer(claim_allowed)
    limiter = RateLimiter(quota_allowed)
    app = OpenDomainApplicationService(
        pipeline, tenant_context, PrincipalVerifier(principal_valid),
        authorizer, limiter, clock=lambda: NOW,
    )
    return app, tenant_context, pipeline, authorizer, limiter


def test_application_service_binds_authenticated_tenant_and_overrides_body_request_id():
    app, tenant_context, pipeline, authorizer, limiter = service()
    result = app.execute(
        principal(), request(), idempotency_key="idem:request-001",
    )
    assert result.request_id == "idem:request-001"
    normalized, executed_at, tenant = pipeline.calls[0]
    assert normalized.request_id == "idem:request-001"
    assert executed_at == NOW
    assert tenant == "tenant:alpha"
    assert authorizer.calls == [(
        "tenant:alpha", "claim:alpha", "scope:alpha", "open_domain:execute",
    )]
    assert limiter.calls[0]["cost"] == 4
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        tenant_context.current()


@pytest.mark.parametrize(
    "principal_value,valid,match",
    [
        (principal(capabilities=()), True, "OPEN_DOMAIN_CAPABILITY_REQUIRED"),
        (principal(expires_at=(NOW - timedelta(seconds=1)).isoformat()), True, "OPEN_DOMAIN_PRINCIPAL_INVALID"),
        (principal(), False, "OPEN_DOMAIN_PRINCIPAL_INVALID"),
    ],
)
def test_application_service_rejects_untrusted_or_unauthorized_principals(principal_value, valid, match):
    app, _, pipeline, _, _ = service(principal_valid=valid)
    with pytest.raises(PermissionError, match=match):
        app.execute(principal_value, request(), idempotency_key="idem:001")
    assert pipeline.calls == []


def test_application_service_rejects_cross_scope_claim_and_unauthorized_claim():
    app, _, pipeline, _, _ = service()
    with pytest.raises(ValueError, match="OPEN_DOMAIN_CLAIM_SCOPE_BINDING_INVALID"):
        app.execute(
            principal(), request(scope_id="scope:other"),
            idempotency_key="idem:001",
        )
    denied, _, denied_pipeline, _, _ = service(claim_allowed=False)
    with pytest.raises(PermissionError, match="OPEN_DOMAIN_CLAIM_ACCESS_DENIED"):
        denied.execute(principal(), request(), idempotency_key="idem:002")
    assert pipeline.calls == [] and denied_pipeline.calls == []


def test_application_service_enforces_tenant_quota_and_idempotency_key_shape():
    app, _, pipeline, _, _ = service(quota_allowed=False)
    with pytest.raises(RuntimeError, match="OPEN_DOMAIN_TENANT_QUOTA_EXCEEDED"):
        app.execute(principal(), request(), idempotency_key="idem:001")
    with pytest.raises(ValueError, match="OPEN_DOMAIN_IDEMPOTENCY_KEY_INVALID"):
        service()[0].execute(principal(), request(), idempotency_key="bad\nkey")
    assert pipeline.calls == []


def test_tenant_context_isolated_across_concurrent_async_tasks():
    provider = TenantContextProvider()

    async def work(tenant):
        with provider.bind(tenant):
            await asyncio.sleep(0)
            return provider.current()

    async def main():
        return await asyncio.gather(work("tenant:one"), work("tenant:two"))

    assert asyncio.run(main()) == ["tenant:one", "tenant:two"]
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        provider.current()


def test_tenant_context_is_reset_when_pipeline_raises():
    tenant_context = TenantContextProvider()

    class FailingPipeline:
        def run(self, request, *, now):
            assert tenant_context.current() == "tenant:alpha"
            raise RuntimeError("pipeline failure")

    app = OpenDomainApplicationService(
        FailingPipeline(), tenant_context, PrincipalVerifier(),
        ClaimAuthorizer(), RateLimiter(), clock=lambda: NOW,
    )
    with pytest.raises(RuntimeError, match="pipeline failure"):
        app.execute(
            principal(), request(), idempotency_key="idem:failure",
        )
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        tenant_context.current()
