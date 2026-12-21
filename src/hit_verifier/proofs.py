# BEGIN FUNCTION INDEX
# hit_verifier.proofs._components(d: Diagram) -> tuple[tuple[int, ...], tuple[tuple[int, int, int] | None, ...]] | Undocumented
# hit_verifier.proofs._matches(a: Diagram, b: Diagram, maps: tuple[tuple[int, ...], ...]) -> bool | Undocumented
# hit_verifier.proofs._circle(d: Diagram) -> bool | Undocumented
# hit_verifier.proofs._torus_pair(a: Diagram, b: Diagram) -> bool | Undocumented
# hit_verifier.proofs.select_recipe(problem: Problem) -> Selection | None | Select the first eligible recipe without generating proof text.
# hit_verifier.proofs.select_recipe.<locals>.sphere(d: Diagram) -> bool | Undocumented
# hit_verifier.proofs.propose_certificate(problem: Problem) -> Proposal | None | Render the checked-template expression of the first eligible recipe, or abstain.
# hit_verifier.proofs.render_rename_diagnostic(problem: Problem, selection: Selection) -> bytes | Render the dimension-preserving renaming witness.
# hit_verifier.proofs.render_rename_diagnostic.<locals>.recursor(source: str, target: str, image: tuple[tuple[int, ...], ...]) -> str | Undocumented
# hit_verifier.proofs.render_rename_diagnostic.<locals>.homotopy(role: str, first: str, second: str, diagram: Diagram) -> str | Undocumented
# hit_verifier.proofs._lets(definitions: Sequence[str], body: str) -> str | Undocumented
# hit_verifier.proofs._elim(role: str, motive: str, methods: Sequence[str], target: str, level: int=0) -> str | Undocumented
# hit_verifier.proofs._constant_methods(d: Diagram, values: Sequence[str]) -> list[str] | Methods of a function that is constant on every connected component of the raw carrier.
# hit_verifier.proofs._tree_paths(role: str, d: Diagram, wanted: Sequence[int]) -> tuple[list[str], list[int]] | Lets {role}t{v} : setInc(root v) = setInc v along the canonical BFS forest, and the roots.
# hit_verifier.proofs._forest(role: str, d: Diagram) -> tuple[list[str], list[str], list[int]] | Lets and raw-eliminator methods proving setInc(root x) = setInc x for every raw x.
# hit_verifier.proofs._forest.<locals>.at(side: Side, coordinate: str, role: str=role) -> str | Undocumented
# hit_verifier.proofs._is_prop(role: str, d: Diagram) -> tuple[list[str], str] | Lets ending in {role}ip : isProp {role}Obj for a contractible carrier, and its center.
# hit_verifier.proofs._marking(a: Diagram, set_c: str, vertex_path: Callable[[int], str]) -> tuple[list[str], str] | Lets and term for h : Path (Marking CObj) (markPost RObj CObj forward RMarks) CMarks.
# hit_verifier.proofs._marking.<locals>.path(side: Side) -> str | Undocumented
# hit_verifier.proofs._marking.<locals>.ends(side: Side) -> tuple[str, str] | Undocumented
# hit_verifier.proofs._contractible(a: Diagram, b: Diagram) -> str | Positive witness between two contractible carriers (singleton and one-class finite).
# hit_verifier.proofs._nat(n: int) -> str | Undocumented
# hit_verifier.proofs._fin(index: int) -> str | Undocumented
# hit_verifier.proofs._fin_cases(k: int, motive: Callable[[str], str], cases: Sequence[str], target: str) -> str | Case analysis on Fin k = Option^k Empty; motive receives the value being eliminated.
# hit_verifier.proofs._fin_cases.<locals>.lift(term: str, depth: int) -> str | Undocumented
# hit_verifier.proofs._fin_cases.<locals>.level(depth: int, value: str) -> str | Undocumented
# hit_verifier.proofs._class_data(role: str, d: Diagram) -> list[str] | Lets ending in {role}cd : ClassData {role}Raw {role}n for a set-reflected carrier.
# hit_verifier.proofs._permutation(class_map: tuple[int, ...]) -> list[str] | Lets ending in perm : Permutation (Fin Rn) given by the explicit class table.
# hit_verifier.proofs._finite(a: Diagram, b: Diagram, selection: Selection) -> str | The finite recipe: component classes of two reflected carriers, both polarities.
# hit_verifier.proofs._indicator(role: str, d: Diagram, marked: int) -> str | g : {role}Obj → Fin 2 taking none exactly on the class of the given point.
# hit_verifier.proofs._set_against_prop(a: Diagram, b: Diagram) -> str | A set reflection with two classes is not equivalent to a proposition.
# hit_verifier.proofs._conflict(a: Diagram, b: Diagram, selection: Selection) -> str | Two public points identified on exactly one side.
# hit_verifier.proofs._monodromy(role: str, permutations_by_edge: Sequence[str], size: str) -> str | Family over a one-point raw carrier sending edge k to the univalence path of a permutation.
# hit_verifier.proofs._circle_moves(role: str) -> list[str] | Undocumented
# hit_verifier.proofs._circle_set(a: Diagram, b: Diagram) -> str | A raw circle is not a set, a reflection is.
# hit_verifier.proofs._circle_sphere(a: Diagram) -> str | Loops of the sphere are set-trivial everywhere; the circle loop is not.
# hit_verifier.proofs._torus(a: Diagram, b: Diagram) -> str | The torus face commutes the images of the two loops; the bouquet loops do not commute.
# hit_verifier.proofs._torus.<locals>.pair(role: str, first: int, second: int) -> str | Undocumented
# END FUNCTION INDEX
"""Untrusted deterministic proof producer over the release library; the checker decides."""

from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import permutations

from .types import Diagram, Failure, Polarity, Problem, Proposal, Recipe, Side


@dataclass(frozen=True, slots=True)
class Selection:
    """Diagnostic result; no field constitutes a checked proof."""

    recipe: Recipe
    polarity: Polarity
    classes: tuple[tuple[int, ...], ...] = ()
    parents: tuple[tuple[tuple[int, int, int] | None, ...], ...] = ()
    images: tuple[tuple[int, ...], ...] = ()
    conflict: tuple[str, str] | None = None
    attempts: int = 0
    class_map: tuple[int, ...] = ()


def _components(d: Diagram) -> tuple[tuple[int, ...], tuple[tuple[int, int, int] | None, ...]]:
    classes = [-1] * d.points
    parents: list[tuple[int, int, int] | None] = [None] * d.points
    adjacency: list[list[tuple[int, int, int]]] = [[] for _ in range(d.points)]
    for index, (source, target) in enumerate(d.edges):
        adjacency[source].append((target, index, 1))
        if source != target:
            adjacency[target].append((source, index, -1))
    component = 0
    for root in range(d.points):
        if classes[root] >= 0:
            continue
        classes[root] = 0 if d.tag == "prop" else component
        component += 1
        queue = deque([root])
        while queue:
            point = queue.popleft()
            for neighbor, index, direction in adjacency[point]:
                if classes[neighbor] < 0:
                    classes[neighbor] = classes[root]
                    parents[neighbor] = (point, index, direction)
                    queue.append(neighbor)
    return tuple(classes), tuple(parents)


def _matches(a: Diagram, b: Diagram, maps: tuple[tuple[int, ...], ...]) -> bool:
    vertices, edges, faces = maps
    if any((vertices[x], vertices[y]) != b.edges[edges[i]] for i, (x, y) in enumerate(a.edges)):
        return False
    for i, square in enumerate(a.squares):
        for side, target in zip(square, b.squares[faces[i]], strict=True):
            mapped = vertices[side.index] if side.kind == "vertex" else edges[side.index]
            if side.kind != target.kind or mapped != target.index:
                return False
    marks = {(m.name, m.dimension): m.index for m in b.marks}
    return len(a.marks) == len(b.marks) and all(
        marks.get((m.name, m.dimension)) == maps[m.dimension][m.index] for m in a.marks
    )


def _circle(d: Diagram) -> bool:
    return d.tag == "raw" and d.points == 1 and d.edges == ((0, 0),) and not d.squares


def _torus_pair(a: Diagram, b: Diagram) -> bool:
    if any(d.tag != "raw" or d.points != 1 or d.edges != ((0, 0), (0, 0)) for d in (a, b)):
        return False
    if sorted((len(a.squares), len(b.squares))) != [0, 1]:
        return False
    for d in (a, b):
        if (
            len(d.marks) != 3
            or sorted(m.dimension for m in d.marks) != [0, 1, 1]
            or {m.index for m in d.marks if m.dimension == 1} != {0, 1}
        ):
            return False
    if {(m.name, m.dimension) for m in a.marks} != {(m.name, m.dimension) for m in b.marks}:
        return False
    square = (a if a.squares else b).squares[0]
    return (
        all(s.kind == "edge" for s in square)
        and square[0] == square[1]
        and square[2] == square[3]
        and square[0] != square[2]
    )


def select_recipe(problem: Problem) -> Selection | None:
    """Select the first eligible recipe without generating proof text."""
    a, b = problem.spec.reference, problem.candidate
    if a.tag != "raw" and b.tag != "raw":
        ac, ap = _components(a)
        bc, bp = _components(b)
        if max(ac) != max(bc):
            return Selection("finite", "negative", (ac, bc), (ap, bp))
        am = {m.name: ac[m.index] for m in a.marks if m.dimension == 0}
        bm = {m.name: bc[m.index] for m in b.marks if m.dimension == 0}
        names = sorted(am)
        for i, x in enumerate(names):
            for y in names[i + 1 :]:
                if (am[x] == am[y]) != (bm[x] == bm[y]):
                    return Selection("finite", "negative", (ac, bc), (ap, bp), conflict=(x, y))
        mapping = {am[name]: bm[name] for name in names}
        remaining = iter(sorted(set(bc) - set(mapping.values())))
        for cls in sorted(set(ac)):
            if cls not in mapping:
                mapping[cls] = next(remaining)
        return Selection(
            "finite",
            "positive",
            (ac, bc),
            (ap, bp),
            class_map=tuple(mapping[cls] for cls in sorted(mapping)),
        )
    if a.tag == b.tag == "raw" and (a.points, len(a.edges), len(a.squares)) == (
        b.points,
        len(b.edges),
        len(b.squares),
    ):
        attempts = 0
        for vp in permutations(range(a.points)):
            for ep in permutations(range(len(a.edges))):
                for fp in permutations(range(len(a.squares))):
                    attempts += 1
                    maps = (vp, ep, fp)
                    if _matches(a, b, maps):
                        return Selection("rename", "positive", images=maps, attempts=attempts)
                    if attempts == 4096:
                        break
                if attempts == 4096:
                    break
            if attempts == 4096:
                break
    if all(d.points == 1 and not d.edges and not d.squares for d in (a, b)):
        return Selection("singleton", "positive")
    if (_circle(a) and b.tag != "raw") or (_circle(b) and a.tag != "raw"):
        return Selection("circle-set", "negative")
    if _torus_pair(a, b):
        return Selection("torus-pair", "negative")

    def sphere(d: Diagram) -> bool:
        return (
            d.tag == "raw"
            and d.points == 1
            and not d.edges
            and len(d.squares) == 1
            and all(s.kind == "vertex" and s.index == 0 for s in d.squares[0])
        )

    if (_circle(a) and sphere(b)) or (_circle(b) and sphere(a)):
        return Selection("circle-sphere", "negative")
    return None


def propose_certificate(problem: Problem) -> Proposal | None:
    """Render the checked-template expression of the first eligible recipe, or abstain."""
    selection = select_recipe(problem)
    if selection is None:
        return None
    a, b = problem.spec.reference, problem.candidate
    match selection.recipe:
        case "rename":
            body = render_rename_diagnostic(problem, selection)
        case "finite":
            body = _finite(a, b, selection).encode()
        case "singleton":
            body = _contractible(a, b).encode()
        case "circle-set":
            body = _circle_set(a, b).encode()
        case "torus-pair":
            body = _torus(a, b).encode()
        case "circle-sphere":
            body = _circle_sphere(a).encode()
    return Proposal(selection.recipe, selection.polarity, body)


def render_rename_diagnostic(problem: Problem, selection: Selection) -> bytes:
    """Render the dimension-preserving renaming witness.

    Forward and inverse recursors on matched cells, inverse homotopies by induction.
    """
    a, b = problem.spec.reference, problem.candidate
    if selection.recipe != "rename" or len(selection.images) != 3:
        raise Failure("INTERNAL_ERROR", "plan", "invalid_rename_selection")
    maps = selection.images
    sizes = (a.points, len(a.edges), len(a.squares))
    if (a.tag, b.tag) != ("raw", "raw") or sizes != (b.points, len(b.edges), len(b.squares)):
        raise Failure("INTERNAL_ERROR", "plan", "invalid_rename_selection")
    if any(sorted(m) != list(range(n)) for m, n in zip(maps, sizes, strict=True)) or not _matches(
        a, b, maps
    ):
        raise Failure("INTERNAL_ERROR", "plan", "invalid_rename_selection")
    inverse = tuple(tuple(m.index(i) for i in range(len(m))) for m in maps)

    def recursor(source: str, target: str, image: tuple[tuple[int, ...], ...]) -> str:
        methods = [f"{target}P{i}" for i in image[0]]
        methods += [f"(⟨i⟩ {target}E{i} i)" for i in image[1]]
        methods += [f"(⟨i j⟩ {target}S{i} i j)" for i in image[2]]
        return f"λ x. elim {source}Raw {{0}} (λ _. {target}Raw) {' '.join(methods)} x"

    def homotopy(role: str, first: str, second: str, diagram: Diagram) -> str:
        methods = [f"(⟨i⟩ {role}P{j})" for j in range(diagram.points)]
        methods += [f"(⟨j i⟩ {role}E{k} j)" for k in range(len(diagram.edges))]
        methods += [f"(⟨j k i⟩ {role}S{n} j k)" for n in range(len(diagram.squares))]
        return f"λ x. elim {role}Raw {{0}} (λ y. Path {role}Raw ({second} ({first} y)) y) {' '.join(methods)} x"

    expression = (
        f"let forward : RRaw → CRaw = {recursor('R', 'C', maps)} in "
        f"let backward : CRaw → RRaw = {recursor('C', 'R', inverse)} in "
        f"let eta : (x : RRaw) → Path RRaw (backward (forward x)) x = {homotopy('R', 'forward', 'backward', a)} in "
        f"let eps : (x : CRaw) → Path CRaw (forward (backward x)) x = {homotopy('C', 'backward', 'forward', b)} in "
        "record {f = forward; q = inverseToEquiv RRaw CRaw forward (record {inverse = backward; leftInverse = eta; rightInverse = eps}); h = ⟨i⟩ CMarks}"
    )
    return expression.encode("utf-8")


# Every template below emits one expression over the generated Goal environment (RRaw/CRaw,
# RObj/CObj, RM*/CM*, Marking, Witness) and the release library. Local helpers are typed lets.

_REFUTE = "λ w. "


def _lets(definitions: Sequence[str], body: str) -> str:
    return "".join(f"let {definition} in " for definition in definitions) + body


def _elim(role: str, motive: str, methods: Sequence[str], target: str, level: int = 0) -> str:
    return f"elim {role}Raw {{{level}}} ({motive}) {' '.join(methods)} {target}"


def _constant_methods(d: Diagram, values: Sequence[str]) -> list[str]:
    """Methods of a function that is constant on every connected component of the raw carrier."""
    methods = list(values)
    methods += [f"(⟨i⟩ {values[source]})" for source, _ in d.edges]
    for square in d.squares:
        side = square[0]
        methods.append(
            f"(⟨i j⟩ {values[side.index if side.kind == 'vertex' else d.edges[side.index][0]]})"
        )
    return methods


def _tree_paths(role: str, d: Diagram, wanted: Sequence[int]) -> tuple[list[str], list[int]]:
    """Lets {role}t{v} : setInc(root v) = setInc v along the canonical BFS forest, and the roots."""
    _, parents = _components(d)
    roots = list(range(d.points))
    depth = [0] * d.points
    for vertex in range(d.points):
        parent = parents[vertex]
        while parent is not None:
            roots[vertex] = parent[0]
            depth[vertex] += 1
            parent = parents[parent[0]]
    needed: set[int] = set()
    for vertex in wanted:
        current: int | None = vertex
        while current is not None and current not in needed:
            needed.add(current)
            parent = parents[current]
            current = None if parent is None else parent[0]
    q = f"{role}Obj"
    lets: list[str] = []
    for vertex in sorted(needed, key=lambda v: (depth[v], v)):
        root = f"(setInc {role}P{roots[vertex]})"
        kind = f"{role}t{vertex} : Path {q} {root} (setInc {role}P{vertex})"
        parent = parents[vertex]
        if parent is None:
            lets.append(f"{kind} = pathRefl {q} {root}")
            continue
        previous, edge, direction = parent
        start, end = d.edges[edge]
        segment = f"(⟨i⟩ setInc ({role}E{edge} i))"
        if direction == -1:
            segment = f"(pathInverse {q} (setInc {role}P{start}) (setInc {role}P{end}) {segment})"
        lets.append(
            f"{kind} = pathCompose {q} {root} (setInc {role}P{previous}) "
            f"(setInc {role}P{vertex}) {role}t{previous} {segment}"
        )
    return lets, roots


def _forest(role: str, d: Diagram) -> tuple[list[str], list[str], list[int]]:
    """Lets and raw-eliminator methods proving setInc(root x) = setInc x for every raw x."""
    lets, roots = _tree_paths(role, d, range(d.points))
    q = f"{role}Obj"
    for k, (start, end) in enumerate(d.edges):
        root = f"(setInc {role}P{roots[start]})"
        family = f"Path {q} {root} (setInc ({role}E{k} i))"
        lets.append(
            f"{role}e{k} : PathP (i. {family}) {role}t{start} {role}t{end} = pathpOverProps "
            f"(λ (i : 𝕀). {family}) (λ (i : 𝕀). setTruncIsSet {role}Raw {root} "
            f"(setInc ({role}E{k} i))) {role}t{start} {role}t{end}"
        )
    methods = [f"{role}t{v}" for v in range(d.points)] + [
        f"{role}e{k}" for k in range(len(d.edges))
    ]
    for n, square in enumerate(d.squares):
        first = square[0]
        corner = first.index if first.kind == "vertex" else d.edges[first.index][0]
        root = f"(setInc {role}P{roots[corner]})"
        point = f"(setInc ({role}S{n} i j))"
        family = f"Path {q} {root} {point}"

        def at(side: Side, coordinate: str, role: str = role) -> str:
            if side.kind == "vertex":
                return f"{role}t{side.index}"
            return f"({role}e{side.index} @ {coordinate})"

        left, right, bottom, top = square
        line = f"PathP (j. {family}) {at(bottom, 'i')} {at(top, 'i')}"
        is_prop = (
            f"pathpIsProp (λ (j : 𝕀). {family}) (λ (j : 𝕀). propIsSet ({family}) "
            f"(setTruncIsSet {role}Raw {root} {point})) {at(bottom, 'i')} {at(top, 'i')}"
        )
        methods.append(
            f"(⟨i j⟩ (pathpOverProps (λ (i : 𝕀). {line}) (λ (i : 𝕀). {is_prop}) "
            f"(⟨j⟩ {at(left, 'j')}) (⟨j⟩ {at(right, 'j')}) @ i) @ j)"
        )
    return lets, methods, roots


def _is_prop(role: str, d: Diagram) -> tuple[list[str], str]:
    """Lets ending in {role}ip : isProp {role}Obj for a contractible carrier, and its center."""
    name = f"{role}ip : isProp {role}Obj"
    q = f"{role}Obj"
    if d.tag == "prop":
        return [f"{name} = propTruncIsProp {role}Raw"], f"(propInc {role}P0)"
    if d.tag == "raw":
        inner = _elim(
            role, f"λ u. Path {q} {role}P0 u", [f"(pathRefl {q} {role}P0)"], "y"
        )  # single point, no cells
        outer = _elim(role, f"λ t. Path {q} t y", [f"({inner})"], "x")
        return [f"{name} = λ x y. {outer}"], f"{role}P0"
    lets, methods, roots = _forest(role, d)
    if any(roots):
        raise Failure("INTERNAL_ERROR", "plan", "carrier_not_connected")
    root = f"(setInc {role}P0)"
    motive = f"λ y. Path {q} {root} (setInc y)"
    lets.append(
        f"{role}c : (x : {role}Raw) → Path {q} {root} (setInc x) = "
        f"λ x. {_elim(role, motive, methods, 'x')}"
    )
    lets.append(
        f"{role}k : (z : {q}) → Path {q} {root} z = setTruncElim {role}Raw "
        f"(λ u. Path {q} {root} u) (λ u. propIsSet (Path {q} {root} u) "
        f"(setTruncIsSet {role}Raw {root} u)) {role}c"
    )
    lets.append(
        f"{name} = λ x y. pathCompose {q} x {root} y "
        f"(pathInverse {q} {root} x ({role}k x)) ({role}k y)"
    )
    return lets, root


def _marking(a: Diagram, set_c: str, vertex_path: Callable[[int], str]) -> tuple[list[str], str]:
    """Lets and term for h : Path (Marking CObj) (markPost RObj CObj forward RMarks) CMarks.

    set_c proves isSet CObj; vertex_path(slot) proves forward RM{slot} = CM{slot}.
    """
    if not a.marks:
        return [], "⟨u⟩ unit"
    slots = {(mark.dimension, mark.index): slot for slot, mark in enumerate(a.marks)}
    lets: list[str] = []
    for slot, mark in enumerate(a.marks):
        source, target = f"forward RM{slot}", f"CM{slot}"
        if mark.dimension == 0:
            lets.append(f"hm{slot} : Path CObj ({source}) {target} = {vertex_path(slot)}")
            continue
        if mark.dimension == 1:
            start, end = (f"(hm{slots[0, p]} @ u)" for p in a.edges[mark.index])
            family = f"Path CObj {start} {end}"
            prop = f"{set_c} {start} {end}"
            image = f"(⟨i⟩ forward (RM{slot} @ i))"
        else:

            def path(side: Side) -> str:
                if side.kind == "vertex":
                    return f"(pathRefl CObj (hm{slots[0, side.index]} @ u))"
                return f"(hm{slots[1, side.index]} @ u)"

            def ends(side: Side) -> tuple[str, str]:
                pair = (side.index,) * 2 if side.kind == "vertex" else a.edges[side.index]
                return f"(hm{slots[0, pair[0]]} @ u)", f"(hm{slots[0, pair[1]]} @ u)"

            left, right, bottom, top = a.squares[mark.index]
            arguments = " ".join(
                (*ends(bottom), *ends(top), *(path(s) for s in (bottom, top, left, right)))
            )
            family = f"SqT CObj {arguments}"
            prop = f"sqIsProp CObj {set_c} {arguments}"
            image = f"(⟨i j⟩ forward (RM{slot} @ i j))"
        lets.append(
            f"hm{slot} : PathP (u. {family}) {image} {target} = pathpOverProps "
            f"(λ (u : 𝕀). {family}) (λ (u : 𝕀). {prop}) {image} {target}"
        )
    fields = "; ".join(f"m{slot} = hm{slot} @ u" for slot in range(len(a.marks)))
    return lets, f"⟨u⟩ record {{{fields}}}"


def _contractible(a: Diagram, b: Diagram) -> str:
    """Positive witness between two contractible carriers (singleton and one-class finite)."""
    left, center_r = _is_prop("R", a)
    right, center_c = _is_prop("C", b)
    marking, h = _marking(a, "(propIsSet CObj Cip)", lambda s: f"Cip (forward RM{s}) CM{s}")
    return _lets(
        [*left, *right, f"forward : RObj → CObj = λ _. {center_c}", *marking],
        f"record {{f = forward; q = propPairEquiv RObj CObj Rip Cip {center_r} {center_c}; "
        f"h = {h}}}",
    )


def _nat(n: int) -> str:
    return "(natSucc " * n + "natZero" + ")" * n


def _fin(index: int) -> str:
    return "(some " * index + "none" + ")" * index


def _fin_cases(k: int, motive: Callable[[str], str], cases: Sequence[str], target: str) -> str:
    """Case analysis on Fin k = Option^k Empty; motive receives the value being eliminated."""

    def lift(term: str, depth: int) -> str:
        return "(some " * depth + term + ")" * depth

    def level(depth: int, value: str) -> str:
        if depth == k:
            return f"emptyElim0 ({motive(lift(value, depth))}) {value}"
        rest = "Empty"
        for _ in range(k - depth - 1):
            rest = f"(Option {rest})"
        return (
            f"elim Option {{0}} {rest} (λ t{depth}. {motive(lift(f't{depth}', depth))}) "
            f"({cases[depth]}) (λ y{depth}. {level(depth + 1, f'y{depth}')}) {value}"
        )

    return level(0, target)


def _class_data(role: str, d: Diagram) -> list[str]:
    """Lets ending in {role}cd : ClassData {role}Raw {role}n for a set-reflected carrier."""
    classes, _ = _components(d)
    k = max(classes) + 1
    lets, methods, roots = _forest(role, d)
    fin = f"(Fin {role}n)"
    q = f"{role}Obj"
    representatives = [f"{role}P{roots[classes.index(c)]}" for c in range(k)]
    values = _constant_methods(d, [_fin(c) for c in classes])
    lets += [
        f"{role}n : Nat = {_nat(k)}",
        f"{role}cls : {role}Raw → {fin} = λ x. {_elim(role, f'λ _. {fin}', values, 'x')}",
        f"{role}rep : {fin} → {role}Raw = λ i. "
        + _fin_cases(k, lambda _: f"{role}Raw", representatives, "i"),
        f"{role}cr : (i : {fin}) → Path {fin} ({role}cls ({role}rep i)) i = λ i. "
        + _fin_cases(
            k,
            lambda t: f"Path {fin} ({role}cls ({role}rep {t})) {t}",
            [f"pathRefl {fin} {_fin(c)}" for c in range(k)],
            "i",
        ),
    ]
    motive = f"λ y. Path {q} (setInc ({role}rep ({role}cls y))) (setInc y)"
    lets.append(
        f"{role}rc : (x : {role}Raw) → Path {q} (setInc ({role}rep ({role}cls x))) (setInc x) "
        f"= λ x. {_elim(role, motive, methods, 'x')}"
    )
    lets.append(
        f"{role}cd : ClassData {role}Raw {role}n = record {{cls = {role}cls; rep = {role}rep; "
        f"clsRep = {role}cr; repCls = {role}rc}}"
    )
    return lets


def _permutation(class_map: tuple[int, ...]) -> list[str]:
    """Lets ending in perm : Permutation (Fin Rn) given by the explicit class table."""
    k = len(class_map)
    fin = "(Fin Rn)"
    inverse = [class_map.index(c) for c in range(k)]
    lets = [
        f"{name} : {fin} → {fin} = λ i. "
        + _fin_cases(k, lambda _: fin, [_fin(c) for c in table], "i")
        for name, table in (("pfw", class_map), ("pbw", inverse))
    ]
    for name, first, second in (("pli", "pfw", "pbw"), ("pri", "pbw", "pfw")):
        lets.append(
            f"{name} : (i : {fin}) → Path {fin} ({second} ({first} i)) i = λ i. "
            + _fin_cases(
                k,
                lambda t, first=first, second=second: f"Path {fin} ({second} ({first} {t})) {t}",
                [f"pathRefl {fin} {_fin(c)}" for c in range(k)],
                "i",
            )
        )
    lets.append(
        f"perm : Permutation {fin} = record {{forward = pfw; backward = pbw; "
        "leftInverse = pli; rightInverse = pri}"
    )
    return lets


def _finite(a: Diagram, b: Diagram, selection: Selection) -> str:
    """The finite recipe: component classes of two reflected carriers, both polarities."""
    ac, bc = selection.classes
    k1, k2 = max(ac) + 1, max(bc) + 1
    if selection.polarity == "positive":
        if k1 == 1:
            return _contractible(a, b)
        # Two or more classes on both sides, hence both carriers are set reflections.
        equivalence = "markedClassEquivalence RRaw CRaw Rn Rcd Ccd perm"
        marked_points = {
            slot: mark.index for slot, mark in enumerate(b.marks) if mark.dimension == 0
        }
        marking, h = _marking(a, "(setTruncIsSet CRaw)", lambda s: f"Crc CP{marked_points[s]}")
        return _lets(
            [
                *_class_data("R", a),
                *_class_data("C", b),
                *_permutation(selection.class_map),
                f"eqv : Equivalence RObj CObj = {equivalence}",
                "forward : RObj → CObj = eqv.map",
                *marking,
            ],
            f"record {{f = forward; q = eqv.isEquivalence; h = {h}}}",
        )
    if selection.conflict is not None:
        return _conflict(a, b, selection)
    if a.tag == b.tag == "set":
        forward = ("w.f", "w.q")
        backward = (
            "(equivalenceInverse RObj CObj w.f w.q)",
            "(equivalenceSymmetric RObj CObj w.f w.q)",
        )
        large, small, (f, q), source, target = (
            ("R", "C", forward, "RObj", "CObj") if k1 > k2 else ("C", "R", backward, "CObj", "RObj")
        )
        return _lets(
            [*_class_data("R", a), *_class_data("C", b)],
            f"{_REFUTE}classInjectionNotLarger {large}Raw {small}Raw {large}n {small}n "
            f"{large}cd {small}cd unit {f} (equivalenceInjective {source} {target} {f} {q})",
        )
    return _set_against_prop(a, b)


def _indicator(role: str, d: Diagram, marked: int) -> str:
    """g : {role}Obj → Fin 2 taking none exactly on the class of the given point."""
    classes, _ = _components(d)
    values = _constant_methods(
        d, ["none" if c == classes[marked] else "(some none)" for c in classes]
    )
    return (
        f"g : {role}Obj → Fin nat2 = setTruncRec {role}Raw (Fin nat2) (finIsSet nat2) "
        f"(λ x. {_elim(role, 'λ _. Fin nat2', values, 'x')})"
    )


def _set_against_prop(a: Diagram, b: Diagram) -> str:
    """A set reflection with two classes is not equivalent to a proposition."""
    if (a.tag, b.tag) == ("set", "prop"):
        role, other, d = "R", "C", a
        f, q = "w.f", "w.q"
    elif (a.tag, b.tag) == ("prop", "set"):
        role, other, d = "C", "R", b
        f = "(equivalenceInverse RObj CObj w.f w.q)"
        q = "(equivalenceSymmetric RObj CObj w.f w.q)"
    else:
        raise Failure("INTERNAL_ERROR", "plan", "invalid_finite_selection")
    classes, _ = _components(d)
    x, y = f"(setInc {role}P{classes.index(0)})", f"(setInc {role}P{classes.index(1)})"
    same = f"propTruncIsProp {other}Raw ({f} {x}) ({f} {y})"
    path = f"equivalenceInjective {role}Obj {other}Obj {f} {q} {x} {y} ({same})"
    return _lets(
        [_indicator(role, d, classes.index(0))],
        f"{_REFUTE}finFirstNotNext nat1 (finFirst natZero) "
        f"(pathApply {role}Obj (Fin nat2) g {x} {y} ({path}))",
    )


def _conflict(a: Diagram, b: Diagram, selection: Selection) -> str:
    """Two public points identified on exactly one side."""
    if selection.conflict is None or a.tag != "set" or b.tag != "set":
        raise Failure("INTERNAL_ERROR", "plan", "invalid_finite_selection")
    slots = {mark.name: slot for slot, mark in enumerate(a.marks) if mark.dimension == 0}
    x, y = (slots[name] for name in selection.conflict)
    ix, iy = a.marks[x].index, a.marks[y].index
    jx, jy = b.marks[x].index, b.marks[y].index
    same_in_reference = selection.classes[0][ix] == selection.classes[0][iy]
    role, d, p, q_ = ("R", a, ix, iy) if same_in_reference else ("C", b, jx, jy)
    lets, roots = _tree_paths(role, d, (p, q_))
    root = f"(setInc {role}P{roots[p]})"
    px, py = f"(setInc {role}P{p})", f"(setInc {role}P{q_})"
    joined = (
        f"pathCompose {role}Obj {px} {root} {py} "
        f"(pathInverse {role}Obj {root} {px} {role}t{p}) {role}t{q_}"
    )
    lets.append(f"joined : Path {role}Obj {px} {py} = {joined}")
    hx, hy = (f"(⟨u⟩ (w.h @ u).m{slot})" for slot in (x, y))
    fx, fy = f"(w.f RM{x})", f"(w.f RM{y})"
    if same_in_reference:
        lets.append(_indicator("C", b, jx))
        apart = (
            f"pathCompose CObj CM{x} {fx} CM{y} (pathInverse CObj {fx} CM{x} {hx}) "
            f"(pathCompose CObj {fx} {fy} CM{y} "
            f"(pathApply RObj CObj w.f RM{x} RM{y} joined) {hy})"
        )
        final = f"pathApply CObj (Fin nat2) g CM{x} CM{y} ({apart})"
    else:
        lets.append(_indicator("R", a, ix))
        images = (
            f"pathCompose CObj {fx} CM{x} {fy} {hx} (pathCompose CObj CM{x} CM{y} {fy} "
            f"joined (pathInverse CObj {fy} CM{y} {hy}))"
        )
        apart = f"equivalenceInjective RObj CObj w.f w.q RM{x} RM{y} ({images})"
        final = f"pathApply RObj (Fin nat2) g RM{x} RM{y} ({apart})"
    # The lets may mention w, so the binder comes first.
    return _REFUTE + _lets(lets, f"finFirstNotNext nat1 (finFirst natZero) ({final})")


def _monodromy(role: str, permutations_by_edge: Sequence[str], size: str) -> str:
    """Family over a one-point raw carrier sending edge k to the univalence path of a permutation."""
    methods = [f"(Fin {size})"] + [
        f"(⟨k⟩ uaPerm (Fin {size}) {name} @ k)" for name in permutations_by_edge
    ]
    motive = "λ _. Type 0"
    return f"fam : {role}Raw → Type 0 = λ x. {_elim(role, motive, methods, 'x', 1)}"


def _circle_moves(role: str) -> list[str]:
    loop = f"(⟨i⟩ {role}E0 i)"
    moved = f"(pathTransport {role}Raw fam {role}P0 {role}P0 {loop} f2a)"
    return [
        _monodromy(role, ["swap2"], "nat2"),
        f"moves : Path (Fin nat2) {moved} f2a → Empty = λ h. fin2Moves {moved} (⟨u⟩ f2b) h",
    ]


def _circle_set(a: Diagram, b: Diagram) -> str:
    """A raw circle is not a set, a reflection is."""
    raw_is_reference = _circle(a) and b.tag != "raw"
    role, other, reflected = ("R", "C", b) if raw_is_reference else ("C", "R", a)
    other_set = (
        f"setTruncIsSet {other}Raw"
        if reflected.tag == "set"
        else f"propIsSet {other}Obj (propTruncIsProp {other}Raw)"
    )
    f, q = (
        ("w.f", "w.q")
        if raw_is_reference
        else (
            "(equivalenceInverse RObj CObj w.f w.q)",
            "(equivalenceSymmetric RObj CObj w.f w.q)",
        )
    )
    return _lets(
        _circle_moves(role),
        f"{_REFUTE}loopNotSet {role}Raw {role}P0 (⟨i⟩ {role}E0 i) fam f2a moves "
        f"(setInvariantUnderEquivalence {role}Obj {other}Obj {f} {q} ({other_set}))",
    )


def _circle_sphere(a: Diagram) -> str:
    """Loops of the sphere are set-trivial everywhere; the circle loop is not."""
    circle, sphere = ("R", "C") if _circle(a) else ("C", "R")
    f, q = (
        ("w.f", "w.q")
        if circle == "R"
        else (
            "(equivalenceInverse RObj CObj w.f w.q)",
            "(equivalenceSymmetric RObj CObj w.f w.q)",
        )
    )
    s, base = f"{sphere}Raw", f"{sphere}P0"
    face = f"(⟨i j⟩ {sphere}S0 i j)"
    lets = _circle_moves(circle)
    for name, wrap, inc, is_set in (
        (
            "conn",
            "PropTrunc",
            "propInc",
            f"λ t. propIsSet (PropTrunc (Path {s} {base} t)) (propTruncIsProp (Path {s} {base} t))",
        ),
        ("sec", "SetTrunc", "setInc", f"λ t. setTruncIsSet (Path {s} {base} t)"),
    ):
        family = f"λ t. {wrap} (Path {s} {base} t)"
        start = f"({inc} (pathRefl {s} {base}))"
        filler = f"(squareLemmaSets {s} {base} {face} ({family}) ({is_set}) {start})"
        lets.append(
            f"{name} : (y : {s}) → {wrap} (Path {s} {base} y) = "
            f"λ y. {_elim(sphere, family, [start, filler], 'y')}"
        )
    trivial = f"(loopsTrivialAtEveryPoint {s} {base} sec (⟨u⟩ setInc (pathRefl {s} {base})) conn)"
    return _lets(
        lets,
        f"{_REFUTE}loopSetTrivialNoEquiv {circle}Raw {circle}P0 (⟨i⟩ {circle}E0 i) fam "
        f"(finIsSet nat2) f2a moves {s} {trivial} {f} {q}",
    )


def _torus(a: Diagram, b: Diagram) -> str:
    """The torus face commutes the images of the two loops; the bouquet loops do not commute."""
    torus_is_reference = bool(a.squares)
    torus, bouquet = ("R", "C") if torus_is_reference else ("C", "R")
    td, bd = (a, b) if torus_is_reference else (b, a)
    square = td.squares[0]
    alpha, beta = square[2].index, square[0].index
    vertex = next(i for i, m in enumerate(a.marks) if m.dimension == 0)
    loops = {m.index: i for i, m in enumerate(td.marks) if m.dimension == 1}
    slot_a, slot_b = loops[alpha], loops[beta]
    image_a, image_b = bd.marks[slot_a].index, bd.marks[slot_b].index

    def pair(role: str, first: int, second: int) -> str:
        return f"record {{x = {role}P0; u = ⟨i⟩ {role}E{first} i; v = ⟨i⟩ {role}E{second} i}}"

    fields = (
        f"⟨u⟩ record {{x = (w.h @ u).m{vertex}; u = (w.h @ u).m{slot_a}; v = (w.h @ u).m{slot_b}}}"
    )
    tm = f"tm : PairMarks {torus}Raw = {pair(torus, alpha, beta)}"
    bm = f"bm : PairMarks {bouquet}Raw = {pair(bouquet, image_a, image_b)}"
    mapped = f"Path (PairMarks {bouquet}Raw) (pairMarksMap {torus}Raw {bouquet}Raw g tm) bm"
    if torus_is_reference:
        transported = ["g : RRaw → CRaw = w.f", tm, bm, f"hp : {mapped} = {fields}"]
    else:
        transported = [
            "inv : InverseData RObj CObj w.f = equivalenceInverseData RObj CObj w.f w.q",
            "g : CRaw → RRaw = inv.inverse",
            tm,
            bm,
            f"hf : Path (PairMarks CRaw) (pairMarksMap RRaw CRaw w.f bm) tm = {fields}",
            f"hp : {mapped} = markedInverse pairMarkingKit RRaw CRaw w.f inv bm tm hf",
        ]
    c = f"{bouquet}Raw"
    x = f"(g {torus}P0)"
    ga, gb = f"(⟨i⟩ g ({torus}E{alpha} i))", f"(⟨i⟩ g ({torus}E{beta} i))"
    la, lb = f"(⟨i⟩ {bouquet}E{image_a} i)", f"(⟨i⟩ {bouquet}E{image_b} i)"
    commute = (
        f"conjugateCommutation {c} {x} {bouquet}P0 (⟨i⟩ (hp @ i).x) {ga} {gb} {la} {lb} "
        f"(⟨i⟩ (hp @ i).u) (⟨i⟩ (hp @ i).v) "
        f"(squareCommutes {c} {x} {ga} {gb} (⟨i j⟩ g ({torus}S0 i j)))"
    )
    swaps = ["swap3a", "swap3a"]
    swaps[image_b] = "swap3b"
    return _REFUTE + _lets(
        [_monodromy(bouquet, swaps, "nat3"), *transported],
        f"loopsNoCommuteFromTransports {c} {bouquet}P0 {la} {lb} fam f3a fin3TwoNotOne ({commute})",
    )
