# BEGIN FUNCTION INDEX
# tests.unit.test_training.block(text: str) -> str | Undocumented
# tests.unit.test_training.asked(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path | Undocumented
# tests.unit.test_training.words(log: Path) -> list[str] | Undocumented
# tests.unit.test_training.test_copies_share_one_verification_but_nothing_survives_the_call(asked: Path) -> None | Undocumented
# tests.unit.test_training.test_scores_keep_the_input_order(asked: Path) -> None | Undocumented
# tests.unit.test_training.test_masked_batch_lost_worker_and_broken_question(asked: Path) -> None | Undocumented
# tests.unit.test_training.test_silent_worker_is_lost(asked: Path, monkeypatch: pytest.MonkeyPatch) -> None | Undocumented
# tests.unit.test_training.test_a_verifier_that_always_agrees_is_refused(asked: Path, monkeypatch: pytest.MonkeyPatch) -> None | Undocumented
# tests.unit.test_training.test_only_a_single_block_is_an_answer(completion: str, candidate: bytes | None) -> None | Undocumented
# tests.unit.test_training.test_an_archived_result_is_not_an_answer() -> None | Undocumented
# tests.unit.test_training.test_score_policy(monkeypatch: pytest.MonkeyPatch, status, phase, value: int | None, expected: int | None) -> None | Undocumented
# tests.unit.test_training.test_rates_need_both_scores_for_contrast() -> None | Undocumented
# tests.unit.test_training.test_trl_that_scores_undecided_as_zero_is_refused(monkeypatch: pytest.MonkeyPatch, installed: str, accepted: bool) -> None | Undocumented
# END FUNCTION INDEX
"""Training scores without the runtime: TA1-TA8 of docs/test-plans/training.md.

The fake worker is a real child process that speaks the worker protocol; only its verdicts are fake.
"""

import json
import sys
from pathlib import Path

import pytest

from hit_verifier import training
from hit_verifier.training import HitReward, Outcome, extract_candidate, score, summarize
from hit_verifier.types import Event, Failure, Limits, Profile, Result, Reward

PROFILE = Profile("v", "a", "b", "c", "d", Limits(1, 1, 1, 1))
FAKE = """
import json, os, sys, time
from base64 import b64decode
sys.stdin.readline()
for line in sys.stdin:
    spec, candidate = (b64decode(part).decode() for part in json.loads(line))
    with open(f"{sys.argv[1]}-{os.getpid()}", "a") as log:
        log.write(json.dumps(candidate) + "\\n")
    word = candidate.split()[0]
    if word == "die":
        os._exit(1)
    if word == "slow":
        time.sleep(0.5)
    known = {"hit v1 set { point p; }": 1, "hit v1 set { point p; point q; }": 0}
    if spec == "broken":
        reply = ["UNSUPPORTED", "spec", "shape_limit", None]
    elif word == "unknown":
        reply = ["UNKNOWN", "plan", "no_recipe", None]
    else:
        value = known.get(candidate, int(word in ("right", "slow")))
        reply = ["VERIFIED" if value else "REFUTED", "audit", "ok", value]
    print(json.dumps(reply), flush=True)
"""
SPEC = json.dumps({"tag": "set"})


def block(text: str) -> str:
    return f"Reasoning.\n```hit\n{text}\n```\n"


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    script, log = tmp_path / "fake.py", tmp_path / "asked"
    script.write_text(FAKE)
    monkeypatch.setattr(training, "_WORKER_COMMAND", (sys.executable, str(script), str(log)))
    return log


def words(log: Path) -> list[str]:
    # One file per worker: simultaneous appends to one file can lose a line on Windows.
    lines = [line for part in log.parent.glob("asked-*") for line in part.read_text().splitlines()]
    asked = [json.loads(line).strip() for line in lines]
    return sorted(text for text in asked if not text.startswith("hit v1"))


def test_copies_share_one_verification_but_nothing_survives_the_call(asked: Path) -> None:
    metrics: dict[str, float] = {}
    reward = HitReward(PROFILE, b"", workers=2)
    try:
        batch = [block("right"), block("wrong"), block("right"), block("right"), block("unknown")]
        first = reward(batch, [SPEC] * 5, metrics.__setitem__, prompts=["ignored"])
        assert first == [1.0, 0.0, 1.0, 1.0, None]
        assert words(asked) == ["right", "unknown", "wrong"]
        assert metrics["hit/set/decided"] == pytest.approx(2 / 3)
        assert metrics["hit/set/right_of_decided"] == 0.5
        assert metrics["hit/set/unknown"] == pytest.approx(1 / 3)
        assert metrics["hit/set/contrast"] == 1.0
        reward([block("right")], [SPEC])
        assert words(asked) == ["right", "right", "unknown", "wrong"]
    finally:
        reward.close()


def test_scores_keep_the_input_order(asked: Path) -> None:
    reward = HitReward(PROFILE, b"", workers=3)
    try:
        batch = [block("slow"), block("wrong"), block("unknown"), "no block", block("right")]
        assert reward(batch, [SPEC] * 5) == [1.0, 0.0, None, 0.0, 1.0]
        with pytest.raises(ValueError):
            reward(batch, [SPEC])
    finally:
        reward.close()


def test_masked_batch_lost_worker_and_broken_question(asked: Path) -> None:
    reward = HitReward(PROFILE, b"", workers=1)
    try:
        assert reward([block("unknown")] * 3, [SPEC] * 3) == [None] * 3
        assert reward([block("die"), block("right")], [SPEC] * 2) == [None, 1.0]
        with pytest.raises(RuntimeError, match="no request could be verified"):
            reward([block("die"), "no block"], [SPEC] * 2)
        with pytest.raises(ValueError, match="broken question"):
            reward([block("right")], ["broken"])
        assert reward([block("right")], [SPEC]) == [1.0]
    finally:
        reward.close()


def test_silent_worker_is_lost(asked: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reward = HitReward(PROFILE, b"", workers=1)
    monkeypatch.setattr(training, "_REPLY_SECONDS", 0.1)
    try:
        with pytest.raises(RuntimeError, match="worker_lost"):
            reward([block("slow")], [SPEC])
    finally:
        reward.close()


def test_a_verifier_that_always_agrees_is_refused(
    asked: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    del asked
    monkeypatch.setattr(training, "_CHECKS", {b"right": 1, b"right too": 0})
    with pytest.raises(RuntimeError, match="not working"):
        HitReward(PROFILE, b"", workers=1)


@pytest.mark.parametrize(
    ("completion", "candidate"),
    [
        ("```\nhit v1\n```", b"hit v1\n"),
        ("a\n```hit\nx;\ny;\n```\nb", b"x;\ny;\n"),
        ([{"role": "assistant", "content": "```\nz\n```"}], b"z\n"),
        ("```\n\u05d0\n```", "\u05d0\n".encode()),
        ("```\n\ud800\n```", b"\xed\xa0\x80\n"),
        ("hit v1", None),
        ("```\nx", None),
        ("```\nx\n```\n```\ny\n```", None),
        ("```\nx\n```\n```", None),
        ("", None),
    ],
)
def test_only_a_single_block_is_an_answer(completion: str, candidate: bytes | None) -> None:
    assert extract_candidate(completion) == candidate


def test_an_archived_result_is_not_an_answer() -> None:
    result = Result("VERIFIED", "", "", PROFILE, (Event("audit", 0, "ok"),), (), None)
    with pytest.raises(TypeError):
        extract_candidate(result)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        extract_candidate([{"content": result}])


@pytest.mark.parametrize(
    ("status", "phase", "value", "expected"),
    [
        ("VERIFIED", "audit", 1, 1),
        ("REFUTED", "audit", 0, 0),
        ("INVALID_SYNTAX", "parse", None, 0),
        ("INVALID_TYPE", "bind", None, 0),
        ("INVALID_SYNTAX", "spec", None, None),
        ("INVALID_TYPE", "spec", None, None),
        ("UNSUPPORTED", "parse", None, None),
        ("UNSUPPORTED", "bind", None, None),
        ("UNKNOWN", "plan", None, None),
        ("TIMEOUT", "bind", None, None),
        ("INTERNAL_ERROR", "bind", None, None),
    ],
)
def test_score_policy(
    monkeypatch: pytest.MonkeyPatch, status, phase, value: int | None, expected: int | None
) -> None:
    result = Result(status, "", "", PROFILE, (Event(phase, 0, "why"),), (), None)
    monkeypatch.setattr(training, "verify", lambda *_: result)
    if value is not None:
        with pytest.raises(Failure):
            score(b"", b"", b"", PROFILE)  # a decision without evidence is never a score
        monkeypatch.setattr(training, "project_reward", lambda _: Reward(value, True))
    assert score(b"", b"", b"", PROFILE) == Outcome(status, phase, "why", expected)


def test_rates_need_both_scores_for_contrast() -> None:
    right, unknown = Outcome("VERIFIED", "audit", "ok", 1), Outcome("UNKNOWN", "plan", "no", None)
    raw = b'{"tag": "raw"}'
    rates = summarize([(raw, b"a"), (raw, b"b")], [right, unknown])
    assert (rates["hit/raw/contrast"], rates["hit/raw/decided"]) == (0.0, 0.5)
    assert "hit/raw/right_of_decided" not in summarize([(raw, b"b")], [unknown])


@pytest.mark.parametrize(("installed", "accepted"), [("1.5.1", False), ("1.6.0", True)])
def test_trl_that_scores_undecided_as_zero_is_refused(
    monkeypatch: pytest.MonkeyPatch, installed: str, accepted: bool
) -> None:
    monkeypatch.setattr(training, "version", lambda _: installed)
    if accepted:
        training._require_masking_trl()
    else:
        with pytest.raises(RuntimeError, match="undecided"):
            training._require_masking_trl()
