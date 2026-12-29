"""Validate relative Markdown links and HTML image/anchor paths in docs and notebooks."""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

SKIP_DIRS = {
    ".git",
    ".ipynb_checkpoints",
    ".venv",
    "venv",
    "env",
    "__pycache__",
}

IGNORED_SCHEMES = (
    "http://",
    "https://",
    "mailto:",
    "ftp://",
    "tel:",
    "data:",
    "javascript:",
    "attachment:",
)

FENCED_CODE_RE = re.compile(
    r"(^|\n)(`{3,}|~{3,})[^\n]*\n.*?\n\2[ \t]*(?=\n|$)", re.DOTALL
)
INLINE_CODE_RE = re.compile(r"`+[^`]+`+")
MD_INLINE_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
MD_REF_DEF_RE = re.compile(r"^[ \t]{0,3}\[[^\]]+\]:[ \t]*(\S+)", re.MULTILINE)


class _HTMLLinkExtractor(HTMLParser):
    """Extract href/src targets from HTML tags embedded in Markdown."""

    def __init__(self) -> None:
        super().__init__()
        self.targets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        for name, value in attrs:
            if not value:
                continue
            attr_lower = name.lower()
            if (
                tag_lower in {"img", "source", "video", "audio"} and attr_lower == "src"
            ) or (tag_lower == "a" and attr_lower == "href"):
                self.targets.append(value)


def strip_code(markdown_text: str) -> str:
    """Remove fenced code blocks and inline code spans before scanning links."""
    without_fences = FENCED_CODE_RE.sub("\n", markdown_text)
    return INLINE_CODE_RE.sub("", without_fences)


def normalize_markdown_target(raw_target: str) -> str:
    """Extract the URL/path portion from a Markdown link destination."""
    target = raw_target.strip()
    if target.startswith("<") and ">" in target:
        return target[1 : target.index(">")].strip()
    # Strip optional link title, e.g. path/to/file.png "title"
    parts = target.split(None, 1)
    return parts[0] if parts else ""


def extract_links(markdown_text: str) -> list[str]:
    """Extract all Markdown and HTML link/image targets from Markdown text."""
    cleaned = strip_code(markdown_text)
    targets: list[str] = []

    for match in MD_INLINE_LINK_RE.finditer(cleaned):
        target = normalize_markdown_target(match.group(1))
        if target:
            targets.append(target)

    for match in MD_REF_DEF_RE.finditer(cleaned):
        target = normalize_markdown_target(match.group(1))
        if target:
            targets.append(target)

    parser = _HTMLLinkExtractor()
    parser.feed(cleaned)
    for target in parser.targets:
        stripped = target.strip()
        if stripped:
            targets.append(stripped)

    return targets


def is_external_or_anchor(target: str) -> bool:
    """Return True if target is an external URI, attachment, or in-page anchor."""
    lower = target.lower()
    return target.startswith("#") or lower.startswith(IGNORED_SCHEMES)


def resolve_local_target(
    source_file: Path, target: str, repo_root: Path
) -> tuple[bool, str]:
    """Check whether a relative link target resolves to an existing path inside repo_root."""
    path_part = target.split("#", 1)[0].split("?", 1)[0]
    path_part = unquote(path_part)
    if not path_part:
        return True, ""

    if path_part.startswith("/"):
        candidate = (repo_root / path_part.lstrip("/")).resolve()
    else:
        candidate = (source_file.parent / path_part).resolve()

    if not candidate.is_relative_to(repo_root.resolve()):
        return False, f"escapes repository root ({target})"

    if not candidate.exists():
        return False, f"missing target '{target}'"

    return True, ""


def check_markdown_file(md_path: Path, repo_root: Path) -> tuple[int, list[str]]:
    """Validate all relative links in a Markdown file."""
    text = md_path.read_text(encoding="utf-8")
    checked = 0
    errors: list[str] = []
    display = (
        md_path.relative_to(repo_root) if md_path.is_relative_to(repo_root) else md_path
    )

    for target in extract_links(text):
        if is_external_or_anchor(target):
            continue
        checked += 1
        ok, reason = resolve_local_target(md_path, target, repo_root)
        if not ok:
            errors.append(f"{display}: {reason}")

    return checked, errors


def check_notebook_file(nb_path: Path, repo_root: Path) -> tuple[int, list[str]]:
    """Validate all relative links in Markdown cells of a Jupyter notebook."""
    display = (
        nb_path.relative_to(repo_root) if nb_path.is_relative_to(repo_root) else nb_path
    )
    try:
        data = json.loads(nb_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return 0, [f"{display}: failed to parse JSON: {exc}"]

    checked = 0
    errors: list[str] = []
    for idx, cell in enumerate(data.get("cells", [])):
        if cell.get("cell_type") != "markdown":
            continue
        source = cell.get("source", "")
        text = "".join(source) if isinstance(source, list) else str(source)
        for target in extract_links(text):
            if is_external_or_anchor(target):
                continue
            checked += 1
            ok, reason = resolve_local_target(nb_path, target, repo_root)
            if not ok:
                errors.append(f"{display} (cell {idx}): {reason}")

    return checked, errors


def discover_sources(repo_root: Path) -> tuple[list[Path], list[Path]]:
    """Discover Markdown files and Jupyter notebooks to scan."""
    md_files: list[Path] = []
    nb_files: list[Path] = []

    for path in sorted(repo_root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(repo_root).parts):
            continue
        if path.suffix.lower() == ".md":
            md_files.append(path)
        elif path.suffix.lower() == ".ipynb":
            nb_files.append(path)

    return md_files, nb_files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify relative Markdown links and image paths in docs and notebooks."
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="Optional Markdown or notebook files to check (defaults to repo root).",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Repository root directory (defaults to parent of scripts/).",
    )
    args = parser.parse_args(argv)

    repo_root = (args.root or Path(__file__).resolve().parent.parent).resolve()

    if args.paths:
        md_files = [p.resolve() for p in args.paths if p.suffix.lower() == ".md"]
        nb_files = [p.resolve() for p in args.paths if p.suffix.lower() == ".ipynb"]
    else:
        md_files, nb_files = discover_sources(repo_root)

    total_checked = 0
    all_errors: list[str] = []

    for md_path in md_files:
        checked, errors = check_markdown_file(md_path, repo_root)
        total_checked += checked
        all_errors.extend(errors)

    for nb_path in nb_files:
        checked, errors = check_notebook_file(nb_path, repo_root)
        total_checked += checked
        all_errors.extend(errors)

    if all_errors:
        print("Broken local links detected:", file=sys.stderr)
        for err in all_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"Verified {total_checked} local link(s) across "
        f"{len(md_files)} Markdown file(s) and {len(nb_files)} notebook(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
