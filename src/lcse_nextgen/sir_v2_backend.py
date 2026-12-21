"""SIR/0.2 backend selection with explicit semantic-preservation certificate."""
from __future__ import annotations

from dataclasses import asdict,dataclass
from typing import Any,Mapping

from .backend_registry import BackendProfileResolver,BackendResolutionStatus
from .compiler import BackendCapabilityProfile,BackendMatch,match_backends
from .eag_ps import digest
from .model import SideEffectClass
from .sir_v2 import SIRModuleV2,SIRValidationV2,sir_v2_hash,validate_sir_v2


@dataclass(frozen=True)
class SemanticPreservationCertificateV2:
    certificate_version:str
    sir_hash:str
    evidence_snapshot_digest:str
    execution_plan_digest:str
    plan_context_digest:str
    operation_snapshot_digest:str
    backend_registry_digest:str
    backend_ids:tuple[str,...]
    preserved_fields:tuple[str,...]
    checker_version:str
    certificate_hash:str


@dataclass(frozen=True)
class SIRV2BackendArtifact:
    sir_hash:str
    execution_plan_digest:str
    backend_match:BackendMatch
    validation:SIRValidationV2
    backend_registry_digest:str
    preservation_certificate:SemanticPreservationCertificateV2


def _preserved_fields(sir:SIRModuleV2,validation:SIRValidationV2,
                      backend:BackendMatch)->tuple[str,...]:
    constraint_ids={x.constraint_id for x in sir.constraints}
    classified=(set(sir.identity_constraint_refs)|set(sir.task_constraint_refs)|
        set(sir.environment_constraint_refs))
    atom_constraints={x.constraint_id for x in sir.atom_asts}
    source_targets={x.target_ref for x in sir.source_map}
    source_refs={x.source_ref for x in sir.source_map}
    required_operations={x.operation.operation_id for x in sir.think_graph.nodes}
    declared_operations={op for req in sir.backend_requirements for op in req.supported_operation_refs}
    target_structures=[x for x in sir.structures if x.ref.structure_id==sir.target_structure_ref
        and x.ref.version==sir.target_structure_version]
    checks={
        "sir_hash":validation.sir_hash==sir_v2_hash(sir),
        "evidence_snapshot_digest":len(sir.evidence_snapshot_digest)==64,
        "execution_plan_digest":len(sir.execution_plan_digest)==64 and validation.execution_plan_digest==sir.execution_plan_digest,
        "plan_context_digest":len(sir.plan_context_digest)==64,
        "operation_snapshot_digest":len(sir.operation_snapshot_digest)==64,
        "scope":all(n.operation.scope_id==sir.scope_id for n in sir.think_graph.nodes),
        "target_structure":len(target_structures)==1 and sir.anchor.reference_ref==sir.target_structure_ref
            and sir.anchor.version==sir.target_structure_version,
        "identity_contract":all(x.ref.identity_contract_ref==sir.identity_contract_ref for x in target_structures),
        "constraint_classification":classified==constraint_ids,
        "atom_ast_binding":atom_constraints==constraint_ids and len(sir.atom_asts)==len(sir.constraints),
        "source_map_binding":source_targets==constraint_ids and source_refs==set(sir.source_refs),
        "graph_operations_covered":required_operations.issubset(declared_operations),
        "backend_capability_match":backend.matched and bool(backend.selected_backend_ids),
        "readback_contracts":bool(sir.readback_contracts),
    }
    return tuple(sorted(key for key,value in checks.items() if value))


def _validate_backend_profile(profile:BackendCapabilityProfile)->bool:
    if any(not isinstance(x,str) or not x.strip() for x in (
        profile.backend_id,profile.backend_family,profile.version,profile.scope_id)):
        return False
    for values in (profile.capability_refs,profile.supported_operation_ids,
        profile.supported_structure_types,profile.resource_budget_refs):
        if not isinstance(values,tuple) or any(not isinstance(x,str) or not x.strip() for x in values):
            return False
        if len(set(values))!=len(values):
            return False
    if not isinstance(profile.side_effect_classes,tuple) or any(
        not isinstance(x,SideEffectClass) for x in profile.side_effect_classes):
        return False
    if len(set(profile.side_effect_classes))!=len(profile.side_effect_classes):
        return False
    return type(profile.readback_supported) is bool and type(profile.deterministic) is bool


def compile_sir_v2_to_backend(sir:SIRModuleV2,context:Mapping[str,Any],
                              backend_registry:BackendProfileResolver)->SIRV2BackendArtifact:
    if not isinstance(sir,SIRModuleV2) or not isinstance(context,Mapping):
        raise TypeError("SIR_V2_BACKEND_COMPILATION_INPUT_INVALID")
    if not callable(getattr(backend_registry,"resolve",None)):
        raise TypeError("SIR_V2_SIGNED_BACKEND_REGISTRY_REQUIRED")
    now=context.get("now")
    backend_resolution=backend_registry.resolve(sir.scope_id,now=now)
    if backend_resolution.status is BackendResolutionStatus.REJECTED:
        raise ValueError("SIR_V2_BACKEND_REGISTRY_REJECTED:"+",".join(backend_resolution.issues))
    if backend_resolution.status is BackendResolutionStatus.UNRESOLVED:
        raise ValueError("SIR_V2_BACKEND_REGISTRY_UNRESOLVED:"+",".join(backend_resolution.unresolved))
    profiles=backend_resolution.profiles
    if not profiles or any(not _validate_backend_profile(x) for x in profiles):
        raise ValueError("SIR_V2_BACKEND_PROFILES_INVALID")
    validation=validate_sir_v2(sir,context=context)
    if not validation.valid:
        raise ValueError("SIR_V2_INVALID:"+",".join(validation.issues))
    if not validation.admissible:
        raise ValueError("SIR_V2_NOT_ADMISSIBLE:"+",".join(validation.unresolved))
    backend=match_backends(sir,profiles)
    if not backend.matched:
        raise ValueError("SIR_V2_BACKEND_MATCH_FAILED:"+",".join(backend.issues))
    preserved=_preserved_fields(sir,validation,backend)
    required={
        "sir_hash","evidence_snapshot_digest","execution_plan_digest","plan_context_digest",
        "operation_snapshot_digest","scope","target_structure","identity_contract",
        "constraint_classification","atom_ast_binding","source_map_binding",
        "graph_operations_covered","backend_capability_match","readback_contracts",
    }
    if set(preserved)!=required:
        raise ValueError("SIR_V2_SEMANTIC_PRESERVATION_FAILED:"+
            ",".join(sorted(required-set(preserved))))
    body={
        "certificate_version":"LCSE-SIR-V2-SEMANTIC-PRESERVATION/1.0",
        "sir_hash":validation.sir_hash,
        "evidence_snapshot_digest":sir.evidence_snapshot_digest,
        "execution_plan_digest":sir.execution_plan_digest,
        "plan_context_digest":sir.plan_context_digest,
        "operation_snapshot_digest":sir.operation_snapshot_digest,
        "backend_registry_digest":backend_resolution.snapshot_digest,
        "backend_ids":list(backend.selected_backend_ids),
        "preserved_fields":list(preserved),
        "checker_version":"lcse.sir-v2-backend-preservation/1.0",
    }
    certificate=SemanticPreservationCertificateV2(
        body["certificate_version"],body["sir_hash"],body["evidence_snapshot_digest"],
        body["execution_plan_digest"],body["plan_context_digest"],body["operation_snapshot_digest"],
        body["backend_registry_digest"],tuple(body["backend_ids"]),preserved,body["checker_version"],digest(body))
    return SIRV2BackendArtifact(validation.sir_hash,sir.execution_plan_digest,
        backend,validation,backend_resolution.snapshot_digest,certificate)
