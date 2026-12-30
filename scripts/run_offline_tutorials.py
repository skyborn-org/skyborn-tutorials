"""Run all active tutorial scripts and notebooks offline in synthetic mode.

Executes notebooks inside an isolated temporary workspace so committed notebook
outputs and real-data figures under ``figures/`` are never overwritten.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

STANDALONE_SCRIPTS: tuple[str, ...] = (
    "01_circulation_and_windspharm/windspharm_example.py",
    "02_trends_and_attribution/calc_example.py",
    "02_trends_and_attribution/compare_mann_kendall_with_pymannkendall.py",
    "03_interpolation_and_gridfill/gridfill_demo.py",
)

# Notebooks covered by offline synthetic/bundled data execution.
# 02_trends_and_attribution/Emergent_Constraints.ipynb requires external Arctic
# CMIP5/CMIP6 + WOA18/GLODAPv2 archives under ./DATA/ and is excluded here.
ACTIVE_NOTEBOOKS: tuple[str, ...] = (
    "01_circulation_and_windspharm/spharm_tutorial.ipynb",
    "01_circulation_and_windspharm/windspharm_tutorial.ipynb",
    "02_trends_and_attribution/mann_kendall_tutorial.ipynb",
    "02_trends_and_attribution/ecs_emergent_constraints_analysis.ipynb",
    "03_interpolation_and_gridfill/gridfill_tutorial.ipynb",
    "04_visualization_and_skyborn_plot/skyborn_plot_gallery.ipynb",
    "05_ecosystem_data_to_plot/ecosystem_data_to_plot.ipynb",
)


def _base_env(repo_root: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["MPLBACKEND"] = "Agg"
    env["SKYBORN_TUTORIALS_SYNTHETIC"] = "1"
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{repo_root}{os.pathsep}{existing_pythonpath}"
        if existing_pythonpath
        else str(repo_root)
    )
    return env


def run_scripts(
    repo_root: Path,
    env: dict[str, str],
    *,
    timeout: int = 300,
) -> None:
    """Execute all standalone Python workflow scripts in a temporary working directory."""
    with tempfile.TemporaryDirectory(prefix="skyborn_scripts_") as tmp_dir:
        for rel_script in STANDALONE_SCRIPTS:
            script_path = repo_root / rel_script
            t0 = time.perf_counter()
            print(f"\n==> Running script: {rel_script}", flush=True)
            subprocess.run(
                [sys.executable, "-B", str(script_path)],
                cwd=tmp_dir,
                env=env,
                check=True,
                timeout=timeout,
            )
            elapsed = time.perf_counter() - t0
            print(f"    OK ({elapsed:.1f}s): {rel_script}", flush=True)


def run_notebooks(
    repo_root: Path,
    env: dict[str, str],
    *,
    timeout: int = 300,
    save_figures_dir: Path | None = None,
) -> None:
    """Execute all active notebooks in an isolated temporary mirror of the track folders."""
    with tempfile.TemporaryDirectory(prefix="skyborn_notebooks_") as tmp_str:
        tmp_root = Path(tmp_str)
        # Copy the non-NetCDF Excel workbook required by Track 2 ECS analysis
        ecs_src = repo_root / "02_trends_and_attribution" / "data"
        if ecs_src.is_dir():
            shutil.copytree(ecs_src, tmp_root / "02_trends_and_attribution" / "data")

        for rel_nb in ACTIVE_NOTEBOOKS:
            src_nb = repo_root / rel_nb
            dst_nb = tmp_root / rel_nb
            dst_nb.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_nb, dst_nb)

            t0 = time.perf_counter()
            print(f"\n==> Executing notebook: {rel_nb}", flush=True)
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "jupyter",
                    "nbconvert",
                    "--to",
                    "notebook",
                    "--execute",
                    "--inplace",
                    f"--ExecutePreprocessor.timeout={timeout}",
                    dst_nb.name,
                ],
                cwd=dst_nb.parent,
                env=env,
                check=True,
            )
            elapsed = time.perf_counter() - t0
            print(f"    OK ({elapsed:.1f}s): {rel_nb}", flush=True)

            if save_figures_dir is not None:
                fig_src = dst_nb.parent / "figures"
                if fig_src.is_dir():
                    save_figures_dir.mkdir(parents=True, exist_ok=True)
                    for png in sorted(fig_src.rglob("*.png")):
                        shutil.copy2(png, save_figures_dir / png.name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Execute all active skyborn-tutorials scripts and notebooks offline."
    )
    parser.add_argument(
        "--scripts-only",
        action="store_true",
        help="Run only standalone Python scripts.",
    )
    parser.add_argument(
        "--notebooks-only",
        action="store_true",
        help="Run only Jupyter notebooks.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="Execution timeout in seconds per standalone script and per Jupyter notebook cell.",
    )
    parser.add_argument(
        "--save-figures-dir",
        type=Path,
        default=None,
        help="Optional directory to copy rendered synthetic figures into.",
    )
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    env = _base_env(repo_root)

    total_t0 = time.perf_counter()
    if not args.notebooks_only:
        run_scripts(repo_root, env, timeout=args.timeout)
    if not args.scripts_only:
        run_notebooks(
            repo_root,
            env,
            timeout=args.timeout,
            save_figures_dir=args.save_figures_dir,
        )

    total_elapsed = time.perf_counter() - total_t0
    print(f"\nAll offline tutorial executions passed in {total_elapsed:.1f}s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
