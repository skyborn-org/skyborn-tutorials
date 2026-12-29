# skyborn-tutorials Agent & Contributor Guide (`AGENTS.md`)

**skyborn-tutorials** hosts curated, fully executed Jupyter notebooks (`.ipynb`) and standalone Python workflow scripts (`.py`) demonstrating the [**Skyborn**](https://github.com/skyborn-org/Skyborn) scientific ecosystem.

## 1. Core Repository Invariants

1. **Preserve pre-computed notebook outputs and embedded figures**: All tutorial notebooks ship with full pre-computed outputs and embedded figures so readers can browse them directly on GitHub or in JupyterLab without downloading large reanalysis archives (see [`README.md`](README.md)). **Never** run `nbstripout`, `jupyter nbconvert --clear-output`, or any hook/tool that strips cell outputs or embedded images from `.ipynb` files.
2. **Valid notebook JSON**: Every `.ipynb` file must remain valid JSON with top-level `nbformat` and `cells` keys.
3. **Clean standalone Python scripts**: All `.py` scripts must pass `ruff check --no-cache` with zero errors.
4. **Zero bytecode / cache artifacts**: Always run Python with `PYTHONDONTWRITEBYTECODE=1` and `python3 -B`, and never commit `__pycache__`, `.pyc`, `.ruff_cache`, or `.ipynb_checkpoints` directories.
5. **Privacy & data hygiene**: Never commit private hostnames, local absolute paths, or large raw reanalysis datasets under `data/`.

## 2. Local Setup & Verification

Install the pre-commit hooks once per clone so Python script linting and read-only notebook JSON validation run automatically before every commit:

```bash
pre-commit install
pre-commit run --all-files
```

You can also run the exact same checks manually without leaving cache files behind:

```bash
# 1. Lint standalone Python scripts with Ruff (never strips notebooks)
PYTHONDONTWRITEBYTECODE=1 ruff check --no-cache $(find . -name '*.py' -not -path './.git/*')

# 2. Validate all Jupyter notebook JSON files (read-only; preserves outputs & figures)
PYTHONDONTWRITEBYTECODE=1 python3 -B -c "
import json, pathlib
for path in sorted(pathlib.Path('.').rglob('*.ipynb')):
    doc = json.loads(path.read_text(encoding='utf-8'))
    assert isinstance(doc, dict) and isinstance(doc.get('cells'), list) and 'nbformat' in doc, path
print('ALL_NOTEBOOKS_VALID')
"
```
