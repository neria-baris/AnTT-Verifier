# BEGIN FUNCTION INDEX
# tests.end_to_end.test_system._approved_profile() -> Profile | Undocumented
# tests.end_to_end.test_system._unavailable() -> str | None | Undocumented
# tests.end_to_end.test_system._inputs(case: str) -> tuple[bytes, bytes] | Undocumented
# tests.end_to_end.test_system._verify(case: str) -> Result | Undocumented
# tests.end_to_end.test_system._summary(case: str) -> tuple[Any, ...] | Undocumented
# tests.end_to_end.test_system._leftovers() -> list[Path] | Undocumented
# tests.end_to_end.test_system.test_reference_case_decision_replay_and_reward(case: str) -> None | Undocumented
# tests.end_to_end.test_system.test_g14_a_relabelled_circle_set_receipt_is_no_evidence() -> None | The genuine R05 receipts certify under their own recipe and not under "rename".
# tests.end_to_end.test_system.test_b9_expanded_candidate_is_unsupported() -> None | Undocumented
# tests.end_to_end.test_system.test_h8_cleanup_fault_is_internal_and_keeps_the_finished_runs(monkeypatch: pytest.MonkeyPatch, failing: int) -> None | Undocumented
# tests.end_to_end.test_system.test_h8_cleanup_fault_is_internal_and_keeps_the_finished_runs.<locals>.broken(group: Path) -> None | Undocumented
# tests.end_to_end.test_system.test_r18_forced_expiry_is_a_timeout_twice_and_then_recovers(monkeypatch: pytest.MonkeyPatch) -> None | Undocumented
# tests.end_to_end.test_system.test_r19_substituted_checker_is_never_a_verdict(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None | Root owns the installed checker, so its path is redirected to an unapproved program.
# tests.end_to_end.test_system.test_r19_substituted_checker_is_never_a_verdict.<locals>.redirected(data: bytes, profile: Profile) -> deployment.DeploymentManifest | Undocumented
# tests.end_to_end.test_system._spec(tag: str, points: str, edges: str='', squares: str='', marks: str='') -> bytes | Undocumented
# tests.end_to_end.test_system._spec.<locals>.rows(text: str) -> list[list[str]] | Undocumented
# tests.end_to_end.test_system.test_additional_boundary_cases(spec: bytes, candidate: bytes, status: str) -> None | Undocumented
# tests.end_to_end.test_system.test_h7_concurrent_requests_match_sequential_ones() -> None | Undocumented
# tests.end_to_end.test_system.test_100_alternating_clean_and_failed_calls_leave_nothing_behind(monkeypatch: pytest.MonkeyPatch) -> None | Undocumented
# tests.end_to_end.test_system.test_100_alternating_clean_and_failed_calls_leave_nothing_behind.<locals>.broken(job: Any, profile: Profile, deadline: int) -> Any | Undocumented
# END FUNCTION INDEX
"""V6: whole requests through verify, replay and reward on the approved confined runtime.

Needs the provisioned Linux host with the operator approval file and a bounded parent scope
(docs/wsl-provisioning.md); elsewhere every test skips, and a skip is not a pass.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from time import monotonic_ns
from typing import Any

import pytest

from hit_verifier import backend, deployment, linux_runner, orchestrator
from hit_verifier.orchestrator import replay, verify
from hit_verifier.reward import project_reward
from hit_verifier.semantics import certify
from hit_verifier.types import Failure, Limits, Profile, Result
from scripts.build_release_library import build_release_library
from scripts.check_generated_proofs import build_case
from tests.unit.proof_cases import fixture

LIBRARY = build_release_library()
FIXTURES = Path(__file__).parents[1] / "reference/fixtures"
CASES: dict[str, dict[str, Any]] = json.loads((FIXTURES / "manifest.json").read_bytes())["cases"]
RUNS = {"VERIFIED": 2, "REFUTED": 2, "UNKNOWN": 1}
REWARDS = {"VERIFIED": (1, True), "REFUTED": (0, True)}


def _approved_profile() -> Profile:
    approved = json.loads(Path(deployment.APPROVED_MANIFEST_PATH).read_bytes())
    return Profile(
        approved["revision"],
        approved["binary_sha256"],
        approved["library_sha256"],
        approved["verifier_revision"],
        approved["lock_sha256"],
        Limits(**approved["limits"]),
    )


def _unavailable() -> str | None:
    try:
        profile = _approved_profile()
        backend._authenticate(profile)  # pyright: ignore[reportPrivateUsage]
    except (OSError, ValueError, RuntimeError) as error:
        return f"no approved confined runtime: {error}"
    return None


_REASON = _unavailable()
pytestmark = pytest.mark.skipif(_REASON is not None, reason=_REASON or "")


def _inputs(case: str) -> tuple[bytes, bytes]:
    return (
        (FIXTURES / f"{case}.spec.json").read_bytes(),
        (FIXTURES / f"{case}.candidate.hit").read_bytes(),
    )


def _verify(case: str) -> Result:
    return verify(*_inputs(case), LIBRARY, _approved_profile())


def _summary(case: str) -> tuple[Any, ...]:
    result = _verify(case)
    reward = project_reward(result)
    return result.status, tuple(run.job.sha256 for run in result.runs), reward.value, reward.include


def _leftovers() -> list[Path]:
    return list(backend._cgroup_parent().glob("hit-*"))  # pyright: ignore[reportPrivateUsage]


@pytest.mark.parametrize("case", [name for name in CASES if name not in ("R18", "R19")])
def test_reference_case_decision_replay_and_reward(case: str) -> None:
    status = CASES[case]["status"]
    first = _verify(case)
    again = replay(*_inputs(case), LIBRARY, first, _approved_profile())
    for result in (first, again):
        assert result.status == status, result.events
        assert len(result.runs) == RUNS.get(status, 0)
        if status == "UNKNOWN":
            assert result.events[-1].detail == "no_recipe"
        assert (result.evidence is not None) == (status in REWARDS)
        reward = project_reward(result)
        assert (reward.value, reward.include) == REWARDS.get(status, (None, False))
    assert _leftovers() == []


def test_g14_a_relabelled_circle_set_receipt_is_no_evidence() -> None:
    """The genuine R05 receipts certify under their own recipe and not under "rename"."""
    problem, profile = fixture("R05"), _approved_profile()
    _, proposal, _ = build_case(problem, LIBRARY)
    goal = orchestrator.build_goal(problem, LIBRARY, profile)
    assert proposal is not None and (proposal.recipe, proposal.polarity) == (
        "circle-set",
        "negative",
    )
    anchor, claim = _verify("R05").runs
    assert certify(problem, goal, profile, proposal, anchor, claim).polarity == "negative"
    with pytest.raises(Failure) as refused:
        certify(problem, goal, profile, replace(proposal, recipe="rename"), anchor, claim)
    assert refused.value.args == ("INTERNAL_ERROR", "audit", "recipe_polarity")


def test_b9_expanded_candidate_is_unsupported() -> None:
    spec, candidate = _inputs("R01")[0], b"hit v1 raw {" + b"point a;" * 8000 + b"}"
    assert len(candidate) == 64013
    first = verify(spec, candidate, LIBRARY, _approved_profile())
    for result in (first, replay(spec, candidate, LIBRARY, first, _approved_profile())):
        assert (result.status, result.runs, result.evidence) == ("UNSUPPORTED", (), None)
        assert [event.phase for event in result.events] == ["spec", "parse", "bind"]
        assert result.events[-1].detail == "shape_limit"
        assert project_reward(result).include is False


@pytest.mark.parametrize("failing", [1, 2])
def test_h8_cleanup_fault_is_internal_and_keeps_the_finished_runs(
    monkeypatch: pytest.MonkeyPatch, failing: int
) -> None:
    clean = linux_runner._cleanup_group  # pyright: ignore[reportPrivateUsage]
    calls: list[Path] = []

    def broken(group: Path) -> None:
        clean(group)
        calls.append(group)
        if len(calls) == failing:
            raise RuntimeError("cleanup fault")

    with monkeypatch.context() as patch:
        patch.setattr(linux_runner, "_cleanup_group", broken)
        result = _verify("R01")
    assert (result.status, result.evidence) == ("INTERNAL_ERROR", None)
    assert result.events[-1].detail == "isolation_failed"
    assert len(result.runs) == failing - 1 and len(calls) == failing
    assert _verify("R01").status == "VERIFIED"


def test_r18_forced_expiry_is_a_timeout_twice_and_then_recovers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = orchestrator.execute_core
    with monkeypatch.context() as patch:
        text = linux_runner._PREFLIGHT  # pyright: ignore[reportPrivateUsage]
        start = "os.execv('/checker'"
        assert text.count(start) == 1
        stalled = text.replace(start, "import time; time.sleep(30)\n" + start)
        patch.setattr(linux_runner, "_PREFLIGHT", stalled)
        patch.setattr(
            orchestrator,
            "execute_core",
            lambda job, profile, _: run(job, profile, monotonic_ns() + 1_000_000_000),
        )
        first = _verify("R18")
        for result in (first, replay(*_inputs("R18"), LIBRARY, first, _approved_profile())):
            assert (result.status, result.evidence) == ("TIMEOUT", None)
            assert [execution.stop for execution in result.runs] == ["wall"]
            assert project_reward(result).include is False
            assert _leftovers() == []
    assert _verify("R01").status == "VERIFIED"


def test_r19_substituted_checker_is_never_a_verdict(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Root owns the installed checker, so its path is redirected to an unapproved program."""
    decode = deployment.decode_deployment_manifest
    fake = Path("/usr/bin/true").resolve()

    def redirected(data: bytes, profile: Profile) -> deployment.DeploymentManifest:
        manifest = decode(data, profile)
        return deployment.DeploymentManifest(
            str(fake), manifest.lock_path, manifest.runner_path, manifest.runner_sha256
        )

    with monkeypatch.context() as patch:
        patch.setattr(deployment, "decode_deployment_manifest", redirected)
        with pytest.raises(ValueError, match="digest mismatch"):
            backend._authenticate(_approved_profile())  # pyright: ignore[reportPrivateUsage]
        first = _verify("R19")
        for result in (first, replay(*_inputs("R19"), LIBRARY, first, _approved_profile())):
            assert (result.status, result.evidence, result.runs) == ("INTERNAL_ERROR", None, ())
            assert result.events[-1].detail == "runtime_unqualified"
            assert project_reward(result).include is False
    assert _verify("R01").status == "VERIFIED"


def _spec(tag: str, points: str, edges: str = "", squares: str = "", marks: str = "") -> bytes:
    def rows(text: str) -> list[list[str]]:
        return [row.split() for row in text.split(";") if row.strip()]

    return json.dumps(
        {
            "v": 1,
            "mode": "equivalence",
            "tag": tag,
            "points": points.split(),
            "edges": rows(edges),
            "squares": rows(squares),
            "marks": rows(marks),
        }
    ).encode()


_CORNERS = "bottom a b; top c d; left a c; right b d"
_SQUARE_MARKS = "x00 a; x10 b; x01 c; x11 d; low bottom; high top; west left; east right; face q"
_SQUARE_CANDIDATE = (
    "hit v1 set { point a; point b; point c; point d; edge bottom:a->b; edge top:c->d; "
    "edge left:a->c; edge right:b->d; edge extra:a->b; square q:left,right,bottom,top; "
    + "".join(f"export {pair.split()[0]}={pair.split()[1]}; " for pair in _SQUARE_MARKS.split(";"))
    + "}"
).encode()


@pytest.mark.parametrize(
    ("spec", "candidate", "status"),
    [
        pytest.param(
            _spec("set", "a b c", "e a c", marks="first a; last c"),
            b"hit v1 set { point a; point b; export first=a; export last=b; }",
            "REFUTED",
            id="X1",
        ),
        pytest.param(
            _spec("set", "a b", marks="x a; y b"),
            b"hit v1 set { point a; point b; export x=a; export y=a; }",
            "REFUTED",
            id="X2",
        ),
        pytest.param(
            _spec("set", "o"),
            b"hit v1 set { point p; point q; edge e:q->p; }",
            "VERIFIED",
            id="X3",
        ),
        pytest.param(
            _spec("set", "a b c d", _CORNERS, "q left right bottom top", _SQUARE_MARKS),
            _SQUARE_CANDIDATE,
            "VERIFIED",
            id="X4",
        ),
    ],
)
def test_additional_boundary_cases(spec: bytes, candidate: bytes, status: str) -> None:
    result = verify(spec, candidate, LIBRARY, _approved_profile())
    assert result.status == status, result.events
    assert (project_reward(result).value, len(result.runs)) == (REWARDS[status][0], 2)


def test_h7_concurrent_requests_match_sequential_ones() -> None:
    cases = ["R01", "R03", "R09", "R10", "R12", "R16"]
    expected = [_summary(case) for case in cases]
    assert [summary[0] for summary in expected] == [CASES[case]["status"] for case in cases]
    with ProcessPoolExecutor(2) as pool:
        assert list(pool.map(_summary, cases)) == expected
    assert _leftovers() == []


def test_100_alternating_clean_and_failed_calls_leave_nothing_behind(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = orchestrator.execute_core

    def broken(job: Any, profile: Profile, deadline: int) -> Any:
        run(job, profile, deadline)
        raise Failure("INTERNAL_ERROR", "anchor", "isolation_failed")

    clean = _summary("R05")
    assert clean[0] == "REFUTED"
    for _ in range(50):
        assert _summary("R05") == clean
        with monkeypatch.context() as patch:
            patch.setattr(orchestrator, "execute_core", broken)
            assert _verify("R05").status == "INTERNAL_ERROR"
        assert _leftovers() == []
