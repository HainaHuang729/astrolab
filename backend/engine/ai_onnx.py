"""Local ONNX Runtime / CoreML Tiled Blending Inference Host for AstroLab v6.0."""

from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path
from typing import Any, Callable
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
        "pre_stretch": bool(spec.get("pre_stretch", False)),
        "target_bg": float(spec.get("target_bg", 0.22)),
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


def _tile_weight_1d(length: int, overlap: int, is_start: bool, is_end: bool) -> np.ndarray:
    w = np.ones(length, dtype=np.float64)
    ov = min(int(overlap), length // 2)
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
) -> tuple[np.ndarray, int]:
    """Run arbitrary tile_fn over overlapping tiles and feather-blend back into float32 [0, 1]."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    h, w = work.shape[:2]
    ts = max(32, int(tile_size))
    ov = max(8, min(ts // 3, int(overlap)))

    pad_h = max(0, ts - h)
    pad_w = max(0, ts - w)
    if pad_h > 0 or pad_w > 0:
        if work.ndim == 2:
            padded = np.pad(work, ((0, pad_h), (0, pad_w)), mode="reflect")
        else:
            padded = np.pad(work, ((0, pad_h), (0, pad_w), (0, 0)), mode="reflect")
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
        wy = _tile_weight_1d(ts, ov, is_top, is_bot)
        for x0 in xs:
            check_cancel()
            report_job_progress(
                0.15 + 0.75 * ((tiles_run + 1) / tot_tiles),
                "AI 滑窗分块推理",
                f"滑窗 {tiles_run + 1}/{tot_tiles}",
            )
            is_left = x0 == 0
            is_right = x0 + ts >= pw
            wx = _tile_weight_1d(ts, ov, is_left, is_right)
            win = np.outer(wy, wx)

            tile = padded[y0 : y0 + ts, x0 : x0 + ts]
            out_tile = np.clip(tile_fn(tile).astype(np.float64), 0.0, 1.0)
            if out_tile.ndim == 3:
                acc[y0 : y0 + ts, x0 : x0 + ts] += out_tile * win[..., np.newaxis]
            else:
                acc[y0 : y0 + ts, x0 : x0 + ts] += out_tile * win
            w_sum[y0 : y0 + ts, x0 : x0 + ts] += win
            tiles_run += 1

    denom = w_sum[..., np.newaxis] if padded.ndim == 3 else w_sum
    merged = np.clip(acc / np.maximum(denom, 1e-8), 0.0, 1.0).astype(np.float32)
    return merged[:h, :w], tiles_run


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


def run_onnx_tiled(
    data: np.ndarray,
    model_source: bytes | str | Path,
    tile_size: int = 256,
    overlap: int = 32,
    prefer_coreml: bool = True,
    blend_amount: float = 1.0,
    pre_stretch: bool = False,
    target_bg: float = 0.22,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Run tiled float32 inference using an ONNX model with optional CoreML acceleration & invertible MTF pre-stretch."""
    from backend.engine.stf import (
        apply_stf_params,
        compute_invertible_prestretch_params,
        inverse_stf_params,
    )

    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    ps_params: dict[str, list[float]] | None = None
    infer_input = work
    if pre_stretch:
        ps_params = compute_invertible_prestretch_params(work, target_bg=target_bg, linked=True)
        infer_input = apply_stf_params(work, ps_params)

    sess, active_provider = _open_session(model_source, prefer_coreml=prefer_coreml)
    inp_meta = sess.get_inputs()[0]
    out_meta = sess.get_outputs()[0]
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

        pred = sess.run([out_meta.name], {inp_meta.name: arr})[0]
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
        return np.clip(out_arr.astype(np.float32, copy=False), 0.0, 1.0)

    merged, tiles_run = tiled_blend_apply(infer_input, _infer_tile, tile_size=eff_ts, overlap=overlap)
    if ps_params is not None:
        merged = inverse_stf_params(merged, ps_params)
    amt = float(np.clip(blend_amount, 0.0, 1.0))
    blended = np.clip(work * (1.0 - amt) + merged * amt, 0.0, 1.0).astype(np.float32)
    meta: dict[str, Any] = {
        "engine": "onnxruntime",
        "provider": active_provider,
        "layout": layout,
        "tile_size": eff_ts,
        "overlap": int(overlap),
        "tiles_run": tiles_run,
        "pre_stretch": bool(pre_stretch),
    }
    if ps_params is not None:
        meta["pre_stretch_midtones"] = ps_params["midtones"]
    return blended, meta


def run_ai_task(
    data: np.ndarray,
    task: str = "starless",
    model_name: str = "builtin",
    tile_size: int = 256,
    overlap: int = 32,
    blend_amount: float = 1.0,
    prefer_coreml: bool = True,
    pre_stretch: bool = False,
    profile: str | None = None,
    target_bg: float = 0.22,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Run local ONNX tiled inference or builtin tiled AI-parity engine with optional invertible MTF pre-stretch."""
    from backend.engine.stf import (
        apply_stf_params,
        compute_invertible_prestretch_params,
        inverse_stf_params,
    )

    discover_external_ai_manifests()
    eff_task = task
    eff_pre = pre_stretch
    eff_bg = target_bg
    two_stage = False
    ext_onnx_path: str | None = None
    if profile and profile in AI_MODEL_PROFILES:
        prof = AI_MODEL_PROFILES[profile]
        eff_task = str(prof.get("task", task or "starless"))
        if not pre_stretch:
            eff_pre = bool(prof.get("pre_stretch", False))
        eff_bg = float(prof.get("target_bg", target_bg))
        two_stage = bool(prof.get("two_stage_residual", False))
        if prof.get("onnx_path"):
            ext_onnx_path = str(prof["onnx_path"])

    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    mname = (model_name or "builtin").strip()
    if ext_onnx_path and mname == "builtin" and Path(ext_onnx_path).exists():
        mname = ext_onnx_path
    if mname and mname != "builtin":
        mpath = Path(mname)
        if not mpath.exists():
            mpath = MODEL_DIR / Path(mname).name
        if not mpath.exists():
            raise FileNotFoundError(f"未找到 ONNX 模型: {mname}")
        out_onnx, meta_onnx = run_onnx_tiled(
            work,
            mpath,
            tile_size=tile_size,
            overlap=overlap,
            prefer_coreml=prefer_coreml,
            blend_amount=blend_amount,
            pre_stretch=eff_pre,
            target_bg=eff_bg,
        )
        if two_stage:
            out_onnx = _clean_stage2_micro_star_residuals(out_onnx, work)
        meta_onnx["profile"] = profile or "custom"
        meta_onnx["two_stage_residual"] = two_stage
        return out_onnx, meta_onnx

    from backend.engine.background import gradient_correction
    from backend.engine.denoise_sharpen import mmt_denoise, separate_stars, unsharp_mask

    ps_params: dict[str, list[float]] | None = None
    infer_input = work
    if eff_pre:
        ps_params = compute_invertible_prestretch_params(work, target_bg=eff_bg, linked=True)
        infer_input = apply_stf_params(work, ps_params)

    t_norm = (eff_task or "starless").lower()
    if t_norm == "denoise":
        fn = lambda tile: mmt_denoise(tile, n_layers=3, amount=0.6)
    elif t_norm == "sharpen":
        fn = lambda tile: unsharp_mask(tile, sigma=1.6, amount=0.65, threshold=0.005, luminance_only=True)
    elif t_norm == "bg_extract":
        fn = lambda tile: gradient_correction(tile, scale=4.0, smoothness=0.6, structure_protection=0.8)[0]
    else:
        t_norm = "starless"
        fn = lambda tile: separate_stars(tile, sensitivity=3.5, halo_radius=3)[0]

    merged, tiles_run = tiled_blend_apply(infer_input, fn, tile_size=tile_size, overlap=overlap)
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
        "tile_size": int(tile_size),
        "overlap": int(overlap),
        "tiles_run": tiles_run,
        "pre_stretch": bool(eff_pre),
        "two_stage_residual": two_stage,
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
]


def download_onnx_model(
    model_id: str | None = None,
    url: str | None = None,
    filename: str | None = None,
    timeout: float = 60.0,
    fetcher: Callable[[str], bytes] | None = None,
) -> dict[str, Any]:
    """Download, validate via onnxruntime, and save an open-source ONNX model into models/."""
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
        req = urllib.request.Request(src_url, headers={"User-Agent": "AstroLab/8.5"})
        with urllib.request.urlopen(req, timeout=float(timeout)) as resp:
            raw = resp.read()

    meta = save_onnx_model(fname, raw)
    return {
        "model": meta,
        "source_url": src_url,
        "model_id": model_id,
        "profile": entry["profile"] if entry else "custom",
    }
