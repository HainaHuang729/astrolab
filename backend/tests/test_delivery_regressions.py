"""Regression coverage for the scientific processing and delivery entry points."""

import csv
import io
import time
import zipfile
from pathlib import Path
from urllib.parse import unquote

import numpy as np
import pytest
from astropy.io import fits
from astropy.time import Time
from astropy.wcs import WCS
from fastapi.testclient import TestClient

from backend.cli import main as cli
from backend.engine import wbpp_streaming
from backend.engine.image_wcs import transform_image_wcs
from backend.main import app
from backend.state import workspace


def fits_bytes(pixels, **header):
    hdu = fits.PrimaryHDU(pixels)
    hdu.header.update(header)
    buf = io.BytesIO()
    hdu.writeto(buf)
    return buf.getvalue()


def upload(client, name, raw):
    response = client.post("/api/documents/upload", files={"file": (name, raw)})
    assert response.status_code == 200, response.text
    return response.json()["document"]["id"]


def export(client, doc_id):
    response = client.get(f"/api/documents/{doc_id}/export?fmt=fits")
    assert response.status_code == 200, response.text
    return fits.getdata(io.BytesIO(response.content), header=True)


def wait_for_job(client, response):
    assert response.is_success, response.text
    job_id = response.json()["id"]
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        status = client.get(f"/api/jobs/{job_id}").json()
        if status["status"] in {"completed", "failed", "cancelled"}:
            assert status["status"] == "completed", status
            return job_id, status["result"]
        time.sleep(0.025)
    pytest.fail(f"Job {job_id} did not finish")


@pytest.fixture
def client():
    existing = set(workspace.documents)
    with TestClient(app) as test_client:
        yield test_client
    for doc_id in set(workspace.documents) - existing:
        workspace.delete_doc(doc_id)


WCS_HEADER = {
    "CTYPE1": "RA---TAN", "CTYPE2": "DEC--TAN", "CRPIX1": 41.0, "CRPIX2": 31.0,
    "CRVAL1": 90.0, "CRVAL2": 30.0, "CDELT1": -0.01, "CDELT2": 0.01, "OBJECT": "M42",
}
CROP = {"crop_x": 0.25, "crop_y": 0.25, "crop_w": 0.75, "crop_h": 0.75}


def test_geometry_wcs_survives_history_project_and_snapshot_export(client):
    pixels = np.full((60, 80), 0.1, dtype=np.float32)
    pixels[30, 40] = 0.9
    doc_id = upload(client, "M42.fits", fits_bytes(pixels, **WCS_HEADER))
    route = f"/api/documents/{doc_id}"
    response = client.post(f"{route}/snapshots", json={"name": "original"})
    assert response.is_success, response.text

    # The normal heavyweight UI path runs geometry as an asynchronous job.
    response = client.post("/api/jobs/submit", json={
        "kind": "process", "doc_id": doc_id, "op": "geometry",
        "params": {**CROP, "rotate_deg": 90},
    })
    wait_for_job(client, response)

    def check_star(doc_id, expected_shape, expected_xy):
        data, header = export(client, doc_id)
        assert data.shape == expected_shape
        y, x = np.unravel_index(np.argmax(data), data.shape)
        assert (x, y) == expected_xy
        np.testing.assert_allclose(WCS(header).pixel_to_world_values(x, y), [90.0, 30.0], atol=1e-9)
        assert header["OBJECT"] == "M42"

    check_star(doc_id, (60, 45), (29, 20))
    response = client.post(f"{route}/undo")
    assert response.is_success
    check_star(doc_id, (60, 80), (40, 30))
    response = client.post(f"{route}/redo")
    assert response.is_success
    check_star(doc_id, (60, 45), (29, 20))

    bundle = client.get(f"{route}/project/save")
    restored = client.post("/api/documents/project/load", files={"file": ("M42.astrolab", bundle.content)})
    assert restored.is_success, restored.text
    restored_id = restored.json()["document"]["id"]
    check_star(restored_id, (60, 45), (29, 20))
    response = client.post(f"/api/documents/{restored_id}/history/1/edit", json={"params": CROP})
    assert response.is_success, response.text
    check_star(restored_id, (45, 60), (20, 15))

    response = client.post(f"/api/documents/{restored_id}/snapshots/batch-export",
                           json={"fmt": "fits", "include_current": True})
    assert response.is_success, response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        snap = fits.getheader(io.BytesIO(archive.read("M42_01_original.fits")))
        current = fits.getheader(io.BytesIO(archive.read("M42_current.fits")))
    assert [snap["CRPIX1"], snap["CRPIX2"]] == [41, 31]
    assert [current["CRPIX1"], current["CRPIX2"]] == [21, 16]


def test_manual_wcs_survives_edits_on_the_same_pixel_grid(client):
    data = np.full((60, 80), 0.2, dtype=np.float32)
    doc_id = upload(client, "Unsolved.fits", fits_bytes(data))
    assert client.post("/api/processes/run", json={"doc_id": doc_id, "op": "invert"}).is_success
    route = f"/api/documents/{doc_id}"
    response = client.post(f"{route}/header", json={"set_keys": {k: str(v) for k, v in WCS_HEADER.items()}})
    assert response.is_success
    assert client.post(f"{route}/history/1/edit", json={"params": {}}).is_success
    _, header = export(client, doc_id)
    assert isinstance(header["CRVAL1"], float)
    np.testing.assert_allclose(WCS(header).pixel_to_world_values(40, 30), [90.0, 30.0])
    assert client.post(f"{route}/undo").is_success
    _, header = export(client, doc_id)
    np.testing.assert_allclose(WCS(header).pixel_to_world_values(40, 30), [90.0, 30.0])


def test_cli_autocrop_and_unsupported_distortion_wcs(tmp_path):
    pixels = np.zeros((60, 80), dtype=np.float32)
    pixels[10:50, 15:65] = 0.2
    pixels[30, 40] = 0.9
    source = tmp_path / "input.fits"
    source.write_bytes(fits_bytes(pixels, **WCS_HEADER))
    target = tmp_path / "crop.fits"
    assert cli(["run", "auto_crop", str(source), "-o", str(target), "--param", "margin_px=0"]) == 0
    data, header = fits.getdata(target, header=True)
    y, x = np.unravel_index(np.argmax(data), data.shape)
    assert (x, y) == (25, 20)
    np.testing.assert_allclose(WCS(header).pixel_to_world_values(x, y), [90.0, 30.0])

    sip = {**WCS_HEADER, "CTYPE1": "RA---TAN-SIP", "CTYPE2": "DEC--TAN-SIP", "A_ORDER": 2, "A_2_0": 0.001}
    assert not transform_image_wcs(sip, (60, 80), (80, 60),
                                   {"pixel_transform": [[0, 1, 0], [-1, 0, 59], [0, 0, 1]]})


def test_photometry_cli_preserves_real_times_and_filter(tmp_path, capsys):
    yy, xx = np.indices((96, 96))
    frame = np.full_like(xx, 0.04, dtype=np.float32)
    for x, y, amp in ((48, 48, .15), (20, 22, .2), (76, 24, .14), (24, 74, .1)):
        frame += amp * np.exp(-((xx - x)**2 + (yy - y)**2) / 4)
    later = tmp_path / "later.fits"
    earlier = tmp_path / "earlier.fits"
    later.write_bytes(fits_bytes(frame, **{"DATE-OBS": "2026-09-01T12:07:00", "EXPTIME": 20.0, "FILTER": "R"}))
    earlier.write_bytes(fits_bytes(frame, **{"MJD-AVG": Time("2026-09-01T12:00:10").mjd, "FILTER": "R"}))
    table, report = tmp_path / "curve.csv", tmp_path / "aavso.txt"
    assert cli(["photometry", str(later), str(earlier), "--comps", "20,22", "--comp-mags", "10",
                "--name", "SYNTHETIC", "--obscode", "TEST", "--chart", "SYNTHETIC", "--comp-label", "C1",
                "--csv", str(table), "--aavso", str(report)]) == 0
    with table.open() as stream:
        rows = list(csv.DictReader(stream))
    expected = Time(["2026-09-01T12:00:10", "2026-09-01T12:07:10"]).jd
    np.testing.assert_allclose([float(row["JD"]) for row in rows], expected, atol=5e-7, rtol=0)
    assert [row["Filter"] for row in rows] == ["R", "R"]
    lines = [line.split(",") for line in report.read_text().splitlines() if not line.startswith("#")]
    assert [line[4] for line in lines] == ["R", "R"]
    later.write_bytes(fits_bytes(frame, FILTER="R"))
    assert cli(["photometry", str(later), str(earlier), "--csv", str(tmp_path / "invalid.csv")]) == 1
    assert "缺少观测时间" in capsys.readouterr().err
    assert not (tmp_path / "invalid.csv").exists()
    assert cli(["photometry", str(later), str(earlier), "--times-jd", "2461285.005", "2461285.0",
                "--filter", "Rc", "--csv", str(table)]) == 0


def test_cross_document_pixelmath_project_restores_without_reference(client):
    a = upload(client, "Target.fits", fits_bytes(np.full((32, 32), 0.2, dtype=np.float32)))
    b = upload(client, "Companion.fits", fits_bytes(np.full((32, 32), 0.3, dtype=np.float32)))
    response = client.post("/api/processes/pixelmath", json={"doc_id": a, "expr_rgb": "$T + Companion"})
    assert response.is_success, response.text
    edited, _ = export(client, a)
    assert client.delete(f"/api/documents/{b}").is_success
    project = client.get(f"/api/documents/{a}/project/save")
    assert project.is_success
    restored = client.post("/api/documents/project/load", files={"file": ("Target.astrolab", project.content)})
    assert restored.is_success, restored.text
    doc_id = restored.json()["document"]["id"]
    pixels, _ = export(client, doc_id)
    np.testing.assert_array_equal(pixels, edited)
    assert client.post(f"/api/documents/{doc_id}/undo").is_success
    np.testing.assert_allclose(export(client, doc_id)[0], 0.2)


def test_unicode_attachment_names_on_all_downloads(client):
    name = "猎户座"
    doc_id = upload(client, f"{name}.fits", fits_bytes(np.full((32, 32), 0.2, dtype=np.float32)))
    prefix = f"/api/documents/{doc_id}"
    assert client.post(f"{prefix}/snapshots", json={"name": "原图"}).is_success
    job_id, _ = wait_for_job(client, client.post("/api/jobs/submit", json={
        "kind": "export", "doc_id": doc_id, "params": {"fmt": "tiff16"},
    }))
    for method, path, suffix, kwargs in (
        ("get", f"{prefix}/project/save", ".astrolab", {}),
        ("get", f"{prefix}/export", "_astrolab.fits", {}),
        ("get", f"{prefix}/export-annotated", "_annotated.png", {}),
        ("post", f"{prefix}/snapshots/batch-export", "_snapshots_fits.zip", {"json": {"fmt": "fits"}}),
        ("get", f"/api/jobs/{job_id}/download", "_astrolab.tiff", {}),
    ):
        response = client.request(method, path, **kwargs)
        assert response.is_success, response.text
        encoded_name = response.headers["Content-Disposition"].split("filename*=UTF-8''")[1]
        assert unquote(encoded_name) == name + suffix


@pytest.mark.parametrize("entrypoint", ["local", "upload", "job", "cli"])
def test_wbpp_entrypoints_stream_and_preserve_common_fits_scale(client, tmp_path, monkeypatch, entrypoint):
    lights, darks = tmp_path / "lights", tmp_path / "darks"
    lights.mkdir()
    darks.mkdir()
    source = np.full((32, 32), 100_000, dtype=np.uint32)
    source += np.arange(source.shape[1], dtype=np.uint32) * 1000
    dark = np.full_like(source, 10_000)
    for i in range(3):
        (lights / f"light{i}.fits").write_bytes(fits_bytes(source))
        (darks / f"dark{i}.fits").write_bytes(fits_bytes(dark))

    observed = []
    original = wbpp_streaming.integrate_frames_streaming

    def observe_staged_inputs(sources, *args, **kwargs):
        assert all(isinstance(path, Path) and path.is_file() for path in sources)
        observed.append((kwargs["method"], [*sources]))
        return original(sources, *args, strip_rows=7, **kwargs)

    monkeypatch.setattr(wbpp_streaming, "integrate_frames_streaming", observe_staged_inputs)
    if entrypoint == "local":
        response = client.post("/api/stacking/wbpp-local", json={
            "lights_dir": str(lights), "darks_dir": str(darks),
            "integration_method": "average", "use_quality_weights": False,
        })
        assert response.is_success, response.text
        pixels, header = export(client, response.json()["document"]["id"])
    elif entrypoint in {"upload", "job"}:
        files = [(role, (p.name, p.read_bytes())) for role, folder in (("lights", lights), ("darks", darks))
                 for p in sorted(folder.iterdir())]
        endpoint = "/api/stacking/run" if entrypoint == "upload" else "/api/jobs/stacking-upload"
        response = client.post(endpoint, files=files, data={
            "integration_method": "average", "do_align": "false", "use_quality_weights": "false",
        })
        result = wait_for_job(client, response)[1] if entrypoint == "job" else response.json()
        assert response.is_success, response.text
        pixels, header = export(client, result["document"]["id"])
    else:
        destination = tmp_path / "master.fits"
        assert cli(["stack", "--lights", str(lights), "--darks", str(darks), "--method", "average",
                    "--no-align", "--equal-weights", "-o", str(destination)]) == 0
        pixels, header = fits.getdata(destination, header=True)
    assert [method for method, _ in observed] == ["calibration_median", "average"]
    np.testing.assert_allclose(pixels * header["WBPPFSCL"], source - dark, atol=0.03, rtol=0)
    deadline = time.monotonic() + 3
    while any(path.exists() for _, paths in observed for path in paths) and time.monotonic() < deadline:
        time.sleep(0.025)
    assert not any(path.exists() for _, paths in observed for path in paths)


def test_ser_qa_sends_original_16bit_pixels_to_the_upload_pipeline(tmp_path, monkeypatch):
    from backend.api import v95_routes
    from backend.engine.lucky_imaging import build_ser_header_bytes
    from scripts.realworld_stress_test import test_planetary_video as check_planetary_video

    frames = np.arange(2 * 80 * 96, dtype="<u2").reshape(2, 80, 96) + 256
    source = tmp_path / "mono16.ser"
    source.write_bytes(build_ser_header_bytes(96, 80, 2, pixel_depth=16) + frames.tobytes())

    def verify_uploaded_frames(decoded, **kwargs):
        recovered = np.rint(np.asarray(decoded) * 65535).astype(np.uint16)
        np.testing.assert_array_equal(recovered, frames)
        return decoded[0], {"total_frames": 2, "kept_frames": 1, "ap_count": 1, "mtf_gain": 1.0}

    monkeypatch.setattr(v95_routes, "run_lucky_imaging_pipeline", verify_uploaded_frames)
    result = check_planetary_video(source, expected_ser_depth=16)
    assert result["source_pixel_depth"] == 16 and result["shape"] == [80, 96]

def test_photometry_calibration_and_report_metadata(tmp_path, client, capsys):
    from examples.measurement_inputs import write_inputs

    write_inputs(tmp_path)
    frames = [tmp_path / f"stars{i}.fits" for i in range(2)]
    args = ["photometry", *(str(f) for f in frames), "--target", "20,45", "--comps", "70,45"]
    table, report = tmp_path / "curve.csv", tmp_path / "report.txt"
    assert cli(args + ["--csv", str(table)]) == 0
    with table.open() as stream:
        row = next(csv.DictReader(stream))
    assert row["MagnitudeType"] == "differential" and float(row["Mag"]) == pytest.approx(0, abs=1e-4)
    assert cli(args + ["--aavso", str(report)]) == 1
    assert "--comp-mags" in capsys.readouterr().err
    assert not report.exists()

    doc_ids = [upload(client, f.name, f.read_bytes()) for f in frames]
    response = client.post("/api/v115/photometry/run-docs", json={
        "doc_ids": doc_ids, "target_xy": [20, 45], "comp_xys": [[70, 45]],
    })
    assert response.is_success, response.text
    assert response.json()["magnitude_type"] == "differential"
    assert response.json()["aavso"] is None

    assert cli(args + ["--comp-mags", "10", "--comp-label", "C1", "--chart", "TESTCHART",
                       "--obscode", "TEST", "--name", "SYNTHETIC", "--aavso", str(report)]) == 0
    measurement = [row.split(",") for row in report.read_text().splitlines() if not row.startswith("#")][0]
    assert measurement[2] == "10.0000" and measurement[6:8] == ["STD", "C1"]
    assert measurement[9:11] == ["na", "na"]
    assert measurement[13] == "TESTCHART"


def test_stack_rejects_mismatched_calibration_frames(tmp_path, capsys, client):
    from examples.measurement_inputs import write_inputs

    write_inputs(tmp_path)
    stack = ["stack", "--lights", str(tmp_path / "light.fits"), "--no-align", "--no-cosmetic",
             "--method", "average", "--equal-weights"]
    master = tmp_path / "master.fits"
    assert cli(stack + ["--darks", str(tmp_path / "dark.fits"), "-o", str(master)]) == 0
    np.testing.assert_allclose(fits.getdata(master), 0.375)
    for role in ("--darks", "--biases", "--flats", "--flat-darks"):
        target = tmp_path / f"invalid-{role}.fits"
        assert cli(stack + [role, str(tmp_path / "other-dark.fits"), "-o", str(target)]) == 1
        message = capsys.readouterr().err
        assert "light.fits" in message and "(32, 32)" in message and "(16, 16)" in message
        assert not target.exists()


    lights, darks = tmp_path / "lights", tmp_path / "darks"
    lights.mkdir()
    darks.mkdir()
    (lights / "light.fits").write_bytes((tmp_path / "light.fits").read_bytes())
    (darks / "dark.fits").write_bytes((tmp_path / "other-dark.fits").read_bytes())
    response = client.post("/api/stacking/wbpp-local", json={"lights_dir": str(lights), "darks_dir": str(darks)})
    assert response.status_code == 422 and "Dark" in response.json()["detail"]
