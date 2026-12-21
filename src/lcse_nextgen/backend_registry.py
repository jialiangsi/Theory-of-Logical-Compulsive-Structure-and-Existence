"""Signed registry for backend capability profiles."""
from __future__ import annotations

from dataclasses import asdict,dataclass
from datetime import datetime,timezone
from enum import Enum
import hashlib
import hmac
import json
from typing import Any,Protocol

from .compiler import BackendCapabilityProfile
from .eag_ps import digest
from .model import SideEffectClass


class BackendResolutionStatus(str,Enum):
    ACCEPTED="ACCEPTED"
    REJECTED="REJECTED"
    UNRESOLVED="UNRESOLVED"


@dataclass(frozen=True)
class BackendProfileRecord:
    profile:BackendCapabilityProfile
    issuer:str
    role:str
    approval_ref:str
    source_ref:str
    source_content_hash:str
    created_at:str
    effective_at:str
    expires_at:str


@dataclass(frozen=True)
class BackendProfilePublicationReceipt:
    profile_digest:str
    issuer:str
    role:str
    approval_ref:str
    action:str
    issued_at:str
    expires_at:str
    verifier_id:str
    signature:str


@dataclass(frozen=True)
class BackendResolution:
    status:BackendResolutionStatus
    profiles:tuple[BackendCapabilityProfile,...]=()
    snapshot_digest:str=""
    issues:tuple[str,...]=()
    unresolved:tuple[str,...]=()


class BackendAuthorityVerifier(Protocol):
    def verify(self,receipt:BackendProfilePublicationReceipt,record:BackendProfileRecord,*,now:datetime)->bool:...


class BackendProfileResolver(Protocol):
    def resolve(self,scope_id:str,*,now:datetime)->BackendResolution:...


def _canonical(value:Any)->str:
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)


def backend_profile_body(profile:BackendCapabilityProfile)->dict[str,Any]:
    body=asdict(profile)
    body["side_effect_classes"]=[x.value for x in profile.side_effect_classes]
    return body


def backend_profile_record_body(record:BackendProfileRecord)->dict[str,Any]:
    return {"profile":backend_profile_body(record.profile),"issuer":record.issuer,"role":record.role,
        "approval_ref":record.approval_ref,"source_ref":record.source_ref,
        "source_content_hash":record.source_content_hash,"created_at":record.created_at,
        "effective_at":record.effective_at,"expires_at":record.expires_at}


def _aware(value:str)->datetime:
    result=datetime.fromisoformat(value.replace("Z","+00:00"))
    if result.tzinfo is None:
        raise ValueError("BACKEND_PROFILE_TIMESTAMP_MUST_BE_AWARE")
    return result.astimezone(timezone.utc)


def _validate_profile(profile:BackendCapabilityProfile)->bool:
    if not isinstance(profile,BackendCapabilityProfile):
        return False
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


class HMACBackendAuthorityVerifier:
    """Reference signer only; production authority keys must be KMS/HSM-managed."""

    def __init__(self,key:bytes,verifier_id:str):
        if not isinstance(key,bytes) or len(key)<32 or not isinstance(verifier_id,str) or not verifier_id.strip():
            raise ValueError("BACKEND_AUTHORITY_KEY_OR_ID_INVALID")
        self._key=key;self.verifier_id=verifier_id

    def sign(self,record:BackendProfileRecord,*,issued_at:str,expires_at:str)->BackendProfilePublicationReceipt:
        body={"profile_digest":digest(backend_profile_record_body(record)),
            "issuer":record.issuer,"role":record.role,"approval_ref":record.approval_ref,
            "action":"PUBLISH","issued_at":issued_at,"expires_at":expires_at,
            "verifier_id":self.verifier_id}
        signature=hmac.new(self._key,_canonical(body).encode("utf-8"),hashlib.sha256).hexdigest()
        return BackendProfilePublicationReceipt(body["profile_digest"],body["issuer"],body["role"],
            body["approval_ref"],body["action"],issued_at,expires_at,self.verifier_id,signature)

    def verify(self,receipt:BackendProfilePublicationReceipt,record:BackendProfileRecord,*,now:datetime)->bool:
        if not isinstance(receipt,BackendProfilePublicationReceipt) or not isinstance(now,datetime) or now.tzinfo is None:
            return False
        if receipt.verifier_id!=self.verifier_id or receipt.action!="PUBLISH":
            return False
        if (receipt.profile_digest,receipt.issuer,receipt.role,receipt.approval_ref)!=(
            digest(backend_profile_record_body(record)),record.issuer,record.role,record.approval_ref):
            return False
        try:
            issued,expires=_aware(receipt.issued_at),_aware(receipt.expires_at)
            current=now.astimezone(timezone.utc)
            if issued<_aware(record.created_at) or issued>current or expires<=current or expires<=issued:
                return False
            body={"profile_digest":receipt.profile_digest,"issuer":receipt.issuer,"role":receipt.role,
                "approval_ref":receipt.approval_ref,"action":receipt.action,"issued_at":receipt.issued_at,
                "expires_at":receipt.expires_at,"verifier_id":receipt.verifier_id}
            expected=hmac.new(self._key,_canonical(body).encode("utf-8"),hashlib.sha256).hexdigest()
            return hmac.compare_digest(expected,receipt.signature)
        except (TypeError,ValueError,AttributeError):
            return False


class BackendRegistry:
    def __init__(self,authority_verifier:BackendAuthorityVerifier):
        self.authority_verifier=authority_verifier
        self._records:dict[tuple[str,str,str],tuple[BackendProfileRecord,BackendProfilePublicationReceipt]]={}

    @staticmethod
    def _validate_record(record:BackendProfileRecord)->None:
        if not isinstance(record,BackendProfileRecord) or not _validate_profile(record.profile):
            raise ValueError("BACKEND_PROFILE_RECORD_INVALID")
        if any(not isinstance(x,str) or not x.strip() for x in (
            record.issuer,record.role,record.approval_ref,record.source_ref,record.created_at,record.effective_at)):
            raise ValueError("BACKEND_PROFILE_AUTHORITY_FIELDS_MISSING")
        if (not isinstance(record.source_content_hash,str) or len(record.source_content_hash)!=64
            or any(x not in "0123456789abcdef" for x in record.source_content_hash)):
            raise ValueError("BACKEND_PROFILE_SOURCE_HASH_INVALID")
        if not isinstance(record.expires_at,str):
            raise ValueError("BACKEND_PROFILE_EXPIRY_INVALID")
        if _aware(record.created_at)>_aware(record.effective_at):
            raise ValueError("BACKEND_PROFILE_EFFECTIVE_WINDOW_INVALID")
        if record.expires_at and _aware(record.expires_at)<=_aware(record.effective_at):
            raise ValueError("BACKEND_PROFILE_EFFECTIVE_WINDOW_INVALID")

    def register(self,record:BackendProfileRecord,receipt:BackendProfilePublicationReceipt,*,now:datetime)->bool:
        if not isinstance(now,datetime) or now.tzinfo is None:
            raise ValueError("BACKEND_PROFILE_REGISTRATION_TIME_INVALID")
        self._validate_record(record)
        if not self.authority_verifier.verify(receipt,record,now=now):
            raise ValueError("BACKEND_PROFILE_PUBLICATION_ATTESTATION_INVALID")
        key=(record.profile.backend_id,record.profile.version,record.profile.scope_id)
        if key in self._records:
            old,old_receipt=self._records[key]
            if (digest(backend_profile_record_body(old))!=digest(backend_profile_record_body(record))
                or old_receipt!=receipt):
                raise ValueError("BACKEND_PROFILE_IMMUTABLE_VERSION_CONFLICT")
            return False
        self._records[key]=(record,receipt)
        return True

    def resolve(self,scope_id:str,*,now:datetime)->BackendResolution:
        if not isinstance(scope_id,str) or not scope_id.strip() or not isinstance(now,datetime) or now.tzinfo is None:
            return BackendResolution(BackendResolutionStatus.REJECTED,issues=("BACKEND_RESOLUTION_INPUT_INVALID",))
        current=now.astimezone(timezone.utc)
        selected=[]
        for record,receipt in self._records.values():
            if record.profile.scope_id!=scope_id:
                continue
            if _aware(record.effective_at)>current or (record.expires_at and _aware(record.expires_at)<=current):
                continue
            if not self.authority_verifier.verify(receipt,record,now=now):
                return BackendResolution(BackendResolutionStatus.REJECTED,issues=(
                    "BACKEND_PROFILE_ATTESTATION_INVALID:"+record.profile.backend_id,))
            selected.append((record,receipt))
        if not selected:
            return BackendResolution(BackendResolutionStatus.UNRESOLVED,unresolved=("BACKEND_PROFILE_NOT_FOUND",))
        selected.sort(key=lambda x:(x[0].profile.backend_id,x[0].profile.version))
        profiles=tuple(x[0].profile for x in selected)
        snapshot_digest=digest([{"profile":backend_profile_record_body(x[0]),
            "receipt":asdict(x[1])} for x in selected])
        return BackendResolution(BackendResolutionStatus.ACCEPTED,profiles,snapshot_digest)
