from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from lcse_nextgen.alpha_server import (
    AlphaProviderBundle, create_alpha_app, load_alpha_provider_bundle,
)


class _Service:
    def execute(self, *args, **kwargs):
        raise AssertionError("test endpoint must not execute the application")


def _bundle(*, schema_ok=True, provider_ready=True, **kwargs):
    return AlphaProviderBundle(
        application=SimpleNamespace(
            service=_Service(),
            verify_schema=lambda: schema_ok,
        ),
        readiness_probe=lambda: provider_ready,
        **kwargs,
    )


def test_alpha_provider_factory_is_required_and_fail_closed(monkeypatch):
    monkeypatch.delenv("LCSE_ALPHA_PROVIDER_FACTORY", raising=False)
    with pytest.raises(RuntimeError, match="ALPHA_PROVIDER_FACTORY_REQUIRED"):
        load_alpha_provider_bundle()


def test_alpha_provider_bundle_builds_health_and_application_routes():
    app = create_alpha_app(_bundle())
    paths = {route.path for route in app.routes}
    assert "/health/live" in paths
    assert "/health/ready" in paths
    assert "/v1/open-domain/runs" in paths
    assert "/v1/open-domain/protocol-handoffs" not in paths


def test_alpha_provider_bundle_requires_protocol_readiness_when_protocol_is_enabled():
    protocol_service = SimpleNamespace(
        application_service=_Service(),
        execute_and_handoff=lambda *args, **kwargs: None,
    )
    with pytest.raises(ValueError, match="ALPHA_PROVIDER_PROTOCOL_READINESS_REQUIRED"):
        create_alpha_app(_bundle(protocol_application=protocol_service))


def test_alpha_provider_factory_loads_only_a_typed_bundle(monkeypatch):
    import sys
    from types import ModuleType

    module = ModuleType("lcse_test_alpha_provider")
    module.build = lambda: _bundle()
    monkeypatch.setitem(sys.modules, module.__name__, module)
    assert isinstance(load_alpha_provider_bundle("lcse_test_alpha_provider:build"), AlphaProviderBundle)



def test_alpha_readiness_requires_postgres_schema_and_provider_readiness():
    app = create_alpha_app(_bundle(schema_ok=False, provider_ready=True))
    response = TestClient(app).get("/health/ready")
    assert response.status_code == 503

    ready_app = create_alpha_app(_bundle(schema_ok=True, provider_ready=True))
    assert TestClient(ready_app).get("/health/ready").status_code == 200


def test_alpha_bundle_rejects_non_postgres_application():
    bundle = AlphaProviderBundle(
        application=SimpleNamespace(service=_Service()),
        readiness_probe=lambda: True,
    )
    with pytest.raises(ValueError, match="ALPHA_PROVIDER_POSTGRES_APPLICATION_REQUIRED"):
        create_alpha_app(bundle)
