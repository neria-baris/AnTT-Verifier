# BEGIN FUNCTION INDEX
# tests.unit.proof_cases.fixture(name: str) -> Problem | Undocumented
# tests.unit.proof_cases.make(tag: Tag, points: int, edges=(), squares=(), marks=()) -> Diagram | Undocumented
# tests.unit.proof_cases.problem(a: Diagram, b: Diagram) -> Problem | Bind through the JSON specification loader and the public interface check.
# tests.unit.proof_cases.problem.<locals>.side(s: Side) -> str | Undocumented
# tests.unit.proof_cases.classes(d: Diagram) -> list[int] | Transitive closure, numbered by first point; a proposition has one class.
# tests.unit.proof_cases.finite_truth(a: Diagram, b: Diagram) -> str | Positive iff some bijection of the class sets carries every marked point to its mark.
# tests.unit.proof_cases._random_square(rng: random.Random, points: int, edges: list[tuple[int, int]]) | Undocumented
# tests.unit.proof_cases.reflected_pair(rng: random.Random, tags: tuple[Tag, Tag] | None=None) -> Case | Two reflected diagrams with marks of dimensions 0, 1 and 2.
# tests.unit.proof_cases.renamed_raw(rng: random.Random) -> Case | A raw diagram and a renaming of it; the renaming witness exists by construction.
# tests.unit.proof_cases.singletons() -> Iterator[Case] | Undocumented
# tests.unit.proof_cases.circle_sets(rng: random.Random, count: int) -> Iterator[Case] | Raw circle against reflected diagrams, both orientations, with 0, 1 or 2 marks.
# tests.unit.proof_cases.circle_spheres() -> Iterator[Case] | Undocumented
# tests.unit.proof_cases.torus_pairs() -> Iterator[Case] | Both orientations, both face orientations and every naming of the two loops.
# tests.unit.proof_cases.torus_pairs.<locals>.marks(loops: tuple[str, str], point: str=point) -> tuple[Mark, ...] | Undocumented
# tests.unit.proof_cases.size_limits() -> Iterator[tuple[str, Case]] | Cases at the public shape limits (64 points, 128 edges, 64 squares, 256 marks).
# tests.unit.proof_cases.size_limits.<locals>.case(a: Diagram, b: Diagram, expected: str) -> Case | Undocumented
# tests.unit.proof_cases.frozen_matrix() -> Iterator[tuple[Diagram, Diagram]] | The 992950 planning pairs: graphs on at most four points with up to two marked points.
# tests.unit.proof_cases.generated(seed: int, finite: int, raw: int, circle: int) -> Iterator[tuple[str, Case]] | The seeded sweep; the four tag pairs cycle so both orientations are covered.
# END FUNCTION INDEX
"""Seeded problem generators and brute-force ground truth, independent of select_recipe.

Every pair goes through the public loaders, so a generated case is admissible by construction
of the checks in load_specification and bind_public_interface, not of the proof producer.
"""

import json
import random
from collections.abc import Iterator
from itertools import permutations, product
from pathlib import Path

from hit_verifier.candidate import parse_candidate
from hit_verifier.normalization import normalize_presentation
from hit_verifier.specification import bind_public_interface, load_specification
from hit_verifier.types import Diagram, Mark, Problem, Side, Specification, Tag

FIXTURES = Path(__file__).parents[1] / "reference/fixtures"
CORNERS = ((0, 2), (1, 3), (0, 1), (2, 3))  # left, right, bottom, top of (v00, v10, v01, v11)
Case = tuple[Problem, str | None]  # expected polarity, None when the design abstains


def fixture(name: str) -> Problem:
    spec = load_specification((FIXTURES / f"{name}.spec.json").read_bytes())
    candidate = (FIXTURES / f"{name}.candidate.hit").read_bytes()
    return bind_public_interface(spec, normalize_presentation(parse_candidate(candidate)))


def make(tag: Tag, points: int, edges=(), squares=(), marks=()) -> Diagram:
    ordered = tuple(sorted(marks, key=lambda m: (m.dimension, m.name)))
    return Diagram(tag, points, tuple(edges), tuple(squares), ordered)


def problem(a: Diagram, b: Diagram) -> Problem:
    """Bind through the JSON specification loader and the public interface check."""

    def side(s: Side) -> str:
        return f"id(p{s.index})" if s.kind == "vertex" else f"e{s.index}"

    source = {
        "v": 1,
        "mode": "equivalence",
        "tag": a.tag,
        "points": [f"p{i}" for i in range(a.points)],
        "edges": [[f"e{i}", f"p{s}", f"p{t}"] for i, (s, t) in enumerate(a.edges)],
        "squares": [[f"s{i}", *map(side, q)] for i, q in enumerate(a.squares)],
        "marks": [[m.name, f"{'pes'[m.dimension]}{m.index}"] for m in a.marks],
    }
    spec = load_specification(json.dumps(source).encode())
    assert spec.reference == a, "generator diagram is not in canonical order"
    return bind_public_interface(Specification(spec.reference, spec.digest), b)


def classes(d: Diagram) -> list[int]:
    """Transitive closure, numbered by first point; a proposition has one class."""
    if d.tag == "prop":
        return [0] * d.points
    reach = [[i == j for j in range(d.points)] for i in range(d.points)]
    for s, t in d.edges:
        reach[s][t] = reach[t][s] = True
    for k, i, j in product(range(d.points), repeat=3):
        reach[i][j] = reach[i][j] or (reach[i][k] and reach[k][j])
    first = [reach[i].index(True) for i in range(d.points)]
    order = sorted(set(first))
    return [order.index(f) for f in first]


def finite_truth(a: Diagram, b: Diagram) -> str:
    """Positive iff some bijection of the class sets carries every marked point to its mark."""
    ac, bc = classes(a), classes(b)
    if len(set(ac)) != len(set(bc)):
        return "negative"
    target = {m.name: bc[m.index] for m in b.marks if m.dimension == 0}
    wanted = [(ac[m.index], target[m.name]) for m in a.marks if m.dimension == 0]
    found = any(all(p[s] == t for s, t in wanted) for p in permutations(range(len(set(ac)))))
    return "positive" if found else "negative"


def _random_square(rng: random.Random, points: int, edges: list[tuple[int, int]]):
    corners = [rng.randrange(points) for _ in range(4)]
    if rng.random() < 0.3:
        corners = [corners[0]] * 4
    sides = []
    for start, end in CORNERS:
        s, t = corners[start], corners[end]
        if s == t and rng.random() < 0.5:
            sides.append(Side("vertex", s))
            continue
        if (s, t) not in edges or rng.random() < 0.3:
            edges.append((s, t))
        sides.append(Side("edge", edges.index((s, t))))
    return tuple(sides)


def reflected_pair(rng: random.Random, tags: tuple[Tag, Tag] | None = None) -> Case:
    """Two reflected diagrams with marks of dimensions 0, 1 and 2."""
    a_tag, b_tag = tags or (rng.choice(("set", "set", "prop")), rng.choice(("set", "set", "prop")))
    na, nb = rng.randint(1, 5), rng.randint(1, 5)
    a_edges = [(rng.randrange(na), rng.randrange(na)) for _ in range(rng.randint(0, 4))]
    a_squares = [_random_square(rng, na, a_edges) for _ in range(rng.choice((0, 0, 1, 2)))]
    b_edges = [(rng.randrange(nb), rng.randrange(nb)) for _ in range(rng.randint(0, 4))]
    b_squares = [_random_square(rng, nb, b_edges) for _ in range(rng.choice((0, 0, 1)))]
    points: set[int] = set(rng.sample(range(na), rng.randint(0, min(na, 3))))
    edges: set[int] = set()
    squares: set[int] = set()
    if a_edges and rng.random() < 0.5:
        edges.add(rng.randrange(len(a_edges)))
    if a_squares and rng.random() < 0.7:
        squares.add(rng.randrange(len(a_squares)))
    for n in squares:
        edges.update(s.index for s in a_squares[n] if s.kind == "edge")
        points.update(s.index for s in a_squares[n] if s.kind == "vertex")
    for e in edges:
        points.update(a_edges[e])
    image = {v: rng.randrange(nb) for v in sorted(points)}
    edge_image: dict[int, int] = {}
    for e in sorted(edges):
        s, t = a_edges[e]
        edge_image[e] = len(b_edges)
        b_edges.append((image[s], image[t]))
    square_image: dict[int, int] = {}
    for n in sorted(squares):
        square_image[n] = len(b_squares)
        b_squares.append(
            tuple(
                Side(s.kind, image[s.index] if s.kind == "vertex" else edge_image[s.index])
                for s in a_squares[n]
            )
        )
    slots = [(0, v, image[v]) for v in sorted(points)]
    slots += [(1, e, edge_image[e]) for e in sorted(edges)]
    slots += [(2, n, square_image[n]) for n in sorted(squares)]
    names = rng.sample(range(100), len(slots))
    a = make(
        a_tag,
        na,
        a_edges,
        a_squares,
        (Mark(f"x{n}", d, i) for n, (d, i, _) in zip(names, slots, strict=True)),
    )
    b = make(
        b_tag,
        nb,
        b_edges,
        b_squares,
        (Mark(f"x{n}", d, j) for n, (d, _, j) in zip(names, slots, strict=True)),
    )
    return problem(a, b), finite_truth(a, b)


def renamed_raw(rng: random.Random) -> Case:
    """A raw diagram and a renaming of it; the renaming witness exists by construction."""
    n = rng.randint(1, 4)
    edges = [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(0, 3))]
    squares = [_random_square(rng, n, edges) for _ in range(rng.choice((0, 0, 1, 2)))]
    if len(edges) > 5:
        return renamed_raw(rng)
    vp = rng.sample(range(n), n)
    ep = rng.sample(range(len(edges)), len(edges))
    fp = rng.sample(range(len(squares)), len(squares))
    b_edges = [(0, 0)] * len(edges)
    for i, (s, t) in enumerate(edges):
        b_edges[ep[i]] = (vp[s], vp[t])
    b_squares = [()] * len(squares)
    for i, q in enumerate(squares):
        b_squares[fp[i]] = tuple(
            Side(s.kind, vp[s.index] if s.kind == "vertex" else ep[s.index]) for s in q
        )
    marks = [(0, v) for v in range(n)] + [(1, e) for e in range(len(edges))]
    marks += [(2, f) for f in range(len(squares))]
    if rng.random() < 0.3:
        marks = []
    maps = (vp, ep, fp)
    a = make("raw", n, edges, squares, (Mark(f"g{d}{i}", d, i) for d, i in marks))
    b = make("raw", n, b_edges, b_squares, (Mark(f"g{d}{i}", d, maps[d][i]) for d, i in marks))
    return problem(a, b), "positive"


def singletons() -> Iterator[Case]:
    pairs: list[tuple[Tag, Tag]] = [
        ("raw", "set"),
        ("set", "raw"),
        ("raw", "prop"),
        ("prop", "raw"),
    ]
    for (s, t), marked in product(pairs, (False, True)):
        marks = (Mark("x", 0, 0),) if marked else ()
        yield problem(make(s, 1, marks=marks), make(t, 1, marks=marks)), "positive"


def circle_sets(rng: random.Random, count: int) -> Iterator[Case]:
    """Raw circle against reflected diagrams, both orientations, with 0, 1 or 2 marks."""
    for index in range(count):
        tag: Tag = rng.choice(("set", "prop"))
        n = rng.randint(1, 4)
        edges = [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(0, 3))]
        marked = index % 3
        circle_is_reference = index % 2 == 0
        at = rng.randrange(n)
        edges.append((at, at))
        circle_marks = (Mark("x", 0, 0), Mark("u", 1, 0))[:marked]
        other_marks = (Mark("x", 0, at), Mark("u", 1, len(edges) - 1))[:marked]
        circle = make("raw", 1, [(0, 0)], marks=circle_marks)
        other = make(tag, n, edges, marks=other_marks)
        pair = (circle, other) if circle_is_reference else (other, circle)
        yield problem(*pair), "negative"


def circle_spheres() -> Iterator[Case]:
    face = ((Side("vertex", 0),) * 4,)
    for reverse, name in product((False, True), (None, "x", "y")):
        marks = (Mark(name, 0, 0),) if name else ()
        circle = make("raw", 1, [(0, 0)], marks=marks)
        sphere = make("raw", 1, squares=face, marks=marks)
        pair = (sphere, circle) if reverse else (circle, sphere)
        yield problem(*pair), "negative"


def torus_pairs() -> Iterator[Case]:
    """Both orientations, both face orientations and every naming of the two loops."""
    names = (("u", "v"), ("v", "u"))
    for reverse, a, torus_names, bouquet_names, point in product(
        (False, True), (0, 1), names, names, ("a", "x")
    ):
        face = ((Side("edge", 1 - a),) * 2 + (Side("edge", a),) * 2,)

        def marks(loops: tuple[str, str], point: str = point) -> tuple[Mark, ...]:
            return (Mark(point, 0, 0), Mark(loops[0], 1, 0), Mark(loops[1], 1, 1))

        torus = make("raw", 1, [(0, 0)] * 2, face, marks(torus_names))
        bouquet = make("raw", 1, [(0, 0)] * 2, marks=marks(bouquet_names))
        pair = (bouquet, torus) if reverse else (torus, bouquet)
        yield problem(*pair), "negative"


def size_limits() -> Iterator[tuple[str, Case]]:
    """Cases at the public shape limits (64 points, 128 edges, 64 squares, 256 marks)."""
    n = 64
    chain = [(i, i + 1) for i in range(n - 1)]
    point_marks = [Mark(f"x{i:02}", 0, i) for i in range(n)]
    reversed_marks = [Mark(f"x{i:02}", 0, n - 1 - i) for i in range(n)]

    def case(a: Diagram, b: Diagram, expected: str) -> Case:
        # Expected values are stated by hand: brute force over 64 classes is impossible.
        return problem(a, b), expected

    yield "chain", case(make("set", n, chain), make("set", n, chain), "positive")
    yield (
        "star",
        case(make("set", n, [(0, i) for i in range(n)] * 2), make("prop", n), "positive"),
    )
    yield (
        "discrete",
        case(make("set", n, marks=point_marks), make("set", n, marks=reversed_marks), "positive"),
    )
    yield "cardinality", case(make("set", n), make("set", n - 1), "negative")
    yield "set_prop", case(make("prop", n), make("set", n), "negative")
    ends = [Mark("x", 0, 0), Mark("y", 0, n - 2)]
    apart = [Mark("x", 0, 0), Mark("y", 0, n - 1)]
    yield (
        "conflict_chain",
        case(
            make("set", n, chain[:-1], marks=ends),
            make("set", n, chain[:-1], marks=apart),
            "negative",
        ),
    )
    faces = [
        (Side("edge", i), Side("edge", i + 64), Side("vertex", i), Side("vertex", i))
        for i in range(n)
    ]
    loops = [(i, i) for i in range(n)] * 2
    marks = point_marks + [Mark(f"e{i:03}", 1, i) for i in range(128)]
    marks += [Mark(f"f{i:02}", 2, i) for i in range(64)]
    full = make("set", n, loops, faces, marks)
    yield "full_marked", case(full, full, "positive")
    raw = make("raw", n, loops, faces, marks)
    yield "rename_full", (problem(raw, raw), "positive")


def frozen_matrix() -> Iterator[tuple[Diagram, Diagram]]:
    """The 992950 planning pairs: graphs on at most four points with up to two marked points."""
    graphs = []
    for n in range(1, 5):
        possible = [(i, j) for i in range(n) for j in range(i + 1, n)]
        for mask in range(1 << len(possible)):
            graphs.append((n, tuple(e for i, e in enumerate(possible) if mask >> i & 1)))
    for (na, ea), (nb, eb) in product(graphs, repeat=2):
        left = [()] + [(i,) for i in range(na)] + list(permutations(range(na), 2))
        right = [()] + [(i,) for i in range(nb)] + list(product(range(nb), repeat=2))
        for ma, mb in product(left, right):
            if len(ma) == len(mb):
                yield (
                    make("set", na, ea, marks=(Mark(chr(120 + i), 0, v) for i, v in enumerate(ma))),
                    make("set", nb, eb, marks=(Mark(chr(120 + i), 0, v) for i, v in enumerate(mb))),
                )


def generated(seed: int, finite: int, raw: int, circle: int) -> Iterator[tuple[str, Case]]:
    """The seeded sweep; the four tag pairs cycle so both orientations are covered."""
    rng = random.Random(seed)
    tags: tuple[tuple[Tag, Tag], ...] = (
        ("set", "set"),
        ("set", "prop"),
        ("prop", "set"),
        ("prop", "prop"),
    )
    for i in range(finite):
        yield f"finite{i}", reflected_pair(rng, tags[0] if i % 2 else tags[(i // 2) % 4])
    for i in range(raw):
        yield f"rename{i}", renamed_raw(rng)
    for i, case in enumerate(singletons()):
        yield f"singleton{i}", case
    for i, case in enumerate(circle_sets(rng, circle)):
        yield f"circleset{i}", case
    for i, case in enumerate(circle_spheres()):
        yield f"circlesphere{i}", case
    for i, case in enumerate(torus_pairs()):
        yield f"torus{i}", case
