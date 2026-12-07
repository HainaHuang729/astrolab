# AstroLab reference for `backend/engine/mask.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/mask.py)

## `create_luminance_mask`

```python
def create_luminance_mask(data: np.ndarray) -> np.ndarray
```

> Extract normalized Rec.709 luminance mask (H, W) in [0, 1].

[Source](../../../../../backend/engine/mask.py#L13-L18) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L157)

## `create_star_mask`

```python
def create_star_mask( data: np.ndarray, threshold_sigma: float = 4.0, layers: int = 4, dilate_radius: int = 2, blur_sigma: float = 2.0, ) -> np.ndarray
```

> Build a feathered star mask via multiscale a trous wavelets.

[Source](../../../../../backend/engine/mask.py#L21-L53) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L158)

## `create_range_mask`

```python
def create_range_mask( data: np.ndarray, low: float = 0.2, high: float = 1.0, fuzziness: float = 0.1, smoothness: float = 2.0, invert: bool = False, ) -> np.ndarray
```

> Create a smooth tonal range selection mask on luminance.

[Source](../../../../../backend/engine/mask.py#L56-L81) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L159)

## `create_ha_emission_mask`

```python
def create_ha_emission_mask( data: np.ndarray, dust_reject: float = 0.90, threshold: float = 0.015, pre_sigma: float = 4.0, diffuse_sigma: float = 10.0, lum_floor: float = 0.10, ) -> np.ndarray
```

> Create a diffuse H-alpha emission mask that rejects warm golden Milky Way dust.

[Source](../../../../../backend/engine/mask.py#L84-L111) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L54)

## `create_color_mask`

```python
def create_color_mask( data: np.ndarray, hue_preset: str = "red_ha", hue_center: float = 0.0, hue_width: float = 35.0, min_sat: float = 0.12, blur_sigma: float = 2.0, ) -> np.ndarray
```

> Create a selective ColorMask by hue band & saturation threshold.

[Source](../../../../../backend/engine/mask.py#L114-L163) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L60) · [Call site in test_v4.py](../../../../../backend/tests/test_v4.py#L69)

## `create_game_mask`

```python
def create_game_mask( shape: tuple[int, int], ellipses: list[dict[str, float]], mode: str = "gradient", invert: bool = False, data: np.ndarray | None = None, ) -> np.ndarray
```

> GAME-style multi-ellipse geometric gradient/binary/brightness mask generator.

[Source](../../../../../backend/engine/mask.py#L166-L217) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L90)

## `create_linear_gradient_mask`

```python
def create_linear_gradient_mask( shape: tuple[int, int], x1: float = 0.5, y1: float = 0.15, x2: float = 0.5, y2: float = 0.65, feather: float = 1.0, invert: bool = False, ) -> np.ndarray
```

> Create a parametric 2D linear gradient local mask with exact 1.0 / 0.0 clamped zones.
>
>     Pixels before the transition start have exact value 1.0, pixels past the transition end
>     have exact value 0.0 (guaranteeing strictly zero pixel delta outside the active mask),
>     and C1 smoothstep interpolation in between.

[Source](../../../../../backend/engine/mask.py#L220-L264)

## `create_radial_mask`

```python
def create_radial_mask( shape: tuple[int, int], cx: float = 0.5, cy: float = 0.5, rx: float = 0.30, ry: float = 0.25, angle_deg: float = 0.0, feather: float = 0.35, invert: bool = False, ) -> np.ndarray
```

> Create a parametric elliptical/radial local mask with exact 0.0 outside the outer feather ring.

[Source](../../../../../backend/engine/mask.py#L267-L303)

## `_linear_to_srgb`

```python
def _linear_to_srgb(arr: np.ndarray) -> np.ndarray
```

> Convert normalized linear data in [0, 1] to perceptual sRGB luminance.

[Source](../../../../../backend/engine/mask.py#L306-L313)

## `_estimate_coarse_horizon`

```python
def _estimate_coarse_horizon(data: np.ndarray, horizon_bias: float = 0.0) -> np.ndarray
```

> Estimate a smooth 1D horizon curve y_h(x) (W,) across columns.

[Source](../../../../../backend/engine/mask.py#L316-L380)

## `create_treeline_alpha_mask`

```python
def create_treeline_alpha_mask( data: np.ndarray, ridge_y: np.ndarray | None = None, horizon_bias: float = 0.0, low_frac: float = 0.025, high_frac: float = 0.50, feather_sigma: float = 0.8, assume_linear: bool | None = None, ) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]
```

> Perceptual sRGB treeline alpha matting for serrated silhouettes and backlit canopy gaps.
>
>     Computes local per-column sky/tree references in perceptual sRGB luminance so linear
>     backlit canopy bleed cannot leak into the foreground mask as opaque grey.

[Source](../../../../../backend/engine/mask.py#L383-L481) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L226)

## `create_sky_ground_mask`

```python
def create_sky_ground_mask( data: np.ndarray, target: str = "sky", feather_px: float = 14.0, horizon_bias: float = 0.0, invert: bool = False, refine_treeline: bool = False, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Semantic Sky-Ground segmentation via multi-cue horizon profile detection & feathered signed distance.
>
>     Combines vertical luminance jump, local high-frequency ground/star-suppressed texture gradient,
>     and upper-sky reference similarity on a downsampled working grid, fits a smooth continuous
>     horizon curve y_h(x), and generates an exact-clamped feathered mask where pixels beyond
>     +/- feather_px are strictly 1.0 or 0.0.

[Source](../../../../../backend/engine/mask.py#L484-L537) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L233)

## `rasterize_mask_spec`

```python
def rasterize_mask_spec( spec: dict[str, Any], shape: tuple[int, int], data: np.ndarray | None = None, ) -> np.ndarray
```

> Deterministically rasterize a lightweight parametric/semantic mask descriptor to (H, W) float32.

[Source](../../../../../backend/engine/mask.py#L540-L594)
