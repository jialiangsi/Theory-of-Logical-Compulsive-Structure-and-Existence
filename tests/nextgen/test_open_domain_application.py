import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from lcse_nextgen.evidence import ClaimRecord
from lcse_nextgen.open_domain import OpenDomainRequest, OpenDomainRunResult
from lcse_nextgen.open_domain_application import (
    AuthenticatedPrincipal, OpenDomainApplicationService, TenantContextProvider,
)
from lcse_nextgen.open_domain_scope import (
    EvidenceDomainEntry, EvidenceDomainSnapshot, ObjectDomainEntry, ObjectDomainSnapshot,
    OpenDomainScopeSnapshot, SemanticBinding, SemanticDomainSnapshot,
)
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.structure_preclassification import (
    CategoryLogicMode, CriterionMode, EcologicalMode, IdentityDynamicsMode,
    PreclassificationDimension, PreclassificationStatus,
    StructurePreclassification, StructurePreclassificationAssessment,
    StructurePreclassificationEvaluationResult, StructurePreclassificationEvaluationStatus,
    TemporalBindingMode,
)


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)


def principal(**overrides):
    values = {
        "subject_ref": "subject:alice",
        "tenant_ref": "tenant:alpha",
        "issuer_ref": "issuer:corp",
        "token_id": "token:abc123",
        "credential": "eyJhbGciOiJFZERTQSJ9.eyJzdWIiOiJhbGljZSJ9.signature",
        "capabilities": ("capability:open-domain:execute",),
        "issued_at": (NOW - timedelta(minutes=1)).isoformat(),
        "expires_at": (NOW + timedelta(minutes=10)).isoformat(),
    }
    values.update(overrides)
    return AuthenticatedPrincipal(**values)


def request(**overrides):
    claim = ClaimRecord(
        "claim:alpha", "subject:alpha", "predicate:valid", "object:alpha",
        "scope:alpha", "sem:1",
    )
    values = {
        "request_id": "untrusted-body-request-id",
        "claim": claim,
        "scope_id": claim.scope_id,
        "prompt": "Resolve this bounded claim",
        "max_candidates": 4,
        "scope_snapshot_ref": "open-domain-scope-sha256:" + scope_snapshot().scope_digest,
    }
    values.update(overrides)
    return OpenDomainRequest(**values)


class PrincipalVerifier:
    def __init__(self, valid=True):
        self.valid = valid
    def verify(self, principal, *, now):
        return self.valid


class ClaimAuthorizer:
    def __init__(self, allowed=True):
        self.allowed = allowed
        self.calls = []
    def authorize(self, principal, *, claim_id, scope_id, action, now):
        self.calls.append((principal.tenant_ref, claim_id, scope_id, action))
        return self.allowed


class RateLimiter:
    def __init__(self, allowed=True):
        self.allowed = allowed
        self.calls = []
    def allow(self, **kwargs):
        self.calls.append(kwargs)
        return self.allowed


def scope_snapshot():
    refs = {
        "anchor": "anchor:alpha", "target": "subject:alpha",
        "target_contract": "contract:alpha", "rule_snapshot": "rules:alpha",
        "precision": "precision:alpha", "observation_limit": "observation:alpha",
        "maximum_converged_boundary": "boundary:alpha", "resource_budget": "budget:alpha",
    }
    parameter_digests = tuple(sorted(
        (key, digest({"parameter": key, "ref": value}))
        for key, value in refs.items()
    ))
    return OpenDomainScopeSnapshot(
        tenant_ref="tenant:alpha", scope_id="scope:alpha", anchor_ref=refs["anchor"],
        target_ref=refs["target"], target_contract_ref=refs["target_contract"],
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
        evidence_domain=EvidenceDomainSnapshot("evidence:alpha", NOW.isoformat(), ()),
        rule_snapshot_ref=refs["rule_snapshot"], rule_version="1",
        assumptions=("assumption:bounded",),
        observation_limit_ref=refs["observation_limit"],
        maximum_converged_boundary_ref=refs["maximum_converged_boundary"],
        resource_budget_ref=refs["resource_budget"], parameter_digests=parameter_digests,
    )


class ScopeResolver:
    def __init__(self, snapshot=None):
        self.snapshot = snapshot or scope_snapshot()
        self.calls = []
    def resolve(self, principal, request, *, now):
        self.calls.append((principal.tenant_ref, request.request_id, now))
        return self.snapshot
    def verify(self, snapshot, principal, *, now):
        return (
            snapshot.tenant_ref == principal.tenant_ref
            and snapshot.scope_id == "scope:alpha"
            and snapshot.claim_ref == "claim:alpha"
        )
    def resolve_verified_target_contract(self, snapshot, principal, *, now):
        ref = snapshot.target_contract_ref
        return SimpleNamespace(
            contract_ref=ref,
            content_digest=ref.split(":", 1)[-1],
            required_proof_refs=(),
            required_identity_target_refs=tuple(sorted(
                snapshot.identity_target_refs or ((snapshot.target_ref,) if snapshot.identity_lock_required else ())
            )),
            required_assumption_refs=tuple(sorted(set(snapshot.assumptions).union(*(
                set(getattr(item, "required_proof_refs", ())) for item in snapshot.relation_constraints
            )))),
            validate=lambda: (),
        )


class Pipeline:
    def __init__(self, tenant_context):
        self.tenant_context = tenant_context
        self.calls = []
    def run_scoped(self, request, scope_snapshot, *, tenant_ref, proofs, now):
        self.calls.append((request, scope_snapshot, tenant_ref, proofs, now, self.tenant_context.current()))
        return SimpleNamespace(request_id=request.request_id)


def service(*, principal_valid=True, claim_allowed=True, quota_allowed=True, scope=None, preflight_resolver=None):
    tenant_context = TenantContextProvider()
    pipeline = Pipeline(tenant_context)
    authorizer = ClaimAuthorizer(claim_allowed)
    limiter = RateLimiter(quota_allowed)
    resolver = ScopeResolver(scope)
    app = OpenDomainApplicationService(
        pipeline, tenant_context, PrincipalVerifier(principal_valid),
        authorizer, limiter, scope_resolver=resolver, clock=lambda: NOW,
        structure_preclassification_preflight_resolver=preflight_resolver,
    )
    return app, tenant_context, pipeline, authorizer, limiter, resolver


def test_application_service_binds_authenticated_tenant_and_overrides_body_request_id():
    app, tenant_context, pipeline, authorizer, limiter, resolver = service()
    result = app.execute(
        principal(), request(), idempotency_key="idem:request-001",
    )
    assert result.request_id == "idem:request-001"
    normalized, resolved_scope, tenant_ref, proofs, executed_at, tenant = pipeline.calls[0]
    assert normalized.request_id == "idem:request-001"
    assert resolved_scope.scope_id == "scope:alpha"
    assert tenant_ref == "tenant:alpha"
    assert proofs == ()
    assert executed_at == NOW
    assert tenant == "tenant:alpha"
    assert resolver.calls == [("tenant:alpha", "idem:request-001", NOW)]
    assert authorizer.calls == [(
        "tenant:alpha", "claim:alpha", "scope:alpha", "open_domain:execute",
    )]
    assert limiter.calls[0]["cost"] == 4
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        tenant_context.current()


@pytest.mark.parametrize(
    "principal_value,valid,match",
    [
        (principal(capabilities=()), True, "OPEN_DOMAIN_CAPABILITY_REQUIRED"),
        (principal(expires_at=(NOW - timedelta(seconds=1)).isoformat()), True, "OPEN_DOMAIN_PRINCIPAL_INVALID"),
        (principal(), False, "OPEN_DOMAIN_PRINCIPAL_INVALID"),
    ],
)
def test_application_service_rejects_untrusted_or_unauthorized_principals(principal_value, valid, match):
    app, _, pipeline, _, _, _ = service(principal_valid=valid)
    with pytest.raises(PermissionError, match=match):
        app.execute(principal_value, request(), idempotency_key="idem:001")
    assert pipeline.calls == []


def test_application_service_rejects_cross_scope_claim_and_unauthorized_claim():
    app, _, pipeline, _, _, _ = service()
    with pytest.raises(ValueError, match="OPEN_DOMAIN_CLAIM_SCOPE_BINDING_INVALID"):
        app.execute(
            principal(), request(scope_id="scope:other"),
            idempotency_key="idem:001",
        )
    denied, _, denied_pipeline, _, _, _ = service(claim_allowed=False)
    with pytest.raises(PermissionError, match="OPEN_DOMAIN_CLAIM_ACCESS_DENIED"):
        denied.execute(principal(), request(), idempotency_key="idem:002")
    assert pipeline.calls == [] and denied_pipeline.calls == []


def test_application_service_enforces_tenant_quota_and_idempotency_key_shape():
    app, _, pipeline, _, _, _ = service(quota_allowed=False)
    with pytest.raises(RuntimeError, match="OPEN_DOMAIN_TENANT_QUOTA_EXCEEDED"):
        app.execute(principal(), request(), idempotency_key="idem:001")
    with pytest.raises(ValueError, match="OPEN_DOMAIN_IDEMPOTENCY_KEY_INVALID"):
        service()[0].execute(principal(), request(), idempotency_key="bad\nkey")
    assert pipeline.calls == []


def test_tenant_context_isolated_across_concurrent_async_tasks():
    provider = TenantContextProvider()

    async def work(tenant):
        with provider.bind(tenant):
            await asyncio.sleep(0)
            return provider.current()

    async def main():
        return await asyncio.gather(work("tenant:one"), work("tenant:two"))

    assert asyncio.run(main()) == ["tenant:one", "tenant:two"]
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        provider.current()


def test_tenant_context_is_reset_when_pipeline_raises():
    tenant_context = TenantContextProvider()

    class FailingPipeline:
        def run_scoped(self, request, scope_snapshot, *, tenant_ref, proofs, now):
            assert tenant_context.current() == "tenant:alpha"
            assert tenant_ref == "tenant:alpha"
            raise RuntimeError("pipeline failure")

    app = OpenDomainApplicationService(
        FailingPipeline(), tenant_context, PrincipalVerifier(),
        ClaimAuthorizer(), RateLimiter(), scope_resolver=ScopeResolver(), clock=lambda: NOW,
    )
    with pytest.raises(RuntimeError, match="pipeline failure"):
        app.execute(
            principal(), request(), idempotency_key="idem:failure",
        )
    with pytest.raises(RuntimeError, match="AUTHENTICATED_TENANT_CONTEXT_NOT_BOUND"):
        tenant_context.current()


def test_application_service_rejects_untrusted_or_cross_tenant_scope_snapshot():
    foreign_scope = replace(scope_snapshot(), tenant_ref="tenant:attacker")
    app, _, pipeline, _, _, _ = service(scope=foreign_scope)
    with pytest.raises(PermissionError, match="OPEN_DOMAIN_SCOPE_RESOLVER_BINDING_MISMATCH"):
        app.execute(principal(), request(), idempotency_key="idem:foreign-scope")
    assert pipeline.calls == []


def test_application_service_rejects_scope_resolver_without_trust_verifier():
    tenant_context = TenantContextProvider()
    pipeline = Pipeline(tenant_context)
    resolver = SimpleNamespace(resolve=lambda principal, request, *, now: scope_snapshot())
    with pytest.raises(ValueError, match="OPEN_DOMAIN_APPLICATION_SCOPE_RESOLVER_REQUIRED"):
        OpenDomainApplicationService(
            pipeline, tenant_context, PrincipalVerifier(), ClaimAuthorizer(), RateLimiter(),
            scope_resolver=resolver, clock=lambda: NOW,
        )

from types import SimpleNamespace

from lcse_nextgen.open_domain_application_closure import OpenDomainApplicationClosureAdapter
from lcse_nextgen.application_closure import ApplicationClosureStatus, OutsideScopePolicy


def _closure_scope():
    base = scope_snapshot()
    return replace(
        base,
        target_contract_ref="proof-target-contract:" + "c" * 64,
    )


def _closure_target_contract(scope, required_proof_refs=()):
    return SimpleNamespace(
        contract_ref=scope.target_contract_ref,
        content_digest=scope.target_contract_ref.split(":", 1)[-1],
        required_proof_refs=tuple(sorted(required_proof_refs)),
        required_identity_target_refs=tuple(sorted(
            scope.identity_target_refs or ((scope.target_ref,) if scope.identity_lock_required else ())
        )),
        required_assumption_refs=tuple(sorted(set(scope.assumptions).union(*(
            set(getattr(item, "required_proof_refs", ())) for item in scope.relation_constraints
        )))),
        validate=lambda: (),
    )


def _closure_run(scope, *, relation_value="NOT_REQUIRED", outside=False, candidates=True):
    candidate_items = (
        (SimpleNamespace(
            candidate_id="candidate:alpha",
            presentation_status="ADMISSIBLE",
            evidence_value="TRUE",
            assessment_digest="d" * 64,
        ),)
        if candidates else ()
    )
    return OpenDomainRunResult(
        request_id="idem:closure",
        claim_id="claim:alpha",
        scope_id=scope.scope_id,
        candidates=candidate_items,
        completed_at=NOW.isoformat(),
        evidence_snapshot_digest="e" * 64,
        input_scope_digest=scope.scope_digest,
        result_scope_digest=scope.scope_digest,
        overall_status="COMPLETED",
        relation_value=relation_value,
        scope_reduction_required=outside,
        proposed_scope_digest=("f" * 64 if outside else ""),
        identity_lock_status="NOT_REQUIRED",
    )


def test_open_domain_application_closure_uses_verified_local_frame_and_existing_runtime_outcomes():
    from lcse_nextgen.open_domain import OpenDomainRunResult

    scope = _closure_scope()
    request_value = request(
        request_id="idem:closure",
        scope_snapshot_ref="open-domain-scope-sha256:" + scope.scope_digest,
    )
    result = _closure_run(scope)
    closure = OpenDomainApplicationClosureAdapter().evaluate(
        request_value, scope, result, target_contract=_closure_target_contract(scope),
    )
    assert closure.application_closed
    assert closure.deterministic_closed
    assert not scope.object_domain.is_closed_proven
    assert closure.bound_result.closure.status is ApplicationClosureStatus.CLOSED_SUCCESS
    assert closure.manifest.scope_digest == scope.scope_digest
    assert closure.manifest.target_contract_digest == "c" * 64
    assert closure.presentation.deterministic_closure
    assert closure.result_digest and len(closure.result_digest) == 64


def test_open_domain_application_closure_preserves_unknown_required_relation_without_global_expansion():
    from lcse_nextgen.open_domain import OpenDomainRunResult
    from lcse_nextgen.open_domain_scope import SemanticBinding
    from lcse_nextgen.relation_constraints import RelationConstraint, RelationConstraintKind

    base = _closure_scope()
    objects = replace(
        base.object_domain,
        entries=base.object_domain.entries + (
            ObjectDomainEntry("subject:beta", "v1", "type:subject", digest({"subject": "beta"})),
        ),
    )
    semantics = replace(
        base.semantic_domain,
        bindings=tuple(sorted(
            base.semantic_domain.bindings + (
                SemanticBinding("relation:depends", "RELATION", "v1", digest({"relation": "depends"})),
            ), key=lambda item: item.semantic_ref,
        )),
    )
    scope = replace(
        base,
        object_domain=objects,
        semantic_domain=semantics,
        logic_layer_ref="logic:ontological",
        limiting_standard_ref="standard:local",
        application_range_ref="range:task",
        time_window_ref="time:non-temporal",
        rank_ref="rank:same",
        relation_constraints=(
            RelationConstraint(
                "constraint:depends", "relation:depends",
                RelationConstraintKind.EDGE_REQUIRED,
                "subject:alpha", "subject:beta",
            ),
        ),
    )
    request_value = request(
        request_id="idem:closure",
        scope_snapshot_ref="open-domain-scope-sha256:" + scope.scope_digest,
    )
    result = _closure_run(scope, relation_value="UNKNOWN", candidates=False)
    closure = OpenDomainApplicationClosureAdapter().evaluate(
        request_value, scope, result, target_contract=_closure_target_contract(scope),
    )
    assert closure.application_closed
    assert not closure.deterministic_closed
    assert closure.bound_result.closure.status is ApplicationClosureStatus.CLOSED_WITH_UNKNOWN
    assert closure.bound_result.closure.unknown_refs == ("presentation:canonical-result", "relation:constraint:depends")
    assert closure.manifest.scope_digest == scope.scope_digest


def test_open_domain_application_closure_reports_out_of_scope_and_can_request_expansion():
    scope = _closure_scope()
    request_value = request(
        request_id="idem:closure",
        scope_snapshot_ref="open-domain-scope-sha256:" + scope.scope_digest,
    )
    result = _closure_run(scope, outside=True, candidates=False)
    closure = OpenDomainApplicationClosureAdapter().evaluate(
        request_value, scope, result,
        outside_scope_policy=OutsideScopePolicy.REQUEST_SCOPE_EXPANSION,
        target_contract=_closure_target_contract(scope),
    )
    assert closure.application_closed
    assert closure.bound_result.disposition.value == "SCOPE_EXPANSION_REQUESTED"
    assert closure.bound_result.closure.status is ApplicationClosureStatus.CLOSED_OUT_OF_SCOPE
    assert closure.scope_expansion_request["base_scope_digest"] == scope.scope_digest


def test_authenticated_application_service_attaches_manifest_bound_local_closure():
    scope = _closure_scope()
    tenant_context = TenantContextProvider()

    class TypedPipeline:
        def run_scoped(self, request_value, scope_value, *, tenant_ref, proofs, now):
            assert tenant_context.current() == tenant_ref
            return _closure_run(scope_value)

    resolver = ScopeResolver(scope)
    app = OpenDomainApplicationService(
        TypedPipeline(), tenant_context, PrincipalVerifier(), ClaimAuthorizer(),
        RateLimiter(), scope_resolver=resolver, clock=lambda: NOW,
    )
    request_value = request(
        scope_snapshot_ref="open-domain-scope-sha256:" + scope.scope_digest,
    )
    result = app.execute(
        principal(), request_value, idempotency_key="idem:closure",
    )
    assert result.application_closure is not None
    assert result.application_closure.application_closed
    assert result.application_closure.deterministic_closed
    assert result.overall_status == "COMPLETED"


def test_required_target_contract_proof_is_not_silently_dropped_from_manifest():
    scope = _closure_scope()
    request_value = request(
        request_id="idem:closure",
        scope_snapshot_ref="open-domain-scope-sha256:" + scope.scope_digest,
    )
    result = _closure_run(scope)
    closure = OpenDomainApplicationClosureAdapter().evaluate(
        request_value, scope, result,
        target_contract=_closure_target_contract(scope, ("proof:required:alpha",)),
    )
    required = next(
        item for item in closure.obligations
        if item.obligation_ref == "proof:target-contract:proof:required:alpha"
    )
    assert required.status.value == "UNKNOWN"
    assert closure.application_closed
    assert not closure.deterministic_closed


def test_missing_verified_target_contract_proof_manifest_fails_closed():
    scope = _closure_scope()
    request_value = request(
        request_id="idem:closure",
        scope_snapshot_ref="open-domain-scope-sha256:" + scope.scope_digest,
    )
    result = _closure_run(scope)
    closure = OpenDomainApplicationClosureAdapter().evaluate(
        request_value, scope, result, target_contract=None,
    )
    assert not closure.deterministic_closed
    assert "proof:target-contract-proof-manifest" in closure.bound_result.closure.unknown_refs


from lcse_nextgen.structure_information_evaluator import (
    StructureInformationEvaluationResult, StructureInformationEvaluationStatus,
)
from lcse_nextgen.application_closure import ClosureDimension


def _structure_information_evaluation(status):
    return StructureInformationEvaluationResult(
        status, "1" * 64, "2" * 64, "3" * 64,
        unknown_refs=("axis:LOGIC_LEVEL_DIMENSION",)
        if status is StructureInformationEvaluationStatus.UNKNOWN else (),
    )


def test_task_required_structure_information_evaluation_is_a_first_class_closure_obligation():
    scope = _closure_scope()
    request_value = request(
        request_id="idem:closure",
        scope_snapshot_ref="open-domain-scope-sha256:" + scope.scope_digest,
    )
    closure = OpenDomainApplicationClosureAdapter().evaluate(
        request_value, scope, _closure_run(scope),
        target_contract=_closure_target_contract(scope),
        structure_information_evaluation=_structure_information_evaluation(
            StructureInformationEvaluationStatus.UNKNOWN,
        ),
    )
    obligation = next(
        item for item in closure.obligations
        if item.obligation_ref == "structure-information:task-relative-classification"
    )
    assert obligation.dimension is ClosureDimension.STRUCTURAL_INFORMATION
    assert obligation.status.value == "UNKNOWN"
    assert closure.application_closed
    assert not closure.deterministic_closed
    assert closure.structure_information_evaluation.status is StructureInformationEvaluationStatus.UNKNOWN


def test_authenticated_application_service_can_bind_task_relative_structure_information_evaluation():
    scope = _closure_scope()
    tenant_context = TenantContextProvider()
    evaluation = _structure_information_evaluation(StructureInformationEvaluationStatus.UNKNOWN)

    class TypedPipeline:
        def run_scoped(self, request_value, scope_value, *, tenant_ref, proofs, now):
            assert tenant_context.current() == tenant_ref
            return _closure_run(scope_value)

    app = OpenDomainApplicationService(
        TypedPipeline(), tenant_context, PrincipalVerifier(), ClaimAuthorizer(),
        RateLimiter(), scope_resolver=ScopeResolver(scope), clock=lambda: NOW,
        structure_information_evaluation_resolver=lambda request_value, scope_value, run_result: evaluation,
    )
    result = app.execute(
        principal(),
        request(scope_snapshot_ref="open-domain-scope-sha256:" + scope.scope_digest),
        idempotency_key="idem:closure",
    )
    assert result.application_closure.structure_information_evaluation == evaluation
    assert not result.application_closure.deterministic_closed
    assert result.application_closure.bound_result.closure.status is ApplicationClosureStatus.CLOSED_WITH_UNKNOWN



def test_external_manifest_verifier_is_bound_and_rejection_fails_closed():
    scope = _closure_scope()
    request_value = request(
        request_id="idem:closure",
        scope_snapshot_ref="open-domain-scope-sha256:" + scope.scope_digest,
    )
    adapter = OpenDomainApplicationClosureAdapter(
        manifest_verifier=lambda manifest: False,
        manifest_verifier_ref="checker:test-manifest-verifier/1.0",
    )
    closure = adapter.evaluate(
        request_value, scope, _closure_run(scope),
        target_contract=_closure_target_contract(scope),
    )
    assert "manifest-verifier:checker:test-manifest-verifier/1.0" in closure.manifest.source_bindings
    assert closure.bound_result.closure.status is ApplicationClosureStatus.INVALID_CONTRACT
    assert not closure.application_closed
    assert not closure.deterministic_closed



def test_unknown_structure_preclassification_blocks_pipeline_before_execution():
    dimensions = (
        (PreclassificationDimension.CATEGORY_LOGIC, CategoryLogicMode.ORDINARY_A_NOT_A.value),
        (PreclassificationDimension.IDENTITY_DYNAMICS, IdentityDynamicsMode.STATIC.value),
        (PreclassificationDimension.TEMPORAL_BINDING, TemporalBindingMode.NON_TEMPORAL.value),
        (PreclassificationDimension.CRITERION_MODE, CriterionMode.CONVENTIONAL_STANDARD.value),
        (PreclassificationDimension.ECOLOGICAL_MODE, EcologicalMode.SINGLE_STRUCTURE.value),
    )
    assessments = tuple(
        StructurePreclassificationAssessment(
            dimension, PreclassificationStatus.CLASSIFIED, value,
            reason_code="task-preflight-classification",
            evidence_refs=(f"evidence:{dimension.value.lower()}",),
        )
        for dimension, value in dimensions
    )
    preclassification = StructurePreclassification.create(
        task_ref="task:alpha", scope_id="scope:alpha", claim_ref="claim:alpha",
        structure_refs=("subject:alpha",), assessments=assessments,
    )
    evidence_entries = tuple(sorted((
        EvidenceDomainEntry(
            f"evidence:{dimension.value.lower()}", "source:alpha",
            digest({"evidence": dimension.value}), "ACTIVE",
            (NOW - timedelta(minutes=1)).isoformat(),
            claim_ref="claim:alpha", scope_ref="scope:alpha",
        )
        for dimension, _ in dimensions
    ), key=lambda item: item.evidence_ref))
    base = scope_snapshot()
    snapshot = replace(
        base,
        target_contract_ref="proof-target-contract:" + "c" * 64,
        evidence_domain=EvidenceDomainSnapshot(
            "evidence-snapshot:alpha", NOW.isoformat(), evidence_entries,
        ),
        structure_preclassification=preclassification,
    )
    blocked_evaluation = StructurePreclassificationEvaluationResult(
        StructurePreclassificationEvaluationStatus.UNKNOWN,
        preclassification.preclassification_digest,
        unknown_refs=("preclassification:category",),
    )
    app, _, pipeline, _, _, _ = service(
        scope=snapshot,
        preflight_resolver=lambda request_value, scope_value: blocked_evaluation,
    )
    request_value = replace(
        request(),
        scope_snapshot_ref="open-domain-scope-sha256:" + snapshot.scope_digest,
    )
    result = app.execute(principal(), request_value, idempotency_key="run:preflight-unknown")
    assert pipeline.calls == []
    assert result.overall_status == "PRECLASSIFICATION_UNKNOWN"
    assert result.application_closure is not None
    assert result.application_closure.structure_preclassification_evaluation == blocked_evaluation



def test_forged_determinate_preclassification_without_plan_cannot_enter_pipeline():
    dimensions = (
        (PreclassificationDimension.CATEGORY_LOGIC, CategoryLogicMode.ORDINARY_A_NOT_A.value),
        (PreclassificationDimension.IDENTITY_DYNAMICS, IdentityDynamicsMode.STATIC.value),
        (PreclassificationDimension.TEMPORAL_BINDING, TemporalBindingMode.NON_TEMPORAL.value),
        (PreclassificationDimension.CRITERION_MODE, CriterionMode.CONVENTIONAL_STANDARD.value),
        (PreclassificationDimension.ECOLOGICAL_MODE, EcologicalMode.SINGLE_STRUCTURE.value),
    )
    assessments = tuple(
        StructurePreclassificationAssessment(
            dimension, PreclassificationStatus.CLASSIFIED, value,
            reason_code="task-preflight-classification",
            evidence_refs=(f"evidence:{dimension.value.lower()}",),
        )
        for dimension, value in dimensions
    )
    preclassification = StructurePreclassification.create(
        task_ref="task:alpha", scope_id="scope:alpha", claim_ref="claim:alpha",
        structure_refs=("subject:alpha",), assessments=assessments,
    )
    evidence_entries = tuple(sorted((
        EvidenceDomainEntry(
            f"evidence:{dimension.value.lower()}", "source:alpha",
            digest({"evidence": dimension.value}), "ACTIVE",
            (NOW - timedelta(minutes=1)).isoformat(),
            claim_ref="claim:alpha", scope_ref="scope:alpha",
        )
        for dimension, _ in dimensions
    ), key=lambda item: item.evidence_ref))
    snapshot = replace(
        scope_snapshot(),
        target_contract_ref="proof-target-contract:" + "c" * 64,
        evidence_domain=EvidenceDomainSnapshot(
            "evidence-snapshot:alpha", NOW.isoformat(), evidence_entries,
        ),
        structure_preclassification=preclassification,
    )
    forged = StructurePreclassificationEvaluationResult(
        StructurePreclassificationEvaluationStatus.DETERMINATE,
        preclassification.preclassification_digest,
    )
    app, _, pipeline, _, _, _ = service(
        scope=snapshot,
        preflight_resolver=lambda request_value, scope_value: forged,
    )
    request_value = replace(
        request(),
        scope_snapshot_ref="open-domain-scope-sha256:" + snapshot.scope_digest,
    )
    with pytest.raises(
        PermissionError,
        match="OPEN_DOMAIN_STRUCTURE_PRECLASSIFICATION_PREFLIGHT_NOT_VERIFIED",
    ):
        app.execute(principal(), request_value, idempotency_key="run:preflight-forged")
    assert pipeline.calls == []



@pytest.mark.parametrize(
    "domain,target_type,predicate",
    (
        ("finance", "type:account", "account-owner"),
        ("logistics", "type:inventory-item", "stored-at"),
        ("workflow", "type:work-item", "depends-on"),
    ),
)
def test_task_local_closure_is_domain_agnostic_without_global_object_domain_closure(
    domain, target_type, predicate,
):
    from lcse_nextgen.open_domain_scope import SemanticBinding

    base = _closure_scope()
    tenant_ref = "tenant:" + domain
    scope_id = "scope:" + domain
    claim_id = "claim:" + domain
    target_ref = domain + ":object:1"
    target_contract_digest = digest({"domain": domain, "target": target_ref})
    object_domain = replace(
        base.object_domain,
        snapshot_ref="object-domain:" + domain,
        source_scope_id=scope_id,
        entries=(
            ObjectDomainEntry(
                target_ref, "v1", target_type,
                digest({"domain": domain, "target": target_ref, "type": target_type}),
            ),
        ),
    )
    semantic_domain = replace(
        base.semantic_domain,
        snapshot_ref="semantic-domain:" + domain,
        semantic_version=domain + ":semantic:v1",
        dsl_version=domain + ":dsl:v1",
        type_system_ref=domain + ":type-system:v1",
        precision_ref=domain + ":precision:v1",
        ruleset_ref=domain + ":rules:v1",
        bindings=(
            SemanticBinding(
                predicate, "PREDICATE", "v1",
                digest({"domain": domain, "predicate": predicate}),
            ),
        ),
    )
    refs = {
        "anchor": base.anchor_ref,
        "target": target_ref,
        "target_contract": "proof-target-contract:" + target_contract_digest,
        "rule_snapshot": base.rule_snapshot_ref,
        "precision": semantic_domain.precision_ref,
        "observation_limit": base.observation_limit_ref,
        "maximum_converged_boundary": base.maximum_converged_boundary_ref,
        "resource_budget": base.resource_budget_ref,
    }
    parameter_digests = tuple(sorted(
        (key, digest({"parameter": key, "ref": value}))
        for key, value in refs.items()
    ))
    scope = replace(
        base,
        tenant_ref=tenant_ref,
        scope_id=scope_id,
        claim_ref=claim_id,
        target_ref=target_ref,
        target_contract_ref="proof-target-contract:" + target_contract_digest,
        object_domain=object_domain,
        semantic_domain=semantic_domain,
        evidence_domain=replace(
            base.evidence_domain, snapshot_ref="evidence-domain:" + domain,
        ),
        parameter_digests=parameter_digests,
    )
    request_value = replace(
        request(
            request_id="idem:" + domain,
            scope_snapshot_ref="open-domain-scope-sha256:" + scope.scope_digest,
        ),
        scope_id=scope_id,
        claim=ClaimRecord(
            claim_id, target_ref, predicate, domain + ":value",
            scope_id, semantic_domain.semantic_version,
        ),
    )
    result = replace(
        _closure_run(scope),
        request_id=request_value.request_id,
        claim_id=claim_id,
        scope_id=scope_id,
    )
    closure = OpenDomainApplicationClosureAdapter().evaluate(
        request_value, scope, result,
        target_contract=_closure_target_contract(scope),
    )
    assert closure.application_closed
    assert closure.deterministic_closed
    assert closure.manifest.scope_id == scope_id
    assert closure.manifest.scope_digest == scope.scope_digest
    assert closure.presentation.deterministic_closure
    assert not scope.object_domain.is_closed_proven
