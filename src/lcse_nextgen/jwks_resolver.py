"""Issuer-pinned, cache-bounded JWKS key resolver.

Network transport is injected so deployments can enforce TLS, redirect policy,
DNS/egress restrictions, response-size limits and issuer metadata pinning.
"""
from __future__ import annotations

from threading import RLock
import time
from typing import Any, Callable, Mapping

from .oidc_principal_verifier import PyJWTPrincipalVerifier


class CachingJwksKeyResolver:
    """Resolve asymmetric signing keys from a pinned issuer's JWKS snapshot."""

    def __init__(
        self,
        *,
        issuer: str,
        fetch_jwks: Callable[[str], Mapping[str, Any]],
        cache_ttl_seconds: int = 300,
        minimum_refresh_interval_seconds: int = 5,
        clock: Callable[[], float] | None = None,
    ):
        if not isinstance(issuer, str) or not issuer.strip():
            raise ValueError("JWKS_ISSUER_REQUIRED")
        if not callable(fetch_jwks):
            raise ValueError("JWKS_FETCHER_REQUIRED")
        if type(cache_ttl_seconds) is not int or not 1 <= cache_ttl_seconds <= 86400:
            raise ValueError("JWKS_CACHE_TTL_INVALID")
        if (
            type(minimum_refresh_interval_seconds) is not int
            or not 1 <= minimum_refresh_interval_seconds <= 3600
        ):
            raise ValueError("JWKS_REFRESH_INTERVAL_INVALID")
        if clock is not None and not callable(clock):
            raise ValueError("JWKS_CLOCK_INVALID")
        self.issuer = issuer
        self.fetch_jwks = fetch_jwks
        self.cache_ttl_seconds = cache_ttl_seconds
        self.minimum_refresh_interval_seconds = minimum_refresh_interval_seconds
        self.clock = clock or time.monotonic
        self._lock = RLock()
        self._keys: dict[tuple[str, str], Any] = {}
        self._fetched_at: float | None = None
        self._last_refresh_at: float | None = None

    @staticmethod
    def _validate_document(document: Any) -> list[dict[str, Any]]:
        if not isinstance(document, Mapping) or set(document) - {"keys"}:
            raise ValueError("JWKS_DOCUMENT_INVALID")
        keys = document.get("keys")
        if not isinstance(keys, list) or not keys or len(keys) > 256:
            raise ValueError("JWKS_KEYS_INVALID")
        seen = set()
        seen_kids = set()
        normalized = []
        for jwk in keys:
            if not isinstance(jwk, dict):
                raise ValueError("JWKS_KEY_INVALID")
            kid = jwk.get("kid")
            alg = jwk.get("alg")
            kty = jwk.get("kty")
            if (
                not isinstance(kid, str) or not kid or len(kid) > 256
                or not isinstance(alg, str) or alg not in PyJWTPrincipalVerifier.ALLOWED_ALGORITHMS
                or (kid, alg) in seen or kid in seen_kids
                or jwk.get("use", "sig") != "sig"
                or any(name in jwk for name in ("d", "p", "q", "dp", "dq", "qi", "oth", "k"))
                or ("key_ops" in jwk and (
                    not isinstance(jwk["key_ops"], list) or "verify" not in jwk["key_ops"]
                ))
                or (alg.startswith("RS") and kty != "RSA")
                or (alg.startswith("ES") and kty != "EC")
                or (alg == "EdDSA" and kty != "OKP")
            ):
                raise ValueError("JWKS_KEY_METADATA_INVALID")
            seen.add((kid, alg))
            seen_kids.add(kid)
            normalized.append(jwk)
        return normalized

    def _refresh(self, *, now_value: float, force: bool) -> bool:
        if (
            not force and self._fetched_at is not None
            and now_value - self._fetched_at < self.cache_ttl_seconds
        ):
            return True
        if (
            self._last_refresh_at is not None
            and now_value - self._last_refresh_at < self.minimum_refresh_interval_seconds
        ):
            return False
        self._last_refresh_at = now_value
        try:
            document = self.fetch_jwks(self.issuer)
            jwks = self._validate_document(document)
            import jwt
            resolved: dict[tuple[str, str], Any] = {}
            for jwk in jwks:
                algorithm = jwk["alg"]
                signing_key = jwt.PyJWK.from_dict(jwk, algorithm=algorithm).key
                resolved[(jwk["kid"], algorithm)] = signing_key
            if not resolved:
                return False
            self._keys = resolved
            self._fetched_at = now_value
            return True
        except Exception:
            return False

    def resolve(self, *, issuer: str, key_id: str, algorithm: str, now):
        if (
            issuer != self.issuer or not isinstance(key_id, str) or not key_id
            or algorithm not in PyJWTPrincipalVerifier.ALLOWED_ALGORITHMS
            or not hasattr(now, "tzinfo") or now.tzinfo is None
        ):
            return None
        try:
            now_value = self.clock()
            if isinstance(now_value, bool) or not isinstance(now_value, (int, float)):
                return None
            with self._lock:
                key = self._keys.get((key_id, algorithm))
                cache_fresh = (
                    self._fetched_at is not None
                    and now_value >= self._fetched_at
                    and now_value - self._fetched_at < self.cache_ttl_seconds
                )
                if cache_fresh and key is not None:
                    return key
                force = cache_fresh and key is None
                if not self._refresh(now_value=now_value, force=force):
                    return None
                return self._keys.get((key_id, algorithm))
        except Exception:
            return None
