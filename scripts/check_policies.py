"""Enforce Zero-PII, Zero-Proxy, Workflow Hygiene, Skyborn-First, and NetCDF-Rust-First policies."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SKIP_DIRS = {
    ".git",
    ".ipynb_checkpoints",
    ".venv",
    "venv",
    "env",
    "__pycache__",
}

TEXT_SUFFIXES = {".py", ".md", ".yml", ".yaml", ".toml", ".txt"}

SHA_PIN_RE = re.compile(r"uses:\s*([^\s#]+)")
FULL_SHA_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
PYTHON_CMD_RE = re.compile(r"(?:^|[\s;|&(])python3?(?:\s+([^\n;|&]+))?")
RUFF_CHECK_RE = re.compile(r"(?:^|[\s;|&(])ruff\s+check(?:\s+([^\n;|&]+))?")

PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "local user or volume path",
        re.compile(r"(?:/Users/|/Volumes/|[A-Za-z]:\\Users\\|/home/[a-z0-9_.-]+/)"),
    ),
    ("private cluster path or host", re.compile(r"(?:/data[0-9]+/|gdou_|210\.38\.)")),
)

PROXY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "proxy tool or tunnel reference",
        re.compile(
            r"(?i)\b(?:mihomo|clash|v2ray|xray|sing-box|hysteria|shadowsocks|proxychains)\b"
        ),
    ),
    (
        "proxy environment variable or argument",
        re.compile(
            r"(?i)(?:\b(?:http|https|all|ftp)_proxy\b|--(?:query-|download-|all-)?proxy\b|\bproxy_url\b|socks5://)"
        ),
    ),
)

SKYBORN_FIRST_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "deprecated Basemap usage (use skyborn.plot + Cartopy)",
        re.compile(r"\bBasemap\s*\(|mpl_toolkits\.basemap"),
    ),
    (
        "raw matplotlib quiver/streamplot fallback (use skyborn.plot.curly_vector)",
        re.compile(r"\b(?:ax|plt)\.(?:quiver|streamplot)\s*\("),
    ),
)

LEGACY_NETCDF_IMPORT_RE = re.compile(
    r"(?:^|\n)\s*(?:import\s+(?:netCDF4|h5netcdf)|from\s+(?:netCDF4|h5netcdf|scipy\.io\.netcdf)\b)"
)
LEGACY_NETCDF_ENGINE_RE = re.compile(r"""engine\s*=\s*["'](?:netcdf4|h5netcdf)["']""")


def _iter_repo_files(repo_root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(repo_root.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(repo_root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        files.append(path)
    return files


def _check_workflows(repo_root: Path) -> list[str]:
    errors: list[str] = []
    workflow_dir = repo_root / ".github" / "workflows"
    if not workflow_dir.is_dir():
        return [f"Missing workflow directory: {workflow_dir}"]

    workflows = sorted(
        list(workflow_dir.glob("*.yml")) + list(workflow_dir.glob("*.yaml"))
    )
    if not workflows:
        return [f"No workflow files found under {workflow_dir}"]

    for wf in workflows:
        rel = wf.relative_to(repo_root)
        text = wf.read_text(encoding="utf-8")

        if not re.search(r"""PYTHONDONTWRITEBYTECODE:\s*["']?1["']?""", text):
            errors.append(f'{rel}: must set PYTHONDONTWRITEBYTECODE: "1"')

        if re.search(r"(?<![A-Za-z0-9_.-])/tmp(?:/|\b)", text):
            errors.append(
                f"{rel}: forbidden /tmp path; use $RUNNER_TEMP or ${{{{ runner.temp }}}}"
            )

        for idx, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            m = SHA_PIN_RE.search(stripped)
            if m:
                ref = m.group(1)
                if not FULL_SHA_RE.match(ref):
                    errors.append(
                        f"{rel}:{idx}: action '{ref}' must be pinned to a 40-char commit SHA"
                    )

            pm = PYTHON_CMD_RE.search(stripped)
            if pm and "python-version" not in stripped:
                args = pm.group(1) or ""
                if not re.match(r"^(?:-[A-Za-z]*B\b|-B\b)", args.strip()):
                    errors.append(
                        f"{rel}:{idx}: python invocation must pass -B ({stripped})"
                    )

            rm = RUFF_CHECK_RE.search(stripped)
            if rm:
                args = rm.group(1) or ""
                if "--no-cache" not in args:
                    errors.append(
                        f"{rel}:{idx}: ruff check must pass --no-cache ({stripped})"
                    )

    return errors


def _scan_text_lines(rel: Path, text: str, *, check_proxy: bool) -> list[str]:
    errors: list[str] = []
    for idx, line in enumerate(text.splitlines(), 1):
        for label, pat in PII_PATTERNS:
            if pat.search(line):
                errors.append(f"{rel}:{idx}: {label} detected")
        if check_proxy:
            for label, pat in PROXY_PATTERNS:
                if pat.search(line):
                    errors.append(f"{rel}:{idx}: {label} detected")
    return errors


def _check_code_policies(rel: Path, text: str, *, is_test: bool) -> list[str]:
    errors: list[str] = []
    if not is_test:
        for label, pat in SKYBORN_FIRST_PATTERNS:
            if pat.search(text):
                errors.append(f"{rel}: {label}")
        if LEGACY_NETCDF_ENGINE_RE.search(text):
            errors.append(
                f"{rel}: legacy xarray NetCDF engine detected (use engine='netcdf-rust')"
            )
    if LEGACY_NETCDF_IMPORT_RE.search(text):
        errors.append(f"{rel}: legacy NetCDF backend import detected (use netcdf-rust)")
    return errors


def check_repo(repo_root: Path) -> list[str]:
    errors: list[str] = []
    errors.extend(_check_workflows(repo_root))

    self_path = Path(__file__).resolve()
    for path in _iter_repo_files(repo_root):
        if path.resolve() == self_path:
            continue
        rel = path.relative_to(repo_root)
        is_test = rel.parts[0] == "tests"
        is_tutorial = rel.parts[0].startswith(("01_", "02_", "03_", "04_"))

        if path.suffix.lower() == ".ipynb":
            try:
                nb = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"{rel}: invalid notebook JSON: {exc}")
                continue
            for idx, cell in enumerate(nb.get("cells", [])):
                cell_type = cell.get("cell_type")
                source = "".join(cell.get("source", []))
                errors.extend(
                    _scan_text_lines(Path(f"{rel}#cell{idx}"), source, check_proxy=True)
                )
                if cell_type == "code":
                    errors.extend(
                        _check_code_policies(
                            Path(f"{rel}#cell{idx}"), source, is_test=False
                        )
                    )
            continue

        if path.suffix.lower() in TEXT_SUFFIXES:
            text = path.read_text(encoding="utf-8")
            check_proxy = rel.name != "AGENTS.md"
            errors.extend(_scan_text_lines(rel, text, check_proxy=check_proxy))
            if path.suffix.lower() == ".py" and (is_tutorial or is_test):
                errors.extend(_check_code_policies(rel, text, is_test=is_test))

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Enforce Zero-PII, Zero-Proxy, Workflow Hygiene, Skyborn-First, and NetCDF-Rust-First."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Repository root directory (defaults to parent of scripts/).",
    )
    args = parser.parse_args(argv)
    repo_root = (args.root or Path(__file__).resolve().parent.parent).resolve()

    errors = check_repo(repo_root)
    if errors:
        print("Policy check failed:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        "All repository policies passed (Zero-PII, Zero-Proxy, SHA-pinned CI, Skyborn-First, NetCDF-Rust-First)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
