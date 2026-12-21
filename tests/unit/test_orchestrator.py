# BEGIN FUNCTION INDEX
# tests.unit.test_orchestrator._profile() -> Profile | Return structural profile fields for early-phase tests without a checker.
# tests.unit.test_orchestrator.frontend_only_runtime(monkeypatch: pytest.MonkeyPatch) -> None | Substitute runtime authentication only for this non-certifying unit suite.
# tests.unit.test_orchestrator.test_frontend_failure_precedence(case: str, status: str, phases: tuple[str, ...]) -> None | Input failures produce the expected ledger without any checker execution.
# tests.unit.test_orchestrator.test_invalid_spec_comes_first_and_replay_rejects_changed_input() -> None | Replay of the same invalid bytes is fresh; changed bytes fail identity checks.
# tests.unit.test_orchestrator.test_failure_authority_is_phase_specific(status, phase, reason) -> None | Undocumented
# tests.unit.test_orchestrator.test_stable_replay_compares_abstention_and_recorded_anchor(monkeypatch) -> None | Undocumented
# END FUNCTION INDEX
"""Independent frontend phase and replay tests for the driver."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from hit_verifier import orchestrator
from hit_verifier.orchestrator import replay, verify
from hit_verifier.types import Event, Execution, Failure, Job, Limits, Profile, Result


def _profile() -> Profile:
    """Return structural profile fields for early-phase tests without a checker."""
    return Profile(
        "3237c1496bb7566637d2bacf51c67d8c984d4e56",
        "0" * 64,
        sha256(b"").hexdigest(),
        "test",
        "2" * 64,
        Limits(60000, 4294967296, 10000000, 4194304),
    )


@pytest.fixture(autouse=True)
def frontend_only_runtime(monkeypatch: pytest.MonkeyPatch) -> None:
    """Substitute runtime authentication only for this non-certifying unit suite."""
    monkeypatch.setattr(orchestrator, "authenticate_runtime", lambda profile: None)


@pytest.mark.parametrize(
    ("case", "status", "phases"),
    [
        ("R15", "INVALID_TYPE", ("spec", "parse", "bind")),
        ("R16", "INVALID_SYNTAX", ("spec", "parse")),
        ("R17", "UNSUPPORTED", ("spec", "parse")),
    ],
)
def test_frontend_failure_precedence(case: str, status: str, phases: tuple[str, ...]) -> None:
    """Input failures produce the expected ledger without any checker execution."""
    fixtures = Path(__file__).resolve().parents[1] / "reference" / "fixtures"
    result = verify(
        (fixtures / f"{case}.spec.json").read_bytes(),
        (fixtures / f"{case}.candidate.hit").read_bytes(),
        b"",
        _profile(),
    )
    assert result.status == status
    assert tuple(event.phase for event in result.events) == phases
    assert not result.runs and result.evidence is None


def test_invalid_spec_comes_first_and_replay_rejects_changed_input() -> None:
    """Replay of the same invalid bytes is fresh; changed bytes fail identity checks."""
    profile = _profile()
    original = verify(b"{", b"invalid", b"", profile)
    assert original.status == "INVALID_SYNTAX"
    assert [event.phase for event in original.events] == ["spec"]
    assert replay(b"{", b"invalid", b"", original, profile).status == "INVALID_SYNTAX"
    mismatch = replay(b"{", b"changed", b"", original, profile)
    assert mismatch.status == "INTERNAL_ERROR"
    assert mismatch.events[0].detail == "replay_mismatch"
    wrong_library = replay(b"{", b"invalid", b"changed library", original, profile)
    assert wrong_library.status == "INTERNAL_ERROR"
    assert wrong_library.events[0].detail == "replay_mismatch"


@pytest.mark.parametrize(
    ("status", "phase", "reason"),
    [
        ("INVALID_TYPE", "compile", "bad_type"),
        ("INVALID_SYNTAX", "bind", "bad_syntax"),
        ("UNSUPPORTED", "claim", "unsupported"),
        ("UNKNOWN", "claim", "bad_certificate"),
        ("UNKNOWN", "audit", "source_limit"),
    ],
)
def test_failure_authority_is_phase_specific(status, phase, reason) -> None:
    assert orchestrator._controlled_failure(Failure(status, phase, reason), phase) == (
        "INTERNAL_ERROR",
        "invalid_failure_record",
    )


def test_stable_replay_compares_abstention_and_recorded_anchor(monkeypatch) -> None:
    profile = _profile()
    digest = sha256(b"input").hexdigest()
    anchor_job = Job("Anchor", b"anchor", sha256(b"anchor").hexdigest())
    execution = Execution(anchor_job, profile, "exit", 0, b"", b"", 1)
    prior = Result(
        "UNKNOWN",
        digest,
        digest,
        profile,
        (Event("claim", 2, "source_limit"),),
        (execution,),
        None,
    )
    other_job = replace(anchor_job, source=b"other", sha256=sha256(b"other").hexdigest())
    variations = (
        replace(prior, events=(Event("plan", 2, "source_limit"),)),
        replace(prior, events=(Event("plan", 2, "no_recipe"),)),
        replace(prior, runs=(replace(execution, job=other_job),)),
    )
    for current in variations:
        monkeypatch.setattr(orchestrator, "verify", lambda *_, current=current: current)
        result = replay(b"input", b"input", b"", prior, profile)
        assert result.status == "INTERNAL_ERROR"
        assert result.events[-1].detail == "replay_disagreement"
    fresh = replace(prior, events=(Event("claim", 9, "source_limit"),))
    monkeypatch.setattr(orchestrator, "verify", lambda *_: fresh)
    assert replay(b"input", b"input", b"", prior, profile) == fresh
    timeout = replace(prior, status="TIMEOUT", events=(Event("claim", 60000, "wall_stop"),))
    assert replay(b"input", b"input", b"", timeout, profile) == fresh
