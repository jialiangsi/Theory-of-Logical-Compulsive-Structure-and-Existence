"""Fail-closed handoff from an admitted OpenDomain candidate to SIR/RuleProtocol.

The bridge does not generate SIR or invent authorization context. It accepts the
SIR produced by the semantic service, verifies its exact OpenDomain/P_id/source
bindings, compiles the backend and RuleProtocol projections, then delegates the
separate validate/authorize/execute/readback/compensate lifecycle to the durable
ProtocolExecutionCoordinator runtime.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from .candidates import CandidateState
from .eag_ps import digest
from .model import CheckStatus, FourValue
from .open_domain import OpenDomainRunResult, PIdIdentityProofBinding
from .ps_identity import PSIdentityReceiptVerifier, PSIdentityRecordStore
from .ps_identity_revocation import PSIdentityRevocationSnapshotVerifier
from .ps_identity_sir_adapter import (
    EvidenceSnapshotBindingVerifier,
    PSIdentityPSTrustVerifier,
    PSIdentityRevocationSnapshotProvider,
    build_ps_identity_trust_receipt,
)
from .sir_v2 import SIRModuleV2, sir_v2_hash
from .sir_v2_backend import compile_sir_v2_to_backend
from .sir_v2_protocol import compile_sir_v2_to_protocol


@dataclass(frozen=True)
class OpenDomainProtocolHandoffResult:
    candidate_id: str
    protocol_id: str
    sir_hash: str
    protocol_hash: str
    p_id_receipt_ref: str
    p_id_receipt_digest: str
    backend_artifact_hash: str
    lifecycle_state: str
    lifecycle_version: int


class OpenDomainProtocolHandoffService:
    def __init__(
        self,
        *,
        candidate_store: Any,
        identity_record_store: PSIdentityRecordStore,
        identity_receipt_verifier: PSIdentityReceiptVerifier,
        revocation_snapshot_provider: PSIdentityRevocationSnapshotProvider,
        revocation_snapshot_verifier: PSIdentityRevocationSnapshotVerifier,
        evidence_snapshot_verifier: EvidenceSnapshotBindingVerifier,
        backend_registry: Any,
        protocol_runtime: Any,
        validation_context_provider: Callable[..., Mapping[str, Any]],
        protocol_context_provider: Callable[..., Mapping[str, Any]],
        clock: Callable[[], datetime] | None = None,
    ):
        for method in ("get", "is_admissible"):
            if not callable(getattr(candidate_store, method, None)):
                raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_STORE_INVALID")
        if not callable(getattr(identity_record_store, "get", None)):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_IDENTITY_STORE_INVALID")
        if not callable(getattr(identity_receipt_verifier, "verify", None)):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_IDENTITY_VERIFIER_INVALID")
        if not callable(getattr(revocation_snapshot_provider, "get_current", None)):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_REVOCATION_PROVIDER_INVALID")
        if not callable(getattr(revocation_snapshot_verifier, "verify", None)):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_REVOCATION_VERIFIER_INVALID")
        if not callable(getattr(evidence_snapshot_verifier, "verify_snapshot_ref", None)):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_EVIDENCE_VERIFIER_INVALID")
        if not callable(getattr(backend_registry, "resolve", None)):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_BACKEND_REGISTRY_INVALID")
        if not callable(getattr(protocol_runtime, "create_and_run", None)):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_RUNTIME_INVALID")
        if not callable(validation_context_provider) or not callable(protocol_context_provider):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CONTEXT_PROVIDER_INVALID")
        if clock is not None and not callable(clock):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CLOCK_INVALID")
        self.candidate_store = candidate_store
        self.identity_record_store = identity_record_store
        self.identity_receipt_verifier = identity_receipt_verifier
        self.revocation_snapshot_provider = revocation_snapshot_provider
        self.revocation_snapshot_verifier = revocation_snapshot_verifier
        self.evidence_snapshot_verifier = evidence_snapshot_verifier
        self.backend_registry = backend_registry
        self.protocol_runtime = protocol_runtime
        self.validation_context_provider = validation_context_provider
        self.protocol_context_provider = protocol_context_provider
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def _now(self, supplied: datetime | None) -> datetime:
        value = supplied or self.clock()
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CLOCK_INVALID")
        return value.astimezone(timezone.utc)

    @staticmethod
    def _candidate_result(
        result: OpenDomainRunResult, candidate_id: str,
    ):
        matches = [item for item in result.candidates if item.candidate_id == candidate_id]
        if len(matches) != 1 or not matches[0].admissible:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_NOT_ADMISSIBLE")
        return matches[0]

    @staticmethod
    def _identity_binding(
        result: OpenDomainRunResult, target_structure_ref: str,
    ) -> PIdIdentityProofBinding:
        matches = [
            item for item in result.identity_bindings
            if item.target_structure_ref == target_structure_ref
        ]
        if len(matches) != 1 or matches[0].validate():
            raise ValueError("OPEN_DOMAIN_PROTOCOL_P_ID_BINDING_INVALID")
        binding = matches[0]
        if (
            result.identity_lock_status != "LOCKED_WITHIN_SCOPE"
            or result.identity_revalidation_required
            or result.scope_reduction_required
        ):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_P_ID_SCOPE_NOT_LOCKED")
        return binding

    def handoff(
        self,
        result: OpenDomainRunResult,
        candidate_id: str,
        sir: SIRModuleV2,
        *,
        now: datetime | None = None,
    ) -> OpenDomainProtocolHandoffResult:
        instant = self._now(now)
        if not isinstance(result, OpenDomainRunResult) or not isinstance(sir, SIRModuleV2):
            raise TypeError("OPEN_DOMAIN_PROTOCOL_HANDOFF_INPUT_INVALID")
        if (
            not result.result_scope_digest
            or not result.evidence_snapshot_digest
            or result.identity_revalidation_required
            or result.scope_reduction_required
            or result.relation_value not in {"NOT_REQUIRED", "SATISFIED", "TRUE"}
        ):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_OPEN_DOMAIN_RESULT_NOT_EXECUTABLE")
        closure = result.application_closure
        closure_digest = getattr(closure, "result_digest", "")
        if (
            closure is None or not getattr(closure, "deterministic_closed", False)
            or not isinstance(closure_digest, str) or len(closure_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in closure_digest)
            or sir.application_closure_digest != closure_digest
        ):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_APPLICATION_CLOSURE_NOT_BOUND")
        candidate_result = self._candidate_result(result, candidate_id)
        candidate_record = self.candidate_store.get(candidate_id)
        candidate_digest = (
            digest(asdict(candidate_record.candidate))
            if candidate_record is not None else ""
        )
        if candidate_record is None:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_STORE_RECORD_MISSING")
        if candidate_record.candidate.candidate_id != candidate_id:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_STORE_ID_MISMATCH")
        if candidate_record.scope_id != result.scope_id or candidate_record.claim_id != result.claim_id:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_STORE_SCOPE_OR_CLAIM_MISMATCH")
        if candidate_record.candidate.scope_digest != result.result_scope_digest:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_STORE_SCOPE_DIGEST_MISMATCH")
        if candidate_record.state is not CandidateState.VALIDATED_WITHIN_SCOPE:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_STORE_STATE_NOT_ADMISSIBLE")
        if candidate_record.formal_status is not CheckStatus.PASS:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_STORE_FORMAL_STATUS_NOT_PASS")
        if candidate_record.evidence_value is not FourValue.TRUE:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_STORE_EVIDENCE_NOT_TRUE")
        if (
            candidate_result.state is not CandidateState.VALIDATED_WITHIN_SCOPE
            or candidate_result.evidence_value != FourValue.TRUE.value
        ):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_RESULT_NOT_ADMISSIBLE")
        if not self.candidate_store.is_admissible(candidate_id, now=instant):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_CANDIDATE_STORE_ADMISSIBILITY_EXPIRED")
        if (
            sir.scope_id != result.scope_id
            or sir.target_structure_ref != sir.anchor.reference_ref
            or sir.identity_contract_ref == ""
            or sir.evidence_snapshot_digest != result.evidence_snapshot_digest
            or sir.anchor.context_ref != (
                "open-domain-scope-sha256:" + result.result_scope_digest
            )
            or candidate_id not in sir.source_refs
            or not any(
                item.source_ref == candidate_id
                and item.content_hash == candidate_digest
                for item in sir.source_map
            )
        ):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_SIR_OPEN_DOMAIN_BINDING_MISMATCH")
        binding = self._identity_binding(result, sir.target_structure_ref)
        if binding.identity_contract_ref != sir.identity_contract_ref:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_SIR_P_ID_BINDING_MISMATCH")
        identity_record = self.identity_record_store.get(binding.receipt_ref)
        if identity_record is None or identity_record.validate():
            raise ValueError("OPEN_DOMAIN_PROTOCOL_P_ID_RECORD_UNAVAILABLE")
        identity_receipt = identity_record.receipt
        if (
            identity_receipt.receipt_ref != binding.receipt_ref
            or identity_receipt.certificate_ref != binding.certificate_ref
            or identity_receipt.certificate_digest != binding.certificate_digest
            or identity_receipt.identity_contract_ref != binding.identity_contract_ref
            or identity_receipt.scope_digest != binding.scope_digest
            or identity_receipt.target_structure_ref != binding.target_structure_ref
            or identity_receipt.scope_id != result.scope_id
        ):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_P_ID_RECORD_BINDING_MISMATCH")
        if self.evidence_snapshot_verifier.verify_snapshot_ref(
            sir.evidence_snapshot_ref, sir.evidence_snapshot_digest,
            tenant_ref=identity_receipt.tenant_ref, now=instant,
        ) is not True:
            raise ValueError("OPEN_DOMAIN_PROTOCOL_SIR_EVIDENCE_SNAPSHOT_INVALID")
        identity_scope_evidence_ref = (
            "open-domain-evidence-domain-by-scope-sha256:" + result.result_scope_digest
        )
        trust_receipt = build_ps_identity_trust_receipt(
            identity_receipt, evidence_snapshot_ref=identity_scope_evidence_ref,
        )
        trust_verifier = PSIdentityPSTrustVerifier(
            self.identity_record_store,
            self.identity_receipt_verifier,
            self.revocation_snapshot_provider,
            self.revocation_snapshot_verifier,
            self.evidence_snapshot_verifier,
            expected_scope_digest=binding.scope_digest,
            verifier_id=identity_receipt.verifier_id,
        )
        validation_context = self.validation_context_provider(
            result, candidate_record, sir, identity_record, now=instant,
        )
        if not isinstance(validation_context, Mapping):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_VALIDATION_CONTEXT_INVALID")
        validation_context = dict(validation_context)
        validation_context.setdefault("now", instant)
        backend_artifact = compile_sir_v2_to_backend(
            sir, validation_context, self.backend_registry,
        )
        protocol_context = self.protocol_context_provider(
            result, candidate_record, sir, identity_record,
            backend_artifact=backend_artifact, now=instant,
        )
        if not isinstance(protocol_context, Mapping):
            raise ValueError("OPEN_DOMAIN_PROTOCOL_REQUEST_CONTEXT_INVALID")
        protocol_context = dict(protocol_context)
        handoff_digest = digest({
            "open_domain_request_id": result.request_id,
            "candidate_id": candidate_id,
            "candidate_digest": candidate_digest,
            "sir_hash": sir_v2_hash(sir),
            "application_closure_digest": closure_digest,
            "p_id_receipt_ref": binding.receipt_ref,
            "scope_digest": binding.scope_digest,
        })
        protocol_context.update({
            "protocol_id": "rp:open-domain:" + handoff_digest,
            "request_id": "req:open-domain:" + handoff_digest,
            "task_id": "task:open-domain:" + handoff_digest,
            "idempotency_key": "idem:open-domain:" + handoff_digest,
            "now": instant,
            "p_id_certificate_ref": trust_receipt.certificate_ref,
            "p_id_certificate_digest": trust_receipt.certificate_digest,
            "p_id_trust_receipt": trust_receipt,
            "p_id_trust_verifier": trust_verifier,
            "p_id_scope_digest": binding.scope_digest,
            "evidence_snapshot_digest": sir.evidence_snapshot_digest,
        })
        artifact = compile_sir_v2_to_protocol(
            sir,
            validation_context=validation_context,
            protocol_context=protocol_context,
            backend_artifact=backend_artifact,
            backend_registry=self.backend_registry,
            p_id_trust_verifier=trust_verifier,
        )
        lifecycle = self.protocol_runtime.create_and_run(
            artifact.protocol, sir,
        )
        return OpenDomainProtocolHandoffResult(
            candidate_id=candidate_id,
            protocol_id=artifact.protocol.protocol_id,
            sir_hash=sir_v2_hash(sir),
            protocol_hash=artifact.protocol_hash,
            p_id_receipt_ref=binding.receipt_ref,
            p_id_receipt_digest=digest(asdict(identity_receipt)),
            backend_artifact_hash=artifact.projection.backend_artifact_hash,
            lifecycle_state=lifecycle.state.value if hasattr(lifecycle.state, "value") else str(lifecycle.state),
            lifecycle_version=lifecycle.version,
        )
