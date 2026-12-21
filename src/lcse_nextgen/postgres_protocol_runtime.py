"""Durable PostgreSQL RuleProtocol runtime composition.

The factory wires the protocol lifecycle store to immutable canonical request/SIR
snapshots. It deliberately does not run migrations or invent provider, identity,
authorization, signing, execution, or readback trust.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Callable

from .eag_ps import digest
from .postgres_protocol_request_store import PostgresProtocolRequestStore
from .postgres_protocol_store import PostgresProtocolStore
from .protocol_coordinator import ProtocolExecutionCoordinator
from .sir import RuleProtocolRequest
from .sir_v2 import SIRModuleV2, sir_v2_hash


@dataclass(frozen=True)
class PostgresProtocolRuntime:
    protocol_store: PostgresProtocolStore
    request_store: PostgresProtocolRequestStore
    coordinator: ProtocolExecutionCoordinator

    def verify_schema(self) -> bool:
        return self.protocol_store.verify_schema() and self.request_store.verify_schema()

    def create_and_run(
        self, request: RuleProtocolRequest, sir: SIRModuleV2,
    ):
        """Persist the exact request/SIR pair before lifecycle creation."""
        self.request_store.put(request, sir)
        return self.coordinator.create_and_run(request)

    def resume(self, protocol_id: str):
        """Resume exclusively from the tenant-bound durable request snapshot."""
        return self.coordinator.resume(protocol_id)

    def load_pair(self, protocol_id: str) -> tuple[RuleProtocolRequest, SIRModuleV2]:
        return self.request_store.load_pair(protocol_id)

    def verify_protocol_integrity(self, protocol_id: str) -> bool:
        if not self.protocol_store.verify_audit_chain(protocol_id):
            return False
        request, sir = self.request_store.load_pair(protocol_id)
        record = self.protocol_store.get(protocol_id)
        return bool(
            record is not None
            and record.request_hash
            and record.sir_hash
            and record.request_hash == digest(asdict(request))
            and record.sir_hash == sir_v2_hash(sir)
            and request.sir_hash == record.sir_hash
        )


def create_postgres_protocol_runtime(
    connection_factory: Callable[[], Any],
    *,
    tenant_context: Callable[[], str],
    authorization_verifier: Any,
    execution_verifier: Any,
    readback_verifier: Any,
    compensation_verifier: Any,
    validation_provider: Any,
    authorization_provider: Any,
    execution_provider: Any,
    readback_provider: Any,
    compensation_provider: Any,
    request_decoder: Callable | None = None,
    sir_decoder: Callable | None = None,
    clock: Callable | None = None,
    max_transitions: int = 32,
) -> PostgresProtocolRuntime:
    """Compose a tenant-scoped, restart-resumable PostgreSQL protocol runtime.

    All migrations must already be applied by a separately privileged migration
    role. The authenticated application must bind tenant_context for every call.
    """
    if not callable(connection_factory) or not callable(tenant_context):
        raise ValueError("POSTGRES_PROTOCOL_RUNTIME_CONNECTION_INVALID")
    for verifier, name in (
        (authorization_verifier, "AUTHORIZATION"),
        (execution_verifier, "EXECUTION"),
        (readback_verifier, "READBACK"),
        (compensation_verifier, "COMPENSATION"),
    ):
        if not callable(getattr(verifier, "verify", None)):
            raise ValueError("POSTGRES_PROTOCOL_RUNTIME_" + name + "_VERIFIER_REQUIRED")
    protocol_store = PostgresProtocolStore(
        connection_factory,
        tenant_context=tenant_context,
        authorization_verifier=authorization_verifier,
        execution_verifier=execution_verifier,
        readback_verifier=readback_verifier,
        compensation_verifier=compensation_verifier,
        initialize_schema=False,
    )
    request_store = PostgresProtocolRequestStore(
        connection_factory,
        tenant_context=tenant_context,
        request_decoder=request_decoder,
        sir_decoder=sir_decoder,
    )
    coordinator = ProtocolExecutionCoordinator(
        protocol_store,
        request_loader=request_store.load_request,
        validation_provider=validation_provider,
        authorization_provider=authorization_provider,
        execution_provider=execution_provider,
        readback_provider=readback_provider,
        compensation_provider=compensation_provider,
        clock=clock,
        max_transitions=max_transitions,
    )
    runtime = PostgresProtocolRuntime(protocol_store, request_store, coordinator)
    if not runtime.verify_schema():
        raise RuntimeError("POSTGRES_PROTOCOL_RUNTIME_SCHEMA_NOT_READY")
    return runtime
