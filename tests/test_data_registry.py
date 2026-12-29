"""Tests for the Pooch-powered skyborn_tutorials.data registry."""

from __future__ import annotations

import functools
import hashlib
import http.server
import sys
import threading
import types
from pathlib import Path

import pytest

from skyborn_tutorials.data import (
    DATASETS,
    DataDownloadError,
    fetch_dataset,
    get_local_data_dir,
    load_registry,
    open_dataset,
)
from skyborn_tutorials.data import main as data_cli_main


def _sha256_bytes(payload: bytes) -> str:
    return f"sha256:{hashlib.sha256(payload).hexdigest()}"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def _start_http_server(directory: Path):
    handler = functools.partial(_QuietHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}/"


def test_registry_contains_all_six_documented_datasets():
    registry = load_registry()
    expected = {
        "era5_f480_moisture_flux_202001.nc",
        "era5_f480_moisture_flux_202007.nc",
        "era5_hgt500_mon_mean.nc",
        "era5_pl_2019_uvz.nc",
        "era5_pl_2019_zonal_mean.nc",
        "gpcp_precip_mon_mean.nc",
    }
    assert set(registry.keys()) == expected
    assert set(DATASETS.keys()) == expected


def test_local_override_skips_network_requests(tmp_path: Path, monkeypatch):
    local_dir = tmp_path / "local_data"
    local_dir.mkdir()
    sample_file = local_dir / "gpcp_precip_mon_mean.nc"
    sample_file.write_bytes(b"local-netcdf-placeholder")

    # Point base URL to an unreachable address; local file must still resolve with zero network calls.
    resolved = fetch_dataset(
        "gpcp_precip_mon_mean.nc",
        data_dir=local_dir,
        cache_dir=tmp_path / "cache",
        base_url="http://127.0.0.1:1/unreachable/",
        progressbar=False,
    )
    assert resolved == sample_file.resolve()


def test_env_data_dir_override(tmp_path: Path, monkeypatch):
    local_dir = tmp_path / "env_data"
    local_dir.mkdir()
    sample_file = local_dir / "era5_hgt500_mon_mean.nc"
    sample_file.write_bytes(b"env-override-bytes")
    monkeypatch.setenv("SKYBORN_TUTORIALS_DATA_DIR", str(local_dir))

    assert get_local_data_dir() == local_dir.resolve()
    resolved = fetch_dataset(
        "era5_hgt500_mon_mean.nc",
        cache_dir=tmp_path / "cache",
        base_url="http://127.0.0.1:1/unreachable/",
        progressbar=False,
    )
    assert resolved == sample_file.resolve()


def test_pooch_downloads_verifies_sha256_and_caches(tmp_path: Path):
    serve_dir = tmp_path / "remote_assets"
    serve_dir.mkdir()
    payload = b"synthetic-era5-content-for-checksum-verification"
    asset_name = "era5_pl_2019_uvz.nc"
    (serve_dir / asset_name).write_bytes(payload)

    server, base_url = _start_http_server(serve_dir)
    try:
        cache_dir = tmp_path / "cache"
        empty_local_dir = tmp_path / "empty_local"
        empty_local_dir.mkdir()
        registry = {asset_name: _sha256_bytes(payload)}

        downloaded = fetch_dataset(
            asset_name,
            data_dir=empty_local_dir,
            cache_dir=cache_dir,
            base_url=base_url,
            registry=registry,
            progressbar=False,
        )
        assert downloaded.is_file()
        assert downloaded.read_bytes() == payload
        assert downloaded.parent == cache_dir.resolve()
    finally:
        server.shutdown()
        server.server_close()

    # Second fetch after server is shut down must succeed from Pooch cache.
    cached = fetch_dataset(
        asset_name,
        data_dir=empty_local_dir,
        cache_dir=cache_dir,
        base_url=base_url,
        registry=registry,
        progressbar=False,
    )
    assert cached == downloaded


def test_checksum_mismatch_raises_actionable_error(tmp_path: Path):
    serve_dir = tmp_path / "remote_assets"
    serve_dir.mkdir()
    asset_name = "era5_pl_2019_zonal_mean.nc"
    (serve_dir / asset_name).write_bytes(b"corrupted-payload")

    server, base_url = _start_http_server(serve_dir)
    try:
        with pytest.raises(DataDownloadError) as exc_info:
            fetch_dataset(
                asset_name,
                data_dir=tmp_path / "empty_local",
                cache_dir=tmp_path / "cache",
                base_url=base_url,
                registry={asset_name: _sha256_bytes(b"expected-payload")},
                progressbar=False,
            )
    finally:
        server.shutdown()
        server.server_close()

    msg = str(exc_info.value)
    assert asset_name in msg
    assert "SKYBORN_TUTORIALS_DATA_DIR" in msg
    assert "How to resolve:" in msg


def test_missing_remote_asset_raises_actionable_error(tmp_path: Path):
    serve_dir = tmp_path / "empty_remote"
    serve_dir.mkdir()
    server, base_url = _start_http_server(serve_dir)
    try:
        with pytest.raises(DataDownloadError) as exc_info:
            fetch_dataset(
                "gpcp_precip_mon_mean.nc",
                data_dir=tmp_path / "empty_local",
                cache_dir=tmp_path / "cache",
                base_url=base_url,
                registry={"gpcp_precip_mon_mean.nc": None},
                progressbar=False,
            )
    finally:
        server.shutdown()
        server.server_close()

    msg = str(exc_info.value)
    assert "gpcp_precip_mon_mean.nc" in msg
    assert "How to resolve:" in msg
    assert "SKYBORN_TUTORIALS_DATA_URL" in msg


def test_unknown_dataset_raises_key_error():
    with pytest.raises(KeyError, match="Unknown tutorial dataset"):
        fetch_dataset("does_not_exist.nc", progressbar=False)


def test_cli_list_runs_cleanly(capsys):
    rc = data_cli_main(["--list"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "era5_pl_2019_uvz.nc" in out
    assert "gpcp_precip_mon_mean.nc" in out


def test_open_dataset_defaults_to_netcdf_rust_engine(tmp_path: Path, monkeypatch):
    local_dir = tmp_path / "local_data"
    local_dir.mkdir()
    sample_file = local_dir / "era5_hgt500_mon_mean.nc"
    sample_file.write_bytes(b"placeholder")

    calls: list[tuple[Path, dict[str, object]]] = []

    def _fake_open_dataset(path, **kwargs):
        calls.append((Path(path), kwargs))
        return {"path": Path(path), "kwargs": kwargs}

    fake_xr = types.SimpleNamespace(open_dataset=_fake_open_dataset)
    monkeypatch.setitem(sys.modules, "xarray", fake_xr)

    open_dataset("era5_hgt500_mon_mean.nc", data_dir=local_dir, progressbar=False)
    open_dataset(
        "era5_hgt500_mon_mean.nc",
        data_dir=local_dir,
        progressbar=False,
        engine="netcdf4",
    )

    assert len(calls) == 2
    assert calls[0][0] == sample_file.resolve()
    assert calls[0][1]["engine"] == "netcdf-rust"
    assert calls[1][1]["engine"] == "netcdf4"
