# BEGIN FUNCTION INDEX
# tests.unit.test_obligations._library_and_profile() -> tuple[bytes, Profile] | Undocumented
# tests.unit.test_obligations._reference_pair(case: str) -> Problem | Undocumented
# tests.unit.test_obligations.test_raw_target_contains_the_complete_witness(case: str) -> None | Undocumented
# tests.unit.test_obligations.test_binding_rejects_joint_and_redigested_substitutions() -> None | Undocumented
# tests.unit.test_obligations.test_binding_rejects_weakened_targets_even_with_fresh_digest() -> None | Undocumented
# tests.unit.test_obligations.test_binding_rejects_renamed_public_slots() -> None | Undocumented
# tests.unit.test_obligations.test_empty_must_have_no_constructors_even_with_matching_digest() -> None | Undocumented
# tests.unit.test_obligations.test_claim_expression_boundary(body: bytes) -> None | Undocumented
# END FUNCTION INDEX
"""Independent controls for the development-stage raw target and its binding audit."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from hit_verifier.candidate import parse_candidate
from hit_verifier.normalization import normalize_presentation
from hit_verifier.obligations import assemble_job, build_goal, validate_goal_binding
from hit_verifier.specification import bind_public_interface, load_specification
from hit_verifier.types import (
    Diagram,
    Failure,
    Limits,
    Mark,
    Problem,
    Profile,
    Proposal,
    Specification,
)


def _library_and_profile() -> tuple[bytes, Profile]:
    library = (Path(__file__).parents[1] / "reference/probes/foundation.core.antt").read_bytes()
    return library, Profile(
        "3237c1496bb7566637d2bacf51c67d8c984d4e56",
        "0" * 64,
        sha256(library).hexdigest(),
        "development-test",
        "0" * 64,
        Limits(60000, 4294967296, 10000000, 4194304),
    )


def _reference_pair(case: str) -> Problem:
    root = Path(__file__).parents[1] / "reference/fixtures"
    spec = load_specification((root / f"{case}.spec.json").read_bytes())
    diagram = normalize_presentation(parse_candidate((root / f"{case}.candidate.hit").read_bytes()))
    return bind_public_interface(spec, diagram)


@pytest.mark.parametrize("case", ["R01", "R02", "R12", "R13", "R14"])
def test_raw_target_contains_the_complete_witness(case: str) -> None:
    library, profile = _library_and_profile()
    problem = _reference_pair(case)
    goal = build_goal(problem, library, profile)
    validate_goal_binding(problem, goal, library, profile)
    assert assemble_job(goal, None).source == goal.anchor_source
    assert b"  q : IsEquiv A B f\n" in goal.anchor_source
    assert b"Goal = Witness RObj CObj RMarks CMarks\n" in goal.anchor_source
    if case == "R02":
        assert "⟨i j⟩ f (a.m3 @ i j)".encode() in goal.anchor_source
        assert b"  h : Path (Marking B) (markPost A B f a) b" in goal.anchor_source
    if case == "R12":
        assert b"RMarks = unit\nCMarks : Unit\nCMarks = unit\n" in goal.anchor_source


def test_binding_rejects_joint_and_redigested_substitutions() -> None:
    library, profile = _library_and_profile()
    marks = (Mark("x", 0, 0), Mark("y", 0, 1))
    reference = Diagram("raw", 2, (), (), marks)
    spec = Specification(reference, "0" * 64)
    separate = bind_public_interface(spec, reference)
    collapsed = bind_public_interface(spec, replace(reference, marks=(marks[0], Mark("y", 0, 0))))
    wanted = build_goal(separate, library, profile)
    substituted = build_goal(collapsed, library, profile)
    validate_goal_binding(separate, wanted, library, profile)
    validate_goal_binding(collapsed, substituted, library, profile)
    for invalid in (substituted, replace(substituted, problem=separate)):
        with pytest.raises(Failure, match="goal_binding_mismatch"):
            validate_goal_binding(separate, invalid, library, profile)


def test_binding_rejects_weakened_targets_even_with_fresh_digest() -> None:
    library, profile = _library_and_profile()
    problem = _reference_pair("R02")
    goal = build_goal(problem, library, profile)
    mutations = (
        (b"  q : IsEquiv A B f\n", b"  q : Unit\n"),
        (b"m0 = f a.m0", b"m0 = a.m0"),
        (b"m3 = CM3", b"m3 = RM3"),
        (b"Witness RObj CObj", b"Witness RObj RObj"),
        (b"Anchor =", b"Other ="),
        (b"  RP0 : RRaw\n", b"  RP0 : RRaw\n  RP9 : RRaw\n"),
        (b"  h : Path (Marking B) (markPost A B f a) b\n", b"  h : Unit\n"),
        (b"\nAnchor = \xce\xbb x. x\n", b"\nAnchor = \xce\xbb x. x\nExtra : Type 0\n"),
    )
    for old, new in mutations:
        assert old in goal.anchor_source
        source = goal.anchor_source.replace(old, new, 1)
        mutant = replace(goal, anchor_source=source, digest=sha256(source).hexdigest())
        with pytest.raises(Failure, match="goal_binding_mismatch"):
            validate_goal_binding(problem, mutant, library, profile)


def test_binding_rejects_renamed_public_slots() -> None:
    library, profile = _library_and_profile()
    problem = _reference_pair("R02")
    marks = problem.candidate.marks
    renamed = replace(
        problem,
        candidate=replace(problem.candidate, marks=(replace(marks[0], name="other"), *marks[1:])),
    )
    goal = replace(build_goal(problem, library, profile), problem=renamed)
    with pytest.raises(Failure, match="goal_binding_mismatch"):
        validate_goal_binding(renamed, goal, library, profile)
    with pytest.raises(Failure, match="goal_binding_mismatch"):
        validate_goal_binding(problem, goal, library, profile)


def test_empty_must_have_no_constructors_even_with_matching_digest() -> None:
    library, profile = _library_and_profile()
    poisoned = library.replace(
        b"data Empty : Type 0 where\n", b"data Empty : Type 0 where\n\n  witness : Empty\n"
    )
    changed = replace(profile, library_sha256=sha256(poisoned).hexdigest())
    with pytest.raises(Failure, match="unqualified_library"):
        build_goal(_reference_pair("R01"), poisoned, changed)


@pytest.mark.parametrize(
    "body",
    [
        b")",
        b"unboundName",
        b"unit ; bogus",
        b"unit\naxiom injected : Empty",
        b"unit\n  unit",
        b"unit where",
        b"(axiom unit)",
        b"?",
        b"Claim",
    ],
)
def test_claim_expression_boundary(body: bytes) -> None:
    library, profile = _library_and_profile()
    goal = build_goal(_reference_pair("R01"), library, profile)
    with pytest.raises(Failure, match="invalid_proof_expression"):
        assemble_job(goal, Proposal("rename", "positive", body))
