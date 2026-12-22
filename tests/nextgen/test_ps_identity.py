from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from types import SimpleNamespace

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen.eag_ps import (
    digest, evaluate_candidate_table, generate_finite_candidates,
)
from lcse_nextgen.model import FourValue
from lcse_nextgen.open_domain_scope import (
    EvidenceDomainEntry, EvidenceDomainSnapshot, ObjectDomainClosureStatus,
    ObjectDomainEntry, ObjectDomainSnapshot, OpenDomainScopeSnapshot,
    SemanticBinding, SemanticDomainSnapshot,
)
from lcse_nextgen.ps_identity import (
    Ed25519PSIdentityReceiptSigner, Ed25519PSIdentityReceiptVerifier,
    PSIdentityLockStatus, PSIdentityRecord, PSIdentityReductionService,
    PSReductionProjection, PSReductionSourceSnapshot, SnapshotPSReductionProjector,
)

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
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
            scope_digest=("0" * 64 if self.tamper_scope else scope.scope_digest),
            target_structure_ref=target_structure_ref,
            identity_contract_ref=(
                scope.target_contract_ref if target_structure_ref == scope.target_ref
                else "contract:" + target_structure_ref
            ),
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
            and projection.scope_digest == scope.scope_digest
            and projection.generation_manifest_digest == generation.manifest.manifest_hash
            and projection.source_evidence_snapshot_digest == evidence_snapshot.snapshot_digest
        )


class MemoryIdentityStore:
    def __init__(self):
        self.records = {}

    def tenant_context(self):
        return "tenant:alpha"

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
    assert record.receipt.scope_digest == scope.scope_digest
    assert record.receipt.identity_contract_ref == scope.target_contract_ref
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
    assert result.receipt.identity_contract_ref == "contract:object:b"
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
            scope_digest=scope.scope_digest,
            target_structure_ref=target_structure_ref,
            identity_contract_ref=(
                scope.target_contract_ref if target_structure_ref == scope.target_ref
                else "contract:" + target_structure_ref
            ),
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
            source.scope_digest == scope.scope_digest
            and source.target_structure_ref == target_structure_ref
            and source.source_evidence_snapshot_digest == evidence_snapshot.snapshot_digest
            and source.identity_contract_ref == (
                scope.target_contract_ref if target_structure_ref == scope.target_ref
                else "contract:" + target_structure_ref
            )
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
    assert incomplete.ps_status == "MINIMAL_WITHIN_GENERATED_CANDIDATES"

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
