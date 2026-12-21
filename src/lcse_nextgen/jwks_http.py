"""Pinned HTTPS JWKS transport with redirect, host and response-size controls."""
from __future__ import annotations

import ipaddress
import json
from typing import Any
from urllib.parse import urlsplit


class SafeJwksHttpFetcher:
    """Fetch one configured issuer JWKS URL; never derive URLs from untrusted JWT claims.

    A custom httpx transport is available for tests or a deployment-managed,
    certificate-pinned transport. Production defaults to httpx TLS verification.
    """

    def __init__(
        self,
        *,
        issuer: str,
        jwks_url: str,
        allowed_hosts: tuple[str, ...],
        timeout_seconds: float = 5.0,
        max_response_bytes: int = 262_144,
        transport: Any = None,
    ):
        if not isinstance(issuer, str) or any(
            ch.isspace() or ord(ch) < 33 for ch in issuer
        ):
            raise ValueError("JWKS_HTTP_ISSUER_INVALID")
        issuer_parts = urlsplit(issuer)
        if (
            issuer_parts.scheme != "https" or not issuer_parts.hostname
            or issuer_parts.username is not None or issuer_parts.password is not None
            or issuer_parts.query or issuer_parts.fragment
        ):
            raise ValueError("JWKS_HTTP_ISSUER_INVALID")
        if not isinstance(jwks_url, str) or len(jwks_url) > 2048:
            raise ValueError("JWKS_HTTP_URL_INVALID")
        parsed = urlsplit(jwks_url)
        host = (parsed.hostname or "").lower().rstrip(".")
        try:
            ipaddress.ip_address(host)
            host_is_ip = True
        except ValueError:
            host_is_ip = False
        if (
            host_is_ip
            or
            parsed.scheme != "https" or not host
            or parsed.port not in (None, 443)
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment
        ):
            raise ValueError("JWKS_HTTP_URL_MUST_BE_PINNED_HTTPS")
        if (
            not isinstance(allowed_hosts, tuple) or not allowed_hosts
            or any(not isinstance(item, str) or not item.strip() for item in allowed_hosts)
        ):
            raise ValueError("JWKS_HTTP_HOST_ALLOWLIST_REQUIRED")
        normalized_hosts = tuple(item.lower().rstrip(".") for item in allowed_hosts)
        if len(normalized_hosts) != len(set(normalized_hosts)) or host not in normalized_hosts:
            raise ValueError("JWKS_HTTP_HOST_NOT_ALLOWLISTED")
        if type(timeout_seconds) not in (int, float) or not 0.1 <= timeout_seconds <= 10:
            raise ValueError("JWKS_HTTP_TIMEOUT_INVALID")
        if type(max_response_bytes) is not int or not 1024 <= max_response_bytes <= 1_048_576:
            raise ValueError("JWKS_HTTP_RESPONSE_LIMIT_INVALID")
        if transport is not None and not callable(getattr(transport, "handle_request", None)):
            raise ValueError("JWKS_HTTP_TRANSPORT_INVALID")
        self.issuer = issuer
        self.jwks_url = jwks_url
        self.allowed_hosts = normalized_hosts
        self.timeout_seconds = float(timeout_seconds)
        self.max_response_bytes = max_response_bytes
        self.transport = transport

    def __call__(self, issuer: str) -> dict[str, Any]:
        if issuer != self.issuer:
            raise RuntimeError("JWKS_HTTP_ISSUER_MISMATCH")
        try:
            import httpx
            kwargs = {
                "verify": True,
                "follow_redirects": False,
                "timeout": httpx.Timeout(self.timeout_seconds),
                "trust_env": False,
                "limits": httpx.Limits(max_connections=2, max_keepalive_connections=1),
            }
            if self.transport is not None:
                kwargs["transport"] = self.transport
            with httpx.Client(**kwargs) as client:
                with client.stream(
                    "GET", self.jwks_url,
                    headers={"Accept": "application/jwk-set+json, application/json"},
                ) as response:
                    if response.status_code != 200:
                        raise ValueError("JWKS_HTTP_STATUS_INVALID")
                    content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                    if content_type not in {"application/json", "application/jwk-set+json"}:
                        raise ValueError("JWKS_HTTP_CONTENT_TYPE_INVALID")
                    declared = response.headers.get("content-length")
                    if declared is not None:
                        try:
                            if int(declared) < 1 or int(declared) > self.max_response_bytes:
                                raise ValueError("JWKS_HTTP_CONTENT_LENGTH_INVALID")
                        except ValueError:
                            raise ValueError("JWKS_HTTP_CONTENT_LENGTH_INVALID") from None
                    chunks = []
                    total = 0
                    for chunk in response.iter_bytes():
                        total += len(chunk)
                        if total > self.max_response_bytes:
                            raise ValueError("JWKS_HTTP_RESPONSE_TOO_LARGE")
                        chunks.append(chunk)
                    if total == 0:
                        raise ValueError("JWKS_HTTP_RESPONSE_EMPTY")
            def reject_duplicate_keys(pairs):
                result = {}
                for key, value in pairs:
                    if key in result:
                        raise ValueError("JWKS_HTTP_DUPLICATE_JSON_KEY")
                    result[key] = value
                return result

            document = json.loads(
                b"".join(chunks).decode("utf-8"),
                object_pairs_hook=reject_duplicate_keys,
                parse_constant=lambda _value: (_ for _ in ()).throw(
                    ValueError("JWKS_HTTP_NONFINITE_JSON_NUMBER")
                ),
            )
            if not isinstance(document, dict):
                raise ValueError("JWKS_HTTP_DOCUMENT_INVALID")
            return document
        except Exception:
            raise RuntimeError("JWKS_HTTP_FETCH_FAILED") from None
