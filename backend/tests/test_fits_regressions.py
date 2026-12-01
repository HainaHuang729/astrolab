"""Regression coverage for FITS conversion and image processing."""

import hashlib
import io
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits
from astropy.wcs import WCS
from fastapi.testclient import TestClient
from PIL import Image, ImageCms

from backend.engine.astrometry import parse_wcs, wcs_reproject_image
from backend.engine.bxt_lite import bxt_lite_deconvolution
from backend.engine.dehaze import linear_physical_dehaze
from backend.engine.fft_filter import _build_notch_mask, fft_notch_filter
from backend.engine.io_handler import export_image_bytes, load_image_bytes
from backend.main import app


def test_cli_fits_conversion_preserves_physical_data(tmp_path):
    images = {
        "calibrated": np.array([[-0.02, 0, np.nan], [0.3, 2, 5]], dtype=np.float32),
        "invalid": np.array([[0.25, 0.5, 0.75], [np.inf, -np.inf, np.nan]], dtype=np.float32),
        "unsigned": np.arange(64, dtype=np.uint16).reshape(8, 8),
    }
    paths = []
    for name, pixels in images.items():
        path = tmp_path / f"{name}.fits"
        hdu = fits.PrimaryHDU(pixels)
        hdu.header.update(BUNIT="Jy/beam", CTYPE1="RA---TAN", CTYPE2="DEC--TAN",
                          CRPIX1=3.0, CRPIX2=3.0, CRVAL1=90.0, CRVAL2=30.0,
                          CDELT1=-0.05, CDELT2=0.05)
        hdu.writeto(path)
        paths.append(path)
    converted = tmp_path / "converted"
    subprocess.run(
        [sys.executable, "-m", "backend.cli", "convert", *map(str, paths),
         "--to", "fits", "-o", str(converted)],
        check=True,
        capture_output=True,
        text=True,
    )
    for name, pixels in images.items():
        actual, header = fits.getdata(converted / f"{name}.fits", header=True)
        np.testing.assert_array_equal(actual, pixels)
        assert header["BUNIT"] == "Jy/beam"
        assert header["BITPIX"] == -32
        assert "BSCALE" not in header and "BZERO" not in header
        assert isinstance(header["CRVAL1"], float)
        np.testing.assert_allclose(WCS(header).pixel_to_world_values(2, 2), [90, 30])


def run_cli_convert(inputs, output, fmt="fits"):
    return subprocess.run(
        [sys.executable, "-m", "backend.cli", "convert", *map(str, inputs),
         "--to", fmt, "-o", str(output)],
        capture_output=True,
        text=True,
        timeout=60,
    )


@pytest.mark.parametrize("same_directory", [False, True])
def test_cli_fits_conversion_rejects_collisions_before_writing(tmp_path, same_directory):
    night_a = tmp_path / "night-a"
    night_b = night_a if same_directory else tmp_path / "night-b"
    night_a.mkdir()
    night_b.mkdir(exist_ok=True)
    first = night_a / ("M42.fit" if same_directory else "M42.fits")
    second = night_b / "M42.fits"
    fits.writeto(first, np.full((4, 4), 0.25))
    fits.writeto(second, np.full((4, 4), 0.75))
    original = {path: path.read_bytes() for path in (first, second)}
    output = night_a if same_directory else tmp_path / "export"

    result = run_cli_convert([first, second], output)

    assert result.returncode != 0
    assert "冲突" in result.stderr
    assert not result.stdout
    assert all(path.read_bytes() == raw for path, raw in original.items())
    if same_directory:
        assert set(output.iterdir()) == set(original)
    else:
        assert not output.exists()


def test_cli_convert_preserves_dotted_stems_and_existing_outputs(tmp_path):
    first = tmp_path / "M42.v1.fits"
    second = tmp_path / "M42.v2.fits"
    fits.writeto(first, np.full((4, 4), 0.25, dtype=np.float32))
    fits.writeto(second, np.full((4, 4), 0.75, dtype=np.float32))
    output = tmp_path / "export"
    result = run_cli_convert([first, second], output, "png")
    assert result.returncode == 0, result.stderr
    assert {path.name for path in output.iterdir()} == {"M42.v1.png", "M42.v2.png"}
    levels = []
    for version in (1, 2):
        with Image.open(output / f"M42.v{version}.png") as png:
            assert png.format == "PNG"
            levels.append(np.asarray(png).mean())
    assert levels[0] < levels[1]

    existing = output / "M42.v2.png"
    original = existing.read_bytes()
    (output / "M42.v1.png").unlink()
    result = run_cli_convert([first, second], output, "png")
    assert result.returncode != 0
    assert "冲突" in result.stderr
    assert set(output.iterdir()) == {existing}
    assert existing.read_bytes() == original


@pytest.mark.parametrize("command", ["run", "auto", "process"])
def test_recipe_cli_preflights_source_collisions(tmp_path, command):
    recipe = tmp_path / "recipe.json"
    recipe.write_text('{"steps":[{"op":"invert","params":{}}]}', encoding="utf-8")
    args = {
        "run": ["run", "invert"],
        "auto": ["auto"],
        "process": ["process", "--recipe", str(recipe)],
    }[command]
    paths = [tmp_path / "safe.fits", tmp_path / "M42.fit", tmp_path / "M42.fits"]
    for path, value in zip(paths, (0.15, 0.25, 0.60)):
        fits.writeto(path, np.full((4, 4), value, dtype=np.float32))
    output = tmp_path / "export"
    output.mkdir()
    protected = output / "M42.fits"
    protected.symlink_to(paths[-1])
    before = [hashlib.sha256(path.read_bytes()).hexdigest() for path in paths]
    result = subprocess.run(
        [sys.executable, "-m", "backend.cli", *args, *map(str, paths),
         "--format", "fits", "-o", str(output)],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode != 0
    assert "冲突" in result.stderr
    assert not result.stdout
    assert [hashlib.sha256(path.read_bytes()).hexdigest() for path in paths] == before
    assert list(output.iterdir()) == [protected]
    assert protected.is_symlink()


def test_recipe_cli_preserves_dotted_stems(tmp_path):
    paths = [tmp_path / f"M42.v{version}.fits" for version in (1, 2)]
    for path in paths:
        fits.writeto(path, np.full((4, 4), 0.25, dtype=np.float32))
    output = tmp_path / "export"
    result = subprocess.run(
        [sys.executable, "-m", "backend.cli", "run", "invert", *map(str, paths),
         "--format", "fits", "-o", str(output)],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert {path.name for path in output.iterdir()} == {"M42.v1.fits", "M42.v2.fits"}
    for path in paths:
        assert np.mean(fits.getdata(output / path.name)) == 0.75


def test_cli_fits_conversion_preserves_science_extensions(tmp_path):
    source = tmp_path / "observation.fits"
    science = np.arange(16, dtype=np.float32).reshape(4, 4) - 8
    flags = np.array([0, 1, 256, 32768] * 4, dtype=np.uint16).reshape(4, 4)
    errors = np.full((4, 4), 0.125, dtype=np.float32)
    fits.HDUList([
        fits.PrimaryHDU(header=fits.Header({"TELESCOP": "Fixture"})),
        fits.ImageHDU(science, header=fits.Header({"BUNIT": "Jy/beam", "EXTVER": 2}), name="SCI"),
        fits.ImageHDU(flags, name="DQ"),
        fits.ImageHDU(errors, header=fits.Header({"BUNIT": "Jy/beam"}), name="ERR"),
        fits.BinTableHDU.from_columns([fits.Column(name="EXPTIME", format="E", array=[60.0])], name="META"),
    ]).writeto(source, checksum=True)
    output = tmp_path / "converted"
    result = run_cli_convert([source], output)
    assert result.returncode == 0, result.stderr
    converted = output / source.name
    with fits.open(converted, checksum=True) as hdul:
        assert [hdu.name for hdu in hdul] == ["PRIMARY", "SCI", "DQ", "ERR", "META"]
        assert hdul[0].data is None
        assert hdul[0].header["TELESCOP"] == "Fixture"
        assert hdul["SCI"].header["EXTVER"] == 2
        assert hdul["SCI"].header["BUNIT"] == hdul["ERR"].header["BUNIT"] == "Jy/beam"
        np.testing.assert_array_equal(hdul["SCI"].data, science)
        np.testing.assert_array_equal(hdul["DQ"].data, flags)
        np.testing.assert_array_equal(hdul["ERR"].data, errors)
        np.testing.assert_array_equal(hdul["META"].data["EXPTIME"], [60.0])
    assert converted.read_bytes() == source.read_bytes()


def test_nonfinite_fits_preview_preserves_finite_pixels():
    buf = io.BytesIO()
    fits.writeto(buf, np.array([[0.25, 0.5, 0.75], [np.inf, -np.inf, np.nan]], dtype=np.float32))
    pixels, _ = load_image_bytes("invalid.fits", buf.getvalue())
    np.testing.assert_array_equal(pixels, [[0.25, 0.5, 0.75], [0, 0, 0]])


def test_icc_profiles_are_not_silently_substituted(monkeypatch):
    original_exists = Path.exists
    monkeypatch.setattr(Path, "exists", lambda path: False if "ColorSync" in path.parts else original_exists(path))
    pixels = np.full((8, 8, 3), 0.2, dtype=np.float32)
    for profile_name in ("display_p3", "adobergb"):
        with pytest.raises(ValueError, match=f"ICC profile {profile_name} is unavailable"):
            export_image_bytes(pixels, {}, "png", icc_profile=profile_name)
    output = export_image_bytes(pixels, {}, "png", icc_profile="srgb")[0]
    with Image.open(io.BytesIO(output)) as image:
        icc = ImageCms.getOpenProfile(io.BytesIO(image.info["icc_profile"]))
        assert ImageCms.getProfileDescription(icc).strip().startswith("sRGB")


def test_local_drizzle_drop_shrink_uses_dark_calibrated_frames(tmp_path):
    lights, darks = tmp_path / "light", tmp_path / "dark"
    lights.mkdir()
    darks.mkdir()
    pixels = np.full((24, 24), 0.6, dtype=np.float32)
    pixels[8:16, 8:16] = 0.7
    for i in range(2):
        fits.writeto(lights / f"light{i}.fits", pixels)
    fits.writeto(darks / "dark.fits", np.full_like(pixels, 0.25))

    with TestClient(app) as client:
        outputs = []
        for drop_size, dark_dir in ((1.0, str(darks)), (0.65, str(darks)), (0.65, None)):
            response = client.post("/api/stacking/wbpp-local", json={
                "lights_dir": str(lights), "darks_dir": dark_dir, "drizzle_scale": 2,
                "drop_size": drop_size, "integration_method": "average", "use_quality_weights": False,
            })
            assert response.status_code == 200, response.text
            doc_id = response.json()["document"]["id"]
            exported = client.get(f"/api/documents/{doc_id}/export?fmt=fits")
            assert exported.status_code == 200
            result = fits.getdata(io.BytesIO(exported.content))
            assert result.shape == (48, 48)
            outputs.append(np.median(result))
    np.testing.assert_allclose(outputs, [0.35, 0.35, 0.60], rtol=1e-6)


def test_rotated_wcs_reprojection_and_late_xisf_cards():
    size = 80
    pixels = np.zeros((size, size), dtype=np.float32)
    pixels[25, 62] = 1
    base = dict(CTYPE1="RA---TAN", CTYPE2="DEC--TAN", CRPIX1=40.0, CRPIX2=40.0,
                CRVAL1=90.0, CRVAL2=30.0)
    scale = 0.002
    pc = {**base, "CDELT1": -scale, "CDELT2": scale,
          "PC1_1": 0.0, "PC1_2": -1.0, "PC2_1": 1.0, "PC2_2": 0.0}
    cd = {**base, "CD1_1": 0.0, "CD1_2": scale, "CD2_1": scale, "CD2_2": 0.0}
    registered = wcs_reproject_image(pixels, pc, cd, pixels.shape)
    assert np.unravel_index(np.argmax(registered), registered.shape) == (25, 62)

    for header in (pc, {**{f"TEST{i}": i for i in range(45)}, **pc}):
        data, metadata = load_image_bytes("test.xisf", export_image_bytes(pixels, header, "xisf")[0])
        np.testing.assert_array_equal(data, pixels)
        recovered_wcs = parse_wcs(metadata, size, size)
        assert recovered_wcs is not None
        np.testing.assert_allclose(recovered_wcs.pixel_to_world_values(62, 25),
                                   WCS(fits.Header(cd)).pixel_to_world_values(62, 25))


@pytest.mark.parametrize("size", [4, 8])
def test_linear_dehaze_small_image(size):
    result, _ = linear_physical_dehaze(np.full((size, size, 3), 0.3, dtype=np.float32))
    assert result.shape == (size, size, 3)
    assert np.isfinite(result).all()


@pytest.mark.parametrize("short", [32, 48, 49, 64, 65])
@pytest.mark.parametrize("transpose", [False, True])
def test_bxt_lite_covers_narrow_crops(short, transpose):
    y, x = np.indices((short, 128), dtype=np.float32)
    pixels = 0.04 + 0.6 * np.exp(-((x - 64) ** 2 / 8 + (y - short // 2) ** 2 / 4))
    if transpose:
        pixels = pixels.T
    result, _ = bxt_lite_deconvolution(pixels)
    assert result.shape == pixels.shape
    assert np.isfinite(result).all()
    assert result.min() > 0


def test_fft_nyquist_notch_is_symmetric_and_honors_radius():
    y, x = np.indices((128, 128))
    tone = np.cos(2 * np.pi * (-64 * x - 44 * y) / 128)
    pixels = (0.5 + 0.1 * tone).astype(np.float32)
    result, metrics = fft_notch_filter(pixels, auto_detect=False, custom_notches=[[-0.5, -44 / 128, 2]])
    assert np.abs(np.sum((result - 0.5) * tone) / np.sum(tone**2)) < 1e-6
    assert metrics["periodic_energy_reduction_pct"] == 100

    for h, w in [(128, 128), (127, 129)]:
        narrow = _build_notch_mask((h, w), {(20, 0): 2}, strength=0.5)
        reflected = narrow[np.ix_((2 * (h // 2) - np.arange(h)) % h,
                                  (2 * (w // 2) - np.arange(w)) % w)]
        np.testing.assert_allclose(narrow, reflected, atol=1e-7)
    self_conjugate = _build_notch_mask((128, 128), {(0, 0): 2}, strength=0.5)
    assert self_conjugate[0, 0] == 0.5
    wider, _ = fft_notch_filter(pixels, auto_detect=False, custom_notches=[[-0.5, -38 / 128, 12]])
    narrower, _ = fft_notch_filter(pixels, auto_detect=False, custom_notches=[[-0.5, -38 / 128, 2]])
    assert wider.std() < narrower.std() / 2
