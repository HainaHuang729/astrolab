"""Tests for AstroLab v1.2 CLI parity additions (ai-run, ai-models, star-separate/recombine, nightscape, lucky)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from backend.cli import build_parser, main as cli_main
from backend.engine.io_handler import export_image_bytes, load_image_bytes
from backend.engine.lucky_imaging import write_ser_file


def _save_fits(path: Path, data: np.ndarray) -> Path:
    raw, _, _ = export_image_bytes(data.astype(np.float32), {"OBJECT": path.stem}, fmt="fits")
    path.write_bytes(raw)
    return path


def _make_nightscape_frame(h: int = 96, w: int = 96, *, shift_x: float = 0.0, add_stars: bool = True) -> np.ndarray:
    rng = np.random.default_rng(42)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    horizon = 0.56 * h + 3.0 * np.sin(xx / 15.0)
    sky = np.clip((horizon - yy) / 4.0, 0.0, 1.0)
    img = np.zeros((h, w, 3), dtype=np.float32)
    # Sky gradient + warm forest silhouette
    img[..., 0] = sky * 0.06 + (1.0 - sky) * 0.025
    img[..., 1] = sky * 0.09 + (1.0 - sky) * 0.045
    img[..., 2] = sky * 0.16 + (1.0 - sky) * 0.030
    if add_stars:
        for sx, sy, amp in [(24.0 + shift_x, 18.0, 0.7), (54.0 + shift_x, 26.0, 0.55), (76.0 + shift_x, 14.0, 0.65)]:
            img += (amp * np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2.0 * 1.4**2)))[..., None]
    img += rng.normal(0.0, 0.002, size=(h, w, 3)).astype(np.float32)
    return np.clip(img, 0.0, 1.0).astype(np.float32)


def test_cli_parser_has_all_35_commands_and_ai_run_defaults() -> None:
    parser = build_parser()
    sub_actions = [a for a in parser._actions if getattr(a, "choices", None) and "ai-run" in a.choices]
    assert len(sub_actions) == 1
    commands = set(sub_actions[0].choices.keys())
    assert len(commands) == 35
    for expected in ("ai-run", "ai-models", "star-separate", "star-recombine", "nightscape", "lucky", "accel"):
        assert expected in commands

    ns = parser.parse_args(["ai-run", "in.fits", "--profile", "openastroai_deconv", "--task", "deconv", "-o", "out.fits"])
    assert ns.tile is None
    assert ns.overlap is None
    assert ns.guard_margin is None
    assert ns.cond is None
    assert ns.auto_linear_norm is None


def test_cli_ai_models_status_and_list(capsys) -> None:
    assert cli_main(["ai-models", "status"]) == 0
    status = json.loads(capsys.readouterr().out)
    assert "profiles" in status and "openastroai_deconv" in status["profiles"]

    assert cli_main(["ai-models", "list"]) == 0
    out = capsys.readouterr().out
    assert "openastroai_denoise_v1" in out
    assert "openastroai_starsep_v1" in out
    assert "openastroai_deconv_v1" in out

    assert cli_main(["accel"]) == 0
    accel = json.loads(capsys.readouterr().out)
    assert "gpu_metal" in accel and "backend" in accel["gpu_metal"]


def test_cli_ai_run_starless_with_stars_out_and_star_sep_recombine(tmp_path: Path) -> None:
    frame = _make_nightscape_frame(128, 128)
    inp = _save_fits(tmp_path / "scene.fits", frame)
    ai_sl = tmp_path / "ai_starless.fits"
    ai_st = tmp_path / "ai_stars.fits"

    assert cli_main([
        "ai-run", str(inp),
        "--profile", "openastroai_starsep",
        "--tile", "128",
        "--overlap", "32",
        "--stars-out", str(ai_st),
        "-o", str(ai_sl),
    ]) == 0
    assert ai_sl.exists() and ai_st.exists()
    sl_arr, _ = load_image_bytes(ai_sl.name, ai_sl.read_bytes())
    assert sl_arr.shape == frame.shape and np.all(np.isfinite(sl_arr))

    cls_sl = tmp_path / "cls_starless.fits"
    cls_st = tmp_path / "cls_stars.fits"
    recomb = tmp_path / "recombined.fits"
    assert cli_main(["star-separate", str(inp), "--starless", str(cls_sl), "--stars", str(cls_st)]) == 0
    assert cli_main(["star-recombine", "--starless", str(cls_sl), "--stars", str(cls_st), "--strength", "0.9", "-o", str(recomb)]) == 0
    rec_arr, _ = load_image_bytes(recomb.name, recomb.read_bytes())
    assert rec_arr.shape == frame.shape and np.all(np.isfinite(rec_arr))


def test_cli_nightscape_composite_dual_stack_and_lucky(tmp_path: Path) -> None:
    sky = _save_fits(tmp_path / "sky.fits", _make_nightscape_frame(96, 96, shift_x=0.0))
    ground = _save_fits(tmp_path / "ground.fits", _make_nightscape_frame(96, 96, shift_x=2.0))
    comp_out = tmp_path / "comp.fits"
    assert cli_main(["nightscape", "composite", "--sky", str(sky), "--ground", str(ground), "-o", str(comp_out)]) == 0
    assert comp_out.exists()

    dual_out = tmp_path / "dual.fits"
    assert cli_main(["nightscape", "dual-stack", str(sky), str(ground), "-o", str(dual_out)]) == 0
    assert dual_out.exists()

    # Synthetic SER planetary frames for lucky imaging
    yy, xx = np.mgrid[0:64, 0:64].astype(np.float32)
    planet = 0.05 + 0.75 * np.exp(-((xx - 32.0) ** 2 + (yy - 32.0) ** 2) / (2.0 * 7.0**2))
    frames = [np.clip(np.roll(planet, shift=i % 2, axis=1), 0.0, 1.0).astype(np.float32) for i in range(6)]
    ser_path = write_ser_file(tmp_path / "jupiter.ser", frames, pixel_depth=16)
    lucky_out = tmp_path / "lucky.fits"
    assert cli_main(["lucky", str(ser_path), "--keep", "0.5", "--ap-size", "32", "-o", str(lucky_out)]) == 0
    lk_arr, _ = load_image_bytes(lucky_out.name, lucky_out.read_bytes())
    assert lk_arr.shape == (64, 64) and np.all(np.isfinite(lk_arr))
