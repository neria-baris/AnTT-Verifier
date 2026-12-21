# BEGIN FUNCTION INDEX
# tests.unit.test_candidate.test_all_declarations_and_round_trip() -> None | B1 (combined, with offsets), B8 (one example).
# tests.unit.test_candidate.test_bad_input(source: bytes) -> None | B2 (reserved word), B4 (trailing semicolon), B6 (33 letters), B7 (hash comment), non-ASCII byte.
# tests.unit.test_candidate.test_future_version_name_and_invalid_internal_records() -> None | Undocumented
# tests.unit.test_candidate.test_whole_word_tokens(source: bytes) -> None | B2: maximal tokens, reserved words are whole words only.
# tests.unit.test_candidate.test_canonical_expansion_limit() -> None | B9, standalone render step: 64013 bytes parse, canonical output exceeds 65536.
# tests.unit.test_candidate._invalid_syntax(source: bytes) -> None | Undocumented
# tests.unit.test_candidate._records(source: bytes) -> list[tuple[str, str, tuple[str, ...], int]] | Undocumented
# tests.unit.test_candidate.test_b1_each_production_alone_and_combined_against_hand_tokenized_offsets() -> None | B1: every production alone and all combined; kinds, byte offsets, argument order.
# tests.unit.test_candidate.test_b2_keyword_boundary_point_pointx_versus_point_point() -> None | B2: `point pointX` is accepted, `point point` is INVALID_SYNTAX.
# tests.unit.test_candidate.test_b3_binding_errors_are_not_parse_errors() -> None | B3: forward use, duplicate name and undefined target all parse; bind rejects the last two.
# tests.unit.test_candidate.test_b4_removing_each_delimiter_occurrence_once(delimiter: bytes) -> None | B4: deleting any one occurrence of a delimiter gives INVALID_SYNTAX.
# tests.unit.test_candidate.test_b4_trailing_semicolon_after_brace_truncation_and_truncated_utf8() -> None | B4: no optional terminator, every proper prefix fails, truncated UTF-8 fails.
# tests.unit.test_candidate.test_b5_constants_only_on_square_sides_and_no_cube() -> None | B5: id(x) on a side parses; as an endpoint or in a cube declaration it does not.
# tests.unit.test_candidate.test_b6_name_length_boundary_in_every_position(template: str) -> None | B6: 32-letter names accepted, 33-letter names rejected, in every name position.
# tests.unit.test_candidate.test_b6_tab_versus_nonbreaking_space_and_empty_braces() -> None | B6: TAB is whitespace, NBSP (bare or UTF-8) is not, empty braces parse empty.
# tests.unit.test_candidate.test_b7_nothing_may_follow_or_escape_the_declaration_list(tail: bytes) -> None | B7: appended axiom, import, comment, quote, path, bidi mark or second document.
# tests.unit.test_candidate._declarations(draw: st.DrawFn) -> Declaration | Undocumented
# tests.unit.test_candidate.test_b8_render_then_reparse_keeps_records_ignoring_offsets(tag: str, declarations: list[Declaration]) -> None | B8: 500 generated syntax trees survive render and reparse (offsets ignored).
# tests.unit.test_candidate._no_runtime(profile: Profile) -> None | Frontend-only substitute for runtime authentication (cannot issue evidence).
# tests.unit.test_candidate.test_b9_bind_boundary_counts_before_duplicate_resolution_with_frontend_runtime(monkeypatch: pytest.MonkeyPatch) -> None | B9, parse and bind part: 64013 bytes admitted; bind gives UNSUPPORTED before duplicates.
# tests.unit.test_candidate.test_b10_future_header_version_versus_private_v2_versus_private_v1() -> None | B10: header v2 is UNSUPPORTED, private name v2 is legal, private name v1 is INVALID_SYNTAX.
# tests.unit.test_candidate.test_candidate_size_boundary_is_65536() -> None | Admission limit: 65536 bytes are parsed, 65537 are UNSUPPORTED (candidate_too_large).
# tests.unit.test_candidate.test_render_candidate_bytes_are_canonical() -> None | Canonical spelling byte for byte: spacing around ':', '->', ',', '=' and the LF layout.
# END FUNCTION INDEX
from hashlib import sha256

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from hit_verifier import orchestrator
from hit_verifier.candidate import parse_candidate, render_candidate
from hit_verifier.types import Declaration, Failure, Limits, Profile, Syntax


def test_all_declarations_and_round_trip() -> None:
    """B1 (combined, with offsets), B8 (one example)."""
    source = b"hit v1 raw { point rawX; edge e : rawX -> rawX; square s : e, id(rawX), e, e; export x = e; }"
    parsed = parse_candidate(source)
    assert [item.offset for item in parsed.declarations] == [13, 25, 48, 78]
    reparsed = parse_candidate(render_candidate(parsed))
    assert [(d.kind, d.name, d.arguments) for d in reparsed.declarations] == [
        (d.kind, d.name, d.arguments) for d in parsed.declarations
    ]


@pytest.mark.parametrize(
    "source",
    [
        b"hit v1 raw { point point; }",
        b"hit v1 raw {};",
        b"hit v1 raw { point xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx; }",
        b"hit v1 raw { # }",
        b"hit v1 raw { point \xff; }",
    ],
)
def test_bad_input(source: bytes) -> None:
    """B2 (reserved word), B4 (trailing semicolon), B6 (33 letters), B7 (hash comment), non-ASCII byte."""
    with pytest.raises(Failure) as error:
        parse_candidate(source)
    assert error.value.args[0] == "INVALID_SYNTAX"


def test_future_version_name_and_invalid_internal_records() -> None:
    from hit_verifier.types import Declaration, Syntax

    assert parse_candidate(b"hit v1 raw { point v2; }").declarations[0].name == "v2"
    for name in ("point", "é"):
        with pytest.raises(Failure) as error:
            render_candidate(Syntax("raw", (Declaration("point", name, (), 0),)))
        assert error.value.args[0] == "INTERNAL_ERROR"


@pytest.mark.parametrize(
    "source",
    [
        b"hitv1 raw { point x; }",
        b"hit v1 raw { pointx; }",
        b"hit v1 raw { point x; exportx = x; }",
        b"hit v1 raw { point v1; }",
    ],
)
def test_whole_word_tokens(source: bytes) -> None:
    """B2: maximal tokens, reserved words are whole words only."""
    with pytest.raises(Failure) as error:
        parse_candidate(source)
    assert error.value.args[0] == "INVALID_SYNTAX"


def test_canonical_expansion_limit() -> None:
    """B9, standalone render step: 64013 bytes parse, canonical output exceeds 65536."""
    source = b"hit v1 raw {" + b"point a;" * 8000 + b"}"
    syntax = parse_candidate(source)
    assert len(syntax.declarations) == 8000
    with pytest.raises(Failure) as error:
        render_candidate(syntax)
    assert error.value.args == ("UNSUPPORTED", "parse", "render_limit")


def _invalid_syntax(source: bytes) -> None:
    with pytest.raises(Failure) as error:
        parse_candidate(source)
    assert error.value.args[:2] == ("INVALID_SYNTAX", "parse")


def _records(source: bytes) -> list[tuple[str, str, tuple[str, ...], int]]:
    return [(d.kind, d.name, d.arguments, d.offset) for d in parse_candidate(source).declarations]


TORUS = (
    b"hit v1 raw { point p; edge a : p -> p; edge b : p -> p; "
    b"square q : b, b, a, a; export x = p; }"
)


def test_b1_each_production_alone_and_combined_against_hand_tokenized_offsets() -> None:
    """B1: every production alone and all combined; kinds, byte offsets, argument order."""
    # Offsets are counted by hand: the prefix "hit v1 raw { " is 13 bytes.
    assert _records(b"hit v1 raw { point p; }") == [("point", "p", (), 13)]
    assert _records(b"hit v1 raw { edge a : s -> t; }") == [("edge", "a", ("s", "t"), 13)]
    assert _records(b"hit v1 raw { square q : l, r, b, t; }") == [
        ("square", "q", ("l", "r", "b", "t"), 13)
    ]
    assert _records(b"hit v1 raw { square q : id( l ), r, id(b), t; }") == [
        ("square", "q", ("id(l)", "r", "id(b)", "t"), 13)
    ]
    assert _records(b"hit v1 raw { export x = g; }") == [("export", "x", ("g",), 13)]
    assert _records(TORUS) == [
        ("point", "p", (), 13),
        ("edge", "a", ("p", "p"), 22),
        ("edge", "b", ("p", "p"), 39),
        ("square", "q", ("b", "b", "a", "a"), 56),
        ("export", "x", ("p",), 79),
    ]
    for offset in (13, 22, 39, 56, 79):
        assert TORUS[offset : offset + 1].isalpha()
        assert TORUS[offset - 1 : offset] == b" "


def test_b2_keyword_boundary_point_pointx_versus_point_point() -> None:
    """B2: `point pointX` is accepted, `point point` is INVALID_SYNTAX."""
    assert _records(b"hit v1 raw { point pointX; }") == [("point", "pointX", (), 13)]
    _invalid_syntax(b"hit v1 raw { point point; }")


def test_b3_binding_errors_are_not_parse_errors() -> None:
    """B3: forward use, duplicate name and undefined target all parse; bind rejects the last two."""
    from hit_verifier.normalization import normalize_presentation

    forward = b"hit v1 raw { edge e : a -> b; point a; point b; }"
    duplicate = b"hit v1 raw { point a; point a; }"
    undefined = b"hit v1 raw { point a; edge e : a -> nowhere; export x = ghost; }"
    for source, valid in ((forward, True), (duplicate, False), (undefined, False)):
        syntax = parse_candidate(source)
        if valid:
            normalize_presentation(syntax)
        else:
            with pytest.raises(Failure) as error:
                normalize_presentation(syntax)
            assert error.value.args[:2] == ("INVALID_TYPE", "bind")


FULL = b"hit v1 raw { point p; edge e : p -> p; square s : e, e, id(p), id(p); export x = e; }"


@pytest.mark.parametrize("delimiter", [b";", b":", b",", b"(", b")", b"{", b"}", b"=", b"-", b">"])
def test_b4_removing_each_delimiter_occurrence_once(delimiter: bytes) -> None:
    """B4: deleting any one occurrence of a delimiter gives INVALID_SYNTAX."""
    positions = [i for i in range(len(FULL)) if FULL[i : i + 1] == delimiter]
    assert positions
    for position in positions:
        _invalid_syntax(FULL[:position] + FULL[position + 1 :])


def test_b4_trailing_semicolon_after_brace_truncation_and_truncated_utf8() -> None:
    """B4: no optional terminator, every proper prefix fails, truncated UTF-8 fails."""
    parse_candidate(FULL)
    _invalid_syntax(FULL + b";")
    _invalid_syntax(FULL.replace(b"}", b";}"))
    for length in range(len(FULL)):
        _invalid_syntax(FULL[:length])
    _invalid_syntax(b"hit v1 raw { point p; } \xc3")
    _invalid_syntax("hit v1 raw { point \u00e9; }".encode()[:-5])


def test_b5_constants_only_on_square_sides_and_no_cube() -> None:
    """B5: id(x) on a side parses; as an endpoint or in a cube declaration it does not."""
    assert _records(b"hit v1 raw { square s : id(a), id(a), e, e; }")[0][2] == (
        "id(a)",
        "id(a)",
        "e",
        "e",
    )
    _invalid_syntax(b"hit v1 raw { edge e : id(a) -> a; }")
    _invalid_syntax(b"hit v1 raw { edge e : a -> id(a); }")
    _invalid_syntax(b"hit v1 raw { export x = id(a); }")
    _invalid_syntax(b"hit v1 raw { cube c : s, s, s, s, s, s; }")


@pytest.mark.parametrize(
    "template",
    [
        "point {n};",
        "edge {n} : a -> a;",
        "edge e : {n} -> a;",
        "edge e : a -> {n};",
        "square s : {n}, a, a, a;",
        "square s : a, a, a, id({n});",
        "export {n} = a;",
        "export x = {n};",
    ],
)
def test_b6_name_length_boundary_in_every_position(template: str) -> None:
    """B6: 32-letter names accepted, 33-letter names rejected, in every name position."""
    parse_candidate(f"hit v1 raw {{ {template.format(n='a' * 32)} }}".encode())
    _invalid_syntax(f"hit v1 raw {{ {template.format(n='a' * 33)} }}".encode())


def test_b6_tab_versus_nonbreaking_space_and_empty_braces() -> None:
    """B6: TAB is whitespace, NBSP (bare or UTF-8) is not, empty braces parse empty."""
    assert _records(b"hit v1 raw {\tpoint\tp;\t}") == [("point", "p", (), 13)]
    _invalid_syntax(b"hit v1 raw { point\xa0p; }")
    _invalid_syntax("hit v1 raw { point\u00a0p; }".encode())
    assert parse_candidate(b"hit v1 raw {}").declarations == ()
    assert parse_candidate(b"hit v1 raw { \n\r\t }").declarations == ()


@pytest.mark.parametrize(
    "tail",
    [
        b" axiom a : p = p;",
        b" import other;",
        b" -- comment",
        b" /* comment */",
        b" // comment",
        b' "quoted"',
        b" ../path/to/file",
        "\u202e".encode(),
        b" hit v1 raw { }",
    ],
)
def test_b7_nothing_may_follow_or_escape_the_declaration_list(tail: bytes) -> None:
    """B7: appended axiom, import, comment, quote, path, bidi mark or second document."""
    _invalid_syntax(b"hit v1 raw { point p; }" + tail)
    _invalid_syntax(b"hit v1 raw { point p;" + tail + b" }")


_RESERVED = {
    "hit",
    "v1",
    "raw",
    "prop",
    "set",
    "groupoid",
    "point",
    "edge",
    "square",
    "id",
    "export",
}
_names = st.from_regex(r"[A-Za-z][A-Za-z0-9_]{0,31}", fullmatch=True).filter(
    lambda name: name not in _RESERVED
)
_sides = st.one_of(_names, _names.map(lambda name: f"id({name})"))


@st.composite
def _declarations(draw: st.DrawFn) -> Declaration:
    kind = draw(st.sampled_from(["point", "edge", "square", "export"]))
    name = draw(_names)
    if kind == "point":
        return Declaration("point", name, (), 0)
    if kind == "edge":
        return Declaration("edge", name, (draw(_names), draw(_names)), 0)
    if kind == "square":
        return Declaration("square", name, tuple(draw(_sides) for _ in range(4)), 0)
    return Declaration("export", name, (draw(_names),), 0)


@settings(max_examples=500, deadline=None)
@given(
    tag=st.sampled_from(["raw", "prop", "set"]),
    declarations=st.lists(_declarations(), max_size=12),
)
def test_b8_render_then_reparse_keeps_records_ignoring_offsets(
    tag: str, declarations: list[Declaration]
) -> None:
    """B8: 500 generated syntax trees survive render and reparse (offsets ignored)."""
    syntax = Syntax(tag, tuple(declarations))  # pyright: ignore[reportArgumentType]
    reparsed = parse_candidate(render_candidate(syntax))
    assert reparsed.tag == syntax.tag
    assert [(d.kind, d.name, d.arguments) for d in reparsed.declarations] == [
        (d.kind, d.name, d.arguments) for d in syntax.declarations
    ]


def _no_runtime(profile: Profile) -> None:
    """Frontend-only substitute for runtime authentication (cannot issue evidence)."""


def test_b9_bind_boundary_counts_before_duplicate_resolution_with_frontend_runtime(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """B9, parse and bind part: 64013 bytes admitted; bind gives UNSUPPORTED before duplicates.

    Run through the driver with runtime authentication substituted, so only the frontend
    phases are exercised. The final verify step against the real runtime stays open (task 16).
    """
    from hit_verifier.normalization import normalize_presentation

    source = b"hit v1 raw {" + b"point a;" * 8000 + b"}"
    assert len(source) == 64013 < 65536
    syntax = parse_candidate(source)
    assert len(syntax.declarations) == 8000
    assert len({d.name for d in syntax.declarations}) == 1
    with pytest.raises(Failure) as error:
        normalize_presentation(syntax)
    assert error.value.args == ("UNSUPPORTED", "bind", "shape_limit")
    monkeypatch.setattr(orchestrator, "authenticate_runtime", _no_runtime)
    profile = Profile(
        "3237c1496bb7566637d2bacf51c67d8c984d4e56",
        "0" * 64,
        sha256(b"").hexdigest(),
        "test",
        "2" * 64,
        Limits(60000, 4294967296, 10000000, 4194304),
    )
    spec = (
        b'{"v":1,"mode":"equivalence","tag":"raw","points":["a"],'
        b'"edges":[],"squares":[],"marks":[]}'
    )
    result = orchestrator.verify(spec, source, b"", profile)
    assert result.status == "UNSUPPORTED"
    assert [event.phase for event in result.events] == ["spec", "parse", "bind"]
    assert result.events[-1].detail == "shape_limit"
    assert not result.runs and result.evidence is None


def test_b10_future_header_version_versus_private_v2_versus_private_v1() -> None:
    """B10: header v2 is UNSUPPORTED, private name v2 is legal, private name v1 is INVALID_SYNTAX."""
    with pytest.raises(Failure) as future:
        parse_candidate(b"hit v2 raw { point p; }")
    assert future.value.args[:2] == ("UNSUPPORTED", "parse")
    # Owner decision D1 (2026-12-21): the header is read before the content is interpreted as v1.
    for source in (
        b"hit v2 raw { weird }",
        b"hit v2 raw { weird 1 2 3 }",
        b"hit v2 bogus",
        b"hit v3 raw {",
        b"hit v01 raw { point p; }",
        b"hit v1 groupoid { weird }",
        b"hit v1 groupoid",
        b"  hit\tv1\ngroupoid { point p; }",
    ):
        with pytest.raises(Failure) as unsupported:
            parse_candidate(source)
        assert unsupported.value.args == ("UNSUPPORTED", "parse", "candidate_version_or_tag"), (
            source
        )
    # Controls: the same bodies under a v1 header with a supported tag are malformed.
    _invalid_syntax(b"hit v1 raw { weird }")
    _invalid_syntax(b"hit v1 raw { weird 1 2 3 }")
    _invalid_syntax(b"hit v1 bogus { point p; }")
    _invalid_syntax(b"hit v1 groupoid_x { point p; }")
    _invalid_syntax(b"hit vx raw { point p; }")
    _invalid_syntax(b"hit v2raw { point p; }")
    _invalid_syntax(b"hit v1 raw { point p; } hit v2 raw")
    _invalid_syntax(b"hit v2 raw { \xff }")
    assert _records(b"hit v1 raw { point v2; }") == [("point", "v2", (), 13)]
    _invalid_syntax(b"hit v1 raw { point v1; }")
    # v2 is a legal name in every name position; v1 is reserved in every one.
    assert _records(b"hit v1 raw { edge v2 : v2 -> v2; export v2 = v2; }") == [
        ("edge", "v2", ("v2", "v2"), 13),
        ("export", "v2", ("v2",), 33),
    ]
    for template in ("edge {n} : a -> a;", "edge e : {n} -> a;", "export x = {n};"):
        _invalid_syntax(f"hit v1 raw {{ {template.format(n='v1')} }}".encode())


def test_candidate_size_boundary_is_65536() -> None:
    """Admission limit: 65536 bytes are parsed, 65537 are UNSUPPORTED (candidate_too_large)."""
    base = b"hit v1 raw { point p; }"
    assert len(parse_candidate(base + b" " * (65536 - len(base))).declarations) == 1
    for source in (base + b" " * (65537 - len(base)), b"\xff" * 65537):
        with pytest.raises(Failure) as error:
            parse_candidate(source)
        assert error.value.args == ("UNSUPPORTED", "parse", "candidate_too_large")


def test_render_candidate_bytes_are_canonical() -> None:
    """Canonical spelling byte for byte: spacing around ':', '->', ',', '=' and the LF layout."""
    source = b"hit v1 prop{point rawX;edge e:rawX->rawX;square s:e,id( rawX ),e,e;export x=e;}"
    assert render_candidate(parse_candidate(source)) == (
        b"hit v1 prop {\n"
        b"point rawX;\n"
        b"edge e : rawX -> rawX;\n"
        b"square s : e, id(rawX), e, e;\n"
        b"export x = e;\n"
        b"}\n"
    )
    assert render_candidate(Syntax("set", ())) == b"hit v1 set {\n}\n"
