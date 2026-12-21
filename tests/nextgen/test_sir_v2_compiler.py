from dataclasses import replace
from datetime import datetime,timezone

import pytest

from lcse_nextgen.dsl import DSL_VERSION,SEMANTIC_VERSION
from lcse_nextgen.dsl_to_sir_v2 import (
    DSLConstraintBinding,SIRV2AssemblyContext,assemble_sir_v2,compile_dsl_constraint,
)
from lcse_nextgen.evidence import EvidenceGraph
from lcse_nextgen.model import FourValue,StructureSnapshot,StructureRef,IdentityState,ThinkGraph
from lcse_nextgen.sir import (
    ConstraintKind,SIRBackendRequirement,SIRReadbackContract,
)
from lcse_nextgen.sir_v2 import (
    AbstractionLayer,ComputationPrecision,SIRAnchor,StructuralPrecision,
)
from test_kernel import sample

SCHEMA={"schema_ref":"compiler-schema/1","fields":{"name":"String","cpu":"Int"},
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
        binding("constraint:id",ConstraintKind.P_ID,"source:identity"))
    task=compile_dsl_constraint(program({"op":"GE","args":[
        {"field":"cpu"},{"const":2,"type":"Int"}]}),SCHEMA,
        binding("constraint:task",ConstraintKind.P_TASK,"source:task"))
    return identity,task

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
    assert artifact.sir.identity_constraint_refs==("constraint:id",)
    assert artifact.sir.task_constraint_refs==("constraint:task",)
    assert artifact.sir.source_refs==("source:identity","source:task")
    assert len(artifact.sir_hash)==64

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
