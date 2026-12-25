import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from lcse_nextgen.api import create_fastapi_app


class APIClient:
    def __init__(self, app):
        self.app = app

    def request(self, method, path, **kwargs):
        async def send():
            transport = httpx.ASGITransport(app=self.app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver",
            ) as client:
                return await client.request(method, path, **kwargs)
        return asyncio.run(send())

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)


ISSUER = "https://identity.example.test"
NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)


class FakeService:
    def __init__(self):
        self.calls = []

    def execute(self, principal, request, *, idempotency_key):
        self.calls.append((principal, request, idempotency_key))
        return {
            "request_id": idempotency_key,
            "tenant_ref": principal.tenant_ref,
            "claim_id": request.claim.claim_id,
            "status": "LOCAL_STRUCTURE_PRESENTATION",
        }


class FakeProtocolApplication:
    def __init__(self, application_service, *, error=None):
        self.application_service = application_service
        self.error = error
        self.calls = []

    def execute_and_handoff(self, principal, request, *, idempotency_key, candidate_id):
        self.calls.append((principal, request, idempotency_key, candidate_id))
        if self.error is not None:
            raise self.error
        return {
            "request_id": idempotency_key,
            "candidate_id": candidate_id,
            "status": "RULE_PROTOCOL_HANDOFF_ACCEPTED",
        }


def make_token(private):
    claims = {
        "iss": ISSUER,
        "sub": "alice",
        "aud": "lcse-open-domain",
        "iat": int(NOW.timestamp()),
        "exp": int((NOW + timedelta(minutes=5)).timestamp()),
        "jti": "jwt-api-1",
        "tenant_ref": "tenant:api",
        "capabilities": ["capability:open-domain:execute"],
    }
    return jwt.encode(claims, private, algorithm="RS256", headers={"kid": "key-1"})


def payload():
    return {
        "claim": {
            "claim_id": "claim:api",
            "subject_ref": "subject:alice",
            "predicate_ref": "predicate:can-execute",
            "object_ref": "object:target",
            "scope_id": "scope:api",
            "semantics_version": "v1",
        },
        "scope_id": "scope:api",
        "prompt": "Find a local structure presentation",
        "max_candidates": 4,
        "scope_snapshot_ref": "open-domain-scope-sha256:" + "0" * 64,
    }


def client(*, readiness=True, max_body_bytes=1024):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    service = FakeService()
    app = create_fastapi_app(
        SimpleNamespace(service=service, verify_schema=lambda: readiness),
        max_body_bytes=max_body_bytes,
    )
    return APIClient(app), service, make_token(private)


def test_api_accepts_bearer_and_uses_idempotency_header_as_request_id():
    client_, service, token = client()
    response = client_.post(
        "/v1/open-domain/runs",
        headers={"Authorization": "Bearer " + token, "Idempotency-Key": "run:api-001"},
        json=payload(),
    )
    assert response.status_code == 200
    assert response.json()["request_id"] == "run:api-001"
    assert response.json()["tenant_ref"] == "tenant:api"
    assert service.calls[0][1].request_id == "run:api-001"
    assert service.calls[0][2] == "run:api-001"


def test_api_rejects_missing_bearer_and_missing_idempotency_key():
    client_, _, token = client()
    response = client_.post(
        "/v1/open-domain/runs",
        headers={"Idempotency-Key": "run:api-002"},
        json=payload(),
    )
    assert response.status_code == 401
    response = client_.post(
        "/v1/open-domain/runs",
        headers={"Authorization": "Bearer " + token},
        json=payload(),
    )
    assert response.status_code == 422


def test_api_readiness_and_body_limit_fail_closed():
    client_, _, _ = client(readiness=False)
    assert client_.get("/health/live").status_code == 200
    assert client_.get("/health/ready").status_code == 503

    small_client, _, token = client(max_body_bytes=1024)
    response = small_client.post(
        "/v1/open-domain/runs",
        headers={
            "Authorization": "Bearer " + token,
            "Idempotency-Key": "run:api-003",
            "Content-Type": "application/json",
        },
        content=b"x" * 2048,
    )
    assert response.status_code == 413


def test_api_maps_tenant_quota_to_429():
    class QuotaService:
        def execute(self, principal, request, *, idempotency_key):
            raise RuntimeError("OPEN_DOMAIN_TENANT_QUOTA_EXCEEDED")

    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    app = create_fastapi_app(SimpleNamespace(
        service=QuotaService(), verify_schema=lambda: True,
    ))
    response = APIClient(app).post(
        "/v1/open-domain/runs",
        headers={
            "Authorization": "Bearer " + make_token(private),
            "Idempotency-Key": "run:api-004",
        },
        json=payload(),
    )
    assert response.status_code == 429


def test_api_separates_invalid_bearer_from_authorization_denial():
    client_, _, token = client()
    invalid = client_.post(
        "/v1/open-domain/runs",
        headers={"Authorization": "Bearer invalid.token.value", "Idempotency-Key": "run:api-005"},
        json=payload(),
    )
    assert invalid.status_code == 401

    class DeniedService:
        def execute(self, principal, request, *, idempotency_key):
            raise PermissionError("OPEN_DOMAIN_CLAIM_ACCESS_DENIED")

    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    app = create_fastapi_app(SimpleNamespace(
        service=DeniedService(), verify_schema=lambda: True,
    ))
    denied = APIClient(app).post(
        "/v1/open-domain/runs",
        headers={
            "Authorization": "Bearer " + make_token(private),
            "Idempotency-Key": "run:api-006",
        },
        json=payload(),
    )
    assert denied.status_code == 403


def test_api_rejects_missing_claim_fields_as_client_error():
    client_, _, token = client()
    response = client_.post(
        "/v1/open-domain/runs",
        headers={"Authorization": "Bearer " + token, "Idempotency-Key": "run:api-007"},
        json={"scope_id": "scope:api", "prompt": "missing claim"},
    )
    assert response.status_code == 422


def test_protocol_handoff_api_uses_same_authenticated_application_and_trusted_service():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    service = FakeService()
    protocol = FakeProtocolApplication(service)
    app = create_fastapi_app(
        SimpleNamespace(service=service, verify_schema=lambda: True),
        protocol_application=protocol,
        protocol_readiness_probe=lambda: True,
    )
    body = payload()
    body["candidate_id"] = "candidate:api"
    body["sir"] = {"caller_authored": "must be ignored"}
    response = APIClient(app).post(
        "/v1/open-domain/protocol-handoffs",
        headers={
            "Authorization": "Bearer " + make_token(private),
            "Idempotency-Key": "run:api-protocol-001",
        },
        json=body,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "RULE_PROTOCOL_HANDOFF_ACCEPTED"
    principal, request, idempotency_key, candidate_id = protocol.calls[0]
    assert principal.tenant_ref == "tenant:api"
    assert request.request_id == "run:api-protocol-001"
    assert idempotency_key == "run:api-protocol-001"
    assert candidate_id == "candidate:api"
    assert service.calls == []


def test_protocol_handoff_api_maps_relation_gate_to_conflict():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    service = FakeService()
    protocol = FakeProtocolApplication(
        service, error=ValueError("OPEN_DOMAIN_PROTOCOL_RELATION_GATE_NOT_SATISFIED"),
    )
    app = create_fastapi_app(
        SimpleNamespace(service=service, verify_schema=lambda: True),
        protocol_application=protocol,
        protocol_readiness_probe=lambda: True,
    )
    body = payload()
    body["candidate_id"] = "candidate:api"
    response = APIClient(app).post(
        "/v1/open-domain/protocol-handoffs",
        headers={
            "Authorization": "Bearer " + make_token(private),
            "Idempotency-Key": "run:api-protocol-002",
        },
        json=body,
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "OPEN_DOMAIN_PROTOCOL_RELATION_GATE_NOT_SATISFIED"


def test_protocol_handoff_api_surfaces_retryable_identity_search_incomplete():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    service = FakeService()
    protocol = FakeProtocolApplication(
        service, error=RuntimeError("OPEN_DOMAIN_PROTOCOL_IDENTITY_SEARCH_INCOMPLETE_RETRYABLE"),
    )
    app = create_fastapi_app(
        SimpleNamespace(service=service, verify_schema=lambda: True),
        protocol_application=protocol,
        protocol_readiness_probe=lambda: True,
    )
    body = payload()
    body["candidate_id"] = "candidate:api"
    response = APIClient(app).post(
        "/v1/open-domain/protocol-handoffs",
        headers={
            "Authorization": "Bearer " + make_token(private),
            "Idempotency-Key": "run:api-protocol-003",
        },
        json=body,
    )
    assert response.status_code == 503
    assert response.headers["retry-after"] == "1"
    assert response.json()["detail"]["code"] == "OPEN_DOMAIN_PROTOCOL_IDENTITY_SEARCH_INCOMPLETE_RETRYABLE"


def test_protocol_handoff_api_requires_protocol_readiness_and_is_not_exposed_without_service():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    service = FakeService()
    protocol = FakeProtocolApplication(service)
    import pytest
    with pytest.raises(ValueError, match="OPEN_DOMAIN_API_PROTOCOL_READINESS_PROBE_REQUIRED"):
        create_fastapi_app(
            SimpleNamespace(service=service, verify_schema=lambda: True),
            protocol_application=protocol,
        )
    client_, _, token = client()
    response = client_.post(
        "/v1/open-domain/protocol-handoffs",
        headers={
            "Authorization": "Bearer " + token,
            "Idempotency-Key": "run:api-protocol-004",
        },
        json={**payload(), "candidate_id": "candidate:api"},
    )
    assert response.status_code == 404

    app = create_fastapi_app(
        SimpleNamespace(service=service, verify_schema=lambda: True),
        protocol_application=protocol,
        protocol_readiness_probe=lambda: False,
    )
    assert APIClient(app).get("/health/ready").status_code == 503
