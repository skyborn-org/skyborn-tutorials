# Contributor & Agent Guide (`skyborn-tutorials`)

This repository hosts curated, pre-executed Jupyter notebooks and standalone Python scripts across four tutorial tracks (`01_circulation_and_windspharm`, `02_trends_and_attribution`, `03_interpolation_and_gridfill`, and `04_visualization_and_skyborn_plot`).

## Local Static CI Checks

All pull requests and pushes to `main` run lightweight static validation via `.github/workflows/ci.yml`. These checks do **not** require downloading external ERA5, GPCP, or CMIP NetCDF datasets and complete in a few seconds.

### 1. Install validation tools

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pip install --no-cache-dir -r .github/ci-requirements.txt
```

(Or install directly: `PYTHONDONTWRITEBYTECODE=1 python3 -B -m pip install --no-cache-dir ruff nbformat`.)

### 2. Run all CI checks locally

Run each command from the repository root with bytecode and disk caches disabled:

```bash
# 1. Check Python syntax and invalid constructs across all .py scripts and .ipynb notebooks
PYTHONDONTWRITEBYTECODE=1 ruff check --no-cache .

# 2. Validate notebook JSON structure, nbformat schema conformance, and absence of error cell outputs
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/validate_notebooks.py

# 3. Verify all relative Markdown links and image paths in README.md and notebook Markdown cells
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/check_links.py

# 4. Enforce Zero-PII, Zero-Proxy, SHA-pinned CI, Skyborn-First, and NetCDF-Rust-First policies
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/check_policies.py
```

All four commands exit with a non-zero status code on any violation.

## Guardrails

- **Preserve pre-computed notebook outputs and embedded figures**: Notebooks ship with pre-computed outputs so readers can browse them directly on GitHub or JupyterLab without downloading reanalysis archives. Do not strip notebook outputs unless explicitly re-executing and refreshing figures.
- **Skyborn-First & NetCDF-Rust-First**: Tutorial notebooks and scripts must use `skyborn` (`skyborn.plot`, `skyborn.calc`, `skyborn.interp`, `skyborn.windspharm`, `skyborn.gridfill`) rather than raw `Basemap`/`quiver`/`streamplot` fallbacks, and use `netcdf-rust` (`engine="netcdf-rust"`) rather than legacy `netCDF4`/`h5netcdf` backends.
- **Zero-PII, Zero-Proxy & Zero-Bytecode/Cache**: Never commit local absolute paths, private hostnames/usernames, proxy configurations/environment variables, `__pycache__`, `.ruff_cache`, or large datasets under `data/`. Always run Python with `PYTHONDONTWRITEBYTECODE=1` and `python3 -B`, `ruff check --no-cache`, and `mypy --cache-dir=/dev/null` (if used).
- **No `/tmp` or local heavy MRE execution**: CI workflows must pin all actions to 40-char commit SHAs and use `$RUNNER_TEMP` (never `/tmp`). Local developer workflows must avoid heavy local numerical/MRE runs or SSD cache writes.
- **Keep tutorial logic focused**: Avoid unnecessary refactoring of legacy scripts unless required to fix a syntax error or explicit bug.
- **Keep documentation links valid**: Whenever renaming a notebook, script, or figure under `figures/`, update `README.md` and run `PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/check_links.py` before pushing.
