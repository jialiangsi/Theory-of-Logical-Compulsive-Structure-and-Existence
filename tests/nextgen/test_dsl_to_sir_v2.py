from dataclasses import replace

import pytest

from lcse_nextgen.dsl import DSL_VERSION,SEMANTIC_VERSION
from lcse_nextgen.dsl_to_sir_v2 import (
    DSLConstraintBinding,compile_dsl_constraint,validate_dsl_to_sir_fragment,
)
from lcse_nextgen.sir import ConstraintKind

SCHEMA={"schema_ref":"compiler-schema/1","fields":{"name":"String","cpu":"Int"},
    "types":[],"relations":{},"sets":{}}
PROGRAM={"dsl_version":DSL_VERSION,"semantic_version":SEMANTIC_VERSION,
    "schema_ref":"compiler-schema/1","expr":{"op":"AND","args":[
        {"op":"EQ","args":[{"field":"name"},{"const":"api","type":"String"}]},
        {"op":"GE","args":[{"field":"cpu"},{"const":2,"type":"Int"}]}]}}

def binding(**changes):
    values=dict(constraint_id="constraint:task",kind=ConstraintKind.P_TASK,
        owner_ref="owner:task",rule_ref="rule:task",scope_id="tenant-a",
        semantic_version=SEMANTIC_VERSION,evidence_refs=("evidence:1",),
        formal_expression_ref="expression:task",schema_ref="compiler-schema/1",
        source_ref="source:spec",start_page=10,end_page=12,source_content_hash="a"*64)
    values.update(changes)
    return DSLConstraintBinding(**values)

def test_dsl_compiles_to_typed_sir_v2_constraint_fragment_with_provenance():
    fragment=compile_dsl_constraint(PROGRAM,SCHEMA,binding())
    assert fragment.constraint.kind is ConstraintKind.P_TASK
    assert fragment.constraint.formal_expression_ast==fragment.atom_ast.ast
    assert fragment.constraint.formal_expression_hash==fragment.atom_ast.ast_hash
    assert fragment.source_map.source_ref=="source:spec"
    assert fragment.source_map.start_page==10 and fragment.source_map.end_page==12
    assert len(fragment.proof_obligations)==3
    assert validate_dsl_to_sir_fragment(fragment)==()

def test_dsl_compiler_rejects_schema_semantic_and_source_binding_mismatch():
    with pytest.raises(ValueError,match="SCHEMA_REFERENCE_MISMATCH"):
        compile_dsl_constraint(PROGRAM,SCHEMA,binding(schema_ref="other-schema"))
    with pytest.raises(ValueError,match="SEMANTIC_VERSION_UNSUPPORTED"):
        compile_dsl_constraint(PROGRAM,SCHEMA,binding(semantic_version="future/9"))
    with pytest.raises(ValueError,match="SOURCE_CONTENT_HASH_INVALID"):
        compile_dsl_constraint(PROGRAM,SCHEMA,binding(source_content_hash="not-a-hash"))

def test_dsl_compiler_rejects_type_errors_and_unsupported_programs():
    bad={"dsl_version":DSL_VERSION,"semantic_version":SEMANTIC_VERSION,
        "schema_ref":"compiler-schema/1","expr":{"op":"EQ","args":[
            {"field":"cpu"},{"const":"two","type":"String"}]}}
    with pytest.raises(Exception):
        compile_dsl_constraint(bad,SCHEMA,binding())
    unknown=dict(PROGRAM);unknown["untrusted_field"]="x"
    with pytest.raises(Exception):
        compile_dsl_constraint(unknown,SCHEMA,binding())

def test_compiled_fragment_detects_ast_source_and_proof_mutation():
    fragment=compile_dsl_constraint(PROGRAM,SCHEMA,binding())
    tampered=replace(fragment,atom_ast=replace(fragment.atom_ast,ast_hash="0"*64))
    assert "DSL_SIR_FRAGMENT_AST_HASH_MISMATCH" in validate_dsl_to_sir_fragment(tampered)
    bad_source=replace(fragment,source_map=replace(fragment.source_map,content_hash="bad"))
    assert "DSL_SIR_FRAGMENT_SOURCE_MAP_INVALID" in validate_dsl_to_sir_fragment(bad_source)
    bad_proof=replace(fragment,proof_obligations=(replace(fragment.proof_obligations[0],status=__import__(
        "lcse_nextgen.model",fromlist=["CheckStatus"]).CheckStatus.UNKNOWN),))
    assert "DSL_SIR_FRAGMENT_PROOF_OBLIGATION_NOT_PASSED" in validate_dsl_to_sir_fragment(bad_proof)
