"""Shared offline synthetic dataset generators and dataset loaders for skyborn-tutorials."""

from skyborn_tutorials.data import (
    SYNTHETIC_DATASETS,
    is_synthetic,
    label_synthetic_figure,
    load_dataset,
    resolve_figure_dir,
)

__all__ = [
    "SYNTHETIC_DATASETS",
    "is_synthetic",
    "label_synthetic_figure",
    "load_dataset",
    "resolve_figure_dir",
]
