from dataclasses import replace, asdict
import json
from hashlib import sha256
from types import SimpleNamespace
from datetime import datetime, timedelta, timezone

import pytest

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceRecord, EvidenceVerification, EvidenceVerificationReceipt,
    HMACEvidenceVerifier,
)
from lcse_nextgen.relation_constraints import RelationConstraint, RelationConstraintKind
from lcse_nextgen.open_domain_scope import (
    EvidenceDomainEntry,
    EvidenceDomainSnapshot,
    ObjectDomainClosureStatus,
    ObjectDomainEntry,
    ObjectDomainSnapshot,
    OpenDomainScopeSnapshot,
    ScopeExpansionDelta,
    SemanticBinding,
    SemanticDomainSnapshot,
)


def h(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def make_scope(*, version="1", object_entries=None, semantic_bindings=None,
               evidence_entries=None, object_snapshot_ref=None,
               semantic_snapshot_ref=None, evidence_snapshot_ref=None,
               inclusion_rule_ref="objects:all", type_system_ref="types:v1",
               semantic_version="sem:v1", dsl_version="dsl:v1",
               precision_ref="precision:standard", evaluated_at="2026-12-21T00:00:00Z",
               rule_snapshot_ref="rules:v1", rule_version="1",
               assumptions=("assumption:bounded",), anchor_ref="anchor:target",
               target_ref="target:account", target_contract_ref="contract:account",
               observation_limit_ref="observation:local",
               maximum_converged_boundary_ref="boundary:local",
               resource_budget_ref="budget:1000", parameter_digests=None,
               claim_ref="claim:accounts", related_claim_refs=(), relation_constraints=()):
    object_entries = object_entries if object_entries is not None else (
        ObjectDomainEntry("object:a", "v1", "type:account", h("object:a:v1")),
        ObjectDomainEntry("object:b", "v1", "type:account", h("object:b:v1")),
    )
    semantic_bindings = semantic_bindings if semantic_bindings is not None else (
        SemanticBinding("operation:transfer", "OPERATION", "v1", h("op:transfer")),
        SemanticBinding("predicate:active", "PREDICATE", "v1", h("pred:active")),
        SemanticBinding("relation:owns", "RELATION", "v1", h("rel:owns")),
    )
    evidence_entries = evidence_entries if evidence_entries is not None else (
        EvidenceDomainEntry("evidence:1", "source:registry", h("evidence:1"), "ACTIVE", "2026-12-01T00:00:00Z", claim_ref=claim_ref, scope_ref="scope:accounts"),
        EvidenceDomainEntry("evidence:2", "source:invoice", h("evidence:2"), "ACTIVE", "2026-12-01T00:00:00Z", claim_ref=claim_ref, scope_ref="scope:accounts"),
    )
    if parameter_digests is None:
        parameter_digests = tuple(sorted((
            ("anchor", h(anchor_ref)),
            ("target", h(target_ref)),
            ("target_contract", h(target_contract_ref)),
            ("rule_snapshot", h(rule_snapshot_ref + "|" + rule_version)),
            ("precision", h(precision_ref)),
            ("observation_limit", h(observation_limit_ref)),
            ("maximum_converged_boundary", h(maximum_converged_boundary_ref)),
            ("resource_budget", h(resource_budget_ref)),
        )))
    return OpenDomainScopeSnapshot(
        tenant_ref="tenant:acme",
        scope_id="scope:accounts",
        anchor_ref=anchor_ref,
        target_ref=target_ref,
        target_contract_ref=target_contract_ref,
        claim_ref=claim_ref,
        object_domain=ObjectDomainSnapshot(
            object_snapshot_ref or f"objects:{version}", tuple(object_entries),
            inclusion_rule_ref, ("objects:exclude-deleted",),
        ),
        semantic_domain=SemanticDomainSnapshot(
            semantic_snapshot_ref or f"semantics:{version}", semantic_version,
            dsl_version, type_system_ref, precision_ref, tuple(semantic_bindings),
        ),
        evidence_domain=EvidenceDomainSnapshot(
            evidence_snapshot_ref or f"evidence-snapshot:{version}", evaluated_at,
            tuple(evidence_entries),
        ),
        rule_snapshot_ref=rule_snapshot_ref,
        rule_version=rule_version,
        assumptions=assumptions,
        observation_limit_ref=observation_limit_ref,
        maximum_converged_boundary_ref=maximum_converged_boundary_ref,
        resource_budget_ref=resource_budget_ref,
        parameter_digests=tuple(parameter_digests),
        related_claim_refs=tuple(related_claim_refs),
        relation_constraints=tuple(relation_constraints),
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:declared-local",
        application_range_ref="range:bounded-objects",
        time_window_ref="time-window:2026-12",
        rank_ref="rank:domain-local",
    )


def with_environment_parameter(scope, parameter_ref):
    from lcse_nextgen.relation_semantics import EcologicalEnvironmentParameterBoundaryV1

    expanded_value_digest = h(parameter_ref + "|expanded")
    semantic_bindings = tuple(sorted(
        (*scope.semantic_domain.bindings,
         SemanticBinding(parameter_ref, "CONSTRAINT", "v1", expanded_value_digest)),
        key=lambda item: item.semantic_ref,
    ))
    scope = replace(
        scope,
        semantic_domain=replace(scope.semantic_domain, bindings=semantic_bindings),
    )
    rule_digest = dict(scope.parameter_digests)["rule_snapshot"]
    boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref=parameter_ref,
        baseline_value_digest=h(parameter_ref + "|baseline"),
        expanded_value_digest=expanded_value_digest,
        baseline_scope_basis_digest=h(parameter_ref + "|baseline-scope"),
        expanded_scope_basis_digest=scope.relation_basis_digest,
        baseline_object_domain_digest=h(parameter_ref + "|baseline-objects"),
        expanded_object_domain_digest=scope.object_domain.snapshot_digest,
        baseline_evidence_snapshot_digest=h(parameter_ref + "|baseline-evidence"),
        expanded_evidence_snapshot_digest=scope.evidence_domain.snapshot_digest,
        baseline_rule_snapshot_digest=h(parameter_ref + "|baseline-rules"),
        expanded_rule_snapshot_digest=rule_digest,
        logic_layer_ref=scope.logic_layer_ref,
        precision_ref=scope.semantic_domain.precision_ref,
        limiting_standard_ref=scope.limiting_standard_ref,
        application_range_ref=scope.application_range_ref,
        time_window_ref=scope.time_window_ref,
        rank_ref=scope.rank_ref,
    )
    return scope, boundary, rule_digest


def test_three_axis_scope_snapshot_is_valid_and_digest_binds_each_axis():
    base = make_scope()
    assert base.validate() == ()
    assert len(base.scope_digest) == 64

    changed_objects = make_scope(version="2", object_entries=base.object_domain.entries,
                                semantic_bindings=base.semantic_domain.bindings,
                                evidence_entries=base.evidence_domain.entries)
    changed_semantics = make_scope(version="2", object_entries=base.object_domain.entries,
                                   semantic_bindings=base.semantic_domain.bindings,
                                   evidence_entries=base.evidence_domain.entries,
                                   type_system_ref="types:v2")
    changed_evidence = make_scope(version="2", object_entries=base.object_domain.entries,
                                  semantic_bindings=base.semantic_domain.bindings,
                                  evidence_entries=base.evidence_domain.entries,
                                  evaluated_at="2026-12-22T00:00:00Z")
    assert len({base.scope_digest, changed_objects.scope_digest,
                changed_semantics.scope_digest, changed_evidence.scope_digest}) == 4

    # The participant P_id scope must independently bind all three axes too.
    base_identity_digest = base.to_identity_local_scope("object:a").scope_digest
    assert changed_objects.to_identity_local_scope("object:a").scope_digest != base_identity_digest
    assert changed_semantics.to_identity_local_scope("object:a").scope_digest != base_identity_digest
    assert changed_evidence.to_identity_local_scope("object:a").scope_digest != base_identity_digest


def test_scope_expansion_delta_classifies_object_semantic_and_evidence_changes():
    previous = make_scope()
    old_objects = {x.object_ref: x for x in previous.object_domain.entries}
    new_objects = (
        replace(old_objects["object:a"], object_version="v2", content_digest=h("object:a:v2")),
        ObjectDomainEntry("object:c", "v1", "type:account", h("object:c:v1")),
    )
    old_semantics = {x.semantic_ref: x for x in previous.semantic_domain.bindings}
    new_semantics = (
        replace(old_semantics["operation:transfer"], version="v2", signature_digest=h("op:transfer:v2")),
        old_semantics["predicate:active"],
        SemanticBinding("relation:manages", "RELATION", "v1", h("rel:manages")),
        SemanticBinding("relation:owns", "RELATION", "v1", h("rel:owns")),
    )
    old_evidence = {x.evidence_ref: x for x in previous.evidence_domain.entries}
    new_evidence = (
        replace(old_evidence["evidence:1"], status="REVOKED"),
        old_evidence["evidence:2"],
        EvidenceDomainEntry("evidence:3", "source:registry", h("evidence:3"),
                            "ACTIVE", "2026-12-21T00:00:00Z",
                            claim_ref="claim:accounts", scope_ref="scope:accounts"),
    )
    new_scope = make_scope(
        version="2",
        object_entries=new_objects,
        semantic_bindings=new_semantics,
        evidence_entries=new_evidence,
        inclusion_rule_ref="objects:active-only",
        type_system_ref="types:v2",
        semantic_version="sem:v2",
        dsl_version="dsl:v2",
        precision_ref="precision:high",
        evaluated_at="2026-12-22T00:00:00Z",
        rule_snapshot_ref="rules:v2",
        rule_version="2",
        assumptions=("assumption:bounded", "assumption:audited"),
        resource_budget_ref="budget:2000",
    )

    delta = ScopeExpansionDelta.between(previous, new_scope)
    assert delta.validate() == ()
    assert delta.validate_against(previous) == ()
    assert delta.added_object_refs == ("object:c",)
    assert delta.changed_object_refs == ("object:a",)
    assert delta.removed_object_refs == ("object:b",)
    assert delta.changed_semantic_refs == ("operation:transfer",)
    assert delta.added_semantic_refs == ("relation:manages",)
    assert delta.revoked_evidence_refs == ("evidence:1",)
    assert delta.added_evidence_refs == ("evidence:3",)
    assert delta.object_selection_rules_changed
    assert delta.semantic_type_system_changed
    assert delta.semantic_version_changed
    assert delta.evidence_evaluation_time_changed
    assert delta.evidence_snapshot_changed
    assert delta.rules_changed
    assert delta.assumptions_changed
    assert delta.precision_changed
    assert delta.resource_budget_changed
    assert delta.scope_digest_changed


def test_scope_delta_is_not_trusted_when_declared_changes_are_tampered():
    previous = make_scope()
    new_scope = make_scope(version="2", object_entries=(
        *previous.object_domain.entries,
        ObjectDomainEntry("object:c", "v1", "type:account", h("object:c:v1")),
    ))
    delta = ScopeExpansionDelta.between(previous, new_scope)
    forged = replace(delta, added_object_refs=())
    assert forged.validate() == ()
    assert forged.validate_against(previous) == ("OPEN_DOMAIN_SCOPE_DELTA_NOT_REPRODUCIBLE",)


def test_scope_identity_and_tenant_cannot_change_during_expansion():
    previous = make_scope()
    changed_anchor = ScopeExpansionDelta.between(previous, make_scope(version="2", anchor_ref="anchor:new"))
    assert changed_anchor.anchor_changed
    other_scope_evidence = replace(
        previous.evidence_domain,
        entries=tuple(replace(item, scope_ref="scope:new")
                      for item in previous.evidence_domain.entries),
    )
    other_scope_id = replace(
        previous, scope_id="scope:new", evidence_domain=other_scope_evidence,
    )
    with pytest.raises(ValueError, match="OPEN_DOMAIN_SCOPE_ID_OR_TENANT_CANNOT_CHANGE"):
        ScopeExpansionDelta.between(previous, other_scope_id)
    other_tenant = replace(previous, tenant_ref="tenant:other")
    with pytest.raises(ValueError, match="OPEN_DOMAIN_SCOPE_ID_OR_TENANT_CANNOT_CHANGE"):
        ScopeExpansionDelta.between(previous, other_tenant)
    other_claim_evidence = replace(
        previous.evidence_domain,
        entries=tuple(replace(item, claim_ref="claim:other")
                      for item in previous.evidence_domain.entries),
    )
    other_claim = replace(
        previous, claim_ref="claim:other", evidence_domain=other_claim_evidence,
    )
    with pytest.raises(ValueError, match="OPEN_DOMAIN_SCOPE_CLAIM_CANNOT_CHANGE"):
        ScopeExpansionDelta.between(previous, other_claim)


def test_scope_snapshots_reject_noncanonical_or_duplicate_entries():
    base = make_scope()
    reversed_objects = replace(base.object_domain, entries=tuple(reversed(base.object_domain.entries)))
    assert "OBJECT_DOMAIN_ENTRIES_NOT_CANONICAL" in reversed_objects.validate()

    duplicate_evidence = replace(base.evidence_domain,
        entries=base.evidence_domain.entries + (base.evidence_domain.entries[0],))
    assert "EVIDENCE_DOMAIN_DUPLICATE_EVIDENCE_REF" in duplicate_evidence.validate()

    bad_digest = replace(base.object_domain.entries[0], content_digest="not-a-digest")
    bad_objects = replace(base.object_domain, entries=(bad_digest, base.object_domain.entries[1]))
    assert "OBJECT_DOMAIN_CONTENT_DIGEST_INVALID" in bad_objects.validate()


def test_open_domain_scope_contracts_are_public_package_exports():
    from lcse_nextgen import (
        EvidenceDomainSnapshot as PublicEvidenceDomainSnapshot,
        ObjectDomainSnapshot as PublicObjectDomainSnapshot,
        OpenDomainScopeSnapshot as PublicOpenDomainScopeSnapshot,
        OpenDomainScopeExpansionDelta as PublicScopeExpansionDelta,
        SemanticDomainSnapshot as PublicSemanticDomainSnapshot,
    )

    assert PublicEvidenceDomainSnapshot is EvidenceDomainSnapshot
    assert PublicObjectDomainSnapshot is ObjectDomainSnapshot
    assert PublicOpenDomainScopeSnapshot is OpenDomainScopeSnapshot
    assert PublicScopeExpansionDelta is ScopeExpansionDelta
    assert PublicSemanticDomainSnapshot is SemanticDomainSnapshot


def test_three_axis_scope_projects_into_local_proof_impact_without_scope_widening():
    from lcse_nextgen.locality import (
        LocalProofRecord, ProofImpactKind, ProofKind, assess_proof_impact,
    )

    previous = make_scope()
    added_object = ObjectDomainEntry("object:c", "v1", "type:account", h("object:c:v1"))
    expanded = make_scope(
        version="2",
        object_entries=(*previous.object_domain.entries, added_object),
        semantic_bindings=previous.semantic_domain.bindings,
        evidence_entries=previous.evidence_domain.entries,
        semantic_snapshot_ref=previous.semantic_domain.snapshot_ref,
        evidence_snapshot_ref=previous.evidence_domain.snapshot_ref,
    )
    delta = ScopeExpansionDelta.between(previous, expanded)
    assert delta.validate_against(previous) == ()

    proof = LocalProofRecord(
        proof_ref="proof:parameterized-accounts",
        scope=previous.to_local_scope(),
        proof_kind=ProofKind.PARAMETERIZED,
        dependency_refs=("predicate:active",),
        evidence_refs=("evidence:1",),
        assumption_refs=previous.assumptions,
        certificate_digest=h("proof:certificate"),
        checker_version="checker:1.0",
        parameter_domain_ref="domain:account-instances",
    )
    impact = assess_proof_impact(proof, delta.to_locality_delta(previous))
    assert impact.impact is ProofImpactKind.PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK
    assert impact.new_instance_validation_required
    assert impact.historical_proof_retained
    assert impact.old_scope_digest == previous.to_local_scope().scope_digest
    assert impact.new_scope_digest == expanded.to_local_scope().scope_digest

    changed_binding = replace(
        previous.semantic_domain.bindings[1],
        signature_digest=h("predicate:active:v2"),
        version="v2",
    )
    semantic_change = make_scope(
        version="2",
        object_entries=previous.object_domain.entries,
        semantic_bindings=tuple(sorted((
            previous.semantic_domain.bindings[0],
            changed_binding,
            previous.semantic_domain.bindings[2],
        ), key=lambda x: x.semantic_ref)),
        evidence_entries=previous.evidence_domain.entries,
        semantic_version="sem:v2",
        semantic_snapshot_ref="semantics:v2",
        object_snapshot_ref=previous.object_domain.snapshot_ref,
        evidence_snapshot_ref=previous.evidence_domain.snapshot_ref,
    )
    semantic_delta = ScopeExpansionDelta.between(previous, semantic_change)
    semantic_impact = assess_proof_impact(proof, semantic_delta.to_locality_delta(previous))
    assert semantic_impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert "SEMANTIC_DOMAIN_SNAPSHOT_CHANGED" in semantic_impact.invalidation_reasons

    revoked_entries = (
        replace(previous.evidence_domain.entries[0], status="REVOKED"),
        previous.evidence_domain.entries[1],
    )
    evidence_change = make_scope(
        version="2",
        object_entries=previous.object_domain.entries,
        semantic_bindings=previous.semantic_domain.bindings,
        evidence_entries=revoked_entries,
        object_snapshot_ref=previous.object_domain.snapshot_ref,
        semantic_snapshot_ref=previous.semantic_domain.snapshot_ref,
        evidence_snapshot_ref="evidence-snapshot:revoked",
    )
    evidence_delta = ScopeExpansionDelta.between(previous, evidence_change)
    evidence_impact = assess_proof_impact(proof, evidence_delta.to_locality_delta(previous))
    assert evidence_impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert "PROOF_EVIDENCE_CHANGED" in evidence_impact.invalidation_reasons

    parameters = dict(previous.parameter_digests)
    parameters["resource_budget"] = h("budget:changed-content")
    budget_change = make_scope(parameter_digests=tuple(sorted(parameters.items())))
    budget_delta = ScopeExpansionDelta.between(previous, budget_change)
    budget_impact = assess_proof_impact(proof, budget_delta.to_locality_delta(previous))
    assert budget_impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert "PRECONDITION_PARAMETER_SNAPSHOT_CHANGED" in budget_impact.invalidation_reasons


def test_scope_parameter_digest_detects_content_change_behind_stable_reference():
    previous = make_scope()
    parameters = dict(previous.parameter_digests)
    parameters["resource_budget"] = h("budget:1000:changed-content")
    new_scope = make_scope(parameter_digests=tuple(sorted(parameters.items())))
    delta = ScopeExpansionDelta.between(previous, new_scope)

    assert delta.parameters_changed
    assert delta.resource_budget_changed
    assert delta.validate_against(previous) == ()
    assert delta.to_locality_delta(previous).new_scope.parameter_snapshot_digest != (
        previous.to_local_scope().parameter_snapshot_digest
    )


def test_legacy_local_scope_digest_remains_stable_after_additive_scope_fields():
    from lcse_nextgen.eag_ps import digest
    from lcse_nextgen.locality import LocalScope

    legacy = LocalScope(
        scope_id="scope:legacy",
        target_ref="target:legacy",
        anchor_ref="anchor:legacy",
        universe_ref="universe:legacy",
        target_contract_ref="contract:legacy",
        semantic_version="sem:1",
        rule_version="rules:1",
        evidence_snapshot_digest="evidence-snapshot:legacy",
        precision_ref="precision:legacy",
        assumptions=("assumption:legacy",),
    )
    legacy_body = {
        "scope_id": "scope:legacy",
        "target_ref": "target:legacy",
        "anchor_ref": "anchor:legacy",
        "universe_ref": "universe:legacy",
        "target_contract_ref": "contract:legacy",
        "semantic_version": "sem:1",
        "rule_version": "rules:1",
        "evidence_snapshot_digest": "evidence-snapshot:legacy",
        "precision_ref": "precision:legacy",
        "assumptions": ("assumption:legacy",),
    }
    assert legacy.scope_digest == digest(legacy_body)


def test_evidence_domain_requires_timezone_aware_non_reversed_validity():
    invalid = EvidenceDomainEntry(
        "evidence:bad", "source:bad", h("evidence:bad"), "ACTIVE",
        "2026-12-22T00:00:00", "2026-12-21T00:00:00Z",
    )
    issues = invalid.validate()
    assert "EVIDENCE_DOMAIN_VALID_FROM_INVALID" in issues
    assert "EVIDENCE_DOMAIN_VALIDITY_INTERVAL_INVALID" not in issues

    reversed_interval = EvidenceDomainEntry(
        "evidence:reversed", "source:bad", h("evidence:reversed"), "ACTIVE",
        "2026-12-22T00:00:00Z", "2026-12-21T00:00:00Z",
    )
    assert "EVIDENCE_DOMAIN_VALIDITY_INTERVAL_INVALID" in reversed_interval.validate()


def test_evidence_snapshot_rejects_active_or_expired_status_outside_evaluation_time():
    future_active = EvidenceDomainEntry(
        "evidence:future", "source:future", h("evidence:future"), "ACTIVE",
        "2026-12-22T00:00:00Z",
    )
    expired_but_marked_active = EvidenceDomainEntry(
        "evidence:old", "source:old", h("evidence:old"), "ACTIVE",
        "2026-12-01T00:00:00Z", "2026-12-20T00:00:00Z",
    )
    snapshot = EvidenceDomainSnapshot(
        "evidence-snapshot:invalid", "2026-12-21T00:00:00Z",
        (expired_but_marked_active, future_active),
    )
    issues = snapshot.validate()
    assert "EVIDENCE_DOMAIN_ACTIVE_STATUS_OUTSIDE_VALIDITY" in issues

    invalid_expired = EvidenceDomainEntry(
        "evidence:expired", "source:old", h("evidence:expired"), "EXPIRED",
        "2026-12-01T00:00:00Z", "2026-12-22T00:00:00Z",
    )
    assert "EVIDENCE_DOMAIN_EXPIRED_STATUS_INVALID" in EvidenceDomainSnapshot(
        "evidence-snapshot:bad-expired", "2026-12-21T00:00:00Z", (invalid_expired,)
    ).validate()


def test_scope_validation_fails_closed_on_unhashable_untrusted_fields():
    base = make_scope()
    bad_object = replace(base.object_domain.entries[0], object_ref=["not", "a", "ref"])
    object_snapshot = replace(
        base.object_domain,
        entries=(bad_object, base.object_domain.entries[1]),
    )
    assert "OBJECT_DOMAIN_ENTRY_REFERENCE_INVALID" in object_snapshot.validate()

    bad_binding = replace(base.semantic_domain.bindings[0], kind=["OPERATION"])
    semantic_snapshot = replace(
        base.semantic_domain,
        bindings=tuple(sorted(
            (bad_binding, *base.semantic_domain.bindings[1:]),
            key=lambda item: str(item.semantic_ref),
        )),
    )
    assert "SEMANTIC_BINDING_KIND_INVALID" in semantic_snapshot.validate()

    bad_scope = replace(base, parameter_digests=((["anchor"], h("bad")), *base.parameter_digests[1:]))
    assert "OPEN_DOMAIN_SCOPE_PARAMETER_DIGEST_KEYS_INVALID" in bad_scope.validate()


def test_evidence_store_snapshot_adapter_preserves_verified_revoked_and_expired_states():
    from dataclasses import asdict
    from lcse_nextgen.eag_ps import digest
    from lcse_nextgen.evidence import ClaimRecord, EvidenceRecord, EvidenceVerification
    from lcse_nextgen.evidence_store import EvidenceStoreSnapshot

    claims = (
        ClaimRecord("claim:1", "subject:1", "predicate:active", "object:1", "scope:accounts", "sem:1"),
        ClaimRecord("claim:other", "subject:other", "predicate:active", "object:other", "scope:other", "sem:1"),
    )
    records = (
        EvidenceRecord(
            "evidence:active", "claim:1", "SUPPORTS", "source:active", "family:registry",
            "scope:accounts", "2026-12-01T00:00:00Z", {}, h("payload:active"),
            EvidenceVerification.VERIFIED,
        ),
        EvidenceRecord(
            "evidence:revoked", "claim:1", "SUPPORTS", "source:revoked", "family:registry",
            "scope:accounts", "2026-12-01T00:00:00Z", {}, h("payload:revoked"),
            EvidenceVerification.REVOKED,
        ),
        EvidenceRecord(
            "evidence:expired", "claim:1", "SUPPORTS", "source:expired", "family:invoice",
            "scope:accounts", "2026-12-01T00:00:00Z", {}, h("payload:expired"),
            EvidenceVerification.VERIFIED, "2026-12-20T00:00:00Z",
        ),
        EvidenceRecord(
            "evidence:invalid", "claim:1", "SUPPORTS", "source:invalid", "family:invoice",
            "scope:accounts", "2026-12-01T00:00:00Z", {}, h("payload:invalid"),
            EvidenceVerification.INVALID,
        ),
        EvidenceRecord(
            "evidence:other-scope", "claim:other", "SUPPORTS", "source:other", "family:other",
            "scope:other", "2026-12-01T00:00:00Z", {}, h("payload:other"),
            EvidenceVerification.VERIFIED,
        ),
    )
    source_body = {
        "claims": [asdict(claim) for claim in claims],
        "records": [asdict(record) for record in records],
        "verification_receipts": [],
    }
    source_snapshot = EvidenceStoreSnapshot(
        claims, records, (), digest(source_body), "2026-12-21T00:00:00Z",
    )
    domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        source_snapshot, claim_id="claim:1", scope_id="scope:accounts",
    )
    assert domain.validate() == ()
    assert {item.evidence_ref: item.status for item in domain.entries} == {
        "evidence:active": "ACTIVE",
        "evidence:revoked": "REVOKED",
        "evidence:expired": "EXPIRED",
        "evidence:invalid": "INVALID",
    }
    assert domain.snapshot_ref.startswith("evidence-projection-sha256:")
    assert len(domain.entries) == 4
    unfiltered = EvidenceDomainSnapshot.from_evidence_store_snapshot(source_snapshot)
    assert len(unfiltered.entries) == 5

    unrelated = EvidenceRecord(
        "evidence:other-2", "claim:other", "SUPPORTS", "source:other-2", "family:other",
        "scope:other", "2026-12-01T00:00:00Z", {}, h("payload:other-2"),
        EvidenceVerification.VERIFIED,
    )
    extended_records = records + (unrelated,)
    extended_body = {
        "claims": [asdict(claim) for claim in claims],
        "records": [asdict(record) for record in extended_records],
        "verification_receipts": [],
    }
    extended_snapshot = EvidenceStoreSnapshot(
        claims, extended_records, (), digest(extended_body), "2026-12-21T00:00:00Z",
    )
    extended_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        extended_snapshot, claim_id="claim:1", scope_id="scope:accounts",
    )
    assert extended_domain.snapshot_ref == domain.snapshot_ref


def test_evidence_store_snapshot_adapter_rejects_tampered_source_digest():
    from dataclasses import asdict
    from lcse_nextgen.evidence import EvidenceRecord, EvidenceVerification
    from lcse_nextgen.evidence_store import EvidenceStoreSnapshot

    record = EvidenceRecord(
        "evidence:1", "claim:1", "SUPPORTS", "source:1", "family:1", "scope:1",
        "2026-12-01T00:00:00Z", {}, h("payload"), EvidenceVerification.VERIFIED,
    )
    snapshot = EvidenceStoreSnapshot(
        (), (record,), (), "0" * 64, "2026-12-21T00:00:00Z",
    )
    with pytest.raises(ValueError, match="EVIDENCE_DOMAIN_SOURCE_SNAPSHOT_DIGEST_MISMATCH"):
        EvidenceDomainSnapshot.from_evidence_store_snapshot(snapshot)


def test_object_domain_adapter_binds_canonical_ngm_structure_snapshots():
    from lcse_nextgen.model import StructureRef, StructureSnapshot, StructuralInformation

    first = StructureSnapshot(
        StructureRef("structure:a", "Account", "scope:accounts", 1, "identity:account"),
        information=StructuralInformation(boundary={"tenant": "acme"}),
        evidence_refs=("evidence:1",),
        lineage=("lineage:root",),
        state_hash=h("state:a"),
    )
    second = StructureSnapshot(
        StructureRef("structure:b", "Account", "scope:accounts", 2, "identity:account"),
        information=StructuralInformation(boundary={"tenant": "acme", "active": True}),
        evidence_refs=("evidence:2",),
        state_hash=h("state:b"),
    )
    forward = ObjectDomainSnapshot.from_structure_snapshots(
        (first, second), inclusion_rule_ref="objects:accounts",
    )
    reverse = ObjectDomainSnapshot.from_structure_snapshots(
        (second, first), inclusion_rule_ref="objects:accounts",
    )
    assert forward.validate() == ()
    assert forward.snapshot_digest == reverse.snapshot_digest
    assert forward.source_scope_id == "scope:accounts"
    assert tuple(entry.object_ref for entry in forward.entries) == (
        "structure:a", "structure:b",
    )
    assert forward.entries[0].source_refs == ("evidence:1", "lineage:root")


def test_object_domain_adapter_rejects_mixed_scopes_and_malformed_sources():
    from dataclasses import replace
    from lcse_nextgen.model import StructureRef, StructureSnapshot

    one = StructureSnapshot(
        StructureRef("structure:a", "Account", "scope:a", 1, "identity:account"),
    )
    other_scope = StructureSnapshot(
        StructureRef("structure:b", "Account", "scope:b", 1, "identity:account"),
    )
    with pytest.raises(ValueError, match="OBJECT_DOMAIN_STRUCTURE_SCOPE_MISMATCH"):
        ObjectDomainSnapshot.from_structure_snapshots(
            (one, other_scope), inclusion_rule_ref="objects:all",
        )
    malformed = replace(one, evidence_refs=["not-a-tuple"])
    with pytest.raises(ValueError, match="OBJECT_DOMAIN_STRUCTURE_SOURCE_REFS_INVALID"):
        ObjectDomainSnapshot.from_structure_snapshots(
            (malformed,), inclusion_rule_ref="objects:all",
        )


def test_scope_can_bind_a_closed_set_of_related_relation_claims():
    base = make_scope()
    edge_claim = "claim:edge:owns:a:b"
    edge_evidence = EvidenceDomainEntry(
        "evidence:edge:a:b", "source:registry", h("edge:a:b"),
        "ACTIVE", "2026-12-01T00:00:00Z",
        claim_ref=edge_claim, scope_ref="scope:accounts",
    )
    scoped = make_scope(
        related_claim_refs=(edge_claim,),
        evidence_entries=(*base.evidence_domain.entries, edge_evidence),
    )
    assert scoped.validate() == ()
    assert scoped.claim_refs == ("claim:accounts", edge_claim)
    assert scoped.scope_digest != base.scope_digest
    assert scoped.to_local_scope().claim_refs == scoped.claim_refs

    expanded_claim = "claim:edge:owns:b:a"
    expanded_evidence = EvidenceDomainEntry(
        "evidence:edge:b:a", "source:registry", h("edge:b:a"),
        "ACTIVE", "2026-12-01T00:00:00Z",
        claim_ref=expanded_claim, scope_ref="scope:accounts",
    )
    expanded = make_scope(
        version="2",
        related_claim_refs=tuple(sorted((edge_claim, expanded_claim))),
        evidence_entries=(*base.evidence_domain.entries, edge_evidence, expanded_evidence),
    )
    delta = ScopeExpansionDelta.between(scoped, expanded)
    assert delta.related_claims_changed is True
    assert delta.validate_against(scoped) == ()
    assert expanded_claim in delta.to_locality_delta(scoped).changed_dependency_refs
    forged = replace(delta, related_claims_changed=False)
    assert forged.validate_against(scoped) == ("OPEN_DOMAIN_SCOPE_DELTA_NOT_REPRODUCIBLE",)


def test_evidence_domain_projects_multiple_claims_without_cross_scope_leakage():
    now = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    verifier = HMACEvidenceVerifier(b"relation-evidence-key-32-bytes-minimum!!", "relation-verifier:v1")
    claims = (
        ClaimRecord("claim:accounts", "target:account", "identity:account", "frame:v1",
                    "scope:accounts", "sem:v1"),
        ClaimRecord("claim:edge:owns:a:b", "object:a", "relation:owns", "object:b",
                    "scope:accounts", "sem:v1"),
        ClaimRecord("claim:other-scope", "object:a", "relation:owns", "object:b",
                    "scope:other", "sem:v1"),
    )
    records = (
        EvidenceRecord(
            "evidence:frame", "claim:accounts", "SUPPORTS", "source:frame",
            "source-family:registry", "scope:accounts",
            (now - timedelta(minutes=5)).isoformat(), {"frame": "v1"},
            digest({"frame": "v1"}), EvidenceVerification.VERIFIED,
        ),
        EvidenceRecord(
            "evidence:edge", "claim:edge:owns:a:b", "SUPPORTS", "source:edge",
            "source-family:registry", "scope:accounts",
            (now - timedelta(minutes=5)).isoformat(), {"edge": ["object:a", "object:b"]},
            digest({"edge": ["object:a", "object:b"]}), EvidenceVerification.VERIFIED,
        ),
        EvidenceRecord(
            "evidence:other", "claim:other-scope", "SUPPORTS", "source:other",
            "source-family:registry", "scope:other",
            (now - timedelta(minutes=5)).isoformat(), {"edge": ["object:a", "object:b"]},
            digest({"edge": ["object:a", "object:b"]}), EvidenceVerification.VERIFIED,
        ),
    )
    receipts = tuple(
        verifier.sign(record, verified_at=(now - timedelta(minutes=1)).isoformat(),
                      expires_at=(now + timedelta(hours=1)).isoformat())
        for record in records
    )
    body = {
        "claims": [asdict(item) for item in claims],
        "records": [asdict(item) for item in records],
        "verification_receipts": [asdict(item) for item in receipts],
    }
    snapshot = SimpleNamespace(
        claims=claims, records=records, verification_receipts=receipts,
        snapshot_digest=digest(body), created_at=now.isoformat(),
    )
    projection = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        snapshot,
        claim_ids=("claim:accounts", "claim:edge:owns:a:b"),
        scope_id="scope:accounts",
    )
    assert {item.claim_ref for item in projection.entries} == {
        "claim:accounts", "claim:edge:owns:a:b",
    }
    assert {item.evidence_ref for item in projection.entries} == {
        "evidence:frame", "evidence:edge",
    }


def test_relation_constraints_are_scope_bound_and_invalidate_dependent_proofs():
    from lcse_nextgen.locality import (
        LocalProofRecord, ProofKind, ProofImpactKind, assess_proof_impact,
    )
    required = RelationConstraint(
        "constraint:owns-required", "relation:owns",
        RelationConstraintKind.EDGE_REQUIRED, "object:a", "object:b",
    )
    previous = make_scope(relation_constraints=(required,))
    assert previous.validate() == ()
    local_previous = previous.to_local_scope()
    assert local_previous.relation_constraints_digest == previous.relation_constraints_digest

    forbidden = replace(required, kind=RelationConstraintKind.EDGE_FORBIDDEN)
    expanded = make_scope(version="2", relation_constraints=(forbidden,))
    delta = ScopeExpansionDelta.between(previous, expanded)
    assert delta.validate_against(previous) == ()
    assert delta.relation_constraints_changed
    local_delta = delta.to_locality_delta(previous)
    assert "constraint:owns-required" in local_delta.changed_dependency_refs

    proof = LocalProofRecord(
        "proof:owns", local_previous, ProofKind.INSTANCE,
        ("constraint:owns-required",), ("evidence:1",), (),
        h("proof:owns:certificate"), "checker:1",
    )
    impact = assess_proof_impact(proof, local_delta)
    assert impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert "RELATION_CONSTRAINTS_CHANGED" in impact.invalidation_reasons


def test_open_domain_scope_rejects_relation_constraints_outside_declared_domains():
    bad_relation = RelationConstraint(
        "constraint:bad-relation", "relation:missing",
        RelationConstraintKind.EDGE_REQUIRED, "object:a", "object:b",
    )
    bad_endpoint = RelationConstraint(
        "constraint:bad-endpoint", "relation:owns",
        RelationConstraintKind.EDGE_REQUIRED, "object:outside", "object:b",
    )
    assert "RELATION_CONSTRAINT_RELATION_OUT_OF_SCOPE" in make_scope(
        relation_constraints=(bad_relation,),
    ).validate()
    assert "RELATION_CONSTRAINT_EDGE_ENDPOINT_OUT_OF_SCOPE" in make_scope(
        relation_constraints=(bad_endpoint,),
    ).validate()


def test_relation_constraints_survive_scope_journal_payload_roundtrip():
    from lcse_nextgen.open_domain import _scope_snapshot_from_payload, _to_jsonable
    constraint = RelationConstraint(
        "constraint:owns-roundtrip", "relation:owns",
        RelationConstraintKind.EDGE_REQUIRED, "object:a", "object:b",
    )
    scope = make_scope(relation_constraints=(constraint,))
    restored = _scope_snapshot_from_payload(_to_jsonable(scope))
    assert restored == scope
    assert restored.scope_digest == scope.scope_digest



def test_object_domain_defaults_to_open_and_never_infers_closure_from_finite_entries():
    snapshot=make_scope().object_domain
    assert snapshot.closure_status is ObjectDomainClosureStatus.OPEN
    assert not snapshot.is_closed_proven
    assert snapshot.closure_certificate_ref==""
    assert snapshot.validate()==()


def test_object_domain_closed_universe_requires_explicit_closure_certificate():
    snapshot=make_scope().object_domain
    invalid=replace(snapshot,closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN)
    assert "OBJECT_DOMAIN_CLOSURE_CERTIFICATE_REQUIRED" in invalid.validate()

    closed=replace(snapshot,closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
        closure_certificate_ref="proof:object-domain-closure")
    assert closed.validate()==()
    assert closed.is_closed_proven
    assert closed.closure_basis_digest==snapshot.closure_basis_digest
    assert closed.snapshot_digest!=snapshot.snapshot_digest


def test_object_domain_rejects_closure_certificate_without_closed_status():
    snapshot=make_scope().object_domain
    invalid=replace(snapshot,closure_certificate_ref="proof:closure")
    assert "OBJECT_DOMAIN_CLOSURE_CERTIFICATE_UNEXPECTED" in invalid.validate()



def test_object_domain_closure_status_roundtrips_through_json_payload():
    snapshot=make_scope().object_domain
    payload=json.loads(json.dumps(asdict(snapshot)))
    payload["entries"]=snapshot.entries
    payload["exclusion_rule_refs"]=snapshot.exclusion_rule_refs
    restored=ObjectDomainSnapshot(**payload)
    assert restored.closure_status is ObjectDomainClosureStatus.OPEN
    assert restored.validate()==()



def test_open_domain_scope_binds_ecological_relation_to_proof_target_assignment():
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationKind,EcologicalRelationConstraintElementProofInput,
        EcologicalRelationProofInputs,
        build_ecological_relation_constraint,resolve_ecological_relation_preconditions,
    )
    base_scope=make_scope(target_ref="object:a")
    base_scope=replace(
        base_scope, identity_lock_required=True,
        identity_target_refs=("object:a","object:b"),
    )
    base_scope, environment_boundary, rule_digest = with_environment_parameter(
        base_scope, "environment:1",
    )
    inputs=EcologicalRelationProofInputs(
        kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=("object:a","object:b"),
        participant_p_id_proof_refs=("proof:P-id-a","proof:P-id-b"),
        participant_independence_proof_refs=("proof:ind-a","proof:ind-b"),
        target_independence_proof_refs=("proof:target-ind-a","proof:target-ind-b"),
        relation_constraint_proof_refs=("proof:Rsn-a-b",),
        relation_constraint_element_bindings=(
            EcologicalRelationConstraintElementProofInput(
                "constraint-element:a-b", "proof:Rsn-a-b",
                "proof:Rsn-minimal-a-b", "proof:Rsn-nonsubstitute-a-b",
            ),
        ),
        scope_digest=base_scope.relation_basis_digest,
        evidence_snapshot_digest=base_scope.evidence_domain.snapshot_digest,
        domain_rule_snapshot_digest=rule_digest,
        parameter_boundary_digest=environment_boundary.boundary_digest,
        environment_parameter_ref="environment:1",
        environment_parameter_proof_ref="proof:environment-parameter-anchor",
        environment_parameter_boundary=environment_boundary,
        source_core_preservation_proof_ref="proof:core-preserved",
        source_non_alienation_proof_ref="proof:not-alienated",
        transition_necessity_proof_refs=("proof:denial-collapses-source",),
    )
    preconditions=resolve_ecological_relation_preconditions(inputs)
    constraint=build_ecological_relation_constraint(
        preconditions,constraint_ref="constraint:ecological:1",
        relation_ref="relation:owns",participant_refs=("object:a","object:b"),
        proof_target_contract_ref="contract:ecological:1",
    )
    scope=replace(base_scope,target_contract_ref="contract:ecological:1",
        relation_constraints=(constraint,), identity_lock_required=True,
        identity_target_refs=("object:a","object:b"))
    assert scope.validate()==()
    assert scope.relation_basis_digest==base_scope.relation_basis_digest
    assert scope.relation_constraints_digest==preconditions.proof_target_assignment_digest
    local_scope=scope.to_local_scope()
    assert local_scope.relation_constraints_digest==preconditions.proof_target_assignment_digest
    assert set(preconditions.required_proof_refs).issubset(set(local_scope.assumptions))


def test_ecological_relation_scope_constraint_roundtrips_from_persisted_payload():
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationKind,EcologicalRelationConstraintElementProofInputV2,
        EcologicalRelationProofInputs,
        build_ecological_relation_constraint,resolve_ecological_relation_preconditions,
    )
    from lcse_nextgen.open_domain import _scope_snapshot_from_payload
    base_scope=make_scope(target_ref="object:a")
    base_scope=replace(
        base_scope, identity_lock_required=True,
        identity_target_refs=("object:a","object:b"),
    )
    base_scope, environment_boundary, rule_digest = with_environment_parameter(
        base_scope, "environment:1",
    )
    inputs=EcologicalRelationProofInputs(
        kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        relation_ref="relation:owns",
        participant_refs=("object:a","object:b"),
        participant_p_id_proof_refs=("proof:P-id-a","proof:P-id-b"),
        participant_independence_proof_refs=("proof:ind-a","proof:ind-b"),
        target_independence_proof_refs=("proof:target-ind-a","proof:target-ind-b"),
        relation_constraint_proof_refs=("proof:Rsn-a-b",),
        relation_constraint_element_bindings=(
            EcologicalRelationConstraintElementProofInputV2.create(
                relation_ref="relation:owns",
                constraint_ref="constraint:element:a-b",
                constraint_rule_ref="rule:lcse.r01.element.alpha",
                constraint_rule_version="1.0.0",
                constraint_rule_digest="1" * 64,
                participant_projection_digests=(
                    ("object:a", "2" * 64),
                    ("object:b", "3" * 64),
                ),
                source_boundary_bindings=(
                    ("object:a", "predicate:boundary:a"),
                    ("object:b", "predicate:boundary:b"),
                ),
                constraint_proof_ref="proof:Rsn-a-b",
                minimality_proof_ref="proof:Rsn-minimal-a-b",
                non_substitution_proof_ref="proof:Rsn-nonsubstitute-a-b",
                candidate_language_digest="4" * 64,
                counterfactual_scope_digest="5" * 64,
                counterfactual_evidence_snapshot_digest="6" * 64,
                counterfactual_object_domain_digest="7" * 64,
                counterfactual_relation_constraint_basis_digest="8" * 64,
                remaining_element_refs=(),
                ca_participant_refs=("object:a",),
                p_id_denial_proof_refs=("proof:denial:a",),
                substitute_candidate_refs=(),
                p_id_denial_subject_bindings=(("proof:denial:a", "object:a"),),
            ),
        ),
        scope_digest=base_scope.relation_basis_digest,
        evidence_snapshot_digest=base_scope.evidence_domain.snapshot_digest,
        domain_rule_snapshot_digest=rule_digest,
        parameter_boundary_digest=environment_boundary.boundary_digest,
        environment_parameter_ref="environment:1",
        environment_parameter_proof_ref="proof:environment-parameter-anchor",
        environment_parameter_boundary=environment_boundary,
        source_core_preservation_proof_ref="proof:core-preserved",
        source_non_alienation_proof_ref="proof:not-alienated",
        transition_necessity_proof_refs=("proof:denial-collapses-source",),
    )
    preconditions=resolve_ecological_relation_preconditions(inputs)
    assert preconditions.status.value == "READY_FOR_PROOF_CHECK", preconditions.issues
    constraint=build_ecological_relation_constraint(
        preconditions,constraint_ref="constraint:ecological:1",
        relation_ref="relation:owns",participant_refs=("object:a","object:b"),
        proof_target_contract_ref="contract:ecological:1",
    )
    scope=replace(
        base_scope,
        target_contract_ref="contract:ecological:1",
        relation_constraints=(constraint,),
    )
    payload=json.loads(json.dumps(asdict(scope)))
    restored=_scope_snapshot_from_payload(payload)
    assert restored.validate()==()
    assert restored.scope_digest==scope.scope_digest
    assert restored.relation_constraints_digest==scope.relation_constraints_digest
    assert restored.relation_constraints[0]==constraint


def test_structural_scope_parameters_are_first_class_digest_bound_and_all_or_none():
    base = make_scope()
    assert base.validate() == ()
    assert base.digest_body()["structural_parameters"] == {
        "logic_layer_ref": "logic:structure-computation",
        "precision_ref": "precision:standard",
        "limiting_standard_ref": "limit:declared-local",
        "application_range_ref": "range:bounded-objects",
        "time_window_ref": "time-window:2026-12",
        "rank_ref": "rank:domain-local",
        "identity_lock_required": False,
        "identity_target_refs": (),
    }
    changed = replace(base, rank_ref="rank:domain-global")
    assert changed.validate() == ()
    assert changed.scope_digest != base.scope_digest

    partial = replace(base, logic_layer_ref="", rank_ref="")
    assert "OPEN_DOMAIN_STRUCTURAL_PARAMETERS_INCOMPLETE" in partial.validate()


def test_relation_scope_rejects_missing_first_class_structural_parameters():
    constraint = RelationConstraint(
        "constraint:owns-parameters", "relation:owns",
        RelationConstraintKind.EDGE_REQUIRED, "object:a", "object:b",
    )
    valid = make_scope(relation_constraints=(constraint,))
    assert valid.validate() == ()
    invalid = replace(valid, time_window_ref="")
    assert "OPEN_DOMAIN_STRUCTURAL_PARAMETERS_INCOMPLETE" in invalid.validate()
    assert "OPEN_DOMAIN_RELATION_STRUCTURAL_PARAMETERS_REQUIRED" in invalid.validate()


def test_structural_parameter_change_invalidates_old_scope_proofs():
    from lcse_nextgen.locality import (
        LocalProofRecord, ProofKind, ProofImpactKind, assess_proof_impact,
    )
    previous = make_scope()
    proof = LocalProofRecord(
        "proof:structure-identity", previous.to_local_scope(), ProofKind.INSTANCE,
        ("predicate:active",), ("evidence:1",), (),
        h("proof:structure-identity:certificate"), "checker:1",
    )
    changed = replace(previous, logic_layer_ref="logic:application-adaptation")
    delta = ScopeExpansionDelta.between(previous, changed)
    assert delta.parameters_changed
    local_delta = delta.to_locality_delta(previous)
    impact = assess_proof_impact(proof, local_delta)
    assert impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert "PRECONDITION_PARAMETER_SNAPSHOT_CHANGED" in impact.invalidation_reasons


def test_identity_lock_mode_is_digest_bound_and_invalidates_prior_scope_proofs():
    previous = make_scope()
    locked = replace(
        previous,
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:local",
        application_range_ref="range:local",
        time_window_ref="time-window:2026-12",
        rank_ref="rank:local",
        identity_lock_required=True,
    )
    delta = ScopeExpansionDelta.between(previous, locked)
    assert delta.parameters_changed
    assert previous.scope_digest != locked.scope_digest
    assert previous.to_local_scope().parameter_snapshot_digest != locked.to_local_scope().parameter_snapshot_digest


def test_ecological_relation_scope_requires_p_id_for_every_participant():
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationConstraint, EcologicalRelationKind,
        ecological_relation_assignment_digest,
    )
    constraint = EcologicalRelationConstraint(
        constraint_ref="constraint:ecological:owns",
        relation_ref="relation:owns",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=("object:a", "object:b"),
        relation_constraint_basis_digest=h("relation-basis"),
        proof_target_assignment_digest=ecological_relation_assignment_digest(
            EcologicalRelationKind.ENVIRONMENT_DERIVATION,
            h("relation-basis"), ("SOURCE_CORE_PRESERVED",),
            ("proof:p-id:object-a", "proof:p-id:object-b"),
        ),
        proof_target_contract_ref="contract:ecological-relation",
        proof_obligation_kinds=("SOURCE_CORE_PRESERVED",),
        required_proof_refs=("proof:p-id:object-a", "proof:p-id:object-b"),
    )
    base = make_scope(
        target_ref="object:a", relation_constraints=(constraint,),
    )
    missing_lock = replace(base, identity_target_refs=("object:a", "object:b"))
    assert "OPEN_DOMAIN_ECOLOGICAL_RELATION_P_ID_LOCK_REQUIRED" in missing_lock.validate()

    missing_participant = replace(
        base, identity_lock_required=True, identity_target_refs=("object:a",),
    )
    assert "OPEN_DOMAIN_ECOLOGICAL_RELATION_PARTICIPANT_P_ID_TARGETS_INCOMPLETE" in (
        missing_participant.validate()
    )

    complete = replace(
        base, identity_lock_required=True,
        identity_target_refs=("object:a", "object:b"),
    )
    assert complete.validate() == ()


def test_p_id_identity_scope_digest_binds_evidence_expiry_revocation_and_conflict():
    base = make_scope()
    target_ref = "object:a"
    original_digest = base.to_identity_local_scope(target_ref).scope_digest
    first = base.evidence_domain.entries[0]

    expired_entry = replace(
        first, status="EXPIRED", valid_to="2026-12-15T00:00:00Z",
    )
    expired_domain = replace(
        base.evidence_domain,
        entries=tuple(sorted(
            (expired_entry,) + base.evidence_domain.entries[1:],
            key=lambda item: item.evidence_ref,
        )),
    )
    expired_scope = replace(base, evidence_domain=expired_domain)
    assert expired_scope.validate() == ()
    assert expired_scope.to_identity_local_scope(target_ref).scope_digest != original_digest

    revoked_entry = replace(first, status="REVOKED")
    revoked_domain = replace(
        base.evidence_domain,
        entries=tuple(sorted(
            (revoked_entry,) + base.evidence_domain.entries[1:],
            key=lambda item: item.evidence_ref,
        )),
    )
    revoked_scope = replace(base, evidence_domain=revoked_domain)
    assert revoked_scope.validate() == ()
    assert revoked_scope.to_identity_local_scope(target_ref).scope_digest != original_digest

    conflict_entry = replace(first, status="CONFLICT")
    conflict_domain = replace(
        base.evidence_domain,
        entries=tuple(sorted(
            (conflict_entry,) + base.evidence_domain.entries[1:],
            key=lambda item: item.evidence_ref,
        )),
    )
    conflict_scope = replace(base, evidence_domain=conflict_domain)
    assert conflict_scope.validate() == ()
    assert conflict_scope.to_identity_local_scope(target_ref).scope_digest != original_digest


def test_relation_basis_and_p_id_scope_exclude_the_consuming_target_contract_digest():
    base = make_scope()
    original_relation_basis = base.relation_basis_digest
    original_identity_scope = base.to_identity_local_scope("object:a").scope_digest

    parameters = dict(base.parameter_digests)
    parameters["target_contract"] = h("new-relation-target-contract-content")
    expanded_target = replace(
        base,
        target_contract_ref="contract:relation:expanded",
        parameter_digests=tuple(sorted(parameters.items())),
    )

    assert expanded_target.validate() == ()
    assert expanded_target.relation_basis_digest == original_relation_basis
    assert (
        expanded_target.to_identity_local_scope("object:a").scope_digest
        == original_identity_scope
    )
    # The full scope still records the consuming target contract and changes,
    # while structural proof replay remains anchored to the same parameters.
    assert expanded_target.scope_digest != base.scope_digest
    assert (
        expanded_target.to_local_scope().parameter_snapshot_digest
        == base.to_local_scope().parameter_snapshot_digest
    )
    assert (
        expanded_target.to_local_scope().scope_digest
        != base.to_local_scope().scope_digest
    )



def test_preclassification_evidence_must_be_bound_to_frozen_evidence_axis():
    from lcse_nextgen.structure_preclassification import (
        CategoryLogicMode, CriterionMode, EcologicalMode, IdentityDynamicsMode,
        PreclassificationDimension, PreclassificationStatus, StructurePreclassification,
        StructurePreclassificationAssessment, TemporalBindingMode,
    )

    dimensions = (
        (PreclassificationDimension.CATEGORY_LOGIC, CategoryLogicMode.ORDINARY_A_NOT_A.value),
        (PreclassificationDimension.IDENTITY_DYNAMICS, IdentityDynamicsMode.STATIC.value),
        (PreclassificationDimension.TEMPORAL_BINDING, TemporalBindingMode.NON_TEMPORAL.value),
        (PreclassificationDimension.CRITERION_MODE, CriterionMode.CONVENTIONAL_STANDARD.value),
        (PreclassificationDimension.ECOLOGICAL_MODE, EcologicalMode.SINGLE_STRUCTURE.value),
    )

    def make_preclassification(evidence_ref):
        assessments = tuple(
            StructurePreclassificationAssessment(
                dimension, PreclassificationStatus.CLASSIFIED, value,
                reason_code="test-classification", evidence_refs=(evidence_ref,),
            )
            for dimension, value in dimensions
        )
        return StructurePreclassification.create(
            task_ref="task:accounts", scope_id="scope:accounts", claim_ref="claim:accounts",
            structure_refs=("object:a",), assessments=assessments,
        )

    base = make_scope(target_ref="object:a")
    bound_scope = replace(
        base, identity_lock_required=True, identity_target_refs=("object:a",),
        structure_preclassification=make_preclassification("evidence:1"),
    )
    assert bound_scope.validate() == ()

    unbound_scope = replace(
        base, identity_lock_required=True, identity_target_refs=("object:a",),
        structure_preclassification=make_preclassification("evidence:outside"),
    )
    assert "OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_EVIDENCE_OUTSIDE_SNAPSHOT" in unbound_scope.validate()



def test_application_closure_requires_verified_preclassification_when_scope_declares_it():
    from types import SimpleNamespace

    from lcse_nextgen.evidence import ClaimRecord
    from lcse_nextgen.open_domain import OpenDomainRequest, OpenDomainRunResult
    from lcse_nextgen.open_domain_application_closure import OpenDomainApplicationClosureAdapter
    from lcse_nextgen.structure_preclassification import (
        CategoryLogicMode, CriterionMode, EcologicalMode, IdentityDynamicsMode,
        PreclassificationDimension, PreclassificationStatus, StructurePreclassification,
        StructurePreclassificationAssessment, StructurePreclassificationEvaluationStatus,
        TemporalBindingMode,
    )

    dimensions = (
        (PreclassificationDimension.CATEGORY_LOGIC, CategoryLogicMode.ORDINARY_A_NOT_A.value),
        (PreclassificationDimension.IDENTITY_DYNAMICS, IdentityDynamicsMode.STATIC.value),
        (PreclassificationDimension.TEMPORAL_BINDING, TemporalBindingMode.NON_TEMPORAL.value),
        (PreclassificationDimension.CRITERION_MODE, CriterionMode.CONVENTIONAL_STANDARD.value),
        (PreclassificationDimension.ECOLOGICAL_MODE, EcologicalMode.SINGLE_STRUCTURE.value),
    )
    pre = StructurePreclassification.create(
        task_ref="task:accounts", scope_id="scope:accounts", claim_ref="claim:accounts",
        structure_refs=("object:a",),
        assessments=tuple(
            StructurePreclassificationAssessment(
                dimension, PreclassificationStatus.CLASSIFIED, value,
                reason_code="classified", evidence_refs=("evidence:1",),
            )
            for dimension, value in dimensions
        ),
    )
    scope = replace(
        make_scope(
            target_ref="object:a",
            target_contract_ref="proof-target-contract:" + "a" * 64,
        ),
        structure_preclassification=pre,
    )
    claim = ClaimRecord(
        "claim:accounts", "object:a", "predicate:active", "object:result",
        "scope:accounts", "sem:v1",
    )
    request = OpenDomainRequest(
        "request:accounts", claim, "scope:accounts", "resolve",
        scope_snapshot_ref="open-domain-scope-sha256:" + scope.scope_digest,
    )
    run = OpenDomainRunResult(
        "request:accounts", "claim:accounts", "scope:accounts", (
            SimpleNamespace(candidate_id="candidate:one", presentation_status="ADMISSIBLE",
                            evidence_value="TRUE", assessment_digest="e" * 64),
        ),
        "2026-12-26T00:00:00Z",
        evidence_snapshot_digest="b" * 64,
        input_scope_digest=scope.scope_digest,
    )
    contract = SimpleNamespace(
        contract_ref=scope.target_contract_ref,
        content_digest="a" * 64,
        required_proof_refs=(),
        required_identity_target_refs=(),
        required_assumption_refs=tuple(sorted(scope.assumptions)),
        validate=lambda: (),
    )
    adapter = OpenDomainApplicationClosureAdapter()
    unresolved = adapter.evaluate(request, scope, run, target_contract=contract)
    unresolved_by_ref = {item.obligation_ref: item for item in unresolved.obligations}
    assert unresolved_by_ref["structure-preclassification:verified-branch-plan"].status.value == "UNKNOWN"
    assert unresolved.application_closed
    assert not unresolved.deterministic_closed
    assert unresolved.bound_result.closure.status.value == "CLOSED_WITH_UNKNOWN"
    assert unresolved.presentation.status == "UNKNOWN_DEPENDENCIES_REMAIN"

    unknown_evaluation = SimpleNamespace(
        status=StructurePreclassificationEvaluationStatus.UNKNOWN,
        preclassification_digest=pre.preclassification_digest,
        result_digest="f" * 64,
        plan=None,
        verified_assessment_refs=(),
        verified_evidence_refs=(),
        verified_trigger_refs=(),
    )
    explicit_unknown = adapter.evaluate(
        request, scope, run, target_contract=contract,
        structure_preclassification_evaluation=unknown_evaluation,
    )
    explicit_unknown_by_ref = {
        item.obligation_ref: item for item in explicit_unknown.obligations
    }
    assert explicit_unknown_by_ref[
        "structure-preclassification:verified-branch-plan"
    ].status.value == "UNKNOWN"

    expected_refs = {
        "preclassification:" + item.dimension.value + ":" + item.value
        for item in pre.assessments
    }
    evaluation = SimpleNamespace(
        status=StructurePreclassificationEvaluationStatus.DETERMINATE,
        preclassification_digest=pre.preclassification_digest,
        result_digest="c" * 64,
        plan=SimpleNamespace(
            preclassification_digest=pre.preclassification_digest,
            plan_digest="d" * 64,
            trigger_refs=(),
        ),
        verified_assessment_refs=tuple(sorted(expected_refs)),
        verified_evidence_refs=("evidence:1",),
        verified_trigger_refs=(),
    )
    resolved = adapter.evaluate(
        request, scope, run, target_contract=contract,
        structure_preclassification_evaluation=evaluation,
    )
    resolved_by_ref = {item.obligation_ref: item for item in resolved.obligations}
    assert resolved_by_ref["structure-preclassification:verified-branch-plan"].status.value == "SATISFIED"
    assert resolved.deterministic_closed
