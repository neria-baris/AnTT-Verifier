# BEGIN FUNCTION INDEX
# hit_verifier.specification._unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any] | Undocumented
# hit_verifier.specification._reject_constant(value: str) -> Any | Undocumented
# hit_verifier.specification.load_specification(source: bytes) -> Specification | Validate the trusted JSON reference independently of any submission.
# hit_verifier.specification.bind_public_interface(spec: Specification, candidate: Diagram) -> Problem | Check total exports, dimensions and every public boundary against the sealed spec.
# hit_verifier.specification.bind_public_interface.<locals>.ends(side: object, edges: tuple[tuple[int, int], ...]=diagram.edges) -> tuple[int, int] | Undocumented
# END FUNCTION INDEX
"""Specification contracts. See docs/design/specification.md."""

import hashlib
import json
import re
from typing import Any, Literal, cast

from pydantic import BaseModel, ConfigDict, ValidationError

from .normalization import normalize_presentation
from .types import Declaration, Diagram, Failure, Mark, Problem, Side, Specification, Syntax

_NAME = re.compile(
    r"(?!hit\b|v1\b|raw\b|prop\b|set\b|groupoid\b|point\b|edge\b|square\b|id\b|export\b)[A-Za-z][A-Za-z0-9_]{0,31}\Z"
)
_DIGEST = re.compile(r"[0-9a-f]{64}")


class _SpecificationInput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    v: int
    mode: str
    tag: str
    points: list[str]
    edges: list[list[str]]
    squares: list[list[str]]
    marks: list[list[str]]


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _reject_constant(value: str) -> Any:
    raise ValueError(f"non-finite number {value}")


def load_specification(source: bytes) -> Specification:
    """Validate the trusted JSON reference independently of any submission."""
    if len(source) > 65536:
        raise Failure("UNSUPPORTED", "spec", "spec_too_large")
    try:
        text = source.decode("utf-8")
        depth = 0
        quoted = False
        escaped = False
        for char in text:
            if quoted:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    quoted = False
            elif char == '"':
                quoted = True
            elif char in "[{":
                depth += 1
                if depth > 8:
                    raise Failure("UNSUPPORTED", "spec", "nesting_limit")
            elif char in "]}":
                depth -= 1
        raw: object = json.loads(
            text, object_pairs_hook=_unique_object, parse_constant=_reject_constant
        )
    except (UnicodeDecodeError, ValueError, RecursionError) as error:
        raise Failure("INVALID_SYNTAX", "spec", "invalid_json_or_schema") from error
    # Owner decision D1: the version, groupoid tag and initiality mode are read before the rest
    # is interpreted as v1 data (protocol "Normative precedence").
    if isinstance(raw, dict):
        fields = cast(dict[str, Any], raw)
        version = fields.get("v")
        if type(version) is int and (
            version != 1 or fields.get("tag") == "groupoid" or fields.get("mode") == "initiality"
        ):
            raise Failure("UNSUPPORTED", "spec", "version_mode_or_tag")
    try:
        data = _SpecificationInput.model_validate(raw)
    except ValidationError as error:
        # Only a genuine schema violation is malformed input; any other fault stays internal.
        raise Failure("INVALID_SYNTAX", "spec", "invalid_json_or_schema") from error
    if data.mode != "equivalence" or data.tag not in ("raw", "prop", "set"):
        raise Failure("INVALID_SYNTAX", "spec", "invalid_mode_or_tag")
    if any(
        len(row) != width
        for rows, width in ((data.edges, 3), (data.squares, 5), (data.marks, 2))
        for row in rows
    ):
        raise Failure("INVALID_SYNTAX", "spec", "invalid_row")
    if any(
        len(rows) > limit
        for rows, limit in (
            (data.points, 64),
            (data.edges, 128),
            (data.squares, 64),
            (data.marks, 256),
        )
    ):
        raise Failure("UNSUPPORTED", "spec", "shape_limit")
    names = [
        *data.points,
        *(name for row in data.edges for name in row),
        *(name for row in data.marks for name in row),
    ]
    names.extend(row[0] for row in data.squares)
    sides = [side for row in data.squares for side in row[1:]]
    if any(not _NAME.fullmatch(name) for name in names) or any(
        not _NAME.fullmatch(side)
        and not (side.startswith("id(") and side.endswith(")") and _NAME.fullmatch(side[3:-1]))
        for side in sides
    ):
        raise Failure("INVALID_SYNTAX", "spec", "invalid_name")
    declarations: list[Declaration] = [Declaration("point", name, (), 0) for name in data.points]
    declarations.extend(Declaration("edge", row[0], tuple(row[1:]), 0) for row in data.edges)
    declarations.extend(Declaration("square", row[0], tuple(row[1:]), 0) for row in data.squares)
    declarations.extend(Declaration("export", row[0], (row[1],), 0) for row in data.marks)
    syntax = Syntax(data.tag, tuple(declarations))
    try:
        diagram = normalize_presentation(syntax)
    except Failure as error:
        status = cast(
            Literal["INVALID_SYNTAX", "INVALID_TYPE", "UNSUPPORTED", "INTERNAL_ERROR"],
            error.args[0],
        )
        raise Failure(status, "spec", error.args[2]) from error
    marked = {(mark.dimension, mark.index) for mark in diagram.marks}
    if len(marked) != len(diagram.marks):
        raise Failure("INVALID_TYPE", "spec", "duplicate_mark_target")
    for mark in diagram.marks:
        if mark.dimension == 1:
            if any((0, endpoint) not in marked for endpoint in diagram.edges[mark.index]):
                raise Failure("INVALID_TYPE", "spec", "mark_not_closed")
        elif mark.dimension == 2:
            if any(
                (0 if side.kind == "vertex" else 1, side.index) not in marked
                for side in diagram.squares[mark.index]
            ):
                raise Failure("INVALID_TYPE", "spec", "mark_not_closed")
    return Specification(diagram, hashlib.sha256(source).hexdigest())


def bind_public_interface(spec: Specification, candidate: Diagram) -> Problem:
    """Check total exports, dimensions and every public boundary against the sealed spec."""
    if (
        type(spec) is not Specification
        or type(spec.digest) is not str
        or not _DIGEST.fullmatch(spec.digest)
    ):
        raise Failure("INTERNAL_ERROR", "bind", "invalid_internal_digest")
    for diagram in (spec.reference, candidate):
        if (
            type(diagram) is not Diagram
            or diagram.tag not in ("raw", "prop", "set")
            or type(diagram.points) is not int
            or any(
                type(value) is not tuple
                for value in (diagram.edges, diagram.squares, diagram.marks)
            )
            or any(
                type(edge) is not tuple or len(edge) != 2 or any(type(v) is not int for v in edge)
                for edge in diagram.edges
            )
            or any(
                type(square) is not tuple
                or len(square) != 4
                or any(type(side) is not Side or type(side.index) is not int for side in square)
                for square in diagram.squares
            )
            or any(
                type(mark) is not Mark
                or type(mark.dimension) is not int
                or type(mark.index) is not int
                or type(mark.name) is not str
                or not _NAME.fullmatch(mark.name)
                for mark in diagram.marks
            )
            or tuple(sorted(diagram.marks, key=lambda mark: (mark.dimension, mark.name)))
            != diagram.marks
        ):
            raise Failure("INTERNAL_ERROR", "bind", "invalid_internal_diagram")
        if (
            not 1 <= diagram.points <= 64
            or len(diagram.edges) > 128
            or len(diagram.squares) > 64
            or len(diagram.marks) > 256
        ):
            raise Failure("INTERNAL_ERROR", "bind", "invalid_internal_diagram")
        if any(not 0 <= vertex < diagram.points for edge in diagram.edges for vertex in edge):
            raise Failure("INTERNAL_ERROR", "bind", "invalid_internal_diagram")
        for square in diagram.squares:
            for side in square:
                if side.kind not in ("vertex", "edge") or not 0 <= side.index < (
                    diagram.points if side.kind == "vertex" else len(diagram.edges)
                ):
                    raise Failure("INTERNAL_ERROR", "bind", "invalid_internal_diagram")

            def ends(
                side: object, edges: tuple[tuple[int, int], ...] = diagram.edges
            ) -> tuple[int, int]:
                from .types import Side

                assert isinstance(side, Side)
                return (side.index, side.index) if side.kind == "vertex" else edges[side.index]

            left, right, bottom, top = map(ends, square)
            if (left[0], left[1], right[0], right[1]) != (bottom[0], top[0], bottom[1], top[1]):
                raise Failure("INTERNAL_ERROR", "bind", "invalid_internal_diagram")
        for mark in diagram.marks:
            if (
                mark.dimension not in (0, 1, 2)
                or not 0
                <= mark.index
                < (diagram.points, len(diagram.edges), len(diagram.squares))[mark.dimension]
            ):
                raise Failure("INTERNAL_ERROR", "bind", "invalid_internal_diagram")
    reference = spec.reference
    reference_marks = {mark.name: mark for mark in reference.marks}
    candidate_marks = {mark.name: mark for mark in candidate.marks}
    if len(reference_marks) != len(reference.marks) or len(candidate_marks) != len(candidate.marks):
        raise Failure("INTERNAL_ERROR", "bind", "duplicate_internal_mark")
    marked = {(mark.dimension, mark.index) for mark in reference.marks}
    if len(marked) != len(reference.marks):
        raise Failure("INTERNAL_ERROR", "bind", "noninjective_reference")
    for mark in reference.marks:
        if mark.dimension == 1 and any(
            (0, endpoint) not in marked for endpoint in reference.edges[mark.index]
        ):
            raise Failure("INTERNAL_ERROR", "bind", "invalid_internal_diagram")
        if mark.dimension == 2 and any(
            (0 if side.kind == "vertex" else 1, side.index) not in marked
            for side in reference.squares[mark.index]
        ):
            raise Failure("INTERNAL_ERROR", "bind", "invalid_internal_diagram")
    if reference_marks.keys() != candidate_marks.keys():
        raise Failure("INVALID_TYPE", "bind", "public_slots")
    mapping: dict[tuple[int, int], int] = {}
    for name, mark in reference_marks.items():
        other = candidate_marks[name]
        if mark.dimension != other.dimension:
            raise Failure("INVALID_TYPE", "bind", "public_dimension")
        key = (mark.dimension, mark.index)
        if key in mapping:
            raise Failure("INTERNAL_ERROR", "bind", "noninjective_reference")
        mapping[key] = other.index
    try:
        for mark in reference.marks:
            other = candidate_marks[mark.name]
            if mark.dimension == 1:
                source, target = reference.edges[mark.index]
                if candidate.edges[other.index] != (mapping[(0, source)], mapping[(0, target)]):
                    raise Failure("INVALID_TYPE", "bind", "public_edge")
            elif mark.dimension == 2:
                for expected, actual in zip(
                    reference.squares[mark.index], candidate.squares[other.index], strict=True
                ):
                    dimension = 0 if expected.kind == "vertex" else 1
                    if (
                        actual.kind != expected.kind
                        or actual.index != mapping[(dimension, expected.index)]
                    ):
                        raise Failure("INVALID_TYPE", "bind", "public_square")
    except (IndexError, KeyError) as error:
        raise Failure("INTERNAL_ERROR", "bind", "invalid_internal_diagram") from error
    return Problem(spec, candidate)
