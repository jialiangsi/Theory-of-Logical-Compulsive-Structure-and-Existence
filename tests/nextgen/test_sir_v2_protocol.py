from dataclasses import asdict, replace
import pytest
from datetime import timedelta

from lcse_nextgen.dsl_to_sir_v2 import assemble_sir_v2
from lcse_nextgen.sir_v2_backend import compile_sir_v2_to_backend
from lcse_nextgen.sir_v2 import validate_sir_v2
from lcse_nextgen.sir_v2_protocol import (
    compile_sir_v2_to_protocol, verify_sir_v2_protocol_artifact, derive_sir_v2_external_rule_refs,
)
from lcse_nextgen.ps_trust import p_id_trust_receipt_digest
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.protocol import (
    HMACReadbackVerifier, ProtocolState, create_protocol_lifecycle, transition_protocol,
)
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


def with_typed_postconditions(sir):
    from lcse_nextgen.operation_postconditions import (
        build_postcondition_witness, build_readback_contract,
    )
    from lcse_nextgen.model import CheckStatus
    from lcse_nextgen.sir import SIRProofObligation, SIRReadbackContract
    node = sir.think_graph.nodes[0]
    output = node.candidate_outputs[0]
    witnesses = tuple(
        build_postcondition_witness(
            condition_ref=condition_ref,
            output=output,
            attribute_path=("identity_state",),
            expected_value=output.identity_state.value,
            evidence_refs=output.evidence_refs,
            rule_snapshot_ref="rule:sir-v2:postcondition",
            rule_snapshot_digest="f" * 64,
            checker_ref="checker:sir-v2:readback",
            checker_version="1.0.0",
        )
        for condition_ref in node.operation.postcondition_ids
    )
    readback = build_readback_contract(
        result_contract_ref=node.target_contract.result_contract_ref,
        scope_id=node.operation.scope_id,
        target_ref=node.target_contract.target_ref,
        output_structure_refs=tuple(item.ref.structure_id for item in node.candidate_outputs),
        postcondition_refs=node.operation.postcondition_ids,
        provider_ref="observe:account",
        verifier_ref="checker:sir-v2:readback",
    )
    node = replace(
        node,
        postcondition_witnesses=witnesses,
        readback_contract=readback,
        postcondition_contract_required=True,
    )
    graph = replace(sir.think_graph, nodes=(node,))
    outputs = node.candidate_outputs
    if len(outputs) != 1:
        raise AssertionError("SIR V2 test fixture expects one candidate output")
    output = outputs[0]
    sir_readback = SIRReadbackContract(
        readback.contract_ref, output.ref.structure_id, output.ref.version,
        readback.provider_ref, readback.postcondition_refs,
        output.ref.identity_contract_ref, node.operation.scope_id,
    )
    obligations = sir.proof_obligations + tuple(
        SIRProofObligation(
            witness.condition_ref, "POSTCONDITION", witness.output_structure_ref,
            readback.verifier_ref, node.operation.scope_id, CheckStatus.PASS,
        )
        for witness in witnesses
    )
    return replace(
        sir, think_graph=graph, readback_contracts=(sir_readback,),
        proof_obligations=obligations,
    )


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
    readback_rows = [asdict(item) for item in sorted(sir.readback_contracts, key=lambda item: item.contract_id)]
    assert artifact.protocol.output_contract["sir_readback_contracts"] == readback_rows
    assert artifact.protocol.output_contract["sir_readback_contracts_digest"] == digest(readback_rows)
    assert artifact.protocol.output_contract["sir_readback_contract_refs"] == [
        item.contract_id for item in sorted(sir.readback_contracts, key=lambda item: item.contract_id)
    ]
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


def test_sir_v2_protocol_rejects_readback_output_contract_drift():
    sir, context, registry, backend_artifact, receipt, protocol_context = prepared_inputs()
    artifact = compile_sir_v2_to_protocol(sir,
        validation_context=validation_context(context), protocol_context=protocol_context,
        backend_artifact=backend_artifact, backend_registry=registry,
        p_id_trust_verifier=P_ID_TRUST)
    altered_output = dict(artifact.protocol.output_contract)
    altered_output["sir_readback_contracts_digest"] = "0" * 64
    altered_protocol = replace(artifact.protocol, output_contract=altered_output)
    altered = replace(artifact, protocol=altered_protocol)
    result = verify_sir_v2_protocol_artifact(sir, altered,
        validation_context=validation_context(context), protocol_context=protocol_context,
        backend_registry=registry, p_id_trust_verifier=P_ID_TRUST)
    assert not result.valid
    assert any("OUTPUT_CONTRACT" in issue for issue in result.issues)

    conflicting_context = dict(protocol_context)
    conflicting_context["output_contract"] = {
        **protocol_context["output_contract"], "sir_readback_contracts_digest": "0" * 64,
    }
    with pytest.raises(ValueError, match="OUTPUT_CONTRACT_CONFLICT"):
        compile_sir_v2_to_protocol(sir,
            validation_context=validation_context(context), protocol_context=conflicting_context,
            backend_artifact=backend_artifact, backend_registry=registry,
            p_id_trust_verifier=P_ID_TRUST)


def test_sir_v2_protocol_lifecycle_pins_readback_contract_target_and_version():
    sir, context, registry, backend_artifact, receipt, protocol_context = prepared_inputs()
    artifact = compile_sir_v2_to_protocol(sir,
        validation_context=validation_context(context), protocol_context=protocol_context,
        backend_artifact=backend_artifact, backend_registry=registry,
        p_id_trust_verifier=P_ID_TRUST)
    life = create_protocol_lifecycle(artifact.protocol)
    contract = sorted(sir.readback_contracts, key=lambda item: item.contract_id)[0]
    assert life.target_structure_ref == sir.target_structure_ref
    assert life.readback_contracts == ((
        contract.contract_id, contract.target_structure_ref,
        contract.expected_structure_version, contract.identity_contract_ref, contract.scope_id,
    ),)
    record = replace(
        life, state=ProtocolState.READBACK_PENDING,
        authorization_ref="auth:readback", execution_ref="exec:readback",
    )
    verifier = HMACReadbackVerifier(
        b"protocol-readback-key-at-least-32-bytes-long!!", "readback:v1",
    )
    now = context.now
    common = dict(
        target_structure_ref=sir.target_structure_ref,
        observed_version=contract.expected_structure_version,
        observed_state_hash="c" * 64, outcome="MATCH",
        observed_at=now.isoformat(),
    )
    wrong_contract = verifier.sign(
        record, readback_contract_ref="readback:other", receipt_id="readback:wrong-contract",
        **common,
    )
    with pytest.raises(ValueError, match="READBACK_RECEIPT_INVALID"):
        transition_protocol(
            record, ProtocolState.VERIFIED_COMMITTED,
            readback_receipt=wrong_contract, readback_verifier=verifier, now=now,
        )
    wrong_target = verifier.sign(
        record, readback_contract_ref=contract.contract_id,
        target_structure_ref="structure:other",
        observed_version=contract.expected_structure_version,
        observed_state_hash="c" * 64, outcome="MATCH",
        observed_at=now.isoformat(), receipt_id="readback:wrong-target",
    )
    with pytest.raises(ValueError, match="READBACK_RECEIPT_INVALID"):
        transition_protocol(
            record, ProtocolState.VERIFIED_COMMITTED,
            readback_receipt=wrong_target, readback_verifier=verifier, now=now,
        )
    wrong_version = verifier.sign(
        record, readback_contract_ref=contract.contract_id,
        target_structure_ref=sir.target_structure_ref,
        observed_version=contract.expected_structure_version + 1,
        observed_state_hash="c" * 64, outcome="MATCH",
        observed_at=now.isoformat(), receipt_id="readback:wrong-version",
    )
    with pytest.raises(ValueError, match="READBACK_RECEIPT_INVALID"):
        transition_protocol(
            record, ProtocolState.VERIFIED_COMMITTED,
            readback_receipt=wrong_version, readback_verifier=verifier, now=now,
        )
    valid = verifier.sign(
        record, readback_contract_ref=contract.contract_id, receipt_id="readback:valid-bound",
        **common,
    )
    committed = transition_protocol(
        record, ProtocolState.VERIFIED_COMMITTED,
        readback_receipt=valid, readback_verifier=verifier, now=now,
    )
    assert committed.state is ProtocolState.VERIFIED_COMMITTED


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


def test_sir_v2_snapshot_decoder_round_trips_exact_typed_payload():
    from lcse_nextgen.sir_v2 import sir_v2_from_mapping, sir_v2_hash

    sir, *_ = prepared_inputs()
    decoded = sir_v2_from_mapping(asdict(sir))
    assert decoded == sir
    assert sir_v2_hash(decoded) == sir_v2_hash(sir)

    malformed = asdict(sir)
    malformed["target_structure_version"] = True
    with pytest.raises(ValueError, match="SIR_V2_DECODE_INT_INVALID"):
        sir_v2_from_mapping(malformed)

    unknown_field = asdict(sir)
    unknown_field["unrecognized"] = "must-not-be-ignored"
    with pytest.raises(ValueError, match="SIR_V2_PAYLOAD_FIELDS_MISMATCH"):
        sir_v2_from_mapping(unknown_field)


def test_sir_v2_and_ruleprotocol_bind_typed_postcondition_and_readback_refs():
    sir, context, registry, backend_artifact, receipt, protocol_context = prepared_inputs()
    sir = with_typed_postconditions(sir)
    backend_artifact = compile_sir_v2_to_backend(
        sir, validation_context(context), registry,
    )
    artifact = compile_sir_v2_to_protocol(
        sir, validation_context=validation_context(context),
        protocol_context=protocol_context, backend_artifact=backend_artifact,
        backend_registry=registry, p_id_trust_verifier=P_ID_TRUST,
    )
    assert tuple(artifact.protocol.output_contract["typed_readback_contract_refs"]) == (
        sir.think_graph.nodes[0].readback_contract.contract_ref,
    )
    assert tuple(artifact.protocol.output_contract["typed_postcondition_witness_digests"]) == tuple(
        sorted(w.witness_digest for w in sir.think_graph.nodes[0].postcondition_witnesses)
    )
    assert tuple(artifact.protocol.output_contract["result_contract_refs"]) == (
        sir.think_graph.nodes[0].target_contract.result_contract_ref,
    )
    verified = verify_sir_v2_protocol_artifact(
        sir, artifact, validation_context=validation_context(context),
        protocol_context=protocol_context, backend_registry=registry,
        p_id_trust_verifier=P_ID_TRUST,
    )
    assert verified.valid, verified.issues


def test_sir_v2_rejects_typed_readback_provider_and_postcondition_digest_tampering():
    sir, context, registry, backend_artifact, receipt, protocol_context = prepared_inputs()
    sir = with_typed_postconditions(sir)
    backend_artifact = compile_sir_v2_to_backend(
        sir, validation_context(context), registry,
    )
    artifact = compile_sir_v2_to_protocol(
        sir, validation_context=validation_context(context),
        protocol_context=protocol_context, backend_artifact=backend_artifact,
        backend_registry=registry, p_id_trust_verifier=P_ID_TRUST,
    )
    altered_contract = replace(
        sir.readback_contracts[0], observation_method_ref="observe:substituted",
    )
    altered_sir = replace(sir, readback_contracts=(altered_contract,))
    result = validate_sir_v2(altered_sir, context=validation_context(context))
    assert not result.valid
    assert "SIR_V2_TYPED_READBACK_CONTRACT_BINDING_MISMATCH" in result.issues

    altered_output = dict(artifact.protocol.output_contract)
    altered_output["typed_postcondition_witness_digests"] = ("0" * 64,)
    altered_protocol = replace(artifact.protocol, output_contract=altered_output)
    altered_artifact = replace(artifact, protocol=altered_protocol)
    verified = verify_sir_v2_protocol_artifact(
        sir, altered_artifact, validation_context=validation_context(context),
        protocol_context=protocol_context, backend_registry=registry,
        p_id_trust_verifier=P_ID_TRUST,
    )
    assert not verified.valid
    assert any("OUTPUT_CONTRACT" in issue for issue in verified.issues)

