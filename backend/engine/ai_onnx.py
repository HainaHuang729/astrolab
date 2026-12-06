"""Local ONNX Runtime / CoreML Tiled Blending Inference Host for AstroLab v6.0."""

from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any, Callable, Sequence
from scipy.ndimage import median_filter

import numpy as np

try:
    import onnxruntime as ort
except Exception:  # pragma: no cover
    ort = None  # type: ignore[assignment]

import os

def _resolve_model_dir() -> Path:
    user_dir = os.environ.get("ASTROLAB_USER_DATA_DIR")
    if user_dir:
        return Path(user_dir).expanduser().resolve() / "models"
    repo_models = Path(__file__).resolve().parents[2] / "models"
    if os.access(repo_models if repo_models.exists() else repo_models.parent, os.W_OK):
        return repo_models
    return Path.home() / "Library" / "Application Support" / "AstroLab" / "models"

MODEL_DIR = _resolve_model_dir()

AI_MODEL_PROFILES: dict[str, dict[str, Any]] = {
    "custom": {
        "label": "自定义 ONNX 模型直通",
        "task": "custom",
        "tile_size": 256,
        "overlap": 32,
        "pre_stretch": False,
        "target_bg": 0.22,
    },
    "starnet_v2": {
        "label": "StarNet++ v2 线性预拉伸去星",
        "task": "starless",
        "tile_size": 256,
        "overlap": 32,
        "pre_stretch": True,
        "target_bg": 0.22,
    },
    "graxpert_denoise": {
        "label": "GraXpert AI Denoise 降噪",
        "task": "denoise",
        "tile_size": 256,
        "overlap": 32,
        "pre_stretch": True,
        "target_bg": 0.20,
    },
    "graxpert_bg": {
        "label": "GraXpert AI Background 去光害",
        "task": "bg_extract",
        "tile_size": 256,
        "overlap": 32,
        "pre_stretch": False,
        "target_bg": 0.20,
    },
    "cosmic_clarity_denoise": {
        "label": "Seti Astro CosmicClarity Denoise 降噪",
        "task": "denoise",
        "tile_size": 256,
        "overlap": 48,
        "pre_stretch": True,
        "target_bg": 0.21,
    },
    "cosmic_clarity_sharpen": {
        "label": "Seti Astro CosmicClarity Sharpen 锐化",
        "task": "sharpen",
        "tile_size": 256,
        "overlap": 48,
        "pre_stretch": True,
        "target_bg": 0.21,
    },
    "cosmic_clarity_starless": {
        "label": "Seti Astro CosmicClarity StarRemoval 去星",
        "task": "starless",
        "tile_size": 256,
        "overlap": 48,
        "pre_stretch": True,
        "target_bg": 0.22,
    },
    "two_stage_starless": {
        "label": "Two-Stage Residual Starless 两阶段残差去星",
        "task": "starless",
        "tile_size": 256,
        "overlap": 48,
        "pre_stretch": True,
        "target_bg": 0.22,
        "two_stage_residual": True,
    },
    "openastroai_denoise": {
        "label": "OpenAstroAI Denoise v1.2 (测光保真降噪)",
        "task": "denoise",
        "tile_size": 512,
        "overlap": 32,
        "guard_margin": 0,
        "pre_stretch": False,
        "auto_linear_norm": True,
        "cond_input_name": "cond",
        "default_cond": [1.0, 0.65],
        "prefer_coreml_ep": False,
        "default_filename": "AstroDenoiseNAFNet_fp32.onnx",
    },
    "openastroai_starsep": {
        "label": "OpenAstroAI StarSep v1.2 (严格可逆去星/无黑洞填补)",
        "task": "starless",
        "tile_size": 512,
        "overlap": 96,
        "guard_margin": 0,
        "pre_stretch": False,
        "auto_linear_norm": True,
        "prefer_coreml_ep": False,
        "default_filename": "AstroStarSepNet_fp32.onnx",
    },
    "openastroai_deconv": {
        "label": "OpenAstroAI Deconv v1.2 (空变彗差反卷积)",
        "task": "deconv",
        "tile_size": 640,
        "overlap": 256,
        "guard_margin": 96,
        "pre_stretch": False,
        "auto_linear_norm": True,
        "cond_input_name": "cond_vec",
        "default_cond": [1.0, 0.85, 0.65],
        "prefer_coreml_ep": False,
        "default_filename": "AstroDeconvNAFNet_fp32.onnx",
    },
}

EXTERNAL_AI_MANIFESTS: dict[str, dict[str, Any]] = {}


def register_external_ai_manifest(spec: dict[str, Any], base_dir: Path | None = None) -> dict[str, Any]:
    """Register an external *.astrolab_ai.json model manifest into AI_MODEL_PROFILES."""
    mid = re.sub(r"[^A-Za-z0-9._-]+", "_", str(spec.get("id", "")).strip())
    if not mid:
        raise ValueError("External AI manifest missing 'id'")
    onnx_rel = str(spec.get("onnx_file", "")).strip()
    if not onnx_rel:
        raise ValueError("External AI manifest missing 'onnx_file'")
    onnx_path = Path(onnx_rel)
    if not onnx_path.is_absolute():
        root = base_dir if base_dir is not None else MODEL_DIR
        onnx_path = (root / onnx_path).resolve()
    entry = {
        "id": mid,
        "label": str(spec.get("name", mid)),
        "task": str(spec.get("task", "custom")),
        "tile_size": max(32, int(spec.get("tile_size", 256))),
        "overlap": max(8, int(spec.get("overlap", 48))),
        "guard_margin": max(0, int(spec.get("guard_margin", 0))),
        "pre_stretch": bool(spec.get("pre_stretch", False)),
        "auto_linear_norm": bool(spec.get("auto_linear_norm", False)),
        "target_bg": float(spec.get("target_bg", 0.22)),
        "cond_input_name": spec.get("cond_input_name"),
        "default_cond": list(spec["default_cond"]) if spec.get("default_cond") is not None else None,
        "prefer_coreml_ep": bool(spec.get("prefer_coreml_ep", True)),
        "residual_mode": str(spec.get("residual_mode", "direct")),
        "version": str(spec.get("version", "1.0.0")),
        "onnx_path": str(onnx_path),
        "two_stage_residual": str(spec.get("residual_mode", "direct")) == "two_stage",
    }
    AI_MODEL_PROFILES[mid] = entry
    EXTERNAL_AI_MANIFESTS[mid] = entry
    return entry


def discover_external_ai_manifests(search_dir: Path | str | None = None) -> list[dict[str, Any]]:
    """Scan models directory (or explicit directory) for *.astrolab_ai.json manifests and hot-plug them."""
    dirs = [Path(search_dir)] if search_dir is not None else [MODEL_DIR]
    found: list[dict[str, Any]] = []
    for d in dirs:
        if not d.exists():
            continue
        for mf in sorted(d.glob("*.astrolab_ai.json")):
            try:
                payload = json.loads(mf.read_text(encoding="utf-8"))
                if isinstance(payload, dict):
                    found.append(register_external_ai_manifest(payload, base_dir=d))
            except Exception:
                continue
    return found


def _pb_varint(val: int) -> bytes:
    out = bytearray()
    v = int(val)
    while v >= 0x80:
        out.append((v & 0x7F) | 0x80)
        v >>= 7
    out.append(v & 0x7F)
    return bytes(out)


def _pb_bytes(field_no: int, payload: bytes) -> bytes:
    return _pb_varint((field_no << 3) | 2) + _pb_varint(len(payload)) + payload


def _pb_int64(field_no: int, val: int) -> bytes:
    return _pb_varint((field_no << 3) | 0) + _pb_varint(val)


def _pb_str(field_no: int, text: str) -> bytes:
    return _pb_bytes(field_no, text.encode("utf-8"))


def build_minimal_onnx_test_model(channels: int = 3) -> bytes:
    """Build a valid ONNX IR v7 / opset 13 Identity graph purely in Python."""
    def _dim_param(name: str) -> bytes:
        return _pb_str(2, name)

    def _dim_val(v: int) -> bytes:
        return _pb_int64(1, v)

    shape = (
        _pb_bytes(1, _dim_param("N"))
        + _pb_bytes(1, _dim_val(channels))
        + _pb_bytes(1, _dim_param("H"))
        + _pb_bytes(1, _dim_param("W"))
    )
    tensor_t = _pb_int64(1, 1) + _pb_bytes(2, shape)  # elem_type = FLOAT (1)
    type_proto = _pb_bytes(1, tensor_t)
    val_in = _pb_str(1, "input") + _pb_bytes(2, type_proto)
    val_out = _pb_str(1, "output") + _pb_bytes(2, type_proto)
    node = _pb_str(1, "input") + _pb_str(2, "output") + _pb_str(4, "Identity")
    graph = (
        _pb_bytes(1, node)
        + _pb_str(2, "astrolab_identity")
        + _pb_bytes(11, val_in)
        + _pb_bytes(12, val_out)
    )
    opset = _pb_str(1, "") + _pb_int64(2, 13)
    model = (
        _pb_int64(1, 7)
        + _pb_str(2, "AstroLab")
        + _pb_bytes(7, graph)
        + _pb_bytes(8, opset)
    )
    return model


def _clipped_stats(arr: np.ndarray, *, n_iter: int = 3, sigma_clip: float = 3.0) -> tuple[float, float]:
    vals = arr[np.isfinite(arr)]
    if vals.size == 0:
        return 0.0, 0.0
    for _ in range(max(1, int(n_iter))):
        med = float(np.median(vals))
        mad = float(np.median(np.abs(vals - med)))
        sigma = 1.4826 * mad
        if sigma <= 0.0:
            break
        keep = np.abs(vals - med) <= float(sigma_clip) * sigma
        if not np.any(keep) or int(np.sum(keep)) == vals.size:
            break
        vals = vals[keep]
    bg = float(np.median(vals))
    sigma_final = 1.4826 * float(np.median(np.abs(vals - bg)))
    if sigma_final <= 0.0:
        sigma_final = float(np.std(vals))
    return bg, sigma_final


def _estimate_dark_sky_stats(
    channel_2d: np.ndarray,
    *,
    n_iter: int = 3,
    sigma_clip: float = 3.0,
    grid_size: int = 8,
) -> tuple[float, float]:
    """Estimate dark-sky background and MAD sigma using lowest-quartile blocks."""
    arr = np.asarray(channel_2d, dtype=np.float64)
    if arr.ndim == 2 and grid_size > 1 and min(arr.shape) >= 128:
        h, w = arr.shape
        bh = max(16, h // int(grid_size))
        bw = max(16, w // int(grid_size))
        meds: list[float] = []
        sigs: list[float] = []
        for y in range(0, h - bh + 1, bh):
            for x in range(0, w - bw + 1, bw):
                tile = arr[y : y + bh, x : x + bw]
                if not np.any(np.isfinite(tile)):
                    continue
                m, s = _clipped_stats(tile, n_iter=n_iter, sigma_clip=sigma_clip)
                meds.append(m)
                sigs.append(s)
        if meds:
            order = np.argsort(meds)
            k = max(1, len(order) // 4)
            low_meds = [meds[i] for i in order[:k]]
            low_sigs = [sigs[i] for i in order[:k]]
            sig_med = float(np.median(low_sigs))
            if sig_med > 0.0:
                return float(np.median(low_meds)), sig_med
    return _clipped_stats(arr, n_iter=n_iter, sigma_clip=sigma_clip)


def detect_input_domain(work: np.ndarray) -> dict[str, Any]:
    """Diagnose whether input data looks pre-stretched, 8-bit quantized, or low-SNR."""
    arr = np.asarray(work, dtype=np.float64)
    if arr.ndim == 2:
        frame = arr
    elif arr.ndim == 3:
        frame = arr[..., 0] if arr.shape[2] == 1 else np.mean(arr, axis=2)
    else:
        raise ValueError(f"Expected 2D (H, W) or 3D (H, W, C) image, got shape {arr.shape}")

    finite_vals = frame[np.isfinite(frame)]
    if finite_vals.size == 0:
        return {
            "is_likely_stretched": False,
            "is_quantized_8bit": False,
            "median_to_peak_ratio": 0.0,
            "dynamic_snr": 0.0,
            "unique_value_count": 0,
            "warnings": ["Input contains no finite pixels."],
        }

    bg, sig = _estimate_dark_sky_stats(frame)
    p01, p50, p995, p999 = np.percentile(finite_vals, [1.0, 50.0, 99.5, 99.9])
    dynamic_snr = float(max(float(p995) - bg, 0.0) / max(sig, 1e-9))
    span = max(float(p999) - float(p01), 1e-6)
    median_to_peak_ratio = float((float(p50) - float(p01)) / span)
    bg_frac = float((bg - float(p01)) / span)

    stride = max(1, finite_vals.size // 65536)
    sample = finite_vals[::stride][:65536]
    unique_count = int(np.unique(sample).size)
    is_quantized_8bit = bool(finite_vals.size >= 4096 and unique_count <= 256)
    is_likely_stretched = bool(
        (median_to_peak_ratio > 0.15)
        or (bg_frac > 0.12 and float(p999) <= 1.05 and float(p01) >= -0.05)
    )

    warn_list: list[str] = []
    if is_quantized_8bit:
        warn_list.append(
            f"Input appears 8-bit quantized ({unique_count} unique levels in sample); OpenAstroAI expects 16/32-bit linear flux."
        )
    if is_likely_stretched:
        warn_list.append(
            f"Input appears pre-stretched/non-linear (median_to_peak={median_to_peak_ratio:.3f}, bg_frac={bg_frac:.3f}); "
            "results degrade vs unstretched linear FITS."
        )
    if dynamic_snr < 12.0:
        warn_list.append(
            f"Low dynamic SNR detected ({dynamic_snr:.1f} < 12.0); applying conservative noise and sharpening guardrails."
        )

    return {
        "is_likely_stretched": is_likely_stretched,
        "is_quantized_8bit": is_quantized_8bit,
        "median_to_peak_ratio": round(median_to_peak_ratio, 6),
        "dynamic_snr": round(dynamic_snr, 3),
        "unique_value_count": unique_count,
        "warnings": warn_list,
    }


def _normalize_linear_for_ai(
    work: np.ndarray,
    *,
    target_pedestal: float = 0.05,
    target_p995: float = 1.0,
    max_sky_sigma: float = 0.015,
) -> tuple[np.ndarray, list[tuple[float, float, float, float]]]:
    """Normalize ``(H, W)`` or ``(H, W, C)`` float32 linear data into OpenAstroAI domain."""
    arr = np.asarray(work, dtype=np.float64)
    was_2d = arr.ndim == 2
    hwc = arr[:, :, np.newaxis] if was_2d else arr
    out = np.empty_like(hwc, dtype=np.float32)
    params: list[tuple[float, float, float, float]] = []
    for c in range(hwc.shape[2]):
        ch = hwc[:, :, c]
        bg, sig = _estimate_dark_sky_stats(ch)
        p995 = float(np.percentile(ch - bg, 99.5))
        scale = max(p995 / float(target_p995), sig / float(max_sky_sigma), 1e-6)
        dyn_snr = float(max(p995, 0.0) / max(sig, 1e-9))
        out[:, :, c] = ((ch - bg) / scale + float(target_pedestal)).astype(np.float32)
        params.append((bg, scale, sig, dyn_snr))
    return (out[:, :, 0] if was_2d else out), params


def _denormalize_linear_from_ai(
    restored: np.ndarray,
    params: Sequence[tuple[float, ...]],
    *,
    target_pedestal: float = 0.05,
) -> np.ndarray:
    """Invert :func:`_normalize_linear_for_ai` back into native normalized [0, 1] scale."""
    arr = np.asarray(restored, dtype=np.float64)
    was_2d = arr.ndim == 2
    hwc = arr[:, :, np.newaxis] if was_2d else arr
    out = np.empty_like(hwc, dtype=np.float32)
    for c, item in enumerate(params):
        bg, scale = float(item[0]), float(item[1])
        out[:, :, c] = ((hwc[:, :, c] - float(target_pedestal)) * scale + bg).astype(np.float32)
    return out[:, :, 0] if was_2d else out


def _tile_weight_1d(
    length: int,
    overlap: int,
    is_start: bool,
    is_end: bool,
    guard_margin: int = 0,
) -> np.ndarray:
    w = np.ones(length, dtype=np.float64)
    gm = max(0, int(guard_margin))
    ov = min(int(overlap), length // 2)
    if gm > 0:
        if 2 * gm >= ov:
            raise ValueError(f"2 * guard_margin ({2 * gm}) must be < overlap ({ov})")
        w[:gm] = 0.0
        w[-gm:] = 0.0
        eff = ov - 2 * gm
        ramp = np.maximum(1e-6, 0.5 * (1.0 - np.cos(np.pi * np.arange(1, eff + 1, dtype=np.float64) / (eff + 1))))
        if not is_start:
            w[gm : ov - gm] = ramp
        if not is_end:
            w[length - ov + gm : length - gm] = ramp[::-1]
        return w
    if ov <= 0:
        return w
    t = np.linspace(0.0, 1.0, ov, dtype=np.float64)
    ramp = np.maximum(1e-6, 0.5 - 0.5 * np.cos(np.pi * t))
    if not is_start:
        w[:ov] *= ramp
    if not is_end:
        w[-ov:] *= ramp[::-1]
    return w


def _clean_stage2_micro_star_residuals(stage1: np.ndarray, original: np.ndarray) -> np.ndarray:
    """Second-stage residual micro-star & halo suppressor for two-stage starless workflows."""
    med = (median_filter(stage1, size=(3, 3, 1)) if stage1.ndim == 3 else median_filter(stage1, size=3)).astype(np.float32)
    diff = stage1 - med
    sigma = float(np.median(np.abs(diff))) * 1.4826 + 1e-5
    spike_mask = diff > (3.2 * sigma)
    cleaned = np.where(spike_mask, med, stage1).astype(np.float32)
    med5 = (median_filter(cleaned, size=(5, 5, 1)) if cleaned.ndim == 3 else median_filter(cleaned, size=5)).astype(np.float32)
    star_proxy = np.maximum(original - med5, 0.0)
    halo_gate = np.clip(star_proxy / (np.percentile(star_proxy, 99.0) + 1e-5), 0.0, 1.0)
    out = cleaned * (1.0 - 0.65 * halo_gate) + med5 * (0.65 * halo_gate)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def tiled_blend_apply(
    data: np.ndarray,
    tile_fn: Callable[[np.ndarray], np.ndarray],
    tile_size: int = 256,
    overlap: int = 32,
    guard_margin: int = 0,
    clip_output: bool = True,
) -> tuple[np.ndarray, int]:
    """Run arbitrary tile_fn over overlapping tiles and feather-blend back into float32."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0) if clip_output else data.astype(np.float32, copy=False)
    h, w = work.shape[:2]
    ts = max(32, int(tile_size))
    gm = max(0, int(guard_margin))
    max_ov = (ts // 2 - 1) if gm > 0 else (ts // 3)
    ov = max(8, min(max_ov, int(overlap)))
    if gm > 0 and 2 * gm >= ov:
        raise ValueError(f"guard_margin ({gm}) must satisfy 2 * guard_margin < overlap ({ov})")

    pad_h = max(0, ts - (h + 2 * gm))
    pad_w = max(0, ts - (w + 2 * gm))
    if gm > 0 or pad_h > 0 or pad_w > 0:
        if work.ndim == 2:
            padded = np.pad(work, ((gm, gm + pad_h), (gm, gm + pad_w)), mode="reflect")
        else:
            padded = np.pad(work, ((gm, gm + pad_h), (gm, gm + pad_w), (0, 0)), mode="reflect")
    else:
        padded = work

    ph, pw = padded.shape[:2]
    step = max(16, ts - ov)

    ys = list(range(0, max(1, ph - ts + 1), step))
    if ys[-1] + ts < ph:
        ys.append(ph - ts)
    xs = list(range(0, max(1, pw - ts + 1), step))
    if xs[-1] + ts < pw:
        xs.append(pw - ts)

    acc = np.zeros_like(padded, dtype=np.float64)
    w_sum = np.zeros((ph, pw), dtype=np.float64)
    tiles_run = 0

    from backend.engine.jobs import check_cancel, report_job_progress

    tot_tiles = max(1, len(ys) * len(xs))
    for y0 in ys:
        is_top = y0 == 0
        is_bot = y0 + ts >= ph
        wy = _tile_weight_1d(ts, ov, is_top, is_bot, guard_margin=gm)
        for x0 in xs:
            check_cancel()
            report_job_progress(
                0.15 + 0.75 * ((tiles_run + 1) / tot_tiles),
                "AI 滑窗分块推理",
                f"滑窗 {tiles_run + 1}/{tot_tiles}",
            )
            is_left = x0 == 0
            is_right = x0 + ts >= pw
            wx = _tile_weight_1d(ts, ov, is_left, is_right, guard_margin=gm)
            win = np.outer(wy, wx)

            tile = padded[y0 : y0 + ts, x0 : x0 + ts]
            raw_tile = tile_fn(tile).astype(np.float64)
            out_tile = np.clip(raw_tile, 0.0, 1.0) if clip_output else raw_tile
            if out_tile.ndim == 3:
                acc[y0 : y0 + ts, x0 : x0 + ts] += out_tile * win[..., np.newaxis]
            else:
                acc[y0 : y0 + ts, x0 : x0 + ts] += out_tile * win
            w_sum[y0 : y0 + ts, x0 : x0 + ts] += win
            tiles_run += 1

    denom = w_sum[..., np.newaxis] if padded.ndim == 3 else w_sum
    merged = acc / np.maximum(denom, 1e-8)
    if clip_output:
        merged = np.clip(merged, 0.0, 1.0)
    cropped = merged[gm : gm + h, gm : gm + w].astype(np.float32)
    return cropped, tiles_run


def get_onnx_runtime_info() -> dict[str, Any]:
    """Inspect onnxruntime availability, Apple CoreML EP status, and locally staged .onnx models."""
    models: list[dict[str, Any]] = []
    if MODEL_DIR.exists():
        for p in sorted(MODEL_DIR.glob("*.onnx")):
            models.append(
                {
                    "name": p.name,
                    "size_kb": round(p.stat().st_size / 1024.0, 1),
                }
            )
    if ort is None:
        return {
            "available": False,
            "version": None,
            "providers": [],
            "coreml_available": False,
            "models": models,
            "profiles": AI_MODEL_PROFILES,
        }
    provs = list(ort.get_available_providers())
    return {
        "available": True,
        "version": str(ort.__version__),
        "providers": provs,
        "coreml_available": "CoreMLExecutionProvider" in provs,
        "models": models,
        "profiles": AI_MODEL_PROFILES,
    }


def delete_onnx_model(model_name: str) -> dict[str, Any]:
    """Delete a previously uploaded .onnx model inside MODEL_DIR."""
    safe = Path(model_name).name
    if not safe or not safe.lower().endswith(".onnx"):
        raise ValueError(f"非法模型文件名: {model_name}")
    target = (MODEL_DIR / safe).resolve()
    if target.parent != MODEL_DIR.resolve() or not target.exists():
        raise FileNotFoundError(f"未找到模型文件: {safe}")
    target.unlink()
    return {"deleted": safe}


def _open_session(model_source: bytes | str | Path, prefer_coreml: bool = True):
    if ort is None:
        raise RuntimeError("当前环境未安装 onnxruntime")
    src = str(model_source) if isinstance(model_source, Path) else model_source
    provs = ["CPUExecutionProvider"]
    if prefer_coreml and "CoreMLExecutionProvider" in ort.get_available_providers():
        provs = ["CoreMLExecutionProvider", "CPUExecutionProvider"]
    try:
        sess = ort.InferenceSession(src, providers=provs)
    except Exception:
        sess = ort.InferenceSession(src, providers=["CPUExecutionProvider"])
    active = sess.get_providers()[0] if sess.get_providers() else "CPUExecutionProvider"
    return sess, active


def save_onnx_model(filename: str, raw_bytes: bytes) -> dict[str, Any]:
    """Validate and store a user-supplied .onnx model under models/."""
    if not raw_bytes:
        raise ValueError("空模型文件")
    sess, _ = _open_session(raw_bytes, prefer_coreml=False)
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename).name).strip("._") or "model.onnx"
    if not safe.lower().endswith(".onnx"):
        safe += ".onnx"
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    dest = MODEL_DIR / safe
    dest.write_bytes(raw_bytes)
    return {
        "name": safe,
        "size_kb": round(len(raw_bytes) / 1024.0, 1),
        "inputs": [{"name": i.name, "shape": list(i.shape)} for i in sess.get_inputs()],
        "outputs": [{"name": o.name, "shape": list(o.shape)} for o in sess.get_outputs()],
    }


def _build_cond_batch(cond_meta: Any, cond_vec: Sequence[float] | None, batch_size: int) -> np.ndarray:
    c_shape = list(cond_meta.shape)
    inferred_dim = int(c_shape[1]) if (len(c_shape) >= 2 and isinstance(c_shape[1], int)) else None
    if cond_vec is not None:
        vals = [float(v) for v in cond_vec]
    elif inferred_dim == 2:
        vals = [1.0, 0.65]
    elif inferred_dim == 3:
        vals = [1.0, 0.85, 0.65]
    elif inferred_dim is not None and inferred_dim > 0:
        vals = [1.0] * inferred_dim
    else:
        vals = [1.0]
    row = np.array([vals], dtype=np.float32)
    return np.repeat(row, batch_size, axis=0)


def run_onnx_tiled(
    data: np.ndarray,
    model_source: bytes | str | Path,
    tile_size: int = 256,
    overlap: int = 32,
    prefer_coreml: bool = True,
    blend_amount: float = 1.0,
    pre_stretch: bool = False,
    target_bg: float = 0.22,
    guard_margin: int = 0,
    auto_linear_norm: bool = False,
    cond_vec: Sequence[float] | None = None,
    cond_input_name: str | None = None,
    per_channel_mono: bool = True,
    task: str | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Run tiled float32 inference using an ONNX model with optional CoreML acceleration & invertible normalization."""
    from backend.engine.stf import (
        apply_stf_params,
        compute_invertible_prestretch_params,
        inverse_stf_params,
    )

    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    ps_params: dict[str, list[float]] | None = None
    norm_params: list[tuple[float, float, float, float]] | None = None
    domain_info: dict[str, Any] | None = None
    eff_cond_vec = [float(v) for v in cond_vec] if cond_vec is not None else None
    min_dyn_snr: float | None = None
    deconv_damped = False
    infer_input = work
    is_stretched = bool(domain_info is not None and domain_info.get("is_likely_stretched"))
    eff_task_low = (task or "").lower()
    if auto_linear_norm:
        domain_info = detect_input_domain(work)
        is_stretched = bool(domain_info.get("is_likely_stretched"))
        infer_input, norm_params = _normalize_linear_for_ai(work)
        min_dyn_snr = min(float(p[3]) for p in norm_params)
        if eff_task_low == "deconv":
            base_c = list(eff_cond_vec) if eff_cond_vec is not None else [1.0, 0.85, 0.65]
            if len(base_c) >= 3:
                if min_dyn_snr < 15.0:
                    damp = float(np.clip((min_dyn_snr - 4.0) / 11.0, 0.0, 1.0))
                    if is_stretched:
                        damp = min(damp, 0.45)
                    c_eff = base_c[0] * float(np.clip(min_dyn_snr / 6.0, 0.25, 1.0)) if min_dyn_snr < 6.0 else base_c[0]
                    eff_cond_vec = [c_eff, base_c[1] * damp, base_c[2] * damp]
                    deconv_damped = True
                elif is_stretched:
                    eff_cond_vec = [base_c[0], base_c[1] * 0.45, base_c[2] * 0.45]
                    deconv_damped = True
    elif pre_stretch:
        ps_params = compute_invertible_prestretch_params(work, target_bg=target_bg, linked=True)
        infer_input = apply_stf_params(work, ps_params)

    sess, active_provider = _open_session(model_source, prefer_coreml=prefer_coreml)
    inputs_meta = sess.get_inputs()
    inp_meta = inputs_meta[0]
    out_meta = sess.get_outputs()[0]
    cond_meta: Any = None
    if len(inputs_meta) > 1:
        if cond_input_name:
            for item in inputs_meta[1:]:
                if item.name == cond_input_name:
                    cond_meta = item
                    break
        if cond_meta is None:
            cond_meta = inputs_meta[1]

    in_shape = list(inp_meta.shape)

    # Detect layout (NCHW vs NHWC) and fixed spatial size if non-dynamic
    layout = "NCHW"
    expected_c = 3 if infer_input.ndim == 3 else 1
    eff_ts = int(tile_size)
    if len(in_shape) == 4:
        c1, c3 = in_shape[1], in_shape[3]
        if isinstance(c3, int) and c3 in (1, 3) and not (isinstance(c1, int) and c1 in (1, 3)):
            layout = "NHWC"
            expected_c = c3
            if isinstance(in_shape[1], int) and in_shape[1] >= 32:
                eff_ts = in_shape[1]
        else:
            layout = "NCHW"
            if isinstance(c1, int) and c1 in (1, 3):
                expected_c = c1
            if isinstance(in_shape[2], int) and in_shape[2] >= 32:
                eff_ts = in_shape[2]

    def _infer_tile(tile: np.ndarray) -> np.ndarray:
        was_mono = tile.ndim == 2
        if expected_c == 1 and not was_mono and per_channel_mono:
            # Run each RGB channel independently in one batched ORT pass to preserve chromaticity
            n_ch = tile.shape[2]
            if layout == "NCHW":
                arr = np.transpose(tile, (2, 0, 1))[:, np.newaxis, :, :].astype(np.float32)
            else:
                arr = np.transpose(tile, (2, 0, 1))[:, :, :, np.newaxis].astype(np.float32)
            feed: dict[str, Any] = {inp_meta.name: arr}
            if cond_meta is not None:
                feed[cond_meta.name] = _build_cond_batch(cond_meta, eff_cond_vec, n_ch)
            pred = sess.run([out_meta.name], feed)[0]
            if layout == "NCHW":
                out_arr = np.transpose(pred[:, 0, :, :], (1, 2, 0))
            else:
                out_arr = np.transpose(pred[:, :, :, 0], (1, 2, 0))
            if not auto_linear_norm:
                out_arr = np.clip(out_arr, 0.0, 1.0)
            return out_arr.astype(np.float32, copy=False)

        t_in = tile
        if expected_c == 3 and was_mono:
            t_in = np.repeat(t_in[..., np.newaxis], 3, axis=2)
        elif expected_c == 1 and not was_mono:
            t_in = (0.2126 * t_in[..., 0] + 0.7152 * t_in[..., 1] + 0.0722 * t_in[..., 2]).astype(np.float32)

        if layout == "NCHW":
            arr = (
                t_in[np.newaxis, np.newaxis, :, :]
                if t_in.ndim == 2
                else np.transpose(t_in, (2, 0, 1))[np.newaxis, :, :, :]
            ).astype(np.float32)
        else:
            arr = (
                t_in[np.newaxis, :, :, np.newaxis]
                if t_in.ndim == 2
                else t_in[np.newaxis, :, :, :]
            ).astype(np.float32)

        feed = {inp_meta.name: arr}
        if cond_meta is not None:
            feed[cond_meta.name] = _build_cond_batch(cond_meta, eff_cond_vec, 1)
        pred = sess.run([out_meta.name], feed)[0]
        if layout == "NCHW":
            out_arr = np.transpose(pred[0], (1, 2, 0)) if pred.ndim == 4 else pred[0]
        else:
            out_arr = pred[0]

        if out_arr.ndim == 3 and out_arr.shape[2] == 1:
            out_arr = out_arr[..., 0]
        if was_mono and out_arr.ndim == 3:
            out_arr = (0.2126 * out_arr[..., 0] + 0.7152 * out_arr[..., 1] + 0.0722 * out_arr[..., 2]).astype(np.float32)
        elif not was_mono and out_arr.ndim == 2:
            out_arr = np.repeat(out_arr[..., np.newaxis], 3, axis=2)
        if not auto_linear_norm:
            out_arr = np.clip(out_arr, 0.0, 1.0)
        return out_arr.astype(np.float32, copy=False)

    merged, tiles_run = tiled_blend_apply(
        infer_input,
        _infer_tile,
        tile_size=eff_ts,
        overlap=overlap,
        guard_margin=guard_margin,
        clip_output=not auto_linear_norm,
    )
    if norm_params is not None:
        denorm = _denormalize_linear_from_ai(merged, norm_params)
        if eff_task_low in ("starless", "starsep"):
            if denorm.ndim == 2:
                min_in = float(np.min(work))
                if min_in >= 0.0:
                    floor_val = np.float32(max(0.0, min_in - 2.0 * float(norm_params[0][2])))
                    denorm = np.maximum(denorm, floor_val)
            else:
                for idx in range(denorm.shape[2]):
                    ch_in = work[:, :, idx]
                    min_in = float(np.min(ch_in))
                    if min_in >= 0.0:
                        floor_val = np.float32(max(0.0, min_in - 2.0 * float(norm_params[idx][2])))
                        denorm[:, :, idx] = np.maximum(denorm[:, :, idx], floor_val)
        elif eff_task_low == "deconv" and ((min_dyn_snr is not None and min_dyn_snr < 15.0) or is_stretched):
            if denorm.ndim == 2:
                max_in = float(np.max(work))
                min_in = float(np.min(work))
                bg_i, _, sig_i, _ = norm_params[0]
                hi_cap = max_in + 0.25 * max(max_in - bg_i, 0.0)
                lo_cap = min_in - 3.0 * sig_i
                denorm = np.clip(denorm, lo_cap, hi_cap)
            else:
                for idx in range(denorm.shape[2]):
                    ch_in = work[:, :, idx]
                    max_in = float(np.max(ch_in))
                    min_in = float(np.min(ch_in))
                    bg_i, _, sig_i, _ = norm_params[idx]
                    hi_cap = max_in + 0.25 * max(max_in - bg_i, 0.0)
                    lo_cap = min_in - 3.0 * sig_i
                    denorm[:, :, idx] = np.clip(denorm[:, :, idx], lo_cap, hi_cap)
        merged = np.clip(denorm, 0.0, 1.0).astype(np.float32)
    elif ps_params is not None:
        merged = inverse_stf_params(merged, ps_params)
    amt = float(np.clip(blend_amount, 0.0, 1.0))
    blended = np.clip(work * (1.0 - amt) + merged * amt, 0.0, 1.0).astype(np.float32)
    meta: dict[str, Any] = {
        "engine": "onnxruntime",
        "provider": active_provider,
        "layout": layout,
        "tile_size": eff_ts,
        "overlap": int(overlap),
        "guard_margin": int(guard_margin),
        "tiles_run": tiles_run,
        "pre_stretch": bool(pre_stretch and not auto_linear_norm),
        "auto_linear_norm": bool(auto_linear_norm),
        "per_channel_mono": bool(per_channel_mono),
    }
    if domain_info is not None:
        meta["domain_check"] = domain_info
        meta["warnings"] = list(domain_info["warnings"])
    if min_dyn_snr is not None:
        meta["dynamic_snr"] = round(float(min_dyn_snr), 3)
    if deconv_damped:
        meta["deconv_damped"] = True
    if cond_meta is not None:
        meta["cond_vec"] = [float(v) for v in _build_cond_batch(cond_meta, eff_cond_vec, 1)[0]]
    if ps_params is not None:
        meta["pre_stretch_midtones"] = ps_params["midtones"]
    return blended, meta


def run_ai_task(
    data: np.ndarray,
    task: str = "starless",
    model_name: str = "builtin",
    tile_size: int | None = None,
    overlap: int | None = None,
    blend_amount: float = 1.0,
    prefer_coreml: bool = True,
    pre_stretch: bool = False,
    profile: str | None = None,
    target_bg: float = 0.22,
    cond_vec: Sequence[float] | None = None,
    guard_margin: int | None = None,
    auto_linear_norm: bool | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Run local ONNX tiled inference or builtin physical fallback engine."""
    from backend.engine.stf import (
        apply_stf_params,
        compute_invertible_prestretch_params,
        inverse_stf_params,
    )

    discover_external_ai_manifests()
    prof = AI_MODEL_PROFILES.get(profile) if profile else None
    eff_task = task
    eff_pre = pre_stretch
    eff_bg = target_bg
    two_stage = False
    ext_onnx_path: str | None = None
    if prof is not None:
        eff_task = str(prof.get("task", task or "starless"))
        if not pre_stretch:
            eff_pre = bool(prof.get("pre_stretch", False))
        eff_bg = float(prof.get("target_bg", target_bg))
        two_stage = bool(prof.get("two_stage_residual", False))
        if prof.get("onnx_path"):
            ext_onnx_path = str(prof["onnx_path"])

    eff_ts = int(tile_size) if tile_size is not None else int(prof.get("tile_size", 256) if prof else 256)
    eff_ov = int(overlap) if overlap is not None else int(prof.get("overlap", 32) if prof else 32)
    eff_gm = int(guard_margin) if guard_margin is not None else int(prof.get("guard_margin", 0) if prof else 0)
    eff_auto_norm = bool(auto_linear_norm) if auto_linear_norm is not None else bool(prof.get("auto_linear_norm", False) if prof else False)
    eff_cond = (
        [float(v) for v in cond_vec]
        if cond_vec is not None
        else (list(prof["default_cond"]) if prof and prof.get("default_cond") is not None else None)
    )
    eff_cond_name = str(prof["cond_input_name"]) if prof and prof.get("cond_input_name") else None
    eff_prefer_coreml = prefer_coreml if (prof is None or "prefer_coreml_ep" not in prof) else bool(prof["prefer_coreml_ep"])

    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    mname = (model_name or "builtin").strip()
    if ext_onnx_path and mname == "builtin" and Path(ext_onnx_path).exists():
        mname = ext_onnx_path
    elif mname == "builtin" and prof and prof.get("default_filename"):
        cand_path = MODEL_DIR / str(prof["default_filename"])
        if cand_path.exists():
            mname = str(cand_path)

    if mname and mname != "builtin":
        mpath = Path(mname)
        if not mpath.exists():
            mpath = MODEL_DIR / Path(mname).name
        if not mpath.exists():
            raise FileNotFoundError(f"未找到 ONNX 模型: {mname}")
        out_onnx, meta_onnx = run_onnx_tiled(
            work,
            mpath,
            tile_size=eff_ts,
            overlap=eff_ov,
            prefer_coreml=eff_prefer_coreml,
            blend_amount=blend_amount,
            pre_stretch=eff_pre,
            target_bg=eff_bg,
            guard_margin=eff_gm,
            auto_linear_norm=eff_auto_norm,
            cond_vec=eff_cond,
            cond_input_name=eff_cond_name,
            task=eff_task,
        )
        if two_stage:
            out_onnx = _clean_stage2_micro_star_residuals(out_onnx, work)
        meta_onnx["profile"] = profile or "custom"
        meta_onnx["task"] = eff_task
        meta_onnx["two_stage_residual"] = two_stage
        meta_onnx["fallback_used"] = False
        return out_onnx, meta_onnx

    t_norm = (eff_task or "starless").lower()
    if t_norm == "deconv":
        from backend.engine.bxt_lite import bxt_lite_deconvolution

        c_vals = eff_cond or [1.0, 0.85, 0.65]
        s_star = float(c_vals[1]) if len(c_vals) > 1 else 0.45
        s_non = float(c_vals[2]) if len(c_vals) > 2 else 0.40
        corr_only = (len(c_vals) >= 3) and (s_star <= 1e-4 and s_non <= 1e-4)
        out_bxt, bxt_meta = bxt_lite_deconvolution(
            work,
            correct_only=corr_only,
            sharpen_stars=s_star,
            sharpen_nonstellar=s_non,
        )
        amt = float(np.clip(blend_amount, 0.0, 1.0))
        blended_bxt = np.clip(work * (1.0 - amt) + out_bxt * amt, 0.0, 1.0).astype(np.float32)
        return blended_bxt, {
            "engine": "builtin_bxt_lite",
            "task": "deconv",
            "profile": profile or "custom",
            "fallback_used": True,
            **bxt_meta,
        }

    from backend.engine.background import gradient_correction
    from backend.engine.denoise_sharpen import mmt_denoise, separate_stars, unsharp_mask

    ps_params: dict[str, list[float]] | None = None
    infer_input = work
    if eff_pre:
        ps_params = compute_invertible_prestretch_params(work, target_bg=eff_bg, linked=True)
        infer_input = apply_stf_params(work, ps_params)

    if t_norm == "denoise":
        fn = lambda tile: mmt_denoise(tile, n_layers=3, amount=0.6)
    elif t_norm == "sharpen":
        fn = lambda tile: unsharp_mask(tile, sigma=1.6, amount=0.65, threshold=0.005, luminance_only=True)
    elif t_norm == "bg_extract":
        fn = lambda tile: gradient_correction(tile, scale=4.0, smoothness=0.6, structure_protection=0.8)[0]
    else:
        t_norm = "starless"
        fn = lambda tile: separate_stars(tile, sensitivity=3.5, halo_radius=3)[0]

    merged, tiles_run = tiled_blend_apply(infer_input, fn, tile_size=eff_ts, overlap=eff_ov)
    if ps_params is not None:
        merged = inverse_stf_params(merged, ps_params)
    if two_stage:
        merged = _clean_stage2_micro_star_residuals(merged, work)
    amt = float(np.clip(blend_amount, 0.0, 1.0))
    blended = np.clip(work * (1.0 - amt) + merged * amt, 0.0, 1.0).astype(np.float32)
    meta: dict[str, Any] = {
        "engine": "builtin_tiled",
        "task": t_norm,
        "profile": profile or "custom",
        "tile_size": int(eff_ts),
        "overlap": int(eff_ov),
        "tiles_run": tiles_run,
        "pre_stretch": bool(eff_pre),
        "two_stage_residual": two_stage,
        "fallback_used": True,
    }
    if ps_params is not None:
        meta["pre_stretch_midtones"] = ps_params["midtones"]
    return blended, meta


OPEN_SOURCE_MODEL_HUB: list[dict[str, str]] = [
    {
        "id": "graxpert_denoise_v3",
        "name": "GraXpert AI Denoise v3.0.2 (.onnx)",
        "profile": "graxpert_denoise",
        "task": "denoise",
        "filename": "graxpert_denoise_v3.0.2.onnx",
        "url": "https://github.com/Steffenhir/GraXpert/releases/download/3.0.2/denoise_ai_v3.0.2.onnx",
        "description": "开源深空卷积神经网络降噪权重（需配合 CoreML/ONNX 分块宿主与可逆 MTF 预拉伸）",
    },
    {
        "id": "graxpert_bg_v1",
        "name": "GraXpert AI Background Extraction v1.0.1 (.onnx)",
        "profile": "graxpert_bg",
        "task": "bg_extract",
        "filename": "graxpert_bg_v1.0.1.onnx",
        "url": "https://github.com/Steffenhir/GraXpert/releases/download/3.0.2/bge_ai_v1.0.1.onnx",
        "description": "开源神经网络背景光害提取模型，免手选控制点剥离非均匀渐变",
    },
    {
        "id": "cosmic_clarity_denoise_v6",
        "name": "Seti Astro CosmicClarity Denoise (.onnx)",
        "profile": "cosmic_clarity_denoise",
        "task": "denoise",
        "filename": "cosmic_clarity_denoise.onnx",
        "url": "",
        "description": "Seti Astro CosmicClarity 开源深空降噪模型 Profile（支持本地导入或 .astrolab_ai.json 热插拔）",
    },
    {
        "id": "cosmic_clarity_sharpen_v6",
        "name": "Seti Astro CosmicClarity Sharpen (.onnx)",
        "profile": "cosmic_clarity_sharpen",
        "task": "sharpen",
        "filename": "cosmic_clarity_sharpen.onnx",
        "url": "",
        "description": "Seti Astro CosmicClarity 开源星点与非恒星联合锐化 Profile（支持本地导入或 .astrolab_ai.json 热插拔）",
    },
    {
        "id": "cosmic_clarity_starless_v6",
        "name": "Seti Astro CosmicClarity StarRemoval (.onnx)",
        "profile": "cosmic_clarity_starless",
        "task": "starless",
        "filename": "cosmic_clarity_starless.onnx",
        "url": "",
        "description": "Seti Astro CosmicClarity 开源星云无损去星 Profile（可配合 two_stage_starless 二次残差清扫）",
    },
    {
        "id": "openastroai_denoise_v1",
        "name": "OpenAstroAI Denoise v1.2.0 (.onnx)",
        "profile": "openastroai_denoise",
        "task": "denoise",
        "filename": "AstroDenoiseNAFNet_fp32.onnx",
        "url": "https://github.com/HainaHuang729/OpenAstroAI/releases/download/v1.2.0/AstroDenoiseNAFNet_fp32.onnx",
        "sha256": "628756a2e3a267a071361c4257b32b58308691f56b7dd895df0f295529be1a60",
        "description": "OpenAstroAI v1.2.0 Asinh 域测光守恒与针尖星保真降噪网络（+5.09 dB vs TGV，默认 detail=0.65）",
    },
    {
        "id": "openastroai_starsep_v1",
        "name": "OpenAstroAI StarSep v1.2.0 (.onnx)",
        "profile": "openastroai_starsep",
        "task": "starless",
        "filename": "AstroStarSepNet_fp32.onnx",
        "url": "https://github.com/HainaHuang729/OpenAstroAI/releases/download/v1.2.0/AstroStarSepNet_fp32.onnx",
        "sha256": "3045206f9ccf28e43a513c5f5a1717aba1bd7ee34292577b58af13ba0a1991cc",
        "description": "OpenAstroAI v1.2.0 严格可逆双分支去星与银河无黑洞连续谱填补网络（ObsCU 星系核误删 0.27%）",
    },
    {
        "id": "openastroai_deconv_v1",
        "name": "OpenAstroAI Deconv v1.2.0 (.onnx)",
        "profile": "openastroai_deconv",
        "task": "deconv",
        "filename": "AstroDeconvNAFNet_fp32.onnx",
        "url": "https://github.com/HainaHuang729/OpenAstroAI/releases/download/v1.2.0/AstroDeconvNAFNet_fp32.onnx",
        "sha256": "3c900af22a47a8b98e45f988956c78d3eeb7b238616674f022eebb3e3569bd33",
        "description": "OpenAstroAI v1.2.0 空变 PSF 彗差修复与低 SNR / 拉伸态双重护栏反卷积网络（R=0.9878，假星率 0%）",
    },
]


def download_onnx_model(
    model_id: str | None = None,
    url: str | None = None,
    filename: str | None = None,
    timeout: float = 60.0,
    fetcher: Callable[[str], bytes] | None = None,
) -> dict[str, Any]:
    """Download, validate via onnxruntime (and optional SHA-256), and save an open-source ONNX model into models/."""
    entry: dict[str, str] | None = None
    if model_id:
        for item in OPEN_SOURCE_MODEL_HUB:
            if item["id"] == model_id:
                entry = item
                break
        if entry is None:
            raise ValueError(f"未知预置开源模型 ID: {model_id}")

    src_url = (url or (entry["url"] if entry else "")).strip()
    if not src_url.lower().startswith("https://"):
        raise ValueError("出于安全要求，仅允许从 HTTPS 源下载 .onnx 模型")
    fname = (filename or (entry["filename"] if entry else "") or Path(src_url.split("?")[0]).name or "downloaded.onnx").strip()

    if fetcher is not None:
        raw = fetcher(src_url)
    else:
        req = urllib.request.Request(src_url, headers={"User-Agent": "AstroLab/11.5"})
        with urllib.request.urlopen(req, timeout=float(timeout)) as resp:
            raw = resp.read()
        expected_sha = (entry.get("sha256", "") if entry else "").strip().lower()
        if expected_sha:
            actual_sha = hashlib.sha256(raw).hexdigest().lower()
            if actual_sha != expected_sha:
                raise ValueError(
                    f"模型校验失败 SHA-256 不匹配: expected {expected_sha}, got {actual_sha}"
                )

    meta = save_onnx_model(fname, raw)
    return {
        "model": meta,
        "source_url": src_url,
        "model_id": model_id,
        "profile": entry["profile"] if entry else "custom",
    }
