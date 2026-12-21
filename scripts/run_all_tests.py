# BEGIN FUNCTION INDEX
# scripts.run_all_tests.main(argv: Sequence[str]) -> int | Run the locked quality gates in order and propagate the first failing stage.
# END FUNCTION INDEX
"""Quality contracts. See docs/design/quality.md."""

import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path


def main(argv: Sequence[str]) -> int:
    """Run the locked quality gates in order and propagate the first failing stage."""
    if list(argv) not in ([], ["--static"], ["--release"]):
        return 2
    root = Path(__file__).resolve().parents[1]
    commands = [
        ["uv", "lock", "--check"],
        ["uv", "run", "--locked", "ruff", "check", "src", "scripts", "tests", "benchmarks"],
        [
            "uv",
            "run",
            "--locked",
            "ruff",
            "format",
            "--check",
            "src",
            "scripts",
            "tests",
            "benchmarks",
        ],
        ["uv", "run", "--locked", "pyright"],
        ["uv", "run", "--locked", "python", "scripts/generate_function_indexes.py", "--check"],
    ]
    if list(argv) != ["--static"]:
        commands.append(
            [
                "uv",
                "run",
                "--locked",
                "pytest",
                "tests",
                "--ignore=tests/differential",
                "--ignore=tests/mutation",
            ]
        )
    if list(argv) == ["--release"]:
        commands.extend(
            [
                [
                    "uv",
                    "run",
                    "--locked",
                    "--group",
                    "mutation",
                    "pytest",
                    "tests/differential",
                    "tests/mutation",
                ],
                ["uv", "run", "--locked", "pytest", "benchmarks", "--benchmark-only"],
                ["uv", "run", "--locked", "--group", "mutation", "mutmut", "run"],
            ]
        )
    environment = dict(os.environ, PYTHONHASHSEED="0", UV_OFFLINE="1")
    for command in commands:
        print("Running " + " ".join(command), flush=True)
        try:
            result = subprocess.run(command, cwd=root, env=environment, check=False)
        except OSError as error:
            print(f"Failed to launch quality gate: {error}", file=sys.stderr)
            return 1
        if result.returncode:
            return result.returncode
    if list(argv) == ["--release"]:
        print(
            "Release blocked: mandatory independent evidence report is not implemented.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
