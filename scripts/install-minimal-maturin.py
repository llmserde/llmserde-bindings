#!/usr/bin/env python3
"""Install the exact minimal Maturin profile used by local release rehearsals."""

import argparse
import os
from pathlib import Path
import subprocess


MATURIN_VERSION = "1.15.0"


def install_command(root: Path) -> list[str]:
    return [
        "cargo",
        "install",
        "maturin",
        "--version",
        MATURIN_VERSION,
        "--locked",
        "--no-default-features",
        "--root",
        str(root),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        required=True,
        type=Path,
        help="new destination directory for the isolated Maturin installation",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=False)

    subprocess.run(install_command(root), check=True)
    executable = root / "bin" / ("maturin.exe" if os.name == "nt" else "maturin")
    observed = subprocess.check_output([str(executable), "--version"], text=True).strip()
    if observed != f"maturin {MATURIN_VERSION}":
        raise SystemExit(f"unexpected Maturin identity: {observed}")
    print(executable)


if __name__ == "__main__":
    main()
