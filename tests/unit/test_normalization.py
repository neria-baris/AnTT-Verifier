# BEGIN FUNCTION INDEX
# tests.unit.test_normalization.test_invalid_internal_syntax(syntax: Syntax) -> None | Undocumented
# tests.unit.test_normalization.test_forward_references_and_roundtrip() -> None | C1 (forward references, whole-file scope), C8 (one round trip).
# tests.unit.test_normalization.test_shape_limit_precedes_duplicate_resolution() -> None | Supporting C11 (8000 duplicate points); the exact C11 case is test_c11_*.
# tests.unit.test_normalization.test_export_limit_precedes_duplicate_resolution() -> None | Undocumented
# tests.unit.test_normalization.test_invalid(source: bytes) -> None | C2 (partial): no points, duplicate name, undefined endpoint.
# tests.unit.test_normalization.test_limits(kind: str, count: int, body: str) -> None | Shape and export budgets (support for C11, which stays open until V2).
# tests.unit.test_normalization._normalize(source: str) -> Diagram | Undocumented
# tests.unit.test_normalization._bind_failure(source: str) -> Failure | Undocumented
# tests.unit.test_normalization.test_c1_indices_follow_point_occurrence_not_declaration_order() -> None | C1: edge declared first, then two points; indices follow point occurrence.
# tests.unit.test_normalization.test_c2_each_symbol_has_one_declared_sort(body: str) -> None | C2: duplicate across dimensions, no points, missing side, endpoint naming an edge.
# tests.unit.test_normalization.test_c3_unit_square_against_direct_two_by_two_grid() -> None | C3: valid unit square equals the hand-built grid; each corner violation is invalid.
# tests.unit.test_normalization.test_c3_changing_one_endpoint_breaks_a_corner(edge: str, endpoint: int) -> None | C3: changing one endpoint of one side gives INVALID_TYPE at the corner check.
# tests.unit.test_normalization.test_c4_equal_boundary_squares_stay_separate() -> None | C4: two squares with equal boundaries and separate names give two entries.
# tests.unit.test_normalization.test_c5_fresh_bijection_of_private_names_gives_equal_diagram(names: list[str]) -> None | C5: renaming private identifiers (and export targets) leaves the Diagram equal.
# tests.unit.test_normalization.test_c6_moving_edges_before_points_keeps_diagram() -> None | C6: all edges before all points, within-sort order kept, gives an equal Diagram.
# tests.unit.test_normalization.test_c7_permuting_vertex_declarations_relabels_incidence(order: list[str]) -> None | C7: swapping vertex declaration order permutes indices; incidence is preserved.
# tests.unit.test_normalization.test_c8_normal_form_is_a_fixed_point(source: str) -> None | C8: render the normal form and repeat twice; bytes and Diagram are fixed after one pass.
# tests.unit.test_normalization._fuzz_case(rng: random.Random) -> bytes | Undocumented
# tests.unit.test_normalization.test_c9_ten_thousand_bounded_inputs_give_typed_results() -> None | C9: 10000 seeded arbitrary byte strings through parse and normalize; typed result only.
# tests.unit.test_normalization.test_c10_cycles_between_edges_are_legal_and_all_edges_are_retained() -> None | C10: one loop, and two oppositely directed edges between distinct points.
# tests.unit.test_normalization.test_c11_shape_budget_precedes_duplicate_check() -> None | C11: 65 points whose second binding duplicates the first give UNSUPPORTED at bind.
# tests.unit.test_normalization._duplicate_beyond_budget(kind: str, budget: int) -> tuple[str, str] | A file one declaration over `budget` whose second binding duplicates the first, and a control.
# tests.unit.test_normalization._duplicate_beyond_budget.<locals>.make(n: int) -> str | Undocumented
# tests.unit.test_normalization.test_c11_edge_and_square_budgets_precede_duplicate_check(kind: str, budget: int) -> None | C11: 129 edges (65 squares) whose second binding duplicates the first are UNSUPPORTED.
# tests.unit.test_normalization.test_c2_failure_reason_is_the_stable_token(body: str, reason: str) -> None | C2: each ill-sorted or duplicate binding fails for its own reason, with its offset.
# tests.unit.test_normalization.test_render_normal_form_bytes_are_canonical() -> None | Canonical bytes of the normal form: indexed private names, exports by dimension then name.
# END FUNCTION INDEX
import random
from typing import Literal, cast

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from hit_verifier.candidate import parse_candidate
from hit_verifier.normalization import normalize_presentation, render_normal_form
from hit_verifier.types import Declaration, Diagram, Failure, Mark, Side, Syntax, Tag

type Kind = Literal["point", "edge", "square", "export"]


@pytest.mark.parametrize(
    "syntax",
    [
        Syntax(cast(Tag, "bad"), ()),
        Syntax("raw", (Declaration("edge", "e", (), 0),)),
        Syntax("raw", (Declaration(cast(Kind, "bad"), "x", (), 0),)),
    ],
)
def test_invalid_internal_syntax(syntax: Syntax) -> None:
    with pytest.raises(Failure) as error:
        normalize_presentation(syntax)
    assert error.value.args[:2] == ("INTERNAL_ERROR", "bind")


def test_forward_references_and_roundtrip() -> None:
    """C1 (forward references, whole-file scope), C8 (one round trip)."""
    syntax = parse_candidate(
        b"hit v1 raw { square f : id(a), id(a), e, e; edge e : a -> a; point a; export z = f; }"
    )
    diagram = normalize_presentation(syntax)
    assert len(diagram.squares) == 1
    assert normalize_presentation(parse_candidate(render_normal_form(diagram))) == diagram


def test_shape_limit_precedes_duplicate_resolution() -> None:
    """Supporting C11 (8000 duplicate points); the exact C11 case is test_c11_*."""
    syntax = parse_candidate(b"hit v1 raw {" + b"point a;" * 8000 + b"}")
    with pytest.raises(Failure) as error:
        normalize_presentation(syntax)
    assert error.value.args == ("UNSUPPORTED", "bind", "shape_limit")


def test_export_limit_precedes_duplicate_resolution() -> None:
    syntax = parse_candidate(b"hit v1 raw {point a;" + b"export x=a;" * 257 + b"}")
    with pytest.raises(Failure) as error:
        normalize_presentation(syntax)
    assert error.value.args == ("UNSUPPORTED", "bind", "export_limit")


@pytest.mark.parametrize(
    "source",
    [
        b"hit v1 raw {}",
        b"hit v1 raw { point a; point a; }",
        b"hit v1 raw { point a; edge e : a -> missing; }",
    ],
)
def test_invalid(source: bytes) -> None:
    """C2 (partial): no points, duplicate name, undefined endpoint."""
    with pytest.raises(Failure) as error:
        normalize_presentation(parse_candidate(source))
    assert error.value.args[0] == "INVALID_TYPE"


@pytest.mark.parametrize(
    ("kind", "count", "body"),
    [
        ("point", 65, "point p{n};"),
        ("edge", 129, "edge e{n}:p0->p0;"),
        ("square", 65, "square s{n}:id(p0),id(p0),id(p0),id(p0);"),
        ("export", 257, "export m{n}=p0;"),
    ],
)
def test_limits(kind: str, count: int, body: str) -> None:
    """Shape and export budgets (support for C11, which stays open until V2)."""
    declarations = "" if kind == "point" else "point p0;"
    declarations += "".join(body.format(n=n) for n in range(count))
    with pytest.raises(Failure) as error:
        normalize_presentation(parse_candidate(f"hit v1 raw {{{declarations}}}".encode()))
    assert error.value.args[0] == "UNSUPPORTED"


def _normalize(source: str) -> Diagram:
    return normalize_presentation(parse_candidate(source.encode()))


def _bind_failure(source: str) -> Failure:
    with pytest.raises(Failure) as error:
        _normalize(source)
    return error.value


TORUS = "point p; edge a : p -> p; edge b : p -> p; square q : b, b, a, a; "
TORUS_EXPORTS = "export x = p; export u = a; export v = b; export face = q;"

# Unit square on a 2 by 2 vertex grid p<x><y>; sides are left, right, bottom, top.
GRID = (
    "point p00; point p01; point p10; point p11; "
    "edge l : p00 -> p01; edge r : p10 -> p11; edge b : p00 -> p10; edge t : p01 -> p11; "
    "square f : l, r, b, t; "
)


def test_c1_indices_follow_point_occurrence_not_declaration_order() -> None:
    """C1: edge declared first, then two points; indices follow point occurrence."""
    forward = _normalize("hit v1 raw { edge e : a -> b; point a; point b; }")
    assert forward.points == 2
    assert forward.edges == ((0, 1),)
    swapped = _normalize("hit v1 raw { edge e : a -> b; point b; point a; }")
    assert swapped.edges == ((1, 0),)


@pytest.mark.parametrize(
    "body",
    [
        "point a; edge a : a -> a;",
        "point a; square a : id(a), id(a), id(a), id(a);",
        "point a; edge e : a -> a; square a : e, e, e, e;",
        "edge e : a -> a;",
        "point a; square s : id(a), id(a), id(a), id(missing);",
        "point a; square s : id(a), id(a), id(a), missing;",
        "point a; edge e : a -> a; edge f : a -> e;",
        "point a; edge e : e -> a;",
        "point a; edge e : a -> a; square s : id(e), id(a), id(a), id(a);",
        "point a; edge e : a -> a; square s : a, id(a), id(a), id(a);",
        "point a; edge e : a -> a; export x = ghost;",
    ],
)
def test_c2_each_symbol_has_one_declared_sort(body: str) -> None:
    """C2: duplicate across dimensions, no points, missing side, endpoint naming an edge."""
    failure = _bind_failure(f"hit v1 raw {{ {body} }}")
    assert failure.args[:2] == ("INVALID_TYPE", "bind")


def test_c3_unit_square_against_direct_two_by_two_grid() -> None:
    """C3: valid unit square equals the hand-built grid; each corner violation is invalid."""
    diagram = _normalize(f"hit v1 raw {{ {GRID} }}")
    assert diagram == Diagram(
        "raw",
        4,
        ((0, 1), (2, 3), (0, 2), (1, 3)),
        ((Side("edge", 0), Side("edge", 1), Side("edge", 2), Side("edge", 3)),),
        (),
    )


@pytest.mark.parametrize("edge", ["l", "r", "b", "t"])
@pytest.mark.parametrize("endpoint", [0, 1])
def test_c3_changing_one_endpoint_breaks_a_corner(edge: str, endpoint: int) -> None:
    """C3: changing one endpoint of one side gives INVALID_TYPE at the corner check."""
    ends = {"l": ["p00", "p01"], "r": ["p10", "p11"], "b": ["p00", "p10"], "t": ["p01", "p11"]}
    broken = ends[edge].copy()
    broken[endpoint] = next(v for v in ("p00", "p01", "p10", "p11") if v != broken[endpoint])
    mutated = GRID.replace(
        f"edge {edge} : {ends[edge][0]} -> {ends[edge][1]};",
        f"edge {edge} : {broken[0]} -> {broken[1]};",
    )
    assert mutated != GRID
    failure = _bind_failure(f"hit v1 raw {{ {mutated} }}")
    assert failure.args[:2] == ("INVALID_TYPE", "bind")
    assert str(failure.args[2]).startswith("corners_offset_")


def test_c4_equal_boundary_squares_stay_separate() -> None:
    """C4: two squares with equal boundaries and separate names give two entries."""
    diagram = _normalize(
        "hit v1 raw { point p; edge a : p -> p; edge b : p -> p; "
        "square q1 : b, b, a, a; square q2 : b, b, a, a; export first = q1; export second = q2; }"
    )
    assert len(diagram.squares) == 2
    assert diagram.squares[0] == diagram.squares[1]
    assert [(m.name, m.index) for m in diagram.marks] == [("first", 0), ("second", 1)]


_RESERVED = frozenset(
    {"hit", "v1", "raw", "prop", "set", "groupoid", "point", "edge", "square", "id", "export"}
)
_FRESH = st.from_regex(r"[a-z][a-z0-9]{0,8}", fullmatch=True).filter(lambda n: n not in _RESERVED)


@settings(max_examples=100, deadline=None)
@given(names=st.lists(_FRESH, min_size=4, max_size=4, unique=True))
def test_c5_fresh_bijection_of_private_names_gives_equal_diagram(names: list[str]) -> None:
    """C5: renaming private identifiers (and export targets) leaves the Diagram equal."""
    p, a, b, q = names
    renamed = f"hit v1 raw {{ point {p}; edge {a} : {p} -> {p}; edge {b} : {p} -> {p}; square {q} : {b}, {b}, {a}, {a}; export x = {p}; export u = {a}; export v = {b}; export face = {q}; }}"
    assert _normalize(renamed) == _normalize(f"hit v1 raw {{ {TORUS} {TORUS_EXPORTS} }}")


def test_c6_moving_edges_before_points_keeps_diagram() -> None:
    """C6: all edges before all points, within-sort order kept, gives an equal Diagram."""
    interleaved = _normalize(
        "hit v1 raw { point p; edge a : p -> r; point r; edge b : r -> p; export x = r; }"
    )
    grouped = _normalize(
        "hit v1 raw { edge a : p -> r; edge b : r -> p; point p; point r; export x = r; }"
    )
    assert interleaved == grouped


@settings(max_examples=50, deadline=None)
@given(order=st.permutations(["p00", "p01", "p10", "p11"]))
def test_c7_permuting_vertex_declarations_relabels_incidence(order: list[str]) -> None:
    """C7: swapping vertex declaration order permutes indices; incidence is preserved."""
    base_points = ["p00", "p01", "p10", "p11"]
    tail = GRID.split("edge l", 1)[1]
    source = (
        "".join(f"point {n}; " for n in order) + "edge l" + tail + " export m = p01; export f = f;"
    )
    original = _normalize(
        "hit v1 raw { "
        + "".join(f"point {n}; " for n in base_points)
        + "edge l"
        + tail
        + " export m = p01; export f = f; }"
    )
    permuted = _normalize("hit v1 raw { " + source + " }")
    image = [order.index(name) for name in base_points]  # old index -> new index
    assert permuted.edges == tuple((image[s], image[t]) for s, t in original.edges)
    assert permuted.squares == original.squares
    assert permuted.marks == (Mark("m", 0, image[1]), Mark("f", 2, 0))


NORMALIZATION_SOURCES = [
    f"hit v1 raw {{ {TORUS} {TORUS_EXPORTS} }}",
    f"hit v1 set {{ {GRID} export corner = p11; export face = f; }}",
    "hit v1 prop { square f : id(a), id(a), e, e; edge e : a -> a; point a; export z = f; export w = a; }",
    "hit v1 raw { point a; point b; edge e : b -> a; edge e2 : b -> a; export q = e2; export k = e; }",
]


@pytest.mark.parametrize("source", NORMALIZATION_SOURCES)
def test_c8_normal_form_is_a_fixed_point(source: str) -> None:
    """C8: render the normal form and repeat twice; bytes and Diagram are fixed after one pass."""
    first = _normalize(source)
    rendered = render_normal_form(first)
    second = normalize_presentation(parse_candidate(rendered))
    rendered_again = render_normal_form(second)
    third = normalize_presentation(parse_candidate(rendered_again))
    assert first == second == third
    assert rendered == rendered_again == render_normal_form(third)


_TOKENS = [
    "hit", "v1", "v2", "raw", "prop", "set", "groupoid", "point", "edge", "square", "export", "id",
    "{", "}", "(", ")", ";", ":", ",", "->", "=", "a", "b", "c", "e", "f", " ", "\n", "\t", "x" * 33, "p0",
]  # fmt: skip


def _fuzz_case(rng: random.Random) -> bytes:
    kind = rng.randrange(3)
    if kind == 0:
        return rng.randbytes(rng.randrange(0, 80))
    soup = (
        "hit v1 raw { " + " ".join(rng.choice(_TOKENS) for _ in range(rng.randrange(0, 40))) + " }"
    )
    data = bytearray(soup.encode())
    if kind == 2 and data:
        for _ in range(rng.randrange(1, 4)):
            data[rng.randrange(len(data))] = rng.randrange(256)
    return bytes(data)


def test_c9_ten_thousand_bounded_inputs_give_typed_results() -> None:
    """C9: 10000 seeded arbitrary byte strings through parse and normalize; typed result only."""
    rng = random.Random(20260101)
    statuses = {"INVALID_SYNTAX", "INVALID_TYPE", "UNSUPPORTED", "INTERNAL_ERROR"}
    outcomes: dict[str, int] = {}
    for _ in range(10_000):
        source = _fuzz_case(rng)
        try:
            diagram = normalize_presentation(parse_candidate(source))
        except Failure as failure:
            assert failure.args[0] in statuses and failure.args[0] != "INTERNAL_ERROR", source
            assert len(failure.args) == 3 and failure.args[1] in ("parse", "bind"), source
            outcomes[failure.args[0]] = outcomes.get(failure.args[0], 0) + 1
        else:
            assert isinstance(diagram, Diagram)
            outcomes["OK"] = outcomes.get("OK", 0) + 1
    assert outcomes.get("INVALID_SYNTAX", 0) > 0 and outcomes.get("INVALID_TYPE", 0) > 0


def test_c10_cycles_between_edges_are_legal_and_all_edges_are_retained() -> None:
    """C10: one loop, and two oppositely directed edges between distinct points."""
    loop = _normalize("hit v1 raw { point a; edge l : a -> a; }")
    assert (loop.points, loop.edges) == (1, ((0, 0),))
    opposite = _normalize("hit v1 raw { point a; point b; edge f : a -> b; edge g : b -> a; }")
    assert (opposite.points, opposite.edges) == (2, ((0, 1), (1, 0)))
    both = _normalize(
        "hit v1 raw { point a; point b; edge l : a -> a; edge f : a -> b; edge g : b -> a; }"
    )
    assert both.edges == ((0, 0), (0, 1), (1, 0))


def test_c11_shape_budget_precedes_duplicate_check() -> None:
    """C11: 65 points whose second binding duplicates the first give UNSUPPORTED at bind."""
    names = ["p0", "p0", *(f"p{n}" for n in range(2, 65))]
    assert len(names) == 65
    source = "hit v1 raw { " + "".join(f"point {n}; " for n in names) + "}"
    assert _bind_failure(source).args == ("UNSUPPORTED", "bind", "shape_limit")
    # Control: the same duplicate within the budget is INVALID_TYPE.
    control = "hit v1 raw { " + "".join(f"point {n}; " for n in names[:64]) + "}"
    assert _bind_failure(control).args[:2] == ("INVALID_TYPE", "bind")
    # Edge and square budgets also precede an undefined reference in the same file.
    edges = "point a; " + "".join(f"edge e{n} : a -> missing; " for n in range(129))
    assert _bind_failure(f"hit v1 raw {{ {edges} }}").args == ("UNSUPPORTED", "bind", "shape_limit")


def _duplicate_beyond_budget(kind: str, budget: int) -> tuple[str, str]:
    """A file one declaration over `budget` whose second binding duplicates the first, and a control."""

    def make(n: int) -> str:
        if kind == "edge":
            return f"edge e{n} : a -> a; "
        return f"square s{n} : id(a), id(a), id(a), id(a); "

    names = [0, 0, *range(2, budget + 1)]
    over = "hit v1 raw { point a; " + "".join(make(n) for n in names) + "}"
    control = "hit v1 raw { point a; " + "".join(make(n) for n in names[:budget]) + "}"
    return over, control


@pytest.mark.parametrize(("kind", "budget"), [("edge", 128), ("square", 64)])
def test_c11_edge_and_square_budgets_precede_duplicate_check(kind: str, budget: int) -> None:
    """C11: 129 edges (65 squares) whose second binding duplicates the first are UNSUPPORTED."""
    over, control = _duplicate_beyond_budget(kind, budget)
    assert over.count(f"{kind} ") == budget + 1
    assert _bind_failure(over).args == ("UNSUPPORTED", "bind", "shape_limit")
    # Control: the same duplicate within the budget is an ordinary duplicate binding.
    failure = _bind_failure(control)
    assert failure.args[:2] == ("INVALID_TYPE", "bind")
    assert str(failure.args[2]).startswith("duplicate_offset_")


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("point a; edge a : a -> a;", "duplicate_offset_22"),
        ("point a; square a : id(a), id(a), id(a), id(a);", "duplicate_offset_22"),
        ("point a; edge e : a -> a; square a : e, e, e, e;", "duplicate_offset_39"),
        ("edge e : a -> a;", "missing_point"),
        ("point a; square s : id(a), id(a), id(a), id(missing);", "reference_offset_22"),
        ("point a; edge e : a -> a; edge f : a -> e;", "reference_offset_39"),
        ("point a; edge e : a -> a; export x = ghost;", "reference_offset_39"),
    ],
)
def test_c2_failure_reason_is_the_stable_token(body: str, reason: str) -> None:
    """C2: each ill-sorted or duplicate binding fails for its own reason, with its offset."""
    assert _bind_failure(f"hit v1 raw {{ {body} }}").args == ("INVALID_TYPE", "bind", reason)


def test_render_normal_form_bytes_are_canonical() -> None:
    """Canonical bytes of the normal form: indexed private names, exports by dimension then name."""
    diagram = _normalize(
        "hit v1 set { point b; point a; edge e : a -> b; "
        "square s : id(a), id(b), e, e; export z = s; export y = e; export w = b; export v = a; }"
    )
    assert render_normal_form(diagram) == (
        b"hit v1 set {\n"
        b"point p0;\n"
        b"point p1;\n"
        b"edge e0 : p1 -> p0;\n"
        b"square s0 : id(p1), id(p0), e0, e0;\n"
        b"export v = p1;\n"
        b"export w = p0;\n"
        b"export y = e0;\n"
        b"export z = s0;\n"
        b"}\n"
    )
