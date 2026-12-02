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

Implementation excerpt

~~~python
n_layers = len(layers_config)
if n_layers == 0:
    return plane
details, residual = atrous_b3_decompose(plane, n_layers=n_layers)
…
~~~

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

Implementation excerpt

~~~python
radius = max(2, int(np.ceil(3.0 * sigma)))
ax = np.arange(-radius, radius + 1, dtype=np.float32)
xx, yy = np.meshgrid(ax, ax)
psf = np.exp(-(xx * xx + yy * yy) / (2.0 * sigma * sigma))
…
~~~

[Source](../../../../../backend/engine/denoise_sharpen.py#L86-L92)

## `_rl_plane`

```python
def _rl_plane( plane: np.ndarray, psf: np.ndarray, iterations: int, deringing: float, ) -> np.ndarray
```

Implementation excerpt

~~~python
eps = 1e-6
img = np.maximum(plane.astype(np.float32, copy=False), eps)
est = img.copy()
psf_flip = psf[::-1, ::-1]
…
~~~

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

## `separate_stars`

```python
def separate_stars( data: np.ndarray, sensitivity: float = 3.5, halo_radius: int = 3, ) -> tuple[np.ndarray, np.ndarray]
```

> Separate image into Starless (nebula/background) and Stars layers in 32-bit float.
>
>     Uses multiscale normalized Gaussian hole-filling so 32-bit dynamic range is preserved
>     without 8-bit quantization, and computes the exact Screen complement for stars:
>         1 - (1 - starless) * (1 - stars) == data

[Source](../../../../../backend/engine/denoise_sharpen.py#L171-L217) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L122)

## `separate_stars._inpaint_plane`

```python
def _inpaint_plane(plane: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
est = plane.copy()
# Coarse-to-fine normalized convolution hole filling
for sigma in (18.0, 9.0, 4.0, 1.8):
    num = cv2.GaussianBlur(est * keep, (0, 0), sigmaX=sigma, sigmaY=sigma)
…
~~~

[Source](../../../../../backend/engine/denoise_sharpen.py#L194-L204)

## `recombine_stars`

```python
def recombine_stars( starless: np.ndarray, stars: np.ndarray, star_strength: float = 1.0, ) -> np.ndarray
```

> Recombine Starless and Stars layers via Screen blend.

[Source](../../../../../backend/engine/denoise_sharpen.py#L220-L230) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L125)

## `mmt_denoise`

```python
def mmt_denoise( data: np.ndarray, n_layers: int = 4, sigma_scale: float = 2.5, amount: float = 0.65, ) -> np.ndarray
```

> Multiscale Median Transform (MMT) denoising — ringing-free around bright stars.

[Source](../../../../../backend/engine/denoise_sharpen.py#L233-L270) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L63)

## `mmt_denoise._mmt_plane`

```python
def _mmt_plane(plane: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
cur = plane.astype(np.float32, copy=False)
details: list[np.ndarray] = []
for j in range(layers):
    ksize = 2 * (1 << j) + 1  # 3, 5, 9, 17...
…
~~~

[Source](../../../../../backend/engine/denoise_sharpen.py#L246-L263)

## `tgv_denoise`

```python
def tgv_denoise( data: np.ndarray, strength: float = 0.035, chrominance_boost: float = 1.6, max_iter: int = 40, ) -> np.ndarray
```

> Edge-preserving Total Variation / TGV-style denoising in luminance & chrominance.

[Source](../../../../../backend/engine/denoise_sharpen.py#L273-L302) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L65)

## `tgv_denoise._tv_plane`

```python
def _tv_plane(pl: np.ndarray, wt: float) -> np.ndarray
```

Implementation excerpt

~~~python
nb = tv_chambolle_numba_fast(pl, weight=wt, max_iter=iters)
if nb is not None:
    return nb
return denoise_tv_chambolle(pl.astype(np.float32), weight=wt, max_num_iter=iters).astype(np.float32)
~~~

[Source](../../../../../backend/engine/denoise_sharpen.py#L287-L291)

## `unsharp_mask`

```python
def unsharp_mask( data: np.ndarray, sigma: float = 2.0, amount: float = 0.5, threshold: float = 0.015, luminance_only: bool = True, ) -> np.ndarray
```

> Gaussian UnsharpMask with background-noise threshold protection.

[Source](../../../../../backend/engine/denoise_sharpen.py#L305-L336) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L67)

## `unsharp_mask._usm_plane`

```python
def _usm_plane(p: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
blur = cv2.GaussianBlur(p, (0, 0), sigmaX=sig, sigmaY=sig)
diff = p - blur
mask = np.abs(diff) >= thr
return np.clip(np.where(mask, p + amt * diff, p), 0.0, 1.0).astype(np.float32)
~~~

[Source](../../../../../backend/engine/denoise_sharpen.py#L317-L321)

## `measure_psf`

```python
def measure_psf(data: np.ndarray, max_stars: int = 60) -> dict[str, Any]
```

> Measure empirical stellar PSF (FWHM, sigma, eccentricity) across the field (DynamicPSF).

[Source](../../../../../backend/engine/denoise_sharpen.py#L339-L359)

## `dynamic_psf_deconvolution`

```python
def dynamic_psf_deconvolution( data: np.ndarray, iterations: int = 10, deringing: float = 0.015, sigma_scale: float = 1.0, luminance_only: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Auto-fit PSF from field stars (DynamicPSF) and execute Richardson-Lucy Deconvolution.

[Source](../../../../../backend/engine/denoise_sharpen.py#L362-L380) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L69)

## `fit_moffat_2d`

```python
def fit_moffat_2d(cutout: np.ndarray) -> dict[str, float] | None
```

> Fit 2D elliptical Moffat(ax, ay, beta, theta) profile to a single star cutout.

[Source](../../../../../backend/engine/denoise_sharpen.py#L383-L436) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L117)

## `fit_moffat_2d._res`

```python
def _res(p: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
bg, amp, x0, y0, ax, ay, beta, theta = p
dx = xx - x0
dy = yy - y0
ct, st = math.cos(theta), math.sin(theta)
…
~~~

[Source](../../../../../backend/engine/denoise_sharpen.py#L398-L407)

## `measure_psf_moffat`

```python
def measure_psf_moffat(data: np.ndarray, max_stars: int = 20) -> dict[str, Any]
```

> Measure field-wide 2D elliptical Moffat PSF (FWHM, beta, tilt between center and corners).

[Source](../../../../../backend/engine/denoise_sharpen.py#L439-L497) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L121)

## `spatially_variant_deconvolution`

```python
def spatially_variant_deconvolution( data: np.ndarray, grid_n: int = 3, iterations: int = 8, deringing: float = 0.015, sigma_scale: float = 1.0, luminance_only: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Deconvolve over a grid_n x grid_n overlapping grid with per-tile Moffat PSF and cosine blending.

[Source](../../../../../backend/engine/denoise_sharpen.py#L500-L561) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L123)

## `morphological_transform`

```python
def morphological_transform( data: np.ndarray, operator: str = "erosion", radius: int = 2, amount: float = 0.5, iterations: int = 1, ) -> np.ndarray
```

> Morphological star/structure operator (erosion, dilation, opening, closing, median).

[Source](../../../../../backend/engine/denoise_sharpen.py#L564-L600) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L64)

## `morphological_transform._apply_plane`

```python
def _apply_plane(p: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
if op == "dilation":
    res = cv2.dilate(p, kernel, iterations=iters)
elif op == "opening":
    res = cv2.morphologyEx(p, cv2.MORPH_OPEN, kernel, iterations=iters)
…
~~~

[Source](../../../../../backend/engine/denoise_sharpen.py#L580-L593)

## `acdnr_denoise`

```python
def acdnr_denoise( data: np.ndarray, lum_sigma: float = 1.5, lum_amount: float = 0.5, chrom_sigma: float = 2.5, chrom_amount: float = 0.7, lightness_mask: bool = True, ) -> np.ndarray
```

> Adaptive Contrast-Driven Noise Reduction (ACDNR) in luminance/chrominance space.

[Source](../../../../../backend/engine/denoise_sharpen.py#L603-L639) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L71)

## `noise_evaluation`

```python
def noise_evaluation(data: np.ndarray) -> dict[str, Any]
```

> High-pass MAD noise estimator (NoiseEvaluation) reporting per-channel sigma and SNR (dB).

[Source](../../../../../backend/engine/denoise_sharpen.py#L642-L672) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L70)

## `noise_evaluation._plane_sigma`

```python
def _plane_sigma(plane: np.ndarray) -> float
```

Implementation excerpt

~~~python
hp = plane - gaussian_filter(plane, sigma=1.0, mode="reflect")
med = float(np.median(hp))
mad = float(np.median(np.abs(hp - med))) * 1.4826
# Compensate for (I - G_sigma) variance attenuation (~0.85 for uncorrelated white noise)
…
~~~

[Source](../../../../../backend/engine/denoise_sharpen.py#L648-L653)

## `multiscale_tgv_denoise`

```python
def multiscale_tgv_denoise( data: np.ndarray, n_scales: int = 4, strength: float = 0.045, scale_decay: float = 0.65, edge_protection: float = 0.70, chrominance_boost: float = 1.8, max_iter: int = 30, ) -> np.ndarray
```

> PixInsight 1.9.6 MultiscaleTGVDenoise: Chambolle TV regularization across a trous wavelet scales with gradient edge protection.

[Source](../../../../../backend/engine/denoise_sharpen.py#L675-L737) · [Call site in test_v8.py](../../../../../backend/tests/test_v8.py#L76)

## `multiscale_tgv_denoise._tv_plane`

```python
def _tv_plane(pl: np.ndarray, wt: float) -> np.ndarray
```

Implementation excerpt

~~~python
nb = tv_chambolle_numba_fast(pl, weight=wt, max_iter=iters)
if nb is not None:
    return nb
return denoise_tv_chambolle(pl.astype(np.float32), weight=wt, max_num_iter=iters).astype(np.float32)
~~~

[Source](../../../../../backend/engine/denoise_sharpen.py#L696-L700)

## `multiscale_tgv_denoise._mstgv_plane`

```python
def _mstgv_plane(plane: np.ndarray, base_wt: float) -> np.ndarray
```

Implementation excerpt

~~~python
details, residual = atrous_b3_decompose(plane, n_layers=scales)
edge_src = cv2.GaussianBlur(plane, (0, 0), sigmaX=1.8)
gx = cv2.Sobel(edge_src, cv2.CV_32F, 1, 0, ksize=3)
gy = cv2.Sobel(edge_src, cv2.CV_32F, 0, 1, ksize=3)
…
~~~

[Source](../../../../../backend/engine/denoise_sharpen.py#L702-L726)
