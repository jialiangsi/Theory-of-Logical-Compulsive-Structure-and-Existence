"""Process-isolated reference worker for LCSE proof replay bundle protocol v6.

This worker is a reference implementation using HMAC test/reference trust roots.
It is not a production public-key trust service or a hardened OS sandbox.
"""
from __future__ import annotations

import argparse
import base64
from dataclasses import replace
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import stat
import sys
from types import SimpleNamespace
from typing import Any, Mapping

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .evidence import HMACEvidenceRevocationVerifier, HMACEvidenceVerifier
from .finite_rule_compositional_checker import (
    FiniteRuleCompositionalCertificateChecker,
    _counterfactual_frames_for_certificate,
)
from .checker_executor import CheckerDecision
from .proof_revalidation import (
    Ed25519ProofRevalidationVerifier, HMACProofRevalidationVerifier,
    ProofRevalidationStatus,
)
from .ps_identity import (
    Ed25519PSIdentityReceiptVerifier, PIdIdentityProofNodeVerifier,
    PSIdentityReductionService, SnapshotPSReductionProjector,
)
from .ps_identity_sources import (
    Ed25519PSIdentityTargetContractVerifier,
    EvidenceBackedPSReductionSourceResolver,
)
from .ps_identity_revocation import Ed25519PSIdentityRevocationSnapshotVerifier
from .finite_rule_v2 import (
    FiniteRuleExpressionV3, finite_rule_v2_digest, finite_rule_v3_digest,
    validate_finite_rule_v2, validate_finite_rule_v3,
)
from .open_domain_scope import EvidenceDomainSnapshot, OpenDomainScopeSnapshot
from .proof_replay_bundle import (
    ProofReplayInputBundle, MAX_PROOF_REPLAY_BUNDLE_BYTES,
    MAX_PROOF_SOURCE_CLOSURE_DEPTH,
)
from .proof_certificate_v2 import P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
from .ecological_proof_reference_attestations import (
    validate_nested_proof_source_edge, validate_proof_source_closure_graph,
)
from .proof_target_contract import HMACProofTargetContractAuthority
from .rules import (
    HMACRuleAuthorityVerifier, RuleStatus, _aware,
    rule_ref_for_record,
)
from .subprocess_proof_checker import BUNDLE_PROTOCOL
from .eag_ps import digest
from .relation_semantics import (
    EcologicalRelationConstraint, ecological_relation_availability,
)
from .ecological_relation_semantics import (
    EcologicalRelationSemanticStatus, verify_ecological_relation_semantics,
)


MAX_TRUST_PROFILE_BYTES = 64 * 1024
MAX_WORKER_REQUEST_BYTES = MAX_PROOF_REPLAY_BUNDLE_BYTES + 64 * 1024


def _reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _reject_json_constant(value):
    raise ValueError("NONFINITE_JSON_NUMBER")


def _load_json_bytes(raw: bytes) -> dict[str, Any]:
    value = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=_reject_duplicate_pairs,
        parse_constant=_reject_json_constant,
    )
    if not isinstance(value, dict):
        raise ValueError("JSON_OBJECT_REQUIRED")
    return value


def _decode_key(value: Any, code: str) -> bytes:
    if not isinstance(value, str) or len(value) > 512:
        raise ValueError(code)
    try:
        key = base64.b64decode(value, validate=True)
    except Exception as exc:
        raise ValueError(code) from exc
    if len(key) < 32:
        raise ValueError(code)
    return key


class HMACReferenceTrustProfile:
    def __init__(self, raw: dict[str, Any]):
        expected = {
            "schema_version", "trust_profile_ref", "checker_ref", "checker_version",
            "evidence_verifier", "revocation_verifier", "rule_authority_verifier",
            "target_contract_verifier", "max_total_assignments",
            "allow_legacy_scope_snapshots", "evaluation_time",
        }
        allowed = expected | {
            "ecological_rule_profiles", "ps_identity_authorities",
            "proof_revalidation_verifier", "ps_identity_revocation_authorities",
        }
        if (
            not expected.issubset(set(raw))
            or set(raw) - allowed
            or raw.get("schema_version") != "lcse-checker-trust-profile-hmac/1"
        ):
            raise ValueError("TRUST_PROFILE_SCHEMA_INVALID")
        self.trust_profile_ref = raw["trust_profile_ref"]
        self.checker_ref = raw["checker_ref"]
        self.checker_version = raw["checker_version"]
        if (
            not isinstance(self.trust_profile_ref, str)
            or not self.trust_profile_ref.startswith("checker-trust-profile:")
            or not isinstance(self.checker_ref, str) or not self.checker_ref.startswith("checker:")
            or not isinstance(self.checker_version, str) or not self.checker_version.strip()
            or type(raw["allow_legacy_scope_snapshots"]) is not bool
        ):
            raise ValueError("TRUST_PROFILE_IDENTITY_INVALID")
        self.allow_legacy_scope_snapshots = raw["allow_legacy_scope_snapshots"]
        raw_evaluation_time = raw["evaluation_time"]
        if raw_evaluation_time:
            try:
                self.evaluation_time = datetime.fromisoformat(
                    raw_evaluation_time.replace("Z", "+00:00")
                )
                if self.evaluation_time.tzinfo is None:
                    raise ValueError
            except (AttributeError, TypeError, ValueError) as exc:
                raise ValueError("TRUST_PROFILE_EVALUATION_TIME_INVALID") from exc
        else:
            self.evaluation_time = None
        self.max_total_assignments = raw["max_total_assignments"]
        if (
            type(self.max_total_assignments) is not int
            or not 1 <= self.max_total_assignments <= 2_560_000
        ):
            raise ValueError("TRUST_PROFILE_BUDGET_INVALID")

        self.ecological_rule_profiles = self._parse_ecological_rule_profiles(
            raw.get("ecological_rule_profiles", []),
        )
        self.ecological_proof_reference_rules = self._parse_ecological_proof_reference_rules(
            raw.get("ecological_rule_profiles", []),
        )
        self.ps_identity_authorities = self._parse_ps_identity_authorities(
            raw.get("ps_identity_authorities", []),
        )
        self.ps_identity_revocation_authorities = self._parse_ps_identity_revocation_authorities(
            raw.get("ps_identity_revocation_authorities", []),
        )
        self.proof_revalidation_verifier = self._parse_proof_revalidation_verifier(
            raw.get("proof_revalidation_verifier"),
        )
        self._verified_p_id_identity_services = {}

        def verifier_config(name: str, expected_keys: set[str]):
            value = raw[name]
            if not isinstance(value, dict) or set(value) != expected_keys:
                raise ValueError("TRUST_PROFILE_" + name.upper() + "_INVALID")
            return value

        evidence = verifier_config("evidence_verifier", {"verifier_id", "key_b64"})
        revocation = verifier_config("revocation_verifier", {"verifier_id", "key_b64"})
        rule = verifier_config("rule_authority_verifier", {"verifier_id", "key_b64"})
        target = verifier_config("target_contract_verifier", {"issuer_ref", "key_b64"})
        self.evidence_verifier = HMACEvidenceVerifier(
            _decode_key(evidence["key_b64"], "TRUST_PROFILE_EVIDENCE_KEY_INVALID"),
            evidence["verifier_id"],
        )
        self.revocation_verifier = HMACEvidenceRevocationVerifier(
            _decode_key(revocation["key_b64"], "TRUST_PROFILE_REVOCATION_KEY_INVALID"),
            revocation["verifier_id"],
        )
        self.rule_authority_verifier = HMACRuleAuthorityVerifier(
            _decode_key(rule["key_b64"], "TRUST_PROFILE_RULE_KEY_INVALID"),
            rule["verifier_id"],
        )
        self.target_contract_verifier = HMACProofTargetContractAuthority(
            _decode_key(target["key_b64"], "TRUST_PROFILE_TARGET_CONTRACT_KEY_INVALID"),
            target["issuer_ref"],
        )

    @staticmethod
    def _parse_ecological_rule_profiles(raw):
        if not isinstance(raw, list) or len(raw) > 64:
            raise ValueError("TRUST_PROFILE_ECOLOGICAL_RULE_PROFILES_INVALID")
        profiles = {}
        for item in raw:
            if not isinstance(item, dict) or set(item) not in (
                {"relation_kind", "obligations"},
                {"relation_kind", "obligations", "proof_reference_rules"},
                {"relation_kind", "artifact_schema_version", "obligations"},
                {"relation_kind", "artifact_schema_version", "obligations", "proof_reference_rules"},
            ):
                raise ValueError("TRUST_PROFILE_ECOLOGICAL_RULE_PROFILE_INVALID")
            relation_kind = item["relation_kind"]
            artifact_schema_version = item.get("artifact_schema_version", "")
            obligations = item["obligations"]
            if (
                not isinstance(relation_kind, str) or not relation_kind
                or not isinstance(artifact_schema_version, str)
                or (artifact_schema_version and not artifact_schema_version.startswith(
                    "lcse-ecological-relation-proof/"
                ))
                or not isinstance(obligations, list) or not obligations
            ):
                raise ValueError("TRUST_PROFILE_ECOLOGICAL_RULE_PROFILE_ID_INVALID")
            profile_key = (
                (relation_kind, artifact_schema_version)
                if artifact_schema_version else relation_kind
            )
            if profile_key in profiles:
                raise ValueError("TRUST_PROFILE_ECOLOGICAL_RULE_PROFILE_ID_INVALID")
            mapping = {}
            for obligation in obligations:
                if not isinstance(obligation, dict) or set(obligation) != {"obligation_kind", "rules"}:
                    raise ValueError("TRUST_PROFILE_ECOLOGICAL_OBLIGATION_PROFILE_INVALID")
                kind, rules = obligation["obligation_kind"], obligation["rules"]
                if (
                    not isinstance(kind, str) or not kind or kind in mapping
                    or not isinstance(rules, list) or not rules
                ):
                    raise ValueError("TRUST_PROFILE_ECOLOGICAL_OBLIGATION_PROFILE_ID_INVALID")
                allowed_rules = set()
                for rule in rules:
                    if not isinstance(rule, dict) or set(rule) != {
                        "rule_ref", "rule_version", "rule_digest",
                    }:
                        raise ValueError("TRUST_PROFILE_ECOLOGICAL_RULE_BINDING_INVALID")
                    ref, version, rule_digest = (
                        rule["rule_ref"], rule["rule_version"], rule["rule_digest"],
                    )
                    if (
                        not isinstance(ref, str) or not ref.startswith("rule:")
                        or not isinstance(version, str) or not version
                        or not isinstance(rule_digest, str) or len(rule_digest) != 64
                        or any(ch not in "0123456789abcdef" for ch in rule_digest)
                    ):
                        raise ValueError("TRUST_PROFILE_ECOLOGICAL_RULE_BINDING_INVALID")
                    allowed_rules.add((ref, version, rule_digest))
                if len(allowed_rules) != len(rules):
                    raise ValueError("TRUST_PROFILE_ECOLOGICAL_RULE_BINDING_DUPLICATE")
                mapping[kind] = frozenset(allowed_rules)
            profiles[profile_key] = mapping
        return profiles

    @staticmethod
    def _parse_ecological_proof_reference_rules(raw):
        profiles = {}
        if not isinstance(raw, list) or len(raw) > 64:
            raise ValueError("TRUST_PROFILE_ECOLOGICAL_RULE_PROFILES_INVALID")
        for item in raw:
            if not isinstance(item, dict):
                raise ValueError("TRUST_PROFILE_ECOLOGICAL_RULE_PROFILE_INVALID")
            relation_kind = item.get("relation_kind")
            if not isinstance(relation_kind, str) or not relation_kind:
                raise ValueError("TRUST_PROFILE_ECOLOGICAL_RULE_PROFILE_ID_INVALID")
            mapping = profiles.setdefault(relation_kind, {})
            for rule in item.get("proof_reference_rules", []):
                if not isinstance(rule, dict) or set(rule) != {
                    "source_kind", "rule_ref", "rule_version", "rule_digest",
                }:
                    raise ValueError("TRUST_PROFILE_ECOLOGICAL_PROOF_REFERENCE_RULE_INVALID")
                source_kind = rule["source_kind"]
                ref, version, rule_digest = (
                    rule["rule_ref"], rule["rule_version"], rule["rule_digest"],
                )
                if (
                    not isinstance(source_kind, str)
                    or source_kind not in {"P_ID_RECEIPT", "LOCAL_PROOF_CERTIFICATE"}
                    or not isinstance(ref, str) or not ref.startswith("rule:")
                    or not isinstance(version, str) or not version
                    or not isinstance(rule_digest, str) or len(rule_digest) != 64
                    or any(ch not in "0123456789abcdef" for ch in rule_digest)
                ):
                    raise ValueError("TRUST_PROFILE_ECOLOGICAL_PROOF_REFERENCE_RULE_INVALID")
                mapping.setdefault(source_kind, set()).add((ref, version, rule_digest))
            if any(len(values) == 0 for values in mapping.values()):
                raise ValueError("TRUST_PROFILE_ECOLOGICAL_PROOF_REFERENCE_RULE_INVALID")
            profiles[relation_kind] = {
                key: frozenset(values) for key, values in mapping.items()
            }
        return profiles

    @staticmethod
    def _parse_ps_identity_authorities(raw):
        if not isinstance(raw, list) or len(raw) > 64:
            raise ValueError("TRUST_PROFILE_PS_IDENTITY_AUTHORITIES_INVALID")
        authorities = {}
        for item in raw:
            expected = {
                "contract_issuer_ref", "contract_verifier_id", "contract_key_b64",
                "receipt_issuer_ref", "receipt_verifier_id", "receipt_checker_ref",
                "receipt_key_b64",
            }
            if not isinstance(item, dict) or set(item) != expected:
                raise ValueError("TRUST_PROFILE_PS_IDENTITY_AUTHORITY_INVALID")
            if any(
                not isinstance(item[name], str) or not item[name].strip()
                for name in (
                    "contract_issuer_ref", "contract_verifier_id",
                    "receipt_issuer_ref", "receipt_verifier_id", "receipt_checker_ref",
                )
            ):
                raise ValueError("TRUST_PROFILE_PS_IDENTITY_AUTHORITY_INVALID")
            contract_key = _decode_key(item["contract_key_b64"], "TRUST_PROFILE_PS_IDENTITY_CONTRACT_KEY_INVALID")
            receipt_key = _decode_key(item["receipt_key_b64"], "TRUST_PROFILE_PS_IDENTITY_RECEIPT_KEY_INVALID")
            if len(contract_key) != 32 or len(receipt_key) != 32:
                raise ValueError("TRUST_PROFILE_PS_IDENTITY_ED25519_KEY_SIZE_INVALID")
            key = (
                item["receipt_issuer_ref"], item["receipt_verifier_id"],
                item["receipt_checker_ref"], item["contract_issuer_ref"],
                item["contract_verifier_id"],
            )
            if key in authorities:
                raise ValueError("TRUST_PROFILE_PS_IDENTITY_AUTHORITY_DUPLICATE")
            authorities[key] = (
                Ed25519PSIdentityReceiptVerifier(
                    Ed25519PublicKey.from_public_bytes(receipt_key),
                    item["receipt_verifier_id"],
                    issuer_ref=item["receipt_issuer_ref"],
                    checker_ref=item["receipt_checker_ref"],
                ),
                Ed25519PSIdentityTargetContractVerifier(
                    Ed25519PublicKey.from_public_bytes(contract_key),
                    item["contract_verifier_id"],
                    issuer_ref=item["contract_issuer_ref"],
                ),
            )
        return authorities

    @staticmethod
    def _parse_ps_identity_revocation_authorities(raw):
        if not isinstance(raw, list) or len(raw) > 64:
            raise ValueError("TRUST_PROFILE_P_ID_REVOCATION_AUTHORITIES_INVALID")
        authorities = {}
        for item in raw:
            expected = {
                "issuer_ref", "verifier_id", "key_b64",
                "max_age_seconds", "max_ttl_seconds", "minimum_sequence",
            }
            if not isinstance(item, dict) or set(item) != expected:
                raise ValueError("TRUST_PROFILE_P_ID_REVOCATION_AUTHORITY_INVALID")
            if any(
                not isinstance(item[name], str) or not item[name].strip()
                for name in ("issuer_ref", "verifier_id")
            ):
                raise ValueError("TRUST_PROFILE_P_ID_REVOCATION_AUTHORITY_INVALID")
            key = _decode_key(item["key_b64"], "TRUST_PROFILE_P_ID_REVOCATION_KEY_INVALID")
            if len(key) != 32:
                raise ValueError("TRUST_PROFILE_P_ID_REVOCATION_KEY_SIZE_INVALID")
            for name, minimum, maximum in (
                ("max_age_seconds", 1, 3600),
                ("max_ttl_seconds", 1, 3600),
                ("minimum_sequence", 1, 2**63 - 1),
            ):
                if type(item[name]) is not int or not minimum <= item[name] <= maximum:
                    raise ValueError("TRUST_PROFILE_P_ID_REVOCATION_" + name.upper() + "_INVALID")
            identity = (item["issuer_ref"], item["verifier_id"])
            if identity in authorities:
                raise ValueError("TRUST_PROFILE_P_ID_REVOCATION_AUTHORITY_DUPLICATE")
            authorities[identity] = Ed25519PSIdentityRevocationSnapshotVerifier(
                Ed25519PublicKey.from_public_bytes(key),
                item["verifier_id"],
                issuer_ref=item["issuer_ref"],
                max_age=timedelta(seconds=item["max_age_seconds"]),
                max_ttl=timedelta(seconds=item["max_ttl_seconds"]),
                minimum_sequence=item["minimum_sequence"],
            )
        return authorities

    def _parse_proof_revalidation_verifier(self, raw):
        if raw is None:
            self._proof_revalidation_checker_version = None
            return None
        if not isinstance(raw, dict):
            raise ValueError("TRUST_PROFILE_PROOF_REVALIDATION_VERIFIER_INVALID")
        algorithm = raw.get("algorithm", "HMAC_SHA256")
        common = {"signer_id", "checker_ref", "checker_version"}
        if algorithm == "HMAC_SHA256":
            allowed = (
                common | {"key_b64"},
                (common - {"checker_version"}) | {"key_b64"},
                common | {"algorithm", "key_b64"},
                (common - {"checker_version"}) | {"algorithm", "key_b64"},
            )
            if set(raw) not in allowed:
                raise ValueError("TRUST_PROFILE_PROOF_REVALIDATION_VERIFIER_INVALID")
            key_name = "key_b64"
        elif algorithm == "ED25519":
            allowed = (
                common | {"algorithm", "public_key_b64"},
                (common - {"checker_version"}) | {"algorithm", "public_key_b64"},
            )
            if set(raw) not in allowed:
                raise ValueError("TRUST_PROFILE_PROOF_REVALIDATION_VERIFIER_INVALID")
            key_name = "public_key_b64"
        else:
            raise ValueError("TRUST_PROFILE_PROOF_REVALIDATION_ALGORITHM_UNSUPPORTED")
        for name in ("signer_id", "checker_ref"):
            if not isinstance(raw.get(name), str) or not raw[name].strip():
                raise ValueError("TRUST_PROFILE_PROOF_REVALIDATION_VERIFIER_INVALID")
        self._proof_revalidation_checker_version = raw.get("checker_version")
        if self._proof_revalidation_checker_version is not None and (
            not isinstance(self._proof_revalidation_checker_version, str)
            or not self._proof_revalidation_checker_version.strip()
        ):
            raise ValueError("TRUST_PROFILE_PROOF_REVALIDATION_CHECKER_VERSION_INVALID")
        key = _decode_key(
            raw[key_name],
            "TRUST_PROFILE_PROOF_REVALIDATION_KEY_INVALID",
        )
        if algorithm == "HMAC_SHA256":
            return HMACProofRevalidationVerifier(
                key, raw["signer_id"], checker_ref=raw["checker_ref"],
            )
        if len(key) != 32:
            raise ValueError("TRUST_PROFILE_PROOF_REVALIDATION_ED25519_KEY_SIZE_INVALID")
        return Ed25519ProofRevalidationVerifier(
            Ed25519PublicKey.from_public_bytes(key),
            raw["signer_id"], checker_ref=raw["checker_ref"],
        )

    def _verify_p_id_revocation(self, snapshot, receipt_ref, tenant_ref, now):
        if snapshot is None:
            return None
        verifier = self.ps_identity_revocation_authorities.get((
            getattr(snapshot, "issuer_ref", ""),
            getattr(snapshot, "verifier_id", ""),
        ))
        if verifier is None:
            return None
        if verifier.verify(snapshot, tenant_ref=tenant_ref, now=now) is not True:
            return False
        return receipt_ref not in snapshot.revoked_receipt_refs

    def _verify_p_id_attestation(self, bundle, attestation, now):
        def fail(reason):
            self._last_p_id_attestation_error = reason
            return False

        self._last_p_id_attestation_error = ""
        contract = attestation.identity_contract
        record = attestation.identity_record
        receipt = record.receipt
        binding = attestation.binding
        nested_baseline = bool(attestation.parent_proof_ref)
        source_task_parent = (
            nested_baseline
            and getattr(getattr(bundle, "proof", None), "proof_ref", "")
                == attestation.parent_proof_ref
        )
        scope = (
            attestation.source_scope_snapshot
            if nested_baseline else bundle.new_scope_snapshot
        )
        evidence_snapshot = (
            attestation.source_evidence_snapshot
            if nested_baseline else getattr(bundle, "evidence_snapshot", None)
        )

        artifacts = tuple(
            item for item in getattr(bundle, "ecological_relation_artifacts", ())
            if getattr(item, "relation_ref", None) == attestation.relation_ref
        )
        if len(artifacts) != 1 and not (source_task_parent and len(artifacts) == 0):
            return fail("RELATION_ARTIFACT_COUNT")

        p_id_node = None
        if nested_baseline:
            parents = tuple(
                item for item in bundle.ecological_proof_reference_attestations
                if item.relation_ref == attestation.relation_ref
                and item.binding.proof_ref == attestation.parent_proof_ref
                and item.binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
            )
            if len(parents) == 1:
                parent = parents[0]
                parent_scope = getattr(parent, "source_scope_snapshot", None)
                parent_certificate = getattr(parent, "source_certificate", None)
            elif not parents and source_task_parent:
                # The current proof is the parent being attested. Its
                # certificate is bound to the source/old scope carried by the
                # revalidation bundle, not the expanded target/new scope.
                parent_scope = bundle.old_scope_snapshot
                parent_certificate = bundle.certificate
            else:
                return fail("BASELINE_PARENT_COUNT")
            try:
                parent_local_scope = (
                    parent_scope.to_local_scope()
                    if parent_scope is not None else None
                )
            except (AttributeError, TypeError, ValueError):
                parent_local_scope = None
            if (
                parent_scope is None or parent_scope.validate()
                or parent_scope.tenant_ref != scope.tenant_ref
                or parent_scope.scope_id != scope.scope_id
                or parent_certificate is None
                or parent_local_scope is None
                or parent_certificate.scope_digest != parent_local_scope.scope_digest
            ):
                return fail("BASELINE_PARENT_SCOPE_BINDING")
            p_id_nodes = tuple(
                node for node in parent_certificate.nodes
                if node.node_kind == "P_ID_IDENTITY"
                and isinstance(node.output_structure, dict)
                and isinstance(node.output_structure.get("assignment"), dict)
                and node.output_structure["assignment"].get("receipt_ref")
                    == receipt.receipt_ref
            )
            if len(p_id_nodes) == 1:
                # Legacy/current source certificates may explicitly include
                # the P_id identity leaf and make the reference node consume it.
                p_id_node = p_id_nodes[0]
                if not any(
                    p_id_node.node_ref in node.input_node_refs
                    for node in parent_certificate.nodes
                    if node.node_ref != p_id_node.node_ref
                ):
                    return fail("BASELINE_P_ID_NODE_NOT_CONSUMED")
            elif not p_id_nodes:
                # A typed P_id reference may instead be the only node in the
                # parent DAG; its signed identity record is verified below.
                if validate_nested_proof_source_edge(
                    parent_certificate, binding,
                ):
                    return fail("BASELINE_TYPED_REFERENCE_EDGE")
            else:
                return fail("BASELINE_P_ID_NODE_AMBIGUOUS")
            identity_binding = SimpleNamespace(
                proof_ref=binding.proof_ref,
                receipt_ref=binding.source_receipt_ref,
                identity_contract_ref=binding.source_contract_ref,
                identity_scope_digest=binding.source_scope_digest,
                certificate_digest=binding.source_certificate_digest,
                checker_version=receipt.checker_version,
                candidate_language_digest=receipt.candidate_language_digest,
                candidate_language_complete=receipt.candidate_language_complete,
                validate=lambda: (),
            )
        else:
            identity_bindings = tuple(
                item for item in getattr(artifacts[0], "participant_identity_bindings", ())
                if getattr(item, "participant_ref", None) == binding.participant_ref
            )
            if len(identity_bindings) != 1:
                return fail("PARTICIPANT_IDENTITY_BINDING_COUNT")
            identity_binding = identity_bindings[0]

        validate_identity_binding = getattr(identity_binding, "validate", None)
        if (
            not callable(validate_identity_binding)
            or validate_identity_binding()
            or identity_binding.proof_ref != binding.proof_ref
            or identity_binding.receipt_ref != binding.source_receipt_ref
            or identity_binding.receipt_ref != receipt.receipt_ref
            or identity_binding.identity_contract_ref != binding.source_contract_ref
            or identity_binding.identity_contract_ref != contract.contract_ref
            or identity_binding.identity_scope_digest != binding.source_scope_digest
            or identity_binding.identity_scope_digest != contract.scope_digest
            or identity_binding.certificate_digest != binding.source_certificate_digest
            or identity_binding.certificate_digest != receipt.certificate_digest
            or identity_binding.checker_version != receipt.checker_version
            or identity_binding.candidate_language_digest != receipt.candidate_language_digest
            or identity_binding.candidate_language_complete != receipt.candidate_language_complete
        ):
            return fail("IDENTITY_BINDING_FIELDS")
        if evidence_snapshot is None:
            self._last_p_id_attestation_error = "EVIDENCE_SNAPSHOT_MISSING"
            return None
        authority_key = (
            receipt.issuer_ref, receipt.verifier_id, receipt.checker_ref,
            contract.issuer_ref, contract.verifier_id,
        )
        authority = self.ps_identity_authorities.get(authority_key)
        if authority is None:
            self._last_p_id_attestation_error = "IDENTITY_AUTHORITY_MISSING"
            return None
        receipt_verifier, contract_verifier = authority
        revocation_snapshot = attestation.identity_revocation_snapshot
        revocation_status = self._verify_p_id_revocation(
            revocation_snapshot, receipt.receipt_ref, scope.tenant_ref, now,
        ) if revocation_snapshot is not None else None
        if revocation_status is None:
            self._last_p_id_attestation_error = "REVOCATION_STATUS_UNKNOWN"
            return None
        if revocation_status is not True:
            return fail("REVOCATION_REJECTED")
        try:
            identity_scope = scope.to_identity_local_scope(binding.participant_ref)
            parameter_digests = dict(scope.parameter_digests)
            object_refs = {item.object_ref for item in scope.object_domain.entries}
        except (AttributeError, TypeError, ValueError) as exc:
            return fail("IDENTITY_SCOPE_RESOLUTION:" + type(exc).__name__)
        if (
            identity_scope.scope_digest != binding.source_scope_digest
            or binding.participant_ref not in scope.identity_target_refs
            or not set(contract.target_extension).issubset(object_refs)
            or binding.participant_ref not in contract.target_extension
            or contract.candidate_language_ref != receipt.candidate_language_ref
            or contract.candidate_language_version != receipt.candidate_language_version
            or contract.candidate_language_complete != (receipt.candidate_language_complete == "true")
            or contract.source_evidence_snapshot_digest != receipt.source_evidence_snapshot_digest
            or contract.scope_evidence_snapshot_digest != receipt.scope_evidence_snapshot_digest
            or evidence_snapshot.tenant_ref != scope.tenant_ref
            or evidence_snapshot.snapshot_digest != receipt.source_evidence_snapshot_digest
        ):
            return fail("IDENTITY_SCOPE_OR_SNAPSHOT_BINDING")
        expected_contract = {
            "tenant_ref": scope.tenant_ref,
            "scope_id": scope.scope_id,
            "scope_digest": identity_scope.scope_digest,
            "target_structure_ref": binding.participant_ref,
            "object_domain_digest": scope.object_domain.snapshot_digest,
            "semantic_version": scope.semantic_domain.semantic_version,
            "precision_ref": scope.semantic_domain.precision_ref,
            "logic_layer_ref": scope.logic_layer_ref,
            "limiting_standard_ref": scope.limiting_standard_ref,
            "application_range_ref": scope.application_range_ref,
            "time_window_ref": scope.time_window_ref,
            "rank_ref": scope.rank_ref,
            "source_evidence_snapshot_digest": receipt.source_evidence_snapshot_digest,
            "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
            "rule_snapshot_ref": scope.rule_snapshot_ref,
            "rule_version": scope.rule_version,
            "rule_snapshot_digest": parameter_digests.get("rule_snapshot"),
            "candidate_language_ref": receipt.candidate_language_ref,
            "candidate_language_version": receipt.candidate_language_version,
        }
        expected_receipt = {
            "tenant_ref": scope.tenant_ref,
            "scope_id": scope.scope_id,
            "scope_digest": identity_scope.scope_digest,
            "anchor_ref": identity_scope.anchor_ref,
            "target_structure_ref": binding.participant_ref,
            "identity_contract_ref": contract.contract_ref,
            "certificate_digest": binding.source_certificate_digest,
            "semantic_version": scope.semantic_domain.semantic_version,
            "logic_layer_ref": scope.logic_layer_ref,
            "precision_ref": scope.semantic_domain.precision_ref,
            "limiting_standard_ref": scope.limiting_standard_ref,
            "application_range_ref": scope.application_range_ref,
            "time_window_ref": scope.time_window_ref,
            "rank_ref": scope.rank_ref,
            "scope_evidence_snapshot_digest": scope.evidence_domain.snapshot_digest,
            "rule_snapshot_ref": scope.rule_snapshot_ref,
            "rule_version": scope.rule_version,
            "rule_snapshot_digest": parameter_digests.get("rule_snapshot"),
            "checker_version": identity_binding.checker_version,
            "candidate_language_digest": identity_binding.candidate_language_digest,
            "candidate_language_complete": identity_binding.candidate_language_complete,
        }
        if not (
            contract_verifier.verify(contract, expected_contract, now=now)
            and receipt_verifier.verify(receipt, expected_receipt, now=now)
            and record.validate() == ()
            and record.tenant_ref == scope.tenant_ref
        ):
            return fail("SIGNED_CONTRACT_OR_RECEIPT")

        class _AttestedContractStore:
            def tenant_context(self):
                return scope.tenant_ref

            def verify_integrity(self):
                return not contract.validate()

            def get(
                self, tenant_ref, scope_id, target_structure_ref, scope_digest,
                *, contract_ref=None, now=None,
            ):
                # Match the durable contract-store port: source replay resolves
                # the exact historical contract_ref, at the caller's frozen
                # verification instant, without substituting a later renewal.
                if (
                    tenant_ref == contract.tenant_ref
                    and scope_id == contract.scope_id
                    and target_structure_ref == contract.target_structure_ref
                    and scope_digest == contract.scope_digest
                    and (contract_ref is None or contract_ref == contract.contract_ref)
                ):
                    return contract
                return None

        class _AttestedRecordStore:
            def tenant_context(self):
                return scope.tenant_ref

            def verify_integrity(self):
                return not record.validate()

            def get(self, receipt_ref):
                return record if receipt_ref == receipt.receipt_ref else None

            def put(self, _record, *, now=None):
                raise ValueError("P_ID_REPLAY_STORE_IS_READ_ONLY")

        class _PinnedReceiptSignerIdentity:
            issuer_ref = receipt.issuer_ref
            verifier_id = receipt.verifier_id
            checker_ref = receipt.checker_ref

            @staticmethod
            def sign(_body):
                raise ValueError("P_ID_REPLAY_SIGNING_FORBIDDEN")

        try:
            source_resolver = EvidenceBackedPSReductionSourceResolver(
                contract_store=_AttestedContractStore(),
                contract_verifier=contract_verifier,
                evidence_verifier=self.evidence_verifier,
                revocation_verifier=self.revocation_verifier,
            )
            identity_service = PSIdentityReductionService(
                projector=SnapshotPSReductionProjector(source_resolver),
                signer=_PinnedReceiptSignerIdentity(),
                receipt_verifier=receipt_verifier,
                record_store=_AttestedRecordStore(),
                checker_version=receipt.checker_version,
            )
            replay_issues = identity_service.verify_record(
                scope=scope,
                evidence_snapshot=evidence_snapshot,
                receipt_ref=receipt.receipt_ref,
                now=now,
            )
            if replay_issues:
                return fail("IDENTITY_RECORD_REPLAY:" + ",".join(str(item) for item in replay_issues))
            verified_services = getattr(self, "_verified_p_id_identity_services", None)
            if not isinstance(verified_services, dict):
                verified_services = {}
                self._verified_p_id_identity_services = verified_services
            verified_services[binding.proof_ref] = identity_service
            if nested_baseline and p_id_node is not None:
                claims = tuple(
                    item for item in evidence_snapshot.claims
                    if item.claim_id == p_id_node.claim_ref
                )
                if len(claims) != 1:
                    return fail("BASELINE_P_ID_CLAIM_COUNT")
                node_verifier = PIdIdentityProofNodeVerifier(identity_service)
                node_result = node_verifier.verify_node(
                    p_id_node,
                    scope_snapshot=scope,
                    evidence_snapshot=evidence_snapshot,
                    claim=claims[0],
                    now=now,
                )
                if (
                    getattr(node_result, "status", None) != "PASS"
                    or getattr(node_result, "issues", ())
                ):
                    return fail("BASELINE_P_ID_NODE_REPLAY:" + ",".join(
                        str(item) for item in getattr(node_result, "issues", ())
                    ))
        except (TypeError, ValueError, KeyError, AttributeError, OverflowError) as exc:
            return fail("P_ID_REPLAY_EXCEPTION:" + type(exc).__name__ + ":" + str(exc))
        return True

    def _verify_local_proof_attestation(self, bundle, attestation, now):
        if self.proof_revalidation_verifier is None:
            return None

        def fail(reason):
            self.last_local_proof_attestation_failure = reason
            return False

        self.last_local_proof_attestation_failure = ""
        proof = attestation.source_proof
        certificate = attestation.source_certificate
        contract = attestation.source_target_contract
        task = attestation.source_revalidation_task
        receipt = attestation.source_revalidation_receipt
        source_snapshot = attestation.source_scope_snapshot
        source_revalidation_scope = attestation.source_revalidation_scope
        if not isinstance(source_snapshot, OpenDomainScopeSnapshot):
            return fail("SOURCE_OPEN_DOMAIN_SCOPE_SNAPSHOT_MISSING")
        if source_snapshot.validate():
            return fail("SOURCE_OPEN_DOMAIN_SCOPE_SNAPSHOT_INVALID")
        if (
            source_revalidation_scope is None
            or source_revalidation_scope.validate()
            or source_revalidation_scope.scope_digest != task.new_scope_digest
            or source_revalidation_scope.tenant_ref != proof.scope.tenant_ref
            or source_revalidation_scope.scope_id != proof.scope.scope_id
        ):
            return fail("SOURCE_REVALIDATION_SCOPE_BINDING_INVALID")
        try:
            projected_source_scope = source_snapshot.to_local_scope()
        except (AttributeError, TypeError, ValueError):
            return fail("SOURCE_OPEN_DOMAIN_SCOPE_PROJECTION_INVALID")

        # The historical source snapshot and the proof's LocalScope are two
        # different representations. Bind every structural field, while leaving
        # the separately signed target-contract reference and the snapshot-ref
        # projection out of this equality check.
        structural_fields = (
            "scope_id", "target_ref", "anchor_ref", "universe_ref",
            "semantic_version", "rule_version", "evidence_snapshot_digest",
            "precision_ref", "assumptions", "object_domain_digest",
            "semantic_domain_digest", "evidence_domain_digest", "tenant_ref",
            "rule_snapshot_ref", "observation_limit_ref",
            "maximum_converged_boundary_ref", "resource_budget_ref",
            "parameter_snapshot_digest", "claim_ref", "related_claim_refs",
            "relation_constraints_digest",
        )
        if any(
            getattr(projected_source_scope, name) != getattr(proof.scope, name)
            for name in structural_fields
        ):
            return fail("SOURCE_SCOPE_PROJECTION_BINDING_MISMATCH")
        if (
            receipt.checker_ref != self.proof_revalidation_verifier.checker_ref
            or (
                self._proof_revalidation_checker_version is not None
                and receipt.checker_version != self._proof_revalidation_checker_version
            )
            or proof.scope.tenant_ref != source_revalidation_scope.tenant_ref
        ):
            return fail("SOURCE_REVALIDATION_AUTHORITY_OR_TENANT_MISMATCH")
        if (
            tuple(sorted(set(proof.dependency_refs))) != proof.dependency_refs
            or contract.required_proof_refs != proof.dependency_refs
        ):
            return fail("SOURCE_PROOF_DEPENDENCY_CONTRACT_MISMATCH")
        root = next(
            (node for node in certificate.nodes if node.node_ref == certificate.root_node_ref),
            None,
        )
        if root is None or not isinstance(root.output_structure, dict):
            return fail("SOURCE_CERTIFICATE_ROOT_OUTPUT_MISSING")
        assignment = root.output_structure.get("assignment", {})
        if not isinstance(assignment, dict):
            return fail("SOURCE_CERTIFICATE_ASSIGNMENT_INVALID")
        role_subject_bound = (
            not attestation.binding.semantic_role
            or (
                assignment.get("semantic_role") == attestation.binding.semantic_role
                and assignment.get("subject_ref") == attestation.binding.subject_ref
            )
        )
        if (
            not role_subject_bound
            and attestation.binding.semantic_role in {
                "R01_PARTICIPANT_P_ID_DENIAL",
                "R01_DERIVED_TARGET_P_ID_DENIAL",
            }
        ):
            # P_ID_COUNTERFACTUAL_DENIAL nodes have a closed, canonical
            # assignment schema. Their typed source_ref / denied_target_ref
            # fields carry the subject binding; adding role fields to the
            # node would change the proof protocol and invalidate its replay.
            source_ref = assignment.get("source_ref")
            target_ref = assignment.get("denied_target_ref")
            relation_matches = assignment.get("relation_ref") == attestation.relation_ref
            identity_targets_match = (
                isinstance(source_ref, str)
                and tuple(contract.required_identity_target_refs) == (source_ref,)
            )
            if attestation.binding.semantic_role == "R01_PARTICIPANT_P_ID_DENIAL":
                role_subject_bound = (
                    root.output_structure.get("effect") == "P_ID_COUNTERFACTUAL_DENIAL_PROVEN"
                    and source_ref == attestation.binding.subject_ref
                    and target_ref == attestation.binding.subject_ref
                    and relation_matches
                    and isinstance(assignment.get("denied_constraint_ref"), str)
                    and assignment["denied_constraint_ref"].startswith("constraint:")
                    and identity_targets_match
                )
            else:
                role_subject_bound = (
                    root.output_structure.get("effect") == "P_ID_COUNTERFACTUAL_DENIAL_PROVEN"
                    and isinstance(source_ref, str)
                    and source_ref.startswith("object:")
                    and source_ref != attestation.binding.subject_ref
                    and target_ref == attestation.binding.subject_ref
                    and relation_matches
                    and identity_targets_match
                )
        semantic_fact_bound = (
            attestation.binding.semantic_role not in {
                "R02_SOURCE_CORE_BREAKAGE",
                "R02_SOURCE_CATEGORICAL_ALIENATION",
            }
            or (
                assignment.get("semantic_fact_digest")
                == attestation.binding.semantic_fact_digest
            )
        )
        if (
            contract.tenant_ref != proof.scope.tenant_ref
            or contract.scope_id != proof.scope.scope_id
            or contract.target_ref != proof.scope.target_ref
            or contract.semantic_version != proof.scope.semantic_version
            or contract.expected_structure_ref != root.output_structure.get("structure_ref")
            or contract.expected_effect != root.output_structure.get("effect")
            or contract.expected_assignment_digest != digest(assignment)
            or (bool(attestation.binding.semantic_role) and not role_subject_bound)
            or not semantic_fact_bound
            or tuple(contract.required_assumption_refs) != tuple(certificate.assumption_refs)
            or not self.target_contract_verifier.verify(contract, now=now)
        ):
            return fail("SOURCE_TARGET_CONTRACT_BINDING_OR_SIGNATURE_INVALID")
        if not self.proof_revalidation_verifier.verify(
            receipt, task, proof, source_revalidation_scope, now=now,
        ):
            return fail("SOURCE_REVALIDATION_RECEIPT_INVALID_FOR_ATTESTED_SCOPE")
        return True

    def verify_ecological_artifacts(self, bundle: ProofReplayInputBundle):
        """Verify the relation artifact and every bounded transitive source attestation."""
        inconclusive = False
        inconclusive_reasons = []
        for artifact in bundle.ecological_relation_artifacts:
            artifact_certificate_digest = getattr(artifact, "certificate_digest", None)
            bundle_certificate_digest = getattr(
                getattr(bundle, "certificate", None), "certificate_digest", None,
            )
            if (
                artifact_certificate_digest is not None
                and bundle_certificate_digest is not None
                and bundle_certificate_digest != artifact_certificate_digest
            ):
                if bundle.ecological_proof_reference_attestations:
                    if bundle.source_proof_target_contract is None:
                        return False
                    has_counterfactual_denial = any(
                        node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
                        for node in bundle.certificate.nodes
                    )
                    if not has_counterfactual_denial:
                        # A local-proof source task is rooted at its own proof
                        # ref. Authenticate its exact dependency closure with
                        # the same bounded attestation graph and trust-profile
                        # verifiers used by relation-root replay.
                        direct_attestations = tuple(
                            item for item in bundle.ecological_proof_reference_attestations
                            if item.parent_proof_ref == bundle.proof.proof_ref
                        )
                        if (
                            not direct_attestations
                            or any(
                                item.binding.source_kind != "LOCAL_PROOF_CERTIFICATE"
                                for item in direct_attestations
                            )
                            or tuple(sorted(
                                item.binding.proof_ref for item in direct_attestations
                            )) != bundle.proof.dependency_refs
                            or any(
                                item.relation_ref != artifact.relation_ref
                                for item in bundle.ecological_proof_reference_attestations
                            )
                        ):
                            return False
                        direct_bindings = {
                            item.binding.proof_ref: item.binding
                            for item in direct_attestations
                        }
                        reference_nodes = {
                            node.node_ref for node in bundle.certificate.nodes
                            if isinstance(node.output_structure, Mapping)
                            and isinstance(node.output_structure.get("effect"), str)
                            and node.output_structure["effect"].startswith(
                                "ECOLOGICAL_PROOF_REFERENCE:"
                            )
                        }
                        if reference_nodes != {
                            item.certificate_node_ref for item in direct_bindings.values()
                        }:
                            return False
                        for item in direct_attestations:
                            if validate_nested_proof_source_edge(
                                bundle.certificate, item.binding,
                            ):
                                return False
                        closure_issues = validate_proof_source_closure_graph(
                            bundle.ecological_proof_reference_attestations,
                            direct_bindings,
                            artifact.relation_ref,
                            root_proof_ref=bundle.proof.proof_ref,
                            max_nodes=512,
                            max_depth=MAX_PROOF_SOURCE_CLOSURE_DEPTH,
                        )
                        if closure_issues:
                            return False
                        relation_kind = getattr(
                            artifact.relation_kind, "value", artifact.relation_kind,
                        )
                        proof_rule_profile = self.ecological_proof_reference_rules.get(
                            relation_kind, {},
                        )
                        attestation_by_edge = {
                            (item.parent_proof_ref, item.binding.proof_ref): item
                            for item in bundle.ecological_proof_reference_attestations
                        }
                        children_by_parent = {}
                        for item in bundle.ecological_proof_reference_attestations:
                            if item.parent_proof_ref:
                                children_by_parent.setdefault(
                                    item.parent_proof_ref, [],
                                ).append(item)
                        visited_edges = set()
                        visiting = set()

                        def verify_local_source(edge, depth):
                            nonlocal inconclusive
                            if depth > MAX_PROOF_SOURCE_CLOSURE_DEPTH:
                                return False
                            attestation = attestation_by_edge.get(edge)
                            if attestation is None:
                                return False
                            proof_ref = attestation.binding.proof_ref
                            if proof_ref in visiting:
                                return False
                            if edge in visited_edges:
                                return True
                            visited_edges.add(edge)
                            visiting.add(proof_ref)
                            binding = attestation.binding
                            allowed = proof_rule_profile.get(binding.source_kind)
                            if not allowed:
                                inconclusive_reasons.append(
                                    "ECOLOGICAL_PROOF_REFERENCE_RULE_KIND_MISSING:"
                                    + binding.source_kind
                                )
                                inconclusive = True
                            elif (
                                binding.rule_ref, binding.rule_version, binding.rule_digest
                            ) not in allowed:
                                return False
                            if binding.source_kind == "P_ID_RECEIPT":
                                verified = self._verify_p_id_attestation(
                                    bundle, attestation, self.now(),
                                )
                            elif binding.source_kind == "LOCAL_PROOF_CERTIFICATE":
                                verified = self._verify_local_proof_attestation(
                                    bundle, attestation, self.now(),
                                )
                            else:
                                return False
                            if verified is False:
                                return False
                            if verified is None:
                                inconclusive = True
                                inconclusive_reasons.append(
                                    "ECOLOGICAL_PROOF_REFERENCE_VERIFICATION_INCONCLUSIVE:"
                                    + proof_ref
                                )
                            for child in children_by_parent.get(proof_ref, []):
                                if not verify_local_source(
                                    (proof_ref, child.binding.proof_ref), depth + 1,
                                ):
                                    return False
                            visiting.remove(proof_ref)
                            return True

                        for root in sorted(
                            key for key in attestation_by_edge
                            if key[0] == bundle.proof.proof_ref
                        ):
                            if not verify_local_source(root, 1):
                                return False
                        if visited_edges != set(attestation_by_edge):
                            return False
                # Source-proof tasks replay their own typed source certificate;
                # their parent relation artifact is not evaluated as a root here.
                continue
            if artifact.schema_version not in {
                "lcse-ecological-relation-proof/3",
                "lcse-ecological-relation-proof/4",
                "lcse-ecological-relation-proof/5",
                "lcse-ecological-relation-proof/6",
                "lcse-ecological-relation-proof/7",
                "lcse-ecological-relation-proof/8",
                "lcse-ecological-relation-proof/9",
            }:
                return False
            validate_artifact = getattr(artifact, "validate", None)
            if callable(validate_artifact):
                if validate_artifact():
                    return False
            elif artifact.schema_version in {
                "lcse-ecological-relation-proof/5",
                "lcse-ecological-relation-proof/6",
                "lcse-ecological-relation-proof/7",
            }:
                # Schema/5 is the first version whose durable R01 witness graph
                # is mandatory; an untyped object cannot enter independent replay.
                return False
            relation_kind = getattr(artifact.relation_kind, "value", artifact.relation_kind)
            profile = self.ecological_rule_profiles.get(
                (relation_kind, artifact.schema_version),
                self.ecological_rule_profiles.get(relation_kind),
            )
            if profile is None:
                inconclusive = True
                inconclusive_reasons.append(
                    "ECOLOGICAL_RULE_PROFILE_MISSING:" + artifact.schema_version
                )
                continue
            if set(profile) != set(artifact.proof_obligation_kinds):
                return False
            for obligation in artifact.obligation_bindings:
                allowed = profile.get(obligation.obligation_kind)
                observed = set(zip(
                    obligation.rule_refs, obligation.rule_versions, obligation.rule_digests,
                ))
                if not allowed or not observed or not observed.issubset(allowed):
                    return False

            relation_ref = getattr(artifact, "relation_ref", None)
            raw_bindings = getattr(artifact, "proof_reference_bindings", None)
            raw_attestations = getattr(bundle, "ecological_proof_reference_attestations", ())
            if (not isinstance(relation_ref, str) or not relation_ref.startswith("relation:")
                or not isinstance(raw_bindings, (tuple, list))
                or not isinstance(raw_attestations, (tuple, list))
                or len(raw_attestations) > 512):
                return False
            attestation_order = tuple(
                (item.relation_ref, item.parent_proof_ref, item.binding.proof_ref)
                for item in raw_attestations
            )
            if attestation_order != tuple(sorted(attestation_order)):
                return False

            expected_direct = {}
            for binding in raw_bindings:
                proof_ref = getattr(binding, "proof_ref", None)
                node_ref = getattr(binding, "certificate_node_ref", None)
                validate_binding = getattr(binding, "validate", None)
                if (not isinstance(proof_ref, str) or not proof_ref
                    or not isinstance(node_ref, str) or not node_ref
                    or not callable(validate_binding) or validate_binding()):
                    return False
                if proof_ref in expected_direct or any(
                    item.certificate_node_ref == node_ref
                    for item in expected_direct.values()
                ):
                    return False
                expected_direct[proof_ref] = binding

            # Direct relation-root reference nodes must commit to the exact
            # source evidence closure declared by their typed attestations.
            # Nested edges are checked against their parent source certificate
            # by validate_nested_proof_source_edge.
            # Schema/8 adds source-evidence closure to the relation-root
            # certificate protocol. Earlier artifact schemas remain readable
            # under their historical node contract and are not retroactively
            # required to carry this additive binding.
            root_certificate = getattr(bundle, "certificate", None)
            if (
                artifact.schema_version in {"lcse-ecological-relation-proof/8", "lcse-ecological-relation-proof/9"}
                and root_certificate is not None
            ):
                root_certificate_nodes = {
                    node.node_ref: node for node in root_certificate.nodes
                }
                for binding in expected_direct.values():
                    source_node = root_certificate_nodes.get(binding.certificate_node_ref)
                    if (
                        source_node is None
                        or source_node.evidence_refs != binding.source_evidence_refs
                    ):
                        return False

            closure_issues = validate_proof_source_closure_graph(
                tuple(raw_attestations),
                expected_direct,
                relation_ref,
                max_nodes=512,
                max_depth=MAX_PROOF_SOURCE_CLOSURE_DEPTH,
            )
            if closure_issues:
                return False
            attestation_by_edge = {
                (item.parent_proof_ref, item.binding.proof_ref): item
                for item in raw_attestations
            }
            children_by_parent = {}
            for item in raw_attestations:
                if item.parent_proof_ref:
                    children_by_parent.setdefault(item.parent_proof_ref, []).append(item)

            proof_rule_profile = self.ecological_proof_reference_rules.get(relation_kind, {})
            visited_edges = set()
            visiting = set()

            def verify_source(edge, depth):
                nonlocal inconclusive
                if depth > MAX_PROOF_SOURCE_CLOSURE_DEPTH:
                    return False
                attestation = attestation_by_edge.get(edge)
                if attestation is None:
                    return False
                proof_ref = attestation.binding.proof_ref
                if proof_ref in visiting:
                    return False
                if edge in visited_edges:
                    return True
                visited_edges.add(edge)
                visiting.add(proof_ref)
                binding = attestation.binding
                allowed = proof_rule_profile.get(binding.source_kind)
                if not allowed:
                    inconclusive = True
                    inconclusive_reasons.append(
                        "ECOLOGICAL_PROOF_REFERENCE_RULE_KIND_MISSING:"
                        + binding.source_kind
                    )
                elif (binding.rule_ref, binding.rule_version, binding.rule_digest) not in allowed:
                    return False

                if binding.source_kind == "P_ID_RECEIPT":
                    verified = self._verify_p_id_attestation(bundle, attestation, self.now())
                elif binding.source_kind == "LOCAL_PROOF_CERTIFICATE":
                    verified = self._verify_local_proof_attestation(bundle, attestation, self.now())
                else:
                    return False
                if verified is False:
                    return False
                if verified is None:
                    inconclusive = True
                    inconclusive_reasons.append(
                        "ECOLOGICAL_PROOF_REFERENCE_VERIFICATION_INCONCLUSIVE:"
                        + proof_ref
                    )

                children = children_by_parent.get(proof_ref, [])
                # The shared source-closure validator has already enforced
                # dependency equality, child reference-node coverage, nested
                # edge binding, acyclicity and the finite depth budget. This
                # traversal adds only the trust-profile-specific signature
                # and V6 receipt verification for each source node.
                for child in children:
                    if not verify_source(
                        (proof_ref, child.binding.proof_ref), depth + 1,
                    ):
                        return False
                visiting.remove(proof_ref)
                return True

            roots = sorted(
                key for key in attestation_by_edge if key[0] == ""
            )
            for root in roots:
                if not verify_source(root, 1):
                    return False
            if visited_edges != set(attestation_by_edge):
                return False

        self.last_ecological_artifact_inconclusive_reasons = tuple(
            sorted(set(inconclusive_reasons))
        )
        return None if inconclusive else True

    def now(self) -> datetime:
        return self.evaluation_time.astimezone(timezone.utc) if self.evaluation_time else datetime.now(timezone.utc)

    @classmethod
    def from_file(cls, path: str | Path) -> "HMACReferenceTrustProfile":
        target = Path(path)
        if not target.is_absolute():
            raise ValueError("TRUST_PROFILE_PATH_MUST_BE_ABSOLUTE")
        stat_result = target.stat()
        if not target.is_file() or stat.S_IMODE(stat_result.st_mode) & 0o077:
            raise ValueError("TRUST_PROFILE_FILE_PERMISSIONS_INVALID")
        if stat_result.st_size <= 0 or stat_result.st_size > MAX_TRUST_PROFILE_BYTES:
            raise ValueError("TRUST_PROFILE_FILE_SIZE_INVALID")
        return cls(_load_json_bytes(target.read_bytes()))


class _BundleEvidenceStore:
    def __init__(self, bundle: ProofReplayInputBundle):
        self.bundle = bundle
        self.snapshot_value = bundle.evidence_snapshot
        self.scope_id = bundle.plan.new_scope.scope_id
        self.tenant_ref = bundle.plan.new_scope.tenant_ref

    def tenant_context(self) -> str:
        return self.tenant_ref

    def verify_integrity(self) -> bool:
        try:
            claim_ids = tuple(sorted(item.claim_id for item in self.snapshot_value.claims))
            projection = EvidenceDomainSnapshot.from_evidence_store_snapshot(
                self.snapshot_value, claim_ids=claim_ids, scope_id=self.scope_id,
            )
            return not projection.validate()
        except Exception:
            return False

    def snapshot(self):
        return self.snapshot_value

    def snapshot_for_claims(self, claim_ids, scope_id, *, now=None):
        requested = tuple(claim_ids)
        if (
            scope_id == self.scope_id
            and requested == self.bundle.plan.new_scope.claim_refs
        ):
            return self.snapshot_value
        for frame in self.bundle.ecological_counterfactual_frames:
            if (
                scope_id == frame.scope_snapshot.scope_id
                and requested == frame.scope_snapshot.claim_refs
            ):
                return frame.evidence_snapshot
        raise ValueError("BUNDLE_EVIDENCE_SCOPE_MISMATCH")


class _BundleRuleStore:
    def __init__(self, bundle: ProofReplayInputBundle, verifier: HMACRuleAuthorityVerifier):
        self.snapshot_value = bundle.rule_snapshot
        self.verifier = verifier
        self.tenant_ref = bundle.plan.new_scope.tenant_ref

    def tenant_context(self) -> str:
        return self.tenant_ref

    def verify_integrity(self) -> bool:
        if self.snapshot_value.tenant_ref != self.tenant_ref or self.snapshot_value.validate():
            return False
        for rule, receipt in zip(
            self.snapshot_value.rules, self.snapshot_value.publication_receipts,
        ):
            try:
                verify_transition = getattr(self.verifier, "verify_transition", None)
                if receipt.action == "PUBLISH":
                    valid = self.verifier.verify(receipt, rule, now=_aware(receipt.issued_at))
                else:
                    valid = (
                        callable(verify_transition)
                        and verify_transition(receipt, rule, now=_aware(receipt.issued_at))
                    )
                if valid is not True:
                    return False
            except Exception:
                return False
        return True

    def snapshot(self):
        return self.snapshot_value

    def get_rule(self, rule_ref: str, rule_version: str, *, now: datetime):
        if not self.verify_integrity():
            raise ValueError("BUNDLE_RULE_SNAPSHOT_UNTRUSTED")
        current = now.astimezone(timezone.utc)
        for rule in self.snapshot_value.rules:
            if rule_ref_for_record(rule) != rule_ref or rule.version != rule_version:
                continue
            if rule.status is not RuleStatus.ACTIVE:
                return None
            if _aware(rule.effective_at) > current:
                return None
            if rule.expires_at and _aware(rule.expires_at) <= current:
                return None
            return rule
        return None

    def get_rule_with_receipt(self, rule_ref: str, rule_version: str, *, now: datetime):
        rule = self.get_rule(rule_ref, rule_version, now=now)
        if rule is None:
            return None
        for candidate, receipt in zip(
            self.snapshot_value.rules, self.snapshot_value.publication_receipts,
        ):
            if candidate.rule_id == rule.rule_id and candidate.version == rule.version:
                return candidate, receipt
        return None


class _BundleExpressionProvider:
    def __init__(self, bundle: ProofReplayInputBundle):
        self.tenant_ref = bundle.plan.new_scope.tenant_ref
        self.documents = {
            item.rule.formal_expression_ref: item.expression
            for item in bundle.rule_artifacts
        }

    def tenant_context(self) -> str:
        return self.tenant_ref

    def verify_integrity(self) -> bool:
        return all(
            not (
                validate_finite_rule_v3(expression)
                if isinstance(expression, FiniteRuleExpressionV3)
                else validate_finite_rule_v2(expression)
            )
            for expression in self.documents.values()
        )

    def resolve(self, expression_ref: str):
        try:
            return self.documents[expression_ref]
        except KeyError as exc:
            raise ValueError("BUNDLE_RULE_EXPRESSION_MISSING") from exc


class _BundleTargetContractStore:
    def __init__(self, bundle: ProofReplayInputBundle):
        self.contract = bundle.target_contract

    def tenant_context(self) -> str:
        return self.contract.tenant_ref

    def verify_integrity(self) -> bool:
        return not self.contract.validate()

    def get(self, contract_ref: str):
        return self.contract if self.contract.contract_ref == contract_ref else None


class _BundleScopeSnapshotProvider:
    def __init__(self, bundle: ProofReplayInputBundle):
        self.bundle = bundle
        self.tenant_ref = bundle.plan.new_scope.tenant_ref
        self.snapshots = {}
        snapshots = [bundle.old_scope_snapshot, bundle.new_scope_snapshot]
        snapshots.extend(
            frame.scope_snapshot for frame in bundle.ecological_counterfactual_frames
        )
        for snapshot in snapshots:
            if snapshot is not None:
                self.snapshots["open-domain-scope-sha256:" + snapshot.scope_digest] = snapshot

    def tenant_context(self) -> str:
        return self.tenant_ref

    def verify_integrity(self) -> bool:
        try:
            for ref, snapshot in self.snapshots.items():
                if snapshot.validate() or (
                    "open-domain-scope-sha256:" + snapshot.scope_digest
                ) != ref:
                    return False
            return True
        except Exception:
            return False

    def get_scope_snapshot_by_ref(self, snapshot_ref: str):
        return self.snapshots.get(snapshot_ref)


def evaluate_bundle(bundle: ProofReplayInputBundle, profile: HMACReferenceTrustProfile):
    if bundle.trust_profile_ref != profile.trust_profile_ref:
        raise ValueError("TRUST_PROFILE_REFERENCE_MISMATCH")
    if not bundle.committed_scope_snapshots_required and not profile.allow_legacy_scope_snapshots:
        raise ValueError("LEGACY_SCOPE_SNAPSHOT_NOT_ALLOWED")
    if bundle.validate():
        raise ValueError("PROOF_REPLAY_BUNDLE_INVALID")

    # Before an unapproved ecological rule profile can force an
    # INCONCLUSIVE result, still verify the cryptographic trust envelope that
    # is independent of ecological predicate semantics: the root relation
    # target contract and every publication receipt in the pinned rule snapshot.
    # A missing semantic profile must not skip these trust checks.
    if bundle.ecological_relation_artifacts:
        target_verifier = getattr(profile, "target_contract_verifier", None)
        rule_verifier = getattr(profile, "rule_authority_verifier", None)
        if not callable(getattr(target_verifier, "verify", None)) or not callable(
            getattr(rule_verifier, "verify", None)
        ):
            return CheckerDecision(
                checker_ref=profile.checker_ref,
                checker_version=profile.checker_version,
                status=ProofRevalidationStatus.INCONCLUSIVE,
                certificate_digest=bundle.certificate.certificate_digest,
                dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                input_bundle_digest=bundle.bundle_digest,
            )
        if not profile.target_contract_verifier.verify(
            bundle.target_contract, now=profile.now(),
        ):
            profile.last_v6_failure_reason = "ROOT_TARGET_CONTRACT_INVALID"
            return CheckerDecision(
                checker_ref=profile.checker_ref,
                checker_version=profile.checker_version,
                status=ProofRevalidationStatus.FAIL,
                certificate_digest=bundle.certificate.certificate_digest,
                dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                input_bundle_digest=bundle.bundle_digest,
            )
        for rule, receipt in zip(
            bundle.rule_snapshot.rules,
            bundle.rule_snapshot.publication_receipts,
        ):
            if not profile.rule_authority_verifier.verify(
                receipt, rule, now=profile.now(),
            ):
                profile.last_v6_failure_reason = "RULE_PUBLICATION_RECEIPT_INVALID"
                return CheckerDecision(
                    checker_ref=profile.checker_ref,
                    checker_version=profile.checker_version,
                    status=ProofRevalidationStatus.FAIL,
                    certificate_digest=bundle.certificate.certificate_digest,
                    dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                    evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                    assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                    input_bundle_digest=bundle.bundle_digest,
                )

        # A structurally valid ecological artifact is not proof that its
        # obligation predicates have approved meanings. Never let the generic
        # finite-rule checker turn one into PASS without that semantic profile.
        profile_status = profile.verify_ecological_artifacts(bundle)
        if profile_status is False:
            profile.last_v6_failure_reason = "ECOLOGICAL_ARTIFACT_OR_SOURCE_CLOSURE_INVALID"
            return CheckerDecision(
                checker_ref=profile.checker_ref,
                checker_version=profile.checker_version,
                status=ProofRevalidationStatus.FAIL,
                certificate_digest=bundle.certificate.certificate_digest,
                dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                input_bundle_digest=bundle.bundle_digest,
            )
        relation_root_task = any(
            getattr(artifact, "certificate_digest", None) in {
                None, bundle.certificate.certificate_digest,
            }
            for artifact in bundle.ecological_relation_artifacts
        )
        if relation_root_task:
            for artifact in bundle.ecological_relation_artifacts:
                if getattr(artifact, "schema_version", None) in {
                    "lcse-ecological-relation-proof/5",
                    "lcse-ecological-relation-proof/6",
                "lcse-ecological-relation-proof/7",
                }:
                    constraints = tuple(
                        item for item in bundle.new_scope_snapshot.relation_constraints
                        if isinstance(item, EcologicalRelationConstraint)
                        and item.relation_ref == artifact.relation_ref
                    )
                    if len(constraints) != 1:
                        return CheckerDecision(
                            checker_ref=profile.checker_ref,
                            checker_version=profile.checker_version,
                            status=ProofRevalidationStatus.INCONCLUSIVE,
                            certificate_digest=bundle.certificate.certificate_digest,
                            dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                            evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                            assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                            input_bundle_digest=bundle.bundle_digest,
                        )
                    validation_issues = artifact.validate_against(
                        certificate=bundle.certificate,
                        constraint=constraints[0],
                        scope_snapshot=bundle.new_scope_snapshot,
                        evidence_snapshot=bundle.evidence_snapshot,
                        rule_snapshot=bundle.rule_snapshot,
                        target_contract=bundle.target_contract,
                    )
                    if validation_issues:
                        profile.last_v6_failure_reason = (
                            "ECOLOGICAL_ARTIFACT_FRAME_INVALID:"
                            + "|".join(validation_issues[:8])
                        )
                        return CheckerDecision(
                            checker_ref=profile.checker_ref,
                            checker_version=profile.checker_version,
                            status=ProofRevalidationStatus.FAIL,
                            certificate_digest=bundle.certificate.certificate_digest,
                            dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                            evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                            assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                            input_bundle_digest=bundle.bundle_digest,
                        )
        if (
            bundle.ecological_relation_artifacts
            and not relation_root_task
            and bundle.source_proof_target_contract is None
        ):
            return CheckerDecision(
                checker_ref=profile.checker_ref,
                checker_version=profile.checker_version,
                status=ProofRevalidationStatus.INCONCLUSIVE,
                certificate_digest=bundle.certificate.certificate_digest,
                dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                input_bundle_digest=bundle.bundle_digest,
            )
        # Only the relation-root task may conclude the relation family. A
        # dependency/source task replays its own certificate under the expanded
        # context and never inherits the root relation's semantic conclusion.
        # Public availability is intentionally not checked here: candidate
        # semantics and independent replay must complete before the release
        # gate can be promoted. Admission remains fail-closed on availability.
        if profile_status is not True:
            # Cryptographic source closure may be fully verified, but neither a
            # trust-profile allowlist nor a valid root certificate can promote
            # a relation whose domain semantics are still DECLARED_NOT_FORMALIZED.
            return CheckerDecision(
                checker_ref=profile.checker_ref,
                checker_version=profile.checker_version,
                status=ProofRevalidationStatus.INCONCLUSIVE,
                certificate_digest=bundle.certificate.certificate_digest,
                dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                input_bundle_digest=bundle.bundle_digest,
            )
        if relation_root_task:
            for artifact in bundle.ecological_relation_artifacts:
                constraints = tuple(
                    item for item in bundle.new_scope_snapshot.relation_constraints
                    if isinstance(item, EcologicalRelationConstraint)
                    and item.relation_ref == artifact.relation_ref
                )
                if len(constraints) != 1:
                    return CheckerDecision(
                        checker_ref=profile.checker_ref,
                        checker_version=profile.checker_version,
                        status=ProofRevalidationStatus.INCONCLUSIVE,
                        certificate_digest=bundle.certificate.certificate_digest,
                        dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                        evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                        assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                        input_bundle_digest=bundle.bundle_digest,
                    )
                relation_attestations = tuple(
                    item for item in bundle.ecological_proof_reference_attestations
                    if item.relation_ref == artifact.relation_ref
                )
                participant_identity_evidence = {
                    item.binding.participant_ref: (
                        item.identity_contract, item.identity_record,
                    )
                    for item in relation_attestations
                    if item.binding.source_kind == "P_ID_RECEIPT"
                    and not getattr(item, "parent_proof_ref", "")
                }
                verified_p_id_receipt_refs = tuple(sorted({
                    item.identity_record.receipt.receipt_ref
                    for item in relation_attestations
                    if item.binding.source_kind == "P_ID_RECEIPT"
                    and getattr(item, "identity_record", None) is not None
                    and getattr(item.identity_record, "receipt", None) is not None
                }))
                # profile.verify_ecological_artifacts() has independently
                # authenticated the entire source-proof DAG. Required relation
                # proofs may be transitive dependencies (not only direct root
                # attestations), and a closure may carry additional verified
                # source proofs that are not themselves required by this
                # relation. Pass every verified local proof ref and require
                # complete coverage; never manufacture a verified set from the
                # artifact's own declaration.
                verified_proof_refs = tuple(sorted({
                    item.binding.proof_ref
                    for item in relation_attestations
                    if item.binding.source_kind == "LOCAL_PROOF_CERTIFICATE"
                }))
                declared_required_proof_refs = tuple(sorted(
                    getattr(artifact, "required_proof_refs", ())
                ))
                if not set(declared_required_proof_refs).issubset(verified_proof_refs):
                    return CheckerDecision(
                        checker_ref=profile.checker_ref,
                        checker_version=profile.checker_version,
                        status=ProofRevalidationStatus.INCONCLUSIVE,
                        certificate_digest=bundle.certificate.certificate_digest,
                        dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                        evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                        assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                        input_bundle_digest=bundle.bundle_digest,
                    )
                semantic_result = verify_ecological_relation_semantics(
                    constraint=constraints[0],
                    scope_snapshot=bundle.new_scope_snapshot,
                    evidence_snapshot_digest=bundle.evidence_snapshot.snapshot_digest,
                    participant_identity_evidence=participant_identity_evidence,
                    artifact=artifact,
                    proof_reference_attestations=relation_attestations,
                    verified_proof_refs=verified_proof_refs,
                    verified_p_id_receipt_refs=verified_p_id_receipt_refs,
                    relation_certificate=bundle.certificate,
                    allow_unformalized_candidate=relation_root_task,
                    counterfactual_frames=getattr(bundle, "ecological_counterfactual_frames", ()),
                )
                if semantic_result.status is EcologicalRelationSemanticStatus.REJECTED:
                    profile.last_v6_failure_reason = (
                        "ECOLOGICAL_RELATION_SEMANTIC_REJECTED:"
                        + "|".join(getattr(semantic_result, "issues", ())[:8])
                    )
                    return CheckerDecision(
                        checker_ref=profile.checker_ref,
                        checker_version=profile.checker_version,
                        status=ProofRevalidationStatus.FAIL,
                        certificate_digest=bundle.certificate.certificate_digest,
                        dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                        evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                        assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                        input_bundle_digest=bundle.bundle_digest,
                    )
                if semantic_result.status is not EcologicalRelationSemanticStatus.PROVEN:
                    return CheckerDecision(
                        checker_ref=profile.checker_ref,
                        checker_version=profile.checker_version,
                        status=ProofRevalidationStatus.INCONCLUSIVE,
                        certificate_digest=bundle.certificate.certificate_digest,
                        dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                        evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                        assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                        input_bundle_digest=bundle.bundle_digest,
                    )
    
    p_id_identity_node_verifier = None
    counterfactual_denial_nodes = tuple(
        node for node in bundle.certificate.nodes
        if node.node_kind == P_ID_COUNTERFACTUAL_DENIAL_NODE_KIND
    )
    if counterfactual_denial_nodes:
        source_services = {}
        for denial_node in counterfactual_denial_nodes:
            denial_assignment = denial_node.output_structure.get("assignment", {})
            if not isinstance(denial_assignment, Mapping) or len(denial_node.input_node_refs) != 1:
                return CheckerDecision(
                    checker_ref=profile.checker_ref,
                    checker_version=profile.checker_version,
                    status=ProofRevalidationStatus.INCONCLUSIVE,
                    certificate_digest=bundle.certificate.certificate_digest,
                    dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                    evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                    assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                    input_bundle_digest=bundle.bundle_digest,
                )
            parent_node = next(
                (item for item in bundle.certificate.nodes
                 if item.node_ref == denial_node.input_node_refs[0]),
                None,
            )
            relation_constraints = tuple(
                item for item in bundle.new_scope_snapshot.relation_constraints
                if isinstance(item, EcologicalRelationConstraint)
                and item.relation_ref == denial_assignment.get("relation_ref")
            )
            if parent_node is None or len(relation_constraints) != 1:
                return CheckerDecision(
                    checker_ref=profile.checker_ref,
                    checker_version=profile.checker_version,
                    status=ProofRevalidationStatus.INCONCLUSIVE,
                    certificate_digest=bundle.certificate.certificate_digest,
                    dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                    evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                    assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                    input_bundle_digest=bundle.bundle_digest,
                )
            relation_kind = getattr(
                relation_constraints[0].relation_kind, "value",
                relation_constraints[0].relation_kind,
            )
            allowed_rules = profile.ecological_proof_reference_rules.get(
                relation_kind, {},
            ).get("P_ID_RECEIPT", frozenset())
            if (parent_node.rule_ref, parent_node.rule_version, parent_node.rule_digest) not in allowed_rules:
                profile.last_v6_failure_reason = (
                    "P_ID_DENIAL_PARENT_RULE_NOT_ALLOWED:"
                    + parent_node.rule_ref + "@" + parent_node.rule_version
                )
                return CheckerDecision(
                    checker_ref=profile.checker_ref,
                    checker_version=profile.checker_version,
                    status=ProofRevalidationStatus.FAIL,
                    certificate_digest=bundle.certificate.certificate_digest,
                    dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                    evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                    assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                    input_bundle_digest=bundle.bundle_digest,
                )
            source_proof_ref = denial_assignment.get("source_identity_proof_ref")
            # Select the proof-reference edge that belongs to this replay
            # root. A standalone P_ID-denial source task binds its receipt as a
            # child of the current proof; an ecological relation-root bundle
            # binds participant receipts as direct root edges (empty parent).
            # Other transitive copies are validated by the source-closure pass
            # but must not be replayed in this task's scope.
            relation_root_bundle = any(
                getattr(artifact, "certificate_digest", "")
                == bundle.certificate.certificate_digest
                for artifact in bundle.ecological_relation_artifacts
            )
            if relation_root_bundle:
                # The relation artifact's participant receipts are direct root
                # edges; nested copies belong to the source-proof DAG.
                allowed_parent_refs = {""}
            else:
                # A source task may inherit a P_ID receipt through any ancestor
                # proof (A -> B -> C). Resolve that bounded ancestor set from
                # the already-attested local-proof edges rather than assuming
                # the receipt is a direct child of the current proof.
                parents_by_child = {}
                for attestation in bundle.ecological_proof_reference_attestations:
                    if attestation.binding.source_kind == "LOCAL_PROOF_CERTIFICATE":
                        parents_by_child.setdefault(
                            attestation.binding.proof_ref, set(),
                        ).add(attestation.parent_proof_ref)
                allowed_parent_refs = {bundle.proof.proof_ref}
                frontier = [bundle.proof.proof_ref]
                while frontier:
                    child_ref = frontier.pop()
                    for parent_ref in parents_by_child.get(child_ref, ()):
                        if parent_ref and parent_ref not in allowed_parent_refs:
                            allowed_parent_refs.add(parent_ref)
                            frontier.append(parent_ref)
            source_attestations = tuple(
                item for item in bundle.ecological_proof_reference_attestations
                if item.relation_ref == denial_assignment.get("relation_ref")
                and item.binding.source_kind == "P_ID_RECEIPT"
                and item.binding.proof_ref == source_proof_ref
                and item.parent_proof_ref in allowed_parent_refs
            )
            if not source_attestations:
                profile.last_v6_failure_reason = (
                    "P_ID_RECEIPT_SOURCE_EDGE_MISSING:"
                    + ",".join(sorted(allowed_parent_refs))
                )
                return CheckerDecision(
                    checker_ref=profile.checker_ref,
                    checker_version=profile.checker_version,
                    status=ProofRevalidationStatus.INCONCLUSIVE,
                    certificate_digest=bundle.certificate.certificate_digest,
                    dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                    evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                    assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                    input_bundle_digest=bundle.bundle_digest,
                )
            identity_source_keys = {
                (
                    getattr(item.identity_contract, "contract_ref", ""),
                    getattr(item.identity_record, "projection_digest", ""),
                    getattr(getattr(item.identity_record, "receipt", None), "receipt_ref", ""),
                    getattr(
                        getattr(item, "identity_revocation_snapshot", None),
                        "snapshot_digest", "",
                    ),
                )
                for item in source_attestations
            }
            if len(identity_source_keys) != 1:
                profile.last_v6_failure_reason = "P_ID_DENIAL_SOURCE_IDENTITY_CONFLICT"
                return CheckerDecision(
                    checker_ref=profile.checker_ref,
                    checker_version=profile.checker_version,
                    status=ProofRevalidationStatus.FAIL,
                    certificate_digest=bundle.certificate.certificate_digest,
                    dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                    evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                    assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                    input_bundle_digest=bundle.bundle_digest,
                )
            # Standalone P_ID-denial source tasks do not carry a parent
            # ecological relation artifact, so the artifact-closure pass may
            # not have populated the verified identity-service cache. Verify
            # the matching receipt edge here as well; for relation-root tasks
            # this is an idempotent recheck of the already authenticated edge.
            for source_attestation in source_attestations:
                source_status = profile._verify_p_id_attestation(
                    bundle, source_attestation, profile.now(),
                )
                if source_status is not True:
                    if source_status is False:
                        profile.last_v6_failure_reason = "P_ID_RECEIPT_ATTESTATION_INVALID"
                    return CheckerDecision(
                        checker_ref=profile.checker_ref,
                        checker_version=profile.checker_version,
                        status=(
                            ProofRevalidationStatus.FAIL if source_status is False
                            else ProofRevalidationStatus.INCONCLUSIVE
                        ),
                        certificate_digest=bundle.certificate.certificate_digest,
                        dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                        evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                        assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                        input_bundle_digest=bundle.bundle_digest,
                    )
            source_identity_service = profile._verified_p_id_identity_services.get(source_proof_ref)
            if source_identity_service is None:
                profile.last_v6_failure_reason = "P_ID_RECEIPT_IDENTITY_SERVICE_MISSING"
                return CheckerDecision(
                    checker_ref=profile.checker_ref,
                    checker_version=profile.checker_version,
                    status=ProofRevalidationStatus.INCONCLUSIVE,
                    certificate_digest=bundle.certificate.certificate_digest,
                    dependency_refs=tuple(sorted(bundle.proof.dependency_refs)),
                    evidence_refs=tuple(sorted(bundle.proof.evidence_refs)),
                    assumption_refs=tuple(sorted(bundle.proof.assumption_refs)),
                    input_bundle_digest=bundle.bundle_digest,
                )
            source_services[source_proof_ref] = PIdIdentityProofNodeVerifier(
                source_identity_service,
            )

        class _PIdIdentityVerifierSet:
            def __init__(self, services):
                self.services = dict(services)

            def _for_node(self, node, field):
                assignment = node.output_structure.get("assignment", {})
                proof_ref = assignment.get(field) if isinstance(assignment, Mapping) else None
                return self.services.get(proof_ref)

            def verify_node(self, node, **kwargs):
                verifier = self._for_node(node, "identity_proof_ref")
                if verifier is None:
                    return SimpleNamespace(status="INCONCLUSIVE", issues=())
                return verifier.verify_node(node, **kwargs)

            def verify_counterfactual_denial_node(
                self, node, source_reference_node, **kwargs,
            ):
                verifier = self._for_node(node, "source_identity_proof_ref")
                if verifier is None:
                    return SimpleNamespace(status="INCONCLUSIVE", issues=())
                return verifier.verify_counterfactual_denial_node(
                    node, source_reference_node, **kwargs,
                )

        p_id_identity_node_verifier = _PIdIdentityVerifierSet(source_services)

    evidence_store = _BundleEvidenceStore(bundle)
    rule_store = _BundleRuleStore(bundle, profile.rule_authority_verifier)
    expression_provider = _BundleExpressionProvider(bundle)
    target_store = _BundleTargetContractStore(bundle)
    scope_provider = _BundleScopeSnapshotProvider(bundle)
    checker = FiniteRuleCompositionalCertificateChecker(
        rule_store, expression_provider, evidence_store,
        evidence_verifier=profile.evidence_verifier,
        revocation_verifier=profile.revocation_verifier,
        target_contract_store=target_store,
        target_contract_verifier=profile.target_contract_verifier,
        checker_ref=profile.checker_ref,
        checker_version=profile.checker_version,
        scope_snapshot_provider=scope_provider,
        max_total_assignments=profile.max_total_assignments,
        clock=profile.now,
        p_id_identity_node_verifier=p_id_identity_node_verifier,
    )
    decision = checker.check_with_certificate(
        bundle.plan, bundle.task, bundle.proof, bundle.certificate,
        idempotency_key=bundle.task.task_id, heartbeat=lambda: None,
        source_proof_target_contract=bundle.source_proof_target_contract,
        ecological_counterfactual_frames=_counterfactual_frames_for_certificate(
            bundle.certificate, bundle.ecological_counterfactual_frames,
        ),
    )
    decision = replace(decision, input_bundle_digest=bundle.bundle_digest)
    if decision.status is ProofRevalidationStatus.FAIL:
        profile.last_v6_failure_reason = (
            "FINITE_RULE_CERTIFICATE_REPLAY_FAILED:"
            + getattr(checker, "last_failure_reason", "UNCLASSIFIED")
        )
    elif decision.status is ProofRevalidationStatus.INCONCLUSIVE:
        profile.last_v6_failure_reason = (
            "FINITE_RULE_CERTIFICATE_REPLAY_INCONCLUSIVE:"
            + getattr(checker, "last_failure_reason", "UNCLASSIFIED")
        )
    issues = decision.validate(bundle.task)
    if issues:
        raise ValueError("CHECKER_DECISION_INVALID|" + "|".join(issues))
    return decision


def _response(request: dict[str, Any], decision):
    body = {
        "checker_ref": decision.checker_ref,
        "checker_version": decision.checker_version,
        "status": decision.status.value,
        "certificate_digest": decision.certificate_digest,
        "dependency_refs": list(decision.dependency_refs),
        "evidence_refs": list(decision.evidence_refs),
        "assumption_refs": list(decision.assumption_refs),
        "input_bundle_digest": decision.input_bundle_digest,
    }
    if decision.instance_ref:
        body["instance_ref"] = decision.instance_ref
    return {
        "protocol": BUNDLE_PROTOCOL,
        "idempotency_key": request["idempotency_key"],
        "decision": body,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="lcse-proof-checker-worker")
    parser.add_argument("--trust-profile-file", required=True)
    args = parser.parse_args(argv)
    try:
        profile = HMACReferenceTrustProfile.from_file(args.trust_profile_file)
        raw = sys.stdin.buffer.read(MAX_WORKER_REQUEST_BYTES + 1)
        if len(raw) > MAX_WORKER_REQUEST_BYTES:
            raise ValueError("WORKER_REQUEST_SIZE_EXCEEDED")
        request = _load_json_bytes(raw)
        if (
            set(request) != {"protocol", "idempotency_key", "input_bundle"}
            or request.get("protocol") != BUNDLE_PROTOCOL
            or not isinstance(request.get("idempotency_key"), str)
            or not isinstance(request.get("input_bundle"), dict)
        ):
            raise ValueError("WORKER_REQUEST_SCHEMA_INVALID")
        bundle = ProofReplayInputBundle.from_payload(request["input_bundle"])
        if request["idempotency_key"] != bundle.task.task_id:
            raise ValueError("WORKER_IDEMPOTENCY_KEY_MISMATCH")
        decision = evaluate_bundle(bundle, profile)
        response = _response(request, decision)
        sys.stdout.write(json.dumps(
            response, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
            allow_nan=False,
        ))
        sys.stdout.write("\n")
        return 0
    except Exception as exc:
        detail = str(exc).split("|", 1)[0]
        code = detail if detail and all(
            char.isupper() or char.isdigit() or char == "_" for char in detail
        ) else "UNCLASSIFIED"
        if isinstance(exc, NameError):
            parts = str(exc).split("'")
            if len(parts) >= 3 and parts[1]:
                missing = "".join(
                    char.upper() if char.isalnum() else "_"
                    for char in parts[1]
                )
                code = "WORKER_NAME_ERROR_" + missing[:64]
        sys.stderr.write(type(exc).__name__ + ":" + code + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
