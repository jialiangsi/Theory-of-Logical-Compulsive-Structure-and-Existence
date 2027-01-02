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
    digest, evaluate_candidate_table, generate_finite_candidates,
    mark_generation_incomplete, solve_ps,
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
    candidate_generator_ref: str
    candidate_generator_version: str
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
    predicate_batch_digest: str = ""
    precision_ref: str = ""

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        required = (
            self.projection_ref, self.tenant_ref, self.scope_digest,
            self.target_structure_ref, self.identity_contract_ref, self.candidate_language_ref,
            self.candidate_language_version, self.candidate_generator_ref,
            self.candidate_generator_version, self.generation_manifest_digest,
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
        if self.predicate_batch_digest and not re.fullmatch(r"[0-9a-f]{64}", self.predicate_batch_digest):
            issues.append("PS_PROJECTION_PREDICATE_BATCH_DIGEST_INVALID")
        if self.predicate_batch_digest and (
            not isinstance(self.precision_ref, str) or not self.precision_ref
        ):
            issues.append("PS_PROJECTION_PREDICATE_BATCH_PRECISION_BINDING_INVALID")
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
            "candidate_generator_ref": self.candidate_generator_ref,
            "candidate_generator_version": self.candidate_generator_version,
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
        if self.predicate_batch_digest:
            body["predicate_batch_digest"] = self.predicate_batch_digest
            body["precision_ref"] = self.precision_ref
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




def _source_value(value: Any) -> Any:
    if isinstance(value, FourValue):
        return {"__four__": value.name}
    if isinstance(value, Mapping):
        return {str(key): _source_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_source_value(item) for item in value]
    return value


@dataclass(frozen=True)
class PSReductionSourceSnapshot:
    """Authenticated, immutable source projection inputs for one participant."""

    source_snapshot_ref: str
    tenant_ref: str
    scope_digest: str
    target_structure_ref: str
    identity_contract_ref: str
    logic_layer_ref: str
    precision_ref: str
    limiting_standard_ref: str
    application_range_ref: str
    time_window_ref: str
    rank_ref: str
    candidate_language_ref: str
    candidate_language_version: str
    candidate_generator_ref: str
    candidate_generator_version: str
    schema: tuple[tuple[str, str], ...]
    constants: tuple[tuple[str, tuple[Any, ...]], ...]
    candidate_language_complete: bool
    universe: tuple[str, ...]
    target_extension: tuple[str, ...]
    rows: tuple[tuple[str, tuple[tuple[str, Any], ...]], ...]
    evidence_refs: tuple[str, ...]
    source_evidence_snapshot_digest: str
    scope_evidence_snapshot_digest: str
    rule_snapshot_ref: str
    rule_version: str
    rule_snapshot_digest: str
    predicate_batch_digest: str = ""

    def body(self) -> dict[str, Any]:
        body = {
            "source_snapshot_ref": self.source_snapshot_ref,
            "tenant_ref": self.tenant_ref,
            "scope_digest": self.scope_digest,
            "target_structure_ref": self.target_structure_ref,
            "identity_contract_ref": self.identity_contract_ref,
            "logic_layer_ref": self.logic_layer_ref,
            "precision_ref": self.precision_ref,
            "limiting_standard_ref": self.limiting_standard_ref,
            "application_range_ref": self.application_range_ref,
            "time_window_ref": self.time_window_ref,
            "rank_ref": self.rank_ref,
            "candidate_language_ref": self.candidate_language_ref,
            "candidate_language_version": self.candidate_language_version,
            "candidate_generator_ref": self.candidate_generator_ref,
            "candidate_generator_version": self.candidate_generator_version,
            "schema": self.schema,
            "constants": _source_value(self.constants),
            "candidate_language_complete": self.candidate_language_complete,
            "universe": self.universe,
            "target_extension": self.target_extension,
            "rows": [
                (object_ref, tuple((field, _source_value(value)) for field, value in fields))
                for object_ref, fields in self.rows
            ],
            "evidence_refs": self.evidence_refs,
            "source_evidence_snapshot_digest": self.source_evidence_snapshot_digest,
            "scope_evidence_snapshot_digest": self.scope_evidence_snapshot_digest,
            "rule_snapshot_ref": self.rule_snapshot_ref,
            "rule_version": self.rule_version,
            "rule_snapshot_digest": self.rule_snapshot_digest,
        }
        if self.predicate_batch_digest:
            body["predicate_batch_digest"] = self.predicate_batch_digest
        return body

    @property
    def source_digest(self) -> str:
        return digest(self.body())

    def validate(self) -> tuple[str, ...]:
        issues: list[str] = []
        required = (
            self.source_snapshot_ref, self.tenant_ref, self.scope_digest,
            self.target_structure_ref, self.identity_contract_ref,
            self.logic_layer_ref, self.precision_ref, self.limiting_standard_ref,
            self.application_range_ref, self.time_window_ref, self.rank_ref,
            self.candidate_language_ref, self.candidate_language_version,
            self.candidate_generator_ref, self.candidate_generator_version,
            self.rule_snapshot_ref, self.rule_version,
        )
        if any(not isinstance(value, str) or not value.strip() for value in required):
            issues.append("PS_SOURCE_SNAPSHOT_REQUIRED_BINDING_MISSING")
        for name, value in (
            ("scope", self.scope_digest),
            ("source_evidence", self.source_evidence_snapshot_digest),
            ("scope_evidence", self.scope_evidence_snapshot_digest),
            ("rule", self.rule_snapshot_digest),
        ):
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
                issues.append("PS_SOURCE_SNAPSHOT_" + name.upper() + "_DIGEST_INVALID")
        if type(self.candidate_language_complete) is not bool:
            issues.append("PS_SOURCE_SNAPSHOT_LANGUAGE_COMPLETENESS_INVALID")
        if self.predicate_batch_digest and not re.fullmatch(r"[0-9a-f]{64}", self.predicate_batch_digest):
            issues.append("PS_SOURCE_SNAPSHOT_PREDICATE_BATCH_DIGEST_INVALID")
        if (not isinstance(self.schema, tuple) or not self.schema
            or tuple(sorted(self.schema)) != self.schema
            or len({item[0] for item in self.schema if isinstance(item, tuple) and item}) != len(self.schema)
            or any(not isinstance(item, tuple) or len(item) != 2
                   or not isinstance(item[0], str) or not item[0]
                   or not isinstance(item[1], str) or not item[1] for item in self.schema)):
            issues.append("PS_SOURCE_SNAPSHOT_SCHEMA_INVALID")
        if (not isinstance(self.constants, tuple)
            or tuple(sorted(self.constants, key=lambda item: item[0] if isinstance(item, tuple) and item else "")) != self.constants
            or any(not isinstance(item, tuple) or len(item) != 2
                   or not isinstance(item[0], str) or not isinstance(item[1], tuple)
                   for item in self.constants)):
            issues.append("PS_SOURCE_SNAPSHOT_CONSTANTS_INVALID")
        if (not isinstance(self.universe, tuple) or not self.universe
            or tuple(sorted(self.universe)) != self.universe
            or len(self.universe) != len(set(self.universe))):
            issues.append("PS_SOURCE_SNAPSHOT_UNIVERSE_INVALID")
        if (not isinstance(self.target_extension, tuple) or not self.target_extension
            or tuple(sorted(self.target_extension)) != self.target_extension
            or len(self.target_extension) != len(set(self.target_extension))
            or not set(self.target_extension).issubset(set(self.universe))
            or self.target_structure_ref not in self.target_extension):
            issues.append("PS_SOURCE_SNAPSHOT_TARGET_EXTENSION_INVALID")
        if (not isinstance(self.rows, tuple)
            or tuple(sorted(self.rows, key=lambda item: item[0] if isinstance(item, tuple) and item else "")) != self.rows):
            issues.append("PS_SOURCE_SNAPSHOT_ROWS_INVALID")
        else:
            row_refs = []
            expected_fields = tuple(item[0] for item in self.schema) if isinstance(self.schema, tuple) else ()
            for item in self.rows:
                if (not isinstance(item, tuple) or len(item) != 2
                    or not isinstance(item[0], str) or not isinstance(item[1], tuple)):
                    issues.append("PS_SOURCE_SNAPSHOT_ROW_INVALID")
                    continue
                row_refs.append(item[0])
                fields = item[1]
                field_refs = tuple(field[0] for field in fields if isinstance(field, tuple) and len(field) == 2)
                if (len(field_refs) != len(fields) or field_refs != expected_fields
                    or tuple(sorted(fields, key=lambda field: field[0] if isinstance(field, tuple) and field else "")) != fields):
                    issues.append("PS_SOURCE_SNAPSHOT_ROW_FIELDS_INVALID")
            if row_refs != list(self.universe):
                issues.append("PS_SOURCE_SNAPSHOT_ROWS_UNIVERSE_MISMATCH")
        if (not isinstance(self.evidence_refs, tuple)
            or tuple(sorted(self.evidence_refs)) != self.evidence_refs
            or len(self.evidence_refs) != len(set(self.evidence_refs))
            or any(not isinstance(value, str) or not value for value in self.evidence_refs)):
            issues.append("PS_SOURCE_SNAPSHOT_EVIDENCE_REFS_INVALID")
        if not isinstance(self.source_snapshot_ref, str) or not self.source_snapshot_ref.strip():
            issues.append("PS_SOURCE_SNAPSHOT_REF_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class PSIdentityTargetContractRenewalRequest:
    """Exact-scope request for an independent authority to issue a fresh P_id contract."""

    tenant_ref: str
    scope_id: str
    scope_digest: str
    target_structure_ref: str
    object_domain_digest: str
    semantic_version: str
    precision_ref: str
    logic_layer_ref: str
    limiting_standard_ref: str
    application_range_ref: str
    time_window_ref: str
    rank_ref: str
    source_evidence_snapshot_digest: str
    scope_evidence_snapshot_digest: str
    rule_snapshot_ref: str
    rule_version: str
    rule_snapshot_digest: str

    @classmethod
    def from_scope(
        cls, scope: OpenDomainScopeSnapshot, target_structure_ref: str,
        source_evidence_snapshot_digest: str,
    ) -> "PSIdentityTargetContractRenewalRequest":
        identity_scope = scope.to_identity_local_scope(target_structure_ref)
        request = cls(
            tenant_ref=scope.tenant_ref,
            scope_id=scope.scope_id,
            scope_digest=identity_scope.scope_digest,
            target_structure_ref=target_structure_ref,
            object_domain_digest=scope.object_domain.snapshot_digest,
            semantic_version=scope.semantic_domain.semantic_version,
            precision_ref=scope.semantic_domain.precision_ref,
            logic_layer_ref=scope.logic_layer_ref,
            limiting_standard_ref=scope.limiting_standard_ref,
            application_range_ref=scope.application_range_ref,
            time_window_ref=scope.time_window_ref,
            rank_ref=scope.rank_ref,
            source_evidence_snapshot_digest=source_evidence_snapshot_digest,
            scope_evidence_snapshot_digest=scope.evidence_domain.snapshot_digest,
            rule_snapshot_ref=scope.rule_snapshot_ref,
            rule_version=scope.rule_version,
            rule_snapshot_digest=dict(scope.parameter_digests).get("rule_snapshot", ""),
        )
        if request.validate():
            raise ValueError("P_ID_CONTRACT_RENEWAL_REQUEST_INVALID")
        return request

    @property
    def request_ref(self) -> str:
        return "ps-identity-contract-renewal-sha256:" + digest(asdict(self))

    def expected_contract_binding(self) -> dict[str, str]:
        return {
            "tenant_ref": self.tenant_ref,
            "scope_id": self.scope_id,
            "scope_digest": self.scope_digest,
            "target_structure_ref": self.target_structure_ref,
            "object_domain_digest": self.object_domain_digest,
            "semantic_version": self.semantic_version,
            "precision_ref": self.precision_ref,
            "logic_layer_ref": self.logic_layer_ref,
            "limiting_standard_ref": self.limiting_standard_ref,
            "application_range_ref": self.application_range_ref,
            "time_window_ref": self.time_window_ref,
            "rank_ref": self.rank_ref,
            "source_evidence_snapshot_digest": self.source_evidence_snapshot_digest,
            "scope_evidence_snapshot_digest": self.scope_evidence_snapshot_digest,
            "rule_snapshot_ref": self.rule_snapshot_ref,
            "rule_version": self.rule_version,
            "rule_snapshot_digest": self.rule_snapshot_digest,
        }

    def validate(self) -> tuple[str, ...]:
        issues = []
        required = (
            self.tenant_ref, self.scope_id, self.target_structure_ref,
            self.semantic_version, self.precision_ref, self.logic_layer_ref,
            self.limiting_standard_ref, self.application_range_ref,
            self.time_window_ref, self.rank_ref, self.rule_snapshot_ref,
            self.rule_version,
        )
        if any(not isinstance(value, str) or not value.strip() for value in required):
            issues.append("P_ID_CONTRACT_RENEWAL_REQUIRED_BINDING_INVALID")
        for name, value in (
            ("scope", self.scope_digest),
            ("object_domain", self.object_domain_digest),
            ("source_evidence", self.source_evidence_snapshot_digest),
            ("scope_evidence", self.scope_evidence_snapshot_digest),
            ("rule", self.rule_snapshot_digest),
        ):
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
                issues.append("P_ID_CONTRACT_RENEWAL_" + name.upper() + "_DIGEST_INVALID")
        return tuple(sorted(set(issues)))


class PSIdentityTargetContractRenewalRequired(ValueError):
    """Raised when the exact current P_id scope has no authority-signed contract."""

    def __init__(self, request: PSIdentityTargetContractRenewalRequest):
        if not isinstance(request, PSIdentityTargetContractRenewalRequest) or request.validate():
            raise ValueError("P_ID_CONTRACT_RENEWAL_REQUEST_INVALID")
        self.request = request
        super().__init__("P_ID_TARGET_CONTRACT_RENEWAL_REQUIRED:" + request.request_ref)


class PSReductionSourceResolver(Protocol):
    def resolve(
        self, scope: OpenDomainScopeSnapshot, evidence_snapshot: Any, *,
        target_structure_ref: str, now: datetime,
    ) -> PSReductionSourceSnapshot: ...

    def verify(
        self, source: PSReductionSourceSnapshot, scope: OpenDomainScopeSnapshot,
        evidence_snapshot: Any, *, target_structure_ref: str, now: datetime,
    ) -> bool: ...

    def verify_integrity(self) -> bool: ...
    def tenant_context(self) -> str: ...


class SnapshotPSReductionProjector:
    """Deterministic projector over an independently authenticated source resolver."""

    def __init__(self, resolver: PSReductionSourceResolver, *, max_candidate_nodes: int = 10000):
        for name in ("resolve", "verify", "verify_integrity", "tenant_context"):
            if not callable(getattr(resolver, name, None)):
                raise ValueError("PS_SOURCE_RESOLVER_DEPENDENCY_INVALID")
        if type(max_candidate_nodes) is not int or not 1 <= max_candidate_nodes <= 10000:
            raise ValueError("PS_SOURCE_CANDIDATE_NODE_BUDGET_INVALID")
        self.resolver = resolver
        self.max_candidate_nodes = max_candidate_nodes

    def tenant_context(self) -> str:
        return self.resolver.tenant_context()

    def verify_integrity(self) -> bool:
        return self.resolver.verify_integrity()

    def _project(
        self, scope: OpenDomainScopeSnapshot, evidence_snapshot: Any, *,
        target_structure_ref: str, now: datetime, generation: Any = None,
        proposal_batch_digest: str | None = None,
    ) -> PSReductionProjection:
        if self.tenant_context() != scope.tenant_ref:
            raise ValueError("PS_SOURCE_RESOLVER_TENANT_MISMATCH")
        resolve_kwargs = {"target_structure_ref": target_structure_ref, "now": now}
        if proposal_batch_digest is not None:
            if not isinstance(proposal_batch_digest, str) or not re.fullmatch(
                r"[0-9a-f]{64}", proposal_batch_digest,
            ):
                raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_DIGEST_INVALID")
            resolve_kwargs["proposal_batch_digest"] = proposal_batch_digest
        source = self.resolver.resolve(scope, evidence_snapshot, **resolve_kwargs)
        if not isinstance(source, PSReductionSourceSnapshot) or source.validate():
            raise ValueError("PS_SOURCE_SNAPSHOT_INVALID")
        parameter_digests = dict(scope.parameter_digests)
        if (
            source.tenant_ref != scope.tenant_ref
            or source.scope_digest != scope.to_identity_local_scope(target_structure_ref).scope_digest
            or source.target_structure_ref != target_structure_ref
            or source.logic_layer_ref != scope.logic_layer_ref
            or source.precision_ref != scope.semantic_domain.precision_ref
            or source.limiting_standard_ref != scope.limiting_standard_ref
            or source.application_range_ref != scope.application_range_ref
            or source.time_window_ref != scope.time_window_ref
            or source.rank_ref != scope.rank_ref
            or source.universe != tuple(sorted(item.object_ref for item in scope.object_domain.entries))
            or source.source_evidence_snapshot_digest != evidence_snapshot.snapshot_digest
            or source.scope_evidence_snapshot_digest != scope.evidence_domain.snapshot_digest
            or source.rule_snapshot_ref != scope.rule_snapshot_ref
            or source.rule_version != scope.rule_version
            or source.rule_snapshot_digest != parameter_digests.get("rule_snapshot")
            or not set(source.evidence_refs).issubset(
                {item.evidence_ref for item in scope.evidence_domain.entries}
            )
        ):
            raise ValueError("PS_SOURCE_SNAPSHOT_SCOPE_BINDING_MISMATCH")
        if self.resolver.verify(
            source, scope, evidence_snapshot,
            target_structure_ref=target_structure_ref, now=now,
        ) is not True:
            raise ValueError("PS_SOURCE_SNAPSHOT_PROVENANCE_VERIFICATION_FAILED")
        from .eag_ps import generate_finite_candidates
        if source.predicate_batch_digest:
            from .eag_ps_discovery import compile_predicate_cards
            proposal_store = getattr(self.resolver, "proposal_batch_store", None)
            if proposal_store is None:
                raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_STORE_REQUIRED")
            batch = proposal_store.get_by_digest(source.predicate_batch_digest)
            if (
                batch is None or batch.validate()
                or batch.batch_digest != source.predicate_batch_digest
                or batch.tenant_ref != source.tenant_ref
                or batch.scope_ref != source.scope_digest
                or batch.universe_digest != digest(source.universe)
                or batch.anchor.precision_ref != source.precision_ref
                or batch.anchor.version != source.candidate_language_version
                or any(
                    card.proposal.generator_ref != source.candidate_generator_ref
                    or card.proposal.generator_version != source.candidate_generator_version
                    for card in batch.cards
                )
            ):
                raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_BINDING_MISMATCH")
            compilation = compile_predicate_cards(
                batch.anchor, batch.cards,
                schema=dict(source.schema), constants=dict(source.constants),
                universe_refs=source.universe, max_nodes=self.max_candidate_nodes,
            )
            if compilation.batch != batch or compilation.validate():
                raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_BATCH_REPLAY_FAILED")
            generated = compilation.generation
        else:
            generated = generate_finite_candidates(
                dict(source.schema), dict(source.constants),
                max_nodes=self.max_candidate_nodes,
                generator=source.candidate_generator_ref,
                generator_version=source.candidate_generator_version,
            )
        if not source.candidate_language_complete and generated.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS:
            generated = mark_generation_incomplete(
                generated, reason="declared-language-incomplete",
            )
        if generation is not None and generation.manifest.manifest_hash != generated.manifest.manifest_hash:
            raise ValueError("PS_SOURCE_GENERATION_MANIFEST_MISMATCH")
        rows = [
            {"id": object_ref, **dict(fields)}
            for object_ref, fields in source.rows
        ]
        truth = evaluate_candidate_table(generated, rows)
        projection = PSReductionProjection(
            projection_ref="ps-projection-sha256:" + source.source_digest,
            tenant_ref=source.tenant_ref,
            scope_digest=source.scope_digest,
            target_structure_ref=source.target_structure_ref,
            identity_contract_ref=source.identity_contract_ref,
            candidate_language_ref=source.candidate_language_ref,
            candidate_language_version=source.candidate_language_version,
            candidate_generator_ref=source.candidate_generator_ref,
            candidate_generator_version=source.candidate_generator_version,
            schema=source.schema,
            constants=source.constants,
            generation_manifest_digest=generated.manifest.manifest_hash,
            universe=source.universe,
            target_extension=source.target_extension,
            truth_table=tuple(
                (candidate, tuple(sorted(values.items())))
                for candidate, values in sorted(truth.items())
            ),
            evidence_refs=source.evidence_refs,
            source_evidence_snapshot_digest=source.source_evidence_snapshot_digest,
            scope_evidence_snapshot_digest=source.scope_evidence_snapshot_digest,
            rule_snapshot_ref=source.rule_snapshot_ref,
            rule_version=source.rule_version,
            rule_snapshot_digest=source.rule_snapshot_digest,
            candidate_language_complete=(
                source.candidate_language_complete
                and generated.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
            ),
            predicate_batch_digest=source.predicate_batch_digest,
            precision_ref=source.precision_ref if source.predicate_batch_digest else "",
        )
        if projection.validate():
            raise ValueError("PS_REDUCTION_PROJECTION_INVALID")
        return projection

    def project(
        self, scope: OpenDomainScopeSnapshot, evidence_snapshot: Any, *,
        target_structure_ref: str, generation: Any, now: datetime,
    ) -> PSReductionProjection:
        return self._project(
            scope, evidence_snapshot, target_structure_ref=target_structure_ref,
            generation=generation, now=now,
        )

    def generation_for_projection(
        self, projection: PSReductionProjection,
    ) -> CandidateGeneration:
        """Reconstruct the exact finite generation, including a persisted proposal batch."""
        if not isinstance(projection, PSReductionProjection) or projection.validate():
            raise ValueError("P_ID_PROJECTION_FOR_GENERATION_INVALID")
        from .eag_ps import generate_finite_candidates, mark_generation_incomplete
        if projection.predicate_batch_digest:
            from .eag_ps_discovery import compile_predicate_cards
            proposal_store = getattr(self.resolver, "proposal_batch_store", None)
            if proposal_store is None:
                raise ValueError("PS_SOURCE_PREDICATE_PROPOSAL_STORE_REQUIRED")
            batch = proposal_store.get_by_digest(projection.predicate_batch_digest)
            if (
                batch is None or batch.validate()
                or batch.batch_digest != projection.predicate_batch_digest
                or batch.tenant_ref != projection.tenant_ref
                or batch.scope_ref != projection.scope_digest
                or batch.universe_digest != digest(projection.universe)
                or batch.anchor.precision_ref != projection.precision_ref
                or batch.anchor.version != projection.candidate_language_version
                or any(
                    card.proposal.generator_ref != projection.candidate_generator_ref
                    or card.proposal.generator_version != projection.candidate_generator_version
                    for card in batch.cards
                )
            ):
                raise ValueError("P_ID_PROPOSAL_BATCH_REPLAY_BINDING_MISMATCH")
            compilation = compile_predicate_cards(
                batch.anchor, batch.cards,
                schema=dict(projection.schema), constants=dict(projection.constants),
                universe_refs=projection.universe, max_nodes=self.max_candidate_nodes,
            )
            if compilation.batch != batch or compilation.validate():
                raise ValueError("P_ID_PROPOSAL_BATCH_REPLAY_FAILED")
            generated = compilation.generation
        else:
            generated = generate_finite_candidates(
                dict(projection.schema), dict(projection.constants),
                max_nodes=self.max_candidate_nodes,
                generator=projection.candidate_generator_ref,
                generator_version=projection.candidate_generator_version,
            )
        if (
            not projection.candidate_language_complete
            and generated.status is GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
        ):
            generated = mark_generation_incomplete(
                generated, reason="declared-language-incomplete",
            )
        if generated.manifest.manifest_hash != projection.generation_manifest_digest:
            raise ValueError("P_ID_GENERATION_MANIFEST_BINDING_MISMATCH")
        return generated


    def verify(
        self, projection: PSReductionProjection, scope: OpenDomainScopeSnapshot,
        evidence_snapshot: Any, *, target_structure_ref: str, generation: Any,
        now: datetime,
    ) -> bool:
        try:
            expected = self._project(
                scope, evidence_snapshot, target_structure_ref=target_structure_ref,
                generation=generation, now=now,
                proposal_batch_digest=projection.predicate_batch_digest or None,
            )
            return expected == projection
        except (TypeError, ValueError, KeyError, AttributeError):
            return False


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
    CONTRACT_RENEWAL_REQUIRED = "CONTRACT_RENEWAL_REQUIRED"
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
    contract_renewal_request: PSIdentityTargetContractRenewalRequest | None = None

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
        renewal_request: PSIdentityTargetContractRenewalRequest | None = None

        def result(status: str, *, ps_status: str = "", checker_status: str = "",
                   certificate_ref: str = "", receipt_ref: str = "",
                   receipt: PSIdentityReceiptV2 | None = None,
                   proof_record: LocalProofRecord | None = None) -> PSIdentityReductionResult:
            return PSIdentityReductionResult(
                status, scope_digest, target_ref, tuple(sorted(set(issues))),
                ps_status, checker_status, certificate_ref, receipt_ref, receipt,
                proof_record, renewal_request,
            )

        if not isinstance(instant, datetime) or instant.tzinfo is None:
            issues.append("P_ID_NOW_MUST_BE_TIMEZONE_AWARE")
            return result(PSIdentityLockStatus.REJECTED)
        if not isinstance(scope, OpenDomainScopeSnapshot) or scope.validate():
            issues.extend(scope.validate() if isinstance(scope, OpenDomainScopeSnapshot) else ("P_ID_SCOPE_INVALID",))
            return result(PSIdentityLockStatus.REJECTED)
        try:
            identity_scope = scope.to_identity_local_scope(target_ref)
        except (TypeError, ValueError):
            issues.append("P_ID_IDENTITY_SCOPE_PROJECTION_INVALID")
            return result(PSIdentityLockStatus.REJECTED)
        scope_digest = identity_scope.scope_digest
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
            projection = self.projector.project(
                scope, evidence_snapshot, target_structure_ref=target_ref,
                generation=None, now=instant,
            )
            if not isinstance(projection, PSReductionProjection) or projection.validate():
                issues.extend(projection.validate() if isinstance(projection, PSReductionProjection)
                              else ("P_ID_PROJECTION_TYPE_INVALID",))
                return result(PSIdentityLockStatus.REJECTED)
            generation_builder = getattr(self.projector, "generation_for_projection", None)
            if callable(generation_builder):
                generation = generation_builder(projection)
            elif projection.predicate_batch_digest:
                raise ValueError("P_ID_PROPOSAL_BATCH_PROJECTOR_UNSUPPORTED")
            else:
                from .eag_ps import generate_finite_candidates, mark_generation_incomplete
                generation = generate_finite_candidates(
                    dict(projection.schema), dict(projection.constants),
                    max_nodes=self.max_candidate_nodes,
                    generator=projection.candidate_generator_ref,
                    generator_version=projection.candidate_generator_version,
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
                return result(
                    PSIdentityLockStatus.BOUNDED_ONLY,
                    ps_status=(
                        PSStatus.SEARCH_INCOMPLETE.value
                        if not projection.candidate_language_complete
                        else solved.status.value
                    ),
                )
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
                "generator_ref": projection.candidate_generator_ref,
                "generator_version": projection.candidate_generator_version,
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
                scope=identity_scope,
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
            if (
                not isinstance(stored, PSIdentityRecord)
                or digest(asdict(stored)) != digest(asdict(record))
                or stored.validate()
                or self.record_store.verify_integrity() is not True
                or not self.receipt_verifier.verify(stored.receipt, expected, now=instant)
            ):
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
        except PSIdentityTargetContractRenewalRequired as exc:
            renewal_request = exc.request
            issues.append("P_ID_TARGET_CONTRACT_RENEWAL_REQUIRED:" + renewal_request.request_ref)
            return result(PSIdentityLockStatus.CONTRACT_RENEWAL_REQUIRED)
        except (TypeError, ValueError, KeyError, AttributeError, OverflowError) as exc:
            failure_code = str(exc)[:256]
            if failure_code.startswith("SUBPROCESS_PREDICATE_PROPOSAL_"):
                # A semantic-search worker failure is not evidence that the
                # target identity is false. Preserve the non-decision explicitly.
                issues.append("P_ID_SEMANTIC_SEARCH_INCOMPLETE:" + failure_code)
                return result(
                    PSIdentityLockStatus.INCONCLUSIVE,
                    ps_status=PSStatus.SEARCH_INCOMPLETE.value,
                )
            if re.fullmatch(r"(?:PS|P_ID)_[A-Z0-9_]+", failure_code):
                issues.append(failure_code)
            else:
                issues.append("P_ID_REDUCTION_FAILED:" + failure_code)
            return result(PSIdentityLockStatus.REJECTED)


    def has_current_contract(
        self, scope: OpenDomainScopeSnapshot, evidence_snapshot: Any, *,
        target_structure_ref: str, now: datetime,
    ) -> bool:
        """Check exact-scope authority contract availability without issuing a receipt."""
        if (
            not isinstance(scope, OpenDomainScopeSnapshot)
            or scope.validate()
            or not isinstance(now, datetime)
            or now.tzinfo is None
        ):
            raise ValueError("P_ID_CONTRACT_AVAILABILITY_INPUT_INVALID")
        try:
            projection = self.projector.project(
                scope, evidence_snapshot,
                target_structure_ref=target_structure_ref,
                generation=None, now=now,
            )
        except PSIdentityTargetContractRenewalRequired:
            return False
        except ValueError as exc:
            if str(exc) == "PS_SOURCE_IDENTITY_CONTRACT_NOT_FOUND":
                return False
            raise
        if not isinstance(projection, PSReductionProjection) or projection.validate():
            raise ValueError("P_ID_CONTRACT_AVAILABILITY_PROJECTION_INVALID")
        expected_scope = scope.to_identity_local_scope(target_structure_ref)
        if (
            projection.tenant_ref != scope.tenant_ref
            or projection.scope_digest != expected_scope.scope_digest
            or projection.target_structure_ref != target_structure_ref
            or projection.source_evidence_snapshot_digest != evidence_snapshot.snapshot_digest
            or projection.scope_evidence_snapshot_digest != scope.evidence_domain.snapshot_digest
            or projection.rule_snapshot_ref != scope.rule_snapshot_ref
            or projection.rule_version != scope.rule_version
            or projection.rule_snapshot_digest != dict(scope.parameter_digests).get("rule_snapshot")
        ):
            raise ValueError("P_ID_CONTRACT_AVAILABILITY_SCOPE_BINDING_INVALID")
        return True

    def verify_record(
        self, *, scope: OpenDomainScopeSnapshot, evidence_snapshot: Any,
        receipt_ref: str, now: datetime,
    ) -> tuple[str, ...]:
        """Independently replay a stored P_id certificate against its frozen scope.

        This is the verifier entry point for the typed P_id node in ProofCertificateV2.
        It never trusts the producer's status flag or the receipt signature alone.
        """
        issues: list[str] = []
        if (
            not isinstance(scope, OpenDomainScopeSnapshot)
            or not isinstance(receipt_ref, str)
            or not receipt_ref.startswith("p-id-receipt-sha256:")
            or not isinstance(now, datetime) or now.tzinfo is None
        ):
            return ("P_ID_REPLAY_INPUT_INVALID",)
        scope_issues = scope.validate()
        if scope_issues:
            return tuple(sorted(set(scope_issues)))
        try:
            if (
                self.record_store.tenant_context() != scope.tenant_ref
                or self.projector.tenant_context() != scope.tenant_ref
                or self.record_store.verify_integrity() is not True
                or self.projector.verify_integrity() is not True
            ):
                return ("P_ID_REPLAY_TRUST_STORE_INTEGRITY_OR_TENANT_FAILED",)
            record = self.record_store.get(receipt_ref)
            if not isinstance(record, PSIdentityRecord):
                return ("P_ID_REPLAY_RECORD_NOT_FOUND",)
            issues.extend(record.validate())
            receipt = record.receipt
            if record.tenant_ref != scope.tenant_ref or receipt.receipt_ref != receipt_ref:
                issues.append("P_ID_REPLAY_RECORD_REFERENCE_MISMATCH")
            target_ref = receipt.target_structure_ref
            if target_ref not in (scope.identity_target_refs or (scope.target_ref,)):
                issues.append("P_ID_REPLAY_TARGET_NOT_IN_SIGNED_SCOPE")
            identity_scope = scope.to_identity_local_scope(target_ref)
            projection = self.projector.project(
                scope, evidence_snapshot, target_structure_ref=target_ref,
                generation=None, now=now,
            )
            issues.extend(projection.validate())
            if (
                projection.tenant_ref != scope.tenant_ref
                or projection.scope_digest != identity_scope.scope_digest
                or projection.target_structure_ref != target_ref
                or projection.identity_contract_ref != receipt.identity_contract_ref
                or projection.source_evidence_snapshot_digest != evidence_snapshot.snapshot_digest
                or projection.scope_evidence_snapshot_digest != scope.evidence_domain.snapshot_digest
                or projection.rule_snapshot_ref != scope.rule_snapshot_ref
                or projection.rule_version != scope.rule_version
                or projection.rule_snapshot_digest != dict(scope.parameter_digests).get("rule_snapshot")
            ):
                issues.append("P_ID_REPLAY_PROJECTION_SCOPE_BINDING_MISMATCH")
            if projection.candidate_language_complete is not True:
                issues.append("P_ID_REPLAY_CANDIDATE_LANGUAGE_NOT_COMPLETE")
            generation_builder = getattr(self.projector, "generation_for_projection", None)
            if callable(generation_builder):
                generation = generation_builder(projection)
            elif projection.predicate_batch_digest:
                raise ValueError("P_ID_PROPOSAL_BATCH_PROJECTOR_UNSUPPORTED")
            else:
                from .eag_ps import generate_finite_candidates, mark_generation_incomplete
                generation = generate_finite_candidates(
                    dict(projection.schema), dict(projection.constants),
                    max_nodes=getattr(self.projector, "max_candidate_nodes", 10000),
                    generator=projection.candidate_generator_ref,
                    generator_version=projection.candidate_generator_version,
                )
                if not projection.candidate_language_complete:
                    generation = mark_generation_incomplete(
                        generation, reason="declared-language-incomplete",
                    )
            if generation.manifest.manifest_hash != projection.generation_manifest_digest:
                issues.append("P_ID_REPLAY_GENERATION_MANIFEST_MISMATCH")
            certificate_digest = digest(record.certificate_payload)
            language_digest = digest({
                "language_ref": projection.candidate_language_ref,
                "language_version": projection.candidate_language_version,
                "manifest_digest": generation.manifest.manifest_hash,
                "grammar_version": generation.manifest.grammar_version,
                "generator_ref": projection.candidate_generator_ref,
                "generator_version": projection.candidate_generator_version,
                "complete": projection.candidate_language_complete,
            })
            expected = {
                "tenant_ref": projection.tenant_ref,
                "target_structure_ref": target_ref,
                "identity_contract_ref": projection.identity_contract_ref,
                "scope_id": scope.scope_id,
                "scope_digest": identity_scope.scope_digest,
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
                "candidate_language_complete": "true",
                "generation_manifest_digest": generation.manifest.manifest_hash,
                "projection_digest": projection.projection_digest,
                "source_evidence_snapshot_digest": projection.source_evidence_snapshot_digest,
                "scope_evidence_snapshot_digest": projection.scope_evidence_snapshot_digest,
                "rule_snapshot_ref": projection.rule_snapshot_ref,
                "rule_version": projection.rule_version,
                "rule_snapshot_digest": projection.rule_snapshot_digest,
                "certificate_ref": "ps-certificate-sha256:" + certificate_digest,
                "certificate_digest": certificate_digest,
                "checker_ref": self.signer.checker_ref,
                "checker_version": self.checker_version,
                "issuer_ref": self.signer.issuer_ref,
                "verifier_id": self.signer.verifier_id,
            }
            receipt_body = receipt.body()
            for key, value in expected.items():
                if receipt_body.get(key) != value:
                    issues.append("P_ID_REPLAY_RECEIPT_FIELD_MISMATCH:" + key)
            if self.receipt_verifier.verify(receipt, expected, now=now) is not True:
                issues.append("P_ID_REPLAY_SIGNED_RECEIPT_VERIFICATION_FAILED")
            if record.projection_digest != projection.projection_digest:
                issues.append("P_ID_REPLAY_PROJECTION_DIGEST_MISMATCH")
            certificate_evidence_refs = record.certificate_payload.get("evidence_refs")
            if (
                not isinstance(certificate_evidence_refs, (tuple, list))
                or tuple(certificate_evidence_refs) != projection.evidence_refs
            ):
                issues.append("P_ID_REPLAY_CERTIFICATE_EVIDENCE_BINDING_MISMATCH")
            checked = check_ps_certificate_detailed(
                record.certificate_payload,
                generation=generation,
                universe=projection.universe,
                target=projection.target_extension,
                truth_table=projection.truth_table_mapping(),
                anchor_ref=scope.anchor_ref,
                scope_ref=identity_scope.scope_digest,
                evidence_refs=projection.evidence_refs,
                precision=scope.semantic_domain.precision_ref,
            )
            if checked.status is not PSCheckStatus.PASS:
                issues.append("P_ID_REPLAY_EAG_PS_CERTIFICATE_NOT_PASS")
            if self.record_store.get(receipt_ref) != record:
                issues.append("P_ID_REPLAY_RECORD_READBACK_MISMATCH")
        except (TypeError, ValueError, KeyError, AttributeError, OverflowError) as exc:
            code = str(exc)[:256]
            if re.fullmatch(r"(?:PS|P_ID)_[A-Z0-9_]+", code):
                issues.append(code)
            else:
                issues.append("P_ID_REPLAY_FAILED:" + code)
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class PIdIdentityNodeVerification:
    status: str
    issues: tuple[str, ...] = ()


@dataclass(frozen=True)
class PIdCounterfactualDenialVerification:
    status: str
    issues: tuple[str, ...] = ()
    projection_digest: str = ""
    candidate_language_digest: str = ""
    truth_table_digest: str = ""
    false_predicate_refs: tuple[str, ...] = ()


class PIdIdentityProofNodeVerifier:
    """Independent verifier for typed P_ID_IDENTITY leaves in ProofCertificateV2."""

    def __init__(self, identity_service: PSIdentityReductionService):
        if not isinstance(identity_service, PSIdentityReductionService):
            raise ValueError("P_ID_NODE_VERIFIER_SERVICE_INVALID")
        self.identity_service = identity_service

    def verify_node(
        self, node: Any, *, scope_snapshot: OpenDomainScopeSnapshot,
        evidence_snapshot: Any, claim: Any, now: datetime,
    ) -> PIdIdentityNodeVerification:
        from .proof_certificate_v2 import (
            P_ID_IDENTITY_NODE_KIND, P_ID_IDENTITY_RULE_DIGEST,
            P_ID_IDENTITY_RULE_REF, P_ID_IDENTITY_RULE_VERSION,
        )
        if (
            getattr(node, "node_kind", None) != P_ID_IDENTITY_NODE_KIND
            or getattr(node, "rule_ref", None) != P_ID_IDENTITY_RULE_REF
            or getattr(node, "rule_version", None) != P_ID_IDENTITY_RULE_VERSION
            or getattr(node, "rule_digest", None) != P_ID_IDENTITY_RULE_DIGEST
        ):
            return PIdIdentityNodeVerification(
                "FAIL", ("P_ID_NODE_RULE_BINDING_INVALID",),
            )
        output = getattr(node, "output_structure", {})
        assignment = output.get("assignment", {}) if isinstance(output, Mapping) else {}
        if not isinstance(assignment, Mapping):
            return PIdIdentityNodeVerification(
                "FAIL", ("P_ID_NODE_ASSIGNMENT_INVALID",),
            )
        receipt_ref = assignment.get("receipt_ref", "")
        target_ref = assignment.get("target_structure_ref", "")
        try:
            record = self.identity_service.record_store.get(receipt_ref)
        except Exception:
            return PIdIdentityNodeVerification(
                "INCONCLUSIVE", ("P_ID_NODE_RECORD_STORE_UNAVAILABLE",),
            )
        if not isinstance(record, PSIdentityRecord):
            return PIdIdentityNodeVerification(
                "INCONCLUSIVE", ("P_ID_NODE_RECORD_NOT_FOUND",),
            )
        receipt = record.receipt
        expected_proof_ref = (
            "proof:p-id:" + receipt_ref[len("p-id-receipt-sha256:"):]
            if isinstance(receipt_ref, str)
            and receipt_ref.startswith("p-id-receipt-sha256:") else ""
        )
        expected_certificate_ref = "ps-certificate-sha256:" + receipt.certificate_digest
        expected_bindings = {
            "identity_proof_ref": expected_proof_ref,
            "target_structure_ref": receipt.target_structure_ref,
            "identity_contract_ref": receipt.identity_contract_ref,
            "receipt_ref": receipt.receipt_ref,
            "certificate_ref": expected_certificate_ref,
            "certificate_digest": receipt.certificate_digest,
            "projection_digest": receipt.projection_digest,
            "scope_digest": receipt.scope_digest,
            "source_evidence_snapshot_digest": receipt.source_evidence_snapshot_digest,
            "scope_evidence_snapshot_digest": receipt.scope_evidence_snapshot_digest,
            "rule_snapshot_ref": receipt.rule_snapshot_ref,
            "rule_snapshot_digest": receipt.rule_snapshot_digest,
            "candidate_language_digest": receipt.candidate_language_digest,
            "checker_version": receipt.checker_version,
        }
        if any(assignment.get(key) != value for key, value in expected_bindings.items()):
            return PIdIdentityNodeVerification(
                "FAIL", ("P_ID_NODE_RECEIPT_BINDING_MISMATCH",),
            )
        if (
            target_ref not in (scope_snapshot.identity_target_refs or (scope_snapshot.target_ref,))
            or node.claim_ref != getattr(claim, "claim_id", None)
            or getattr(claim, "subject_ref", None) != target_ref
            or getattr(claim, "scope_id", None) != scope_snapshot.scope_id
            or output.get("structure_ref") != "structure:" + target_ref
            or output.get("effect") != "P_ID_LOCKED_WITHIN_SCOPE"
        ):
            return PIdIdentityNodeVerification(
                "FAIL", ("P_ID_NODE_SCOPE_OR_CLAIM_BINDING_MISMATCH",),
            )
        certificate_evidence_refs = record.certificate_payload.get("evidence_refs")
        if (
            not isinstance(certificate_evidence_refs, (tuple, list))
            or tuple(certificate_evidence_refs) != node.evidence_refs
        ):
            return PIdIdentityNodeVerification(
                "FAIL", ("P_ID_NODE_EVIDENCE_BINDING_MISMATCH",),
            )
        issues = self.identity_service.verify_record(
            scope=scope_snapshot, evidence_snapshot=evidence_snapshot,
            receipt_ref=receipt_ref, now=now,
        )
        if not issues:
            if "selected_predicate_refs_digest" in assignment:
                selected = record.certificate_payload.get("selected")
                if (
                    not isinstance(selected, (tuple, list))
                    or not selected
                    or tuple(selected) != tuple(sorted(set(selected)))
                    or digest(tuple(selected)) != assignment["selected_predicate_refs_digest"]
                ):
                    return PIdIdentityNodeVerification(
                        "FAIL", ("P_ID_NODE_SELECTED_PREDICATES_BINDING_MISMATCH",),
                    )
            return PIdIdentityNodeVerification("PASS")
        if set(issues).issubset({
            "P_ID_REPLAY_RECORD_NOT_FOUND",
            "P_ID_REPLAY_TRUST_STORE_INTEGRITY_OR_TENANT_FAILED",
            "P_ID_REPLAY_PROJECTION_FAILED",
            "P_ID_REPLAY_FAILED:EVIDENCE_SNAPSHOT_UNAVAILABLE",
        }):
            return PIdIdentityNodeVerification("INCONCLUSIVE", issues)
        return PIdIdentityNodeVerification("FAIL", issues)

    def verify_counterfactual_denial(
        self, *,
        scope_snapshot: OpenDomainScopeSnapshot,
        evidence_snapshot: Any,
        source_ref: str,
        denied_target_ref: str,
        denial_evidence_refs: tuple[str, ...],
        selected_predicate_refs: tuple[str, ...],
        expected_candidate_language_digest: str,
        expected_projection_digest: str,
        expected_truth_table_digest: str,
        expected_contract_ref: str = "",
        expected_relation_ref: str = "",
        denied_constraint_ref: str = "",
        expected_revocation_reason_code: str = "COUNTERFACTUAL_TARGET_DENIAL",
        counterfactual_frame: Any | None = None,
        now: datetime | None = None,
    ) -> PIdCounterfactualDenialVerification:
        """Recompute P_id under a scope-bound counterfactual frame.

        Empty denied_constraint_ref means ordinary target denial. A relation
        element frame removes one R(S_n) constraint while preserving its
        participant. A SOURCE_CORE_BREAKAGE frame instead preserves both the
        source object and its relation constraint, and counterfactually denies
        one selected Γ0 P(S) predicate under the frozen environment boundary.

        All modes reuse the configured P_id projector and existing signed
        contract/evidence/revocation authorities. This is not a second reducer.
        """
        instant = now or datetime.now(timezone.utc)

        def result(status: str, issue: str = "", *, projection: Any = None,
                   language_digest: str = "", table_digest: str = "",
                   false_refs: tuple[str, ...] = ()) -> PIdCounterfactualDenialVerification:
            return PIdCounterfactualDenialVerification(
                status,
                (issue,) if issue else (),
                getattr(projection, "projection_digest", ""),
                language_digest,
                table_digest,
                false_refs,
            )

        if not isinstance(instant, datetime) or instant.tzinfo is None:
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_NOW_INVALID")
        if not isinstance(scope_snapshot, OpenDomainScopeSnapshot):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SCOPE_INVALID")
        scope_issues = scope_snapshot.validate()
        if scope_issues:
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SCOPE_INVALID")
        snapshot_validator = getattr(evidence_snapshot, "validate", None)
        if not callable(snapshot_validator):
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_EVIDENCE_SNAPSHOT_UNAVAILABLE")
        snapshot_issues = snapshot_validator()
        if snapshot_issues:
            return result("REJECTED", "P_ID_COUNTERFACTUAL_EVIDENCE_SNAPSHOT_INVALID")
        if getattr(evidence_snapshot, "tenant_ref", None) != scope_snapshot.tenant_ref:
            return result("REJECTED", "P_ID_COUNTERFACTUAL_EVIDENCE_TENANT_MISMATCH")
        object_refs = tuple(sorted(
            item.object_ref for item in scope_snapshot.object_domain.entries
        ))
        source_core_denial = (
            getattr(counterfactual_frame, "denial_mode", "") == "SOURCE_CORE_BREAKAGE"
        )
        element_denial = bool(denied_constraint_ref) and not source_core_denial
        if (
            not isinstance(source_ref, str) or not source_ref
            or source_ref not in object_refs
            or not isinstance(denied_target_ref, str) or not denied_target_ref
            or (
                (element_denial or source_core_denial)
                and (
                    denied_target_ref != source_ref
                    or denied_target_ref not in object_refs
                )
            )
            or (not element_denial and not source_core_denial and denied_target_ref in object_refs)
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_OR_TARGET_DOMAIN_MISMATCH")
        if element_denial and (
            not isinstance(expected_relation_ref, str) or not expected_relation_ref
            or not isinstance(denied_constraint_ref, str)
            or not denied_constraint_ref.startswith("constraint:")
            or denied_target_ref not in (
                scope_snapshot.identity_target_refs or (scope_snapshot.target_ref,)
            )
            or any(
                item.constraint_ref == denied_constraint_ref
                and item.relation_ref == expected_relation_ref
                for item in scope_snapshot.relation_constraints
            )
            or not any(
                item.semantic_ref == expected_relation_ref and item.kind == "RELATION"
                for item in scope_snapshot.semantic_domain.bindings
            )
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_ELEMENT_DENIAL_SCOPE_BINDING_INVALID")
        if source_core_denial and (
            counterfactual_frame is None
            or counterfactual_frame.validate()
            or denied_target_ref != source_ref
            or source_ref not in scope_snapshot.identity_target_refs
            or not any(
                item.semantic_ref == expected_relation_ref and item.kind == "RELATION"
                for item in scope_snapshot.semantic_domain.bindings
            )
            or len(tuple(
                item for item in scope_snapshot.relation_constraints
                if item.relation_ref == expected_relation_ref
            )) != 1
            or counterfactual_frame.source_ref != source_ref
            or counterfactual_frame.denied_target_ref != denied_target_ref
            or counterfactual_frame.relation_ref != expected_relation_ref
            or counterfactual_frame.selected_core_predicate_refs != selected_predicate_refs
            or counterfactual_frame.denied_core_predicate_ref not in selected_predicate_refs
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_CORE_SCOPE_BINDING_INVALID")
        if not scope_snapshot.object_domain.is_closed_proven:
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_OBJECT_DOMAIN_NOT_CLOSED")
        if scope_snapshot.identity_lock_required and source_ref not in (
            scope_snapshot.identity_target_refs or (scope_snapshot.target_ref,)
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_NOT_IDENTITY_TARGET")
        if (
            not isinstance(denial_evidence_refs, tuple) or not denial_evidence_refs
            or denial_evidence_refs != tuple(sorted(set(denial_evidence_refs)))
            or any(not isinstance(ref, str) or not ref for ref in denial_evidence_refs)
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_DENIAL_EVIDENCE_REFS_INVALID")
        if (
            not isinstance(selected_predicate_refs, tuple) or not selected_predicate_refs
            or selected_predicate_refs != tuple(sorted(set(selected_predicate_refs)))
            or any(not isinstance(ref, str) or not ref for ref in selected_predicate_refs)
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SELECTED_PREDICATES_INVALID")
        if any(
            not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
            for value in (
                expected_candidate_language_digest,
                expected_projection_digest,
                expected_truth_table_digest,
            )
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_EXPECTED_DIGEST_INVALID")

        scope_evidence_refs = {
            item.evidence_ref for item in scope_snapshot.evidence_domain.entries
        }
        records = {
            item.evidence_id: item for item in evidence_snapshot.records
        }
        if (
            not set(denial_evidence_refs).issubset(scope_evidence_refs)
            or not set(denial_evidence_refs).issubset(records)
        ):
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_DENIAL_EVIDENCE_OUT_OF_SCOPE")
        claims = {item.claim_id: item for item in evidence_snapshot.claims}
        if element_denial:
            provenance_participant_refs = set(
                scope_snapshot.identity_target_refs or ()
            ) - {denied_target_ref}
            if not provenance_participant_refs:
                return result(
                    "REJECTED",
                    "P_ID_COUNTERFACTUAL_ELEMENT_PROVENANCE_PARTICIPANTS_MISSING",
                )
            target_evidence_refs = {
                record.evidence_id
                for record in evidence_snapshot.records
                if getattr(claims.get(record.claim_id), "subject_ref", None)
                    in provenance_participant_refs
            }
        elif source_core_denial:
            boundary = counterfactual_frame.environment_parameter_boundary
            parameter_ref = boundary.parameter_ref
            parameter_anchor_records = tuple(
                record for record in evidence_snapshot.records
                if isinstance(getattr(record, "payload", None), Mapping)
                and record.payload.get("environment_parameter_anchor") is True
                and record.payload.get("environment_parameter_ref") == parameter_ref
                and record.payload.get("environment_parameter_boundary_digest")
                    == boundary.boundary_digest
            )
            if not parameter_anchor_records:
                return result(
                    "INCONCLUSIVE",
                    "P_ID_COUNTERFACTUAL_SOURCE_CORE_PARAMETER_BOUNDARY_EVIDENCE_MISSING",
                )
            if any(
                record.payload.get("baseline_value_digest") != boundary.baseline_value_digest
                or record.payload.get("expanded_value_digest") != boundary.expanded_value_digest
                for record in parameter_anchor_records
            ):
                return result(
                    "REJECTED",
                    "P_ID_COUNTERFACTUAL_SOURCE_CORE_PARAMETER_BOUNDARY_EVIDENCE_MISMATCH",
                )
            target_evidence_refs = {
                record.evidence_id for record in parameter_anchor_records
            }
        else:
            target_evidence_refs = {
                record.evidence_id
                for record in evidence_snapshot.records
                if getattr(claims.get(record.claim_id), "subject_ref", None)
                    == denied_target_ref
            }
        if not target_evidence_refs:
            return result("REJECTED", "P_ID_COUNTERFACTUAL_TARGET_PROVENANCE_MISSING")
        denial_records = tuple(records[ref] for ref in denial_evidence_refs)
        if any(
            getattr(claims.get(record.claim_id), "subject_ref", None) != source_ref
            or getattr(record, "polarity", None) != "SUPPORTS"
            or not isinstance(getattr(record, "payload", None), Mapping)
            or record.payload.get("denied_target_ref") != denied_target_ref
            or (
                expected_relation_ref
                and record.payload.get("relation_ref") != expected_relation_ref
            )
            or (
                (element_denial or source_core_denial)
                and record.payload.get("denied_constraint_ref") != denied_constraint_ref
            )
            or not set(getattr(record, "provenance_refs", ())).intersection(target_evidence_refs)
            or (
                element_denial
                and (
                    not set(getattr(record, "provenance_refs", ())).issubset(
                        target_evidence_refs
                    )
                    or {
                        getattr(claims.get(records[ref].claim_id), "subject_ref", None)
                        for ref in getattr(record, "provenance_refs", ())
                        if ref in records
                    } != provenance_participant_refs
                )
            )
            or (
                source_core_denial
                and (
                    record.payload.get("denied_core_field_ref")
                        != getattr(claims.get(record.claim_id), "predicate_ref", None)
                    or record.payload.get("denied_core_predicate_ref")
                        != counterfactual_frame.denied_core_predicate_ref
                    or record.payload.get("denial_mode") != "SOURCE_CORE_BREAKAGE"
                    or record.payload.get("denied_core_predicate_ref")
                        != counterfactual_frame.denied_core_predicate_ref
                    or record.payload.get("environment_parameter_boundary_digest")
                        != counterfactual_frame.environment_parameter_boundary_digest
                    or record.payload.get("source_identity_receipt_ref")
                        != counterfactual_frame.source_identity_receipt_ref
                    or record.payload.get("source_identity_projection_digest")
                        != counterfactual_frame.source_identity_projection_digest
                    or record.payload.get("source_core_semantic_fact_digest")
                        != counterfactual_frame.source_core_semantic_fact_digest
                    or any(key in record.payload for key in (
                        "counterfactual_core_basis_digest",
                        "counterfactual_scope_digest",
                        "counterfactual_evidence_snapshot_digest",
                        "counterfactual_projection_digest",
                        "counterfactual_truth_table_digest",
                        "counterfactual_contract_ref",
                        "counterfactual_contract_payload",
                        "witness_digest",
                        "environment_denial_witness_digest",
                    ))
                    or not set(getattr(record, "provenance_refs", ()))
                        or not set(getattr(record, "provenance_refs", ())).issubset(
                            target_evidence_refs
                        )
                )
            )
            for record in denial_records
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_DENIAL_PROVENANCE_MISMATCH")

        source_evidence_refs = {
            record.evidence_id
            for record in evidence_snapshot.records
            if getattr(claims.get(record.claim_id), "subject_ref", None) == source_ref
        }
        evidence_domain_by_ref = {
            item.evidence_ref: item for item in scope_snapshot.evidence_domain.entries
        }
        if (
            not isinstance(expected_revocation_reason_code, str)
            or not expected_revocation_reason_code.strip()
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_REVOCATION_REASON_INVALID")
        revocation_receipts = tuple(
            receipt for receipt in getattr(evidence_snapshot, "revocation_receipts", ())
            if receipt.evidence_id in source_evidence_refs
            and receipt.reason_code == expected_revocation_reason_code
        )
        if not revocation_receipts:
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_SOURCE_EVIDENCE_NOT_REVOKED")
        revoked_source_refs = {item.evidence_id for item in revocation_receipts}
        if source_core_denial and (
            tuple(sorted(revoked_source_refs))
                != counterfactual_frame.revoked_source_identity_evidence_refs
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_CORE_REVOCATION_SET_MISMATCH")
        if not any(
            record.evidence_id in revoked_source_refs
            and record.polarity == "SUPPORTS"
            and evidence_domain_by_ref.get(record.evidence_id) is not None
            and evidence_domain_by_ref[record.evidence_id].status == "REVOKED"
            for record in evidence_snapshot.records
            if getattr(claims.get(record.claim_id), "subject_ref", None) == source_ref
        ):
            return result(
                "INCONCLUSIVE", "P_ID_COUNTERFACTUAL_SOURCE_SUPPORT_REVOCATION_UNPROVEN",
            )

        projector = self.identity_service.projector
        source_resolver = getattr(projector, "resolver", None)
        if (
            source_resolver is None
            or projector.verify_integrity() is not True
            or source_resolver.verify_integrity() is not True
            or projector.tenant_context() != scope_snapshot.tenant_ref
        ):
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_PROJECTOR_UNAVAILABLE")
        provenance_target_refs = {
            evidence_ref
            for record in denial_records
            for evidence_ref in getattr(record, "provenance_refs", ())
            if evidence_ref in target_evidence_refs
        }
        if not provenance_target_refs:
            return result("REJECTED", "P_ID_COUNTERFACTUAL_TARGET_EVIDENCE_PROVENANCE_MISSING")
        receipt_by_ref = {
            item.evidence_id: item for item in evidence_snapshot.verification_receipts
        }
        from .evidence import EvidenceGraph
        try:
            evidence_graph = EvidenceGraph(
                evidence_snapshot.claims,
                evidence_snapshot.records,
                verification_receipts=evidence_snapshot.verification_receipts,
                revocation_receipts=evidence_snapshot.revocation_receipts,
                verifier=source_resolver.evidence_verifier,
                revocation_verifier=source_resolver.revocation_verifier,
                source_snapshot_digest=evidence_snapshot.snapshot_digest,
                source_tenant_ref=scope_snapshot.tenant_ref,
            )
        except (TypeError, ValueError):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_EVIDENCE_GRAPH_INVALID")
        for evidence_ref in provenance_target_refs:
            if (
                evidence_domain_by_ref.get(evidence_ref) is None
                or evidence_domain_by_ref[evidence_ref].status != "ACTIVE"
                or not evidence_graph.verify_record(
                    evidence_ref, scope_snapshot.scope_id, now=instant,
                )
            ):
                return result("REJECTED", "P_ID_COUNTERFACTUAL_TARGET_EVIDENCE_NOT_VERIFIED")
        try:
            source = source_resolver.resolve(
                scope_snapshot, evidence_snapshot,
                target_structure_ref=source_ref, now=instant,
            )
            if (
                getattr(source, "target_structure_ref", None) != source_ref
                or getattr(source, "source_evidence_snapshot_digest", None)
                    != evidence_snapshot.snapshot_digest
                or getattr(source, "scope_evidence_snapshot_digest", None)
                    != scope_snapshot.evidence_domain.snapshot_digest
                or (
                    expected_contract_ref
                    and getattr(source, "identity_contract_ref", None) != expected_contract_ref
                )
                or not set(denial_evidence_refs).issubset(set(source.evidence_refs))
            ):
                return result("REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_BINDING_MISMATCH")
            projection = projector.project(
                scope_snapshot, evidence_snapshot,
                target_structure_ref=source_ref, generation=None, now=instant,
            )
            projection_issues = projection.validate()
            if projection_issues:
                return result("REJECTED", "P_ID_COUNTERFACTUAL_PROJECTION_INVALID")
            generation = projector.generation_for_projection(projection)
        except (TypeError, ValueError, KeyError, AttributeError, OverflowError) as exc:
            code = str(exc)[:160]
            if re.fullmatch(r"(?:PS|P_ID)_[A-Z0-9_]+", code):
                return result("INCONCLUSIVE", code)
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_RECOMPUTATION_UNAVAILABLE")

        language_digest = digest({
            "language_ref": projection.candidate_language_ref,
            "language_version": projection.candidate_language_version,
            "manifest_digest": projection.generation_manifest_digest,
            "grammar_version": generation.manifest.grammar_version,
            "generator_ref": projection.candidate_generator_ref,
            "generator_version": projection.candidate_generator_version,
            "complete": projection.candidate_language_complete,
        })
        if not projection.candidate_language_complete:
            return result(
                "INCONCLUSIVE", "P_ID_COUNTERFACTUAL_CANDIDATE_LANGUAGE_INCOMPLETE",
                projection=projection, language_digest=language_digest,
            )
        if (
            language_digest != expected_candidate_language_digest
            or projection.projection_digest != expected_projection_digest
        ):
            return result(
                "REJECTED", "P_ID_COUNTERFACTUAL_PROJECTION_BINDING_MISMATCH",
                projection=projection, language_digest=language_digest,
            )
        table = {
            candidate_ref: dict(values)
            for candidate_ref, values in projection.truth_table
        }
        if source_core_denial:
            # Candidate IDs are generated formula identities, not schema field
            # refs. Resolve the denied atom against the independently regenerated
            # language before accepting its evidence field binding. The record
            # intentionally omits the frame-basis digest: that digest commits the
            # evidence snapshot containing this record and would create a cycle.
            candidates_by_ref = {
                item.candidate_id: item for item in generation.candidates
            }
            denied_candidate = candidates_by_ref.get(
                counterfactual_frame.denied_core_predicate_ref
            )
            if (
                denied_candidate is None
                or any(
                    record.payload.get("denied_core_field_ref") != denied_candidate.field
                    or getattr(claims.get(record.claim_id), "predicate_ref", None)
                        != denied_candidate.field
                    or any(key in record.payload for key in (
                        "counterfactual_core_basis_digest",
                        "counterfactual_scope_digest",
                        "counterfactual_evidence_snapshot_digest",
                        "counterfactual_projection_digest",
                        "counterfactual_truth_table_digest",
                        "counterfactual_contract_ref",
                        "counterfactual_contract_payload",
                        "witness_digest",
                        "environment_denial_witness_digest",
                    ))
                    for record in denial_records
                )
            ):
                return result(
                    "REJECTED",
                    "P_ID_COUNTERFACTUAL_SOURCE_CORE_CANDIDATE_FIELD_BINDING_MISMATCH",
                    projection=projection, language_digest=language_digest,
                )
            denial_evidence_facts = [
                {
                    "evidence_ref": record.evidence_id,
                    "field_ref": denied_candidate.field,
                    "object_ref": claims[record.claim_id].object_ref,
                }
                for record in sorted(denial_records, key=lambda item: item.evidence_id)
            ]
            expected_source_core_semantic_fact_digest = digest({
                "schema": "lcse-r02-source-core-semantic-fact/1",
                "relation_ref": expected_relation_ref,
                "source_ref": source_ref,
                "source_identity_receipt_ref":
                    counterfactual_frame.source_identity_receipt_ref,
                "source_identity_projection_digest":
                    counterfactual_frame.source_identity_projection_digest,
                "denied_core_predicate_ref":
                    counterfactual_frame.denied_core_predicate_ref,
                "denied_core_field_ref": denied_candidate.field,
                "environment_parameter_boundary_digest":
                    counterfactual_frame.environment_parameter_boundary_digest,
                "baseline_value_digest":
                    counterfactual_frame.environment_parameter_boundary.baseline_value_digest,
                "expanded_value_digest":
                    counterfactual_frame.environment_parameter_boundary.expanded_value_digest,
                "denial_evidence_facts": denial_evidence_facts,
            })
            if (
                expected_source_core_semantic_fact_digest
                    != counterfactual_frame.source_core_semantic_fact_digest
                or any(
                    record.payload.get("source_core_semantic_fact_digest")
                        != expected_source_core_semantic_fact_digest
                    for record in denial_records
                )
            ):
                return result(
                    "REJECTED",
                    "P_ID_COUNTERFACTUAL_SOURCE_CORE_SEMANTIC_FACT_DIGEST_MISMATCH",
                    projection=projection, language_digest=language_digest,
                )
        if any(
            predicate_ref not in table
            or any(object_ref not in table[predicate_ref] for object_ref in projection.universe)
            for predicate_ref in selected_predicate_refs
        ):
            return result(
                "INCONCLUSIVE", "P_ID_COUNTERFACTUAL_SELECTED_PREDICATE_NOT_RECOMPUTED",
                projection=projection, language_digest=language_digest,
            )
        selected_table = tuple(
            (
                predicate_ref,
                tuple(
                    (object_ref, table[predicate_ref][object_ref].value)
                    for object_ref in projection.universe
                ),
            )
            for predicate_ref in selected_predicate_refs
        )
        table_digest = digest(selected_table)
        if table_digest != expected_truth_table_digest:
            return result(
                "REJECTED", "P_ID_COUNTERFACTUAL_TRUTH_TABLE_BINDING_MISMATCH",
                projection=projection, language_digest=language_digest,
                table_digest=table_digest,
            )
        source_values = tuple(
            table[predicate_ref][source_ref]
            for predicate_ref in selected_predicate_refs
        )
        if FourValue.CONFLICT in source_values:
            return result(
                "CONFLICT", "P_ID_COUNTERFACTUAL_SOURCE_PREDICATE_CONFLICT",
                projection=projection, language_digest=language_digest,
                table_digest=table_digest,
            )
        if FourValue.UNKNOWN in source_values:
            return result(
                "INCONCLUSIVE", "P_ID_COUNTERFACTUAL_SOURCE_PREDICATE_UNKNOWN",
                projection=projection, language_digest=language_digest,
                table_digest=table_digest,
            )
        false_refs = tuple(
            predicate_ref for predicate_ref in selected_predicate_refs
            if table[predicate_ref][source_ref] is FourValue.FALSE
        )
        if source_core_denial and (
            counterfactual_frame.counterfactual_projection_digest != projection.projection_digest
            or counterfactual_frame.counterfactual_truth_table_digest != table_digest
        ):
            return result(
                "REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_CORE_PROJECTION_BINDING_MISMATCH",
                projection=projection, language_digest=language_digest,
                table_digest=table_digest,
            )
        if source_core_denial and counterfactual_frame.denied_core_predicate_ref not in false_refs:
            return result(
                "REJECTED", "P_ID_COUNTERFACTUAL_DENIED_CORE_PREDICATE_NOT_FALSE",
                projection=projection, language_digest=language_digest,
                table_digest=table_digest,
            )
        if not false_refs:
            return result(
                "REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_CORE_SURVIVES_DENIAL",
                projection=projection, language_digest=language_digest,
                table_digest=table_digest,
            )
        return result(
            "PROVEN", projection=projection, language_digest=language_digest,
            table_digest=table_digest, false_refs=false_refs,
        )


    def verify_counterfactual_denial_node(
        self, node, source_reference_node, *,
        scope_snapshot: OpenDomainScopeSnapshot,
        evidence_snapshot: Any,
        claim: Any,
        denied_constraint_ref: str = "",
        counterfactual_relation_constraint_basis_digest: str = "",
        counterfactual_relation_basis_digest: str = "",
        counterfactual_frame: Any | None = None,
        now: datetime | None = None,
    ) -> PIdCounterfactualDenialVerification:
        """Replay a typed denial node from an authenticated P_ID receipt premise."""
        from .proof_certificate_v2 import (
            FINITE_RULE_NODE_KIND, P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND,
            ProofCertificateNodeV2,
        )
        from .ps_identity_sources import (
            EvidenceBackedPSReductionSourceResolver, PSIdentityTargetContractV1,
        )
        from .evidence import ClaimRecord
        import json
        from copy import copy

        def result(status: str, issue: str = ""):
            return PIdCounterfactualDenialVerification(
                status=status, issues=(issue,) if issue else (),
                projection_digest="", candidate_language_digest="",
                truth_table_digest="", false_predicate_refs=(),
            )

        instant = now or datetime.now(timezone.utc)
        if (
            not isinstance(node, ProofCertificateNodeV2)
            or node.node_kind != P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
            or not isinstance(source_reference_node, ProofCertificateNodeV2)
            or source_reference_node.node_kind != FINITE_RULE_NODE_KIND
            or source_reference_node.rule_ref != "rule:lcse.ecological.proof_reference.p_id"
            or not isinstance(scope_snapshot, OpenDomainScopeSnapshot)
            or scope_snapshot.validate()
            or not isinstance(getattr(evidence_snapshot, "snapshot_digest", None), str)
            or not isinstance(claim, ClaimRecord)
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_TYPED_INPUT_INVALID")
        assignment = node.output_structure.get("assignment", {})
        source_assignment = source_reference_node.output_structure.get("assignment", {})
        source_ref = assignment.get("source_ref")
        target_ref = assignment.get("denied_target_ref")
        relation_ref = assignment.get("relation_ref")
        assignment_denied_constraint_ref = assignment.get("denied_constraint_ref", "")
        assignment_relation_constraint_basis_digest = assignment.get(
            "counterfactual_relation_constraint_basis_digest", ""
        )
        assignment_relation_basis_digest = assignment.get(
            "counterfactual_relation_basis_digest", ""
        )
        source_core_mode = (
            getattr(counterfactual_frame, "denial_mode", "") == "SOURCE_CORE_BREAKAGE"
        )
        receipt_ref = assignment.get("source_identity_receipt_ref")
        proof_ref = assignment.get("source_identity_proof_ref")
        if (
            source_assignment.get("source_kind") != "P_ID_RECEIPT"
            or source_assignment.get("proof_ref") != proof_ref
            or source_assignment.get("participant_ref") != source_ref
            or source_assignment.get("source_scope_digest")
                != assignment.get("source_identity_scope_digest")
            or source_assignment.get("source_certificate_digest")
                != assignment.get("source_identity_certificate_digest")
            or source_assignment.get("source_contract_ref")
                != assignment.get("source_identity_contract_ref")
            or source_assignment.get("source_receipt_ref") != receipt_ref
            or claim.claim_id != node.claim_ref
            or claim.subject_ref != source_ref
            or claim.scope_id != scope_snapshot.scope_id
            or scope_snapshot.scope_digest != assignment.get("counterfactual_scope_digest")
            or evidence_snapshot.snapshot_digest
                != assignment.get("counterfactual_evidence_snapshot_digest")
            or assignment_denied_constraint_ref != denied_constraint_ref
            or assignment_relation_constraint_basis_digest
                != counterfactual_relation_constraint_basis_digest
            or assignment_relation_basis_digest != counterfactual_relation_basis_digest
            or (
                denied_constraint_ref
                and not source_core_mode
                and (
                    not isinstance(denied_constraint_ref, str)
                    or not denied_constraint_ref.startswith("constraint:")
                    or not re.fullmatch(r"[0-9a-f]{64}", counterfactual_relation_constraint_basis_digest)
                    or not re.fullmatch(r"[0-9a-f]{64}", counterfactual_relation_basis_digest)
                )
            )
            or (
                source_core_mode
                and (
                    counterfactual_frame is None
                    or counterfactual_frame.validate()
                    or denied_constraint_ref != counterfactual_frame.denied_constraint_ref
                    or not denied_constraint_ref.startswith("constraint:p-id-core:")
                    or assignment.get("denial_mode") != "SOURCE_CORE_BREAKAGE"
                    or assignment.get("denied_core_predicate_ref")
                        != counterfactual_frame.denied_core_predicate_ref
                    or assignment.get("source_identity_projection_digest")
                        != counterfactual_frame.source_identity_projection_digest
                    or assignment.get("environment_parameter_boundary_digest")
                        != counterfactual_frame.environment_parameter_boundary_digest
                    or assignment.get("counterfactual_core_basis_digest")
                        != counterfactual_frame.counterfactual_core_basis_digest
                    or assignment.get("source_core_semantic_fact_digest")
                        != counterfactual_frame.source_core_semantic_fact_digest
                    or assignment.get("revoked_source_identity_evidence_refs_digest")
                        != digest(counterfactual_frame.revoked_source_identity_evidence_refs)
                    or counterfactual_frame.source_identity_proof_ref != proof_ref
                    or counterfactual_frame.counterfactual_projection_digest
                        != assignment.get("counterfactual_projection_digest")
                    or counterfactual_frame.counterfactual_truth_table_digest
                        != assignment.get("counterfactual_truth_table_digest")
                    or counterfactual_frame.relation_ref != relation_ref
                    or counterfactual_frame.denied_target_ref != target_ref
                    or counterfactual_frame.source_ref != source_ref
                    or counterfactual_frame.scope_snapshot.scope_digest
                        != scope_snapshot.scope_digest
                    or counterfactual_frame.evidence_snapshot.snapshot_digest
                        != evidence_snapshot.snapshot_digest
                )
            )
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_REFERENCE_BINDING_MISMATCH")

        identity_service = self.identity_service
        record_store = identity_service.record_store
        try:
            if (
                record_store.verify_integrity() is not True
                or record_store.tenant_context() != scope_snapshot.tenant_ref
                or identity_service.projector.verify_integrity() is not True
            ):
                return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_STORE_UNAVAILABLE")
            source_record = record_store.get(receipt_ref)
        except Exception:
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_READBACK_UNAVAILABLE")
        if source_record is None:
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_RECORD_MISSING")
        if source_record.validate():
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_RECORD_INVALID")
        receipt = source_record.receipt
        if source_core_mode and (
            source_record.projection_digest != counterfactual_frame.source_identity_projection_digest
            or tuple(source_record.certificate_payload.get("selected", ()))
                != counterfactual_frame.selected_core_predicate_refs
            or receipt.scope_digest != counterfactual_frame.source_identity_scope_digest
            or receipt.certificate_digest != counterfactual_frame.source_identity_certificate_digest
            or receipt.identity_contract_ref != counterfactual_frame.source_identity_contract_ref
            or receipt.receipt_ref != counterfactual_frame.source_identity_receipt_ref
            or counterfactual_frame.denied_core_predicate_ref
                not in counterfactual_frame.selected_core_predicate_refs
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_CORE_IDENTITY_FRAME_MISMATCH")
        if (
            receipt.receipt_ref != receipt_ref
            or "proof:p-id:" + receipt_ref.removeprefix("p-id-receipt-sha256:") != proof_ref
            or receipt.target_structure_ref != source_ref
            or receipt.identity_contract_ref != assignment.get("source_identity_contract_ref")
            or receipt.scope_digest != assignment.get("source_identity_scope_digest")
            or receipt.certificate_digest != assignment.get("source_identity_certificate_digest")
            or receipt.candidate_language_digest
                != assignment.get("counterfactual_candidate_language_digest")
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_RECEIPT_BINDING_MISMATCH")
        try:
            if identity_service.receipt_verifier.verify(
                receipt, receipt.body(), now=instant,
            ) is not True:
                return result("REJECTED", "P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_RECEIPT_SIGNATURE_INVALID")
        except Exception:
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_SOURCE_IDENTITY_RECEIPT_VERIFICATION_UNAVAILABLE")

        selected = source_record.certificate_payload.get("selected", ())
        if (
            not isinstance(selected, (tuple, list))
            or not selected
            or any(not isinstance(item, str) or not item for item in selected)
            or tuple(selected) != tuple(sorted(set(selected)))
            or digest(tuple(selected))
                != assignment.get("counterfactual_selected_predicate_refs_digest")
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_SELECTED_PREDICATE_BINDING_MISMATCH")

        try:
            contract_payload = json.loads(assignment["counterfactual_contract_payload"])
            contract = PSIdentityTargetContractV1.from_payload(contract_payload)
        except (KeyError, TypeError, ValueError):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_CONTRACT_PAYLOAD_INVALID")
        if (
            contract.contract_ref != assignment.get("counterfactual_contract_ref")
            or contract.tenant_ref != scope_snapshot.tenant_ref
            or contract.scope_id != scope_snapshot.scope_id
            or contract.target_structure_ref != source_ref
            or contract.scope_digest
                != scope_snapshot.to_identity_local_scope(source_ref).scope_digest
            or contract.object_domain_digest != scope_snapshot.object_domain.snapshot_digest
            or contract.source_evidence_snapshot_digest != evidence_snapshot.snapshot_digest
            or contract.scope_evidence_snapshot_digest
                != scope_snapshot.evidence_domain.snapshot_digest
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_CONTRACT_SCOPE_BINDING_MISMATCH")

        source_resolver = getattr(identity_service.projector, "resolver", None)
        contract_verifier = getattr(source_resolver, "contract_verifier", None)
        evidence_verifier = getattr(source_resolver, "evidence_verifier", None)
        revocation_verifier = getattr(source_resolver, "revocation_verifier", None)
        if (
            source_resolver is None
            or not callable(getattr(contract_verifier, "verify", None))
            or evidence_verifier is None
            or revocation_verifier is None
            or source_resolver.verify_integrity() is not True
        ):
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_TRUST_VERIFIERS_UNAVAILABLE")
        if contract_verifier.verify(contract, contract.body(), now=instant) is not True:
            return result("REJECTED", "P_ID_COUNTERFACTUAL_CONTRACT_SIGNATURE_INVALID")

        class _CounterfactualContractStore:
            def tenant_context(self):
                return contract.tenant_ref

            def verify_integrity(self):
                return not contract.validate()

            def get(self, tenant_ref, scope_id, target_structure_ref, scope_digest, *, now):
                if (
                    tenant_ref == contract.tenant_ref
                    and scope_id == contract.scope_id
                    and target_structure_ref == contract.target_structure_ref
                    and scope_digest == contract.scope_digest
                ):
                    return contract
                return None

        try:
            denial_resolver = EvidenceBackedPSReductionSourceResolver(
                contract_store=_CounterfactualContractStore(),
                contract_verifier=contract_verifier,
                evidence_verifier=evidence_verifier,
                revocation_verifier=revocation_verifier,
                predicate_proposal_provider=getattr(
                    source_resolver, "predicate_proposal_provider", None,
                ),
                proposal_batch_store=getattr(source_resolver, "proposal_batch_store", None),
            )
            denial_service = copy(identity_service)
            denial_service.projector = SnapshotPSReductionProjector(
                denial_resolver,
                max_candidate_nodes=identity_service.projector.max_candidate_nodes,
            )
        except (TypeError, ValueError):
            return result("INCONCLUSIVE", "P_ID_COUNTERFACTUAL_PROJECTOR_CONTEXT_UNAVAILABLE")

        claims = {item.claim_id: item for item in getattr(evidence_snapshot, "claims", ())}
        records = {item.evidence_id: item for item in getattr(evidence_snapshot, "records", ())}
        denial_refs = []
        for evidence_ref in node.evidence_refs:
            evidence_record = records.get(evidence_ref)
            if evidence_record is None:
                continue
            evidence_claim = claims.get(evidence_record.claim_id)
            payload = evidence_record.payload
            if (
                evidence_claim is not None
                and evidence_claim.subject_ref == source_ref
                and isinstance(payload, Mapping)
                and payload.get("relation_ref") == relation_ref
                and payload.get("denied_target_ref") == target_ref
                and payload.get("denied_constraint_ref", "") == denied_constraint_ref
                and (
                    not source_core_mode
                    or (
                        payload.get("denied_core_field_ref")
                            == evidence_claim.predicate_ref
                        and payload.get("denial_mode") == "SOURCE_CORE_BREAKAGE"
                        and payload.get("denied_core_predicate_ref")
                            == counterfactual_frame.denied_core_predicate_ref
                        and payload.get("environment_parameter_boundary_digest")
                            == counterfactual_frame.environment_parameter_boundary_digest
                        and payload.get("source_identity_receipt_ref")
                            == counterfactual_frame.source_identity_receipt_ref
                        and payload.get("source_identity_proof_ref")
                            == counterfactual_frame.source_identity_proof_ref
                        and payload.get("source_identity_scope_digest")
                            == counterfactual_frame.source_identity_scope_digest
                        and payload.get("source_identity_certificate_digest")
                            == counterfactual_frame.source_identity_certificate_digest
                        and payload.get("source_identity_contract_ref")
                            == counterfactual_frame.source_identity_contract_ref
                        and payload.get("source_identity_receipt_ref")
                            == counterfactual_frame.source_identity_receipt_ref
                        and payload.get("source_identity_projection_digest")
                            == counterfactual_frame.source_identity_projection_digest
                        and payload.get("source_core_semantic_fact_digest")
                            == counterfactual_frame.source_core_semantic_fact_digest
                    )
                )
            ):
                denial_refs.append(evidence_ref)
        denial_refs = tuple(sorted(set(denial_refs)))
        if (
            not denial_refs
            or digest(denial_refs) != assignment.get("denial_evidence_refs_digest")
            or (
                source_core_mode
                and tuple(denial_refs) != counterfactual_frame.denial_evidence_refs
            )
        ):
            return result("REJECTED", "P_ID_COUNTERFACTUAL_DENIAL_EVIDENCE_REFERENCE_SET_INVALID")

        return PIdIdentityProofNodeVerifier(denial_service).verify_counterfactual_denial(
            scope_snapshot=scope_snapshot,
            evidence_snapshot=evidence_snapshot,
            source_ref=source_ref,
            denied_target_ref=target_ref,
            denial_evidence_refs=denial_refs,
            selected_predicate_refs=tuple(selected),
            expected_candidate_language_digest=assignment["counterfactual_candidate_language_digest"],
            expected_projection_digest=assignment["counterfactual_projection_digest"],
            expected_truth_table_digest=assignment["counterfactual_truth_table_digest"],
            expected_contract_ref=contract.contract_ref,
            expected_relation_ref=relation_ref,
            denied_constraint_ref=denied_constraint_ref,
            expected_revocation_reason_code=(
                counterfactual_frame.expected_revocation_reason_code
                if source_core_mode else (
                    "COUNTERFACTUAL_RELATION_ELEMENT_DENIAL"
                    if denied_constraint_ref else "COUNTERFACTUAL_TARGET_DENIAL"
                )
            ),
            counterfactual_frame=counterfactual_frame,
            now=instant,
        )
