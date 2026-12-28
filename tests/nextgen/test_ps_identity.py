from dataclasses import asdict, replace

import pytest
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from types import SimpleNamespace

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen.eag_ps import (
    digest, evaluate_candidate_table, generate_finite_candidates,
)
from lcse_nextgen.eag_ps_discovery import (
    EAGPSAnchorV1, PredicateProposalV1,
)
from lcse_nextgen.model import FourValue
from lcse_nextgen.open_domain import (
    OpenDomainRunResult, _run_result_from_payload, _run_result_to_payload,
)
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceRecord, EvidenceVerification, HMACEvidenceVerifier,
)
from lcse_nextgen.open_domain_scope import (
    EvidenceDomainEntry, EvidenceDomainSnapshot, ObjectDomainClosureStatus,
    ObjectDomainEntry, ObjectDomainSnapshot, OpenDomainScopeSnapshot,
    SemanticBinding, SemanticDomainSnapshot,
)
from lcse_nextgen.ps_identity import (
    Ed25519PSIdentityReceiptSigner, Ed25519PSIdentityReceiptVerifier,
    PSIdentityLockStatus, PSIdentityRecord, PSIdentityReductionService,
    PIdIdentityProofNodeVerifier,
    PSReductionProjection, PSReductionSourceSnapshot, SnapshotPSReductionProjector,
    PSIdentityTargetContractRenewalRequired, PSIdentityTargetContractRenewalRequest,
)
from lcse_nextgen.proof_certificate_v2 import build_p_id_identity_certificate_v2
from lcse_nextgen.ps_identity_sources import (
    Ed25519PSIdentityTargetContractSigner, Ed25519PSIdentityTargetContractVerifier,
    InMemoryPSIdentityTargetContractStore, EvidenceBackedPSReductionSourceResolver,
    PSIdentityTargetContractV1, PSIdentityTargetContractRenewalService,
    PSIdentityTargetContractTerms, PSIdentityTargetContractApprovalRequestV1,
    PSIdentityTargetContractApprovalSigner, Ed25519PSIdentityTargetContractApprovalVerifier,
    PSIdentityTargetContractApprovalRenewalServiceV1,
)

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)


class _MemoryPSProposalBatchStore:
    def __init__(self, tenant_ref):
        self._tenant_ref = tenant_ref
        self._batches = {}

    def tenant_context(self):
        return self._tenant_ref

    def put(self, batch, *, now=None):
        if batch.tenant_ref != self._tenant_ref or batch.validate():
            raise ValueError("MEMORY_PROPOSAL_BATCH_BINDING_INVALID")
        existing = self._batches.get(batch.batch_digest)
        if existing is not None and existing != batch:
            raise ValueError("MEMORY_PROPOSAL_BATCH_DIGEST_CONFLICT")
        self._batches[batch.batch_digest] = batch
        return existing is None

    def get_by_digest(self, batch_digest):
        return self._batches.get(batch_digest)

    def get_for_anchor(self, anchor_digest, *, scope_ref, universe_digest):
        matches = [
            item for item in self._batches.values()
            if item.anchor_digest == anchor_digest
            and item.scope_ref == scope_ref
            and item.universe_digest == universe_digest
        ]
        if len(matches) > 1:
            raise ValueError("MEMORY_PROPOSAL_BATCH_ANCHOR_AMBIGUOUS")
        return matches[0] if matches else None

    def list_for_anchor(self, anchor_digest, *, scope_ref, universe_digest, limit=32):
        matches = [
            item for item in self._batches.values()
            if item.anchor_digest == anchor_digest
            and item.scope_ref == scope_ref
            and item.universe_digest == universe_digest
        ]
        return tuple(reversed(matches))[:limit]

    def verify_integrity(self):
        return all(
            item.tenant_ref == self._tenant_ref and not item.validate()
            for item in self._batches.values()
        )


class _FinitePredicateProposalProvider:
    def __init__(self, generator_ref, generator_version, *, complete=True):
        self.generator_ref = generator_ref
        self.generator_version = generator_version
        self.complete = complete
        self.calls = 0

    def propose(self, anchor, *, schema, constants, universe_refs, rows, now):
        self.calls += 1
        generation = generate_finite_candidates(schema, constants)
        atoms = generation.candidates if self.complete else tuple(
            item for item in generation.candidates
            if item.op == "EQ" and item.value is True
        )[:1]
        evidence_refs = tuple(sorted(
            set(anchor.positive_evidence_refs) | set(anchor.negative_evidence_refs)
        ))
        if not evidence_refs:
            raise ValueError("TEST_PROPOSAL_PROVIDER_NO_EVIDENCE")
        counterexamples = (universe_refs[-1],) if universe_refs else ()
        return tuple(
            PredicateProposalV1(
                proposal_ref="proposal:" + atom.candidate_id,
                anchor_ref=anchor.anchor_ref,
                scope_ref=anchor.scope_ref,
                op=atom.op,
                field=atom.field,
                field_type=atom.field_type,
                value=atom.value,
                definition=f"Finite proposal for {atom.op} on {atom.field}.",
                evidence_refs=evidence_refs,
                counterexample_refs=counterexamples,
                generator_ref=self.generator_ref,
                generator_version=self.generator_version,
                semantics_version="EAG-PS/0.2.0",
            )
            for atom in atoms
        )


def _with_predicate_proposals(base_resolver, tenant_ref, *, complete=True):
    store = _MemoryPSProposalBatchStore(tenant_ref)
    provider = _FinitePredicateProposalProvider(
        "eag-ps-finite-enumerator", "0.2.0", complete=complete,
    )
    resolver = EvidenceBackedPSReductionSourceResolver(
        contract_store=base_resolver.contract_store,
        contract_verifier=base_resolver.contract_verifier,
        evidence_verifier=base_resolver.evidence_verifier,
        revocation_verifier=base_resolver.revocation_verifier,
        predicate_proposal_provider=provider,
        proposal_batch_store=store,
    )
    return resolver, provider, store
CHECKER = "checker:eag-ps-independent:v2"
ISSUER = "issuer:p-id-control-plane:v2"
VERIFIER_ID = "ed25519:p-id-receipts:key-v2"


def h(value):
    return sha256(value.encode()).hexdigest()


def make_scope(*, closed=True):
    objects = (
        ObjectDomainEntry("object:a", "v1", "type:entity", h("a")),
        ObjectDomainEntry("object:b", "v1", "type:entity", h("b")),
    )
    object_domain = ObjectDomainSnapshot(
        "objects:alpha", objects, "rule:include", (),
        "scope:alpha",
        ObjectDomainClosureStatus.CLOSED_PROVEN if closed else ObjectDomainClosureStatus.OPEN,
        "proof:universe-closure" if closed else "",
    )
    semantic = SemanticDomainSnapshot(
        "semantics:alpha", "sem:v1", "dsl:v1", "types:v1", "precision:local",
        (SemanticBinding("predicate:identity", "PREDICATE", "v1", h("predicate")),),
    )
    evidence = EvidenceDomainSnapshot(
        "evidence-domain:alpha", NOW.isoformat(),
        (EvidenceDomainEntry(
            "evidence:a", "source:registry", h("evidence:a"), "ACTIVE",
            NOW.isoformat(), claim_ref="claim:alpha", scope_ref="scope:alpha",
        ),),
    )
    params = tuple(sorted((
        ("anchor", h("anchor:alpha")),
        ("target", h("structure:alpha")),
        ("target_contract", h("contract:alpha")),
        ("rule_snapshot", h("rules:alpha|v1")),
        ("precision", h("precision:local")),
        ("observation_limit", h("observation:local")),
        ("maximum_converged_boundary", h("boundary:local")),
        ("resource_budget", h("budget:local")),
    )))
    return OpenDomainScopeSnapshot(
        tenant_ref="tenant:alpha", scope_id="scope:alpha",
        anchor_ref="anchor:alpha", target_ref="object:a",
        target_contract_ref="contract:alpha", claim_ref="claim:alpha",
        object_domain=object_domain, semantic_domain=semantic,
        evidence_domain=evidence, rule_snapshot_ref="rules:alpha",
        rule_version="v1", assumptions=("assumption:bounded",),
        observation_limit_ref="observation:local",
        maximum_converged_boundary_ref="boundary:local",
        resource_budget_ref="budget:local", parameter_digests=params,
        logic_layer_ref="logic:structure-computation",
        limiting_standard_ref="limit:local",
        application_range_ref="range:entity-set",
        time_window_ref="time-window:2026-12",
        rank_ref="rank:local-domain",
    )


class Projector:
    def __init__(self, *, unknown=False, tamper_scope=False):
        self.unknown = unknown
        self.tamper_scope = tamper_scope
        self.rows = [
            {"id": "object:a", "name": "A", "active": True},
            {"id": "object:b", "name": "B", "active": False},
        ]

    def tenant_context(self):
        return "tenant:alpha"

    def verify_integrity(self):
        return True

    def project(self, scope, evidence_snapshot, *, target_structure_ref, generation, now):
        schema = (("active", "Bool"), ("name", "String"))
        constants = (("active", (False, True)), ("name", ("A", "B")))
        generated = generate_finite_candidates(
            dict(schema), dict(constants), generator="eag-ps-finite-enumerator",
            generator_version="0.2.0",
        )
        table = evaluate_candidate_table(generated, self.rows)
        if self.unknown:
            candidate = sorted(table)[0]
            table[candidate]["object:a"] = FourValue.UNKNOWN
        truth_table = tuple(
            (candidate, tuple(sorted(values.items())))
            for candidate, values in sorted(table.items())
        )
        return PSReductionProjection(
            projection_ref="projection:alpha",
            tenant_ref=scope.tenant_ref,
            scope_digest=("0" * 64 if self.tamper_scope else scope.to_identity_local_scope(target_structure_ref).scope_digest),
            target_structure_ref=target_structure_ref,
            identity_contract_ref="identity-contract:" + target_structure_ref,
            candidate_language_ref="language:eag-ps",
            candidate_language_version="0.2.0",
            candidate_generator_ref="eag-ps-finite-enumerator",
            candidate_generator_version="0.2.0",
            schema=schema, constants=constants,
            generation_manifest_digest=generated.manifest.manifest_hash,
            universe=("object:a", "object:b"),
            target_extension=(target_structure_ref,),
            truth_table=truth_table,
            evidence_refs=("evidence:a",),
            source_evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
            scope_evidence_snapshot_digest=scope.evidence_domain.snapshot_digest,
            rule_snapshot_ref=scope.rule_snapshot_ref,
            rule_version=scope.rule_version,
            rule_snapshot_digest=dict(scope.parameter_digests)["rule_snapshot"],
        )

    def verify(self, projection, scope, evidence_snapshot, *, target_structure_ref, generation, now):
        return (
            projection.target_structure_ref == target_structure_ref
            and projection.scope_digest == scope.to_identity_local_scope(target_structure_ref).scope_digest
            and projection.generation_manifest_digest == generation.manifest.manifest_hash
            and projection.source_evidence_snapshot_digest == evidence_snapshot.snapshot_digest
        )


class MemoryIdentityStore:
    def __init__(self, tenant_ref="tenant:alpha"):
        self.records = {}
        self._tenant_ref = tenant_ref

    def tenant_context(self):
        return self._tenant_ref

    def verify_integrity(self):
        return True

    def put(self, record, *, now=None):
        assert record.validate() == ()
        existing = self.records.get(record.receipt.receipt_ref)
        if existing is not None and existing != record:
            raise ValueError("IMMUTABLE_CONFLICT")
        self.records[record.receipt.receipt_ref] = record
        return record

    def get(self, receipt_ref):
        return self.records.get(receipt_ref)


def make_service(*, projector=None, store=None):
    private = Ed25519PrivateKey.generate()
    signer = Ed25519PSIdentityReceiptSigner(
        private, VERIFIER_ID, issuer_ref=ISSUER, checker_ref=CHECKER,
    )
    verifier = Ed25519PSIdentityReceiptVerifier(
        private.public_key(), VERIFIER_ID, issuer_ref=ISSUER, checker_ref=CHECKER,
    )
    return PSIdentityReductionService(
        projector=projector or Projector(), signer=signer,
        receipt_verifier=verifier, record_store=store or MemoryIdentityStore(),
        checker_version="eag-ps-checker:0.2.0",
    ), verifier


def evidence_snapshot():
    return SimpleNamespace(snapshot_digest=h("source-evidence-snapshot"), tenant_ref="tenant:alpha")




def test_missing_exact_scope_contract_returns_typed_authority_renewal_request():
    scope = make_scope()
    evidence = evidence_snapshot()
    store = InMemoryPSIdentityTargetContractStore("tenant:alpha")
    private = Ed25519PrivateKey.generate()
    contract_verifier = Ed25519PSIdentityTargetContractVerifier(
        private.public_key(), "ed25519:contract-renewal-test:v1",
        issuer_ref="issuer:contract-renewal-test",
    )
    resolver = EvidenceBackedPSReductionSourceResolver(
        contract_store=store,
        contract_verifier=contract_verifier,
        evidence_verifier=SimpleNamespace(verify=lambda *_args, **_kwargs: True),
        revocation_verifier=SimpleNamespace(verify=lambda *_args, **_kwargs: True),
    )

    with pytest.raises(PSIdentityTargetContractRenewalRequired) as raised:
        resolver.resolve(
            scope, evidence, target_structure_ref="object:a", now=NOW,
        )

    request = raised.value.request
    assert isinstance(request, PSIdentityTargetContractRenewalRequest)
    assert request.validate() == ()
    assert request.tenant_ref == scope.tenant_ref
    assert request.scope_id == scope.scope_id
    assert request.target_structure_ref == "object:a"
    assert request.scope_digest == scope.to_identity_local_scope("object:a").scope_digest
    assert request.source_evidence_snapshot_digest == evidence.snapshot_digest
    assert request.scope_evidence_snapshot_digest == scope.evidence_domain.snapshot_digest
    assert request.expected_contract_binding()["scope_digest"] == request.scope_digest
    assert request.request_ref.startswith("ps-identity-contract-renewal-sha256:")

    reduction_service, _receipt_verifier = make_service(
        projector=SnapshotPSReductionProjector(resolver),
        store=MemoryIdentityStore(),
    )
    reduction = reduction_service.reduce(scope, evidence, now=NOW)
    assert reduction.status == "CONTRACT_RENEWAL_REQUIRED"
    assert reduction.locked is False
    assert reduction.contract_renewal_request == request
    assert reduction.receipt is None


def test_old_p_id_target_contract_is_not_reused_after_identity_scope_changes():
    scope = make_scope()
    evidence = evidence_snapshot()
    private = Ed25519PrivateKey.generate()
    verifier_id = "ed25519:contract-renewal-test:v1"
    issuer_ref = "issuer:contract-renewal-test"
    signer = Ed25519PSIdentityTargetContractSigner(
        private, verifier_id, issuer_ref=issuer_ref,
    )
    verifier = Ed25519PSIdentityTargetContractVerifier(
        private.public_key(), verifier_id, issuer_ref=issuer_ref,
    )
    store = InMemoryPSIdentityTargetContractStore("tenant:alpha")
    identity_scope = scope.to_identity_local_scope("object:a")
    old_contract = signer.sign({
        "tenant_ref": scope.tenant_ref,
        "scope_id": scope.scope_id,
        "scope_digest": identity_scope.scope_digest,
        "target_structure_ref": "object:a",
        "object_domain_digest": scope.object_domain.snapshot_digest,
        "semantic_version": scope.semantic_domain.semantic_version,
        "precision_ref": scope.semantic_domain.precision_ref,
        "logic_layer_ref": scope.logic_layer_ref,
        "limiting_standard_ref": scope.limiting_standard_ref,
        "application_range_ref": scope.application_range_ref,
        "time_window_ref": scope.time_window_ref,
        "rank_ref": scope.rank_ref,
        "target_extension": ("object:a",),
        "candidate_language_ref": "language:eag-ps",
        "candidate_language_version": "0.2.0",
        "candidate_generator_ref": "eag-ps-finite-enumerator",
        "candidate_generator_version": "0.2.0",
        "schema": (("active", "Bool"),),
        "constants": (("active", (False, True)),),
        "candidate_language_complete": True,
        "source_evidence_snapshot_digest": evidence.snapshot_digest,
        "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
        "rule_snapshot_ref": scope.rule_snapshot_ref,
        "rule_version": scope.rule_version,
        "rule_snapshot_digest": dict(scope.parameter_digests)["rule_snapshot"],
        "issued_at": (NOW - timedelta(minutes=1)).isoformat(),
        "expires_at": (NOW + timedelta(hours=1)).isoformat(),
    })
    assert old_contract.validate() == ()
    assert store.put(old_contract)

    changed_semantics = replace(
        scope.semantic_domain, semantic_version="sem:v2",
    )
    changed_scope = replace(scope, semantic_domain=changed_semantics)
    assert changed_scope.validate() == ()
    new_identity_scope = changed_scope.to_identity_local_scope("object:a")
    assert new_identity_scope.scope_digest != old_contract.scope_digest

    resolver = EvidenceBackedPSReductionSourceResolver(
        contract_store=store,
        contract_verifier=verifier,
        evidence_verifier=SimpleNamespace(verify=lambda *_args, **_kwargs: True),
        revocation_verifier=SimpleNamespace(verify=lambda *_args, **_kwargs: True),
    )
    with pytest.raises(PSIdentityTargetContractRenewalRequired) as raised:
        resolver.resolve(
            changed_scope, evidence, target_structure_ref="object:a", now=NOW,
        )
    request = raised.value.request
    assert request.scope_digest == new_identity_scope.scope_digest
    assert request.scope_digest != old_contract.scope_digest
    assert store.get(
        "tenant:alpha", scope.scope_id, "object:a", old_contract.scope_digest,
    ) == old_contract
    assert store.get(
        "tenant:alpha", changed_scope.scope_id, "object:a", request.scope_digest,
    ) is None



def test_p_id_contract_renewal_request_roundtrips_in_open_domain_blocked_result():
    scope = make_scope()
    evidence = evidence_snapshot()
    request = PSIdentityTargetContractRenewalRequest.from_scope(
        scope, "object:a", evidence.snapshot_digest,
    )
    result = OpenDomainRunResult(
        request_id="request:renewal",
        claim_id="claim:alpha",
        scope_id=scope.scope_id,
        candidates=(),
        completed_at=NOW.isoformat(),
        evidence_snapshot_digest=evidence.snapshot_digest,
        input_scope_digest=scope.scope_digest,
        result_scope_digest=scope.scope_digest,
        overall_status="IDENTITY_CONTRACT_RENEWAL_REQUIRED",
        identity_lock_status="CONTRACT_RENEWAL_REQUIRED",
        identity_issues=(
            "P_ID_TARGET_CONTRACT_RENEWAL_REQUIRED:" + request.request_ref,
        ),
        identity_contract_renewal_requests=(request,),
    )
    payload = _run_result_to_payload(result)
    restored = _run_result_from_payload(payload)
    assert restored == result
    assert restored.identity_contract_renewal_requests == (request,)



def _contract_renewal_terms(target_ref="object:a"):
    return {
        "target_extension": (target_ref,),
        "candidate_language_ref": "language:eag-ps",
        "candidate_language_version": "0.2.0",
        "candidate_generator_ref": "eag-ps-finite-enumerator",
        "candidate_generator_version": "0.2.0",
        "schema": (("active", "Bool"),),
        "constants": (("active", (False, True)),),
        "candidate_language_complete": True,
    }


class RenewalApprovalVerifier:
    def __init__(self, allowed=True):
        self.allowed = allowed
        self.calls = []

    def verify(self, approval, request, contract_terms, *, now):
        self.calls.append((approval, request.request_ref))
        expected = digest({
            "request_ref": request.request_ref,
            "contract_terms": dict(contract_terms),
        })
        return self.allowed and approval == expected


def renewal_approval(request, terms):
    return digest({
        "request_ref": request.request_ref,
        "contract_terms": dict(terms),
    })


def test_p_id_contract_renewal_issuer_requires_independent_authority_approval():
    scope = make_scope()
    evidence = evidence_snapshot()
    request = PSIdentityTargetContractRenewalRequest.from_scope(
        scope, "object:a", evidence.snapshot_digest,
    )
    private = Ed25519PrivateKey.generate()
    signer = Ed25519PSIdentityTargetContractSigner(
        private, "ed25519:contract-renewal-issuer:v1",
        issuer_ref="issuer:independent-identity-authority",
    )
    verifier = Ed25519PSIdentityTargetContractVerifier(
        private.public_key(), "ed25519:contract-renewal-issuer:v1",
        issuer_ref="issuer:independent-identity-authority",
    )
    store = InMemoryPSIdentityTargetContractStore("tenant:alpha")
    approval_verifier = RenewalApprovalVerifier(allowed=False)
    issuer = PSIdentityTargetContractRenewalService(
        signer=signer, contract_verifier=verifier,
        approval_verifier=approval_verifier, contract_store=store,
    )

    with pytest.raises(PermissionError, match="P_ID_CONTRACT_RENEWAL_AUTHORITY_APPROVAL_REQUIRED"):
        issuer.issue(
            request, renewal_approval(request, _contract_renewal_terms()),
            contract_terms=_contract_renewal_terms(), now=NOW,
        )
    assert store.get(
        "tenant:alpha", scope.scope_id, "object:a", request.scope_digest,
    ) is None
    with pytest.raises(ValueError, match="P_ID_CONTRACT_RENEWAL_TERMS_INVALID"):
        issuer.issue(
            request, request.request_ref,
            contract_terms={**_contract_renewal_terms(), "tenant_ref": "tenant:other"},
            now=NOW,
        )
    assert store.verify_integrity()


def test_authority_approved_p_id_contract_renewal_persists_exact_new_scope_version():
    scope = make_scope()
    evidence = evidence_snapshot()
    changed_scope = replace(
        scope,
        semantic_domain=replace(scope.semantic_domain, semantic_version="sem:v2"),
    )
    old_request = PSIdentityTargetContractRenewalRequest.from_scope(
        scope, "object:a", evidence.snapshot_digest,
    )
    new_request = PSIdentityTargetContractRenewalRequest.from_scope(
        changed_scope, "object:a", evidence.snapshot_digest,
    )
    assert old_request.scope_digest != new_request.scope_digest

    private = Ed25519PrivateKey.generate()
    signer = Ed25519PSIdentityTargetContractSigner(
        private, "ed25519:contract-renewal-issuer:v1",
        issuer_ref="issuer:independent-identity-authority",
    )
    verifier = Ed25519PSIdentityTargetContractVerifier(
        private.public_key(), "ed25519:contract-renewal-issuer:v1",
        issuer_ref="issuer:independent-identity-authority",
    )
    store = InMemoryPSIdentityTargetContractStore("tenant:alpha")
    issuer = PSIdentityTargetContractRenewalService(
        signer=signer, contract_verifier=verifier,
        approval_verifier=RenewalApprovalVerifier(), contract_store=store,
    )
    old_contract = issuer.issue(
        old_request, renewal_approval(old_request, _contract_renewal_terms()),
        contract_terms=_contract_renewal_terms(), now=NOW,
    )
    altered_terms = {
        **_contract_renewal_terms(),
        "candidate_language_version": "0.9.9",
    }
    with pytest.raises(PermissionError, match="P_ID_CONTRACT_RENEWAL_AUTHORITY_APPROVAL_REQUIRED"):
        issuer.issue(
            new_request, renewal_approval(new_request, _contract_renewal_terms()),
            contract_terms=altered_terms, now=NOW,
        )
    new_contract = issuer.issue(
        new_request, renewal_approval(new_request, _contract_renewal_terms()),
        contract_terms=_contract_renewal_terms(), now=NOW,
    )

    assert old_contract.validate() == ()
    assert new_contract.validate() == ()
    assert old_contract.scope_digest == old_request.scope_digest
    assert new_contract.scope_digest == new_request.scope_digest
    assert old_contract.contract_ref != new_contract.contract_ref
    assert store.get(
        "tenant:alpha", scope.scope_id, "object:a", old_request.scope_digest,
    ) == old_contract
    assert store.get(
        "tenant:alpha", changed_scope.scope_id, "object:a", new_request.scope_digest,
    ) == new_contract
    assert store.verify_integrity()

def test_ps_identity_service_issues_scope_bound_receipt_only_after_checker_and_readback():
    scope = make_scope()
    assert scope.validate() == ()
    store = MemoryIdentityStore()
    service, verifier = make_service(store=store)
    result = service.reduce(scope, evidence_snapshot(), now=NOW)

    assert result.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE, result.issues
    assert result.locked
    assert result.checker_status == "PASS"
    assert result.proof_record is not None
    assert result.proof_record.proof_kind.value == "STRUCTURAL_IDENTITY"
    assert result.proof_record.instance_ref == scope.target_ref
    assert result.receipt_ref in store.records
    record = store.get(result.receipt_ref)
    assert isinstance(record, PSIdentityRecord)
    assert record.validate() == ()
    assert record.receipt.scope_digest == scope.to_identity_local_scope("object:a").scope_digest
    assert record.receipt.identity_contract_ref == "identity-contract:object:a"
    assert record.receipt.logic_layer_ref == scope.logic_layer_ref
    assert record.receipt.limiting_standard_ref == scope.limiting_standard_ref
    assert record.receipt.application_range_ref == scope.application_range_ref
    assert record.receipt.time_window_ref == scope.time_window_ref
    assert record.receipt.rank_ref == scope.rank_ref
    assert verifier.verify(
        result.receipt,
        {**result.receipt.body(), "verifier_id": VERIFIER_ID},
        now=NOW,
    )


def test_ps_identity_service_never_locks_open_universe_or_unknown_evidence():
    open_scope = make_scope(closed=False)
    assert open_scope.validate() == ()
    projector = Projector()
    store = MemoryIdentityStore()
    service, _ = make_service(projector=projector, store=store)
    open_result = service.reduce(open_scope, evidence_snapshot(), now=NOW)
    assert open_result.status == PSIdentityLockStatus.INCONCLUSIVE, open_result.issues
    assert "P_ID_LOCAL_OBJECT_UNIVERSE_NOT_CLOSED_PROVEN" in open_result.issues
    assert projector.verify_integrity()
    assert store.records == {}

    unknown_service, _ = make_service(projector=Projector(unknown=True), store=store)
    unknown_result = unknown_service.reduce(make_scope(), evidence_snapshot(), now=NOW)
    assert unknown_result.status == PSIdentityLockStatus.INCONCLUSIVE
    assert unknown_result.ps_status == "INSUFFICIENT_EVIDENCE"
    assert store.records == {}


def test_ps_identity_service_rejects_projection_scope_substitution():
    service, _ = make_service(projector=Projector(tamper_scope=True))
    result = service.reduce(make_scope(), evidence_snapshot(), now=NOW)
    assert result.status == PSIdentityLockStatus.REJECTED
    assert "P_ID_PROJECTION_SCOPE_OR_SNAPSHOT_BINDING_MISMATCH" in result.issues


def test_ps_identity_service_fails_closed_when_durable_readback_is_missing():
    class BrokenReadbackStore(MemoryIdentityStore):
        def get(self, receipt_ref):
            return None

    store = BrokenReadbackStore()
    service, _ = make_service(store=store)
    result = service.reduce(make_scope(), evidence_snapshot(), now=NOW)
    assert result.status == PSIdentityLockStatus.REJECTED
    assert "P_ID_RECEIPT_DURABLE_READBACK_FAILED" in result.issues


def test_ps_identity_service_binds_each_secondary_participant_to_its_own_identity_contract():
    scope = replace(
        make_scope(), identity_lock_required=True,
        identity_target_refs=("object:a", "object:b"),
    )
    service, _ = make_service()
    result = service.reduce(
        scope, evidence_snapshot(), target_structure_ref="object:b", now=NOW,
    )
    assert result.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE, result.issues
    assert result.receipt.target_structure_ref == "object:b"
    assert result.receipt.identity_contract_ref == "identity-contract:object:b"
    assert result.proof_record.instance_ref == "object:b"


class AuthenticatedSourceResolver:
    def __init__(self, *, trusted=True, language_complete=True, unknown=False):
        self.trusted = trusted
        self.language_complete = language_complete
        self.unknown = unknown

    def tenant_context(self):
        return "tenant:alpha"

    def verify_integrity(self):
        return True

    def resolve(self, scope, evidence_snapshot, *, target_structure_ref, now):
        rows = (
            ("object:a", (("active", True), ("name", "A"))),
            ("object:b", (("active", FourValue.UNKNOWN if self.unknown else False),
                          ("name", "B"))),
        )
        schema = (("active", "Bool"), ("name", "String"))
        constants = (("active", (False, True)), ("name", ("A", "B")))
        return PSReductionSourceSnapshot(
            source_snapshot_ref="source-snapshot:alpha",
            tenant_ref=scope.tenant_ref,
            scope_digest=scope.to_identity_local_scope(target_structure_ref).scope_digest,
            target_structure_ref=target_structure_ref,
            identity_contract_ref="identity-contract:" + target_structure_ref,
            logic_layer_ref=scope.logic_layer_ref,
            precision_ref=scope.semantic_domain.precision_ref,
            limiting_standard_ref=scope.limiting_standard_ref,
            application_range_ref=scope.application_range_ref,
            time_window_ref=scope.time_window_ref,
            rank_ref=scope.rank_ref,
            candidate_language_ref="language:eag-ps",
            candidate_language_version="0.2.0",
            candidate_generator_ref="eag-ps-finite-enumerator",
            candidate_generator_version="0.2.0",
            schema=schema, constants=constants,
            candidate_language_complete=self.language_complete,
            universe=("object:a", "object:b"),
            target_extension=(target_structure_ref,),
            rows=rows,
            evidence_refs=("evidence:a",),
            source_evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
            scope_evidence_snapshot_digest=scope.evidence_domain.snapshot_digest,
            rule_snapshot_ref=scope.rule_snapshot_ref,
            rule_version=scope.rule_version,
            rule_snapshot_digest=dict(scope.parameter_digests)["rule_snapshot"],
        )

    def verify(self, source, scope, evidence_snapshot, *, target_structure_ref, now):
        return self.trusted and (
            source.scope_digest == scope.to_identity_local_scope(target_structure_ref).scope_digest
            and source.target_structure_ref == target_structure_ref
            and source.source_evidence_snapshot_digest == evidence_snapshot.snapshot_digest
            and source.identity_contract_ref == "identity-contract:" + target_structure_ref
        )


def test_snapshot_ps_projector_builds_complete_deterministic_truth_table_and_identity_lock():
    resolver = AuthenticatedSourceResolver()
    projector = SnapshotPSReductionProjector(resolver)
    service, _ = make_service(projector=projector)
    scope = make_scope()
    projection = projector.project(
        scope, evidence_snapshot(), target_structure_ref=scope.target_ref,
        generation=None, now=NOW,
    )
    assert projection.validate() == ()
    assert projection.candidate_language_complete
    assert len(projection.truth_table) > 0
    result = service.reduce(scope, evidence_snapshot(), now=NOW)
    assert result.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE
    assert result.proof_record.proof_kind.value == "STRUCTURAL_IDENTITY"


def test_snapshot_ps_projector_preserves_incomplete_language_and_unknown_evidence():
    incomplete_service, _ = make_service(
        projector=SnapshotPSReductionProjector(
            AuthenticatedSourceResolver(language_complete=False),
        ),
    )
    incomplete = incomplete_service.reduce(make_scope(), evidence_snapshot(), now=NOW)
    assert incomplete.status == PSIdentityLockStatus.BOUNDED_ONLY
    assert incomplete.ps_status == "SEARCH_INCOMPLETE"

    unknown_service, _ = make_service(
        projector=SnapshotPSReductionProjector(
            AuthenticatedSourceResolver(unknown=True),
        ),
    )
    unknown = unknown_service.reduce(make_scope(), evidence_snapshot(), now=NOW)
    assert unknown.status == PSIdentityLockStatus.INCONCLUSIVE
    assert unknown.ps_status == "INSUFFICIENT_EVIDENCE"


def test_snapshot_ps_projector_rejects_untrusted_source_resolver():
    service, _ = make_service(
        projector=SnapshotPSReductionProjector(
            AuthenticatedSourceResolver(trusted=False),
        ),
    )
    result = service.reduce(make_scope(), evidence_snapshot(), now=NOW)
    assert result.status == PSIdentityLockStatus.REJECTED
    assert "PS_SOURCE_SNAPSHOT_PROVENANCE_VERIFICATION_FAILED" in result.issues


def _evidence_backed_fixture(
    *, conflicting=False, missing_second=False, expired=False, tenant_ref=None,
):
    scope = make_scope()
    if tenant_ref is not None:
        scope = replace(scope, tenant_ref=tenant_ref)
    scope = replace(
        scope, identity_lock_required=True, identity_target_refs=("object:a",),
    )
    claim_a = ClaimRecord(
        "claim:active:a", "object:a", "active", "true",
        scope.scope_id, scope.semantic_domain.semantic_version,
    )
    claim_b = ClaimRecord(
        "claim:active:b", "object:b", "active", "false",
        scope.scope_id, scope.semantic_domain.semantic_version,
    )
    claims = [claim_a, claim_b]
    if conflicting:
        claims.append(ClaimRecord(
            "claim:active:b-conflict", "object:b", "active", "true",
            scope.scope_id, scope.semantic_domain.semantic_version,
        ))
    evidence_verifier = HMACEvidenceVerifier(
        b"test-ps-source-evidence-key-32-bytes-minimum!!",
        "evidence-verifier:ps-source:v1",
    )
    records = []
    receipts = []
    for index, claim in enumerate(claims):
        if missing_second and claim.subject_ref == "object:b":
            continue
        evidence_id = "evidence:" + ("a" if index == 0 else "b" if index == 1 else "b-conflict")
        payload = {
            "claim_id": claim.claim_id,
            "tenant_ref": scope.tenant_ref,
            "scope_id": scope.scope_id,
            "semantics_version": claim.semantics_version,
            "subject_ref": claim.subject_ref,
            "predicate_ref": claim.predicate_ref,
            "object_ref": claim.object_ref,
        }
        record = EvidenceRecord(
            evidence_id, claim.claim_id, "SUPPORTS",
            "source:" + evidence_id, "family:" + evidence_id,
            scope.scope_id, (NOW - timedelta(minutes=5)).isoformat(),
            payload, digest(payload), EvidenceVerification.VERIFIED,
            (NOW - timedelta(minutes=1)).isoformat() if expired else "",
        )
        records.append(record)
        receipts.append(evidence_verifier.sign(
            record, verified_at=(NOW - timedelta(minutes=4)).isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
        ))
    snapshot_body = {
        "claims": [asdict(item) for item in claims],
        "records": [asdict(item) for item in records],
        "verification_receipts": [asdict(item) for item in receipts],
        "tenant_ref": scope.tenant_ref,
    }
    evidence_snapshot = SimpleNamespace(
        claims=tuple(claims), records=tuple(records),
        verification_receipts=tuple(receipts), revocation_receipts=(),
        snapshot_digest=digest(snapshot_body), tenant_ref=scope.tenant_ref,
    )
    domain_entries = tuple(sorted((
        EvidenceDomainEntry(
            record.evidence_id, record.source_family, record.payload_digest,
            "EXPIRED" if expired else "ACTIVE",
            (NOW - timedelta(minutes=5)).isoformat(),
            record.valid_until if expired else (NOW + timedelta(hours=1)).isoformat(),
            claim_ref=record.claim_id, scope_ref=scope.scope_id,
        )
        for record in records
    ), key=lambda item: item.evidence_ref))
    scope = replace(
        scope,
        claim_ref="claim:active:a",
        related_claim_refs=tuple(sorted(item.claim_id for item in claims if item.claim_id != "claim:active:a")),
        evidence_domain=EvidenceDomainSnapshot(
            "evidence-domain:ps-source", NOW.isoformat(), domain_entries,
        ),
    )
    contract_private = Ed25519PrivateKey.generate()
    contract_signer = Ed25519PSIdentityTargetContractSigner(
        contract_private, "ed25519:ps-identity-contract:test",
        issuer_ref="issuer:ps-identity-contract:test",
    )
    contract_verifier = Ed25519PSIdentityTargetContractVerifier(
        contract_private.public_key(), "ed25519:ps-identity-contract:test",
        issuer_ref="issuer:ps-identity-contract:test",
    )
    contract_body = {
        "tenant_ref": scope.tenant_ref,
        "scope_id": scope.scope_id,
        "scope_digest": scope.to_identity_local_scope("object:a").scope_digest,
        "target_structure_ref": "object:a",
        "object_domain_digest": scope.object_domain.snapshot_digest,
        "semantic_version": scope.semantic_domain.semantic_version,
        "precision_ref": scope.semantic_domain.precision_ref,
        "logic_layer_ref": scope.logic_layer_ref,
        "limiting_standard_ref": scope.limiting_standard_ref,
        "application_range_ref": scope.application_range_ref,
        "time_window_ref": scope.time_window_ref,
        "rank_ref": scope.rank_ref,
        "target_extension": ("object:a",),
        "candidate_language_ref": "language:eag-ps",
        "candidate_language_version": "0.2.0",
        "candidate_generator_ref": "eag-ps-finite-enumerator",
        "candidate_generator_version": "0.2.0",
        "schema": (("active", "Bool"),),
        "constants": (("active", (False, True)),),
        "candidate_language_complete": True,
        "source_evidence_snapshot_digest": evidence_snapshot.snapshot_digest,
        "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
        "rule_snapshot_ref": scope.rule_snapshot_ref,
        "rule_version": scope.rule_version,
        "rule_snapshot_digest": dict(scope.parameter_digests)["rule_snapshot"],
        "issued_at": (NOW - timedelta(minutes=1)).isoformat(),
        "expires_at": (NOW + timedelta(hours=1)).isoformat(),
    }
    contract = contract_signer.sign(contract_body)
    contract_store = InMemoryPSIdentityTargetContractStore(scope.tenant_ref)
    contract_store.put(contract)
    revocation_verifier = SimpleNamespace(verify=lambda *args, **kwargs: True)
    source_resolver = EvidenceBackedPSReductionSourceResolver(
        contract_store=contract_store,
        contract_verifier=contract_verifier,
        evidence_verifier=evidence_verifier,
        revocation_verifier=revocation_verifier,
    )
    return scope, evidence_snapshot, source_resolver, contract, contract_verifier, contract_signer


def test_signed_identity_contract_and_evidence_backed_projector_issue_p_id_lock():
    scope, snapshot, resolver, contract, verifier, _signer = _evidence_backed_fixture()
    assert contract.validate() == ()
    assert resolver.verify_integrity()
    assert verifier.verify(
        contract,
        {
            "tenant_ref": scope.tenant_ref,
            "scope_id": scope.scope_id,
            "scope_digest": scope.to_identity_local_scope("object:a").scope_digest,
            "target_structure_ref": "object:a",
            "object_domain_digest": scope.object_domain.snapshot_digest,
            "semantic_version": scope.semantic_domain.semantic_version,
            "precision_ref": scope.semantic_domain.precision_ref,
            "logic_layer_ref": scope.logic_layer_ref,
            "limiting_standard_ref": scope.limiting_standard_ref,
            "application_range_ref": scope.application_range_ref,
            "time_window_ref": scope.time_window_ref,
            "rank_ref": scope.rank_ref,
            "source_evidence_snapshot_digest": snapshot.snapshot_digest,
            "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
            "rule_snapshot_ref": scope.rule_snapshot_ref,
            "rule_version": scope.rule_version,
            "rule_snapshot_digest": dict(scope.parameter_digests)["rule_snapshot"],
        },
        now=NOW,
    )
    projector = SnapshotPSReductionProjector(resolver)
    service, _ = make_service(projector=projector)
    result = service.reduce(scope, snapshot, now=NOW)
    assert result.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE, result.issues
    assert result.receipt.identity_contract_ref == contract.contract_ref
    assert result.proof_record.instance_ref == "object:a"





def test_eag_ps_proposal_batch_is_persisted_once_and_replayed_for_p_id_lock():
    scope, snapshot, base_resolver, contract, _verifier, _signer = _evidence_backed_fixture()
    resolver, provider, store = _with_predicate_proposals(
        base_resolver, scope.tenant_ref, complete=True,
    )
    projector = SnapshotPSReductionProjector(resolver)
    service, _ = make_service(projector=projector)

    result = service.reduce(scope, snapshot, now=NOW)
    assert result.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE, result.issues
    assert provider.calls == 1
    batches = tuple(store._batches.values())
    assert len(batches) == 1
    batch = batches[0]
    assert batch.anchor.tenant_ref == scope.tenant_ref
    assert batch.anchor.scope_ref == scope.to_identity_local_scope("object:a").scope_digest
    assert batch.validate() == ()

    projection = projector.project(
        scope, snapshot, target_structure_ref="object:a",
        generation=None, now=NOW,
    )
    assert projection.predicate_batch_digest == batch.batch_digest
    generation = projector.generation_for_projection(projection)
    assert generation.status.value == "GENERATION_COMPLETE_WITHIN_BOUNDS"
    assert provider.calls == 1

    # Revalidation must replay the durable exact batch without the live proposal provider.
    resolver.predicate_proposal_provider = None
    assert service.verify_record(
        scope=scope, evidence_snapshot=snapshot,
        receipt_ref=result.receipt_ref, now=NOW,
    ) == ()
    assert provider.calls == 1


def test_eag_ps_partial_batch_can_refresh_to_complete_without_mutating_history():
    scope, snapshot, base_resolver, _contract, _verifier, _signer = _evidence_backed_fixture()
    resolver, provider, store = _with_predicate_proposals(
        base_resolver, scope.tenant_ref, complete=False,
    )
    service, _ = make_service(projector=SnapshotPSReductionProjector(resolver))
    first = service.reduce(scope, snapshot, now=NOW)
    assert first.status == PSIdentityLockStatus.BOUNDED_ONLY
    assert first.ps_status == "SEARCH_INCOMPLETE"
    assert first.receipt is None
    assert provider.calls == 1
    assert len(store._batches) == 1
    partial_batch = next(iter(store._batches.values()))
    assert partial_batch.validate() == ()

    # A later run retries the provider; the prior immutable partial attempt remains
    # addressable by digest and cannot displace a newly complete batch.
    provider.complete = True
    second_now = NOW + timedelta(seconds=1)
    second = service.reduce(scope, snapshot, now=second_now)
    assert second.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE, second.issues
    assert provider.calls == 2
    assert len(store._batches) == 2

    historical = resolver.resolve(
        scope, snapshot, target_structure_ref="object:a",
        now=second_now, proposal_batch_digest=partial_batch.batch_digest,
    )
    assert historical.predicate_batch_digest == partial_batch.batch_digest
    assert historical.candidate_language_complete is False

    current = resolver.resolve(
        scope, snapshot, target_structure_ref="object:a",
        now=second_now + timedelta(seconds=1),
    )
    assert current.predicate_batch_digest != partial_batch.batch_digest
    assert current.candidate_language_complete is True
    assert provider.calls == 2


@pytest.mark.parametrize(
    "failure_code",
    [
        "SUBPROCESS_PREDICATE_PROPOSAL_DEADLINE_EXCEEDED",
        "SUBPROCESS_PREDICATE_PROPOSAL_OUTPUT_LIMIT_EXCEEDED",
        "SUBPROCESS_PREDICATE_PROPOSAL_PROCESS_FAILED:7",
    ],
)
def test_p_id_semantic_search_failure_is_inconclusive_not_identity_rejection(failure_code):
    scope, snapshot, base_resolver, _contract, _verifier, _signer = _evidence_backed_fixture()
    resolver, _provider, store = _with_predicate_proposals(
        base_resolver, scope.tenant_ref, complete=True,
    )

    class FailedProvider:
        def propose(self, *args, **kwargs):
            raise ValueError(failure_code)

    resolver.predicate_proposal_provider = FailedProvider()
    service, _ = make_service(projector=SnapshotPSReductionProjector(resolver))
    result = service.reduce(scope, snapshot, now=NOW)

    assert result.status == PSIdentityLockStatus.INCONCLUSIVE
    assert result.ps_status == "SEARCH_INCOMPLETE"
    assert result.receipt is None
    assert result.proof_record is None
    assert any(
        issue == "P_ID_SEMANTIC_SEARCH_INCOMPLETE:" + failure_code
        for issue in result.issues
    )
    assert store._batches == {}


def test_evidence_backed_projector_preserves_conflict_and_missing_attribute_as_unknown():
    conflict_scope, conflict_snapshot, conflict_resolver, _, _, _ = _evidence_backed_fixture(conflicting=True)
    conflict_service, _ = make_service(
        projector=SnapshotPSReductionProjector(conflict_resolver),
    )
    conflict = conflict_service.reduce(conflict_scope, conflict_snapshot, now=NOW)
    assert conflict.status == PSIdentityLockStatus.INCONCLUSIVE
    assert conflict.ps_status == "EVIDENCE_CONFLICT"

    missing_scope, missing_snapshot, missing_resolver, _, _, _ = _evidence_backed_fixture(missing_second=True)
    missing_service, _ = make_service(
        projector=SnapshotPSReductionProjector(missing_resolver),
    )
    missing = missing_service.reduce(missing_scope, missing_snapshot, now=NOW)
    assert missing.status == PSIdentityLockStatus.INCONCLUSIVE
    assert missing.ps_status == "INSUFFICIENT_EVIDENCE"


def test_authority_approved_p_id_contract_renewal_issues_fresh_scope_bound_contract():
    scope, snapshot, resolver, old_contract, contract_verifier, contract_signer = _evidence_backed_fixture()
    expanded_scope = replace(
        scope,
        object_domain=replace(
            scope.object_domain,
            snapshot_ref="objects:alpha:authority-renewal",
            closure_certificate_ref="proof:closed-object-universe:authority-renewal",
        ),
    )
    terms = PSIdentityTargetContractTerms(
        target_extension=old_contract.target_extension,
        candidate_language_ref=old_contract.candidate_language_ref,
        candidate_language_version=old_contract.candidate_language_version,
        candidate_generator_ref=old_contract.candidate_generator_ref,
        candidate_generator_version=old_contract.candidate_generator_version,
        schema=old_contract.schema,
        constants=old_contract.constants,
        candidate_language_complete=old_contract.candidate_language_complete,
    )
    service, _ = make_service(projector=SnapshotPSReductionProjector(resolver))
    assert service.has_current_contract(
        expanded_scope, snapshot, target_structure_ref="object:a", now=NOW,
    ) is False
    approval_request = PSIdentityTargetContractApprovalRequestV1.create(
        expanded_scope, snapshot, target_structure_ref="object:a",
        requester_ref="service:open-domain-identity-renewal",
        now=NOW - timedelta(minutes=1),
    )
    assert PSIdentityTargetContractApprovalRequestV1.from_payload(
        approval_request.to_payload(),
    ) == approval_request
    tampered_request_payload = {
        **approval_request.to_payload(),
        "scope_digest": "0" * 64,
    }
    with pytest.raises(ValueError, match="PS_IDENTITY_CONTRACT_APPROVAL_REQUEST_PAYLOAD_INTEGRITY_FAILED"):
        PSIdentityTargetContractApprovalRequestV1.from_payload(tampered_request_payload)

    approval_private = Ed25519PrivateKey.generate()
    approval_signer = PSIdentityTargetContractApprovalSigner(
        approval_private,
        "ed25519:ps-identity-contract-approval:test",
        issuer_ref="issuer:independent-identity-governance",
    )
    approval_verifier = Ed25519PSIdentityTargetContractApprovalVerifier(
        approval_private.public_key(),
        "ed25519:ps-identity-contract-approval:test",
        issuer_ref="issuer:independent-identity-governance",
    )
    identity_scope = expanded_scope.to_identity_local_scope("object:a")
    approval_body = {
        "tenant_ref": expanded_scope.tenant_ref,
        "scope_id": expanded_scope.scope_id,
        "target_structure_ref": "object:a",
        "request_ref": approval_request.request_ref,
        "scope_digest": identity_scope.scope_digest,
        "object_domain_digest": expanded_scope.object_domain.snapshot_digest,
        "semantic_version": expanded_scope.semantic_domain.semantic_version,
        "precision_ref": expanded_scope.semantic_domain.precision_ref,
        "logic_layer_ref": expanded_scope.logic_layer_ref,
        "limiting_standard_ref": expanded_scope.limiting_standard_ref,
        "application_range_ref": expanded_scope.application_range_ref,
        "time_window_ref": expanded_scope.time_window_ref,
        "rank_ref": expanded_scope.rank_ref,
        "source_evidence_snapshot_digest": snapshot.snapshot_digest,
        "scope_evidence_snapshot_digest": expanded_scope.evidence_domain.snapshot_digest,
        "rule_snapshot_ref": expanded_scope.rule_snapshot_ref,
        "rule_version": expanded_scope.rule_version,
        "rule_snapshot_digest": dict(expanded_scope.parameter_digests)["rule_snapshot"],
        "terms_digest": digest(terms.body()),
        "approver_ref": "approver:identity-governance-board",
        "issued_at": (NOW - timedelta(minutes=1)).isoformat(),
        "expires_at": (NOW + timedelta(hours=1)).isoformat(),
    }
    approval = approval_signer.sign(approval_body)
    renewal = PSIdentityTargetContractApprovalRenewalServiceV1(
        contract_store=resolver.contract_store,
        contract_signer=contract_signer,
        contract_verifier=contract_verifier,
        approval_verifier=approval_verifier,
    )
    renewed = renewal.issue(
        expanded_scope, snapshot, target_structure_ref="object:a",
        terms=terms, approval_request=approval_request, approval=approval, now=NOW,
    )
    assert renewed.validate() == ()
    assert renewed.scope_digest == identity_scope.scope_digest
    assert renewed.contract_ref != old_contract.contract_ref
    assert resolver.contract_store.get(
        expanded_scope.tenant_ref, expanded_scope.scope_id,
        "object:a", identity_scope.scope_digest,
    ) == renewed
    assert resolver.contract_store.verify_integrity() is True

    assert service.has_current_contract(
        expanded_scope, snapshot, target_structure_ref="object:a", now=NOW,
    ) is True
    result = service.reduce(expanded_scope, snapshot, now=NOW)
    assert result.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE
    assert result.receipt is not None
    assert result.receipt.scope_digest == identity_scope.scope_digest

    # Approval cannot be replayed for altered target-extension or language terms.
    altered_terms = replace(terms, target_extension=("object:a", "object:b"))
    with pytest.raises(
        ValueError, match="PS_IDENTITY_CONTRACT_RENEWAL_APPROVAL_VERIFICATION_FAILED",
    ):
        renewal.issue(
            expanded_scope, snapshot, target_structure_ref="object:a",
            terms=altered_terms, approval_request=approval_request, approval=approval, now=NOW,
        )
    assert resolver.contract_store.verify_integrity() is True

    tampered_approval = replace(approval, signature="A" * 86)
    with pytest.raises(
        ValueError, match="PS_IDENTITY_CONTRACT_RENEWAL_APPROVAL_VERIFICATION_FAILED",
    ):
        renewal.issue(
            expanded_scope, snapshot, target_structure_ref="object:a",
            terms=terms, approval_request=approval_request, approval=tampered_approval, now=NOW,
        )

    expired_approval = approval_signer.sign({
        **approval_body,
        "issued_at": (NOW - timedelta(minutes=1)).isoformat(),
        "expires_at": (NOW - timedelta(seconds=30)).isoformat(),
    })
    with pytest.raises(
        ValueError, match="PS_IDENTITY_CONTRACT_RENEWAL_APPROVAL_VERIFICATION_FAILED",
    ):
        renewal.issue(
            expanded_scope, snapshot, target_structure_ref="object:a",
            terms=terms, approval_request=approval_request, approval=expired_approval, now=NOW,
        )

    cross_target_terms = replace(terms, target_extension=("object:b",))
    cross_target_request = PSIdentityTargetContractApprovalRequestV1.create(
        expanded_scope, snapshot, target_structure_ref="object:b",
        requester_ref="service:open-domain-identity-renewal",
        now=NOW - timedelta(minutes=1),
    )
    with pytest.raises(
        ValueError, match="PS_IDENTITY_CONTRACT_RENEWAL_APPROVAL_VERIFICATION_FAILED",
    ):
        renewal.issue(
            expanded_scope, snapshot, target_structure_ref="object:b",
            terms=cross_target_terms, approval_request=cross_target_request,
            approval=approval, now=NOW,
        )

    wrong_approval_key = Ed25519PrivateKey.generate()
    wrong_key_verifier = Ed25519PSIdentityTargetContractApprovalVerifier(
        wrong_approval_key.public_key(),
        "ed25519:ps-identity-contract-approval:test",
        issuer_ref="issuer:independent-identity-governance",
    )
    wrong_key_renewal = PSIdentityTargetContractApprovalRenewalServiceV1(
        contract_store=resolver.contract_store,
        contract_signer=contract_signer,
        contract_verifier=contract_verifier,
        approval_verifier=wrong_key_verifier,
    )
    with pytest.raises(
        ValueError, match="PS_IDENTITY_CONTRACT_RENEWAL_APPROVAL_VERIFICATION_FAILED",
    ):
        wrong_key_renewal.issue(
            expanded_scope, snapshot, target_structure_ref="object:a",
            terms=terms, approval_request=approval_request, approval=approval, now=NOW,
        )
    assert resolver.contract_store.verify_integrity() is True

    same_root_verifier = Ed25519PSIdentityTargetContractApprovalVerifier(
        contract_signer.signing_key.public_key(),
        contract_signer.verifier_id,
        issuer_ref=contract_signer.issuer_ref,
    )
    with pytest.raises(
        ValueError, match="PS_IDENTITY_CONTRACT_RENEWAL_TRUST_ROOTS_NOT_SEPARATE",
    ):
        PSIdentityTargetContractApprovalRenewalServiceV1(
            contract_store=resolver.contract_store,
            contract_signer=contract_signer,
            contract_verifier=contract_verifier,
            approval_verifier=same_root_verifier,
        )
    assert resolver.contract_store.verify_integrity() is True



def test_p_id_identity_contract_cannot_be_reused_after_object_or_semantic_scope_expansion():
    scope, snapshot, resolver, _, _, _signer = _evidence_backed_fixture()
    service, _ = make_service(projector=SnapshotPSReductionProjector(resolver))
    original = service.reduce(scope, snapshot, now=NOW)
    assert original.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE

    expanded_objects = tuple(sorted(
        scope.object_domain.entries + (
            ObjectDomainEntry("object:c", "v1", "type:entity", h("object:c")),
        ),
        key=lambda item: item.object_ref,
    ))
    object_expanded_scope = replace(
        scope,
        object_domain=replace(
            scope.object_domain,
            snapshot_ref="objects:alpha:expanded",
            entries=expanded_objects,
        ),
    )
    object_result = service.reduce(object_expanded_scope, snapshot, now=NOW)
    assert object_result.status == PSIdentityLockStatus.CONTRACT_RENEWAL_REQUIRED
    assert object_result.contract_renewal_request is not None
    assert "P_ID_TARGET_CONTRACT_RENEWAL_REQUIRED:" in object_result.issues[0]

    expanded_semantics = tuple(sorted(
        scope.semantic_domain.bindings + (
            SemanticBinding(
                "predicate:additional", "PREDICATE", "v1", h("predicate:additional"),
            ),
        ),
        key=lambda item: item.semantic_ref,
    ))
    semantic_expanded_scope = replace(
        scope,
        semantic_domain=replace(
            scope.semantic_domain,
            snapshot_ref="semantics:alpha:expanded",
            semantic_version="sem:v2",
            bindings=expanded_semantics,
        ),
    )
    semantic_result = service.reduce(semantic_expanded_scope, snapshot, now=NOW)
    assert semantic_result.status == PSIdentityLockStatus.CONTRACT_RENEWAL_REQUIRED
    assert semantic_result.contract_renewal_request is not None
    assert "P_ID_TARGET_CONTRACT_RENEWAL_REQUIRED:" in semantic_result.issues[0]

    # A fresh signed contract can close the same proof obligation under a
    # revised object-domain snapshot, without reusing the old contract.
    object_revision_scope = replace(
        scope,
        object_domain=replace(
            scope.object_domain,
            snapshot_ref="objects:alpha:revision-2",
            closure_certificate_ref="proof:closed-object-universe:alpha:revision-2",
        ),
    )
    def sign_for_scope(updated_scope):
        return _signer.sign({
            "tenant_ref": updated_scope.tenant_ref,
            "scope_id": updated_scope.scope_id,
            "scope_digest": updated_scope.to_identity_local_scope("object:a").scope_digest,
            "target_structure_ref": "object:a",
            "object_domain_digest": updated_scope.object_domain.snapshot_digest,
            "semantic_version": updated_scope.semantic_domain.semantic_version,
            "precision_ref": updated_scope.semantic_domain.precision_ref,
            "logic_layer_ref": updated_scope.logic_layer_ref,
            "limiting_standard_ref": updated_scope.limiting_standard_ref,
            "application_range_ref": updated_scope.application_range_ref,
            "time_window_ref": updated_scope.time_window_ref,
            "rank_ref": updated_scope.rank_ref,
            "target_extension": ("object:a",),
            "candidate_language_ref": "language:eag-ps",
            "candidate_language_version": "0.2.0",
            "candidate_generator_ref": "eag-ps-finite-enumerator",
            "candidate_generator_version": "0.2.0",
            "schema": (("active", "Bool"),),
            "constants": (("active", (False, True)),),
            "candidate_language_complete": True,
            "source_evidence_snapshot_digest": snapshot.snapshot_digest,
            "scope_evidence_snapshot_digest": updated_scope.evidence_domain.snapshot_digest,
            "rule_snapshot_ref": updated_scope.rule_snapshot_ref,
            "rule_version": updated_scope.rule_version,
            "rule_snapshot_digest": dict(updated_scope.parameter_digests)["rule_snapshot"],
            "issued_at": (NOW - timedelta(minutes=1)).isoformat(),
            "expires_at": (NOW + timedelta(hours=1)).isoformat(),
        })

    assert resolver.contract_store.put(sign_for_scope(object_revision_scope))
    object_reproof = service.reduce(object_revision_scope, snapshot, now=NOW)
    assert object_reproof.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE
    assert object_reproof.scope_digest == object_revision_scope.to_identity_local_scope(
        "object:a",
    ).scope_digest

    semantic_revision_scope = replace(
        scope,
        semantic_domain=replace(
            scope.semantic_domain,
            snapshot_ref="semantics:alpha:revision-2",
            bindings=expanded_semantics,
        ),
    )
    assert resolver.contract_store.put(sign_for_scope(semantic_revision_scope))
    semantic_reproof = service.reduce(semantic_revision_scope, snapshot, now=NOW)
    assert semantic_reproof.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE
    assert semantic_reproof.scope_digest == semantic_revision_scope.to_identity_local_scope(
        "object:a",
    ).scope_digest


def test_evidence_backed_p_id_treats_expired_scope_evidence_as_unknown():
    scope, snapshot, resolver, _, _, _ = _evidence_backed_fixture(expired=True)
    service, _ = make_service(projector=SnapshotPSReductionProjector(resolver))
    result = service.reduce(scope, snapshot, now=NOW)
    assert result.status == PSIdentityLockStatus.INCONCLUSIVE
    assert result.ps_status == "INSUFFICIENT_EVIDENCE"
    assert result.locked is False
    assert result.proof_record is None
    assert result.receipt is None


def test_evidence_backed_projector_rejects_claim_payload_substitution():
    scope, snapshot, resolver, _, _, _ = _evidence_backed_fixture()
    bad_record = replace(snapshot.records[0], payload={
        "claim_id": snapshot.records[0].claim_id,
        "tenant_ref": scope.tenant_ref, "scope_id": scope.scope_id,
        "semantics_version": scope.semantic_domain.semantic_version,
        "subject_ref": "object:other", "predicate_ref": "active", "object_ref": "true",
    })
    bad_records = (bad_record, *snapshot.records[1:])
    bad_body = {
        "claims": [asdict(item) for item in snapshot.claims],
        "records": [asdict(item) for item in bad_records],
        "verification_receipts": [asdict(item) for item in snapshot.verification_receipts],
        "tenant_ref": scope.tenant_ref,
    }
    bad_snapshot = SimpleNamespace(
        claims=snapshot.claims, records=bad_records,
        verification_receipts=snapshot.verification_receipts,
        revocation_receipts=snapshot.revocation_receipts,
        snapshot_digest=digest(bad_body), tenant_ref=snapshot.tenant_ref,
    )
    source = resolver.resolve(
        scope, snapshot, target_structure_ref="object:a", now=NOW,
    )
    assert source.validate() == ()
    assert resolver.verify(
        source, scope, bad_snapshot, target_structure_ref="object:a", now=NOW,
    ) is False



def test_worker_verifies_real_signed_p_id_contract_receipt_and_revocation_snapshot():
    from lcse_nextgen.ecological_proof_reference_attestations import EcologicalProofReferenceAttestation
    from lcse_nextgen.ecological_relation_replay import (
        EcologicalParticipantIdentityProofBinding, EcologicalProofReferenceBinding,
    )
    from lcse_nextgen.proof_checker_worker import HMACReferenceTrustProfile
    from lcse_nextgen.ps_identity_revocation import (
        Ed25519PSIdentityRevocationSnapshotSigner,
        Ed25519PSIdentityRevocationSnapshotVerifier,
    )

    scope, source_snapshot, _resolver, identity_contract, contract_verifier, _signer = _evidence_backed_fixture()
    store = MemoryIdentityStore()
    # The receipt and worker trust profile must share the exact signed contract resolver.
    service, receipt_verifier = make_service(
        projector=SnapshotPSReductionProjector(_resolver), store=store,
    )
    result = service.reduce(scope, source_snapshot, now=NOW)
    assert result.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE, result.issues
    identity_record = store.get(result.receipt_ref)
    assert isinstance(identity_record, PSIdentityRecord)
    assert identity_record.validate() == ()
    receipt = identity_record.receipt

    revocation_private = Ed25519PrivateKey.generate()
    revocation_verifier_id = "ed25519:p-id-revocation:worker-test"
    revocation_issuer = "issuer:p-id-revocation:worker-test"
    revocation_signer = Ed25519PSIdentityRevocationSnapshotSigner(
        revocation_private, revocation_verifier_id, issuer_ref=revocation_issuer,
    )
    revocation_verifier = Ed25519PSIdentityRevocationSnapshotVerifier(
        revocation_private.public_key(), revocation_verifier_id,
        issuer_ref=revocation_issuer,
        max_age=timedelta(minutes=5), max_ttl=timedelta(minutes=10),
        minimum_sequence=1,
    )
    active_snapshot = revocation_signer.sign(
        tenant_ref=scope.tenant_ref, sequence=1,
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(minutes=2)).isoformat(),
        revoked_receipt_refs=(),
    )
    binding = EcologicalProofReferenceBinding(
        proof_ref="proof:p-id:" + receipt.receipt_ref.removeprefix("p-id-receipt-sha256:"),
        source_kind="P_ID_RECEIPT",
        participant_ref="object:a",
        source_scope_digest=identity_contract.scope_digest,
        source_certificate_digest=receipt.certificate_digest,
        source_contract_ref=identity_contract.contract_ref,
        source_receipt_ref=receipt.receipt_ref,
        certificate_node_ref="proof-node:p-id:worker-test",
        rule_ref="rule:lcse.ecological.proof_reference.p_id",
        rule_version="1.0.0",
        rule_digest="a" * 64,
        expected_output_digest="b" * 64,
    )
    attestation = EcologicalProofReferenceAttestation(
        relation_ref="relation:p-id:worker-test",
        binding=binding,
        identity_contract=identity_contract,
        identity_record=identity_record,
        identity_revocation_snapshot=active_snapshot,
    )
    assert attestation.validate() == ()

    profile = object.__new__(HMACReferenceTrustProfile)
    profile.ps_identity_authorities = {
        (
            receipt.issuer_ref, receipt.verifier_id, receipt.checker_ref,
            identity_contract.issuer_ref, identity_contract.verifier_id,
        ): (receipt_verifier, contract_verifier),
    }
    profile.ps_identity_revocation_authorities = {
        (revocation_issuer, revocation_verifier_id): revocation_verifier,
    }
    profile.evidence_verifier = _resolver.evidence_verifier
    profile.revocation_verifier = _resolver.revocation_verifier
    identity_binding = EcologicalParticipantIdentityProofBinding(
        participant_ref=binding.participant_ref,
        proof_ref=binding.proof_ref,
        receipt_ref=receipt.receipt_ref,
        identity_contract_ref=identity_contract.contract_ref,
        identity_scope_digest=identity_contract.scope_digest,
        certificate_digest=receipt.certificate_digest,
        checker_version=receipt.checker_version,
        candidate_language_digest=receipt.candidate_language_digest,
        candidate_language_complete=receipt.candidate_language_complete,
    )
    artifact = SimpleNamespace(
        relation_ref=attestation.relation_ref,
        participant_identity_bindings=(identity_binding,),
    )
    bundle = SimpleNamespace(
        new_scope_snapshot=scope,
        evidence_snapshot=source_snapshot,
        ecological_relation_artifacts=(artifact,),
    )
    assert profile._verify_p_id_attestation(bundle, attestation, NOW) is True

    # The receipt's checker/language claims must match the artifact's independently
    # bound participant identity proof, not fields on the generic proof-reference edge.
    profile_bundle_with_wrong_checker = SimpleNamespace(
        new_scope_snapshot=scope,
        ecological_relation_artifacts=(SimpleNamespace(
            relation_ref=attestation.relation_ref,
            participant_identity_bindings=(replace(
                identity_binding, checker_version="eag-ps-checker:wrong",
            ),),
        ),),
    )
    assert profile._verify_p_id_attestation(
        profile_bundle_with_wrong_checker, attestation, NOW,
    ) is False
    profile_bundle_with_wrong_language = SimpleNamespace(
        new_scope_snapshot=scope,
        ecological_relation_artifacts=(SimpleNamespace(
            relation_ref=attestation.relation_ref,
            participant_identity_bindings=(replace(
                identity_binding, candidate_language_digest="f" * 64,
            ),),
        ),),
    )
    assert profile._verify_p_id_attestation(
        profile_bundle_with_wrong_language, attestation, NOW,
    ) is False

    revoked_snapshot = revocation_signer.sign(
        tenant_ref=scope.tenant_ref, sequence=2,
        issued_at=(NOW - timedelta(minutes=1)).isoformat(),
        expires_at=(NOW + timedelta(minutes=2)).isoformat(),
        revoked_receipt_refs=(receipt.receipt_ref,),
    )
    revoked_attestation = replace(
        attestation, identity_revocation_snapshot=revoked_snapshot,
    )
    assert profile._verify_p_id_attestation(bundle, revoked_attestation, NOW) is False

    profile.ps_identity_revocation_authorities = {}
    assert profile._verify_p_id_attestation(bundle, attestation, NOW) is None


def test_ps_identity_service_replays_stored_certificate_and_rejects_expiry_or_tampering():
    scope = make_scope()
    store = MemoryIdentityStore()
    service, _verifier = make_service(store=store)
    result = service.reduce(scope, evidence_snapshot(), now=NOW)
    assert result.locked

    assert service.verify_record(
        scope=scope, evidence_snapshot=evidence_snapshot(),
        receipt_ref=result.receipt_ref, now=NOW + timedelta(minutes=1),
    ) == ()

    expired = service.verify_record(
        scope=scope, evidence_snapshot=evidence_snapshot(),
        receipt_ref=result.receipt_ref, now=NOW + timedelta(days=1),
    )
    assert "P_ID_REPLAY_SIGNED_RECEIPT_VERIFICATION_FAILED" in expired

    record = store.get(result.receipt_ref)
    tampered_payload = dict(record.certificate_payload)
    tampered_payload["certificate_tamper"] = True
    store.records[result.receipt_ref] = replace(
        record, certificate_payload=tampered_payload,
    )
    tampered = service.verify_record(
        scope=scope, evidence_snapshot=evidence_snapshot(),
        receipt_ref=result.receipt_ref, now=NOW + timedelta(minutes=1),
    )
    assert "P_ID_RECORD_CERTIFICATE_DIGEST_MISMATCH" in tampered


def test_typed_p_id_proof_node_independently_replays_receipt_and_eag_certificate():
    scope = make_scope()
    store = MemoryIdentityStore()
    service, _verifier = make_service(store=store)
    result = service.reduce(scope, evidence_snapshot(), now=NOW)
    assert result.locked
    receipt = result.receipt
    claim = ClaimRecord(
        "claim:alpha", "object:a", "predicate:identity", "true",
        "scope:alpha", "sem:v1",
    )
    certificate = build_p_id_identity_certificate_v2(
        proof_ref=result.proof_record.proof_ref,
        identity_proof_ref=result.proof_record.proof_ref,
        scope_digest=result.proof_record.scope.scope_digest,
        claim_ref=claim.claim_id,
        evidence_refs=result.proof_record.evidence_refs,
        target_structure_ref=receipt.target_structure_ref,
        identity_contract_ref=receipt.identity_contract_ref,
        receipt_ref=receipt.receipt_ref,
        certificate_ref=receipt.certificate_ref,
        certificate_digest=receipt.certificate_digest,
        projection_digest=receipt.projection_digest,
        source_evidence_snapshot_digest=receipt.source_evidence_snapshot_digest,
        scope_evidence_snapshot_digest=receipt.scope_evidence_snapshot_digest,
        rule_snapshot_ref=receipt.rule_snapshot_ref,
        rule_snapshot_digest=receipt.rule_snapshot_digest,
        candidate_language_digest=receipt.candidate_language_digest,
        checker_version=receipt.checker_version,
        created_at=receipt.issued_at,
    )
    assert certificate.validate() == ()
    verifier = PIdIdentityProofNodeVerifier(service)
    verified = verifier.verify_node(
        certificate.nodes[0], scope_snapshot=scope,
        evidence_snapshot=evidence_snapshot(), claim=claim,
        now=NOW + timedelta(minutes=1),
    )
    assert verified.status == "PASS", verified.issues

    wrong_claim = replace(claim, subject_ref="object:b")
    rejected = verifier.verify_node(
        certificate.nodes[0], scope_snapshot=scope,
        evidence_snapshot=evidence_snapshot(), claim=wrong_claim,
        now=NOW + timedelta(minutes=1),
    )
    assert rejected.status == "FAIL"
    assert "P_ID_NODE_SCOPE_OR_CLAIM_BINDING_MISMATCH" in rejected.issues

    expired = verifier.verify_node(
        certificate.nodes[0], scope_snapshot=scope,
        evidence_snapshot=evidence_snapshot(), claim=claim,
        now=NOW + timedelta(days=1),
    )
    assert expired.status == "FAIL"
    assert "P_ID_REPLAY_SIGNED_RECEIPT_VERIFICATION_FAILED" in expired.issues
