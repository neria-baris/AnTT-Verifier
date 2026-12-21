# BEGIN FUNCTION INDEX
# tests.unit.test_linux_runner_provisioned._digest(path: Path) -> str | Undocumented
# tests.unit.test_linux_runner_provisioned._unprovisioned() -> str | None | Undocumented
# tests.unit.test_linux_runner_provisioned._profile() -> Profile | Undocumented
# tests.unit.test_linux_runner_provisioned.deployment(monkeypatch: pytest.MonkeyPatch) -> None | Undocumented
# tests.unit.test_linux_runner_provisioned._run(source: str=PROBE, selector: Any='Claim', seconds: float=30) -> Execution | Undocumented
# tests.unit.test_linux_runner_provisioned._failure(call: Any) -> tuple[Any, ...] | Undocumented
# tests.unit.test_linux_runner_provisioned._verdict(execution: Execution) -> str | Undocumented
# tests.unit.test_linux_runner_provisioned._preflight(monkeypatch: pytest.MonkeyPatch, before_exec: str) -> None | Run extra code in the worker, after the launch marker and before the checker exec.
# tests.unit.test_linux_runner_provisioned._groups() -> list[Path] | Undocumented
# tests.unit.test_linux_runner_provisioned.test_installed_files_are_root_owned_and_unapproved_host_fails_closed() -> None | The real ownership walk accepts the installed files; without a manifest nothing runs.
# tests.unit.test_linux_runner_provisioned.test_user_owned_file_is_refused(tmp_path: Path) -> None | Undocumented
# tests.unit.test_linux_runner_provisioned.test_e1_e2_e3_live_checker_transcripts() -> None | E1, E2, E3 against the real checker through execute_core.
# tests.unit.test_linux_runner_provisioned._kill_sandbox_init(done: threading.Event) -> None | Send SIGKILL from outside to the sandbox's PID 1 once it is sleeping.
# tests.unit.test_linux_runner_provisioned._silently_killed(monkeypatch: pytest.MonkeyPatch) -> Execution | Undocumented
# tests.unit.test_linux_runner_provisioned.test_e5_cgroup_oom_attestation_and_forced_wall_stop(monkeypatch: pytest.MonkeyPatch) -> None | E5: step limit 1, forced wall stop, attested cgroup OOM, silent signal on a live run.
# tests.unit.test_linux_runner_provisioned.test_e8_cancellation_during_spawn_leaves_no_group_or_scratch(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None | E8: cancellation right after spawn, and a timeout with a descendant holding the pipe.
# tests.unit.test_linux_runner_provisioned.test_e8_cancellation_during_spawn_leaves_no_group_or_scratch.<locals>.popen(*args: Any, **kwargs: Any) -> Any | Undocumented
# tests.unit.test_linux_runner_provisioned.test_e8_cancellation_during_spawn_leaves_no_group_or_scratch.<locals>.cancel() -> None | Undocumented
# tests.unit.test_linux_runner_provisioned.test_e12_undelegated_controller_or_missing_readonly_mount_never_launches(monkeypatch: pytest.MonkeyPatch) -> None | E12: controller advertised but not delegated, or read-only mount unavailable.
# tests.unit.test_linux_runner_provisioned.test_e12_undelegated_controller_or_missing_readonly_mount_never_launches.<locals>.refuse(*args: Any) -> Any | Undocumented
# tests.unit.test_linux_runner_provisioned.test_e12_undelegated_controller_or_missing_readonly_mount_never_launches.<locals>.missing_source(argv: list[str], *args: Any) -> Any | Undocumented
# tests.unit.test_linux_runner_provisioned.test_worker_has_no_network_and_no_writable_input(monkeypatch: pytest.MonkeyPatch) -> None | Gate V1: nothing the worker can reach outside itself, and its inputs are read-only.
# tests.unit.test_linux_runner_provisioned.test_e13_causal_attribution_of_stops(monkeypatch: pytest.MonkeyPatch) -> None | E13: watermark alone, signal alone, proven worker OOM kill, timeout racing OOM.
# tests.unit.test_linux_runner_provisioned.test_e15_vmrss_visible_inside_worker_namespace(monkeypatch: pytest.MonkeyPatch) -> None | E15: unreadable or unparseable VmRSS inside the intended namespace gives INTERNAL_ERROR.
# tests.unit.test_linux_runner_provisioned.test_e15_vmrss_visible_inside_worker_namespace.<locals>.no_proc(argv: list[str], *args: Any) -> Any | Undocumented
# END FUNCTION INDEX
"""Backend assertions that run the real checker inside the real confinement.

They need the host prepared by scripts/install_runtime.sh and a pytest process started in a user
scope limited to 2 GiB (docs/wsl-provisioning.md). Elsewhere they skip, and a skip is never a pass.

No operator manifest exists yet (library digest and verifier revision are undecided), so the
`deployment` fixture substitutes only the manifest lookup. Checker, runner copy, lock, cgroups,
bubblewrap and checker are the installed ones. Some cases replace the worker preflight text or
the memory limit to produce a stop on demand; production values are unchanged.
"""

import os
import shutil
import signal
import sys
import tempfile
import threading
from hashlib import file_digest, sha256
from pathlib import Path
from time import monotonic, monotonic_ns, sleep
from typing import Any

import pytest

from hit_verifier import backend, linux_runner, supervisor
from hit_verifier import deployment as deployment_module
from hit_verifier.backend import authenticate_runtime, execute_core, read_manifest
from hit_verifier.orchestrator import _require_successful_execution  # pyright: ignore[reportPrivateUsage]
from hit_verifier.types import Execution, Failure, Job, Limits, Profile

INSTALLED = Path("/usr/local/lib/hit-verifier")
APPROVED = "69a06fcafb817f8f7c3624d61cb892f64c48dd4d3a0ac9ab0685a3e6bd904e8d"
FIXTURES = Path(__file__).parents[1] / "fixtures" / "backend"
REJECTS = Path.home() / "antt-build/rattle/antt/fixtures/reject/hits"

BASE = "data B : Type 0 where\n  t : B\n\nGoal : Type 0\nGoal = B\n\n"
PROBE = BASE + "Anchor : Goal → Goal\nAnchor = λ x. x\n\nClaim : Goal\nClaim = t\n"
EXEC = "os.execv('/checker'"


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _unprovisioned() -> str | None:
    if sys.platform != "linux":
        return "needs the provisioned Linux host"
    if not (INSTALLED / "antt-core").is_file() or _digest(INSTALLED / "antt-core") != APPROVED:
        return "approved checker is not installed (scripts/install_runtime.sh)"
    if shutil.which("bwrap") is None:
        return "bubblewrap is not installed"
    if not backend._cgroup_parent().is_dir():  # pyright: ignore[reportPrivateUsage]
        return "delegated hit-runner cgroup is absent (hit-verifier-cgroup.service)"
    try:
        backend._require_bounded_supervisor()  # pyright: ignore[reportPrivateUsage]
    except (OSError, ValueError, RuntimeError):
        return "not started in a user scope with MemoryMax <= 2G"
    return None


_REASON = _unprovisioned()
pytestmark = pytest.mark.skipif(_REASON is not None, reason=_REASON or "")


def _profile() -> Profile:
    limits = Limits(60000, 4294967296, 10000000, 4194304)
    lock = _digest(INSTALLED / "uv.lock")
    return Profile(
        "3237c1496bb7566637d2bacf51c67d8c984d4e56", APPROVED, "0" * 64, "test-only", lock, limits
    )


@pytest.fixture
def deployment(monkeypatch: pytest.MonkeyPatch) -> None:
    manifest = deployment_module.DeploymentManifest(
        str(INSTALLED / "antt-core"),
        str(INSTALLED / "uv.lock"),
        str(INSTALLED / "linux_runner.py"),
        _digest(INSTALLED / "linux_runner.py"),
    )
    monkeypatch.setattr(backend, "authenticate_deployment", lambda profile: manifest)


def _run(source: str = PROBE, selector: Any = "Claim", seconds: float = 30) -> Execution:
    data = source.encode("utf-8")
    job = Job(selector, data, sha256(data).hexdigest())
    return execute_core(job, _profile(), monotonic_ns() + int(seconds * 1_000_000_000))


def _failure(call: Any) -> tuple[Any, ...]:
    with pytest.raises(Failure) as stopped:
        call()
    return stopped.value.args


def _verdict(execution: Execution) -> str:
    return _failure(lambda: _require_successful_execution(execution, "claim"))[0]


def _preflight(monkeypatch: pytest.MonkeyPatch, before_exec: str) -> None:
    """Run extra code in the worker, after the launch marker and before the checker exec."""
    text = linux_runner._PREFLIGHT  # pyright: ignore[reportPrivateUsage]
    assert text.count(EXEC) == 1
    monkeypatch.setattr(linux_runner, "_PREFLIGHT", text.replace(EXEC, before_exec + "\n" + EXEC))


def _groups() -> list[Path]:
    return list(backend._cgroup_parent().glob("hit-*"))  # pyright: ignore[reportPrivateUsage]


def test_installed_files_are_root_owned_and_unapproved_host_fails_closed() -> None:
    """The real ownership walk accepts the installed files; without a manifest nothing runs."""
    for name in ("antt-core", "linux_runner.py", "uv.lock"):
        os.close(deployment_module._open_root_owned_file(str(INSTALLED / name)))  # pyright: ignore[reportPrivateUsage]
    assert _digest(INSTALLED / "linux_runner.py") == _digest(Path(linux_runner.__file__))
    if Path(deployment_module.APPROVED_MANIFEST_PATH).exists():
        pytest.skip("an operator manifest is installed")
    assert _failure(lambda: authenticate_runtime(_profile()))[2] == "runtime_unqualified"
    assert _failure(_run) == ("INTERNAL_ERROR", "claim", "confinement_unqualified")


def test_user_owned_file_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "file"
    path.write_bytes(b"x")
    with pytest.raises(ValueError, match="untrusted"):
        deployment_module._open_root_owned_file(str(path))  # pyright: ignore[reportPrivateUsage]


@pytest.mark.usefixtures("deployment")
def test_e1_e2_e3_live_checker_transcripts() -> None:
    """E1, E2, E3 against the real checker through execute_core."""
    for selector, conclusion in (("Anchor", "Goal → Goal"), ("Claim", "Goal")):
        execution = _run(selector=selector)
        assert (execution.stop, execution.code, execution.stderr) == ("exit", 0, b"")
        assert execution.stdout == (FIXTURES / f"{selector.lower()}.stdout").read_bytes()
        manifest = read_manifest(execution)
        assert (manifest.conclusion, manifest.items) == (conclusion, 4)
    swapped = (REJECTS / "AFaceAtAnEarlierSquareReadWithItsDimensionsSwapped.core.antt").read_text(
        encoding="utf-8"
    )
    axiom = BASE + "axiom bad : Goal\n\nClaim : Goal\nClaim = bad\n"
    for refused in (_run(swapped), _run(axiom)):
        assert (refused.stop, refused.code) == ("exit", 1)
        assert _verdict(refused) == "INTERNAL_ERROR"
    assert b"TypeMismatch" in _run(swapped).stderr
    missing = _run(BASE)
    assert (missing.stop, missing.code) == ("exit", 1)
    assert _failure(lambda: read_manifest(missing))[0] == "INTERNAL_ERROR"
    assert not _groups()


def _kill_sandbox_init(done: threading.Event) -> None:
    """Send SIGKILL from outside to the sandbox's PID 1 once it is sleeping."""
    while not done.is_set():
        for group in _groups():
            try:
                for pid in (group / "cgroup.procs").read_text().split():
                    status = Path(f"/proc/{pid}/status").read_text()
                    nspid = next(x for x in status.splitlines() if x.startswith("NSpid:")).split()
                    if len(nspid) > 2 and nspid[-1] == "1":
                        sleep(0.5)  # let it pass the launch marker
                        os.kill(int(pid), signal.SIGKILL)
                        return
            except (OSError, StopIteration):
                pass
        sleep(0.01)


def _silently_killed(monkeypatch: pytest.MonkeyPatch) -> Execution:
    _preflight(monkeypatch, "__import__('time').sleep(20)")
    done = threading.Event()
    killer = threading.Thread(target=_kill_sandbox_init, args=(done,))
    killer.start()
    try:
        return _run(seconds=10)
    finally:
        done.set()
        killer.join()


# Enough for bubblewrap and the Python preflight, too little for the checker on NUMERALS.
OOM_BYTES = 32 * 1024**2
NUMERALS = (
    "data Nat : Type 0 where\n  z : Nat\n  s : Nat → Nat\n\n"
    "Big : Nat\nBig = " + "s (" * 100_000 + "z" + ")" * 100_000 + "\n\nClaim : Nat\nClaim = Big\n"
)


@pytest.mark.usefixtures("deployment")
def test_e5_cgroup_oom_attestation_and_forced_wall_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    """E5: step limit 1, forced wall stop, attested cgroup OOM, silent signal on a live run."""
    with monkeypatch.context() as patch:
        text = linux_runner._PREFLIGHT  # pyright: ignore[reportPrivateUsage]
        patch.setattr(linux_runner, "_PREFLIGHT", text.replace("'10000000'", "'1'"))
        steps = _run()
        assert (steps.stop, steps.code) == ("steps", 3), steps.stderr
        assert _verdict(steps) == "UNKNOWN"
    with monkeypatch.context() as patch:
        _preflight(patch, "__import__('time').sleep(20)")
        wall = _run(seconds=2)
        assert wall.stop == "wall"
        assert _verdict(wall) == "TIMEOUT"
    with monkeypatch.context() as patch:
        patch.setattr(linux_runner, "_WORKER_MEMORY_BYTES", OOM_BYTES)
        oom = _run(NUMERALS)
        assert (oom.stop, oom.code) == ("memory", -9), (oom.stop, oom.code, oom.stderr)
        assert _verdict(oom) == "UNKNOWN"
    with monkeypatch.context() as patch:
        silent = _silently_killed(patch)
        assert (silent.stop, silent.code) == ("signal", -9)
        assert _verdict(silent) == "INTERNAL_ERROR"
    assert not _groups()


@pytest.mark.usefixtures("deployment")
def test_e8_cancellation_during_spawn_leaves_no_group_or_scratch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """E8: cancellation right after spawn, and a timeout with a descendant holding the pipe."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    spawned: list[Any] = []
    real_popen = supervisor.subprocess.Popen

    def popen(*args: Any, **kwargs: Any) -> Any:
        spawned.append(real_popen(*args, **kwargs))
        return spawned[-1]

    monkeypatch.setattr(supervisor.subprocess, "Popen", popen)

    def cancel() -> None:
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(supervisor.selectors, "DefaultSelector", cancel)
        with pytest.raises(KeyboardInterrupt):
            _run()
    assert len(spawned) == 1 and spawned[0].returncode is not None
    assert not _groups() and not list(tmp_path.iterdir())
    _preflight(monkeypatch, "os.fork(); __import__('time').sleep(20)")
    started = monotonic()
    assert _run(seconds=2).stop == "wall"
    assert monotonic() - started < 6
    assert not _groups() and not list(tmp_path.iterdir())


@pytest.mark.usefixtures("deployment")
def test_e12_undelegated_controller_or_missing_readonly_mount_never_launches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """E12: controller advertised but not delegated, or read-only mount unavailable."""
    real_capture = linux_runner.capture_process

    def refuse(*args: Any) -> Any:
        raise AssertionError("launched")

    # Root-owned: it lists memory and pids but this user may not use them.
    undelegated = Path("/sys/fs/cgroup/user.slice")
    assert {"memory", "pids"} <= set((undelegated / "cgroup.controllers").read_text().split())
    # A group whose parent enabled nothing has no controllers at all.
    outer = Path(tempfile.mkdtemp(prefix="e12-", dir=backend._cgroup_parent()))  # pyright: ignore[reportPrivateUsage]
    inner = outer / "inner"
    inner.mkdir()
    try:
        for parent in (undelegated, inner):
            with monkeypatch.context() as patch:
                patch.setattr(backend, "_cgroup_parent", lambda parent=parent: parent)
                patch.setattr(linux_runner, "capture_process", refuse)
                assert _failure(_run) == ("INTERNAL_ERROR", "claim", "isolation_failed")
    finally:
        inner.rmdir()
        outer.rmdir()

    def missing_source(argv: list[str], *args: Any) -> Any:
        index = next(i for i, item in enumerate(argv) if item.endswith("/Input.core.antt"))
        argv[index] += ".missing"
        return real_capture(argv, *args)

    monkeypatch.setattr(linux_runner, "capture_process", missing_source)
    assert _failure(_run) == ("INTERNAL_ERROR", "claim", "launch_failed")
    assert not _groups()


@pytest.mark.usefixtures("deployment")
def test_worker_has_no_network_and_no_writable_input(monkeypatch: pytest.MonkeyPatch) -> None:
    """Gate V1: nothing the worker can reach outside itself, and its inputs are read-only."""
    probe = "\n".join(
        (
            "import socket",
            "def t(f):",
            "    try:",
            "        f(); return 'allowed'",
            "    except OSError:",
            "        return 'refused'",
            "print(t(lambda: open('/Input.core.antt', 'ab')), t(lambda: open('/checker', 'ab')),"
            " t(lambda: open('/usr/x', 'w')), t(lambda: socket.create_connection(('1.1.1.1', 53), 1)),"
            " t(lambda: open('/sys/fs/cgroup/cgroup.procs', 'w')), sorted(os.listdir('/proc/self/fd'))[:4])",
            "sys.exit(0)",
        )
    )
    _preflight(monkeypatch, probe)
    execution = _run()
    assert execution.stdout.startswith(b"refused refused refused refused refused"), execution


@pytest.mark.usefixtures("deployment")
def test_e13_causal_attribution_of_stops(monkeypatch: pytest.MonkeyPatch) -> None:
    """E13: watermark alone, signal alone, proven worker OOM kill, timeout racing OOM."""
    hog = "if os.fork() == 0:\n    x = b'x' * (512 * 1024**2)\n    os._exit(0)\nos.wait()"
    with monkeypatch.context() as patch:
        # Watermark alone: most of the limit is used, nothing is killed, the run stands.
        patch.setattr(linux_runner, "_WORKER_MEMORY_BYTES", 256 * 1024**2)
        _preflight(patch, "x = b'x' * (200 * 1024**2); del x")
        high = _run()
        assert (high.stop, high.code) == ("exit", 0), high
    with monkeypatch.context() as patch:
        _preflight(patch, "sys.exit(137)")
        bare = _run()
        assert bare.stop == "signal" and _verdict(bare) == "INTERNAL_ERROR"
    with monkeypatch.context() as patch:
        silent = _silently_killed(patch)
        assert silent.stop == "signal" and _verdict(silent) == "INTERNAL_ERROR"
    with monkeypatch.context() as patch:
        patch.setattr(linux_runner, "_WORKER_MEMORY_BYTES", OOM_BYTES)
        oom = _run(NUMERALS)
        assert oom.stop == "memory" and _verdict(oom) == "UNKNOWN"
    for after in (hog + "\n__import__('time').sleep(20)", hog):
        # An OOM kill competing with a timeout, or with an apparent success.
        with monkeypatch.context() as patch:
            patch.setattr(linux_runner, "_WORKER_MEMORY_BYTES", 128 * 1024**2)
            _preflight(patch, after)
            mixed = _run(seconds=5)
            assert mixed.stop == "signal" and _verdict(mixed) == "INTERNAL_ERROR", mixed
    assert not _groups()


@pytest.mark.usefixtures("deployment")
def test_e15_vmrss_visible_inside_worker_namespace(monkeypatch: pytest.MonkeyPatch) -> None:
    """E15: unreadable or unparseable VmRSS inside the intended namespace gives INTERNAL_ERROR."""
    assert _run().code == 0  # the preflight found VmRSS in the real namespace
    text = linux_runner._PREFLIGHT  # pyright: ignore[reportPrivateUsage]
    with monkeypatch.context() as patch:
        patch.setattr(
            linux_runner, "_PREFLIGHT", text.replace("/proc/self/status", "/proc/self/statm")
        )
        assert _failure(_run) == ("INTERNAL_ERROR", "claim", "launch_failed")
    real_capture = linux_runner.capture_process

    def no_proc(argv: list[str], *args: Any) -> Any:
        index = argv.index("--proc")
        del argv[index : index + 2]
        return real_capture(argv, *args)

    monkeypatch.setattr(linux_runner, "capture_process", no_proc)
    assert _failure(_run) == ("INTERNAL_ERROR", "claim", "launch_failed")
    assert not _groups()
