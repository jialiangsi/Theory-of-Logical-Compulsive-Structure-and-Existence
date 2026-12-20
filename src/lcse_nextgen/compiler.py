"""SIR-to-backend/RuleProtocol compiler pass with explicit semantic preservation checks."""
from __future__ import annotations
from dataclasses import asdict,dataclass
from typing import Any,Mapping
from .eag_ps import digest
from .sir import ConstraintKind, RuleProtocolRequest, SIRModule, compile_rule_protocol_request, sir_hash, validate_protocol_sir_alignment, validate_sir
from .model import SideEffectClass
from .kernel import validate_think_graph
@dataclass(frozen=True)
class BackendCapabilityProfile:
 backend_id:str;backend_family:str;version:str;scope_id:str;capability_refs:tuple[str,...]
 supported_operation_ids:tuple[str,...];supported_structure_types:tuple[str,...];resource_budget_refs:tuple[str,...]
 side_effect_classes:tuple[SideEffectClass,...];readback_supported:bool;deterministic:bool
@dataclass(frozen=True)
class BackendMatch:
 matched:bool;selected_backend_ids:tuple[str,...];issues:tuple[str,...]
@dataclass(frozen=True)
class SemanticPreservationCertificate:
 certificate_version:str;sir_hash:str;protocol_hash:str;preserved_fields:tuple[str,...]
 backend_ids:tuple[str,...];checker_version:str;certificate_hash:str
@dataclass(frozen=True)
class CompilationArtifact:
 sir_hash:str;protocol:RuleProtocolRequest;protocol_hash:str;backend_match:BackendMatch
 preservation_certificate:SemanticPreservationCertificate

def match_backends(sir:SIRModule,profiles:tuple[BackendCapabilityProfile,...])->BackendMatch:
 issues=[];selected=[]
 for req in sir.backend_requirements:
  candidates=[]
  for p in profiles:
   if p.backend_family!=req.backend_family or p.scope_id!=sir.scope_id:continue
   if not set(req.capability_refs).issubset(p.capability_refs):continue
   if not set(req.supported_operation_refs).issubset(p.supported_operation_ids):continue
   if not set(req.required_structure_types).issubset(p.supported_structure_types):continue
   if req.resource_budget_ref not in p.resource_budget_refs:continue
   if req.requires_readback and not p.readback_supported:continue
   if not p.deterministic:continue
   effects={n.operation.footprint.side_effect_class for n in sir.think_graph.nodes if n.operation.operation_id in req.supported_operation_refs}
   if not effects.issubset(set(p.side_effect_classes)):continue
   candidates.append(p)
  if not candidates:issues.append("BACKEND_CAPABILITY_UNSATISFIED:"+req.backend_family)
  else:selected.append(sorted(candidates,key=lambda p:(p.backend_id,p.version))[0].backend_id)
 return BackendMatch(not issues,tuple(sorted(set(selected))),tuple(sorted(set(issues))))

def _preserved_fields(sir:SIRModule,protocol:RuleProtocolRequest)->tuple[str,...]:
 target_types=tuple(sorted({s.ref.structure_type for s in sir.structures if s.ref.structure_id==sir.target_structure_ref and s.ref.version==sir.target_structure_version}))
 checks={
  "sir_hash":protocol.sir_hash==sir_hash(sir),"scope":protocol.semantic_scope==sir.scope_id,
  "target_structure":protocol.target_structure_ref==sir.target_structure_ref,
  "target_version":protocol.structure_version==sir.target_structure_version,
  "identity_contract":protocol.identity_contract_ref==sir.identity_contract_ref,
  "evidence_snapshot":protocol.evidence_snapshot_ref==sir.evidence_snapshot_ref,
  "p_id":set(protocol.core_constraints)=={c.constraint_id for c in sir.constraints if c.kind.value=="P_ID"},
  "p_task":set(protocol.task_constraints)=={c.constraint_id for c in sir.constraints if c.kind.value=="P_TASK"},
  "p_exec":set(protocol.execution_scope)=={c.constraint_id for c in sir.constraints if c.kind.value=="P_EXEC"},
  "preconditions":set(protocol.preconditions)=={x for n in sir.think_graph.nodes for x in n.operation.precondition_ids},
  "postconditions":set(protocol.postconditions)=={x for n in sir.think_graph.nodes for x in n.operation.postcondition_ids},
  "formal_constraints":set(protocol.formal_constraints)=={c.constraint_id for c in sir.constraints},
  "required_schema":protocol.required_schema==target_types,
  "identity_policy":set(protocol.identity_policies)=={n.identity_policy.value for n in sir.think_graph.nodes},
  "process_steps":protocol.process_steps==validate_think_graph(sir.think_graph)}
 return tuple(sorted(k for k,v in checks.items() if v))

def compile_sir_to_protocol(sir:SIRModule,context:Mapping[str,Any],profiles:tuple[BackendCapabilityProfile,...])->CompilationArtifact:
 v=validate_sir(sir)
 if not v.valid:raise ValueError("SIR_INVALID:"+",".join(v.issues))
 backend=match_backends(sir,profiles)
 if not backend.matched:raise ValueError("BACKEND_MATCH_FAILED:"+",".join(backend.issues))
 protocol=compile_rule_protocol_request(sir,context)
 alignment=validate_protocol_sir_alignment(sir,protocol)
 if alignment:raise ValueError("PROTOCOL_SIR_MISMATCH:"+",".join(alignment))
 preserved=_preserved_fields(sir,protocol)
 required={"sir_hash","scope","target_structure","target_version","identity_contract","evidence_snapshot","p_id","p_task","p_exec",
  "preconditions","postconditions","formal_constraints","required_schema","identity_policy","process_steps"}
 if set(preserved)!=required:raise ValueError("SEMANTIC_PRESERVATION_CHECK_FAILED")
 ph=digest(asdict(protocol))
 body={"certificate_version":"LCSE-SEMANTIC-PRESERVATION/0.1.0","sir_hash":v.sir_hash,"protocol_hash":ph,
  "preserved_fields":preserved,"backend_ids":backend.selected_backend_ids,"checker_version":"LCSE-SIR-PROTOCOL-CHECKER/0.1.0"}
 cert=SemanticPreservationCertificate(**body,certificate_hash=digest(body))
 return CompilationArtifact(v.sir_hash,protocol,ph,backend,cert)

def verify_compilation_artifact(sir:SIRModule,artifact:CompilationArtifact,profiles:tuple[BackendCapabilityProfile,...])->bool:
 if not validate_sir(sir).valid or artifact.sir_hash!=sir_hash(sir):return False
 if artifact.protocol_hash!=digest(asdict(artifact.protocol)) or validate_protocol_sir_alignment(sir,artifact.protocol):return False
 backend=match_backends(sir,profiles)
 if not backend.matched or backend.selected_backend_ids!=artifact.backend_match.selected_backend_ids:return False
 cert=artifact.preservation_certificate
 body={"certificate_version":cert.certificate_version,"sir_hash":cert.sir_hash,"protocol_hash":cert.protocol_hash,
  "preserved_fields":cert.preserved_fields,"backend_ids":cert.backend_ids,"checker_version":cert.checker_version}
 return cert.certificate_hash==digest(body) and set(cert.preserved_fields)==set(_preserved_fields(sir,artifact.protocol)) and cert.sir_hash==artifact.sir_hash and cert.protocol_hash==artifact.protocol_hash


@dataclass(frozen=True)
class DSLConstraintDeclaration:
    constraint_id: str
    kind: ConstraintKind
    owner_ref: str
    rule_ref: str
    scope_id: str
    semantic_version: str
    formal_expression_ref: str
    program: Mapping[str, Any]
    schema: Mapping[str, Any]
    evidence_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class CompilerPassReceipt:
    pass_id: str
    input_digest: str
    output_digest: str
    status: str
    issues: tuple[str, ...] = ()


@dataclass(frozen=True)
class SIRCompilationPipelineArtifact:
    sir: SIRModule
    compilation: CompilationArtifact
    passes: tuple[CompilerPassReceipt, ...]
    pipeline_digest: str


def compile_dsl_to_protocol(
    sir: SIRModule,
    declarations: tuple[DSLConstraintDeclaration, ...],
    context: Mapping[str, Any],
    profiles: tuple[BackendCapabilityProfile, ...],
) -> SIRCompilationPipelineArtifact:
    """Run DSL lowering → SIR validation → backend/protocol lowering → independent verification.

    This compiler does not execute operations or issue capabilities.
    """
    from dataclasses import replace
    import json
    from .dsl import SEMANTIC_VERSION, canonical_hash
    from .sir import lower_dsl_constraint

    if not isinstance(sir, SIRModule) or not isinstance(context, Mapping) or not isinstance(profiles, tuple):
        raise TypeError("COMPILER_INPUT_TYPES_INVALID")
    if not isinstance(declarations, tuple) or not declarations:
        raise ValueError("COMPILER_DSL_DECLARATIONS_REQUIRED")
    if any(not isinstance(x, DSLConstraintDeclaration) for x in declarations):
        raise TypeError("COMPILER_DSL_DECLARATION_TYPE_INVALID")
    ids = [x.constraint_id for x in declarations]
    if any(not isinstance(x, str) or not x.strip() for x in ids) or len(ids) != len(set(ids)):
        raise ValueError("COMPILER_DSL_CONSTRAINT_IDS_INVALID")
    input_digest = digest({"sir_hash": sir_hash(sir), "declarations": [
        {"constraint_id": x.constraint_id, "kind": str(x.kind), "owner_ref": x.owner_ref,
         "rule_ref": x.rule_ref, "scope_id": x.scope_id, "semantic_version": x.semantic_version,
         "formal_expression_ref": x.formal_expression_ref, "program": x.program,
         "schema": x.schema, "evidence_refs": x.evidence_refs} for x in declarations]})
    lowered = []
    snapshots = {x.schema_ref: x for x in sir.schema_snapshots}
    for item in declarations:
        if (not isinstance(item.program, Mapping) or not isinstance(item.schema, Mapping)
            or not isinstance(item.evidence_refs, tuple)):
            raise TypeError("COMPILER_DSL_PROGRAM_SCHEMA_OR_EVIDENCE_TYPE_INVALID")
        if item.scope_id != sir.scope_id or item.semantic_version != sir.semantic_version:
            raise ValueError("COMPILER_DSL_SCOPE_OR_SEMANTIC_VERSION_MISMATCH")
        if not isinstance(item.kind, ConstraintKind):
            raise ValueError("COMPILER_DSL_CONSTRAINT_KIND_INVALID")
        schema_ref = item.program.get("schema_ref") if isinstance(item.program, Mapping) else None
        snapshot = snapshots.get(schema_ref)
        if snapshot is None:
            raise ValueError("COMPILER_DSL_SCHEMA_SNAPSHOT_MISSING")
        canonical_schema = json.dumps(item.schema, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False)
        if (canonical_schema != snapshot.schema_json or canonical_hash(item.schema) != snapshot.schema_hash
            or snapshot.semantic_version != SEMANTIC_VERSION):
            raise ValueError("COMPILER_DSL_SCHEMA_SNAPSHOT_MISMATCH")
        lowered.append(lower_dsl_constraint(
            constraint_id=item.constraint_id, kind=item.kind, owner_ref=item.owner_ref,
            rule_ref=item.rule_ref, scope_id=item.scope_id, semantic_version=item.semantic_version,
            formal_expression_ref=item.formal_expression_ref, program=item.program,
            schema=item.schema, evidence_refs=item.evidence_refs))
    lowered = tuple(sorted(lowered, key=lambda x: x.constraint_id))
    lower_digest = digest([asdict(x) for x in lowered])
    pass1 = CompilerPassReceipt("DSL_PARSE_NORMALIZE_TYPECHECK_LOWER", input_digest,
        lower_digest, "PASS")
    constraint_map = {x.constraint_id: x for x in sir.constraints}
    constraint_map.update({x.constraint_id: x for x in lowered})
    compiled_sir = replace(sir, constraints=tuple(constraint_map[k] for k in sorted(constraint_map)))
    validation = validate_sir(compiled_sir)
    if not validation.valid:
        raise ValueError("COMPILER_SIR_VALIDATION_FAILED:" + "|".join(validation.issues))
    pass2 = CompilerPassReceipt("SIR_TYPE_SCOPE_META_LOGIC_AND_INDEPENDENT_CHECK",
        lower_digest, validation.sir_hash, "PASS")
    artifact = compile_sir_to_protocol(compiled_sir, context, profiles)
    pass3 = CompilerPassReceipt("SIR_TO_PROTOCOL_BACKEND_AND_SEMANTIC_PRESERVATION",
        validation.sir_hash, artifact.protocol_hash, "PASS")
    if not verify_compilation_artifact(compiled_sir, artifact, profiles):
        raise ValueError("COMPILER_INDEPENDENT_ARTIFACT_VERIFICATION_FAILED")
    pass4 = CompilerPassReceipt("INDEPENDENT_COMPILATION_ARTIFACT_RECHECK",
        artifact.protocol_hash, artifact.preservation_certificate.certificate_hash, "PASS")
    passes = (pass1, pass2, pass3, pass4)
    pipeline_digest = digest({"sir_hash": validation.sir_hash,
        "protocol_hash": artifact.protocol_hash, "passes": [asdict(x) for x in passes]})
    return SIRCompilationPipelineArtifact(compiled_sir, artifact, passes, pipeline_digest)
