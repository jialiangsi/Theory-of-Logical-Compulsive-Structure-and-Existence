"""Compiler pass from LCSE-DSL/0.1 to a typed SIR/0.2 constraint fragment."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Mapping

from .dsl import (
    DSL_VERSION, SEMANTIC_VERSION, canonical_hash, normalize, parse_program, typecheck,
)
from datetime import datetime
from .evidence import EvidenceGraph
from .eag_ps import digest
from .model import CheckStatus, Event, RelationAssertion, SideEffectClass, StructureSnapshot, ThinkGraph
from .sir import (ConstraintKind, SIRBackendRequirement, SIRConstraint, SIRProofObligation, SIRReadbackContract)
from .operation_postconditions import (
    build_postcondition_witness, build_readback_contract,
    validate_nmind_postconditions, independently_validate_nmind_postconditions,
)
from .sir_v2 import (AbstractionLayer, ComputationPrecision, SIRAnchor, SIRAtomAST,
    SIRModuleV2, SIRSourceMapEntry, SIRValidationV2, StructuralPrecision,
    SIR_V2_VERSION, sir_v2_hash, validate_sir_v2)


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
    if (not isinstance(atom.atom_id,str) or not atom.atom_id.strip()
        or not isinstance(source.map_id,str) or not source.map_id.strip()):
        issues.append("DSL_SIR_FRAGMENT_IDENTIFIER_INVALID")
    if constraint.semantic_version!=SEMANTIC_VERSION or constraint.formal_semantic_version!=SEMANTIC_VERSION:
        issues.append("DSL_SIR_FRAGMENT_SEMANTIC_VERSION_INVALID")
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
    if (not isinstance(fragment.schema_hash,str) or fragment.schema_hash!=atom.schema_hash
        or not isinstance(fragment.normalized_program_hash,str) or len(fragment.normalized_program_hash)!=64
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


@dataclass(frozen=True)
class SIRV2AssemblyContext:
    sir_id: str
    semantic_version: str
    scope_id: str
    abstraction_layer: AbstractionLayer
    precision: StructuralPrecision
    computation_precision: ComputationPrecision
    anchor: SIRAnchor
    evidence_graph_ref: str
    target_structure_ref: str
    target_structure_version: int
    identity_contract_ref: str
    structures: tuple[StructureSnapshot, ...]
    relations: tuple[RelationAssertion, ...]
    think_graph: ThinkGraph
    events: tuple[Event, ...]
    evidence_snapshot_ref: str
    schema_registry: Mapping[str, Mapping[str, Any]]
    evidence_graph: EvidenceGraph
    evidence_snapshot_digest: str
    now: datetime
    backend_requirements: tuple[SIRBackendRequirement, ...]
    readback_contracts: tuple[SIRReadbackContract, ...]
    additional_proof_obligations: tuple[SIRProofObligation, ...] = ()
    operation_registry: Any = None
    plan_context_resolver: Any = None


@dataclass(frozen=True)
class SIRV2CompilationArtifact:
    sir: SIRModuleV2
    validation: SIRValidationV2
    sir_hash: str


def _postcondition_field_and_value(
    constraint: SIRConstraint,
) -> tuple[tuple[str, ...], Any, str]:
    expression = constraint.formal_expression_ast
    if not isinstance(expression, Mapping) or expression.get("op") not in {
        "EQ", "NE", "LT", "LE", "GT", "GE",
    }:
        raise ValueError("SIR_V2_POSTCONDITION_EXPRESSION_UNSUPPORTED")
    operator = expression["op"]
    args = expression.get("args")
    if not isinstance(args, list) or len(args) != 2:
        raise ValueError("SIR_V2_POSTCONDITION_EXPRESSION_UNSUPPORTED")
    field_terms = [item for item in args if isinstance(item, Mapping) and set(item) == {"field"}]
    const_terms = [item for item in args if isinstance(item, Mapping) and set(item) == {"const", "type"}]
    if len(field_terms) != 1 or len(const_terms) != 1:
        raise ValueError("SIR_V2_POSTCONDITION_EXPRESSION_UNSUPPORTED")
    field_name = field_terms[0]["field"]
    if not isinstance(field_name, str) or not field_name.strip():
        raise ValueError("SIR_V2_POSTCONDITION_FIELD_INVALID")
    if field_name == "identity_state":
        path = ("identity_state",)
    else:
        parts = tuple(part for part in field_name.split(".") if part)
        if not parts or any(part.startswith("_") for part in parts):
            raise ValueError("SIR_V2_POSTCONDITION_FIELD_INVALID")
        path = ("attributes",) + parts
    return path, const_terms[0]["const"], operator


def _bind_typed_postconditions(
    fragments: tuple[DSLToSIRFragment, ...],
    context: SIRV2AssemblyContext,
) -> tuple[ThinkGraph, tuple[SIRReadbackContract, ...], tuple[SIRProofObligation, ...]]:
    postcondition_fragments = {
        item.constraint.constraint_id: item
        for item in fragments
        if item.constraint.kind is ConstraintKind.POSTCONDITION
    }
    nodes = list(context.think_graph.nodes)
    readbacks = list(context.readback_contracts)
    generated_obligations: list[SIRProofObligation] = []
    used_readback_indices: set[int] = set()
    for node_index, node in enumerate(nodes):
        requires_readback = (
            node.operation.footprint.side_effect_class is not SideEffectClass.PURE
            or any(
                requirement.requires_readback
                and node.operation.operation_id in requirement.supported_operation_refs
                for requirement in context.backend_requirements
            )
        )
        if not requires_readback:
            continue
        if not node.target_contract.result_contract_ref:
            raise ValueError("SIR_V2_SIDE_EFFECT_RESULT_CONTRACT_REQUIRED")
        required = tuple(node.operation.postcondition_ids)
        if not required or len(required) != len(set(required)):
            raise ValueError("SIR_V2_SIDE_EFFECT_POSTCONDITION_IDS_REQUIRED")
        if len(node.candidate_outputs) != 1:
            raise ValueError("SIR_V2_TYPED_READBACK_SINGLE_OUTPUT_REQUIRED")
        output = node.candidate_outputs[0]
        readback_matches = [
            (index, item) for index, item in enumerate(readbacks)
            if item.target_structure_ref == output.ref.structure_id
            and item.expected_structure_version == output.ref.version
            and item.scope_id == node.operation.scope_id
        ]
        if len(readback_matches) != 1:
            raise ValueError("SIR_V2_TYPED_READBACK_TEMPLATE_MISSING_OR_AMBIGUOUS")
        readback_index, readback_template = readback_matches[0]
        if readback_index in used_readback_indices:
            raise ValueError("SIR_V2_TYPED_READBACK_TEMPLATE_REUSED")
        used_readback_indices.add(readback_index)
        if (
            readback_template.identity_contract_ref != output.ref.identity_contract_ref
            or tuple(sorted(readback_template.postcondition_refs)) != tuple(sorted(required))
            or not readback_template.observation_method_ref.strip()
        ):
            raise ValueError("SIR_V2_TYPED_READBACK_TEMPLATE_BINDING_INVALID")

        witnesses = []
        verifier_refs = set()
        for condition_ref in required:
            fragment = postcondition_fragments.get(condition_ref)
            if fragment is None:
                raise ValueError("SIR_V2_POSTCONDITION_FRAGMENT_REQUIRED:" + condition_ref)
            constraint = fragment.constraint
            if (
                constraint.scope_id != node.operation.scope_id
                or constraint.semantic_version != context.semantic_version
                or constraint.kind is not ConstraintKind.POSTCONDITION
            ):
                raise ValueError("SIR_V2_POSTCONDITION_FRAGMENT_SCOPE_OR_KIND_MISMATCH:" + condition_ref)
            attribute_path, expected_value, comparison_operator = _postcondition_field_and_value(constraint)
            rule_snapshot_ref = constraint.rule_ref
            rule_snapshot_digest = digest({
                "rule_ref": constraint.rule_ref,
                "formal_expression_hash": constraint.formal_expression_hash,
                "schema_ref": constraint.schema_ref,
                "schema_hash": constraint.schema_hash,
                "semantic_version": constraint.semantic_version,
            })
            checker_ref = "lcse.sir-v2.postcondition-independent-checker/1.0"
            verifier_refs.add(checker_ref)
            witnesses.append(build_postcondition_witness(
                condition_ref=condition_ref,
                output=output,
                attribute_path=attribute_path,
                expected_value=expected_value,
                evidence_refs=constraint.evidence_refs,
                rule_snapshot_ref=rule_snapshot_ref,
                rule_snapshot_digest=rule_snapshot_digest,
                checker_ref=checker_ref,
                checker_version="1.0.0",
                comparison_operator=comparison_operator,
            ))
        if len(verifier_refs) != 1:
            raise ValueError("SIR_V2_POSTCONDITION_VERIFIER_AMBIGUOUS")
        readback_contract = build_readback_contract(
            result_contract_ref=node.target_contract.result_contract_ref,
            scope_id=node.operation.scope_id,
            target_ref=node.target_contract.target_ref,
            output_structure_refs=(output.ref.structure_id,),
            postcondition_refs=required,
            provider_ref=readback_template.observation_method_ref,
            verifier_ref=next(iter(verifier_refs)),
        )
        node = replace(
            node,
            postcondition_witnesses=tuple(witnesses),
            readback_contract=readback_contract,
            postcondition_contract_required=True,
        )
        primary_issues = validate_nmind_postconditions(node)
        independent_issues = independently_validate_nmind_postconditions(node)
        if primary_issues or independent_issues:
            raise ValueError("SIR_V2_POSTCONDITION_WITNESS_REJECTED:" + ",".join(
                sorted(set(primary_issues + independent_issues))
            ))
        nodes[node_index] = node
        readbacks[readback_index] = SIRReadbackContract(
            readback_contract.contract_ref,
            output.ref.structure_id,
            output.ref.version,
            readback_contract.provider_ref,
            readback_contract.postcondition_refs,
            output.ref.identity_contract_ref,
            node.operation.scope_id,
        )
        generated_obligations.extend(
            SIRProofObligation(
                condition_ref, "POSTCONDITION", output.ref.structure_id,
                readback_contract.verifier_ref, node.operation.scope_id, CheckStatus.PASS,
            )
            for condition_ref in required
        )
    return replace(context.think_graph, nodes=tuple(nodes)), tuple(readbacks), tuple(generated_obligations)


def assemble_sir_v2(fragments: tuple[DSLToSIRFragment, ...],
                    context: SIRV2AssemblyContext) -> SIRV2CompilationArtifact:
    """Assemble verified DSL fragments into SIR/0.2 without fabricating evidence or execution rights."""
    if not isinstance(context,SIRV2AssemblyContext):
        raise TypeError("SIR_V2_ASSEMBLY_CONTEXT_REQUIRED")
    if (not isinstance(context.now,datetime) or context.now.tzinfo is None
        or not isinstance(context.evidence_graph,EvidenceGraph)
        or not isinstance(context.schema_registry,Mapping)
        or not isinstance(context.additional_proof_obligations,tuple)):
        raise ValueError("SIR_V2_ASSEMBLY_TRUST_CONTEXT_INVALID")
    expected_snapshot_digest = (
        context.evidence_graph.source_snapshot_digest
        or context.evidence_graph.snapshot_digest
    )
    if context.evidence_snapshot_digest != expected_snapshot_digest:
        raise ValueError("SIR_V2_ASSEMBLY_EVIDENCE_SNAPSHOT_MISMATCH")
    if context.evidence_graph_ref != (
        "evidence-graph-sha256:" + context.evidence_graph.snapshot_digest
    ):
        raise ValueError("SIR_V2_ASSEMBLY_EVIDENCE_GRAPH_REFERENCE_MISMATCH")
    if context.evidence_snapshot_ref != (
        "evidence-snapshot-sha256:" + context.evidence_snapshot_digest
    ):
        raise ValueError("SIR_V2_ASSEMBLY_EVIDENCE_SNAPSHOT_REFERENCE_MISMATCH")
    if not isinstance(fragments,tuple) or len(fragments)<2:
        raise ValueError("SIR_V2_REQUIRES_AT_LEAST_TWO_CONSTRAINT_FRAGMENTS")
    fragment_issues=[]
    for fragment in fragments:
        fragment_issues.extend(validate_dsl_to_sir_fragment(fragment))
    if fragment_issues:
        raise ValueError("SIR_V2_FRAGMENT_INVALID:"+",".join(sorted(set(fragment_issues))))
    constraints=tuple(sorted((x.constraint for x in fragments),key=lambda x:x.constraint_id))
    if len({x.constraint_id for x in constraints})!=len(constraints):
        raise ValueError("SIR_V2_DUPLICATE_CONSTRAINT_FRAGMENT")
    if any(x.scope_id!=context.scope_id or x.semantic_version!=context.semantic_version for x in constraints):
        raise ValueError("SIR_V2_FRAGMENT_SCOPE_OR_SEMANTIC_VERSION_MISMATCH")
    schema_refs={x.atom_ast.schema_ref for x in fragments}
    if any(ref not in context.schema_registry for ref in schema_refs):
        raise ValueError("SIR_V2_ASSEMBLY_SCHEMA_SNAPSHOT_MISSING")
    for fragment in fragments:
        schema=context.schema_registry[fragment.atom_ast.schema_ref]
        if canonical_hash(schema)!=fragment.schema_hash:
            raise ValueError("SIR_V2_ASSEMBLY_SCHEMA_SNAPSHOT_HASH_MISMATCH")
    identity_refs=tuple(x.constraint_id for x in constraints if x.kind is ConstraintKind.P_ID)
    task_refs=tuple(x.constraint_id for x in constraints if x.kind is ConstraintKind.P_TASK)
    environment_refs=tuple(x.constraint_id for x in constraints if x.kind is ConstraintKind.P_EXEC)
    if not identity_refs and not task_refs and not environment_refs:
        raise ValueError("SIR_V2_CONSTRAINT_CLASSIFICATION_REQUIRED")
    source_refs=tuple(sorted({x.source_map.source_ref for x in fragments}))
    source_map=tuple(sorted((x.source_map for x in fragments),key=lambda x:x.map_id))
    atom_asts=tuple(sorted((x.atom_ast for x in fragments),key=lambda x:x.atom_id))
    think_graph, readback_contracts, generated_postcondition_obligations = _bind_typed_postconditions(
        fragments, context,
    )
    proof_obligations=tuple(sorted(
        tuple(item for fragment in fragments for item in fragment.proof_obligations)
        + context.additional_proof_obligations
        + generated_postcondition_obligations,key=lambda x:x.obligation_id))
    postcondition_constraint_refs=tuple(
        x.constraint_id for x in constraints if x.kind is ConstraintKind.POSTCONDITION
    )
    execution_plan_digest=""
    plan_context_digest_value=""
    operation_snapshot_digest=""
    if context.operation_registry is not None and context.plan_context_resolver is not None:
        from .thinkgraph import PlanStatus, ThinkGraphPlanner
        plan_result=ThinkGraphPlanner(operation_registry=context.operation_registry,
            context_resolver=context.plan_context_resolver).plan(think_graph,now=context.now)
        if plan_result.status is PlanStatus.REJECTED:
            raise ValueError("SIR_V2_EXECUTION_PLAN_REJECTED:"+",".join(plan_result.issues))
        if plan_result.status is PlanStatus.ACCEPTED and plan_result.plan is not None:
            execution_plan_digest=plan_result.plan.plan_digest
            plan_context_digest_value=plan_result.plan.plan_context_digest
            operation_snapshot_digest=digest([list(x) for x in plan_result.plan.operation_snapshot_digests])
    sir=SIRModuleV2(
        context.sir_id,SIR_V2_VERSION,context.semantic_version,context.scope_id,
        context.abstraction_layer,context.precision,context.computation_precision,
        context.anchor,identity_refs,task_refs,environment_refs,atom_asts,source_map,
        context.evidence_graph_ref,context.target_structure_ref,context.target_structure_version,
        context.identity_contract_ref,context.structures,context.relations,constraints,
        think_graph,context.events,context.evidence_snapshot_ref,
        context.evidence_snapshot_digest,execution_plan_digest,plan_context_digest_value,
        operation_snapshot_digest,proof_obligations,
        context.backend_requirements,readback_contracts,source_refs,
        postcondition_constraint_refs=postcondition_constraint_refs,
    )
    validation_context={
        "schema_registry":context.schema_registry,
        "evidence_graph":context.evidence_graph,
        "evidence_graph_ref":context.evidence_graph_ref,
        "evidence_snapshot_ref":context.evidence_snapshot_ref,
        "evidence_snapshot_digest":context.evidence_snapshot_digest,
        "operation_registry":context.operation_registry,
        "plan_context_resolver":context.plan_context_resolver,
        "now":context.now,
    }
    validation=validate_sir_v2(sir,context=validation_context)
    if not validation.valid:
        raise ValueError("SIR_V2_ASSEMBLY_INVALID:"+",".join(validation.issues))
    return SIRV2CompilationArtifact(sir,validation,sir_v2_hash(sir))
