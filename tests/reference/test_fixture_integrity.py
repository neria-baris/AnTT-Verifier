# BEGIN FUNCTION INDEX
# tests.reference.test_fixture_integrity.test_reference_fixture_manifest() -> None | Undocumented
# END FUNCTION INDEX
"""Integrity checks for the provisional, independently unreviewed controls."""

import hashlib
import json
from pathlib import Path


def test_reference_fixture_manifest() -> None:
    directory = Path(__file__).parent / "fixtures"
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["seeds"] == [1729, 2718, 31415]
    assert set(manifest["cases"]) == {f"R{number:02}" for number in range(1, 22)}
    for name, case in manifest["cases"].items():
        assert set(case["sha256"]) == {f"{name}.spec.json", f"{name}.candidate.hit"}
        for filename, expected in case["sha256"].items():
            assert hashlib.sha256((directory / filename).read_bytes()).hexdigest() == expected
        json.loads((directory / f"{name}.spec.json").read_text(encoding="utf-8"))
    assert [
        (manifest["cases"][name]["status"], manifest["cases"][name]["mathematical_truth"])
        for name in ("R12", "R13", "R14")
    ] == [("UNKNOWN", "false"), ("UNKNOWN", "true"), ("UNKNOWN", "false")]
