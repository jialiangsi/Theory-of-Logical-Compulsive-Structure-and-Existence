from lcse_nextgen import FourValue
from lcse_nextgen.eag_ps import (
 GenerationStatus,PSStatus,check_ps_certificate,evaluate_candidate_table,
 generate_finite_candidates,mark_generation_incomplete,solve_ps,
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
