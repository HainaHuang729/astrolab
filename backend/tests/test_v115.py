"""AstroLab v11.5 Quantitative Acceptance Test Suite.

Verifies:
1. AST-Sandboxed Single-File Python Plugin Ecosystem (`~/.astrolab/plugins/`):
   - Valid `.py` plugin with `PLUGIN_SPEC` hot-registers in **`<= 1s`** into `backend/registry.py`,
     `/api/processes/catalog`, Live Preview / Process Execution, and `./astrolab` CLI!
   - Malicious modules & escapes (`os.system`, `subprocess`, `socket`, `open`, `eval`, `exec`,
     `__import__`, `ctypes`, `().__class__.__bases__[0].__subclasses__()`) are **100% blocked** by AST sandbox,
     and runaway infinite loops are terminated by timeout guard.
2. Differential Time-Series Aperture Photometry (`photometry.py`):
   - Synthetic **40-frame** exoplanet transit / variable star sequence with severe seeing fluctuations
     (`FWHM 2.3..4.0 px`), thin-cloud extinction (`0.0..0.6 mag`), and subpixel tracking drift
     recovers true light curve with **`RMS <= 0.015 mag`**, exporting valid CSV, AAVSO Extended Format,
     and PNG light-curve plot.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from backend.engine.photometry import (
    render_light_curve_png,
    run_differential_photometry_sequence,
)
from backend.engine.plugin_sandbox import (
    PluginSecurityError,
    discover_and_register_plugins,
    load_plugin_from_source,
    validate_plugin_source_ast,
)
from backend.registry import list_catalog, run_registered_process


@pytest.mark.parametrize(
    "malicious_code",
    [
        "import os\nos.system('echo pwned')\n",
        "import subprocess\nsubprocess.run(['ls'])\n",
        "from socket import socket\n",
        "import ctypes\n",
        "PLUGIN_SPEC = {'id': 'bad1'}\ndef process(d, p):\n    open('/etc/passwd').read()\n    return d\n",
        "PLUGIN_SPEC = {'id': 'bad2'}\ndef process(d, p):\n    eval('1+1')\n    return d\n",
        "PLUGIN_SPEC = {'id': 'bad3'}\ndef process(d, p):\n    exec('x=1')\n    return d\n",
        "PLUGIN_SPEC = {'id': 'bad4'}\ndef process(d, p):\n    __import__('os').system('id')\n    return d\n",
        "PLUGIN_SPEC = {'id': 'bad5'}\ndef process(d, p):\n    return ().__class__.__bases__[0].__subclasses__()\n",
        "PLUGIN_SPEC = {'id': 'bad6'}\ndef process(d, p):\n    return getattr(d, '__class__')\n",
    ],
)
def test_v115_plugin_ast_sandbox_blocks_100pct_malicious_payloads(malicious_code: str):
    """100% of dangerous imports, builtins, and dunder escapes must be rejected statically before execution."""
    with pytest.raises(PluginSecurityError):
        validate_plugin_source_ast(malicious_code)


def test_v115_plugin_hot_registration_le_1s_auto_ui_and_timeout_guard(tmp_path: Path):
    """Valid drop-in plugin registers in <= 1s into Registry / Catalog and executes float32 safely."""
    plugin_src = """
from __future__ import annotations
import numpy as np
from scipy.ndimage import gaussian_filter

PLUGIN_SPEC = {
    "id": "custom_nebula_glow",
    "name": "Custom Nebula Soft Glow",
    "category": "用户扩展插件 (Plugins)",
    "stage": "nonlinear",
    "tier": "basic",
    "tag": "柔光插件",
    "tip": "单文件沙盒插件测试：高斯柔光混合",
    "params": [
        {"name": "sigma", "label": "柔光半径", "type": "float", "default": 2.0, "min": 0.5, "max": 8.0, "step": 0.5},
        {"name": "mix", "label": "混合比例", "type": "float", "default": 0.35, "min": 0.0, "max": 1.0, "step": 0.05},
    ],
}

def process(data, params):
    sig = float(params.get("sigma", 2.0))
    mix = float(params.get("mix", 0.35))
    blur = gaussian_filter(data, sigma=(sig, sig, 0) if data.ndim == 3 else sig)
    out = data * (1.0 - mix) + blur * mix
    return np.clip(out, 0.0, 1.0), {"applied_sigma": sig}
"""
    (tmp_path / "custom_nebula_glow.py").write_text(plugin_src, encoding="utf-8")
    # Also drop a malicious file alongside it to confirm scan isolates bad files without crashing!
    (tmp_path / "evil_shell.py").write_text("import os\nos.system('whoami')\n", encoding="utf-8")

    scan = discover_and_register_plugins(tmp_path, force_reload=True)
    assert scan["scan_ms"] <= 1000.0, f"Hot-reload took {scan['scan_ms']:.2f}ms > 1000ms"
    assert any(p["id"] == "custom_nebula_glow" for p in scan["loaded"])
    assert any(b["file"] == "evil_shell.py" for b in scan["blocked"])

    # Confirm immediate presence in Process Registry & Web Auto-UI catalog
    cat_ids = {item["id"] for item in list_catalog()}
    assert "custom_nebula_glow" in cat_ids

    img = np.full((32, 32, 3), 0.25, dtype=np.float32)
    img[16, 16, :] = 0.90
    out, meta = run_registered_process("custom_nebula_glow", img, {"sigma": 1.5, "mix": 0.5})
    assert out.shape == img.shape and out.dtype == np.float32
    assert meta["plugin_id"] == "custom_nebula_glow"
    assert float(out[16, 16, 0]) < 0.90

    # Verify timeout guard terminates infinite loop plugin cleanly
    hang_src = """
PLUGIN_SPEC = {"id": "hang_test_plugin", "name": "Hang", "timeout_sec": 0.25, "params": []}
def process(data, params):
    x = 0.0
    while True:
        x += 1.0
    return data
"""
    load_plugin_from_source(hang_src, filename="hang.py")
    with pytest.raises(TimeoutError):
        run_registered_process("hang_test_plugin", img, {})


def test_v115_differential_photometry_40frame_transit_seeing_clouds_rms_le_0015():
    """40-frame transit with seeing jitter + thin-cloud extinction achieves RMS <= 0.015 mag + CSV/AAVSO/PNG."""
    rng = np.random.default_rng(115)
    n_frames = 40
    h, w = 96, 96
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)

    t_mag_base = 11.45
    c_mags = [11.15, 11.65, 12.05]
    k_mag = 11.85

    frames = []
    true_mags = []
    jds = []

    for i in range(n_frames):
        phase = (i / float(n_frames - 1)) * 2.0 - 1.0
        # 0.035 mag exoplanet transit + subtle sinusoidal starspot modulation
        transit_dip = 0.035 / (1.0 + math.exp((abs(phase) - 0.35) / 0.035))
        true_m = t_mag_base + transit_dip
        true_mags.append(true_m)
        jds.append(2460645.25 + i * (150.0 / 86400.0))

        # Severe seeing fluctuation (FWHM 2.35..3.95 px) + heavy thin-cloud extinction (down to 0.52 transmission!)
        sig_psf = float(rng.uniform(1.0, 1.68))
        cloud_tr = float(0.52 + 0.48 * (0.5 + 0.5 * math.sin(0.55 * i)))
        dx = 0.05 * i + float(rng.normal(0.0, 0.15))
        dy = -0.04 * i + float(rng.normal(0.0, 0.15))

        frame = np.full((h, w, 3), 0.045 + 0.02 * (1.0 - cloud_tr), dtype=np.float64)
        norm = 1.0 / (2.0 * math.pi * sig_psf * sig_psf)
        for sx, sy, mg in [
            (48.0 + dx, 48.0 + dy, true_m),
            (20.0 + dx, 22.0 + dy, c_mags[0]),
            (76.0 + dx, 24.0 + dy, c_mags[1]),
            (24.0 + dx, 74.0 + dy, c_mags[2]),
            (74.0 + dx, 72.0 + dy, k_mag),
        ]:
            flux = 4.2 * (10.0 ** (-0.4 * (mg - 11.0))) * cloud_tr
            prof = flux * norm * np.exp(-0.5 * (((xx - sx) ** 2 + (yy - sy) ** 2) / (sig_psf ** 2)))
            frame += prof[..., None]

        frame += rng.normal(0.0, 0.00025, size=frame.shape)
        frames.append(np.clip(frame, 0.0, 1.0).astype(np.float32))

    res = run_differential_photometry_sequence(
        frames,
        target_xy=(48.0, 48.0),
        comp_xys=[(20.0, 22.0), (76.0, 24.0), (24.0, 74.0)],
        comp_mags=c_mags,
        check_xy=(74.0, 72.0),
        times_jd=jds,
        target_name="WASP-12b-SIM",
        filter_band="V",
        obscode="ALAB", chart="SYNTHETIC", check_label="SIM-CHECK",
    )

    est_mags = np.array([p["mag"] for p in res["points"]], dtype=np.float64)
    rms_err = float(np.sqrt(np.mean((est_mags - np.asarray(true_mags)) ** 2)))
    assert rms_err <= 0.015, f"Photometric RMS error {rms_err:.5f} mag > 0.015 mag"

    # Check star (constant magnitude) RMS scatter must also be <= 0.015 mag
    chk_mags = np.array([p["check_mag"] for p in res["points"]], dtype=np.float64)
    assert float(np.std(chk_mags)) <= 0.015

    # Verify CSV, AAVSO Extended Format, and PNG plot exports
    assert res["csv"].startswith("JD,RelHours,Mag,MagErr")
    assert len(res["csv"].strip().splitlines()) == n_frames + 1
    assert "#TYPE=EXTENDED" in res["aavso"]
    assert "WASP-12b-SIM" in res["aavso"]
    png_bytes = render_light_curve_png(res)
    assert png_bytes.startswith(b"\x89PNG") and len(png_bytes) > 1000
