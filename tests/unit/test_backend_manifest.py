# BEGIN FUNCTION INDEX
# tests.unit.test_backend_manifest.test_measured_transcript(selector: Literal['Anchor', 'Claim']) -> None | E1 shape and E4/E6 variants (wrong exit, stderr, truncation, wrong selector) on both selectors.
# tests.unit.test_backend_manifest.test_measured_receipt_files_and_envelope_variants() -> None | Captured Anchor and Claim receipts parse; E9 reorder and envelope variants are rejected.
# tests.unit.test_backend_manifest.test_receipt_rejects_unbounded_counts_controls_and_diagnostics() -> None | Malformed envelope regressions end in controlled INTERNAL_ERROR (Failure).
# END FUNCTION INDEX
from dataclasses import replace
from typing import Literal

import pytest

from hit_verifier.backend import read_manifest
from hit_verifier.types import Execution, Failure, Job, Limits, Profile


@pytest.mark.parametrize("selector", ["Anchor", "Claim"])
def test_measured_transcript(selector: Literal["Anchor", "Claim"]) -> None:
    """E1 shape and E4/E6 variants (wrong exit, stderr, truncation, wrong selector) on both selectors."""
    profile = Profile("v", "a", "b", "c", "d", Limits(1, 1, 1, 1))
    closure = b"data B : Type 0 where\n  t : B\n\nGoal : Type 0\nGoal = B\n\n"
    conclusion = "Goal → Goal" if selector == "Anchor" else "Goal"
    stdout = (
        b"kernel: new\nkernel: proved\nchecked: 4 items\n"
        b"native extensions enabled: none; items that took an answer from native code: 0\n\n"
        + closure
        + f"{selector} : {conclusion}\n".encode()
        + b"-- it rests on 2 other items; items that took an answer from native code: 0; axioms: none\npassed\n"
    )
    execution = Execution(Job(selector, b"", ""), profile, "exit", 0, stdout, b"", 0)
    manifest = read_manifest(execution)
    assert (manifest.selector, manifest.conclusion, manifest.closure, manifest.items) == (
        selector,
        conclusion,
        closure,
        4,
    )
    variants = (
        replace(execution, stop="wall"),
        replace(execution, code=1),
        replace(execution, stderr=b"warning"),
        replace(execution, stdout=stdout[:-1]),
        replace(execution, stdout=stdout + b"extra"),
        replace(execution, stdout=stdout.replace(b"kernel: new\n", b"")),
        replace(execution, stdout=stdout.replace(b"axioms: none", b"axioms: unknown")),
        replace(
            execution,
            stdout=stdout.replace(b"extensions enabled: none", b"extensions enabled: yes"),
        ),
        replace(
            execution,
            job=replace(execution.job, selector="Claim" if selector == "Anchor" else "Anchor"),
        ),
    )
    for variant in variants:
        with pytest.raises(Failure):
            read_manifest(variant)


def test_measured_receipt_files_and_envelope_variants() -> None:
    """Captured Anchor and Claim receipts parse; E9 reorder and envelope variants are rejected."""
    from pathlib import Path

    profile = Profile("v", "a", "b", "c", "d", Limits(1, 1, 1, 1))
    path = Path(__file__).parents[1] / "fixtures" / "backend"
    for selector in ("Anchor", "Claim"):
        stdout = (path / f"{selector.lower()}.stdout").read_bytes()
        job = Job(selector, b"", "")
        execution = Execution(job, profile, "exit", 0, stdout, b"", 0)
        assert read_manifest(execution).items == 4
        assert (
            read_manifest(
                replace(execution, stdout=stdout.replace(b"checked: 4", b"checked: 5"))
            ).items
            == 5
        )
        for altered in (
            stdout.replace(b"checked: 4", b"checked: 2"),
            stdout.replace(b"kernel: new\nkernel: proved", b"kernel: proved\nkernel: new"),
            stdout.replace(b"axioms: none", b"axioms: yes"),
            stdout.replace(b"Goal : Type", b"-- unknown annotation\nGoal : Type"),
            stdout + b"extra\n",
            stdout.replace(b"Goal : Type", b"\xffGoal : Type"),
        ):
            with pytest.raises(Failure) as rejected:
                read_manifest(replace(execution, stdout=altered))
            assert rejected.value.args[1] == ("anchor" if selector == "Anchor" else "audit")


def test_receipt_rejects_unbounded_counts_controls_and_diagnostics() -> None:
    """Malformed envelope regressions end in controlled INTERNAL_ERROR (Failure)."""
    from pathlib import Path

    profile = Profile("v", "a", "b", "c", "d", Limits(1, 1, 1, 1))
    stdout = (Path(__file__).parents[1] / "fixtures/backend/anchor.stdout").read_bytes()
    execution = Execution(Job("Anchor", b"", ""), profile, "exit", 0, stdout, b"", 0)
    for modified in (
        stdout.replace(b"checked: 4", b"checked: " + b"9" * 5000),
        stdout + b"x" * 4_194_304,
        stdout.replace(b"Goal : Type", "\u0085Goal : Type".encode()),
        stdout.replace(b"Goal : Type", b"! diagnostic\nGoal : Type"),
    ):
        with pytest.raises(Failure):
            read_manifest(replace(execution, stdout=modified))
