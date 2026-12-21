# BEGIN FUNCTION INDEX
# hit_verifier.supervisor.capture_process(argv: list[str], cwd: str, env: dict[str, str], deadline_ns: int, cap: int) -> Capture | Capture a fresh POSIX process group, killing and reaping it on all paths.
# END FUNCTION INDEX
"""Bounded POSIX process capture; this is not an isolation boundary."""

import os
import selectors
import signal
import subprocess
from dataclasses import dataclass
from time import monotonic_ns, sleep
from typing import Literal


@dataclass(frozen=True, slots=True)
class Capture:
    stop: Literal["exit", "wall", "output", "spawn"]
    code: int | None
    stdout: bytes
    stderr: bytes
    # Filled in by the isolation runner; plain process capture cannot know either.
    launched: bool = False
    oom_kills: int = 0


def capture_process(
    argv: list[str], cwd: str, env: dict[str, str], deadline_ns: int, cap: int
) -> Capture:
    """Capture a fresh POSIX process group, killing and reaping it on all paths.

    The caller owns confinement and must not use this as an isolation mechanism.
    The deadline is absolute and the stream cap is inclusive and per stream.
    """
    if os.name != "posix" or not argv or cap < 0:
        raise ValueError("invalid supervisor configuration")
    if monotonic_ns() >= deadline_ns:
        return Capture("wall", None, b"", b"")
    try:
        process = subprocess.Popen(
            argv,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            close_fds=True,
            start_new_session=True,
        )
    except OSError:
        return Capture("spawn", None, b"", b"")
    assert process.stdout is not None and process.stderr is not None
    buffers = [bytearray(), bytearray()]
    stop: Literal["exit", "wall", "output"] = "exit"
    try:
        with selectors.DefaultSelector() as selector:
            for index, stream in enumerate((process.stdout, process.stderr)):
                os.set_blocking(stream.fileno(), False)
                selector.register(stream, selectors.EVENT_READ, index)
            while selector.get_map():
                remaining = (deadline_ns - monotonic_ns()) / 1_000_000_000
                if remaining <= 0:
                    stop = "wall"
                    break
                for key, _ in selector.select(remaining):
                    index = int(key.data)
                    data = os.read(key.fd, min(65536, cap - len(buffers[index]) + 1))
                    if not data:
                        selector.unregister(key.fileobj)
                    elif len(data) > cap - len(buffers[index]):
                        buffers[index].extend(data[: cap - len(buffers[index])])
                        stop = "output"
                        break
                    else:
                        buffers[index].extend(data)
                if stop != "exit":
                    break
            if stop == "exit":
                # Observe termination without reaping: the unreaped leader pins its PID
                # until the process group has been killed.
                while True:
                    observation = os.waitid(
                        os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT
                    )
                    if observation is not None:
                        break
                    remaining = (deadline_ns - monotonic_ns()) / 1_000_000_000
                    if remaining <= 0:
                        stop = "wall"
                        break
                    sleep(min(0.01, remaining))
    finally:
        try:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired as error:
                raise RuntimeError("process cleanup timed out") from error
        finally:
            process.stdout.close()
            process.stderr.close()
    return Capture(stop, process.returncode, bytes(buffers[0]), bytes(buffers[1]))
