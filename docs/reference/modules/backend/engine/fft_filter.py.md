# AstroLab reference for `backend/engine/fft_filter.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/fft_filter.py)

## `_detect_periodic_peaks`

```python
def _detect_periodic_peaks( mag_log: np.ndarray, dc_protect_radius: int = 12, threshold_sigma: float = 5.5, max_peaks: int = 32, ) -> list[tuple[int, int]]
```

> Detect narrowband periodic spikes in shifted 2D log-magnitude FFT spectrum.

[Source](../../../../../backend/engine/fft_filter.py#L14-L62)

## `_build_notch_mask`

```python
def _build_notch_mask( shape: tuple[int, int], notches: dict[tuple[int, int], float], dc_protect_radius: int = 12, strength: float = 1.0, ) -> np.ndarray
```

> Build smooth symmetric Gaussian notch attenuation mask in shifted spectrum coordinates.

[Source](../../../../../backend/engine/fft_filter.py#L65-L91) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L291)

## `fft_notch_filter`

```python
def fft_notch_filter( data: np.ndarray, auto_detect: bool = True, threshold_sigma: float = 5.5, notch_radius: float = 4.0, dc_protect_radius: int = 12, strength: float = 1.0, custom_notches: list[list[float]] | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Suppress periodic AC/CMOS/grid interference in 2D FFT frequency domain.
>
>     Supports automatic radial-residual spike detection and/or manual frequency-domain
>     notch coordinates [[u_norm, v_norm, radius], ...] where u_norm, v_norm in [-0.5, 0.5].

[Source](../../../../../backend/engine/fft_filter.py#L94-L175) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L286) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L164)

## `fft_notch_filter.add_notch`

```python
def add_notch(py: int, px: int, radius: float) -> None
```

Implementation excerpt

~~~python
coordinate = (py % h, px % w)
conjugate = ((2 * cy - py) % h, (2 * cx - px) % w)
notches[min(coordinate, conjugate)] = radius
~~~

[Source](../../../../../backend/engine/fft_filter.py#L123-L126)

## `render_fft_spectrum_png`

```python
def render_fft_spectrum_png(data: np.ndarray, max_dim: int = 512) -> bytes
```

> Render shifted 2D log power spectrum as grayscale PNG for inspection.

[Source](../../../../../backend/engine/fft_filter.py#L178-L192) · [Call site in test_v105.py](../../../../../backend/tests/test_v105.py#L179)
