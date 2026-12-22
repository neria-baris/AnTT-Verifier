# BEGIN FUNCTION INDEX
# tests.unit.test_semantics.test_anchor_receipt_and_provenance_fail_closed() -> None | Undocumented
# tests.unit.test_semantics.test_measured_raw_receipt_and_corruptions() -> None | Undocumented
# tests.unit.test_semantics.test_synthetic_claim_receipts(polarity: str) -> None | Exercise the audit logic; synthetic receipts do not prove kernel acceptance.
# tests.unit.test_semantics.test_measured_paired_receipts(case: str) -> None | Undocumented
# tests.unit.test_semantics.test_measured_reflection_anchor(case: str, items: int) -> None | Undocumented
# tests.unit.test_semantics.test_release_library_reflection_anchor(case: str, old: bytes, new: bytes) -> None | Checker output over the proved library is read exactly; one changed type is refused.
# tests.unit.test_semantics._receipt(goal: Goal, proposal: Proposal | None, name: str) -> Execution | Undocumented
# tests.unit.test_semantics._with_source(goal: Goal, old: bytes, new: bytes) -> Goal | Undocumented
# tests.unit.test_semantics.test_g12_weaker_goal_accepted_by_the_checker_is_refused_on_the_original() -> None | Both jobs state a trivially true Goal; the receipts are genuine checker acceptances.
# tests.unit.test_semantics.test_g12_structural_omissions_are_refused_on_the_original(old: bytes, new: bytes) -> None | Undocumented
# tests.unit.test_semantics.test_f12_g13_same_carriers_with_other_exports_never_mix(asked: str, other: str) -> None | Undocumented
# END FUNCTION INDEX
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from hit_verifier.candidate import parse_candidate
from hit_verifier.normalization import normalize_presentation
from hit_verifier.obligations import assemble_job, build_goal, validate_goal_binding
from hit_verifier.proofs import propose_certificate
from hit_verifier.semantics import audit_anchor, certify
from hit_verifier.specification import bind_public_interface, load_specification
from hit_verifier.types import (
    Diagram,
    Execution,
    Failure,
    Goal,
    Job,
    Limits,
    Problem,
    Profile,
    Proposal,
    Specification,
)
from scripts.build_release_library import build_release_library
from tests.unit.proof_cases import fixture


def test_anchor_receipt_and_provenance_fail_closed() -> None:
    diagram = Diagram("raw", 1, (), (), ())
    goal = Goal(
        Problem(Specification(diagram, "spec"), diagram), b"source", sha256(b"source").hexdigest()
    )
    profile = Profile("v", "a", "b", "c", "d", Limits(1, 1, 1, 1))
    stdout = (Path(__file__).parents[1] / "fixtures/backend/anchor.stdout").read_bytes()
    execution = Execution(
        Job("Anchor", goal.anchor_source, goal.digest), profile, "exit", 0, stdout, b"", 0
    )
    cases = (
        (execution, "structural_reader_rejected"),
        (replace(execution, profile=replace(profile, revision="other")), "anchor_provenance"),
        (replace(execution, job=replace(execution.job, source=b"other")), "anchor_provenance"),
        (replace(execution, stdout=stdout[:-1]), "unrecognized_transcript"),
        (
            replace(execution, stdout=stdout.replace("Goal → Goal".encode(), b"Goal")),
            "anchor_conclusion",
        ),
    )
    for receipt, reason in cases:
        with pytest.raises(Failure) as failure:
            audit_anchor(goal.problem, goal, profile, receipt)
        assert failure.value.args == ("INTERNAL_ERROR", "anchor", reason)


def test_measured_raw_receipt_and_corruptions() -> None:
    root = Path(__file__).parents[1] / "reference"
    library = (root / "probes/foundation.core.antt").read_bytes()
    spec = load_specification((root / "fixtures/R02.spec.json").read_bytes())
    candidate = normalize_presentation(
        parse_candidate((root / "fixtures/R02.candidate.hit").read_bytes())
    )
    problem = bind_public_interface(spec, candidate)
    profile = Profile("v", "a", sha256(library).hexdigest(), "c", "d", Limits(1, 1, 1, 4194304))
    goal = build_goal(problem, library, profile)
    validate_goal_binding(problem, goal, library, profile)
    stdout = (root / "probes/R02-generated-anchor.stdout.txt").read_bytes()
    execution = Execution(
        Job("Anchor", goal.anchor_source, goal.digest), profile, "exit", 0, stdout, b"", 0
    )
    assert audit_anchor(goal.problem, goal, profile, execution).items == 28
    variants = (
        stdout.replace(b"checked: 28", b"checked: 29"),
        stdout.replace(b"  CP0 : CRaw", b"  CP1 : CRaw"),
        stdout.replace(
            b"Goal = Witness RObj CObj RMarks CMarks", b"Goal = Witness CObj CObj RMarks CMarks"
        ),
        stdout.replace(b"CObj : Type 0\nCObj = CRaw\n\n", b""),
        stdout.replace(b"CObj : Type 0\nCObj = CRaw\n\n", b"CObj : Type 0\nCObj = CRaw\n\n" * 2),
    )
    for altered in variants:
        with pytest.raises(Failure):
            audit_anchor(goal.problem, goal, profile, replace(execution, stdout=altered))

    altered_source = goal.anchor_source.replace(
        b"Goal = Witness RObj CObj RMarks CMarks", b"Goal = Witness CObj CObj RMarks CMarks"
    )
    altered_goal = replace(
        goal, anchor_source=altered_source, digest=sha256(altered_source).hexdigest()
    )
    with pytest.raises(Failure, match="goal_binding_mismatch"):
        validate_goal_binding(problem, altered_goal, library, profile)


@pytest.mark.parametrize("polarity", ["positive", "negative"])
def test_synthetic_claim_receipts(polarity: str) -> None:
    """Exercise the audit logic; synthetic receipts do not prove kernel acceptance."""
    root = Path(__file__).parents[1] / "reference"
    library = (root / "probes/foundation.core.antt").read_bytes()
    spec = load_specification((root / "fixtures/R02.spec.json").read_bytes())
    candidate = normalize_presentation(
        parse_candidate((root / "fixtures/R02.candidate.hit").read_bytes())
    )
    problem = bind_public_interface(spec, candidate)
    profile = Profile("v", "a", sha256(library).hexdigest(), "c", "d", Limits(1, 1, 1, 4194304))
    goal = build_goal(problem, library, profile)
    validate_goal_binding(problem, goal, library, profile)
    stdout = (root / "probes/R02-generated-anchor.stdout.txt").read_bytes()
    anchor = Execution(assemble_job(goal, None), profile, "exit", 0, stdout, b"", 0)
    # Use a syntactically closed expression from the prefix; this synthetic transcript is
    # only an audit-layer control and supplies no evidence that the expression inhabits Goal.
    proposal = Proposal("finite", polarity, b"unit")
    claim_out = stdout.replace(b"checked: 28", b"checked: 29").replace(
        "Anchor : Goal → Goal".encode(),
        ("Claim : Goal" if polarity == "positive" else "Claim : Goal → Empty").encode(),
    )
    if polarity == "negative":
        claim_out = claim_out.replace(
            b"data CRaw :", b"data Empty : Type 0 where\n\ndata CRaw :", 1
        )
    claim = Execution(assemble_job(goal, proposal), profile, "exit", 0, claim_out, b"", 0)
    assert certify(goal.problem, goal, profile, proposal, anchor, claim).claim == claim
    empty_block = b"data Empty : Type 0 where\n\n"
    wrong_empty = (
        claim_out.replace(empty_block, b"")
        if polarity == "negative"
        else claim_out.replace(b"data CRaw :", empty_block + b"data CRaw :", 1)
    )
    for changed in (
        replace(claim, profile=replace(profile, revision="other")),
        replace(claim, job=replace(claim.job, source=claim.job.source + b" ")),
        replace(claim, stdout=claim_out.replace(b"checked: 29", b"checked: 28")),
        replace(claim, stdout=claim_out.replace(b"  CP0 : CRaw", b"  CP1 : CRaw")),
        replace(claim, stdout=wrong_empty),
        replace(claim, stdout=claim_out.replace(b"\nClaim : Goal", b"\nClaim : CObj")),
    ):
        with pytest.raises(Failure):
            certify(goal.problem, goal, profile, proposal, anchor, changed)


@pytest.mark.parametrize("case", ["R01", "R02"])
def test_measured_paired_receipts(case: str) -> None:
    root = Path(__file__).parents[1] / "reference"
    probes = root / "probes"
    measured_job = (probes / f"rename-{case}-goal.core.antt").read_bytes()
    library = measured_job.split(b"data RRaw : Type 0 where\n", 1)[0]
    spec = load_specification((root / f"fixtures/{case}.spec.json").read_bytes())
    candidate = normalize_presentation(
        parse_candidate((root / f"fixtures/{case}.candidate.hit").read_bytes())
    )
    problem = bind_public_interface(spec, candidate)
    profile = Profile("v", "a", sha256(library).hexdigest(), "c", "d", Limits(1, 1, 1, 4194304))
    goal = build_goal(problem, library, profile)
    validate_goal_binding(problem, goal, library, profile)
    assert measured_job.startswith(goal.anchor_source)
    proposal = Proposal("rename", "positive", (probes / f"rename-{case}-proposal.txt").read_bytes())
    assert assemble_job(goal, proposal).source == measured_job
    anchor = Execution(
        assemble_job(goal, None),
        profile,
        "exit",
        0,
        (probes / f"rename-{case}-Anchor.stdout.txt").read_bytes(),
        b"",
        0,
    )
    claim = Execution(
        assemble_job(goal, proposal),
        profile,
        "exit",
        0,
        (probes / f"rename-{case}-Claim.stdout.txt").read_bytes(),
        b"",
        0,
    )
    assert certify(goal.problem, goal, profile, proposal, anchor, claim).claim == claim


@pytest.mark.parametrize(("case", "items"), [("R09", 71), ("R20", 66), ("R21", 66)])
def test_measured_reflection_anchor(case: str, items: int) -> None:
    root = Path(__file__).parents[1] / "reference"
    probes = root / "probes"
    source = (probes / f"{case}-generated-anchor.core.antt").read_bytes()
    library = source.split(b"data RRaw : Type 0 where\n", 1)[0]
    spec = load_specification((root / f"fixtures/{case}.spec.json").read_bytes())
    candidate = normalize_presentation(
        parse_candidate((root / f"fixtures/{case}.candidate.hit").read_bytes())
    )
    problem = bind_public_interface(spec, candidate)
    profile = Profile("v", "a", sha256(library).hexdigest(), "c", "d", Limits(1, 1, 1, 4194304))
    goal = build_goal(problem, library, profile)
    validate_goal_binding(problem, goal, library, profile)
    assert goal.anchor_source == source
    stdout = (probes / f"{case}-generated-anchor.stdout.txt").read_bytes()
    execution = Execution(assemble_job(goal, None), profile, "exit", 0, stdout, b"", 0)
    assert audit_anchor(goal.problem, goal, profile, execution).items == items
    mutations = (
        (
            (b"  propInc : A", b"  propInc : Unit"),
            (b"(x : Trunc A)", b"(x : Unit)"),
            (b"CObj = Trunc CRaw", b"CObj = CRaw"),
        )
        if case == "R20"
        else (
            (b"  setInc : A", b"  setInc : Unit"),
            ("data S¹".encode(), "data S²".encode()),
            (b"CObj = Tr CRaw", b"CObj = CRaw"),
        )
    )
    for old, new in mutations:
        assert old in stdout
        bad = stdout.replace(old, new, 1)
        with pytest.raises(Failure):
            audit_anchor(goal.problem, goal, profile, replace(execution, stdout=bad))


@pytest.mark.parametrize(
    ("case", "old", "new"),
    [
        ("R09", b"  setHub : (AuxCircle", b"  setHub : (Unit"),
        ("R20", b"(x : PropTrunc A)", b"(x : A)"),
    ],
)
def test_release_library_reflection_anchor(case: str, old: bytes, new: bytes) -> None:
    """Checker output over the proved library is read exactly; one changed type is refused."""
    root = Path(__file__).parents[1]
    library = build_release_library()
    spec = load_specification((root / f"reference/fixtures/{case}.spec.json").read_bytes())
    candidate = normalize_presentation(
        parse_candidate((root / f"reference/fixtures/{case}.candidate.hit").read_bytes())
    )
    profile = Profile("v", "a", sha256(library).hexdigest(), "c", "d", Limits(1, 1, 1, 4194304))
    goal = build_goal(bind_public_interface(spec, candidate), library, profile)
    stdout = (root / f"fixtures/release/{case}-anchor.stdout").read_bytes()
    execution = Execution(assemble_job(goal, None), profile, "exit", 0, stdout, b"", 0)
    assert audit_anchor(goal.problem, goal, profile, execution).conclusion == "Goal → Goal"
    assert old in stdout
    with pytest.raises(Failure, match="structural_reader_rejected"):
        audit_anchor(
            goal.problem, goal, profile, replace(execution, stdout=stdout.replace(old, new, 1))
        )


_LIBRARY = build_release_library()
_PROFILE = Profile("v", "a", sha256(_LIBRARY).hexdigest(), "c", "d", Limits(1, 1, 1, 4194304))


def _receipt(goal: Goal, proposal: Proposal | None, name: str) -> Execution:
    path = Path(__file__).parents[1] / f"fixtures/release/{name}.stdout"
    return Execution(assemble_job(goal, proposal), _PROFILE, "exit", 0, path.read_bytes(), b"", 0)


def _with_source(goal: Goal, old: bytes, new: bytes) -> Goal:
    assert old in goal.anchor_source
    source = goal.anchor_source.replace(old, new, 1)
    return replace(goal, anchor_source=source, digest=sha256(source).hexdigest())


def test_g12_weaker_goal_accepted_by_the_checker_is_refused_on_the_original() -> None:
    """Both jobs state a trivially true Goal; the receipts are genuine checker acceptances."""
    problem = fixture("R09")
    goal = _with_source(
        build_goal(problem, _LIBRARY, _PROFILE),
        b"Goal = Witness RObj CObj RMarks CMarks",
        b"Goal = Witness RObj RObj RMarks RMarks",
    )
    body = (
        "record {f = λ x. x; q = inverseToEquiv RObj RObj (λ x. x) (record {inverse = λ x. x; "
        "leftInverse = λ x. ⟨_⟩ x; rightInverse = λ x. ⟨_⟩ x}); h = ⟨i⟩ RMarks}"
    )
    proposal = Proposal("finite", "positive", body.encode())
    anchor = _receipt(goal, None, "R09-weakened-anchor")
    claim = _receipt(goal, proposal, "R09-weakened-claim")
    with pytest.raises(Failure, match="goal_binding_mismatch"):
        audit_anchor(problem, goal, _PROFILE, anchor)
    with pytest.raises(Failure, match="goal_binding_mismatch"):
        certify(problem, goal, _PROFILE, proposal, anchor, claim)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (" | j = 1 ↦ m1 @ i]".encode(), b"]"),
        (b"  q : IsEquiv A B f\n", b"  q : Unit\n"),
    ],
)
def test_g12_structural_omissions_are_refused_on_the_original(old: bytes, new: bytes) -> None:
    problem = fixture("R02")
    goal = _with_source(build_goal(problem, _LIBRARY, _PROFILE), old, new)
    with pytest.raises(Failure, match="goal_binding_mismatch"):
        audit_anchor(problem, goal, _PROFILE, _receipt(goal, None, "R09-anchor"))


@pytest.mark.parametrize(("asked", "other"), [("R09", "R10"), ("R10", "R09")])
def test_f12_g13_same_carriers_with_other_exports_never_mix(asked: str, other: str) -> None:
    problem, swapped = fixture(asked), fixture(other)
    goal, other_goal = (build_goal(p, _LIBRARY, _PROFILE) for p in (problem, swapped))
    for bad in (other_goal, replace(other_goal, problem=problem)):
        with pytest.raises(Failure, match="goal_binding_mismatch"):
            validate_goal_binding(problem, bad, _LIBRARY, _PROFILE)
        with pytest.raises(Failure, match="goal_binding_mismatch"):
            audit_anchor(problem, bad, _PROFILE, _receipt(bad, None, f"{other}-anchor"))
    proposal = propose_certificate(problem)
    assert proposal is not None
    anchor = _receipt(goal, None, f"{asked}-anchor")
    claim = _receipt(goal, proposal, f"{asked}-claim")
    assert certify(problem, goal, _PROFILE, proposal, anchor, claim).claim == claim
    with pytest.raises(Failure, match="goal_binding_mismatch"):
        certify(swapped, goal, _PROFILE, proposal, anchor, claim)
    with pytest.raises(Failure, match="goal_binding_mismatch"):
        validate_goal_binding(problem, replace(goal, digest="0" * 64), _LIBRARY, _PROFILE)
    with pytest.raises(Failure) as stopped:
        audit_anchor(problem, goal, _PROFILE, _receipt(goal, None, f"{other}-anchor"))
    assert stopped.value.args[1:] == ("anchor", "structural_reader_rejected")
    with pytest.raises(Failure) as stopped:
        certify(
            problem, goal, _PROFILE, proposal, anchor, _receipt(goal, proposal, f"{other}-claim")
        )
    assert stopped.value.args[1] == "audit"
