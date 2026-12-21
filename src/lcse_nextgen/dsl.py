#!/usr/bin/env python3
"""Hardened LCSE-DSL/0.1.0 reference interpreter for NGM."""
from __future__ import annotations
import json,hashlib,math,unicodedata
from datetime import datetime,timezone
from .model import FourValue
DSL_VERSION="LCSE-DSL/0.1.0"; SEMANTIC_VERSION="LCSE-SEM/0.1.0"; NORMALIZER_VERSION="LCSE-NORM/0.1.0"
ATOMS={"EQ","NE","LT","LE","GT","GE","EXISTS","INSTANCE_OF","RELATES","MEMBER_OF","COUNT","BEFORE","STATE_IS","OBSERVED_AS"}
class LCSEError(Exception):
 code="LCSE_ERROR"
 def __init__(self,msg): super().__init__(msg); self.message=msg
class ParseError(LCSEError): code="PARSE_ERROR"
class VersionError(LCSEError): code="VERSION_UNSUPPORTED"
class NormalizeError(LCSEError): code="NORMALIZE_ERROR"
class TypeCheckError(LCSEError): code="TYPE_ERROR"
Four=FourValue
TRUE=Four.TRUE; FALSE=Four.FALSE; UNKNOWN=Four.UNKNOWN; CONFLICT=Four.CONFLICT
def fv_not(a): return a.negate()
def fv_and(a,b): return a.conjunction(b)
def fv_or(a,b): return a.disjunction(b)
def fv_implies(a,b): return fv_or(fv_not(a),b)
def project_binary(a): return True if a is TRUE else False if a is FALSE else None
def four_to_json(v): return {"truth_support":v.bits[0],"falsity_support":v.bits[1],"value":v.value}
MISSING=object()
def _no_dupes(pairs):
 out={}
 for k,v in pairs:
  if k in out: raise ParseError("duplicate JSON key: "+k)
  out[k]=v
 return out
def parse_program(data):
 try:
  if isinstance(data,dict): p=data
  else:
   if isinstance(data,bytes): data=data.decode("utf-8")
   p=json.loads(data,object_pairs_hook=_no_dupes,parse_constant=lambda x:(_ for _ in ()).throw(ParseError("non-finite number: "+x)))
 except LCSEError: raise
 except Exception as e: raise ParseError(str(e))
 if not isinstance(p,dict): raise ParseError("program root must be object")
 allowed={"dsl_version","semantic_version","schema_ref","expr","schema_hash","normalizer_version","ast_hash"}
 if set(p)-allowed: raise ParseError("unknown program fields: "+str(sorted(set(p)-allowed)))
 if p.get("dsl_version")!=DSL_VERSION or p.get("semantic_version")!=SEMANTIC_VERSION: raise VersionError("unsupported DSL or semantic version")
 if not isinstance(p.get("schema_ref"),str) or not p["schema_ref"]: raise ParseError("schema_ref required")
 if "expr" not in p: raise ParseError("expr required")
 return p
def _canon(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def canonical_hash(x): return hashlib.sha256(_canon(x).encode()).hexdigest()
def _normval(x):
 if isinstance(x,str): return unicodedata.normalize("NFC",x)
 if isinstance(x,float):
  if not math.isfinite(x): raise NormalizeError("non-finite float")
  return 0 if x==0 else x
 if isinstance(x,list): return [_normval(v) for v in x]
 if isinstance(x,dict):
  if any(not isinstance(k,str) for k in x): raise NormalizeError("object keys must be strings")
  return {unicodedata.normalize("NFC",k):_normval(v) for k,v in x.items()}
 return x
def _term(t):
 if not isinstance(t,dict): raise NormalizeError("term must be object")
 if set(t)=={"field"} and isinstance(t["field"],str) and t["field"].strip(): return {"field":unicodedata.normalize("NFC",t["field"])}
 if set(t)=={"var"} and isinstance(t["var"],str) and t["var"].strip(): return {"var":unicodedata.normalize("NFC",t["var"])}
 if set(t)=={"const","type"} and isinstance(t["type"],str) and t["type"].strip(): return {"const":_normval(t["const"]),"type":t["type"]}
 if set(t)=={"ref","type"} and isinstance(t["ref"],str) and t["ref"].strip() and isinstance(t["type"],str) and t["type"].strip(): return dict(t)
 if set(t)=={"set_ref"} and isinstance(t["set_ref"],str) and t["set_ref"].strip(): return dict(t)
 raise NormalizeError("invalid term shape: "+str(sorted(t)))
def _expr(e):
 if not isinstance(e,dict) or not isinstance(e.get("op"),str): raise NormalizeError("expression requires op")
 op=e["op"].upper()
 if op=="NOT":
  if set(e)!={"op","arg"}: raise NormalizeError("NOT requires arg")
  return {"op":op,"arg":_expr(e["arg"])}
 if op in {"AND","OR"}:
  if set(e)!={"op","args"} or not isinstance(e["args"],list) or not e["args"]: raise NormalizeError(op+" requires nonempty args")
  flat=[]
  for a in e["args"]:
   n=_expr(a); flat.extend(n["args"] if n["op"]==op else [n])
  unique={_canon(a):a for a in flat}
  return {"op":op,"args":[unique[k] for k in sorted(unique)]}
 if op=="IMPLIES":
  if set(e)!={"op","left","right"}: raise NormalizeError("IMPLIES requires left/right")
  return {"op":op,"left":_expr(e["left"]),"right":_expr(e["right"])}
 if op not in ATOMS: raise NormalizeError("unsupported atom "+op)
 if op in {"EQ","NE","LT","LE","GT","GE"}:
  if set(e)!={"op","args"} or not isinstance(e["args"],list) or len(e["args"])!=2: raise NormalizeError(op+" requires 2 args")
  a,b=map(_term,e["args"])
  if op in {"EQ","NE"} and _canon(a)>_canon(b): a,b=b,a
  return {"op":op,"args":[a,b]}
 shapes={"EXISTS":("arg",),"INSTANCE_OF":("term","type_ref"),"RELATES":("source","relation","target"),
  "MEMBER_OF":("term","set_ref"),"BEFORE":("first","second"),"STATE_IS":("entity","state"),
  "OBSERVED_AS":("entity","sensor","value","interval")}
 if op in shapes:
  names=shapes[op]
  if set(e)!=(set(names)|{"op"}): raise NormalizeError(op+" has invalid fields")
  out={"op":op}
  for k in names:
   if k in {"type_ref","relation","set_ref"}:
    if not isinstance(e[k],str) or not e[k].strip(): raise NormalizeError(op+" requires nonempty "+k)
    out[k]=unicodedata.normalize("NFC",e[k])
   else: out[k]=_term(e[k])
  return out
 if op=="COUNT":
  if set(e)!={"op","query","comparator","value"}: raise NormalizeError("COUNT fields invalid")
  q=e["query"]
  if not isinstance(q,dict) or set(q)-{"relation","source","target"} or "relation" not in q or not isinstance(q["relation"],str) or not q["relation"].strip():
   raise NormalizeError("COUNT query invalid")
  nq={"relation":unicodedata.normalize("NFC",q["relation"])}
  for k in ("source","target"):
   if k in q: nq[k]=_term(q[k])
  if not isinstance(e["comparator"],str) or e["comparator"] not in {"EQ","NE","LT","LE","GT","GE"} or type(e["value"]) is not int:
   raise NormalizeError("COUNT comparator/value invalid")
  return {"op":op,"query":nq,"comparator":e["comparator"],"value":e["value"]}
 raise NormalizeError("unhandled atom "+op)
def _validate_schema(schema):
 if not isinstance(schema,dict) or not isinstance(schema.get("schema_ref"),str) or not schema["schema_ref"]: raise TypeCheckError("invalid schema_ref")
 fields=schema.get("fields",{})
 if not isinstance(fields,dict): raise TypeCheckError("schema fields must be object")
 known={"Entity","Event","State","Relation","Time","Space","Bool","Int","Real","String","Sensor","Interval"}
 for name,typ in fields.items():
  if not isinstance(name,str) or not name or typ not in known: raise TypeCheckError("invalid field declaration")
 if not isinstance(schema.get("types",[]),list) or any(not isinstance(x,str) or not x for x in schema.get("types",[])):
  raise TypeCheckError("schema types must be list of names")
 relations=schema.get("relations",{}); sets=schema.get("sets",{})
 if not isinstance(relations,dict) or not isinstance(sets,dict): raise TypeCheckError("schema relations/sets must be objects")
 for name,rel in relations.items():
  if not isinstance(name,str) or not isinstance(rel,dict) or rel.get("source") not in known or rel.get("target") not in known or type(rel.get("closed",False)) is not bool:
   raise TypeCheckError("invalid relation declaration")
 for name,s in sets.items():
  if not isinstance(name,str) or not isinstance(s,dict) or s.get("element_type") not in known or not isinstance(s.get("values",[]),list) or type(s.get("derived_from_target_labels",False)) is not bool:
   raise TypeCheckError("invalid set declaration")
def normalize(program,schema):
 p=parse_program(program); _validate_schema(schema)
 if p["schema_ref"]!=schema.get("schema_ref"): raise NormalizeError("schema_ref mismatch")
 expr=_expr(p["expr"]); sh=canonical_hash(schema); ah=canonical_hash(expr)
 if "schema_hash" in p and p["schema_hash"]!=sh: raise NormalizeError("schema_hash mismatch")
 if "ast_hash" in p and p["ast_hash"]!=ah: raise NormalizeError("ast_hash mismatch")
 if "normalizer_version" in p and p["normalizer_version"]!=NORMALIZER_VERSION: raise VersionError("normalizer version unsupported")
 return {"dsl_version":DSL_VERSION,"semantic_version":SEMANTIC_VERSION,"schema_ref":p["schema_ref"],
  "expr":expr,"schema_hash":sh,"normalizer_version":NORMALIZER_VERSION,"ast_hash":ah}
def _value_matches(value,typ):
 if typ=="Bool": return type(value) is bool
 if typ=="Int": return type(value) is int
 if typ=="Real": return type(value) in (int,float) and type(value) is not bool and math.isfinite(float(value))
 if typ in {"String","Entity","Event","State","Relation","Time","Space","Sensor","Interval"}: return isinstance(value,str)
 return False
def _tt(t,schema,env):
 if "field" in t:
  name=t["field"]
  if name not in schema.get("fields",{}): raise TypeCheckError("unknown field "+name)
  return schema["fields"][name]
 if "var" in t:
  if t["var"] not in env: raise TypeCheckError("unbound variable "+t["var"])
  return env[t["var"]]
 if "const" in t:
  typ=t["type"]
  if not _value_matches(t["const"],typ): raise TypeCheckError("constant value does not match declared type")
  return typ
 if "ref" in t:return t["type"]
 raise TypeCheckError("set_ref is not scalar term")
def _type_expr(e,schema,env):
 op=e["op"]
 if op=="NOT": _type_expr(e["arg"],schema,env); return
 if op in {"AND","OR"}:
  for x in e["args"]: _type_expr(x,schema,env)
  return
 if op=="IMPLIES": _type_expr(e["left"],schema,env); _type_expr(e["right"],schema,env); return
 if op in {"EQ","NE","LT","LE","GT","GE"}:
  a,b=(_tt(x,schema,env) for x in e["args"])
  if a!=b: raise TypeCheckError("operand type mismatch")
  if op in {"LT","LE","GT","GE"} and a not in {"Int","Real","String","Time"}: raise TypeCheckError("ordered comparison on non-ordered type")
 elif op=="EXISTS": _tt(e["arg"],schema,env)
 elif op=="INSTANCE_OF":
  if _tt(e["term"],schema,env) not in {"Entity","Ref(Entity)"}: raise TypeCheckError("INSTANCE_OF requires Entity")
  if e["type_ref"] not in schema.get("types",[]): raise TypeCheckError("unknown type_ref")
 elif op=="RELATES":
  a,b=_tt(e["source"],schema,env),_tt(e["target"],schema,env); r=schema.get("relations",{}).get(e["relation"])
  if not r: raise TypeCheckError("undeclared relation")
  if (a,b)!=(r["source"],r["target"]): raise TypeCheckError("relation endpoint type mismatch")
 elif op=="MEMBER_OF":
  t=_tt(e["term"],schema,env); s=schema.get("sets",{}).get(e["set_ref"])
  if not s: raise TypeCheckError("unknown set_ref")
  if s.get("derived_from_target_labels",False): raise TypeCheckError("TARGET_LEAKAGE")
  if t!=s["element_type"]: raise TypeCheckError("MEMBER_OF element type mismatch")
 elif op=="COUNT":
  r=schema.get("relations",{}).get(e["query"]["relation"])
  if not r: raise TypeCheckError("COUNT undeclared relation")
  for k,typ in (("source",r["source"]),("target",r["target"])):
   if k in e["query"] and _tt(e["query"][k],schema,env)!=typ: raise TypeCheckError("COUNT endpoint type mismatch")
 elif op=="BEFORE":
  if _tt(e["first"],schema,env)!="Event" or _tt(e["second"],schema,env)!="Event": raise TypeCheckError("BEFORE requires Events")
 elif op=="STATE_IS":
  if _tt(e["entity"],schema,env) not in {"Entity","Ref(Entity)"} or _tt(e["state"],schema,env)!="State": raise TypeCheckError("STATE_IS type mismatch")
 elif op=="OBSERVED_AS":
  if _tt(e["entity"],schema,env) not in {"Entity","Ref(Entity)"} or _tt(e["sensor"],schema,env)!="Sensor" or _tt(e["interval"],schema,env)!="Interval":
   raise TypeCheckError("OBSERVED_AS type mismatch")
  _tt(e["value"],schema,env)
def typecheck(program,schema,type_env=None):
 p=normalize(program,schema); _type_expr(p["expr"],schema,type_env or {})
 return {"status":"TYPE_OK","ast_hash":p["ast_hash"],"schema_hash":p["schema_hash"]}
def _resolve(t,obj,env,events):
 if "field" in t:
  v=obj
  for k in t["field"].split("."):
   if not isinstance(v,dict) or k not in v:return MISSING
   v=v[k]
  return v
 if "var" in t:return env.get(t["var"],MISSING)
 if "const" in t:return t["const"]
 if "ref" in t:
  if t["type"]=="Event":return events.get(t["ref"],MISSING)
  if t["type"]=="Entity":return obj.get("entities",{}).get(t["ref"],MISSING)
  return obj.get("references",{}).get(t["type"],{}).get(t["ref"],MISSING)
 return MISSING
def _crisp(x):return TRUE if x else FALSE
def _cmp(op,a,b):
 if a is MISSING or b is MISSING:return UNKNOWN
 if a is None or b is None:
  if op=="EQ":return _crisp(a is b)
  if op=="NE":return _crisp(a is not b)
  return UNKNOWN
 try:return _crisp({"EQ":lambda:a==b,"NE":lambda:a!=b,"LT":lambda:a<b,"LE":lambda:a<=b,"GT":lambda:a>b,"GE":lambda:a>=b}[op]())
 except (TypeError,KeyError):return UNKNOWN
def _ev_fact(atom,evidence):
 row=evidence.get("facts",{}).get(canonical_hash(atom))
 if row is None:return None
 if not isinstance(row,dict):return UNKNOWN
 supports=row.get("supports",[]);refutes=row.get("refutes",[])
 if not isinstance(supports,(list,tuple)) or not isinstance(refutes,(list,tuple)):return UNKNOWN
 if any(not isinstance(x,str) or not x for x in (*supports,*refutes)):return UNKNOWN
 return Four.from_bits(bool(supports),bool(refutes))
def evaluate_atom(e,obj,schema,evidence=None,events=None,env=None):
 if not isinstance(obj,dict):raise TypeCheckError("object snapshot must be an object")
 evidence=evidence or {};events=events or {};env=env or {}
 if not isinstance(evidence,dict) or not isinstance(events,dict) or not isinstance(env,dict):raise TypeCheckError("evidence/events/environment must be objects")
 fact=_ev_fact(e,evidence)
 if fact is not None:return fact
 op=e["op"]
 if op in {"EQ","NE","LT","LE","GT","GE"}:return _cmp(op,*[_resolve(t,obj,env,events) for t in e["args"]])
 if op=="EXISTS":
  v=_resolve(e["arg"],obj,env,events)
  if v is not MISSING:return TRUE
  root=e["arg"].get("field","").split(".")[0] if "field" in e["arg"] else None
  return FALSE if root and root in obj.get("_complete_fields",[]) else UNKNOWN
 if op=="INSTANCE_OF":
  v=_resolve(e["term"],obj,env,events)
  if v is MISSING:return UNKNOWN
  return _crisp((v.get("type") if isinstance(v,dict) else obj.get("type"))==e["type_ref"])
 if op=="RELATES":
  a,b=_resolve(e["source"],obj,env,events),_resolve(e["target"],obj,env,events)
  if a is MISSING or b is MISSING:return UNKNOWN
  hit=any(x.get("type")==e["relation"] and x.get("from")==a and x.get("to")==b for x in obj.get("relations",[]))
  if hit:return TRUE
  closed=e["relation"] in obj.get("_closed_relations",[]) or schema.get("relations",{}).get(e["relation"],{}).get("closed",False)
  return FALSE if closed else UNKNOWN
 if op=="MEMBER_OF":
  v=_resolve(e["term"],obj,env,events)
  if v is MISSING:return UNKNOWN
  return _crisp(v in schema["sets"][e["set_ref"]].get("values",[]))
 if op=="COUNT":
  q=e["query"];edges=[x for x in obj.get("relations",[]) if x.get("type")==q["relation"]]
  for k,edgekey in (("source","from"),("target","to")):
   if k in q:
    v=_resolve(q[k],obj,env,events)
    if v is MISSING:return UNKNOWN
    edges=[x for x in edges if x.get(edgekey)==v]
  closed=q["relation"] in obj.get("_closed_relations",[]) or schema.get("relations",{}).get(q["relation"],{}).get("closed",False)
  if not closed:return UNKNOWN
  n=len({str(x.get("id",_canon(x))) for x in edges})
  return _cmp(e["comparator"],n,e["value"])
 if op=="BEFORE":
  a,b=_resolve(e["first"],obj,env,events),_resolve(e["second"],obj,env,events)
  if not isinstance(a,dict) or not isinstance(b,dict):return UNKNOWN
  ta,tb=a.get("time",MISSING),b.get("time",MISSING)
  if not isinstance(ta,str) or not isinstance(tb,str):return UNKNOWN
  try:
   da=datetime.fromisoformat(ta.replace("Z","+00:00"));db=datetime.fromisoformat(tb.replace("Z","+00:00"))
   if da.tzinfo is None or db.tzinfo is None:return UNKNOWN
   return _crisp(da.astimezone(timezone.utc)<db.astimezone(timezone.utc))
  except ValueError:return UNKNOWN
 if op=="STATE_IS":
  a,b=_resolve(e["entity"],obj,env,events),_resolve(e["state"],obj,env,events)
  if a is MISSING or b is MISSING:return UNKNOWN
  return _cmp("EQ",a.get("state",MISSING) if isinstance(a,dict) else obj.get("state",MISSING),b)
 if op=="OBSERVED_AS":return UNKNOWN
 raise NormalizeError("unsupported atom "+op)
def evaluate_formula(e,obj,schema,evidence=None,events=None,env=None):
 op=e["op"]
 if op=="NOT":return fv_not(evaluate_formula(e["arg"],obj,schema,evidence,events,env))
 if op in {"AND","OR"}:
  fn=fv_and if op=="AND" else fv_or;acc=TRUE if op=="AND" else FALSE
  for x in e["args"]:acc=fn(acc,evaluate_formula(x,obj,schema,evidence,events,env))
  return acc
 if op=="IMPLIES":return fv_implies(evaluate_formula(e["left"],obj,schema,evidence,events,env),evaluate_formula(e["right"],obj,schema,evidence,events,env))
 return evaluate_atom(e,obj,schema,evidence,events,env)
def run(program_data,schema,obj,evidence=None,events=None,type_env=None,env=None):
 if not isinstance(obj,dict):raise TypeCheckError("object snapshot must be an object")
 p=parse_program(program_data);n=normalize(p,schema);tc=typecheck(n,schema,type_env)
 v=evaluate_formula(n["expr"],obj,schema,evidence,events,env)
 return {"status":"EVALUATED","value":v.value,"four_value":four_to_json(v),"binary_projection":project_binary(v),
  "dsl_version":DSL_VERSION,"semantic_version":SEMANTIC_VERSION,"normalizer_version":NORMALIZER_VERSION,
  "schema_hash":n["schema_hash"],"ast_hash":n["ast_hash"],"typecheck":tc}
