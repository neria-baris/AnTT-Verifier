# BEGIN FUNCTION INDEX
# tests.unit.test_quality_runner.test_bad_mode_returns_usage_without_uv(tmp_path: Path) -> None | Unsupported modes fail before a quality tool can be launched.
# tests.unit.test_quality_runner.test_k1_k2_k6_first_failure_stops_the_run(monkeypatch: pytest.MonkeyPatch, mode: list[str]) -> None | Every stage's own exit code is returned and nothing runs after it.
# tests.unit.test_quality_runner.test_k1_k2_k6_first_failure_stops_the_run.<locals>.run(command: list[str], **_: object) -> SimpleNamespace | Undocumented
# END FUNCTION INDEX
"""Check quality runner stage ordering and first failure propagation."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import run_all_tests


def test_bad_mode_returns_usage_without_uv(tmp_path: Path) -> None:
    """Unsupported modes fail before a quality tool can be launched."""
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    runner = scripts / "run_all_tests.py"
    shutil.copyfile(Path(__file__).resolve().parents[2] / "scripts" / runner.name, runner)
    result = subprocess.run(
        [sys.executable, str(runner), "--not-a-mode"], env=dict(os.environ, PATH=""), check=False
    )
    assert result.returncode == 2


@pytest.mark.parametrize("mode", [[], ["--static"], ["--release"]])
def test_k1_k2_k6_first_failure_stops_the_run(
    monkeypatch: pytest.MonkeyPatch, mode: list[str]
) -> None:
    """Every stage's own exit code is returned and nothing runs after it."""
    ran: list[list[str]] = []
    failing: int | None = None

    def run(command: list[str], **_: object) -> SimpleNamespace:
        ran.append(command)
        # 5 is what pytest returns when it finds no test (K4).
        return SimpleNamespace(returncode=5 if len(ran) - 1 == failing else 0)

    monkeypatch.setattr(run_all_tests.subprocess, "run", run)
    # A release run stays blocked even when every available stage passes.
    assert run_all_tests.main(mode) == int(mode == ["--release"])
    stages = list(ran)
    run_locked, group = "uv run --locked ", "uv run --locked --group mutation "
    expected = [
        "uv lock --check",
        run_locked + "ruff check src scripts tests benchmarks",
        run_locked + "ruff format --check src scripts tests benchmarks",
        run_locked + "pyright",
        run_locked + "python scripts/generate_function_indexes.py --check",
    ]
    if mode != ["--static"]:
        expected += [
            run_locked + "pytest tests --ignore=tests/differential --ignore=tests/mutation"
        ]
    if mode == ["--release"]:
        expected += [
            group + "pytest tests/differential tests/mutation",
            run_locked + "pytest benchmarks --benchmark-only",
            group + "mutmut run",
        ]
    assert [" ".join(stage) for stage in stages] == expected
    for failing in range(len(stages)):
        ran.clear()
        assert run_all_tests.main(mode) == 5
        assert ran == stages[: failing + 1]
