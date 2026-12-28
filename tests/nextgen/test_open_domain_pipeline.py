from dataclasses import replace
from types import SimpleNamespace

import pytest
from datetime import datetime, timedelta, timezone

from lcse_nextgen import (
    CandidateFormalReceipt, CandidateState, CheckStatus, ClaimRecord,
    EvidenceRecord, EvidenceVerification, EvidenceBundle, FourValue,
    HMACEvidenceVerifier, HMACCandidateFormalVerifier, OpenDomainPipeline, CandidateRegistry,
    OpenDomainRequest, SemanticCandidate, SQLiteCandidateStore, SQLiteEvidenceStore,
    EvidenceDomainSnapshot, ObjectDomainClosureStatus, ObjectDomainEntry,
    ObjectDomainSnapshot, OpenDomainScopeSnapshot,
    SemanticBinding, SemanticDomainSnapshot,
)
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import HMACEvidenceRevocationVerifier
from lcse_nextgen.locality_store import SQLiteLocalScopeStore
from lcse_nextgen.relation_constraints import RelationConstraint, RelationConstraintKind
from lcse_nextgen.relation_semantics import (
    EcologicalEnvironmentParameterBoundaryV1,
    EcologicalRelationKind,EcologicalRelationConstraintElementProofInput,
        EcologicalRelationProofInputs,
    build_ecological_relation_constraint,build_ecological_relation_proof_target_contract,
    resolve_ecological_relation_preconditions,
)
from lcse_nextgen.proof_target_contract import HMACProofTargetContractAuthority

NOW = datetime.now(timezone.utc)
CLAIM = ClaimRecord("claim:pipeline", "entity:pipeline", "predicate:active", "true", "scope:pipeline", "sem:1")
EVIDENCE_VERIFIER = HMACEvidenceVerifier(b"pipeline-evidence-key-with-at-least-32-bytes!!", "pipeline-evidence:v1")
FORMAL_VERIFIER = HMACCandidateFormalVerifier(b"pipeline-formal-key-with-at-least-32-bytes!!", "pipeline-formal:v1")

class FakeGenerator:
    def __init__(self, candidate):
        self.candidate = candidate
        self.calls = 0
    def generate(self, request):
        self.calls += 1
        return (self.candidate,)

class FakeEvidenceProvider:
    def __init__(self, bundles):
        self.bundles = bundles
    def collect(self, candidate, claim, *, now):
        return self.bundles

class FakeFormalChecker:
    def __init__(self, statuses):
        self.statuses = list(statuses)
        self.calls = 0
    def assess(self, candidate, *, scope_id, now):
        self.calls += 1
        status = self.statuses.pop(0)
        return FORMAL_VERIFIER.sign(candidate, scope_id=scope_id, status=status,
            checked_at=now.isoformat(), expires_at=(now+timedelta(hours=1)).isoformat())



class MemoryRunStore:
    transitions = {
        "PREPARED": {"GENERATED", "IDENTITY_BLOCKED", "IDENTITY_RENEWAL_PENDING"},
        "IDENTITY_RENEWAL_PENDING": {"PREPARED"},
        "GENERATED": {"EVIDENCE_PREPARED"},
        "EVIDENCE_PREPARED": {"EVIDENCE_APPENDED"},
        "EVIDENCE_APPENDED": {"ADMISSION_COMPLETE"},
        "ADMISSION_COMPLETE": {"SCOPE_PLANNED", "COMPLETED"},
        "SCOPE_PLANNED": {"SCOPE_COMMITTED"},
        "SCOPE_COMMITTED": {"COMPLETED"},
        "COMPLETED": set(),
        "IDENTITY_BLOCKED": set(),
    }

    def __init__(self):
        self.records = {}

    def begin(
        self, run_id, scope_id, request_digest, *,
        input_scope_snapshot=None, now=None,
    ):
        payload = {}
        if input_scope_snapshot is not None:
            from lcse_nextgen.open_domain import _to_jsonable
            payload = {
                "input_scope_snapshot": _to_jsonable(input_scope_snapshot),
                "input_scope_snapshot_digest": input_scope_snapshot.scope_digest,
            }
        record = self.records.get(run_id)
        if record is not None:
            if (
                record.scope_id != scope_id
                or record.request_digest != request_digest
                or (
                    input_scope_snapshot is not None
                    and (
                        record.payload.get("input_scope_snapshot") != payload.get("input_scope_snapshot")
                        or record.payload.get("input_scope_snapshot_digest")
                            != payload.get("input_scope_snapshot_digest")
                    )
                )
            ):
                raise ValueError("OPEN_DOMAIN_RUN_IDEMPOTENCY_CONFLICT")
            return record
        record = SimpleNamespace(
            run_id=run_id, scope_id=scope_id, request_digest=request_digest,
            state="PREPARED", version=1, payload=payload,
            created_at=(now or NOW).isoformat(),
        )
        self.records[run_id] = record
        return record

    def get(self, run_id):
        return self.records.get(run_id)

    def advance(self, run_id, *, expected_version, new_state, payload_delta, now=None):
        record = self.records[run_id]
        if record.state == new_state:
            if all(record.payload.get(k) == v for k, v in payload_delta.items()):
                return record
            raise ValueError("OPEN_DOMAIN_RUN_STATE_PAYLOAD_CONFLICT")
        if record.version != expected_version:
            raise ValueError("OPEN_DOMAIN_RUN_STALE_VERSION")
        if new_state not in self.transitions[record.state]:
            raise ValueError("OPEN_DOMAIN_RUN_TRANSITION_INVALID")
        for key, value in payload_delta.items():
            if key in record.payload and record.payload[key] != value:
                raise ValueError("OPEN_DOMAIN_RUN_PAYLOAD_IMMUTABLE_CONFLICT")
        record.payload.update(dict(payload_delta))
        record.state = new_state
        record.version += 1
        return record

    def verify_integrity(self):
        return True


def make_candidate():
    return SemanticCandidate("candidate:pipeline", "RELATION", {"predicate":"active"},
        (), "generator:test", "1.0", CLAIM.scope_id)

def make_bundle():
    payload = {"assertion":"active"}
    record = EvidenceRecord("evidence:pipeline", CLAIM.claim_id, "SUPPORTS",
        "source:pipeline", "family:pipeline", CLAIM.scope_id, (NOW-timedelta(minutes=1)).isoformat(),
        payload, digest(payload), EvidenceVerification.VERIFIED,
        (NOW+timedelta(hours=1)).isoformat(), ("source-doc:pipeline",))
    receipt = EVIDENCE_VERIFIER.sign(record, verified_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=(NOW+timedelta(hours=1)).isoformat())
    return EvidenceBundle(record, receipt)

def build_pipeline(tmp_path, statuses=(CheckStatus.PASS,), *, candidate=None, bundle=None,
                   identity_reducer=None, revocation_verifier=None):
    candidate = candidate or make_candidate()
    bundle = bundle or make_bundle()
    evidence_store = SQLiteEvidenceStore(
        tmp_path/"evidence.db", verifier=EVIDENCE_VERIFIER,
        revocation_verifier=revocation_verifier, tenant_ref="tenant:p",
    )
    candidate_store = SQLiteCandidateStore(tmp_path/"candidate.db",
        verifier=EVIDENCE_VERIFIER, formal_verifier=FORMAL_VERIFIER)
    checker = FakeFormalChecker(statuses)
    pipeline = OpenDomainPipeline(generator=FakeGenerator(candidate),
        evidence_provider=FakeEvidenceProvider((bundle,)), formal_checker=checker,
        evidence_store=evidence_store, candidate_store=candidate_store,
        identity_reducer=identity_reducer)
    return pipeline, evidence_store, candidate_store, checker

def request():
    return OpenDomainRequest("request:pipeline", CLAIM, CLAIM.scope_id,
        "determine whether the relation is supported", max_candidates=4)

def test_open_domain_pipeline_runs_generator_evidence_formal_and_candidate_admission(tmp_path):
    pipeline, evidence_store, candidate_store, _ = build_pipeline(tmp_path)
    result = pipeline.run(request(), now=NOW)
    assert result.evidence_snapshot_digest == evidence_store.snapshot().snapshot_digest
    assert len(result.candidates) == 1
    candidate = result.candidates[0]
    assert candidate.state is CandidateState.VALIDATED_WITHIN_SCOPE
    assert candidate.admissible and candidate.evidence_value == FourValue.TRUE.value
    assert candidate.evidence_snapshot_digest == result.evidence_snapshot_digest
    assert candidate_store.is_admissible("candidate:pipeline", now=NOW)

def test_open_domain_pipeline_resumes_unknown_formal_result_idempotently(tmp_path):
    pipeline, evidence_store, candidate_store, checker = build_pipeline(
        tmp_path, statuses=(CheckStatus.UNKNOWN, CheckStatus.PASS))
    first = pipeline.run(request(), now=NOW).candidates[0]
    assert first.state is CandidateState.UNRESOLVED and not first.admissible
    assert first.presentation_status == "UNKNOWN"
    second = pipeline.run(request(), now=NOW).candidates[0]
    assert second.state is CandidateState.VALIDATED_WITHIN_SCOPE and second.admissible
    assert checker.calls == 2
    assert candidate_store.get("candidate:pipeline").version == 4
    assert evidence_store.verify_integrity() and candidate_store.verify_integrity()

def test_open_domain_formal_failure_is_presented_as_invalid(tmp_path):
    pipeline, _evidence_store, _candidate_store, _checker = build_pipeline(
        tmp_path, statuses=(CheckStatus.FAIL,),
    )
    result = pipeline.run(request(), now=NOW).candidates[0]
    assert result.state is CandidateState.REJECTED
    assert result.reason == "FORMAL_CHECK_FAILED"
    assert result.presentation_status == "INVALID"
    assert result.admissible is False


def test_open_domain_pipeline_never_admits_invalid_evidence_receipt(tmp_path):
    bundle = make_bundle()
    bad_bundle = EvidenceBundle(bundle.record, replace(bundle.receipt, signature="0"*64))
    pipeline, _evidence_store, candidate_store, _ = build_pipeline(tmp_path, bundle=bad_bundle)
    result = pipeline.run(request(), now=NOW).candidates[0]
    assert not result.admissible and result.state is CandidateState.UNRESOLVED
    assert "EVIDENCE_VERIFICATION_RECEIPT_INVALID" in result.errors[0]
    assert result.presentation_status == "INVALID"
    assert candidate_store.get("candidate:pipeline") is None


def test_open_domain_pipeline_enforces_request_candidate_budget_before_mutation(tmp_path):
    pipeline, evidence_store, candidate_store, checker = build_pipeline(tmp_path)
    too_small = replace(request(), max_candidates=0)
    try:
        pipeline.run(too_small, now=NOW)
    except ValueError as exc:
        assert "REQUEST_IDENTITY_OR_BUDGET_INVALID" in str(exc)
    else:
        raise AssertionError("invalid candidate budget must fail closed")
    assert CLAIM.claim_id not in evidence_store.graph().claims
    assert candidate_store.get("candidate:pipeline") is None
    assert checker.calls == 0


def test_open_domain_pipeline_rejects_generator_output_above_declared_budget(tmp_path):
    pipeline, evidence_store, candidate_store, checker = build_pipeline(tmp_path)
    candidate = make_candidate()

    class OverBudgetGenerator:
        def generate(self, request):
            return tuple(
                replace(candidate, candidate_id=f"candidate:{index}")
                for index in range(request.max_candidates + 1)
            )

    pipeline.generator = OverBudgetGenerator()
    try:
        pipeline.run(request(), now=NOW)
    except ValueError as exc:
        assert "GENERATOR_EXCEEDED_MAX_CANDIDATES" in str(exc)
    else:
        raise AssertionError("over-budget generator output must fail closed")
    assert CLAIM.claim_id not in evidence_store.graph().claims
    assert candidate_store.get("candidate:pipeline") is None
    assert checker.calls == 0


def test_open_domain_pipeline_rejects_scope_mismatch_and_duplicate_candidates(tmp_path):
    bad_candidate = replace(make_candidate(), scope_id="tenant-other")
    pipeline, _evidence_store, _candidate_store, _ = build_pipeline(tmp_path, candidate=bad_candidate)
    result = pipeline.run(request(), now=NOW).candidates[0]
    assert not result.admissible and "CANDIDATE_SCOPE_MISMATCH" in result.errors[0]
    assert result.presentation_status == "OUT_OF_SCOPE"

def test_open_domain_pipeline_rejects_duplicate_candidate_ids(tmp_path):
    candidate = make_candidate()
    class DuplicateGenerator:
        def generate(self, request):
            return (candidate, candidate)
    pipeline, _evidence_store, _candidate_store, _ = build_pipeline(tmp_path)
    pipeline.generator = DuplicateGenerator()
    try:
        pipeline.run(request(), now=NOW)
    except ValueError as exc:
        assert "DUPLICATE_CANDIDATE_IDS" in str(exc)
    else:
        raise AssertionError("duplicate candidate ids must fail closed")

def test_open_domain_pipeline_refreshes_expired_evidence_assessment_without_rechecking_valid_formal_receipt(tmp_path):
    pipeline, evidence_store, candidate_store, checker = build_pipeline(
        tmp_path, statuses=(CheckStatus.PASS, CheckStatus.PASS))
    first = pipeline.run(request(), now=NOW).candidates[0]
    assert first.admissible and first.version == 3
    refreshed = pipeline.run(request(), now=NOW+timedelta(minutes=6)).candidates[0]
    assert refreshed.admissible and refreshed.state is CandidateState.VALIDATED_WITHIN_SCOPE
    assert refreshed.version == 4 and checker.calls == 1
    assert candidate_store.is_admissible("candidate:pipeline", now=NOW+timedelta(minutes=6))
    assert evidence_store.verify_integrity() and candidate_store.verify_integrity()


def test_open_domain_pipeline_keeps_candidate_evidence_scopes_isolated(tmp_path):
    positive = make_candidate()
    negative = replace(positive, candidate_id="candidate:negative")
    support = make_bundle()
    payload = {"assertion":"inactive"}
    negative_record = EvidenceRecord("evidence:negative", CLAIM.claim_id, "REFUTES",
        "source:negative", "family:negative", CLAIM.scope_id,
        (NOW-timedelta(minutes=1)).isoformat(), payload, digest(payload),
        EvidenceVerification.VERIFIED, (NOW+timedelta(hours=1)).isoformat(),
        ("source-doc:negative",))
    negative_receipt = EVIDENCE_VERIFIER.sign(negative_record,
        verified_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=(NOW+timedelta(hours=1)).isoformat())
    negative_bundle = EvidenceBundle(negative_record, negative_receipt)

    class TwoCandidates:
        def generate(self, request):
            return (positive, negative)

    class CandidateEvidence:
        def collect(self, candidate, claim, *, now):
            return (support,) if candidate.candidate_id == positive.candidate_id else (negative_bundle,)

    evidence_store = SQLiteEvidenceStore(tmp_path/"evidence.db", verifier=EVIDENCE_VERIFIER)
    candidate_store = SQLiteCandidateStore(tmp_path/"candidate.db",
        verifier=EVIDENCE_VERIFIER, formal_verifier=FORMAL_VERIFIER)
    pipeline = OpenDomainPipeline(generator=TwoCandidates(), evidence_provider=CandidateEvidence(),
        formal_checker=FakeFormalChecker((CheckStatus.PASS, CheckStatus.PASS)),
        evidence_store=evidence_store, candidate_store=candidate_store)
    run_result = pipeline.run(request(), now=NOW)
    results = run_result.candidates
    assert run_result.evidence_snapshot_digest == evidence_store.snapshot().snapshot_digest
    assert len({item.evidence_snapshot_digest for item in results}) == 1
    assert all(item.evidence_snapshot_digest == run_result.evidence_snapshot_digest for item in results)
    by_id = {item.candidate_id:item for item in results}
    assert by_id[positive.candidate_id].state is CandidateState.VALIDATED_WITHIN_SCOPE
    assert by_id[positive.candidate_id].admissible
    assert by_id[positive.candidate_id].evidence_value == FourValue.TRUE.value
    assert by_id[negative.candidate_id].state is CandidateState.REJECTED
    assert by_id[negative.candidate_id].presentation_status == "FALSE"
    assert not by_id[negative.candidate_id].admissible
    assert by_id[negative.candidate_id].evidence_value == FourValue.FALSE.value


def test_open_domain_pipeline_rechecks_revocation_during_inflight_admission(tmp_path):
    from lcse_nextgen import HMACEvidenceRevocationVerifier

    revocation_verifier = HMACEvidenceRevocationVerifier(
        b"inflight-revocation-key-with-at-least-32-bytes!!",
        "inflight-revocation:v1",
    )
    evidence_store = SQLiteEvidenceStore(
        tmp_path/"evidence-inflight.db", verifier=EVIDENCE_VERIFIER,
        revocation_verifier=revocation_verifier,
    )
    candidate_store = SQLiteCandidateStore(
        tmp_path/"candidate-inflight.db", verifier=EVIDENCE_VERIFIER,
        formal_verifier=FORMAL_VERIFIER,
    )
    checker = FakeFormalChecker((CheckStatus.PASS,))
    pipeline = OpenDomainPipeline(
        generator=FakeGenerator(make_candidate()),
        evidence_provider=FakeEvidenceProvider((make_bundle(),)),
        formal_checker=checker, evidence_store=evidence_store,
        candidate_store=candidate_store,
    )

    class RevokeImmediatelyAfterFormalCheck:
        def __init__(self, delegate):
            self.delegate = delegate
            self.revoked = False
        def assess(self, candidate, *, scope_id, now):
            receipt = self.delegate.assess(candidate, scope_id=scope_id, now=now)
            if not self.revoked:
                revocation = revocation_verifier.sign(
                    "evidence:pipeline", "SOURCE_REVOKED",
                    "authority:security", now.isoformat(),
                )
                assert evidence_store.revoke_evidence(
                    "evidence:pipeline", receipt=revocation,
                )
                self.revoked = True
            return receipt

    pipeline.formal_checker = RevokeImmediatelyAfterFormalCheck(checker)
    result = pipeline.run(request(), now=NOW)

    assert not result.candidates[0].errors, result.candidates[0].errors
    assert checker.calls == 1
    stored = candidate_store.get("candidate:pipeline")
    assert stored is not None and stored.formal_status is CheckStatus.PASS
    assert stored.evidence_assessment is not None
    assert result.evidence_snapshot_digest == evidence_store.snapshot().snapshot_digest
    assert result.candidates[0].evidence_value == FourValue.UNKNOWN.value
    assert result.candidates[0].state is CandidateState.UNRESOLVED
    assert not result.candidates[0].admissible
    assert not candidate_store.is_admissible("candidate:pipeline", now=NOW)


def test_open_domain_pipeline_reassesses_admitted_candidate_after_evidence_revocation(tmp_path):
    from lcse_nextgen import HMACEvidenceRevocationVerifier

    revocation_verifier = HMACEvidenceRevocationVerifier(
        b"pipeline-revocation-key-with-at-least-32-bytes!!", "pipeline-revocation:v1"
    )
    evidence_store = SQLiteEvidenceStore(
        tmp_path/"evidence.db", verifier=EVIDENCE_VERIFIER,
        revocation_verifier=revocation_verifier,
    )
    candidate_store = SQLiteCandidateStore(
        tmp_path/"candidate.db", verifier=EVIDENCE_VERIFIER,
        formal_verifier=FORMAL_VERIFIER,
    )
    checker = FakeFormalChecker((CheckStatus.PASS,))
    pipeline = OpenDomainPipeline(
        generator=FakeGenerator(make_candidate()),
        evidence_provider=FakeEvidenceProvider((make_bundle(),)),
        formal_checker=checker, evidence_store=evidence_store,
        candidate_store=candidate_store,
    )
    first = pipeline.run(request(), now=NOW)
    assert first.candidates[0].admissible

    revocation = revocation_verifier.sign(
        "evidence:pipeline", "SOURCE_REVOKED", "authority:security",
        datetime.now(timezone.utc).isoformat(),
    )
    assert evidence_store.revoke_evidence("evidence:pipeline", receipt=revocation)

    second = pipeline.run(request(), now=NOW + timedelta(minutes=2))
    assert second.evidence_snapshot_digest != first.evidence_snapshot_digest
    assert not second.candidates[0].admissible
    assert second.candidates[0].state is CandidateState.UNRESOLVED
    assert checker.calls == 1
    assert not candidate_store.is_admissible(
        "candidate:pipeline", now=NOW + timedelta(minutes=2)
    )


def make_scope_snapshot(evidence_store, *, filter_claim=True):
    snapshot = evidence_store.snapshot()
    evidence_domain = (
        EvidenceDomainSnapshot.from_evidence_store_snapshot(
            snapshot, claim_id=CLAIM.claim_id, scope_id=CLAIM.scope_id,
        )
        if filter_claim else EvidenceDomainSnapshot.from_evidence_store_snapshot(snapshot)
    )
    object_domain = ObjectDomainSnapshot(
        "objects:pipeline",
        (ObjectDomainEntry(
            CLAIM.subject_ref, "v1", "type:entity", digest({"entity": CLAIM.subject_ref}),
        ),),
        "objects:all",
        source_scope_id=CLAIM.scope_id,
    )
    semantic_domain = SemanticDomainSnapshot(
        "semantics:pipeline", CLAIM.semantics_version, "dsl:1", "types:1", "precision:1",
        (SemanticBinding(
            CLAIM.predicate_ref, "PREDICATE", "v1", digest({"predicate": CLAIM.predicate_ref}),
        ),),
    )
    refs = {
        "anchor": "anchor:pipeline",
        "target": CLAIM.subject_ref,
        "target_contract": "contract:pipeline",
        "rule_snapshot": "rules:pipeline",
        "precision": "precision:1",
        "observation_limit": "observation:local",
        "maximum_converged_boundary": "boundary:local",
        "resource_budget": "budget:1000",
    }
    parameter_digests = tuple(sorted(
        (key, digest({"parameter": key, "ref": value}))
        for key, value in refs.items()
    ))
    return OpenDomainScopeSnapshot(
        tenant_ref="tenant:p",
        scope_id=CLAIM.scope_id,
        anchor_ref=refs["anchor"],
        target_ref=CLAIM.subject_ref,
        target_contract_ref=refs["target_contract"],
        claim_ref=CLAIM.claim_id,
        object_domain=object_domain,
        semantic_domain=semantic_domain,
        evidence_domain=evidence_domain,
        rule_snapshot_ref=refs["rule_snapshot"],
        rule_version="1",
        assumptions=("assumption:bounded",),
        observation_limit_ref=refs["observation_limit"],
        maximum_converged_boundary_ref=refs["maximum_converged_boundary"],
        resource_budget_ref=refs["resource_budget"],
        parameter_digests=parameter_digests,
    )


def test_scoped_open_domain_run_returns_verified_evidence_scope_expansion(tmp_path):
    from lcse_nextgen.locality import LocalProofRecord, ProofKind

    pipeline, evidence_store, _, _ = build_pipeline(tmp_path)
    evidence_store.register_claim(CLAIM)
    scope = make_scope_snapshot(evidence_store)
    historical_proof = LocalProofRecord(
        "proof:pipeline", scope.to_local_scope(), ProofKind.INSTANCE,
        (), (), (), "a" * 64, "checker:1",
    )
    result = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", proofs=(historical_proof,), now=NOW,
    )

    assert result.candidates[0].admissible
    admitted = pipeline.candidate_store.get("candidate:pipeline")
    assert admitted.candidate.scope_digest == scope.scope_digest
    assert admitted.formal_receipt is not None
    assert admitted.formal_receipt.scope_digest == scope.scope_digest
    assert result.input_scope_digest == scope.scope_digest
    assert result.scope_expansion_delta is not None
    assert result.scope_expansion_delta.validate_against(scope) == ()
    assert result.scope_expansion_delta.added_evidence_refs == ("evidence:pipeline",)
    assert result.result_scope_digest == result.scope_expansion_delta.new_scope.scope_digest
    assert result.proof_revalidation_plan is not None
    assert result.proof_revalidation_plan.validate() == ()
    assert len(result.proof_revalidation_plan.tasks) == 1
    assert result.proof_revalidation_plan.tasks[0].proof_ref == "proof:pipeline"
    assert result.proof_revalidation_plan.tasks[0].action.value == "REVALIDATE"
    assert result.scope_expansion_delta.new_scope.evidence_domain.snapshot_ref.startswith(
        "evidence-projection-sha256:"
    )
    assert result.evidence_snapshot_digest == evidence_store.snapshot().snapshot_digest


def test_scoped_open_domain_run_rejects_tenant_or_input_evidence_snapshot_mismatch(tmp_path):
    from dataclasses import replace
    import pytest

    pipeline, evidence_store, _, _ = build_pipeline(tmp_path)
    evidence_store.register_claim(CLAIM)
    scope = make_scope_snapshot(evidence_store)
    with pytest.raises(ValueError, match="OPEN_DOMAIN_TENANT_MISMATCH"):
        pipeline.run_scoped(request(), scope, tenant_ref="tenant:attacker", now=NOW)

    bad_evidence = replace(
        scope.evidence_domain,
        snapshot_ref="evidence-store-sha256:" + "0" * 64,
    )
    bad_scope = replace(scope, evidence_domain=bad_evidence)
    with pytest.raises(ValueError, match="OPEN_DOMAIN_INPUT_EVIDENCE_SNAPSHOT_MISMATCH"):
        pipeline.run_scoped(request(), bad_scope, tenant_ref="tenant:p", now=NOW)


def test_scoped_open_domain_run_does_not_mutate_store_when_frozen_claim_is_missing(tmp_path):
    import pytest
    pipeline, evidence_store, _, _ = build_pipeline(tmp_path)
    scope = make_scope_snapshot(evidence_store, filter_claim=False)
    with pytest.raises(ValueError, match="OPEN_DOMAIN_CLAIM_NOT_IN_INPUT_EVIDENCE_SNAPSHOT"):
        pipeline.run_scoped(request(), scope, tenant_ref="tenant:p", now=NOW)
    assert not any(item.claim_id == CLAIM.claim_id for item in evidence_store.snapshot().claims)


def test_open_domain_pipeline_supports_in_memory_candidate_registry(tmp_path):
    evidence_store = SQLiteEvidenceStore(tmp_path/"evidence.db", verifier=EVIDENCE_VERIFIER)
    candidate_store = CandidateRegistry(
        verifier=EVIDENCE_VERIFIER, formal_verifier=FORMAL_VERIFIER,
    )
    pipeline = OpenDomainPipeline(
        generator=FakeGenerator(make_candidate()),
        evidence_provider=FakeEvidenceProvider((make_bundle(),)),
        formal_checker=FakeFormalChecker((CheckStatus.PASS,)),
        evidence_store=evidence_store,
        candidate_store=candidate_store,
    )
    result = pipeline.run(request(), now=NOW)
    assert result.candidates[0].admissible
    assert candidate_store.is_admissible("candidate:pipeline", now=NOW)



def test_scoped_open_domain_run_rejects_candidate_prebound_to_different_scope_before_mutation(tmp_path):
    import pytest
    pipeline, evidence_store, candidate_store, _ = build_pipeline(
        tmp_path, candidate=replace(make_candidate(), scope_digest="0" * 64),
    )
    evidence_store.register_claim(CLAIM)
    scope = make_scope_snapshot(evidence_store)
    with pytest.raises(ValueError, match="OPEN_DOMAIN_CANDIDATE_SCOPE_DIGEST_MISMATCH"):
        pipeline.run_scoped(request(), scope, tenant_ref="tenant:p", now=NOW)
    assert candidate_store.snapshot().records == ()
    assert evidence_store.snapshot().claims == (CLAIM,)


def test_formal_candidate_receipt_is_bound_to_full_scope_digest():
    candidate = replace(make_candidate(), scope_digest="a" * 64)
    receipt = FORMAL_VERIFIER.sign(
        candidate, scope_id=CLAIM.scope_id, status=CheckStatus.PASS,
        checked_at=NOW.isoformat(), expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    assert receipt.scope_digest == candidate.scope_digest
    assert FORMAL_VERIFIER.verify(
        receipt, candidate, scope_id=CLAIM.scope_id, now=NOW,
    )
    changed_scope = replace(candidate, scope_digest="b" * 64)
    assert not FORMAL_VERIFIER.verify(
        receipt, changed_scope, scope_id=CLAIM.scope_id, now=NOW,
    )


def test_open_domain_run_journal_replays_exact_evidence_bundle_after_append_crash(tmp_path):
    pipeline, evidence_store, candidate_store, checker = build_pipeline(tmp_path)
    journal = MemoryRunStore()
    pipeline.run_store = journal
    provider = pipeline.evidence_provider
    generator = pipeline.generator

    class CrashAfterAppend:
        def __init__(self, delegate):
            self.delegate = delegate
            self.crash = True
        def __getattr__(self, name):
            return getattr(self.delegate, name)
        def append_evidence(self, record, *, receipt=None, now=None):
            result = self.delegate.append_evidence(record, receipt=receipt, now=now)
            if self.crash:
                self.crash = False
                raise SystemExit("simulated process termination after evidence commit")
            return result

    pipeline.evidence_store = CrashAfterAppend(evidence_store)
    try:
        pipeline.run(request(), now=NOW)
    except SystemExit:
        pass
    else:
        raise AssertionError("simulated crash must interrupt the run")
    assert journal.get("request:pipeline").state == "EVIDENCE_PREPARED"
    assert evidence_store.graph().records.get("evidence:pipeline") is not None

    class MustNotRegenerate:
        def generate(self, request):
            raise AssertionError("recovery must reuse journaled generated candidates")
    class MustNotRecollect:
        def collect(self, candidate, claim, *, now):
            raise AssertionError("recovery must reuse journaled signed evidence bundles")

    pipeline.generator = MustNotRegenerate()
    pipeline.evidence_provider = MustNotRecollect()
    pipeline.evidence_store = evidence_store
    recovered = pipeline.run(request(), now=NOW)
    assert recovered.candidates[0].admissible
    assert journal.get("request:pipeline").state == "COMPLETED"
    assert checker.calls == 1
    assert evidence_store.verify_integrity() and candidate_store.verify_integrity()
    assert provider is not None and generator is not None


def test_scoped_open_domain_run_recovers_when_scope_commit_precedes_journal_commit(tmp_path):
    from lcse_nextgen.locality import LocalProofRecord, ProofKind

    pipeline, evidence_store, _, _ = build_pipeline(tmp_path)
    journal = MemoryRunStore()
    pipeline.run_store = journal
    local_store = SQLiteLocalScopeStore(tmp_path / "local-scope.db")
    pipeline.local_scope_store = local_store
    evidence_store.register_claim(CLAIM)
    scope = make_scope_snapshot(evidence_store)
    proof = LocalProofRecord(
        "proof:crash-recovery", scope.to_local_scope(), ProofKind.INSTANCE,
        (), (), (), "a" * 64, "checker:1",
    )

    class CrashAfterScopeCommit:
        def __init__(self, delegate):
            self.delegate = delegate
            self.crash = True
        def __getattr__(self, name):
            return getattr(self.delegate, name)
        def expand_scope(self, delta, *, expected_version, now=None):
            result = self.delegate.expand_scope(delta, expected_version=expected_version, now=now)
            if self.crash:
                self.crash = False
                raise SystemExit("simulated crash after scope expansion commit")
            return result

    pipeline.local_scope_store = CrashAfterScopeCommit(local_store)
    try:
        pipeline.run_scoped(
            request(), scope, tenant_ref="tenant:p", proofs=(proof,), now=NOW,
        )
    except SystemExit:
        pass
    else:
        raise AssertionError("simulated crash must interrupt after scope commit")
    assert journal.get("request:pipeline").state == "SCOPE_PLANNED"
    committed_scope = local_store.get_scope(scope.scope_id)
    assert committed_scope is not None and committed_scope.version == 2

    pipeline.local_scope_store = local_store
    recovered = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", proofs=(proof,), now=NOW + timedelta(minutes=1),
    )
    assert recovered.candidates[0].admissible
    assert recovered.proof_revalidation_plan is not None
    assert recovered.proof_revalidation_plan.validate() == ()
    assert journal.get("request:pipeline").state == "COMPLETED"
    assert local_store.get_scope(scope.scope_id).version == 2
    assert local_store.verify_integrity()


def test_open_domain_run_journal_returns_immutable_completed_result_without_regeneration(tmp_path):
    pipeline, _evidence_store, _candidate_store, _checker = build_pipeline(tmp_path)
    journal = MemoryRunStore()
    pipeline.run_store = journal
    first = pipeline.run(request(), now=NOW)
    assert journal.get("request:pipeline").state == "COMPLETED"

    class MustNotRun:
        def generate(self, request):
            raise AssertionError("completed journal replay must not regenerate")
    class MustNotCollect:
        def collect(self, candidate, claim, *, now):
            raise AssertionError("completed journal replay must not recollect evidence")

    pipeline.generator = MustNotRun()
    pipeline.evidence_provider = MustNotCollect()
    second = pipeline.run(request(), now=NOW + timedelta(minutes=1))
    assert second == first



def make_relation_scope_snapshot(evidence_store, relation_evidence="support"):
    evidence_store.register_claim(CLAIM)
    relation_claim = ClaimRecord(
        "claim:pipeline:owns", "object:a", "relation:owns", "object:b",
        CLAIM.scope_id, CLAIM.semantics_version,
    )
    evidence_store.register_claim(relation_claim)
    if relation_evidence in {"support", "refute", "conflict"}:
        polarities = (
            ("SUPPORTS", "REFUTES") if relation_evidence == "conflict"
            else (("SUPPORTS",) if relation_evidence == "support" else ("REFUTES",))
        )
        for index, polarity in enumerate(polarities):
            payload = {"assertion": "relation:owns", "polarity": polarity}
            record = EvidenceRecord(
                f"evidence:pipeline:relation:{index}", relation_claim.claim_id,
                polarity, f"source:pipeline:relation:{index}",
                "family:pipeline:relation", CLAIM.scope_id,
                (NOW - timedelta(minutes=2)).isoformat(),
                payload, digest(payload), EvidenceVerification.VERIFIED,
                (NOW + timedelta(hours=1)).isoformat(),
                (f"source-doc:pipeline:relation:{index}",),
            )
            receipt = EVIDENCE_VERIFIER.sign(
                record,
                verified_at=(NOW - timedelta(minutes=1)).isoformat(),
                expires_at=(NOW + timedelta(hours=1)).isoformat(),
            )
            assert evidence_store.append_evidence(record, receipt=receipt, now=NOW)

    snapshot = evidence_store.snapshot()
    claim_refs = tuple(sorted((CLAIM.claim_id, relation_claim.claim_id)))
    evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        snapshot, claim_ids=claim_refs, scope_id=CLAIM.scope_id,
    )
    object_domain = ObjectDomainSnapshot(
        "objects:pipeline:relations",
        tuple(sorted((
            ObjectDomainEntry(
                CLAIM.subject_ref, "v1", "type:entity",
                digest({"entity": CLAIM.subject_ref}),
            ),
            ObjectDomainEntry("object:a", "v1", "type:entity", digest({"entity": "object:a"})),
            ObjectDomainEntry("object:b", "v1", "type:entity", digest({"entity": "object:b"})),
        ), key=lambda item: item.object_ref)),
        "objects:all",
        source_scope_id=CLAIM.scope_id,
    )
    semantic_domain = SemanticDomainSnapshot(
        "semantics:pipeline:relations", CLAIM.semantics_version,
        "dsl:1", "types:1", "precision:1",
        tuple(sorted((
            SemanticBinding(
                CLAIM.predicate_ref, "PREDICATE", "v1",
                digest({"predicate": CLAIM.predicate_ref}),
            ),
            SemanticBinding(
                "relation:owns", "RELATION", "v1",
                digest({"relation": "relation:owns"}),
            ),
        ), key=lambda item: item.semantic_ref)),
    )
    refs = {
        "anchor": "anchor:pipeline", "target": CLAIM.subject_ref,
        "target_contract": "contract:pipeline", "rule_snapshot": "rules:pipeline",
        "precision": "precision:1", "observation_limit": "observation:local",
        "maximum_converged_boundary": "boundary:local", "resource_budget": "budget:1000",
    }
    parameter_digests = tuple(sorted(
        (key, digest({"parameter": key, "ref": value}))
        for key, value in refs.items()
    ))
    return OpenDomainScopeSnapshot(
        tenant_ref="tenant:p", scope_id=CLAIM.scope_id,
        anchor_ref=refs["anchor"], target_ref=CLAIM.subject_ref,
        target_contract_ref=refs["target_contract"], claim_ref=CLAIM.claim_id,
        object_domain=object_domain, semantic_domain=semantic_domain,
        evidence_domain=evidence_domain, rule_snapshot_ref=refs["rule_snapshot"],
        rule_version="1", assumptions=("assumption:bounded",),
        observation_limit_ref=refs["observation_limit"],
        maximum_converged_boundary_ref=refs["maximum_converged_boundary"],
        resource_budget_ref=refs["resource_budget"],
        parameter_digests=parameter_digests,
        related_claim_refs=(relation_claim.claim_id,),
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:declared-local",
        application_range_ref="range:bounded-objects",
        time_window_ref="time-window:2026-12",
        rank_ref="rank:domain-local",
        relation_constraints=(RelationConstraint(
            "constraint:owns-required", "relation:owns",
            RelationConstraintKind.EDGE_REQUIRED, "object:a", "object:b",
        ),),
    )


def test_open_domain_pipeline_requires_relation_constraints_before_candidate_admission(tmp_path):
    pipeline, evidence_store, candidate_store, checker = build_pipeline(tmp_path)
    scope = make_relation_scope_snapshot(evidence_store, relation_evidence="support")
    result = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )
    assert result.overall_status == "COMPLETED"
    assert result.relation_value == "TRUE"
    assert result.relation_graph_digest and result.relation_evaluation_digest
    assert result.candidates[0].admissible
    assert pipeline.generator.calls == 1
    assert checker.calls == 1
    assert candidate_store.is_admissible("candidate:pipeline", now=NOW)


def test_open_domain_pipeline_blocks_candidate_generation_on_false_relation_constraint(tmp_path):
    pipeline, evidence_store, candidate_store, checker = build_pipeline(tmp_path)
    scope = make_relation_scope_snapshot(evidence_store, relation_evidence="refute")
    result = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )
    assert result.overall_status == "BLOCKED_RELATION_FALSE"
    assert result.relation_value == "FALSE"
    assert result.candidates == ()
    assert pipeline.generator.calls == 0
    assert checker.calls == 0
    assert candidate_store.snapshot().records == ()


def test_open_domain_pipeline_keeps_unknown_and_conflicting_relation_constraints_inconclusive(tmp_path):
    for relation_evidence, expected_value, expected_status in (
        ("none", "UNKNOWN", "INCONCLUSIVE_RELATION_UNKNOWN"),
        ("conflict", "CONFLICT", "INCONCLUSIVE_RELATION_CONFLICT"),
    ):
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pipeline, evidence_store, candidate_store, checker = build_pipeline(root)
            scope = make_relation_scope_snapshot(
                evidence_store, relation_evidence=relation_evidence,
            )
            result = pipeline.run_scoped(
                request(), scope, tenant_ref="tenant:p", now=NOW,
            )
            assert result.overall_status == expected_status
            assert result.relation_value == expected_value
            assert result.candidates == ()
            assert pipeline.generator.calls == 0
            assert checker.calls == 0
            assert candidate_store.snapshot().records == ()


def test_journaled_relation_gate_replays_blocked_result_without_scope_commit(tmp_path):
    pipeline, evidence_store, candidate_store, checker = build_pipeline(tmp_path)
    journal = MemoryRunStore()
    pipeline.run_store = journal
    scope = make_relation_scope_snapshot(evidence_store, relation_evidence="refute")
    first = pipeline.run_scoped(request(), scope, tenant_ref="tenant:p", now=NOW)
    assert first.overall_status == "BLOCKED_RELATION_FALSE"
    assert journal.get(request().request_id).state == "COMPLETED"
    assert journal.get(request().request_id).payload["relation_gate"]["scope_digest"] == scope.scope_digest

    recovered = pipeline.run_scoped(request(), scope, tenant_ref="tenant:p", now=NOW)
    assert recovered.overall_status == "BLOCKED_RELATION_FALSE"
    assert recovered.relation_evaluation_digest == first.relation_evaluation_digest
    assert recovered.result_scope_digest == scope.scope_digest
    assert pipeline.generator.calls == 0
    assert checker.calls == 0
    assert candidate_store.snapshot().records == ()



def test_open_domain_pipeline_blocks_ecological_relation_until_independent_proof_replay(tmp_path):
    from types import SimpleNamespace
    from hashlib import sha256
    from lcse_nextgen.locality import LocalProofRecord, ProofKind

    class FakeIdentityReducer:
        def reduce(self, scope, evidence_snapshot, *, target_structure_ref, now):
            identity_scope_digest = scope.to_identity_local_scope(target_structure_ref).scope_digest
            proof_digest = sha256((identity_scope_digest + target_structure_ref).encode()).hexdigest()
            proof_ref = "proof:p-id:" + proof_digest
            contract_ref = "identity-contract:" + target_structure_ref
            receipt = SimpleNamespace(
                receipt_ref="p-id-receipt-sha256:" + proof_digest,
                scope_digest=scope.to_identity_local_scope(target_structure_ref).scope_digest,
                target_structure_ref=target_structure_ref,
                identity_contract_ref=contract_ref,
                certificate_digest="a" * 64,
                checker_version="checker:p-id:v1",
            )
            proof = LocalProofRecord(
                proof_ref, scope.to_identity_local_scope(target_structure_ref), ProofKind.STRUCTURAL_IDENTITY,
                (), (), (), "a" * 64, "checker:p-id:v1",
                instance_ref=target_structure_ref,
            )
            return SimpleNamespace(locked=True, scope_digest=identity_scope_digest,
                                   proof_record=proof, receipt=receipt,
                                   status="LOCKED_WITHIN_SCOPE", issues=())

    pipeline, evidence_store, candidate_store, checker = build_pipeline(
        tmp_path, identity_reducer=FakeIdentityReducer(),
    )
    evidence_store.register_claim(CLAIM)
    base=make_scope_snapshot(evidence_store)
    derived=ObjectDomainEntry(
        "structure:derived","v1","type:derived",digest({"derived":"v1"}),
    )
    object_domain=replace(base.object_domain,
        entries=tuple(sorted(base.object_domain.entries+(derived,),key=lambda item:item.object_ref)))
    relation_binding=SemanticBinding(
        "relation:derived","RELATION","v1",digest({"relation":"derived"}),
    )
    environment_parameter_ref = "environment:delegated-agency"
    expanded_environment_digest = digest({"environment_parameter": "delegated-agency:v2"})
    environment_binding = SemanticBinding(
        environment_parameter_ref, "CONSTRAINT", "v1", expanded_environment_digest,
    )
    semantic_domain=replace(base.semantic_domain,
        bindings=tuple(sorted(
            base.semantic_domain.bindings+(relation_binding,environment_binding),
            key=lambda item:item.semantic_ref,
        )))
    # The run target remains the claim subject; the ecological relation is
    # a scoped constraint over that target, not a replacement target identity.
    base=replace(
        base,
        object_domain=replace(object_domain,
            closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
            closure_certificate_ref="proof:closed-local-domain"),
        semantic_domain=semantic_domain,
        identity_lock_required=True,
        identity_target_refs=tuple(sorted((CLAIM.subject_ref,"structure:derived"))),
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:declared-local",
        application_range_ref="range:bounded-objects",
        time_window_ref="time-window:2026-12",
        rank_ref="rank:domain-local",
    )
    domain_rule_digest = dict(base.parameter_digests)["rule_snapshot"]
    environment_boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref=environment_parameter_ref,
        baseline_value_digest=digest({"environment_parameter":"baseline"}),
        expanded_value_digest=expanded_environment_digest,
        baseline_scope_basis_digest=digest({"scope":"baseline"}),
        expanded_scope_basis_digest=base.relation_basis_digest,
        baseline_object_domain_digest=digest({"objects":"baseline"}),
        expanded_object_domain_digest=base.object_domain.snapshot_digest,
        baseline_evidence_snapshot_digest=digest({"evidence":"baseline"}),
        expanded_evidence_snapshot_digest=base.evidence_domain.snapshot_digest,
        baseline_rule_snapshot_digest=digest({"rules":"baseline"}),
        expanded_rule_snapshot_digest=domain_rule_digest,
        logic_layer_ref=base.logic_layer_ref,
        precision_ref=base.semantic_domain.precision_ref,
        limiting_standard_ref=base.limiting_standard_ref,
        application_range_ref=base.application_range_ref,
        time_window_ref=base.time_window_ref,
        rank_ref=base.rank_ref,
    )
    preconditions=resolve_ecological_relation_preconditions(EcologicalRelationProofInputs(
        kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
        participant_refs=(CLAIM.subject_ref,"structure:derived"),
        participant_p_id_proof_refs=("proof:P-id-source","proof:P-id-derived"),
        participant_independence_proof_refs=("proof:ind-source","proof:ind-derived"),
        target_independence_proof_refs=("proof:target-ind-source","proof:target-ind-derived"),
        relation_constraint_proof_refs=("proof:Rsn-derived",),
        relation_constraint_element_bindings=(
            EcologicalRelationConstraintElementProofInput(
                "constraint-element:derived", "proof:Rsn-derived",
                "proof:Rsn-minimal-derived", "proof:Rsn-nonsubstitute-derived",
            ),
        ),
        scope_digest=base.relation_basis_digest,
        evidence_snapshot_digest=base.evidence_domain.snapshot_digest,
        domain_rule_snapshot_digest=domain_rule_digest,
        parameter_boundary_digest=environment_boundary.boundary_digest,
        environment_parameter_ref=environment_parameter_ref,
        environment_parameter_proof_ref="proof:environment-parameter-anchor",
        environment_parameter_boundary=environment_boundary,
        source_core_preservation_proof_ref="proof:source-core-preserved",
        source_non_alienation_proof_ref="proof:no-category-alienation",
        transition_necessity_proof_refs=("proof:denial-collapses-source",),
    ))
    authority=HMACProofTargetContractAuthority(
        b"pipeline-ecological-target-key-at-least-32-bytes!!",
        "issuer:pipeline-ecological",
    )
    contract=build_ecological_relation_proof_target_contract(
        preconditions,authority=authority,tenant_ref=base.tenant_ref,
        scope_id=base.scope_id,target_ref=base.target_ref,
        expected_structure_ref="structure:derived",
        semantic_version=base.semantic_domain.semantic_version,
        issued_at=NOW.isoformat(),expires_at=(NOW+timedelta(hours=1)).isoformat(),
    )
    base=replace(base,target_contract_ref=contract.contract_ref)
    constraint=build_ecological_relation_constraint(
        preconditions,constraint_ref="constraint:ecological:derived",
        relation_ref="relation:derived",
        participant_refs=(CLAIM.subject_ref,"structure:derived"),
        proof_target_contract_ref=contract.contract_ref,
    )
    scope=replace(base,relation_constraints=(constraint,))
    assert scope.validate()==()
    assert scope.relation_constraints_digest==contract.relation_constraint_assignment_digest
    assert contract.expected_assignment_digest==""

    result=pipeline.run_scoped(
        request(),scope,tenant_ref="tenant:p",proofs=(),now=NOW,
    )
    assert result.overall_status=="INCONCLUSIVE_RELATION_PROOF_REPLAY_REQUIRED"
    assert result.relation_value=="UNKNOWN"
    assert result.candidates==()
    assert pipeline.generator.calls==0
    assert checker.calls==0
    assert candidate_store.snapshot().records==()


def test_public_open_domain_run_cannot_forge_relation_gate_satisfaction(tmp_path):
    from types import SimpleNamespace
    from hashlib import sha256
    from lcse_nextgen.locality import LocalProofRecord, ProofKind

    class FakeIdentityReducer:
        def reduce(self, scope, evidence_snapshot, *, target_structure_ref, now):
            identity_scope_digest = scope.to_identity_local_scope(target_structure_ref).scope_digest
            proof_digest = sha256((identity_scope_digest + target_structure_ref).encode()).hexdigest()
            proof_ref = "proof:p-id:" + proof_digest
            contract_ref = (
                scope.target_contract_ref if target_structure_ref == scope.target_ref
                else "contract:" + target_structure_ref
            )
            receipt = SimpleNamespace(
                receipt_ref="p-id-receipt-sha256:" + proof_digest,
                scope_digest=scope.to_identity_local_scope(target_structure_ref).scope_digest,
                target_structure_ref=target_structure_ref,
                identity_contract_ref=contract_ref,
                certificate_digest="a" * 64,
                checker_version="checker:p-id:v1",
            )
            proof = LocalProofRecord(
                proof_ref, scope.to_identity_local_scope(target_structure_ref), ProofKind.STRUCTURAL_IDENTITY,
                (), (), (), "a" * 64, "checker:p-id:v1",
                instance_ref=target_structure_ref,
            )
            return SimpleNamespace(locked=True, scope_digest=identity_scope_digest,
                                   proof_record=proof, receipt=receipt,
                                   status="LOCKED_WITHIN_SCOPE", issues=())

    pipeline, evidence_store, candidate_store, checker = build_pipeline(
        tmp_path, identity_reducer=FakeIdentityReducer(),
    )
    try:
        pipeline.run(
            request(), now=NOW, _relation_gate_status="SATISFIED",
        )
    except TypeError as exc:
        assert "unexpected keyword" in str(exc)
    else:
        raise AssertionError("public run must not accept a caller-supplied relation-gate result")
    assert pipeline.generator.calls == 0
    assert checker.calls == 0
    assert candidate_store.snapshot().records == ()
    assert evidence_store.snapshot().claims == ()


def test_scoped_structure_admission_requires_trusted_p_id_reducer_before_candidate_generation(tmp_path):
    pipeline, evidence_store, candidate_store, checker = build_pipeline(tmp_path)
    evidence_store.register_claim(CLAIM)
    for bundle in pipeline.evidence_provider.bundles:
        evidence_store.append_evidence(bundle.record, receipt=bundle.receipt, now=NOW)
    base = make_scope_snapshot(evidence_store)
    scope = replace(
        base,
        object_domain=replace(
            base.object_domain,
            entries=tuple(sorted(base.object_domain.entries + (
                ObjectDomainEntry("entity:participant2", "v1", "type:entity",
                                  digest({"entity": "entity:participant2"})),
            ), key=lambda item: item.object_ref)),
            closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
            closure_certificate_ref="proof:object-domain-closure",
        ),
        identity_target_refs=tuple(sorted((CLAIM.subject_ref, "entity:participant2"))),
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:local",
        application_range_ref="range:entity",
        time_window_ref="time-window:2026-12",
        rank_ref="rank:local",
        identity_lock_required=True,
    )
    try:
        pipeline.run_scoped(request(), scope, tenant_ref="tenant:p", now=NOW)
    except ValueError as exc:
        assert "OPEN_DOMAIN_P_ID_REDUCER_REQUIRED" in str(exc)
    else:
        raise AssertionError("structured scope must require a trusted P_id reducer")
    assert pipeline.generator.calls == 0
    assert checker.calls == 0
    assert candidate_store.get("candidate:pipeline") is None


def test_scoped_structure_admission_consumes_verified_p_id_proof_before_candidate_generation(tmp_path):
    from types import SimpleNamespace
    from lcse_nextgen.locality import LocalProofRecord, ProofKind
    from lcse_nextgen.ps_identity import PSIdentityLockStatus

    class FakeIdentityReducer:
        def __init__(self):
            self.calls = 0
        def reduce(self, scope, evidence_snapshot, *, target_structure_ref, now):
            self.calls += 1
            from hashlib import sha256
            identity_scope_digest = scope.to_identity_local_scope(target_structure_ref).scope_digest
            receipt_digest = sha256((identity_scope_digest + target_structure_ref).encode()).hexdigest()
            proof = LocalProofRecord(
                "proof:p-id:" + receipt_digest, scope.to_identity_local_scope(target_structure_ref),
                ProofKind.STRUCTURAL_IDENTITY, (), tuple(sorted(
                    item.evidence_ref for item in scope.evidence_domain.entries
                )), (), "b" * 64, "checker:eag-ps:v1",
                instance_ref=target_structure_ref,
            )
            receipt = SimpleNamespace(
                receipt_ref="p-id-receipt-sha256:" + receipt_digest,
                scope_digest=scope.to_identity_local_scope(target_structure_ref).scope_digest,
                target_structure_ref=target_structure_ref,
                identity_contract_ref=(
                    "identity-contract:" + target_structure_ref
                ),
                certificate_digest="b" * 64,
                checker_version="checker:eag-ps:v1",
            )
            return SimpleNamespace(
                locked=True, scope_digest=identity_scope_digest,
                status=PSIdentityLockStatus.LOCKED_WITHIN_SCOPE,
                issues=(), proof_record=proof, receipt=receipt,
            )

    reducer = FakeIdentityReducer()
    pipeline, evidence_store, candidate_store, checker = build_pipeline(
        tmp_path, identity_reducer=reducer,
    )
    evidence_store.register_claim(CLAIM)
    for bundle in pipeline.evidence_provider.bundles:
        evidence_store.append_evidence(bundle.record, receipt=bundle.receipt, now=NOW)
    base = make_scope_snapshot(evidence_store)
    scope = replace(
        base,
        object_domain=replace(
            base.object_domain,
            entries=tuple(sorted(base.object_domain.entries + (
                ObjectDomainEntry("entity:participant2", "v1", "type:entity",
                                  digest({"entity": "entity:participant2"})),
            ), key=lambda item: item.object_ref)),
            closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
            closure_certificate_ref="proof:object-domain-closure",
        ),
        identity_target_refs=tuple(sorted((CLAIM.subject_ref, "entity:participant2"))),
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:local",
        application_range_ref="range:entity",
        time_window_ref="time-window:2026-12",
        rank_ref="rank:local",
        identity_lock_required=True,
    )
    result = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )
    assert reducer.calls == 2
    assert result.overall_status == "COMPLETED"
    assert result.identity_lock_status == "LOCKED_WITHIN_SCOPE"
    assert tuple(item.target_structure_ref for item in result.identity_bindings) == tuple(sorted((
        CLAIM.subject_ref, "entity:participant2",
    )))
    assert all(item.validate() == () for item in result.identity_bindings)
    assert all(item.proof_ref.startswith("proof:p-id:") for item in result.identity_bindings)
    assert all(item.receipt_ref.startswith("p-id-receipt-sha256:") for item in result.identity_bindings)
    assert all(item.certificate_ref == "ps-certificate-sha256:" + item.certificate_digest
               for item in result.identity_bindings)
    assert result.candidates[0].admissible
    assert checker.calls == 1
    assert candidate_store.get("candidate:pipeline").candidate.scope_digest == scope.scope_digest


def test_scoped_p_id_contract_renewal_waits_for_authority_and_resumes_same_run(tmp_path):
    from types import SimpleNamespace
    from lcse_nextgen.locality import LocalProofRecord, ProofKind
    from lcse_nextgen.ps_identity import PSIdentityLockStatus

    class RenewalAwareIdentityReducer:
        def __init__(self):
            self.calls = 0
            self.availability_checks = 0
            self.contract_available = False

        def has_current_contract(self, scope, evidence_snapshot, *, target_structure_ref, now):
            self.availability_checks += 1
            return self.contract_available

        def reduce(self, scope, evidence_snapshot, *, target_structure_ref, now):
            self.calls += 1
            if not self.contract_available:
                return SimpleNamespace(
                    locked=False,
                    scope_digest=scope.to_identity_local_scope(target_structure_ref).scope_digest,
                    target_structure_ref=target_structure_ref,
                    status=PSIdentityLockStatus.INCONCLUSIVE,
                    issues=("P_ID_CONTRACT_RENEWAL_REQUIRED",),
                    checker_status="NOT_RUN",
                )
            identity_scope = scope.to_identity_local_scope(target_structure_ref)
            receipt_digest = digest({
                "scope": identity_scope.scope_digest,
                "target": target_structure_ref,
                "issued_at": now.isoformat(),
            })
            proof = LocalProofRecord(
                "proof:p-id:" + receipt_digest,
                identity_scope,
                ProofKind.STRUCTURAL_IDENTITY,
                (),
                tuple(sorted(item.evidence_ref for item in scope.evidence_domain.entries)),
                (),
                "b" * 64,
                "checker:eag-ps:v1",
                instance_ref=target_structure_ref,
            )
            receipt = SimpleNamespace(
                receipt_ref="p-id-receipt-sha256:" + receipt_digest,
                scope_digest=identity_scope.scope_digest,
                target_structure_ref=target_structure_ref,
                identity_contract_ref="identity-contract:" + target_structure_ref,
                certificate_digest="b" * 64,
                checker_version="checker:eag-ps:v1",
            )
            return SimpleNamespace(
                locked=True,
                scope_digest=identity_scope.scope_digest,
                status=PSIdentityLockStatus.LOCKED_WITHIN_SCOPE,
                issues=(),
                checker_status="PASS",
                proof_record=proof,
                receipt=receipt,
            )

    reducer = RenewalAwareIdentityReducer()
    pipeline, evidence_store, candidate_store, checker = build_pipeline(
        tmp_path, identity_reducer=reducer,
    )
    pipeline.run_store = MemoryRunStore()
    pipeline.require_durable_journal = True
    evidence_store.register_claim(CLAIM)
    for bundle in pipeline.evidence_provider.bundles:
        evidence_store.append_evidence(bundle.record, receipt=bundle.receipt, now=NOW)
    base = make_scope_snapshot(evidence_store)
    scope = replace(
        base,
        object_domain=replace(
            base.object_domain,
            closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
            closure_certificate_ref="proof:object-domain-closure:p-id-renewal",
        ),
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:local",
        application_range_ref="range:entity",
        time_window_ref="time-window:2026-12",
        rank_ref="rank:local",
        identity_lock_required=True,
        identity_target_refs=(CLAIM.subject_ref,),
    )

    pending = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )
    assert pending.overall_status == "IDENTITY_PENDING_AUTHORITY_APPROVAL"
    assert pending.identity_lock_status == "PENDING_AUTHORITY_APPROVAL"
    assert pending.identity_ps_status == "INCONCLUSIVE"
    assert "P_ID_CONTRACT_RENEWAL_REQUIRED" in pending.identity_issues
    assert pending.identity_renewal_request_ref.startswith(
        "ps-identity-contract-approval-request-sha256:"
    )
    assert pending.identity_renewal_request_digest == pending.identity_renewal_request_ref.split(":")[-1]
    assert pending.identity_renewal_request is not None
    assert pending.identity_renewal_request.request_ref == pending.identity_renewal_request_ref
    assert pending.candidates == ()
    assert pipeline.run_store.get(request().request_id).state == "IDENTITY_RENEWAL_PENDING"
    assert pipeline.generator.calls == 0
    assert checker.calls == 0
    assert candidate_store.get("candidate:pipeline") is None

    reducer.contract_available = True
    completed = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW + timedelta(minutes=2),
    )
    assert completed.overall_status == "COMPLETED"
    assert completed.identity_lock_status == "LOCKED_WITHIN_SCOPE"
    assert completed.identity_renewal_request_ref == pending.identity_renewal_request_ref
    assert completed.identity_renewal_request_digest == pending.identity_renewal_request_digest
    assert completed.identity_renewal_request == pending.identity_renewal_request
    assert len(completed.identity_bindings) == 1
    assert reducer.calls == 2
    assert reducer.availability_checks == 1
    assert pipeline.run_store.get(request().request_id).state == "COMPLETED"
    assert pipeline.generator.calls == 1
    assert checker.calls == 1
    assert candidate_store.get("candidate:pipeline") is not None



def test_scoped_ecological_admission_coordinator_is_required_before_candidate_generation(tmp_path):
    from types import SimpleNamespace
    from lcse_nextgen.ecological_relation_admission import EcologicalRelationAdmissionDecision
    from lcse_nextgen.locality import LocalProofRecord, ProofKind
    from lcse_nextgen.ps_identity import PSIdentityLockStatus
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationConstraint, ecological_relation_assignment_digest,
    )

    class FakeIdentityReducer:
        def reduce(self, scope, evidence_snapshot, *, target_structure_ref, now):
            identity_scope = scope.to_identity_local_scope(target_structure_ref)
            marker = digest({
                "scope": identity_scope.scope_digest,
                "target": target_structure_ref,
            })
            receipt = SimpleNamespace(
                receipt_ref="p-id-receipt-sha256:" + marker,
                scope_digest=identity_scope.scope_digest,
                target_structure_ref=target_structure_ref,
                identity_contract_ref="identity-contract:" + target_structure_ref,
                certificate_digest="b" * 64,
                checker_version="checker:eag-ps:v1",
            )
            proof = LocalProofRecord(
                "proof:p-id:" + marker,
                identity_scope,
                ProofKind.STRUCTURAL_IDENTITY,
                (), (), (), receipt.certificate_digest, receipt.checker_version,
                instance_ref=target_structure_ref,
            )
            return SimpleNamespace(
                locked=True,
                status=PSIdentityLockStatus.LOCKED_WITHIN_SCOPE,
                issues=(),
                scope_digest=identity_scope.scope_digest,
                proof_record=proof,
                receipt=receipt,
            )

    class FakeAdmissionCoordinator:
        def __init__(self):
            self.calls = []
        def evaluate(self, scope_snapshot, *, now, plan_created_at, evidence_snapshot_digest=None, rule_snapshot_digest=None):
            self.calls.append((scope_snapshot.scope_digest, now, plan_created_at))
            constraint = scope_snapshot.relation_constraints[0]
            return EcologicalRelationAdmissionDecision(
                "SATISFIED", constraint.relation_ref, scope_snapshot.scope_digest,
                "f" * 64, "proof-revalidation-plan:fake",
                ("proof:p-id:verified",), (),
            )

    pipeline, evidence_store, candidate_store, checker = build_pipeline(
        tmp_path, identity_reducer=FakeIdentityReducer(),
    )
    evidence_store.register_claim(CLAIM)
    for bundle in pipeline.evidence_provider.bundles:
        evidence_store.append_evidence(bundle.record, receipt=bundle.receipt, now=NOW)
    base = make_scope_snapshot(evidence_store)
    participant = "entity:participant-eco"
    object_domain = replace(
        base.object_domain,
        entries=tuple(sorted(base.object_domain.entries + (
            ObjectDomainEntry(
                participant, "v1", "type:entity",
                digest({"entity": participant}),
            ),
        ), key=lambda item: item.object_ref)),
        closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
        closure_certificate_ref="proof:closed-local-domain",
    )
    relation_binding = SemanticBinding(
        "relation:eco-pipeline", "RELATION", "v1",
        digest({"relation": "relation:eco-pipeline"}),
    )
    semantic_domain = replace(
        base.semantic_domain,
        bindings=tuple(sorted(
            base.semantic_domain.bindings + (relation_binding,),
            key=lambda item: item.semantic_ref,
        )),
    )
    target_contract_ref = "proof-target-contract:eco-pipeline"
    obligations = ("SOURCE_CORE_PRESERVED",)
    required_refs = ("proof:source-core-preserved",)
    basis_digest = "a" * 64
    kind = EcologicalRelationKind.ENVIRONMENT_DERIVATION
    assignment_digest = ecological_relation_assignment_digest(
        kind, basis_digest, obligations, required_refs,
    )
    constraint = EcologicalRelationConstraint(
        "constraint:eco-pipeline", "relation:eco-pipeline", kind,
        tuple(sorted((CLAIM.subject_ref, participant))),
        basis_digest, assignment_digest, target_contract_ref,
        obligations, required_refs,
    )
    scope = replace(
        base,
        target_contract_ref=target_contract_ref,
        object_domain=object_domain,
        semantic_domain=semantic_domain,
        relation_constraints=(constraint,),
        logic_layer_ref="logic:structure",
        limiting_standard_ref="limit:bounded",
        application_range_ref="range:entity",
        time_window_ref="time:2026",
        rank_ref="rank:local",
        identity_lock_required=True,
        identity_target_refs=tuple(sorted((CLAIM.subject_ref, participant))),
    )
    assert scope.validate() == ()

    coordinator = FakeAdmissionCoordinator()
    pipeline.ecological_relation_admission_coordinator = coordinator
    journal = MemoryRunStore()
    pipeline.run_store = journal
    result = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )

    assert coordinator.calls == [(scope.scope_digest, NOW, NOW)]
    assert result.candidates[0].admissible
    assert candidate_store.get("candidate:pipeline").candidate.scope_digest == scope.scope_digest
    assert checker.calls == 1
    assert journal.get("request:pipeline").payload["relation_gate"]["status"] == "SATISFIED"


def test_scoped_run_reuses_journaled_p_id_proof_on_retry_with_new_clock(tmp_path):
    from types import SimpleNamespace
    from lcse_nextgen.locality import LocalProofRecord, ProofKind
    from lcse_nextgen.ps_identity import PSIdentityLockStatus

    class ClockSensitiveIdentityReducer:
        def __init__(self):
            self.calls = []
        def reduce(self, scope, evidence_snapshot, *, target_structure_ref, now):
            self.calls.append(now)
            identity_scope = scope.to_identity_local_scope(target_structure_ref)
            marker = digest({
                "scope": identity_scope.scope_digest,
                "target": target_structure_ref,
                "issued_at": now.isoformat(),
            })
            receipt = SimpleNamespace(
                receipt_ref="p-id-receipt-sha256:" + marker,
                scope_digest=identity_scope.scope_digest,
                target_structure_ref=target_structure_ref,
                identity_contract_ref="identity-contract:" + target_structure_ref,
                certificate_digest="c" * 64,
                checker_version="checker:p-id:journal-v1",
            )
            proof = LocalProofRecord(
                "proof:p-id:" + marker, identity_scope, ProofKind.STRUCTURAL_IDENTITY,
                (), (), (), receipt.certificate_digest, receipt.checker_version,
                instance_ref=target_structure_ref,
            )
            return SimpleNamespace(
                locked=True, status=PSIdentityLockStatus.LOCKED_WITHIN_SCOPE,
                issues=(), scope_digest=identity_scope.scope_digest,
                proof_record=proof, receipt=receipt,
            )

    evidence_store = SQLiteEvidenceStore(
        tmp_path/"identity-recovery-evidence.db",
        verifier=EVIDENCE_VERIFIER, tenant_ref="tenant:p",
    )
    evidence_store.register_claim(CLAIM)
    reducer = ClockSensitiveIdentityReducer()
    pipeline, _, candidate_store, checker = build_pipeline(
        tmp_path, identity_reducer=reducer,
    )
    pipeline.evidence_store = evidence_store
    for bundle in pipeline.evidence_provider.bundles:
        evidence_store.append_evidence(bundle.record, receipt=bundle.receipt, now=NOW)
    base = make_scope_snapshot(evidence_store)
    scope = replace(
        base,
        object_domain=replace(
            base.object_domain,
            closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
            closure_certificate_ref="proof:closed-local-domain",
        ),
        identity_lock_required=True,
        identity_target_refs=(CLAIM.subject_ref,),
        logic_layer_ref="logic:structure",
        limiting_standard_ref="limit:bounded",
        application_range_ref="range:entity",
        time_window_ref="time:2026",
        rank_ref="rank:local",
    )
    assert scope.validate() == ()
    journal = MemoryRunStore()
    pipeline.run_store = journal
    local_scope_store = SQLiteLocalScopeStore(tmp_path/"identity-recovery-local.db")
    pipeline.local_scope_store = local_scope_store

    first = pipeline.run_scoped(request(), scope, tenant_ref="tenant:p", now=NOW)
    assert len(first.candidates) == 1
    assert len(reducer.calls) == 1
    journal_payload = journal.get(request().request_id).payload
    journal_identity_proof = journal_payload["identity_proofs"][0]
    assert len(journal_payload["identity_bindings"]) == 1
    assert journal_payload["identity_bindings"][0]["proof_ref"] == journal_identity_proof["proof_ref"]
    assert first.identity_lock_status == "LOCKED_WITHIN_SCOPE"
    assert len(first.identity_bindings) == 1
    assert local_scope_store.get_proof(journal_identity_proof["proof_ref"]) is None

    recovered = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW + timedelta(minutes=5),
    )
    assert len(reducer.calls) == 1
    assert recovered.candidates == first.candidates
    assert recovered.identity_lock_status == first.identity_lock_status
    assert recovered.identity_bindings == first.identity_bindings
    assert recovered.proof_revalidation_plan.plan_digest == first.proof_revalidation_plan.plan_digest
    assert all(
        task.proof_ref != journal_identity_proof["proof_ref"]
        for task in recovered.proof_revalidation_plan.tasks
    )
    assert candidate_store.get("candidate:pipeline") is not None
    assert checker.calls == 1


def test_prepared_scoped_run_reuses_journal_created_at_for_p_id_receipt(tmp_path):
    from types import SimpleNamespace
    from lcse_nextgen.locality import LocalProofRecord, ProofKind
    from lcse_nextgen.ps_identity import PSIdentityLockStatus

    class ClockSensitiveIdentityReducer:
        def __init__(self):
            self.calls = []
        def reduce(self, scope, evidence_snapshot, *, target_structure_ref, now):
            self.calls.append(now)
            identity_scope = scope.to_identity_local_scope(target_structure_ref)
            marker = digest({
                "scope": identity_scope.scope_digest,
                "target": target_structure_ref,
                "issued_at": now.isoformat(),
            })
            receipt = SimpleNamespace(
                receipt_ref="p-id-receipt-sha256:" + marker,
                scope_digest=identity_scope.scope_digest,
                target_structure_ref=target_structure_ref,
                identity_contract_ref="identity-contract:" + target_structure_ref,
                certificate_digest="d" * 64,
                checker_version="checker:p-id:prepared-recovery-v1",
            )
            proof = LocalProofRecord(
                "proof:p-id:" + marker, identity_scope, ProofKind.STRUCTURAL_IDENTITY,
                (), (), (), receipt.certificate_digest, receipt.checker_version,
                instance_ref=target_structure_ref,
            )
            return SimpleNamespace(
                locked=True, status=PSIdentityLockStatus.LOCKED_WITHIN_SCOPE,
                issues=(), scope_digest=identity_scope.scope_digest,
                proof_record=proof, receipt=receipt,
            )

    pipeline, evidence_store, _, _ = build_pipeline(tmp_path)
    evidence_store.register_claim(CLAIM)
    base = make_scope_snapshot(evidence_store)
    scope = replace(
        base,
        object_domain=replace(
            base.object_domain,
            closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
            closure_certificate_ref="proof:closed-local-domain",
        ),
        identity_lock_required=True,
        identity_target_refs=(CLAIM.subject_ref,),
        logic_layer_ref="logic:structure",
        limiting_standard_ref="limit:bounded",
        application_range_ref="range:entity",
        time_window_ref="time:2026",
        rank_ref="rank:local",
    )
    assert scope.validate() == ()
    reducer = ClockSensitiveIdentityReducer()
    pipeline.identity_reducer = reducer
    journal = MemoryRunStore()
    pipeline.run_store = journal
    original_run_internal = pipeline._run_internal

    def interrupt_before_generated(*args, **kwargs):
        raise RuntimeError("simulated process interruption before candidate generation")

    pipeline._run_internal = interrupt_before_generated
    try:
        pipeline.run_scoped(request(), scope, tenant_ref="tenant:p", now=NOW)
    except RuntimeError as exc:
        assert "simulated process interruption" in str(exc)
    else:
        raise AssertionError("the simulated interruption did not occur")
    assert journal.get(request().request_id).state == "PREPARED"

    pipeline._run_internal = original_run_internal
    result = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW + timedelta(minutes=5),
    )
    assert len(result.candidates) == 1
    assert reducer.calls == [NOW, NOW]


def test_open_domain_pipeline_runs_real_evidence_backed_p_id_reduction_before_candidate_generation(tmp_path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from lcse_nextgen.proof_certificate_store import InMemoryProofCertificateStore
    from lcse_nextgen.proof_certificate_v2 import P_ID_IDENTITY_NODE_KIND
    from lcse_nextgen.ps_identity import (
        Ed25519PSIdentityReceiptSigner, Ed25519PSIdentityReceiptVerifier,
        PSIdentityReductionService, PSIdentityRecord,
        SnapshotPSReductionProjector,
    )
    from lcse_nextgen.ps_identity_sources import (
        Ed25519PSIdentityTargetContractSigner,
        Ed25519PSIdentityTargetContractVerifier,
        EvidenceBackedPSReductionSourceResolver,
        InMemoryPSIdentityTargetContractStore,
    )

    class MemoryIdentityRecordStore:
        def __init__(self):
            self.records = {}
        def tenant_context(self):
            return "tenant:p"
        def verify_integrity(self):
            return all(record.validate() == () for record in self.records.values())
        def put(self, record, *, now=None):
            assert isinstance(record, PSIdentityRecord)
            assert record.validate() == ()
            key = record.receipt.receipt_ref
            previous = self.records.get(key)
            if previous is not None and previous != record:
                raise ValueError("P_ID_RECORD_IMMUTABLE_CONFLICT")
            self.records[key] = record
            return record
        def get(self, receipt_ref):
            return self.records.get(receipt_ref)

    revocation_verifier = HMACEvidenceRevocationVerifier(
        b"p-id-revocation-key-with-at-least-32-bytes!!", "p-id-revocation:v1",
    )
    pipeline, evidence_store, candidate_store, checker = build_pipeline(
        tmp_path, statuses=(CheckStatus.PASS,),
        revocation_verifier=revocation_verifier,
    )
    # The candidate's own evidence bundle is also one of the frozen P_id source
    # records; the store's append is idempotent and keeps both paths on one snapshot.
    candidate_bundle = None
    second_claim = ClaimRecord(
        "claim:pipeline:other", "entity:other", CLAIM.predicate_ref, "false",
        CLAIM.scope_id, CLAIM.semantics_version,
    )
    third_claim = ClaimRecord(
        "claim:pipeline:other-extra", "entity:other", "predicate:other", "false",
        CLAIM.scope_id, CLAIM.semantics_version,
    )
    evidence_store.register_claim(CLAIM)
    evidence_store.register_claim(second_claim)
    evidence_store.register_claim(third_claim)
    for index, claim in enumerate((CLAIM, second_claim, third_claim)):
        value = "true" if index == 0 else "false"
        payload = {
            "claim_id": claim.claim_id,
            "tenant_ref": "tenant:p",
            "scope_id": claim.scope_id,
            "subject_ref": claim.subject_ref,
            "predicate_ref": claim.predicate_ref,
            "object_ref": value,
            "semantics_version": claim.semantics_version,
        }
        record = EvidenceRecord(
            "evidence:p-id:" + ("a" if index == 0 else "b" if index == 1 else "c"),
            claim.claim_id, "SUPPORTS",
            "source:p-id:" + str(index), "family:p-id:" + str(index),
            claim.scope_id, (NOW - timedelta(minutes=2)).isoformat(),
            payload, digest(payload), EvidenceVerification.VERIFIED,
            (NOW + timedelta(hours=1)).isoformat(),
        )
        receipt = EVIDENCE_VERIFIER.sign(
            record, verified_at=(NOW - timedelta(minutes=1)).isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
        )
        evidence_store.append_evidence(record, receipt=receipt)
        if claim.claim_id == CLAIM.claim_id:
            candidate_bundle = EvidenceBundle(record, receipt)
    outside_claim = ClaimRecord(
        "claim:tenant:outside", "entity:outside", CLAIM.predicate_ref, "true",
        "scope:outside", CLAIM.semantics_version,
    )
    evidence_store.register_claim(outside_claim)
    outside_payload = {
        "claim_id": outside_claim.claim_id,
        "tenant_ref": "tenant:p",
        "scope_id": outside_claim.scope_id,
        "subject_ref": outside_claim.subject_ref,
        "predicate_ref": outside_claim.predicate_ref,
        "object_ref": "true",
        "semantics_version": outside_claim.semantics_version,
    }
    outside_record = EvidenceRecord(
        "evidence:p-id:outside", outside_claim.claim_id, "SUPPORTS",
        "source:p-id:outside", "family:p-id:outside",
        outside_claim.scope_id, (NOW - timedelta(minutes=2)).isoformat(),
        outside_payload, digest(outside_payload), EvidenceVerification.VERIFIED,
        (NOW + timedelta(hours=1)).isoformat(),
    )
    outside_receipt = EVIDENCE_VERIFIER.sign(
        outside_record, verified_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    evidence_store.append_evidence(outside_record, receipt=outside_receipt)
    assert candidate_bundle is not None
    late_payload = dict(candidate_bundle.record.payload)
    late_record = EvidenceRecord(
        "evidence:p-id:late-support",
        CLAIM.claim_id,
        "SUPPORTS",
        "source:p-id:late-support",
        "family:p-id:late-support",
        CLAIM.scope_id,
        (NOW - timedelta(minutes=1)).isoformat(),
        late_payload,
        digest(late_payload),
        EvidenceVerification.VERIFIED,
        (NOW + timedelta(hours=1)).isoformat(),
        ("source-doc:p-id:late-support",),
    )
    late_receipt = EVIDENCE_VERIFIER.sign(
        late_record,
        verified_at=(NOW - timedelta(seconds=30)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    late_bundle = EvidenceBundle(late_record, late_receipt)
    # This evidence is intentionally not in the frozen P_id scope snapshot.
    # It arrives after P_id proof creation and must force identity revalidation.
    class RevokingEvidenceProvider:
        def __init__(self, bundles):
            self.bundles = bundles
            self.revoked = False
            self.calls = 0
            self.error = ""
        def collect(self, candidate, claim, *, now):
            self.calls += 1
            if not self.revoked:
                try:
                    revocation_receipt = revocation_verifier.sign(
                        "evidence:p-id:c", "SOURCE_WITHDRAWN", "revoker:p-id:test",
                        now.isoformat(),
                    )
                    assert evidence_store.revoke_evidence(
                        "evidence:p-id:c", receipt=revocation_receipt,
                    )
                    self.revoked = True
                except Exception as exc:
                    self.error = repr(exc)
            return self.bundles

    pipeline.evidence_provider = RevokingEvidenceProvider((candidate_bundle, late_bundle))

    source_snapshot = evidence_store.snapshot()
    all_claim_refs = tuple(sorted((
        CLAIM.claim_id, second_claim.claim_id, third_claim.claim_id,
    )))
    evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        source_snapshot, claim_ids=all_claim_refs, scope_id=CLAIM.scope_id,
    )
    base = replace(
        make_scope_snapshot(evidence_store),
        evidence_domain=evidence_domain,
        related_claim_refs=tuple(sorted((second_claim.claim_id, third_claim.claim_id))),
    )
    scope = replace(
        base,
        semantic_domain=replace(
            base.semantic_domain,
            bindings=tuple(sorted(
                base.semantic_domain.bindings + (
                    SemanticBinding(
                        "predicate:other", "PREDICATE", "v1",
                        digest({"predicate": "predicate:other"}),
                    ),
                ),
                key=lambda item: item.semantic_ref,
            )),
        ),
        object_domain=replace(
            base.object_domain,
            entries=tuple(sorted(base.object_domain.entries + (
                ObjectDomainEntry(
                    "entity:other", "v1", "type:entity",
                    digest({"entity": "entity:other"}),
                ),
            ), key=lambda item: item.object_ref)),
            closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
            closure_certificate_ref="proof:closed-object-universe:p-id",
        ),
        related_claim_refs=tuple(sorted((second_claim.claim_id, third_claim.claim_id))),
        identity_lock_required=True,
        identity_target_refs=(CLAIM.subject_ref,),
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:local",
        application_range_ref="range:entity",
        time_window_ref="time-window:2026-12",
        rank_ref="rank:local",
    )
    assert scope.validate() == ()
    identity_source_snapshot = evidence_store.snapshot_for_claims(
        scope.claim_refs, scope.scope_id,
    )
    assert identity_source_snapshot.snapshot_digest != source_snapshot.snapshot_digest
    contract_private = Ed25519PrivateKey.generate()
    contract_signer = Ed25519PSIdentityTargetContractSigner(
        contract_private, "ed25519:p-id-target-contract:alpha",
        issuer_ref="issuer:p-id-target-contract:alpha",
    )
    contract_verifier = Ed25519PSIdentityTargetContractVerifier(
        contract_private.public_key(), "ed25519:p-id-target-contract:alpha",
        issuer_ref="issuer:p-id-target-contract:alpha",
    )
    contract = contract_signer.sign({
        "tenant_ref": scope.tenant_ref,
        "scope_id": scope.scope_id,
        "scope_digest": scope.to_identity_local_scope(CLAIM.subject_ref).scope_digest,
        "target_structure_ref": CLAIM.subject_ref,
        "object_domain_digest": scope.object_domain.snapshot_digest,
        "semantic_version": scope.semantic_domain.semantic_version,
        "precision_ref": scope.semantic_domain.precision_ref,
        "logic_layer_ref": scope.logic_layer_ref,
        "limiting_standard_ref": scope.limiting_standard_ref,
        "application_range_ref": scope.application_range_ref,
        "time_window_ref": scope.time_window_ref,
        "rank_ref": scope.rank_ref,
        "target_extension": (CLAIM.subject_ref,),
        "candidate_language_ref": "language:eag-ps",
        "candidate_language_version": "0.2.0",
        "candidate_generator_ref": "eag-ps-finite-enumerator",
        "candidate_generator_version": "0.2.0",
        "schema": ((CLAIM.predicate_ref, "Bool"),),
        "constants": ((CLAIM.predicate_ref, (False, True)),),
        "candidate_language_complete": True,
        "source_evidence_snapshot_digest": identity_source_snapshot.snapshot_digest,
        "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
        "rule_snapshot_ref": scope.rule_snapshot_ref,
        "rule_version": scope.rule_version,
        "rule_snapshot_digest": dict(scope.parameter_digests)["rule_snapshot"],
        "issued_at": (NOW - timedelta(minutes=1)).isoformat(),
        "expires_at": (NOW + timedelta(hours=1)).isoformat(),
    })
    contract_store = InMemoryPSIdentityTargetContractStore("tenant:p")
    contract_store.put(contract)
    source_resolver = EvidenceBackedPSReductionSourceResolver(
        contract_store=contract_store,
        contract_verifier=contract_verifier,
        evidence_verifier=EVIDENCE_VERIFIER,
        revocation_verifier=revocation_verifier,
    )
    projector = SnapshotPSReductionProjector(source_resolver)
    receipt_private = Ed25519PrivateKey.generate()
    receipt_signer = Ed25519PSIdentityReceiptSigner(
        receipt_private, "ed25519:p-id-receipt:alpha",
        issuer_ref="issuer:p-id-receipt:alpha",
        checker_ref="checker:eag-ps-independent:alpha",
    )
    receipt_verifier = Ed25519PSIdentityReceiptVerifier(
        receipt_private.public_key(), "ed25519:p-id-receipt:alpha",
        issuer_ref="issuer:p-id-receipt:alpha",
        checker_ref="checker:eag-ps-independent:alpha",
    )
    identity_record_store = MemoryIdentityRecordStore()
    pipeline.identity_reducer = PSIdentityReductionService(
        projector=projector, signer=receipt_signer,
        receipt_verifier=receipt_verifier, record_store=identity_record_store,
        checker_version="eag-ps-checker:0.2.0",
    )
    pipeline.proof_certificate_store = InMemoryProofCertificateStore()
    pipeline.require_p_id_compositional_certificate = True
    pipeline.run_store = MemoryRunStore()
    pipeline.generator.calls = 0
    real_identity_reduce = pipeline.identity_reducer.reduce
    identity_attempts = {"count": 0}

    def incomplete_once_reduce(
        selected_scope, selected_snapshot, *, target_structure_ref, now,
    ):
        identity_attempts["count"] += 1
        if identity_attempts["count"] == 1:
            return SimpleNamespace(
                status="INCONCLUSIVE",
                ps_status="SEARCH_INCOMPLETE",
                scope_digest=selected_scope.to_identity_local_scope(
                    target_structure_ref,
                ).scope_digest,
                target_structure_ref=target_structure_ref,
                locked=False,
                issues=("P_ID_SEMANTIC_SEARCH_INCOMPLETE:TEST_DEADLINE",),
                checker_status="",
            )
        return real_identity_reduce(
            selected_scope, selected_snapshot,
            target_structure_ref=target_structure_ref, now=now,
        )

    # Keep the concrete P_id service type intact: OpenDomain requires its
    # compositional certificate API, while only the first reduction is faulted.
    pipeline.identity_reducer.reduce = incomplete_once_reduce
    first_attempt = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )
    assert first_attempt.overall_status == "IDENTITY_SEARCH_INCOMPLETE_RETRYABLE"
    assert first_attempt.identity_lock_status == "SEARCH_INCOMPLETE"
    assert pipeline.run_store.get(request().request_id).state == "PREPARED"
    assert pipeline.generator.calls == 0

    result = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )
    journal = pipeline.run_store.get(request().request_id)
    assert journal is not None
    assert journal.payload["identity_bindings"][0]["proof_ref"] == (
        result.identity_bindings[0].proof_ref
    )
    assert journal.payload["identity_proofs"][0]["proof_ref"] == (
        result.identity_bindings[0].proof_ref
    )
    assert pipeline.evidence_provider.calls == 1, result.candidates[0].errors
    assert pipeline.evidence_provider.error == ""
    assert pipeline.evidence_provider.revoked is True
    post_snapshot = evidence_store.snapshot(now=NOW)
    assert any(record.evidence_id == late_record.evidence_id for record in post_snapshot.records)
    assert any(receipt.evidence_id == "evidence:p-id:c" for receipt in post_snapshot.revocation_receipts)
    post_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        post_snapshot, claim_ids=scope.claim_refs, scope_id=scope.scope_id,
    )
    assert post_domain.snapshot_digest != scope.evidence_domain.snapshot_digest
    assert scope.to_identity_local_scope(CLAIM.subject_ref).scope_digest != replace(
        scope, evidence_domain=post_domain,
    ).to_identity_local_scope(CLAIM.subject_ref).scope_digest
    assert result.identity_lock_status == "REVALIDATION_REQUIRED"
    assert result.identity_revalidation_required is True
    assert result.identity_revalidation_target_refs == (CLAIM.subject_ref,)
    assert result.identity_revalidation_scope_digests[0][0] == CLAIM.subject_ref
    assert result.identity_revalidation_scope_evidence_digest != scope.evidence_domain.snapshot_digest
    assert result.identity_revalidation_source_evidence_snapshot_digest != identity_source_snapshot.snapshot_digest
    assert len(result.identity_bindings) == 1
    binding = result.identity_bindings[0]
    assert binding.target_structure_ref == CLAIM.subject_ref
    assert binding.identity_contract_ref == contract.contract_ref
    assert binding.receipt_ref in identity_record_store.records
    stored = identity_record_store.get(binding.receipt_ref)
    assert stored is not None and stored.validate() == ()
    assert binding.compositional_proof_ref.startswith("proof:p-id-composed:")
    assert binding.compositional_certificate_ref == (
        "proof-certificate-sha256:" + binding.compositional_certificate_digest
    )
    compositional_certificate = pipeline.proof_certificate_store.get(
        binding.compositional_certificate_digest,
    )
    assert compositional_certificate is not None
    assert compositional_certificate.validate() == ()
    assert compositional_certificate.nodes[0].node_kind == P_ID_IDENTITY_NODE_KIND
    assert pipeline.proof_certificate_store.verify_integrity()
    assert not result.candidates[0].admissible
    assert result.candidates[0].state is CandidateState.UNRESOLVED
    stored_candidate = candidate_store.get("candidate:pipeline")
    assert stored_candidate.state is CandidateState.UNRESOLVED
    assert stored_candidate.evidence_value is FourValue.UNKNOWN
    assert pipeline.generator.calls == 1
    assert journal.state == "COMPLETED"
    assert journal.payload["identity_revalidation_required"] is True
    assert journal.payload["identity_evidence_snapshot"]["snapshot_digest"] == (
        identity_source_snapshot.snapshot_digest
    )
    assert candidate_store.get("candidate:pipeline").candidate.scope_digest == scope.scope_digest

    recovered = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW + timedelta(minutes=1),
    )
    assert recovered.identity_bindings == result.identity_bindings
    assert recovered.identity_lock_status == "REVALIDATION_REQUIRED"
    assert recovered.identity_revalidation_required is True
    assert recovered.identity_revalidation_target_refs == (CLAIM.subject_ref,)
    assert not recovered.candidates[0].admissible
    assert recovered.candidates[0].state is CandidateState.UNRESOLVED
    assert pipeline.generator.calls == 1

    # Revalidation is a new immutable scope version and a new run. The late
    # evidence is now part of the frozen scope, so a freshly signed contract and
    # P_id proof must be produced before the candidate can be admitted.
    revalidation_now = NOW + timedelta(minutes=2)
    expanded_source_snapshot = evidence_store.snapshot(now=revalidation_now)
    expanded_evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        expanded_source_snapshot,
        claim_ids=scope.claim_refs,
        scope_id=scope.scope_id,
    )
    revoked_entry = next(
        item for item in expanded_evidence_domain.entries
        if item.evidence_ref == "evidence:p-id:c"
    )
    assert revoked_entry.status == "REVOKED"
    expanded_scope = replace(scope, evidence_domain=expanded_evidence_domain)
    expanded_identity_snapshot = evidence_store.snapshot_for_claims(
        scope.claim_refs, scope.scope_id, now=revalidation_now,
    )
    expanded_identity_scope = expanded_scope.to_identity_local_scope(CLAIM.subject_ref)
    expanded_contract = contract_signer.sign({
        "tenant_ref": expanded_scope.tenant_ref,
        "scope_id": expanded_scope.scope_id,
        "scope_digest": expanded_identity_scope.scope_digest,
        "target_structure_ref": CLAIM.subject_ref,
        "object_domain_digest": expanded_scope.object_domain.snapshot_digest,
        "semantic_version": expanded_scope.semantic_domain.semantic_version,
        "precision_ref": expanded_scope.semantic_domain.precision_ref,
        "logic_layer_ref": expanded_scope.logic_layer_ref,
        "limiting_standard_ref": expanded_scope.limiting_standard_ref,
        "application_range_ref": expanded_scope.application_range_ref,
        "time_window_ref": expanded_scope.time_window_ref,
        "rank_ref": expanded_scope.rank_ref,
        "target_extension": (CLAIM.subject_ref,),
        "candidate_language_ref": "language:eag-ps",
        "candidate_language_version": "0.2.0",
        "candidate_generator_ref": "eag-ps-finite-enumerator",
        "candidate_generator_version": "0.2.0",
        "schema": ((CLAIM.predicate_ref, "Bool"),),
        "constants": ((CLAIM.predicate_ref, (False, True)),),
        "candidate_language_complete": True,
        "source_evidence_snapshot_digest": expanded_identity_snapshot.snapshot_digest,
        "scope_evidence_snapshot_digest": expanded_scope.evidence_domain.snapshot_digest,
        "rule_snapshot_ref": expanded_scope.rule_snapshot_ref,
        "rule_version": expanded_scope.rule_version,
        "rule_snapshot_digest": dict(expanded_scope.parameter_digests)["rule_snapshot"],
        "issued_at": revalidation_now.isoformat(),
        "expires_at": (revalidation_now + timedelta(hours=1)).isoformat(),
    })
    assert contract_store.put(expanded_contract)
    revalidated_candidate = replace(
        make_candidate(), candidate_id="candidate:pipeline:revalidated",
    )
    pipeline.generator = FakeGenerator(revalidated_candidate)
    pipeline.evidence_provider = FakeEvidenceProvider((candidate_bundle, late_bundle))
    pipeline.formal_checker = FakeFormalChecker((CheckStatus.PASS,))
    pipeline.candidate_store = SQLiteCandidateStore(
        tmp_path / "candidate-revalidated.db",
        verifier=EVIDENCE_VERIFIER, formal_verifier=FORMAL_VERIFIER,
    )
    pipeline.run_store = MemoryRunStore()
    revalidated = pipeline.run_scoped(
        replace(request(), request_id="request:pipeline:revalidated"),
        expanded_scope, tenant_ref="tenant:p", now=revalidation_now,
    )
    assert revalidated.identity_lock_status == "LOCKED_WITHIN_SCOPE"
    assert revalidated.identity_revalidation_required is False
    assert revalidated.identity_bindings[0].scope_digest == expanded_identity_scope.scope_digest
    assert revalidated.candidates[0].state is CandidateState.VALIDATED_WITHIN_SCOPE
    assert revalidated.candidates[0].admissible
    assert pipeline.generator.calls == 1

    # Object- and semantic-axis revisions must pass through the complete
    # OpenDomain runtime, not merely the reducer unit test. Each revision gets
    # a new participant scope digest and a newly signed immutable contract.
    def run_axis_reproof(reproof_scope, request_suffix, candidate_suffix):
        identity_snapshot = evidence_store.snapshot_for_claims(
            reproof_scope.claim_refs, reproof_scope.scope_id, now=revalidation_now,
        )
        identity_scope = reproof_scope.to_identity_local_scope(CLAIM.subject_ref)
        fresh_contract = contract_signer.sign({
            "tenant_ref": reproof_scope.tenant_ref,
            "scope_id": reproof_scope.scope_id,
            "scope_digest": identity_scope.scope_digest,
            "target_structure_ref": CLAIM.subject_ref,
            "object_domain_digest": reproof_scope.object_domain.snapshot_digest,
            "semantic_version": reproof_scope.semantic_domain.semantic_version,
            "precision_ref": reproof_scope.semantic_domain.precision_ref,
            "logic_layer_ref": reproof_scope.logic_layer_ref,
            "limiting_standard_ref": reproof_scope.limiting_standard_ref,
            "application_range_ref": reproof_scope.application_range_ref,
            "time_window_ref": reproof_scope.time_window_ref,
            "rank_ref": reproof_scope.rank_ref,
            "target_extension": (CLAIM.subject_ref,),
            "candidate_language_ref": "language:eag-ps",
            "candidate_language_version": "0.2.0",
            "candidate_generator_ref": "eag-ps-finite-enumerator",
            "candidate_generator_version": "0.2.0",
            "schema": ((CLAIM.predicate_ref, "Bool"),),
            "constants": ((CLAIM.predicate_ref, (False, True)),),
            "candidate_language_complete": True,
            "source_evidence_snapshot_digest": identity_snapshot.snapshot_digest,
            "scope_evidence_snapshot_digest": reproof_scope.evidence_domain.snapshot_digest,
            "rule_snapshot_ref": reproof_scope.rule_snapshot_ref,
            "rule_version": reproof_scope.rule_version,
            "rule_snapshot_digest": dict(reproof_scope.parameter_digests)["rule_snapshot"],
            "issued_at": revalidation_now.isoformat(),
            "expires_at": (revalidation_now + timedelta(hours=1)).isoformat(),
        })
        assert contract_store.put(fresh_contract)
        candidate = replace(
            make_candidate(), candidate_id="candidate:pipeline:" + candidate_suffix,
        )
        pipeline.generator = FakeGenerator(candidate)
        pipeline.evidence_provider = FakeEvidenceProvider((candidate_bundle, late_bundle))
        pipeline.formal_checker = FakeFormalChecker((CheckStatus.PASS,))
        pipeline.candidate_store = SQLiteCandidateStore(
            tmp_path / ("candidate-" + candidate_suffix + ".db"),
            verifier=EVIDENCE_VERIFIER, formal_verifier=FORMAL_VERIFIER,
        )
        axis_request = replace(
            request(), request_id="request:pipeline:" + request_suffix,
        )
        axis_result = pipeline.run_scoped(
            axis_request, reproof_scope, tenant_ref="tenant:p", now=revalidation_now,
        )
        assert axis_result.identity_lock_status == "LOCKED_WITHIN_SCOPE", (
            axis_result.identity_issues,
            axis_result.identity_ps_status,
            axis_result.identity_checker_status,
        )
        assert axis_result.identity_revalidation_required is False
        assert axis_result.identity_bindings[0].scope_digest == identity_scope.scope_digest
        assert axis_result.identity_bindings[0].identity_contract_ref == fresh_contract.contract_ref
        assert axis_result.candidates[0].admissible
        assert axis_result.candidates[0].state is CandidateState.VALIDATED_WITHIN_SCOPE

        # A journal that substitutes the P_id certificate digest must not
        # recover, even when the surrounding run id and scope are unchanged.
        journal = pipeline.run_store.get(axis_request.request_id)
        assert journal is not None
        original_bindings = [dict(item) for item in journal.payload["identity_bindings"]]
        tampered_bindings = [dict(item) for item in original_bindings]
        tampered_digest = "0" * 64
        tampered_bindings[0]["certificate_digest"] = tampered_digest
        tampered_bindings[0]["certificate_ref"] = "ps-certificate-sha256:" + tampered_digest
        tampered_bindings[0]["compositional_proof_ref"] = "proof:p-id-composed:" + digest({
            "identity_proof_ref": tampered_bindings[0]["proof_ref"],
            "receipt_ref": tampered_bindings[0]["receipt_ref"],
            "scope_digest": tampered_bindings[0]["scope_digest"],
            "certificate_digest": tampered_digest,
        })
        journal.payload["identity_bindings"] = tampered_bindings
        try:
            pipeline.run_scoped(
                axis_request, reproof_scope, tenant_ref="tenant:p",
                now=revalidation_now,
            )
        except ValueError as exc:
            assert str(exc) == "OPEN_DOMAIN_RUN_JOURNAL_P_ID_BINDING_MISMATCH"
        else:
            raise AssertionError("journal certificate substitution must fail closed")
        journal.payload["identity_bindings"] = original_bindings
        assert pipeline.run_scoped(
            axis_request, reproof_scope, tenant_ref="tenant:p",
            now=revalidation_now,
        ) == axis_result
        return axis_result

    object_axis_claim = ClaimRecord(
        "claim:pipeline:object-axis-reproof", "entity:object-axis-reproof",
        CLAIM.predicate_ref, "false", CLAIM.scope_id, CLAIM.semantics_version,
    )
    assert evidence_store.register_claim(object_axis_claim)
    object_axis_payload = {
        "claim_id": object_axis_claim.claim_id,
        "tenant_ref": "tenant:p",
        "scope_id": object_axis_claim.scope_id,
        "subject_ref": object_axis_claim.subject_ref,
        "predicate_ref": object_axis_claim.predicate_ref,
        "object_ref": object_axis_claim.object_ref,
        "semantics_version": object_axis_claim.semantics_version,
    }
    object_axis_record = EvidenceRecord(
        "evidence:p-id:object-axis-reproof", object_axis_claim.claim_id,
        "SUPPORTS", "source:p-id:object-axis-reproof",
        "family:p-id:object-axis-reproof", object_axis_claim.scope_id,
        (revalidation_now - timedelta(minutes=1)).isoformat(),
        object_axis_payload, digest(object_axis_payload),
        EvidenceVerification.VERIFIED,
        (revalidation_now + timedelta(hours=1)).isoformat(),
    )
    object_axis_receipt = EVIDENCE_VERIFIER.sign(
        object_axis_record,
        verified_at=revalidation_now.isoformat(),
        expires_at=(revalidation_now + timedelta(hours=1)).isoformat(),
    )
    assert evidence_store.append_evidence(
        object_axis_record, receipt=object_axis_receipt, now=revalidation_now,
    )
    object_axis_claim_refs = tuple(sorted(
        expanded_scope.claim_refs + (object_axis_claim.claim_id,)
    ))
    object_axis_snapshot = evidence_store.snapshot(now=revalidation_now)
    object_axis_evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        object_axis_snapshot, claim_ids=object_axis_claim_refs,
        scope_id=expanded_scope.scope_id,
    )
    object_revised_scope = replace(
        expanded_scope,
        related_claim_refs=tuple(sorted(
            expanded_scope.related_claim_refs + (object_axis_claim.claim_id,)
        )),
        evidence_domain=object_axis_evidence_domain,
        object_domain=replace(
            expanded_scope.object_domain,
            entries=tuple(sorted(
                expanded_scope.object_domain.entries + (
                    ObjectDomainEntry(
                        "entity:object-axis-reproof", "v1", "type:entity",
                        digest({"entity": "entity:object-axis-reproof"}),
                    ),
                ),
                key=lambda item: item.object_ref,
            )),
            closure_certificate_ref="proof:closed-object-universe:object-axis-reproof",
        ),
    )
    object_reproof = run_axis_reproof(
        object_revised_scope, "object-axis-reproof", "object-axis-reproof",
    )
    assert object_reproof.identity_bindings[0].scope_digest != (
        revalidated.identity_bindings[0].scope_digest
    )

    semantic_revised_scope = replace(
        object_revised_scope,
        semantic_domain=replace(
            object_revised_scope.semantic_domain,
            bindings=tuple(sorted(
                object_revised_scope.semantic_domain.bindings + (
                    SemanticBinding(
                        "predicate:semantic-axis-reproof", "PREDICATE", "v1",
                        digest({"predicate": "predicate:semantic-axis-reproof"}),
                    ),
                ),
                key=lambda item: item.semantic_ref,
            )),
        ),
    )
    semantic_reproof = run_axis_reproof(
        semantic_revised_scope, "semantic-axis-reproof", "semantic-axis-reproof",
    )
    assert semantic_reproof.identity_bindings[0].scope_digest != (
        object_reproof.identity_bindings[0].scope_digest
    )

    # Revoking the identity-decisive support evidence must not reuse the
    # successful proof. A new scope contract is issued, but P_id is now
    # INCONCLUSIVE and OpenDomain must stop before candidate generation.
    revoked_at = datetime.now(timezone.utc).isoformat()
    for evidence_ref in ("evidence:p-id:a", "evidence:p-id:late-support"):
        receipt = revocation_verifier.sign(
            evidence_ref, "SOURCE_WITHDRAWN", "revoker:p-id:target",
            revoked_at,
        )
        assert evidence_store.revoke_evidence(evidence_ref, receipt=receipt)

    blocked_now = datetime.now(timezone.utc) + timedelta(seconds=1)
    blocked_source_snapshot = evidence_store.snapshot(now=blocked_now)
    blocked_evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        blocked_source_snapshot,
        claim_ids=expanded_scope.claim_refs,
        scope_id=expanded_scope.scope_id,
    )
    assert {
        item.evidence_ref for item in blocked_evidence_domain.entries
        if item.status == "REVOKED"
    } >= {"evidence:p-id:a", "evidence:p-id:late-support"}
    blocked_scope = replace(
        expanded_scope, evidence_domain=blocked_evidence_domain,
    )
    blocked_identity_snapshot = evidence_store.snapshot_for_claims(
        blocked_scope.claim_refs, blocked_scope.scope_id, now=blocked_now,
    )
    blocked_identity_scope = blocked_scope.to_identity_local_scope(CLAIM.subject_ref)
    blocked_contract = contract_signer.sign({
        "tenant_ref": blocked_scope.tenant_ref,
        "scope_id": blocked_scope.scope_id,
        "scope_digest": blocked_identity_scope.scope_digest,
        "target_structure_ref": CLAIM.subject_ref,
        "object_domain_digest": blocked_scope.object_domain.snapshot_digest,
        "semantic_version": blocked_scope.semantic_domain.semantic_version,
        "precision_ref": blocked_scope.semantic_domain.precision_ref,
        "logic_layer_ref": blocked_scope.logic_layer_ref,
        "limiting_standard_ref": blocked_scope.limiting_standard_ref,
        "application_range_ref": blocked_scope.application_range_ref,
        "time_window_ref": blocked_scope.time_window_ref,
        "rank_ref": blocked_scope.rank_ref,
        "target_extension": (CLAIM.subject_ref,),
        "candidate_language_ref": "language:eag-ps",
        "candidate_language_version": "0.2.0",
        "candidate_generator_ref": "eag-ps-finite-enumerator",
        "candidate_generator_version": "0.2.0",
        "schema": ((CLAIM.predicate_ref, "Bool"),),
        "constants": ((CLAIM.predicate_ref, (False, True)),),
        "candidate_language_complete": True,
        "source_evidence_snapshot_digest": blocked_identity_snapshot.snapshot_digest,
        "scope_evidence_snapshot_digest": blocked_scope.evidence_domain.snapshot_digest,
        "rule_snapshot_ref": blocked_scope.rule_snapshot_ref,
        "rule_version": blocked_scope.rule_version,
        "rule_snapshot_digest": dict(blocked_scope.parameter_digests)["rule_snapshot"],
        "issued_at": blocked_now.isoformat(),
        "expires_at": (blocked_now + timedelta(hours=1)).isoformat(),
    })
    assert contract_store.put(blocked_contract)

    class CountingProvider:
        def __init__(self):
            self.calls = 0
        def collect(self, candidate, claim, *, now):
            self.calls += 1
            return ()

    pipeline.generator = FakeGenerator(make_candidate())
    pipeline.evidence_provider = CountingProvider()
    pipeline.run_store = MemoryRunStore()
    blocked_request = replace(
        request(), request_id="request:pipeline:identity-evidence-revoked",
    )
    blocked_result = pipeline.run_scoped(
        blocked_request, blocked_scope, tenant_ref="tenant:p", now=blocked_now,
    )
    assert blocked_result.identity_lock_status == "INCONCLUSIVE"
    assert blocked_result.identity_ps_status == "INSUFFICIENT_EVIDENCE"
    assert blocked_result.candidates == ()
    assert blocked_result.identity_issues
    assert pipeline.run_store.get(blocked_request.request_id).state == "IDENTITY_BLOCKED"
    assert pipeline.generator.calls == 0
    assert pipeline.evidence_provider.calls == 0

    blocked_replay = pipeline.run_scoped(
        blocked_request, blocked_scope, tenant_ref="tenant:p",
        now=blocked_now + timedelta(minutes=1),
    )
    assert blocked_replay == blocked_result
    assert pipeline.generator.calls == 0
    assert pipeline.evidence_provider.calls == 0

    conflict_now = blocked_now + timedelta(minutes=2)

    def sign_runtime_identity_contract(runtime_scope, evaluated_at):
        source = evidence_store.snapshot_for_claims(
            runtime_scope.claim_refs, runtime_scope.scope_id, now=evaluated_at,
        )
        identity_scope = runtime_scope.to_identity_local_scope(CLAIM.subject_ref)
        signed_contract = contract_signer.sign({
            "tenant_ref": runtime_scope.tenant_ref,
            "scope_id": runtime_scope.scope_id,
            "scope_digest": identity_scope.scope_digest,
            "target_structure_ref": CLAIM.subject_ref,
            "object_domain_digest": runtime_scope.object_domain.snapshot_digest,
            "semantic_version": runtime_scope.semantic_domain.semantic_version,
            "precision_ref": runtime_scope.semantic_domain.precision_ref,
            "logic_layer_ref": runtime_scope.logic_layer_ref,
            "limiting_standard_ref": runtime_scope.limiting_standard_ref,
            "application_range_ref": runtime_scope.application_range_ref,
            "time_window_ref": runtime_scope.time_window_ref,
            "rank_ref": runtime_scope.rank_ref,
            "target_extension": (CLAIM.subject_ref,),
            "candidate_language_ref": "language:eag-ps",
            "candidate_language_version": "0.2.0",
            "candidate_generator_ref": "eag-ps-finite-enumerator",
            "candidate_generator_version": "0.2.0",
            "schema": ((CLAIM.predicate_ref, "Bool"),),
            "constants": ((CLAIM.predicate_ref, (False, True)),),
            "candidate_language_complete": True,
            "source_evidence_snapshot_digest": source.snapshot_digest,
            "scope_evidence_snapshot_digest": runtime_scope.evidence_domain.snapshot_digest,
            "rule_snapshot_ref": runtime_scope.rule_snapshot_ref,
            "rule_version": runtime_scope.rule_version,
            "rule_snapshot_digest": dict(runtime_scope.parameter_digests)["rule_snapshot"],
            "issued_at": (evaluated_at - timedelta(minutes=1)).isoformat(),
            "expires_at": (evaluated_at + timedelta(hours=1)).isoformat(),
        })
        assert contract_store.put(signed_contract)
        return signed_contract

    class CountingEmptyProvider:
        def __init__(self):
            self.calls = 0
        def collect(self, candidate, claim, *, now):
            self.calls += 1
            return ()

    # Contradictory source evidence is exercised through the real reducer and
    # durable OpenDomain boundary. It must remain CONFLICT/INCONCLUSIVE and
    # short-circuit both candidate generation and evidence collection.
    conflict_payload = dict(candidate_bundle.record.payload)
    conflict_records = tuple(
        EvidenceRecord(
            "evidence:p-id:runtime-conflict:" + polarity.lower(),
            CLAIM.claim_id, polarity,
            "source:p-id:runtime-conflict:" + polarity.lower(),
            "family:p-id:runtime-conflict:" + polarity.lower(),
            CLAIM.scope_id, (conflict_now - timedelta(minutes=1)).isoformat(),
            conflict_payload, digest(conflict_payload), EvidenceVerification.VERIFIED,
            (conflict_now + timedelta(hours=1)).isoformat(),
        )
        for polarity in ("SUPPORTS", "REFUTES")
    )
    for conflict_record in conflict_records:
        conflict_receipt = EVIDENCE_VERIFIER.sign(
            conflict_record, verified_at=conflict_now.isoformat(),
            expires_at=(conflict_now + timedelta(hours=1)).isoformat(),
        )
        assert evidence_store.append_evidence(
            conflict_record, receipt=conflict_receipt, now=conflict_now,
        )
    conflict_snapshot = evidence_store.snapshot(now=conflict_now)
    conflict_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        conflict_snapshot, claim_ids=semantic_revised_scope.claim_refs,
        scope_id=semantic_revised_scope.scope_id,
    )
    conflict_scope = replace(semantic_revised_scope, evidence_domain=conflict_domain)
    assert conflict_scope.validate() == ()
    sign_runtime_identity_contract(conflict_scope, conflict_now)
    pipeline.generator = FakeGenerator(make_candidate())
    pipeline.evidence_provider = CountingEmptyProvider()
    pipeline.formal_checker = FakeFormalChecker((CheckStatus.PASS,))
    pipeline.candidate_store = SQLiteCandidateStore(
        tmp_path / "candidate-runtime-conflict.db",
        verifier=EVIDENCE_VERIFIER, formal_verifier=FORMAL_VERIFIER,
    )
    pipeline.run_store = MemoryRunStore()
    conflict_request = replace(
        request(), request_id="request:pipeline:runtime-conflict",
    )
    conflict_result = pipeline.run_scoped(
        conflict_request, conflict_scope, tenant_ref="tenant:p", now=conflict_now,
    )
    assert conflict_result.identity_lock_status == "INCONCLUSIVE"
    assert conflict_result.identity_ps_status == "EVIDENCE_CONFLICT"
    assert conflict_result.candidates == ()
    assert pipeline.generator.calls == 0
    assert pipeline.evidence_provider.calls == 0
    assert pipeline.run_store.get(conflict_request.request_id).state == "IDENTITY_BLOCKED"
    conflict_replay = pipeline.run_scoped(
        conflict_request, conflict_scope, tenant_ref="tenant:p", now=conflict_now,
    )
    assert conflict_replay == conflict_result
    assert pipeline.generator.calls == 0
    assert pipeline.evidence_provider.calls == 0

    # Expiry is also evaluated at the full P_id/OpenDomain boundary. Old
    # receipts and records become insufficient evidence; they are never
    # coerced to FALSE and cannot trigger candidate generation.
    expiry_now = conflict_now + timedelta(hours=2)
    expired_snapshot = evidence_store.snapshot(now=expiry_now)
    expired_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        expired_snapshot, claim_ids=semantic_revised_scope.claim_refs,
        scope_id=semantic_revised_scope.scope_id,
    )
    expired_scope = replace(semantic_revised_scope, evidence_domain=expired_domain)
    assert expired_scope.validate() == ()
    sign_runtime_identity_contract(expired_scope, expiry_now)
    pipeline.generator = FakeGenerator(make_candidate())
    pipeline.evidence_provider = CountingEmptyProvider()
    pipeline.formal_checker = FakeFormalChecker((CheckStatus.PASS,))
    pipeline.candidate_store = SQLiteCandidateStore(
        tmp_path / "candidate-runtime-expired.db",
        verifier=EVIDENCE_VERIFIER, formal_verifier=FORMAL_VERIFIER,
    )
    pipeline.run_store = MemoryRunStore()
    expired_request = replace(
        request(), request_id="request:pipeline:runtime-expired",
    )
    expired_result = pipeline.run_scoped(
        expired_request, expired_scope, tenant_ref="tenant:p", now=expiry_now,
    )
    assert expired_result.identity_lock_status == "INCONCLUSIVE"
    assert expired_result.identity_ps_status == "INSUFFICIENT_EVIDENCE"
    assert expired_result.candidates == ()
    assert pipeline.generator.calls == 0
    assert pipeline.evidence_provider.calls == 0
    assert pipeline.run_store.get(expired_request.request_id).state == "IDENTITY_BLOCKED"
    assert pipeline.run_scoped(
        expired_request, expired_scope, tenant_ref="tenant:p", now=expiry_now,
    ) == expired_result


@pytest.mark.parametrize(
    ("identity_status", "ps_status", "checker_status", "issue"),
    (
        ("INCONCLUSIVE", "EVIDENCE_CONFLICT", "CONFLICT", "P_ID_EVIDENCE_CONFLICT"),
        ("INCONCLUSIVE", "SEARCH_BUDGET_EXCEEDED", "BUDGET_EXHAUSTED", "P_ID_SOLVER_RESOURCE_LIMIT"),
        ("REJECTED", "CONTRACT_INVALID", "REJECTED", "P_ID_IDENTITY_CONTRACT_INVALID"),
        ("BOUNDED_ONLY", "BOUNDED_ONLY", "BOUNDED_ONLY", "P_ID_BOUNDED_ONLY"),
        ("NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE", "NOT_REPRESENTABLE", "NOT_REPRESENTABLE", "P_ID_NOT_REPRESENTABLE"),
    ),
)
def test_scoped_p_id_inconclusive_returns_durable_typed_blocked_result(
    tmp_path, identity_status, ps_status, checker_status, issue,
):
    pipeline, evidence_store, candidate_store, _ = build_pipeline(tmp_path)
    evidence_store.register_claim(CLAIM)
    base = make_scope_snapshot(evidence_store)
    scope = replace(
        base,
        object_domain=replace(
            base.object_domain,
            closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
            closure_certificate_ref="proof:closed-object-universe:p-id-blocked",
        ),
        identity_lock_required=True,
        identity_target_refs=(CLAIM.subject_ref,),
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:local",
        application_range_ref="range:entity",
        time_window_ref="time-window:2026-12",
        rank_ref="rank:local",
    )
    assert scope.validate() == ()

    class InconclusiveIdentityReducer:
        def __init__(self):
            self.calls = 0
        def reduce(self, scope_snapshot, evidence_snapshot, *, target_structure_ref, now):
            self.calls += 1
            return SimpleNamespace(
                locked=False,
                status=identity_status,
                scope_digest=scope_snapshot.to_identity_local_scope(
                    target_structure_ref,
                ).scope_digest,
                target_structure_ref=target_structure_ref,
                issues=(issue,),
                ps_status=ps_status,
                checker_status=checker_status,
            )

    reducer = InconclusiveIdentityReducer()
    pipeline.identity_reducer = reducer
    pipeline.run_store = MemoryRunStore()
    first = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )
    assert first.identity_lock_status == identity_status
    assert first.overall_status == "IDENTITY_" + identity_status
    assert first.identity_ps_status == ps_status
    assert first.identity_checker_status == checker_status
    assert first.identity_issues == (issue,)
    assert first.candidates == ()
    assert pipeline.generator.calls == 0
    assert pipeline.run_store.get(request().request_id).state == "IDENTITY_BLOCKED"

    recovered = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW + timedelta(minutes=1),
    )
    assert recovered == first
    assert reducer.calls == 1
    assert pipeline.generator.calls == 0
    assert candidate_store.get("candidate:pipeline") is None


def test_candidate_result_presentation_preserves_unknown_conflict_scope_invalid_and_resource_states():
    from lcse_nextgen.open_domain import (
        OpenDomainCandidateResult, OpenDomainRunResult,
        _run_result_from_payload, _run_result_to_payload,
    )

    def candidate(candidate_id, state, value, *, admissible=False, errors=(), reason=""):
        return OpenDomainCandidateResult(
            candidate_id, state, 1, admissible, value, "a" * 64, "b" * 64,
            tuple(errors), reason,
        )

    results = (
        candidate(
            "candidate:accepted", CandidateState.VALIDATED_WITHIN_SCOPE, "TRUE",
            admissible=True, reason="FORMALLY_WELL_FORMED_AND_EVIDENCE_SUPPORTED_WITHIN_SCOPE",
        ),
        candidate(
            "candidate:unknown", CandidateState.UNRESOLVED, "UNKNOWN",
            reason="EVIDENCE_INSUFFICIENT",
        ),
        candidate(
            "candidate:conflict", CandidateState.EVIDENCE_CONFLICT, "CONFLICT",
            reason="EVIDENCE_CONFLICT",
        ),
        candidate(
            "candidate:scope", CandidateState.UNRESOLVED, "UNKNOWN",
            errors=("CANDIDATE_SCOPE_MISMATCH",),
        ),
        candidate(
            "candidate:invalid", CandidateState.REJECTED, "FALSE",
            reason="FORMAL_CHECK_FAILED",
        ),
        candidate(
            "candidate:resource", CandidateState.UNRESOLVED, "UNKNOWN",
            errors=("CANDIDATE_RESOURCE_BUDGET_EXCEEDED",),
        ),
        candidate(
            "candidate:false", CandidateState.REJECTED, "FALSE",
            reason="EVIDENCE_REFUTES_CANDIDATE",
        ),
    )
    assert tuple(item.presentation_status for item in results) == (
        "ADMISSIBLE", "UNKNOWN", "CONFLICT", "OUT_OF_SCOPE",
        "INVALID", "RESOURCE_LIMIT", "FALSE",
    )

    run_result = OpenDomainRunResult(
        "request:presentation", "claim:presentation", "scope:presentation",
        results, NOW.isoformat(), "c" * 64,
    )
    recovered = _run_result_from_payload(_run_result_to_payload(run_result))
    assert recovered == run_result
    assert tuple(item.presentation_status for item in recovered.candidates) == tuple(
        item.presentation_status for item in results
    )
    tampered = _run_result_to_payload(run_result)
    tampered["candidates"][0]["presentation_status"] = "UNKNOWN"
    try:
        _run_result_from_payload(tampered)
    except ValueError as exc:
        assert str(exc) == "OPEN_DOMAIN_RUN_RESULT_CANDIDATE_PRESENTATION_MISMATCH"
    else:
        raise AssertionError("tampered candidate presentation status was accepted")


def test_open_domain_candidate_conflict_is_explicit_and_journal_replay_stable(tmp_path):
    support = make_bundle()
    payload = {"assertion": "not-active"}
    refute_record = EvidenceRecord(
        "evidence:pipeline:refute", CLAIM.claim_id, "REFUTES",
        "source:pipeline:refute", "family:pipeline:refute",
        CLAIM.scope_id, (NOW - timedelta(minutes=1)).isoformat(),
        payload, digest(payload), EvidenceVerification.VERIFIED,
        (NOW + timedelta(hours=1)).isoformat(), ("source-doc:pipeline:refute",),
    )
    refute_receipt = EVIDENCE_VERIFIER.sign(
        refute_record,
        verified_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    refute = EvidenceBundle(refute_record, refute_receipt)
    pipeline, evidence_store, candidate_store, _ = build_pipeline(tmp_path)
    pipeline.evidence_provider = FakeEvidenceProvider((support, refute))
    pipeline.run_store = MemoryRunStore()

    first = pipeline.run(request(), now=NOW)
    candidate = first.candidates[0]
    assert candidate.state is CandidateState.EVIDENCE_CONFLICT
    assert candidate.evidence_value == FourValue.CONFLICT.value
    assert candidate.presentation_status == "CONFLICT"
    assert candidate.reason == "EVIDENCE_CONFLICT"
    assert candidate.admissible is False
    assert candidate_store.get(candidate.candidate_id).state is CandidateState.EVIDENCE_CONFLICT
    assert pipeline.run_store.get(request().request_id).state == "COMPLETED"

    recovered = pipeline.run(request(), now=NOW + timedelta(minutes=1))
    assert recovered == first
    assert recovered.candidates[0].presentation_status == "CONFLICT"
    assert pipeline.generator.calls == 1
    assert evidence_store.verify_integrity()
    assert candidate_store.verify_integrity()


def test_scoped_candidate_unknown_is_source_path_and_journal_stable(tmp_path):
    pipeline, evidence_store, candidate_store, _ = build_pipeline(tmp_path)
    assert evidence_store.register_claim(CLAIM)
    scope = make_scope_snapshot(evidence_store)
    pipeline.evidence_provider = FakeEvidenceProvider(())
    pipeline.run_store = MemoryRunStore()

    first = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )
    candidate = first.candidates[0]
    assert candidate.state is CandidateState.UNRESOLVED
    assert candidate.evidence_value == FourValue.UNKNOWN.value
    assert candidate.presentation_status == "UNKNOWN"
    assert candidate.admissible is False
    stored = candidate_store.get(candidate.candidate_id)
    assert stored is not None and not candidate_store.is_admissible(candidate.candidate_id, now=NOW)
    assert pipeline.run_store.get(request().request_id).state == "COMPLETED"

    recovered = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )
    assert recovered == first
    assert recovered.candidates[0].presentation_status == "UNKNOWN"
    assert pipeline.generator.calls == 1


def test_scoped_candidate_resource_limit_is_source_path_and_journal_stable(tmp_path):
    pipeline, evidence_store, candidate_store, _ = build_pipeline(tmp_path)
    assert evidence_store.register_claim(CLAIM)
    scope = make_scope_snapshot(evidence_store)

    class ResourceLimitChecker:
        def assess(self, candidate, *, scope_id, now):
            raise ValueError("CANDIDATE_RESOURCE_BUDGET_EXCEEDED")

    pipeline.evidence_provider = FakeEvidenceProvider(())
    pipeline.formal_checker = ResourceLimitChecker()
    pipeline.run_store = MemoryRunStore()
    first = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )
    candidate = first.candidates[0]
    assert candidate.presentation_status == "RESOURCE_LIMIT"
    assert "CANDIDATE_RESOURCE_BUDGET_EXCEEDED" in candidate.errors
    assert candidate.admissible is False
    assert pipeline.run_store.get(request().request_id).state == "COMPLETED"
    stored = candidate_store.get(candidate.candidate_id)
    assert stored is not None and not candidate_store.is_admissible(candidate.candidate_id, now=NOW)

    recovered = pipeline.run_scoped(
        request(), scope, tenant_ref="tenant:p", now=NOW,
    )
    assert recovered == first
    assert recovered.candidates[0].presentation_status == "RESOURCE_LIMIT"
    assert pipeline.generator.calls == 1
