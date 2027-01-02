# Skyborn Tutorials & Scientific Workflows

Curated, fully executed Jupyter notebooks and standalone Python workflows demonstrating atmospheric circulation diagnostics, Pure-Rust spherical harmonic transforms, non-parametric trend and emergent-constraint attribution, Poisson gap-filling, and publication-ready climate visualization with the [**Skyborn**](https://github.com/skyborn-org/Skyborn) ecosystem.

## Tutorial Tracks

| Track | Folder | Notebooks & Scripts | Key Capabilities Showcased |
| :--- | :--- | :--- | :--- |
| **1. Circulation & Spherical Harmonics** | [`01_circulation_and_windspharm/`](01_circulation_and_windspharm/) | [`spharm_tutorial.ipynb`](01_circulation_and_windspharm/spharm_tutorial.ipynb), [`windspharm_tutorial.ipynb`](01_circulation_and_windspharm/windspharm_tutorial.ipynb), [`windspharm_example.py`](01_circulation_and_windspharm/windspharm_example.py) | `SpharmTransform` (`layout="c"`, auto `S2N`), `F480` (`960 × 1920`) spectra, `specsmooth`, spectral `regrid`, `getpsichi`, `getgrad`, `lap`, `specintrp` on `getgeodesicpts`, `ReducedGaussianTransform`, Helmholtz decomposition & 200 hPa Rossby wave source |
| **2. Trends, Attribution & Causality** | [`02_trends_and_attribution/`](02_trends_and_attribution/) | [`mann_kendall_tutorial.ipynb`](02_trends_and_attribution/mann_kendall_tutorial.ipynb), [`ecs_emergent_constraints_analysis.ipynb`](02_trends_and_attribution/ecs_emergent_constraints_analysis.ipynb), [`Emergent_Constraints.ipynb`](02_trends_and_attribution/Emergent_Constraints.ipynb), [`calc_example.py`](02_trends_and_attribution/calc_example.py), [`compare_mann_kendall_with_pymannkendall.py`](02_trends_and_attribution/compare_mann_kendall_with_pymannkendall.py) | Vectorized `linear_regression` & `mann_kendall_multidim` (Original, Yue–Wang, Hamed–Rao, Seasonal), `skyborn.plot.scatter` stippling, probabilistic `emergent_constraint_posterior` & `gradient_fill_between` |
| **3. Regridding & Gap Filling** | [`03_interpolation_and_gridfill/`](03_interpolation_and_gridfill/) | [`gridfill_tutorial.ipynb`](03_interpolation_and_gridfill/gridfill_tutorial.ipynb), [`gridfill_demo.py`](03_interpolation_and_gridfill/gridfill_demo.py) | Poisson `fill` & `fill_multiple` reconstruction of ERA5 wind swaths and GPCP precipitation gaps with `curly_vector` verification |
| **4. Publication Visualization** | [`04_visualization_and_skyborn_plot/`](04_visualization_and_skyborn_plot/) | [`skyborn_plot_gallery.ipynb`](04_visualization_and_skyborn_plot/skyborn_plot_gallery.ipynb) | Cross-subplot `ref_length_px`-calibrated `curly_vector` + `curly_vector_key`, `arrow_contour` + `arrow_contour_clabel`, `shadow_contourf` + `scatter`, `gradient_fill_between`, `add_equal_axes`, `add_centered_axes`, plus v0.4.0 `lic_plot` (`LicPlotSet`), `geo_raster`, `raster_pcolormesh`, `reduced_gg_plot`, `healpix_plot` (`ProjectedRasterPlotSet`), and `repel_labels` (`RepelLabelSet`) |
| **5. Ecosystem Data-to-Plot** | [`05_ecosystem_data_to_plot/`](05_ecosystem_data_to_plot/) | [`ecosystem_data_to_plot.ipynb`](05_ecosystem_data_to_plot/ecosystem_data_to_plot.ipynb) | End-to-end offline workflow chaining `netcdf-rust` (`netcdfrust`), `gribx`, `regionmaskx` (`ar6.land` masking & area-weighted `regional_mean`), and `skyborn-plot` (`skybornplot`) |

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
<p align="center">
  <img src="05_ecosystem_data_to_plot/figures/ecosystem_data_to_plot.png" alt="End-to-End Skyborn Ecosystem Workflow: AR6 Land Temperature, 850 hPa Winds, and Regional Seasonal Cycles" width="98%"/>
</p>

## Quick Setup

Install the full tutorial environment (including the shared `skyborn_tutorials` data loader and all notebook/script dependencies) in one command from the repository root:

```bash
pip install -e .
```

Alternatively, install via `requirements.txt` or Conda/Mamba:

```bash
pip install -r requirements.txt
# or:
conda env create -f environment.yml && conda activate skyborn-tutorials
```

Standalone components can also be installed individually without requiring the umbrella `skyborn` package:

```bash
pip install gribx           # import gribx
pip install netcdf-rust     # import netcdfrust
pip install regionmaskx     # import regionmaskx
pip install skyborn-plot    # import skybornplot
pip install skyborn-spharm  # import skybornspharm
```

> **Note:** Sections 1–4 of [`04_visualization_and_skyborn_plot/skyborn_plot_gallery.ipynb`](04_visualization_and_skyborn_plot/skyborn_plot_gallery.ipynb) import `skyborn.plot`, `skyborn.calc`, and `skyborn.windspharm` from the umbrella `skyborn` package, while Section 5 (v0.4.0 gallery) and [`05_ecosystem_data_to_plot/ecosystem_data_to_plot.ipynb`](05_ecosystem_data_to_plot/ecosystem_data_to_plot.ipynb) run with the standalone sibling packages directly.

## Skyborn Ecosystem

Each Skyborn package is independently installable without requiring the umbrella `skyborn` package.

| Package / Repo | PyPI (`pip install`) | Python Import | Core Role | Links |
| :--- | :--- | :--- | :--- | :--- |
| **`gribx`** | `gribx` | `import gribx` | Pure-Rust GRIB1/GRIB2 reader, writer & `xarray` backend | [GitHub](https://github.com/skyborn-org/gribx) · [Docs](https://gribx.readthedocs.io/en/latest/) |
| **`netcdf-rust`** | `netcdf-rust` | `import netcdfrust` | Pure-Rust NetCDF-3/4 (HDF5) reader, writer & `xarray` backend | [GitHub](https://github.com/skyborn-org/netcdf-rust) · [Docs](https://netcdf-rust.readthedocs.io/en/latest/) |
| **`regionmaskx`** | `regionmaskx` | `import regionmaskx` | Pure-Rust spatial masking, fractional overlap & zonal reductions | [GitHub](https://github.com/skyborn-org/regionmaskx) · [Docs](https://regionmaskx.readthedocs.io/en/latest/) |
| **`skyborn-plot`** | `skyborn-plot` | `import skybornplot` | Pure-Rust NCL-style vector, streamline, LIC, raster & contour plotting | [GitHub](https://github.com/skyborn-org/skyborn-plot) · [Docs](https://skyborn-plot.readthedocs.io/en/latest/) |
| **`skyborn-tutorials`** | — *(tutorials)* | `skyborn_tutorials` | Executed end-to-end notebooks & offline synthetic scientific workflows | [GitHub](https://github.com/skyborn-org/skyborn-tutorials) |

## Sample Data Layout & Offline Synthetic Mode

Every ERA5/GPCP NetCDF-backed tutorial notebook loads datasets through [`skyborn_tutorials.data.load_dataset`](skyborn_tutorials/data.py), which checks for local CF-compliant NetCDF files in `data/` at the repository root (referenced from each track folder as `../data/`):

- **Offline Synthetic Fallback (Default on Fresh Clone):** When `data/<filename>.nc` is not present on disk, `load_dataset` automatically generates a deterministic, CF-compliant synthetic `xarray.Dataset` matching the exact coordinates, units, and physical scales expected by each notebook, prints a clear `SYNTHETIC MODE` notice, stamps synthetic figures so they are never confused with real reanalysis outputs, and writes them to the gitignored `figures/synthetic/` subfolder so committed figures under `figures/` remain untouched. The six ERA5, GPCP, and CMIP6 ECS notebooks and all four standalone scripts run end to end with zero external downloads.
- **Real ERA5 & GPCP Reanalysis Data:** To reproduce the exact published figures from real archives, place the corresponding local NetCDF files into `data/` using the filenames below. `load_dataset` detects them automatically (opening via `netcdf-rust`), bypasses synthetic generation, and writes publication figures directly to `figures/` without any notebook edits:

- `data/era5_f480_moisture_flux_202001.nc` & `data/era5_f480_moisture_flux_202007.nc` — ERA5 `F480` (`960 × 1920`) vertically integrated moisture flux (`viwve`, `viwvn`, `wvdiv`)
- `data/era5_hgt500_mon_mean.nc` — ERA5 `1° × 1°` monthly 500 hPa geopotential (`z`)
- `data/era5_pl_2019_uvz.nc` & `data/era5_pl_2019_zonal_mean.nc` — ERA5 `0.5° × 0.5°` monthly `u, v, z` at `200 / 500 / 850 hPa` and zonal-mean meridional profiles
- `data/gpcp_precip_mon_mean.nc` — GPCP v2.3 monthly precipitation (`1979–2023`, `2.5° × 2.5°`)
- `02_trends_and_attribution/data/hot_model_ECS.xlsx` — CMIP6 Equilibrium Climate Sensitivity (`ECS150`), TCR screening flags, historical GMST (`1850–2014`), SSP projections (`SSP1-2.6` through `SSP5-8.5`), and IPCC AR6 assessed warming ranges (bundled for [`ecs_emergent_constraints_analysis.ipynb`](02_trends_and_attribution/ecs_emergent_constraints_analysis.ipynb))
- `02_trends_and_attribution/DATA/` *(external archive required for re-execution)* — Arctic Ocean CMIP5/CMIP6 chlorophyll, nitrate, and primary production NetCDF files plus WOA18 (`woa18_all_n00_01.nc`) and GLODAPv2 (`GLODAPv2.nitrate.nc`) observations used by [`Emergent_Constraints.ipynb`](02_trends_and_attribution/Emergent_Constraints.ipynb) (pre-computed outputs are embedded for offline browsing)

All notebooks already ship with full pre-computed outputs and embedded figures so you can browse them directly on GitHub or in JupyterLab without downloading large reanalysis archives first.
