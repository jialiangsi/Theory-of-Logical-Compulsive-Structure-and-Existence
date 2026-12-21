from dataclasses import replace
from datetime import datetime, timezone

from lcse_nextgen.dsl_to_sir_v2 import assemble_sir_v2
from lcse_nextgen.model import CheckStatus, Event, EventStatus, RelationAssertion
from lcse_nextgen.sir import ConstraintKind
from lcse_nextgen.sir import SIRProofObligation
from lcse_nextgen.sir_v2 import AbstractionLayer, sir_v2_hash
from lcse_nextgen.sir_lowering import SIRTransformation, validate_sir_transformation
from test_sir_v2_compiler import assembly_context, fragments


class AcceptingVerifier:
    checker_id = "checker:independent:test"

    def __init__(self, accepted=True):
        self.accepted = accepted

    def verify(self, transformation, source, target, *, now):
        return self.accepted and now.tzinfo is not None


def fixture():
    source = assemble_sir_v2(fragments(), assembly_context()).sir
    source = replace(source, proof_obligations=tuple(
        replace(item, status=CheckStatus.PASS) for item in source.proof_obligations),
        relations=(RelationAssertion("relation:owns", "OWNS", ("account-1",), ("account-1",),
            "tenant-a", ("evidence:relation",), CheckStatus.PASS, {}),),
        events=(Event("event:1", "goal:1", "account-1", EventStatus.PLANNED,
            "graph:sir-v2", ("evidence:event",), "result:1", 1),))
    target = replace(source, abstraction_layer=AbstractionLayer.COGNITION)
    transform = SIRTransformation(
        "transform:intent-cognition", sir_v2_hash(source), sir_v2_hash(target),
        AbstractionLayer.INTENT, AbstractionLayer.COGNITION, "rule:lower:intent-cognition", "1.0",
        {f"{item.ref.structure_id}@{item.ref.version}": (f"{item.ref.structure_id}@{item.ref.version}",)
            for item in source.structures},
        {item.relation_id: (item.relation_id,) for item in source.relations},
        {item.constraint_id: (item.constraint_id,) for item in source.constraints},
        {item.nmind_id: (item.nmind_id,) for item in source.think_graph.nodes},
        {item.event_id: (item.event_id,) for item in source.events},
        target.source_map[0].map_id,
        tuple(item.obligation_id for item in target.proof_obligations),
        "certificate:preservation:1", "checker:independent:test")
    return source, target, transform


def test_sir_lowering_requires_adjacent_layer_and_total_mappings():
    source, target, transform = fixture()
    result = validate_sir_transformation(source, target, transform,
        verifier=AcceptingVerifier(), now=datetime.now(timezone.utc))
    assert result.valid
    assert result.source_sir_hash == sir_v2_hash(source)
    assert result.target_sir_hash == sir_v2_hash(target)

    skipped_target = replace(source, abstraction_layer=AbstractionLayer.SCHEDULING)
    skipped = replace(transform, target_sir_hash=sir_v2_hash(skipped_target),
        target_layer=AbstractionLayer.SCHEDULING)
    assert "SIR_LOWERING_MUST_ADVANCE_ONE_ADJACENT_LAYER" in validate_sir_transformation(
        source, skipped_target, skipped, verifier=AcceptingVerifier(),
        now=datetime.now(timezone.utc)).issues

    incomplete = replace(transform, constraint_map={})
    assert "SIR_TRANSFORMATION_CONSTRAINT_MAP_NOT_TOTAL" in validate_sir_transformation(
        source, target, incomplete, verifier=AcceptingVerifier(),
        now=datetime.now(timezone.utc)).issues

    changed_constraints = tuple(replace(item, kind=ConstraintKind.P_EXEC)
        if item.kind is ConstraintKind.P_ID else item for item in target.constraints)
    changed_class = replace(target, constraints=changed_constraints)
    changed_class_transform = replace(transform, target_sir_hash=sir_v2_hash(changed_class))
    assert any(x.startswith("SIR_TRANSFORMATION_CONSTRAINT_CLASSIFICATION_CHANGED")
        for x in validate_sir_transformation(source, changed_class, changed_class_transform,
            verifier=AcceptingVerifier(), now=datetime.now(timezone.utc)).issues)


def test_sir_lowering_requires_passed_proof_obligations_and_independent_verifier():
    source, target, transform = fixture()
    failed_target = replace(target, proof_obligations=tuple(
        replace(item, status=CheckStatus.UNKNOWN) for item in target.proof_obligations))
    failed = replace(transform, target_sir_hash=sir_v2_hash(failed_target))
    result = validate_sir_transformation(source, failed_target, failed,
        verifier=AcceptingVerifier(), now=datetime.now(timezone.utc))
    assert not result.valid
    assert any(x.startswith("SIR_TRANSFORMATION_PROOF_OBLIGATION_NOT_PASSED") for x in result.issues)

    denied = validate_sir_transformation(source, target, transform,
        verifier=AcceptingVerifier(False), now=datetime.now(timezone.utc))
    assert "SIR_TRANSFORMATION_PRESERVATION_CERTIFICATE_INVALID" in denied.issues

    missing = validate_sir_transformation(source, target, transform,
        verifier=None, now=datetime.now(timezone.utc))
    assert "SIR_TRANSFORMATION_INDEPENDENT_VERIFIER_REQUIRED" in missing.issues


def test_sir_lowering_rejects_scope_identity_or_evidence_snapshot_drift():
    source, target, transform = fixture()
    drifted = replace(target, scope_id="tenant-b")
    altered = replace(transform, target_sir_hash=sir_v2_hash(drifted))
    result = validate_sir_transformation(source, drifted, altered,
        verifier=AcceptingVerifier(), now=datetime.now(timezone.utc))
    assert not result.valid
    assert "SIR_TRANSFORMATION_UNPRESERVED_SCOPE_ID" in result.issues

def test_sir_lowering_rejects_relation_and_event_semantic_drift():
    source, target, transform = fixture()
    changed_relation = replace(target, relations=(replace(target.relations[0],
        relation_type="OWNS_DIFFERENTLY"),))
    changed_relation_transform = replace(transform, target_sir_hash=sir_v2_hash(changed_relation))
    relation_result = validate_sir_transformation(source, changed_relation,
        changed_relation_transform, verifier=AcceptingVerifier(),
        now=datetime.now(timezone.utc))
    assert "SIR_TRANSFORMATION_RELATION_SEMANTICS_CHANGED:relation:owns" in relation_result.issues

    changed_event = replace(target, events=(replace(target.events[0],
        status=EventStatus.COMPLETED),))
    changed_event_transform = replace(transform, target_sir_hash=sir_v2_hash(changed_event))
    event_result = validate_sir_transformation(source, changed_event,
        changed_event_transform, verifier=AcceptingVerifier(),
        now=datetime.now(timezone.utc))
    assert "SIR_TRANSFORMATION_EVENT_SEMANTICS_CHANGED:event:1" in event_result.issues
