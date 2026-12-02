# AstroLab reference for `backend/engine/v95_benchmarks.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/v95_benchmarks.py)

## `_guided_filter_gray`

```python
def _guided_filter_gray(guide: np.ndarray, src: np.ndarray, radius: int = 16, eps: float = 1e-4) -> np.ndarray
```

Implementation excerpt

~~~python
ksize = (2 * radius + 1, 2 * radius + 1)
mean_i = cv2.boxFilter(guide, cv2.CV_32F, ksize)
mean_p = cv2.boxFilter(src, cv2.CV_32F, ksize)
corr_i = cv2.boxFilter(guide * guide, cv2.CV_32F, ksize)
…
~~~

[Source](../../../../../backend/engine/v95_benchmarks.py#L33-L45)

## `halo_free_linear_dehaze`

```python
def halo_free_linear_dehaze( data: np.ndarray, strength: float = 0.85, t_min: float = 0.18, patch_radius: int = 7, ) -> tuple[np.ndarray, dict[str, Any]]
```

> Halo-free pure Koschmieder linear scattering inversion `J = (I - A) / max(t, t_min) + A`.

[Source](../../../../../backend/engine/v95_benchmarks.py#L48-L88)

## `calibrate_raw_cfa_frame`

```python
def calibrate_raw_cfa_frame( raw_light: np.ndarray, master_bias: np.ndarray, master_dark: np.ndarray, master_flat: np.ndarray, ) -> np.ndarray
```

> Calibrate un-debayered Bayer CFA sensor frame with per-phase optical-axis flat normalization.

[Source](../../../../../backend/engine/v95_benchmarks.py#L91-L116)

## `check_39_linear_dehaze_contrast_and_zero_halo`

```python
def check_39_linear_dehaze_contrast_and_zero_halo() -> dict[str, Any]
```

> Check #39: Distant contrast gain >= 2.0x AND 2-10px bright-target annulus halo lift < 3%.

[Source](../../../../../backend/engine/v95_benchmarks.py#L119-L177) · [Call site in test_v95.py](../../../../../backend/tests/test_v95.py#L67)

## `check_40_planetary_ap_grid_lucky_imaging`

```python
def check_40_planetary_ap_grid_lucky_imaging() -> dict[str, Any]
```

> Check #40: 50-frame synthetic seeing sequence -> MTF contrast gain >= 1.8x & subpixel residual <= 0.35 px.

[Source](../../../../../backend/engine/v95_benchmarks.py#L180-L245) · [Call site in test_v95.py](../../../../../backend/tests/test_v95.py#L56)

## `check_41_ser_memmap_and_lucky_selection_recall`

```python
def check_41_ser_memmap_and_lucky_selection_recall() -> dict[str, Any]
```

> Check #41: 178-byte .SER v3 zero-copy memmap roundtrip + Top-N% sharpness selection recall >= 90%.

[Source](../../../../../backend/engine/v95_benchmarks.py#L248-L281) · [Call site in test_v95.py](../../../../../backend/tests/test_v95.py#L58)

## `check_42_starscape_sky_ground_dual_stack`

```python
def check_42_starscape_sky_ground_dual_stack() -> dict[str, Any]
```

> Check #42: 10-frame rotating sky + stationary ground -> sky ecc < 0.25 & horizon seam jump < 2%.

[Source](../../../../../backend/engine/v95_benchmarks.py#L284-L339) · [Call site in test_v95.py](../../../../../backend/tests/test_v95.py#L70)

## `check_43_raw_cfa_calibration_linearity`

```python
def check_43_raw_cfa_calibration_linearity() -> dict[str, Any]
```

> Check #43: 14-bit Bayer CFA Bias/Dark/Flat calibration preserves strict photometric linearity (R^2 > 0.9995).

[Source](../../../../../backend/engine/v95_benchmarks.py#L342-L379) · [Call site in test_v95.py](../../../../../backend/tests/test_v95.py#L73)

## `check_44_webgl2_rgba16f_cpu_pixel_parity`

```python
def check_44_webgl2_rgba16f_cpu_pixel_parity() -> dict[str, Any]
```

> Check #44: WebGL2 RGBA16F shader pipeline vs CPU float32 MTF+EV+WB+Contrast max error < 0.0025.

[Source](../../../../../backend/engine/v95_benchmarks.py#L382-L428) · [Call site in test_v95.py](../../../../../backend/tests/test_v95.py#L76)

## `check_44_webgl2_rgba16f_cpu_pixel_parity._eval_pipeline`

```python
def _eval_pipeline(col: np.ndarray) -> np.ndarray
```

Implementation excerpt

~~~python
wb_gain = np.maximum(
    np.array(
        [
            1.0 + 0.35 * wb_temp + 0.12 * wb_tint,
…
~~~

[Source](../../../../../backend/engine/v95_benchmarks.py#L396-L413)

## `run_v95_benchmark_checks`

```python
def run_v95_benchmark_checks() -> list[dict[str, Any]]
```

> Run all 6 new v9.5 calibration checks (#39-#44).

[Source](../../../../../backend/engine/v95_benchmarks.py#L431-L440)
