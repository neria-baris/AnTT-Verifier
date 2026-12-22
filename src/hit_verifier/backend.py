# BEGIN FUNCTION INDEX
# hit_verifier.backend._cgroup_parent() -> Path | The delegated parent created by the unit that scripts/install_runtime.sh installs.
# hit_verifier.backend._require_bounded_supervisor() -> None | Require this process to run in its own cgroup limited to at most 2 GiB.
# hit_verifier.backend._authenticate(profile: Profile) -> DeploymentManifest | Check the operator deployment, the running runner code, limits and the parent bound.
# hit_verifier.backend.authenticate_runtime(profile: Profile) -> None | Authenticate the runtime; refuse live use while release gates are unsigned.
# hit_verifier.backend._classify(capture: Capture) -> tuple[Stop, int | None] | Attribute a launched run's stop. An ambiguous cause becomes a bare signal stop.
# hit_verifier.backend.execute_core(job: Job, profile: Profile, deadline_ns: int) -> Execution | Run the pinned checker once with an immutable input and an absolute deadline.
# hit_verifier.backend.read_manifest(execution: Execution) -> Manifest | Read the measured envelope; semantic validation remains the caller's duty.
# hit_verifier.backend.read_manifest.<locals>.reject() -> None | Undocumented
# END FUNCTION INDEX
"""Backend contracts. See docs/design/backend.md."""

import os
import re
import unicodedata
from hashlib import sha256
from pathlib import Path
from time import monotonic_ns
from typing import cast

from . import linux_runner
from .deployment import DeploymentManifest, authenticate_deployment
from .supervisor import Capture
from .types import Execution, Failure, Job, Limits, Manifest, Profile, Stop

# Owner gate: no verify() call may get past the spec phase until V1 and V3 are both signed.
_LIVE_VERDICTS_ENABLED = False
_FROZEN_LIMITS = Limits(60000, 4294967296, 10000000, 4194304)
_SUPERVISOR_MEMORY_BYTES = 2 * 1024**3
# The pinned checker's own refusal lines (exit 3). Anything else stays unrecognized.
_MEMORY_REFUSAL = re.compile(
    rb"antt-core: stopped: the process holds over \d+ MiB; "
    rb"raise the limit with --process-memory SIZE[^\n]*\n"
)
_STEP_REFUSAL = re.compile(
    rb"antt-core: [^\n]*ResourceLimit: [^\n]*"
    rb"(?:stopped at the step limit \(\d+ steps|more than the step limit of \d+ )[^\n]*\n"
)


def _cgroup_parent() -> Path:
    """The delegated parent created by the unit that scripts/install_runtime.sh installs."""
    uid = cast(int, getattr(os, "getuid")())  # noqa: B009
    return Path(f"/sys/fs/cgroup/user.slice/user-{uid}.slice/user@{uid}.service/hit-runner")


def _require_bounded_supervisor() -> None:
    """Require this process to run in its own cgroup limited to at most 2 GiB."""
    line = Path("/proc/self/cgroup").read_text(encoding="ascii").strip()
    if not line.startswith("0::/"):
        raise RuntimeError("cgroup v2 membership unavailable")
    limit = (Path("/sys/fs/cgroup") / line[4:] / "memory.max").read_text(encoding="ascii").strip()
    if limit == "max" or int(limit) > _SUPERVISOR_MEMORY_BYTES:
        raise RuntimeError("supervisor memory is not limited")


def _authenticate(profile: Profile) -> DeploymentManifest:
    """Check the operator deployment, the running runner code, limits and the parent bound."""
    manifest = authenticate_deployment(profile)
    if profile.limits != _FROZEN_LIMITS:
        raise ValueError("unfrozen limits")
    if sha256(Path(linux_runner.__file__).read_bytes()).hexdigest() != manifest.runner_sha256:
        raise ValueError("running runner differs from the approved runner")
    _require_bounded_supervisor()
    return manifest


def authenticate_runtime(profile: Profile) -> None:
    """Authenticate the runtime; refuse live use while release gates are unsigned."""
    try:
        _authenticate(profile)
    except (OSError, ValueError, RuntimeError) as error:
        raise Failure("INTERNAL_ERROR", "spec", "runtime_unqualified") from error
    if not _LIVE_VERDICTS_ENABLED:
        raise Failure("INTERNAL_ERROR", "spec", "release_gates_unsigned")


def _classify(capture: Capture) -> tuple[Stop, int | None]:
    """Attribute a launched run's stop. An ambiguous cause becomes a bare signal stop.

    The sandbox holds only the bubblewrap monitor and the checker (PID 1). One OOM kill with
    the monitor reporting 137 therefore names the checker: a killed monitor would report -9.
    """
    code = capture.code
    if capture.oom_kills:
        if capture.stop == "exit" and capture.oom_kills == 1 and code == 137:
            return "memory", -9
        return "signal", code
    if capture.stop != "exit":
        return capture.stop, code
    if code is not None and (code < 0 or code > 128):
        return "signal", code if code < 0 else 128 - code
    if code == 3 and _MEMORY_REFUSAL.fullmatch(capture.stderr):
        return "memory", code
    if code == 3 and _STEP_REFUSAL.fullmatch(capture.stderr):
        return "steps", code
    return "exit", code


def execute_core(job: Job, profile: Profile, deadline_ns: int) -> Execution:
    """Run the pinned checker once with an immutable input and an absolute deadline."""
    phase = "anchor" if job.selector == "Anchor" else "claim"
    if job.selector not in ("Anchor", "Claim"):
        raise Failure("INTERNAL_ERROR", phase, "invalid_job")
    if len(job.source) > 8 * 1024 * 1024:
        raise Failure("INTERNAL_ERROR", phase, "invalid_job_size")
    if sha256(job.source).hexdigest() != job.sha256:
        raise Failure("INTERNAL_ERROR", phase, "job_digest_mismatch")
    if monotonic_ns() >= deadline_ns:
        raise Failure("TIMEOUT", phase, "deadline")
    try:
        manifest = _authenticate(profile)
    except (OSError, ValueError, RuntimeError) as error:
        raise Failure("INTERNAL_ERROR", phase, "confinement_unqualified") from error
    started_ns = monotonic_ns()
    try:
        capture = linux_runner.run_isolated(
            Path(manifest.binary_path),
            job.source,
            job.selector,
            _cgroup_parent(),
            deadline_ns,
            profile.limits.stream_bytes,
        )
        elapsed_ms = (monotonic_ns() - started_ns) // 1_000_000
        # Identity is checked again after the run.
        if authenticate_deployment(profile) != manifest:
            raise ValueError("deployment changed during the run")
    except (OSError, ValueError, RuntimeError) as error:
        raise Failure("INTERNAL_ERROR", phase, "isolation_failed") from error
    if capture.stop != "spawn" and not capture.launched:
        if capture.stop == "wall" and not capture.oom_kills:
            raise Failure("TIMEOUT", phase, "deadline")
        raise Failure("INTERNAL_ERROR", phase, "launch_failed")
    stop, code = _classify(capture)
    return Execution(job, profile, stop, code, capture.stdout, capture.stderr, elapsed_ms)


_KERNEL_NAME = r'"Prim\.(?:Equiv|Fiber|IsContr)"'


def read_manifest(execution: Execution) -> Manifest:
    """Read the measured envelope; semantic validation remains the caller's duty."""
    selector = execution.job.selector
    phase = "anchor" if selector == "Anchor" else "audit"

    def reject() -> None:
        raise Failure("INTERNAL_ERROR", phase, "unrecognized_transcript")

    if (
        selector not in ("Anchor", "Claim")
        or execution.stop != "exit"
        or execution.code != 0
        or execution.stderr
    ):
        reject()
    if len(execution.stdout) > 4_194_304 or len(execution.stderr) > 4_194_304:
        reject()
    try:
        output = execution.stdout.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        reject()
        raise AssertionError("unreachable") from None
    if any(unicodedata.category(char).startswith("C") and char != "\n" for char in output):
        reject()
    pattern = (
        r"kernel: new\nkernel: proved\nchecked: "
        r"(?P<items>1 item|(?:[2-9]|[1-9][0-9]+) items)\n"
        r"native extensions enabled: none; items that took an answer from native code: 0\n\n"
        r"(?P<closure>.*?)(?:-- also mentioned, and defined by the kernel: (?P<kernel>[^\n]+)\n)?"
        + re.escape(selector)
        + r" : (?P<conclusion>[^\n]+)\n"
        r"-- it rests on (?P<rests>1 other item|(?:0|[2-9]|[1-9][0-9]+) other items); "
        r"items that took an answer from native code: 0; axioms: none\npassed\n"
    )
    match = re.fullmatch(pattern, output, flags=re.DOTALL)
    if match is None:
        reject()
        raise AssertionError("unreachable")
    counts = [match.group(name).split()[0] for name in ("items", "rests")]
    if any(len(count) > 9 for count in counts):
        reject()
    items, dependencies = map(int, counts)
    closure = match.group("closure")
    conclusion = match.group("conclusion")
    if dependencies >= items or (closure and not closure.endswith("\n\n")):
        reject()
    if "--" in closure or "\n\n\n" in closure or conclusion.strip() != conclusion:
        reject()
    # The printer names each directly mentioned kernel leaf once, sorted, and only then.
    displayed = closure + conclusion
    kernel_names = tuple(sorted(set(re.findall(_KERNEL_NAME, displayed))))
    if '"' in re.sub(_KERNEL_NAME, "", displayed) or (match.group("kernel") or "") != ", ".join(
        kernel_names
    ):
        reject()
    for line in closure.splitlines():
        if (
            line
            and not line.startswith("  ")
            and not re.match(r"(?:data |record )?(?:S¹|[A-Za-z][A-Za-z0-9_-]*)(?:\s|:|=)", line)
        ):
            reject()
    names = tuple(name.strip('"') for name in kernel_names)
    return Manifest(selector, conclusion, closure.encode("utf-8"), items, dependencies, names)
