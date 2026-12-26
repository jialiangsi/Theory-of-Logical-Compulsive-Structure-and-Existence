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


def make_fixture(*, identity_targets=()):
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
        required_assumption_refs=("assumption:bounded",),
        required_identity_target_refs=tuple(identity_targets),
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
                SemanticBinding("predicate:limit", "PREDICATE", "v1", digest({"predicate": "limit"})),
                SemanticBinding("predicate:valid", "PREDICATE", "v1", digest({"predicate": "valid"})),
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
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:local",
        application_range_ref="range:entity",
        time_window_ref="time-window:2026-12",
        rank_ref="rank:local",
        observation_limit_ref=refs["observation_limit"],
        maximum_converged_boundary_ref=refs["maximum_converged_boundary"],
        resource_budget_ref=refs["resource_budget"], parameter_digests=parameter_digests,
        identity_lock_required=bool(identity_targets),
        identity_target_refs=tuple(identity_targets),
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
    resolver, snapshot, principal, request, run_store, contract_store = make_fixture()
    assert resolver.verify_schema()
    assert resolver.verify_integrity()
    assert contract_store.contract.validate() == ()
    assert resolver.target_contract_verifier.verify(contract_store.contract, now=NOW)
    assert run_store.get_scope_snapshot_by_ref(request.scope_snapshot_ref) == snapshot
    assert resolver.resolve(principal, request, now=NOW) == snapshot
    assert resolver.verification_issues(snapshot, principal, now=NOW) == ()
    assert resolver.verify(snapshot, principal, now=NOW)
    assert resolver.resolve_verified_target_contract(snapshot, principal, now=NOW) == contract_store.contract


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



def _temporary_evidence(scope, *, condition_polarity=None, extra_claims=(), extra_records=()):
    verifier = HMACEvidenceVerifier(
        b"temporary-local-evidence-verifier-key-32-bytes!!",
        "evidence-verifier:temporary-local:test",
    )
    claims = [
        ClaimRecord(
            "claim:limit", "subject:alpha", "predicate:limit", "observed",
            scope.scope_id, scope.semantic_domain.semantic_version,
        ),
        ClaimRecord(
            "claim:alpha", "subject:alpha", "predicate:valid", "observed",
            scope.scope_id, scope.semantic_domain.semantic_version,
        ),
        *extra_claims,
    ]
    records = []
    if condition_polarity is not None:
        payload = {
            "claim_id": "claim:alpha", "subject_ref": "subject:alpha",
            "predicate_ref": "predicate:valid", "object_ref": "observed",
        }
        records.append(EvidenceRecord(
            "evidence:condition", "claim:alpha", condition_polarity,
            "source:condition", "source-family:condition", scope.scope_id,
            (NOW - timedelta(minutes=5)).isoformat(), payload, digest(payload),
            EvidenceVerification.VERIFIED, (NOW + timedelta(hours=1)).isoformat(),
        ))
    limit_payload = {"limit": "observed"}
    records.append(EvidenceRecord(
        "evidence:limit", "claim:limit", "SUPPORTS",
        "source:limit", "source-family:limit", scope.scope_id,
        (NOW - timedelta(minutes=5)).isoformat(), limit_payload, digest(limit_payload),
        EvidenceVerification.VERIFIED, (NOW + timedelta(hours=1)).isoformat(),
    ))
    records.extend(extra_records)
    receipts = tuple(verifier.sign(
        record, verified_at=(NOW - timedelta(minutes=4)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    ) for record in records)
    domain_entries = list(scope.evidence_domain.entries)
    if condition_polarity is not None:
        condition_record = next(x for x in records if x.evidence_id == "evidence:condition")
        domain_entries.append(EvidenceDomainEntry(
            condition_record.evidence_id, condition_record.source_family,
            condition_record.payload_digest, "ACTIVE",
            (NOW - timedelta(minutes=5)).isoformat(),
            (NOW + timedelta(hours=1)).isoformat(), "claim:alpha", scope.scope_id,
        ))
    scoped = replace(
        scope,
        evidence_domain=EvidenceDomainSnapshot(
            scope.evidence_domain.snapshot_ref, NOW.isoformat(),
            tuple(sorted(domain_entries, key=lambda item: item.evidence_ref)),
        ),
    )
    snapshot = SimpleNamespace(
        claims=tuple(claims), records=tuple(records),
        verification_receipts=receipts, revocation_receipts=(),
        snapshot_digest="b" * 64, tenant_ref=scope.tenant_ref,
    )
    return scoped, snapshot, verifier


def test_temporary_local_falsifiability_distinguishes_false_true_and_unknown():
    resolver, scope, *_ = make_fixture()
    stable_scope, stable_snapshot, verifier = _temporary_evidence(
        scope, condition_polarity="REFUTES",
    )
    stable = assess_temporary_local_ontology(
        stable_scope, stable_snapshot, evidence_verifier=verifier, now=NOW,
    )
    assert stable.decision == "STABLE_WITHIN_LOCAL_SCOPE"
    assert stable.validate() == ()

    trigger_scope, trigger_snapshot, verifier = _temporary_evidence(
        scope, condition_polarity="SUPPORTS",
    )
    triggered = assess_temporary_local_ontology(
        trigger_scope, trigger_snapshot, evidence_verifier=verifier, now=NOW,
    )
    assert triggered.decision == "REOPEN_REQUIRED"
    assert triggered.triggered_condition_refs == ("predicate:valid",)

    unknown_scope, unknown_snapshot, verifier = _temporary_evidence(scope)
    unknown = assess_temporary_local_ontology(
        unknown_scope, unknown_snapshot, evidence_verifier=verifier, now=NOW,
    )
    assert unknown.decision == "UNDETERMINED"
    assert unknown.undetermined_condition_refs == ("predicate:valid",)


def test_temporary_local_falsifiability_reopens_on_new_objects_or_unbound_claims():
    _, scope, *_ = make_fixture()
    new_claim = ClaimRecord(
        "claim:new", "subject:outside", "predicate:valid", "observed",
        scope.scope_id, scope.semantic_domain.semantic_version,
    )
    scoped, snapshot, verifier = _temporary_evidence(
        scope, condition_polarity="REFUTES", extra_claims=(new_claim,),
    )
    result = assess_temporary_local_ontology(
        scoped, snapshot, evidence_verifier=verifier, now=NOW,
    )
    assert result.decision == "REOPEN_REQUIRED"
    assert result.outside_object_refs == ("subject:outside",)
    assert result.unbound_claim_refs == ("claim:new",)


def test_temporary_local_assessment_rejects_unbound_evidence_and_unverified_boundary_basis():
    _, scope, *_ = make_fixture()
    payload = {"claim_id": "claim:alpha", "predicate_ref": "predicate:valid"}
    new_record = EvidenceRecord(
        "evidence:unbound", "claim:alpha", "SUPPORTS",
        "source:unbound", "source-family:unbound", scope.scope_id,
        (NOW - timedelta(minutes=5)).isoformat(), payload, digest(payload),
        EvidenceVerification.VERIFIED, (NOW + timedelta(hours=1)).isoformat(),
    )
    scoped, snapshot, verifier = _temporary_evidence(
        scope, condition_polarity="REFUTES", extra_records=(new_record,),
    )
    result = assess_temporary_local_ontology(
        scoped, snapshot, evidence_verifier=verifier, now=NOW,
    )
    assert result.decision == "REOPEN_REQUIRED"
    assert result.unbound_evidence_refs == ("evidence:unbound",)

    missing_basis = SimpleNamespace(
        **{
            **snapshot.__dict__,
            "records": tuple(item for item in snapshot.records if item.evidence_id != "evidence:limit"),
            "verification_receipts": tuple(
                item for item in snapshot.verification_receipts if item.evidence_id != "evidence:limit"
            ),
        }
    )
    with pytest.raises(ValueError, match="OBJECTIVE_LIMIT_EVIDENCE_NOT_VERIFIED"):
        assess_temporary_local_ontology(
            scoped, missing_basis, evidence_verifier=verifier, now=NOW,
        )


def test_scope_resolver_requires_signed_target_contract_authority_for_p_id_lock():
    resolver, snapshot, principal, request, _run_store, _contract_store = make_fixture(
        identity_targets=("subject:alpha",),
    )
    assert snapshot.identity_lock_required
    assert snapshot.identity_target_refs == ("subject:alpha",)
    assert resolver.verify(snapshot, principal, now=NOW)

    unsigned_authority_scope = replace(
        snapshot, identity_lock_required=False, identity_target_refs=(),
    )
    assert "OPEN_DOMAIN_SCOPE_P_ID_LOCK_REQUIRED_BY_TARGET_CONTRACT" in (
        resolver.verification_issues(unsigned_authority_scope, principal, now=NOW)
    )

    (
        resolver_without_p_id_authority, legacy_snapshot, _legacy_principal,
        _legacy_request, legacy_run_store, _legacy_contract_store,
    ) = make_fixture()
    missing_contract_authority = replace(
        legacy_snapshot, identity_lock_required=True,
        identity_target_refs=("subject:alpha",),
    )
    legacy_run_store.snapshot = missing_contract_authority
    issues = resolver_without_p_id_authority.verification_issues(
        missing_contract_authority, principal, now=NOW,
    )
    assert "OPEN_DOMAIN_SCOPE_P_ID_AUTHORITY_MISSING_FROM_TARGET_CONTRACT" in issues
