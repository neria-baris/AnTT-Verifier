# BEGIN FUNCTION INDEX
# scripts.build_antt_index_reader.build_reader(checkout: Path, build_directory: Path) -> Path | Build only against the exact pinned source checkout; never change upstream files.
# scripts.build_antt_index_reader.main() -> None | Compile the reader using an explicit checkout and a separate build directory.
# END FUNCTION INDEX
"""Build the index adapter from the pinned upstream Core parser on Linux."""

import argparse
import json
import subprocess
from pathlib import Path

PINNED_REVISION = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
RUST_SOURCE = r"""
use antt_terms::StackBudget;
use antt_text::{ast::Clause, lexer::{blocks, lex, LineMap}, parser::Parser};
use std::io::{self, Read};

fn hex(value: &str) -> String {
    value.as_bytes().iter().map(|byte| format!("{byte:02x}")).collect()
}

fn emit(line: usize, name: &str, signature: &str) {
    println!("{}\t{}\t{}", line, hex(name), hex(signature));
}

fn inventory(src: &str, stack: StackBudget) -> Result<(), String> {
    let lines = LineMap::new(src);
    let pieces = blocks(src);
    let first = pieces.first().map_or(src.len(), |piece| piece.0);
    if !lex(src, 0, first).map_err(|err| err.to_string())?.is_empty() {
        return Err("text before first declaration".into());
    }
    let mut pending: Option<String> = None;
    for (start, text) in pieces {
        let clause = Parser::clause(src, &lines, start, start + text.len(), stack)
            .map_err(|err| err.to_string())?;
        match clause {
            Clause::Sig { name, ty, .. } => {
                if pending.is_some() { return Err("missing defining equation".into()); }
                emit(lines.line_col(start).0, &name, &src[start..ty.span().end]);
                pending = Some(name);
            }
            Clause::Def { name, .. } => {
                if pending.take().as_deref() != Some(name.as_str()) {
                    return Err("unmatched defining equation".into());
                }
            }
            Clause::Data(data) | Clause::Record(data) => {
                if pending.is_some() { return Err("missing defining equation".into()); }
                for (index, (name, span)) in data.names.iter().enumerate() {
                    emit(lines.line_col(span.start).0, name,
                         &src[start..data.sort_ty(index).span().end]);
                }
                let owner = &data.names[0].0;
                for (name, span, ty) in &data.cons {
                    emit(lines.line_col(span.start).0, &format!("{owner}.{name}"),
                         &src[span.start..ty.span().end]);
                }
            }
            _ => return Err("unsupported declaration kind".into()),
        }
    }
    if pending.is_some() { return Err("missing defining equation".into()); }
    Ok(())
}

fn main() {
    let mut source = String::new();
    io::stdin().read_to_string(&mut source).expect("UTF-8 source");
    let result = std::thread::Builder::new().stack_size(64 * 1024 * 1024)
        .spawn(move || inventory(&source, StackBudget::UNLIMITED))
        .expect("reader thread").join().expect("reader thread failed");
    if let Err(reason) = result { eprintln!("{reason}"); std::process::exit(2); }
}
"""


def build_reader(checkout: Path, build_directory: Path) -> Path:
    """Build only against the exact pinned source checkout; never change upstream files."""
    checkout = checkout.resolve(strict=True)
    revision = subprocess.check_output(
        ["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != PINNED_REVISION:
        raise ValueError("unexpected AnTT source revision")
    if subprocess.check_output(
        ["git", "-C", str(checkout), "status", "--porcelain", "--untracked-files=no"]
    ).strip():
        raise ValueError("modified pinned checkout")
    build_directory = build_directory.resolve()
    if build_directory.is_relative_to(checkout):
        raise ValueError("reader build must be outside the upstream checkout")
    source = build_directory / "src"
    source.mkdir(parents=True, exist_ok=True)
    crate = checkout / "antt" / "crates"
    manifest = (
        '[package]\nname = "hit-antt-index-reader"\nversion = "0.1.0"\nedition = "2024"\n'
        "[dependencies]\n"
        f"antt-text = {{ path = {json.dumps(str(crate / 'antt-text'))} }}\n"
        f"antt-terms = {{ path = {json.dumps(str(crate / 'antt-terms'))} }}\n"
    )
    (source / "main.rs").write_text(RUST_SOURCE, encoding="utf-8")
    (build_directory / "Cargo.toml").write_text(manifest, encoding="utf-8")
    subprocess.run(
        ["cargo", "+nightly-2026-08-15", "build", "--offline", "--release", "-j", "3"],
        cwd=build_directory,
        check=True,
    )
    return build_directory / "target" / "release" / "hit-antt-index-reader"


def main() -> None:
    """Compile the reader using an explicit checkout and a separate build directory."""
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("checkout", type=Path)
    cli.add_argument("build_directory", type=Path)
    args = cli.parse_args()
    print(build_reader(args.checkout, args.build_directory))


if __name__ == "__main__":
    main()
