from dataclasses import replace
from datetime import datetime,timedelta,timezone

import pytest

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.model import (
    IdentityChangePolicy,OperationCategory,OperationContract,OperationFootprint,
    OperationLawProfile,SideEffectClass,
)
from lcse_nextgen.operations import (
    HMACOperationAuthorityVerifier,OperationDefinitionRecord,OperationRegistry,
    OperationResolutionStatus,OperationLawVerificationReceipt,
    OperationLawVerificationStatus,operation_definition_body,
)

NOW=datetime.now(timezone.utc)
VERIFIER=HMACOperationAuthorityVerifier(b"operation-authority-key-at-least-32-bytes-long!!","operation-authority:v1")

def make_operation(**changes):
    op=OperationContract("account.update","1.0.0",("Account",),"Account",
        (IdentityChangePolicy.PRESERVE,),("account.exists",),("account.updated",),
        "domain:account.update","tenant-a","effect:account.update","error:account.update",
        "resource:account.update",False,OperationLawProfile(),OperationFootprint(),
        OperationCategory.TRANSFORM)
    return replace(op,**changes)

def make_record(operation=None):
    operation=operation or make_operation()
    return OperationDefinitionRecord(operation,"issuer:operations","role:operation-authority",
        "approval:operation:1","source:operation-spec","a"*64,
        (NOW-timedelta(minutes=2)).isoformat(),(NOW-timedelta(minutes=1)).isoformat(),
        (NOW+timedelta(hours=1)).isoformat())

def sign(record,*,expires=None):
    return VERIFIER.sign(record,action="PUBLISH",issued_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=expires or (NOW+timedelta(hours=1)).isoformat())


def law_receipt(record,status=OperationLawVerificationStatus.VERIFIED):
    refs=tuple(sorted(set(record.operation.law_profile.proof_refs)))
    return OperationLawVerificationReceipt(
        record.operation.operation_id,record.operation.semantic_version,
        record.operation.scope_id,digest(operation_definition_body(record)),
        "checker:operation-law","1.0.0",refs,digest({"verified_proof_refs":list(refs)}),
        NOW.isoformat(),status,())
def test_operation_registry_requires_signed_definition_and_resolves_exact_version_scope():
    registry=OperationRegistry(VERIFIER);record=make_record();receipt=sign(record)
    assert registry.register(record,receipt,now=NOW)
    result=registry.resolve("account.update","1.0.0","tenant-a",now=NOW)
    assert result.status is OperationResolutionStatus.ACCEPTED
    assert result.record.operation==record.operation and len(result.snapshot_digest)==64
    assert registry.resolve("account.update","1.0.0","tenant-b",now=NOW).reason=="OPERATION_SCOPE_MISMATCH"
    assert registry.resolve("account.update","9.9.9","tenant-a",now=NOW).status is OperationResolutionStatus.NOT_FOUND

def test_operation_registry_rejects_forged_receipt_and_immutable_version_rewrite():
    registry=OperationRegistry(VERIFIER);record=make_record();receipt=sign(record)
    with pytest.raises(ValueError,match="ATTESTATION_INVALID"):
        registry.register(record,replace(receipt,signature="0"*64),now=NOW)
    assert registry.register(record,receipt,now=NOW)
    assert not registry.register(record,receipt,now=NOW)
    changed=make_record(replace(record.operation,output_type="Other"))
    with pytest.raises(ValueError,match="IMMUTABLE_VERSION_CONFLICT"):
        registry.register(changed,sign(changed),now=NOW)

def test_operation_registry_requires_proofs_for_declared_algebraic_laws():
    registry=OperationRegistry(VERIFIER)
    record=make_record(make_operation(law_profile=OperationLawProfile(deterministic=True)))
    with pytest.raises(ValueError,match="LAW_PROOF_REQUIRED"):
        registry.register(record,sign(record),now=NOW)

def test_non_pure_operation_requires_idempotency_contract():
    registry=OperationRegistry(VERIFIER)
    footprint=OperationFootprint(side_effect_class=SideEffectClass.NON_COMPENSATABLE)
    record=make_record(make_operation(footprint=footprint))
    with pytest.raises(ValueError,match="SIDE_EFFECT_IDEMPOTENCY_REQUIRED"):
        registry.register(record,sign(record),now=NOW)

def test_reversible_operation_requires_compensation_contract():
    registry=OperationRegistry(VERIFIER)
    record=make_record(make_operation(reversible=True))
    with pytest.raises(ValueError,match="COMPENSATION_REFERENCE_REQUIRED"):
        registry.register(record,sign(record),now=NOW)

def test_operation_registry_rejects_expired_or_not_yet_effective_definitions():
    registry=OperationRegistry(VERIFIER)
    record=make_record()
    expired=sign(record,expires=(NOW+timedelta(seconds=1)).isoformat())
    registry.register(record,expired,now=NOW)
    result=registry.resolve("account.update","1.0.0","tenant-a",
        now=NOW+timedelta(seconds=2))
    assert result.status is OperationResolutionStatus.DENIED
    future=make_record(replace(record.operation,operation_id="account.future"))
    future=replace(future,effective_at=(NOW+timedelta(hours=1)).isoformat(),
        expires_at=(NOW+timedelta(hours=2)).isoformat())
    # Created time remains before effective time; publication receipt is independently valid.
    future_receipt=VERIFIER.sign(future,action="PUBLISH",
        issued_at=(NOW-timedelta(minutes=1)).isoformat(),
        expires_at=(NOW+timedelta(days=1)).isoformat())
    registry.register(future,future_receipt,now=NOW)
    result=registry.resolve("account.future","1.0.0","tenant-a",now=NOW)
    assert result.status is OperationResolutionStatus.UNRESOLVED
    assert result.reason=="OPERATION_NOT_YET_EFFECTIVE"

def test_parallel_safe_operation_requires_deterministic_proof_profile():
    registry=OperationRegistry(VERIFIER)
    record=make_record(make_operation(law_profile=OperationLawProfile(
        parallel_safe=True,proof_refs=("proof:parallel",))))
    with pytest.raises(ValueError,match="PARALLEL_SAFE_REQUIRES_DETERMINISM"):
        registry.register(record,sign(record),now=NOW)

def test_idempotent_effect_requires_idempotent_law_and_compensation_class_requires_reference():
    registry=OperationRegistry(VERIFIER)
    footprint=OperationFootprint(side_effect_class=SideEffectClass.IDEMPOTENT,
        idempotency_scope="tenant",idempotency_key_ref="key:request")
    record=make_record(make_operation(footprint=footprint))
    with pytest.raises(ValueError,match="IDEMPOTENT_EFFECT_REQUIRES_IDEMPOTENT_LAW"):
        registry.register(record,sign(record),now=NOW)
    compensatable=OperationFootprint(side_effect_class=SideEffectClass.COMPENSATABLE,
        idempotency_scope="tenant",idempotency_key_ref="key:request")
    record=make_record(make_operation(footprint=compensatable))
    with pytest.raises(ValueError,match="COMPENSATABLE_EFFECT_REQUIRES_COMPENSATION"):
        registry.register(record,sign(record),now=NOW)



def test_declared_law_proof_references_are_not_trusted_without_independent_verifier():
    record=make_record(make_operation(law_profile=OperationLawProfile(
        deterministic=True,proof_refs=("proof:determinism",))))
    registry=OperationRegistry(VERIFIER)
    registry.register(record,sign(record),now=NOW)
    result=registry.resolve(record.operation.operation_id,
        record.operation.semantic_version,record.operation.scope_id,now=NOW)
    assert result.status is OperationResolutionStatus.UNRESOLVED
    assert result.reason=="OPERATION_LAW_PROOF_VERIFIER_REQUIRED"


def test_operation_law_verifier_must_accept_claimed_laws_before_resolution():
    class RejectLawProofs:
        def verify(self, record, *, now):
            return law_receipt(record,OperationLawVerificationStatus.REJECTED)

    record=make_record(make_operation(law_profile=OperationLawProfile(
        parallel_safe=True,deterministic=True,
        proof_refs=("proof:determinism","proof:parallel-safe"))))
    registry=OperationRegistry(VERIFIER,law_proof_verifier=RejectLawProofs())
    registry.register(record,sign(record),now=NOW)
    result=registry.resolve(record.operation.operation_id,
        record.operation.semantic_version,record.operation.scope_id,now=NOW)
    assert result.status is OperationResolutionStatus.DENIED
    assert result.reason=="OPERATION_LAW_PROOF_REJECTED"


def test_operation_law_verifier_can_authorize_exact_signed_operation_law_claims():
    class AcceptLawProofs:
        def verify(self, record, *, now):
            if set(record.operation.law_profile.proof_refs)=={
                "proof:parallel-safe","proof:determinism"}:
                return law_receipt(record)
            return law_receipt(record,OperationLawVerificationStatus.REJECTED)

    record=make_record(make_operation(law_profile=OperationLawProfile(
        parallel_safe=True,deterministic=True,
        proof_refs=("proof:determinism","proof:parallel-safe"))))
    registry=OperationRegistry(VERIFIER,law_proof_verifier=AcceptLawProofs())
    registry.register(record,sign(record),now=NOW)
    result=registry.resolve(record.operation.operation_id,
        record.operation.semantic_version,record.operation.scope_id,now=NOW)
    assert result.status is OperationResolutionStatus.ACCEPTED



def test_operation_law_receipt_must_bind_definition_digest_and_exact_proof_refs():
    class MismatchedReceiptVerifier:
        def verify(self, record, *, now):
            return replace(law_receipt(record),operation_definition_digest="0"*64)

    record=make_record(make_operation(law_profile=OperationLawProfile(
        parallel_safe=True,deterministic=True,
        proof_refs=("proof:determinism","proof:parallel-safe"))))
    registry=OperationRegistry(VERIFIER,law_proof_verifier=MismatchedReceiptVerifier())
    registry.register(record,sign(record),now=NOW)
    result=registry.resolve(record.operation.operation_id,
        record.operation.semantic_version,record.operation.scope_id,now=NOW)
    assert result.status is OperationResolutionStatus.DENIED
    assert result.reason=="OPERATION_LAW_VERIFICATION_RECEIPT_INVALID"


def test_unresolved_operation_law_receipt_does_not_authorize_graph_planning():
    class UnresolvedVerifier:
        def verify(self, record, *, now):
            return law_receipt(record,OperationLawVerificationStatus.UNRESOLVED)

    record=make_record(make_operation(law_profile=OperationLawProfile(
        parallel_safe=True,deterministic=True,
        proof_refs=("proof:determinism","proof:parallel-safe"))))
    registry=OperationRegistry(VERIFIER,law_proof_verifier=UnresolvedVerifier())
    registry.register(record,sign(record),now=NOW)
    result=registry.resolve(record.operation.operation_id,
        record.operation.semantic_version,record.operation.scope_id,now=NOW)
    assert result.status is OperationResolutionStatus.UNRESOLVED
    assert result.reason=="OPERATION_LAW_PROOF_UNRESOLVED"
    assert result.law_verification.status is OperationLawVerificationStatus.UNRESOLVED
