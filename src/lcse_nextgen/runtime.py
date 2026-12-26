"""Fail-closed structural operation proposal runtime.

This layer performs formal orchestration and independent checking only.
Semantic extraction/generation remains behind explicit adapters; this module
never grants capabilities or executes external side effects.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Protocol, Mapping, Any
from datetime import datetime, timezone

from .eag_ps import digest
from .kernel import OperationValidation, validate_nmind
from .operations import OperationResolutionStatus
from .model import (
    CheckStatus, ConstraintContext, FourValue, IdentityChangePolicy, MetaLogicContext,
    Nmind, OperationContract, PostconditionWitness, ReadbackContract,
    RelationAssertion, StructureSnapshot, TargetStructureContract, Verdict,
)


@dataclass(frozen=True)
class OperationRequest:
    nmind_id: str
    inputs: tuple[StructureSnapshot, ...]
    operation: OperationContract
    target_contract: TargetStructureContract
    requested_identity_policy: IdentityChangePolicy
    evidence_refs: tuple[str, ...]
    semantic_candidate_refs: tuple[str, ...] = ()
    trace: tuple[Mapping[str, Any], ...] = ()
    structure_preclassification: Any | None = None
    structure_preclassification_evaluation: Any | None = None
    reduction_anchor: Any | None = None


@dataclass(frozen=True)
class DomainProposal:
    candidate_outputs: tuple[StructureSnapshot, ...]
    domain_rule_status: CheckStatus
    relation_status: CheckStatus
    precondition_status: CheckStatus
    postcondition_status: CheckStatus
    relations: tuple[RelationAssertion, ...] = ()
    postcondition_witnesses: tuple[PostconditionWitness, ...] = ()
    readback_contract: ReadbackContract | None = None
    postcondition_contract_required: bool = False


class DomainOperationService(Protocol):
    def propose(self, request: OperationRequest) -> DomainProposal: ...


class MetaLogicService(Protocol):
    def evaluate(self, request: OperationRequest, proposal: DomainProposal) -> MetaLogicContext: ...


class ConstraintService(Protocol):
    def evaluate(self, request: OperationRequest) -> ConstraintContext: ...


class EvidenceService(Protocol):
    def aggregate(self, evidence_refs: tuple[str, ...], scope_id: str) -> FourValue: ...


class IndependentChecker(Protocol):
    def verify(self, nmind: Nmind) -> OperationValidation: ...


@dataclass(frozen=True)
class RuntimeResult:
    primary: OperationValidation
    independent: OperationValidation | None
    checker_agreement: bool
    executable: bool = False
    authorization: str = "NOT_GRANTED"
    errors: tuple[str, ...] = ()
    trace: tuple[Mapping[str, Any], ...] = ()
    result_digest: str = ""
    readback_status: str = "NOT_REQUESTED"
    readback_contract_ref: str = ""

    @property
    def accepted_candidate(self) -> bool:
        return (
            not self.errors
            and self.checker_agreement
            and self.primary.verdict is Verdict.ACCEPT_CANDIDATE
            and self.independent is not None
            and self.independent.verdict is Verdict.ACCEPT_CANDIDATE
        )


class StructuralRuntime:
    """Coordinate adapters, build one Nmind proof object, and compare independent checkers."""

    def __init__(self, *, domain: DomainOperationService, meta_logic: MetaLogicService,
                 constraints: ConstraintService, evidence: EvidenceService,
                 operation_registry: Any = None,
                 independent_checker: IndependentChecker | None = None):
        self.domain = domain
        self.meta_logic = meta_logic
        self.constraints = constraints
        self.evidence = evidence
        self.operation_registry = operation_registry
        if independent_checker is None:
            from .checker import IndependentStructuralChecker
            independent_checker = IndependentStructuralChecker()
        self.independent_checker = independent_checker

    @staticmethod
    def _invalid_request(request: Any) -> tuple[str, ...]:
        try:
            return StructuralRuntime._check_request(request)
        except Exception:
            return ("RUNTIME_REQUEST_MALFORMED",)

    @staticmethod
    def _check_request(request: Any) -> tuple[str, ...]:
        if not isinstance(request, OperationRequest):
            return ("RUNTIME_REQUEST_TYPE_INVALID",)
        op = request.operation
        target = request.target_contract
        if not isinstance(op, OperationContract) or not isinstance(target, TargetStructureContract):
            return ("RUNTIME_OPERATION_OR_TARGET_CONTRACT_INVALID",)
        if not all(isinstance(x, str) and x.strip() for x in (request.nmind_id, op.operation_id,
            op.semantic_version, op.scope_id, target.target_ref, target.intent_ref,
            target.method_path_ref, target.completion_contract_ref, target.scope_id)):
            return ("RUNTIME_REQUIRED_REFERENCE_MISSING",)
        if (not isinstance(op.input_types, tuple) or any(not isinstance(x,str) or not x.strip() for x in op.input_types)
            or not isinstance(op.allowed_identity_policies, tuple)
            or any(not isinstance(x,IdentityChangePolicy) for x in op.allowed_identity_policies)):
            return ("RUNTIME_OPERATION_CONTRACT_INVALID",)
        if (not isinstance(op.precondition_ids, tuple) or not isinstance(op.postcondition_ids, tuple)
            or any(not isinstance(x,str) or not x.strip() for x in op.precondition_ids + op.postcondition_ids)):
            return ("RUNTIME_OPERATION_CONDITION_CONTRACT_INVALID",)
        if any(not isinstance(x,Mapping) for x in request.trace):
            return ("RUNTIME_TRACE_INVALID",)
        reduction_context = (
            request.structure_preclassification,
            request.structure_preclassification_evaluation,
            request.reduction_anchor,
        )
        if any(item is not None for item in reduction_context):
            if not all(item is not None for item in reduction_context):
                return ("RUNTIME_STRUCTURE_REDUCTION_CONTEXT_INCOMPLETE",)
            from .locality import ReductionAnchor
            from .structure_preclassification import (
                StructurePreclassification, StructurePreclassificationEvaluationResult,
                StructurePreclassificationEvaluationStatus,
            )
            preclassification, evaluation, anchor = reduction_context
            if (
                not isinstance(preclassification, StructurePreclassification)
                or not isinstance(evaluation, StructurePreclassificationEvaluationResult)
                or not isinstance(anchor, ReductionAnchor)
            ):
                return ("RUNTIME_STRUCTURE_REDUCTION_CONTEXT_TYPE_INVALID",)
            if preclassification.validate():
                return ("RUNTIME_STRUCTURE_REDUCTION_PRECLASSIFICATION_INVALID",)
            if (
                preclassification.scope_id != op.scope_id
                or preclassification.scope_id != target.scope_id
                or anchor.scope_id != op.scope_id
                or anchor.target_ref != target.target_ref
                or target.target_ref not in preclassification.structure_refs
            ):
                return ("RUNTIME_STRUCTURE_REDUCTION_SCOPE_OR_TARGET_MISMATCH",)
            if evaluation.status is not StructurePreclassificationEvaluationStatus.DETERMINATE:
                return ("RUNTIME_STRUCTURE_REDUCTION_PLAN_NOT_DETERMINATE",)
            if (
                evaluation.preclassification_digest != preclassification.preclassification_digest
                or evaluation.plan is None
                or evaluation.plan.preclassification_digest != preclassification.preclassification_digest
                or len(evaluation.result_digest) != 64
                or len(evaluation.plan.plan_digest) != 64
            ):
                return ("RUNTIME_STRUCTURE_REDUCTION_PLAN_DIGEST_MISMATCH",)
        if not isinstance(target.required_conditions, tuple) or not target.required_conditions or any(
            not isinstance(x,str) or not x.strip() for x in target.required_conditions
        ):
            return ("RUNTIME_TARGET_CONDITIONS_REQUIRED",)
        if not isinstance(request.inputs, tuple) or not request.inputs:
            return ("RUNTIME_INPUT_STRUCTURES_REQUIRED",)
        if any(not isinstance(x, StructureSnapshot) or
            not all(isinstance(getattr(x.ref, name, None), str) and getattr(x.ref, name).strip()
                for name in ("structure_id","structure_type","scope_id")) or
            type(getattr(x.ref,"version",None)) is not int or x.ref.version < 1
            for x in request.inputs):
            return ("RUNTIME_INPUT_STRUCTURE_TYPE_INVALID",)
        if not isinstance(request.evidence_refs, tuple) or any(
            not isinstance(x, str) or not x.strip() for x in request.evidence_refs
        ) or len(set(request.evidence_refs)) != len(request.evidence_refs):
            return ("RUNTIME_EVIDENCE_REFERENCES_INVALID",)
        if not isinstance(request.semantic_candidate_refs, tuple) or any(
            not isinstance(x, str) or not x.strip() for x in request.semantic_candidate_refs
        ):
            return ("RUNTIME_SEMANTIC_CANDIDATE_REFERENCES_INVALID",)
        if not isinstance(request.requested_identity_policy, IdentityChangePolicy):
            return ("RUNTIME_IDENTITY_POLICY_INVALID",)
        if request.requested_identity_policy not in op.allowed_identity_policies:
            return ("RUNTIME_IDENTITY_POLICY_NOT_ALLOWED",)
        if op.scope_id != target.scope_id or any(x.ref.scope_id != op.scope_id for x in request.inputs):
            return ("RUNTIME_SCOPE_MISMATCH",)
        if tuple(x.ref.structure_type for x in request.inputs) != op.input_types:
            return ("RUNTIME_INPUT_TYPE_CONTRACT_MISMATCH",)
        if any(type(x.ref.version) is not int or x.ref.version < 1 for x in request.inputs):
            return ("RUNTIME_INPUT_VERSION_INVALID",)
        return ()

    @staticmethod
    def _failed_validation(request: Any, issue: str, *, unresolved: bool = False) -> OperationValidation:
        op = getattr(request, "operation", None)
        return OperationValidation(
            Verdict.UNRESOLVED if unresolved else Verdict.REJECTED,
            () if unresolved else (issue,),
            (issue,) if unresolved else (),
            (), (), getattr(op, "scope_id", ""), getattr(op, "semantic_version", ""),
        )

    def evaluate(self, request: OperationRequest, *, now: datetime | None = None) -> RuntimeResult:
        timestamp = now or datetime.now(timezone.utc)
        if not isinstance(timestamp, datetime) or timestamp.tzinfo is None:
            validation = self._failed_validation(request, "RUNTIME_CLOCK_INVALID")
            return RuntimeResult(validation, None, False, errors=("RUNTIME_CLOCK_INVALID",))
        issues = self._invalid_request(request)
        if issues:
            issue = issues[0]
            evaluation = getattr(request, "structure_preclassification_evaluation", None)
            status_value = getattr(getattr(evaluation, "status", None), "value",
                                   getattr(evaluation, "status", None))
            if issue == "RUNTIME_STRUCTURE_REDUCTION_PLAN_NOT_DETERMINATE" and status_value == "CONFLICT":
                validation = OperationValidation(
                    Verdict.UNRESOLVED, (), (), (issue,), (),
                    getattr(getattr(request, "operation", None), "scope_id", ""),
                    getattr(getattr(request, "operation", None), "semantic_version", ""),
                )
            else:
                unresolved = (
                    issue == "RUNTIME_STRUCTURE_REDUCTION_PLAN_NOT_DETERMINATE"
                    and status_value in {"UNKNOWN", "UNSUPPORTED"}
                )
                validation = self._failed_validation(request, issue, unresolved=unresolved)
            return RuntimeResult(validation, None, False, errors=issues)

        trace: list[Mapping[str, Any]] = []
        if self.operation_registry is None:
            validation = self._failed_validation(request, "RUNTIME_OPERATION_REGISTRY_REQUIRED", unresolved=True)
            return RuntimeResult(validation, None, False, errors=("RUNTIME_OPERATION_REGISTRY_REQUIRED",))
        try:
            operation_resolution = self.operation_registry.resolve(
                request.operation.operation_id, request.operation.semantic_version,
                request.operation.scope_id, now=timestamp)
            if getattr(operation_resolution, "status", None) is not OperationResolutionStatus.ACCEPTED:
                issue = getattr(operation_resolution, "reason", "") or "RUNTIME_OPERATION_DEFINITION_NOT_RESOLVED"
                validation = self._failed_validation(request, issue,
                    unresolved=getattr(operation_resolution, "status", None) is OperationResolutionStatus.UNRESOLVED)
                trace.append({"stage":"OPERATION_REGISTRY_RESOLUTION","status":getattr(
                    getattr(operation_resolution,"status",None),"value","INVALID"),"reason":issue})
                return RuntimeResult(validation, None, False, errors=(issue,), trace=tuple(trace))
            if operation_resolution.record is None or operation_resolution.record.operation != request.operation:
                validation = self._failed_validation(request, "RUNTIME_OPERATION_CONTRACT_MISMATCH")
                return RuntimeResult(validation, None, False,
                    errors=("RUNTIME_OPERATION_CONTRACT_MISMATCH",),
                    trace=({"stage":"OPERATION_REGISTRY_RESOLUTION","status":"CONTRACT_MISMATCH"},))
            operation_snapshot_digest = operation_resolution.snapshot_digest
            trace.append({"stage":"OPERATION_REGISTRY_RESOLUTION","status":"ACCEPTED",
                "snapshot_digest":operation_snapshot_digest})
            proposal = self.domain.propose(request)
            if not isinstance(proposal, DomainProposal):
                raise TypeError("RUNTIME_DOMAIN_PROPOSAL_TYPE_INVALID")
            if not isinstance(proposal.candidate_outputs, tuple) or any(
                not isinstance(x, StructureSnapshot) for x in proposal.candidate_outputs
            ):
                raise TypeError("RUNTIME_DOMAIN_OUTPUTS_INVALID")
            if not isinstance(proposal.relations, tuple) or any(
                not isinstance(x, RelationAssertion) for x in proposal.relations
            ):
                raise TypeError("RUNTIME_DOMAIN_RELATIONS_INVALID")
            if any(not isinstance(x, CheckStatus) for x in (
                proposal.domain_rule_status, proposal.relation_status,
                proposal.precondition_status, proposal.postcondition_status
            )):
                raise TypeError("RUNTIME_DOMAIN_STATUS_INVALID")
            if (
                not isinstance(proposal.postcondition_witnesses, tuple)
                or any(not isinstance(x, PostconditionWitness) for x in proposal.postcondition_witnesses)
                or (
                    proposal.readback_contract is not None
                    and not isinstance(proposal.readback_contract, ReadbackContract)
                )
                or type(proposal.postcondition_contract_required) is not bool
            ):
                raise TypeError("RUNTIME_POSTCONDITION_OR_READBACK_CONTRACT_INVALID")
            trace.append({"stage": "DOMAIN_PROPOSAL", "status": "RETURNED",
                "output_count": len(proposal.candidate_outputs)})
            if (
                proposal.postcondition_contract_required
                or proposal.postcondition_witnesses
                or proposal.readback_contract is not None
            ):
                trace.append({
                    "stage": "POSTCONDITION_WITNESS_BINDING",
                    "status": "PROVIDED" if proposal.postcondition_witnesses else "MISSING",
                    "witness_count": len(proposal.postcondition_witnesses),
                })

            meta = self.meta_logic.evaluate(request, proposal)
            if not isinstance(meta, MetaLogicContext):
                raise TypeError("RUNTIME_META_LOGIC_CONTEXT_INVALID")
            trace.append({"stage": "UNIFIED_META_LOGIC", "status": "RETURNED"})

            constraints = self.constraints.evaluate(request)
            if not isinstance(constraints, ConstraintContext):
                raise TypeError("RUNTIME_CONSTRAINT_CONTEXT_INVALID")
            trace.append({"stage": "CONSTRAINT_EVALUATION", "status": "RETURNED"})

            evidence = self.evidence.aggregate(request.evidence_refs, request.operation.scope_id)
            if not isinstance(evidence, FourValue):
                raise TypeError("RUNTIME_EVIDENCE_RESULT_INVALID")
            trace.append({"stage": "EVIDENCE_AGGREGATION", "status": evidence.value})

            node = Nmind(
                request.nmind_id, request.inputs, request.operation, proposal.candidate_outputs,
                request.target_contract, constraints, proposal.relations, meta,
                proposal.domain_rule_status, proposal.relation_status,
                proposal.precondition_status, proposal.postcondition_status,
                evidence, request.requested_identity_policy, request.trace,
                proposal.postcondition_witnesses, proposal.readback_contract,
                proposal.postcondition_contract_required,
            )
            structure_reduction_binding_digest = ""
            if request.structure_preclassification is not None:
                from .structure_reduction_branch_adapter import (
                    StructureReductionKernelBindingStatus, apply_reduction_binding_to_nmind,
                    bind_structure_reduction_plan,
                )
                binding = bind_structure_reduction_plan(
                    request.structure_preclassification,
                    request.structure_preclassification_evaluation,
                    request.reduction_anchor,
                    meta,
                )
                trace.append({
                    "stage": "STRUCTURE_REDUCTION_BRANCH_BINDING",
                    "status": binding.status.value,
                    "binding_digest": binding.binding_digest,
                    "plan_digest": binding.plan_digest,
                })
                if binding.status is not StructureReductionKernelBindingStatus.BOUND:
                    issue = "RUNTIME_STRUCTURE_REDUCTION_BINDING_" + binding.status.value
                    unresolved = binding.status in {
                        StructureReductionKernelBindingStatus.UNKNOWN,
                        StructureReductionKernelBindingStatus.UNSUPPORTED,
                        StructureReductionKernelBindingStatus.CONFLICT,
                    }
                    validation = self._failed_validation(request, issue, unresolved=unresolved)
                    if binding.status is StructureReductionKernelBindingStatus.CONFLICT:
                        validation = OperationValidation(
                            Verdict.UNRESOLVED, (), (), (issue,), (),
                            request.operation.scope_id, request.operation.semantic_version,
                        )
                    return RuntimeResult(
                        validation, None, False, errors=(issue,), trace=tuple(trace),
                    )
                node = apply_reduction_binding_to_nmind(node, binding)
                structure_reduction_binding_digest = binding.binding_digest
            primary = validate_nmind(node)
            trace.append({"stage": "PRIMARY_STRUCTURAL_CHECK", "verdict": primary.verdict.value})
            independent = self.independent_checker.verify(node)
            if not isinstance(independent, OperationValidation):
                raise TypeError("RUNTIME_INDEPENDENT_CHECKER_RESULT_INVALID")
            trace.append({"stage": "INDEPENDENT_STRUCTURAL_CHECK", "verdict": independent.verdict.value})
            agreement = (
                primary.verdict == independent.verdict
                and primary.failed_obligations == independent.failed_obligations
                and primary.unresolved_obligations == independent.unresolved_obligations
                and primary.conflict_obligations == independent.conflict_obligations
                and primary.output_structure_ids == independent.output_structure_ids
                and primary.scope_id == independent.scope_id
                and primary.semantic_version == independent.semantic_version
            )
            if not agreement:
                trace.append({"stage": "CHECKER_COMPARISON", "status": "DIVERGENCE"})
            else:
                trace.append({"stage": "CHECKER_COMPARISON", "status": "AGREEMENT"})
            readback_status = (
                "PENDING_EXTERNAL_READBACK"
                if proposal.readback_contract is not None else "NOT_REQUESTED"
            )
            readback_contract_ref = (
                proposal.readback_contract.contract_ref
                if proposal.readback_contract is not None else ""
            )
            if proposal.readback_contract is not None:
                trace.append({
                    "stage": "EXTERNAL_READBACK",
                    "status": "PENDING_EXTERNAL_READBACK",
                    "contract_ref": readback_contract_ref,
                })
            result_digest = digest({
                "operation_snapshot_digest": operation_snapshot_digest,
                "request": asdict(request), "proposal": asdict(proposal),
                "meta_logic": asdict(meta), "constraints": asdict(constraints),
                "evidence": evidence.value, "primary": asdict(primary),
                "independent": asdict(independent), "checker_agreement": agreement,
                "readback_status": readback_status,
                "readback_contract_ref": readback_contract_ref,
                "structure_reduction_binding_digest": structure_reduction_binding_digest,
            })
            return RuntimeResult(
                primary, independent, agreement, False, "NOT_GRANTED",
                () if agreement else ("RUNTIME_CHECKER_DIVERGENCE",),
                tuple(trace), result_digest, readback_status, readback_contract_ref,
            )
        except Exception as exc:
            code = str(exc) if isinstance(exc, (TypeError, ValueError)) and str(exc) else (
                "RUNTIME_ADAPTER_FAILURE:" + type(exc).__name__
            )
            validation = self._failed_validation(request, code, unresolved=True)
            trace.append({"stage": "RUNTIME_ABORT", "status": "UNRESOLVED", "reason": code})
            return RuntimeResult(validation, None, False, False, "NOT_GRANTED",
                (code,), tuple(trace), "")
