import unittest
from lcse_nextgen.dsl import *
SCHEMA={"schema_ref":"demo-schema/1","fields":{"id":"String","type":"String","name":"String","cpu":"Int","state":"State"},
 "types":["Service","Host"],"relations":{"depends":{"source":"Entity","target":"Entity","closed":True},"placed_on":{"source":"Entity","target":"Entity"}},
 "sets":{"approved":{"element_type":"String","values":["auth","api","db"],"derived_from_target_labels":False}}}
def prog(e):return {"dsl_version":DSL_VERSION,"semantic_version":SEMANTIC_VERSION,"schema_ref":"demo-schema/1","expr":e}
def fld(x):return {"field":x}
def con(x,t):return {"const":x,"type":t}
def atom(op,*args):return {"op":op,"args":list(args)}
class DSLTests(unittest.TestCase):
 def test_fourval_tables(self):
  vs=[TRUE,FALSE,UNKNOWN,CONFLICT]
  for a in vs:
   self.assertEqual(fv_not(fv_not(a)),a)
   for b in vs:
    self.assertEqual(fv_and(a,b),fv_and(b,a));self.assertEqual(fv_or(a,b),fv_or(b,a))
 def test_projection(self):
  self.assertIsNone(project_binary(UNKNOWN));self.assertIsNone(project_binary(CONFLICT))
  self.assertTrue(project_binary(TRUE));self.assertFalse(project_binary(FALSE))
 def test_parse_normalize_type_eval(self):
  p=prog({"op":"AND","args":[atom("EQ",fld("name"),con("api","String")),atom("GE",fld("cpu"),con(1,"Int"))]})
  n=normalize(p,SCHEMA);self.assertEqual(normalize(n,SCHEMA)["ast_hash"],n["ast_hash"])
  self.assertEqual(typecheck(n,SCHEMA)["status"],"TYPE_OK")
  self.assertEqual(evaluate_formula(n["expr"],{"name":"api","cpu":2},SCHEMA),TRUE)
 def test_missing_unknown_and_null_exists(self):
  e=normalize(prog(atom("EQ",fld("name"),con("api","String"))),SCHEMA)["expr"]
  self.assertEqual(evaluate_formula(e,{},SCHEMA),UNKNOWN)
  x=normalize(prog({"op":"EXISTS","arg":fld("name")}),SCHEMA)["expr"]
  self.assertEqual(evaluate_formula(x,{"name":None},SCHEMA),TRUE)
  self.assertEqual(evaluate_formula(x,{},SCHEMA),UNKNOWN)
  self.assertEqual(evaluate_formula(x,{"_complete_fields":["name"]},SCHEMA),FALSE)
 def test_relation_count(self):
  o={"relations":[{"id":"1","type":"depends","from":"api","to":"auth"},{"id":"2","type":"depends","from":"api","to":"db"}]}
  r=normalize(prog({"op":"RELATES","source":con("api","Entity"),"relation":"depends","target":con("auth","Entity")}),SCHEMA)["expr"]
  self.assertEqual(evaluate_formula(r,o,SCHEMA),TRUE)
  c=normalize(prog({"op":"COUNT","query":{"relation":"depends","source":con("api","Entity")},"comparator":"EQ","value":2}),SCHEMA)["expr"]
  self.assertEqual(evaluate_formula(c,o,SCHEMA),TRUE)
 def test_target_leakage(self):
  s=dict(SCHEMA);s["sets"]={"leak":{"element_type":"String","values":[],"derived_from_target_labels":True}}
  e={"op":"MEMBER_OF","term":con("api","String"),"set_ref":"leak"}
  with self.assertRaises(TypeCheckError):typecheck(normalize(prog(e),s),s)
 def test_evidence_conflict(self):
  e=normalize(prog(atom("EQ",fld("name"),con("api","String"))),SCHEMA)["expr"]
  ev={"facts":{canonical_hash(e):{"supports":["src1"],"refutes":["src2"]}}}
  self.assertEqual(evaluate_formula(e,{"name":"api"},SCHEMA,ev),CONFLICT)
 def test_duplicate_json_key(self):
  raw='{"dsl_version":"'+DSL_VERSION+'","semantic_version":"'+SEMANTIC_VERSION+'","schema_ref":"demo-schema/1","expr":{"op":"EQ","op":"NE","args":[]}}'
  with self.assertRaises(ParseError):parse_program(raw)
 def test_formula_ops(self):
  self.assertEqual(fv_implies(TRUE,FALSE),FALSE)
  self.assertEqual(fv_and(TRUE,UNKNOWN),UNKNOWN)
  self.assertEqual(fv_or(FALSE,UNKNOWN),UNKNOWN)
 def test_instance_member_state_before_observed(self):
  entity={"id":"e1","type":"Service","state":"ready"}
  inst=normalize(prog({"op":"INSTANCE_OF","term":fld("entity"),"type_ref":"Service"}),SCHEMA)["expr"]
  self.assertEqual(evaluate_formula(inst,{"entity":entity},SCHEMA),TRUE)
  mem=normalize(prog({"op":"MEMBER_OF","term":con("api","String"),"set_ref":"approved"}),SCHEMA)["expr"]
  self.assertEqual(evaluate_formula(mem,{},SCHEMA),TRUE)
  state=normalize(prog({"op":"STATE_IS","entity":fld("entity"),"state":con("ready","State")}),SCHEMA)["expr"]
  self.assertEqual(evaluate_formula(state,{"entity":entity},SCHEMA),TRUE)
  before=normalize(prog({"op":"BEFORE","first":{"ref":"ev1","type":"Event"},"second":{"ref":"ev2","type":"Event"}}),SCHEMA)["expr"]
  events={"ev1":{"time":"2026-01-01T00:00:00Z"},"ev2":{"time":"2026-01-02T00:00:00+00:00"}}
  self.assertEqual(evaluate_formula(before,{},SCHEMA,events=events),TRUE)
  observed=normalize(prog({"op":"OBSERVED_AS","entity":fld("entity"),"sensor":{"ref":"sensor-1","type":"Sensor"},"value":con(42,"Int"),"interval":con("t0/t1","Interval")}),SCHEMA)["expr"]
  ev={"facts":{canonical_hash(observed):{"supports":["sensor-log"]}}}
  self.assertEqual(evaluate_formula(observed,{"entity":entity},SCHEMA,evidence=ev),TRUE)
 def test_constant_runtime_type_mismatch_rejected(self):
  with self.assertRaises(TypeCheckError):typecheck(prog(atom("EQ",fld("cpu"),con("not-an-int","Int"))),SCHEMA)
 def test_tampered_normalized_hash_rejected(self):
  p=normalize(prog(atom("EQ",fld("name"),con("api","String"))),SCHEMA);p["ast_hash"]="0"*64
  with self.assertRaises(NormalizeError):typecheck(p,SCHEMA)
 def test_unknown_root_fields_rejected(self):
  p=prog(atom("EXISTS",fld("name")));p["execute_now"]=True
  with self.assertRaises(ParseError):parse_program(p)
 def test_non_boolean_evidence_is_not_truthy_coerced(self):
  e=normalize(prog(atom("EQ",fld("name"),con("api","String"))),SCHEMA)["expr"]
  ev={"facts":{canonical_hash(e):{"supports":"false","refutes":[]}}}
  self.assertEqual(evaluate_formula(e,{"name":"api"},SCHEMA,ev),UNKNOWN)
if __name__=="__main__":unittest.main()
