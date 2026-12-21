# BEGIN FUNCTION INDEX
# tests.unit.test_specification.test_invalid_reference_precedes_slot_comparison(marks: tuple[Mark, ...]) -> None | Undocumented
# tests.unit.test_specification.test_specification_counts_before_expansion() -> None | Supporting A9 (duplicate names; the exact A9 case is test_a9_*).
# tests.unit.test_specification.test_reject_malformed_internal_diagram(candidate: Diagram) -> None | Supporting A11: bool count, bad tag, list edges and unordered marks in a forged Diagram.
# tests.unit.test_specification.test_rejects_forged_negative_index() -> None | Supporting A11: negative mark index in a forged Diagram.
# tests.unit.test_specification.test_reference_specifications() -> None | Loads all 21 reference specs (supporting A1/A2; no assertion ID claimed).
# tests.unit.test_specification.test_reject_bad_specification(source: bytes, status: str) -> None | A2 (duplicate key, bool v, extra key), A3 (edge slot without endpoint slots), A4 (v=2).
# tests.unit.test_specification._spec(**overrides: object) -> bytes | Undocumented
# tests.unit.test_specification._candidate(source: str) -> Diagram | Undocumented
# tests.unit.test_specification._load_failure(source: bytes) -> Failure | Undocumented
# tests.unit.test_specification._bind_failure(spec: Specification, candidate: Diagram) -> Failure | Undocumented
# tests.unit.test_specification.test_a1_minimal_specification_has_one_point_and_raw_byte_digest() -> None | A1: seven keys, one point, nothing else; count 1 and digest of the raw bytes.
# tests.unit.test_specification.test_a2_schema_violations_are_invalid_syntax_at_spec(source: bytes) -> None | A2: duplicate tag, NaN, trailing document, extra theorem key, BOM, bad UTF-8, arity.
# tests.unit.test_specification.test_a3_contradictory_or_unclosed_slots_are_invalid_type(overrides: dict[str, object]) -> None | A3: one slot with two targets, edge slot lacking an endpoint slot, shared targets.
# tests.unit.test_specification.test_a4_extensions_are_unsupported(overrides: dict[str, object]) -> None | A4: v=2, mode initiality, groupoid, 65 points (and 129 edges).
# tests.unit.test_specification.test_a5_reflection_tag_changes_the_target_record() -> None | A5: same reference constant, vary raw, set and prop; distinct target records.
# tests.unit.test_specification.test_a6_private_structure_does_not_affect_binding() -> None | A6: extra private vertex linked by an edge in the set example; bind succeeds.
# tests.unit.test_specification.test_a7_public_interface_mismatch_is_invalid_type(spec: bytes, candidate: str) -> None | A7: missing mark, extra mark, reversed endpoints, wrong dimension, loop for constant.
# tests.unit.test_specification.test_a7_matching_interfaces_bind() -> None | A7 control: the unmodified candidates for both specifications bind.
# tests.unit.test_specification.test_a8_candidates_cannot_change_the_sealed_specification() -> None | A8: varying the candidate after loading leaves spec digest and fields identical.
# tests.unit.test_specification.test_r15_incomplete_public_interface_is_invalid_type_at_bind() -> None | R15: candidate omits the exported face; INVALID_TYPE at bind.
# tests.unit.test_specification.test_r16_missing_semicolon_is_invalid_syntax_at_parse() -> None | R16: missing terminal after a point; INVALID_SYNTAX at parse, spec still loads.
# tests.unit.test_specification.test_r17_groupoid_tag_is_unsupported_at_parse() -> None | R17: groupoid-tagged candidate is recognized and UNSUPPORTED at parse.
# tests.unit.test_specification._large_point_spec() -> bytes | Undocumented
# tests.unit.test_specification.test_a9_large_valid_json_is_counted_before_expansion_or_printing(monkeypatch: pytest.MonkeyPatch) -> None | A9: 5500 points (42,976 bytes) fit the wire limit; UNSUPPORTED at spec, nothing printed.
# tests.unit.test_specification.test_a9_large_valid_json_is_counted_before_expansion_or_printing.<locals>.forbidden(*_: object, **__: object) -> object | Undocumented
# tests.unit.test_specification._frontend_profile() -> Profile | Undocumented
# tests.unit.test_specification._no_runtime(profile: Profile) -> None | Frontend-only substitute for runtime authentication (cannot issue evidence).
# tests.unit.test_specification.test_a10_validator_fault_is_not_recoded_as_malformed_json(monkeypatch: pytest.MonkeyPatch, fault: type[Exception]) -> None | A10: a non-validation fault after JSON decoding gives INTERNAL_ERROR, never INVALID_SYNTAX.
# tests.unit.test_specification.test_a10_validator_fault_is_not_recoded_as_malformed_json.<locals>.broken(*_: object, **__: object) -> object | Undocumented
# tests.unit.test_specification.test_a10_later_trusted_stage_fault_gives_internal_error_without_candidate_phase(monkeypatch: pytest.MonkeyPatch) -> None | A10: a fault inside reference normalization (after scalar validation) stops at spec.
# tests.unit.test_specification.test_a10_later_trusted_stage_fault_gives_internal_error_without_candidate_phase.<locals>.broken(*_: object, **__: object) -> object | Undocumented
# tests.unit.test_specification.test_a11_forged_diagram_is_internal_error_before_use(name: str, position: str) -> None | A11: negative index, bool coordinate, wrong arity or unordered marks; both arguments.
# tests.unit.test_specification.run_optimized(script: str) -> subprocess.CompletedProcess[str] | Run a script under python -O with the project source importable; bounded to 120 s.
# tests.unit.test_specification.test_a11_forged_diagram_is_rejected_under_python_optimization() -> None | A11: the same forged Diagrams give INTERNAL_ERROR with asserts stripped (python -O).
# END FUNCTION INDEX
import hashlib
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import cast

import pytest

from hit_verifier import orchestrator, specification
from hit_verifier.candidate import parse_candidate
from hit_verifier.normalization import normalize_presentation
from hit_verifier.specification import bind_public_interface, load_specification
from hit_verifier.types import Diagram, Failure, Limits, Mark, Profile, Side, Specification, Tag


@pytest.mark.parametrize("marks", [(Mark("e", 1, 0),), (Mark("a", 0, 0), Mark("b", 0, 0))])
def test_invalid_reference_precedes_slot_comparison(marks: tuple[Mark, ...]) -> None:
    reference = Diagram("raw", 1, ((0, 0),), (), marks)
    with pytest.raises(Failure) as error:
        bind_public_interface(Specification(reference, "digest"), Diagram("raw", 1, (), (), ()))
    assert error.value.args[:2] == ("INTERNAL_ERROR", "bind")


def test_specification_counts_before_expansion() -> None:
    """Supporting A9 (duplicate names; the exact A9 case is test_a9_*)."""
    from hit_verifier.specification import load_specification

    source = json.dumps(
        dict(
            v=1, mode="equivalence", tag="raw", points=["p"] * 5500, edges=[], squares=[], marks=[]
        ),
        separators=(",", ":"),
    ).encode()
    with pytest.raises(Failure) as error:
        load_specification(source)
    assert error.value.args[:2] == ("UNSUPPORTED", "spec")


@pytest.mark.parametrize(
    "candidate",
    [
        Diagram("raw", True, (), (), ()),
        Diagram(cast(Tag, "bogus"), 1, (), (), ()),
        Diagram("raw", 1, ((False, False),), (), ()),
        Diagram("raw", 1, cast(tuple[tuple[int, int], ...], []), (), ()),
        Diagram("raw", 1, (), (), (Mark("z", 0, 0), Mark("a", 0, 0))),
    ],
)
def test_reject_malformed_internal_diagram(candidate: Diagram) -> None:
    """Supporting A11: bool count, bad tag, list edges and unordered marks in a forged Diagram."""
    with pytest.raises(Failure) as error:
        bind_public_interface(Specification(Diagram("raw", 1, (), (), ()), "digest"), candidate)
    assert error.value.args[:2] == ("INTERNAL_ERROR", "bind")


def test_rejects_forged_negative_index() -> None:
    """Supporting A11: negative mark index in a forged Diagram."""
    reference = Diagram("raw", 1, (), (), (Mark("x", 0, 0),))
    candidate = Diagram("raw", 1, (), (), (Mark("x", 0, -1),))
    with pytest.raises(Failure) as error:
        bind_public_interface(Specification(reference, "digest"), candidate)
    assert error.value.args[0] == "INTERNAL_ERROR"


def test_reference_specifications() -> None:
    """Loads all 21 reference specs (supporting A1/A2; no assertion ID claimed)."""
    from pathlib import Path

    from hit_verifier.specification import load_specification

    directory = Path(__file__).parents[1] / "reference" / "fixtures"
    for number in range(1, 22):
        source = (directory / f"R{number:02}.spec.json").read_bytes()
        specification = load_specification(source)
        assert len(specification.digest) == 64


@pytest.mark.parametrize(
    "source,status",
    [
        (b'{"v":1,"v":1}', "INVALID_SYNTAX"),
        (
            b'{"v":true,"mode":"equivalence","tag":"raw","points":["p"],"edges":[],"squares":[],"marks":[]}',
            "INVALID_SYNTAX",
        ),
        (
            b'{"v":1,"mode":"equivalence","tag":"raw","points":["p"],"edges":[],"squares":[],"marks":[],"extra":0}',
            "INVALID_SYNTAX",
        ),
        (
            b'{"v":1,"mode":"equivalence","tag":"raw","points":["p"],"edges":[["e","p","p"]],"squares":[],"marks":[["m","e"]]}',
            "INVALID_TYPE",
        ),
        (
            b'{"v":2,"mode":"equivalence","tag":"raw","points":["p"],"edges":[],"squares":[],"marks":[]}',
            "UNSUPPORTED",
        ),
    ],
)
def test_reject_bad_specification(source: bytes, status: str) -> None:
    """A2 (duplicate key, bool v, extra key), A3 (edge slot without endpoint slots), A4 (v=2)."""
    from hit_verifier.specification import load_specification

    with pytest.raises(Failure) as error:
        load_specification(source)
    assert error.value.args[:2] == (status, "spec")


def _spec(**overrides: object) -> bytes:
    document: dict[str, object] = dict(
        v=1, mode="equivalence", tag="raw", points=["p"], edges=[], squares=[], marks=[]
    )
    document.update(overrides)
    return json.dumps(document, separators=(",", ":")).encode()


def _candidate(source: str) -> Diagram:
    return normalize_presentation(parse_candidate(source.encode()))


def _load_failure(source: bytes) -> Failure:
    with pytest.raises(Failure) as error:
        load_specification(source)
    return error.value


def _bind_failure(spec: Specification, candidate: Diagram) -> Failure:
    with pytest.raises(Failure) as error:
        bind_public_interface(spec, candidate)
    return error.value


def test_a1_minimal_specification_has_one_point_and_raw_byte_digest() -> None:
    """A1: seven keys, one point, nothing else; count 1 and digest of the raw bytes."""
    source = (
        b'{"v":1,"mode":"equivalence","tag":"raw","points":["p"],'
        b'"edges":[],"squares":[],"marks":[]}'
    )
    specification = load_specification(source)
    assert specification.reference == Diagram("raw", 1, (), (), ())
    assert specification.digest == hashlib.sha256(source).hexdigest()
    pretty = json.dumps(json.loads(source), indent=2).encode()
    assert (
        load_specification(pretty).digest
        == hashlib.sha256(pretty).hexdigest()
        != specification.digest
    )


@pytest.mark.parametrize(
    "source",
    [
        b'{"v":1,"mode":"equivalence","tag":"raw","tag":"set","points":["p"],"edges":[],"squares":[],"marks":[]}',
        b'{"v":NaN,"mode":"equivalence","tag":"raw","points":["p"],"edges":[],"squares":[],"marks":[]}',
        b'{"v":1,"mode":"equivalence","tag":"raw","points":["p"],"edges":[],"squares":[],"marks":[]} {}',
        b'{"v":1,"mode":"equivalence","tag":"raw","points":["p"],"edges":[],"squares":[],"marks":[]}0',
        b'{"v":1,"mode":"equivalence","tag":"raw","points":["p"],"edges":[],"squares":[],"theorem":[]}',
        b'{"v":1,"mode":"equivalence","tag":"raw","points":["p"],"edges":[],"squares":[],"marks":[],"theorem":"x"}',
        b'\xef\xbb\xbf{"v":1,"mode":"equivalence","tag":"raw","points":["p"],"edges":[],"squares":[],"marks":[]}',
        b'{"v":1.0,"mode":"equivalence","tag":"raw","points":["p"],"edges":[],"squares":[],"marks":[]}',
        b'{"v":1,"mode":"equivalence","tag":"raw","points":["p\xff"],"edges":[],"squares":[],"marks":[]}',
        b'{"v":1,"mode":"equivalence","tag":"raw","points":["p"],"edges":[],"squares":[],"marks":[["a","b","c"]]}',
        b"[]",
        b"",
    ],
)
def test_a2_schema_violations_are_invalid_syntax_at_spec(source: bytes) -> None:
    """A2: duplicate tag, NaN, trailing document, extra theorem key, BOM, bad UTF-8, arity."""
    failure = _load_failure(source)
    assert failure.args[:2] == ("INVALID_SYNTAX", "spec")


@pytest.mark.parametrize(
    "overrides",
    [
        dict(points=["p", "q"], marks=[["x", "p"], ["x", "q"]]),
        dict(points=["p"], edges=[["e", "p", "p"]], marks=[["m", "e"]]),
        dict(points=["p"], marks=[["x", "p"], ["y", "p"]]),
        dict(points=["p"], marks=[["x", "ghost"]]),
        dict(points=["p"], edges=[["e", "p", "ghost"]]),
        dict(points=[]),
    ],
)
def test_a3_contradictory_or_unclosed_slots_are_invalid_type(overrides: dict[str, object]) -> None:
    """A3: one slot with two targets, edge slot lacking an endpoint slot, shared targets."""
    failure = _load_failure(_spec(**overrides))
    assert failure.args[:2] == ("INVALID_TYPE", "spec")


@pytest.mark.parametrize(
    "overrides",
    [
        dict(v=2),
        dict(v=0),
        dict(mode="initiality"),
        dict(tag="groupoid"),
        dict(points=[f"p{n}" for n in range(65)]),
        dict(points=["p"], edges=[["e", "p", "p"]] * 129),
    ],
)
def test_a4_extensions_are_unsupported(overrides: dict[str, object]) -> None:
    """A4: v=2, mode initiality, groupoid, 65 points (and 129 edges)."""
    failure = _load_failure(_spec(**overrides))
    assert failure.args[:2] == ("UNSUPPORTED", "spec")


def test_a5_reflection_tag_changes_the_target_record() -> None:
    """A5: same reference constant, vary raw, set and prop; distinct target records."""
    specs = {tag: load_specification(_spec(tag=tag)) for tag in ("raw", "set", "prop")}
    assert {tag: s.reference.tag for tag, s in specs.items()} == {tag: tag for tag in specs}
    assert len({s.digest for s in specs.values()}) == 3
    assert len({s.reference for s in specs.values()}) == 3
    for tag, spec in specs.items():
        for candidate_tag in specs:
            candidate = _candidate(f"hit v1 {candidate_tag} {{ point q; }}")
            problem = bind_public_interface(spec, candidate)
            assert problem.spec.reference.tag == tag
            assert problem.candidate.tag == candidate_tag


def test_a6_private_structure_does_not_affect_binding() -> None:
    """A6: extra private vertex linked by an edge in the set example; bind succeeds."""
    spec = load_specification(_spec(tag="set", marks=[["x", "p"]]))
    candidate = _candidate(
        "hit v1 set { point p; point hidden; edge junk : p -> hidden; export x = p; }"
    )
    assert bind_public_interface(spec, candidate).candidate is candidate
    private_spec = load_specification(
        _spec(tag="set", points=["p", "w"], edges=[["j", "p", "w"]], marks=[["x", "p"]])
    )
    assert bind_public_interface(private_spec, candidate).spec is private_spec


EDGE_SPEC = _spec(
    points=["p", "q"],
    edges=[["e", "p", "q"]],
    marks=[["x", "p"], ["y", "q"], ["m", "e"]],
)
CONSTANT_SPEC = _spec(
    squares=[["f", "id(p)", "id(p)", "id(p)", "id(p)"]], marks=[["x", "p"], ["face", "f"]]
)


@pytest.mark.parametrize(
    ("spec", "candidate"),
    [
        (EDGE_SPEC, "point p; point q; edge e : p -> q; export x = p; export y = q;"),
        (
            EDGE_SPEC,
            "point p; point q; edge e : p -> q; export x = p; export y = q; export m = e; export z = p;",
        ),
        (EDGE_SPEC, "point p; point q; edge e : q -> p; export x = p; export y = q; export m = e;"),
        (EDGE_SPEC, "point p; point q; edge e : p -> q; export x = p; export y = p; export m = e;"),
        (EDGE_SPEC, "point p; point q; export x = p; export y = q; export m = p;"),
        (
            CONSTANT_SPEC,
            "point p; edge a : p -> p; square s : a, a, a, a; export x = p; export face = s;",
        ),
        (CONSTANT_SPEC, "point p; export x = p; export face = p;"),
    ],
)
def test_a7_public_interface_mismatch_is_invalid_type(spec: bytes, candidate: str) -> None:
    """A7: missing mark, extra mark, reversed endpoints, wrong dimension, loop for constant."""
    failure = _bind_failure(load_specification(spec), _candidate(f"hit v1 raw {{ {candidate} }}"))
    assert failure.args[:2] == ("INVALID_TYPE", "bind")


def test_a7_matching_interfaces_bind() -> None:
    """A7 control: the unmodified candidates for both specifications bind."""
    edge = "point p; point q; edge e : p -> q; export x = p; export y = q; export m = e;"
    constant = "point p; square s : id(p), id(p), id(p), id(p); export x = p; export face = s;"
    bind_public_interface(load_specification(EDGE_SPEC), _candidate(f"hit v1 raw {{ {edge} }}"))
    bind_public_interface(
        load_specification(CONSTANT_SPEC), _candidate(f"hit v1 raw {{ {constant} }}")
    )


def test_a8_candidates_cannot_change_the_sealed_specification() -> None:
    """A8: varying the candidate after loading leaves spec digest and fields identical."""
    specification = load_specification(EDGE_SPEC)
    snapshot = (specification.reference, specification.digest, hash(specification.reference))
    candidates = [
        "point p; point q; edge e : p -> q; export x = p; export y = q; export m = e;",
        "point p; point q; point r; edge e : p -> q; edge g : r -> r; export x = p; export y = q; export m = e;",
        "point p; point q; edge e : q -> p; export x = p; export y = q; export m = e;",
        "point p; export x = p;",
    ]
    for candidate in candidates:
        try:
            bind_public_interface(specification, _candidate(f"hit v1 set {{ {candidate} }}"))
        except Failure:
            pass
        assert (
            specification.reference,
            specification.digest,
            hash(specification.reference),
        ) == snapshot
    assert load_specification(EDGE_SPEC) == specification


FIXTURES = Path(__file__).parents[1] / "reference" / "fixtures"


def test_r15_incomplete_public_interface_is_invalid_type_at_bind() -> None:
    """R15: candidate omits the exported face; INVALID_TYPE at bind."""
    specification = load_specification((FIXTURES / "R15.spec.json").read_bytes())
    candidate = normalize_presentation(
        parse_candidate((FIXTURES / "R15.candidate.hit").read_bytes())
    )
    failure = _bind_failure(specification, candidate)
    assert failure.args == ("INVALID_TYPE", "bind", "public_slots")


def test_r16_missing_semicolon_is_invalid_syntax_at_parse() -> None:
    """R16: missing terminal after a point; INVALID_SYNTAX at parse, spec still loads."""
    load_specification((FIXTURES / "R16.spec.json").read_bytes())
    with pytest.raises(Failure) as error:
        parse_candidate((FIXTURES / "R16.candidate.hit").read_bytes())
    assert error.value.args[:2] == ("INVALID_SYNTAX", "parse")


def test_r17_groupoid_tag_is_unsupported_at_parse() -> None:
    """R17: groupoid-tagged candidate is recognized and UNSUPPORTED at parse."""
    load_specification((FIXTURES / "R17.spec.json").read_bytes())
    with pytest.raises(Failure) as error:
        parse_candidate((FIXTURES / "R17.candidate.hit").read_bytes())
    assert error.value.args[:2] == ("UNSUPPORTED", "parse")


def _large_point_spec() -> bytes:
    document = dict(
        v=1,
        mode="equivalence",
        tag="raw",
        points=[f"a{n}" for n in range(5500)],
        edges=[],
        squares=[],
        marks=[],
    )
    return json.dumps(document, separators=(",", ":")).encode()


def test_a9_large_valid_json_is_counted_before_expansion_or_printing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A9: 5500 points (42,976 bytes) fit the wire limit; UNSUPPORTED at spec, nothing printed."""
    source = _large_point_spec()
    assert len(source) == 42976 < 65536

    def forbidden(*_: object, **__: object) -> object:
        raise AssertionError("expansion or printing reached before the count check")

    monkeypatch.setattr(specification, "normalize_presentation", forbidden)
    monkeypatch.setattr("hit_verifier.candidate.render_candidate", forbidden)
    monkeypatch.setattr("hit_verifier.normalization.render_candidate", forbidden)
    assert _load_failure(source).args == ("UNSUPPORTED", "spec", "shape_limit")
    # Exactly at the cap the same document is still expanded.
    monkeypatch.undo()
    at_cap = json.loads(source)
    at_cap["points"] = at_cap["points"][:64]
    assert load_specification(json.dumps(at_cap).encode()).reference.points == 64


def _frontend_profile() -> Profile:
    return Profile(
        "3237c1496bb7566637d2bacf51c67d8c984d4e56",
        "0" * 64,
        hashlib.sha256(b"").hexdigest(),
        "test",
        "2" * 64,
        Limits(60000, 4294967296, 10000000, 4194304),
    )


def _no_runtime(profile: Profile) -> None:
    """Frontend-only substitute for runtime authentication (cannot issue evidence)."""


class _InjectedFault(Exception):
    pass


@pytest.mark.parametrize("fault", [_InjectedFault, RuntimeError, ValueError, RecursionError])
def test_a10_validator_fault_is_not_recoded_as_malformed_json(
    monkeypatch: pytest.MonkeyPatch, fault: type[Exception]
) -> None:
    """A10: a non-validation fault after JSON decoding gives INTERNAL_ERROR, never INVALID_SYNTAX."""

    def broken(*_: object, **__: object) -> object:
        raise fault("injected")

    monkeypatch.setattr(specification._SpecificationInput, "model_validate", broken)  # pyright: ignore[reportPrivateUsage]
    with pytest.raises(fault):
        load_specification(_spec())
    monkeypatch.setattr(orchestrator, "authenticate_runtime", _no_runtime)
    result = orchestrator.verify(_spec(), b"hit v1 raw { point p; }", b"", _frontend_profile())
    assert result.status == "INTERNAL_ERROR"
    assert [event.phase for event in result.events] == ["spec"]
    assert not result.runs and result.evidence is None


def test_a10_later_trusted_stage_fault_gives_internal_error_without_candidate_phase(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A10: a fault inside reference normalization (after scalar validation) stops at spec."""

    def broken(*_: object, **__: object) -> object:
        raise RuntimeError("injected")

    monkeypatch.setattr(specification, "normalize_presentation", broken)
    monkeypatch.setattr(orchestrator, "authenticate_runtime", _no_runtime)
    result = orchestrator.verify(_spec(), b"hit v1 raw { point p; }", b"", _frontend_profile())
    assert result.status == "INTERNAL_ERROR"
    assert [event.phase for event in result.events] == ["spec"]
    assert not result.runs and result.evidence is None


_ONE_POINT = Diagram("raw", 1, (), (), ())
_FORGED = {
    "negative_edge_endpoint": Diagram("raw", 1, ((0, -1),), (), ()),
    "negative_square_side": Diagram(
        "raw",
        1,
        (),
        ((Side("vertex", -1), Side("vertex", -1), Side("vertex", -1), Side("vertex", -1)),),
        (),
    ),
    "negative_mark_index": Diagram("raw", 1, (), (), (Mark("x", 0, -1),)),
    "bool_coordinate": Diagram("raw", 1, ((False, False),), (), ()),
    "bool_point_count": Diagram("raw", cast(int, True), (), (), ()),
    "edge_arity_three": Diagram("raw", 1, cast(tuple[tuple[int, int], ...], ((0, 0, 0),)), (), ()),
    "square_arity_three": Diagram(
        "raw",
        1,
        (),
        cast(tuple[tuple[Side, Side, Side, Side], ...], ((Side("vertex", 0),) * 3,)),
        (),
    ),
    "unordered_marks": Diagram("raw", 1, (), (), (Mark("z", 0, 0), Mark("a", 0, 0))),
    "list_marks": Diagram("raw", 1, (), (), cast(tuple[Mark, ...], [])),
}


@pytest.mark.parametrize("name", sorted(_FORGED))
@pytest.mark.parametrize("position", ["reference", "candidate"])
def test_a11_forged_diagram_is_internal_error_before_use(name: str, position: str) -> None:
    """A11: negative index, bool coordinate, wrong arity or unordered marks; both arguments."""
    forged = _FORGED[name]
    reference, candidate = (forged, _ONE_POINT) if position == "reference" else (_ONE_POINT, forged)
    failure = _bind_failure(Specification(reference, "digest"), candidate)
    assert failure.args == ("INTERNAL_ERROR", "bind", "invalid_internal_diagram")


_OPTIMIZED_SCRIPT = textwrap.dedent(
    """
    import sys
    from typing import cast
    assert not __debug__
    from hit_verifier.specification import bind_public_interface
    from hit_verifier.types import Diagram, Failure, Mark, Side, Specification
    one = Diagram("raw", 1, (), (), ())
    forged = [
        Diagram("raw", 1, ((0, -1),), (), ()),
        Diagram("raw", 1, (), ((Side("vertex", -1),) * 4,), ()),
        Diagram("raw", 1, (), (), (Mark("x", 0, -1),)),
        Diagram("raw", 1, ((False, False),), (), ()),
        Diagram("raw", True, (), (), ()),
        Diagram("raw", 1, ((0, 0, 0),), (), ()),
        Diagram("raw", 1, (), ((Side("vertex", 0),) * 3,), ()),
        Diagram("raw", 1, (), (), (Mark("z", 0, 0), Mark("a", 0, 0))),
    ]
    for diagram in forged:
        for pair in ((diagram, one), (one, diagram)):
            try:
                bind_public_interface(Specification(pair[0], "d"), pair[1])
            except Failure as error:
                assert error.args[0] == "INTERNAL_ERROR", error.args
            else:
                sys.exit("forged diagram accepted: %r" % (diagram,))
    print("ok")
    """
)


def run_optimized(script: str) -> subprocess.CompletedProcess[str]:
    """Run a script under python -O with the project source importable; bounded to 120 s."""
    root = Path(__file__).resolve().parents[2]
    env = {**os.environ, "PYTHONPATH": str(root / "src")}
    return subprocess.run(
        [sys.executable, "-O", "-c", script],
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
        cwd=root,
        check=False,
    )


def test_a11_forged_diagram_is_rejected_under_python_optimization() -> None:
    """A11: the same forged Diagrams give INTERNAL_ERROR with asserts stripped (python -O)."""
    completed = run_optimized(_OPTIMIZED_SCRIPT)
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == "ok"
