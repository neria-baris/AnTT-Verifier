# BEGIN FUNCTION INDEX
# hit_verifier.training.extract_candidate(completion: Completion) -> bytes | None | Return the content of the only fenced block of the answer, or None.
# hit_verifier.training._Worker.__init__(self, profile: Profile, library: bytes) -> None | Undocumented
# hit_verifier.training._Worker._start(self) -> subprocess.Popen[bytes] | Undocumented
# hit_verifier.training._Worker._send(process: subprocess.Popen[bytes], message: object) -> None | Undocumented
# hit_verifier.training._Worker.ask(self, spec: bytes, candidate: bytes) -> Outcome | Verify one pair. A lost worker is INTERNAL_ERROR, never a score.
# hit_verifier.training._Worker.close(self) -> None | Undocumented
# hit_verifier.training.HitReward.__init__(self, profile: Profile, library: bytes, workers: int=4) -> None | Start the workers; raise unless each decides a known right and a known wrong pair.
# hit_verifier.training.HitReward._check(worker: _Worker) -> list[Outcome] | Undocumented
# hit_verifier.training.HitReward._ask(self, request: tuple[bytes, bytes]) -> Outcome | Undocumented
# hit_verifier.training.HitReward.__call__(self, completions: Sequence[Completion], hit_spec: Sequence[str], log_metric: Callable[[str, float], None] | None=None, **_: object) -> list[float | None] | Verify every completion afresh against its own question; keep the input order.
# hit_verifier.training.HitReward.close(self) -> None | Stop every worker. They also stop by themselves when this process ends.
# hit_verifier.training.summarize(requests: Sequence[tuple[bytes, bytes | None]], results: Sequence[Outcome]) -> dict[str, float] | Return rates per tag, counting each distinct answer to a question once.
# hit_verifier.training._tag(spec: bytes) -> str | Name the question's tag for reporting; a broken question is reported as such.
# hit_verifier.training._require_masking_trl() -> None | Refuse TRL before 1.6: it turns None from the only reward function into reward 0.
# hit_verifier.training.score(spec: bytes, candidate: bytes, library: bytes, profile: Profile) -> Outcome | Verify one pair in this process and apply the training policy to its result.
# hit_verifier.training._serve() -> None | Answer requests from standard input until it closes.
# END FUNCTION INDEX
"""Training scores from fresh verification. See docs/design/training.md."""

import json
import os
import re
import subprocess
import sys
from base64 import b64decode, b64encode
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from queue import SimpleQueue
from threading import Timer
from typing import Any, cast

from .orchestrator import verify
from .reward import project_reward
from .types import Limits, Profile

type Completion = str | list[dict[str, Any]]

_WORKER_COMMAND = (
    *("systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=2G", "--"),
    *(sys.executable, "-m", "hit_verifier.training"),
)
# verify() stops itself after 60 s; a worker silent for longer is lost.
_REPLY_SECONDS = 90
_FENCE = re.compile(r"^```", re.MULTILINE)
_ANSWER = re.compile(r"^```[^\n`]*\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)
_CHECK_SPEC = json.dumps(
    {
        "v": 1,
        "mode": "equivalence",
        "tag": "set",
        "points": ["o"],
        "edges": [],
        "squares": [],
        "marks": [],
    }
).encode()
_CHECKS = {b"hit v1 set { point p; }": 1, b"hit v1 set { point p; point q; }": 0}


@dataclass(frozen=True, slots=True)
class Outcome:
    """What one request ended in; score is None when it must not influence training."""

    status: str
    phase: str
    detail: str
    score: int | None


_NO_ANSWER = Outcome("NO_ANSWER", "parse", "no_single_block", 0)


def extract_candidate(completion: Completion) -> bytes | None:
    """Return the content of the only fenced block of the answer, or None."""
    text = completion if isinstance(completion, str) else completion[-1]["content"]
    if not isinstance(text, str):
        raise TypeError("a completion must be text")
    answer = _ANSWER.search(text)
    if answer is None or len(_FENCE.findall(text)) != 2:
        return None
    return answer[1].encode("utf-8", "surrogatepass")


class _Worker:
    """One confined verification process. A lost process is replaced on its next request."""

    def __init__(self, profile: Profile, library: bytes) -> None:
        self._hello = {"profile": asdict(profile), "library": b64encode(library).decode()}
        self._process: subprocess.Popen[bytes] | None = None

    def _start(self) -> subprocess.Popen[bytes]:
        environment = dict(os.environ, PYTHONPATH=str(Path(__file__).parents[1]))
        if sys.platform == "linux":
            environment.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
        process = subprocess.Popen(
            _WORKER_COMMAND,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            env=environment,
            start_new_session=True,  # an interrupt meant for the trainer must not reach it
        )
        self._process = process
        self._send(process, self._hello)
        return process

    @staticmethod
    def _send(process: subprocess.Popen[bytes], message: object) -> None:
        assert process.stdin is not None
        process.stdin.write(json.dumps(message).encode() + b"\n")
        process.stdin.flush()

    def ask(self, spec: bytes, candidate: bytes) -> Outcome:
        """Verify one pair. A lost worker is INTERNAL_ERROR, never a score."""
        timer: Timer | None = None
        try:
            process = self._process or self._start()
            timer = Timer(_REPLY_SECONDS, process.kill)
            timer.start()
            self._send(process, [b64encode(spec).decode(), b64encode(candidate).decode()])
            assert process.stdout is not None
            return Outcome(*json.loads(process.stdout.readline()))
        except (OSError, ValueError):
            self.close()
            return Outcome("INTERNAL_ERROR", "spec", "worker_lost", None)
        finally:
            if timer is not None:
                timer.cancel()

    def close(self) -> None:
        process, self._process = self._process, None
        if process is None:
            return
        process.kill()
        # communicate() also closes both pipes.
        process.communicate()


class HitReward:
    """A TRL reward function: one score per completion, None where nothing was decided."""

    def __init__(self, profile: Profile, library: bytes, workers: int = 4) -> None:
        """Start the workers; raise unless each decides a known right and a known wrong pair."""
        _require_masking_trl()
        self.__name__ = "hit_reward"
        self._pool = ThreadPoolExecutor(workers)
        self._workers = [_Worker(profile, library) for _ in range(workers)]
        self._idle: SimpleQueue[_Worker] = SimpleQueue()
        for worker in self._workers:
            self._idle.put(worker)
        try:
            for answers in self._pool.map(self._check, self._workers):
                if [answer.score for answer in answers] != list(_CHECKS.values()):
                    raise RuntimeError(f"the verifier is not working: {answers}")
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _check(worker: _Worker) -> list[Outcome]:
        return [worker.ask(_CHECK_SPEC, candidate) for candidate in _CHECKS]

    def _ask(self, request: tuple[bytes, bytes]) -> Outcome:
        worker = self._idle.get()
        try:
            return worker.ask(*request)
        finally:
            self._idle.put(worker)

    def __call__(
        self,
        completions: Sequence[Completion],
        hit_spec: Sequence[str],
        log_metric: Callable[[str, float], None] | None = None,
        **_: object,
    ) -> list[float | None]:
        """Verify every completion afresh against its own question; keep the input order."""
        requests = [
            (spec.encode(), extract_candidate(completion))
            for spec, completion in zip(hit_spec, completions, strict=True)
        ]
        # Copies inside one call share one verification; nothing is kept between calls.
        distinct = list(dict.fromkeys((s, c) for s, c in requests if c is not None))
        outcomes: dict[tuple[bytes, bytes | None], Outcome] = dict(
            zip(distinct, self._pool.map(self._ask, distinct), strict=True)
        )
        for outcome in outcomes.values():
            if outcome.phase == "spec" and outcome.status not in ("TIMEOUT", "INTERNAL_ERROR"):
                raise ValueError(f"broken question: {outcome}")
        if outcomes and all(o.status == "INTERNAL_ERROR" for o in outcomes.values()):
            raise RuntimeError(f"no request could be verified: {next(iter(outcomes.values()))}")
        results = [outcomes.get(request, _NO_ANSWER) for request in requests]
        if log_metric is not None:
            for name, value in summarize(requests, results).items():
                log_metric(name, value)
        return [None if result.score is None else float(result.score) for result in results]

    def close(self) -> None:
        """Stop every worker. They also stop by themselves when this process ends."""
        self._pool.shutdown(cancel_futures=True)
        for worker in self._workers:
            worker.close()


def summarize(
    requests: Sequence[tuple[bytes, bytes | None]], results: Sequence[Outcome]
) -> dict[str, float]:
    """Return rates per tag, counting each distinct answer to a question once.

    All answers without a block to one question count as one. `right_of_decided` says nothing
    about accuracy without `decided` beside it. `contrast` is the share of questions with both
    a 1 and a 0: only those can teach anything in a group-normalized trainer.
    """
    by_tag: dict[str, dict[tuple[bytes, bytes | None], Outcome]] = defaultdict(dict)
    for request, result in zip(requests, results, strict=True):
        by_tag[_tag(request[0])][request] = result
    rates: dict[str, float] = {}
    for tag, answers in by_tag.items():
        counts = Counter(outcome.status for outcome in answers.values())
        decided = counts["VERIFIED"] + counts["REFUTED"]
        scores: dict[bytes, set[int | None]] = defaultdict(set)
        for (spec, _), outcome in answers.items():
            scores[spec].add(outcome.score)
        rates[f"hit/{tag}/decided"] = decided / len(answers)
        if decided:
            rates[f"hit/{tag}/right_of_decided"] = counts["VERIFIED"] / decided
        rates[f"hit/{tag}/contrast"] = sum({0, 1} <= s for s in scores.values()) / len(scores)
        for status, count in counts.items():
            rates[f"hit/{tag}/{status.lower()}"] = count / len(answers)
    return rates


def _tag(spec: bytes) -> str:
    """Name the question's tag for reporting; a broken question is reported as such."""
    try:
        tag = cast(Mapping[str, object], json.loads(spec))["tag"]
    except (ValueError, KeyError, TypeError):
        return "broken"
    return tag if tag in ("raw", "prop", "set") else "broken"  # type: ignore[return-value]


def _require_masking_trl() -> None:
    """Refuse TRL before 1.6: it turns None from the only reward function into reward 0."""
    try:
        installed = version("trl")
    except PackageNotFoundError:
        return
    if tuple(int(part) for part in installed.split(".")[:2]) < (1, 6):
        raise RuntimeError(f"TRL {installed} scores undecided answers as 0; use 1.6 or later")


def score(spec: bytes, candidate: bytes, library: bytes, profile: Profile) -> Outcome:
    """Verify one pair in this process and apply the training policy to its result."""
    result = verify(spec, candidate, library, profile)
    terminal = result.events[-1]
    value = project_reward(result).value
    if result.status in ("INVALID_SYNTAX", "INVALID_TYPE") and terminal.phase in ("parse", "bind"):
        value = 0  # training policy: text that defines nothing is not a right answer
    return Outcome(result.status, terminal.phase, terminal.detail, value)


def _serve() -> None:
    """Answer requests from standard input until it closes."""
    hello = json.loads(sys.stdin.buffer.readline())
    fields = hello["profile"]
    limits = Limits(**fields.pop("limits"))
    profile = Profile(**fields, limits=limits)
    library = b64decode(hello["library"])
    for line in sys.stdin.buffer:
        spec, candidate = map(b64decode, json.loads(line))
        outcome = score(spec, candidate, library, profile)
        print(
            json.dumps([outcome.status, outcome.phase, outcome.detail, outcome.score]), flush=True
        )


if __name__ == "__main__":
    _serve()
