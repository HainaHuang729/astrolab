# AstroLab reference for `backend/engine/starscape_stack.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/starscape_stack.py)

## `_to_lum`

```python
def _to_lum(img: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/starscape_stack.py#L33-L36)

## `detect_horizon_mask`

```python
def detect_horizon_mask( ref_frame: np.ndarray, feather_px: float = 12.0, horizon_bias: float = 0.0, ) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]
```

> Estimate smooth 1D horizon row curve `horizon_y[x]` and feathered `sky_mask` in `[0, 1]`.

[Source](../../../../../backend/engine/starscape_stack.py#L39-L94)

## `detect_sky_stars`

```python
def detect_sky_stars(lum: np.ndarray, sky_mask: np.ndarray, max_stars: int = 80) -> np.ndarray
```

> Detect genuine subpixel star centroids `(N, 2)` `[x, y]` inside `sky_mask > 0.88`.

[Source](../../../../../backend/engine/starscape_stack.py#L97-L145)

## `_build_triangles`

```python
def _build_triangles(pts: np.ndarray, max_pts: int = 24) -> tuple[np.ndarray, np.ndarray]
```

[Source](../../../../../backend/engine/starscape_stack.py#L148-L171)

## `_fit_rigid_2d`

```python
def _fit_rigid_2d(src: np.ndarray, dst: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/starscape_stack.py#L174-L189)

## `estimate_sky_rigid_transform`

```python
def estimate_sky_rigid_transform( ref_stars: np.ndarray, mov_stars: np.ndarray, ) -> tuple[np.ndarray, float, int]
```

[Source](../../../../../backend/engine/starscape_stack.py#L192-L285)

## `_inpaint_ground_with_sky_bg`

```python
def _inpaint_ground_with_sky_bg(frame: np.ndarray, sky_mask: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/starscape_stack.py#L288-L301)

## `_winsorized_sigma_stack`

```python
def _winsorized_sigma_stack(stack: np.ndarray, sigma: float = 2.6) -> np.ndarray
```

[Source](../../../../../backend/engine/starscape_stack.py#L304-L312)

## `measure_star_eccentricity`

```python
def measure_star_eccentricity(img: np.ndarray, sky_mask: np.ndarray | None = None) -> float
```

[Source](../../../../../backend/engine/starscape_stack.py#L315-L352)

## `run_sky_ground_dual_stack`

```python
def run_sky_ground_dual_stack( frames: Sequence[np.ndarray], sky_mask: np.ndarray | None = None, feather_px: float = 12.0, horizon_bias: float = 0.0, sigma_clip: float = 2.6, ref_index: int | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Fuse a multi-frame tripod starscape sequence via separate Sky tracking + Stationary Ground stacking.

[Source](../../../../../backend/engine/starscape_stack.py#L355-L448)

## `_parabolic_peak_offset`

```python
def _parabolic_peak_offset(v_minus: float, v_zero: float, v_plus: float) -> float
```

> Subpixel 1D peak offset around a discrete local maximum.

[Source](../../../../../backend/engine/starscape_stack.py#L451-L456)

## `align_ground_frame`

```python
def align_ground_frame( ref_fg: np.ndarray, mov_fg: np.ndarray, band_y_start: float = 0.72, band_y_end: float = 0.92, max_shift_px: float = 40.0, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Ground-locked subpixel translation alignment using only the stationary lower ground band.
>
>     Ignores upper-canopy wind sway by restricting FFT phase correlation to [band_y_start..band_y_end].
>     Skips interpolation entirely when the estimated shift is below 0.35 px.

[Source](../../../../../backend/engine/starscape_stack.py#L459-L540) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L253)

## `_match_channels`

```python
def _match_channels(mask_2d: np.ndarray, ref_arr: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/starscape_stack.py#L543-L544)

## `clean_shadowed_forest_and_canopy`

```python
def clean_shadowed_forest_and_canopy( fg: np.ndarray, sky_mask: np.ndarray, ridge_y: np.ndarray, forest_denoise: float = 0.65, canopy_clamp: float = 0.85, canopy_headroom: float = 0.12, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Clean shadowed forest noise and monotonically clamp backlit canopy sky-bleed.
>
>     Uses smooth per-column canopy dark references and downward `np.minimum` clamping instead
>     of unstable division deconvolutions so semi-transparent pine needles stay clean with zero rings.

[Source](../../../../../backend/engine/starscape_stack.py#L547-L646)

## `blend_subject_frame`

```python
def blend_subject_frame( base_fg: np.ndarray, subject_fg: np.ndarray, ridge_y: np.ndarray, align_ground: bool = True, chroma_denoise: float = 0.60, sharpen_amount: float = 0.25, subject_ellipse: dict[str, float] | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Fuse a separately lit subject/lantern frame onto the cleaned foreground layer.
>
>     Applies chroma-only denoise (`lum_amount=0.0`) to keep subject detail crisp, combines
>     below-treeline Lighten for warm lantern spill, and optionally composites an opaque
>     Normal-mode elliptical subject mask so dark clothing silhouettes remain solid.

[Source](../../../../../backend/engine/starscape_stack.py#L649-L716)

## `apply_continuous_horizon_veil`

```python
def apply_continuous_horizon_veil( sky_canvas: np.ndarray, ridge_canvas_y: np.ndarray, strength: float = 0.12, decay_frac: float = 0.10, ) -> np.ndarray
```

> Apply a C0-continuous exponential atmospheric horizon veil anchored at ridge_canvas_y.

[Source](../../../../../backend/engine/starscape_stack.py#L719-L751)

## `_promote_rgb`

```python
def _promote_rgb(arr: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/starscape_stack.py#L754-L757)

## `composite_nightscape`

```python
def composite_nightscape( sky_frame: np.ndarray, ground_frame: np.ndarray, subject_frame: np.ndarray | None = None, *, pitch_offset: int = 0, horizon_bias: float = 0.0, low_frac: float = 0.025, high_frac: float = 0.50, feather_sigma: float = 0.8, forest_denoise: float = 0.65, canopy_clamp: float = 0.85, horizon_veil: float = 0.12, subject_align: bool = True, subject_chroma_denoise: float = 0.60, subject_sharpen: float = 0.25, subject_ellipse: dict[str, float] | None = None, assume_linear: bool | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Composite a tracked/clean sky frame with a foreground frame and optional subject/lantern frame.

[Source](../../../../../backend/engine/starscape_stack.py#L760-L872) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L289)
