# BEGIN FUNCTION INDEX
# hit_verifier.orchestrator.verify(spec: bytes, candidate: bytes, library: bytes, profile: Profile) -> Result | Return one auditable terminal result for a single bounded verification request.
# hit_verifier.orchestrator.verify.<locals>.advance(next_phase: Phase, detail: str='ok') -> None | Undocumented
# hit_verifier.orchestrator.replay(spec: bytes, candidate: bytes, library: bytes, prior: Result, profile: Profile) -> Result | Reverify identical inputs from scratch under the caller's trusted profile.
# hit_verifier.orchestrator._logical_identity(result: Result) -> tuple[object, ...] | None | Extract the protocol's stable disposition, or None for a contingent stop.
# hit_verifier.orchestrator._profile_shape_valid(profile: Profile) -> bool | Check protocol identity shape and fixed limits before trusted compilation.
# hit_verifier.orchestrator._require_successful_execution(execution: Execution, phase: Phase) -> None | Require backend evidence before entering the transcript auditing stage.
# hit_verifier.orchestrator._controlled_failure(error: Failure, phase: Phase) -> tuple[Status, str] | Preserve controlled non-decision outcomes with valid phase and detail.
# END FUNCTION INDEX
"""Orchestrator contracts. See docs/design/orchestrator.md."""

from hashlib import sha256
from time import monotonic_ns
from typing import cast

from .backend import authenticate_runtime, execute_core
from .candidate import parse_candidate
from .normalization import normalize_presentation
from .obligations import assemble_job, build_goal, validate_goal_binding
from .proofs import propose_certificate
from .semantics import audit_anchor, certify
from .specification import bind_public_interface, load_specification
from .types import Event, Evidence, Execution, Failure, Limits, Phase, Profile, Result, Status


def verify(spec: bytes, candidate: bytes, library: bytes, profile: Profile) -> Result:
    """Return one auditable terminal result for a single bounded verification request."""
    start = monotonic_ns()
    deadline = start + 60_000_000_000
    spec_digest, candidate_digest = sha256(spec).hexdigest(), sha256(candidate).hexdigest()
    events: list[Event] = []
    runs: list[Execution] = []
    phase: Phase = "spec"
    entered = start
    evidence: Evidence | None = None

    def advance(next_phase: Phase, detail: str = "ok") -> None:
        nonlocal phase, entered
        now = monotonic_ns()
        if now >= deadline:
            raise Failure("TIMEOUT", phase, "deadline")
        events.append(Event(phase, (now - entered) // 1_000_000, detail))
        phase, entered = next_phase, now

    try:
        if not _profile_shape_valid(profile):
            raise Failure("INTERNAL_ERROR", "spec", "invalid_profile")
        authenticate_runtime(profile)
        if sha256(library).hexdigest() != profile.library_sha256:
            raise Failure("INTERNAL_ERROR", "spec", "library_digest_mismatch")
        if monotonic_ns() >= deadline:
            raise Failure("TIMEOUT", "spec", "deadline")
        reference = load_specification(spec)
        advance("parse")
        syntax = parse_candidate(candidate)
        advance("bind")
        problem = bind_public_interface(reference, normalize_presentation(syntax))
        advance("compile")
        goal = build_goal(problem, library, profile)
        validate_goal_binding(problem, goal, library, profile)
        advance("anchor")
        anchor = execute_core(assemble_job(goal, None), profile, deadline)
        runs.append(anchor)
        _require_successful_execution(anchor, phase)
        audit_anchor(problem, goal, profile, anchor)
        advance("plan")
        proposal = propose_certificate(problem)
        if proposal is None:
            if monotonic_ns() >= deadline:
                raise Failure("TIMEOUT", phase, "deadline")
            status: Status = "UNKNOWN"
            detail = "no_recipe"
        else:
            if len(proposal.body) > 8 * 1024 * 1024:
                raise Failure("UNKNOWN", "plan", "source_limit")
            advance("claim")
            claim = execute_core(assemble_job(goal, proposal), profile, deadline)
            runs.append(claim)
            _require_successful_execution(claim, phase)
            advance("audit")
            evidence = certify(problem, goal, profile, proposal, anchor, claim)
            if monotonic_ns() >= deadline:
                raise Failure("TIMEOUT", phase, "deadline")
            status = "VERIFIED" if evidence.polarity == "positive" else "REFUTED"
            detail = "ok"
    except Failure as error:
        evidence = None
        status, detail = _controlled_failure(error, phase)
    except Exception:
        evidence = None
        status, detail = "INTERNAL_ERROR", "trusted_stage_error"
    events.append(Event(phase, (monotonic_ns() - entered) // 1_000_000, detail))
    return Result(
        status, spec_digest, candidate_digest, profile, tuple(events), tuple(runs), evidence
    )


def replay(
    spec: bytes,
    candidate: bytes,
    library: bytes,
    prior: Result,
    profile: Profile,
) -> Result:
    """Reverify identical inputs from scratch under the caller's trusted profile."""
    spec_digest, candidate_digest = sha256(spec).hexdigest(), sha256(candidate).hexdigest()
    if (
        prior.profile != profile
        or prior.spec_sha256 != spec_digest
        or prior.candidate_sha256 != candidate_digest
        or sha256(library).hexdigest() != profile.library_sha256
    ):
        return Result(
            "INTERNAL_ERROR",
            spec_digest,
            candidate_digest,
            profile,
            (Event("spec", 0, "replay_mismatch"),),
            (),
            None,
        )
    current = verify(spec, candidate, library, profile)
    previous_identity = _logical_identity(prior)
    current_identity = _logical_identity(current)
    if previous_identity is not None and current_identity is not None:
        if previous_identity != current_identity:
            return Result(
                "INTERNAL_ERROR",
                spec_digest,
                candidate_digest,
                profile,
                current.events[:-1]
                + (
                    Event(
                        current.events[-1].phase,
                        current.events[-1].elapsed_ms,
                        "replay_disagreement",
                    ),
                ),
                current.runs,
                None,
            )
    return current


def _logical_identity(result: Result) -> tuple[object, ...] | None:
    """Extract the protocol's stable disposition, or None for a contingent stop."""
    if not result.events:
        return None
    terminal = result.events[-1]
    jobs = tuple(run.job.sha256 for run in result.runs)
    common = (result.status, terminal.phase, terminal.detail, jobs)
    if result.status in ("INVALID_SYNTAX", "INVALID_TYPE", "UNSUPPORTED"):
        return common
    if result.status == "UNKNOWN" and terminal.detail in ("no_recipe", "source_limit"):
        return common
    if result.status in ("VERIFIED", "REFUTED"):
        evidence = result.evidence
        certificate = (
            None if evidence is None else (evidence.recipe, evidence.polarity, evidence.goal_digest)
        )
        return (*common, certificate)
    return None


def _profile_shape_valid(profile: Profile) -> bool:
    """Check protocol identity shape and fixed limits before trusted compilation."""
    digests = (profile.binary_sha256, profile.library_sha256, profile.lock_sha256)
    return (
        profile.revision == "3237c1496bb7566637d2bacf51c67d8c984d4e56"
        and bool(profile.verifier_revision)
        and all(
            len(digest) == 64 and all(c in "0123456789abcdef" for c in digest) for digest in digests
        )
        and profile.limits == Limits(60000, 4294967296, 10000000, 4194304)
    )


def _require_successful_execution(execution: Execution, phase: Phase) -> None:
    """Require backend evidence before entering the transcript auditing stage."""
    if execution.stop == "exit" and execution.code == 0:
        return
    if execution.stop == "wall":
        raise Failure("TIMEOUT", phase, "wall_stop")
    if (execution.stop == "steps" and execution.code == 3) or (
        execution.stop == "memory" and execution.code in (3, -9)
    ):
        raise Failure("UNKNOWN", phase, "resource_stop")
    raise Failure("INTERNAL_ERROR", phase, "checker_failure")


def _controlled_failure(error: Failure, phase: Phase) -> tuple[Status, str]:
    """Preserve controlled non-decision outcomes with valid phase and detail."""
    if len(error.args) == 3:
        status, error_phase, reason = error.args
        if (
            error_phase != phase
            or not isinstance(status, str)
            or not isinstance(reason, str)
            or not reason
            or not reason.isascii()
        ):
            return "INTERNAL_ERROR", "invalid_failure_record"
        input_phases = {
            "INVALID_SYNTAX": ("spec", "parse"),
            "INVALID_TYPE": ("spec", "bind"),
            "UNSUPPORTED": ("spec", "parse", "bind"),
        }
        if status in input_phases and phase in input_phases[status]:
            return cast(Status, status), reason
        if status in ("TIMEOUT", "INTERNAL_ERROR"):
            return cast(Status, status), reason
        if status == "UNKNOWN" and (
            (reason == "source_limit" and phase in ("compile", "plan", "claim"))
            or (reason == "no_recipe" and phase == "plan")
            or (reason == "resource_stop" and phase in ("anchor", "claim"))
        ):
            return "UNKNOWN", reason
    return "INTERNAL_ERROR", "invalid_failure_record"
