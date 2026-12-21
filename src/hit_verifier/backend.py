# BEGIN FUNCTION INDEX
# hit_verifier.backend.authenticate_runtime(profile: Profile) -> None | Reject profiles until an independently approved runtime is provisioned.
# hit_verifier.backend.execute_core(job: Job, profile: Profile, deadline_ns: int) -> Execution | Run the pinned checker once with an immutable input and an absolute deadline.
# hit_verifier.backend.read_manifest(execution: Execution) -> Manifest | Read the measured envelope; semantic validation remains the caller's duty.
# hit_verifier.backend.read_manifest.<locals>.reject() -> None | Undocumented
# END FUNCTION INDEX
"""Backend contracts. See docs/design/backend.md."""

import re
import unicodedata
from hashlib import sha256
from time import monotonic_ns

from .types import Execution, Failure, Job, Manifest, Profile


def authenticate_runtime(profile: Profile) -> None:
    """Reject profiles until an independently approved runtime is provisioned."""
    raise Failure("INTERNAL_ERROR", "spec", "runtime_unqualified")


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
    raise Failure("INTERNAL_ERROR", phase, "confinement_unqualified")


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
        r"kernel: new\nkernel: proved\nchecked: ([1-9][0-9]*) items\n"
        r"native extensions enabled: none; items that took an answer from native code: 0\n\n"
        r"(?P<closure>.*?)" + re.escape(selector) + r" : (?P<conclusion>[^\n]+)\n"
        r"-- it rests on ([2-9][0-9]*|1[0-9]+) other items; "
        r"items that took an answer from native code: 0; axioms: none\npassed\n"
    )
    match = re.fullmatch(pattern, output, flags=re.DOTALL)
    if match is None:
        reject()
        raise AssertionError("unreachable")
    if len(match.group(1)) > 9 or len(match.group(4)) > 9:
        reject()
    items = int(match.group(1))
    dependencies = int(match.group(4))
    closure = match.group("closure")
    conclusion = match.group("conclusion")
    if dependencies >= items or not closure or not closure.endswith("\n\n"):
        reject()
    if "--" in closure or "\n\n\n" in closure or conclusion.strip() != conclusion:
        reject()
    for line in closure.splitlines():
        if (
            line
            and not line.startswith("  ")
            and not re.match(r"(?:data |record )?(?:S¹|[A-Za-z][A-Za-z0-9_-]*)(?:\s|:|=)", line)
        ):
            reject()
    return Manifest(selector, conclusion, closure.encode("utf-8"), items)
