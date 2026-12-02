# AstroLab reference for `backend/engine/stretch.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/stretch.py)

## `histogram_transform`

```python
def histogram_transform( data: np.ndarray, shadows: float = 0.0, midtones: float = 0.5, highlights: float = 1.0, channel: str = "RGB", ) -> np.ndarray
```

> Apply permanent Shadows/Midtones/Highlights transformation via MTF.

[Source](../../../../../backend/engine/stretch.py#L13-L37) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L117)

## `histogram_transform._xform`

```python
def _xform(arr: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
norm = np.clip((arr - c0) / (c1 - c0), 0.0, 1.0)
return mtf(m, norm)
~~~

[Source](../../../../../backend/engine/stretch.py#L25-L27)

## `curves_transform`

```python
def curves_transform( data: np.ndarray, points: list[list[float]] | list[tuple[float, float]], channel: str = "RGB", ) -> np.ndarray
```

> Apply smooth PCHIP spline curve transformation on RGB, R, G, B, L, or S.

[Source](../../../../../backend/engine/stretch.py#L40-L95) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L120)

## `curves_transform._eval_lut`

```python
def _eval_lut(arr: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
idx = np.clip(arr * 4095.0, 0.0, 4095.0)
lo = np.floor(idx).astype(np.int32)
hi = np.minimum(lo + 1, 4095)
frac = idx - lo
…
~~~

[Source](../../../../../backend/engine/stretch.py#L66-L71)

## `arcsinh_stretch`

```python
def arcsinh_stretch( data: np.ndarray, stretch_factor: float = 20.0, black_point: float = 0.0, human_luminance: bool = True, ) -> np.ndarray
```

> Color-preserving Lupton/PixInsight Arcsinh stretch.

[Source](../../../../../backend/engine/stretch.py#L98-L129) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L123)

## `ghs_stretch`

```python
def ghs_stretch( data: np.ndarray, D: float = 2.0, b: float = 1.0, SP: float = 0.1, LP: float = 0.0, HP: float = 1.0, ) -> np.ndarray
```

> Generalized Hyperbolic Stretch (GHS) with shadow/highlight protection points.

[Source](../../../../../backend/engine/stretch.py#L132-L216) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L126)

## `ghs_stretch._eval_ghs_raw`

```python
def _eval_ghs_raw(t: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
if abs(b_val) < 1e-4:
    # Exponential limit when b -> 0
    a1 = 1.0
    q_lp = np.exp(-d_val * (sp - lp))
…
~~~

[Source](../../../../../backend/engine/stretch.py#L153-L206)

## `ghs_stretch._eval_ghs_raw.phi_pos`

```python
def phi_pos(u: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
base = np.maximum(1.0 + k * u, 1e-6)
return (1.0 - np.power(base, 1.0 / b_eff)) / max(d_val, 1e-6)
~~~

[Source](../../../../../backend/engine/stretch.py#L181-L183)

## `ghs_stretch._eval_ghs_raw.phi_pos`

```python
def phi_pos(u: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
base = np.maximum(1.0 + b_val * d_val * u, 1e-6)
return (1.0 - np.power(base, -1.0 / b_val)) / max(b_val * d_val, 1e-6) * b_val
~~~

[Source](../../../../../backend/engine/stretch.py#L189-L191)

## `hdrmt`

```python
def hdrmt( data: np.ndarray, n_layers: int = 6, iterations: int = 1, lightness_only: bool = True, amount: float = 0.65, ) -> np.ndarray
```

> HDR Multiscale Transform: compress coarse dynamic range to reveal core nebula structures.

[Source](../../../../../backend/engine/stretch.py#L219-L256) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L129)

## `hdrmt._compress_plane`

```python
def _compress_plane(plane: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
cur = plane.copy()
for _ in range(iters):
    details, residual = atrous_b3_decompose(cur, n_layers=layers)
    # Attenuate large-scale bright core smoothly while keeping fine detail intact
…
~~~

[Source](../../../../../backend/engine/stretch.py#L231-L241)

## `local_histogram_equalization`

```python
def local_histogram_equalization( data: np.ndarray, kernel_radius: int = 64, contrast_limit: float = 2.0, amount: float = 0.45, ) -> np.ndarray
```

> Local Histogram Equalization (CLAHE) on luminance preserving chromaticity.

[Source](../../../../../backend/engine/stretch.py#L259-L286) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L132)

## `mas_stretch`

```python
def mas_stretch( data: np.ndarray, target_bg: float = 0.20, aggressiveness: float = 0.65, highlight_protect: float = 0.75, color_preserve: float = 0.80, ) -> np.ndarray
```

> MultiscaleAdaptiveStretch (MAS): adaptive hyperbolic stretch + multiscale highlight protection.

[Source](../../../../../backend/engine/stretch.py#L289-L349) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L118)

## `masked_stretch`

```python
def masked_stretch( data: np.ndarray, target_bg: float = 0.125, iterations: int = 12, clip_fraction: float = 0.0005, ) -> np.ndarray
```

> PixInsight MaskedStretch: iterative gentle MTF stretch using inverse-luminance star protection.

[Source](../../../../../backend/engine/stretch.py#L352-L396) · [Call site in test_v3.py](../../../../../backend/tests/test_v3.py#L57)

## `exponential_transformation`

```python
def exponential_transformation( data: np.ndarray, mode: str = "pip", order: float = 1.5, lightness_mask: bool = True, ) -> np.ndarray
```

> PixInsight ExponentialTransformation (PIP / SMI) for enhancing faint outer nebulae/halos.

[Source](../../../../../backend/engine/stretch.py#L399-L428) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L84)
