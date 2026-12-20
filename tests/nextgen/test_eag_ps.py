from lcse_nextgen import FourValue
from dataclasses import replace
import math
import pytest
from lcse_nextgen.eag_ps import (
 GenerationStatus,PSStatus,check_ps_certificate,evaluate_candidate_table,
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
