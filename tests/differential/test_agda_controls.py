# BEGIN FUNCTION INDEX
# tests.differential.test_agda_controls.controls(tmp_path_factory: pytest.TempPathFactory) -> Path | Undocumented
# tests.differential.test_agda_controls.check(controls: Path, name: str) -> tuple[int, str] | Undocumented
# tests.differential.test_agda_controls.test_control_is_proved_and_its_damaged_copy_is_not(controls: Path, case: str) -> None | Undocumented
# tests.differential.test_agda_controls.test_postulates_and_holes_are_rejected(controls: Path, body: str, expected: str) -> None | Undocumented
# tests.differential.test_agda_controls.test_sources_use_only_the_official_library_and_state_the_frozen_polarity() -> None | Undocumented
# END FUNCTION INDEX
"""Check the Cubical Agda controls: XA2-XA4 and XA6 of docs/test-plans/differential.md.

Needs Agda 2.8.0 at agda/agda and the cubical library 0.9 at cubical/cubical under
HIT_VERIFIER_AGDA (default ~/agda-control); elsewhere every test skips, and a skip is not a pass.
The controls state their theorems on their own; a separate reader compares them with AnTT.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SOURCES = Path(__file__).parent
CASES = ("R01", "R02", "R03", "R04", "R05", "R06", "R07", "R09", "R21")
NEGATED = ("R03", "R04", "R05", "R06", "R09")
ROOT = Path(os.environ.get("HIT_VERIFIER_AGDA", Path.home() / "agda-control"))
AGDA = ROOT / "agda/agda"
needs_agda = pytest.mark.skipif(
    os.name != "posix" or not AGDA.is_file(), reason="Agda is not installed"
)


@pytest.fixture(scope="module")
def controls(tmp_path_factory: pytest.TempPathFactory) -> Path:
    version = subprocess.run([AGDA, "--version"], capture_output=True, text=True, check=True)
    assert version.stdout.startswith("Agda version 2.8.0\n")
    folder = tmp_path_factory.mktemp("agda") / "controls"
    ignored = shutil.ignore_patterns("__pycache__", "*.py", "*.md")
    shutil.copytree(SOURCES, folder, ignore=ignored)
    library = ROOT / "cubical/cubical/cubical.agda-lib"
    assert library.read_text().startswith("name: cubical-0.9\n")
    (folder / "libraries").write_text(f"{library}\n")
    return folder


def check(controls: Path, name: str) -> tuple[int, str]:
    command = [AGDA, f"--library-file={controls / 'libraries'}", f"{name}.agda"]
    result = subprocess.run(
        command, cwd=controls, capture_output=True, text=True, timeout=600, check=False
    )
    return result.returncode, result.stdout


@needs_agda
@pytest.mark.parametrize("case", CASES)
def test_control_is_proved_and_its_damaged_copy_is_not(controls: Path, case: str) -> None:
    code, output = check(controls, case)
    assert code == 0, output
    code, output = check(controls, f"negative/{case}")
    assert code == 42 and "[UnequalTerms]" in output, output


@needs_agda
@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("postulate\n  bad : ⊥\n", "SafeFlagPostulate"),
        ("bad : ⊥\nbad = {!!}\n", "UnsolvedInteractionMetas"),
    ],
)
def test_postulates_and_holes_are_rejected(controls: Path, body: str, expected: str) -> None:
    text = "module Bad where\nopen import Cubical.Data.Empty\n" + body
    (controls / "Bad.agda").write_text(text, encoding="utf-8")
    code, output = check(controls, "Bad")
    assert code == 42 and expected in output, output


def test_sources_use_only_the_official_library_and_state_the_frozen_polarity() -> None:
    assert "--safe --cubical" in (SOURCES / "controls.agda-lib").read_text()
    files = [SOURCES / "Common.agda", *(SOURCES / f"{case}.agda" for case in CASES)]
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"postulate|primTrustMe|TERMINATING|REWRITE|OPTIONS|\{!|\{-#", text)
        for module in re.findall(r"import (\S+)", text):
            assert module == "Common" or module.startswith("Cubical."), path
    for case in CASES:
        text = (SOURCES / f"{case}.agda").read_text(encoding="utf-8")
        statement = re.findall(rf"^proof-{case} : (\w) ", text, re.MULTILINE)
        assert statement == ["N" if case in NEGATED else "P"]
