# Skyborn Tutorials & Scientific Workflows

Curated notebooks and Python scripts demonstrating end-to-end atmospheric circulation diagnostics, non-parametric trend and attribution workflows, interpolation, and publication-grade plotting with the [**Skyborn**](https://github.com/skyborn-org) ecosystem.

## Tutorial Tracks

| Track | Folder | Topics Covered |
| :--- | :--- | :--- |
| **1. Circulation & Spherical Harmonics** | [`01_circulation_and_windspharm/`](01_circulation_and_windspharm/) | Helmholtz decomposition (`VectorWind`), streamfunction/velocity potential, Rossby wave sources, and `skyborn.plot` visualization |
| **2. Trends, Attribution & Causality** | [`02_trends_and_attribution/`](02_trends_and_attribution/) | Multidimensional Mann–Kendall & Theil–Sen trends, CMIP6 emergent constraints, optimal fingerprinting (`ROF`), and Liang–Kleeman causality |
| **3. Regridding & Gap Filling** | [`03_interpolation_and_gridfill/`](03_interpolation_and_gridfill/) | Poisson `gridfill` missing-data reconstruction, hybrid sigma-to-pressure interpolation, and spatial regridding |

## Quick Setup

```bash
pip install skyborn
# Optional Cartopy and Jupyter support for notebooks:
pip install cartopy jupyterlab
```

Or install standalone components directly:

```bash
pip install skyborn-plot    # import skybornplot
pip install skyborn-spharm  # import skybornspharm
```
