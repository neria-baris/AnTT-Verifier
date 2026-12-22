# BEGIN FUNCTION INDEX
# hit_verifier.semantics.audit_anchor(original: Problem, goal: Goal, profile: Profile, anchor: Execution) -> Manifest | Validate goal provenance and the identity theorem before any certificate attempt.
# hit_verifier.semantics._source_blocks(source: str) -> dict[str, str] | Inventory source declarations under the generated development grammar.
# hit_verifier.semantics._expected_closure(declarations: dict[str, str], negative: bool) -> dict[str, str] | Follow references in the already validated development source.
# hit_verifier.semantics._printed_blocks(closure: str) -> dict[str, str] | Read exact distinct declaration blocks from the printer dependency region.
# hit_verifier.semantics._printer_form(block: str) -> str | Apply only binder expansions observed in the pinned printer.
# hit_verifier.semantics.certify(original: Problem, goal: Goal, profile: Profile, proposal: Proposal, anchor: Execution, claim: Execution) -> Evidence | Check both transcripts and bind the precise statement, polarity and closure.
# END FUNCTION INDEX
"""Semantics contracts. See docs/design/semantics.md."""

import re
from hashlib import sha256

from .backend import read_manifest
from .obligations import assemble_job, validate_goal_binding
from .types import Evidence, Execution, Failure, Goal, Manifest, Problem, Profile, Proposal


def audit_anchor(original: Problem, goal: Goal, profile: Profile, anchor: Execution) -> Manifest:
    """Validate goal provenance and the identity theorem before any certificate attempt."""
    expected = assemble_job(goal, None)
    if anchor.profile != profile or anchor.job != expected:
        raise Failure("INTERNAL_ERROR", "anchor", "anchor_provenance")
    manifest = read_manifest(anchor)
    if manifest.conclusion != "Goal → Goal":
        raise Failure("INTERNAL_ERROR", "anchor", "anchor_conclusion")
    try:
        source = goal.anchor_source.decode("utf-8")
        split = source.index("data RRaw : Type 0 where\n")
        library = source[:split].encode("utf-8")
        if profile.library_sha256 != sha256(library).hexdigest():
            raise ValueError("unqualified foundation")
        validate_goal_binding(original, goal, library, profile)
        declarations = _source_blocks(source)
        if manifest.items != len(declarations):
            raise ValueError("item inventory")
        displayed = _printed_blocks(manifest.closure.decode("utf-8"))
        expected_blocks = _expected_closure(declarations, False)
        if displayed != expected_blocks:
            raise ValueError("printed closure mismatch")
    except Failure as error:
        raise Failure("INTERNAL_ERROR", "anchor", "goal_binding_mismatch") from error
    except (ValueError, KeyError, UnicodeError) as error:
        raise Failure("INTERNAL_ERROR", "anchor", "structural_reader_rejected") from error
    return manifest


_NAME = r"(?:S¹|[A-Za-z][A-Za-z0-9_-]*)"


def _source_blocks(source: str) -> dict[str, str]:
    """Inventory source declarations under the generated development grammar."""
    if not source.endswith("\n") or "\r" in source:
        raise ValueError("source line endings")
    blocks: dict[str, list[str]] = {}
    kinds: dict[str, str] = {}
    definitions: set[str] = set()
    current = ""
    for line in source.splitlines():
        if not line or line.startswith("-- "):
            continue
        declaration = re.match(rf"^(?:(data|record) ({_NAME})(?=\s).* : |({_NAME}) : )", line)
        if declaration:
            kind = declaration.group(1) or "definition"
            current = declaration.group(2) or declaration.group(3)
            if current in blocks:
                raise ValueError("duplicate source declaration")
            blocks[current] = [line]
            kinds[current] = kind
        elif current and line.startswith(current + " = "):
            if kinds[current] != "definition" or current in definitions:
                raise ValueError("invalid source definition")
            definitions.add(current)
            blocks[current].append(line)
        elif line.startswith("  "):
            if not current:
                raise ValueError("orphan source line")
            blocks[current].append(line)
        else:
            raise ValueError("unknown source line")
    if definitions != {key for key, kind in kinds.items() if kind == "definition"}:
        raise ValueError("missing source definition")
    return {key: "\n".join(lines) for key, lines in blocks.items()}


def _expected_closure(declarations: dict[str, str], negative: bool) -> dict[str, str]:
    """Follow references in the already validated development source."""
    owners: dict[str, str] = {}
    for key, block in declarations.items():
        if block.startswith("data "):
            for line in block.splitlines()[1:]:
                match = re.match(rf"  ({_NAME})\s*:", line)
                if match is None or match.group(1) in owners:
                    raise ValueError("unknown constructor")
                owners[match.group(1)] = key
    pending = ["Goal"] + (["Empty"] if negative else [])
    reachable: set[str] = set()
    while pending:
        key = pending.pop()
        if key in reachable:
            continue
        reachable.add(key)
        tokens = set(re.findall(_NAME, declarations[key]))
        pending.extend((tokens & declarations.keys()) - reachable)
        pending.extend({owners[token] for token in tokens & owners.keys()} - reachable)
    return {key: _printer_form(declarations[key]) for key in reachable}


def _printed_blocks(closure: str) -> dict[str, str]:
    """Read exact distinct declaration blocks from the printer dependency region."""
    if not closure.endswith("\n\n"):
        raise ValueError("closure termination")
    result: dict[str, str] = {}
    for block in closure[:-2].split("\n\n"):
        match = re.match(rf"(?:data |record )?({_NAME})(?=\s).* : ", block)
        if match is None or match.group(1) in result:
            raise ValueError("unknown or duplicate printed declaration")
        result[match.group(1)] = block
    return result


def _printer_form(block: str) -> str:
    """Apply only binder expansions observed in the pinned printer."""
    if block.startswith("data Trunc (A : Type 0) : Type 0 where\n"):
        block = block.replace("  propInc    :", "  propInc :").replace(
            "(x y : Trunc A) →", "(x : Trunc A) → (y : Trunc A) →"
        )
    if block.startswith("data PropTrunc (A : Type 0) : Type 0 where\n"):
        block = block.replace("  propInc    :", "  propInc :").replace(
            "(x y : PropTrunc A) →", "(x : PropTrunc A) → (y : PropTrunc A) →"
        )
    return (
        block.replace("(i : 𝕀) (j : 𝕀) →", "(i : 𝕀) → (j : 𝕀) →")
        .replace("(A B : Type 0) →", "(A : Type 0) → (B : Type 0) →")
        .replace("  setInc   :", "  setInc :")
        .replace("  hub   :", "  hub :")
        .replace("  setHub   :", "  setHub :")
    )


def certify(
    original: Problem,
    goal: Goal,
    profile: Profile,
    proposal: Proposal,
    anchor: Execution,
    claim: Execution,
) -> Evidence:
    """Check both transcripts and bind the precise statement, polarity and closure."""
    anchor_manifest = audit_anchor(original, goal, profile, anchor)
    if (proposal.recipe in ("rename", "singleton") and proposal.polarity != "positive") or (
        proposal.recipe in ("circle-set", "torus-pair", "circle-sphere")
        and proposal.polarity != "negative"
    ):
        raise Failure("INTERNAL_ERROR", "audit", "recipe_polarity")
    expected = assemble_job(goal, proposal)
    if claim.job != expected or claim.profile != profile:
        raise Failure("INTERNAL_ERROR", "audit", "claim_provenance")
    manifest = read_manifest(claim)
    conclusion = "Goal" if proposal.polarity == "positive" else "Goal → Empty"
    if manifest.conclusion != conclusion or manifest.items != anchor_manifest.items + 1:
        raise Failure("INTERNAL_ERROR", "audit", "claim_statement")
    try:
        declarations = _source_blocks(goal.anchor_source.decode("utf-8"))
        expected_closure = _expected_closure(declarations, proposal.polarity == "negative")
        if _printed_blocks(manifest.closure.decode("utf-8")) != expected_closure:
            raise ValueError("claim closure mismatch")
    except (ValueError, KeyError, UnicodeError) as error:
        raise Failure("INTERNAL_ERROR", "audit", "claim_closure") from error
    return Evidence(goal.digest, proposal.recipe, proposal.polarity, anchor, claim)
