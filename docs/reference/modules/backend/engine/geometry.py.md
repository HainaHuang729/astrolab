# AstroLab reference for `backend/engine/geometry.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/geometry.py)

## `geometry_transform`

```python
def geometry_transform( data: np.ndarray, crop_x: float = 0.0, crop_y: float = 0.0, crop_w: float = 1.0, crop_h: float = 1.0, rotate_deg: float = 0.0, flip_h: bool = False, flip_v: bool = False, bin_factor: int = 1, *, meta: dict[str, Any] | None = None, ) -> np.ndarray
```

> Apply normalized crop, rotation, horizontal/vertical flip, and integer SNR binning.

[Source](../../../../../backend/engine/geometry.py#L12-L93) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L41)

## `invert_image`

```python
def invert_image(data: np.ndarray) -> np.ndarray
```

> Invert 32-bit float image (1.0 - x), helpful for inspecting faint IFN & dust lanes.

[Source](../../../../../backend/engine/geometry.py#L96-L98) · [Call site in test_v65.py](../../../../../backend/tests/test_v65.py#L73)

## `rescale_image`

```python
def rescale_image( data: np.ndarray, low_pct: float = 0.0, high_pct: float = 100.0, ) -> np.ndarray
```

> Rescale image intensities from [low_pct, high_pct] linearly into [0.0, 1.0].

[Source](../../../../../backend/engine/geometry.py#L101-L113) · [Call site in test_v65.py](../../../../../backend/tests/test_v65.py#L74)

## `convolution_blur`

```python
def convolution_blur( data: np.ndarray, sigma_x: float = 2.0, sigma_y: float = 2.0, angle_deg: float = 0.0, shape: float = 2.0, ) -> np.ndarray
```

> PixInsight Convolution: apply rotated generalized Gaussian kernel (ideal for mask smoothing).

[Source](../../../../../backend/engine/geometry.py#L116-L138) · [Call site in test_v65.py](../../../../../backend/tests/test_v65.py#L76)

## `binarize_image`

```python
def binarize_image(data: np.ndarray, threshold: float = 0.5) -> np.ndarray
```

> PixInsight Binarize: threshold float32 image into strict 0.0 / 1.0 mask.

[Source](../../../../../backend/engine/geometry.py#L141-L144) · [Call site in test_v65.py](../../../../../backend/tests/test_v65.py#L77)

## `auto_crop_valid_rect`

```python
def auto_crop_valid_rect( data: np.ndarray, threshold: float = 1e-4, margin_px: int = 2, ) -> tuple[np.ndarray, dict[str, int | float | list[int]]]
```

> Find largest axis-aligned inscribed rectangle containing only valid non-black pixels (post-stack/mosaic AutoCrop).

[Source](../../../../../backend/engine/geometry.py#L147-L209) · [Call site in test_v85.py](../../../../../backend/tests/test_v85.py#L83)
