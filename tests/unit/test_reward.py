# BEGIN FUNCTION INDEX
# tests.unit.test_reward.verified_result() -> Result | Undocumented
# tests.unit.test_reward.decided() -> Result | Undocumented
# tests.unit.test_reward.test_rejects_forged_job_digest(decided: Result) -> None | Undocumented
# tests.unit.test_reward.test_decided_and_polarity(decided: Result) -> None | I1: fresh matching positive and negative results give (1,true) and (0,true).
# tests.unit.test_reward.test_undecided_is_masked(decided: Result, status: str) -> None | I2: each of the six remaining statuses gives (null,false).
# tests.unit.test_reward.test_failed_execution_cannot_score(decided: Result) -> None | Undocumented
# tests.unit.test_reward.test_forged_verified_is_controlled_failure(decided: Result) -> None | I3: VERIFIED without evidence raises a controlled Failure, never a numeric value.
# tests.unit.test_reward._with_anchor(result: Result, **changes: object) -> Result | Undocumented
# tests.unit.test_reward._claim_job(result: Result) -> Job | Undocumented
# tests.unit.test_reward._with_claim(result: Result, **changes: object) -> Result | Undocumented
# tests.unit.test_reward._with_evidence(result: Result, **changes: object) -> Result | Undocumented
# tests.unit.test_reward.test_inconsistent_synthetic_evidence_rejected(decided: Result, mutate: Callable[[Result], Result]) -> None | I3: inconsistent synthetic evidence is rejected with a controlled Failure.
# tests.unit.test_reward.test_timing_does_not_change_reward(anchor_ms: int, claim_ms: int) -> None | I4: fast and slow trials with the same verified inputs give the same reward.
# tests.unit.test_reward.test_projection_does_not_mutate_result(repeats: int) -> None | I6 (nonmutation): repeated projection leaves the frozen result unchanged.
# END FUNCTION INDEX
"""Reward tests for docs/design/reward.md and docs/test-plans/reward.md.

I1 test_decided_and_polarity; I2 test_undecided_is_masked; I3 test_forged_verified_is_controlled_failure
and test_inconsistent_synthetic_evidence_rejected; I4 test_timing_does_not_change_reward;
I6 (nonmutation part) test_projection_does_not_mutate_result.
"""

import copy
import hashlib
from collections.abc import Callable
from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from hit_verifier.reward import project_reward
from hit_verifier.types import Evidence, Execution, Failure, Job, Limits, Profile, Result, Reward


def verified_result() -> Result:
    profile = Profile("v", "a", "b", "c", "d", Limits(1, 1, 1, 1))
    anchor = Execution(
        Job("Anchor", b"anchor", hashlib.sha256(b"anchor").hexdigest()),
        profile,
        "exit",
        0,
        b"",
        b"",
        1,
    )
    claim = Execution(
        Job("Claim", b"claim", hashlib.sha256(b"claim").hexdigest()),
        profile,
        "exit",
        0,
        b"",
        b"",
        2,
    )
    evidence = Evidence(anchor.job.sha256, "finite", "positive", anchor, claim)
    return Result("VERIFIED", "spec", "candidate", profile, (), (anchor, claim), evidence)


@pytest.fixture
def decided() -> Result:
    return verified_result()


def test_rejects_forged_job_digest(decided: Result) -> None:
    assert decided.evidence is not None
    claim = replace(
        decided.evidence.claim, job=replace(decided.evidence.claim.job, source=b"changed")
    )
    evidence = replace(decided.evidence, claim=claim)
    with pytest.raises(Failure):
        project_reward(replace(decided, evidence=evidence, runs=(evidence.anchor, claim)))


def test_decided_and_polarity(decided: Result) -> None:
    """I1: fresh matching positive and negative results give (1,true) and (0,true)."""
    assert project_reward(decided) == Reward(1, True)
    assert decided.evidence is not None
    negative = replace(decided.evidence, polarity="negative")
    assert project_reward(replace(decided, status="REFUTED", evidence=negative)) == Reward(0, True)
    with pytest.raises(Failure):
        project_reward(replace(decided, evidence=negative))
    with pytest.raises(Failure):
        project_reward(replace(decided, evidence=None))
    with pytest.raises(Failure):
        project_reward(replace(decided, runs=()))


@pytest.mark.parametrize(
    "status",
    ["INVALID_SYNTAX", "INVALID_TYPE", "UNSUPPORTED", "UNKNOWN", "TIMEOUT", "INTERNAL_ERROR"],
)
def test_undecided_is_masked(decided: Result, status: str) -> None:
    """I2: each of the six remaining statuses gives (null,false)."""
    result = replace(decided, status=status, evidence=None)  # type: ignore[arg-type]
    assert project_reward(result) == Reward(None, False)
    with pytest.raises(Failure):
        project_reward(replace(result, evidence=decided.evidence))


def test_failed_execution_cannot_score(decided: Result) -> None:
    assert decided.evidence is not None
    failed = replace(decided.evidence.anchor, stop="wall", code=None)
    evidence = replace(decided.evidence, anchor=failed)
    with pytest.raises(Failure):
        project_reward(replace(decided, evidence=evidence, runs=(failed, evidence.claim)))


def test_forged_verified_is_controlled_failure(decided: Result) -> None:
    """I3: VERIFIED without evidence raises a controlled Failure, never a numeric value."""
    with pytest.raises(Failure) as raised:
        project_reward(replace(decided, evidence=None))
    assert raised.value.args == ("INTERNAL_ERROR", "audit", "inconsistent_evidence")


def _with_anchor(result: Result, **changes: object) -> Result:
    assert result.evidence is not None
    anchor = replace(result.evidence.anchor, **changes)
    evidence = replace(result.evidence, anchor=anchor)
    return replace(result, evidence=evidence, runs=(anchor, result.evidence.claim))


def _claim_job(result: Result) -> Job:
    assert result.evidence is not None
    return result.evidence.claim.job


def _with_claim(result: Result, **changes: object) -> Result:
    assert result.evidence is not None
    claim = replace(result.evidence.claim, **changes)
    evidence = replace(result.evidence, claim=claim)
    return replace(result, evidence=evidence, runs=(result.evidence.anchor, claim))


def _with_evidence(result: Result, **changes: object) -> Result:
    assert result.evidence is not None
    return replace(result, evidence=replace(result.evidence, **changes))


INCONSISTENT_MUTATIONS: list[Callable[[Result], Result]] = [
    lambda r: _with_evidence(r, polarity="negative"),
    lambda r: _with_evidence(r, recipe="unknown-recipe"),  # type: ignore[arg-type]
    lambda r: _with_evidence(r, goal_digest="0" * 64),
    lambda r: replace(r, runs=(r.runs[1], r.runs[0])),
    lambda r: replace(r, runs=r.runs[:1]),
    lambda r: _with_anchor(r, stop="wall"),
    lambda r: _with_anchor(r, code=1),
    lambda r: _with_anchor(r, profile=replace(r.profile, revision="other")),
    lambda r: _with_anchor(r, job=replace(r.runs[0].job, selector="Claim")),
    lambda r: _with_claim(r, stop="wall"),
    lambda r: _with_claim(r, code=1),
    lambda r: _with_claim(r, profile=replace(r.profile, revision="other")),
    lambda r: replace(r, status="OTHER", evidence=None),  # type: ignore[arg-type]
    lambda r: _with_claim(r, job=replace(_claim_job(r), selector="Anchor")),
    lambda r: _with_claim(r, job=replace(_claim_job(r), source=b"forged")),
]


@pytest.mark.parametrize("mutate", INCONSISTENT_MUTATIONS)
def test_inconsistent_synthetic_evidence_rejected(
    decided: Result, mutate: Callable[[Result], Result]
) -> None:
    """I3: inconsistent synthetic evidence is rejected with a controlled Failure."""
    with pytest.raises(Failure) as raised:
        project_reward(mutate(decided))
    assert raised.value.args == ("INTERNAL_ERROR", "audit", "inconsistent_evidence")


@settings(max_examples=50, deadline=None)
@given(anchor_ms=st.integers(0, 10**9), claim_ms=st.integers(0, 10**9))
def test_timing_does_not_change_reward(anchor_ms: int, claim_ms: int) -> None:
    """I4: fast and slow trials with the same verified inputs give the same reward."""
    base = verified_result()
    assert base.evidence is not None
    anchor = replace(base.evidence.anchor, elapsed_ms=anchor_ms)
    claim = replace(base.evidence.claim, elapsed_ms=claim_ms)
    timed = replace(
        base,
        runs=(anchor, claim),
        evidence=replace(base.evidence, anchor=anchor, claim=claim),
    )
    assert project_reward(timed) == project_reward(base) == Reward(1, True)


@settings(max_examples=20, deadline=None)
@given(repeats=st.integers(1, 5))
def test_projection_does_not_mutate_result(repeats: int) -> None:
    """I6 (nonmutation): repeated projection leaves the frozen result unchanged."""
    decided = verified_result()
    snapshot = copy.deepcopy(decided)
    outcomes = [project_reward(decided) for _ in range(repeats)]
    assert outcomes == [Reward(1, True)] * repeats
    assert decided == snapshot
