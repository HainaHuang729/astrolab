# AstroLab — 32-bit Linear Astrophotography & RAW Darkroom

[Documentation](docs/Documentation.md) · [Function Wiki](docs/reference/README.md) · [Basic examples](docs/examples/README.md)

> **[中文](README.md)** | **English**  
> **License**: [MIT License](LICENSE) · **Version**: `v11.5.0` · **Platform**: macOS Apple Silicon (`.dmg`) / Linux & Windows (Web Source Mode)

**AstroLab** is a full-pipeline **32-bit floating-point linear** astrophotography & camera RAW darkroom workstation. It combines **WBPP 3.0 multi-night calibration & streaming stacking, SPCC/SPFC spectrophotometric calibration, empirical PSF aberration restoration (`BXT-Lite`), 2D FFT periodic notch filtering, linear physical dehazing (`LinearDehaze`), `.SER` planetary lucky imaging, sky-ground starscape dual-stacking**, and a **WebGL2 `RGBA16F` real-time viewport**.

![AstroLab Darkroom UI](docs/images/astrolab_darkroom_ui.png)

---

## Showcase: `LinearDehaze` in Linear Space (Sony A7R II 42MP `.ARW`, 100% Crops)

Physical Dark Channel Prior + Fast Guided Filter scattering inversion in linear photon space recovers distant bridge towers, city skylines, and an approaching Boeing 747 through heavy marine haze without bright-target halos:

![LinearDehaze 100% Comparison](docs/images/dehaze_comparison.jpg)

---

## Quick Start (30 Seconds)

### Option 1: macOS Apple Silicon Standalone App (Recommended)
1. Download `AstroLab-11.5.0-AppleSilicon.dmg` from [**GitHub Releases**](https://github.com/HainaHuang729/astrolab/releases).
2. Drag **`AstroLab.app`** into your `Applications` folder.
3. **First-launch Gatekeeper bypass** (the app uses free ad-hoc signing; macOS will prompt on first launch):
   - **Method A**: Hold `Control` + click (or right-click) `AstroLab.app` in `Applications` → **Open** → click **Open** again (one-time only).
   - **Method B**: Or run in Terminal:
     ```bash
     xattr -cr /Applications/AstroLab.app && open /Applications/AstroLab.app
     ```

### Option 2: Run from Source (macOS / Linux / Windows)
```bash
git clone https://github.com/HainaHuang729/astrolab.git
cd astrolab
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run.sh
# Open http://127.0.0.1:8766 in your browser
```

---

## 3-Minute Workflow Guide

### A. Deep-Sky FITS / XISF Pipeline
1. **Stacking (`叠加`)**: Open WBPP 3.0, load Lights / Darks / Biases / Flats (supports direct macOS folder ingest, multi-filter grouping, and CFA Drizzle).
2. **Linear Develop (`冲洗` tab)**: `AutoCrop` → `GC` / `MGC` gradient removal → `SPCC` / `SPFC` + `SCNR` → continuous radial `BXT-Lite` + `MLT` / `MultiscaleTGV`. Or click **`⚡ 一键处理 ▾`** in the topbar for one-click presets.
3. **Nonlinear Edit (`编辑` tab)**: `MAS` / `GHS` stretch → `Curves` / `HDRMT` / `LHE` → `SelectiveColor` → starless separation & `Ha` continuum-subtracted blending.
4. **Export (`导出`)**: Export 16/32-bit TIFF, FITS, XISF, or JPEG/PNG with `Display P3 / AdobeRGB / sRGB` ICC profiles.

### B. Camera RAW (`.ARW / .CR3 / .NEF / .RAF / .DNG / .ORF`)
1. Choose decode mode in the top-left selector: **`RAW:天文线性`** (pure linear), **`RAW:摄影色彩`** (camera WB), or **`RAW:原始CFA`**.
2. EXIF metadata (Camera, Lens, Focal Length, Aperture, Shutter, ISO, Bayer pattern) is extracted automatically.
3. Open **`冲洗 → 2 去光害 → 物理去雾 Dehaze`** for exposure recovery, vignette compensation, and halo-free dehazing.

---

## Verification & CLI

```bash
# Run all 6 automated release gates (100 pytest + 52 benchmarks + GPU/memory redline + smoke + UI)
make release-check

# Run multi-brand real camera RAW & deep-sky FITS end-to-end stress test
.venv/bin/python scripts/realworld_stress_test.py

# Batch CLI
./astrolab auto input.fits -o output.fits --preset broadband_nebula
./astrolab benchmark
```

WBPP stages intermediate frames on disk and uses a shared scale for FITS inputs. The master FITS header records the divisor in `WBPPFSCL`.
The photometry CLI reads FITS timestamps and filter metadata. Use `--times-jd` for explicit UTC exposure midpoints and `--filter` for an explicit band.

## Contributing & License
Released under the [MIT License](LICENSE). Contributions and real camera RAW/FITS compatibility samples are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

WBPP reports incompatible calibration dimensions or channels. Photometry without catalog magnitudes produces a differential CSV. Standardized AAVSO output requires a catalog zero point and observing metadata. [Calibration and photometry examples](docs/examples/README.md#校准帧与测光零点的可复现实例)
