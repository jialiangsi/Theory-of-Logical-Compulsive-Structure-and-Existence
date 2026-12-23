import json

from lcse_nextgen.eag_ps import digest
from examples.nextgen.deployment_identity_protocol_alpha_demo import run_alpha_demo


def test_integrated_alpha_commits_only_after_p_id_sir_ruleprotocol_and_semantic_readback():
    result = run_alpha_demo()
    assert result["open_domain"]["open_domain"]["candidate_admissible"] is True
    assert result["sir"]["admissible"] is True
    assert result["sir"]["backend_matched"] is True
    assert result["sir"]["protocol_artifact_verified"] is True
    assert result["sir"]["typed_postcondition_count"] == 2
    assert result["protocol"]["state"] == "VERIFIED_COMMITTED"
    assert result["protocol"]["audit_chain_valid"] is True
    assert result["protocol"]["provider_mode"] == "SIMULATED_TEST_ADAPTER"
    assert result["protocol"]["external_side_effects"] is False
    bundle = result["run_bundle"]
    assert bundle["bundle_version"] == "LCSE-NGM-ALPHA-RUN-BUNDLE/1.0"
    assert bundle["p_id"]["compositional_proof_certificate"]
    assert bundle["replay_inputs"]["identity_evidence_snapshot"]
    assert bundle["sir"]["sir_hash"] == result["sir"]["sir_hash"]
    assert bundle["rule_protocol"]["request_hash"]
    assert bundle["protocol_lifecycle"]["transition_events"]
    assert digest(bundle) == result["run_bundle_digest"]


def test_integrated_alpha_compensates_when_signed_readback_proves_mismatch():
    result = run_alpha_demo(scenario="MISMATCH")
    assert result["sir"]["protocol_artifact_verified"] is True
    assert result["protocol"]["readback_outcome"] == "MISMATCH"
    assert result["protocol"]["state"] == "COMPENSATED"
    assert result["protocol"]["audit_chain_valid"] is True
    assert result["protocol"]["external_side_effects"] is False



def test_integrated_alpha_does_not_commit_when_readback_evidence_is_unknown():
    result = run_alpha_demo(scenario="UNKNOWN")
    assert result["protocol"]["state"] == "READBACK_PENDING"
    assert result["protocol"]["audit_chain_valid"] is True
    assert result["protocol"]["external_side_effects"] is False


def test_integrated_alpha_does_not_commit_when_readback_evidence_conflicts():
    result = run_alpha_demo(scenario="CONFLICT")
    assert result["protocol"]["state"] == "READBACK_PENDING"
    assert result["protocol"]["audit_chain_valid"] is True
    assert result["protocol"]["external_side_effects"] is False



def test_integrated_alpha_reconciles_unknown_execution_before_readback_commit():
    result = run_alpha_demo(scenario="TIMEOUT_RECOVERED")
    assert result["protocol"]["state"] == "VERIFIED_COMMITTED"
    assert result["protocol"]["reconciliation_calls"] == 1
    assert result["protocol"]["audit_chain_valid"] is True
    assert result["protocol"]["provider_mode"] == "SIMULATED_TEST_ADAPTER"
    assert result["protocol"]["external_side_effects"] is False



def test_integrated_alpha_routes_unresolved_execution_to_manual_recovery():
    result = run_alpha_demo(scenario="TIMEOUT_UNRESOLVED")
    assert result["protocol"]["state"] == "MANUAL_RECOVERY"
    assert result["protocol"]["readback_outcome"] == "NOT_ATTEMPTED"
    assert result["protocol"]["human_review_required"] is True
    assert result["protocol"]["reconciliation_ref_present"] is True
    assert result["protocol"]["execution_receipt_digest_present"] is True
    assert result["protocol"]["audit_chain_valid"] is True
    assert result["protocol"]["external_side_effects"] is False



def test_integrated_alpha_writes_the_exact_replay_run_bundle(tmp_path):
    destination = tmp_path / "artifacts" / "alpha-run.json"
    result = run_alpha_demo(bundle_path=destination)
    assert destination.is_file()
    assert json.loads(destination.read_text(encoding="utf-8")) == result["run_bundle"]
    assert result["run_bundle_path"] == str(destination)
