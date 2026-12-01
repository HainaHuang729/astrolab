# AstroLab reference for `backend/engine/starscape_stack.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/starscape_stack.py)

## `_to_lum`

```python
def _to_lum(img: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
if img.ndim == 2:
    return img.astype(np.float32, copy=False)
return (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)
~~~

[Source](../../../../../backend/engine/starscape_stack.py#L27-L30)

## `detect_horizon_mask`

```python
def detect_horizon_mask( ref_frame: np.ndarray, feather_px: float = 12.0, horizon_bias: float = 0.0, ) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]
```

> Estimate smooth 1D horizon row curve `horizon_y[x]` and feathered `sky_mask` in `[0, 1]`.

[Source](../../../../../backend/engine/starscape_stack.py#L33-L88)

## `detect_sky_stars`

```python
def detect_sky_stars(lum: np.ndarray, sky_mask: np.ndarray, max_stars: int = 80) -> np.ndarray
```

> Detect genuine subpixel star centroids `(N, 2)` `[x, y]` inside `sky_mask > 0.88`.

[Source](../../../../../backend/engine/starscape_stack.py#L91-L139)

## `_build_triangles`

```python
def _build_triangles(pts: np.ndarray, max_pts: int = 24) -> tuple[np.ndarray, np.ndarray]
```

Implementation excerpt

~~~python
use = pts[: min(len(pts), max_pts)]
n = len(use)
descs: list[tuple[float, float, float]] = []
tri_idx: list[tuple[int, int, int]] = []
…
~~~

[Source](../../../../../backend/engine/starscape_stack.py#L142-L165)

## `_fit_rigid_2d`

```python
def _fit_rigid_2d(src: np.ndarray, dst: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
mu_s = np.mean(src, axis=0)
mu_d = np.mean(dst, axis=0)
xs = src - mu_s
xd = dst - mu_d
…
~~~

[Source](../../../../../backend/engine/starscape_stack.py#L168-L183)

## `estimate_sky_rigid_transform`

```python
def estimate_sky_rigid_transform( ref_stars: np.ndarray, mov_stars: np.ndarray, ) -> tuple[np.ndarray, float, int]
```

Implementation excerpt

~~~python
if len(ref_stars) < 4 or len(mov_stars) < 4:
    return np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32), 99.0, 0

pair_votes: dict[tuple[int, int], int] = {}
…
~~~

[Source](../../../../../backend/engine/starscape_stack.py#L186-L279)

## `_inpaint_ground_with_sky_bg`

```python
def _inpaint_ground_with_sky_bg(frame: np.ndarray, sky_mask: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
h, _ = frame.shape[:2]
work = frame.astype(np.float32, copy=True)
smooth_bg = cv2.medianBlur(work, 5)
yy = np.arange(h, dtype=np.float32)[:, None]
…
~~~

[Source](../../../../../backend/engine/starscape_stack.py#L282-L295)

## `_winsorized_sigma_stack`

```python
def _winsorized_sigma_stack(stack: np.ndarray, sigma: float = 2.6) -> np.ndarray
```

Implementation excerpt

~~~python
if stack.shape[0] == 1:
    return stack[0].astype(np.float32)
med = np.median(stack, axis=0)
mad = np.maximum(np.median(np.abs(stack - med[None, ...]), axis=0) * 1.4826, 1e-5)
…
~~~

[Source](../../../../../backend/engine/starscape_stack.py#L298-L306)

## `measure_star_eccentricity`

```python
def measure_star_eccentricity(img: np.ndarray, sky_mask: np.ndarray | None = None) -> float
```

Implementation excerpt

~~~python
lum = _to_lum(img)
eff_mask = np.ones_like(lum, dtype=np.float32) if sky_mask is None else sky_mask
stars = detect_sky_stars(lum, eff_mask, max_stars=40)
if len(stars) == 0:
…
~~~

[Source](../../../../../backend/engine/starscape_stack.py#L309-L346)

## `run_sky_ground_dual_stack`

```python
def run_sky_ground_dual_stack( frames: Sequence[np.ndarray], sky_mask: np.ndarray | None = None, feather_px: float = 12.0, horizon_bias: float = 0.0, sigma_clip: float = 2.6, ref_index: int | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Fuse a multi-frame tripod starscape sequence via separate Sky tracking + Stationary Ground stacking.

[Source](../../../../../backend/engine/starscape_stack.py#L349-L442)
