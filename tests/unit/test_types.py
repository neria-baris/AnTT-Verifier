# BEGIN FUNCTION INDEX
# tests.unit.test_types.run_optimized(script: str) -> subprocess.CompletedProcess[str] | Run a script under python -O with the project source importable; bounded to 120 s.
# tests.unit.test_types.test_t2_out_of_range_edge_constructs_but_the_boundary_check_rejects_it() -> None | T2: edge (0,2) with one point is constructible; the trusted boundary says INTERNAL_ERROR.
# tests.unit.test_types.test_t2_out_of_range_square_side_and_mark_are_rejected_too() -> None | T2: the same range rule covers square sides and mark indices (index equal to the count).
# tests.unit.test_types.test_t2_boundary_check_survives_python_optimization() -> None | T2 under python -O: asserts are stripped, the explicit check still raises.
# tests.unit.test_types._edge_square(index: int) -> _Square | Undocumented
# tests.unit.test_types._vertex_square(index: int) -> _Square | Undocumented
# tests.unit.test_types.test_t2_boundary_table_has_a_valid_control_at_each_bound() -> None | T2 controls: the last valid value at each bound passes the typed check (candidate side).
# tests.unit.test_types.test_t2_forged_diagram_at_each_bound_is_internal_error(name: str, position: str) -> None | T2/A11: each forged boundary value gives INTERNAL_ERROR at bind, on both sides.
# tests.unit.test_types.test_t2_forged_diagram_at_each_bound_survives_python_optimization() -> None | T2/A11 under python -O: every forged boundary value still gives INTERNAL_ERROR.
# END FUNCTION INDEX
"""Typed-boundary tests for the value contracts (T2). See docs/test-plans/types.md."""

import os
import pickle
import subprocess
import sys
from pathlib import Path
from typing import Literal, cast

import pytest

from hit_verifier.specification import bind_public_interface
from hit_verifier.types import Diagram, Failure, Mark, Side, Specification

_DIGEST = "0" * 64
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
            bind_public_interface(Specification(reference, _DIGEST), candidate)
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
            bind_public_interface(Specification(_ONE_POINT, _DIGEST), forged)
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
        "    bind_public_interface(Specification(one, '0' * 64), bad)\n"
        "except Failure as error:\n"
        "    assert error.args[0] == 'INTERNAL_ERROR'\n"
        "    print('ok')\n"
    )
    completed = run_optimized(script)
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == "ok"


type _Square = tuple[Side, Side, Side, Side]
_VERTEX: Side = Side("vertex", 0)
_VERTEX_SQUARE: _Square = (_VERTEX, _VERTEX, _VERTEX, _VERTEX)


def _edge_square(index: int) -> _Square:
    side = Side("edge", index)
    return (side, side, side, side)


def _vertex_square(index: int) -> _Square:
    side = Side("vertex", index)
    return (side, side, side, side)


_BAD = "invalid_internal_diagram"
# name -> (forged Diagram, stable reason). Each sits exactly on a bound (count, count + 1, cap + 1).
_BOUNDARY: dict[str, tuple[Diagram, str]] = {
    "edge_endpoint_equals_points": (Diagram("raw", 1, ((0, 1),), (), ()), _BAD),
    "edge_side_index_equals_edges": (
        Diagram("raw", 1, ((0, 0),), (_edge_square(1),), ()),
        _BAD,
    ),
    "vertex_side_index_equals_points": (
        Diagram("raw", 1, (), (_vertex_square(1),), ()),
        _BAD,
    ),
    "mark_dimension_1_index_equals_edges": (
        Diagram("raw", 1, ((0, 0),), (), (Mark("m", 1, 1),)),
        _BAD,
    ),
    "mark_dimension_2_index_equals_squares": (
        Diagram("raw", 1, ((0, 0),), (_VERTEX_SQUARE,), (Mark("m", 2, 1),)),
        _BAD,
    ),
    "mark_dimension_3": (
        Diagram("raw", 1, (), (), (Mark("m", cast(Literal[0, 1, 2], 3), 0),)),
        _BAD,
    ),
    "bool_mark_index": (Diagram("raw", 1, (), (), (Mark("m", 0, cast(int, False)),)), _BAD),
    "bool_mark_dimension": (
        Diagram("raw", 1, (), (), (Mark("m", cast(Literal[0, 1, 2], False), 0),)),
        _BAD,
    ),
    "noncommuting_square": (
        Diagram("raw", 2, ((0, 1), (0, 0)), (_edge_square(0),), ()),
        _BAD,
    ),
    "duplicate_mark_names": (
        Diagram("raw", 1, ((0, 0),), (), (Mark("a", 0, 0), Mark("a", 1, 0))),
        "duplicate_internal_mark",
    ),
    "zero_points": (Diagram("raw", 0, (), (), ()), _BAD),
    "sixty_five_points": (Diagram("raw", 65, (), (), ()), _BAD),
    "one_hundred_twenty_nine_edges": (Diagram("raw", 1, ((0, 0),) * 129, (), ()), _BAD),
    "sixty_five_squares": (Diagram("raw", 1, (), (_VERTEX_SQUARE,) * 65, ()), _BAD),
    "two_hundred_fifty_seven_marks": (
        Diagram("raw", 1, (), (), tuple(Mark(f"m{n:03}", 0, 0) for n in range(257))),
        _BAD,
    ),
}


def test_t2_boundary_table_has_a_valid_control_at_each_bound() -> None:
    """T2 controls: the last valid value at each bound passes the typed check (candidate side)."""
    edges = ((0, 0),) * 128
    controls = (
        Diagram("raw", 64, (), (), (Mark("m", 0, 63),)),
        Diagram("raw", 1, edges, (), (Mark("m", 1, 127),)),
        Diagram("raw", 1, (), (_VERTEX_SQUARE,) * 64, (Mark("m", 2, 63),)),
        Diagram("raw", 1, (), (), tuple(Mark(f"m{n:03}", 0, 0) for n in range(256))),
        Diagram("raw", 1, edges, (_edge_square(127),), (Mark("m", 0, 0),)),
    )
    for control in controls:
        with pytest.raises(Failure) as error:
            bind_public_interface(Specification(_ONE_POINT, _DIGEST), control)
        assert error.value.args == ("INVALID_TYPE", "bind", "public_slots")


@pytest.mark.parametrize("name", sorted(_BOUNDARY))
@pytest.mark.parametrize("position", ["reference", "candidate"])
def test_t2_forged_diagram_at_each_bound_is_internal_error(name: str, position: str) -> None:
    """T2/A11: each forged boundary value gives INTERNAL_ERROR at bind, on both sides."""
    forged, reason = _BOUNDARY[name]
    reference, candidate = (forged, _ONE_POINT) if position == "reference" else (_ONE_POINT, forged)
    with pytest.raises(Failure) as error:
        bind_public_interface(Specification(reference, _DIGEST), candidate)
    assert error.value.args == ("INTERNAL_ERROR", "bind", reason)


def test_t2_forged_diagram_at_each_bound_survives_python_optimization() -> None:
    """T2/A11 under python -O: every forged boundary value still gives INTERNAL_ERROR."""
    payload = pickle.dumps({name: pair for name, pair in _BOUNDARY.items()}).hex()
    script = (
        "import pickle\n"
        "from hit_verifier.specification import bind_public_interface\n"
        "from hit_verifier.types import Diagram, Failure, Specification\n"
        "assert not __debug__\n"
        "one = Diagram('raw', 1, (), (), ())\n"
        f"table = pickle.loads(bytes.fromhex('{payload}'))\n"
        "assert len(table) == %d\n"
        "for name, (forged, reason) in table.items():\n"
        "    for pair in ((forged, one), (one, forged)):\n"
        "        try:\n"
        "            bind_public_interface(Specification(pair[0], '0' * 64), pair[1])\n"
        "        except Failure as error:\n"
        "            assert error.args == ('INTERNAL_ERROR', 'bind', reason), (name, error.args)\n"
        "        else:\n"
        "            raise SystemExit('accepted: ' + name)\n"
        "print('ok')\n"
    ) % len(_BOUNDARY)
    completed = run_optimized(script)
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == "ok"
