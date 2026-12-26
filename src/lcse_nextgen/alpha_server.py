"""Fail-closed Alpha API entrypoint with an explicitly injected trusted provider bundle."""
from __future__ import annotations

from dataclasses import dataclass
import importlib
import os
from typing import Any, Callable

from .api import create_fastapi_app


@dataclass(frozen=True)
class AlphaProviderBundle:
    """Trusted deployment composition supplied by the operator's provider package."""

    application: Any
    readiness_probe: Callable[[], bool]
    protocol_application: Any | None = None
    protocol_readiness_probe: Callable[[], bool] | None = None
    shutdown: Callable[[], None] | None = None

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not callable(getattr(getattr(self.application, "service", None), "execute", None)):
            issues.append("ALPHA_PROVIDER_APPLICATION_INVALID")
        if not callable(getattr(self.application, "verify_schema", None)):
            issues.append("ALPHA_PROVIDER_POSTGRES_APPLICATION_REQUIRED")
        if not callable(self.readiness_probe):
            issues.append("ALPHA_PROVIDER_READINESS_PROBE_REQUIRED")
        if self.protocol_application is not None:
            if not callable(getattr(self.protocol_application, "execute_and_handoff", None)):
                issues.append("ALPHA_PROVIDER_PROTOCOL_APPLICATION_INVALID")
            if not callable(self.protocol_readiness_probe):
                issues.append("ALPHA_PROVIDER_PROTOCOL_READINESS_REQUIRED")
            if getattr(self.protocol_application, "application_service", None) is not getattr(
                self.application, "service", None
            ):
                issues.append("ALPHA_PROVIDER_PROTOCOL_APPLICATION_MISMATCH")
        elif self.protocol_readiness_probe is not None:
            issues.append("ALPHA_PROVIDER_PROTOCOL_READINESS_WITHOUT_APPLICATION")
        if self.shutdown is not None and not callable(self.shutdown):
            issues.append("ALPHA_PROVIDER_SHUTDOWN_INVALID")
        return tuple(issues)


def load_alpha_provider_bundle(factory_spec: str | None = None) -> AlphaProviderBundle:
    spec = factory_spec if factory_spec is not None else os.environ.get(
        "LCSE_ALPHA_PROVIDER_FACTORY", ""
    )
    if (
        not isinstance(spec, str) or not spec or spec.count(":") != 1
        or any(ch.isspace() or ord(ch) < 32 for ch in spec)
    ):
        raise RuntimeError("ALPHA_PROVIDER_FACTORY_REQUIRED")
    module_name, function_name = spec.split(":", 1)
    if not module_name or not function_name:
        raise RuntimeError("ALPHA_PROVIDER_FACTORY_SPEC_INVALID")
    try:
        module = importlib.import_module(module_name)
        factory = getattr(module, function_name)
    except Exception:
        raise RuntimeError("ALPHA_PROVIDER_FACTORY_LOAD_FAILED") from None
    if not callable(factory):
        raise RuntimeError("ALPHA_PROVIDER_FACTORY_NOT_CALLABLE")
    try:
        bundle = factory()
    except Exception:
        raise RuntimeError("ALPHA_PROVIDER_FACTORY_INITIALIZATION_FAILED") from None
    if not isinstance(bundle, AlphaProviderBundle):
        raise RuntimeError("ALPHA_PROVIDER_BUNDLE_TYPE_INVALID")
    issues = bundle.validate()
    if issues:
        raise RuntimeError("|".join(issues))
    return bundle


def create_alpha_app(bundle: AlphaProviderBundle, *, max_body_bytes: int = 1_048_576):
    if not isinstance(bundle, AlphaProviderBundle):
        raise ValueError("ALPHA_PROVIDER_BUNDLE_TYPE_INVALID")
    issues = bundle.validate()
    if issues:
        raise ValueError("|".join(issues))
    def readiness_probe() -> bool:
        try:
            return (
                bundle.application.verify_schema() is True
                and bundle.readiness_probe() is True
            )
        except Exception:
            return False

    def protocol_readiness_probe() -> bool:
        try:
            return (
                readiness_probe()
                and bundle.protocol_readiness_probe is not None
                and bundle.protocol_readiness_probe() is True
            )
        except Exception:
            return False

    app = create_fastapi_app(
        bundle.application,
        readiness_probe=readiness_probe,
        max_body_bytes=max_body_bytes,
        protocol_application=bundle.protocol_application,
        protocol_readiness_probe=(
            protocol_readiness_probe if bundle.protocol_application is not None else None
        ),
    )
    if bundle.shutdown is not None:
        app.add_event_handler("shutdown", bundle.shutdown)
    return app


def create_app_from_environment():
    raw_limit = os.environ.get("LCSE_ALPHA_MAX_BODY_BYTES", "1048576")
    try:
        max_body_bytes = int(raw_limit)
    except (TypeError, ValueError):
        raise RuntimeError("ALPHA_API_BODY_LIMIT_INVALID") from None
    bundle = load_alpha_provider_bundle()
    return create_alpha_app(bundle, max_body_bytes=max_body_bytes)


def main() -> None:
    try:
        import uvicorn
    except ImportError:
        raise RuntimeError("ALPHA_API_UVICORN_DEPENDENCY_REQUIRED") from None
    try:
        port = int(os.environ.get("LCSE_ALPHA_PORT", "8000"))
    except (TypeError, ValueError):
        raise RuntimeError("ALPHA_API_PORT_INVALID") from None
    host = os.environ.get("LCSE_ALPHA_HOST", "0.0.0.0")
    if not host or any(ch.isspace() or ord(ch) < 32 for ch in host):
        raise RuntimeError("ALPHA_API_HOST_INVALID")
    app = create_app_from_environment()
    uvicorn.run(
        app, host=host, port=port, workers=1,
        proxy_headers=False, server_header=False,
        access_log=False,
    )


if __name__ == "__main__":
    main()
