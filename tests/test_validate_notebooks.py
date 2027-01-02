"""Unit tests for scripts/validate_notebooks.py embedded figure validation."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import nbformat

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "validate_notebooks.py"

# Minimal 1x1 transparent PNG (base64-encoded)
SAMPLE_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def _load_validator_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("validate_notebooks", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_notebook(path: Path, cells: list[nbformat.NotebookNode]) -> Path:
    nb = nbformat.v4.new_notebook(cells=cells)
    nbformat.write(nb, path)
    return path


def test_valid_plotting_notebook_passes(tmp_path: Path) -> None:
    validator = _load_validator_module()
    png_output = nbformat.v4.new_output(
        output_type="display_data",
        data={"image/png": SAMPLE_PNG_B64, "text/plain": "<Figure size 640x480>"},
    )
    nb_path = _write_notebook(
        tmp_path / "valid_plot.ipynb",
        [
            nbformat.v4.new_code_cell(
                source="import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nfig.savefig('out.png')\nplt.show()",
                outputs=[png_output],
            )
        ],
    )

    assert validator.validate_notebook(nb_path) == []


def test_plotting_notebook_with_empty_outputs_fails(tmp_path: Path) -> None:
    validator = _load_validator_module()
    nb_path = _write_notebook(
        tmp_path / "empty_plot.ipynb",
        [
            nbformat.v4.new_code_cell(
                source="import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nfig.savefig('out.png')\nplt.show()",
                outputs=[],
            )
        ],
    )

    errors = validator.validate_notebook(nb_path)
    assert len(errors) == 1
    assert "image/png" in errors[0]


def test_plotting_notebook_with_savefig_and_no_image_fails(tmp_path: Path) -> None:
    validator = _load_validator_module()
    stream_output = nbformat.v4.new_output(
        output_type="stream",
        name="stdout",
        text="Saved figure\n",
    )
    nb_path = _write_notebook(
        tmp_path / "savefig_no_png.ipynb",
        [
            nbformat.v4.new_code_cell(
                source="fig.savefig('figure.png', dpi=200)\nprint('Saved figure')",
                outputs=[stream_output],
            )
        ],
    )

    errors = validator.validate_notebook(nb_path)
    assert len(errors) == 1
    assert "image/png" in errors[0]


def test_non_plotting_notebook_without_images_passes(tmp_path: Path) -> None:
    validator = _load_validator_module()
    stream_output = nbformat.v4.new_output(
        output_type="stream",
        name="stdout",
        text="42\n",
    )
    nb_path = _write_notebook(
        tmp_path / "non_plotting.ipynb",
        [
            nbformat.v4.new_markdown_cell(
                source="# Data processing\nThis notebook does not call plt.show()."
            ),
            nbformat.v4.new_code_cell(
                source="value = 6 * 7\nprint(value)",
                outputs=[stream_output],
            ),
        ],
    )

    assert validator.validate_notebook(nb_path) == []


def test_notebook_with_error_output_still_fails(tmp_path: Path) -> None:
    validator = _load_validator_module()
    err_output = nbformat.v4.new_output(
        output_type="error",
        ename="RuntimeError",
        evalue="boom",
        traceback=["RuntimeError: boom"],
    )
    nb_path = _write_notebook(
        tmp_path / "error_cell.ipynb",
        [
            nbformat.v4.new_code_cell(
                source="raise RuntimeError('boom')",
                outputs=[err_output],
            )
        ],
    )

    errors = validator.validate_notebook(nb_path)
    assert len(errors) == 1
    assert "RuntimeError: boom" in errors[0]
