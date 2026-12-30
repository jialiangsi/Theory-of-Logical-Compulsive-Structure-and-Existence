import os
from pathlib import Path
import uuid

import pytest

psycopg = pytest.importorskip("psycopg")

from lcse_nextgen.postgres_ecological_relation_proof_artifact_store import (
    PostgresEcologicalRelationProofArtifactStore,
)
from test_ecological_environment_derivation import (
    _build_typed_r01_artifact,
    _world,
    NOW,
)


@pytest.fixture
def postgres_ecological_artifact_store():
    dsn = os.environ.get("LCSE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("LCSE_TEST_POSTGRES_DSN is not configured")
    schema = "lcse_ecological_artifact_" + uuid.uuid4().hex
    role = "lcse_eco_artifact_app_" + uuid.uuid4().hex
    password = uuid.uuid4().hex + uuid.uuid4().hex
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "DO $$ BEGIN IF NOT EXISTS "
            "(SELECT 1 FROM pg_roles WHERE rolname='lcse_runtime') "
            "THEN CREATE ROLE lcse_runtime NOLOGIN; END IF; END $$"
        )
        connection.execute(
            f"CREATE ROLE {role} LOGIN PASSWORD '{password}' NOSUPERUSER NOBYPASSRLS"
        )
        connection.execute(f"GRANT lcse_runtime TO {role}")
        connection.execute(f"CREATE SCHEMA {schema} AUTHORIZATION {role}")

    def factory():
        return psycopg.connect(
            dsn, user=role, password=password, options=f"-c search_path={schema}",
        )

    migration_root = Path(__file__).resolve().parents[2] / "migrations" / "postgres"
    with factory() as connection:
        for number in range(36, 45):
            migration = next(migration_root.glob(f"{number:03d}_*.sql"))
            connection.execute(migration.read_text(encoding="utf-8"))

    tenant = {"value": "tenant:r01-postgres-artifact"}
    store = PostgresEcologicalRelationProofArtifactStore(
        factory, tenant_context=lambda: tenant["value"],
    )
    try:
        yield store, tenant
    finally:
        with psycopg.connect(dsn) as connection:
            connection.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            connection.execute(f"REVOKE lcse_runtime FROM {role}")
            connection.execute(f"DROP ROLE IF EXISTS {role}")


def test_postgres_schema5_r01_artifact_put_get_by_digest_roundtrip(
    postgres_ecological_artifact_store,
):
    store, tenant = postgres_ecological_artifact_store
    args = _world()
    tenant["value"] = args["scope_snapshot"].tenant_ref
    artifact, certificate, target_contract, evidence_snapshot, rule_snapshot = (
        _build_typed_r01_artifact(args)
    )

    assert artifact.schema_version == "lcse-ecological-relation-proof/5"
    assert len(artifact.obligation_bindings) == 12
    assert artifact.validate() == ()
    assert certificate.validate() == ()
    assert artifact.validate_against(
        certificate=certificate,
        constraint=args["constraint"],
        scope_snapshot=args["scope_snapshot"],
        evidence_snapshot=evidence_snapshot,
        rule_snapshot=rule_snapshot,
        target_contract=target_contract,
    ) == ()

    assert store.put(artifact, now=NOW) is True
    assert store.put(artifact) is False

    loaded = store.get_by_digest(artifact.content_digest)
    assert loaded == artifact
    assert loaded.content_digest == artifact.content_digest
    assert loaded.artifact_ref == artifact.artifact_ref
    assert loaded.environment_derivation_binding.body() == (
        artifact.environment_derivation_binding.body()
    )
    assert loaded.obligation_bindings == artifact.obligation_bindings
    assert loaded.proof_reference_bindings == artifact.proof_reference_bindings
    assert store.verify_integrity() is True

    original_tenant = tenant["value"]
    with store.connection_factory() as connection:
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)",
            (original_tenant,),
        )
        with pytest.raises(
            psycopg.errors.CheckViolation,
            match="LCSE_ECOLOGICAL_RELATION_PROOF_ARTIFACT_IMMUTABLE",
        ):
            with connection.transaction():
                connection.execute(
                    "UPDATE lcse_ecological_relation_proof_artifact "
                    "SET artifact_json='{}'::jsonb WHERE tenant_id=%s AND content_digest=%s",
                    (original_tenant, artifact.content_digest),
                )
    with store.connection_factory() as connection:
        connection.execute(
            "SELECT set_config('lcse.tenant_id', %s, true)",
            (original_tenant,),
        )
        with pytest.raises(
            psycopg.errors.CheckViolation,
            match="LCSE_ECOLOGICAL_RELATION_PROOF_ARTIFACT_EVENT_IMMUTABLE",
        ):
            with connection.transaction():
                connection.execute(
                    "UPDATE lcse_ecological_relation_proof_artifact_event "
                    "SET payload_json='{}'::jsonb WHERE tenant_id=%s",
                    (original_tenant,),
                )
    assert store.verify_integrity() is True

    tenant["value"] = "tenant:r01-postgres-artifact-other"
    assert store.get_by_digest(artifact.content_digest) is None
    with pytest.raises(
        ValueError, match="POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_TENANT_BINDING_MISMATCH",
    ):
        store.put(artifact)
    assert store.verify_integrity() is True


def test_postgres_r01_coordinator_proves_relation_and_authorizes_sir_handoff(
    postgres_ecological_artifact_store, tmp_path, monkeypatch,
):
    from dataclasses import replace
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace

    from lcse_nextgen.checker_executor import ProofRevalidationCheckerExecutor
    from lcse_nextgen.ecological_proof_reference_provider import (
        EcologicalProofReferenceAttestationProvider,
    )
    from lcse_nextgen.ecological_relation_admission import EcologicalRelationAdmissionGate
    from lcse_nextgen.ecological_relation_admission_coordinator import (
        EcologicalRelationAdmissionCoordinator,
    )
    from lcse_nextgen.ecological_relation_replay_service import (
        EcologicalRelationProofReplayService,
    )
    from lcse_nextgen.locality import ScopeExpansionDelta
    from lcse_nextgen.locality_store import SQLiteLocalScopeStore
    from lcse_nextgen.postgres_proof_revalidation_store import PostgresProofRevalidationStore
    from lcse_nextgen.postgres_proof_replay_bundle_store import PostgresProofReplayInputBundleStore
    from lcse_nextgen.proof_revalidation import ProofRevalidationPlan
    from lcse_nextgen.proof_revalidation_worker import ProofRevalidationWorker
    from lcse_nextgen.proof_replay_bundle import EcologicalRelationElementCounterfactualFrameV1
    from lcse_nextgen.relation_semantics import (
        EcologicalRelationAvailability, EcologicalRelationKind,
    )
    from lcse_nextgen.open_domain_sir_builder import OpenDomainSIRBuilder
    import lcse_nextgen.ecological_relation_admission as admission_module
    import lcse_nextgen.ecological_relation_semantics as semantics_module

    from test_ecological_local_proof_attestation import (
        _run_v6_worker_replays_element_counterfactual_denial_from_bound_frame,
    )

    artifact_store, tenant = postgres_ecological_artifact_store
    observed = _run_v6_worker_replays_element_counterfactual_denial_from_bound_frame(
        tmp_path,
    )
    artifact = observed["schema8_integrated_artifact"]
    root_bundle = observed["schema8_root_bundle"]
    root_decision = observed["schema8_full_root_v6"]
    state = observed["schema8_source_state"]
    from lcse_nextgen.proof_revalidation import ProofRevalidationStatus
    assert artifact.schema_version == "lcse-ecological-relation-proof/8"
    assert artifact.validate() == ()
    assert root_decision.status is ProofRevalidationStatus.PASS
    assert root_decision.input_bundle_digest == root_bundle.bundle_digest
    assert observed["schema8_full_root_bundle_digest"] == root_bundle.bundle_digest
    root_proof = observed["schema8_root_proof"]
    root_certificate = observed["schema8_root_certificate"]
    root_scope_snapshot = observed["schema8_root_scope_snapshot"]
    root_scope = root_scope_snapshot.to_local_scope()
    root_contract = observed["schema8_root_target_contract"]
    root_attestations = observed["schema8_root_attestations"]
    counterfactual_frames = observed["schema8_root_counterfactual_frames"]
    now = state["NOW"]
    tenant["value"] = artifact.tenant_ref

    # Reuse the same isolated PostgreSQL schema for the already-canonical
    # artifact store, durable replay store and V6 bundle store.
    factory = artifact_store.connection_factory
    migration_root = Path(__file__).resolve().parents[2] / "migrations" / "postgres"
    with factory() as connection:
        for number in (48, 49):
            migration = next(migration_root.glob(f"{number:03d}_*.sql"))
            connection.execute(migration.read_text(encoding="utf-8"))
    revalidation_store = PostgresProofRevalidationStore(
        factory, tenant_context=lambda: tenant["value"],
        initialize_schema=True, require_worker_lease=True,
    )
    bundle_store = PostgresProofReplayInputBundleStore(
        factory, tenant_context=lambda: tenant["value"],
    )
    assert artifact_store.put(artifact, now=now) is True
    persisted_artifact = artifact_store.get_by_digest(artifact.content_digest)
    assert persisted_artifact == artifact
    assert persisted_artifact.validate() == ()

    local_scope_db = SQLiteLocalScopeStore(tmp_path / "r01-admission-local-scope.sqlite")
    local_scope_db.initialize()
    local_scope_db.create_scope(root_scope, now=now)

    class _TenantLocalScopeStore:
        def __init__(self, inner):
            self.inner = inner

        def tenant_context(self):
            return tenant["value"]

        def __getattr__(self, name):
            return getattr(self.inner, name)

    local_scope_store = _TenantLocalScopeStore(local_scope_db)

    # The artifact's local proof references are the exact historical leaves
    # already attested by the root bundle. Keep the immutable historical
    # certificates in the PostgreSQL replay store; new-scope proof records are
    # read back from the durable local-scope store.
    historical_by_ref = {}
    certificates = {root_certificate.certificate_digest: root_certificate}
    for attestation in root_attestations:
        source_proof = getattr(attestation, "source_proof", None)
        source_certificate = getattr(attestation, "source_certificate", None)
        if source_proof is not None:
            historical_by_ref[source_proof.proof_ref] = source_proof
        if source_certificate is not None:
            certificates[source_certificate.certificate_digest] = source_certificate
    historical_by_ref[root_proof.proof_ref] = root_proof
    historical_proofs = tuple(sorted(
        historical_by_ref.values(), key=lambda item: item.proof_ref,
    ))
    direct_local_refs = tuple(sorted({
        item.proof_ref for item in artifact.proof_reference_bindings
        if item.source_kind == "LOCAL_PROOF_CERTIFICATE"
    }))
    assert len(direct_local_refs) == 13
    assert set(direct_local_refs).issubset(historical_by_ref)
    # The attested source DAG may contain additional transitive local proofs
    # beyond the 13 direct R01 role/subject bindings; preserve all of them.
    assert len(historical_proofs) >= len(direct_local_refs) + 1

    # Seed only immutable historical proof rows (no worker tasks) so the
    # coordinator can resolve the source closure before registering its
    # replay plan. The real plan is then independently executed below.
    seed_provisional = ProofRevalidationPlan(
        plan_id="", new_scope=root_scope, tasks=(),
        retained_old_scope_proof_refs=tuple(sorted(historical_by_ref)),
        created_at=now.isoformat(),
    )
    seed_plan = replace(
        seed_provisional,
        plan_id="proof-revalidation-plan:" + seed_provisional.plan_digest,
    )
    assert seed_plan.validate() == ()
    assert revalidation_store.register_plan(seed_plan, historical_proofs, now=now)

    base_builder = state["builder"]
    # The existing two-P_id V6 fixture exposes the exact independently
    # checked source-task bundles; retain those typed frames when rebuilding
    # the coordinator's plan rather than guessing from the root frame.
    source_bundles = state["source_bundles"]
    base_contract_store = base_builder.target_contract_store
    base_contract_store.contracts[root_contract.contract_ref] = root_contract
    scope_snapshot_provider = base_builder.scope_snapshot_provider
    historical_root_snapshot = observed["schema8_root_historical_scope_snapshot"]
    scope_snapshot_provider.snapshots[
        "open-domain-scope-sha256:" + historical_root_snapshot.scope_digest
    ] = historical_root_snapshot
    scope_snapshot_provider.snapshots[
        "open-domain-scope-sha256:" + root_scope_snapshot.scope_digest
    ] = root_scope_snapshot

    identity_records = {}
    identity_contracts = {}
    revocation_snapshots = {}
    baseline_scope_snapshots = {}
    baseline_evidence_snapshots = {}
    for attestation in root_attestations:
        source_scope_snapshot = getattr(attestation, "source_scope_snapshot", None)
        if source_scope_snapshot is not None and hasattr(source_scope_snapshot, "to_local_scope"):
            scope_snapshot_provider.snapshots[
                "open-domain-scope-sha256:" + source_scope_snapshot.scope_digest
            ] = source_scope_snapshot
        source_target_contract = getattr(attestation, "source_target_contract", None)
        if source_target_contract is not None:
            base_contract_store.contracts[source_target_contract.contract_ref] = (
                source_target_contract
            )
        identity_record = getattr(attestation, "identity_record", None)
        identity_contract = getattr(attestation, "identity_contract", None)
        if identity_record is not None:
            identity_records[identity_record.receipt.receipt_ref] = identity_record
            revocation_snapshot = getattr(
                attestation, "identity_revocation_snapshot", None,
            )
            if revocation_snapshot is not None:
                revocation_snapshots[identity_record.receipt.receipt_ref] = (
                    revocation_snapshot
                )
        if identity_contract is not None:
            identity_contracts[identity_contract.contract_ref] = identity_contract
        if (
            identity_contract is not None
            and source_scope_snapshot is not None
            and getattr(attestation, "source_evidence_snapshot", None) is not None
        ):
            baseline_key = (
                attestation.binding.participant_ref,
                attestation.binding.source_scope_digest,
                identity_contract.contract_ref,
            )
            previous_snapshot = baseline_scope_snapshots.get(baseline_key)
            if previous_snapshot is not None and previous_snapshot != source_scope_snapshot:
                raise AssertionError("R01 baseline scope snapshot binding conflict")
            baseline_scope_snapshots[baseline_key] = source_scope_snapshot
            snapshot = attestation.source_evidence_snapshot
            baseline_evidence_snapshots[snapshot.snapshot_digest] = snapshot

    class _TargetContractStore:
        def get(self, ref):
            return base_contract_store.get(ref)

        def tenant_context(self):
            return tenant["value"]

        def verify_integrity(self):
            return all(
                item.validate() == ()
                for item in base_contract_store.contracts.values()
            )

        def __getattr__(self, name):
            return getattr(base_contract_store, name)

    target_contract_store = _TargetContractStore()

    class _CertificateStore:
        def get(self, certificate_digest):
            return certificates.get(certificate_digest)

        def tenant_context(self):
            return tenant["value"]

        def verify_integrity(self):
            return all(item.validate() == () for item in certificates.values())

    certificate_store = _CertificateStore()

    class _IdentityRecordStore:
        def get(self, receipt_ref):
            return identity_records.get(receipt_ref)

        def tenant_context(self):
            return tenant["value"]

        def verify_integrity(self):
            return all(item.validate() == () for item in identity_records.values())

    identity_record_store = _IdentityRecordStore()

    class _IdentityContractStore:
        def get(
            self, tenant_ref, scope_id, target_ref, scope_digest=None, *,
            contract_ref=None, now=None,
        ):
            matches = [
                item for item in identity_contracts.values()
                if item.tenant_ref == tenant_ref
                and item.scope_id == scope_id
                and item.target_structure_ref == target_ref
                and (scope_digest is None or item.scope_digest == scope_digest)
                and (contract_ref is None or item.contract_ref == contract_ref)
            ]
            if now is not None:
                instant = now.astimezone(timezone.utc)
                matches = [
                    item for item in matches
                    if datetime.fromisoformat(item.issued_at.replace("Z", "+00:00")) <= instant
                    and datetime.fromisoformat(item.expires_at.replace("Z", "+00:00")) > instant
                ]
            return matches[0] if len(matches) == 1 else None

        def tenant_context(self):
            return tenant["value"]

        def verify_integrity(self):
            return all(item.validate() == () for item in identity_contracts.values())

    identity_contract_store = _IdentityContractStore()

    underlying_evidence_store = base_builder.evidence_store
    underlying_rule_store = base_builder.rule_store

    class _EvidenceStore:
        def snapshot(self):
            return state["bundle_evidence_snapshot"]

        def snapshot_for_claims(self, *args, **kwargs):
            return underlying_evidence_store.snapshot_for_claims(*args, **kwargs)

        def tenant_context(self):
            return tenant["value"]

        def verify_integrity(self):
            return state["bundle_evidence_snapshot"].validate() == ()

        def __getattr__(self, name):
            return getattr(underlying_evidence_store, name)

    evidence_store = _EvidenceStore()

    class _RuleStore:
        def snapshot(self):
            return underlying_rule_store.snapshot()

        def get_rule_with_receipt(self, *args, **kwargs):
            return underlying_rule_store.get_rule_with_receipt(*args, **kwargs)

        def tenant_context(self):
            return tenant["value"]

        def verify_integrity(self):
            return self.snapshot().validate() == ()

    rule_store = _RuleStore()
    base_builder.target_contract_store = target_contract_store
    base_builder.evidence_store = evidence_store
    base_builder.rule_store = rule_store
    base_builder.ecological_relation_artifact_store = artifact_store
    base_builder.bundle_store = bundle_store

    def _revocation_snapshot_resolver(identity_contract, identity_record):
        receipt_ref = identity_record.receipt.receipt_ref
        snapshot = revocation_snapshots.get(receipt_ref)
        if snapshot is None:
            snapshot = state.get("active_revocation_snapshot")
        if snapshot is None:
            raise ValueError("R01_TEST_REVOCATION_SNAPSHOT_MISSING")
        return snapshot

    def _baseline_scope_snapshot_resolver(participant_ref, scope_digest, identity_contract):
        snapshot = baseline_scope_snapshots.get((
            participant_ref, scope_digest, identity_contract.contract_ref,
        ))
        if snapshot is None:
            raise ValueError("R01_TEST_BASELINE_SCOPE_SNAPSHOT_MISSING")
        return snapshot

    def _baseline_evidence_snapshot_resolver(snapshot_digest, tenant_ref):
        snapshot = baseline_evidence_snapshots.get(snapshot_digest)
        if snapshot is None or tenant_ref != tenant["value"]:
            raise ValueError("R01_TEST_BASELINE_EVIDENCE_SNAPSHOT_MISSING")
        return snapshot

    attestation_provider = EcologicalProofReferenceAttestationProvider.from_stores(
        artifact_store=artifact_store,
        target_contract_store=target_contract_store,
        identity_contract_store=identity_contract_store,
        identity_record_store=identity_record_store,
        identity_revocation_snapshot_resolver=_revocation_snapshot_resolver,
        baseline_scope_snapshot_resolver=_baseline_scope_snapshot_resolver,
        baseline_evidence_snapshot_resolver=_baseline_evidence_snapshot_resolver,
        revalidation_store=revalidation_store,
        certificate_store=certificate_store,
        scope_snapshot_store=scope_snapshot_provider,
        bundle_store=bundle_store,
        clock=lambda: now,
    )
    base_builder.ecological_attestation_provider = attestation_provider

    p_id_children_by_parent = {}
    frame_by_proof_ref = {}
    frames_by_target = {
        frame.denied_target_ref: frame for frame in counterfactual_frames
    }
    from lcse_nextgen.proof_certificate_v2 import P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
    for attestation in root_attestations:
        if (
            attestation.binding.source_kind == "P_ID_RECEIPT"
            and attestation.parent_proof_ref
        ):
            p_id_children_by_parent.setdefault(
                attestation.parent_proof_ref, [],
            ).append(attestation)
        if (
            attestation.binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
            and attestation.source_certificate is not None
        ):
            denial_nodes = [
                node for node in attestation.source_certificate.nodes
                if node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
            ]
            if denial_nodes:
                source_bundle = source_bundles.get(
                    attestation.binding.proof_ref,
                )
                source_bundle_issues = (
                    ("SOURCE_BUNDLE_MISSING",) if source_bundle is None
                    else tuple(source_bundle.validate())
                )
                source_snapshot_digest = (
                    source_bundle.new_scope_snapshot.to_local_scope().scope_digest
                    if source_bundle is not None
                    and source_bundle.new_scope_snapshot is not None
                    else ""
                )
                attested_replay_scope_digest = getattr(
                    getattr(attestation, "source_revalidation_scope", None),
                    "scope_digest", "",
                )
                if (
                    source_bundle is None
                    or source_bundle_issues
                    or not attested_replay_scope_digest
                    or source_snapshot_digest != attested_replay_scope_digest
                    or source_bundle.task.proof_ref != attestation.binding.proof_ref
                    or source_bundle.proof.proof_ref != attestation.binding.proof_ref
                ):
                    raise AssertionError((
                        "R01 source V6 bundle/frame provenance is not bound",
                        attestation.binding.proof_ref,
                        source_bundle_issues,
                        source_snapshot_digest,
                        root_scope.scope_digest,
                    ))
                frame_by_proof_ref[attestation.binding.proof_ref] = (
                    source_bundle.ecological_counterfactual_frames
                )

    coordinator_debug = []

    class _AttestedBundleProvider:
        def build(self, plan, task, proof, certificate):
            has_counterfactual_denial = any(
                node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
                for node in certificate.nodes
            )
            source_attestations = tuple(sorted(
                p_id_children_by_parent.get(proof.proof_ref, ())
                if has_counterfactual_denial else (),
                key=lambda item: (
                    item.relation_ref, item.parent_proof_ref, item.binding.proof_ref,
                ),
            ))
            is_root_proof = proof.proof_ref == root_proof.proof_ref
            frames = (
                counterfactual_frames if is_root_proof
                else frame_by_proof_ref.get(proof.proof_ref, ())
            )
            if is_root_proof and frames:
                attestation_resolver = base_builder.ecological_attestation_provider
                if not callable(getattr(attestation_resolver, "resolve", None)):
                    raise AssertionError("R01 root attestation resolver is unavailable")
                # Use the exact attestations resolved for this coordinator plan,
                # not the historical fixture tuple: each source revalidation
                # scope is plan-bound and may have a distinct committed snapshot.
                coordinator_root_attestations = attestation_resolver.resolve(
                    plan, task, proof, certificate,
                )
                rebound_root_frames = []
                for frame in frames:
                    denial_role = (
                        "R01_PARTICIPANT_P_ID_DENIAL"
                        if isinstance(frame, EcologicalRelationElementCounterfactualFrameV1)
                        else "R01_DERIVED_TARGET_P_ID_DENIAL"
                    )
                    matching_source_attestations = tuple(
                        item for item in coordinator_root_attestations
                        if item.relation_ref == frame.relation_ref
                        and item.binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
                        and item.binding.semantic_role == denial_role
                        and item.binding.subject_ref == frame.denied_target_ref
                    )
                    if len(matching_source_attestations) > 1:
                        raise AssertionError(
                            "R01 root counterfactual frame has ambiguous source attestation"
                        )
                    if matching_source_attestations:
                        source_scope = matching_source_attestations[0].source_revalidation_scope
                        source_scope_ref = getattr(
                            source_scope, "open_domain_scope_snapshot_ref", "",
                        )
                        if isinstance(source_scope_ref, str) and source_scope_ref.startswith(
                            "open-domain-scope-sha256:"
                        ):
                            frame = replace(
                                frame,
                                base_scope_digest=source_scope_ref.removeprefix(
                                    "open-domain-scope-sha256:"
                                ),
                            )
                    rebound_root_frames.append(frame)
                frames = tuple(rebound_root_frames)
            # The root bundle carries the full local-proof attestations, so its
            # original frame base digests must continue to match each source
            # attestation's revalidation-scope snapshot ref. Standalone source
            # task bundles carry only nested P_id receipt attestations; rebind
            # their base-scope edge to the exact coordinator replay plan while
            # preserving the counterfactual scope/evidence snapshots unchanged.
            if not is_root_proof and frames:
                base_scope_ref = getattr(
                    plan.new_scope, "open_domain_scope_snapshot_ref", "",
                )
                base_scope_snapshot = scope_snapshot_provider.snapshots.get(base_scope_ref)
                if base_scope_snapshot is None:
                    raise AssertionError("R01 coordinator replay scope snapshot is unavailable")
                frames = tuple(
                    replace(frame, base_scope_digest=base_scope_snapshot.scope_digest)
                    for frame in frames
                )
            if any(frame.validate() for frame in frames):
                raise AssertionError("R01 coordinator counterfactual frame binding is invalid")
            bundle = base_builder.build(
                plan, task, proof, certificate,
                ecological_proof_reference_attestations=source_attestations,
                ecological_counterfactual_frames=frames,
            )
            if is_root_proof:
                profile = state["pinned_profile"]
                profile_ok = profile.verify_ecological_artifacts(bundle)
                if profile_ok is not True:
                    from lcse_nextgen.ecological_proof_reference_attestations import (
                        validate_proof_source_closure_graph,
                    )
                    expected_direct = {
                        item.proof_ref: item for item in artifact.proof_reference_bindings
                    }
                    closure_issues = validate_proof_source_closure_graph(
                        bundle.ecological_proof_reference_attestations,
                        expected_direct,
                        artifact.relation_ref,
                    )
                    source_checks = []
                    for attestation in bundle.ecological_proof_reference_attestations:
                        if attestation.binding.source_kind == "P_ID_RECEIPT":
                            verified = profile._verify_p_id_attestation(
                                bundle, attestation, now,
                            )
                            detail = getattr(profile, "_last_p_id_attestation_error", "")
                        else:
                            verified = profile._verify_local_proof_attestation(
                                bundle, attestation, now,
                            )
                            detail = getattr(
                                profile, "last_local_proof_attestation_failure", "",
                            )
                        source_checks.append((
                            attestation.parent_proof_ref,
                            attestation.binding.proof_ref,
                            verified,
                            detail,
                        ))
                    root_nodes = {
                        node.node_ref: node for node in bundle.certificate.nodes
                    }
                    evidence_mismatches = tuple(
                        (
                            binding.proof_ref,
                            (
                                tuple(root_nodes[binding.certificate_node_ref].evidence_refs)
                                if binding.certificate_node_ref in root_nodes else ()
                            ),
                            tuple(binding.source_evidence_refs),
                        )
                        for binding in expected_direct.values()
                        if binding.certificate_node_ref not in root_nodes
                        or root_nodes[binding.certificate_node_ref].evidence_refs
                            != binding.source_evidence_refs
                    )
                    coordinator_debug.append((
                        "ROOT_SOURCE_CLOSURE_DIAGNOSTIC",
                        profile_ok, closure_issues, evidence_mismatches,
                        tuple(source_checks),
                    ))
            return bundle

    executor = ProofRevalidationCheckerExecutor(
        state["worker"], state["source_signer"],
        checker_ref=state["source_checker_ref"],
        checker_version=state["source_checker_version"],
        receipt_ttl_seconds=300,
        clock=lambda: now,
        certificate_store=certificate_store,
        require_certificate_artifact=True,
        input_bundle_provider=_AttestedBundleProvider(),
    )
    worker_clock_state = {"ticks": 0}

    def worker_clock():
        # PostgreSQL lease heartbeats require strictly increasing timestamps.
        # Keep the integration deterministic without freezing the worker clock.
        worker_clock_state["ticks"] += 1
        return now + timedelta(milliseconds=worker_clock_state["ticks"])

    worker = ProofRevalidationWorker(
        revalidation_store, executor, state["source_verifier"],
        worker_id="r01-schema8-coordinator-v6",
        lease_seconds=60, clock=worker_clock,
    )
    replay_service = EcologicalRelationProofReplayService(
        revalidation_store, worker, local_scope_store, max_tasks=100,
    )

    gate = EcologicalRelationAdmissionGate(
        target_contract_store=target_contract_store,
        target_contract_verifier=state["local_authority"],
        artifact_store=artifact_store,
        certificate_store=certificate_store,
        revalidation_store=revalidation_store,
        receipt_verifier=state["source_verifier"],
        local_scope_store=local_scope_store,
        evidence_store=evidence_store,
        rule_store=rule_store,
        identity_record_store=identity_record_store,
        identity_receipt_verifier=state["receipt_verifier"],
        identity_contract_store=identity_contract_store,
        identity_contract_verifier=state["source_resolver"].contract_verifier,
        proof_reference_trust_profile=state["pinned_profile"],
    )
    # The coordinator's V6 worker and AdmissionGate must share the exact same
    # complete schema/8 trust profile; a legacy partial profile is not an
    # acceptable substitute for the independently pinned worker authority.
    assert gate.proof_reference_trust_profile is state["pinned_profile"]
    assert gate.proof_reference_trust_profile.verify_ecological_artifacts(
        root_bundle,
    ) is True
    # Preflight must run against the declared-but-not-yet-public relation.
    # Only after the real replay service completes do we exercise the final
    # admission branch as if the finite R01 formalization gate had promoted it.
    original_availability = admission_module.ecological_relation_availability

    def _candidate_formalized(kind):
        if kind is EcologicalRelationKind.ENVIRONMENT_DERIVATION:
            return EcologicalRelationAvailability.FORMALIZED
        return original_availability(kind)

    class _StagedAdmissionGate:
        def __init__(self, inner):
            self.inner = inner

        def preflight(self, *args, **kwargs):
            return self.inner.preflight(*args, **kwargs)

        def evaluate(self, *args, **kwargs):
            monkeypatch.setattr(
                admission_module, "ecological_relation_availability",
                _candidate_formalized,
            )
            monkeypatch.setattr(
                semantics_module, "ecological_relation_availability",
                _candidate_formalized,
            )
            return self.inner.evaluate(*args, **kwargs)

        def __getattr__(self, name):
            return getattr(self.inner, name)

    coordinator = EcologicalRelationAdmissionCoordinator(
        replay_service, _StagedAdmissionGate(gate),
        proof_replay_bundle_store=bundle_store,
    )

    decision = coordinator.evaluate(
        root_scope_snapshot, now=now, plan_created_at=now,
        evidence_snapshot_digest=root_bundle.evidence_snapshot.snapshot_digest,
        rule_snapshot_digest=root_bundle.rule_snapshot.snapshot_digest,
    )
    assert decision.status == "SATISFIED", (
        decision.status, decision.issues, coordinator.last_failure_detail,
        tuple(coordinator_debug),
    )
    assert decision.satisfied
    assert decision.relation_ref == artifact.relation_ref
    assert decision.artifact_digest == artifact.content_digest
    assert len(decision.semantic_proof_digest) == 64
    assert set(direct_local_refs).issubset(decision.verified_proof_refs)
    replay_plan = revalidation_store.get_plan(decision.replay_plan_id)
    assert replay_plan is not None and replay_plan.validate() == ()
    assert len(replay_plan.tasks) >= len(direct_local_refs) + 1
    for task in replay_plan.tasks:
        task_record = revalidation_store.get_task_record(task.task_id)
        assert task_record is not None
        assert getattr(task_record.status, "value", task_record.status) == "PASS"
        assert task_record.receipt_digest
        assert revalidation_store.get_receipt(task_record.receipt_digest) is not None
        assert bundle_store.get_by_task_id(task.task_id) is not None
        outcome = task_record.outcome
        assert outcome is not None and outcome.new_proof is not None
        stored_new_proof = local_scope_store.get_proof(outcome.new_proof.proof_ref)
        assert getattr(stored_new_proof, "proof", None) == outcome.new_proof
    assert revalidation_store.verify_integrity(state["source_verifier"])
    assert bundle_store.verify_integrity()
    assert local_scope_store.verify_integrity()
    assert artifact_store.verify_integrity()

    # A satisfied relation decision is the only path that may authorize the
    # downstream SIR builder when this scope declares relation constraints.
    sir_handoff = SimpleNamespace(
        relation_value="TRUE",
        relation_graph_digest=root_scope_snapshot.relation_constraints_digest,
        relation_evaluation_digest=decision.semantic_proof_digest,
    )
    OpenDomainSIRBuilder._validate_relation_gate_binding(
        root_scope_snapshot, sir_handoff,
    )
