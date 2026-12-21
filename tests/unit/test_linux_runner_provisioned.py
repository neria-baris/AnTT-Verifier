# BEGIN FUNCTION INDEX
# tests.unit.test_linux_runner_provisioned.test_e1_e2_e3_live_checker_transcripts() -> None | E1, E2, E3 against the real checker through execute_core.
# tests.unit.test_linux_runner_provisioned.test_e5_cgroup_oom_attestation_and_forced_wall_stop() -> None | E5: step limit 1, forced wall stop, attested cgroup OOM, silent signal on a live run.
# tests.unit.test_linux_runner_provisioned.test_e8_cancellation_during_spawn_leaves_no_group_or_scratch() -> None | E8 (second half): the timeout-with-pipe half is test_supervisor.py (POSIX only).
# tests.unit.test_linux_runner_provisioned.test_e12_undelegated_controller_or_missing_readonly_mount_never_launches() -> None | E12: controller advertised but not delegated, or read-only mount unavailable.
# tests.unit.test_linux_runner_provisioned.test_e13_causal_attribution_of_stops() -> None | E13: watermark alone, signal alone, proven worker OOM kill, timeout racing OOM.
# tests.unit.test_linux_runner_provisioned.test_e15_vmrss_visible_inside_worker_namespace() -> None | E15: unreadable or unparseable VmRSS inside the intended namespace gives INTERNAL_ERROR.
# END FUNCTION INDEX
"""Backend assertions that need a provisioned Linux host or the real antt-core binary.

Every test here is an explicit skip. A skip is NOT a pass and does not close gate V1 (plan row 07).
Exact provisioning steps are in docs/test-plans/backend.md, section "Provisioned-host checklist".
"""

import pytest

_LIVE = "needs an approved antt-core binary (no digest is approved yet) and qualified confinement"
_LINUX = "needs a provisioned Linux host: cgroup v2 with memory and pids delegated, bwrap, root-owned deployment"


@pytest.mark.skip(
    reason=f"E1-E3 live: {_LIVE}; run the pinned binary on the feasibility example, swapped-square and unknown-selector files."
)
def test_e1_e2_e3_live_checker_transcripts() -> None:
    """E1, E2, E3 against the real checker through execute_core."""


@pytest.mark.skip(
    reason=f"E5 attested OOM / forced wall stop: {_LINUX}; needs a job-local memory.events oom_kill delta with victim attribution."
)
def test_e5_cgroup_oom_attestation_and_forced_wall_stop() -> None:
    """E5: step limit 1, forced wall stop, attested cgroup OOM, silent signal on a live run."""


@pytest.mark.skip(reason=f"E8 cancellation during spawn and scratch-parent emptiness: {_LINUX}.")
def test_e8_cancellation_during_spawn_leaves_no_group_or_scratch() -> None:
    """E8 (second half): the timeout-with-pipe half is test_supervisor.py (POSIX only)."""


@pytest.mark.skip(
    reason=f"E12 delegation and read-only mount: {_LINUX}; host-independent half is test_linux_runner.py."
)
def test_e12_undelegated_controller_or_missing_readonly_mount_never_launches() -> None:
    """E12: controller advertised but not delegated, or read-only mount unavailable."""


@pytest.mark.skip(
    reason=f"E13 causal attribution: {_LINUX}; no code attributes OOM victims or competing causes yet."
)
def test_e13_causal_attribution_of_stops() -> None:
    """E13: watermark alone, signal alone, proven worker OOM kill, timeout racing OOM."""


@pytest.mark.skip(
    reason=f"E15 VmRSS inside the worker namespace: {_LINUX}; the preflight script half is in test_backend_acceptance.py."
)
def test_e15_vmrss_visible_inside_worker_namespace() -> None:
    """E15: unreadable or unparseable VmRSS inside the intended namespace gives INTERNAL_ERROR."""
