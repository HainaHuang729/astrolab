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

## `_resolve_sky_mask`

```python
def _resolve_sky_mask( data: np.ndarray, sky_mask: np.ndarray | None, protect_ground: bool, ) -> np.ndarray | None
```

[Source](../../../../../backend/engine/background.py#L81-L93)

## `auto_background_samples`

```python
def auto_background_samples( data: np.ndarray, grid_x: int = 8, grid_y: int = 6, box_radius: int = 12, tolerance: float = 1.5, *, sky_mask: np.ndarray | None = None, protect_ground: bool = False, ) -> list[dict[str, Any]]
```

> Place a grid of samples and discard boxes sitting on bright nebula/stars or foreground ground.

[Source](../../../../../backend/engine/background.py#L96-L148) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L88) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L404)

## `_apply_bg_correction`

```python
def _apply_bg_correction( data: np.ndarray, model: np.ndarray, correction: str, valid_mask: np.ndarray | None = None, ) -> np.ndarray
```

[Source](../../../../../backend/engine/background.py#L151-L178)

## `abe`

```python
def abe( data: np.ndarray, degree: int = 2, box_radius: int = 12, tolerance: float = 1.5, correction: str = "subtract", *, sky_mask: np.ndarray | None = None, protect_ground: bool = False, ) -> tuple[np.ndarray, np.ndarray]
```

> Automatic Background Extraction via auto-sampling and 2D polynomial fit.

[Source](../../../../../backend/engine/background.py#L181-L211) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L85) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L411)

## `dbe`

```python
def dbe( data: np.ndarray, samples: list[dict[str, Any]], sample_radius: int = 12, smoothing: float = 0.5, method: str = "tps", poly_degree: int = 2, correction: str = "subtract", *, valid_mask: np.ndarray | None = None, ) -> tuple[np.ndarray, np.ndarray]
```

> Dynamic Background Extraction using user/auto samples and Thin Plate Spline or polynomial fit.

[Source](../../../../../backend/engine/background.py#L214-L259) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L89)

## `dbe.build_channel_surface`

```python
def build_channel_surface(col: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/background.py#L231-L250)

## `gradient_correction`

```python
def gradient_correction( data: np.ndarray, scale: float = 4.0, smoothness: float = 0.6, structure_protection: float = 0.8, correction: str = "subtract", *, sky_mask: np.ndarray | None = None, protect_ground: bool = False, ) -> tuple[np.ndarray, np.ndarray]
```

> Modern structure-aware automatic GradientCorrection (PixInsight 1.8.9-2+/1.9.x style).

[Source](../../../../../backend/engine/background.py#L262-L345) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L410) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L102)
