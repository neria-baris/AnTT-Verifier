# BEGIN FUNCTION INDEX
# tests.unit.test_backend_acceptance._execution(selector: str='Claim', **changes: Any) -> Execution | Undocumented
# tests.unit.test_backend_acceptance._rejected(execution: Execution) -> tuple[Any, ...] | Undocumented
# tests.unit.test_backend_acceptance.test_e1_feasibility_example_parses_exactly() -> None | E1: the four-item example of docs/feasibility.md gives exact statement, items, closure.
# tests.unit.test_backend_acceptance.test_e2_kernel_refusal_never_yields_a_manifest() -> None | E2: exit 1 (swapped square coordinates, unauthorized axiom) is never eligible.
# tests.unit.test_backend_acceptance.test_e3_missing_selector_gives_no_manifest() -> None | E3: unknown selector after checked items (exit 1) yields no manifest.
# tests.unit.test_backend_acceptance.test_e4_incomplete_evidence_is_internal_error() -> None | E4: truncation, missing body marker, hash-only answer, fake passed suffix, extra stderr.
# tests.unit.test_backend_acceptance.test_e5_stop_classes_map_to_distinct_statuses() -> None | E5 (host-independent half): step stop, wall stop, memory stop, silent signal.
# tests.unit.test_backend_acceptance.test_e6_unrecognized_exit_codes_and_missing_isolation() -> None | E6: exit 2, unrecognized exit 3 and absent isolation are INTERNAL_ERROR.
# tests.unit.test_backend_acceptance.test_e9_both_kernel_banners_required_in_order() -> None | E9: reordered banners, or only the proved kernel, give no manifest.
# tests.unit.test_backend_acceptance.test_kernel_name_annotation_is_rejected_until_qualified() -> None | Q5 annotation is deliberately unqualified (design: Measured receipt envelope), so it fails closed.
# tests.unit.test_backend_acceptance.test_e10_e11_e14_release_parser_controls() -> None | E10 (Q1 footer 3 vs two displayed), E11 (Q2 Empty first), E14 (Q5/Q7 printer leaves).
# tests.unit.test_backend_acceptance._run_preflight(monkeypatch: pytest.MonkeyPatch, status: bytes) -> list[Any] | Execute the worker preflight text against a fake /proc/self/status; return execv calls.
# tests.unit.test_backend_acceptance._run_preflight.<locals>.fake_open(path: Any, mode: str='r', *args: Any, **kwargs: Any) -> Any | Undocumented
# tests.unit.test_backend_acceptance.test_e15_preflight_script_requires_vmrss_in_first_4096_bytes(monkeypatch: pytest.MonkeyPatch) -> None | E15 (script half): an unparseable VmRSS exits 125 before the checker exec.
# tests.unit.test_backend_acceptance.test_supervisor_refuses_non_posix_hosts() -> None | Supervisor primitive fails closed off POSIX instead of running unsupervised.
# tests.unit.test_backend_acceptance.test_e5_e13_capture_classification(monkeypatch: pytest.MonkeyPatch) -> None | Stops are attributed only to unambiguous causes; only the checker's own lines count.
# END FUNCTION INDEX
"""Host-independent acceptance assertions for docs/test-plans/backend.md (E1-E11, E15 script half).

Everything here runs without a checker binary, Linux, or confinement. Assertions that need those
live in test_linux_runner_provisioned.py and skip on unprovisioned hosts; a skip is never a pass.
"""

import builtins
import io
import os
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from hit_verifier import backend, linux_runner, supervisor
from hit_verifier.backend import execute_core, read_manifest
from hit_verifier.orchestrator import _require_successful_execution  # pyright: ignore[reportPrivateUsage]
from hit_verifier.types import Execution, Failure, Job, Limits, Profile

PROFILE = Profile("v", "a", "b", "c", "d", Limits(1, 1, 1, 1))
FIXTURES = Path(__file__).parents[1] / "fixtures" / "backend"
FEASIBILITY = Path(__file__).parents[2] / "docs" / "feasibility.md"


def _execution(selector: str = "Claim", **changes: Any) -> Execution:
    stdout = (FIXTURES / f"{selector.lower()}.stdout").read_bytes()
    base = Execution(Job(selector, b"", ""), PROFILE, "exit", 0, stdout, b"", 0)  # type: ignore[arg-type]
    return replace(base, **changes)


def _rejected(execution: Execution) -> tuple[Any, ...]:
    with pytest.raises(Failure) as rejected:
        read_manifest(execution)
    return rejected.value.args


def test_e1_feasibility_example_parses_exactly() -> None:
    """E1: the four-item example of docs/feasibility.md gives exact statement, items, closure."""
    # Markdown is not published, so a public clone checks the transcript without the quotation.
    text = FEASIBILITY.read_text(encoding="utf-8") if FEASIBILITY.exists() else None
    for selector in ("Anchor", "Claim"):
        execution = _execution(selector)
        manifest = read_manifest(execution)
        assert manifest.items == 4
        assert manifest.closure == b"data B : Type 0 where\n  t : B\n\nGoal : Type 0\nGoal = B\n\n"
        assert manifest.conclusion == ("Goal → Goal" if selector == "Anchor" else "Goal")
        # The Claim fixture is the verbatim block quoted in the feasibility document.
        if selector == "Claim" and text is not None:
            quoted = [
                line[4:] for line in text.splitlines() if line.startswith("    ") and line.strip()
            ]
            printed = [line for line in execution.stdout.decode("utf-8").splitlines() if line]
            start = quoted.index(printed[0])
            assert quoted[start : start + len(printed)] == printed


def test_e2_kernel_refusal_never_yields_a_manifest() -> None:
    """E2: exit 1 (swapped square coordinates, unauthorized axiom) is never eligible."""
    refusal = _execution(code=1, stdout=b"kernel: new\n", stderr=b"error: TypeMismatch\n")
    assert _rejected(refusal) == ("INTERNAL_ERROR", "audit", "unrecognized_transcript")
    with pytest.raises(Failure) as stopped:
        _require_successful_execution(refusal, "claim")
    assert stopped.value.args == ("INTERNAL_ERROR", "claim", "checker_failure")
    # An exit-0 transcript that admits an axiom is also refused.
    stdout = _execution().stdout
    for forbidden in (b"axioms: Foo", b"axioms: unknown"):
        assert _rejected(_execution(stdout=stdout.replace(b"axioms: none", forbidden)))


def test_e3_missing_selector_gives_no_manifest() -> None:
    """E3: unknown selector after checked items (exit 1) yields no manifest."""
    stdout = _execution().stdout.split(b"Claim :")[0]  # checked items printed, selector absent
    missing = _execution(code=1, stdout=stdout, stderr=b"error: unknown name Claim\n")
    assert _rejected(missing)[0] == "INTERNAL_ERROR"
    # Even with exit 0, a transcript for the other selector does not satisfy the request.
    assert _rejected(_execution("Claim", job=Job("Anchor", b"", ""))) == (
        "INTERNAL_ERROR",
        "anchor",
        "unrecognized_transcript",
    )
    with pytest.raises(Failure) as invalid:
        execute_core(Job("Other", b"", ""), PROFILE, 1)  # type: ignore[arg-type]
    assert invalid.value.args == ("INTERNAL_ERROR", "claim", "invalid_job")


def test_e4_incomplete_evidence_is_internal_error() -> None:
    """E4: truncation, missing body marker, hash-only answer, fake passed suffix, extra stderr."""
    stdout = _execution().stdout
    marker = b"-- it rests on 2 other items; items that took an answer from native code: 0; axioms: none\n"
    assert marker in stdout
    variants = {
        "truncated listing": stdout[:-40],
        "omitted marker": stdout.replace(marker, b""),
        "hash-only answer": b"a" * 64 + b"\n",
        "fake passed suffix": stdout + b"passed\n",
        "fake passed in listing": stdout.replace(b"Claim : Goal\n", b"Claim : Goal\npassed\n"),
        "empty": b"",
    }
    for name, altered in variants.items():
        assert _rejected(_execution(stdout=altered)) == (
            "INTERNAL_ERROR",
            "audit",
            "unrecognized_transcript",
        ), name
    assert _rejected(_execution(stderr=b"warning: x\n"))[0] == "INTERNAL_ERROR"
    # A hole makes the checker refuse (nonzero exit), so there is no accepted transcript.
    hole = _execution(code=1, stdout=b"", stderr=b"error: unresolved hole\n")
    assert _rejected(hole)[0] == "INTERNAL_ERROR"


def test_e5_stop_classes_map_to_distinct_statuses() -> None:
    """E5 (host-independent half): step stop, wall stop, memory stop, silent signal.

    Attestation that a memory stop was a job-local cgroup OOM kill needs Linux; see
    test_linux_runner_provisioned.py.
    """
    expected = {
        ("steps", 3): ("UNKNOWN", "resource_stop"),
        ("wall", None): ("TIMEOUT", "wall_stop"),
        ("memory", -9): ("UNKNOWN", "resource_stop"),
        ("signal", -11): ("INTERNAL_ERROR", "checker_failure"),
    }
    for (stop, code), (status, reason) in expected.items():
        execution = _execution(stop=stop, code=code)
        with pytest.raises(Failure) as stopped:
            _require_successful_execution(execution, "anchor")
        assert stopped.value.args == (status, "anchor", reason)
        assert _rejected(execution)[0] == "INTERNAL_ERROR"  # no manifest from a stopped run


def test_e6_unrecognized_exit_codes_and_missing_isolation() -> None:
    """E6: exit 2, unrecognized exit 3 and absent isolation are INTERNAL_ERROR.

    The changed-binary-hash case is in test_deployment.py::test_authentication_checks_all_content.
    """
    for code in (2, 3):
        with pytest.raises(Failure) as stopped:
            _require_successful_execution(_execution(code=code), "claim")
        assert stopped.value.args == ("INTERNAL_ERROR", "claim", "checker_failure")
    source = b"x"
    from hashlib import sha256

    job = Job("Claim", source, sha256(source).hexdigest())
    with pytest.raises(Failure) as unconfined:
        execute_core(job, PROFILE, 2**62)
    assert unconfined.value.args == ("INTERNAL_ERROR", "claim", "confinement_unqualified")


def test_e9_both_kernel_banners_required_in_order() -> None:
    """E9: reordered banners, or only the proved kernel, give no manifest."""
    stdout = _execution().stdout
    reordered = stdout.replace(b"kernel: new\nkernel: proved", b"kernel: proved\nkernel: new")
    only_proved = stdout.replace(b"kernel: new\n", b"")
    only_new = stdout.replace(b"kernel: proved\n", b"")
    for altered in (reordered, only_proved, only_new):
        assert _rejected(_execution(stdout=altered))[0] == "INTERNAL_ERROR"


def test_kernel_name_annotation_is_rejected_until_qualified() -> None:
    """Q5 annotation is deliberately unqualified (design: Measured receipt envelope), so it fails closed."""
    stdout = _execution().stdout.replace(
        b"Claim : Goal\n",
        b'-- also mentioned, and defined by the kernel: "Prim.Equiv"\nClaim : Goal\n',
    )
    assert _rejected(_execution(stdout=stdout))[0] == "INTERNAL_ERROR"


@pytest.mark.skip(
    reason="E10/E11/E14 need the release statement parser (contracts/statement.md, plan V4) and "
    "captured Q1/Q2/Q5/Q7 transcripts from the real antt-core; read_manifest is the envelope "
    "reader only, exposes no footer count or kernel-name set, and rejects the annotation."
)
def test_e10_e11_e14_release_parser_controls() -> None:
    """E10 (Q1 footer 3 vs two displayed), E11 (Q2 Empty first), E14 (Q5/Q7 printer leaves)."""


def _run_preflight(monkeypatch: pytest.MonkeyPatch, status: bytes) -> list[Any]:
    """Execute the worker preflight text against a fake /proc/self/status; return execv calls."""
    calls: list[Any] = []
    monkeypatch.setattr(os, "execv", lambda path, argv: calls.append((path, argv)))
    monkeypatch.setattr("sys.argv", ["preflight", "Claim"])
    real_open = builtins.open

    def fake_open(path: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if path == "/proc/self/status":
            return io.BytesIO(status)
        return real_open(path, mode, *args, **kwargs)

    scope = {"__builtins__": {**vars(builtins), "open": fake_open}}
    exec(compile(linux_runner._PREFLIGHT, "preflight", "exec"), scope)  # pyright: ignore[reportPrivateUsage]
    return calls


def test_e15_preflight_script_requires_vmrss_in_first_4096_bytes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """E15 (script half): an unparseable VmRSS exits 125 before the checker exec.

    Visibility of VmRSS inside the real worker namespace needs Linux; see the provisioned test.
    """
    padding = b"Name:\tx\n" + b"Pad:\t" + b"x" * 4100 + b"\n"
    bad = {
        "absent": b"Name:\tx\n",
        "zero": b"VmRSS:\t0 kB\n",
        "beyond 4096 bytes": padding + b"VmRSS:\t100 kB\n",
        "malformed": b"VmRSS:\tabc kB\n",
    }
    for name, status in bad.items():
        with pytest.raises(SystemExit) as exited:
            _run_preflight(monkeypatch, status)
        assert exited.value.code == 125, name
    calls = _run_preflight(monkeypatch, b"Name:\tx\nVmRSS:\t100 kB\n")
    assert calls and calls[0][0] == "/checker" and calls[0][1][-2:] == ["Claim", "/Input.core.antt"]
    # Exit 125 is not a recognized resource stop, so the orchestrator maps it to INTERNAL_ERROR.
    with pytest.raises(Failure) as stopped:
        _require_successful_execution(_execution(code=125), "claim")
    assert stopped.value.args[0] == "INTERNAL_ERROR"


@pytest.mark.skipif(os.name == "posix", reason="asserts the non-POSIX rejection")
def test_supervisor_refuses_non_posix_hosts() -> None:
    """Supervisor primitive fails closed off POSIX instead of running unsupervised."""
    with pytest.raises(ValueError, match="invalid supervisor configuration"):
        supervisor.capture_process(["x"], ".", {}, 2**62, 1)


def test_e5_e13_capture_classification(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stops are attributed only to unambiguous causes; only the checker's own lines count."""
    memory = (
        b"antt-core: stopped: the process holds over 4096 MiB; "
        b"raise the limit with --process-memory SIZE\n"
    )
    steps = b"antt-core: x: ResourceLimit: stopped at the step limit (10000000 steps a task)\n"
    cases = (
        (("exit", 0, b"", 0), ("exit", 0)),
        (("exit", 3, memory, 0), ("memory", 3)),
        (("exit", 3, steps, 0), ("steps", 3)),
        (("exit", 3, b"antt-core: out of memory\n", 0), ("exit", 3)),
        (("exit", 3, memory + b"more\n", 0), ("exit", 3)),
        (("exit", 1, steps, 0), ("exit", 1)),
        (("exit", 137, b"", 0), ("signal", -9)),
        (("exit", -9, b"", 0), ("signal", -9)),
        (("exit", 137, b"", 1), ("memory", -9)),
        (("exit", 137, b"", 2), ("signal", 137)),
        (("exit", -9, b"", 1), ("signal", -9)),
        (("exit", 0, b"", 1), ("signal", 0)),
        (("wall", -9, b"", 0), ("wall", -9)),
        (("wall", -9, b"", 1), ("signal", -9)),
        (("output", -9, b"", 0), ("output", -9)),
    )
    for (stop, code, stderr, kills), expected in cases:
        capture = supervisor.Capture(stop, code, b"", stderr, True, kills)  # type: ignore[arg-type]
        assert backend._classify(capture) == expected, (stop, code, kills)  # pyright: ignore[reportPrivateUsage]
