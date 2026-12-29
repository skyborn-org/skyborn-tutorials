"""Pooch-powered sample dataset loader for Skyborn Tutorials.

Resolution order for ``fetch_dataset(filename)``:
1. Local file at ``<data_dir>/<filename>`` (defaults to ``SKYBORN_TUTORIALS_DATA_DIR``
   if set, otherwise ``<repo_root>/data``). When present, the local file is returned
   immediately with zero network requests so offline workflows always work.
2. Pooled/cached download via :mod:`pooch` from the versioned GitHub Release asset URL
   (overridable via ``SKYBORN_TUTORIALS_DATA_URL`` and ``SKYBORN_TUTORIALS_DATA_VERSION``),
   verifying the SHA-256 checksum configured in ``skyborn_tutorials/registry.txt``.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping
from pathlib import Path

import pooch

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
    import xarray as xr

    open_kwargs.setdefault("engine", "netcdf-rust")
    path = fetch_dataset(
        filename,
        data_dir=data_dir,
        cache_dir=cache_dir,
        base_url=base_url,
        version=version,
        progressbar=progressbar,
    )
    return xr.open_dataset(path, **open_kwargs)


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
