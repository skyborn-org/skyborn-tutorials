"""Hygiene checks for all active tutorial notebooks."""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

NETCDF_NOTEBOOKS = {
    "spharm_tutorial.ipynb",
    "windspharm_tutorial.ipynb",
    "mann_kendall_tutorial.ipynb",
    "gridfill_tutorial.ipynb",
    "skyborn_plot_gallery.ipynb",
}


LEGACY_NOTEBOOKS = {
    "Emergent_Constraints.ipynb",
}


def _active_notebooks() -> list[Path]:
    return sorted(
        p
        for p in REPO_ROOT.rglob("*.ipynb")
        if ".ipynb_checkpoints" not in p.parts
        and ".venv" not in p.parts
        and p.name not in LEGACY_NOTEBOOKS
    )


def test_expected_active_notebooks_exist():
    names = {p.name for p in _active_notebooks()}
    assert "ecs_emergent_constraints_analysis.ipynb" in names
    assert NETCDF_NOTEBOOKS.issubset(names)


def test_no_unexecuted_code_cells_or_legacy_references():
    for nb_path in _active_notebooks():
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        code_cells = [c for c in nb["cells"] if c.get("cell_type") == "code"]
        assert code_cells, f"{nb_path} has no code cells"

        unexecuted = [
            idx for idx, c in enumerate(code_cells) if c.get("execution_count") is None
        ]
        assert not unexecuted, f"{nb_path} has unexecuted code cells: {unexecuted}"

        full_source = "\n".join("".join(c.get("source", [])) for c in code_cells)
        assert "Basemap(" not in full_source, f"{nb_path} calls deprecated Basemap"
        assert "./DATA/" not in full_source, (
            f"{nb_path} references undocumented ./DATA/"
        )


def test_netcdf_notebooks_use_shared_data_loader():
    for nb_path in _active_notebooks():
        if nb_path.name not in NETCDF_NOTEBOOKS:
            continue
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        full_source = "\n".join(
            "".join(c.get("source", []))
            for c in nb["cells"]
            if c.get("cell_type") == "code"
        )
        assert "from skyborn_tutorials.data import" in full_source, (
            f"{nb_path.name} must import from skyborn_tutorials.data"
        )
        assert 'xr.open_dataset(DATA_DIR / "' not in full_source, (
            f"{nb_path.name} still opens raw DATA_DIR NetCDF paths directly"
        )
