"""Compositional finite-rule/2 proof replay with per-node trust and target binding.

The checker is intentionally bounded. It replays only the declared finite-rule/2
language, verifies every predecessor before using it, authenticates each node's
evidence, and requires a separately signed root target contract. Unsupported or
resource-limited cases are INCONCLUSIVE.
"""
from __future__ import annotations

from dataclasses import asdict, is_dataclass, replace
from datetime import datetime, timezone
from enum import Enum
import json
from math import prod
from typing import Any, Callable, Mapping

from .checker_executor import CheckerDecision
from .eag_ps import digest
from .evidence import EvidenceGraph
from .finite_rule_v2 import (
    FiniteRuleExpressionV2, FiniteRuleExpressionV3,
    evaluate_finite_rule_v2, evaluate_finite_rule_v3,
    finite_rule_v2_body, finite_rule_v2_digest, finite_rule_v3_body, finite_rule_v3_digest,
)
from .locality import LocalProofRecord, ProofKind
from .model import CheckStatus
from .open_domain_scope import EvidenceDomainSnapshot
from .proof_certificate_v2 import (
    ProofCertificateV2, P_ID_IDENTITY_NODE_KIND,
    P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND, FINITE_RULE_NODE_KIND,
)
from .proof_revalidation import ProofRevalidationStatus
from .proof_target_contract import (
    ProofTargetContract, ProofTargetContractProvider, ProofTargetContractVerifier,
)
from .rules import RuleRecord, RuleStatus, rule_record_digest, rule_ref_for_record

def _counterfactual_frames_for_certificate(certificate, frames):
    """Return only frames whose denial nodes are in this certificate.

    A replay bundle may also carry source-local frames for nested, independently
    attested proof certificates. Those frames are validated by the bundle's
    source-closure and semantic layers, not by this certificate's node walker.
    """
    denial_keys = {
        (
            node.output_structure.get("assignment", {}).get("relation_ref", ""),
            node.output_structure.get("assignment", {}).get("denied_target_ref", ""),
            node.output_structure.get("assignment", {}).get("denied_constraint_ref", ""),
        )
        for node in certificate.nodes
        if node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
        and isinstance(node.output_structure, Mapping)
    }
    return tuple(
        frame for frame in frames
        if (
            frame.relation_ref,
            frame.denied_target_ref,
            getattr(frame, "denied_constraint_ref", ""),
        ) in denial_keys
    )



def _jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return {key: _jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("COMPOSITIONAL_CHECKER_MAPPING_KEY_INVALID")
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonable(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError("COMPOSITIONAL_CHECKER_VALUE_NOT_JSON")


def _utc_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("COMPOSITIONAL_CHECKER_TIMESTAMP_MUST_BE_AWARE")
    return parsed.astimezone(timezone.utc)


def _snapshot_payload(value: Any) -> Any:
    payload = _jsonable(value)
    if isinstance(payload, dict):
        payload.pop("created_at", None)
    return payload


class FiniteRuleCompositionalCertificateChecker:
    """Replay a typed v2 proof DAG over a frozen tenant evidence snapshot."""

    def __init__(
        self,
        rule_store: Any,
        rule_expression_provider: Any,
        evidence_store: Any,
        *,
        evidence_verifier: Any,
        target_contract_store: ProofTargetContractProvider,
        target_contract_verifier: ProofTargetContractVerifier,
        revocation_verifier: Any | None = None,
        checker_ref: str,
        checker_version: str,
        clock: Callable[[], datetime] | None = None,
        max_nodes: int = 256,
        max_total_assignments: int = 100_000,
        max_certificate_bytes: int = 16 * 1024 * 1024,
        max_evidence_bytes: int = 8 * 1024 * 1024,
        max_rule_expression_bytes: int = 1024 * 1024,
        scope_snapshot_provider: Any | None = None,
        trust_profile_ref: str = "",
        ecological_relation_profile_verifier: Any | None = None,
        p_id_identity_node_verifier: Any | None = None,
    ):
        if not callable(getattr(rule_store, "get_rule", None)):
            raise ValueError("COMPOSITIONAL_CHECKER_RULE_STORE_REQUIRED")
        if not callable(getattr(rule_expression_provider, "resolve", None)):
            raise ValueError("COMPOSITIONAL_CHECKER_EXPRESSION_PROVIDER_REQUIRED")
        if not callable(getattr(evidence_store, "snapshot", None)) or not callable(
            getattr(evidence_store, "verify_integrity", None)
        ):
            raise ValueError("COMPOSITIONAL_CHECKER_EVIDENCE_STORE_REQUIRED")
        if not callable(getattr(evidence_verifier, "verify", None)):
            raise ValueError("COMPOSITIONAL_CHECKER_EVIDENCE_VERIFIER_REQUIRED")
        if not callable(getattr(target_contract_store, "get", None)):
            raise ValueError("COMPOSITIONAL_CHECKER_TARGET_STORE_REQUIRED")
        if not callable(getattr(target_contract_verifier, "verify", None)):
            raise ValueError("COMPOSITIONAL_CHECKER_TARGET_VERIFIER_REQUIRED")
        if not isinstance(checker_ref, str) or not checker_ref.startswith("checker:"):
            raise ValueError("COMPOSITIONAL_CHECKER_REF_INVALID")
        if not isinstance(checker_version, str) or not checker_version.strip():
            raise ValueError("COMPOSITIONAL_CHECKER_VERSION_INVALID")
        for name, value, minimum, maximum in (
            ("NODES", max_nodes, 1, 256),
            ("ASSIGNMENTS", max_total_assignments, 1, 2_560_000),
            ("CERTIFICATE_BYTES", max_certificate_bytes, 1024, 16 * 1024 * 1024),
            ("EVIDENCE_BYTES", max_evidence_bytes, 1024, 8 * 1024 * 1024),
            ("RULE_EXPRESSION_BYTES", max_rule_expression_bytes, 1024, 1024 * 1024),
        ):
            if type(value) is not int or not minimum <= value <= maximum:
                raise ValueError("COMPOSITIONAL_CHECKER_" + name + "_BUDGET_INVALID")
        self.rule_store = rule_store
        self.rule_expression_provider = rule_expression_provider
        self.evidence_store = evidence_store
        self.evidence_verifier = evidence_verifier
        self.target_contract_store = target_contract_store
        self.target_contract_verifier = target_contract_verifier
        if revocation_verifier is not None and not callable(
            getattr(revocation_verifier, "verify", None)
        ):
            raise ValueError("COMPOSITIONAL_CHECKER_REVOCATION_VERIFIER_INVALID")
        self.revocation_verifier = revocation_verifier
        self.checker_ref = checker_ref
        self.checker_version = checker_version
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.max_nodes = max_nodes
        self.max_total_assignments = max_total_assignments
        self.max_certificate_bytes = max_certificate_bytes
        self.max_evidence_bytes = max_evidence_bytes
        self.max_rule_expression_bytes = max_rule_expression_bytes
        if scope_snapshot_provider is not None and not callable(
            getattr(scope_snapshot_provider, "get_scope_snapshot_by_ref", None)
        ):
            raise ValueError("COMPOSITIONAL_CHECKER_SCOPE_SNAPSHOT_PROVIDER_INVALID")
        self.scope_snapshot_provider = scope_snapshot_provider
        if trust_profile_ref and (
            not isinstance(trust_profile_ref, str)
            or not trust_profile_ref.startswith("checker-trust-profile:")
            or len(trust_profile_ref) > 512
        ):
            raise ValueError("COMPOSITIONAL_CHECKER_TRUST_PROFILE_REF_INVALID")
        if ecological_relation_profile_verifier is not None and not callable(
            getattr(ecological_relation_profile_verifier, "verify", None)
        ):
            raise ValueError("COMPOSITIONAL_CHECKER_ECOLOGICAL_PROFILE_VERIFIER_INVALID")
        self.trust_profile_ref = trust_profile_ref
        self.ecological_relation_profile_verifier = ecological_relation_profile_verifier
        if p_id_identity_node_verifier is not None and not any(
            callable(getattr(p_id_identity_node_verifier, method, None))
            for method in (
                "verify_node",
                "verify_counterfactual_denial_node",
            )
        ):
            raise ValueError("COMPOSITIONAL_CHECKER_P_ID_NODE_VERIFIER_INVALID")
        self.p_id_identity_node_verifier = p_id_identity_node_verifier

    def check_with_bundle(
        self, plan, task, proof, certificate, bundle, *,
        idempotency_key: str, heartbeat: Callable[[], object],
    ) -> CheckerDecision:
        """Verify the transported bundle against independent trust stores before replay."""
        from .proof_replay_bundle import ProofReplayInputBundle

        if (
            not isinstance(bundle, ProofReplayInputBundle)
            or bundle.validate()
            or bundle.plan != plan or bundle.task != task
            or bundle.proof != proof or bundle.certificate != certificate
            or idempotency_key != task.task_id
            or not self.trust_profile_ref
            or bundle.trust_profile_ref != self.trust_profile_ref
        ):
            raise ValueError("COMPOSITIONAL_CHECKER_BUNDLE_BINDING_INVALID")

        def inconclusive():
            return replace(
                self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE),
                input_bundle_digest=bundle.bundle_digest,
            )

        try:
            heartbeat()
            if not self.evidence_store.verify_integrity():
                return inconclusive()
            snapshot_for_claims = getattr(self.evidence_store, "snapshot_for_claims", None)
            if not callable(snapshot_for_claims):
                return inconclusive()
            trusted_evidence = snapshot_for_claims(
                plan.new_scope.claim_refs, plan.new_scope.scope_id,
            )
            trusted_rules = self.rule_store.snapshot()
            trusted_target = self.target_contract_store.get(plan.new_scope.target_contract_ref)
            if (
                _snapshot_payload(trusted_evidence) != _snapshot_payload(bundle.evidence_snapshot)
                or _snapshot_payload(trusted_rules) != _snapshot_payload(bundle.rule_snapshot)
                or _jsonable(trusted_target) != _jsonable(bundle.target_contract)
            ):
                return inconclusive()
            if self.scope_snapshot_provider is None:
                return inconclusive()
            for scope, supplied in (
                (proof.scope, bundle.old_scope_snapshot),
                (plan.new_scope, bundle.new_scope_snapshot),
            ):
                resolver = getattr(self.scope_snapshot_provider, "get_scope_snapshot_by_ref", None)
                if not callable(resolver) or not scope.open_domain_scope_snapshot_ref:
                    return inconclusive()
                trusted_scope = resolver(scope.open_domain_scope_snapshot_ref)
                if _jsonable(trusted_scope) != _jsonable(supplied):
                    return inconclusive()
            for frame in bundle.ecological_counterfactual_frames:
                resolver = getattr(self.scope_snapshot_provider, "get_scope_snapshot_by_ref", None)
                if not callable(resolver):
                    return inconclusive()
                trusted_frame_scope = resolver(frame.scope_snapshot_ref)
                trusted_frame_evidence = snapshot_for_claims(
                    frame.scope_snapshot.claim_refs,
                    frame.scope_snapshot.scope_id,
                )
                if (
                    trusted_frame_scope != frame.scope_snapshot
                    or _snapshot_payload(trusted_frame_evidence)
                        != _snapshot_payload(frame.evidence_snapshot)
                ):
                    return inconclusive()

            artifact_map = {}
            for artifact in bundle.rule_artifacts:
                if artifact.validate():
                    return inconclusive()
                key = (rule_ref_for_record(artifact.rule), artifact.rule.version)
                if key in artifact_map:
                    return inconclusive()
                artifact_map[key] = artifact
            certificates_to_bind = [certificate]
            certificates_to_bind.extend(
                item.source_certificate
                for item in bundle.ecological_proof_reference_attestations
                if item.source_certificate is not None
            )
            for source_certificate in certificates_to_bind:
                if source_certificate.validate():
                    return inconclusive()
                for node in source_certificate.nodes:
                    if node.node_kind in {
                        P_ID_IDENTITY_NODE_KIND, P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
                    }:
                        continue
                    artifact = artifact_map.get((node.rule_ref, node.rule_version))
                    if (
                        artifact is None
                        or rule_record_digest(artifact.rule) != node.rule_digest
                        or (
                            finite_rule_v3_digest(artifact.expression)
                            if isinstance(artifact.expression, FiniteRuleExpressionV3)
                            else finite_rule_v2_digest(artifact.expression)
                        ) != artifact.rule.formal_expression_hash
                    ):
                        return inconclusive()

            certificate_digest = getattr(certificate, "certificate_digest", None)
            if any(
                certificate_digest is None
                or artifact.certificate_digest == certificate_digest
                for artifact in bundle.ecological_relation_artifacts
            ):
                verifier = self.ecological_relation_profile_verifier
                if verifier is None:
                    return inconclusive()
                try:
                    profile_result = verifier.verify(bundle, now=self.clock())
                except Exception:
                    return inconclusive()
                if profile_result is not True:
                    return replace(
                        self._decision(proof, certificate, ProofRevalidationStatus.FAIL),
                        input_bundle_digest=bundle.bundle_digest,
                    )

            decision = self.check_with_certificate(
                plan, task, proof, certificate,
                idempotency_key=idempotency_key, heartbeat=heartbeat,
                ecological_counterfactual_frames=_counterfactual_frames_for_certificate(
                    certificate, bundle.ecological_counterfactual_frames,
                ),
            )
            return replace(decision, input_bundle_digest=bundle.bundle_digest)
        except Exception:
            return inconclusive()

    def _decision(
        self, proof: LocalProofRecord, certificate: ProofCertificateV2,
        status: ProofRevalidationStatus, instance_ref: str = "",
    ) -> CheckerDecision:
        return CheckerDecision(
            checker_ref=self.checker_ref,
            checker_version=self.checker_version,
            status=status,
            certificate_digest=certificate.certificate_digest,
            dependency_refs=tuple(sorted(proof.dependency_refs)),
            evidence_refs=tuple(sorted(proof.evidence_refs)),
            assumption_refs=tuple(sorted(proof.assumption_refs)),
            instance_ref=instance_ref,
        )

    @staticmethod
    def _scope_replay_compatible(
        old_scope, new_scope, *, relation_constraint_assignment_digest: str = "",
    ) -> bool:
        """Allow only unchanged or target-contract-bound relation constraint snapshots."""
        relation_unchanged = (
            old_scope.relation_constraints_digest == new_scope.relation_constraints_digest
        )
        relation_added_with_target_binding = (
            not old_scope.relation_constraints_digest
            and bool(new_scope.relation_constraints_digest)
            and new_scope.relation_constraints_digest == relation_constraint_assignment_digest
        )
        return (
            old_scope.target_ref == new_scope.target_ref
            and old_scope.anchor_ref == new_scope.anchor_ref
            and old_scope.universe_ref == new_scope.universe_ref
            and old_scope.semantic_version == new_scope.semantic_version
            and old_scope.claim_ref == new_scope.claim_ref
            and old_scope.object_domain_digest == new_scope.object_domain_digest
            and old_scope.semantic_domain_digest == new_scope.semantic_domain_digest
            and old_scope.parameter_snapshot_digest == new_scope.parameter_snapshot_digest
            and old_scope.precision_ref == new_scope.precision_ref
            and (relation_unchanged or relation_added_with_target_binding)
        )

    def _snapshot(self, scope):
        snapshot_for_claims = getattr(self.evidence_store, "snapshot_for_claims", None)
        if callable(snapshot_for_claims):
            return snapshot_for_claims(scope.claim_refs, scope.scope_id)
        if not self.evidence_store.verify_integrity():
            raise ValueError("COMPOSITIONAL_CHECKER_EVIDENCE_STORE_INTEGRITY_FAILED")
        return self.evidence_store.snapshot()

    def _has_committed_scope_snapshot(self, scope) -> bool:
        snapshot_ref = getattr(scope, "open_domain_scope_snapshot_ref", "")
        if not snapshot_ref:
            return True
        provider = self.scope_snapshot_provider
        resolver = getattr(provider, "get_scope_snapshot_by_ref", None)
        if not callable(resolver):
            return False
        try:
            committed = resolver(snapshot_ref)
            if committed is None:
                return False
            validate = getattr(committed, "validate", None)
            to_local_scope = getattr(committed, "to_local_scope", None)
            if not callable(validate) or not callable(to_local_scope):
                return False
            if validate():
                return False
            return to_local_scope() == scope
        except Exception:
            return False

    @staticmethod
    def _rule_is_active(rule: RuleRecord, now: datetime) -> bool:
        if getattr(rule.status, "value", rule.status) != RuleStatus.ACTIVE.value:
            return False
        try:
            effective = _utc_time(rule.effective_at)
            expires = _utc_time(rule.expires_at) if rule.expires_at else None
            return effective <= now and (expires is None or now < expires)
        except (TypeError, ValueError, AttributeError):
            return False

    def _load_rule_and_expression(self, node, scope, now):
        try:
            rule = self.rule_store.get_rule(node.rule_ref, node.rule_version, now=now)
            document = (
                self.rule_expression_provider.resolve(rule.formal_expression_ref)
                if isinstance(rule, RuleRecord) else None
            )
        except Exception:
            return None, None, ProofRevalidationStatus.INCONCLUSIVE
        if rule is None or not isinstance(document, (
            FiniteRuleExpressionV2, FiniteRuleExpressionV3,
        )):
            return None, None, ProofRevalidationStatus.INCONCLUSIVE
        try:
            expression_body = (
                finite_rule_v3_body(document)
                if isinstance(document, FiniteRuleExpressionV3)
                else finite_rule_v2_body(document)
            )
            expression_payload = json.dumps(
                _jsonable(expression_body), sort_keys=True,
                separators=(",", ":"), ensure_ascii=False, allow_nan=False,
            ).encode("utf-8")
            if len(expression_payload) > self.max_rule_expression_bytes:
                return None, None, ProofRevalidationStatus.INCONCLUSIVE
        except (TypeError, ValueError):
            return None, None, ProofRevalidationStatus.INCONCLUSIVE
        if (
            rule_ref_for_record(rule) != node.rule_ref
            or rule.version != node.rule_version
            or rule_record_digest(rule) != node.rule_digest
            or rule.formal_expression_hash != (
                finite_rule_v3_digest(document)
                if isinstance(document, FiniteRuleExpressionV3)
                else finite_rule_v2_digest(document)
            )
        ):
            self.last_failure_reason = "RULE_RECORD_OR_EXPRESSION_HASH_MISMATCH:" + node.rule_ref
            return None, None, ProofRevalidationStatus.FAIL
        if (
            not self._rule_is_active(rule, now)
            or rule.semantic_version != scope.semantic_version
            or not isinstance(rule.scope, Mapping)
            or not rule.scope
            or rule.scope.get("tenant") != scope.tenant_ref
        ):
            return None, None, ProofRevalidationStatus.INCONCLUSIVE
        context = {
            "tenant": scope.tenant_ref,
            "scope": scope.scope_id,
            "target": scope.target_ref,
            "anchor": scope.anchor_ref,
            "semantic_version": scope.semantic_version,
        }
        if any(context.get(key) != value for key, value in rule.scope.items()):
            return None, None, ProofRevalidationStatus.INCONCLUSIVE
        document_slot_refs = tuple(slot.slot_ref for slot in document.input_slots)
        if isinstance(document, FiniteRuleExpressionV3):
            selected_slot_refs = set(node.input_slot_refs)
            required_slot_refs = {
                slot.slot_ref for slot in document.input_slots if not slot.optional
            }
            slot_binding_invalid = (
                len(selected_slot_refs) != len(node.input_slot_refs)
                or not selected_slot_refs.issubset(set(document_slot_refs))
                or not required_slot_refs.issubset(selected_slot_refs)
                or tuple(
                    slot_ref for slot_ref in document_slot_refs
                    if slot_ref in selected_slot_refs
                ) != node.input_slot_refs
            )
        else:
            # V2 expressions have no optional-slot contract: preserve exact
            # input-slot coverage and order.
            slot_binding_invalid = document_slot_refs != node.input_slot_refs
        if slot_binding_invalid:
            self.last_failure_reason = (
                "FINITE_RULE_INPUT_SLOT_BINDING_MISMATCH:" + node.rule_ref
                + "|node=" + ",".join(node.input_slot_refs[:8])
                + "|rule=" + ",".join(document_slot_refs[:8])
            )
            return None, None, ProofRevalidationStatus.FAIL
        return rule, document, None

    def _verify_node_evidence(
        self, node, output, claim, records, entries, graph, scope, now, *,
        expected_subject_ref: str | None = None,
    ) -> ProofRevalidationStatus | None:
        if (
            claim.scope_id != scope.scope_id
            or claim.semantics_version != scope.semantic_version
            or claim.subject_ref != (
                expected_subject_ref
                if expected_subject_ref is not None else output["structure_ref"]
            )
        ):
            return ProofRevalidationStatus.FAIL
        if not node.evidence_refs:
            return ProofRevalidationStatus.INCONCLUSIVE
        for evidence_ref in node.evidence_refs:
            record = records.get(evidence_ref)
            entry = entries.get(evidence_ref)
            if record is None or entry is None:
                return ProofRevalidationStatus.INCONCLUSIVE
            if (
                record.claim_id != node.claim_ref
                or record.scope_id != scope.scope_id
                or entry.claim_ref != node.claim_ref
                or entry.scope_ref != scope.scope_id
            ):
                return ProofRevalidationStatus.FAIL
            if entry.status in {"REVOKED", "EXPIRED", "INVALID"}:
                return ProofRevalidationStatus.FAIL
            if entry.status != "ACTIVE" or not graph.verify_record(
                evidence_ref, scope.scope_id, now=now,
            ):
                return ProofRevalidationStatus.INCONCLUSIVE
            polarity = getattr(record.polarity, "value", record.polarity)
            verification = getattr(record.verification, "value", record.verification)
            if polarity not in {"SUPPORTS", "SUPPORT"}:
                return ProofRevalidationStatus.FAIL
            if verification != "VERIFIED" or digest(record.payload) != record.payload_digest:
                return ProofRevalidationStatus.INCONCLUSIVE
            if record.payload.get("lcse_fact") != output:
                return ProofRevalidationStatus.FAIL

        # A verified active contradiction in this claim/scope invalidates the node.
        for evidence_ref, record in records.items():
            if evidence_ref in node.evidence_refs or record.claim_id != node.claim_ref:
                continue
            if record.scope_id != scope.scope_id:
                continue
            fact = record.payload.get("lcse_fact") if isinstance(record.payload, Mapping) else None
            if not isinstance(fact, Mapping):
                continue
            same_identity = (
                fact.get("structure_ref") == output["structure_ref"]
                and fact.get("assignment") == output["assignment"]
            )
            if not same_identity:
                continue
            polarity = getattr(record.polarity, "value", record.polarity)
            contradicts = (
                (fact.get("effect") != output["effect"] and polarity in {"SUPPORTS", "SUPPORT"})
                or (fact.get("effect") == output["effect"] and polarity in {"REFUTES", "CONTRADICTS"})
            )
            if not contradicts:
                continue
            entry = entries.get(evidence_ref)
            if entry is None or entry.status in {"REVOKED", "EXPIRED", "INVALID"}:
                continue
            if entry.status == "ACTIVE" and graph.verify_record(
                evidence_ref, scope.scope_id, now=now,
            ):
                return ProofRevalidationStatus.FAIL
            if entry.status in {"ACTIVE", "UNVERIFIED", "CONFLICT"}:
                return ProofRevalidationStatus.INCONCLUSIVE
        return None

    def check_with_certificate(
        self, plan, task, proof, certificate: ProofCertificateV2, *,
        idempotency_key: str, heartbeat: Callable[[], object],
        source_proof_target_contract: ProofTargetContract | None = None,
        ecological_counterfactual_frames: tuple = (),
    ) -> CheckerDecision:
        self.last_failure_reason = ""
        if (
            not isinstance(certificate, ProofCertificateV2)
            or certificate.validate()
            or idempotency_key != task.task_id
            or task.proof_ref != proof.proof_ref
            or certificate.proof_ref != proof.proof_ref
            or certificate.scope_digest != proof.scope.scope_digest
            or certificate.scope_digest != task.old_scope_digest
            or certificate.certificate_digest != proof.certificate_digest
            # External certificate dependencies are unsupported by V2;
            # compositional dependencies are represented by typed DAG nodes
            # and are checked against proof.dependency_refs below.
            or certificate.dependency_refs
            or certificate.evidence_refs != tuple(sorted(proof.evidence_refs))
            or certificate.assumption_refs != tuple(sorted(proof.assumption_refs))
        ):
            raise ValueError("COMPOSITIONAL_CHECKER_PROOF_BINDING_INVALID")
        if (
            not isinstance(plan.new_scope, type(proof.scope))
            or task.new_scope_digest != plan.new_scope.scope_digest
            or plan.new_scope.scope_id != proof.scope.scope_id
            or plan.new_scope.tenant_ref != proof.scope.tenant_ref
            or proof.proof_kind not in {
                ProofKind.INSTANCE, ProofKind.STRUCTURAL_IDENTITY,
            }
            or (
                proof.proof_kind is ProofKind.STRUCTURAL_IDENTITY
                and any(
                    node.node_kind not in {
                        P_ID_IDENTITY_NODE_KIND,
                        P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
                    }
                    and not (
                        node.node_kind == FINITE_RULE_NODE_KIND
                        and any(
                            denial.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
                            and node.node_ref in denial.input_node_refs
                            for denial in certificate.nodes
                        )
                        and isinstance(node.output_structure, Mapping)
                        and str(node.output_structure.get("effect", "")).startswith(
                            "ECOLOGICAL_PROOF_REFERENCE:"
                        )
                    )
                    for node in certificate.nodes
                )
            )
        ):
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
        if (
            not self._has_committed_scope_snapshot(proof.scope)
            or not self._has_committed_scope_snapshot(plan.new_scope)
        ):
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)

        heartbeat()
        instant = self.clock()
        if not isinstance(instant, datetime) or instant.tzinfo is None:
            raise ValueError("COMPOSITIONAL_CHECKER_CLOCK_INVALID")
        now = instant.astimezone(timezone.utc)
        try:
            relation_target = self.target_contract_store.get(
                plan.new_scope.target_contract_ref,
            )
        except Exception:
            relation_target = None
        try:
            trusted_relation_target = (
                isinstance(relation_target, ProofTargetContract)
                and not relation_target.validate()
                and self.target_contract_verifier.verify(relation_target, now=now) is True
            )
        except Exception:
            trusted_relation_target = False
        if not trusted_relation_target:
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
        if (
            relation_target.contract_ref != plan.new_scope.target_contract_ref
            or relation_target.tenant_ref != plan.new_scope.tenant_ref
            or relation_target.scope_id != plan.new_scope.scope_id
            or relation_target.target_ref != plan.new_scope.target_ref
            or relation_target.semantic_version != plan.new_scope.semantic_version
        ):
            self.last_failure_reason = "RELATION_TARGET_SCOPE_FRAME_MISMATCH"
            return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
        if (
            plan.new_scope.relation_constraints_digest
            and relation_target.relation_constraint_assignment_digest
            != plan.new_scope.relation_constraints_digest
        ):
            self.last_failure_reason = "RELATION_TARGET_CONSTRAINT_DIGEST_MISMATCH"
            return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)

        # A non-root source proof has its own historical target contract. It is
        # not the relation-root permit: verify it against the proof's old scope,
        # while the relation contract above remains authoritative for expanded-
        # scope and relation-constraint compatibility.
        target = source_proof_target_contract or relation_target
        if source_proof_target_contract is not None:
            root = next(
                (node for node in certificate.nodes
                 if node.node_ref == certificate.root_node_ref), None,
            )
            root_output = getattr(root, "output_structure", None)
            root_assignment = (
                root_output.get("assignment")
                if isinstance(root_output, Mapping) else None
            )
            if (
                not isinstance(target, ProofTargetContract)
                or target.validate()
                or target.contract_ref != proof.scope.target_contract_ref
                or target.tenant_ref != proof.scope.tenant_ref
                or target.scope_id != proof.scope.scope_id
                or target.target_ref != proof.scope.target_ref
                or target.semantic_version != proof.scope.semantic_version
                or not isinstance(root_output, Mapping)
                or not isinstance(root_assignment, Mapping)
                or target.expected_structure_ref != root_output.get("structure_ref")
                or target.expected_effect != root_output.get("effect")
                or target.expected_assignment_digest != digest(root_assignment)
                or target.required_proof_refs != proof.dependency_refs
                or target.required_assumption_refs != certificate.assumption_refs
            ):
                self.last_failure_reason = "SOURCE_TARGET_CONTRACT_FRAME_MISMATCH"
                return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
            try:
                trusted_source_target = (
                    self.target_contract_verifier.verify(target, now=now) is True
                )
            except Exception:
                trusted_source_target = False
            if not trusted_source_target:
                self.last_failure_reason = "SOURCE_TARGET_CONTRACT_SIGNATURE_INVALID"
                return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)

        p_id_targets = tuple(sorted(
            node.output_structure["assignment"]["target_structure_ref"]
            for node in certificate.nodes
            if node.node_kind == P_ID_IDENTITY_NODE_KIND
        ))
        if (
            p_id_targets
            and not set(p_id_targets).issubset(
                set(relation_target.required_identity_target_refs)
            )
        ):
            self.last_failure_reason = "P_ID_TARGET_OUTSIDE_RELATION_CONTRACT"
            return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
        if not self._scope_replay_compatible(
            proof.scope, plan.new_scope,
            relation_constraint_assignment_digest=relation_target.relation_constraint_assignment_digest,
        ):
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
        if (
            not plan.new_scope.tenant_ref
            or not plan.new_scope.claim_refs
            or not set(node.claim_ref for node in certificate.nodes).issubset(
                set(plan.new_scope.claim_refs)
            )
            or not set(certificate.assumption_refs).issubset(set(plan.new_scope.assumptions))
        ):
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)

        try:
            payload = json.dumps(
                _jsonable(certificate.to_payload()), sort_keys=True,
                separators=(",", ":"), ensure_ascii=False, allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError):
            raise ValueError("COMPOSITIONAL_CHECKER_CERTIFICATE_NOT_CANONICAL") from None
        if len(payload) > self.max_certificate_bytes or len(certificate.nodes) > self.max_nodes:
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)

        source_snapshot = self._snapshot(plan.new_scope)
        tenant_ref = getattr(source_snapshot, "tenant_ref", "")
        if tenant_ref != plan.new_scope.tenant_ref:
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
        if not self.evidence_store.verify_integrity():
            raise ValueError("COMPOSITIONAL_CHECKER_EVIDENCE_STORE_INTEGRITY_FAILED")
        evidence_projection = EvidenceDomainSnapshot.from_evidence_store_snapshot(
            source_snapshot,
            claim_ids=plan.new_scope.claim_refs,
            scope_id=plan.new_scope.scope_id,
        )
        if (
            evidence_projection.validate()
            or evidence_projection.snapshot_digest != plan.new_scope.evidence_domain_digest
            or evidence_projection.snapshot_digest != plan.new_scope.evidence_snapshot_digest
        ):
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
        try:
            evidence_payload = json.dumps(
                _jsonable(source_snapshot), sort_keys=True,
                separators=(",", ":"), ensure_ascii=False, allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError):
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
        if len(evidence_payload) > self.max_evidence_bytes:
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)

        revocation_receipts = getattr(source_snapshot, "revocation_receipts", ())
        if revocation_receipts and self.revocation_verifier is None:
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
        if self.revocation_verifier is not None:
            for revocation in revocation_receipts:
                try:
                    if self.revocation_verifier.verify(revocation, now=now) is not True:
                        return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
                except Exception:
                    return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
        try:
            graph = EvidenceGraph(
                source_snapshot.claims,
                source_snapshot.records,
                verification_receipts=source_snapshot.verification_receipts,
                revocation_receipts=revocation_receipts,
                verifier=self.evidence_verifier,
                revocation_verifier=self.revocation_verifier,
            )
        except (TypeError, ValueError):
            raise ValueError("COMPOSITIONAL_CHECKER_EVIDENCE_GRAPH_INVALID") from None
        claims = graph.claims
        records = {
            item.evidence_id: item for item in source_snapshot.records
            if item.scope_id == plan.new_scope.scope_id
        }
        entries = {item.evidence_ref: item for item in evidence_projection.entries}
        if len(claims) != len(source_snapshot.claims):
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)

        from .proof_replay_bundle import EcologicalCounterfactualFrameV1

        denial_nodes_for_frames = tuple(
            node for node in certificate.nodes
            if node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
        )
        if not isinstance(ecological_counterfactual_frames, tuple) or any(
            not isinstance(frame, EcologicalCounterfactualFrameV1)
            for frame in ecological_counterfactual_frames
        ):
            return self._decision(
                proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
            )
        frame_keys = tuple(
            (
                frame.relation_ref,
                frame.denied_target_ref,
                getattr(frame, "denied_constraint_ref", ""),
            )
            for frame in ecological_counterfactual_frames
        )
        denial_keys = tuple(sorted(
            (
                node.output_structure.get("assignment", {}).get("relation_ref", ""),
                node.output_structure.get("assignment", {}).get("denied_target_ref", ""),
                node.output_structure.get("assignment", {}).get("denied_constraint_ref", ""),
            )
            for node in denial_nodes_for_frames
        ))
        if (
            len(frame_keys) != len(set(frame_keys))
            or bool(denial_nodes_for_frames) != bool(ecological_counterfactual_frames)
            or tuple(sorted(frame_keys)) != denial_keys
        ):
            return self._decision(
                proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
            )
        outputs: dict[str, Mapping[str, Any]] = {}
        counterfactual_frame_map = {
            (
                frame.relation_ref,
                frame.denied_target_ref,
                getattr(frame, "denied_constraint_ref", ""),
            ): frame
            for frame in ecological_counterfactual_frames
        }
        # Schema/7+ R01 reference nodes carry the same frozen relation frame
        # as the relation root. Compare every typed proof-reference leaf to
        # that root frame so the source DAG cannot be transplanted across a
        # different relation, scope, evidence, rule or R(S_n) manifest.
        root_certificate_node = next(
            (item for item in certificate.nodes if item.node_ref == certificate.root_node_ref),
            None,
        )
        root_certificate_output = getattr(root_certificate_node, "output_structure", None)
        root_certificate_assignment = (
            root_certificate_output.get("assignment")
            if isinstance(root_certificate_output, Mapping) else None
        )
        relation_frame_binding_to_root = {
            "relation_ref": "relation_ref",
            "relation_constraint_basis_digest": "relation_constraint_basis_digest",
            "proof_target_assignment_digest": "proof_target_assignment_digest",
            "relation_scope_basis_digest": "scope_basis_digest",
            "relation_evidence_snapshot_digest": "evidence_snapshot_digest",
            "relation_rule_snapshot_digest": "rule_snapshot_digest",
            "participant_refs_digest": "participant_refs_digest",
            "participant_identity_bindings_digest": "participant_identity_bindings_digest",
            "environment_derivation_binding_digest": "environment_derivation_binding_digest",
            "environment_source_ref": "environment_source_ref",
            "environment_target_refs_digest": "environment_target_refs_digest",
            "environment_parameter_boundary_digest": "environment_parameter_boundary_digest",
            "relation_constraint_element_refs_digest": "relation_constraint_element_refs_digest",
            "relation_constraint_element_bindings_digest": "relation_constraint_element_bindings_digest",
            "obligation_witness_manifest_digest": "obligation_witness_manifest_digest",
        }
        expected_relation_frame = None
        if (
            isinstance(root_certificate_output, Mapping)
            and root_certificate_output.get("effect")
                == "ECOLOGICAL_RELATION:ENVIRONMENT_DERIVATION:PROVEN"
            and isinstance(root_certificate_assignment, Mapping)
            and root_certificate_assignment.get("relation_ref")
        ):
            expected_relation_frame = {
                binding_field: root_certificate_assignment[root_field]
                for binding_field, root_field in relation_frame_binding_to_root.items()
                if root_field in root_certificate_assignment
            }
            if any(
                root_field not in root_certificate_assignment
                for binding_field, root_field in relation_frame_binding_to_root.items()
                if binding_field != "obligation_witness_manifest_digest"
            ):
                self.last_failure_reason = "R01_ROOT_RELATION_FRAME_INCOMPLETE"
                return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
        else:
            try:
                # A source-core-breakage proof is a relation-local subtask, not a
                # relation-root certificate. Bind the available R02 frame fields
                # directly to its typed source frame, committed scope, evidence,
                # rule snapshot and scoped relation constraint. The complete
                # participant-binding and witness-manifest commitments are checked
                # again by the eventual schema/9 relation root.
                from .proof_replay_bundle import EcologicalSourceCoreCounterfactualFrameV1
                from .relation_semantics import EcologicalRelationConstraint
                source_core_frames = tuple(
                    frame for frame in ecological_counterfactual_frames
                    if isinstance(frame, EcologicalSourceCoreCounterfactualFrameV1)
                )
                if len(source_core_frames) == 1:
                    source_core_frame = source_core_frames[0]
                    try:
                        source_base_scope = self.scope_snapshot_provider.get_scope_snapshot_by_ref(
                            plan.new_scope.open_domain_scope_snapshot_ref,
                        )
                    except Exception:
                        source_base_scope = None
                    if source_base_scope is None or source_base_scope.validate():
                        self.last_failure_reason = "R02_SOURCE_CORE_BASE_SCOPE_UNAVAILABLE"
                        return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
                    scoped_constraints = tuple(
                        item for item in source_base_scope.relation_constraints
                        if isinstance(item, EcologicalRelationConstraint)
                        and item.relation_ref == source_core_frame.relation_ref
                    )
                    if len(scoped_constraints) != 1:
                        self.last_failure_reason = "R02_SOURCE_CORE_SCOPE_CONSTRAINT_INVALID"
                        return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
                    scoped_constraint = scoped_constraints[0]
                    element_bindings = tuple(scoped_constraint.relation_constraint_element_bindings)
                    expected_relation_frame = {
                        "relation_ref": source_core_frame.relation_ref,
                        "relation_constraint_basis_digest":
                            scoped_constraint.relation_constraint_basis_digest,
                        "proof_target_assignment_digest":
                            scoped_constraint.proof_target_assignment_digest,
                        "relation_scope_basis_digest":
                            source_base_scope.relation_basis_digest,
                        "relation_evidence_snapshot_digest": source_snapshot.snapshot_digest,
                        "relation_rule_snapshot_digest": dict(
                            source_base_scope.parameter_digests
                        ).get("rule_snapshot", ""),
                        "participant_refs_digest": digest(list(
                            scoped_constraint.participant_refs
                        )),
                        "environment_parameter_boundary_digest":
                            source_core_frame.environment_parameter_boundary_digest,
                        "relation_constraint_element_refs_digest": digest([
                            item.constraint_ref for item in element_bindings
                        ]),
                        "relation_constraint_element_bindings_digest": digest([
                            item.body() for item in element_bindings
                        ]),
                    }
    
            except (AttributeError, TypeError, ValueError) as exc:
                self.last_failure_reason = (
                    "R02_SOURCE_CORE_FRAME_BINDING_INVALID:"
                    + type(exc).__name__ + ":" + str(exc)
                )
                return self._decision(
                    proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                )
        local_reference_proof_refs: list[str] = []
        total_assignments = 0
        trusted_open_domain_scope = None
        if any(
            node.node_kind in {
                P_ID_IDENTITY_NODE_KIND, P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
            }
            for node in certificate.nodes
        ):
            resolver = getattr(self.scope_snapshot_provider, "get_scope_snapshot_by_ref", None)
            snapshot_ref = plan.new_scope.open_domain_scope_snapshot_ref
            if not callable(resolver) or not snapshot_ref or self.p_id_identity_node_verifier is None:
                return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
            try:
                trusted_open_domain_scope = resolver(snapshot_ref)
            except Exception:
                return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
            if (
                trusted_open_domain_scope is None
                or not callable(getattr(trusted_open_domain_scope, "validate", None))
                or not callable(getattr(trusted_open_domain_scope, "to_identity_local_scope", None))
            ):
                return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)

        for node in certificate.nodes:
            heartbeat()
            claim = claims.get(node.claim_ref)
            if claim is None:
                return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
            if node.node_kind == P_ID_IDENTITY_NODE_KIND:
                try:
                    verification = self.p_id_identity_node_verifier.verify_node(
                        node,
                        scope_snapshot=trusted_open_domain_scope,
                        evidence_snapshot=source_snapshot,
                        claim=claim,
                        now=now,
                    )
                except Exception:
                    return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
                status = getattr(verification, "status", "")
                if status == "INCONCLUSIVE":
                    return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
                if status != "PASS":
                    self.last_failure_reason = "P_ID_IDENTITY_NODE_VERIFICATION_NOT_PASS:" + str(status)
                    return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
                outputs[node.node_ref] = node.output_structure
                continue

            # Typed proof-reference nodes are not generic finite-rule nodes.
            # Their source binding and digest are checked here; the independent
            # ecological source-closure verifier authenticates the referenced
            # P_id/local proof, while this checker verifies the parent rule
            # consumes the exact typed output.
            node_output = node.output_structure
            node_effect = (
                node_output.get("effect")
                if isinstance(node_output, Mapping) else None
            )
            if isinstance(node_effect, str) and node_effect.startswith(
                "ECOLOGICAL_PROOF_REFERENCE:"
            ):
                assignment = (
                    node_output.get("assignment")
                    if isinstance(node_output, Mapping) else None
                )
                source_kind = (
                    assignment.get("source_kind")
                    if isinstance(assignment, Mapping) else None
                )
                required_fields = {
                    "proof_ref", "source_kind", "participant_ref",
                    "source_scope_digest", "source_certificate_digest",
                    "source_contract_ref", "source_receipt_ref",
                }
                optional_fields = {
                    "relation_scope_basis_digest",
                    "relation_evidence_snapshot_digest",
                    "relation_rule_snapshot_digest",
                    "relation_ref", "relation_constraint_basis_digest",
                    "proof_target_assignment_digest", "participant_refs_digest",
                    "participant_identity_bindings_digest",
                    "environment_derivation_binding_digest", "environment_source_ref",
                    "environment_target_refs_digest",
                    "environment_parameter_boundary_digest",
                    "relation_constraint_element_refs_digest",
                    "relation_constraint_element_bindings_digest",
                    "obligation_witness_manifest_digest",
                    "semantic_role", "subject_ref", "semantic_fact_digest",
                    "semantic_binding_digest", "source_root_output_digest",
                    "source_evidence_refs",
                    "member_proof_refs",
                }
                optional_digest_fields = {
                    "relation_scope_basis_digest",
                    "relation_evidence_snapshot_digest",
                    "relation_rule_snapshot_digest", "semantic_fact_digest",
                    "source_root_output_digest", "relation_constraint_basis_digest",
                    "proof_target_assignment_digest", "participant_refs_digest",
                    "participant_identity_bindings_digest",
                    "environment_derivation_binding_digest",
                    "environment_target_refs_digest",
                    "environment_parameter_boundary_digest",
                    "relation_constraint_element_refs_digest",
                    "relation_constraint_element_bindings_digest",
                    "obligation_witness_manifest_digest", "semantic_binding_digest",
                }
                digest_fields = {
                    "source_scope_digest", "source_certificate_digest",
                }
                invalid_reference_fields = []
                if not isinstance(assignment, Mapping):
                    invalid_reference_fields.append("ASSIGNMENT_NOT_MAPPING")
                else:
                    if not required_fields.issubset(set(assignment)):
                        invalid_reference_fields.append("REQUIRED_FIELDS_MISSING")
                    if not set(assignment).issubset(required_fields | optional_fields):
                        invalid_reference_fields.append("UNKNOWN_FIELDS_PRESENT")
                    if source_kind not in {"P_ID_RECEIPT", "LOCAL_PROOF_CERTIFICATE"}:
                        invalid_reference_fields.append("SOURCE_KIND_INVALID")
                    if not isinstance(assignment.get("proof_ref"), str) or not assignment.get("proof_ref", "").startswith("proof:"):
                        invalid_reference_fields.append("PROOF_REF_INVALID")
                    if node_effect != "ECOLOGICAL_PROOF_REFERENCE:" + str(assignment.get("proof_ref", "")) + ":PROVEN":
                        invalid_reference_fields.append("EFFECT_MISMATCH")
                    if node_output.get("structure_ref") != "structure:proof-reference":
                        invalid_reference_fields.append("STRUCTURE_REF_MISMATCH")
                    if node.output_digest != digest(node_output):
                        invalid_reference_fields.append("OUTPUT_DIGEST_MISMATCH")
                    invalid_digests = tuple(sorted(
                        field for field in digest_fields | (optional_digest_fields & set(assignment))
                        if (
                            not isinstance(assignment.get(field), str)
                            or len(assignment[field]) != 64
                            or any(ch not in "0123456789abcdef" for ch in assignment[field])
                        )
                    ))
                    if invalid_digests:
                        invalid_reference_fields.append(
                            "DIGEST_FIELD_INVALID:" + ",".join(invalid_digests)
                        )
                    if not isinstance(assignment.get("source_contract_ref"), str):
                        invalid_reference_fields.append("SOURCE_CONTRACT_REF_INVALID")
                    if node.input_node_refs or node.input_slot_refs:
                        invalid_reference_fields.append("REFERENCE_NODE_HAS_INPUTS")
                    if ("semantic_role" in assignment) != ("subject_ref" in assignment):
                        invalid_reference_fields.append("ROLE_SUBJECT_PAIR_INCOMPLETE")
                    if "semantic_role" in assignment and (
                        not isinstance(assignment.get("semantic_role"), str)
                        or not assignment.get("semantic_role")
                        or not isinstance(assignment.get("subject_ref"), str)
                        or not assignment.get("subject_ref")
                    ):
                        invalid_reference_fields.append("ROLE_SUBJECT_INVALID")
                    if "member_proof_refs" in assignment and (
                        not isinstance(assignment["member_proof_refs"], (tuple, list))
                        or list(assignment["member_proof_refs"]) != [assignment.get("proof_ref")]
                    ):
                        invalid_reference_fields.append("MEMBER_PROOF_REFS_MISMATCH")
                    if source_kind == "P_ID_RECEIPT" and "semantic_role" in assignment and (
                        assignment.get("semantic_role") != "PARTICIPANT_P_ID_IDENTITY"
                        or assignment.get("subject_ref") != assignment.get("participant_ref")
                    ):
                        invalid_reference_fields.append("P_ID_ROLE_SUBJECT_MISMATCH")
                    if source_kind == "P_ID_RECEIPT" and (
                        not isinstance(assignment.get("source_contract_ref"), str)
                        or not assignment["source_contract_ref"].startswith("ps-identity-contract-sha256:")
                        or len(assignment["source_contract_ref"].removeprefix("ps-identity-contract-sha256:")) != 64
                        or any(ch not in "0123456789abcdef" for ch in assignment["source_contract_ref"].removeprefix("ps-identity-contract-sha256:"))
                        or not isinstance(assignment.get("participant_ref"), str)
                        or not assignment["participant_ref"].startswith(("object:", "structure:"))
                        or not isinstance(assignment.get("source_receipt_ref"), str)
                        or not assignment["source_receipt_ref"].startswith("p-id-receipt-sha256:")
                    ):
                        invalid_reference_fields.append("P_ID_SOURCE_FIELDS_INVALID")
                    if source_kind == "LOCAL_PROOF_CERTIFICATE" and (
                        not isinstance(assignment.get("source_contract_ref"), str)
                        or not assignment["source_contract_ref"].startswith("proof-target-contract:")
                        or assignment.get("participant_ref") != ""
                        or assignment.get("source_receipt_ref") != ""
                    ):
                        invalid_reference_fields.append("LOCAL_SOURCE_FIELDS_INVALID")
                if invalid_reference_fields:
                    self.last_failure_reason = (
                        "ECOLOGICAL_PROOF_REFERENCE_NODE_INVALID:"
                        + node.node_ref + ":" + "|".join(invalid_reference_fields)
                    )
                    return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
                # A proof-reference node's evidence closure is checked against
                # its typed source attestation and the attested child proof
                # before finite-rule evaluation. It is not a rule output field.
                relation_frame_fields = set(relation_frame_binding_to_root)
                if (
                    expected_relation_frame is not None
                    and (
                        not relation_frame_fields.intersection(assignment)
                        or any(
                            assignment.get(field) != expected
                            for field, expected in expected_relation_frame.items()
                        )
                    )
                ) or (
                    expected_relation_frame is None
                    and relation_frame_fields.intersection(assignment)
                ):
                    self.last_failure_reason = (
                        "ECOLOGICAL_PROOF_REFERENCE_RELATION_FRAME_MISMATCH:" + node.node_ref
                    )
                    return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
                if (
                    "relation_ref" in assignment
                    and (
                        not isinstance(assignment.get("relation_ref"), str)
                        or not assignment["relation_ref"].startswith("relation:")
                        or (
                            "environment_derivation_binding_digest" in assignment
                            and (
                                not isinstance(assignment.get("environment_source_ref"), str)
                                or not assignment["environment_source_ref"].startswith(("object:", "structure:"))
                            )
                        )
                        or (
                            "semantic_binding_digest" in assignment
                            and (
                                not isinstance(assignment.get("environment_parameter_boundary_digest"), str)
                                or len(assignment["environment_parameter_boundary_digest"]) != 64
                                or any(ch not in "0123456789abcdef" for ch in assignment["environment_parameter_boundary_digest"])
                            )
                        )
                    )
                ):
                    self.last_failure_reason = (
                        "ECOLOGICAL_PROOF_REFERENCE_RELATION_FRAME_INVALID:" + node.node_ref
                    )
                    return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
                if source_kind == "LOCAL_PROOF_CERTIFICATE":
                    local_reference_proof_refs.append(assignment["proof_ref"])
                outputs[node.node_ref] = node_output
                continue

            if node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND:
                assignment = node.output_structure.get("assignment", {})
                frame_key = (
                    assignment.get("relation_ref"),
                    assignment.get("denied_target_ref"),
                    assignment.get("denied_constraint_ref", ""),
                ) if isinstance(assignment, Mapping) else ("", "", "")
                frame = counterfactual_frame_map.get(frame_key)
                if (
                    self.p_id_identity_node_verifier is None
                    or frame is None
                    or len(node.input_node_refs) != 1
                ):
                    return self._decision(
                        proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                    )
                resolver = getattr(
                    self.scope_snapshot_provider, "get_scope_snapshot_by_ref", None,
                )
                snapshot_for_frame = getattr(self.evidence_store, "snapshot_for_claims", None)
                if not callable(resolver) or not callable(snapshot_for_frame):
                    return self._decision(
                        proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                    )
                try:
                    trusted_frame_scope = resolver(frame.scope_snapshot_ref)
                    trusted_frame_evidence = snapshot_for_frame(
                        frame.scope_snapshot.claim_refs,
                        frame.scope_snapshot.scope_id,
                    )
                    frame_claims = {
                        item.claim_id: item for item in trusted_frame_evidence.claims
                    }
                    frame_claim = frame_claims.get(node.claim_ref)
                except Exception:
                    return self._decision(
                        proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                    )
                if (
                    trusted_frame_scope != frame.scope_snapshot
                    or getattr(frame, "base_scope_digest", None)
                        != getattr(trusted_open_domain_scope, "scope_digest", None)
                    or getattr(frame.scope_snapshot, "tenant_ref", None)
                        != plan.new_scope.tenant_ref
                    or getattr(frame.scope_snapshot, "scope_id", None)
                        != plan.new_scope.scope_id
                    or (
                        getattr(frame.scope_snapshot, "scope_digest", None)
                        and frame.scope_snapshot_ref
                            != "open-domain-scope-sha256:" + frame.scope_snapshot.scope_digest
                    )
                    or _snapshot_payload(trusted_frame_evidence)
                        != _snapshot_payload(frame.evidence_snapshot)
                    or frame_claim is None
                ):
                    return self._decision(
                        proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                    )
                parent_ref = node.input_node_refs[0]
                parent_node = next(
                    (item for item in certificate.nodes if item.node_ref == parent_ref),
                    None,
                )
                if parent_node is None or parent_ref not in outputs:
                    self.last_failure_reason = "COUNTERFACTUAL_DENIAL_PARENT_OUTPUT_MISSING:" + node.node_ref
                    return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
                try:
                    verification = self.p_id_identity_node_verifier.verify_counterfactual_denial_node(
                        node, parent_node,
                        scope_snapshot=trusted_frame_scope,
                        evidence_snapshot=trusted_frame_evidence,
                        claim=frame_claim,
                        denied_constraint_ref=getattr(frame, "denied_constraint_ref", ""),
                        counterfactual_relation_constraint_basis_digest=getattr(
                            frame, "counterfactual_relation_constraint_basis_digest", ""
                        ),
                        counterfactual_relation_basis_digest=getattr(
                            frame, "counterfactual_relation_basis_digest", ""
                        ),
                        counterfactual_frame=frame,
                        now=now,
                    )
                except Exception:
                    return self._decision(
                        proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                    )
                status = getattr(verification, "status", "")
                if status == "PROVEN":
                    outputs[node.node_ref] = node.output_structure
                    continue
                if status in {"INCONCLUSIVE", "CONFLICT"}:
                    self.last_failure_reason = (
                        "COUNTERFACTUAL_DENIAL_VERIFICATION_"
                        + str(status) + ":"
                        + "|".join(str(item) for item in getattr(verification, "issues", ()))
                        + ":" + node.node_ref
                    )
                    return self._decision(
                        proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                    )
                self.last_failure_reason = (
                    "COUNTERFACTUAL_DENIAL_VERIFICATION_NOT_PROVEN:"
                    + str(status) + ":" + node.node_ref
                )
                return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)

            rule, document, load_status = self._load_rule_and_expression(
                node, plan.new_scope, now,
            )
            if load_status is not None:
                if (
                    load_status is ProofRevalidationStatus.FAIL
                    and not self.last_failure_reason
                ):
                    self.last_failure_reason = (
                        "FINITE_RULE_OR_EXPRESSION_BINDING_INVALID:" + node.rule_ref
                    )
                return self._decision(proof, certificate, load_status)
            total_assignments += prod(len(values) for _, values in document.domains)
            if total_assignments > self.max_total_assignments:
                return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)

            input_outputs: dict[str, Mapping[str, Any]] = {}
            for parent_ref, slot_ref in zip(node.input_node_refs, node.input_slot_refs):
                parent_output = outputs.get(parent_ref)
                if parent_output is None:
                    self.last_failure_reason = (
                        "FINITE_RULE_PARENT_OUTPUT_MISSING:" + node.node_ref + ":" + parent_ref
                    )
                    return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
                input_outputs[slot_ref] = parent_output
            evaluation = (
                evaluate_finite_rule_v3(document, input_outputs, max_assignments=10_000)
                if isinstance(document, FiniteRuleExpressionV3)
                else evaluate_finite_rule_v2(document, input_outputs, max_assignments=10_000)
            )
            if evaluation.status is CheckStatus.UNKNOWN:
                return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE)
            if evaluation.status is CheckStatus.FAIL:
                self.last_failure_reason = (
                    "FINITE_RULE_EVALUATION_FAIL:" + node.rule_ref + ":" + node.node_ref
                    + ":" + "|".join(evaluation.errors)
                )
                return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
            if (
                evaluation.output != dict(node.output_structure)
                or evaluation.output_digest != node.output_digest
            ):
                self.last_failure_reason = (
                    "FINITE_RULE_OUTPUT_MISMATCH:" + node.rule_ref + ":" + node.node_ref
                )
                return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
            # A finite-rule node with typed inputs is a derived conclusion:
            # its parents have already been independently verified in DAG
            # order, and the published rule plus exact input bindings determine
            # its output. Such a node need not duplicate empirical evidence;
            # evidence-free leaf nodes remain inconclusive.
            derived_composition_without_own_evidence = (
                bool(node.input_node_refs) and not node.evidence_refs
            )
            evidence_status = (
                None if derived_composition_without_own_evidence else
                self._verify_node_evidence(
                    node, evaluation.output, claim, records, entries, graph,
                    plan.new_scope, now,
                    expected_subject_ref=(
                        target.target_ref
                        if (
                            node.node_ref == certificate.root_node_ref
                            and (
                                source_proof_target_contract is not None
                                or target.expected_effect.startswith("ECOLOGICAL_RELATION:")
                            )
                        ) else None
                    ),
                )
            )
            if evidence_status is not None:
                if evidence_status is ProofRevalidationStatus.FAIL:
                    self.last_failure_reason = (
                        "FINITE_RULE_NODE_EVIDENCE_FAIL:" + node.rule_ref + ":" + node.node_ref
                    )
                return self._decision(proof, certificate, evidence_status)
            if not set(node.assumption_refs).issubset(set(plan.new_scope.assumptions)):
                self.last_failure_reason = "NODE_ASSUMPTION_OUTSIDE_SCOPE:" + node.node_ref
                return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
            outputs[node.node_ref] = evaluation.output

        root_output = outputs.get(certificate.root_node_ref)
        if root_output is None:
            self.last_failure_reason = "CERTIFICATE_ROOT_OUTPUT_MISSING"
            return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
        if source_proof_target_contract is not None and (
            tuple(sorted(local_reference_proof_refs))
            != tuple(sorted(proof.dependency_refs))
        ):
            self.last_failure_reason = "SOURCE_PROOF_DEPENDENCY_SET_MISMATCH"
            return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
        if (
            target.expected_structure_ref != root_output["structure_ref"]
            or target.expected_effect != root_output["effect"]
            or (
                target.expected_assignment_digest
                and target.expected_assignment_digest != digest(root_output["assignment"])
            )
            or not set(target.required_assumption_refs).issubset(
                certificate.assumption_refs
            )
        ):
            self.last_failure_reason = "ROOT_TARGET_CONTRACT_OUTPUT_MISMATCH"
            return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)

        root_node = next(
            node for node in certificate.nodes
            if node.node_ref == certificate.root_node_ref
        )
        root_claim = claims.get(root_node.claim_ref)
        root_claim_subject = (
            root_output["assignment"]["target_structure_ref"]
            if root_node.node_kind == P_ID_IDENTITY_NODE_KIND
            else (
                root_output["assignment"]["source_ref"]
                if root_node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
                else (
                    target.target_ref
                    if (
                        source_proof_target_contract is not None
                        or str(root_output.get("effect", "")).startswith("ECOLOGICAL_RELATION:")
                    )
                    else root_output["structure_ref"]
                )
            )
        )
        if (
            root_claim is None
            or root_claim.subject_ref != root_claim_subject
            or root_claim.semantics_version != plan.new_scope.semantic_version
        ):
            self.last_failure_reason = "ROOT_CLAIM_SUBJECT_OR_SEMANTIC_VERSION_MISMATCH"
            return self._decision(proof, certificate, ProofRevalidationStatus.FAIL)
        heartbeat()
        instance_ref = (
            root_output["assignment"]["target_structure_ref"]
            if root_node.node_kind == P_ID_IDENTITY_NODE_KIND
            else (
                root_output["assignment"]["source_ref"]
                if root_node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
                else root_output["structure_ref"]
            )
        )
        return self._decision(
            proof, certificate, ProofRevalidationStatus.PASS,
            instance_ref if task.requires_instance_validation else "",
        )

    def check(self, plan, task, proof, *, idempotency_key: str, heartbeat):
        raise ValueError("COMPOSITIONAL_CHECKER_CERTIFICATE_ARTIFACT_REQUIRED")
