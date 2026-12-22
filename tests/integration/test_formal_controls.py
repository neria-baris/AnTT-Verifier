# BEGIN FUNCTION INDEX
# tests.integration.test_formal_controls.test_formal_controls(tmp_path: Path) -> None | Undocumented
# tests.integration.test_formal_controls.test_a_wrong_fiber_conversion_in_the_library_is_rejected(tmp_path: Path) -> None | Undocumented
# END FUNCTION INDEX
"""Checker-backed controls on the release library: P10-P12, P16-P18, F13-F14, Q6-Q7.

The cases come from the independent V1/V3/V4 review; expected outcomes were fixed before running.
Without the approved checker every test is skipped, and a skip is not a pass.
"""

import re
from hashlib import sha256
from pathlib import Path

import pytest

from hit_verifier.types import Job
from scripts.build_release_library import build_release_library
from scripts.check_generated_proofs import checker_unavailable, development_profile, run_checker

_REASON = checker_unavailable()
pytestmark = pytest.mark.skipif(_REASON is not None, reason=_REASON or "")

_LOOP = """data U2 : Type 0 where
  u2a : U2
  u2b : U2
QGoal : Type 0
QGoal = Path U2 u2a u2a
"""
_SQUARE = (
    "(a00 : D 0 0) → (a01 : D 0 1) → (a10 : D 1 0) → (a11 : D 1 1) → "
    "(B : PathP (i. D i 0) a00 a10) → (T : PathP (i. D i 1) a01 a11) → "
    "(L : PathP (j. D 0 j) a00 a01) → (R : PathP (j. D 1 j) a10 a11) → "
    "Ext (i j. D i j) [i = 0 ↦ L @ j | i = 1 ↦ R @ j | j = 0 ↦ B @ i | j = 1 ↦ T @ i]"
)
_FILLER = """
  let sq : PathP (i. PathP (j. D i j) (B @ i) (T @ i)) L R =
        pathpOverProps (λ (i : 𝕀). PathP (j. D i j) (B @ i) (T @ i))
          (λ (i : 𝕀). pathpIsProp (λ (j : 𝕀). D i j) (λ (j : 𝕀). SETS) (B @ i) (T @ i)) L R in
  ⟨i j⟩ (sq @ i) @ j
"""
_FIBERS = "(A B : Type 0) (f : A → B) (y : B) → "
_SPOKE = (
    "(Q : AuxCircle → Type 0) → ((s : AuxCircle) → isProp (Q s)) → Q auxBase → "
    "(s : AuxCircle) → Q s"
)
_NOT_BOTH = "finFirstNotNext nat1 (finFirst natZero) (pathCompose (Fin nat2) none"

_TORUS_REVERSED = (
    "Claim : (g : SBouquet → STorus) → IsEquiv SBouquet STorus g → "
    "Path (PairMarks STorus) (pairMarksMap SBouquet STorus g bouquetMarks) torusMarks → Empty\n"
    "Claim = λ g e h. let d : InverseData SBouquet STorus g = "
    "equivalenceInverseData SBouquet STorus g e in torusBouquetNoMarkedMap d.inverse (PROOF)\n"
)
_TORUS_MAPPED = (
    "pathApply (PairMarks STorus) (PairMarks SBouquet) (pairMarksMap STorus SBouquet d.inverse) "
    "(pairMarksMap SBouquet STorus g bouquetMarks) torusMarks h"
)
_SPHERE = (
    "Claim : (y : SSphere) (p : Path SSphere y y) → "
    "Path (SetTrunc (Path SSphere y y)) (setInc p) (setInc (pathRefl SSphere y))\nClaim = "
)

# name: (source after the library, last declaration selected; None or the required error kind)
_CONTROLS: dict[str, tuple[str, str | None]] = {
    # P12: a generic dependent square, its set hypothesis, and the PathP to Ext conversion.
    "P12_square": (
        f"Claim : (D : 𝕀 → 𝕀 → Type 0) → ((i j : 𝕀) → isSet (D i j)) → {_SQUARE}\n"
        "Claim = λ D setD a00 a01 a10 a11 B T L R." + _FILLER.replace("SETS", "setD i j"),
        None,
    ),
    "P12_without_sets": (
        f"Claim : (D : 𝕀 → 𝕀 → Type 0) → {_SQUARE}\n"
        "Claim = λ D a00 a01 a10 a11 B T L R."
        + _FILLER.replace("SETS", "propIsSet (D i j) unitIsProp"),
        "TypeMismatch",
    ),
    # P17: one nonconstant side; a filler in the raw circle would contract the loop.
    "P17_no_general_filler": (
        "Claim : Ext (i j. SCircle) [i = 0 ↦ scBase | i = 1 ↦ scBase | j = 0 ↦ scLoop i | "
        "j = 1 ↦ scBase] → Empty\n"
        "Claim = λ s. circleLoopNotRefl (⟨j⟩ ⟨i⟩ s @ i j)\n",
        None,
    ),
    # P10: the reversed marked torus pair; h moves the base along an arbitrary path.
    "P10_reversed_pair": (
        _TORUS_REVERSED.replace(
            "PROOF", "markedInverse pairMarkingKit SBouquet STorus g d bouquetMarks torusMarks h"
        ),
        None,
    ),
    "P10_without_inverse_homotopy": (
        _TORUS_REVERSED.replace(
            "PROOF",
            "pathInverse (PairMarks SBouquet) (pairMarksMap STorus SBouquet d.inverse "
            "(pairMarksMap SBouquet STorus g bouquetMarks)) "
            f"(pairMarksMap STorus SBouquet d.inverse torusMarks) ({_TORUS_MAPPED})",
        ),
        "TypeMismatch",
    ),
    # P11: loops at a variable base need the conjugation, not only the base case.
    "P11_every_base": (
        _SPHERE + "loopsTrivialAtEveryPoint SSphere ssBase sphereSection sphereSectionBeta "
        "sphereConnected\n",
        None,
    ),
    "P11_base_case_only": (
        _SPHERE + "λ y p. sectionLoops SSphere ssBase sphereSection sphereSectionBeta p\n",
        "TypeMismatch",
    ),
    # P11: the base law belongs to the chosen section, not to an arbitrary one.
    "P11_unbound_base_law": (
        "Claim : (σ : (y : SSphere) → SetTrunc (Path SSphere ssBase y)) → "
        "(p : Path SSphere ssBase ssBase) → Path (SetTrunc (Path SSphere ssBase ssBase)) "
        "(setInc p) (setInc (pathRefl SSphere ssBase))\n"
        "Claim = λ σ p. sectionLoops SSphere ssBase σ sphereSectionBeta p\n",
        "TypeMismatch",
    ),
    # P16: the spoke method needs its base case; propositionality alone would prove Empty.
    "P16_rule_gives_empty": (
        "Claim : ((P : AuxCircle → Type 0) → ((s : AuxCircle) → isProp (P s)) → "
        "(s : AuxCircle) → P s) → Empty\n"
        "Claim = λ rule. rule (λ _. Empty) (λ _. emptyIsProp) auxBase\n",
        None,
    ),
    "P16_full_method": (
        f"Claim : {_SPOKE}\n"
        "Claim = λ Q h q0 s. elim AuxCircle {0} Q q0 (pathpOverProps (λ (k : 𝕀). Q (auxLoop k)) "
        "(λ (k : 𝕀). h (auxLoop k)) q0 q0) s\n",
        None,
    ),
    "P16_loop_not_transported": (
        f"Claim : {_SPOKE}\nClaim = λ Q h q0 s. elim AuxCircle {{0}} Q q0 (⟨_⟩ q0) s\n",
        "TypeMismatch",
    ),
    # P18 and Q7: opposite contraction directions, the same underlying map.
    "P18_direct_contraction": (
        f"Claim : {_FIBERS}IsContr (Fiber A B f y) → "
        "Prim.IsContr {0} (Prim.Fiber {0} A B f y)\n"
        "Claim = λ A B f y c. record {0 = fiberToPrim A B f y c.center; "
        "1 = λ z. pathApply (Fiber A B f y) (Prim.Fiber {0} A B f y) (fiberToPrim A B f y) "
        "c.center (fiberFromPrim A B f y z) (c.contract (fiberFromPrim A B f y z))}\n",
        "TypeMismatch",
    ),
    "P18_same_map": (
        "Claim : (A B : Type 0) (f : A → B) (e : IsEquiv A B f) → "
        "Path (A → B) (namedEquivToPrim A B f e).0 f\n"
        "Claim = λ A B f e. ⟨_⟩ f\n",
        None,
    ),
    "Q7_unreversed": (
        "Claim : (A : Type 0) (c : A) (p : (x : A) → Path A c x) → Prim.IsContr {0} A\n"
        "Claim = λ A c p. record {0 = c; 1 = p}\n",
        "TypeMismatch",
    ),
    "Q7_reversed": (
        "Claim : (A : Type 0) (c : A) (p : (x : A) → Path A x c) → Prim.IsContr {0} A\n"
        "Claim = λ A c p. record {0 = c; 1 = p}\n",
        None,
    ),
    # F13 and Q6: sharing through a free lambda fails; typed let and dependent ascription work.
    "F13_free_lambda": (
        _LOOP + "Claim : QGoal\nClaim = the (U2 → QGoal) (λ x. ⟨i⟩ x) u2a\n",
        "BoundaryMismatch",
    ),
    "F13_typed_let": (
        _LOOP + "Claim : QGoal\nClaim = let x : U2 = u2a in ⟨i⟩ x\n",
        None,
    ),
    "F13_dependent": (
        _LOOP + "Claim : QGoal\nClaim = the ((x : U2) → Path U2 x x) (λ x. ⟨i⟩ x) u2a\n",
        None,
    ),
    # F14: preserving the public vertex says nothing about the full record.
    "F14_public_marking": (
        "Claim : MarkedEquiv pointMarkingKit (Fin nat2) (Fin nat2) (record {v = none}) "
        "(record {v = none})\n"
        "Claim = idMarkedEquiv pointMarkingKit (Fin nat2) (record {v = none})\n",
        None,
    ),
    "F14_full_record_refuted": (
        "Claim : (f : Fin nat2 → Fin nat2) → Path (Fin nat2) (f (some none)) none → "
        "Path (Fin nat2) (f (some none)) (some none) → Empty\n"
        f"Claim = λ f h k. {_NOT_BOTH} (f (some none)) (some none) "
        "(pathInverse (Fin nat2) (f (some none)) none h) k)\n",
        None,
    ),
}


def test_formal_controls(tmp_path: Path) -> None:
    library = build_release_library()
    jobs: dict[str, Job] = {}
    for name, (text, _) in _CONTROLS.items():
        source = library + text.encode()
        jobs[name] = Job("Claim", source, sha256(source).hexdigest())
    results = run_checker(jobs, tmp_path, development_profile(library))
    wrong: dict[str, tuple[int | None, bytes]] = {}
    for name, (_, error) in _CONTROLS.items():
        run = results[name]
        if error is None:
            good = run.code == 0 and re.search(rb"; axioms: none\npassed\n\Z", run.stdout)
        else:
            good = run.code == 1 and error.encode() in run.stderr
        if not good:
            wrong[name] = (run.code, run.stderr[:300])
    assert not wrong


# The fiber conversion inside the library itself, edited once: (old text, new text).
_CONVERSION_FAULTS = {
    "forward_contraction_reused": (
        "(pathInverse (Prim.Fiber {0} A B f y) (fiberToPrim A B f y c.center) "
        "(fiberToPrim A B f y (fiberFromPrim A B f y z)) (pathApply (Fiber A B f y) "
        "(Prim.Fiber {0} A B f y) (fiberToPrim A B f y) c.center (fiberFromPrim A B f y z) "
        "(c.contract (fiberFromPrim A B f y z))))}",
        "(pathApply (Fiber A B f y) (Prim.Fiber {0} A B f y) (fiberToPrim A B f y) c.center "
        "(fiberFromPrim A B f y z) (c.contract (fiberFromPrim A B f y z)))}",
    ),
    "witness_dropped_to_prim": (
        "record {0 = w.preimage; 1 = w.witness}",
        "record {0 = w.preimage; 1 = pathRefl B y}",
    ),
    "witness_dropped_from_prim": (
        "fiberFromPrim = λ A B f y w. record {preimage = w.0; witness = w.1}",
        "fiberFromPrim = λ A B f y w. record {preimage = w.0; witness = pathRefl B y}",
    ),
}


def test_a_wrong_fiber_conversion_in_the_library_is_rejected(tmp_path: Path) -> None:
    library = build_release_library()
    claim = b"Claim : Unit\nClaim = unit\n"
    sources = {"unchanged": library + claim}
    for name, (old, new) in _CONVERSION_FAULTS.items():
        assert library.count(old.encode()) == 1, name
        sources[name] = library.replace(old.encode(), new.encode()) + claim
    jobs = {name: Job("Claim", text, sha256(text).hexdigest()) for name, text in sources.items()}
    results = run_checker(jobs, tmp_path, development_profile(library))
    assert results["unchanged"].code == 0
    for name in _CONVERSION_FAULTS:
        assert results[name].code == 1 and re.search(
            rb"TypeMismatch|BoundaryMismatch", results[name].stderr
        ), (name, results[name].stderr[:300])
