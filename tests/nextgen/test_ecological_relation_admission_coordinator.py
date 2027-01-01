from dataclasses import dataclass, replace
from datetime import datetime, timezone
from types import SimpleNamespace

from lcse_nextgen.ecological_relation_admission import EcologicalRelationAdmissionDecision
from lcse_nextgen.ecological_relation_admission_coordinator import (
    EcologicalRelationAdmissionCoordinator,
)
from lcse_nextgen.locality import LocalProofRecord, ProofKind
from lcse_nextgen.proof_revalidation import ProofRevalidationStatus

from test_ecological_relation_replay_service import TENANT, _proof, _scopes


NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
PLAN_CREATED_AT = datetime(2026, 12, 23, 11, 0, tzinfo=timezone.utc)


@dataclass(frozen=True)
class _ScopeSnapshot:
    tenant_ref: str
    scope_id: str
    scope_digest: str
    target_contract_ref: str
    relation_constraints: tuple
    local_scope: object

    def validate(self):
        return ()

    def to_local_scope(self):
        return self.local_scope


class _ProofStore:
    def __init__(self, proofs):
        self.proofs = {proof.proof_ref: proof for proof in proofs}

    def get_proof(self, proof_ref):
        proof = self.proofs.get(proof_ref)
        return None if proof is None else SimpleNamespace(proof=proof)


class _ReplayService:
    def __init__(self, store, local_store):
        self.revalidation_store = store
        self.local_scope_store = local_store
        self.calls = []

    def replay(
        self, delta, historical_proofs, *, required_proof_refs, now, plan_created_at,
        task_dependencies=None,
    ):
        self.calls.append((delta, historical_proofs, required_proof_refs, now, plan_created_at))
        return SimpleNamespace(
            plan_id="proof-revalidation-plan:stable",
            status=ProofRevalidationStatus.PASS,
            task_statuses=tuple(
                ("proof-revalidation-task:" + str(i), "PASS")
                for i, _ in enumerate(required_proof_refs)
            ),
            issues=(),
            replay_passed=True,
        )


class _Gate:
    def __init__(self, replay_store, local_store, contract_store, artifact_store, certificate_store):
        self.revalidation_store = replay_store
        self.local_scope_store = local_store
        self.target_contract_store = contract_store
        self.artifact_store = artifact_store
        self.certificate_store = certificate_store
        self.calls = []
        self.preflight_passed = True

    def preflight(self, scope_snapshot, *, now, evidence_snapshot_digest=None, rule_snapshot_digest=None):
        decision = EcologicalRelationAdmissionDecision(
            "INCONCLUSIVE",
            "relation:eco-replay",
            scope_snapshot.scope_digest,
            "f" * 64,
            "",
            ("proof:p-id:A", "proof:p-id:B"),
            () if self.preflight_passed else (
                "ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_FORMALIZED",
            ),
        )
        return SimpleNamespace(passed=self.preflight_passed, decision=decision)

    def evaluate(
        self, scope_snapshot, replay_result, *, now,
        evidence_snapshot_digest=None, rule_snapshot_digest=None,
        proof_replay_bundle=None,
    ):
        self.calls.append((scope_snapshot, replay_result, now, proof_replay_bundle))
        return EcologicalRelationAdmissionDecision(
            "INCONCLUSIVE" if proof_replay_bundle is not None else "SATISFIED",
            "relation:eco-replay",
            scope_snapshot.scope_digest,
            "f" * 64,
            replay_result.plan_id,
            ("proof:p-id:A", "proof:p-id:B"),
            ("ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_FORMALIZED",)
            if proof_replay_bundle is not None else (),
        )


def _coordinator(*, include_local=True):
    old_scope, new_scope = _scopes()
    root = replace(
        _proof(),
        proof_ref="proof:relation-root",
        proof_kind=ProofKind.INSTANCE,
        dependency_refs=(),
        certificate_digest="d" * 64,
    )
    local = replace(
        _proof(),
        proof_ref="proof:local-obligation",
        dependency_refs=(),
        certificate_digest="e" * 64,
    )
    local_store = _ProofStore((root, local) if include_local else (root,))
    replay_store = SimpleNamespace(get_proof=lambda proof_ref: None)
    replay = _ReplayService(replay_store, local_store)
    contract = SimpleNamespace(
        ecological_relation_artifact_digest="f" * 64,
    )
    artifact = SimpleNamespace(
        content_digest="f" * 64,
        certificate_digest="d" * 64,
        tenant_ref=TENANT,
        scope_id=new_scope.scope_id,
        relation_ref="relation:eco-replay",
        required_proof_refs=("proof:local-obligation",),
        participant_identity_bindings=(
            SimpleNamespace(proof_ref="proof:p-id:A"),
            SimpleNamespace(proof_ref="proof:p-id:B"),
        ),
        proof_reference_bindings=(
            SimpleNamespace(
                source_kind="LOCAL_PROOF_CERTIFICATE",
                proof_ref="proof:local-obligation",
            ),
            SimpleNamespace(
                source_kind="P_ID_RECEIPT",
                proof_ref="proof:p-id:A",
            ),
            SimpleNamespace(
                source_kind="P_ID_RECEIPT",
                proof_ref="proof:p-id:B",
            ),
        ),
        validate=lambda: (),
    )
    certificate = SimpleNamespace(
        certificate_digest="d" * 64,
        proof_ref="proof:relation-root",
        validate=lambda: (),
    )
    contract_store = SimpleNamespace(get=lambda ref: contract)
    artifact_store = SimpleNamespace(get_by_digest=lambda digest: artifact)
    certificate_store = SimpleNamespace(get=lambda digest: certificate)
    gate = _Gate(
        replay_store, local_store, contract_store, artifact_store, certificate_store,
    )
    coordinator = EcologicalRelationAdmissionCoordinator(replay, gate)
    constraint = SimpleNamespace(
        relation_ref="relation:eco-replay",
        proof_target_contract_ref="proof-target-contract:eco-replay",
    )
    scope = _ScopeSnapshot(
        tenant_ref=TENANT,
        scope_id=new_scope.scope_id,
        scope_digest="a" * 64,
        target_contract_ref="proof-target-contract:eco-replay",
        relation_constraints=(constraint,),
        local_scope=new_scope,
    )
    return coordinator, replay, gate, scope


def test_coordinator_replays_root_and_local_obligation_proofs_not_p_id_edges():
    coordinator, replay, gate, scope = _coordinator()
    decision = coordinator.evaluate(
        scope, now=NOW, plan_created_at=PLAN_CREATED_AT,
    )

    assert decision.satisfied
    assert len(replay.calls) == 1
    delta, proofs, required_refs, now, plan_created_at = replay.calls[0]
    assert delta.new_scope == scope.local_scope
    assert {proof.proof_ref for proof in proofs} == {
        "proof:relation-root", "proof:local-obligation",
    }
    assert required_refs == ("proof:local-obligation", "proof:relation-root")
    assert "proof:p-id:A" not in required_refs
    assert "proof:p-id:B" not in required_refs
    assert now == NOW
    assert plan_created_at == PLAN_CREATED_AT
    assert len(gate.calls) == 1



def test_coordinator_reads_back_root_bundle_when_root_replay_is_inconclusive(monkeypatch):
    from lcse_nextgen import ecological_relation_admission_coordinator as coordinator_module
    from lcse_nextgen.relation_semantics import EcologicalRelationKind

    coordinator, replay, gate, scope = _coordinator()
    artifact = coordinator.artifact_store.get_by_digest("f" * 64)
    artifact.required_proof_refs = ()
    artifact.proof_reference_bindings = tuple(
        binding for binding in artifact.proof_reference_bindings
        if binding.source_kind == "P_ID_RECEIPT"
    )
    relation = SimpleNamespace(
        relation_ref="relation:eco-replay",
        proof_target_contract_ref="proof-target-contract:eco-replay",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
    )
    scope = replace(scope, relation_constraints=(relation,))

    root = coordinator.local_scope_store.get_proof("proof:relation-root").proof
    root_task = SimpleNamespace(task_id="proof-revalidation-task:root", proof_ref=root.proof_ref)
    replay_plan = SimpleNamespace(
        plan_id="proof-revalidation-plan:stable",
        tasks=(root_task,),
        validate=lambda: (),
    )
    receipt_digest = "c" * 64
    bundle_digest = "b" * 64
    task_record = SimpleNamespace(status="INCONCLUSIVE", receipt_digest=receipt_digest)
    receipt = SimpleNamespace(
        task_id=root_task.task_id,
        proof_ref=root.proof_ref,
        status=ProofRevalidationStatus.INCONCLUSIVE,
        input_bundle_digest=bundle_digest,
        validate=lambda: (),
    )

    class _ReadbackStore:
        def get_proof(self, proof_ref):
            return coordinator.local_scope_store.get_proof(proof_ref)

        def get_plan(self, plan_id):
            return replay_plan if plan_id == replay_plan.plan_id else None

        def get_task_record(self, task_id):
            return task_record if task_id == root_task.task_id else None

        def get_receipt(self, digest):
            return receipt if digest == receipt_digest else None

    class _FakeBundle:
        def __init__(self):
            self.bundle_digest = bundle_digest
            self.plan = replay_plan
            self.task = root_task
            self.proof = root
            self.certificate = coordinator.certificate_store.get(root.certificate_digest)
            self.new_scope_snapshot = scope

        def validate(self):
            return ()

    bundle = _FakeBundle()

    class _BundleStore:
        def __init__(self):
            self.lookups = []

        def tenant_context(self):
            return TENANT

        def verify_integrity(self):
            return True

        def get_by_digest(self, digest):
            self.lookups.append(digest)
            return bundle if digest == bundle_digest else None

    store = _ReadbackStore()
    replay.revalidation_store = store
    gate.revalidation_store = store
    replay.replay = lambda *args, **kwargs: SimpleNamespace(
        plan_id=replay_plan.plan_id,
        status=ProofRevalidationStatus.INCONCLUSIVE,
        task_statuses=(("proof-revalidation-task:root", "INCONCLUSIVE"),),
        issues=("ROOT_SEMANTICS_NOT_FORMALIZED",),
        replay_passed=False,
    )
    bundle_store = _BundleStore()
    monkeypatch.setattr(coordinator_module, "ProofReplayInputBundle", _FakeBundle)
    coordinator = EcologicalRelationAdmissionCoordinator(
        replay, gate, proof_replay_bundle_store=bundle_store,
    )

    decision = coordinator.evaluate(
        scope, now=NOW, plan_created_at=PLAN_CREATED_AT,
    )

    assert decision.status == "INCONCLUSIVE"
    assert bundle_store.lookups == [bundle_digest]
    assert len(gate.calls) == 1
    assert gate.calls[0][3] is bundle

def test_coordinator_fails_closed_when_historical_relation_proof_is_missing():
    coordinator, replay, gate, scope = _coordinator(include_local=False)
    decision = coordinator.evaluate(scope, now=NOW, plan_created_at=PLAN_CREATED_AT)

    assert decision.status == "INCONCLUSIVE"
    assert decision.issues == ("ECOLOGICAL_COORDINATOR_HISTORICAL_PROOF_MISSING",)
    assert not replay.calls
    assert gate.calls == []


def test_coordinator_requires_replay_and_gate_to_share_durable_stores():
    coordinator, replay, gate, scope = _coordinator()
    gate.revalidation_store = object()
    try:
        EcologicalRelationAdmissionCoordinator(replay, gate)
    except ValueError as exc:
        assert "STORE_WIRING_MISMATCH" in str(exc)
    else:
        raise AssertionError("mismatched replay and gate stores were accepted")


def test_coordinator_stops_before_replay_when_signed_semantic_preflight_fails():
    coordinator, replay, gate, scope = _coordinator()
    gate.preflight_passed = False

    decision = coordinator.evaluate(scope, now=NOW, plan_created_at=PLAN_CREATED_AT)

    assert decision.status == "INCONCLUSIVE"
    assert decision.issues == (
        "ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_FORMALIZED",
    )
    assert not replay.calls
    assert gate.calls == []



def test_coordinator_requires_worker_verified_v6_bundle_store_for_environment_derivation():
    from lcse_nextgen.relation_semantics import EcologicalRelationKind

    coordinator, replay, gate, scope = _coordinator()
    relation = SimpleNamespace(
        relation_ref="relation:eco-replay",
        proof_target_contract_ref="proof-target-contract:eco-replay",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
    )
    scope = replace(scope, relation_constraints=(relation,))

    decision = coordinator.evaluate(scope, now=NOW, plan_created_at=PLAN_CREATED_AT)

    assert decision.status == "INCONCLUSIVE"
    assert decision.issues == ("ECOLOGICAL_COORDINATOR_V6_BUNDLE_STORE_REQUIRED",)
    assert len(replay.calls) == 0
    assert gate.calls == []



def test_coordinator_requires_worker_verified_v6_bundle_store_for_environment_evolution():
    from lcse_nextgen.relation_semantics import EcologicalRelationKind

    coordinator, replay, gate, scope = _coordinator()
    relation = SimpleNamespace(
        relation_ref="relation:eco-evolution",
        proof_target_contract_ref="proof-target-contract:eco-evolution",
        relation_kind=EcologicalRelationKind.ENVIRONMENT_EVOLUTION,
    )
    scope = replace(scope, relation_constraints=(relation,))

    decision = coordinator.evaluate(scope, now=NOW, plan_created_at=PLAN_CREATED_AT)

    assert decision.status == "INCONCLUSIVE"
    assert decision.issues == ("ECOLOGICAL_COORDINATOR_V6_BUNDLE_STORE_REQUIRED",)
    assert len(replay.calls) == 0
    assert gate.calls == []
