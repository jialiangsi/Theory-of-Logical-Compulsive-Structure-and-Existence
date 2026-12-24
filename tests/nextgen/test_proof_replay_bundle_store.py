from pytest import raises

from lcse_nextgen.proof_replay_bundle import InMemoryProofReplayInputBundleStore


def test_in_memory_v6_bundle_store_is_tenant_scoped_and_starts_integral():
    store = InMemoryProofReplayInputBundleStore("tenant:bundle-store")
    assert store.tenant_context() == "tenant:bundle-store"
    assert store.verify_integrity() is True
    assert store.get_by_task_id("task:missing") is None
    assert store.get_by_digest("0" * 64) is None


def test_in_memory_v6_bundle_store_rejects_noncanonical_or_cross_tenant_objects():
    store = InMemoryProofReplayInputBundleStore("tenant:bundle-store")
    with raises(ValueError, match="PROOF_REPLAY_BUNDLE_STORE_INPUT_INVALID"):
        store.put(object())
    assert store.verify_integrity() is True
