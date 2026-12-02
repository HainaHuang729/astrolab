# AstroLab reference for `backend/engine/color.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/color.py)

## `_ensure_rgb`

```python
def _ensure_rgb(data: np.ndarray, op_name: str) -> None
```

Implementation excerpt

~~~python
if data.ndim != 3 or data.shape[2] != 3:
    raise ValueError(f"{op_name} 仅适用于 RGB 彩色图像")
~~~

[Source](../../../../../backend/engine/color.py#L9-L11)

## `background_neutralization`

```python
def background_neutralization( data: np.ndarray, upper_limit: float = 0.25, roi: dict[str, int] | None = None, ) -> np.ndarray
```

> Equalize R/G/B sky background medians without clipping shadows.

[Source](../../../../../backend/engine/color.py#L14-L41) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L95)

## `color_calibration`

```python
def color_calibration( data: np.ndarray, white_percentile: float = 99.2, upper_limit: float = 0.25, bg_roi: dict[str, int] | None = None, ) -> np.ndarray
```

> Neutralize background then balance white-reference highlights/stars across R, G, B.

[Source](../../../../../backend/engine/color.py#L44-L68) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L99)

## `scnr`

```python
def scnr( data: np.ndarray, channel: str = "G", amount: float = 1.0, method: str = "average_neutral", ) -> np.ndarray
```

> Subtractive Chromatic Noise Reduction (primarily removing green cast in astro images).

[Source](../../../../../backend/engine/color.py#L71-L98) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L105)

## `extract_channels`

```python
def extract_channels(data: np.ndarray, mode: str = "RGB") -> dict[str, np.ndarray]
```

> Extract R/G/B, Luminance, CIE L*a*b*, or HSV normalized [0, 1] mono planes.

[Source](../../../../../backend/engine/color.py#L101-L127) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L108) · [Call site in test_v65.py](../../../../../backend/tests/test_v65.py#L64)

## `combine_color_space`

```python
def combine_color_space( c1: np.ndarray, c2: np.ndarray, c3: np.ndarray, space: str = "RGB", ) -> np.ndarray
```

> Recombine 3 mono planes back to float32 RGB from RGB, CIE Lab, or HSV normalized planes.

[Source](../../../../../backend/engine/color.py#L130-L161) · [Call site in test_v65.py](../../../../../backend/tests/test_v65.py#L66)

## `_to_mono`

```python
def _to_mono(img: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
if img.ndim == 2:
    return img.astype(np.float32, copy=False)
return (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)
~~~

[Source](../../../../../backend/engine/color.py#L164-L167)

## `combine_channels`

```python
def combine_channels( r_img: np.ndarray, g_img: np.ndarray, b_img: np.ndarray, l_img: np.ndarray | None = None, l_weight: float = 0.7, ) -> np.ndarray
```

> Combine R/G/B (e.g. SHO, HOO, RGB) and optional Luminance (LRGB) in CIE Lab space.

[Source](../../../../../backend/engine/color.py#L170-L197) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L111)

## `_bv_to_blackbody_rgb`

```python
def _bv_to_blackbody_rgb(bv: float) -> tuple[float, float, float]
```

> Convert Johnson B-V color index to approximate linear CIE/sRGB stellar chromaticity relative to G2V.

[Source](../../../../../backend/engine/color.py#L214-L229) · [Call site in test_v8.py](../../../../../backend/tests/test_v8.py#L47)

## `_bv_to_blackbody_rgb._planck_ratio`

```python
def _planck_ratio(lam_nm: float, temp: float) -> float
```

Implementation excerpt

~~~python
x_star = c2 / (lam_nm * temp)
x_sun = c2 / (lam_nm * 5778.0)
return float((np.expm1(x_sun)) / max(np.expm1(x_star), 1e-9))
~~~

[Source](../../../../../backend/engine/color.py#L221-L224)

## `spcc_calibrate`

```python
def spcc_calibrate( data: np.ndarray, white_ref: str = "G2V", sensor_profile: str = "generic_osc", bg_roi: dict[str, int] | None = None, bg_upper_limit: float = 0.25, header: dict[str, object] | None = None, ) -> tuple[np.ndarray, dict[str, object]]
```

> Spectrophotometric Color Calibration (SPCC) with optional WCS catalog star B-V matching.

[Source](../../../../../backend/engine/color.py#L232-L347) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L107) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L78)

## `narrowband_normalization`

```python
def narrowband_normalization( data: np.ndarray, palette: str = "SHO", oiii_boost: float = 1.4, sii_boost: float = 1.2, ha_boost: float = 1.0, scnr_amount: float = 0.75, highlight_protect: float = 0.6, lightness_mode: str = "off", ) -> np.ndarray
```

> NarrowbandNormalization (NBN) for SHO / HOO / HSO / Foraxx palettes.

[Source](../../../../../backend/engine/color.py#L350-L425) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L114)

## `linear_fit`

```python
def linear_fit( data: np.ndarray, reference: str = "auto_min", reject_low: float = 0.0, reject_high: float = 0.92, ) -> np.ndarray
```

> Match RGB channels linearly (median & MAD scale) to a chosen reference channel.

[Source](../../../../../backend/engine/color.py#L428-L464) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L49)

## `color_saturation`

```python
def color_saturation( data: np.ndarray, amount: float = 0.35, target_hue: str = "all", bg_protect: float = 0.20, ) -> np.ndarray
```

> Selective hue-targeted saturation boost with background noise protection.

[Source](../../../../../backend/engine/color.py#L467-L507) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L53)

## `channel_match`

```python
def channel_match( data: np.ndarray, r_dx: float = 0.0, r_dy: float = 0.0, b_dx: float = 0.0, b_dy: float = 0.0, auto_align: bool = False, ) -> tuple[np.ndarray, dict[str, list[float]]]
```

> Align R and B channels spatially to G (sub-pixel atmospheric dispersion / optic CA fix).

[Source](../../../../../backend/engine/color.py#L510-L574) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L46)

## `channel_match._estimate_channel_shift`

```python
def _estimate_channel_shift(ch_src: np.ndarray, ch_ref: np.ndarray) -> tuple[float, float]
```

Implementation excerpt

~~~python
s_ref = detect_stars(ch_ref, threshold_sigma=5.0, max_stars=60)
s_src = detect_stars(ch_src, threshold_sigma=5.0, max_stars=60)
if len(s_ref) >= 3 and len(s_src) >= 3:
    ref_pts = np.array([[s["x"], s["y"]] for s in s_ref], dtype=np.float64)
…
~~~

[Source](../../../../../backend/engine/color.py#L529-L558)

## `channel_match._estimate_channel_shift._hp`

```python
def _hp(p: np.ndarray) -> np.ndarray
```

> # Fallback to high-pass phase correlation with response guard

[Source](../../../../../backend/engine/color.py#L550-L552)

## `correct_magenta_stars`

```python
def correct_magenta_stars(data: np.ndarray, amount: float = 0.75) -> np.ndarray
```

> Suppress magenta/purple star halos via inverted SCNR green-cast subtraction.

[Source](../../../../../backend/engine/color.py#L577-L582) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L54)

## `dark_structure_enhance`

```python
def dark_structure_enhance( data: np.ndarray, n_layers: int = 6, amount: float = 0.35, ) -> np.ndarray
```

> Enhance dark dust lanes & absorption nebulae via multi-scale bright envelope contrast.

[Source](../../../../../backend/engine/color.py#L585-L614) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L59)

## `selective_color_correction`

```python
def selective_color_correction( data: np.ndarray, target: str = "reds", cyan: float = 0.0, magenta: float = 0.0, yellow: float = 0.0, luminance: float = 0.0, saturation: float = 0.0, contrast: float = 0.0, smoothness: float = 0.35, protect_background: bool = True, ) -> np.ndarray
```

> PixInsight SelectiveColorCorrection: isolate chromatic hues or tonal ranges and adjust CMY/L/S/C smoothly.

[Source](../../../../../backend/engine/color.py#L627-L705) · [Call site in test_v8.py](../../../../../backend/tests/test_v8.py#L60)

## `spfc_calibrate`

```python
def spfc_calibrate( data: np.ndarray, header: dict[str, Any] | None = None, white_ref: str = "G2V", sensor_profile: str = "generic_osc", bg_upper_limit: float = 0.25, target_flux_scale: float = 1.0, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Spectrophotometric Flux Calibration (SPFC): calibrate linear flux scale vs Gaia/catalog magnitudes.

[Source](../../../../../backend/engine/color.py#L708-L897) · [Call site in test_v8.py](../../../../../backend/tests/test_v8.py#L88)

## `spfc_calibrate._fit_channel_flux`

```python
def _fit_channel_flux(cat_f: np.ndarray, meas_f: np.ndarray) -> tuple[float, float, float]
```

Implementation excerpt

~~~python
ratios = meas_f / np.maximum(cat_f, 1e-8)
med_r = float(np.median(ratios))
mad_r = max(1.4826 * float(np.median(np.abs(ratios - med_r))), 1e-6)
keep = np.abs(ratios - med_r) <= 3.0 * mad_r
…
~~~

[Source](../../../../../backend/engine/color.py#L737-L754)

## `continuum_subtract_blend`

```python
def continuum_subtract_blend( rgb_data: np.ndarray, ha_data: np.ndarray, k_scale: float = 0.0, ha_boost: float = 0.85, hb_ratio: float = 0.15, bg_threshold_sigma: float = 1.2, protect_stars: bool = True, ) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]
```

> Continuum Subtraction & NBRGBCombination: extract pure H-alpha nebula emission and inject cleanly into RGB.

[Source](../../../../../backend/engine/color.py#L900-L971) · [Call site in test_v85.py](../../../../../backend/tests/test_v85.py#L66)

## `blend_images`

```python
def blend_images( base: np.ndarray, top: np.ndarray, mode: str = "screen", opacity: float = 0.75, invert_top: bool = False, protect_bg: bool = False, ) -> np.ndarray
```

> Blend two 32-bit float layers with Screen/SoftLight/Overlay/Multiply/Lighten/Darken/Luminance/Color.

[Source](../../../../../backend/engine/color.py#L974-L1036) · [Call site in test_v85.py](../../../../../backend/tests/test_v85.py#L73)
