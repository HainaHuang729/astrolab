#!/usr/bin/env python3
"""Real-world multi-brand camera RAW & deep-sky FITS end-to-end stress test for AstroLab.

Downloads compact public samples from PIXLS.US (CR3, NEF, RAF, ORF, DNG) and CDS HiPS2FITS
(M42, NGC7000) into gitignored `samples_cache/`, plus tests local Sony ARW if present.
Verifies all 3 RAW decode modes, EXIF extraction, linear processing pipelines, 16-bit TIFF export,
and multi-frame WBPP stacking without NaN/Inf or OOM.
"""

from __future__ import annotations

import json
import os
import resource
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.engine.background import gradient_correction  # noqa: E402
from backend.engine.bxt_lite import bxt_lite_deconvolution  # noqa: E402
from backend.engine.color import spcc_calibrate  # noqa: E402
from backend.engine.dehaze import linear_physical_dehaze  # noqa: E402
from backend.engine.io_handler import export_image_bytes, load_image_bytes  # noqa: E402
from backend.engine.lucky_imaging import load_video_frames, run_lucky_imaging_pipeline  # noqa: E402
from backend.engine.preprocess import run_wbpp_pipeline  # noqa: E402
from backend.engine.starscape_stack import run_sky_ground_dual_stack  # noqa: E402
from backend.engine.stretch import mas_stretch  # noqa: E402

CACHE_DIR = REPO_ROOT / "samples_cache"
LOCAL_ARW = Path(
    "/Users/amadeus/Library/Containers/com.tencent.xinWeChat/Data/Documents/"
    "xwechat_files/huanghai19990729_d441/msg/file/2026-11/DSC03315(1).ARW"
)


def _download(url: str, dst: Path, timeout: int = 30) -> bool:
    if dst.exists() and dst.stat().st_size > 10_000:
        return True
    dst.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "astrolab-realworld-qa/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        if len(data) < 10_000:
            return False
        dst.write_bytes(data)
        return True
    except Exception as exc:
        print(f"  [WARN] download failed {dst.name}: {exc}")
        return False


def _pick_pixls_samples() -> list[tuple[str, str]]:
    """Query PIXLS.US repository index and pick one compact sample per major camera brand."""
    import re

    idx_file = CACHE_DIR / "pixls_repo.json"
    if not idx_file.exists():
        _download("https://raw.pixls.us/json/getrepository.php?set=all", idx_file, timeout=60)
    if not idx_file.exists():
        return []
    raw_json = json.loads(idx_file.read_text(encoding="utf-8", errors="ignore"))
    rows = raw_json.get("data", []) if isinstance(raw_json, dict) else []
    if not isinstance(rows, list):
        return []

    wanted: dict[str, tuple[str, str, float] | None] = {
        ".cr3": None,
        ".nef": None,
        ".raf": None,
        ".orf": None,
        ".dng": None,
    }
    for row in rows:
        if not isinstance(row, list) or len(row) < 8:
            continue
        size_mb = float(row[3] or 0.0)
        if size_mb <= 0.5 or size_mb > 35.0:
            continue
        m = re.search(r"href=['\"](https://raw\.pixls\.us/getfile\.php/[^'\"]+)['\"]", str(row[7]))
        if not m:
            continue
        raw_url = m.group(1)
        fn = Path(urllib.parse.urlparse(raw_url).path).name
        ext = Path(fn).suffix.lower()
        if ext not in wanted:
            continue
        # Properly percent-encode path segments while keeping https://raw.pixls.us
        parsed = urllib.parse.urlsplit(raw_url)
        safe_url = urllib.parse.urlunsplit(
            (parsed.scheme, parsed.netloc, urllib.parse.quote(parsed.path, safe="/"), parsed.query, parsed.fragment)
        )
        safe_fn = fn.replace(" ", "_").replace("(", "").replace(")", "").replace(":", "")
        cur = wanted[ext]
        if cur is None or size_mb < cur[2]:
            wanted[ext] = (safe_fn, safe_url, size_mb)

    return [(fn, url) for v in wanted.values() if v is not None for fn, url, _ in [v]]


def _assert_clean_array(arr: np.ndarray, tag: str) -> None:
    if not np.isfinite(arr).all():
        raise AssertionError(f"{tag}: contains NaN or Inf")
    if arr.dtype != np.float32:
        raise AssertionError(f"{tag}: expected float32, got {arr.dtype}")


def test_raw_file(path: Path) -> dict:
    raw_bytes = path.read_bytes()
    t0 = time.perf_counter()

    # 1. Test all 3 RAW decode modes
    rgb_astro, hdr_astro = load_image_bytes(path.name, raw_bytes, raw_mode="astro_linear")
    _assert_clean_array(rgb_astro, f"{path.name}[astro_linear]")

    rgb_photo, hdr_photo = load_image_bytes(path.name, raw_bytes, raw_mode="photo_wb")
    _assert_clean_array(rgb_photo, f"{path.name}[photo_wb]")

    cfa_arr, hdr_cfa = load_image_bytes(path.name, raw_bytes, raw_mode="cfa")
    _assert_clean_array(cfa_arr, f"{path.name}[cfa]")

    # 2. Run LinearDehaze + 16-bit TIFF export on photo_wb
    dehazed, dh_info = linear_physical_dehaze(rgb_photo, strength=0.72, detail_boost=0.25)
    _assert_clean_array(dehazed, f"{path.name}[dehazed]")
    tiff_bytes, mime, _ = export_image_bytes(dehazed, hdr_photo, fmt="tiff16", icc_profile="srgb")
    assert mime == "image/tiff" and len(tiff_bytes) > 100_000

    dt = round(time.perf_counter() - t0, 2)
    return {
        "file": path.name,
        "shape": list(rgb_astro.shape),
        "make": hdr_astro.get("MAKE", "?"),
        "model": hdr_astro.get("MODEL", "?"),
        "bayer": hdr_astro.get("BAYERPAT", "?"),
        "cfa_ndim": cfa_arr.ndim,
        "dehaze_gain_ev": dh_info["gain_ev"],
        "tiff_mb": round(len(tiff_bytes) / 1048576.0, 2),
        "elapsed_s": dt,
    }


def test_deepsky_fits(path: Path) -> dict:
    t0 = time.perf_counter()
    arr, hdr = load_image_bytes(path.name, path.read_bytes())
    _assert_clean_array(arr, path.name)

    # Full deep-sky pipeline: GC -> SPCC -> BXT-Lite -> MAS -> 16-bit TIFF
    gc_out, _ = gradient_correction(arr, scale=4.0, smoothness=0.6)
    _assert_clean_array(gc_out, f"{path.name}[GC]")

    spcc_out, _ = spcc_calibrate(gc_out, white_ref="G2V", sensor_profile="generic_osc")
    _assert_clean_array(spcc_out, f"{path.name}[SPCC]")

    bxt_out, bxt_info = bxt_lite_deconvolution(spcc_out, grid_n=3, iterations=8)
    _assert_clean_array(bxt_out, f"{path.name}[BXT-Lite]")

    mas_out = mas_stretch(bxt_out, target_bg=0.20)
    _assert_clean_array(mas_out, f"{path.name}[MAS]")

    tiff_bytes, _, _ = export_image_bytes(mas_out, hdr, fmt="tiff16", icc_profile="p3")
    assert len(tiff_bytes) > 50_000

    # WBPP 3-frame alignment & integration stress check (shifted + noisy copies of real FITS)
    rng = np.random.default_rng(11)
    lights = []
    for k in range(3):
        shifted = np.roll(arr, shift=(k, -k), axis=(0, 1))
        noisy = np.clip(shifted + rng.normal(0.0, 0.002, arr.shape).astype(np.float32), 0.0, 1.0)
        lights.append((f"{path.stem}_f{k}.fits", noisy))
    master, diag = run_wbpp_pipeline(light_items=lights, do_align=True, integration_method="winsorized_sigma")
    _assert_clean_array(master, f"{path.name}[WBPP]")

    return {
        "file": path.name,
        "shape": list(arr.shape),
        "wcs": bool("CTYPE1" in hdr or "CRVAL1" in hdr),
        "bxt_ecc": f"{bxt_info['ecc_before']}->{bxt_info['ecc_after']}",
        "wbpp_frames": len(diag),
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def test_planetary_video(path: Path) -> dict:
    t0 = time.perf_counter()
    frames = load_video_frames(path, max_frames=200)
    assert len(frames) >= 2, f"{path.name}: expected >=2 frames, got {len(frames)}"
    stacked, info = run_lucky_imaging_pipeline(
        frames,
        keep_fraction=0.5,
        ap_size=48,
        ap_overlap=0.5,
    )
    _assert_clean_array(stacked, f"{path.name}[LuckyImaging]")
    assert info["kept_frames"] >= 1
    assert info["ap_count"] >= 1
    tiff_bytes, _, _ = export_image_bytes(stacked, {"OBJECT": path.stem}, fmt="tiff16", icc_profile="srgb")
    assert len(tiff_bytes) > 10_000
    return {
        "file": path.name,
        "frames": len(frames),
        "kept": info["kept_frames"],
        "shape": list(stacked.shape),
        "ap_count": info["ap_count"],
        "mtf_gain": info["mtf_gain"],
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def test_starscape_dual_stack(sky_fits_path: Path) -> dict:
    import cv2

    t0 = time.perf_counter()
    sky_src, _ = load_image_bytes(sky_fits_path.name, sky_fits_path.read_bytes())
    h, w = 512, 512
    sky_crop = cv2.resize(sky_src, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)

    # Realistic foreground mountain silhouette + foliage texture
    xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    hy = 0.64 + 0.06 * np.sin(xx * 5.2) + 0.025 * np.cos(xx * 13.0)
    gnd_mask = (yy >= hy).astype(np.float32)
    rng = np.random.default_rng(77)
    ground = np.stack(
        [
            0.03 + 0.015 * np.sin(xx * 40.0) * np.cos(yy * 35.0),
            0.04 + 0.018 * np.sin(xx * 38.0) * np.cos(yy * 32.0),
            0.025 + 0.010 * np.sin(xx * 36.0) * np.cos(yy * 30.0),
        ],
        axis=2,
    ).astype(np.float32)

    frames: list[np.ndarray] = []
    for k in range(6):
        ang = (k - 2.5) * 0.45
        mat = cv2.getRotationMatrix2D((w * 0.5, h * 0.9), ang, 1.0)
        sky_rot = cv2.warpAffine(sky_crop, mat, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        frm = sky_rot * (1.0 - gnd_mask[..., None]) + ground * gnd_mask[..., None]
        frm = np.clip(frm + rng.normal(0.0, 0.004, frm.shape).astype(np.float32), 0.0, 1.0)
        frames.append(frm)

    fused, info = run_sky_ground_dual_stack(frames, feather_px=10.0)
    _assert_clean_array(fused, "Starscape_DualStack")
    assert all(r < 0.65 for r in info["align_rms_px"]), f"align RMS too high: {info['align_rms_px']}"
    assert min(info["matched_stars_per_frame"]) >= 20
    assert info["sky_eccentricity"] <= info["single_frame_eccentricity"] + 0.05
    assert 0.15 < info["horizon"]["sky_fraction"] < 0.85
    tiff_bytes, _, _ = export_image_bytes(fused, {"OBJECT": "Starscape"}, fmt="tiff16", icc_profile="srgb")
    assert len(tiff_bytes) > 50_000
    return {
        "file": f"Starscape_{sky_fits_path.stem}",
        "frames": len(frames),
        "stars_ref": info["stars_detected_ref"],
        "sky_ecc": info["sky_eccentricity"],
        "sky_fraction": info["horizon"]["sky_fraction"],
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def main() -> int:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    results_raw = []
    results_fits = []
    results_planetary = []
    results_starscape = []

    print("1) Fetching & testing multi-brand real camera RAWs...")
    raw_targets: list[Path] = []
    if LOCAL_ARW.exists():
        raw_targets.append(LOCAL_ARW)

    for fn, url in _pick_pixls_samples():
        dst = CACHE_DIR / fn
        print(f"  - downloading {fn}...")
        if _download(url, dst, timeout=45):
            raw_targets.append(dst)

    for p in raw_targets:
        res = test_raw_file(p)
        results_raw.append(res)
        print(f"  [PASS RAW] {res}")

    print("\n2) Fetching & testing real astronomical deep-sky FITS (CDS HiPS2FITS)...")
    hips_targets = [
        (
            "M42_DSS2_Color.fits",
            "https://alasky.cds.unistra.fr/hips-image-services/hips2fits?hips=CDS%2FP%2FDSS2%2Fcolor&width=1024&height=1024&fov=1.2&ra=83.8221&dec=-5.3911&projection=TAN&format=fits",
        ),
        (
            "NGC7000_DSS2_Color.fits",
            "https://alasky.cds.unistra.fr/hips-image-services/hips2fits?hips=CDS%2FP%2FDSS2%2Fcolor&width=1024&height=1024&fov=2.0&ra=314.7&dec=44.3&projection=TAN&format=fits",
        ),
    ]
    for fn, url in hips_targets:
        dst = CACHE_DIR / fn
        print(f"  - downloading {fn}...")
        if _download(url, dst, timeout=30):
            res = test_deepsky_fits(dst)
            results_fits.append(res)
            print(f"  [PASS FITS] {res}")

    print("\n3) Fetching & testing real planetary .SER / .AVI lucky imaging videos...")
    planetary_targets = [
        (
            "16bit_mono.ser",
            "https://raw.githubusercontent.com/Rolf-Hempel/PlanetarySystemStacker/master/planetary_system_stacker/Videos/16bit_mono.ser",
        ),
        (
            "8bit_mono.ser",
            "https://raw.githubusercontent.com/Rolf-Hempel/PlanetarySystemStacker/master/planetary_system_stacker/Videos/8bit_mono.ser",
        ),
        (
            "short_video.avi",
            "https://raw.githubusercontent.com/Rolf-Hempel/PlanetarySystemStacker/master/planetary_system_stacker/Videos/short_video.avi",
        ),
    ]
    for fn, url in planetary_targets:
        dst = CACHE_DIR / fn
        print(f"  - downloading {fn}...")
        if _download(url, dst, timeout=45):
            res = test_planetary_video(dst)
            results_planetary.append(res)
            print(f"  [PASS PLANETARY] {res}")

    print("\n4) Testing real-sky starscape sky-ground dual stack...")
    m42_path = CACHE_DIR / "M42_DSS2_Color.fits"
    if m42_path.exists():
        res_ss = test_starscape_dual_stack(m42_path)
        results_starscape.append(res_ss)
        print(f"  [PASS STARSCAPE] {res_ss}")

    rss_gb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 ** 3), 3)
    print(
        f"\nSUMMARY: RAW={len(results_raw)} passed, FITS={len(results_fits)} passed, "
        f"PLANETARY={len(results_planetary)} passed, STARSCAPE={len(results_starscape)} passed, Peak RSS={rss_gb} GB"
    )
    if not results_raw or not results_fits or not results_planetary or not results_starscape:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
