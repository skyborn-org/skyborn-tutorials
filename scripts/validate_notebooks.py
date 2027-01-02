"""Validate Jupyter notebook JSON structure, nbformat schema, and cell outputs."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import nbformat
from nbformat.reader import NotJSONError

PLOT_CALL_RE = re.compile(r"\b(?:plt\.show|savefig)\s*\(")

SKIP_DIRS = {
    ".git",
    ".ipynb_checkpoints",
    ".venv",
    "venv",
    "env",
    "__pycache__",
}


def discover_notebooks(root: Path) -> list[Path]:
    """Return sorted list of .ipynb files under root, excluding ignored directories."""
    notebooks: list[Path] = []
    for path in sorted(root.rglob("*.ipynb")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        notebooks.append(path)
    return notebooks


def validate_notebook(path: Path) -> list[str]:
    """Validate a single notebook and return a list of error messages."""
    errors: list[str] = []
    try:
        nb = nbformat.read(path, as_version=nbformat.NO_CONVERT)
    except (
        OSError,
        json.JSONDecodeError,
        NotJSONError,
        nbformat.ValidationError,
    ) as exc:
        return [f"{path}: failed to read/parse notebook JSON: {exc}"]

    try:
        nbformat.validate(nb)
    except nbformat.ValidationError as exc:
        errors.append(f"{path}: nbformat schema validation failed: {exc.message}")

    has_plot_call = False
    has_png_output = False

    for idx, cell in enumerate(nb.get("cells", [])):
        if cell.get("cell_type") != "code":
            continue
        source = cell.get("source", "")
        source_text = "".join(source) if isinstance(source, list) else str(source)
        if PLOT_CALL_RE.search(source_text):
            has_plot_call = True
        for out_idx, output in enumerate(cell.get("outputs", [])):
            if output.get("output_type") == "error":
                ename = output.get("ename", "Error")
                evalue = output.get("evalue", "")
                errors.append(
                    f"{path}: cell {idx} output {out_idx} contains error output: "
                    f"{ename}: {evalue}"
                )
            data = output.get("data")
            if isinstance(data, dict) and data.get("image/png"):
                has_png_output = True

    if has_plot_call and not has_png_output:
        errors.append(
            f"{path}: plotting notebook calls plt.show/savefig but has no embedded "
            "image/png output"
        )

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate Jupyter notebook JSON, nbformat schema, and error outputs."
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="Optional notebook files or directories to validate (defaults to repo root).",
    )
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    notebooks: list[Path] = []
    if args.paths:
        for item in args.paths:
            if item.is_dir():
                notebooks.extend(discover_notebooks(item))
            else:
                notebooks.append(item)
    else:
        notebooks = discover_notebooks(repo_root)

    if not notebooks:
        print(
            "ERROR: No Jupyter notebooks (*.ipynb) found to validate.", file=sys.stderr
        )
        return 1

    all_errors: list[str] = []
    for nb_path in notebooks:
        nb_errors = validate_notebook(nb_path)
        if nb_errors:
            all_errors.extend(nb_errors)
        else:
            display = (
                nb_path.relative_to(repo_root)
                if nb_path.is_relative_to(repo_root)
                else nb_path
            )
            print(f"OK: {display}")

    if all_errors:
        print("\nNotebook validation failed:", file=sys.stderr)
        for err in all_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"\nValidated {len(notebooks)} notebook(s) with zero errors.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
