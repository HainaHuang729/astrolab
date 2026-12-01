"""Tests for AstroLab v6.5: Standalone StarAlignment, NSG Photometric Normalization,
True Drop-Shrink Drizzle, CIE Lab/HSV, Invert/Rescale/Convolution/Binarize,
Display P3 ICC Export, FITSHeader Edit, 1:1 Preview ROI, Local Zero-Copy WBPP/Open & 26-Check Benchmark.
"""

from __future__ import annotations

import io
import subprocess
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageCms

from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.color import combine_color_space, extract_channels
from backend.engine.geometry import binarize_image, convolution_blur, invert_image, rescale_image
from backend.engine.io_handler import export_image_bytes, generate_synthetic_nebula
from backend.engine.preprocess import (
    drizzle_integrate_drop_shrink,
    normalized_scale_gradient,
    star_align_standalone,
)
from backend.main import app
from backend.registry import list_catalog
from backend.state import workspace

CLI_BIN = str(Path(__file__).resolve().parents[2] / "astrolab")


def test_star_align_nsg_drop_drizzle_lab_and_basic_ops():
    neb, _ = generate_synthetic_nebula(240, 180, seed=31)
    m = cv2.getRotationMatrix2D((120.0, 90.0), 1.5, 1.0)
    m[0, 2] += 7.0
    m[1, 2] -= 4.5
    shifted = cv2.warpAffine(neb, m, (240, 180), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

    aligned, sa_info = star_align_standalone(shifted, neb, distortion_correction=False)
    assert sa_info["matched_stars"] >= 6
    assert float(np.mean(np.abs(aligned[14:-14, 14:-14] - neb[14:-14, 14:-14]))) < 0.015

    # NSG photometric scaling + sky gradient matching
    yy, xx = np.mgrid[0:180, 0:240].astype(np.float32)
    sky_grad = (0.03 * (xx / 240.0) + 0.02 * (yy / 180.0))[..., np.newaxis]
    cloud_tgt = np.clip(neb * 0.70 + sky_grad, 0.0, 1.0).astype(np.float32)
    nsg_out, nsg_info = normalized_scale_gradient(cloud_tgt, neb, grid_n=3)
    assert abs(float(nsg_info["scales"][0]) - (1.0 / 0.70)) < 0.08
    assert float(np.mean(np.abs(nsg_out[10:-10, 10:-10] - neb[10:-10, 10:-10]))) < 0.015

    # Drop-shrink Drizzle
    gy, gx = np.mgrid[0:64, 0:64].astype(np.float64)
    shifts = [(0.0, 0.0), (0.5, 0.0), (0.0, 0.5), (0.5, 0.5)]
    d_frames = [
        (0.03 + 0.75 * np.exp(-((gx - (32.0 - sx)) ** 2 + (gy - (32.0 - sy)) ** 2) / 2.0)).astype(np.float32)
        for sx, sy in shifts
    ]
    driz, dinfo = drizzle_integrate_drop_shrink(d_frames, shifts=shifts, scale=2, drop_size=0.65)
    assert driz.shape == (128, 128)
    assert dinfo["coverage_pct"] > 95.0

    # CIE Lab / HSV + Invert/Rescale/Convolution/Binarize
    lab = extract_channels(neb, mode="LAB")
    assert {"CIE_L", "CIE_a", "CIE_b"} == set(lab.keys())
    lab_rec = combine_color_space(lab["CIE_L"], lab["CIE_a"], lab["CIE_b"], space="LAB")
    assert float(np.mean(np.abs(lab_rec - neb))) < 0.006

    hsv = extract_channels(neb, mode="HSV")
    hsv_rec = combine_color_space(hsv["HSV_H"], hsv["HSV_S"], hsv["HSV_V"], space="HSV")
    assert float(np.mean(np.abs(hsv_rec - neb))) < 0.005

    assert float(np.max(np.abs(invert_image(invert_image(neb)) - neb))) < 1e-6
    resc = rescale_image(np.clip(neb * 0.4 + 0.15, 0.0, 1.0))
    assert float(np.min(resc)) < 1e-4 and float(np.max(resc)) > 0.999
    assert float(np.std(convolution_blur(neb, sigma_x=2.5, sigma_y=2.5))) < float(np.std(neb))
    assert set(np.unique(binarize_image(neb, threshold=0.25)).tolist()).issubset({0.0, 1.0})

    ids = {p["id"] for p in list_catalog()}
    assert {"invert", "rescale", "convolution", "binarize"}.issubset(ids)


def test_v65_api_routes_local_paths_icc_26_benchmark_and_cli(tmp_path: Path):
    workspace.documents.clear()
    client = TestClient(app)

    doc_id = client.post("/api/documents/demo").json()["document"]["id"]
    dup_id = client.post(f"/api/documents/{doc_id}/duplicate").json()["document"]["id"]

    # Standalone StarAlign & NSG APIs
    sa_res = client.post("/api/align/star", json={"target_doc_id": dup_id, "reference_doc_id": doc_id})
    assert sa_res.status_code == 200
    assert sa_res.json()["align_info"]["matched_stars"] >= 6

    nsg_res = client.post("/api/align/nsg", json={"target_doc_id": dup_id, "reference_doc_id": doc_id})
    assert nsg_res.status_code == 200
    assert "scales" in nsg_res.json()["nsg_info"]

    # 1:1 Native Preview ROI
    prev = client.post(
        "/api/processes/preview",
        json={"doc_id": doc_id, "op": "invert", "params": {}, "preview_roi": {"x": 80, "y": 60, "w": 120, "h": 90}},
    )
    assert prev.status_code == 200
    im_prev = Image.open(io.BytesIO(prev.content))
    assert im_prev.size == (120, 90)

    # Run basic registered ops & Lab extract/combine
    for op in ("invert", "rescale", "convolution", "binarize"):
        r = client.post("/api/processes/run", json={"doc_id": dup_id, "op": op, "params": {}})
        assert r.status_code == 200

    lab_ext = client.post("/api/processes/channel-extract", json={"doc_id": doc_id, "mode": "LAB"})
    assert lab_ext.status_code == 200
    c_docs = [d["id"] for d in lab_ext.json()["created_documents"]]
    assert len(c_docs) == 3
    lab_comb = client.post(
        "/api/processes/channel-combine",
        json={"r_doc_id": c_docs[0], "g_doc_id": c_docs[1], "b_doc_id": c_docs[2], "space": "LAB", "name": "LabRec"},
    )
    assert lab_comb.status_code == 200

    # FITS Header editor
    hd_edit = client.post(f"/api/documents/{doc_id}/header", json={"set_keys": {"FILTER": "Ha_3nm"}, "delete_keys": []})
    assert hd_edit.status_code == 200
    assert hd_edit.json()["header"]["FILTER"] == "Ha_3nm"

    # Display P3 must either be embedded or reported unavailable.
    exp_p3 = client.get(f"/api/documents/{doc_id}/export?fmt=png&apply_stf=true&icc_profile=display_p3")
    if Path("/System/Library/ColorSync/Profiles/Display P3.icc").is_file():
        assert exp_p3.status_code == 200
        pil_p3 = Image.open(io.BytesIO(exp_p3.content))
        profile = ImageCms.getOpenProfile(io.BytesIO(pil_p3.info["icc_profile"]))
        assert ImageCms.getProfileDescription(profile).strip() == "Display P3"
    else:
        assert exp_p3.status_code == 400
        assert "display_p3 is unavailable" in exp_p3.json()["detail"]

    # Local zero-copy open, scan-dir, blink-local & wbpp-local
    neb, hdr = generate_synthetic_nebula(160, 120, seed=7)
    local_dir = tmp_path / "local_subs"
    local_dir.mkdir()
    p_a = local_dir / "sub_a.fits"
    p_b = local_dir / "sub_b.fits"
    p_a.write_bytes(export_image_bytes(neb, hdr, "fits")[0])
    p_b.write_bytes(export_image_bytes(np.clip(neb * 0.99, 0.0, 1.0), hdr, "fits")[0])

    op_loc = client.post("/api/documents/open-local", json={"path": str(p_a)})
    assert op_loc.status_code == 200
    sc_dir = client.post("/api/documents/scan-local-dir", json={"directory": str(local_dir)})
    assert sc_dir.status_code == 200 and sc_dir.json()["count"] == 2
    bl_loc = client.post("/api/blink/inspect-local", json={"directory": str(local_dir)})
    assert bl_loc.status_code == 200 and bl_loc.json()["count"] == 2
    wb_loc = client.post("/api/stacking/wbpp-local", json={"lights_dir": str(local_dir), "drizzle_scale": 2, "drop_size": 0.7})
    assert wb_loc.status_code == 200 and wb_loc.json()["document"]["width"] == 320

    # Benchmark API + Direct + CLI
    bm = client.post("/api/benchmark/run")
    assert bm.status_code == 200 and bm.json()["total"] >= 26 and bm.json()["passed"] == bm.json()["total"]

    direct = run_calibration_benchmark()
    assert direct["total"] >= 26 and direct["passed"] == direct["total"]

    res_bm = subprocess.run([CLI_BIN, "benchmark"], capture_output=True, text=True, check=True)
    assert "PASS" in res_bm.stdout and "100" in res_bm.stdout

    # CLI align, nsg, drizzle, convert --icc
    al_out = tmp_path / "aligned.fits"
    nsg_out = tmp_path / "nsg.fits"
    dr_out = tmp_path / "driz.fits"
    conv_dir = tmp_path / "conv_p3"
    subprocess.run([CLI_BIN, "align", str(p_b), "--ref", str(p_a), "-o", str(al_out)], check=True, capture_output=True, text=True)
    subprocess.run([CLI_BIN, "nsg", str(p_b), "--ref", str(p_a), "-o", str(nsg_out)], check=True, capture_output=True, text=True)
    subprocess.run([CLI_BIN, "drizzle", str(p_a), str(p_b), "--scale", "2", "--drop", "0.7", "-o", str(dr_out)], check=True, capture_output=True, text=True)
    subprocess.run([CLI_BIN, "convert", str(p_a), "--to", "png", "--stf", "--icc", "display_p3", "-o", str(conv_dir)], check=True, capture_output=True, text=True)
    assert al_out.exists() and nsg_out.exists() and dr_out.exists()
    assert (conv_dir / "sub_a.png").exists()
