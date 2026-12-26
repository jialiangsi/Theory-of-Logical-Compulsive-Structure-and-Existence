from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from lcse_nextgen.candidates import CandidateState
from lcse_nextgen.evidence import ClaimRecord
from lcse_nextgen.model import FourValue
from lcse_nextgen.open_domain import OpenDomainCandidateResult, OpenDomainRequest, OpenDomainRunResult
from lcse_nextgen.open_domain_application import AuthenticatedPrincipal, TenantContextProvider
from lcse_nextgen.open_domain_protocol_application import OpenDomainProtocolApplicationService
from lcse_nextgen.open_domain_protocol_bridge import OpenDomainProtocolHandoffResult
from lcse_nextgen.sir_v2 import SIRModuleV2
from test_sir_v2_protocol import prepared_inputs


NOW = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)


def principal():
    return AuthenticatedPrincipal(
        subject_ref="subject:alpha",
        tenant_ref="tenant:alpha",
        issuer_ref="issuer:test",
        token_id="token:alpha",
        credential="test.signed.credential",
        capabilities=("capability:open-domain:execute",),
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(minutes=10)).isoformat(),
    )


def request():
    claim = ClaimRecord(
        "claim:alpha", "subject:alpha", "predicate:valid", "object:alpha",
        "scope:alpha", "sem:1",
    )
    return OpenDomainRequest(
        request_id="untrusted-body-request-id",
        claim=claim,
        scope_id="scope:alpha",
        prompt="bounded structural task",
        max_candidates=2,
        scope_snapshot_ref="open-domain-scope-sha256:" + "a" * 64,
    )


def run_result(*, admissible=True):
    candidate_id = "candidate:alpha"
    candidate = OpenDomainCandidateResult(
        candidate_id=candidate_id,
        state=CandidateState.VALIDATED_WITHIN_SCOPE if admissible else CandidateState.REJECTED,
        version=1,
        admissible=admissible,
        evidence_value=FourValue.TRUE.value if admissible else FourValue.UNKNOWN.value,
        evidence_snapshot_digest="b" * 64,
        assessment_digest="c" * 64,
    )
    return OpenDomainRunResult(
        request_id="request:trusted",
        claim_id="claim:alpha",
        scope_id="scope:alpha",
        candidates=(candidate,),
        completed_at=NOW.isoformat(),
        evidence_snapshot_digest="b" * 64,
        input_scope_digest="d" * 64,
        result_scope_digest="e" * 64,
        overall_status="COMPLETED",
        application_closure=SimpleNamespace(
            application_closed=True,
            deterministic_closed=True,
            bound_result=SimpleNamespace(disposition=SimpleNamespace(value="NONE")),
        ),
    )


class FakeApplicationService:
    def __init__(self, context, result):
        self.tenant_context = context
        self.result = result
        self.calls = []

    def execute(self, principal_value, request_value, *, idempotency_key):
        self.calls.append((principal_value.tenant_ref, idempotency_key))
        with self.tenant_context.bind(principal_value.tenant_ref):
            return replace(self.result, request_id=idempotency_key)


class FakeApplication:
    def __init__(self, context, result):
        self.tenant_context = context
        self.service = FakeApplicationService(context, result)


class TrustedBuilder:
    def __init__(self, context, *, valid=True):
        self.context = context
        self.valid = valid
        self.build_calls = []
        self.verify_calls = []

    def build(self, principal_value, request_value, result, candidate_id):
        assert self.context.current() == principal_value.tenant_ref
        self.build_calls.append(candidate_id)
        sir, *_ = prepared_inputs()
        return sir

    def verify(self, sir, principal_value, request_value, result, candidate_id):
        assert self.context.current() == principal_value.tenant_ref
        self.verify_calls.append(candidate_id)
        return self.valid and isinstance(sir, SIRModuleV2)


class FakeHandoff:
    def __init__(self, context):
        self.context = context
        self.calls = []

    def handoff(self, result, candidate_id, sir, *, now=None):
        assert self.context.current() == "tenant:alpha"
        self.calls.append((candidate_id, sir))
        return OpenDomainProtocolHandoffResult(
            candidate_id=candidate_id,
            protocol_id="rp:alpha",
            sir_hash="f" * 64,
            protocol_hash="1" * 64,
            p_id_receipt_ref="p-id-receipt:alpha",
            p_id_receipt_digest="2" * 64,
            backend_artifact_hash="3" * 64,
            lifecycle_state="VERIFIED_COMMITTED",
            lifecycle_version=10,
        )


def make_service(*, result=None, builder_valid=True):
    context = TenantContextProvider()
    application = FakeApplication(context, result or run_result())
    builder = TrustedBuilder(context, valid=builder_valid)
    bridge = FakeHandoff(context)
    service = OpenDomainProtocolApplicationService(application, bridge, builder)
    return service, context, application, builder, bridge


def test_authenticated_application_binds_tenant_through_trusted_sir_and_handoff():
    service, context, application, builder, bridge = make_service()
    result = service.execute_and_handoff(
        principal(), request(), idempotency_key="idem:alpha", candidate_id="candidate:alpha",
    )
    assert result.open_domain_result.request_id == "idem:alpha"
    assert result.open_domain_result.claim_id == application.service.result.claim_id
    assert result.handoff.lifecycle_state == "VERIFIED_COMMITTED"
    assert application.service.calls == [("tenant:alpha", "idem:alpha")]
    assert builder.build_calls == ["candidate:alpha"]
    assert builder.verify_calls == ["candidate:alpha"]
    assert len(bridge.calls) == 1
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        context.current()


@pytest.mark.parametrize("relation_value", ["FALSE", "UNKNOWN", "CONFLICT", "INCONCLUSIVE"])
def test_unsatisfied_or_inconclusive_relation_gate_never_reaches_sir_or_protocol(
    relation_value,
):
    result = replace(run_result(), relation_value=relation_value)
    service, context, _application, builder, bridge = make_service(result=result)
    with pytest.raises(
        ValueError, match="OPEN_DOMAIN_PROTOCOL_RELATION_GATE_NOT_SATISFIED",
    ):
        service.execute_and_handoff(
            principal(), request(), idempotency_key="idem:alpha:relation",
            candidate_id="candidate:alpha",
        )
    assert builder.build_calls == []
    assert builder.verify_calls == []
    assert bridge.calls == []
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        context.current()


def test_relation_gate_is_checked_before_candidate_selection_when_blocked_run_has_no_candidates():
    result = replace(
        run_result(),
        candidates=(),
        relation_value="INCONCLUSIVE",
        overall_status="RELATION_INCONCLUSIVE",
    )
    service, context, _application, builder, bridge = make_service(result=result)
    with pytest.raises(
        ValueError, match="OPEN_DOMAIN_PROTOCOL_RELATION_GATE_NOT_SATISFIED",
    ):
        service.execute_and_handoff(
            principal(), request(), idempotency_key="idem:alpha:no-candidates",
            candidate_id="candidate:not-present",
        )
    assert builder.build_calls == []
    assert builder.verify_calls == []
    assert bridge.calls == []
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        context.current()


def test_identity_search_incomplete_is_reported_as_retryable_before_candidate_selection():
    result = replace(
        run_result(),
        candidates=(),
        overall_status="IDENTITY_SEARCH_INCOMPLETE_RETRYABLE",
        identity_lock_status="SEARCH_INCOMPLETE",
        identity_ps_status="SEARCH_INCOMPLETE",
    )
    service, context, _application, builder, bridge = make_service(result=result)
    with pytest.raises(
        RuntimeError,
        match="OPEN_DOMAIN_PROTOCOL_IDENTITY_SEARCH_INCOMPLETE_RETRYABLE",
    ):
        service.execute_and_handoff(
            principal(), request(), idempotency_key="idem:alpha:search-incomplete",
            candidate_id="candidate:not-present",
        )
    assert builder.build_calls == []
    assert builder.verify_calls == []
    assert bridge.calls == []
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        context.current()


def test_satisfied_relation_gate_can_reach_trusted_sir_and_protocol():
    result = replace(run_result(), relation_value="SATISFIED")
    service, _context, _application, builder, bridge = make_service(result=result)
    completed = service.execute_and_handoff(
        principal(), request(), idempotency_key="idem:alpha:relation-satisfied",
        candidate_id="candidate:alpha",
    )
    assert completed.open_domain_result.relation_value == "SATISFIED"
    assert builder.build_calls == ["candidate:alpha"]
    assert len(bridge.calls) == 1


def test_non_admissible_candidate_never_reaches_sir_builder_or_protocol_runtime():
    service, context, _application, builder, bridge = make_service(result=run_result(admissible=False))
    with pytest.raises(ValueError, match="OPEN_DOMAIN_PROTOCOL_CANDIDATE_NOT_EXECUTABLE"):
        service.execute_and_handoff(
            principal(), request(), idempotency_key="idem:alpha", candidate_id="candidate:alpha",
        )
    assert builder.build_calls == []
    assert bridge.calls == []
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        context.current()


def test_untrusted_sir_builder_result_never_reaches_protocol_runtime():
    service, context, _application, builder, bridge = make_service(builder_valid=False)
    with pytest.raises(PermissionError, match="OPEN_DOMAIN_PROTOCOL_SIR_BINDING_UNTRUSTED"):
        service.execute_and_handoff(
            principal(), request(), idempotency_key="idem:alpha", candidate_id="candidate:alpha",
        )
    assert builder.build_calls == ["candidate:alpha"]
    assert bridge.calls == []
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        context.current()



def test_run_result_must_match_authenticated_request_claim_and_scope():
    mismatched = replace(run_result(), claim_id="claim:other")
    service, context, _application, builder, bridge = make_service(result=mismatched)
    with pytest.raises(ValueError, match="OPEN_DOMAIN_PROTOCOL_RUN_BINDING_MISMATCH"):
        service.execute_and_handoff(
            principal(), request(), idempotency_key="idem:alpha", candidate_id="candidate:alpha",
        )
    assert builder.build_calls == []
    assert bridge.calls == []
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        context.current()


def test_candidate_selection_must_be_explicit_and_unique():
    result = run_result()
    duplicate = replace(result, candidates=result.candidates + result.candidates)
    service, context, _application, builder, bridge = make_service(result=duplicate)
    with pytest.raises(ValueError, match="OPEN_DOMAIN_PROTOCOL_CANDIDATE_SELECTION_NOT_UNIQUE"):
        service.execute_and_handoff(
            principal(), request(), idempotency_key="idem:alpha", candidate_id="candidate:alpha",
        )
    assert builder.build_calls == []
    assert bridge.calls == []
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        context.current()


def test_protocol_application_rejects_run_without_application_closure():
    context = TenantContextProvider()
    result = replace(run_result(), application_closure=None)
    application = FakeApplication(context, result)
    builder = TrustedBuilder(context)
    handoff = FakeHandoff(context)
    service = OpenDomainProtocolApplicationService(
        application, handoff, builder, clock=lambda: NOW,
    )
    with pytest.raises(ValueError, match="OPEN_DOMAIN_PROTOCOL_APPLICATION_NOT_CLOSED"):
        service.execute_and_handoff(
            principal(), request(), idempotency_key="idem:no-closure",
            candidate_id="candidate:alpha",
        )
    assert builder.build_calls == []
    assert handoff.calls == []


def test_protocol_application_rejects_nondeterministically_closed_run_before_sir():
    context = TenantContextProvider()
    result = replace(
        run_result(),
        application_closure=SimpleNamespace(
            application_closed=True,
            deterministic_closed=False,
            bound_result=SimpleNamespace(disposition=SimpleNamespace(value="NONE")),
        ),
    )
    application = FakeApplication(context, result)
    builder = TrustedBuilder(context)
    handoff = FakeHandoff(context)
    service = OpenDomainProtocolApplicationService(
        application, handoff, builder, clock=lambda: NOW,
    )
    with pytest.raises(ValueError, match="OPEN_DOMAIN_PROTOCOL_APPLICATION_NOT_DETERMINISTICALLY_CLOSED"):
        service.execute_and_handoff(
            principal(), request(), idempotency_key="idem:unknown-closure",
            candidate_id="candidate:alpha",
        )
    assert builder.build_calls == []
    assert handoff.calls == []


def test_true_relation_value_can_reach_trusted_sir_and_protocol():
    result = replace(run_result(), relation_value="TRUE")
    service, _context, _application, builder, bridge = make_service(result=result)
    completed = service.execute_and_handoff(
        principal(), request(), idempotency_key="idem:alpha:relation-true",
        candidate_id="candidate:alpha",
    )
    assert completed.open_domain_result.relation_value == "TRUE"
    assert builder.build_calls == ["candidate:alpha"]
    assert len(bridge.calls) == 1
