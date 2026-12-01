# AstroLab reference for `backend/engine/gpu_metal.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/gpu_metal.py)

## `_fused_dehaze_reconstruct_numba`

```python
def _fused_dehaze_reconstruct_numba( rgb: np.ndarray, mean_a_sub: np.ndarray, mean_b_sub: np.ndarray, guide_sub: np.ndarray, airlight: np.ndarray, veil_floor: float, inv_scale: float, t_min_f: float, ) -> np.ndarray
```

> Single-pass register-resident Apple Silicon multi-core bilinear transmission & Koschmieder inversion.

[Source](../../../../../backend/engine/gpu_metal.py#L51-L160)

## `detect_compute_backend`

```python
def detect_compute_backend(prefer_gpu: bool = True) -> ComputeBackendInfo
```

> Detect optimal Apple Silicon Metal / MLX / NEON backend with automatic fallback.

[Source](../../../../../backend/engine/gpu_metal.py#L176-L198)

## `cpu_naive_linear_dehaze_baseline`

```python
def cpu_naive_linear_dehaze_baseline( data: np.ndarray, strength: float = 0.85, t_min: float = 0.20, patch_radius: int = 8, ) -> np.ndarray
```

> Pure NumPy/SciPy single-scale CPU baseline used to benchmark Apple Silicon speedup.

[Source](../../../../../backend/engine/gpu_metal.py#L201-L237)

## `gpu_linear_dehaze`

```python
def gpu_linear_dehaze( data: np.ndarray, strength: float = 0.85, t_min: float = 0.20, subsample: int = 4, prefer_gpu: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Fast Multi-Scale Guided LinearDehaze on Metal/MLX + Apple Silicon Multi-Core JIT (< 0.8s on 42MP).

[Source](../../../../../backend/engine/gpu_metal.py#L240-L365)

## `cpu_spatial_rl_baseline`

```python
def cpu_spatial_rl_baseline( data: np.ndarray, psf_sigma: float = 1.8, iterations: int = 6, ) -> np.ndarray
```

Implementation excerpt

~~~python
work = np.clip(data.astype(np.float32, copy=False), 1e-5, 1.0)
r = max(3, int(round(psf_sigma * 3.5)))
ax = np.arange(-r, r + 1, dtype=np.float32)
yy, xx = np.meshgrid(ax, ax, indexing="ij")
…
~~~

[Source](../../../../../backend/engine/gpu_metal.py#L368-L385)

## `_fast_bxt_channel`

```python
def _fast_bxt_channel( ch: np.ndarray, psf_sigma: float, iterations: int, damping: float, backend: str, ) -> np.ndarray
```

Implementation excerpt

~~~python
h, w = ch.shape
if backend == "mlx_metal" and mx is not None:
    fy = np.fft.fftfreq(h).astype(np.float32)[:, None]
    fx = np.fft.rfftfreq(w).astype(np.float32)[None, :]
…
~~~

[Source](../../../../../backend/engine/gpu_metal.py#L388-L444)

## `gpu_bxt_lite_deconv`

```python
def gpu_bxt_lite_deconv( data: np.ndarray, psf_sigma: float = 1.8, iterations: int = 6, damping: float = 0.08, luminance_only: bool = True, prefer_gpu: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Accelerated `BXT-Lite` Deconvolution (4K `3840x2160` <= 4.0s, >= 3x speedup vs spatial baseline).

[Source](../../../../../backend/engine/gpu_metal.py#L447-L481)

## `gpu_multiscale_tgv_denoise`

```python
def gpu_multiscale_tgv_denoise( data: np.ndarray, strength: float = 0.045, iterations: int = 6, prefer_gpu: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
t0 = time.perf_counter()
info_b = detect_compute_backend(prefer_gpu=prefer_gpu)
u0 = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
lam = float(np.clip(strength, 0.002, 0.25))
…
~~~

[Source](../../../../../backend/engine/gpu_metal.py#L484-L526)

## `gpu_atrous_wavelet`

```python
def gpu_atrous_wavelet( data: np.ndarray, gains: tuple[float, ...] = (1.6, 1.35, 1.15, 1.0), denoise_sigma: float = 0.5, prefer_gpu: bool = True, ) -> tuple[np.ndarray, dict[str, Any]]
```

Implementation excerpt

~~~python
t0 = time.perf_counter()
info_b = detect_compute_backend(prefer_gpu=prefer_gpu)
cur = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
acc = np.zeros_like(cur)
…
~~~

[Source](../../../../../backend/engine/gpu_metal.py#L529-L552)

## `gpu_wbpp_phase_register`

```python
def gpu_wbpp_phase_register( ref_lum: np.ndarray, mov_lum: np.ndarray, prefer_gpu: bool = True, ) -> tuple[float, float, dict[str, Any]]
```

Implementation excerpt

~~~python
t0 = time.perf_counter()
info_b = detect_compute_backend(prefer_gpu=prefer_gpu)
h, w = ref_lum.shape[:2]
win = np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)
…
~~~

[Source](../../../../../backend/engine/gpu_metal.py#L555-L571)

## `verify_gpu_cpu_parity_and_speedup`

```python
def verify_gpu_cpu_parity_and_speedup(full_scale_42mp: bool = True) -> dict[str, Any]
```

> Verify GPU vs CPU pixel parity (`< 1e-3`) + 42MP LinearDehaze (<= 3.5s, >= 4x) & 4K BXT-Lite (<= 4s, >= 3x).

[Source](../../../../../backend/engine/gpu_metal.py#L574-L664) · [Call site in test_v10.py](../../../../../backend/tests/test_v10.py#L34)
