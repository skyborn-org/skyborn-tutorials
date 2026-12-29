# Skyborn Tutorials & Scientific Workflows

Curated, fully executed Jupyter notebooks and standalone Python workflows demonstrating atmospheric circulation diagnostics, Pure-Rust spherical harmonic transforms, non-parametric trend and emergent-constraint attribution, Poisson gap-filling, and publication-ready climate visualization with the [**Skyborn**](https://github.com/skyborn-org/Skyborn) ecosystem.

## Tutorial Tracks

| Track | Folder | Notebooks & Scripts | Key Capabilities Showcased |
| :--- | :--- | :--- | :--- |
| **1. Circulation & Spherical Harmonics** | [`01_circulation_and_windspharm/`](01_circulation_and_windspharm/) | [`spharm_tutorial.ipynb`](01_circulation_and_windspharm/spharm_tutorial.ipynb), [`windspharm_tutorial.ipynb`](01_circulation_and_windspharm/windspharm_tutorial.ipynb), [`windspharm_example.py`](01_circulation_and_windspharm/windspharm_example.py) | `SpharmTransform` (`layout="c"`, auto `S2N`), `F480` (`960 × 1920`) spectra, `specsmooth`, spectral `regrid`, `getpsichi`, `getgrad`, `lap`, `specintrp` on `getgeodesicpts`, `ReducedGaussianTransform`, Helmholtz decomposition & 200 hPa Rossby wave source |
| **2. Trends, Attribution & Causality** | [`02_trends_and_attribution/`](02_trends_and_attribution/) | [`mann_kendall_tutorial.ipynb`](02_trends_and_attribution/mann_kendall_tutorial.ipynb), [`ecs_emergent_constraints_analysis.ipynb`](02_trends_and_attribution/ecs_emergent_constraints_analysis.ipynb), [`calc_example.py`](02_trends_and_attribution/calc_example.py), [`compare_mann_kendall_with_pymannkendall.py`](02_trends_and_attribution/compare_mann_kendall_with_pymannkendall.py) | Vectorized `linear_regression` & `mann_kendall_multidim` (Original, Yue–Wang, Hamed–Rao, Seasonal), `skyborn.plot.scatter` stippling, probabilistic `emergent_constraint_posterior` & `gradient_fill_between` |
| **3. Regridding & Gap Filling** | [`03_interpolation_and_gridfill/`](03_interpolation_and_gridfill/) | [`gridfill_tutorial.ipynb`](03_interpolation_and_gridfill/gridfill_tutorial.ipynb), [`gridfill_demo.py`](03_interpolation_and_gridfill/gridfill_demo.py) | Poisson `fill` & `fill_multiple` reconstruction of ERA5 wind swaths and GPCP precipitation gaps with `curly_vector` verification |
| **4. Publication Visualization** | [`04_visualization_and_skyborn_plot/`](04_visualization_and_skyborn_plot/) | [`skyborn_plot_gallery.ipynb`](04_visualization_and_skyborn_plot/skyborn_plot_gallery.ipynb) | Cross-subplot `ref_length_px`-calibrated `curly_vector` + `curly_vector_key`, `arrow_contour` + `arrow_contour_clabel` on 200 hPa $\psi$ & Hadley/Ferrel overturning, `shadow_contourf` + `scatter`, `gradient_fill_between`, `add_equal_axes`, `add_centered_axes` |

## Highlighted Outputs

<p align="center">
  <img src="01_circulation_and_windspharm/figures/spharm_f480_moisture_spectrum.png" alt="ERA5 F480 Atmospheric Rivers and Spherical Harmonic Power Spectrum" width="49%"/>
  <img src="04_visualization_and_skyborn_plot/figures/plot_gallery_arrow_contour_circulation.png" alt="200 hPa Streamfunction and Hadley/Ferrel Cell Arrow Contours" width="49%"/>
</p>
<p align="center">
  <img src="01_circulation_and_windspharm/figures/windspharm_helmholtz.png" alt="850 hPa Monsoon Helmholtz Decomposition" width="49%"/>
  <img src="02_trends_and_attribution/figures/ecs_emergent_constraint_overview.png" alt="CMIP6 Emergent Constraint on Equilibrium Climate Sensitivity" width="49%"/>
</p>
<p align="center">
  <img src="02_trends_and_attribution/figures/mk_precipitation_trends_comparison.png" alt="GPCP Precipitation Trends with Display-Thinned Stippling" width="49%"/>
  <img src="02_trends_and_attribution/figures/ecs_ssp_constraint_comparison.png" alt="SSP End-of-Century Warming and Projection Spread Reduction" width="49%"/>
</p>

## Quick Setup

Install the full tutorial environment (including the shared `skyborn_tutorials` data loader/fetcher and all notebook/script dependencies) in one command from the repository root:

```bash
pip install -e .
```

Alternatively, install via `requirements.txt` or Conda/Mamba:

```bash
pip install -r requirements.txt
# or:
conda env create -f environment.yml && conda activate skyborn-tutorials
```

Standalone components can also be installed individually for your own projects:

```bash
pip install skyborn-plot    # import skybornplot
pip install skyborn-spharm  # import skybornspharm
```

> **Note:** [`04_visualization_and_skyborn_plot/skyborn_plot_gallery.ipynb`](04_visualization_and_skyborn_plot/skyborn_plot_gallery.ipynb) and all four tutorial tracks import from the full umbrella `skyborn` package (`skyborn.plot`, `skyborn.calc`, `skyborn.windspharm`, `skyborn.spharm`, `skyborn.gridfill`) rather than standalone `skyborn-plot`.

## Sample Data Layout, Offline Synthetic Mode & Pooch Fetcher

Every ERA5/GPCP NetCDF-backed tutorial notebook loads datasets through [`skyborn_tutorials.data.load_dataset`](skyborn_tutorials/data.py), which checks for local CF-compliant NetCDF files in `data/` at the repository root (referenced from each track folder as `../data/`):

- **Offline Synthetic Fallback (Default on Fresh Clone):** When `data/<filename>.nc` is not present on disk, `load_dataset` automatically generates a deterministic, CF-compliant synthetic `xarray.Dataset` matching the exact coordinates, units, and physical scales expected by each notebook, prints a clear `SYNTHETIC MODE` notice, and stamps synthetic figures so they are never confused with real reanalysis outputs. The six ERA5, GPCP, and CMIP6 ECS notebooks and all four standalone scripts run end to end with zero external downloads.
- **Real ERA5 & GPCP Reanalysis Data (Local or Pooch Fetcher):** To reproduce the exact published figures from real archives, place the corresponding local NetCDF files into `data/` (or set `SKYBORN_TUTORIALS_DATA_DIR`), or fetch them from versioned GitHub Release assets via the Pooch-backed helper (`skyborn_tutorials.data.fetch_dataset` / CLI):

```bash
python -m skyborn_tutorials.data --list
python -m skyborn_tutorials.data --all
```

`load_dataset` detects local files automatically (opening via `netcdf-rust`) and bypasses synthetic generation without any notebook edits:

- `data/era5_f480_moisture_flux_202001.nc` & `data/era5_f480_moisture_flux_202007.nc` — ERA5 `F480` (`960 × 1920`) vertically integrated moisture flux (`viwve`, `viwvn`, `wvdiv`)
- `data/era5_hgt500_mon_mean.nc` — ERA5 `1° × 1°` monthly 500 hPa geopotential (`z`)
- `data/era5_pl_2019_uvz.nc` & `data/era5_pl_2019_zonal_mean.nc` — ERA5 `0.5° × 0.5°` monthly `u, v, z` at `200 / 500 / 850 hPa` and zonal-mean meridional profiles
- `data/gpcp_precip_mon_mean.nc` — GPCP v2.3 monthly precipitation (`1979–2023`, `2.5° × 2.5°`)
- `02_trends_and_attribution/data/hot_model_ECS.xlsx` — CMIP6 Equilibrium Climate Sensitivity (`ECS150`), TCR screening flags, historical GMST (`1850–2014`), SSP projections (`SSP1-2.6` through `SSP5-8.5`), and IPCC AR6 assessed warming ranges (bundled for [`ecs_emergent_constraints_analysis.ipynb`](02_trends_and_attribution/ecs_emergent_constraints_analysis.ipynb))
- `02_trends_and_attribution/DATA/` *(external archive required for re-execution)* — Arctic Ocean CMIP5/CMIP6 chlorophyll, nitrate, and primary production NetCDF files plus WOA18 (`woa18_all_n00_01.nc`) and GLODAPv2 (`GLODAPv2.nitrate.nc`) observations used by [`Emergent_Constraints.ipynb`](02_trends_and_attribution/Emergent_Constraints.ipynb) (pre-computed outputs are embedded for offline browsing)

All notebooks already ship with full pre-computed outputs and embedded figures so you can browse them directly on GitHub or in JupyterLab without downloading large reanalysis archives first.
