"""Bounded EAG-PS candidate generation and finite-language P(S) certificates.

Completeness is only within a frozen finite grammar/schema/constants/budget.
Heuristic and LLM candidate sources remain incomplete by construction.
"""
from __future__ import annotations
from dataclasses import dataclass,asdict
from enum import Enum
from hashlib import sha256
from itertools import combinations
import math
import json
from typing import Any,Mapping
from .model import FourValue

GRAMMAR_VERSION="LCSE-EAG-PS/0.2.0-EQ-NE-EXISTS"
MAX_SCHEMA_FIELDS=256
MAX_TOTAL_CONSTANTS=4096
MAX_CANDIDATE_NODES=10000
MAX_UNIVERSE_OBJECTS=4096
MAX_TRUTH_TABLE_CELLS=2000000
MAX_SEARCH_COMBINATIONS=100000
MAX_DP_STATES=100000
MAX_DP_TRANSITIONS=2000000
MAX_COVERAGE_OPS=10000000
MAX_CERTIFICATE_BYTES=32000000
MAX_MINIMUM_WITNESS_REFS=1000000
MAX_EVIDENCE_REFS=1024
MAX_REF_LENGTH=512
MAX_STRING_VALUE_LENGTH=4096

class GenerationStatus(str,Enum):
    GENERATION_COMPLETE_WITHIN_BOUNDS="GENERATION_COMPLETE_WITHIN_BOUNDS"
    GENERATION_INCOMPLETE="GENERATION_INCOMPLETE"
    SEARCH_BUDGET_EXCEEDED="SEARCH_BUDGET_EXCEEDED"
    SEARCH_INCOMPLETE="SEARCH_INCOMPLETE"
class PSCheckStatus(str,Enum):
    PASS="PASS"
    FAIL="FAIL"
    INCONCLUSIVE_RESOURCE_LIMIT="INCONCLUSIVE_RESOURCE_LIMIT"
    INCONCLUSIVE_EVIDENCE="INCONCLUSIVE_EVIDENCE"

class PSResourceLimitError(ValueError):
    pass

class PSInconclusiveEvidenceError(ValueError):
    pass

@dataclass(frozen=True)
class PSCheckResult:
    status:PSCheckStatus
    issues:tuple[str,...]=()

class PSStatus(str,Enum):
    CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE="CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE"
    MINIMAL_WITHIN_GENERATED_CANDIDATES="MINIMAL_WITHIN_GENERATED_CANDIDATES"
    INSUFFICIENT_EVIDENCE="INSUFFICIENT_EVIDENCE"
    EVIDENCE_CONFLICT="EVIDENCE_CONFLICT"
    NOT_FINITE_DEFINABLE_IN_LANGUAGE="NOT_FINITE_DEFINABLE_IN_LANGUAGE"
    NO_REPRESENTATION_FOUND_IN_GENERATED_CANDIDATES="NO_REPRESENTATION_FOUND_IN_GENERATED_CANDIDATES"
    SEARCH_BUDGET_EXCEEDED="SEARCH_BUDGET_EXCEEDED"

@dataclass(frozen=True)
class CandidateAtom:
    candidate_id:str; op:str; field:str; field_type:str; value:Any=None
    def ast(self):
        return {"grammar":GRAMMAR_VERSION,"op":self.op,"field":self.field,"field_type":self.field_type,"value":self.value}
@dataclass(frozen=True)
class CandidateManifest:
    grammar_version:str
    schema:tuple[tuple[str,str],...]
    constants:tuple[tuple[str,tuple[Any,...]],...]
    schema_hash:str
    constants_hash:str
    candidate_count:int
    expected_candidate_count:int
    max_nodes:int
    complete_within_bounds:bool
    generator:str
    generator_version:str
    manifest_hash:str
@dataclass(frozen=True)
class CandidateGeneration:
    status:GenerationStatus; candidates:tuple[CandidateAtom,...]; manifest:CandidateManifest
@dataclass(frozen=True)
class PSResult:
    status:PSStatus; selected:tuple[str,...]; all_minima:tuple[tuple[str,...],...]
    certificate:Mapping[str,Any]; unresolved:tuple[str,...]=()

def canonical_json(value:Any)->str:
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def digest(value:Any)->str:
    return sha256(canonical_json(value).encode("utf-8")).hexdigest()
def _preflight_certificate_payload(certificate:Mapping[str,Any], universe:tuple[str,...],
                                  target:tuple[str,...], truth_table:Mapping[str,Mapping[str,FourValue]],
                                  *, allow_minima:bool)->None:
    if len(universe)>MAX_UNIVERSE_OBJECTS or len(target)>MAX_UNIVERSE_OBJECTS:
        raise PSResourceLimitError("EAG_PS_CHECKER_UNIVERSE_OR_TARGET_LIMIT_EXCEEDED")
    if len(truth_table)>MAX_CANDIDATE_NODES:
        raise PSResourceLimitError("EAG_PS_CHECKER_CANDIDATE_COUNT_LIMIT_EXCEEDED")
    cells=0
    for row in truth_table.values():
        if not isinstance(row,Mapping):
            raise ValueError("EAG_PS_CANDIDATE_TABLE_INVALID")
        cells+=len(row)
        if cells>MAX_TRUTH_TABLE_CELLS:
            raise PSResourceLimitError("EAG_PS_CHECKER_TRUTH_TABLE_CELL_LIMIT_EXCEEDED")
    if not isinstance(certificate,Mapping) or len(certificate)>64:
        raise ValueError("EAG_PS_CERTIFICATE_SHAPE_INVALID")
    for key in ("universe","target","candidate_ids","evidence_refs"):
        value=certificate.get(key,())
        if not isinstance(value,(tuple,list)):
            raise ValueError("EAG_PS_CERTIFICATE_SEQUENCE_INVALID:"+key)
        limit=MAX_CANDIDATE_NODES if key=="candidate_ids" else MAX_EVIDENCE_REFS if key=="evidence_refs" else MAX_UNIVERSE_OBJECTS
        if len(value)>limit:
            raise PSResourceLimitError("EAG_PS_CERTIFICATE_SEQUENCE_LIMIT_EXCEEDED:"+key)
    if allow_minima:
        minima=certificate.get("all_minima",())
        if not isinstance(minima,(tuple,list)):
            raise ValueError("EAG_PS_CERTIFICATE_MINIMA_INVALID")
        if len(minima)>MAX_SEARCH_COMBINATIONS:
            raise PSResourceLimitError("EAG_PS_CERTIFICATE_MINIMA_COUNT_LIMIT_EXCEEDED")
        witness_refs=0
        for combo in minima:
            if not isinstance(combo,(tuple,list)):
                raise ValueError("EAG_PS_CERTIFICATE_MINIMUM_INVALID")
            witness_refs+=len(combo)
            if witness_refs>MAX_MINIMUM_WITNESS_REFS:
                raise PSResourceLimitError("EAG_PS_CERTIFICATE_MINIMUM_WITNESS_LIMIT_EXCEEDED")
    embedded_table=certificate.get("truth_table",{})
    if not isinstance(embedded_table,Mapping) or len(embedded_table)>MAX_CANDIDATE_NODES:
        raise PSResourceLimitError("EAG_PS_EMBEDDED_TRUTH_TABLE_CANDIDATE_LIMIT_EXCEEDED")
    embedded_cells=0
    for row in embedded_table.values():
        if not isinstance(row,Mapping):
            raise ValueError("EAG_PS_EMBEDDED_TRUTH_TABLE_INVALID")
        embedded_cells+=len(row)
        if embedded_cells>MAX_TRUTH_TABLE_CELLS:
            raise PSResourceLimitError("EAG_PS_EMBEDDED_TRUTH_TABLE_CELL_LIMIT_EXCEEDED")
    for key in ("anchor_ref","scope_ref","precision"):
        value=certificate.get(key)
        if isinstance(value,str) and len(value)>MAX_REF_LENGTH:
            raise PSResourceLimitError("EAG_PS_CERTIFICATE_CONTEXT_REF_LIMIT_EXCEEDED")
    if len(canonical_json(certificate).encode("utf-8"))>MAX_CERTIFICATE_BYTES:
        raise PSResourceLimitError("EAG_PS_CERTIFICATE_BYTE_LIMIT_EXCEEDED")


def _valid_value(value:Any,typ:str)->bool:
    if typ=="Bool": return type(value) is bool
    if typ=="Int": return type(value) is int
    if typ=="Real": return type(value) in (int,float) and type(value) is not bool and (type(value) is int or math.isfinite(value))
    if typ=="String": return isinstance(value,str) and len(value)<=MAX_STRING_VALUE_LENGTH
    if typ in {"Entity","Event","State","Relation","Time","Space"}:
        return (isinstance(value,str) and len(value)<=MAX_REF_LENGTH) or (type(value) in (int,float) and (type(value) is int or math.isfinite(value)))
    return False
def _make_atom(op:str,field:str,typ:str,value:Any=None)->CandidateAtom:
    body={"grammar":GRAMMAR_VERSION,"op":op,"field":field,"field_type":typ,"value":value}
    return CandidateAtom(digest(body)[:20],op,field,typ,value)

def generate_finite_candidates(
    schema:Mapping[str,str],
    constants:Mapping[str,list[Any]],
    *,
    max_nodes:int=10000,
    generator:str="finite-enumerator",
    generator_version:str="0.2.0",
)->CandidateGeneration:
    supported_types={"Bool","Int","Real","String","Entity","Event","State","Relation","Time","Space"}
    if type(max_nodes) is not int or max_nodes<1:
        raise ValueError("EAG_PS_INVALID_SEARCH_BUDGET")
    if max_nodes>MAX_CANDIDATE_NODES:
        raise ValueError("EAG_PS_CANDIDATE_NODE_LIMIT_EXCEEDED")
    if not isinstance(schema,Mapping) or not isinstance(constants,Mapping) or not schema:
        raise ValueError("EAG_PS_INVALID_SCHEMA")
    if len(schema)>MAX_SCHEMA_FIELDS or len(constants)>MAX_SCHEMA_FIELDS:
        raise ValueError("EAG_PS_SCHEMA_FIELD_LIMIT_EXCEEDED")
    if any(not isinstance(k,str) or not k.strip() or len(k)>MAX_REF_LENGTH for k in schema):
        raise ValueError("EAG_PS_INVALID_SCHEMA")
    if not all(isinstance(v,str) and v in supported_types for v in schema.values()):
        raise ValueError("EAG_PS_UNSUPPORTED_FIELD_TYPE")
    if not all(isinstance(v,str) and v.strip() and len(v)<=128 for v in (generator,generator_version)):
        raise ValueError("EAG_PS_GENERATOR_PROVENANCE_REQUIRED")
    if not set(constants).issubset(set(schema)):
        raise ValueError("EAG_PS_CONSTANT_FIELD_OUTSIDE_SCHEMA")
    if any(not isinstance(v,(list,tuple)) for v in constants.values()):
        raise ValueError("EAG_PS_CONSTANTS_MUST_BE_SEQUENCES")
    if sum(len(v) for v in constants.values())>MAX_TOTAL_CONSTANTS:
        raise ValueError("EAG_PS_TOTAL_CONSTANT_LIMIT_EXCEEDED")

    schema_items=tuple(sorted((field,typ) for field,typ in schema.items()))
    normalized_constants={}
    for field,typ in schema_items:
        values=tuple(constants.get(field,()))
        if any(not _valid_value(value,typ) for value in values):
            raise ValueError("EAG_PS_CONSTANT_TYPE_MISMATCH:"+field)
        keys=[canonical_json(value) for value in values]
        if len(keys)!=len(set(keys)):
            raise ValueError("EAG_PS_DUPLICATE_CONSTANT:"+field)
        normalized_constants[field]=tuple(sorted(values,key=canonical_json))
    constants_items=tuple((field,normalized_constants[field]) for field,_ in schema_items)
    schema_hash=digest(dict(schema_items))
    constants_hash=digest({field:list(values) for field,values in constants_items})
    expected_count=sum(1+2*len(values) for _,values in constants_items)

    candidates=[]
    for field,typ in schema_items:
        if len(candidates)<max_nodes:
            candidates.append(_make_atom("EXISTS",field,typ))
        for value in normalized_constants[field]:
            if len(candidates)<max_nodes:
                candidates.append(_make_atom("EQ",field,typ,value))
            if len(candidates)<max_nodes:
                candidates.append(_make_atom("NE",field,typ,value))
            if len(candidates)>=max_nodes:
                break
        if len(candidates)>=max_nodes:
            break
    ids=[candidate.candidate_id for candidate in candidates]
    if len(ids)!=len(set(ids)):
        raise ValueError("EAG_PS_DUPLICATE_CANONICAL_CANDIDATE")
    complete=expected_count<=max_nodes
    body={
        "grammar_version":GRAMMAR_VERSION,
        "schema":schema_items,
        "constants":constants_items,
        "schema_hash":schema_hash,
        "constants_hash":constants_hash,
        "candidate_count":len(candidates),
        "expected_candidate_count":expected_count,
        "max_nodes":max_nodes,
        "complete_within_bounds":complete,
        "generator":generator.strip(),
        "generator_version":generator_version.strip(),
    }
    manifest=CandidateManifest(**body,manifest_hash=digest(body))
    status=(
        GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
        if complete else GenerationStatus.SEARCH_BUDGET_EXCEEDED
    )
    return CandidateGeneration(status,tuple(candidates),manifest)


def validate_candidate_generation(generation:CandidateGeneration)->bool:
    supported_types={"Bool","Int","Real","String","Entity","Event","State","Relation","Time","Space"}
    if not isinstance(generation,CandidateGeneration) or not isinstance(generation.manifest,CandidateManifest):
        return False
    if len(generation.candidates)>MAX_CANDIDATE_NODES:
        return False
    manifest=generation.manifest
    if not isinstance(manifest.schema,tuple) or not isinstance(manifest.constants,tuple):
        return False
    if len(manifest.schema)>MAX_SCHEMA_FIELDS or len(manifest.constants)>MAX_SCHEMA_FIELDS:
        return False
    if any(not isinstance(item,tuple) or len(item)!=2 or not isinstance(item[1],tuple)
           for item in manifest.constants):
        return False
    if sum(len(item[1]) for item in manifest.constants)>MAX_TOTAL_CONSTANTS:
        return False
    try:
        body=asdict(manifest)
        claimed=body.pop("manifest_hash")
        if claimed!=digest(body) or manifest.grammar_version!=GRAMMAR_VERSION:
            return False
        if (
            not isinstance(manifest.generator,str) or not manifest.generator.strip()
            or not isinstance(manifest.generator_version,str) or not manifest.generator_version.strip()
            or not isinstance(manifest.schema,tuple) or not manifest.schema
            or not isinstance(manifest.constants,tuple)
        ):
            return False
        if any(not isinstance(x,str) or not x for x in (
            manifest.schema_hash,manifest.constants_hash,manifest.manifest_hash,
        )):
            return False
        if any(len(x)!=64 or any(ch not in "0123456789abcdef" for ch in x) for x in (
            manifest.schema_hash,manifest.constants_hash,manifest.manifest_hash,
        )):
            return False
        if (
            type(manifest.max_nodes) is not int or manifest.max_nodes<1 or manifest.max_nodes>MAX_CANDIDATE_NODES
            or type(manifest.candidate_count) is not int or manifest.candidate_count<0 or manifest.candidate_count>MAX_CANDIDATE_NODES
            or type(manifest.expected_candidate_count) is not int or manifest.expected_candidate_count<1
            or type(manifest.complete_within_bounds) is not bool
        ):
            return False
        schema_items=manifest.schema
        if len(schema_items)>MAX_SCHEMA_FIELDS:
            return False
        schema_fields=[]
        schema_map={}
        for item in schema_items:
            if (
                not isinstance(item,tuple) or len(item)!=2
                or not isinstance(item[0],str) or not item[0].strip()
                or not isinstance(item[1],str) or item[1] not in supported_types
            ):
                return False
            schema_fields.append(item[0])
            schema_map[item[0]]=item[1]
        if schema_fields!=sorted(schema_fields) or len(schema_fields)!=len(set(schema_fields)):
            return False
        constants_items=manifest.constants
        constant_fields=[]
        constants_map={}
        for item in constants_items:
            if not isinstance(item,tuple) or len(item)!=2:
                return False
            field,values=item
            if field not in schema_map or not isinstance(values,tuple):
                return False
            if any(not _valid_value(value,schema_map[field]) for value in values):
                return False
            keys=[canonical_json(value) for value in values]
            if keys!=sorted(keys) or len(keys)!=len(set(keys)):
                return False
            constant_fields.append(field)
            constants_map[field]=values
        if constant_fields!=schema_fields or sum(len(values) for values in constants_map.values())>MAX_TOTAL_CONSTANTS:
            return False
        if digest(schema_map)!=manifest.schema_hash:
            return False
        if digest({field:list(constants_map[field]) for field in schema_fields})!=manifest.constants_hash:
            return False

        expected=[]
        for field in schema_fields:
            typ=schema_map[field]
            expected.append(_make_atom("EXISTS",field,typ))
            for value in constants_map[field]:
                expected.extend((_make_atom("EQ",field,typ,value),_make_atom("NE",field,typ,value)))
        if manifest.expected_candidate_count!=len(expected):
            return False
        if not isinstance(generation.candidates,tuple):
            return False
        if manifest.candidate_count!=len(generation.candidates):
            return False
        if any(not isinstance(atom,CandidateAtom) for atom in generation.candidates):
            return False

        if generation.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS:
            return bool(
                manifest.complete_within_bounds
                and manifest.candidate_count==manifest.expected_candidate_count
                and manifest.expected_candidate_count<=manifest.max_nodes
                and generation.candidates==tuple(expected)
            )
        if generation.status is GenerationStatus.GENERATION_INCOMPLETE:
            if (
                manifest.complete_within_bounds
                or manifest.expected_candidate_count>manifest.max_nodes
                or manifest.candidate_count>manifest.expected_candidate_count
                or manifest.candidate_count>manifest.max_nodes
            ):
                return False
            cursor=iter(expected)
            return all(any(candidate==candidate_expected for candidate_expected in cursor)
                       for candidate in generation.candidates)
        if generation.status is GenerationStatus.SEARCH_BUDGET_EXCEEDED:
            return bool(
                not manifest.complete_within_bounds
                and manifest.expected_candidate_count>manifest.max_nodes
                and manifest.candidate_count==manifest.max_nodes
                and generation.candidates==tuple(expected[:manifest.max_nodes])
            )
        return False
    except (TypeError,ValueError,KeyError,AttributeError):
        return False


def mark_generation_incomplete(generation:CandidateGeneration,*,reason:str)->CandidateGeneration:
    if not validate_candidate_generation(generation): raise ValueError("EAG_PS_GENERATION_INVALID")
    if generation.status is GenerationStatus.SEARCH_BUDGET_EXCEEDED:
        raise ValueError("EAG_PS_BUDGET_EXCEEDED_CANNOT_BE_RELABELLED")
    if not isinstance(reason,str) or not reason.strip(): raise ValueError("EAG_PS_INCOMPLETE_REASON_REQUIRED")
    body={**asdict(generation.manifest),"complete_within_bounds":False,
        "generator":generation.manifest.generator+"+"+reason}
    body.pop("manifest_hash",None)
    return CandidateGeneration(GenerationStatus.GENERATION_INCOMPLETE,generation.candidates,
        CandidateManifest(**body,manifest_hash=digest(body)))

def evaluate_candidate(atom:CandidateAtom,row:Mapping[str,Any])->FourValue:
    if not isinstance(atom,CandidateAtom) or not isinstance(row,Mapping):
        raise ValueError("EAG_PS_CANDIDATE_EVALUATION_INPUT_INVALID")
    if atom.field not in row:
        complete_fields = row.get("_complete_fields", ())
        if not isinstance(complete_fields, (tuple, list, set, frozenset)) or any(
            not isinstance(name, str) or not name for name in complete_fields
        ):
            raise ValueError("EAG_PS_COMPLETE_FIELDS_INVALID")
        if atom.op == "EXISTS" and atom.field in complete_fields:
            return FourValue.FALSE
        return FourValue.UNKNOWN
    raw=row[atom.field]
    if isinstance(raw,FourValue): return raw
    if isinstance(raw,dict) and "__four__" in raw:
        try: return FourValue[raw["__four__"]]
        except (KeyError, TypeError): return FourValue.UNKNOWN
    if atom.op=="EXISTS":
        if raw is None: return FourValue.TRUE
        if not _valid_value(raw, atom.field_type):
            raise ValueError("EAG_PS_ROW_FIELD_TYPE_MISMATCH:"+atom.field)
        return FourValue.TRUE
    if raw is None: return FourValue.UNKNOWN
    if not _valid_value(raw, atom.field_type):
        raise ValueError("EAG_PS_ROW_FIELD_TYPE_MISMATCH:"+atom.field)
    try:
        if atom.op=="EQ": result=(raw==atom.value)
        elif atom.op=="NE": result=(raw!=atom.value)
        else: raise ValueError("EAG_PS_UNKNOWN_OPERATOR")
    except (TypeError,ValueError): return FourValue.UNKNOWN
    return FourValue.TRUE if result else FourValue.FALSE

def evaluate_candidate_table(generation:CandidateGeneration,rows:list[Mapping[str,Any]],*,id_field:str="id")->dict[str,dict[str,FourValue]]:
    if not validate_candidate_generation(generation): raise ValueError("EAG_PS_GENERATION_INVALID")
    if not isinstance(rows,list): raise ValueError("EAG_PS_ROWS_INVALID")
    if len(rows)>MAX_UNIVERSE_OBJECTS or len(generation.candidates)>MAX_CANDIDATE_NODES:
        raise ValueError("EAG_PS_UNIVERSE_OR_CANDIDATE_LIMIT_EXCEEDED")
    if len(rows)*len(generation.candidates)>MAX_TRUTH_TABLE_CELLS:
        raise ValueError("EAG_PS_TRUTH_TABLE_CELL_LIMIT_EXCEEDED")
    ids=[row.get(id_field) for row in rows]
    if any(not isinstance(x,str) or not x for x in ids) or len(ids)!=len(set(ids)):
        raise ValueError("EAG_PS_ROW_IDENTITIES_INVALID")
    return {c.candidate_id:{row[id_field]:evaluate_candidate(c,row) for row in rows} for c in generation.candidates}

def solve_ps(generation:CandidateGeneration,*,universe:tuple[str,...],target:tuple[str,...],
             truth_table:Mapping[str,Mapping[str,FourValue]],anchor_ref:str,scope_ref:str,
             evidence_refs:tuple[str,...],precision:str="DECLARED",
             max_search_combinations:int=100000)->PSResult:
    """Exact minimum-cardinality cover within a frozen finite language and explicit search budget.

    A negative result from an incomplete generator is deliberately NOT treated as
    proof that the target is undefinable in the full frozen language.
    """
    if not validate_candidate_generation(generation): raise ValueError("EAG_PS_GENERATION_INVALID")
    if not all(isinstance(x,str) and x and len(x)<=MAX_REF_LENGTH for x in (anchor_ref,scope_ref,precision)): raise ValueError("EAG_PS_CERTIFICATE_CONTEXT_REQUIRED")
    if type(max_search_combinations) is not int or max_search_combinations<1:
        raise ValueError("EAG_PS_INVALID_SEARCH_COMBINATION_BUDGET")
    if max_search_combinations>MAX_SEARCH_COMBINATIONS:
        raise ValueError("EAG_PS_SEARCH_COMBINATION_LIMIT_EXCEEDED")
    if (not isinstance(evidence_refs,tuple) or len(evidence_refs)>MAX_EVIDENCE_REFS
        or any(not isinstance(x,str) or not x or len(x)>MAX_REF_LENGTH for x in evidence_refs)
        or len(evidence_refs)!=len(set(evidence_refs))):
        raise ValueError("EAG_PS_EVIDENCE_REFERENCES_INVALID")
    if not isinstance(universe,tuple) or not isinstance(target,tuple): raise ValueError("EAG_PS_UNIVERSE_TARGET_MUST_BE_TUPLES")
    if len(universe)>MAX_UNIVERSE_OBJECTS or len(target)>MAX_UNIVERSE_OBJECTS or len(generation.candidates)>MAX_CANDIDATE_NODES:
        return PSResult(PSStatus.SEARCH_BUDGET_EXCEEDED,(),(),{"phase":"INPUT_RESOURCE_LIMIT","max_universe_objects":MAX_UNIVERSE_OBJECTS,"max_candidate_nodes":MAX_CANDIDATE_NODES})
    if len(universe)*len(generation.candidates)>MAX_TRUTH_TABLE_CELLS:
        return PSResult(PSStatus.SEARCH_BUDGET_EXCEEDED,(),(),{"phase":"TRUTH_TABLE_RESOURCE_LIMIT","max_truth_table_cells":MAX_TRUTH_TABLE_CELLS})
    if any(not isinstance(x,str) or not x or len(x)>MAX_REF_LENGTH for x in (*universe,*target)): raise ValueError("EAG_PS_UNIVERSE_TARGET_INVALID")
    U=tuple(sorted(universe)); T=tuple(sorted(target)); N=tuple(sorted(set(U)-set(T)))
    if len(U)>MAX_UNIVERSE_OBJECTS or len(generation.candidates)>MAX_CANDIDATE_NODES:
        return PSResult(PSStatus.SEARCH_BUDGET_EXCEEDED,(),(),{"phase":"INPUT_RESOURCE_LIMIT","max_universe_objects":MAX_UNIVERSE_OBJECTS,"max_candidate_nodes":MAX_CANDIDATE_NODES})
    if len(U)*len(generation.candidates)>MAX_TRUTH_TABLE_CELLS:
        return PSResult(PSStatus.SEARCH_BUDGET_EXCEEDED,(),(),{"phase":"TRUTH_TABLE_RESOURCE_LIMIT","max_truth_table_cells":MAX_TRUTH_TABLE_CELLS})
    if generation.status is GenerationStatus.SEARCH_BUDGET_EXCEEDED:
        return PSResult(PSStatus.SEARCH_BUDGET_EXCEEDED,(),(),{"phase":"CANDIDATE_GENERATION","generation_status":generation.status.value})
    if not U or not T or len(U)!=len(set(U)) or len(T)!=len(set(T)) or not set(T).issubset(set(U)):
        raise ValueError("EAG_PS_INVALID_UNIVERSE_OR_TARGET")
    if not isinstance(truth_table,Mapping):
        raise ValueError("EAG_PS_CANDIDATE_TABLE_INVALID")
    if len(truth_table)>MAX_CANDIDATE_NODES:
        return PSResult(PSStatus.SEARCH_BUDGET_EXCEEDED,(),(),{"phase":"CANDIDATE_TABLE_RESOURCE_LIMIT","max_candidate_nodes":MAX_CANDIDATE_NODES})
    if any(not isinstance(row,Mapping) for row in truth_table.values()):
        raise ValueError("EAG_PS_CANDIDATE_TABLE_INVALID")
    table_cells=sum(len(row) for row in truth_table.values())
    if table_cells>MAX_TRUTH_TABLE_CELLS:
        return PSResult(PSStatus.SEARCH_BUDGET_EXCEEDED,(),(),{"phase":"TRUTH_TABLE_RESOURCE_LIMIT","max_truth_table_cells":MAX_TRUTH_TABLE_CELLS})
    if set(truth_table)!={c.candidate_id for c in generation.candidates}: raise ValueError("EAG_PS_CANDIDATE_TABLE_MISMATCH")
    unknown=[]; conflicts=[]; normalized={}
    for cid,row in truth_table.items():
        if set(row)!=set(U): raise ValueError("EAG_PS_NON_TOTAL_TRUTH_TABLE")
        normalized[cid]={}
        for oid,value in row.items():
            if not isinstance(value,FourValue): raise ValueError("EAG_PS_INVALID_FOUR_VALUE")
            normalized[cid][oid]=value.value
            if value is FourValue.UNKNOWN: unknown.append((cid,oid))
            if value is FourValue.CONFLICT: conflicts.append((cid,oid))
    if conflicts: return PSResult(PSStatus.EVIDENCE_CONFLICT,(),(),{"conflicts":conflicts})
    if unknown: return PSResult(PSStatus.INSUFFICIENT_EVIDENCE,(),(),{"unknown":unknown})
    eligible=tuple(sorted(cid for cid,row in truth_table.items() if all(row[x] is FourValue.TRUE for x in T)))
    coverage={cid:frozenset(x for x in N if truth_table[cid][x] is FourValue.FALSE) for cid in eligible}
    minima=[]; examined=0; budget_exceeded=False; budget_phase="MINIMUM_SEARCH"; coverage_ops=0
    if not N:
        minima=[tuple()]
    else:
        for k in range(len(eligible)+1):
            found=[]; found_witness_refs=0
            for combo in combinations(eligible,k):
                examined+=1
                if examined>max_search_combinations:
                    budget_exceeded=True
                    break
                coverage_ops+=sum(len(coverage[c]) for c in combo)
                if coverage_ops>MAX_COVERAGE_OPS:
                    budget_exceeded=True
                    budget_phase="COVERAGE_OPERATION_LIMIT"
                    break
                covered=frozenset().union(*(coverage[c] for c in combo)) if combo else frozenset()
                if covered==frozenset(N):
                    if found_witness_refs+len(combo)>MAX_MINIMUM_WITNESS_REFS:
                        budget_exceeded=True
                        budget_phase="MINIMUM_WITNESS_LIMIT"
                        break
                    found.append(combo)
                    found_witness_refs+=len(combo)
            if budget_exceeded: break
            if found:
                minima=found
                break
    if budget_exceeded:
        return PSResult(PSStatus.SEARCH_BUDGET_EXCEEDED,(),(),{
            "phase":budget_phase,"generation_status":generation.status.value,
            "max_search_combinations":max_search_combinations,
            "combinations_examined":min(examined,max_search_combinations+1)})
    if not minima:
        if generation.status is GenerationStatus.GENERATION_INCOMPLETE:
            return PSResult(PSStatus.NO_REPRESENTATION_FOUND_IN_GENERATED_CANDIDATES,(),(),{
                "generation_status":generation.status.value,"candidate_ids":tuple(sorted(truth_table)),
                "universe":U,"target":T,"anchor_ref":anchor_ref,"scope_ref":scope_ref,
                "precision":precision,"search_exhausted":True,
                "interpretation":"NO_REPRESENTATION_FOUND_IN_INCOMPLETE_GENERATED_SUBSET"})
        body={"schema":"LCSE-EAG-PS-NONEXISTENCE/0.1.0","status":PSStatus.NOT_FINITE_DEFINABLE_IN_LANGUAGE.value,
            "anchor_ref":anchor_ref,"scope_ref":scope_ref,"precision":precision,"universe":U,"target":T,
            "generation_status":generation.status.value,"manifest":asdict(generation.manifest),
            "candidate_ids":tuple(sorted(truth_table)),"truth_table":normalized,"eligible":eligible,
            "evidence_refs":tuple(sorted(evidence_refs)),
            "search":{"max_search_combinations":max_search_combinations,"combinations_examined":examined},
            "property_semantics":{"existence":"NO_COMPLETE_REPRESENTATION_WITHIN_FROZEN_FINITE_LANGUAGE",
                "completeness":"NO_COMPLETE_REPRESENTATION_TO_ASSESS","minimality":"NOT_APPLICABLE",
                "uniqueness":"SEMANTIC_TARGET_EXTENSION_UNIQUE_BY_FIXED_FRAME"}}
        return PSResult(PSStatus.NOT_FINITE_DEFINABLE_IN_LANGUAGE,(),(),{**body,"certificate_hash":digest(body)})
    selected=minima[0]
    witnesses={x:next(cid for cid in selected if x in coverage[cid]) for x in N}
    status=(PSStatus.CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE
        if generation.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
        else PSStatus.MINIMAL_WITHIN_GENERATED_CANDIDATES)
    domain=("FROZEN_FINITE_LANGUAGE" if generation.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
        else "GENERATED_CANDIDATES_ONLY")
    property_semantics={
        "existence":{"status":"EXISTS_WITHIN_"+domain,"domain":domain},
        "completeness":{"status":"BIDIRECTIONAL_EXTENSION_EQUALITY_WITHIN_DECLARED_UNIVERSE",
            "target_subset_satisfied":True,"non_target_excluded":True},
        "minimality":{"criterion":"MINIMUM_CARDINALITY","status":"MINIMUM_CARDINALITY_WITHIN_"+domain,
            "inclusion_minimal":True,"minimum_cardinality":len(selected)},
        "uniqueness":{"semantic_extension":"UNIQUE_BY_FIXED_FRAME_EXTENSIONALITY",
            "syntax_minimum":"UNIQUE" if len(minima)==1 else "MULTIPLE",
            "minimum_representation_count":len(minima)},
    }
    body={"schema":"LCSE-EAG-PS-CERT/0.1.0","status":status.value,"anchor_ref":anchor_ref,
        "scope_ref":scope_ref,"precision":precision,"universe":U,"target":T,
        "generation_status":generation.status.value,"manifest":asdict(generation.manifest),
        "candidate_ids":tuple(sorted(truth_table)),"truth_table":normalized,
        "eligible":eligible,"selected":selected,"all_minima":tuple(minima),
        "minimum_cardinality":len(selected),"negative_witnesses":witnesses,
        "evidence_refs":tuple(sorted(evidence_refs)),
        "search":{"max_search_combinations":max_search_combinations,"combinations_examined":examined},
        "property_semantics":property_semantics}
    return PSResult(status,selected,tuple(minima),{**body,"certificate_hash":digest(body)})

def _restore_certificate_arrays(value: Any) -> Any:
    """Normalize JSON arrays back to the immutable tuple form used by EAG-PS certificates."""
    if isinstance(value, Mapping):
        return {key: _restore_certificate_arrays(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return tuple(_restore_certificate_arrays(item) for item in value)
    return value


def _check_ps_certificate(certificate:Mapping[str,Any],*,generation:CandidateGeneration,
                         universe:tuple[str,...],target:tuple[str,...],
                         truth_table:Mapping[str,Mapping[str,FourValue]],
                         anchor_ref:str|None=None,scope_ref:str|None=None,
                         evidence_refs:tuple[str,...]|None=None,precision:str|None=None,
                         max_search_combinations:int|None=None)->bool:
    """Independent bit-mask DP checker; does not trust solver coverage/minima fields."""
    if (not validate_candidate_generation(generation) or not isinstance(certificate,Mapping)
        or not isinstance(universe,tuple) or not isinstance(target,tuple)
        or not isinstance(truth_table,Mapping)):
        return False
    certificate = _restore_certificate_arrays(certificate)
    _preflight_certificate_payload(certificate,universe,target,truth_table,allow_minima=True)
    cert=dict(certificate); claimed=cert.pop("certificate_hash",None)
    try:
        if claimed!=digest(cert): return False
    except (TypeError,ValueError):
        return False
    if cert.get("schema")!="LCSE-EAG-PS-CERT/0.1.0": return False
    if not all(isinstance(cert.get(k),str) and cert.get(k) for k in ("anchor_ref","scope_ref","precision")): return False
    if anchor_ref is not None and cert.get("anchor_ref")!=anchor_ref: return False
    if scope_ref is not None and cert.get("scope_ref")!=scope_ref: return False
    if precision is not None and cert.get("precision")!=precision: return False
    if evidence_refs is not None and tuple(cert.get("evidence_refs",()))!=tuple(sorted(evidence_refs)): return False
    refs=tuple(cert.get("evidence_refs",()))
    if any(not isinstance(x,str) or not x for x in refs) or refs!=tuple(sorted(set(refs))): return False
    U=tuple(sorted(universe)); T=tuple(sorted(target)); N=tuple(sorted(set(U)-set(T)))
    if len(U)>MAX_UNIVERSE_OBJECTS or len(generation.candidates)>MAX_CANDIDATE_NODES:
        raise PSResourceLimitError("EAG_PS_CHECKER_UNIVERSE_OR_CANDIDATE_LIMIT_EXCEEDED")
    if len(U)*len(generation.candidates)>MAX_TRUTH_TABLE_CELLS:
        raise PSResourceLimitError("EAG_PS_CHECKER_TRUTH_TABLE_CELL_LIMIT_EXCEEDED")
    if len(U)!=len(set(U)) or len(T)!=len(set(T)) or not U or not T or not set(T).issubset(set(U)): return False
    if tuple(cert.get("universe",()))!=U or tuple(cert.get("target",()))!=T: return False
    if cert.get("manifest")!=asdict(generation.manifest) or cert.get("generation_status")!=generation.status.value: return False
    if generation.status is GenerationStatus.SEARCH_BUDGET_EXCEEDED: return False
    if set(truth_table)!={c.candidate_id for c in generation.candidates}: return False
    if tuple(cert.get("candidate_ids",()))!=tuple(sorted(truth_table)): return False
    eligible=[]
    for cid,row in truth_table.items():
        if set(row)!=set(U): return False
        if any(v in {FourValue.UNKNOWN,FourValue.CONFLICT} for v in row.values()):
            raise PSInconclusiveEvidenceError("EAG_PS_TRUTH_TABLE_UNKNOWN_OR_CONFLICT")
        if any(v not in {FourValue.TRUE,FourValue.FALSE} for v in row.values()): return False
        if all(row[x] is FourValue.TRUE for x in T): eligible.append(cid)
    eligible=tuple(sorted(eligible))
    normalized={cid:{oid:value.value for oid,value in row.items()} for cid,row in truth_table.items()}
    if cert.get("truth_table")!=normalized: return False
    if tuple(cert.get("eligible",()))!=eligible: return False
    bit={x:1<<i for i,x in enumerate(N)}; full=(1<<len(N))-1
    masks={cid:sum(bit[x] for x in N if truth_table[cid][x] is FourValue.FALSE) for cid in eligible}
    states={0:0}; dp_transitions=0
    for cid in eligible:
        nxt=dict(states)
        for mask,cost in states.items():
            dp_transitions+=1
            if dp_transitions>MAX_DP_TRANSITIONS:
                raise PSResourceLimitError("EAG_PS_CHECKER_DP_TRANSITION_LIMIT_EXCEEDED")
            combined=mask|masks[cid]; nxt[combined]=min(nxt.get(combined,10**9),cost+1)
        if len(nxt)>MAX_DP_STATES:
            raise PSResourceLimitError("EAG_PS_CHECKER_DP_STATE_LIMIT_EXCEEDED")
        states=nxt
    if full not in states: return False
    k=states[full]
    if cert.get("minimum_cardinality")!=k: return False
    search=cert.get("search")
    if not isinstance(search,Mapping): return False
    search_limit=search.get("max_search_combinations")
    if type(search_limit) is not int or search_limit<1 or search_limit>MAX_SEARCH_COMBINATIONS or (max_search_combinations is not None and search_limit!=max_search_combinations):
        return False
    expected_examined=sum(math.comb(len(eligible),size) for size in range(k+1)) if N else 0
    if search.get("combinations_examined")!=expected_examined:
        return False
    if expected_examined>search_limit:
        raise PSResourceLimitError("EAG_PS_CHECKER_COMBINATION_LIMIT_EXCEEDED")
    optima=[]; optima_witness_refs=0; optima_operations=0
    for combo in combinations(eligible,k):
        optima_operations+=len(combo)*max(1,(len(N)+63)//64)
        if optima_operations>MAX_COVERAGE_OPS:
            raise PSResourceLimitError("EAG_PS_CHECKER_OPTIMA_COVERAGE_LIMIT_EXCEEDED")
        covered=0
        for cid in combo: covered|=masks[cid]
        if covered==full:
            optima_witness_refs+=len(combo)
            if optima_witness_refs>MAX_MINIMUM_WITNESS_REFS:
                raise PSResourceLimitError("EAG_PS_CHECKER_OPTIMA_WITNESS_LIMIT_EXCEEDED")
            optima.append(combo)
    optima=tuple(optima)
    if tuple(tuple(x) for x in cert.get("all_minima",()))!=optima: return False
    selected=tuple(cert.get("selected",()))
    if not optima or selected!=optima[0]: return False
    expected={x:next(cid for cid in selected if x in {z for z in N if truth_table[cid][z] is FourValue.FALSE}) for x in N}
    if cert.get("negative_witnesses")!=expected: return False
    status=(PSStatus.CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE.value
        if generation.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
        else PSStatus.MINIMAL_WITHIN_GENERATED_CANDIDATES.value)
    domain=("FROZEN_FINITE_LANGUAGE" if generation.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
        else "GENERATED_CANDIDATES_ONLY")
    expected_properties={
        "existence":{"status":"EXISTS_WITHIN_"+domain,"domain":domain},
        "completeness":{"status":"BIDIRECTIONAL_EXTENSION_EQUALITY_WITHIN_DECLARED_UNIVERSE",
            "target_subset_satisfied":True,"non_target_excluded":True},
        "minimality":{"criterion":"MINIMUM_CARDINALITY","status":"MINIMUM_CARDINALITY_WITHIN_"+domain,
            "inclusion_minimal":True,"minimum_cardinality":k},
        "uniqueness":{"semantic_extension":"UNIQUE_BY_FIXED_FRAME_EXTENSIONALITY",
            "syntax_minimum":"UNIQUE" if len(optima)==1 else "MULTIPLE",
            "minimum_representation_count":len(optima)},
    }
    return cert.get("status")==status and cert.get("property_semantics")==expected_properties



def _check_ps_nonexistence_certificate(certificate:Mapping[str,Any],*,generation:CandidateGeneration,
                         universe:tuple[str,...],target:tuple[str,...],
                         truth_table:Mapping[str,Mapping[str,FourValue]],
                         anchor_ref:str|None=None,scope_ref:str|None=None,
                         evidence_refs:tuple[str,...]|None=None,precision:str|None=None,
                         max_search_combinations:int|None=None)->bool:
    """Independently verify that no subset of a complete frozen finite language defines the target."""
    if (not validate_candidate_generation(generation)
        or generation.status is not GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
        or not isinstance(certificate,Mapping) or not isinstance(universe,tuple)
        or not isinstance(target,tuple) or not isinstance(truth_table,Mapping)):
        return False
    certificate = _restore_certificate_arrays(certificate)
    _preflight_certificate_payload(certificate,universe,target,truth_table,allow_minima=False)
    cert=dict(certificate);claimed=cert.pop("certificate_hash",None)
    try:
        if claimed!=digest(cert): return False
    except (TypeError,ValueError):
        return False
    if cert.get("schema")!="LCSE-EAG-PS-NONEXISTENCE/0.1.0" or cert.get("status")!=PSStatus.NOT_FINITE_DEFINABLE_IN_LANGUAGE.value:
        return False
    if not all(isinstance(cert.get(k),str) and cert.get(k) for k in ("anchor_ref","scope_ref","precision")):
        return False
    if anchor_ref is not None and cert.get("anchor_ref")!=anchor_ref: return False
    if scope_ref is not None and cert.get("scope_ref")!=scope_ref: return False
    if precision is not None and cert.get("precision")!=precision: return False
    refs=tuple(cert.get("evidence_refs",()))
    if any(not isinstance(x,str) or not x for x in refs) or refs!=tuple(sorted(set(refs))): return False
    if evidence_refs is not None and refs!=tuple(sorted(evidence_refs)): return False
    U=tuple(sorted(universe));T=tuple(sorted(target));N=tuple(sorted(set(U)-set(T)))
    if len(U)>MAX_UNIVERSE_OBJECTS or len(generation.candidates)>MAX_CANDIDATE_NODES:
        raise PSResourceLimitError("EAG_PS_NONEXISTENCE_UNIVERSE_OR_CANDIDATE_LIMIT_EXCEEDED")
    if len(U)*len(generation.candidates)>MAX_TRUTH_TABLE_CELLS:
        raise PSResourceLimitError("EAG_PS_NONEXISTENCE_TRUTH_TABLE_CELL_LIMIT_EXCEEDED")
    if not U or not T or not N or len(U)!=len(set(U)) or len(T)!=len(set(T)) or not set(T).issubset(set(U)):
        return False
    if tuple(cert.get("universe",()))!=U or tuple(cert.get("target",()))!=T:
        return False
    if cert.get("manifest")!=asdict(generation.manifest) or cert.get("generation_status")!=generation.status.value:
        return False
    if set(truth_table)!={x.candidate_id for x in generation.candidates} or tuple(cert.get("candidate_ids",()))!=tuple(sorted(truth_table)):
        return False
    eligible=[]
    for cid,row in truth_table.items():
        if set(row)!=set(U):
            return False
        if any(value in {FourValue.UNKNOWN,FourValue.CONFLICT} for value in row.values()):
            raise PSInconclusiveEvidenceError("EAG_PS_NONEXISTENCE_TRUTH_TABLE_UNKNOWN_OR_CONFLICT")
        if any(value not in {FourValue.TRUE,FourValue.FALSE} for value in row.values()):
            return False
        if all(row[x] is FourValue.TRUE for x in T):
            eligible.append(cid)
    eligible=tuple(sorted(eligible))
    normalized={cid:{oid:value.value for oid,value in row.items()} for cid,row in truth_table.items()}
    if tuple(cert.get("eligible",()))!=eligible or cert.get("truth_table")!=normalized:
        return False
    search=cert.get("search")
    if not isinstance(search,Mapping): return False
    limit=search.get("max_search_combinations")
    if type(limit) is not int or limit<1 or limit>MAX_SEARCH_COMBINATIONS or (max_search_combinations is not None and limit!=max_search_combinations):
        return False
    examined=2**len(eligible)
    if search.get("combinations_examined")!=examined:
        return False
    if examined>limit:
        raise PSResourceLimitError("EAG_PS_NONEXISTENCE_COMBINATION_LIMIT_EXCEEDED")
    bit={x:1<<i for i,x in enumerate(N)};full=(1<<len(N))-1
    reachable={0}; dp_transitions=0
    for cid in eligible:
        mask=sum(bit[x] for x in N if truth_table[cid][x] is FourValue.FALSE)
        for old in tuple(reachable):
            dp_transitions+=1
            if dp_transitions>MAX_DP_TRANSITIONS:
                raise PSResourceLimitError("EAG_PS_NONEXISTENCE_DP_TRANSITION_LIMIT_EXCEEDED")
            reachable.add(old|mask)
        if len(reachable)>MAX_DP_STATES:
            raise PSResourceLimitError("EAG_PS_NONEXISTENCE_STATE_LIMIT_EXCEEDED")
    if full in reachable:
        return False
    expected={"existence":"NO_COMPLETE_REPRESENTATION_WITHIN_FROZEN_FINITE_LANGUAGE",
        "completeness":"NO_COMPLETE_REPRESENTATION_TO_ASSESS","minimality":"NOT_APPLICABLE",
        "uniqueness":"SEMANTIC_TARGET_EXTENSION_UNIQUE_BY_FIXED_FRAME"}
    return cert.get("property_semantics")==expected


def check_ps_certificate_detailed(certificate:Mapping[str,Any],*,generation:CandidateGeneration,
                         universe:tuple[str,...],target:tuple[str,...],
                         truth_table:Mapping[str,Mapping[str,FourValue]],
                         anchor_ref:str|None=None,scope_ref:str|None=None,
                         evidence_refs:tuple[str,...]|None=None,precision:str|None=None,
                         max_search_combinations:int|None=None)->PSCheckResult:
    try:
        valid=_check_ps_certificate(certificate,generation=generation,universe=universe,
            target=target,truth_table=truth_table,anchor_ref=anchor_ref,scope_ref=scope_ref,
            evidence_refs=evidence_refs,precision=precision,
            max_search_combinations=max_search_combinations)
    except PSResourceLimitError as exc:
        return PSCheckResult(PSCheckStatus.INCONCLUSIVE_RESOURCE_LIMIT,(str(exc),))
    except PSInconclusiveEvidenceError as exc:
        return PSCheckResult(PSCheckStatus.INCONCLUSIVE_EVIDENCE,(str(exc),))
    except (TypeError,ValueError,KeyError,AttributeError,IndexError):
        return PSCheckResult(PSCheckStatus.FAIL,("EAG_PS_CERTIFICATE_INVALID",))
    return PSCheckResult(PSCheckStatus.PASS if valid else PSCheckStatus.FAIL,())


def check_ps_certificate(certificate:Mapping[str,Any],*,generation:CandidateGeneration,
                         universe:tuple[str,...],target:tuple[str,...],
                         truth_table:Mapping[str,Mapping[str,FourValue]],
                         anchor_ref:str|None=None,scope_ref:str|None=None,
                         evidence_refs:tuple[str,...]|None=None,precision:str|None=None,
                         max_search_combinations:int|None=None)->bool:
    """Boolean compatibility wrapper; use the detailed API to distinguish resource limits."""
    return check_ps_certificate_detailed(
        certificate, generation=generation, universe=universe, target=target,
        truth_table=truth_table, anchor_ref=anchor_ref, scope_ref=scope_ref,
        evidence_refs=evidence_refs, precision=precision,
        max_search_combinations=max_search_combinations,
    ).status is PSCheckStatus.PASS


def check_ps_nonexistence_certificate_detailed(certificate:Mapping[str,Any],*,generation:CandidateGeneration,
                         universe:tuple[str,...],target:tuple[str,...],
                         truth_table:Mapping[str,Mapping[str,FourValue]],
                         anchor_ref:str|None=None,scope_ref:str|None=None,
                         evidence_refs:tuple[str,...]|None=None,precision:str|None=None,
                         max_search_combinations:int|None=None)->PSCheckResult:
    try:
        valid=_check_ps_nonexistence_certificate(certificate,generation=generation,
            universe=universe,target=target,truth_table=truth_table,anchor_ref=anchor_ref,
            scope_ref=scope_ref,evidence_refs=evidence_refs,precision=precision,
            max_search_combinations=max_search_combinations)
    except PSResourceLimitError as exc:
        return PSCheckResult(PSCheckStatus.INCONCLUSIVE_RESOURCE_LIMIT,(str(exc),))
    except PSInconclusiveEvidenceError as exc:
        return PSCheckResult(PSCheckStatus.INCONCLUSIVE_EVIDENCE,(str(exc),))
    except (TypeError,ValueError,KeyError,AttributeError,IndexError):
        return PSCheckResult(PSCheckStatus.FAIL,("EAG_PS_NONEXISTENCE_CERTIFICATE_INVALID",))
    return PSCheckResult(PSCheckStatus.PASS if valid else PSCheckStatus.FAIL,())


def check_ps_nonexistence_certificate(certificate:Mapping[str,Any],*,generation:CandidateGeneration,
                         universe:tuple[str,...],target:tuple[str,...],
                         truth_table:Mapping[str,Mapping[str,FourValue]],
                         anchor_ref:str|None=None,scope_ref:str|None=None,
                         evidence_refs:tuple[str,...]|None=None,precision:str|None=None,
                         max_search_combinations:int|None=None)->bool:
    return check_ps_nonexistence_certificate_detailed(
        certificate,generation=generation,universe=universe,target=target,
        truth_table=truth_table,anchor_ref=anchor_ref,scope_ref=scope_ref,
        evidence_refs=evidence_refs,precision=precision,
        max_search_combinations=max_search_combinations,
    ).status is PSCheckStatus.PASS
