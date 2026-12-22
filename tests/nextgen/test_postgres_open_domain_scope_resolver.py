from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import ClaimRecord
from lcse_nextgen.open_domain import OpenDomainRequest
from lcse_nextgen.open_domain_application import AuthenticatedPrincipal
from lcse_nextgen.open_domain_scope import (
    EvidenceDomainEntry, EvidenceDomainSnapshot, ObjectDomainEntry, ObjectDomainSnapshot,
    OpenDomainScopeMode, OpenDomainScopeSnapshot, SemanticBinding, SemanticDomainSnapshot,
    TemporaryLocalOntologyContract,
)
from lcse_nextgen.postgres_open_domain_scope_resolver import PostgresOpenDomainScopeResolver
from lcse_nextgen.proof_target_contract import HMACProofTargetContractAuthority


NOW = datetime(2026, 12, 23, 4, 0, tzinfo=timezone.utc)


class SnapshotStore:
    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.integrity = True
    def get_scope_snapshot_by_ref(self, ref):
        if ref == "open-domain-scope-sha256:" + self.snapshot.scope_digest:
            return self.snapshot
        return None
    def verify_schema(self):
        return True
    def verify_integrity(self):
        return self.integrity


class ContractStore:
    def __init__(self, contract):
        self.contract = contract
        self.integrity = True
    def get(self, ref):
        return self.contract if ref == self.contract.contract_ref else None
    def verify_schema(self):
        return True
    def verify_integrity(self):
        return self.integrity


def make_fixture():
    authority = HMACProofTargetContractAuthority(
        b"open-domain-scope-resolver-test-key-32-bytes!!",
        "issuer:scope-authority",
    )
    contract = authority.sign(
        tenant_ref="tenant:alpha",
        scope_id="scope:alpha",
        target_ref="subject:alpha",
        semantic_version="sem:1",
        expected_structure_ref="structure:alpha",
        expected_effect="OPEN_DOMAIN_SCOPE",
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    refs = {
        "anchor": "anchor:alpha", "target": "subject:alpha",
        "target_contract": contract.contract_ref, "rule_snapshot": "rules:alpha",
        "precision": "precision:alpha", "observation_limit": "observation:alpha",
        "maximum_converged_boundary": "boundary:alpha", "resource_budget": "budget:alpha",
    }
    parameter_digests = tuple(sorted(
        (key, digest({"parameter": key, "ref": value}))
        for key, value in refs.items()
    ))
    local_contract = TemporaryLocalOntologyContract(
        generation=1,
        objective_limit_evidence_refs=("evidence:limit",),
        maximum_converged_boundary_ref=refs["maximum_converged_boundary"],
        transitional_ps_ref="ps-candidate:alpha",
        falsifiable_condition_refs=("predicate:valid",),
        update_trigger_rule_ref="rule:update-on-boundary-or-falsification",
        promotion_rule_ref="rule:promote-when-closed-proven",
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    local_contract = replace(local_contract, contract_ref=local_contract.expected_contract_ref)
    snapshot = OpenDomainScopeSnapshot(
        tenant_ref="tenant:alpha", scope_id="scope:alpha", anchor_ref=refs["anchor"],
        target_ref=refs["target"], target_contract_ref=contract.contract_ref,
        claim_ref="claim:alpha",
        object_domain=ObjectDomainSnapshot(
            "objects:alpha",
            (ObjectDomainEntry("subject:alpha", "v1", "type:subject", digest({"subject": "alpha"})),),
            "rule:objects:include", source_scope_id="scope:alpha",
        ),
        semantic_domain=SemanticDomainSnapshot(
            "semantics:alpha", "sem:1", "dsl:1", "types:alpha", "precision:alpha",
            (SemanticBinding("predicate:valid", "PREDICATE", "v1", digest({"predicate": "valid"})),),
        ),
        evidence_domain=EvidenceDomainSnapshot(
            "evidence:alpha", NOW.isoformat(),
            (EvidenceDomainEntry(
                "evidence:limit", "source-family:limit", digest({"limit": "observed"}),
                "ACTIVE", (NOW - timedelta(minutes=5)).isoformat(),
                (NOW + timedelta(hours=1)).isoformat(), "claim:alpha", "scope:alpha",
            ),),
        ),
        rule_snapshot_ref=refs["rule_snapshot"], rule_version="1",
        scope_mode=OpenDomainScopeMode.TEMPORARY_LOCAL,
        temporary_local_contract=local_contract,
        assumptions=("assumption:bounded",),
        observation_limit_ref=refs["observation_limit"],
        maximum_converged_boundary_ref=refs["maximum_converged_boundary"],
        resource_budget_ref=refs["resource_budget"], parameter_digests=parameter_digests,
    )
    run_store = SnapshotStore(snapshot)
    contract_store = ContractStore(contract)
    resolver = PostgresOpenDomainScopeResolver(
        run_store=run_store, target_contract_store=contract_store,
        target_contract_verifier=authority, tenant_context=lambda: "tenant:alpha",
    )
    principal = AuthenticatedPrincipal(
        subject_ref="subject:alice", tenant_ref="tenant:alpha",
        issuer_ref="issuer:corp", token_id="token:abc",
        credential="credential:opaque", capabilities=("capability:open-domain:execute",),
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(minutes=10)).isoformat(),
    )
    claim = ClaimRecord(
        "claim:alpha", "subject:alpha", "predicate:valid", "object:alpha",
        "scope:alpha", "sem:1",
    )
    request = OpenDomainRequest(
        "request:alpha", claim, "scope:alpha", "bounded request", 4,
        "open-domain-scope-sha256:" + snapshot.scope_digest,
    )
    return resolver, snapshot, principal, request, run_store, contract_store


def test_postgres_scope_resolver_resolves_exact_committed_snapshot_and_signed_contract():
    resolver, snapshot, principal, request, *_ = make_fixture()
    assert resolver.verify_schema()
    assert resolver.verify_integrity()
    assert resolver.resolve(principal, request, now=NOW) == snapshot
    assert resolver.verify(snapshot, principal, now=NOW)


def test_postgres_scope_resolver_rejects_missing_or_substituted_snapshot_ref():
    resolver, _, principal, request, *_ = make_fixture()
    with pytest.raises(ValueError, match="RESOLUTION_INPUT_INVALID"):
        resolver.resolve(principal, replace(request, scope_snapshot_ref=""), now=NOW)
    with pytest.raises(PermissionError, match="SNAPSHOT_RESOLUTION_BINDING_MISMATCH"):
        resolver.resolve(
            principal,
            replace(request, scope_snapshot_ref="open-domain-scope-sha256:" + "0" * 64),
            now=NOW,
        )


def test_postgres_scope_resolver_rejects_tenant_context_and_contract_drift():
    resolver, snapshot, principal, request, run_store, contract_store = make_fixture()
    resolver.tenant_context = lambda: "tenant:other"
    with pytest.raises(ValueError, match="RESOLUTION_INPUT_INVALID"):
        resolver.resolve(principal, request, now=NOW)
    resolver.tenant_context = lambda: "tenant:alpha"
    contract_store.contract = replace(
        contract_store.contract, target_ref="subject:other",
    )
    assert not resolver.verify(snapshot, principal, now=NOW)


def test_postgres_scope_resolver_fails_closed_when_store_integrity_is_unavailable():
    resolver, snapshot, principal, request, run_store, contract_store = make_fixture()
    run_store.integrity = False
    with pytest.raises(RuntimeError, match="STORE_INTEGRITY_FAILED"):
        resolver.resolve(principal, request, now=NOW)
    assert not resolver.verify(snapshot, principal, now=NOW)
