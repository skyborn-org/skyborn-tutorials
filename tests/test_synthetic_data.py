"""Unit tests for deterministic offline synthetic datasets and local-file override."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import xarray as xr

import skyborn_tutorials
from skyborn_tutorials.data import (
    SYNTHETIC_DATASETS,
    _gaussian_latitudes_and_wts_n2s,
    is_synthetic,
    load_dataset,
    resolve_figure_dir,
)


@pytest.mark.parametrize("filename", sorted(SYNTHETIC_DATASETS))
def test_synthetic_fallback_is_deterministic_and_cf_compliant(
    tmp_path: Path, filename: str, capsys: pytest.CaptureFixture[str]
) -> None:
    ds1 = load_dataset(filename, data_dir=tmp_path)
    captured = capsys.readouterr().out
    assert "SYNTHETIC MODE" in captured
    assert filename in captured
    assert is_synthetic(ds1)
    assert ds1.attrs.get("Conventions") == "CF-1.8"

    ds2 = load_dataset(filename, data_dir=tmp_path)
    xr.testing.assert_identical(ds1, ds2)


def test_era5_hgt500_schema(tmp_path: Path) -> None:
    ds = load_dataset("era5_hgt500_mon_mean.nc", data_dir=tmp_path)
    assert "z" in ds
    assert ds["z"].dims == ("time", "latitude", "longitude")
    assert ds["z"].shape == (12, 181, 360)
    assert ds["z"].attrs["units"] == "m**2 s**-2"
    assert float(ds["latitude"][0]) == pytest.approx(90.0)
    assert float(ds["latitude"][-1]) == pytest.approx(-90.0)
    z_jan = ds["z"].sel(time="2020-01-01") / 9.80665
    assert 4800.0 < float(z_jan.min()) < 5400.0
    assert 5600.0 < float(z_jan.max()) < 6100.0


def test_gaussian_latitudes_and_wts_consistency() -> None:
    lats, wts = _gaussian_latitudes_and_wts_n2s(960)
    assert lats.shape == (960,)
    assert wts.shape == (960,)
    assert np.all(np.diff(lats) < 0)
    assert float(lats[0]) > 89.5
    assert float(lats[-1]) < -89.5
    assert np.all(wts > 0)
    np.testing.assert_allclose(wts, wts[::-1], rtol=1e-12, atol=1e-14)
    assert float(wts.sum()) == pytest.approx(2.0, rel=1e-12)


@pytest.mark.parametrize(
    "filename",
    [
        "era5_f480_moisture_flux_202001.nc",
        "era5_f480_moisture_flux_202007.nc",
    ],
)
def test_era5_f480_schema(tmp_path: Path, filename: str) -> None:
    ds = load_dataset(filename, data_dir=tmp_path)
    for var in ("viwve", "viwvn", "wvdiv"):
        assert var in ds
        assert ds[var].dims == ("time", "latitude", "longitude")
        assert ds[var].shape == (1, 960, 1920)
    assert float(ds["latitude"][0]) > 89.5
    assert float(ds["latitude"][-1]) < -89.5
    ivt_max = float(np.hypot(ds["viwve"].isel(time=0), ds["viwvn"].isel(time=0)).max())
    assert 300.0 < ivt_max < 1500.0
    _, g_wts = _gaussian_latitudes_and_wts_n2s(960)
    global_mean_wvdiv = float(
        np.average(ds["wvdiv"].isel(time=0).mean("longitude").values, weights=g_wts)
    )
    assert abs(global_mean_wvdiv) < 1e-8


def test_era5_pl_2019_uvz_schema(tmp_path: Path) -> None:
    ds = load_dataset("era5_pl_2019_uvz.nc", data_dir=tmp_path)
    for var in ("u", "v", "z"):
        assert var in ds
        assert ds[var].dims == ("time", "level", "latitude", "longitude")
        assert ds[var].shape == (12, 3, 361, 720)
    np.testing.assert_allclose(ds["level"].values, [200.0, 500.0, 850.0])
    assert float(ds["latitude"][0]) == pytest.approx(90.0)
    assert float(ds["latitude"][-1]) == pytest.approx(-90.0)
    u200_max = float(ds["u"].sel(level=200).isel(time=0).max())
    assert 40.0 < u200_max < 95.0


def test_era5_pl_2019_zonal_mean_schema(tmp_path: Path) -> None:
    ds = load_dataset("era5_pl_2019_zonal_mean.nc", data_dir=tmp_path)
    for var in ("u", "v", "z"):
        assert var in ds
        assert ds[var].dims == ("time", "level", "latitude")
        assert ds[var].shape == (12, 37, 181)
    assert np.all(np.diff(ds["level"].values) > 0)
    assert float(ds["level"][0]) == pytest.approx(1.0)
    assert float(ds["level"][-1]) == pytest.approx(1000.0)


def test_gpcp_precip_schema(tmp_path: Path) -> None:
    ds = load_dataset("gpcp_precip_mon_mean.nc", data_dir=tmp_path)
    assert "precip" in ds
    assert ds["precip"].dims == ("time", "lat", "lon")
    assert ds["precip"].shape == (540, 72, 144)
    assert ds["precip"].attrs["units"] == "mm/day"
    assert np.all(np.diff(ds["lat"].values) > 0)
    assert float(ds["precip"].min()) >= 0.0
    assert float(ds["precip"].max()) > 5.0


def test_local_netcdf_file_bypasses_synthetic_mode(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SKYBORN_TUTORIALS_SYNTHETIC", raising=False)
    local_ds = xr.Dataset(
        {
            "precip": (
                ("time", "lat", "lon"),
                np.full((2, 2, 2), 42.0, dtype=np.float32),
            )
        },
        coords={"time": [0, 1], "lat": [-1.0, 1.0], "lon": [0.0, 1.0]},
        attrs={"source": "local-test-archive"},
    )
    target = tmp_path / "gpcp_precip_mon_mean.nc"
    local_ds.to_netcdf(target, engine="scipy")

    loaded = load_dataset("gpcp_precip_mon_mean.nc", data_dir=tmp_path)
    try:
        captured = capsys.readouterr().out
        assert "Loaded local dataset" in captured
        assert not is_synthetic(loaded)
        assert loaded.attrs.get("source") == "local-test-archive"
        np.testing.assert_allclose(loaded["precip"].values, 42.0)
    finally:
        loaded.close()


def test_env_var_forces_synthetic_mode(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local_ds = xr.Dataset(
        {
            "precip": (
                ("time", "lat", "lon"),
                np.full((2, 2, 2), 42.0, dtype=np.float32),
            )
        },
        coords={"time": [0, 1], "lat": [-1.0, 1.0], "lon": [0.0, 1.0]},
        attrs={"source": "local-test-archive"},
    )
    target = tmp_path / "gpcp_precip_mon_mean.nc"
    local_ds.to_netcdf(target, engine="scipy")

    monkeypatch.setenv("SKYBORN_TUTORIALS_SYNTHETIC", "1")
    loaded = load_dataset("gpcp_precip_mon_mean.nc", data_dir=tmp_path)
    captured = capsys.readouterr().out
    assert "SYNTHETIC MODE" in captured
    assert is_synthetic(loaded)
    assert loaded["precip"].shape == (540, 72, 144)


def test_unknown_dataset_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="no synthetic generator"):
        load_dataset("does_not_exist.nc", data_dir=tmp_path)


def test_resolve_figure_dir_routes_synthetic_real_and_mixed(tmp_path: Path) -> None:
    synthetic_ds = load_dataset("gpcp_precip_mon_mean.nc", data_dir=tmp_path)
    real_ds = xr.Dataset(
        {"precip": (("lat", "lon"), np.ones((2, 2), dtype=np.float32))},
        attrs={"source": "local-test-archive"},
    )
    real_ds_2 = xr.Dataset(
        {"u": (("lat", "lon"), np.zeros((2, 2), dtype=np.float32))},
        attrs={"source": "local-era5"},
    )

    assert skyborn_tutorials.resolve_figure_dir is resolve_figure_dir
    assert resolve_figure_dir(synthetic_ds) == Path("figures") / "synthetic"
    assert resolve_figure_dir(real_ds) == Path("figures")
    assert resolve_figure_dir(real_ds, real_ds_2) == Path("figures")
    assert resolve_figure_dir(real_ds, synthetic_ds) == Path("figures") / "synthetic"
    assert resolve_figure_dir(synthetic_ds, real_ds) == Path("figures") / "synthetic"
    assert resolve_figure_dir() == Path("figures")

    custom_base = tmp_path / "custom_figs"
    assert resolve_figure_dir(synthetic_ds, base_dir=custom_base) == (
        custom_base / "synthetic"
    )
    assert resolve_figure_dir(real_ds, base_dir=str(custom_base)) == custom_base
    assert not custom_base.exists()
