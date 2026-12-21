from dataclasses import replace
from datetime import timedelta

from lcse_nextgen.dsl_to_sir_v2 import assemble_sir_v2
from lcse_nextgen.sir_v2_backend import compile_sir_v2_to_backend
from lcse_nextgen.sir_v2_protocol import (
    compile_sir_v2_to_protocol, verify_sir_v2_protocol_artifact, derive_sir_v2_external_rule_refs,
)
from lcse_nextgen.ps_trust import p_id_trust_receipt_digest
from test_sir_v2_backend import (
    admissible_context, validation_context, signed_backend_registry,
)
from test_sir_v2_compiler import fragments
from test_sir_protocol import CTX, P_ID_TRUST


def prepared_inputs():
    context = admissible_context()
    assembled = assemble_sir_v2(fragments(), context)
    sir = assembled.sir
    operation = context.think_graph.nodes[0].operation
    from lcse_nextgen import BackendCapabilityProfile
    profile = BackendCapabilityProfile("backend:python", "python", "1.0.0", sir.scope_id,
        ("cap:structural",), (operation.operation_id,), ("Account",), ("budget:1",),
        (operation.footprint.side_effect_class,), True, True)
    registry = signed_backend_registry(profile, context.now)
    backend_artifact = compile_sir_v2_to_backend(sir, validation_context(context), registry)
    receipt = P_ID_TRUST.sign(
        receipt_id="p-id-trust:sir-v2:1", certificate_ref="cert:p-id:sir-v2:1",
        certificate_digest="e"*64, target_structure_ref=sir.target_structure_ref,
        identity_contract_ref=sir.identity_contract_ref, scope_id=sir.scope_id,
        semantic_version=sir.semantic_version, evidence_snapshot_ref=sir.evidence_snapshot_ref,
        evidence_snapshot_digest=sir.evidence_snapshot_digest,
        checker_ref="checker:p-id:sir-v2", issuer_ref="issuer:p-id:sir-v2",
        issued_at=context.now.isoformat(),
        expires_at=(context.now + timedelta(hours=1)).isoformat())
    protocol_context = dict(CTX)
    protocol_context.update({
        "protocol_id": "rp:sir-v2:1", "request_id": "req:sir-v2:1", "task_id": "task:sir-v2:1",
        "idempotency_key": "idem:sir-v2:1", "nonce": "nonce:sir-v2-protocol-long-enough",
        "now": context.now, "issued_at": context.now.isoformat(),
        "expires_at": (context.now + timedelta(minutes=30)).isoformat(),
        "p_id_certificate_ref": receipt.certificate_ref,
        "p_id_certificate_digest": receipt.certificate_digest,
        "p_id_trust_receipt": receipt, "p_id_trust_verifier": P_ID_TRUST,
        "evidence_snapshot_digest": sir.evidence_snapshot_digest,
    })
    return sir, context, registry, backend_artifact, receipt, protocol_context


def test_sir_v2_compiles_to_ruleprotocol_21_while_binding_original_sir_hash():
    sir, context, registry, backend_artifact, receipt, protocol_context = prepared_inputs()
    artifact = compile_sir_v2_to_protocol(sir,
        validation_context=validation_context(context), protocol_context=protocol_context,
        backend_artifact=backend_artifact, backend_registry=registry,
        p_id_trust_verifier=P_ID_TRUST)
    assert artifact.protocol.sir_hash == artifact.sir_v2_hash
    assert artifact.protocol.sir_ref == sir.sir_id
    assert artifact.protocol.protocol_version == "2.2.0"
    assert artifact.protocol.p_id_certificate_ref == receipt.certificate_ref
    assert artifact.protocol.p_id_certificate_digest == receipt.certificate_digest
    assert artifact.protocol.p_id_trust_receipt_ref == receipt.receipt_id
    assert artifact.protocol.p_id_trust_receipt_digest == p_id_trust_receipt_digest(receipt)
    assert artifact.protocol.capability_request["backend_profile_ids"] == list(
        backend_artifact.backend_match.selected_backend_ids)
    assert artifact.protocol.external_rule_refs == derive_sir_v2_external_rule_refs(sir)
    assert artifact.projection.external_rule_refs == artifact.protocol.external_rule_refs
    kinds = {x.kind.value for x in artifact.protocol.external_rule_refs}
    assert {"PRECONDITION", "POSTCONDITION", "DOMAIN_RULE",
        "TARGET_CONDITION", "READBACK_POSTCONDITION"} <= kinds
    verified = verify_sir_v2_protocol_artifact(sir, artifact,
        validation_context=validation_context(context), protocol_context=protocol_context,
        backend_registry=registry, p_id_trust_verifier=P_ID_TRUST)
    assert verified.valid and not verified.issues


def test_sir_v2_protocol_rejects_projection_and_trust_receipt_tampering():
    sir, context, registry, backend_artifact, receipt, protocol_context = prepared_inputs()
    artifact = compile_sir_v2_to_protocol(sir,
        validation_context=validation_context(context), protocol_context=protocol_context,
        backend_artifact=backend_artifact, backend_registry=registry,
        p_id_trust_verifier=P_ID_TRUST)
    altered_projection = replace(artifact.projection, omitted_v2_fields=())
    altered = replace(artifact, projection=altered_projection)
    result = verify_sir_v2_protocol_artifact(sir, altered,
        validation_context=validation_context(context), protocol_context=protocol_context,
        backend_registry=registry, p_id_trust_verifier=P_ID_TRUST)
    assert not result.valid
    assert "SIR_V2_PROTOCOL_BINDING_RECEIPT_INVALID" in result.issues

    wrong_receipt = replace(receipt, scope_id="tenant-other")
    altered = replace(artifact, p_id_trust_receipt=wrong_receipt)
    result = verify_sir_v2_protocol_artifact(sir, altered,
        validation_context=validation_context(context), protocol_context=protocol_context,
        backend_registry=registry, p_id_trust_verifier=P_ID_TRUST)
    assert not result.valid
    assert "SIR_V2_PROTOCOL_P_ID_TRUST_RECEIPT_INVALID" in result.issues


def test_sir_v2_protocol_rejects_external_rule_reference_tampering():
    sir, context, registry, backend_artifact, receipt, protocol_context = prepared_inputs()
    artifact = compile_sir_v2_to_protocol(sir,
        validation_context=validation_context(context), protocol_context=protocol_context,
        backend_artifact=backend_artifact, backend_registry=registry,
        p_id_trust_verifier=P_ID_TRUST)
    altered_protocol = replace(artifact.protocol, external_rule_refs=())
    altered = replace(artifact, protocol=altered_protocol)
    result = verify_sir_v2_protocol_artifact(sir, altered,
        validation_context=validation_context(context), protocol_context=protocol_context,
        backend_registry=registry, p_id_trust_verifier=P_ID_TRUST)
    assert not result.valid
    assert "PROTOCOL_SIR_V2_EXTERNAL_RULE_REFERENCES_MISMATCH" in result.issues
