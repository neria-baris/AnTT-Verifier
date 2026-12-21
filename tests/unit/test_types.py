# BEGIN FUNCTION INDEX
# tests.unit.test_types.run_optimized(script: str) -> subprocess.CompletedProcess[str] | Run a script under python -O with the project source importable; bounded to 120 s.
# tests.unit.test_types.test_t2_out_of_range_edge_constructs_but_the_boundary_check_rejects_it() -> None | T2: edge (0,2) with one point is constructible; the trusted boundary says INTERNAL_ERROR.
# tests.unit.test_types.test_t2_out_of_range_square_side_and_mark_are_rejected_too() -> None | T2: the same range rule covers square sides and mark indices (index equal to the count).
# tests.unit.test_types.test_t2_boundary_check_survives_python_optimization() -> None | T2 under python -O: asserts are stripped, the explicit check still raises.
# END FUNCTION INDEX
"""Typed-boundary tests for the value contracts (T2). See docs/test-plans/types.md."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from hit_verifier.specification import bind_public_interface
from hit_verifier.types import Diagram, Failure, Side, Specification

_ONE_POINT = Diagram("raw", 1, (), (), ())


def run_optimized(script: str) -> subprocess.CompletedProcess[str]:
    """Run a script under python -O with the project source importable; bounded to 120 s."""
    root = Path(__file__).resolve().parents[2]
    env = {**os.environ, "PYTHONPATH": str(root / "src")}
    return subprocess.run(
        [sys.executable, "-O", "-c", script],
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
        cwd=root,
        check=False,
    )


def test_t2_out_of_range_edge_constructs_but_the_boundary_check_rejects_it() -> None:
    """T2: edge (0,2) with one point is constructible; the trusted boundary says INTERNAL_ERROR."""
    forged = Diagram("raw", 1, ((0, 2),), (), ())
    assert forged.edges == ((0, 2),)  # construction alone has no authority
    for reference, candidate in ((forged, _ONE_POINT), (_ONE_POINT, forged)):
        with pytest.raises(Failure) as error:
            bind_public_interface(Specification(reference, "digest"), candidate)
        assert error.value.args == ("INTERNAL_ERROR", "bind", "invalid_internal_diagram")


def test_t2_out_of_range_square_side_and_mark_are_rejected_too() -> None:
    """T2: the same range rule covers square sides and mark indices (index equal to the count)."""
    from hit_verifier.types import Mark

    for forged in (
        Diagram(
            "raw",
            1,
            (),
            ((Side("vertex", 1), Side("vertex", 1), Side("vertex", 1), Side("vertex", 1)),),
            (),
        ),
        Diagram("raw", 1, (), (), (Mark("x", 0, 1),)),
    ):
        with pytest.raises(Failure) as error:
            bind_public_interface(Specification(_ONE_POINT, "digest"), forged)
        assert error.value.args[:2] == ("INTERNAL_ERROR", "bind")


def test_t2_boundary_check_survives_python_optimization() -> None:
    """T2 under python -O: asserts are stripped, the explicit check still raises."""
    script = (
        "from hit_verifier.specification import bind_public_interface\n"
        "from hit_verifier.types import Diagram, Failure, Specification\n"
        "assert not __debug__\n"
        "one = Diagram('raw', 1, (), (), ())\n"
        "bad = Diagram('raw', 1, ((0, 2),), (), ())\n"
        "try:\n"
        "    bind_public_interface(Specification(one, 'd'), bad)\n"
        "except Failure as error:\n"
        "    assert error.args[0] == 'INTERNAL_ERROR'\n"
        "    print('ok')\n"
    )
    completed = run_optimized(script)
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == "ok"
