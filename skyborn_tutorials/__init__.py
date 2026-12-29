"""Shared offline synthetic dataset generators and Pooch dataset fetcher for skyborn-tutorials."""

from skyborn_tutorials.data import (
    DATA_VERSION,
    DATASETS,
    DEFAULT_BASE_URL,
    SYNTHETIC_DATASETS,
    DataDownloadError,
    fetch_all,
    fetch_dataset,
    get_local_data_dir,
    is_synthetic,
    label_synthetic_figure,
    load_dataset,
    load_registry,
    open_dataset,
)

__all__ = [
    "DATASETS",
    "DATA_VERSION",
    "DEFAULT_BASE_URL",
    "SYNTHETIC_DATASETS",
    "DataDownloadError",
    "fetch_all",
    "fetch_dataset",
    "get_local_data_dir",
    "is_synthetic",
    "label_synthetic_figure",
    "load_dataset",
    "load_registry",
    "open_dataset",
]
