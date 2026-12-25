"""Evidence-anchored semantic proposal boundary for bounded EAG-PS.

Semantic discovery may propose predicates, but only a typed, anchored card can
enter the finite formal confirmation kernel. A proposal batch is complete only
when it exactly covers the frozen finite grammar; a subset remains explicitly
GENERATION_INCOMPLETE and can yield at most a minimum within generated candidates.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping

MAX_PREDICATE_PROPOSAL_BATCH_BYTES = 4 * 1024 * 1024


from .eag_ps import (
    CandidateAtom,
    CandidateGeneration,
    CandidateManifest,
    GenerationStatus,
    GRAMMAR_VERSION,
    MAX_CANDIDATE_NODES,
    MAX_EVIDENCE_REFS,
    MAX_UNIVERSE_OBJECTS,
    canonical_json,
    digest,
    generate_finite_candidates,
    validate_candidate_generation,
    _valid_value,
)


def _refs(values: Any, *, max_items: int = MAX_EVIDENCE_REFS) -> bool:
    if (
        not isinstance(values, tuple) or len(values) > max_items
        or any(not isinstance(item, str) or not item.strip() or len(item) > 512 for item in values)
    ):
        return False
    return tuple(sorted(values)) == values and len(values) == len(set(values))


def _sha256(value: Any) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


@dataclass(frozen=True)
class EAGPSAnchorV1:
    """Immutable tenant- and scope-bound anchor for one predicate-discovery round."""

    anchor_ref: str
    tenant_ref: str
    scope_ref: str
    precision_ref: str
    positive_evidence_refs: tuple[str, ...]
    negative_evidence_refs: tuple[str, ...]
    norm_refs: tuple[str, ...]
    context_digest: str
    version: str

    def body(self) -> dict[str, Any]:
        return {
            "anchor_ref": self.anchor_ref,
            "tenant_ref": self.tenant_ref,
            "scope_ref": self.scope_ref,
            "precision_ref": self.precision_ref,
            "positive_evidence_refs": self.positive_evidence_refs,
            "negative_evidence_refs": self.negative_evidence_refs,
            "norm_refs": self.norm_refs,
            "context_digest": self.context_digest,
            "version": self.version,
        }

    @property
    def anchor_digest(self) -> str:
        return digest(self.body())

    def validate(self) -> tuple[str, ...]:
        issues = []
        if any(
            not isinstance(value, str) or not value.strip() or len(value) > 512
            for value in (self.anchor_ref, self.tenant_ref, self.scope_ref, self.precision_ref, self.version)
        ):
            issues.append("EAG_PS_ANCHOR_REQUIRED_BINDING_INVALID")
        for name, value in (
            ("positive", self.positive_evidence_refs),
            ("negative", self.negative_evidence_refs),
            ("norms", self.norm_refs),
        ):
            if not _refs(value):
                issues.append("EAG_PS_ANCHOR_" + name.upper() + "_REFS_INVALID")
        if (
            len(self.positive_evidence_refs) + len(self.negative_evidence_refs) > MAX_EVIDENCE_REFS
            or set(self.positive_evidence_refs).intersection(self.negative_evidence_refs)
        ):
            issues.append("EAG_PS_ANCHOR_EVIDENCE_POLARITY_OVERLAP")
        if not _sha256(self.context_digest):
            issues.append("EAG_PS_ANCHOR_CONTEXT_DIGEST_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class PredicateProposalV1:
    """Untrusted semantic-layer proposal; never directly accepted by the solver."""

    proposal_ref: str
    anchor_ref: str
    scope_ref: str
    op: str
    field: str
    field_type: str
    value: Any
    definition: str
    evidence_refs: tuple[str, ...]
    counterexample_refs: tuple[str, ...]
    generator_ref: str
    generator_version: str
    semantics_version: str

    def body(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def proposal_digest(self) -> str:
        return digest(self.body())

    def validate_shape(self) -> tuple[str, ...]:
        issues = []
        if (
            not isinstance(self.proposal_ref, str) or not self.proposal_ref.startswith("proposal:")
            or len(self.proposal_ref) > 512
        ):
            issues.append("EAG_PS_PROPOSAL_REF_INVALID")
        if any(
            not isinstance(value, str) or not value.strip() or len(value) > 512
            for value in (
                self.anchor_ref, self.scope_ref, self.field, self.definition,
                self.generator_ref, self.generator_version, self.semantics_version,
            )
        ):
            issues.append("EAG_PS_PROPOSAL_REQUIRED_FIELD_INVALID")
        if not isinstance(self.op, str) or self.op not in {"EXISTS", "EQ", "NE"}:
            issues.append("EAG_PS_PROPOSAL_OPERATOR_UNSUPPORTED")
        if not _refs(self.evidence_refs) or not self.evidence_refs:
            issues.append("EAG_PS_PROPOSAL_EVIDENCE_REFS_REQUIRED")
        if not _refs(self.counterexample_refs, max_items=MAX_UNIVERSE_OBJECTS):
            issues.append("EAG_PS_PROPOSAL_COUNTEREXAMPLE_REFS_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class PredicateCardV1:
    """Typed, provenance-bound predicate card admitted to the formal kernel."""

    proposal_ref: str
    proposal: PredicateProposalV1
    proposal_digest: str
    anchor_digest: str
    scope_ref: str
    candidate_id: str
    op: str
    field: str
    field_type: str
    value: Any
    definition: str
    evidence_refs: tuple[str, ...]
    counterexample_refs: tuple[str, ...]
    generator_ref: str
    generator_version: str
    semantics_version: str
    grammar_version: str
    card_digest: str

    def body(self) -> dict[str, Any]:
        return {
            "proposal_ref": self.proposal_ref,
            "proposal": self.proposal.body() if isinstance(self.proposal, PredicateProposalV1) else self.proposal,
            "proposal_digest": self.proposal_digest,
            "anchor_digest": self.anchor_digest,
            "scope_ref": self.scope_ref,
            "candidate_id": self.candidate_id,
            "op": self.op,
            "field": self.field,
            "field_type": self.field_type,
            "value": self.value,
            "definition": self.definition,
            "evidence_refs": self.evidence_refs,
            "counterexample_refs": self.counterexample_refs,
            "generator_ref": self.generator_ref,
            "generator_version": self.generator_version,
            "semantics_version": self.semantics_version,
            "grammar_version": self.grammar_version,
        }

    def validate(self) -> tuple[str, ...]:
        issues = []
        if self.grammar_version != GRAMMAR_VERSION or not isinstance(self.op, str) or self.op not in {"EXISTS", "EQ", "NE"}:
            issues.append("EAG_PS_PREDICATE_CARD_GRAMMAR_INVALID")
        if not _sha256(self.proposal_digest) or not _sha256(self.anchor_digest):
            issues.append("EAG_PS_PREDICATE_CARD_SOURCE_DIGEST_INVALID")
        if not isinstance(self.proposal, PredicateProposalV1):
            issues.append("EAG_PS_PREDICATE_CARD_PROPOSAL_MISSING")
        else:
            try:
                proposal_matches = (
                    not self.proposal.validate_shape()
                    and self.proposal.proposal_digest == self.proposal_digest
                    and self.proposal.proposal_ref == self.proposal_ref
                    and self.proposal.scope_ref == self.scope_ref
                    and self.proposal.op == self.op
                    and self.proposal.field == self.field
                    and self.proposal.field_type == self.field_type
                    and self.proposal.value == self.value
                    and self.proposal.definition == self.definition
                    and self.proposal.evidence_refs == self.evidence_refs
                    and self.proposal.counterexample_refs == self.counterexample_refs
                    and self.proposal.generator_ref == self.generator_ref
                    and self.proposal.generator_version == self.generator_version
                    and self.proposal.semantics_version == self.semantics_version
                )
            except (TypeError, ValueError):
                proposal_matches = False
            if not proposal_matches:
                issues.append("EAG_PS_PREDICATE_CARD_PROPOSAL_BINDING_INVALID")
        try:
            expected_card_digest = digest(self.body())
            expected_candidate_id = digest({
                "grammar": GRAMMAR_VERSION,
                "op": self.op,
                "field": self.field,
                "field_type": self.field_type,
                "value": self.value,
            })[:20]
        except (TypeError, ValueError):
            expected_card_digest = ""
            expected_candidate_id = ""
        if not _sha256(self.card_digest) or self.card_digest != expected_card_digest:
            issues.append("EAG_PS_PREDICATE_CARD_DIGEST_INVALID")
        if (
            not isinstance(self.candidate_id, str)
            or self.candidate_id != expected_candidate_id
        ):
            issues.append("EAG_PS_PREDICATE_CARD_CANDIDATE_ID_INVALID")
        if any(
            not isinstance(value, str) or not value.strip()
            for value in (
                self.proposal_ref, self.scope_ref, self.field, self.definition,
                self.generator_ref, self.generator_version, self.semantics_version,
            )
        ):
            issues.append("EAG_PS_PREDICATE_CARD_REQUIRED_FIELD_INVALID")
        if not _refs(self.evidence_refs) or not self.evidence_refs:
            issues.append("EAG_PS_PREDICATE_CARD_EVIDENCE_REFS_INVALID")
        if not _refs(self.counterexample_refs, max_items=MAX_UNIVERSE_OBJECTS):
            issues.append("EAG_PS_PREDICATE_CARD_COUNTEREXAMPLE_REFS_INVALID")
        return tuple(sorted(set(issues)))

    def to_atom(self) -> CandidateAtom:
        if self.validate():
            raise ValueError("EAG_PS_PREDICATE_CARD_INVALID")
        return CandidateAtom(
            self.candidate_id, self.op, self.field, self.field_type, self.value,
        )


@dataclass(frozen=True)
class PredicateCardBatchV1:
    anchor_digest: str
    anchor: EAGPSAnchorV1
    tenant_ref: str
    scope_ref: str
    universe_digest: str
    cards: tuple[PredicateCardV1, ...]
    batch_digest: str

    def body(self) -> dict[str, Any]:
        return {
            "anchor_digest": self.anchor_digest,
            "anchor": self.anchor.body() if isinstance(self.anchor, EAGPSAnchorV1) else self.anchor,
            "tenant_ref": self.tenant_ref,
            "scope_ref": self.scope_ref,
            "universe_digest": self.universe_digest,
            "cards": [item.body() | {"card_digest": item.card_digest} for item in self.cards],
        }

    def validate(self) -> tuple[str, ...]:
        issues = []
        if (
            not _sha256(self.anchor_digest) or not _sha256(self.universe_digest)
            or not isinstance(self.tenant_ref, str) or not self.tenant_ref
            or not isinstance(self.scope_ref, str) or not self.scope_ref
            or not isinstance(self.anchor, EAGPSAnchorV1)
            or self.anchor.validate()
            or self.anchor.anchor_digest != self.anchor_digest
            or self.anchor.tenant_ref != self.tenant_ref
            or self.anchor.scope_ref != self.scope_ref
        ):
            issues.append("EAG_PS_PREDICATE_BATCH_BINDING_INVALID")
        if (
            not isinstance(self.cards, tuple) or len(self.cards) > MAX_CANDIDATE_NODES
            or any(not isinstance(item, PredicateCardV1) for item in self.cards)
        ):
            issues.append("EAG_PS_PREDICATE_BATCH_CARDS_INVALID")
        elif any(item.validate() for item in self.cards):
            issues.append("EAG_PS_PREDICATE_BATCH_CARD_BINDING_INVALID")
        elif (
            tuple(sorted(self.cards, key=lambda item: item.candidate_id)) != self.cards
            or len({item.candidate_id for item in self.cards}) != len(self.cards)
            or len({item.proposal_ref for item in self.cards}) != len(self.cards)
            or any(item.anchor_digest != self.anchor_digest or item.scope_ref != self.scope_ref for item in self.cards)
        ):
            issues.append("EAG_PS_PREDICATE_BATCH_CARD_BINDING_INVALID")
        try:
            expected_batch_digest = digest(self.body())
        except (TypeError, ValueError):
            expected_batch_digest = ""
        if not _sha256(self.batch_digest) or self.batch_digest != expected_batch_digest:
            issues.append("EAG_PS_PREDICATE_BATCH_DIGEST_INVALID")
        return tuple(sorted(set(issues)))


@dataclass(frozen=True)
class EAGPSProposalCompilation:
    batch: PredicateCardBatchV1
    generation: CandidateGeneration

    def validate(self) -> tuple[str, ...]:
        issues = list(self.batch.validate())
        if issues:
            return tuple(sorted(set(issues)))
        if not validate_candidate_generation(self.generation):
            return ("EAG_PS_PROPOSAL_GENERATION_INVALID",)
        expected = tuple(sorted(item.candidate_id for item in self.batch.cards))
        actual = tuple(sorted(item.candidate_id for item in self.generation.candidates))
        if expected != actual:
            issues.append("EAG_PS_PROPOSAL_GENERATION_CARD_MISMATCH")
        if self.generation.manifest.generator != "predicate-proposal-batch:" + self.batch.batch_digest:
            issues.append("EAG_PS_PROPOSAL_GENERATION_PROVENANCE_MISMATCH")
        return tuple(sorted(set(issues)))


def formalize_predicate_proposal(
    proposal: PredicateProposalV1,
    anchor: EAGPSAnchorV1,
    *,
    schema: Mapping[str, str],
    constants: Mapping[str, list[Any] | tuple[Any, ...]],
    universe_refs: tuple[str, ...],
) -> PredicateCardV1:
    """Type-check and anchor a proposal; does not assert its truth or necessity."""
    if not isinstance(anchor, EAGPSAnchorV1) or anchor.validate():
        raise ValueError("EAG_PS_ANCHOR_INVALID")
    if not isinstance(proposal, PredicateProposalV1) or proposal.validate_shape():
        raise ValueError("EAG_PS_PROPOSAL_INVALID")
    if (
        proposal.anchor_ref != anchor.anchor_ref
        or proposal.scope_ref != anchor.scope_ref
    ):
        raise ValueError("EAG_PS_PROPOSAL_ANCHOR_SCOPE_MISMATCH")
    allowed_evidence = set(anchor.positive_evidence_refs) | set(anchor.negative_evidence_refs)
    if not set(proposal.evidence_refs).issubset(allowed_evidence):
        raise ValueError("EAG_PS_PROPOSAL_EVIDENCE_OUTSIDE_ANCHOR")
    if (
        not _refs(universe_refs, max_items=MAX_UNIVERSE_OBJECTS)
        or not universe_refs
        or not set(proposal.counterexample_refs).issubset(set(universe_refs))
    ):
        raise ValueError("EAG_PS_PROPOSAL_COUNTEREXAMPLE_OUTSIDE_UNIVERSE")
    if not isinstance(schema, Mapping) or schema.get(proposal.field) != proposal.field_type:
        raise ValueError("EAG_PS_PROPOSAL_FIELD_TYPE_MISMATCH")
    if proposal.op == "EXISTS":
        if proposal.value is not None:
            raise ValueError("EAG_PS_PROPOSAL_EXISTS_VALUE_INVALID")
    else:
        values = constants.get(proposal.field, ()) if isinstance(constants, Mapping) else ()
        if (
            not isinstance(values, (list, tuple))
            or not _valid_value(proposal.value, proposal.field_type)
            or canonical_json(proposal.value) not in {canonical_json(item) for item in values}
        ):
            raise ValueError("EAG_PS_PROPOSAL_CONSTANT_NOT_DECLARED")
    atom_body = {
        "grammar": GRAMMAR_VERSION,
        "op": proposal.op,
        "field": proposal.field,
        "field_type": proposal.field_type,
        "value": proposal.value,
    }
    candidate_id = digest(atom_body)[:20]
    body = {
        "proposal_ref": proposal.proposal_ref,
        "proposal": proposal.body(),
        "proposal_digest": proposal.proposal_digest,
        "anchor_digest": anchor.anchor_digest,
        "scope_ref": proposal.scope_ref,
        "candidate_id": candidate_id,
        "op": proposal.op,
        "field": proposal.field,
        "field_type": proposal.field_type,
        "value": proposal.value,
        "definition": proposal.definition,
        "evidence_refs": proposal.evidence_refs,
        "counterexample_refs": proposal.counterexample_refs,
        "generator_ref": proposal.generator_ref,
        "generator_version": proposal.generator_version,
        "semantics_version": proposal.semantics_version,
        "grammar_version": GRAMMAR_VERSION,
    }
    card_fields = {key: value for key, value in body.items() if key != "proposal"}
    return PredicateCardV1(
        **card_fields, proposal=proposal, card_digest=digest(body),
    )


def compile_predicate_cards(
    anchor: EAGPSAnchorV1,
    cards: tuple[PredicateCardV1, ...],
    *,
    schema: Mapping[str, str],
    constants: Mapping[str, list[Any] | tuple[Any, ...]],
    universe_refs: tuple[str, ...],
    max_nodes: int = 10000,
) -> EAGPSProposalCompilation:
    """Compile cards to the frozen EAG-PS grammar without overstating completeness."""
    if not isinstance(anchor, EAGPSAnchorV1) or anchor.validate():
        raise ValueError("EAG_PS_ANCHOR_INVALID")
    if (
        not isinstance(cards, tuple) or len(cards) > MAX_CANDIDATE_NODES
        or any(not isinstance(item, PredicateCardV1) for item in cards)
    ):
        raise ValueError("EAG_PS_PREDICATE_CARDS_INVALID")
    if not _refs(universe_refs, max_items=MAX_UNIVERSE_OBJECTS):
        raise ValueError("EAG_PS_PROPOSAL_UNIVERSE_INVALID")
    allowed_evidence = set(anchor.positive_evidence_refs) | set(anchor.negative_evidence_refs)
    universe_set = set(universe_refs)
    if any(
        item.validate()
        or item.anchor_digest != anchor.anchor_digest
        or item.scope_ref != anchor.scope_ref
        or not isinstance(item.proposal, PredicateProposalV1)
        or item.proposal.anchor_ref != anchor.anchor_ref
        or not set(item.evidence_refs).issubset(allowed_evidence)
        or not set(item.counterexample_refs).issubset(universe_set)
        for item in cards
    ):
        raise ValueError("EAG_PS_PREDICATE_CARD_BINDING_INVALID")
    ordered = tuple(sorted(cards, key=lambda item: item.candidate_id))
    if (
        len({item.candidate_id for item in ordered}) != len(ordered)
        or len({item.proposal_ref for item in ordered}) != len(ordered)
    ):
        raise ValueError("EAG_PS_DUPLICATE_PREDICATE_CANDIDATE")

    exhaustive = generate_finite_candidates(
        schema, constants, max_nodes=max_nodes,
        generator="eag-ps-proposal-compiler",
        generator_version="1.0.0",
    )
    if exhaustive.status is not GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS:
        raise ValueError("EAG_PS_PROPOSAL_BASE_GRAMMAR_NOT_EXHAUSTIVE")
    by_id = {item.candidate_id: item for item in exhaustive.candidates}
    if any(item.candidate_id not in by_id for item in ordered):
        raise ValueError("EAG_PS_PREDICATE_CARD_OUTSIDE_FROZEN_GRAMMAR")
    selected_ids = {item.candidate_id for item in ordered}
    selected_atoms = tuple(
        atom for atom in exhaustive.candidates if atom.candidate_id in selected_ids
    )
    universe_digest = digest(universe_refs)
    batch_body = {
        "anchor_digest": anchor.anchor_digest,
        "anchor": anchor.body(),
        "tenant_ref": anchor.tenant_ref,
        "scope_ref": anchor.scope_ref,
        "universe_digest": universe_digest,
        "cards": [item.body() | {"card_digest": item.card_digest} for item in ordered],
    }
    batch = PredicateCardBatchV1(
        anchor.anchor_digest, anchor, anchor.tenant_ref, anchor.scope_ref,
        universe_digest, ordered, digest(batch_body),
    )
    complete = len(selected_atoms) == len(exhaustive.candidates)
    manifest_body = asdict(exhaustive.manifest)
    manifest_body.update({
        "candidate_count": len(selected_atoms),
        "complete_within_bounds": complete,
        "generator": "predicate-proposal-batch:" + batch.batch_digest,
        "generator_version": "1.0.0",
    })
    manifest_body.pop("manifest_hash", None)
    manifest = CandidateManifest(
        **manifest_body, manifest_hash=digest(manifest_body),
    )
    generation = CandidateGeneration(
        GenerationStatus.GENERATION_COMPLETE_WITHIN_BOUNDS
        if complete else GenerationStatus.GENERATION_INCOMPLETE,
        selected_atoms,
        manifest,
    )
    result = EAGPSProposalCompilation(batch, generation)
    if result.validate():
        raise ValueError("EAG_PS_PROPOSAL_COMPILATION_INVALID")
    return result
