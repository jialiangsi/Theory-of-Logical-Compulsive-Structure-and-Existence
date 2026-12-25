"""Hardened PostgreSQL composition root for durable OpenDomain execution.

Database migrations must be applied by the deployment/migration identity before
constructing this runtime. Tenant identity is supplied by authenticated server
context and is never inferred from request/model data.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .open_domain import (
    CandidateGenerator, EvidenceProvider, FormalCandidateChecker, OpenDomainPipeline,
)
from .postgres_candidate_store import PostgresCandidateStore
from .postgres_evidence_store import PostgresEvidenceStore
from .postgres_locality_store import PostgresLocalScopeStore
from .postgres_open_domain_run_store import PostgresOpenDomainRunStore
from .postgres_proof_certificate_store import PostgresProofCertificateStore
from .postgres_proof_revalidation_store import PostgresProofRevalidationStore
from .postgres_proof_replay_bundle_store import PostgresProofReplayInputBundleStore
from .postgres_proof_target_contract_store import PostgresProofTargetContractStore
from .postgres_ecological_relation_proof_artifact_store import PostgresEcologicalRelationProofArtifactStore
from .postgres_ps_identity_store import PostgresPSIdentityRecordStore
from .postgres_ps_identity_contract_store import PostgresPSIdentityTargetContractStore
from .postgres_ps_predicate_proposal_batch_store import PostgresPSPredicateProposalBatchStore


@dataclass(frozen=True)
class PostgresOpenDomainCoordinatorDependencies:
    """Exact store instances available when composing ecological replay/admission."""

    tenant_context: Callable[[], str]
    evidence_store: PostgresEvidenceStore
    candidate_store: PostgresCandidateStore
    local_scope_store: PostgresLocalScopeStore
    run_store: PostgresOpenDomainRunStore
    proof_certificate_store: PostgresProofCertificateStore
    proof_revalidation_store: PostgresProofRevalidationStore
    proof_target_contract_store: PostgresProofTargetContractStore
    ecological_relation_artifact_store: PostgresEcologicalRelationProofArtifactStore
    proof_replay_bundle_store: PostgresProofReplayInputBundleStore
    identity_record_store: PostgresPSIdentityRecordStore | None
    identity_contract_store: PostgresPSIdentityTargetContractStore | None
    identity_reducer: Any
    proof_revalidation_runtime: Any
    predicate_proposal_batch_store: PostgresPSPredicateProposalBatchStore | None = None


@dataclass(frozen=True)
class PostgresOpenDomainRuntime:
    pipeline: OpenDomainPipeline
    evidence_store: PostgresEvidenceStore
    candidate_store: PostgresCandidateStore
    local_scope_store: PostgresLocalScopeStore
    run_store: PostgresOpenDomainRunStore
    proof_certificate_store: PostgresProofCertificateStore
    proof_revalidation_store: PostgresProofRevalidationStore
    identity_record_store: PostgresPSIdentityRecordStore | None = None
    identity_contract_store: PostgresPSIdentityTargetContractStore | None = None
    ecological_relation_admission_coordinator: Any | None = None
    proof_replay_bundle_store: PostgresProofReplayInputBundleStore | None = None
    proof_target_contract_store: PostgresProofTargetContractStore | None = None
    ecological_relation_artifact_store: PostgresEcologicalRelationProofArtifactStore | None = None
    proof_revalidation_runtime: Any | None = None
    predicate_proposal_batch_store: PostgresPSPredicateProposalBatchStore | None = None


def create_postgres_open_domain_runtime(
    *,
    generator: CandidateGenerator,
    evidence_provider: EvidenceProvider,
    formal_checker: FormalCandidateChecker,
    tenant_context: Callable[[], str],
    evidence_verifier: Any,
    formal_verifier: Any,
    connection_factory: Callable[[], Any] | None = None,
    dsn: str | None = None,
    revocation_verifier: Any = None,
    verify_run_integrity_on_startup: bool = True,
    verify_certificate_integrity_on_startup: bool = True,
    identity_reducer: Any | None = None,
    proof_revalidation_runtime: Any | None = None,
    predicate_proposal_batch_store: PostgresPSPredicateProposalBatchStore | None = None,
    ecological_relation_admission_coordinator_factory: Callable[
        [PostgresOpenDomainCoordinatorDependencies], Any
    ] | None = None,
) -> PostgresOpenDomainRuntime:
    """Build an OpenDomain pipeline with durable PostgreSQL stores.

    This function deliberately does not run migrations or create schema. The
    caller must use the separate migration identity, then provide a least-
    privilege runtime connection and authenticated tenant-context callback.
    """
    if not callable(tenant_context):
        raise ValueError("OPEN_DOMAIN_RUNTIME_TENANT_CONTEXT_REQUIRED")
    if (
        ecological_relation_admission_coordinator_factory is not None
        and not callable(ecological_relation_admission_coordinator_factory)
    ):
        raise ValueError("OPEN_DOMAIN_RUNTIME_ECOLOGICAL_COORDINATOR_FACTORY_INVALID")
    if connection_factory is not None and not callable(connection_factory):
        raise ValueError("OPEN_DOMAIN_RUNTIME_CONNECTION_FACTORY_INVALID")
    if connection_factory is not None and dsn is not None:
        raise ValueError("OPEN_DOMAIN_RUNTIME_CONNECTION_CONFIGURATION_AMBIGUOUS")
    if connection_factory is None and (not isinstance(dsn, str) or not dsn.strip()):
        raise ValueError("OPEN_DOMAIN_RUNTIME_POSTGRES_CONNECTION_REQUIRED")
    if evidence_verifier is None or formal_verifier is None:
        raise ValueError("OPEN_DOMAIN_RUNTIME_TRUST_VERIFIERS_REQUIRED")
    if (
        type(verify_run_integrity_on_startup) is not bool
        or type(verify_certificate_integrity_on_startup) is not bool
    ):
        raise ValueError("OPEN_DOMAIN_RUNTIME_STARTUP_AUDIT_FLAG_INVALID")

    connection_args = (
        {"connection_factory": connection_factory}
        if connection_factory is not None else {"dsn": dsn}
    )
    evidence_kwargs = {
        **connection_args, "tenant_context": tenant_context,
        "verifier": evidence_verifier,
    }
    if revocation_verifier is not None:
        evidence_kwargs["revocation_verifier"] = revocation_verifier
    if proof_revalidation_runtime is not None:
        if connection_factory is None:
            raise ValueError(
                "POSTGRES_OPEN_DOMAIN_SHARED_CONNECTION_FACTORY_REQUIRED"
            )
        required_runtime_stores = (
            "evidence_store", "certificate_store", "open_domain_run_store",
            "revalidation_store", "target_contract_store",
            "ecological_relation_artifact_store", "input_bundle_store",
            "input_bundle_builder", "worker", "executor",
            "rule_store", "rule_expression_store",
        )
        if any(getattr(proof_revalidation_runtime, name, None) is None
               for name in required_runtime_stores):
            raise ValueError("POSTGRES_OPEN_DOMAIN_PROOF_REVALIDATION_RUNTIME_INCOMPLETE")
        if not callable(getattr(proof_revalidation_runtime, "verify_schema", None)):
            raise ValueError("POSTGRES_OPEN_DOMAIN_PROOF_REVALIDATION_RUNTIME_INVALID")
        def same_context(candidate):
            return (
                candidate is tenant_context
                or (
                    getattr(candidate, "__self__", None) is getattr(tenant_context, "__self__", object())
                    and getattr(candidate, "__func__", None) is getattr(tenant_context, "__func__", None)
                )
            )
        runtime_stores = (
            proof_revalidation_runtime.evidence_store,
            proof_revalidation_runtime.certificate_store,
            proof_revalidation_runtime.open_domain_run_store,
            proof_revalidation_runtime.revalidation_store,
            proof_revalidation_runtime.target_contract_store,
            proof_revalidation_runtime.ecological_relation_artifact_store,
            proof_revalidation_runtime.input_bundle_store,
            proof_revalidation_runtime.rule_store,
            proof_revalidation_runtime.rule_expression_store,
        )
        if not all(
            same_context(getattr(store, "tenant_context", None))
            for store in runtime_stores
        ):
            raise ValueError("POSTGRES_OPEN_DOMAIN_PROOF_REVALIDATION_TENANT_CONTEXT_MISMATCH")
        if not all(
            getattr(store, "connection_factory", None) is connection_factory
            for store in runtime_stores
        ):
            raise ValueError("POSTGRES_OPEN_DOMAIN_PROOF_REVALIDATION_DATABASE_MISMATCH")
        if proof_revalidation_runtime.evidence_store.verifier is not evidence_verifier:
            raise ValueError("POSTGRES_OPEN_DOMAIN_PROOF_REVALIDATION_EVIDENCE_VERIFIER_MISMATCH")
        if (
            revocation_verifier is not None
            and proof_revalidation_runtime.evidence_store.revocation_verifier is not revocation_verifier
        ):
            raise ValueError("POSTGRES_OPEN_DOMAIN_PROOF_REVALIDATION_REVOCATION_VERIFIER_MISMATCH")
        if proof_revalidation_runtime.verify_schema() is not True:
            raise ValueError("POSTGRES_OPEN_DOMAIN_PROOF_REVALIDATION_SCHEMA_NOT_READY")
        bundle_builder = proof_revalidation_runtime.input_bundle_builder
        if (
            getattr(bundle_builder, "bundle_store", None)
                is not proof_revalidation_runtime.input_bundle_store
            or getattr(proof_revalidation_runtime.executor, "input_bundle_provider", None)
                is not bundle_builder
            or getattr(proof_revalidation_runtime.worker, "store", None)
                is not proof_revalidation_runtime.revalidation_store
            or getattr(proof_revalidation_runtime.worker, "executor", None)
                is not proof_revalidation_runtime.executor
        ):
            raise ValueError("POSTGRES_OPEN_DOMAIN_PROOF_REVALIDATION_RUNTIME_CHAIN_MISMATCH")
        evidence_store = proof_revalidation_runtime.evidence_store
        run_store = proof_revalidation_runtime.open_domain_run_store
        proof_certificate_store = proof_revalidation_runtime.certificate_store
        proof_revalidation_store = proof_revalidation_runtime.revalidation_store
        proof_target_contract_store = proof_revalidation_runtime.target_contract_store
        ecological_relation_artifact_store = (
            proof_revalidation_runtime.ecological_relation_artifact_store
        )
        proof_replay_bundle_store = proof_revalidation_runtime.input_bundle_store
    else:
        if ecological_relation_admission_coordinator_factory is not None:
            raise ValueError(
                "POSTGRES_OPEN_DOMAIN_COORDINATOR_REQUIRES_PROOF_REVALIDATION_RUNTIME"
            )
        evidence_store = PostgresEvidenceStore(**evidence_kwargs)
        run_store = PostgresOpenDomainRunStore(
            **connection_args, tenant_context=tenant_context,
            verify_on_startup=verify_run_integrity_on_startup,
        )
        proof_certificate_store = PostgresProofCertificateStore(
            **connection_args, tenant_context=tenant_context,
            verify_on_startup=verify_certificate_integrity_on_startup,
        )
        proof_revalidation_store = PostgresProofRevalidationStore(
            **connection_args, tenant_context=tenant_context,
            require_worker_lease=True,
        )
        proof_target_contract_store = None
        ecological_relation_artifact_store = None
        proof_replay_bundle_store = None
    candidate_store = PostgresCandidateStore(
        **connection_args, tenant_context=tenant_context,
        verifier=evidence_verifier, formal_verifier=formal_verifier,
    )
    local_scope_store = PostgresLocalScopeStore(
        **connection_args, tenant_context=tenant_context,
    )
    identity_record_store = None
    identity_contract_store = None
    if predicate_proposal_batch_store is not None and not isinstance(
        predicate_proposal_batch_store, PostgresPSPredicateProposalBatchStore,
    ):
        raise ValueError("POSTGRES_OPEN_DOMAIN_PREDICATE_PROPOSAL_STORE_INVALID")
    if identity_reducer is None and predicate_proposal_batch_store is not None:
        raise ValueError("POSTGRES_OPEN_DOMAIN_PREDICATE_PROPOSAL_STORE_REQUIRES_P_ID")
    if identity_reducer is not None:
        identity_record_store = getattr(identity_reducer, "record_store", None)
        if not isinstance(identity_record_store, PostgresPSIdentityRecordStore):
            raise ValueError("POSTGRES_OPEN_DOMAIN_P_ID_POSTGRES_STORE_REQUIRED")
        projector = getattr(identity_reducer, "projector", None)
        source_resolver = getattr(projector, "resolver", None)
        identity_contract_store = getattr(source_resolver, "contract_store", None)
        if not isinstance(identity_contract_store, PostgresPSIdentityTargetContractStore):
            raise ValueError("POSTGRES_OPEN_DOMAIN_P_ID_CONTRACT_POSTGRES_STORE_REQUIRED")
        resolver_proposal_store = getattr(source_resolver, "proposal_batch_store", None)
        if predicate_proposal_batch_store is not None and resolver_proposal_store is not predicate_proposal_batch_store:
            raise ValueError("POSTGRES_OPEN_DOMAIN_PREDICATE_PROPOSAL_STORE_WIRING_MISMATCH")
        predicate_proposal_batch_store = resolver_proposal_store
        if predicate_proposal_batch_store is not None and not isinstance(
            predicate_proposal_batch_store, PostgresPSPredicateProposalBatchStore,
        ):
            raise ValueError("POSTGRES_OPEN_DOMAIN_PREDICATE_PROPOSAL_POSTGRES_STORE_REQUIRED")
        if (
            not identity_record_store.verify_schema()
            or not identity_contract_store.verify_schema()
            or (
                predicate_proposal_batch_store is not None
                and (
                    not predicate_proposal_batch_store.verify_schema()
                    or not predicate_proposal_batch_store.verify_integrity()
                )
            )
        ):
            raise ValueError("POSTGRES_OPEN_DOMAIN_P_ID_SCHEMA_NOT_READY")
        stores_to_bind = [identity_record_store, identity_contract_store]
        if predicate_proposal_batch_store is not None:
            stores_to_bind.append(predicate_proposal_batch_store)
        for store in stores_to_bind:
            store_context = getattr(store, "tenant_context", None)
            context_matches = (
                store_context is tenant_context
                or (
                    getattr(store_context, "__self__", None)
                        is getattr(tenant_context, "__self__", object())
                    and getattr(store_context, "__func__", None)
                        is getattr(tenant_context, "__func__", None)
                )
            )
            if not context_matches:
                try:
                    context_matches = (
                        callable(store_context)
                        and store_context() == tenant_context()
                    )
                except Exception:
                    context_matches = False
            if (
                getattr(store, "connection_factory", None) is not connection_factory
                or not context_matches
            ):
                raise ValueError("POSTGRES_OPEN_DOMAIN_P_ID_STORE_CONTEXT_MISMATCH")
    ecological_coordinator = None
    if ecological_relation_admission_coordinator_factory is not None:
        if identity_reducer is None or identity_record_store is None or identity_contract_store is None:
            raise ValueError("POSTGRES_OPEN_DOMAIN_COORDINATOR_P_ID_STORES_REQUIRED")
        dependencies = PostgresOpenDomainCoordinatorDependencies(
            tenant_context=tenant_context,
            evidence_store=evidence_store,
            candidate_store=candidate_store,
            local_scope_store=local_scope_store,
            run_store=run_store,
            proof_certificate_store=proof_certificate_store,
            proof_revalidation_store=proof_revalidation_store,
            proof_target_contract_store=proof_target_contract_store,
            ecological_relation_artifact_store=ecological_relation_artifact_store,
            proof_replay_bundle_store=proof_replay_bundle_store,
            identity_record_store=identity_record_store,
            identity_contract_store=identity_contract_store,
            identity_reducer=identity_reducer,
            proof_revalidation_runtime=proof_revalidation_runtime,
            predicate_proposal_batch_store=predicate_proposal_batch_store,
        )
        ecological_coordinator = ecological_relation_admission_coordinator_factory(
            dependencies,
        )
        replay_service = getattr(ecological_coordinator, "replay_service", None)
        admission_gate = getattr(ecological_coordinator, "admission_gate", None)
        identity_resolver = getattr(
            getattr(identity_reducer, "projector", None), "resolver", None,
        )
        if (
            not callable(getattr(ecological_coordinator, "evaluate", None))
            or getattr(ecological_coordinator, "local_scope_store", None) is not local_scope_store
            or getattr(ecological_coordinator, "revalidation_store", None) is not proof_revalidation_store
            or getattr(ecological_coordinator, "certificate_store", None) is not proof_certificate_store
            or getattr(ecological_coordinator, "target_contract_store", None) is not proof_target_contract_store
            or getattr(ecological_coordinator, "artifact_store", None) is not ecological_relation_artifact_store
            or getattr(ecological_coordinator, "proof_replay_bundle_store", None) is not proof_replay_bundle_store
            or getattr(replay_service, "worker", None) is not proof_revalidation_runtime.worker
            or getattr(replay_service, "revalidation_store", None) is not proof_revalidation_store
            or getattr(replay_service, "local_scope_store", None) is not local_scope_store
            or getattr(admission_gate, "local_scope_store", None) is not local_scope_store
            or getattr(admission_gate, "revalidation_store", None) is not proof_revalidation_store
            or getattr(admission_gate, "certificate_store", None) is not proof_certificate_store
            or getattr(admission_gate, "target_contract_store", None) is not proof_target_contract_store
            or getattr(admission_gate, "artifact_store", None) is not ecological_relation_artifact_store
            or getattr(admission_gate, "evidence_store", None) is not evidence_store
            or getattr(admission_gate, "rule_store", None) is not proof_revalidation_runtime.rule_store
            or getattr(admission_gate, "receipt_verifier", None) is not proof_revalidation_runtime.receipt_verifier
            or getattr(admission_gate, "identity_record_store", None) is not identity_record_store
            or getattr(admission_gate, "identity_receipt_verifier", None)
                is not getattr(identity_reducer, "receipt_verifier", None)
            or getattr(admission_gate, "identity_contract_store", None) is not identity_contract_store
            or getattr(admission_gate, "identity_contract_verifier", None)
                is not getattr(identity_resolver, "contract_verifier", None)
            or getattr(admission_gate, "target_contract_verifier", None)
                is not proof_revalidation_runtime.semantic_checker.target_contract_verifier
        ):
            raise ValueError("OPEN_DOMAIN_RUNTIME_ECOLOGICAL_COORDINATOR_WIRING_INVALID")
    pipeline = OpenDomainPipeline(
        generator=generator, evidence_provider=evidence_provider,
        formal_checker=formal_checker, evidence_store=evidence_store,
        candidate_store=candidate_store, local_scope_store=local_scope_store,
        run_store=run_store, require_durable_journal=True,
        identity_reducer=identity_reducer,
        ecological_relation_admission_coordinator=ecological_coordinator,
        proof_certificate_store=proof_certificate_store,
        proof_revalidation_store=proof_revalidation_store,
        require_p_id_compositional_certificate=identity_reducer is not None,
        require_durable_revalidation=True,
    )
    return PostgresOpenDomainRuntime(
        pipeline=pipeline,
        evidence_store=evidence_store,
        candidate_store=candidate_store,
        local_scope_store=local_scope_store,
        run_store=run_store,
        proof_certificate_store=proof_certificate_store,
        proof_revalidation_store=proof_revalidation_store,
        identity_record_store=identity_record_store,
        identity_contract_store=identity_contract_store,
        ecological_relation_admission_coordinator=ecological_coordinator,
        proof_replay_bundle_store=proof_replay_bundle_store,
        proof_target_contract_store=proof_target_contract_store,
        ecological_relation_artifact_store=ecological_relation_artifact_store,
        proof_revalidation_runtime=proof_revalidation_runtime,
        predicate_proposal_batch_store=predicate_proposal_batch_store,
    )
