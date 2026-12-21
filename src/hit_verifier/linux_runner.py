# BEGIN FUNCTION INDEX
# hit_verifier.linux_runner._is_cgroup2(path: Path) -> bool | Check filesystem type using Linux statfs before creating any child.
# hit_verifier.linux_runner._write_control(path: Path, value: str) -> None | Write an existing control file without ever creating one.
# hit_verifier.linux_runner._cleanup_group(group: Path) -> None | Kill the worker tree and wait at most two seconds for it to empty.
# hit_verifier.linux_runner.run_isolated(binary: Path, source: bytes, selector: str, cgroup_parent: Path, deadline_ns: int, stream_limit: int) -> Capture | Run a candidate in provisioned Linux isolation; not a release authorization.
# END FUNCTION INDEX
"""Linux cgroup and bubblewrap runner, not yet qualified (gate V1).

Its installed copy is the runner named by the deployment manifest. See docs/design/backend.md.
"""

import ctypes
import os
import shutil
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from time import monotonic, sleep

from .supervisor import Capture, capture_process

# Written by the preflight right before the checker exec, so that a failed setup is never
# mistaken for a checker answer. It is removed from the captured stderr.
_LAUNCH_MARKER = b"hit-verifier: launch\n"
# Production value from contracts/protocol.md. Only tests replace it.
_WORKER_MEMORY_BYTES = 6 * 1024**3

_PREFLIGHT = """import os, re, sys
with open('/proc/self/status', 'rb') as f:
    status = f.read(4096)
match = re.search(rb'^VmRSS:\\s*([1-9][0-9]*)\\s+kB\\s*$', status, re.M)
if match is None:
    sys.exit(125)
os.write(2, b'hit-verifier: launch\\n')
os.execv('/checker', ['/checker', '--kernel', 'both', '-j', '1', '--step-limit', '10000000', '--process-memory', '4GiB', '--show', sys.argv[1], '/Input.core.antt'])
"""


def _is_cgroup2(path: Path) -> bool:
    """Check filesystem type using Linux statfs before creating any child."""
    libc = ctypes.CDLL(None, use_errno=True)
    statfs = libc.statfs
    statfs.argtypes = (ctypes.c_char_p, ctypes.c_void_p)
    statfs.restype = ctypes.c_int
    storage = ctypes.create_string_buffer(512)
    if statfs(os.fsencode(path), storage) != 0:
        raise OSError(ctypes.get_errno(), "statfs failed")
    return ctypes.c_long.from_buffer(storage).value == 0x63677270


def _write_control(path: Path, value: str) -> None:
    """Write an existing control file without ever creating one."""
    descriptor = os.open(path, os.O_WRONLY)
    try:
        data = value.encode("ascii")
        if os.write(descriptor, data) != len(data):
            raise OSError("short cgroup control write")
    finally:
        os.close(descriptor)


def _cleanup_group(group: Path) -> None:
    """Kill the worker tree and wait at most two seconds for it to empty."""
    _write_control(group / "cgroup.kill", "1")
    deadline = monotonic() + 2
    while True:
        events = (group / "cgroup.events").read_text(encoding="ascii").splitlines()
        if "populated 0" in events:
            group.rmdir()
            return
        if monotonic() >= deadline:
            raise RuntimeError("cgroup cleanup timed out")
        sleep(0.01)


def run_isolated(
    binary: Path,
    source: bytes,
    selector: str,
    cgroup_parent: Path,
    deadline_ns: int,
    stream_limit: int,
) -> Capture:
    """Run a candidate in provisioned Linux isolation; not a release authorization.

    The caller must authenticate all files and independently qualify the runtime.
    Setup and cleanup errors propagate. The result reports whether the checker was launched
    and the OOM kill count of this run's own cgroup; the caller attributes causes.
    """
    if sys.platform != "linux" or selector not in ("Anchor", "Claim"):
        raise ValueError("unsupported runner configuration")
    bubblewrap = shutil.which("bwrap")
    if bubblewrap is None or not cgroup_parent.is_dir():
        raise RuntimeError("isolation unavailable")
    if not _is_cgroup2(cgroup_parent):
        raise RuntimeError("not a cgroup v2 filesystem")
    controllers = (cgroup_parent / "cgroup.controllers").read_text(encoding="ascii").split()
    if not {"memory", "pids"}.issubset(controllers):
        raise RuntimeError("required cgroup controllers unavailable")
    if not binary.is_absolute() or not binary.is_file():
        raise ValueError("invalid checker path")
    group = Path(tempfile.mkdtemp(prefix="hit-", dir=cgroup_parent))
    try:
        _write_control(group / "memory.max", str(_WORKER_MEMORY_BYTES))
        _write_control(group / "memory.swap.max", "0")
        _write_control(group / "pids.max", "32")
        if not (group / "cgroup.kill").exists():
            raise RuntimeError("cgroup.kill unavailable")
        with tempfile.TemporaryDirectory(prefix="hit-input-") as scratch:
            scratch_path = Path(scratch)
            input_path = scratch_path / "Input.core.antt"
            input_path.write_bytes(source)
            input_path.chmod(0o444)
            command = [
                bubblewrap,
                "--die-with-parent",
                "--unshare-all",
                # The checker is PID 1: no in-sandbox reaper, so an OOM victim is unambiguous.
                "--as-pid-1",
                "--new-session",
                "--uid",
                "65534",
                "--gid",
                "65534",
                "--proc",
                "/proc",
                "--dev",
                "/dev",
                "--ro-bind",
                "/usr",
                "/usr",
                "--ro-bind",
                "/lib",
                "/lib",
            ]
            for path in ("/lib64", "/bin"):
                if Path(path).exists():
                    command.extend(["--ro-bind", path, path])
            command.extend(
                [
                    "--ro-bind",
                    str(binary),
                    "/checker",
                    "--ro-bind",
                    str(input_path),
                    "/Input.core.antt",
                    "--chdir",
                    "/",
                    "/usr/bin/python3",
                    "-c",
                    _PREFLIGHT,
                    selector,
                ]
            )
            # Join before executing bubblewrap. A failure exits without launching it.
            join = (
                "import os,sys; "
                "open(sys.argv[1]+'/cgroup.procs','w').write(str(os.getpid())); "
                "os.execv(sys.argv[2],sys.argv[2:])"
            )
            captured = capture_process(
                [sys.executable, "-c", join, str(group), *command],
                scratch,
                {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"},
                deadline_ns,
                stream_limit + len(_LAUNCH_MARKER),
            )
            events = (group / "memory.events").read_text(encoding="ascii").split()
            stderr = captured.stderr.removeprefix(_LAUNCH_MARKER)
            over = len(captured.stdout) > stream_limit or len(stderr) > stream_limit
            return replace(
                captured,
                stop="output" if over else captured.stop,
                stdout=captured.stdout[:stream_limit],
                stderr=stderr[:stream_limit],
                launched=captured.stderr.startswith(_LAUNCH_MARKER),
                oom_kills=int(events[events.index("oom_kill") + 1]),
            )
    finally:
        _cleanup_group(group)
