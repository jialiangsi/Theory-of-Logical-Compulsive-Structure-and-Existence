"""Integrated bounded Alpha: real OpenDomain P_id proof -> SIR/0.2 -> RuleProtocol -> signed semantic readback.

All provider, rule, backend, plan and receipt adapters in this executable example
are deterministic local test adapters. The execution provider does not perform
external side effects and this example is not a production deployment profile.
"""
from __future__ import annotations

from dataclasses import fields, is_dataclass, replace
from datetime import date, datetime, timedelta
import json
import shutil
from enum import Enum
from pathlib import Path
from collections.abc import Mapping
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen.dsl import DSL_VERSION, SEMANTIC_VERSION as DSL_SEMANTIC_VERSION
from lcse_nextgen.dsl_to_sir_v2 import (
    DSLConstraintBinding, SIRV2AssemblyContext, assemble_sir_v2,
    compile_dsl_constraint,
)
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceGraph, EvidenceRecord, EvidenceVerification,
)
from lcse_nextgen.model import (
    CheckStatus, FourValue, IdentityChangePolicy, Nmind, ThinkGraph,
)
from lcse_nextgen.sir import (
    ConstraintKind, SIRBackendRequirement, SIRReadbackContract, protocol_hash,
)
from lcse_nextgen.sir_v2 import (
    AbstractionLayer, ComputationPrecision, SIRAnchor, StructuralPrecision,
    sir_v2_payload,
)
from lcse_nextgen.sir_v2_backend import compile_sir_v2_to_backend
from lcse_nextgen.sir_v2_protocol import (
    compile_sir_v2_to_protocol, verify_sir_v2_protocol_artifact,
)
from lcse_nextgen.compiler import BackendCapabilityProfile
from lcse_nextgen.backend_registry import (
    BackendProfileRecord, BackendRegistry, HMACBackendAuthorityVerifier,
)
from lcse_nextgen.plan_context_registry import (
    HMACPlanContextAuthorityVerifier, PlanContextDefinitionRecord, PlanContextRegistry,
)
from lcse_nextgen.planning_contracts import ResourceBudgetSnapshot, TerminationSnapshot
from lcse_nextgen.ps_trust import HMACPSTrustVerifier
from lcse_nextgen.rules import (
    HMACRuleAuthorityVerifier, RuleConflictPolicy, RuleLevel, RuleRecord,
    RuleRegistry, RuleStatus,
)
from lcse_nextgen.protocol_coordinator import (
    ProtocolExecutionCoordinator, ProtocolValidationDecision,
)
from lcse_nextgen.protocol import ProtocolState
from lcse_nextgen.protocol_store import SQLiteProtocolStore
from lcse_nextgen.ed25519_protocol_receipts import (
    Ed25519AuthorizationVerifier, Ed25519CompensationVerifier,
    Ed25519ExecutionVerifier, Ed25519ProtocolReceiptSigner,
    Ed25519ReadbackVerifier,
)
from lcse_nextgen.readback_evidence import EvidenceStoreReadbackResolver

try:
    from .deployment_identity_open_domain_demo import run_demo
except ImportError:  # direct script execution
    from deployment_identity_open_domain_demo import run_demo


SCHEMA_REF = "schema:alpha-demo:deployment/1"
SCHEMA = {
    "schema_ref": SCHEMA_REF,
    "fields": {
        "identity_state": "String",
        "services.auth.host": "String",
    },
    "types": [],
    "relations": {},
    "sets": {},
}
EXECUTION_PROVIDER_REF = "provider:alpha-demo:simulated-execution"
PROTOCOL_VERIFIER_ID = "ed25519:alpha-demo:protocol-receipts:v1"


def _jsonable(value: Any) -> Any:
    """Convert typed Alpha artifacts to canonical JSON-compatible values."""
    if is_dataclass(value) and not isinstance(value, type):
        return {item.name: _jsonable(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, bytes):
        return value.hex()
    if value is None or type(value) in {str, int, float, bool}:
        return value
    raise TypeError("ALPHA_BUNDLE_VALUE_NOT_JSONABLE:" + type(value).__name__)


def _build_alpha_run_bundle(
    context: Mapping[str, Any],
    compiled: Mapping[str, Any],
    protocol_result: Mapping[str, Any],
    readback_snapshot: Any,
    observed_state_hash: str,
    *,
    scenario: str,
) -> dict[str, Any]:
    sir = compiled["sir"]
    request = compiled["protocol_request"]
    record = protocol_result["record"]
    certificate = context["compositional_certificate"]
    stored_identity = context["stored_identity"]
    return {
        "bundle_version": "LCSE-NGM-ALPHA-RUN-BUNDLE/1.0",
        "scenario": scenario,
        "provider_mode": protocol_result["provider_mode"],
        "external_side_effects": protocol_result["external_side_effects"],
        "p_id": {
            "identity_binding": _jsonable(context["binding"]),
            "identity_record": _jsonable(stored_identity),
            "identity_certificate_payload": _jsonable(stored_identity.certificate_payload),
            "compositional_proof_certificate": _jsonable(certificate.to_payload()),
            "compositional_certificate_digest": context["binding"].compositional_certificate_digest,
        },
        "replay_inputs": {
            "local_scope_snapshot": _jsonable(context["scope"]),
            "identity_evidence_snapshot": _jsonable(context["identity_source_snapshot"]),
            "identity_evidence_store_integrity": bool(context["evidence_store"].verify_integrity()),
            "accepted_candidate": _jsonable(context["candidate"]),
        },
        "sir": {
            "module": _jsonable(sir_v2_payload(sir)),
            "sir_hash": compiled["sir_hash"],
            "validation": _jsonable(compiled["sir_validation"]),
        },
        "backend": {
            "artifact": _jsonable(compiled["backend_artifact"]),
        },
        "rule_protocol": {
            "request": _jsonable(request),
            "request_hash": protocol_hash(request),
            "p_id_trust_receipt": _jsonable(compiled["trust_receipt"]),
            "artifact_projection": _jsonable(compiled["protocol_artifact"].projection),
        },
        "readback": {
            "evidence_snapshot": _jsonable(readback_snapshot) if readback_snapshot is not None else None,
            "evidence_snapshot_digest": protocol_result["observation_snapshot_digest"],
            "observed_state_hash": observed_state_hash,
            "outcome": scenario if scenario in {"MATCH", "MISMATCH"} else (
                "NOT_ATTEMPTED" if scenario == "TIMEOUT_UNRESOLVED" else "UNVERIFIED"
            ),
        },
        "protocol_lifecycle": {
            "record": _jsonable(record),
            "transition_events": _jsonable(protocol_result["events"]),
            "audit_chain_valid": protocol_result["audit_chain_valid"],
        },
    }


def _program(expression: dict[str, Any]) -> dict[str, Any]:
    return {
        "dsl_version": DSL_VERSION,
        "semantic_version": DSL_SEMANTIC_VERSION,
        "schema_ref": SCHEMA_REF,
        "expr": expression,
    }


def _binding(
    constraint_id: str, kind: ConstraintKind, rule_ref: str,
    scope_id: str, evidence_refs: tuple[str, ...], *,
    owner_ref: str | None = None,
) -> DSLConstraintBinding:
    source_ref = "source:" + constraint_id
    return DSLConstraintBinding(
        constraint_id, kind, owner_ref or ("owner:" + constraint_id), rule_ref,
        scope_id, DSL_SEMANTIC_VERSION, evidence_refs,
        "expression:" + constraint_id, SCHEMA_REF, source_ref, 1, 1,
        digest({"source_ref": source_ref, "schema_ref": SCHEMA_REF}),
    )


def _eq(field: str, value: str) -> dict[str, Any]:
    return {"op": "EQ", "args": [{"field": field}, {"const": value, "type": "String"}]}


def _build_fragments(
    scope_id: str, evidence_refs: tuple[str, ...], *,
    target_structure_ref: str, task_goal_ref: str, operation_ref: str,
):
    return (
        compile_dsl_constraint(
            _program(_eq("identity_state", "LOCKED")), SCHEMA,
            _binding(
                "constraint:alpha:p-id", ConstraintKind.P_ID, "rule:L0",
                scope_id, evidence_refs, owner_ref=target_structure_ref,
            ),
        ),
        compile_dsl_constraint(
            _program(_eq("services.auth.host", "host-c")), SCHEMA,
            _binding(
                "constraint:alpha:p-task", ConstraintKind.P_TASK, "rule:L1",
                scope_id, evidence_refs, owner_ref=task_goal_ref,
            ),
        ),
        compile_dsl_constraint(
            _program(_eq("services.auth.host", "host-c")), SCHEMA,
            _binding(
                "constraint:alpha:p-exec", ConstraintKind.P_EXEC, "rule:L2",
                scope_id, evidence_refs, owner_ref=operation_ref,
            ),
        ),
        compile_dsl_constraint(
            _program(_eq("services.auth.host", "host-c")), SCHEMA,
            _binding("postcondition:service-placement-valid", ConstraintKind.POSTCONDITION,
                     "rule:L2", scope_id, evidence_refs),
        ),
        compile_dsl_constraint(
            _program(_eq("identity_state", "LOCKED")), SCHEMA,
            _binding("postcondition:deployment-identity-preserved", ConstraintKind.POSTCONDITION,
                     "rule:L2", scope_id, evidence_refs),
        ),
    )


class _PassRefinement:
    def proves_tightening(self, lower, higher, *, now):
        return CheckStatus.PASS


class _PassConflict:
    def compatible(self, left, right, *, now):
        return CheckStatus.PASS


def _build_rule_registry(now, tenant_ref: str) -> RuleRegistry:
    verifier = HMACRuleAuthorityVerifier(
        b"alpha-demo-rule-authority-key-at-least-32-bytes!!",
        "alpha-demo:rule-authority:v1",
    )
    registry = RuleRegistry(
        authority_verifier=verifier,
        refinement_checker=_PassRefinement(),
        conflict_checker=_PassConflict(),
    )
    for level in (RuleLevel.L0, RuleLevel.L1, RuleLevel.L2):
        rule_ref = "rule:" + level.value
        record = RuleRecord(
            rule_ref, level, "Alpha demo " + level.value, {"tenant": tenant_ref},
            "issuer:" + level.value, "role:" + level.value, "approval:" + level.value,
            "source:" + level.value, digest({"rule": rule_ref}), "1.0.0",
            (now - timedelta(minutes=3)).isoformat(), "",
            RuleConflictPolicy.DENY, (), ("source-attestation:alpha-demo",),
            RuleStatus.ACTIVE, "formal:" + level.value,
            digest({"formal_expression": level.value}), DSL_SEMANTIC_VERSION,
            (now - timedelta(minutes=4)).isoformat(),
        )
        receipt = verifier.sign(
            record, action="PUBLISH",
            issued_at=(now - timedelta(minutes=2)).isoformat(),
            expires_at=(now + timedelta(days=1)).isoformat(),
        )
        registry.register(record, receipt, now=now)
    return registry


def _build_plan_context(now, scope_id: str, operation, budget_ref: str, termination_ref: str):
    verifier = HMACPlanContextAuthorityVerifier(
        b"alpha-demo-plan-context-authority-key-32-bytes!!",
        "alpha-demo:plan-context:v1",
    )
    budget = ResourceBudgetSnapshot(budget_ref, scope_id, 20, 4, 20, 60000, 10, "1.0")
    termination = TerminationSnapshot(
        termination_ref, scope_id, 20, "proof:termination:alpha-demo", "1.0",
    )
    record = PlanContextDefinitionRecord(
        budget, termination, (), ((operation.resource_cost_ref, 1),),
        "issuer:alpha-plan", "role:planner", "approval:alpha-plan", "source:alpha-plan",
        digest({"operation": operation.operation_id, "budget": budget_ref}),
        (now - timedelta(minutes=2)).isoformat(),
        (now - timedelta(minutes=1)).isoformat(),
        (now + timedelta(hours=1)).isoformat(),
    )
    registry = PlanContextRegistry(verifier)
    receipt = verifier.sign(
        record, issued_at=(now - timedelta(minutes=1)).isoformat(),
        expires_at=(now + timedelta(hours=1)).isoformat(),
    )
    registry.register(record, receipt, now=now)
    return registry, budget


def _build_backend_registry(now, scope_id: str, operation, budget_ref: str):
    profile = BackendCapabilityProfile(
        "backend:alpha-demo:python", "python", "1.0.0", scope_id,
        ("cap:structural",), (operation.operation_id,), ("Deployment",), (budget_ref,),
        (operation.footprint.side_effect_class,), True, True,
    )
    verifier = HMACBackendAuthorityVerifier(
        b"alpha-demo-backend-authority-key-at-least-32-bytes!!",
        "alpha-demo:backend-authority:v1",
    )
    record = BackendProfileRecord(
        profile, "issuer:backend", "role:backend-authority", "approval:backend",
        "source:backend-profile", digest({"profile": profile.backend_id}),
        (now - timedelta(minutes=2)).isoformat(),
        (now - timedelta(minutes=1)).isoformat(),
        (now + timedelta(hours=1)).isoformat(),
    )
    registry = BackendRegistry(verifier)
    receipt = verifier.sign(
        record, issued_at=(now - timedelta(minutes=1)).isoformat(),
        expires_at=(now + timedelta(hours=1)).isoformat(),
    )
    registry.register(record, receipt, now=now)
    return registry


def _build_sir_and_protocol(context):
    now = context["now"]
    scope_id = context["scope_id"]
    tenant_ref = context["tenant_ref"]
    operation = context["operation"]
    binding = context["binding"]
    input_structure = context["input_structure"]
    output = context["accepted_output"]
    target_contract = context["target_contract"]
    base_constraints = context["base_constraints"]
    meta_context = context["meta_context"]
    evidence_store = context["evidence_store"]
    identity_snapshot = context["identity_source_snapshot"]

    evidence_graph = EvidenceGraph(
        identity_snapshot.claims, identity_snapshot.records,
        verification_receipts=identity_snapshot.verification_receipts,
        revocation_receipts=identity_snapshot.revocation_receipts,
        verifier=evidence_store.verifier,
        revocation_verifier=getattr(evidence_store, "revocation_verifier", None),
        source_snapshot_digest=identity_snapshot.snapshot_digest,
        source_tenant_ref=identity_snapshot.tenant_ref,
    )
    anchor_evidence_refs = tuple(sorted(record.evidence_id for record in identity_snapshot.records))
    proof_evidence_refs = tuple(sorted(set(output.evidence_refs)))
    if not anchor_evidence_refs or not proof_evidence_refs:
        raise RuntimeError("ALPHA_P_ID_EVIDENCE_OR_PROOF_BINDING_EMPTY")

    budget_ref = "budget:alpha-demo:deployment"
    termination_ref = "termination:alpha-demo:deployment"
    plan_registry, _ = _build_plan_context(
        now, scope_id, operation, budget_ref, termination_ref,
    )
    locks = {
        "intent": "LOCKED", "required_conditions": "LOCKED",
        "method_path": "LOCKED", "result_contract": "LOCKED",
    }
    locked_target_contract = replace(target_contract, lock_statuses=locks)
    node = Nmind(
        "nmind:alpha-demo:deployment", (input_structure,), operation, (output,),
        locked_target_contract, base_constraints, (), meta_context,
        CheckStatus.PASS, CheckStatus.PASS, CheckStatus.PASS, CheckStatus.PASS,
        FourValue.TRUE, IdentityChangePolicy.PRESERVE,
    )
    graph = ThinkGraph(
        "graph:alpha-demo:deployment", (node,), (), (), 0, budget_ref, termination_ref,
    )
    anchor = SIRAnchor(
        "anchor:alpha-demo:deployment", output.ref.structure_id, scope_id,
        output.ref.version, StructuralPrecision.EXISTENCE,
        anchor_evidence_refs, (), (), (), "context:alpha-demo:deployment", FourValue.TRUE,
    )
    readback_model = context["readback_contract"]
    readback_contract = SIRReadbackContract(
        readback_model.contract_ref, output.ref.structure_id, output.ref.version,
        readback_model.provider_ref, tuple(operation.postcondition_ids),
        binding.identity_contract_ref, scope_id,
    )
    backend_requirement = SIRBackendRequirement(
        "python", ("cap:structural",), (operation.operation_id,),
        ("Deployment",), budget_ref, True,
    )
    assembly_context = SIRV2AssemblyContext(
        "sir:alpha-demo:deployment", DSL_SEMANTIC_VERSION, scope_id,
        AbstractionLayer.INTENT, StructuralPrecision.EXISTENCE,
        ComputationPrecision.DEFAULT_BASIC, anchor,
        "evidence-graph:alpha-demo:p-id", output.ref.structure_id, output.ref.version,
        binding.identity_contract_ref, (input_structure, output), (),
        graph, (), "evidence-snapshot:alpha-demo:p-id", {SCHEMA_REF: SCHEMA},
        evidence_graph, evidence_graph.snapshot_digest, now,
        (backend_requirement,), (readback_contract,), (),
        context["operation_registry"], plan_registry,
    )
    fragments = _build_fragments(
        scope_id, proof_evidence_refs,
        target_structure_ref=output.ref.structure_id,
        task_goal_ref="task:alpha-demo:deployment",
        operation_ref=operation.operation_id,
    )
    assembled = assemble_sir_v2(fragments, assembly_context)
    if not assembled.validation.admissible:
        raise RuntimeError(
            "ALPHA_SIR_V2_NOT_ADMISSIBLE:"
            + ",".join(assembled.validation.issues)
            + ",".join(assembled.validation.unresolved)
        )
    validation_context = {
        "schema_registry": assembly_context.schema_registry,
        "evidence_graph": assembly_context.evidence_graph,
        "evidence_graph_ref": assembly_context.evidence_graph_ref,
        "evidence_snapshot_ref": assembly_context.evidence_snapshot_ref,
        "evidence_snapshot_digest": assembly_context.evidence_snapshot_digest,
        "operation_registry": assembly_context.operation_registry,
        "plan_context_resolver": assembly_context.plan_context_resolver,
        "now": now,
    }
    backend_registry = _build_backend_registry(now, scope_id, operation, budget_ref)
    backend_artifact = compile_sir_v2_to_backend(
        assembled.sir, validation_context, backend_registry,
    )

    trust_verifier = HMACPSTrustVerifier(
        b"alpha-demo-p-id-trust-authority-key-at-least-32-bytes!!",
        "alpha-demo:p-id-trust:v1",
    )
    evidence_snapshot_ref = assembly_context.evidence_snapshot_ref
    trust_receipt = trust_verifier.sign(
        receipt_id="p-id-trust:alpha-demo:deployment",
        certificate_ref=binding.certificate_ref,
        certificate_digest=binding.certificate_digest,
        target_structure_ref=output.ref.structure_id,
        identity_contract_ref=binding.identity_contract_ref,
        scope_id=scope_id,
        semantic_version=DSL_SEMANTIC_VERSION,
        evidence_snapshot_ref=evidence_snapshot_ref,
        evidence_snapshot_digest=assembly_context.evidence_snapshot_digest,
        checker_ref="checker:p-id:alpha-demo",
        issuer_ref="issuer:p-id-trust:alpha-demo",
        issued_at=now.isoformat(),
        expires_at=(now + timedelta(hours=1)).isoformat(),
    )
    rule_registry = _build_rule_registry(now, tenant_ref)
    protocol_context = {
        "protocol_id": "rp:alpha-demo:deployment",
        "protocol_version": "2.2.0",
        "request_id": "req:alpha-demo:deployment",
        "task_id": "task:alpha-demo:deployment",
        "idempotency_key": "idem:alpha-demo:deployment",
        "nonce": "nonce:alpha-demo:deployment:one-use-long-nonce",
        "now": now,
        "issued_at": now.isoformat(),
        "expires_at": (now + timedelta(minutes=30)).isoformat(),
        "rule_refs": ["rule:L0", "rule:L1", "rule:L2"],
        "rule_resolver": rule_registry,
        "rule_scope_context": {"tenant": tenant_ref},
        "p_id_certificate_ref": binding.certificate_ref,
        "p_id_certificate_digest": binding.certificate_digest,
        "p_id_trust_receipt": trust_receipt,
        "p_id_trust_verifier": trust_verifier,
        "evidence_snapshot_digest": assembly_context.evidence_snapshot_digest,
        "operation_type": "STRUCTURAL_OPERATION",
        "task_goal": "Move auth service to host-c while preserving deployment identity",
        "evidence_policy": {"minimum_sources": 1},
        "permission_policy": {"mode": "least-privilege"},
        "risk_policy": {"level": "low"},
        "retry_policy": {"max_attempts": 2},
        "conflict_policy": {"on_conflict": "deny"},
        "fallback_policy": {"on_unknown": "human"},
        "output_contract": {
            "target": output.ref.structure_id,
            "compensation_ref": operation.footprint.compensation_ref,
        },
        "audit_policy": {"required": True},
        "actor_context": {"actor": "agent:alpha-demo"},
        "capability_request": {
            "actions": ["execute"],
            "required_capability_refs": ["cap:structural"],
        },
    }
    protocol_artifact = compile_sir_v2_to_protocol(
        assembled.sir,
        validation_context=validation_context,
        protocol_context=protocol_context,
        backend_artifact=backend_artifact,
        backend_registry=backend_registry,
        p_id_trust_verifier=trust_verifier,
    )
    verified = verify_sir_v2_protocol_artifact(
        assembled.sir, protocol_artifact,
        validation_context=validation_context,
        protocol_context=protocol_context,
        backend_registry=backend_registry,
        p_id_trust_verifier=trust_verifier,
    )
    if not verified.valid:
        raise RuntimeError("ALPHA_SIR_RULEPROTOCOL_VERIFICATION_FAILED:" + ",".join(verified.issues))
    return {
        "sir": assembled.sir,
        "sir_validation": assembled.validation,
        "sir_hash": assembled.sir_hash,
        "backend_artifact": backend_artifact,
        "backend_registry": backend_registry,
        "validation_context": validation_context,
        "trust_verifier": trust_verifier,
        "trust_receipt": trust_receipt,
        "protocol_artifact": protocol_artifact,
        "protocol_request": protocol_artifact.protocol,
        "protocol_context": protocol_context,
        "rule_registry": rule_registry,
    }


def _read_path(root: Any, path: tuple[str, ...]) -> Any:
    value = root
    for part in path:
        value = value[part]
    return value


def _set_path(root: dict[str, Any], path: tuple[str, ...], value: Any) -> None:
    current = root
    for part in path[:-1]:
        current = current.setdefault(part, {})
    current[path[-1]] = value


def _satisfies(actual: Any, expected: Any, operator: str) -> bool:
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


def _mismatch_value(expected: Any, operator: str) -> Any:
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


def _append_readback_evidence(context, protocol_request, *, scenario: str):
    evidence_store = context["evidence_store"]
    output = context["accepted_output"]
    now = context["now"] + timedelta(minutes=1)
    row = protocol_request.output_contract["sir_readback_contracts"][0]
    target_ref = row["target_structure_ref"]
    scope_id = row["scope_id"]
    provider_ref = row["observation_method_ref"]
    observed_attributes = {
        "attributes": dict(output.attributes),
        "identity_state": output.identity_state.value,
    }
    specs = tuple(row["postcondition_specs"])
    for index, spec in enumerate(specs):
        if scenario == "MISMATCH" and index == 0:
            _set_path(
                observed_attributes, tuple(spec["attribute_path"]),
                _mismatch_value(spec["expected_value"], spec["comparison_operator"]),
            )
    observed_state_hash = digest(observed_attributes)
    claim_ids = []
    for index, spec in enumerate(specs):
        condition_ref = spec["condition_ref"]
        actual = _read_path(observed_attributes, tuple(spec["attribute_path"]))
        satisfied = _satisfies(actual, spec["expected_value"], spec["comparison_operator"])
        claim_id = f"claim:alpha-readback:{index}"
        claim = ClaimRecord(
            claim_id, target_ref, condition_ref, "true", scope_id,
            protocol_request.semantic_version,
        )
        evidence_store.register_claim(claim, now=now)
        payload = {
            "claim_id": claim_id,
            "subject_ref": target_ref,
            "predicate_ref": condition_ref,
            "scope_id": scope_id,
            "target_structure_ref": target_ref,
            "observed_version": row["expected_structure_version"],
            "provider_ref": provider_ref,
            "observed_state_hash": observed_state_hash,
            "observed_attributes": observed_attributes,
        }
        claim_ids.append(claim_id)
        # UNKNOWN has a registered claim but no attested observation. CONFLICT
        # has two independently signed, contradictory records for one observation.
        if scenario == "UNKNOWN" and index == 0:
            continue
        polarities = (
            ("SUPPORTS", "REFUTES")
            if scenario == "CONFLICT" and index == 0
            else (("SUPPORTS" if satisfied else "REFUTES"),)
        )
        for polarity_index, polarity in enumerate(polarities):
            evidence_id = (
                f"evidence:alpha-readback:{index}"
                if polarity_index == 0
                else f"evidence:alpha-readback-conflict:{index}"
            )
            record = EvidenceRecord(
                evidence_id, claim_id, polarity,
                f"source:alpha-readback:{index}:{polarity_index}",
                f"family:alpha-readback:{index}:{polarity_index}",
                scope_id, now.isoformat(), payload, digest(payload), EvidenceVerification.VERIFIED,
                (context["now"] + timedelta(hours=1)).isoformat(),
                (f"provenance:alpha-readback:{index}:{polarity_index}",),
            )
            receipt = evidence_store.verifier.sign(
                record, verified_at=now.isoformat(),
                expires_at=(context["now"] + timedelta(hours=1)).isoformat(),
            )
            evidence_store.append_evidence(record, receipt=receipt, now=now)
    snapshot = evidence_store.snapshot_for_claims(tuple(sorted(claim_ids)), scope_id, now=now)
    return snapshot, observed_state_hash


def _run_protocol(context, protocol_request, *, scenario: str, snapshot_digest: str, observed_state_hash: str):
    now = context["now"] + timedelta(minutes=2)
    private_key = Ed25519PrivateKey.from_private_bytes(bytes([19]) * 32)
    signer = Ed25519ProtocolReceiptSigner(private_key, PROTOCOL_VERIFIER_ID)
    authorization_verifier = Ed25519AuthorizationVerifier(private_key.public_key(), PROTOCOL_VERIFIER_ID)
    execution_verifier = Ed25519ExecutionVerifier(
        private_key.public_key(), PROTOCOL_VERIFIER_ID,
        provider_ref=EXECUTION_PROVIDER_REF,
    )
    readback_verifier = Ed25519ReadbackVerifier(
        private_key.public_key(), PROTOCOL_VERIFIER_ID,
        evidence_resolver=EvidenceStoreReadbackResolver(context["evidence_store"]),
    )
    compensation_verifier = Ed25519CompensationVerifier(
        private_key.public_key(), PROTOCOL_VERIFIER_ID,
        provider_ref=EXECUTION_PROVIDER_REF,
    )
    store = SQLiteProtocolStore(
        path=context["temp_root"] / "protocol-alpha.sqlite",
        authorization_verifier=authorization_verifier,
        execution_verifier=execution_verifier,
        readback_verifier=readback_verifier,
        compensation_verifier=compensation_verifier,
    )

    class Validation:
        def validate(self, request, record, *, now):
            return ProtocolValidationDecision(
                "VALIDATED", validation_ref="validation:alpha-demo:deployment",
            )

    class Authorization:
        def authorize(self, request, record, *, now):
            return signer.sign_authorization(
                record, actor_ref=request.actor_context["actor"], decision="ALLOW",
                capability_refs=tuple(request.capability_request["required_capability_refs"]),
                issued_at=now.isoformat(),
                expires_at=(now + timedelta(minutes=10)).isoformat(),
                receipt_id="authorization:alpha-demo:deployment",
            )

    class Execution:
        def __init__(self):
            self.started_at = ""
            self.reconciliation_calls = 0

        def begin(self, request, record, *, now):
            self.started_at = now.isoformat()
            return signer.sign_execution(
                record, execution_ref="execution:alpha-demo:deployment",
                provider_ref=EXECUTION_PROVIDER_REF,
                provider_request_id=request.idempotency_key,
                outcome="STARTED", started_at=self.started_at,
                receipt_id="execution:alpha-demo:started",
            )

        def execute_idempotently(self, request, record, *, now):
            if not self.started_at:
                self.started_at = now.isoformat()
            if scenario in {"TIMEOUT_RECOVERED", "TIMEOUT_UNRESOLVED"}:
                # The provider has accepted the idempotent request but cannot
                # prove its terminal outcome before the request timeout.
                return signer.sign_execution(
                    record, execution_ref="execution:alpha-demo:deployment",
                    provider_ref=EXECUTION_PROVIDER_REF,
                    provider_request_id=request.idempotency_key,
                    outcome="UNKNOWN", started_at=self.started_at,
                    completed_at=now.isoformat(),
                    receipt_id="execution:alpha-demo:unknown",
                )
            return signer.sign_execution(
                record, execution_ref="execution:alpha-demo:deployment",
                provider_ref=EXECUTION_PROVIDER_REF,
                provider_request_id=request.idempotency_key,
                outcome="SUCCESS", started_at=self.started_at,
                completed_at=now.isoformat(),
                receipt_id="execution:alpha-demo:success",
            )

        def reconcile(self, request, record, *, now):
            self.reconciliation_calls += 1
            return signer.sign_execution(
                record, execution_ref="execution:alpha-demo:deployment",
                provider_ref=EXECUTION_PROVIDER_REF,
                provider_request_id=request.idempotency_key,
                outcome="UNKNOWN" if scenario == "TIMEOUT_UNRESOLVED" else "SUCCESS",
                started_at=self.started_at,
                completed_at=now.isoformat(),
                reconciliation_ref=record.reconciliation_ref,
                receipt_id=(
                    "execution:alpha-demo:reconciled-unknown"
                    if scenario == "TIMEOUT_UNRESOLVED"
                    else "execution:alpha-demo:reconciled-success"
                ),
            )

    class Readback:
        def readback(self, request, record, *, now):
            contract = record.readback_contracts[0]
            return signer.sign_readback(
                record, readback_contract_ref=contract[0],
                target_structure_ref=contract[1], observed_version=contract[2],
                observed_state_hash=observed_state_hash,
                outcome=scenario if scenario in {"MATCH", "MISMATCH"} else "MATCH",
                observed_at=now.isoformat(),
                receipt_id="readback:alpha-demo:" + scenario.lower(),
                provider_ref=contract[5],
                observation_evidence_snapshot_digest=snapshot_digest,
            )

    class Compensation:
        def compensate(self, request, record, *, now):
            return signer.sign_compensation(
                record,
                compensation_ref=request.output_contract["compensation_ref"],
                provider_ref=EXECUTION_PROVIDER_REF,
                provider_request_id=request.idempotency_key,
                outcome="SUCCESS",
                completed_at=now.isoformat(),
                receipt_id="compensation:alpha-demo:deployment",
            )

    coordinator = ProtocolExecutionCoordinator(
        store, request_loader=None, validation_provider=Validation(),
        authorization_provider=Authorization(), execution_provider=Execution(),
        readback_provider=Readback(), compensation_provider=Compensation(),
        clock=lambda: now,
    )
    try:
        coordinator.create_and_run(protocol_request)
    except ValueError as exc:
        if scenario not in {"UNKNOWN", "CONFLICT"} or str(exc) != "PROTOCOL_READBACK_RECEIPT_INVALID":
            raise
        # The evidence resolver rejects the optimistic MATCH claim. The
        # lifecycle remains READBACK_PENDING and cannot commit or compensate.
    persisted = store.get(protocol_request.protocol_id)
    return {
        "record": persisted,
        "audit_chain_valid": store.verify_audit_chain(protocol_request.protocol_id),
        "observation_snapshot_digest": snapshot_digest,
        "observed_state_hash": observed_state_hash,
        "provider_mode": "SIMULATED_TEST_ADAPTER",
        "external_side_effects": False,
        "reconciliation_calls": coordinator.execution_provider.reconciliation_calls
            if hasattr(coordinator.execution_provider, "reconciliation_calls") else 0,
        "events": store.events(protocol_request.protocol_id),
    }


def run_alpha_demo(
    *, scenario: str = "MATCH", bundle_path: str | Path | None = None,
) -> dict[str, Any]:
    if scenario not in {"MATCH", "MISMATCH", "UNKNOWN", "CONFLICT", "TIMEOUT_RECOVERED", "TIMEOUT_UNRESOLVED"}:
        raise ValueError("ALPHA_SCENARIO_UNSUPPORTED")
    open_domain_report, context = run_demo(include_context=True)
    try:
        compiled = _build_sir_and_protocol(context)
        if scenario == "TIMEOUT_UNRESOLVED":
            readback_snapshot, observed_state_hash = None, ""
            snapshot_digest = ""
        else:
            readback_snapshot, observed_state_hash = _append_readback_evidence(
                context, compiled["protocol_request"], scenario=scenario,
            )
            snapshot_digest = readback_snapshot.snapshot_digest
        protocol_result = _run_protocol(
            context, compiled["protocol_request"], scenario=scenario,
            snapshot_digest=snapshot_digest, observed_state_hash=observed_state_hash,
        )
        record = protocol_result["record"]
        expected_state = {
            "MATCH": ProtocolState.VERIFIED_COMMITTED,
            "MISMATCH": ProtocolState.COMPENSATED,
            "UNKNOWN": ProtocolState.READBACK_PENDING,
            "CONFLICT": ProtocolState.READBACK_PENDING,
            "TIMEOUT_RECOVERED": ProtocolState.VERIFIED_COMMITTED,
            "TIMEOUT_UNRESOLVED": ProtocolState.MANUAL_RECOVERY,
        }[scenario]
        if record.state is not expected_state:
            raise RuntimeError(
                "ALPHA_PROTOCOL_TERMINAL_STATE_MISMATCH:"
                + record.state.value + ":expected:" + expected_state.value
            )
        if not protocol_result["audit_chain_valid"]:
            raise RuntimeError("ALPHA_PROTOCOL_AUDIT_CHAIN_INVALID")
        run_bundle = _build_alpha_run_bundle(
            context, compiled, protocol_result, readback_snapshot,
            observed_state_hash, scenario=scenario,
        )
        run_bundle_digest = digest(run_bundle)
        if bundle_path is not None:
            destination = Path(bundle_path)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(
                json.dumps(run_bundle, ensure_ascii=False, indent=2, sort_keys=True),
                encoding="utf-8",
            )
        return {
            "demo": "LCSE NGM integrated P_id/OpenDomain -> SIR/0.2 -> RuleProtocol Alpha",
            "scenario": scenario,
            "run_bundle": run_bundle,
            "run_bundle_digest": run_bundle_digest,
            "run_bundle_path": str(bundle_path) if bundle_path is not None else "",
            "open_domain": open_domain_report,
            "p_id": {
                "certificate_ref": context["binding"].certificate_ref,
                "certificate_digest": context["binding"].certificate_digest,
                "identity_receipt_ref": context["binding"].receipt_ref,
                "compositional_proof_ref": context["binding"].compositional_proof_ref,
                "candidate_admissible": open_domain_report["open_domain"]["candidate_admissible"],
            },
            "sir": {
                "sir_ref": compiled["sir"].sir_id,
                "sir_hash": compiled["sir_hash"],
                "admissible": compiled["sir_validation"].admissible,
                "backend_matched": compiled["backend_artifact"].backend_match.matched,
                "typed_postcondition_count": len(
                    compiled["protocol_request"].output_contract["sir_readback_contracts"][0]["postcondition_specs"]
                ),
                "protocol_artifact_verified": True,
            },
            "protocol": {
                "protocol_id": record.protocol_id,
                "state": record.state.value,
                "audit_chain_valid": protocol_result["audit_chain_valid"],
                "readback_outcome": (
                    "NOT_ATTEMPTED" if scenario == "TIMEOUT_UNRESOLVED" else scenario
                ),
                "human_review_required": bool(record.human_review_ref),
                "reconciliation_ref_present": bool(record.reconciliation_ref),
                "execution_receipt_digest_present": bool(record.execution_receipt_digest),
                "observation_snapshot_digest": protocol_result["observation_snapshot_digest"],
                "observed_state_hash": protocol_result["observed_state_hash"],
                "provider_mode": protocol_result["provider_mode"],
                "external_side_effects": protocol_result["external_side_effects"],
                "reconciliation_calls": protocol_result["reconciliation_calls"],
            },
            "limits": [
                "This is a deterministic bounded internal Alpha, not Production GA.",
                "Execution and observation use local simulated providers; no external system is modified or queried.",
                "Provider, rule, backend, plan and trust authority keys are ephemeral/test-only; KMS/HSM and production provider identity are not implemented.",
                "The demonstrated SIR profile is single-output with scalar field-to-constant postconditions.",
                "Open-domain proof remains local to its frozen scope, evidence, rule snapshot, candidate language and resource budget.",
                "Thirteen ecological relation kinds are not thereby formalized or proven universally complete.",
            ],
        }
    finally:
        shutil.rmtree(context["temp_root"], ignore_errors=True)


if __name__ == "__main__":
    print(json.dumps(run_alpha_demo(), ensure_ascii=False, indent=2, sort_keys=True))
