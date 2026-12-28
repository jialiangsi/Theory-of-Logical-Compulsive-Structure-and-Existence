from dataclasses import asdict,replace
from datetime import datetime,timedelta,timezone

import pytest

from lcse_nextgen.dsl import DSL_VERSION,SEMANTIC_VERSION
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.dsl_to_sir_v2 import (
    DSLConstraintBinding,SIRV2AssemblyContext,assemble_sir_v2,compile_dsl_constraint,
)
from lcse_nextgen.evidence import EvidenceGraph
from lcse_nextgen.model import CheckStatus,FourValue,RelationAssertion,StructureSnapshot,StructureRef,IdentityState,ThinkGraph
from lcse_nextgen.relation_semantics import (
    EcologicalEnvironmentParameterBoundaryV1,
    EcologicalRelationKind,EcologicalRelationConstraintElementProofInput,
    EcologicalRelationProofInputs,
    build_ecological_relation_proof_target_contract,
    resolve_ecological_relation_preconditions,
)
from lcse_nextgen.proof_target_contract import (
    HMACProofTargetContractAuthority,InMemoryProofTargetContractStore,
)
from lcse_nextgen.operations import HMACOperationAuthorityVerifier,OperationDefinitionRecord,OperationRegistry
from lcse_nextgen.plan_context_registry import HMACPlanContextAuthorityVerifier,PlanContextDefinitionRecord,PlanContextRegistry
from lcse_nextgen.planning_contracts import ResourceBudgetSnapshot,TerminationSnapshot
from lcse_nextgen.sir import (
    ConstraintKind,SIRBackendRequirement,SIRReadbackContract,
)
from lcse_nextgen.sir_v2 import (
    AbstractionLayer,ComputationPrecision,SIRAnchor,StructuralPrecision,validate_sir_v2,sir_v2_payload,
)
from test_kernel import sample

SCHEMA={"schema_ref":"compiler-schema/1","fields":{"name":"String","cpu":"Int","identity_state":"String"},
    "types":[],"relations":{},"sets":{}}
def program(expr):
    return {"dsl_version":DSL_VERSION,"semantic_version":SEMANTIC_VERSION,
        "schema_ref":"compiler-schema/1","expr":expr}
def binding(cid,kind,source):
    return DSLConstraintBinding(cid,kind,"owner:"+cid,"rule:"+cid,"tenant-a",
        SEMANTIC_VERSION,(),"expression:"+cid,"compiler-schema/1",source,1,2,"a"*64)

def fragments():
    identity=compile_dsl_constraint(program({"op":"EQ","args":[
        {"field":"name"},{"const":"api","type":"String"}]}),SCHEMA,
        replace(binding("constraint:id",ConstraintKind.P_ID,"source:identity"),
            owner_ref="account-1"))
    task=compile_dsl_constraint(program({"op":"GE","args":[
        {"field":"cpu"},{"const":2,"type":"Int"}]}),SCHEMA,
        binding("constraint:task",ConstraintKind.P_TASK,"source:task"))
    execution_binding=replace(
        binding("constraint:execution",ConstraintKind.P_EXEC,"source:execution"),
        owner_ref="set-balance",
    )
    execution=compile_dsl_constraint(program({"op":"GE","args":[
        {"field":"cpu"},{"const":2,"type":"Int"}]}),SCHEMA,execution_binding)
    postcondition=compile_dsl_constraint(program({"op":"EQ","args":[
        {"field":"identity_state"},{"const":"UNKNOWN","type":"String"}]}),SCHEMA,
        binding("balance-updated",ConstraintKind.POSTCONDITION,"source:postcondition"))
    return identity,task,execution,postcondition

def assembly_context():
    node=sample()
    locks={"intent":"LOCKED","required_conditions":"LOCKED",
        "method_path":"LOCKED","result_contract":"LOCKED"}
    node=replace(node,target_contract=replace(node.target_contract,
        result_contract_ref="completion:readback",lock_statuses=locks))
    graph=ThinkGraph("graph:sir-v2",(node,),(),(),0,"budget:1","termination:1")
    evidence=EvidenceGraph((),(),verifier=None)
    structures=(
        StructureSnapshot(StructureRef("account-1","Account","tenant-a",3,"acct-id-v1"),
            identity_state=IdentityState.UNKNOWN),
        StructureSnapshot(StructureRef("account-1","Account","tenant-a",4,"acct-id-v1"),
            identity_state=IdentityState.UNKNOWN),
    )
    anchor=SIRAnchor("anchor:account","account-1","tenant-a",4,
        StructuralPrecision.EXISTENCE,(),(),(),(),"context:account",FourValue.UNKNOWN)
    backend=(SIRBackendRequirement("python",("cap:structural",),("set-balance",),
        ("Account",),"budget:1",True),)
    readback=(SIRReadbackContract("readback:account","account-1",4,
        "observe:account",("balance-updated",),"acct-id-v1","tenant-a"),)
    return SIRV2AssemblyContext("sir:compiled","LCSE-SEM/0.1.0","tenant-a",
        AbstractionLayer.INTENT,StructuralPrecision.EXISTENCE,
        ComputationPrecision.DEFAULT_BASIC,anchor,"evidence-graph:1",
        "account-1",4,"acct-id-v1",structures,(),graph,(),
        "evidence-snapshot:1",{"compiler-schema/1":SCHEMA},evidence,
        evidence.snapshot_digest,datetime.now(timezone.utc),backend,readback)

def test_dsl_fragments_assemble_into_valid_but_non_admissible_sir_v2():
    artifact=assemble_sir_v2(fragments(),assembly_context())
    assert artifact.validation.valid
    assert not artifact.validation.admissible
    assert artifact.sir.sir_version=="LCSE-SIR/0.2.0"
    assert artifact.sir.evidence_snapshot_digest==assembly_context().evidence_snapshot_digest
    assert artifact.sir.execution_plan_digest==""
    assert "SIR_V2_TRUSTED_EXECUTION_PLAN_REQUIRED" in artifact.validation.unresolved
    assert artifact.sir.identity_constraint_refs==("constraint:id",)
    assert artifact.sir.task_constraint_refs==("constraint:task",)
    assert artifact.sir.environment_constraint_refs==("constraint:execution",)
    assert artifact.sir.source_refs==("source:execution","source:identity","source:postcondition","source:task")
    assert artifact.sir.think_graph.nodes[0].postcondition_contract_required is True
    assert artifact.sir.think_graph.nodes[0].postcondition_witnesses
    assert artifact.sir.think_graph.nodes[0].readback_contract.contract_ref==artifact.sir.readback_contracts[0].contract_id
    assert len(artifact.sir_hash)==64

def test_dsl_compiler_generates_independently_checked_ordered_postcondition_witness():
    context=assembly_context()
    node=context.think_graph.nodes[0]
    output=replace(node.candidate_outputs[0],attributes={"cpu":3})
    context=replace(context,think_graph=replace(
        context.think_graph,nodes=(replace(node,candidate_outputs=(output,)),)))
    ordered=compile_dsl_constraint(program({"op":"GE","args":[
        {"field":"cpu"},{"const":2,"type":"Int"}]}),SCHEMA,
        binding("balance-updated",ConstraintKind.POSTCONDITION,"source:postcondition"))
    artifact=assemble_sir_v2((fragments()[0],fragments()[1],ordered),context)
    witness=artifact.sir.think_graph.nodes[0].postcondition_witnesses[0]
    assert witness.comparison_operator=="GE"
    assert artifact.validation.valid

    failing_output=replace(output,attributes={"cpu":1})
    failing_context=replace(context,think_graph=replace(
        context.think_graph,nodes=(replace(node,candidate_outputs=(failing_output,)),)))
    with pytest.raises(ValueError,match="POSTCONDITION_WITNESS_REJECTED"):
        assemble_sir_v2((fragments()[0],fragments()[1],ordered),failing_context)


@pytest.mark.parametrize(("operator","actual","expected"),[
    ("EQ",3,3),("NE",3,2),("LT",3,4),("LE",3,3),("GT",3,2),("GE",3,3),
])
def test_postcondition_comparison_operator_matrix(operator,actual,expected):
    context=assembly_context()
    node=context.think_graph.nodes[0]
    output=replace(node.candidate_outputs[0],attributes={"cpu":actual})
    context=replace(context,think_graph=replace(
        context.think_graph,nodes=(replace(node,candidate_outputs=(output,)),)))
    post=compile_dsl_constraint(program({"op":operator,"args":[
        {"field":"cpu"},{"const":expected,"type":"Int"}]}),SCHEMA,
        binding("balance-updated",ConstraintKind.POSTCONDITION,"source:postcondition"))
    artifact=assemble_sir_v2((fragments()[0],fragments()[1],post),context)
    witness=artifact.sir.think_graph.nodes[0].postcondition_witnesses[0]
    assert witness.comparison_operator==operator
    assert artifact.validation.valid
    payload_witness=sir_v2_payload(artifact.sir)["think_graph"]["nodes"][0]["postcondition_witnesses"][0]
    if operator=="EQ":
        legacy_body={key:value for key,value in asdict(witness).items()
            if key not in {"witness_digest","comparison_operator"}}
        assert witness.witness_digest==digest(legacy_body)
        assert "comparison_operator" not in payload_witness
    else:
        assert payload_witness["comparison_operator"]==operator


def test_sir_v2_assembly_rejects_missing_fragments_and_duplicate_constraints():
    with pytest.raises(ValueError,match="AT_LEAST_TWO"):
        assemble_sir_v2((fragments()[0],),assembly_context())
    first=fragments()[0]
    with pytest.raises(ValueError,match="DUPLICATE_CONSTRAINT_FRAGMENT"):
        assemble_sir_v2((first,replace(first,atom_ast=replace(first.atom_ast,atom_id="atom:duplicate"))),
            assembly_context())

def test_sir_v2_assembly_rejects_schema_snapshot_hash_mismatch():
    context=assembly_context()
    bad=replace(context,schema_registry={"compiler-schema/1":{"schema_ref":"other","fields":{}}})
    with pytest.raises(ValueError,match="SCHEMA_SNAPSHOT_HASH_MISMATCH"):
        assemble_sir_v2(fragments(),bad)

def test_sir_v2_assembly_binds_signed_operation_and_plan_context_digests():
    context=assembly_context()
    node=context.think_graph.nodes[0]
    operation=replace(node.operation,resource_cost_ref="resource:sir-v2")
    node=replace(node,operation=operation)
    graph=replace(context.think_graph,nodes=(node,))
    context=replace(context,think_graph=graph)
    now=context.now
    operation_verifier=HMACOperationAuthorityVerifier(
        b"sir-v2-operation-authority-key-at-least-32-bytes!!","sir-v2-operation:v1")
    operation_record=OperationDefinitionRecord(operation,"issuer:sir","role:operation-authority",
        "approval:sir","source:sir-operation","b"*64,
        (now-timedelta(minutes=2)).isoformat(),(now-timedelta(minutes=1)).isoformat(),
        (now+timedelta(hours=1)).isoformat())
    operation_receipt=operation_verifier.sign(operation_record,action="PUBLISH",
        issued_at=(now-timedelta(minutes=1)).isoformat(),
        expires_at=(now+timedelta(hours=1)).isoformat())
    operation_registry=OperationRegistry(operation_verifier)
    operation_registry.register(operation_record,operation_receipt,now=now)
    context_verifier=HMACPlanContextAuthorityVerifier(
        b"sir-v2-plan-context-authority-key-at-least-32!!","sir-v2-plan-context:v1")
    budget=ResourceBudgetSnapshot("budget:1","tenant-a",10,2,10,60000,10,"1.0")
    termination=TerminationSnapshot("termination:1","tenant-a",10,"proof:termination","1.0")
    context_record=PlanContextDefinitionRecord(budget,termination,(),
        (("resource:sir-v2",1),),"issuer:plan","role:planner","approval:plan",
        "source:plan","c"*64,(now-timedelta(minutes=2)).isoformat(),
        (now-timedelta(minutes=1)).isoformat(),(now+timedelta(hours=1)).isoformat())
    context_receipt=context_verifier.sign(context_record,
        issued_at=(now-timedelta(minutes=1)).isoformat(),
        expires_at=(now+timedelta(hours=1)).isoformat())
    context_registry=PlanContextRegistry(context_verifier)
    context_registry.register(context_record,context_receipt,now=now)
    context=replace(context,operation_registry=operation_registry,
        plan_context_resolver=context_registry)
    artifact=assemble_sir_v2(fragments(),context)
    assert artifact.validation.valid
    assert artifact.sir.execution_plan_digest==artifact.validation.execution_plan_digest
    assert len(artifact.sir.execution_plan_digest)==64
    assert len(artifact.sir.plan_context_digest)==64
    assert len(artifact.sir.operation_snapshot_digest)==64

def test_sir_v2_validator_detects_evidence_and_execution_plan_digest_tampering():
    context=assembly_context()
    node=context.think_graph.nodes[0]
    operation=replace(node.operation,resource_cost_ref="resource:sir-v2")
    node=replace(node,operation=operation)
    context=replace(context,think_graph=replace(context.think_graph,nodes=(node,)))
    now=context.now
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
    context=replace(context,operation_registry=operation_registry,plan_context_resolver=preg)
    artifact=assemble_sir_v2(fragments(),context)
    validation_context={"schema_registry":context.schema_registry,"evidence_graph":context.evidence_graph,
        "evidence_graph_ref":context.evidence_graph_ref,"evidence_snapshot_ref":context.evidence_snapshot_ref,
        "evidence_snapshot_digest":context.evidence_snapshot_digest,"operation_registry":operation_registry,
        "plan_context_resolver":preg,"now":now}
    tampered=replace(artifact.sir,execution_plan_digest="0"*64)
    result=validate_sir_v2(tampered,context=validation_context)
    assert not result.valid and "SIR_V2_EXECUTION_PLAN_DIGEST_MISMATCH" in result.issues
    tampered=replace(artifact.sir,evidence_snapshot_digest="0"*64)
    result=validate_sir_v2(tampered,context=validation_context)
    assert not result.valid and "SIR_V2_MODULE_EVIDENCE_SNAPSHOT_DIGEST_MISMATCH" in result.issues



def test_sir_v2_relation_contract_is_explicitly_unresolved_until_semantics_are_formalized():
    context=assembly_context()
    relation=RelationAssertion(
        "relation:composition","COMPOSITION",("account-1",),("account-2",),
        "tenant-a",(),CheckStatus.PASS,{"composition_boundary":"boundary:1",
            "whole_part_identity":"identity:1"})
    structures=(*context.structures,
        StructureSnapshot(StructureRef("account-2","Account","tenant-a",1,"acct-id-v1"),
            identity_state=IdentityState.UNKNOWN))
    context=replace(context,relations=(relation,),structures=structures)
    artifact=assemble_sir_v2(fragments(),context)
    assert artifact.validation.valid
    assert not artifact.validation.admissible
    assert "SIR_V2_RELATION_SEMANTICS_NOT_FORMALIZED:relation:composition" in artifact.validation.unresolved


def test_sir_v2_unknown_relation_kind_is_not_silently_admitted():
    context=assembly_context()
    relation=RelationAssertion(
        "relation:unknown","MODEL_GUESSED_EDGE",("account-1",),("account-1",),
        "tenant-a",(),CheckStatus.PASS,{})
    artifact=assemble_sir_v2(fragments(),replace(context,relations=(relation,)))
    assert artifact.validation.valid
    assert not artifact.validation.admissible
    assert "SIR_V2_RELATION_KIND_UNREGISTERED:relation:unknown" in artifact.validation.unresolved



def test_sir_v2_ecological_relation_requires_signed_target_and_independent_replay():
    context=assembly_context()
    artifact=assemble_sir_v2(fragments(),context)
    target=StructureSnapshot(
        StructureRef("structure:account-2","DerivedAccount",context.scope_id,1,
            "identity:derived-account"),
        identity_state=IdentityState.UNKNOWN,
    )
    environment_boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref="environment:delegated-agency",
        baseline_value_digest="d"*64,
        expanded_value_digest="e"*64,
        baseline_scope_basis_digest="f"*64,
        expanded_scope_basis_digest="a"*64,
        baseline_object_domain_digest="1"*64,
        expanded_object_domain_digest="2"*64,
        baseline_evidence_snapshot_digest="3"*64,
        expanded_evidence_snapshot_digest=artifact.sir.evidence_snapshot_digest,
        baseline_rule_snapshot_digest="4"*64,
        expanded_rule_snapshot_digest="b"*64,
        logic_layer_ref="logic:lcse",
        precision_ref="precision:exact",
        limiting_standard_ref="limit:bounded",
        application_range_ref="range:bounded",
        time_window_ref="time:bounded",
        rank_ref="rank:core",
    )
    parameters={
        "participant_p_id_proof_refs":("proof:P-id-A","proof:P-id-B"),
        "participant_independence_proof_refs":("proof:independent-A","proof:independent-B"),
        "target_independence_proof_refs":("proof:target-independent-A","proof:target-independent-B"),
        "relation_constraint_proof_refs":("proof:Rsn-1",),
        "relation_constraint_element_bindings":({
            "constraint_ref":"constraint:Rsn-1",
            "constraint_proof_ref":"proof:Rsn-1",
            "minimality_proof_ref":"proof:Rsn-minimal-1",
            "non_substitution_proof_ref":"proof:Rsn-nonsubstitute-1",
        },),
        "scope_digest":"a"*64,
        "domain_rule_snapshot_digest":"b"*64,
        "parameter_boundary_digest":environment_boundary.boundary_digest,
        "environment_parameter_ref":"environment:delegated-agency",
        "environment_parameter_proof_ref":"proof:environment-parameter-anchor",
        "environment_parameter_boundary":asdict(environment_boundary),
        "source_core_preservation_proof_ref":"proof:source-core-intact",
        "source_non_alienation_proof_ref":"proof:no-category-alienation",
        "transition_necessity_proof_refs":("proof:denial-collapses-source",),
        "expected_structure_ref":"structure:account-2",
    }
    relation=RelationAssertion(
        "relation:derivation:A:B",
        EcologicalRelationKind.ENVIRONMENT_DERIVATION.value,
        ("account-1",),("structure:account-2",),context.scope_id,
        (),CheckStatus.PASS,parameters,
    )
    sir=replace(artifact.sir,structures=artifact.sir.structures+(target,),
        relations=(relation,))
    validation_context={
        **context.__dict__,
        "tenant_ref":context.scope_id,
        "scope_basis_digest":"a"*64,
        "domain_rule_snapshot_digest":"b"*64,
        "parameter_boundary_digest":environment_boundary.boundary_digest,
    }
    without_contract=validate_sir_v2(sir,context=validation_context)
    assert without_contract.valid
    assert not without_contract.admissible
    assert any("PROOF_TARGET_CONTEXT_REQUIRED" in item for item in without_contract.unresolved)
    assert without_contract.ecological_relation_constraints==()

    preconditions=resolve_ecological_relation_preconditions(
        EcologicalRelationProofInputs(
            kind=EcologicalRelationKind.ENVIRONMENT_DERIVATION,
            participant_refs=("account-1","structure:account-2"),
            participant_p_id_proof_refs=parameters["participant_p_id_proof_refs"],
            participant_independence_proof_refs=parameters["participant_independence_proof_refs"],
            target_independence_proof_refs=parameters["target_independence_proof_refs"],
            relation_constraint_proof_refs=parameters["relation_constraint_proof_refs"],
            relation_constraint_element_bindings=(
                EcologicalRelationConstraintElementProofInput(
                    **parameters["relation_constraint_element_bindings"][0],
                ),
            ),
            scope_digest=parameters["scope_digest"],
            evidence_snapshot_digest=sir.evidence_snapshot_digest,
            domain_rule_snapshot_digest=parameters["domain_rule_snapshot_digest"],
            parameter_boundary_digest=parameters["parameter_boundary_digest"],
            environment_parameter_ref=parameters["environment_parameter_ref"],
            environment_parameter_proof_ref=parameters["environment_parameter_proof_ref"],
            environment_parameter_boundary=environment_boundary,
            source_core_preservation_proof_ref=parameters["source_core_preservation_proof_ref"],
            source_non_alienation_proof_ref=parameters["source_non_alienation_proof_ref"],
            transition_necessity_proof_refs=parameters["transition_necessity_proof_refs"],
        )
    )
    assert preconditions.status.value=="READY_FOR_PROOF_CHECK"
    authority=HMACProofTargetContractAuthority(
        b"sir-v2-ecological-proof-target-key-32-bytes!!",
        "issuer:sir-v2-ecological",
    )
    contract=build_ecological_relation_proof_target_contract(
        preconditions,authority=authority,tenant_ref=context.scope_id,
        scope_id=sir.scope_id,target_ref=relation.relation_id,
        expected_structure_ref="structure:account-2",
        semantic_version=sir.semantic_version,issued_at=context.now.isoformat(),
        expires_at=(context.now+timedelta(hours=1)).isoformat(),
    )
    store=InMemoryProofTargetContractStore()
    assert store.put(contract)
    relation=replace(relation,parameters={
        **parameters,"proof_target_contract_ref":contract.contract_ref,
    })
    sir=replace(sir,relations=(relation,))
    validated=validate_sir_v2(sir,context={
        **validation_context,
        "proof_target_contract_provider":store,
        "proof_target_contract_verifier":authority,
    })
    assert validated.valid
    assert not validated.admissible
    assert "SIR_V2_ECOLOGICAL_RELATION_PROOF_REPLAY_REQUIRED:relation:derivation:A:B" in validated.unresolved
    assert len(validated.ecological_relation_constraints)==1
    ecological_constraint=validated.ecological_relation_constraints[0]
    assert ecological_constraint.proof_target_assignment_digest==contract.relation_constraint_assignment_digest
    assert contract.expected_assignment_digest==""
    assert ecological_constraint.proof_target_contract_ref==contract.contract_ref


def test_sir_v2_ecological_relation_rejects_scope_snapshot_mismatch():
    context=assembly_context()
    artifact=assemble_sir_v2(fragments(),context)
    target=StructureSnapshot(
        StructureRef("structure:account-2","DerivedAccount",context.scope_id,1,
            "identity:derived-account"),
        identity_state=IdentityState.UNKNOWN,
    )
    environment_boundary = EcologicalEnvironmentParameterBoundaryV1.create(
        parameter_ref="environment:1",
        baseline_value_digest="d"*64,
        expanded_value_digest="e"*64,
        baseline_scope_basis_digest="f"*64,
        expanded_scope_basis_digest="a"*64,
        baseline_object_domain_digest="1"*64,
        expanded_object_domain_digest="2"*64,
        baseline_evidence_snapshot_digest="3"*64,
        expanded_evidence_snapshot_digest=artifact.sir.evidence_snapshot_digest,
        baseline_rule_snapshot_digest="4"*64,
        expanded_rule_snapshot_digest="b"*64,
        logic_layer_ref="logic:lcse",
        precision_ref="precision:exact",
        limiting_standard_ref="limit:bounded",
        application_range_ref="range:bounded",
        time_window_ref="time:bounded",
        rank_ref="rank:core",
    )
    relation=RelationAssertion(
        "relation:derivation:A:B",EcologicalRelationKind.ENVIRONMENT_DERIVATION.value,
        ("account-1",),("structure:account-2",),context.scope_id,(),
        CheckStatus.PASS,{
            "participant_p_id_proof_refs":("proof:P-id-A","proof:P-id-B"),
            "participant_independence_proof_refs":("proof:independent-A","proof:independent-B"),
            "target_independence_proof_refs":("proof:target-independent-A","proof:target-independent-B"),
            "relation_constraint_proof_refs":("proof:Rsn-1",),
            "relation_constraint_element_bindings":({
                "constraint_ref":"constraint:Rsn-1",
                "constraint_proof_ref":"proof:Rsn-1",
                "minimality_proof_ref":"proof:Rsn-minimal-1",
                "non_substitution_proof_ref":"proof:Rsn-nonsubstitute-1",
            },),
            "scope_digest":"a"*64,"domain_rule_snapshot_digest":"b"*64,
            "parameter_boundary_digest":environment_boundary.boundary_digest,
            "environment_parameter_ref":"environment:1",
            "environment_parameter_proof_ref":"proof:environment-parameter-anchor",
            "environment_parameter_boundary":asdict(environment_boundary),
            "source_core_preservation_proof_ref":"proof:preserved",
            "source_non_alienation_proof_ref":"proof:not-alienated",
            "transition_necessity_proof_refs":("proof:necessity",),
        })
    sir=replace(artifact.sir,structures=artifact.sir.structures+(target,),
        relations=(relation,))
    validation=validate_sir_v2(sir,context={
        **context.__dict__,"tenant_ref":context.scope_id,
        "scope_basis_digest":"d"*64,
        "domain_rule_snapshot_digest":"b"*64,
        "parameter_boundary_digest":"c"*64,
    })
    assert not validation.valid
    assert any("SNAPSHOT_BINDING_MISMATCH" in item for item in validation.issues)
