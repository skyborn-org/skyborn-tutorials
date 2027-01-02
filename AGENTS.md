# skyborn-tutorials Agent & Contributor Guide (`AGENTS.md`)

**skyborn-tutorials** hosts curated, pre-executed Jupyter notebooks (`.ipynb`) and standalone Python workflow scripts (`.py`) demonstrating the [**Skyborn**](https://github.com/skyborn-org/Skyborn) scientific ecosystem across four tracks (`01_circulation_and_windspharm`, `02_trends_and_attribution`, `03_interpolation_and_gridfill`, and `04_visualization_and_skyborn_plot`).

## 1. Core Repository Invariants

1. **Preserve pre-computed notebook outputs and embedded figures**: All tutorial notebooks ship with full pre-computed outputs and embedded figures so readers can browse them directly on GitHub or in JupyterLab without downloading large reanalysis archives (see [`README.md`](README.md)). **Never** run `nbstripout`, `jupyter nbconvert --clear-output`, or any hook/tool that strips cell outputs or embedded images from `.ipynb` files.
2. **Skyborn-First & NetCDF-Rust-First**: Tutorial notebooks and scripts must use `skyborn` (`skyborn.plot`, `skyborn.calc`, `skyborn.interp`, `skyborn.windspharm`, `skyborn.gridfill`) rather than raw `Basemap`/`quiver`/`streamplot` fallbacks, and use `netcdf-rust` (`engine="netcdf-rust"`) rather than legacy `netCDF4`/`h5netcdf` backends.
3. **Zero-Bytecode & Zero-SSD-Cache tooling**: Always invoke Python with `PYTHONDONTWRITEBYTECODE=1` and `python3 -B`, run `ruff check --no-cache` directly (never `python3 -B -m ruff`), and pass `--cache-dir=/dev/null` if invoking `mypy`. Never commit `__pycache__`, `.pyc`, `.ruff_cache`, `.mypy_cache`, `.pytest_cache`, or `.ipynb_checkpoints` directories.
4. **Zero-PII, Zero-Proxy & Zero-Local-MRE**: Never commit local absolute paths, private cluster hostnames/usernames, proxy tools/environment variables, or large raw datasets under `data/`. Avoid running heavy local numerical/MRE executions on developer laptops; offload heavy runtime execution to compute nodes when needed.
5. **CI & temp hygiene**: `.github/workflows/*.yml` must pin all `uses:` actions to 40-char commit SHAs, set `PYTHONDONTWRITEBYTECODE: "1"`, pass `-B` to Python commands, and use `$RUNNER_TEMP` (never `/tmp`).

## 2. Local Setup & Verification

Install the pre-commit hooks once per clone so isolated Python script linting, notebook linting and formatting, read-only `nbformat` notebook validation (preserving outputs), local link checks, policy enforcement, and GitHub Actions workflow linting run automatically before every commit (these `language: system` hooks require `ruff`, `nbformat` from `.github/ci-requirements.txt`, and `actionlint` on `PATH`):

```bash
pre-commit install
pre-commit run --all-files
```

All pull requests and pushes to `main` also run static CI validation via `.github/workflows/ci.yml` without requiring external ERA5, GPCP, or CMIP datasets. To install the CI validation dependencies and run every check manually with zero local disk caches (note: CI relies on `actions/setup-python` pip caching on ephemeral runners, whereas local installs keep `--no-cache-dir`):

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pip install --no-cache-dir -r .github/ci-requirements.txt

# 1. Check Python syntax and invalid constructs across all .py scripts and .ipynb notebooks
PYTHONDONTWRITEBYTECODE=1 ruff check --no-cache .

# 2. Check Python and notebook formatting (reformats only code cell source; preserves outputs)
PYTHONDONTWRITEBYTECODE=1 ruff format --check --no-cache .
# To auto-format locally:
# PYTHONDONTWRITEBYTECODE=1 ruff format --no-cache .

# 3. Lint standalone Python scripts with default Ruff rules (never strips notebooks)
PYTHONDONTWRITEBYTECODE=1 ruff check --isolated --no-cache $(find . -name '*.py' -not -path './.git/*')

# 4. Validate notebook JSON structure, nbformat schema conformance, and absence of error cell outputs
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/validate_notebooks.py

# 5. Verify all relative Markdown links and image paths in README.md and notebook Markdown cells
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/check_links.py

# 6. Enforce Zero-PII, Zero-Proxy, SHA-pinned CI, Skyborn-First, and NetCDF-Rust-First policies
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/check_policies.py

# 7. Lint GitHub Actions workflow files with actionlint
actionlint
```

All pull requests and pushes to `main` (as well as manual `workflow_dispatch` runs) also run offline synthetic verification via `.github/workflows/offline-tutorials.yml` using `pytest` and `scripts/run_offline_tutorials.py`. To run the full offline unit test suite and synthetic tutorial execution locally with zero local disk caches:

```bash
# Install the package and dev/test dependencies in editable mode
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pip install --no-cache-dir -e ".[dev]"

# 1. Run synthetic dataset, loader, and offline runner unit tests
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -p no:cacheprovider -v tests/

# 2. Execute all standalone scripts and active notebooks in offline synthetic mode
PYTHONDONTWRITEBYTECODE=1 SKYBORN_TUTORIALS_SYNTHETIC=1 python3 -B scripts/run_offline_tutorials.py --timeout 300
```
