"""Versioned domain contracts for the LCSE next-generation structural kernel."""
from __future__ import annotations
from dataclasses import dataclass,field
from enum import Enum
from typing import Any,Mapping
MODEL_VERSION="LCSE-NGM-MODEL/0.1.0"
class FourValue(str,Enum):
 TRUE="TRUE";FALSE="FALSE";UNKNOWN="UNKNOWN";CONFLICT="CONFLICT"
 @property
 def bits(self):return {FourValue.TRUE:(True,False),FourValue.FALSE:(False,True),FourValue.UNKNOWN:(False,False),FourValue.CONFLICT:(True,True)}[self]
 @classmethod
 def from_bits(cls,support:bool,refute:bool):return {(True,False):cls.TRUE,(False,True):cls.FALSE,(False,False):cls.UNKNOWN,(True,True):cls.CONFLICT}[(bool(support),bool(refute))]
 def negate(self):
  s,r=self.bits;return FourValue.from_bits(r,s)
 def conjunction(self,other):
  a,b=self.bits;c,d=other.bits;return FourValue.from_bits(a and c,b or d)
 def disjunction(self,other):
  a,b=self.bits;c,d=other.bits;return FourValue.from_bits(a or c,b and d)
class CheckStatus(str,Enum):
 PASS="PASS";FAIL="FAIL";UNKNOWN="UNKNOWN";CONFLICT="CONFLICT"
class Verdict(str,Enum):
 ACCEPT_CANDIDATE="ACCEPT_CANDIDATE";REJECTED="REJECTED";UNRESOLVED="UNRESOLVED";CONFLICT="CONFLICT"
class IdentityChangePolicy(str,Enum):
 PRESERVE="PRESERVE";TRANSFORM_CONTINUOUS="TRANSFORM_CONTINUOUS";CREATE_NEW="CREATE_NEW";SPLIT="SPLIT";MERGE="MERGE"
class EventStatus(str,Enum):
 CREATED="CREATED";INITIALIZED="INITIALIZED";REASONING="REASONING";PLANNED="PLANNED";EXECUTING="EXECUTING"
 VERIFYING="VERIFYING";COMPLETED="COMPLETED";SUSPENDED="SUSPENDED";FAILED="FAILED";CANCELLED="CANCELLED"
 BLOCKED="BLOCKED";REQUIRES_REPLAN="REQUIRES_REPLAN";OUTCOME_UNKNOWN="OUTCOME_UNKNOWN"
class SideEffectClass(str,Enum):
 PURE="PURE";IDEMPOTENT="IDEMPOTENT";COMPENSATABLE="COMPENSATABLE";NON_COMPENSATABLE="NON_COMPENSATABLE"
class IdentityState(str,Enum):
 LOCKED="LOCKED";BROKEN="BROKEN";RESTORED_EQUIVALENT="RESTORED_EQUIVALENT";NEW_ISOMORPHIC="NEW_ISOMORPHIC";UNKNOWN="UNKNOWN"
class OperationCategory(str,Enum):
 IDENTIFY="IDENTIFY";REDUCE="REDUCE";RELATE="RELATE";CONSTRAIN="CONSTRAIN";INFER="INFER";TRANSFORM="TRANSFORM"
 EVOLVE="EVOLVE";COMPOSE="COMPOSE";VERIFY="VERIFY";LIFECYCLE="LIFECYCLE";PROJECT="PROJECT";EXECUTE="EXECUTE"
class ProtocolMode(str,Enum):
 CLASSICAL_BIVALENT="CLASSICAL_BIVALENT";NON_JUDGMENTAL_SINGLE_STRUCTURE="NON_JUDGMENTAL_SINGLE_STRUCTURE"
 PROBABILISTIC_SINGLE_STRUCTURE="PROBABILISTIC_SINGLE_STRUCTURE";PARADOX_SPECIAL="PARADOX_SPECIAL"
class StructureDynamics(str,Enum):
 STATIC="STATIC";DYNAMIC="DYNAMIC"
class TemporalBinding(str,Enum):
 NON_TEMPORAL="NON_TEMPORAL";TEMPORAL_BOUND="TEMPORAL_BOUND"
@dataclass(frozen=True)
class StructureRef:
 structure_id:str;structure_type:str;scope_id:str;version:int;identity_contract_ref:str
 static_dynamic:StructureDynamics=StructureDynamics.STATIC;temporal_type:TemporalBinding=TemporalBinding.NON_TEMPORAL
@dataclass(frozen=True)
class StructuralInformation:
 boundary:Mapping[str,Any];internal_rules:Mapping[str,Any]=field(default_factory=dict)
 intrinsic_properties:Mapping[str,Any]=field(default_factory=dict);position:Mapping[str,Any]=field(default_factory=dict)
 facts_and_situations:Mapping[str,Any]=field(default_factory=dict)
@dataclass(frozen=True)
class StructureSnapshot:
 ref:StructureRef;information:StructuralInformation=field(default_factory=lambda:StructuralInformation(boundary={}))
 attributes:Mapping[str,Any]=field(default_factory=dict);relations:tuple[str,...]=()
 evidence_refs:tuple[str,...]=();lineage:tuple[str,...]=();state_hash:str=""
 identity_state:IdentityState=IdentityState.UNKNOWN;history_ref:str=""
@dataclass(frozen=True)
class ConstraintContext:
 identity_constraint_refs:tuple[str,...];task_constraint_refs:tuple[str,...]
 execution_constraint_refs:tuple[str,...]=();execution_applicable:bool=False
 identity_status:CheckStatus=CheckStatus.UNKNOWN;task_status:CheckStatus=CheckStatus.UNKNOWN;execution_status:CheckStatus=CheckStatus.PASS
@dataclass(frozen=True)
class TargetStructureContract:
 target_ref:str;intent_ref:str;required_conditions:tuple[str,...];method_path_ref:str;completion_contract_ref:str;scope_id:str
 result_contract_ref:str="";lock_statuses:Mapping[str,str]=field(default_factory=dict)
@dataclass(frozen=True)
class PostconditionWitness:
 condition_ref:str
 output_structure_ref:str
 scope_id:str
 attribute_path:tuple[str,...]
 expected_value:Any
 output_digest:str
 evidence_refs:tuple[str,...]
 rule_snapshot_ref:str
 rule_snapshot_digest:str
 checker_ref:str
 checker_version:str
 witness_digest:str
 comparison_operator:str="EQ"
@dataclass(frozen=True)
class ReadbackContract:
 contract_ref:str
 result_contract_ref:str
 scope_id:str
 target_ref:str
 output_structure_refs:tuple[str,...]
 postcondition_refs:tuple[str,...]
 provider_ref:str
 verifier_ref:str
 mode:str
 contract_digest:str
@dataclass(frozen=True)
class RelationAssertion:
 relation_id:str;relation_type:str;source_structure_refs:tuple[str,...];target_structure_refs:tuple[str,...]
 scope_id:str;evidence_refs:tuple[str,...];validity:CheckStatus;parameters:Mapping[str,Any]=field(default_factory=dict)
@dataclass(frozen=True)
class MetaLogicContext:
 reference:CheckStatus;scope:CheckStatus;well_formedness:CheckStatus;identity:CheckStatus
 core_requirements:CheckStatus;category_boundary:CheckStatus;relation_validity:CheckStatus;operation_validity:CheckStatus
 change_validity:CheckStatus;target_requirements:CheckStatus;correspondence:CheckStatus;evidence_status:CheckStatus;verification:CheckStatus
 m1_identity:CheckStatus=CheckStatus.UNKNOWN;m2_noncontradiction:CheckStatus=CheckStatus.UNKNOWN
 m3_excluded_middle:CheckStatus=CheckStatus.UNKNOWN
 m3_identity_check:CheckStatus=CheckStatus.UNKNOWN
 m3_complement_exhaustiveness:CheckStatus=CheckStatus.UNKNOWN
 protocol_mode:ProtocolMode=ProtocolMode.CLASSICAL_BIVALENT
 protocol_switch_anchored:bool=False;protocol_switch_scope_ref:str=""
 target_identity_only:bool=False;requires_complement_exhaustiveness:bool=True;special_branch_ref:str=""
 def as_mapping(self):
  return {k:getattr(self,k) for k in ("reference","scope","well_formedness","identity","core_requirements","category_boundary",
   "relation_validity","operation_validity","change_validity","target_requirements","correspondence","evidence_status","verification")}
@dataclass(frozen=True)
class OperationLawProfile:
 commutative:bool=False;associative:bool=False;idempotent:bool=False;invertible:bool=False
 monotone:bool=False;parallel_safe:bool=False;deterministic:bool=False;proof_refs:tuple[str,...]=()
@dataclass(frozen=True)
class OperationFootprint:
 read_set:tuple[str,...]=();write_set:tuple[str,...]=();side_effect_class:SideEffectClass=SideEffectClass.PURE
 idempotency_scope:str="";idempotency_key_ref:str="";compensation_ref:str=""
@dataclass(frozen=True)
class OperationContract:
 operation_id:str;semantic_version:str;input_types:tuple[str,...];output_type:str
 allowed_identity_policies:tuple[IdentityChangePolicy,...];precondition_ids:tuple[str,...];postcondition_ids:tuple[str,...]
 domain_rule_ref:str;scope_id:str;effect_ref:str;error_model_ref:str;resource_cost_ref:str=""
 reversible:bool=False;law_profile:OperationLawProfile=field(default_factory=OperationLawProfile)
 footprint:OperationFootprint=field(default_factory=OperationFootprint);category:OperationCategory=OperationCategory.TRANSFORM
@dataclass(frozen=True)
class Nmind:
 nmind_id:str;inputs:tuple[StructureSnapshot,...];operation:OperationContract;candidate_outputs:tuple[StructureSnapshot,...]
 target_contract:TargetStructureContract;constraints:ConstraintContext;relations:tuple[RelationAssertion,...];meta_logic:MetaLogicContext
 domain_rule_status:CheckStatus;relation_status:CheckStatus;precondition_status:CheckStatus;postcondition_status:CheckStatus
 evidence_value:FourValue;identity_policy:IdentityChangePolicy;trace:tuple[Mapping[str,Any],...]=()
 postcondition_witnesses:tuple[PostconditionWitness,...]=();readback_contract:ReadbackContract|None=None
 postcondition_contract_required:bool=False
@dataclass(frozen=True)
class ThinkGraph:
 graph_id:str;nodes:tuple[Nmind,...];edges:tuple[tuple[str,str],...];merge_policy_refs:tuple[str,...]=()
 iteration_limit:int=0;resource_budget_ref:str="";termination_condition_ref:str=""
@dataclass(frozen=True)
class Event:
 event_id:str;goal_ref:str;target_structure_ref:str;status:EventStatus=EventStatus.CREATED
 think_graph_ref:str="";evidence_refs:tuple[str,...]=();result_ref:str="";version:int=1
@dataclass(frozen=True)
class SemanticCandidate:
 candidate_id:str;kind:str;payload:Mapping[str,Any];source_refs:tuple[str,...]
 generator:str;generator_version:str;scope_id:str;status:str="PROPOSED_UNVERIFIED"
 scope_digest:str=""
