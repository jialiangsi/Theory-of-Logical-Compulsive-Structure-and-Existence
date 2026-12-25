import json
import os
import sys
from datetime import datetime, timezone

import pytest

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.eag_ps_discovery import EAGPSAnchorV1, PredicateProposalV1
from lcse_nextgen.subprocess_predicate_proposal_provider import (
    SubprocessPredicateProposalProvider,
)


NOW = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)


def anchor():
    return EAGPSAnchorV1(
        anchor_ref="anchor:subprocess",
        tenant_ref="tenant:subprocess",
        scope_ref="scope:subprocess",
        precision_ref="precision:subprocess",
        positive_evidence_refs=("evidence:one",),
        negative_evidence_refs=(),
        norm_refs=("norm:subprocess",),
        context_digest=digest({"context": "subprocess"}),
        version="EAG-PS/0.2.0",
    )


def request_rows():
    return {
        "schema": {"active": "Bool"},
        "constants": {"active": (False, True)},
        "universe_refs": ("object:a", "object:b"),
        "rows": (),
    }


def proposal_payload(request, *, scope_ref=None, evidence_refs=None):
    return {
        "proposal_ref": "proposal:subprocess:one",
        "anchor_ref": request["anchor"]["anchor_ref"],
        "scope_ref": scope_ref or request["anchor"]["scope_ref"],
        "op": "EQ",
        "field": "active",
        "field_type": "Bool",
        "value": True,
        "definition": "The active field is true.",
        "evidence_refs": evidence_refs or ["evidence:one"],
        "counterexample_refs": ["object:b"],
        "generator_ref": "generator:subprocess",
        "generator_version": "1.0.0",
        "semantics_version": "EAG-PS/0.2.0",
    }


def provider(script, **kwargs):
    return SubprocessPredicateProposalProvider(
        (sys.executable, "-c", script),
        environment={"PATH": os.defpath, "PYTHONIOENCODING": "utf-8"},
        memory_bytes=1024 * 1024 * 1024,
        **kwargs,
    )


def valid_script():
    return (
        "import json,sys; r=json.load(sys.stdin); "
        "p=" + repr(proposal_payload({"anchor": anchor().body()})) + "; "
        "p['anchor_ref']=r['anchor']['anchor_ref']; "
        "p['scope_ref']=r['anchor']['scope_ref']; "
        "print(json.dumps({'proposals':[p]}))"
    )


def call(provider_instance, *, rows=None):
    values = request_rows()
    return provider_instance.propose(
        anchor(),
        schema=values["schema"],
        constants=values["constants"],
        universe_refs=values["universe_refs"],
        rows=values["rows"] if rows is None else rows,
        now=NOW,
    )


def test_subprocess_predicate_proposal_provider_returns_typed_untrusted_proposals():
    proposals = call(provider(valid_script()))
    assert len(proposals) == 1
    assert isinstance(proposals[0], PredicateProposalV1)
    assert proposals[0].anchor_ref == anchor().anchor_ref
    assert proposals[0].scope_ref == anchor().scope_ref
    assert proposals[0].evidence_refs == ("evidence:one",)
    assert proposals[0].counterexample_refs == ("object:b",)


def test_subprocess_predicate_proposal_provider_enforces_output_byte_limit():
    script = "print('x' * 2048)"
    with pytest.raises(ValueError, match="SUBPROCESS_PREDICATE_PROPOSAL_OUTPUT_LIMIT_EXCEEDED"):
        call(provider(script, max_output_bytes=1024, max_file_bytes=4096))


def test_subprocess_predicate_proposal_provider_enforces_wall_clock_deadline():
    script = "import time; time.sleep(5)"
    with pytest.raises(ValueError, match="SUBPROCESS_PREDICATE_PROPOSAL_DEADLINE_EXCEEDED"):
        call(provider(script, timeout_seconds=0.1))


def test_subprocess_predicate_proposal_provider_enforces_input_byte_limit():
    with pytest.raises(ValueError, match="SUBPROCESS_PREDICATE_PROPOSAL_INPUT_LIMIT_EXCEEDED"):
        call(provider("pass", max_input_bytes=1024), rows=({"blob": "x" * 5000},))


def test_subprocess_predicate_proposal_provider_rejects_duplicate_json_keys():
    script = "print('{\"proposals\":[],\"proposals\":[]}')"
    with pytest.raises(ValueError, match="SUBPROCESS_PREDICATE_PROPOSAL_OUTPUT_INVALID_JSON"):
        call(provider(script))


def test_subprocess_predicate_proposal_provider_rejects_scope_and_evidence_escape():
    script = (
        "import json,sys; r=json.load(sys.stdin); "
        "p=" + repr(proposal_payload({"anchor": anchor().body()}, scope_ref="scope:other")) + "; "
        "print(json.dumps({'proposals':[p]}))"
    )
    with pytest.raises(ValueError, match="SUBPROCESS_PREDICATE_PROPOSAL_ITEM_REJECTED"):
        call(provider(script))


def test_subprocess_predicate_proposal_provider_rejects_proposal_count_over_budget():
    script = (
        "import json,sys; r=json.load(sys.stdin); "
        "p=" + repr(proposal_payload({"anchor": anchor().body()})) + "; "
        "q=dict(p); q['proposal_ref']='proposal:subprocess:two'; "
        "print(json.dumps({'proposals':[p,q]}))"
    )
    with pytest.raises(ValueError, match="SUBPROCESS_PREDICATE_PROPOSAL_COUNT_INVALID"):
        call(provider(script, max_proposals=1))


def test_subprocess_predicate_proposal_provider_rejects_nonzero_exit():
    with pytest.raises(ValueError, match="SUBPROCESS_PREDICATE_PROPOSAL_PROCESS_FAILED"):
        call(provider("import sys; sys.exit(7)"))


def test_subprocess_predicate_proposal_provider_rejects_environment_secret_injection():
    with pytest.raises(ValueError, match="SUBPROCESS_PREDICATE_PROPOSAL_ENVIRONMENT_INVALID"):
        SubprocessPredicateProposalProvider(
            (sys.executable, "-c", "pass"),
            environment={"API_TOKEN": "not-allowed"},
        )
