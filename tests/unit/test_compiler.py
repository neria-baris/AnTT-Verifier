# BEGIN FUNCTION INDEX
# tests.unit.test_compiler.test_torus_golden_with_marked_cells() -> None | Undocumented
# tests.unit.test_compiler.test_bad_edges_are_refused() -> None | Undocumented
# tests.unit.test_compiler.test_independent_audit_rejects_mutations() -> None | Undocumented
# tests.unit.test_compiler.test_reflections_keep_raw_incidence_and_apply_inclusion(tag, wrapper, inc) -> None | Undocumented
# END FUNCTION INDEX
import pytest

from hit_verifier.compiler import compile_carrier
from hit_verifier.types import Diagram, Failure, Mark, Side


def test_torus_golden_with_marked_cells() -> None:
    edge = Side("edge", 0)
    diagram = Diagram(
        "raw",
        1,
        ((0, 0),),
        ((edge, edge, edge, edge),),
        (Mark("base", 0, 0), Mark("loop", 1, 0), Mark("face", 2, 0)),
    )
    expected = """data RRaw : Type 0 where
  RP0 : RRaw
  RE0 : (i : 𝕀) → RRaw [i = 0 ↦ RP0 | i = 1 ↦ RP0]
  RS0 : (i : 𝕀) (j : 𝕀) → RRaw [i = 0 ↦ RE0 j | i = 1 ↦ RE0 j | j = 0 ↦ RE0 i | j = 1 ↦ RE0 i]
RObj : Type 0
RObj = RRaw
RM0 : RObj
RM0 = RP0
RM1 : Path RObj RP0 RP0
RM1 = ⟨i⟩ RE0 i
RM2 : Ext (i j. RObj) [i = 0 ↦ RE0 j | i = 1 ↦ RE0 j | j = 0 ↦ RE0 i | j = 1 ↦ RE0 i]
RM2 = ⟨i j⟩ RS0 i j
"""
    assert compile_carrier(diagram, "R") == expected.encode()


def test_bad_edges_are_refused() -> None:
    for diagram in (Diagram("set", 1, ((0, 1),), (), ()), Diagram("raw", 1, ((0, 1),), (), ())):
        with pytest.raises(Failure) as error:
            compile_carrier(diagram, "C")
        assert error.value.args[0] == "INTERNAL_ERROR"


def test_independent_audit_rejects_mutations() -> None:
    from hit_verifier.compiler import audit_carrier

    edge = Side("edge", 0)
    diagram = Diagram(
        "raw",
        1,
        ((0, 0),),
        ((edge, edge, edge, edge),),
        (Mark("x", 0, 0), Mark("e", 1, 0), Mark("s", 2, 0)),
    )
    source = compile_carrier(diagram, "R")
    audit_carrier(diagram, "R", source)
    variants = [
        source.replace("i = 1 ↦ RE0 j".encode(), "i = 1 ↦ RE0 i".encode(), 1),
        source.replace(b"  RP0 : RRaw\n", b"  RP0 : RRaw\n  RP0 : RRaw\n"),
        source.replace(b"RRaw", b"CRaw", 1),
        source + b"extra\n",
        source.replace(b"RM1 =", b"RM2 =", 1),
    ]
    for variant in variants:
        with pytest.raises(Failure) as error:
            audit_carrier(diagram, "R", variant)
        assert error.value.args[0] == "INTERNAL_ERROR"


@pytest.mark.parametrize(
    ("tag", "wrapper", "inc"), [("prop", "Trunc", "propInc"), ("set", "Tr", "setInc")]
)
def test_reflections_keep_raw_incidence_and_apply_inclusion(tag, wrapper, inc) -> None:
    from dataclasses import replace

    from hit_verifier.compiler import audit_carrier

    raw = Diagram(
        "raw",
        1,
        ((0, 0), (0, 0)),
        ((Side("edge", 1), Side("edge", 1), Side("edge", 0), Side("edge", 0)),),
        (Mark("base", 0, 0), Mark("a", 1, 0), Mark("b", 1, 1), Mark("face", 2, 0)),
    )
    diagram = replace(raw, tag=tag)
    source = compile_carrier(diagram, "R")
    assert source.split(b"RObj :", 1)[0] == compile_carrier(raw, "R").split(b"RObj :", 1)[0]
    assert f"RObj = {wrapper} RRaw\n".encode() in source
    assert f"RM1 : Path RObj ({inc} RP0) ({inc} RP0)".encode() in source
    assert f"j = 0 ↦ {inc} (RE0 i)".encode() in source
    assert f"⟨i j⟩ {inc} (RS0 i j)".encode() in source
    audit_carrier(diagram, "R", source)
    for old, new in (
        (f"RObj = {wrapper} RRaw", "RObj = RRaw"),
        (f"({inc} RP0)", "RP0"),
        (f"{inc} (RE0 i)", "RE0 i"),
        (f"{inc} (RS0 i j)", "RS0 i j"),
    ):
        assert old.encode() in source
        with pytest.raises(Failure, match="carrier_audit"):
            audit_carrier(diagram, "R", source.replace(old.encode(), new.encode(), 1))
