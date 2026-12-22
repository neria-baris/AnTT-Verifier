AnTT Verifier
=============

A formal verifier for Higher Inductive Type (HIT) definitions, built on the
AnTT proof checker. It is part of our post-training work: the verifier is meant
to serve as a sound, checkable reward source for SFT, DPO and RLVR, so that a
model that proposes a type definition is rewarded only when the definition is
proved to meet its specification.

**Status: verdicts are enabled on a provisioned Linux host with an operator
approval file; everywhere else every request ends in** ``INTERNAL_ERROR``. On
``raw`` questions most wrong answers are still ``UNKNOWN`` rather than
``REFUTED``, so do not read the mean reward there as accuracy. Nine
reference cases were also stated and proved independently in Cubical Agda
(``tests/differential``), and a separate reader found no disagreement.

Training: ``hit_verifier.training.HitReward`` is a reward function for the TRL
``GRPOTrainer`` (1.6 or later). It verifies every answer afresh and returns
``None`` where nothing was decided. It must be the only reward function of its
trainer. No model has been trained with it yet.

What it checks
--------------

The input is a formal specification and a candidate definition of a finite,
marked cubical presentation (points, paths, squares and truncation markers).
The verifier asks whether the candidate *is the object the specification
describes*, not merely whether it parses or type-checks: a well-formed
definition can still describe the wrong space.

Each answer is one of:

* ``VERIFIED`` - a proof of the required equivalence was checked by AnTT;
* ``REFUTED`` - a proof that the candidate does not meet the specification was
  checked;
* ``UNKNOWN`` - neither was found within limits. Failure to prove is never
  reported as a refutation;
* ``INVALID_SYNTAX``, ``INVALID_TYPE``, ``UNSUPPORTED`` - the input was
  rejected before any proof search;
* ``TIMEOUT``, ``INTERNAL_ERROR`` - operational failures, never turned into
  mathematical results.

General equality of HITs is not assumed to be decidable; the verifier is
sound and deliberately partial.

Layout
------

* ``src/hit_verifier/`` - parser (Lark), normalization, specification binding,
  compiler to AnTT core, proof obligations and planning, semantic audit of
  checker output, orchestration, reward projection, Linux confinement runner.
* ``contracts/candidate.ebnf`` - grammar of the candidate language.
* ``formal/`` - formal AnTT library sources.
* ``tests/`` - unit tests, 21 sealed reference cases (R01-R21) with checksums,
  independent controls, and checker transcripts.
* ``scripts/`` - quality runner and function-index generator.

Requirements
------------

* Python 3.12 and `uv <https://docs.astral.sh/uv/>`_ (0.13.4 used).
* For running the checker: Linux (WSL2 is supported) with systemd, cgroup v2
  memory and pids delegation, bubblewrap, and an ``antt-core`` binary built from
  the pinned AnTT revision ``3237c1496bb7566637d2bacf51c67d8c984d4e56``.
  No GPU is needed.

Quick start
-----------

::

    uv sync --locked
    uv run --locked ruff check src scripts
    uv run --locked pyright
    uv run --locked pytest tests/unit tests/reference

Note: the design documents, plans and generated indexes are Markdown files and
are not published in this repository, so a few tests and the index freshness
check that read them will not pass from a fresh clone.

License
-------

MIT, see ``LICENSE``. Third-party files under
``tests/reference/probes/upstream-reflection/`` keep their own licenses.
