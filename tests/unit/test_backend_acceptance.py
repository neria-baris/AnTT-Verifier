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
# tests.unit.test_backend_acceptance.test_kernel_name_annotation_without_a_displayed_name_is_rejected() -> None | An annotation naming a kernel leaf that the statement never displays fails closed.
# tests.unit.test_backend_acceptance._probe(name: str) -> Execution | A transcript captured from the pinned checker (audit probes Q1, Q2, Q5 and Q7).
# tests.unit.test_backend_acceptance.test_e10_body_only_helper_counts_in_the_footer_but_is_not_displayed() -> None | Undocumented
# tests.unit.test_backend_acceptance.test_e11_negated_claim_displays_exactly_one_more_key() -> None | Undocumented
# tests.unit.test_backend_acceptance.test_e14_kernel_names_are_exactly_the_displayed_leaves() -> None | The originals parse; a dropped, repeated, reordered or added name is rejected.
# tests.unit.test_backend_acceptance.test_footer_and_item_counts_agree_in_number() -> None | Undocumented
# tests.unit.test_backend_acceptance._run_preflight(monkeypatch: pytest.MonkeyPatch, status: bytes) -> list[Any] | Execute the worker preflight text against a fake /proc/self/status; return execv calls.
# tests.unit.test_backend_acceptance._run_preflight.<locals>.fake_open(path: Any, mode: str='r', *args: Any, **kwargs: Any) -> Any | Undocumented
# tests.unit.test_backend_acceptance.test_e15_preflight_script_requires_vmrss_in_first_4096_bytes(monkeypatch: pytest.MonkeyPatch) -> None | E15 (script half): an unparseable VmRSS exits 125 before the checker exec.
# tests.unit.test_backend_acceptance.test_supervisor_refuses_non_posix_hosts() -> None | Supervisor primitive fails closed off POSIX instead of running unsupervised.
# tests.unit.test_backend_acceptance.test_e5_e13_capture_classification(monkeypatch: pytest.MonkeyPatch) -> None | Stops are attributed only to unambiguous causes; only the checker's own lines count.
# tests.unit.test_backend_acceptance.test_h11_a_swapped_runtime_is_refused_despite_a_clean_exit(monkeypatch: pytest.MonkeyPatch) -> None | The deployment is authenticated before and after the run, and so is the running runner.
# tests.unit.test_backend_acceptance.test_h11_a_swapped_runtime_is_refused_despite_a_clean_exit.<locals>.run(_binary: Path, source: bytes, *_: object) -> supervisor.Capture | Undocumented
# END FUNCTION INDEX
"""Host-independent acceptance assertions for docs/test-plans/backend.md (E1-E11, E15 script half).

Everything here runs without a checker binary, Linux, or confinement. Assertions that need those
live in test_linux_runner_provisioned.py and skip on unprovisioned hosts; a skip is never a pass.
"""

import builtins
import io
import os
import re
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from hit_verifier import backend, linux_runner, supervisor
from hit_verifier.backend import execute_core, read_manifest
from hit_verifier.deployment import DeploymentManifest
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
        "missing passed line": stdout.removesuffix(b"passed\n"),
        "missing passed ending": stdout.removesuffix(b"\npassed\n"),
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


def test_kernel_name_annotation_without_a_displayed_name_is_rejected() -> None:
    """An annotation naming a kernel leaf that the statement never displays fails closed."""
    stdout = _execution().stdout.replace(
        b"Claim : Goal\n",
        b'-- also mentioned, and defined by the kernel: "Prim.Equiv"\nClaim : Goal\n',
    )
    assert _rejected(_execution(stdout=stdout))[0] == "INTERNAL_ERROR"


def _probe(name: str) -> Execution:
    """A transcript captured from the pinned checker (audit probes Q1, Q2, Q5 and Q7)."""
    selector = "Claim" if name.endswith("Claim") else "Anchor"
    stdout = (Path(__file__).parents[1] / f"fixtures/probes/{name}.stdout").read_bytes()
    return replace(_execution(stdout=stdout), job=Job(selector, b"", ""))


def test_e10_body_only_helper_counts_in_the_footer_but_is_not_displayed() -> None:
    anchor, claim = read_manifest(_probe("Q1-Anchor")), read_manifest(_probe("Q1-Claim"))
    assert claim.closure == anchor.closure and claim.closure.count(b" : Type 0") == 2
    assert (claim.dependencies, claim.items, anchor.items) == (3, 6, 5)


def test_e11_negated_claim_displays_exactly_one_more_key() -> None:
    anchor, claim = read_manifest(_probe("Q2-Anchor")), read_manifest(_probe("Q2-Claim"))
    assert claim.closure == b"data Empty : Type 0 where\n\n" + anchor.closure
    assert (claim.items, claim.conclusion) == (anchor.items + 1, "Goal → Empty")


def test_e14_kernel_names_are_exactly_the_displayed_leaves() -> None:
    """The originals parse; a dropped, repeated, reordered or added name is rejected."""
    q5, q7 = read_manifest(_probe("Q5-Anchor")), read_manifest(_probe("Q7-Anchor"))
    assert (q5.items, q5.dependencies, q5.kernel_names) == (3, 2, ("Prim.Equiv",))
    assert (q7.items, q7.dependencies, q7.kernel_names) == (1, 0, ("Prim.IsContr",))
    several = read_manifest(_probe("three-kernel-names-Anchor"))
    assert several.kernel_names == ("Prim.Equiv", "Prim.Fiber", "Prim.IsContr")
    label = b"-- also mentioned, and defined by the kernel: "
    for name, kernel, wrong in (
        ("Q5-Anchor", b'"Prim.Equiv"', b'"Prim.Equiv", "Prim.Equiv"'),
        ("Q5-Anchor", b'"Prim.Equiv"', b'"Prim.Equiv", "Prim.IsContr"'),
        ("Q5-Anchor", b'"Prim.Equiv"', b'"Prim.Fiber"'),
        ("Q7-Anchor", b'"Prim.IsContr"', b'"Prim.Fiber", "Prim.IsContr"'),
        (
            "three-kernel-names-Anchor",
            b'"Prim.Equiv", "Prim.Fiber"',
            b'"Prim.Fiber", "Prim.Equiv"',
        ),
    ):
        probe = _probe(name)
        line = label + kernel
        assert line in probe.stdout
        for stdout in (
            probe.stdout.replace(line, label + wrong),
            re.sub(rb"-- also mentioned[^\n]*\n", b"", probe.stdout),
        ):
            assert _rejected(replace(probe, stdout=stdout)) == (
                "INTERNAL_ERROR",
                "anchor",
                "unrecognized_transcript",
            )
    # An unqualified quoted name is refused, annotated or not; so is a comment in the display.
    q1, unknown = _probe("Q1-Anchor"), _probe("Q5-Anchor").stdout.replace(b"Equiv", b"Other")
    for stdout in (
        unknown,
        q1.stdout.replace(b"Goal = U\n", b'Goal = "Prim.Other"\n'),
        q1.stdout.replace(b"  u : U\n", b"  u : U -- hidden\n"),
    ):
        assert stdout != q1.stdout
        assert _rejected(replace(q1, stdout=stdout))[0] == "INTERNAL_ERROR"


def test_footer_and_item_counts_agree_in_number() -> None:
    q7 = _probe("Q7-Anchor")
    for old, new in (
        (b"checked: 1 item\n", b"checked: 1 items\n"),
        (b"checked: 1 item\n", b"checked: 2 item\n"),
        (b"on 0 other items;", b"on 0 other item;"),
        (b"on 0 other items;", b"on 1 other item;"),
        (b"on 0 other items;", b"on 00 other items;"),
    ):
        assert old in q7.stdout
        assert _rejected(replace(q7, stdout=q7.stdout.replace(old, new)))[0] == "INTERNAL_ERROR"
    grown = q7.stdout.replace(b"checked: 1 item\n", b"checked: 2 items\n")
    one = grown.replace(b"on 0 other items;", b"on 1 other item;")
    assert read_manifest(replace(q7, stdout=one)).dependencies == 1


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


def test_h11_a_swapped_runtime_is_refused_despite_a_clean_exit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The deployment is authenticated before and after the run, and so is the running runner."""
    runner = sha256(Path(linux_runner.__file__).read_bytes()).hexdigest()
    approved = DeploymentManifest("/checker", "/lock", "/runner", runner)
    profile = replace(PROFILE, limits=Limits(60000, 4294967296, 10000000, 4194304))
    job = Job("Anchor", b"source", sha256(b"source").hexdigest())
    clean = supervisor.Capture("exit", 0, b"out", b"", True, 0)
    launches: list[bytes] = []

    def run(_binary: Path, source: bytes, *_: object) -> supervisor.Capture:
        launches.append(source)
        return clean

    monkeypatch.setattr(backend, "_require_bounded_supervisor", lambda: None)
    monkeypatch.setattr(backend, "_cgroup_parent", lambda: Path("/group"))
    monkeypatch.setattr(linux_runner, "run_isolated", run)
    swapped = replace(approved, binary_path="/other")
    unapproved = replace(approved, runner_sha256="0" * 64)
    for seen, reason, launched in (
        ([approved, approved], None, 1),
        ([approved, swapped], "isolation_failed", 1),
        ([unapproved, unapproved], "confinement_unqualified", 0),
    ):
        answers = iter(seen)
        monkeypatch.setattr(backend, "authenticate_deployment", lambda _, a=answers: next(a))
        launches.clear()
        if reason is None:
            assert execute_core(job, profile, 2**63).stop == "exit"
        else:
            with pytest.raises(Failure) as refused:
                execute_core(job, profile, 2**63)
            assert refused.value.args == ("INTERNAL_ERROR", "anchor", reason)
        assert len(launches) == launched
