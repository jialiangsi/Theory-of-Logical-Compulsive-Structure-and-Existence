import httpx
import pytest

from lcse_nextgen.jwks_http import SafeJwksHttpFetcher


ISSUER = "https://issuer.example.test"
URL = "https://keys.example.test/.well-known/jwks.json"


def fetcher(handler, *, max_bytes=4096):
    transport = httpx.MockTransport(handler)
    return SafeJwksHttpFetcher(
        issuer=ISSUER, jwks_url=URL, allowed_hosts=("keys.example.test",),
        max_response_bytes=max_bytes, transport=transport,
    )


def test_safe_jwks_fetcher_uses_pinned_https_host_and_parses_document():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(
            200,
            headers={"content-type": "application/jwk-set+json; charset=utf-8"},
            json={"keys": [{"kty": "RSA", "kid": "key-1"}]},
        )

    client = fetcher(handler)
    result = client(ISSUER)
    assert result == {"keys": [{"kty": "RSA", "kid": "key-1"}]}
    assert len(seen) == 1
    assert str(seen[0].url) == URL
    assert seen[0].headers["accept"] == "application/jwk-set+json, application/json"


def test_safe_jwks_fetcher_rejects_wrong_issuer_without_network():
    called = []
    client = fetcher(lambda request: called.append(request))
    with pytest.raises(RuntimeError, match="JWKS_HTTP_ISSUER_MISMATCH"):
        client("https://attacker.example")
    assert called == []


@pytest.mark.parametrize("url", [
    "http://keys.example.test/jwks.json",
    "https://127.0.0.1/jwks.json",
    "https://keys.example.test:8443/jwks.json",
    "https://user:pass@keys.example.test/jwks.json",
    "https://keys.example.test/jwks.json?next=https://attacker.example",
    "https://keys.example.test/jwks.json#fragment",
    "https://not-allowed.example/jwks.json",
])
def test_safe_jwks_fetcher_rejects_unsafe_endpoint_configuration(url):
    with pytest.raises(ValueError):
        SafeJwksHttpFetcher(
            issuer=ISSUER, jwks_url=url, allowed_hosts=("keys.example.test",),
        )


def test_safe_jwks_fetcher_rejects_redirect_and_unexpected_content_type():
    redirect = fetcher(lambda request: httpx.Response(
        302, headers={"location": "https://attacker.example/keys"},
    ))
    with pytest.raises(RuntimeError, match="JWKS_HTTP_FETCH_FAILED"):
        redirect(ISSUER)

    wrong_type = fetcher(lambda request: httpx.Response(
        200, headers={"content-type": "text/html"}, content=b'{"keys":[]}',
    ))
    with pytest.raises(RuntimeError, match="JWKS_HTTP_FETCH_FAILED"):
        wrong_type(ISSUER)


def test_safe_jwks_fetcher_bounds_body_and_rejects_duplicate_json_keys():
    large = fetcher(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json"}, content=b"x" * 2048,
        ),
        max_bytes=1024,
    )
    with pytest.raises(RuntimeError, match="JWKS_HTTP_FETCH_FAILED"):
        large(ISSUER)

    duplicate = fetcher(lambda request: httpx.Response(
        200, headers={"content-type": "application/json"},
        content=b'{"keys":[],"keys":[]}',
    ))
    with pytest.raises(RuntimeError, match="JWKS_HTTP_FETCH_FAILED"):
        duplicate(ISSUER)


def test_safe_jwks_fetcher_enforces_streamed_size_when_content_length_is_absent():
    body = b" " * 2048
    stream = httpx.ByteStream(body)
    client = fetcher(lambda request: httpx.Response(
        200, headers={"content-type": "application/json"}, stream=stream,
    ), max_bytes=1024)
    with pytest.raises(RuntimeError, match="JWKS_HTTP_FETCH_FAILED"):
        client(ISSUER)


@pytest.mark.parametrize("issuer", [
    "http://issuer.example.test",
    "https://",
    "https://user:pass@issuer.example.test",
    "https://issuer.example.test?redirect=1",
    "https://issuer.example.test#fragment",
])
def test_safe_jwks_fetcher_rejects_unsafe_issuer_configuration(issuer):
    with pytest.raises(ValueError, match="JWKS_HTTP_ISSUER_INVALID"):
        SafeJwksHttpFetcher(
            issuer=issuer, jwks_url=URL,
            allowed_hosts=("keys.example.test",),
        )
