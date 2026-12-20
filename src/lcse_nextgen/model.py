"""Versioned domain contracts for the LCSE next-generation structural kernel.

This package is a research reference implementation, not a production runtime.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping

MODEL_VERSION = "LCSE-NGM-MODEL/0.1.0"

class FourValue(str, Enum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"
    @property
    def bits(self):
        return {FourValue.TRUE:(True,False),FourValue.FALSE:(False,True),FourValue.UNKNOWN:(False,False),FourValue.CONFLICT:(True,True)}[self]
    @classmethod
    def from_bits(cls, support: bool, refute: bool):
        return {(True,False):cls.TRUE,(False,True):cls.FALSE,(False,False):cls.UNKNOWN,(True,True):cls.CONFLICT}[(bool(support),bool(refute))]
    def negate(self):
        support,refute=self.bits
        return FourValue.from_bits(refute,support)
    def conjunction(self,other):
        s1,r1=self.bits; s2,r2=other.bits
        return FourValue.from_bits(s1 and s2,r1 or r2)
    def disjunction(self,other):
        s1,r1=self.bits; s2,r2=other.bits
        return FourValue.from_bits(s1 or s2,r1 and r2)

class CheckStatus(str, Enum):
    PASS="PASS"
    FAIL="FAIL"
    UNKNOWN="UNKNOWN"
    CONFLICT="CONFLICT"

class Verdict(str, Enum):
    ACCEPT_CANDIDATE="ACCEPT_CANDIDATE"
    REJECTED="REJECTED"
    UNRESOLVED="UNRESOLVED"
    CONFLICT="CONFLICT"

class IdentityChangePolicy(str, Enum):
    PRESERVE="PRESERVE"
    TRANSFORM_CONTINUOUS="TRANSFORM_CONTINUOUS"
    CREATE_NEW="CREATE_NEW"
    SPLIT="SPLIT"
    MERGE="MERGE"

class EventStatus(str, Enum):
    CREATED="CREATED"
    INITIALIZED="INITIALIZED"
    REASONING="REASONING"
    PLANNED="PLANNED"
    EXECUTING="EXECUTING"
    VERIFYING="VERIFYING"
    COMPLETED="COMPLETED"
    SUSPENDED="SUSPENDED"
    FAILED="FAILED"
    CANCELLED="CANCELLED"
    BLOCKED="BLOCKED"
    REQUIRES_REPLAN="REQUIRES_REPLAN"
    OUTCOME_UNKNOWN="OUTCOME_UNKNOWN"

@dataclass(frozen=True)
class StructureRef:
    structure_id: str
    structure_type: str
    scope_id: str
    version: int
    identity_contract_ref: str

@dataclass(frozen=True)
class StructuralInformation:
    """Five information dimensions; only boundary is universally required by policy."""
    boundary: Mapping[str, Any]
    internal_rules: Mapping[str, Any] = field(default_factory=dict)
    intrinsic_properties: Mapping[str, Any] = field(default_factory=dict)
    position: Mapping[str, Any] = field(default_factory=dict)
    facts_and_situations: Mapping[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class StructureSnapshot:
    ref: StructureRef
    information: StructuralInformation = field(default_factory=lambda: StructuralInformation(boundary={}))
    attributes: Mapping[str, Any] = field(default_factory=dict)
    relations: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()
    lineage: tuple[str, ...] = ()
    state_hash: str = ""

@dataclass(frozen=True)
class ConstraintContext:
    """Keep identity, task and execution constraints in separate namespaces."""
    identity_constraint_refs: tuple[str, ...]
    task_constraint_refs: tuple[str, ...]
    execution_constraint_refs: tuple[str, ...] = ()
    execution_applicable: bool = False
    identity_status: CheckStatus = CheckStatus.UNKNOWN
    task_status: CheckStatus = CheckStatus.UNKNOWN
    execution_status: CheckStatus = CheckStatus.PASS

@dataclass(frozen=True)
class TargetStructureContract:
    target_ref: str
    intent_ref: str
    required_conditions: tuple[str, ...]
    method_path_ref: str
    completion_contract_ref: str
    scope_id: str

@dataclass(frozen=True)
class RelationAssertion:
    relation_id: str
    relation_type: str
    source_structure_refs: tuple[str, ...]
    target_structure_refs: tuple[str, ...]
    scope_id: str
    evidence_refs: tuple[str, ...]
    validity: CheckStatus

@dataclass(frozen=True)
class MetaLogicContext:
    """Required independently-produced obligations for one whole operation."""
    reference: CheckStatus
    scope: CheckStatus
    well_formedness: CheckStatus
    identity: CheckStatus
    core_requirements: CheckStatus
    category_boundary: CheckStatus
    relation_validity: CheckStatus
    operation_validity: CheckStatus
    change_validity: CheckStatus
    target_requirements: CheckStatus
    correspondence: CheckStatus
    evidence_status: CheckStatus
    verification: CheckStatus
    def as_mapping(self):
        return {
            "reference":self.reference,"scope":self.scope,"well_formedness":self.well_formedness,
            "identity":self.identity,"core_requirements":self.core_requirements,
            "category_boundary":self.category_boundary,"relation_validity":self.relation_validity,
            "operation_validity":self.operation_validity,"change_validity":self.change_validity,
            "target_requirements":self.target_requirements,"correspondence":self.correspondence,
            "evidence_status":self.evidence_status,"verification":self.verification,
        }

@dataclass(frozen=True)
class OperationContract:
    operation_id: str
    semantic_version: str
    input_types: tuple[str, ...]
    output_type: str
    allowed_identity_policies: tuple[IdentityChangePolicy, ...]
    precondition_ids: tuple[str, ...]
    postcondition_ids: tuple[str, ...]
    domain_rule_ref: str
    scope_id: str
    reversible: bool = False

@dataclass(frozen=True)
class Nmind:
    """A basic structural-thought operation unit, not a biological thought."""
    nmind_id: str
    inputs: tuple[StructureSnapshot, ...]
    operation: OperationContract
    candidate_outputs: tuple[StructureSnapshot, ...]
    target_contract: TargetStructureContract
    constraints: ConstraintContext
    relations: tuple[RelationAssertion, ...]
    meta_logic: MetaLogicContext
    domain_rule_status: CheckStatus
    relation_status: CheckStatus
    precondition_status: CheckStatus
    postcondition_status: CheckStatus
    evidence_value: FourValue
    identity_policy: IdentityChangePolicy
    trace: tuple[Mapping[str, Any], ...] = ()

@dataclass(frozen=True)
class ThinkGraph:
    graph_id: str
    nodes: tuple[Nmind, ...]
    edges: tuple[tuple[str, str], ...]
    merge_policy_refs: tuple[str, ...] = ()
    iteration_limit: int = 0
    resource_budget_ref: str = ""
    termination_condition_ref: str = ""

@dataclass(frozen=True)
class Event:
    event_id: str
    goal_ref: str
    target_structure_ref: str
    status: EventStatus = EventStatus.CREATED
    think_graph_ref: str = ""
    evidence_refs: tuple[str, ...] = ()
    result_ref: str = ""
    version: int = 1

@dataclass(frozen=True)
class SemanticCandidate:
    """Untrusted proposal; never an accepted structure, rule or permission."""
    candidate_id: str
    kind: str
    payload: Mapping[str, Any]
    source_refs: tuple[str, ...]
    generator: str
    generator_version: str
    scope_id: str
    status: str = "PROPOSED_UNVERIFIED"
