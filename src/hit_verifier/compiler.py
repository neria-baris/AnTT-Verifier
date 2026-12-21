# BEGIN FUNCTION INDEX
# hit_verifier.compiler.compile_carrier(diagram: Diagram, role: Literal['R', 'C']) -> bytes | Emit a closed raw carrier, its chosen reflection and its concrete exported cells.
# hit_verifier.compiler.compile_carrier.<locals>.side_term(side: Side, coordinate: str) -> str | Undocumented
# hit_verifier.compiler.compile_carrier.<locals>.endpoints(side: Side) -> tuple[int, int] | Undocumented
# hit_verifier.compiler.compile_carrier.<locals>.include(term: str, *, argument: bool=False) -> str | Apply the reflection's inclusion, keeping function arguments explicit.
# hit_verifier.compiler.compile_carrier.<locals>.term(side: Side, coordinate: str) -> str | Undocumented
# hit_verifier.compiler.audit_carrier(diagram: Diagram, role: Literal['R', 'C'], source: bytes) -> None | Independently decode generated declarations and check their full incidence table.
# hit_verifier.compiler.audit_carrier.<locals>.read(pattern: str) -> re.Match[str] | Undocumented
# hit_verifier.compiler.audit_carrier.<locals>.side(token: str, coordinate: str) -> Side | Undocumented
# hit_verifier.compiler.audit_carrier.<locals>.unwrap(token: str) -> str | Undocumented
# hit_verifier.compiler.audit_carrier.<locals>.boundary(fragment: str, *, reflected: bool=False) -> tuple[Side, Side, Side, Side] | Undocumented
# END FUNCTION INDEX
"""Compiler contracts. See docs/design/compiler.md."""

import re
from typing import Literal

from .types import Diagram, Failure, Side


def compile_carrier(diagram: Diagram, role: Literal["R", "C"]) -> bytes:
    """Emit a closed raw carrier, its chosen reflection and its concrete exported cells."""
    if role not in ("R", "C") or diagram.tag not in ("raw", "prop", "set"):
        raise Failure("INTERNAL_ERROR", "compile", "unqualified_carrier")
    if not 1 <= diagram.points <= 64 or len(diagram.edges) > 128 or len(diagram.squares) > 64:
        raise Failure("INTERNAL_ERROR", "compile", "invalid_diagram")
    if any(not 0 <= endpoint < diagram.points for edge in diagram.edges for endpoint in edge):
        raise Failure("INTERNAL_ERROR", "compile", "invalid_diagram")
    lines = [f"data {role}Raw : Type 0 where"]
    lines.extend(f"  {role}P{i} : {role}Raw" for i in range(diagram.points))
    for index, (start, end) in enumerate(diagram.edges):
        lines.append(
            f"  {role}E{index} : (i : 𝕀) → {role}Raw [i = 0 ↦ {role}P{start} | i = 1 ↦ {role}P{end}]"
        )
    for index, square in enumerate(diagram.squares):

        def side_term(side: Side, coordinate: str) -> str:
            if side.kind == "vertex" and 0 <= side.index < diagram.points:
                return f"{role}P{side.index}"
            if side.kind == "edge" and 0 <= side.index < len(diagram.edges):
                return f"{role}E{side.index} {coordinate}"
            raise Failure("INTERNAL_ERROR", "compile", "invalid_diagram")

        def endpoints(side: Side) -> tuple[int, int]:
            if side.kind == "vertex":
                return side.index, side.index
            return diagram.edges[side.index]

        left, right, bottom, top = square
        terms = (
            side_term(left, "j"),
            side_term(right, "j"),
            side_term(bottom, "i"),
            side_term(top, "i"),
        )
        le, ri, bo, to = map(endpoints, square)
        if (le[0], le[1], ri[0], ri[1]) != (bo[0], to[0], bo[1], to[1]):
            raise Failure("INTERNAL_ERROR", "compile", "invalid_diagram")
        lines.append(
            f"  {role}S{index} : (i : 𝕀) (j : 𝕀) → {role}Raw [i = 0 ↦ {terms[0]} | i = 1 ↦ {terms[1]} | j = 0 ↦ {terms[2]} | j = 1 ↦ {terms[3]}]"
        )
    wrapper = {"raw": "", "prop": "Trunc ", "set": "Tr "}[diagram.tag]
    inclusion = {"raw": "", "prop": "propInc", "set": "setInc"}[diagram.tag]

    def include(term: str, *, argument: bool = False) -> str:
        """Apply the reflection's inclusion, keeping function arguments explicit."""
        if not inclusion:
            return term
        operand = f"({term})" if " " in term else term
        result = f"{inclusion} {operand}"
        return f"({result})" if argument else result

    lines.extend((f"{role}Obj : Type 0", f"{role}Obj = {wrapper}{role}Raw"))
    for slot, mark in enumerate(diagram.marks):
        if mark.dimension == 0 and 0 <= mark.index < diagram.points:
            lines.extend(
                (f"{role}M{slot} : {role}Obj", f"{role}M{slot} = {include(f'{role}P{mark.index}')}")
            )
        elif mark.dimension == 1 and 0 <= mark.index < len(diagram.edges):
            start, end = diagram.edges[mark.index]
            lines.extend(
                (
                    f"{role}M{slot} : Path {role}Obj {include(f'{role}P{start}', argument=True)} {include(f'{role}P{end}', argument=True)}",
                    f"{role}M{slot} = ⟨i⟩ {include(f'{role}E{mark.index} i')}",
                )
            )
        elif mark.dimension == 2 and 0 <= mark.index < len(diagram.squares):
            sides = diagram.squares[mark.index]

            def term(side: Side, coordinate: str) -> str:
                raw = (
                    f"{role}P{side.index}"
                    if side.kind == "vertex"
                    else f"{role}E{side.index} {coordinate}"
                )
                return include(raw)

            left, right, bottom, top = (
                term(side, coordinate)
                for side, coordinate in zip(sides, ("j", "j", "i", "i"), strict=True)
            )
            lines.extend(
                (
                    f"{role}M{slot} : Ext (i j. {role}Obj) [i = 0 ↦ {left} | i = 1 ↦ {right} | j = 0 ↦ {bottom} | j = 1 ↦ {top}]",
                    f"{role}M{slot} = ⟨i j⟩ {include(f'{role}S{mark.index} i j')}",
                )
            )
        else:
            raise Failure("INTERNAL_ERROR", "compile", "invalid_diagram")
    return ("\n".join(lines) + "\n").encode("utf-8")


def audit_carrier(diagram: Diagram, role: Literal["R", "C"], source: bytes) -> None:
    """Independently decode generated declarations and check their full incidence table."""
    if role not in ("R", "C") or diagram.tag not in ("raw", "prop", "set"):
        raise Failure("INTERNAL_ERROR", "compile", "carrier_audit")
    try:
        text = source.decode("utf-8")
        if not text.endswith("\n") or "\r" in text:
            raise ValueError("line endings")
        lines = iter(text[:-1].split("\n"))

        def read(pattern: str) -> re.Match[str]:
            found = re.fullmatch(pattern, next(lines))
            if found is None:
                raise ValueError("unexpected declaration")
            return found

        def side(token: str, coordinate: str) -> Side:
            match = re.fullmatch(rf"{role}([PE])(0|[1-9][0-9]*)(?: ([ij]))?", token)
            if match is None:
                raise ValueError("invalid side")
            kind, index, argument = match.groups()
            if kind == "P" and argument is None:
                return Side("vertex", int(index))
            if kind == "E" and argument == coordinate:
                return Side("edge", int(index))
            raise ValueError("invalid coordinate")

        constructor = {"raw": None, "prop": "propInc", "set": "setInc"}[diagram.tag]

        def unwrap(token: str) -> str:
            if constructor is None:
                return token
            start = constructor + " "
            if not token.startswith(start):
                raise ValueError("missing inclusion")
            value = token[len(start) :]
            if value.startswith("(") and value.endswith(")") and " " in value:
                return value[1:-1]
            if " " not in value:
                return value
            raise ValueError("invalid inclusion argument")

        def boundary(fragment: str, *, reflected: bool = False) -> tuple[Side, Side, Side, Side]:
            match = re.fullmatch(
                r"i = 0 ↦ (.+) \| i = 1 ↦ (.+) \| j = 0 ↦ (.+) \| j = 1 ↦ (.+)", fragment
            )
            if match is None:
                raise ValueError("invalid boundary")
            a, b, c, d = match.groups()
            if reflected:
                a, b, c, d = (unwrap(value) for value in (a, b, c, d))
            return side(a, "j"), side(b, "j"), side(c, "i"), side(d, "i")

        read(rf"data {role}Raw : Type 0 where")
        for index in range(diagram.points):
            read(rf"  {role}P{index} : {role}Raw")
        for index, endpoints in enumerate(diagram.edges):
            result = read(
                rf"  {role}E{index} : \(i : 𝕀\) → {role}Raw \[i = 0 ↦ {role}P(0|[1-9][0-9]*) \| i = 1 ↦ {role}P(0|[1-9][0-9]*)\]"
            )
            if tuple(map(int, result.groups())) != endpoints:
                raise ValueError("edge incidence")
        for index, sides in enumerate(diagram.squares):
            result = read(rf"  {role}S{index} : \(i : 𝕀\) \(j : 𝕀\) → {role}Raw \[(.+)\]")
            if boundary(result.group(1)) != sides:
                raise ValueError("square incidence")
        read(rf"{role}Obj : Type 0")
        expected_wrapper = {"raw": "", "prop": "Trunc ", "set": "Tr "}[diagram.tag]
        read(rf"{role}Obj = {expected_wrapper}{role}Raw")
        for slot, mark in enumerate(diagram.marks):
            if mark.dimension == 0:
                read(rf"{role}M{slot} : {role}Obj")
                literal = read(rf"{role}M{slot} = (.+)").group(1)
                if unwrap(literal) != f"{role}P{mark.index}":
                    raise ValueError("marked point")
            elif mark.dimension == 1:
                start, end = diagram.edges[mark.index]
                if constructor is None:
                    read(rf"{role}M{slot} : Path {role}Obj {role}P{start} {role}P{end}")
                else:
                    read(
                        rf"{role}M{slot} : Path {role}Obj \({constructor} {role}P{start}\) \({constructor} {role}P{end}\)"
                    )
                literal = read(rf"{role}M{slot} = ⟨i⟩ (.+)").group(1)
                if unwrap(literal) != f"{role}E{mark.index} i":
                    raise ValueError("marked edge")
            elif mark.dimension == 2:
                result = read(rf"{role}M{slot} : Ext \(i j\. {role}Obj\) \[(.+)\]")
                if boundary(result.group(1), reflected=True) != diagram.squares[mark.index]:
                    raise ValueError("marked square")
                literal = read(rf"{role}M{slot} = ⟨i j⟩ (.+)").group(1)
                if unwrap(literal) != f"{role}S{mark.index} i j":
                    raise ValueError("marked square expression")
            else:
                raise ValueError("mark dimension")
        if next(lines, None) is not None:
            raise ValueError("trailing declaration")
    except (UnicodeDecodeError, StopIteration, ValueError, IndexError) as error:
        raise Failure("INTERNAL_ERROR", "compile", "carrier_audit") from error
