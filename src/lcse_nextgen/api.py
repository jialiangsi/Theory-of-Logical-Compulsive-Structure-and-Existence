"""Optional FastAPI service boundary for authenticated OpenDomain execution."""
from __future__ import annotations

from datetime import datetime, timezone
from dataclasses import asdict, fields, is_dataclass
from enum import Enum
from typing import Any, Callable, Mapping

from .evidence import ClaimRecord
from .open_domain import OpenDomainRequest
from .open_domain_application import AuthenticatedPrincipal


class CredentialError(PermissionError):
    """Bearer credential is missing, malformed or cannot be decoded."""


def _principal_from_bearer(authorization: str | None) -> AuthenticatedPrincipal:
    if (
        not isinstance(authorization, str)
        or not authorization.startswith("Bearer ")
        or len(authorization) > 16400
    ):
        raise CredentialError("BEARER_CREDENTIAL_REQUIRED")
    token = authorization[7:].strip()
    if not token or len(token) > 16384 or token.count(".") != 2:
        raise CredentialError("BEARER_CREDENTIAL_INVALID")
    try:
        import jwt
        header = jwt.get_unverified_header(token)
        if (
            not isinstance(header, dict)
            or header.get("alg") not in {"RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "EdDSA"}
            or not isinstance(header.get("kid"), str)
            or not header["kid"]
        ):
            raise ValueError("BEARER_HEADER_INVALID")
        claims = jwt.decode(
            token,
            options={
                "verify_signature": False, "verify_exp": False, "verify_iat": False,
                "verify_nbf": False, "verify_iss": False, "verify_aud": False,
            },
            algorithms=["RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "EdDSA"],
        )
        if not isinstance(claims, dict):
            raise ValueError("BEARER_CLAIMS_INVALID")
        issuer = claims.get("iss")
        subject = claims.get("sub")
        tenant_ref = claims.get("tenant_ref")
        token_id = claims.get("jti")
        capabilities = claims.get("capabilities")
        issued_at = claims.get("iat")
        expires_at = claims.get("exp")
        if (
            not isinstance(issuer, str) or not issuer
            or not isinstance(subject, str) or not subject
            or not isinstance(tenant_ref, str) or not tenant_ref.startswith("tenant:")
            or not isinstance(token_id, str) or not token_id
            or not isinstance(capabilities, list)
            or any(not isinstance(item, str) for item in capabilities)
            or type(issued_at) not in (int, float)
            or type(expires_at) not in (int, float)
        ):
            raise ValueError("BEARER_CLAIMS_INVALID")
        issued = datetime.fromtimestamp(issued_at, timezone.utc).isoformat()
        expires = datetime.fromtimestamp(expires_at, timezone.utc).isoformat()
        return AuthenticatedPrincipal(
            subject_ref="subject:" + subject,
            tenant_ref=tenant_ref,
            issuer_ref="issuer:" + issuer,
            token_id="token:" + token_id,
            credential=token,
            capabilities=tuple(sorted(capabilities)),
            issued_at=issued,
            expires_at=expires,
        )
    except Exception:
        raise CredentialError("BEARER_CREDENTIAL_INVALID") from None


def _jsonable(value: Any):
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("API_RESPONSE_DATETIME_MUST_BE_AWARE")
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return {item.name: _jsonable(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonable(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError("API_RESPONSE_NOT_JSON_SERIALIZABLE")


class RequestBodyLimitMiddleware:
    """Bound request bytes before JSON parsing; upstream proxy limits remain required."""

    def __init__(self, app, *, max_body_bytes: int):
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", ()))
        declared = headers.get(b"content-length")
        if declared is not None:
            try:
                if int(declared) > self.max_body_bytes:
                    await self._reject(send)
                    return
            except ValueError:
                await self._reject(send, status=400)
                return
        total = 0

        async def limited_receive():
            nonlocal total
            message = await receive()
            if message.get("type") == "http.request":
                total += len(message.get("body", b""))
                if total > self.max_body_bytes:
                    raise _RequestBodyTooLarge()
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _RequestBodyTooLarge:
            await self._reject(send)

    @staticmethod
    async def _reject(send, status: int = 413):
        body = b'{"error":"request_body_too_large"}' if status == 413 else b'{"error":"invalid_content_length"}'
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"),
                                (b"content-length", str(len(body)).encode("ascii"))]})
        await send({"type": "http.response.body", "body": body})


class _RequestBodyTooLarge(Exception):
    pass


def create_fastapi_app(
    application: Any,
    *,
    readiness_probe: Callable[[], bool] | None = None,
    max_body_bytes: int = 1_048_576,
    protocol_application: Any | None = None,
    protocol_readiness_probe: Callable[[], bool] | None = None,
):
    """Create a no-CORS-by-default API; all write execution stays in application service."""
    try:
        from fastapi import FastAPI, Header, HTTPException
        from fastapi.responses import JSONResponse
    except ImportError:
        raise RuntimeError("FASTAPI_OPTIONAL_DEPENDENCY_REQUIRED") from None
    if not callable(getattr(getattr(application, "service", None), "execute", None)):
        raise ValueError("OPEN_DOMAIN_API_APPLICATION_INVALID")
    if type(max_body_bytes) is not int or not 1024 <= max_body_bytes <= 16 * 1024 * 1024:
        raise ValueError("OPEN_DOMAIN_API_BODY_LIMIT_INVALID")
    probe = readiness_probe or getattr(application, "verify_schema", None)
    if not callable(probe):
        raise ValueError("OPEN_DOMAIN_API_READINESS_PROBE_REQUIRED")
    if protocol_application is not None:
        if not callable(getattr(protocol_application, "execute_and_handoff", None)):
            raise ValueError("OPEN_DOMAIN_API_PROTOCOL_APPLICATION_INVALID")
        if getattr(protocol_application, "application_service", None) is not application.service:
            raise ValueError("OPEN_DOMAIN_API_PROTOCOL_APPLICATION_MISMATCH")
        if not callable(protocol_readiness_probe):
            raise ValueError("OPEN_DOMAIN_API_PROTOCOL_READINESS_PROBE_REQUIRED")
    elif protocol_readiness_probe is not None:
        raise ValueError("OPEN_DOMAIN_API_PROTOCOL_READINESS_PROBE_WITHOUT_APPLICATION")

    app = FastAPI(
        title="LCSE OpenDomain API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.add_middleware(RequestBodyLimitMiddleware, max_body_bytes=max_body_bytes)

    @app.get("/health/live")
    def live():
        return {"status": "live"}

    @app.get("/health/ready")
    def ready():
        try:
            healthy = probe()
            if protocol_application is not None:
                protocol_healthy = protocol_readiness_probe()
                healthy = healthy is True and protocol_healthy is True
        except Exception:
            healthy = False
        if type(healthy) is not bool or not healthy:
            return JSONResponse(status_code=503, content={"status": "not_ready"})
        return {"status": "ready"}

    @app.post("/v1/open-domain/runs")
    def create_run(
        payload: dict,
        authorization: str | None = Header(default=None, alias="Authorization"),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        try:
            principal = _principal_from_bearer(authorization)
            claim_payload = payload.get("claim")
            if not isinstance(claim_payload, dict):
                raise ValueError("OPEN_DOMAIN_CLAIM_REQUIRED")
            claim = ClaimRecord(
                claim_id=claim_payload["claim_id"],
                subject_ref=claim_payload["subject_ref"],
                predicate_ref=claim_payload["predicate_ref"],
                object_ref=claim_payload["object_ref"],
                scope_id=claim_payload["scope_id"],
                semantics_version=claim_payload["semantics_version"],
            )
            if not isinstance(idempotency_key, str):
                raise ValueError("IDEMPOTENCY_KEY_REQUIRED")
            request = OpenDomainRequest(
                request_id=idempotency_key,
                claim=claim,
                scope_id=payload["scope_id"],
                prompt=payload["prompt"],
                max_candidates=payload.get("max_candidates", 8),
                scope_snapshot_ref=payload["scope_snapshot_ref"],
            )
            result = application.service.execute(
                principal, request, idempotency_key=idempotency_key,
            )
            return _jsonable(result)
        except CredentialError:
            raise HTTPException(status_code=401, detail="invalid_bearer_credential") from None
        except PermissionError as exc:
            status = 401 if str(exc) in {
                "OPEN_DOMAIN_PRINCIPAL_REQUIRED", "OPEN_DOMAIN_PRINCIPAL_INVALID",
            } else 403
            raise HTTPException(
                status_code=status, detail="authentication_or_authorization_failed",
            ) from None
        except (ValueError, KeyError, TypeError):
            raise HTTPException(status_code=422, detail="invalid_open_domain_request") from None
        except RuntimeError as exc:
            if str(exc) == "OPEN_DOMAIN_TENANT_QUOTA_EXCEEDED":
                raise HTTPException(status_code=429, detail="tenant_quota_exceeded") from None
            raise HTTPException(status_code=503, detail="open_domain_service_unavailable") from None

    if protocol_application is not None:
        @app.post("/v1/open-domain/protocol-handoffs")
        def create_protocol_handoff(
            payload: dict,
            authorization: str | None = Header(default=None, alias="Authorization"),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
        ):
            try:
                principal = _principal_from_bearer(authorization)
                claim_payload = payload.get("claim")
                if not isinstance(claim_payload, dict):
                    raise ValueError("OPEN_DOMAIN_CLAIM_REQUIRED")
                claim = ClaimRecord(
                    claim_id=claim_payload["claim_id"],
                    subject_ref=claim_payload["subject_ref"],
                    predicate_ref=claim_payload["predicate_ref"],
                    object_ref=claim_payload["object_ref"],
                    scope_id=claim_payload["scope_id"],
                    semantics_version=claim_payload["semantics_version"],
                )
                if not isinstance(idempotency_key, str):
                    raise ValueError("IDEMPOTENCY_KEY_REQUIRED")
                request = OpenDomainRequest(
                    request_id=idempotency_key,
                    claim=claim,
                    scope_id=payload["scope_id"],
                    prompt=payload["prompt"],
                    max_candidates=payload.get("max_candidates", 8),
                    scope_snapshot_ref=payload["scope_snapshot_ref"],
                )
                result = protocol_application.execute_and_handoff(
                    principal,
                    request,
                    idempotency_key=idempotency_key,
                    candidate_id=payload.get("candidate_id"),
                )
                return _jsonable(result)
            except CredentialError:
                raise HTTPException(status_code=401, detail="invalid_bearer_credential") from None
            except PermissionError as exc:
                status = 401 if str(exc) in {
                    "OPEN_DOMAIN_PRINCIPAL_REQUIRED", "OPEN_DOMAIN_PRINCIPAL_INVALID",
                } else 403
                raise HTTPException(
                    status_code=status, detail="authentication_or_authorization_failed",
                ) from None
            except ValueError as exc:
                code = str(exc)
                if code in {
                    "OPEN_DOMAIN_PROTOCOL_RELATION_GATE_NOT_SATISFIED",
                    "OPEN_DOMAIN_PROTOCOL_CANDIDATE_NOT_EXECUTABLE",
                    "OPEN_DOMAIN_PROTOCOL_CANDIDATE_SELECTION_NOT_UNIQUE",
                }:
                    raise HTTPException(
                        status_code=409, detail={"code": code},
                    ) from None
                raise HTTPException(
                    status_code=422, detail={"code": "invalid_open_domain_protocol_request"},
                ) from None
            except RuntimeError as exc:
                code = str(exc)
                if code == "OPEN_DOMAIN_TENANT_QUOTA_EXCEEDED":
                    raise HTTPException(status_code=429, detail="tenant_quota_exceeded") from None
                if code == "OPEN_DOMAIN_PROTOCOL_IDENTITY_SEARCH_INCOMPLETE_RETRYABLE":
                    raise HTTPException(
                        status_code=503,
                        detail={"code": code},
                        headers={"Retry-After": "1"},
                    ) from None
                raise HTTPException(status_code=503, detail="open_domain_service_unavailable") from None

    @app.exception_handler(Exception)
    async def unhandled_exception(_request, _exc):
        return JSONResponse(status_code=500, content={"error": "internal_server_error"})

    return app
