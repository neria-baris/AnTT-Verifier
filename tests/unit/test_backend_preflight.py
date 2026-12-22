# BEGIN FUNCTION INDEX
# tests.unit.test_backend_preflight.test_unqualified_runtime_and_job_preflight() -> None | E6 missing isolation: runtime unqualified, digest/deadline rejected before any spawn.
# END FUNCTION INDEX
from hashlib import sha256
from time import monotonic_ns

import pytest

from hit_verifier.backend import authenticate_runtime, execute_core
from hit_verifier.types import Failure, Job, Limits, Profile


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
