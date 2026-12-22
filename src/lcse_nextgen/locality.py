"""Scoped local structural computation and branch-governance contracts.

This module implements explicit scope closure, result presentation, proof-impact
classification, and guarded reduction-branch selection. It does not claim global
open-world completeness or replace independent formal proof checkers.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from enum import Enum
import json
from typing import Iterable

from .eag_ps import digest
from .model import CheckStatus, MetaLogicContext, ProtocolMode, StructureDynamics, TemporalBinding


class DependencyState(str, Enum):
    CONFIRMED = "CONFIRMED"
    DERIVED = "DERIVED"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"
    IRRELEVANT = "IRRELEVANT"
    INVALID = "INVALID"


class PresentationKind(str, Enum):
    DETERMINATE = "DETERMINATE_PRESENTATION"
    LOCAL_STRUCTURE = "LOCAL_STRUCTURE_PRESENTATION"
    CATEGORY_SET = "CATEGORY_SET_PRESENTATION"
    CANDIDATES = "CANDIDATES_PRESENTATION"
    INCOMPLETE = "INCOMPLETE_PRESENTATION"
    CONFLICT = "CONFLICT_PRESENTATION"
    UNDECIDABLE = "UNDECIDABLE_PRESENTATION"
    OUT_OF_SCOPE = "OUT_OF_SCOPE_PRESENTATION"
    INVALID = "INVALID_OPERATION_PRESENTATION"
    RESOURCE_LIMIT = "RESOURCE_LIMIT_PRESENTATION"


class ComputationState(str, Enum):
    COMPLETE = "COMPLETE"
    UNDECIDABLE = "UNDECIDABLE"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    RESOURCE_LIMIT = "RESOURCE_LIMIT"
    INVALID = "INVALID"


class ClosureState(str, Enum):
    CLOSED_DETERMINATE = "CLOSED_DETERMINATE"
    CLOSED_WITH_UNKNOWN = "CLOSED_WITH_UNKNOWN"
    CLOSED_WITH_CONFLICT = "CLOSED_WITH_CONFLICT"
    CLOSED_RESOURCE_LIMIT = "CLOSED_RESOURCE_LIMIT"
    CLOSED_UNDECIDABLE = "CLOSED_UNDECIDABLE"
    NOT_CLOSED_INVALID = "NOT_CLOSED_INVALID"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True)
class LocalScope:
    scope_id: str
    target_ref: str
    anchor_ref: str
    universe_ref: str
    target_contract_ref: str
    semantic_version: str
    rule_version: str
    evidence_snapshot_digest: str
    precision_ref: str
    assumptions: tuple[str, ...] = ()
    object_domain_digest: str = ""
    semantic_domain_digest: str = ""
    evidence_domain_digest: str = ""
    tenant_ref: str = ""
    rule_snapshot_ref: str = ""
    observation_limit_ref: str = ""
    maximum_converged_boundary_ref: str = ""
    resource_budget_ref: str = ""
    parameter_snapshot_digest: str = ""
    claim_ref: str = ""
    related_claim_refs: tuple[str, ...] = ()
    relation_constraints_digest: str = ""
    open_domain_scope_snapshot_ref: str = ""

    @property
    def claim_refs(self) -> tuple[str, ...]:
        return tuple(sorted(((self.claim_ref,) if self.claim_ref else ()) + self.related_claim_refs))

    def validate(self) -> tuple[str, ...]:
        required = (self.scope_id, self.target_ref, self.anchor_ref, self.universe_ref,
                    self.target_contract_ref, self.semantic_version, self.rule_version,
                    self.evidence_snapshot_digest, self.precision_ref)
        issues = []
        if any(not isinstance(x, str) or not x.strip() for x in required):
            issues.append("LOCAL_SCOPE_REQUIRED_FIELDS_MISSING")
        if not isinstance(self.assumptions, tuple):
            issues.append("LOCAL_SCOPE_ASSUMPTIONS_MUST_BE_TUPLE")
        elif any(not isinstance(x, str) or not x.strip() for x in self.assumptions):
            issues.append("LOCAL_SCOPE_ASSUMPTION_INVALID")
        elif len(set(self.assumptions)) != len(self.assumptions):
            issues.append("LOCAL_SCOPE_DUPLICATE_ASSUMPTIONS")
        for name, value in (("object", self.object_domain_digest),
                            ("semantic", self.semantic_domain_digest),
                            ("evidence", self.evidence_domain_digest)):
            if value:
                if (not isinstance(value, str) or len(value) != 64
                    or any(ch not in "0123456789abcdef" for ch in value)):
                    issues.append("LOCAL_SCOPE_" + name.upper() + "_DOMAIN_DIGEST_INVALID")
        if self.evidence_domain_digest and self.evidence_domain_digest != self.evidence_snapshot_digest:
            issues.append("LOCAL_SCOPE_EVIDENCE_DOMAIN_DIGEST_MISMATCH")
        if self.parameter_snapshot_digest and (
            len(self.parameter_snapshot_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in self.parameter_snapshot_digest)
        ):
            issues.append("LOCAL_SCOPE_PARAMETER_SNAPSHOT_DIGEST_INVALID")
        if not isinstance(self.relation_constraints_digest, str) or (
            self.relation_constraints_digest and (
                len(self.relation_constraints_digest) != 64
                or any(ch not in "0123456789abcdef" for ch in self.relation_constraints_digest)
            )
        ):
            issues.append("LOCAL_SCOPE_RELATION_CONSTRAINTS_DIGEST_INVALID")
        if self.open_domain_scope_snapshot_ref and (
            not isinstance(self.open_domain_scope_snapshot_ref, str)
            or not self.open_domain_scope_snapshot_ref.startswith("open-domain-scope-sha256:")
            or len(self.open_domain_scope_snapshot_ref) != len("open-domain-scope-sha256:") + 64
            or any(ch not in "0123456789abcdef" for ch in self.open_domain_scope_snapshot_ref.split(":", 1)[-1])
        ):
            issues.append("LOCAL_SCOPE_OPEN_DOMAIN_SNAPSHOT_REF_INVALID")
        if self.claim_ref and (not isinstance(self.claim_ref, str) or not self.claim_ref.strip()):
            issues.append("LOCAL_SCOPE_CLAIM_REFERENCE_INVALID")
        if (
            not isinstance(self.related_claim_refs, tuple)
            or any(not isinstance(ref, str) or not ref.strip() for ref in self.related_claim_refs)
            or self.related_claim_refs != tuple(sorted(set(self.related_claim_refs)))
            or self.claim_ref in self.related_claim_refs
        ):
            issues.append("LOCAL_SCOPE_RELATED_CLAIMS_INVALID")
        for name, value in (("tenant", self.tenant_ref), ("rule_snapshot", self.rule_snapshot_ref),
                            ("observation_limit", self.observation_limit_ref),
                            ("maximum_converged_boundary", self.maximum_converged_boundary_ref),
                            ("resource_budget", self.resource_budget_ref)):
            if value and (not isinstance(value, str) or not value.strip()):
                issues.append("LOCAL_SCOPE_" + name.upper() + "_REFERENCE_INVALID")
        return tuple(issues)

    @property
    def scope_digest(self) -> str:
        issues = self.validate()
        if issues:
            raise ValueError("|".join(issues))
        body = asdict(self)
        # Omit empty additive fields so pre-three-axis LocalScope digests remain stable.
        for name in ("object_domain_digest", "semantic_domain_digest", "evidence_domain_digest",
                     "tenant_ref", "rule_snapshot_ref", "observation_limit_ref",
                     "maximum_converged_boundary_ref", "resource_budget_ref",
                     "parameter_snapshot_digest", "claim_ref", "related_claim_refs",
                     "relation_constraints_digest", "open_domain_scope_snapshot_ref"):
            if not body.get(name):
                body.pop(name, None)
        return digest(body)


@dataclass(frozen=True)
class Dependency:
    dependency_ref: str
    state: DependencyState
    critical: bool = True
    evidence_refs: tuple[str, ...] = ()

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not isinstance(self.dependency_ref, str) or not self.dependency_ref.strip():
            issues.append("DEPENDENCY_REFERENCE_REQUIRED")
        if not isinstance(self.state, DependencyState):
            issues.append("DEPENDENCY_STATE_INVALID")
        if type(self.critical) is not bool:
            issues.append("DEPENDENCY_CRITICAL_FLAG_INVALID")
        if not isinstance(self.evidence_refs, tuple):
            issues.append("DEPENDENCY_EVIDENCE_REFS_MUST_BE_TUPLE")
        elif any(not isinstance(x, str) or not x.strip() for x in self.evidence_refs):
            issues.append("DEPENDENCY_EVIDENCE_REFERENCE_INVALID")
        elif len(set(self.evidence_refs)) != len(self.evidence_refs):
            issues.append("DEPENDENCY_DUPLICATE_EVIDENCE_REFS")
        return tuple(issues)


@dataclass(frozen=True)
class LocalPresentation:
    kind: PresentationKind
    scope_id: str
    scope_digest: str
    dependency_digest: str
    status: str
    missing_dependencies: tuple[str, ...]
    conflicting_dependencies: tuple[str, ...]
    invalid_dependencies: tuple[str, ...]
    payload_digest: str
    applicable_only_within_scope: bool = True
    closure_state: ClosureState = ClosureState.CLOSED_DETERMINATE
    deterministic_closure: bool = False
    critical_dependency_count: int = 0
    unresolved_dependency_count: int = 0
    conflicting_dependency_count: int = 0
    payload_json: str = ""


def present_local_result(
    scope: LocalScope,
    dependencies: Iterable[Dependency],
    *,
    computation_state: ComputationState = ComputationState.COMPLETE,
    payload: object = None,
    result_kind: PresentationKind | None = None,
) -> LocalPresentation:
    """Return one deterministic, typed presentation for the declared local task.

    UNKNOWN and CONFLICT are closed, reportable dependency states, not FALSE.
    A dependency boundary can therefore be closed while deterministic closure
    remains false. Candidate/category payloads are returned as canonical JSON.
    """
    issues = scope.validate()
    try:
        deps = tuple(dependencies)
    except TypeError:
        deps = ()
        issues += ("DEPENDENCY_COLLECTION_INVALID",)
    if not isinstance(computation_state, ComputationState):
        issues += ("COMPUTATION_STATE_INVALID",)
    allowed_requested = {
        PresentationKind.DETERMINATE, PresentationKind.LOCAL_STRUCTURE,
        PresentationKind.CATEGORY_SET, PresentationKind.CANDIDATES,
    }
    if result_kind is not None and (
        not isinstance(result_kind, PresentationKind) or result_kind not in allowed_requested
    ):
        issues += ("REQUESTED_PRESENTATION_KIND_INVALID",)
    if len({d.dependency_ref for d in deps if isinstance(d, Dependency)}) != len(deps):
        issues += ("DEPENDENCY_REFERENCE_DUPLICATE",)
    for dep in deps:
        if not isinstance(dep, Dependency):
            issues += ("DEPENDENCY_RECORD_TYPE_INVALID",)
        else:
            issues += dep.validate()
            if dep.critical and dep.state is DependencyState.IRRELEVANT:
                issues += ("CRITICAL_DEPENDENCY_CANNOT_BE_IRRELEVANT",)
    if issues:
        issue_status = "|".join(sorted(set(issues)))
        issue_payload = {"issues": sorted(set(issues))}
        return LocalPresentation(
            PresentationKind.INVALID, scope.scope_id, "", "",
            issue_status, (), (), (), digest(issue_payload), True,
            ClosureState.NOT_CLOSED_INVALID, False, 0, 0, 0,
            json.dumps(issue_payload, sort_keys=True, separators=(",", ":")),
        )
    scope_digest = scope.scope_digest
    ordered = tuple(sorted(deps, key=lambda d: d.dependency_ref))
    critical = tuple(d for d in ordered if d.critical)
    dep_digest = digest([asdict(d) for d in ordered])
    invalid = tuple(d.dependency_ref for d in critical if d.state is DependencyState.INVALID)
    unknown = tuple(d.dependency_ref for d in critical if d.state is DependencyState.UNKNOWN)
    conflicts = tuple(d.dependency_ref for d in critical if d.state is DependencyState.CONFLICT)
    closure = not invalid
    deterministic = closure and not unknown and not conflicts and computation_state is ComputationState.COMPLETE

    if not closure:
        closure_state = ClosureState.NOT_CLOSED_INVALID
    elif computation_state is ComputationState.RESOURCE_LIMIT:
        closure_state = ClosureState.CLOSED_RESOURCE_LIMIT
    elif computation_state is ComputationState.UNDECIDABLE:
        closure_state = ClosureState.CLOSED_UNDECIDABLE
    elif computation_state is ComputationState.OUT_OF_SCOPE:
        closure_state = ClosureState.NOT_APPLICABLE
    elif computation_state is ComputationState.INVALID:
        closure_state = ClosureState.NOT_CLOSED_INVALID
    elif conflicts:
        closure_state = ClosureState.CLOSED_WITH_CONFLICT
    elif unknown:
        closure_state = ClosureState.CLOSED_WITH_UNKNOWN
    else:
        closure_state = ClosureState.CLOSED_DETERMINATE

    if computation_state is ComputationState.RESOURCE_LIMIT:
        kind, status = PresentationKind.RESOURCE_LIMIT, "RESOURCE_LIMIT"
    elif computation_state is ComputationState.UNDECIDABLE:
        kind, status = PresentationKind.UNDECIDABLE, "UNDECIDABLE_WITHIN_DECLARED_FORMAL_SYSTEM"
    elif computation_state is ComputationState.INVALID or invalid:
        kind, status = PresentationKind.INVALID, "INVALID_OR_PRECONDITION_FAILED"
    elif computation_state is ComputationState.OUT_OF_SCOPE:
        kind, status = PresentationKind.OUT_OF_SCOPE, "OUT_OF_SCOPE"
    elif conflicts:
        kind, status = PresentationKind.CONFLICT, "CONFLICT"
    elif unknown:
        kind, status = PresentationKind.INCOMPLETE, "UNKNOWN_DEPENDENCIES_REMAIN"
    else:
        kind = result_kind or PresentationKind.LOCAL_STRUCTURE
        status = "RESULT_AVAILABLE_WITHIN_DECLARED_SCOPE"
        if kind is PresentationKind.DETERMINATE and not deterministic:
            kind, status = PresentationKind.INVALID, "DETERMINATE_PRESENTATION_REQUIRES_DETERMINISTIC_CLOSURE"
        elif kind in {PresentationKind.CATEGORY_SET, PresentationKind.CANDIDATES}:
            if not isinstance(payload, (tuple, list)) or not payload:
                kind, status = PresentationKind.INVALID, "CANDIDATE_PRESENTATION_REQUIRES_NONEMPTY_SEQUENCE"
            else:
                try:
                    encoded_items = [json.dumps(item, sort_keys=True, separators=(",", ":"),
                        ensure_ascii=False, allow_nan=False) for item in payload]
                except (TypeError, ValueError):
                    encoded_items = []
                if len(set(encoded_items)) != len(encoded_items):
                    kind, status = PresentationKind.INVALID, "CANDIDATE_PRESENTATION_ITEMS_MUST_BE_UNIQUE"
    if kind is PresentationKind.INVALID:
        deterministic = False
        closure_state = ClosureState.NOT_CLOSED_INVALID
    try:
        payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False)
        payload_digest = digest({
            "payload": payload, "kind": kind.value, "status": status,
            "scope_digest": scope_digest, "dependency_digest": dep_digest,
            "closure_state": closure_state.value,
        })
    except (TypeError, ValueError):
        return LocalPresentation(
            PresentationKind.INVALID, scope.scope_id, scope_digest, dep_digest,
            "RESULT_PAYLOAD_NOT_CANONICAL_JSON", unknown, conflicts, invalid, "",
            True, ClosureState.NOT_CLOSED_INVALID, False, len(critical), len(unknown),
            len(conflicts), "",
        )
    return LocalPresentation(
        kind, scope.scope_id, scope_digest, dep_digest, status,
        unknown, conflicts, invalid, payload_digest, True, closure_state,
        deterministic, len(critical), len(unknown), len(conflicts), payload_json,
    )


class ProofKind(str, Enum):
    INSTANCE = "INSTANCE"
    PARAMETERIZED = "PARAMETERIZED"
    STRUCTURAL_IDENTITY = "STRUCTURAL_IDENTITY"


class ProofImpactKind(str, Enum):
    INVALIDATED_FOR_NEW_SCOPE = "INVALIDATED_FOR_NEW_SCOPE"
    PRESERVED_OLD_SCOPE_ONLY = "PRESERVED_OLD_SCOPE_ONLY"
    PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK = "PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK"


@dataclass(frozen=True)
class LocalProofRecord:
    proof_ref: str
    scope: LocalScope
    proof_kind: ProofKind
    dependency_refs: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    assumption_refs: tuple[str, ...]
    certificate_digest: str
    checker_version: str
    parameter_domain_ref: str = ""
    instance_ref: str = ""

    def validate(self) -> tuple[str, ...]:
        if not isinstance(self.scope, LocalScope):
            return ("PROOF_SCOPE_INVALID",)
        issues = list(self.scope.validate())
        for name, values in (("dependency", self.dependency_refs), ("evidence", self.evidence_refs),
                             ("assumption", self.assumption_refs)):
            if not isinstance(values, tuple) or any(not isinstance(x, str) or not x.strip() for x in values):
                issues.append("PROOF_" + name.upper() + "_REFS_INVALID")
            elif len(set(values)) != len(values):
                issues.append("PROOF_" + name.upper() + "_REFS_INVALID")
        if not all((self.proof_ref, self.certificate_digest, self.checker_version)):
            issues.append("PROOF_CERTIFICATE_METADATA_REQUIRED")
        if not isinstance(self.proof_kind, ProofKind):
            issues.append("PROOF_KIND_INVALID")
        if self.proof_kind is ProofKind.PARAMETERIZED and not self.parameter_domain_ref:
            issues.append("PARAMETERIZED_PROOF_DOMAIN_REQUIRED")
        if not isinstance(self.instance_ref, str) or (self.instance_ref and not self.instance_ref.strip()):
            issues.append("PROOF_INSTANCE_REF_INVALID")
        return tuple(issues)


@dataclass(frozen=True)
class ScopeExpansionDelta:
    new_scope: LocalScope
    added_object_refs: tuple[str, ...] = ()
    changed_object_refs: tuple[str, ...] = ()
    removed_object_refs: tuple[str, ...] = ()
    changed_dependency_refs: tuple[str, ...] = ()
    added_evidence_refs: tuple[str, ...] = ()
    changed_evidence_refs: tuple[str, ...] = ()
    revoked_evidence_refs: tuple[str, ...] = ()
    changed_assumption_refs: tuple[str, ...] = ()
    rules_changed: bool = False
    semantic_version_changed: bool = False

    def validate(self) -> tuple[str, ...]:
        if not isinstance(self.new_scope, LocalScope):
            return ("SCOPE_DELTA_NEW_SCOPE_INVALID",)
        issues = []
        for name, values in (
            ("object", self.added_object_refs),
            ("changed_object", self.changed_object_refs),
            ("removed_object", self.removed_object_refs),
            ("dependency", self.changed_dependency_refs),
            ("evidence", self.added_evidence_refs),
            ("changed_evidence", self.changed_evidence_refs),
            ("revoked_evidence", self.revoked_evidence_refs),
            ("assumption", self.changed_assumption_refs),
        ):
            if not isinstance(values, tuple) or any(not isinstance(x, str) or not x.strip() for x in values):
                issues.append("SCOPE_DELTA_" + name.upper() + "_REF_INVALID")
            elif len(set(values)) != len(values):
                issues.append("SCOPE_DELTA_" + name.upper() + "_REF_DUPLICATE")
        if type(self.rules_changed) is not bool or type(self.semantic_version_changed) is not bool:
            issues.append("SCOPE_DELTA_CHANGE_FLAGS_INVALID")
        return tuple(issues)




@dataclass(frozen=True)
class ProofImpact:
    proof_ref: str
    impact: ProofImpactKind
    old_scope_digest: str
    new_scope_digest: str
    invalidation_reasons: tuple[str, ...]
    new_instance_validation_required: bool
    historical_proof_retained: bool = True


def assess_proof_impact(proof: LocalProofRecord, delta: ScopeExpansionDelta) -> ProofImpact:
    """Classify proof reuse without silently widening an old proof to a new scope."""
    if not isinstance(proof, LocalProofRecord) or not isinstance(delta, ScopeExpansionDelta):
        raise ValueError("PROOF_IMPACT_INPUT_INVALID")
    issues = proof.validate() + delta.validate() + delta.new_scope.validate()
    if issues:
        raise ValueError("|".join(sorted(set(issues))))
    if proof.scope.scope_id != delta.new_scope.scope_id:
        raise ValueError("PROOF_SCOPE_ID_CANNOT_CHANGE_DURING_EXPANSION")

    reasons = []
    old_scope = proof.scope
    new_scope = delta.new_scope
    object_changes = set(delta.added_object_refs) | set(delta.changed_object_refs) | set(delta.removed_object_refs)
    evidence_changes = (
        set(delta.added_evidence_refs) | set(delta.changed_evidence_refs) |
        set(delta.revoked_evidence_refs)
    )

    if old_scope.claim_ref and new_scope.claim_ref and old_scope.claim_ref != new_scope.claim_ref:
        reasons.append("CLAIM_SCOPE_CHANGED")
    if old_scope.anchor_ref != new_scope.anchor_ref:
        reasons.append("SCOPE_ANCHOR_CHANGED")
    if old_scope.tenant_ref and new_scope.tenant_ref and old_scope.tenant_ref != new_scope.tenant_ref:
        reasons.append("TENANT_BOUNDARY_CHANGED")
    if old_scope.rule_snapshot_ref != new_scope.rule_snapshot_ref:
        reasons.append("RULE_SNAPSHOT_CHANGED")
    if old_scope.observation_limit_ref != new_scope.observation_limit_ref:
        reasons.append("OBSERVATION_LIMIT_CHANGED")
    if old_scope.maximum_converged_boundary_ref != new_scope.maximum_converged_boundary_ref:
        reasons.append("MAXIMUM_CONVERGED_BOUNDARY_CHANGED")
    if old_scope.resource_budget_ref != new_scope.resource_budget_ref:
        reasons.append("RESOURCE_BUDGET_CHANGED")
    if old_scope.target_ref != new_scope.target_ref or old_scope.target_contract_ref != new_scope.target_contract_ref:
        reasons.append("TARGET_CONTRACT_CHANGED")
    if old_scope.precision_ref != new_scope.precision_ref:
        reasons.append("STRUCTURAL_PRECISION_CHANGED")
    if (old_scope.object_domain_digest and new_scope.object_domain_digest
        and old_scope.object_domain_digest != new_scope.object_domain_digest
        and not object_changes):
        reasons.append("OBJECT_DOMAIN_SNAPSHOT_CHANGED_WITHOUT_OBJECT_DELTA")
    if (old_scope.semantic_domain_digest and new_scope.semantic_domain_digest
        and old_scope.semantic_domain_digest != new_scope.semantic_domain_digest):
        reasons.append("SEMANTIC_DOMAIN_SNAPSHOT_CHANGED")
    if old_scope.relation_constraints_digest != new_scope.relation_constraints_digest:
        reasons.append("RELATION_CONSTRAINTS_CHANGED")
    if (old_scope.evidence_domain_digest and new_scope.evidence_domain_digest
        and old_scope.evidence_domain_digest != new_scope.evidence_domain_digest):
        reasons.append("EVIDENCE_DOMAIN_SNAPSHOT_CHANGED")
    if (old_scope.parameter_snapshot_digest and new_scope.parameter_snapshot_digest
        and old_scope.parameter_snapshot_digest != new_scope.parameter_snapshot_digest):
        reasons.append("PRECONDITION_PARAMETER_SNAPSHOT_CHANGED")
    if set(old_scope.assumptions) != set(new_scope.assumptions):
        reasons.append("SCOPE_ASSUMPTIONS_CHANGED")
    if delta.rules_changed or old_scope.rule_version != new_scope.rule_version:
        reasons.append("RULE_SEMANTICS_CHANGED")
    if delta.semantic_version_changed or old_scope.semantic_version != new_scope.semantic_version:
        reasons.append("STRUCTURAL_SEMANTICS_CHANGED")
    if set(proof.dependency_refs) & set(delta.changed_dependency_refs):
        reasons.append("PROOF_DEPENDENCY_CHANGED")
    if set(proof.assumption_refs) & set(delta.changed_assumption_refs):
        reasons.append("PROOF_ASSUMPTION_CHANGED")
    if set(proof.evidence_refs) & (set(delta.revoked_evidence_refs) | set(delta.changed_evidence_refs)):
        reasons.append("PROOF_EVIDENCE_CHANGED")

    universe_changed = old_scope.universe_ref != new_scope.universe_ref
    if universe_changed and not object_changes:
        reasons.append("UNIVERSE_SNAPSHOT_CHANGED_WITHOUT_OBJECT_DELTA")
    elif object_changes and not universe_changed:
        reasons.append("OBJECT_DELTA_WITHOUT_UNIVERSE_SNAPSHOT_CHANGE")

    evidence_snapshot_changed = old_scope.evidence_snapshot_digest != new_scope.evidence_snapshot_digest
    if evidence_snapshot_changed:
        reasons.append("EVIDENCE_SNAPSHOT_CHANGED")
    elif evidence_changes:
        reasons.append("EVIDENCE_DELTA_WITHOUT_SNAPSHOT_CHANGE")

    scope_changed = old_scope.scope_digest != new_scope.scope_digest
    if scope_changed and not reasons and not object_changes and not evidence_changes:
        reasons.append("UNCLASSIFIED_SCOPE_CHANGE")
    if not scope_changed and (object_changes or evidence_changes or delta.changed_dependency_refs
        or delta.changed_assumption_refs or delta.rules_changed or delta.semantic_version_changed):
        reasons.append("DELTA_REPORTED_WITHOUT_SCOPE_VERSION_CHANGE")

    if reasons:
        impact = ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    elif object_changes and proof.proof_kind is ProofKind.PARAMETERIZED:
        impact = ProofImpactKind.PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK
    else:
        impact = ProofImpactKind.PRESERVED_OLD_SCOPE_ONLY
    return ProofImpact(
        proof.proof_ref, impact, old_scope.scope_digest, new_scope.scope_digest,
        tuple(sorted(set(reasons))), True, True,
    )


class ReductionBranch(str, Enum):
    STANDARD = "STANDARD"
    TEMPORARY_LOCAL_ONTOLOGY = "TEMPORARY_LOCAL_ONTOLOGY"
    NON_DECISIONAL = "NON_DECISIONAL"
    PARADOX_CONFLICT = "PARADOX_CONFLICT"
    MULTI_STRUCTURE = "MULTI_STRUCTURE"


class LogicLayer(str, Enum):
    ONTOLOGICAL = "ONTOLOGICAL"
    APPLICATION_ADAPTATION = "APPLICATION_ADAPTATION"
    LOCAL_ONTOLOGY = "LOCAL_ONTOLOGY"


class ParadoxTrigger(str, Enum):
    SYSTEM_CYCLE = "SYSTEM_CYCLE"
    SELF_REFERENCE = "SELF_REFERENCE"
    SEMANTIC_CONTRADICTION = "SEMANTIC_CONTRADICTION"


@dataclass(frozen=True)
class ReductionAnchor:
    target_ref: str
    semantic_base_ref: str
    scope_id: str
    semantic_version: str
    logic_layer: LogicLayer
    requested_branch: ReductionBranch = ReductionBranch.STANDARD
    step1_complete: bool = False
    steps1_to3_complete: bool = False
    stable_reference: bool = False
    m1_status: CheckStatus = CheckStatus.UNKNOWN
    m2_status: CheckStatus = CheckStatus.UNKNOWN
    m3_status: CheckStatus = CheckStatus.UNKNOWN
    target_identity_only: bool = False
    requires_complement_exhaustiveness: bool = True
    objective_observation_limit_ref: str = ""
    maximum_converged_boundary_ref: str = ""
    falsifiability_refs: tuple[str, ...] = ()
    update_policy_ref: str = ""
    paradox_trigger: ParadoxTrigger | None = None
    paradox_structure_refs: tuple[str, ...] = ()
    truth_repair_requested: bool = False
    participant_structure_refs: tuple[str, ...] = ()
    participants_independently_locked: bool = False
    necessary_relation_evidence_refs: tuple[str, ...] = ()
    dynamics: StructureDynamics = StructureDynamics.STATIC
    temporal_binding: TemporalBinding = TemporalBinding.NON_TEMPORAL


@dataclass(frozen=True)
class ReductionBranchDecision:
    branch: ReductionBranch
    allowed: bool
    issues: tuple[str, ...]
    m1_enforced: bool
    m2_enforced: bool
    m3_identity_checks_enforced: bool
    m3_complement_exhaustiveness_enforced: bool
    mandatory_label: str
    scope_id: str
    invalidation_conditions: tuple[str, ...]


def select_reduction_branch(anchor: ReductionAnchor) -> ReductionBranchDecision:
    """Validate explicit special-branch triggers; default to the standard path."""
    if not isinstance(anchor, ReductionAnchor):
        raise TypeError("REDUCTION_ANCHOR_TYPE_INVALID")
    issues = []
    if not all(isinstance(x, str) and x.strip() for x in
        (anchor.target_ref, anchor.semantic_base_ref, anchor.scope_id, anchor.semantic_version)):
        issues.append("REDUCTION_ANCHOR_FIELDS_REQUIRED")
    if not isinstance(anchor.requested_branch, ReductionBranch):
        issues.append("REDUCTION_BRANCH_INVALID")
    for name, value in (("step1_complete", anchor.step1_complete),
        ("steps1_to3_complete", anchor.steps1_to3_complete), ("stable_reference", anchor.stable_reference),
        ("target_identity_only", anchor.target_identity_only),
        ("requires_complement_exhaustiveness", anchor.requires_complement_exhaustiveness),
        ("participants_independently_locked", anchor.participants_independently_locked),
        ("truth_repair_requested", anchor.truth_repair_requested)):
        if type(value) is not bool:
            issues.append("REDUCTION_ANCHOR_FLAG_INVALID:" + name)
    for name, value in (("m1_status", anchor.m1_status), ("m2_status", anchor.m2_status),
        ("m3_status", anchor.m3_status)):
        if not isinstance(value, CheckStatus):
            issues.append("REDUCTION_ANCHOR_CHECK_STATUS_INVALID:" + name)
    for name, values in (("falsifiability", anchor.falsifiability_refs),
        ("paradox_structure", anchor.paradox_structure_refs),
        ("participant_structure", anchor.participant_structure_refs),
        ("necessary_relation_evidence", anchor.necessary_relation_evidence_refs)):
        if (not isinstance(values, tuple) or any(not isinstance(x, str) or not x.strip() for x in values)
            or len(set(values)) != len(values)):
            issues.append("REDUCTION_ANCHOR_REFERENCE_SET_INVALID:" + name)
    for name, value in (("objective_observation_limit_ref", anchor.objective_observation_limit_ref),
        ("maximum_converged_boundary_ref", anchor.maximum_converged_boundary_ref),
        ("update_policy_ref", anchor.update_policy_ref)):
        if not isinstance(value, str):
            issues.append("REDUCTION_ANCHOR_REFERENCE_INVALID:" + name)
    if anchor.paradox_trigger is not None and not isinstance(anchor.paradox_trigger, ParadoxTrigger):
        issues.append("REDUCTION_PARADOX_TRIGGER_INVALID")
    if not isinstance(anchor.logic_layer, LogicLayer):
        issues.append("REDUCTION_LOGIC_LAYER_INVALID")
    if not isinstance(anchor.dynamics, StructureDynamics) or not isinstance(anchor.temporal_binding, TemporalBinding):
        issues.append("STRUCTURE_AXES_MUST_BE_INDEPENDENTLY_TYPED")
    branch = anchor.requested_branch
    m1 = anchor.m1_status is CheckStatus.PASS
    m2 = anchor.m2_status is CheckStatus.PASS
    m3 = anchor.m3_status is CheckStatus.PASS
    if branch is ReductionBranch.STANDARD:
        if not anchor.step1_complete:
            issues.append("STANDARD_BRANCH_REQUIRES_STEP1_ANCHOR")
        if not (m1 and m2 and m3):
            issues.append("STANDARD_BRANCH_REQUIRES_M1_M2_M3")
    elif branch is ReductionBranch.TEMPORARY_LOCAL_ONTOLOGY:
        if anchor.logic_layer is not LogicLayer.LOCAL_ONTOLOGY:
            issues.append("TEMPORARY_LOCAL_BRANCH_REQUIRES_LOCAL_ONTOLOGY_LAYER")
        if not anchor.steps1_to3_complete:
            issues.append("TEMPORARY_LOCAL_BRANCH_REQUIRES_STEPS1_TO3")
        if not anchor.stable_reference:
            issues.append("TEMPORARY_LOCAL_BRANCH_REQUIRES_STABLE_REFERENCE")
        if not all((anchor.objective_observation_limit_ref, anchor.maximum_converged_boundary_ref,
                    anchor.update_policy_ref, anchor.falsifiability_refs)):
            issues.append("TEMPORARY_LOCAL_BRANCH_BOUNDARY_FALSIFIABILITY_AND_UPDATE_REQUIRED")
        if not (m1 and m2 and m3):
            issues.append("TEMPORARY_LOCAL_BRANCH_REQUIRES_M1_M2_M3")
    elif branch is ReductionBranch.NON_DECISIONAL:
        if not anchor.step1_complete or not anchor.stable_reference:
            issues.append("NON_DECISIONAL_BRANCH_REQUIRES_STEP1_STABLE_ANCHOR")
        if not anchor.target_identity_only or anchor.requires_complement_exhaustiveness:
            issues.append("NON_DECISIONAL_BRANCH_MUST_ONLY_LOCK_TARGET_IDENTITY")
        if not (m1 and m2):
            issues.append("NON_DECISIONAL_BRANCH_REQUIRES_M1_M2")
        if not m3:
            issues.append("NON_DECISIONAL_BRANCH_REQUIRES_M3_FOR_CORE_IDENTITY_CHECKS")
    elif branch is ReductionBranch.PARADOX_CONFLICT:
        if not anchor.step1_complete or not anchor.stable_reference:
            issues.append("PARADOX_BRANCH_REQUIRES_STEP1_STABLE_ANCHOR")
        if not isinstance(anchor.paradox_trigger, ParadoxTrigger):
            issues.append("PARADOX_BRANCH_REQUIRES_OBJECTIVE_TRIGGER")
        if not anchor.paradox_structure_refs:
            issues.append("PARADOX_BRANCH_REQUIRES_CONFLICT_STRUCTURE_REFERENCES")
        if anchor.truth_repair_requested:
            issues.append("PARADOX_BRANCH_FORBIDS_TRUTH_REPAIR")
        if not (m1 and m2 and m3):
            issues.append("PARADOX_BRANCH_REQUIRES_M1_M2_M3")
    elif branch is ReductionBranch.MULTI_STRUCTURE:
        if not anchor.step1_complete:
            issues.append("MULTI_STRUCTURE_BRANCH_REQUIRES_STEP1_ANCHOR")
        if (not isinstance(anchor.participant_structure_refs, tuple)
            or any(not isinstance(x, str) or not x.strip() for x in anchor.participant_structure_refs)
            or len(set(anchor.participant_structure_refs)) < 2):
            issues.append("MULTI_STRUCTURE_BRANCH_REQUIRES_TWO_DISTINCT_STRUCTURES")
        if not anchor.participants_independently_locked:
            issues.append("MULTI_STRUCTURE_BRANCH_REQUIRES_INDEPENDENT_STRUCTURE_LOCKS")
        if not anchor.necessary_relation_evidence_refs:
            issues.append("MULTI_STRUCTURE_BRANCH_REQUIRES_RELATION_EVIDENCE")
        if not (m1 and m2 and m3):
            issues.append("MULTI_STRUCTURE_BRANCH_REQUIRES_M1_M2_M3")
    else:
        issues.append("REDUCTION_BRANCH_INVALID")
    allowed = not issues
    m3_exhaustive = allowed and branch is not ReductionBranch.NON_DECISIONAL
    labels = {
        ReductionBranch.STANDARD: "STANDARD_REDUCTION",
        ReductionBranch.TEMPORARY_LOCAL_ONTOLOGY: "TEMPORARY_LOCAL_ONTOLOGY",
        ReductionBranch.NON_DECISIONAL: "NON_DECISIONAL_SINGLE_STRUCTURE_ADAPTATION",
        ReductionBranch.PARADOX_CONFLICT: "PARADOX_TOPOLOGY_NOT_TRUTH_REPAIR",
        ReductionBranch.MULTI_STRUCTURE: "MULTI_STRUCTURE_RELATION_CLOSURE",
    }
    invalidations = {
        ReductionBranch.TEMPORARY_LOCAL_ONTOLOGY: ("OBSERVATION_BOUNDARY_EXPANDED", "FALSIFIABILITY_CONDITION_TRIGGERED",
            "SCOPE_OR_PARAMETER_BOUNDARY_CHANGED", "FULL_CORE_BOUNDARY_NOW_DERIVABLE"),
        ReductionBranch.NON_DECISIONAL: ("COMPLEMENT_EXHAUSTIVENESS_REQUIRED", "SCOPE_OR_TARGET_CHANGED"),
        ReductionBranch.PARADOX_CONFLICT: ("TRIGGER_MISMATCH", "SEMANTIC_BOUNDARY_CHANGED", "TRUTH_REPAIR_ATTEMPTED"),
        ReductionBranch.MULTI_STRUCTURE: ("PARTICIPANT_IDENTITY_CHANGED", "RELATION_EVIDENCE_REVOKED", "RELATION_SCOPE_CHANGED"),
        ReductionBranch.STANDARD: ("ANCHOR_OR_SEMANTIC_VERSION_CHANGED",),
    }
    return ReductionBranchDecision(branch, allowed, tuple(sorted(set(issues))), m1, m2,
        allowed and m3, m3_exhaustive, labels[branch] if isinstance(branch, ReductionBranch) and branch in labels else "INVALID",
        anchor.scope_id, invalidations.get(branch, ()) if isinstance(branch, ReductionBranch) else ())


def bind_reduction_branch_meta_logic(
    base: MetaLogicContext,
    anchor: ReductionAnchor,
    decision: ReductionBranchDecision,
) -> MetaLogicContext:
    """Bind an admitted local-reduction branch to the operation-level meta-logic gate.

    This prevents a local M3 scope decision from remaining a detached annotation.
    Paradox-special execution remains unsupported until its dedicated typed protocol exists.
    """
    if not isinstance(base, MetaLogicContext) or not isinstance(anchor, ReductionAnchor) or not isinstance(decision, ReductionBranchDecision):
        raise TypeError("REDUCTION_META_LOGIC_BINDING_INPUT_INVALID")
    recomputed = select_reduction_branch(anchor)
    if decision != recomputed:
        raise ValueError("REDUCTION_BRANCH_DECISION_NOT_REPRODUCIBLE")
    if not decision.allowed or decision.branch is not anchor.requested_branch or decision.scope_id != anchor.scope_id:
        raise ValueError("REDUCTION_BRANCH_NOT_ADMITTED_OR_SCOPE_MISMATCH")
    if decision.branch is ReductionBranch.PARADOX_CONFLICT:
        raise ValueError("PARADOX_PROTOCOL_NOT_IMPLEMENTED_IN_OPERATION_KERNEL")
    if not decision.m1_enforced or not decision.m2_enforced or not decision.m3_identity_checks_enforced:
        raise ValueError("REDUCTION_BRANCH_META_LOGIC_AXIOMS_NOT_ENFORCED")
    if decision.branch is ReductionBranch.NON_DECISIONAL:
        if decision.m3_complement_exhaustiveness_enforced:
            raise ValueError("NON_DECISIONAL_BRANCH_MUST_LIMIT_COMPLEMENT_EXHAUSTIVENESS")
        return replace(base,
            m1_identity=anchor.m1_status,
            m2_noncontradiction=anchor.m2_status,
            m3_excluded_middle=anchor.m3_status,
            m3_identity_check=anchor.m3_status,
            m3_complement_exhaustiveness=CheckStatus.UNKNOWN,
            protocol_mode=ProtocolMode.NON_JUDGMENTAL_SINGLE_STRUCTURE,
            protocol_switch_anchored=True,
            protocol_switch_scope_ref=anchor.scope_id,
            target_identity_only=True,
            requires_complement_exhaustiveness=False,
            special_branch_ref=decision.mandatory_label + ":" + decision.scope_id)
    if not decision.m3_complement_exhaustiveness_enforced:
        raise ValueError("CLASSICAL_REDUCTION_BRANCH_REQUIRES_M3_COMPLEMENT_EXHAUSTIVENESS")
    return replace(base,
        m1_identity=anchor.m1_status,
        m2_noncontradiction=anchor.m2_status,
        m3_excluded_middle=anchor.m3_status,
        m3_identity_check=anchor.m3_status,
        m3_complement_exhaustiveness=anchor.m3_status,
        protocol_mode=ProtocolMode.CLASSICAL_BIVALENT,
        protocol_switch_anchored=False,
        protocol_switch_scope_ref="",
        target_identity_only=False,
        requires_complement_exhaustiveness=True,
        special_branch_ref="")
