"""Planetary / Lunar / Solar Lucky Imaging Pipeline for AstroLab v9.5.

Implements:
1. Standard 178-byte LuCam `.SER` v3 header parser/writer + `np.memmap` zero-copy frame reader
   (8-bit & 16-bit Mono / Bayer CFA / RGB / BGR), plus `.AVI` / `.MP4` OpenCV stream reader.
2. Atmospheric seeing sharpness evaluator (Sobel/Tenengrad + Laplacian energy normalized by mean flux)
   and Top-N% frame selection (`rank_and_select_lucky_frames`).
3. Global subpixel registration (`cv2.phaseCorrelate` with Hanning window) + AutoStakkert!-style
   overlapping Multi-Point Local Alignment Grid (`AP Grid`) de-warping & quality-weighted stacking.
4. RegiStax-style 4-layer dyadic Gaussian wavelet sharpening + RGB atmospheric dispersion auto-alignment.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np

from backend.engine.jobs import check_cancel, report_job_progress

SER_HEADER_BYTES = 178
SER_MAGIC = b"LUCAM-RECORDER"

SER_MONO = 0
SER_BAYER_RGGB = 8
SER_BAYER_GRBG = 9
SER_BAYER_GBRG = 10
SER_BAYER_BGGR = 11
SER_RGB = 100
SER_BGR = 101


@dataclass(frozen=True)
class SERHeader:
    file_id: str
    lu_id: int
    color_id: int
    little_endian: int
    image_width: int
    image_height: int
    pixel_depth: int
    frame_count: int
    observer: str
    instrument: str
    telescope: str
    date_time: int
    date_time_utc: int

    @property
    def channels(self) -> int:
        return 3 if self.color_id in (SER_RGB, SER_BGR) else 1

    @property
    def bytes_per_sample(self) -> int:
        return 2 if self.pixel_depth > 8 else 1

    @property
    def frame_bytes(self) -> int:
        return self.image_width * self.image_height * self.channels * self.bytes_per_sample


def parse_ser_header(raw_178: bytes) -> SERHeader:
    if len(raw_178) < SER_HEADER_BYTES:
        raise ValueError(f"SER 文件头不足 178 字节 (实际 {len(raw_178)}B)")
    file_id = raw_178[:14].decode("ascii", errors="ignore").strip("\x00 ")
    if not file_id.startswith("LUCAM"):
        raise ValueError(f"非标准 SER 头部标识: {file_id!r}")
    lu_id, color_id, little_endian, width, height, depth, count = struct.unpack("<7i", raw_178[14:42])
    observer = raw_178[42:82].decode("utf-8", errors="ignore").strip("\x00 ")
    instrument = raw_178[82:122].decode("utf-8", errors="ignore").strip("\x00 ")
    telescope = raw_178[122:162].decode("utf-8", errors="ignore").strip("\x00 ")
    dt_local, dt_utc = struct.unpack("<2q", raw_178[162:178])
    return SERHeader(
        file_id=file_id,
        lu_id=lu_id,
        color_id=color_id,
        little_endian=little_endian,
        image_width=width,
        image_height=height,
        pixel_depth=depth,
        frame_count=count,
        observer=observer,
        instrument=instrument,
        telescope=telescope,
        date_time=dt_local,
        date_time_utc=dt_utc,
    )


def build_ser_header_bytes(
    width: int,
    height: int,
    frame_count: int,
    pixel_depth: int = 16,
    color_id: int = SER_MONO,
    observer: str = "AstroLab",
    instrument: str = "PlanetaryCam",
    telescope: str = "AppleSilicon-OTA",
) -> bytes:
    hdr = bytearray(SER_HEADER_BYTES)
    hdr[:14] = SER_MAGIC.ljust(14, b"\x00")
    struct.pack_into("<7i", hdr, 14, 0, int(color_id), 1, int(width), int(height), int(pixel_depth), int(frame_count))
    hdr[42:82] = observer.encode("ascii", errors="ignore")[:40].ljust(40, b"\x00")
    hdr[82:122] = instrument.encode("ascii", errors="ignore")[:40].ljust(40, b"\x00")
    hdr[122:162] = telescope.encode("ascii", errors="ignore")[:40].ljust(40, b"\x00")
    struct.pack_into("<2q", hdr, 162, 0, 0)
    return bytes(hdr)


def write_ser_bytes(frames: Sequence[np.ndarray], pixel_depth: int = 16) -> bytes:
    if not frames:
        raise ValueError("写入 SER 至少需要 1 帧图像")
    first = np.asarray(frames[0], dtype=np.float32)
    h, w = first.shape[:2]
    is_rgb = first.ndim == 3 and first.shape[2] == 3
    color_id = SER_RGB if is_rgb else SER_MONO
    hdr = build_ser_header_bytes(w, h, len(frames), pixel_depth=pixel_depth, color_id=color_id)
    out = bytearray(hdr)
    scale = 65535.0 if pixel_depth > 8 else 255.0
    dtype = "<u2" if pixel_depth > 8 else "u1"
    for f in frames:
        arr = np.clip(np.asarray(f, dtype=np.float32), 0.0, 1.0)
        q = np.round(arr * scale).astype(dtype)
        out.extend(q.tobytes())
    return bytes(out)


def write_ser_file(path: str | Path, frames: Sequence[np.ndarray], pixel_depth: int = 16) -> Path:
    dst = Path(path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(write_ser_bytes(frames, pixel_depth=pixel_depth))
    return dst


class SERSequenceReader:
    """Zero-copy `np.memmap` streaming reader for 8/16-bit `.SER` planetary video files."""

    def __init__(self, source: str | Path | bytes, debayer_cfa: bool = True) -> None:
        self.debayer_cfa = debayer_cfa
        if isinstance(source, (str, Path)):
            p = Path(source)
            with open(p, "rb") as fp:
                self.header = parse_ser_header(fp.read(SER_HEADER_BYTES))
            dtype = "<u2" if self.header.pixel_depth > 8 else np.uint8
            shape = (
                (self.header.frame_count, self.header.image_height, self.header.image_width, 3)
                if self.header.channels == 3
                else (self.header.frame_count, self.header.image_height, self.header.image_width)
            )
            self._mmap = np.memmap(p, dtype=dtype, mode="r", offset=SER_HEADER_BYTES, shape=shape)
        else:
            self.header = parse_ser_header(source[:SER_HEADER_BYTES])
            dtype = "<u2" if self.header.pixel_depth > 8 else np.uint8
            shape = (
                (self.header.frame_count, self.header.image_height, self.header.image_width, 3)
                if self.header.channels == 3
                else (self.header.frame_count, self.header.image_height, self.header.image_width)
            )
            total_samples = int(np.prod(shape))
            byte_len = total_samples * self.header.bytes_per_sample
            self._mmap = np.frombuffer(
                source[SER_HEADER_BYTES : SER_HEADER_BYTES + byte_len], dtype=dtype
            ).reshape(shape)

    def __len__(self) -> int:
        return self.header.frame_count

    def get_frame(self, index: int) -> np.ndarray:
        raw = self._mmap[index]
        scale = 65535.0 if self.header.pixel_depth > 8 else 255.0
        cid = self.header.color_id
        if self.debayer_cfa and cid in (SER_BAYER_RGGB, SER_BAYER_BGGR, SER_BAYER_GRBG, SER_BAYER_GBRG):
            code = {
                SER_BAYER_RGGB: cv2.COLOR_BayerBG2RGB,
                SER_BAYER_BGGR: cv2.COLOR_BayerRG2RGB,
                SER_BAYER_GRBG: cv2.COLOR_BayerGB2RGB,
                SER_BAYER_GBRG: cv2.COLOR_BayerGR2RGB,
            }[cid]
            rgb = cv2.cvtColor(np.ascontiguousarray(raw), code)
            return (rgb.astype(np.float32) / scale).clip(0.0, 1.0)
        f32 = (np.asarray(raw, dtype=np.float32) / scale).clip(0.0, 1.0)
        if cid == SER_BGR and f32.ndim == 3:
            f32 = f32[..., ::-1].copy()
        return f32

    def read_all(self, max_frames: int | None = None) -> list[np.ndarray]:
        n = len(self) if max_frames is None else min(len(self), int(max_frames))
        return [self.get_frame(i) for i in range(n)]


def load_video_frames(path: str | Path, max_frames: int = 300) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"无法打开行星视频流: {path}")
    frames: list[np.ndarray] = []
    try:
        while len(frames) < max_frames:
            ok, bgr = cap.read()
            if not ok or bgr is None:
                break
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            scale = 65535.0 if rgb.dtype == np.uint16 else 255.0
            frames.append((rgb.astype(np.float32) / scale).clip(0.0, 1.0))
    finally:
        cap.release()
    return frames


def _to_lum(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return img.astype(np.float32, copy=False)
    return (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)


def high_freq_mtf_contrast(img: np.ndarray) -> float:
    """Measure mid-to-high spatial frequency MTF energy ratio."""
    lum = _to_lum(img)
    low = cv2.GaussianBlur(lum, (0, 0), sigmaX=2.2)
    band = lum - low
    return float(np.sqrt(np.mean(band * band)) / max(float(np.mean(lum)), 1e-4))


def score_frame_sharpness(img: np.ndarray) -> float:
    """Evaluate atmospheric seeing sharpness via noise-suppressed Tenengrad + Laplacian energy."""
    lum = cv2.GaussianBlur(_to_lum(img), (3, 3), sigmaX=0.65)
    gx = cv2.Sobel(lum, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(lum, cv2.CV_32F, 0, 1, ksize=3)
    lap = cv2.Laplacian(lum, cv2.CV_32F, ksize=3)
    energy = float(np.mean(gx * gx + gy * gy) + 0.35 * np.mean(lap * lap))
    return energy / max(float(np.mean(lum)), 1e-4)


def rank_and_select_lucky_frames(
    frames: Sequence[np.ndarray],
    keep_fraction: float = 0.30,
) -> tuple[list[int], list[float]]:
    scores = [score_frame_sharpness(f) for f in frames]
    n_keep = max(1, min(len(frames), int(round(len(frames) * float(np.clip(keep_fraction, 0.05, 1.0))))))
    ranked = sorted(range(len(frames)), key=lambda i: scores[i], reverse=True)
    return ranked[:n_keep], scores


def estimate_subpixel_shift(ref_lum: np.ndarray, mov_lum: np.ndarray, max_shift: float = 24.0) -> tuple[float, float]:
    """Return `(dx, dy)` translation mapping `mov_lum` onto `ref_lum` with `< 0.1 px` precision."""
    h, w = ref_lum.shape[:2]
    win = np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)
    r_z = (ref_lum.astype(np.float32, copy=False) - float(np.mean(ref_lum))) * win
    m_z = (mov_lum.astype(np.float32, copy=False) - float(np.mean(mov_lum))) * win
    (sx, sy), _ = cv2.phaseCorrelate(r_z, m_z)
    dx = float(np.clip(-sx, -max_shift, max_shift))
    dy = float(np.clip(-sy, -max_shift, max_shift))
    return dx, dy


def registax_wavelet_sharpen(
    img: np.ndarray,
    gains: tuple[float, float, float, float] = (1.85, 1.45, 1.18, 1.02),
    denoise_sigma: float = 0.65,
    rgb_align: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    """RegiStax-style 4-layer dyadic Gaussian wavelet sharpener + optional RGB dispersion alignment."""
    work = np.clip(img.astype(np.float32, copy=False), 0.0, 1.0)
    rgb_shifts = {"r_dx": 0.0, "r_dy": 0.0, "b_dx": 0.0, "b_dy": 0.0}

    if rgb_align and work.ndim == 3 and work.shape[2] == 3:
        h, w = work.shape[:2]
        g_ch = work[..., 1]
        rdx, rdy = estimate_subpixel_shift(g_ch, work[..., 0], max_shift=5.0)
        bdx, bdy = estimate_subpixel_shift(g_ch, work[..., 2], max_shift=5.0)
        r_aligned = cv2.warpAffine(
            work[..., 0],
            np.array([[1.0, 0.0, rdx], [0.0, 1.0, rdy]], dtype=np.float32),
            (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REFLECT_101,
        )
        b_aligned = cv2.warpAffine(
            work[..., 2],
            np.array([[1.0, 0.0, bdx], [0.0, 1.0, bdy]], dtype=np.float32),
            (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REFLECT_101,
        )
        work = np.stack([r_aligned, g_ch, b_aligned], axis=-1)
        rgb_shifts = {
            "r_dx": round(rdx, 3),
            "r_dy": round(rdy, 3),
            "b_dx": round(bdx, 3),
            "b_dy": round(bdy, 3),
        }

    is_mono = work.ndim == 2
    lum = work if is_mono else _to_lum(work)
    cur = lum.copy()
    detail_sum = np.zeros_like(lum)
    sigmas = (0.9, 1.8, 3.6, 7.2)
    for idx, (sig, g) in enumerate(zip(sigmas, gains)):
        low = cv2.GaussianBlur(cur, (0, 0), sigmaX=sig, sigmaY=sig)
        band = cur - low
        if idx == 0 and denoise_sigma > 0.0:
            mad = float(np.median(np.abs(band))) * 1.4826
            thr = float(denoise_sigma) * mad
            band = np.sign(band) * np.maximum(np.abs(band) - thr, 0.0)
        detail_sum += (float(g) - 1.0) * band
        cur = low

    lum_sharp = np.clip(lum + detail_sum, 0.0, 1.0).astype(np.float32)
    if is_mono:
        return lum_sharp, {"rgb_shifts": rgb_shifts}

    ratio = np.clip((lum_sharp + 1e-4) / (lum + 1e-4), 0.25, 3.2)
    out = np.clip(work * ratio[..., None], 0.0, 1.0).astype(np.float32)
    return out, {"rgb_shifts": rgb_shifts}


def run_lucky_imaging_pipeline(
    frames: Sequence[np.ndarray],
    keep_fraction: float = 0.30,
    ap_size: int = 40,
    ap_overlap: float = 0.50,
    wavelet_gains: tuple[float, float, float, float] = (2.05, 1.55, 1.22, 1.04),
    denoise_sigma: float = 0.65,
    rgb_align: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Full AutoStakkert! + RegiStax Planetary Lucky Imaging pipeline."""
    if len(frames) < 2:
        raise ValueError("幸运成像至少需要 2 帧序列")

    report_job_progress(0.10, "评估大气视宁度锐度", f"共 {len(frames)} 帧")
    selected_idx, all_scores = rank_and_select_lucky_frames(frames, keep_fraction=keep_fraction)
    check_cancel()

    ref_frame = frames[selected_idx[0]].astype(np.float32, copy=True)
    ref_lum = _to_lum(ref_frame)
    h, w = ref_lum.shape
    is_rgb = ref_frame.ndim == 3

    # Step 1: Global planetary centroid / phase stabilization
    report_job_progress(0.30, "全局亚像素行星稳像", f"精选 Top {len(selected_idx)}/{len(frames)} 帧")
    global_aligned: list[np.ndarray] = []
    global_lums: list[np.ndarray] = []
    frame_weights: list[float] = []
    s_min = min(all_scores[i] for i in selected_idx)
    s_max = max(all_scores[i] for i in selected_idx)

    for rank_i, f_idx in enumerate(selected_idx):
        check_cancel()
        frm = frames[f_idx].astype(np.float32, copy=False)
        if rank_i == 0:
            g_frm = frm.copy()
        else:
            dx, dy = estimate_subpixel_shift(ref_lum, _to_lum(frm), max_shift=24.0)
            g_frm = cv2.warpAffine(
                frm,
                np.array([[1.0, 0.0, dx], [0.0, 1.0, dy]], dtype=np.float32),
                (w, h),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_REFLECT_101,
            )
        global_aligned.append(g_frm)
        global_lums.append(_to_lum(g_frm))
        norm_q = 1.0 if s_max <= s_min + 1e-9 else (all_scores[f_idx] - s_min) / (s_max - s_min)
        frame_weights.append(0.5 + 0.5 * norm_q)

    # Rough reference stack from globally aligned top frames
    w_arr = np.array(frame_weights, dtype=np.float32)
    w_arr /= float(np.sum(w_arr))
    ref_stack_lum = np.tensordot(w_arr, np.stack(global_lums, axis=0), axes=(0, 0)).astype(np.float32)

    # Step 2: Overlapping Multi-Point Local Alignment Grid (AP Grid)
    report_job_progress(0.55, "多点局部 AP 网格配准叠加", f"AP={ap_size}px")
    patch = max(24, min(int(ap_size), min(h, w)))
    step = max(12, int(round(patch * (1.0 - float(np.clip(ap_overlap, 0.2, 0.75))))))

    ys = list(range(0, max(1, h - patch + 1), step))
    if not ys or ys[-1] + patch < h:
        ys.append(max(0, h - patch))
    xs = list(range(0, max(1, w - patch + 1), step))
    if not xs or xs[-1] + patch < w:
        xs.append(max(0, w - patch))

    win_2d = np.outer(np.hanning(patch + 2)[1:-1], np.hanning(patch + 2)[1:-1]).astype(np.float32)
    acc = np.zeros_like(ref_frame, dtype=np.float32)
    w_map = np.zeros((h, w), dtype=np.float32)
    ap_count = 0
    bg_gate = float(np.percentile(ref_stack_lum, 25.0)) + 0.015

    for y0 in ys:
        check_cancel()
        y1 = y0 + patch
        for x0 in xs:
            x1 = x0 + patch
            ref_patch = ref_stack_lum[y0:y1, x0:x1]
            active_ap = float(np.mean(ref_patch)) >= bg_gate and float(np.std(ref_patch)) > 0.004
            if active_ap:
                ap_count += 1

            patch_acc = np.zeros((patch, patch, 3) if is_rgb else (patch, patch), dtype=np.float32)
            q_sum = 0.0
            for f_i, frm in enumerate(global_aligned):
                sub_f = frm[y0:y1, x0:x1]
                q_w = float(frame_weights[f_i])
                if active_ap:
                    ldx, ldy = estimate_subpixel_shift(ref_patch, global_lums[f_i][y0:y1, x0:x1], max_shift=4.0)
                    sub_f = cv2.warpAffine(
                        sub_f,
                        np.array([[1.0, 0.0, ldx], [0.0, 1.0, ldy]], dtype=np.float32),
                        (patch, patch),
                        flags=cv2.INTER_CUBIC,
                        borderMode=cv2.BORDER_REFLECT_101,
                    )
                    local_q = score_frame_sharpness(sub_f)
                    q_w *= 0.5 + 0.5 * min(2.0, local_q / max(score_frame_sharpness(ref_patch), 1e-5))
                patch_acc += sub_f * q_w
                q_sum += q_w

            patch_mean = patch_acc / max(q_sum, 1e-6)
            if is_rgb:
                acc[y0:y1, x0:x1] += patch_mean * win_2d[..., None]
            else:
                acc[y0:y1, x0:x1] += patch_mean * win_2d
            w_map[y0:y1, x0:x1] += win_2d

    raw_stacked = acc / np.maximum(w_map[..., None] if is_rgb else w_map, 1e-6)
    raw_stacked = np.clip(raw_stacked, 0.0, 1.0).astype(np.float32)

    # Step 3: Multiscale Wavelet Sharpening + RGB Dispersion Alignment
    report_job_progress(0.85, "四层小波锐化与色散微调", "RegiStax Wavelet")
    sharpened, wv_info = registax_wavelet_sharpen(
        raw_stacked,
        gains=wavelet_gains,
        denoise_sigma=denoise_sigma,
        rgb_align=rgb_align,
    )

    mtf_before = float(np.mean([high_freq_mtf_contrast(f) for f in frames[: min(20, len(frames))]]))
    mtf_after = high_freq_mtf_contrast(sharpened)
    report_job_progress(1.0, "行星幸运成像完成", f"MTF 增益 {mtf_after / max(mtf_before, 1e-5):.2f}×")

    return sharpened, {
        "total_frames": len(frames),
        "kept_frames": len(selected_idx),
        "selected_indices": selected_idx,
        "ap_count": max(1, ap_count),
        "ap_size": patch,
        "mtf_gain": round(mtf_after / max(mtf_before, 1e-6), 3),
        "rgb_shifts": wv_info["rgb_shifts"],
        "raw_stacked": raw_stacked,
    }
