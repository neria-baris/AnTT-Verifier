# BEGIN FUNCTION INDEX
# hit_verifier.deployment.decode_deployment_manifest(data: bytes, profile: Profile) -> DeploymentManifest | Decode bounded metadata matching a profile; never treat it as approval.
# hit_verifier.deployment.decode_deployment_manifest.<locals>.unique(pairs: list[tuple[str, Any]]) -> dict[str, Any] | Undocumented
# hit_verifier.deployment._open_root_owned_file(path: str) -> int | Open an absolute file through root-owned, non-writable, non-symlink components.
# hit_verifier.deployment.authenticate_deployment(profile: Profile) -> DeploymentManifest | Authenticate operator metadata and files; does not qualify confinement.
# END FUNCTION INDEX
"""Strict decoding of deployment metadata, without granting runtime authority."""

import json
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any, cast

from .types import Profile


@dataclass(frozen=True, slots=True)
class DeploymentManifest:
    binary_path: str
    lock_path: str
    runner_path: str
    runner_sha256: str


def decode_deployment_manifest(data: bytes, profile: Profile) -> DeploymentManifest:
    """Decode bounded metadata matching a profile; never treat it as approval."""

    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    if len(data) > 16384:
        raise ValueError("manifest too large")
    try:
        value: Any = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        raise ValueError("invalid manifest") from error
    keys = {
        "revision",
        "binary_sha256",
        "library_sha256",
        "verifier_revision",
        "lock_sha256",
        "limits",
        "binary_path",
        "lock_path",
        "runner_path",
        "runner_sha256",
    }
    if not isinstance(value, dict) or set(cast(dict[str, Any], value)) != keys:
        raise ValueError("invalid manifest keys")
    value = cast(dict[str, Any], value)
    expected = {
        "revision": profile.revision,
        "binary_sha256": profile.binary_sha256,
        "library_sha256": profile.library_sha256,
        "verifier_revision": profile.verifier_revision,
        "lock_sha256": profile.lock_sha256,
    }
    if any(value[key] != expected_value for key, expected_value in expected.items()):
        raise ValueError("profile mismatch")
    for key in ("binary_sha256", "library_sha256", "lock_sha256", "runner_sha256"):
        if not isinstance(value[key], str) or re.fullmatch(r"[0-9a-f]{64}", value[key]) is None:
            raise ValueError("invalid digest")
    limits: Any = value["limits"]
    expected_limits = {
        "wall_ms": profile.limits.wall_ms,
        "process_bytes": profile.limits.process_bytes,
        "steps": profile.limits.steps,
        "stream_bytes": profile.limits.stream_bytes,
    }
    if (
        not isinstance(limits, dict)
        or set(cast(dict[str, Any], limits)) != set(expected_limits)
        or any(
            type(cast(dict[str, Any], limits)[k]) is not int or cast(dict[str, Any], limits)[k] != v
            for k, v in expected_limits.items()
        )
    ):
        raise ValueError("invalid limits")
    for key in ("binary_path", "lock_path", "runner_path"):
        path = value[key]
        if (
            not isinstance(path, str)
            or not PurePosixPath(path).is_absolute()
            or ".." in PurePosixPath(path).parts
            or "\x00" in path
        ):
            raise ValueError("invalid path")
    return DeploymentManifest(
        value["binary_path"], value["lock_path"], value["runner_path"], value["runner_sha256"]
    )


# This fixed location is provisioned by the operator, never by a request.
APPROVED_MANIFEST_PATH = "/etc/hit-verifier/approved-runtime.json"


def _open_root_owned_file(path: str) -> int:
    """Open an absolute file through root-owned, non-writable, non-symlink components."""
    import os
    import stat

    parts = PurePosixPath(path).parts
    if not parts or parts[0] != "/" or len(parts) < 2 or ".." in parts:
        raise ValueError("invalid trusted path")
    directory_flag = cast(int, getattr(os, "O_DIRECTORY"))  # noqa: B009
    nofollow_flag = cast(int, getattr(os, "O_NOFOLLOW"))  # noqa: B009
    cloexec_flag = cast(int, getattr(os, "O_CLOEXEC"))  # noqa: B009
    directory = os.open("/", os.O_RDONLY | directory_flag | nofollow_flag)
    try:
        for index, part in enumerate(parts[1:]):
            info = os.fstat(directory)
            if info.st_uid != 0 or info.st_mode & 0o022:
                raise ValueError("untrusted directory")
            final = index == len(parts) - 2
            flags = os.O_RDONLY | nofollow_flag | cloexec_flag
            if not final:
                flags |= directory_flag
            child = os.open(part, flags, dir_fd=directory)
            os.close(directory)
            directory = child
        info = os.fstat(directory)
        if info.st_uid != 0 or info.st_mode & 0o022 or not stat.S_ISREG(info.st_mode):
            raise ValueError("untrusted file")
        result = directory
        directory = -1
        return result
    finally:
        if directory != -1:
            os.close(directory)


def authenticate_deployment(profile: Profile) -> DeploymentManifest:
    """Authenticate operator metadata and files; does not qualify confinement."""
    import hashlib
    import os
    import sys

    if sys.platform != "linux":
        raise ValueError("Linux required")
    descriptor = _open_root_owned_file(APPROVED_MANIFEST_PATH)
    with os.fdopen(descriptor, "rb") as stream:
        manifest = decode_deployment_manifest(stream.read(16385), profile)
    for path, expected in (
        (manifest.binary_path, profile.binary_sha256),
        (manifest.lock_path, profile.lock_sha256),
        (manifest.runner_path, manifest.runner_sha256),
    ):
        descriptor = _open_root_owned_file(path)
        with os.fdopen(descriptor, "rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != expected:
            raise ValueError("trusted file digest mismatch")
    return manifest
