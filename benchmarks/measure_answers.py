# BEGIN FUNCTION INDEX
# benchmarks.measure_answers.euler(d: Diagram) -> int | Undocumented
# benchmarks.measure_answers.with_marks(d: Diagram) -> Diagram | Every point and edge is public, as in a question that names its constructors.
# benchmarks.measure_answers.answers(d: Diagram) -> dict[str, Diagram] | Undocumented
# benchmarks.measure_answers.truth(question: str, answer: str, a: Diagram, b: Diagram) -> bool | Undocumented
# benchmarks.measure_answers.side(s: Side) -> str | Undocumented
# benchmarks.measure_answers.encode(a: Diagram, b: Diagram) -> tuple[bytes, bytes] | Undocumented
# benchmarks.measure_answers.encode.<locals>.new(kind: str, index: int) -> str | Undocumented
# benchmarks.measure_answers.encode.<locals>.new_side(s: Side) -> str | Undocumented
# benchmarks.measure_answers.profile() -> Profile | Undocumented
# benchmarks.measure_answers.check(pair: tuple[bytes, bytes]) -> tuple[str, str, int | None] | Undocumented
# benchmarks.measure_answers.main() -> None | Undocumented
# END FUNCTION INDEX
"""Measure how often plausible answers stay UNKNOWN, and how many answers are checked per hour.

Questions are standard HITs; answers are edits a model might plausibly submit. Truth is computed
without the verifier: the Euler characteristic (a homotopy invariant of finite complexes) refutes
raw answers, a deformation retraction or a renaming proves them, and reflected pairs use the
brute-force oracle of tests.unit.proof_cases. Run it as tests/end_to_end/test_system.py is run:

    systemd-run --user --scope -q -p MemoryMax=2G -- python benchmarks/measure_answers.py

It opens the live-verdict gate only in its own process and prints a table; it writes no files.
"""

import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from multiprocessing import get_context
from pathlib import Path
from time import monotonic

from hit_verifier import backend, deployment
from hit_verifier.orchestrator import verify
from hit_verifier.reward import project_reward
from hit_verifier.types import Diagram, Limits, Mark, Profile, Side
from scripts.build_release_library import build_release_library
from tests.unit.proof_cases import classes, finite_truth, make

LIBRARY = build_release_library()
E, P = (lambda index: Side("edge", index)), Side("vertex", 0)
LOOPS_1, LOOPS_2 = [(0, 0)], [(0, 0), (0, 0)]
RAW = {
    "point": make("raw", 1),
    "interval": make("raw", 2, [(0, 1)]),
    "circle": make("raw", 1, LOOPS_1),
    "circle, two arcs": make("raw", 2, [(0, 1), (0, 1)]),
    "figure eight": make("raw", 1, LOOPS_2),
    "sphere": make("raw", 1, squares=[(P, P, P, P)]),
    "torus": make("raw", 1, LOOPS_2, [(E(1), E(1), E(0), E(0))]),
    "projective plane": make("raw", 1, LOOPS_1, [(E(0), P, P, E(0))]),
    "Klein bottle": make("raw", 1, LOOPS_2, [(E(0), E(1), E(1), E(0))]),
    "disc": make("raw", 1, LOOPS_1, [(E(0), P, P, P)]),
}
REFLECTED = {
    "set: two points": make("set", 2),
    "set: circle": make("set", 1, LOOPS_1),
    "set: three points, one edge": make("set", 3, [(0, 1)]),
    "set: square": make("set", 4, [(0, 1), (2, 3), (0, 2), (1, 3)]),
    "prop: two points": make("prop", 2),
    "prop: circle": make("prop", 1, LOOPS_1),
}


def euler(d: Diagram) -> int:
    return d.points - len(d.edges) + len(d.squares)


def with_marks(d: Diagram) -> Diagram:
    """Every point and edge is public, as in a question that names its constructors."""
    marks = [Mark(f"x{i}", 0, i) for i in range(d.points)]
    marks += [Mark(f"y{i}", 1, i) for i in range(len(d.edges))]
    return make(d.tag, d.points, d.edges, d.squares, marks)


def answers(d: Diagram) -> dict[str, Diagram]:
    n = d.points
    result = {
        "same up to names": d,
        "extra point joined by an edge": replace(d, points=n + 1, edges=(*d.edges, (0, n))),
        "extra loop": replace(d, edges=(*d.edges, (0, 0))),
        "extra isolated point": replace(d, points=n + 1),
        "extra sphere cell": replace(d, squares=(*d.squares, (P, P, P, P))),
    }
    if d.squares:
        result["missing square"] = replace(d, squares=d.squares[:-1])
    used = {side.index for square in d.squares for side in square if side.kind == "edge"}
    last = len(d.edges) - 1
    if last >= 0 and last not in used and not d.marks:
        result["missing edge"] = replace(d, edges=d.edges[:-1])
        start, end = d.edges[-1]
        result["one edge reversed"] = replace(d, edges=(*d.edges[:-1], (end, start)))
    if d.tag == "raw":
        result["set instead of raw"] = replace(d, tag="set")
    if d.tag == "set":
        result["prop instead of set"] = replace(d, tag="prop")
    points = [mark for mark in d.marks if mark.dimension == 0]
    if len(points) > 1 and not d.edges:
        merged = tuple(replace(m, index=0) if m.dimension == 0 else m for m in d.marks)
        result["two names on one point"] = replace(d, marks=merged)
    return result


def truth(question: str, answer: str, a: Diagram, b: Diagram) -> bool:
    if a.tag != "raw":
        return finite_truth(a, b) == "positive"
    if answer in ("same up to names", "extra point joined by an edge", "one edge reversed"):
        return True
    if b.tag == "set":
        return question in ("point", "interval", "disc")
    if euler(a) != euler(b) or len(set(classes(replace(a, tag="set")))) != len(
        set(classes(replace(b, tag="set")))
    ):
        return False
    if answer == "two names on one point":
        return False
    raise AssertionError((question, answer))


def side(s: Side) -> str:
    return f"id(p{s.index})" if s.kind == "vertex" else f"e{s.index}"


def encode(a: Diagram, b: Diagram) -> tuple[bytes, bytes]:
    spec = {
        "v": 1,
        "mode": "equivalence",
        "tag": a.tag,
        "points": [f"p{i}" for i in range(a.points)],
        "edges": [[f"e{i}", f"p{s}", f"p{t}"] for i, (s, t) in enumerate(a.edges)],
        "squares": [[f"s{i}", *map(side, q)] for i, q in enumerate(a.squares)],
        "marks": [[m.name, f"{'pes'[m.dimension]}{m.index}"] for m in a.marks],
    }
    # The candidate names and orders every cell differently from the question.
    counts = {"p": b.points, "e": len(b.edges), "s": len(b.squares)}

    def new(kind: str, index: int) -> str:
        return f"{'zyx'['pes'.index(kind)]}{counts[kind] - index}"

    def new_side(s: Side) -> str:
        return f"id({new('p', s.index)})" if s.kind == "vertex" else new("e", s.index)

    lines = [f"point {new('p', i)};" for i in reversed(range(b.points))]
    lines += [
        f"edge {new('e', i)}:{new('p', s)}->{new('p', t)};"
        for i, (s, t) in reversed(list(enumerate(b.edges)))
    ]
    lines += [
        f"square {new('s', i)}:{','.join(map(new_side, q))};"
        for i, q in reversed(list(enumerate(b.squares)))
    ]
    lines += [f"export {m.name}={new('pes'[m.dimension], m.index)};" for m in b.marks]
    return json.dumps(spec).encode(), f"hit v1 {b.tag} {{ {' '.join(lines)} }}".encode()


def profile() -> Profile:
    approved = json.loads(Path(deployment.APPROVED_MANIFEST_PATH).read_bytes())
    names = ("revision", "binary_sha256", "library_sha256", "verifier_revision", "lock_sha256")
    return Profile(*(approved[name] for name in names), Limits(**approved["limits"]))


def check(pair: tuple[bytes, bytes]) -> tuple[str, str, int | None]:
    result = verify(*pair, LIBRARY, profile())
    return result.status, result.events[-1].detail, project_reward(result).value


def main() -> None:
    backend._LIVE_VERDICTS_ENABLED = True  # pyright: ignore[reportPrivateUsage]
    cases: list[tuple[str, str, str, bool, tuple[bytes, bytes]]] = []
    for kind, family in (("raw", RAW), ("reflected", REFLECTED)):
        for question, base in family.items():
            for label, d in (("unnamed", base), ("named", with_marks(base))):
                for answer, b in answers(d).items():
                    expected = truth(question, answer, d, b)
                    cases.append((f"{kind}, {label}", question, answer, expected, encode(d, b)))
    start = monotonic()
    with ProcessPoolExecutor(4, mp_context=get_context("fork")) as pool:
        outcomes = list(pool.map(check, [case[-1] for case in cases]))
    print(f"{len(cases)} answers, {monotonic() - start:.1f} s with 4 workers")
    table: dict[tuple[str, bool], Counter[str]] = defaultdict(Counter)
    unknown: Counter[tuple[str, str, bool]] = Counter()
    wrong = 0
    for (group, question, answer, expected, _), (status, detail, _) in zip(
        cases, outcomes, strict=True
    ):
        table[group, expected][status] += 1
        if status == "UNKNOWN":
            unknown[group, answer, expected] += 1
        elif status != ("VERIFIED" if expected else "REFUTED"):
            wrong += 1
            print("DISAGREEMENT", group, question, answer, expected, status, detail)
    for (group, expected), counts in sorted(table.items()):
        print(f"{group:20} {'right' if expected else 'wrong':6} {dict(counts)}")
    for key, count in unknown.most_common():
        print("UNKNOWN", count, *key)
    print("disagreements with the independent truth:", wrong)
    decided = [
        case[-1]
        for case, outcome in zip(cases, outcomes, strict=True)
        if outcome[0] in ("VERIFIED", "REFUTED")
    ][:48]
    for workers in (1, 2, 4):
        start = monotonic()
        with ProcessPoolExecutor(workers, mp_context=get_context("fork")) as pool:
            list(pool.map(check, decided))
        rate = 3600 * len(decided) / (monotonic() - start)
        print(f"throughput, {workers} workers: {rate:.0f} decided answers per hour")


if __name__ == "__main__":
    main()
