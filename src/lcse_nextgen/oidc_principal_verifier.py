"""Production-facing OIDC/JWT principal verifier with injected trust services.

This adapter verifies signed JWTs; it does not fetch JWKS or decide trust policy.
The deployment must provide a trusted, rotation-aware key resolver, revocation
service and credential/token-binding verifier.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Mapping, Protocol

from .open_domain_application import AuthenticatedPrincipal


class SigningKeyResolver(Protocol):
    def resolve(
        self, *, issuer: str, key_id: str, algorithm: str, now: datetime,
    ) -> Any: ...


class TokenRevocationChecker(Protocol):
    def is_revoked(
        self, *, issuer_ref: str, token_id: str, now: datetime,
    ) -> bool: ...


class CredentialBindingVerifier(Protocol):
    def verify(
        self, principal: AuthenticatedPrincipal, claims: Mapping[str, Any],
        *, now: datetime,
    ) -> bool: ...


class PyJWTPrincipalVerifier:
    """Verify signature and all principal bindings before application admission."""

    ALLOWED_ALGORITHMS = frozenset({
        "RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "EdDSA",
    })

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        key_resolver: SigningKeyResolver | Callable[..., Any],
        revocation_checker: TokenRevocationChecker,
        credential_binding_verifier: CredentialBindingVerifier,
        algorithms: tuple[str, ...] = ("RS256", "ES256", "EdDSA"),
        leeway_seconds: int = 0,
    ):
        if not isinstance(issuer, str) or not issuer.strip():
            raise ValueError("OIDC_ISSUER_REQUIRED")
        if not isinstance(audience, str) or not audience.strip():
            raise ValueError("OIDC_AUDIENCE_REQUIRED")
        if not callable(getattr(key_resolver, "resolve", None)) and not callable(key_resolver):
            raise ValueError("OIDC_KEY_RESOLVER_REQUIRED")
        if not callable(getattr(revocation_checker, "is_revoked", None)):
            raise ValueError("OIDC_REVOCATION_CHECKER_REQUIRED")
        if not callable(getattr(credential_binding_verifier, "verify", None)):
            raise ValueError("OIDC_CREDENTIAL_BINDING_VERIFIER_REQUIRED")
        if (
            not isinstance(algorithms, tuple) or not algorithms
            or len(algorithms) != len(set(algorithms))
            or any(item not in self.ALLOWED_ALGORITHMS for item in algorithms)
        ):
            raise ValueError("OIDC_ALGORITHM_ALLOWLIST_INVALID")
        if type(leeway_seconds) is not int or not 0 <= leeway_seconds <= 60:
            raise ValueError("OIDC_LEEWAY_INVALID")
        self.issuer = issuer
        self.audience = audience
        self.key_resolver = key_resolver
        self.revocation_checker = revocation_checker
        self.credential_binding_verifier = credential_binding_verifier
        self.algorithms = algorithms
        self.leeway_seconds = leeway_seconds

    def _resolve_key(self, *, key_id: str, algorithm: str, now: datetime):
        resolver = self.key_resolver
        if callable(getattr(resolver, "resolve", None)):
            return resolver.resolve(
                issuer=self.issuer, key_id=key_id, algorithm=algorithm, now=now,
            )
        return resolver(
            issuer=self.issuer, key_id=key_id, algorithm=algorithm, now=now,
        )

    def verify(self, principal: AuthenticatedPrincipal, *, now: datetime) -> bool:
        if not isinstance(principal, AuthenticatedPrincipal):
            return False
        if not isinstance(now, datetime) or now.tzinfo is None:
            return False
        if principal.validate(now=now):
            return False
        try:
            import jwt
            if not isinstance(principal.credential, str) or not principal.credential:
                return False
            header = jwt.get_unverified_header(principal.credential)
            if not isinstance(header, dict):
                return False
            algorithm = header.get("alg")
            key_id = header.get("kid")
            if (
                algorithm not in self.algorithms or algorithm not in self.ALLOWED_ALGORITHMS
                or not isinstance(key_id, str) or not key_id or len(key_id) > 256
            ):
                return False
            instant = now.astimezone(timezone.utc)
            key = self._resolve_key(key_id=key_id, algorithm=algorithm, now=instant)
            if key is None:
                return False
            claims = jwt.decode(
                principal.credential,
                key=key,
                algorithms=[algorithm],
                issuer=self.issuer,
                audience=self.audience,
                leeway=self.leeway_seconds,
                options={
                    "require": [
                        "iss", "sub", "aud", "iat", "exp", "jti",
                        "tenant_ref", "capabilities",
                    ],
                    "verify_signature": True,
                    # Time is checked below against the injected trusted clock,
                    # not the host wall clock used internally by PyJWT.
                    "verify_exp": False,
                    "verify_iat": False,
                    "verify_nbf": False,
                    "verify_iss": True,
                    "verify_aud": True,
                },
            )
            if not isinstance(claims, dict):
                return False
            subject = claims.get("sub")
            tenant = claims.get("tenant_ref")
            token_id = claims.get("jti")
            capabilities = claims.get("capabilities")
            issued_at = claims.get("iat")
            expires_at = claims.get("exp")
            if (
                not isinstance(subject, str) or not subject
                or not isinstance(tenant, str) or not tenant.startswith("tenant:")
                or not isinstance(token_id, str) or not token_id
                or not isinstance(capabilities, list)
                or any(not isinstance(item, str) or not item.startswith("capability:")
                       for item in capabilities)
                or len(capabilities) != len(set(capabilities))
                or type(issued_at) not in (int, float)
                or type(expires_at) not in (int, float)
            ):
                return False
            if (
                principal.subject_ref != "subject:" + subject
                or principal.tenant_ref != tenant
                or principal.issuer_ref != "issuer:" + self.issuer
                or principal.token_id != "token:" + token_id
                or principal.capabilities != tuple(sorted(capabilities))
            ):
                return False
            issued = datetime.fromtimestamp(issued_at, timezone.utc)
            expires = datetime.fromtimestamp(expires_at, timezone.utc)
            not_before = claims.get("nbf", issued_at)
            if type(not_before) not in (int, float):
                return False
            instant_seconds = instant.timestamp()
            leeway = self.leeway_seconds
            if (
                expires_at <= issued_at
                or issued_at > instant_seconds + leeway
                or expires_at <= instant_seconds - leeway
                or not_before > instant_seconds + leeway
            ):
                return False
            principal_issued = datetime.fromisoformat(principal.issued_at.replace("Z", "+00:00"))
            principal_expires = datetime.fromisoformat(principal.expires_at.replace("Z", "+00:00"))
            if (
                principal_issued.tzinfo is None or principal_expires.tzinfo is None
                or principal_issued.astimezone(timezone.utc) != issued
                or principal_expires.astimezone(timezone.utc) != expires
            ):
                return False
            revoked = self.revocation_checker.is_revoked(
                issuer_ref=principal.issuer_ref, token_id=principal.token_id, now=instant,
            )
            if type(revoked) is not bool or revoked:
                return False
            bound = self.credential_binding_verifier.verify(
                principal, claims, now=instant,
            )
            return type(bound) is bool and bound
        except Exception:
            # Authentication is a deny-by-default boundary; do not leak token details.
            return False
