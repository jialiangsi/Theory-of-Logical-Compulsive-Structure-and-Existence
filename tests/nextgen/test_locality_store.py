from dataclasses import replace
from datetime import datetime, timezone
import json
import sqlite3

import pytest

from lcse_nextgen.locality import (
    LocalScope, LocalProofRecord, ProofKind, ProofImpactKind, ScopeExpansionDelta,
)
from lcse_nextgen.locality_store import SQLiteLocalScopeStore
from lcse_nextgen.eag_ps import digest

NOW = datetime(2026, 12, 21, 2, 0, tzinfo=timezone.utc)


def scope(**changes):
    base = LocalScope(
        "tenant:scope:1", "target:1", "anchor:1", "universe:v1",
        "target-contract:v1", "semantic:v1", "rules:v1",
        "evidence:snapshot:v1", "precision:exact", ("assumption:bounded",),
    )
    return replace(base, **changes)


def proof(**changes):
    base = LocalProofRecord(
        "proof:local:1", scope(), ProofKind.INSTANCE,
        ("dependency:identity",), ("evidence:1",), ("assumption:bounded",),
        "a" * 64, "checker:reference:1",
    )
    return replace(base, **changes)


def test_local_scope_store_creates_and_reads_immutable_scope_versions(tmp_path):
    store = SQLiteLocalScopeStore(tmp_path / "locality.db")
    first = store.create_scope(scope(), now=NOW)
    assert first.version == 1 and first.parent_scope_digest == ""
    assert store.create_scope(scope(), now=NOW) == first
    assert store.get_scope("tenant:scope:1") == first
    assert store.get_scope("tenant:scope:1", version=1) == first
    assert store.verify_integrity()
    with pytest.raises(ValueError, match="USE_EXPANSION"):
        store.create_scope(scope(semantic_version="semantic:v2"), now=NOW)


def test_local_scope_store_records_proof_as_unverified_only(tmp_path):
    store = SQLiteLocalScopeStore(tmp_path / "locality.db")
    store.create_scope(scope(), now=NOW)
    status = store.record_proof(proof(), now=NOW)
    assert status.verification_status == "RECORDED_UNVERIFIED"
    restored = store.get_proof("proof:local:1")
    assert restored == status
    assert store.verify_integrity()
    assert any(e["action"] == "PROOF_RECORDED" for e in store.events("tenant:scope:1"))


def test_local_scope_expansion_records_proof_impact_without_widening_old_proof(tmp_path):
    store = SQLiteLocalScopeStore(tmp_path / "locality.db")
    store.create_scope(scope(), now=NOW)
    store.record_proof(proof(), now=NOW)
    expanded_scope = scope(universe_ref="universe:v2")
    expanded = store.expand_scope(
        ScopeExpansionDelta(expanded_scope, added_object_refs=("object:new",)),
        expected_version=1, now=NOW,
    )
    impact = store.get_proof_impact("proof:local:1", expanded.scope_digest)
    assert expanded.version == 2 and expanded.parent_scope_digest == scope().scope_digest
    assert impact is not None and impact.impact is ProofImpactKind.PRESERVED_OLD_SCOPE_ONLY
    assert impact.old_scope_digest == scope().scope_digest
    assert impact.new_scope_digest == expanded.scope_digest
    assert store.get_scope("tenant:scope:1").scope == expanded_scope
    assert store.verify_integrity()


def test_local_scope_expansion_requires_compare_and_swap_version(tmp_path):
    store = SQLiteLocalScopeStore(tmp_path / "locality.db")
    store.create_scope(scope(), now=NOW)
    with pytest.raises(ValueError, match="VERSION_CONFLICT"):
        store.expand_scope(
            ScopeExpansionDelta(scope(universe_ref="universe:v2"),
                added_object_refs=("object:new",)),
            expected_version=2, now=NOW,
        )


def test_local_scope_expansion_persists_parameterized_proof_instance_check(tmp_path):
    store = SQLiteLocalScopeStore(tmp_path / "locality.db")
    store.create_scope(scope(), now=NOW)
    parameterized = proof(proof_kind=ProofKind.PARAMETERIZED,
        parameter_domain_ref="domain:bounded")
    store.record_proof(parameterized, now=NOW)
    expanded = store.expand_scope(
        ScopeExpansionDelta(scope(universe_ref="universe:v2"),
            added_object_refs=("object:new",)),
        expected_version=1, now=NOW,
    )
    impact = store.get_proof_impact(parameterized.proof_ref, expanded.scope_digest)
    assert impact.impact is ProofImpactKind.PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK
    assert impact.new_instance_validation_required
    assert store.verify_integrity()


def test_local_scope_expansion_invalidates_proofs_when_evidence_snapshot_changes(tmp_path):
    store = SQLiteLocalScopeStore(tmp_path / "locality.db")
    store.create_scope(scope(), now=NOW)
    store.record_proof(proof(), now=NOW)
    expanded = store.expand_scope(
        ScopeExpansionDelta(scope(evidence_snapshot_digest="evidence:snapshot:v2"),
            changed_evidence_refs=("evidence:1",)),
        expected_version=1, now=NOW,
    )
    impact = store.get_proof_impact("proof:local:1", expanded.scope_digest)
    assert impact.impact is ProofImpactKind.INVALIDATED_FOR_NEW_SCOPE
    assert "EVIDENCE_SNAPSHOT_CHANGED" in impact.invalidation_reasons
    assert "PROOF_EVIDENCE_CHANGED" in impact.invalidation_reasons
    assert store.verify_integrity()


def test_local_scope_store_rejects_proofs_not_bound_to_a_persisted_scope(tmp_path):
    store = SQLiteLocalScopeStore(tmp_path / "locality.db")
    store.create_scope(scope(), now=NOW)
    foreign = proof(scope=scope(universe_ref="universe:foreign"))
    with pytest.raises(ValueError, match="LOCAL_PROOF_SCOPE_VERSION_NOT_CURRENT"):
        store.record_proof(foreign, now=NOW)


def test_local_scope_store_rejects_proof_reference_rebinding(tmp_path):
    store = SQLiteLocalScopeStore(tmp_path / "locality.db")
    store.create_scope(scope(), now=NOW)
    store.record_proof(proof(), now=NOW)
    with pytest.raises(ValueError, match="IMMUTABLE_CONFLICT"):
        store.record_proof(proof(certificate_digest="b" * 64), now=NOW)


def test_local_scope_store_detects_event_tampering_and_fails_closed_on_reads(tmp_path):
    path = tmp_path / "locality.db"
    store = SQLiteLocalScopeStore(path)
    store.create_scope(scope(), now=NOW)
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE lcse_local_scope_event SET payload_json=? WHERE action='SCOPE_CREATED'",
            ('{"payload_digest":"forged","scope_digest":"forged"}',),
        )
    assert not store.verify_integrity()
    with pytest.raises(ValueError, match="INTEGRITY_FAILED"):
        store.get_scope("tenant:scope:1")


def test_local_scope_store_detects_scope_payload_tampering(tmp_path):
    path = tmp_path / "locality.db"
    store = SQLiteLocalScopeStore(path)
    store.create_scope(scope(), now=NOW)
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE lcse_local_scope_version SET payload_json=? WHERE scope_id=?",
            ('{"scope_id":"tenant:scope:1"}', "tenant:scope:1"),
        )
    assert not store.verify_integrity()


def test_local_scope_store_rejects_memory_database(tmp_path):
    with pytest.raises(ValueError, match="MEMORY_DATABASE_UNSUPPORTED"):
        SQLiteLocalScopeStore(":memory:")

def test_local_scope_store_recomputes_proof_impacts_from_immutable_scope_delta(tmp_path):
    path = tmp_path / "locality-delta.db"
    store = SQLiteLocalScopeStore(path)
    store.create_scope(scope(), now=NOW)
    store.record_proof(proof(), now=NOW)
    store.expand_scope(
        ScopeExpansionDelta(scope(universe_ref="universe:v2"),
            added_object_refs=("object:new",)),
        expected_version=1, now=NOW,
    )
    assert store.verify_integrity()
    with sqlite3.connect(path) as connection:
        row = connection.execute(
            "SELECT sequence,scope_id,version,action,previous_hash,payload_json,occurred_at "
            "FROM lcse_local_scope_event WHERE action='SCOPE_EXPANDED'"
        ).fetchone()
        sequence, scope_id, version, action, previous_hash, payload_json, occurred_at = row
        payload = json.loads(payload_json)
        payload["delta"]["rules_changed"] = True
        payload["delta_digest"] = digest(payload["delta"])
        body = {"sequence": sequence, "scope_id": scope_id, "version": version,
            "action": action, "previous_hash": previous_hash, "payload": payload,
            "occurred_at": occurred_at}
        connection.execute(
            "UPDATE lcse_local_scope_event SET payload_json=?,event_hash=? WHERE sequence=?",
            (json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
             digest(body), sequence),
        )
    assert not store.verify_integrity()


def test_local_scope_store_rejects_late_proof_for_superseded_scope(tmp_path):
    store = SQLiteLocalScopeStore(tmp_path / "local-scope-late-proof.db")
    original = scope()
    store.create_scope(original, now=NOW)
    store.expand_scope(
        ScopeExpansionDelta(
            scope(universe_ref="universe:expanded"),
            added_object_refs=("object:new",),
        ),
        expected_version=1, now=NOW,
    )
    with pytest.raises(ValueError, match="LOCAL_PROOF_SCOPE_VERSION_NOT_CURRENT"):
        store.record_proof(proof(), now=NOW)
    assert store.verify_integrity()
