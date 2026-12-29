"""Deterministic CF-compliant synthetic dataset generators and unified loader.

Provides transparent fallback datasets matching the six ERA5 and GPCP NetCDF
schemas documented in ``README.md`` so every tutorial notebook runs offline out
of the box, while automatically loading real local files from ``data/`` when
present on disk.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

import numpy as np
import pandas as pd
import pooch
import xarray as xr

G_STANDARD = 9.80665
EARTH_RADIUS_M = 6.3712e6

ERA5_37_LEVELS_HPA = np.array(
    [
        1.0,
        2.0,
        3.0,
        5.0,
        7.0,
        10.0,
        20.0,
        30.0,
        50.0,
        70.0,
        100.0,
        125.0,
        150.0,
        175.0,
        200.0,
        225.0,
        250.0,
        300.0,
        350.0,
        400.0,
        450.0,
        500.0,
        550.0,
        600.0,
        650.0,
        700.0,
        750.0,
        775.0,
        800.0,
        825.0,
        850.0,
        875.0,
        900.0,
        925.0,
        950.0,
        975.0,
        1000.0,
    ],
    dtype=np.float64,
)

_SYNTHETIC_SOURCE_ATTR = (
    "Synthetic CF-compliant fallback dataset (not real ERA5/GPCP reanalysis)"
)


def _gaussian_latitudes_and_wts_n2s(nlat: int) -> tuple[np.ndarray, np.ndarray]:
    """Return exact Gaussian latitudes (deg, N->S) and quadrature weights."""
    try:
        from skyborn.spharm import gaussian_lats_wts

        lats, wts = gaussian_lats_wts(nlat)
        return np.asarray(lats, dtype=np.float64), np.asarray(wts, dtype=np.float64)
    except ImportError:
        roots, wts = np.polynomial.legendre.leggauss(nlat)
        return (
            np.rad2deg(np.arcsin(roots))[::-1].astype(np.float64),
            np.asarray(wts[::-1], dtype=np.float64),
        )


def _cf_lat_attrs() -> dict[str, str]:
    return {
        "standard_name": "latitude",
        "long_name": "latitude",
        "units": "degrees_north",
        "axis": "Y",
    }


def _cf_lon_attrs() -> dict[str, str]:
    return {
        "standard_name": "longitude",
        "long_name": "longitude",
        "units": "degrees_east",
        "axis": "X",
    }


def _cf_level_attrs() -> dict[str, str]:
    return {
        "standard_name": "air_pressure",
        "long_name": "pressure_level",
        "units": "hPa",
        "positive": "down",
        "axis": "Z",
    }


def build_era5_hgt500_mon_mean() -> xr.Dataset:
    """Build synthetic ERA5 1 deg x 1 deg monthly 500 hPa geopotential (2020)."""
    rng = np.random.default_rng(20200500)
    time = pd.date_range("2020-01-01", "2020-12-01", freq="MS")
    lat = np.linspace(90.0, -90.0, 181, dtype=np.float64)
    lon = np.arange(0.0, 360.0, 1.0, dtype=np.float64)

    lat_rad = np.deg2rad(lat)[:, None]
    lon_rad = np.deg2rad(lon)[None, :]
    cos_lat = np.cos(lat_rad)
    sin_lat = np.sin(lat_rad)

    z_height_m = np.empty((len(time), len(lat), len(lon)), dtype=np.float64)

    # Precompute synoptic eddy basis (wavenumbers 12..24) so Full - T10 has realistic eddies
    eddy_base = np.zeros((len(lat), len(lon)), dtype=np.float64)
    midlat_env = np.exp(-(((np.abs(lat)[:, None] - 46.0) / 14.0) ** 2))
    for k in (12, 15, 18, 22):
        phase_lon = rng.uniform(0.0, 2.0 * np.pi)
        phase_lat = rng.uniform(0.0, 2.0 * np.pi)
        amp = 24.0 * (12.0 / k) ** 0.8
        eddy_base += (
            amp
            * midlat_env
            * np.cos(k * lon_rad + phase_lon)
            * np.cos(3.0 * lat_rad + phase_lat)
        )

    for m in range(len(time)):
        season = np.cos(2.0 * np.pi * m / 12.0)  # +1 in Jan, -1 in Jul
        # Meridional gradient: ~5880 m in tropics, ~5020 m at winter pole, ~5400 m at summer pole
        zonal_base = (
            5460.0
            + 420.0 * np.cos(2.0 * lat_rad)
            - 190.0 * season * sin_lat
            + 30.0 * (cos_lat**2)
        )
        # Planetary waves (m = 1, 2, 3) peaking in midlatitudes
        planet = (
            midlat_env
            * (
                75.0 * np.cos(lon_rad - 1.1 + 0.3 * m)
                + 65.0 * np.cos(2.0 * lon_rad + 0.5 - 0.2 * m)
                + 45.0 * np.cos(3.0 * lon_rad - 0.8 + 0.4 * m)
            )
            * (1.0 + 0.25 * season * np.sign(lat[:, None]))
        )
        synoptic = np.roll(eddy_base, shift=m * 11, axis=1) + (
            rng.normal(0.0, 6.0, size=(len(lat), len(lon))) * (cos_lat**2)
        )
        z_height_m[m] = zonal_base + planet + synoptic

    z_geopot = (z_height_m * G_STANDARD).astype(np.float32)

    return xr.Dataset(
        data_vars={
            "z": (
                ("time", "latitude", "longitude"),
                z_geopot,
                {
                    "standard_name": "geopotential",
                    "long_name": "Geopotential",
                    "units": "m**2 s**-2",
                },
            )
        },
        coords={
            "time": ("time", time),
            "latitude": ("latitude", lat, _cf_lat_attrs()),
            "longitude": ("longitude", lon, _cf_lon_attrs()),
        },
        attrs={
            "Conventions": "CF-1.8",
            "title": "Synthetic ERA5 500 hPa Monthly Geopotential (1 deg x 1 deg)",
            "source": _SYNTHETIC_SOURCE_ATTR,
            "skyborn_data_source": "synthetic",
        },
    )


def _build_era5_f480_moisture_flux(month: int) -> xr.Dataset:
    """Build synthetic ERA5 F480 (960 x 1920) moisture flux and divergence."""
    rng = np.random.default_rng(202000 + month)
    nlat, nlon = 960, 1920
    lat, g_wts = _gaussian_latitudes_and_wts_n2s(nlat)
    lon = np.linspace(0.0, 360.0, nlon, endpoint=False, dtype=np.float64)
    time = pd.date_range(f"2020-{month:02d}-01", periods=1, freq="MS")

    lat_rad = np.deg2rad(lat)[:, None]
    lon_rad = np.deg2rad(lon)[None, :]
    cos_lat = np.cos(lat_rad)

    is_jan = month == 1
    itcz_lat = -5.0 if is_jan else 9.0
    nh_storm_amp = 420.0 if is_jan else 220.0
    sh_storm_amp = 240.0 if is_jan else 380.0

    # Trade-wind westward tropical transport + mid-latitude westerly storm tracks
    viwve = (
        -290.0 * np.exp(-(((lat[:, None] - itcz_lat) / 11.0) ** 2))
        + nh_storm_amp
        * np.exp(-(((lat[:, None] - 36.0) / 10.0) ** 2))
        * (0.65 + 0.35 * np.cos(2.0 * lon_rad - 2.6))
        + sh_storm_amp
        * np.exp(-(((lat[:, None] + 42.0) / 11.0) ** 2))
        * (0.70 + 0.30 * np.cos(3.0 * lon_rad + 0.7))
    )

    # Atmospheric river filaments (sharp poleward-eastward plumes)
    ar1_lat = (
        (26.0 + 14.0 * np.sin(lon_rad - 2.2))
        if is_jan
        else (18.0 + 12.0 * np.sin(lon_rad - 1.5))
    )
    ar1_lon_env = np.exp(-(((lon[None, :] - (185.0 if is_jan else 115.0)) / 38.0) ** 2))
    ar1 = 460.0 * ar1_lon_env * np.exp(-(((lat[:, None] - ar1_lat) / 4.2) ** 2))

    ar2_lat = 34.0 + 10.0 * np.sin(lon_rad - 5.2)
    ar2_lon_env = np.exp(-(((lon[None, :] - 315.0) / 28.0) ** 2))
    ar2 = (
        (380.0 if is_jan else 260.0)
        * ar2_lon_env
        * np.exp(-(((lat[:, None] - ar2_lat) / 4.0) ** 2))
    )

    viwve = viwve + 0.85 * (ar1 + ar2)
    viwvn = (
        0.52 * (ar1 + ar2)
        + 120.0
        * np.exp(-(((lat[:, None] - 32.0) / 15.0) ** 2))
        * np.sin(3.0 * lon_rad - 0.9)
        - 100.0
        * np.exp(-(((lat[:, None] + 35.0) / 15.0) ** 2))
        * np.sin(4.0 * lon_rad + 0.5)
    )

    # Add multi-scale red-spectrum perturbations via 2D FFT so power_n(n=1..479)
    # exhibits a realistic enstrophy/mesoscale spectral cascade.
    ky = np.fft.fftfreq(nlat, d=1.0 / nlat)[:, None]
    kx = np.fft.rfftfreq(nlon, d=1.0 / nlon)[None, :]
    k_mag = np.hypot(ky, kx)
    k_safe = np.maximum(k_mag, 1.0)
    # Smooth power-law roll-off (~k^-1.5 amplitude -> ~n^-3 power)
    spectral_filter = (k_safe ** (-1.55)) * np.exp(-((k_mag / 380.0) ** 2))
    spectral_filter[0, 0] = 0.0

    def _red_noise(scale: float) -> np.ndarray:
        white = rng.standard_normal((nlat, nlon))
        spec = np.fft.rfft2(white) * spectral_filter
        field = np.fft.irfft2(spec, s=(nlat, nlon))
        field /= np.std(field) + 1e-12
        return field * scale * (cos_lat**0.75)

    viwve = (viwve + _red_noise(65.0)) * np.clip(cos_lat * 1.4, 0.0, 1.0)
    viwvn = (viwvn + _red_noise(48.0)) * np.clip(cos_lat * 1.4, 0.0, 1.0)

    # Moisture divergence in kg m^-2 s^-1 (~ +/- 8 mm/day -> +/- 9.2e-5 kg m^-2 s^-1)
    wvdiv_mm_day = (
        -6.2
        * np.exp(-(((lat[:, None] - itcz_lat) / 6.5) ** 2))
        * (0.7 + 0.3 * np.cos(lon_rad - 2.4))
        + 3.8 * np.exp(-(((lat[:, None] - (itcz_lat + 22.0)) / 9.0) ** 2))
        + 3.5 * np.exp(-(((lat[:, None] - (itcz_lat - 22.0)) / 9.0) ** 2))
        - 4.5 * np.exp(-(((lat[:, None] - 38.0) / 7.0) ** 2)) * np.sin(3.0 * lon_rad)
        + _red_noise(2.2)
    ) * cos_lat
    # Enforce near-zero area-weighted global mean (physical mass conservation)
    wvdiv_mm_day = wvdiv_mm_day - np.average(wvdiv_mm_day.mean(axis=1), weights=g_wts)
    wvdiv = (wvdiv_mm_day / 86400.0).astype(np.float32)

    return xr.Dataset(
        data_vars={
            "viwve": (
                ("time", "latitude", "longitude"),
                viwve[None, :, :].astype(np.float32),
                {
                    "long_name": "Vertical integral of eastward water vapour flux",
                    "units": "kg m**-1 s**-1",
                },
            ),
            "viwvn": (
                ("time", "latitude", "longitude"),
                viwvn[None, :, :].astype(np.float32),
                {
                    "long_name": "Vertical integral of northward water vapour flux",
                    "units": "kg m**-1 s**-1",
                },
            ),
            "wvdiv": (
                ("time", "latitude", "longitude"),
                wvdiv[None, :, :],
                {
                    "long_name": "Vertical integral of divergence of moisture flux",
                    "units": "kg m**-2 s**-1",
                },
            ),
        },
        coords={
            "time": ("time", time),
            "latitude": ("latitude", lat, _cf_lat_attrs()),
            "longitude": ("longitude", lon, _cf_lon_attrs()),
        },
        attrs={
            "Conventions": "CF-1.8",
            "title": f"Synthetic ERA5 F480 Moisture Flux (2020-{month:02d})",
            "source": _SYNTHETIC_SOURCE_ATTR,
            "skyborn_data_source": "synthetic",
        },
    )


def build_era5_f480_moisture_flux_202001() -> xr.Dataset:
    """Build synthetic ERA5 F480 moisture flux for January 2020."""
    return _build_era5_f480_moisture_flux(month=1)


def build_era5_f480_moisture_flux_202007() -> xr.Dataset:
    """Build synthetic ERA5 F480 moisture flux for July 2020."""
    return _build_era5_f480_moisture_flux(month=7)


def build_era5_pl_2019_uvz() -> xr.Dataset:
    """Build synthetic ERA5 0.5 deg x 0.5 deg monthly u, v, z at 200/500/850 hPa (2019)."""
    rng = np.random.default_rng(20190200)
    time = pd.date_range("2019-01-01", "2019-12-01", freq="MS")
    levels = np.array([200.0, 500.0, 850.0], dtype=np.float64)
    lat = np.linspace(90.0, -90.0, 361, dtype=np.float64)
    lon = np.arange(0.0, 360.0, 0.5, dtype=np.float64)

    lat_rad = np.deg2rad(lat)[:, None]
    lon_rad = np.deg2rad(lon)[None, :]
    cos_lat = np.cos(lat_rad)
    sin_lat = np.sin(lat_rad)
    pole_taper = np.clip(cos_lat * 1.15, 0.0, 1.0)

    shape = (len(time), len(levels), len(lat), len(lon))
    u = np.empty(shape, dtype=np.float32)
    v = np.empty(shape, dtype=np.float32)
    z = np.empty(shape, dtype=np.float32)

    # Precompute small smooth synoptic perturbation
    smooth_noise_u = (
        np.cos(5.0 * lon_rad + 0.4) * np.sin(4.0 * lat_rad)
        + 0.6 * np.sin(7.0 * lon_rad - 1.1) * np.cos(5.0 * lat_rad)
    ) * (cos_lat**2)
    smooth_noise_v = (
        np.sin(5.0 * lon_rad - 0.3) * np.cos(4.0 * lat_rad)
        + 0.6 * np.cos(7.0 * lon_rad + 0.8) * np.sin(5.0 * lat_rad)
    ) * (cos_lat**2)

    # Geographic envelopes for East Asian jet, Somali monsoon jet, North Atlantic storm track
    ea_jet_lon = np.exp(-(((lon[None, :] - 142.0) / 38.0) ** 2))
    na_jet_lon = np.exp(-(((lon[None, :] - 305.0) / 32.0) ** 2))
    somali_env = np.exp(-(((lon[None, :] - 58.0) / 22.0) ** 2)) * np.exp(
        -(((lat[:, None] - 10.0) / 10.0) ** 2)
    )
    wpac_div_env = np.exp(-(((lon[None, :] - 145.0) / 35.0) ** 2))

    for m in range(len(time)):
        season = np.cos(2.0 * np.pi * m / 12.0)  # +1 in Jan, -1 in Jul
        summer_nh = 0.5 * (1.0 - season)  # 0 in Jan, 1 in Jul
        winter_nh = 0.5 * (1.0 + season)  # 1 in Jan, 0 in Jul

        # --- 200 hPa (index 0): Subtropical jets + Rossby waves + tropical divergent outflow ---
        nh_jet_lat = 31.0 + 11.0 * summer_nh
        sh_jet_lat = -33.0 - 8.0 * winter_nh
        nh_jet_amp = 42.0 * winter_nh + 18.0 * summer_nh
        sh_jet_amp = 28.0 * winter_nh + 44.0 * summer_nh

        u200 = (
            nh_jet_amp
            * np.exp(-(((lat[:, None] - nh_jet_lat) / 11.5) ** 2))
            * (1.0 + 0.55 * ea_jet_lon * winter_nh + 0.35 * na_jet_lon * winter_nh)
            + sh_jet_amp
            * np.exp(-(((lat[:, None] - sh_jet_lat) / 12.5) ** 2))
            * (1.0 + 0.22 * np.cos(lon_rad - 1.8))
            - 10.0 * np.exp(-(((lat[:, None] + 4.0 * season) / 12.0) ** 2))
            + 6.5
            * np.exp(-(((np.abs(lat)[:, None] - 40.0) / 16.0) ** 2))
            * np.cos(3.0 * lon_rad - 0.5 + 0.4 * m)
            + 2.5 * smooth_noise_u
        ) * pole_taper

        # Rotational Rossby wave v + tropical divergent outflow around Maritime Continent
        v200_rot = (
            12.0
            * np.exp(-(((lat[:, None] - nh_jet_lat) / 13.0) ** 2))
            * np.sin(3.0 * lon_rad - 0.7 + 0.4 * m)
            + 9.0
            * np.exp(-(((lat[:, None] - sh_jet_lat) / 14.0) ** 2))
            * np.sin(4.0 * lon_rad + 0.6 - 0.3 * m)
            + 2.0 * smooth_noise_v
        )
        # Upper-level divergent outflow (northward north of equator, southward south)
        v200_div = (
            4.5
            * wpac_div_env
            * np.sin(np.deg2rad(2.5 * (lat[:, None] + 5.0 * season)))
            * np.exp(-(((lat[:, None] + 5.0 * season) / 28.0) ** 2))
        )
        v200 = (v200_rot + v200_div) * pole_taper

        # --- 500 hPa (index 1): Mid-tropospheric westerlies ---
        u500 = 0.55 * u200
        v500 = 0.55 * v200_rot * pole_taper

        # --- 850 hPa (index 2): Trades, winter monsoons, July Somali/Asian monsoon ---
        u850 = (
            -9.5 * np.exp(-(((lat[:, None] - 14.0) / 10.0) ** 2))
            - 9.0 * np.exp(-(((lat[:, None] + 15.0) / 10.0) ** 2))
            + 12.0
            * np.exp(-(((lat[:, None] - 48.0) / 11.0) ** 2))
            * (0.85 + 0.55 * na_jet_lon * winter_nh)
            + 13.5 * np.exp(-(((lat[:, None] + 50.0) / 11.0) ** 2))
            + 16.5 * summer_nh * somali_env
            + 5.0
            * winter_nh
            * ea_jet_lon
            * np.exp(-(((lat[:, None] - 34.0) / 10.0) ** 2))
            + 1.2 * smooth_noise_u
        ) * pole_taper

        v850 = (
            -7.5
            * winter_nh
            * ea_jet_lon
            * np.exp(-(((lat[:, None] - 28.0) / 12.0) ** 2))
            + 6.5
            * winter_nh
            * na_jet_lon
            * np.exp(-(((lat[:, None] - 45.0) / 11.0) ** 2))
            + 13.0 * summer_nh * somali_env
            + 3.5 * np.sin(3.0 * lon_rad + 0.2 * m) * np.cos(2.0 * lat_rad)
            - 2.2
            * wpac_div_env
            * np.sin(np.deg2rad(2.5 * (lat[:, None] + 5.0 * season)))
            * np.exp(-(((lat[:, None] + 5.0 * season) / 24.0) ** 2))
            + 0.8 * smooth_noise_v
        ) * pole_taper

        # Geopotential z at 200, 500, 850 hPa
        z200 = (
            11850.0 + 620.0 * np.cos(2.0 * lat_rad) - 240.0 * season * sin_lat
        ) * G_STANDARD
        z500 = (
            5460.0 + 420.0 * np.cos(2.0 * lat_rad) - 185.0 * season * sin_lat
        ) * G_STANDARD
        z850 = (
            1440.0 + 110.0 * np.cos(2.0 * lat_rad) - 55.0 * season * sin_lat
        ) * G_STANDARD

        u[m, 0] = u200
        u[m, 1] = u500
        u[m, 2] = u850
        v[m, 0] = v200
        v[m, 1] = v500
        v[m, 2] = v850
        z[m, 0] = z200 + rng.normal(0.0, 20.0, size=(len(lat), len(lon)))
        z[m, 1] = z500 + rng.normal(0.0, 15.0, size=(len(lat), len(lon)))
        z[m, 2] = z850 + rng.normal(0.0, 10.0, size=(len(lat), len(lon)))

    return xr.Dataset(
        data_vars={
            "u": (
                ("time", "level", "latitude", "longitude"),
                u,
                {
                    "standard_name": "eastward_wind",
                    "long_name": "U component of wind",
                    "units": "m s**-1",
                },
            ),
            "v": (
                ("time", "level", "latitude", "longitude"),
                v,
                {
                    "standard_name": "northward_wind",
                    "long_name": "V component of wind",
                    "units": "m s**-1",
                },
            ),
            "z": (
                ("time", "level", "latitude", "longitude"),
                z,
                {
                    "standard_name": "geopotential",
                    "long_name": "Geopotential",
                    "units": "m**2 s**-2",
                },
            ),
        },
        coords={
            "time": ("time", time),
            "level": ("level", levels, _cf_level_attrs()),
            "latitude": ("latitude", lat, _cf_lat_attrs()),
            "longitude": ("longitude", lon, _cf_lon_attrs()),
        },
        attrs={
            "Conventions": "CF-1.8",
            "title": "Synthetic ERA5 Monthly Pressure-Level Winds & Geopotential (2019, 0.5 deg)",
            "source": _SYNTHETIC_SOURCE_ATTR,
            "skyborn_data_source": "synthetic",
        },
    )


def build_era5_pl_2019_zonal_mean() -> xr.Dataset:
    """Build synthetic ERA5 37-level zonal-mean u, v, z profiles (2019).

    Constructs zonal-mean meridional wind ``v(time, level, latitude)`` from the
    vertical derivative of an analytic Hadley/Ferrel mass streamfunction so that
    cumulative pressure integration from 1 hPa to 1000 hPa reproduces closed
    overturning cells of realistic magnitude (~15-20 x 10^10 kg s^-1).
    """
    time = pd.date_range("2019-01-01", "2019-12-01", freq="MS")
    levels = ERA5_37_LEVELS_HPA.copy()
    lat = np.linspace(90.0, -90.0, 181, dtype=np.float64)

    p_pa = levels * 100.0
    p_norm = np.clip(
        (levels - 100.0) / 900.0, 0.0, 1.0
    )  # 0 at <=100 hPa, 1 at 1000 hPa
    vert_profile = (
        np.sin(np.pi * p_norm) ** 1.15
    )  # peaks near 500-550 hPa, 0 at 100 & 1000 hPa
    cos_lat = np.cos(np.deg2rad(lat))
    safe_cos = np.where(np.abs(cos_lat) > 0.05, cos_lat, np.nan)

    u_zm = np.empty((len(time), len(levels), len(lat)), dtype=np.float32)
    v_zm = np.empty((len(time), len(levels), len(lat)), dtype=np.float32)
    z_zm = np.empty((len(time), len(levels), len(lat)), dtype=np.float32)

    for m in range(len(time)):
        season = np.cos(2.0 * np.pi * m / 12.0)  # +1 in Jan (DJF), -1 in Jul (JJA)

        # Target meridional mass streamfunction (10^10 kg s^-1 -> kg s^-1)
        # In DJF (season ~ +1): strong cross-equatorial winter Hadley cell (+19e10)
        # centered near 10N, weaker summer Hadley cell (-7e10) near 20S, plus Ferrel cells.
        hadley_nh = (11.5 + 8.5 * season) * np.exp(
            -(((lat - (10.0 - 4.0 * season)) / 14.0) ** 2)
        )
        hadley_sh = (-11.5 + 6.5 * season) * np.exp(
            -(((lat + (10.0 + 4.0 * season)) / 14.0) ** 2)
        )
        ferrel_nh = -5.5 * np.exp(-(((lat - 46.0) / 11.0) ** 2))
        ferrel_sh = 5.5 * np.exp(-(((lat + 46.0) / 11.0) ** 2))

        msf_target = (
            (hadley_nh + hadley_sh + ferrel_nh + ferrel_sh)[None, :]
            * vert_profile[:, None]
            * 1e10
        )

        # Differentiate MSF w.r.t. pressure: d(MSF)/dp = (2*pi*a*cos(lat)/g) * v
        dmsf_dp = np.gradient(msf_target, p_pa, axis=0)
        factor = (2.0 * np.pi * EARTH_RADIUS_M * safe_cos[None, :]) / G_STANDARD
        v_prof = np.nan_to_num(dmsf_dp / factor, nan=0.0)
        v_prof[:, np.abs(lat) > 85.0] = 0.0

        # Zonal-mean zonal wind (subtropical jets at 200 hPa)
        jet_vert = np.exp(-(((np.log(levels / 200.0)) / 0.75) ** 2))[:, None]
        u_prof = (
            (32.0 + 14.0 * season) * np.exp(-(((lat - 32.0) / 12.0) ** 2))[None, :]
            + (32.0 - 12.0 * season) * np.exp(-(((lat + 35.0) / 12.0) ** 2))[None, :]
            - 8.0 * np.exp(-((lat / 14.0) ** 2))[None, :]
        ) * jet_vert

        # Standard hypsometric height approximation (m -> m^2 s^-2)
        z_prof = (
            (7200.0 * np.log(1013.25 / levels))[:, None]
            + 250.0 * np.cos(2.0 * np.deg2rad(lat))[None, :]
        ) * G_STANDARD

        u_zm[m] = u_prof
        v_zm[m] = v_prof
        z_zm[m] = z_prof

    return xr.Dataset(
        data_vars={
            "u": (
                ("time", "level", "latitude"),
                u_zm,
                {
                    "standard_name": "eastward_wind",
                    "long_name": "Zonal-mean U component of wind",
                    "units": "m s**-1",
                },
            ),
            "v": (
                ("time", "level", "latitude"),
                v_zm,
                {
                    "standard_name": "northward_wind",
                    "long_name": "Zonal-mean V component of wind",
                    "units": "m s**-1",
                },
            ),
            "z": (
                ("time", "level", "latitude"),
                z_zm,
                {
                    "standard_name": "geopotential",
                    "long_name": "Zonal-mean Geopotential",
                    "units": "m**2 s**-2",
                },
            ),
        },
        coords={
            "time": ("time", time),
            "level": ("level", levels, _cf_level_attrs()),
            "latitude": ("latitude", lat, _cf_lat_attrs()),
        },
        attrs={
            "Conventions": "CF-1.8",
            "title": "Synthetic ERA5 37-Level Zonal-Mean Profiles (2019)",
            "source": _SYNTHETIC_SOURCE_ATTR,
            "skyborn_data_source": "synthetic",
        },
    )


def build_gpcp_precip_mon_mean() -> xr.Dataset:
    """Build synthetic GPCP v2.3 monthly precipitation (1979-2023, 2.5 deg x 2.5 deg)."""
    rng = np.random.default_rng(19792023)
    time = pd.date_range("1979-01-01", "2023-12-01", freq="MS")
    lat = np.arange(-88.75, 90.0, 2.5, dtype=np.float64)  # 72 ascending
    lon = np.arange(1.25, 360.0, 2.5, dtype=np.float64)  # 144

    lat2d = lat[:, None]
    lon2d = lon[None, :]
    lon_rad = np.deg2rad(lon2d)

    # Climatological mean precipitation (mm/day):
    # Wet ITCZ + Maritime Continent warm pool + midlatitude storm tracks, dry subtropics/poles
    warm_pool = np.exp(-(((lon2d - 135.0) / 42.0) ** 2)) * np.exp(
        -(((lat2d - 0.0) / 14.0) ** 2)
    )
    amazon_africa = 0.75 * np.exp(-(((lon2d - 300.0) / 22.0) ** 2)) * np.exp(
        -(((lat2d + 4.0) / 12.0) ** 2)
    ) + 0.65 * np.exp(-(((lon2d - 24.0) / 20.0) ** 2)) * np.exp(
        -(((lat2d - 1.0) / 11.0) ** 2)
    )
    storm_tracks = 2.6 * np.exp(-(((lat2d - 46.0) / 11.0) ** 2)) * (
        0.75 + 0.25 * np.cos(2.0 * lon_rad - 2.6)
    ) + 2.4 * np.exp(-(((lat2d + 48.0) / 11.0) ** 2))
    subtrop_dry = 1.0 - 0.55 * (
        np.exp(-(((lat2d - 24.0) / 9.0) ** 2)) + np.exp(-(((lat2d + 24.0) / 9.0) ** 2))
    )
    clim_base = (
        0.45
        + 5.2 * np.exp(-(((lat2d - 3.0) / 10.5) ** 2))
        + 4.5 * warm_pool
        + 3.5 * amazon_africa
        + storm_tracks
    ) * subtrop_dry

    # Spatially structured decadal trend (mm/day per decade): wet-get-wetter ITCZ /
    # Maritime Continent & high latitudes, drying subtropics & eastern Pacific
    trend_per_decade = (
        0.34 * warm_pool
        + 0.28 * np.exp(-(((lat2d - 4.0) / 7.5) ** 2)) * np.cos(lon_rad - 2.3)
        - 0.24
        * np.exp(-(((lon2d - 225.0) / 38.0) ** 2))
        * np.exp(-(((lat2d - 16.0) / 12.0) ** 2))
        - 0.20
        * np.exp(-(((lon2d - 245.0) / 35.0) ** 2))
        * np.exp(-(((lat2d + 18.0) / 11.0) ** 2))
        + 0.16 * np.exp(-(((lat2d - 58.0) / 12.0) ** 2))
    )

    n_months = len(time)
    months = np.arange(n_months, dtype=np.float64)
    years_elapsed = (months - n_months / 2.0) / 12.0
    decades_elapsed = years_elapsed / 10.0

    # Seasonal ITCZ migration + ENSO-like interannual cycle
    season_phase = 2.0 * np.pi * (months % 12) / 12.0
    enso_index = np.sin(2.0 * np.pi * months / 44.0) + 0.5 * np.cos(
        2.0 * np.pi * months / 67.0
    )
    enso_pattern = (
        1.1
        * np.exp(-(((lat2d) / 10.0) ** 2))
        * (
            np.exp(-(((lon2d - 210.0) / 35.0) ** 2))
            - 0.7 * np.exp(-(((lon2d - 125.0) / 30.0) ** 2))
        )
    )

    precip = np.empty((n_months, len(lat), len(lon)), dtype=np.float32)
    noise_scale = 0.35 + 0.16 * clim_base

    for t in range(n_months):
        itcz_shift = (
            1.6
            * np.sin(season_phase[t] - np.pi / 2.0)
            * np.sin(np.deg2rad(2.0 * lat2d))
            * np.exp(-(((lat2d) / 22.0) ** 2))
        )
        field = (
            clim_base
            + itcz_shift
            + trend_per_decade * decades_elapsed[t]
            + enso_index[t] * enso_pattern
            + rng.normal(0.0, 1.0, size=(len(lat), len(lon))) * noise_scale
        )
        precip[t] = np.clip(field, 0.0, None)

    return xr.Dataset(
        data_vars={
            "precip": (
                ("time", "lat", "lon"),
                precip,
                {
                    "standard_name": "precipitation_flux",
                    "long_name": "Average Monthly Rate of Precipitation",
                    "units": "mm/day",
                },
            )
        },
        coords={
            "time": ("time", time),
            "lat": ("lat", lat, _cf_lat_attrs()),
            "lon": ("lon", lon, _cf_lon_attrs()),
        },
        attrs={
            "Conventions": "CF-1.8",
            "title": "Synthetic GPCP v2.3 Monthly Precipitation (1979-2023, 2.5 deg)",
            "source": _SYNTHETIC_SOURCE_ATTR,
            "skyborn_data_source": "synthetic",
        },
    )


SYNTHETIC_DATASETS: dict[str, Callable[[], xr.Dataset]] = {
    "era5_hgt500_mon_mean.nc": build_era5_hgt500_mon_mean,
    "era5_f480_moisture_flux_202001.nc": build_era5_f480_moisture_flux_202001,
    "era5_f480_moisture_flux_202007.nc": build_era5_f480_moisture_flux_202007,
    "era5_pl_2019_uvz.nc": build_era5_pl_2019_uvz,
    "era5_pl_2019_zonal_mean.nc": build_era5_pl_2019_zonal_mean,
    "gpcp_precip_mon_mean.nc": build_gpcp_precip_mon_mean,
}


def is_synthetic(ds: xr.Dataset) -> bool:
    """Return True if ``ds`` was produced by the synthetic fallback generator."""
    return ds.attrs.get("skyborn_data_source") == "synthetic"


def label_synthetic_figure(fig, *datasets: xr.Dataset) -> None:
    """Stamp a clear notice on a Matplotlib figure when any dataset is synthetic."""
    if not any(is_synthetic(ds) for ds in datasets):
        return
    fig.text(
        0.99,
        0.995,
        "SYNTHETIC FALLBACK DATA — not real ERA5/GPCP reanalysis",
        ha="right",
        va="bottom",
        fontsize=7.5,
        color="#991b1b",
        bbox={
            "facecolor": "#fef2f2",
            "edgecolor": "#fca5a5",
            "linewidth": 0.6,
            "pad": 2.5,
            "alpha": 0.92,
        },
    )


def _open_local_netcdf(path: Path) -> xr.Dataset:
    """Open a local NetCDF file using netcdf-rust first, with default fallback."""
    try:
        from netcdfrust.xarray_plugin import NetcdfRustBackendEntrypoint

        return xr.open_dataset(path, engine=NetcdfRustBackendEntrypoint)
    except (ImportError, ValueError):
        pass
    try:
        return xr.open_dataset(path, engine="netcdf-rust")
    except (ImportError, ValueError):
        return xr.open_dataset(path)


def load_dataset(
    filename: str,
    *,
    data_dir: str | Path = "../data",
    force_synthetic: bool = False,
) -> xr.Dataset:
    """Load a tutorial NetCDF dataset from disk, or fall back to synthetic data.

    Parameters
    ----------
    filename : str
        Dataset filename (for example, ``"era5_pl_2019_uvz.nc"``).
    data_dir : str or Path, default "../data"
        Directory searched for real local NetCDF files.
    force_synthetic : bool, default False
        If True (or if ``SKYBORN_TUTORIALS_SYNTHETIC=1`` is set), bypass any
        local file and generate the deterministic synthetic dataset.
    """
    env_force = os.environ.get("SKYBORN_TUTORIALS_SYNTHETIC", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    use_synthetic = force_synthetic or env_force
    path = Path(data_dir) / filename

    if not use_synthetic and path.is_file():
        ds = _open_local_netcdf(path)
        print(f"[skyborn-tutorials] Loaded local dataset: {path}")
        return ds

    if filename not in SYNTHETIC_DATASETS:
        known = ", ".join(sorted(SYNTHETIC_DATASETS))
        raise FileNotFoundError(
            f"Dataset '{path}' not found and no synthetic generator is registered for "
            f"'{filename}'. Known datasets: {known}"
        )

    print(
        f"[skyborn-tutorials] SYNTHETIC MODE: '{path}' not found — generating "
        f"deterministic CF-compliant synthetic fallback for '{filename}'.\n"
        f"[skyborn-tutorials] Outputs below are illustrative synthetic data, NOT real "
        f"ERA5/GPCP reanalysis. Place real NetCDF files in '{Path(data_dir)}' to use them."
    )
    return SYNTHETIC_DATASETS[filename]()


DATA_VERSION: str = os.environ.get("SKYBORN_TUTORIALS_DATA_VERSION", "v0.1.0-data")
DEFAULT_BASE_URL: str = (
    "https://github.com/skyborn-org/skyborn-tutorials/releases/download/{version}/"
)
REGISTRY_PATH: Path = Path(__file__).resolve().parent / "registry.txt"
REPO_ROOT: Path = Path(__file__).resolve().parent.parent

DATASETS: dict[str, str] = {
    "era5_f480_moisture_flux_202001.nc": (
        "ERA5 F480 (960 x 1920) Jan 2020 vertically integrated moisture flux (viwve, viwvn, wvdiv)"
    ),
    "era5_f480_moisture_flux_202007.nc": (
        "ERA5 F480 (960 x 1920) Jul 2020 vertically integrated moisture flux (viwve, viwvn, wvdiv)"
    ),
    "era5_hgt500_mon_mean.nc": ("ERA5 1 deg x 1 deg monthly 500 hPa geopotential (z)"),
    "era5_pl_2019_uvz.nc": (
        "ERA5 0.5 deg x 0.5 deg monthly u, v, z at 200 / 500 / 850 hPa (2019)"
    ),
    "era5_pl_2019_zonal_mean.nc": (
        "ERA5 2019 zonal-mean meridional circulation profiles"
    ),
    "gpcp_precip_mon_mean.nc": (
        "GPCP v2.3 monthly precipitation (1979-2023, 2.5 deg x 2.5 deg)"
    ),
}


class DataDownloadError(RuntimeError):
    """Raised when a tutorial dataset cannot be found locally or downloaded."""


def load_registry(registry_path: Path | None = None) -> dict[str, str | None]:
    """Parse the Pooch registry file into a ``{filename: known_hash_or_None}`` mapping."""
    path = Path(registry_path) if registry_path is not None else REGISTRY_PATH
    registry: dict[str, str | None] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        filename = parts[0]
        known_hash = None if len(parts) < 2 or parts[1].lower() == "none" else parts[1]
        registry[filename] = known_hash
    return registry


def get_local_data_dir(data_dir: str | Path | None = None) -> Path:
    """Resolve the local override directory for pre-downloaded tutorial datasets."""
    if data_dir is not None:
        return Path(data_dir).expanduser().resolve()
    env_dir = os.environ.get("SKYBORN_TUTORIALS_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (REPO_ROOT / "data").resolve()


def _resolve_base_url(base_url: str | None = None, version: str | None = None) -> str:
    resolved_version = version or os.environ.get(
        "SKYBORN_TUTORIALS_DATA_VERSION", DATA_VERSION
    )
    template = base_url or os.environ.get(
        "SKYBORN_TUTORIALS_DATA_URL", DEFAULT_BASE_URL
    )
    url = template.format(version=resolved_version)
    return url if url.endswith("/") else f"{url}/"


def create_pooch(
    *,
    cache_dir: str | Path | None = None,
    base_url: str | None = None,
    version: str | None = None,
    registry: Mapping[str, str | None] | None = None,
) -> pooch.Pooch:
    """Create the configured :class:`pooch.Pooch` retriever for tutorial datasets."""
    resolved_cache = (
        Path(cache_dir).expanduser().resolve()
        if cache_dir is not None
        else pooch.os_cache("skyborn-tutorials")
    )
    resolved_registry = dict(registry) if registry is not None else load_registry()
    return pooch.create(
        path=resolved_cache,
        base_url=_resolve_base_url(base_url=base_url, version=version),
        registry=resolved_registry,
        env="SKYBORN_TUTORIALS_CACHE_DIR",
    )


def fetch_dataset(
    filename: str,
    *,
    data_dir: str | Path | None = None,
    cache_dir: str | Path | None = None,
    base_url: str | None = None,
    version: str | None = None,
    registry: Mapping[str, str | None] | None = None,
    progressbar: bool = True,
) -> Path:
    """Return a local path to ``filename``, downloading and caching it if needed.

    If ``<data_dir>/<filename>`` already exists locally, it is returned immediately
    without making any network requests.
    """
    resolved_registry = dict(registry) if registry is not None else load_registry()
    if filename not in resolved_registry:
        available = ", ".join(sorted(resolved_registry))
        raise KeyError(
            f"Unknown tutorial dataset {filename!r}. Available datasets: {available}"
        )

    local_dir = get_local_data_dir(data_dir)
    local_candidate = local_dir / filename
    if local_candidate.is_file():
        return local_candidate

    resolved_url = _resolve_base_url(base_url=base_url, version=version)
    retriever = create_pooch(
        cache_dir=cache_dir,
        base_url=resolved_url,
        version=version,
        registry=resolved_registry,
    )
    asset_url = f"{resolved_url}{filename}"
    release_page = (
        "https://github.com/skyborn-org/skyborn-tutorials/releases/tag/"
        f"{version or os.environ.get('SKYBORN_TUTORIALS_DATA_VERSION', DATA_VERSION)}"
    )

    try:
        fetched = retriever.fetch(filename, progressbar=progressbar)
    except Exception as exc:
        raise DataDownloadError(
            f"Could not download tutorial dataset '{filename}' from {asset_url}.\n"
            f"Cause: {exc}\n\n"
            "How to resolve:\n"
            f"  1. Download '{filename}' manually from {release_page}\n"
            f"  2. Place it in the local data directory: {local_dir / filename}\n"
            "  3. Or set SKYBORN_TUTORIALS_DATA_DIR to a directory that already contains "
            "the NetCDF files (local files are always used without network access).\n"
            "  4. If using an internal mirror, set SKYBORN_TUTORIALS_DATA_URL."
        ) from exc

    return Path(fetched)


def open_dataset(
    filename: str,
    *,
    data_dir: str | Path | None = None,
    cache_dir: str | Path | None = None,
    base_url: str | None = None,
    version: str | None = None,
    progressbar: bool = True,
    **open_kwargs,
):
    """Fetch ``filename`` if needed and open it with :func:`xarray.open_dataset`."""
    import xarray as xr_mod

    open_kwargs.setdefault("engine", "netcdf-rust")
    path = fetch_dataset(
        filename,
        data_dir=data_dir,
        cache_dir=cache_dir,
        base_url=base_url,
        version=version,
        progressbar=progressbar,
    )
    return xr_mod.open_dataset(path, **open_kwargs)


def fetch_all(
    *,
    data_dir: str | Path | None = None,
    cache_dir: str | Path | None = None,
    base_url: str | None = None,
    version: str | None = None,
    progressbar: bool = True,
) -> dict[str, Path]:
    """Fetch all registered tutorial NetCDF datasets and return ``{filename: Path}``."""
    registry = load_registry()
    return {
        name: fetch_dataset(
            name,
            data_dir=data_dir,
            cache_dir=cache_dir,
            base_url=base_url,
            version=version,
            registry=registry,
            progressbar=progressbar,
        )
        for name in registry
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m skyborn_tutorials.data",
        description="List or download Skyborn Tutorials NetCDF sample datasets.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List all registered tutorial datasets and their local availability.",
    )
    parser.add_argument(
        "--fetch",
        metavar="FILENAME",
        nargs="+",
        help="Fetch one or more dataset filenames.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Fetch all registered datasets.",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Local data directory to check before downloading (default: <repo>/data).",
    )
    parser.add_argument(
        "--no-progress",
        action="store_true",
        help="Disable download progress bars.",
    )
    args = parser.parse_args(argv)

    registry = load_registry()
    local_dir = get_local_data_dir(args.data_dir)

    if args.list or (not args.fetch and not args.all):
        print(f"Local data directory: {local_dir}")
        print(f"Release base URL:     {_resolve_base_url()}")
        print("\nRegistered datasets:")
        for name, known_hash in registry.items():
            status = "local" if (local_dir / name).is_file() else "remote"
            desc = DATASETS.get(name, "")
            hash_info = known_hash if known_hash else "unpinned"
            print(f"  - {name} [{status}, {hash_info}]")
            if desc:
                print(f"      {desc}")
        return 0

    targets = list(registry.keys()) if args.all else list(args.fetch or [])
    for name in targets:
        path = fetch_dataset(
            name,
            data_dir=args.data_dir,
            progressbar=not args.no_progress,
        )
        print(f"{name} -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
