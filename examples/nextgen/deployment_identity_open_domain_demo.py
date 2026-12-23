#!/usr/bin/env python3
"""Deterministic, bounded LCSE NGM P(S) -> OpenDomain demonstration.

This executable uses ephemeral SQLite and in-memory trust/proof stores with
fixed DEMO-ONLY keys. PostgreSQL durability and tenant-RLS are separately
verified by tests/nextgen/test_postgres_migrations.py::
    test_postgres_open_domain_executes_three_predicate_deployment_p_id_and_recovers

Run from the repository root:
    PYTHONPATH=src python examples/nextgen/deployment_identity_open_domain_demo.py
"""
from __future__ import annotations

import json
import tempfile
from datetime import datetime, timedelta, timezone
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from lcse_nextgen import (
    CheckStatus,
    ClaimRecord,
    ConstraintContext,
    FourValue,
    IdentityChangePolicy,
    MetaLogicContext,
    OperationContract,
    OperationFootprint,
    SideEffectClass,
    StructuralInformation,
    StructureRef,
    StructureSnapshot,
    TargetStructureContract,
    EvidenceBundle,
    EvidenceDomainSnapshot,
    EvidenceRecord,
    EvidenceVerification,
    ObjectDomainEntry,
    ObjectDomainSnapshot,
    OpenDomainPipeline,
    OpenDomainRequest,
    OpenDomainScopeSnapshot,
    SemanticBinding,
    SemanticCandidate,
    SemanticDomainSnapshot,
    SQLiteCandidateStore,
    SQLiteEvidenceStore,
)
from lcse_nextgen.candidates import HMACCandidateFormalVerifier
from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import HMACEvidenceRevocationVerifier, HMACEvidenceVerifier
from lcse_nextgen.candidates import CandidateState
from lcse_nextgen.model import IdentityState
from lcse_nextgen.open_domain_scope import ObjectDomainClosureStatus
from lcse_nextgen.proof_certificate_store import InMemoryProofCertificateStore
from lcse_nextgen.operations import (
    HMACOperationAuthorityVerifier, OperationDefinitionRecord, OperationRegistry,
)
from lcse_nextgen.runtime import DomainProposal, OperationRequest, StructuralRuntime
from lcse_nextgen.operation_postconditions import (
    build_postcondition_witness, build_readback_contract,
)
from lcse_nextgen.ps_identity import (
    Ed25519PSIdentityReceiptSigner,
    Ed25519PSIdentityReceiptVerifier,
    PSIdentityRecord,
    PSIdentityReductionService,
    PIdIdentityProofNodeVerifier,
    SnapshotPSReductionProjector,
)
from lcse_nextgen.ps_identity_sources import (
    Ed25519PSIdentityTargetContractSigner,
    Ed25519PSIdentityTargetContractVerifier,
    EvidenceBackedPSReductionSourceResolver,
    InMemoryPSIdentityTargetContractStore,
)


NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
TENANT = "tenant:alpha-demo"
SCOPE_ID = "scope:alpha-demo:deployment"
TARGET_REF = "deployment:valid"
SEMANTIC_VERSION = "sem:alpha-demo"

PREDICATE_VALUES = {
    "predicate:required-service-coverage": "required-service-coverage",
    "predicate:no-unapproved-service": "no-unapproved-service",
    "predicate:unique-service-identity": "unique-service-identity",
}
WITNESSES = {
    TARGET_REF: {
        "predicate:required-service-coverage": True,
        "predicate:no-unapproved-service": True,
        "predicate:unique-service-identity": True,
    },
    "deployment:missing-api": {
        "predicate:required-service-coverage": False,
        "predicate:no-unapproved-service": True,
        "predicate:unique-service-identity": True,
    },
    "deployment:unapproved-metrics": {
        "predicate:required-service-coverage": True,
        "predicate:no-unapproved-service": False,
        "predicate:unique-service-identity": True,
    },
    "deployment:duplicate-auth": {
        "predicate:required-service-coverage": True,
        "predicate:no-unapproved-service": True,
        "predicate:unique-service-identity": False,
    },
}


class _DemoTempRoot:
    def __init__(self, *, keep: bool):
        self.keep = keep
        self._temporary = None
        self.path = None

    def __enter__(self):
        if self.keep:
            self.path = tempfile.mkdtemp(prefix="lcse-nextgen-demo-")
        else:
            self._temporary = tempfile.TemporaryDirectory(prefix="lcse-nextgen-demo-")
            self.path = self._temporary.name
        return self.path

    def __exit__(self, exc_type, exc, traceback):
        if self._temporary is not None:
            self._temporary.cleanup()


class MemoryRunStore:
    transitions = {
        "PREPARED": {"GENERATED"},
        "GENERATED": {"EVIDENCE_PREPARED"},
        "EVIDENCE_PREPARED": {"EVIDENCE_APPENDED"},
        "EVIDENCE_APPENDED": {"ADMISSION_COMPLETE"},
        "ADMISSION_COMPLETE": {"SCOPE_PLANNED", "COMPLETED"},
        "SCOPE_PLANNED": {"SCOPE_COMMITTED"},
        "SCOPE_COMMITTED": {"COMPLETED"},
        "COMPLETED": set(),
    }

    def __init__(self):
        self.records: dict[str, SimpleNamespace] = {}

    def begin(self, run_id, scope_id, request_digest, *, now=None):
        record = self.records.get(run_id)
        if record is not None:
            if record.scope_id != scope_id or record.request_digest != request_digest:
                raise ValueError("OPEN_DOMAIN_RUN_IDEMPOTENCY_CONFLICT")
            return record
        record = SimpleNamespace(
            run_id=run_id,
            scope_id=scope_id,
            request_digest=request_digest,
            state="PREPARED",
            version=1,
            payload={},
            created_at=(now or NOW).isoformat(),
        )
        self.records[run_id] = record
        return record

    def get(self, run_id):
        return self.records.get(run_id)

    def advance(self, run_id, *, expected_version, new_state, payload_delta, now=None):
        record = self.records[run_id]
        if record.state == new_state:
            if all(record.payload.get(key) == value for key, value in payload_delta.items()):
                return record
            raise ValueError("OPEN_DOMAIN_RUN_STATE_PAYLOAD_CONFLICT")
        if record.version != expected_version:
            raise ValueError("OPEN_DOMAIN_RUN_STALE_VERSION")
        if new_state not in self.transitions[record.state]:
            raise ValueError("OPEN_DOMAIN_RUN_TRANSITION_INVALID")
        for key, value in payload_delta.items():
            if key in record.payload and record.payload[key] != value:
                raise ValueError("OPEN_DOMAIN_RUN_PAYLOAD_IMMUTABLE_CONFLICT")
        record.payload.update(dict(payload_delta))
        record.state = new_state
        record.version += 1
        return record

    def verify_integrity(self):
        return True


class IdentityRecordStore:
    def __init__(self):
        self.records: dict[str, PSIdentityRecord] = {}

    def tenant_context(self):
        return TENANT

    def put(self, record, *, now=None):
        if not isinstance(record, PSIdentityRecord) or record.validate():
            raise ValueError("DEMO_P_ID_RECORD_INVALID")
        ref = record.receipt.receipt_ref
        previous = self.records.get(ref)
        if previous is not None and digest(previous.__dict__) != digest(record.__dict__):
            raise ValueError("P_ID_RECORD_IMMUTABLE_CONFLICT")
        self.records[ref] = record
        return record

    def get(self, receipt_ref):
        return self.records.get(receipt_ref)

    def verify_integrity(self):
        return all(record.validate() == () for record in self.records.values())


class CandidateGenerator:
    def __init__(self, candidate):
        self.candidate = candidate
        self.calls = 0

    def generate(self, request):
        self.calls += 1
        return (self.candidate,)


class EvidenceProvider:
    def __init__(self, bundle):
        self.bundle = bundle
        self.calls = 0

    def collect(self, candidate, claim, *, now):
        self.calls += 1
        return (self.bundle,)


class FormalChecker:
    def __init__(self, verifier):
        self.verifier = verifier

    def assess(self, candidate, *, scope_id, now):
        return self.verifier.sign(
            candidate,
            scope_id=scope_id,
            status=CheckStatus.PASS,
            checked_at=now.isoformat(),
            expires_at=(now + timedelta(minutes=30)).isoformat(),
        )


def run_demo(*, include_context: bool = False) -> Any:
    evidence_verifier = HMACEvidenceVerifier(
        b"LCSE_ALPHA_DEMO_EVIDENCE_KEY_2026_12_23_0001",
        "evidence:alpha-demo:v1",
    )
    formal_verifier = HMACCandidateFormalVerifier(
        b"LCSE_ALPHA_DEMO_FORMAL_KEY_2026_12_23_0001",
        "formal:alpha-demo:v1",
    )
    revocation_verifier = HMACEvidenceRevocationVerifier(
        b"LCSE_ALPHA_DEMO_REVOCATION_KEY_2026_12_23_0001",
        "revocation:alpha-demo:v1",
    )

    with _DemoTempRoot(keep=include_context) as temp_dir:
        root = Path(temp_dir)
        evidence_store = SQLiteEvidenceStore(
            root / "evidence.sqlite",
            verifier=evidence_verifier,
            revocation_verifier=revocation_verifier,
            tenant_ref=TENANT,
        )
        candidate_store = SQLiteCandidateStore(
            root / "candidates.sqlite",
            verifier=evidence_verifier,
            formal_verifier=formal_verifier,
        )

        claims: list[ClaimRecord] = []
        request_claim = ClaimRecord(
            "claim:alpha-demo:valid:required-service-coverage",
            TARGET_REF,
            "predicate:required-service-coverage",
            "true",
            SCOPE_ID,
            SEMANTIC_VERSION,
        )
        claims.append(request_claim)
        for object_ref, values in WITNESSES.items():
            for predicate_ref, value in values.items():
                if object_ref == TARGET_REF and predicate_ref == request_claim.predicate_ref:
                    continue
                claims.append(ClaimRecord(
                    "claim:alpha-demo:" + object_ref + ":" + predicate_ref,
                    object_ref,
                    predicate_ref,
                    "true" if value else "false",
                    SCOPE_ID,
                    SEMANTIC_VERSION,
                ))
        claims.sort(key=lambda item: item.claim_id)

        bundles: dict[str, EvidenceBundle] = {}
        for index, claim in enumerate(claims):
            evidence_store.register_claim(claim, now=NOW)
            payload = {
                "claim_id": claim.claim_id,
                "tenant_ref": TENANT,
                "scope_id": SCOPE_ID,
                "subject_ref": claim.subject_ref,
                "predicate_ref": claim.predicate_ref,
                "object_ref": claim.object_ref,
                "semantics_version": claim.semantics_version,
            }
            record = EvidenceRecord(
                "evidence:alpha-demo:" + f"{index:02d}",
                claim.claim_id,
                "SUPPORTS",
                "source:alpha-demo:" + f"{index:02d}",
                "family:alpha-demo:" + f"{index:02d}",
                SCOPE_ID,
                (NOW - timedelta(minutes=2)).isoformat(),
                payload,
                digest(payload),
                EvidenceVerification.VERIFIED,
                (NOW + timedelta(hours=1)).isoformat(),
                ("source-doc:alpha-demo:" + f"{index:02d}",),
            )
            receipt = evidence_verifier.sign(
                record,
                verified_at=(NOW - timedelta(minutes=1)).isoformat(),
                expires_at=(NOW + timedelta(hours=1)).isoformat(),
            )
            evidence_store.append_evidence(record, receipt=receipt, now=NOW)
            if claim.claim_id == request_claim.claim_id:
                bundles[claim.claim_id] = EvidenceBundle(record, receipt)

        if request_claim.claim_id not in bundles:
            raise RuntimeError("ALPHA_DEMO_REQUEST_EVIDENCE_MISSING")

        all_claim_refs = tuple(sorted(claim.claim_id for claim in claims))
        evidence_domain = EvidenceDomainSnapshot.from_evidence_store_snapshot(
            evidence_store.snapshot(now=NOW),
            claim_ids=all_claim_refs,
            scope_id=SCOPE_ID,
        )
        object_domain = ObjectDomainSnapshot(
            "objects:alpha-demo:deployment",
            tuple(sorted((
                ObjectDomainEntry(
                    object_ref,
                    "v1",
                    "type:deployment",
                    digest({"deployment": object_ref}),
                )
                for object_ref in WITNESSES
            ), key=lambda item: item.object_ref)),
            "objects:alpha-demo:deployment:closed",
            source_scope_id=SCOPE_ID,
            closure_status=ObjectDomainClosureStatus.CLOSED_PROVEN,
            closure_certificate_ref="proof:alpha-demo:closed-witness-universe",
        )
        semantic_domain = SemanticDomainSnapshot(
            "semantics:alpha-demo:deployment",
            SEMANTIC_VERSION,
            "dsl:alpha-demo",
            "types:alpha-demo",
            "precision:alpha-demo",
            tuple(sorted((
                SemanticBinding(
                    predicate_ref,
                    "PREDICATE",
                    "v1",
                    digest({"predicate": predicate_ref}),
                )
                for predicate_ref in PREDICATE_VALUES
            ), key=lambda item: item.semantic_ref)),
        )
        refs = {
            "anchor": "anchor:alpha-demo:deployment",
            "target": TARGET_REF,
            "target_contract": "contract:alpha-demo:deployment",
            "rule_snapshot": "rules:alpha-demo:deployment",
            "precision": "precision:alpha-demo",
            "observation_limit": "observation:alpha-demo:local",
            "maximum_converged_boundary": "boundary:alpha-demo:local",
            "resource_budget": "budget:alpha-demo:100000",
        }
        scope = OpenDomainScopeSnapshot(
            tenant_ref=TENANT,
            scope_id=SCOPE_ID,
            anchor_ref=refs["anchor"],
            target_ref=TARGET_REF,
            target_contract_ref=refs["target_contract"],
            claim_ref=request_claim.claim_id,
            object_domain=object_domain,
            semantic_domain=semantic_domain,
            evidence_domain=evidence_domain,
            rule_snapshot_ref=refs["rule_snapshot"],
            rule_version="1",
            assumptions=("assumption:bounded-deployment-witnesses",),
            observation_limit_ref=refs["observation_limit"],
            maximum_converged_boundary_ref=refs["maximum_converged_boundary"],
            resource_budget_ref=refs["resource_budget"],
            parameter_digests=tuple(sorted(
                (key, digest({"parameter": key, "ref": value}))
                for key, value in refs.items()
            )),
            related_claim_refs=tuple(sorted(
                claim.claim_id for claim in claims
                if claim.claim_id != request_claim.claim_id
            )),
            logic_layer_ref="logic:structure-computation",
            limiting_standard_ref="limit:alpha-demo:local",
            application_range_ref="range:microservice-deployment",
            time_window_ref="time-window:alpha-demo",
            rank_ref="rank:deployment-identity",
            identity_lock_required=True,
            identity_target_refs=(TARGET_REF,),
        )
        scope_issues = scope.validate()
        if scope_issues:
            raise ValueError("ALPHA_DEMO_SCOPE_INVALID|" + "|".join(scope_issues))

        identity_source_snapshot = evidence_store.snapshot_for_claims(
            scope.claim_refs, scope.scope_id, now=NOW,
        )
        contract_private = Ed25519PrivateKey.from_private_bytes(bytes([7]) * 32)
        contract_signer = Ed25519PSIdentityTargetContractSigner(
            contract_private,
            "ed25519:alpha-demo:identity-contract",
            issuer_ref="issuer:alpha-demo:identity-contract",
        )
        contract_verifier = Ed25519PSIdentityTargetContractVerifier(
            contract_private.public_key(),
            "ed25519:alpha-demo:identity-contract",
            issuer_ref="issuer:alpha-demo:identity-contract",
        )
        schema = tuple(sorted((predicate_ref, "Bool") for predicate_ref in PREDICATE_VALUES))
        contract = contract_signer.sign({
            "tenant_ref": TENANT,
            "scope_id": scope.scope_id,
            "scope_digest": scope.to_identity_local_scope(TARGET_REF).scope_digest,
            "target_structure_ref": TARGET_REF,
            "object_domain_digest": scope.object_domain.snapshot_digest,
            "semantic_version": scope.semantic_domain.semantic_version,
            "precision_ref": scope.semantic_domain.precision_ref,
            "logic_layer_ref": scope.logic_layer_ref,
            "limiting_standard_ref": scope.limiting_standard_ref,
            "application_range_ref": scope.application_range_ref,
            "time_window_ref": scope.time_window_ref,
            "rank_ref": scope.rank_ref,
            "target_extension": (TARGET_REF,),
            "candidate_language_ref": "language:alpha-demo:eag-ps",
            "candidate_language_version": "0.2.0",
            "candidate_generator_ref": "eag-ps-finite-enumerator",
            "candidate_generator_version": "0.2.0",
            "schema": schema,
            "constants": tuple((field, (False, True)) for field, _ in schema),
            "candidate_language_complete": True,
            "source_evidence_snapshot_digest": identity_source_snapshot.snapshot_digest,
            "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
            "rule_snapshot_ref": scope.rule_snapshot_ref,
            "rule_version": scope.rule_version,
            "rule_snapshot_digest": dict(scope.parameter_digests)["rule_snapshot"],
            "issued_at": (NOW - timedelta(minutes=1)).isoformat(),
            "expires_at": (NOW + timedelta(hours=1)).isoformat(),
        })
        contract_store = InMemoryPSIdentityTargetContractStore(TENANT)
        contract_store.put(contract)

        source_resolver = EvidenceBackedPSReductionSourceResolver(
            contract_store=contract_store,
            contract_verifier=contract_verifier,
            evidence_verifier=evidence_verifier,
            revocation_verifier=revocation_verifier,
        )
        receipt_private = Ed25519PrivateKey.from_private_bytes(bytes([11]) * 32)
        receipt_signer = Ed25519PSIdentityReceiptSigner(
            receipt_private,
            "ed25519:alpha-demo:p-id-receipt",
            issuer_ref="issuer:alpha-demo:p-id-receipt",
            checker_ref="checker:eag-ps-independent:alpha-demo",
        )
        receipt_verifier = Ed25519PSIdentityReceiptVerifier(
            receipt_private.public_key(),
            "ed25519:alpha-demo:p-id-receipt",
            issuer_ref="issuer:alpha-demo:p-id-receipt",
            checker_ref="checker:eag-ps-independent:alpha-demo",
        )
        identity_record_store = IdentityRecordStore()
        identity_reducer = PSIdentityReductionService(
            projector=SnapshotPSReductionProjector(source_resolver),
            signer=receipt_signer,
            receipt_verifier=receipt_verifier,
            record_store=identity_record_store,
            checker_version="eag-ps-checker:0.2.0",
        )

        candidate = SemanticCandidate(
            "candidate:alpha-demo:deployment-admission",
            "RELATION",
            {"predicate": request_claim.predicate_ref, "value": "true"},
            (),
            "generator:alpha-demo",
            "1.0",
            SCOPE_ID,
        )
        generator = CandidateGenerator(candidate)
        provider = EvidenceProvider(bundles[request_claim.claim_id])
        pipeline = OpenDomainPipeline(
            generator=generator,
            evidence_provider=provider,
            formal_checker=FormalChecker(formal_verifier),
            evidence_store=evidence_store,
            candidate_store=candidate_store,
            run_store=MemoryRunStore(),
            identity_reducer=identity_reducer,
            proof_certificate_store=InMemoryProofCertificateStore(),
            require_p_id_compositional_certificate=True,
        )
        request = OpenDomainRequest(
            "request:alpha-demo:deployment",
            request_claim,
            SCOPE_ID,
            "verify deployment identity before candidate admission",
            max_candidates=4,
        )

        result = pipeline.run_scoped(request, scope, tenant_ref=TENANT, now=NOW)
        if result.identity_lock_status != "LOCKED_WITHIN_SCOPE" or len(result.identity_bindings) != 1:
            raise RuntimeError("ALPHA_DEMO_P_ID_LOCK_NOT_ESTABLISHED")
        binding = result.identity_bindings[0]
        stored_identity = identity_record_store.get(binding.receipt_ref)
        if stored_identity is None or stored_identity.validate():
            raise RuntimeError("ALPHA_DEMO_P_ID_RECORD_READBACK_FAILED")
        certificate_payload = stored_identity.certificate_payload
        compositional_certificate = pipeline.proof_certificate_store.get(
            binding.compositional_certificate_digest,
        )
        if compositional_certificate is None or compositional_certificate.validate():
            raise RuntimeError("ALPHA_DEMO_COMPOSITIONAL_CERTIFICATE_INVALID")
        if not result.candidates or not result.candidates[0].admissible:
            raise RuntimeError("ALPHA_DEMO_OPEN_DOMAIN_CANDIDATE_NOT_ADMITTED")

        recovered = pipeline.run_scoped(
            request, scope, tenant_ref=TENANT, now=NOW + timedelta(minutes=1),
        )
        if (
            recovered.identity_bindings != result.identity_bindings
            or recovered.identity_lock_status != result.identity_lock_status
            or generator.calls != 1
            or provider.calls != 1
        ):
            raise RuntimeError("ALPHA_DEMO_IDEMPOTENT_RECOVERY_FAILED")

        journal = pipeline.run_store.get(request.request_id)

        # Bind the proven P_id identity into the structural-operation runtime.
        # This stage evaluates P_task and P_exec constraints but never executes
        # an external side effect or grants execution authorization.
        operation = OperationContract(
            "operation:move-auth-service",
            "1.0.0",
            ("Deployment",),
            "Deployment",
            (IdentityChangePolicy.PRESERVE,),
            ("P_task:target-host-available", "P_task:service-placement-policy"),
            ("postcondition:service-placement-valid", "postcondition:deployment-identity-preserved"),
            "rule:deployment-service-placement",
            SCOPE_ID,
            "effect:move-auth-service",
            "error:deployment-placement",
            "cost:move-auth-service",
            reversible=True,
            footprint=OperationFootprint(
                read_set=("service:auth", "host:host-c"),
                write_set=("service:auth:placement",),
                side_effect_class=SideEffectClass.COMPENSATABLE,
                idempotency_scope=SCOPE_ID,
                idempotency_key_ref="idempotency:move-auth-service",
                compensation_ref="compensation:move-auth-service",
            ),
        )
        operation_authority = HMACOperationAuthorityVerifier(
            b"LCSE_ALPHA_DEMO_OPERATION_AUTHORITY_KEY_2026_12_23",
            "operation-authority:alpha-demo:v1",
        )
        operation_record = OperationDefinitionRecord(
            operation,
            "issuer:alpha-demo:operation",
            "role:deployment-operation-authority",
            "approval:alpha-demo:operation",
            "source:alpha-demo:operation-definition",
            "b" * 64,
            (NOW - timedelta(minutes=2)).isoformat(),
            (NOW - timedelta(minutes=1)).isoformat(),
            (NOW + timedelta(days=1)).isoformat(),
        )
        operation_receipt = operation_authority.sign(
            operation_record,
            action="PUBLISH",
            issued_at=(NOW - timedelta(minutes=1)).isoformat(),
            expires_at=(NOW + timedelta(days=1)).isoformat(),
        )
        operation_registry = OperationRegistry(operation_authority)
        operation_registry.register(operation_record, operation_receipt, now=NOW)

        input_structure = StructureSnapshot(
            ref=StructureRef(
                TARGET_REF, "Deployment", SCOPE_ID, 1, binding.identity_contract_ref,
            ),
            information=StructuralInformation(
                boundary={"scope": SCOPE_ID, "object_domain": scope.object_domain.snapshot_ref},
                internal_rules={"identity": "P_id locked within signed scope"},
                intrinsic_properties={"service_count": 3},
                position={"environment": "staging"},
                facts_and_situations={"as_of": NOW.isoformat()},
            ),
            attributes={"services": {"auth": {"host": "host-a"}, "api": {"host": "host-b"}}},
            # StructureSnapshot.evidence_refs names independently verifiable
            # EvidenceGraph records. P_id receipt/certificate refs are proof
            # artifacts and are carried separately by OperationRequest and the
            # signed P_id trust receipt; they are not EvidenceRecord identifiers.
            evidence_refs=tuple(sorted(stored_identity.certificate_payload["evidence_refs"])),
            identity_state=IdentityState.LOCKED,
        )
        target_contract = TargetStructureContract(
            TARGET_REF,
            "intent:move-auth-service-to-host-c",
            (
                "P_task:target-host-available",
                "P_task:service-placement-policy",
                "P_exec:host-capacity",
                "P_exec:provider-ready",
            ),
            "method:deployment-service-placement",
            "completion:deployment-readback-required",
            SCOPE_ID,
            result_contract_ref="result:deployment-placement",
        )
        meta_names = (
            "reference", "scope", "well_formedness", "identity", "core_requirements",
            "category_boundary", "relation_validity", "operation_validity",
            "change_validity", "target_requirements", "correspondence",
            "evidence_status", "verification",
        )
        meta_context = MetaLogicContext(
            **{name: CheckStatus.PASS for name in meta_names},
            m1_identity=CheckStatus.PASS,
            m2_noncontradiction=CheckStatus.PASS,
            m3_excluded_middle=CheckStatus.PASS,
            m3_identity_check=CheckStatus.PASS,
            m3_complement_exhaustiveness=CheckStatus.PASS,
        )
        base_constraints = ConstraintContext(
            identity_constraint_refs=(
                binding.receipt_ref, binding.compositional_certificate_ref,
            ),
            task_constraint_refs=(
                "P_task:target-host-available",
                "P_task:service-placement-policy",
            ),
            execution_constraint_refs=("P_exec:host-capacity", "P_exec:provider-ready"),
            execution_applicable=True,
            identity_status=CheckStatus.PASS,
            task_status=CheckStatus.PASS,
            execution_status=CheckStatus.PASS,
        )

        operation_proposals = {}

        class OperationDomain:
            def propose(self, operation_request):
                if operation_request.nmind_id == "nmind:identity-break":
                    output_ref = replace(
                        input_structure.ref,
                        structure_id="deployment:substituted",
                        version=1,
                    )
                    output = replace(
                        input_structure,
                        ref=output_ref,
                        lineage=(TARGET_REF,),
                        identity_state=IdentityState.BROKEN,
                    )
                else:
                    output = replace(
                        input_structure,
                        ref=replace(input_structure.ref, version=2),
                        attributes={"services": {
                            "auth": {"host": "host-c"},
                            "api": {"host": "host-b"},
                        }},
                        identity_state=IdentityState.LOCKED,
                    )
                rule_snapshot_ref = operation.domain_rule_ref
                rule_snapshot_digest = digest({
                    "rule_ref": rule_snapshot_ref,
                    "semantic_version": operation.semantic_version,
                    "scope_id": operation.scope_id,
                })
                postcondition_witnesses = (
                    build_postcondition_witness(
                        condition_ref="postcondition:service-placement-valid",
                        output=output,
                        attribute_path=("attributes", "services", "auth", "host"),
                        expected_value="host-c",
                        evidence_refs=output.evidence_refs,
                        rule_snapshot_ref=rule_snapshot_ref,
                        rule_snapshot_digest=rule_snapshot_digest,
                        checker_ref="checker:postcondition:independent:alpha-demo",
                        checker_version="1.0.0",
                    ),
                    build_postcondition_witness(
                        condition_ref="postcondition:deployment-identity-preserved",
                        output=output,
                        attribute_path=("identity_state",),
                        expected_value="LOCKED",
                        evidence_refs=output.evidence_refs,
                        rule_snapshot_ref=rule_snapshot_ref,
                        rule_snapshot_digest=rule_snapshot_digest,
                        checker_ref="checker:postcondition:independent:alpha-demo",
                        checker_version="1.0.0",
                    ),
                )
                readback_contract = build_readback_contract(
                    result_contract_ref=target_contract.result_contract_ref,
                    scope_id=operation.scope_id,
                    target_ref=target_contract.target_ref,
                    output_structure_refs=(output.ref.structure_id,),
                    postcondition_refs=operation.postcondition_ids,
                    provider_ref="provider:deployment:independent-readback",
                    verifier_ref="verifier:deployment:readback",
                )
                proposal = DomainProposal(
                    (output,),
                    CheckStatus.PASS,
                    CheckStatus.PASS,
                    CheckStatus.PASS,
                    CheckStatus.PASS,
                    postcondition_witnesses=postcondition_witnesses,
                    readback_contract=readback_contract,
                    postcondition_contract_required=True,
                )
                operation_proposals[operation_request.nmind_id] = proposal
                return proposal

        class OperationMetaLogic:
            def evaluate(self, operation_request, proposal):
                return meta_context

        class OperationConstraints:
            def __init__(self, context):
                self.context = context
            def evaluate(self, operation_request):
                return self.context

        class PIdEvidence:
            def aggregate(self, evidence_refs, scope_id):
                required = {
                    binding.receipt_ref,
                    binding.compositional_certificate_ref,
                }
                if scope_id != SCOPE_ID or not required.issubset(set(evidence_refs)):
                    return FourValue.UNKNOWN
                cert = pipeline.proof_certificate_store.get(
                    binding.compositional_certificate_digest,
                )
                if cert is None or cert.validate():
                    return FourValue.CONFLICT
                node = cert.nodes[0]
                replay_snapshot = evidence_store.snapshot_for_claims(
                    scope.claim_refs, scope.scope_id, now=NOW,
                )
                node_claim = next(
                    (item for item in replay_snapshot.claims if item.claim_id == node.claim_ref),
                    None,
                )
                if node_claim is None:
                    return FourValue.UNKNOWN
                replay = PIdIdentityProofNodeVerifier(identity_reducer).verify_node(
                    node,
                    scope_snapshot=scope,
                    evidence_snapshot=replay_snapshot,
                    claim=node_claim,
                    now=NOW,
                )
                return FourValue.TRUE if replay.status == "PASS" else FourValue.CONFLICT

        def evaluate_operation(nmind_id, constraints):
            runtime = StructuralRuntime(
                domain=OperationDomain(),
                meta_logic=OperationMetaLogic(),
                constraints=OperationConstraints(constraints),
                evidence=PIdEvidence(),
                operation_registry=operation_registry,
            )
            op_request = OperationRequest(
                nmind_id,
                (input_structure,),
                operation,
                target_contract,
                IdentityChangePolicy.PRESERVE,
                tuple(sorted((
                    binding.receipt_ref,
                    binding.compositional_certificate_ref,
                ))),
            )
            return runtime.evaluate(op_request, now=NOW)

        accepted_operation = evaluate_operation("nmind:move-auth:accepted", base_constraints)
        task_rejected = evaluate_operation(
            "nmind:move-auth:task-rejected",
            replace(base_constraints, task_status=CheckStatus.FAIL),
        )
        execution_rejected = evaluate_operation(
            "nmind:move-auth:execution-rejected",
            replace(base_constraints, execution_status=CheckStatus.FAIL),
        )
        identity_break_rejected = evaluate_operation("nmind:identity-break", base_constraints)
        if (
            not accepted_operation.accepted_candidate
            or accepted_operation.executable
            or accepted_operation.authorization != "NOT_GRANTED"
            or accepted_operation.readback_status != "PENDING_EXTERNAL_READBACK"
            or not accepted_operation.readback_contract_ref
            or task_rejected.primary.verdict.value != "REJECTED"
            or execution_rejected.primary.verdict.value != "REJECTED"
            or identity_break_rejected.primary.verdict.value != "REJECTED"
        ):
            raise RuntimeError("ALPHA_DEMO_STRUCTURAL_OPERATION_ADMISSION_FAILED")

        report = {
            "demo": "LCSE NGM bounded deployment P(S) -> OpenDomain",
            "mode": "local_ephemeral_sqlite_and_memory_trust_stores",
            "deterministic": True,
            "scope": {
                "tenant_ref": TENANT,
                "scope_id": SCOPE_ID,
                "object_witness_count": len(WITNESSES),
                "semantic_predicate_count": len(PREDICATE_VALUES),
                "evidence_claim_count": len(claims),
                "evidence_snapshot_digest": identity_source_snapshot.snapshot_digest,
                "scope_digest": scope.scope_digest,
            },
            "p_id": {
                "status": result.identity_lock_status,
                "minimum_cardinality": certificate_payload["minimum_cardinality"],
                "selected_candidate_count": len(certificate_payload["selected"]),
                "negative_witness_refs": sorted(certificate_payload["negative_witnesses"]),
                "receipt_ref": binding.receipt_ref,
                "eag_ps_certificate_digest": binding.certificate_digest,
            },
            "proof_composition": {
                "node_kind": compositional_certificate.nodes[0].node_kind,
                "proof_ref": binding.compositional_proof_ref,
                "certificate_ref": binding.compositional_certificate_ref,
                "certificate_digest": binding.compositional_certificate_digest,
                "identity_evidence_refs": list(stored_identity.certificate_payload["evidence_refs"]),
            },
            "operation_admission": {
                "p_id_proof_replayed_as_identity_evidence": True,
                "preserve_identity_candidate_accepted": accepted_operation.accepted_candidate,
                "task_constraint_failure_rejected": task_rejected.primary.verdict.value == "REJECTED",
                "execution_constraint_failure_rejected": execution_rejected.primary.verdict.value == "REJECTED",
                "identity_break_under_preserve_policy_rejected": identity_break_rejected.primary.verdict.value == "REJECTED",
                "executable": accepted_operation.executable,
                "authorization": accepted_operation.authorization,
                "readback_status": accepted_operation.readback_status,
                "readback_contract_ref": accepted_operation.readback_contract_ref,
                "postcondition_status": accepted_operation.primary.verdict.value,
                "trace_stages": [item["stage"] for item in accepted_operation.trace],
            },
            "open_domain": {
                "overall_status": result.overall_status,
                "candidate_id": result.candidates[0].candidate_id,
                "candidate_state": result.candidates[0].state.value,
                "candidate_admissible": result.candidates[0].admissible,
                "candidate_generation_calls": generator.calls,
                "evidence_provider_calls": provider.calls,
                "journal_state": journal.state,
                "recovery_identity_binding_unchanged": recovered.identity_bindings == result.identity_bindings,
            },
            "limitations": [
                "The proof is finite and local to the frozen witness universe, candidate language, evidence, rule snapshot and resource budget.",
                "This local demo uses ephemeral SQLite and in-memory identity, contract, certificate and run-journal stores.",
                "PostgreSQL tenant-RLS persistence and recovery are independently covered by the dedicated PostgreSQL 16 E2E test.",
                "The external readback contract is bound but remains PENDING_EXTERNAL_READBACK; no provider was invoked and no external side effect occurred.",
                "P_task/P_exec operation execution, all ecological relation semantics and Production GA are not claimed by this demo.",
            ],
        }

        context = {
            "temp_root": Path(temp_dir),
            "now": NOW,
            "tenant_ref": TENANT,
            "scope_id": SCOPE_ID,
            "semantic_version": SEMANTIC_VERSION,
            "scope": scope,
            "evidence_store": evidence_store,
            "evidence_verifier": evidence_verifier,
            "revocation_verifier": revocation_verifier,
            "identity_reducer": identity_reducer,
            "identity_record_store": identity_record_store,
            "identity_source_snapshot": identity_source_snapshot,
            "binding": binding,
            "stored_identity": stored_identity,
            "compositional_certificate": compositional_certificate,
            "proof_certificate_store": pipeline.proof_certificate_store,
            "pipeline": pipeline,
            "request": request,
            "result": result,
            "recovered": recovered,
            "journal": journal,
            "input_structure": input_structure,
            "accepted_proposal": operation_proposals["nmind:move-auth:accepted"],
            "accepted_output": operation_proposals["nmind:move-auth:accepted"].candidate_outputs[0],
            "accepted_operation": accepted_operation,
            "operation": operation,
            "operation_registry": operation_registry,
            "target_contract": target_contract,
            "meta_context": meta_context,
            "base_constraints": base_constraints,
            "readback_contract": operation_proposals["nmind:move-auth:accepted"].readback_contract,
            "postcondition_witnesses": operation_proposals["nmind:move-auth:accepted"].postcondition_witnesses,
            "candidate": candidate,
            "identity_contract": contract,
        }
        if include_context:
            return report, context
        return report



def main() -> None:
    print(json.dumps(run_demo(), ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
