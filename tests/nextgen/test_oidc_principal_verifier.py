from datetime import datetime, timedelta, timezone

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from lcse_nextgen.oidc_principal_verifier import PyJWTPrincipalVerifier
from lcse_nextgen.open_domain_application import AuthenticatedPrincipal


ISSUER = "https://identity.example.test"
AUDIENCE = "lcse-open-domain"
NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)


class KeyResolver:
    def __init__(self, key):
        self.key = key
        self.calls = []

    def resolve(self, *, issuer, key_id, algorithm, now):
        self.calls.append((issuer, key_id, algorithm, now))
        if issuer != ISSUER or key_id != "key-1" or algorithm != "RS256":
            return None
        return self.key


class Revocation:
    def __init__(self, revoked=False):
        self.revoked = revoked

    def is_revoked(self, *, issuer_ref, token_id, now):
        return self.revoked


class Binding:
    def __init__(self, valid=True):
        self.valid = valid

    def verify(self, principal, claims, *, now):
        return self.valid


@pytest.fixture
def keys():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private, private.public_key()


def issue(private, *, now=NOW, subject="alice", tenant="tenant:alpha",
          capabilities=None, audience=AUDIENCE, issuer=ISSUER, kid="key-1"):
    capabilities = capabilities or ["capability:open-domain:execute"]
    claims = {
        "iss": issuer,
        "sub": subject,
        "aud": audience,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=5)).timestamp()),
        "jti": "jwt-123",
        "tenant_ref": tenant,
        "capabilities": capabilities,
    }
    token = jwt.encode(
        claims, private, algorithm="RS256", headers={"kid": kid},
    )
    principal = AuthenticatedPrincipal(
        subject_ref="subject:" + subject,
        tenant_ref=tenant,
        issuer_ref="issuer:" + issuer,
        token_id="token:jwt-123",
        credential=token,
        capabilities=tuple(sorted(capabilities)),
        issued_at=now.isoformat(),
        expires_at=(now + timedelta(minutes=5)).isoformat(),
    )
    return token, principal


def verifier(public, *, revoked=False, bound=True, resolver=None):
    return PyJWTPrincipalVerifier(
        issuer=ISSUER,
        audience=AUDIENCE,
        key_resolver=resolver or KeyResolver(public),
        revocation_checker=Revocation(revoked),
        credential_binding_verifier=Binding(bound),
    )


def test_oidc_verifier_accepts_valid_signed_token_and_checks_dependencies(keys):
    private, public = keys
    _, principal = issue(private)
    resolver = KeyResolver(public)
    assert verifier(public, resolver=resolver).verify(principal, now=NOW)
    assert resolver.calls == [(ISSUER, "key-1", "RS256", NOW)]


def test_oidc_verifier_rejects_principal_claim_mismatch(keys):
    private, public = keys
    _, principal = issue(private)
    forged = AuthenticatedPrincipal(
        subject_ref="subject:mallory",
        tenant_ref=principal.tenant_ref,
        issuer_ref=principal.issuer_ref,
        token_id=principal.token_id,
        credential=principal.credential,
        capabilities=principal.capabilities,
        issued_at=principal.issued_at,
        expires_at=principal.expires_at,
    )
    assert not verifier(public).verify(forged, now=NOW)


def test_oidc_verifier_rejects_revoked_or_unbound_credentials(keys):
    private, public = keys
    _, principal = issue(private)
    assert not verifier(public, revoked=True).verify(principal, now=NOW)
    assert not verifier(public, bound=False).verify(principal, now=NOW)


def test_oidc_verifier_rejects_wrong_signature_and_unknown_kid(keys):
    private, public = keys
    other_private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    _, wrong_signature = issue(other_private)
    assert not verifier(public).verify(wrong_signature, now=NOW)
    _, unknown_kid = issue(private, kid="unknown")
    assert not verifier(public).verify(unknown_kid, now=NOW)


def test_oidc_verifier_rejects_expired_token_and_invalid_algorithm_allowlist(keys):
    private, public = keys
    _, principal = issue(private)
    assert not verifier(public).verify(principal, now=NOW + timedelta(minutes=6))
    with pytest.raises(ValueError, match="OIDC_ALGORITHM_ALLOWLIST_INVALID"):
        PyJWTPrincipalVerifier(
            issuer=ISSUER, audience=AUDIENCE, key_resolver=KeyResolver(public),
            revocation_checker=Revocation(),
            credential_binding_verifier=Binding(),
            algorithms=("none",),
        )
