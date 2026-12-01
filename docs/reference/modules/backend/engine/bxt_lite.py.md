# AstroLab reference for `backend/engine/bxt_lite.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/bxt_lite.py)

## `_extract_empirical_psf_patch`

```python
def _extract_empirical_psf_patch( plane: np.ndarray, stars: list[dict[str, float]], radius: int = 8, ) -> np.ndarray | None
```

> Align & median-stack unsaturated isolated stars to capture true non-symmetric 2D PSF (coma/astigmatism/trailing).

[Source](../../../../../backend/engine/bxt_lite.py#L21-L85)

## `_pad_or_crop_psf`

```python
def _pad_or_crop_psf(psf: np.ndarray, size: int) -> np.ndarray
```

Implementation excerpt

~~~python
ph, pw = psf.shape[:2]
if ph == size and pw == size:
    return psf
out = np.zeros((size, size), dtype=np.float32)
…
~~~

[Source](../../../../../backend/engine/bxt_lite.py#L88-L105)

## `_estimate_psf_minor_sigma`

```python
def _estimate_psf_minor_sigma(psf: np.ndarray) -> float
```

> Estimate the tightest axis Gaussian-equivalent sigma of an empirical 2D PSF.

[Source](../../../../../backend/engine/bxt_lite.py#L108-L123)

## `_rotate_psf`

```python
def _rotate_psf(psf: np.ndarray, angle_deg: float) -> np.ndarray
```

> Rotate a normalized 2D PSF patch around its center for radial optical symmetry.

[Source](../../../../../backend/engine/bxt_lite.py#L126-L140)

## `_tile_bounds`

```python
def _tile_bounds(length: int, grid_n: int) -> list[tuple[int, int]]
```

Implementation excerpt

~~~python
step = max(32, math.ceil(length / grid_n))
return [(start, min(start + step, length)) for start in range(0, length, step)]
~~~

[Source](../../../../../backend/engine/bxt_lite.py#L143-L145)

## `_interpolate_radial_psf_grid`

```python
def _interpolate_radial_psf_grid( lum: np.ndarray, stars: list[dict[str, float]], global_psf: np.ndarray, rows: list[tuple[int, int]], cols: list[tuple[int, int]], psf_radius: int, ) -> list[list[np.ndarray]]
```

> Build spatially continuous PSF field using local stars + radial optical symmetry fallback.

[Source](../../../../../backend/engine/bxt_lite.py#L148-L235)

## `_regularized_rl_2d`

```python
def _regularized_rl_2d( plane: np.ndarray, psf: np.ndarray, iterations: int = 12, reg_weight: float = 0.0012, deringing: float = 0.012, sparsity_weight: float = 0.025, ) -> np.ndarray
```

> Wiener optical-aberration inverse toward round diffraction target + sparse Huber/RL polish.

[Source](../../../../../backend/engine/bxt_lite.py#L238-L310)

## `_tiled_spatial_psf_deconv_plane`

```python
def _tiled_spatial_psf_deconv_plane( plane: np.ndarray, psf_grid: list[list[np.ndarray]], rows: list[tuple[int, int]], cols: list[tuple[int, int]], iterations: int, reg_weight: float = 0.0012, ) -> np.ndarray
```

Implementation excerpt

~~~python
h, w = plane.shape[:2]
if len(rows) == len(cols) == 1:
    return _regularized_rl_2d(plane, psf_grid[0][0], iterations=iterations, reg_weight=reg_weight)
…
~~~

[Source](../../../../../backend/engine/bxt_lite.py#L313-L374)

## `bxt_lite_deconvolution`

```python
def bxt_lite_deconvolution( data: np.ndarray, correct_only: bool = False, sharpen_stars: float = 0.45, adjust_halos: float = 0.25, sharpen_nonstellar: float = 0.40, grid_n: int = 3, iterations: int = 12, align_channels: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Physical BXT-Lite: chromatic alignment + 2D non-symmetric empirical PSF correction + decoupled star/nebula sharpening.

[Source](../../../../../backend/engine/bxt_lite.py#L377-L489) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L276) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L72) · [Call site in test_v85.py](../../../../../backend/tests/test_v85.py#L57)
