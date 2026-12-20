"""Reference orchestration for a full structural operation proposal.

No external side effects or authorization are performed here.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol,Mapping,Any
from .kernel import OperationValidation,validate_nmind
from .model import CheckStatus,ConstraintContext,FourValue,IdentityChangePolicy,Nmind,OperationContract,RelationAssertion,StructureSnapshot,TargetStructureContract,Verdict
@dataclass(frozen=True)
class OperationRequest:
 nmind_id:str;inputs:tuple[StructureSnapshot,...];operation:OperationContract
 target_contract:TargetStructureContract;requested_identity_policy:IdentityChangePolicy
 evidence_refs:tuple[str,...];semantic_candidate_refs:tuple[str,...]=();trace:tuple[Mapping[str,Any],...]=()
@dataclass(frozen=True)
class DomainProposal:
 candidate_outputs:tuple[StructureSnapshot,...];domain_rule_status:CheckStatus;relation_status:CheckStatus
 precondition_status:CheckStatus;postcondition_status:CheckStatus;relations:tuple[RelationAssertion,...]=()
class DomainOperationService(Protocol):
 def propose(self,request:OperationRequest)->DomainProposal:...
class MetaLogicService(Protocol):
 def evaluate(self,request:OperationRequest,proposal:DomainProposal):...
class ConstraintService(Protocol):
 def evaluate(self,request:OperationRequest)->ConstraintContext:...
class EvidenceService(Protocol):
 def aggregate(self,evidence_refs:tuple[str,...],scope_id:str)->FourValue:...
class IndependentChecker(Protocol):
 def verify(self,nmind:Nmind)->OperationValidation:...
@dataclass(frozen=True)
class RuntimeResult:
 primary:OperationValidation;independent:OperationValidation|None;checker_agreement:bool
 executable:bool=False;authorization:str="NOT_GRANTED"
 @property
 def accepted_candidate(self):
  return self.checker_agreement and self.primary.verdict is Verdict.ACCEPT_CANDIDATE and self.independent is not None and self.independent.verdict is Verdict.ACCEPT_CANDIDATE
class StructuralRuntime:
 def __init__(self,*,domain:DomainOperationService,meta_logic:MetaLogicService,constraints:ConstraintService,evidence:EvidenceService,independent_checker:IndependentChecker|None=None):
  self.domain=domain;self.meta_logic=meta_logic;self.constraints=constraints;self.evidence=evidence
  if independent_checker is None:
   from .checker import IndependentStructuralChecker
   independent_checker=IndependentStructuralChecker()
  self.independent_checker=independent_checker
 def evaluate(self,request:OperationRequest)->RuntimeResult:
  if request.operation.scope_id!=request.target_contract.scope_id:raise ValueError("RUNTIME_TARGET_SCOPE_MISMATCH")
  proposal=self.domain.propose(request);meta=self.meta_logic.evaluate(request,proposal)
  constraints=self.constraints.evaluate(request);evidence=self.evidence.aggregate(request.evidence_refs,request.operation.scope_id)
  node=Nmind(request.nmind_id,request.inputs,request.operation,proposal.candidate_outputs,request.target_contract,
   constraints,proposal.relations,meta,proposal.domain_rule_status,proposal.relation_status,
   proposal.precondition_status,proposal.postcondition_status,evidence,request.requested_identity_policy,request.trace)
  primary=validate_nmind(node);independent=self.independent_checker.verify(node)
  agreement=(primary.verdict==independent.verdict and primary.failed_obligations==independent.failed_obligations
   and primary.unresolved_obligations==independent.unresolved_obligations and primary.conflict_obligations==independent.conflict_obligations
   and primary.output_structure_ids==independent.output_structure_ids and primary.scope_id==independent.scope_id
   and primary.semantic_version==independent.semantic_version)
  return RuntimeResult(primary,independent,agreement)
