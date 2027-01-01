"""Orchestrate ecological proof replay and final admission without bypasses.

The coordinator resolves the exact relation artifact and historical proof set,
runs the durable independent replay service, and then delegates the final
admission decision to the independent gate. It never manufactures SATISFIED.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .ecological_relation_admission import (
    EcologicalRelationAdmissionDecision,
)
from .locality import LocalProofRecord, ScopeExpansionDelta
from .proof_certificate_v2 import ProofCertificateV2
from .proof_replay_bundle import ProofReplayInputBundle


class EcologicalRelationAdmissionCoordinator:
    """Compose durable proof replay with the independent ecological admission gate.

    The replay plan's creation timestamp is pinned to the durable OpenDomain run
    creation time. Re-entry after a crash therefore reuses the same plan/task IDs;
    the worker's lease and receipt store provide task-level recovery.
    """

    def __init__(
        self, replay_service: Any, admission_gate: Any, *,
        proof_replay_bundle_store: Any | None = None,
    ):
        if not callable(getattr(replay_service, "replay", None)):
            raise ValueError("ECOLOGICAL_COORDINATOR_REPLAY_SERVICE_REQUIRED")
        if (
            not callable(getattr(admission_gate, "evaluate", None))
            or not callable(getattr(admission_gate, "preflight", None))
        ):
            raise ValueError("ECOLOGICAL_COORDINATOR_ADMISSION_GATE_REQUIRED")
        replay_store = getattr(replay_service, "revalidation_store", None)
        replay_scope_store = getattr(replay_service, "local_scope_store", None)
        if (
            replay_store is None
            or replay_store is not getattr(admission_gate, "revalidation_store", None)
            or replay_scope_store is None
            or replay_scope_store is not getattr(admission_gate, "local_scope_store", None)
        ):
            raise ValueError("ECOLOGICAL_COORDINATOR_STORE_WIRING_MISMATCH")
        for owner, attr, method in (
            (admission_gate, "target_contract_store", "get"),
            (admission_gate, "artifact_store", "get_by_digest"),
            (admission_gate, "certificate_store", "get"),
        ):
            value = getattr(owner, attr, None)
            if value is None or (method is not None and not callable(getattr(value, method, None))):
                raise ValueError("ECOLOGICAL_COORDINATOR_DEPENDENCY_MISSING:" + attr)
        if (
            not callable(getattr(replay_scope_store, "get_proof", None))
            or not callable(getattr(replay_store, "get_proof", None))
        ):
            raise ValueError("ECOLOGICAL_COORDINATOR_PROOF_LOOKUP_REQUIRED")
        self.replay_service = replay_service
        self.admission_gate = admission_gate
        self.revalidation_store = replay_store
        self.local_scope_store = replay_scope_store
        self.target_contract_store = admission_gate.target_contract_store
        self.artifact_store = admission_gate.artifact_store
        self.certificate_store = admission_gate.certificate_store
        if proof_replay_bundle_store is not None and any(
            not callable(getattr(proof_replay_bundle_store, method, None))
            for method in ("get_by_digest", "verify_integrity", "tenant_context")
        ):
            raise ValueError("ECOLOGICAL_COORDINATOR_V6_BUNDLE_STORE_INVALID")
        self.proof_replay_bundle_store = proof_replay_bundle_store
        self.last_failure_detail = ""

    @staticmethod
    def _proof_from_store(store: Any, proof_ref: str) -> LocalProofRecord:
        record = store.get_proof(proof_ref)
        proof = getattr(record, "proof", record)
        if (
            not isinstance(proof, LocalProofRecord)
            or proof.validate()
            or proof.proof_ref != proof_ref
        ):
            raise ValueError("ECOLOGICAL_COORDINATOR_HISTORICAL_PROOF_MISSING")
        return proof

    @staticmethod
    def _issue_code(exc: Exception) -> str:
        raw = str(exc).split("|", 1)[0]
        if raw and all(ch.isupper() or ch.isdigit() or ch == "_" for ch in raw):
            return raw
        return "ECOLOGICAL_COORDINATOR_UNCLASSIFIED_FAILURE"

    def _inconclusive(
        self, scope_snapshot: Any, issue: str, *,
        relation_ref: str = "", artifact_digest: str = "", plan_id: str = "",
    ) -> EcologicalRelationAdmissionDecision:
        try:
            scope_digest = getattr(scope_snapshot, "scope_digest", "")
        except Exception:
            scope_digest = ""
        return EcologicalRelationAdmissionDecision(
            "INCONCLUSIVE",
            relation_ref,
            scope_digest if isinstance(scope_digest, str) else "",
            artifact_digest,
            plan_id,
            (),
            (issue,),
        )

    def _local_proof_source_closure(
        self, direct_refs: tuple[str, ...], *, tenant_ref: str,
    ) -> tuple[str, ...]:
        """Resolve every transitive local proof consumed by source certificates."""
        pending = list(direct_refs)
        seen: set[str] = set()
        while pending:
            proof_ref = pending.pop()
            if proof_ref in seen:
                continue
            try:
                proof = self._proof_from_store(self.local_scope_store, proof_ref)
            except ValueError:
                proof = self._proof_from_store(self.revalidation_store, proof_ref)
            if proof.scope.tenant_ref != tenant_ref:
                raise ValueError("ECOLOGICAL_COORDINATOR_SOURCE_PROOF_TENANT_MISMATCH")
            certificate = self.certificate_store.get(proof.certificate_digest)
            if (
                not isinstance(certificate, ProofCertificateV2)
                or certificate.validate()
                or certificate.proof_ref != proof.proof_ref
                or certificate.scope_digest != proof.scope.scope_digest
                or certificate.certificate_digest != proof.certificate_digest
            ):
                raise ValueError("ECOLOGICAL_COORDINATOR_SOURCE_CERTIFICATE_INVALID")
            child_local_refs = []
            for node in certificate.nodes:
                output = node.output_structure
                if not isinstance(output, dict) or not str(output.get("effect", "")).startswith(
                    "ECOLOGICAL_PROOF_REFERENCE:"
                ):
                    continue
                assignment = output.get("assignment")
                if not isinstance(assignment, dict):
                    raise ValueError("ECOLOGICAL_COORDINATOR_SOURCE_REFERENCE_ASSIGNMENT_INVALID")
                source_kind = assignment.get("source_kind")
                child_ref = assignment.get("proof_ref")
                if source_kind == "LOCAL_PROOF_CERTIFICATE":
                    if not isinstance(child_ref, str) or not child_ref.startswith("proof:"):
                        raise ValueError("ECOLOGICAL_COORDINATOR_SOURCE_REFERENCE_PROOF_REF_INVALID")
                    child_local_refs.append(child_ref)
            children = tuple(sorted(set(child_local_refs)))
            if children != proof.dependency_refs:
                raise ValueError("ECOLOGICAL_COORDINATOR_SOURCE_DEPENDENCY_COVERAGE_MISMATCH")
            seen.add(proof_ref)
            pending.extend(children)
        return tuple(sorted(seen))

    def evaluate(
        self,
        scope_snapshot: Any,
        *,
        now: datetime | None = None,
        plan_created_at: datetime | None = None,
        evidence_snapshot_digest: str | None = None,
        rule_snapshot_digest: str | None = None,
    ) -> EcologicalRelationAdmissionDecision:
        now = now or datetime.now(timezone.utc)
        self.last_failure_detail = ""
        if not isinstance(now, datetime) or now.tzinfo is None:
            return self._inconclusive(scope_snapshot, "ECOLOGICAL_COORDINATOR_NOW_INVALID")
        plan_created_at = now if plan_created_at is None else plan_created_at
        if not isinstance(plan_created_at, datetime) or plan_created_at.tzinfo is None:
            return self._inconclusive(scope_snapshot, "ECOLOGICAL_COORDINATOR_PLAN_TIME_INVALID")

        relation_ref = ""
        artifact_digest = ""
        plan_id = ""
        try:
            if (
                not callable(getattr(scope_snapshot, "validate", None))
                or scope_snapshot.validate()
                or not callable(getattr(scope_snapshot, "to_local_scope", None))
            ):
                raise ValueError("ECOLOGICAL_COORDINATOR_SCOPE_INVALID")
            constraints = tuple(
                item for item in scope_snapshot.relation_constraints
                if all(hasattr(item, name) for name in (
                    "relation_ref", "proof_target_contract_ref",
                ))
            )
            if len(constraints) != 1 or len(scope_snapshot.relation_constraints) != 1:
                raise ValueError("ECOLOGICAL_COORDINATOR_REQUIRES_ONE_ECOLOGICAL_CONSTRAINT")
            constraint = constraints[0]
            relation_ref = constraint.relation_ref
            if constraint.proof_target_contract_ref != scope_snapshot.target_contract_ref:
                raise ValueError("ECOLOGICAL_COORDINATOR_TARGET_CONTRACT_REF_MISMATCH")

            preflight = self.admission_gate.preflight(
                scope_snapshot, now=now,
                evidence_snapshot_digest=evidence_snapshot_digest,
                rule_snapshot_digest=rule_snapshot_digest,
            )
            preflight_decision = getattr(preflight, "decision", None)
            if not getattr(preflight, "passed", False):
                issues = tuple(getattr(preflight_decision, "issues", ()))
                return self._inconclusive(
                    scope_snapshot,
                    issues[0] if issues else "ECOLOGICAL_COORDINATOR_PREFLIGHT_FAILED",
                    relation_ref=getattr(preflight_decision, "relation_ref", relation_ref),
                    artifact_digest=getattr(preflight_decision, "artifact_digest", ""),
                )
            if (
                preflight_decision is None
                or preflight_decision.relation_ref != relation_ref
                or preflight_decision.scope_digest != scope_snapshot.scope_digest
                or not preflight_decision.artifact_digest
            ):
                raise ValueError("ECOLOGICAL_COORDINATOR_PREFLIGHT_BINDING_INVALID")
            artifact_digest = preflight_decision.artifact_digest

            contract = self.target_contract_store.get(scope_snapshot.target_contract_ref)
            if (
                contract is None
                or not isinstance(getattr(contract, "ecological_relation_artifact_digest", None), str)
                or not contract.ecological_relation_artifact_digest
            ):
                raise ValueError("ECOLOGICAL_COORDINATOR_TARGET_CONTRACT_INVALID")
            artifact_digest = contract.ecological_relation_artifact_digest
            artifact = self.artifact_store.get_by_digest(artifact_digest)
            artifact_validate = getattr(artifact, "validate", None)
            if (
                artifact is None
                or not callable(artifact_validate)
                or artifact_validate()
                or artifact.content_digest != artifact_digest
                or artifact.tenant_ref != scope_snapshot.tenant_ref
                or artifact.scope_id != scope_snapshot.scope_id
                or artifact.relation_ref != relation_ref
            ):
                raise ValueError("ECOLOGICAL_COORDINATOR_ARTIFACT_INVALID")

            local_refs = tuple(sorted(
                binding.proof_ref for binding in artifact.proof_reference_bindings
                if binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
            ))
            identity_bindings = getattr(artifact, "participant_identity_bindings", ())
            if not isinstance(identity_bindings, tuple):
                raise ValueError("ECOLOGICAL_COORDINATOR_P_ID_BINDINGS_INVALID")
            identity_refs = {
                item.proof_ref for item in identity_bindings
                if isinstance(getattr(item, "proof_ref", None), str)
            }
            direct_p_id_refs = {
                binding.proof_ref for binding in artifact.proof_reference_bindings
                if binding.source_kind == "P_ID_RECEIPT"
            }
            # Schema/8 freezes required_proof_refs as local-proof-only; the
            # participant P_ID receipt refs live exclusively in the typed identity
            # bindings. Earlier schema versions included those identity refs in the
            # legacy required_proof_refs closure, so retain their historical projection.
            required_refs = set(artifact.required_proof_refs)
            if getattr(artifact, "schema_version", "") == "lcse-ecological-relation-proof/8":
                required_local_refs = tuple(sorted(required_refs))
            else:
                required_local_refs = tuple(sorted(required_refs - identity_refs))
            if (
                local_refs != required_local_refs
                or len(local_refs) != len(set(local_refs))
                or direct_p_id_refs != identity_refs
                or direct_p_id_refs.intersection(set(required_local_refs))
            ):
                raise ValueError("ECOLOGICAL_COORDINATOR_LOCAL_PROOF_COVERAGE_MISMATCH")

            certificate = self.certificate_store.get(artifact.certificate_digest)
            certificate_validate = getattr(certificate, "validate", None)
            if (
                certificate is None
                or not callable(certificate_validate)
                or certificate_validate()
                or certificate.certificate_digest != artifact.certificate_digest
            ):
                raise ValueError("ECOLOGICAL_COORDINATOR_ROOT_CERTIFICATE_INVALID")
            root_ref = certificate.proof_ref
            relation_kind = getattr(constraint, "relation_kind", "")
            relation_kind_value = getattr(relation_kind, "value", relation_kind)
            requires_v6_bundle = relation_kind_value in {
                "ENVIRONMENT_DERIVATION", "ENVIRONMENT_EVOLUTION",
            }
            if requires_v6_bundle and self.proof_replay_bundle_store is None:
                raise ValueError("ECOLOGICAL_COORDINATOR_V6_BUNDLE_STORE_REQUIRED")
            transitive_local_refs = (
                self._local_proof_source_closure(
                    local_refs, tenant_ref=scope_snapshot.tenant_ref,
                )
                if requires_v6_bundle else local_refs
            )
            required_refs = tuple(sorted({root_ref, *transitive_local_refs}))
            if len(required_refs) != 1 + len(transitive_local_refs):
                raise ValueError("ECOLOGICAL_COORDINATOR_ROOT_PROOF_REF_COLLISION")

            historical_items = []
            for proof_ref in required_refs:
                try:
                    proof = self._proof_from_store(self.local_scope_store, proof_ref)
                except ValueError:
                    proof = self._proof_from_store(self.revalidation_store, proof_ref)
                historical_items.append(proof)
            historical = tuple(historical_items)
            historical_by_ref = {proof.proof_ref: proof for proof in historical}
            task_dependencies = {
                root_ref: local_refs,
            }
            for proof_ref in transitive_local_refs:
                proof = historical_by_ref[proof_ref]
                task_dependencies[proof_ref] = tuple(sorted(
                    set(proof.dependency_refs).intersection(transitive_local_refs)
                ))
            new_scope = scope_snapshot.to_local_scope()
            delta = ScopeExpansionDelta(new_scope)
            replay_kwargs = {
                "required_proof_refs": required_refs,
                "now": now,
                "plan_created_at": plan_created_at,
            }
            if requires_v6_bundle:
                replay_kwargs["task_dependencies"] = task_dependencies
            replay_result = self.replay_service.replay(
                delta, historical, **replay_kwargs,
            )
            replay_status = getattr(
                getattr(replay_result, "status", None), "value",
                getattr(replay_result, "status", ""),
            )
            replay_issues = tuple(getattr(replay_result, "issues", ()))
            plan_id = getattr(replay_result, "plan_id", "")
            proof_replay_bundle = None
            if requires_v6_bundle:
                bundle_store = self.proof_replay_bundle_store
                if (
                    bundle_store is None
                    or bundle_store.tenant_context() != scope_snapshot.tenant_ref
                    or bundle_store.verify_integrity() is not True
                ):
                    raise ValueError("ECOLOGICAL_COORDINATOR_V6_BUNDLE_STORE_REQUIRED")
                replay_plan = self.revalidation_store.get_plan(plan_id)
                if replay_plan is None or replay_plan.validate():
                    raise ValueError("ECOLOGICAL_COORDINATOR_REPLAY_PLAN_READBACK_INVALID")
                root_tasks = tuple(
                    task for task in replay_plan.tasks if task.proof_ref == root_ref
                )
                if len(root_tasks) != 1:
                    raise ValueError("ECOLOGICAL_COORDINATOR_ROOT_TASK_NOT_UNIQUE")
                root_task = root_tasks[0]
                task_record = self.revalidation_store.get_task_record(root_task.task_id)
                replay_status = getattr(
                    getattr(replay_result, "status", None), "value",
                    getattr(replay_result, "status", ""),
                )
                if task_record is None:
                    raise ValueError(
                        replay_issues[0] if replay_issues
                        else "ECOLOGICAL_COORDINATOR_ROOT_TASK_READBACK_MISSING"
                    )
                task_status = getattr(
                    getattr(task_record, "status", None), "value",
                    getattr(task_record, "status", ""),
                )
                if task_status not in {"PASS", "INCONCLUSIVE"}:
                    raise ValueError(
                        replay_issues[0] if replay_issues
                        else (
                            "ECOLOGICAL_COORDINATOR_ROOT_TASK_FAILED"
                            if task_status == "FAIL"
                            else "ECOLOGICAL_COORDINATOR_ROOT_TASK_NOT_TERMINAL"
                        )
                    )
                if replay_status != task_status:
                    raise ValueError("ECOLOGICAL_COORDINATOR_ROOT_REPLAY_STATUS_MISMATCH")
                root_receipt_digest = getattr(task_record, "receipt_digest", "")
                if not isinstance(root_receipt_digest, str) or not root_receipt_digest:
                    raise ValueError("ECOLOGICAL_COORDINATOR_ROOT_TASK_RECEIPT_DIGEST_MISSING")
                replay_receipt = self.revalidation_store.get_receipt(
                    root_receipt_digest,
                )
                if (
                    replay_receipt is None
                    or replay_receipt.validate()
                    or replay_receipt.task_id != root_task.task_id
                    or replay_receipt.proof_ref != root_ref
                    or replay_receipt.status.value != task_status
                    or not replay_receipt.input_bundle_digest
                ):
                    raise ValueError("ECOLOGICAL_COORDINATOR_ROOT_V6_RECEIPT_INVALID")
                proof_replay_bundle = bundle_store.get_by_digest(
                    replay_receipt.input_bundle_digest,
                )
                if (
                    not isinstance(proof_replay_bundle, ProofReplayInputBundle)
                    or proof_replay_bundle.validate()
                    or proof_replay_bundle.bundle_digest != replay_receipt.input_bundle_digest
                    or proof_replay_bundle.plan != replay_plan
                    or proof_replay_bundle.task != root_task
                    or proof_replay_bundle.proof.proof_ref != root_ref
                    or proof_replay_bundle.certificate.certificate_digest != certificate.certificate_digest
                    or proof_replay_bundle.new_scope_snapshot is None
                    or proof_replay_bundle.new_scope_snapshot.scope_digest != scope_snapshot.scope_digest
                ):
                    raise ValueError("ECOLOGICAL_COORDINATOR_V6_BUNDLE_READBACK_MISMATCH")
            gate_kwargs = {
                "now": now,
                "evidence_snapshot_digest": evidence_snapshot_digest,
                "rule_snapshot_digest": rule_snapshot_digest,
            }
            if proof_replay_bundle is not None:
                gate_kwargs["proof_replay_bundle"] = proof_replay_bundle
            decision = self.admission_gate.evaluate(
                scope_snapshot, replay_result, **gate_kwargs,
            )
            if (
                not isinstance(decision, EcologicalRelationAdmissionDecision)
                or decision.relation_ref != relation_ref
                or decision.scope_digest != scope_snapshot.scope_digest
                or decision.artifact_digest != artifact_digest
                or decision.replay_plan_id != plan_id
            ):
                raise ValueError("ECOLOGICAL_COORDINATOR_GATE_DECISION_BINDING_MISMATCH")
            return decision
        except Exception as exc:
            import traceback
            frames = traceback.extract_tb(exc.__traceback__)[-8:]
            frame_detail = ">".join(
                item.filename.rsplit("/", 1)[-1] + ":" + item.name
                + ":" + str(item.lineno) for item in frames
            )
            self.last_failure_detail = (
                type(exc).__name__ + ":" + str(exc)[:768] + ":" + frame_detail
            )[:1024]
            return self._inconclusive(
                scope_snapshot, self._issue_code(exc),
                relation_ref=relation_ref,
                artifact_digest=artifact_digest,
                plan_id=plan_id,
            )
