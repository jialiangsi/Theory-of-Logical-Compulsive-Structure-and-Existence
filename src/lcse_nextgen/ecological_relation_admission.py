"""Fail-closed admission gate for proof-backed ecological relations.

An ecological relation artifact and a successful replay result are inputs, not
an admission decision. This gate independently checks their exact bindings.
"""

from __future__ import annotations

import traceback

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from types import SimpleNamespace

from .ecological_relation_replay import EcologicalRelationProofArtifact
from .locality import LocalProofRecord
from .open_domain_scope import OpenDomainScopeSnapshot
from .proof_certificate_v2 import ProofCertificateV2
from .proof_revalidation import ProofRevalidationStatus
from .proof_replay_bundle import ProofReplayInputBundle
from .proof_target_contract import ProofTargetContract
from .ps_identity import PSIdentityRecord
from .ps_identity_sources import PSIdentityTargetContractV1
from .relation_semantics import (
    EcologicalRelationConstraint, EcologicalRelationKind,
    EcologicalEnvironmentEvolutionTransitionFrameV3,
    ecological_relation_availability,
)
from .ecological_relation_semantics import (
    EcologicalRelationSemanticStatus, verify_ecological_relation_semantics,
)
from .eag_ps import digest


@dataclass(frozen=True)
class EcologicalRelationAdmissionPreflight:
    passed: bool
    decision: "EcologicalRelationAdmissionDecision"


@dataclass(frozen=True)
class EcologicalRelationAdmissionDecision:
    status: str
    relation_ref: str
    scope_digest: str
    artifact_digest: str
    replay_plan_id: str
    verified_proof_refs: tuple[str, ...]
    issues: tuple[str, ...]
    semantic_proof_digest: str = ""

    @property
    def satisfied(self) -> bool:
        return self.status == "SATISFIED" and not self.issues


class EcologicalRelationAdmissionGate:
    """Verify the full relation proof closure against tenant-scoped durable stores."""

    def __init__(
        self, *, target_contract_store: Any, target_contract_verifier: Any,
        artifact_store: Any, certificate_store: Any, revalidation_store: Any,
        receipt_verifier: Any, local_scope_store: Any, evidence_store: Any,
        rule_store: Any, identity_record_store: Any, identity_receipt_verifier: Any,
        identity_contract_store: Any, identity_contract_verifier: Any,
        proof_reference_trust_profile: Any = None,
        allow_unformalized_candidate: bool = False,
        max_dependency_depth: int = 32, max_dependency_count: int = 256,
    ):
        required = (
            (target_contract_store, "get"), (target_contract_store, "verify_integrity"),
            (target_contract_verifier, "verify"),
            (artifact_store, "get_by_digest"), (artifact_store, "verify_integrity"),
            (certificate_store, "get"), (certificate_store, "verify_integrity"),
            (revalidation_store, "get_plan"), (revalidation_store, "get_task_record"),
            (revalidation_store, "get_receipt"), (revalidation_store, "get_proof"),
            (revalidation_store, "verify_integrity"), (receipt_verifier, "verify"),
            (local_scope_store, "get_scope"), (local_scope_store, "get_proof"),
            (local_scope_store, "verify_integrity"), (evidence_store, "snapshot"),
            (evidence_store, "verify_integrity"), (rule_store, "snapshot"),
            (rule_store, "verify_integrity"),
            (identity_record_store, "get"), (identity_record_store, "verify_integrity"),
            (identity_receipt_verifier, "verify"),
            (identity_contract_store, "get"), (identity_contract_store, "verify_integrity"),
            (identity_contract_verifier, "verify"),
        )
        for value, method in required:
            if not callable(getattr(value, method, None)):
                raise ValueError("ECOLOGICAL_ADMISSION_DEPENDENCY_MISSING:" + method)
        if type(max_dependency_depth) is not int or not 1 <= max_dependency_depth <= 128:
            raise ValueError("ECOLOGICAL_ADMISSION_MAX_DEPTH_INVALID")
        if type(max_dependency_count) is not int or not 1 <= max_dependency_count <= 4096:
            raise ValueError("ECOLOGICAL_ADMISSION_MAX_COUNT_INVALID")
        self.target_contract_store = target_contract_store
        self.target_contract_verifier = target_contract_verifier
        self.artifact_store = artifact_store
        self.certificate_store = certificate_store
        self.revalidation_store = revalidation_store
        self.receipt_verifier = receipt_verifier
        self.local_scope_store = local_scope_store
        self.evidence_store = evidence_store
        self.rule_store = rule_store
        self.identity_record_store = identity_record_store
        self.identity_receipt_verifier = identity_receipt_verifier
        self.identity_contract_store = identity_contract_store
        self.identity_contract_verifier = identity_contract_verifier
        if type(allow_unformalized_candidate) is not bool:
            raise ValueError("ECOLOGICAL_ADMISSION_CANDIDATE_MODE_INVALID")
        self.proof_reference_trust_profile = proof_reference_trust_profile
        self.allow_unformalized_candidate = allow_unformalized_candidate
        self.last_failure_detail = ""
        self.max_dependency_depth = max_dependency_depth
        self.max_dependency_count = max_dependency_count

    @staticmethod
    def _revalidated_certificate_matches_historical_proof(
        historical_proof: LocalProofRecord,
        revalidated_proof: LocalProofRecord,
        certificate: Any,
    ) -> bool:
        """Bind a new-scope proof record to the unchanged historical certificate.

        V6 revalidation certifies that the historical certificate remains valid
        in the new scope; it does not rewrite the immutable certificate's
        original proof_ref or scope_digest. The signed PASS receipt binds that
        historical certificate to the new scope.
        """
        return (
            isinstance(historical_proof, LocalProofRecord)
            and isinstance(revalidated_proof, LocalProofRecord)
            and isinstance(certificate, ProofCertificateV2)
            and not certificate.validate()
            and revalidated_proof.proof_ref.startswith("proof:revalidated:")
            and revalidated_proof.proof_ref != historical_proof.proof_ref
            and revalidated_proof.certificate_digest == historical_proof.certificate_digest
            and certificate.certificate_digest == historical_proof.certificate_digest
            and certificate.proof_ref == historical_proof.proof_ref
            and certificate.scope_digest == historical_proof.scope.scope_digest
        )

    @staticmethod
    def _tenant(store: Any) -> str:
        resolver = getattr(store, "tenant_context", None)
        if not callable(resolver):
            raise ValueError("ECOLOGICAL_ADMISSION_TENANT_CONTEXT_REQUIRED")
        tenant = resolver()
        if not isinstance(tenant, str) or not tenant:
            raise ValueError("ECOLOGICAL_ADMISSION_TENANT_CONTEXT_INVALID")
        return tenant

    def _proof_closure(self, root: LocalProofRecord, tenant: str) -> tuple[LocalProofRecord, ...]:
        resolved: dict[str, LocalProofRecord] = {}
        active: set[str] = set()

        def visit(proof: LocalProofRecord, depth: int) -> None:
            if depth > self.max_dependency_depth:
                raise ValueError("ECOLOGICAL_ADMISSION_DEPENDENCY_DEPTH_EXCEEDED")
            if proof.proof_ref in active:
                raise ValueError("ECOLOGICAL_ADMISSION_DEPENDENCY_CYCLE")
            if proof.proof_ref in resolved:
                if resolved[proof.proof_ref] != proof:
                    raise ValueError("ECOLOGICAL_ADMISSION_PROOF_REF_IMMUTABLE_CONFLICT")
                return
            if len(resolved) >= self.max_dependency_count:
                raise ValueError("ECOLOGICAL_ADMISSION_DEPENDENCY_COUNT_EXCEEDED")
            if proof.validate() or proof.scope.tenant_ref != tenant:
                raise ValueError("ECOLOGICAL_ADMISSION_HISTORICAL_PROOF_INVALID")
            resolved[proof.proof_ref] = proof
            active.add(proof.proof_ref)
            for dependency_ref in proof.dependency_refs:
                dependency = self.revalidation_store.get_proof(dependency_ref)
                if not isinstance(dependency, LocalProofRecord):
                    raise ValueError("ECOLOGICAL_ADMISSION_DEPENDENCY_PROOF_MISSING")
                if dependency.scope.scope_digest != root.scope.scope_digest:
                    raise ValueError("ECOLOGICAL_ADMISSION_DEPENDENCY_OLD_SCOPE_MISMATCH")
                visit(dependency, depth + 1)
            active.remove(proof.proof_ref)

        visit(root, 0)
        return tuple(resolved[key] for key in sorted(resolved))


    def _verify_participant_identity_bindings(
        self, artifact: EcologicalRelationProofArtifact,
        scope_snapshot: OpenDomainScopeSnapshot, tenant: str, now: datetime,
        proof_reference_attestations: tuple[Any, ...] = (),
    ) -> tuple[tuple[str, ...], dict[str, tuple[PSIdentityTargetContractV1, PSIdentityRecord]]]:
        participants = tuple(
            item.participant_ref for item in artifact.participant_identity_bindings
        )
        expected_participants = tuple(sorted(
            item.participant_ref for item in artifact.participant_identity_bindings
        ))
        if (not scope_snapshot.identity_lock_required
            or not set(scope_snapshot.identity_target_refs).issuperset(set(expected_participants))
            or expected_participants != artifact.participant_refs
            or participants != artifact.participant_refs):
            raise ValueError("ECOLOGICAL_ADMISSION_P_ID_PARTICIPANT_COVERAGE_MISMATCH")

        # R02 temporal identity split: A is proven only at Γ0 using its
        # nested baseline receipt; each B_i is independently proven at Γ1.
        # Do not silently reinterpret A's baseline identity as a Γ1 update.
        r02 = (
            getattr(artifact, "schema_version", "") == "lcse-ecological-relation-proof/9"
            and getattr(artifact, "relation_kind", None) is EcologicalRelationKind.ENVIRONMENT_EVOLUTION
        )
        source_ref = ""
        baseline_attestation = None
        baseline_scope = None
        if r02:
            binding = artifact.relation_semantic_binding
            frame = getattr(binding, "environment_evolution_frame", None)
            if (
                not isinstance(frame, EcologicalEnvironmentEvolutionTransitionFrameV3)
                or frame.validate(artifact.participant_refs)
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_R02_TRANSITION_FRAME_INVALID")
            source_ref = frame.source_ref
            breakage_bindings = tuple(
                item for item in artifact.obligation_bindings
                if item.obligation_kind == "SOURCE_CORE_BREAKAGE"
            )
            alienation_bindings = tuple(
                item for item in artifact.obligation_bindings
                if item.obligation_kind == "SOURCE_CATEGORICAL_ALIENATION"
            )
            if (
                len(breakage_bindings) != 1
                or len(breakage_bindings[0].required_proof_refs) != 1
                or len(alienation_bindings) != 1
                or len(alienation_bindings[0].required_proof_refs) != 1
                or breakage_bindings[0].required_proof_refs[0]
                    != frame.source_transition_result.source_core_breakage_proof_ref
                or alienation_bindings[0].required_proof_refs[0]
                    != frame.source_transition_result.source_category_alienation_proof_ref
                or breakage_bindings[0].required_proof_refs[0]
                    == alienation_bindings[0].required_proof_refs[0]
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_R02_SOURCE_TRANSITION_PROOF_BINDING_INVALID")
            source_core_proof_ref = breakage_bindings[0].required_proof_refs[0]
            baseline_candidates = tuple(
                item for item in proof_reference_attestations
                if getattr(item, "relation_ref", None) == artifact.relation_ref
                and getattr(item, "parent_proof_ref", "") == source_core_proof_ref
                and getattr(getattr(item, "binding", None), "source_kind", None) == "P_ID_RECEIPT"
                and getattr(item.binding, "participant_ref", None) == source_ref
                and getattr(item.binding, "semantic_role", None) == "PARTICIPANT_P_ID_IDENTITY"
                and getattr(item.binding, "subject_ref", None) == source_ref
                and getattr(item, "source_scope_snapshot", None) is not None
                and getattr(item, "source_evidence_snapshot", None) is not None
            )
            if len(baseline_candidates) != 1:
                raise ValueError("ECOLOGICAL_ADMISSION_R02_GAMMA0_BASELINE_ATTESTATION_MISSING_OR_AMBIGUOUS")
            baseline_attestation = baseline_candidates[0]
            if tuple(baseline_attestation.validate()):
                raise ValueError("ECOLOGICAL_ADMISSION_R02_GAMMA0_BASELINE_ATTESTATION_INVALID")
            baseline_scope = baseline_attestation.source_scope_snapshot
            baseline_evidence = baseline_attestation.source_evidence_snapshot
            boundary = frame.environment_parameter_boundary
            if (
                baseline_scope.validate()
                or baseline_evidence.validate()
                or baseline_scope.tenant_ref != tenant
                or baseline_scope.scope_id != scope_snapshot.scope_id
                or baseline_scope.relation_basis_digest != boundary.baseline_scope_basis_digest
                or baseline_scope.object_domain.snapshot_digest != boundary.baseline_object_domain_digest
                or baseline_evidence.snapshot_digest != boundary.baseline_evidence_snapshot_digest
                or dict(baseline_scope.parameter_digests).get("rule_snapshot")
                    != boundary.baseline_rule_snapshot_digest
                or baseline_attestation.identity_record.projection_digest
                    != frame.source_identity_before_digest
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_R02_GAMMA0_BASELINE_ANCHOR_MISMATCH")

        verified: list[str] = []
        identity_evidence: dict[str, tuple[PSIdentityTargetContractV1, PSIdentityRecord]] = {}
        for binding in artifact.participant_identity_bindings:
            is_baseline_source = r02 and binding.participant_ref == source_ref
            validation_scope = baseline_scope if is_baseline_source else scope_snapshot
            identity_scope = validation_scope.to_identity_local_scope(binding.participant_ref)
            if binding.identity_scope_digest != identity_scope.scope_digest:
                raise ValueError(
                    "ECOLOGICAL_ADMISSION_R02_GAMMA0_P_ID_SCOPE_MISMATCH"
                    if is_baseline_source else "ECOLOGICAL_ADMISSION_P_ID_SCOPE_BINDING_MISMATCH"
                )
            record = self.identity_record_store.get(binding.receipt_ref)
            if not isinstance(record, PSIdentityRecord) or record.validate():
                raise ValueError("ECOLOGICAL_ADMISSION_P_ID_RECORD_INVALID")
            if is_baseline_source:
                attested_record = baseline_attestation.identity_record
                attested_contract = baseline_attestation.identity_contract
                if (
                    not isinstance(attested_record, PSIdentityRecord)
                    or attested_record.validate()
                    or not isinstance(attested_contract, PSIdentityTargetContractV1)
                    or attested_contract.validate()
                    or record.tenant_ref != attested_record.tenant_ref
                    or record.receipt.receipt_ref != attested_record.receipt.receipt_ref
                    or record.receipt.signature != attested_record.receipt.signature
                    or record.projection_digest != attested_record.projection_digest
                    or digest(record.certificate_payload) != digest(attested_record.certificate_payload)
                    or attested_record.projection_digest
                        != artifact.relation_semantic_binding.environment_evolution_frame.source_identity_before_digest
                    or binding.proof_ref != baseline_attestation.binding.proof_ref
                    or binding.receipt_ref != attested_record.receipt.receipt_ref
                    or binding.identity_scope_digest != baseline_attestation.binding.source_scope_digest
                ):
                    raise ValueError("ECOLOGICAL_ADMISSION_R02_GAMMA0_P_ID_READBACK_MISMATCH")
            receipt = record.receipt
            identity_contract = self.identity_contract_store.get(
                tenant, validation_scope.scope_id, binding.participant_ref,
                binding.identity_scope_digest,
                contract_ref=binding.identity_contract_ref,
                now=now,
            )
            if (
                not isinstance(identity_contract, PSIdentityTargetContractV1)
                or identity_contract.validate()
                or identity_contract.contract_ref != binding.identity_contract_ref
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_P_ID_CONTRACT_INVALID")
            if is_baseline_source and (
                identity_contract.contract_ref != baseline_attestation.identity_contract.contract_ref
                or identity_contract.signature != baseline_attestation.identity_contract.signature
                or identity_contract.scope_digest != baseline_attestation.identity_contract.scope_digest
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_R02_GAMMA0_CONTRACT_READBACK_MISMATCH")
            parameter_digests = dict(validation_scope.parameter_digests)
            expected_contract = {
                "tenant_ref": tenant,
                "scope_id": validation_scope.scope_id,
                "scope_digest": identity_scope.scope_digest,
                "target_structure_ref": binding.participant_ref,
                "object_domain_digest": validation_scope.object_domain.snapshot_digest,
                "semantic_version": validation_scope.semantic_domain.semantic_version,
                "precision_ref": validation_scope.semantic_domain.precision_ref,
                "logic_layer_ref": validation_scope.logic_layer_ref,
                "limiting_standard_ref": validation_scope.limiting_standard_ref,
                "application_range_ref": validation_scope.application_range_ref,
                "time_window_ref": validation_scope.time_window_ref,
                "rank_ref": validation_scope.rank_ref,
                "source_evidence_snapshot_digest": receipt.source_evidence_snapshot_digest,
                "scope_evidence_snapshot_digest": validation_scope.evidence_domain.snapshot_digest,
                "rule_snapshot_ref": validation_scope.rule_snapshot_ref,
                "rule_version": validation_scope.rule_version,
                "rule_snapshot_digest": parameter_digests.get("rule_snapshot"),
                "candidate_language_ref": receipt.candidate_language_ref,
                "candidate_language_version": receipt.candidate_language_version,
            }
            object_refs = {
                item.object_ref for item in validation_scope.object_domain.entries
            }
            if (
                not set(identity_contract.target_extension).issubset(object_refs)
                or binding.participant_ref not in identity_contract.target_extension
                or identity_contract.candidate_language_complete
                    != (receipt.candidate_language_complete == "true")
                or identity_contract.source_evidence_snapshot_digest
                    != receipt.source_evidence_snapshot_digest
                or identity_contract.scope_evidence_snapshot_digest
                    != receipt.scope_evidence_snapshot_digest
                or not self.identity_contract_verifier.verify(
                    identity_contract, expected_contract, now=now,
                )
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_P_ID_CONTRACT_BINDING_INVALID")
            expected = {
                "tenant_ref": tenant,
                "scope_id": validation_scope.scope_id,
                "scope_digest": identity_scope.scope_digest,
                "anchor_ref": identity_scope.anchor_ref,
                "semantic_version": validation_scope.semantic_domain.semantic_version,
                "logic_layer_ref": validation_scope.logic_layer_ref,
                "precision_ref": validation_scope.semantic_domain.precision_ref,
                "limiting_standard_ref": validation_scope.limiting_standard_ref,
                "application_range_ref": validation_scope.application_range_ref,
                "time_window_ref": validation_scope.time_window_ref,
                "rank_ref": validation_scope.rank_ref,
                "scope_evidence_snapshot_digest": validation_scope.evidence_domain.snapshot_digest,
                "rule_snapshot_ref": validation_scope.rule_snapshot_ref,
                "rule_version": validation_scope.rule_version,
                "rule_snapshot_digest": dict(validation_scope.parameter_digests).get("rule_snapshot"),
                "target_structure_ref": binding.participant_ref,
                "identity_contract_ref": binding.identity_contract_ref,
                "certificate_digest": binding.certificate_digest,
                "checker_version": binding.checker_version,
                "candidate_language_digest": binding.candidate_language_digest,
                "candidate_language_complete": "true",
            }
            receipt_digest = binding.receipt_ref.removeprefix("p-id-receipt-sha256:")
            if (
                record.tenant_ref != tenant
                or receipt.receipt_ref != binding.receipt_ref
                or "proof:p-id:" + receipt_digest != binding.proof_ref
                or receipt.identity_contract_ref != binding.identity_contract_ref
                or receipt.certificate_digest != binding.certificate_digest
                or receipt.checker_version != binding.checker_version
                or receipt.candidate_language_digest != binding.candidate_language_digest
                or receipt.candidate_language_complete != "true"
                or receipt.scope_digest != identity_scope.scope_digest
                or receipt.target_structure_ref != binding.participant_ref
                or not self.identity_receipt_verifier.verify(receipt, expected, now=now)
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_P_ID_RECEIPT_BINDING_INVALID")
            verified.append(binding.proof_ref)
            identity_evidence[binding.participant_ref] = (identity_contract, record)
        return tuple(sorted(verified)), identity_evidence

    def preflight(
        self, scope_snapshot: OpenDomainScopeSnapshot, *, now: datetime | None = None,
        evidence_snapshot_digest: str | None = None,
        rule_snapshot_digest: str | None = None,
        proof_replay_bundle: ProofReplayInputBundle | None = None,
    ) -> EcologicalRelationAdmissionPreflight:
        """Validate static admission bindings, then defer semantic proof to V6.

        Preflight uses a deliberately nonexistent plan ID to traverse tenant,
        store-integrity, target-contract, artifact and participant-identity
        checks. It confirms the relation is formally registered, but it does
        not recompute semantic truth without the V6 source-closure bundle.
        Only the exact replay-plan sentinel issue represents successful
        preflight; final evaluate() must independently verify the full bundle.
        """
        sentinel_plan_id = "proof-revalidation-plan:" + ("0" * 64)
        decision = self._evaluate(
            scope_snapshot, SimpleNamespace(plan_id=sentinel_plan_id), now=now,
            evidence_snapshot_digest=evidence_snapshot_digest,
            rule_snapshot_digest=rule_snapshot_digest,
            proof_replay_bundle=proof_replay_bundle,
            preflight_only=True,
        )
        passed = (
            decision.status == "INCONCLUSIVE"
            and decision.issues == ("ECOLOGICAL_ADMISSION_REPLAY_PLAN_INVALID",)
            and bool(decision.relation_ref)
            and bool(decision.scope_digest)
            and len(decision.artifact_digest) == 64
            and all(ch in "0123456789abcdef" for ch in decision.artifact_digest)
        )
        return EcologicalRelationAdmissionPreflight(passed, decision)

    def evaluate(
        self, scope_snapshot: OpenDomainScopeSnapshot, replay_result: Any,
        *, now: datetime | None = None,
        evidence_snapshot_digest: str | None = None,
        rule_snapshot_digest: str | None = None,
        proof_replay_bundle: ProofReplayInputBundle | None = None,
    ) -> EcologicalRelationAdmissionDecision:
        return self._evaluate(
            scope_snapshot,
            replay_result,
            now=now,
            evidence_snapshot_digest=evidence_snapshot_digest,
            rule_snapshot_digest=rule_snapshot_digest,
            proof_replay_bundle=proof_replay_bundle,
            preflight_only=False,
        )

    def _evaluate(
        self, scope_snapshot: OpenDomainScopeSnapshot, replay_result: Any,
        *, now: datetime | None = None,
        evidence_snapshot_digest: str | None = None,
        rule_snapshot_digest: str | None = None,
        proof_replay_bundle: ProofReplayInputBundle | None = None,
        preflight_only: bool = False,
    ) -> EcologicalRelationAdmissionDecision:
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("ECOLOGICAL_ADMISSION_NOW_MUST_BE_AWARE")
        self.last_failure_detail = ""
        issues: list[str] = []
        relation_ref = ""
        scope_digest = ""
        artifact_digest = ""
        plan_id = getattr(replay_result, "plan_id", "")
        verified_refs: tuple[str, ...] = ()
        semantic_proof_digest = ""
        try:
            if not isinstance(scope_snapshot, OpenDomainScopeSnapshot) or scope_snapshot.validate():
                raise ValueError("ECOLOGICAL_ADMISSION_SCOPE_INVALID")
            scope_digest = scope_snapshot.scope_digest
            tenant = scope_snapshot.tenant_ref
            stores = (
                self.target_contract_store, self.artifact_store, self.certificate_store,
                self.revalidation_store, self.local_scope_store, self.evidence_store, self.rule_store,
                self.identity_record_store, self.identity_contract_store,
            )
            if any(self._tenant(store) != tenant for store in stores):
                raise ValueError("ECOLOGICAL_ADMISSION_TENANT_MISMATCH")
            for store in stores:
                if store.verify_integrity() is not True:
                    raise ValueError("ECOLOGICAL_ADMISSION_STORE_INTEGRITY_FAILED")
            if self.revalidation_store.verify_integrity(self.receipt_verifier) is not True:
                raise ValueError("ECOLOGICAL_ADMISSION_REVALIDATION_INTEGRITY_FAILED")
            constraints = tuple(
                item for item in scope_snapshot.relation_constraints
                if isinstance(item, EcologicalRelationConstraint)
            )
            if len(constraints) != 1 or len(scope_snapshot.relation_constraints) != 1:
                raise ValueError("ECOLOGICAL_ADMISSION_REQUIRES_ONE_ECOLOGICAL_CONSTRAINT")
            constraint = constraints[0]
            relation_ref = constraint.relation_ref
            graph_domain = SimpleNamespace(
                object_refs=frozenset(item.object_ref for item in scope_snapshot.object_domain.entries),
                relation_refs=frozenset(
                    item.semantic_ref for item in scope_snapshot.semantic_domain.bindings
                    if item.kind == "RELATION"
                ),
            )
            if constraint.validate(graph_domain):
                raise ValueError("ECOLOGICAL_ADMISSION_CONSTRAINT_INVALID")
            contract = self.target_contract_store.get(scope_snapshot.target_contract_ref)
            if not isinstance(contract, ProofTargetContract) or contract.validate():
                raise ValueError("ECOLOGICAL_ADMISSION_TARGET_CONTRACT_INVALID")
            if not self.target_contract_verifier.verify(contract, now=now):
                raise ValueError("ECOLOGICAL_ADMISSION_TARGET_CONTRACT_UNTRUSTED")
            if (
                contract.contract_ref != scope_snapshot.target_contract_ref
                or contract.tenant_ref != tenant or contract.scope_id != scope_snapshot.scope_id
                or contract.target_ref != scope_snapshot.target_ref
                or contract.semantic_version != scope_snapshot.semantic_domain.semantic_version
                or contract.relation_constraint_assignment_digest != constraint.proof_target_assignment_digest
                or contract.expected_effect != "ECOLOGICAL_RELATION:" + constraint.relation_kind.value + ":PROVEN"
                or contract.required_proof_refs != constraint.required_proof_refs
                or set(contract.required_assumption_refs).intersection(constraint.required_proof_refs)
                or not contract.ecological_relation_artifact_digest
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_TARGET_CONTRACT_BINDING_MISMATCH")
            artifact_digest = contract.ecological_relation_artifact_digest
            artifact = self.artifact_store.get_by_digest(artifact_digest)
            if (
                not isinstance(artifact, EcologicalRelationProofArtifact)
                or artifact.schema_version not in {
                    "lcse-ecological-relation-proof/3",
                    "lcse-ecological-relation-proof/4",
                    "lcse-ecological-relation-proof/5",
                    "lcse-ecological-relation-proof/6",
                    "lcse-ecological-relation-proof/7",
                    "lcse-ecological-relation-proof/8",
                    "lcse-ecological-relation-proof/9",
                }
                or artifact.content_digest != artifact_digest
                or artifact.validate()
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_ARTIFACT_INVALID")
            certificate = self.certificate_store.get(artifact.certificate_digest)
            if not isinstance(certificate, ProofCertificateV2) or certificate.validate():
                raise ValueError("ECOLOGICAL_ADMISSION_ROOT_CERTIFICATE_INVALID")
            evidence_snapshot = self.evidence_store.snapshot()
            if (
                not getattr(evidence_snapshot, "snapshot_digest", "")
                or getattr(evidence_snapshot, "tenant_ref", None) != tenant
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_EVIDENCE_SNAPSHOT_INVALID")
            if evidence_snapshot_digest is not None:
                if (
                    not isinstance(evidence_snapshot_digest, str)
                    or len(evidence_snapshot_digest) != 64
                    or any(ch not in "0123456789abcdef" for ch in evidence_snapshot_digest)
                ):
                    raise ValueError("ECOLOGICAL_ADMISSION_FROZEN_EVIDENCE_DIGEST_INVALID")
                if evidence_snapshot.snapshot_digest != evidence_snapshot_digest:
                    raise ValueError("ECOLOGICAL_ADMISSION_FROZEN_EVIDENCE_DIGEST_MISMATCH")
            # R01 schema/8 artifact validation needs the actual immutable rule
            # records, not a digest-only placeholder: each typed R(S_n) element
            # is checked against its published rule version and digest.
            rule_snapshot = self.rule_store.snapshot()
            if (
                not getattr(rule_snapshot, "snapshot_digest", "")
                or getattr(rule_snapshot, "tenant_ref", None) != tenant
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_RULE_SNAPSHOT_INVALID")
            if rule_snapshot_digest is not None:
                if (
                    not isinstance(rule_snapshot_digest, str)
                    or len(rule_snapshot_digest) != 64
                    or any(ch not in "0123456789abcdef" for ch in rule_snapshot_digest)
                ):
                    raise ValueError("ECOLOGICAL_ADMISSION_FROZEN_RULE_DIGEST_INVALID")
                if rule_snapshot.snapshot_digest != rule_snapshot_digest:
                    raise ValueError("ECOLOGICAL_ADMISSION_FROZEN_RULE_DIGEST_MISMATCH")
            artifact_issues = artifact.validate_against(
                constraint=constraint, scope_snapshot=scope_snapshot,
                evidence_snapshot=evidence_snapshot, rule_snapshot=rule_snapshot,
                certificate=certificate, target_contract=contract,
            )
            if artifact_issues:
                self.last_failure_detail = (
                    "ARTIFACT_VALIDATION:" + ",".join(artifact_issues)
                )[:1024]
                raise ValueError("ECOLOGICAL_ADMISSION_ARTIFACT_BINDING_INVALID")
            verified_refs, participant_identity_evidence = self._verify_participant_identity_bindings(
                artifact, scope_snapshot, tenant, now,
                proof_reference_attestations=(
                    proof_replay_bundle.ecological_proof_reference_attestations
                    if isinstance(proof_replay_bundle, ProofReplayInputBundle) else ()
                ),
            )
            semantic_availability = ecological_relation_availability(constraint.relation_kind)
            semantic_attestations = ()
            semantic_verified_proofs = ()
            semantic_verified_p_id_receipts = ()
            if constraint.relation_kind.value in {"ENVIRONMENT_DERIVATION", "ENVIRONMENT_EVOLUTION"}:
                if not isinstance(proof_replay_bundle, ProofReplayInputBundle):
                    if not preflight_only:
                        if (
                            getattr(semantic_availability, "value", semantic_availability)
                            != "FORMALIZED"
                        ):
                            raise ValueError(
                                "ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_FORMALIZED"
                            )
                        # Preserve an independently established semantic rejection as the
                        # primary failure; an inconclusive result still requires V6 closure.
                        preliminary = verify_ecological_relation_semantics(
                            constraint=constraint,
                            scope_snapshot=scope_snapshot,
                            evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
                            participant_identity_evidence=participant_identity_evidence,
                            artifact=artifact,
                            relation_certificate=certificate,
                        )
                        if preliminary.status is EcologicalRelationSemanticStatus.REJECTED:
                            raise ValueError("ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_PROVEN")
                        raise ValueError("ECOLOGICAL_ADMISSION_V6_PROOF_REPLAY_BUNDLE_REQUIRED")
                else:
                    if proof_replay_bundle.validate():
                        raise ValueError("ECOLOGICAL_ADMISSION_V6_PROOF_REPLAY_BUNDLE_INVALID")
                    if (
                        proof_replay_bundle.new_scope_snapshot is None
                        or proof_replay_bundle.new_scope_snapshot.scope_digest != scope_snapshot.scope_digest
                        or proof_replay_bundle.certificate.certificate_digest != certificate.certificate_digest
                        or proof_replay_bundle.evidence_snapshot.snapshot_digest != evidence_snapshot.snapshot_digest
                        or proof_replay_bundle.rule_snapshot.snapshot_digest != rule_snapshot.snapshot_digest
                        or proof_replay_bundle.target_contract.contract_ref != contract.contract_ref
                        or not any(
                            item.content_digest == artifact.content_digest
                            for item in proof_replay_bundle.ecological_relation_artifacts
                        )
                    ):
                        raise ValueError("ECOLOGICAL_ADMISSION_V6_PROOF_REPLAY_BUNDLE_BINDING_MISMATCH")
                    trust_profile = self.proof_reference_trust_profile
                    if (
                        trust_profile is None
                        or not callable(getattr(
                            trust_profile, "verify_ecological_artifacts", None,
                        ))
                    ):
                        self.last_failure_detail = "SOURCE_CLOSURE_TRUST_PROFILE_MISSING_OR_INVALID"
                        raise ValueError("ECOLOGICAL_ADMISSION_V6_PROOF_SOURCE_CLOSURE_INVALID")
                    if trust_profile.verify_ecological_artifacts(proof_replay_bundle) is not True:
                        artifact_obligations = set(artifact.proof_obligation_kinds)
                        profile_map = getattr(trust_profile, "ecological_rule_profiles", {})
                        profile_rules = profile_map.get(
                            (constraint.relation_kind.value, artifact.schema_version),
                            profile_map.get(constraint.relation_kind.value, {}),
                        )
                        allowed_obligations = (
                            set(profile_rules) if isinstance(profile_rules, dict) else set()
                        )
                        missing_obligations = tuple(sorted(artifact_obligations - allowed_obligations))
                        extra_obligations = tuple(sorted(allowed_obligations - artifact_obligations))
                        profile_ref = getattr(trust_profile, "trust_profile_ref", "UNIDENTIFIED")
                        profile_reason = getattr(
                            trust_profile, "last_ecological_artifact_failure_reason", "",
                        )
                        self.last_failure_detail = (
                            "SOURCE_CLOSURE_PROFILE_REJECTED:"
                            + str(profile_ref)
                            + ":schema=" + str(artifact.schema_version)
                            + ":missing=" + ",".join(missing_obligations)
                            + ":extra=" + ",".join(extra_obligations)
                            + ":reason=" + str(profile_reason)
                        )[:1024]
                        raise ValueError("ECOLOGICAL_ADMISSION_V6_PROOF_SOURCE_CLOSURE_INVALID")
                    semantic_attestations = tuple(
                        item for item in proof_replay_bundle.ecological_proof_reference_attestations
                        if item.relation_ref == constraint.relation_ref
                    )
                    semantic_verified_proofs = tuple(artifact.required_proof_refs)
                    semantic_verified_p_id_receipts = tuple(sorted({
                        item.identity_record.receipt.receipt_ref
                        for item in semantic_attestations
                        if getattr(item, "identity_record", None) is not None
                        and getattr(item.identity_record, "receipt", None) is not None
                    }))
                    for item in semantic_attestations:
                        if (
                            getattr(getattr(item, "binding", None), "source_kind", None) == "P_ID_RECEIPT"
                            and getattr(item, "parent_proof_ref", "")
                        ):
                            record = getattr(item, "identity_record", None)
                            receipt_ref = getattr(getattr(record, "receipt", None), "receipt_ref", "")
                            stored_record = (
                                self.identity_record_store.get(receipt_ref) if receipt_ref else None
                            )
                            # The replay bundle is canonical-JSON hydrated. Tuple/list
                            # representation may therefore differ from the in-memory
                            # source record even when the durable content is identical.
                            # Compare the signed receipt and content-addressed payloads,
                            # not Python container equality.
                            if (
                                not isinstance(record, PSIdentityRecord)
                                or record.validate()
                                or not isinstance(stored_record, PSIdentityRecord)
                                or stored_record.validate()
                                or stored_record.tenant_ref != record.tenant_ref
                                or stored_record.receipt.receipt_ref != receipt_ref
                                or record.receipt.receipt_ref != receipt_ref
                                or stored_record.receipt.signature != record.receipt.signature
                                or stored_record.projection_digest != record.projection_digest
                                or stored_record.created_at != record.created_at
                                or digest(stored_record.certificate_payload)
                                    != digest(record.certificate_payload)
                            ):
                                self.last_failure_detail = (
                                    "BASELINE_P_ID_READBACK_MISMATCH:" + str(receipt_ref)
                                )[:1024]
                                raise ValueError("ECOLOGICAL_ADMISSION_BASELINE_P_ID_READBACK_MISMATCH")
            if (
                getattr(semantic_availability, "value", semantic_availability) != "FORMALIZED"
                and not (
                    self.allow_unformalized_candidate
                    and constraint.relation_kind is EcologicalRelationKind.ENVIRONMENT_EVOLUTION
                )
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_FORMALIZED")
            if preflight_only and proof_replay_bundle is None:
                # This is a readiness check, not a semantic verdict. Source
                # attestations and A10-3 witnesses are not available until the
                # replay service builds the immutable V6 bundle. Never let
                # this branch satisfy admission or authorize SIR.
                semantic_proof_digest = ""
            else:
                semantic_result = verify_ecological_relation_semantics(
                    constraint=constraint,
                    scope_snapshot=scope_snapshot,
                    evidence_snapshot_digest=evidence_snapshot.snapshot_digest,
                    participant_identity_evidence=participant_identity_evidence,
                    artifact=artifact,
                    proof_reference_attestations=semantic_attestations,
                    verified_proof_refs=semantic_verified_proofs,
                    verified_p_id_receipt_refs=semantic_verified_p_id_receipts,
                    relation_certificate=certificate,
                    counterfactual_frames=(
                        proof_replay_bundle.ecological_counterfactual_frames
                        if proof_replay_bundle is not None else ()
                    ),
                    allow_unformalized_candidate=self.allow_unformalized_candidate,
                )
                semantic_proof_digest = semantic_result.proof_digest
                if semantic_result.status is not EcologicalRelationSemanticStatus.PROVEN:
                    self.last_failure_detail = (
                        "RELATION_SEMANTICS:"
                        + str(getattr(semantic_result.status, "value", semantic_result.status))
                        + ":" + ",".join(getattr(semantic_result, "issues", ()))
                    )[:1024]
                    raise ValueError("ECOLOGICAL_ADMISSION_RELATION_SEMANTICS_NOT_PROVEN")
            root = self.revalidation_store.get_proof(certificate.proof_ref)
            if root is None and preflight_only:
                stored_root = self.local_scope_store.get_proof(certificate.proof_ref)
                root = getattr(stored_root, "proof", stored_root)
            if not isinstance(root, LocalProofRecord) or root.validate():
                raise ValueError("ECOLOGICAL_ADMISSION_ROOT_PROOF_MISSING")
            if (
                root.certificate_digest != certificate.certificate_digest
                or root.dependency_refs
                or root.proof_kind.value != "INSTANCE"
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_ROOT_PROOF_MUST_USE_INTERNAL_DAG")
            local_dependency_proofs: dict[str, LocalProofRecord] = {}
            for binding in artifact.proof_reference_bindings:
                if binding.source_kind != "LOCAL_PROOF_CERTIFICATE":
                    continue
                # Resolve the exact historical source proof by its full typed
                # binding. A replayed proof with the same ref may exist in the
                # expanded-scope store and must never shadow the source record.
                dependency = None
                dependency_candidates = []
                for source_store in (self.revalidation_store, self.local_scope_store):
                    stored_dependency = source_store.get_proof(binding.proof_ref)
                    candidate = getattr(stored_dependency, "proof", stored_dependency)
                    if candidate is None:
                        continue
                    if not isinstance(candidate, LocalProofRecord) or candidate.validate():
                        continue
                    # Source proof kinds are governed by LocalProofRecord
                    # validation and the independent V6 replay; parameterized
                    # and structural-identity leaves are valid typed inputs too.
                    candidate_match = (
                        candidate.proof_ref == binding.proof_ref
                        and candidate.scope.tenant_ref == tenant
                        and candidate.scope.scope_digest == binding.source_scope_digest
                        and candidate.certificate_digest == binding.source_certificate_digest
                        and candidate.scope.target_contract_ref == binding.source_contract_ref
                    )
                    dependency_candidates.append({
                        "proof_kind": candidate.proof_kind.value,
                        "scope_digest": candidate.scope.scope_digest,
                        "certificate_digest": candidate.certificate_digest,
                        "target_contract_ref": candidate.scope.target_contract_ref,
                        "matches": candidate_match,
                    })
                    if candidate_match:
                        dependency = candidate
                        break
                if dependency is None:
                    if not dependency_candidates:
                        raise ValueError("ECOLOGICAL_ADMISSION_DEPENDENCY_PROOF_MISSING")
                    self.last_failure_detail = (
                        "DEPENDENCY_PROOF_BINDING_CANDIDATES:"
                        + repr(dependency_candidates)
                    )[:1024]
                    raise ValueError("ECOLOGICAL_ADMISSION_DEPENDENCY_PROOF_BINDING_INVALID")
                local_dependency_proofs[binding.proof_ref] = dependency
            p_id_refs = {
                binding.proof_ref for binding in artifact.proof_reference_bindings
                if binding.source_kind == "P_ID_RECEIPT"
            }
            local_refs = set(local_dependency_proofs)
            required_local_refs = set(artifact.required_proof_refs) - p_id_refs
            if (
                p_id_refs != set(verified_refs)
                or local_refs != required_local_refs
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_PROOF_REFERENCE_COVERAGE_MISMATCH")
            if proof_replay_bundle is not None:
                for attestation in proof_replay_bundle.ecological_proof_reference_attestations:
                    if attestation.binding.source_kind != "LOCAL_PROOF_CERTIFICATE":
                        continue
                    source_proof = attestation.source_proof
                    if (
                        not isinstance(source_proof, LocalProofRecord)
                        or source_proof.validate()
                        or source_proof.proof_ref != attestation.binding.proof_ref
                        or source_proof.certificate_digest
                            != attestation.binding.source_certificate_digest
                        or source_proof.scope.scope_digest
                            != attestation.binding.source_scope_digest
                        or source_proof.scope.tenant_ref != scope_snapshot.tenant_ref
                        or source_proof.scope.scope_id != scope_snapshot.scope_id
                    ):
                        raise ValueError("ECOLOGICAL_ADMISSION_NESTED_SOURCE_PROOF_INVALID")
                    existing = local_dependency_proofs.get(source_proof.proof_ref)
                    if existing is not None and existing != source_proof:
                        raise ValueError("ECOLOGICAL_ADMISSION_NESTED_SOURCE_PROOF_CONFLICT")
                    local_dependency_proofs[source_proof.proof_ref] = source_proof
            closure = (root, *(
                local_dependency_proofs[key] for key in sorted(local_dependency_proofs)
            ))
            verified_refs = tuple(sorted(
                set(verified_refs).union(proof.proof_ref for proof in closure)
            ))
            plan = self.revalidation_store.get_plan(plan_id)
            if plan is None:
                self.last_failure_detail = "REPLAY_PLAN_MISSING:" + str(plan_id)
                raise ValueError("ECOLOGICAL_ADMISSION_REPLAY_PLAN_INVALID")
            plan_issues = plan.validate()
            if plan_issues:
                self.last_failure_detail = (
                    "REPLAY_PLAN_VALIDATION:" + repr(plan_issues)
                )[:1024]
                raise ValueError("ECOLOGICAL_ADMISSION_REPLAY_PLAN_INVALID")
            expected_new_scope_digest = scope_snapshot.to_local_scope().scope_digest
            if plan.new_scope.scope_digest != expected_new_scope_digest:
                self.last_failure_detail = (
                    "REPLAY_PLAN_SCOPE_MISMATCH:"
                    + plan.new_scope.scope_digest + ":" + expected_new_scope_digest
                )
                raise ValueError("ECOLOGICAL_ADMISSION_REPLAY_PLAN_INVALID")
            task_by_proof = {task.proof_ref: task for task in plan.tasks}
            if proof_replay_bundle is not None and (
                proof_replay_bundle.plan.plan_id != plan.plan_id
                or proof_replay_bundle.task.proof_ref != root.proof_ref
                or proof_replay_bundle.task.task_id != task_by_proof.get(root.proof_ref, SimpleNamespace(task_id="")).task_id
                or proof_replay_bundle.proof != root
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_V6_PROOF_REPLAY_TASK_BINDING_MISMATCH")
            required_replay_refs = {root.proof_ref, *local_refs}
            if not required_replay_refs.issubset(task_by_proof):
                raise ValueError("ECOLOGICAL_ADMISSION_REQUIRED_REPLAY_TASK_MISSING")
            task_statuses = dict(getattr(replay_result, "task_statuses", ()))
            if (
                getattr(replay_result, "status", None) is not ProofRevalidationStatus.PASS
                or getattr(replay_result, "issues", ())
                or not getattr(replay_result, "replay_passed", False)
                or any(task_statuses.get(task_id) != "PASS" for task_id in (task.task_id for task in plan.tasks))
            ):
                raise ValueError("ECOLOGICAL_ADMISSION_REPLAY_NOT_COMPLETE_PASS")
            committed_scope = self.local_scope_store.get_scope(scope_snapshot.scope_id)
            if committed_scope is None or committed_scope.scope.scope_digest != plan.new_scope.scope_digest:
                raise ValueError("ECOLOGICAL_ADMISSION_NEW_SCOPE_NOT_COMMITTED")
            for old_proof in closure:
                task = task_by_proof.get(old_proof.proof_ref)
                if task is None:
                    raise ValueError("ECOLOGICAL_ADMISSION_REQUIRED_REPLAY_TASK_MISSING")
                record = self.revalidation_store.get_task_record(task.task_id)
                if record is None or record.status != "PASS" or record.outcome is None:
                    raise ValueError("ECOLOGICAL_ADMISSION_TASK_NOT_PASS")
                receipt = self.revalidation_store.get_receipt(record.receipt_digest)
                if receipt is None or receipt.validate():
                    raise ValueError("ECOLOGICAL_ADMISSION_SIGNED_RECEIPT_MISSING")
                if (
                    receipt.task_id != task.task_id or receipt.proof_ref != old_proof.proof_ref
                    or receipt.new_scope_digest != plan.new_scope.scope_digest
                    or receipt.status is not ProofRevalidationStatus.PASS
                    or not receipt.input_bundle_digest
                    or (
                        proof_replay_bundle is not None
                        and old_proof.proof_ref == root.proof_ref
                        and receipt.input_bundle_digest != proof_replay_bundle.bundle_digest
                    )
                    or not self.receipt_verifier.verify(receipt, task, old_proof, plan.new_scope, now=now)
                ):
                    raise ValueError("ECOLOGICAL_ADMISSION_SIGNED_RECEIPT_BINDING_INVALID")
                outcome = record.outcome
                new_proof = getattr(outcome, "new_proof", None)
                if (
                    outcome.validate() or outcome.plan_id != plan.plan_id
                    or outcome.task_id != task.task_id
                    or not isinstance(new_proof, LocalProofRecord) or new_proof.validate()
                    or new_proof.scope.scope_digest != plan.new_scope.scope_digest
                    or new_proof.certificate_digest != receipt.certificate_digest
                    or new_proof.dependency_refs != receipt.dependency_refs
                    or new_proof.evidence_refs != receipt.evidence_refs
                    or new_proof.assumption_refs != receipt.assumption_refs
                    or new_proof.checker_version != receipt.checker_version
                ):
                    raise ValueError("ECOLOGICAL_ADMISSION_NEW_PROOF_BINDING_INVALID")
                stored = self.local_scope_store.get_proof(new_proof.proof_ref)
                if stored is None or getattr(stored, "proof", None) != new_proof:
                    raise ValueError("ECOLOGICAL_ADMISSION_NEW_PROOF_READBACK_MISMATCH")
                new_certificate = self.certificate_store.get(new_proof.certificate_digest)
                if not self._revalidated_certificate_matches_historical_proof(
                    old_proof, new_proof, new_certificate,
                ):
                    raise ValueError("ECOLOGICAL_ADMISSION_NEW_CERTIFICATE_INVALID")
            return EcologicalRelationAdmissionDecision(
                "SATISFIED", relation_ref, scope_digest, artifact_digest, plan_id,
                verified_refs, (), semantic_proof_digest,
            )
        except Exception as exc:
            if not self.last_failure_detail:
                frames = traceback.extract_tb(exc.__traceback__)[-8:]
                frame_detail = ">".join(
                    item.filename.rsplit("/", 1)[-1] + ":" + item.name
                    + ":" + str(item.lineno) for item in frames
                )
                self.last_failure_detail = (
                    type(exc).__name__ + ":" + str(exc)[:160] + ":" + frame_detail
                )[:1024]
            code = str(exc).split("|", 1)[0]
            if not code or not all(ch.isupper() or ch.isdigit() or ch == "_" for ch in code):
                code = "ECOLOGICAL_ADMISSION_UNCLASSIFIED_FAILURE"
            issues.append(code)
            return EcologicalRelationAdmissionDecision(
                "INCONCLUSIVE", relation_ref, scope_digest, artifact_digest, plan_id,
                verified_refs, tuple(sorted(set(issues))), semantic_proof_digest,
            )
