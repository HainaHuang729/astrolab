# AstroLab reference for `backend/engine/denoise_sharpen.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/denoise_sharpen.py)

## `_dilated_b3_kernel`

```python
def _dilated_b3_kernel(scale_idx: int) -> np.ndarray
```

> Build 1D B3-spline kernel with 2^scale_idx - 1 zeros inserted between taps.

[Source](../../../../../backend/engine/denoise_sharpen.py#L14-L21)

## `atrous_b3_decompose`

```python
def atrous_b3_decompose(img_2d: np.ndarray, n_layers: int = 4) -> tuple[list[np.ndarray], np.ndarray]
```

> Decompose a 2D float32 image into n_layers detail planes plus residual plane.

[Source](../../../../../backend/engine/denoise_sharpen.py#L24-L38)

## `_denoise_plane`

```python
def _denoise_plane(plane: np.ndarray, layers_config: list[dict[str, Any]]) -> np.ndarray
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L41-L63)

## `mlt_denoise`

```python
def mlt_denoise( data: np.ndarray, layers_config: list[dict[str, Any]] | None = None, ) -> np.ndarray
```

> Multiscale Linear Transform (wavelet soft-thresholding denoise + detail bias).

[Source](../../../../../backend/engine/denoise_sharpen.py#L66-L83) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L166)

## `_gaussian_psf`

```python
def _gaussian_psf(sigma: float) -> np.ndarray
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L86-L92)

## `_rl_plane`

```python
def _rl_plane( plane: np.ndarray, psf: np.ndarray, iterations: int, deringing: float, ) -> np.ndarray
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L95-L116)

## `rl_deconvolution`

```python
def rl_deconvolution( data: np.ndarray, psf_sigma: float = 1.4, iterations: int = 10, deringing: float = 0.01, luminance_only: bool = True, ) -> np.ndarray
```

> Richardson-Lucy deconvolution for stellar/nebular detail sharpening.

[Source](../../../../../backend/engine/denoise_sharpen.py#L119-L143) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L169)

## `star_reduction`

```python
def star_reduction( data: np.ndarray, strength: float = 0.45, radius: int = 2, threshold_sigma: float = 4.0, ) -> np.ndarray
```

> Morphological star size reduction guided by a feathered wavelet star mask.

[Source](../../../../../backend/engine/denoise_sharpen.py#L146-L168) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L172)

## `compute_edge_weight`

```python
def compute_edge_weight( height: int, width: int, inner_radius: float = 0.52, power: float = 1.35, ) -> np.ndarray
```

> Compute normalized box-elliptical edge/corner weight covering outer borders and corners.

[Source](../../../../../backend/engine/denoise_sharpen.py#L171-L185)

## `separate_stars`

```python
def separate_stars( data: np.ndarray, sensitivity: float = 3.5, halo_radius: int = 3, edge_halo_radius: int = 0, ) -> tuple[np.ndarray, np.ndarray]
```

> Separate image into Starless (nebula/background) and Stars layers in 32-bit float.
>
>     Uses multiscale normalized Gaussian hole-filling so 32-bit dynamic range is preserved
>     without 8-bit quantization, and computes the exact Screen complement for stars:
>         1 - (1 - starless) * (1 - stars) == data
>     Optionally blends a wider outer-edge/corner separation when edge_halo_radius > halo_radius.

[Source](../../../../../backend/engine/denoise_sharpen.py#L188-L244) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L131) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L122)

## `separate_stars._separate_core`

```python
def _separate_core(sens: float, h_rad: int) -> tuple[np.ndarray, np.ndarray]
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L203-L235)

## `separate_stars._separate_core._inpaint_plane`

```python
def _inpaint_plane(plane: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L214-L222)

## `recombine_stars`

```python
def recombine_stars( starless: np.ndarray, stars: np.ndarray, star_strength: float = 1.0, ) -> np.ndarray
```

> Recombine Starless and Stars layers via Screen blend.

[Source](../../../../../backend/engine/denoise_sharpen.py#L247-L257) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L125)

## `round_edge_stars`

```python
def round_edge_stars( data: np.ndarray, strength: float = 0.85, inner_radius: float = 0.52, core_sigma: float = 1.2, peak_threshold: float = 0.04, chromatic_clamp: float = 0.85, corner_attenuate: float = 0.15, ) -> np.ndarray
```

> Replace outer-edge/corner optical coma streaks with symmetric peak-centered circular PSFs.

[Source](../../../../../backend/engine/denoise_sharpen.py#L260-L324) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L118)

## `thin_faint_stars`

```python
def thin_faint_stars( data: np.ndarray, amount: float = 0.65, magnitude_pivot: float = 0.18, star_sensitivity: float = 2.8, halo_radius: int = 3, ) -> np.ndarray
```

> Attenuate faint background carpet stars while keeping brighter constellation stars intact.

[Source](../../../../../backend/engine/denoise_sharpen.py#L327-L362) · [Call site in test_nightscape_pack.py](../../../../../backend/tests/test_nightscape_pack.py#L148)

## `mmt_denoise`

```python
def mmt_denoise( data: np.ndarray, n_layers: int = 4, sigma_scale: float = 2.5, amount: float = 0.65, ) -> np.ndarray
```

> Multiscale Median Transform (MMT) denoising — ringing-free around bright stars.

[Source](../../../../../backend/engine/denoise_sharpen.py#L365-L402) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L63)

## `mmt_denoise._mmt_plane`

```python
def _mmt_plane(plane: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L378-L395)

## `tgv_denoise`

```python
def tgv_denoise( data: np.ndarray, strength: float = 0.035, chrominance_boost: float = 1.6, max_iter: int = 40, ) -> np.ndarray
```

> Edge-preserving Total Variation / TGV-style denoising in luminance & chrominance.

[Source](../../../../../backend/engine/denoise_sharpen.py#L405-L434) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L65)

## `tgv_denoise._tv_plane`

```python
def _tv_plane(pl: np.ndarray, wt: float) -> np.ndarray
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L419-L423)

## `unsharp_mask`

```python
def unsharp_mask( data: np.ndarray, sigma: float = 2.0, amount: float = 0.5, threshold: float = 0.015, luminance_only: bool = True, ) -> np.ndarray
```

> Gaussian UnsharpMask with background-noise threshold protection.

[Source](../../../../../backend/engine/denoise_sharpen.py#L437-L468) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L67)

## `unsharp_mask._usm_plane`

```python
def _usm_plane(p: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L449-L453)

## `measure_psf`

```python
def measure_psf(data: np.ndarray, max_stars: int = 60) -> dict[str, Any]
```

> Measure empirical stellar PSF (FWHM, sigma, eccentricity) across the field (DynamicPSF).

[Source](../../../../../backend/engine/denoise_sharpen.py#L471-L491)

## `dynamic_psf_deconvolution`

```python
def dynamic_psf_deconvolution( data: np.ndarray, iterations: int = 10, deringing: float = 0.015, sigma_scale: float = 1.0, luminance_only: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Auto-fit PSF from field stars (DynamicPSF) and execute Richardson-Lucy Deconvolution.

[Source](../../../../../backend/engine/denoise_sharpen.py#L494-L512) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L69)

## `fit_moffat_2d`

```python
def fit_moffat_2d(cutout: np.ndarray) -> dict[str, float] | None
```

> Fit 2D elliptical Moffat(ax, ay, beta, theta) profile to a single star cutout.

[Source](../../../../../backend/engine/denoise_sharpen.py#L515-L568) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L117)

## `fit_moffat_2d._res`

```python
def _res(p: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L530-L539)

## `measure_psf_moffat`

```python
def measure_psf_moffat(data: np.ndarray, max_stars: int = 20) -> dict[str, Any]
```

> Measure field-wide 2D elliptical Moffat PSF (FWHM, beta, tilt between center and corners).

[Source](../../../../../backend/engine/denoise_sharpen.py#L571-L629) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L121)

## `spatially_variant_deconvolution`

```python
def spatially_variant_deconvolution( data: np.ndarray, grid_n: int = 3, iterations: int = 8, deringing: float = 0.015, sigma_scale: float = 1.0, luminance_only: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Deconvolve over a grid_n x grid_n overlapping grid with per-tile Moffat PSF and cosine blending.

[Source](../../../../../backend/engine/denoise_sharpen.py#L632-L693) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L123)

## `morphological_transform`

```python
def morphological_transform( data: np.ndarray, operator: str = "erosion", radius: int = 2, amount: float = 0.5, iterations: int = 1, ) -> np.ndarray
```

> Morphological star/structure operator (erosion, dilation, opening, closing, median).

[Source](../../../../../backend/engine/denoise_sharpen.py#L696-L732) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L64)

## `morphological_transform._apply_plane`

```python
def _apply_plane(p: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L712-L725)

## `acdnr_denoise`

```python
def acdnr_denoise( data: np.ndarray, lum_sigma: float = 1.5, lum_amount: float = 0.5, chrom_sigma: float = 2.5, chrom_amount: float = 0.7, lightness_mask: bool = True, ) -> np.ndarray
```

> Adaptive Contrast-Driven Noise Reduction (ACDNR) in luminance/chrominance space.

[Source](../../../../../backend/engine/denoise_sharpen.py#L735-L771) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L71)

## `noise_evaluation`

```python
def noise_evaluation(data: np.ndarray) -> dict[str, Any]
```

> High-pass MAD noise estimator (NoiseEvaluation) reporting per-channel sigma and SNR (dB).

[Source](../../../../../backend/engine/denoise_sharpen.py#L774-L804) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L70)

## `noise_evaluation._plane_sigma`

```python
def _plane_sigma(plane: np.ndarray) -> float
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L780-L785)

## `multiscale_tgv_denoise`

```python
def multiscale_tgv_denoise( data: np.ndarray, n_scales: int = 4, strength: float = 0.045, scale_decay: float = 0.65, edge_protection: float = 0.70, chrominance_boost: float = 1.8, max_iter: int = 30, ) -> np.ndarray
```

> PixInsight 1.9.6 MultiscaleTGVDenoise: Chambolle TV regularization across a trous wavelet scales with gradient edge protection.

[Source](../../../../../backend/engine/denoise_sharpen.py#L807-L869) · [Call site in test_v8.py](../../../../../backend/tests/test_v8.py#L76)

## `multiscale_tgv_denoise._tv_plane`

```python
def _tv_plane(pl: np.ndarray, wt: float) -> np.ndarray
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L828-L832)

## `multiscale_tgv_denoise._mstgv_plane`

```python
def _mstgv_plane(plane: np.ndarray, base_wt: float) -> np.ndarray
```

[Source](../../../../../backend/engine/denoise_sharpen.py#L834-L858)
