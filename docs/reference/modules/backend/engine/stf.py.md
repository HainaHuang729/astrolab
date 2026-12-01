# AstroLab reference for `backend/engine/stf.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/stf.py)

## `mtf`

```python
def mtf(m: float, x: np.ndarray | float) -> np.ndarray
```

> PixInsight Midtones Transfer Function MTF(m, x).
>
>     Maps x in [0, 1] -> [0, 1] with MTF(m, m) == 0.5.

[Source](../../../../../backend/engine/stf.py#L13-L33) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L67)

## `_channel_median_mad`

```python
def _channel_median_mad(ch: np.ndarray) -> tuple[float, float]
```

> Compute median and normalized MAD (1.4826 * median(|x - med|)) efficiently.

[Source](../../../../../backend/engine/stf.py#L36-L43)

## `compute_auto_stf`

```python
def compute_auto_stf( data: np.ndarray, linked: bool = True, shadows_clipping: float = -2.8, target_bg: float = 0.25, ) -> dict[str, list[float]]
```

> Compute PixInsight-style Auto-STF shadows, midtones, and highlights per channel.

[Source](../../../../../backend/engine/stf.py#L46-L88) · [Call site in process_registry_demo.py](../../../../../examples/process_registry_demo.py#L43) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L71)

## `apply_stf_params`

```python
def apply_stf_params(data: np.ndarray, params: dict[str, list[float]]) -> np.ndarray
```

> Apply STF parameters (shadows, midtones, highlights) to mono or RGB image.

[Source](../../../../../backend/engine/stf.py#L91-L111) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L72) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L137) · [Call site in test_v90.py](../../../../../backend/tests/test_v90.py#L466)

## `inverse_mtf`

```python
def inverse_mtf(m: float, y: np.ndarray | float) -> np.ndarray
```

> Exact analytic inverse of MTF(m, x): satisfies inverse_mtf(m, mtf(m, x)) == x for m in (0, 1).

[Source](../../../../../backend/engine/stf.py#L114-L116)

## `compute_invertible_prestretch_params`

```python
def compute_invertible_prestretch_params( data: np.ndarray, target_bg: float = 0.22, linked: bool = True, ) -> dict[str, list[float]]
```

> Compute lossless zero-clipping MTF pre-stretch parameters (shadows=0, highlights=1).

[Source](../../../../../backend/engine/stf.py#L119-L149) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L136)

## `inverse_stf_params`

```python
def inverse_stf_params(stretched: np.ndarray, params: dict[str, list[float]]) -> np.ndarray
```

> Invert apply_stf_params back to linear float32 space.

[Source](../../../../../backend/engine/stf.py#L152-L172) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L138)

## `compute_histogram`

```python
def compute_histogram( data: np.ndarray, bins: int = 256, x_min: float = 0.0, x_max: float = 1.0, ) -> dict[str, Any]
```

> Compute per-channel histogram counts and statistical summary (fast strided sampling on >2MP frames).

[Source](../../../../../backend/engine/stf.py#L175-L211)

## `render_preview_png`

```python
def render_preview_png( data: np.ndarray, stf_enabled: bool = True, stf_params: dict[str, list[float]] | None = None, mask_data: np.ndarray | None = None, show_mask_overlay: bool = False, max_dim: int = 1600, ) -> bytes
```

> Render an 8-bit PNG preview with optional STF and mask overlay.

[Source](../../../../../backend/engine/stf.py#L214-L253)
