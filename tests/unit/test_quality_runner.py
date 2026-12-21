# BEGIN FUNCTION INDEX
# tests.unit.test_quality_runner.test_bad_mode_returns_usage_without_uv(tmp_path: Path) -> None | Unsupported modes fail before a quality tool can be launched.
# END FUNCTION INDEX
"""Check quality runner stage ordering and first failure propagation."""

import os
import shutil
import subprocess
import sys
from pathlib import Path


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
