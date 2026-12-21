# BEGIN FUNCTION INDEX
# tests.unit.test_indexer.test_index_round_trip_preserves_preamble_and_string_markers(tmp_path: Path) -> None | A marker inside a Python string is source, and an isolated shebang is preserved.
# tests.unit.test_indexer.test_parser_derived_core_sidecar_binds_exact_source(tmp_path: Path, monkeypatch) -> None | Use the inventory captured from the pinned upstream parser on this exact source.
# END FUNCTION INDEX
"""Exercise the indexer's public CLI on disposable independent fixtures."""

import ast
import shutil
import subprocess
import sys
from pathlib import Path

from scripts.generate_function_indexes import parse_formal_inventory, render_formal_sidecar


def test_index_round_trip_preserves_preamble_and_string_markers(tmp_path: Path) -> None:
    """A marker inside a Python string is source, and an isolated shebang is preserved."""
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    script = scripts / "generate_function_indexes.py"
    shutil.copyfile(Path(__file__).resolve().parents[2] / "scripts" / script.name, script)
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    module = source_dir / "fixture.py"
    source = '#!/usr/bin/env python\n"""\n# BEGIN FUNCTION INDEX\n# END FUNCTION INDEX\n"""\ndef sample(a: int) -> int:\n    return a\n'
    module.write_text(source, encoding="utf-8")
    preamble = source_dir / "preamble.py"
    preamble.write_bytes(b"#!/usr/bin/env python")
    write = subprocess.run([sys.executable, str(script), "--write"], check=False)
    assert write.returncode == 0
    assert ast.dump(ast.parse(module.read_text(encoding="utf-8"))) == ast.dump(ast.parse(source))
    assert preamble.read_bytes().startswith(b"#!/usr/bin/env python\n# BEGIN FUNCTION INDEX\n")
    updated = module.read_bytes()
    check = subprocess.run([sys.executable, str(script), "--check"], check=False)
    assert check.returncode == 0
    assert module.read_bytes() == updated


def test_parser_derived_core_sidecar_binds_exact_source(tmp_path: Path, monkeypatch) -> None:
    """Use the inventory captured from the pinned upstream parser on this exact source."""
    monkeypatch.delenv("HIT_VERIFIER_ANTT_INDEX_READER", raising=False)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    script = scripts / "generate_function_indexes.py"
    shutil.copyfile(Path(__file__).resolve().parents[2] / "scripts" / script.name, script)
    formal = tmp_path / "formal"
    formal.mkdir()
    module = formal / "probe.core.antt"
    content = "-- comment\ndata Unit : Type 0 where\n  unit : Unit\n\nf : (A : Type 0) → A → A\nf = λ A x. let y : A = x in y\n".encode()
    module.write_bytes(content)
    captured = (
        b"2\t556e6974\t6461746120556e6974203a20547970652030\n"
        b"3\t556e69742e756e6974\t756e6974203a20556e6974\n"
        b"5\t66\t66203a202841203a205479706520302920e28692204120e286922041\n"
    )
    rows = parse_formal_inventory(captured)
    assert rows == (
        (2, "Unit", "data Unit : Type 0"),
        (3, "Unit.unit", "unit : Unit"),
        (5, "f", "f : (A : Type 0) → A → A"),
    )
    sidecar = module.with_suffix(".antt.index.md")
    assert subprocess.run([sys.executable, str(script), "--write"], check=False).returncode == 2
    sidecar.write_bytes(render_formal_sidecar(content, rows))
    assert subprocess.run([sys.executable, str(script), "--write"], check=False).returncode == 0
    catalog = (tmp_path / "FUNCTION_INDEX.md").read_text(encoding="utf-8")
    assert "L5 | public | f : (A : Type 0) → A → A" in catalog
    assert subprocess.run([sys.executable, str(script), "--check"], check=False).returncode == 0
    changed = content + b"-- edited\n"
    module.write_bytes(changed)
    assert subprocess.run([sys.executable, str(script), "--check"], check=False).returncode != 0
    assert module.read_bytes() == changed
