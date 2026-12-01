# AstroLab reference for `backend/engine/dehaze.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/dehaze.py)

## `_fast_guided_filter`

```python
def _fast_guided_filter( guide: np.ndarray, src: np.ndarray, radius: int = 48, eps: float = 4e-4, max_work_dim: int = 1200, ) -> np.ndarray
```

> He & Sun (2015) Fast Guided Filter for edge-accurate, halo-free transmission refinement.

[Source](../../../../../backend/engine/dehaze.py#L11-L53)

## `linear_to_srgb_float`

```python
def linear_to_srgb_float(img: np.ndarray) -> np.ndarray
```

> Apply exact IEC 61966-2-1 linear-to-sRGB OETF.

[Source](../../../../../backend/engine/dehaze.py#L56-L59)

## `srgb_to_linear_float`

```python
def srgb_to_linear_float(img: np.ndarray) -> np.ndarray
```

> Invert IEC 61966-2-1 sRGB OETF back to linear light space.

[Source](../../../../../backend/engine/dehaze.py#L62-L65)

## `linear_to_srgb_u16`

```python
def linear_to_srgb_u16(img: np.ndarray) -> np.ndarray
```

> Convert linear float32 [0,1] image to 16-bit sRGB uint16.

[Source](../../../../../backend/engine/dehaze.py#L68-L70)

## `linear_to_srgb_u8`

```python
def linear_to_srgb_u8(img: np.ndarray) -> np.ndarray
```

> Convert linear float32 [0,1] image to 8-bit sRGB uint8.

[Source](../../../../../backend/engine/dehaze.py#L73-L75)

## `linear_physical_dehaze`

```python
def linear_physical_dehaze( data: np.ndarray, strength: float = 0.82, min_transmission: float = 0.15, auto_exposure: bool = True, exposure_ev: float = 0.0, vignette_strength: float = 0.35, shadow_lift: float = 0.28, detail_boost: float = 0.30, halo_suppress: float = 0.80, preserve_sky_tone: bool = True, auto_wb: bool = False, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Physical Mie-scattering inversion & detail recovery in linear float32 space.
>
>     Performs optional WB & exposure normalization, radial vignette compensation,
>     halo-suppressed Dark Channel Prior + Fast Guided Filter scattering inversion
>     I(x) = J(x)*t(x) + A*(1 - t(x)), linear arcsinh shadow lift, and luminance-only
>     micro-contrast enhancement.

[Source](../../../../../backend/engine/dehaze.py#L78-L287) · [Call site in test_dehaze.py](../../../../../backend/tests/test_dehaze.py#L40) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L264)
