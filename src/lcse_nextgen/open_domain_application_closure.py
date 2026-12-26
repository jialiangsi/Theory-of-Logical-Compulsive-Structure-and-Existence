"""Task-local application-closure projection over the existing OpenDomain runtime.

This module composes the already implemented scope, P_id, relation, evidence,
proof-impact, incremental-update and candidate-result mechanisms. It does not
create a parallel structural reducer or relation engine.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .application_closure import (
    ClosureDimension, ClosureObligation, LocalApplicationClosureContract,
    ObligationStatus, OutsideScopePolicy,
)
from .application_closure_manifest import (
    ManifestBoundClosureResult, TaskObligationDefinition, TaskObligationManifest,
    evaluate_manifest_bound_closure,
)
from .eag_ps import digest
from .locality import (
    ComputationState, Dependency, DependencyState, LocalPresentation,
    PresentationKind, present_local_result,
)
from .open_domain import OpenDomainRequest, OpenDomainRunResult
from .open_domain_scope import OpenDomainScopeSnapshot


_TARGET_CONTRACT_PREFIX = "proof-target-contract:"
_PLANNER_REF = "lcse:open-domain-task-obligation-planner/1.0.0"


def _is_digest(value: object) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(char in "0123456789abcdef" for char in value)
    )


def _target_contract_digest(snapshot: OpenDomainScopeSnapshot) -> str:
    ref = snapshot.target_contract_ref
    if not isinstance(ref, str) or not ref.startswith(_TARGET_CONTRACT_PREFIX):
        raise ValueError("OPEN_DOMAIN_CLOSURE_TARGET_CONTRACT_REF_INVALID")
    value = ref[len(_TARGET_CONTRACT_PREFIX):]
    if not _is_digest(value):
        raise ValueError("OPEN_DOMAIN_CLOSURE_TARGET_CONTRACT_DIGEST_INVALID")
    return value


def _candidate_status(candidate: Any) -> ObligationStatus:
    status = getattr(candidate, "presentation_status", "UNKNOWN")
    return {
        "ADMISSIBLE": ObligationStatus.SATISFIED,
        "FALSE": ObligationStatus.SATISFIED,
        "UNKNOWN": ObligationStatus.UNKNOWN,
        "CONFLICT": ObligationStatus.CONFLICT,
        "INVALID": ObligationStatus.INVALID,
        "OUT_OF_SCOPE": ObligationStatus.OUT_OF_SCOPE,
        "RESOURCE_LIMIT": ObligationStatus.RESOURCE_LIMIT,
    }.get(status, ObligationStatus.INVALID)


def _identity_status(
    scope: OpenDomainScopeSnapshot, result: OpenDomainRunResult,
) -> ObligationStatus:
    if not scope.identity_lock_required:
        return ObligationStatus.NOT_REQUIRED
    if result.identity_revalidation_required or result.identity_lock_status == "REVALIDATION_REQUIRED":
        return ObligationStatus.UNKNOWN
    if result.identity_lock_status == "LOCKED_WITHIN_SCOPE":
        expected = tuple(sorted(scope.identity_target_refs or (scope.target_ref,)))
        if not isinstance(result.identity_bindings, tuple) or any(
            not callable(getattr(item, "validate", None)) for item in result.identity_bindings
        ):
            return ObligationStatus.INVALID
        bindings = tuple(sorted(item.target_structure_ref for item in result.identity_bindings))
        if bindings != expected or any(item.validate() for item in result.identity_bindings):
            return ObligationStatus.INVALID
        return ObligationStatus.SATISFIED
    if (
        result.identity_ps_status in {"SEARCH_BUDGET_EXCEEDED", "SEARCH_INCOMPLETE"}
        or any("SEARCH_INCOMPLETE" in item or "RESOURCE_LIMIT" in item
               for item in result.identity_issues)
    ):
        return ObligationStatus.RESOURCE_LIMIT
    if result.identity_lock_status == "NOT_REPRESENTABLE_IN_DECLARED_LANGUAGE":
        return ObligationStatus.UNDECIDABLE
    if result.identity_lock_status == "REJECTED":
        return ObligationStatus.INVALID
    if result.identity_lock_status == "CONFLICT":
        return ObligationStatus.CONFLICT
    return ObligationStatus.UNKNOWN


def _relation_status(scope: OpenDomainScopeSnapshot, result: OpenDomainRunResult) -> ObligationStatus:
    if not scope.relation_constraints:
        return ObligationStatus.NOT_REQUIRED
    requires_positive_proof = any(
        bool(getattr(item, "required_proof_refs", ()))
        for item in scope.relation_constraints
    )
    if result.relation_value == "TRUE":
        return ObligationStatus.SATISFIED
    if result.relation_value == "FALSE":
        # A negative graph evaluation is a complete result unless the task
        # explicitly requires positive R(S_n) proof artifacts.
        return ObligationStatus.UNKNOWN if requires_positive_proof else ObligationStatus.SATISFIED
    if result.relation_value == "CONFLICT":
        return ObligationStatus.CONFLICT
    return ObligationStatus.UNKNOWN


def _outside_scope_refs(result: OpenDomainRunResult) -> tuple[str, ...]:
    refs = set()
    for field in (
        "local_ontology_outside_object_refs", "local_ontology_outside_semantic_refs",
        "local_ontology_unbound_claim_refs", "local_ontology_unbound_evidence_refs",
    ):
        values = getattr(result, field, ())
        if isinstance(values, tuple):
            refs.update(value for value in values if isinstance(value, str) and value)
    if result.scope_reduction_required:
        refs.add("scope-reduction-required")
    for candidate in result.candidates:
        if getattr(candidate, "presentation_status", "") == "OUT_OF_SCOPE":
            candidate_id = getattr(candidate, "candidate_id", "")
            refs.add("candidate:" + candidate_id if isinstance(candidate_id, str) else "candidate:invalid-ref")
    return tuple(sorted(refs))


def _presentation_status(
    result: OpenDomainRunResult,
    obligation_statuses: tuple[ObligationStatus, ...],
) -> ObligationStatus:
    overall = result.overall_status
    if isinstance(overall, str):
        if "SEARCH_INCOMPLETE" in overall or "RESOURCE_LIMIT" in overall:
            return ObligationStatus.RESOURCE_LIMIT
        if "CONFLICT" in overall:
            return ObligationStatus.CONFLICT
        if "UNDECIDABLE" in overall:
            return ObligationStatus.UNDECIDABLE
        if "OUT_OF_SCOPE" in overall:
            return ObligationStatus.OUT_OF_SCOPE
        if "INVALID" in overall or "REJECTED" in overall:
            return ObligationStatus.INVALID
    statuses = (*obligation_statuses, *tuple(_candidate_status(x) for x in result.candidates))
    for terminal in (
        ObligationStatus.INVALID, ObligationStatus.CONFLICT,
        ObligationStatus.OUT_OF_SCOPE, ObligationStatus.RESOURCE_LIMIT,
        ObligationStatus.UNDECIDABLE, ObligationStatus.UNKNOWN,
    ):
        if terminal in statuses:
            return terminal
    if not result.candidates and result.relation_value != "FALSE":
        return ObligationStatus.UNKNOWN
    return ObligationStatus.SATISFIED


@dataclass(frozen=True)
class OpenDomainApplicationClosure:
    manifest: TaskObligationManifest
    obligations: tuple[ClosureObligation, ...]
    bound_result: ManifestBoundClosureResult
    presentation: LocalPresentation
    scope_expansion_request: dict[str, Any] | None = None
    structure_information_evaluation: Any | None = None
    structure_preclassification_evaluation: Any | None = None

    @property
    def application_closed(self) -> bool:
        return self.bound_result.closure.application_closed

    @property
    def deterministic_closed(self) -> bool:
        return self.bound_result.closure.deterministic_closed

    @property
    def result_digest(self) -> str:
        return digest({
            "manifest_digest": self.bound_result.manifest_digest,
            "obligations_digest": self.bound_result.obligations_digest,
            "closure_result_digest": self.bound_result.result_digest,
            "presentation_payload_digest": self.presentation.payload_digest,
            "presentation_scope_digest": self.presentation.scope_digest,
            "scope_expansion_request": self.scope_expansion_request,
            "structure_information_evaluation_digest": getattr(
                self.structure_information_evaluation, "result_digest", "",
            ),
            "structure_preclassification_evaluation_digest": getattr(
                self.structure_preclassification_evaluation, "result_digest", "",
            ),
        })


class OpenDomainApplicationClosureAdapter:
    """Derive/evaluate a manifest only after the application resolver trusts scope.

    The configured scope resolver has already verified the committed immutable
    scope snapshot and its signed target contract. The manifest verifier checks
    exact deterministic derivation from those trusted inputs; it is not a
    substitute signature, KMS/HSM or independent PKI.
    """

    VERSION = "LCSE-OPEN-DOMAIN-APPLICATION-CLOSURE-ADAPTER/1.1.0"
    DEFAULT_MANIFEST_VERIFIER_REF = "checker:lcse.local-deterministic-manifest-integrity/1.0"

    def __init__(
        self, *, manifest_verifier: Any | None = None,
        manifest_verifier_ref: str = DEFAULT_MANIFEST_VERIFIER_REF,
    ) -> None:
        if manifest_verifier is not None and not callable(manifest_verifier):
            raise ValueError("OPEN_DOMAIN_CLOSURE_MANIFEST_VERIFIER_INVALID")
        if not isinstance(manifest_verifier_ref, str) or not manifest_verifier_ref.strip():
            raise ValueError("OPEN_DOMAIN_CLOSURE_MANIFEST_VERIFIER_REF_INVALID")
        self.manifest_verifier = manifest_verifier
        self.manifest_verifier_ref = manifest_verifier_ref

    def evaluate(
        self,
        request: OpenDomainRequest,
        scope: OpenDomainScopeSnapshot,
        result: OpenDomainRunResult,
        *,
        outside_scope_policy: OutsideScopePolicy = OutsideScopePolicy.REPORT_OUT_OF_SCOPE,
        target_contract: Any | None = None,
        structure_information_evaluation: Any | None = None,
        structure_preclassification_evaluation: Any | None = None,
    ) -> OpenDomainApplicationClosure:
        if not isinstance(request, OpenDomainRequest) or not isinstance(scope, OpenDomainScopeSnapshot):
            raise ValueError("OPEN_DOMAIN_CLOSURE_INPUT_INVALID")
        if not isinstance(result, OpenDomainRunResult):
            raise ValueError("OPEN_DOMAIN_CLOSURE_RUN_RESULT_INVALID")
        scope_issues = scope.validate()
        if scope_issues:
            raise ValueError("OPEN_DOMAIN_CLOSURE_SCOPE_INVALID|" + "|".join(scope_issues))
        if not isinstance(outside_scope_policy, OutsideScopePolicy):
            raise ValueError("OPEN_DOMAIN_CLOSURE_OUTSIDE_SCOPE_POLICY_INVALID")
        target_digest = _target_contract_digest(scope)
        scope_digest = scope.scope_digest
        si_contract_digest = getattr(structure_information_evaluation, "contract_digest", "")
        si_classification_digest = getattr(structure_information_evaluation, "classification_digest", "")
        si_registry_digest = getattr(structure_information_evaluation, "registry_digest", "")
        si_result_digest = getattr(structure_information_evaluation, "result_digest", "")
        si_evaluation_valid = structure_information_evaluation is not None and all(
            _is_digest(value) for value in (
                si_contract_digest, si_classification_digest, si_registry_digest, si_result_digest,
            )
        )

        definitions: list[TaskObligationDefinition] = []
        identity_refs: list[str] = []
        proof_refs: list[str] = []

        def define(
            ref: str, dimension: ClosureDimension, *,
            depends_on: tuple[str, ...] = (), evidence_refs: tuple[str, ...] = (),
            reason: str,
        ) -> None:
            definitions.append(TaskObligationDefinition(
                ref, dimension, True, tuple(sorted(set(depends_on))),
                tuple(sorted(set(evidence_refs))), reason,
            ))

        define("target:request-binding", ClosureDimension.TARGET, reason="AUTHENTICATED_TARGET_CONTRACT")
        define("scope:frozen-frame", ClosureDimension.SCOPE,
               depends_on=("target:request-binding",), reason="VERIFIED_THREE_AXIS_SCOPE_SNAPSHOT")
        scope_evidence_refs = tuple(sorted(entry.evidence_ref for entry in scope.evidence_domain.entries))
        define("evidence:frozen-snapshot", ClosureDimension.EVIDENCE,
               depends_on=("scope:frozen-frame",), evidence_refs=scope_evidence_refs,
               reason="SCOPE_BOUND_EVIDENCE_SNAPSHOT")
        define("scope:boundary-disposition", ClosureDimension.SCOPE,
               depends_on=("scope:frozen-frame",), reason="EXPLICIT_OUT_OF_SCOPE_POLICY")
        contract_proof_refs = tuple(sorted(getattr(target_contract, "required_proof_refs", ()))) if target_contract is not None else ()
        if target_contract is None:
            define("proof:target-contract-proof-manifest", ClosureDimension.PROOF,
                   depends_on=("scope:frozen-frame", "evidence:frozen-snapshot"),
                   reason="TARGET_CONTRACT_REQUIRED_PROOF_SET_NOT_RESOLVED")
            proof_refs.append("proof:target-contract-proof-manifest")
        else:
            for required_proof_ref in contract_proof_refs:
                proof_ref = "proof:target-contract:" + required_proof_ref
                define(proof_ref, ClosureDimension.PROOF,
                       depends_on=("scope:frozen-frame", "evidence:frozen-snapshot"),
                       reason="TARGET_CONTRACT_REQUIRED_PROOF_REQUIRES_INDEPENDENT_CHECKER")
                proof_refs.append(proof_ref)

        define("change:incremental-impact", ClosureDimension.CHANGE_POLICY,
               depends_on=("scope:frozen-frame", "evidence:frozen-snapshot"),
               reason="THREE_AXIS_DELTA_AND_PROOF_IMPACT_POLICY")

        if scope.identity_lock_required:
            for target_ref in sorted(scope.identity_target_refs or (scope.target_ref,)):
                proof_ref = "proof:p-id:" + target_ref
                identity_ref = "identity:p-id:" + target_ref
                define(proof_ref, ClosureDimension.PROOF,
                       depends_on=("scope:frozen-frame", "evidence:frozen-snapshot"),
                       reason="P_ID_CERTIFICATE_AND_RECEIPT")
                define(identity_ref, ClosureDimension.STRUCTURE_IDENTITY,
                       depends_on=(proof_ref,), reason="TASK_REQUIRED_P_ID_LOCK")
                proof_refs.append(proof_ref)
                identity_refs.append(identity_ref)

        relation_refs: list[str] = []
        for constraint in scope.relation_constraints:
            required_proofs = tuple(sorted(getattr(constraint, "required_proof_refs", ())))
            relation_proof_refs = []
            for proof_value in required_proofs:
                proof_ref = "proof:relation:" + constraint.constraint_ref + ":" + proof_value
                define(proof_ref, ClosureDimension.PROOF,
                       depends_on=tuple(sorted({
                           "scope:frozen-frame", "evidence:frozen-snapshot", *identity_refs,
                       })), reason="TASK_REQUIRED_RELATION_PROOF")
                proof_refs.append(proof_ref)
                relation_proof_refs.append(proof_ref)
            relation_ref = "relation:" + constraint.constraint_ref
            define(relation_ref, ClosureDimension.RELATION,
                   depends_on=tuple(sorted({
                       "scope:frozen-frame", "evidence:frozen-snapshot",
                       *identity_refs, *relation_proof_refs,
                   })), reason="TASK_REQUIRED_R_SN_RELATION")
            relation_refs.append(relation_ref)

        if structure_information_evaluation is not None:
            define(
                "structure-information:task-relative-classification",
                ClosureDimension.STRUCTURAL_INFORMATION,
                depends_on=("scope:frozen-frame", "evidence:frozen-snapshot"),
                reason="TASK_RELATIVE_FOUR_AXIS_24_TYPE_FIVE_ELEMENT_EVALUATION",
            )
        if scope.structure_preclassification is not None:
            preclassification_evidence_refs = tuple(sorted({
                evidence_ref
                for assessment in scope.structure_preclassification.assessments
                for evidence_ref in assessment.evidence_refs
            }))
            define(
                "structure-preclassification:verified-branch-plan",
                ClosureDimension.STRUCTURAL_INFORMATION,
                depends_on=("scope:frozen-frame", "evidence:frozen-snapshot"),
                evidence_refs=preclassification_evidence_refs,
                reason="TASK_RELATIVE_FIVE_AXIS_PRECLASSIFICATION_AND_VERIFIED_REDUCTION_BRANCH_PLAN",
            )
        elif structure_preclassification_evaluation is not None:
            raise ValueError("OPEN_DOMAIN_CLOSURE_UNBOUND_STRUCTURE_PRECLASSIFICATION_EVALUATION")

        define("presentation:canonical-result", ClosureDimension.PRESENTATION,
               depends_on=tuple(sorted({
                   "target:request-binding", "scope:frozen-frame",
                   "evidence:frozen-snapshot", "scope:boundary-disposition",
                   "change:incremental-impact", *identity_refs, *proof_refs,
                   *relation_refs,
                   *( ("structure-information:task-relative-classification",)
                      if structure_information_evaluation is not None else () ),
                   *( ("structure-preclassification:verified-branch-plan",)
                      if scope.structure_preclassification is not None else () ),
               })), reason="CANONICAL_SCOPED_RESULT_PRESENTATION")

        definitions = sorted(definitions, key=lambda item: item.obligation_ref)
        dimensions = tuple(sorted({item.dimension for item in definitions}, key=lambda item: item.value))
        source_bindings = tuple(sorted({
            "scope-snapshot:open-domain-scope-sha256:" + scope_digest,
            "target-contract:" + scope.target_contract_ref,
            "manifest-verifier:" + self.manifest_verifier_ref,
            "target-contract-required-assumption-digest:" + digest(tuple(getattr(target_contract, "required_assumption_refs", ()))) if target_contract is not None else "target-contract-assumptions:UNRESOLVED",
            "target-contract-required-identity-digest:" + digest(tuple(getattr(target_contract, "required_identity_target_refs", ()))) if target_contract is not None else "target-contract-identity:UNRESOLVED",
            "target-contract-required-proof-digest:" + digest(contract_proof_refs) if target_contract is not None else "target-contract-proofs:UNRESOLVED",
            "structure-information-contract:" + (si_contract_digest if _is_digest(si_contract_digest) else "UNVERIFIED") if structure_information_evaluation is not None else "structure-information:NOT_REQUIRED",
            "structure-information-classification:" + (si_classification_digest if _is_digest(si_classification_digest) else "UNVERIFIED") if structure_information_evaluation is not None else "structure-information:NOT_REQUIRED",
            "structure-information-registry:" + (si_registry_digest if _is_digest(si_registry_digest) else "UNVERIFIED") if structure_information_evaluation is not None else "structure-information:NOT_REQUIRED",
            "structure-information-result:" + (si_result_digest if _is_digest(si_result_digest) else "UNVERIFIED") if structure_information_evaluation is not None else "structure-information:NOT_REQUIRED",
            "structure-preclassification:" + scope.structure_preclassification.preclassification_digest if scope.structure_preclassification is not None else "structure-preclassification:NOT_REQUIRED",
            "structure-preclassification-result:" + (
                getattr(structure_preclassification_evaluation, "result_digest", "")
                if _is_digest(getattr(structure_preclassification_evaluation, "result_digest", "")) else "UNVERIFIED"
            ) if structure_preclassification_evaluation is not None else "structure-preclassification:NOT_EVALUATED",
            "object-domain:" + scope.object_domain.snapshot_digest,
            "semantic-domain:" + scope.semantic_domain.snapshot_digest,
            "evidence-domain:" + scope.evidence_domain.snapshot_digest,
            "rule-snapshot:" + scope.rule_snapshot_ref,
            "resource-budget:" + scope.resource_budget_ref,
            *("parameter-digest:" + key + ":" + value for key, value in scope.parameter_digests),
        }))
        manifest_seed = digest({
            "adapter": self.VERSION, "request_ref": request.request_id,
            "scope_digest": scope_digest, "target_contract_digest": target_digest,
            "obligations": [
                (item.obligation_ref, item.dimension.value, item.required,
                 item.depends_on, item.evidence_refs, item.reason_code)
                for item in definitions
            ],
        })
        manifest = TaskObligationManifest(
            manifest_ref="task-obligation-manifest-sha256:" + manifest_seed,
            request_ref=request.request_id, scope_id=scope.scope_id,
            scope_digest=scope_digest, target_contract_digest=target_digest,
            obligations=tuple(definitions), generator_ref=_PLANNER_REF,
            source_bindings=source_bindings,
        )
        contract = LocalApplicationClosureContract(
            contract_ref="local-application-closure-sha256:" + digest({
                "manifest_ref": manifest.manifest_ref,
                "manifest_digest": manifest.manifest_digest,
            }),
            request_ref=request.request_id, scope_id=scope.scope_id,
            scope_digest=scope_digest, target_contract_digest=target_digest,
            required_dimensions=dimensions, outside_scope_policy=outside_scope_policy,
            execution_required=False,
        )

        target_status = (
            ObligationStatus.SATISFIED
            if request.claim.scope_id == scope.scope_id
            and request.claim.claim_id == scope.claim_ref
            and request.claim.subject_ref == scope.target_ref
            and request.scope_id == scope.scope_id
            and request.scope_snapshot_ref == "open-domain-scope-sha256:" + scope_digest
            and result.request_id == request.request_id
            and result.claim_id == request.claim.claim_id
            and result.scope_id == scope.scope_id
            else ObligationStatus.INVALID
        )
        scope_status = (
            ObligationStatus.SATISFIED
            if target_status is ObligationStatus.SATISFIED
            and not scope_issues and result.input_scope_digest == scope_digest
            else ObligationStatus.INVALID
        )
        evidence_status = (
            ObligationStatus.SATISFIED
            if scope_status is ObligationStatus.SATISFIED
            and _is_digest(scope.evidence_domain.snapshot_digest)
            and _is_digest(result.evidence_snapshot_digest)
            else (ObligationStatus.INVALID if scope_status is ObligationStatus.INVALID
                  else ObligationStatus.UNKNOWN)
        )
        outside_refs = _outside_scope_refs(result)
        boundary_status = (
            ObligationStatus.INVALID if scope_status is ObligationStatus.INVALID
            else (ObligationStatus.OUT_OF_SCOPE if outside_refs else ObligationStatus.SATISFIED)
        )
        change_status = ObligationStatus.SATISFIED
        delta = result.scope_expansion_delta
        if delta is None:
            if result.result_scope_digest and result.result_scope_digest != scope_digest:
                change_status = ObligationStatus.INVALID
        else:
            try:
                delta_issues = delta.validate_against(scope)
                if (
                    delta_issues
                    or delta.new_scope.scope_digest != result.result_scope_digest
                    or not _is_digest(getattr(result.proof_revalidation_plan, "plan_digest", ""))
                ):
                    change_status = ObligationStatus.INVALID
            except Exception:
                change_status = ObligationStatus.INVALID
        if scope_status is ObligationStatus.INVALID:
            change_status = ObligationStatus.INVALID
        elif evidence_status is not ObligationStatus.SATISFIED and change_status is ObligationStatus.SATISFIED:
            change_status = evidence_status

        identity = _identity_status(scope, result)
        if scope_status is not ObligationStatus.SATISFIED and identity is ObligationStatus.SATISFIED:
            identity = scope_status
        elif evidence_status is not ObligationStatus.SATISFIED and identity is ObligationStatus.SATISFIED:
            identity = evidence_status
        relation = _relation_status(scope, result)
        if scope_status is not ObligationStatus.SATISFIED and relation is ObligationStatus.SATISFIED:
            relation = scope_status
        elif evidence_status is not ObligationStatus.SATISFIED and relation is ObligationStatus.SATISFIED:
            relation = evidence_status

        statuses: dict[str, ObligationStatus] = {
            "target:request-binding": (
                target_status if target_contract is None or (
                    getattr(target_contract, "contract_ref", None) == scope.target_contract_ref
                    and getattr(target_contract, "content_digest", None) == target_digest
                    and not tuple(getattr(target_contract, "validate", lambda: ( ))())
                    and tuple(getattr(target_contract, "required_assumption_refs", ())) == tuple(sorted(
                        set(scope.assumptions).union(*(set(getattr(item, "required_proof_refs", ())) for item in scope.relation_constraints))
                    ))
                    and tuple(getattr(target_contract, "required_identity_target_refs", ())) == tuple(sorted(
                        scope.identity_target_refs or ((scope.target_ref,) if scope.identity_lock_required else ())
                    ))
                ) else ObligationStatus.INVALID
            ),
            "scope:frozen-frame": scope_status,
            "evidence:frozen-snapshot": evidence_status,
            "scope:boundary-disposition": boundary_status,
            "change:incremental-impact": change_status,
        }
        if target_contract is None:
            statuses["proof:target-contract-proof-manifest"] = ObligationStatus.UNKNOWN
        else:
            for required_proof_ref in contract_proof_refs:
                statuses["proof:target-contract:" + required_proof_ref] = ObligationStatus.UNKNOWN

        if structure_information_evaluation is not None:
            evaluation_status = getattr(
                getattr(structure_information_evaluation, "status", None), "value",
                getattr(structure_information_evaluation, "status", None),
            )
            statuses["structure-information:task-relative-classification"] = (
                {
                    "DETERMINATE": ObligationStatus.SATISFIED,
                    "UNKNOWN": ObligationStatus.UNKNOWN,
                    "CONFLICT": ObligationStatus.CONFLICT,
                    "INVALID": ObligationStatus.INVALID,
                    "OUT_OF_SCOPE": ObligationStatus.OUT_OF_SCOPE,
                    "RESOURCE_LIMIT": ObligationStatus.RESOURCE_LIMIT,
                    "UNDECIDABLE": ObligationStatus.UNDECIDABLE,
                }.get(evaluation_status, ObligationStatus.INVALID)
                if si_evaluation_valid else ObligationStatus.INVALID
            )
        if scope.structure_preclassification is not None:
            pre = scope.structure_preclassification
            evaluation = structure_preclassification_evaluation
            pre_status = getattr(getattr(evaluation, "status", None), "value",
                                 getattr(evaluation, "status", None))
            plan = getattr(evaluation, "plan", None)
            expected_assessment_refs = {
                "preclassification:" + item.dimension.value + ":" + item.value
                for item in pre.assessments if item.status.value == "CLASSIFIED"
            }
            expected_evidence_refs = {
                evidence_ref for item in pre.assessments for evidence_ref in item.evidence_refs
            }
            expected_trigger_refs = set(getattr(plan, "trigger_refs", ())) if plan is not None else set()
            evaluation_digest_valid = (
                _is_digest(getattr(evaluation, "result_digest", ""))
                and getattr(evaluation, "preclassification_digest", "") == pre.preclassification_digest
            )
            if pre_status == "DETERMINATE":
                evaluation_valid = (
                    evaluation_digest_valid
                    and plan is not None
                    and getattr(plan, "preclassification_digest", "") == pre.preclassification_digest
                    and _is_digest(getattr(plan, "plan_digest", ""))
                    and expected_assessment_refs.issubset(set(getattr(evaluation, "verified_assessment_refs", ())))
                    and expected_evidence_refs.issubset(set(getattr(evaluation, "verified_evidence_refs", ())))
                    and expected_trigger_refs.issubset(set(getattr(evaluation, "verified_trigger_refs", ())))
                and set(getattr(plan, "participant_proof_refs", ())).issubset(
                    set(getattr(evaluation, "verified_participant_proof_refs", ()))
                )
                )
            else:
                evaluation_valid = evaluation_digest_valid and plan is None
            statuses["structure-preclassification:verified-branch-plan"] = (
                {
                    "DETERMINATE": ObligationStatus.SATISFIED,
                    "UNKNOWN": ObligationStatus.UNKNOWN,
                    "CONFLICT": ObligationStatus.CONFLICT,
                    "INVALID": ObligationStatus.INVALID,
                    "UNSUPPORTED": ObligationStatus.UNDECIDABLE,
                }.get(pre_status, ObligationStatus.INVALID)
                if evaluation_valid else (
                    ObligationStatus.UNKNOWN if evaluation is None else ObligationStatus.INVALID
                )
            )

        if scope.identity_lock_required:
            for target_ref in sorted(scope.identity_target_refs or (scope.target_ref,)):
                identity_ref = "identity:p-id:" + target_ref
                proof_ref = "proof:p-id:" + target_ref
                binding = next((
                    item for item in result.identity_bindings
                    if item.target_structure_ref == target_ref
                ), None)
                proof_status = (
                    ObligationStatus.SATISFIED
                    if identity is ObligationStatus.SATISFIED
                    and binding is not None and not binding.validate()
                    else identity
                )
                statuses[proof_ref] = proof_status
                statuses[identity_ref] = identity

        for constraint in scope.relation_constraints:
            relation_ref = "relation:" + constraint.constraint_ref
            required_proofs = tuple(sorted(getattr(constraint, "required_proof_refs", ())))
            for proof_value in required_proofs:
                proof_ref = "proof:relation:" + constraint.constraint_ref + ":" + proof_value
                proof_status = (
                    ObligationStatus.SATISFIED
                    if relation is ObligationStatus.SATISFIED
                    and result.relation_value == "TRUE"
                    else (ObligationStatus.CONFLICT if result.relation_value == "CONFLICT"
                          else relation)
                )
                statuses[proof_ref] = proof_status
            statuses[relation_ref] = relation

        pre_presentation_statuses = tuple(
            statuses[item.obligation_ref] for item in definitions
            if item.obligation_ref != "presentation:canonical-result"
        )
        statuses["presentation:canonical-result"] = _presentation_status(
            result, pre_presentation_statuses,
        )

        runtime = tuple(
            ClosureObligation(
                item.obligation_ref, item.dimension, statuses[item.obligation_ref],
                item.required, item.depends_on, item.evidence_refs, item.reason_code,
            )
            for item in definitions
        )
        def verify_manifest(candidate: TaskObligationManifest) -> bool:
            if self.manifest_verifier is not None:
                try:
                    return self.manifest_verifier(candidate) is True
                except Exception:
                    return False
            try:
                return candidate == manifest and candidate.manifest_digest == manifest.manifest_digest
            except Exception:
                return False

        bound = evaluate_manifest_bound_closure(
            contract, manifest, runtime,
            manifest_verifier=verify_manifest,
        )

        dependency_state = {
            ObligationStatus.SATISFIED: DependencyState.CONFIRMED,
            ObligationStatus.UNKNOWN: DependencyState.UNKNOWN,
            ObligationStatus.CONFLICT: DependencyState.CONFLICT,
            ObligationStatus.INVALID: DependencyState.INVALID,
            ObligationStatus.OUT_OF_SCOPE: DependencyState.UNKNOWN,
            ObligationStatus.RESOURCE_LIMIT: DependencyState.UNKNOWN,
            ObligationStatus.UNDECIDABLE: DependencyState.UNKNOWN,
            ObligationStatus.NOT_REQUIRED: DependencyState.IRRELEVANT,
        }
        presentation_dependencies = tuple(
            Dependency(item.obligation_ref, dependency_state[item.status], True, item.evidence_refs)
            for item in runtime
            if item.obligation_ref != "presentation:canonical-result"
        )
        if ObligationStatus.INVALID in statuses.values():
            computation_state = ComputationState.INVALID
        elif ObligationStatus.RESOURCE_LIMIT in statuses.values():
            computation_state = ComputationState.RESOURCE_LIMIT
        elif ObligationStatus.UNDECIDABLE in statuses.values():
            computation_state = ComputationState.UNDECIDABLE
        elif ObligationStatus.OUT_OF_SCOPE in statuses.values():
            computation_state = ComputationState.OUT_OF_SCOPE
        else:
            computation_state = ComputationState.COMPLETE
        payload = {
            "request_id": result.request_id,
            "overall_status": result.overall_status,
            "relation_value": result.relation_value,
            "identity_lock_status": result.identity_lock_status,
            "candidate_results": [
                {
                    "candidate_id": item.candidate_id,
                    "presentation_status": item.presentation_status,
                    "evidence_value": item.evidence_value,
                    "assessment_digest": item.assessment_digest,
                }
                for item in result.candidates
            ],
            "input_scope_digest": result.input_scope_digest,
            "result_scope_digest": result.result_scope_digest,
            "scope_expansion_delta_digest": (
                digest({
                    "base_scope_digest": delta.previous_scope_digest,
                    "new_scope_digest": delta.new_scope.scope_digest,
                }) if delta is not None else ""
            ),
            "proof_revalidation_plan_digest": getattr(
                result.proof_revalidation_plan, "plan_digest", "",
            ),
            "application_closure_digest": bound.result_digest,
            "structure_information_evaluation_digest": si_result_digest if si_evaluation_valid else "",
            "structure_preclassification_digest": (
                scope.structure_preclassification.preclassification_digest
                if scope.structure_preclassification is not None else ""
            ),
            "structure_preclassification_evaluation_digest": (
                getattr(structure_preclassification_evaluation, "result_digest", "")
                if structure_preclassification_evaluation is not None else ""
            ),
        }
        presentation = present_local_result(
            scope.to_local_scope(), presentation_dependencies,
            computation_state=computation_state, payload=payload,
            result_kind=PresentationKind.LOCAL_STRUCTURE,
        )
        expansion_request = None
        if outside_refs and outside_scope_policy is OutsideScopePolicy.REQUEST_SCOPE_EXPANSION:
            expansion_request = {
                "base_scope_digest": scope_digest,
                "proposed_scope_digest": result.proposed_scope_digest or result.result_scope_digest,
                "outside_refs": outside_refs,
                "policy": outside_scope_policy.value,
                "reason": "TASK_REQUIRED_DEPENDENCY_OUTSIDE_FROZEN_LOCAL_FRAME",
            }
        return OpenDomainApplicationClosure(
            manifest, runtime, bound, presentation, expansion_request,
            structure_information_evaluation, structure_preclassification_evaluation,
        )
