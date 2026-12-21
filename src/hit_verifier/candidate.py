# BEGIN FUNCTION INDEX
# hit_verifier.candidate.parse_candidate(source: bytes) -> Syntax | Read only versioned HIT declarations and preserve byte offsets.
# hit_verifier.candidate.render_candidate(syntax: Syntax) -> bytes | Print one canonical spelling per declaration in its original order.
# END FUNCTION INDEX
"""Parser for the closed, versioned candidate language."""

import re
from typing import Literal, cast

from lark import Lark, Token, Tree, UnexpectedInput

from .types import Declaration, Failure, Syntax, Tag

_GRAMMAR = r"""
start: "hit" VERSION TAG "{" declaration* "}"
?declaration: "point" name ";" -> point
    | "edge" name ":" name "->" name ";" -> edge
    | "square" name ":" side "," side "," side "," side ";" -> square
    | "export" name "=" name ";" -> export
?side: name -> named_side
    | "id" "(" name ")" -> constant_side
?name: NAME | VERSION
VERSION.2: /v[0-9]+(?![A-Za-z0-9_])/
TAG.2: /(?:raw|prop|set|groupoid)(?![A-Za-z0-9_])/
NAME: /(?!hit\b|v1\b|raw\b|prop\b|set\b|groupoid\b|point\b|edge\b|square\b|id\b|export\b)[A-Za-z][A-Za-z0-9_]*/
%ignore /[ \t\r\n]+/
"""
# Protocol "Normative precedence": a valid unsupported version or tag is UNSUPPORTED before
# the content is interpreted as v1 data, so the header is read before the grammar runs.
_HEADER = re.compile(
    r"[ \t\r\n]*hit[ \t\r\n]+(v[0-9]+)(?![A-Za-z0-9_])"
    r"(?:[ \t\r\n]+(groupoid)(?![A-Za-z0-9_]))?"
)
_PARSER = Lark(_GRAMMAR, parser="lalr", lexer="basic", propagate_positions=True)


def parse_candidate(source: bytes) -> Syntax:
    """Read only versioned HIT declarations and preserve byte offsets."""
    if len(source) > 65536:
        raise Failure("UNSUPPORTED", "parse", "candidate_too_large")
    try:
        text = source.decode("ascii")
        header = _HEADER.match(text)
        if header is not None and (header[1] != "v1" or header[2] is not None):
            raise Failure("UNSUPPORTED", "parse", "candidate_version_or_tag")
        tree = _PARSER.parse(text)  # pyright: ignore[reportUnknownMemberType]
    except (UnicodeDecodeError, UnexpectedInput) as error:
        offset = error.start if isinstance(error, UnicodeDecodeError) else error.pos_in_stream
        raise Failure("INVALID_SYNTAX", "parse", f"candidate_offset_{offset}") from error
    _version, tag, *declarations = tree.children
    result: list[Declaration] = []
    for declaration in declarations:
        assert isinstance(declaration, Tree)
        values: list[str] = []
        for child in declaration.children:
            if isinstance(child, Tree):
                name = str(child.children[0])
                values.append(f"id({name})" if child.data == "constant_side" else name)
            else:
                assert isinstance(child, Token)
                values.append(str(child))
        if any(
            len(name) > 32 or name == "v1"
            for value in values
            for name in re.findall(r"[A-Za-z][A-Za-z0-9_]*", value)
            if name != "id"
        ):
            raise Failure(
                "INVALID_SYNTAX", "parse", f"candidate_offset_{declaration.meta.start_pos}"
            )
        result.append(
            Declaration(
                cast(Literal["point", "edge", "square", "export"], str(declaration.data)),
                values[0],
                tuple(values[1:]),
                declaration.meta.start_pos,
            )
        )
    return Syntax(cast(Tag, str(tag)), tuple(result))


def render_candidate(syntax: Syntax) -> bytes:
    """Print one canonical spelling per declaration in its original order."""
    lines = [f"hit v1 {syntax.tag} {{"]
    for item in syntax.declarations:
        if item.kind == "point" and len(item.arguments) == 0:
            lines.append(f"point {item.name};")
        elif item.kind == "edge" and len(item.arguments) == 2:
            lines.append(f"edge {item.name} : {item.arguments[0]} -> {item.arguments[1]};")
        elif item.kind == "square" and len(item.arguments) == 4:
            lines.append(f"square {item.name} : {', '.join(item.arguments)};")
        elif item.kind == "export" and len(item.arguments) == 1:
            lines.append(f"export {item.name} = {item.arguments[0]};")
        else:
            raise Failure("INTERNAL_ERROR", "parse", "invalid_syntax_record")
    lines.append("}")
    try:
        output = ("\n".join(lines) + "\n").encode("ascii")
        if len(output) > 65536:
            raise Failure("UNSUPPORTED", "parse", "render_limit")
        parsed = parse_candidate(output)
    except UnicodeEncodeError as error:
        raise Failure("INTERNAL_ERROR", "parse", "invalid_syntax_record") from error
    except Failure as error:
        if error.args == ("UNSUPPORTED", "parse", "render_limit"):
            raise
        raise Failure("INTERNAL_ERROR", "parse", "invalid_syntax_record") from error
    if len(parsed.declarations) != len(syntax.declarations):
        raise Failure("INTERNAL_ERROR", "parse", "invalid_syntax_record")
    if parsed.tag != syntax.tag or any(
        (a.kind, a.name, a.arguments) != (b.kind, b.name, b.arguments)
        for a, b in zip(parsed.declarations, syntax.declarations, strict=True)
    ):
        raise Failure("INTERNAL_ERROR", "parse", "invalid_syntax_record")
    return output
