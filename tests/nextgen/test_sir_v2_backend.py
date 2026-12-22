from dataclasses import replace
from datetime import timedelta

import pytest

from lcse_nextgen.backend_registry import (BackendProfileRecord,BackendRegistry,HMACBackendAuthorityVerifier)
from lcse_nextgen.compiler import BackendCapabilityProfile
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import (
    ClaimRecord,EvidenceGraph,EvidenceRecord,EvidenceVerification,HMACEvidenceVerifier,
)
from lcse_nextgen.model import CheckStatus,FourValue,IdentityState,SideEffectClass,StructureRef,StructureSnapshot
from lcse_nextgen.operations import HMACOperationAuthorityVerifier,OperationDefinitionRecord,OperationRegistry
from lcse_nextgen.plan_context_registry import HMACPlanContextAuthorityVerifier,PlanContextDefinitionRecord,PlanContextRegistry
from lcse_nextgen.planning_contracts import ResourceBudgetSnapshot,TerminationSnapshot
from lcse_nextgen.sir import SIRBackendRequirement
from lcse_nextgen.sir_v2 import SIRAnchor
from lcse_nextgen.sir_v2_backend import compile_sir_v2_to_backend, verify_sir_v2_backend_artifact

from test_sir_v2_compiler import assembly_context,fragments

def admissible_context():
    context=assembly_context()
    now=context.now
    evidence_verifier=HMACEvidenceVerifier(
        b"sir-v2-evidence-authority-key-at-least-32-bytes!!","sir-v2-evidence:v1")
    claim=ClaimRecord("claim:account-exists","account-1","exists","account-1","tenant-a","1.0")
    payload={"assertion":"account-exists","source":"verified-registry"}
    evidence=EvidenceRecord("evidence:anchor","claim:account-exists","SUPPORTS",
        "source:anchor","PRIMARY","tenant-a",now.isoformat(),payload,digest(payload),
        EvidenceVerification.VERIFIED,(now+timedelta(hours=1)).isoformat(),())
    receipt=evidence_verifier.sign(evidence,verified_at=now.isoformat(),
        expires_at=(now+timedelta(hours=1)).isoformat())
    evidence_graph=EvidenceGraph((claim,),(evidence,),verifier=evidence_verifier,
        verification_receipts=(receipt,))
    node=context.think_graph.nodes[0]
    operation=replace(node.operation,resource_cost_ref="resource:sir-v2")
    meta=replace(node.meta_logic,m1_identity=CheckStatus.PASS,
        m2_noncontradiction=CheckStatus.PASS,m3_excluded_middle=CheckStatus.PASS)
    locks={"intent":"LOCKED","required_conditions":"LOCKED",
        "method_path":"LOCKED","result_contract":"LOCKED"}
    node=replace(node,operation=operation,meta_logic=meta,
        target_contract=replace(node.target_contract,result_contract_ref="completion:readback",
            lock_statuses=locks))
    graph=replace(context.think_graph,nodes=(node,))
    structures=(
        StructureSnapshot(StructureRef("account-1","Account","tenant-a",3,"acct-id-v1"),
            identity_state=IdentityState.LOCKED,evidence_refs=("evidence:anchor",)),
        StructureSnapshot(StructureRef("account-1","Account","tenant-a",4,"acct-id-v1"),
            identity_state=IdentityState.LOCKED,evidence_refs=("evidence:anchor",)),
    )
    anchor=SIRAnchor("anchor:account","account-1","tenant-a",4,
        context.precision,("evidence:anchor",),(),(),(),"context:account",FourValue.TRUE)
    backend=(SIRBackendRequirement("python",("cap:structural",),(operation.operation_id,),
        ("Account",),"budget:1",True),)
    context=replace(context,anchor=anchor,structures=structures,think_graph=graph,
        evidence_graph=evidence_graph,evidence_snapshot_digest=evidence_graph.snapshot_digest,
        backend_requirements=backend)
    ov=HMACOperationAuthorityVerifier(b"sir-v2-operation-authority-key-at-least-32-bytes!!","sir-v2-operation:v1")
    ore=OperationDefinitionRecord(operation,"issuer:sir","role:operation-authority","approval:sir",
        "source:sir-operation","b"*64,(now-timedelta(minutes=2)).isoformat(),
        (now-timedelta(minutes=1)).isoformat(),(now+timedelta(hours=1)).isoformat())
    operation_registry=OperationRegistry(ov)
    operation_registry.register(ore,ov.sign(ore,action="PUBLISH",
        issued_at=(now-timedelta(minutes=1)).isoformat(),
        expires_at=(now+timedelta(hours=1)).isoformat()),now=now)
    pv=HMACPlanContextAuthorityVerifier(b"sir-v2-plan-context-authority-key-at-least-32!!","sir-v2-plan-context:v1")
    budget=ResourceBudgetSnapshot("budget:1","tenant-a",10,2,10,60000,10,"1.0")
    termination=TerminationSnapshot("termination:1","tenant-a",10,"proof:termination","1.0")
    precord=PlanContextDefinitionRecord(budget,termination,(),(("resource:sir-v2",1),),
        "issuer:plan","role:planner","approval:plan","source:plan","c"*64,
        (now-timedelta(minutes=2)).isoformat(),(now-timedelta(minutes=1)).isoformat(),
        (now+timedelta(hours=1)).isoformat())
    preg=PlanContextRegistry(pv)
    preg.register(precord,pv.sign(precord,issued_at=(now-timedelta(minutes=1)).isoformat(),
        expires_at=(now+timedelta(hours=1)).isoformat()),now=now)
    return replace(context,operation_registry=operation_registry,plan_context_resolver=preg)

def validation_context(context):
    return {"schema_registry":context.schema_registry,"evidence_graph":context.evidence_graph,
        "evidence_graph_ref":context.evidence_graph_ref,"evidence_snapshot_ref":context.evidence_snapshot_ref,
        "evidence_snapshot_digest":context.evidence_snapshot_digest,
        "operation_registry":context.operation_registry,"plan_context_resolver":context.plan_context_resolver,
        "now":context.now}

def signed_backend_registry(profile,now):
    verifier=HMACBackendAuthorityVerifier(b"sir-v2-backend-authority-key-at-least-32-bytes!!","sir-v2-backend:v1")
    record=BackendProfileRecord(profile,"issuer:backend","role:backend-authority",
        "approval:backend","source:backend-profile","d"*64,
        (now-timedelta(minutes=2)).isoformat(),(now-timedelta(minutes=1)).isoformat(),
        (now+timedelta(hours=1)).isoformat())
    registry=BackendRegistry(verifier)
    registry.register(record,verifier.sign(record,issued_at=(now-timedelta(minutes=1)).isoformat(),
        expires_at=(now+timedelta(hours=1)).isoformat()),now=now)
    return registry

def test_sir_v2_backend_compiler_requires_admissible_signed_sir_and_emits_preservation_certificate():
    context=admissible_context()
    from lcse_nextgen.dsl_to_sir_v2 import assemble_sir_v2
    artifact=assemble_sir_v2(fragments(),context)
    assert artifact.validation.admissible
    operation=context.think_graph.nodes[0].operation
    profile=BackendCapabilityProfile("backend:python","python","1.0.0","tenant-a",
        ("cap:structural",),(operation.operation_id,),("Account",),("budget:1",),
        (operation.footprint.side_effect_class,),True,True)
    registry=signed_backend_registry(profile,context.now)
    compiled=compile_sir_v2_to_backend(artifact.sir,validation_context(context),registry)
    assert compiled.backend_match.matched
    assert compiled.backend_match.selected_backend_ids==("backend:python",)
    assert compiled.preservation_certificate.execution_plan_digest==artifact.sir.execution_plan_digest
    assert compiled.backend_registry_digest==compiled.preservation_certificate.backend_registry_digest
    assert "evidence_snapshot_digest" in compiled.preservation_certificate.preserved_fields
    assert "relations" in compiled.preservation_certificate.integrity_bound_only_fields
    assert "operation_semantics" in compiled.preservation_certificate.integrity_bound_only_fields
    assert len(compiled.preservation_certificate.certificate_hash)==64

def test_sir_v2_backend_compiler_rejects_unresolved_anchor_and_missing_backend_capabilities():
    context=assembly_context()
    from lcse_nextgen.dsl_to_sir_v2 import assemble_sir_v2
    artifact=assemble_sir_v2(fragments(),context)
    profile=BackendCapabilityProfile("backend:python","python","1.0.0","tenant-a",
        ("cap:structural",),("set-balance",),("Account",),("budget:1",),
        (SideEffectClass.PURE,),True,True)
    registry=signed_backend_registry(profile,context.now)
    with pytest.raises(ValueError,match="NOT_ADMISSIBLE"):
        compile_sir_v2_to_backend(artifact.sir,validation_context(context),registry)
    context=admissible_context();artifact=assemble_sir_v2(fragments(),context)
    bad=replace(profile,capability_refs=())
    registry=signed_backend_registry(bad,context.now)
    with pytest.raises(ValueError,match="BACKEND_MATCH_FAILED"):
        compile_sir_v2_to_backend(artifact.sir,validation_context(context),registry)

def test_sir_v2_backend_rejects_malformed_profiles_and_uncovered_graph_operations():
    from lcse_nextgen.dsl_to_sir_v2 import assemble_sir_v2
    context=admissible_context();artifact=assemble_sir_v2(fragments(),context)
    operation=context.think_graph.nodes[0].operation
    profile=BackendCapabilityProfile("backend:python","python","1.0.0","tenant-a",
        ("cap:structural",),(operation.operation_id,),("Account",),("budget:1",),
        (operation.footprint.side_effect_class,),True,True)
    malformed=replace(profile,supported_operation_ids=(operation.operation_id,operation.operation_id))
    with pytest.raises(ValueError,match="RECORD_INVALID"):
        signed_backend_registry(malformed,context.now)
    req=artifact.sir.backend_requirements[0]
    tampered=replace(artifact.sir,backend_requirements=(replace(req,supported_operation_refs=()),))
    registry=signed_backend_registry(profile,context.now)
    with pytest.raises(ValueError,match="SEMANTIC_PRESERVATION_FAILED"):
        compile_sir_v2_to_backend(tampered,validation_context(context),registry)

def test_sir_v2_backend_compiler_accepts_persistent_signed_backend_registry(tmp_path):
    from lcse_nextgen.backend_registry_store import SQLiteBackendRegistryStore
    from lcse_nextgen.dsl_to_sir_v2 import assemble_sir_v2
    context=admissible_context();artifact=assemble_sir_v2(fragments(),context)
    operation=context.think_graph.nodes[0].operation
    profile=BackendCapabilityProfile("backend:python","python","1.0.0","tenant-a",
        ("cap:structural",),(operation.operation_id,),("Account",),("budget:1",),
        (operation.footprint.side_effect_class,),True,True)
    verifier=HMACBackendAuthorityVerifier(b"sqlite-backend-authority-key-at-least-32-bytes!!","sqlite-backend:v1")
    now=context.now
    record=BackendProfileRecord(profile,"issuer:backend","role:backend-authority",
        "approval:backend","source:backend","d"*64,(now-timedelta(minutes=2)).isoformat(),
        (now-timedelta(minutes=1)).isoformat(),(now+timedelta(hours=1)).isoformat())
    registry=SQLiteBackendRegistryStore(tmp_path/"backend-registry.db",authority_verifier=verifier)
    registry.register(record,verifier.sign(record,issued_at=(now-timedelta(minutes=1)).isoformat(),
        expires_at=(now+timedelta(hours=1)).isoformat()),now=now)
    compiled=compile_sir_v2_to_backend(artifact.sir,validation_context(context),registry)
    assert compiled.backend_match.matched
    assert len(compiled.backend_registry_digest)==64

def test_sir_v2_backend_preservation_certificate_is_independently_recomputed():
    context=admissible_context()
    from lcse_nextgen.dsl_to_sir_v2 import assemble_sir_v2
    artifact=assemble_sir_v2(fragments(),context)
    operation=context.think_graph.nodes[0].operation
    profile=BackendCapabilityProfile("backend:python","python","1.0.0","tenant-a",
        ("cap:structural",),(operation.operation_id,),("Account",),("budget:1",),
        (operation.footprint.side_effect_class,),True,True)
    registry=signed_backend_registry(profile,context.now)
    compiled=compile_sir_v2_to_backend(artifact.sir,validation_context(context),registry)
    verified=verify_sir_v2_backend_artifact(artifact.sir,compiled,validation_context(context),registry)
    assert verified.valid and not verified.issues

    tampered_certificate=replace(compiled.preservation_certificate,
        preserved_fields=compiled.preservation_certificate.preserved_fields[:-1])
    integrity_tampered_certificate=replace(compiled.preservation_certificate,
        integrity_bound_only_fields=compiled.preservation_certificate.integrity_bound_only_fields[:-1])
    tampered=replace(compiled,preservation_certificate=tampered_certificate)
    rejected=verify_sir_v2_backend_artifact(artifact.sir,tampered,validation_context(context),registry)
    assert not rejected.valid
    assert "BACKEND_PRESERVATION_CERTIFICATE_INVALID" in rejected.issues

    integrity_tampered=replace(compiled,preservation_certificate=integrity_tampered_certificate)
    rejected=verify_sir_v2_backend_artifact(artifact.sir,integrity_tampered,validation_context(context),registry)
    assert not rejected.valid
    assert "BACKEND_PRESERVATION_CERTIFICATE_INVALID" in rejected.issues

    changed_registry_digest=replace(compiled,backend_registry_digest="0"*64)
    rejected=verify_sir_v2_backend_artifact(artifact.sir,changed_registry_digest,
        validation_context(context),registry)
    assert "BACKEND_REGISTRY_SNAPSHOT_DRIFT" in rejected.issues
