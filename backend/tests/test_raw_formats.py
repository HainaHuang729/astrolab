"""Tests for unified multi-camera RAW format support, EXIF extraction, and CFA mode."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest

from backend import cli
from backend.engine.io_handler import (
    RAW_EXTS,
    SUPPORTED_IMAGE_EXTS,
    _extract_raw_metadata,
    load_image_bytes,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_ARW = Path(
    "/Users/amadeus/Library/Containers/com.tencent.xinWeChat/Data/Documents/"
    "xwechat_files/huanghai19990729_d441/msg/file/2026-11/DSC03315(1).ARW"
)


def test_supported_extensions_unified():
    expected_raw = {
        ".arw", ".srf", ".sr2",
        ".cr2", ".cr3", ".crw",
        ".nef", ".nrw",
        ".raf",
        ".orf",
        ".rw2", ".raw",
        ".pef",
        ".dng",
        ".rwl",
        ".3fr", ".fff",
        ".iiq",
        ".srw",
        ".erf",
        ".mrw",
        ".dcr", ".kdc",
        ".mef", ".mos",
        ".x3f",
        ".gpr",
    }
    assert expected_raw.issubset(RAW_EXTS)
    assert RAW_EXTS.issubset(SUPPORTED_IMAGE_EXTS)
    assert cli.SUPPORTED_EXTS == SUPPORTED_IMAGE_EXTS


def test_frontend_file_pickers_accept_all_camera_raws():
    html = (REPO_ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    picker_ids = [
        "file-upload-input",
        "stack-lights",
        "stack-darks",
        "stack-biases",
        "stack-flats",
        "stack-flat-darks",
        "blink-files-input",
        "mosaic-files",
    ]
    required = {".arw", ".cr2", ".cr3", ".nef", ".raf", ".orf", ".rw2", ".pef", ".dng", ".3fr", ".iiq"}
    for pid in picker_ids:
        m = re.search(rf'<input[^>]*id="{pid}"[^>]*accept="([^"]+)"', html)
        assert m is not None, f"missing accept on #{pid}"
        exts = {e.strip().lower() for e in m.group(1).split(",") if e.strip()}
        missing = required - exts
        assert not missing, f"#{pid} missing extensions: {missing}"


def test_extract_raw_metadata_graceful_fallback():
    class DummyRaw:
        color_desc = b"RGBG"
        raw_pattern = np.array([[0, 1], [3, 2]])
        black_level_per_channel = [512, 512, 512, 512]
        white_level = 16383
        camera_whitebalance = [2.0, 1.0, 1.5, 1.0]

        def extract_thumb(self):
            raise RuntimeError("no thumb")

    meta = _extract_raw_metadata(b"not-a-tiff-stream", DummyRaw(), ".cr3")
    assert meta["FORMAT"] == "RAW (.cr3)"
    assert meta["IS_LINEAR"] is True
    assert meta["BAYERPAT"] == "RGGB"
    assert meta["BLKLEVEL"] == 512
    assert meta["WHTLEVEL"] == 16383
    assert meta["BITDEPTH"] == 14
    assert meta["CAMWB"] == "2.000,1.000,1.500"


def _sample_arw_available() -> bool:
    try:
        return SAMPLE_ARW.is_file()
    except OSError:
        return False


@pytest.mark.skipif(not _sample_arw_available(), reason="Real Sony ARW sample not accessible")
def test_real_sony_arw_linear_rgb_and_cfa_with_exif():
    raw_bytes = SAMPLE_ARW.read_bytes()

    rgb, meta_rgb = load_image_bytes(SAMPLE_ARW.name, raw_bytes, raw_cfa=False)
    assert rgb.shape == (5320, 7968, 3)
    assert rgb.dtype == np.float32
    assert 0.0 <= float(rgb.min()) <= float(rgb.max()) <= 1.0
    assert meta_rgb["RAW_MODE"] == "LINEAR_RGB"
    assert meta_rgb["MAKE"] == "SONY"
    assert meta_rgb["MODEL"] == "ILCE-7RM2"
    assert meta_rgb["INSTRUME"] == "SONY ILCE-7RM2"
    assert meta_rgb["BAYERPAT"] == "RGGB"
    assert meta_rgb["LENS"] == "FE 70-200mm F2.8 GM OSS II"
    assert meta_rgb["FOCALLEN"] == 70.0
    assert meta_rgb["APERTURE"] == 4.0
    assert meta_rgb["ISOSPEED"] == 100
    assert abs(meta_rgb["EXPTIME"] - (1.0 / 1600.0)) < 1e-5
    assert meta_rgb["EXPSHUT"] == "1/1600s"

    cfa, meta_cfa = load_image_bytes(SAMPLE_ARW.name, raw_bytes, raw_cfa=True)
    assert cfa.shape == (5320, 7968)
    assert cfa.dtype == np.float32
    assert meta_cfa["RAW_MODE"] == "CFA"
    assert meta_cfa["BAYERPAT"] == "RGGB"
    # Sony A7R II optical black pedestal (~512 / 16383 ≈ 0.03125) stays preserved in CFA mode
    assert float(np.median(cfa[:200, :200])) > 0.01
