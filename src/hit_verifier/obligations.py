# BEGIN FUNCTION INDEX
# hit_verifier.obligations._has_constructorless_empty(library: bytes) -> bool | Require the reserved Empty declaration without any constructors in its layout block.
# hit_verifier.obligations.build_goal(problem: Problem, library: bytes, profile: Profile) -> Goal | Bind the verified library and both carriers to the exact marked equivalence type.
# hit_verifier.obligations.validate_goal_binding(original: Problem, goal: Goal, library: bytes, profile: Profile) -> None | Independently recover raw target declarations from the retained original problem.
# hit_verifier.obligations._audit_target(reference: Diagram, source: bytes) -> None | Consume every generated target line and compare it to independently indexed slots.
# hit_verifier.obligations._audit_target.<locals>.require(expected: str) -> None | Undocumented
# hit_verifier.obligations.assemble_job(goal: Goal, proposal: Proposal | None) -> Job | Freeze the anchor or append one typed claim without altering the common prefix.
# END FUNCTION INDEX
"""Obligations contracts. See docs/design/obligations.md."""

import re
import unicodedata
from hashlib import sha256

from .compiler import audit_carrier, compile_carrier
from .types import Diagram, Failure, Goal, Job, Problem, Profile, Proposal

_SOURCE_LIMIT = 8 * 1024 * 1024


def _has_constructorless_empty(library: bytes) -> bool:
    """Require the reserved Empty declaration without any constructors in its layout block."""
    lines = library.splitlines()
    declaration = b"data Empty : Type 0 where"
    if lines.count(declaration) != 1:
        return False
    for line in lines[lines.index(declaration) + 1 :]:
        if not line.strip() or line.lstrip().startswith(b"--"):
            continue
        return not line[:1].isspace() and not line.startswith(b"{-")
    return True


def build_goal(problem: Problem, library: bytes, profile: Profile) -> Goal:
    """Bind the verified library and both carriers to the exact marked equivalence type."""
    if len(library) > _SOURCE_LIMIT:
        raise Failure("UNKNOWN", "compile", "source_limit")
    if sha256(library).hexdigest() != profile.library_sha256 or not library.endswith(b"\n"):
        raise Failure("INTERNAL_ERROR", "compile", "library_digest_mismatch")
    if not _has_constructorless_empty(library):
        raise Failure("INTERNAL_ERROR", "compile", "unqualified_library")
    reference = problem.spec.reference
    candidate = problem.candidate
    reference_source = compile_carrier(reference, "R")
    candidate_source = compile_carrier(candidate, "C")
    audit_carrier(reference, "R", reference_source)
    audit_carrier(candidate, "C", candidate_source)

    if reference.marks:
        fields = {
            (mark.dimension, mark.index): f"m{slot}" for slot, mark in enumerate(reference.marks)
        }
        if len(fields) != len(reference.marks):
            raise Failure("INTERNAL_ERROR", "compile", "invalid_marking")
        lines = ["record Marking (X : Type 0) : Type 0 where"]
        mapped: list[str] = []
        for slot, mark in enumerate(reference.marks):
            field = f"m{slot}"
            if mark.dimension == 0:
                field_type = "X"
                value = f"f a.{field}"
            elif mark.dimension == 1:
                start, end = reference.edges[mark.index]
                field_type = f"Path X {fields[0, start]} {fields[0, end]}"
                value = f"⟨i⟩ f (a.{field} @ i)"
            else:
                sides = reference.squares[mark.index]
                terms = [
                    fields[0, side.index]
                    if side.kind == "vertex"
                    else f"{fields[1, side.index]} @ {coordinate}"
                    for side, coordinate in zip(sides, ("j", "j", "i", "i"), strict=True)
                ]
                field_type = (
                    f"Ext (i j. X) [i = 0 ↦ {terms[0]} | i = 1 ↦ {terms[1]} | "
                    f"j = 0 ↦ {terms[2]} | j = 1 ↦ {terms[3]}]"
                )
                value = f"⟨i j⟩ f (a.{field} @ i j)"
            lines.append(f"  {field} : {field_type}")
            mapped.append(f"{field} = {value}")
        marking_type = "Marking"
        lines.extend(
            (
                "markPost : (A B : Type 0) → (A → B) → Marking A → Marking B",
                "markPost = λ A B f a. record {" + "; ".join(mapped) + "}",
            )
        )
        for role in ("R", "C"):
            literal = "; ".join(f"m{slot} = {role}M{slot}" for slot in range(len(reference.marks)))
            lines.extend(
                (f"{role}Marks : Marking {role}Obj", f"{role}Marks = record {{{literal}}}")
            )
    else:
        marking_type = "Unit"
        lines = [
            "markPost : (A B : Type 0) → (A → B) → Unit → Unit",
            "markPost = λ A B f a. unit",
            "RMarks : Unit",
            "RMarks = unit",
            "CMarks : Unit",
            "CMarks = unit",
        ]
    left_type, right_type = (
        ("Marking A", "Marking B") if marking_type == "Marking" else ("Unit", "Unit")
    )
    lines.extend(
        (
            f"record Witness (A : Type 0) (B : Type 0) (a : {left_type}) (b : {right_type}) : Type 0 where",
            "  f : A → B",
            "  q : IsEquiv A B f",
            f"  h : Path ({right_type}) (markPost A B f a) b"
            if reference.marks
            else "  h : Path Unit (markPost A B f a) b",
            "Goal : Type 0",
            "Goal = Witness RObj CObj RMarks CMarks",
            "Anchor : Goal → Goal",
            "Anchor = λ x. x",
        )
    )
    suffix = reference_source + candidate_source + ("\n".join(lines) + "\n").encode()
    if len(library) + len(suffix) > _SOURCE_LIMIT:
        raise Failure("UNKNOWN", "compile", "source_limit")
    source = library + suffix
    return Goal(problem, source, sha256(source).hexdigest())


def validate_goal_binding(original: Problem, goal: Goal, library: bytes, profile: Profile) -> None:
    """Independently recover raw target declarations from the retained original problem."""
    try:
        if (
            original != goal.problem
            or len(goal.anchor_source) > _SOURCE_LIMIT
            or sha256(library).hexdigest() != profile.library_sha256
            or sha256(goal.anchor_source).hexdigest() != goal.digest
            or not goal.anchor_source.startswith(library)
        ):
            raise ValueError("source identity")
        if not library.endswith(b"\n") or not _has_constructorless_empty(library):
            raise ValueError("library format")
        reference, candidate = original.spec.reference, original.candidate
        payload = goal.anchor_source[len(library) :]
        candidate_offset = payload.index(b"data CRaw : Type 0 where\n")
        target_offset = payload.index(
            b"record Marking " if reference.marks else b"markPost : ", candidate_offset
        )
        audit_carrier(reference, "R", payload[:candidate_offset])
        audit_carrier(candidate, "C", payload[candidate_offset:target_offset])
        if tuple((m.name, m.dimension) for m in reference.marks) != tuple(
            (m.name, m.dimension) for m in candidate.marks
        ):
            raise ValueError("slot identity")
        _audit_target(reference, payload[target_offset:])
    except (Failure, ValueError, IndexError, KeyError, StopIteration) as error:
        raise Failure("INTERNAL_ERROR", "compile", "goal_binding_mismatch") from error


def _audit_target(reference: Diagram, source: bytes) -> None:
    """Consume every generated target line and compare it to independently indexed slots."""
    text = source.decode("utf-8")
    if not text.endswith("\n") or "\r" in text:
        raise ValueError("target encoding")
    lines = iter(text[:-1].split("\n"))

    def require(expected: str) -> None:
        if next(lines) != expected:
            raise ValueError("target declaration")

    if reference.marks:
        require("record Marking (X : Type 0) : Type 0 where")
        prior: dict[tuple[int, int], str] = {}
        for slot, mark in enumerate(reference.marks):
            name = f"m{slot}"
            if (mark.dimension, mark.index) in prior:
                raise ValueError("duplicate reference generator")
            match mark.dimension:
                case 0:
                    require(f"  {name} : X")
                case 1:
                    endpoints = reference.edges[mark.index]
                    require(f"  {name} : Path X {prior[0, endpoints[0]]} {prior[0, endpoints[1]]}")
                case 2:
                    boundary: list[str] = []
                    for position, side in enumerate(reference.squares[mark.index]):
                        label = prior[(0 if side.kind == "vertex" else 1), side.index]
                        if side.kind == "edge":
                            label += " @ j" if position < 2 else " @ i"
                        restriction = ("i = 0", "i = 1", "j = 0", "j = 1")[position]
                        boundary.append(f"{restriction} ↦ {label}")
                    require(f"  {name} : Ext (i j. X) [" + " | ".join(boundary) + "]")
                case _:
                    raise ValueError("mark dimension")
            prior[mark.dimension, mark.index] = name
        require("markPost : (A B : Type 0) → (A → B) → Marking A → Marking B")
        post = next(lines)
        start = "markPost = λ A B f a. record {"
        if not post.startswith(start) or not post.endswith("}"):
            raise ValueError("postcomposition")
        fields = post[len(start) : -1].split("; ")
        for slot, (mark, field) in enumerate(zip(reference.marks, fields, strict=True)):
            expected = (f"f a.m{slot}", f"⟨i⟩ f (a.m{slot} @ i)", f"⟨i j⟩ f (a.m{slot} @ i j)")[
                mark.dimension
            ]
            if field != f"m{slot} = {expected}":
                raise ValueError("postcomposition field")
        for role in ("R", "C"):
            require(f"{role}Marks : Marking {role}Obj")
            record = next(lines)
            prefix = f"{role}Marks = record {{"
            if not record.startswith(prefix) or not record.endswith("}"):
                raise ValueError("observation record")
            assignments = record[len(prefix) : -1].split("; ")
            for slot, (_, assignment) in enumerate(zip(reference.marks, assignments, strict=True)):
                if assignment != f"m{slot} = {role}M{slot}":
                    raise ValueError("observation field")
        require(
            "record Witness (A : Type 0) (B : Type 0) (a : Marking A) (b : Marking B) : Type 0 where"
        )
        marked_path = "  h : Path (Marking B) (markPost A B f a) b"
    else:
        require("markPost : (A B : Type 0) → (A → B) → Unit → Unit")
        require("markPost = λ A B f a. unit")
        for role in ("R", "C"):
            require(f"{role}Marks : Unit")
            require(f"{role}Marks = unit")
        require("record Witness (A : Type 0) (B : Type 0) (a : Unit) (b : Unit) : Type 0 where")
        marked_path = "  h : Path Unit (markPost A B f a) b"
    require("  f : A → B")
    require("  q : IsEquiv A B f")
    require(marked_path)
    require("Goal : Type 0")
    require("Goal = Witness RObj CObj RMarks CMarks")
    require("Anchor : Goal → Goal")
    require("Anchor = λ x. x")
    if next(lines, None) is not None:
        raise ValueError("trailing declaration")


def assemble_job(goal: Goal, proposal: Proposal | None) -> Job:
    """Freeze the anchor or append one typed claim without altering the common prefix."""
    if (
        len(goal.anchor_source) > _SOURCE_LIMIT
        or sha256(goal.anchor_source).hexdigest() != goal.digest
    ):
        raise Failure(
            "INTERNAL_ERROR", "anchor" if proposal is None else "claim", "goal_digest_mismatch"
        )
    if proposal is None:
        return Job("Anchor", goal.anchor_source, goal.digest)
    allowed = {
        "finite": ("positive", "negative"),
        "rename": ("positive",),
        "singleton": ("positive",),
        "circle-set": ("negative",),
        "torus-pair": ("negative",),
        "circle-sphere": ("negative",),
    }
    if proposal.recipe not in allowed or proposal.polarity not in allowed[proposal.recipe]:
        raise Failure("INTERNAL_ERROR", "claim", "invalid_recipe_polarity")
    signature = (
        "Claim : Goal\nClaim = "
        if proposal.polarity == "positive"
        else "Claim : Goal → Empty\nClaim = "
    )
    prefix = signature.encode("utf-8")
    if len(goal.anchor_source) + len(prefix) + len(proposal.body) + 1 > _SOURCE_LIMIT:
        raise Failure("UNKNOWN", "claim", "source_limit")
    try:
        body = proposal.body.decode("utf-8")
        if (
            not body
            or body != body.strip()
            or any(
                unicodedata.category(char).startswith("C") or (char.isspace() and char != " ")
                for char in body
            )
            or any(token in body for token in ("--", "{-", "-}", "?", "\\", '"'))
            or re.search(r"(?<![\w-])(Claim|axiom|sealed|symbol|data|where)(?![\w-])", body)
        ):
            raise ValueError("disallowed expression token")
        bracket_pairs = {"(": ")", "[": "]", "{": "}", "⟨": "⟩"}
        stack: list[str] = []
        for char in body:
            if char in bracket_pairs:
                stack.append(char)
            elif char in bracket_pairs.values():
                if not stack or bracket_pairs[stack.pop()] != char:
                    raise ValueError("unbalanced expression")
            elif char == ";" and "{" not in stack:
                raise ValueError("semicolon outside record")
        if stack:
            raise ValueError("unbalanced expression")
        if re.fullmatch(r"[A-Za-z][\w-]*", body) and not re.search(
            rf"(?m)^ {{0,2}}{re.escape(body)}\s*[:{{]", goal.anchor_source.decode("utf-8")
        ):
            raise ValueError("unbound bare identifier")
    except (UnicodeDecodeError, ValueError) as error:
        raise Failure("INTERNAL_ERROR", "claim", "invalid_proof_expression") from error
    source = goal.anchor_source + prefix + proposal.body + b"\n"
    return Job("Claim", source, sha256(source).hexdigest())
