# AstroLab reference for `backend/engine/starscape_stack.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/starscape_stack.py)

## `_to_lum`

```python
def _to_lum(img: np.ndarray) -> np.ndarray
```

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

[Source](../../../../../backend/engine/starscape_stack.py#L142-L165)

## `_fit_rigid_2d`

```python
def _fit_rigid_2d(src: np.ndarray, dst: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/starscape_stack.py#L168-L183)

## `estimate_sky_rigid_transform`

```python
def estimate_sky_rigid_transform( ref_stars: np.ndarray, mov_stars: np.ndarray, ) -> tuple[np.ndarray, float, int]
```

[Source](../../../../../backend/engine/starscape_stack.py#L186-L279)

## `_inpaint_ground_with_sky_bg`

```python
def _inpaint_ground_with_sky_bg(frame: np.ndarray, sky_mask: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/starscape_stack.py#L282-L295)

## `_winsorized_sigma_stack`

```python
def _winsorized_sigma_stack(stack: np.ndarray, sigma: float = 2.6) -> np.ndarray
```

[Source](../../../../../backend/engine/starscape_stack.py#L298-L306)

## `measure_star_eccentricity`

```python
def measure_star_eccentricity(img: np.ndarray, sky_mask: np.ndarray | None = None) -> float
```

[Source](../../../../../backend/engine/starscape_stack.py#L309-L346)

## `run_sky_ground_dual_stack`

```python
def run_sky_ground_dual_stack( frames: Sequence[np.ndarray], sky_mask: np.ndarray | None = None, feather_px: float = 12.0, horizon_bias: float = 0.0, sigma_clip: float = 2.6, ref_index: int | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Fuse a multi-frame tripod starscape sequence via separate Sky tracking + Stationary Ground stacking.

[Source](../../../../../backend/engine/starscape_stack.py#L349-L442)
