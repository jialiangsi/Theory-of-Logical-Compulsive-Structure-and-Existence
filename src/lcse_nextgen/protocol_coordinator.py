"""Crash-resumable RuleProtocol execution coordinator.

The coordinator never invents provider receipts. Every state transition is
persisted through a versioned CAS store and verified by the store's configured
receipt verifiers. Provider calls must be idempotent by the protocol key.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Protocol

from .eag_ps import digest
from .protocol import (
    AuthorizationReceipt, CompensationReceipt, ExecutionReceipt,
    ProtocolLifecycle, ProtocolState, ReadbackReceipt, create_protocol_lifecycle,
)
from .sir import RuleProtocolRequest


@dataclass(frozen=True)
class ProtocolValidationDecision:
    status: str
    validation_ref: str = ""
    evidence_request_ref: str = ""
    human_review_ref: str = ""
    error_code: str = ""


class ProtocolValidationProvider(Protocol):
    def validate(
        self, request: RuleProtocolRequest, record: ProtocolLifecycle, *, now: datetime,
    ) -> ProtocolValidationDecision: ...


class ProtocolAuthorizationProvider(Protocol):
    def authorize(
        self, request: RuleProtocolRequest, record: ProtocolLifecycle, *, now: datetime,
    ) -> AuthorizationReceipt: ...


class ProtocolExecutionProvider(Protocol):
    def begin(
        self, request: RuleProtocolRequest, record: ProtocolLifecycle, *, now: datetime,
    ) -> ExecutionReceipt: ...
    def execute_idempotently(
        self, request: RuleProtocolRequest, record: ProtocolLifecycle, *, now: datetime,
    ) -> ExecutionReceipt: ...
    def reconcile(
        self, request: RuleProtocolRequest, record: ProtocolLifecycle, *, now: datetime,
    ) -> ExecutionReceipt: ...


class ProtocolReadbackProvider(Protocol):
    def readback(
        self, request: RuleProtocolRequest, record: ProtocolLifecycle, *, now: datetime,
    ) -> ReadbackReceipt: ...


class ProtocolCompensationProvider(Protocol):
    def compensate(
        self, request: RuleProtocolRequest, record: ProtocolLifecycle, *, now: datetime,
    ) -> CompensationReceipt: ...


_TERMINAL = {
    ProtocolState.REJECTED, ProtocolState.DENIED, ProtocolState.EXECUTION_FAILED,
    ProtocolState.VERIFIED_COMMITTED, ProtocolState.COMPENSATED,
    ProtocolState.MANUAL_RECOVERY,
}


class ProtocolExecutionCoordinator:
    """Coordinate the signed lifecycle without performing semantic judgments itself."""

    def __init__(
        self,
        store: Any,
        *,
        request_loader: Callable[[str], RuleProtocolRequest] | None,
        validation_provider: ProtocolValidationProvider,
        authorization_provider: ProtocolAuthorizationProvider,
        execution_provider: ProtocolExecutionProvider,
        readback_provider: ProtocolReadbackProvider,
        compensation_provider: ProtocolCompensationProvider,
        clock: Callable[[], datetime] | None = None,
        max_transitions: int = 32,
    ):
        for method in ("get", "create", "transition"):
            if not callable(getattr(store, method, None)):
                raise ValueError("PROTOCOL_COORDINATOR_STORE_INVALID")
        for obj, method, code in (
            (validation_provider, "validate", "PROTOCOL_VALIDATION_PROVIDER_INVALID"),
            (authorization_provider, "authorize", "PROTOCOL_AUTHORIZATION_PROVIDER_INVALID"),
            (execution_provider, "begin", "PROTOCOL_EXECUTION_PROVIDER_INVALID"),
            (execution_provider, "execute_idempotently", "PROTOCOL_EXECUTION_PROVIDER_INVALID"),
            (execution_provider, "reconcile", "PROTOCOL_EXECUTION_PROVIDER_INVALID"),
            (readback_provider, "readback", "PROTOCOL_READBACK_PROVIDER_INVALID"),
            (compensation_provider, "compensate", "PROTOCOL_COMPENSATION_PROVIDER_INVALID"),
        ):
            if not callable(getattr(obj, method, None)):
                raise ValueError(code)
        if request_loader is not None and not callable(request_loader):
            raise ValueError("PROTOCOL_REQUEST_LOADER_INVALID")
        if clock is not None and not callable(clock):
            raise ValueError("PROTOCOL_COORDINATOR_CLOCK_INVALID")
        if type(max_transitions) is not int or not 1 <= max_transitions <= 256:
            raise ValueError("PROTOCOL_COORDINATOR_TRANSITION_LIMIT_INVALID")
        self.store = store
        self.request_loader = request_loader
        self.validation_provider = validation_provider
        self.authorization_provider = authorization_provider
        self.execution_provider = execution_provider
        self.readback_provider = readback_provider
        self.compensation_provider = compensation_provider
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.max_transitions = max_transitions

    def _now(self) -> datetime:
        value = self.clock()
        if not isinstance(value, datetime) or value.tzinfo is None:
            raise ValueError("PROTOCOL_COORDINATOR_CLOCK_INVALID")
        return value.astimezone(timezone.utc)

    def _transition(
        self, record: ProtocolLifecycle, next_state: ProtocolState, *, now: datetime,
        **kwargs: Any,
    ) -> ProtocolLifecycle:
        return self.store.transition(
            record.protocol_id, next_state, expected_version=record.version,
            now=now, **kwargs,
        )

    def create_and_run(self, request: RuleProtocolRequest) -> ProtocolLifecycle:
        initial = create_protocol_lifecycle(request)
        record, _created = self.store.create(initial)
        if record.request_hash != initial.request_hash or record.sir_hash != initial.sir_hash:
            raise ValueError("PROTOCOL_IDEMPOTENCY_OR_REQUEST_CONFLICT")
        return self.resume(record.protocol_id, request=request)

    def _load_request(
        self, protocol_id: str, request: RuleProtocolRequest | None,
        record: ProtocolLifecycle,
    ) -> RuleProtocolRequest:
        selected = request
        if selected is None:
            if self.request_loader is None:
                raise RuntimeError("PROTOCOL_DURABLE_REQUEST_LOADER_REQUIRED")
            selected = self.request_loader(protocol_id)
        if not isinstance(selected, RuleProtocolRequest):
            raise ValueError("PROTOCOL_REQUEST_LOAD_INVALID")
        if (
            selected.protocol_id != record.protocol_id
            or digest(asdict(selected)) != record.request_hash
            or selected.sir_hash != record.sir_hash
            or selected.idempotency_key != record.idempotency_key
            or selected.nonce != record.nonce
        ):
            raise ValueError("PROTOCOL_REQUEST_SNAPSHOT_MISMATCH")
        return selected

    def resume(
        self, protocol_id: str, *, request: RuleProtocolRequest | None = None,
    ) -> ProtocolLifecycle:
        if not isinstance(protocol_id, str) or not protocol_id.strip():
            raise ValueError("PROTOCOL_ID_INVALID")
        record = self.store.get(protocol_id)
        if record is None:
            raise ValueError("PROTOCOL_NOT_FOUND")
        selected = self._load_request(protocol_id, request, record)
        initial_state = record.state

        for _ in range(self.max_transitions):
            now = self._now()
            if record.state in _TERMINAL:
                return record

            if record.state in {ProtocolState.NEEDS_EVIDENCE, ProtocolState.NEEDS_HUMAN}:
                if record.state is initial_state:
                    record = self._transition(record, ProtocolState.VALIDATING, now=now)
                    continue
                return record

            if record.state is ProtocolState.DRAFT:
                record = self._transition(record, ProtocolState.VALIDATING, now=now)
                continue

            if record.state is ProtocolState.VALIDATING:
                decision = self.validation_provider.validate(selected, record, now=now)
                if not isinstance(decision, ProtocolValidationDecision):
                    raise ValueError("PROTOCOL_VALIDATION_DECISION_INVALID")
                if decision.status == "VALIDATED":
                    if not decision.validation_ref:
                        raise ValueError("PROTOCOL_VALIDATION_REFERENCE_REQUIRED")
                    record = self._transition(
                        record, ProtocolState.VALIDATED, now=now,
                        validation_ref=decision.validation_ref,
                    )
                elif decision.status == "NEEDS_EVIDENCE":
                    if not decision.evidence_request_ref:
                        raise ValueError("PROTOCOL_EVIDENCE_REQUEST_REFERENCE_REQUIRED")
                    record = self._transition(
                        record, ProtocolState.NEEDS_EVIDENCE, now=now,
                        evidence_request_ref=decision.evidence_request_ref,
                    )
                    return record
                elif decision.status == "NEEDS_HUMAN":
                    if not decision.human_review_ref:
                        raise ValueError("PROTOCOL_HUMAN_REVIEW_REFERENCE_REQUIRED")
                    record = self._transition(
                        record, ProtocolState.NEEDS_HUMAN, now=now,
                        human_review_ref=decision.human_review_ref,
                    )
                    return record
                elif decision.status == "REJECTED":
                    if not decision.error_code:
                        raise ValueError("PROTOCOL_VALIDATION_ERROR_CODE_REQUIRED")
                    record = self._transition(
                        record, ProtocolState.REJECTED, now=now,
                        error_code=decision.error_code,
                    )
                    return record
                else:
                    raise ValueError("PROTOCOL_VALIDATION_STATUS_INVALID")
                continue

            if record.state is ProtocolState.VALIDATED:
                record = self._transition(record, ProtocolState.AUTH_PENDING, now=now)
                continue

            if record.state is ProtocolState.AUTH_PENDING:
                receipt = self.authorization_provider.authorize(selected, record, now=now)
                if not isinstance(receipt, AuthorizationReceipt):
                    raise ValueError("PROTOCOL_AUTHORIZATION_RECEIPT_INVALID")
                actor_context = selected.actor_context
                expected_actor = actor_context.get("actor_ref", actor_context.get("actor"))
                if expected_actor is not None and (
                    not isinstance(expected_actor, str) or receipt.actor_ref != expected_actor
                ):
                    raise ValueError("PROTOCOL_AUTHORIZATION_ACTOR_BINDING_MISMATCH")
                required_caps = selected.capability_request.get(
                    "required_capability_refs",
                    selected.capability_request.get("capability_refs", ()),
                )
                if (
                    not isinstance(required_caps, (tuple, list))
                    or any(not isinstance(item, str) or not item.strip() for item in required_caps)
                    or len(required_caps) != len(set(required_caps))
                ):
                    raise ValueError("PROTOCOL_AUTHORIZATION_CAPABILITY_REQUEST_INVALID")
                if receipt.decision == "ALLOW" and not set(required_caps).issubset(receipt.capability_refs):
                    raise ValueError("PROTOCOL_AUTHORIZATION_CAPABILITY_BINDING_MISMATCH")
                next_state = (
                    ProtocolState.AUTHORIZED if receipt.decision == "ALLOW"
                    else ProtocolState.DENIED
                )
                record = self._transition(
                    record, next_state, now=now, authorization_receipt=receipt,
                    error_code="" if next_state is ProtocolState.AUTHORIZED else "AUTHORIZATION_DENIED",
                )
                if next_state is ProtocolState.DENIED:
                    return record
                continue

            if record.state is ProtocolState.AUTHORIZED:
                record = self._transition(record, ProtocolState.EXECUTION_PENDING, now=now)
                continue

            if record.state is ProtocolState.EXECUTION_PENDING:
                receipt = self.execution_provider.begin(selected, record, now=now)
                if not isinstance(receipt, ExecutionReceipt) or receipt.outcome != "STARTED":
                    raise ValueError("PROTOCOL_EXECUTION_START_RECEIPT_INVALID")
                record = self._transition(
                    record, ProtocolState.EXECUTING, now=now,
                    execution_receipt=receipt, execution_ref=receipt.execution_ref,
                )
                continue

            if record.state is ProtocolState.EXECUTING:
                receipt = self.execution_provider.execute_idempotently(selected, record, now=now)
                if not isinstance(receipt, ExecutionReceipt):
                    raise ValueError("PROTOCOL_EXECUTION_RECEIPT_INVALID")
                if receipt.outcome == "SUCCESS":
                    next_state = ProtocolState.EXECUTED_UNVERIFIED
                    error_code = ""
                elif receipt.outcome == "FAILED":
                    next_state = ProtocolState.EXECUTION_FAILED
                    error_code = "PROVIDER_EXECUTION_FAILED"
                elif receipt.outcome == "UNKNOWN":
                    next_state = ProtocolState.EXECUTION_OUTCOME_UNKNOWN
                    error_code = "EXECUTION_OUTCOME_UNKNOWN"
                else:
                    raise ValueError("PROTOCOL_EXECUTION_OUTCOME_INVALID")
                record = self._transition(
                    record, next_state, now=now, execution_receipt=receipt,
                    error_code=error_code,
                )
                continue

            if record.state is ProtocolState.EXECUTION_OUTCOME_UNKNOWN:
                reconciliation_ref = "reconciliation:" + digest({
                    "protocol_id": record.protocol_id,
                    "idempotency_key": record.idempotency_key,
                    "version": record.version,
                })
                record = self._transition(
                    record, ProtocolState.RECONCILIATION_PENDING, now=now,
                    reconciliation_ref=reconciliation_ref,
                )
                continue

            if record.state is ProtocolState.RECONCILIATION_PENDING:
                receipt = self.execution_provider.reconcile(selected, record, now=now)
                if not isinstance(receipt, ExecutionReceipt):
                    raise ValueError("PROTOCOL_RECONCILIATION_RECEIPT_INVALID")
                if receipt.outcome == "SUCCESS":
                    next_state = ProtocolState.EXECUTED_UNVERIFIED
                    kwargs = {"execution_receipt": receipt}
                elif receipt.outcome == "FAILED":
                    next_state = ProtocolState.EXECUTION_FAILED
                    kwargs = {"execution_receipt": receipt, "error_code": "RECONCILED_EXECUTION_FAILED"}
                elif receipt.outcome == "UNKNOWN":
                    human_ref = "human-review:" + digest({
                        "protocol_id": record.protocol_id,
                        "reconciliation_ref": record.reconciliation_ref,
                    })
                    record = self._transition(
                        record, ProtocolState.MANUAL_RECOVERY, now=now,
                        reconciliation_ref=record.reconciliation_ref,
                        human_review_ref=human_ref,
                        error_code="EXECUTION_OUTCOME_UNRESOLVED",
                        execution_receipt=receipt,
                    )
                    return record
                else:
                    raise ValueError("PROTOCOL_RECONCILIATION_OUTCOME_INVALID")
                record = self._transition(
                    record, next_state, now=now,
                    reconciliation_ref=record.reconciliation_ref, **kwargs,
                )
                continue

            if record.state is ProtocolState.EXECUTED_UNVERIFIED:
                record = self._transition(record, ProtocolState.READBACK_PENDING, now=now)
                continue

            if record.state is ProtocolState.READBACK_PENDING:
                receipt = self.readback_provider.readback(selected, record, now=now)
                if not isinstance(receipt, ReadbackReceipt):
                    raise ValueError("PROTOCOL_READBACK_RECEIPT_INVALID")
                if receipt.outcome == "MATCH":
                    next_state = ProtocolState.VERIFIED_COMMITTED
                    error_code = ""
                elif receipt.outcome == "MISMATCH":
                    next_state = ProtocolState.VERIFICATION_FAILED
                    error_code = "READBACK_MISMATCH"
                else:
                    raise ValueError("PROTOCOL_READBACK_OUTCOME_INVALID")
                record = self._transition(
                    record, next_state, now=now, readback_receipt=receipt,
                    error_code=error_code,
                )
                if next_state is ProtocolState.VERIFIED_COMMITTED:
                    return record
                continue

            if record.state is ProtocolState.VERIFICATION_FAILED:
                record = self._transition(record, ProtocolState.COMPENSATION_PENDING, now=now)
                continue

            if record.state is ProtocolState.COMPENSATION_PENDING:
                receipt = self.compensation_provider.compensate(selected, record, now=now)
                if not isinstance(receipt, CompensationReceipt):
                    raise ValueError("PROTOCOL_COMPENSATION_RECEIPT_INVALID")
                if receipt.outcome == "SUCCESS":
                    record = self._transition(
                        record, ProtocolState.COMPENSATED, now=now,
                        compensation_receipt=receipt,
                    )
                elif receipt.outcome == "FAILED":
                    human_ref = "human-review:" + digest({
                        "protocol_id": record.protocol_id,
                        "compensation_ref": receipt.compensation_ref,
                    })
                    record = self._transition(
                        record, ProtocolState.MANUAL_RECOVERY, now=now,
                        compensation_receipt=receipt,
                        human_review_ref=human_ref,
                        error_code="COMPENSATION_FAILED",
                    )
                else:
                    raise ValueError("PROTOCOL_COMPENSATION_OUTCOME_INVALID")
                return record

            raise ValueError("PROTOCOL_COORDINATOR_UNSUPPORTED_STATE:" + record.state.value)

        latest = self.store.get(protocol_id)
        if latest is None:
            raise RuntimeError("PROTOCOL_COORDINATOR_RECORD_DISAPPEARED")
        return latest
