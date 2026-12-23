from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.evidence import (
    ClaimRecord, EvidenceRecord, EvidenceVerification, HMACEvidenceVerifier,
)
from lcse_nextgen.evidence_store import SQLiteEvidenceStore
from lcse_nextgen.protocol import HMACReadbackVerifier, ProtocolLifecycle
from lcse_nextgen.readback_evidence import EvidenceStoreReadbackResolver


NOW = datetime(2026, 12, 24, 3, 0, tzinfo=timezone.utc)
KEY = b"readback-evidence-test-key-at-least-32-bytes"
TARGET = "structure:readback:account"
SCOPE = "scope:readback:account"
PROVIDER = "provider:readback:account"
PREDICATES = ("postcondition:balance", "postcondition:status")


def make_spec(predicate_ref, path, expected):
    body = {
        "condition_ref": predicate_ref,
        "output_structure_ref": TARGET,
        "scope_id": SCOPE,
        "attribute_path": tuple(path),
        "expected_value": expected,
        "output_digest": "f" * 64,
        "evidence_refs": ("evidence:readback:bound",),
        "rule_snapshot_ref": "rule:readback:v1",
        "rule_snapshot_digest": "e" * 64,
        "checker_ref": "checker:postcondition:v1",
        "checker_version": "1.0",
    }
    spec = {**body, "comparison_operator": "EQ"}
    spec["witness_digest"] = digest(body)
    return spec


def _satisfies(actual, expected, operator):
    if type(actual) is not type(expected):
        return False
    if operator == "EQ":
        return actual == expected
    if operator == "NE":
        return actual != expected
    if operator == "LT":
        return actual < expected
    if operator == "LE":
        return actual <= expected
    if operator == "GT":
        return actual > expected
    if operator == "GE":
        return actual >= expected
    return False


def build_store(tmp_path, *, balance=100, outcome="MATCH"):
    verifier = HMACEvidenceVerifier(KEY, "evidence:readback-test:v1")
    store = SQLiteEvidenceStore(
        tmp_path / "readback-evidence.sqlite",
        verifier=verifier, tenant_ref="tenant:readback-test",
    )
    specs = (
        make_spec(PREDICATES[0], ("balance",), 100),
        make_spec(PREDICATES[1], ("status",), "active"),
    )
    observed_attributes = {"balance": balance, "status": "active"}
    observed_state_hash = digest(observed_attributes)
    claim_ids = []
    for index, spec in enumerate(specs):
        predicate_ref = spec["condition_ref"]
        satisfied = _satisfies(
            observed_attributes[spec["attribute_path"][0]],
            spec["expected_value"], spec["comparison_operator"],
        )
        claim = ClaimRecord(
            f"claim:readback:{index}", TARGET, predicate_ref, "true", SCOPE, "sem:1",
        )
        store.register_claim(claim, now=NOW)
        payload = {
            "claim_id": claim.claim_id, "subject_ref": TARGET,
            "predicate_ref": predicate_ref, "scope_id": SCOPE,
            "target_structure_ref": TARGET, "observed_version": 7,
            "provider_ref": PROVIDER, "observed_state_hash": observed_state_hash,
            "observed_attributes": observed_attributes,
        }
        record = EvidenceRecord(
            f"evidence:readback:{index}", claim.claim_id,
            "SUPPORTS" if satisfied else "REFUTES",
            f"source:readback:{index}", f"family:readback:{index}",
            SCOPE, NOW.isoformat(), payload, digest(payload),
            EvidenceVerification.VERIFIED, (NOW + timedelta(hours=1)).isoformat(),
            (f"provenance:readback:{index}",),
        )
        receipt = verifier.sign(
            record, verified_at=NOW.isoformat(),
            expires_at=(NOW + timedelta(hours=1)).isoformat(),
        )
        store.append_evidence(record, receipt=receipt, now=NOW)
        claim_ids.append(claim.claim_id)
    snapshot = store.snapshot_for_claims(tuple(sorted(claim_ids)), SCOPE, now=NOW)
    contract = (
        "readback-contract:typed", TARGET, 7, "identity:readback:v1",
        SCOPE, PROVIDER, PREDICATES, specs,
    )
    receipt = SimpleNamespace(
        provider_ref=PROVIDER, outcome=outcome,
        observation_evidence_snapshot_digest=snapshot.snapshot_digest,
        observed_state_hash=observed_state_hash, observed_at=NOW.isoformat(),
    )
    return store, contract, receipt


def test_readback_resolver_recomputes_snapshot_and_semantically_checks_all_postconditions(tmp_path):
    store, contract, receipt = build_store(tmp_path)
    resolver = EvidenceStoreReadbackResolver(store)
    assert resolver.verify(receipt, contract, now=NOW + timedelta(seconds=5))
    assert not resolver.verify(
        SimpleNamespace(
            provider_ref="provider:other", outcome="MATCH",
            observation_evidence_snapshot_digest=receipt.observation_evidence_snapshot_digest,
            observed_state_hash=receipt.observed_state_hash, observed_at=NOW.isoformat(),
        ),
        contract, now=NOW + timedelta(seconds=5),
    )


def test_readback_resolver_rejects_supporting_evidence_when_observed_value_fails(tmp_path):
    store, contract, receipt = build_store(tmp_path, balance=99, outcome="MATCH")
    assert not EvidenceStoreReadbackResolver(store).verify(
        receipt, contract, now=NOW + timedelta(seconds=5),
    )


def test_readback_resolver_accepts_a_proven_mismatch_outcome(tmp_path):
    store, contract, receipt = build_store(tmp_path, balance=99, outcome="MISMATCH")
    assert EvidenceStoreReadbackResolver(store).verify(
        receipt, contract, now=NOW + timedelta(seconds=5),
    )


def test_readback_resolver_ignores_older_observations_for_the_same_claim(tmp_path):
    store, contract, receipt = build_store(tmp_path)
    verifier = store.verifier
    claim = next(c for c in store.snapshot(now=NOW).claims if c.predicate_ref == PREDICATES[0])
    old_payload = {
        "claim_id": claim.claim_id, "subject_ref": TARGET,
        "predicate_ref": PREDICATES[0], "scope_id": SCOPE,
        "target_structure_ref": TARGET, "observed_version": 6,
        "provider_ref": PROVIDER, "observed_state_hash": digest({"balance": 99, "status": "active"}),
        "observed_attributes": {"balance": 99, "status": "active"},
    }
    old_time = NOW - timedelta(hours=1)
    old_record = EvidenceRecord(
        "evidence:readback:old", claim.claim_id, "SUPPORTS",
        "source:readback:old", "family:readback:old",
        SCOPE, old_time.isoformat(), old_payload, digest(old_payload),
        EvidenceVerification.VERIFIED, (NOW + timedelta(hours=1)).isoformat(),
        ("provenance:readback:old",),
    )
    old_receipt = verifier.sign(
        old_record, verified_at=NOW.isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    store.append_evidence(old_record, receipt=old_receipt, now=NOW)
    assert EvidenceStoreReadbackResolver(store).verify(
        receipt, contract, now=NOW + timedelta(seconds=5),
    )


def test_hmac_readback_verifier_requires_independent_typed_evidence_resolution(tmp_path):
    store, contract, evidence_receipt = build_store(tmp_path)
    resolver = EvidenceStoreReadbackResolver(store)
    verifier = HMACReadbackVerifier(
        b"readback-hmac-key-at-least-32-bytes-long!!",
        "readback:hmac:test", evidence_resolver=resolver,
    )
    record = ProtocolLifecycle(
        "protocol:readback:evidence", request_hash="1" * 64, sir_hash="2" * 64,
        target_structure_ref=TARGET, readback_contracts=(contract,),
    )
    receipt = verifier.sign(
        record, readback_contract_ref=contract[0],
        target_structure_ref=TARGET, observed_version=7,
        observed_state_hash=evidence_receipt.observed_state_hash, outcome="MATCH",
        observed_at=NOW.isoformat(), receipt_id="readback:hmac:evidence",
        provider_ref=PROVIDER,
        observation_evidence_snapshot_digest=evidence_receipt.observation_evidence_snapshot_digest,
    )
    assert verifier.verify(receipt, record, now=NOW + timedelta(seconds=5))


def test_readback_resolver_rejects_conflict_even_with_a_fresh_signed_snapshot(tmp_path):
    store, contract, receipt = build_store(tmp_path)
    verifier = store.verifier
    claim = next(c for c in store.snapshot(now=NOW).claims if c.predicate_ref == PREDICATES[0])
    payload = {
        "claim_id": claim.claim_id, "subject_ref": TARGET,
        "predicate_ref": PREDICATES[0], "scope_id": SCOPE,
        "target_structure_ref": TARGET, "observed_version": 7,
        "provider_ref": PROVIDER, "observed_state_hash": receipt.observed_state_hash,
        "observed_attributes": {"balance": 100, "status": "active"},
    }
    refuting = EvidenceRecord(
        "evidence:readback:refute", claim.claim_id, "REFUTES",
        "source:readback:refute", "family:readback:refute",
        SCOPE, NOW.isoformat(), payload, digest(payload),
        EvidenceVerification.VERIFIED, (NOW + timedelta(hours=1)).isoformat(),
        ("provenance:readback:refute",),
    )
    signed = verifier.sign(
        refuting, verified_at=NOW.isoformat(),
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
    )
    store.append_evidence(refuting, receipt=signed, now=NOW)
    claim_ids = tuple(sorted(c.claim_id for c in store.snapshot(now=NOW).claims))
    new_snapshot = store.snapshot_for_claims(claim_ids, SCOPE, now=NOW)
    conflicted_receipt = SimpleNamespace(
        provider_ref=PROVIDER, outcome="MATCH",
        observation_evidence_snapshot_digest=new_snapshot.snapshot_digest,
        observed_state_hash=receipt.observed_state_hash, observed_at=NOW.isoformat(),
    )
    assert not EvidenceStoreReadbackResolver(store).verify(
        conflicted_receipt, contract, now=NOW + timedelta(seconds=5),
    )
