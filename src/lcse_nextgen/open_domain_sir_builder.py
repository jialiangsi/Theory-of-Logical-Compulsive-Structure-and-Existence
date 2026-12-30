"""Trusted OpenDomain-to-SIR/0.2 assembly boundary.

The builder does not invent constraints. A trusted assembly provider supplies
versioned DSL fragments and an SIR context; this module binds them to the
admitted OpenDomain candidate, P_id receipt, tenant-scoped evidence snapshot
and exact scope digest before deterministic assembly and independent replay.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from threading import RLock
from typing import Any, Mapping, Protocol

from .eag_ps import digest
from .evidence import EvidenceGraph
from .model import CheckStatus, FourValue
from .open_domain import OpenDomainRunResult
from .ps_identity import PSIdentityRecordStore
from .dsl_to_sir_v2 import (
    DSLToSIRFragment, SIRV2AssemblyContext, assemble_sir_v2,
    validate_dsl_to_sir_fragment,
)
from .sir_v2 import SIRModuleV2, sir_v2_hash
from .candidate_store import CandidateState


@dataclass(frozen=True)
class OpenDomainSIRBuildInput:
    principal: Any
    request: Any
    result: OpenDomainRunResult
    candidate_id: str
    candidate_record: Any
    candidate_digest: str
    scope_snapshot: Any
    identity_binding: Any
    identity_record: Any
    evidence_snapshot: Any
    evidence_graph: EvidenceGraph
    now: datetime
    application_closure_digest: str
    structure_preclassification: Any | None
    structure_preclassification_evaluation: Any | None
    structure_reduction_plan: Any | None


class OpenDomainSIRAssemblyProvider(Protocol):
    """Trusted assembler; must apply any task-bound reduction plan to target Nmind nodes."""

    def build_context(self, build_input: OpenDomainSIRBuildInput) -> SIRV2AssemblyContext: ...
    def build_fragments(
        self, build_input: OpenDomainSIRBuildInput,
    ) -> tuple[DSLToSIRFragment, ...]: ...


class OpenDomainSIRBuilder:
    """Assemble and replay a candidate-bound, tenant-bound SIR/0.2 artifact."""

    def __init__(
        self, *, candidate_store: Any, identity_record_store: PSIdentityRecordStore,
        evidence_store: Any, tenant_context: Any, evidence_verifier: Any,
        revocation_verifier: Any, scope_resolver: Any,
        assembly_provider: OpenDomainSIRAssemblyProvider, context_cache_size: int = 128,
    ):
        for dependency, methods, code in (
            (candidate_store, ("get", "is_admissible"), "CANDIDATE_STORE"),
            (identity_record_store, ("get", "tenant_context"), "IDENTITY_STORE"),
            (evidence_store, ("snapshot",), "EVIDENCE_STORE"),
            (tenant_context, ("current",), "TENANT_CONTEXT"),
            (scope_resolver, ("resolve", "verify"), "SCOPE_RESOLVER"),
            (evidence_verifier, ("verify",), "EVIDENCE_VERIFIER"),
            (revocation_verifier, ("verify",), "REVOCATION_VERIFIER"),
            (assembly_provider, ("build_context", "build_fragments"), "ASSEMBLY_PROVIDER"),
        ):
            if any(not callable(getattr(dependency, method, None)) for method in methods):
                raise ValueError("OPEN_DOMAIN_SIR_" + code + "_INVALID")
        self.candidate_store = candidate_store
        self.identity_record_store = identity_record_store
        self.evidence_store = evidence_store
        self.tenant_context = tenant_context
        self.scope_resolver = scope_resolver
        self.evidence_verifier = evidence_verifier
        self.revocation_verifier = revocation_verifier
        if type(context_cache_size) is not int or not 1 <= context_cache_size <= 4096:
            raise ValueError("OPEN_DOMAIN_SIR_CONTEXT_CACHE_SIZE_INVALID")
        self.assembly_provider = assembly_provider
        self._context_cache_size = context_cache_size
        self._context_cache: OrderedDict[str, Mapping[str, Any]] = OrderedDict()
        self._context_cache_lock = RLock()

    @staticmethod
    def _result_time(result: OpenDomainRunResult) -> datetime:
        try:
            value = datetime.fromisoformat(result.completed_at.replace("Z", "+00:00"))
        except (AttributeError, TypeError, ValueError):
            raise ValueError("OPEN_DOMAIN_SIR_RESULT_TIME_INVALID") from None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("OPEN_DOMAIN_SIR_RESULT_TIME_INVALID")
        return value

    def _load_input(
        self, principal: Any, request: Any, result: OpenDomainRunResult,
        candidate_id: str,
    ) -> OpenDomainSIRBuildInput:
        tenant_ref = getattr(principal, "tenant_ref", "")
        if (
            not isinstance(tenant_ref, str) or not tenant_ref
            or self.tenant_context.current() != tenant_ref
            or self.identity_record_store.tenant_context() != tenant_ref
        ):
            raise PermissionError("OPEN_DOMAIN_SIR_TENANT_CONTEXT_MISMATCH")
        if (
            not isinstance(result, OpenDomainRunResult)
            or result.overall_status != "COMPLETED"
            or result.identity_lock_status != "LOCKED_WITHIN_SCOPE"
            or result.identity_revalidation_required
            or result.scope_reduction_required
            or result.request_id != getattr(request, "request_id", None)
            or result.claim_id != getattr(getattr(request, "claim", None), "claim_id", None)
            or result.scope_id != getattr(request, "scope_id", None)
            or not result.result_scope_digest or not result.evidence_snapshot_digest
            or not getattr(getattr(result, "application_closure", None), "deterministic_closed", False)
        ):
            raise ValueError("OPEN_DOMAIN_SIR_OPEN_DOMAIN_RESULT_NOT_ADMITTED")
        closure_digest = getattr(result.application_closure, "result_digest", "")
        if not isinstance(closure_digest, str) or len(closure_digest) != 64 or any(
            ch not in "0123456789abcdef" for ch in closure_digest
        ):
            raise ValueError("OPEN_DOMAIN_SIR_APPLICATION_CLOSURE_DIGEST_INVALID")
        matches = [item for item in result.candidates if item.candidate_id == candidate_id]
        if len(matches) != 1 or not matches[0].admissible:
            raise ValueError("OPEN_DOMAIN_SIR_CANDIDATE_RESULT_NOT_ADMISSIBLE")
        candidate_record = self.candidate_store.get(candidate_id)
        if candidate_record is None:
            raise ValueError("OPEN_DOMAIN_SIR_CANDIDATE_STORE_RECORD_MISSING")
        if candidate_record.candidate.candidate_id != candidate_id:
            raise ValueError("OPEN_DOMAIN_SIR_CANDIDATE_STORE_ID_MISMATCH")
        if candidate_record.claim_id != result.claim_id:
            raise ValueError("OPEN_DOMAIN_SIR_CANDIDATE_STORE_CLAIM_MISMATCH")
        if (
            candidate_record.scope_id != result.scope_id
            or candidate_record.candidate.scope_id != result.scope_id
        ):
            raise ValueError("OPEN_DOMAIN_SIR_CANDIDATE_STORE_SCOPE_MISMATCH")
        if candidate_record.candidate.scope_digest != result.result_scope_digest:
            raise ValueError("OPEN_DOMAIN_SIR_CANDIDATE_STORE_SCOPE_DIGEST_MISMATCH")
        if candidate_record.state is not CandidateState.VALIDATED_WITHIN_SCOPE:
            raise ValueError("OPEN_DOMAIN_SIR_CANDIDATE_STORE_STATE_NOT_ADMISSIBLE")
        if candidate_record.formal_status is not CheckStatus.PASS:
            raise ValueError("OPEN_DOMAIN_SIR_CANDIDATE_STORE_FORMAL_STATUS_NOT_PASS")
        if candidate_record.evidence_value is not FourValue.TRUE:
            raise ValueError("OPEN_DOMAIN_SIR_CANDIDATE_STORE_EVIDENCE_NOT_TRUE")
        if not self.candidate_store.is_admissible(
            candidate_id, now=self._result_time(result),
        ):
            raise ValueError("OPEN_DOMAIN_SIR_CANDIDATE_STORE_ADMISSIBILITY_EXPIRED")
        candidate_digest = digest(asdict(candidate_record.candidate))
        target_structure_ref = getattr(
            getattr(request, "claim", None), "subject_ref", "",
        )
        candidate_target_ref = candidate_record.candidate.payload.get("target_structure_ref")
        if candidate_target_ref and candidate_target_ref != target_structure_ref:
            raise ValueError("OPEN_DOMAIN_SIR_CANDIDATE_TARGET_BINDING_INVALID")
        bindings = [
            item for item in result.identity_bindings
            if item.target_structure_ref == target_structure_ref
        ]
        if len(bindings) != 1:
            raise ValueError("OPEN_DOMAIN_SIR_P_ID_BINDING_NOT_UNIQUE")
        binding = bindings[0]
        if (
            binding.validate()
            or result.identity_lock_status != "LOCKED_WITHIN_SCOPE"
        ):
            raise ValueError("OPEN_DOMAIN_SIR_P_ID_SCOPE_BINDING_INVALID")
        identity_record = self.identity_record_store.get(binding.receipt_ref)
        if (
            identity_record is None or identity_record.validate()
            or identity_record.tenant_ref != tenant_ref
        ):
            raise ValueError("OPEN_DOMAIN_SIR_P_ID_RECORD_UNAVAILABLE")
        receipt = identity_record.receipt
        if (
            receipt.tenant_ref != tenant_ref
            or receipt.receipt_ref != binding.receipt_ref
            or receipt.certificate_ref != binding.certificate_ref
            or receipt.certificate_digest != binding.certificate_digest
            or receipt.target_structure_ref != binding.target_structure_ref
            or receipt.identity_contract_ref != binding.identity_contract_ref
            or receipt.scope_id != result.scope_id
            or receipt.scope_digest != binding.scope_digest
        ):
            raise ValueError("OPEN_DOMAIN_SIR_P_ID_RECORD_BINDING_INVALID")
        instant = self._result_time(result)
        scope_snapshot = self.scope_resolver.resolve(principal, request, now=instant)
        if self.scope_resolver.verify(scope_snapshot, principal, now=instant) is not True:
            raise ValueError("OPEN_DOMAIN_SIR_SCOPE_SNAPSHOT_UNVERIFIED")
        structure_preclassification = getattr(scope_snapshot, "structure_preclassification", None)
        structure_preclassification_evaluation = getattr(
            result.application_closure, "structure_preclassification_evaluation", None,
        )
        structure_reduction_plan = None
        if structure_preclassification is not None:
            from .structure_preclassification import (
                StructurePreclassificationEvaluationResult,
                StructurePreclassificationEvaluationStatus,
            )
            expected_plan = structure_preclassification.derive_plan()
            if (
                not isinstance(structure_preclassification_evaluation, StructurePreclassificationEvaluationResult)
                or structure_preclassification_evaluation.status
                    is not StructurePreclassificationEvaluationStatus.DETERMINATE
                or not structure_preclassification_evaluation.deterministic_closed
                or structure_preclassification_evaluation.preclassification_digest
                    != structure_preclassification.preclassification_digest
                or expected_plan is None
                or structure_preclassification_evaluation.plan != expected_plan
            ):
                raise ValueError("OPEN_DOMAIN_SIR_STRUCTURE_REDUCTION_PLAN_NOT_DETERMINATE")
            structure_reduction_plan = expected_plan
        elif structure_preclassification_evaluation is not None:
            raise ValueError("OPEN_DOMAIN_SIR_UNBOUND_STRUCTURE_PRECLASSIFICATION_EVALUATION")
        if (
            scope_snapshot.tenant_ref != tenant_ref
            or scope_snapshot.scope_id != result.scope_id
            or scope_snapshot.scope_digest != result.result_scope_digest
            or scope_snapshot.claim_ref != result.claim_id
            or receipt.semantic_version != scope_snapshot.semantic_domain.semantic_version
            or receipt.scope_evidence_snapshot_digest != scope_snapshot.evidence_domain.snapshot_digest
        ):
            raise ValueError("OPEN_DOMAIN_SIR_SCOPE_SNAPSHOT_BINDING_INVALID")
        self._validate_relation_gate_binding(scope_snapshot, result)
        evidence_claim_refs = tuple(scope_snapshot.evidence_domain.claim_refs)
        evidence_refs = tuple(sorted({
            entry.evidence_ref for entry in scope_snapshot.evidence_domain.entries
            if entry.evidence_ref
        }))
        if (
            not evidence_claim_refs or result.claim_id not in evidence_claim_refs
            or not evidence_refs
        ):
            raise ValueError("OPEN_DOMAIN_SIR_SCOPE_EVIDENCE_CLAIMS_INVALID")
        # The run binds the complete tenant evidence-store snapshot. The graph
        # is a scope-local projection of that snapshot, not a competing snapshot.
        snapshot = self.evidence_store.snapshot(now=instant)
        if (
            getattr(snapshot, "tenant_ref", None) != tenant_ref
            or snapshot.snapshot_digest != result.evidence_snapshot_digest
        ):
            raise ValueError("OPEN_DOMAIN_SIR_EVIDENCE_SNAPSHOT_BINDING_INVALID")
        claim_ref_set = set(evidence_claim_refs)
        evidence_ref_set = set(evidence_refs)
        scope_claims = tuple(
            item for item in snapshot.claims if item.claim_id in claim_ref_set
        )
        scope_records = tuple(
            item for item in snapshot.records if item.evidence_id in evidence_ref_set
        )
        scope_receipts = tuple(
            item for item in snapshot.verification_receipts
            if item.evidence_id in evidence_ref_set
        )
        scope_revocations = tuple(
            item for item in snapshot.revocation_receipts
            if item.evidence_id in evidence_ref_set
        )
        if (
            {item.claim_id for item in scope_claims} != claim_ref_set
            or {item.evidence_id for item in scope_records} != evidence_ref_set
            or {item.evidence_id for item in scope_receipts} != evidence_ref_set
            or any(item.scope_id != result.scope_id for item in scope_claims)
            or any(item.scope_id != result.scope_id for item in scope_records)
        ):
            raise ValueError("OPEN_DOMAIN_SIR_SCOPE_EVIDENCE_SNAPSHOT_INCOMPLETE")
        graph = EvidenceGraph(
            scope_claims, scope_records,
            verification_receipts=scope_receipts,
            revocation_receipts=scope_revocations,
            verifier=self.evidence_verifier,
            revocation_verifier=self.revocation_verifier,
            source_snapshot_digest=snapshot.snapshot_digest,
            source_tenant_ref=snapshot.tenant_ref,
        )
        if (
            graph.source_snapshot_digest != snapshot.snapshot_digest
            or graph.source_tenant_ref != tenant_ref
            or any(
                not graph.verify_record(evidence_ref, result.scope_id, now=instant)
                for evidence_ref in evidence_refs
            )
        ):
            raise ValueError("OPEN_DOMAIN_SIR_EVIDENCE_GRAPH_DIGEST_MISMATCH")
        return OpenDomainSIRBuildInput(
            principal, request, result, candidate_id, candidate_record,
            candidate_digest, scope_snapshot, binding, identity_record, snapshot, graph, instant,
            closure_digest, structure_preclassification,
            structure_preclassification_evaluation, structure_reduction_plan,
        )

    @staticmethod
    def _validate_reduction_plan_binding(
        context: SIRV2AssemblyContext, build_input: OpenDomainSIRBuildInput,
    ) -> None:
        plan = build_input.structure_reduction_plan
        if plan is None:
            return
        target_ref = build_input.scope_snapshot.target_ref
        if target_ref not in plan.structure_refs:
            raise ValueError("OPEN_DOMAIN_SIR_REDUCTION_PLAN_TARGET_NOT_PARTICIPANT")
        target_nodes = tuple(
            node for node in context.think_graph.nodes
            if getattr(getattr(node, "target_contract", None), "target_ref", None) == target_ref
        )
        if not target_nodes:
            raise ValueError("OPEN_DOMAIN_SIR_REDUCTION_PLAN_TARGET_NMIND_MISSING")
        plan_branches = {item.value for item in plan.branches}
        has_non_decisional = "NON_DECISIONAL_M1_M2" in plan_branches
        has_temporary = "TEMPORARY_LOCAL_ONTOLOGY" in plan_branches
        has_multi = bool({"MULTI_STRUCTURE_SERIAL", "MULTI_STRUCTURE_SYNCHRONOUS"} & plan_branches)
        has_binary_opposition = "CLOSED_BINARY_DUAL_CORE" in plan_branches
        has_paradox = "PARADOX_CONFLICT" in plan_branches
        protocol_non_decisional = (
            getattr(getattr(plan, "logic_protocol_mode", None), "value", "") == "NON_DECISIONAL"
        )
        if (
            has_paradox
            or protocol_non_decisional is not has_non_decisional
            or (
                has_non_decisional
                and (has_temporary or has_multi or has_binary_opposition)
            )
        ):
            raise ValueError("OPEN_DOMAIN_SIR_REDUCTION_PLAN_BRANCH_UNSUPPORTED")
        if has_non_decisional:
            expected_branches = {"NON_DECISIONAL"}
            expected_primary_branch = "NON_DECISIONAL"
        else:
            expected_branches = set()
            if has_temporary:
                expected_branches.add("TEMPORARY_LOCAL_ONTOLOGY")
            if has_multi:
                expected_branches.add("MULTI_STRUCTURE")
            if not expected_branches:
                expected_branches.add("STANDARD")
            expected_primary_branch = (
                "TEMPORARY_LOCAL_ONTOLOGY" if has_temporary
                else "MULTI_STRUCTURE" if has_multi
                else "STANDARD"
            )
        for node in target_nodes:
            events = tuple(
                event for event in node.trace
                if isinstance(event, Mapping)
                and event.get("event") == "STRUCTURE_REDUCTION_BRANCH_BINDING"
            )
            if len(events) != 1:
                raise ValueError("OPEN_DOMAIN_SIR_REDUCTION_PLAN_BINDING_TRACE_MISSING_OR_DUPLICATE")
            event = events[0]
            binding_digest = event.get("binding_digest")
            branches = event.get("branch_decisions")
            if (
                event.get("preclassification_digest") != plan.preclassification_digest
                or event.get("plan_digest") != plan.plan_digest
                or event.get("scope_id") != build_input.result.scope_id
                or event.get("primary_branch") != expected_primary_branch
                or not isinstance(branches, tuple)
                or set(branches) != expected_branches
                or not isinstance(binding_digest, str) or len(binding_digest) != 64
                or any(ch not in "0123456789abcdef" for ch in binding_digest)
                or getattr(node, "meta_logic", None) is None
            ):
                raise ValueError("OPEN_DOMAIN_SIR_REDUCTION_PLAN_BINDING_TRACE_INVALID")
            meta = node.meta_logic
            protocol_mode = getattr(getattr(meta, "protocol_mode", None), "value", "")
            non_decisional = getattr(getattr(plan, "logic_protocol_mode", None), "value", "") == "NON_DECISIONAL"
            expected_protocol = (
                "NON_JUDGMENTAL_SINGLE_STRUCTURE" if non_decisional else "CLASSICAL_BIVALENT"
            )
            expected_special_ref = (
                "NON_DECISIONAL_SINGLE_STRUCTURE_ADAPTATION:" + build_input.result.scope_id
                if non_decisional else ""
            )
            if (
                protocol_mode != expected_protocol
                or meta.special_branch_ref != expected_special_ref
                or meta.target_identity_only is not non_decisional
                or meta.requires_complement_exhaustiveness is non_decisional
                or meta.protocol_switch_anchored is not non_decisional
                or meta.protocol_switch_scope_ref != (
                    build_input.result.scope_id if non_decisional else ""
                )
                or getattr(getattr(meta, "m1_identity", None), "value", "")
                    != "PASS"
                or getattr(getattr(meta, "m2_noncontradiction", None), "value", "")
                    != "PASS"
                or getattr(getattr(meta, "m3_identity_check", None), "value", "")
                    != "PASS"
                or getattr(getattr(meta, "m3_complement_exhaustiveness", None), "value", "")
                    != ("UNKNOWN" if non_decisional else "PASS")
            ):
                raise ValueError("OPEN_DOMAIN_SIR_REDUCTION_PLAN_META_LOGIC_BINDING_INVALID")

    @staticmethod
    def _validate_relation_gate_binding(
        scope_snapshot: Any, result: OpenDomainRunResult,
    ) -> None:
        """Do not hand an unresolved relation-gated run into SIR compilation."""
        constraints = getattr(scope_snapshot, "relation_constraints", ())
        if not constraints:
            return
        if result.relation_value != "TRUE":
            raise ValueError("OPEN_DOMAIN_SIR_RELATION_GATE_NOT_SATISFIED")
        for name in ("relation_graph_digest", "relation_evaluation_digest"):
            value = getattr(result, name, "")
            if (
                not isinstance(value, str) or len(value) != 64
                or any(ch not in "0123456789abcdef" for ch in value)
            ):
                raise ValueError("OPEN_DOMAIN_SIR_RELATION_GATE_BINDING_INVALID")

    @staticmethod
    def _validate_context(
        context: SIRV2AssemblyContext, build_input: OpenDomainSIRBuildInput,
    ) -> None:
        result = build_input.result
        binding = build_input.identity_binding
        expected_context_ref = "open-domain-scope-sha256:" + result.result_scope_digest
        if (
            not isinstance(context, SIRV2AssemblyContext)
            or context.scope_id != result.scope_id
            or context.target_structure_ref != binding.target_structure_ref
            or context.identity_contract_ref != binding.identity_contract_ref
            or context.evidence_snapshot_digest != result.evidence_snapshot_digest
            or context.evidence_graph is not build_input.evidence_graph
            or context.evidence_graph_ref != (
                "evidence-graph-sha256:" + build_input.evidence_graph.snapshot_digest
            )
            or context.evidence_snapshot_ref != (
                "evidence-snapshot-sha256:" + build_input.evidence_snapshot.snapshot_digest
            )
            or context.application_closure_digest not in ("", build_input.application_closure_digest)
            or context.anchor.scope_id != result.scope_id
            or context.anchor.version != context.target_structure_version
            or context.anchor.precision != context.precision
            or context.anchor.reference_ref != binding.target_structure_ref
            or context.anchor.context_ref != expected_context_ref
            or context.anchor.status is not FourValue.TRUE
            or not set(context.anchor.positive_evidence_refs).issubset(
                set(build_input.evidence_graph.records)
            )
            or not context.anchor.positive_evidence_refs
            or context.now != build_input.now
        ):
            raise ValueError("OPEN_DOMAIN_SIR_ASSEMBLY_CONTEXT_BINDING_INVALID")
        OpenDomainSIRBuilder._validate_reduction_plan_binding(context, build_input)

    def _assemble(
        self, principal: Any, request: Any, result: OpenDomainRunResult,
        candidate_id: str,
    ) -> tuple[SIRModuleV2, OpenDomainSIRBuildInput, Mapping[str, Any]]:
        build_input = self._load_input(principal, request, result, candidate_id)
        context = self.assembly_provider.build_context(build_input)
        self._validate_context(context, build_input)
        context = replace(context, application_closure_digest=build_input.application_closure_digest)
        fragments = self.assembly_provider.build_fragments(build_input)
        if not isinstance(fragments, tuple) or len(fragments) < 2:
            raise ValueError("OPEN_DOMAIN_SIR_FRAGMENTS_INVALID")
        evidence_refs = set(build_input.evidence_graph.records)
        for fragment in fragments:
            if validate_dsl_to_sir_fragment(fragment):
                raise ValueError("OPEN_DOMAIN_SIR_DSL_FRAGMENT_INVALID")
            if (
                fragment.constraint.scope_id != result.scope_id
                or not set(fragment.constraint.evidence_refs).issubset(evidence_refs)
                or fragment.source_map.source_ref != candidate_id
                or fragment.source_map.content_hash != build_input.candidate_digest
                or fragment.source_map.target_ref != fragment.constraint.constraint_id
                or any(item.scope_id != result.scope_id for item in fragment.proof_obligations)
            ):
                raise ValueError("OPEN_DOMAIN_SIR_FRAGMENT_BINDING_INVALID")
        kinds = {item.constraint.kind.value for item in fragments}
        required_kinds = {"P_ID", "P_TASK", "P_EXEC"}
        if not required_kinds.issubset(kinds):
            missing = ",".join(sorted(required_kinds - kinds))
            raise ValueError(f"OPEN_DOMAIN_SIR_REQUIRED_CONSTRAINT_KINDS_MISSING:{missing}")
        identity_constraints = tuple(
            item.constraint for item in fragments
            if item.constraint.kind.value == "P_ID"
        )
        task_constraints = tuple(
            item.constraint for item in fragments
            if item.constraint.kind.value == "P_TASK"
        )
        execution_constraints = tuple(
            item.constraint for item in fragments
            if item.constraint.kind.value == "P_EXEC"
        )
        if any(
            item.owner_ref != build_input.identity_binding.target_structure_ref
            for item in identity_constraints
        ):
            raise ValueError("OPEN_DOMAIN_SIR_P_ID_TARGET_BINDING_INVALID")
        if any(
            item.owner_ref != result.claim_id
            for item in task_constraints
        ):
            raise ValueError("OPEN_DOMAIN_SIR_P_TASK_GOAL_BINDING_INVALID")
        operation_refs = {
            node.operation.operation_id for node in context.think_graph.nodes
        }
        if not operation_refs or any(
            item.owner_ref not in operation_refs
            for item in execution_constraints
        ):
            raise ValueError("OPEN_DOMAIN_SIR_P_EXEC_OPERATION_BINDING_INVALID")
        artifact = assemble_sir_v2(fragments, context)
        if not artifact.validation.valid or not artifact.validation.admissible:
            raise ValueError(
                "OPEN_DOMAIN_SIR_NOT_ADMISSIBLE:"
                + ",".join(artifact.validation.issues + artifact.validation.unresolved)
            )
        sir = artifact.sir
        binding = build_input.identity_binding
        if (
            sir.scope_id != result.scope_id
            or sir.target_structure_ref != binding.target_structure_ref
            or sir.identity_contract_ref != binding.identity_contract_ref
            or sir.evidence_snapshot_digest != result.evidence_snapshot_digest
            or sir.application_closure_digest != build_input.application_closure_digest
            or sir.anchor.context_ref != (
                "open-domain-scope-sha256:" + result.result_scope_digest
            )
            or candidate_id not in sir.source_refs
            or not any(
                item.source_ref == candidate_id
                and item.content_hash == build_input.candidate_digest
                for item in sir.source_map
            )
        ):
            raise ValueError("OPEN_DOMAIN_SIR_ASSEMBLY_OUTPUT_BINDING_INVALID")
        validation_context = {
            "schema_registry": context.schema_registry,
            "evidence_graph": context.evidence_graph,
            "evidence_graph_ref": context.evidence_graph_ref,
            "evidence_snapshot_ref": context.evidence_snapshot_ref,
            "evidence_snapshot_digest": context.evidence_snapshot_digest,
            "operation_registry": context.operation_registry,
            "plan_context_resolver": context.plan_context_resolver,
            "now": context.now,
        }
        sir_hash = sir_v2_hash(sir)
        with self._context_cache_lock:
            self._context_cache[sir_hash] = dict(validation_context)
            self._context_cache.move_to_end(sir_hash)
            while len(self._context_cache) > self._context_cache_size:
                self._context_cache.popitem(last=False)
        return sir, build_input, validation_context

    def validation_context_for(self, sir: SIRModuleV2) -> Mapping[str, Any]:
        if not isinstance(sir, SIRModuleV2):
            raise TypeError("OPEN_DOMAIN_SIR_VALIDATION_CONTEXT_SIR_REQUIRED")
        key = sir_v2_hash(sir)
        with self._context_cache_lock:
            context = self._context_cache.get(key)
            if context is None:
                raise ValueError("OPEN_DOMAIN_SIR_VALIDATION_CONTEXT_NOT_CACHED")
            self._context_cache.move_to_end(key)
            return dict(context)

    def discard_validation_context(self, sir: SIRModuleV2) -> None:
        if not isinstance(sir, SIRModuleV2):
            return
        with self._context_cache_lock:
            self._context_cache.pop(sir_v2_hash(sir), None)

    def build(
        self, principal: Any, request: Any, result: OpenDomainRunResult,
        candidate_id: str,
    ) -> SIRModuleV2:
        sir, _, _ = self._assemble(principal, request, result, candidate_id)
        return sir

    def verify(
        self, sir: SIRModuleV2, principal: Any, request: Any,
        result: OpenDomainRunResult, candidate_id: str,
    ) -> bool:
        try:
            rebuilt, _, context = self._assemble(principal, request, result, candidate_id)
            from .sir_v2 import validate_sir_v2
            validation = validate_sir_v2(sir, context=context)
            return (
                sir_v2_hash(sir) == sir_v2_hash(rebuilt)
                and validation.valid and validation.admissible
                and sir == rebuilt
            )
        except Exception:
            return False
