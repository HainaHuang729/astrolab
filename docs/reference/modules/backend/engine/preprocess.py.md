# AstroLab reference for `backend/engine/preprocess.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/preprocess.py)

## `build_master_frame`

```python
def build_master_frame(frames: list[np.ndarray], method: str = "median") -> np.ndarray
```

> Combine calibration frames (Bias, Dark, Flat, FlatDark) into a master frame.

[Source](../../../../../backend/engine/preprocess.py#L17-L24)

## `_optimize_dark_scale`

```python
def _optimize_dark_scale(base_light: np.ndarray, dark_signal: np.ndarray) -> float
```

> Estimate optimal Dark scaling factor k by minimizing high-pass thermal/hot-pixel residual.

[Source](../../../../../backend/engine/preprocess.py#L27-L49)

## `_optimize_dark_scale._loss`

```python
def _loss(k: float) -> float
```

[Source](../../../../../backend/engine/preprocess.py#L45-L46)

## `calibrate_light`

```python
def calibrate_light( light: np.ndarray, master_bias: np.ndarray | None = None, master_dark: np.ndarray | None = None, master_flat: np.ndarray | None = None, master_flat_dark: np.ndarray | None = None, dark_optimization: bool = False, pedestal: float = 0.0, ) -> np.ndarray
```

> Calibrate light frame with Bias, Dark (optional thermal scaling), Flat/FlatDark, and output pedestal.

[Source](../../../../../backend/engine/preprocess.py#L52-L96) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L51)

## `cosmetic_correction`

```python
def cosmetic_correction( img: np.ndarray, hot_sigma: float = 5.0, cold_sigma: float = 5.0, ) -> np.ndarray
```

> Detect and replace isolated hot/cold pixels with 3x3 local median.

[Source](../../../../../backend/engine/preprocess.py#L99-L117)

## `cosmetic_correction._clean_plane`

```python
def _clean_plane(p: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/preprocess.py#L105-L110)

## `debayer`

```python
def debayer(mono_img: np.ndarray, pattern: str = "RGGB") -> np.ndarray
```

> Debayer a 2D Bayer CFA float32 frame into RGB float32 using OpenCV.

[Source](../../../../../backend/engine/preprocess.py#L120-L135) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L202)

## `detect_stars`

```python
def detect_stars( img: np.ndarray, threshold_sigma: float = 5.5, max_stars: int = 80, ) -> list[dict[str, float]]
```

> Detect stars with subpixel centroids, flux, FWHM, and elongation eccentricity.

[Source](../../../../../backend/engine/preprocess.py#L138-L208) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L151)

## `measure_subframe_quality`

```python
def measure_subframe_quality(img: np.ndarray, stars: list[dict[str, float]] | None = None) -> dict[str, Any]
```

> Compute SubframeSelector-style metrics (FWHM, eccentricity, noise MAD, quality score).

[Source](../../../../../backend/engine/preprocess.py#L211-L248) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L42) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L135)

## `evaluate_subframe_formula`

```python
def evaluate_subframe_formula(formula: str, metrics: dict[str, Any]) -> float
```

> Safely evaluate a custom SubframeSelector weight expression using AST node whitelisting.

[Source](../../../../../backend/engine/preprocess.py#L272-L328) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L176)

## `evaluate_subframe_formula._eval`

```python
def _eval(node: ast.AST) -> float
```

[Source](../../../../../backend/engine/preprocess.py#L297-L323)

## `_triangle_descriptors`

```python
def _triangle_descriptors(stars: list[dict[str, float]], limit: int = 28) -> tuple[np.ndarray, list[tuple[int, int, int]]]
```

> Compute scale- and rotation-invariant triangle side-ratio features.

[Source](../../../../../backend/engine/preprocess.py#L331-L359)

## `align_frame`

```python
def align_frame( target: np.ndarray, ref_stars: list[dict[str, float]], target_stars: list[dict[str, float]], ref_shape: tuple[int, int], ) -> tuple[np.ndarray, dict[str, Any]]
```

> Register target frame onto reference star positions via triangle invariants + RANSAC.

[Source](../../../../../backend/engine/preprocess.py#L362-L452)

## `align_frame_tps`

```python
def align_frame_tps( target: np.ndarray, ref_stars: list[dict[str, float]], target_stars: list[dict[str, float]], ref_shape: tuple[int, int], ) -> tuple[np.ndarray, dict[str, Any]]
```

> 2-stage alignment: RANSAC similarity + 2D Thin-Plate Spline (TPS) non-rigid distortion correction.

[Source](../../../../../backend/engine/preprocess.py#L455-L530) · [Call site in test_v5.py](../../../../../backend/tests/test_v5.py#L151)

## `local_normalize`

```python
def local_normalize( target: np.ndarray, reference: np.ndarray, scale_px: int = 48, ) -> np.ndarray
```

> Match target frame's large-scale sky gradient & contrast to reference frame (LocalNormalization).

[Source](../../../../../backend/engine/preprocess.py#L533-L575) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L72)

## `local_normalize._smooth_bg`

```python
def _smooth_bg(plane: np.ndarray) -> tuple[np.ndarray, float, float]
```

[Source](../../../../../backend/engine/preprocess.py#L550-L561)

## `local_normalize._norm_plane`

```python
def _norm_plane(t_p: np.ndarray, r_p: np.ndarray) -> np.ndarray
```

[Source](../../../../../backend/engine/preprocess.py#L563-L568)

## `integrate_frames`

```python
def integrate_frames( frames: list[np.ndarray], method: str = "winsorized_sigma", sigma_low: float = 3.0, sigma_high: float = 3.0, max_iters: int = 5, weights: list[float] | None = None, ) -> np.ndarray
```

> Stack aligned frames: Average, Median, FastIntegration, Sigma Clip, or Winsorized Sigma Clip.

[Source](../../../../../backend/engine/preprocess.py#L578-L733) · [Call site in test_v110.py](../../../../../backend/tests/test_v110.py#L46) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L74) · [Call site in test_v4.py](../../../../../backend/tests/test_v4.py#L100)

## `drizzle_integrate`

```python
def drizzle_integrate( frames: list[np.ndarray], scale: int = 2, method: str = "winsorized_sigma", sigma_low: float = 2.8, sigma_high: float = 2.8, weights: list[float] | None = None, ) -> np.ndarray
```

> 2x Fast Drizzle upsampled Lanczos integration for sub-pixel detail recovery.

[Source](../../../../../backend/engine/preprocess.py#L736-L757) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L94)

## `cfa_drizzle_integrate`

```python
def cfa_drizzle_integrate( cfa_frames: list[np.ndarray], matrices: list[np.ndarray], pattern: str = "RGGB", scale: int = 2, weights: list[float] | None = None, ) -> np.ndarray
```

> True CFA Bayer Drizzle: splat raw R/G/B photosites directly into upsampled RGB grid without pre-debayer blur.

[Source](../../../../../backend/engine/preprocess.py#L760-L833) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L103)

## `run_wbpp_pipeline`

```python
def run_wbpp_pipeline( light_items: list[tuple[str, np.ndarray]], darks: list[np.ndarray] | None = None, flats: list[np.ndarray] | None = None, flat_darks: list[np.ndarray] | None = None, biases: list[np.ndarray] | None = None, do_cosmetic: bool = True, debayer_pattern: str | None = None, do_align: bool = True, distortion_correction: bool = False, dark_optimization: bool = False, pedestal: float = 0.0, do_local_norm: bool = False, drizzle_scale: int = 1, cfa_drizzle: bool = False, use_quality_weights: bool = True, max_fwhm: float = 0.0, max_eccentricity: float = 0.0, min_stars: int = 0, excluded_filenames: set[str] | None = None, integration_method: str = "winsorized_sigma", sigma_low: float = 2.8, sigma_high: float = 2.8, weight_formula: str | None = None, drop_size: float = 1.0, ) -> tuple[np.ndarray, list[dict[str, Any]]]
```

> Execute full WBPP 3.0: Calibration -> Cosmetic -> Debayer / CFA Drizzle -> SubframeSelector -> Alignment -> LocalNorm -> Integration/Drizzle.

[Source](../../../../../backend/engine/preprocess.py#L836-L1073) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L179) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L78) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L183)

## `_norm_filter_name`

```python
def _norm_filter_name(header: dict[str, Any]) -> str
```

[Source](../../../../../backend/engine/preprocess.py#L1076-L1078)

## `_parse_exptime`

```python
def _parse_exptime(header: dict[str, Any]) -> float | None
```

[Source](../../../../../backend/engine/preprocess.py#L1081-L1088)

## `run_wbpp_grouped_pipeline`

```python
def run_wbpp_grouped_pipeline( light_entries: list[tuple[str, np.ndarray, dict[str, Any]]], dark_entries: list[tuple[str, np.ndarray, dict[str, Any]]] | None = None, flat_entries: list[tuple[str, np.ndarray, dict[str, Any]]] | None = None, flat_dark_entries: list[tuple[str, np.ndarray, dict[str, Any]]] | None = None, bias_entries: list[tuple[str, np.ndarray, dict[str, Any]]] | None = None, **wbpp_kwargs: Any, ) -> dict[str, tuple[np.ndarray, list[dict[str, Any]]]]
```

> Group lights by FITS FILTER, match Flats by filter and Darks by closest EXPTIME, and stack each group.

[Source](../../../../../backend/engine/preprocess.py#L1091-L1145) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L119)

## `star_align_standalone`

```python
def star_align_standalone( target: np.ndarray, reference: np.ndarray, distortion_correction: bool = False, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Standalone PixInsight StarAlignment: register target frame onto reference frame.

[Source](../../../../../backend/engine/preprocess.py#L1148-L1171) · [Call site in test_v65.py](../../../../../backend/tests/test_v65.py#L40)

## `normalized_scale_gradient`

```python
def normalized_scale_gradient( target: np.ndarray, reference: np.ndarray, grid_n: int = 3, ) -> tuple[np.ndarray, dict[str, Any]]
```

> NSG (NormalizedScaleGradient): match photometric stellar flux scale and smooth sky gradient.

[Source](../../../../../backend/engine/preprocess.py#L1174-L1272) · [Call site in test_v65.py](../../../../../backend/tests/test_v65.py#L48)

## `drizzle_integrate_drop_shrink`

```python
def drizzle_integrate_drop_shrink( frames: list[np.ndarray], shifts: list[tuple[float, float]] | None = None, scale: int = 2, drop_size: float = 0.7, weights: list[float] | None = None, ) -> tuple[np.ndarray, dict[str, Any]]
```

> True Fruchterman-Hook sub-pixel Drizzle integration with configurable drop shrink.

[Source](../../../../../backend/engine/preprocess.py#L1275-L1369) · [Call site in test_v65.py](../../../../../backend/tests/test_v65.py#L59)
