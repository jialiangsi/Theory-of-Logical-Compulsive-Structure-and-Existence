"""Manifest-bound local application closure.

The manifest is the trusted task plan. Caller-supplied obligation lists cannot
prove their own completeness: the exact canonical obligation set must match the
frozen manifest before the legacy evaluator is allowed to decide closure.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable, Iterable

from .application_closure import (
    ApplicationClosureStatus,
    ClosureObligation,
    ClosureDimension,
    LocalApplicationClosureContract,
    LocalApplicationClosureResult,
    ObligationStatus,
    OutsideScopePolicy,
    evaluate_local_application_closure,
)
from .eag_ps import digest


class OutsideScopeDisposition(str, Enum):
    NONE = "NONE"
    REPORTED_OUT_OF_SCOPE = "REPORTED_OUT_OF_SCOPE"
    SCOPE_EXPANSION_REQUESTED = "SCOPE_EXPANSION_REQUESTED"
    REJECTED_OUT_OF_SCOPE = "REJECTED_OUT_OF_SCOPE"


@dataclass(frozen=True)
class TaskObligationDefinition:
    """A planned obligation independent of its eventual execution outcome."""
    obligation_ref: str
    dimension: ClosureDimension
    required: bool
    depends_on: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()
    reason_code: str = ""

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        if not isinstance(self.obligation_ref, str) or not self.obligation_ref.strip():
            issues.append("OBLIGATION_DEFINITION_REF_REQUIRED")
        if not isinstance(self.dimension, ClosureDimension):
            issues.append("OBLIGATION_DEFINITION_DIMENSION_INVALID")
        if type(self.required) is not bool:
            issues.append("OBLIGATION_DEFINITION_REQUIRED_FLAG_INVALID")
        for name, values in (("depends_on", self.depends_on), ("evidence_refs", self.evidence_refs)):
            if (not isinstance(values, tuple)
                    or any(not isinstance(item, str) or not item.strip() for item in values)
                    or len(set(values)) != len(values)
                    or tuple(sorted(values)) != values):
                issues.append("OBLIGATION_DEFINITION_" + name.upper() + "_INVALID")
        if not isinstance(self.reason_code, str):
            issues.append("OBLIGATION_DEFINITION_REASON_CODE_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class TaskObligationManifest:
    manifest_ref: str
    request_ref: str
    scope_id: str
    scope_digest: str
    target_contract_digest: str
    obligations: tuple[TaskObligationDefinition, ...]
    generator_ref: str
    source_bindings: tuple[str, ...] = ()
    version: str = "LCSE-TASK-OBLIGATION-MANIFEST/1.0.0"

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        for field, value in (
            ("manifest_ref", self.manifest_ref),
            ("request_ref", self.request_ref),
            ("scope_id", self.scope_id),
            ("generator_ref", self.generator_ref),
            ("version", self.version),
        ):
            if not isinstance(value, str) or not value.strip():
                issues.append("OBLIGATION_MANIFEST_" + field.upper() + "_REQUIRED")
        for field, value in (
            ("scope_digest", self.scope_digest),
            ("target_contract_digest", self.target_contract_digest),
        ):
            if (not isinstance(value, str) or len(value) != 64
                    or any(ch not in "0123456789abcdef" for ch in value)):
                issues.append("OBLIGATION_MANIFEST_" + field.upper() + "_INVALID")
        if not isinstance(self.obligations, tuple) or not self.obligations:
            issues.append("OBLIGATION_MANIFEST_OBLIGATIONS_REQUIRED")
        else:
            refs = []
            for item in self.obligations:
                if not isinstance(item, TaskObligationDefinition):
                    issues.append("OBLIGATION_MANIFEST_RECORD_TYPE_INVALID")
                    continue
                issues.extend("OBLIGATION_MANIFEST_" + issue for issue in item.validate())
                refs.append(item.obligation_ref)
            if len(refs) != len(set(refs)):
                issues.append("OBLIGATION_MANIFEST_DUPLICATE_REF")
            if refs != sorted(refs):
                issues.append("OBLIGATION_MANIFEST_ORDER_NOT_CANONICAL")
        if (not isinstance(self.source_bindings, tuple)
                or any(not isinstance(x, str) or not x.strip() for x in self.source_bindings)
                or len(set(self.source_bindings)) != len(self.source_bindings)
                or tuple(sorted(self.source_bindings)) != self.source_bindings):
            issues.append("OBLIGATION_MANIFEST_SOURCE_BINDINGS_INVALID")
        return tuple(sorted(set(issues)))

    @property
    def manifest_digest(self) -> str:
        issues = self.validate()
        if issues:
            raise ValueError("|".join(issues))
        return digest({
            "version": self.version,
            "manifest_ref": self.manifest_ref,
            "request_ref": self.request_ref,
            "scope_id": self.scope_id,
            "scope_digest": self.scope_digest,
            "target_contract_digest": self.target_contract_digest,
            "generator_ref": self.generator_ref,
            "source_bindings": self.source_bindings,
            "obligations": [_definition_payload(x) for x in self.obligations],
        })


@dataclass(frozen=True)
class ManifestBoundClosureResult:
    manifest_ref: str
    manifest_digest: str
    obligations_digest: str
    disposition: OutsideScopeDisposition
    closure: LocalApplicationClosureResult

    @property
    def outside_scope_refs(self) -> tuple[str, ...]:
        return self.closure.out_of_scope_refs

    @property
    def result_digest(self) -> str:
        """Bind the manifest, complete obligation set, disposition and closure outcome."""
        return digest({
            "manifest_ref": self.manifest_ref,
            "manifest_digest": self.manifest_digest,
            "obligations_digest": self.obligations_digest,
            "disposition": self.disposition.value,
            "closure_outcome_digest": self.closure.outcome_digest,
            "closure_status": self.closure.status.value,
            "application_closed": self.closure.application_closed,
            "deterministic_closed": self.closure.deterministic_closed,
        })


def _definition_payload(item: TaskObligationDefinition) -> dict:
    return {
        "obligation_ref": item.obligation_ref,
        "dimension": item.dimension.value,
        "required": item.required,
        "depends_on": item.depends_on,
        "evidence_refs": item.evidence_refs,
        "reason_code": item.reason_code,
    }


def _runtime_obligation_payload(item: ClosureObligation) -> dict:
    def enum_value(value):
        return value.value if isinstance(value, Enum) else repr(value)

    def tuple_value(value):
        return value if isinstance(value, tuple) and all(
            isinstance(part, str) for part in value
        ) else repr(value)

    return {
        "obligation_ref": item.obligation_ref if isinstance(item.obligation_ref, str) else repr(item.obligation_ref),
        "dimension": enum_value(item.dimension),
        "required": item.required if type(item.required) is bool else repr(item.required),
        "depends_on": tuple_value(item.depends_on),
        "evidence_refs": tuple_value(item.evidence_refs),
        "reason_code": item.reason_code if isinstance(item.reason_code, str) else repr(item.reason_code),
        "status": enum_value(item.status),
    }


def _obligations_digest(items: Iterable[ClosureObligation]) -> str:
    ordered = sorted(items, key=lambda x: repr(getattr(x, "obligation_ref", None)))
    return digest([_runtime_obligation_payload(x) for x in ordered])


def _runtime_definitions_digest(items: Iterable[ClosureObligation]) -> str:
    return digest([
        _definition_payload(TaskObligationDefinition(
            x.obligation_ref, x.dimension, x.required,
            x.depends_on, x.evidence_refs, x.reason_code,
        ))
        for x in sorted(items, key=lambda x: x.obligation_ref)
    ])


def evaluate_manifest_bound_closure(
    contract: LocalApplicationClosureContract,
    manifest: TaskObligationManifest,
    obligations: Iterable[ClosureObligation],
    *,
    manifest_verifier: Callable[[TaskObligationManifest], bool],
) -> ManifestBoundClosureResult:
    """Evaluate closure only after exact manifest/frame/obligation binding."""
    if not isinstance(manifest, TaskObligationManifest):
        raise TypeError("OBLIGATION_MANIFEST_TYPE_INVALID")
    manifest_issues = list(manifest.validate())
    if not callable(manifest_verifier):
        manifest_issues.append("OBLIGATION_MANIFEST_TRUST_VERIFIER_REQUIRED")
    else:
        try:
            trusted = manifest_verifier(manifest)
        except Exception:
            trusted = False
        if trusted is not True:
            manifest_issues.append("OBLIGATION_MANIFEST_TRUST_VERIFICATION_FAILED")
    if not isinstance(contract, LocalApplicationClosureContract):
        raise TypeError("APPLICATION_CLOSURE_CONTRACT_TYPE_INVALID")
    if manifest.request_ref != contract.request_ref:
        manifest_issues.append("OBLIGATION_MANIFEST_REQUEST_MISMATCH")
    if manifest.scope_id != contract.scope_id:
        manifest_issues.append("OBLIGATION_MANIFEST_SCOPE_ID_MISMATCH")
    if manifest.scope_digest != contract.scope_digest:
        manifest_issues.append("OBLIGATION_MANIFEST_SCOPE_MISMATCH")
    if manifest.target_contract_digest != contract.target_contract_digest:
        manifest_issues.append("OBLIGATION_MANIFEST_TARGET_MISMATCH")
    try:
        supplied = tuple(obligations)
    except TypeError:
        supplied = ()
        manifest_issues.append("OBLIGATION_MANIFEST_SUPPLIED_COLLECTION_INVALID")
    if any(not isinstance(x, ClosureObligation) for x in supplied):
        manifest_issues.append("OBLIGATION_MANIFEST_SUPPLIED_RECORD_TYPE_INVALID")
    if not manifest_issues:
        try:
            expected_digest = digest([
                _definition_payload(x) for x in manifest.obligations
            ])
            actual_digest = _runtime_definitions_digest(supplied)
            if expected_digest != actual_digest or len(supplied) != len(manifest.obligations):
                manifest_issues.append("OBLIGATION_MANIFEST_EXACT_SET_MISMATCH")
        except (AttributeError, TypeError, ValueError):
            manifest_issues.append("OBLIGATION_MANIFEST_CANONICALIZATION_FAILED")
    if manifest_issues:
        # Reuse the typed invalid result without claiming any task obligations closed.
        from .application_closure import _invalid_result
        closure = _invalid_result(contract, tuple(sorted(set(manifest_issues))))
        return ManifestBoundClosureResult(
            manifest.manifest_ref if isinstance(manifest.manifest_ref, str) else "",
            "", "", OutsideScopeDisposition.NONE, closure,
        )

    closure = evaluate_local_application_closure(contract, supplied)
    outside = bool(closure.out_of_scope_refs)
    disposition = OutsideScopeDisposition.NONE
    if outside:
        if contract.outside_scope_policy is OutsideScopePolicy.REPORT_OUT_OF_SCOPE:
            disposition = OutsideScopeDisposition.REPORTED_OUT_OF_SCOPE
        elif contract.outside_scope_policy is OutsideScopePolicy.REQUEST_SCOPE_EXPANSION:
            disposition = OutsideScopeDisposition.SCOPE_EXPANSION_REQUESTED
        elif contract.outside_scope_policy is OutsideScopePolicy.REJECT_OUT_OF_SCOPE:
            disposition = OutsideScopeDisposition.REJECTED_OUT_OF_SCOPE
    return ManifestBoundClosureResult(
        manifest.manifest_ref, manifest.manifest_digest,
        _obligations_digest(supplied), disposition, closure,
    )
