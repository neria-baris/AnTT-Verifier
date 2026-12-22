# BEGIN FUNCTION INDEX
# tests.end_to_end.test_training_runtime.reward() -> Iterator[HitReward] | Undocumented
# tests.end_to_end.test_training_runtime._block(candidate: str) -> str | Undocumented
# tests.end_to_end.test_training_runtime.test_tb1_reference_cases_score_as_signed(reward: HitReward) -> None | Undocumented
# tests.end_to_end.test_training_runtime.test_an_answer_is_scored_against_its_own_question(reward: HitReward) -> None | Undocumented
# tests.end_to_end.test_training_runtime.test_tb2_workers_are_confined_apart_from_the_trainer(reward: HitReward) -> None | Undocumented
# tests.end_to_end.test_training_runtime.test_tb3_trl_gives_undecided_answers_no_advantage(reward: HitReward, tmp_path: Path) -> None | Undocumented
# tests.end_to_end.test_training_runtime.test_tb3_trl_gives_undecided_answers_no_advantage.<locals>.fixed_answers(completions: list[str], hit_spec: list[str], **extra: Any) -> Any | The tiny random model cannot write answers, so its text is replaced.
# tests.end_to_end.test_training_runtime.test_tb3_trl_gives_undecided_answers_no_advantage.<locals>.Recorder._generate_and_score_completions(self, inputs: Any) -> Any | Undocumented
# END FUNCTION INDEX
"""Training scores from the approved runtime: TB1-TB3 of docs/test-plans/training.md.

Run it from an ordinary, unconfined Linux process, like a trainer: the workers confine themselves.
TB3 also needs TRL, which is installed only in a separate training environment.
"""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from hit_verifier import backend, deployment
from hit_verifier.training import HitReward
from hit_verifier.types import Limits, Profile
from scripts.build_release_library import build_release_library

FIXTURES = Path(__file__).parents[1] / "reference/fixtures"
CASES: dict[str, dict[str, Any]] = json.loads((FIXTURES / "manifest.json").read_bytes())["cases"]
SCORES = {"VERIFIED": 1.0, "REFUTED": 0.0, "INVALID_TYPE": 0.0, "INVALID_SYNTAX": 0.0}
pytestmark = pytest.mark.skipif(
    not Path(deployment.APPROVED_MANIFEST_PATH).is_file(), reason="no approved runtime"
)


@pytest.fixture(scope="module")
def reward() -> Iterator[HitReward]:
    approved = json.loads(Path(deployment.APPROVED_MANIFEST_PATH).read_bytes())
    names = ("revision", "binary_sha256", "library_sha256", "verifier_revision", "lock_sha256")
    profile = Profile(*(approved[name] for name in names), Limits(**approved["limits"]))
    function = HitReward(profile, build_release_library(), workers=3)
    yield function
    processes = [worker._process for worker in function._workers]  # pyright: ignore[reportPrivateUsage]
    function.close()
    assert all(process is not None and process.returncode is not None for process in processes)
    assert not list(backend._cgroup_parent().glob("hit-*"))  # pyright: ignore[reportPrivateUsage]


def _block(candidate: str) -> str:
    return f"```hit\n{candidate}\n```"


def test_tb1_reference_cases_score_as_signed(reward: HitReward) -> None:
    # R18 and R19 are fault trials on the bytes of R01 and stay in test_system.py.
    cases = [name for name in CASES if name not in ("R18", "R19")]
    specs = [(FIXTURES / f"{name}.spec.json").read_text("utf-8") for name in cases]
    answers = [_block((FIXTURES / f"{name}.candidate.hit").read_text("utf-8")) for name in cases]
    expected = [SCORES.get(CASES[name]["status"]) for name in cases]
    assert dict(zip(cases, reward(answers, specs), strict=True)) == dict(
        zip(cases, expected, strict=True)
    )


def test_an_answer_is_scored_against_its_own_question(reward: HitReward) -> None:
    rows = {"edges": [], "squares": [], "marks": []}
    one, two = (
        json.dumps({"v": 1, "mode": "equivalence", "tag": "set", "points": points, **rows})
        for points in (["o"], ["o", "t"])
    )
    first, second = _block("hit v1 set { point p; }"), _block("hit v1 set { point p; point q; }")
    assert reward([first, second, first, second], [one, one, two, two]) == [1.0, 0.0, 0.0, 1.0]


def test_tb2_workers_are_confined_apart_from_the_trainer(reward: HitReward) -> None:
    trainer = Path("/proc/self/cgroup").read_text()
    for worker in reward._workers:  # pyright: ignore[reportPrivateUsage]
        assert worker._process is not None  # pyright: ignore[reportPrivateUsage]
        pid = worker._process.pid  # pyright: ignore[reportPrivateUsage]
        assert Path(f"/proc/{pid}/cgroup").read_text() != trainer
        assert Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[3] == str(pid)


def test_tb3_trl_gives_undecided_answers_no_advantage(reward: HitReward, tmp_path: Path) -> None:
    trl = pytest.importorskip("trl")
    datasets = pytest.importorskip("datasets")
    circle = {"points": ["p"], "edges": [["l", "p", "p"]], "squares": [], "marks": []}
    decided = json.dumps({"v": 1, "mode": "equivalence", "tag": "set", **circle})
    undecided = json.dumps({"v": 1, "mode": "equivalence", "tag": "raw", **circle})
    answers = {
        decided: ["point a;", "point a; point b;", "edge", "point a; edge x:a->a;"],
        undecided: ["point a; edge x:a->a;"] + ["point a; edge x:a->a; edge y:a->a;"] * 3,
    }
    scores: dict[str, list[float | None]] = {}
    advantages: dict[str, list[float]] = {}

    def fixed_answers(completions: list[str], hit_spec: list[str], **extra: Any) -> Any:
        """The tiny random model cannot write answers, so its text is replaced."""
        tags = {decided: "set", undecided: "raw"}
        texts = [
            _block(f"hit v1 {tags[spec]} {{ {answers[spec][index % 4]} }}")
            for index, spec in enumerate(hit_spec)
        ]
        values = reward(texts, hit_spec, **extra)
        for start in range(0, len(values), 4):
            scores[hit_spec[start]] = values[start : start + 4]
        return values

    class Recorder(trl.GRPOTrainer):
        def _generate_and_score_completions(self, inputs: Any) -> Any:
            output = super()._generate_and_score_completions(inputs)
            values = output["advantages"].tolist()
            for start in range(0, len(values), 4):
                advantages[inputs[start]["hit_spec"]] = values[start : start + 4]
            return output

    trainer = Recorder(
        model="trl-internal-testing/tiny-Qwen2ForCausalLM-2.5",
        reward_funcs=fixed_answers,
        train_dataset=datasets.Dataset.from_list(
            [{"prompt": "Define it.", "hit_spec": spec} for spec in answers]
        ),
        args=trl.GRPOConfig(
            output_dir=str(tmp_path),
            per_device_train_batch_size=8,
            num_generations=4,
            max_completion_length=4,
            max_steps=1,
            use_cpu=True,
            bf16=False,
            report_to="none",
        ),
    )
    trainer.train()
    assert scores == {decided: [1.0, 0.0, 0.0, 1.0], undecided: [1.0, None, None, None]}
    right, wrong, broken, also_right = advantages[decided]
    assert right == also_right > 0 > wrong == broken
    # One decided answer has nothing to be compared with: the whole group teaches nothing.
    assert advantages[undecided] == [0.0] * 4
    logged = {key: value for entry in trainer.state.log_history for key, value in entry.items()}
    assert (logged["hit/set/contrast"], logged["hit/raw/contrast"]) == (1.0, 0.0)
    # Beside a second reward function TRL would count None as 0.
    trainer.reward_funcs.append(fixed_answers)
    with pytest.raises(RuntimeError, match="another reward function"):
        reward([], [], trainer._log_metric)
