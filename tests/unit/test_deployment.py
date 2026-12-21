# BEGIN FUNCTION INDEX
# tests.unit.test_deployment.test_manifest_is_strict_and_does_not_approve_runtime() -> None | Decoder accepts only the exact schema; it approves no runtime.
# tests.unit.test_deployment.test_authentication_checks_all_content(tmp_path, monkeypatch) -> None | Content digests are checked; E6 changed-binary-hash variant is the final assertion.
# END FUNCTION INDEX
import json

import pytest

from hit_verifier.deployment import decode_deployment_manifest
from hit_verifier.types import Limits, Profile


def test_manifest_is_strict_and_does_not_approve_runtime() -> None:
    """Decoder accepts only the exact schema; it approves no runtime."""
    digest = "a" * 64
    profile = Profile("v", digest, digest, "commit", digest, Limits(1, 2, 3, 4))
    obj = {
        "revision": "v",
        "binary_sha256": digest,
        "library_sha256": digest,
        "verifier_revision": "commit",
        "lock_sha256": digest,
        "limits": {"wall_ms": 1, "process_bytes": 2, "steps": 3, "stream_bytes": 4},
        "binary_path": "/bin/checker",
        "lock_path": "/opt/lock",
        "runner_path": "/opt/runner",
        "runner_sha256": digest,
    }
    assert (
        decode_deployment_manifest(json.dumps(obj).encode(), profile).binary_path == "/bin/checker"
    )
    for key, value in (
        ("binary_path", "relative"),
        ("runner_sha256", "BAD"),
        ("revision", "wrong"),
        ("extra", 1),
    ):
        modified = dict(obj)
        modified[key] = value
        with pytest.raises(ValueError):
            decode_deployment_manifest(json.dumps(modified).encode(), profile)
    with pytest.raises(ValueError):
        decode_deployment_manifest(b'{"revision":1,"revision":2}', profile)


def test_authentication_checks_all_content(tmp_path, monkeypatch) -> None:
    """Content digests are checked; E6 changed-binary-hash variant is the final assertion."""
    import hashlib
    import os
    import sys

    import hit_verifier.deployment as deployment

    contents = {"/bin/checker": b"checker", "/opt/lock": b"lock", "/opt/runner": b"runner"}
    hashes = {name: hashlib.sha256(value).hexdigest() for name, value in contents.items()}
    profile = Profile(
        "v", hashes["/bin/checker"], "a" * 64, "commit", hashes["/opt/lock"], Limits(1, 2, 3, 4)
    )
    manifest = {
        "revision": "v",
        "binary_sha256": profile.binary_sha256,
        "library_sha256": profile.library_sha256,
        "verifier_revision": "commit",
        "lock_sha256": profile.lock_sha256,
        "limits": {"wall_ms": 1, "process_bytes": 2, "steps": 3, "stream_bytes": 4},
        "binary_path": "/bin/checker",
        "lock_path": "/opt/lock",
        "runner_path": "/opt/runner",
        "runner_sha256": hashes["/opt/runner"],
    }
    paths = {}
    for index, (name, data) in enumerate(contents.items()):
        paths[name] = tmp_path / str(index)
        paths[name].write_bytes(data)
    paths[deployment.APPROVED_MANIFEST_PATH] = tmp_path / "manifest"
    paths[deployment.APPROVED_MANIFEST_PATH].write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(
        deployment, "_open_root_owned_file", lambda path: os.open(paths[path], os.O_RDONLY)
    )
    monkeypatch.setattr(sys, "platform", "linux")
    assert deployment.authenticate_deployment(profile).runner_path == "/opt/runner"
    paths["/opt/runner"].write_bytes(b"tampered")
    with pytest.raises(ValueError, match="digest mismatch"):
        deployment.authenticate_deployment(profile)
    # E6: a changed checker binary (runner restored) is rejected on its own.
    paths["/opt/runner"].write_bytes(contents["/opt/runner"])
    assert deployment.authenticate_deployment(profile).binary_path == "/bin/checker"
    paths["/bin/checker"].write_bytes(b"changed checker")
    with pytest.raises(ValueError, match="digest mismatch"):
        deployment.authenticate_deployment(profile)
