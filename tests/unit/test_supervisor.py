# BEGIN FUNCTION INDEX
# tests.unit.test_supervisor.run(code: str, cap: int, seconds: int=3) | Undocumented
# tests.unit.test_supervisor.test_concurrent_streams_and_inclusive_cap() | Supervisor primitive: simultaneous streams filled to exactly the cap are fully kept.
# tests.unit.test_supervisor.test_output_overflow() | Supervisor primitive: one byte beyond the cap stops the run with stop == output.
# tests.unit.test_supervisor.test_deadline_with_descendant_holding_pipe() | E8 (timeout half): a descendant holding the pipe is killed at the deadline.
# tests.unit.test_supervisor.test_e7_four_mib_streams_at_cap_then_one_extra_byte() | E7: simultaneous 4 MiB streams are collected at the cap; one extra byte terminates.
# END FUNCTION INDEX
import os
import sys
from time import monotonic_ns

import pytest

from hit_verifier.supervisor import capture_process

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX process groups required")


def run(code: str, cap: int, seconds: int = 3):
    return capture_process(
        [sys.executable, "-c", code],
        os.getcwd(),
        dict(os.environ),
        monotonic_ns() + seconds * 1_000_000_000,
        cap,
    )


def test_concurrent_streams_and_inclusive_cap():
    """Supervisor primitive: simultaneous streams filled to exactly the cap are fully kept."""
    result = run(
        "import os, threading; t=threading.Thread(target=lambda: os.write(2, b'b'*200000)); t.start(); os.write(1, b'a'*200000); t.join()",
        200000,
    )
    assert result.stop == "exit"
    assert result.stdout == b"a" * 200000
    assert result.stderr == b"b" * 200000


def test_output_overflow():
    """Supervisor primitive: one byte beyond the cap stops the run with stop == output."""
    result = run("import os; os.write(1, b'x'*101)", 100)
    assert result.stop == "output"
    assert result.stdout == b"x" * 100


def test_deadline_with_descendant_holding_pipe():
    """E8 (timeout half): a descendant holding the pipe is killed at the deadline."""
    result = run("import os,time; os.fork(); time.sleep(10)", 100, 1)
    assert result.stop == "wall"


def test_e7_four_mib_streams_at_cap_then_one_extra_byte():
    """E7: simultaneous 4 MiB streams are collected at the cap; one extra byte terminates."""
    cap = 4 * 1024 * 1024
    writer = (
        "import sys, threading\n"
        "def put(fd, n):\n"
        "    data = b'x' * n\n"
        "    view = memoryview(data)\n"
        "    while view:\n"
        "        view = view[__import__('os').write(fd, view):]\n"
        "t = threading.Thread(target=put, args=(2, %d)); t.start(); put(1, %d); t.join()\n"
    )
    exact = run(writer % (cap, cap), cap, seconds=20)
    assert exact.stop == "exit"
    assert len(exact.stdout) == cap and len(exact.stderr) == cap
    over = run(writer % (cap, cap + 1), cap, seconds=20)
    assert over.stop == "output"
    assert len(over.stdout) == cap
