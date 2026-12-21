# BEGIN FUNCTION INDEX
# tests.unit.test_proofs_templates.render_and_assemble(case: cases.Case) -> bytes | None | The body must match the expected polarity, repeat exactly and pass the claim filter.
# tests.unit.test_proofs_templates.test_release_library_is_the_five_units_in_order() -> None | Undocumented
# tests.unit.test_proofs_templates.test_reference_fixtures(name: str, expected: str | None) -> None | Undocumented
# tests.unit.test_proofs_templates.test_seeded_sweep_agrees_with_brute_force() -> None | Undocumented
# tests.unit.test_proofs_templates.test_frozen_matrix_subset_renders() -> None | Undocumented
# tests.unit.test_proofs_templates.test_shape_limits_render_within_the_source_cap() -> None | Undocumented
# tests.unit.test_proofs_templates.test_cardinality_certificate_precedes_the_mark_certificate() -> None | Undocumented
# END FUNCTION INDEX
"""Selection, rendering and determinism of the proof templates; no checker is involved.

Passing these tests does not show that any expression type-checks; the checker-backed tests in
tests/integration/test_proofs_checker.py do that.
"""

from hashlib import sha256
from itertools import islice

import pytest

from hit_verifier.obligations import assemble_job, build_goal, validate_goal_binding
from hit_verifier.proofs import propose_certificate
from scripts.build_release_library import UNITS, build_release_library
from scripts.check_generated_proofs import build_case, development_profile
from tests.unit import proof_cases as cases

LIBRARY = build_release_library()
REFERENCE_POLARITY = {
    "R01": "positive",
    "R02": "positive",
    "R03": "negative",
    "R04": "negative",
    "R05": "negative",
    "R06": "negative",
    "R07": "positive",
    "R08": "negative",
    "R09": "negative",
    "R10": "positive",
    "R11": "positive",
    "R12": None,
    "R13": None,
    "R14": None,
    "R20": "positive",
    "R21": "positive",
}


def render_and_assemble(case: cases.Case) -> bytes | None:
    """The body must match the expected polarity, repeat exactly and pass the claim filter."""
    problem, expected = case
    proposal = propose_certificate(problem)
    assert (None if proposal is None else proposal.polarity) == expected
    if proposal is None:
        return None
    assert propose_certificate(problem) == proposal
    _, _, jobs = build_case(problem, LIBRARY)
    assert jobs[1].source.endswith(proposal.body + b"\n")
    return proposal.body


def test_release_library_is_the_five_units_in_order() -> None:
    assert build_release_library() == LIBRARY
    assert LIBRARY.endswith(b"\n") and b"\r" not in LIBRARY and len(LIBRARY) < 8 * 1024 * 1024
    offsets = []
    for unit in UNITS:
        source = (cases.FIXTURES.parents[2] / f"formal/{unit}.core.antt").read_bytes()
        offsets.append(LIBRARY.index(source))
    assert offsets == sorted(offsets) and offsets[0] == 0
    problem = cases.fixture("R02")
    profile = development_profile(LIBRARY)
    goal = build_goal(problem, LIBRARY, profile)
    validate_goal_binding(problem, goal, LIBRARY, profile)
    assert assemble_job(goal, None).sha256 == sha256(goal.anchor_source).hexdigest()


@pytest.mark.parametrize(("name", "expected"), sorted(REFERENCE_POLARITY.items()))
def test_reference_fixtures(name: str, expected: str | None) -> None:
    render_and_assemble((cases.fixture(name), expected))


def test_seeded_sweep_agrees_with_brute_force() -> None:
    polarities = [render_and_assemble(case) for _, case in cases.generated(7, 150, 40, 18)]
    assert all(body is not None for body in polarities)


def test_frozen_matrix_subset_renders() -> None:
    checked = 0
    for a, b in islice(cases.frozen_matrix(), 0, None, 991):
        render_and_assemble((cases.problem(a, b), cases.finite_truth(a, b)))
        checked += 1
    assert checked == 1002


def test_shape_limits_render_within_the_source_cap() -> None:
    for name, case in cases.size_limits():
        body = render_and_assemble(case)
        assert body is not None and len(body) < 1024 * 1024, name


def test_cardinality_certificate_precedes_the_mark_certificate() -> None:
    marks = [cases.Mark(n, 0, i) for i, n in enumerate("xyz")]
    collapsed = [cases.Mark(n, 0, 0) for n in "xyz"]
    fewer = cases.problem(
        cases.make("set", 2, marks=marks[:2]), cases.make("set", 1, marks=collapsed[:2])
    )
    equal = cases.problem(cases.make("set", 3, marks=marks), cases.make("set", 3, marks=collapsed))
    first, second = propose_certificate(fewer), propose_certificate(equal)
    assert first is not None and b"classInjectionNotLarger" in first.body
    assert second is not None and b"classInjectionNotLarger" not in second.body
    assert b"(w.h @ u).m0" in second.body and b"(w.h @ u).m1" in second.body
    assert b"(w.h @ u).m2" not in second.body
