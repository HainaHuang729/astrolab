# AstroLab reference for `backend/engine/mgc.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/mgc.py)

## `fetch_hips_reference_survey`

```python
def fetch_hips_reference_survey( header: dict[str, Any], width: int, height: int, survey: str = "dss2_color", max_dim: int = 512, timeout: float = 12.0, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Fetch TAN-projected reference survey FITS cutout matching document WCS from CDS hips2fits.

[Source](../../../../../backend/engine/mgc.py#L36-L105)

## `multiscale_gradient_correction`

```python
def multiscale_gradient_correction( target: np.ndarray, reference: np.ndarray, target_header: dict[str, Any] | None = None, ref_header: dict[str, Any] | None = None, gradient_scale: float = 0.35, structure_separation: float = 0.65, amount: float = 1.0, edge_protect: bool = True, ) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]
```

> MultiscaleGradientCorrection (MGC): match target astronomical structures to reference plate and extract smooth gradient.

[Source](../../../../../backend/engine/mgc.py#L108-L242) · [Call site in test_v8.py](../../../../../backend/tests/test_v8.py#L114)

## `multiscale_gradient_correction._mgc_channel`

```python
def _mgc_channel(t_ch: np.ndarray, r_ch: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]: # 2-pass robust Joint OLS: T ≈ a * R + poly2(x, y), immune to mosaic borders and smooth gradients
```

Implementation excerpt

~~~python
t_sub = t_ch[::step_s, ::step_s]
r_sub = r_ch[::step_s, ::step_s]
m_fit = valid_sub & (r_sub < 0.85) & (t_sub < 0.85)
scale_a = 1.0
…
~~~

[Source](../../../../../backend/engine/mgc.py#L168-L211)
