from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from lcse_nextgen.locality import (
    LocalProofRecord, LocalScope, ProofKind, ScopeExpansionDelta,
)
from lcse_nextgen.proof_revalidation import (
    HMACProofRevalidationVerifier, ProofRevalidationCoordinator,
    ProofRevalidationStatus,
)
from lcse_nextgen.ecological_relation_replay_service import (
    EcologicalRelationProofReplayService,
)


NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
TENANT = "tenant:eco-replay"


def _scopes():
    old = LocalScope(
        scope_id="scope:eco-replay",
        target_ref="target:eco-replay",
        anchor_ref="anchor:eco-replay",
        universe_ref="universe:old",
        semantic_version="sem:eco-replay",
        rule_version="rules:eco-replay",
        evidence_snapshot_digest="a" * 64,
        precision_ref="precision:exact",
        assumptions=("assumption:source",),
        tenant_ref=TENANT,
        target_contract_ref="proof-target-contract:eco-replay",
    )
    new = replace(
        old,
        universe_ref="universe:new",
        evidence_snapshot_digest="e" * 64,
        relation_constraints_digest="b" * 64,
    )
    return old, new


def _proof():
    old, _ = _scopes()
    return LocalProofRecord(
        proof_ref="proof:historical-eco",
        scope=old,
        proof_kind=ProofKind.INSTANCE,
        dependency_refs=("dependency:source",),
        evidence_refs=("evidence:source",),
        assumption_refs=("assumption:source",),
        certificate_digest="c" * 64,
        checker_version="checker:2",
    )


@dataclass
class _TaskRecord:
    status: str
    outcome: object = None
    receipt_digest: str = ""


class _RevalidationStore:
    def __init__(self):
        self.plans = {}
        self.proofs = {}
        self.tasks = {}
        self.receipts = {}
    def tenant_context(self):
        return TENANT
    def verify_integrity(self, verifier=None):
        return True
    def register_plan(self, plan, proofs, *, now=None):
        self.plans[plan.plan_id] = plan
        self.proofs.update({proof.proof_ref: proof for proof in proofs})
        for task in plan.tasks:
            self.tasks.setdefault(task.task_id, _TaskRecord("PENDING"))
        return True
    def get_task_record(self, task_id):
        return self.tasks.get(task_id)
    def get_receipt(self, receipt_digest):
        return self.receipts.get(receipt_digest)


class _LocalScopeStore:
    def __init__(self, scope):
        self.scope = scope
        self.proofs = {}
    def tenant_context(self):
        return TENANT
    def verify_integrity(self):
        return True
    def get_scope(self, scope_id):
        if scope_id != self.scope.scope_id:
            return None
        return SimpleNamespace(scope=self.scope)
    def record_proof(self, proof, *, now=None):
        if proof.scope.scope_digest != self.scope.scope_digest:
            raise ValueError("SCOPE_MISMATCH")
        self.proofs.setdefault(proof.proof_ref, proof)
        return SimpleNamespace(proof=proof)
    def get_proof(self, proof_ref):
        proof = self.proofs.get(proof_ref)
        return None if proof is None else SimpleNamespace(proof=proof)


class _Worker:
    def __init__(self, store, status=ProofRevalidationStatus.PASS):
        self.store = store
        self.status = status
        self.verifier = HMACProofRevalidationVerifier(
            b"ecological-replay-test-key-with-32-bytes-minimum",
            "checker:eco-replay",
        )
    def run_once(self, *, limit=1):
        for plan in self.store.plans.values():
            for task in plan.tasks[:limit]:
                if self.store.tasks[task.task_id].status != "PENDING":
                    continue
                historical = self.store.proofs[task.proof_ref]
                receipt = self.verifier.sign(
                    task,
                    status=self.status,
                    checker_version="2.0",
                    issued_at=NOW.isoformat(),
                    expires_at=(NOW + timedelta(hours=1)).isoformat(),
                    certificate_digest="d" * 64,
                    dependency_refs=tuple(sorted(historical.dependency_refs)),
                    evidence_refs=tuple(sorted(historical.evidence_refs)),
                    assumption_refs=tuple(sorted(historical.assumption_refs)),
                    input_bundle_digest="e" * 64,
                )
                outcome = ProofRevalidationCoordinator.apply_receipt(
                    plan, task, historical, receipt, self.verifier,
                    now=NOW + timedelta(minutes=1),
                )
                self.store.receipts[receipt.receipt_digest] = receipt
                self.store.tasks[task.task_id] = _TaskRecord(
                    self.status.value, outcome, receipt.receipt_digest,
                )
        return ()


def _service(status=ProofRevalidationStatus.PASS):
    _, new_scope = _scopes()
    revalidation_store = _RevalidationStore()
    worker = _Worker(revalidation_store, status)
    local_store = _LocalScopeStore(new_scope)
    service = EcologicalRelationProofReplayService(
        revalidation_store, worker, local_store,
    )
    return service, local_store


def test_ecological_replay_persists_only_checker_attested_new_scope_proofs():
    service, local_store = _service()
    _, new_scope = _scopes()
    result = service.replay(
        ScopeExpansionDelta(new_scope, revoked_evidence_refs=("evidence:source",)),
        (_proof(),),
        now=NOW,
    )
    assert result.status is ProofRevalidationStatus.PASS
    assert result.replay_passed
    assert len(result.new_proofs) == 1
    new_proof = result.new_proofs[0]
    assert new_proof.proof_ref != "proof:historical-eco"
    assert new_proof.scope.scope_digest == new_scope.scope_digest
    assert local_store.get_proof(new_proof.proof_ref).proof == new_proof


def test_ecological_replay_never_persists_new_proof_for_nonpass_receipt():
    service, local_store = _service(ProofRevalidationStatus.INCONCLUSIVE)
    _, new_scope = _scopes()
    result = service.replay(
        ScopeExpansionDelta(new_scope, added_object_refs=("object:new",)),
        (_proof(),),
        now=NOW,
    )
    assert result.status is ProofRevalidationStatus.INCONCLUSIVE
    assert not result.replay_passed
    assert result.new_proofs == ()
    assert local_store.proofs == {}


def test_ecological_replay_requires_already_committed_relation_bound_scope():
    service, _ = _service()
    _, new_scope = _scopes()
    uncommitted = replace(new_scope, relation_constraints_digest="")
    try:
        service.replay(
            ScopeExpansionDelta(uncommitted, revoked_evidence_refs=("evidence:source",)),
            (_proof(),),
            now=NOW,
        )
    except ValueError as exc:
        assert "TARGET_SCOPE_NOT_RELATION_BOUND" in str(exc)
    else:
        raise AssertionError("unbound relation scope was accepted")


def test_ecological_replay_reuses_plan_and_task_ids_after_restart():
    service, local_store = _service()
    _, new_scope = _scopes()
    delta = ScopeExpansionDelta(
        new_scope, revoked_evidence_refs=("evidence:source",),
    )
    first = service.replay(
        delta, (_proof(),),
        required_proof_refs=("proof:historical-eco",),
        now=NOW, plan_created_at=NOW,
    )
    second = service.replay(
        delta, (_proof(),),
        required_proof_refs=("proof:historical-eco",),
        now=NOW + timedelta(minutes=5), plan_created_at=NOW,
    )

    assert first.plan_id == second.plan_id
    assert first.task_statuses == second.task_statuses
    assert first.new_proofs == second.new_proofs
    assert first.replay_passed and second.replay_passed
    assert len(local_store.proofs) == 1
