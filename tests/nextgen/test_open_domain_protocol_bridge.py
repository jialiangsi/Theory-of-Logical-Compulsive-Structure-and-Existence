from dataclasses import asdict, replace

import pytest
from datetime import datetime, timezone
from types import SimpleNamespace

from lcse_nextgen.candidates import CandidateRecord, CandidateState
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.model import CheckStatus, FourValue, SemanticCandidate
from lcse_nextgen import BackendCapabilityProfile
from lcse_nextgen.open_domain import (
    OpenDomainCandidateResult, OpenDomainRunResult, PIdIdentityProofBinding,
)
from lcse_nextgen.open_domain_protocol_bridge import OpenDomainProtocolHandoffService
from test_ps_identity_sir_adapter import EvidenceVerifier, TENANT, build_receipt
from test_sir_v2_backend import signed_backend_registry, validation_context
from test_sir_v2_protocol import prepared_inputs


NOW = datetime(2026, 12, 24, 8, 0, tzinfo=timezone.utc)


class IdentityRecordStore:
    def __init__(self, record):
        self.record = record
    def get(self, receipt_ref):
        return self.record if receipt_ref == self.record.receipt.receipt_ref else None


class RevocationProvider:
    def __init__(self, snapshot):
        self.snapshot = snapshot
    def get_current(self, *, tenant_ref, issuer_ref):
        if tenant_ref == self.snapshot.tenant_ref and issuer_ref == self.snapshot.issuer_ref:
            return self.snapshot
        return None


class CandidateStore:
    def __init__(self, record):
        self.record = record
    def get(self, candidate_id):
        return self.record if candidate_id == self.record.candidate.candidate_id else None
    def is_admissible(self, candidate_id, *, now):
        return candidate_id == self.record.candidate.candidate_id


class ProtocolRuntime:
    def __init__(self):
        self.calls = []
    def create_and_run(self, protocol, sir):
        self.calls.append((protocol, sir))
        return SimpleNamespace(state="VALIDATING", version=3)


def test_open_domain_admission_hands_off_only_with_matching_ed25519_p_id_scope():
    sir, sir_context, _old_backend_registry, _old_backend_artifact, _old_receipt, protocol_context = prepared_inputs()
    now = sir_context.now
    operation = sir_context.think_graph.nodes[0].operation
    profile = BackendCapabilityProfile(
        "backend:python", "python", "1.0.0", sir.scope_id,
        ("cap:structural",), (operation.operation_id,), ("Account",), ("budget:1",),
        (operation.footprint.side_effect_class,), True, True,
    )
    backend_registry = signed_backend_registry(profile, now)
    scope_digest = "a" * 64  # P_id identity-local scope digest
    open_domain_scope_digest = "d" * 64  # broader committed OpenDomain scope digest
    closure_digest = "c" * 64
    sir = replace(
        sir,
        application_closure_digest=closure_digest,
        anchor=replace(
            sir.anchor,
            context_ref="open-domain-scope-sha256:" + open_domain_scope_digest,
        ),
    )
    record, identity_receipt_verifier, revocation_snapshot, revocation_verifier = build_receipt(
        target_structure_ref=sir.target_structure_ref,
        identity_contract_ref=sir.identity_contract_ref,
        scope_id=sir.scope_id,
        scope_digest=scope_digest,
        semantic_version=sir.semantic_version,
        tenant_ref=protocol_context["rule_scope_context"]["tenant"],
        evidence_snapshot_digest="e" * 64,
        now=now,
    )
    evidence_verifier = EvidenceVerifier(
        ref=sir.evidence_snapshot_ref,
        digest_value=sir.evidence_snapshot_digest,
        tenant_ref=protocol_context["rule_scope_context"]["tenant"],
        identity_scope_ref=(
            "open-domain-evidence-domain-by-scope-sha256:" + open_domain_scope_digest
        ),
        identity_scope_digest=record.receipt.scope_evidence_snapshot_digest,
    )
    candidate_id = "candidate:open-domain-sir-handoff"
    candidate = SemanticCandidate(
        candidate_id=candidate_id,
        kind="STRUCTURE",
        payload={"target_structure_ref": sir.target_structure_ref},
        source_refs=("evidence:open-domain-handoff",),
        generator="test-semantic-service",
        generator_version="1.0.0",
        scope_id=sir.scope_id,
        status="PROPOSED_UNVERIFIED",
        scope_digest=open_domain_scope_digest,
    )
    candidate_digest = digest(asdict(candidate))
    sir = replace(
        sir,
        source_refs=(candidate_id,),
        source_map=tuple(
            replace(item, source_ref=candidate_id, content_hash=candidate_digest)
            for item in sir.source_map
        ),
    )
    candidate_record = CandidateRecord(
        candidate=candidate,
        state=CandidateState.VALIDATED_WITHIN_SCOPE,
        scope_id=sir.scope_id,
        claim_id="claim:open-domain-handoff",
        evidence_value=FourValue.TRUE,
        formal_status=CheckStatus.PASS,
    )
    candidate_result = OpenDomainCandidateResult(
        candidate_id=candidate_id,
        state=CandidateState.VALIDATED_WITHIN_SCOPE,
        version=1,
        admissible=True,
        evidence_value=FourValue.TRUE.value,
        evidence_snapshot_digest=sir.evidence_snapshot_digest,
        assessment_digest="f" * 64,
    )
    receipt = record.receipt
    suffix = receipt.receipt_ref.removeprefix("p-id-receipt-sha256:")
    binding = PIdIdentityProofBinding(
        target_structure_ref=receipt.target_structure_ref,
        proof_ref="proof:p-id:" + suffix,
        receipt_ref=receipt.receipt_ref,
        certificate_ref=receipt.certificate_ref,
        certificate_digest=receipt.certificate_digest,
        identity_contract_ref=receipt.identity_contract_ref,
        scope_digest=receipt.scope_digest,
        checker_version=receipt.checker_version,
    )
    result = OpenDomainRunResult(
        request_id="open-domain-request:handoff",
        claim_id="claim:open-domain-handoff",
        scope_id=sir.scope_id,
        candidates=(candidate_result,),
        completed_at=now.isoformat(),
        evidence_snapshot_digest=sir.evidence_snapshot_digest,
        input_scope_digest="b" * 64,
        result_scope_digest=open_domain_scope_digest,
        identity_lock_status="LOCKED_WITHIN_SCOPE",
        identity_bindings=(binding,),
        application_closure=SimpleNamespace(deterministic_closed=True, result_digest=closure_digest),
    )
    runtime = ProtocolRuntime()
    service = OpenDomainProtocolHandoffService(
        candidate_store=CandidateStore(candidate_record),
        identity_record_store=IdentityRecordStore(record),
        identity_receipt_verifier=identity_receipt_verifier,
        revocation_snapshot_provider=RevocationProvider(revocation_snapshot),
        revocation_snapshot_verifier=revocation_verifier,
        evidence_snapshot_verifier=evidence_verifier,
        backend_registry=backend_registry,
        protocol_runtime=runtime,
        validation_context_provider=lambda *_args, now, **_kwargs: validation_context(
            replace(sir_context, now=now),
        ),
        protocol_context_provider=lambda *_args, **_kwargs: protocol_context,
        clock=lambda: now,
    )
    handoff = service.handoff(result, candidate_id, sir, now=now)
    assert handoff.candidate_id == candidate_id
    assert handoff.p_id_receipt_ref == receipt.receipt_ref
    assert handoff.p_id_receipt_digest == digest(asdict(receipt))

    with pytest.raises(ValueError, match="OPEN_DOMAIN_PROTOCOL_APPLICATION_CLOSURE_NOT_BOUND"):
        service.handoff(
            result, candidate_id, replace(sir, application_closure_digest="f" * 64), now=now,
        )
    assert len(runtime.calls) == 1
    assert handoff.sir_hash
    assert handoff.protocol_hash
    assert handoff.lifecycle_state == "VALIDATING"
    assert len(runtime.calls) == 1
    true_handoff = service.handoff(
        replace(result, relation_value="TRUE"), candidate_id, sir, now=now,
    )
    assert true_handoff.candidate_id == candidate_id
    assert len(runtime.calls) == 2
    protocol, persisted_sir = runtime.calls[0]
    assert protocol.p_id_trust_receipt_ref == receipt.receipt_ref
    assert protocol.p_id_certificate_ref == receipt.certificate_ref
    assert protocol.sir_hash == handoff.sir_hash
    assert persisted_sir == sir

    # The bridge must refuse stale OpenDomain bindings before calling the runtime.
    runtime_call_count = len(runtime.calls)
    altered_candidate = replace(candidate, payload={"target_structure_ref": "structure:other"})
    service.candidate_store = CandidateStore(
        replace(candidate_record, candidate=altered_candidate),
    )
    with pytest.raises(
        ValueError, match="OPEN_DOMAIN_PROTOCOL_SIR_OPEN_DOMAIN_BINDING_MISMATCH",
    ):
        service.handoff(result, candidate_id, sir, now=now)
    assert len(runtime.calls) == runtime_call_count

    service.candidate_store = CandidateStore(candidate_record)
    altered_binding = replace(binding, scope_digest="c" * 64)
    with pytest.raises(
        ValueError, match="OPEN_DOMAIN_PROTOCOL_P_ID_RECORD_BINDING_MISMATCH",
    ):
        service.handoff(
            replace(result, identity_bindings=(altered_binding,)),
            candidate_id, sir, now=now,
        )
    assert len(runtime.calls) == runtime_call_count

    service.identity_record_store = IdentityRecordStore(
        replace(record, tenant_ref="tenant:other"),
    )
    with pytest.raises(
        ValueError, match="OPEN_DOMAIN_PROTOCOL_P_ID_RECORD_UNAVAILABLE",
    ):
        service.handoff(result, candidate_id, sir, now=now)
    assert len(runtime.calls) == runtime_call_count

    revoked_record, revoked_receipt_verifier, revoked_snapshot, revoked_snapshot_verifier = build_receipt(
        revoke_self=True,
        target_structure_ref=sir.target_structure_ref,
        identity_contract_ref=sir.identity_contract_ref,
        scope_id=sir.scope_id,
        scope_digest=scope_digest,
        semantic_version=sir.semantic_version,
        tenant_ref=protocol_context["rule_scope_context"]["tenant"],
        evidence_snapshot_digest=sir.evidence_snapshot_digest,
        now=now,
    )
    revoked_receipt = revoked_record.receipt
    revoked_suffix = revoked_receipt.receipt_ref.removeprefix("p-id-receipt-sha256:")
    revoked_binding = replace(
        binding,
        proof_ref="proof:p-id:" + revoked_suffix,
        receipt_ref=revoked_receipt.receipt_ref,
        certificate_ref=revoked_receipt.certificate_ref,
        certificate_digest=revoked_receipt.certificate_digest,
        identity_contract_ref=revoked_receipt.identity_contract_ref,
        scope_digest=revoked_receipt.scope_digest,
        checker_version=revoked_receipt.checker_version,
    )
    revoked_service = OpenDomainProtocolHandoffService(
        candidate_store=CandidateStore(candidate_record),
        identity_record_store=IdentityRecordStore(revoked_record),
        identity_receipt_verifier=revoked_receipt_verifier,
        revocation_snapshot_provider=RevocationProvider(revoked_snapshot),
        revocation_snapshot_verifier=revoked_snapshot_verifier,
        evidence_snapshot_verifier=evidence_verifier,
        backend_registry=backend_registry,
        protocol_runtime=runtime,
        validation_context_provider=lambda *_args, now, **_kwargs: validation_context(
            replace(sir_context, now=now),
        ),
        protocol_context_provider=lambda *_args, **_kwargs: protocol_context,
        clock=lambda: now,
    )
    with pytest.raises(
        ValueError, match="RULE_PROTOCOL_P_ID_TRUST_RECEIPT_INVALID",
    ):
        revoked_service.handoff(
            replace(result, identity_bindings=(revoked_binding,)),
            candidate_id, sir, now=now,
        )
    assert len(runtime.calls) == runtime_call_count

    from lcse_nextgen.backend_registry import HMACBackendAuthorityVerifier

    service.identity_record_store = IdentityRecordStore(record)
    backend_registry.authority_verifier = HMACBackendAuthorityVerifier(
        b"wrong-backend-authority-key-at-least-32-bytes!!",
        "sir-v2-backend:v1",
    )
    with pytest.raises(
        ValueError, match="SIR_V2_BACKEND_REGISTRY_REJECTED:BACKEND_PROFILE_ATTESTATION_INVALID",
    ):
        service.handoff(result, candidate_id, sir, now=now)
    assert len(runtime.calls) == runtime_call_count


def test_open_domain_protocol_handoff_rejects_unlocked_or_scope_mismatched_result():
    sir, _context, _registry, _backend, _receipt, _protocol_context = prepared_inputs()
    service = object.__new__(OpenDomainProtocolHandoffService)
    result = OpenDomainRunResult(
        request_id="open-domain-request:blocked",
        claim_id="claim:blocked",
        scope_id=sir.scope_id,
        candidates=(),
        completed_at=NOW.isoformat(),
        evidence_snapshot_digest=sir.evidence_snapshot_digest,
        result_scope_digest="a" * 64,
        identity_lock_status="NOT_REQUIRED",
        identity_revalidation_required=True,
    )
    try:
        service.handoff(result, "candidate:missing", sir, now=NOW)
    except ValueError as exc:
        assert str(exc) == "OPEN_DOMAIN_PROTOCOL_OPEN_DOMAIN_RESULT_NOT_EXECUTABLE"
    else:
        raise AssertionError("unlocked OpenDomain result must not reach RuleProtocol")
