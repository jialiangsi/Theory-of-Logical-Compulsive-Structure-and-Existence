"""Direct SIR/0.2 to RuleProtocol/2.1 compiler and independent verifier.

SIR/0.2 remains the canonical IR. This module does not downgrade it to SIR/0.1:
the RuleProtocol request binds the original SIR/0.2 hash and explicitly projects
only the fields required by the protocol contract. All remaining SIR/0.2 fields
remain bound by that canonical hash.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from typing import Any, Mapping

from .eag_ps import digest
from .kernel import validate_think_graph
from .model import CheckStatus
from .ps_trust import PSTrustReceipt, PSTrustVerifier
from .rules import RuleResolutionStatus, validate_rule_snapshot
from .sir import (
    ConstraintKind, SIRExternalRuleReference, SIRExternalRuleReferenceKind,
    RuleProtocolRequest, _validate_protocol_context,
    protocol_hash, validate_rule_protocol_request,
    validate_protocol_p_id_trust_binding, SIRExternalRuleReference,
    SIRExternalRuleReferenceKind,
)
from .sir_v2 import SIRModuleV2, sir_v2_hash, validate_sir_v2
from .sir_v2_backend import SIRV2BackendArtifact, verify_sir_v2_backend_artifact


PROJECTION_VERSION = "LCSE-SIR-V2-RULEPROTOCOL-BINDING/0.2.0"
BOUND_SOURCE_FIELDS = (
    "sir_id", "semantic_version", "scope_id", "target_structure_ref",
    "target_structure_version", "identity_contract_ref", "structures",
    "constraints", "think_graph", "evidence_snapshot_ref",
)


@dataclass(frozen=True)
class SIRV2ProtocolProjection:
    projection_version: str
    source_sir_v2_hash: str
    protocol_basis_digest: str
    bound_source_fields: tuple[str, ...]
    omitted_v2_fields: tuple[str, ...]
    backend_artifact_hash: str
    p_id_trust_receipt_digest: str
    external_rule_refs: tuple[SIRExternalRuleReference, ...]
    projection_digest: str


@dataclass(frozen=True)
class SIRV2ProtocolArtifact:
    sir_v2_hash: str
    protocol: RuleProtocolRequest
    protocol_hash: str
    projection: SIRV2ProtocolProjection
    backend_artifact: SIRV2BackendArtifact
    p_id_trust_receipt: PSTrustReceipt


@dataclass(frozen=True)
class SIRV2ProtocolVerification:
    valid: bool
    issues: tuple[str, ...]
    sir_v2_hash: str
    protocol_hash: str
    projection_digest: str


def derive_sir_v2_external_rule_refs(sir: SIRModuleV2) -> tuple[SIRExternalRuleReference, ...]:
    """Preserve operation-level references not represented as formal SIR constraints."""
    if not isinstance(sir, SIRModuleV2):
        raise ValueError("SIR_V2_EXTERNAL_REFERENCE_SOURCE_INVALID")
    refs = set()
    def add(ref: str, kind: SIRExternalRuleReferenceKind, source_ref: str) -> None:
        if isinstance(ref, str) and ref.strip():
            refs.add((ref, kind, source_ref))
    for node in sir.think_graph.nodes:
        operation = node.operation
        for ref in operation.precondition_ids:
            add(ref, SIRExternalRuleReferenceKind.PRECONDITION, operation.operation_id)
        for ref in operation.postcondition_ids:
            add(ref, SIRExternalRuleReferenceKind.POSTCONDITION, operation.operation_id)
        add(operation.domain_rule_ref, SIRExternalRuleReferenceKind.DOMAIN_RULE,
            operation.operation_id)
        for ref in node.target_contract.required_conditions:
            add(ref, SIRExternalRuleReferenceKind.TARGET_CONDITION,
                node.target_contract.target_ref)
    for contract in sir.readback_contracts:
        for ref in contract.postcondition_refs:
            add(ref, SIRExternalRuleReferenceKind.READBACK_POSTCONDITION,
                contract.contract_id)
    return tuple(SIRExternalRuleReference(ref, kind, source_ref, sir.scope_id,
        sir.semantic_version) for ref, kind, source_ref in sorted(
            refs, key=lambda item: (item[1].value, item[0], item[2])))


def _backend_artifact_hash(artifact: SIRV2BackendArtifact) -> str:
    return digest({
        "sir_hash": artifact.sir_hash,
        "backend_registry_digest": artifact.backend_registry_digest,
        "backend_ids": list(artifact.backend_match.selected_backend_ids),
        "execution_plan_digest": artifact.execution_plan_digest,
        "preservation_certificate_hash": artifact.preservation_certificate.certificate_hash,
    })


def _protocol_context(sir: SIRModuleV2, context: Mapping[str, Any],
                      backend_artifact: SIRV2BackendArtifact,
                      receipt: PSTrustReceipt, verifier: PSTrustVerifier) -> dict[str, Any]:
    result = dict(context)
    result["p_id_certificate_ref"] = receipt.certificate_ref
    result["p_id_certificate_digest"] = receipt.certificate_digest
    result["p_id_trust_receipt"] = receipt
    result["p_id_trust_verifier"] = verifier
    result["evidence_snapshot_digest"] = sir.evidence_snapshot_digest
    result["external_rule_refs"] = derive_sir_v2_external_rule_refs(sir)
    capability = dict(result.get("capability_request", {}))
    backend_binding = {
        "backend_profile_ids": list(backend_artifact.backend_match.selected_backend_ids),
        "backend_registry_digest": backend_artifact.backend_registry_digest,
        "backend_artifact_hash": _backend_artifact_hash(backend_artifact),
    }
    for key, value in backend_binding.items():
        if key in capability and capability[key] != value:
            raise ValueError("SIR_V2_PROTOCOL_BACKEND_CAPABILITY_BINDING_MISMATCH")
        capability[key] = value
    result["capability_request"] = capability
    return result


def _bind_sir_v2_output_contract(
    sir: SIRModuleV2, output_contract: Mapping[str, Any],
) -> dict[str, Any]:
    if not isinstance(output_contract, Mapping):
        raise ValueError("SIR_V2_PROTOCOL_OUTPUT_CONTRACT_INVALID")
    contracts = tuple(sorted(sir.readback_contracts, key=lambda item: item.contract_id))
    typed_nodes = tuple(
        node for node in sir.think_graph.nodes
        if getattr(node, "postcondition_contract_required", False)
    )
    contract_rows = []
    for contract in contracts:
        row = asdict(contract)
        specs = [
            asdict(witness)
            for node in typed_nodes
            if node.readback_contract.contract_ref == contract.contract_id
            for witness in node.postcondition_witnesses
        ]
        row["postcondition_specs"] = sorted(
            specs,
            key=lambda item: (
                item["condition_ref"], item["output_structure_ref"],
                tuple(item["attribute_path"]),
            ),
        )
        contract_rows.append(row)
    binding = {
        "sir_readback_contract_refs": [item.contract_id for item in contracts],
        "sir_readback_contracts": contract_rows,
        "sir_readback_contracts_digest": digest(contract_rows),
        "sir_readback_target_structure_ref": sir.target_structure_ref,
        "sir_readback_target_structure_version": sir.target_structure_version,
        "sir_readback_identity_contract_ref": sir.identity_contract_ref,
        "sir_readback_scope_id": sir.scope_id,
        "sir_readback_semantic_version": sir.semantic_version,
        "sir_postcondition_constraint_refs": list(sir.postcondition_constraint_refs),
    }
    result = dict(output_contract)
    if typed_nodes:
        binding.update({
            "typed_readback_contract_refs": sorted(
                node.readback_contract.contract_ref for node in typed_nodes
            ),
            "typed_postcondition_witness_digests": sorted(
                witness.witness_digest
                for node in typed_nodes for witness in node.postcondition_witnesses
            ),
            "result_contract_refs": sorted(
                node.target_contract.result_contract_ref for node in typed_nodes
            ),
        })
    for key, value in binding.items():
        if key in result and result[key] != value:
            raise ValueError("SIR_V2_PROTOCOL_OUTPUT_CONTRACT_CONFLICT:" + key)
        result[key] = value
    return result


def _compile_protocol_request_from_sir_v2(
    sir: SIRModuleV2,
    context: Mapping[str, Any],
    receipt: PSTrustReceipt,
    verifier: PSTrustVerifier,
) -> RuleProtocolRequest:
    required = {
        "protocol_id", "protocol_version", "request_id", "task_id", "rule_scope_context",
        "p_id_certificate_ref", "p_id_certificate_digest", "operation_type", "task_goal",
        "evidence_policy", "permission_policy", "risk_policy", "retry_policy", "conflict_policy",
        "fallback_policy", "output_contract", "audit_policy", "actor_context", "capability_request",
        "nonce", "issued_at", "expires_at", "idempotency_key", "rule_resolver",
        "p_id_trust_receipt", "p_id_trust_verifier", "evidence_snapshot_digest",
    }
    if not isinstance(context, Mapping):
        raise ValueError("RULE_PROTOCOL_CONTEXT_MUST_BE_OBJECT")
    missing = required - set(context)
    if missing:
        raise ValueError("RULE_PROTOCOL_CONTEXT_MISSING:" + ",".join(sorted(missing)))
    try:
        _validate_protocol_context(context)
    except ValueError:
        raise
    except (TypeError, KeyError, AttributeError, IndexError, OverflowError, RecursionError):
        raise ValueError("RULE_PROTOCOL_CONTEXT_MALFORMED") from None
    now = context.get("now") or datetime.now(timezone.utc)
    if not isinstance(now, datetime) or now.tzinfo is None:
        raise ValueError("RULE_PROTOCOL_RULE_RESOLUTION_TIME_INVALID")
    if (context["p_id_trust_receipt"] != receipt
        or context["p_id_trust_verifier"] is not verifier
        or context["p_id_certificate_ref"] != receipt.certificate_ref
        or context["p_id_certificate_digest"] != receipt.certificate_digest
        or context["evidence_snapshot_digest"] != sir.evidence_snapshot_digest):
        raise ValueError("RULE_PROTOCOL_P_ID_TRUST_CONTEXT_INVALID")
    if not verifier.verify(receipt,
        target_structure_ref=sir.target_structure_ref,
        identity_contract_ref=sir.identity_contract_ref,
        scope_id=sir.scope_id, semantic_version=receipt.semantic_version,
        evidence_snapshot_ref=receipt.evidence_snapshot_ref,
        evidence_snapshot_digest=receipt.evidence_snapshot_digest, now=now):
        raise ValueError("RULE_PROTOCOL_P_ID_TRUST_RECEIPT_INVALID")
    try:
        resolution = context["rule_resolver"].resolve(context["rule_scope_context"], now=now)
    except Exception:
        raise ValueError("RULE_PROTOCOL_RULE_RESOLUTION_FAILED") from None
    if (getattr(resolution, "status", None) is not RuleResolutionStatus.ACCEPTED
        or getattr(resolution, "snapshot", None) is None):
        raise ValueError("RULE_PROTOCOL_RULE_RESOLUTION_NOT_ACCEPTED")
    snapshot = resolution.snapshot
    selected_rule_refs = tuple(resolution.selected_rule_ids)
    if not selected_rule_refs or snapshot.selected_rule_ids != selected_rule_refs:
        raise ValueError("RULE_PROTOCOL_RULE_SNAPSHOT_SELECTED_SET_MISMATCH")
    if snapshot.scope_context != tuple(sorted((str(k), str(v)) for k, v in context["rule_scope_context"].items())):
        raise ValueError("RULE_PROTOCOL_RULE_SNAPSHOT_SCOPE_MISMATCH")
    if not validate_rule_snapshot(snapshot):
        raise ValueError("RULE_PROTOCOL_RULE_SNAPSHOT_DIGEST_INVALID")
    rule_snapshot_hash = snapshot.snapshot_digest
    if context.get("rule_snapshot_hash") and context["rule_snapshot_hash"] != rule_snapshot_hash:
        raise ValueError("RULE_PROTOCOL_RULE_SNAPSHOT_HASH_MISMATCH")
    if "rule_refs" in context and tuple(sorted(context["rule_refs"])) != tuple(sorted(selected_rule_refs)):
        raise ValueError("RULE_PROTOCOL_RULE_REFS_MISMATCH")
    targets = [x for x in sir.structures
        if x.ref.structure_id == sir.target_structure_ref and x.ref.version == sir.target_structure_version]
    if len(targets) != 1:
        raise ValueError("SIR_V2_PROTOCOL_TARGET_STRUCTURE_NOT_UNIQUE")
    ordered = validate_think_graph(sir.think_graph)
    all_constraints = tuple(c.constraint_id for c in sir.constraints)
    core = tuple(c.constraint_id for c in sir.constraints if c.kind is ConstraintKind.P_ID)
    task = tuple(c.constraint_id for c in sir.constraints if c.kind is ConstraintKind.P_TASK)
    execution = tuple(c.constraint_id for c in sir.constraints if c.kind is ConstraintKind.P_EXEC)
    if not core:
        raise ValueError("RULE_PROTOCOL_P_ID_CONSTRAINTS_REQUIRED")
    if not task:
        raise ValueError("RULE_PROTOCOL_P_TASK_CONSTRAINTS_REQUIRED")
    if not execution:
        raise ValueError("RULE_PROTOCOL_P_EXEC_CONSTRAINTS_REQUIRED")
    operation_refs = {node.operation.operation_id for node in sir.think_graph.nodes}
    if any(
        constraint.owner_ref != sir.target_structure_ref
        for constraint in sir.constraints
        if constraint.kind is ConstraintKind.P_ID
    ):
        raise ValueError("RULE_PROTOCOL_P_ID_TARGET_BINDING_INVALID")
    if any(
        constraint.owner_ref not in operation_refs
        for constraint in sir.constraints
        if constraint.kind is ConstraintKind.P_EXEC
    ):
        raise ValueError("RULE_PROTOCOL_P_EXEC_OPERATION_BINDING_INVALID")
    identities = tuple(sorted({n.identity_policy.value for n in sir.think_graph.nodes}))
    pre = tuple(sorted({x for n in sir.think_graph.nodes for x in n.operation.precondition_ids}))
    post = tuple(sorted({x for n in sir.think_graph.nodes for x in n.operation.postcondition_ids}))
    bound_output_contract = _bind_sir_v2_output_contract(sir, context["output_contract"])
    request = RuleProtocolRequest(
        context["protocol_id"], context["protocol_version"], context["request_id"], context["task_id"],
        selected_rule_refs, rule_snapshot_hash, sir.target_structure_ref, sir.target_structure_version,
        sir.identity_contract_ref, receipt.certificate_ref, receipt.certificate_digest,
        receipt.receipt_id, digest(asdict(receipt)), sir.sir_id, sir_v2_hash(sir),
        context["operation_type"], context["task_goal"], sir.scope_id, sir.semantic_version, execution,
        sir.target_structure_ref, (targets[0].ref.structure_type,), core, task,
        all_constraints, identities, pre, post, context["evidence_policy"],
        sir.evidence_snapshot_ref, ordered, context["permission_policy"], context["risk_policy"],
        context["retry_policy"], context["conflict_policy"], context["fallback_policy"],
        bound_output_contract, context["audit_policy"], context["actor_context"],
        context["capability_request"], context["nonce"], context["issued_at"],
        context["expires_at"], context["idempotency_key"],
        derive_sir_v2_external_rule_refs(sir),
    )
    request_issues = validate_rule_protocol_request(request)
    if request_issues:
        raise ValueError("RULE_PROTOCOL_REQUEST_INVALID:" + ",".join(request_issues))
    return request


def validate_protocol_sir_v2_alignment(
    sir: SIRModuleV2,
    protocol: RuleProtocolRequest,
    receipt: PSTrustReceipt,
    backend_artifact: SIRV2BackendArtifact,
) -> tuple[str, ...]:
    issues = list(validate_rule_protocol_request(protocol))
    if protocol.external_rule_refs != derive_sir_v2_external_rule_refs(sir):
        issues.append("PROTOCOL_SIR_V2_EXTERNAL_RULE_REFERENCES_MISMATCH")
    if protocol.sir_ref != sir.sir_id or protocol.sir_hash != sir_v2_hash(sir):
        issues.append("PROTOCOL_SIR_V2_HASH_MISMATCH")
    if protocol.semantic_scope != sir.scope_id:
        issues.append("PROTOCOL_SIR_V2_SCOPE_MISMATCH")
    if protocol.semantic_version != sir.semantic_version:
        issues.append("PROTOCOL_SIR_V2_SEMANTIC_VERSION_MISMATCH")
    if (protocol.target_structure_ref != sir.target_structure_ref
        or protocol.structure_version != sir.target_structure_version
        or protocol.required_structure != sir.target_structure_ref):
        issues.append("PROTOCOL_SIR_V2_TARGET_MISMATCH")
    if protocol.identity_contract_ref != sir.identity_contract_ref:
        issues.append("PROTOCOL_SIR_V2_IDENTITY_CONTRACT_MISMATCH")
    if protocol.evidence_snapshot_ref != sir.evidence_snapshot_ref:
        issues.append("PROTOCOL_SIR_V2_EVIDENCE_REFERENCE_MISMATCH")
    try:
        expected_output_contract = _bind_sir_v2_output_contract(sir, protocol.output_contract)
        if expected_output_contract != dict(protocol.output_contract):
            issues.append("PROTOCOL_SIR_V2_OUTPUT_CONTRACT_MISMATCH")
    except (TypeError, ValueError, AttributeError):
        issues.append("PROTOCOL_SIR_V2_OUTPUT_CONTRACT_INVALID")
    if set(protocol.execution_scope) != {x.constraint_id for x in sir.constraints if x.kind is ConstraintKind.P_EXEC}:
        issues.append("PROTOCOL_SIR_V2_EXECUTION_SCOPE_MISMATCH")
    if set(protocol.core_constraints) != {x.constraint_id for x in sir.constraints if x.kind is ConstraintKind.P_ID}:
        issues.append("PROTOCOL_SIR_V2_CORE_CONSTRAINT_MISMATCH")
    if set(protocol.task_constraints) != {x.constraint_id for x in sir.constraints if x.kind is ConstraintKind.P_TASK}:
        issues.append("PROTOCOL_SIR_V2_TASK_CONSTRAINT_MISMATCH")
    identity_constraints = tuple(
        item for item in sir.constraints if item.kind is ConstraintKind.P_ID
    )
    task_constraints = tuple(
        item for item in sir.constraints if item.kind is ConstraintKind.P_TASK
    )
    execution_constraints = tuple(
        item for item in sir.constraints if item.kind is ConstraintKind.P_EXEC
    )
    if not identity_constraints:
        issues.append("PROTOCOL_SIR_V2_P_ID_CONSTRAINTS_REQUIRED")
    if not task_constraints:
        issues.append("PROTOCOL_SIR_V2_P_TASK_CONSTRAINTS_REQUIRED")
    if not execution_constraints:
        issues.append("PROTOCOL_SIR_V2_P_EXEC_CONSTRAINTS_REQUIRED")
    if any(item.owner_ref != sir.target_structure_ref for item in identity_constraints):
        issues.append("PROTOCOL_SIR_V2_P_ID_TARGET_BINDING_MISMATCH")
    operation_refs = {node.operation.operation_id for node in sir.think_graph.nodes}
    if any(item.owner_ref not in operation_refs for item in execution_constraints):
        issues.append("PROTOCOL_SIR_V2_P_EXEC_OPERATION_BINDING_MISMATCH")
    if set(protocol.formal_constraints) != {x.constraint_id for x in sir.constraints}:
        issues.append("PROTOCOL_SIR_V2_FORMAL_CONSTRAINT_MISMATCH")
    if set(protocol.identity_policies) != {x.identity_policy.value for x in sir.think_graph.nodes}:
        issues.append("PROTOCOL_SIR_V2_IDENTITY_POLICY_MISMATCH")
    if set(protocol.preconditions) != {x for n in sir.think_graph.nodes for x in n.operation.precondition_ids}:
        issues.append("PROTOCOL_SIR_V2_PRECONDITION_MISMATCH")
    if set(protocol.postconditions) != {x for n in sir.think_graph.nodes for x in n.operation.postcondition_ids}:
        issues.append("PROTOCOL_SIR_V2_POSTCONDITION_MISMATCH")
    if protocol.process_steps != validate_think_graph(sir.think_graph):
        issues.append("PROTOCOL_SIR_V2_PROCESS_STEPS_MISMATCH")
    if protocol.external_rule_refs != derive_sir_v2_external_rule_refs(sir):
        issues.append("PROTOCOL_SIR_V2_EXTERNAL_RULE_REFERENCE_MISMATCH")
    targets = [x for x in sir.structures if x.ref.structure_id == sir.target_structure_ref
        and x.ref.version == sir.target_structure_version]
    if len(targets) != 1 or protocol.required_schema != (targets[0].ref.structure_type,):
        issues.append("PROTOCOL_SIR_V2_REQUIRED_SCHEMA_MISMATCH")
    if protocol.p_id_certificate_ref != receipt.certificate_ref:
        issues.append("PROTOCOL_SIR_V2_P_ID_CERTIFICATE_REFERENCE_MISMATCH")
    if protocol.p_id_certificate_digest != receipt.certificate_digest:
        issues.append("PROTOCOL_SIR_V2_P_ID_CERTIFICATE_DIGEST_MISMATCH")
    if protocol.p_id_trust_receipt_ref != receipt.receipt_id:
        issues.append("PROTOCOL_SIR_V2_P_ID_TRUST_RECEIPT_REFERENCE_MISMATCH")
    if protocol.p_id_trust_receipt_digest != digest(asdict(receipt)):
        issues.append("PROTOCOL_SIR_V2_P_ID_TRUST_RECEIPT_DIGEST_MISMATCH")
    backend_hash = _backend_artifact_hash(backend_artifact)
    capability = protocol.capability_request
    if (capability.get("backend_profile_ids") != list(backend_artifact.backend_match.selected_backend_ids)
        or capability.get("backend_registry_digest") != backend_artifact.backend_registry_digest
        or capability.get("backend_artifact_hash") != backend_hash):
        issues.append("PROTOCOL_SIR_V2_BACKEND_BINDING_MISMATCH")
    return tuple(sorted(set(issues)))


def _projection(sir: SIRModuleV2, protocol: RuleProtocolRequest,
                backend_artifact: SIRV2BackendArtifact,
                receipt: PSTrustReceipt) -> SIRV2ProtocolProjection:
    source_hash = sir_v2_hash(sir)
    omitted = tuple(sorted(set(asdict(sir)) - set(BOUND_SOURCE_FIELDS)))
    backend_hash = _backend_artifact_hash(backend_artifact)
    trust_digest = digest(asdict(receipt))
    basis = digest({
        "sir_v2_hash": source_hash,
        "protocol_hash": protocol_hash(protocol),
        "bound_source_fields": list(BOUND_SOURCE_FIELDS),
    })
    external_refs = derive_sir_v2_external_rule_refs(sir)
    body = {
        "projection_version": PROJECTION_VERSION,
        "source_sir_v2_hash": source_hash,
        "protocol_basis_digest": basis,
        "bound_source_fields": list(BOUND_SOURCE_FIELDS),
        "omitted_v2_fields": list(omitted),
        "backend_artifact_hash": backend_hash,
        "p_id_trust_receipt_digest": trust_digest,
        "external_rule_refs": [asdict(x) for x in external_refs],
    }
    return SIRV2ProtocolProjection(PROJECTION_VERSION, source_hash, basis,
        BOUND_SOURCE_FIELDS, omitted, backend_hash, trust_digest, external_refs, digest(body))


def verify_sir_v2_protocol_artifact(
    sir: SIRModuleV2,
    artifact: SIRV2ProtocolArtifact,
    *,
    validation_context: Mapping[str, Any],
    protocol_context: Mapping[str, Any],
    backend_registry: Any,
    p_id_trust_verifier: PSTrustVerifier,
) -> SIRV2ProtocolVerification:
    if not isinstance(sir, SIRModuleV2) or not isinstance(artifact, SIRV2ProtocolArtifact):
        return SIRV2ProtocolVerification(False, ("SIR_V2_PROTOCOL_VERIFICATION_INPUT_INVALID",), "", "", "")
    issues = []
    try:
        validation = validate_sir_v2(sir, context=validation_context)
        if not validation.valid or not validation.admissible:
            issues.append("SIR_V2_NOT_VALID_AND_ADMISSIBLE")
        backend_check = verify_sir_v2_backend_artifact(sir, artifact.backend_artifact,
            validation_context, backend_registry)
        if not backend_check.valid:
            issues.extend(backend_check.issues)
        receipt = artifact.p_id_trust_receipt
        now = protocol_context.get("now") or validation_context.get("now")
        if not p_id_trust_verifier.verify(receipt,
            target_structure_ref=sir.target_structure_ref,
            identity_contract_ref=sir.identity_contract_ref,
            scope_id=sir.scope_id, semantic_version=receipt.semantic_version,
            evidence_snapshot_ref=receipt.evidence_snapshot_ref,
            evidence_snapshot_digest=receipt.evidence_snapshot_digest, now=now):
            issues.append("SIR_V2_PROTOCOL_P_ID_TRUST_RECEIPT_INVALID")
            return SIRV2ProtocolVerification(False, tuple(sorted(set(issues))),
                sir_v2_hash(sir), protocol_hash(artifact.protocol), artifact.projection.projection_digest)
        context = _protocol_context(sir, protocol_context, artifact.backend_artifact,
            receipt, p_id_trust_verifier)
        expected = _compile_protocol_request_from_sir_v2(sir, context, receipt, p_id_trust_verifier)
        if expected != artifact.protocol:
            issues.append("SIR_V2_PROTOCOL_REQUEST_DRIFT")
        if protocol_hash(artifact.protocol) != artifact.protocol_hash:
            issues.append("SIR_V2_PROTOCOL_HASH_INVALID")
        issues.extend(validate_protocol_sir_v2_alignment(sir, artifact.protocol,
            receipt, artifact.backend_artifact))
        issues.extend(validate_protocol_p_id_trust_binding(sir, artifact.protocol,
            receipt, p_id_trust_verifier, evidence_snapshot_digest=sir.evidence_snapshot_digest, now=now))
        expected_projection = _projection(sir, artifact.protocol, artifact.backend_artifact, receipt)
        if expected_projection != artifact.projection:
            issues.append("SIR_V2_PROTOCOL_BINDING_RECEIPT_INVALID")
        return SIRV2ProtocolVerification(not issues, tuple(sorted(set(issues))),
            sir_v2_hash(sir), protocol_hash(artifact.protocol), artifact.projection.projection_digest)
    except (TypeError, ValueError, KeyError, AttributeError, IndexError, OverflowError):
        return SIRV2ProtocolVerification(False, ("SIR_V2_PROTOCOL_VERIFICATION_ERROR",),
            sir_v2_hash(sir), "", "")


def compile_sir_v2_to_protocol(
    sir: SIRModuleV2,
    *,
    validation_context: Mapping[str, Any],
    protocol_context: Mapping[str, Any],
    backend_artifact: SIRV2BackendArtifact,
    backend_registry: Any,
    p_id_trust_verifier: PSTrustVerifier,
) -> SIRV2ProtocolArtifact:
    validation = validate_sir_v2(sir, context=validation_context)
    if not validation.valid or not validation.admissible:
        raise ValueError("SIR_V2_NOT_VALID_AND_ADMISSIBLE")
    backend_check = verify_sir_v2_backend_artifact(sir, backend_artifact,
        validation_context, backend_registry)
    if not backend_check.valid:
        raise ValueError("SIR_V2_BACKEND_ARTIFACT_INVALID:" + ",".join(backend_check.issues))
    receipt = protocol_context.get("p_id_trust_receipt")
    if not isinstance(receipt, PSTrustReceipt):
        raise ValueError("SIR_V2_P_ID_TRUST_RECEIPT_REQUIRED")
    context = _protocol_context(sir, protocol_context, backend_artifact, receipt, p_id_trust_verifier)
    protocol = _compile_protocol_request_from_sir_v2(sir, context, receipt, p_id_trust_verifier)
    alignment = validate_protocol_sir_v2_alignment(sir, protocol, receipt, backend_artifact)
    if alignment:
        raise ValueError("SIR_V2_PROTOCOL_ALIGNMENT_FAILED:" + ",".join(alignment))
    projection = _projection(sir, protocol, backend_artifact, receipt)
    artifact = SIRV2ProtocolArtifact(sir_v2_hash(sir), protocol, protocol_hash(protocol),
        projection, backend_artifact, receipt)
    verification = verify_sir_v2_protocol_artifact(sir, artifact,
        validation_context=validation_context, protocol_context=protocol_context,
        backend_registry=backend_registry, p_id_trust_verifier=p_id_trust_verifier)
    if not verification.valid:
        raise ValueError("SIR_V2_PROTOCOL_ARTIFACT_VERIFICATION_FAILED:" + ",".join(verification.issues))
    return artifact
