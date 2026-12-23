from lcse_nextgen import FourValue
from dataclasses import replace
import math
import pytest
import lcse_nextgen.eag_ps as eag_ps
from lcse_nextgen.eag_ps import (
 CandidateGeneration,CandidateManifest,GenerationStatus,PSStatus,PSCheckStatus,MAX_CANDIDATE_NODES,MAX_UNIVERSE_OBJECTS,check_ps_certificate,check_ps_nonexistence_certificate,check_ps_certificate_detailed,check_ps_nonexistence_certificate_detailed,evaluate_candidate_table,
 generate_finite_candidates,mark_generation_incomplete,solve_ps,validate_candidate_generation,digest,
)
SCHEMA={"active":"Bool","tier":"String"}
CONSTANTS={"active":[True],"tier":["gold"]}
ROWS=[{"id":"good","active":True,"tier":"gold"},{"id":"bad-active","active":False,"tier":"gold"},{"id":"bad-tier","active":True,"tier":"silver"}]
def run(generation=None,rows=None):
 g=generation or generate_finite_candidates(SCHEMA,CONSTANTS); rows=rows or ROWS
 table=evaluate_candidate_table(g,rows)
 result=solve_ps(g,universe=tuple(r["id"] for r in rows),target=("good",),truth_table=table,
  anchor_ref="anchor:account",scope_ref="scope:test",evidence_refs=("ev:1","ev:2"))
 return g,table,result
def test_finite_candidate_generation_is_explicitly_bounded():
 g=generate_finite_candidates(SCHEMA,CONSTANTS,max_nodes=100)
 assert g.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS and g.manifest.complete_within_bounds
 assert len(g.candidates)==g.manifest.candidate_count
def test_ps_exact_minimum_and_independent_certificate_check():
 g,table,r=run(); assert r.status is PSStatus.CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE
 assert len(r.selected)==2
 assert check_ps_certificate(r.certificate,generation=g,universe=tuple(x["id"] for x in ROWS),target=("good",),truth_table=table)
def test_candidate_evaluation_distinguishes_null_missing_and_closed_fields():
 g=generate_finite_candidates({"label":"String"},{"label":["known"]})
 rows=[
  {"id":"explicit-null","label":None},
  {"id":"open-missing"},
  {"id":"closed-missing","_complete_fields":["label"]},
 ]
 table=evaluate_candidate_table(g,rows)
 exists=next(c.candidate_id for c in g.candidates if c.op=="EXISTS")
 eq=next(c.candidate_id for c in g.candidates if c.op=="EQ")
 ne=next(c.candidate_id for c in g.candidates if c.op=="NE")
 assert table[exists]["explicit-null"] is FourValue.TRUE
 assert table[exists]["open-missing"] is FourValue.UNKNOWN
 assert table[exists]["closed-missing"] is FourValue.FALSE
 for candidate_id in (eq,ne):
  assert table[candidate_id]["explicit-null"] is FourValue.UNKNOWN
  assert table[candidate_id]["open-missing"] is FourValue.UNKNOWN
  assert table[candidate_id]["closed-missing"] is FourValue.UNKNOWN


def test_candidate_evaluation_rejects_runtime_field_type_mismatch():
 g=generate_finite_candidates({"active":"Bool"},{"active":[True]})
 with pytest.raises(ValueError,match="ROW_FIELD_TYPE_MISMATCH"):
  evaluate_candidate_table(g,[{"id":"bad","active":1}])


def test_unknown_evidence_is_not_coerced_to_false():
 rows=[ROWS[0],{"id":"bad-active","active":None,"tier":"gold"},ROWS[2]]
 assert run(rows=rows)[2].status is PSStatus.INSUFFICIENT_EVIDENCE
def test_conflicting_evidence_blocks_classical_projection():
 rows=[ROWS[0],{"id":"bad-active","active":FourValue.CONFLICT,"tier":"gold"},ROWS[2]]
 assert run(rows=rows)[2].status is PSStatus.EVIDENCE_CONFLICT
def test_heuristic_generation_cannot_claim_global_finite_completeness():
 finite=generate_finite_candidates(SCHEMA,CONSTANTS)
 incomplete=mark_generation_incomplete(finite,reason="llm-proposals")
 g,table,r=run(generation=incomplete)
 assert r.status is PSStatus.MINIMAL_WITHIN_GENERATED_CANDIDATES
 assert check_ps_certificate(r.certificate,generation=g,universe=tuple(x["id"] for x in ROWS),target=("good",),truth_table=table)
def test_search_budget_exceeded_is_not_reported_complete():
 g=generate_finite_candidates(SCHEMA,CONSTANTS,max_nodes=1)
 assert g.status is GenerationStatus.SEARCH_BUDGET_EXCEEDED and not g.manifest.complete_within_bounds
 assert run(generation=g)[2].status is PSStatus.SEARCH_BUDGET_EXCEEDED

def test_complete_generation_manifest_contains_reconstructible_schema_and_constants():
 g=generate_finite_candidates({"label":"String"},{"label":["B","A"]})
 assert g.manifest.schema==( ("label","String"), )
 assert g.manifest.constants==( ("label",("A","B")), )
 assert g.manifest.expected_candidate_count==5
 reordered=generate_finite_candidates({"label":"String"},{"label":["A","B"]})
 assert g.candidates==reordered.candidates
 assert g.manifest.manifest_hash==reordered.manifest.manifest_hash


def test_independent_generation_validator_rejects_forged_complete_subset():
 from dataclasses import asdict
 g=generate_finite_candidates({"label":"String"},{"label":["A","B"]})
 subset=g.candidates[:-1]
 body=asdict(g.manifest)
 body["candidate_count"]=len(subset)
 body.pop("manifest_hash")
 forged_manifest=CandidateManifest(**body,manifest_hash=digest(body))
 forged=CandidateGeneration(GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS,subset,forged_manifest)
 assert not validate_candidate_generation(forged)


def test_generation_manifest_and_atom_identity_are_recomputed():
 g=generate_finite_candidates(SCHEMA,CONSTANTS)
 assert validate_candidate_generation(g)
 bad_manifest=replace(g.manifest,manifest_hash="0"*64)
 assert not validate_candidate_generation(replace(g,manifest=bad_manifest))
 bad_atom=replace(g.candidates[0],candidate_id="not-canonical")
 assert not validate_candidate_generation(replace(g,candidates=(bad_atom,)+g.candidates[1:]))

def test_certificate_truth_table_is_bound_to_external_truth_table_even_if_rehashed():
 g,table,result=run()
 bad=dict(result.certificate)
 bad["truth_table"]={k:dict(v) for k,v in bad["truth_table"].items()}
 first_id=next(iter(bad["truth_table"]))
 first_object=next(iter(bad["truth_table"][first_id]))
 bad["truth_table"][first_id][first_object]="FALSE" if bad["truth_table"][first_id][first_object]=="TRUE" else "TRUE"
 body=dict(bad);body.pop("certificate_hash")
 bad["certificate_hash"]=digest(body)
 assert not check_ps_certificate(bad,generation=g,universe=tuple(x["id"] for x in ROWS),
  target=("good",),truth_table=table)

def test_certificate_context_can_be_pinned_by_independent_caller():
 g,table,result=run()
 assert check_ps_certificate(result.certificate,generation=g,universe=tuple(x["id"] for x in ROWS),
  target=("good",),truth_table=table,anchor_ref="anchor:account",scope_ref="scope:test",
  evidence_refs=("ev:1","ev:2"),precision="DECLARED")
 assert not check_ps_certificate(result.certificate,generation=g,universe=tuple(x["id"] for x in ROWS),
  target=("good",),truth_table=table,scope_ref="scope:other")

def test_ps_rejects_duplicate_universe_and_target_ids():
 g,table,_=run()
 with pytest.raises(ValueError,match="INVALID_UNIVERSE_OR_TARGET"):
  solve_ps(g,universe=("good","good"),target=("good",),truth_table=table,
   anchor_ref="anchor:1",scope_ref="scope:1",evidence_refs=())
 with pytest.raises(ValueError,match="INVALID_UNIVERSE_OR_TARGET"):
  solve_ps(g,universe=("good","bad"),target=("good","good"),truth_table=table,
   anchor_ref="anchor:1",scope_ref="scope:1",evidence_refs=())

def test_finite_generator_rejects_duplicate_and_nonfinite_constants():
 with pytest.raises(ValueError,match="DUPLICATE_CONSTANT"):
  generate_finite_candidates({"tier":"String"},{"tier":["gold","gold"]})
 with pytest.raises(ValueError,match="CONSTANT_TYPE_MISMATCH"):
  generate_finite_candidates({"score":"Real"},{"score":[math.nan]})

def test_incomplete_generation_requires_explicit_reason_and_cannot_hide_budget_failure():
 g=generate_finite_candidates(SCHEMA,CONSTANTS)
 with pytest.raises(ValueError,match="REASON_REQUIRED"):
  mark_generation_incomplete(g,reason="")
 budget=generate_finite_candidates(SCHEMA,CONSTANTS,max_nodes=1)
 with pytest.raises(ValueError,match="CANNOT_BE_RELABELLED"):
  mark_generation_incomplete(budget,reason="heuristic")
 forged_budget=replace(budget,status=GenerationStatus.GENERATION_INCOMPLETE)
 assert not validate_candidate_generation(forged_budget)

def test_incomplete_candidate_search_cannot_claim_non_definability():
 from dataclasses import asdict
 finite=generate_finite_candidates(SCHEMA,CONSTANTS)
 one=next(x for x in finite.candidates if x.op=="EQ" and x.field=="active" and x.value is True)
 partial=mark_generation_incomplete(finite,reason="semantic-proposer")
 body=asdict(partial.manifest);body["candidate_count"]=1
 body.pop("manifest_hash")
 manifest=CandidateManifest(**body,manifest_hash=digest(body))
 partial=CandidateGeneration(GenerationStatus.GENERATION_INCOMPLETE,(one,),manifest)
 table=evaluate_candidate_table(partial,ROWS)
 result=solve_ps(partial,universe=tuple(x["id"] for x in ROWS),target=("good",),
  truth_table=table,anchor_ref="anchor:account",scope_ref="scope:test",evidence_refs=("ev:1",))
 assert result.status is PSStatus.NO_REPRESENTATION_FOUND_IN_GENERATED_CANDIDATES
 assert "certificate_hash" not in result.certificate
 assert result.certificate["interpretation"]=="NO_REPRESENTATION_FOUND_IN_INCOMPLETE_GENERATED_SUBSET"

def test_complete_finite_language_can_report_no_representation_within_that_language():
 rows=[{"id":"good","active":True,"tier":"gold"},
       {"id":"indistinguishable","active":True,"tier":"gold"}]
 g=generate_finite_candidates(SCHEMA,CONSTANTS)
 table=evaluate_candidate_table(g,rows)
 result=solve_ps(g,universe=("good","indistinguishable"),target=("good",),
  truth_table=table,anchor_ref="anchor:account",scope_ref="scope:test",evidence_refs=())
 assert result.status is PSStatus.NOT_FINITE_DEFINABLE_IN_LANGUAGE
 assert check_ps_nonexistence_certificate(result.certificate,generation=g,
  universe=("good","indistinguishable"),target=("good",),truth_table=table,
  anchor_ref="anchor:account",scope_ref="scope:test",evidence_refs=(),precision="DECLARED")
 bad=dict(result.certificate);bad["eligible"]=("forged",)
 body=dict(bad);body.pop("certificate_hash");bad["certificate_hash"]=digest(body)
 assert not check_ps_nonexistence_certificate(bad,generation=g,
  universe=("good","indistinguishable"),target=("good",),truth_table=table)

def test_minimum_report_separates_semantic_uniqueness_from_syntax_uniqueness():
 schema={"active":"Bool","enabled":"Bool"}
 constants={"active":[True],"enabled":[True]}
 rows=[{"id":"good","active":True,"enabled":True},
       {"id":"bad","active":False,"enabled":False}]
 g=generate_finite_candidates(schema,constants)
 table=evaluate_candidate_table(g,rows)
 result=solve_ps(g,universe=("good","bad"),target=("good",),truth_table=table,
  anchor_ref="anchor:1",scope_ref="scope:1",evidence_refs=("evidence:1",))
 assert result.status is PSStatus.CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE
 properties=result.certificate["property_semantics"]
 assert properties["existence"]["status"]=="EXISTS_WITHIN_FROZEN_FINITE_LANGUAGE"
 assert properties["completeness"]["status"]=="BIDIRECTIONAL_EXTENSION_EQUALITY_WITHIN_DECLARED_UNIVERSE"
 assert properties["minimality"]["criterion"]=="MINIMUM_CARDINALITY"
 assert properties["minimality"]["inclusion_minimal"]
 assert properties["uniqueness"]["semantic_extension"]=="UNIQUE_BY_FIXED_FRAME_EXTENSIONALITY"
 assert properties["uniqueness"]["syntax_minimum"]=="MULTIPLE"
 assert properties["uniqueness"]["minimum_representation_count"]==2
 assert check_ps_certificate(result.certificate,generation=g,universe=("good","bad"),
  target=("good",),truth_table=table,max_search_combinations=100000)
 assert not check_ps_certificate(result.certificate,generation=g,universe=("good","bad"),
  target=("good",),truth_table=table,max_search_combinations=1)
 tampered=dict(result.certificate);tampered["property_semantics"]=dict(properties)
 tampered["property_semantics"]["uniqueness"]={"semantic_extension":"NOT_UNIQUE","syntax_minimum":"UNIQUE","minimum_representation_count":1}
 body=dict(tampered);body.pop("certificate_hash");tampered["certificate_hash"]=digest(body)
 assert not check_ps_certificate(tampered,generation=g,universe=("good","bad"),
  target=("good",),truth_table=table)
 
def test_ps_solver_search_budget_is_explicit_and_fail_closed():
 g,table,_=run()
 result=solve_ps(g,universe=tuple(x["id"] for x in ROWS),target=("good",),
  truth_table=table,anchor_ref="anchor:account",scope_ref="scope:test",
  evidence_refs=("ev:1",),max_search_combinations=1)
 assert result.status is PSStatus.SEARCH_BUDGET_EXCEEDED
 assert result.certificate["phase"]=="MINIMUM_SEARCH"


def test_eag_ps_hard_caps_reject_unbounded_generator_and_search_requests():
    with pytest.raises(ValueError, match="CANDIDATE_NODE_LIMIT_EXCEEDED"):
        generate_finite_candidates(SCHEMA, CONSTANTS, max_nodes=MAX_CANDIDATE_NODES + 1)
    too_many_fields = {f"field:{i}": "String" for i in range(257)}
    with pytest.raises(ValueError, match="SCHEMA_FIELD_LIMIT_EXCEEDED"):
        generate_finite_candidates(too_many_fields, {})
    g = generate_finite_candidates(SCHEMA, CONSTANTS)
    with pytest.raises(ValueError, match="SEARCH_COMBINATION_LIMIT_EXCEEDED"):
        solve_ps(
            g, universe=("a", "b"), target=("a",),
            truth_table={c.candidate_id: {"a": FourValue.TRUE, "b": FourValue.FALSE} for c in g.candidates},
            anchor_ref="anchor:account", scope_ref="scope:test", evidence_refs=(),
            max_search_combinations=100001,
        )


def test_eag_ps_solver_returns_budget_exceeded_for_oversized_universe():
    g = generate_finite_candidates({"active": "Bool"}, {"active": [True]})
    universe = tuple(f"obj:{i}" for i in range(MAX_UNIVERSE_OBJECTS + 1))
    truth_table = {
        candidate.candidate_id: {object_ref: FourValue.TRUE for object_ref in universe}
        for candidate in g.candidates
    }
    result = solve_ps(
        g, universe=universe, target=(universe[0],), truth_table=truth_table,
        anchor_ref="anchor:account", scope_ref="scope:large", evidence_refs=(),
    )
    assert result.status is PSStatus.SEARCH_BUDGET_EXCEEDED
    assert result.certificate["phase"] == "INPUT_RESOURCE_LIMIT"


def test_detailed_certificate_check_reports_resource_limit_as_inconclusive():
    g, table, result = run()
    assert result.status is PSStatus.CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE
    universe = tuple(f"obj:{i}" for i in range(MAX_UNIVERSE_OBJECTS + 1))
    oversized_table = {
        candidate_id: {object_ref: FourValue.TRUE for object_ref in universe}
        for candidate_id in table
    }
    checked = check_ps_certificate_detailed(
        result.certificate, generation=g, universe=universe, target=(universe[0],),
        truth_table=oversized_table,
    )
    assert checked.status is PSCheckStatus.INCONCLUSIVE_RESOURCE_LIMIT
    assert checked.issues == ("EAG_PS_CHECKER_UNIVERSE_OR_TARGET_LIMIT_EXCEEDED",)
    assert not check_ps_certificate(
        result.certificate, generation=g, universe=universe, target=(universe[0],),
        truth_table=oversized_table,
    )


def test_detailed_nonexistence_check_reports_resource_limit_as_inconclusive():
    g = generate_finite_candidates({"active": "Bool"}, {"active": [True]})
    rows = [{"id": "target", "active": True}, {"id": "other", "active": True}]
    table = evaluate_candidate_table(g, rows)
    result = solve_ps(
        g, universe=("target", "other"), target=("target",), truth_table=table,
        anchor_ref="anchor:account", scope_ref="scope:test", evidence_refs=(),
    )
    assert result.status is PSStatus.NOT_FINITE_DEFINABLE_IN_LANGUAGE
    universe = tuple(f"obj:{i}" for i in range(MAX_UNIVERSE_OBJECTS + 1))
    oversized_table = {
        candidate.candidate_id: {object_ref: FourValue.TRUE for object_ref in universe}
        for candidate in g.candidates
    }
    checked = check_ps_nonexistence_certificate_detailed(
        result.certificate, generation=g, universe=universe, target=(universe[0],),
        truth_table=oversized_table,
    )
    assert checked.status is PSCheckStatus.INCONCLUSIVE_RESOURCE_LIMIT
    assert checked.issues == ("EAG_PS_CHECKER_UNIVERSE_OR_TARGET_LIMIT_EXCEEDED",)


def test_ps_solver_caps_total_minimum_witness_references(monkeypatch):
    g, table, _ = run()
    monkeypatch.setattr(eag_ps, "MAX_MINIMUM_WITNESS_REFS", 1)
    result = eag_ps.solve_ps(
        g, universe=tuple(row["id"] for row in ROWS), target=("good",),
        truth_table=table, anchor_ref="anchor:account", scope_ref="scope:test",
        evidence_refs=("ev:1", "ev:2"),
    )
    assert result.status is PSStatus.SEARCH_BUDGET_EXCEEDED
    assert result.certificate["phase"] == "MINIMUM_WITNESS_LIMIT"


def test_ps_solver_returns_inconclusive_when_coverage_work_budget_is_exhausted(monkeypatch):
    g, table, _ = run()
    monkeypatch.setattr(eag_ps, "MAX_COVERAGE_OPS", 1)
    result = eag_ps.solve_ps(
        g, universe=tuple(row["id"] for row in ROWS), target=("good",),
        truth_table=table, anchor_ref="anchor:account", scope_ref="scope:test",
        evidence_refs=("ev:1", "ev:2"),
    )
    assert result.status is PSStatus.SEARCH_BUDGET_EXCEEDED
    assert result.certificate["phase"] == "COVERAGE_OPERATION_LIMIT"


def test_detailed_ps_checker_reports_dp_transition_budget_as_inconclusive(monkeypatch):
    g, table, result = run()
    monkeypatch.setattr(eag_ps, "MAX_DP_TRANSITIONS", 1)
    checked = eag_ps.check_ps_certificate_detailed(
        result.certificate, generation=g, universe=tuple(row["id"] for row in ROWS),
        target=("good",), truth_table=table, anchor_ref="anchor:account",
        scope_ref="scope:test", evidence_refs=("ev:1", "ev:2"),
    )
    assert checked.status is PSCheckStatus.INCONCLUSIVE_RESOURCE_LIMIT
    assert checked.issues == ("EAG_PS_CHECKER_DP_TRANSITION_LIMIT_EXCEEDED",)


def test_detailed_ps_checker_bounds_optimum_enumeration_work(monkeypatch):
    g, table, result = run()
    monkeypatch.setattr(eag_ps, "MAX_COVERAGE_OPS", 1)
    checked = eag_ps.check_ps_certificate_detailed(
        result.certificate, generation=g, universe=tuple(row["id"] for row in ROWS),
        target=("good",), truth_table=table, anchor_ref="anchor:account",
        scope_ref="scope:test", evidence_refs=("ev:1", "ev:2"),
    )
    assert checked.status is PSCheckStatus.INCONCLUSIVE_RESOURCE_LIMIT
    assert checked.issues == ("EAG_PS_CHECKER_OPTIMA_COVERAGE_LIMIT_EXCEEDED",)


def test_detailed_ps_certificate_checker_preserves_unknown_and_conflict():
    g, table, result = run()
    uncertain = {candidate_id: dict(row) for candidate_id, row in table.items()}
    first_candidate = next(iter(uncertain))
    uncertain[first_candidate]["bad-active"] = FourValue.UNKNOWN
    checked = check_ps_certificate_detailed(
        result.certificate, generation=g, universe=tuple(row["id"] for row in ROWS),
        target=("good",), truth_table=uncertain, anchor_ref="anchor:account",
        scope_ref="scope:test", evidence_refs=("ev:1", "ev:2"),
    )
    assert checked.status is PSCheckStatus.INCONCLUSIVE_EVIDENCE
    assert checked.issues == ("EAG_PS_TRUTH_TABLE_UNKNOWN_OR_CONFLICT",)


def test_detailed_nonexistence_checker_does_not_turn_conflict_into_negative_proof():
    g = generate_finite_candidates({"active": "Bool"}, {"active": [True]})
    rows = [{"id": "target", "active": True}, {"id": "other", "active": True}]
    table = evaluate_candidate_table(g, rows)
    result = solve_ps(
        g, universe=("target", "other"), target=("target",), truth_table=table,
        anchor_ref="anchor:account", scope_ref="scope:test", evidence_refs=(),
    )
    assert result.status is PSStatus.NOT_FINITE_DEFINABLE_IN_LANGUAGE
    conflicting = {candidate_id: dict(row) for candidate_id, row in table.items()}
    first_candidate = next(iter(conflicting))
    conflicting[first_candidate]["other"] = FourValue.CONFLICT
    checked = check_ps_nonexistence_certificate_detailed(
        result.certificate, generation=g, universe=("target", "other"), target=("target",),
        truth_table=conflicting, anchor_ref="anchor:account", scope_ref="scope:test",
        evidence_refs=(),
    )
    assert checked.status is PSCheckStatus.INCONCLUSIVE_EVIDENCE
    assert checked.issues == ("EAG_PS_NONEXISTENCE_TRUTH_TABLE_UNKNOWN_OR_CONFLICT",)


def test_microservice_deployment_identity_has_three_necessary_p_id_predicates():
    # The finite witness set mirrors the LCSE source example:
    # missing required service, unapproved service, and duplicate service ID.
    schema = {
        "P1_required_coverage": "Bool",
        "P2_no_unapproved_service": "Bool",
        "P3_unique_service_identity": "Bool",
    }
    constants = {field: [True] for field in schema}
    rows = [
        {
            "id": "deployment:valid",
            "P1_required_coverage": True,
            "P2_no_unapproved_service": True,
            "P3_unique_service_identity": True,
        },
        {
            "id": "deployment:missing-api",
            "P1_required_coverage": False,
            "P2_no_unapproved_service": True,
            "P3_unique_service_identity": True,
        },
        {
            "id": "deployment:unapproved-metrics",
            "P1_required_coverage": True,
            "P2_no_unapproved_service": False,
            "P3_unique_service_identity": True,
        },
        {
            "id": "deployment:duplicate-auth",
            "P1_required_coverage": True,
            "P2_no_unapproved_service": True,
            "P3_unique_service_identity": False,
        },
    ]
    generation = generate_finite_candidates(schema, constants)
    table = evaluate_candidate_table(generation, rows)
    universe = tuple(row["id"] for row in rows)
    target = ("deployment:valid",)
    evidence_refs = (
        "evidence:deployment:coverage",
        "evidence:deployment:approved-services",
        "evidence:deployment:unique-identities",
    )
    result = solve_ps(
        generation, universe=universe, target=target, truth_table=table,
        anchor_ref="anchor:deployment-domain", scope_ref="scope:deployment-alpha",
        evidence_refs=evidence_refs, precision="precision:declared",
    )
    assert result.status is PSStatus.CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE
    assert len(result.selected) == 3
    selected_candidates = tuple(
        item for item in generation.candidates if item.candidate_id in set(result.selected)
    )
    assert {item.field for item in selected_candidates} == set(schema)
    checked = check_ps_certificate_detailed(
        result.certificate, generation=generation, universe=universe, target=target,
        truth_table=table, anchor_ref="anchor:deployment-domain",
        scope_ref="scope:deployment-alpha", evidence_refs=evidence_refs,
        precision="precision:declared",
    )
    assert checked.status is PSCheckStatus.PASS

    # Every P_i is independently necessary: deleting it admits its own
    # counterexample into the extension of the remaining predicates.
    counterexamples = {
        "P1_required_coverage": "deployment:missing-api",
        "P2_no_unapproved_service": "deployment:unapproved-metrics",
        "P3_unique_service_identity": "deployment:duplicate-auth",
    }
    for selected in selected_candidates:
        remaining = tuple(item for item in selected_candidates if item.field != selected.field)
        admitted = tuple(
            object_ref for object_ref in universe
            if all(table[item.candidate_id][object_ref] is FourValue.TRUE for item in remaining)
        )
        assert counterexamples[selected.field] in admitted
        assert target[0] in admitted
        assert table[selected.candidate_id][target[0]] is FourValue.TRUE
        assert table[selected.candidate_id][counterexamples[selected.field]] is FourValue.FALSE

    minimality = result.certificate["property_semantics"]["minimality"]
    assert minimality["criterion"] == "MINIMUM_CARDINALITY"
    assert minimality["minimum_cardinality"] == 3
    assert minimality["inclusion_minimal"] is True


def test_eag_ps_certificates_replay_after_json_array_round_trip():
 import json
 g,table,result=run()
 transported=json.loads(json.dumps(result.certificate))
 assert check_ps_certificate(
  transported,generation=g,universe=tuple(item["id"] for item in ROWS),
  target=("good",),truth_table=table,anchor_ref="anchor:account",
  scope_ref="scope:test",evidence_refs=("ev:1","ev:2"),
 )
 rows=[{"id":"good","active":True,"tier":"gold"},
       {"id":"indistinguishable","active":True,"tier":"gold"}]
 ng=generate_finite_candidates(SCHEMA,CONSTANTS)
 ntable=evaluate_candidate_table(ng,rows)
 nonexistence=solve_ps(
  ng,universe=("good","indistinguishable"),target=("good",),
  truth_table=ntable,anchor_ref="anchor:account",scope_ref="scope:test",
  evidence_refs=(),
 )
 transported_nonexistence=json.loads(json.dumps(nonexistence.certificate))
 assert check_ps_nonexistence_certificate(
  transported_nonexistence,generation=ng,
  universe=("good","indistinguishable"),target=("good",),
  truth_table=ntable,anchor_ref="anchor:account",scope_ref="scope:test",
  evidence_refs=(),precision="DECLARED",
 )
