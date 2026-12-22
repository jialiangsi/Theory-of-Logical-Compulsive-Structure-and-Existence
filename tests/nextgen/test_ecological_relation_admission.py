from lcse_nextgen.ecological_relation_admission import EcologicalRelationAdmissionGate


class _Dependency:
    def __getattr__(self, name):
        if name == "verify_integrity":
            return lambda *args, **kwargs: True
        return lambda *args, **kwargs: None


def test_admission_gate_fails_closed_without_a_committed_scope_and_replay():
    dependency = _Dependency()
    gate = EcologicalRelationAdmissionGate(
        target_contract_store=dependency,
        target_contract_verifier=dependency,
        artifact_store=dependency,
        certificate_store=dependency,
        revalidation_store=dependency,
        receipt_verifier=dependency,
        local_scope_store=dependency,
        evidence_store=dependency,
        rule_store=dependency,
        identity_record_store=dependency,
        identity_receipt_verifier=dependency,
        identity_contract_store=dependency,
        identity_contract_verifier=dependency,
    )

    decision = gate.evaluate(None, None)

    assert decision.status == "INCONCLUSIVE"
    assert not decision.satisfied
    assert decision.issues == ("ECOLOGICAL_ADMISSION_SCOPE_INVALID",)


def test_admission_gate_rejects_unbounded_dependency_limits():
    dependency = _Dependency()
    with __import__("pytest").raises(ValueError, match="MAX_DEPTH_INVALID"):
        EcologicalRelationAdmissionGate(
            target_contract_store=dependency, target_contract_verifier=dependency,
            artifact_store=dependency, certificate_store=dependency,
            revalidation_store=dependency, receipt_verifier=dependency,
            local_scope_store=dependency, evidence_store=dependency, rule_store=dependency,
            identity_record_store=dependency, identity_receipt_verifier=dependency,
            identity_contract_store=dependency, identity_contract_verifier=dependency,
            max_dependency_depth=0,
        )