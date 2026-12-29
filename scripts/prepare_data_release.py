#!/usr/bin/env python3
"""Generate SHA-256 checksums for tutorial NetCDF datasets and update registry.txt.

Maintainer usage:
    python scripts/prepare_data_release.py --data-dir data --version v0.1.0-data
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

from skyborn_tutorials.data import DATA_VERSION, DATASETS, REGISTRY_PATH


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Compute SHA-256 checksums for local tutorial NetCDF files and write "
            "skyborn_tutorials/registry.txt."
        )
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Directory containing the six tutorial NetCDF files (default: ./data).",
    )
    parser.add_argument(
        "--version",
        default=DATA_VERSION,
        help=f"GitHub Release tag for the data assets (default: {DATA_VERSION}).",
    )
    parser.add_argument(
        "--registry",
        type=Path,
        default=REGISTRY_PATH,
        help="Path to registry.txt to update.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the generated registry contents without modifying registry.txt.",
    )
    args = parser.parse_args(argv)

    missing = [name for name in DATASETS if not (args.data_dir / name).is_file()]
    if missing:
        print("Missing dataset files in", args.data_dir.resolve(), file=sys.stderr)
        for name in missing:
            print(f"  - {name}", file=sys.stderr)
        return 1

    lines = [
        f"# Pooch dataset registry for skyborn-tutorials (release tag: {args.version})",
        "# Format: <filename> <sha256_hash>",
    ]
    asset_paths: list[str] = []
    for name in DATASETS:
        file_path = args.data_dir / name
        checksum = sha256_file(file_path)
        lines.append(f"{name} {checksum}")
        asset_paths.append(str(file_path))

    content = "\n".join(lines) + "\n"
    if args.dry_run:
        print(content, end="")
    else:
        args.registry.write_text(content, encoding="utf-8")
        print(
            f"Updated {args.registry} with SHA-256 checksums for {len(DATASETS)} files."
        )

    print("\nNext step — publish the release assets with GitHub CLI:")
    print(
        f"  gh release create {args.version} "
        + " ".join(asset_paths)
        + f' --title "Tutorial Sample Datasets ({args.version})"'
        + ' --notes "ERA5 and GPCP NetCDF sample datasets for skyborn-tutorials."'
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
