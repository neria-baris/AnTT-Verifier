# BEGIN FUNCTION INDEX
# tests.integration.test_proofs_checker._run(jobs: dict[str, Job], workdir: Path) | Undocumented
# tests.integration.test_proofs_checker._accept_all(named: list[tuple[str, cases.Case]], workdir: Path) -> None | Undocumented
# tests.integration.test_proofs_checker.test_reference_fixtures_are_accepted(tmp_path: Path) -> None | Undocumented
# tests.integration.test_proofs_checker.test_seeded_sweep_is_accepted(tmp_path: Path, seed: int) -> None | Undocumented
# tests.integration.test_proofs_checker.test_frozen_kernel_sample_is_accepted(tmp_path: Path) -> None | The 75 self pairs and the first pair of each two component counts: 87 distinct jobs.
# tests.integration.test_proofs_checker.test_shape_limits_are_accepted(tmp_path: Path) -> None | Undocumented
# tests.integration.test_proofs_checker._body(problem: Problem) -> bytes | Undocumented
# tests.integration.test_proofs_checker._claim(problem: Problem, body: bytes, positive: bool) -> Job | A claim the producer would never emit, assembled by hand on the honest Goal.
# tests.integration.test_proofs_checker._swap(problem: Problem, old: str, new: str, positive: bool) -> Job | Undocumented
# tests.integration.test_proofs_checker._points(tag: cases.Tag, targets: tuple[int, ...], count: int=3) -> cases.Diagram | Undocumented
# tests.integration.test_proofs_checker._negative_controls() -> dict[str, Job] | Undocumented
# tests.integration.test_proofs_checker.test_wrong_proofs_are_rejected(tmp_path: Path) -> None | Undocumented
# END FUNCTION INDEX
"""Checker-backed controls of the generated proofs (development evidence, not a verdict).

Requires the approved checker binary (WSL on Windows). Without it every test is skipped, and a
skip is not a pass.
"""

from hashlib import sha256
from pathlib import Path

import pytest

from hit_verifier.types import Job, Problem
from scripts.build_release_library import build_release_library
from scripts.check_generated_proofs import (
    accepted,
    build_case,
    checker_unavailable,
    conclusion_of,
    development_profile,
    run_checker,
)
from tests.unit import proof_cases as cases

_REASON = checker_unavailable()
pytestmark = pytest.mark.skipif(_REASON is not None, reason=_REASON or "")
LIBRARY = build_release_library()


def _run(jobs: dict[str, Job], workdir: Path):
    return run_checker(jobs, workdir, development_profile(LIBRARY))


def _accept_all(named: list[tuple[str, cases.Case]], workdir: Path) -> None:
    jobs: dict[str, Job] = {}
    conclusions: dict[str, str] = {}
    for name, (problem, expected) in named:
        _, proposal, built = build_case(problem, LIBRARY)
        assert (None if proposal is None else proposal.polarity) == expected, name
        jobs[f"{name}_Anchor"] = built[0]
        conclusions[f"{name}_Anchor"] = "Goal → Goal"
        if proposal is not None:
            jobs[f"{name}_Claim"] = built[1]
            conclusions[f"{name}_Claim"] = conclusion_of(proposal)
    results = _run(jobs, workdir)
    failed = {
        name: (run.code, run.stderr[:400])
        for name, run in results.items()
        if not accepted(run, conclusions[name])
    }
    assert not failed


def test_reference_fixtures_are_accepted(tmp_path: Path) -> None:
    expected = {"negative": (3, 4, 5, 6, 8, 9), "positive": (1, 2, 7, 10, 11, 20, 21)}
    named = [
        (f"R{i:02}", (cases.fixture(f"R{i:02}"), polarity))
        for polarity, numbers in expected.items()
        for i in numbers
    ]
    named += [(f"R{i}", (cases.fixture(f"R{i}"), None)) for i in (12, 13, 14)]
    _accept_all(named, tmp_path)


@pytest.mark.parametrize("seed", [1729, 2718, 31415])
def test_seeded_sweep_is_accepted(tmp_path: Path, seed: int) -> None:
    _accept_all(list(cases.generated(seed, 80, 30, 12)), tmp_path)


def test_frozen_kernel_sample_is_accepted(tmp_path: Path) -> None:
    """The 75 self pairs and the first pair of each two component counts: 87 distinct jobs."""
    sample: dict[str, cases.Case] = {}
    seen: set[tuple[int, int]] = set()
    unmarked = (pair for pair in cases.frozen_matrix() if not pair[0].marks)
    for index, (a, b) in enumerate(unmarked):
        counts = len(set(cases.classes(a))), len(set(cases.classes(b)))
        if a == b or counts not in seen:
            sample[f"pair{index}"] = cases.problem(a, b), cases.finite_truth(a, b)
        seen.add(counts)
    assert (len(sample), len(seen)) == (87, 16)
    _accept_all(list(sample.items()), tmp_path)


def test_shape_limits_are_accepted(tmp_path: Path) -> None:
    _accept_all(list(cases.size_limits()), tmp_path)


def _body(problem: Problem) -> bytes:
    _, proposal, _ = build_case(problem, LIBRARY)
    assert proposal is not None
    return proposal.body


def _claim(problem: Problem, body: bytes, positive: bool) -> Job:
    """A claim the producer would never emit, assembled by hand on the honest Goal."""
    _, _, built = build_case(problem, LIBRARY)
    signature = b"Claim : Goal\nClaim = " if positive else "Claim : Goal → Empty\nClaim = ".encode()
    source = built[0].source + signature + body + b"\n"
    return Job("Claim", source, sha256(source).hexdigest())


def _swap(problem: Problem, old: str, new: str, positive: bool) -> Job:
    body = _body(problem)
    assert old.encode() in body
    return _claim(problem, body.replace(old.encode(), new.encode()), positive)


def _points(tag: cases.Tag, targets: tuple[int, ...], count: int = 3) -> cases.Diagram:
    marks = [cases.Mark(f"x{i}", 0, j) for i, j in enumerate(targets)]
    return cases.make(tag, count, marks=marks)


def _negative_controls() -> dict[str, Job]:
    controls: dict[str, Job] = {}
    renames: tuple[tuple[str, cases.Tag], ...] = (("rename", "raw"), ("finite", "set"))
    for name, tag in renames:
        kept = cases.problem(_points(tag, (0, 1, 2)), _points(tag, (0, 1, 2)))
        swapped = cases.problem(_points(tag, (0, 1, 2)), _points(tag, (1, 0, 2)))
        controls[f"{name}_swapped_mark"] = _claim(swapped, _body(kept), True)
    controls["rename_wrong_map"] = _swap(
        cases.fixture("R02"), "(⟨i⟩ CE0 i) (⟨i⟩ CE1 i)", "(⟨i⟩ CE1 i) (⟨i⟩ CE0 i)", True
    )
    # Two public points identified on one side only, in both directions, and the same
    # bodies attached to pairs that identify them on neither side.
    apart = cases.make("set", 3, [(1, 2)], marks=_points("set", (0, 1)).marks)
    joined = cases.make("set", 3, [(0, 1)], marks=_points("set", (0, 1)).marks)
    for name, a, b in (("merged_candidate", apart, joined), ("merged_reference", joined, apart)):
        conflict = cases.problem(a, b)
        controls[f"conflict_{name}_wrong_polarity"] = _claim(conflict, _body(conflict), True)
        harmless = cases.problem(apart, apart)
        controls[f"conflict_{name}_no_conflict"] = _claim(harmless, _body(conflict), False)
    for name in ("R06", "R08"):
        problem = cases.fixture(name)
        controls[f"{name}_wrong_polarity"] = _claim(problem, _body(problem), True)
    for name in ("R07", "R10", "R11", "R20"):
        problem = cases.fixture(name)
        controls[f"{name}_wrong_polarity"] = _claim(problem, _body(problem), False)
    identity = "(permutationIdentity (Fin nat2))"
    controls["circle_set_trivial_monodromy"] = _swap(cases.fixture("R05"), "swap2", identity, False)
    for index, (problem, _) in enumerate(cases.circle_spheres()):
        controls[f"circle_sphere{index}_trivial"] = _swap(problem, "swap2", identity, False)
    for index, (problem, _) in enumerate(cases.torus_pairs()):
        controls[f"torus{index}_commuting_swaps"] = _swap(problem, "swap3b", "swap3a", False)
    return controls


def test_wrong_proofs_are_rejected(tmp_path: Path) -> None:
    controls = _negative_controls()
    results = _run(controls, tmp_path)
    # Exit 1 is the checker's rejection; a timeout or a resource stop would not count.
    assert {name: run.code for name, run in results.items() if run.code != 1} == {}
    assert all(b"passed" not in run.stdout for run in results.values())
