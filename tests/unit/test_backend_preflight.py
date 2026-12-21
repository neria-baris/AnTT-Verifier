# BEGIN FUNCTION INDEX
# tests.unit.test_backend_preflight.test_unqualified_runtime_and_job_preflight() -> None | E6 missing isolation: runtime unqualified, digest/deadline rejected before any spawn.
# tests.unit.test_backend_preflight.test_authenticated_runtime_cannot_reach_a_verdict_before_the_release_gates(monkeypatch: pytest.MonkeyPatch) -> None | Even a fully authenticated host stops in spec, so reward stays excluded (V1, V3 unsigned).
# END FUNCTION INDEX
from hashlib import sha256
from time import monotonic_ns

import pytest

from hit_verifier import backend
from hit_verifier.backend import authenticate_runtime, execute_core
from hit_verifier.orchestrator import verify
from hit_verifier.reward import project_reward
from hit_verifier.types import Failure, Job, Limits, Profile, Reward


def test_unqualified_runtime_and_job_preflight() -> None:
    """E6 missing isolation: runtime unqualified, digest/deadline rejected before any spawn."""
    profile = Profile("v", "a", "b", "c", "d", Limits(1, 1, 1, 1))
    with pytest.raises(Failure) as rejected:
        authenticate_runtime(profile)
    assert rejected.value.args == ("INTERNAL_ERROR", "spec", "runtime_unqualified")
    source = b"example"
    job = Job("Anchor", source, sha256(source).hexdigest())
    with pytest.raises(Failure) as rejected:
        execute_core(job, profile, monotonic_ns() + 10**9)
    assert rejected.value.args == ("INTERNAL_ERROR", "anchor", "confinement_unqualified")
    with pytest.raises(Failure) as rejected:
        execute_core(Job("Claim", source, "bad"), profile, monotonic_ns() + 10**9)
    assert rejected.value.args == ("INTERNAL_ERROR", "claim", "job_digest_mismatch")
    with pytest.raises(Failure) as rejected:
        execute_core(job, profile, 0)
    assert rejected.value.args == ("TIMEOUT", "anchor", "deadline")


def test_authenticated_runtime_cannot_reach_a_verdict_before_the_release_gates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Even a fully authenticated host stops in spec, so reward stays excluded (V1, V3 unsigned)."""
    monkeypatch.setattr(backend, "_authenticate", lambda profile: None)
    digest = "a" * 64
    profile = Profile(
        "3237c1496bb7566637d2bacf51c67d8c984d4e56",
        digest,
        sha256(b"library").hexdigest(),
        "commit",
        digest,
        Limits(60000, 4294967296, 10000000, 4194304),
    )
    result = verify(b"{}", b"", b"library", profile)
    assert (result.status, result.events[-1].detail) == ("INTERNAL_ERROR", "release_gates_unsigned")
    assert result.runs == () and project_reward(result) == Reward(None, False)
