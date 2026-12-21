"""Compiler pass from LCSE-DSL/0.1 to a typed SIR/0.2 constraint fragment."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .dsl import (
    DSL_VERSION, SEMANTIC_VERSION, canonical_hash, normalize, parse_program, typecheck,
)
from .model import CheckStatus
from .sir import ConstraintKind, SIRConstraint, SIRProofObligation
from .sir_v2 import SIRAtomAST, SIRSourceMapEntry


@dataclass(frozen=True)
class DSLConstraintBinding:
    constraint_id: str
    kind: ConstraintKind
    owner_ref: str
    rule_ref: str
    scope_id: str
    semantic_version: str
    evidence_refs: tuple[str, ...]
    formal_expression_ref: str
    schema_ref: str
    source_ref: str
    start_page: int
    end_page: int
    source_content_hash: str


@dataclass(frozen=True)
class DSLToSIRFragment:
    constraint: SIRConstraint
    atom_ast: SIRAtomAST
    source_map: SIRSourceMapEntry
    proof_obligations: tuple[SIRProofObligation, ...]
    normalized_program_hash: str
    schema_hash: str


def validate_dsl_to_sir_fragment(fragment: DSLToSIRFragment) -> tuple[str, ...]:
    issues=[]
    if not isinstance(fragment,DSLToSIRFragment):
        return ("DSL_SIR_FRAGMENT_TYPE_INVALID",)
    constraint,atom,source=fragment.constraint,fragment.atom_ast,fragment.source_map
    if not isinstance(constraint,SIRConstraint) or not isinstance(atom,SIRAtomAST) or not isinstance(source,SIRSourceMapEntry):
        return ("DSL_SIR_FRAGMENT_COMPONENT_TYPE_INVALID",)
    if atom.constraint_id!=constraint.constraint_id or source.target_ref!=constraint.constraint_id:
        issues.append("DSL_SIR_FRAGMENT_REFERENCE_BINDING_MISMATCH")
    if (not isinstance(constraint.constraint_id,str) or not constraint.constraint_id.strip()
        or not isinstance(constraint.kind,ConstraintKind) or not constraint.scope_id
        or not constraint.owner_ref or not constraint.rule_ref or not constraint.formal_expression_ref):
        issues.append("DSL_SIR_FRAGMENT_CONSTRAINT_HEADER_INVALID")
    if (not isinstance(source.source_ref,str) or not source.source_ref.strip()
        or type(source.start_page) is not int or type(source.end_page) is not int
        or source.start_page<1 or source.end_page<source.start_page
        or not isinstance(source.content_hash,str) or len(source.content_hash)!=64
        or any(x not in "0123456789abcdef" for x in source.content_hash)):
        issues.append("DSL_SIR_FRAGMENT_SOURCE_MAP_INVALID")
    try:
        ast_hash=canonical_hash(atom.ast)
    except Exception:
        ast_hash=""
    if not ast_hash or ast_hash!=atom.ast_hash or ast_hash!=constraint.formal_expression_hash:
        issues.append("DSL_SIR_FRAGMENT_AST_HASH_MISMATCH")
    if (constraint.formal_expression_ast!=atom.ast or constraint.schema_ref!=atom.schema_ref
        or constraint.schema_hash!=atom.schema_hash or constraint.formal_semantic_version!=atom.semantic_version
        or not isinstance(atom.semantic_version,str) or not atom.semantic_version
        or not isinstance(atom.schema_ref,str) or not atom.schema_ref):
        issues.append("DSL_SIR_FRAGMENT_SEMANTIC_BINDING_MISMATCH")
    if (fragment.schema_hash!=atom.schema_hash or len(fragment.normalized_program_hash)!=64
        or fragment.normalized_program_hash!=atom.ast_hash):
        issues.append("DSL_SIR_FRAGMENT_PROGRAM_HASH_INVALID")
    if not isinstance(fragment.proof_obligations,tuple) or not fragment.proof_obligations:
        issues.append("DSL_SIR_FRAGMENT_PROOF_OBLIGATIONS_REQUIRED")
    for item in fragment.proof_obligations:
        if not isinstance(item,SIRProofObligation) or item.scope_id!=constraint.scope_id:
            issues.append("DSL_SIR_FRAGMENT_PROOF_OBLIGATION_INVALID")
        elif item.status is not CheckStatus.PASS:
            issues.append("DSL_SIR_FRAGMENT_PROOF_OBLIGATION_NOT_PASSED")
    return tuple(sorted(set(issues)))


def compile_dsl_constraint(program: Any, schema: Mapping[str, Any],
                           binding: DSLConstraintBinding) -> DSLToSIRFragment:
    """Compile one DSL expression into one typed constraint fragment; no semantic guessing."""
    if not isinstance(binding,DSLConstraintBinding):
        raise TypeError("DSL_SIR_BINDING_REQUIRED")
    if not isinstance(schema,Mapping):
        raise TypeError("DSL_SCHEMA_MAPPING_REQUIRED")
    required=(binding.constraint_id,binding.owner_ref,binding.rule_ref,binding.scope_id,
        binding.semantic_version,binding.formal_expression_ref,binding.schema_ref,binding.source_ref)
    if any(not isinstance(x,str) or not x.strip() for x in required):
        raise ValueError("DSL_SIR_BINDING_REQUIRED_FIELD_MISSING")
    if not isinstance(binding.kind,ConstraintKind):
        raise ValueError("DSL_SIR_CONSTRAINT_KIND_INVALID")
    if binding.semantic_version!=SEMANTIC_VERSION:
        raise ValueError("DSL_SIR_SEMANTIC_VERSION_UNSUPPORTED")
    if binding.schema_ref!=schema.get("schema_ref"):
        raise ValueError("DSL_SIR_SCHEMA_REFERENCE_MISMATCH")
    if not isinstance(binding.evidence_refs,tuple) or any(not isinstance(x,str) or not x.strip() for x in binding.evidence_refs):
        raise ValueError("DSL_SIR_EVIDENCE_REFS_INVALID")
    if type(binding.start_page) is not int or type(binding.end_page) is not int or binding.start_page<1 or binding.end_page<binding.start_page:
        raise ValueError("DSL_SIR_SOURCE_PAGE_RANGE_INVALID")
    if not isinstance(binding.source_content_hash,str) or len(binding.source_content_hash)!=64 or any(
        x not in "0123456789abcdef" for x in binding.source_content_hash):
        raise ValueError("DSL_SIR_SOURCE_CONTENT_HASH_INVALID")

    parsed=parse_program(program)
    if parsed["schema_ref"]!=binding.schema_ref:
        raise ValueError("DSL_SIR_PROGRAM_SCHEMA_REFERENCE_MISMATCH")
    normalized=normalize(parsed,schema)
    checked=typecheck(normalized,schema)
    if checked.get("status")!="TYPE_OK":
        raise ValueError("DSL_SIR_TYPECHECK_FAILED")
    expr=normalized["expr"]
    expr_hash=canonical_hash(expr)
    schema_hash=canonical_hash(schema)
    constraint=SIRConstraint(
        binding.constraint_id,binding.kind,binding.owner_ref,binding.rule_ref,
        binding.scope_id,binding.semantic_version,binding.evidence_refs,
        binding.formal_expression_ref,expr,expr_hash,binding.schema_ref,schema_hash,
        SEMANTIC_VERSION,
    )
    atom=SIRAtomAST("atom:"+binding.constraint_id,binding.constraint_id,expr,expr_hash,
        binding.schema_ref,schema_hash,SEMANTIC_VERSION)
    source=SIRSourceMapEntry("source-map:"+binding.constraint_id,binding.constraint_id,
        binding.source_ref,binding.start_page,binding.end_page,binding.source_content_hash)
    obligations=(
        SIRProofObligation("proof:parse:"+binding.constraint_id,"DSL_PARSE",
            binding.formal_expression_ref,"lcse.dsl.parse/0.1",binding.scope_id,CheckStatus.PASS),
        SIRProofObligation("proof:typecheck:"+binding.constraint_id,"DSL_TYPECHECK",
            binding.formal_expression_ref,"lcse.dsl.typecheck/0.1",binding.scope_id,CheckStatus.PASS),
        SIRProofObligation("proof:hash:"+binding.constraint_id,"DSL_AST_HASH_BINDING",
            binding.formal_expression_ref,"lcse.dsl.canonical-hash/0.1",binding.scope_id,CheckStatus.PASS),
    )
    fragment=DSLToSIRFragment(constraint,atom,source,obligations,
        normalized["ast_hash"],schema_hash)
    issues=validate_dsl_to_sir_fragment(fragment)
    if issues:
        raise ValueError("DSL_SIR_FRAGMENT_INVALID:"+",".join(issues))
    return fragment
