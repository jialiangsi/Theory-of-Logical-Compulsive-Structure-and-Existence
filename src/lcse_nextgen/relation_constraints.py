"""Evidence-bound finite relation graph and R(S_n) constraint evaluation.

This module keeps relation constraints separate from each structure's P(S)
identity predicate set. Missing edge evidence remains UNKNOWN; it is never
silently interpreted as a closed-world FALSE.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from collections import deque
from itertools import combinations

from .eag_ps import digest
from .evidence import EvidenceGraph
from .model import FourValue
from .open_domain_scope import EvidenceDomainSnapshot, OpenDomainScopeSnapshot


MAX_RELATION_EDGE_CELLS = 65_536
MAX_RELATION_CONSTRAINTS = 4_096


class RelationConstraintKind(str, Enum):
    EDGE_REQUIRED = "EDGE_REQUIRED"
    EDGE_FORBIDDEN = "EDGE_FORBIDDEN"
    FUNCTIONAL = "FUNCTIONAL"
    TOTAL = "TOTAL"
    IRREFLEXIVE = "IRREFLEXIVE"
    SYMMETRIC = "SYMMETRIC"
    ACYCLIC = "ACYCLIC"
    REFLEXIVE = "REFLEXIVE"
    ASYMMETRIC = "ASYMMETRIC"
    ANTISYMMETRIC = "ANTISYMMETRIC"
    TRANSITIVE = "TRANSITIVE"


@dataclass(frozen=True, order=True)
class RelationEdgeValue:
    relation_ref: str
    source_ref: str
    target_ref: str
    value: FourValue
    evidence_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class RelationGraphSnapshot:
    scope_digest: str
    evidence_snapshot_digest: str
    evaluated_at: str
    object_refs: tuple[str, ...]
    relation_refs: tuple[str, ...]
    edges: tuple[RelationEdgeValue, ...]

    def validate(self) -> tuple[str, ...]:
        issues = []
        for value in (self.scope_digest, self.evidence_snapshot_digest):
            if (
                not isinstance(value, str) or len(value) != 64
                or any(ch not in "0123456789abcdef" for ch in value)
            ):
                issues.append("RELATION_GRAPH_DIGEST_INVALID")
        try:
            instant = datetime.fromisoformat(self.evaluated_at.replace("Z", "+00:00"))
            if instant.tzinfo is None or instant.utcoffset() is None:
                raise ValueError
        except (AttributeError, TypeError, ValueError, OverflowError):
            issues.append("RELATION_GRAPH_TIME_INVALID")
        if (
            not isinstance(self.object_refs, tuple) or not self.object_refs
            or any(not isinstance(ref, str) or not ref.strip() for ref in self.object_refs)
            or self.object_refs != tuple(sorted(set(self.object_refs)))
        ):
            issues.append("RELATION_GRAPH_OBJECT_DOMAIN_INVALID")
        if (
            not isinstance(self.relation_refs, tuple) or not self.relation_refs
            or any(not isinstance(ref, str) or not ref.strip() for ref in self.relation_refs)
            or self.relation_refs != tuple(sorted(set(self.relation_refs)))
        ):
            issues.append("RELATION_GRAPH_RELATION_DOMAIN_INVALID")
        if not isinstance(self.edges, tuple) or any(
            not isinstance(edge, RelationEdgeValue) for edge in self.edges
        ):
            issues.append("RELATION_GRAPH_EDGES_INVALID")
        else:
            edge_refs_valid = all(
                isinstance(edge.relation_ref, str) and edge.relation_ref
                and isinstance(edge.source_ref, str) and edge.source_ref
                and isinstance(edge.target_ref, str) and edge.target_ref
                for edge in self.edges
            )
            if not edge_refs_valid:
                issues.append("RELATION_GRAPH_EDGE_REFERENCE_INVALID")
            else:
                expected = {
                    (relation_ref, source_ref, target_ref)
                    for relation_ref in self.relation_refs
                    for source_ref in self.object_refs
                    for target_ref in self.object_refs
                }
                actual = {
                    (edge.relation_ref, edge.source_ref, edge.target_ref)
                    for edge in self.edges
                }
                if actual != expected or len(actual) != len(self.edges):
                    issues.append("RELATION_GRAPH_EDGE_COVERAGE_INVALID")
            if self.edges != tuple(sorted(self.edges, key=lambda edge: (
                edge.relation_ref, edge.source_ref, edge.target_ref,
            ))):
                issues.append("RELATION_GRAPH_EDGE_ORDER_INVALID")
            for edge in self.edges:
                if not isinstance(edge.value, FourValue):
                    issues.append("RELATION_GRAPH_EDGE_VALUE_INVALID")
                if (
                    not isinstance(edge.evidence_refs, tuple)
                    or any(not isinstance(ref, str) or not ref.strip() for ref in edge.evidence_refs)
                    or edge.evidence_refs != tuple(sorted(set(edge.evidence_refs)))
                ):
                    issues.append("RELATION_GRAPH_EDGE_EVIDENCE_REFS_INVALID")
        return tuple(sorted(set(issues)))

    @property
    def snapshot_digest(self) -> str:
        issues = self.validate()
        if issues:
            raise ValueError("|".join(issues))
        return digest(asdict(self))

    def edge_value(self, relation_ref: str, source_ref: str, target_ref: str) -> FourValue:
        for edge in self.edges:
            if (
                edge.relation_ref == relation_ref
                and edge.source_ref == source_ref
                and edge.target_ref == target_ref
            ):
                return edge.value
        raise KeyError("RELATION_GRAPH_EDGE_NOT_FOUND")

    @classmethod
    def from_scope_and_evidence_snapshot(
        cls,
        scope: OpenDomainScopeSnapshot,
        evidence_snapshot: Any,
        *,
        evidence_verifier: Any,
        now: datetime,
        revocation_verifier: Any | None = None,
    ) -> "RelationGraphSnapshot":
        """Build the finite relation matrix from signed evidence in the declared scope."""
        if not isinstance(scope, OpenDomainScopeSnapshot) or scope.validate():
            raise ValueError("RELATION_GRAPH_SCOPE_INVALID")
        if not callable(getattr(evidence_verifier, "verify", None)):
            raise ValueError("RELATION_GRAPH_EVIDENCE_VERIFIER_REQUIRED")
        evidence_tenant_ref = getattr(evidence_snapshot, "tenant_ref", "")
        if (
            not isinstance(evidence_tenant_ref, str)
            or evidence_tenant_ref != scope.tenant_ref
        ):
            raise ValueError("RELATION_GRAPH_EVIDENCE_TENANT_MISMATCH")
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("RELATION_GRAPH_CLOCK_INVALID")
        if any(not hasattr(evidence_snapshot, name) for name in (
            "claims", "records", "verification_receipts", "snapshot_digest", "created_at",
        )):
            raise ValueError("RELATION_GRAPH_EVIDENCE_SNAPSHOT_INVALID")

        projected_evidence = EvidenceDomainSnapshot.from_evidence_store_snapshot(
            evidence_snapshot,
            claim_ids=scope.claim_refs,
            scope_id=scope.scope_id,
        )
        if (
            projected_evidence.snapshot_ref != scope.evidence_domain.snapshot_ref
            or projected_evidence.entries != scope.evidence_domain.entries
        ):
            raise ValueError("RELATION_GRAPH_EVIDENCE_SCOPE_SNAPSHOT_MISMATCH")
        graph = EvidenceGraph(
            evidence_snapshot.claims,
            evidence_snapshot.records,
            verification_receipts=evidence_snapshot.verification_receipts,
            revocation_receipts=getattr(evidence_snapshot, "revocation_receipts", ()),
            verifier=evidence_verifier,
            revocation_verifier=revocation_verifier,
        )
        object_refs = tuple(sorted(entry.object_ref for entry in scope.object_domain.entries))
        relation_refs = tuple(sorted(
            binding.semantic_ref for binding in scope.semantic_domain.bindings
            if binding.kind == "RELATION"
        ))
        if not relation_refs:
            raise ValueError("RELATION_GRAPH_NO_DECLARED_RELATIONS")
        edge_cells = len(object_refs) * len(object_refs) * len(relation_refs)
        if edge_cells > MAX_RELATION_EDGE_CELLS:
            raise ValueError("RELATION_GRAPH_EDGE_BUDGET_EXCEEDED")
        object_set = set(object_refs)
        relation_set = set(relation_refs)
        claims_by_edge: dict[tuple[str, str, str], list[str]] = {}
        allowed_claims = set(scope.claim_refs)
        for claim in graph.claims.values():
            if claim.scope_id != scope.scope_id or claim.predicate_ref not in relation_set:
                continue
            if claim.claim_id not in allowed_claims:
                raise ValueError("RELATION_GRAPH_CLAIM_NOT_BOUND_TO_SCOPE")
            if claim.semantics_version != scope.semantic_domain.semantic_version:
                raise ValueError("RELATION_GRAPH_SEMANTIC_VERSION_MISMATCH")
            if claim.subject_ref not in object_set or claim.object_ref not in object_set:
                raise ValueError("RELATION_GRAPH_EDGE_OUTSIDE_OBJECT_DOMAIN")
            key = (claim.predicate_ref, claim.subject_ref, claim.object_ref)
            claims_by_edge.setdefault(key, []).append(claim.claim_id)

        edges = []
        for relation_ref in relation_refs:
            for source_ref in object_refs:
                for target_ref in object_refs:
                    claim_ids = sorted(claims_by_edge.get(
                        (relation_ref, source_ref, target_ref), (),
                    ))
                    assessed_values = []
                    edge_evidence_refs: set[str] = set()
                    for claim_id in claim_ids:
                        assessment = graph.assess(
                            claim_id, scope.scope_id, now=now,
                            subject_ref=source_ref,
                        )
                        assessed_values.append(assessment.value)
                        edge_evidence_refs.update(assessment.supporting_refs)
                        edge_evidence_refs.update(assessment.refuting_refs)
                    value = FourValue.from_bits(
                        any(item in (FourValue.TRUE, FourValue.CONFLICT) for item in assessed_values),
                        any(item in (FourValue.FALSE, FourValue.CONFLICT) for item in assessed_values),
                    )
                    edges.append(RelationEdgeValue(
                        relation_ref, source_ref, target_ref, value,
                        tuple(sorted(edge_evidence_refs)),
                    ))
        result = cls(
            scope.scope_digest,
            evidence_snapshot.snapshot_digest,
            now.astimezone(timezone.utc).isoformat(),
            object_refs,
            relation_refs,
            tuple(sorted(edges, key=lambda edge: (
                edge.relation_ref, edge.source_ref, edge.target_ref,
            ))),
        )
        issues = result.validate()
        if issues:
            raise ValueError("|".join(issues))
        return result


@dataclass(frozen=True)
class RelationConstraint:
    constraint_ref: str
    relation_ref: str
    kind: RelationConstraintKind
    source_ref: str = ""
    target_ref: str = ""

    def validate(self, graph: RelationGraphSnapshot) -> tuple[str, ...]:
        issues = []
        if not isinstance(self.constraint_ref, str) or not self.constraint_ref.strip():
            issues.append("RELATION_CONSTRAINT_REF_REQUIRED")
        if self.relation_ref not in graph.relation_refs:
            issues.append("RELATION_CONSTRAINT_RELATION_OUT_OF_SCOPE")
        if not isinstance(self.kind, RelationConstraintKind):
            issues.append("RELATION_CONSTRAINT_KIND_INVALID")
        if self.kind in {
            RelationConstraintKind.EDGE_REQUIRED, RelationConstraintKind.EDGE_FORBIDDEN,
        }:
            if self.source_ref not in graph.object_refs or self.target_ref not in graph.object_refs:
                issues.append("RELATION_CONSTRAINT_EDGE_ENDPOINT_OUT_OF_SCOPE")
        elif self.source_ref or self.target_ref:
            issues.append("RELATION_CONSTRAINT_UNEXPECTED_EDGE_ENDPOINTS")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class RelationConstraintResult:
    constraint_ref: str
    kind: RelationConstraintKind
    value: FourValue
    evidence_refs: tuple[str, ...]
    reason_code: str


@dataclass(frozen=True)
class RelationConstraintEvaluation:
    graph_digest: str
    results: tuple[RelationConstraintResult, ...]
    overall: FourValue

    @property
    def evaluation_digest(self) -> str:
        return digest(asdict(self))


def _conjoin(values: tuple[FourValue, ...]) -> FourValue:
    result = FourValue.TRUE
    for value in values:
        result = result.conjunction(value)
    return result


def _has_cycle(objects: tuple[str, ...], edges: set[tuple[str, str]]) -> bool:
    adjacency = {ref: [] for ref in objects}
    indegree = {ref: 0 for ref in objects}
    for source_ref, target_ref in edges:
        adjacency[source_ref].append(target_ref)
        indegree[target_ref] += 1
    ready = deque(ref for ref in objects if indegree[ref] == 0)
    visited_count = 0
    while ready:
        source_ref = ready.popleft()
        visited_count += 1
        for target_ref in adjacency[source_ref]:
            indegree[target_ref] -= 1
            if indegree[target_ref] == 0:
                ready.append(target_ref)
    return visited_count != len(objects)


def _evaluate_one(
    graph: RelationGraphSnapshot, constraint: RelationConstraint,
) -> RelationConstraintResult:
    edges = tuple(edge for edge in graph.edges if edge.relation_ref == constraint.relation_ref)
    refs = tuple(sorted({ref for edge in edges for ref in edge.evidence_refs}))
    kind = constraint.kind
    if kind is RelationConstraintKind.EDGE_REQUIRED:
        value = graph.edge_value(constraint.relation_ref, constraint.source_ref, constraint.target_ref)
        return RelationConstraintResult(
            constraint.constraint_ref, kind, value,
            next(edge.evidence_refs for edge in edges
                 if edge.source_ref == constraint.source_ref and edge.target_ref == constraint.target_ref),
            "EDGE_MUST_BE_SUPPORTED",
        )
    if kind is RelationConstraintKind.EDGE_FORBIDDEN:
        value = graph.edge_value(constraint.relation_ref, constraint.source_ref, constraint.target_ref).negate()
        return RelationConstraintResult(
            constraint.constraint_ref, kind, value,
            next(edge.evidence_refs for edge in edges
                 if edge.source_ref == constraint.source_ref and edge.target_ref == constraint.target_ref),
            "EDGE_MUST_BE_EXPLICITLY_REFUTED",
        )
    if kind is RelationConstraintKind.FUNCTIONAL:
        per_source = []
        for source_ref in graph.object_refs:
            values = tuple(graph.edge_value(constraint.relation_ref, source_ref, target_ref)
                           for target_ref in graph.object_refs)
            true_count = sum(value is FourValue.TRUE for value in values)
            if true_count > 1:
                per_source.append(FourValue.FALSE)
            elif FourValue.CONFLICT in values:
                per_source.append(FourValue.CONFLICT)
            elif FourValue.UNKNOWN in values:
                per_source.append(FourValue.UNKNOWN)
            else:
                per_source.append(FourValue.TRUE)
        value = _conjoin(tuple(per_source))
        reason = "AT_MOST_ONE_OUTGOING_EDGE_PER_SOURCE"
    elif kind is RelationConstraintKind.TOTAL:
        per_source = []
        for source_ref in graph.object_refs:
            values = tuple(graph.edge_value(constraint.relation_ref, source_ref, target_ref)
                           for target_ref in graph.object_refs)
            if FourValue.TRUE in values:
                per_source.append(FourValue.TRUE)
            elif FourValue.CONFLICT in values:
                per_source.append(FourValue.CONFLICT)
            elif FourValue.UNKNOWN in values:
                per_source.append(FourValue.UNKNOWN)
            else:
                per_source.append(FourValue.FALSE)
        value = _conjoin(tuple(per_source))
        reason = "AT_LEAST_ONE_OUTGOING_EDGE_PER_SOURCE"
    elif kind is RelationConstraintKind.IRREFLEXIVE:
        values = tuple(graph.edge_value(constraint.relation_ref, ref, ref)
                       for ref in graph.object_refs)
        value = _conjoin(tuple(item.negate() for item in values))
        reason = "NO_SELF_RELATION_EDGES"
    elif kind is RelationConstraintKind.SYMMETRIC:
        values = []
        for left, right in combinations(graph.object_refs, 2):
            forward = graph.edge_value(constraint.relation_ref, left, right)
            reverse = graph.edge_value(constraint.relation_ref, right, left)
            if FourValue.CONFLICT in (forward, reverse):
                values.append(FourValue.CONFLICT)
            elif forward is reverse:
                values.append(FourValue.TRUE)
            elif FourValue.TRUE in (forward, reverse) and FourValue.FALSE in (forward, reverse):
                values.append(FourValue.FALSE)
            else:
                values.append(FourValue.UNKNOWN)
        value = _conjoin(tuple(values))
        reason = "RECIPROCAL_EDGE_STATUS_MUST_MATCH"
    elif kind is RelationConstraintKind.REFLEXIVE:
        values = tuple(graph.edge_value(constraint.relation_ref, ref, ref)
                       for ref in graph.object_refs)
        value = _conjoin(values)
        reason = "EVERY_OBJECT_MUST_HAVE_A_SELF_EDGE"
    elif kind in {RelationConstraintKind.ASYMMETRIC, RelationConstraintKind.ANTISYMMETRIC}:
        values = []
        if kind is RelationConstraintKind.ASYMMETRIC:
            for ref in graph.object_refs:
                values.append(graph.edge_value(constraint.relation_ref, ref, ref).negate())
        for left, right in combinations(graph.object_refs, 2):
            forward = graph.edge_value(constraint.relation_ref, left, right)
            reverse = graph.edge_value(constraint.relation_ref, right, left)
            if FourValue.CONFLICT in (forward, reverse):
                values.append(FourValue.CONFLICT)
            elif forward is FourValue.TRUE and reverse is FourValue.TRUE:
                values.append(FourValue.FALSE)
            elif FourValue.FALSE in (forward, reverse):
                values.append(FourValue.TRUE)
            else:
                values.append(FourValue.UNKNOWN)
        value = _conjoin(tuple(values))
        reason = ("NO_SELF_OR_RECIPROCAL_EDGES" if kind is RelationConstraintKind.ASYMMETRIC
                  else "NO_RECIPROCAL_EDGES_FOR_DISTINCT_OBJECTS")
    elif kind is RelationConstraintKind.TRANSITIVE:
        if len(graph.object_refs) ** 3 > MAX_RELATION_EDGE_CELLS * 16:
            raise ValueError("RELATION_CONSTRAINT_TRIPLE_BUDGET_EXCEEDED")
        values = []
        for left in graph.object_refs:
            for middle in graph.object_refs:
                first = graph.edge_value(constraint.relation_ref, left, middle)
                for right in graph.object_refs:
                    second = graph.edge_value(constraint.relation_ref, middle, right)
                    conclusion = graph.edge_value(constraint.relation_ref, left, right)
                    if FourValue.FALSE in (first, second) or conclusion is FourValue.TRUE:
                        values.append(FourValue.TRUE)
                    elif FourValue.CONFLICT in (first, second, conclusion):
                        values.append(FourValue.CONFLICT)
                    elif first is FourValue.TRUE and second is FourValue.TRUE:
                        values.append(conclusion)
                    else:
                        values.append(FourValue.UNKNOWN)
        value = _conjoin(tuple(values))
        reason = "TWO_STEP_RELATION_PATH_REQUIRES_DIRECT_EDGE"
    elif kind is RelationConstraintKind.ACYCLIC:
        true_edges = {
            (edge.source_ref, edge.target_ref) for edge in edges
            if edge.value is FourValue.TRUE
        }
        if _has_cycle(graph.object_refs, true_edges):
            value = FourValue.FALSE
        elif any(edge.value is FourValue.CONFLICT for edge in edges):
            value = FourValue.CONFLICT
        elif any(edge.value is FourValue.UNKNOWN for edge in edges):
            value = FourValue.UNKNOWN
        else:
            value = FourValue.TRUE
        reason = "DIRECTED_RELATION_GRAPH_MUST_BE_ACYCLIC"
    else:
        raise ValueError("RELATION_CONSTRAINT_KIND_UNSUPPORTED")
    return RelationConstraintResult(
        constraint.constraint_ref, kind, value, refs, reason,
    )


def evaluate_relation_constraints(
    graph: RelationGraphSnapshot,
    constraints: tuple[RelationConstraint, ...],
) -> RelationConstraintEvaluation:
    """Evaluate R(S_n) constraints independently of per-structure P(S)."""
    if not isinstance(graph, RelationGraphSnapshot) or graph.validate():
        raise ValueError("RELATION_CONSTRAINT_GRAPH_INVALID")
    if (
        not isinstance(constraints, tuple) or not constraints
        or len(constraints) > MAX_RELATION_CONSTRAINTS
        or any(not isinstance(item, RelationConstraint) for item in constraints)
    ):
        raise ValueError("RELATION_CONSTRAINTS_REQUIRED_OR_BUDGET_EXCEEDED")
    if len({item.constraint_ref for item in constraints}) != len(constraints):
        raise ValueError("RELATION_CONSTRAINT_DUPLICATE_REF")
    ordered = tuple(sorted(constraints, key=lambda item: item.constraint_ref))
    for item in ordered:
        issues = item.validate(graph)
        if issues:
            raise ValueError("|".join(issues))
    results = tuple(_evaluate_one(graph, item) for item in ordered)
    overall = _conjoin(tuple(result.value for result in results))
    return RelationConstraintEvaluation(graph.snapshot_digest, results, overall)
