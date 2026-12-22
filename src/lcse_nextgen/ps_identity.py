"""Bounded, independently checked P(S) identity-lock service.

The service only issues a P_id receipt for a closed local object universe,
a complete frozen finite candidate language, admissible four-valued evidence,
an independently PASSed certificate, and a durable tenant-scoped readback.
It does not claim global/open-world ontology completeness.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import base64
import json
import re
from typing import Any, Mapping, Protocol

from .eag_ps import (
    GenerationStatus, PSCheckStatus, PSStatus, check_ps_certificate_detailed,
    digest, generate_finite_candidates, solve_ps,
)
from .model import FourValue
from .open_domain_scope import OpenDomainScopeSnapshot
from .locality import LocalProofRecord, ProofKind


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def _sha256_ref(value: str, prefix: str) -> bool:
    return (isinstance(value, str) and value.startswith(prefix)
            and len(value) == len(prefix) + 64
            and all(ch in "0123456789abcdef" for ch in value[len(prefix):]))


@dataclass(frozen=True)
class PSReductionProjection:
    """Trusted deterministic projection of a frozen scope/evidence snapshot."""

    projection_ref: str
    tenant_ref: str
    scope_digest: str
    target_structure_ref: str
    identity_contract_ref: str
    candidate_language_ref: str
    candidate_language_version: str
    schema: tuple[tuple[str, str], ...]
    constants: tuple[tuple[str, tuple[Any, ...]], ...]
    generation_manifest_digest: str
    universe: tuple[str, ...]
    target_extension: tuple[str, ...]
    truth_table: tuple[tuple[str, tuple[tuple[str, FourValue], ...]], ...]
    evidence_refs: tuple[str, ...]
    source_evidence_snapshot_digest: str
    scope_evidence_snapshot_digest: str
    rule_snapshot_ref: str
    rule_version: str
    rule_snapshot_digest: str
    candidate_language_complete: bool = True

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        required = (
            self.projection_ref, self.tenant_ref, self.scope_digest,
            self.target_structure_ref, self.identity_contract_ref, self.candidate_language_ref,
            self.candidate_language_version, self.generation_manifest_digest,
            self.source_evidence_snapshot_digest, self.scope_evidence_snapshot_digest,
            self.rule_snapshot_ref, self.rule_version, self.rule_snapshot_digest,
        )
        if any(not isinstance(x, str) or not x.strip() for x in required):
            issues.append("PS_PROJECTION_REQUIRED_BINDING_MISSING")
        for name, value in (
            ("scope", self.scope_digest),
            ("generation", self.generation_manifest_digest),
            ("source_evidence", self.source_evidence_snapshot_digest),
            ("scope_evidence", self.scope_evidence_snapshot_digest),
            ("rule", self.rule_snapshot_digest),
        ):
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
                issues.append("PS_PROJECTION_" + name.upper() + "_DIGEST_INVALID")
        if (not isinstance(self.schema, tuple) or not self.schema
            or len(self.schema) > 256
            or any(not isinstance(x, tuple) or len(x) != 2
                   or not isinstance(x[0], str) or not x[0]
                   or not isinstance(x[1], str) for x in self.schema)
            or tuple(sorted(self.schema)) != self.schema
            or len({x[0] for x in self.schema}) != len(self.schema)):
            issues.append("PS_PROJECTION_SCHEMA_INVALID")
        if (not isinstance(self.constants, tuple)
            or tuple(sorted(self.constants, key=lambda x: x[0] if isinstance(x, tuple) and x else "")) != self.constants
            or any(not isinstance(x, tuple) or len(x) != 2
                   or not isinstance(x[0], str) or not isinstance(x[1], tuple)
                   for x in self.constants)):
            issues.append("PS_PROJECTION_CONSTANTS_INVALID")
        if (not isinstance(self.universe, tuple) or not self.universe
            or tuple(sorted(self.universe)) != self.universe
            or len(self.universe) != len(set(self.universe))
            or any(not isinstance(x, str) or not x for x in self.universe)):
            issues.append("PS_PROJECTION_UNIVERSE_INVALID")
        if (not isinstance(self.target_extension, tuple) or not self.target_extension
            or tuple(sorted(self.target_extension)) != self.target_extension
            or len(self.target_extension) != len(set(self.target_extension))
            or not set(self.target_extension).issubset(set(self.universe))):
            issues.append("PS_PROJECTION_TARGET_EXTENSION_INVALID")
        if (not isinstance(self.evidence_refs, tuple)
            or tuple(sorted(self.evidence_refs)) != self.evidence_refs
            or len(self.evidence_refs) != len(set(self.evidence_refs))
            or any(not isinstance(x, str) or not x for x in self.evidence_refs)):
            issues.append("PS_PROJECTION_EVIDENCE_REFS_INVALID")
        if type(self.candidate_language_complete) is not bool:
            issues.append("PS_PROJECTION_LANGUAGE_COMPLETENESS_FLAG_INVALID")
        if not isinstance(self.truth_table, tuple):
            issues.append("PS_PROJECTION_TRUTH_TABLE_INVALID")
        else:
            candidate_ids = []
            for row in self.truth_table:
                if (not isinstance(row, tuple) or len(row) != 2
                    or not isinstance(row[0], str) or not isinstance(row[1], tuple)):
                    issues.append("PS_PROJECTION_TRUTH_TABLE_INVALID")
                    continue
                candidate_ids.append(row[0])
                objects = tuple(item[0] for item in row[1]
                                if isinstance(item, tuple) and len(item) == 2)
                if (len(objects) != len(row[1]) or tuple(sorted(objects)) != objects
                    or len(objects) != len(set(objects)) or set(objects) != set(self.universe)
                    or any(not isinstance(item[1], FourValue) for item in row[1])):
                    issues.append("PS_PROJECTION_TRUTH_TABLE_ROW_INVALID")
            if len(candidate_ids) != len(set(candidate_ids)) or candidate_ids != sorted(candidate_ids):
                issues.append("PS_PROJECTION_TRUTH_TABLE_CANDIDATES_INVALID")
        return tuple(sorted(set(issues)))

    def truth_table_mapping(self) -> dict[str, dict[str, FourValue]]:
        return {candidate: dict(values) for candidate, values in self.truth_table}

    @property
    def projection_digest(self) -> str:
        body = {
            "projection_ref": self.projection_ref,
            "tenant_ref": self.tenant_ref,
            "scope_digest": self.scope_digest,
            "target_structure_ref": self.target_structure_ref,
            "identity_contract_ref": self.identity_contract_ref,
            "candidate_language_ref": self.candidate_language_ref,
            "candidate_language_version": self.candidate_language_version,
            "schema": self.schema,
            "constants": self.constants,
            "generation_manifest_digest": self.generation_manifest_digest,
            "universe": self.universe,
            "target_extension": self.target_extension,
            "truth_table": [
                (candidate, tuple((obj, value.value) for obj, value in values))
                for candidate, values in self.truth_table
            ],
            "evidence_refs": self.evidence_refs,
            "source_evidence_snapshot_digest": self.source_evidence_snapshot_digest,
            "scope_evidence_snapshot_digest": self.scope_evidence_snapshot_digest,
            "rule_snapshot_ref": self.rule_snapshot_ref,
            "rule_version": self.rule_version,
            "rule_snapshot_digest": self.rule_snapshot_digest,
            "candidate_language_complete": self.candidate_language_complete,
        }
        return digest(body)


class PSReductionProjector(Protocol):
    def project(
        self, scope: OpenDomainScopeSnapshot, evidence_snapshot: Any,
        *, target_structure_ref: str, generation: Any, now: datetime,
    ) -> PSReductionProjection: ...

    def verify(
        self, projection: PSReductionProjection, scope: OpenDomainScopeSnapshot,
        evidence_snapshot: Any, *, target_structure_ref: str, generation: Any, now: datetime,
    ) -> bool: ...

    def verify_integrity(self) -> bool: ...
    def tenant_context(self) -> str: ...


@dataclass(frozen=True)
class PSIdentityReceiptV2:
    tenant_ref: str
    target_structure_ref: str
    identity_contract_ref: str
    scope_id: str
    scope_digest: str
    anchor_ref: str
    semantic_version: str
    logic_layer_ref: str
    precision_ref: str
    limiting_standard_ref: str
    application_range_ref: str
    time_window_ref: str
    rank_ref: str
    candidate_language_ref: str
    candidate_language_version: str
    candidate_language_digest: str
    candidate_language_complete: str
    generation_manifest_digest: str
    projection_digest: str
    source_evidence_snapshot_digest: str
    scope_evidence_snapshot_digest: str
    rule_snapshot_ref: str
    rule_version: str
    rule_snapshot_digest: str
    certificate_ref: str
    certificate_digest: str
    checker_ref: str
    checker_version: str
    issuer_ref: str
    issued_at: str
    expires_at: str
    verifier_id: str
    signature: str

    def body(self) -> dict[str, str]:
        return {
            key: value for key, value in asdict(self).items()
            if key != "signature"
        }

    @property
    def receipt_ref(self) -> str:
        return "p-id-receipt-sha256:" + digest(self.body())

    def validate(self) -> tuple[str, ...]:
        issues = []
        for key, value in self.body().items():
            if not isinstance(value, str) or not value.strip():
                issues.append("P_ID_RECEIPT_REQUIRED_FIELD_INVALID:" + key)
        for key in (
            "scope_digest", "candidate_language_digest", "generation_manifest_digest",
            "projection_digest", "source_evidence_snapshot_digest",
            "scope_evidence_snapshot_digest", "rule_snapshot_digest", "certificate_digest",
        ):
            if not re.fullmatch(r"[0-9a-f]{64}", getattr(self, key, "")):
                issues.append("P_ID_RECEIPT_DIGEST_INVALID:" + key)
        if self.candidate_language_complete not in {"true", "false"}:
            issues.append("P_ID_RECEIPT_LANGUAGE_COMPLETENESS_FLAG_INVALID")
        if (not _sha256_ref(self.certificate_ref, "ps-certificate-sha256:")
            or self.certificate_ref != "ps-certificate-sha256:" + self.certificate_digest):
            issues.append("P_ID_RECEIPT_CERTIFICATE_REF_INVALID")
        try:
            issued = datetime.fromisoformat(self.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            if issued.tzinfo is None or expires.tzinfo is None or expires <= issued:
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            issues.append("P_ID_RECEIPT_TIME_WINDOW_INVALID")
        if not isinstance(self.signature, str) or not re.fullmatch(r"[A-Za-z0-9_-]{86}", self.signature):
            issues.append("P_ID_RECEIPT_SIGNATURE_INVALID")
        return tuple(sorted(set(issues)))


class PSIdentityReceiptSigner(Protocol):
    verifier_id: str
    issuer_ref: str
    checker_ref: str

    def sign(self, body: Mapping[str, str]) -> PSIdentityReceiptV2: ...


class PSIdentityReceiptVerifier(Protocol):
    def verify(
        self, receipt: PSIdentityReceiptV2, expected: Mapping[str, str], *, now: datetime,
    ) -> bool: ...


class Ed25519PSIdentityReceiptSigner:
    """Signer adapter; private key may be backed by an HSM/KMS implementation."""

    def __init__(self, signing_key: Any, verifier_id: str, *, issuer_ref: str, checker_ref: str):
        if not callable(getattr(signing_key, "sign", None)):
            raise ValueError("P_ID_V2_SIGNING_KEY_INVALID")
        if not isinstance(verifier_id, str) or not verifier_id.startswith("ed25519:"):
            raise ValueError("P_ID_V2_VERIFIER_ID_INVALID")
        if not isinstance(issuer_ref, str) or not issuer_ref.strip():
            raise ValueError("P_ID_V2_ISSUER_REF_REQUIRED")
        if not isinstance(checker_ref, str) or not checker_ref.strip():
            raise ValueError("P_ID_V2_CHECKER_REF_REQUIRED")
        self.signing_key = signing_key
        self.verifier_id = verifier_id
        self.issuer_ref = issuer_ref
        self.checker_ref = checker_ref

    def sign(self, body: Mapping[str, str]) -> PSIdentityReceiptV2:
        if not isinstance(body, Mapping):
            raise ValueError("P_ID_V2_RECEIPT_BODY_INVALID")
        required = {field for field in PSIdentityReceiptV2.__dataclass_fields__ if field not in {"signature", "verifier_id", "issuer_ref", "checker_ref"}}
        if set(body) != required:
            raise ValueError("P_ID_V2_RECEIPT_BODY_FIELDS_INVALID")
        values = dict(body)
        values.update({
            "verifier_id": self.verifier_id,
            "issuer_ref": self.issuer_ref,
            "checker_ref": self.checker_ref,
            "signature": "",
        })
        unsigned = PSIdentityReceiptV2(**values)
        if unsigned.validate() and tuple(x for x in unsigned.validate() if not x.endswith("SIGNATURE_INVALID")):
            raise ValueError("P_ID_V2_RECEIPT_BODY_INVALID|" + "|".join(unsigned.validate()))
        payload = _canonical(unsigned.body()).encode("utf-8")
        try:
            signature = self.signing_key.sign(payload)
        except Exception:
            raise RuntimeError("P_ID_V2_SIGNING_FAILED") from None
        if not isinstance(signature, bytes) or len(signature) != 64:
            raise RuntimeError("P_ID_V2_SIGNER_SIGNATURE_INVALID")
        encoded = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
        signed = PSIdentityReceiptV2(**{**values, "signature": encoded})
        if signed.validate():
            raise ValueError("P_ID_V2_SIGNED_RECEIPT_INVALID")
        return signed


class Ed25519PSIdentityReceiptVerifier:
    def __init__(self, verification_key: Any, verifier_id: str, *, issuer_ref: str, checker_ref: str):
        if not callable(getattr(verification_key, "verify", None)):
            raise ValueError("P_ID_V2_VERIFICATION_KEY_INVALID")
        self.verification_key = verification_key
        self.verifier_id = verifier_id
        self.issuer_ref = issuer_ref
        self.checker_ref = checker_ref

    def verify(
        self, receipt: PSIdentityReceiptV2, expected: Mapping[str, str], *, now: datetime,
    ) -> bool:
        if (not isinstance(receipt, PSIdentityReceiptV2) or receipt.validate()
            or not isinstance(now, datetime) or now.tzinfo is None
            or receipt.verifier_id != self.verifier_id
            or receipt.issuer_ref != self.issuer_ref
            or receipt.checker_ref != self.checker_ref
            or not isinstance(expected, Mapping)):
            return False
        body = receipt.body()
        if any(body.get(key) != value for key, value in expected.items()):
            return False
        try:
            issued = datetime.fromisoformat(receipt.issued_at.replace("Z", "+00:00"))
            expires = datetime.fromisoformat(receipt.expires_at.replace("Z", "+00:00"))
            instant = now.astimezone(timezone.utc)
            if issued.tzinfo is None or expires.tzinfo is None or issued > instant or expires <= instant:
                return False
            signature = base64.urlsafe_b64decode(receipt.signature + "==")
            self.verification_key.verify(signature, _canonical(body).encode("utf-8"))
            return True
        except Exception:
            return False


@dataclass(frozen=True)
class PSIdentityRecord:
    tenant_ref: str
    receipt: PSIdentityReceiptV2
    certificate_payload: Mapping[str, Any]
    projection_digest: str
    created_at: str

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not isinstance(self.receipt, PSIdentityReceiptV2):
            return ("P_ID_RECORD_RECEIPT_INVALID",)
        issues.extend(self.receipt.validate())
        if self.tenant_ref != self.receipt.tenant_ref:
            issues.append("P_ID_RECORD_TENANT_MISMATCH")
        if not isinstance(self.certificate_payload, Mapping):
            issues.append("P_ID_RECORD_CERTIFICATE_INVALID")
        elif digest(self.certificate_payload) != self.receipt.certificate_digest:
            issues.append("P_ID_RECORD_CERTIFICATE_DIGEST_MISMATCH")
        if self.projection_digest != self.receipt.projection_digest:
            issues.append("P_ID_RECORD_PROJECTION_DIGEST_MISMATCH")
        if not isinstance(self.created_at, str) or not self.created_at.strip():
            issues.append("P_ID_RECORD_CREATED_AT_INVALID")
        return tuple(sorted(set(issues)))


class PSIdentityRecordStore(Protocol):
    def tenant_context(self) -> str: ...
    def put(self, record: PSIdentityRecord, *, now: datetime | None = None) -> PSIdentityRecord: ...
    def get(self, receipt_ref: str) -> PSIdentityRecord | None: ...
    def verify_integrity(self) -> bool: ...


class PSIdentityLockStatus(str):
    LOCKED_WITHIN_SCOPE = "LOCKED_WITHIN_SCOPE"
    BOUNDED_ONLY = "BOUNDED_ONLY"
    INCONCLUSIVE = "INCONCLUSIVE"
    REJECTED = "REJECTED"
    NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE = "NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE"


@dataclass(frozen=True)
class PSIdentityReductionResult:
    status: str
    scope_digest: str
    target_structure_ref: str
    issues: tuple[str, ...] = ()
    ps_status: str = ""
    checker_status: str = ""
    certificate_ref: str = ""
    receipt_ref: str = ""
    receipt: PSIdentityReceiptV2 | None = None
    proof_record: LocalProofRecord | None = None

    @property
    def locked(self) -> bool:
        return (
            self.status == PSIdentityLockStatus.LOCKED_WITHIN_SCOPE
            and self.receipt is not None and self.proof_record is not None
        )


class PSIdentityReductionService:
    """Issue a P_id lock only after evidence projection, EAG-PS and durable readback."""

    def __init__(
        self, *, projector: PSReductionProjector, signer: PSIdentityReceiptSigner,
        receipt_verifier: PSIdentityReceiptVerifier, record_store: PSIdentityRecordStore,
        checker_version: str, max_candidate_nodes: int = 10000,
        max_search_combinations: int = 100000, receipt_ttl: timedelta = timedelta(hours=1),
    ):
        for dependency, methods, label in (
            (projector, ("project", "verify", "verify_integrity", "tenant_context"), "PROJECTOR"),
            (signer, ("sign",), "SIGNER"),
            (receipt_verifier, ("verify",), "RECEIPT_VERIFIER"),
            (record_store, ("put", "get", "verify_integrity", "tenant_context"), "RECORD_STORE"),
        ):
            if any(not callable(getattr(dependency, method, None)) for method in methods):
                raise ValueError("P_ID_" + label + "_DEPENDENCY_INVALID")
        if not isinstance(checker_version, str) or not checker_version.strip():
            raise ValueError("P_ID_CHECKER_VERSION_REQUIRED")
        if type(max_candidate_nodes) is not int or not 1 <= max_candidate_nodes <= 10000:
            raise ValueError("P_ID_CANDIDATE_NODE_BUDGET_INVALID")
        if type(max_search_combinations) is not int or not 1 <= max_search_combinations <= 100000:
            raise ValueError("P_ID_SEARCH_BUDGET_INVALID")
        if not isinstance(receipt_ttl, timedelta) or not timedelta(seconds=1) <= receipt_ttl <= timedelta(days=30):
            raise ValueError("P_ID_RECEIPT_TTL_INVALID")
        self.projector = projector
        self.signer = signer
        self.receipt_verifier = receipt_verifier
        self.record_store = record_store
        self.checker_version = checker_version
        self.max_candidate_nodes = max_candidate_nodes
        self.max_search_combinations = max_search_combinations
        self.receipt_ttl = receipt_ttl

    def reduce(
        self, scope: OpenDomainScopeSnapshot, evidence_snapshot: Any, *,
        target_structure_ref: str | None = None, now: datetime | None = None,
    ) -> PSIdentityReductionResult:
        instant = now or datetime.now(timezone.utc)
        target_ref = (
            target_structure_ref or getattr(scope, "target_ref", "")
            if isinstance(scope, OpenDomainScopeSnapshot) else ""
        )
        scope_digest = ""
        issues: list[str] = []

        def result(status: str, *, ps_status: str = "", checker_status: str = "",
                   certificate_ref: str = "", receipt_ref: str = "",
                   receipt: PSIdentityReceiptV2 | None = None,
                   proof_record: LocalProofRecord | None = None) -> PSIdentityReductionResult:
            return PSIdentityReductionResult(
                status, scope_digest, target_ref, tuple(sorted(set(issues))),
                ps_status, checker_status, certificate_ref, receipt_ref, receipt, proof_record,
            )

        if not isinstance(instant, datetime) or instant.tzinfo is None:
            issues.append("P_ID_NOW_MUST_BE_TIMEZONE_AWARE")
            return result(PSIdentityLockStatus.REJECTED)
        if not isinstance(scope, OpenDomainScopeSnapshot) or scope.validate():
            issues.extend(scope.validate() if isinstance(scope, OpenDomainScopeSnapshot) else ("P_ID_SCOPE_INVALID",))
            return result(PSIdentityLockStatus.REJECTED)
        scope_digest = scope.scope_digest
        structural_refs = (
            scope.logic_layer_ref, scope.limiting_standard_ref,
            scope.application_range_ref, scope.time_window_ref, scope.rank_ref,
        )
        if any(not isinstance(x, str) or not x.strip() for x in structural_refs):
            issues.append("P_ID_STRUCTURAL_SCOPE_PARAMETERS_REQUIRED")
            return result(PSIdentityLockStatus.INCONCLUSIVE)
        if target_ref not in {item.object_ref for item in scope.object_domain.entries}:
            issues.append("P_ID_TARGET_OUTSIDE_OBJECT_DOMAIN")
            return result(PSIdentityLockStatus.REJECTED)
        if scope.identity_lock_required and target_ref not in (
            scope.identity_target_refs or (scope.target_ref,)
        ):
            issues.append("P_ID_TARGET_NOT_DECLARED_IN_SCOPE")
            return result(PSIdentityLockStatus.REJECTED)
        if not scope.object_domain.is_closed_proven:
            issues.append("P_ID_LOCAL_OBJECT_UNIVERSE_NOT_CLOSED_PROVEN")
            return result(PSIdentityLockStatus.INCONCLUSIVE)
        tenant = scope.tenant_ref
        if (self.projector.tenant_context() != tenant
            or self.record_store.tenant_context() != tenant):
            issues.append("P_ID_TENANT_CONTEXT_MISMATCH")
            return result(PSIdentityLockStatus.REJECTED)
        if self.projector.verify_integrity() is not True or self.record_store.verify_integrity() is not True:
            issues.append("P_ID_DEPENDENCY_INTEGRITY_FAILED")
            return result(PSIdentityLockStatus.REJECTED)
        if (not isinstance(getattr(evidence_snapshot, "snapshot_digest", None), str)
            or not re.fullmatch(r"[0-9a-f]{64}", evidence_snapshot.snapshot_digest)
            or getattr(evidence_snapshot, "tenant_ref", tenant) != tenant):
            issues.append("P_ID_SOURCE_EVIDENCE_SNAPSHOT_INVALID")
            return result(PSIdentityLockStatus.REJECTED)
        try:
            from .eag_ps import generate_finite_candidates, mark_generation_incomplete
            projection = self.projector.project(
                scope, evidence_snapshot, target_structure_ref=target_ref,
                generation=None, now=instant,
            )
            if not isinstance(projection, PSReductionProjection) or projection.validate():
                issues.extend(projection.validate() if isinstance(projection, PSReductionProjection)
                              else ("P_ID_PROJECTION_TYPE_INVALID",))
                return result(PSIdentityLockStatus.REJECTED)
            generation = generate_finite_candidates(
                dict(projection.schema), dict(projection.constants),
                max_nodes=self.max_candidate_nodes,
                generator=projection.candidate_language_ref,
                generator_version=projection.candidate_language_version,
            )
            if not projection.candidate_language_complete:
                generation = mark_generation_incomplete(
                    generation, reason="declared-language-incomplete",
                )
            if projection.generation_manifest_digest != generation.manifest.manifest_hash:
                issues.append("P_ID_GENERATION_MANIFEST_BINDING_MISMATCH")
                return result(PSIdentityLockStatus.REJECTED)
            if (projection.tenant_ref != tenant or projection.scope_digest != scope_digest
                or projection.target_structure_ref != target_ref
                or (target_ref == scope.target_ref
                    and projection.identity_contract_ref != scope.target_contract_ref)
                or projection.source_evidence_snapshot_digest != evidence_snapshot.snapshot_digest
                or projection.scope_evidence_snapshot_digest != scope.evidence_domain.snapshot_digest
                or projection.rule_snapshot_ref != scope.rule_snapshot_ref
                or projection.rule_version != scope.rule_version
                or projection.rule_snapshot_digest != dict(scope.parameter_digests).get("rule_snapshot")
                or set(projection.universe) != {item.object_ref for item in scope.object_domain.entries}
                or not set(projection.evidence_refs).issubset(
                    {item.evidence_ref for item in scope.evidence_domain.entries}
                )):
                issues.append("P_ID_PROJECTION_SCOPE_OR_SNAPSHOT_BINDING_MISMATCH")
                return result(PSIdentityLockStatus.REJECTED)
            if self.projector.verify(
                projection, scope, evidence_snapshot, target_structure_ref=target_ref,
                generation=generation, now=instant,
            ) is not True:
                issues.append("P_ID_PROJECTION_PROVENANCE_VERIFICATION_FAILED")
                return result(PSIdentityLockStatus.REJECTED)
            table = projection.truth_table_mapping()
            solved = solve_ps(
                generation, universe=projection.universe,
                target=projection.target_extension, truth_table=table,
                anchor_ref=scope.anchor_ref, scope_ref=scope_digest,
                evidence_refs=projection.evidence_refs,
                precision=scope.semantic_domain.precision_ref,
                max_search_combinations=self.max_search_combinations,
            )
            if solved.status is PSStatus.SEARCH_BUDGET_EXCEEDED:
                issues.append("P_ID_SOLVER_RESOURCE_LIMIT")
                return result(PSIdentityLockStatus.INCONCLUSIVE, ps_status=solved.status.value)
            if solved.status in {PSStatus.INSUFFICIENT_EVIDENCE, PSStatus.EVIDENCE_CONFLICT}:
                issues.append("P_ID_EVIDENCE_NOT_DECISIONAL:" + solved.status.value)
                return result(PSIdentityLockStatus.INCONCLUSIVE, ps_status=solved.status.value)
            if solved.status is PSStatus.NOT_FINITE_DEFINABLE_IN_LANGUAGE:
                issues.append("P_ID_NO_REPRESENTATION_IN_DECLARED_FINITE_LANGUAGE")
                return result(PSIdentityLockStatus.NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE,
                              ps_status=solved.status.value)
            if solved.status is not PSStatus.CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE:
                issues.append("P_ID_CANDIDATE_LANGUAGE_OR_GENERATION_INCOMPLETE")
                return result(PSIdentityLockStatus.BOUNDED_ONLY, ps_status=solved.status.value)
            checked = check_ps_certificate_detailed(
                solved.certificate, generation=generation,
                universe=projection.universe, target=projection.target_extension,
                truth_table=table, anchor_ref=scope.anchor_ref, scope_ref=scope_digest,
                evidence_refs=projection.evidence_refs,
                precision=scope.semantic_domain.precision_ref,
                max_search_combinations=self.max_search_combinations,
            )
            if checked.status is not PSCheckStatus.PASS:
                issues.extend(checked.issues or ("P_ID_INDEPENDENT_CHECKER_NOT_PASS",))
                status = (PSIdentityLockStatus.INCONCLUSIVE
                          if checked.status is not PSCheckStatus.FAIL
                          else PSIdentityLockStatus.REJECTED)
                return result(status, ps_status=solved.status.value,
                              checker_status=checked.status.value)
            certificate_digest = digest(solved.certificate)
            certificate_ref = "ps-certificate-sha256:" + certificate_digest
            language_digest = digest({
                "language_ref": projection.candidate_language_ref,
                "language_version": projection.candidate_language_version,
                "manifest_digest": generation.manifest.manifest_hash,
                "grammar_version": generation.manifest.grammar_version,
                "complete": projection.candidate_language_complete,
            })
            issued_at = instant.astimezone(timezone.utc).isoformat()
            expires_at = (instant.astimezone(timezone.utc) + self.receipt_ttl).isoformat()
            body = {
                "tenant_ref": tenant,
                "target_structure_ref": target_ref,
                "identity_contract_ref": projection.identity_contract_ref,
                "scope_id": scope.scope_id,
                "scope_digest": scope_digest,
                "anchor_ref": scope.anchor_ref,
                "semantic_version": scope.semantic_domain.semantic_version,
                "logic_layer_ref": scope.logic_layer_ref,
                "precision_ref": scope.semantic_domain.precision_ref,
                "limiting_standard_ref": scope.limiting_standard_ref,
                "application_range_ref": scope.application_range_ref,
                "time_window_ref": scope.time_window_ref,
                "rank_ref": scope.rank_ref,
                "candidate_language_ref": projection.candidate_language_ref,
                "candidate_language_version": projection.candidate_language_version,
                "candidate_language_digest": language_digest,
                "candidate_language_complete": str(projection.candidate_language_complete).lower(),
                "generation_manifest_digest": generation.manifest.manifest_hash,
                "projection_digest": projection.projection_digest,
                "source_evidence_snapshot_digest": projection.source_evidence_snapshot_digest,
                "scope_evidence_snapshot_digest": projection.scope_evidence_snapshot_digest,
                "rule_snapshot_ref": projection.rule_snapshot_ref,
                "rule_version": projection.rule_version,
                "rule_snapshot_digest": projection.rule_snapshot_digest,
                "certificate_ref": certificate_ref,
                "certificate_digest": certificate_digest,
                "checker_version": self.checker_version,
                "issued_at": issued_at,
                "expires_at": expires_at,
            }
            receipt = self.signer.sign(body)
            expected = {
                **body,
                "checker_ref": self.signer.checker_ref,
                "issuer_ref": self.signer.issuer_ref,
                "verifier_id": self.signer.verifier_id,
            }
            if (not isinstance(receipt, PSIdentityReceiptV2)
                or receipt.validate()
                or not self.receipt_verifier.verify(receipt, expected, now=instant)):
                issues.append("P_ID_RECEIPT_SIGNATURE_OR_BINDING_INVALID")
                return result(PSIdentityLockStatus.REJECTED, ps_status=solved.status.value,
                              checker_status=checked.status.value, certificate_ref=certificate_ref)
            proof_record = LocalProofRecord(
                proof_ref="proof:p-id:" + receipt.receipt_ref.rsplit(":", 1)[-1],
                scope=scope.to_local_scope(),
                proof_kind=ProofKind.STRUCTURAL_IDENTITY,
                dependency_refs=(), evidence_refs=projection.evidence_refs,
                assumption_refs=(), certificate_digest=certificate_digest,
                checker_version=self.checker_version, instance_ref=target_ref,
            )
            if proof_record.validate():
                issues.extend(proof_record.validate())
                return result(PSIdentityLockStatus.REJECTED, ps_status=solved.status.value,
                              checker_status=checked.status.value, certificate_ref=certificate_ref,
                              receipt_ref=receipt.receipt_ref, receipt=receipt)
            record = PSIdentityRecord(
                tenant, receipt, dict(solved.certificate), projection.projection_digest,
                issued_at,
            )
            if record.validate():
                issues.extend(record.validate())
                return result(PSIdentityLockStatus.REJECTED, ps_status=solved.status.value,
                              checker_status=checked.status.value, certificate_ref=certificate_ref)
            self.record_store.put(record, now=instant)
            stored = self.record_store.get(receipt.receipt_ref)
            if (stored != record or not isinstance(stored, PSIdentityRecord)
                or stored.validate()
                or self.record_store.verify_integrity() is not True
                or not self.receipt_verifier.verify(stored.receipt, expected, now=instant)):
                issues.append("P_ID_RECEIPT_DURABLE_READBACK_FAILED")
                return result(PSIdentityLockStatus.REJECTED, ps_status=solved.status.value,
                              checker_status=checked.status.value, certificate_ref=certificate_ref,
                              receipt_ref=receipt.receipt_ref)
            return result(
                PSIdentityLockStatus.LOCKED_WITHIN_SCOPE,
                ps_status=solved.status.value, checker_status=checked.status.value,
                certificate_ref=certificate_ref, receipt_ref=receipt.receipt_ref,
                receipt=receipt, proof_record=proof_record,
            )
        except (TypeError, ValueError, KeyError, AttributeError, OverflowError) as exc:
            issues.append("P_ID_REDUCTION_FAILED:" + str(exc)[:256])
            return result(PSIdentityLockStatus.REJECTED)
