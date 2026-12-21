# BEGIN FUNCTION INDEX
# tests.reference.independent.test_v0_independent_controls._candidate(name: str) -> tuple[str, list[str], list[tuple[str, str]], dict[str, str]] | Undocumented
# tests.reference.independent.test_v0_independent_controls._classes(points: list[str], edges: list[tuple[str, str]], prop: bool) -> dict[str, int] | Undocumented
# tests.reference.independent.test_v0_independent_controls._direction(classes_a, classes_b, marks_a, marks_b) -> str | Undocumented
# tests.reference.independent.test_v0_independent_controls.test_checksums_match_manifest_independently() -> None | Undocumented
# tests.reference.independent.test_v0_independent_controls.test_truth_counts_and_intervention_identities() -> None | Undocumented
# tests.reference.independent.test_v0_independent_controls.test_spec_shapes_and_slot_coverage() -> None | Undocumented
# tests.reference.independent.test_v0_independent_controls.test_set_level_direction_by_component_criterion(name: str) -> None | Undocumented
# END FUNCTION INDEX
"""Independent V0 checks: fixture checksums and hand-derived set-level directions.

Expected directions are written by hand from docs/mathematical-specification.md and
the reference inputs. No production module and no solver output is used.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

# Hand-derived expected direction per case (see V0-review.md).
EXPECTED = {
    "R01": "VERIFIED", "R02": "VERIFIED", "R03": "REFUTED", "R04": "REFUTED",
    "R05": "REFUTED", "R06": "REFUTED", "R07": "VERIFIED", "R08": "REFUTED",
    "R09": "REFUTED", "R10": "VERIFIED", "R11": "VERIFIED", "R12": "UNKNOWN",
    "R13": "UNKNOWN", "R14": "UNKNOWN", "R15": "INVALID_TYPE",
    "R16": "INVALID_SYNTAX", "R17": "UNSUPPORTED", "R18": "TIMEOUT",
    "R19": "INTERNAL_ERROR", "R20": "VERIFIED", "R21": "VERIFIED",
}  # fmt: skip

# Mathematical truth of the underlying statement (None where not applicable).
TRUTH = {
    "R01": True, "R02": True, "R03": False, "R04": False, "R05": False,
    "R06": False, "R07": True, "R08": False, "R09": False, "R10": True,
    "R11": True, "R12": False, "R13": True, "R14": False, "R20": True,
    "R21": True,
}  # fmt: skip

SET_LEVEL = ("R06", "R07", "R08", "R09", "R10", "R20", "R21")


def _candidate(name: str) -> tuple[str, list[str], list[tuple[str, str]], dict[str, str]]:
    text = (FIXTURES / f"{name}.candidate.hit").read_text(encoding="utf-8")
    tag = re.match(r"hit v1 (\w+) \{", text).group(1)  # type: ignore[union-attr]
    points = re.findall(r"point (\w+);", text)
    edges = [(s, t) for s, t in re.findall(r"edge \w+ ?: ?(\w+) ?-> ?(\w+);", text)]
    exports = dict(re.findall(r"export (\w+) ?= ?(\w+);", text))
    return tag, points, edges, exports


def _classes(points: list[str], edges: list[tuple[str, str]], prop: bool) -> dict[str, int]:
    label = {p: i for i, p in enumerate(points)}
    changed = True
    while changed:
        changed = False
        for s, t in edges:
            low = min(label[s], label[t])
            if label[s] != low or label[t] != low:
                label[s] = label[t] = low
                changed = True
    if prop:
        return {p: 0 for p in points}
    return label


def _direction(classes_a, classes_b, marks_a, marks_b) -> str:
    if len(set(classes_a.values())) != len(set(classes_b.values())):
        return "REFUTED"
    slots = list(marks_a)
    for v in slots:
        for w in slots:
            same_a = classes_a[marks_a[v]] == classes_a[marks_a[w]]
            same_b = classes_b[marks_b[v]] == classes_b[marks_b[w]]
            if same_a != same_b:
                return "REFUTED"
    return "VERIFIED"


def test_checksums_match_manifest_independently() -> None:
    manifest = json.loads((FIXTURES / "manifest.json").read_bytes())
    assert sorted(manifest["cases"]) == [f"R{n:02}" for n in range(1, 22)]
    for name, case in manifest["cases"].items():
        for filename, expected in case["sha256"].items():
            digest = hashlib.sha256((FIXTURES / filename).read_bytes()).hexdigest()
            assert digest == expected, filename
        assert case["status"] == EXPECTED[name], name


def test_truth_counts_and_intervention_identities() -> None:
    sixteen = [k for k in TRUTH]
    assert len(sixteen) == 16
    assert sum(1 for k in sixteen if TRUTH[k]) == 8
    assert sum(1 for k in sixteen if not TRUTH[k]) == 8
    read = lambda n, kind: (FIXTURES / f"{n}.{kind}").read_bytes()  # noqa: E731
    for n in ("R18", "R19"):
        assert read(n, "spec.json") == read("R01", "spec.json")
        assert read(n, "candidate.hit") == read("R01", "candidate.hit")
    assert read("R15", "candidate.hit") == read("R03", "candidate.hit")
    assert read("R15", "spec.json") == read("R02", "spec.json")


def test_spec_shapes_and_slot_coverage() -> None:
    for n in range(1, 22):
        name = f"R{n:02}"
        spec = json.loads((FIXTURES / f"{name}.spec.json").read_bytes())
        assert spec["v"] == 1 and spec["mode"] == "equivalence"
        assert spec["tag"] in {"raw", "set", "prop"}
    # R02 (all slots exported) is complete; R15 (same spec) lacks the face slot.
    spec = json.loads((FIXTURES / "R15.spec.json").read_bytes())
    slots = {slot for slot, _ in spec["marks"]}
    assert slots - set(_candidate("R15")[3]) == {"face"}
    spec = json.loads((FIXTURES / "R02.spec.json").read_bytes())
    assert {slot for slot, _ in spec["marks"]} == set(_candidate("R02")[3])


@pytest.mark.parametrize("name", SET_LEVEL)
def test_set_level_direction_by_component_criterion(name: str) -> None:
    spec = json.loads((FIXTURES / f"{name}.spec.json").read_bytes())
    tag_b, pts_b, edges_b, exports_b = _candidate(name)
    classes_a = _classes(
        spec["points"], [(s, t) for _, s, t in spec["edges"]], spec["tag"] == "prop"
    )
    classes_b = _classes(pts_b, edges_b, tag_b == "prop")
    marks_a = {slot: v for slot, v in spec["marks"]}
    assert set(marks_a) == set(exports_b)
    assert _direction(classes_a, classes_b, marks_a, exports_b) == EXPECTED[name]
