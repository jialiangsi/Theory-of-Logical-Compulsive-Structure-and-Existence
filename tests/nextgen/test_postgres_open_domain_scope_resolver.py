from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceRecord, EvidenceVerification, HMACEvidenceVerifier,
)
from lcse_nextgen.open_domain import OpenDomainRequest
from lcse_nextgen.open_domain_application import AuthenticatedPrincipal
from lcse_nextgen.open_domain_scope import (
    EvidenceDomainEntry, EvidenceDomainSnapshot, ObjectDomainEntry, ObjectDomainSnapshot,
    OpenDomainScopeMode, OpenDomainScopeSnapshot, SemanticBinding, SemanticDomainSnapshot,
    TemporaryLocalOntologyContract,
)
from lcse_nextgen.postgres_open_domain_scope_resolver import PostgresOpenDomainScopeResolver
from lcse_nextgen.proof_target_contract import HMACProofTargetContractAuthority
from lcse_nextgen.temporary_local_ontology import assess_temporary_local_ontology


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
            (
                SemanticBinding("predicate:valid", "PREDICATE", "v1", digest({"predicate": "valid"})),
                SemanticBinding("predicate:limit", "PREDICATE", "v1", digest({"predicate": "limit"})),
            ),
        ),
        evidence_domain=EvidenceDomainSnapshot(
            "evidence:alpha", NOW.isoformat(),
            (EvidenceDomainEntry(
                "evidence:limit", "source-family:limit", digest({"limit": "observed"}),
                "ACTIVE", (NOW - timedelta(minutes=5)).isoformat(),
                (NOW + timedelta(hours=1)).isoformat(), "claim:limit", "scope:alpha",
            ),),
        ),
        rule_snapshot_ref=refs["rule_snapshot"], rule_version="1",
        scope_mode=OpenDomainScopeMode.TEMPORARY_LOCAL,
        temporary_local_contract=local_contract,
        related_claim_refs=("claim:limit",),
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



def test_temporary_local_contract_is_falsifiable_expiring_and_content_addressed():
    resolver, snapshot, principal, request, run_store, contract_store = make_fixture()
    local = snapshot.temporary_local_contract
    assert local.validate() == ()
    assert local.contract_ref == local.expected_contract_ref
    assert snapshot.scope_mode is OpenDomainScopeMode.TEMPORARY_LOCAL
    assert resolver.verify(snapshot, principal, now=NOW)

    expired = replace(
        local, expires_at=(NOW - timedelta(seconds=1)).isoformat(), contract_ref="",
    )
    expired = replace(expired, contract_ref=expired.expected_contract_ref)
    expired_scope = replace(snapshot, temporary_local_contract=expired)
    run_store.snapshot = expired_scope
    assert not resolver.verify(expired_scope, principal, now=NOW)

    bad_condition = replace(
        local, falsifiable_condition_refs=("predicate:not-in-domain",), contract_ref="",
    )
    bad_condition = replace(bad_condition, contract_ref=bad_condition.expected_contract_ref)
    invalid_scope = replace(snapshot, temporary_local_contract=bad_condition)
    assert any("FALSIFIABLE_CONDITION_OUTSIDE_SEMANTIC_DOMAIN" in issue
               for issue in invalid_scope.validate())


def test_temporary_local_scope_round_trips_through_durable_payload_and_tracks_contract_updates():
    from lcse_nextgen.open_domain import _scope_snapshot_from_payload, _to_jsonable
    from lcse_nextgen.open_domain_scope import ScopeExpansionDelta

    _, snapshot, *_ = make_fixture()
    restored = _scope_snapshot_from_payload(_to_jsonable(snapshot))
    assert restored == snapshot
    assert restored.scope_digest == snapshot.scope_digest

    next_local = replace(
        snapshot.temporary_local_contract, generation=2, contract_ref="",
    )
    next_local = replace(next_local, contract_ref=next_local.expected_contract_ref)
    next_scope = replace(snapshot, temporary_local_contract=next_local)
    delta = ScopeExpansionDelta.between(snapshot, next_scope)
    assert delta.temporary_local_contract_changed
    assert not delta.scope_mode_changed
    assert delta.validate() == ()


def test_postgres_scope_resolver_rejects_unclassified_scope_even_if_snapshot_is_content_addressed():
    resolver, snapshot, principal, request, run_store, _ = make_fixture()
    unclassified = replace(
        snapshot, scope_mode=OpenDomainScopeMode.UNCLASSIFIED,
        temporary_local_contract=None,
    )
    run_store.snapshot = unclassified
    unclassified_request = replace(
        request, scope_snapshot_ref="open-domain-scope-sha256:" + unclassified.scope_digest,
    )
    with pytest.raises(PermissionError, match="SNAPSHOT_RESOLUTION_BINDING_MISMATCH"):
        resolver.resolve(principal, unclassified_request, now=NOW)
