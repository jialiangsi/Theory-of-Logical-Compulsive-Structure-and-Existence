"""Fail-closed structural operation validator for the NGM reference kernel."""
from __future__ import annotations
from dataclasses import dataclass
from .model import CheckStatus, Event, EventStatus, FourValue, IdentityChangePolicy, Nmind, ThinkGraph, Verdict

@dataclass(frozen=True)
class OperationValidation:
    verdict: Verdict
    failed_obligations: tuple[str, ...]
    unresolved_obligations: tuple[str, ...]
    conflict_obligations: tuple[str, ...]
    output_structure_ids: tuple[str, ...]
    scope_id: str
    semantic_version: str
    @property
    def accepted(self):
        return self.verdict is Verdict.ACCEPT_CANDIDATE

def _identity_correspondence(nmind: Nmind) -> CheckStatus:
    input_ids={s.ref.structure_id for s in nmind.inputs}
    outputs=nmind.candidate_outputs
    output_ids={s.ref.structure_id for s in outputs}
    policy=nmind.identity_policy
    if not outputs or len(output_ids)!=len(outputs): return CheckStatus.FAIL
    if policy not in nmind.operation.allowed_identity_policies: return CheckStatus.FAIL
    if policy is IdentityChangePolicy.PRESERVE:
        if len(input_ids)!=1 or len(outputs)!=1: return CheckStatus.FAIL
        source=next(iter(input_ids)); source_contract=nmind.inputs[0].ref.identity_contract_ref
        return CheckStatus.PASS if outputs[0].ref.structure_id==source and outputs[0].ref.identity_contract_ref==source_contract else CheckStatus.FAIL
    if policy is IdentityChangePolicy.TRANSFORM_CONTINUOUS:
        if len(input_ids)!=1 or len(outputs)!=1: return CheckStatus.FAIL
        source=next(iter(input_ids)); source_contract=nmind.inputs[0].ref.identity_contract_ref
        return CheckStatus.PASS if outputs[0].ref.structure_id==source and outputs[0].ref.identity_contract_ref==source_contract else CheckStatus.FAIL
    if policy is IdentityChangePolicy.CREATE_NEW:
        if len(outputs)!=1: return CheckStatus.FAIL
        return CheckStatus.PASS if not (output_ids & input_ids) and input_ids.issubset(set(outputs[0].lineage)) else CheckStatus.FAIL
    if policy is IdentityChangePolicy.SPLIT:
        if len(input_ids)!=1 or len(outputs)<2: return CheckStatus.FAIL
        source=next(iter(input_ids))
        return CheckStatus.PASS if all(o.ref.structure_id!=source and source in o.lineage for o in outputs) else CheckStatus.FAIL
    if policy is IdentityChangePolicy.MERGE:
        if len(input_ids)<2 or len(outputs)!=1: return CheckStatus.FAIL
        return CheckStatus.PASS if outputs[0].ref.structure_id not in input_ids and input_ids.issubset(set(outputs[0].lineage)) else CheckStatus.FAIL
    return CheckStatus.FAIL

def validate_nmind(nmind: Nmind) -> OperationValidation:
    """Check complete operation obligations, not only input P(S) reduction.

    This consumes independently-produced evaluator results; it does not infer
    domain truth itself. ACCEPT_CANDIDATE is not authorization or execution.
    """
    failed,unresolved,conflicts=[],[],[]
    def record(name,status):
        if status is CheckStatus.FAIL: failed.append(name)
        elif status is CheckStatus.UNKNOWN: unresolved.append(name)
        elif status is CheckStatus.CONFLICT: conflicts.append(name)
    if not nmind.inputs: failed.append("input_structures_nonempty")
    if any(s.ref.scope_id!=nmind.operation.scope_id for s in nmind.inputs): failed.append("input_scope_matches_operation")
    if not nmind.candidate_outputs: failed.append("candidate_outputs_nonempty")
    if any(s.ref.scope_id!=nmind.operation.scope_id for s in nmind.candidate_outputs): failed.append("output_scope_matches_operation")
    if tuple(s.ref.structure_type for s in nmind.inputs)!=nmind.operation.input_types: failed.append("operation_input_types_match")
    if any(s.ref.structure_type!=nmind.operation.output_type for s in nmind.candidate_outputs): failed.append("operation_output_type_matches")
    all_structures=(*nmind.inputs,*nmind.candidate_outputs)
    if any(s.ref.version<1 for s in all_structures): failed.append("structure_versions_positive")
    if any(not s.ref.structure_id or not s.ref.structure_type or not s.ref.scope_id or not s.ref.identity_contract_ref for s in all_structures):
        failed.append("structure_references_complete")
    if not nmind.operation.operation_id or not nmind.operation.semantic_version or not nmind.operation.domain_rule_ref:
        failed.append("operation_semantics_versioned")
    target=nmind.target_contract
    if not all((target.target_ref,target.intent_ref,target.method_path_ref,target.completion_contract_ref,target.scope_id)) or not target.required_conditions:
        failed.append("target_structure_contract_complete")
    if target.scope_id!=nmind.operation.scope_id: failed.append("target_contract_scope_matches")
    constraints=nmind.constraints
    if not constraints.identity_constraint_refs: failed.append("P_id_refs_required")
    if not constraints.task_constraint_refs: failed.append("P_task_refs_required")
    if constraints.execution_applicable and not constraints.execution_constraint_refs: failed.append("P_exec_refs_required_when_applicable")
    if not constraints.execution_applicable and constraints.execution_constraint_refs: failed.append("P_exec_not_applicable_but_refs_present")
    record("P_id",constraints.identity_status); record("P_task",constraints.task_status); record("P_exec",constraints.execution_status)
    for relation in nmind.relations:
        if not relation.relation_id or not relation.relation_type or not relation.scope_id: failed.append("relation_contract_well_formed")
        if relation.scope_id!=nmind.operation.scope_id: failed.append("relation_scope_matches_operation")
        record("relation."+relation.relation_id,relation.validity)
    for name,status in nmind.meta_logic.as_mapping().items(): record("meta_logic."+name,status)
    record("domain_rule.applicable_and_satisfied",nmind.domain_rule_status)
    record("relations.established",nmind.relation_status)
    record("operation.preconditions",nmind.precondition_status)
    record("operation.postconditions",nmind.postcondition_status)
    record("identity.correspondence_policy",_identity_correspondence(nmind))
    if nmind.evidence_value is FourValue.FALSE: failed.append("evidence.supports_required_claims")
    elif nmind.evidence_value is FourValue.UNKNOWN: unresolved.append("evidence.supports_required_claims")
    elif nmind.evidence_value is FourValue.CONFLICT: conflicts.append("evidence.supports_required_claims")
    if conflicts: verdict=Verdict.CONFLICT
    elif failed: verdict=Verdict.REJECTED
    elif unresolved: verdict=Verdict.UNRESOLVED
    else: verdict=Verdict.ACCEPT_CANDIDATE
    return OperationValidation(verdict,tuple(sorted(set(failed))),tuple(sorted(set(unresolved))),
        tuple(sorted(set(conflicts))),tuple(s.ref.structure_id for s in nmind.candidate_outputs),
        nmind.operation.scope_id,nmind.operation.semantic_version)

def validate_think_graph(graph: ThinkGraph) -> tuple[str,...]:
    """Validate dependency graph identity and acyclicity; return stable order."""
    ids=[n.nmind_id for n in graph.nodes]
    if not graph.graph_id or not ids or len(ids)!=len(set(ids)): raise ValueError("THINK_GRAPH_INVALID_NODE_IDENTITIES")
    known=set(ids); outgoing={i:set() for i in ids}; indegree={i:0 for i in ids}; seen=set()
    for src,dst in graph.edges:
        if src not in known or dst not in known or src==dst: raise ValueError("THINK_GRAPH_DANGLING_OR_SELF_EDGE")
        if (src,dst) in seen: raise ValueError("THINK_GRAPH_DUPLICATE_EDGE")
        seen.add((src,dst)); outgoing[src].add(dst); indegree[dst]+=1
    ready=sorted(k for k,v in indegree.items() if v==0); order=[]
    while ready:
        cur=ready.pop(0); order.append(cur)
        for nxt in sorted(outgoing[cur]):
            indegree[nxt]-=1
            if indegree[nxt]==0: ready.append(nxt); ready.sort()
    if len(order)!=len(ids): raise ValueError("THINK_GRAPH_CYCLE")
    if graph.iteration_limit<0: raise ValueError("THINK_GRAPH_NEGATIVE_ITERATION_LIMIT")
    if not graph.resource_budget_ref or not graph.termination_condition_ref:
        raise ValueError("THINK_GRAPH_RESOURCE_AND_TERMINATION_CONTRACT_REQUIRED")
    return tuple(order)

_ALLOWED_EVENT_TRANSITIONS={
    EventStatus.CREATED:{EventStatus.INITIALIZED,EventStatus.CANCELLED},
    EventStatus.INITIALIZED:{EventStatus.REASONING,EventStatus.BLOCKED,EventStatus.CANCELLED},
    EventStatus.REASONING:{EventStatus.PLANNED,EventStatus.SUSPENDED,EventStatus.BLOCKED,EventStatus.REQUIRES_REPLAN,EventStatus.FAILED},
    EventStatus.PLANNED:{EventStatus.EXECUTING,EventStatus.SUSPENDED,EventStatus.CANCELLED,EventStatus.REQUIRES_REPLAN},
    EventStatus.EXECUTING:{EventStatus.VERIFYING,EventStatus.OUTCOME_UNKNOWN,EventStatus.FAILED,EventStatus.SUSPENDED},
    EventStatus.VERIFYING:{EventStatus.COMPLETED,EventStatus.REQUIRES_REPLAN,EventStatus.BLOCKED,EventStatus.FAILED,EventStatus.OUTCOME_UNKNOWN},
    EventStatus.OUTCOME_UNKNOWN:{EventStatus.VERIFYING,EventStatus.REQUIRES_REPLAN,EventStatus.BLOCKED},
    EventStatus.SUSPENDED:{EventStatus.REASONING,EventStatus.PLANNED,EventStatus.CANCELLED,EventStatus.BLOCKED},
    EventStatus.BLOCKED:{EventStatus.REASONING,EventStatus.PLANNED,EventStatus.CANCELLED},
    EventStatus.REQUIRES_REPLAN:{EventStatus.REASONING,EventStatus.CANCELLED},
    EventStatus.FAILED:{EventStatus.REQUIRES_REPLAN},
    EventStatus.COMPLETED:set(),EventStatus.CANCELLED:set(),
}
def transition_event(event: Event,next_status: EventStatus)->Event:
    if next_status not in _ALLOWED_EVENT_TRANSITIONS[event.status]:
        raise ValueError(f"EVENT_TRANSITION_NOT_ALLOWED:{event.status.value}->{next_status.value}")
    return Event(event.event_id,event.goal_ref,event.target_structure_ref,next_status,
        event.think_graph_ref,event.evidence_refs,event.result_ref,event.version+1)
