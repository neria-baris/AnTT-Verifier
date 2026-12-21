# BEGIN FUNCTION INDEX
# hit_verifier.proofs._components(d: Diagram) -> tuple[tuple[int, ...], tuple[tuple[int, int, int] | None, ...]] | Undocumented
# hit_verifier.proofs._matches(a: Diagram, b: Diagram, maps: tuple[tuple[int, ...], ...]) -> bool | Undocumented
# hit_verifier.proofs._circle(d: Diagram) -> bool | Undocumented
# hit_verifier.proofs._torus_pair(a: Diagram, b: Diagram) -> bool | Undocumented
# hit_verifier.proofs.select_recipe(problem: Problem) -> Selection | None | Select the first eligible recipe without generating proof text.
# hit_verifier.proofs.select_recipe.<locals>.sphere(d: Diagram) -> bool | Undocumented
# hit_verifier.proofs.propose_certificate(problem: Problem) -> Proposal | None | Fail closed when the selected recipe has no checked proof template.
# hit_verifier.proofs.render_rename_diagnostic(problem: Problem, selection: Selection) -> bytes | Render an unqualified rename expression for kernel experiments only.
# hit_verifier.proofs.render_rename_diagnostic.<locals>.recursor(source: str, target: str, image: tuple[tuple[int, ...], ...]) -> str | Undocumented
# hit_verifier.proofs.render_rename_diagnostic.<locals>.homotopy(role: str, first: str, second: str, diagram: Diagram) -> str | Undocumented
# hit_verifier.proofs.render_singleton_diagnostic(problem: Problem, selection: Selection) -> bytes | Render a singleton witness using checked reflection elimination lemmas.
# hit_verifier.proofs.render_singleton_diagnostic.<locals>.contraction(role: str, diagram: Diagram) -> str | Undocumented
# hit_verifier.proofs.render_singleton_diagnostic.<locals>.center(role: str, diagram: Diagram) -> str | Undocumented
# hit_verifier.proofs.render_unmarked_prop_diagnostic(problem: Problem, selection: Selection) -> bytes | Render a finite proof for two unmarked propositional reflections.
# hit_verifier.proofs.render_circle_set_diagnostic(problem: Problem, selection: Selection) -> bytes | Render a circle/set contradiction using the checked circle retract.
# hit_verifier.proofs.render_component_map_diagnostic(diagram: Diagram, role: str) -> bytes | Render the canonical reflected-set-to-finite class map for experiments.
# hit_verifier.proofs.render_component_map_diagnostic.<locals>.nat(n: int) -> str | Undocumented
# hit_verifier.proofs.render_component_map_diagnostic.<locals>.value(index: int) -> str | Undocumented
# hit_verifier.proofs.render_finite_prop_cardinality_diagnostic(problem: Problem, selection: Selection) -> bytes | Refute an equivalence from a disconnected set to a propositional reflection.
# hit_verifier.proofs.render_finite_prop_cardinality_diagnostic.<locals>.nat(n: int) -> str | Undocumented
# hit_verifier.proofs.render_connected_finite_diagnostic(problem: Problem, selection: Selection) -> bytes | Render unmarked connected reflected equivalences without square cells.
# hit_verifier.proofs.render_connected_finite_diagnostic.<locals>.contraction(d: Diagram, role: str) -> str | Undocumented
# hit_verifier.proofs.render_connected_finite_diagnostic.<locals>.contraction.<locals>.path_to(vertex: int) -> str | Undocumented
# hit_verifier.proofs.render_connected_finite_diagnostic.<locals>.center(d: Diagram, role: str) -> str | Undocumented
# END FUNCTION INDEX
"""Untrusted deterministic recipe diagnostics, not proof certificates."""

from collections import deque
from dataclasses import dataclass
from itertools import permutations

from .types import Diagram, Failure, Polarity, Problem, Proposal, Recipe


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
    """Fail closed when the selected recipe has no checked proof template."""
    selection = select_recipe(problem)
    if selection is None:
        return None
    if selection.recipe == "rename":
        return Proposal("rename", "positive", render_rename_diagnostic(problem, selection))
    if (
        selection.recipe == "finite"
        and selection.polarity == "positive"
        and problem.spec.reference.tag == problem.candidate.tag == "prop"
        and not problem.spec.reference.marks
        and not problem.candidate.marks
    ):
        return Proposal("finite", "positive", render_unmarked_prop_diagnostic(problem, selection))
    if (
        selection.recipe == "finite"
        and selection.polarity == "negative"
        and selection.conflict is None
        and {problem.spec.reference.tag, problem.candidate.tag} == {"set", "prop"}
    ):
        return Proposal(
            "finite", "negative", render_finite_prop_cardinality_diagnostic(problem, selection)
        )
    if selection.recipe == "circle-set":
        return Proposal("circle-set", "negative", render_circle_set_diagnostic(problem, selection))
    if selection.recipe == "singleton":
        return Proposal("singleton", "positive", render_singleton_diagnostic(problem, selection))
    raise Failure("INTERNAL_ERROR", "plan", "missing_checked_template")


def render_rename_diagnostic(problem: Problem, selection: Selection) -> bytes:
    """Render an unqualified rename expression for kernel experiments only.

    The expression uses the development inverseToEquiv theorem; qualification
    and independent auditing remain the responsibility of downstream gates.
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


def render_singleton_diagnostic(problem: Problem, selection: Selection) -> bytes:
    """Render a singleton witness using checked reflection elimination lemmas."""
    a, b = problem.spec.reference, problem.candidate
    if selection.recipe != "singleton" or not all(
        d.points == 1 and not d.edges and not d.squares for d in (a, b)
    ):
        raise Failure("INTERNAL_ERROR", "plan", "invalid_singleton_selection")

    def contraction(role: str, diagram: Diagram) -> str:
        raw = f"(λ x. elim {role}Raw {{0}} (λ y. Path {role}Raw {role}P0 y) (⟨i⟩ {role}P0) x)"
        if diagram.tag == "raw":
            return raw
        if diagram.tag == "prop":
            return f"(λ x. truncIsProp {role}Raw (propInc {role}P0) x)"
        return (
            f"(λ x. elimSet {role}Raw (λ y. Path {role}Obj (setInc {role}P0) y) "
            f"(λ y. propIsSet (Path {role}Obj (setInc {role}P0) y) "
            f"(setTruncIsSet {role}Raw (setInc {role}P0) y)) "
            f"(λ z. pathApply {role}Raw {role}Obj (λ w. setInc w) {role}P0 z (elim {role}Raw {{0}} (λ y. Path {role}Raw {role}P0 y) (⟨i⟩ {role}P0) z)) x)"
        )

    def center(role: str, diagram: Diagram) -> str:
        return {"raw": f"{role}P0", "prop": f"(propInc {role}P0)", "set": f"(setInc {role}P0)"}[
            diagram.tag
        ]

    return (
        f"let forward : RObj → CObj = λ _. {center('C', b)} in "
        f"let backward : CObj → RObj = λ _. {center('R', a)} in "
        f"let eta : (x : RObj) → Path RObj (backward (forward x)) x = {contraction('R', a)} in "
        f"let eps : (x : CObj) → Path CObj (forward (backward x)) x = {contraction('C', b)} in "
        "record {f = forward; q = inverseToEquiv RObj CObj forward (record {inverse = backward; leftInverse = eta; rightInverse = eps}); h = ⟨i⟩ CMarks}"
    ).encode()


def render_unmarked_prop_diagnostic(problem: Problem, selection: Selection) -> bytes:
    """Render a finite proof for two unmarked propositional reflections."""
    a, b = problem.spec.reference, problem.candidate
    if (
        selection.recipe != "finite"
        or selection.polarity != "positive"
        or a.tag != "prop"
        or b.tag != "prop"
        or a.marks
        or b.marks
    ):
        raise Failure("INTERNAL_ERROR", "plan", "invalid_prop_selection")
    return (
        "let forward : RObj → CObj = λ _. propInc CP0 in "
        "let backward : CObj → RObj = λ _. propInc RP0 in "
        "let eta : (x : RObj) → Path RObj (backward (forward x)) x = λ x. truncIsProp RRaw (propInc RP0) x in "
        "let eps : (x : CObj) → Path CObj (forward (backward x)) x = λ x. truncIsProp CRaw (propInc CP0) x in "
        "record {f = forward; q = inverseToEquiv RObj CObj forward (record {inverse = backward; leftInverse = eta; rightInverse = eps}); h = ⟨i⟩ unit}"
    ).encode()


def render_circle_set_diagnostic(problem: Problem, selection: Selection) -> bytes:
    """Render a circle/set contradiction using the checked circle retract."""
    a, b = problem.spec.reference, problem.candidate
    if selection.recipe != "circle-set" or not (
        (_circle(a) and b.tag != "raw") or (_circle(b) and a.tag != "raw")
    ):
        raise Failure("INTERNAL_ERROR", "plan", "invalid_circle_set_selection")
    raw_is_left = _circle(a)
    role, reflected_role = ("R", "C") if raw_is_left else ("C", "R")
    reflected = b if raw_is_left else a
    set_proof = (
        f"setTruncIsSet {reflected_role}Raw"
        if reflected.tag == "set"
        else f"propIsSet {reflected_role}Obj (truncIsProp {reflected_role}Raw)"
    )
    transfer = "equivReflectsSet" if raw_is_left else "equivPreservesSet"
    return (
        f"let toRaw : S¹ → {role}Obj = λ x. elim S¹ {{0}} (λ _. {role}Obj) {role}P0 (⟨i⟩ {role}E0 i) x in "
        f"let toCircle : {role}Obj → S¹ = λ x. elim {role}Raw {{0}} (λ _. S¹) base (⟨i⟩ loop i) x in "
        f"let eta : (x : S¹) → Path S¹ (toCircle (toRaw x)) x = λ x. elim S¹ {{0}} (λ y. Path S¹ (toCircle (toRaw y)) y) (⟨i⟩ base) (⟨j i⟩ loop j) x in "
        f"λ w. circleNotSet (retractReflectsSet S¹ {role}Obj toRaw toCircle eta ({transfer} RObj CObj w.f w.q ({set_proof})))"
    ).encode()


def render_component_map_diagnostic(diagram: Diagram, role: str) -> bytes:
    """Render the canonical reflected-set-to-finite class map for experiments."""
    if role not in ("R", "C") or diagram.tag != "set":
        raise Failure("INTERNAL_ERROR", "plan", "invalid_component_map")
    classes, _ = _components(diagram)
    count = max(classes) + 1

    def nat(n: int) -> str:
        value = "natZero"
        for _ in range(n):
            value = f"(natSucc {value})"
        return value

    def value(index: int) -> str:
        result = f"(finFirst {nat(count - index - 1)})"
        for tail in range(count - index, count):
            result = f"(finNext {nat(tail)} {result})"
        return result

    methods = [value(c) for c in classes]
    methods += [f"(⟨i⟩ {value(classes[x])})" for x, _ in diagram.edges]
    for square in diagram.squares:
        side = square[0]
        vertex = side.index if side.kind == "vertex" else diagram.edges[side.index][0]
        methods.append(f"(⟨i j⟩ {value(classes[vertex])})")
    fin = f"(Fin {nat(count)})"
    raw_map = f"(λ x. elim {role}Raw {{0}} (λ _. {fin}) {' '.join(methods)} x)"
    return f"recSet {role}Raw {fin} (finIsSet {nat(count)}) {raw_map}".encode()


def render_finite_prop_cardinality_diagnostic(problem: Problem, selection: Selection) -> bytes:
    """Refute an equivalence from a disconnected set to a propositional reflection."""
    a, b = problem.spec.reference, problem.candidate
    if (
        selection.recipe != "finite"
        or selection.polarity != "negative"
        or selection.conflict is not None
    ):
        raise Failure("INTERNAL_ERROR", "plan", "invalid_finite_prop_selection")
    if a.tag == "set" and b.tag == "prop":
        diagram, role, other, reverse = a, "R", "C", False
    elif b.tag == "set" and a.tag == "prop":
        diagram, role, other, reverse = b, "C", "R", True
    else:
        raise Failure("INTERNAL_ERROR", "plan", "invalid_finite_prop_selection")
    classes, _ = _components(diagram)
    count = max(classes) + 1
    if count < 2:
        raise Failure("INTERNAL_ERROR", "plan", "invalid_finite_prop_selection")

    def nat(n: int) -> str:
        result = "natZero"
        for _ in range(n):
            result = f"(natSucc {result})"
        return result

    n = nat(count)
    x, y = classes.index(0), classes.index(1)
    f = "w.f" if not reverse else "((equivInverseData RObj CObj w.f w.q).inverse)"
    eq = "w.q" if not reverse else "(equivSymmetry RObj CObj w.f w.q)"
    source = render_component_map_diagnostic(diagram, role).decode()
    return (
        f"let classify : {role}Obj → Fin {n} = {source} in "
        f"λ w. noInjectionIntoProp {role}Obj {other}Obj (truncIsProp {other}Raw) "
        f"(setInc {role}P{x}) (setInc {role}P{y}) "
        f"(λ p. finFirstNotNext {nat(count - 1)} (finFirst {nat(count - 2)}) "
        f"(pathApply {role}Obj (Fin {n}) classify (setInc {role}P{x}) (setInc {role}P{y}) p)) "
        f"{f} (equivIsInjective {role}Obj {other}Obj {f} {eq})"
    ).encode()


def render_connected_finite_diagnostic(problem: Problem, selection: Selection) -> bytes:
    """Render unmarked connected reflected equivalences without square cells."""
    a, b = problem.spec.reference, problem.candidate
    if (
        selection.recipe != "finite"
        or selection.polarity != "positive"
        or a.marks
        or b.marks
        or a.squares
        or b.squares
    ):
        raise Failure("INTERNAL_ERROR", "plan", "invalid_connected_selection")
    if any(max(_components(d)[0]) != 0 for d in (a, b)):
        raise Failure("INTERNAL_ERROR", "plan", "invalid_connected_selection")

    def contraction(d: Diagram, role: str) -> str:
        if d.tag == "prop":
            return f"λ x. truncIsProp {role}Raw (propInc {role}P0) x"
        if d.tag != "set":
            raise Failure("INTERNAL_ERROR", "plan", "invalid_connected_selection")
        _, parents = _components(d)
        paths: list[str | None] = [None] * d.points
        paths[0] = f"(pathRefl {role}Obj (setInc {role}P0))"

        def path_to(vertex: int) -> str:
            cached = paths[vertex]
            if cached is not None:
                return cached
            parent = parents[vertex]
            if parent is None:
                raise Failure("INTERNAL_ERROR", "plan", "invalid_connected_tree")
            previous, edge, direction = parent
            start, end = d.edges[edge]
            segment = f"(⟨i⟩ setInc ({role}E{edge} i))"
            if direction == -1:
                segment = f"(pathInverse {role}Obj (setInc {role}P{start}) (setInc {role}P{end}) {segment})"
            result = f"(pathCompose {role}Obj (setInc {role}P0) (setInc {role}P{previous}) (setInc {role}P{vertex}) {path_to(previous)} {segment})"
            paths[vertex] = result
            return result

        methods = [path_to(vertex) for vertex in range(d.points)]
        for edge, (start, end) in enumerate(d.edges):
            family = f"(λ (i : 𝕀). Path {role}Obj (setInc {role}P0) (setInc ({role}E{edge} i)))"
            prop = (
                f"(λ (i : 𝕀). setTruncIsSet {role}Raw (setInc {role}P0) (setInc ({role}E{edge} i)))"
            )
            methods.append(f"(pathp-over-props {family} {prop} {path_to(start)} {path_to(end)})")
        point_method = f"(λ z. elim {role}Raw {{0}} (λ y. Path {role}Obj (setInc {role}P0) (setInc y)) {' '.join(methods)} z)"
        return (
            f"λ x. elimSet {role}Raw (λ y. Path {role}Obj (setInc {role}P0) y) "
            f"(λ y. propIsSet (Path {role}Obj (setInc {role}P0) y) (setTruncIsSet {role}Raw (setInc {role}P0) y)) {point_method} x"
        )

    def center(d: Diagram, role: str) -> str:
        return f"({'propInc' if d.tag == 'prop' else 'setInc'} {role}P0)"

    return (
        f"let forward : RObj → CObj = λ _. {center(b, 'C')} in "
        f"let backward : CObj → RObj = λ _. {center(a, 'R')} in "
        f"let eta : (x : RObj) → Path RObj (backward (forward x)) x = {contraction(a, 'R')} in "
        f"let eps : (x : CObj) → Path CObj (forward (backward x)) x = {contraction(b, 'C')} in "
        "record {f = forward; q = inverseToEquiv RObj CObj forward (record {inverse = backward; leftInverse = eta; rightInverse = eps}); h = ⟨i⟩ unit}"
    ).encode()
