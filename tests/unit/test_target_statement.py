# BEGIN FUNCTION INDEX
# tests.unit.test_target_statement._problem(reference: Diagram, candidate: Diagram) -> Problem | Undocumented
# tests.unit.test_target_statement._payload(reference: Diagram, candidate: Diagram) -> str | Undocumented
# tests.unit.test_target_statement.test_f1_f10_d1_d9_hand_written_statements() -> None | Undocumented
# tests.unit.test_target_statement.test_d2_d3_d10_a_changed_private_cell_is_refused(diagram: Diagram, old: str, new: str) -> None | Undocumented
# tests.unit.test_target_statement.test_f5_f6_the_reference_alone_decides_the_question() -> None | Undocumented
# tests.unit.test_target_statement.test_f5_f6_the_reference_alone_decides_the_question.<locals>.schema(candidate: Diagram) -> str | Undocumented
# tests.unit.test_target_statement.test_f9_a_replaced_reference_is_refused() -> None | Undocumented
# tests.unit.test_target_statement.test_f4_f11_well_typed_weakenings_are_refused(old: bytes, new: bytes) -> None | Undocumented
# tests.unit.test_target_statement.test_f4_g6_g7_g11_g14_only_the_exact_negative_claim_refutes() -> None | Undocumented
# tests.unit.test_target_statement.test_e7_an_overrun_is_not_a_receipt() -> None | Undocumented
# tests.unit.test_target_statement.test_t1_t6_values_are_frozen_and_names_do_not_reach_the_target() -> None | Undocumented
# tests.unit.test_target_statement.test_t6_renamed_private_cells_change_the_input_and_not_the_target() -> None | Undocumented
# END FUNCTION INDEX
"""The generated target states the question asked: hand-written statements and single faults."""

from dataclasses import replace
from hashlib import sha256

import pytest

from hit_verifier.backend import read_manifest
from hit_verifier.candidate import parse_candidate
from hit_verifier.compiler import audit_carrier, compile_carrier
from hit_verifier.normalization import normalize_presentation
from hit_verifier.obligations import assemble_job, build_goal, validate_goal_binding
from hit_verifier.proofs import propose_certificate
from hit_verifier.semantics import certify
from hit_verifier.types import Diagram, Failure, Mark, Problem, Side, Specification
from tests.unit.proof_cases import FIXTURES, fixture
from tests.unit.test_semantics import (
    _LIBRARY,  # pyright: ignore[reportPrivateUsage]
    _PROFILE,  # pyright: ignore[reportPrivateUsage]
    _receipt,  # pyright: ignore[reportPrivateUsage]
    _with_source,  # pyright: ignore[reportPrivateUsage]
)

E = [Side("edge", index) for index in range(5)]
# Corners 0 1 below 2 3; edges bottom, top, left, right and a second bottom.
RECTANGLE = Diagram("raw", 4, ((0, 1), (2, 3), (0, 2), (1, 3)), ((E[2], E[3], E[0], E[1]),), ())
TWO_LOOPS = Diagram("raw", 1, ((0, 0), (0, 0)), ((E[0], E[0], E[1], E[1]),) * 2, ())
RECTANGLE_TEXT = """\
data RRaw : Type 0 where
  RP0 : RRaw
  RP1 : RRaw
  RP2 : RRaw
  RP3 : RRaw
  RE0 : (i : 𝕀) → RRaw [i = 0 ↦ RP0 | i = 1 ↦ RP1]
  RE1 : (i : 𝕀) → RRaw [i = 0 ↦ RP2 | i = 1 ↦ RP3]
  RE2 : (i : 𝕀) → RRaw [i = 0 ↦ RP0 | i = 1 ↦ RP2]
  RE3 : (i : 𝕀) → RRaw [i = 0 ↦ RP1 | i = 1 ↦ RP3]
  RS0 : (i : 𝕀) (j : 𝕀) → RRaw [i = 0 ↦ RE2 j | i = 1 ↦ RE3 j | j = 0 ↦ RE0 i | j = 1 ↦ RE1 i]
RObj : Type 0
RObj = RRaw
"""
TWO_MARKED_POINTS_TEXT = """\
data RRaw : Type 0 where
  RP0 : RRaw
  RP1 : RRaw
RObj : Type 0
RObj = Tr RRaw
RM0 : RObj
RM0 = setInc RP0
RM1 : RObj
RM1 = setInc RP1
data CRaw : Type 0 where
  CP0 : CRaw
  CP1 : CRaw
CObj : Type 0
CObj = Trunc CRaw
CM0 : CObj
CM0 = propInc CP1
CM1 : CObj
CM1 = propInc CP1
record Marking (X : Type 0) : Type 0 where
  m0 : X
  m1 : X
markPost : (A B : Type 0) → (A → B) → Marking A → Marking B
markPost = λ A B f a. record {m0 = f a.m0; m1 = f a.m1}
RMarks : Marking RObj
RMarks = record {m0 = RM0; m1 = RM1}
CMarks : Marking CObj
CMarks = record {m0 = CM0; m1 = CM1}
record Witness (A : Type 0) (B : Type 0) (a : Marking A) (b : Marking B) : Type 0 where
  f : A → B
  q : IsEquiv A B f
  h : Path (Marking B) (markPost A B f a) b
Goal : Type 0
Goal = Witness RObj CObj RMarks CMarks
Anchor : Goal → Goal
Anchor = λ x. x
"""


def _problem(reference: Diagram, candidate: Diagram) -> Problem:
    return Problem(Specification(reference, "0" * 64), candidate)


def _payload(reference: Diagram, candidate: Diagram) -> str:
    goal = build_goal(_problem(reference, candidate), _LIBRARY, _PROFILE)
    return goal.anchor_source[len(_LIBRARY) :].decode()


def test_f1_f10_d1_d9_hand_written_statements() -> None:
    marks = (Mark("x", 0, 0), Mark("y", 0, 1))
    reference = Diagram("set", 2, (), (), marks)
    candidate = Diagram("prop", 2, (), (), (Mark("x", 0, 1), Mark("y", 0, 1)))
    assert _payload(reference, candidate) == TWO_MARKED_POINTS_TEXT
    assert compile_carrier(RECTANGLE, "R").decode() == RECTANGLE_TEXT


@pytest.mark.parametrize(
    ("diagram", "old", "new"),
    [
        (RECTANGLE, "i = 1 ↦ RE3 j", "i = 1 ↦ RE3 i"),
        (RECTANGLE, "i = 0 ↦ RE2 j | i = 1 ↦ RE3 j", "i = 0 ↦ RE3 j | i = 1 ↦ RE2 j"),
        (
            TWO_LOOPS,
            "  RS1 : (i : 𝕀) (j : 𝕀) → RRaw [i = 0 ↦ RE0 j | i = 1 ↦ RE0 j",
            "  RS1 : (i : 𝕀) (j : 𝕀) → RRaw [i = 0 ↦ RE0 j | i = 1 ↦ RE0 i",
        ),
        (RECTANGLE, "  RP3 : RRaw\n", ""),
        (RECTANGLE, "  RP3 : RRaw\n", "  RP3 : (i : 𝕀) → RRaw [i = 0 ↦ RP0 | i = 1 ↦ RP0]\n"),
        (TWO_LOOPS, "  RE1 : (i : 𝕀) → RRaw [i = 0 ↦ RP0 | i = 1 ↦ RP0]\n", ""),
        (
            TWO_LOOPS,
            "  RS1 : (i : 𝕀) (j : 𝕀) → RRaw "
            "[i = 0 ↦ RE0 j | i = 1 ↦ RE0 j | j = 0 ↦ RE1 i | j = 1 ↦ RE1 i]\n",
            "",
        ),
    ],
)
def test_d2_d3_d10_a_changed_private_cell_is_refused(diagram: Diagram, old: str, new: str) -> None:
    source = compile_carrier(diagram, "R").decode()
    audit_carrier(diagram, "R", source.encode())
    assert source.count(old) == 1
    with pytest.raises(Failure, match="carrier_audit"):
        audit_carrier(diagram, "R", source.replace(old, new).encode())


def test_f5_f6_the_reference_alone_decides_the_question() -> None:
    reference = replace(RECTANGLE, tag="set", marks=(Mark("x", 0, 0),))
    changed = (
        replace(reference, tag="raw"),
        replace(reference, tag="prop"),
        replace(reference, edges=(*reference.edges, (0, 0))),
        replace(reference, edges=(*reference.edges[1:], reference.edges[0])[:4], squares=()),
    )
    statements = {_payload(item, reference) for item in (reference, *changed)}
    assert len(statements) == 5

    def schema(candidate: Diagram) -> str:
        payload = _payload(reference, candidate)
        return payload[: payload.index("data CRaw")] + payload[payload.index("record Marking") :]

    other = Diagram("raw", 2, ((0, 1),), (), (Mark("x", 0, 1),))
    assert schema(reference) == schema(other)
    assert _payload(reference, reference) != _payload(reference, other)


def test_f9_a_replaced_reference_is_refused() -> None:
    original = _problem(RECTANGLE, RECTANGLE)
    easier = _problem(replace(RECTANGLE, squares=()), RECTANGLE)
    goal = build_goal(easier, _LIBRARY, _PROFILE)
    validate_goal_binding(easier, goal, _LIBRARY, _PROFILE)
    for substituted in (goal, replace(goal, problem=original)):
        with pytest.raises(Failure, match="goal_binding_mismatch"):
            validate_goal_binding(original, substituted, _LIBRARY, _PROFILE)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (b"m1 = f a.m1}", b"m1 = f a.m0}"),  # well typed: both fields lie in B
        (b"Witness RObj CObj RMarks CMarks", b"Witness CObj RObj CMarks RMarks"),
        (b"(markPost A B f a) b", b"b b"),
        (b"  q : IsEquiv A B f\n", b"  q : B \xe2\x86\x92 A\n"),
    ],
)
def test_f4_f11_well_typed_weakenings_are_refused(old: bytes, new: bytes) -> None:
    problem = fixture("R09")
    goal = _with_source(build_goal(problem, _LIBRARY, _PROFILE), old, new)
    with pytest.raises(Failure, match="goal_binding_mismatch"):
        validate_goal_binding(problem, goal, _LIBRARY, _PROFILE)


def test_f4_g6_g7_g11_g14_only_the_exact_negative_claim_refutes() -> None:
    problem = fixture("R09")
    goal = build_goal(problem, _LIBRARY, _PROFILE)
    proposal = propose_certificate(problem)
    assert proposal is not None and proposal.polarity == "negative"
    job = assemble_job(goal, proposal)
    claim_line = "Claim : Goal → Empty\nClaim = ".encode()
    assert job.source == goal.anchor_source + claim_line + proposal.body + b"\n"
    anchor, claim = _receipt(goal, None, "R09-anchor"), _receipt(goal, proposal, "R09-claim")
    assert certify(problem, goal, _PROFILE, proposal, anchor, claim).polarity == "negative"

    printed = "\nClaim : Goal → Empty\n"
    goal_block = b"Goal : Type 0\nGoal = Witness RObj CObj RMarks CMarks\n\n"
    empty_block = b"data Empty : Type 0 where\n\n"
    faults = [
        (printed, "\nClaim : (RObj → CObj) → Empty\n"),  # one map fails, not every equivalence
        (printed, "\nClaim : Empty → Goal\n"),
        (printed, "\nClaim : Goal → Goal\n"),
    ]
    altered = [claim.stdout.replace(old.encode(), new.encode()) for old, new in faults]
    altered += [
        claim.stdout.replace(goal_block, goal_block * 2),
        claim.stdout.replace(goal_block, b"Goal : Type 0\nGoal = Unit\n\n"),
        claim.stdout.replace(empty_block, b"data Empty : Type 0 where\n  bad : Empty\n\n"),
        claim.stdout.replace(empty_block, empty_block + b"Extra : Type 0\nExtra = Empty\n\n"),
        anchor.stdout,
    ]
    for stdout in altered:
        assert stdout != claim.stdout
        with pytest.raises(Failure) as refused:
            certify(problem, goal, _PROFILE, proposal, anchor, replace(claim, stdout=stdout))
        assert refused.value.args[0] == "INTERNAL_ERROR"
    with pytest.raises(Failure):  # one successful file cannot serve as both runs
        certify(problem, goal, _PROFILE, proposal, claim, claim)

    for recipe, polarity in (("rename", "negative"), ("circle-set", "positive")):
        relabelled = replace(proposal, recipe=recipe, polarity=polarity)
        with pytest.raises(Failure) as refused:
            certify(problem, goal, _PROFILE, relabelled, anchor, claim)
        assert refused.value.args == ("INTERNAL_ERROR", "audit", "recipe_polarity")
    with pytest.raises(Failure):  # the same receipts read as a proof of the opposite
        certify(problem, goal, _PROFILE, replace(proposal, polarity="positive"), anchor, claim)


def test_e7_an_overrun_is_not_a_receipt() -> None:
    goal = build_goal(fixture("R09"), _LIBRARY, _PROFILE)
    receipt = _receipt(goal, None, "R09-anchor")
    read_manifest(receipt)
    with pytest.raises(Failure) as refused:
        read_manifest(replace(receipt, stop="output"))
    assert refused.value.args[0] == "INTERNAL_ERROR"


def test_t1_t6_values_are_frozen_and_names_do_not_reach_the_target() -> None:
    diagram = replace(RECTANGLE, marks=(Mark("x", 0, 0),))
    with pytest.raises(AttributeError):
        diagram.points = 5  # type: ignore[misc]
    assert not hasattr(diagram.marks, "append")
    first, second = _problem(diagram, diagram), _problem(diagram, diagram)
    renamed = replace(second, spec=Specification(diagram, "1" * 64))
    goals = [build_goal(problem, _LIBRARY, _PROFILE) for problem in (first, renamed)]
    assert goals[0].digest == goals[1].digest and goals[0] != goals[1]
    assert sha256(goals[0].anchor_source).hexdigest() == goals[0].digest


def test_t6_renamed_private_cells_change_the_input_and_not_the_target() -> None:
    text = (FIXTURES / "R02.candidate.hit").read_bytes()
    assert text.strip() == (
        b"hit v1 raw { square f:t,t,s,s; edge s:z->z; point z; edge t:z->z; "
        b"export x=z; export u=s; export v=t; export face=f; }"
    )
    renamed = (
        b"hit v1 raw { square cell:p2,p2,p1,p1; edge p1:base->base; point base; "
        b"edge p2:base->base; export x=base; export u=p1; export v=p2; export face=cell; }"
    )
    reference = fixture("R02").spec.reference
    digests = {
        _payload(reference, normalize_presentation(parse_candidate(item)))
        for item in (text, renamed)
    }
    assert len(digests) == 1 and sha256(text).digest() != sha256(renamed).digest()
