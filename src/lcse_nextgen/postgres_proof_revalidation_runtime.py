"""Explicit PostgreSQL wiring for the bounded independent proof-revalidation runtime.

No migrations are run implicitly. The caller supplies authenticated tenant context,
independent trust roots and KMS/HSM-capable signer/verifier adapters.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from .checker_executor import ProofRevalidationCheckerExecutor
from .finite_rule_certificate_checker import FiniteRuleCertificateChecker
from .finite_rule_compositional_checker import FiniteRuleCompositionalCertificateChecker
from .finite_rule_logic import FiniteDomainRuleLogicChecker
from .postgres_evidence_store import PostgresEvidenceStore
from .postgres_open_domain_run_store import PostgresOpenDomainRunStore
from .postgres_proof_certificate_store import PostgresProofCertificateStore
from .postgres_proof_revalidation_store import PostgresProofRevalidationStore
from .postgres_proof_replay_bundle_store import PostgresProofReplayInputBundleStore
from .postgres_proof_target_contract_store import PostgresProofTargetContractStore
from .postgres_ecological_relation_proof_artifact_store import PostgresEcologicalRelationProofArtifactStore
from .postgres_rule_expression_store import PostgresRuleExpressionStore
from .postgres_rule_store import PostgresRuleStore
from .proof_revalidation_worker import ProofRevalidationWorker
from .proof_replay_bundle import (
    MAX_PROOF_REPLAY_BUNDLE_BYTES, ProofReplayInputBundleBuilder,
)


@dataclass(frozen=True)
class PostgresProofRevalidationRuntime:
    evidence_store: PostgresEvidenceStore
    rule_store: PostgresRuleStore
    rule_expression_store: PostgresRuleExpressionStore
    certificate_store: PostgresProofCertificateStore
    target_contract_store: PostgresProofTargetContractStore
    open_domain_run_store: PostgresOpenDomainRunStore
    revalidation_store: PostgresProofRevalidationStore
    semantic_checker: Any
    executor: ProofRevalidationCheckerExecutor
    worker: ProofRevalidationWorker
    receipt_verifier: Any
    independent_checker: Any | None = None
    input_bundle_builder: ProofReplayInputBundleBuilder | None = None
    input_bundle_store: PostgresProofReplayInputBundleStore | None = None
    ecological_relation_artifact_store: Any | None = None

    def verify_schema(self) -> bool:
        stores = (
            self.evidence_store, self.rule_store, self.rule_expression_store,
            self.certificate_store, self.target_contract_store, self.open_domain_run_store,
            self.revalidation_store,
        ) + (() if self.input_bundle_store is None else (self.input_bundle_store,))
        return all(store.verify_schema() for store in stores) and (
            self.ecological_relation_artifact_store is None
            or not callable(getattr(self.ecological_relation_artifact_store, "verify_schema", None))
            or self.ecological_relation_artifact_store.verify_schema()
        )

    def verify_integrity(self) -> dict[str, bool]:
        return {
            "evidence": self.evidence_store.verify_integrity(),
            "rules": self.rule_store.verify_integrity(),
            "rule_expressions": self.rule_expression_store.verify_integrity(),
            "certificates": self.certificate_store.verify_integrity(),
            "target_contracts": self.target_contract_store.verify_integrity(),
            "ecological_relation_artifacts": (
                True if self.ecological_relation_artifact_store is None
                else self.ecological_relation_artifact_store.verify_integrity()
            ),
            "open_domain_runs": self.open_domain_run_store.verify_integrity(),
            "revalidation": self.revalidation_store.verify_integrity(self.receipt_verifier),
            "input_bundles": (
                True if self.input_bundle_store is None
                else self.input_bundle_store.verify_integrity()
            ),
        }


def create_postgres_proof_revalidation_runtime(
    connection_factory: Callable[[], Any],
    *,
    tenant_context: Callable[[], str],
    evidence_verifier: Any,
    evidence_revocation_verifier: Any,
    rule_authority_verifier: Any,
    target_contract_verifier: Any,
    receipt_signer: Any,
    receipt_verifier: Any,
    checker_ref: str,
    checker_version: str,
    worker_id: str,
    clock: Callable[[], datetime] | None = None,
    lease_seconds: int = 60,
    receipt_ttl_seconds: int = 300,
    max_assignments: int = 10000,
    checker_profile: str = "finite-rule/1",
    max_total_assignments: int = 100_000,
    independent_checker: Any | None = None,
    trust_profile_ref: str = "",
    ecological_relation_artifact_store: Any | None = None,
    ecological_relation_profile_verifier: Any | None = None,
    ecological_attestation_provider: Any | None = None,
) -> PostgresProofRevalidationRuntime:
    """Create a fully artifact-bound checker worker over migrated PostgreSQL tables."""
    if not callable(connection_factory) or not callable(tenant_context):
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_CONNECTION_INVALID")
    if ecological_relation_artifact_store is not None and (
        not callable(getattr(ecological_relation_artifact_store, "get_by_digest", None))
        or not callable(getattr(ecological_relation_artifact_store, "verify_integrity", None))
    ):
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_ECOLOGICAL_ARTIFACT_STORE_INVALID")
    if ecological_relation_profile_verifier is not None and not callable(
        getattr(ecological_relation_profile_verifier, "verify", None)
    ):
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_ECOLOGICAL_PROFILE_VERIFIER_INVALID")
    if ecological_attestation_provider is not None and not callable(
        getattr(ecological_attestation_provider, "resolve", None)
    ):
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_ECOLOGICAL_ATTESTATION_PROVIDER_INVALID")
    if ecological_attestation_provider is not None and independent_checker is None:
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_ATTESTATION_PROVIDER_REQUIRES_EXTERNAL_CHECKER")
    for value, name in (
        (evidence_verifier, "EVIDENCE_VERIFIER"),
        (evidence_revocation_verifier, "EVIDENCE_REVOCATION_VERIFIER"),
        (rule_authority_verifier, "RULE_AUTHORITY_VERIFIER"),
        (target_contract_verifier, "TARGET_CONTRACT_VERIFIER"),
        (receipt_signer, "RECEIPT_SIGNER"),
        (receipt_verifier, "RECEIPT_VERIFIER"),
    ):
        method = "sign" if name == "RECEIPT_SIGNER" else "verify"
        if not callable(getattr(value, method, None)):
            raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_" + name + "_REQUIRED")
    if not isinstance(checker_ref, str) or not checker_ref.strip():
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_CHECKER_REF_REQUIRED")
    signer_id = getattr(receipt_signer, "signer_id", None)
    verifier_id = getattr(receipt_verifier, "signer_id", None)
    if not isinstance(signer_id, str) or signer_id != verifier_id:
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_RECEIPT_SIGNER_ID_MISMATCH")
    for authority in (receipt_signer, receipt_verifier):
        pinned_checker_ref = getattr(authority, "checker_ref", None)
        if pinned_checker_ref != checker_ref:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_RECEIPT_CHECKER_REF_MISMATCH")
    if not isinstance(checker_version, str) or not checker_version.strip():
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_CHECKER_VERSION_REQUIRED")
    if not isinstance(worker_id, str) or not worker_id.strip():
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_WORKER_ID_REQUIRED")
    if type(lease_seconds) is not int or not 1 <= lease_seconds <= 86400:
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_LEASE_INVALID")
    if type(receipt_ttl_seconds) is not int or not 1 <= receipt_ttl_seconds <= 86400:
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_RECEIPT_TTL_INVALID")
    if type(max_assignments) is not int or not 1 <= max_assignments <= 10000:
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_ASSIGNMENT_BUDGET_INVALID")
    if not isinstance(checker_profile, str) or checker_profile not in {"finite-rule/1", "finite-rule/2"}:
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_CHECKER_PROFILE_UNSUPPORTED")
    if type(max_total_assignments) is not int or not 1 <= max_total_assignments <= 2_560_000:
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_TOTAL_ASSIGNMENT_BUDGET_INVALID")
    if independent_checker is not None:
        if checker_profile != "finite-rule/2":
            raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_EXTERNAL_CHECKER_REQUIRES_V2")
        if (
            not callable(getattr(independent_checker, "check_with_bundle", None))
            or not callable(getattr(independent_checker, "check_with_certificate", None))
            or getattr(independent_checker, "checker_ref", None) != checker_ref
            or getattr(independent_checker, "checker_version", None) != checker_version
        ):
            raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_EXTERNAL_CHECKER_INVALID")
        if (
            not isinstance(trust_profile_ref, str)
            or not trust_profile_ref.startswith("checker-trust-profile:")
        ):
            raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_TRUST_PROFILE_REQUIRED")
    elif trust_profile_ref:
        raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_TRUST_PROFILE_WITHOUT_EXTERNAL_CHECKER")

    evidence_store = PostgresEvidenceStore(
        connection_factory, tenant_context=tenant_context,
        verifier=evidence_verifier,
        revocation_verifier=evidence_revocation_verifier,
    )
    rule_store = PostgresRuleStore(
        connection_factory, tenant_context=tenant_context,
        authority_verifier=rule_authority_verifier,
    )
    rule_expression_store = PostgresRuleExpressionStore(
        connection_factory, tenant_context=tenant_context,
    )
    certificate_store = PostgresProofCertificateStore(
        connection_factory, tenant_context=tenant_context, verify_on_startup=True,
    )
    target_contract_store = PostgresProofTargetContractStore(
        connection_factory, tenant_context=tenant_context, verify_on_startup=True,
    )
    if ecological_relation_artifact_store is None:
        ecological_relation_artifact_store = PostgresEcologicalRelationProofArtifactStore(
            connection_factory, tenant_context=tenant_context, verify_on_startup=True,
        )
    open_domain_run_store = PostgresOpenDomainRunStore(
        connection_factory, tenant_context=tenant_context, verify_on_startup=False,
    )
    revalidation_store = PostgresProofRevalidationStore(
        connection_factory, tenant_context=tenant_context,
        require_worker_lease=True,
    )
    if checker_profile == "finite-rule/1":
        semantic_checker = FiniteRuleCertificateChecker(
            rule_store, evidence_store,
            FiniteDomainRuleLogicChecker(rule_expression_store, max_assignments=max_assignments),
            evidence_verifier=evidence_verifier,
            revocation_verifier=evidence_revocation_verifier,
            target_contract_store=target_contract_store,
            target_contract_verifier=target_contract_verifier,
            checker_ref=checker_ref,
            checker_version=checker_version,
            clock=clock,
        )
    else:
        semantic_checker = FiniteRuleCompositionalCertificateChecker(
            rule_store, rule_expression_store, evidence_store,
            evidence_verifier=evidence_verifier,
            revocation_verifier=evidence_revocation_verifier,
            target_contract_store=target_contract_store,
            target_contract_verifier=target_contract_verifier,
            checker_ref=checker_ref,
            checker_version=checker_version,
            clock=clock,
            max_total_assignments=max_total_assignments,
            scope_snapshot_provider=open_domain_run_store,
            trust_profile_ref=trust_profile_ref if independent_checker is not None else "",
            ecological_relation_profile_verifier=ecological_relation_profile_verifier,
        )
    bundle_builder = None
    input_bundle_store = None
    effective_checker = semantic_checker
    if independent_checker is not None:
        checker_input_limit = getattr(independent_checker, "max_input_bytes", 8 * 1024 * 1024)
        if type(checker_input_limit) is not int or checker_input_limit < 2048:
            raise ValueError("POSTGRES_PROOF_REVALIDATION_RUNTIME_CHECKER_INPUT_LIMIT_INVALID")
        input_bundle_store = PostgresProofReplayInputBundleStore(
            connection_factory, tenant_context=tenant_context, verify_on_startup=True,
            max_bundle_bytes=min(
                MAX_PROOF_REPLAY_BUNDLE_BYTES, checker_input_limit - 64 * 1024,
            ),
        )
        bundle_builder = ProofReplayInputBundleBuilder(
            evidence_store=evidence_store,
            rule_store=rule_store,
            rule_expression_provider=rule_expression_store,
            target_contract_store=target_contract_store,
            scope_snapshot_provider=open_domain_run_store,
            trust_profile_ref=trust_profile_ref,
            clock=clock,
            require_committed_scope_snapshots=True,
            ecological_relation_artifact_store=ecological_relation_artifact_store,
            ecological_attestation_provider=ecological_attestation_provider,
            bundle_store=input_bundle_store,
            max_bundle_bytes=min(
                MAX_PROOF_REPLAY_BUNDLE_BYTES, checker_input_limit - 64 * 1024,
            ),
        )
        effective_checker = independent_checker
    executor = ProofRevalidationCheckerExecutor(
        effective_checker, receipt_signer,
        checker_ref=checker_ref,
        checker_version=checker_version,
        receipt_ttl_seconds=receipt_ttl_seconds,
        clock=clock,
        certificate_store=certificate_store,
        require_certificate_artifact=True,
        input_bundle_provider=bundle_builder,
    )
    worker = ProofRevalidationWorker(
        revalidation_store, executor, receipt_verifier,
        worker_id=worker_id, lease_seconds=lease_seconds, clock=clock,
    )
    runtime = PostgresProofRevalidationRuntime(
        evidence_store, rule_store, rule_expression_store, certificate_store,
        target_contract_store, open_domain_run_store, revalidation_store,
        semantic_checker, executor, worker, receipt_verifier,
        independent_checker, bundle_builder, input_bundle_store,
        ecological_relation_artifact_store,
    )
    if not runtime.verify_schema():
        raise RuntimeError("POSTGRES_PROOF_REVALIDATION_RUNTIME_SCHEMA_NOT_READY")
    return runtime
