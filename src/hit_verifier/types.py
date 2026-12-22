# BEGIN FUNCTION INDEX
# No functions.
# END FUNCTION INDEX
"""Immutable value contracts. See contracts/protocol.md for validation and provenance."""

from dataclasses import dataclass
from typing import Literal

type Tag = Literal["raw", "prop", "set"]
type Status = Literal[
    "VERIFIED",
    "REFUTED",
    "INVALID_SYNTAX",
    "INVALID_TYPE",
    "UNSUPPORTED",
    "UNKNOWN",
    "TIMEOUT",
    "INTERNAL_ERROR",
]
type Polarity = Literal["positive", "negative"]
type Recipe = Literal["finite", "rename", "singleton", "circle-set", "torus-pair", "circle-sphere"]
type Phase = Literal["spec", "parse", "bind", "compile", "anchor", "plan", "claim", "audit"]
type Stop = Literal["exit", "wall", "steps", "memory", "output", "signal", "spawn"]


@dataclass(frozen=True, slots=True)
class Declaration:
    kind: Literal["point", "edge", "square", "export"]
    name: str
    arguments: tuple[str, ...]
    offset: int


@dataclass(frozen=True, slots=True)
class Syntax:
    tag: Tag
    declarations: tuple[Declaration, ...]


@dataclass(frozen=True, slots=True)
class Side:
    kind: Literal["vertex", "edge"]
    index: int


@dataclass(frozen=True, slots=True)
class Mark:
    name: str
    dimension: Literal[0, 1, 2]
    index: int


@dataclass(frozen=True, slots=True)
class Diagram:
    tag: Tag
    points: int
    edges: tuple[tuple[int, int], ...]
    squares: tuple[tuple[Side, Side, Side, Side], ...]
    marks: tuple[Mark, ...]


@dataclass(frozen=True, slots=True)
class Specification:
    reference: Diagram
    digest: str


@dataclass(frozen=True, slots=True)
class Problem:
    spec: Specification
    candidate: Diagram


@dataclass(frozen=True, slots=True)
class Limits:
    wall_ms: int
    process_bytes: int
    steps: int
    stream_bytes: int


@dataclass(frozen=True, slots=True)
class Profile:
    revision: str
    binary_sha256: str
    library_sha256: str
    verifier_revision: str
    lock_sha256: str
    limits: Limits


@dataclass(frozen=True, slots=True)
class Goal:
    problem: Problem
    anchor_source: bytes
    digest: str


@dataclass(frozen=True, slots=True)
class Proposal:
    recipe: Recipe
    polarity: Polarity
    body: bytes


@dataclass(frozen=True, slots=True)
class Job:
    selector: Literal["Anchor", "Claim"]
    source: bytes
    sha256: str


@dataclass(frozen=True, slots=True)
class Execution:
    job: Job
    profile: Profile
    stop: Stop
    code: int | None
    stdout: bytes
    stderr: bytes
    elapsed_ms: int


@dataclass(frozen=True, slots=True)
class Manifest:
    selector: Literal["Anchor", "Claim"]
    conclusion: str
    closure: bytes
    items: int
    dependencies: int
    kernel_names: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Evidence:
    goal_digest: str
    recipe: Recipe
    polarity: Polarity
    anchor: Execution
    claim: Execution


@dataclass(frozen=True, slots=True)
class Event:
    phase: Phase
    elapsed_ms: int
    detail: str


@dataclass(frozen=True, slots=True)
class Result:
    status: Status
    spec_sha256: str
    candidate_sha256: str
    profile: Profile
    events: tuple[Event, ...]
    runs: tuple[Execution, ...]
    evidence: Evidence | None


@dataclass(frozen=True, slots=True)
class Reward:
    value: int | None
    include: bool


class Failure(Exception):
    """Controlled failure. Arguments are status, phase and a stable reason token."""
