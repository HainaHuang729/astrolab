#!/usr/bin/env python3
"""Zero-Dependency Standalone macOS Native App Entrypoint for AstroLab v10.0."""

from __future__ import annotations

import argparse
import io
import json
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any

import cv2
import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

SUPPORTED_ASSOC_EXTS = {
    ".fits",
    ".fit",
    ".fts",
    ".xisf",
    ".arw",
    ".cr3",
    ".cr2",
    ".nef",
    ".raf",
    ".dng",
    ".orf",
    ".rw2",
    ".ser",
    ".astrolab",
    ".tif",
    ".tiff",
}


def find_free_localhost_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def write_minimal_fits_f32(path: Path, data: np.ndarray) -> Path:
    f32 = np.ascontiguousarray(data, dtype=">f4")
    cards: list[str] = [
        f"{'SIMPLE':<8}= {'T':>20} / Standard FITS",
        f"{'BITPIX':<8}= {-32:>20} / IEEE-754 32-bit floating point",
        f"{'NAXIS':<8}= {f32.ndim:>20} / Number of axes",
    ]
    if f32.ndim == 2:
        h, w = f32.shape
        cards.append(f"{'NAXIS1':<8}= {w:>20}")
        cards.append(f"{'NAXIS2':<8}= {h:>20}")
        payload = f32.tobytes()
    else:
        h, w, c = f32.shape
        cards.append(f"{'NAXIS1':<8}= {w:>20}")
        cards.append(f"{'NAXIS2':<8}= {h:>20}")
        cards.append(f"{'NAXIS3':<8}= {c:>20}")
        payload = np.ascontiguousarray(np.transpose(f32, (2, 0, 1)), dtype=">f4").tobytes()
    cards.append("END")

    header_str = "".join(f"{c:<80}" for c in cards)
    pad_hdr = (2880 - (len(header_str) % 2880)) % 2880
    header_bytes = (header_str + (" " * pad_hdr)).encode("ascii")
    pad_data = (2880 - (len(payload) % 2880)) % 2880
    path.write_bytes(header_bytes + payload + (b"\x00" * pad_data))
    return path


def read_minimal_fits_f32(path: Path) -> np.ndarray:
    raw = path.read_bytes()
    pos = 0
    meta: dict[str, int] = {}
    while pos + 2880 <= len(raw):
        block = raw[pos : pos + 2880].decode("ascii", errors="ignore")
        pos += 2880
        found_end = False
        for i in range(0, 2880, 80):
            card = block[i : i + 80]
            key = card[:8].strip()
            if key == "END":
                found_end = True
                break
            if "=" in card[:10]:
                val_s = card[10:].split("/")[0].strip()
                if key in ("BITPIX", "NAXIS", "NAXIS1", "NAXIS2", "NAXIS3"):
                    try:
                        meta[key] = int(val_s)
                    except ValueError:
                        pass
        if found_end:
            break

    w = meta["NAXIS1"]
    h = meta["NAXIS2"]
    naxis = meta.get("NAXIS", 2)
    if naxis == 3:
        c = meta["NAXIS3"]
        count = c * h * w
        arr = np.frombuffer(raw[pos : pos + count * 4], dtype=">f4").reshape((c, h, w))
        return np.transpose(arr, (1, 2, 0)).astype(np.float32, copy=True)
    count = h * w
    return np.frombuffer(raw[pos : pos + count * 4], dtype=">f4").reshape((h, w)).astype(np.float32, copy=True)


def auto_stf_stretch(data: np.ndarray, target_bg: float = 0.22) -> np.ndarray:
    f = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    med = float(np.median(f[::2, ::2]))
    mad = max(float(np.median(np.abs(f[::2, ::2] - med))) * 1.4826, 1e-4)
    c0 = float(np.clip(med - 2.8 * mad, 0.0, max(med - 1e-4, 0.0)))
    x = float(np.clip((med - c0) / max(1.0 - c0, 1e-5), 1e-4, 0.999))
    m = (x * (target_bg - 1.0)) / max(2.0 * target_bg * x - target_bg - x, 1e-6)
    m = float(np.clip(m, 0.001, 0.999))
    n = np.clip((f - c0) / max(1.0 - c0, 1e-5), 0.0, 1.0)
    return np.clip(((m - 1.0) * n) / ((2.0 * m - 1.0) * n - m), 0.0, 1.0).astype(np.float32)


def export_16bit_tiff(path: Path, data_f32: np.ndarray) -> Path:
    clipped = np.clip(data_f32.astype(np.float32, copy=False), 0.0, 1.0)
    u16 = np.round(clipped * 65535.0).astype(np.uint16)
    u16_out = u16[..., ::-1] if (u16.ndim == 3 and u16.shape[2] == 3) else u16
    if not cv2.imwrite(str(path), u16_out):
        raise RuntimeError(f"Failed to export 16-bit TIFF to {path}")
    return path


def verify_camera_raw_decoder() -> None:
    """Exercise the installed LibRaw decoder with a small lossless Bayer DNG."""
    import tifffile

    from backend.engine.io_handler import load_image_bytes

    samples = np.arange(64 * 64, dtype=np.uint16).reshape(64, 64)
    dng = io.BytesIO()
    tifffile.imwrite(
        dng, samples, photometric=32803, metadata=None,
        extratags=[
            (50706, "B", 4, (1, 4, 0, 0), False),  # DNGVersion
            (50707, "B", 4, (1, 1, 0, 0), False),  # DNGBackwardVersion
            (50708, "s", 0, "AstroLab Test Camera", False),
            (271, "s", 0, "AstroLab", False),
            (272, "s", 0, "Test Camera", False),
            (33421, "H", 2, (2, 2), False),  # CFARepeatPatternDim
            (33422, "B", 4, (0, 1, 1, 2), False),  # CFAPattern
            (50717, "I", 1, 4095, False),  # WhiteLevel
        ],
    )
    cfa, header = load_image_bytes("probe.dng", dng.getvalue(), raw_cfa=True)
    if not header.get("RAW_LIB") or header.get("RAW_MODE") != "CFA":
        raise RuntimeError("LibRaw camera decoding is unavailable")
    np.testing.assert_array_equal(np.rint(cfa * 4095).astype(np.uint16), samples)


def run_clean_env_standalone_smoke_test() -> dict[str, Any]:
    t0 = time.perf_counter()
    from backend.engine.gpu_metal import detect_compute_backend, gpu_linear_dehaze
    from backend.engine.v95_benchmarks import calibrate_raw_cfa_frame

    verify_camera_raw_decoder()
    rng = np.random.default_rng(10)
    with tempfile.TemporaryDirectory(prefix="astrolab_clean_home_") as clean_home:
        home_p = Path(clean_home)
        yy, xx = np.mgrid[0:256, 0:320].astype(np.float32)
        filament = 0.06 + 0.14 * np.sin(xx * 0.08) * np.cos(yy * 0.07)
        nebula = np.stack(
            [
                filament + 0.35 * np.exp(-((xx - 160.0) ** 2 + (yy - 128.0) ** 2) / (2.0 * 32.0**2)),
                filament * 0.9 + 0.26 * np.exp(-((xx - 150.0) ** 2 + (yy - 132.0) ** 2) / (2.0 * 28.0**2)),
                filament * 1.1 + 0.30 * np.exp(-((xx - 168.0) ** 2 + (yy - 122.0) ** 2) / (2.0 * 30.0**2)),
            ],
            axis=-1,
        ).astype(np.float32)
        for cx, cy in zip(rng.uniform(20, 300, 18), rng.uniform(20, 236, 18)):
            nebula += (0.75 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 1.5**2)))[..., None]
        nebula = np.clip(nebula + rng.normal(0.0, 0.005, nebula.shape).astype(np.float32), 0.0, 1.0)

        fits_in = write_minimal_fits_f32(home_p / "Orion_Sub.fits", nebula)
        fits_loaded = read_minimal_fits_f32(fits_in)
        dehazed_fits, _ = gpu_linear_dehaze(fits_loaded, strength=0.65)
        stretched_fits = auto_stf_stretch(dehazed_fits)
        tiff_fits = export_16bit_tiff(home_p / "Orion_Export_16bit.tiff", stretched_fits)

        cfa_bias = np.full((256, 320), 512.0 / 16383.0, dtype=np.float32)
        cfa_dark = np.full((256, 320), 0.005, dtype=np.float32)
        cfa_flat = cfa_bias + 0.60
        cfa_raw = cfa_bias + cfa_dark + 0.45 * nebula[..., 1] * 0.60
        cal_cfa = calibrate_raw_cfa_frame(cfa_raw, cfa_bias, cfa_dark, cfa_flat)
        u16_bayer = np.round(np.clip(cal_cfa, 0.0, 1.0) * 65535.0).astype(np.uint16)
        rgb_u16 = cv2.cvtColor(u16_bayer, cv2.COLOR_BayerBG2RGB)
        raw_f32 = (rgb_u16.astype(np.float32) / 65535.0).clip(0.0, 1.0)
        raw_dehazed, _ = gpu_linear_dehaze(raw_f32, strength=0.55)
        tiff_raw = export_16bit_tiff(home_p / "DSC03315_Export_16bit.tiff", auto_stf_stretch(raw_dehazed))

        read_t1 = cv2.imread(str(tiff_fits), cv2.IMREAD_UNCHANGED)
        read_t2 = cv2.imread(str(tiff_raw), cv2.IMREAD_UNCHANGED)
        assert read_t1 is not None and read_t1.dtype == np.uint16 and read_t1.shape == (256, 320, 3)
        assert read_t2 is not None and read_t2.dtype == np.uint16 and read_t2.shape == (256, 320, 3)
        assert int(read_t1.max()) - int(read_t1.min()) > 20000
        assert int(read_t2.max()) - int(read_t2.min()) > 20000

    startup_and_flow_s = time.perf_counter() - t0
    return {
        "cold_boot_and_e2e_s": round(startup_and_flow_s, 3),
        "under_4s_sla": startup_and_flow_s <= 4.0,
        "compute_backend": detect_compute_backend().backend,
        "fits_16bit_tiff_verified": True,
        "raw_16bit_tiff_verified": True,
        "passed": startup_and_flow_s <= 4.0,
    }


def run_server_only(port: int) -> int:
    import uvicorn  # type: ignore
    from backend.main import app as astrolab_app

    uvicorn.run(astrolab_app, host="127.0.0.1", port=int(port), log_level="warning")
    return 0


def launch_desktop_app(open_files: list[str], port: int | None = None) -> int:
    import uvicorn  # type: ignore
    from backend.main import app as astrolab_app

    eff_port = int(port) if port else find_free_localhost_port()
    url = f"http://127.0.0.1:{eff_port}"

    srv_thread = threading.Thread(
        target=lambda: uvicorn.run(astrolab_app, host="127.0.0.1", port=eff_port, log_level="warning"),
        daemon=True,
    )
    srv_thread.start()

    deadline = time.perf_counter() + 4.0
    while time.perf_counter() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", eff_port), timeout=0.15):
                break
        except OSError:
            time.sleep(0.05)

    for fp in open_files:
        if fp.startswith("-psn_"):
            continue
        p = Path(fp).expanduser().resolve()
        if p.is_file() and p.suffix.lower() in SUPPORTED_ASSOC_EXTS:
            try:
                req = urllib.request.Request(
                    f"{url}/api/documents/open-local",
                    data=json.dumps({"path": str(p)}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                )
                urllib.request.urlopen(req, timeout=8)
            except Exception:
                pass

    try:
        import webview  # type: ignore

        webview.create_window(
            "AstroLab Studio v10.0",
            url,
            width=1440,
            height=900,
            min_size=(1280, 800),
            background_color="#0E1015",
        )
        webview.start()
        return 0
    except Exception:
        webbrowser.open(url)
        srv_thread.join()
        return 0


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    # Strip Finder LaunchServices -psn_0_... or macOS system debug flags
    clean_argv = [a for a in raw_argv if not a.startswith("-psn_")]

    parser = argparse.ArgumentParser(description="AstroLab v10.0 Native macOS Launcher")
    parser.add_argument("files", nargs="*", help="Files opened via Finder association or drag-and-drop")
    parser.add_argument("--clean-smoke-test", action="store_true", help="Run zero-venv clean-HOME smoke test")
    parser.add_argument("--server-only", action="store_true", help="Run FastAPI server for native WKWebView host")
    parser.add_argument("--port", type=int, default=0, help="Localhost port to bind")
    args, _unknown = parser.parse_known_args(clean_argv)

    if args.clean_smoke_test:
        res = run_clean_env_standalone_smoke_test()
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["passed"] else 1

    if args.server_only:
        return run_server_only(args.port or find_free_localhost_port())

    return launch_desktop_app(args.files, port=(args.port or None))


if __name__ == "__main__":
    raise SystemExit(main())
