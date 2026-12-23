from examples.nextgen.deployment_identity_open_domain_demo import run_demo


def test_bounded_deployment_alpha_demo_is_deterministic_and_recoverable():
    first = run_demo()
    second = run_demo()
    assert first == second
    assert first["p_id"]["status"] == "LOCKED_WITHIN_SCOPE"
    assert first["p_id"]["minimum_cardinality"] == 3
    assert first["p_id"]["selected_candidate_count"] == 3
    assert set(first["p_id"]["negative_witness_refs"]) == {
        "deployment:missing-api",
        "deployment:unapproved-metrics",
        "deployment:duplicate-auth",
    }
    assert first["proof_composition"]["node_kind"] == "P_ID_IDENTITY"
    assert first["open_domain"]["candidate_admissible"] is True
    assert first["open_domain"]["candidate_generation_calls"] == 1
    assert first["open_domain"]["evidence_provider_calls"] == 1
    assert first["open_domain"]["journal_state"] == "COMPLETED"
    assert first["open_domain"]["recovery_identity_binding_unchanged"] is True
    assert first["mode"] == "local_ephemeral_sqlite_and_memory_trust_stores"
