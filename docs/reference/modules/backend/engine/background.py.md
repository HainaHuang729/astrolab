# AstroLab reference for `backend/engine/background.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/background.py)

## `_poly_design_matrix`

```python
def _poly_design_matrix(x_norm: np.ndarray, y_norm: np.ndarray, degree: int) -> np.ndarray
```

> Build 2D polynomial Vandermonde matrix up to total degree.

[Source](../../../../../backend/engine/background.py#L12-L19)

## `_fit_poly_surface`

```python
def _fit_poly_surface( pts_xy: np.ndarray, values: np.ndarray, width: int, height: int, degree: int, ) -> np.ndarray
```

> Fit a smooth 2D polynomial surface of given degree over normalized coordinates.

[Source](../../../../../backend/engine/background.py#L22-L41)

## `_sample_box_values`

```python
def _sample_box_values(data: np.ndarray, samples: list[dict[str, Any]], default_radius: int) -> tuple[np.ndarray, np.ndarray]
```

> Compute robust background medians (rejecting top-20% bright star pixels) at sample boxes.

[Source](../../../../../backend/engine/background.py#L44-L78)

## `auto_background_samples`

```python
def auto_background_samples( data: np.ndarray, grid_x: int = 8, grid_y: int = 6, box_radius: int = 12, tolerance: float = 1.5, ) -> list[dict[str, Any]]
```

> Place a grid of samples and discard boxes sitting on bright nebula/stars.

[Source](../../../../../backend/engine/background.py#L81-L118) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L88)

## `_apply_bg_correction`

```python
def _apply_bg_correction(data: np.ndarray, model: np.ndarray, correction: str) -> np.ndarray
```

Implementation excerpt

~~~python
if correction == "divide":
    out = np.empty_like(data, dtype=np.float32)
    if data.ndim == 2:
        med = float(np.median(model))
…
~~~

[Source](../../../../../backend/engine/background.py#L121-L142)

## `abe`

```python
def abe( data: np.ndarray, degree: int = 2, box_radius: int = 12, tolerance: float = 1.5, correction: str = "subtract", ) -> tuple[np.ndarray, np.ndarray]
```

> Automatic Background Extraction via auto-sampling and 2D polynomial fit.

[Source](../../../../../backend/engine/background.py#L145-L164) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L85)

## `dbe`

```python
def dbe( data: np.ndarray, samples: list[dict[str, Any]], sample_radius: int = 12, smoothing: float = 0.5, method: str = "tps", poly_degree: int = 2, correction: str = "subtract", ) -> tuple[np.ndarray, np.ndarray]
```

> Dynamic Background Extraction using user/auto samples and Thin Plate Spline or polynomial fit.

[Source](../../../../../backend/engine/background.py#L167-L210) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L89)

## `dbe.build_channel_surface`

```python
def build_channel_surface(col: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
if method == "poly" or len(pts) < 4:
    return _fit_poly_surface(pts, col, w, h, max(1, min(4, int(poly_degree))))
# Normalize coordinates to [0, 1] for numerically well-conditioned TPS RBF
pts_norm = np.column_stack([pts[:, 0] / max(w - 1, 1), pts[:, 1] / max(h - 1, 1)])
…
~~~

[Source](../../../../../backend/engine/background.py#L182-L201)

## `gradient_correction`

```python
def gradient_correction( data: np.ndarray, scale: float = 4.0, smoothness: float = 0.6, structure_protection: float = 0.8, correction: str = "subtract", ) -> tuple[np.ndarray, np.ndarray]
```

> Modern structure-aware automatic GradientCorrection (PixInsight 1.8.9-2+/1.9.x style).

[Source](../../../../../backend/engine/background.py#L213-L275) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L102)
