# BEGIN FUNCTION INDEX
# scripts.build_release_library.build_release_library(formal: Path=FORMAL_DIRECTORY) -> bytes | Concatenate the unit bytes, one newline between units, LF only, trailing LF.
# scripts.build_release_library.main(arguments: list[str]) -> int | Print the digest; with a path argument also write the library there.
# END FUNCTION INDEX
"""The release proof library: the proved formal units in order plus the compiler's carrier names."""

import sys
from hashlib import sha256
from pathlib import Path

FORMAL_DIRECTORY = Path(__file__).resolve().parents[1] / "formal"
UNITS = ("foundation", "reflections", "markings", "finite", "separation")
# compile_carrier spells the reflections Trunc and Tr; the proved units name them otherwise.
CARRIER_NAMES = """-- Carrier names emitted by the compiler
Trunc : Type 0 → Type 0
Trunc = λ A. PropTrunc A
Tr : Type 0 → Type 0
Tr = λ A. SetTrunc A
"""


def build_release_library(formal: Path = FORMAL_DIRECTORY) -> bytes:
    """Concatenate the unit bytes, one newline between units, LF only, trailing LF."""
    parts = [(formal / f"{unit}.core.antt").read_bytes() for unit in UNITS]
    if any(b"\r" in part for part in parts):
        raise ValueError("formal units must use LF line endings")
    return b"".join(
        part if part.endswith(b"\n") else part + b"\n" for part in parts
    ) + CARRIER_NAMES.encode("utf-8")


def main(arguments: list[str]) -> int:
    """Print the digest; with a path argument also write the library there."""
    library = build_release_library()
    if arguments:
        Path(arguments[0]).write_bytes(library)
    print(f"sha256={sha256(library).hexdigest()} bytes={len(library)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
