from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceRecord, EvidenceVerification, HMACEvidenceVerifier,
)
from lcse_nextgen.model import FourValue
from lcse_nextgen.open_domain_scope import EvidenceDomainSnapshot
from lcse_nextgen.relation_constraints import (
    RelationConstraint, RelationConstraintKind, RelationEdgeValue, RelationGraphSnapshot,
    evaluate_relation_constraints,
)
from test_open_domain_scope import make_scope


NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
VERIFIER = HMACEvidenceVerifier(
    b"relation-graph-test-key-32-bytes-minimum!!",
    "relation-graph-test-verifier:v1",
)


def make_relation_graph(edge_facts):
    relation_claims = []
    records = []
    for index, (source, target, polarity, family) in enumerate(edge_facts):
        claim_id = f"claim:edge:{index}:{source}:{target}"
        relation_claims.append(ClaimRecord(
            claim_id, source, "relation:owns", target, "scope:accounts", "sem:v1",
        ))
        payload = {"source": source, "target": target, "polarity": polarity, "index": index}
        records.append(EvidenceRecord(
            f"evidence:edge:{index}", claim_id, polarity,
            f"source:edge:{index}", family, "scope:accounts",
            (NOW - timedelta(minutes=5)).isoformat(), payload, digest(payload),
            EvidenceVerification.VERIFIED,
        ))
    base_claim = ClaimRecord(
        "claim:accounts", "target:account", "identity:account", "frame:v1",
        "scope:accounts", "sem:v1",
    )
    claims = (base_claim, *relation_claims)
    records = tuple(records)
    receipts = tuple(
        VERIFIER.sign(
            record, verified_at=(NOW - timedelta(minutes=1)).isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
        )
        for record in records
    )
    source_body = {
        "claims": [asdict(item) for item in claims],
        "records": [asdict(item) for item in records],
        "verification_receipts": [asdict(item) for item in receipts],
        "tenant_ref": "tenant:acme",
    }
    snapshot = SimpleNamespace(
        claims=claims, records=records, verification_receipts=receipts,
        snapshot_digest=digest(source_body), created_at=NOW.isoformat(),
        tenant_ref="tenant:acme",
    )
    related_claim_refs = tuple(sorted(item.claim_id for item in relation_claims))
    projection = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        snapshot,
        claim_ids=tuple(sorted(("claim:accounts", *related_claim_refs))),
        scope_id="scope:accounts",
    )
    scope = make_scope(
        related_claim_refs=related_claim_refs,
        evidence_entries=projection.entries,
        evaluated_at=NOW.isoformat(),
    )
    scope = replace(scope, evidence_domain=projection)
    graph = RelationGraphSnapshot.from_scope_and_evidence_snapshot(
        scope, snapshot, evidence_verifier=VERIFIER, now=NOW,
    )
    return graph, scope, snapshot



def finite_graph(objects, values):
    edges = tuple(sorted((
        RelationEdgeValue("related", source, target,
            values.get((source, target), FourValue.UNKNOWN), ())
        for source in objects for target in objects
    ), key=lambda edge: (edge.relation_ref, edge.source_ref, edge.target_ref)))
    return RelationGraphSnapshot(
        "a" * 64, "b" * 64, NOW.isoformat(),
        tuple(sorted(objects)), ("related",), edges,
    )

def test_relation_edges_are_derived_from_scoped_signed_evidence():
    graph, scope, _snapshot = make_relation_graph((
        ("object:a", "object:b", "SUPPORTS", "source-family:registry"),
        ("object:b", "object:a", "REFUTES", "source-family:registry"),
    ))
    assert graph.validate() == ()
    assert graph.scope_digest == scope.scope_digest
    assert graph.edge_value("relation:owns", "object:a", "object:b") is FourValue.TRUE
    assert graph.edge_value("relation:owns", "object:b", "object:a") is FourValue.FALSE
    assert graph.edge_value("relation:owns", "object:a", "object:a") is FourValue.UNKNOWN


def test_relation_constraints_preserve_unknown_and_separate_ps_from_r_sn():
    graph, _scope, _snapshot = make_relation_graph((
        ("object:a", "object:b", "SUPPORTS", "source-family:registry"),
        ("object:b", "object:a", "REFUTES", "source-family:registry"),
    ))
    result = evaluate_relation_constraints(graph, (
        RelationConstraint(
            "constraint:edge-required", "relation:owns",
            RelationConstraintKind.EDGE_REQUIRED, "object:a", "object:b",
        ),
        RelationConstraint(
            "constraint:edge-forbidden", "relation:owns",
            RelationConstraintKind.EDGE_FORBIDDEN, "object:b", "object:a",
        ),
        RelationConstraint(
            "constraint:symmetric", "relation:owns",
            RelationConstraintKind.SYMMETRIC,
        ),
        RelationConstraint(
            "constraint:acyclic", "relation:owns",
            RelationConstraintKind.ACYCLIC,
        ),
    ))
    values = {item.constraint_ref: item.value for item in result.results}
    assert values["constraint:edge-required"] is FourValue.TRUE
    assert values["constraint:edge-forbidden"] is FourValue.TRUE
    assert values["constraint:symmetric"] is FourValue.FALSE
    assert values["constraint:acyclic"] is FourValue.UNKNOWN
    assert result.overall is FourValue.FALSE


def test_acyclic_constraint_rejects_a_proven_directed_cycle():
    graph, _scope, _snapshot = make_relation_graph((
        ("object:a", "object:b", "SUPPORTS", "source-family:registry"),
        ("object:b", "object:a", "SUPPORTS", "source-family:registry"),
    ))
    result = evaluate_relation_constraints(graph, (
        RelationConstraint(
            "constraint:acyclic", "relation:owns",
            RelationConstraintKind.ACYCLIC,
        ),
    ))
    assert result.overall is FourValue.FALSE


def test_conflicting_relation_evidence_remains_conflict():
    graph, _scope, _snapshot = make_relation_graph((
        ("object:a", "object:b", "SUPPORTS", "source-family:registry-a"),
        ("object:a", "object:b", "REFUTES", "source-family:registry-b"),
    ))
    assert graph.edge_value("relation:owns", "object:a", "object:b") is FourValue.CONFLICT
    result = evaluate_relation_constraints(graph, (
        RelationConstraint(
            "constraint:required", "relation:owns",
            RelationConstraintKind.EDGE_REQUIRED, "object:a", "object:b",
        ),
    ))
    assert result.overall is FourValue.CONFLICT


def test_relation_claims_outside_the_object_domain_are_rejected():
    graph, scope, _snapshot = make_relation_graph(())
    bad_claim = ClaimRecord(
        "claim:edge:outside", "object:outside", "relation:owns",
        "object:b", "scope:accounts", "sem:v1",
    )
    # A claim in the declared scope but outside its finite object domain cannot
    # be silently ignored as if it were a non-edge.
    assert scope.scope_digest
    from dataclasses import asdict
    records = ()
    receipts = ()
    claims = (bad_claim, ClaimRecord(
        "claim:accounts", "target:account", "identity:account",
        "frame:v1", "scope:accounts", "sem:v1",
    ))
    body = {
        "claims": [asdict(x) for x in claims], "records": [],
        "verification_receipts": [], "tenant_ref": "tenant:acme",
    }
    snapshot = SimpleNamespace(
        claims=claims, records=records, verification_receipts=receipts,
        snapshot_digest=digest(body), created_at=NOW.isoformat(),
        tenant_ref="tenant:acme",
    )
    projection = EvidenceDomainSnapshot.from_evidence_store_snapshot(
        snapshot, claim_ids=("claim:accounts", "claim:edge:outside"),
        scope_id="scope:accounts",
    )
    bad_scope = replace(
        scope,
        related_claim_refs=("claim:edge:outside",),
        evidence_domain=projection,
    )
    with pytest.raises(ValueError, match="OUTSIDE_OBJECT_DOMAIN"):
        RelationGraphSnapshot.from_scope_and_evidence_snapshot(
            bad_scope, snapshot, evidence_verifier=VERIFIER, now=NOW,
        )


def test_relation_graph_enforces_finite_edge_cell_budget():
    from hashlib import sha256
    from lcse_nextgen.open_domain_scope import ObjectDomainEntry
    entries = tuple(
        ObjectDomainEntry(
            f"object:{index:03d}", "v1", "type:account",
            sha256(f"object:{index:03d}".encode()).hexdigest(),
        )
        for index in range(257)
    )
    graph, scope, _snapshot = make_relation_graph(())
    large_scope = replace(
        scope,
        object_domain=replace(scope.object_domain, entries=entries),
    )
    with pytest.raises(ValueError, match="EDGE_BUDGET_EXCEEDED"):
        RelationGraphSnapshot.from_scope_and_evidence_snapshot(
            large_scope,
            SimpleNamespace(
                claims=(ClaimRecord(
                    "claim:accounts", "target:account", "identity:account",
                    "frame:v1", "scope:accounts", "sem:v1",
                ),),
                records=(), verification_receipts=(),
                snapshot_digest=digest({
                    "claims": [asdict(ClaimRecord(
                        "claim:accounts", "target:account", "identity:account",
                        "frame:v1", "scope:accounts", "sem:v1",
                    ))],
                    "records": [], "verification_receipts": [],
                    "tenant_ref": "tenant:acme",
                }),
                created_at=NOW.isoformat(), tenant_ref="tenant:acme",
            ),
            evidence_verifier=VERIFIER, now=NOW,
        )


def test_relation_graph_rejects_cross_tenant_and_untagged_evidence_snapshots():
    _graph, scope, snapshot = make_relation_graph((
        ("object:a", "object:b", "SUPPORTS", "source-family:registry"),
    ))
    wrong_tenant = SimpleNamespace(
        claims=snapshot.claims,
        records=snapshot.records,
        verification_receipts=snapshot.verification_receipts,
        snapshot_digest=snapshot.snapshot_digest,
        created_at=snapshot.created_at,
        tenant_ref="tenant:other",
    )
    with pytest.raises(ValueError, match="TENANT_MISMATCH"):
        RelationGraphSnapshot.from_scope_and_evidence_snapshot(
            scope, wrong_tenant, evidence_verifier=VERIFIER, now=NOW,
        )
    untagged = SimpleNamespace(
        claims=snapshot.claims,
        records=snapshot.records,
        verification_receipts=snapshot.verification_receipts,
        snapshot_digest=digest({
            "claims": [asdict(item) for item in snapshot.claims],
            "records": [asdict(item) for item in snapshot.records],
            "verification_receipts": [asdict(item) for item in snapshot.verification_receipts],
        }),
        created_at=snapshot.created_at,
    )
    with pytest.raises(ValueError, match="TENANT_MISMATCH"):
        RelationGraphSnapshot.from_scope_and_evidence_snapshot(
            scope, untagged, evidence_verifier=VERIFIER, now=NOW,
        )

def test_reflexive_relation_constraint_preserves_unknown_and_false():
    graph = finite_graph(("a", "b"), {
        ("a", "a"): FourValue.TRUE,
        ("a", "b"): FourValue.UNKNOWN,
        ("b", "a"): FourValue.FALSE,
        ("b", "b"): FourValue.TRUE,
    })
    result = evaluate_relation_constraints(graph, (
        RelationConstraint("reflexive", "related", RelationConstraintKind.REFLEXIVE),
    ))
    assert result.overall is FourValue.TRUE

    not_reflexive = finite_graph(("a", "b"), {
        ("a", "a"): FourValue.TRUE,
        ("a", "b"): FourValue.UNKNOWN,
        ("b", "a"): FourValue.FALSE,
        ("b", "b"): FourValue.FALSE,
    })
    result = evaluate_relation_constraints(not_reflexive, (
        RelationConstraint("reflexive", "related", RelationConstraintKind.REFLEXIVE),
    ))
    assert result.overall is FourValue.FALSE


def test_asymmetric_and_antisymmetric_are_distinct_for_self_edges():
    graph = finite_graph(("a", "b"), {
        ("a", "a"): FourValue.TRUE,
        ("a", "b"): FourValue.TRUE,
        ("b", "a"): FourValue.FALSE,
        ("b", "b"): FourValue.FALSE,
    })
    asymmetric = evaluate_relation_constraints(graph, (
        RelationConstraint("asymmetric", "related", RelationConstraintKind.ASYMMETRIC),
    ))
    antisymmetric = evaluate_relation_constraints(graph, (
        RelationConstraint("antisymmetric", "related", RelationConstraintKind.ANTISYMMETRIC),
    ))
    assert asymmetric.overall is FourValue.FALSE
    assert antisymmetric.overall is FourValue.TRUE


def test_transitive_relation_constraint_checks_three_object_paths():
    graph = finite_graph(("a", "b", "c"), {
        ("a", "a"): FourValue.FALSE, ("a", "b"): FourValue.TRUE, ("a", "c"): FourValue.FALSE,
        ("b", "a"): FourValue.FALSE, ("b", "b"): FourValue.FALSE, ("b", "c"): FourValue.TRUE,
        ("c", "a"): FourValue.FALSE, ("c", "b"): FourValue.FALSE, ("c", "c"): FourValue.FALSE,
    })
    result = evaluate_relation_constraints(graph, (
        RelationConstraint("transitive", "related", RelationConstraintKind.TRANSITIVE),
    ))
    assert result.overall is FourValue.FALSE


def test_transitive_relation_constraint_returns_unknown_for_unresolved_premise():
    graph = finite_graph(("a", "b", "c"), {
        ("a", "a"): FourValue.FALSE, ("a", "b"): FourValue.UNKNOWN, ("a", "c"): FourValue.FALSE,
        ("b", "a"): FourValue.FALSE, ("b", "b"): FourValue.FALSE, ("b", "c"): FourValue.TRUE,
        ("c", "a"): FourValue.FALSE, ("c", "b"): FourValue.FALSE, ("c", "c"): FourValue.FALSE,
    })
    result = evaluate_relation_constraints(graph, (
        RelationConstraint("transitive", "related", RelationConstraintKind.TRANSITIVE),
    ))
    assert result.overall is FourValue.UNKNOWN
