# AstroLab reference for `backend/engine/bxt_radial.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/bxt_radial.py)

## `_gaussian_kernel_2d`

```python
def _gaussian_kernel_2d(size: int, sigma: float) -> np.ndarray
```

Implementation excerpt

~~~python
r = size // 2
yy, xx = np.mgrid[-r : r + 1, -r : r + 1].astype(np.float32)
k = np.exp(-(xx * xx + yy * yy) / (2.0 * max(sigma, 0.35) ** 2)).astype(np.float32)
return k / max(float(np.sum(k)), 1e-8)
~~~

[Source](../../../../../backend/engine/bxt_radial.py#L35-L39)

## `_oriented_elliptical_psf_2d`

```python
def _oriented_elliptical_psf_2d(size: int, sig_rad: float, sig_tan: float, theta_rad: float) -> np.ndarray
```

> Analytical 2D elliptical Gaussian PSF oriented along polar angle `theta_rad` (zero resampling blur).

[Source](../../../../../backend/engine/bxt_radial.py#L42-L52)

## `_rotate_patch`

```python
def _rotate_patch(patch: np.ndarray, angle_deg: float) -> np.ndarray
```

Implementation excerpt

~~~python
size = patch.shape[0]
c = (size - 1) * 0.5
mat = cv2.getRotationMatrix2D((c, c), float(angle_deg), 1.0)
rot = cv2.warpAffine(patch, mat, (size, size), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
…
~~~

[Source](../../../../../backend/engine/bxt_radial.py#L55-L60)

## `fit_continuous_radial_zernike_psf_field`

```python
def fit_continuous_radial_zernike_psf_field( lum: np.ndarray, stars: list[dict[str, float]], patch_radius: int = 8, ) -> dict[str, Any]
```

> Fit continuous optical-axis-symmetric Zernike radial PSF model `sigma_rad(r^2), sigma_tan(r^2)`.

[Source](../../../../../backend/engine/bxt_radial.py#L63-L186)

## `fit_continuous_radial_zernike_psf_field._irls_line`

```python
def _irls_line(y_vec: np.ndarray) -> tuple[float, float]
```

Implementation excerpt

~~~python
w_v = np.ones(n_iso, dtype=np.float64)
c_v = np.array([float(np.median(y_vec)), 0.0], dtype=np.float64)
for _ in range(3):
    c_v = np.linalg.lstsq(x_mat * w_v[:, None], y_vec * w_v, rcond=None)[0]
…
~~~

[Source](../../../../../backend/engine/bxt_radial.py#L155-L163)

## `_isotropic_sparse_huber_rl`

```python
def _isotropic_sparse_huber_rl( round_plane: np.ndarray, orig_plane: np.ndarray, bg_map: np.ndarray, sig_gate: np.ndarray, sig_current: float, sharpen_stars: float = 0.50, iterations: int = 8, l0_sparsity: float = 0.010, ) -> np.ndarray
```

> Isotropic L0/Huber Richardson-Lucy polish that tightens FWHM while preserving circularity & zero dark rings.

[Source](../../../../../backend/engine/bxt_radial.py#L189-L234)

## `bxt_radial_continuous_deconvolution`

```python
def bxt_radial_continuous_deconvolution( data: np.ndarray, correct_only: bool = False, sharpen_stars: float = 0.50, adjust_halos: float = 0.25, sharpen_nonstellar: float = 0.40, l0_sparsity: float = 0.010, radial_nodes: int = 4, iterations: int = 12, align_channels: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

> v10.5 Continuous Polar-Zernike PSF Field + L0/Huber Anti-Ringing BXT-Lite Deconvolution.

[Source](../../../../../backend/engine/bxt_radial.py#L237-L486) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L128)
