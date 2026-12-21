# BEGIN FUNCTION INDEX
# scripts.check_generated_proofs.development_profile(library: bytes) -> Profile | A profile naming this library and checker; it qualifies nothing.
# scripts.check_generated_proofs.build_case(problem: Problem, library: bytes) -> tuple[Goal, Proposal | None, list[Job]] | The Goal, the proposal (None when abstaining) and the Anchor and Claim jobs.
# scripts.check_generated_proofs._command(arguments: list[str]) -> list[str] | Undocumented
# scripts.check_generated_proofs._linux_path(path: Path) -> str | Undocumented
# scripts.check_generated_proofs.checker_unavailable() -> str | None | Why the approved checker cannot be used here, or None when it can.
# scripts.check_generated_proofs._wait_for_memory() -> None | Shared low-priority host: hold the batch while Windows is short of free memory.
# scripts.check_generated_proofs.run_checker(jobs: Mapping[str, Job], workdir: Path, profile: Profile, batch: int=200) -> dict[str, Execution] | Check every job (at most four at once, 60 s each) and return the raw executions.
# scripts.check_generated_proofs.accepted(execution: Execution, conclusion: str) -> bool | Exit 0, the exact conclusion of the selected item and no axioms.
# scripts.check_generated_proofs.conclusion_of(proposal: Proposal) -> str | The exact statement a claim of this polarity must have.
# END FUNCTION INDEX
"""Development harness: check generated Anchor and Claim units with the approved checker.

This is development evidence, never a verdict. It does not use the confined runtime, does not
read or change the live-verdict gate, and checks only that each unit is accepted as expected.
"""

import re
import shlex
import subprocess
import sys
import time
from collections.abc import Mapping
from hashlib import sha256
from pathlib import Path

from hit_verifier.obligations import assemble_job, build_goal
from hit_verifier.proofs import propose_certificate
from hit_verifier.types import Execution, Goal, Job, Limits, Problem, Profile, Proposal

CHECKER = "/home/neriabaris/antt-build/rattle/antt/target/release/antt-core"
CHECKER_SHA256 = "69a06fcafb817f8f7c3624d61cb892f64c48dd4d3a0ac9ab0685a3e6bd904e8d"
CHECKER_FLAGS = "--kernel both --step-limit 10000000 --process-memory 4GiB"
_WSL = ("wsl.exe", "-d", "Ubuntu", "-u", "neriabaris", "--")
_LIMITS = Limits(60000, 4294967296, 10000000, 4194304)
_MINIMUM_FREE_MIB = 4000


def development_profile(library: bytes) -> Profile:
    """A profile naming this library and checker; it qualifies nothing."""
    return Profile(
        "3237c1496bb7566637d2bacf51c67d8c984d4e56",
        CHECKER_SHA256,
        sha256(library).hexdigest(),
        "development-harness",
        "0" * 64,
        _LIMITS,
    )


def build_case(problem: Problem, library: bytes) -> tuple[Goal, Proposal | None, list[Job]]:
    """The Goal, the proposal (None when abstaining) and the Anchor and Claim jobs."""
    goal = build_goal(problem, library, development_profile(library))
    proposal = propose_certificate(problem)
    jobs = [assemble_job(goal, None)]
    if proposal is not None:
        jobs.append(assemble_job(goal, proposal))
    return goal, proposal, jobs


def _command(arguments: list[str]) -> list[str]:
    return [*_WSL, *arguments] if sys.platform == "win32" else arguments


def _linux_path(path: Path) -> str:
    resolved = path.resolve()
    if sys.platform != "win32":
        return str(resolved)
    return f"/mnt/{resolved.drive[0].lower()}{resolved.as_posix()[2:]}"


def checker_unavailable() -> str | None:
    """Why the approved checker cannot be used here, or None when it can."""
    try:
        found = subprocess.run(
            _command(["sha256sum", CHECKER]), capture_output=True, timeout=60, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"checker host unavailable: {type(error).__name__}"
    if found.returncode != 0 or found.stdout.split()[:1] != [CHECKER_SHA256.encode()]:
        return "approved checker binary (by SHA-256) is not available"
    return None


def _wait_for_memory() -> None:
    """Shared low-priority host: hold the batch while Windows is short of free memory."""
    if sys.platform != "win32":
        return
    query = "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)"
    for _ in range(40):
        found = subprocess.run(
            ["powershell", "-NoProfile", "-Command", query],
            capture_output=True,
            timeout=60,
            check=True,
        )
        if int(found.stdout) >= _MINIMUM_FREE_MIB:
            return
        time.sleep(30)
    raise RuntimeError("not enough free memory for a checker batch")


def run_checker(
    jobs: Mapping[str, Job], workdir: Path, profile: Profile, batch: int = 200
) -> dict[str, Execution]:
    """Check every job (at most four at once, 60 s each) and return the raw executions.

    workdir must be an existing directory the checker host can see; files are written there.
    """
    names = list(jobs)
    if any(re.fullmatch(r"[A-Za-z0-9_-]+", name) is None for name in names):
        raise ValueError("job names must be plain file stems")
    results: dict[str, Execution] = {}
    for start in range(0, len(names), batch):
        chunk = names[start : start + batch]
        for name in chunk:
            (workdir / f"{name}.core.antt").write_bytes(jobs[name].source)
        (workdir / "jobs.txt").write_bytes(
            "".join(f"{name} {jobs[name].selector}\n" for name in chunk).encode()
        )
        script = f"""#!/bin/bash
export B={shlex.quote(CHECKER)}
[ "$(sha256sum "$B" | cut -d' ' -f1)" = {CHECKER_SHA256} ] || exit 97
cd "$(dirname "$0")" || exit 98
run() {{
  s=$(date +%s%N)
  timeout 60 "$B" {CHECKER_FLAGS} --show "$2" "$1.core.antt" > "$1.out" 2> "$1.err"
  echo "$? $(( ($(date +%s%N) - s) / 1000000 ))" > "$1.rc"
}}
export -f run
xargs -n 2 -P 4 bash -c 'run "$0" "$1"' < jobs.txt
"""
        (workdir / "run.sh").write_bytes(script.encode())
        _wait_for_memory()
        subprocess.run(_command(["bash", _linux_path(workdir / "run.sh")]), timeout=900, check=True)
        for name in chunk:
            code, elapsed = (workdir / f"{name}.rc").read_text().split()
            results[name] = Execution(
                jobs[name],
                profile,
                "wall" if code == "124" else "exit",
                int(code),
                (workdir / f"{name}.out").read_bytes(),
                (workdir / f"{name}.err").read_bytes(),
                int(elapsed),
            )
    return results


def accepted(execution: Execution, conclusion: str) -> bool:
    """Exit 0, the exact conclusion of the selected item and no axioms."""
    tail = (
        rf"\n{execution.job.selector} : {re.escape(conclusion)}\n"
        r"-- it rests on [0-9]+ other items; items that took an answer from native code: 0; "
        r"axioms: none\npassed\n\Z"
    )
    return execution.code == 0 and re.search(tail.encode(), execution.stdout) is not None


def conclusion_of(proposal: Proposal) -> str:
    """The exact statement a claim of this polarity must have."""
    return "Goal" if proposal.polarity == "positive" else "Goal → Empty"
