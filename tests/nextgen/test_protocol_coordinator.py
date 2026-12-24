from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen import (
    Ed25519AuthorizationVerifier, Ed25519CompensationVerifier,
    Ed25519ExecutionVerifier, Ed25519ProtocolReceiptSigner,
    Ed25519ReadbackVerifier,
)
from lcse_nextgen.sir_v2_protocol import compile_sir_v2_to_protocol
from test_sir_v2_protocol import prepared_inputs
from test_sir_v2_backend import validation_context
from test_sir_protocol import P_ID_TRUST
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceRecord, EvidenceVerification, HMACEvidenceVerifier,
)
from lcse_nextgen.evidence_store import SQLiteEvidenceStore
from lcse_nextgen.readback_evidence import EvidenceStoreReadbackResolver
from lcse_nextgen.protocol import ProtocolState
from lcse_nextgen.protocol_coordinator import (
    ProtocolExecutionCoordinator, ProtocolValidationDecision,
)
from lcse_nextgen.protocol_store import SQLiteProtocolStore


VERIFIER_ID = "ed25519:coordinator:key-2026-01"
PROVIDER_REF = "provider:target"


def make_request_and_sir():
    sir, context, registry, backend_artifact, _receipt, protocol_context = prepared_inputs()
    protocol_context = dict(protocol_context)
    protocol_context.update({
        "protocol_id": "rp:coordinator:001",
        "request_id": "request:coordinator:001",
        "task_id": "task:coordinator:001",
        "nonce": "nonce:coordinator:001:long",
        "idempotency_key": "idempotency:coordinator:001",
        "issued_at": context.now.isoformat(),
        "expires_at": (context.now + timedelta(hours=1)).isoformat(),
        "now": context.now,
    })
    capability_request = dict(protocol_context["capability_request"])
    capability_request["required_capability_refs"] = ["capability:account:update"]
    protocol_context["capability_request"] = capability_request
    artifact = compile_sir_v2_to_protocol(
        sir,
        validation_context=validation_context(context),
        protocol_context=protocol_context,
        backend_artifact=backend_artifact,
        backend_registry=registry,
        p_id_trust_verifier=P_ID_TRUST,
    )
    return artifact.protocol, sir

def make_request():
    return make_request_and_sir()[0]


class Validation:
    def __init__(self, decision=None):
        self.decision = decision or ProtocolValidationDecision(
            "VALIDATED", validation_ref="validation:coordinator:001",
        )

    def validate(self, request, record, *, now):
        return self.decision


class Authorization:
    def __init__(
        self, signer, *, actor="agent:1",
        capabilities=("capability:account:update",), decision="ALLOW",
    ):
        self.signer = signer
        self.actor = actor
        self.capabilities = capabilities
        self.decision = decision

    def authorize(self, request, record, *, now):
        return self.signer.sign_authorization(
            record, actor_ref=self.actor, decision=self.decision,
            capability_refs=self.capabilities, issued_at=now.isoformat(),
            expires_at=(now + timedelta(minutes=5)).isoformat(),
            receipt_id="authorization:coordinator:001",
        )


class Execution:
    def __init__(self, signer, *, outcome="SUCCESS", crash_once=False, reconcile_outcome="SUCCESS"):
        self.signer = signer
        self.outcome = outcome
        self.crash_once = crash_once
        self.reconcile_outcome = reconcile_outcome
        self.started_at = None
        self.execute_calls = 0
        self.reconcile_calls = 0

    def begin(self, request, record, *, now):
        self.started_at = now
        return self.signer.sign_execution(
            record, execution_ref="execution:coordinator:001",
            provider_ref=PROVIDER_REF, provider_request_id=record.idempotency_key,
            outcome="STARTED", started_at=now.isoformat(),
            receipt_id="execution-start:coordinator:001",
        )

    def execute_idempotently(self, request, record, *, now):
        self.execute_calls += 1
        if self.crash_once:
            self.crash_once = False
            raise TimeoutError("simulated lost response after idempotent provider submission")
        return self.signer.sign_execution(
            record, execution_ref="execution:coordinator:001",
            provider_ref=PROVIDER_REF, provider_request_id=record.idempotency_key,
            outcome=self.outcome, started_at=self.started_at.isoformat(),
            completed_at=now.isoformat(),
            receipt_id="execution-result:coordinator:001",
        )

    def reconcile(self, request, record, *, now):
        self.reconcile_calls += 1
        return self.signer.sign_execution(
            record, execution_ref="execution:coordinator:001",
            provider_ref=PROVIDER_REF, provider_request_id=record.idempotency_key,
            outcome=self.reconcile_outcome, started_at=self.started_at.isoformat(),
            completed_at=now.isoformat(),
            reconciliation_ref=record.reconciliation_ref,
            receipt_id="execution-reconciled:coordinator:001",
        )


class Readback:
    def __init__(self, signer, *, observation_evidence_snapshot_digest, observed_state_hash, outcome="MATCH"):
        self.signer = signer
        self.observation_evidence_snapshot_digest = observation_evidence_snapshot_digest
        self.observed_state_hash = observed_state_hash
        self.outcome = outcome

    def readback(self, request, record, *, now):
        contract = record.readback_contracts[0]
        contract_id, target, version = contract[:3]
        provider_ref = contract[5] if len(contract) >= 6 else ""
        return self.signer.sign_readback(
            record, readback_contract_ref=contract_id,
            target_structure_ref=target, observed_version=version,
            observed_state_hash=self.observed_state_hash, outcome=self.outcome,
            observed_at=now.isoformat(), receipt_id="readback:coordinator:001",
            provider_ref=provider_ref,
            observation_evidence_snapshot_digest=self.observation_evidence_snapshot_digest if provider_ref else "",
        )


class Compensation:
    def __init__(self, signer, *, outcome="SUCCESS"):
        self.signer = signer
        self.outcome = outcome

    def compensate(self, request, record, *, now):
        return self.signer.sign_compensation(
            record, compensation_ref="compensation:coordinator:001",
            provider_ref=PROVIDER_REF, provider_request_id=record.idempotency_key,
            outcome=self.outcome, completed_at=now.isoformat(),
            receipt_id="compensation:coordinator:001",
        )


def _set_observed_path(root, path, value):
    current = root
    for part in path[:-1]:
        current = current.setdefault(part, {})
    current[path[-1]] = value


def _postcondition_satisfied(actual, expected, operator):
    if type(actual) is not type(expected):
        return False
    if operator == "EQ":
        return actual == expected
    if operator == "NE":
        return actual != expected
    if operator == "LT":
        return actual < expected
    if operator == "LE":
        return actual <= expected
    if operator == "GT":
        return actual > expected
    if operator == "GE":
        return actual >= expected
    return False


def _failing_observed_value(expected, operator):
    if operator == "NE":
        return expected
    if operator in {"LT", "LE"}:
        if type(expected) in {int, float}:
            return expected + 1
        return expected if operator == "LT" else expected + "__mismatch__"
    if operator in {"GT", "GE"}:
        if type(expected) in {int, float}:
            return expected - 1
        return expected if operator == "GT" else ""
    if type(expected) in {int, float}:
        return expected + 1
    if isinstance(expected, str):
        return expected + "__mismatch__"
    if isinstance(expected, bool):
        return not expected
    return "__mismatch__"


def populate_readback_evidence_store(
    store, request, *, now=None, outcome="MATCH",
    id_prefix="coordinator-readback",
):
    raw_contract = request.output_contract["sir_readback_contracts"][0]
    target_ref = raw_contract["target_structure_ref"]
    scope_id = raw_contract["scope_id"]
    postcondition_refs = tuple(raw_contract["postcondition_refs"])
    specs = tuple(raw_contract["postcondition_specs"])
    now = now or datetime.now(timezone.utc)
    verifier = store.verifier
    if verifier is None:
        raise ValueError("READBACK_EVIDENCE_TEST_VERIFIER_REQUIRED")
    observed_attributes = {}
    for index, spec in enumerate(specs):
        actual = spec["expected_value"]
        if outcome == "MISMATCH" and index == 0:
            actual = _failing_observed_value(actual, spec["comparison_operator"])
        _set_observed_path(observed_attributes, tuple(spec["attribute_path"]), actual)
    existing_claims = {
        item.claim_id: item for item in store.snapshot(now=now).claims
    }
    claim_ids = []
    for index, predicate_ref in enumerate(postcondition_refs):
        spec = next(item for item in specs if item["condition_ref"] == predicate_ref)
        actual = observed_attributes
        for part in spec["attribute_path"]:
            actual = actual[part]
        satisfied = _postcondition_satisfied(
            actual, spec["expected_value"], spec["comparison_operator"],
        )
        claim = ClaimRecord(
            f"claim:coordinator-readback:{index}", target_ref, predicate_ref,
            "true", scope_id, request.semantic_version,
        )
        existing_claim = existing_claims.get(claim.claim_id)
        if existing_claim is None:
            store.register_claim(claim)
            existing_claims[claim.claim_id] = claim
        elif existing_claim != claim:
            raise ValueError("READBACK_EVIDENCE_CLAIM_BINDING_CONFLICT")
        payload = {
            "claim_id": claim.claim_id, "subject_ref": target_ref,
            "predicate_ref": predicate_ref, "scope_id": scope_id,
            "target_structure_ref": target_ref,
            "observed_version": raw_contract["expected_structure_version"],
            "provider_ref": raw_contract["observation_method_ref"],
            "observed_state_hash": digest(observed_attributes),
            "observed_attributes": observed_attributes,
        }
        evidence = EvidenceRecord(
            f"evidence:{id_prefix}:{index}", claim.claim_id,
            "SUPPORTS" if satisfied else "REFUTES",
            f"source:{id_prefix}:{index}", f"family:{id_prefix}:{index}",
            scope_id, now.isoformat(), payload, digest(payload), EvidenceVerification.VERIFIED,
            (now + timedelta(hours=1)).isoformat(),
            (f"provenance:{id_prefix}:{index}",),
        )
        receipt = verifier.sign(
            evidence, verified_at=now.isoformat(),
            expires_at=(now + timedelta(hours=1)).isoformat(),
        )
        store.append_evidence(evidence, receipt=receipt)
        claim_ids.append(claim.claim_id)
    snapshot = store.snapshot_for_claims(tuple(sorted(claim_ids)), scope_id)
    return snapshot.snapshot_digest, digest(observed_attributes)




def build_readback_evidence_store(tmp_path, suffix, *, outcome="MATCH"):
    request = make_request()
    now = datetime.now(timezone.utc)
    verifier = HMACEvidenceVerifier(
        b"coordinator-readback-evidence-key-at-least-32-bytes",
        "evidence:coordinator-readback:v1",
    )
    store = SQLiteEvidenceStore(
        tmp_path / f"readback-evidence-{suffix}.sqlite",
        verifier=verifier, tenant_ref="tenant:coordinator-readback",
    )
    snapshot_digest, observed_state_hash = populate_readback_evidence_store(
        store, request, now=now, outcome=outcome,
    )
    return store, snapshot_digest, observed_state_hash


def build_coordinator(tmp_path, *, execution_outcome="SUCCESS", readback_outcome="MATCH",
                      compensation_outcome="SUCCESS", crash_once=False,
                      reconcile_outcome="SUCCESS", actor="agent:1",
                      capabilities=("capability:account:update",), validation_decision=None,
                      authorization_decision="ALLOW", request_loader=None):
    private = Ed25519PrivateKey.generate()
    signer = Ed25519ProtocolReceiptSigner(private, VERIFIER_ID)
    auth_verifier = Ed25519AuthorizationVerifier(private.public_key(), VERIFIER_ID)
    execution_verifier = Ed25519ExecutionVerifier(
        private.public_key(), VERIFIER_ID, provider_ref=PROVIDER_REF,
    )
    compensation_verifier = Ed25519CompensationVerifier(
        private.public_key(), VERIFIER_ID, provider_ref=PROVIDER_REF,
    )
    evidence_store, observation_digest, observed_state_hash = build_readback_evidence_store(
        tmp_path, str(id(private)), outcome=readback_outcome,
    )
    readback_verifier = Ed25519ReadbackVerifier(
        private.public_key(), VERIFIER_ID,
        evidence_resolver=EvidenceStoreReadbackResolver(evidence_store),
    )
    store = SQLiteProtocolStore(
        tmp_path / "protocol.sqlite",
        authorization_verifier=auth_verifier,
        execution_verifier=execution_verifier,
        readback_verifier=readback_verifier,
        compensation_verifier=compensation_verifier,
    )
    execution = Execution(
        signer, outcome=execution_outcome, crash_once=crash_once,
        reconcile_outcome=reconcile_outcome,
    )
    coordinator = ProtocolExecutionCoordinator(
        store,
        request_loader=request_loader,
        validation_provider=Validation(validation_decision),
        authorization_provider=Authorization(
            signer, actor=actor, capabilities=capabilities,
            decision=authorization_decision,
        ),
        execution_provider=execution,
        readback_provider=Readback(
            signer, observation_evidence_snapshot_digest=observation_digest,
            observed_state_hash=observed_state_hash, outcome=readback_outcome,
        ),
        compensation_provider=Compensation(signer, outcome=compensation_outcome),
        clock=lambda: datetime.now(timezone.utc),
    )
    return coordinator, store, execution


def test_protocol_coordinator_drives_full_signed_commit(tmp_path):
    request = make_request()
    coordinator, store, _ = build_coordinator(tmp_path)
    result = coordinator.create_and_run(request)
    assert result.state is ProtocolState.VERIFIED_COMMITTED
    assert store.verify_audit_chain(request.protocol_id)


def test_protocol_coordinator_resumes_after_lost_provider_response(tmp_path):
    request = make_request()
    coordinator, store, execution = build_coordinator(tmp_path, crash_once=True)
    with pytest.raises(TimeoutError):
        coordinator.create_and_run(request)
    pending = store.get(request.protocol_id)
    assert pending.state is ProtocolState.EXECUTING
    result = coordinator.resume(request.protocol_id, request=request)
    assert result.state is ProtocolState.VERIFIED_COMMITTED
    assert execution.execute_calls == 2
    assert store.verify_audit_chain(request.protocol_id)


def test_protocol_coordinator_reconciles_unknown_execution_before_readback(tmp_path):
    request = make_request()
    coordinator, store, execution = build_coordinator(
        tmp_path, execution_outcome="UNKNOWN", reconcile_outcome="SUCCESS",
    )
    result = coordinator.create_and_run(request)
    assert result.state is ProtocolState.VERIFIED_COMMITTED
    assert execution.reconcile_calls == 1
    assert result.reconciliation_ref.startswith("reconciliation:")
    assert store.verify_audit_chain(request.protocol_id)


def test_protocol_coordinator_compensates_readback_mismatch(tmp_path):
    request = make_request()
    coordinator, store, _ = build_coordinator(
        tmp_path, readback_outcome="MISMATCH",
    )
    result = coordinator.create_and_run(request)
    assert result.state is ProtocolState.COMPENSATED
    assert result.compensation_receipt_digest
    assert store.verify_audit_chain(request.protocol_id)


def test_protocol_coordinator_fails_closed_on_actor_or_capability_mismatch(tmp_path):
    request = make_request()
    coordinator, store, _ = build_coordinator(tmp_path, actor="agent:other")
    with pytest.raises(ValueError, match="ACTOR_BINDING_MISMATCH"):
        coordinator.create_and_run(request)
    pending = store.get(request.protocol_id)
    assert pending.state is ProtocolState.AUTH_PENDING

    request2 = replace(
        request,
        protocol_id="rp:coordinator:002",
        request_id="request:coordinator:002",
        task_id="task:coordinator:002",
        nonce="nonce:coordinator:002:long",
        idempotency_key="idempotency:coordinator:002",
    )
    coordinator2, store2, _ = build_coordinator(
        tmp_path, capabilities=(),
    )
    with pytest.raises(ValueError, match="CAPABILITY_BINDING_MISMATCH"):
        coordinator2.create_and_run(request2)
    assert store2.get(request2.protocol_id).state is ProtocolState.AUTH_PENDING


def test_protocol_coordinator_pauses_for_evidence_then_resumes(tmp_path):
    request = make_request()
    coordinator, store, _ = build_coordinator(
        tmp_path,
        validation_decision=ProtocolValidationDecision(
            "NEEDS_EVIDENCE", evidence_request_ref="evidence-request:001",
        ),
    )
    paused = coordinator.create_and_run(request)
    assert paused.state is ProtocolState.NEEDS_EVIDENCE
    assert paused.evidence_request_ref == "evidence-request:001"
    coordinator.validation_provider.decision = ProtocolValidationDecision(
        "VALIDATED", validation_ref="validation:after-evidence",
    )
    result = coordinator.resume(request.protocol_id, request=request)
    assert result.state is ProtocolState.VERIFIED_COMMITTED
    assert store.verify_audit_chain(request.protocol_id)


def test_protocol_coordinator_pauses_for_human_review_and_denies_authorization(tmp_path):
    request = make_request()
    coordinator, store, _ = build_coordinator(
        tmp_path,
        validation_decision=ProtocolValidationDecision(
            "NEEDS_HUMAN", human_review_ref="human-review:001",
        ),
    )
    paused = coordinator.create_and_run(request)
    assert paused.state is ProtocolState.NEEDS_HUMAN
    coordinator.validation_provider.decision = ProtocolValidationDecision(
        "VALIDATED", validation_ref="validation:after-human",
    )
    result = coordinator.resume(request.protocol_id, request=request)
    assert result.state is ProtocolState.VERIFIED_COMMITTED

    request2 = make_request()
    request2 = replace(
        request2,
        protocol_id="rp:coordinator:denied",
        request_id="request:coordinator:denied",
        task_id="task:coordinator:denied",
        nonce="nonce:coordinator:denied:long",
        idempotency_key="idempotency:coordinator:denied",
    )
    denied_coordinator, denied_store, _ = build_coordinator(
        tmp_path, authorization_decision="DENY", capabilities=(),
    )
    denied = denied_coordinator.create_and_run(request2)
    assert denied.state is ProtocolState.DENIED
    assert denied.error_code == "AUTHORIZATION_DENIED"
    assert denied_store.verify_audit_chain(request2.protocol_id)


def test_protocol_coordinator_escalates_unresolved_execution_and_failed_compensation(tmp_path):
    request = make_request()
    coordinator, store, _ = build_coordinator(
        tmp_path, execution_outcome="UNKNOWN", reconcile_outcome="UNKNOWN",
    )
    manual = coordinator.create_and_run(request)
    assert manual.state is ProtocolState.MANUAL_RECOVERY
    assert manual.reconciliation_ref
    assert manual.human_review_ref

    request2 = replace(
        make_request(),
        protocol_id="rp:coordinator:comp-failed",
        request_id="request:coordinator:comp-failed",
        task_id="task:coordinator:comp-failed",
        nonce="nonce:coordinator:comp-failed:long",
        idempotency_key="idempotency:coordinator:comp-failed",
    )
    coordinator2, store2, _ = build_coordinator(
        tmp_path, readback_outcome="MISMATCH", compensation_outcome="FAILED",
    )
    failed = coordinator2.create_and_run(request2)
    assert failed.state is ProtocolState.MANUAL_RECOVERY
    assert failed.error_code == "COMPENSATION_FAILED"
    assert failed.human_review_ref
    assert store.verify_audit_chain(request.protocol_id)
    assert store2.verify_audit_chain(request2.protocol_id)


def test_protocol_coordinator_requires_durable_request_loader_for_recovery(tmp_path):
    request = make_request()
    coordinator, _, _ = build_coordinator(
        tmp_path, crash_once=True, request_loader=lambda _protocol_id: request,
    )
    with pytest.raises(TimeoutError):
        coordinator.create_and_run(request)
    result = coordinator.resume(request.protocol_id)
    assert result.state is ProtocolState.VERIFIED_COMMITTED
