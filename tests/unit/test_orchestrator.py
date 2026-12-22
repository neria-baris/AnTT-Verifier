# BEGIN FUNCTION INDEX
# tests.unit.test_orchestrator._profile() -> Profile | Return structural profile fields for early-phase tests without a checker.
# tests.unit.test_orchestrator.frontend_only_runtime(monkeypatch: pytest.MonkeyPatch) -> None | Substitute runtime authentication only for this non-certifying unit suite.
# tests.unit.test_orchestrator.test_frontend_failure_precedence(case: str, status: str, phases: tuple[str, ...]) -> None | Input failures produce the expected ledger without any checker execution.
# tests.unit.test_orchestrator.test_invalid_spec_comes_first_and_replay_rejects_changed_input() -> None | Replay of the same invalid bytes is fresh; changed bytes fail identity checks.
# tests.unit.test_orchestrator.test_wrong_profile_or_library_stops_before_the_specification() -> None | Undocumented
# tests.unit.test_orchestrator.test_failure_authority_is_phase_specific(status, phase, reason) -> None | Undocumented
# tests.unit.test_orchestrator.test_stable_replay_compares_abstention_and_recorded_anchor(monkeypatch) -> None | Undocumented
# tests.unit.test_orchestrator._verify_with_receipts(monkeypatch: pytest.MonkeyPatch, case: str, **changes: dict[str, object]) -> tuple[Result, list[str]] | Run the real driver on captured checker receipts, recording every launch.
# tests.unit.test_orchestrator._verify_with_receipts.<locals>.launch(job: Job, profile: Profile, deadline: int) -> Execution | Undocumented
# tests.unit.test_orchestrator._replay_r10(prior: Result) -> Result | Undocumented
# tests.unit.test_orchestrator.test_decided_pairs_keep_their_polarity(monkeypatch: pytest.MonkeyPatch, case: str, status: str, reward: int) -> None | Undocumented
# tests.unit.test_orchestrator.test_h14_substituted_goal_is_refused_before_any_launch(monkeypatch: pytest.MonkeyPatch, asked: str, other: str, keep_problem: bool) -> None | Undocumented
# tests.unit.test_orchestrator.test_bad_receipts_stop_at_their_own_phase(monkeypatch: pytest.MonkeyPatch) -> None | Undocumented
# tests.unit.test_orchestrator.test_h5_h11_expiry_in_any_stage_stops_without_a_later_launch(monkeypatch: pytest.MonkeyPatch, stage: str, launches: int) -> None | Undocumented
# tests.unit.test_orchestrator.test_h5_h11_expiry_in_any_stage_stops_without_a_later_launch.<locals>.slow(*arguments: object) -> object | Undocumented
# tests.unit.test_orchestrator.test_h8_h12_fault_in_any_trusted_stage_is_internal(monkeypatch: pytest.MonkeyPatch, stage: str, phase: str, launches: int, fault: Exception) -> None | Undocumented
# tests.unit.test_orchestrator.test_h8_h12_fault_in_any_trusted_stage_is_internal.<locals>.fail(*_: object) -> None | Undocumented
# tests.unit.test_orchestrator.test_h10_h12_checker_stop_is_never_a_verdict_and_replay_is_fresh(monkeypatch: pytest.MonkeyPatch, selector: str, stop: str, code: int | None, status: str) -> None | Undocumented
# tests.unit.test_orchestrator.test_h13_oversized_proof_is_unknown_without_a_claim_run(monkeypatch: pytest.MonkeyPatch) -> None | Undocumented
# tests.unit.test_orchestrator.test_h13_other_source_caps_are_unknown(monkeypatch: pytest.MonkeyPatch, phase: str, launches: list[str]) -> None | Undocumented
# tests.unit.test_orchestrator.test_h12_python_memory_error_beside_a_launch_is_internal(monkeypatch: pytest.MonkeyPatch, selector: str) -> None | Undocumented
# tests.unit.test_orchestrator.test_h12_python_memory_error_beside_a_launch_is_internal.<locals>.assemble(goal: Goal, proposal: Proposal | None) -> Job | Undocumented
# tests.unit.test_orchestrator.test_h9_a_changed_decision_is_a_disagreement(monkeypatch: pytest.MonkeyPatch) -> None | Undocumented
# END FUNCTION INDEX
"""Independent frontend phase and replay tests for the driver."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from hit_verifier import obligations, orchestrator
from hit_verifier.obligations import assemble_job, build_goal
from hit_verifier.orchestrator import replay, verify
from hit_verifier.reward import project_reward
from hit_verifier.types import (
    Event,
    Execution,
    Failure,
    Goal,
    Job,
    Limits,
    Profile,
    Proposal,
    Result,
)
from scripts.build_release_library import build_release_library
from tests.unit.proof_cases import fixture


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
    for other in (
        replay(b"{ ", b"invalid", b"", original, profile),
        replay(b"{", b"invalid", b"", original, replace(profile, verifier_revision="other")),
    ):
        assert (other.status, other.events[0].detail) == ("INTERNAL_ERROR", "replay_mismatch")
    wrong_library = replay(b"{", b"invalid", b"changed library", original, profile)
    assert wrong_library.status == "INTERNAL_ERROR"
    assert wrong_library.events[0].detail == "replay_mismatch"


def test_wrong_profile_or_library_stops_before_the_specification() -> None:
    profile = _profile()
    looser = replace(profile, limits=replace(profile.limits, steps=10000001))
    for used, library, detail in (
        (replace(profile, revision="other"), b"", "invalid_profile"),
        (looser, b"", "invalid_profile"),
        (profile, b"other", "library_digest_mismatch"),
    ):
        result = verify(b"{", b"invalid", library, used)
        assert (result.status, result.events[-1].detail) == ("INTERNAL_ERROR", detail)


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


_LIBRARY = build_release_library()
_RELEASE = replace(_profile(), library_sha256=sha256(_LIBRARY).hexdigest())


def _verify_with_receipts(
    monkeypatch: pytest.MonkeyPatch, case: str, **changes: dict[str, object]
) -> tuple[Result, list[str]]:
    """Run the real driver on captured checker receipts, recording every launch."""
    tests = Path(__file__).resolve().parents[1]
    launches: list[str] = []

    def launch(job: Job, profile: Profile, deadline: int) -> Execution:
        del deadline
        launches.append(job.selector)
        name = f"{case}-{job.selector.lower()}.stdout"
        stdout = (tests / "fixtures/release" / name).read_bytes()
        run = Execution(job, profile, "exit", 0, stdout, b"", 1)
        return replace(run, **changes.get(job.selector, {}))  # pyright: ignore[reportArgumentType]

    monkeypatch.setattr(orchestrator, "execute_core", launch)
    inputs = tests / "reference/fixtures"
    result = verify(
        (inputs / f"{case}.spec.json").read_bytes(),
        (inputs / f"{case}.candidate.hit").read_bytes(),
        _LIBRARY,
        _RELEASE,
    )
    return result, launches


def _replay_r10(prior: Result) -> Result:
    inputs = Path(__file__).resolve().parents[1] / "reference/fixtures"
    spec, candidate = (
        (inputs / name).read_bytes() for name in ("R10.spec.json", "R10.candidate.hit")
    )
    return replay(spec, candidate, _LIBRARY, prior, _RELEASE)


@pytest.mark.parametrize(
    ("case", "status", "reward"), [("R09", "REFUTED", 0), ("R10", "VERIFIED", 1)]
)
def test_decided_pairs_keep_their_polarity(
    monkeypatch: pytest.MonkeyPatch, case: str, status: str, reward: int
) -> None:
    result, launches = _verify_with_receipts(monkeypatch, case)
    assert (result.status, launches) == (status, ["Anchor", "Claim"])
    assert result.evidence is not None and project_reward(result).value == reward


@pytest.mark.parametrize(("asked", "other"), [("R09", "R10"), ("R10", "R09")])
@pytest.mark.parametrize("keep_problem", [False, True])
def test_h14_substituted_goal_is_refused_before_any_launch(
    monkeypatch: pytest.MonkeyPatch, asked: str, other: str, keep_problem: bool
) -> None:
    goal = build_goal(fixture(other), _LIBRARY, _RELEASE)
    if keep_problem:
        goal = replace(goal, problem=fixture(asked))
    monkeypatch.setattr(orchestrator, "build_goal", lambda *_: goal)
    result, launches = _verify_with_receipts(monkeypatch, asked)
    assert (result.status, result.events[-1].detail) == ("INTERNAL_ERROR", "goal_binding_mismatch")
    assert launches == [] and result.evidence is None


def test_bad_receipts_stop_at_their_own_phase(monkeypatch: pytest.MonkeyPatch) -> None:
    result, launches = _verify_with_receipts(monkeypatch, "R10", Anchor={"stdout": b""})
    assert (result.status, result.events[-1].phase) == ("INTERNAL_ERROR", "anchor")
    assert launches == ["Anchor"] and result.evidence is None
    result, _ = _verify_with_receipts(monkeypatch, "R10", Claim={"code": 1})
    assert (result.status, result.events[-1].phase) == ("INTERNAL_ERROR", "claim")
    assert result.evidence is None


@pytest.mark.parametrize(
    ("stage", "launches"),
    [
        ("authenticate_runtime", 0),
        ("parse_candidate", 0),
        ("build_goal", 0),
        ("audit_anchor", 1),
        ("propose_certificate", 1),
        ("certify", 2),
    ],
)
def test_h5_h11_expiry_in_any_stage_stops_without_a_later_launch(
    monkeypatch: pytest.MonkeyPatch, stage: str, launches: int
) -> None:
    now = [0]
    original = getattr(orchestrator, stage)

    def slow(*arguments: object) -> object:
        value = original(*arguments)
        now[0] = 61_000_000_000
        return value

    monkeypatch.setattr(orchestrator, "monotonic_ns", lambda: now[0])
    monkeypatch.setattr(orchestrator, stage, slow)
    result, launched = _verify_with_receipts(monkeypatch, "R10")
    assert (result.status, result.evidence, len(launched)) == ("TIMEOUT", None, launches)


@pytest.mark.parametrize("fault", [RuntimeError("fault"), MemoryError()])
@pytest.mark.parametrize(
    ("stage", "phase", "launches"),
    [
        ("load_specification", "spec", 0),
        ("parse_candidate", "parse", 0),
        ("normalize_presentation", "bind", 0),
        ("bind_public_interface", "bind", 0),
        ("build_goal", "compile", 0),
        ("validate_goal_binding", "compile", 0),
        ("audit_anchor", "anchor", 1),
        ("propose_certificate", "plan", 1),
        ("certify", "audit", 2),
    ],
)
def test_h8_h12_fault_in_any_trusted_stage_is_internal(
    monkeypatch: pytest.MonkeyPatch, stage: str, phase: str, launches: int, fault: Exception
) -> None:
    def fail(*_: object) -> None:
        raise fault

    monkeypatch.setattr(orchestrator, stage, fail)
    result, launched = _verify_with_receipts(monkeypatch, "R10")
    assert (result.status, result.events[-1].phase) == ("INTERNAL_ERROR", phase)
    assert result.evidence is None and len(result.runs) == len(launched) == launches
    assert project_reward(result).include is False


@pytest.mark.parametrize("selector", ["Anchor", "Claim"])
@pytest.mark.parametrize(
    ("stop", "code", "status"),
    [
        ("memory", -9, "UNKNOWN"),
        ("steps", 3, "UNKNOWN"),
        ("wall", None, "TIMEOUT"),
        ("signal", -11, "INTERNAL_ERROR"),
        ("output", -9, "INTERNAL_ERROR"),
        ("spawn", None, "INTERNAL_ERROR"),
        ("exit", 1, "INTERNAL_ERROR"),
    ],
)
def test_h10_h12_checker_stop_is_never_a_verdict_and_replay_is_fresh(
    monkeypatch: pytest.MonkeyPatch, selector: str, stop: str, code: int | None, status: str
) -> None:
    stopped, launched = _verify_with_receipts(
        monkeypatch, "R10", **{selector: {"stop": stop, "code": code}}
    )
    assert (stopped.status, stopped.evidence, launched[-1]) == (status, None, selector)
    assert project_reward(stopped).include is False
    decided, _ = _verify_with_receipts(monkeypatch, "R10")
    assert _replay_r10(stopped).status == "VERIFIED"
    _verify_with_receipts(monkeypatch, "R10", **{selector: {"stop": stop, "code": code}})
    again = _replay_r10(decided)
    assert (again.status, again.evidence) == (status, None)


def test_h13_oversized_proof_is_unknown_without_a_claim_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    huge = Proposal("finite", "positive", b"x" * (8 * 1024 * 1024 + 1))
    monkeypatch.setattr(orchestrator, "propose_certificate", lambda _: huge)
    result, launches = _verify_with_receipts(monkeypatch, "R10")
    terminal = result.events[-1]
    assert (result.status, terminal.phase, terminal.detail) == ("UNKNOWN", "plan", "source_limit")
    assert launches == ["Anchor"] and result.evidence is None
    monkeypatch.setattr(
        orchestrator, "propose_certificate", lambda _: replace(huge, body=huge.body + b"y")
    )
    assert _replay_r10(result).events[-1].detail == "source_limit"


@pytest.mark.parametrize(("phase", "launches"), [("compile", []), ("claim", ["Anchor"])])
def test_h13_other_source_caps_are_unknown(
    monkeypatch: pytest.MonkeyPatch, phase: str, launches: list[str]
) -> None:
    anchor = assemble_job(build_goal(fixture("R10"), _LIBRARY, _RELEASE), None)
    cap = len(anchor.source) - (phase == "compile")
    monkeypatch.setattr(obligations, "_SOURCE_LIMIT", cap)
    result, launched = _verify_with_receipts(monkeypatch, "R10")
    terminal = result.events[-1]
    assert (result.status, terminal.phase, terminal.detail) == ("UNKNOWN", phase, "source_limit")
    assert launched == launches and result.evidence is None


@pytest.mark.parametrize("selector", ["Anchor", "Claim"])
def test_h12_python_memory_error_beside_a_launch_is_internal(
    monkeypatch: pytest.MonkeyPatch, selector: str
) -> None:
    def assemble(goal: Goal, proposal: Proposal | None) -> Job:
        if (proposal is None) == (selector == "Anchor"):
            raise MemoryError
        return assemble_job(goal, proposal)

    monkeypatch.setattr(orchestrator, "assemble_job", assemble)
    result, launched = _verify_with_receipts(monkeypatch, "R10")
    assert (result.status, result.events[-1].phase) == ("INTERNAL_ERROR", selector.lower())
    assert len(result.runs) == len(launched) == (selector == "Claim")
    assert result.evidence is None


def test_h9_a_changed_decision_is_a_disagreement(monkeypatch: pytest.MonkeyPatch) -> None:
    decided, _ = _verify_with_receipts(monkeypatch, "R10")
    assert decided.evidence is not None
    with monkeypatch.context() as patch:
        patch.setattr(orchestrator, "propose_certificate", lambda _: None)
        abstained, _ = _verify_with_receipts(monkeypatch, "R10")
        assert (abstained.status, abstained.events[-1].detail) == ("UNKNOWN", "no_recipe")
        results = [_replay_r10(decided)]
    results += [
        _replay_r10(abstained),
        _replay_r10(replace(decided, status="REFUTED")),
        _replay_r10(replace(decided, evidence=replace(decided.evidence, recipe="rename"))),
    ]
    for result in results:
        assert (result.status, result.evidence) == ("INTERNAL_ERROR", None)
        assert result.events[-1].detail == "replay_disagreement"
    assert _replay_r10(decided).status == "VERIFIED"
