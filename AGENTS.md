# Contributor & Agent Guide (`skyborn-tutorials`)

This repository hosts curated, pre-executed Jupyter notebooks and standalone Python scripts across four tutorial tracks (`01_circulation_and_windspharm`, `02_trends_and_attribution`, `03_interpolation_and_gridfill`, and `04_visualization_and_skyborn_plot`).

## Local Static CI Checks

All pull requests and pushes to `main` run lightweight static validation via `.github/workflows/ci.yml`. These checks do **not** require downloading external ERA5, GPCP, or CMIP NetCDF datasets and complete in a few seconds.

### 1. Install validation tools

```bash
python -m pip install -r .github/ci-requirements.txt
```

(Or install directly: `python -m pip install ruff nbformat`.)

### 2. Run all CI checks locally

Run each command from the repository root:

```bash
# 1. Check Python syntax and invalid constructs across all .py scripts and .ipynb notebooks
ruff check .

# 2. Validate notebook JSON structure, nbformat schema conformance, and absence of error cell outputs
python scripts/validate_notebooks.py

# 3. Verify all relative Markdown links and image paths in README.md and notebook Markdown cells
python scripts/check_links.py
```

All three commands exit with a non-zero status code on any violation.

## Guardrails

- **Preserve pre-computed notebook outputs and embedded figures**: Notebooks ship with pre-computed outputs so readers can browse them directly on GitHub or JupyterLab without downloading reanalysis archives. Do not strip notebook outputs unless explicitly re-executing and refreshing figures.
- **Do not commit large NetCDF datasets**: Local reanalysis data lives under `data/` (untracked) and is out of scope for static CI checks.
- **Keep tutorial logic focused**: Avoid unnecessary refactoring of legacy scripts unless required to fix a syntax error or explicit bug.
- **Keep documentation links valid**: Whenever renaming a notebook, script, or figure under `figures/`, update `README.md` and run `python scripts/check_links.py` before pushing.
