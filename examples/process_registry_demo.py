"""Run a built-in AstroLab process on a small, deterministic synthetic image."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from astropy.io import fits

from backend.engine.pipeline import execute_recipe
from backend.engine.stf import compute_auto_stf
from backend.registry import PROCESS_SPECS

OVERRIDES = {
    "geometry": {"crop_x": 0.05, "crop_y": 0.05, "crop_w": 0.9, "crop_h": 0.9},
    "selective_color": {"saturation": 0.15},
    "curves": {"points": [[0, 0], [0.25, 0.20], [0.75, 0.80], [1, 1]]},
    "clone_stamp": {"strokes": [{"src_x": 32, "src_y": 32, "dst_x": 48, "dst_y": 48, "radius": 5}]},
    "pixelmath": {"expr_rgb": "$T * 0.8"},
}


def make_scene() -> np.ndarray:
    """Create a linear RGB field with gradients, stars and a periodic stripe."""
    rng = np.random.default_rng(14)
    y, x = np.mgrid[:128, :128]
    scene = 0.04 + 0.0002 * x + 0.008 * np.sin(2 * np.pi * y / 8)
    scene += 0.14 * np.exp(-((x - 72) ** 2 + (y - 69) ** 2) / 440)
    for cy, cx in rng.integers(10, 118, size=(28, 2)):
        scene += rng.uniform(0.12, 0.55) * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / 5)
    rgb = scene[..., None] * np.array([1.08, 0.96, 0.84])
    rgb += rng.normal(0, 0.0015, rgb.shape)
    rgb[:, :3, :] = 0
    return np.clip(rgb, 0, 1).astype(np.float32)


def run_example(operation: str, rgb: np.ndarray) -> np.ndarray:
    """Supply the right input shape and any essential interactive parameters."""
    image = rgb[..., 0] if operation == "debayer" else rgb
    params = OVERRIDES.get(operation, {})
    if operation == "stf_bake":
        params = {"stf_params": compute_auto_stf(image)}
    output, _ = execute_recipe(image, [{"op": operation, "params": params}])
    if not output.size or not np.isfinite(output).all():
        raise ValueError(f"{operation} did not produce a finite image")
    return output


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    operations = [spec.id for spec in PROCESS_SPECS]
    cli.add_argument("operation", choices=["all", *operations])
    cli.add_argument("--output-dir", type=Path, help="Optionally save all outputs as new FITS files.")
    args = cli.parse_args()
    selected = operations if args.operation == "all" else [args.operation]
    rgb = make_scene()
    if args.output_dir:
        args.output_dir.mkdir(parents=True, exist_ok=True)
    for operation in selected:
        output = run_example(operation, rgb)
        if args.output_dir:
            encoded = np.moveaxis(output, -1, 0) if output.ndim == 3 else output
            fits.writeto(args.output_dir / f"{operation}.fits", encoded)
        print(f"{operation}: {output.shape}, {output.dtype}")


if __name__ == "__main__":
    main()
