# AstroLab reference for `backend/engine/advanced.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/advanced.py)

## `_lum2d`

```python
def _lum2d(img: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
if img.ndim == 2:
    return img.astype(np.float32, copy=False)
return (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)
~~~

[Source](../../../../../backend/engine/advanced.py#L17-L20)

## `_match_linear_scale`

```python
def _match_linear_scale( ref: np.ndarray, src: np.ndarray, ov_mask: np.ndarray, ) -> np.ndarray
```

> Scale src linearly (a * src + b per channel) to match ref on unsaturated overlap mask.

[Source](../../../../../backend/engine/advanced.py#L23-L59)

## `_match_linear_scale._fit_1c`

```python
def _fit_1c(r_vals: np.ndarray, s_vals: np.ndarray) -> tuple[float, float]
```

Implementation excerpt

~~~python
if len(r_vals) < 16 or float(np.std(s_vals)) < 1e-5:
    ratio = float(np.median(r_vals) / max(float(np.median(s_vals)), 1e-5))
    return float(np.clip(ratio, 0.25, 32.0)), 0.0
# Robust IRLS/two-pass linear regression
…
~~~

[Source](../../../../../backend/engine/advanced.py#L35-L49)

## `hdr_composition`

```python
def hdr_composition( frames: list[np.ndarray], exposures: list[float] | None = None, binarizing_threshold: float = 0.80, mask_smoothness: float = 3.0, ) -> tuple[np.ndarray, dict[str, Any]]
```

> PixInsight HDRComposition: blend multiple exposures into a non-clipped 32-bit HDR master.

[Source](../../../../../backend/engine/advanced.py#L62-L115) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L39)

## `generate_synthetic_hdr_pair`

```python
def generate_synthetic_hdr_pair( width: int = 320, height: int = 240, seed: int = 71, ) -> tuple[np.ndarray, np.ndarray, np.ndarray]
```

> Generate (long_clipped, short_core, ground_truth_normalized) M42-like HDR test pair.

[Source](../../../../../backend/engine/advanced.py#L118-L164) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L37)

## `_estimate_comet_centers`

```python
def _estimate_comet_centers(arrays: list[np.ndarray]) -> list[tuple[float, float]]
```

> Auto-detect moving diffuse comet center across frames by subtracting static median stack.

[Source](../../../../../backend/engine/advanced.py#L167-L187)

## `comet_alignment`

```python
def comet_alignment( frames: list[tuple[str, np.ndarray]], comet_positions: list[tuple[float, float]] | None = None, start_xy: tuple[float, float] | None = None, end_xy: tuple[float, float] | None = None, star_subtract: bool = True, ) -> dict[str, Any]
```

> PixInsight CometAlignment: separate stationary starfield from moving comet and merge cleanly.

[Source](../../../../../backend/engine/advanced.py#L190-L279) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L45)

## `generate_synthetic_comet_sequence`

```python
def generate_synthetic_comet_sequence( n_frames: int = 5, width: int = 280, height: int = 220, seed: int = 88, ) -> tuple[list[tuple[str, np.ndarray]], list[tuple[float, float]], np.ndarray]
```

> Generate N frames with fixed stars + a crisp cyan/green comet moving (+16, -9) px/frame.

[Source](../../../../../backend/engine/advanced.py#L282-L327) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L44)

## `_fit_similarity_pts`

```python
def _fit_similarity_pts(src: np.ndarray, dst: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
s_mean = np.mean(src, axis=0)
d_mean = np.mean(dst, axis=0)
sc = src - s_mean
dc = dst - d_mean
…
~~~

[Source](../../../../../backend/engine/advanced.py#L330-L340)

## `_fit_affine_pts`

```python
def _fit_affine_pts(src: np.ndarray, dst: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
A = np.column_stack([src[:, 0], src[:, 1], np.ones(len(src), dtype=np.float64)])
cx, _, _, _ = np.linalg.lstsq(A, dst[:, 0], rcond=None)
cy, _, _, _ = np.linalg.lstsq(A, dst[:, 1], rcond=None)
return np.vstack([cx, cy]).astype(np.float64)
~~~

[Source](../../../../../backend/engine/advanced.py#L343-L347)

## `dynamic_alignment`

```python
def dynamic_alignment( target: np.ndarray, reference: np.ndarray, src_points: list[tuple[float, float]] | list[list[float]], dst_points: list[tuple[float, float]] | list[list[float]], mode: str = "similarity", ) -> tuple[np.ndarray, dict[str, Any]]
```

> PixInsight DynamicAlignment: interactive control-point image registration.

[Source](../../../../../backend/engine/advanced.py#L350-L421) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L65)

## `detect_linear_defects`

```python
def detect_linear_defects( frames: np.ndarray | list[np.ndarray], sigma_threshold: float = 4.0, orientation: str = "both", ) -> dict[str, Any]
```

> PixInsight LinearDefectDetection: locate hot/dead sensor columns and rows via median profile MAD.

[Source](../../../../../backend/engine/advanced.py#L424-L464) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L78)

## `apply_defect_map`

```python
def apply_defect_map( data: np.ndarray, defect_cols: list[int], defect_rows: list[int], ) -> np.ndarray
```

> Repair detected bad sensor columns and rows via linear neighbor interpolation.

[Source](../../../../../backend/engine/advanced.py#L467-L512) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L80)

## `_deband_1d_horizontal`

```python
def _deband_1d_horizontal( ch: np.ndarray, amount: float, sigma_protect: float, protect_highlights: bool, ) -> tuple[np.ndarray, float, float]
```

Implementation excerpt

~~~python
h, w = ch.shape
g_med = float(np.median(ch))
g_mad = max(1.4826 * float(np.median(np.abs(ch - g_med))), 1e-5)
bg_thresh = g_med + sigma_protect * g_mad
…
~~~

[Source](../../../../../backend/engine/advanced.py#L515-L550)

## `debanding_reduction`

```python
def debanding_reduction( data: np.ndarray, amount: float = 0.8, direction: str = "horizontal", sigma_protect: float = 1.5, protect_highlights: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

> CanonBandingReduction / CMOS DeBanding: remove row/column fixed-pattern sensor banding.

[Source](../../../../../backend/engine/advanced.py#L553-L599) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L72)

## `debanding_reduction._run_2d`

```python
def _run_2d(ch2: np.ndarray) -> tuple[np.ndarray, float, float]
```

Implementation excerpt

~~~python
r_b_all: list[float] = []
r_a_all: list[float] = []
cur = ch2
if dir_norm in ("horizontal", "both"):
…
~~~

[Source](../../../../../backend/engine/advanced.py#L566-L579)
