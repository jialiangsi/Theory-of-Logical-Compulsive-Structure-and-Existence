"""Bounded single-rule finite-domain proof-certificate checker.

This checker deliberately returns INCONCLUSIVE for multi-node derivations,
external dependencies and rule forms outside the finite-rule evaluator.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Protocol

from .checker_executor import CheckerDecision
from .eag_ps import digest
from .evidence import EvidenceGraph
from .finite_rule_logic import FiniteDomainRuleLogicChecker
from .model import CheckStatus
from .open_domain_scope import EvidenceDomainSnapshot
from .proof_certificate import ProofCertificate
from .proof_revalidation import ProofRevalidationStatus
from .locality import ProofKind
from .rules import RuleRecord, rule_record_digest, rule_ref_for_record
from .proof_target_contract import (
    ProofTargetContract, ProofTargetContractProvider, ProofTargetContractVerifier,
)


class RuleRecordProvider(Protocol):
    def get_rule(
        self, rule_ref: str, rule_version: str, *, now: datetime,
    ) -> RuleRecord | None: ...


class FiniteRuleCertificateChecker:
    """Verify one finite-domain rule instance against the new local scope."""

    def __init__(
        self,
        rule_store: RuleRecordProvider,
        evidence_store: Any,
        finite_rule_checker: FiniteDomainRuleLogicChecker,
        *,
        evidence_verifier: Any,
        target_contract_store: ProofTargetContractProvider,
        target_contract_verifier: ProofTargetContractVerifier,
        revocation_verifier: Any | None = None,
        checker_ref: str,
        checker_version: str,
        clock: Callable[[], datetime] | None = None,
    ):
        if not callable(getattr(rule_store, "get_rule", None)):
            raise ValueError("FINITE_CERTIFICATE_RULE_STORE_INVALID")
        if not callable(getattr(evidence_store, "snapshot", None)) or not callable(
            getattr(evidence_store, "verify_integrity", None)
        ):
            raise ValueError("FINITE_CERTIFICATE_EVIDENCE_STORE_INVALID")
        if not isinstance(finite_rule_checker, FiniteDomainRuleLogicChecker):
            raise ValueError("FINITE_CERTIFICATE_LOGIC_CHECKER_INVALID")
        if not callable(getattr(evidence_verifier, "verify", None)):
            raise ValueError("FINITE_CERTIFICATE_EVIDENCE_VERIFIER_REQUIRED")
        if not callable(getattr(target_contract_store, "get", None)):
            raise ValueError("FINITE_CERTIFICATE_TARGET_CONTRACT_STORE_REQUIRED")
        if not callable(getattr(target_contract_verifier, "verify", None)):
            raise ValueError("FINITE_CERTIFICATE_TARGET_CONTRACT_VERIFIER_REQUIRED")
        if not isinstance(checker_ref, str) or not checker_ref.startswith("checker:"):
            raise ValueError("FINITE_CERTIFICATE_CHECKER_REF_INVALID")
        if not isinstance(checker_version, str) or not checker_version.strip():
            raise ValueError("FINITE_CERTIFICATE_CHECKER_VERSION_INVALID")
        self.rule_store = rule_store
        self.evidence_store = evidence_store
        self.finite_rule_checker = finite_rule_checker
        # This verifier is configured independently of the evidence store. A
        # store's hash-chain/integrity check is not a substitute for signature
        # verification of each source attestation.
        self.evidence_verifier = evidence_verifier
        self.target_contract_store = target_contract_store
        self.target_contract_verifier = target_contract_verifier
        if revocation_verifier is not None and not callable(
            getattr(revocation_verifier, "verify", None)
        ):
            raise ValueError("FINITE_CERTIFICATE_REVOCATION_VERIFIER_INVALID")
        self.revocation_verifier = revocation_verifier
        self.checker_ref = checker_ref
        self.checker_version = checker_version
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    @staticmethod
    def _scope_replay_compatible(old_scope, new_scope) -> bool:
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
            and not old_scope.relation_constraints_digest
            and not new_scope.relation_constraints_digest
        )

    def _decision(
        self, proof, certificate: ProofCertificate, status: ProofRevalidationStatus,
        instance_ref: str = "",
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

    def check_with_certificate(
        self, plan, task, proof, certificate: ProofCertificate, *,
        idempotency_key: str, heartbeat: Callable[[], object],
    ) -> CheckerDecision:
        if (
            not isinstance(certificate, ProofCertificate)
            or certificate.validate()
            or idempotency_key != task.task_id
            or task.proof_ref != proof.proof_ref
            or certificate.proof_ref != proof.proof_ref
            or certificate.scope_digest != proof.scope.scope_digest
            or certificate.scope_digest != task.old_scope_digest
            or certificate.certificate_digest != proof.certificate_digest
            or certificate.dependency_refs != tuple(sorted(proof.dependency_refs))
            or certificate.evidence_refs != tuple(sorted(proof.evidence_refs))
            or certificate.assumption_refs != tuple(sorted(proof.assumption_refs))
        ):
            raise ValueError("FINITE_CERTIFICATE_PROOF_BINDING_INVALID")
        heartbeat()
        now = self.clock()
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("FINITE_CERTIFICATE_CLOCK_INVALID")
        now = now.astimezone(timezone.utc)
        instance_ref = ""
        if certificate.nodes:
            root_output = certificate.nodes[-1].output_structure
            candidate_ref = root_output.get("structure_ref") if hasattr(root_output, "get") else ""
            if isinstance(candidate_ref, str) and candidate_ref.startswith("structure:"):
                instance_ref = candidate_ref
        if proof.proof_kind is not ProofKind.INSTANCE:
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        if len(certificate.nodes) != 1 or certificate.nodes[0].input_node_refs or proof.dependency_refs:
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        if (
            task.new_scope_digest != plan.new_scope.scope_digest
            or plan.new_scope.scope_id != proof.scope.scope_id
            or plan.new_scope.tenant_ref != proof.scope.tenant_ref
        ):
            raise ValueError("FINITE_CERTIFICATE_NEW_SCOPE_BINDING_INVALID")
        if not self._scope_replay_compatible(proof.scope, plan.new_scope):
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        if not plan.new_scope.claim_ref:
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        scoped_claims_snapshot = getattr(self.evidence_store, "snapshot_for_claims", None)
        scoped_snapshot = getattr(self.evidence_store, "snapshot_for_scope", None)
        if callable(scoped_claims_snapshot):
            source_snapshot = scoped_claims_snapshot(
                plan.new_scope.claim_refs, plan.new_scope.scope_id,
            )
        elif len(plan.new_scope.claim_refs) == 1 and callable(scoped_snapshot):
            source_snapshot = scoped_snapshot(
                plan.new_scope.claim_ref, plan.new_scope.scope_id,
            )
        else:
            if not self.evidence_store.verify_integrity():
                raise ValueError("FINITE_CERTIFICATE_EVIDENCE_STORE_INTEGRITY_FAILED")
            source_snapshot = self.evidence_store.snapshot()
        evidence_tenant_ref = getattr(source_snapshot, "tenant_ref", "")
        if (
            evidence_tenant_ref and evidence_tenant_ref != plan.new_scope.tenant_ref
        ) or (
            callable(getattr(self.evidence_store, "tenant_context", None))
            and evidence_tenant_ref != plan.new_scope.tenant_ref
        ):
            raise ValueError("FINITE_CERTIFICATE_EVIDENCE_TENANT_MISMATCH")
        evidence_snapshot = EvidenceDomainSnapshot.from_evidence_store_snapshot(
            source_snapshot,
            claim_ids=plan.new_scope.claim_refs,
            scope_id=plan.new_scope.scope_id,
        )
        if evidence_snapshot.validate():
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        # Re-verify source attestations with the checker's independently pinned
        # verifier. Store integrity protects persisted bytes; it does not prove
        # that an evidence source signed those bytes.
        revocation_receipts = getattr(source_snapshot, "revocation_receipts", ())
        if revocation_receipts and self.revocation_verifier is None:
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        if self.revocation_verifier is not None:
            for revocation in revocation_receipts:
                try:
                    if self.revocation_verifier.verify(revocation, now=now) is not True:
                        heartbeat()
                        return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                              instance_ref if task.requires_instance_validation else "")
                except Exception:
                    heartbeat()
                    return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                          instance_ref if task.requires_instance_validation else "")
        try:
            evidence_graph = EvidenceGraph(
                source_snapshot.claims,
                source_snapshot.records,
                verification_receipts=source_snapshot.verification_receipts,
                revocation_receipts=revocation_receipts,
                verifier=self.evidence_verifier,
                revocation_verifier=self.revocation_verifier,
            )
        except (TypeError, ValueError):
            raise ValueError("FINITE_CERTIFICATE_EVIDENCE_GRAPH_INVALID") from None
        claim_record = evidence_graph.claims.get(plan.new_scope.claim_ref)
        if claim_record is None or claim_record.scope_id != plan.new_scope.scope_id:
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        output = certificate.nodes[0].output_structure
        if (
            not isinstance(output, dict)
            or set(output) != {"structure_ref", "assignment", "effect"}
            or not isinstance(output.get("structure_ref"), str)
            or not output["structure_ref"].startswith("structure:")
            or not isinstance(output.get("assignment"), dict)
            or not isinstance(output.get("effect"), str)
        ):
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        evidence_entries = {entry.evidence_ref: entry for entry in evidence_snapshot.entries}
        evidence_records = {
            record.evidence_id: record for record in source_snapshot.records
            if record.claim_id == plan.new_scope.claim_ref
            and record.scope_id == plan.new_scope.scope_id
        }
        verified_evidence_refs = {
            evidence_ref for evidence_ref, record in evidence_records.items()
            if evidence_graph.verify_record(
                evidence_ref, plan.new_scope.scope_id, now=now,
            )
        }
        try:
            target_contract = self.target_contract_store.get(
                plan.new_scope.target_contract_ref,
            )
        except Exception:
            target_contract = None
        try:
            target_contract_trusted = (
                isinstance(target_contract, ProofTargetContract)
                and not target_contract.validate()
                and bool(self.target_contract_verifier.verify(target_contract, now=now))
            )
        except Exception:
            target_contract_trusted = False
        if not target_contract_trusted:
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        if (
            target_contract.contract_ref != plan.new_scope.target_contract_ref
            or target_contract.tenant_ref != plan.new_scope.tenant_ref
            or target_contract.scope_id != plan.new_scope.scope_id
            or target_contract.target_ref != plan.new_scope.target_ref
            or target_contract.semantic_version != plan.new_scope.semantic_version
        ):
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.FAIL,
                                  instance_ref if task.requires_instance_validation else "")
        if (
            target_contract.expected_structure_ref != output["structure_ref"]
            or target_contract.expected_effect != output["effect"]
            or (
                target_contract.expected_assignment_digest
                and target_contract.expected_assignment_digest != digest(output["assignment"])
            )
            or not set(target_contract.required_assumption_refs).issubset(
                certificate.assumption_refs
            )
        ):
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.FAIL,
                                  instance_ref if task.requires_instance_validation else "")
        if (
            claim_record.subject_ref != output["structure_ref"]
            or claim_record.semantics_version != plan.new_scope.semantic_version
        ):
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        expected_fact = {
            "structure_ref": output["structure_ref"],
            "assignment": output["assignment"],
            "effect": output["effect"],
        }
        for record in source_snapshot.records:
            if record.evidence_id in certificate.evidence_refs:
                continue
            entry = evidence_entries.get(record.evidence_id)
            fact = record.payload.get("lcse_fact") if isinstance(record.payload, dict) else None
            same_subject = (
                isinstance(fact, dict)
                and fact.get("structure_ref") == expected_fact["structure_ref"]
                and fact.get("assignment") == expected_fact["assignment"]
            )
            polarity = getattr(record.polarity, "value", record.polarity)
            contradicts = same_subject and (
                (fact.get("effect") != expected_fact["effect"] and polarity in {"SUPPORTS", "SUPPORT"})
                or (fact.get("effect") == expected_fact["effect"] and polarity in {"REFUTES", "CONTRADICTS"})
            )
            if entry is not None and contradicts and entry.status == "ACTIVE" and record.evidence_id in verified_evidence_refs:
                heartbeat()
                return self._decision(proof, certificate, ProofRevalidationStatus.FAIL,
                                      instance_ref if task.requires_instance_validation else "")
            if entry is not None and contradicts and (
                entry.status == "UNVERIFIED"
                or (entry.status == "ACTIVE" and record.evidence_id not in verified_evidence_refs)
            ):
                heartbeat()
                return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                      instance_ref if task.requires_instance_validation else "")
        for evidence_ref in certificate.evidence_refs:
            entry = evidence_entries.get(evidence_ref)
            record = evidence_records.get(evidence_ref)
            if entry is None or entry.status in {"REVOKED", "EXPIRED", "INVALID"}:
                heartbeat()
                return self._decision(proof, certificate, ProofRevalidationStatus.FAIL,
                                      instance_ref if task.requires_instance_validation else "")
            if entry.status != "ACTIVE" or record is None:
                heartbeat()
                return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                      instance_ref if task.requires_instance_validation else "")
            if evidence_ref not in verified_evidence_refs:
                heartbeat()
                return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                      instance_ref if task.requires_instance_validation else "")
            verification = getattr(record.verification, "value", record.verification)
            if verification != "VERIFIED" or digest(record.payload) != record.payload_digest:
                heartbeat()
                return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                      instance_ref if task.requires_instance_validation else "")
            if record.polarity not in {"SUPPORTS", "SUPPORT"}:
                heartbeat()
                return self._decision(proof, certificate, ProofRevalidationStatus.FAIL,
                                      instance_ref if task.requires_instance_validation else "")
            if record.valid_until:
                valid_until = datetime.fromisoformat(record.valid_until.replace("Z", "+00:00"))
                if now >= valid_until:
                    heartbeat()
                    return self._decision(proof, certificate, ProofRevalidationStatus.FAIL,
                                          instance_ref if task.requires_instance_validation else "")
            if record.payload.get("lcse_fact") != expected_fact:
                heartbeat()
                return self._decision(proof, certificate, ProofRevalidationStatus.FAIL,
                                      instance_ref if task.requires_instance_validation else "")
        if not certificate.evidence_refs:
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        if not set(certificate.assumption_refs).issubset(set(plan.new_scope.assumptions)):
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.FAIL,
                                  instance_ref if task.requires_instance_validation else "")
        node = certificate.nodes[0]
        rule = self.rule_store.get_rule(node.rule_ref, node.rule_version, now=now)
        if rule is None:
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        if (
            rule_ref_for_record(rule) != node.rule_ref
            or rule.version != node.rule_version
            or rule_record_digest(rule) != node.rule_digest
        ):
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.FAIL,
                                  instance_ref if task.requires_instance_validation else "")
        if rule.semantic_version != plan.new_scope.semantic_version:
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        context = {
            "tenant": plan.new_scope.tenant_ref,
            "scope": plan.new_scope.scope_id,
            "target": plan.new_scope.target_ref,
            "anchor": plan.new_scope.anchor_ref,
            "semantic_version": plan.new_scope.semantic_version,
        }
        if (
            not rule.scope
            or rule.scope.get("tenant") != plan.new_scope.tenant_ref
            or any(context.get(key) != value for key, value in rule.scope.items())
        ):
            heartbeat()
            return self._decision(proof, certificate, ProofRevalidationStatus.INCONCLUSIVE,
                                  instance_ref if task.requires_instance_validation else "")
        check_status = self.finite_rule_checker.evaluate_instance(
            rule, output["assignment"], expected_effect=output["effect"], now=now,
        )
        heartbeat()
        status = {
            CheckStatus.PASS: ProofRevalidationStatus.PASS,
            CheckStatus.FAIL: ProofRevalidationStatus.FAIL,
            CheckStatus.UNKNOWN: ProofRevalidationStatus.INCONCLUSIVE,
        }[check_status]
        if status is ProofRevalidationStatus.PASS and task.requires_instance_validation and not instance_ref:
            status = ProofRevalidationStatus.INCONCLUSIVE
        return self._decision(
            proof, certificate, status,
            instance_ref if task.requires_instance_validation else "",
        )

    def check(self, plan, task, proof, *, idempotency_key: str, heartbeat):
        raise ValueError("FINITE_CERTIFICATE_ARTIFACT_REQUIRED")
