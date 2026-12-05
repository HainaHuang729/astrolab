"""Unified recipe execution engine and 1-click Auto-Processing presets."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from backend.engine.image_wcs import image_wcs, replace_image_wcs, transform_image_wcs
from backend.registry import run_registered_process

AUTO_PRESETS: dict[str, dict[str, Any]] = {
    "broadband_nebula": {
        "name": "宽带星云 / 星系标准流程",
        "steps": [
            {"op": "gradient_correction", "label": "GC 自动去光害", "params": {"scale": 4.0, "smoothness": 0.6, "structure_protection": 0.8}},
            {"op": "spcc", "label": "SPCC 光谱色彩校准", "params": {"white_ref": "G2V", "sensor_profile": "generic_osc"}},
            {"op": "mlt", "label": "MLT 小波降噪", "params": {}},
            {"op": "mas", "label": "MAS 多尺度自适应拉伸", "params": {"target_bg": 0.20, "aggressiveness": 0.65, "highlight_protect": 0.75, "color_preserve": 0.85}},
            {"op": "scnr", "label": "SCNR 去绿噪", "params": {"channel": "G", "amount": 0.8}},
            {"op": "curves", "label": "柔和 S 对比度曲线", "params": {"channel": "RGB", "points": [[0.0, 0.0], [0.18, 0.14], [0.55, 0.58], [1.0, 1.0]]}},
        ],
    },
    "narrowband_sho": {
        "name": "窄带哈勃色 (SHO) 一键出图",
        "steps": [
            {"op": "gradient_correction", "label": "GC 自动去光害", "params": {"scale": 4.0, "smoothness": 0.6, "structure_protection": 0.8}},
            {"op": "nbn", "label": "NBN 窄带标准化 (SHO)", "params": {"palette": "SHO", "oiii_boost": 1.45, "sii_boost": 1.25, "ha_boost": 1.0, "scnr_amount": 0.8}},
            {"op": "mlt", "label": "MLT 小波降噪", "params": {}},
            {"op": "mas", "label": "MAS 多尺度自适应拉伸", "params": {"target_bg": 0.18, "aggressiveness": 0.70, "highlight_protect": 0.75, "color_preserve": 0.75}},
            {"op": "lhe", "label": "LHE 局部微反差增强", "params": {"kernel_radius": 64, "contrast_limit": 2.0, "amount": 0.35}},
        ],
    },
    "galaxy_detail": {
        "name": "星系高分辨率细节增强流程",
        "steps": [
            {"op": "gradient_correction", "label": "GC 自动去光害", "params": {"scale": 4.0, "smoothness": 0.6, "structure_protection": 0.8}},
            {"op": "spcc", "label": "SPCC 光谱色彩校准", "params": {"white_ref": "spiral_galaxy", "sensor_profile": "generic_osc"}},
            {"op": "dynamic_psf_deconv", "label": "DynamicPSF 自动反卷积", "params": {"iterations": 8, "deringing": 0.015, "luminance_only": True}},
            {"op": "mmt", "label": "MMT 中值小波降噪", "params": {}},
            {"op": "mas", "label": "MAS 多尺度自适应拉伸", "params": {"target_bg": 0.18, "aggressiveness": 0.65, "highlight_protect": 0.85, "color_preserve": 0.85}},
            {"op": "hdrmt", "label": "HDRMT 核心防过曝", "params": {"n_layers": 6, "iterations": 1, "lightness_only": True, "amount": 0.55}},
        ],
    },
    "nightscape_milkyway": {
        "name": "广域银河星野一键精修",
        "steps": [
            {"op": "gradient_correction", "label": "护地 GC 去光害", "params": {"scale": 4.0, "smoothness": 0.7, "structure_protection": 0.85, "protect_ground": True}},
            {"op": "mas", "label": "MAS 自适应拉伸", "params": {"target_bg": 0.18, "aggressiveness": 0.60, "highlight_protect": 0.80, "color_preserve": 0.88}},
            {"op": "widefield_defringe", "label": "广域星点去紫蓝边", "params": {"purple_strength": 0.85, "blue_compress": 0.70, "protect_ha": True, "stars_only_mode": False}},
            {"op": "round_edge_stars", "label": "边缘星点彗差收圆", "params": {"strength": 0.80, "inner_radius": 0.55, "core_sigma": 1.2}},
            {"op": "thin_faint_stars", "label": "暗碎星稀疏减星", "params": {"amount": 0.55, "magnitude_pivot": 0.18}},
            {"op": "orton_dream_glow", "label": "Orton 双尺度电影柔光", "params": {"amount": 0.22, "radius_mid": 12.0, "radius_wide": 30.0, "star_bloom": 0.16}},
        ],
    },
}


def apply_single_step(
    data: np.ndarray,
    op: str,
    params: dict[str, Any] | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Execute one canonical processing operation via the centralized Process Registry."""
    return run_registered_process(op, data, params)


def execute_recipe(
    data: np.ndarray,
    steps: list[dict[str, Any]],
    *,
    header: dict[str, Any] | None = None,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Run a list of recipe steps sequentially and return (result, execution_log)."""
    wcs = image_wcs(header or {})
    work = data.astype(np.float32, copy=True)
    log: list[dict[str, Any]] = []
    for idx, step in enumerate(steps):
        op = str(step.get("op", ""))
        params = step.get("params") or {}
        t0 = time.perf_counter()
        before = work.shape
        work, meta = apply_single_step(work, op, params)
        wcs = transform_image_wcs(wcs, before, work.shape, meta)
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        log.append(
            {
                "step": idx + 1,
                "op": op,
                "label": step.get("label") or op,
                "elapsed_ms": dt_ms,
                "meta": meta,
            }
        )
    if header is not None:
        updated_header = replace_image_wcs(header, wcs)
        header.clear()
        header.update(updated_header)
    return work, log
