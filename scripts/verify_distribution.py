"""Validate that a built wheel contains only runtime package material."""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path


FORBIDDEN_PREFIXES = (
    "tests/",
    "examples/",
    "scripts/",
    "scratch/",
    "report/",
    "assets/",
    "models/",
    "vidchain-web/",
)
FORBIDDEN_SUFFIXES = (".pkl", ".mp4", ".wav", ".pt", ".env")


def verify_wheel(path: Path) -> list[str]:
    failures = []
    with zipfile.ZipFile(path) as archive:
        names = [name.replace("\\", "/") for name in archive.namelist()]
    for name in names:
        if name.startswith(FORBIDDEN_PREFIXES):
            failures.append(f"forbidden directory in wheel: {name}")
        if name.lower().endswith(FORBIDDEN_SUFFIXES):
            failures.append(f"forbidden artifact in wheel: {name}")
    if not any(name == "vidchain/py.typed" for name in names):
        failures.append("missing vidchain/py.typed")
    if not any(
        name.endswith((".dist-info/LICENSE", ".dist-info/licenses/LICENSE")) for name in names
    ):
        failures.append("missing packaged license")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("wheel", type=Path)
    args = parser.parse_args()
    failures = verify_wheel(args.wheel)
    if failures:
        for failure in failures:
            print(f"ERROR: {failure}")
        return 1
    print(f"Distribution verified: {args.wheel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
