from dataclasses import replace

import pytest

from lcse_nextgen import (
    Event, RelationAssertion, CheckStatus, bridge_ngm_to_v5, PinnedV5SIRValidationPort, compile_rule_protocol_request,
)
from test_sir_protocol import CTX, module
from test_kernel import sample


def bridge_inputs():
    m = module(readbacks=())
    m = replace(m, structures=tuple(replace(x, evidence_refs=("evidence:1",)) for x in m.structures))
    from lcse_nextgen import SIRReadbackContract, compile_rule_protocol_request
    readback = SIRReadbackContract("rb:1", "account-1", 4, "observer:account",
        ("balance-updated",), "acct-id-v1", "tenant-a")
    m = replace(m, readback_contracts=(readback,))
    protocol = compile_rule_protocol_request(m, CTX)
    bucket_map = {
        "c-id":"task", "c-task":"task", "c-exec":"environment",
        "account-active":"environment", "balance-updated":"task", "domain-rule":"environment",
    }
    verdicts = {key:"TRUE" for key in bucket_map}
    return m, protocol, bucket_map, verdicts


def test_bridge_uses_pinned_v5_validator_and_keeps_authorization_separate():
    m, protocol, buckets, verdicts = bridge_inputs()
    result = bridge_ngm_to_v5(m, protocol, v5_port=PinnedV5SIRValidationPort(),
        action_map={"set-balance":"balance.update"},
        resource_scope_map={"nmind-1":"accounts/account-1"},
        constraint_bucket_map=buckets,
        evidence_index={"evidence:1":{"integrity":"VALID","trust":"VERIFIED_TEST_FIXTURE"}},
        constraint_verdicts=verdicts)
    assert result.v5_sir_validation["verdict"] == "VALIDATED_CANDIDATE"
    assert result.v5_protocol_validation["verdict"] == "PROTOCOL_CONFORMS_TO_SIR"
    assert result.v5_sir["sir_version"] == "LCSE-SIR/1.0.0"
    assert result.authorization == "NOT_GRANTED" and result.execution == "NOT_STARTED"
    assert result.semantic_equivalence_claim is False
    assert any(x["mapping"] == "OPAQUE_PRESERVED_NOT_INTERPRETED" for x in result.mapping_ledger)


def test_bridge_requires_explicit_constraint_bucket_mapping():
    m, protocol, buckets, verdicts = bridge_inputs()
    buckets.pop("domain-rule")
    with pytest.raises(ValueError, match="CONSTRAINT_BUCKET_MAPPING_REQUIRED"):
        bridge_ngm_to_v5(m, protocol, action_map={"set-balance":"balance.update"},
            resource_scope_map={"nmind-1":"accounts/account-1"}, constraint_bucket_map=buckets,
            evidence_index={"evidence:1":{"integrity":"VALID","trust":"VERIFIED_TEST_FIXTURE"}},
            constraint_verdicts=verdicts)


def test_bridge_rejects_multi_structure_semantics_instead_of_lossy_flattening():
    m, protocol, buckets, verdicts = bridge_inputs()
    extra = replace(m.structures[0], ref=replace(m.structures[0].ref, structure_id="account-2"))
    expanded = replace(m, structures=(*m.structures, extra))
    protocol = compile_rule_protocol_request(expanded, CTX)
    with pytest.raises(ValueError, match="MULTI_STRUCTURE_NOT_SUPPORTED"):
        bridge_ngm_to_v5(expanded, protocol, action_map={"set-balance":"balance.update"},
            resource_scope_map={"nmind-1":"accounts/account-1"}, constraint_bucket_map=buckets,
            evidence_index={"evidence:1":{"integrity":"VALID","trust":"VERIFIED_TEST_FIXTURE"}},
            constraint_verdicts=verdicts)


def test_bridge_rejects_unmapped_relation_semantics():
    m, protocol, buckets, verdicts = bridge_inputs()
    relation = RelationAssertion("rel:1","linked-to",("account-1",),("account-1",),
        "tenant-a",("evidence:1",),CheckStatus.PASS)
    expanded = replace(m, relations=(relation,))
    protocol = compile_rule_protocol_request(expanded, CTX)
    with pytest.raises(ValueError, match="RELATION_SEMANTICS_NOT_REPRESENTABLE"):
        bridge_ngm_to_v5(expanded, protocol, action_map={"set-balance":"balance.update"},
            resource_scope_map={"nmind-1":"accounts/account-1"}, constraint_bucket_map=buckets,
            evidence_index={"evidence:1":{"integrity":"VALID","trust":"VERIFIED_TEST_FIXTURE"}},
            constraint_verdicts=verdicts)


def test_bridge_fails_closed_when_v5_evidence_trust_is_not_verified():
    m, protocol, buckets, verdicts = bridge_inputs()
    with pytest.raises(Exception):
        bridge_ngm_to_v5(m, protocol, action_map={"set-balance":"balance.update"},
            resource_scope_map={"nmind-1":"accounts/account-1"}, constraint_bucket_map=buckets,
            evidence_index={"evidence:1":{"integrity":"VALID","trust":"MODEL_GUESS"}},
            constraint_verdicts=verdicts)

def test_bridge_never_collapses_p_exec_into_task_constraints():
    m, protocol, buckets, verdicts = bridge_inputs()
    buckets["c-exec"] = "task"
    with pytest.raises(ValueError, match="P_EXEC_MUST_REMAIN_ENVIRONMENT"):
        bridge_ngm_to_v5(m, protocol, action_map={"set-balance":"balance.update"},
            resource_scope_map={"nmind-1":"accounts/account-1"}, constraint_bucket_map=buckets,
            evidence_index={"evidence:1":{"integrity":"VALID","trust":"VERIFIED_TEST_FIXTURE"}},
            constraint_verdicts=verdicts)
