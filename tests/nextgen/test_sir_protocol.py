from dataclasses import replace
from datetime import datetime,timedelta,timezone
from pathlib import Path
import json
import pytest
from lcse_nextgen import (
 AuthorizationReceipt,HMACAuthorizationVerifier,ExecutionReceipt,HMACExecutionVerifier,CompensationReceipt,HMACCompensationVerifier,ReadbackReceipt,HMACReadbackVerifier,CheckStatus,ConstraintKind,DSL_VERSION,SEMANTIC_VERSION,Event,ProtocolLifecycle,ProtocolState,SideEffectClass,
 SIRBackendRequirement,SIRConstraint,SIRModule,SIRProofObligation,SIRReadbackContract,SIRSchemaSnapshot,
 SIRExternalRuleReference,SIRExternalRuleReferenceKind,ThinkGraph,
 compile_rule_protocol_request,compile_sir_to_protocol,create_protocol_lifecycle,lower_dsl_constraint,
 protocol_hash,transition_protocol,validate_protocol_sir_alignment,validate_protocol_p_id_trust_binding,validate_rule_protocol_request,validate_sir,sir_hash,
 rule_protocol_request_to_mapping,rule_protocol_request_from_mapping,
 BackendCapabilityProfile,verify_compilation_artifact,DSLConstraintDeclaration,compile_dsl_to_protocol,
)
from test_kernel import sample,_typed_postcondition_node
from lcse_nextgen.dsl import canonical_hash
from lcse_nextgen.rules import (RuleResolution,RuleResolutionStatus,RuleSnapshot,RuleRegistry,RuleLevel,RuleRecord,RuleStatus,RuleConflictPolicy,HMACRuleAuthorityVerifier)
from lcse_nextgen.ps_trust import HMACPSTrustVerifier, p_id_trust_receipt_digest
DSL_SCHEMA={"schema_ref":"sir-schema/1","fields":{"active":"Bool"},"types":[],"relations":{},"sets":{}}
DSL_SCHEMA_JSON=json.dumps(DSL_SCHEMA,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
DSL_SCHEMA_HASH=canonical_hash(DSL_SCHEMA)
DSL_SCHEMA_SNAPSHOT=SIRSchemaSnapshot("sir-schema/1",DSL_SCHEMA_HASH,SEMANTIC_VERSION,DSL_SCHEMA_JSON)
DSL_PROGRAM={"dsl_version":DSL_VERSION,"semantic_version":SEMANTIC_VERSION,"schema_ref":"sir-schema/1",
 "expr":{"op":"EQ","args":[{"field":"active"},{"const":True,"type":"Bool"}]}}
def mk_constraint(cid,kind,owner,rule):
 return lower_dsl_constraint(constraint_id=cid,kind=kind,owner_ref=owner,rule_ref=rule,scope_id="tenant-a",
  semantic_version="sem:1",formal_expression_ref="dsl:"+cid,program=DSL_PROGRAM,schema=DSL_SCHEMA)
def module(node=None,constraints=None,readbacks=()):
 n=node or sample();structures=tuple({(x.ref.structure_id,x.ref.version):x for x in (*n.inputs,*n.candidate_outputs)}.values())
 cs=constraints or (
  mk_constraint("c-id",ConstraintKind.P_ID,"account-1","rule:p-id:v1"),
  mk_constraint("c-task",ConstraintKind.P_TASK,"goal:1","rule:p-task:v1"),
  mk_constraint("c-exec",ConstraintKind.P_EXEC,"operation:set-balance","rule:p-exec:v1"),
  mk_constraint("account-active",ConstraintKind.DOMAIN,"account-1","rule:account-active"),
  mk_constraint("balance-updated",ConstraintKind.POSTCONDITION,"account-1","rule:balance-updated"),
  mk_constraint("domain-rule",ConstraintKind.DOMAIN,"account-1","banking.balance-update.v1"))
 return SIRModule("sir:demo:1","LCSE-SIR/0.1.0","sem:1","tenant-a","account-1",4,"acct-id-v1",
  structures,(),cs,ThinkGraph("graph:1",(n,),(),resource_budget_ref="budget:v1",termination_condition_ref="term:v1"),
  (Event("event:1","goal:1","account-1"),),"evidence:snapshot:1",
  (SIRProofObligation("proof:1","IDENTITY","account-1","checker:1","tenant-a",CheckStatus.PASS),),
  (SIRBackendRequirement("software",("cap:structural-op",),(n.operation.operation_id,),("Account",),"budget:v1",False),),
  readbacks,("SRC-001","SRC-002"),(DSL_SCHEMA_SNAPSHOT,))
def typed_postcondition_module():
 n=_typed_postcondition_node()
 output=n.candidate_outputs[0]
 typed=n.readback_contract
 rb=SIRReadbackContract(
  typed.contract_ref,output.ref.structure_id,output.ref.version,
  typed.provider_ref,typed.postcondition_refs,output.ref.identity_contract_ref,
  n.operation.scope_id)
 m=module(node=n,readbacks=(rb,))
 obligations=m.proof_obligations+tuple(
  SIRProofObligation(
   witness.condition_ref,"POSTCONDITION",witness.output_structure_ref,
   typed.verifier_ref,n.operation.scope_id,CheckStatus.PASS)
  for witness in n.postcondition_witnesses)
 return replace(m,proof_obligations=obligations)


RULE_NOW=datetime.now(timezone.utc)
RULE_AUTHORITY=HMACRuleAuthorityVerifier(b"rule-protocol-authority-key-at-least-32-bytes!!","rule-protocol-authority:v1")
class _Refinement:
 def proves_tightening(self,lower,higher,*,now):return CheckStatus.PASS
class _Conflict:
 def compatible(self,left,right,*,now):return CheckStatus.PASS
RULE_REGISTRY=RuleRegistry(authority_verifier=RULE_AUTHORITY,refinement_checker=_Refinement(),
 conflict_checker=_Conflict())
for _level in (RuleLevel.L0,RuleLevel.L1,RuleLevel.L2):
 _rule=RuleRecord("rule:"+_level.value,_level,"core "+_level.value,{"tenant":"tenant-a"},
  "issuer:"+_level.value,"role:"+_level.value,"approval:"+_level.value,"source:"+_level.value,
  "a"*64,"1.0.0",(RULE_NOW-timedelta(minutes=3)).isoformat(),"",RuleConflictPolicy.DENY,(),
  ("source-attestation",),RuleStatus.ACTIVE,"dsl:"+_level.value,"b"*64,"sem:1",
  (RULE_NOW-timedelta(minutes=4)).isoformat())
 _receipt=RULE_AUTHORITY.sign(_rule,action="PUBLISH",issued_at=(RULE_NOW-timedelta(minutes=2)).isoformat(),
  expires_at=(RULE_NOW+timedelta(days=1)).isoformat())
 RULE_REGISTRY.register(_rule,_receipt,now=RULE_NOW)

P_ID_TRUST=HMACPSTrustVerifier(b"p-id-trust-authority-key-at-least-32-bytes!!","p-id-trust:v1")
P_ID_RECEIPT=P_ID_TRUST.sign(receipt_id="p-id-receipt:1",certificate_ref="cert:p-id:1",
 certificate_digest="c"*64,target_structure_ref="account-1",identity_contract_ref="acct-id-v1",
 scope_id="tenant-a",semantic_version="sem:1",evidence_snapshot_ref="evidence:snapshot:1",
 evidence_snapshot_digest="d"*64,checker_ref="checker:p-id:v1",issuer_ref="issuer:p-id:v1",
 issued_at=RULE_NOW.isoformat(),expires_at=(RULE_NOW+timedelta(days=1)).isoformat())
CTX={"protocol_id":"rp:1","protocol_version":"2.2.0","request_id":"req:1","task_id":"task:1",
 "rule_refs":["rule:L0","rule:L1","rule:L2"],"rule_resolver":RULE_REGISTRY,
 "rule_scope_context":{"tenant":"tenant-a"},"now":RULE_NOW,
 "p_id_certificate_ref":"cert:p-id:1","p_id_certificate_digest":"c"*64,
 "p_id_trust_receipt":P_ID_RECEIPT,"p_id_trust_verifier":P_ID_TRUST,"evidence_snapshot_digest":"d"*64,
 "operation_type":"STRUCTURAL_OPERATION","task_goal":"goal:1",
 "evidence_policy":{"minimum_sources":1},"permission_policy":{"mode":"least-privilege"},"risk_policy":{"level":"low"},
 "retry_policy":{"max_attempts":2},"conflict_policy":{"on_conflict":"deny"},"fallback_policy":{"on_unknown":"human"},
 "output_contract":{"target":"account-1"},"audit_policy":{"required":True},"actor_context":{"actor":"agent:1"},
 "capability_request":{"actions":["read"]},"nonce":"nonce:123456789012","issued_at":"2026-12-21T00:00:00Z",
 "expires_at":"2026-12-21T01:00:00Z","idempotency_key":"idem:123"}
def test_sir_validates_full_structural_operation_module():
 m=module();r=validate_sir(m);assert r.valid and len(r.sir_hash)==64
 assert sir_hash(m)==sir_hash(replace(m,structures=tuple(reversed(m.structures)),constraints=tuple(reversed(m.constraints))))
def test_sir_requires_p_exec_when_operation_applicable():
 n=sample();n=replace(n,constraints=replace(n.constraints,execution_applicable=True,execution_constraint_refs=("exec:1",)))
 cs=(mk_constraint("c-id",ConstraintKind.P_ID,"a","r1"),mk_constraint("c-task",ConstraintKind.P_TASK,"g","r2"),
  mk_constraint("account-active",ConstraintKind.DOMAIN,"a","rule:account-active"),
  mk_constraint("balance-updated",ConstraintKind.DOMAIN,"a","rule:balance-updated"),
  mk_constraint("domain-rule",ConstraintKind.DOMAIN,"a","banking.balance-update.v1"))
 assert "SIR_P_EXEC_CONSTRAINT_REQUIRED" in validate_sir(module(n,cs)).issues
def test_side_effect_requires_readback_contract_for_output_version():
 n=sample();fp=replace(n.operation.footprint,side_effect_class=SideEffectClass.IDEMPOTENT,idempotency_scope="tenant-a",idempotency_key_ref="key:1")
 law=replace(n.operation.law_profile,idempotent=True,proof_refs=("proof:idempotent",))
 n=replace(n,operation=replace(n.operation,footprint=fp,law_profile=law))
 assert "SIR_SIDE_EFFECT_REQUIRES_READBACK" in validate_sir(module(n)).issues
 rb=SIRReadbackContract("rb:1","account-1",4,"observer:account",("balance-updated",),"acct-id-v1","tenant-a")
 assert validate_sir(module(n,readbacks=(rb,))).valid
def test_ruleprotocol_compilation_binds_sir_hash_and_constraints():
 m=module();p=compile_rule_protocol_request(m,CTX)
 assert p.sir_hash==validate_sir(m).sir_hash and p.core_constraints==("c-id",) and p.task_constraints==("c-task",)
 assert p.execution_scope==("c-exec",) and validate_protocol_sir_alignment(m,p)==()
 life=create_protocol_lifecycle(p)
 assert life.state is ProtocolState.DRAFT and life.request_hash==protocol_hash(p) and not life.authorization_ref
def test_ruleprotocol_sir_mismatch_is_rejected():
 m=module();p=compile_rule_protocol_request(m,CTX)
 assert "PROTOCOL_SIR_HASH_MISMATCH" in validate_protocol_sir_alignment(m,replace(p,sir_hash="0"*64))
def test_ruleprotocol_context_requires_valid_time_window():
 bad=dict(CTX);bad["expires_at"]=bad["issued_at"]
 with pytest.raises(ValueError,match="TIME_WINDOW_INVALID"):compile_rule_protocol_request(module(),bad)
def test_protocol_state_machine_never_skips_auth_or_readback():
 r=ProtocolLifecycle("rp:1",request_hash="a"*64,sir_hash="b"*64,idempotency_key="idem:1",nonce="nonce:1:long-enough-for-protocol",
  issued_at="2026-12-21T00:00:00Z",expires_at="2027-01-01T00:00:00Z")
 with pytest.raises(ValueError,match="TRANSITION_NOT_ALLOWED"):transition_protocol(r,ProtocolState.AUTHORIZED,authorization_ref="auth:1")
 r=transition_protocol(r,ProtocolState.VALIDATING,now=datetime(2026,12,21,0,0,tzinfo=timezone.utc))
 r=transition_protocol(r,ProtocolState.VALIDATED,validation_ref="cert:1",now=datetime(2026,12,21,0,0,30,tzinfo=timezone.utc))
 r=transition_protocol(r,ProtocolState.AUTH_PENDING,now=datetime(2026,12,21,0,1,tzinfo=timezone.utc))
 with pytest.raises(ValueError,match="AUTHORIZATION_RECEIPT_REQUIRED"):transition_protocol(r,ProtocolState.AUTHORIZED,now=datetime(2026,12,21,0,1,tzinfo=timezone.utc))
 auth_verifier=HMACAuthorizationVerifier(b"protocol-authorization-key-at-least-32-bytes!!","auth:v1")
 auth_receipt=auth_verifier.sign(r,actor_ref="user:1",decision="ALLOW",
  capability_refs=("cap:read-balance",),issued_at="2026-12-21T00:01:00Z",
  expires_at="2026-12-21T00:30:00Z",receipt_id="auth-receipt:1")
 r=transition_protocol(r,ProtocolState.AUTHORIZED,authorization_receipt=auth_receipt,
  authorization_verifier=auth_verifier,now=datetime(2026,12,21,0,1,tzinfo=timezone.utc))
 assert r.authorization_ref=="auth-receipt:1" and len(r.authorization_receipt_digest)==64
 r=transition_protocol(r,ProtocolState.EXECUTION_PENDING,now=datetime(2026,12,21,0,1,tzinfo=timezone.utc))
 execution_verifier=HMACExecutionVerifier(b"protocol-execution-key-at-least-32-bytes-long!!","execution:v1")
 started=execution_verifier.sign(r,execution_ref="exec:1",provider_ref="provider:1",
  provider_request_id="provider-request:1",outcome="STARTED",started_at="2026-12-21T00:01:30Z",
  receipt_id="execution-start:1")
 r=transition_protocol(r,ProtocolState.EXECUTING,execution_receipt=started,
  execution_verifier=execution_verifier,now=datetime(2026,12,21,0,2,tzinfo=timezone.utc))
 completed=execution_verifier.sign(r,execution_ref="exec:1",provider_ref="provider:1",
  provider_request_id="provider-request:1",outcome="SUCCESS",started_at="2026-12-21T00:01:30Z",
  completed_at="2026-12-21T00:03:00Z",receipt_id="execution-result:1")
 r=transition_protocol(r,ProtocolState.EXECUTED_UNVERIFIED,execution_receipt=completed,
  execution_verifier=execution_verifier,now=datetime(2026,12,21,0,3,tzinfo=timezone.utc))
 r=transition_protocol(r,ProtocolState.READBACK_PENDING,now=datetime(2026,12,21,0,3,30,tzinfo=timezone.utc))
 with pytest.raises(ValueError,match="READBACK_RECEIPT_REQUIRED"):
  transition_protocol(r,ProtocolState.VERIFIED_COMMITTED,now=datetime(2026,12,21,0,3,45,tzinfo=timezone.utc))
 readback_verifier=HMACReadbackVerifier(b"protocol-readback-key-at-least-32-bytes-long!!","readback:v1")
 readback=readback_verifier.sign(r,readback_contract_ref="rb-contract:1",target_structure_ref="account:1",
  observed_version=4,observed_state_hash="c"*64,outcome="MATCH",
  observed_at="2026-12-21T00:04:00Z",receipt_id="readback-receipt:1")
 r=transition_protocol(r,ProtocolState.VERIFIED_COMMITTED,readback_receipt=readback,
  readback_verifier=readback_verifier,now=datetime(2026,12,21,0,4,tzinfo=timezone.utc))
 assert r.state is ProtocolState.VERIFIED_COMMITTED and len(r.readback_receipt_digest)==64
 assert len(r.execution_receipt_digest)==64
def test_expired_protocol_cannot_enter_authorization():
 r=ProtocolLifecycle("rp:2",state=ProtocolState.VALIDATED,request_hash="a"*64,sir_hash="b"*64,
  idempotency_key="idem:2",nonce="nonce:2",issued_at="2026-12-19T00:00:00Z",validation_ref="cert:2",expires_at="2026-12-20T00:00:00Z")
 with pytest.raises(ValueError,match="PROTOCOL_EXPIRED"):transition_protocol(r,ProtocolState.AUTH_PENDING,now=datetime(2026,12,21,tzinfo=timezone.utc))
def test_sir_compiler_matches_backend_and_emits_preservation_certificate():
 m=module();profile=BackendCapabilityProfile("backend:software:1","software","1.0","tenant-a",
  ("cap:structural-op",),("set-balance",),("Account",),("budget:v1",),(SideEffectClass.PURE,),False,True)
 artifact=compile_sir_to_protocol(m,CTX,(profile,))
 assert verify_compilation_artifact(m,artifact,(profile,))
 assert artifact.preservation_certificate.sir_hash==artifact.sir_hash
def test_sir_compiler_fails_closed_when_backend_capability_missing():
 m=module();profile=BackendCapabilityProfile("backend:limited","software","1.0","tenant-a",(),(),(),(),(),False,True)
 with pytest.raises(ValueError,match="BACKEND_MATCH_FAILED"):compile_sir_to_protocol(m,CTX,(profile,))

def test_ambiguous_execution_must_reconcile_before_any_retry_or_commit():
 now=datetime.now(timezone.utc)
 started=(now-timedelta(minutes=2)).isoformat()
 completed=(now-timedelta(minutes=1)).isoformat()
 r=ProtocolLifecycle("rp:unknown",state=ProtocolState.EXECUTING,version=7,
  request_hash="a"*64,sir_hash="b"*64,idempotency_key="idem:unknown",nonce="nonce:unknown",
  authorization_ref="auth:1",execution_ref="attempt:1",expires_at="2026-12-22T00:00:00Z")
 verifier=HMACExecutionVerifier(b"protocol-execution-key-at-least-32-bytes-long!!","execution:v1")
 receipt=verifier.sign(r,execution_ref="attempt:1",provider_ref="provider:1",
  provider_request_id="request:unknown",outcome="UNKNOWN",started_at=started,
  completed_at=completed,receipt_id="execution-unknown:1")
 r=transition_protocol(r,ProtocolState.EXECUTION_OUTCOME_UNKNOWN,expected_version=7,
  execution_receipt=receipt,execution_verifier=verifier,now=now)
 assert r.version==8
 with pytest.raises(ValueError,match="TRANSITION_NOT_ALLOWED"):
  transition_protocol(r,ProtocolState.EXECUTING,expected_version=8,execution_ref="attempt:2")
 r=transition_protocol(r,ProtocolState.RECONCILIATION_PENDING,expected_version=8,
  reconciliation_ref="provider-observation:1")
 with pytest.raises(ValueError,match="EXECUTION_RECEIPT_REQUIRED"):
  transition_protocol(r,ProtocolState.EXECUTED_UNVERIFIED,expected_version=9)
 success=verifier.sign(r,execution_ref="attempt:1",provider_ref="provider:1",
  provider_request_id="request:reconciled",outcome="SUCCESS",started_at=started,
  completed_at=now.isoformat(),reconciliation_ref="provider-observation:1",
  receipt_id="execution-reconciled:1")
 r=transition_protocol(r,ProtocolState.EXECUTED_UNVERIFIED,expected_version=9,
  reconciliation_ref="provider-observation:1",execution_receipt=success,
  execution_verifier=verifier,now=now)
 assert r.state is ProtocolState.EXECUTED_UNVERIFIED
 r=transition_protocol(r,ProtocolState.READBACK_PENDING,expected_version=10)
 rv=HMACReadbackVerifier(b"protocol-readback-key-at-least-32-bytes-long!!","readback:v1")
 rb=rv.sign(r,readback_contract_ref="rb:1",target_structure_ref="account:1",
  observed_version=4,observed_state_hash="c"*64,outcome="MATCH",
  observed_at=now.isoformat(),receipt_id="readback:1")
 r=transition_protocol(r,ProtocolState.VERIFIED_COMMITTED,expected_version=11,
  readback_receipt=rb,readback_verifier=rv,now=now)
 assert r.state is ProtocolState.VERIFIED_COMMITTED

def test_ambiguous_execution_can_be_marked_failed_only_with_negative_reconciliation():
 now=datetime.now(timezone.utc)
 started=(now-timedelta(minutes=2)).isoformat()
 completed=(now-timedelta(minutes=1)).isoformat()
 r=ProtocolLifecycle("rp:unknown",state=ProtocolState.EXECUTION_OUTCOME_UNKNOWN,version=3,
  request_hash="a"*64,sir_hash="b"*64,idempotency_key="idem:unknown",nonce="nonce:unknown",
  authorization_ref="auth:1",execution_ref="attempt:1")
 r=transition_protocol(r,ProtocolState.RECONCILIATION_PENDING,expected_version=3,
  reconciliation_ref="provider-negative-observation:1")
 with pytest.raises(ValueError,match="EXECUTION_RECEIPT_REQUIRED"):
  transition_protocol(r,ProtocolState.EXECUTION_FAILED,expected_version=4,error_code="NOT_EXECUTED")
 verifier=HMACExecutionVerifier(b"protocol-execution-key-at-least-32-bytes-long!!","execution:v1")
 receipt=verifier.sign(r,execution_ref="attempt:1",provider_ref="provider:1",
  provider_request_id="request:failed",outcome="FAILED",started_at=started,
  completed_at=completed,reconciliation_ref="provider-negative-observation:1",
  receipt_id="execution-failed:1")
 r=transition_protocol(r,ProtocolState.EXECUTION_FAILED,expected_version=4,error_code="NOT_EXECUTED",
  reconciliation_ref="provider-negative-observation:1",execution_receipt=receipt,
  execution_verifier=verifier,now=now)
 assert r.state is ProtocolState.EXECUTION_FAILED

def test_protocol_transition_rejects_stale_version_precondition():
 r=ProtocolLifecycle("rp:cas",version=5)
 with pytest.raises(ValueError,match="STALE_VERSION"):
  transition_protocol(r,ProtocolState.VALIDATING,expected_version=4)

def test_sir_rejects_nmind_when_unified_meta_logic_fails():
 n=sample()
 bad=replace(n,meta_logic=replace(n.meta_logic,operation_validity=CheckStatus.FAIL))
 result=validate_sir(module(bad))
 assert not result.valid
 assert "SIR_NMIND_PRIMARY_NOT_ACCEPTED:nmind-1" in result.issues
 assert "SIR_NMIND_INDEPENDENT_NOT_ACCEPTED:nmind-1" in result.issues

def test_sir_preserves_unknown_and_conflict_as_non_admissible():
 n=sample()
 unknown=replace(n,meta_logic=replace(n.meta_logic,verification=CheckStatus.UNKNOWN))
 conflict=replace(n,meta_logic=replace(n.meta_logic,verification=CheckStatus.CONFLICT))
 assert "SIR_NMIND_PRIMARY_NOT_ACCEPTED:nmind-1" in validate_sir(module(unknown)).issues
 assert "SIR_NMIND_PRIMARY_NOT_ACCEPTED:nmind-1" in validate_sir(module(conflict)).issues

def test_rule_protocol_rejects_nested_capability_credentials():
 m=module();p=compile_rule_protocol_request(m,CTX)
 bad=replace(p,capability_request={"wrapper":{"access_token":"not-a-permit"}})
 assert "RULE_PROTOCOL_MUST_REQUEST_NOT_CARRY_CAPABILITY" in validate_rule_protocol_request(bad)
 with pytest.raises(ValueError,match="MUST_REQUEST_NOT_CARRY_CAPABILITY"):
  create_protocol_lifecycle(bad)

def test_rule_protocol_rejects_manually_constructed_bad_hash_and_sequence():
 m=module();p=compile_rule_protocol_request(m,CTX)
 bad=replace(p,sir_hash="not-a-digest",formal_constraints=("c-id","c-id"))
 issues=validate_rule_protocol_request(bad)
 assert "RULE_PROTOCOL_SIR_HASH_INVALID" in issues
 assert "RULE_PROTOCOL_SEQUENCE_DUPLICATE:formal_constraints" in issues

def test_rule_protocol_request_validator_handles_missing_hash_type_without_crashing():
 p=compile_rule_protocol_request(module(),CTX)
 bad=replace(p,sir_hash=None)
 assert "RULE_PROTOCOL_SIR_HASH_INVALID" in validate_rule_protocol_request(bad)

def test_sir_requires_and_hash_binds_schema_snapshots():
 m=module()
 assert validate_sir(m).valid
 missing=replace(m,schema_snapshots=())
 assert "SIR_SCHEMA_SNAPSHOT_REQUIRED" in validate_sir(missing).issues
 tampered=replace(DSL_SCHEMA_SNAPSHOT,schema_hash="0"*64)
 assert "SIR_SCHEMA_SNAPSHOT_HASH_MISMATCH" in validate_sir(replace(m,schema_snapshots=(tampered,))).issues

def test_sir_retypechecks_formal_constraint_ast_against_frozen_schema():
 m=module()
 ast={"op":"EQ","args":[{"field":"not-in-schema"},{"const":True,"type":"Bool"}]}
 bad=replace(m.constraints[0],formal_expression_ast=ast,formal_expression_hash=canonical_hash(ast))
 result=validate_sir(replace(m,constraints=(bad,*m.constraints[1:])))
 assert "SIR_CONSTRAINT_TYPECHECK_FAILED:c-id" in result.issues

@pytest.mark.parametrize("status,issue",[
 (CheckStatus.FAIL,"SIR_PROOF_OBLIGATION_FAILED:proof:1"),
 (CheckStatus.UNKNOWN,"SIR_PROOF_OBLIGATION_UNRESOLVED:proof:1"),
 (CheckStatus.CONFLICT,"SIR_PROOF_OBLIGATION_CONFLICT:proof:1"),
])
def test_sir_proof_obligations_must_all_pass(status,issue):
 m=module()
 bad=replace(m,proof_obligations=(replace(m.proof_obligations[0],status=status),))
 result=validate_sir(bad)
 assert not result.valid and issue in result.issues

def test_sir_readback_postconditions_must_reference_declared_constraints():
 m=module(readbacks=(SIRReadbackContract("rb:bad","account-1",4,"observer:account",
  ("missing-postcondition",),"acct-id-v1","tenant-a"),))
 assert "SIR_READBACK_POSTCONDITION_REFERENCE_MISSING" in validate_sir(m).issues

def test_sir_event_version_status_and_graph_binding_are_checked():
 m=module()
 bad_event=replace(m.events[0],version=0,think_graph_ref="graph:other")
 result=validate_sir(replace(m,events=(bad_event,)))
 assert "SIR_EVENT_CONTRACT_INVALID" in result.issues
 assert "SIR_EVENT_THINK_GRAPH_REFERENCE_MISMATCH" in result.issues

def test_sir_constraint_semantic_version_must_match_module_semantics():
 m=module()
 bad_constraint=replace(m.constraints[0],semantic_version="sem:other")
 assert "SIR_CONSTRAINT_SEMANTIC_VERSION_MISMATCH" in validate_sir(
  replace(m,constraints=(bad_constraint,*m.constraints[1:]))).issues

def test_protocol_lifecycle_rejects_bool_versions_and_bad_hashes():
 life=create_protocol_lifecycle(compile_rule_protocol_request(module(),CTX))
 with pytest.raises(ValueError,match="STATE_INVALID"):
  transition_protocol(replace(life,version=True),ProtocolState.VALIDATING)
 with pytest.raises(ValueError,match="HASH_INVALID"):
  transition_protocol(replace(life,request_hash="bad"),ProtocolState.VALIDATING)

def test_protocol_active_states_require_valid_issued_and_expiry_window():
 life=create_protocol_lifecycle(compile_rule_protocol_request(module(),CTX))
 malformed=replace(life,state=ProtocolState.VALIDATED,expires_at="not-a-time")
 with pytest.raises(ValueError,match="TIME_WINDOW_INVALID"):
  transition_protocol(malformed,ProtocolState.AUTH_PENDING,
   now=datetime(2026,12,21,0,1,tzinfo=timezone.utc))
 missing=replace(life,state=ProtocolState.VALIDATED,expires_at="")
 with pytest.raises(ValueError,match="EXPIRY_REQUIRED"):
  transition_protocol(missing,ProtocolState.AUTH_PENDING,
   now=datetime(2026,12,21,0,1,tzinfo=timezone.utc))

def test_sir_and_rule_protocol_validators_fail_closed_on_recursive_payloads():
 assert not validate_sir(None).valid
 p=compile_rule_protocol_request(module(),CTX)
 cyclic={}
 cyclic["self"]=cyclic
 bad=replace(p,capability_request=cyclic)
 assert "RULE_PROTOCOL_REQUEST_MALFORMED" in validate_rule_protocol_request(bad)
 context=dict(CTX)
 context["capability_request"]=cyclic
 with pytest.raises(ValueError,match="CONTEXT_MALFORMED"):
  compile_rule_protocol_request(module(),context)

def test_protocol_authorization_requires_signed_bound_allow_receipt():
 verifier=HMACAuthorizationVerifier(b"protocol-authorization-key-at-least-32-bytes!!","auth:v1")
 record=ProtocolLifecycle("rp:auth",state=ProtocolState.AUTH_PENDING,version=4,
  request_hash="a"*64,sir_hash="b"*64,idempotency_key="idem:auth",nonce="nonce:authorization-long",
  issued_at="2026-12-21T00:00:00Z",expires_at="2026-12-21T02:00:00Z")
 now=datetime(2026,12,21,0,30,tzinfo=timezone.utc)
 valid=verifier.sign(record,actor_ref="user:1",decision="ALLOW",capability_refs=("cap:read",),
  issued_at="2026-12-21T00:20:00Z",expires_at="2026-12-21T01:00:00Z",receipt_id="auth:valid")
 forged=replace(valid,signature="0"*64)
 with pytest.raises(ValueError,match="AUTHORIZATION_RECEIPT_INVALID"):
  transition_protocol(record,ProtocolState.AUTHORIZED,authorization_receipt=forged,
   authorization_verifier=verifier,now=now)
 wrong=verifier.sign(replace(record,request_hash="c"*64),actor_ref="user:1",decision="ALLOW",
  capability_refs=(),issued_at="2026-12-21T00:20:00Z",expires_at="2026-12-21T01:00:00Z",receipt_id="auth:wrong")
 with pytest.raises(ValueError,match="AUTHORIZATION_RECEIPT_INVALID"):
  transition_protocol(record,ProtocolState.AUTHORIZED,authorization_receipt=wrong,
   authorization_verifier=verifier,now=now)
 denied=verifier.sign(record,actor_ref="user:1",decision="DENY",capability_refs=(),
  issued_at="2026-12-21T00:20:00Z",expires_at="2026-12-21T01:00:00Z",receipt_id="auth:deny")
 with pytest.raises(ValueError,match="DECISION_MISMATCH"):
  transition_protocol(record,ProtocolState.AUTHORIZED,authorization_receipt=denied,
   authorization_verifier=verifier,now=now)

def test_protocol_verified_commit_rejects_forged_or_mismatched_readback():
 auth_verifier=HMACAuthorizationVerifier(b"protocol-authorization-key-at-least-32-bytes!!","auth:v1")
 readback_verifier=HMACReadbackVerifier(b"protocol-readback-key-at-least-32-bytes-long!!","readback:v1")
 r=ProtocolLifecycle("rp:readback",state=ProtocolState.READBACK_PENDING,version=9,
  request_hash="a"*64,sir_hash="b"*64,idempotency_key="idem:rb",nonce="nonce:readback-long",
  issued_at="2026-12-21T00:00:00Z",expires_at="2026-12-21T02:00:00Z",
  authorization_ref="auth:1",execution_ref="exec:1")
 now=datetime(2026,12,21,0,30,tzinfo=timezone.utc)
 valid=readback_verifier.sign(r,readback_contract_ref="rb-contract:1",target_structure_ref="account:1",
  observed_version=4,observed_state_hash="c"*64,outcome="MATCH",
  observed_at="2026-12-21T00:20:00Z",receipt_id="readback:valid")
 with pytest.raises(ValueError,match="READBACK_RECEIPT_INVALID"):
  transition_protocol(r,ProtocolState.VERIFIED_COMMITTED,
   readback_receipt=replace(valid,signature="0"*64),readback_verifier=readback_verifier)
 mismatch=readback_verifier.sign(replace(r,execution_ref="exec:other"),
  readback_contract_ref="rb-contract:1",target_structure_ref="account:1",observed_version=4,
  observed_state_hash="c"*64,outcome="MATCH",observed_at="2026-12-21T00:20:00Z",receipt_id="readback:other")
 with pytest.raises(ValueError,match="READBACK_RECEIPT_INVALID"):
  transition_protocol(r,ProtocolState.VERIFIED_COMMITTED,readback_receipt=mismatch,
   readback_verifier=readback_verifier,now=now)

def test_compensation_completion_requires_signed_provider_receipt():
 now=datetime.now(timezone.utc)
 record=ProtocolLifecycle("rp:compensate",state=ProtocolState.VERIFICATION_FAILED,version=12,
  request_hash="a"*64,sir_hash="b"*64,idempotency_key="idem:comp",nonce="nonce:compensation",
  authorization_ref="auth:1",execution_ref="exec:1",readback_ref="readback:1")
 record=transition_protocol(record,ProtocolState.COMPENSATION_PENDING,expected_version=12)
 with pytest.raises(ValueError,match="COMPENSATION_RECEIPT_REQUIRED"):
  transition_protocol(record,ProtocolState.COMPENSATED,expected_version=13)
 verifier=HMACCompensationVerifier(b"protocol-compensation-key-at-least-32-bytes!!","compensation:v1")
 receipt=verifier.sign(record,compensation_ref="compensation:1",provider_ref="provider:1",
  provider_request_id="comp-request:1",outcome="SUCCESS",completed_at=now.isoformat(),
  receipt_id="comp-receipt:1")
 record=transition_protocol(record,ProtocolState.COMPENSATED,expected_version=13,
  compensation_receipt=receipt,compensation_verifier=verifier,now=now)
 assert record.state is ProtocolState.COMPENSATED and len(record.compensation_receipt_digest)==64

def test_manual_recovery_after_failed_compensation_requires_signed_failure_receipt():
 now=datetime.now(timezone.utc)
 record=ProtocolLifecycle("rp:manual",state=ProtocolState.VERIFICATION_FAILED,version=12,
  request_hash="a"*64,sir_hash="b"*64,idempotency_key="idem:manual",nonce="nonce:manual-recovery",
  authorization_ref="auth:1",execution_ref="exec:1",readback_ref="readback:1")
 record=transition_protocol(record,ProtocolState.COMPENSATION_PENDING,expected_version=12)
 with pytest.raises(ValueError,match="COMPENSATION_RECEIPT_REQUIRED"):
  transition_protocol(record,ProtocolState.MANUAL_RECOVERY,expected_version=13,
   human_review_ref="review:1",reconciliation_ref="reconcile:1")
 verifier=HMACCompensationVerifier(b"protocol-compensation-key-at-least-32-bytes!!","compensation:v1")
 receipt=verifier.sign(record,compensation_ref="compensation:failed",provider_ref="provider:1",
  provider_request_id="comp-request:failed",outcome="FAILED",completed_at=now.isoformat(),
  receipt_id="comp-receipt:failed")
 record=transition_protocol(record,ProtocolState.MANUAL_RECOVERY,expected_version=13,
  human_review_ref="review:1",reconciliation_ref="reconcile:1",
  compensation_receipt=receipt,compensation_verifier=verifier,now=now)
 assert record.state is ProtocolState.MANUAL_RECOVERY

def test_signed_readback_mismatch_routes_to_verification_failed():
 now=datetime.now(timezone.utc)
 record=ProtocolLifecycle("rp:readback-failed",state=ProtocolState.READBACK_PENDING,version=9,
  request_hash="a"*64,sir_hash="b"*64,idempotency_key="idem:readback-failed",
  nonce="nonce:readback-failed",authorization_ref="auth:1",execution_ref="exec:1")
 verifier=HMACReadbackVerifier(b"protocol-readback-key-at-least-32-bytes-long!!","readback:v1")
 receipt=verifier.sign(record,readback_contract_ref="rb:1",target_structure_ref="account:1",
  observed_version=5,observed_state_hash="d"*64,outcome="MISMATCH",
  observed_at=now.isoformat(),receipt_id="readback:mismatch")
 result=transition_protocol(record,ProtocolState.VERIFICATION_FAILED,error_code="POSTCONDITION_MISMATCH",
  readback_receipt=receipt,readback_verifier=verifier,now=now)
 assert result.state is ProtocolState.VERIFICATION_FAILED
 assert result.readback_ref=="readback:mismatch" and len(result.readback_receipt_digest)==64

def test_full_dsl_to_sir_to_protocol_compiler_pipeline_is_deterministic():
 m=module()
 declaration=DSLConstraintDeclaration("account-active",ConstraintKind.DOMAIN,"account-1",
  "rule:account-active","tenant-a","sem:1","dsl:account-active",DSL_PROGRAM,DSL_SCHEMA)
 profile=BackendCapabilityProfile("backend:software:1","software","1.0","tenant-a",
  ("cap:structural-op",),("set-balance",),("Account",),("budget:v1",),(SideEffectClass.PURE,),False,True)
 first=compile_dsl_to_protocol(m,(declaration,),CTX,(profile,))
 second=compile_dsl_to_protocol(m,(declaration,),CTX,(profile,))
 assert first.pipeline_digest==second.pipeline_digest
 assert [p.pass_id for p in first.passes]==[
  "DSL_PARSE_NORMALIZE_TYPECHECK_LOWER","SIR_TYPE_SCOPE_META_LOGIC_AND_INDEPENDENT_CHECK",
  "SIR_TO_PROTOCOL_BACKEND_AND_SEMANTIC_PRESERVATION","INDEPENDENT_COMPILATION_ARTIFACT_RECHECK"]
 assert verify_compilation_artifact(first.sir,first.compilation,(profile,))


def test_dsl_to_sir_pipeline_rejects_schema_snapshot_drift():
 m=module()
 bad_schema={**DSL_SCHEMA,"fields":{"active":"String"}}
 declaration=DSLConstraintDeclaration("account-active",ConstraintKind.DOMAIN,"account-1",
  "rule:account-active","tenant-a","sem:1","dsl:account-active",DSL_PROGRAM,bad_schema)
 profile=BackendCapabilityProfile("backend:software:1","software","1.0","tenant-a",
  ("cap:structural-op",),("set-balance",),("Account",),("budget:v1",),(SideEffectClass.PURE,),False,True)
 with pytest.raises(ValueError,match="SCHEMA_SNAPSHOT_MISMATCH"):
  compile_dsl_to_protocol(m,(declaration,),CTX,(profile,))


def test_dsl_to_sir_pipeline_rejects_duplicate_constraint_declarations():
 m=module()
 declaration=DSLConstraintDeclaration("account-active",ConstraintKind.DOMAIN,"account-1",
  "rule:account-active","tenant-a","sem:1","dsl:account-active",DSL_PROGRAM,DSL_SCHEMA)
 profile=BackendCapabilityProfile("backend:software:1","software","1.0","tenant-a",
  ("cap:structural-op",),("set-balance",),("Account",),("budget:v1",),(SideEffectClass.PURE,),False,True)
 with pytest.raises(ValueError,match="CONSTRAINT_IDS_INVALID"):
  compile_dsl_to_protocol(m,(declaration,declaration),CTX,(profile,))

def test_rule_protocol_compilation_requires_accepted_trusted_rule_resolution():
 m=module()
 class DeniedResolver:
  def resolve(self,scope,*,now):
   snapshot=RuleSnapshot((),(),tuple(sorted(scope.items())),"a"*64,now.isoformat(),())
   return RuleResolution(RuleResolutionStatus.DENIED,snapshot,(),(),(),(),("RULE_CONFLICT",),False)
 with pytest.raises(ValueError,match="RULE_RESOLUTION_NOT_ACCEPTED"):
  compile_rule_protocol_request(m,dict(CTX,rule_resolver=DeniedResolver()))

def test_rule_protocol_compilation_binds_exact_rule_snapshot_and_selected_refs():
 m=module()
 with pytest.raises(ValueError,match="RULE_SNAPSHOT_HASH_MISMATCH"):
  compile_rule_protocol_request(m,dict(CTX,rule_snapshot_hash="b"*64))
 with pytest.raises(ValueError,match="RULE_REFS_MISMATCH"):
  compile_rule_protocol_request(m,dict(CTX,rule_refs=["rule:other"]))
 class WrongScopeResolver:
  def resolve(self,scope,*,now):
   return RULE_REGISTRY.resolve({"tenant":"tenant-a"},now=now)
 with pytest.raises(ValueError,match="RULE_SNAPSHOT_SCOPE_MISMATCH"):
  compile_rule_protocol_request(m,dict(CTX,rule_scope_context={"tenant":"tenant-b"},
   rule_resolver=WrongScopeResolver()))

def test_rule_protocol_compilation_rejects_missing_rule_resolver():
 with pytest.raises(ValueError,match="TRUSTED_RULE_RESOLVER_REQUIRED"):
  compile_rule_protocol_request(module(),{k:v for k,v in CTX.items() if k!="rule_resolver"})

def test_ruleprotocol_binds_a_valid_p_id_certificate_digest():
    request = compile_rule_protocol_request(module(), CTX)
    assert request.p_id_certificate_digest == CTX["p_id_certificate_digest"]
    assert request.p_id_trust_receipt_ref == P_ID_RECEIPT.receipt_id
    assert request.p_id_trust_receipt_digest == p_id_trust_receipt_digest(P_ID_RECEIPT)
    malformed = replace(request, p_id_certificate_digest="0"*63)
    assert "RULE_PROTOCOL_P_ID_CERTIFICATE_DIGEST_INVALID" in validate_rule_protocol_request(malformed)
    malformed_receipt = replace(request, p_id_trust_receipt_digest="0"*63)
    assert "RULE_PROTOCOL_P_ID_TRUST_RECEIPT_DIGEST_INVALID" in validate_rule_protocol_request(malformed_receipt)
    changed = replace(request, p_id_certificate_digest="d"*64)
    assert protocol_hash(changed) != protocol_hash(request)

def test_ruleprotocol_requires_valid_p_id_trust_receipt_for_exact_identity_and_evidence_scope():
    wrong_scope = replace(P_ID_RECEIPT, scope_id="tenant-b")
    with pytest.raises(ValueError, match="P_ID_TRUST_RECEIPT_INVALID"):
        compile_rule_protocol_request(module(), {**CTX, "p_id_trust_receipt": wrong_scope})
    with pytest.raises(ValueError, match="P_ID_TRUST_CONTEXT_INVALID"):
        compile_rule_protocol_request(module(), {**CTX, "p_id_certificate_digest": "e"*64})

def test_p_id_trust_receipt_can_be_revalidated_after_protocol_compilation():
    sir = module()
    request = compile_rule_protocol_request(sir, CTX)
    assert validate_protocol_p_id_trust_binding(sir, request, P_ID_RECEIPT, P_ID_TRUST,
        evidence_snapshot_digest=CTX["evidence_snapshot_digest"], now=RULE_NOW) == ()
    altered = replace(P_ID_RECEIPT, signature="0"*64)
    issues = validate_protocol_p_id_trust_binding(sir, request, altered, P_ID_TRUST,
        evidence_snapshot_digest=CTX["evidence_snapshot_digest"], now=RULE_NOW)
    assert "PROTOCOL_P_ID_TRUST_RECEIPT_INVALID" in issues


def test_sir_external_operation_refs_are_explicit_and_bound_in_ruleprotocol_22():
    original = module()
    retained = tuple(x for x in original.constraints
        if x.constraint_id not in {"account-active", "balance-updated", "domain-rule"})
    projected = replace(original, constraints=retained)
    assert not validate_sir(projected).valid
    operation = sample().operation
    refs = (
        SIRExternalRuleReference("account-active", SIRExternalRuleReferenceKind.PRECONDITION,
            operation.operation_id, original.scope_id, original.semantic_version),
        SIRExternalRuleReference("balance-updated", SIRExternalRuleReferenceKind.POSTCONDITION,
            operation.operation_id, original.scope_id, original.semantic_version),
        SIRExternalRuleReference("banking.balance-update.v1", SIRExternalRuleReferenceKind.DOMAIN_RULE,
            operation.operation_id, original.scope_id, original.semantic_version),
        SIRExternalRuleReference("balance-updated", SIRExternalRuleReferenceKind.TARGET_CONDITION,
            original.think_graph.nodes[0].target_contract.target_ref, original.scope_id, original.semantic_version),
    )
    refs = tuple(sorted(refs, key=lambda x: (x.kind.value, x.ref, x.source_ref)))
    assert validate_sir(projected, external_rule_refs=refs).valid
    context = dict(CTX, external_rule_refs=refs)
    request = compile_rule_protocol_request(projected, context)
    assert request.protocol_version == "2.2.0"
    assert request.external_rule_refs == refs
    assert "account-active" in request.preconditions
    assert "balance-updated" in request.postconditions

def test_sir_external_target_condition_ref_rejects_structure_identity_as_source():
    original = module()
    wrong_source = SIRExternalRuleReference("balance-updated",
        SIRExternalRuleReferenceKind.TARGET_CONDITION, original.target_structure_ref,
        original.scope_id, original.semantic_version)
    result = validate_sir(original, external_rule_refs=(wrong_source,))
    assert "SIR_EXTERNAL_RULE_REFERENCE_UNUSED_OR_SOURCE_MISMATCH" in result.issues


def test_sir_external_rule_refs_fail_closed_on_scope_or_semantic_version_mismatch():
    original = module()
    operation = sample().operation
    bad = SIRExternalRuleReference("account-active", SIRExternalRuleReferenceKind.PRECONDITION,
        operation.operation_id, "tenant:other", original.semantic_version)
    assert "SIR_EXTERNAL_RULE_REFERENCE_SCOPE_OR_SEMANTIC_VERSION_MISMATCH" in (
        validate_sir(original, external_rule_refs=(bad,)).issues
    )


def test_ruleprotocol_22_json_codec_roundtrips_typed_external_rule_references():
    original = module()
    operation = sample().operation
    refs = (SIRExternalRuleReference("account-active",
        SIRExternalRuleReferenceKind.PRECONDITION, operation.operation_id,
        original.scope_id, original.semantic_version),)
    request = compile_rule_protocol_request(original, dict(CTX, external_rule_refs=refs))
    payload = rule_protocol_request_to_mapping(request)
    assert isinstance(payload["external_rule_refs"], list)
    restored = rule_protocol_request_from_mapping(payload)
    assert restored == request
    assert restored.external_rule_refs == refs

def test_ruleprotocol_22_json_codec_rejects_missing_extra_and_invalid_external_refs():
    request = compile_rule_protocol_request(module(), CTX)
    payload = rule_protocol_request_to_mapping(request)
    missing = dict(payload)
    missing.pop("external_rule_refs")
    with pytest.raises(ValueError, match="FIELDS_MISMATCH"):
        rule_protocol_request_from_mapping(missing)
    extra = dict(payload, unrecognized="value")
    with pytest.raises(ValueError, match="FIELDS_MISMATCH"):
        rule_protocol_request_from_mapping(extra)
    invalid = dict(payload)
    invalid["external_rule_refs"] = [{
        "ref": "condition:1", "kind": "UNKNOWN_KIND", "source_ref": "operation:1",
        "scope_id": request.semantic_scope, "semantic_version": "sem:1",
    }]
    with pytest.raises(ValueError, match="EXTERNAL_REF_INVALID"):
        rule_protocol_request_from_mapping(invalid)


def test_sir_rejects_unused_external_rule_reference_even_with_matching_scope():
    original = module()
    operation = sample().operation
    unused = SIRExternalRuleReference("not-declared", SIRExternalRuleReferenceKind.POSTCONDITION,
        operation.operation_id, original.scope_id, original.semantic_version)
    result = validate_sir(original, external_rule_refs=(unused,))
    assert "SIR_EXTERNAL_RULE_REFERENCE_UNUSED_OR_SOURCE_MISMATCH" in result.issues


def test_rule_protocol_json_schema_has_no_duplicate_object_keys_and_unique_external_refs():
 path=Path(__file__).parents[2]/"schemas"/"rule_protocol.schema.json"
 def reject_duplicates(pairs):
  result={}
  for key,value in pairs:
   if key in result:
    raise ValueError("DUPLICATE_JSON_OBJECT_KEY:"+key)
   result[key]=value
  return result
 schema=json.loads(path.read_text(encoding="utf-8"),object_pairs_hook=reject_duplicates)
 assert schema["$id"]=="urn:lcse:schema:rule-protocol:2.2.0"
 assert schema["properties"]["external_rule_refs"]["uniqueItems"] is True
 assert schema["required"].count("external_rule_refs")==1


def test_all_published_json_schemas_reject_duplicate_object_keys():
 root=Path(__file__).parents[2]/"schemas"
 def reject_duplicates(pairs):
  result={}
  for key,value in pairs:
   if key in result:
    raise ValueError("DUPLICATE_JSON_OBJECT_KEY:"+key)
   result[key]=value
  return result
 for path in sorted(root.glob("*.json")):
  json.loads(path.read_text(encoding="utf-8"),object_pairs_hook=reject_duplicates)



def test_sir_binds_typed_postcondition_witness_to_exact_readback_and_proof_obligation():
 m=typed_postcondition_module()
 result=validate_sir(m)
 assert result.valid, result.issues
 node=m.think_graph.nodes[0]
 assert node.postcondition_contract_required is True
 assert node.readback_contract.contract_ref==m.readback_contracts[0].contract_id


def test_sir_rejects_typed_readback_provider_or_checker_substitution():
 m=typed_postcondition_module()
 bad_readback=replace(m.readback_contracts[0],observation_method_ref="provider:substituted")
 assert "SIR_TYPED_READBACK_CONTRACT_BINDING_MISMATCH" in validate_sir(
  replace(m,readback_contracts=(bad_readback,))
 ).issues
 bad_obligation=replace(
  m.proof_obligations[-1],checker_ref="checker:substituted",
 )
 bad=replace(m,proof_obligations=m.proof_obligations[:-1]+(bad_obligation,))
 assert any(x.startswith("SIR_TYPED_POSTCONDITION_PROOF_OBLIGATION_MISMATCH:")
  for x in validate_sir(bad).issues)


def test_ruleprotocol_output_contract_binds_typed_readback_and_witness_digests():
 m=typed_postcondition_module()
 protocol=compile_rule_protocol_request(m,CTX)
 assert protocol.output_contract["typed_readback_contract_refs"]==(
  m.think_graph.nodes[0].readback_contract.contract_ref,)
 assert protocol.output_contract["typed_postcondition_witness_digests"]==tuple(
  sorted(w.witness_digest for w in m.think_graph.nodes[0].postcondition_witnesses))
 assert protocol.output_contract["result_contract_refs"]==(
  m.think_graph.nodes[0].target_contract.result_contract_ref,)
 assert validate_protocol_sir_alignment(m,protocol)==()
 bad=replace(protocol,output_contract={
  **protocol.output_contract,"typed_readback_contract_refs":(),
 })
 assert "PROTOCOL_SIR_TYPED_POSTCONDITION_BINDING_MISMATCH:typed_readback_contract_refs" in (
  validate_protocol_sir_alignment(m,bad)
 )


def test_ruleprotocol_json_codec_preserves_typed_postcondition_bindings():
 m=typed_postcondition_module()
 protocol=compile_rule_protocol_request(m,CTX)
 decoded=rule_protocol_request_from_mapping(rule_protocol_request_to_mapping(protocol))
 assert decoded.output_contract==protocol.output_contract
 assert validate_protocol_sir_alignment(m,decoded)==()
