# BEGIN FUNCTION INDEX
# hit_verifier.reward.project_reward(result: Result) -> Reward | Project a trusted in-process verdict after checking evidence consistency.
# END FUNCTION INDEX
"""Reward contracts. See docs/design/reward.md."""

import hashlib

from .types import Failure, Result, Reward


def project_reward(result: Result) -> Reward:
    """Project a trusted in-process verdict after checking evidence consistency.

    The caller must supply a result produced by the trusted driver; this check
    cannot establish provenance for an independently constructed dataclass.
    """
    status = result.status
    evidence = result.evidence
    if status in ("VERIFIED", "REFUTED"):
        polarity = "positive" if status == "VERIFIED" else "negative"
        if (
            evidence is None
            or evidence.polarity != polarity
            or len(result.runs) != 2
            or result.runs != (evidence.anchor, evidence.claim)
            or evidence.anchor.stop != "exit"
            or evidence.anchor.code != 0
            or evidence.claim.stop != "exit"
            or evidence.claim.code != 0
            or evidence.anchor.job.selector != "Anchor"
            or evidence.claim.job.selector != "Claim"
            or evidence.anchor.profile != result.profile
            or evidence.claim.profile != result.profile
            or evidence.goal_digest != evidence.anchor.job.sha256
            or evidence.recipe
            not in ("finite", "rename", "singleton", "circle-set", "torus-pair", "circle-sphere")
            or any(
                job.sha256 != hashlib.sha256(job.source).hexdigest()
                for job in (evidence.anchor.job, evidence.claim.job)
            )
        ):
            raise Failure("INTERNAL_ERROR", "audit", "inconsistent_evidence")
        return Reward(1 if status == "VERIFIED" else 0, True)
    if (
        status
        not in (
            "INVALID_SYNTAX",
            "INVALID_TYPE",
            "UNSUPPORTED",
            "UNKNOWN",
            "TIMEOUT",
            "INTERNAL_ERROR",
        )
        or evidence is not None
    ):
        raise Failure("INTERNAL_ERROR", "audit", "inconsistent_evidence")
    return Reward(None, False)
