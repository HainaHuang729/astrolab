# AstroLab reference for `backend/engine/accel.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/accel.py)

## `_winsorized_sigma_clip_numba`

```python
def _winsorized_sigma_clip_numba( flat_stack: np.ndarray, # shape (N, P) weights: np.ndarray, # shape (N,) sigma_low: float, sigma_high: float, max_iters: int, ) -> np.ndarray
```

Implementation excerpt

~~~python
n_frames, n_pix = flat_stack.shape
out = np.empty(n_pix, dtype=np.float32)

for p in prange(n_pix):
…
~~~

[Source](../../../../../backend/engine/accel.py#L23-L130)

## `_esd_clip_numba`

```python
def _esd_clip_numba( flat_stack: np.ndarray, # (N, P) weights: np.ndarray, # (N,) max_out: int, lambdas: np.ndarray, # (max_out,) ) -> np.ndarray
```

Implementation excerpt

~~~python
n_frames, n_pix = flat_stack.shape
out = np.empty(n_pix, dtype=np.float32)

for p in prange(n_pix):
…
~~~

[Source](../../../../../backend/engine/accel.py#L134-L209)

## `_linear_fit_clip_numba`

```python
def _linear_fit_clip_numba( flat_stack: np.ndarray, # (N, P) weights: np.ndarray, # (N,) sigma_low: float, sigma_high: float, ) -> np.ndarray
```

Implementation excerpt

~~~python
n_frames, n_pix = flat_stack.shape
out = np.empty(n_pix, dtype=np.float32)

t_axis = np.empty(n_frames, dtype=np.float64)
…
~~~

[Source](../../../../../backend/engine/accel.py#L212-L319)

## `_reflect_idx`

```python
def _reflect_idx(idx: int, n: int) -> int
```

Implementation excerpt

~~~python
if n <= 1:
    return 0
while idx < 0 or idx >= n:
    if idx < 0:
…
~~~

[Source](../../../../../backend/engine/accel.py#L322-L330)

## `_atrous_b3_smooth_numba`

```python
def _atrous_b3_smooth_numba(plane: np.ndarray, step: int) -> np.ndarray
```

Implementation excerpt

~~~python
h, w = plane.shape
horiz = np.empty((h, w), dtype=np.float32)
out = np.empty((h, w), dtype=np.float32)
s2 = 2 * step
…
~~~

[Source](../../../../../backend/engine/accel.py#L333-L367)

## `_tv_chambolle_numba`

```python
def _tv_chambolle_numba(plane: np.ndarray, weight: float, max_iter: int) -> np.ndarray
```

Implementation excerpt

~~~python
h, w = plane.shape
py = np.zeros((h, w), dtype=np.float64)
px = np.zeros((h, w), dtype=np.float64)
div = np.zeros((h, w), dtype=np.float64)
…
~~~

[Source](../../../../../backend/engine/accel.py#L370-L406)

## `winsorized_sigma_clip_fast`

```python
def winsorized_sigma_clip_fast( stack: np.ndarray, weights: np.ndarray, sigma_low: float = 2.8, sigma_high: float = 2.8, max_iters: int = 5, ) -> np.ndarray | None
```

> Run Numba parallel Winsorized Sigma Clipping if numba is available, else return None.

[Source](../../../../../backend/engine/accel.py#L409-L426) · [Call site in test_v4.py](../../../../../backend/tests/test_v4.py#L94)

## `esd_clip_fast`

```python
def esd_clip_fast( stack: np.ndarray, weights: np.ndarray, max_out: int, lambdas: np.ndarray, ) -> np.ndarray | None
```

> Run Numba parallel Rosner ESD outlier clipping across pixels.

[Source](../../../../../backend/engine/accel.py#L429-L444) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L126)

## `linear_fit_clip_fast`

```python
def linear_fit_clip_fast( stack: np.ndarray, weights: np.ndarray, sigma_low: float = 2.8, sigma_high: float = 2.8, ) -> np.ndarray | None
```

> Run Numba parallel LinearFit clipping across pixels.

[Source](../../../../../backend/engine/accel.py#L447-L461) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L127)

## `atrous_b3_smooth_fast`

```python
def atrous_b3_smooth_fast(plane: np.ndarray, scale_idx: int) -> np.ndarray | None
```

> Run Numba parallel separable B3-spline a trous smooth step.

[Source](../../../../../backend/engine/accel.py#L464-L469) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L104)

## `tv_chambolle_numba_fast`

```python
def tv_chambolle_numba_fast( plane: np.ndarray, weight: float, max_iter: int = 40, ) -> np.ndarray | None
```

> Run Numba parallel Chambolle Total Variation denoising.

[Source](../../../../../backend/engine/accel.py#L472-L481) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L108)

## `get_accel_info`

```python
def get_accel_info() -> dict[str, Any]
```

> Return Apple Silicon multi-core Numba + CoreML hardware acceleration diagnostics.

[Source](../../../../../backend/engine/accel.py#L484-L508) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L91)
