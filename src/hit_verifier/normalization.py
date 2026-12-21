# BEGIN FUNCTION INDEX
# hit_verifier.normalization.normalize_presentation(syntax: Syntax) -> Diagram | Resolve every reference and check corners without collapsing repeated cells.
# hit_verifier.normalization.normalize_presentation.<locals>.resolve(name: str, dimension: int, offset: int) -> int | Undocumented
# hit_verifier.normalization.normalize_presentation.<locals>.endpoints(side: Side) -> tuple[int, int] | Undocumented
# hit_verifier.normalization.render_normal_form(diagram: Diagram) -> bytes | Produce round-trippable DSL using indexed private names and stable public names.
# hit_verifier.normalization.render_normal_form.<locals>.side_name(side: Side) -> str | Undocumented
# END FUNCTION INDEX
"""Resolve names and incidence in finite presentations."""

from .candidate import render_candidate
from .types import Declaration, Diagram, Failure, Mark, Side, Syntax


def normalize_presentation(syntax: Syntax) -> Diagram:
    """Resolve every reference and check corners without collapsing repeated cells."""
    arities = {"point": 0, "edge": 2, "square": 4, "export": 1}
    if (
        type(syntax) is not Syntax
        or syntax.tag not in ("raw", "prop", "set")
        or type(syntax.declarations) is not tuple
    ):
        raise Failure("INTERNAL_ERROR", "bind", "invalid_syntax_record")
    for declaration in syntax.declarations:
        if (
            type(declaration) is not Declaration
            or declaration.kind not in arities
            or type(declaration.name) is not str
            or type(declaration.arguments) is not tuple
            or len(declaration.arguments) != arities[declaration.kind]
            or any(type(argument) is not str for argument in declaration.arguments)
            or type(declaration.offset) is not int
            or declaration.offset < 0
        ):
            raise Failure("INTERNAL_ERROR", "bind", "invalid_syntax_record")
    cells: dict[str, tuple[int, int]] = {}
    declarations: list[list[Declaration]] = [[], [], []]
    exports: list[Declaration] = []
    public: set[str] = set()
    kinds = {"point": 0, "edge": 1, "square": 2}
    counts = [0, 0, 0, 0]
    for declaration in syntax.declarations:
        dimension = 3 if declaration.kind == "export" else kinds[declaration.kind]
        counts[dimension] += 1
    if any(count > limit for count, limit in zip(counts[:3], (64, 128, 64), strict=True)):
        raise Failure("UNSUPPORTED", "bind", "shape_limit")
    if counts[3] > 256:
        raise Failure("UNSUPPORTED", "bind", "export_limit")
    for declaration in syntax.declarations:
        if declaration.kind == "export":
            if declaration.name in public:
                raise Failure("INVALID_TYPE", "bind", f"duplicate_offset_{declaration.offset}")
            public.add(declaration.name)
            exports.append(declaration)
            if len(exports) > 256:
                raise Failure("UNSUPPORTED", "bind", "export_limit")
        else:
            if declaration.name in cells:
                raise Failure("INVALID_TYPE", "bind", f"duplicate_offset_{declaration.offset}")
            dimension = kinds[declaration.kind]
            cells[declaration.name] = (dimension, len(declarations[dimension]))
            declarations[dimension].append(declaration)
            if len(declarations[dimension]) > (64, 128, 64)[dimension]:
                raise Failure("UNSUPPORTED", "bind", "shape_limit")
    if not declarations[0]:
        raise Failure("INVALID_TYPE", "bind", "missing_point")

    def resolve(name: str, dimension: int, offset: int) -> int:
        value = cells.get(name)
        if value is None or value[0] != dimension:
            raise Failure("INVALID_TYPE", "bind", f"reference_offset_{offset}")
        return value[1]

    edges = tuple(
        (resolve(d.arguments[0], 0, d.offset), resolve(d.arguments[1], 0, d.offset))
        for d in declarations[1]
    )
    squares: list[tuple[Side, Side, Side, Side]] = []
    for declaration in declarations[2]:
        sides: list[Side] = []
        for name in declaration.arguments:
            if name.startswith("id(") and name.endswith(")"):
                sides.append(Side("vertex", resolve(name[3:-1], 0, declaration.offset)))
            else:
                sides.append(Side("edge", resolve(name, 1, declaration.offset)))
        left, right, bottom, top = sides

        def endpoints(side: Side) -> tuple[int, int]:
            return (side.index, side.index) if side.kind == "vertex" else edges[side.index]

        le, ri, bo, to = map(endpoints, (left, right, bottom, top))
        if (le[0], le[1], ri[0], ri[1]) != (bo[0], to[0], bo[1], to[1]):
            raise Failure("INVALID_TYPE", "bind", f"corners_offset_{declaration.offset}")
        squares.append((left, right, bottom, top))
    marks: list[Mark] = []
    for declaration in exports:
        value = cells.get(declaration.arguments[0])
        if value is None:
            raise Failure("INVALID_TYPE", "bind", f"reference_offset_{declaration.offset}")
        dimension, index = value
        if dimension == 0:
            marks.append(Mark(declaration.name, 0, index))
        elif dimension == 1:
            marks.append(Mark(declaration.name, 1, index))
        else:
            marks.append(Mark(declaration.name, 2, index))
    marks.sort(key=lambda mark: (mark.dimension, mark.name))
    return Diagram(syntax.tag, len(declarations[0]), edges, tuple(squares), tuple(marks))


def render_normal_form(diagram: Diagram) -> bytes:
    """Produce round-trippable DSL using indexed private names and stable public names."""
    declarations = [Declaration("point", f"p{i}", (), 0) for i in range(diagram.points)]
    declarations.extend(
        Declaration("edge", f"e{i}", (f"p{a}", f"p{b}"), 0)
        for i, (a, b) in enumerate(diagram.edges)
    )

    def side_name(side: Side) -> str:
        return f"id(p{side.index})" if side.kind == "vertex" else f"e{side.index}"

    declarations.extend(
        Declaration("square", f"s{i}", tuple(map(side_name, sides)), 0)
        for i, sides in enumerate(diagram.squares)
    )
    prefixes = ("p", "e", "s")
    declarations.extend(
        Declaration("export", mark.name, (f"{prefixes[mark.dimension]}{mark.index}",), 0)
        for mark in sorted(diagram.marks, key=lambda mark: (mark.dimension, mark.name))
    )
    return render_candidate(Syntax(diagram.tag, tuple(declarations)))
