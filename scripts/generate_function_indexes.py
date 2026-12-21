# BEGIN FUNCTION INDEX
# scripts.generate_function_indexes.collect_entries(path: Path, source: str) -> tuple[IndexEntry, ...] | Read owned Python definitions in source order with final coordinates.
# scripts.generate_function_indexes.collect_entries.<locals>.visit(node: ast.AST, scope: tuple[str, ...], local: bool) -> None | Undocumented
# scripts.generate_function_indexes.parse_formal_inventory(output: bytes) -> tuple[tuple[int, str, str], ...] | Decode the pinned parser adapter's line-number and hex-encoded span inventory.
# scripts.generate_function_indexes.render_formal_sidecar(source: bytes, rows: Sequence[tuple[int, str, str]]) -> bytes | Bind a parser inventory to exact source bytes in a deterministic sidecar.
# scripts.generate_function_indexes._formal_entries(path: Path, source: bytes, prior: bytes | None) -> tuple[tuple[IndexEntry, ...], bytes] | Use the configured Core parser or an exact source-bound sidecar for offline freshness.
# scripts.generate_function_indexes.plan_indexes(root: Path) -> tuple[Edit, ...] | Compute all owned header and catalog replacements without writing files.
# scripts.generate_function_indexes._indexed_source(relative: Path, original: bytes) -> bytes | Replace a validated generated block.
# scripts.generate_function_indexes._render_header(relative: Path, original: bytes, source: str, lines: list[str], start: int) -> bytes | Insert the index and require unchanged syntax.
# scripts.generate_function_indexes.main(argv: Sequence[str]) -> int | Check freshness or atomically replace changed owned files after full validation.
# scripts.generate_function_indexes._replace(path: Path, content: bytes) -> None | Atomically replace a single file with a sibling temporary file.
# END FUNCTION INDEX
"""Indexer contracts. See docs/design/indexer.md."""

import ast
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import tokenize
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import cast

_ANTT_REVISION = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
_FORMAL_HEADER = "# Core function index\n\nGenerated automatically.\n\n```json\n"


@dataclass(frozen=True, slots=True)
class IndexEntry:
    qualified_name: str
    signature: str
    line: int
    summary: str
    public: bool


@dataclass(frozen=True, slots=True)
class Edit:
    relative_path: Path
    content: bytes
    original: bytes | None = None


def collect_entries(path: Path, source: str) -> tuple[IndexEntry, ...]:
    """Read owned Python definitions in source order with final coordinates."""
    module = ".".join(path.with_suffix("").parts).removeprefix("src.")
    entries: list[IndexEntry] = []

    def visit(node: ast.AST, scope: tuple[str, ...], local: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = ".".join((module, *scope, child.name))
                annotation = f" -> {ast.unparse(child.returns)}" if child.returns else ""
                signature = f"{name}({ast.unparse(child.args)}){annotation}"
                doc = ast.get_docstring(child) or "Undocumented"
                summary = next(
                    (line.strip() for line in doc.splitlines() if line.strip()), "Undocumented"
                )
                public = not local and all(
                    not part.startswith("_") for part in (*scope, child.name)
                )
                entries.append(IndexEntry(name, signature, child.lineno, summary, public))
                visit(child, (*scope, child.name, "<locals>"), True)
            elif isinstance(child, ast.ClassDef):
                visit(child, (*scope, child.name), local)
            else:
                visit(child, scope, local)

    visit(ast.parse(source, filename=str(path)), (), False)
    return tuple(entries)


def parse_formal_inventory(output: bytes) -> tuple[tuple[int, str, str], ...]:
    """Decode the pinned parser adapter's line-number and hex-encoded span inventory."""
    rows: list[tuple[int, str, str]] = []
    for line in output.decode("ascii").splitlines():
        number, name_hex, signature_hex = line.split("\t")
        name = bytes.fromhex(name_hex).decode("utf-8")
        signature = bytes.fromhex(signature_hex).decode("utf-8")
        rows.append((int(number), name, " ".join(signature.split())))
    return tuple(rows)


def render_formal_sidecar(source: bytes, rows: Sequence[tuple[int, str, str]]) -> bytes:
    """Bind a parser inventory to exact source bytes in a deterministic sidecar."""
    names: set[str] = set()
    previous = 0
    line_count = source.count(b"\n") + 1
    for line, name, signature in rows:
        if (
            not 1 <= line <= line_count
            or line < previous
            or not name
            or name in names
            or not signature
            or any(char in name for char in "\r\n\t")
        ):
            raise ValueError("invalid Core inventory")
        names.add(name)
        previous = line
    data = {
        "parser_revision": _ANTT_REVISION,
        "sha256": sha256(source).hexdigest(),
        "entries": rows,
    }
    return (_FORMAL_HEADER + json.dumps(data, ensure_ascii=False, indent=2) + "\n```\n").encode(
        "utf-8"
    )


def _formal_entries(
    path: Path, source: bytes, prior: bytes | None
) -> tuple[tuple[IndexEntry, ...], bytes]:
    """Use the configured Core parser or an exact source-bound sidecar for offline freshness."""
    command_text = os.environ.get("HIT_VERIFIER_ANTT_INDEX_READER")
    if command_text:
        command: object = json.loads(command_text)
        if not isinstance(command, list):
            raise ValueError("invalid Core reader command")
        args = cast(list[object], command)
        if not args or any(not isinstance(arg, str) or not arg for arg in args):
            raise ValueError("invalid Core reader command")
        result = subprocess.run(
            cast(list[str], args), input=source, capture_output=True, check=False, timeout=60
        )
        if result.returncode or result.stderr:
            raise ValueError(f"Core reader rejected {path}")
        rows = parse_formal_inventory(result.stdout)
    else:
        if prior is None:
            raise ValueError(f"Formal indexing requires a pinned syntax reader: {path}")
        text = prior.decode("utf-8")
        if not text.startswith(_FORMAL_HEADER) or not text.endswith("\n```\n"):
            raise ValueError(f"Invalid Core sidecar: {path}")
        record: object = json.loads(text[len(_FORMAL_HEADER) : -5])
        if not isinstance(record, dict):
            raise ValueError("invalid Core sidecar")
        fields = cast(dict[str, object], record)
        if (
            fields.get("parser_revision") != _ANTT_REVISION
            or fields.get("sha256") != sha256(source).hexdigest()
        ):
            raise ValueError(f"Core source changed; configure the pinned reader: {path}")
        raw = fields.get("entries")
        if not isinstance(raw, list):
            raise ValueError("invalid Core sidecar entries")
        cached: list[tuple[int, str, str]] = []
        for row in cast(list[object], raw):
            if not isinstance(row, list):
                raise ValueError("invalid Core sidecar entry")
            entry = cast(list[object], row)
            if (
                len(entry) != 3
                or type(entry[0]) is not int
                or not isinstance(entry[1], str)
                or not isinstance(entry[2], str)
            ):
                raise ValueError("invalid Core sidecar entry")
            cached.append((entry[0], entry[1], entry[2]))
        rows = tuple(cached)
    sidecar = render_formal_sidecar(source, rows)
    if not command_text and sidecar != prior:
        raise ValueError(f"Noncanonical Core sidecar: {path}")
    module = ".".join(path.with_suffix("").parts)
    entries = tuple(
        IndexEntry(
            f"{module}.{name}", signature, line, "Core declaration", not name.startswith("_")
        )
        for line, name, signature in rows
    )
    return entries, sidecar


def plan_indexes(root: Path) -> tuple[Edit, ...]:
    """Compute all owned header and catalog replacements without writing files."""
    for folder in ("src", "scripts", "tests", "benchmarks", "formal"):
        if (root / folder).is_symlink():
            raise ValueError(f"Symlinked owned directory: {folder}")
    paths = sorted(
        path
        for folder in ("src", "scripts", "tests", "benchmarks")
        for path in (root / folder).rglob("*.py")
    )
    edits: list[Edit] = []
    catalog = ["# Function index", "", "Generated automatically."]
    for path in paths:
        relative = path.relative_to(root)
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Unsafe path: {relative}")
        original = path.read_bytes()
        proposed = _indexed_source(relative, original)
        if proposed != original:
            edits.append(Edit(relative, proposed, original))
        entries = collect_entries(relative, proposed.decode("utf-8-sig"))
        if entries:
            catalog.extend(["", f"## {relative.as_posix()}", "", "````text"])
            catalog.extend(
                f"L{entry.line} | {'public' if entry.public else 'internal'} | "
                f"{entry.signature} | {entry.summary}"
                for entry in entries
            )
            catalog.append("````")
    for path in sorted((root / "formal").rglob("*.antt")):
        relative = path.relative_to(root)
        if (
            not path.name.endswith(".core.antt")
            or path.is_symlink()
            or not path.resolve().is_relative_to(root.resolve())
        ):
            raise ValueError(f"Unsupported or unsafe formal source: {relative}")
        sidecar_path = path.with_suffix(path.suffix + ".index.md")
        if sidecar_path.is_symlink():
            raise ValueError(f"Unsafe Core sidecar: {relative}")
        prior = sidecar_path.read_bytes() if sidecar_path.exists() else None
        entries, content = _formal_entries(relative, path.read_bytes(), prior)
        if prior != content:
            edits.append(Edit(sidecar_path.relative_to(root), content, prior))
        catalog.extend(["", f"## {relative.as_posix()}", "", "````text"])
        catalog.extend(
            f"L{entry.line} | {'public' if entry.public else 'internal'} | {entry.signature} | {entry.summary}"
            for entry in entries
        )
        catalog.append("````")
    target = root / "FUNCTION_INDEX.md"
    if target.is_symlink():
        raise ValueError("Unsafe central index")
    prior = target.read_bytes() if target.exists() else None
    content = ("\n".join(catalog) + "\n").encode("utf-8")
    if content != prior:
        edits.append(Edit(Path("FUNCTION_INDEX.md"), content, prior))
    return tuple(edits)


def _indexed_source(relative: Path, original: bytes) -> bytes:
    """Replace a validated generated block."""
    source = original.decode("utf-8-sig")
    lines = source.splitlines(keepends=True)
    start = int(bool(lines and lines[0].startswith("#!")))
    for index, line in enumerate(lines[:2]):
        if re.match(r"^[ \t\f]*#.*?coding[:=][ \t]*[-\w.]+", line):
            start = max(start, index + 1)
    comments = [
        token
        for token in tokenize.generate_tokens(io.StringIO(source).readline)
        if token.type == tokenize.COMMENT and token.start[1] == 0
    ]
    begin = [token.start[0] - 1 for token in comments if token.string == "# BEGIN FUNCTION INDEX"]
    end = [token.start[0] - 1 for token in comments if token.string == "# END FUNCTION INDEX"]
    if begin or end:
        if begin != [start] or len(end) != 1 or end[0] <= start:
            raise ValueError(f"Malformed index markers: {relative}")
        if any(not line.startswith("#") for line in lines[start : end[0] + 1]):
            raise ValueError(f"Invalid index content: {relative}")
        del lines[start : end[0] + 1]
    return _render_header(relative, original, source, lines, start)


def _render_header(
    relative: Path, original: bytes, source: str, lines: list[str], start: int
) -> bytes:
    """Insert the index and require unchanged syntax."""
    body = "".join(lines)
    entries = collect_entries(relative, body)
    newline = "\r\n" if "\r\n" in source else "\n"
    comments = [f"# {item.signature} | {item.summary}" for item in entries] or ["# No functions."]
    header = newline.join(["# BEGIN FUNCTION INDEX", *comments, "# END FUNCTION INDEX"]) + newline
    preamble = "".join(lines[:start])
    if preamble and not preamble.endswith(("\n", "\r")):
        preamble += newline
    updated = preamble + header + "".join(lines[start:])
    if ast.dump(ast.parse(body)) != ast.dump(ast.parse(updated)):
        raise ValueError(f"Index changed source AST: {relative}")
    bom = b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b""
    return bom + updated.encode("utf-8")


def main(argv: Sequence[str]) -> int:
    """Check freshness or atomically replace changed owned files after full validation."""
    if list(argv) not in (["--check"], ["--write"]):
        return 2
    root = Path(__file__).resolve().parents[1]
    try:
        edits = plan_indexes(root)
        if list(argv) == ["--check"]:
            for edit in edits:
                print(f"Stale: {edit.relative_path}")
            return int(bool(edits))
        applied: list[Edit] = []
        try:
            for edit in edits:
                path = root / edit.relative_path
                current = path.read_bytes() if path.exists() else None
                if current != edit.original:
                    raise ValueError(f"Source changed during indexing: {edit.relative_path}")
                _replace(path, edit.content)
                applied.append(edit)
        except (OSError, ValueError):
            for edit in reversed(applied):
                path = root / edit.relative_path
                if edit.original is None:
                    path.unlink()
                else:
                    _replace(path, edit.original)
            raise
    except (
        OSError,
        ValueError,
        SyntaxError,
        tokenize.TokenError,
        subprocess.TimeoutExpired,
    ) as error:
        print(f"Index generation failed: {error}", file=sys.stderr)
        return 2
    return 0


def _replace(path: Path, content: bytes) -> None:
    """Atomically replace a single file with a sibling temporary file."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(content)
    try:
        if path.exists():
            temporary.chmod(path.stat().st_mode)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
