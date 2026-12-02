# AstroLab reference for `backend/engine/diagnostics.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/diagnostics.py)

## `_lum2d`

```python
def _lum2d(data: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
if data.ndim == 2:
    return data.astype(np.float32, copy=False)
return (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]).astype(np.float32)
~~~

[Source](../../../../../backend/engine/diagnostics.py#L18-L21)

## `_measure_zone_stars`

```python
def _measure_zone_stars(zone_lum: np.ndarray, zone_cx: float, zone_cy: float, img_cx: float, img_cy: float) -> dict[str, Any]
```

Implementation excerpt

~~~python
stars = detect_stars(zone_lum, threshold_sigma=4.0, max_stars=20)
fwhms: list[float] = []
betas: list[float] = []
eccs: list[float] = []
…
~~~

[Source](../../../../../backend/engine/diagnostics.py#L24-L55)

## `aberration_inspector`

```python
def aberration_inspector( data: np.ndarray, tile_size: int = 128, border_px: int = 3, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Build 3x3 100% pixel mosaic (TL/TC/TR/ML/C/MR/BL/BC/BR) and diagnose field curvature / tilt.

[Source](../../../../../backend/engine/diagnostics.py#L58-L139) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L48)

## `render_tilt_heatmap_png`

```python
def render_tilt_heatmap_png( data: np.ndarray, width_px: int = 480, height_px: int = 340, ) -> tuple[bytes, dict[str, Any]]
```

> Render 2D spatial FWHM & sensor tilt contour heatmap PNG with star overlays.

[Source](../../../../../backend/engine/diagnostics.py#L142-L240) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L53)

## `smart_advisor_diagnose`

```python
def smart_advisor_diagnose( data: np.ndarray, header: dict[str, Any] | None = None, ) -> dict[str, Any]
```

> Audit optical tilt, background gradient, noise SNR, clipping, color cast, and recommend pipeline.

[Source](../../../../../backend/engine/diagnostics.py#L243-L458) · [Call site in test_v6.py](../../../../../backend/tests/test_v6.py#L58)

## `render_timelapse_gif`

```python
def render_timelapse_gif( frames: list[np.ndarray], duration_ms: int = 350, max_dim: int = 720, apply_stf: bool = True, ) -> bytes
```

> Render a multi-frame Blink / Comet sequence into a lossless-preview animated GIF.

[Source](../../../../../backend/engine/diagnostics.py#L461-L497) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L190)

## `probe_single_star_psf`

```python
def probe_single_star_psf( data: np.ndarray, x: float, y: float, header: dict[str, Any] | None = None, box_radius: int = 15, ) -> dict[str, Any]
```

> Interactive Single-Star Moffat PSF Inspector & Aperture Photometry Probe.

[Source](../../../../../backend/engine/diagnostics.py#L500-L611) · [Call site in test_v85.py](../../../../../backend/tests/test_v85.py#L89)
