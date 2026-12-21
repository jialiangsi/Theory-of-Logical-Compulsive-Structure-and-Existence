from datetime import datetime, timezone
from base64 import urlsafe_b64encode

from cryptography.hazmat.primitives.asymmetric import rsa

from lcse_nextgen.jwks_resolver import CachingJwksKeyResolver


ISSUER = "https://identity.example.test"
NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)


def b64uint(value):
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def jwks_for(public, kid="key-1"):
    numbers = public.public_numbers()
    return {
        "keys": [{
            "kty": "RSA", "kid": kid, "use": "sig", "alg": "RS256",
            "n": b64uint(numbers.n), "e": b64uint(numbers.e),
        }],
    }


def test_jwks_resolver_fetches_once_and_caches_by_issuer_kid_algorithm():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    calls = []
    clock = [100.0]

    def fetch(issuer):
        calls.append(issuer)
        return jwks_for(private.public_key())

    resolver = CachingJwksKeyResolver(
        issuer=ISSUER, fetch_jwks=fetch, cache_ttl_seconds=60,
        minimum_refresh_interval_seconds=5, clock=lambda: clock[0],
    )
    first = resolver.resolve(
        issuer=ISSUER, key_id="key-1", algorithm="RS256", now=NOW,
    )
    second = resolver.resolve(
        issuer=ISSUER, key_id="key-1", algorithm="RS256", now=NOW,
    )
    assert first is not None and second is first
    assert calls == [ISSUER]


def test_jwks_resolver_refreshes_unknown_kid_with_throttle():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    calls = []
    clock = [100.0]

    def fetch(issuer):
        calls.append(issuer)
        return jwks_for(private.public_key())

    resolver = CachingJwksKeyResolver(
        issuer=ISSUER, fetch_jwks=fetch, cache_ttl_seconds=60,
        minimum_refresh_interval_seconds=5, clock=lambda: clock[0],
    )
    assert resolver.resolve(
        issuer=ISSUER, key_id="key-1", algorithm="RS256", now=NOW,
    ) is not None
    assert resolver.resolve(
        issuer=ISSUER, key_id="rotated", algorithm="RS256", now=NOW,
    ) is None
    assert calls == [ISSUER]
    clock[0] += 6
    assert resolver.resolve(
        issuer=ISSUER, key_id="rotated", algorithm="RS256", now=NOW,
    ) is None
    assert calls == [ISSUER, ISSUER]


def test_jwks_resolver_rejects_wrong_issuer_bad_metadata_and_private_key_material():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    calls = []

    def fetch(issuer):
        calls.append(issuer)
        jwk = jwks_for(private.public_key())["keys"][0]
        jwk["d"] = "must-not-be-published"
        return {"keys": [jwk]}

    resolver = CachingJwksKeyResolver(issuer=ISSUER, fetch_jwks=fetch)
    assert resolver.resolve(
        issuer="https://attacker.example", key_id="key-1",
        algorithm="RS256", now=NOW,
    ) is None
    assert calls == []
    assert resolver.resolve(
        issuer=ISSUER, key_id="key-1", algorithm="RS256", now=NOW,
    ) is None
    assert calls == [ISSUER]


def test_jwks_resolver_rejects_symmetric_or_duplicate_kid_keys():
    def fetch(_issuer):
        return {"keys": [
            {"kty": "oct", "kid": "key-1", "use": "sig", "alg": "HS256", "k": "abc"},
            {"kty": "RSA", "kid": "key-1", "use": "sig", "alg": "RS256", "n": "AQ", "e": "AQAB"},
        ]}

    resolver = CachingJwksKeyResolver(issuer=ISSUER, fetch_jwks=fetch)
    assert resolver.resolve(
        issuer=ISSUER, key_id="key-1", algorithm="RS256", now=NOW,
    ) is None


def test_jwks_resolver_rejects_signing_capable_key_ops():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwks_for(private.public_key())["keys"][0]
    jwk["key_ops"] = ["sign", "verify"]
    resolver = CachingJwksKeyResolver(
        issuer=ISSUER, fetch_jwks=lambda _issuer: {"keys": [jwk]},
    )
    assert resolver.resolve(
        issuer=ISSUER, key_id="key-1", algorithm="RS256", now=NOW,
    ) is None
