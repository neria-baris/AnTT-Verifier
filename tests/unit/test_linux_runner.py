# BEGIN FUNCTION INDEX
# tests.unit.test_linux_runner.test_unavailable_isolation_never_spawns(monkeypatch, tmp_path: Path) -> None | E12 (host-independent half): absent bubblewrap raises before any child exists.
# tests.unit.test_linux_runner.test_invalid_selector_rejected_before_probe(tmp_path: Path) -> None | Undocumented
# tests.unit.test_linux_runner._no_spawn(monkeypatch) -> None | Undocumented
# tests.unit.test_linux_runner._no_spawn.<locals>.refuse(*args, **kwargs) | Undocumented
# tests.unit.test_linux_runner.test_ordinary_directory_rejected_as_cgroup_before_any_child(monkeypatch, tmp_path: Path) -> None | Cgroup regression: a non-cgroup2 directory is rejected before creating anything.
# tests.unit.test_linux_runner.test_missing_controller_delegation_never_spawns(monkeypatch, tmp_path: Path) -> None | E12 (host-independent half): memory or pids absent from cgroup.controllers means no launch.
# tests.unit.test_linux_runner.test_absent_control_file_fails_before_spawn(monkeypatch, tmp_path: Path) -> None | Cgroup regression: control files are never created; a missing one aborts before any spawn.
# END FUNCTION INDEX
from pathlib import Path

import pytest

from hit_verifier import linux_runner


def test_unavailable_isolation_never_spawns(monkeypatch, tmp_path: Path) -> None:
    """E12 (host-independent half): absent bubblewrap raises before any child exists."""
    monkeypatch.setattr(linux_runner.sys, "platform", "linux")
    monkeypatch.setattr(linux_runner.shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="isolation unavailable"):
        linux_runner.run_isolated(tmp_path / "checker", b"test", "Anchor", tmp_path, 1, 4)


def test_invalid_selector_rejected_before_probe(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unsupported runner configuration"):
        linux_runner.run_isolated(tmp_path / "checker", b"test", "other", tmp_path, 1, 4)


def _no_spawn(monkeypatch) -> None:
    def refuse(*args, **kwargs):
        raise AssertionError("spawned")

    monkeypatch.setattr(linux_runner, "capture_process", refuse)
    monkeypatch.setattr(linux_runner.sys, "platform", "linux")
    monkeypatch.setattr(linux_runner.shutil, "which", lambda _: "/usr/bin/bwrap")


def test_ordinary_directory_rejected_as_cgroup_before_any_child(
    monkeypatch, tmp_path: Path
) -> None:
    """Cgroup regression: a non-cgroup2 directory is rejected before creating anything."""
    _no_spawn(monkeypatch)
    monkeypatch.setattr(linux_runner, "_is_cgroup2", lambda _: False)
    with pytest.raises(RuntimeError, match="not a cgroup v2"):
        linux_runner.run_isolated(tmp_path / "checker", b"t", "Claim", tmp_path, 1, 4)
    assert list(tmp_path.iterdir()) == []


def test_missing_controller_delegation_never_spawns(monkeypatch, tmp_path: Path) -> None:
    """E12 (host-independent half): memory or pids absent from cgroup.controllers means no launch."""
    _no_spawn(monkeypatch)
    monkeypatch.setattr(linux_runner, "_is_cgroup2", lambda _: True)
    (tmp_path / "cgroup.controllers").write_text("cpu memory\n", encoding="ascii")
    with pytest.raises(RuntimeError, match="controllers unavailable"):
        linux_runner.run_isolated(tmp_path / "checker", b"t", "Claim", tmp_path, 1, 4)
    assert [p.name for p in tmp_path.iterdir()] == ["cgroup.controllers"]


def test_absent_control_file_fails_before_spawn(monkeypatch, tmp_path: Path) -> None:
    """Cgroup regression: control files are never created; a missing one aborts before any spawn."""
    _no_spawn(monkeypatch)
    monkeypatch.setattr(linux_runner, "_is_cgroup2", lambda _: True)
    (tmp_path / "cgroup.controllers").write_text("memory pids\n", encoding="ascii")
    checker = tmp_path / "checker"
    checker.write_bytes(b"x")
    monkeypatch.setattr(Path, "is_absolute", lambda _: True)
    with pytest.raises(OSError):
        linux_runner.run_isolated(checker, b"t", "Claim", tmp_path, 1, 4)
    (child,) = [p for p in tmp_path.iterdir() if p.name.startswith("hit-")]
    assert not (child / "memory.max").exists()
